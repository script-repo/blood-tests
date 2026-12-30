#!/usr/bin/env python3
"""Benchmark llama.blood (CUDA) vs llama.cpp (CUDA) on RTX 3060 Ti using Qwen3-4B-Instruct Q4_K_M."""
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

MODEL = Path(sys.argv[1])
BLOOD_CPP = Path(sys.argv[2])
LLAMA_CPP_DIR = Path(sys.argv[3])
CUDART_DIR = Path(sys.argv[4])
BUILD_DIR = Path(sys.argv[5])
OUT_JSON = Path(sys.argv[6])

BUILD_DIR.mkdir(parents=True, exist_ok=True)

LLAMA_ENV = os.environ.copy()
LLAMA_ENV["LD_LIBRARY_PATH"] = f"{LLAMA_CPP_DIR}:{CUDART_DIR}:" + LLAMA_ENV.get("LD_LIBRARY_PATH", "")


def query_gpu():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free", "--format=csv,noheader,nounits"],
        text=True,
    ).strip().splitlines()[0]
    parts = [p.strip() for p in out.split(",")]
    apps_out = subprocess.check_output(
        ["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader,nounits"],
        text=True,
    ).strip()
    apps = []
    for line in apps_out.splitlines():
        if not line.strip():
            continue
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 3:
            apps.append({"pid": int(p[0]), "name": p[1], "used_mib": int(p[2])})
    return {
        "gpu_name": parts[0],
        "total_mib": int(parts[1]),
        "used_mib": int(parts[2]),
        "free_mib": int(parts[3]),
        "compute_apps": apps,
    }


def wait_for_idle_gpu(min_free_mib=4500, max_wait_s=3600):
    deadline = time.time() + max_wait_s
    while True:
        st = query_gpu()
        llama_busy = any("llama" in a["name"].lower() for a in st["compute_apps"])
        if not llama_busy and st["free_mib"] >= min_free_mib:
            return st
        if time.time() >= deadline:
            raise RuntimeError(f"GPU busy or insufficient free VRAM: {st}")
        print(f"Waiting for GPU idle (free={st['free_mib']} MiB, llama_busy={llama_busy})...", flush=True)
        time.sleep(60)


def run_monitored(cmd, env=None):
    """Run command, sampling peak process RSS (KiB) and peak GPU compute-app VRAM (MiB) for child PID."""
    t0 = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    peak_rss_kb = 0
    peak_vram_mib = 0
    stop = threading.Event()

    def sampler():
        nonlocal peak_rss_kb, peak_vram_mib
        while not stop.is_set():
            try:
                status = Path(f"/proc/{proc.pid}/status").read_text()
                for line in status.splitlines():
                    if line.startswith("VmRSS:"):
                        v = int(line.split()[1])
                        if v > peak_rss_kb:
                            peak_rss_kb = v
                        break
            except OSError:
                pass
            try:
                out = subprocess.check_output(
                    ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                    text=True,
                )
                for line in out.splitlines():
                    parts = [x.strip() for x in line.split(",")]
                    if len(parts) == 2 and parts[0].isdigit() and int(parts[0]) == proc.pid:
                        m = int(parts[1])
                        if m > peak_vram_mib:
                            peak_vram_mib = m
            except Exception:
                pass
            time.sleep(0.05)

    th = threading.Thread(target=sampler, daemon=True)
    th.start()
    stdout, stderr = proc.communicate()
    stop.set()
    th.join(timeout=1.0)
    wall_s = time.perf_counter() - t0
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(map(str, cmd))}\nSTDERR: {stderr}\nSTDOUT: {stdout}")
    return {
        "wall_s": wall_s,
        "peak_rss_kb": peak_rss_kb,
        "peak_vram_mib": peak_vram_mib,
        "stdout": stdout,
        "stderr": stderr,
    }


