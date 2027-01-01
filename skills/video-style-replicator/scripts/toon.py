#!/usr/bin/env python3
"""toon.py - films that are DRAWN: characters, sets and props in code, on one canvas. A tool without a style: line, colours and bodies are measured on the reference
(references/code-made-channels.md, then references/drawn-animation.md, 6).

  toon.py new    DIR [--look plain|FILE] [--empty]    a film folder: look.json (grey, nobody's style), cast/, sets/, shots/, film.js with three examples: a line, a walk, a light. Delete them; --empty leaves them out
  toon.py still  DIR 3,8,14 [--out NAME]         pictures at these seconds, full size, and a sheet in review/
  toon.py strip  DIR 12-14 [--fps 10]            motion: every picture of that stretch side by side (look at every action like this)
  toon.py render DIR [--dur S] [--parts 4] [--at-once 2] [--from S --to S] [--only 2,5]   -> render/film.mp4 (no sound), parts are kept
  toon.py check  DIR [--every .5]                errors, slow pictures, empty or white pictures, stretches where nothing moves
  toon.py page   DIR                             only writes index.html (open it with ?play to watch)

Everything on screen is a function of time. One browser, hidden, at the level of lib/priority.py.
"""
import argparse, base64, functools, http.server, io, json, math, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
HERE = Path(__file__).resolve().parent
ENGINE = next(p for p in (HERE, HERE.parent / "assets/toon") if (p / "ink.js").exists())
LIB = next((p for p in (HERE / "lib", HERE.parent / "skill/scripts/lib") if (p / "priority.py").exists()), None)
if LIB: sys.path.insert(0, str(LIB))
import priority  # noqa: E402
HIDDEN = 0x08000000 if os.name == "nt" else 0
FONTS = {"Toon Sign": "sign", "Toon Hand": "hand", "Toon Old": "old"}


def look_of(d):
    f = d / "look.json"
    if not f.exists(): sys.exit(f"{f} is missing: toon.py new {d}")
    return json.loads(f.read_text(encoding="utf-8"))


def page(d):
    """index.html: engine, then cast/, sets/, shots/ in the order of their names, then film.js. DIR/engine/ wins over the common engine"""
    look = look_of(d); eng = d / "engine"; js = [f for f in ("ink.js", "stage.js", "actor.js", "act.js", "beasts.js", "film.js") if (eng / f).exists() or (ENGINE / f).exists()]
    src = [("engine/" if (eng / f).exists() else "_engine/") + f for f in js] + [f"{k}/{f.name}" for k in ("cast", "sets", "shots") for f in sorted((d / k).glob("*.js"))] + (["film.js"] if (d / "film.js").exists() else [])
    ff = look.get("fontFiles", {}); fonts = "".join(f"@font-face{{font-family:'{n}';src:url({('fonts/' if (d / 'fonts' / f).exists() else '_engine/fonts/') + f})}}" for n, f in ff.items())
    s = (ENGINE / "page.html.in").read_text(encoding="utf-8").replace("__FONTS__", fonts).replace("__LOOK__", json.dumps(look)).replace("__SCRIPTS__", "\n".join(f'<script src="{x}?{int(time.time())}"></script>' for x in src))
    (d / "index.html").write_text(s, encoding="utf-8"); return src


class Server:
    """the film folder and the engine on 127.0.0.1; pictures of the film come back through it, one ffmpeg per part"""
    def __init__(self, d):
        me = self; self.sinks = {}
        class H(http.server.SimpleHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *x): pass
            def end_headers(self): self.send_header("Cache-Control", "no-store"); super().end_headers()
            def translate_path(self, p):
                q = urlparse(p).path
                return str(ENGINE / q[9:]) if q.startswith("/_engine/") else super().translate_path(p)
            def do_POST(self):
                q = parse_qs(urlparse(self.path).query); b = self.rfile.read(int(self.headers["Content-Length"])); me.sinks[q["part"][0]](int(q["f"][0]), b)
                self.send_response(204); self.send_header("Content-Length", "0"); self.end_headers()
        http.server.ThreadingHTTPServer.request_queue_size = 256; http.server.ThreadingHTTPServer.handle_error = lambda *x: None      # the browser hangs up on what it no longer needs
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(d))); self.url = f"http://127.0.0.1:{self.s.server_port}/"
        threading.Thread(target=self.s.serve_forever, daemon=True).start()


