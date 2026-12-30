# blood-tests

Reproducible benchmarks ("blood tests") comparing the [Blood](https://github.com/anomalyco/blood) programming language against **C**, **Rust**, and **Go** across wall-clock speed, peak memory footprint (RSS), binary size, and lines of code — plus app-level head-to-heads of real Blood projects against established tools.

> **Pre-alpha caveat:** Blood is a fast-moving pre-alpha language (breaking changes land almost daily). Every number in this repository is stamped with the exact compiler version, flags, hardware, kernel, and git commit in `results/<test>/<date>.json`. Only numbers actually measured on our hardware are published here; any upstream claims are explicitly labeled as claims.

## Results report and video

- [Results report (PDF, 15 pages)](report/blood-tests-results_v001_20261230.pdf), rendered with bloodpdf
- [Results video (MP4, 4:33)](report/blood-tests-results_v002_16x9_1080p30_20261230.mp4), rendered with bloodmotion

## Hardware & Environment

- **Host:** `lab-hp` (Ubuntu 26.04, Linux x86_64)
- **CPU:** 2× Intel Xeon E5-2623 v3 @ 3.00 GHz (16 threads total: 2 sockets × 4 cores × 2 SMT; 2 NUMA nodes: node0 CPUs 0–3,8–11; node1 CPUs 4–7,12–15; x86-64-v3 / AVX2 + BMI2)
- **RAM:** 92 GiB
- **GPU:** NVIDIA RTX 3060 Ti

## At a Glance

All 10 tests measured on 2026-12-30 with Blood 0.0.28 (test 8 uses Blood 0.0.25, which llama.blood is pinned to). Full tables, methods and caveats are in [Measured Results](#measured-results).

| # | Test | Headline (Blood vs best baseline) |
|---:|---|---|
| 1 | 1BRC, 1B rows | 1.991 s vs 2.437 s (Rust); 548 MiB vs ~13.2 GiB RSS (windowed reads vs whole-file mmap) |
| 2 | Hello world & cold start | 96.6 KiB stripped vs 334.8 KiB (Rust); 0.97 ms start vs 0.56 ms (static C) |
| 3 | JSON parse & re-serialize | 537.9 ms vs 741.9 ms (Rust serde_json); 180.4 MiB vs 302.6 MiB |
| 4 | 1,024-stream SSE proxy | 11.5 MiB vs 30.5 MiB (Rust); 16.94 s vs 21.68 s CPU; p99 23.47 ms vs 1.51 ms (Go), slower tail |
| 5 | MCP server over stdio | 1.11 ms cold start, 23,586 calls/s, 2.3 MiB vs 2.96 ms, 6,168 calls/s, 5.2 MiB (Rust rmcp) |
| 6 | Headless browser crawl, 250 pages | 24.9 s vs 59.5 s; 115 MiB vs 864 MiB (Chromium) |
| 7 | HTML/CSS to video, 10 s 1080p30 | 4.75 s vs 84.7 s (Remotion) |
| 8 | Local LLM inference, Qwen3-4B | slower: 2,187 vs 4,268 tok/s prefill, 80.9 vs 100.7 tok/s decode; 3.11 MiB binary vs 1.1 GiB with CUDA libs; 6.05x wall speedup in 8-agent shared-prefix mode |
| 9 | HTML/CSS to PDF, 30 docs | 283.9 ms vs 4.518 s; 5.7 MiB vs 1,345 MiB (Chromium) |
| 10 | Effects & model checking | 0 LOC mocking scaffold vs 41-62; planted lost-wakeup bug caught in 34 µs, fix proved over 67 states |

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

### Test 3: JSON Parse, Aggregate & Re-Serialize (76.55 MiB + 1,000 small docs)

_Measured 2026-12-30 on `lab-hp` · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `5c19e72`_

| Implementation | Median Time | Throughput | Peak RSS | Binary (stripped) | LOC | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **Blood (std.json)** | 537.9 ms | 142.8 MiB/s | 180.4 MiB | 333.1 KiB | 79 | PASS |
| **C (yyjson 0.10.0)** | 840.1 ms | 91.4 MiB/s | 398.3 MiB | 126.2 KiB | 202 | PASS |
| **Rust (serde_json)** | 741.9 ms | 103.5 MiB/s | 302.6 MiB | 477.1 KiB | 90 | PASS |
| **Go (encoding/json)** | 2.311 s | 33.2 MiB/s | 508.7 MiB | 2.47 MiB | 101 | PASS |

_Each binary parses a 76.55 MiB JSON file (320,000 typed Event structs), aggregates 6 fields, re-serializes the full struct back to compact JSON, then parses, aggregates, and re-serializes 1,000 small NDJSON documents. All 4 implementations produced identical aggregate summaries and byte-identical re-serialized JSON (matching original SHA-256). C LOC excludes vendored yyjson.c/yyjson.h. hyperfine -N, 2 warmups, 10 runs; peak RSS median of 3 runs under /usr/bin/time -v._

### Test 4: 1,024-Stream Concurrent SSE Proxy (307,200 tokens, 4 workers)

_Measured 2026-12-30 on `lab-hp` · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `5c19e72`_

| Implementation | Peak RSS | RSS / Stream | CPU Time | Latency p50 | Latency p99 | Binary (stripped) | LOC | Verified |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| **Blood (pkg/http)** | 11.5 MiB | 11.5 KiB | 16.94 s | 0.985 ms | 23.472 ms | 2.01 MiB | 642 | PASS (1024/1024) |
| **Rust (tokio + hyper 1)** | 30.5 MiB | 30.5 KiB | 21.68 s | 0.402 ms | 1.985 ms | 1.00 MiB | 96 | PASS (1024/1024) |
| **Go (net/http ReverseProxy)** | 70.7 MiB | 70.8 KiB | 25.72 s | 0.369 ms | 1.506 ms | 6.21 MiB | 54 | PASS (1024/1024) |

_1024 concurrent SSE streams x 300 tokens @ 100 ms (307,200 total tokens) through each proxy pinned to 4 worker threads, driven by one shared Go upstream + load generator. Every token carries a nanosecond timestamp verified for exact stream ID, sequential order, and end-to-end proxy latency. Peak RSS is kernel VmHWM from /proc/<pid>/status; CPU time is utime+stime delta across the timed load run. Blood uses upstream anomalyco/blood examples/llm-gateway (which also includes its self-test harness in LOC). C was skipped because implementing a fair HTTP/1.1 chunked streaming reverse proxy with connection pooling in raw C/epoll without a full web-server framework is out of proportion for a single-file benchmark._

### Test 5: Tiny MCP Server over Stdio (protocol `2025-06-18`, 10,000 tool calls)

_Measured 2026-12-30 on `lab-hp` · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `5c19e72`_

| Implementation | Median Cold Start | Throughput | Peak RSS | Binary / Install Size | LOC | Verified |
|---|---:|---:|---:|---:|---:|:---:|
| **Blood (pkg/mcp)** | 1.11 ms | 23,586 calls/s | 2.3 MiB | 612.6 KiB | 76 | PASS |
| **Rust (rmcp 3.17)** | 2.96 ms | 6,168 calls/s | 5.2 MiB | 2.28 MiB | 57 | PASS |
| **Go (mcp-go 1.10)** | 11.5 ms | 5,002 calls/s | 15.2 MiB | 6.56 MiB | 61 | PASS |
| **TypeScript (@modelcontextprotocol/sdk, Node 26)** | 298.9 ms | 3,986 calls/s | 178.1 MiB | 14.36 MiB (deps) | 37 | PASS |

_All 4 servers expose the identical 3 tools (add, echo, word_count) over stdio using MCP protocol 2025-06-18. Cold start is median of 30 spawns (3 warmups) from process spawn through initialize + notifications/initialized + tools/list response. Throughput is 10,000 sequential verified tool calls (every response checked for exact match) driven by one shared Python driver (driver.py); peak RSS is kernel VmHWM from /proc/<pid>/status at the end of the 10k-call session. TypeScript install size reports node_modules + server.ts and excludes the Node 26 runtime binary itself._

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

### Test 10: Effect-Swapped Testing & Built-in Model Checking (Showcase)

_Measured 2026-12-30 on `lab-hp` · Blood `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` · commit `5c19e72`_

**Part A — Effect-swapped in-memory FS + fixed clock (same sliding-window quota checker):**

| Implementation | Total LOC | Logic + Test LOC | Mocking / DI Scaffold LOC | Verified |
|---|---:|---:|---:|:---:|
| **Blood (needs/provide)** | 55 | 55 | **0** | PASS |
| **Go (interfaces + fakes)** | 127 | 85 | **42** | PASS |
| **Rust (traits + generics + fakes)** | 101 | 60 | **41** | PASS |
| **C (vtable structs + fakes)** | 131 | 69 | **62** | PASS |

**Part B — First-party `pkg/verify` concurrency model checking (2-worker producer/consumer wakeup protocol (bounded queue cap 3, 4 items)):**

| Model | Verdict | States / Steps | Edges | Depth | Median Time |
|---|---|---:|---:|---:|---:|
| **Planted bug (unlocked check-then-sleep)** | Violated (`scheduler/lost-wakeup`) | 5-step counterexample | — | — | 34 µs |
| **Fixed (mutex-guarded sleep)** | Proved (exhaustive) | 67 states | 97 | 16 | 29 µs |
| **Fixed + symmetry folding** | Proved (canonical) | 43 states (-19 folded) | — | — | 80 µs |

Counterexample trace: `worker0.check_empty -> worker1.check_empty -> producer.push_and_wake -> worker0.sleep -> worker1.sleep`

_Showcase test (not a speed race). Part A compares the same file-backed sliding-window quota checker tested against an in-memory FS and fixed clock: Blood uses built-in needs/provide with std.sys.MemFs and std.sys.Clock.Fixed (0 LOC of mocking/DI scaffolding), while Go, Rust, and C require explicit interfaces/traits/vtables, real adapters, and fake implementations (marked with // SCAFFOLD:BEGIN..END). Part B uses Blood's first-party pkg/verify model checker to catch a planted lost-wakeup concurrency bug with a 5-step counterexample and exhaustively prove the fixed mutex-guarded protocol (plus symmetry folding). Comparable external tools in other ecosystems include Loom (Rust) and TLA+._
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

# Test 3: JSON Parse, Aggregate & Re-Serialize
./tests/03-json/run.sh

# Test 4: 1,024-Stream Concurrent SSE Proxy
./tests/04-stream-proxy/run.sh

# Test 5: Tiny MCP Server over stdio
./tests/05-mcp-server/run.sh

# Test 6: Headless Browser (blood-browser vs Playwright Chromium)
./tests/06-headless-browser/run.sh

# Test 7: HTML/CSS Motion to Video (bloodmotion vs Remotion)
./tests/07-html-to-video/run.sh

# Test 8: Local LLM Inference (llama.blood vs llama.cpp, needs an NVIDIA GPU)
./tests/08-local-llm-inference/run.sh

# Test 9: HTML/CSS to PDF (bloodpdf vs Headless Chromium)
./tests/09-html-to-pdf/run.sh

# Test 10: Effect-Swapped Testing & Model Checking
./tests/10-effects-verify/run.sh

# Regenerate README tables from JSON receipts
python3 harness/render_readme.py
```
## Test Suite (Top 10 Tests)

All 10 tests are implemented and measured; see [Measured Results](#measured-results).

| # | Test | Baselines | Status |
|---:|---|---|---|
| 1 | **One Billion Row Challenge (1BRC)** | Blood vs C, Rust, Go | Implemented (`tests/01-1brc`) |
| 2 | **Hello World & Cold Start** | Blood vs C (dyn/static), Rust, Go | Implemented (`tests/02-hello-coldstart`) |
| 3 | **JSON Parse & Serialize** | Blood vs C (yyjson), Rust (serde_json), Go | Implemented (`tests/03-json`) |
| 4 | **1,024-Stream Concurrent Proxy** | Blood vs Rust (tokio+hyper), Go (net/http) | Implemented (`tests/04-stream-proxy`) |
| 5 | **Tiny MCP Server** | Blood vs Rust (rmcp), Go (mcp-go), TypeScript (Node) | Implemented (`tests/05-mcp-server`) |
| 6 | **Headless Browser Crawl** | blood-browser vs Headless Chromium | Implemented (`tests/06-headless-browser`) |
| 7 | **HTML to Video** | bloodmotion vs Remotion (Chromium) | Implemented (`tests/07-html-to-video`) |
| 8 | **Local LLM Inference** | llama.blood vs llama.cpp | Implemented (`tests/08-local-llm-inference`) |
| 9 | **HTML to PDF** | bloodpdf vs Headless Chromium (Playwright) | Implemented (`tests/09-html-to-pdf`) |
| 10 | **Effect-Swapped & Model-Checked Code** | Blood showcase (MemFs, Clock.Fixed, pkg/verify) vs Go, Rust, C | Implemented (`tests/10-effects-verify`) |

## License

MIT — see [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
