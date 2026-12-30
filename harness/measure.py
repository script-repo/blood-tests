#!/usr/bin/env python3
"""Shared measurement utilities for blood-tests."""
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def run_cmd(cmd, env=None):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def first_line(cmd):
    rc, out, err = run_cmd(cmd)
    txt = out or err
    return txt.splitlines()[0] if txt else "unknown"


def get_machine_info():
    cpu_model = "unknown"
    numa_nodes = 1
    threads = os.cpu_count() or 1
    try:
        rc, out, _ = run_cmd(["lscpu"])
        if rc == 0:
            for line in out.splitlines():
                if line.startswith("Model name:"):
                    cpu_model = line.split(":", 1)[1].strip()
                elif line.startswith("NUMA node(s):"):
                    numa_nodes = int(line.split(":", 1)[1].strip())
    except Exception:
        pass
    mem_gib = 0.0
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    mem_gib = round(kb / (1024 * 1024), 1)
                    break
    except Exception:
        pass
    git_sha = first_line(["git", "rev-parse", "--short", "HEAD"])
    return {
        "host": "lab-hp",
        "os": platform.platform(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "cpu_model": cpu_model,
        "threads": threads,
        "numa_nodes": numa_nodes,
        "ram_gib": mem_gib,
        "git_commit": git_sha,
    }


def get_toolchains():
    tools = {}
    for name, cmd in [
        ("blood", ["blood", "--version"]),
        ("clang", ["clang", "--version"]),
        ("gcc", ["gcc", "--version"]),
        ("rustc", ["rustc", "--version"]),
        ("go", ["go", "version"]),
        ("hyperfine", ["hyperfine", "--version"]),
        ("node", ["node", "--version"]),
        ("blood-browser", ["blood-browser", "version"]),
    ]:
        if shutil.which(cmd[0]):
            tools[name] = first_line(cmd)
    return tools


def count_loc(paths):
    """Count non-empty, non-comment lines across source files."""
    total = 0
    for p in paths:
        in_block = False
        is_blood = str(p).endswith(".blood")
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            for raw in f:
                s = raw.strip()
                if not s:
                    continue
                if not is_blood:
                    if in_block:
                        if "*/" in s:
                            in_block = False
                            after = s.split("*/", 1)[1].strip()
                            if not after or after.startswith("//"):
                                continue
                        else:
                            continue
                    if s.startswith("/*"):
                        if "*/" not in s:
                            in_block = True
                            continue
                        after = s.split("*/", 1)[1].strip()
                        if not after or after.startswith("//"):
                            continue
                if s.startswith("//") or (s.startswith("#") and str(p).endswith(".py")):
                    continue
                total += 1
    return total


def measure_peak_rss_kb(cmd_list, runs=3):
    """Run command under /usr/bin/time -v and return median peak RSS in KiB."""
    vals = []
    for _ in range(runs):
        p = subprocess.run(
            ["/usr/bin/time", "-v"] + cmd_list,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        if p.returncode != 0:
            raise RuntimeError(f"Command failed ({p.returncode}): {cmd_list}\n{p.stderr}")
        m = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", p.stderr)
        if m:
            vals.append(int(m.group(1)))
    vals.sort()
    return vals[len(vals) // 2] if vals else None


def measure_binary_sizes(bin_path):
    """Return unstripped and stripped byte sizes (stripping a temp copy)."""
    p = Path(bin_path)
    unstripped = p.stat().st_size
    stripped = unstripped
    strip_bin = shutil.which("strip")
    if strip_bin:
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            tmp = Path(tf.name)
        try:
            shutil.copy2(p, tmp)
            rc, _, _ = run_cmd([strip_bin, str(tmp)])
            if rc == 0:
                stripped = tmp.stat().st_size
        finally:
            tmp.unlink(missing_ok=True)
    return {"unstripped_bytes": unstripped, "stripped_bytes": stripped}


def run_hyperfine(cmd_str, warmup=2, runs=10, shell_none=False):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        out_json = Path(tf.name)
    try:
        args = [
            "hyperfine",
            "--warmup", str(warmup),
            "--runs", str(runs),
            "--export-json", str(out_json),
        ]
        if shell_none:
            args.append("-N")
        args.append(cmd_str)
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if p.returncode != 0:
            raise RuntimeError(f"hyperfine failed: {p.stderr}\n{p.stdout}")
        data = json.loads(out_json.read_text())
        r = data["results"][0]
        s = r["summary"]["time_wall_clock"] if "summary" in r else r
        return {
            "mean_s": s["mean"],
            "stddev_s": s.get("stddev"),
            "median_s": s["median"],
            "min_s": s["min"],
            "max_s": s["max"],
            "runs": runs,
            "warmup": warmup,
        }
    finally:
        out_json.unlink(missing_ok=True)


def write_result(test_id, payload, repo_root):
    today = datetime.date.today().isoformat()
    out_dir = Path(repo_root) / "results" / test_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{today}.json"
    full = {
        "schema": 1,
        "test": test_id,
        "date": today,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "machine": get_machine_info(),
        "toolchains": get_toolchains(),
        **payload,
    }
    out_path.write_text(json.dumps(full, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    return out_path