def chrome():
    named = os.environ.get("HYPERFRAMES_BROWSER_PATH")
    if named and not Path(named).exists():
        sys.exit(f"no browser to draw with: {named} doesn't exist. Run the setup again; no other browser is used")
    if named: return named
    for v in ("VSR_CHROME", "HYPERFRAMES_CHROME", "CHROME_PATH"):
        if os.environ.get(v) and Path(os.environ[v]).exists(): return os.environ[v]
    num = lambda p: [int(x) for x in re.findall(r"\d+", str(p))]; H = Path.home()
    for root, pat in ((H / ".cache/hyperframes/chrome", "chrome-headless-shell/*/*/chrome-headless-shell*"), (H / "AppData/Local/ms-playwright", "chromium_headless_shell-*/*/*headless*shell*"), (H / ".cache/ms-playwright", "chromium_headless_shell-*/*/*headless*shell*"), (H / "Library/Caches/ms-playwright", "chromium_headless_shell-*/*/*headless*shell*")):
        got = [p for p in root.glob(pat) if p.is_file() and p.suffix in ("", ".exe")]
        if got: return str(max(got, key=num))
    return None                                                              # Playwright's own


class Browser:
    """one hidden browser; its processes keep the level of the power switch and are never put to sleep"""
    def __enter__(self):
        priority.apply(); why = priority.short() if hasattr(priority, "short") else ""
        if why and (priority.memory()[1] or 99) < 6: sys.exit(why)
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start(); me = type("P", (), {"pid": os.getpid(), "poll": lambda s: None})(); priority.guard_tree(me)
        gpu = {"nt": ["--use-angle=d3d11"]}.get(os.name, []); self.b = self.pw.chromium.launch(executable_path=chrome(), headless=True, args=["--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--force-color-profile=srgb", "--hide-scrollbars", "--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-frame-rate-limit", "--disable-gpu-vsync", *gpu]); return self
    def __exit__(self, *_):
        try: self.b.close()
        finally: self.pw.stop()
    def tab(self, url):
        g = self.b.new_page(viewport=dict(width=1920, height=1080)); bad = []
        g.on("pageerror", lambda e: bad.append(str(e.stack or e)[:600])); g.on("console", lambda m: print("  ", m.text[:300]) if m.type in ("error", "log") and "favicon" not in str(m.location) else None)
        g.goto(url); e = g.evaluate("window.ready"); e = [*bad, *(e or [])]
        if e: print("ERROR", *dict.fromkeys(e), sep="\n  "); sys.exit(1)
        return g


