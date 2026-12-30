# Test 3: JSON Parse, Aggregate, and Re-Serialize

Benchmarks typed JSON deserialization, field aggregation, and re-serialization across Blood (`std.json` with `@derive(std.Json)`), C (`yyjson` 0.10.0), Rust (`serde_json`), and Go (`encoding/json`).

## Workload

Generated deterministically by `gen_data.py` (not committed to git):
1. **Large document (`data/03-json/events.json`, 76.55 MiB):** a `Batch` object containing 320,000 typed `Event` records (integers, strings, booleans, floats, string arrays). Each implementation parses the file into typed structs, aggregates 6 fields (`bytes_in`, `bytes_out`, `latency_us`, error count where `status >= 500`, and exact quarter-rounded `score` sum), and re-serializes the full `Batch` struct back to compact JSON.
2. **Small documents (`data/03-json/small_docs.ndjson`, 245 KiB):** 1,000 newline-delimited `Event` JSON objects, each parsed into a typed struct, aggregated, and re-serialized individually.

## Fairness & Verification

- C (`yyjson`) explicitly unpacks the parsed DOM into owned C `Event` structs and rebuilds the mutable document from those structs when re-serializing, matching the typed struct allocation/copy work done by Blood, Rust, and Go.
- During verification (`--verify-out`), every implementation writes its re-serialized 76.55 MiB JSON to disk and must match both the aggregate summary and the original `events.json` SHA-256 byte-for-byte.
- C LOC counts `c/main.c` only (excluding vendored `yyjson.c`/`yyjson.h`, MIT licensed, attributed in `THIRD_PARTY.md`).

## Run

```sh
./tests/03-json/run.sh
```
