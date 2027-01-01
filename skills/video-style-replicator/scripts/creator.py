#!/usr/bin/env python3
"""creator.py - a person's own raw take in, the edited film picture out, in the style of any kit (references/creator.md).

  creator.py init    STYLE [--size 1080x1920] [--fps 25]         writes STYLE/creator.json with a note beside every value: how this channel shows its person
  creator.py measure REF.mp4 [--like S] [--start S --end S]      a reference film: share on camera, face, eyes, slow zoom, punch-ins -> the "frame" part of creator.json
  creator.py plan    --source raw.mp4 --out DIR [--style STYLE] [--words words.json] [--lang fr]    a first cut list and plan (silences, starts said twice, um)
  creator.py build   plan.json [--only 4,7] [--force] [--encoder auto|nvenc|videotoolbox|x264]      every shot that changed, the joined picture, the voice track
  creator.py still   plan.json 0.5,14.2,30 [--tag x]             pictures of the film as PNG (seconds of the film)
  creator.py check   plan.json                                   first / middle / last picture of every shot, things burnt into the take
  creator.py voice   plan.json                                   the voice track alone
  creator.py look    --ref newest.mp4@76 --source raw.mp4@21 --out look.json     only when the person asked for another light (natural: false)

STYLE = the kit's style folder or the file itself; without one everything is plain: white words, the take as it was filmed.
PLAN (files beside the plan; times are seconds of the finished film; a value of creator.json can be written into a shot to change it there):
{ "source": "raw.mp4", "cut": "cut.json", "words": "words.json", "style": "../my-pack/style", "look": "look.json" (what differs for this take, written like creator.json),
  "head": [x, y, w, h] (parts of the take; only when no face is found: a drawn person, a helmet), "out": "film_picture.mp4", "voice": "voice.wav",
  "shots": [{"n": 1, "name": "hook", "kind": "person", "from": 0, "to": 2.77}, ...]     each begins where the one before ends
 kind "person"  size = one of the style's sizes, punch [[29.6, 1.07]] = a new size from that second on, as a cut; push, frame, head: for this shot
                cards [{a card}]: things beside the person; into {"at": s, "to": [x, y], "scale": 2.6} = the camera flies into one at the end; stage true (style: `stage`)
 kind "clip"    footage or a photo: file, in (second of the clip), zoom, centre [x, y], scale, speed, grade false; several: parts [{"file", "in", "to": film second}, ...]
 kind "effect"  a finished effect of the kit, to its length: file, skip (seconds), fit "cover" or "contain"
                clip and effect: area [x, y, w, h] = only this part of the picture; window true or {...} = the person goes on in a small window (w 1, h .5 = split screen)
 any kind       captions [{"from", "to", "text", "lines": [5, 4] words a line, "mark": ["word"]}] or false; {"at": [.5, .5]} = the running captions elsewhere; pill {"from", "to", "text"}, cards, insert [{"from", "to", ...a clip}]
A CARD  file or scene; in, out, clip_from (film second at which its clip starts), at [x, y], h, mode, enter, leave, frame, behind, crop, full true (as large as the picture)
FROM ANY KIT  "file": a rendered clip (mp4; webm or mov with alpha), a picture. "scene": "../my-pack/style/pack@d07_button" = that composition of a HyperFrames project; look.py
              films it at the first build, again when its file changes. An alpha one: npx hyperframes render --format mov, then "file".
CUT { "fps": 30, "segments": [{"src_frame0", "src_frame1", "at"}] }: which pictures of the take make the film; the voice is cut the same way. Without it: the whole take.
Needs ffmpeg, numpy, opencv-python, Pillow. Finished shots stay in .creator/ beside the plan: only what changed is made again."""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
import creator_media as M  # noqa: E402
import host  # noqa: E402
import priority  # noqa: E402
from creator_draw import Captions, Card, Finish, Frame, Pill, Stage, Way, letters, missing, pages, put, ss  # noqa: E402
from creator_media import Frames, Reader, Writer, count, cv2, die, np, probe, sh  # noqa: E402
from creator_style import Style, deep, init, rgb  # noqa: E402
from creator_take import faces, look, measure, plan, words  # noqa: E402

KINDS = ("person", "clip", "effect")
CODE = hashlib.md5("".join((HERE / x).read_text(encoding="utf-8").split("    # ---- the film")[0] for x in ("creator.py", "lib/creator_draw.py", "lib/creator_mask.py", "lib/creator_media.py")).encode()).hexdigest()


