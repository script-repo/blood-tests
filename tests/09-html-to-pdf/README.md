# Test 09: HTML/CSS to PDF (`bloodpdf` vs Headless Chromium)

Converts a deterministic local corpus of 30 realistic HTML/CSS documents to A4 PDF:
- 10 invoices (flex/grid headers, line-item tables, tax & totals)
- 8 technical telemetry reports (KPI cards, callouts, inline SVG bar charts, multi-row tables)
- 6 multi-page technical articles (embedded local PNG hero images, headings, lists)
- 6 styled two-column resumes (sidebar + experience timeline + skill pills)

## Implementations
- **bloodpdf 1.6.0** ([ilyasakin/bloodpdf](https://github.com/ilyasakin/bloodpdf), MIT): single 3.15 MiB native binary, invoked once per document (30 cold starts).
- **Headless Chromium** (Playwright `page.pdf({ format: 'A4', printBackground: true })`, Chrome 161): one warm browser process kept alive across all 30 documents (amortizing browser startup).

## Verification & Visual Parity
- Every output PDF is checked with `pdfinfo` (valid PDF + page count) and `pdftotext` (extracted-text token Jaccard similarity between `bloodpdf` and Chromium).
- Page-1 PNG renderings of `invoice_01` and `resume_01` from both engines are committed in `samples/`.

## Running
```bash
bash tests/09-html-to-pdf/run.sh
```