def sheet(ims, labels, out, cols=None, w=None):
    from PIL import Image, ImageDraw
    n = len(ims); c = cols or (1 if n == 1 else 2 if n <= 4 else 3 if n <= 9 else 4); w = w or 1920 // c; h = round(w * ims[0].height / ims[0].width); S = Image.new("RGB", (w * c, h * math.ceil(n / c)))
    for i, im in enumerate(ims): S.paste(im.resize((w, h), Image.LANCZOS), (i % c * w, i // c * h)); ImageDraw.Draw(S).text((i % c * w + 6, i // c * h + 4), labels[i], fill=(255, 40, 40))
    S.save(out, quality=92); print(out)


def shoot(g, t, w=0):
    from PIL import Image
    ms, b = g.evaluate(f"pic({t},{w or 'null'})"); return ms, Image.open(io.BytesIO(base64.b64decode(b))).convert("RGB")


def still(a):
    d = Path(a.dir).resolve(); page(d); R = d / "review"; R.mkdir(exist_ok=True); ts = [float(x) for x in a.times.split(",")]; ims = []
    with Browser() as B:
        g = B.tab(Server(d).url + "index.html"); shoot(g, ts[0])
        for t in ts: ms, im = shoot(g, t); im.save(R / f"{a.out}_{t:g}.png"); ims.append(im); print(f"  {t:g} s: {ms:.0f} ms")
    sheet(ims, [f"{t:g} s" for t in ts], R / f"{a.out}.jpg")


def strip(a):
    d = Path(a.dir).resolve(); page(d); R = d / "review"; R.mkdir(exist_ok=True); t0, t1 = map(float, a.span.split("-")); n = max(2, round((t1 - t0) * a.fps)); ts = [t0 + i / a.fps for i in range(n)]
    with Browser() as B:
        g = B.tab(Server(d).url + "index.html"); got = [shoot(g, t, 640) for t in ts]
    print(f"  {n} pictures, {sum(x[0] for x in got[1:]) / (n - 1):.0f} ms each"); sheet([x[1] for x in got], [f"{t:.2f}" for t in ts], R / f"{a.out}_{t0:g}.jpg", cols=4, w=480)


def render(a):
    import host
    host.no_export(a.dir, (a.t0 or 0, a.t1 or a.dur) if a.t1 or a.dur else None, drawn=True)
    d = Path(a.dir).resolve(); page(d); R = d / "render"; R.mkdir(exist_ok=True); fps = look_of(d).get("fps", 24); began = time.time()
    with Browser() as B:
        S = Server(d); url = S.url + "index.html"; g = B.tab(url); dur = a.dur or g.evaluate("TOON.duration"); F0, F1 = round((a.t0 or 0) * fps), round((a.t1 or dur) * fps); N = F1 - F0
        cut = [F0 + round(N * k / a.parts) for k in range(a.parts + 1)]; only = {int(x) for x in a.only.split(",") if x}; todo = [k for k in range(a.parts) if not only or k + 1 in only]; tabs = [g] + [B.tab(url) for _ in range(min(a.at_once, len(todo)) - 1)]; run = {}; ok = {}
        crf = str(a.crf)
        def start(k, tab):
            f0, f1 = cut[k], cut[k + 1]; out = R / f"part{k + 1}.mp4"; log = open(R / f"part{k + 1}.log", "wb")
            p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-", "-threads", "2", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-g", str(fps), "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE, stdout=log, stderr=log, creationflags=HIDDEN)
            wait, nxt, lock = {}, [f0], threading.Lock()
            def sink(f, b):
                with lock:
                    wait[f] = b
                    while nxt[0] in wait: p.stdin.write(wait.pop(nxt[0])); nxt[0] += 1
            S.sinks[str(k + 1)] = sink
            tab.evaluate(f"window.done=null;film({f0},{f1},{fps},'/frame?part={k + 1}',.95).then(m=>window.done=[m],e=>window.done=['error '+e]);0"); run[tab] = (k, p, nxt, f1, time.time())
        for tab in tabs: start(todo.pop(0), tab)
        while run:
            for tab, (k, p, nxt, f1, t) in list(run.items()):
                m = tab.evaluate("window.done")
                if m is None: continue
                p.stdin.close(); p.wait(60); good = nxt[0] == f1 and p.returncode == 0; ok[k] = good; ms = m[0] if isinstance(m[0], str) else f"{m[0]:.0f} ms a picture"
                print(f"part {k + 1}: {nxt[0] - cut[k]}/{f1 - cut[k]} pictures, {time.time() - t:.0f} s, {ms}", flush=True); del run[tab]
                if todo: start(todo.pop(0), tab)
            time.sleep(.2)
    if not all(ok.values()): sys.exit("a part failed: read render/partN.log")
    if all((R / f"part{k + 1}.mp4").exists() for k in range(a.parts)):
        (R / "l.txt").write_text("".join(f"file part{k + 1}.mp4\n" for k in range(a.parts))); r = priority.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(R / "l.txt"), "-c", "copy", str(R / "film.mp4")], creationflags=HIDDEN)
        print(r.stderr.decode()[-300:] if r.returncode else R / "film.mp4", f"{N} pictures in {time.time() - began:.0f} s")


