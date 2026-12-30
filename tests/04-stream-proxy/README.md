# Test 4: 1,024-Stream Concurrent SSE Proxy

Benchmarks a streaming HTTP/1.1 reverse proxy holding 1,024 concurrent Server-Sent Events (SSE) token streams open simultaneously across Blood (`pkg/http`, upstream `examples/llm-gateway`), Rust (`tokio` + `hyper` 1.x), and Go (`net/http` + `httputil.ReverseProxy`).

## Workload

Driven by a single shared Go binary (`loadgen/`) running both the fake SSE upstream and the 1,024-stream client:
- **Upstream:** listens on `127.0.0.1:19000`, accepts `GET /v1/stream?id=N&chunks=300&interval_ms=100`, and flushes 300 SSE events spaced 100 ms apart (~30 s per stream), each carrying `{"stream":id,"seq":j,"ts_ns":<unix_nano>}`.
- **Client:** opens 1,024 concurrent streams through the proxy (ramp window 64), verifies all 1,024 streams are open concurrently (`peak_open == 1024`), verifies all 307,200 tokens arrive in exact sequential order with matching stream IDs, and computes added per-token proxy latency (`now_ns - ts_ns`) at p50 and p99.
- **Worker parity:** every proxy is pinned to 4 worker threads (`--workers 4` / `GOMAXPROCS(4)` / Tokio `worker_threads(4)`).

## Caveats

- **Blood LOC:** `blood/src/main.blood` is copied verbatim from upstream `anomalyco/blood` `examples/llm-gateway` (MIT, attributed in `THIRD_PARTY.md`), which includes its built-in `--self-test` harness and unit tests alongside `--serve`.
- **Why C is skipped:** writing a fair, non-blocking HTTP/1.1 chunked streaming reverse proxy with upstream connection pooling in raw C (`epoll`/`libuv`) without pulling in a full C server framework (nginx/h2o) is out of proportion for a single-file language comparison.

## Run

```sh
./tests/04-stream-proxy/run.sh
```

## Test 4b: Concurrency sweep

Same workload and verification as above, at 64, 128, 256, 512, 1,024 and 2,048 streams, with 5 runs per language per level and rotating order (about 46 minutes).

```sh
flock .bench.lock ./tests/04-stream-proxy/sweep.sh
python3 harness/render_sweep.py   # requires matplotlib
```

Set `LEVELS`, `REPS`, `LANGS`, `WORKERS`, `LABEL` and `OUT` to run a subset. The sweep writes separate `results/04-stream-proxy/sweep_<date>*` files and does not overwrite the primary test 4 receipt.
