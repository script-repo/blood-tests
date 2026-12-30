#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"

TEST_DIR="$REPO_ROOT/tests/06-headless-browser"
BUILD_DIR="$TEST_DIR/build"
mkdir -p "$BUILD_DIR"

PORT="${CORPUS_PORT:-18765}"
NUM_PAGES="${NUM_PAGES:-250}"
NUM_SCREENSHOTS="${NUM_SCREENSHOTS:-5}"
PLAYWRIGHT_DIR="${PLAYWRIGHT_DIR:-$HOME/.local/opt/playwright-bench}"

python3 "$TEST_DIR/corpus_server.py" "$PORT" "$NUM_PAGES" &
SRV_PID=$!
trap 'kill "$SRV_PID" 2>/dev/null || true' EXIT

for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then break; fi
  sleep 0.1
done

RAW_JSON="$BUILD_DIR/browser_raw.json"
CORPUS_PORT="$PORT" NUM_PAGES="$NUM_PAGES" NUM_SCREENSHOTS="$NUM_SCREENSHOTS" PLAYWRIGHT_DIR="$PLAYWRIGHT_DIR" \
  node "$TEST_DIR/bench_browser.mjs" "$RAW_JSON" "$BUILD_DIR/shots"

python3 - "$RAW_JSON" "$REPO_ROOT" <<'PY'
import json, os, shutil, sys
from pathlib import Path

raw = json.loads(Path(sys.argv[1]).read_text())
repo_root = Path(sys.argv[2])
sys.path.insert(0, str(Path(repo_root) / "harness"))
import measure

def dir_size(p: Path):
    if p.is_file():
        return p.stat().st_size
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            if not fp.is_symlink():
                try:
                    total += fp.stat().st_size
                except OSError:
                    pass
    return total

bb_path = Path(shutil.which("blood-browser")).resolve()
bb_size = dir_size(bb_path)

chr_cache = sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*"))
chr_size = dir_size(chr_cache[-1]) if chr_cache else None

parity = f"{raw['parity_matches']}/{raw['pages']}"
entries = [
    {
        "name": "blood-browser (Playwright CDP)",
        "wall_s": raw["blood_browser"]["wall_s"],
        "pages_per_sec": raw["blood_browser"]["pages_per_sec"],
        "peak_tree_rss_kb": raw["blood_browser"]["peak_tree_rss_kb"],
        "install_size_bytes": bb_size,
        "parity": parity,
    },
    {
        "name": "Headless Chromium (Playwright)",
        "wall_s": raw["chromium"]["wall_s"],
        "pages_per_sec": raw["chromium"]["pages_per_sec"],
        "peak_tree_rss_kb": raw["chromium"]["peak_tree_rss_kb"],
        "install_size_bytes": chr_size,
        "parity": "reference",
    },
]

measure.write_result(
    "06-headless-browser",
    {
        "pages": raw["pages"],
        "screenshots": raw["screenshots"],
        "chromium_version": raw["chromium_version"],
        "entries": entries,
        "notes": "Same Playwright script driving both browsers over CDP against a local 127.0.0.1 HTTP server (250 HTML+JS pages, waiting for JS DOM mutation, extracting title/text/links + 5 PNG screenshots). Peak RSS sums VmRSS across the entire process tree sampled every 25 ms.",
    },
    repo_root,
)
PY
