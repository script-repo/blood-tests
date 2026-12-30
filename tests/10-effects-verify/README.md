# Test 10: Effect-Swapped Testing & Built-in Model Checking

Unlike Tests 1–9, Test 10 is a **capability showcase** highlighting two features built directly into Blood's type system and standard packages:

## Part A: Effect-Swapped Testing (Zero Mocking Boilerplate)

A small file-backed sliding-window rate limiter (`check_quota`) reads a config file, reads/writes a request-timestamp log, and queries the system clock.

- **Blood (`blood/quota.blood`):** declares `needs { std.sys.Fs, std.sys.Clock }` in the function signature. Production code runs on the real host; unit tests wrap the exact same function in `provide { std.sys.MemFs, std.sys.Clock.Fixed } { ... }`. **Zero interfaces, zero traits, zero DI wrappers, zero fake implementations.**
- **Go (`go/quota.go`, `go/quota_test.go`):** defines `FileSystem` and `Clock` interfaces, `RealFS`/`RealClock` adapters, and `MemFS`/`FixedClock` test fakes.
- **Rust (`rust/src/lib.rs`):** defines `Fs` and `Clock` traits, `RealFs`/`RealClock` impls, generic `check_quota<F: Fs, C: Clock>`, and `MemFs`/`FixedClock` test fakes.
- **C (`c/quota.c`):** defines `FsOps`/`ClockOps` function-pointer vtable structs, POSIX callbacks, and in-memory fake callbacks.

Scaffolding blocks are demarcated with `// SCAFFOLD:BEGIN` / `// SCAFFOLD:END` so the LOC count is auditable.

## Part B: Built-in Concurrency Model Checking (`pkg/verify`)

Models a 2-worker producer/consumer wakeup protocol using Blood's first-party `pkg/verify` library:
- **Planted bug (`BrokenWakeupModel`):** a worker checks `queue == 0` without holding a lock and sleeps in a separate step. `verify.spec(...).try_explore(...)` immediately finds a 5-step **lost-wakeup** counterexample:
  `worker0.check_empty -> worker1.check_empty -> producer.push_and_wake -> worker0.sleep -> worker1.sleep`
- **Fixed protocol (`FixedWakeupModel`):** workers check `queue == 0` and sleep atomically under a mutex. `pkg/verify` exhaustively proves all reachable interleavings preserve the invariant, and `verify.Symmetric` folds symmetric worker states.

In other ecosystems, comparable verification typically requires separate external tools such as **Loom** (Rust) or **TLA+** / **Spin**.

## Run

```sh
./tests/10-effects-verify/run.sh
```
