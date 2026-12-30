#!/usr/bin/env python3
"""Concurrency sweep driver for test 04 (stream proxy).

Reuses the test 04 measurement procedure from run.sh unchanged (same warmup,
same load generator invocation, same /proc VmHWM and utime+stime accounting,
same verification) and varies only the stream count. Writes one JSON line per
run to --out as it goes, so a partial sweep is never lost.
"""
import argparse
import json
import os
import socket
import subprocess
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--repo-root", required=True)
ap.add_argument("--test-dir", required=True)
ap.add_argument("--build-dir", required=True)
ap.add_argument("--levels", default="64,128,256,512,1024,2048")
ap.add_argument("--reps", type=int, default=5)
ap.add_argument("--langs", default="blood,rust,go")
ap.add_argument("--chunks", type=int, default=300)
ap.add_argument("--interval-ms", type=int, default=100)
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--upstream-port", type=int, default=29100)
ap.add_argument("--proxy-port", type=int, default=29180)
ap.add_argument("--label", default="sweep")
ap.add_argument("--out", required=True)
args = ap.parse_args()

build_dir = args.build_dir
levels = [int(x) for x in args.levels.split(",")]
langs = args.langs.split(",")
chunks = args.chunks
interval_ms = args.interval_ms
workers = args.workers
up_port = args.upstream_port
px_port = args.proxy_port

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
    after = stat.rsplit(")", 1)[1].strip().split()
    utime = int(after[11])
    stime = int(after[12])
    return vm_hwm_kb, (utime + stime) / clk_tck


def wait_health(port, timeout_s=15.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return True
        except Exception:
            time.sleep(0.05)
    raise RuntimeError(f"Timed out waiting for 127.0.0.1:{port}")


def fd_limits():
    import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    return {"soft": soft, "hard": hard}


loadgen = str(Path(build_dir) / "loadgen")
upstream_url = f"http://127.0.0.1:{up_port}"
proxy_url = f"http://127.0.0.1:{px_port}"

NAMES = {
    "blood": "Blood (pkg/http)",
    "rust": "Rust (tokio + hyper 1)",
    "go": "Go (net/http ReverseProxy)",
}


def proxy_cmd(lang, streams):
    b = Path(build_dir)
    if lang == "blood":
        return [str(b / "blood_proxy"), "--serve", "--upstream", upstream_url, "--port", str(px_port),
                "--streams", str(streams), "--workers", str(workers)]
    if lang == "rust":
        return [str(b / "rust_proxy"), "--upstream", upstream_url, "--port", str(px_port), "--workers", str(workers)]
    if lang == "go":
        return [str(b / "go_proxy"), "-upstream", upstream_url, "-port", str(px_port), "-workers", str(workers)]
    raise ValueError(lang)


out = open(args.out, "a", buffering=1)
seq = 0

up_proc = subprocess.Popen(
    [loadgen, "-mode", "upstream", "-addr", f"127.0.0.1:{up_port}"],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
)
try:
    wait_health(up_port)
    for cycle in range(args.reps):
        k = cycle % len(langs)
        order = langs[k:] + langs[:k]
        for streams in levels:
            for pos, lang in enumerate(order):
                seq += 1
                rec = {
                    "label": args.label,
                    "seq": seq,
                    "cycle": cycle + 1,
                    "position": pos + 1,
                    "order": order,
                    "lang": lang,
                    "name": NAMES[lang],
                    "streams": streams,
                    "chunks": chunks,
                    "interval_ms": interval_ms,
                    "workers": workers,
                    "fd_limits": fd_limits(),
                    "loadavg_before": os.getloadavg(),
                    "started_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                }
                px_proc = None
                try:
                    px_proc = subprocess.Popen(proxy_cmd(lang, streams), stdout=subprocess.PIPE,
                                               stderr=subprocess.PIPE, text=True)
                    try:
                        wait_health(px_port)
                    except RuntimeError as e:
                        rc = px_proc.poll()
                        err = ""
                        if rc is not None:
                            err = (px_proc.stderr.read() or "")[-2000:]
                        raise RuntimeError(f"proxy did not start (exit={rc}): {e}; stderr: {err}")
                    w = subprocess.run(
                        [loadgen, "-mode", "client", "-proxy", proxy_url, "-streams", "16", "-chunks", "5",
                         "-interval-ms", "20", "-ramp", "16"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=120,
                    )
                    if w.returncode != 0:
                        raise RuntimeError(f"warmup failed rc={w.returncode}: {w.stderr[-2000:]}")
                    _, cpu_before = read_proc_metrics(px_proc.pid)
                    t0 = time.monotonic()
                    p = subprocess.run(
                        [loadgen, "-mode", "client", "-proxy", proxy_url, "-streams", str(streams),
                         "-chunks", str(chunks), "-interval-ms", str(interval_ms), "-ramp", "64"],
                        capture_output=True, text=True, timeout=600,
                    )
                    rec["wall_s"] = round(time.monotonic() - t0, 3)
                    res = None
                    try:
                        res = json.loads(p.stdout.strip().splitlines()[-1])
                    except Exception:
                        pass
                    if res is None:
                        raise RuntimeError(f"loadgen rc={p.returncode} produced no JSON; stderr: {p.stderr[-2000:]}")
                    vm_hwm_kb, cpu_after = read_proc_metrics(px_proc.pid)
                    rec.update({
                        "ok": p.returncode == 0 and bool(res["verified"]),
                        "loadgen_rc": p.returncode,
                        "verified": bool(res["verified"]),
                        "passed_streams": res["passed_streams"],
                        "peak_open": res["peak_open"],
                        "total_tokens": res["total_tokens"],
                        "expected_tokens": res["expected_tokens"],
                        "elapsed_s": round(res["elapsed_s"], 3),
                        "peak_rss_kb": vm_hwm_kb,
                        "cpu_s": round(cpu_after - cpu_before, 3),
                        "latency_p50_ms": round(res["latency_p50_ms"], 3),
                        "latency_p95_ms": round(res["latency_p95_ms"], 3),
                        "latency_p99_ms": round(res["latency_p99_ms"], 3),
                        "latency_max_ms": round(res["latency_max_ms"], 3),
                        "first_error": res.get("first_error", ""),
                    })
                    if px_proc.poll() is not None:
                        rec["ok"] = False
                        rec["proxy_exited"] = px_proc.returncode
                except Exception as e:
                    rec["ok"] = False
                    rec["error"] = str(e)[:3000]
                finally:
                    if px_proc is not None:
                        px_proc.terminate()
                        try:
                            px_proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            px_proc.kill()
                            px_proc.wait()
                rec["loadavg_after"] = os.getloadavg()
                out.write(json.dumps(rec) + "\n")
                if rec.get("ok"):
                    print(f"[{seq}] c{cycle+1} {streams:>5} {lang:<5} ok  p50={rec['latency_p50_ms']:.3f} "
                          f"p95={rec['latency_p95_ms']:.3f} p99={rec['latency_p99_ms']:.3f} max={rec['latency_max_ms']:.3f} "
                          f"cpu={rec['cpu_s']:.2f}s rss={rec['peak_rss_kb']/1024:.1f}MiB load={rec['loadavg_before'][0]:.2f}",
                          flush=True)
                else:
                    print(f"[{seq}] c{cycle+1} {streams:>5} {lang:<5} FAIL {rec.get('error') or rec.get('first_error') or rec}",
                          flush=True)
                time.sleep(0.5)
finally:
    up_proc.terminate()
    try:
        up_proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        up_proc.kill()
        up_proc.wait()
    out.close()
