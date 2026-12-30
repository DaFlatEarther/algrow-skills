"""creator_draw.py - what scripts/creator.py lays over or beside the person: captions, subscribe sign, things and pictures beside them, their own small window,
the light tube. Nothing here has a look: every value comes from style/creator.json (creator_style.py). Pictures are BGR, 0-255 or 0-1."""
import math
import re
import unicodedata

import cv2
import numpy as np

from creator_media import Frames, count, probe
from creator_style import ASSETS, rgb


def ss(x, a=0., b=1.):
    x = min(1., max(0., (x - a) / (b - a))) if b != a else float(x >= a)
    return x * x * (3 - 2 * x)


def out3(x):
    return 1 - (1 - min(1., max(0., x))) ** 3


def in3(x):
    return min(1., max(0., x)) ** 3


def out5(x):
    return 1 - (1 - min(1., max(0., x))) ** 5


def back(x):
    x = min(1., max(0., x)) - 1
    return 1 + 2.2 * x ** 3 + 1.2 * x ** 2


# ---------------------------------------------------------------- laying things on the picture
def mix(o, m, colour, x0, y0):
    """colour over the picture where the mask m (0-1) says so; m stands at whole pixels x0, y0"""
    h, w = m.shape[:2]
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(o.shape[1], x0 + w), min(o.shape[0], y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    r, k = o[Y0:Y1, X0:X1], m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None]
    if o.dtype == np.uint8:
        r[...] = np.uint8(r * (1 - k) + np.float32(colour) * 255 * k + .5)
    else:
        r[...] = r * (1 - k) + np.float32(colour) * k


def put(o, mask, x, y, colour, alpha, scale=.5):
    """a mask at a place between pixels, made smaller or larger"""
    if alpha <= 0:
        return
    h, w = mask.shape
    x0, y0 = math.floor(x), math.floor(y)
    m = cv2.warpAffine(mask, np.float32([[scale, 0, x - x0], [0, scale, y - y0]]), (int(w * scale) + 3, int(h * scale) + 3), flags=cv2.INTER_LINEAR)
    mix(o, m * alpha, colour, x0, y0)


