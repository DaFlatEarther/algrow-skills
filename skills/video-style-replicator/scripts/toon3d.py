#!/usr/bin/env python3
"""toon3d.py - films with DRAWN figures in real 3D sets: 2D puppets in code, a three.js room with sun, shadows and reflections.

  toon3d.py new    DIR                              an empty film folder that already works (a test room, one figure)
  toon3d.py still  DIR 1,2.5 [--samples 12] [--out NAME]     pictures at these seconds, full size, and a sheet, in review/
  toon3d.py strip  DIR 3-5 [--fps 12]               motion: every picture of that stretch side by side
                                                (with times.json also by shot: still DIR s05 = three pictures of it, still DIR s05+.6,s07+0, strip DIR s05)
  toon3d.py render DIR [--parts 4] [--at-once 1] [--from S --to S] [--samples 16]   -> render/film.mp4 (25 fps, no sound)
  toon3d.py check  DIR [--every .5] [--only s05,s07]    page errors, eyes, sliding feet, stretches where nothing moves, lost hero
  toon3d.py page   DIR                              only writes the page: open _page/view/index.html?play in a browser

A film folder: film.json {people:[plain scripts or folders], sets:[ES modules]} ("@name" = next to the engine), shots/*.js, cast/*.js, sets/*.js,
times.json {"s01":[begin,end],..}, look.json.
Everything on screen is a function of time. One hidden browser. A shot of times.json without a file, or with a broken file, is a
grey card with its name, so several people can write shots of one film at the same time (every run has its own copy in _page/).
"""
import argparse, atexit, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parents[1] / "assets" / "toon3d"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import toon  # the 2D film maker: browser, server, sheets, encoder  # noqa: E402
PEN = ("ink.js", "actor.js", "act.js"); TOON = toon.ENGINE; MODS = Path(os.environ.get("TOON3D_MODULES") or Path.home() / ".cache" / "video-style-replicator" / "toon3d" / "node_modules")


def conf(d):
    f = d / "film.json"
    if not f.exists(): sys.exit(f"{f} is missing: toon3d.py new {d}")
    return json.loads(f.read_text(encoding="utf-8"))


def at(d, name): return (HERE / name[1:].lstrip("/") if name.startswith("@") else d / name).resolve()        # "@cast" = a folder of the engine, else of the film


def look_of(d):
    f = d / "look.json"; return {**json.loads((HERE / "look.json").read_text(encoding="utf-8")), **(json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}), "fps": 25}


def modules():
    """three.js, esbuild and two helpers (free, no account): fetched once into the user's cache folder"""
    if not (MODS / "three-bvh-csg").is_dir() or not next(iter(MODS.glob("@esbuild/*/")), None):
        MODS.parent.mkdir(parents=True, exist_ok=True); print("first use: npm fetches three.js and esbuild into", MODS.parent, flush=True)
        if not (npm := shutil.which("npm")): sys.exit("Node.js is missing (npm): https://nodejs.org")
        (MODS.parent / "package.json").write_text("{}", encoding="utf-8")
        if subprocess.run([npm, "i", "--silent", "--no-fund", "--no-audit", "three@0.170.0", "esbuild@0.24.0", "three-bvh-csg@0.0.16", "three-mesh-bvh@0.7.8"], cwd=MODS.parent, stdin=subprocess.DEVNULL, creationflags=toon.HIDDEN).returncode: sys.exit("npm could not fetch three.js and esbuild")
    return MODS


def bundle(d, sets, P):
    exe = next(iter(modules().glob("@esbuild/*/esbuild*")), None) or next(MODS.glob("@esbuild/*/bin/esbuild")); q = lambda p: json.dumps(Path(p).as_posix())
    (P / "entry.js").write_text(f"import {{ add }} from {q(HERE / 'src/main.js')};\nexport * from {q(HERE / 'src/main.js')};\n" + "".join(f"import * as s{i} from {q(p)}; add(s{i});\n" for i, p in enumerate(sets)), encoding="utf-8")
    r = subprocess.run([str(exe), str(P / "entry.js"), "--bundle", "--format=iife", "--global-name=T3", f"--outfile={P / 'bundle.js'}", "--log-level=warning"], env={**os.environ, "NODE_PATH": str(MODS)}, capture_output=True, text=True, encoding="utf-8", creationflags=toon.HIDDEN)
    if r.returncode: sys.exit("the bundle failed:\n" + r.stderr[:3000])