class Film:
    def __init__(s, f, encoder=None):
        s.file = Path(f).resolve()
        s.dir = s.file.parent
        s.p = p = s.read(s.file.name)
        s.work = s.dir / ".creator"
        (s.work / "shots").mkdir(parents=True, exist_ok=True)
        over = p.get("look")
        s.style = Style(s.dir / p["style"] if p.get("style") else None, s.read(over) if isinstance(over, str) else over)
        o = s.style["output"]
        s.fps, (s.W, s.H) = float(M.rate(o["fps"])), o["size"]
        s.size = (s.W, s.H)
        if s.W % 2 or s.H % 2:
            die("output.size must be even numbers")
        s.enc = M.encoder(s.work, o["fps"], encoder)
        for k in ("source", "words"):
            if p.get(k) and not (s.dir / p[k]).exists():
                die(f"{s.file.name} names {p[k]} ({k}): no such file beside it")
        s.words = words(s.dir / p["words"]) if p.get("words") else []
        s.src = M.conform(s.dir / p["source"], s.work, o["fps"], s.enc) if p.get("source") else None
        s.cut = s.read(p["cut"]) if p.get("cut") else {"segments": [dict(src_frame0=0, src_frame1=count(s.src), at=0)]} if s.src else None
        if s.cut and abs(float(M.rate(s.cut.get("fps", o["fps"]))) - s.fps) > .01:
            die(f"the cut list counts {s.cut['fps']} pictures a second, the style wants {o['fps']}: run plan again with this style")
        s.shots = sorted(p["shots"], key=lambda q: q["from"])
        for i, q in enumerate(s.shots):
            q["a"], q["b"] = s.f(q["from"]), s.f(q["to"])
            q.setdefault("n", i + 1)
            q.setdefault("name", q["kind"])
            if q["kind"] not in KINDS:
                die(f"shot {q['n']}: kind {q['kind']}? It is one of {', '.join(KINDS)}")
            if q["b"] <= q["a"] or q["a"] != (s.shots[i - 1]["b"] if i else 0):
                die(f"shot {q['n']} goes from picture {q['a']} to {q['b']}, it must start at {s.shots[i - 1]['b'] if i else 0}: from / to must meet")
        s.n = s.shots[-1]["b"]
        s.natural = s.style["natural"]
        s.finish = Finish(s.style, s.size)
        s.matte, s.plate, s.auto, s._heads, s.lights = None, None, None, {}, {}
        s.shotsfiles()

    def read(s, name):
        try:
            return json.loads((s.dir / name).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            die(f"{s.dir / name}: {e.strerror if isinstance(e, OSError) else e}")

    def f(s, t):
        return round(t * s.fps)

    # ---- files: a clip, a picture, or a scene of a HyperFrames project
    def file_of(s, d, seconds=None):
        if d.get("scene"):
            project, _, name = str(d["scene"]).rpartition("@")
            pr = s.dir / project
            html = next((h for h in (pr / "compositions" / f"{name}.html", pr / f"{name}.html") if h.exists()), None)
            if not project or not html:
                die(f"scene {d['scene']}: say PROJECT@ID; there is no compositions/{name}.html in {pr}")
            k = hashlib.md5(html.read_bytes() + f"{html}{seconds}{d.get('skip', 0)}{s.fps}".encode()).hexdigest()[:10]
            g = s.work / "scenes" / f"{name}_{k}" / "clip.mp4"
            return g, (pr, f"{name}:{d.get('skip', 0)}:{round(seconds, 3)}={g.parent}")
        return (s.dir / d["file"] if d.get("file") else None), None

    def shotsfiles(s):
        """every file a shot needs, and the scenes that still have to be filmed"""
        s.todo = {}
        for q in s.shots:
            q["cards"] = [q["cards"]] if isinstance(q.get("cards"), dict) else q.get("cards") or []
            need, whole = [], q["to"] - q["from"]
            for d, long in [(q, whole)] + [(c, c.get("out", q["to"]) - c.get("in", q["from"])) for c in q["cards"]] + [(c, whole) for c in q.get("parts") or []] + [(c, c["to"] - c["from"]) for c in q.get("insert") or []]:
                f, scene = s.file_of(d, long)
                d["_f"] = f
                need += [f] if f else []
                if scene:
                    s.todo.setdefault(q["n"], []).append((*scene, f))
            q["_need"] = need

    def scenes(s, shots, force=False):
        """films the scenes these shots use, with the camera of the kit"""
        by = {}
        for q in shots:
            for pr, spec, f in s.todo.get(q["n"], []):
                if force or not f.exists():
                    by.setdefault(pr, {})[f] = spec
        for pr, x in by.items():
            for f in x:
                f.parent.mkdir(parents=True, exist_ok=True)
            print(f"{len(x)} scene{'s' * (len(x) > 1)} of {pr.name}", flush=True)
            if sh([sys.executable, "-X", "utf8", str(HERE / "look.py"), "clip", str(pr), *x.values(), "--fps", f"{s.fps:.5g}"]).returncode or not all(f.exists() for f in x):
                die(f"look.py could not film a scene of {pr}")
            for f in x:
                M._P.pop(str(f), None)

    # ---- the cut
    def spans(s, a, b):
        """[film picture, take picture, count] of a stretch, one entry a piece of the take"""
        o = []
        for c in s.cut["segments"] if s.cut else []:
            x, y = max(a, c["at"]), min(b, c["at"] + c["src_frame1"] - c["src_frame0"])
            if y > x:
                o.append((x, c["src_frame0"] + x - c["at"], y - x))
        if not o:
            die(f"pictures {a}-{b}: the cut list has nothing of the take there")
        if o[0][0] > a or any(o[i][0] + o[i][2] != o[i + 1][0] for i in range(len(o) - 1)):
            die(f"pictures {a}-{b}: a hole in the cut list")
        return o

    def key(s, q):
        """what a shot is made of: when nothing of it changed it is not made again"""
        files = [f for f in q["_need"]] + [s.style.path(x) for x in re.findall(r'"(?:font|icon)": "([^"]+)"', json.dumps(s.style.d)) if x not in ("play", "bell")]
        st = [(str(f), f.stat().st_size, int(f.stat().st_mtime)) if f.exists() else (str(f), 0) for f in files]
        me = q["kind"] == "person" or q.get("window")
        plain = json.dumps({k: v for k, v in q.items() if k != "says"}, sort_keys=True, default=str)
        text = [w for w in s.words if q["from"] - 5 < w["t0"] < q["to"] + 5] if s.style["caption"]["when"] == "always" or q.get("captions") else 0
        return hashlib.md5(json.dumps([plain, st, CODE, s.style.d, s.enc[0], [str(s.src), s.p.get("head"), s.spans(q["a"], q["b"])] if me else 0, text], sort_keys=True).encode()).hexdigest()[:16]

    # ---- one shot
    def painter(s, q, only=None):
        """-> draw(film picture) = the picture, 0-255; must be asked in order"""
        k = q["kind"]
        stay = {k: q[k] for k in ("cards", "stage", "into") if q.get(k)}
        if k == "person":
            base = s.finished(k, s.person(q, only=only), s.size)
        else:
            if stay.get("stage") or stay.get("into"):
                die(f"shot {q['n']}: stage and into belong to a shot of the person")
            x, y, w, h = q.get("area") or (0, 0, 1, 1)
            x, y, w, h = round(x * s.W), round(y * s.H), round(w * s.W), round(h * s.H)
            inner = s.finished(k, (s.clips if k == "clip" else s.effect)(q, (w, h)), (w, h))          # before the person comes: grain and vignette never touch them
            if (x, y, w, h) == (0, 0, s.W, s.H):
                base = inner
            else:
                ground = np.uint8(np.float32(rgb(s.style["output"]["ground"])[0]) * 255 + .5)

                def base(f):
                    o = np.empty((s.H, s.W, 3), np.uint8)
                    o[:] = ground
                    g, X, Y = inner(f), max(0, x), max(0, y)
                    r = o[Y:y + h, X:x + w]
                    r[...] = g[Y - y:Y - y + r.shape[0], X - x:X - x + r.shape[1]]
                    return o
            base = s.windowed(q, base, only) if q.get("window") else base
            base = s.beside(q, base) if q["cards"] else base
        inserts = [(s.f(i["from"]), s.f(i["to"]), s.finished("clip", s.clips(dict(i, a=s.f(i["from"]), b=s.f(i["to"]), n=q["n"], name=q["name"], kind="clip"), s.size), s.size)) for i in q.get("insert") or []]
        signs = s.signs(q)

        def draw(f):
            g = next((g for a, b, g in inserts if a <= f < b), None)
            o, t = (g or base)(f), f / s.fps + 1e-6
            live = [c for c in signs if c.a <= t < c.b]
            if live:
                o = o.copy()
                for c in live:
                    c.draw(o, t)
            return o
        return draw

    def finished(s, kind, draw, size):
        """with the grain, glow and vignette of the style, where the style wants them"""
        F = Finish(s.style, size) if kind in s.style["finish"]["on"] else None
        return (lambda f: F.draw(draw(f), f)) if F else draw

    def running(s, q):
        """the running captions of a shot: the values it changes, None = it has none"""
        c, said = s.style["caption"], q.get("captions")
        return (said or {}) if c["when"] == "always" and (isinstance(said, dict) or said is None and q["kind"] in c["over"]) else None

    def signs(s, q):
        """captions and subscribe sign of a shot"""
        c, C = s.style["caption"], []
        said = q.get("captions")
        font = s.style.path(c["font"]) if c["font"] else None
        own = s.running(q)
        if own is not None:
            if s.auto is None:
                s.auto = pages(s.words, c, s.size, font)
                bad = missing("".join(Captions.write(w["w"], c) for w in s.words), font)
                bad and print(f"   the caption font has no {' '.join(bad)}: another font is needed for these words", flush=True)
            i = s.shots.index(q)
            here = [0 if s.running(z) == own else .2 for z in (s.shots[max(0, i - 1)], s.shots[min(len(s.shots) - 1, i + 1)])]      # where the text changes its place with the shot, no scrap of it flashes there
            said = [{**own, **p} for p in s.auto if p["to"] > q["from"] + (here[0] if p["from"] < q["from"] else 0) and p["from"] < q["to"] - (here[1] if p["to"] > q["to"] else 0)]
        elif c["when"] == "never" or isinstance(said, dict):
            said = []
        for x in said or []:
            d = s.style.part("caption", {k: v for k, v in x.items() if v is not None})
            f = s.style.path(d["font"]) if d["font"] else None
            if x.get("text") and said is q.get("captions") and missing(x["text"], f):
                print(f"   shot {q['n']}: the caption font has no {' '.join(missing(x['text'], f))}", flush=True)
            C.append(Captions(d, s.words, s.size, f))
            if C[-1].over:
                print(f"   shot {q['n']}: \"{' '.join(C[-1].over)}\" is larger than the picture: smaller size, or fewer words a line", flush=True)
        P = q.get("pill")
        for x in [P] if isinstance(P, dict) else P or []:
            if not s.style["pill"]:
                print(f"   shot {q['n']}: the style has no subscribe sign (creator.json, pill: null), the one of the plan is left out", flush=True)
                continue
            C.append(Pill(s.style.part("pill", x), s.size, s.style.path, 1 / s.fps))
        return C

    def cards(s, q):
        out = []
        for c in q["cards"]:
            x = Card(s.style.part("card", c), q, s.size, s.work, c["_f"], 1 / s.fps)
            x.ok or print(f"   shot {q['n']}: {c.get('file') or c.get('scene')} is not there yet, the shot is made without it", flush=True)
            out.append(x)
        return out

    def beside(s, q, base):
        C = s.cards(q)

        def draw(f):
            o = base(f).copy()
            for c in C:
                o = c.draw(o, f / s.fps, np.eye(3))
            return o
        return draw

    def windowed(s, q, base, only):
        """the person goes on in a small window over the graphic"""
        w = s.style.part("window", q["window"])
        W, H = round(w["w"] * s.W), round(w["h"] * s.H)
        fr = Frame(W, H, w, w["radius"])
        g = s.person(q, (W, H), {"face": w["face"], "eyes": w["eyes"]}, only, False)
        x, y = w["at"][0] * s.W, w["at"][1] * s.H
        way = Way(w["enter"], w["enter_time"], "cut", 0, w.get("in", q["from"]), w.get("out", q["to"]) + 1e-6, (x, y, W, H), s.size, 1 / s.fps)

        def draw(f):
            t = f / s.fps + 1e-6
            face, (a, dx, dy, k, go) = g(f), way.at(t)
            if a <= 0:
                return base(f)
            o = base(f).copy()
            fr.lay(o, face, x + dx, y + dy, k, a, go)
            return o
        return draw

    # ---- the person
    def head(s, a, n, q):
        """the face in one piece of the take: the middle of several looks. The camera never follows the head"""
        box = q.get("head") or s.p.get("head")
        if box:
            p = probe(s.src)
            x, y, w, h = box[0] * p["w"], box[1] * p["h"], box[2] * p["w"], box[3] * p["h"]
            return dict(x=x, y=y, w=w, h=h, ex=x + w / 2, ey=y + h * .42)
        if (a, n) not in s._heads:
            F = []
            for j in np.linspace(a + 1, max(a + 1, a + n - 2), min(7, max(2, n // 12))).astype(int):
                R = Reader(s.src, min(int(j), a + n - 1))
                g = R.read()
                R.close()
                v = faces(g) if g is not None else None
                v and F.append(v)
            s._heads[a, n] = {k: float(np.median([v[k] for v in F])) for k in F[0]} if F else None
        return s._heads[a, n]

    def masks(s):
        import creator_mask as K
        if s.matte is None:
            s.matte = K.Matte(s.src, s.work, s.style)
        return K

    def needs_mask(s, q):
        return not s.natural and (q["kind"] == "person" or q.get("window")) or q["kind"] == "person" and (q.get("stage") or any(s.style.part("card", c)["behind"] for c in q["cards"]))

    def person(s, q, size=None, frame=None, only=None, main=True):
        """main = the shot itself, with its cards; else the small window"""
        W, H = size or s.size
        sp = s.spans(q["a"], q["b"])
        cards = s.cards(q) if main else []
        stage = Stage(q["stage"].get("in", q["from"]) if isinstance(q["stage"], dict) else q["from"], s.style.part("stage", q["stage"] if isinstance(q["stage"], dict) else {}), (W, H)) if main and q.get("stage") else None
        behind = [c for c in cards if c.d["behind"] or stage]
        front = [c for c in cards if c not in behind]
        light = cut = K = None
        if not s.natural or behind or stage:
            K = s.masks()
            cut = True
            for x, a, n in sp:
                if only is None:
                    s.matte.need(a, a + n)
                elif x <= only < x + n:
                    s.matte.need(max(a, a + only - x - 5), a + only - x + 1)
            if s.plate is None and s.p.get("plate", True):
                s.plate = K.Plate(s.src, s.matte, sorted((a, a + n) for z in s.shots if s.needs_mask(z) for _, a, n in s.spans(z["a"], z["b"])))
            if not s.natural:
                light = K.Light(s.style.part("light", q.get("light") or {}), (probe(s.src)["w"], probe(s.src)["h"]), (W, H))
        fr = deep(s.style["frame"], frame if frame else q.get("frame"))
        T = [s.head(a, n, q) for _, a, n in sp]
        if None in T:
            T = [t or next((x for x in T if x), None) for t in T]
            if T[0] is None:
                print(f"   shot {q['n']}: no face was found: the take is shown as it was filmed. \"head\": [x, y, w, h] in the plan says where it is", flush=True)
        sw, sh_ = probe(s.src)["w"], probe(s.src)["h"]
        cover = max(W / sw, H / sh_)
        punch, into, warned = sorted(q.get("punch") or []), q.get("into") if main else None, set()
        push = q.get("push", fr["push"]) if main else 0
        drift = next((c for c in cards if c.d["drift"]), None)

        def aim(m):
            """where the eyes stand in the picture: as measured, else where they are in the take, else (another shape of picture) in the middle"""
            x = fr["eyes"][0] * W if fr["eyes"] else m["ex"] * cover if sw * cover <= W * 1.02 else W * .5
            y = fr["eyes"][1] * H if fr["eyes"] else m["ey"] * cover if sh_ * cover <= H * 1.02 else H * .38
            return x, y

        def base(i, t):
            m, z = T[i], q.get("size", 1.) if main else 1.
            for a, v in punch if main else []:
                z = v if t >= a - 1e-4 else z
            if m is None:
                k = cover * max(1, z)
                return k, (W - sw * k) / 2, (H - sh_ * k) / 2, None
            k = max((fr["face"] * H / m["h"] if fr["face"] else cover) * z, cover)
            ax, ay = aim(m)
            x, y = ax - m["ex"] * k, ay - m["ey"] * k
            x2, y2 = min(0, max(W - sw * k, x)), min(0, max(H - sh_ * k, y))
            if (abs(x2 - x) > 3 or abs(y2 - y) > 3) and i not in warned:
                warned.add(i)
                fr["eyes"] and print(f"   shot {q['n']}: the take ends there, the framing moves by {x2 - x:.0f}, {y2 - y:.0f} pixels", flush=True)
            return k, x2, y2, dict(ex=m["ex"] * k + x2, ey=m["ey"] * k + y2, w=m["w"] * k)
        ax, ay = aim(T[0]) if T[0] else (W / 2, H / 2)

        def camera(t):
            """the slow push (locked = 0), the drift towards a card, and the way into it"""
            z = 1 + push / 100 * (t - q["from"])
            C = np.float64([[z, 0, ax * (1 - z)], [0, z, (ay + .06 * H) * (1 - z)], [0, 0, 1]])
            if drift:
                z = 1 + drift.d["drift"] / 100 * max(0, t - q["from"])
                C = C @ np.float64([[z, 0, drift.at[0] * W * (1 - z)], [0, z, drift.at[1] * H * (1 - z)], [0, 0, 1]])
            if into and t > into["at"]:
                u = (t - into["at"]) / max(.1, q["to"] - into["at"])
                e = u ** 2.4 / (u ** 2.4 + (1 - u) ** 1.5) if u < 1 else 1.
                z = math.exp(math.log(into.get("scale", 2.4)) * e)
                px, py = (v * w for v, w in zip(into.get("to") or cards[0].at, (W, H)))
                gx, gy = px + (W * .5 - px) * e, py + (H * into.get("y", .5) - py) * e
                C = np.float64([[z, 0, gx - px * z], [0, z, gy - py * z], [0, 0, 1]]) @ C
            return C
        st = dict(i=-1, R=None)

        def grab(f):
            i = next((j for j, (x, a, n) in enumerate(sp) if x <= f < x + n), None)
            if i is None:
                return st["last"] if "last" in st else grab(sp[-1][0] + sp[-1][2] - 1)          # the tail after the last word: the last picture stays
            x, a, n = sp[i]
            if st["i"] != i or st["at"] != f:
                st["R"] and st["R"].close()
                st.update(R=Reader(s.src, a + f - x), i=i, at=f)
            g = st["R"].read()
            st["at"] = f + 1
            if g is None:
                die(f"the take ends before picture {a + f - x}")
            st["last"] = (i, g, s.matte.get(a + f - x) if cut else None)
            return st["last"]
        skins = {}

        def skin(g, i):
            if i not in skins:
                x, y, w = (T[i][k] for k in ("ex", "ey", "w"))
                skins[i] = np.median(g[int(y + .15 * w):int(y + .45 * w), int(x - .35 * w):int(x + .35 * w)].reshape(-1, 3), 0)
            return skins[i]

        def once(t, i, g, m):
            k, x, y, face = base(i, t)
            C = camera(t)
            A = (C @ np.float64([[k, 0, x], [0, k, y], [0, 0, 1]]))[:2]
            p = min(1., k * 1.2)
            if p < .92:                                      # a large take (4K): made smaller first, so that no fine detail flickers
                g2 = cv2.resize(g, (round(sw * p), round(sh_ * p)), interpolation=cv2.INTER_AREA)
                p, py = g2.shape[1] / sw, g2.shape[0] / sh_
                B = np.float64([[A[0, 0] / p, 0, A[0, 2] + A[0, 0] * (.5 / p - .5)], [0, A[1, 1] / py, A[1, 2] + A[1, 1] * (.5 / py - .5)]])
            else:
                g2, B = g, A
            if not cut:
                still = abs(B[0, 0] - 1) < 1e-9 and abs(B[0, 2] - round(B[0, 2])) < 1e-6 and abs(B[1, 2] - round(B[1, 2])) < 1e-6
                o = cv2.warpAffine(g2, B, (W, H), flags=cv2.INTER_NEAREST if still else cv2.INTER_LANCZOS4 if B[0, 0] > 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            else:
                z = C[0, 0]
                face = face and dict(ex=face["ex"] * z + C[0, 2], ey=face["ey"] * z + C[1, 2], w=face["w"] * z)

                def layers(o):
                    if stage:
                        if not (into and t > into["at"]):
                            o = stage.room(o, t)
                        else:
                            warp = lambda v: cv2.warpAffine(v, C[:2], (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
                            o = o * (1 - warp((stage.below * stage.opaque).astype(np.float32)))[..., None] + warp(stage.room(np.zeros((H, W, 3), np.float32), t))
                    for c in behind:
                        o = c.draw(o, t, C)
                    return o
                o = K.compose(g, m, A, (W, H), face, skin(g, i) if T[i] else None, s.plate or None, light, layers, lambda al: stage.on_person(al, t) if stage else None)
            for c in front:
                o = c.draw(o, t, C)
            return o

        def done(o, f, edge=1.):
            return light.finish(o, f, edge) if light else o if o.dtype == np.uint8 else np.uint8(np.clip(o * 255 + .5, 0, 255))

        def draw(f):
            i, g, m = grab(f)
            t = f / s.fps
            o = once(t, i, g, m)
            if into and t > into["at"] - 1e-6:               # true motion blur: the finished picture along the way of the camera while the shutter is open
                o = o.astype(np.float32) / (255 if o.dtype == np.uint8 else 1)
                C, half = np.linalg.inv(camera(t)), .3 / s.fps
                w = [camera(t + d) @ C for d in (-half, half)]
                far = max(np.hypot(*((w[0] - w[1]) @ np.float64([x, y, 1]))[:2]) for x in (0, W) for y in (0, H))
                N = int(min(48, max(1, far / 3)))
                if N > 2:
                    o = sum(cv2.warpAffine(o, (camera(t + (j / (N - 1) * 2 - 1) * half) @ C)[:2], (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for j in range(N)) / N
                return done(o, f, 1 - .8 * ss(t, into["at"], q["to"]))
            return done(o, f)
        return draw

    # ---- footage and effects
    def clips(s, q, size):
        W, H = size
        parts, a, P = q.get("parts") or [q], q["a"], []
        for i, c in enumerate(parts):
            b = s.f(c["to"]) if i < len(parts) - 1 else q["b"]
            P.append((a, b, {**{k: q[k] for k in ("zoom", "centre", "scale", "speed", "grade") if k in q}, **c}))
            a = b
        zoom, open_ = s.style["clip"]["zoom"], {}

        def draw(f):
            i = next(j for j, (x, y, _) in enumerate(P) if x <= f < y)
            x, y, c = P[i]
            F = c.get("_f") or (s.file_of(c, (y - x) / s.fps)[0])
            if not F or not F.exists() or not probe(F, True):
                return s.note(dict(q, name=c.get("file") or c.get("scene") or "?"), "waiting for this clip", size)
            if i not in open_:
                for R, _ in open_.values():
                    R.close()
                open_.clear()
                p = probe(F)
                fps = p["fps"] or 30
                left = (p["dur"] - c.get("in", 0)) * fps
                one = c.get("speed") is None and .73 < fps / s.fps < 1.04 and left >= y - x - 1       # nearly the film's rate: picture by picture, so none is doubled
                open_[i] = Frames(F), 1. if one else fps / s.fps * (c.get("speed") or 1)
                if left / open_[i][1] < y - x - 1:
                    print(f"   shot {q['n']}: {F.name} is too short, its last picture stays", flush=True)
            R, rate = open_[i]
            g = R.get(round(c.get("in", 0) * (probe(F)["fps"] or 30)) + int((f - x) * rate + 1e-6))
            h, w = g.shape[:2]
            k = max(W / w, H / h) * c.get("scale", 1.) * (1 + c.get("zoom", zoom) / 100 * (f - x) / s.fps)
            cx, cy = c.get("centre", [.5, .5])
            X, Y = min(0, max(W - w * k, W / 2 - cx * w * k)), min(0, max(H - h * k, H / 2 - cy * h * k))
            if (w, h) == (W, H) and abs(k - 1) < 1e-9:
                o = g
            else:
                o = cv2.warpAffine(g if k > .7 else cv2.GaussianBlur(g, (0, 0), .4 / k), np.float64([[k, 0, X], [0, k, Y]]), (W, H), flags=cv2.INTER_LANCZOS4 if k > 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            return s.finish.grade(o) if c.get("grade", True) else o
        return draw

    def effect(s, q, size):
        F, (W, H) = q["_f"], size
        what = q.get("file") or q.get("scene")
        if not F or not F.exists() or not probe(F, True):
            return lambda f: s.note(q, f"waiting for {what}" if not F or not F.exists() else f"{what} is not finished yet", size)
        p, n = probe(F), q["b"] - q["a"]
        fps = p["fps"] or 30
        rate, off = 1. if abs(fps / s.fps - 1) < .002 else fps / s.fps, 0 if q.get("scene") else round(q.get("skip", 0) * fps)
        have = 1e9 if not p["n"] and p["dur"] > 9e4 else (count(F) - off) / rate
        if have < n - .5:
            print(f"   shot {q['n']}: {what} has {have:.0f} pictures, {n} are needed: the last one stays for {n - have:.0f}", flush=True)
        elif n + 1 < have < 1e9:
            print(f"   shot {q['n']}: {what} has {have:.0f} pictures, only {n} are shown", flush=True)
        same = abs(p["w"] / p["h"] / (W / H) - 1) < .02
        fit = q.get("fit", "cover" if same else "contain")
        k = (max if fit == "cover" else min)(W / p["w"], H / p["h"])
        w, h = (W, H) if same else (round(p["w"] * k), round(p["h"] * k))
        if not same and fit == "contain" and not q.get("fit"):
            print(f"   shot {q['n']}: {what} is {p['w']}x{p['h']}, its place {W}x{H}: shown whole. fit \"cover\" cuts it, a scene written for this shape is better", flush=True)
        R, ground = Frames(F, size=(w, h)), np.uint8(np.float32(rgb(s.style["output"]["ground"])[0]) * 255 + .5)

        def draw(f):
            g = R.get(off + int((f - q["a"]) * rate + 1e-6))
            if (w, h) == (W, H):
                return g
            o = np.empty((H, W, 3), np.uint8)
            o[:] = ground
            x, y = (W - w) // 2, (H - h) // 2
            X, Y, X1, Y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
            o[Y:Y1, X:X1] = g[Y - y:Y1 - y, X - x:X1 - x]
            return o
        return draw

    def note(s, q, text, size):
        """a place that still waits for its file"""
        W, H = size
        o, u = np.full((H, W, 3), 20 / 255, np.float32), min(W, H) / 1080
        for t, px, w, y in ((f"{q['n']:02d}", 260, 700, .53), (str(q["name"]), 44, 500, .64), (text, 34, 500, .70)):
            g = letters(t or " ", None, px * u, w)
            put(o, g["m"], W / 2 - g["w"] / 2 - g["ox"] / 2, H * y - g["base"] / 2, (.6, .57, .55), 1)
        return np.uint8(o * 255)

    # ---- the film
    def shot_file(s, q):
        return s.work / "shots" / f"{q['n']:02d}_{re.sub(r'[^A-Za-z0-9_-]+', '_', str(q['name']))}_{s.key(q)}.mp4"

    def render(s, q, force=False):
        f = s.shot_file(q)
        if f.exists() and not force:
            return f, 0.
        t0 = time.time()
        print(f"shot {q['n']} {q['name']}: {q['b'] - q['a']} pictures", flush=True)
        d, w = s.painter(q), Writer(f, s.size, s.fps, s.enc)
        for i in range(q["a"], q["b"]):
            w.write(np.ascontiguousarray(d(i)))
        w.close()
        for o in f.parent.glob(f"{q['n']:02d}_*.mp4"):
            if o != f:
                o.unlink()
        return f, time.time() - t0

    def ready(s, shots):
        """what is missing is said before the first picture is made"""
        need = [str(q["n"]) for q in shots if s.needs_mask(q) and s.masks() and any(s.matte.missing(a, a + n) for _, a, n in s.spans(q["a"], q["b"]))]
        if need:
            import creator_mask as K
            if not K.model(s.style):
                die(K.help(f"shot {', '.join(need)}"))

    def build(s, only=None, force=False):
        t0, files, made = time.time(), [], []
        with priority.slot("vsr-creator"):                   # one film at a time on this computer
            shots = [q for q in s.shots if not only or q["n"] in only]
            s.ready(shots)
            s.scenes(shots, force)
            for q in s.shots:
                if q not in shots:
                    f, old = s.shot_file(q), sorted((s.work / "shots").glob(f"{q['n']:02d}_*.mp4"), key=lambda x: x.stat().st_mtime)
                    old = [x for x in old if probe(x, True) and (probe(x)["w"], probe(x)["h"]) == s.size and count(x) == q["b"] - q["a"]]
                    if f.exists() or old:
                        files.append(f if f.exists() else old[-1])
                        continue
                    s.ready([q])
                    s.scenes([q])
                f, d = s.render(q, force and q in shots)
                files.append(f)
                d and made.append(f"{q['n']} ({d:.0f} s)")
        join = s.work / "join.txt"
        join.write_text("".join("file '" + f.as_posix().replace("'", "'\\''") + "'\n" for f in files), encoding="utf-8")
        out = s.dir / s.p.get("out", "film_picture.mp4")
        tmp = out.with_suffix(".part.mp4")
        if sh(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", join, "-c", "copy", *M.tags(s.fps)[-2:], "-movflags", "+faststart", tmp]).returncode:
            die("the shots could not be joined")
        os.replace(tmp, out)
        n = int(sh(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", out], stdout=subprocess.PIPE).stdout.decode().strip().split(",")[0])
        print(f"{out}: {n} pictures ({'as planned' if n == s.n else f'PLAN SAYS {s.n}'}), {s.W}x{s.H}, {s.fps:g} a second, {s.enc[0]}, {time.time() - t0:.0f} s, made again: {', '.join(made) or 'nothing'}")
        if s.src:
            print("the take has no sound: no voice track" if M.silent(s.src) else s.voice())
        return 0 if n == s.n else 1

    def voice(s, sr=48000, fade=.008):
        """the voice cut like the picture; 8 ms fade on both sides of every cut, so no click"""
        x = M.sound(s.src, sr, 2)
        N, k = round(s.n * sr / s.fps), round(fade * sr)
        y, up = np.zeros((N, 2), np.float32), (.5 - .5 * np.cos(np.linspace(0, np.pi, k)))[:, None].astype(np.float32)
        for c in s.cut["segments"]:
            a, b, p = (round(c[i] * sr / s.fps) for i in ("src_frame0", "src_frame1", "at"))
            g = x[a:b].copy() * 10 ** (c.get("gain_db", 0) / 20)
            if len(g) > 2 * k:
                g[:k] *= up
                g[-k:] *= up[::-1]
            g = g[:max(0, N - p)]
            y[p:p + len(g)] += g
        f = s.dir / s.p.get("voice", "voice.wav")
        with wave.open(str(f), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(np.int16(np.clip(y, -1, 1) * 32767).tobytes())
        return f"{f}: {N / sr:.3f} s, peak {M.db(y):.1f} dB"

    def still(s, ts, tag=""):
        o = s.work / "stills"
        o.mkdir(exist_ok=True)
        for t in ts:
            f = min(s.n - 1, s.f(t))
            q = next(q for q in s.shots if q["a"] <= f < q["b"])
            s.ready([q]) if s.needs_mask(q) else None
            s.scenes([q])
            p = o / f"{tag or 'still'}_{t:06.2f}.png"
            M.imwrite(p, s.painter(q, f)(f))
            print(p, f"(shot {q['n']})")

    def check(s):
        rows, bad = [], 0
        for q in s.shots:
            f = s.shot_file(q)
            if not f.exists():
                print(f"shot {q['n']}: not built")
                continue
            n, g = q["b"] - q["a"], []
            for i in (0, n // 2, n - 1):
                R = Reader(f, i)
                g.append(cv2.resize(R.read(), (round(360 * s.W / s.H), 360), interpolation=cv2.INTER_AREA))
                R.close()
            p, note = np.hstack(g), ""
            cv2.putText(p, f"{q['n']} {q['kind']}  first / middle / last", (8, 20), 0, .55, (0, 230, 255), 1, cv2.LINE_AA)
            rows.append(p)
            if q["kind"] == "person":                        # anything in the take that is not the room and not the person: old titles, pictures, flashes
                for x, a, m in s.spans(q["a"], q["b"]):
                    def small():
                        R = Reader(s.src, a, size=(320, 180))
                        for _ in range(m):
                            yield R.read().astype(np.int16)
                        R.close()
                    room, w, r = np.median([v for j, v in enumerate(small()) if j % max(1, m // 40) == 0], 0), s.around(q, a, m), []          # how the room is, then every picture against it
                    for j, v in enumerate(small()):
                        k = w(j)
                        r.append(((np.abs(v - room).max(2) > 22) & k).sum() / max(1, k.sum()))
                    r = np.array(r)
                    hide = [(s.f(i["from"]), s.f(i["to"])) for i in q.get("insert") or []]
                    odd = [int(j) for j in np.where(r > .012)[0] if not any(b0 <= x + j < b1 for b0, b1 in hide)]
                    if odd:
                        bad += 1
                        note += f"  LOOK: the room changes in {len(odd)} pictures (film {(x + odd[0]) / s.fps:.2f}-{(x + odd[-1]) / s.fps:.2f} s, take {a + odd[0]}-{a + odd[-1]}): something burnt in, or a hand?"
            print(f"shot {q['n']:>2} {q['kind']:<6} {q['a'] / s.fps:6.2f}-{q['b'] / s.fps:6.2f} s  {n} pictures{note}")
        if rows:
            o = s.work / "check.jpg"
            M.imwrite(o, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
            print(o, f"{bad} places to look at" if bad else "nothing burnt in the shots of the person")
        return bad

    def around(s, q, a, m):
        """where the room is in every picture: beside the mask when there is one, else outside a wide zone round the person"""
        s.masks()
        if not s.matte.missing(a, a + m):
            return lambda j: cv2.dilate(cv2.resize(s.matte.get(a + j), (320, 180), interpolation=cv2.INTER_AREA), np.ones((13, 13), np.uint8)) < 8
        w, h, p = np.ones((180, 320), bool), s.head(a, m, q), probe(s.src)
        if h:
            kx, ky = 320 / p["w"], 180 / p["h"]
            top = max(0, int((h["y"] - .7 * h["h"]) * ky))
            w[top:int((h["y"] + 1.1 * h["h"]) * ky), max(0, int((h["ex"] - 1.6 * h["w"]) * kx)):int((h["ex"] + 1.6 * h["w"]) * kx)] = False
            w[int((h["y"] + 1.1 * h["h"]) * ky):, max(0, int((h["ex"] - 3.2 * h["w"]) * kx)):int((h["ex"] + 3.2 * h["w"]) * kx)] = False
        return lambda j: w


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = p.add_subparsers(dest="cmd", required=True)
    x = q.add_parser("init")
    x.add_argument("style")
    x.add_argument("--size", help="1080x1920")
    x.add_argument("--fps", type=float)
    x = q.add_parser("measure")
    x.add_argument("film")
    x.add_argument("--like", type=float, help="second at which the person is seen in the right room: other people in the film are left out")
    x.add_argument("--start", type=float, default=0)
    x.add_argument("--end", type=float)
    x.add_argument("--every", type=float, default=.25, help="seconds between two looks")
    x.add_argument("--out", help="json file for the values")
    x = q.add_parser("plan")
    x.add_argument("--source", required=True)
    x.add_argument("--out", required=True)
    x.add_argument("--style")
    x.add_argument("--words", help="words.json with w, start, end; else whisper listens")
    x.add_argument("--lang")
    x.add_argument("--model", default="small", help="whisper model")
    x.add_argument("--pause", type=float, help="longer pauses are shortened (default: the style's)")
    x.add_argument("--lead", type=float)
    x.add_argument("--breath", type=float, help="what stays after a sentence")
    x.add_argument("--force", action="store_true")
    for n in ("build", "still", "check", "voice"):
        x = q.add_parser(n)
        x.add_argument("plan")
        if n == "build":
            x.add_argument("--only")
            x.add_argument("--force", action="store_true")
            x.add_argument("--encoder", choices=("auto", "nvenc", "videotoolbox", "x264"))
        if n == "still":
            x.add_argument("times")
            x.add_argument("--tag", default="")
    x = q.add_parser("look")
    x.add_argument("--ref", required=True)
    x.add_argument("--source", required=True)
    x.add_argument("--out", required=True)
    x.add_argument("--style")
    a = p.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8", errors="replace")
    priority.apply()
    host.creator(a.cmd)
    if a.cmd == "init":
        f = init(a.style, [int(v) for v in a.size.lower().split("x")] if a.size else None, (int(a.fps) if a.fps == int(a.fps) else a.fps) if a.fps else None)
        print(f"{f}: plain values, a note beside each. Measure the channel (references/creator.md, 1), fill in, then `still`")
    elif a.cmd == "measure":
        measure(a)
    elif a.cmd == "plan":
        st = Style(a.style)
        plan(a, st, lambda out: os.path.relpath(st.file, out).replace("\\", "/") if st.file.drive == out.drive else st.file.as_posix())
    elif a.cmd == "look":
        look(a, Style(a.style))
    elif a.cmd == "build":
        return Film(a.plan, a.encoder).build([int(v) for v in a.only.split(",")] if a.only else None, a.force)
    elif a.cmd == "still":
        Film(a.plan).still([float(v) for v in a.times.split(",")], a.tag)
    elif a.cmd == "voice":
        print(Film(a.plan).voice())
    else:
        Film(a.plan).check()


if __name__ == "__main__":
    sys.exit(main())
