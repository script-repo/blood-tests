#!/usr/bin/env bash
# Test 4b: concurrency sweep of the test 04 streaming proxy.
# Same workload as run.sh (300 tokens @ 100 ms per stream, proxies pinned to
# WORKERS worker threads, same warmup and verification); only the number of
# concurrent streams varies: 64, 128, 256, 512, 1024, 2048.
# Each level runs Blood, Rust and Go REPS times; the language order rotates
# once per cycle (cycle 1: Blood, Rust, Go; cycle 2: Rust, Go, Blood; ...).
#
# Environment overrides:
#   LEVELS=64,128,...   REPS=5   LANGS=blood,rust,go   WORKERS=4
#   LABEL=sweep         OUT=<jsonl path>
#   SKIP_BUILD=1        reuse the binaries already in build/
set -euo pipefail
source "$(dirname "$0")/../../harness/common.sh"

TEST_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

ulimit -Sn 16384 2>/dev/null || ulimit -Sn 8192 2>/dev/null || true
# 2,048 streams need ~2 descriptors per stream in each proxy plus the load
# generator; raise the soft limit as far as the hard limit allows (user-level).
hard="$(ulimit -Hn)"
if [[ "$hard" == "unlimited" ]] || (( hard > 16384 )); then
  ulimit -Sn "$hard" 2>/dev/null || true
fi

LEVELS="${LEVELS:-64,128,256,512,1024,2048}"
REPS="${REPS:-5}"
LANGS="${LANGS:-blood,rust,go}"
WORKERS="${WORKERS:-4}"
CHUNKS="${CHUNKS:-300}"
INTERVAL_MS="${INTERVAL_MS:-100}"
UPSTREAM_PORT="${UPSTREAM_PORT:-29100}"
PROXY_PORT="${PROXY_PORT:-29180}"
LABEL="${LABEL:-sweep}"
STAMP="$(date +%Y-%m-%d)"
OUT="${OUT:-$REPO_ROOT/results/04-stream-proxy/${LABEL}_${STAMP}.jsonl}"
mkdir -p "$(dirname "$OUT")"
if [[ -s "$OUT" ]]; then
  echo "Refusing to append to existing results file: $OUT (set OUT to a new path)" >&2
  exit 1
fi

if [[ "${SKIP_BUILD:-0}" != "1" ]]; then
  echo "==> Building 04-stream-proxy implementations"
  (cd "$TEST_DIR/loadgen" && go build -ldflags='-s -w' -o "$BUILD_DIR/loadgen" .)
  (cd "$TEST_DIR/blood" && BLOOD_CPU=x86-64-v3 blood build --release --lto=thin -o "$BUILD_DIR/blood_proxy")
  (cd "$TEST_DIR/go" && go build -ldflags='-s -w' -o "$BUILD_DIR/go_proxy" .)
  (cd "$TEST_DIR/rust" && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release)
  cp "$TEST_DIR/rust/target/release/rust_proxy" "$BUILD_DIR/rust_proxy"
fi

echo "==> Sweep (${LEVELS} streams x ${CHUNKS} tokens @ ${INTERVAL_MS}ms, ${WORKERS} workers, ${REPS} reps, langs=${LANGS}, nofile=$(ulimit -n))"
python3 "$TEST_DIR/sweep.py" --repo-root "$REPO_ROOT" --test-dir "$TEST_DIR" --build-dir "$BUILD_DIR" \
  --levels "$LEVELS" --reps "$REPS" --langs "$LANGS" --chunks "$CHUNKS" --interval-ms "$INTERVAL_MS" \
  --workers "$WORKERS" --upstream-port "$UPSTREAM_PORT" --proxy-port "$PROXY_PORT" --label "$LABEL" --out "$OUT"
echo "==> Raw runs written to $OUT"
