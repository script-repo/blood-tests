#!/usr/bin/env node
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const COMP_DIR = process.argv[2];
const REMOTION_ENTRY = process.argv[3];
const BUILD_DIR = process.argv[4];
const SAMPLES_DIR = process.argv[5];
const OUT_JSON = process.argv[6];
const REMOTION_DIR = process.env.REMOTION_DIR || path.join(process.env.HOME, ".local/opt/remotion-bench");

fs.mkdirSync(BUILD_DIR, { recursive: true });
fs.mkdirSync(SAMPLES_DIR, { recursive: true });

function getTreeRssKb(rootPid) {
  let pids;
  try { pids = fs.readdirSync("/proc").filter((d) => /^\d+$/.test(d)).map(Number); } catch { return 0; }
  const children = new Map();
  const rssMap = new Map();
  for (const pid of pids) {
    try {
      const status = fs.readFileSync("/proc/" + pid + "/status", "utf8");
      let ppid = 0, rss = 0;
      for (const line of status.split("\n")) {
        if (line.startsWith("PPid:")) ppid = Number(line.split(":")[1].trim());
        else if (line.startsWith("VmRSS:")) rss = Number(line.split(":")[1].trim().split(/\s+/)[0]);
      }
      if (!children.has(ppid)) children.set(ppid, []);
      children.get(ppid).push(pid);
      rssMap.set(pid, rss);
    } catch {}
  }
  let total = 0;
  const stack = [rootPid], seen = new Set();
  while (stack.length) {
    const p = stack.pop();
    if (seen.has(p)) continue;
    seen.add(p);
    total += rssMap.get(p) || 0;
    for (const c of children.get(p) || []) stack.push(c);
  }
  return total;
}

function runWithRss(cmd, args, opts = {}) {
  return new Promise((resolve, reject) => {
    const t0 = performance.now();
    const child = spawn(cmd, args, { ...opts, stdio: ["ignore", "pipe", "pipe"] });
    let stdout = "", stderr = "";
    child.stdout.on("data", (d) => (stdout += d.toString()));
    child.stderr.on("data", (d) => (stderr += d.toString()));
    let peak = 0;
    const sample = () => { const v = getTreeRssKb(child.pid); if (v > peak) peak = v; };
    sample();
    const timer = setInterval(sample, 25);
    child.on("close", (code) => {
      clearInterval(timer);
      sample();
      const wall_s = (performance.now() - t0) / 1000;
      if (code !== 0) reject(new Error(cmd + " exited " + code + ": " + stderr + "\n" + stdout));
      else resolve({ wall_s, peak_tree_rss_kb: peak, stdout, stderr });
    });
  });
}

function probeVideo(mp4Path) {
  const r = spawnSync("ffprobe", [
    "-v", "error",
    "-select_streams", "v:0",
    "-count_frames",
    "-show_entries", "stream=width,height,codec_name,nb_read_frames,r_frame_rate:format=duration,size",
    "-of", "json",
    mp4Path,
  ], { encoding: "utf8" });
  if (r.status !== 0) throw new Error("ffprobe failed: " + r.stderr);
  const j = JSON.parse(r.stdout);
  const s = j.streams[0];
  return {
    width: s.width,
    height: s.height,
    codec: s.codec_name,
    frames: Number(s.nb_read_frames),
    fps: s.r_frame_rate,
    duration_s: Number(j.format.duration),
    size_bytes: Number(j.format.size),
  };
}

function findChrome() {
  const base = path.join(process.env.HOME, ".cache/ms-playwright");
  const dirs = fs.readdirSync(base).filter((d) => d.startsWith("chromium-")).sort();
  for (let i = dirs.length - 1; i >= 0; i--) {
    for (const sub of ["chrome-linux64/chrome", "chrome-linux/chrome"]) {
      const p = path.join(base, dirs[i], sub);
      if (fs.existsSync(p)) return { exe: p, dir: path.join(base, dirs[i]) };
    }
  }
  throw new Error("No Playwright Chromium executable found");
}

const bmOut = path.join(BUILD_DIR, "out_bloodmotion.mp4");
const remOut = path.join(BUILD_DIR, "out_remotion.mp4");
fs.rmSync(bmOut, { force: true });
fs.rmSync(remOut, { force: true });

const bmRes = await runWithRss("bloodmotion", [
  "render", COMP_DIR, "-o", bmOut, "-f", "30", "--no-cache", "-q", "standard", "--quiet",
]);
const bmProbe = probeVideo(bmOut);

const chr = findChrome();
const remBin = path.join(REMOTION_DIR, "node_modules/.bin/remotion");
const remRes = await runWithRss(remBin, [
  "render", REMOTION_ENTRY, "main", remOut,
  "--browser-executable", chr.exe,
  "--codec=h264",
  "--log=error",
], { cwd: REMOTION_DIR });
const remProbe = probeVideo(remOut);

// Extract 5.0 s frame (frame 150) full-res for SSIM/PSNR and resized 960x540 for small repo PNGs
const bmFull = path.join(BUILD_DIR, "frame5_bm_full.png");
const remFull = path.join(BUILD_DIR, "frame5_rem_full.png");
spawnSync("ffmpeg", ["-y", "-ss", "5.0", "-i", bmOut, "-frames:v", "1", bmFull], { stdio: "ignore" });
spawnSync("ffmpeg", ["-y", "-ss", "5.0", "-i", remOut, "-frames:v", "1", remFull], { stdio: "ignore" });

const sim = spawnSync("ffmpeg", ["-i", bmFull, "-i", remFull, "-lavfi", "ssim;[0:v][1:v]psnr", "-f", "null", "-"], { encoding: "utf8" });
const ssimM = (sim.stderr || "").match(/All:([0-9.]+)/);
const psnrM = (sim.stderr || "").match(/average:([0-9.inf]+)/);
const ssim = ssimM ? Number(ssimM[1]) : null;
const psnr = psnrM ? (psnrM[1] === "inf" ? 999 : Number(psnrM[1])) : null;

// Save 960x540 sample PNGs to keep repo lightweight
spawnSync("ffmpeg", ["-y", "-i", bmFull, "-vf", "scale=960:540", path.join(SAMPLES_DIR, "frame_5s_bloodmotion.png")], { stdio: "ignore" });
spawnSync("ffmpeg", ["-y", "-i", remFull, "-vf", "scale=960:540", path.join(SAMPLES_DIR, "frame_5s_remotion.png")], { stdio: "ignore" });

const out = {
  chrome_dir: chr.dir,
  bloodmotion: { wall_s: bmRes.wall_s, peak_tree_rss_kb: bmRes.peak_tree_rss_kb, probe: bmProbe },
  remotion: { wall_s: remRes.wall_s, peak_tree_rss_kb: remRes.peak_tree_rss_kb, probe: remProbe },
  frame_5s_comparison: { ssim, psnr_db: psnr },
};
fs.writeFileSync(OUT_JSON, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