def lay(o, tile, cx, cy, k=1., a=1., go=(0, 0)):
    """a finished picture with alpha (BGRA, 0-1, colours already times alpha), its middle at cx, cy, k = its size, go = its way during one picture (motion blur)"""
    h, w = tile.shape[:2]
    if a <= 0 or k <= 0:
        return
    x, y = cx - w * k / 2, cy - h * k / 2
    if abs(k - 1) < 1e-6:                                    # at rest: whole pixels, so that nothing gets softer
        x, y = round(x), round(y)
    mx, my = abs(go[0]) / 2 + 2, abs(go[1]) / 2 + 2
    x0, y0 = max(0, math.floor(x - mx)), max(0, math.floor(y - my))
    x1, y1 = min(o.shape[1], math.ceil(x + w * k + mx)), min(o.shape[0], math.ceil(y + h * k + my))
    if x1 <= x0 or y1 <= y0:
        return
    t = cv2.GaussianBlur(tile, (0, 0), .3 / k) if k < .8 else tile
    q = cv2.warpAffine(t, np.float32([[k, 0, x - x0 + (k - 1) / 2], [0, k, y - y0 + (k - 1) / 2]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    over(o, smear(q, *go) * a, x0, y0)


def over(o, q, x0=0, y0=0):
    r = o[y0:y0 + q.shape[0], x0:x0 + q.shape[1]]
    if o.dtype == np.uint8:
        r[...] = np.uint8(np.clip(r * (1 - q[..., 3:]) + q[..., :3] * 255 + .5, 0, 255))
    else:
        r[...] = r * (1 - q[..., 3:]) + q[..., :o.shape[2]]


def smear(q, dx, dy):
    """the blur of a thing that flies by dx, dy during one picture; the shutter is open half of the time"""
    for k, size in ((dx, lambda n: (n, 1)), (dy, lambda n: (1, n))):
        n = round(abs(k) / 2)
        if n > 2:
            q = cv2.blur(q, size(n | 1), borderType=cv2.BORDER_CONSTANT)
    return q


def round_mask(w, h, r, s=4):
    """a rectangle with round corners, smooth edge; r in pixels"""
    from PIL import Image, ImageDraw
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    im = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w * s - 1, h * s - 1), min(r, w / 2, h / 2) * s, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255


# ---------------------------------------------------------------- letters
_F = {}


def font(file, px, weight):
    """file None = the plain font of the skill; a variable font is set to this weight and to its optical size"""
    from PIL import ImageFont
    k = (str(file), px, weight)
    if k not in _F:
        try:
            f = ImageFont.truetype(str(file or ASSETS / "Roboto.ttf"), px)
        except OSError:
            raise SystemExit(f"creator.py: {file} cannot be read as a font (ttf, otf; a woff2 only when Pillow knows it: save it as ttf with fonttools)")
        try:
            name = [str(a.get("name")) for a in f.get_variation_axes()]
            f.set_variation_by_axes([weight if "eight" in n else min(a["maximum"], max(a["minimum"], px)) if "ptical" in n else a["default"] for n, a in zip(name, f.get_variation_axes())])
        except Exception:  # noqa: BLE001,S110               # a font of one weight
            pass
        _F[k] = f
    return _F[k]


def missing(text, file):
    """letters this font does not have: they would come out as empty boxes"""
    f = font(file, 40, 400)
    no = bytes(f.getmask("\U0010fffe"))
    return sorted({c for c in text if not c.isspace() and unicodedata.category(c)[0] not in "MC" and bytes(f.getmask(c)) == no})


def joined(t):
    """scripts whose letters change with their neighbours are drawn as whole words"""
    return any(unicodedata.bidirectional(c) in ("R", "AL") or 0x0900 <= ord(c) <= 0x0DFF or 0x0E00 <= ord(c) <= 0x0FFF or 0x1000 <= ord(c) <= 0x109F or 0x1780 <= ord(c) <= 0x17FF or unicodedata.combining(c) for c in t)


def letters(t, file, px, weight, track=0., line=0., soft=True):
    """one word or line as a mask at double size, with its width; track = letter spacing in parts of the size, line = the outline round it in pixels"""
    from PIL import Image, ImageDraw
    f, x, pos = font(file, px * 2, weight), 0, []
    parts = [t] if joined(t) else list(t)
    for i, c in enumerate(parts):
        pos.append(x)
        x += (f.getlength(t[i:i + 2]) - f.getlength(t[i + 1:i + 2]) if len(parts) > 1 and i + 1 < len(parts) else f.getlength(c)) + track * px * 2
    pad = px * .3 + line * 2 + 2
    im = Image.new("L", (int(x + pad * 2 + px * .6), int(px * 3.2 + line * 4)), 0)
    d, base = ImageDraw.Draw(im), int(px * 2.2 + line * 2)
    thick = round(line * 2)
    for c, p in zip(parts, pos):
        d.text((p + pad, base), c, font=f, fill=255, anchor="ls", stroke_width=thick)
    m = np.asarray(im).astype(np.float32) / 255
    m = cv2.GaussianBlur(m, (0, 0), .88) if soft else m      # it is drawn at half this size
    return dict(m=m, ox=pad, base=base, w=(x - track * px * 2) / 2)


def low(t):
    return any(c in "gjpqy,;" for c in t)


def wrap(widths, gap, most, words):
    """how many words stand on each line: as few lines as possible, then the lines as equal as possible"""
    n = len(widths)
    inf = 1e18
    best = [(0, 0., [])] + [(inf, inf, [])] * n
    for j in range(1, n + 1):
        w = -gap
        for i in range(j - 1, -1, -1):
            w += widths[i] + gap
            if i < j - 1 and (w > most or words and j - i > words):
                break
            c = (best[i][0] + 1, best[i][1] + w * w, best[i][2] + [j - i])
            if c[:2] < best[j][:2]:
                best[j] = c
    return best[n][2]


class Captions:
    """one text on screen: words, their lines, how they arrive, the word that is being said"""
    def __init__(s, c, words, size, file=None):
        """c = the caption style with what the plan says: from, to, text, lines [5, 4]; words = the words of the film"""
        s.W, s.H = size
        s.a, s.b, s.c = c["from"], c["to"], c
        px = s.px = c["size"] or round(min(size) * .06)
        W_ = [w for w in words if s.a - .04 <= w["t0"] < s.b - .04]
        if c.get("text"):
            T = str(c["text"]).split()
            ts = [w["t0"] for w in W_] or [s.a]
            if len(T) != len(ts):
                ts = [ts[min(len(ts) - 1, round(i * (len(ts) - 1) / max(1, len(T) - 1)))] for i in range(len(T))]
            ts = c.get("at_words", ts)
        else:
            T, ts = [w["w"] for w in W_], [w["t0"] for w in W_]
        s.words = []
        if not T:
            return
        strong = {re.sub(r"\W", "", str(w)).lower() for w in c.get("mark") or []}
        marked = [re.sub(r"\W", "", t).lower() in strong for t in T]
        T = [s.write(t, c) for t in T]
        kw, thick = (file, px, c["weight"], c["spacing"]), (c["outline"] or {}).get("width", 0) * px
        G = [letters(t, *kw) for t in T]
        gap = c["word_gap"] * px if c["word_gap"] is not None else font(file, px * 2, c["weight"]).getlength(" ") / 2 + c["spacing"] * px
        L = c.get("lines") or wrap([g["w"] for g in G], gap, c["width"] * s.W, c["max_words"])
        if sum(L) < len(T):
            L = [*L, len(T) - sum(L)]
        up, down = -font(file, px * 2, c["weight"]).getbbox("H", anchor="ls")[1] / 2, font(file, px * 2, c["weight"]).getbbox("p", anchor="ls")[3] / 2
        lead, i, s.up = px * c["line_spacing"], 0, up
        rows = []
        for n in L:
            rows.append(list(range(i, min(len(T), i + n))))
            i += n
        rows = [r for r in rows if r]
        if c["line_spacing_low"] and any(low(T[j]) for r in rows[:-1] for j in r):
            lead = px * c["line_spacing_low"]
        X, Y = c.get("x", c["at"][0]) * s.W, c.get("y", c["at"][1]) * s.H
        y = Y - {"first": 0, "last": len(rows) - 1, "middle": (len(rows) - 1) / 2}[c["anchor"]] * lead + (up / 2 if c["anchor"] == "middle" else 0)
        rtl = any(unicodedata.bidirectional(k) in ("R", "AL") for k in "".join(T))
        s.boxes, widest = [], 0
        for r, row in enumerate(rows):
            wide = sum(G[j]["w"] for j in row) + gap * (len(row) - 1)
            x = X - wide * {"left": 0, "center": .5, "right": 1}[c["align"]]
            widest = max(widest, wide)
            s.boxes.append([x, y + r * lead - up, x + wide, y + r * lead + down])
            for j in reversed(row) if rtl else row:
                s.words.append(dict(g=G[j], x=x, y=y + r * lead, t0=ts[j], row=r, mark=marked[j], t=T[j], edge=letters(T[j], *kw, thick) if thick else None, box=[x, y + r * lead - up, x + G[j]["w"], y + r * lead + down]))
                x += G[j]["w"] + gap
        s.words.sort(key=lambda w: w["t0"])
        first = {}
        for w in s.words:
            first[w["row"]] = min(first.get(w["row"], 1e9), w["t0"])
        for w in s.words:
            w["on"] = {"word": w["t0"], "line": first[w["row"]], "page": s.a}[c["animation"]["by"]] if c["animation"]["on"] else s.a
        block = [min(b[0] for b in s.boxes), s.boxes[0][1], max(b[2] for b in s.boxes), s.boxes[-1][3]]
        if c["box"] and c["box"]["per"] == "block":
            s.boxes = [block]
        by = c["animation"]["by"]
        for w in s.words:                                    # what grows, grows out of the middle of what arrives together
            b = w["box"] if by == "word" else block if by == "page" or len(s.boxes) == 1 else s.boxes[w["row"]]
            w["mid"] = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        s.shade = {}
        s.over = [w["t"] for w in s.words if w["box"][0] < 0 or w["box"][2] > s.W] or (["the text"] if s.words and (s.boxes[0][1] < 0 or s.boxes[-1][3] > s.H) else [])

    @staticmethod
    def write(t, c):
        t = t.replace("'", "’") if c["typographic"] else t
        return {"upper": t.upper(), "lower": t.lower(), None: t}[c["case"]]

    def ground(s, o, box, b, a):
        """the box behind a word, a line or the block"""
        colour, cover = rgb(b["colour"])
        px, py = b["pad"][0] * s.px, b["pad"][1] * s.px
        x0, y0, w, h = round(box[0] - px), round(box[1] - py), box[2] - box[0] + 2 * px, box[3] - box[1] + 2 * py
        k = (round(w), round(h), b["radius"])
        if k not in s.shade:
            s.shade[k] = round_mask(w, h, b["radius"] * s.px)
        mix(o, s.shade[k] * cover * a, colour, x0, y0)

    def draw(s, o, t):
        if not s.a <= t < s.b or not s.words:
            return
        c, A = s.c, s.c["animation"]
        now = max((i for i, w in enumerate(s.words) if w["t0"] <= t + A["lead"]), default=-1)
        state = []
        for w in s.words:
            u = t - w["on"] + A["lead"]
            if not A["on"]:
                state.append((1., 0., 0., 1.))
            elif u <= 0:
                state.append((0., 0., 0., 1.))
            else:                                            # at once to `first`, then the rest of the way
                f0, whole = A["first_time"] or 1e-6, A["time"] or 1e-6
                a = A["first"] * min(1, u / f0) + (1 - A["first"]) * out3((u - (.45 * f0 if A["first"] else 0)) / whole)
                e = 1 - out3(u / (A["move_time"] or whole))
                state.append((a, A["move"][0] * e, A["move"][1] * e, 1 + (A["scale"] - 1) * (1 - back(u / whole))))
        if c["box"]:
            if c["box"]["per"] == "word":
                for w, z in zip(s.words, state):
                    s.ground(o, w["box"], c["box"], z[0])
            else:
                for i, b in enumerate(s.boxes):              # box and words arrive together: never an empty box
                    s.ground(o, b, c["box"], max((z[0] for w, z in zip(s.words, state) if c["box"]["per"] == "block" or w["row"] == i), default=0))
        act = c["active"]
        if act and act["box"] and now >= 0:
            s.ground(o, s.words[now]["box"], act["box"], state[now][0])
        for layer in ("shadow", "outline", "fill"):
            if layer != "fill" and not c[layer]:
                continue
            for i, (w, (a, dx, dy, z)) in enumerate(zip(s.words, state)):
                g = w["g"] if layer == "fill" or not w["edge"] else w["edge"]
                m, colour, on = g["m"], c["colour"], act and i == now
                X, Y = w["mid"][0] + (w["x"] + g["w"] / 2 - w["mid"][0]) * z, w["mid"][1] + (w["y"] - s.up / 2 - w["mid"][1]) * z
                z *= act["scale"] if on else 1
                if layer == "fill":
                    colour = act["colour"] if on and act["colour"] else c["strong"]["colour"] if w["mark"] and c["strong"] else colour
                elif layer == "outline":
                    colour = c["outline"]["colour"]
                else:
                    q = c["shadow"]
                    colour, dx, dy = q["colour"], dx + q["at"][0] * s.px, dy + q["at"][1] * s.px
                    if "soft" not in g:
                        g["soft"] = cv2.GaussianBlur(m, (0, 0), max(.3, q["blur"] * s.px * 2))
                    m = g["soft"]
                col, cover = rgb(colour)
                put(o, m, X + dx - (g["w"] + g["ox"]) / 2 * z, Y + dy + (s.up - g["base"]) / 2 * z, col, a * cover, .5 * z)


def pages(words, c, size, file=None):
    """the whole voice cut into texts that fit the style, for `"when": "always"`: a new one after a sentence, a pause, or when it is full"""
    px = c["size"] or round(min(size) * .06)
    f = font(file, px * 2, c["weight"])
    gap = c["word_gap"] * px if c["word_gap"] is not None else f.getlength(" ") / 2 + c["spacing"] * px
    wide = [f.getlength(Captions.write(w["w"], c)) / 2 + c["spacing"] * px * (len(w["w"]) - 1) for w in words]
    out, cur = [], []

    def fits(k):
        return len(wrap([wide[i] for i in k], gap, c["width"] * size[0], c["max_words"])) <= c["max_lines"]
    for i, w in enumerate(words):
        if cur and (re.search(r"[.?!…。？！؟]$", words[cur[-1]]["w"]) or w["t0"] - words[cur[-1]]["t1"] > .6 or not fits(cur + [i])):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    lead = c["animation"]["lead"]
    P = []
    for n, k in enumerate(out):
        a = max(0, words[k[0]]["t0"] - lead)
        nxt = words[out[n + 1][0]]["t0"] - lead if n + 1 < len(out) else 1e9
        P.append({"from": a, "to": min(nxt, words[k[-1]]["t1"] + c["hold"]) if nxt - words[k[-1]]["t1"] > c["hold"] else nxt, "text": " ".join(words[i]["w"] for i in k), "at_words": [words[i]["t0"] for i in k]})
    return P


# ---------------------------------------------------------------- coming and going
AWAY = {"left": (-1, 0), "right": (1, 0), "rise": (0, 1), "drop": (0, -1)}


class Way:
    """how a thing comes and goes. box = its middle and its size at rest, size = of the picture; the ways that slide start and end just outside the frame"""
    def __init__(s, enter, enter_time, leave, leave_time, a, b, box, size, dt):
        s.enter, s.te, s.leave, s.tl, s.a, s.b, s.box, s.size, s.dt = enter, enter_time, leave, leave_time, a, b, box, size, dt

    def off(s, way, back=False):
        (cx, cy, w, h), (W, H), (x, y) = s.box, s.size, AWAY[way]
        if back and way in ("rise", "drop"):                 # it comes from below when it rises, and leaves at the top
            y = -y
        return x * ((cx if x < 0 else W - cx) + w / 2 + 8), y * ((cy if y < 0 else H - cy) + h / 2 + 8)

    def place(s, t):
        """strength, x, y, size at this moment"""
        if not s.a <= t < s.b:
            return 0., 0., 0., 1.
        u, left = t - s.a + s.dt / 30, s.b - t
        a, x, y, k = 1., 0., 0., 1.
        if s.te > 0 and s.enter not in ("cut", None, "scan"):
            if s.enter == "fade":
                a = out3(u / s.te)
            elif s.enter == "pop":
                a, k = min(1., u / s.te * 2.2), .7 + .3 * back(u / s.te)
            else:
                x, y = (v * (1 - out5(u / s.te)) for v in s.off(s.enter))
        if s.tl > 0 and left < s.tl and s.leave not in ("cut", None):
            v = in3(1 - left / s.tl)
            if s.leave == "fade":
                a *= 1 - ss(1 - left / s.tl)
            elif s.leave == "pop":
                a, k = a * (1 - v), k * (1 - .3 * v)
            else:
                dx, dy = s.off(s.leave, True)
                x, y = x + dx * v, y + dy * v
        return a, x, y, k

    def at(s, t):
        """the same, and how far it flies during this picture"""
        q, w = s.place(t), s.place(t - s.dt)
        return (*q, (q[1] - w[1], q[2] - w[2]) if t - s.dt >= s.a else (0, 0))


class Frame:
    """a picture with round corners, a border and a shadow: the ground of a card and of the person's window"""
    def __init__(s, w, h, f, radius=None):
        s.w, s.h = max(2, round(w)), max(2, round(h))
        b = (f or {}).get("border")
        s.b = round(b[0]) if b else 0
        r = (radius if radius is not None else (f or {}).get("radius", 0)) * min(s.w, s.h)
        s.m = round_mask(s.w, s.h, r)
        s.edge = rgb(b[1])[0] if b else None
        s.full = round_mask(s.w + 2 * s.b, s.h + 2 * s.b, r + s.b if r else 0) if s.b else s.m
        q = (f or {}).get("shadow")
        s.shadow = None
        if q:
            col, cover = rgb(q["colour"])
            p = round(q["blur"] * 2.2)
            m = cv2.GaussianBlur(cv2.copyMakeBorder(s.full, p, p, p, p, cv2.BORDER_CONSTANT, value=0), (0, 0), max(.5, q["blur"] / 2)) * cover
            s.shadow, s.at = np.dstack([*(m * c for c in col), m]).astype(np.float32), q["at"]

    def tile(s, g):
        """g = the picture at this size (BGR 0-255) -> BGRA, colours times alpha"""
        if not s.b:
            return np.dstack([g.astype(np.float32) / 255 * s.m[..., None], s.m])
        o = np.zeros((s.h + 2 * s.b, s.w + 2 * s.b, 4), np.float32)
        o[..., :3], o[..., 3] = np.float32(s.edge) * s.full[..., None], s.full
        r = o[s.b:s.b + s.h, s.b:s.b + s.w]
        r[..., :3] = r[..., :3] * (1 - s.m[..., None]) + g.astype(np.float32) / 255 * s.m[..., None]
        return o

    def lay(s, o, g, cx, cy, k=1., a=1., go=(0, 0)):
        if s.shadow is not None:
            lay(o, s.shadow, cx + s.at[0] * k, cy + s.at[1] * k, k, a, go)
        lay(o, s.tile(g), cx, cy, k, a, go)


# ---------------------------------------------------------------- the thing beside the person
class Card:
    """a clip or a picture beside the person: with alpha, on black (added as light), or a plain picture in a frame"""
    def __init__(s, d, shot, size, work, file, dt):
        """d = the card style with what the plan says: in, out (film seconds), clip_from, crop, full"""
        s.d, s.f, s.W, s.H = d, file, *size
        s.ok = file is not None and file.exists() and bool(probe(file, True))
        s.t = d.get("in", shot["from"]) + d["delay"]
        s.b = d.get("out", 1e9)
        s.at, s.h, s.c0 = d["at"], d["h"], d.get("clip_from", s.t)
        if d.get("full"):
            s.at, s.h = [.5, .5], 1.
        if not s.ok:
            return
        p = probe(file)
        s.mode = ("alpha" if p["alpha"] else "plain") if d["mode"] == "auto" else d["mode"]
        s.P = Frames(file, work, s.mode == "alpha")
        s.w, s.hh, s.fps = p["w"], p["h"], p["fps"] or 30
        s.box = d.get("crop") or ([0, 0, 1, 1] if s.mode == "plain" or d.get("full") else s.find())
        x0, y0, x1, y1 = s.box
        s.k = s.h * s.H / ((y1 - y0) * s.hh)
        s.size = ((x1 - x0) * s.w * s.k, s.h * s.H)
        s.frame = Frame(*s.size, d["frame"]) if s.mode == "plain" else None
        s.way = Way(d["enter"], d["enter_time"], d["leave"], d["leave_time"], s.t, min(s.b, shot["to"] + 1e-6), (s.at[0] * s.W, s.at[1] * s.H, *s.size), size, dt)

    def find(s):
        """the part of the clip in which something is"""
        big, n = None, count(s.f)
        for i in sorted({0, n // 3, n // 2, 2 * n // 3, n - 1}):
            g = s.P.get(i)
            m = g[..., 3] if s.mode == "alpha" else g.max(2)
            big = m.copy() if big is None else np.maximum(big, m)
        ys, xs = np.where(big > 26)
        return [0, 0, 1, 1] if len(xs) < 50 else [xs.min() / s.w, ys.min() / s.hh, (xs.max() + 1) / s.w, (ys.max() + 1) / s.hh]

    def draw(s, o, t, cam):
        """o = the picture (0-255 or 0-1), cam = the camera over all of it (3x3)"""
        if t < s.t or t >= s.b or not s.ok:
            return o
        d, u, scan = s.d, t - s.t, s.d["enter"] == "scan"
        a, dx, dy, z, go = s.way.at(t)
        if a <= 0:
            return o
        g = s.P.get(round((t - s.c0) * s.fps))
        x0, y0, x1, y1 = s.box
        cx, cy = s.at[0] * s.W + dx, s.at[1] * s.H + dy
        if s.mode == "plain":
            g = g[round(y0 * s.hh):max(round(y0 * s.hh) + 1, round(y1 * s.hh)), round(x0 * s.w):max(round(x0 * s.w) + 1, round(x1 * s.w))]
            g = cv2.resize(g, (s.frame.w, s.frame.h), interpolation=cv2.INTER_AREA if s.k < 1 else cv2.INTER_CUBIC)
            q = np.zeros((s.H, s.W, 4), np.float32) if scan else o
            s.frame.lay(q, g, cam[0, 0] * cx + cam[0, 2], cam[1, 1] * cy + cam[1, 2], cam[0, 0] * z, a, go)
            if not scan:
                return o
        else:
            k = s.k * z
            M = (cam @ np.float64([[k, 0, cx - (x0 + x1) / 2 * s.w * k], [0, k, cy - (y0 + y1) / 2 * s.hh * k], [0, 0, 1]]))[:2]
            f = g.astype(np.float32) / 255
            if s.mode == "alpha":
                f[..., :3] *= f[..., 3:]
            f = cv2.GaussianBlur(f, (0, 0), .42 / M[0, 0]) if M[0, 0] < .8 else f
            q = smear(np.clip(cv2.warpAffine(f, M, (s.W, s.H), flags=cv2.INTER_LINEAR if M[0, 0] < 1 else cv2.INTER_CUBIC), 0, 1), *go)
        line = None
        if scan:                                             # a line climbs from below and builds the thing
            top = (s.at[1] - s.h / 2) * s.H - .043 * s.H
            v = u / d["enter_time"]
            ly = s.H * 1.006 - (s.H * 1.006 - top) * v
            Y = np.arange(s.H, dtype=np.float32)
            if v < 1.25:
                q = q * np.clip((Y - max(ly, top)) / 3 + .5, 0, 1)[:, None, None]
                e = 1 - ss(v, 1., 1.25)
                X = np.arange(s.W, dtype=np.float32)
                sx = np.clip((X - s.W * (s.at[0] - .30)) / (s.W * .22), 0, 1) ** 1.5
                dy = np.abs(Y - max(ly, top))
                line = ((np.exp(-(dy / 1.6) ** 2) + np.exp(-(dy / 6) ** 2) * .45)[:, None] * sx[None])[..., None] * np.float32(rgb(d["scan"]["line"])[0]) * e
                line = line + ((np.exp(-dy / 26) * .22)[:, None] * sx[None])[..., None] * np.float32(rgb(d["scan"]["glow"])[0]) * e
        full = o.dtype == np.uint8
        r = o.astype(np.float32) / 255 if full else o
        if s.mode == "screen":
            r = 1 - (1 - np.minimum(r, 1)) * (1 - np.minimum(np.maximum(q[..., :3] - .012, 0) * a, 1))
        else:
            r = r * (1 - q[..., 3:] * a) + q[..., :3] * a
        r = r + line if line is not None else r
        return np.uint8(np.clip(r * 255 + .5, 0, 255)) if full else r.astype(np.float32)


# ---------------------------------------------------------------- the subscribe sign
class Pill:
    """a sign with a line of text and, when the style has one, a button that is pressed and changes its word"""
    def __init__(s, p, size, path, dt):
        """p = the style of the sign with what the plan says: from, to; path = finds the files of the style"""
        s.W, s.H = size
        s.p, s.a, s.b = p, p["from"], p["to"]
        s.x, s.y = p.get("x", p["at"][0]), p.get("y", p["at"][1])
        F, b, pad = path(p["font"]) if p["font"] else None, p["button"], p["pad"]
        line = letters(p["text"], F, p["size"], p["weight"], p["spacing"], soft=False) if p["text"] else None
        words = {}
        if b:
            f2 = path(b["font"]) if b["font"] else F
            words = {on: letters(b["after" if on else "text"] or b["text"], f2, b["size"], b["weight"], b["spacing"], soft=False) for on in (False, True)}
            icon = b["height"] * .62 if b["icon"] or b["icon_after"] else 0
            s.bw = b["width"] or max(g["w"] for g in words.values()) + icon + b["height"] * .75
            s.left = b["height"] * .46 + icon * 1.0
        s.w = pad[0] + (s.bw + (pad[1] if line else pad[0]) if b else 0) + (line["w"] + pad[2] if line else 0)
        s.h = p["height"]
        s.off, s.on = s.sign(False, line, words, path), s.sign(True, line, words, path) if b else None
        k = min(1., (s.b - s.a) / 4.2)
        s.press = p["press"] if p["press"] is not None else 1.55 * k + .12
        s.come, s.go = min(.55 * k + .1, s.press * .4), s.press + .45 * k + .08
        s.arrow = s.cursor() if p["cursor"] and b else None
        s.way = Way(p["enter"], p["enter_time"], p["leave"], p["leave_time"], s.a, s.b, (s.x * s.W, s.y * s.H, s.w, s.h), size, dt)

    def sign(s, on, line, words, path):
        from PIL import Image, ImageDraw
        S, p, b, w, h = 4, s.p, s.p["button"], s.w, s.h

        def rgba(c):
            q, a = rgb(c)
            return tuple(round(v * 255) for v in (*q[::-1], a))
        im = Image.new("RGBA", (round(w * S), round(h * S)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = (h / 2 if p["radius"] is None else p["radius"] * h) * S
        if p["border"]:
            d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), r, fill=rgba(p["ground"]), outline=rgba(p["border"][1]), width=round(p["border"][0] * S))
        else:
            d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), r, fill=rgba(p["ground"]))
        x0, cy = p["pad"][0], h / 2
        if b:
            bh, y0 = b["height"], (h - b["height"]) / 2
            ground, col = (b["ground_after"], b["colour_after"]) if on else (b["ground"], b["colour"])
            d.rounded_rectangle((x0 * S, y0 * S, (x0 + s.bw) * S, (y0 + bh) * S), (bh / 2 if b["radius"] is None else b["radius"] * bh) * S, fill=rgba(ground))
            icon, bx, u = b["icon_after"] if on else b["icon"], x0 + bh * .65, bh / 60
            if icon == "bell":
                c = rgba(col)
                e = lambda *v: [(bx + v[i] * u) * S if i % 2 == 0 else (cy + v[i] * u) * S for i in range(len(v))]
                d.pieslice(e(-9, -13, 9, 5), 180, 360, fill=c)
                d.polygon(e(-9, -4, 9, -4, 9.5, 4, 13, 8, -13, 8, -9.5, 4), fill=c)
                d.pieslice(e(-4.2, 5.6, 4.2, 14), 0, 180, fill=c)
                d.ellipse(e(-2, -15.5, 2, -11.5), fill=c)
            elif icon == "play":
                bx -= u
                d.rounded_rectangle([(bx - 15 * u) * S, (cy - 10.5 * u) * S, (bx + 15 * u) * S, (cy + 10.5 * u) * S], int(5.6 * u * S), fill=rgba(col))
                d.polygon([(bx - 4 * u) * S, (cy - 6 * u) * S, (bx - 4 * u) * S, (cy + 6 * u) * S, (bx + 6.4 * u) * S, cy * S], fill=rgba(ground))
            elif icon:
                g = Image.open(path(icon)).convert("RGBA")
                k = 30 * u * S / max(g.size)
                g = g.resize((round(g.width * k), round(g.height * k)), Image.LANCZOS)
                im.alpha_composite(g, (round(bx * S - g.width / 2), round(cy * S - g.height / 2)))
        a = np.asarray(im.resize((round(w * 2), round(h * 2)), Image.LANCZOS)).astype(np.float32)[..., [2, 1, 0, 3]] / 255
        a[..., :3] *= a[..., 3:]

        def word(g, x, size, c):
            y = cy + size * .36
            m = cv2.warpAffine(g["m"], np.float32([[1, 0, x * 2 - g["ox"]], [0, 1, y * 2 - g["base"]]]), (a.shape[1], a.shape[0]))[..., None]
            col, cover = rgb(c)
            a[...] = a * (1 - m * cover) + np.float32([*col, 1]) * m * cover
        if b:
            word(words[on], x0 + (s.left if b["icon"] or b["icon_after"] else (s.bw - words[on]["w"]) / 2), b["size"], b["colour_after" if on else "colour"])
        if line:
            word(line, x0 + (s.bw + p["pad"][1] if b else 0), p["size"], p["colour"])
        return a

    @staticmethod
    def cursor():
        """the arrow of a mouse, black with a white edge"""
        from PIL import Image, ImageDraw
        S = 8
        im = Image.new("RGBA", (52 * S, 56 * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        q = [(x * S, y * S) for x, y in [(7, 7), (43, 20.5), (26.5, 27), (20, 44)]]
        d.line(q + [q[0], q[1]], fill=(255, 255, 255, 255), width=int(6.4 * S), joint="curve")
        for x, y in q:
            d.ellipse((x - 3.2 * S, y - 3.2 * S, x + 3.2 * S, y + 3.2 * S), fill=(255, 255, 255, 255))
        d.polygon(q, fill=(14, 14, 16, 255))
        a = np.asarray(im.resize((104, 112), Image.LANCZOS)).astype(np.float32)[..., [2, 1, 0, 3]] / 255
        a[..., :3] *= a[..., 3:]
        return a

    def draw(s, o, t):
        if not s.a <= t < s.b:
            return
        u, H, p = t - s.a, s.H, s.p
        a, dx, dy, k, go = s.way.at(t)
        if p["enter"] == "rise" and p["enter_time"]:         # from below the frame, growing
            k *= .55 + .45 * out5(u / p["enter_time"])
        cx, cy = s.x * s.W + dx, s.y * H + dy
        on = ss(u, s.press + .02, s.press + .15) if s.on is not None else 0
        dip = math.exp(-((u - s.press) / .05) ** 2) if s.on is not None else 0
        lay(o, s.off if on <= 0 else s.on if on >= 1 else s.off * (1 - on) + s.on * on, cx, cy, k * (1 - .012 * dip) / 2, a, go)
        if s.arrow is None or u <= s.come:
            return
        bx, by = s.x * s.W - s.w / 2 + p["pad"][0] + s.bw * .73, s.y * H + s.h * .19
        m, v = ss(u, s.come, s.press - .10), in3((u - s.go) / .42)
        x, y = bx + 70 * (1 - m) + 12 * math.sin(m * math.pi) - 190 * v, by + (H * 1.04 - by) * (1 - m)
        y += (H * 1.06 - by) * v
        if y < H + 40:
            lay(o, s.arrow, x + 14, y + 16, (1 - .10 * dip) * .49)


# ---------------------------------------------------------------- a light tube behind the person
class Stage:
    """a light tube runs from right to left behind the person and pulls a dark screen with a thin bright upper edge"""
    def __init__(s, t, d, size):
        s.t, s.d, s.W, s.H = t, d["time"], *size
        W, H = size
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        top, mid = d["top"]
        c = H * (mid - (mid - top) * ((x / W - .505) / .5) ** 2)
        s.col = {k: np.float32(rgb(d[k])[0]) for k in ("screen", "line", "tube", "glow")}
        s.below = np.clip((y - c) / 1.6 + .5, 0, 1)
        g = np.exp(-(((x / W - d["spot"][0]) / .42) ** 2 + ((y / H - d["spot"][1]) / .62) ** 2))
        s.screen = (s.col["screen"][None, None] * (.55 + .85 * g[..., None])).astype(np.float32)
        q = np.abs(y - c - 1)
        s.line = (np.exp(-(q / 1.5) ** 2) * .80 + np.exp(-(q / 7) ** 2) * .16 + np.exp(-q / 34) * .05).astype(np.float32)
        s.x, s.y, s.c, s.opaque = x, y, c, np.clip(.90 + .10 * (x / W), 0, .985)

    def tube(s, t):
        return s.W * (1.02 - 1.06 * (t - s.t) / s.d)

    def room(s, o, t):
        if t < s.t:
            return o
        tx = s.tube(t)
        done = tx < -80
        k = s.below if done else s.below * np.clip((s.x - tx) / 6, 0, 1)
        a = (k * s.opaque)[..., None]
        o = o * (1 - a) + s.screen * a
        o = o + (s.line if done else s.line * np.clip((s.x - tx) / 6, 0, 1))[..., None] * s.col["line"]
        if not done:
            d = s.x - tx
            b = np.clip((s.y - s.c + 10) / 10, 0, 1)
            core = np.clip((13 - np.abs(d)) / 2.5, 0, 1) * b
            glow = (np.exp(-np.abs(d) / 26) * .75 + np.exp(-np.abs(d) / 120) * .16) * b + np.where(d > 0, np.exp(-np.maximum(d, 0) / 300) * .08, 0) * b
            o = o * (1 - core[..., None]) + core[..., None] * s.col["tube"] + (glow * (1 - core))[..., None] * s.col["glow"]
        return o.astype(np.float32)

    def on_person(s, a, t):
        """the light the tube throws on the edges of the person while it passes"""
        if not s.t <= t < s.t + s.d + .1:
            return None
        e = np.clip(a - cv2.GaussianBlur(a, (0, 0), 14), 0, 1)
        return ((e * 1.3 + a * .05) * np.exp(-np.abs(s.x - s.tube(t)) / 170))[..., None] * s.col["glow"] * .55


# ---------------------------------------------------------------- the finish over the picture
class Finish:
    """grade of footage, vignette, glow, grain: all off in the plain style"""
    def __init__(s, style, size):
        s.f, s.c, (s.W, s.H), s.v, s.z = style["finish"], style["clip"], size, None, None

    def grade(s, o):
        c = s.c
        if c["power"] == 1 and c["sat"] == 1 and c["soften"] >= 1 and list(c["gain"]) == [1, 1, 1]:
            return o
        x = np.arange(256, dtype=np.float32)[:, None] / 255
        y = shoulder(np.power(x, c["power"]) * np.float32(c["gain"][::-1])[None], c["soften"])
        q = cv2.LUT(o, y.astype(np.float32)[:, None, :])
        g = np.float32([.0722, .7152, .2126])
        q = cv2.transform(q, np.eye(3, dtype=np.float32) * c["sat"] + (1 - c["sat"]) * np.tile(g, (3, 1)))
        return np.uint8(np.clip(q * 255 + .5, 0, 255))

    def draw(s, o, n):
        """n = number of the picture: the grain lives"""
        f = s.f
        if not (f["grain"] or f["glow"] or f["vignette"]):
            return o
        o = o.astype(np.float32)
        if f["glow"]:
            h = cv2.resize(np.maximum(o - f["glow_from"] * 255, 0), (s.W // 4, s.H // 4), interpolation=cv2.INTER_AREA)
            o = o + cv2.resize(cv2.GaussianBlur(h, (0, 0), min(s.W, s.H) * .008), (s.W, s.H), interpolation=cv2.INTER_LINEAR) * f["glow"] * 2
        if f["vignette"]:
            if s.v is None:
                y, x = np.mgrid[0:s.H, 0:s.W].astype(np.float32)
                r = np.sqrt((((x / s.W - .5) / .72) ** 2 + ((y / s.H - .5) / .72) ** 2))
                t = np.clip((r - .42) / .58, 0, 1)
                s.v = (1 - f["vignette"] * t * t * (3 - 2 * t)).astype(np.float32)[..., None]
            o = o * s.v
        if f["grain"]:
            o = o + grain(s, n) * f["grain"]
        return np.uint8(np.clip(o + .5, 0, 255))


def shoulder(y, soften, k=.62):
    """the brightest parts bend softly towards `soften` instead of being cut off"""
    return np.where(y > k, k + (soften - k) * (1 - np.exp(-(y - k) / (soften - k))), y) if soften < 1 else y


def grain(s, n):
    """three fields, turned and mirrored, so that it never stands still; about -1 to 1"""
    if s.z is None:
        rng = np.random.default_rng(7)
        s.z = [(cv2.resize(rng.random((2, s.H // 2, s.W // 2), np.float32).sum(0) - 1, (s.W, s.H), interpolation=cv2.INTER_NEAREST) + rng.random((s.H, s.W), np.float32) - .5)[..., None] for _ in range(3)]
    z, j = s.z[n % 3], n // 3 % 4
    return z if j == 0 else z[::-1] if j == 2 else z[:, ::-1] if j == 3 else z[::-1, ::-1]
