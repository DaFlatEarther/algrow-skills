"""film.py - the few helpers every scene file of a film needs. The lead copies the three programs of this folder (film.py, drafts.py, go.py) once to shots/, after build/timeline.json is final.

    python shots/film.py tables 12 [a e [1]]  one page per writer: build/tables/w1.md ... with the scenes, their words, the material found for them and the calls of their devices, AND shots/w1.py ...
                                              with a draft of every scene. `a e` = only the parts whose ids start with a to e, `1` = number of the first writer: the first tables while the end is being planned
    python shots/film.py draft w6             drafts again with the material that came since (changed scenes are never touched)
    python shots/film.py go w6 [d04 d05] [--ok d06] [--hold d07]   makes what changed, its records, the stills look/w6.jpg, and names what is late, used twice, empty, gone too soon or wrong in the sounds: one call for
                                              all of it, 80 s at most. A changed scene counts as accepted and is filmed; --ok: this draft is good as it is; --hold: not for the camera yet
    python shots/film.py go w6 --cut "d05 clip_d05 = VIDEO 171-177 : seen" ...   cuts clips first, then the same      go w6 --done   hands the scenes over and brings what the reviewers found
                                              go w6 --fixed d05   the MUST lines on d05 are repaired: they stay until the writer says so (or the lead: review --fixed d05)
    python shots/film.py review next          for a reviewer: the next 4 to 6 accepted scenes, their page and their sheets, without the camera. `review` alone: who has what, which findings are open
    python shots/film.py review 0 200         the filmed stretch, for what only shows in motion
    python shots/film.py clips w6 | card      the clips of the drafts as strips | every device of the kit in build/card.md
In shots/wX.py:
    from film import *                        # B (the Book), the kit's common.py (typed, page, card ...), layer, vid, and:
    from d07 import post_card                 # any device of the kit
    @scene                                    # python shots/wX.py  makes all scenes of the file, python shots/wX.py s014 s015  only these
    def s014(i): post_card(B, i, *F(i), "the words", at=W(i, "announced") - .1, **M(i, arrive="dissolve"))

    F(i) = (a, b) frames     D(i) = seconds     W(i, "two words"[, end=True][, after=1.9]) = second inside the shot at which they are said     DONE(i) = second by which all is complete
    M(i, **more) = the meta of the shot (line, type, role, subject, world from the plan)
    plain(i, "clip", clip_in=.5, push=1.5) = full-frame footage with a slow push (% a second, minus = pull); several clips: plain(i, [("a", .5, 0), ("b", .3, 1.9)]) = name, in, second
    size, bx = boxes("page_x")                a captured page: bx["the phrase"] = [(x0, y0, x1, y1), ...], one box a line, the form every device of the kit takes
    part("page_x", "the phrase", "some words of it")   the boxes of these words only, measured in the picture
    timed(bx["the phrase"], t0, t1)           the same boxes with their seconds, one line after the other: [(x0, y0, x1, y1, from, to), ...]
    rows(["line one", "line two"], t0, t1)    [("line one", (from, to)), ...]
    dark("page_x")                            the page for dark devices, made once: (grey on dark, black on white, white on black)       pic("ph_x.jpg") = (w, h)
    blurred("clip_x" | "ph_x.jpg"[, t=1.0])   a dark soft picture of it as a ground, made once
    walk(i, "page_x", [("the headline", .3, 1.6), ("a sentence far below", 2.4, 4.1)], **M(i))   the camera goes on ONE page from passage to passage, the marker runs over each with the voice; boxes instead of a phrase work too
    paper("page_x"[, wipe=[(x0, y0, x1, y1)], top=0, bottom=None])   the page on a coloured, grey or dark ground as black letters on white, without the parts you wipe (a button, an advert, the site's photo) and cut at top and
                                              bottom -> its new name, with the boxes, for boxes(), part(), walk() and every device of the kit
    over(html, js)                            the book for ONE call with something more laid over the device: post_card(over('<div data-part="tag" ...>', "get('tag').style.opacity=mid(t,1,1.4)"), i, *F(i), ...)
    over(swap=[("size:72", "size:60")])       the same with words of the device's own html or code changed; it stops when they are not there
Every scene that arrives with a move needs a clip with .5 s in front of clip_in."""
import json
import os
import re
import sys
from pathlib import Path

if __name__ == "__main__" and sys.argv[1:2] in (["go"], ["stop"]):       # small: it asks the helper of the film (go.py) and loads nothing of the kit
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import go
    sys.exit(go.client(sys.argv[1:]))

