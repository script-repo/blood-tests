#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"

TEST_DIR="$REPO_ROOT/tests/02-hello-coldstart"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

echo "=== Building 02-hello-coldstart ==="
(cd "$TEST_DIR" && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/hello_blood")
clang -O3 -march=x86-64-v3 -flto "$TEST_DIR/main.c" -o "$BUILD_DIR/hello_c_dyn"
gcc -O3 -march=x86-64-v3 -static "$TEST_DIR/main.c" -o "$BUILD_DIR/hello_c_static"
rustc -C opt-level=3 -C lto=thin -C codegen-units=1 -C panic=abort -C target-cpu=x86-64-v3 "$TEST_DIR/main.rs" -o "$BUILD_DIR/hello_rust"
(cd "$TEST_DIR" && go build -ldflags="-s -w" -o "$BUILD_DIR/hello_go" main.go)

python3 - "$TEST_DIR" "$BUILD_DIR" "$REPO_ROOT" <<'PY'
import subprocess, sys
from pathlib import Path

test_dir = Path(sys.argv[1])
build_dir = Path(sys.argv[2])
repo_root = Path(sys.argv[3])
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

EXPECTED = "hello, world\n"
specs = [
    ("Blood", build_dir / "hello_blood", [test_dir / "main.blood"], "BLOOD_CPU=x86-64-v3 blood build --release --lto=thin"),
    ("C (dynamic, clang)", build_dir / "hello_c_dyn", [test_dir / "main.c"], "clang -O3 -march=x86-64-v3 -flto"),
    ("C (static, gcc)", build_dir / "hello_c_static", [test_dir / "main.c"], "gcc -O3 -march=x86-64-v3 -static"),
    ("Rust", build_dir / "hello_rust", [test_dir / "main.rs"], "rustc -C opt-level=3 -C lto=thin -C codegen-units=1 -C panic=abort -C target-cpu=x86-64-v3"),
    ("Go", build_dir / "hello_go", [test_dir / "main.go"], "go build -ldflags='-s -w'"),
]

entries = []
for name, bin_path, srcs, flags in specs:
    out = subprocess.check_output([str(bin_path)], text=True)
    verified = (out == EXPECTED)
    assert verified, f"{name} output mismatch: {out!r}"
    print(f"Measuring {name}...")
    t = measure.run_hyperfine(str(bin_path), warmup=10, runs=200, shell_none=True)
    rss = measure.measure_peak_rss_kb([str(bin_path)], runs=5)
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

measure.write_result(
    "02-hello-coldstart",
    {
        "entries": entries,
        "notes": "hyperfine -N (no shell), 10 warmups, 200 runs; peak RSS is median of 5 runs under /usr/bin/time -v.",
    },
    repo_root,
)
PY
