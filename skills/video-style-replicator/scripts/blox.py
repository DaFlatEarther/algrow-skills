#!/usr/bin/env python3
"""blox.py - films in full 3D with real light: soft shadows, bounced colour, lens, film curve; bodies of blocks or soft shapes (three.js in a hidden browser).
A tool, not a style: sizes, colours, materials, light and lens are numbers you measure from the reference (references/block-animation.md).

  blox.py new    DIR [--empty]                    a film folder: 6 plain shots that show how things are done (delete them), --empty: one body in two places
  blox.py still  DIR 1,2.5 | s05 | s05+.4,s07+0 [--samples 12] [--out NAME]     pictures, full size, and a sheet, in review/
  blox.py strip  DIR 3-5 | s05 [--fps 10]         motion: every picture of that stretch side by side
  blox.py render DIR [--only s06,s10-s15 | --from S --to S | --missing] [--at-once 1|2] [--samples 48]   one file per shot (render/shots/), always whole shots;
                                                 when all are there: render/film.mp4. A changed shot: render --only s16. --missing = no file yet, or the file that holds the shot is newer
  blox.py join   DIR [--sound mix.wav]            joins them again and counts the pictures
  blox.py check  DIR [--every .5] [--only s05,s07]    errors, broken files, empty or white pictures, stretches where nothing moves
  blox.py over   DIR [--per 3 | --fps 5] [--only s05,s06]   the whole film as contact sheets, review/over_1.jpg ..
  blox.py page   DIR                              only writes the page: open _page/view/index.html?play in a browser

The first run on a computer compiles the shaders (about two minutes on Windows); they are kept in ~/.cache/video-style-replicator/blox_browser, later runs start in seconds.
Samples = sub-pictures per picture: 12 to look, 48 for the film (32 leaves crossed stripes on cloth).
The switch `lib/priority.py power light|normal|full` rules the render: light = one page with a rest after every picture (BLOX_REST = rest in times of the work, 1), else two pages. Never more than two.

A film folder: shots/*.js (plain), people/*.js, sets/*.js (ES modules; they import the engine's pieces from '@blox/..'), film.json {people:[more modules or folders], sets:[..]} ("@name" = next to the engine), tex/ (more textures, with an index.json), sound/words.json (captions), times.json {"s01":[begin,end],..}, look.json. Everything on screen is a function
of time. A shot of times.json without a file, or with a broken file, is a grey card with its name, so several people can write shots of one film at the same time (every run has its own copy in _page/).
Read references/block-animation.md first; all calls: assets/blox/CALLS.md.
"""
import argparse, atexit, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parents[1] / "assets" / "blox"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import toon  # the 2D film maker: browser, server, sheets, encoder  # noqa: E402
MODS = Path(os.environ.get("TOON3D_MODULES") or Path.home() / ".cache" / "video-style-replicator" / "toon3d" / "node_modules")


def modules():
    """three.js and esbuild (free, no account): fetched once into the user's cache folder, the same one toon3d.py uses"""
    if not (MODS / "three").is_dir() or not next(iter(MODS.glob("@esbuild/*/")), None):
        MODS.parent.mkdir(parents=True, exist_ok=True); print("first use: npm fetches three.js and esbuild into", MODS.parent, flush=True)
        if not (npm := shutil.which("npm")): sys.exit("Node.js is missing (npm): https://nodejs.org")
        if not (MODS.parent / "package.json").exists(): (MODS.parent / "package.json").write_text("{}", encoding="utf-8")
        if subprocess.run([npm, "i", "--silent", "--no-fund", "--no-audit", "three@0.170.0", "esbuild@0.24.0", "three-bvh-csg@0.0.16", "three-mesh-bvh@0.7.8"], cwd=MODS.parent, stdin=subprocess.DEVNULL, creationflags=toon.HIDDEN).returncode: sys.exit("npm could not fetch three.js: is there a connection?")
    return MODS


def conf(d):
    f = d / "film.json"
    if not f.exists(): sys.exit(f"{f} is missing: blox.py new {d}")
    return json.loads(f.read_text(encoding="utf-8"))


def at(d, name): return (HERE / name[1:].lstrip("/") if name.startswith("@") else d / name).resolve()        # "@cast" = a folder of the engine, else of the film


def look_of(d):
    f = d / "look.json"; return {**json.loads((HERE / "look.json").read_text(encoding="utf-8")), **(json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}), "fps": 30}