FILM = next(p for p in Path(__file__).resolve().parents if (p / "RUN.json").exists())
_paths = json.loads((FILM / "RUN.json").read_text(encoding="utf-8"))["paths"]
STYLE = (FILM / _paths["style"]).resolve()
PLAIN_REF = ("reap/hd/PLAIN.mp4", 0.0)      # the lead writes one plain footage moment of the channel here, for the comparison
MARKER = None                               # ("#e2101a", "#ffffff") = colour of the channel's marker and of the letters on it, when the kit has no kit.json that says it ("own" = they stay as they are)
_S = os.environ.get("S") or os.environ.get("PYTHONPATH", "").split(os.pathsep)[0]                       # the scripts of the skill, also when a shell forgot PYTHONPATH
sys.path[:0] = [str(STYLE / "pack" / "devices"), str(Path(__file__).resolve().parent)] + ([_S, _S + "/lib"] if _S else [])
if _S:                                      # a finished kit may bring the path of the skill it was made with and put it in front: the film's own scripts are loaded first and stay in front
    os.environ["VSR_SCRIPTS"] = _S
    import film_look, scene_clock, scenekit, shotbook  # noqa: E401,E402,F401
from common import *  # noqa: E402,F401,F403
sys.path[:0] = [_S, _S + "/lib"] if _S else []
from shotbook import Book, layer, svgblur as _blurdef, vid  # noqa: E402
from scenekit import find, lit as _lit, load_words  # noqa: E402

os.chdir(FILM)
_theme = FILM / _paths["project"] / "theme.css"
if not _theme.exists() and (STYLE / "pack" / "theme.css").exists():         # without it a second clip of a scene is a black picture in the stills: nothing says where `.full` lies
    _theme.parent.mkdir(parents=True, exist_ok=True)
    _theme.write_bytes((STYLE / "pack" / "theme.css").read_bytes())


class _Book(Book):
    """the record of a scene has its spoken line, also when the device has an argument `line` of its own"""
    def shot(self, sid, *a, meta=None, **k):
        if not k.get("ref") and k.get("device"):               # a kit of version 4: its effects name no moment of the channel, their proofs do
            try:
                r = json.loads((STYLE / "proof" / k["device"] / "diff.json").read_text(encoding="utf-8"))["reference"]
                k.update(ref=str((STYLE.parent / r["path"]).resolve()), at=round(r["from"] + .1, 2))
            except (OSError, ValueError, KeyError):
                pass
        if k.get("ref") and not Path(k["ref"]).is_file() and (STYLE.parent / k["ref"]).is_file():      # the moment lies in the kit's folder, not in the film's: its sheet had no original beside it
            k["ref"] = str((STYLE.parent / k["ref"]).resolve())
        return super().shot(sid, *a, meta={**({"line": T[sid]["line"]} if T.get(sid, {}).get("line") else {}), **(meta or {})}, **k)


_load = lambda f: json.loads((FILM / "build" / f).read_text(encoding="utf-8"))
_line = _load("timeline.json")
FPS = float(_line.get("fps") or 30)              # pictures a second: those of the channel
FPS = int(FPS) if FPS == int(FPS) else FPS
B = _Book(str(FILM / _paths["project"]), fps=FPS)
T = {x["id"]: x for x in _line["shots"]}
_WORDS = load_words(FILM / "build" / "words.json")
_DONE = _load("done_by.json") if (FILM / "build" / "done_by.json").exists() else {}


def F(i):
    return round(T[i]["start"] * FPS), round(T[i]["end"] * FPS)


def D(i):
    a, b = F(i)
    return (b - a) / FPS


def W(i, phrase, end=False, after=0.0):
    a, b = F(i)[0] / FPS, F(i)[1] / FPS
    t = find(phrase, a - .15 + after, end, _WORDS)
    if t > b + 1.5:                                                       # said again much later in the film: this scene has other words
        raise SystemExit(f"{i}: {phrase!r} is not said in this scene ({a:.1f} to {b:.1f} s); the next time is {t:.1f} s. The words of a scene stand in its book page")
    return round(t - a, 3)


def DONE(i):
    d = _DONE.get(i)
    d = d.get("done_by", d.get("done")) if isinstance(d, dict) else d
    return d if isinstance(d, (int, float)) else D(i) - .5


def M(i, **more):
    x = T[i]
    meta = {k: x[k] for k in ("type", "role", "subject", "world", "new_effect") if x.get(k)}
    meta.setdefault("role", "footage" if x.get("type") in ("footage", "broll") else "graphics")
    return {**meta, **more}


