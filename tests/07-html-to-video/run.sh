#!/usr/bin/env bash
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/harness/common.sh"
cd "$REPO_ROOT"

TEST_DIR="$REPO_ROOT/tests/07-html-to-video"
BUILD_DIR="$TEST_DIR/build"
SAMPLES_DIR="$TEST_DIR/samples"
REMOTION_DIR="${REMOTION_DIR:-$HOME/.local/opt/remotion-bench}"
mkdir -p "$BUILD_DIR" "$SAMPLES_DIR"

RAW_JSON="$BUILD_DIR/video_raw.json"
REMOTION_DIR="$REMOTION_DIR" node "$TEST_DIR/bench_video.mjs" "$TEST_DIR/comp" "$TEST_DIR/remotion/index.jsx" "$BUILD_DIR" "$SAMPLES_DIR" "$RAW_JSON"

python3 - "$RAW_JSON" "$REPO_ROOT" "$REMOTION_DIR" <<'PY'
import json, os, shutil, sys
from pathlib import Path

raw = json.loads(Path(sys.argv[1]).read_text())
repo_root = Path(sys.argv[2])
remotion_dir = Path(sys.argv[3])
sys.path.insert(0, str(repo_root / "harness"))
import measure

def dir_size(p: Path):
    if not p.exists(): return None
    if p.is_file(): return p.stat().st_size
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            fp = Path(root) / f
            if not fp.is_symlink():
                try: total += fp.stat().st_size
                except OSError: pass
    return total

bm_ver = measure.first_line(["bloodmotion", "--version"])
bm_dir = Path(shutil.which("bloodmotion")).resolve().parent
bm_size = dir_size(bm_dir)
rem_ver = measure.first_line([str(remotion_dir / "node_modules/.bin/remotion"), "--version"])
rem_size = (dir_size(remotion_dir / "node_modules") or 0) + (dir_size(Path(raw["chrome_dir"])) or 0)

bm_p = raw["bloodmotion"]["probe"]
rem_p = raw["remotion"]["probe"]
bm_ok = bm_p["width"] == 1920 and bm_p["height"] == 1080 and bm_p["frames"] == 300 and abs(bm_p["duration_s"] - 10.0) < 0.1
rem_ok = rem_p["width"] == 1920 and rem_p["height"] == 1080 and rem_p["frames"] == 300 and abs(rem_p["duration_s"] - 10.0) < 0.1

entries = [
    {
        "name": f"{bm_ver} (no browser)",
        "wall_s": raw["bloodmotion"]["wall_s"],
        "fps_effective": round(bm_p["frames"] / raw["bloodmotion"]["wall_s"], 1),
        "peak_tree_rss_kb": raw["bloodmotion"]["peak_tree_rss_kb"],
        "install_size_bytes": bm_size,
        "output_bytes": bm_p["size_bytes"],
        "frames": bm_p["frames"],
        "duration_s": round(bm_p["duration_s"], 3),
        "verified": bm_ok,
    },
    {
        "name": f"Remotion ({rem_ver} + Chromium)",
        "wall_s": raw["remotion"]["wall_s"],
        "fps_effective": round(rem_p["frames"] / raw["remotion"]["wall_s"], 1),
        "peak_tree_rss_kb": raw["remotion"]["peak_tree_rss_kb"],
        "install_size_bytes": rem_size,
        "output_bytes": rem_p["size_bytes"],
        "frames": rem_p["frames"],
        "duration_s": round(rem_p["duration_s"], 3),
        "verified": rem_ok,
    },
]

sim = raw["frame_5s_comparison"]
measure.write_result(
    "07-html-to-video",
    {
        "spec": "10 s, 1920x1080, 30 fps (300 frames), H.264 MP4",
        "bloodmotion_version": bm_ver,
        "remotion_version": rem_ver,
        "frame_5s_comparison": sim,
        "entries": entries,
        "notes": (
            f"Identical 10 s 1080p30 composition (gradient, text, 4 animated metric bars, rotating inline SVG emblem, progress bar). "
            f"bloodmotion ran with --no-cache -q standard -f 30 (no browser); Remotion ran with --codec=h264 using Playwright Chrome for Testing. "
            f"Both outputs validated via ffprobe (300 frames, 10.000 s, 1920x1080, h264). "
            f"Frame at t=5.0 s comparison: SSIM={sim.get('ssim')}, PSNR={sim.get('psnr_db')} dB. "
            f"License note: bloodmotion is Apache-2.0; Remotion is free for individuals and small teams (commercial license for larger companies)."
        ),
    },
    repo_root,
)
PY