SAMPLES, RUN = 16, f"run{os.getpid()}"
def page(d):
    """_page/RUN/ = index.html, the bundle and copies of everything it loads: nothing changes under a render while somebody goes on writing"""
    c = conf(d); P = d / "_page" / RUN; P.mkdir(parents=True, exist_ok=True); look = look_of(d); src = []; t = int(time.time())
    if RUN != "view": atexit.register(shutil.rmtree, P, True)
    def take(f, name):
        (P / name).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, P / name); src.append(name)
    for f in PEN: take(TOON / f, "pen/" + f)
    for i, f in enumerate(c.get("people", [])):
        p = at(d, f); fs = sorted(p.glob("*.js"), key=lambda q: (q.stem in ("cast", "folk", "props"), q.name)) if p.is_dir() else [p]          # a folder: puppet and cat first, who uses them after
        for q in fs:
            if q.exists(): take(q, f"people{i}/{q.name}")
            else: print("  not there yet:", q)
    for k in ("cast", "shots"):
        for f in sorted((d / k).glob("*.js")): take(f, f"{k}/{f.name}")
    sets = [HERE / "src/room.js"] + [p for p in (at(d, s) for s in c.get("sets", [])) if p.exists() or print("  not there yet:", p)] + sorted((d / "sets").glob("*.js")); bundle(d, sets, P); cut = next((i for i, s in enumerate(src) if s.startswith("shots/")), len(src)); src.insert(cut, "bundle.js")
    fonts = ""
    for n, f in look.get("fontFiles", {}).items():
        p = next((q for q in (d / "fonts" / f, HERE / "fonts" / f, TOON / "fonts" / f) if q.exists()), None)
        if p: (P / "fonts").mkdir(exist_ok=True); shutil.copy2(p, P / "fonts" / f); fonts += f"@font-face{{font-family:'{n}';src:url(fonts/{f})}}"
        else: print("  font not there:", f)
    times = json.loads((d / "times.json").read_text(encoding="utf-8")) if (d / "times.json").exists() else {}
    s = (HERE / "page.html.in").read_text(encoding="utf-8")
    for k, v in dict(__FONTS__=fonts, __LOOK__=json.dumps(look), __TIMES__=json.dumps(times), __SAMPLES__=str(SAMPLES), __SCRIPTS__="\n".join(f'<script src="{x}?{t}"></script>' for x in src)).items(): s = s.replace(k, v)
    (P / "index.html").write_text(s, encoding="utf-8"); return src


class Server(toon.Server):
    def __init__(self, d): super().__init__(d); self.url += f"_page/{RUN}/"


toon.page, toon.look_of, toon.Server = page, look_of, Server


def moments(a, key):
    """seconds, or shots by name: s05 (all of it), s05+.6 (.6 s after its begin)"""
    s = getattr(a, key); f = Path(a.dir) / "times.json"; T = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if key == "span": v = f"{T[s][0]}-{T[s][1]}" if s in T else s
    else: v = ",".join(f"{x:.2f}" for w in s.split(",") for n, _, q in [w.partition("+")] for x in ([T[n][0] + float(q)] if n in T and q else [T[n][0] + (T[n][1] - T[n][0]) * k for k in (.08, .5, .92)] if n in T else [float(w)]))
    if s in T and a.out == a.cmd: a.out = s if a.cmd == "still" else f"{s}_{a.cmd}"
    setattr(a, key, v)


