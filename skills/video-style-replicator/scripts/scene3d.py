#!/usr/bin/env python3
"""scene3d.py - 3D documentary scenes in three.js (read references/3d-documentary.md first).

  scene3d.py new     DIR                          make a film folder: src/ (engine + a starter scene), project/ (the page), three + esbuild
  scene3d.py new     DIR --explainer [pump|padlock]    the same for "how it works" films: desk or hall, cuts, exploded views, gears, name tags (references/3d.md)
  scene3d.py prints  DIR a.jpg b.jpg [--width 900] [--crop 0,0,1,.9]   photos as prints with a torn white border -> project/assets/p/
  scene3d.py build   DIR [--entry main]           bundle src/ENTRY.js -> project/assets/ENTRY.js
  scene3d.py still   DIR 3,8,14 [--samples 40] [--out NAME]            stills + a sheet in review/ (about 1 s each)
  scene3d.py render  DIR --dur 105.6 [--parts 9] [--at-once 3] [--samples 40] [--only 2,5]   parts side by side -> render/film.mp4 (no sound)

src/main.js exports init(canvas, layer) -> a function draw(t). Everything on screen is a function of t.
Quick look at the motion of a whole film: render --samples 6 --parts 6.
"""
import argparse, functools, http.server, json, os, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; KIT = HERE.parent / "assets" / "threejs"; sys.path[:0] = [str(HERE), str(HERE / "lib")]
FPS = 30


def sh(cmd, **k):
    return subprocess.run([shutil.which(cmd[0]) or cmd[0], *cmd[1:]], **k)


def page(d, t0, dur, samples):
    s = (d / "project/film.html.in").read_text(encoding="utf-8")
    return s.replace("__DUR__", f"{dur:.6f}").replace("__T0__", f"{t0:.6f};window.SAMPLES={samples}")


def new(a):
    d = Path(a.dir).resolve(); (d / "src").mkdir(parents=True, exist_ok=True); A = d / "project/assets"
    for x in ("p", "m", "fonts"): (A / x).mkdir(parents=True, exist_ok=True)
    for f in ("engine.js", "kit.js", "actor.js", "overlay.js"): shutil.copy2(KIT / f, d / "src" / f)
    copies = [("starter.js", "main.js")]
    if a.explainer: shutil.copytree(KIT / "explainer", d / "src/explainer", dirs_exist_ok=True); copies = {"gearbox": [("explainer.js", "main.js")], "pump": [("pump.js", "main.js")], "padlock": [("padlock-film.js", "main.js"), ("padlock.js", "padlock.js")]}[a.explainer]
    for f, to in copies:
        if not (d / "src" / to).exists(): (d / "src" / to).write_text((KIT / "examples" / f).read_text(encoding="utf-8").replace("'../", "'./"), encoding="utf-8")
    shutil.copy2(KIT / "film.html.in", d / "project/film.html.in")
    for f in KIT.glob("AnimationLibrary_Godot_Standard.*"): shutil.copy2(f, A / f.name)
    (d / "package.json").write_text('{"private": true, "type": "module"}')
    if sh(["npm", "i", "--silent", "three@0.170.0", "esbuild@0.24.0", "gsap@3.12.5", *(["three-bvh-csg@0.0.16", "three-mesh-bvh@0.7.8"] if a.explainer else [])], cwd=d).returncode: sys.exit("npm could not install three, esbuild and gsap")
    shutil.copy2(d / "node_modules/gsap/dist/gsap.min.js", A / "gsap.min.js")
    import urllib.request
    try: (A / "fonts/Manrope.ttf").write_bytes(urllib.request.urlopen("https://github.com/google/fonts/raw/main/ofl/manrope/Manrope%5Bwght%5D.ttf", timeout=60).read())
    except Exception as e: print("font not fetched, put your own in project/assets/fonts and name it in film.html.in:", e)
    grounds(A / "p"); build(argparse.Namespace(dir=d, entry="main")); print("ready:", d, "\nnext: scene3d.py still", d, "1,3,5")


