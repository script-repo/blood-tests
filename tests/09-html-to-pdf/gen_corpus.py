#!/usr/bin/env python3
"""Generate a deterministic corpus of 30 realistic HTML/CSS documents for Test 09."""
import base64
import struct
import sys
import zlib
from pathlib import Path

OUT_DIR = Path(sys.argv[1])
OUT_DIR.mkdir(parents=True, exist_ok=True)


def make_png_bytes(width: int, height: int, r0: int, g0: int, b0: int, r1: int, g1: int, b1: int) -> bytes:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        c = ctype + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        t = y / max(1, height - 1)
        r = int(r0 + (r1 - r0) * t)
        g = int(g0 + (g1 - g0) * t)
        b = int(b0 + (b1 - b0) * t)
        raw.extend(bytes([r, g, b]) * width)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")


BASE_CSS = """
@page { size: A4; margin: 16mm; }
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  color: #1a202c;
  line-height: 1.45;
  margin: 0;
  font-size: 11px;
}
h1, h2, h3 { margin: 0 0 8px 0; color: #0f172a; }
table { width: 100%; border-collapse: collapse; margin: 12px 0; }
th, td { padding: 7px 9px; border-bottom: 1px solid #e2e8f0; text-align: left; }
th { background: #f8fafc; font-weight: 600; color: #334155; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 9px; font-weight: 600; background: #e0f2fe; color: #0369a1; }
"""