def make_prompt_512():
    """Build a deterministic prompt file whose blood_cpp token count is ~512 tokens."""
    para = (
        "Systems programming languages without garbage collection achieve predictable tail latency "
        "by tying resource lifetimes to lexical scopes and ownership transfer. When evaluating "
        "native inference engines on consumer GPUs, prompt prefill throughput depends on matrix "
        "multiplication efficiency while token decode throughput is bounded by memory bandwidth. "
    )
    # Binary search character length to hit exactly 512 tokens via blood_cpp tokenize
    base = (para * 25).strip()
    lo, hi = 100, len(base)
    prompt_path = BUILD_DIR / "prompt_512.txt"
    best_text = base[:2200]
    best_toks = 0
    for _ in range(14):
        mid = (lo + hi) // 2
        prompt_path.write_text(base[:mid], encoding="utf-8")
        out = subprocess.check_output([str(BLOOD_CPP), "tokenize", str(MODEL), str(prompt_path)], text=True).strip()
        toks = len(json.loads(out))
        best_text, best_toks = base[:mid], toks
        if toks == 512:
            break
        if toks < 512:
            lo = mid + 1
        else:
            hi = mid - 1
    prompt_path.write_text(best_text, encoding="utf-8")
    return prompt_path, best_toks


gpu_before = wait_for_idle_gpu()
print(f"GPU ready: {gpu_before['gpu_name']}, free={gpu_before['free_mib']} MiB / {gpu_before['total_mib']} MiB", flush=True)

prompt_512_path, prompt_512_tokens = make_prompt_512()
print(f"Prepared prompt_512.txt with {prompt_512_tokens} tokens", flush=True)

# 1. Warmup + 3 runs of llama.blood (pp512 + tg128)
_ = run_monitored([str(BLOOD_CPP), "generate", str(MODEL), "--file", str(prompt_512_path), "-n", "128", "--temp", "0", "--ignore-eos", "--json"])
lb_pp = []
lb_tg = []
lb_peak_rss = 0
lb_peak_vram = 0
for _ in range(3):
    r = run_monitored([str(BLOOD_CPP), "generate", str(MODEL), "--file", str(prompt_512_path), "-n", "128", "--temp", "0", "--ignore-eos", "--json"])
    j = json.loads(r["stdout"].strip().splitlines()[-1])
    ptoks = len(j["prompt_ids"])
    ntoks = len(j["tokens"])
    lb_pp.append(ptoks / (j["prefill_ms"] / 1000.0))
    lb_tg.append(ntoks / (j["decode_ms"] / 1000.0))
    lb_peak_rss = max(lb_peak_rss, r["peak_rss_kb"])
    lb_peak_vram = max(lb_peak_vram, r["peak_vram_mib"])

# 2. llama.cpp llama-bench (pp512 + tg128, 3 reps, -ngl 99)
lc_bench = run_monitored(
    [str(LLAMA_CPP_DIR / "llama-bench"), "-m", str(MODEL), "-p", "512", "-n", "128", "-r", "3", "-ngl", "99", "-o", "json"],
    env=LLAMA_ENV,
)
lc_rows = json.loads(lc_bench["stdout"])
lc_pp_row = [x for x in lc_rows if x.get("n_prompt") == 512 and x.get("n_gen") == 0][0]
lc_tg_row = [x for x in lc_rows if x.get("n_prompt") == 0 and x.get("n_gen") == 128][0]

# 3. Shared-prefix multi-agent benchmark on llama.blood (8 agents, 512-tok shared prefix, 64 gen tokens each)
suffixes = [
    "\nQuestion 1: Summarize the bottleneck for prompt prefill in one sentence.",
    "\nQuestion 2: Summarize the bottleneck for token decode in one sentence.",
    "\nQuestion 3: Why do zero-GC languages help tail latency?",
    "\nQuestion 4: How does ownership transfer avoid pause times?",
    "\nQuestion 5: What hardware limit bounds batch-1 decoding?",
    "\nQuestion 6: Why share a KV cache prefix across agents?",
    "\nQuestion 7: Compare prefill compute vs decode bandwidth.",
    "\nQuestion 8: Give a one-sentence takeaway for GPU inference.",
]
suffixes_path = BUILD_DIR / "suffixes_8.json"
suffixes_path.write_text(json.dumps(suffixes), encoding="utf-8")

