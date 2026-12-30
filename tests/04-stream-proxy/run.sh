#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/../../harness/common.sh"

TEST_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

ulimit -n 16384 2>/dev/null || ulimit -n 8192 2>/dev/null || true

STREAMS="${STREAMS:-1024}"
CHUNKS="${CHUNKS:-300}"
INTERVAL_MS="${INTERVAL_MS:-100}"
WORKERS="${WORKERS:-4}"
UPSTREAM_PORT="${UPSTREAM_PORT:-29100}"
PROXY_PORT="${PROXY_PORT:-29180}"

echo "==> Building 04-stream-proxy implementations"
(cd "$TEST_DIR/loadgen" && go build -ldflags='-s -w' -o "$BUILD_DIR/loadgen" .)
(cd "$TEST_DIR/blood" && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/blood_proxy")
(cd "$TEST_DIR/go" && go build -ldflags='-s -w' -o "$BUILD_DIR/go_proxy" .)
(cd "$TEST_DIR/rust" && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release)
cp "$TEST_DIR/rust/target/release/rust_proxy" "$BUILD_DIR/rust_proxy"

echo "==> Running 04-stream-proxy benchmark (${STREAMS} streams x ${CHUNKS} tokens @ ${INTERVAL_MS}ms, ${WORKERS} workers)"
python3 - "$REPO_ROOT" "$TEST_DIR" "$BUILD_DIR" "$STREAMS" "$CHUNKS" "$INTERVAL_MS" "$WORKERS" "$UPSTREAM_PORT" "$PROXY_PORT" <<'PY'
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

repo_root, test_dir, build_dir, streams_s, chunks_s, interval_s, workers_s, up_port_s, px_port_s = sys.argv[1:10]
streams = int(streams_s)
chunks = int(chunks_s)
interval_ms = int(interval_s)
workers = int(workers_s)
up_port = int(up_port_s)
px_port = int(px_port_s)

sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])

def read_proc_metrics(pid):
    vm_hwm_kb = None
    with open(f"/proc/{pid}/status") as f:
        for line in f:
            if line.startswith("VmHWM:"):
                vm_hwm_kb = int(line.split()[1])
                break
    with open(f"/proc/{pid}/stat") as f:
        stat = f.read()
    # Fields after the closing ')' of comm
    after = stat.rsplit(")", 1)[1].strip().split()
    utime = int(after[11])
    stime = int(after[12])
    cpu_s = (utime + stime) / clk_tck
    return vm_hwm_kb, cpu_s

import socket
def wait_health(url, timeout_s=15.0):
    port = int(url.split(":")[2].split("/")[0])
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return True
        except Exception:
            time.sleep(0.05)
    raise RuntimeError(f"Timed out waiting for 127.0.0.1:{port}")

loadgen = str(Path(build_dir) / "loadgen")
upstream_url = f"http://127.0.0.1:{up_port}"
proxy_url = f"http://127.0.0.1:{px_port}"