def gen_invoice(idx: int) -> str:
    n_items = 6 + (idx % 7)
    rows = []
    subtotal = 0.0
    services = [
        "Systems Architecture Review", "Compiler Optimization Sprint", "Distributed Storage Audit",
        "CI/CD Pipeline Hardening", "Memory Footprint Profiling", "WebAssembly Porting",
        "Security & Capability Review", "Database Query Tuning", "Telemetry Dashboard Build",
        "On-Call Reliability Retainer", "Load Testing & Benchmarking", "SDK Documentation Pass"
    ]
    for j in range(n_items):
        qty = 2 + ((idx * 3 + j) % 12)
        rate = 140.0 + ((idx * 17 + j * 23) % 90)
        amt = qty * rate
        subtotal += amt
        svc = services[(idx + j) % len(services)]
        rows.append(f"<tr><td>{j+1:02d}</td><td>{svc} (Phase {j+1})</td><td class='num'>{qty} hrs</td><td class='num'>${rate:,.2f}</td><td class='num'>${amt:,.2f}</td></tr>")
    tax = subtotal * 0.13
    total = subtotal + tax
    inv_no = f"INV-2026-{1000 + idx}"
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{inv_no}</title><style>
{BASE_CSS}
.hdr {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #0f172a; padding-bottom: 12px; margin-bottom: 16px; }}
.brand {{ font-size: 20px; font-weight: 800; letter-spacing: -0.5px; }}
.meta {{ text-align: right; color: #475569; }}
.grid2 {{ display: flex; justify-content: space-between; gap: 24px; margin-bottom: 16px; }}
.box {{ flex: 1; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 12px; }}
.totals {{ width: 260px; margin-left: auto; margin-top: 10px; }}
.totals td {{ border-bottom: 1px solid #cbd5e1; }}
.totals .grand td {{ font-weight: 800; font-size: 13px; border-top: 2px solid #0f172a; border-bottom: none; }}
.footer {{ margin-top: 24px; padding-top: 10px; border-top: 1px solid #e2e8f0; color: #64748b; font-size: 10px; }}
</style></head><body>
<div class="hdr">
  <div><div class="brand">NORTHSTAR SYSTEMS INC.</div><div>401 King Street West, Suite 800, Toronto, ON</div></div>
  <div class="meta"><h2>{inv_no}</h2><div>Issued: 2026-12-{10 + idx:02d}</div><div>Due: Net 30</div><span class="badge">VERIFIED</span></div>
</div>
<div class="grid2">
  <div class="box"><strong>Bill To</strong><br>Meridian Compute Corp. (#{idx+1})<br>2200 Mission St, San Francisco, CA 94110<br>AP Contact: billing-team-{idx+1}@meridian.example</div>
  <div class="box"><strong>Project Reference</strong><br>Contract: MSA-2026-0{idx+1}<br>Cost Center: ENG-PERF-{200+idx}<br>Currency: USD</div>
</div>
<table>
  <thead><tr><th>#</th><th>Description</th><th class="num">Qty</th><th class="num">Unit Rate</th><th class="num">Amount</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>
<table class="totals">
  <tr><td>Subtotal</td><td class="num">${subtotal:,.2f}</td></tr>
  <tr><td>HST / Tax (13%)</td><td class="num">${tax:,.2f}</td></tr>
  <tr class="grand"><td>Total Due</td><td class="num">${total:,.2f}</td></tr>
</table>
<div class="footer">Payment via ACH/Wire to Northstar Systems Inc. Reference {inv_no} on all remittances. Questions: finance@northstar.example.</div>
</body></html>"""


def gen_report(idx: int) -> str:
    bars = []
    for k in range(8):
        val = 30 + ((idx * 19 + k * 27) % 140)
        x = 20 + k * 58
        y = 180 - val
        bars.append(f'<rect x="{x}" y="{y}" width="38" height="{val}" rx="4" fill="#2563eb"/>'
                    f'<text x="{x+19}" y="196" text-anchor="middle" font-size="10" fill="#475569">Q{(k%4)+1}</text>')
    rows = []
    for r in range(14):
        p50 = 1.2 + ((idx + r * 3) % 25) * 0.4
        p99 = p50 * 2.4 + 1.1
        rss = 18 + ((idx * 7 + r * 11) % 90)
        rows.append(f"<tr><td>service-node-{r+1:02d}</td><td class='num'>{1200 + r*185 + idx*40:,}</td><td class='num'>{p50:.1f} ms</td><td class='num'>{p99:.1f} ms</td><td class='num'>{rss} MiB</td></tr>")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Performance Report #{idx+1}</title><style>
{BASE_CSS}
.kpis {{ display: flex; gap: 10px; margin: 12px 0; }}
.kpi {{ flex: 1; border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px; background: #f8fafc; }}
.kpi .v {{ font-size: 18px; font-weight: 800; color: #0f172a; }}
.kpi .l {{ font-size: 9px; text-transform: uppercase; color: #64748b; }}
.callout {{ border-left: 4px solid #2563eb; background: #eff6ff; padding: 10px 12px; margin: 12px 0; border-radius: 0 4px 4px 0; }}
</style></head><body>
<h1>Quarterly Systems Telemetry Report #{idx+1}</h1>
<p>Cluster cohort <strong>prod-us-east-{idx+1}</strong> — automated latency, throughput, and memory footprint summary for Q4 2026.</p>
<div class="kpis">
  <div class="kpi"><div class="l">Throughput</div><div class="v">{42 + idx*3}.8k req/s</div></div>
  <div class="kpi"><div class="l">Median Latency</div><div class="v">{2.1 + idx*0.15:.2f} ms</div></div>
  <div class="kpi"><div class="l">Peak RSS</div><div class="v">{64 + idx*4} MiB</div></div>
  <div class="kpi"><div class="l">Error Rate</div><div class="v">0.00{idx+1}%</div></div>
</div>
<div class="callout"><strong>Key Finding:</strong> Zero-GC worker pools reduced tail latency (p99) by 38% across cohort prod-us-east-{idx+1} while keeping resident memory under 128 MiB per instance.</div>
<h2>Throughput Trend (Requests/sec Index)</h2>
<svg width="500" height="205" viewBox="0 0 500 205" xmlns="http://www.w3.org/2000/svg" style="display:block;margin:8px 0;border:1px solid #e2e8f0;border-radius:6px;background:#fff;">
  {''.join(bars)}
</svg>
<h2>Per-Node Breakdown</h2>
<table>
  <thead><tr><th>Node</th><th class="num">Req/s</th><th class="num">p50</th><th class="num">p99</th><th class="num">Peak RSS</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>
</body></html>"""


def gen_article(idx: int) -> str:
    img_b64 = base64.b64encode(make_png_bytes(320, 110, 20 + idx * 15, 60, 140, 220, 90 + idx * 10, 70)).decode("ascii")
    sections = []
    for s in range(6):
        sections.append(f"""
<h2>{s+1}. Architectural Dimension {s+1} (Study #{idx+1})</h2>
<p>Modern native compilers eliminate garbage-collection pauses by tracking ownership statically across compilation units. In benchmark cohort {idx+1}, section {s+1}, we observe deterministic memory reclamation with tight binary footprints and minimal cold-start overhead.</p>
<p>When HTML documents are converted to PDF without launching a multi-process browser engine, both resident set size and initialization latency drop by an order of magnitude. Typography, flexbox layouts, tables, and vector graphics still render cleanly to A4 pages.</p>
<ul>
  <li>Deterministic pagination and reproducible byte output for archival pipelines (study {idx+1}.{s+1}).</li>
  <li>Zero network access during rendering eliminates SSRF attack surfaces in server-side invoice generators.</li>
  <li>Linear memory usage scales smoothly across batch workloads of tens to thousands of documents.</li>
</ul>""")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Technical Article #{idx+1}</title><style>
{BASE_CSS}
.hero {{ width: 100%; height: 110px; object-fit: cover; border-radius: 6px; margin: 10px 0 14px 0; display: block; }}
.byline {{ color: #64748b; font-size: 10px; margin-bottom: 12px; }}
</style></head><body>
<h1>Deterministic Document Rendering at Native Speed — Monograph #{idx+1}</h1>
<div class="byline">By Systems Research Group · Published December 2026 · Document ID ART-2026-{idx+1:02d}</div>
<img class="hero" src="data:image/png;base64,{img_b64}" alt="Cohort gradient banner" />
{''.join(sections)}
</body></html>"""


def gen_resume(idx: int) -> str:
    names = ["Alex Mercer", "Jordan Patel", "Samira Chen", "Devon Brooks", "Morgan Silva", "Taylor Okafor"]
    name = names[idx % len(names)]
    skills = ["Systems Programming", "C / C++", "Rust", "Go", "Blood", "LLVM", "Linux Kernel", "SQL", "WebAssembly", "Distributed Systems"]
    pills = "".join(f"<span class='pill'>{s}</span>" for s in skills)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Resume - {name}</title><style>
{BASE_CSS}
.layout {{ display: flex; gap: 18px; }}
.side {{ width: 32%; background: #0f172a; color: #f8fafc; padding: 16px; border-radius: 6px; }}
.side h1 {{ color: #fff; font-size: 18px; }}
.side h3 {{ color: #93c5fd; font-size: 10px; text-transform: uppercase; margin-top: 14px; border-bottom: 1px solid #334155; padding-bottom: 4px; }}
.main {{ flex: 1; }}
.pill {{ display: inline-block; background: #1e293b; color: #e2e8f0; border: 1px solid #334155; padding: 2px 6px; border-radius: 4px; margin: 2px; font-size: 9px; }}
.role {{ margin-bottom: 12px; }}
.role-hdr {{ display: flex; justify-content: space-between; font-weight: 700; color: #0f172a; }}
.org {{ color: #2563eb; font-size: 10px; margin-bottom: 4px; }}
</style></head><body>
<div class="layout">
  <div class="side">
    <h1>{name}</h1>
    <div style="color:#cbd5e1;font-size:10px;">Staff Systems Engineer</div>
    <h3>Contact</h3>
    <div>Toronto, ON, Canada</div>
    <div>candidate-{idx+1}@example.org</div>
    <div>github.com/eng-{idx+1}</div>
    <h3>Core Skills</h3>
    <div>{pills}</div>
    <h3>Education</h3>
    <div><strong>B.A.Sc. Computer Engineering</strong><br>University of Waterloo</div>
  </div>
  <div class="main">
    <h2>Experience</h2>
    <div class="role">
      <div class="role-hdr"><span>Staff Performance Engineer</span><span>2023 – 2026</span></div>
      <div class="org">Helios Runtime Labs · Cohort #{idx+1}</div>
      <ul>
        <li>Designed low-overhead native PDF and HTML rendering pipelines achieving sub-20 ms p50 document generation.</li>
        <li>Cut production worker peak RSS from 850 MiB to 24 MiB across 1,200 stateless container replicas.</li>
        <li>Led compiler benchmarking suite comparing Blood, Rust, C, and Go across I/O and SIMD workloads.</li>
      </ul>
    </div>
    <div class="role">
      <div class="role-hdr"><span>Senior Distributed Systems Engineer</span><span>2020 – 2023</span></div>
      <div class="org">Boreal Cloud Infrastructure</div>
      <ul>
        <li>Built high-throughput telemetry ingestion handling 400k events/sec per host with zero GC pauses.</li>
        <li>Authored automated regression harnesses for memory, latency, and binary size tracking in CI.</li>
      </ul>
    </div>
    <div class="role">
      <div class="role-hdr"><span>Systems Software Engineer</span><span>2017 – 2020</span></div>
      <div class="org">Cascade Storage Inc.</div>
      <ul>
        <li>Implemented log-structured storage compaction engine in C and Rust with deterministic crash recovery.</li>
      </ul>
    </div>
    <h2>Selected Projects</h2>
    <p><strong>Zero-Copy Benchmark Harness</strong> — Open-source suite measuring wall time, process-tree RSS, and binary size across compiled languages.</p>
  </div>
</div>
</body></html>"""


docs = []
for i in range(10):
    p = OUT_DIR / f"invoice_{i+1:02d}.html"
    p.write_text(gen_invoice(i), encoding="utf-8")
    docs.append(p.name)
for i in range(8):
    p = OUT_DIR / f"report_{i+1:02d}.html"
    p.write_text(gen_report(i), encoding="utf-8")
    docs.append(p.name)
for i in range(6):
    p = OUT_DIR / f"article_{i+1:02d}.html"
    p.write_text(gen_article(i), encoding="utf-8")
    docs.append(p.name)
for i in range(6):
    p = OUT_DIR / f"resume_{i+1:02d}.html"
    p.write_text(gen_resume(i), encoding="utf-8")
    docs.append(p.name)

print(f"Generated {len(docs)} HTML documents in {OUT_DIR}")
