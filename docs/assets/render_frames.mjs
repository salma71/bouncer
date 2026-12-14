// Screenshots one frame per time step of an animated SVG. Used by render_gifs.py.
// usage: NODE_PATH=<dir with puppeteer-core> node render_frames.mjs <svg> <outdir> <loop_s> <fps> <chrome>
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const require = createRequire(process.env.NODE_PATH + "/");
const puppeteer = require("puppeteer-core");
const [svgPath, outDir, loop, fps, chrome] = process.argv.slice(2);
const svg = readFileSync(svgPath, "utf8");
const [w, h] = svg.match(/viewBox="0 0 (\d+) (\d+)"/).slice(1).map(Number);
const browser = await puppeteer.launch({ executablePath: chrome, headless: true });
const page = await browser.newPage();
await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
await page.setContent(`<!doctype html><body style="margin:0;background:#0d1117">${svg}`);
const n = Math.floor(Number(loop) * Number(fps));
for (let i = 0; i < n; i++) {
  const t = i / Number(fps);
  await page.evaluate((t) => {
    const s = document.querySelector("svg");
    s.pauseAnimations(); s.setCurrentTime(t);
    document.getAnimations().forEach((a) => { a.pause(); a.currentTime = t * 1000; });
  }, t);
  await page.screenshot({ path: `${outDir}/f${String(i).padStart(4, "0")}.png`, clip: { x: 0, y: 0, width: w, height: h } });
}
await browser.close();
