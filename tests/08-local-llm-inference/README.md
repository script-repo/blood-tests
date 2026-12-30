# Test 08: Local LLM Inference (`llama.blood` vs `llama.cpp` on RTX 3060 Ti)

Compares [Heman10x-NGU/llama.blood](https://github.com/Heman10x-NGU/llama.blood) (MIT) against [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT, build `b13171`, CUDA 12.8) on the same unmodified GGUF model (`Qwen3-4B-Instruct-2507-Q4_K_M.gguf`, 2.33 GiB) on an NVIDIA GeForce RTX 3060 Ti (8 GB).

## Build & Setup Notes
- `llama.blood` is GPU-only (Apple Metal on macOS, NVIDIA CUDA on Linux/Windows) and pins Blood `0.0.25` in `workspace.blood`.
- Built from source on `lab-hp` using standalone Blood `0.0.25` (verified SHA-256) and user-level `nvcc 12.8` targeting `BC_ARCHS=86` (Ampere / RTX 3060 Ti). The resulting `blood_cpp` binary is **3.11 MiB** with the CUDA fatbin embedded and zero external CUDA runtime libraries (it `dlopen`s the system NVIDIA driver `libcuda.so.1`).
- `llama.cpp` uses the existing user-level `llama-b13171` CUDA 12.8 install (`llama-bench` for `pp512`/`tg128`, `llama-completion` for greedy output sanity).
- **GPU safety:** `bench_llm.py` checks `nvidia-smi` before running to confirm `llama-swap` has no model resident and logs baseline free VRAM into the result JSON.

## Measurements
1. **Single-stream `pp512` & `tg128`:** 512-token prompt prefill and 128-token decode (`temp=0`, `--ignore-eos`), median of 3 runs on `llama.blood` vs 3-rep `llama-bench -p 512 -n 128 -ngl 99` on `llama.cpp`.
2. **Peak GPU VRAM & Host RSS:** sampled every 50 ms from `nvidia-smi` and `/proc/<pid>/status`.
3. **Shared-prefix 8-agent mode (`blood_cpp agents`):** 8 concurrent agents sharing a 512-token prefix and generating 64 tokens each (512 generated tokens total), compared against 8 sequential `blood_cpp generate` calls on the same full prompts. Both compute-only speedup (excluding model-load amortization) and end-to-end wall speedup are reported. Upstream claims up to 3.92× on larger prefixes/hardware.
4. **Correctness:** greedy (`temp=0`) completion of `"Name three rivers in North America:"` verified on both engines.

## Running
```bash
bash tests/08-local-llm-inference/run.sh
```