def edges(found, size):
    """{phrase: boxes} as x0, y0, x1, y1. Taken: x, y, width, height (what a capture writes), x0, y0, x1, y1, or a dict that names them. Four plain
    numbers are x, y, width, height, unless the lines would then lie over each other, be far too high for a line, or reach over the edge of the page"""
    (w, h), num = size, lambda b, *ks: next((b[k] for k in ks if k in b), 0)
    flat = [[b for b in v or [] if not isinstance(b, dict)] for v in found.values()]
    all_ = [b for v in flat for b in v]
    done = all(c > x and d > y for x, y, c, d in all_) and (any(x + c > w + 2 or y + d > h + 2 or d > .12 * w for x, y, c, d in all_)
                                                            or any(p[1] < q[1] < p[1] + .6 * p[3] for v in flat for p, q in zip(v, v[1:])))

    def one(b):
        if isinstance(b, dict):
            x, y = num(b, "x0", "x", "left"), num(b, "y0", "y", "top")
            return x, y, b["x1"] if "x1" in b else x + num(b, "width", "w"), b["y1"] if "y1" in b else y + num(b, "height", "h")
        return tuple(b) if done else (b[0], b[1], b[0] + b[2], b[1] + b[3])
    return {k: [one(b) for b in v] for k, v in found.items() if v}


def bare(name):
    """page_x.png and page_x are the same page"""
    return re.sub(r"\.(png|jpe?g|webp|json)$", "", str(name))


def boxes(name):
    name = bare(name)
    j = json.loads((FILM / _paths["project"] / "assets" / f"{name}.json").read_text(encoding="utf-8"))
    size = tuple(j.get("size") or pic(next(f"{name}{e}" for e in (".png", ".jpg", ".jpeg", ".webp") if (ASSETS / f"{name}{e}").exists())))         # a kit may write the .json without it
    return size, edges(j["boxes"], size)


xy = boxes                                  # the name it had in earlier films
ASSETS = FILM / _paths["project"] / "assets"


def pic(name):
    from PIL import Image
    with Image.open(ASSETS / name) as im:
        return im.size


def timed(lines, t0, t1):
    """boxes of text lines with their seconds: one after the other, each as long as it is wide"""
    lines, t, out = [tuple(b[:4]) for b in lines], t0, []
    wide = sum(b[2] - b[0] for b in lines) or 1
    for b in lines:
        e = t + max(.12, t1 - t0) * (b[2] - b[0]) / wide
        out.append((*b, round(t, 3), round(e, 3)))
        t = e
    return out


def rows(lines, t0, t1):
    """text lines with their seconds, by their length"""
    n, t, out = sum(map(len, lines)) or 1, t0, []
    for x in lines:
        e = t + max(.12, t1 - t0) * len(x) / n
        out.append((x, (round(t, 3), round(e, 3))))
        t = e
    return out


def blurred(name, t=1.0, blur=26, bright=.5):
    """a dark, soft picture of a clip (its second t), a photo or a page, 1920 x 1080: the ground of a card, a tag, a chart. -> its file name, made once"""
    from PIL import Image, ImageEnhance, ImageFilter
    src = next((f for f in (ASSETS / name, *(ASSETS / f"{name}{e}" for e in (".mp4", ".png", ".jpg"))) if f.is_file()), None)
    if src is None:
        raise FileNotFoundError(f"assets/{name}")
    out = f"soft_{src.stem}_{t:g}_{blur}_{bright:g}.jpg"
    if not (ASSETS / out).exists():
        if src.suffix == ".mp4":
            import io
            import subprocess
            raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(t), "-i", str(src), "-frames:v", "1", "-vf", "scale=960:-2", "-f", "image2pipe", "-c:v", "png", "-"], stdin=subprocess.DEVNULL, capture_output=True,
                                 creationflags=0x08000000 if sys.platform == "win32" else 0).stdout
            im = Image.open(io.BytesIO(raw)).convert("RGB")
        else:
            im = Image.open(src).convert("RGB")
        k = max(960 / im.width, 540 / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)))
        x, y = (im.width - 960) // 2, (im.height - 540) // 2
        im = ImageEnhance.Brightness(im.crop((x, y, x + 960, y + 540)).filter(ImageFilter.GaussianBlur(blur / 2))).enhance(bright).resize((1920, 1080), Image.BICUBIC)
        im.save(ASSETS / (out + ".tmp"), "JPEG", quality=90)
        os.replace(ASSETS / (out + ".tmp"), ASSETS / out)
    return out


