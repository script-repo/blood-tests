# Test 1: One Billion Row Challenge (1BRC)

Compares Blood, C, Rust, and Go on the 1,000,000,000-row (~13 GB) temperature aggregation workload.

- **Blood, C, Rust:** upstream implementations from [anomalyco/blood](https://github.com/anomalyco/blood) `bench/1brc/` (MIT, tag `v0.0.28`). All three use AVX2/SIMD scanning, open-addressed hash tables, and all available CPUs (16 threads on `lab-hp`).
- **Go:** clean, idiomatic parallel Go implementation (`go_1brc.go`) using `syscall.Mmap`, newline-aligned chunks across `runtime.NumCPU()` (16) goroutines, per-worker open-addressed hash tables, and exact integer tenths formatting (no SIMD assembly).
- **Dataset:** generated on demand via `gen_1brc.c` into `/mnt/vol00/home-lab-cache/blood-tests/measurements.txt` (override with `BRC_DATA_FILE`) and verified byte-for-byte against `expected_1b.out`.
- **NUMA note:** `lab-hp` has 2 NUMA nodes (2× Xeon E5-2623 v3, 8 threads per socket). Runs are unpinned across all 16 threads with warm page cache (1 warmup + 5 timed runs in `hyperfine`).
