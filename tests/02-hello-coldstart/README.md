# Test 2: Hello World & Cold Start

Minimal `hello, world\n` written to stdout in Blood, C (dynamic and static), Rust (release), and Go (release).

Measures:
- **Cold-start latency:** `hyperfine -N --warmup 10 --runs 200` (direct exec without shell overhead)
- **Peak RSS:** median of 5 runs under `/usr/bin/time -v`
- **Binary size:** both unstripped and `strip`-ped executable sizes
- **LOC:** non-empty, non-comment source lines
