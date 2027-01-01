#!/usr/bin/env python3
"""make.py - the small tool of ONE channel, for a picture none of the ready tools can make. `drawn.py init STYLE` puts it into style/toon/ when the technique is `own`; from then on it is yours, change everything.

Beside it lies ONE of these two (delete the other):
  picture.js    window.picture = (ctx, t, E) => { ... }     a canvas of 1920 x 1080; for WebGL or a canvas of your own give that canvas back
  picture.py    def picture(t, E): return array             1080 x 1920 x 3, uint8, red green blue; no browser at all: pixels, sand, noise, small worlds of cells
E = { look (look.json), times, shot (its id), T (seconds inside the shot), t0, t1, u (0..1 through the shot), W, H, rnd(seed) -> 0..1, the same every time }
picture.js = the MANNER (how a line, a body, a ground, a light is made here), measured on the reference. shots/*.js = the shots: SHOTS.push({ id: 's01', draw(ctx, E) { ... } }).

  make.py still  DIR 1,2.5       make.py strip DIR 3-5 [--fps 10]       make.py render DIR [--dur S] [--from S --to S]       make.py check DIR [--every .5]
A picture depends on t alone: no clock, no random, nothing kept from the picture before (the check draws one twice and compares)."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

S = next((Path(p) for p in (os.environ.get("VSR_SCRIPTS"), os.environ.get("S"), "@SCRIPTS@", Path(__file__).resolve().parents[2] / "scripts") if p and (Path(p) / "toon.py").exists()), None)
if not S:
    sys.exit("where is the skill? set VSR_SCRIPTS=<skill_dir>/scripts")
sys.path[:0] = [str(S), str(S / "lib")]
import toon  # noqa: E402  (hidden browser, server, sheets, encoder: the parts every tool shares)

ENV = """window.SHOTS=[];window.TIMES=__TIMES__;(()=>{const ids=Object.keys(TIMES),cv=document.getElementById('c'),ctx=cv.getContext('2d');TOON.duration=ids.length?TIMES[ids[ids.length-1]][1]:__DUR__;
const rnd=s=>()=>{s=(s+0x6D2B79F5)|0;let q=Math.imul(s^s>>>15,1|s);q=q+Math.imul(q^q>>>7,61|q)^q;return((q^q>>>14)>>>0)/4294967296};
window.draw=t=>{const id=ids.find(k=>t<TIMES[k][1]-1e-6)||ids[ids.length-1]||(SHOTS[0]||{}).id,[t0,t1]=TIMES[id]||[0,TOON.duration],E={look:TOON.look,times:TIMES,shot:id,T:t-t0,t0,t1,u:Math.min(1,Math.max(0,(t-t0)/(t1-t0))),W:1920,H:1080,rnd};
ctx.reset?ctx.reset():(cv.width=1920);const o=window.picture(ctx,t,E);if(o&&o!==cv&&o.width)ctx.drawImage(o,0,0,1920,1080)}})();"""


def times(d):
    f = d / "times.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def page(d):
    """index.html: cast/, sets/, picture.js, shots/ in the order of their names"""
    look = toon.look_of(d)
    if not (d / "picture.js").exists():
        sys.exit(f"{d} has no picture.js and no picture.py")
    src = [f"{k}/{f.name}" for k in ("cast", "sets") for f in sorted((d / k).glob("*.js"))] + ["picture.js"] + [f"shots/{f.name}" for f in sorted((d / "shots").glob("*.js"))]
    fonts = "".join(f"@font-face{{font-family:'{n}';src:url({('fonts/' if (d / 'fonts' / f).exists() else '_engine/fonts/') + f})}}" for n, f in look.get("fontFiles", {}).items())
    env = ENV.replace("__TIMES__", json.dumps(times(d))).replace("__DUR__", str(DUR or 4))
    s = (toon.ENGINE / "page.html.in").read_text(encoding="utf-8")
    for k, v in dict(__FONTS__=fonts, __LOOK__=json.dumps(look), __SCRIPTS__=f"<script>{env}</script>\n" + "\n".join(f'<script src="{x}"></script>' for x in src)).items():
        s = s.replace(k, v)
    (d / "index.html").write_text(s, encoding="utf-8")
    return src


class Py:
    """the same words for picture.py"""
    def __init__(self, d):
        q = importlib.util.spec_from_file_location("picture", d / "picture.py")
        self.m = importlib.util.module_from_spec(q)
        sys.path.insert(0, str(d))
        q.loader.exec_module(self.m)
        self.look, self.times, self.d = toon.look_of(d), times(d), d
        self.fps, self.dur = self.look.get("fps", 30), DUR or max([v[1] for v in self.times.values()], default=4.0)

    def at(self, t):
        import numpy as np
        ids = list(self.times)
        k = next((i for i in ids if t < self.times[i][1] - 1e-6), ids[-1] if ids else "")
        a, b = self.times.get(k, (0.0, self.dur))
        E = dict(look=self.look, times=self.times, shot=k, T=t - a, t0=a, t1=b, u=min(1.0, max(0.0, (t - a) / max(1e-6, b - a))), W=1920, H=1080, rnd=lambda s: np.random.default_rng(s).random)
        x = np.asarray(self.m.picture(t, E))
        if x.shape != (1080, 1920, 3) or x.dtype != np.uint8:
            sys.exit(f"picture({t:g}) gave {x.shape} {x.dtype}: 1080 x 1920 x 3, uint8 is wanted")
        return x

    def image(self, t):
        from PIL import Image
        return Image.fromarray(self.at(t))

    def still(self, a):
        R, ts = self.d / "review", [float(x) for x in a.times.split(",")]
        R.mkdir(exist_ok=True)
        ims = [self.image(t) for t in ts]
        for t, im in zip(ts, ims):
            im.save(R / f"{a.out}_{t:g}.png")
        toon.sheet(ims, [f"{t:g} s" for t in ts], R / f"{a.out}.jpg")

    def strip(self, a):
        R, (t0, t1) = self.d / "review", map(float, a.span.split("-"))
        R.mkdir(exist_ok=True)
        ts = [t0 + i / a.fps for i in range(max(2, round((t1 - t0) * a.fps)))]
        toon.sheet([self.image(t) for t in ts], [f"{t:.2f}" for t in ts], R / f"{a.out}_{t0:g}.jpg", cols=4, w=480)

    def render(self, a):
        import host
        host.no_export(self.d, (a.t0 or 0, a.t1 or a.dur) if a.t1 or a.dur else None, drawn=True)
        R = self.d / "render"
        R.mkdir(exist_ok=True)
        n0, n1 = round((a.t0 or 0) * self.fps), round((a.t1 or self.dur) * self.fps)
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-framerate", str(self.fps), "-i", "-", "-threads", "2", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                              "-crf", str(a.crf), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(R / "film.mp4")], stdin=subprocess.PIPE, creationflags=toon.HIDDEN)
        for f in range(n0, n1):
            p.stdin.write(self.at(f / self.fps).tobytes())
        p.stdin.close()
        if p.wait():
            sys.exit("the encoder failed")
        print(R / "film.mp4", f"{n1 - n0} pictures")

    def check(self, a):
        import numpy as np
        bad, last, quiet = [], None, 0.0
        for i in range(max(2, int(self.dur / a.every))):
            t = i * a.every
            x = self.at(t)[::4, ::4].astype(np.float32)
            if x.std() < 6:
                bad.append(f"{t:.1f} s: an empty picture (nothing but one tone)")
            if x.mean() > 238:
                bad.append(f"{t:.1f} s: nearly white")
            quiet = quiet + a.every if last is not None and np.abs(x - last).mean() < .45 else 0.0
            if quiet >= 1.5 - 1e-6 and quiet - a.every < 1.5 - 1e-6:
                bad.append(f"{t - quiet:.1f} to {t:.1f} s: nothing moves")
            last = x
        u = self.at(min(1.23, self.dur / 2))
        self.at(self.dur * .6)
        if (u != self.at(min(1.23, self.dur / 2))).any():
            bad.append("one picture is not the same when it is drawn again after another one: something keeps a memory")
        print("\n".join("  - " + b for b in bad) if bad else "clean")
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    a = toon.p.parse_args()
    d, DUR = Path(a.dir).resolve(), getattr(a, "dur", None)
    if a.cmd == "new":
        sys.exit("`drawn.py init STYLE` makes this folder (technique `own`)")
    if (d / "picture.py").exists():
        P = Py(d)
        sys.exit(print("picture.py needs no page") if a.cmd == "page" else getattr(P, a.cmd)(a))
    toon.page = page
    page(d) if a.cmd == "page" else getattr(toon, a.cmd)(a)