def check(a):
    import numpy as np
    d = Path(a.dir).resolve(); src = page(d); bad = []; print("scripts:", ", ".join(src))
    for f in [*d.glob("cast/*.js"), *d.glob("sets/*.js"), *d.glob("shots/*.js"), d / "film.js"]:
        s = f.read_text(encoding="utf-8") if f.exists() else ""
        for w in ("Math.random", "Date.now", "performance.now", "setTimeout", "setInterval", "requestAnimationFrame"):
            if w in s: bad.append(f"{f.name}: {w}: the picture must depend on t only")
    with Browser() as B:
        g = B.tab(Server(d).url + "index.html"); dur = a.dur or g.evaluate("TOON.duration"); n = max(2, int(dur / a.every)); last = None; ms = []; quiet = 0
        for i in range(n):
            t = i * a.every; m, im = shoot(g, t, 480); x = np.asarray(im, np.float32); ms.append((m, t)); mean, sd = x.mean(), x.std()
            if sd < 6: bad.append(f"{t:.1f} s: an empty picture (nothing but one tone)")
            if mean > 238: bad.append(f"{t:.1f} s: nearly white ({mean:.0f})")
            if last is not None: quiet = quiet + a.every if np.abs(x - last).mean() < .45 else 0
            if quiet >= 1.5 - 1e-6 and abs(quiet - 1.5) < a.every: bad.append(f"{t - quiet:.1f} to {t:.1f} s: nothing moves")
            last = x
        g.evaluate("draw(0)"); p0 = g.evaluate("pic(1.23,320).then(x=>x[1])"); g.evaluate(f"draw({dur * .6})"); p1 = g.evaluate("pic(1.23,320).then(x=>x[1])")
        if p0 != p1:
            from PIL import Image
            u, v = (np.asarray(Image.open(io.BytesIO(base64.b64decode(p))).convert("RGB"), np.float32) for p in (p0, p1))
            if np.abs(u - v).mean() > .4: bad.append("the picture at 1.23 s is not the same when it is drawn again after another one: something keeps a memory")
        bad += [f"page: {e}" for e in g.evaluate("ERR")] + g.evaluate("TOON.notes ? [...new Set(TOON.notes)] : []")
    v = sorted(m for m, _ in ms); print(f"{n} pictures: {v[len(v) // 2]:.0f} ms in the middle, slowest {', '.join(f'{t:g} s: {m:.0f} ms' for m, t in sorted(ms, reverse=True)[:4])}")
    if v[len(v) // 2] > 60: bad.append("more than 60 ms a picture: cache what stands still (S.card is cached unless still:false)")
    print("\n".join("  - " + b for b in bad) if bad else "clean"); sys.exit(1 if bad else 0)


def new(a):
    d = Path(a.dir).resolve(); [(d / x).mkdir(parents=True, exist_ok=True) for x in ("cast", "sets", "shots", "fonts")]
    f = next((p for p in (ENGINE / f"looks/{a.look}.json", ENGINE / f"look_{a.look}.json", Path(a.look)) if p.exists()), None)
    if not f: sys.exit(f"no look called {a.look}")
    if not (d / "look.json").exists(): shutil.copy2(f, d / "look.json")
    ex = ENGINE / "examples"
    if a.empty and not (d / "film.js").exists(): (d / "film.js").write_text("TOON.film({ look: TOON.look, shots: [{ id: 's01', t0: 0, t1: 4, draw(S, t, u) { S.camera({}); S.sky({}); S.floor({}); } }] });\n", encoding="utf-8")
    if ex.exists() and not (d / "film.js").exists():
        for k in ("cast", "sets", "shots"):
            for x in (ex / k).glob("*.js"): shutil.copy2(x, d / k / x.name)
        shutil.copy2(ex / "film.js", d / "film.js")
    page(d); print("ready:", d, "\nnext: toon.py still", d, "1,3")


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
x = s.add_parser("new"); x.add_argument("dir"); x.add_argument("--look", default="plain"); x.add_argument("--empty", action="store_true")
x = s.add_parser("still"); x.add_argument("dir"); x.add_argument("times"); x.add_argument("--out", default="still", type=lambda v: re.sub(r"[^\w.-]+", "_", v).strip("_") or "still", help="a name, not a folder: DIR/review/NAME.jpg")
x = s.add_parser("strip"); x.add_argument("dir"); x.add_argument("span"); x.add_argument("--fps", type=float, default=10); x.add_argument("--out", default="strip")
x = s.add_parser("render"); x.add_argument("dir"); x.add_argument("--dur", type=float); x.add_argument("--parts", type=int, default=4); x.add_argument("--at-once", type=int, default=2); x.add_argument("--only", default=""); x.add_argument("--from", dest="t0", type=float); x.add_argument("--to", dest="t1", type=float); x.add_argument("--crf", type=int, default=16)
x = s.add_parser("check"); x.add_argument("dir"); x.add_argument("--every", type=float, default=.5); x.add_argument("--dur", type=float)
x = s.add_parser("page"); x.add_argument("dir")
if __name__ == "__main__":
    a = p.parse_args()
    if a.cmd == "page": page(Path(a.dir).resolve())
    else: globals()[a.cmd](a)