def part(name, phrase, words):
    """the boxes of some words of a phrase, one a line: the widest gaps in the ink of a line are the gaps between its words"""
    name = bare(name)
    import numpy as np
    from PIL import Image, ImageFont
    lines, every, want = boxes(name)[1][phrase], phrase.split(), words.split()
    at = next((k for k in range(len(every)) if every[k:k + len(want)] == want), None)
    if at is None:
        raise ValueError(f"{words!r} is not in {phrase!r}")
    try:
        wide = ImageFont.truetype("arial.ttf", 40).getlength
    except OSError:
        wide = len
    all_, ends, k = sum(b[2] - b[0] for b in lines), [], 0
    for n, b in enumerate(lines):                                          # which words stand in which line
        aim = sum(q[2] - q[0] for q in lines[:n + 1]) / all_ * wide(phrase)
        k = len(every) if n == len(lines) - 1 else min(range(k, len(every) + 1), key=lambda e: abs(wide(" ".join(every[:e])) - aim))
        ends.append(k)
    out, first = [], 0
    with Image.open(ASSETS / f"{name}.png") as im:
        for b, last in zip(lines, ends):
            g = np.asarray(im.convert("L").crop(tuple(map(round, b)))).astype(float)
            ink = np.abs(g - np.median(g)).max(axis=0) > 60
            on = np.flatnonzero(ink)
            gaps = sorted(sorted(((on[j + 1] - on[j], on[j], on[j + 1]) for j in range(len(on) - 1)), reverse=True)[:max(0, last - first - 1)], key=lambda q: q[1])
            x = [on[0], *(q[2] for q in gaps)], [*(q[1] for q in gaps), on[-1]]
            p, q = max(at, first) - first, min(at + len(want), last) - first
            if q > p:
                out.append((b[0] + int(x[0][min(p, len(x[0]) - 1)]), b[1], b[0] + int(x[1][min(q, len(x[1])) - 1]) + 1, b[3]))
            first = last
    return out