def new(a):
    d = Path(a.dir).resolve(); [(d / x).mkdir(parents=True, exist_ok=True) for x in ("sets", "shots", "cast")]
    if not (d / "film.json").exists(): shutil.copy2(HERE / "film.json", d / "film.json")
    if not (d / "look.json").exists(): shutil.copy2(HERE / "look.json", d / "look.json")
    if not list((d / "shots").glob("*.js")): shutil.copy2(HERE / "starter_shot.js", d / "shots/s01.js")
    for k in ("cast", "sets"):
        for f in sorted((HERE / k).glob("*.js")):                # ready people, hands, props and materials: change them, they are yours
            if not (d / k / f.name).exists(): shutil.copy2(f, d / k / f.name)
    print("ready:", d, "\nnext: toon3d.py still", d, "1,3")


def check(a):
    import io, base64
    import numpy as np
    from PIL import Image
    d = Path(a.dir).resolve(); page(d); bad = []; quiet = 0; last = None; ms = []
    for f in [*d.glob("cast/*.js"), *d.glob("sets/*.js"), *d.glob("shots/*.js"), *(at(d, x) for x in conf(d).get("people", []))]:
        s = f.read_text(encoding="utf-8") if f.is_file() else ""; bad += [f"{f.name}: {w}: the picture must depend on t only" for w in ("Math.random", "Date.now", "performance.now", "setTimeout", "setInterval") if w in s]
    with toon.Browser() as B:
        g = B.tab(Server(d).url + "index.html"); dur = a.dur or g.evaluate("DURATION"); g.evaluate("SAMPLES(6);CHECKING=1"); n = max(2, int(dur / a.every)); L = g.evaluate("SHOTLIST"); gone = {s["id"] for s in L if s.get("missing")}; only = [x for x in a.only.split(",") if x]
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
        bad += [f"broken {b}" for b in g.evaluate("BROKEN")] + ([f"not there yet: {' '.join(sorted(gone))}"] if gone else []) + g.evaluate(f"T3.audit({json.dumps(only)})") + [f"error {e}" for e in g.evaluate("ERR")] + g.evaluate("TOON.notes ? [...new Set(TOON.notes)] : []")
    print(f"{len(ms)} pictures, {sorted(ms or [0])[len(ms) // 2]:.0f} ms in the middle (6 samples)"); print("\n".join("  - " + b for b in bad) if bad else "clean"); sys.exit(1 if bad else 0)


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
x = s.add_parser("new"); x.add_argument("dir")
x = s.add_parser("still"); x.add_argument("dir"); x.add_argument("times"); x.add_argument("--out", default="still"); x.add_argument("--samples", type=int, default=12)
x = s.add_parser("strip"); x.add_argument("dir"); x.add_argument("span"); x.add_argument("--fps", type=float, default=12); x.add_argument("--out", default="strip"); x.add_argument("--samples", type=int, default=5)
x = s.add_parser("render"); x.add_argument("dir"); x.add_argument("--dur", type=float); x.add_argument("--parts", type=int, default=4); x.add_argument("--at-once", type=int, default=1); x.add_argument("--only", default=""); x.add_argument("--from", dest="t0", type=float); x.add_argument("--to", dest="t1", type=float); x.add_argument("--crf", type=int, default=15); x.add_argument("--samples", type=int, default=16)
x = s.add_parser("check"); x.add_argument("dir"); x.add_argument("--every", type=float, default=.5); x.add_argument("--dur", type=float); x.add_argument("--only", default=""); x.add_argument("--samples", type=int, default=6)
x = s.add_parser("page"); x.add_argument("dir"); x.add_argument("--samples", type=int, default=16)
if __name__ == "__main__":
    a = p.parse_args(); SAMPLES = getattr(a, "samples", 16)
    if a.cmd in ("still", "strip"): moments(a, "times" if a.cmd == "still" else "span")
    if a.cmd == "page": RUN = "view"; page(Path(a.dir).resolve()); print(Path(a.dir).resolve() / "_page/view/index.html")
    elif a.cmd in ("new", "check"): globals()[a.cmd](a)
    else:
        try: getattr(toon, a.cmd)(a)
        except Exception as e:
            if type(e).__module__.startswith("playwright"): sys.exit("ERROR in the page:\n" + "\n".join(str(e).splitlines()[:7]))
            raise
