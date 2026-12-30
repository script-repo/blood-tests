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
_No measured results generated yet. Run the test scripts and `python3 harness/render_readme.py`._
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
