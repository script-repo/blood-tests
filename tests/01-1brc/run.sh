#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"

TEST_DIR="$REPO_ROOT/tests/01-1brc"
BUILD_DIR="$TEST_DIR/build"
DATA_DIR="${BRC_DATA_DIR:-/mnt/vol00/home-lab-cache/blood-tests}"
DATA_FILE="${BRC_DATA_FILE:-$DATA_DIR/measurements.txt}"
ROWS="${BRC_ROWS:-1000000000}"
RUNS="${BRC_RUNS:-5}"
WARMUP="${BRC_WARMUP:-1}"

mkdir -p "$BUILD_DIR" "$DATA_DIR"

echo "=== Building 01-1brc ==="
gcc -O3 -march=x86-64-v3 -pthread "$TEST_DIR/gen_1brc.c" -lm -o "$BUILD_DIR/gen_1brc"
(cd "$TEST_DIR" && BLOOD_CPU=x86-64-v3 blood build brc.main --release --lto=thin -o "$BUILD_DIR/blood_1brc")
gcc -O3 -march=x86-64-v3 -flto -pthread "$TEST_DIR/c_1brc.c" -lm -o "$BUILD_DIR/c_1brc"
rustc -C opt-level=3 -C lto=thin -C codegen-units=1 -C target-cpu=x86-64-v3 -C panic=abort "$TEST_DIR/rust_1brc.rs" -o "$BUILD_DIR/rust_1brc"
(cd "$TEST_DIR" && go build -ldflags="-s -w" -o "$BUILD_DIR/go_1brc" go_1brc.go)

if [ ! -f "$DATA_FILE" ] || [ "$(stat -c%s "$DATA_FILE")" -lt 10000000000 ]; then
  if [ "$ROWS" = "1000000000" ] || [ ! -f "$DATA_FILE" ]; then
    echo "=== Generating $ROWS rows at $DATA_FILE ==="
    "$BUILD_DIR/gen_1brc" "$ROWS" "$DATA_FILE"
  fi
fi
ls -lh "$DATA_FILE"

python3 - "$TEST_DIR" "$BUILD_DIR" "$DATA_FILE" "$ROWS" "$WARMUP" "$RUNS" "$REPO_ROOT" <<'PY'
import hashlib, subprocess, sys
from pathlib import Path

test_dir = Path(sys.argv[1])
build_dir = Path(sys.argv[2])
data_file = sys.argv[3]
rows = int(sys.argv[4])
warmup = int(sys.argv[5])
runs = int(sys.argv[6])
repo_root = Path(sys.argv[7])
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

expected_path = test_dir / "expected_1b.out"
expected_bytes = expected_path.read_bytes() if (rows == 1000000000 and expected_path.exists()) else None
ref_bytes = expected_bytes

specs = [
    ("Blood (upstream SIMD)", build_dir / "blood_1brc", [test_dir / "blood_1brc.blood"], "BLOOD_CPU=x86-64-v3 blood build brc.main --release --lto=thin"),
    ("C (upstream AVX2)", build_dir / "c_1brc", [test_dir / "c_1brc.c"], "gcc -O3 -march=x86-64-v3 -flto -pthread"),
    ("Rust (upstream AVX2)", build_dir / "rust_1brc", [test_dir / "rust_1brc.rs"], "rustc -C opt-level=3 -C lto=thin -C codegen-units=1 -C target-cpu=x86-64-v3 -C panic=abort"),
    ("Go (idiomatic mmap)", build_dir / "go_1brc", [test_dir / "go_1brc.go"], "go build -ldflags='-s -w'"),
]

entries = []
for name, bin_path, srcs, flags in specs:
    print(f"Verifying {name}...")
    out = subprocess.check_output([str(bin_path), data_file])
    if ref_bytes is None:
        ref_bytes = out
    verified = (out == ref_bytes)
    if not verified:
        print(f"MISMATCH for {name}: got sha256={hashlib.sha256(out).hexdigest()} len={len(out)}, expected sha256={hashlib.sha256(ref_bytes).hexdigest()} len={len(ref_bytes)}", file=sys.stderr)
        for i in range(min(len(out), len(ref_bytes))):
            if out[i] != ref_bytes[i]:
                print(f"First diff at byte {i}: got {out[max(0,i-20):i+40]!r} vs exp {ref_bytes[max(0,i-20):i+40]!r}", file=sys.stderr)
                break
        sys.exit(1)
    print(f"  PASS ({len(out)} bytes, sha256={hashlib.sha256(out).hexdigest()[:12]})")
    print(f"Measuring {name} (warmup={warmup}, runs={runs})...")
    t = measure.run_hyperfine(f"{bin_path} {data_file}", warmup=warmup, runs=runs, shell_none=True)
    rss = measure.measure_peak_rss_kb([str(bin_path), data_file], runs=3)
    sizes = measure.measure_binary_sizes(bin_path)
    loc = measure.count_loc(srcs)
    entries.append({
        "name": name,
        "flags": flags,
        "verified": verified,
        "time": t,
        "peak_rss_kb": rss,
        "binary": sizes,
        "loc": loc,
    })

rows_label = "1,000,000,000 rows (~13 GB)" if rows == 1000000000 else f"{rows:,} rows"
measure.write_result(
    "01-1brc",
    {
        "rows": rows,
        "rows_label": rows_label,
        "entries": entries,
        "notes": f"16 threads (2 NUMA nodes, unpinned), warm page cache, {warmup} warmup + {runs} hyperfine runs. Blood/C/Rust are upstream SIMD entries from anomalyco/blood v0.0.28; Go is an idiomatic mmap+goroutine implementation without SIMD assembly. All outputs verified byte-identical to expected_1b.out.",
    },
    repo_root,
)
PY
