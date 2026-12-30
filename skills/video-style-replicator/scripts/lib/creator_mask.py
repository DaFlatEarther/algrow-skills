"""creator_mask.py - the mask of the person for scripts/creator.py: only loaded when something must pass behind them, or when they asked for another light
(natural: false). The model is Robust Video Matting. It is GPL-3 and therefore not in this skill: help() says where it comes from and where it goes.
Everything else of creator mode works without it."""
import hashlib
import json
import os
import time
from pathlib import Path

import cv2
import numpy as np

from creator_draw import grain, shoulder
from creator_media import THREADS, Reader, die, imread, imwrite
from creator_style import STATE

NAME = "rvm_mobilenetv3_fp32.onnx"
URL = f"https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/{NAME}"
FINE = 720                                                   # the size the mask is worked out at: 480 is twice as quick but loses spread fingers


def model(style):
    """the file of the model, or None"""
    said = style["mask"]["model"]
    for f in [style.path(said)] if said else [os.environ.get("VSR_RVM"), STATE / "models" / NAME]:
        if f and Path(f).is_file():
            return Path(f)
    return None


def help(why):
    return (f"{why}: this needs the mask of the person, and its model is not here.\n"
            f"  Download {URL} (14 MB, Robust Video Matting, licence GPL-3)\n"
            f"  and save it as {STATE / 'models' / NAME} (or name the file in creator.json, \"mask\": {{\"model\": ...}}).\n"
            f"  Without it: take `behind` and `stage` out and leave `natural` true. The person, captions, cards, window and effects need no mask.")


