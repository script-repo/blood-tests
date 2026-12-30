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
| 3 | **JSON Parse & Serialize** | Blood vs C (simdjson), Rust, Go | Planned |
| 4 | **1,024-Stream Concurrent Proxy** | Blood vs Go, Rust (tokio) | Planned |
| 5 | **Tiny MCP Server** | Blood vs Go, Rust, TypeScript | Planned |
| 6 | **Headless Browser Crawl** | blood-browser vs Headless Chromium | Implemented (`tests/06-headless-browser`) |
| 7 | **HTML to Video** | bloodmotion vs Remotion/Puppeteer | Planned |
| 8 | **Local LLM Inference** | llama.blood vs llama.cpp | Planned |
| 9 | **HTML to PDF** | bloodpdf vs Chrome Print-to-PDF | Planned |
| 10 | **Effect-Swapped & Model-Checked Code** | Blood showcase (MemFs, Clock.Fixed, verify) | Planned |

## License

MIT — see [LICENSE](LICENSE) and [THIRD_PARTY.md](THIRD_PARTY.md).
