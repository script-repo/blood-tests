#!/usr/bin/env python3
"""Regenerate the Measured Results section of README.md from results/*/*.json."""
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"
README_PATH = REPO_ROOT / "README.md"


def latest_json(test_dir: Path):
    # Only the primary dated receipts; sweep summaries are stored alongside them.
    files = sorted(f for f in test_dir.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", f.name))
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



def render_07_video(d):
    sim = d.get("frame_5s_comparison") or {}
    lines = [
        f"### Test 7: HTML/CSS Motion to Video ({d.get('spec', '10 s 1080p30 MP4')})",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · `{d.get('bloodmotion_version', 'bloodmotion')}` vs Remotion `{d.get('remotion_version', '?')}` · t=5.0 s SSIM `{sim.get('ssim', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Renderer | Wall Time | Effective FPS | Peak Tree RSS | Install Size | Output MP4 | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_time(row['wall_s'])} | {row['fps_effective']:.1f} fps | {fmt_rss_kb(row['peak_tree_rss_kb'])} | {fmt_bytes(row['install_size_bytes'])} | {fmt_bytes(row['output_bytes'])} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return chr(10).join(lines)


def render_08_llm(d):
    gpu = d.get("gpu_before") or {}
    ag = d.get("shared_prefix_agents") or {}
    lines = [
        f"### Test 8: Local LLM Inference (`{d.get('model', 'Qwen3-4B Q4_K_M')}` on {gpu.get('gpu_name', 'RTX 3060 Ti')})",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · baseline free VRAM `{gpu.get('free_mib', '?')} MiB / {gpu.get('total_mib', '?')} MiB` (`llama-swap` idle) · commit `{d['machine']['git_commit']}`_",
        "",
        "| Engine | Prefill (`pp512`) | Decode (`tg128`) | Peak VRAM | Peak Host RSS | Binary / Full Install | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        ver = "PASS" if row["verified"] else "FAIL"
        size_str = f"{fmt_bytes(row['binary_bytes'])}"
        if row.get("install_size_bytes") and row["install_size_bytes"] != row["binary_bytes"]:
            size_str += f" ({fmt_bytes(row['install_size_bytes'])} w/ CUDA libs)"
        lines.append(
            f"| **{row['name']}** | {row['pp512_tok_s']:.1f} tok/s | {row['tg128_tok_s']:.2f} tok/s | {row['peak_vram_mib']} MiB | {fmt_rss_kb(row['peak_rss_kb'])} | {size_str} | {ver} |"
        )
    if ag:
        lines.append("")
        lines.append(
            f"**Shared-prefix 8-agent mode (`blood_cpp agents`, 512-tok shared prefix, 64 gen tokens x 8 = 512 tok):** "
            f"{ag.get('agents_compute_s', '?')} s compute ({ag.get('aggregate_decode_tok_s', '?')} aggregate decode tok/s) vs "
            f"{ag.get('sequential_compute_s', '?')} s sequential (**{ag.get('compute_speedup', '?')}x compute speedup**; "
            f"{ag.get('agents_wall_s', '?')} s vs {ag.get('sequential_wall_s', '?')} s wall = **{ag.get('wall_speedup', '?')}x wall speedup**)."
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return chr(10).join(lines)


def render_09_pdf(d):
    v = d.get("verification") or {}
    lines = [
        f"### Test 9: HTML/CSS to PDF ({d.get('docs', 30)} local documents)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · `{d.get('bloodpdf_version', 'bloodpdf')}` vs Playwright `{d.get('chromium_version', 'Chromium')}` · `{v.get('exact_page_count_matches', '?')}/{v.get('total_docs', '?')}` page matches, `{v.get('mean_text_jaccard', '?')}` text Jaccard · commit `{d['machine']['git_commit']}`_",
        "",
        "| Engine | Total Wall Time | Per-Doc Median | Peak Tree RSS | Install Size | Avg PDF Size | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_time(row['wall_s'])} | {fmt_time(row['per_doc_median_s'])} | {fmt_rss_kb(row['peak_tree_rss_kb'])} | {fmt_bytes(row['install_size_bytes'])} | {fmt_bytes(row['avg_pdf_bytes'])} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return chr(10).join(lines)



def render_03_json(d):
    ds = d.get("dataset", {})
    mb = ds.get("large_file_bytes", 0) / (1024 * 1024)
    lines = [
        f"### Test 3: JSON Parse, Aggregate & Re-Serialize ({mb:.2f} MiB + {ds.get('small_docs', 1000):,} small docs)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Implementation | Median Time | Throughput | Peak RSS | Binary (stripped) | LOC | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        t = row["time"]
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_time(t['median_s'])} | {row['throughput_mib_s']:.1f} MiB/s | {fmt_rss_kb(row['peak_rss_kb'])} | {fmt_bytes(row['binary']['stripped_bytes'])} | {row['loc']} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def render_04_proxy(d):
    cfg = d.get("config", {})
    lines = [
        f"### Test 4: {cfg.get('streams', 1024):,}-Stream Concurrent SSE Proxy ({cfg.get('total_tokens', 0):,} tokens, {cfg.get('workers', 4)} workers)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Implementation | Peak RSS | RSS / Stream | CPU Time | Latency p50 | Latency p99 | Binary (stripped) | LOC | Verified |",
        "|---|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        ver = f"PASS ({row['passed_streams']}/{row['streams']})" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {fmt_rss_kb(row['peak_rss_kb'])} | {row['rss_per_stream_kb']:.1f} KiB | {row['cpu_s']:.2f} s | {row['latency_p50_ms']:.3f} ms | {row['latency_p99_ms']:.3f} ms | {fmt_bytes(row['binary']['stripped_bytes'])} | {row['loc']} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def render_05_mcp(d):
    lines = [
        f"### Test 5: Tiny MCP Server over Stdio (protocol `{d.get('protocol_version', '2025-06-18')}`, {d.get('calls', 10000):,} tool calls)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "| Implementation | Median Cold Start | Throughput | Peak RSS | Binary / Install Size | LOC | Verified |",
        "|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for row in d["entries"]:
        ver = "PASS" if row["verified"] else "FAIL"
        sz = fmt_bytes(row["binary"]["stripped_bytes"])
        if row["binary"].get("note"):
            sz += " (deps)"
        lines.append(
            f"| **{row['name']}** | {fmt_time(row['cold_start']['median_s'])} | {row['throughput']['calls_per_sec']:,.0f} calls/s | {fmt_rss_kb(row['peak_rss_kb'])} | {sz} | {row['loc']} | {ver} |"
        )
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def render_10_effects_verify(d):
    pb = d["part_b_model_check"]
    lines = [
        "### Test 10: Effect-Swapped Testing & Built-in Model Checking (Showcase)",
        "",
        f"_Measured {d['date']} on `{d['machine']['host']}` · Blood `{d['toolchains'].get('blood', '?')}` · commit `{d['machine']['git_commit']}`_",
        "",
        "**Part A — Effect-swapped in-memory FS + fixed clock (same sliding-window quota checker):**",
        "",
        "| Implementation | Total LOC | Logic + Test LOC | Mocking / DI Scaffold LOC | Verified |",
        "|---|---:|---:|---:|:---:|",
    ]
    for row in d["part_a_effects"]:
        ver = "PASS" if row["verified"] else "FAIL"
        lines.append(
            f"| **{row['name']}** | {row['total_loc']} | {row['logic_and_test_loc']} | **{row['mock_scaffold_loc']}** | {ver} |"
        )
    lines.extend([
        "",
        f"**Part B — First-party `pkg/verify` concurrency model checking ({pb['protocol']}):**",
        "",
        "| Model | Verdict | States / Steps | Edges | Depth | Median Time |",
        "|---|---|---:|---:|---:|---:|",
        f"| **Planted bug (unlocked check-then-sleep)** | {pb['broken']['verdict']} (`{pb['broken']['invariant']}`) | {pb['broken']['counterexample_steps']}-step counterexample | — | — | {pb['broken']['median_time_us']} µs |",
        f"| **Fixed (mutex-guarded sleep)** | {pb['fixed']['verdict']} (exhaustive) | {pb['fixed']['states']} states | {pb['fixed']['edges']} | {pb['fixed']['depth']} | {pb['fixed']['median_time_us']} µs |",
        f"| **Fixed + symmetry folding** | Proved (canonical) | {pb['fixed_symmetry_folded']['states']} states (-{pb['fixed_symmetry_folded']['folded_cut']} folded) | — | — | {pb['fixed_symmetry_folded']['median_time_us']} µs |",
        "",
        f"Counterexample trace: `{pb['broken']['counterexample_trace']}`",
    ])
    if d.get("notes"):
        lines.append("")
        lines.append(f"_{d['notes']}_")
    return "\n".join(lines)


def main():
    sections = []
    for test_id, fn in [
        ("01-1brc", render_01_1brc),
        ("02-hello-coldstart", render_02_hello),
        ("03-json", render_03_json),
        ("04-stream-proxy", render_04_proxy),
        ("05-mcp-server", render_05_mcp),
        ("06-headless-browser", render_06_browser),
        ("07-html-to-video", render_07_video),
        ("08-local-llm-inference", render_08_llm),
        ("09-html-to-pdf", render_09_pdf),
        ("10-effects-verify", render_10_effects_verify),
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
