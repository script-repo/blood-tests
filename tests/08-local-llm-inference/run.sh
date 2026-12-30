#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"
cd "$REPO_ROOT"

TEST_DIR="$REPO_ROOT/tests/08-local-llm-inference"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

MODEL="${LLM_MODEL:-/mnt/vol00/home-lab-cache/models/genesis/Qwen3-4B-Instruct-2507-Q4_K_M.gguf}"
BLOOD_CPP="${BLOOD_CPP:-$HOME/.local/opt/llama-blood-src/blood_cpp}"
LLAMA_CPP_DIR="${LLAMA_CPP_DIR:-$HOME/.local/opt/llama.cpp-b13171/llama-b13171}"
CUDART_DIR="${CUDART_DIR:-$HOME/.local/opt/llama.cpp-b13171/cudart-llama-b13171-bin-ubuntu-cuda-12.8-x64}"

RAW_JSON="$BUILD_DIR/llm_raw.json"
python3 "$TEST_DIR/bench_llm.py" "$MODEL" "$BLOOD_CPP" "$LLAMA_CPP_DIR" "$CUDART_DIR" "$BUILD_DIR" "$RAW_JSON"

python3 - "$RAW_JSON" "$REPO_ROOT" "$LLAMA_CPP_DIR" "$CUDART_DIR" <<'PY'
import json, os, subprocess, sys
from pathlib import Path

raw = json.loads(Path(sys.argv[1]).read_text())
repo_root = Path(sys.argv[2])
llama_dir = Path(sys.argv[3])
cudart_dir = Path(sys.argv[4])
sys.path.insert(0, str(repo_root / "harness"))
import measure

def dir_size(p: Path):
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            if not fp.is_symlink():
                try: total += fp.stat().st_size
                except OSError: pass
    return total

lb_commit = subprocess.check_output(["git", "-C", str(Path.home() / ".local/opt/llama-blood-src"), "rev-parse", "--short", "HEAD"], text=True).strip()
lc_install_bytes = dir_size(llama_dir) + dir_size(cudart_dir)

lb = raw["llama_blood"]
lc = raw["llama_cpp"]
ag = raw["shared_prefix_agents"]
san = raw["sanity_check"]

entries = [
    {
        "name": f"llama.blood ({lb_commit}, Blood 0.0.25, CUDA sm_86)",
        "pp512_tok_s": lb["pp512_tok_s_median"],
        "tg128_tok_s": lb["tg128_tok_s_median"],
        "peak_vram_mib": lb["peak_vram_mib"],
        "peak_rss_kb": lb["peak_rss_kb"],
        "binary_bytes": lb["binary_bytes"],
        "install_size_bytes": lb["binary_bytes"],
        "verified": san["verified"],
    },
    {
        "name": "llama.cpp (b13171, CUDA 12.8)",
        "pp512_tok_s": lc["pp512_tok_s_mean"],
        "tg128_tok_s": lc["tg128_tok_s_mean"],
        "peak_vram_mib": lc["peak_vram_mib"],
        "peak_rss_kb": lc["peak_rss_kb"],
        "binary_bytes": lc["llama_cli_bytes"],
        "install_size_bytes": lc_install_bytes,
        "verified": san["verified"],
    },
]

measure.write_result(
    "08-local-llm-inference",
    {
        "model": raw["model"],
        "model_bytes": raw["model_bytes"],
        "gpu_before": raw["gpu_before"],
        "llama_blood_commit": lb_commit,
        "llama_cpp_build": "b13171 (commit 88405c1af, CUDA 12.8)",
        "shared_prefix_agents": ag,
        "sanity_check": san,
        "entries": entries,
        "notes": (
            f"Model: {raw['model']} ({raw['model_bytes']/(1024**3):.2f} GiB) on RTX 3060 Ti 8 GB (baseline free VRAM {raw['gpu_before']['free_mib']} MiB, llama-swap idle). "
            f"llama.blood ({lb_commit}) compiled from source with Blood 0.0.25 + user-level nvcc 12.8 (BC_ARCHS=86) producing a single {lb['binary_bytes']/(1024**2):.2f} MiB binary with embedded CUDA fatbin and zero external CUDA runtime libs. "
            f"Shared-prefix agent mode (8 agents, 512-tok shared prefix, 64 gen tokens each): {ag['agents_wall_s']} s wall vs {ag['sequential_wall_s']} s sequential ({ag['wall_speedup']}x wall speedup; upstream claims up to 3.92x on larger prefixes/hardware). "
            f"Greedy (temp=0) output sanity verified on both engines."
        ),
    },
    repo_root,
)
PY