def paper(name, wipe=(), top=0, bottom=None):
    """a page of any ground as black letters on white: each row's own ground becomes white. wipe = boxes that go (white), top and bottom = the rows that stay. -> the name of the new page, its boxes moved with it"""
    import hashlib
    import numpy as np
    from PIL import Image
    name = bare(name)
    (w, h), bx = boxes(name)
    bottom = bottom or h
    out = f"{name}_paper" + (hashlib.sha1(repr((list(map(tuple, wipe)), top, bottom)).encode()).hexdigest()[:5] if wipe or top or bottom != h else "")
    src, dst = ASSETS / f"{name}.png", ASSETS / f"{out}.png"
    if not dst.exists() or not dst.with_suffix(".json").exists() or dst.stat().st_mtime < src.stat().st_mtime:
        with Image.open(src) as im:
            g = np.asarray(im.convert("L")).astype(float)
        if np.median(g) < 118:                                             # pale letters on a dark page
            g = 255 - g
        h16 = np.stack([np.bincount((np.clip(r, 88, 255) / 8).astype(int), minlength=32) for r in g])          # each row's own ground: the commonest of its pale tones, a row full of bold letters has it too
        h16[:, 11] = 0
        ground = (h16.argmax(axis=1) * 8 + 5)[:, None]
        g = np.clip((g / np.maximum(ground, 90) * 255 - 62) * 255 / 190, 0, 255)
        for x0, y0, x1, y1 in wipe:
            g[max(0, round(y0)):round(y1), max(0, round(x0)):round(x1)] = 255
        tmp = dst.with_suffix(".tmp")
        Image.fromarray(g[round(top):round(bottom)].astype("uint8")).convert("RGB").save(tmp, "PNG", compress_level=1)
        os.replace(tmp, dst)
        keep = {k: [(a, b - top, c - a, d - b) for a, b, c, d in v] for k, v in bx.items() if min(q[1] for q in v) >= top and max(q[3] for q in v) <= bottom}
        tmp.write_text(json.dumps({"size": [w, round(bottom) - round(top)], "of": name, "boxes": keep}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, dst.with_suffix(".json"))
    return out


def over(html="", js="", swap=()):
    """the book for one call of a device, with a layer over it (html, js = more lines of draw(t)) or with words of its own html and code changed (swap)"""
    class More:
        def __getattr__(self, k):
            return getattr(B, k)

        def shot(self, *a, body="", code="", **k):
            for x, y in swap:
                if x not in body and x not in code:
                    raise ValueError(f"over(): the device has no {x!r}")
                body, code = body.replace(x, y), code.replace(x, y)
            if js:
                if not re.search(r"function draw\(t\)\s*\{", code):
                    raise ValueError("over(): this device has no function draw(t)")
                code = re.sub(r"function draw\(t\)", "function draw0(t)", code, count=1) + "\nfunction draw(t){draw0(t);" + js + "}"
            return B.shot(*a, body=body + html, code=code, **k)
    return More()


_AIM = r"""
function aimw(el,t,K){const n=K.length,T=K.map(k=>k[0]),v=[];for(let j=1;j<4;j++){const Y=K.map(k=>j===3?Math.log(k[3]):k[j]);if(t<=T[0]){v[j]=Y[0];continue}if(t>=T[n-1]){v[j]=Y[n-1];continue}
  const d=[];for(let i=0;i<n-1;i++)d.push((Y[i+1]-Y[i])/(T[i+1]-T[i]));const m=i=>{if(i===0||i===n-1)return 0;const a=d[i-1],b=d[i];if(a*b<=0)return 0;const h=T[i+1]-T[i],g=T[i]-T[i-1],p=2*h+g,q=h+2*g;return (p+q)/(p/a+q/b)};
  let i=0;while(t>T[i+1])i++;const h=T[i+1]-T[i],u=(t-T[i])/h,u2=u*u,u3=u2*u;v[j]=(2*u3-3*u2+1)*Y[i]+(u3-2*u2+u)*h*m(i)+(3*u2-2*u3)*Y[i+1]+(u3-u2)*h*m(i+1)}
 const s=Math.exp(v[3]);el.style.transform='translate('+(960-v[1]*s).toFixed(2)+'px,'+(500-v[2]*s).toFixed(2)+'px) scale('+s.toFixed(5)+')';return [v[1]*s,v[2]*s]}
function walkfx(t){root.querySelectorAll('.wf').forEach(f=>{const a=+f.dataset.a;f.style.opacity=mid(t,a,a+.3).toFixed(3)});
 root.querySelectorAll('.pm').forEach(m=>{const u=pct(t,+m.dataset.a,+m.dataset.b);m.style.clipPath='inset(0 '+(100-100*u).toFixed(2)+'% 0 0)'})}
"""


def walk(i, name, stops, colour=None, blur=None, line=None, rest="soft", ref=None, device=None, **more):
    """one page, the camera stands at a passage while it is read and glides to the next one. stops = [(phrase of the page or boxes, from, to), ...] in seconds of the shot, by the voice.
    colour, blur, line (height of a line of text on the screen, px): what the kit says. rest: "soft" = what is not read is out of focus, "pale", "sharp" """
    import numpy as np
    from PIL import Image, ImageFilter
    name = bare(name)
    (a, b), d, (w, h), bx = F(i), D(i), *boxes(name)
    kit = globals().get("KIT") or {}
    given, blur = colour, blur if blur is not None else (kit.get("focus") or {}).get("blur", 5)
    colour = (kit.get("marker") or {}).get("colour") or "#f2d631"
    letters = (kit.get("marker") or {}).get("letters", "own")
    colour, letters = MARKER if MARKER else (colour, letters)
    colour = given or colour
    line = line or min(96, (kit.get("page") or {}).get("line_px", 84))
    S = []
    for what, t0, t1 in stops:
        if isinstance(what, str) and what not in bx:
            raise ValueError(f"{name} has no phrase {what!r}. It has: {'; '.join(bx)}")
        S.append((what if isinstance(what, str) else "marked", [tuple(q[:4]) for q in (bx[what] if isinstance(what, str) else what)], t0, max(t1, t0 + .3)))
    src = f"{name}.png"
    with Image.open(ASSETS / src) as im:
        im = im.convert("RGB")
        px = im.resize((1, h), Image.BOX, (0, 0, max(3, w // 80), h)).resize((1, 1), Image.BOX).getpixel((0, 0))        # the page goes on beside itself in its own colour
        ink = np.abs(np.asarray(im.convert("L")).astype(int) - round(.299 * px[0] + .587 * px[1] + .114 * px[2])) > 60
        dim = f"{name}_far_{rest}{blur}.jpg"
        if rest != "sharp" and (not (ASSETS / dim).exists() or (ASSETS / dim).stat().st_mtime < (ASSETS / src).stat().st_mtime):
            k = line / max(1, min(q[3] - q[1] for _, Q, *_ in S for q in Q))
            far = Image.blend(im, Image.new("RGB", im.size, px), .66) if rest == "pale" else im.filter(ImageFilter.GaussianBlur(blur / k))
            far.save(ASSETS / (dim + ".tmp"), "JPEG", quality=92)
            os.replace(ASSETS / (dim + ".tmp"), ASSETS / dim)
    img = lambda f, x=0, y=0: f'<img src="assets/{f}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w}px;height:{h}px;display:block">'
    K, html = [], img(src if rest == "sharp" else dim)
    for n, (what, Q, t0, t1) in enumerate(S):
        x0, y0, x1, y1 = min(q[0] for q in Q), min(q[1] for q in Q), max(q[2] for q in Q), max(q[3] for q in Q)
        tall = sum(q[3] - q[1] for q in Q) / len(Q)
        s = min(line / tall, 1560 / (x1 - x0), 760 / (y1 - y0))                                                       # whole in the frame, at the closest point too
        cols = np.flatnonzero(ink[max(0, round(y0 - 1.6 * tall)):round(y1 + 1.6 * tall)].any(axis=0))                 # the lines beside it are whole too, as long as they can be read
        c0, c1 = (min(x0, cols[0]), max(x1, cols[-1])) if len(cols) else (x0, x1)
        if (c1 - c0) * s * 1.035 > 1800 and 1800 / 1.035 / (c1 - c0) * tall > 50:
            s, x0, x1 = 1800 / 1.035 / (c1 - c0), c0, c1
        cx = (x0 + x1) / 2 if (x1 - x0) * s > 1000 else max(x0 + 500 / s, c1 - 900 / s) if c1 > x0 + 1400 / s else x0 + 500 / s                                                 # a short phrase begins left of the middle
        here, gone = (0 if not n else max(K[-1][0] + .45, t0 - .12)), (d + .6 if n + 1 == len(S) else max(t1 + .12, min(t1 + .5, S[n + 1][2] - .85)))
        gone = max(gone, here + .2)
        if not n:
            K.append([-.6, cx, y0 + (y1 - y0) * .4 - 34 / s, s * .93])
        K += [[here if n else max(.35, min(t0, .7)), cx, (y0 + y1) / 2, s], [gone, cx, (y0 + y1) / 2 + 10 / s, s * 1.035]]
        on, f = -9 if not n else max(0, t0 - .55), 12 / s
        for q in Q if rest != "sharp" else ():                                                                       # its lines, sharp
            x, y, ww, hh = q[0] - 1.6 * f, q[1] - .6 * f, q[2] - q[0] + 3.2 * f, q[3] - q[1] + 1.2 * f
            g = lambda deg: f"linear-gradient({deg}deg,transparent 0,#000 {f:.1f}px,#000 calc(100% - {f:.1f}px),transparent 100%)"
            html += (f'<div class="wf" data-a="{on:.2f}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{ww:.1f}px;height:{hh:.1f}px;overflow:hidden;-webkit-mask-image:{g(90)},{g(180)};'
                     f'-webkit-mask-composite:source-in;mask-composite:intersect">{img(src, -x, -y)}</div>')
        pad, t, total = 7 / s, t0, sum(q[2] - q[0] for q in Q)
        for m, q in enumerate(Q):                                                                                    # its marker, line by line; two lines meet half way at most
            up = q[1] - pad * .6 if not m else max(q[1] - pad * .6, (Q[m - 1][3] + q[1]) / 2)
            dn = q[3] + pad * .6 if m + 1 == len(Q) else min(q[3] + pad * .6, (q[3] + Q[m + 1][1]) / 2)
            box = [max(0, round(q[0] - pad)), max(0, round(up)), min(w, round(q[2] + pad)), min(h, round(dn))]
            e = t + (t1 - t0) * (q[2] - q[0]) / total
            at = f"position:absolute;left:{box[0]}px;top:{box[1]}px;width:{box[2] - box[0]}px;height:{box[3] - box[1]}px;clip-path:inset(0 100% 0 0)"
            html += (f'<div class="pm" data-mark="{what.replace(chr(34), "")}{f" (line {m + 1})" if m else ""}" data-a="{t:.3f}" data-b="{e:.3f}" style="{at}">'
                     f'<img src="assets/{_lit(src, box, colour, letters, ASSETS)}" style="position:absolute;inset:0;width:100%;height:100%;display:block"></div>')
            t = e
    K = [[round(float(v), 4) for v in k] for k in K]
    far = any(abs(p[2] - q[2]) * q[3] > 260 for p, q in zip(K, K[1:]))
    body = (f'<div style="position:absolute;inset:0;background:rgb{px}"></div>' + (_blurdef("vb") if far else "") + '<div data-part="mb" style="position:absolute;inset:0">'
            + f'<div data-part="page" style="position:absolute;left:0;top:0;width:{w}px;height:{h}px;transform-origin:0 0">{html}</div></div>'
            + '<div style="position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse 72% 78% at 50% 50%,transparent 55%,rgba(0,0,0,.16) 100%)"></div>')
    code = (_AIM + f"const KW={json.dumps(K)};function draw(t){{source(t);const g=get('page'),p=aimw(g,Math.max(0,t-1/60),KW),q=aimw(g,t+1/60,KW);aimw(g,t,KW);walkfx(t);"
            + ("const v=Math.min(22,Math.abs(q[1]-p[1])*.16);vblur('vb',v);get('mb').style.filter=v>.8?'url(#vb)':'none'" if far else "") + "}")
    dev = device or T[i].get("reference_device") or ""
    r = ref or ((f"reap/hd/{dev}.mp4", .5) if dev else PLAIN_REF)
    return B.shot(i, a, b, ref=r[0], at=r[1], box="0,0,1920,1080", device=dev, look="a real page, the words that are said are marked, the rest " + ("out of focus" if rest == "soft" else rest),
                  moves="the camera stands at a passage while it is read, then glides to the next", why="each passage is marked while it is said", meta={"role": "cards", **M(i), **more}, body=body, code=code)


def dark(name):
    """a white page for dark devices: (name_grey.png: pale on #232323, name_inv.png: black on white for the letters under a marker, name_dark.png: white on black); the boxes stay the same"""
    out = tuple(f"{name}_{x}.png" for x in ("grey", "inv", "dark"))
    src = ASSETS / f"{name}.png"
    if not all((ASSETS / f).exists() and (ASSETS / f).stat().st_mtime >= src.stat().st_mtime for f in out):
        import numpy as np
        from PIL import Image
        with Image.open(src) as im:
            g = np.asarray(im.convert("L")).astype(float)
        hi, lo = np.percentile(g, 92), np.percentile(g, .4)
        u = np.clip((hi - 4 - g) / max(1, hi - 4 - lo), 0, 1)              # 1 = letter
        for f, a in zip(out, (35 + u * 200, 255 - u * 255, u * 255)):
            Image.fromarray(a.astype("uint8")).convert("RGB").save(ASSETS / (f + ".tmp"), "PNG", compress_level=1)
            os.replace(ASSETS / (f + ".tmp"), ASSETS / f)
    return out


def _corners():
    """the shaded corners that the channel gives its plain footage (STYLE/look.json, "footage"; made by lib/film_look.py measure). The devices of the kit draw their own"""
    from film_look import footage_css
    css = footage_css(STYLE / "look.json")
    return f'<div style="position:absolute;inset:0;pointer-events:none;background:{css}"></div>' if css else ""


def plain(i, clip, clip_in=0.0, push=1.5, pos="50% 50%", scale=1.0, ref=None, **more):
    (a, b), d, ref = F(i), D(i), ref or PLAIN_REF
    row, h, win = [(clip, clip_in, 0.0)] if isinstance(clip, str) else list(clip), "", []
    for n, (c, start, at) in enumerate(row):
        e = row[n + 1][2] if n + 1 < len(row) else d
        h += vid(c, f"v{n}", at, e - at, start, f"object-position:{pos}", uid=i)
        win.append({"src": f"assets/{c}.mp4", "in": start, "out": start + e - at, "at": at})
    meta = M(i, **more)
    meta.setdefault("windows", win)
    s0 = scale * (1.0 if push >= 0 else 1 - push / 100 * d)
    return B.shot(i, a, b, ref=ref[0], at=ref[1], box="0,0,1920,1080", device="", look="full-frame footage of the subject", moves=f"push {push} % a second", why="shows what the line says",
                  meta=meta, body=layer("cam", "cam", h) + _corners(), code=f"function draw(t){{source(t);move(get('cam'),0,0,{s0:.4f}+{push / 100 * scale:.5f}*t);}}")


_all, _want = {}, None


def scene(f):
    """makes the scene at once when the file is started for all scenes or for this one; a fault in one scene never stops the others"""
    global _want
    if _want is None:
        _want = set(sys.argv[1:])
    i = f.__name__
    if i not in T:
        raise SystemExit(f"{i} is not in build/timeline.json")
    if not _want or i in _want:
        try:
            f(i)
            h = FILM / _paths["project"] / "compositions" / f"{i}.html"
            gone = sorted({q for q in re.findall(r"assets/([\w.\-]+\.(?:mp4|png|jpe?g|webp|svg))", h.read_text(encoding="utf-8")) if not (ASSETS / q).exists()}) if h.exists() else []
            print(f"WAITS {i}: not there yet: {', '.join(gone)}" if gone else f"made {i}")
        except FileNotFoundError as e:
            print(f"WAITS {i}: not there yet: {Path(str(e.filename or e)).name}")
        except SystemExit as e:                      # a device that says what it misses must not end the other scenes
            print(f"{'WAITS' if re.search(r'no such|not there', str(e)) else 'FAILED'} {i}: {str(e)[:400]}")
        except Exception as e:                       # noqa: BLE001
            import traceback
            print(f"FAILED {i}: {type(e).__name__}: {e}\n" + "".join(traceback.format_exc().splitlines(True)[-4:]))
    return f


def rules(step):
    """the rules of this step as RULES.md has them now, for the page of the one who works at it: nobody has to go and read them"""
    try:
        import rulebook
        return rulebook.card(step)
    except (ImportError, OSError, ValueError):          # a project beside a skill without them
        return ""


def tables(n, first=None, last=None, number=1, drafts=True):
    """whole parts together (`chapter` of the plan when it is there), the shares as equal as the parts allow"""
    ids, out = [i for i in T if first is None or first <= i[:len(first)] and i[:len(last or first)] <= (last or first)], FILM / "build" / "tables"
    if not ids:
        raise SystemExit(f"no scene from {first} to {last}")
    out.mkdir(parents=True, exist_ok=True)
    n = min(n, len(ids))
    cuts, want = [0], len(ids) / n
    ends = [k for k in range(1, len(ids)) if T[ids[k]].get("chapter") != T[ids[k - 1]].get("chapter")]
    for w in range(1, n):
        aim = want * w
        near = [k for k in ends if abs(k - aim) <= want * .25 and k > cuts[-1]]
        cuts.append(min(near, key=lambda k: abs(k - aim)) if near else max(cuts[-1] + 1, round(aim)))
    groups = {f"w{w}": ids[p:q] for w, (p, q) in enumerate(zip(cuts, cuts[1:] + [len(ids)]), number)}
    made = dev = stuff = None
    if drafts:
        try:
            import drafts as dr
            made, dev, stuff, _ = dr.draft(sys.modules[__name__], groups)
        except Exception as e:                       # noqa: BLE001  the tables never wait for the drafts
            print(f"no drafts: {type(e).__name__}: {e}")
    try:
        import drafts as dr
        print(dr.scenes_md(sys.modules[__name__], dev or dr.devices(STYLE / "pack" / "devices")) or "build/SCENES.md: yours, left as it is")
    except Exception as e:                           # noqa: BLE001
        print(f"no build/SCENES.md: {type(e).__name__}: {e}")
    order = list(T)
    for w, g in groups.items():
        p, q = order.index(g[0]), order.index(g[-1]) + 1
        rows_ = [f"# {w}: {g[0]} to {g[-1]}, {len(g)} scenes. id | frames | length, film second | all complete by | device | place | how it arrives", ""]
        if p:
            rows_.append(f"(before yours: {order[p - 1]}, {T[order[p - 1]].get('subject', '')[:90]})")
        for i in g:
            x, (a, b) = T[i], F(i)
            said = [f"{y['word']}@{y['start'] - a / FPS:.2f}" for y in _WORDS if a / FPS - .1 <= y["start"] < b / FPS - .05]
            rows_ += [f"## {i} | {a}-{b} | {D(i):.2f} s, from {a / FPS:.2f} | {DONE(i):.2f} | {x.get('reference_device') or x.get('type')} | {x.get('world', '')} | {x.get('arrive') or x.get('transition_in') or 'cut'}",
                      f"   picture: {x.get('subject', '')}", "   said (seconds inside the shot): " + " ".join(said)]
            if made and i in made:
                rows_ += dr.material_lines(sys.modules[__name__], i, made[i][4], made[i][3])
        if q < len(order):
            rows_.append(f"(after yours: {order[q]}, {T[order[q]].get('subject', '')[:90]})")
        if dev:
            mine = sorted({str(T[i].get("reference_device")).upper() for i in g} & set(dev))
            rows_ += ["", "# Your devices: what they are for, their arguments, the call of the kit's demo"] + [dev[d].card() for d in mine]
        if card := rules("build"):
            rows_ += ["", "# The rules. A program measures them before the film is made, and what breaks one comes back to you (all of one: run.py rules R39)", "", card]
        (out / f"{w}.md").write_text("\n".join(rows_) + "\n", encoding="utf-8")
        print(f"build/tables/{w}.md: {g[0]} to {g[-1]}, {len(g)} scenes, {F(g[-1])[1] / FPS - F(g[0])[0] / FPS:.0f} s")


def main(a):
    if a[:1] == ["maker"]:
        import go
        return go.maker()
    sys.modules.setdefault("film", sys.modules[__name__])
    me = sys.modules[__name__]
    if a[:1] == ["tables"]:
        k = [q for q in a[1:] if q != "--no-drafts"]
        return tables(int(k[0]) if k else 8, *(k[1:3] if len(k) > 1 else (None, None)), int(k[3]) if len(k) > 3 else 1, "--no-drafts" not in a)
    if a[:1] == ["review"]:
        import drafts as dr
        if a[1:2] == ["--fixed"]:
            return print(dr.close(me, a[2:]))
        return dr.review_next(me) if a[1:2] == ["next"] else dr.review(me, float(a[1]), float(a[2])) if len(a) > 2 else dr.stretches(me)
    if a[:1] == ["serve"]:
        import drafts as dr
        import go
        return go.serve(me, dr)
    if a[:1] in (["draft"], ["clips"], ["card"]):
        import drafts as dr
        every = dr.groups_of(me)
        w = next((q for q in a[1:] if q in every), None)
        ids = [i for i in T if any(i == q or i.startswith(q) and len(q) < len(i) for q in a[1:] if q != w)]
        w = w or next((k for k, v in every.items() if ids and ids[0] in v), None)
        if a[0] == "card":
            return dr.card(me)
        if a[0] == "draft":
            return dr.draft(me, {k: v for k, v in every.items() if k == w or w is None}, set(ids) or None) and None
        if not w:
            raise SystemExit("which writer? " + " ".join(every))
        return dr.strips(me, w)
    print(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