def bundle(d, sets, P):
    """all modules in one file. A module with a mistake in its text is left out (and named), so it stops nobody but its own shots"""
    exe = next(iter(modules().glob("@esbuild/*/esbuild*")), None) or next(MODS.glob("@esbuild/*/bin/esbuild")); q = lambda p: json.dumps(Path(p).as_posix()); left = list(sets)
    while True:
        (P / "entry.js").write_text(f"import {{ add }} from {q(HERE / 'src/main.js')};\nexport * from {q(HERE / 'src/main.js')};\n" + "".join(f"import * as s{i} from {q(p)}; add(s{i}, {json.dumps(p.name)});\n" for i, p in enumerate(left)), encoding="utf-8")
        r = subprocess.run([str(exe), str(P / "entry.js"), "--bundle", "--format=iife", "--global-name=BLOX", "--loader:.bin=binary", "--loader:.glsl=text", f"--alias:@blox={HERE.as_posix()}", f"--outfile={P / 'bundle.js'}", "--log-level=error", "--log-limit=4"], env={**os.environ, "NODE_PATH": str(MODS)}, capture_output=True, text=True, encoding="utf-8", creationflags=toon.HIDDEN)
        if not r.returncode: return
        print("  A MODULE IS BROKEN:\n" + r.stderr[:1500]); bad = [p for p in left if not alone(exe, p, P)]
        if not bad or len(bad) == len(left): sys.exit("the bundle failed")
        for p in bad: print("  left out:", p); left.remove(p)


def alone(exe, p, P): return not subprocess.run([str(exe), str(p), "--bundle", "--format=iife", "--loader:.bin=binary", "--loader:.glsl=text", f"--alias:@blox={HERE.as_posix()}", f"--outfile={P / 'try.js'}", "--log-level=silent"], env={**os.environ, "NODE_PATH": str(MODS)}, capture_output=True, creationflags=toon.HIDDEN).returncode


def modular(p):
    s = p.read_text(encoding="utf-8"); return "export" in s and any(w in s for w in ("things", "make", "build"))        # a helper file of a folder is imported by the others


TOLERANT, SAMPLES, RUN = True, 48, f"run{os.getpid()}"
def sources(d, c):
    """the modules of a film: person, fx, example places of the engine, then what film.json names, then people/ and sets/ of the film (the same name: the later one wins)"""
    out = []
    for f in ["@src/test_things.js", "@people", "@fx", "@sets", *c.get("sets", []), *c.get("people", []), "people", "sets"]:
        p = at(d, f)
        if not p.exists():
            if f not in ("people", "sets"): print("  not there yet:", p)
            continue
        out += [q for q in (sorted(p.glob("*.js")) if p.is_dir() else [p]) if q not in out and modular(q)]
    return out


def page(d):
    """_page/RUN/ = index.html, the bundle and copies of everything it loads: nothing changes under a render while somebody goes on writing"""
    c = conf(d); P = d / "_page" / RUN; P.mkdir(parents=True, exist_ok=True); look = look_of(d); src = []; t = int(time.time())
    if RUN != "view": atexit.register(shutil.rmtree, P, True)
    def take(f, name):
        (P / name).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, P / name); src.append(name)
    for i, f in enumerate(c.get("cast", [])):
        p = at(d, f); [take(q, f"cast{i}/{q.name}") for q in (sorted(p.glob("*.js")) if p.is_dir() else [p])]
    for f in sorted((d / "shots").glob("*.js")): take(f, f"shots/{f.name}")
    mods = sources(d, c); bundle(d, mods, P); cut = next((i for i, s in enumerate(src) if s.startswith("shots/")), len(src)); src.insert(cut, "bundle.js")
    fonts = ""
    for n, f in look.get("fontFiles", {}).items():
        p = next((q for q in (d / "fonts" / f, HERE / "fonts" / f) if q.exists()), None)
        if p: (P / "fonts").mkdir(exist_ok=True); shutil.copy2(p, P / "fonts" / f); fonts += f"@font-face{{font-family:'{n}';src:url(fonts/{f})}}"
        else: print("  font not there:", f)
    times = json.loads((d / "times.json").read_text(encoding="utf-8")) if (d / "times.json").exists() else {}
    s = (HERE / "page.html.in").read_text(encoding="utf-8")
    for k, v in dict(__FONTS__=fonts, __LOOK__=json.dumps(look), __TIMES__=json.dumps(times), __TEX__=json.dumps(textures(d)), __WORDS__=words(d), __SAMPLES__=str(SAMPLES), __TOLERANT__=json.dumps(TOLERANT), __SCRIPTS__="\n".join(f'<script src="{x}?{t}"></script>' for x in src)).items(): s = s.replace(k, v)
    (P / "index.html").write_text(s, encoding="utf-8"); return src


