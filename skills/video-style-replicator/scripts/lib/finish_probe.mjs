#!/usr/bin/env node
// finish_probe.mjs - seeks a HyperFrames project frame by frame in headless Chrome and records what is on screen,
// for finish_audit.py. It loads the page exactly as the HyperFrames CLI does (same bundling, server and seek), then
// injects finish_probe.js before the page's own scripts.
//
//   node finish_probe.mjs PROJECT_DIR --out DIR [--fps 30] [--from 0] [--to END] [--gpu auto|hardware|software]
//        writes DIR/frames.jsonl (one record per frame), DIR/thumbs/NNNNNN.jpg (96 px wide, for cut detection),
//        DIR/meta.json (duration, fps, size, text drawn into WebGL textures)
//   node finish_probe.mjs PROJECT_DIR --out DIR --shots DIR/shots_wanted.json
//        full-size screenshots: DIR/shots/NNNNNN.jpg (as seen), DIR/bg/NNNNNN.jpg (all text hidden: the background
//        behind it), DIR/world/NNNNNN.jpg (2D overlays hidden: the 3D world only). <video> frames are injected the
//        way `hyperframes snapshot` does it (ffmpeg), so footage shows in these screenshots.
//
// It needs the HyperFrames CLI installed (npm i -g hyperframes, or a cached npx copy); --hf DIST points at its dist
// folder when it is somewhere else. This loads and seeks the page: it is a render, run it on the render host.
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync, createWriteStream } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { execSync, spawn } from "node:child_process";
import { homedir } from "node:os";

const HERE = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const opt = (n, d) => { const i = argv.indexOf(`--${n}`); return i >= 0 && argv[i + 1] !== undefined ? argv[i + 1] : d; };
const project = resolve(argv[0] || ".");
const out = resolve(opt("out", join(project, "finish_audit", "probe")));
const fps = Number(opt("fps", "30"));
const log = (m) => console.log(`[finish_probe] ${m}`);

