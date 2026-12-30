#!/usr/bin/env node
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const playwrightPath = process.env.PLAYWRIGHT_DIR
  ? path.join(process.env.PLAYWRIGHT_DIR, "node_modules/playwright")
  : "playwright";
const { chromium } = require(playwrightPath);

const PORT = Number(process.env.CORPUS_PORT || 18765);
const NUM_PAGES = Number(process.env.NUM_PAGES || 250);
const NUM_SCREENSHOTS = Number(process.env.NUM_SCREENSHOTS || 5);
const OUT_JSON = process.argv[2];
const SHOT_DIR = process.argv[3] || "/tmp/blood-browser-shots";
fs.mkdirSync(SHOT_DIR, { recursive: true });

function getTreeRssKb(rootPid) {
  let pids;
  try {
    pids = fs.readdirSync("/proc").filter((d) => /^\d+$/.test(d)).map(Number);
  } catch {
    return 0;
  }
  const children = new Map();
  const rssMap = new Map();
  for (const pid of pids) {
    try {
      const status = fs.readFileSync("/proc/" + pid + "/status", "utf8");
      let ppid = 0;
      let rss = 0;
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
  const stack = [rootPid];
  const seen = new Set();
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
  const sample = () => {
    const v = getTreeRssKb(rootPid);
    if (v > peak) peak = v;
  };
  sample();
  const timer = setInterval(sample, 25);
  return {
    stop() {
      clearInterval(timer);
      sample();
      return peak;
    },
  };
}

async function waitForPort(url, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error("Timed out waiting for " + url);
}

async function runCrawl(browser, tag) {
  const context = await browser.newContext({ viewport: { width: 1024, height: 768 } });
  const page = await context.newPage();
  const extracted = [];
  const t0 = performance.now();
  for (let i = 0; i < NUM_PAGES; i++) {
    const url = "http://127.0.0.1:" + PORT + "/page/" + i;
    await page.goto(url, { waitUntil: "load" });
    await page.waitForSelector('body[data-ready="true"]', { timeout: 5000 });
    const data = await page.evaluate(() => ({
      title: document.querySelector("#title")?.textContent?.trim() || "",
      dynamic: document.querySelector("#dynamic")?.textContent?.trim() || "",
      links: Array.from(document.querySelectorAll("a")).map((a) => a.getAttribute("href")),
    }));
    extracted.push(data);
    if (i < NUM_SCREENSHOTS) {
      await page.screenshot({ path: path.join(SHOT_DIR, tag + "_page_" + i + ".png") });
    }
  }
  const elapsedS = (performance.now() - t0) / 1000;
  await context.close();
  return { elapsedS, extracted };
}

async function benchChromium() {
  const cdpPort = 19223;
  // Prefer chromium-headless-shell if present, else chromium.executablePath()
  let exe = chromium.executablePath();
  const cacheDir = path.join(process.env.HOME, ".cache/ms-playwright");
  try {
    const shells = fs.readdirSync(cacheDir).filter((d) => d.startsWith("chromium_headless_shell-")).sort();
    if (shells.length) {
      const cand = path.join(cacheDir, shells[shells.length - 1], "chrome-headless-shell-linux64", "chrome-headless-shell");
      if (fs.existsSync(cand)) exe = cand;
    }
  } catch {}
  const child = spawn(exe, ["--remote-debugging-port=" + cdpPort, "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"], {
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (d) => (stderr += d.toString()));
  const sampler = startRssSampler(child.pid);
  try {
    await waitForPort("http://127.0.0.1:" + cdpPort + "/json/version", 15000);
    const verResp = await (await fetch("http://127.0.0.1:" + cdpPort + "/json/version")).json();
    const version = verResp.Browser || "chromium-headless-shell";
    const browser = await chromium.connectOverCDP("http://127.0.0.1:" + cdpPort);
    const { elapsedS, extracted } = await runCrawl(browser, "chromium");
    const peakRssKb = sampler.stop();
    await browser.close();
    child.kill("SIGTERM");
    return { version, elapsedS, peakRssKb, extracted };
  } catch (err) {
    sampler.stop();
    child.kill("SIGKILL");
    throw new Error("Chromium CDP failed: " + err.message + "\nstderr: " + stderr);
  }
}

async function benchBloodBrowser() {
  const cdpPort = 19222;
  const child = spawn("blood-browser", ["serve", "--cdp", "--port", String(cdpPort)], {
    env: { ...process.env, BLOOD_BROWSER_NO_UPDATE_NOTIFIER: "1" },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (d) => (stderr += d.toString()));
  const sampler = startRssSampler(child.pid);
  try {
    await waitForPort("http://127.0.0.1:" + cdpPort + "/json/version", 15000);
    const browser = await chromium.connectOverCDP("http://127.0.0.1:" + cdpPort);
    const { elapsedS, extracted } = await runCrawl(browser, "blood");
    const peakRssKb = sampler.stop();
    await browser.close();
    child.kill("SIGTERM");
    return { elapsedS, peakRssKb, extracted, mode: "Playwright CDP" };
  } catch (err) {
    sampler.stop();
    child.kill("SIGKILL");
    throw new Error("blood-browser CDP failed: " + err.message + "\nstderr: " + stderr);
  }
}

(async () => {
  console.log("Running Chromium benchmark (" + NUM_PAGES + " pages, " + NUM_SCREENSHOTS + " screenshots)...");
  const chr = await benchChromium();
  console.log("  Chromium: " + chr.elapsedS.toFixed(3) + "s (" + (NUM_PAGES / chr.elapsedS).toFixed(1) + " pages/s), peak tree RSS=" + (chr.peakRssKb / 1024).toFixed(1) + " MiB");

  console.log("Running blood-browser benchmark (" + NUM_PAGES + " pages, " + NUM_SCREENSHOTS + " screenshots)...");
  const bb = await benchBloodBrowser();
  console.log("  blood-browser: " + bb.elapsedS.toFixed(3) + "s (" + (NUM_PAGES / bb.elapsedS).toFixed(1) + " pages/s), peak tree RSS=" + (bb.peakRssKb / 1024).toFixed(1) + " MiB");

  let matches = 0;
  for (let i = 0; i < NUM_PAGES; i++) {
    if (JSON.stringify(chr.extracted[i]) === JSON.stringify(bb.extracted[i])) matches++;
  }
  console.log("Parity: " + matches + "/" + NUM_PAGES + " exact matches");

  const out = {
    pages: NUM_PAGES,
    screenshots: NUM_SCREENSHOTS,
    chromium_version: "Chromium " + chr.version + " (playwright chromium-headless-shell)",
    parity_matches: matches,
    chromium: { wall_s: chr.elapsedS, pages_per_sec: NUM_PAGES / chr.elapsedS, peak_tree_rss_kb: chr.peakRssKb },
    blood_browser: { wall_s: bb.elapsedS, pages_per_sec: NUM_PAGES / bb.elapsedS, peak_tree_rss_kb: bb.peakRssKb, mode: bb.mode },
  };
  fs.writeFileSync(OUT_JSON, JSON.stringify(out, null, 2));
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
