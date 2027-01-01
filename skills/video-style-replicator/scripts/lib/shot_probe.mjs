#!/usr/bin/env node
// shot_probe.mjs - measures what a shotbook project really puts on screen, for finish_rules.py: every shot page
// (compositions/<ID>.html) is opened alone in headless Chrome, driven through its own timeline, and the real bounds
// of its texts, cards, outline boxes, footage windows and picture layers are read from the page. Footage files are
// not loaded (only their place matters), so a 10-minute film takes seconds, not a render.
//
//   node shot_probe.mjs PROJECT OUT.json [--jobs 4] [--step 2] [--only ID,ID]
//   node shot_probe.mjs LIST.json OUT.json [--jobs 4]      LIST = [{"key", "project", "id"}]: shots of several projects
//                                                         (every device's proof of a pack) with one browser
//
// Needs puppeteer-core + a Chrome: both come with the HyperFrames CLI (`npx hyperframes`), nothing else to install.
import { readFileSync, writeFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { join, resolve, extname, dirname } from "node:path";
import { createServer } from "node:http";
import { execSync } from "node:child_process";
import { homedir } from "node:os";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const argv = process.argv.slice(2);
const opt = (n, d) => { const i = argv.indexOf(`--${n}`); return i >= 0 ? argv[i + 1] : d; };
const target = resolve(argv[0]), outFile = resolve(argv[1]);
const jobs = Math.max(1, Number(opt("jobs", "4"))), step = Math.max(1, Number(opt("step", "2")));
const PAGE_JS = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "shot_probe_page.js"), "utf8");

function nodeModules() {
  const out = [];
  if (process.env.HYPERFRAMES_DIST) return [resolve(process.env.HYPERFRAMES_DIST, "..", "..")];
  if (process.env.HYPERFRAMES_DIST) out.push(resolve(process.env.HYPERFRAMES_DIST, "..", ".."));
  for (const base of [join(process.env.LOCALAPPDATA || "", "npm-cache", "_npx"), join(homedir(), ".npm", "_npx")]) {
    try { for (const d of readdirSync(base)) out.push(join(base, d, "node_modules")); } catch {}
  }
  try { const g = execSync("npm root -g", { encoding: "utf8" }).trim(); out.push(g, join(g, "hyperframes", "node_modules")); } catch {}
  return out.filter((d) => existsSync(join(d, "puppeteer-core")))
    .sort((a, b) => statSync(join(b, "puppeteer-core")).mtimeMs - statSync(join(a, "puppeteer-core")).mtimeMs);
}
function chrome() {
  const named = process.env.HYPERFRAMES_BROWSER_PATH;
  if (named && !existsSync(named)) throw new Error(`no browser to measure with: ${named} doesn't exist. Run the setup again; no other browser is used`);
  if (named) return named;
  for (const v of ["HYPERFRAMES_CHROME", "PUPPETEER_EXECUTABLE_PATH", "CHROME_PATH"]) if (process.env[v] && existsSync(process.env[v])) return process.env[v];
  const names = ["chrome-headless-shell.exe", "chrome-headless-shell", "chrome.exe", "chrome"];
  const walk = (d, k) => {
    let hit = null;
    try {
      for (const e of readdirSync(d, { withFileTypes: true }).sort((a, b) => b.name.localeCompare(a.name, undefined, { numeric: true }))) {
        if (e.isFile() && names.includes(e.name)) return join(d, e.name);
        if (e.isDirectory() && k > 0 && (hit = walk(join(d, e.name), k - 1))) return hit;
      }
    } catch {}
    return hit;
  };
  for (const d of [join(homedir(), ".cache", "hyperframes", "chrome"), join(homedir(), ".cache", "puppeteer")]) { const h = walk(d, 4); if (h) return h; }
  for (const p of ["C:/Program Files/Google/Chrome/Application/chrome.exe", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]) if (existsSync(p)) return p;
  throw new Error("no Chrome found: run `npx hyperframes snapshot` once (it downloads one) or set CHROME_PATH");
}
const mods = nodeModules();
if (!mods.length) throw new Error("puppeteer-core not found: run `npx hyperframes --version` once (it ships with the HyperFrames CLI)");
const puppeteer = createRequire(join(mods[0], "x.js"))("puppeteer-core");

const MIME = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
  ".webp": "image/webp", ".svg": "image/svg+xml", ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2", ".json": "application/json" };
let queue;
if (target.endsWith(".json")) queue = JSON.parse(readFileSync(target, "utf8"));
else {
  const have = readdirSync(join(target, "compositions")).filter((x) => x.endsWith(".html")).map((x) => x.slice(0, -5));
  let want = opt("ids-file") ? readFileSync(opt("ids-file"), "utf8").split(",") : opt("only") ? opt("only").split(",") : null;
  if (!want) try { want = JSON.parse(readFileSync(join(target, "shots.json"), "utf8")).shots.map((s) => s.id); } catch { want = have; }
  queue = want.filter((s) => have.includes(s)).map((id) => ({ key: id, project: target, id }));
}
const roots = [...new Set(queue.map((q) => q.project))];
const total = queue.length;