# Start shared fake SSE upstream
up_proc = subprocess.Popen(
    [loadgen, "-mode", "upstream", "-addr", f"127.0.0.1:{up_port}"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
)
try:
    wait_health(f"{upstream_url}/health")

    specs = [
        (
            "Blood (pkg/http)",
            "blood_proxy",
            [str(Path(build_dir) / "blood_proxy"), "--serve", "--upstream", upstream_url, "--port", str(px_port), "--streams", str(streams), "--workers", str(workers)],
            "BLOOD_CPU=x86-64-v3 blood build --release --lto=thin",
            [f"{test_dir}/blood/src/main.blood"],
        ),
        (
            "Rust (tokio + hyper 1)",
            "rust_proxy",
            [str(Path(build_dir) / "rust_proxy"), "--upstream", upstream_url, "--port", str(px_port), "--workers", str(workers)],
            "cargo build --release (RUSTFLAGS=-C target-cpu=x86-64-v3, lto=thin, cgu=1, panic=abort)",
            [f"{test_dir}/rust/src/main.rs"],
        ),
        (
            "Go (net/http ReverseProxy)",
            "go_proxy",
            [str(Path(build_dir) / "go_proxy"), "-upstream", upstream_url, "-port", str(px_port), "-workers", str(workers)],
            "go build -ldflags='-s -w'",
            [f"{test_dir}/go/main.go"],
        ),
    ]

    entries = []
    for name, bin_name, cmd, flags, src_paths in specs:
        print(f"  -> Testing {name}...")
        px_proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            wait_health(f"{proxy_url}/health")
            # Warmup: 16 streams x 5 tokens
            subprocess.run(
                [loadgen, "-mode", "client", "-proxy", proxy_url, "-streams", "16", "-chunks", "5", "-interval-ms", "20", "-ramp", "16"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            )
            _, cpu_before = read_proc_metrics(px_proc.pid)

            p = subprocess.run(
                [loadgen, "-mode", "client", "-proxy", proxy_url, "-streams", str(streams), "-chunks", str(chunks), "-interval-ms", str(interval_ms), "-ramp", "64"],
                capture_output=True, text=True, check=True
            )
            res = json.loads(p.stdout.strip())
            vm_hwm_kb, cpu_after = read_proc_metrics(px_proc.pid)
            cpu_s = round(cpu_after - cpu_before, 3)
            rss_per_stream_kb = round(vm_hwm_kb / streams, 2) if vm_hwm_kb else None
            bins = measure.measure_binary_sizes(str(Path(build_dir) / bin_name))
            loc = measure.count_loc(src_paths)
            entries.append({
                "name": name,
                "flags": flags,
                "verified": bool(res["verified"]),
                "streams": res["streams"],
                "passed_streams": res["passed_streams"],
                "peak_open": res["peak_open"],
                "total_tokens": res["total_tokens"],
                "elapsed_s": round(res["elapsed_s"], 3),
                "peak_rss_kb": vm_hwm_kb,
                "rss_per_stream_kb": rss_per_stream_kb,
                "cpu_s": cpu_s,
                "latency_p50_ms": round(res["latency_p50_ms"], 3),
                "latency_p99_ms": round(res["latency_p99_ms"], 3),
                "latency_max_ms": round(res["latency_max_ms"], 3),
                "binary": bins,
                "loc": loc,
            })
            print(
                f"     {name}: verified={res['verified']} peak_open={res['peak_open']} tokens={res['total_tokens']} "
                f"rss={vm_hwm_kb/1024:.1f} MiB ({rss_per_stream_kb:.1f} KiB/stream) cpu={cpu_s:.3f}s "
                f"p50={res['latency_p50_ms']:.3f}ms p99={res['latency_p99_ms']:.3f}ms stripped={bins['stripped_bytes']/1024:.1f} KiB"
            )
        finally:
            px_proc.terminate()
            try:
                px_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                px_proc.kill()
                px_proc.wait()
        time.sleep(0.5)

    if streams >= 1024:
        measure.write_result(
            "04-stream-proxy",
            {
                "config": {
                    "streams": streams,
                    "chunks_per_stream": chunks,
                    "interval_ms": interval_ms,
                    "total_tokens": streams * chunks,
                    "workers": workers,
                },
                "entries": entries,
                "notes": f"{streams} concurrent SSE streams x {chunks} tokens @ {interval_ms} ms ({streams*chunks:,} total tokens) through each proxy pinned to {workers} worker threads, driven by one shared Go upstream + load generator. Every token carries a nanosecond timestamp verified for exact stream ID, sequential order, and end-to-end proxy latency. Peak RSS is kernel VmHWM from /proc/<pid>/status; CPU time is utime+stime delta across the timed load run. Blood uses upstream anomalyco/blood examples/llm-gateway (which also includes its self-test harness in LOC). C was skipped because implementing a fair HTTP/1.1 chunked streaming reverse proxy with connection pooling in raw C/epoll without a full web-server framework is out of proportion for a single-file benchmark.",
            },
            repo_root,
        )
finally:
    up_proc.terminate()
    try:
        up_proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        up_proc.kill()
        up_proc.wait()
PY
