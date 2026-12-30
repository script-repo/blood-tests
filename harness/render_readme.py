#!/usr/bin/env python3
"""Regenerate the Measured Results section of README.md from results/*/*.json."""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"
README_PATH = REPO_ROOT / "README.md"


def latest_json(test_dir: Path):
    files = sorted(test_dir.glob("*.json"))
    return json.loads(files[-1].read_text()) if files else None


def fmt_bytes(b):
    if b is None:
        return "—"
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KiB"
    return f"{b / (1024 * 1024):.2f} MiB"


def fmt_rss_kb(kb):
    if kb is None:
        return "—"
    if kb < 1024:
        return f"{kb} KiB"
    return f"{kb / 1024:.1f} MiB"


def fmt_time(sec):
    if sec is None:
        return "—"
    if sec < 0.01:
        return f"{sec * 1000:.2f} ms"
    if sec < 1.0:
        return f"{sec * 1000:.1f} ms"
    return f"{sec:.3f} s"


def render_01_1brc(d):
    lines = [
        f"### Test 1: One Billion Row Challenge (1BRC) — {d.get('rows_label', '1B rows')}",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` ({d['machine']['cpu_model']}, {d['machine']['threads']} threads, {d['machine']['numa_nodes']} NUMA nodes) · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Implementation | Median Time | Mean ± σ | Peak RSS | Binary (stripped) | LOC | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        t = row["time"]
        mean_str = fmt_time(t["mean_s"])
        if t.get("stddev_s") is not None:
            mean_str += f" ± {fmt_time(t['stddev_s'])}"
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_time(t['median_s'])} | {mean_str} | {fmt_rss_kb(row['peak_rss_kb'])} | {fmt_bytes(row['binary']['stripped_bytes'])} | {row['loc']} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def render_02_hello(d):
    lines = [
        "### Test 2: Hello World & Cold Start",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Implementation | Median Cold Start | Mean ± σ | Peak RSS | Binary (stripped) | Binary (unstripped) | LOC | Verified |",
        "|---|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        t = row["time"]
        mean_str = fmt_time(t["mean_s"])
        if t.get("stddev_s") is not None:
            mean_str += f" ± {fmt_time(t['stddev_s'])}"
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_time(t['median_s'])} | {mean_str} | {fmt_rss_kb(row['peak_rss_kb'])} | {fmt_bytes(row['binary']['stripped_bytes'])} | {fmt_bytes(row['binary']['unstripped_bytes'])} | {row['loc']} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def render_06_browser(d):
    lines = [
        f"### Test 6: Headless Browser Crawl ({d.get('pages', '?')} local JS-rendered pages + {d.get('screenshots', '?')} screenshots)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · `blood-browser` `{d['toolchains'].get('blood-browser', '?')}` vs Playwright `{d.get('chromium_version', 'Chromium')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Browser | Wall Time | Pages/sec | Peak Tree RSS | Install Size | Text Parity |",
        "|---|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        lines.append(
            f"| **{row['name']}** | {fmt_time(row['wall_s'])} | {row['pages_per_sec']:.1f} | {fmt_rss_kb(row['peak_tree_rss_kb'])} | {fmt_bytes(row['install_size_bytes'])} | {row['parity']} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def main():
    sections = []
    for test_id, fn in [
        ("01-1brc", render_01_1brc),
        ("02-hello-coldstart", render_02_hello),
        ("06-headless-browser", render_06_browser),
    ]:
        d = latest_json(RESULTS_DIR / test_id)
        if d:
            sections.append(fn(d))
    body = "\n\n".join(sections) if sections else "_No measured results yet._"
    readme = README_PATH.read_text(encoding="utf-8")
    start = "<!-- results:begin -->"
    end = "<!-- results:end -->"
    assert start in readme and end in readme, "Missing results markers in README.md"
    before = readme.split(start, 1)[0]
    after = readme.split(end, 1)[1]
    updated = f"{before}{start}\n{body}\n{end}{after}"
    README_PATH.write_text(updated, encoding="utf-8")
    print("Updated README.md")


if __name__ == "__main__":
    main()
