#!/usr/bin/env python3
"""Shared MCP stdio benchmark driver: cold start + 10k tool-call throughput + peak RSS."""
import json
import statistics
import subprocess
import sys
import time


def read_vm_hwm_kb(pid: int):
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
    except Exception:
        pass
    return None


def send_msg(proc, obj):
    proc.stdin.write((json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8"))
    proc.stdin.flush()


def recv_msg(proc):
    line = proc.stdout.readline()
    if not line:
        err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        raise RuntimeError(f"EOF from MCP server; stderr={err!r}")
    return json.loads(line.decode("utf-8"))


INIT_REQ = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "blood-tests-driver", "version": "0.1.0"},
    },
}
INIT_NOTIF = {"jsonrpc": "2.0", "method": "notifications/initialized"}
LIST_REQ = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}


def measure_cold_start(cmd, runs=30, warmup=3):
    times = []
    for i in range(warmup + runs):
        t0 = time.perf_counter()
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            send_msg(proc, INIT_REQ)
            r1 = recv_msg(proc)
            if "result" not in r1:
                raise RuntimeError(f"initialize failed: {r1}")
            send_msg(proc, INIT_NOTIF)
            send_msg(proc, LIST_REQ)
            r2 = recv_msg(proc)
            t1 = time.perf_counter()
            tools = {t["name"] for t in r2.get("result", {}).get("tools", [])}
            if not {"add", "echo", "word_count"}.issubset(tools):
                raise RuntimeError(f"missing tools: {tools}")
            if i >= warmup:
                times.append(t1 - t0)
        finally:
            try:
                proc.stdin.close()
            except Exception:
                pass
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    return {
        "median_s": statistics.median(times),
        "mean_s": statistics.mean(times),
        "stddev_s": statistics.stdev(times) if len(times) > 1 else 0.0,
        "min_s": min(times),
        "max_s": max(times),
        "runs": runs,
        "warmup": warmup,
    }


def measure_throughput(cmd, calls=10000):
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        send_msg(proc, INIT_REQ)
        r1 = recv_msg(proc)
        assert "result" in r1, f"init failed: {r1}"
        send_msg(proc, INIT_NOTIF)
        send_msg(proc, LIST_REQ)
        r2 = recv_msg(proc)
        tools = {t["name"] for t in r2.get("result", {}).get("tools", [])}
        assert {"add", "echo", "word_count"}.issubset(tools), f"missing tools: {tools}"

        # Warmup 50 calls
        for i in range(50):
            send_msg(proc, {"jsonrpc": "2.0", "id": 100 + i, "method": "tools/call", "params": {"name": "add", "arguments": {"a": i, "b": 1}}})
            _ = recv_msg(proc)

        t0 = time.perf_counter()
        req_id = 1000
        for i in range(calls):
            req_id += 1
            kind = i % 3
            if kind == 0:
                a, b = i, (i * 7) % 1000
                expected = str(a + b)
                req = {"jsonrpc": "2.0", "id": req_id, "method": "tools/call", "params": {"name": "add", "arguments": {"a": a, "b": b}}}
            elif kind == 1:
                s = f"hello-blood-mcp-{i}"
                expected = s
                req = {"jsonrpc": "2.0", "id": req_id, "method": "tools/call", "params": {"name": "echo", "arguments": {"text": s}}}
            else:
                s = f"the quick brown fox jumps over {i} lazy dogs"
                expected = "9"
                req = {"jsonrpc": "2.0", "id": req_id, "method": "tools/call", "params": {"name": "word_count", "arguments": {"text": s}}}
            send_msg(proc, req)
            resp = recv_msg(proc)
            if resp.get("id") != req_id:
                raise RuntimeError(f"id mismatch: {resp}")
            content = resp.get("result", {}).get("content", [])
            got = content[0].get("text") if content else None
            if got != expected:
                raise RuntimeError(f"call {i} mismatch: got={got!r} expected={expected!r} resp={resp}")
        elapsed = time.perf_counter() - t0
        rss_kb = read_vm_hwm_kb(proc.pid)
        return {
            "calls": calls,
            "elapsed_s": round(elapsed, 4),
            "calls_per_sec": round(calls / elapsed, 1),
            "peak_rss_kb": rss_kb,
            "verified": True,
        }
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    mode = sys.argv[1]
    cmd = sys.argv[2:]
    if mode == "cold":
        print(json.dumps(measure_cold_start(cmd)))
    elif mode == "throughput":
        print(json.dumps(measure_throughput(cmd, calls=10000)))
    elif mode == "smoke":
        print(json.dumps(measure_throughput(cmd, calls=30)))
    else:
        raise SystemExit(f"unknown mode {mode}")
