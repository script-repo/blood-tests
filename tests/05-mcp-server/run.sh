#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../../harness/common.sh"

TEST_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

echo "==> Building 05-mcp-server implementations"
(cd "$TEST_DIR/blood" && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/blood_mcp")
(cd "$TEST_DIR/rust" && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release)
cp "$TEST_DIR/rust/target/release/rust_mcp" "$BUILD_DIR/rust_mcp"
(cd "$TEST_DIR/go" && go build -ldflags='-s -w' -o "$BUILD_DIR/go_mcp" .)
if [[ ! -d "$TEST_DIR/ts/node_modules" ]]; then
  (cd "$TEST_DIR/ts" && npm install --silent --no-audit --no-fund)
fi

echo "==> Measuring 05-mcp-server (cold start + 10,000 tool calls + peak RSS)"
python3 - "$REPO_ROOT" "$TEST_DIR" "$BUILD_DIR" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

repo_root, test_dir, build_dir = sys.argv[1:4]
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

def dir_size_bytes(path: Path) -> int:
    total = 0
    for p in path.rglob("*"):
        if p.is_file() and not p.is_symlink():
            total += p.stat().st_size
    return total

driver = str(Path(test_dir) / "driver.py")
specs = [
    (
        "Blood (pkg/mcp)",
        [str(Path(build_dir) / "blood_mcp")],
        str(Path(build_dir) / "blood_mcp"),
        "BLOOD_CPU=x86-64-v3 blood build --release --lto=thin",
        [f"{test_dir}/blood/main.blood"],
    ),
    (
        "Rust (rmcp 3.17)",
        [str(Path(build_dir) / "rust_mcp")],
        str(Path(build_dir) / "rust_mcp"),
        "cargo build --release (RUSTFLAGS=-C target-cpu=x86-64-v3, lto=thin, cgu=1, panic=abort)",
        [f"{test_dir}/rust/src/main.rs"],
    ),
    (
        "Go (mcp-go 1.10)",
        [str(Path(build_dir) / "go_mcp")],
        str(Path(build_dir) / "go_mcp"),
        "go build -ldflags='-s -w'",
        [f"{test_dir}/go/main.go"],
    ),
    (
        "TypeScript (@modelcontextprotocol/sdk, Node 26)",
        ["node", f"{test_dir}/ts/server.ts"],
        None,
        "node server.ts (Node 26 native TypeScript strip-types)",
        [f"{test_dir}/ts/server.ts"],
    ),
]

entries = []
for name, cmd, bin_path, flags, src_paths in specs:
    cold_p = subprocess.run(["python3", driver, "cold", *cmd], capture_output=True, text=True, check=True)
    cold = json.loads(cold_p.stdout.strip())
    thr_p = subprocess.run(["python3", driver, "throughput", *cmd], capture_output=True, text=True, check=True)
    thr = json.loads(thr_p.stdout.strip())

    if bin_path is not None:
        bins = measure.measure_binary_sizes(bin_path)
        size_label = f"{bins['stripped_bytes']/1024:.1f} KiB"
    else:
        nm_bytes = dir_size_bytes(Path(test_dir) / "ts" / "node_modules") + Path(f"{test_dir}/ts/server.ts").stat().st_size
        bins = {"unstripped_bytes": nm_bytes, "stripped_bytes": nm_bytes, "note": "node_modules + server.ts (excludes Node 26 runtime binary)"}
        size_label = f"{nm_bytes/(1024*1024):.2f} MiB (node_modules)"

    loc = measure.count_loc(src_paths)
    entries.append({
        "name": name,
        "flags": flags,
        "verified": bool(thr["verified"]),
        "cold_start": cold,
        "throughput": {
            "calls": thr["calls"],
            "elapsed_s": thr["elapsed_s"],
            "calls_per_sec": thr["calls_per_sec"],
        },
        "peak_rss_kb": thr["peak_rss_kb"],
        "binary": bins,
        "loc": loc,
    })
    print(
        f"  {name}: cold={cold['median_s']*1000:.2f}ms, thr={thr['calls_per_sec']:.0f} calls/s, "
        f"rss={thr['peak_rss_kb']/1024:.1f} MiB, size={size_label}, loc={loc}"
    )

measure.write_result(
    "05-mcp-server",
    {
        "protocol_version": "2025-06-18",
        "calls": 10000,
        "entries": entries,
        "notes": "All 4 servers expose the identical 3 tools (add, echo, word_count) over stdio using MCP protocol 2025-06-18. Cold start is median of 30 spawns (3 warmups) from process spawn through initialize + notifications/initialized + tools/list response. Throughput is 10,000 sequential verified tool calls (every response checked for exact match) driven by one shared Python driver (driver.py); peak RSS is kernel VmHWM from /proc/<pid>/status at the end of the 10k-call session. TypeScript install size reports node_modules + server.ts and excludes the Node 26 runtime binary itself.",
    },
    repo_root,
)
PY