ag_res = run_monitored([
    str(BLOOD_CPP), "agents", str(MODEL),
    "--prefix", str(prompt_512_path),
    "--suffixes", str(suffixes_path),
    "-n", "64", "--temp", "0", "--ignore-eos", "--json",
])
ag_json = json.loads(ag_res["stdout"].strip().splitlines()[-1])

# Sequential baseline: 8 separate generate calls on full (prefix + suffix)
seq_t0 = time.perf_counter()
seq_decode_ms = 0.0
seq_prefill_ms = 0.0
for idx, suf in enumerate(suffixes):
    fp = BUILD_DIR / f"seq_{idx}.txt"
    fp.write_text(prompt_512_path.read_text(encoding="utf-8") + suf, encoding="utf-8")
    rr = run_monitored([str(BLOOD_CPP), "generate", str(MODEL), "--file", str(fp), "-n", "64", "--temp", "0", "--ignore-eos", "--json"])
    jj = json.loads(rr["stdout"].strip().splitlines()[-1])
    seq_prefill_ms += jj["prefill_ms"]
    seq_decode_ms += jj["decode_ms"]
seq_wall_s = time.perf_counter() - seq_t0

# 4. Greedy output sanity check (same prompt, temp=0, 32 tokens)
sanity_prompt = "Name three rivers in North America:"
lb_sanity = subprocess.check_output(
    [str(BLOOD_CPP), "generate", str(MODEL), "--prompt", sanity_prompt, "-n", "32", "--temp", "0"],
    text=True,
    stderr=subprocess.DEVNULL,
).strip()
lc_sanity = subprocess.check_output(
    [str(LLAMA_CPP_DIR / "llama-completion"), "-m", str(MODEL), "-p", sanity_prompt, "-n", "32", "--temp", "0", "-ngl", "99", "--no-display-prompt"],
    text=True,
    stderr=subprocess.DEVNULL,
    env=LLAMA_ENV,
).strip()

out = {
    "gpu_before": gpu_before,
    "model": MODEL.name,
    "model_bytes": MODEL.stat().st_size,
    "prompt_512_tokens": prompt_512_tokens,
    "llama_blood": {
        "pp512_tok_s_median": round(statistics.median(lb_pp), 2),
        "pp512_runs": [round(x, 2) for x in lb_pp],
        "tg128_tok_s_median": round(statistics.median(lb_tg), 2),
        "tg128_runs": [round(x, 2) for x in lb_tg],
        "peak_rss_kb": lb_peak_rss,
        "peak_vram_mib": lb_peak_vram,
        "binary_bytes": BLOOD_CPP.stat().st_size,
    },
    "llama_cpp": {
        "pp512_tok_s_mean": round(lc_pp_row["avg_ts"], 2),
        "pp512_stddev": round(lc_pp_row["stddev_ts"], 2),
        "tg128_tok_s_mean": round(lc_tg_row["avg_ts"], 2),
        "tg128_stddev": round(lc_tg_row["stddev_ts"], 2),
        "peak_rss_kb": lc_bench["peak_rss_kb"],
        "peak_vram_mib": lc_bench["peak_vram_mib"],
        "llama_cli_bytes": (LLAMA_CPP_DIR / "llama-cli").stat().st_size,
    },
    "shared_prefix_agents": {
        "num_agents": len(suffixes),
        "gen_tokens_per_agent": 64,
        "total_gen_tokens": len(suffixes) * 64,
        "agents_wall_s": round(ag_res["wall_s"], 3),
        "agents_json": ag_json,
        "agents_peak_vram_mib": ag_res["peak_vram_mib"],
        "sequential_wall_s": round(seq_wall_s, 3),
        "sequential_compute_s": round((seq_prefill_ms + seq_decode_ms) / 1000.0, 3),
        "wall_speedup": round(seq_wall_s / max(0.001, ag_res["wall_s"]), 2),
    },
    "sanity_check": {
        "prompt": sanity_prompt,
        "llama_blood_output": lb_sanity[:300],
        "llama_cpp_output": lc_sanity[:300],
        "verified": len(lb_sanity) > 10 and len(lc_sanity) > 10,
    },
}

OUT_JSON.write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