def textures(d):
    """the pictures of materials: ours (assets/blox/tex) and those of the film (DIR/tex/NAME/color.jpg .. with DIR/tex/index.json); the film wins"""
    out = {}
    for r in (HERE, d):
        f = r / "tex/index.json"; out |= {k: {q: v[q] for q in ("color", "normal", "rough", "size") if q in v} for k, v in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}).items() if (r / "tex" / k).is_dir()}
    return out


def words(d): return next((f.read_text(encoding="utf-8") for f in (d / "sound/words.json", d / "words.json") if f.exists()), "[]").replace("</", "<\\/")


class Browser(toon.Browser):
    """toon's hidden browser with a folder that stays (user cache, not the skill): compiled shaders are kept there. Two runs at a time take two folders"""
    def __enter__(self):
        toon.priority.apply(); why = toon.priority.short()
        if why and (toon.priority.memory()[1] or 99) < 6: sys.exit(why)
        from playwright.sync_api import sync_playwright
        R = MODS.parent.parent / "blox_browser"; self.lock = None
        for k in range(4):
            (R / str(k)).mkdir(parents=True, exist_ok=True); f = open(R / f"{k}.lock", "a")
            try:
                if os.name == "nt": import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else: import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.lock = f; break
            except OSError: f.close()
        else: sys.exit("four runs of blox.py have a browser already: wait for one of them")
        self.pw = sync_playwright().start(); toon.priority.guard_tree(type("P", (), {"pid": os.getpid(), "poll": lambda s: None})()); gpu = ["--use-angle=d3d11"] if os.name == "nt" else []
        self.b = self.pw.chromium.launch_persistent_context(str(R / str(k)), executable_path=toon.chrome(), headless=True, viewport=dict(width=1920, height=1080), args=["--enable-gpu", "--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--force-color-profile=srgb", "--hide-scrollbars", "--mute-audio", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-frame-rate-limit", "--disable-gpu-vsync", "--gpu-disk-cache-size-kb=262144", *gpu]); page = self.b.new_page; self.b.new_page = lambda **_: page(); return self
    def __exit__(self, *_):
        try: self.b.close()
        finally:
            self.pw.stop()
            if self.lock: self.lock.close()


class Server(toon.Server):
    """as toon's; /lib/ = tex and fonts, of the film first, then of the engine"""
    def __init__(self, d):
        super().__init__(d); self.url += f"_page/{RUN}/"; H = self.s.RequestHandlerClass.func; old = H.translate_path
        def find(h, p):
            q = old(h, p)
            if not p.startswith("/lib/"): return q
            mine = Path(old(h, "/" + p[5:])); return str(mine if mine.is_file() else HERE / mine.relative_to(Path(old(h, "/"))))
        H.translate_path = find


toon.page, toon.look_of, toon.Server = page, look_of, Server


def moments(a, key):
    """seconds, or shots by name: s05 (all of it), s05+.6 (.6 s after its begin)"""
    s = getattr(a, key); f = Path(a.dir) / "times.json"; T = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if key == "span": v = f"{T[s][0]}-{T[s][1]}" if s in T else s
    else: v = ",".join(f"{x:.2f}" for w in s.split(",") for n, _, q in [w.partition("+")] for x in ([T[n][0] + float(q)] if n in T and q else [T[n][0] + (T[n][1] - T[n][0]) * k for k in (.08, .5, .92)] if n in T else [float(w)]))
    if s in T and a.out == a.cmd: a.out = s if a.cmd == "still" else f"{s}_{a.cmd}"
    setattr(a, key, v)


def new(a):
    d = Path(a.dir).resolve(); d.mkdir(parents=True, exist_ok=True)
    if (d / "film.json").exists(): sys.exit(f"{d} is a film folder already")
    if a.empty:
        (d / "film.json").write_text('{"people": [], "sets": []}', encoding="utf-8"); (d / "shots").mkdir(exist_ok=True); shutil.copy2(HERE / "empty_shot.js", d / "shots/s01.js"); t = "1,4.5,7"
    else: shutil.copytree(HERE / "starter", d, dirs_exist_ok=True); t = "s01,s03,s05"
    [(d / x).mkdir(exist_ok=True) for x in ("sets", "people")]; print("ready:", d, "\nnext: blox.py still", d, t)


def over(a):
    """the whole film as sheets: --per pictures of every shot, small, with name and second"""
    d = Path(a.dir).resolve(); page(d); R = d / "review"; R.mkdir(exist_ok=True); ims, lab = [], []; only = [x for x in a.only.split(",") if x]
    with Browser() as B:
        g = B.tab(Server(d).url + "index.html"); L = g.evaluate("SHOTLIST"); began = time.time()
        for s in L:
            if s.get("missing") or (only and s["id"] not in only): continue
            n = max(2, round((s["t1"] - s["t0"]) * a.fps)) if a.fps else a.per
            for i in range(n):
                t = s["t0"] + (s["t1"] - s["t0"]) * ((i + .5) / n if n > 1 else .5); ims.append(toon.shoot(g, t, 640)[1]); lab.append(f"{s['id']} +{t - s['t0']:.2f}")
        print(f"{len(ims)} pictures in {time.time() - began:.0f} s; not there yet: {' '.join(s['id'] for s in L if s.get('missing'))}"); [print("  broken", b) for b in g.evaluate("BROKEN")]
    for k in range(0, len(ims), 24): toon.sheet(ims[k:k + 24], lab[k:k + 24], R / f"{a.out}_{k // 24 + 1}.jpg", cols=4, w=480)


def check(a):
    import io, base64
    import numpy as np
    from PIL import Image
    d = Path(a.dir).resolve(); page(d); bad = []; quiet = 0; last = None; ms = []
    for f in [*d.glob("sets/*.js"), *d.glob("shots/*.js"), *(at(d, x) for x in conf(d).get("people", []))]:
        s = f.read_text(encoding="utf-8") if f.is_file() else ""; bad += [f"{f.name}: {w}: the picture must depend on t only" for w in ("Math.random", "Date.now", "performance.now", "setTimeout", "setInterval") if w in s]
    with Browser() as B:
        g = B.tab(Server(d).url + "index.html"); dur = a.dur or g.evaluate("DURATION"); g.evaluate("SAMPLES(6);window.CHECKING=1"); n = max(2, int(dur / a.every)); L = g.evaluate("SHOTLIST"); gone = {s["id"] for s in L if s.get("missing")}; only = [x for x in a.only.split(",") if x]
        for i in range(n):
            t = i * a.every; now = next((s["id"] for s in L if s["t0"] <= t < s["t1"]), "")
            if now in gone or (only and now not in only): last = None; continue
            try: m, im = toon.shoot(g, t, 480)
            except Exception as e: bad.append(f"error {now} {t:.1f} s: " + str(e).splitlines()[0][:200]); last = None; continue
            x = np.asarray(im, np.float32); ms.append(m)
            if x.std() < 6 and not (x.mean() < 4 and now == L[-1]["id"]): bad.append(f"empty {now} {t:.1f} s: nothing but one tone")        # a film may end in black
            if x.mean() > 242: bad.append(f"white {now} {t:.1f} s: nearly white ({x.mean():.0f})")
            quiet = quiet + a.every if last is not None and np.abs(x - last).mean() < .35 else 0; last = x
            if quiet >= 1.5 - 1e-6 and quiet - a.every < 1.5 - 1e-6: bad.append(f"dead {now} {t - quiet:.1f} to {t:.1f} s: nothing moves")
        bad += [f"broken {b}" for b in g.evaluate("BROKEN")] + ([f"not there yet: {' '.join(sorted(gone))}"] if gone else []) + [f"error {e}" for e in g.evaluate("ERR")] + g.evaluate("TOON.notes ? [...new Set(TOON.notes)] : []")
    print(f"{len(ms)} pictures, {sorted(ms or [0])[len(ms) // 2]:.0f} ms in the middle (6 samples)"); print("\n".join("  - " + b for b in bad) if bad else "clean"); sys.exit(1 if bad else 0)


def spans(d, L, fps):
    """[(shot, first picture, one after the last)] - the shots must follow each other without a gap"""
    S = [(s["id"], round(s["t0"] * fps), round(s["t1"] * fps)) for s in L]; bad = [f"{a[0]} ends at picture {a[2]}, {b[0]} begins at {b[1]}" for a, b in zip(S, S[1:]) if a[2] != b[1]]
    if bad: sys.exit("times.json: " + "; ".join(bad))
    return S


def picks(text, ids):
    out = set()
    for x in filter(None, text.replace(" ", "").split(",")):
        a, _, b = x.partition("-"); b = b or a
        if a not in ids or b not in ids: sys.exit(f"no shot {x}")
        out |= set(ids[ids.index(a):ids.index(b) + 1])
    return out


def packets(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL, creationflags=toon.HIDDEN)
    return sorted(float(x.strip(",")) for x in r.stdout.split() if x.strip(","))


def pace(n):
    """how much of this computer a render may take: (pages, rest after a picture in times of its work)"""
    light = toon.priority.power() == "light"; rest = os.environ.get("BLOX_REST"); return 1 if light else max(1, min(2, n)), float(rest) if rest else 1. if light else 0.


def render(a):
    """one file for each shot (render/shots/s06.mp4), then the whole film if every shot is there. --from/--to/--only choose WHOLE shots: stretches always fit together"""
    d = Path(a.dir).resolve(); page(d); R = d / "render/shots"; R.mkdir(parents=True, exist_ok=True); fps = look_of(d).get("fps", 24); began = time.time(); a.at_once, rest = pace(a.at_once)
    with Browser() as B:
        S = Server(d); url = S.url + "index.html"; g = B.tab(url); L = g.evaluate("SHOTLIST"); P = spans(d, L, fps); ids = [p[0] for p in P]; only = picks(a.only, ids) if a.only else set(ids)
        gone = [s["id"] for s in L if s.get("missing")]; F0 = round((a.t0 or 0) * fps); F1 = round(a.t1 * fps) if a.t1 else P[-1][2]
        def old(k): f = R / f"{k}.mp4"; return not f.exists() or any(q.stat().st_mtime > f.stat().st_mtime for q in (d / "shots").glob("*.js") if re.search(rf"id: *['\"]{k}['\"]", q.read_text(encoding="utf-8")))
        todo = [p for p in P if p[0] in only and p[1] < F1 and p[2] > F0 and p[0] not in gone and (not a.missing or old(p[0]))]; total = sum(p[2] - p[1] for p in todo); bad = []; run = {}
        print(f"{len(todo)} shots, {total} pictures: {' '.join(p[0] for p in todo)}" + (f"   NOT THERE: {' '.join(gone)}" if gone else ""), flush=True)
        def start(tab):
            k, f0, f1 = todo.pop(0); tmp = R / f"{k}.part.mp4"; log = open(R / f"{k}.log", "wb")
            p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-", "-threads", "2", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-bf", "0", "-crf", str(a.crf), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", str(fps * 512), "-g", str(fps), str(tmp)], stdin=subprocess.PIPE, stdout=log, stderr=log, creationflags=toon.HIDDEN)
            wait, nxt, lock = {}, [f0], threading.Lock()
            def sink(f, b):
                with lock:
                    wait[f] = b
                    while nxt[0] in wait: p.stdin.write(wait.pop(nxt[0])); nxt[0] += 1
            S.sinks[k] = sink; run[tab] = (k, p, nxt, f0, f1, time.time(), log); tab.evaluate(f"window.REST={rest};window.done=null;film({f0},{f1},{fps},'/frame?part={k}',.96).then(m=>window.done=[m],e=>window.done=['error '+e]);0")
        for tab in [g] + [B.tab(url) for _ in range(min(a.at_once, len(todo)) - 1)]:
            if todo: start(tab)
        while run:
            for tab, (k, p, nxt, f0, f1, t, log) in list(run.items()):
                m = tab.evaluate("window.done")
                if m is None: continue
                p.stdin.close(); p.wait(60); log.close(); tmp = R / f"{k}.part.mp4"; good = nxt[0] == f1 and p.returncode == 0 and len(packets(tmp)) == f1 - f0
                if good: tmp.replace(R / f"{k}.mp4"); (R / f"{k}.log").unlink(missing_ok=True)
                else: bad.append(k)
                print(f"  {k}: {nxt[0] - f0}/{f1 - f0} pictures, " + (m[0] if isinstance(m[0], str) else f"{(time.time() - t) / (f1 - f0):.2f} s a picture") + ("" if good else "   FAILED"), flush=True); del run[tab]
                if todo: start(tab)
            time.sleep(.2)
    print(f"{total} pictures in {time.time() - began:.0f} s")
    if bad: sys.exit(f"failed: {' '.join(bad)} (render/shots/NAME.log)")
    join(a, P)


def join(a, P=None):
    """all shots -> render/film.mp4 (with --sound FILE: + sound). Every shot must be there with exactly its number of pictures"""
    import host
    if host.no_join(a.dir, P): return
    d = Path(a.dir).resolve(); R = d / "render"; fps = look_of(d).get("fps", 24); P = P or spans(d, [dict(id=k, t0=v[0], t1=v[1]) for k, v in sorted(json.loads((d / "times.json").read_text(encoding="utf-8")).items(), key=lambda q: q[1][0])], fps)
    no = [k for k, f0, f1 in P if not (R / f"shots/{k}.mp4").exists()]; off = [f"{k} ({len(n)} pictures, must be {f1 - f0})" for k, f0, f1 in P if k not in no and len(n := packets(R / f"shots/{k}.mp4")) != f1 - f0]
    if no or off: print("not joined yet." + (f" Missing: {' '.join(no)}." if no else "") + (f" Wrong length: {', '.join(off)}." if off else "")); return
    (R / "l.txt").write_text("".join(f"file shots/{k}.mp4\n" for k, _, _ in P)); snd = ["-i", str(Path(a.sound).resolve()), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k"] if a.sound else []
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(R / "l.txt"), *snd, "-c:v", "copy", "-movflags", "+faststart", str(R / "film.mp4")], capture_output=True, creationflags=toon.HIDDEN)
    if r.returncode: sys.exit(r.stderr.decode()[-400:])
    T = packets(R / "film.mp4"); n = P[-1][2] - P[0][1]; jump = [f"{x:.3f}" for x, y in zip(T, T[1:]) if abs(y - x - 1 / fps) > .002]
    print(R / "film.mp4", f"{len(T)} pictures of {n}" + (f", UNEVEN at {' '.join(jump[:8])}" if jump else ", evenly spaced")); sys.exit(1 if jump or len(T) != n else 0)


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
x = s.add_parser("new"); x.add_argument("dir"); x.add_argument("--empty", action="store_true")
x = s.add_parser("still"); x.add_argument("dir"); x.add_argument("times"); x.add_argument("--out", default="still"); x.add_argument("--samples", type=int, default=12)
x = s.add_parser("strip"); x.add_argument("dir"); x.add_argument("span"); x.add_argument("--fps", type=float, default=12); x.add_argument("--out", default="strip"); x.add_argument("--samples", type=int, default=5)
x = s.add_parser("over"); x.add_argument("dir"); x.add_argument("--per", type=int, default=3); x.add_argument("--fps", type=float, default=0); x.add_argument("--only", default=""); x.add_argument("--out", default="over"); x.add_argument("--samples", type=int, default=5)
x = s.add_parser("render"); x.add_argument("dir"); x.add_argument("--only", default="", help="s06,s10-s15"); x.add_argument("--missing", action="store_true", help="only shots without a file, or changed since"); x.add_argument("--from", dest="t0", type=float); x.add_argument("--to", dest="t1", type=float); x.add_argument("--at-once", type=int, default=2); x.add_argument("--crf", type=int, default=15); x.add_argument("--samples", type=int, default=48); x.add_argument("--sound", default="")
x = s.add_parser("join"); x.add_argument("dir"); x.add_argument("--sound", default="")
x = s.add_parser("check"); x.add_argument("dir"); x.add_argument("--every", type=float, default=.5); x.add_argument("--dur", type=float); x.add_argument("--only", default=""); x.add_argument("--samples", type=int, default=6)
x = s.add_parser("page"); x.add_argument("dir"); x.add_argument("--samples", type=int, default=12)
if __name__ == "__main__":
    a = p.parse_args(); toon.Browser = Browser; SAMPLES = getattr(a, "samples", 48)
    if a.cmd in ("still", "strip"): moments(a, "times" if a.cmd == "still" else "span")
    if a.cmd == "page": RUN = "view"; page(Path(a.dir).resolve()); print(Path(a.dir).resolve() / "_page/view/index.html")
    elif a.cmd in ("new", "check", "over", "render", "join"): globals()[a.cmd](a)
    else:
        try: getattr(toon, a.cmd)(a)
        except Exception as e:
            if type(e).__module__.startswith("playwright"): sys.exit("ERROR in the page:\n" + "\n".join(str(e).splitlines()[:7]))
            raise
