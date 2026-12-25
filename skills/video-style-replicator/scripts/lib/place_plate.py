"""The channel's recurring place (a monitor on a desk in the dark, a table, a room) as one composed picture, made once.

    python source.py place --back CLIP.mp4@2.6 --desk WOOD.jpg --out project/assets_src/place.jpg
        [--screen 890,440,1920,1080] [--size 3700x2084] [--night 0.8] [--blur 9] [--tint cool-warm|warm-cool|none] [--no-monitor]

No free photo shows the place of the reference with room for a picture on its screen. What works: a frame of the SUBJECT'S OWN
footage (its shop, its office, its street) pushed to night and out of focus, a real table surface laid in perspective under
it, and a plain monitor. The film then plays on that screen for as long as the channel does it.
--back    a picture, or VIDEO@SECONDS        --desk   a photo of a surface seen from above (wood, stone); without it the back goes on
--night   0 = as filmed, 1 = black walls, only the lamps stay       --screen   x,y,w,h of the monitor's picture on the plate
Writes the plate and <plate>.json ({"screen": [x, y, w, h], "size": [w, h]}): place the film's picture with these numbers."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def picture(src):
    import cv2
    import numpy as np
    m = re.fullmatch(r"(.+)@([\d.]+)", str(src))
    if not m:
        im = cv2.imdecode(np.fromfile(str(src), np.uint8), cv2.IMREAD_COLOR)
    else:
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", m[2], "-i", m[1], "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
        im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
    if im is None:
        sys.exit(f"cannot read {src}")
    return im


def main(argv=None):
    ap = argparse.ArgumentParser(prog="source.py place", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--back", required=True); ap.add_argument("--desk"); ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="3700x2084"); ap.add_argument("--screen"); ap.add_argument("--night", type=float, default=.8)
    ap.add_argument("--blur", type=float, default=9); ap.add_argument("--tint", choices=["cool-warm", "warm-cool", "none"], default="cool-warm")
    ap.add_argument("--no-monitor", action="store_true")
    a = ap.parse_args(argv)
    import cv2
    import numpy as np
    W, H = (int(v) for v in a.size.lower().split("x")); k = W / 3700; rng = np.random.default_rng(3)
    X, Y, SW, SH = ((int(v) for v in a.screen.split(",")) if a.screen else (round(890 * k), round(H * .211), round(1920 * k), round(1080 * k)))
    b = picture(a.back); f = max(W / b.shape[1], H / b.shape[0])                       # fill the plate, never stretched
    b = cv2.resize(b, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC); y0, x0 = (b.shape[0] - H) // 2, (b.shape[1] - W) // 2
    b = cv2.GaussianBlur(b[y0:y0 + H, x0:x0 + W].astype("f4"), (0, 0), max(.1, a.blur * k)) / 255
    g = b.mean(-1, keepdims=True); n = float(np.clip(a.night, 0, 1)); c = g * .62 * n + b * (1 - .62 * n)                 # colours sink with the light
    c = c * (1 - n) + n * (.04 + .20 * c ** 1.5 + 3.3 * np.clip(c - .80, 0, 1) ** 1.2)                                       # walls sink, lamps stay
    if a.tint != "none":
        x = np.linspace(0, 1, W, dtype="f4")[None, :, None]; x = 1 - x if a.tint == "warm-cool" else x
        cool, warm = np.array([1.14, .95, .90], "f4"), np.array([.95, .94, 1.12], "f4"); c = c * (cool * (1 - x) + warm * x)                # B, G, R
    yy, xx = np.mgrid[0:H, 0:W].astype("f4"); C = X + SW / 2; hy = min(H * .92, Y + SH + 70 * k)
    if a.desk:
        w = picture(a.desk); h0, w0 = w.shape[:2]
        if h0 > w0: w = cv2.rotate(w, cv2.ROTATE_90_CLOCKWISE); h0, w0 = w0, h0
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w0, 0], [w0, h0], [0, h0]]),
                                        np.float32([[-250 * k, hy], [W + 250 * k, hy], [W + 2300 * k, H + 260 * k], [-2300 * k, H + 260 * k]]))
        d = cv2.warpPerspective(w, M, (W, H), flags=cv2.INTER_CUBIC).astype("f4") / 255
        glow = np.exp(-(((xx - C) / (1000 * k)) ** 2 + ((yy - hy - 40 * k) / (260 * k)) ** 2))[..., None]                                   # the screen lights the desk before it
        d = d * ((1 - .7 * n) + glow * .9)
        m = cv2.GaussianBlur((yy >= hy).astype("f4"), (0, 0), 1.6)[..., None]; c = c * (1 - m) + d * m
        c = c * (1 - .6 * np.exp(-((yy - hy) / (5 * k)) ** 2)[..., None])

    def poly(p, col, blur=0, al=1.0):
        nonlocal c
        q = np.zeros((H, W), "f4"); cv2.fillPoly(q, [np.int32(np.array(p) * 16)], 1, cv2.LINE_AA, 4)
        q = (cv2.GaussianBlur(q, (0, 0), blur * k) if blur else q)[..., None] * al; c = c * (1 - q) + np.array(col, "f4") * q

    def rrect(x0, y0, x1, y1, r):
        t = np.linspace(0, np.pi / 2, 12); s, o = r * np.sin(t), r * np.cos(t)
        return [*zip(x1 - r + s, y0 + r - o), *zip(x1 - r + o, y1 - r + s), *zip(x0 + r - s, y1 - r + o), *zip(x0 + r - o, y0 + r - s)]
    if not a.no_monitor:
        B = Y + SH; foot = min(H - 60 * k, B + 446 * k); u = k * 1.0
        poly([(C - 420 * u, foot - 66 * u), (C + 420 * u, foot - 66 * u), (C + 520 * u, foot + 64 * u), (C - 520 * u, foot + 64 * u)], (0, 0, 0), 34, .8)      # shadow of the foot
        poly([(C - 260 * u, foot - 266 * u), (C + 260 * u, foot - 266 * u), (C + 338 * u, foot), (C - 338 * u, foot)], (.135, .13, .135))
        poly([(C - 260 * u, foot - 266 * u), (C + 260 * u, foot - 266 * u), (C + 285 * u, foot - 176 * u), (C - 285 * u, foot - 176 * u)], (.05, .05, .052), 22, .9)
        poly([(C - 338 * u, foot), (C + 338 * u, foot), (C + 336 * u, foot + 14 * u), (C - 336 * u, foot + 14 * u)], (.035, .034, .036))
        poly([(C - 236 * u, B + 90 * u), (C + 236 * u, B + 90 * u), (C + 236 * u, foot - 250 * u), (C - 236 * u, foot - 250 * u)], (.022, .022, .024))
        poly(rrect(X - 90 * u, Y - 60 * u, X + SW + 90 * u, B + 160 * u, 40 * u), (.23, .22, .22), 90, .55)                                             # light on the air behind
        poly(rrect(X - 24 * u, Y - 24 * u, X + SW + 24 * u, B + 118 * u, 22 * u), (.17, .17, .18)); poly(rrect(X - 18 * u, Y - 18 * u, X + SW + 20 * u, B + 116 * u, 18 * u), (.055, .054, .06))
        poly([(X - 18 * u, B + 14 * u), (X + SW + 20 * u, B + 14 * u), (X + SW + 20 * u, B + 100 * u), (X - 18 * u, B + 100 * u)], (.085, .082, .088))
        poly([(X, Y), (X + SW, Y), (X + SW, B), (X, B)], (.02, .02, .022))                                                       # the screen, off
    r = np.sqrt(((xx - C) / (W * .60)) ** 2 + ((yy - H * .46) / (H * .74)) ** 2)
    c = c * np.clip(1.18 - .95 * n * r ** 2.2, .12, 1)[..., None] + rng.normal(0, .0035, (H, W, 1)).astype("f4")
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".jpg", (np.clip(c, 0, 1) * 255).astype("u1"), [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tofile(str(out))
    out.with_suffix(".json").write_text(json.dumps({"screen": None if a.no_monitor else [X, Y, SW, SH], "size": [W, H], "back": str(a.back), "desk": a.desk}, indent=1), encoding="utf-8")
    print(f"-> LOOK at {out} ({W}x{H}); " + ("no monitor" if a.no_monitor else f"its screen is at x {X}, y {Y}, {SW}x{SH}")); return 0


if __name__ == "__main__":
    sys.exit(main())
