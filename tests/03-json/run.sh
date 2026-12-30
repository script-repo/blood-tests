#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../../harness/common.sh"

TEST_DIR="$(cd "$(dirname "$0")" && pwd)"
DATA_DIR="$REPO_ROOT/data/03-json"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR" "$DATA_DIR"

LARGE="$DATA_DIR/events.json"
SMALL="$DATA_DIR/small_docs.ndjson"
if [[ ! -f "$LARGE" || ! -f "$SMALL" ]]; then
  python3 "$TEST_DIR/gen_data.py" "$DATA_DIR" 320000 1000
fi

echo "==> Building 03-json implementations"
(cd "$TEST_DIR/blood" && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/blood_json")
gcc -O3 -march=x86-64-v3 -flto "$TEST_DIR/c/main.c" "$TEST_DIR/c/vendor/yyjson.c" -o "$BUILD_DIR/c_json"
(cd "$TEST_DIR/rust" && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release)
cp "$TEST_DIR/rust/target/release/rust_json" "$BUILD_DIR/rust_json"
(cd "$TEST_DIR/go" && go build -ldflags='-s -w' -o "$BUILD_DIR/go_json" .)

echo "==> Measuring and verifying 03-json"
python3 - "$REPO_ROOT" "$TEST_DIR" "$BUILD_DIR" "$LARGE" "$SMALL" <<'PY'
import hashlib
import subprocess
import sys
from pathlib import Path

repo_root, test_dir, build_dir, large, small = sys.argv[1:6]
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

orig_sha = sha256_file(large)
large_bytes = Path(large).stat().st_size
small_bytes = Path(small).stat().st_size

specs = [
    ("Blood (std.json)", "blood_json", "BLOOD_CPU=x86-64-v3 blood build --release --lto=thin", [f"{test_dir}/blood/main.blood"]),
    ("C (yyjson 0.10.0)", "c_json", "gcc -O3 -march=x86-64-v3 -flto", [f"{test_dir}/c/main.c"]),
    ("Rust (serde_json)", "rust_json", "cargo build --release (RUSTFLAGS=-C target-cpu=x86-64-v3, lto=thin, cgu=1, panic=abort)", [f"{test_dir}/rust/src/main.rs"]),
    ("Go (encoding/json)", "go_json", "go build -ldflags='-s -w'", [f"{test_dir}/go/main.go"]),
]

expected_summary = None
entries = []
for name, bin_name, flags, src_paths in specs:
    bin_path = str(Path(build_dir) / bin_name)
    verify_path = str(Path(build_dir) / f"verify_{bin_name}.json")
    p = subprocess.run([bin_path, large, small, "--verify-out", verify_path], capture_output=True, text=True, check=True)
    summary = p.stdout.strip()
    out_sha = sha256_file(verify_path)
    Path(verify_path).unlink(missing_ok=True)
    if expected_summary is None:
        expected_summary = summary
    verified = (summary == expected_summary) and (out_sha == orig_sha)
    if not verified:
        raise RuntimeError(f"Verification failed for {name}: summary={summary}, sha={out_sha} vs {orig_sha}")

    t = measure.run_hyperfine(f"{bin_path} {large} {small}", warmup=2, runs=10, shell_none=True)
    rss = measure.measure_peak_rss_kb([bin_path, large, small], runs=3)
    bins = measure.measure_binary_sizes(bin_path)
    loc = measure.count_loc(src_paths)
    total_mb = (large_bytes + small_bytes) / (1024 * 1024)
    entries.append({
        "name": name,
        "flags": flags,
        "verified": verified,
        "time": t,
        "throughput_mib_s": round(total_mb / t["median_s"], 1),
        "peak_rss_kb": rss,
        "binary": bins,
        "loc": loc,
    })
    print(f"  {name}: median={t['median_s']:.3f}s ({total_mb/t['median_s']:.1f} MiB/s), rss={rss/1024:.1f} MiB, stripped={bins['stripped_bytes']/1024:.1f} KiB, loc={loc}")

measure.write_result(
    "03-json",
    {
        "dataset": {
            "large_file_bytes": large_bytes,
            "large_events": 320000,
            "small_file_bytes": small_bytes,
            "small_docs": 1000,
            "sha256": orig_sha,
        },
        "entries": entries,
        "notes": "Each binary parses a 76.55 MiB JSON file (320,000 typed Event structs), aggregates 6 fields, re-serializes the full struct back to compact JSON, then parses, aggregates, and re-serializes 1,000 small NDJSON documents. All 4 implementations produced identical aggregate summaries and byte-identical re-serialized JSON (matching original SHA-256). C LOC excludes vendored yyjson.c/yyjson.h. hyperfine -N, 2 warmups, 10 runs; peak RSS median of 3 runs under /usr/bin/time -v.",
    },
    repo_root,
)
PY
