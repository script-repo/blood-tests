#!/usr/bin/env python3
"""Render the Test 4b concurrency sweep section of README.md from saved data."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
sys.path.insert(0, str(ROOT / "tests" / "04-stream-proxy"))
import summarize_sweep as ss
import measure

DIR = ROOT / "results" / "04-stream-proxy"
DATE = sys.argv[1] if len(sys.argv) > 1 else sorted(DIR.glob("sweep_????-??-??.jsonl"))[-1].stem[6:]
BASE = f"sweep_{DATE}"
REL = "results/04-stream-proxy"
CHART = f"{REL}/{BASE}.png"
NAMES = {"blood": "Blood", "rust": "Rust", "go": "Go"}


def runs(suffix=""):
    p = DIR / f"{BASE}{suffix}.jsonl"
    return ss.load(p) if p.exists() else []


main = runs()
low = runs("_low_load")
diag = runs("_diagnostic_blood8")
summary = ss.summarize(main)
low_s = ss.summarize(low)
diag_s = ss.summarize(diag)


def table(cells):
    out = [
        "| Streams | Proxy | Workers | p50 (ms) | p95 (ms) | p99 (ms) | p99 min–max (ms) | Max (ms) | CPU (s) | Peak RSS (MiB) | Verified runs |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for c in cells:
        prefix = f"| {c['streams']:,} | {NAMES[c['lang']]} | {c['workers'][0]} |"
        if not c["verified_runs"]:
            out.append(prefix + f" — | — | — | — | — | — | — | 0/{c['runs']} |")
            continue
        g = lambda key: c[key]["median"]
        p = c["latency_p99_ms"]
        out.append(prefix + f" {g('latency_p50_ms'):.3f} | {g('latency_p95_ms'):.3f} | {p['median']:.3f} | {p['min']:.3f}–{p['max']:.3f} |"
                   f" {g('latency_max_ms'):.3f} | {g('cpu_s'):.2f} | {c['peak_rss_mib_median']:.1f} | {c['verified_runs']}/{c['runs']} |")
    return out


def rounds(rs, level=2048):
    out = ["| Round | Blood p99 (ms), load | Rust p99 (ms), load | Go p99 (ms), load |", "|---:|---:|---:|---:|"]
    for cyc in sorted({r["cycle"] for r in rs if r["streams"] == level}):
        row = []
        for lg in ["blood", "rust", "go"]:
            m = [r for r in rs if r["streams"] == level and r["cycle"] == cyc and r["lang"] == lg]
            if not m:
                row.append("—")
            elif m[0].get("ok"):
                r = m[0]
                row.append(f"{r['latency_p99_ms']:.3f} ({r['loadavg_before'][0]:.2f} → {r['loadavg_after'][0]:.2f})")
            else:
                row.append("FAIL")
        out.append(f"| {cyc} | " + " | ".join(row) + " |")
    return out


def loads(rs):
    v = [r[key][0] for r in rs for key in ("loadavg_before", "loadavg_after")]
    return min(v), max(v)


def cell(cells, level, lang):
    return next(c for c in cells if c["streams"] == level and c["lang"] == lang)


def val(cells, level, lang, metric="latency_p99_ms"):
    return cell(cells, level, lang)[metric]["median"]


def rss(cells, level, lang):
    return cell(cells, level, lang)["peak_rss_mib_median"]


k = ss.knee(summary)
lo, hi = loads(main)
ok = sum(bool(r.get("ok")) for r in main)
levels = sorted({r["streams"] for r in main})
fd = sorted({r["fd_limits"]["soft"] for r in main})

out_json = DIR / f"{BASE}.json"
old = json.loads(out_json.read_text()) if out_json.exists() else {}
doc = {
    "schema": 1,
    "test": "04-stream-proxy",
    "variant": "4b-concurrency-sweep",
    "date": DATE,
    "machine": old.get("machine") or measure.get_machine_info(),
    "toolchains": old.get("toolchains") or measure.get_toolchains(),
    "config": {
        "streams": levels, "chunks_per_stream": 300, "interval_ms": 100, "workers": 4, "repetitions": 5,
        "ordering": "Five cycles; each cycle runs every level from low to high. The three proxies run back to back at each level, rotating the order once per cycle.",
    },
    "loadavg_1m_range": {"min": round(lo, 2), "max": round(hi, 2)},
    "summary": summary,
    "knee": k,
    "runs": main,
}
ss.write_csv(DIR / f"{BASE}.csv", main)
if low:
    doc["supplementary_low_load"] = {"note": "Supplementary run at 2,048 streams after host load dropped; not included in main sweep medians.",
                                     "summary": low_s, "runs": low}
    ss.write_csv(DIR / f"{BASE}_low_load.csv", low)
if diag:
    doc["diagnostic_blood_8_workers"] = {"note": "Diagnostic only, not part of the fair comparison: Blood with 8 workers at 2,048 streams.",
                                         "summary": diag_s, "runs": diag}
    ss.write_csv(DIR / f"{BASE}_diagnostic_blood8.csv", diag)
out_json.write_text(json.dumps(doc, indent=2) + "\n")
ss.chart(ROOT / CHART, summary, diag_s or None)

L = [
    "## Test 4b: Concurrency sweep",
    "",
    f"_Measured {DATE}, starting {main[0]['started_local'][11:16]} ET, on @lab-hp@ · Blood @{doc['toolchains'].get('blood', 'unknown')}@_",
    "",
    "Repeats test 4 with 64, 128, 256, 512, 1,024 and 2,048 concurrent streams. Each stream still sends 300 tokens at 100 ms intervals, "
    "every proxy uses 4 worker threads, and the warmup and verification are the same. Each language ran 5 times per level; "
    "the three languages ran back to back at each level, and their order rotated each cycle.",
    "",
    "**Host conditions:** The main sweep ran on a shared, busy host. Unrelated workloads, including a local model server, used CPU during the early cycles, "
    f"and the host became quieter later. The 1-minute load average recorded immediately before and after the runs ranged from **{lo:.2f} to {hi:.2f}** "
    "on 16 hardware threads. Load average also includes the benchmark itself.",
    "",
    "### Measured",
    "",
    "Medians across verified runs. Latency is per token, from the upstream creating it to the client receiving it. "
    "The Max column is the median of each run's maximum latency. Peak RSS is VmHWM; CPU time is utime + stime during the timed run.",
    "",
    *table(summary),
    "",
    f"![p99 latency, CPU time and peak RSS versus concurrent streams]({CHART})",
    "",
    f"{ok}/{len(main)} runs passed verification (all streams open concurrently, every token present and in order). "
    f"The open-file soft limit was {', '.join(f'{x:,}' for x in fd)}.",
    "",
]

fails = [r for r in main + low + diag if not r.get("ok")]
if fails:
    L += ["Failed runs:", ""]
    for r in fails:
        L.append(f"- {r['label']}, cycle {r['cycle']}, {r['streams']} streams, {NAMES[r['lang']]}: {r.get('error') or r.get('first_error') or 'verification failed'}")
    L.append("")

L += [
    "#### 2,048 streams by round",
    "",
    "Each cell shows p99 latency and the 1-minute load average before → after that run.",
    "",
    *rounds(main),
    "",
]
if low:
    a, b = loads(low)
    L += [
        "#### Supplementary low-load run (2,048 streams)",
        "",
        f"Three additional interleaved runs per language after the main sweep, with 4 workers each. The 1-minute load average across these runs was {a:.2f}–{b:.2f}. "
        "Not included in the main medians or the chart.",
        "",
        *table(low_s),
        "",
        "Individual runs:",
        "",
        *rounds(low),
        "",
    ]
if diag:
    a, b = loads(diag)
    L += [
        "#### Diagnostic only: Blood with 8 workers (2,048 streams)",
        "",
        f"This is not part of the fair comparison, because the main comparison uses 4 workers. Blood ran {len(diag)} times with 8 workers; "
        f"the 1-minute load average was {a:.2f}–{b:.2f}.",
        "",
        *table(diag_s),
        "",
    ]

b64 = val(summary, levels[0], "blood")
L += ["### Interpretation", ""]
knee1, knee2 = k["vs_64"], k["vs_baselines"]


def resources(level):
    row = next(r for r in k["per_level"] if r["streams"] == level)
    parts = ", ".join(f"{NAMES[l]} {val(summary, level, l, 'cpu_s'):.2f} s CPU / {rss(summary, level, l):.1f} MiB" for l in ["blood", "rust", "go"])
    return f"Lowest median CPU: {NAMES[row['least_cpu']]}; lowest median memory: {NAMES[row['least_rss']]} ({parts})."


if knee1:
    b = val(summary, knee1, "blood")
    L.append(
        f"- **First rise:** Blood's median p99 at {levels[0]:,} streams was {b64:.3f} ms. The first level where it exceeded twice that value was "
        f"**{knee1:,} streams** ({b:.3f} ms, {b/b64:.2f}×). {resources(knee1)} "
        f"Blood's p99 at 1,024 streams was lower ({val(summary,1024,'blood'):.3f} ms), so the rise was not monotonic."
    )
else:
    L.append("- Blood's median p99 never exceeded twice its value at the lowest stream count.")
if knee2:
    b = val(summary, knee2, "blood")
    L.append(
        f"- **Clear separation:** The first level where Blood's median p99 was more than twice both Rust's and Go's was **{knee2:,} streams**: "
        f"{b:.3f} ms versus {val(summary,knee2,'rust'):.3f} ms (Rust) and {val(summary,knee2,'go'):.3f} ms (Go). {resources(knee2)}"
    )
least_rss = sum(1 for row in k["per_level"] if row.get("least_rss") == "blood")
not_cpu = [row["streams"] for row in k["per_level"] if row.get("least_cpu") != "blood"]
L.append(f"- **Resources:** Blood had the lowest median peak RSS at {least_rss} of {len(levels)} levels and the lowest median CPU time at "
         f"{len(levels)-len(not_cpu)} of {len(levels)} levels"
         + (f" (exception: {', '.join(f'{x:,}' for x in not_cpu)} streams)." if not_cpu else "."))
L.append(
    f"- **Variation:** Lower CPU and memory use did not give Blood the lowest tail latency at 2,048 streams. "
    f"This sweep did not reproduce the original single-run result at 1,024 streams (Blood p99 23.472 ms); the new median there was {val(summary,1024,'blood'):.3f} ms. "
    "Blood's p99 at 2,048 streams dropped in each successive round, while recorded load did not drop steadily, so recorded load average alone does not explain the variation."
)
if low:
    L.append(f"- **Low-load check:** In the supplementary run, median p99 at 2,048 streams was {val(low_s,2048,'blood'):.3f} ms for Blood, "
             f"{val(low_s,2048,'rust'):.3f} ms for Rust and {val(low_s,2048,'go'):.3f} ms for Go.")
if diag and cell(diag_s, 2048, "blood")["verified_runs"]:
    ref = val(low_s if low else summary, 2048, "blood")
    d = val(diag_s, 2048, "blood")
    L.append(f"- **Worker diagnostic:** Blood with 8 workers had a median p99 of {d:.3f} ms at 2,048 streams, versus {ref:.3f} ms with 4 workers "
             f"in the {'supplementary low-load run' if low else 'main sweep'}. "
             + ("However, the last 4-worker run immediately before the diagnostic was similar, and the diagnostic was not interleaved with 4-worker runs, so it does not establish that worker count causes the tail."
                if d < ref * 0.75 else
                "Doubling the workers did not cut the tail by a quarter or more, which suggests the 4-worker setting is not its only cause. The exact cause was not determined."))
L += [
    "- The Blood proxy is upstream @examples/llm-gateway@; these measurements describe that implementation and do not establish that the behavior is inherent to the Blood language.",
    "",
    f"Data: [combined JSON]({REL}/{BASE}.json), [per-run CSV]({REL}/{BASE}.csv), [raw JSONL]({REL}/{BASE}.jsonl)"
    + (f", [low-load CSV]({REL}/{BASE}_low_load.csv)" if low else "")
    + (f", [diagnostic CSV]({REL}/{BASE}_diagnostic_blood8.csv)" if diag else "") + ".",
]

readme_p = ROOT / "README.md"
readme = readme_p.read_text()
text = chr(10).join(L).replace("@", chr(96))
block = "<!-- sweep4b:begin -->" + chr(10) + text + chr(10) + "<!-- sweep4b:end -->"
if "<!-- sweep4b:begin -->" in readme:
    readme = re.sub(r"<!-- sweep4b:begin -->.*?<!-- sweep4b:end -->", lambda m: block, readme, flags=re.S)
else:
    assert "<!-- results:end -->" in readme
    readme = readme.replace("<!-- results:end -->" + chr(10), "<!-- results:end -->" + chr(10)*2 + block + chr(10), 1)

best = min(["rust", "go"], key=lambda l: val(summary, 2048, l))
row = (f"| 4b | [Proxy concurrency sweep, 64–2,048 streams](#test-4b-concurrency-sweep) | Blood p99 {b64:.2f} ms at 64 streams, "
       f"{val(summary,2048,'blood'):.2f} ms at 2,048 vs {val(summary,2048,best):.2f} ms ({NAMES[best]}); "
       f"lowest median memory at {least_rss}/{len(levels)} levels; measured on a shared host |")
readme = re.sub(r"^\| 4b \| [\[]Proxy concurrency sweep.*\n", "", readme, flags=re.M)
anchor4 = r"^\| 4 \| 1,024-stream SSE proxy \|.*$"
readme, n = re.subn("(" + anchor4 + ")", lambda m: m.group(1) + chr(10) + row, readme, flags=re.M)
assert n == 1

repro = chr(10).join(["# Test 4b: SSE proxy concurrency sweep (90 runs, about 46 minutes)",
                      "./tests/04-stream-proxy/sweep.sh", "python3 harness/render_sweep.py", "", ""])
if "./tests/04-stream-proxy/sweep.sh" not in readme:
    anchor = "# Test 5: Tiny MCP Server over stdio"
    assert anchor in readme
    readme = readme.replace(anchor, repro + anchor, 1)
suite = "| 4b | **SSE Proxy Concurrency Sweep** | Blood vs Rust, Go | Implemented (" + chr(96) + "tests/04-stream-proxy/sweep.sh" + chr(96) + ") |"
if suite not in readme:
    readme, n = re.subn(r"(^\| 4 \| \*\*1,024-Stream Concurrent Proxy\*\* \|.*$)",
                        lambda m: m.group(1) + chr(10) + suite, readme, flags=re.M)
    assert n == 1
readme_p.write_text(readme)
print("Updated README.md with Test 4b")
