#!/usr/bin/env python3
"""Verify PDF validity, page counts, and extracted text parity via pdftotext + pdfinfo."""
import json, re, subprocess, sys
from pathlib import Path

bp_dir, chr_dir, samples_dir, out_json = map(Path, sys.argv[1:5])
samples_dir.mkdir(parents=True, exist_ok=True)

def pdf_pages(p: Path) -> int:
    out = subprocess.check_output(["pdfinfo", str(p)], text=True, errors="replace")
    m = re.search(r"Pages:\s*(\d+)", out)
    return int(m.group(1)) if m else 0

def pdf_tokens(p: Path) -> set:
    txt = subprocess.check_output(["pdftotext", str(p), "-"], text=True, errors="replace")
    return set(re.findall(r"[A-Za-z0-9]{2,}", txt.lower()))

bp_pdfs = sorted(bp_dir.glob("*.pdf"))
total = len(bp_pdfs)
valid_bp = valid_chr = same_pages = 0
overlaps, details = [], []

for bp_pdf in bp_pdfs:
    chr_pdf = chr_dir / bp_pdf.name
    p_bp, p_chr = pdf_pages(bp_pdf), pdf_pages(chr_pdf)
    if p_bp > 0: valid_bp += 1
    if p_chr > 0: valid_chr += 1
    if p_bp == p_chr: same_pages += 1
    t_bp, t_chr = pdf_tokens(bp_pdf), pdf_tokens(chr_pdf)
    union = len(t_bp | t_chr)
    jacc = len(t_bp & t_chr) / union if union else 1.0
    overlaps.append(jacc)
    details.append({"doc": bp_pdf.name, "bloodpdf_pages": p_bp, "chrome_pages": p_chr, "token_jaccard": round(jacc, 4)})

for stem in ["invoice_01", "resume_01"]:
    for tag, d in [("bloodpdf", bp_dir), ("chrome", chr_dir)]:
        pdf_path = d / f"{stem}.pdf"
        if pdf_path.exists():
            subprocess.check_call(["pdftoppm", "-png", "-r", "96", "-f", "1", "-l", "1", "-singlefile", str(pdf_path), str(samples_dir / f"{stem}_{tag}")])

summary = {
    "total_docs": total,
    "bloodpdf_valid": valid_bp,
    "chrome_valid": valid_chr,
    "exact_page_count_matches": same_pages,
    "mean_text_jaccard": round(sum(overlaps) / max(1, len(overlaps)), 4),
    "min_text_jaccard": round(min(overlaps) if overlaps else 0.0, 4),
    "details": details,
}
out_json.write_text(json.dumps(summary, indent=2))
print(json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))