const page_of = (n, id) => {
  const src = readFileSync(join(roots[n], "compositions", `${id}.html`), "utf8");
  if (!/<template/.test(src)) return src.replace(/<head[^>]*>/, (m) => `${m}<base href="/${n}/">`).replace("</body>", "<style>*{pointer-events:auto!important}</style></body>");
  const inner = src.replace(/^[\s\S]*?<template[^>]*>/, "").replace(/<\/template>[\s\S]*$/, "");
  return `<!doctype html><html><head><meta charset="utf-8"><base href="/${n}/"><link rel="stylesheet" href="theme.css">
<script src="assets/gsap.min.js"></script><style>html,body{margin:0;padding:0;background:#000;width:1920px;height:1080px;overflow:hidden}
#stage{position:relative;width:1920px;height:1080px;overflow:hidden} *{pointer-events:auto!important}</style></head>
<body><div id="stage"><div class="clip" style="position:absolute;inset:0">${inner}</div></div></body></html>`;
};
// every worker page has its own host name (*.localhost is always this machine), so Chrome gives it its own process
const answer = (q, r) => {
  const u = decodeURIComponent(q.url.split("?")[0]);
  const [, n, ...rest] = u.split("/"), project = roots[+n];
  if (project && rest[0] === "__shot__") { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); return r.end(page_of(+n, rest.slice(1).join("/"))); }
  if (!project) { r.writeHead(404); return r.end(); }
  const f = join(project, rest.join("/")), ext = extname(f).toLowerCase();
  if ([".mp4", ".webm", ".mov", ".mp3", ".wav"].includes(ext) || !existsSync(f) || !statSync(f).isFile()) { r.writeHead(404); return r.end(); }
  const buf = readFileSync(f);
  r.writeHead(200, { "content-type": MIME[ext] || "application/octet-stream", "content-length": buf.length, "cache-control": "max-age=3600" });
  r.end(buf);
};
const server = createServer(answer), six = createServer(answer);
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
// *.localhost is tried on ::1 first: without an answer there, every connection waits for a refusal
await new Promise((ok) => { six.on("error", ok); six.listen(server.address().port, "::1", ok); });
const port = server.address().port, out = {}, t0 = Date.now();
let last = Date.now(), browser = null;
const mark = [];
const save = () => writeFileSync(outFile, JSON.stringify({ seconds: (Date.now() - t0) / 1000, step, shots: out }));
// a browser that died or hangs: keep what is measured, the caller asks again for the rest
const stop = (why) => { save(); console.error(`shot probe stopped: ${why}, ${Object.keys(out).length} of ${total} shots measured`); try { browser && browser.process().kill(); } catch {} process.exit(3); };
setInterval(() => { if (Date.now() - last > 150000) stop("nothing measured for 150 s"); }, 5000).unref();
browser = await puppeteer.launch({ timeout: 140000, executablePath: chrome(), headless: true, args: ["--no-sandbox", "--disable-gpu", "--no-proxy-server", "--disable-background-networking", "--disable-extensions", "--no-first-run", "--mute-audio", "--hide-scrollbars", "--force-device-scale-factor=1"],
  defaultViewport: { width: 1920, height: 1080 }, protocolTimeout: 120000 });
const tLaunch = Date.now() - t0; let done = false;
last = Date.now();
browser.on("disconnected", () => { if (!done) stop("the browser closed"); });
await Promise.all(Array.from({ length: Math.min(jobs, total || 1) }, async (_, k) => {
  let page = await browser.newPage();
  mark.push(`page ${k} open ${Date.now() - t0}`);
  for (let q = queue.shift(); q; q = queue.shift()) {
    const { key, id } = q;
    let errs = [];
    const s0 = Date.now();
    for (let go = 0; go < 3; go++) {                    // now and then a page never finishes loading: a new one does
      errs = [];
      const onErr = (e) => errs.push(String(e.message || e).slice(0, 200));
      page.on("pageerror", onErr);
      try {
        await page.goto(`http://p${k}.localhost:${port}/${roots.indexOf(q.project)}/__shot__/${encodeURIComponent(id)}`, { waitUntil: "load", timeout: 45000 + go * 30000 });
        await page.evaluate(PAGE_JS);
        out[key] = await page.evaluate((i, s) => window.__probeShot(i, s), id, step);
      } catch (e) { out[key] = { id, error: String(e.message || e).slice(0, 300) }; }
      page.off("pageerror", onErr);
      if (!out[key].error) break;
      if (argv.includes("--timing")) console.error(`  again: ${key} ${out[key].error}`);
      const old = page;
      page = await browser.newPage();
      old.close().catch(() => {});
    }
    last = Date.now();
    if (argv.includes("--timing")) console.error(`${((last - t0) / 1000).toFixed(1)} s page ${k} ${key} ${((last - s0) / 1000).toFixed(1)} s ${out[key].error || ""}`);
    out[key].load_ms = Date.now() - s0 - (out[key].ms || 0);
    if (errs.length) out[key].pageErrors = errs.slice(0, 3);
  }
}));
done = true;
save();
mark.push(`measured ${Date.now() - t0}`);
await Promise.race([browser.close().catch(() => {}), new Promise((ok) => setTimeout(ok, 1500))]);
mark.push(`closed ${Date.now() - t0}`);
server.close(); six.close();
if (argv.includes("--timing")) console.log("launch", tLaunch, mark.join(", "), "\n" + Object.values(out).map((x) => `${x.id} load ${x.load_ms} measure ${x.ms} dur ${x.dur}`).join("\n"));
console.log(`shot probe: ${Object.keys(out).length} shots in ${((Date.now() - t0) / 1000).toFixed(1)} s, ${Object.values(out).filter((x) => x.error).length} error(s) -> ${outFile}`);
process.exit(0);
