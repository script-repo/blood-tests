# Third-Party Code and Attribution

This repository contains or benchmarks third-party open-source code under permissive licenses:

1. **Blood 1BRC benchmark sources** (`tests/01-1brc/blood_1brc.blood`, `tests/01-1brc/package.blood`, `tests/01-1brc/c_1brc.c`, `tests/01-1brc/rust_1brc.rs`, `tests/01-1brc/gen_1brc.c`, `tests/01-1brc/expected_1b.out`)
   - Source: [anomalyco/blood](https://github.com/anomalyco/blood) (`bench/1brc/`, tag `v0.0.28`)
   - License: MIT License (Copyright (c) Anomaly)

2. **Blood Browser** (installed externally for `tests/06-headless-browser`, not vendored)
   - Source: [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser)
   - License: MIT License (Copyright (c) 2026 Context.dev and Blood Browser contributors)

3. **Benchmark methodology inspiration**
   - Inspired in part by [anomalyco/blood-benchmarks](https://github.com/anomalyco/blood-benchmarks) (MIT License) for fairness rules, version stamping, and receipt-backed reporting.

4. **yyjson 0.10.0** (`tests/03-json/c/vendor/yyjson.c`, `tests/03-json/c/vendor/yyjson.h`, `tests/03-json/c/vendor/LICENSE`)
   - Source: [ibireme/yyjson](https://github.com/ibireme/yyjson) (tag `0.10.0`)
   - License: MIT License (Copyright (c) 2020 YaoYuan)

5. **Blood LLM Gateway example** (`tests/04-stream-proxy/blood/src/main.blood`)
   - Source: [anomalyco/blood](https://github.com/anomalyco/blood) (`examples/llm-gateway/src/main.blood`, tag `v0.0.28`)
   - License: MIT License (Copyright (c) Anomaly)

4. **bloodmotion** (installed externally for `tests/07-html-to-video`, not vendored)
   - Source: [bikinmotion/bloodmotion](https://github.com/bikinmotion/bloodmotion) (v0.5.0)
   - License: Apache License 2.0

5. **Remotion** (installed externally for `tests/07-html-to-video`, not vendored)
   - Source: [remotion-dev/remotion](https://github.com/remotion-dev/remotion) (@remotion/cli 4.0.552)
   - License: Remotion License (free for individuals and small teams; commercial license required for larger companies)

6. **llama.blood** (built externally from source for `tests/08-local-llm-inference`, not vendored)
   - Source: [Heman10x-NGU/llama.blood](https://github.com/Heman10x-NGU/llama.blood)
   - License: MIT License

7. **llama.cpp** (installed externally for `tests/08-local-llm-inference`, not vendored)
   - Source: [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) (build b13171)
   - License: MIT License

8. **bloodpdf** (installed externally for `tests/09-html-to-pdf`, not vendored)
   - Source: [ilyasakin/bloodpdf](https://github.com/ilyasakin/bloodpdf) (v1.6.0)
   - License: MIT License
