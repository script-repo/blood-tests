# blood-tests

Reproducible benchmarks ("blood tests") comparing the [Blood](https://github.com/anomalyco/blood) programming language against **C**, **Rust**, and **Go** across wall-clock speed, peak memory footprint (RSS), binary size, and lines of code — plus app-level head-to-heads of real Blood projects against established tools.

> **Pre-alpha caveat:** Blood is a fast-moving pre-alpha language (breaking changes land almost daily). Every number in this repository is stamped with the exact compiler version, flags, hardware, kernel, and git commit in `results/<test>/<date>.json`. Only numbers actually measured on our hardware are published here; any upstream claims are explicitly labeled as claims.

## Hardware & Environment

- **Host:** `lab-hp` (Ubuntu 26.04, Linux x86_64)
- **CPU:** 2× Intel Xeon E5-2623 v3 @ 3.00 GHz (16 threads total: 2 sockets × 4 cores × 2 SMT; 2 NUMA nodes: node0 CPUs 0–3,8–11; node1 CPUs 4–7,12–15; x86-64-v3 / AVX2 + BMI2)
- **RAM:** 92 GiB
- **GPU:** NVIDIA RTX 3060 Ti

## Measured Results

<!-- results:begin -->
### Test 1: One Billion Row Challenge (1BRC) — 1,000,000,000 rows (~13 GB)

_Measured 2026-12-30 on `lab-hp` (Intel(R) Xeon(R) CPU E5-2623 v3 @ 3.00GHz, 16 threads, 2 NUMA nodes) · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `6cc2f8c`_

| Implementation | Median Time | Mean ± σ | Peak RSS | Binary (stripped) | LOC | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **Blood (upstream SIMD)** | 1.991 s | 1.993 s ± 29.2 ms | 548.2 MiB | 497.6 KiB | 1270 | PASS |
| **C (upstream AVX2)** | 2.530 s | 2.545 s ± 97.3 ms | 13173.6 MiB | 22.1 KiB | 411 | PASS |
| **Rust (upstream AVX2)** | 2.437 s | 2.477 s ± 76.9 ms | 13173.9 MiB | 386.7 KiB | 443 | PASS |
| **Go (idiomatic mmap)** | 4.833 s | 4.846 s ± 95.3 ms | 13170.9 MiB | 1.58 MiB | 255 | PASS |

_16 threads (2 NUMA nodes, unpinned), warm page cache, 1 warmup + 5 hyperfine runs. Blood/C/Rust are upstream SIMD entries from anomalyco/blood v0.0.28; Go is an idiomatic mmap+goroutine implementation without SIMD assembly. Peak RSS note: C, Rust, and Go mmap the entire 12.85 GiB file at once (counted in process VmRSS), whereas Blood maps reusable 32 MiB sliding windows. All 4 outputs verified byte-identical to expected_1b.out (sha256=136eeb99f5bc)._

### Test 2: Hello World & Cold Start

_Measured 2026-12-30 on `lab-hp` · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `6cc2f8c`_

| Implementation | Median Cold Start | Mean ± σ | Peak RSS | Binary (stripped) | Binary (unstripped) | LOC | Verified |
|---|---:|---:|---:|---:|---:|---:|:---:|
| **Blood** | 0.97 ms | 1.03 ms ± 0.21 ms | 1.7 MiB | 96.6 KiB | 96.8 KiB | 4 | PASS |
| **C (dynamic, gcc)** | 0.85 ms | 0.90 ms ± 0.20 ms | 1.4 MiB | 14.1 KiB | 15.6 KiB | 5 | PASS |
| **C (static, gcc)** | 0.56 ms | 0.60 ms ± 0.15 ms | 592 KiB | 718.3 KiB | 797.6 KiB | 5 | PASS |
| **Rust** | 1.20 ms | 1.25 ms ± 0.28 ms | 2.2 MiB | 334.8 KiB | 1.83 MiB | 5 | PASS |
| **Go** | 1.85 ms | 1.88 ms ± 0.19 ms | 2.0 MiB | 1.25 MiB | 1.25 MiB | 5 | PASS |

_hyperfine -N (no shell), 10 warmups, 200 runs; peak RSS is median of 5 runs under /usr/bin/time -v._

### Test 6: Headless Browser Crawl (250 local JS-rendered pages + 5 screenshots)

_Measured 2026-12-30 on `lab-hp` · `blood-browser` `blood-browser 0.1.13` vs Playwright `Chromium HeadlessChrome/161.0.8219.4 (playwright chromium-headless-shell)` · commit `6cc2f8c`_

| Browser | Wall Time | Pages/sec | Peak Tree RSS | Install Size | Text Parity |
|---|---:|---:|---:|---:|:---:|
| **blood-browser (Playwright CDP)** | 24.946 s | 10.0 | 115.2 MiB | 27.23 MiB | 250/250 |
| **Headless Chromium (Playwright)** | 59.467 s | 4.2 | 863.6 MiB | 290.10 MiB | reference |

_Same Playwright script driving both browsers over CDP against a local 127.0.0.1 HTTP server (250 HTML+JS pages, waiting for JS DOM mutation, extracting title/text/links + 5 PNG screenshots). Peak RSS sums VmRSS across the entire process tree sampled every 25 ms._

### Test 7: HTML/CSS Motion to Video (10 s, 1920x1080, 30 fps (300 frames), H.264 MP4)

_Measured 2026-12-30 on `lab-hp` · `bloodmotion 0.5.0` vs Remotion `@remotion/cli 4.0.552` · t=5.0 s SSIM `0.888773` · commit `5c19e72`_

| Renderer | Wall Time | Effective FPS | Peak Tree RSS | Install Size | Output MP4 | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **bloodmotion 0.5.0 (no browser)** | 4.750 s | 63.2 fps | 2096.1 MiB | 135.43 MiB | 1.57 MiB | PASS |
| **Remotion (@remotion/cli 4.0.552 + Chromium)** | 84.691 s | 3.5 fps | 4381.9 MiB | 910.47 MiB | 1.24 MiB | PASS |

_Identical 10 s 1080p30 composition (gradient, text, 4 animated metric bars, rotating inline SVG emblem, progress bar). bloodmotion ran with --no-cache -q standard -f 30 (no browser); Remotion ran with --codec=h264 using Playwright Chrome for Testing. Both outputs validated via ffprobe (300 frames, 10.000 s, 1920x1080, h264). Frame at t=5.0 s comparison: SSIM=0.888773, PSNR=17.661258 dB. License note: bloodmotion is Apache-2.0; Remotion is free for individuals and small teams (commercial license for larger companies)._

### Test 8: Local LLM Inference (`Qwen3-4B-Instruct-2507-Q4_K_M.gguf` on NVIDIA GeForce RTX 3060 Ti)

_Measured 2026-12-30 on `lab-hp` · baseline free VRAM `6923 MiB / 8192 MiB` (`llama-swap` idle) · commit `5c19e72`_

| Engine | Prefill (`pp512`) | Decode (`tg128`) | Peak VRAM | Peak Host RSS | Binary / Full Install | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **llama.blood (c2ef293, Blood 0.0.25, CUDA sm_86)** | 2186.9 tok/s | 80.87 tok/s | 2728 MiB | 2531.9 MiB | 3.11 MiB | PASS |
| **llama.cpp (b13171, CUDA 12.8)** | 4267.9 tok/s | 100.68 tok/s | 2930 MiB | 2700.4 MiB | 1.49 MiB (1110.36 MiB w/ CUDA libs) | PASS |

**Shared-prefix 8-agent mode (`blood_cpp agents`, 512-tok shared prefix, 64 gen tokens x 8 = 512 tok):** 1.265 s compute (492.4 aggregate decode tok/s) vs 8.58 s sequential (**6.78x compute speedup**; 3.712 s vs 22.444 s wall = **6.05x wall speedup**).

_Model: Qwen3-4B-Instruct-2507-Q4_K_M.gguf (2.33 GiB) on RTX 3060 Ti 8 GB (baseline free VRAM 6923 MiB, llama-swap idle). llama.blood (c2ef293) compiled from source with Blood 0.0.25 + user-level nvcc 12.8 (BC_ARCHS=86) producing a single 3.11 MiB binary with embedded CUDA fatbin and zero external CUDA runtime libs. Shared-prefix agent mode (8 agents, 512-tok shared prefix, 64 gen tokens each): 3.712 s wall vs 22.444 s sequential (6.05x wall speedup; upstream claims up to 3.92x on larger prefixes/hardware). Greedy (temp=0) output sanity verified on both engines._

### Test 9: HTML/CSS to PDF (30 local documents)

_Measured 2026-12-30 on `lab-hp` · `bloodpdf 1.6.0` vs Playwright `Chrome/161.0.8219.4` · `30/30` page matches, `1.0` text Jaccard · commit `5c19e72`_

| Engine | Total Wall Time | Per-Doc Median | Peak Tree RSS | Install Size | Avg PDF Size | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **bloodpdf 1.6.0 (CLI per-doc)** | 283.9 ms | 8.78 ms | 5.7 MiB | 3.15 MiB | 5.8 KiB | PASS |
| **Headless Chromium (Playwright page.pdf)** | 4.518 s | 122.3 ms | 1345.2 MiB | 290.10 MiB | 31.7 KiB | PASS |

_30 deterministic local HTML/CSS documents (10 invoices, 8 reports with SVG charts & tables, 6 multi-page articles with embedded PNGs, 6 two-column resumes) rendered to A4 PDF. bloodpdf spawns a fresh process per document (30 cold starts); Headless Chromium keeps one browser process warm across all 30 documents via Playwright page.pdf(). Verification via pdfinfo + pdftotext: 30/30 exact page-count matches, mean extracted-text Jaccard similarity 1.0000 (min 1.0000)._
<!-- results:end -->

## Fairness Rules

1. **Same hardware, same run window:** All implementations in a test run back-to-back on the same machine under the same OS and kernel.
2. **Equal parallelism:** Multi-threaded benchmarks use the same worker/thread count across all languages (16 threads on `lab-hp`, with NUMA topology noted).
3. **Documented release flags:** Every compiler version and optimization flag is recorded in the JSON receipt (`-O3 -march=x86-64-v3 -flto` for C, `-C opt-level=3 -C lto=thin -C target-cpu=x86-64-v3` for Rust, `--release --lto=thin` with `BLOOD_CPU=x86-64-v3` for Blood, `-ldflags="-s -w"` for Go).
4. **Verified parity:** Outputs are checked byte-for-byte against a reference output (or against each other) before timing counts.
5. **Honest memory accounting:** Single-process tests use `/usr/bin/time -v` (maximum resident set size). Multi-process tests (such as headless browsers) sum RSS across the entire process tree via `/proc`.
6. **Generated tables only:** `README.md` tables are generated from `results/<test>/<date>.json` by `harness/render_readme.py`.

## How to Reproduce

Each test is self-contained under `tests/<id>-<name>/` with its own `README.md` and `run.sh`:

```sh
# Test 1: One Billion Row Challenge (generates ~13 GB measurements.txt)
./tests/01-1brc/run.sh

# Test 2: Hello World & Cold Start
./tests/02-hello-coldstart/run.sh

# Test 6: Headless Browser (blood-browser vs Playwright Chromium)
./tests/06-headless-browser/run.sh

# Regenerate README tables from JSON receipts
python3 harness/render_readme.py
```

## Roadmap (Top 10 Tests)

| # | Test | Baselines | Status |
|---:|---|---|---|
| 1 | **One Billion Row Challenge (1BRC)** | Blood vs C, Rust, Go | Implemented (`tests/01-1brc`) |
| 2 | **Hello World & Cold Start** | Blood vs C (dyn/static), Rust, Go | Implemented (`tests/02-hello-coldstart`) |
| 3 | **JSON Parse & Serialize** | Blood vs C (yyjson), Rust (serde_json), Go | Implemented (`tests/03-json`) |
| 4 | **1,024-Stream Concurrent Proxy** | Blood vs Rust (tokio+hyper), Go (net/http) | Implemented (`tests/04-stream-proxy`) |
| 5 | **Tiny MCP Server** | Blood vs Rust (rmcp), Go (mcp-go), TypeScript (Node) | Implemented (`tests/05-mcp-server`) |
| 6 | **Headless Browser Crawl** | blood-browser vs Headless Chromium | Implemented (`tests/06-headless-browser`) |
| 7 | **HTML to Video** | bloodmotion vs Remotion/Puppeteer | Planned |
| 8 | **Local LLM Inference** | llama.blood vs llama.cpp | Planned |
| 9 | **HTML to PDF** | bloodpdf vs Chrome Print-to-PDF | Planned |
| 10 | **Effect-Swapped & Model-Checked Code** | Blood showcase (MemFs, Clock.Fixed, pkg/verify) vs Go, Rust, C | Implemented (`tests/10-effects-verify`) |

## License

MIT — see [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
