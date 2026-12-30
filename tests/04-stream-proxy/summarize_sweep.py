#!/usr/bin/env python3
"""Summarize a test 4b sweep JSONL into JSON + CSV and draw the chart.

Usage:
  summarize_sweep.py RAW.jsonl OUT_PREFIX [--diag DIAG.jsonl] [--chart OUT.png]

OUT_PREFIX gets .json and .csv. Medians are across the verified repetitions of
each (streams, language) cell; p99 spread is min-max across those repetitions.
"""
import csv
import json
import statistics
import sys
from pathlib import Path

METRICS = ["latency_p50_ms", "latency_p95_ms", "latency_p99_ms", "latency_max_ms", "cpu_s", "peak_rss_kb"]
LANGS = ["blood", "rust", "go"]


def load(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def summarize(runs):
    cells = {}
    for r in runs:
        cells.setdefault((r["streams"], r["lang"]), []).append(r)
    out = []
    for (streams, lang), rs in sorted(cells.items(), key=lambda kv: (kv[0][0], LANGS.index(kv[0][1]) if kv[0][1] in LANGS else 9)):
        good = [r for r in rs if r.get("ok")]
        cell = {
            "streams": streams,
            "lang": lang,
            "workers": sorted({r["workers"] for r in rs}),
            "runs": len(rs),
            "verified_runs": len(good),
            "failed_runs": [
                {"seq": r["seq"], "cycle": r["cycle"], "error": r.get("error") or r.get("first_error") or "verification failed",
                 "passed_streams": r.get("passed_streams"), "total_tokens": r.get("total_tokens")}
                for r in rs if not r.get("ok")
            ],
        }
        for m in METRICS:
            vals = [r[m] for r in good if r.get(m) is not None]
            if vals:
                cell[m] = {"median": round(statistics.median(vals), 3), "min": round(min(vals), 3), "max": round(max(vals), 3)}
        if good and good[0].get("peak_rss_kb") is not None:
            cell["peak_rss_mib_median"] = round(cell["peak_rss_kb"]["median"] / 1024, 2)
        loads = [r["loadavg_before"][0] for r in rs if r.get("loadavg_before")]
        if loads:
            cell["loadavg_1m"] = {"median": round(statistics.median(loads), 2), "min": round(min(loads), 2), "max": round(max(loads), 2)}
        out.append(cell)
    return out


def knee(summary):
    """Measured-rule knee: first level where Blood's median p99 is > 2x its
    64-stream median p99, and first level where it is > 2x the worse of the
    Rust and Go median p99 at the same level."""
    by = {(c["streams"], c["lang"]): c for c in summary}
    levels = sorted({c["streams"] for c in summary})
    base = by.get((levels[0], "blood"), {}).get("latency_p99_ms", {}).get("median")
    res = {"rule_vs_64": "first level where Blood median p99 > 2x Blood median p99 at the lowest level",
           "rule_vs_baselines": "first level where Blood median p99 > 2x the higher of Rust and Go median p99 at that level",
           "blood_p99_at_lowest_level_ms": base, "vs_64": None, "vs_baselines": None, "per_level": []}
    for lv in levels:
        b = by.get((lv, "blood"), {}).get("latency_p99_ms", {}).get("median")
        ru = by.get((lv, "rust"), {}).get("latency_p99_ms", {}).get("median")
        go = by.get((lv, "go"), {}).get("latency_p99_ms", {}).get("median")
        row = {"streams": lv, "blood_p99_ms": b, "rust_p99_ms": ru, "go_p99_ms": go}
        if b is not None and base:
            row["blood_p99_over_lowest"] = round(b / base, 2)
            if res["vs_64"] is None and b > 2 * base:
                res["vs_64"] = lv
        if b is not None and ru is not None and go is not None:
            row["blood_p99_over_worse_baseline"] = round(b / max(ru, go), 2)
            if res["vs_baselines"] is None and b > 2 * max(ru, go):
                res["vs_baselines"] = lv
        for m, key in [("cpu_s", "cpu"), ("peak_rss_kb", "rss")]:
            vals = {lg: by.get((lv, lg), {}).get(m, {}).get("median") for lg in LANGS}
            if all(v is not None for v in vals.values()):
                row[f"least_{key}"] = min(vals, key=vals.get)
                row[f"{key}_medians"] = vals
        res["per_level"].append(row)
    return res


def write_csv(path, runs):
    cols = ["label", "seq", "cycle", "position", "lang", "streams", "chunks", "interval_ms", "workers", "ok", "verified",
            "passed_streams", "peak_open", "total_tokens", "expected_tokens", "elapsed_s", "latency_p50_ms", "latency_p95_ms",
            "latency_p99_ms", "latency_max_ms", "cpu_s", "peak_rss_kb", "loadavg_1m_before", "started_local", "error"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in runs:
            row = []
            for c in cols:
                if c == "loadavg_1m_before":
                    row.append(r.get("loadavg_before", [None])[0])
                elif c == "error":
                    row.append(r.get("error") or r.get("first_error") or "")
                else:
                    row.append(r.get(c, ""))
            w.writerow(row)


def chart(path, summary, diag=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"blood": "#d62728", "rust": "#ff7f0e", "go": "#1f77b4"}
    labels = {"blood": "Blood (pkg/http)", "rust": "Rust (tokio + hyper 1)", "go": "Go (net/http ReverseProxy)"}
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
    panels = [("latency_p99_ms", "p99 end-to-end latency per token (ms)", 1.0),
              ("cpu_s", "Proxy CPU time, utime+stime (s)", 1.0),
              ("peak_rss_kb", "Proxy peak RSS, VmHWM (MiB)", 1 / 1024)]
    levels = sorted({c["streams"] for c in summary})
    for ax, (m, title, scale) in zip(axes, panels):
        for lg in LANGS:
            xs, ys, lo, hi = [], [], [], []
            for c in summary:
                if c["lang"] == lg and m in c:
                    xs.append(c["streams"])
                    ys.append(c[m]["median"] * scale)
                    lo.append(c[m]["min"] * scale)
                    hi.append(c[m]["max"] * scale)
            if not xs:
                continue
            ax.plot(xs, ys, marker="o", color=colors[lg], label=labels[lg])
            if m == "latency_p99_ms":
                ax.fill_between(xs, lo, hi, color=colors[lg], alpha=0.15, linewidth=0)
        if m == "latency_p99_ms" and diag:
            dx = [c["streams"] for c in diag if c["lang"] == "blood" and m in c]
            dy = [c[m]["median"] for c in diag if c["lang"] == "blood" and m in c]
            if dx:
                ax.plot(dx, dy, marker="D", linestyle="none", markersize=9, markerfacecolor="none",
                        markeredgecolor=colors["blood"], markeredgewidth=2,
                        label=f"Blood, {diag[0]['workers'][0]} workers (diagnostic)")
        ax.set_xscale("log", base=2)
        ax.set_xticks(levels)
        ax.set_xticklabels([str(x) for x in levels])
        ax.set_xlabel("Concurrent SSE streams")
        ax.set_title(title)
        ax.grid(True, which="both", alpha=0.3)
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("median of 5 runs; band = min-max")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("Test 4b: streaming proxy concurrency sweep (300 tokens/stream @ 100 ms, 4 worker threads)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    print(f"Wrote {path}")


def main():
    args = sys.argv[1:]
    diag_path = chart_path = None
    if "--diag" in args:
        i = args.index("--diag"); diag_path = args[i + 1]; del args[i:i + 2]
    if "--chart" in args:
        i = args.index("--chart"); chart_path = args[i + 1]; del args[i:i + 2]
    raw, prefix = args[0], args[1]
    runs = load(raw)
    summary = summarize(runs)
    doc = {"raw_file": Path(raw).name, "summary": summary, "knee": knee(summary)}
    if diag_path:
        d = summarize(load(diag_path))
        doc["diagnostic"] = {"note": "Diagnostic only, not part of the fair comparison: Blood rerun with a different worker count.",
                             "raw_file": Path(diag_path).name, "summary": d}
    Path(prefix + ".json").write_text(json.dumps(doc, indent=2) + "\n")
    allruns = runs + (load(diag_path) if diag_path else [])
    write_csv(prefix + ".csv", allruns)
    print(f"Wrote {prefix}.json and {prefix}.csv")
    if chart_path:
        chart(chart_path, summary, doc.get("diagnostic", {}).get("summary") if diag_path else None)


if __name__ == "__main__":
    main()
