// Render check frames without rendering the video (bundles once, one browser, half size by default).
//   node tools/stills.mjs <studioDir> <outDir> auto|f1,f2,...  [scale=0.5]
// auto = from src/timeline.json: each shot 40 % in + 5 frames after each transition, each overlay's middle, the first
// 30 s every second (the hook), and a spread of caption frames. Writes <outDir>/index.json (frame -> what is on it).
import path from "node:path";
import fs from "node:fs";
import { createRequire } from "node:module";
const [studioArg, outArg, framesArg, scaleArg] = process.argv.slice(2);
const studio = path.resolve(studioArg), outDir = path.resolve(outArg);   // relative paths work too
const require = createRequire(path.join(studio, "package.json"));
const { bundle } = require("@remotion/bundler");
const { selectComposition, renderStill, openBrowser } = require("@remotion/renderer");
fs.mkdirSync(outDir, { recursive: true });
const tl = JSON.parse(fs.readFileSync(path.join(studio, "src/timeline.json"), "utf8"));
const fps = tl.fps;
const what = new Map();
const add = (f, label) => {
  f = Math.max(0, Math.min(tl.durationInFrames - 1, Math.round(f)));
  what.set(f, [...(what.get(f) || []), label]);
};
if (framesArg === "auto") {
  for (const s of tl.shots) {
    add(s.from_ + s.dur * 0.4, `shot ${s.id} ${s.layout}${s.media?.[0] ? " " + s.media[0].src : ""}`);
    if (s.enter) add(s.from_ + Math.min(5, s.dur - 1), `enter ${s.enter.type} ${s.id}`);
  }
  for (const o of tl.overlays) add(o.from_ + Math.min(o.dur * 0.5, 45), `${o.type} ${o.id}: ${(o.text || o.label || o.src || "").toString().slice(0, 40)}`);
  for (let t = 1; t <= Math.min(30, tl.durationInFrames / fps); t += 1) add(t * fps, `hook ${t}s`);
  const caps = tl.captions || [];
  const step = Math.max(1, Math.floor(caps.length / 12));
  for (let i = 0; i < caps.length; i += step) add(caps[i].from_ + Math.min(caps[i].dur - 1, 8), `caption ${i}`);
} else {
  for (const f of framesArg.split(",").map(Number)) add(f, "requested");
}
let frames = [...what.keys()].sort((a, b) => a - b);
const MAX = Number(process.env.MAX_STILLS || 140);
if (frames.length > MAX) {
  const keep = new Set();
  for (let i = 0; i < MAX; i++) keep.add(frames[Math.floor((i * frames.length) / MAX)]);
  frames = [...keep].sort((a, b) => a - b);
}
const serveUrl = await bundle({ entryPoint: path.join(studio, "src/index.ts"), publicDir: path.join(studio, "public") });
const browser = await openBrowser("chrome");
const composition = await selectComposition({ serveUrl, id: "StyleVideo", puppeteerInstance: browser });
const index = [];
for (const f of frames) {
  const out = path.join(outDir, `f${String(f).padStart(6, "0")}.jpg`);
  await renderStill({ serveUrl, composition, frame: f, output: out, imageFormat: "jpeg", jpegQuality: 82, scale: Number(scaleArg || 0.5), puppeteerInstance: browser });
  index.push({ frame: f, t: +(f / fps).toFixed(2), file: path.basename(out), what: what.get(f) });
  process.stdout.write(".");
}
await browser.close({ silent: true });
fs.writeFileSync(path.join(outDir, "index.json"), JSON.stringify(index, null, 1));
console.log(`\n${frames.length} stills -> ${outDir}`);