def grounds(o):
    import numpy as np
    from PIL import Image, ImageFilter
    r = np.random.default_rng(7); g = np.asarray(Image.fromarray(r.normal(128, 34, (512, 512)).clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)), np.float32)
    Image.fromarray(((g - 128) * 1.5 + 128).clip(0, 255).astype(np.uint8)).save(o / "grain.png")
    big = sum(np.asarray(Image.fromarray(r.uniform(0, 255, (1080 // s, 1920 // s)).astype(np.uint8)).resize((1920, 1080), Image.BICUBIC), np.float32) * k for s, k in ((240, .4), (60, .25), (9, .2), (3, .15)))
    y, x = np.mgrid[0:1080, 0:1920]; b = (15 + (big - 128) * .055) * (1 - .55 * (((x - 960) / 1100) ** 2 + ((y - 540) / 700) ** 2).clip(0, 1))
    Image.fromarray(np.dstack([b * .98, b * 1.02, b * 1.28]).clip(0, 255).astype(np.uint8)).save(o / "ground.png")


def prints(a):
    import numpy as np
    from PIL import Image, ImageFilter
    o = Path(a.dir) / "project/assets/p"; mf = o / "prints.json"; meta = json.loads(mf.read_text()) if mf.exists() else {}; r = np.random.default_rng(7); B, PAD = 16, 40
    noise = lambda n, s, k: np.interp(np.linspace(0, max(3, int(n / s) + 2) - 1, n), np.arange(max(3, int(n / s) + 2)), r.uniform(-1, 1, max(3, int(n / s) + 2))) * k
    edge = lambda n: noise(n, 90, 3.2) + noise(n, 22, 2.2) + noise(n, 6, 1.6) + noise(n, 2, .8)
    def mask(W, H, lo, k):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); m = np.ones((H, W), np.float32)
        for c, n, row in ((yy, W, 1), (H - 1 - yy, W, 1), (xx, H, 0), (W - 1 - xx, H, 0)): e = edge(n) * k + lo; m *= np.clip(c - (e[None, :] if row else e[:, None]) + .5, 0, 1)
        return m
    for f in a.images:
        im = Image.open(f).convert("RGB"); name = Path(f).stem
        if a.crop: x0, y0, x1, y1 = map(float, a.crop.split(",")); im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
        w = a.width; h = round(im.height * w / im.width); im = im.resize((w, h), Image.LANCZOS); W, H = w + 2 * (B + PAD), h + 2 * (B + PAD)
        for pre, src in (("pr", im), ("em", Image.new("RGB", (w, h), (13, 14, 18)))):
            al = mask(W, H, PAD, 1); m = mask(W, H, PAD + B, .35)[..., None]; paper = (229 + r.normal(0, 5, (H, W)))[..., None] * np.array([1, .995, .98]); big = np.asarray(src.resize((W, H)), np.float32).copy(); big[PAD + B:PAD + B + h, PAD + B:PAD + B + w] = np.asarray(src, np.float32)
            rgb = (paper * (1 - m) + big * m) * al[..., None]; sh_ = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(13)), np.float32) / 255; A = np.clip(al + (1 - al) * sh_ * .75, 0, 1)
            Image.fromarray(np.dstack([rgb / np.maximum(A[..., None], 1e-3), A * 255]).clip(0, 255).astype(np.uint8), "RGBA").save(o / f"{pre}_{name}.png")
        meta[name] = dict(off=PAD + B, w=w, h=h, W=W, H=H); print(name, meta[name])
    mf.write_text(json.dumps(meta))


def build(a):
    d = Path(a.dir).resolve()
    if sh(["npx", "esbuild", f"src/{a.entry}.js", "--bundle", "--format=iife", "--global-name=APP", "--minify-whitespace", f"--outfile=project/assets/{a.entry}.js", "--log-level=warning"], cwd=d).returncode: sys.exit("the bundle failed: read the lines above")


def chrome():
    try:
        from look import chrome_path
        return chrome_path()
    except (Exception, SystemExit): return None                                   # Playwright's own


def still(a):
    from playwright.sync_api import sync_playwright
    d = Path(a.dir).resolve(); P = d / "project"; ts = [float(x) for x in a.times.split(",")]; R = d / "review"; R.mkdir(exist_ok=True); (P / "still.html").write_text(page(d, 0, max(ts) + 1, a.samples), encoding="utf-8")
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
    http.server.ThreadingHTTPServer.request_queue_size = 256                      # a page loads dozens of pictures at once
    http.server.ThreadingHTTPServer.request_queue_size = 512      # the default of 5 refuses files when several pages load at once
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(P))); threading.Thread(target=srv.serve_forever, daemon=True).start(); fs = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome(), headless=True, args=["--enable-gpu", "--ignore-gpu-blocklist", "--force-color-profile=srgb"] + (["--use-angle=d3d11"] if os.name == "nt" else []))
        g = b.new_page(viewport=dict(width=1920, height=1080)); g.on("pageerror", lambda e: print("ERROR", str(e)[:900])); g.on("console", lambda m: print("  ", m.text[:400]) if m.type == "error" and "favicon" not in str(m.location) else None)
        g.goto(f"http://127.0.0.1:{srv.server_port}/still.html"); g.evaluate("window.ready")
        for i, t in enumerate(ts): g.evaluate(f"renderAt({t})"); f = R / f"{a.out}_{i:02d}.png"; g.screenshot(path=str(f)); fs.append(f)
        b.close()
    from PIL import Image, ImageDraw
    c = 1 if len(fs) == 1 else 2 if len(fs) <= 4 else 3; w, h = 1920 // c, 1080 // c; S = Image.new("RGB", (1920, h * ((len(fs) + c - 1) // c)))
    for i, f in enumerate(fs): S.paste(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), (i % c * w, i // c * h)); ImageDraw.Draw(S).text((i % c * w + 6, i // c * h + 4), f"{ts[i]} s", fill=(255, 220, 0))
    S.save(R / f"{a.out}.jpg", quality=92); print(R / f"{a.out}.jpg")


def render(a):
    from local_render import HF, frames, link
    try: from priority import apply; apply()
    except Exception: pass
    d = Path(a.dir).resolve(); P, R = d / "project", d / "render"; (R / "out").mkdir(parents=True, exist_ok=True); N = round(a.dur * FPS); cut = [round(N * k / a.parts) for k in range(a.parts + 1)]; only = {int(x) for x in a.only.split(",") if x}
    def one(k):
        f0, f1 = cut[k], cut[k + 1]; q = R / f"p{k + 1}"; link(P, q); (q / "index.html").write_text(page(d, f0 / FPS, (f1 - f0) / FPS, a.samples), encoding="utf-8"); out = R / "out" / f"part{k + 1}.mp4"
        for n in range(2):
            t = time.time()
            with open(q / f"render{n}.log", "w", encoding="utf-8") as log: rc = sh(["npx", "-y", HF, "render", ".", "--fps", str(FPS), "--quality", "looks", "--workers", "1", "--gpu", "--browser-timeout", "180", "--output", str(out), "--quiet"], cwd=q, stdout=log, stderr=subprocess.STDOUT).returncode
            have = frames(out) if out.exists() else 0; print(f"part {k + 1}: {have}/{f1 - f0} frames, {time.time() - t:.0f} s", flush=True)
            if rc == 0 and abs(have - (f1 - f0)) <= 1: return True
        return False
    with ThreadPoolExecutor(a.at_once) as ex: ok = list(ex.map(one, [k for k in range(a.parts) if not only or k + 1 in only]))
    if not all(ok): sys.exit("a part failed twice: read render/pN/render1.log")
    if all((R / "out" / f"part{k + 1}.mp4").exists() for k in range(a.parts)):
        (R / "out/l.txt").write_text("".join(f"file part{k + 1}.mp4\n" for k in range(a.parts))); sh(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(R / "out/l.txt"), "-c", "copy", str(R / "film.mp4")], check=True); print(R / "film.mp4")


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
x = s.add_parser("new"); x.add_argument("dir"); x.add_argument("--explainer", nargs="?", const="gearbox", default="", choices=["gearbox", "pump", "padlock"])
x = s.add_parser("prints"); x.add_argument("dir"); x.add_argument("images", nargs="+"); x.add_argument("--width", type=int, default=900); x.add_argument("--crop", default="")
x = s.add_parser("build"); x.add_argument("dir"); x.add_argument("--entry", default="main")
x = s.add_parser("still"); x.add_argument("dir"); x.add_argument("times"); x.add_argument("--samples", type=int, default=40); x.add_argument("--out", default="still")
x = s.add_parser("render"); x.add_argument("dir"); x.add_argument("--dur", type=float, required=True); x.add_argument("--parts", type=int, default=9); x.add_argument("--at-once", type=int, default=3); x.add_argument("--samples", type=int, default=40); x.add_argument("--only", default="")
if __name__ == "__main__":
    a = p.parse_args(); globals()[a.cmd](a)