function findDist() {
  const cands = [];
  if (opt("hf")) cands.push(opt("hf"));
  if (process.env.HYPERFRAMES_DIST) cands.push(process.env.HYPERFRAMES_DIST);
  try { cands.push(join(execSync("npm root -g", { encoding: "utf8" }).trim(), "hyperframes", "dist")); } catch {}
  for (const base of [join(homedir(), ".npm", "_npx"), join(process.env.LOCALAPPDATA || "", "npm-cache", "_npx")]) {
    try { for (const d of readdirSync(base)) cands.push(join(base, d, "node_modules", "hyperframes", "dist")); } catch {}
  }
  const ok = cands.filter((d) => existsSync(join(d, "hyperframe.runtime.iife.js")) || existsSync(join(d, "api.js")));
  if (!ok.length) throw new Error("HyperFrames CLI not found: npm i -g hyperframes (or pass --hf path/to/hyperframes/dist)");
  ok.sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs);
  return opt("hf") || process.env.HYPERFRAMES_DIST ? ok[0] : ok[0];
}
async function loadInternals(dist) {
  // the CLI's own helpers, found by their export names (file names carry build hashes)
  const want = ["bundleWithLocalizedFonts", "serveStaticProjectHtml", "openSettledCompositionPage", "seekCompositionTimeline", "injectVideoFramesBatch", "syncVideoFrameVisibility"];
  const got = {};
  for (const f of readdirSync(dist).filter((x) => x.endsWith(".js"))) {
    const src = readFileSync(join(dist, f), "utf8");
    const m = src.match(/export\s*\{([^}]*)\}\s*;?\s*$/);
    if (!m) continue;
    const names = m[1].split(",").map((s) => s.trim().split(/\s+as\s+/).pop().trim());
    const hit = want.filter((w) => !got[w] && names.includes(w));
    if (!hit.length) continue;
    const mod = await import(pathToFileURL(join(dist, f)).href);
    for (const w of hit) got[w] = mod[w];
  }
  const miss = want.slice(0, 4).filter((w) => !got[w]);
  if (miss.length) throw new Error(`this HyperFrames version does not export ${miss.join(", ")}`);
  return got;
}
function ffFrame(file, t) {
  return new Promise((res) => {
    const p = spawn("ffmpeg", ["-loglevel", "error", "-ss", String(Math.max(0, t)), "-i", file, "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], { stdio: ["ignore", "pipe", "ignore"] });
    const chunks = []; p.stdout.on("data", (d) => chunks.push(d)); p.on("close", () => res(chunks.length ? Buffer.concat(chunks) : null)); p.on("error", () => res(null));
  });
}

async function main() {
  if (!existsSync(join(project, "index.html"))) throw new Error(`no index.html in ${project}`);
  mkdirSync(out, { recursive: true });
  const dist = findDist();
  log(`HyperFrames: ${dist}`);
  const H = await loadInternals(dist);
  const probeSrc = readFileSync(join(HERE, "finish_probe.js"), "utf8");
  const html = await H.bundleWithLocalizedFonts(project);
  const server = await H.serveStaticProjectHtml(project, html, undefined, [], undefined);
  const gpu = opt("gpu", "auto");
  const { browser, page } = await H.openSettledCompositionPage(html, server.url, {
    renderReadyTimeoutMs: Number(opt("ready-timeout", "120000")), renderReadyWarningSuffix: "the audit may be inaccurate", browserGpuMode: gpu,
    beforeNavigate: async (pg) => { await pg.evaluateOnNewDocument(probeSrc); },
  });
  try {
    await page.evaluate(() => window.__fa && window.__fa.setMode({}));
    const info = await page.evaluate(() => {
      const w = window; let d = 0;
      if (typeof w.__player?.getDuration === "function") d = w.__player.getDuration();
      if (!(d > 0)) { const r = document.querySelector("[data-composition-id][data-duration]"); d = r ? parseFloat(r.getAttribute("data-duration")) : 0; }
      return { duration: d, w: window.innerWidth, h: window.innerHeight, probe: !!w.__fa, canvases: [...document.querySelectorAll("canvas")].map((c) => ({ id: c.id, w: c.width, h: c.height, ctx: c.__ctxType || "" })) };
    });
    if (!info.probe) throw new Error("the probe did not load in the page");
    const seek = async (t) => { await page.evaluate(() => window.__fa.reset()); await H.seekCompositionTimeline(page, t, { exactTime: true }); };
    const shotsFile = opt("shots");
    if (!shotsFile) {
      const t0 = Number(opt("from", "0")), t1 = Math.min(Number(opt("to", String(info.duration))), info.duration - 0.5 / fps);
      const f0 = Math.round(t0 * fps), f1 = Math.floor(t1 * fps);
      mkdirSync(join(out, "thumbs"), { recursive: true });
      const ws = createWriteStream(join(out, "frames.jsonl"));
      const tS = Date.now();
      log(`${f1 - f0 + 1} frames at ${fps} fps (${t0.toFixed(2)}-${t1.toFixed(2)} s), ${info.w}x${info.h}`);
      for (let f = f0; f <= f1; f++) {
        await seek(f / fps);
        if (opt("eval")) { console.log(f, JSON.stringify(await page.evaluate(opt("eval")))); continue; }   // debugging: print an expression per frame
        const rec = await page.evaluate(() => window.__fa.collect());
        ws.write(`{"f":${f},"t":${(f / fps).toFixed(4)},${rec.slice(1)}\n`);
        const jpg = await page.screenshot({ type: "jpeg", quality: 70, clip: { x: 0, y: 0, width: info.w, height: info.h, scale: 96 / info.w } });
        writeFileSync(join(out, "thumbs", `${String(f).padStart(6, "0")}.jpg`), jpg);
        if ((f - f0) % 150 === 0) log(`frame ${f}/${f1} (${((Date.now() - tS) / 1000).toFixed(0)} s)`);
      }
      await new Promise((r) => ws.end(r));
      const textures = JSON.parse(await page.evaluate(() => window.__fa.textures()));
      const fonts = JSON.parse(await page.evaluate(() => window.__fa.fonts()));
      writeFileSync(join(out, "meta.json"), JSON.stringify({ project, duration: info.duration, fps, w: info.w, h: info.h, from: t0, to: t1, canvases: info.canvases, textures, fonts, hyperframes: dist, seconds: (Date.now() - tS) / 1000 }, null, 1));
      log(`done in ${((Date.now() - tS) / 1000).toFixed(0)} s -> ${out}`);
    } else {
      const wanted = JSON.parse(readFileSync(shotsFile, "utf8"));
      for (const d of ["shots", "bg", "world"]) mkdirSync(join(out, d), { recursive: true });
      const hasCanvas = info.canvases.length > 0;
      const tS = Date.now();
      log(`${wanted.length} screenshots`);
      for (const w of wanted) {
        const t = w.f / fps, name = `${String(w.f).padStart(6, "0")}.jpg`;
        await page.evaluate(() => window.__fa.setMode({ noText: false, noOverlay: false }));
        await seek(t);
        if (H.injectVideoFramesBatch) {
          const vids = await page.evaluate(() => [...document.querySelectorAll("video")].map((v) => {
            const st = window.__hfResolveMediaStartSeconds ? window.__hfResolveMediaStartSeconds(v) : parseFloat(v.dataset.start || "0");
            return { id: v.id, src: v.currentSrc || v.src || v.getAttribute("src") || "", start: Number.isFinite(st) ? st : parseFloat(v.dataset.start || "0") || 0,
              ms: parseFloat(v.dataset.playbackStart || v.dataset.mediaStart || "0") || 0, dur: parseFloat(v.dataset.duration || "NaN"), rate: v.defaultPlaybackRate || 1 };
          }));
          const ups = [], act = [];
          for (const v of vids) {
            if (!v.id || !v.src) continue;
            const rel = (t - v.start) * v.rate + v.ms;
            if (t < v.start - 1e-3 || (Number.isFinite(v.dur) && t > v.start + v.dur + 1e-3)) continue;
            let file = null; try { const u = new URL(v.src); const p = resolve(project, decodeURIComponent(u.pathname).replace(/^\//, "")); if (existsSync(p)) file = p; } catch {}
            if (!file) continue;
            const png = await ffFrame(file, rel); if (!png) continue;
            ups.push({ videoId: v.id, dataUri: `data:image/png;base64,${png.toString("base64")}` }); act.push(v.id);
          }
          try { if (ups.length) await H.injectVideoFramesBatch(page, ups); if (H.syncVideoFrameVisibility) await H.syncVideoFrameVisibility(page, act); } catch (e) { log(`video injection failed at ${t.toFixed(2)} s: ${e.message}`); }
        }
        writeFileSync(join(out, "shots", name), await page.screenshot({ type: "jpeg", quality: 88 }));
        if (w.bg) {
          await page.evaluate(() => window.__fa.setMode({ noText: true }));
          if (hasCanvas) { await seek(Math.max(0, t - 0.5 / fps)); await seek(t); }   // a seek to the same time may not redraw a cached canvas
          writeFileSync(join(out, "bg", name), await page.screenshot({ type: "jpeg", quality: 88 }));
        }
        if (w.world && hasCanvas) {
          await page.evaluate(() => window.__fa.setMode({ noText: false, noOverlay: true }));
          await seek(Math.max(0, t - 0.5 / fps)); await seek(t);
          writeFileSync(join(out, "world", name), await page.screenshot({ type: "jpeg", quality: 88 }));
        }
      }
      log(`screenshots done in ${((Date.now() - tS) / 1000).toFixed(0)} s`);
    }
  } finally {
    await browser.close().catch(() => {});
    try { await server.close?.(); } catch {}
  }
}
main().then(() => process.exit(0)).catch((e) => { console.error(`[finish_probe] ${e.stack || e.message}`); process.exit(1); });
