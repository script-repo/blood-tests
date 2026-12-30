#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"
cd "$REPO_ROOT"

TEST_DIR="$REPO_ROOT/tests/09-html-to-pdf"
BUILD_DIR="$TEST_DIR/build"
CORPUS_DIR="$BUILD_DIR/corpus"
BP_OUT="$BUILD_DIR/out_bloodpdf"
CHR_OUT="$BUILD_DIR/out_chrome"
PLAYWRIGHT_DIR="${PLAYWRIGHT_DIR:-$HOME/.local/opt/playwright-bench}"

rm -rf "$CORPUS_DIR" "$BP_OUT" "$CHR_OUT"
mkdir -p "$BUILD_DIR"

python3 "$TEST_DIR/gen_corpus.py" "$CORPUS_DIR"

RAW_JSON="$BUILD_DIR/pdf_raw.json"
VERIFY_JSON="$BUILD_DIR/pdf_verify.json"

PLAYWRIGHT_DIR="$PLAYWRIGHT_DIR" node "$TEST_DIR/bench_pdf.mjs" "$CORPUS_DIR" "$BP_OUT" "$CHR_OUT" "$RAW_JSON"
python3 "$TEST_DIR/verify_pdf.py" "$BP_OUT" "$CHR_OUT" "$TEST_DIR/samples" "$VERIFY_JSON"

python3 - "$RAW_JSON" "$VERIFY_JSON" "$REPO_ROOT" <<'PY'
import json, os, shutil, sys
from pathlib import Path

raw = json.loads(Path(sys.argv[1]).read_text())
ver = json.loads(Path(sys.argv[2]).read_text())
repo_root = Path(sys.argv[3])
sys.path.insert(0, str(repo_root / "harness"))
import measure

def dir_size(p: Path):
    if p.is_file(): return p.stat().st_size
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            if not fp.is_symlink():
                try: total += fp.stat().st_size
                except OSError: pass
    return total

bp_bin = Path(shutil.which("bloodpdf")).resolve()
bp_size = dir_size(bp_bin)
bp_ver = measure.first_line(["bloodpdf", "--version"])
chr_cache = sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*"))
chr_size = dir_size(chr_cache[-1]) if chr_cache else None

entries = [
    {
        "name": f"{bp_ver} (CLI per-doc)",
        "wall_s": raw["bloodpdf"]["wall_s"],
        "per_doc_median_s": raw["bloodpdf"]["per_doc"]["median_s"],
        "per_doc_mean_s": raw["bloodpdf"]["per_doc"]["mean_s"],
        "peak_tree_rss_kb": raw["bloodpdf"]["peak_tree_rss_kb"],
        "install_size_bytes": bp_size,
        "total_pdf_bytes": raw["bloodpdf"]["total_pdf_bytes"],
        "avg_pdf_bytes": raw["bloodpdf"]["avg_pdf_bytes"],
        "verified": ver["bloodpdf_valid"] == ver["total_docs"] and ver["min_text_jaccard"] >= 0.90,
    },
    {
        "name": "Headless Chromium (Playwright page.pdf)",
        "wall_s": raw["chrome"]["wall_s"],
        "per_doc_median_s": raw["chrome"]["per_doc"]["median_s"],
        "per_doc_mean_s": raw["chrome"]["per_doc"]["mean_s"],
        "peak_tree_rss_kb": raw["chrome"]["peak_tree_rss_kb"],
        "install_size_bytes": chr_size,
        "total_pdf_bytes": raw["chrome"]["total_pdf_bytes"],
        "avg_pdf_bytes": raw["chrome"]["avg_pdf_bytes"],
        "verified": ver["chrome_valid"] == ver["total_docs"],
    },
]

measure.write_result(
    "09-html-to-pdf",
    {
        "docs": raw["docs"],
        "bloodpdf_version": bp_ver,
        "chromium_version": raw["chromium_version"],
        "verification": {
            "total_docs": ver["total_docs"],
            "bloodpdf_valid": ver["bloodpdf_valid"],
            "chrome_valid": ver["chrome_valid"],
            "exact_page_count_matches": ver["exact_page_count_matches"],
            "mean_text_jaccard": ver["mean_text_jaccard"],
            "min_text_jaccard": ver["min_text_jaccard"],
        },
        "entries": entries,
        "notes": (
            f"30 deterministic local HTML/CSS documents (10 invoices, 8 reports with SVG charts & tables, "
            f"6 multi-page articles with embedded PNGs, 6 two-column resumes) rendered to A4 PDF. "
            f"bloodpdf spawns a fresh process per document (30 cold starts); Headless Chromium keeps one "
            f"browser process warm across all 30 documents via Playwright page.pdf(). "
            f"Verification via pdfinfo + pdftotext: {ver['exact_page_count_matches']}/{ver['total_docs']} exact page-count matches, "
            f"mean extracted-text Jaccard similarity {ver['mean_text_jaccard']:.4f} (min {ver['min_text_jaccard']:.4f})."
        ),
    },
    repo_root,
)
PY