class Matte:
    """soft mask of the person, one small PNG a picture, kept: a take is worked out once"""
    def __init__(s, src, work, style):
        s.src, s.style, s.net = src, style, None
        s.d = Path(work) / f"matte{FINE}_{hashlib.md5(f'{Path(src).name}{Path(src).stat().st_size}'.encode()).hexdigest()[:8]}"          # another take has its own
        s.d.mkdir(parents=True, exist_ok=True)

    def f(s, n):
        return s.d / f"{n:07d}.png"

    def missing(s, a, b):
        return [n for n in range(a, b) if not s.f(n).exists()]

    def start(s):
        m = model(s.style)
        if not m:
            die(help("the mask"))
        try:
            import onnxruntime as ort
        except ImportError:
            die("the mask of the person needs onnxruntime: pip install onnxruntime")
        o = ort.SessionOptions()
        o.intra_op_num_threads, o.log_severity_level = THREADS, 3
        s.net = ort.InferenceSession(str(m), o, providers=[p for p in ("CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()])

    def need(s, a, b, say=print, warm=8):
        """the masks of these pictures; the net looks at a few pictures before the first one, it remembers what moves"""
        miss = s.missing(a, b)
        if not miss:
            return
        s.net or s.start()
        runs, i = [], 0
        while i < len(miss):
            j = i
            while j + 1 < len(miss) and miss[j + 1] - miss[j] <= 4:
                j += 1
            runs.append((miss[i], miss[j] + 1))
            i = j + 1
        t0, done = time.time(), 0
        for x, y in runs:
            x0 = max(0, x - warm)
            r, R = [np.zeros((1, 1, 1, 1), np.float32)] * 4, Reader(s.src, x0)
            ratio = np.array([min(1., FINE / max(R.w, R.h))], np.float32)
            for n in range(x0, y):
                f = R.read()
                if f is None:
                    break
                g = f[..., ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255
                for _ in range(4 if n == x0 else 1):
                    _, p, *r = s.net.run(None, dict(src=g, r1i=r[0], r2i=r[1], r3i=r[2], r4i=r[3], downsample_ratio=ratio))
                if n < x:
                    continue
                imwrite(s.f(n), np.uint8(np.clip(p[0, 0], 0, 1) * 255 + .5), [cv2.IMWRITE_PNG_COMPRESSION, 3])
                done += 1
                if done % 60 == 0:
                    say(f"   mask of the person: {done} of {len(miss)} pictures, {(time.time() - t0) / done:.2f} s each", flush=True)
            R.close()

    def get(s, n):
        return imread(s.f(n), cv2.IMREAD_GRAYSCALE)


# ---------------------------------------------------------------- a better edge
def lum(a):
    return cv2.transform(a, np.float32([[.0722, .7152, .2126]]))


def ss_(x, a, b):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def ellipse(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def hands(size, x0, y0, face):
    """where hands can be: beside the head the mask alone decides, the wall there can have skin colours"""
    X, Y = np.arange(x0, x0 + size[0], dtype=np.float32), np.arange(y0, y0 + size[1], dtype=np.float32)
    return np.maximum(np.clip((np.abs(X - face["ex"]) / face["w"] - 1.5) / .4, 0, 1)[None], np.clip((Y - face["ey"] - .85 * face["w"]) / (.25 * face["w"]), 0, 1)[:, None])


def edges(a, img, a2, img2, box, face):
    """fast hands are half lost by the mask: skin close to the person belongs to the person. A bright wall shines through the edge of the hair: there the
    mask is a little tighter. a, img = the box of the picture at full size; a2, img2 = the whole picture at half size (for the wall around)"""
    x0, y0, x1, y1 = box
    s8 = (a2.shape[1] // 4, a2.shape[0] // 4)

    def up(m):
        return cv2.warpAffine(m, np.float32([[8, 0, 3.5 - x0], [0, 8, 3.5 - y0]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    lo = cv2.resize(a2, s8, interpolation=cv2.INTER_AREA)
    n = np.clip(cv2.GaussianBlur(cv2.dilate(lo, np.ones((9, 9), np.uint8)), (0, 0), 1.5) * 1.4 - .2, 0, 1)
    light, w = lum(cv2.resize(img2, s8, interpolation=cv2.INTER_AREA).astype(np.float32)) / 255, 1 - lo
    behind = cv2.GaussianBlur(light * w, (0, 0), 7) / (cv2.GaussianBlur(w, (0, 0), 7) + .02)
    K = up(np.clip((behind - .22) / .30, 0, 1))
    k = .05 + .65 * K
    a = np.clip((a - k) / (1. - k) * (1 + .12 * k), 0, 1)
    if face is None:
        return a.astype(np.float32), (1 - K * (1 - a) * .85).astype(np.float32)
    # skin by its shares of red and blue: a yellow lamp has no blue, brown walls are darker, pale walls have less red
    b, g, r = cv2.split(cv2.GaussianBlur(img, (0, 0), 1).astype(np.float32))
    G = np.maximum(g, 8)
    r = r / G
    s = np.clip((r - 1.14) / .09, 0, 1) * np.clip((b / G - .80 + .9 * np.clip(r - 1.27, 0, .3)) / .12, 0, 1) * np.clip((g - 88) / 22, 0, 1)
    s = cv2.medianBlur(cv2.morphologyEx(np.uint8(s * 255), cv2.MORPH_CLOSE, ellipse(13)), 5)
    _, lab, st, _ = cv2.connectedComponentsWithStats(np.uint8(s > 60), connectivity=4)
    keep = st[:, 4] > 2500
    keep[0] = False
    s = cv2.blur(np.float32(keep)[lab], (5, 5)) * s.astype(np.float32) / 255 * hands((x1 - x0, y1 - y0), x0, y0, face)
    a = np.maximum(a, cv2.GaussianBlur(s, (0, 0), 1.2) * up(n)).astype(np.float32)
    return a, (1 - K * (1 - a) * .85).astype(np.float32)     # 2nd = the old bright wall taken out of the soft edge of the person


class Plate:
    """the empty room: a locked camera sees every place of the wall sooner or later without the person. The wall between the fingers, the soft edge of a
    hand, a lamp behind an arm are then known, not guessed. b = the room (take size), ok = how sure (0 where it was never seen, where something moves:
    chair, shadow, a camera that shakes)"""
    def __init__(s, src, matte, wanted):
        f = matte.d / "plate.npz"
        if f.exists():
            z = np.load(f)
            s.b, s.ok = z["b"], z["ok"]
            return
        have = sorted(n for n in (int(x.stem) for x in matte.d.glob("*.png")) if wanted[0][0] <= n < wanted[-1][1])
        if len(have) < 400:                                  # a new take: single pictures spread over all of it
            al = [n for a, b in wanted for n in range(a, b)]
            have = sorted(set(al[i] for i in np.linspace(0, len(al) - 1, 40).astype(int)))
            for n in have:
                matte.need(n, n + 1, lambda *_, **__: None, 0)
        pick = [have[i] for i in np.linspace(0, len(have) - 1, min(44, len(have))).astype(int)]
        F, M = [], []
        for n in pick:
            R = Reader(src, n)
            g = R.read()
            R.close()
            F.append(g)
            M.append(cv2.dilate(cv2.resize(matte.get(n), (g.shape[1], g.shape[0])), np.ones((25, 25), np.uint8)) > 6)
        F, M = np.stack(F), np.stack(M)
        k = (~M).sum(0)
        h, w = k.shape
        b, dev = np.zeros((h, w, 3), np.uint8), np.zeros((h, w), np.float32)

        def mid(x, i):
            return np.take_along_axis(x, i[None], 0)[0]
        for y in range(0, h, 60):                            # the middle value of the pictures in which the place is free
            q, m, c = F[:, y:y + 60].astype(np.int16), M[:, y:y + 60], np.maximum(k[y:y + 60] - 1, 0)
            q[m] = 999
            v = mid(np.sort(q, 0), np.repeat((c // 2)[..., None], 3, -1))
            e = np.abs(q - v).max(-1)
            e[m] = 999
            b[y:y + 60] = np.where(c[..., None] > 0, v, 0)
            dev[y:y + 60] = mid(np.sort(e, 0), c * 4 // 5)
        ok = cv2.erode(np.float32(k > 3), np.ones((7, 7), np.uint8)) * (1 - np.clip((dev - 9) / 14, 0, 1))
        s.b, s.ok = b, np.uint8(cv2.blur(ok, (5, 5)) * 255)
        np.savez_compressed(f, b=s.b, ok=s.ok)

    def person(s, img, a, rim, A, skin, face):
        """img, a = the person's box; -> the same without the wall: what looks like the empty room IS the room, what can not be the room is the person (no
        holes in fingers), and the soft edge loses the colour of the wall"""
        size = (img.shape[1], img.shape[0])
        B = cv2.warpAffine(s.b, A, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        sure = cv2.warpAffine(s.ok, A, size, flags=cv2.INTER_LINEAR).astype(np.float32) / 255
        I = img.astype(np.float32)
        J = cv2.GaussianBlur(I, (0, 0), .9)
        far = np.minimum(np.abs(B - np.float32(skin)).max(-1), np.abs(B - 18).max(-1))
        ok = sure * np.clip((far - 22) / 30, 0, 1)           # only where the wall can not be taken for skin or black cloth
        k = (J * B).sum(-1) / np.maximum((B * B).sum(-1), 1)
        left = np.abs(J - B * k[..., None]).max(-1)
        hand = hands(size, 0, 0, face)
        near = cv2.blur(cv2.dilate(cv2.resize(a, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA), np.ones((5, 5), np.uint8)), (3, 3))
        near = np.clip(cv2.resize(near, size, interpolation=cv2.INTER_LINEAR) * 1.6 - .4, 0, 1)
        # a shadow keeps the colour of the wall and is never very dark, a hand is not like that
        a = np.maximum(a, cv2.medianBlur(np.uint8(ok * np.maximum(ss_(left, 20, 42), 1 - ss_(k, .38, .55)) * near * hand * 255), 5).astype(np.float32) / 255)
        d = np.abs(J - B).max(-1)
        a = a * (1 - cv2.medianBlur(np.uint8(ok * (1 - ss_(d, 12, 40)) * 255), 5).astype(np.float32) / 255)
        core = cv2.erode(np.float32(a > .97), ellipse(13))   # the colour of the person just inside: how much of it is in a pixel of the edge?
        n = cv2.GaussianBlur(core, (0, 0), 9)
        D = cv2.GaussianBlur(I * core[..., None], (0, 0), 9) / np.maximum(n, 1e-3)[..., None] - B
        q = (D * D).sum(-1)
        e = np.clip(((I - B) * D).sum(-1) / np.maximum(q, 1), 0, 1)
        w = sure * np.clip(n / .03 - .3, 0, 1) * ss_(np.sqrt(q), 40, 80) * (1 - core)
        a = a * (1 - w) + np.minimum(a, e) * w
        shut = cv2.morphologyEx(cv2.resize(np.uint8(a > .5) * 255, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.MORPH_CLOSE, ellipse(19))
        shut = cv2.resize(shut, size, interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
        a = np.maximum(a, shut * sure * ss_(d, 24, 46) * hand)       # a crack inside an arm that is not the wall is closed
        band = (sure * ((a > .01) & (a < .985)))[..., None]
        F = np.clip(B + (I - B) / np.maximum(a, .3)[..., None], 0, 255)
        return np.uint8(np.clip(I + (F - I) * band + .5, 0, 255)), a.astype(np.float32), (rim + (1 - rim) * ok * .5).astype(np.float32)

    def room(s, img2, a2, A2):
        size = (img2.shape[1], img2.shape[0])
        B = cv2.warpAffine(s.b, A2, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        ok = cv2.warpAffine(s.ok, A2, size, flags=cv2.INTER_LINEAR).astype(np.float32) / 255
        o = ok[..., None]
        return np.uint8(img2 * (1 - o) + B * o + .5), a2 * (1 - ok)


def free(a, img, at, r):
    """light that is strongly yellow is a lamp, never the person; and the thin mixed line around it neither"""
    x = cv2.GaussianBlur(img[..., 1].astype(np.float32) - img[..., 0], (0, 0), 1) / 255
    k = ss_(x, at - .03, at + .07)
    return a * (1 - np.maximum(k, cv2.dilate(k, np.ones((r, r), np.uint8)) * ss_(x, at - .15, at - .05))).astype(np.float32)


# ---------------------------------------------------------------- natural: false, another light: only light and colour, the person's shape is never touched
def bgr(v):
    return v[::-1] if v else v


class Light:
    """the grade of person and room (`light` in creator.json, what belongs to one take in the look file of the plan)"""
    def __init__(s, d, src, size):
        s.d, (s.sw, s.sh), (s.W, s.H), s.cache, s.z = d, src, size, {}, None

    def lut(s, power, gain, lift, soften, dark=None):
        x = np.arange(256, dtype=np.float32)[:, None] / 255
        G = np.float32(bgr(gain))[None]
        if dark:                                             # black cloth and a chair are cool like the room, skin stays warm
            w = np.clip((x - .06) / .26, 0, 1)
            w = w * w * (3 - 2 * w)
            G = np.float32(bgr(dark))[None] * (1 - w) + G * w
        return shoulder(np.power(x, power) * G + lift, soften).astype(np.float32)[:, None, :]

    def of_person(s):
        p = s.d["person"]
        return s.lut(p["power"], p["gain"], p["lift"], p["soften"], p["dark"])

    def edge(s):
        if "edge" not in s.cache:
            e, W, H = s.d["edge"], s.W, s.H
            y, x = np.mgrid[0:H, 0:W].astype(np.float32)
            r = np.sqrt(((x / W - .47) / .72) ** 2 + ((y / H - .44) / .80) ** 2)
            t = np.clip((r - e["start"]) / (1.02 - e["start"]), 0, 1)
            m, b = 1 - e["amount"] * t * t * (3 - 2 * t), np.clip((y / H - .72) / .28, 0, 1)
            s.cache["edge"] = (m * (1 - e["bottom"] * b * b)).astype(np.float32)
        return s.cache["edge"]

    def pools(s, A, size):
        """the light on the wall, seen through the framing A (take -> picture)"""
        W, H = s.W, s.H
        small, dim = np.zeros((H // 8, W // 8, 3), np.float32), np.ones((H // 8, W // 8), np.float32)
        y, x = np.mgrid[0:H // 8, 0:W // 8].astype(np.float32)
        Ai, X, Y = cv2.invertAffineTransform(A), x * 8 + 4, y * 8 + 4
        sx, sy = (Ai[0, 0] * X + Ai[0, 1] * Y + Ai[0, 2]) / s.sw, (Ai[1, 0] * X + Ai[1, 1] * Y + Ai[1, 2]) / s.sh

        def spot(p):
            return np.exp(-(((sx - p["at"][0]) / p["r"][0]) ** 2 + ((sy - p["at"][1]) / p["r"][1]) ** 2))
        for p in s.d["pool"]:
            small += spot(p)[..., None] * np.float32(bgr(p["colour"]))
        for p in s.d["shade"]:
            dim *= 1 - p["amount"] * spot(p)
        return cv2.resize(small, size, interpolation=cv2.INTER_CUBIC), cv2.resize(dim, size, interpolation=cv2.INTER_CUBIC)[..., None]

    def person(s, img, face):
        p = s.d["person"]
        k = "p" + json.dumps(p)
        if k not in s.cache:
            s.cache[k] = s.of_person()
        o = cv2.LUT(img, s.cache[k]).astype(np.float32)
        if p["sat"] != 1:
            g = np.float32([.0722, .7152, .2126])
            o = cv2.transform(o, np.eye(3, dtype=np.float32) * p["sat"] + (1 - p["sat"]) * np.tile(g, (3, 1)))
        if p["hold"]:                                        # a limit for strong skin colour
            x3 = cv2.split(o.astype(np.float32))
            mx, mn = cv2.max(cv2.max(x3[0], x3[1]), x3[2]), cv2.min(cv2.min(x3[0], x3[1]), x3[2])
            c, h0 = mx - mn, p["hold"] * np.maximum(mx, .02)
            u, y = np.where(c > h0, (h0 + (c - h0) * .35) / np.maximum(c, 1e-4), 1)[..., None], lum(o)[..., None]
            o = y + (o - y) * u
        a = s.d["key"]["amount"]
        if a and face:                                       # the light of the lamp side: smooth and wide, follows the framing, not the features
            x = (np.arange(o.shape[1], dtype=np.float32) - face["ex"]) / face["w"] * (1 if s.d["key"]["side"] == "left" else -1)
            t = np.clip((x + .75) / 1.9, 0, 1)
            o = o * (1.05 - a * t * t * (3 - 2 * t) * 1.05)[None, :, None].astype(np.float32)
        k = s.d["sharp"]
        if k:
            y = lum(o)
            o = o + ((y - cv2.GaussianBlur(y, (0, 0), 1.5)) * k)[..., None]
        return o

    def room(s, img, a, A):
        """img and a at half size (the wall is soft anyway), A = the framing at full size; comes back at full size"""
        r, f = s.d["room"], img.astype(np.float32) / 255
        if r["soft"]:                                        # the wall a little out of focus, without the person bleeding into it
            k, w = r["soft"] / 2, 1 - a
            b, n = cv2.GaussianBlur(f * w[..., None], (0, 0), k), cv2.GaussianBlur(w, (0, 0), k)
            f = np.where(n[..., None] > .05, b / np.maximum(n, .05)[..., None], f).astype(np.float32)
        y = np.clip(lum(f), 0, 1)
        d, m, h = r["split"]
        v = np.power(y, r["power"]) * r["gain"]
        v = r["cap"] * np.tanh(v / r["cap"])
        T = np.float32([bgr(r[k]) for k in ("dark", "dark", "mid", "light", "light")])
        lut = np.stack([np.interp(np.arange(256) / 255, np.float32([0, d, m, h, 1]), T[:, c]) for c in range(3)], -1).astype(np.float32)[:, None, :]
        o = cv2.LUT(cv2.merge([np.uint8(y * 255 + .5)] * 3), lut).astype(np.float32) * v[..., None]
        if r["keep"]:
            o = o * (1 - r["keep"]) + np.power(f, r["power"]).astype(np.float32) * r["gain"] * r["keep"]
        if r["lamp"]:                                        # a lamp that is really in the room keeps its own warm colour, only darker, so the edge of a hand in front of it never shows
            q = r["lamp"]
            bb, gg, _ = cv2.split(f)
            z = np.clip(((gg - bb) - q["from"]) / q["over"], 0, 1) * (1 - a)
            z = np.clip(np.maximum(cv2.GaussianBlur(z, (0, 0), 4), cv2.GaussianBlur(z, (0, 0), q.get("around", 18)) * 2.4), 0, 1)[..., None] * q["mix"]
            o = o * (1 - z) + cv2.LUT(np.uint8(np.clip(f * 255 + .5, 0, 255)), s.of_person()) * np.float32(bgr(q["colour"])) * z
        add, dim = s.pools(A, (s.W // 2, s.H // 2))
        return cv2.warpAffine((o * dim + add).astype(np.float32), np.float32([[2, 0, .5], [0, 2, .5]]), (s.W, s.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def finish(s, o, n, edge=1.):
        """dark edges, and a grain too soft to see, against bands in the dark wall"""
        m = s.edge()[..., None]
        m = m if edge == 1 else 1 - (1 - m) * edge
        return np.uint8(np.clip(o * m * 255 + grain(s, n) * s.d["dither"] * .8 + .5, 0, 255))


# ---------------------------------------------------------------- one picture, taken apart and put together again
def compose(g, m, Af, size, face, skin, plate, light, layers, thrown):
    """g = the picture of the take, m = its mask, Af = the framing (take -> film), face = in the film's picture (None: no face), light = None when the
    footage stays as it was filmed. layers(room, person's mask) draws what stands behind the person. -> 0-1"""
    W, H = size
    A2 = Af.copy() * .5
    A2[:, 2] -= .25
    small = (W // 2, H // 2)
    img2 = cv2.warpAffine(g, A2, small, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a2 = cv2.warpAffine(m, A2, small, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
    ys, xs = np.where(cv2.resize(a2, (W // 8, H // 8), interpolation=cv2.INTER_AREA) > .01)
    box = (max(0, xs.min() * 8 - 80), max(0, ys.min() * 8 - 80), min(W, xs.max() * 8 + 88), min(H, ys.max() * 8 + 88)) if len(xs) else (0, 0, 8, 8)
    X0, Y0, X1, Y1 = map(int, box)                           # the person is worked out only inside their own box
    Ab, bs = Af.copy(), (X1 - X0, Y1 - Y0)
    Ab[:, 2] -= (X0, Y0)
    img = cv2.warpAffine(g, Ab, bs, flags=cv2.INTER_LANCZOS4 if Af[0, 0] > 1 else cv2.INTER_LINEAR if Af[0, 0] < .6 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    a, rim = edges(cv2.warpAffine(m, Ab, bs, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255, img, a2, img2, (X0, Y0, X1, Y1), face)
    inbox = face and dict(face, ex=face["ex"] - X0, ey=face["ey"] - Y0)
    lamp = light and light.d["room"]["lamp"]
    if lamp:
        a, a2 = free(a, img, lamp["from"], 9), free(a2, img2, lamp["from"], 5)
    if plate and face:
        img, a, rim = plate.person(img, a, rim, Ab, skin, inbox)
    al = np.zeros((H, W), np.float32)
    al[Y0:Y1, X0:X1] = a
    if light:
        if plate and face:
            img2, a2 = plate.room(img2, a2, A2)
        o = layers(light.room(img2, a2, Af))
        p, k = light.person(img, inbox), a * rim
    else:                                                    # as filmed: only where something was laid over the room the person comes back on top of it
        o = cv2.warpAffine(g, Af, (W, H), flags=cv2.INTER_LANCZOS4 if Af[0, 0] > 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
        was = o[Y0:Y1, X0:X1].copy()
        o = layers(o)
        new = np.clip(np.abs(o[Y0:Y1, X0:X1] - was).max(-1) * 24, 0, 1)
        p, k = img.astype(np.float32) / 255, a * new
        a = k
    r = o[Y0:Y1, X0:X1]
    r[...] = r * (1 - a[..., None]) + p * k[..., None]
    glow = thrown(al)
    return o if glow is None else o + glow
