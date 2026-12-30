#!/usr/bin/env node
import { spawnSync, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const playwrightPath = process.env.PLAYWRIGHT_DIR
  ? path.join(process.env.PLAYWRIGHT_DIR, "node_modules/playwright")
  : "playwright";
const { chromium } = require(playwrightPath);

const CORPUS_DIR = process.argv[2];
const OUT_BP_DIR = process.argv[3];
const OUT_CHR_DIR = process.argv[4];
const OUT_JSON = process.argv[5];

fs.mkdirSync(OUT_BP_DIR, { recursive: true });
fs.mkdirSync(OUT_CHR_DIR, { recursive: true });

const htmlFiles = fs.readdirSync(CORPUS_DIR).filter((f) => f.endsWith(".html")).sort();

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

function startRssSampler(rootPid) {
  let peak = 0;
  const sample = () => { const v = getTreeRssKb(rootPid); if (v > peak) peak = v; };
  sample();
  const timer = setInterval(sample, 25);
  return { stop() { clearInterval(timer); sample(); return peak; } };
}

async function waitForPort(url, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try { const r = await fetch(url); if (r.ok) return await r.json(); } catch {}
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error("Timed out waiting for " + url);
}

function stats(arr) {
  const s = [...arr].sort((a, b) => a - b);
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  const mid = Math.floor(s.length / 2);
  const median = s.length % 2 === 1 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
  return { mean_s: mean, median_s: median, min_s: s[0], max_s: s[s.length - 1] };
}

async function benchBloodPdf() {
  const warmOut = path.join(OUT_BP_DIR, "_warmup.pdf");
  const w = spawnSync("bloodpdf", [path.join(CORPUS_DIR, htmlFiles[0]), "-o", warmOut, "--page-size", "A4"], { encoding: "utf8" });
  if (w.status !== 0) throw new Error("bloodpdf warmup failed: " + w.stderr);
  fs.rmSync(warmOut, { force: true });

  let peakRssKb = 0;
  for (const f of [htmlFiles[0], htmlFiles[10], htmlFiles[18], htmlFiles[24], htmlFiles[htmlFiles.length - 1]]) {
    const p = spawnSync("/usr/bin/time", ["-v", "bloodpdf", path.join(CORPUS_DIR, f), "-o", path.join(OUT_BP_DIR, "_rss.pdf"), "--page-size", "A4"], { encoding: "utf8" });
    const m = (p.stderr || "").match(/Maximum resident set size \(kbytes\):\s*(\d+)/);
    if (m) peakRssKb = Math.max(peakRssKb, Number(m[1]));
  }
  fs.rmSync(path.join(OUT_BP_DIR, "_rss.pdf"), { force: true });

  const perDoc = [];
  let totalBytes = 0;
  const tAll0 = performance.now();
  for (const f of htmlFiles) {
    const inPath = path.join(CORPUS_DIR, f);
    const outPath = path.join(OUT_BP_DIR, f.replace(/\.html$/, ".pdf"));
    const t0 = performance.now();
    const res = spawnSync("bloodpdf", [inPath, "-o", outPath, "--page-size", "A4"], { encoding: "utf8" });
    const dt = (performance.now() - t0) / 1000;
    if (res.status !== 0) throw new Error("bloodpdf failed on " + f + ": " + res.stderr);
    perDoc.push(dt);
    totalBytes += fs.statSync(outPath).size;
  }
  const wallS = (performance.now() - tAll0) / 1000;
  return { wall_s: wallS, per_doc: stats(perDoc), peak_tree_rss_kb: peakRssKb, total_pdf_bytes: totalBytes, avg_pdf_bytes: Math.round(totalBytes / htmlFiles.length) };
}

async function benchChromePdf() {
  const cdpPort = 19222;
  const exe = chromium.executablePath();
  const userDataDir = "/tmp/blood-tests-pdf-chrome-" + process.pid;
  fs.rmSync(userDataDir, { recursive: true, force: true });
  const tAll0 = performance.now();
  const proc = spawn(exe, ["--headless", "--disable-gpu", "--no-sandbox", "--remote-debugging-port=" + cdpPort, "--user-data-dir=" + userDataDir, "about:blank"], { stdio: "ignore" });
  const sampler = startRssSampler(proc.pid);
  try {
    const verInfo = await waitForPort("http://127.0.0.1:" + cdpPort + "/json/version");
    const browser = await chromium.connectOverCDP("http://127.0.0.1:" + cdpPort);
    const context = browser.contexts()[0] || (await browser.newContext());
    const page = context.pages()[0] || (await context.newPage());

    const perDoc = [];
    let totalBytes = 0;
    for (const f of htmlFiles) {
      const inPath = path.join(CORPUS_DIR, f);
      const outPath = path.join(OUT_CHR_DIR, f.replace(/\.html$/, ".pdf"));
      const t0 = performance.now();
      await page.goto("file://" + inPath, { waitUntil: "load" });
      await page.pdf({ path: outPath, format: "A4", printBackground: true });
      const dt = (performance.now() - t0) / 1000;
      perDoc.push(dt);
      totalBytes += fs.statSync(outPath).size;
    }
    const peakRssKb = sampler.stop();
    await browser.close();
    proc.kill("SIGTERM");
    const wallS = (performance.now() - tAll0) / 1000;
    fs.rmSync(userDataDir, { recursive: true, force: true });
    return { chromium_version: verInfo.Browser || "Chromium", wall_s: wallS, per_doc: stats(perDoc), peak_tree_rss_kb: peakRssKb, total_pdf_bytes: totalBytes, avg_pdf_bytes: Math.round(totalBytes / htmlFiles.length) };
  } catch (e) {
    sampler.stop();
    proc.kill("SIGKILL");
    fs.rmSync(userDataDir, { recursive: true, force: true });
    throw e;
  }
}

const bp = await benchBloodPdf();
const chr = await benchChromePdf();
const out = { docs: htmlFiles.length, chromium_version: chr.chromium_version, bloodpdf: bp, chrome: chr };
fs.writeFileSync(OUT_JSON, JSON.stringify(out, null, 2));
console.log(JSON.stringify(out, null, 2));
