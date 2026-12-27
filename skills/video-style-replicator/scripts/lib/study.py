"""study.py - what a picture made in code is made of, in numbers, and our stills beside theirs. For ANY channel: it measures, it knows no style.

    drawn.py study  VIDEO@1:12,2:40 PICTURE ... [--out DIR]     line, colours, shadow, light of these pictures -> STUDY.json, study.jpg (the picture, 3 crops at full size, its colours)
    drawn.py study  VIDEO --motion 1:10-1:40                    how often a new drawing comes, how the camera moves, how long a shot lasts
    drawn.py beside STYLE --theirs A,B,C,D --ours a,b,c,d       match/beside.jpg (pairs), match/stranger.jpg (all of them mixed, only numbers on them), match/MATCH.md (to fill in)

All lengths are in points of a picture 1080 high, so theirs and ours can be compared. Numbers help the eye, they do not replace it: always look at study.jpg.
Measured on pictures with little blur: choose moments where nobody moves fast."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np

H = 1080


def disc(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def second(x):
    """"1:02.5" -> 62.5"""
    t = 0.0
    for p in str(x).split(":"):
        t = t * 60 + float(p)
    return t


def length(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    return float(r) if re.match(r"[\d.]+", r) else 0.0


def frame(f, t):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{t:.3f}", "-i", str(f), "-an", "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
    return cv2.imdecode(np.frombuffer(r, np.uint8), cv2.IMREAD_COLOR) if r else None


def spread(specs):
    """"a.mp4@1:12,2:40" "b.jpg" "c.jpg,d.jpg" -> [(name, picture)]. A video without a time gives 6 pictures"""
    out = []
    for s in specs:
        s = str(s)
        m = re.match(r"^(.*\.(?:mp4|mkv|webm|mov|m4v))(?:@([\d:.,]+))?$", s, re.I)
        if m and Path(m[1]).exists():
            d = length(m[1])
            ts = [second(x) for x in m[2].split(",") if x] if m[2] else [d * (k + .5) / 6 for k in range(6)]
            out += [(f"{Path(m[1]).stem}@{int(t // 60)}:{t % 60:04.1f}", frame(m[1], t)) for t in ts]
        else:
            out += [(Path(p).name, cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR) if Path(p).is_file() else None) for p in ([s] if Path(s).is_file() else s.split(",")) if p]
    return out


def pictures(specs):
    got = spread(specs)
    if gone := [n for n, im in got if im is None]:
        raise SystemExit(f"no picture: {', '.join(gone)}")
    return got


def hexa(bgr):
    b, g, r = (int(round(float(x))) for x in bgr)
    return f"#{r:02x}{g:02x}{b:02x}"


def light_of(v):
    """0..255 as a screen shows it -> the light itself, 0..1"""
    v = np.asarray(v, np.float32) / 255
    return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def moved(a, dx, dy):
    return np.roll(a, (dy, dx), (0, 1))


def one(im):
    """one picture -> (numbers, marks for the crops)"""
    im = cv2.resize(im, (round(im.shape[1] * H / im.shape[0]), H), interpolation=cv2.INTER_AREA if im.shape[0] > H else cv2.INTER_CUBIC)
    s = cv2.bilateralFilter(cv2.medianBlur(im, 3), 5, 18, 3)
    g, lab = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY), cv2.cvtColor(s, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab[..., 0] *= 100 / 255
    L, k3 = lab[..., 0], np.ones((3, 3), np.uint8)
    out = {}
    # the line: dark and thinner than about 24 points
    hat = cv2.morphologyEx(g, cv2.MORPH_CLOSE, disc(29)).astype(int) - g
    ink = ((hat > 40) & (g < 110)).astype(np.uint8)
    n, lb, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    long = np.maximum(st[:, 2], st[:, 3]) >= 60
    long[0] = False
    ink = long[lb].astype(np.uint8)
    dt = cv2.distanceTransform(ink, cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, k3) - 1e-3) & (dt >= 1)
    if ridge.sum() > 400:
        w, core = 2 * dt[ridge] - .5, ink.astype(bool) & (dt >= np.maximum(1.5, .6 * cv2.dilate(dt, disc(9))))
        q = np.percentile(w, (10, 25, 50, 75, 90))
        out["line"] = dict(width=round(float(q[2]), 1), thin=round(float(q[0]), 1), thick=round(float(q[4]), 1), colour=hexa(np.median(im[core] if core.sum() > 50 else im[ink > 0], 0)), share=round(100 * float(ink.mean()), 1))
    # calm areas, their colours
    step = (cv2.dilate(s, k3).astype(int) - cv2.erode(s, k3)).max(2)
    calm = (step <= 9) & (cv2.dilate(ink, disc(7)) == 0)
    px = im[calm][::max(1, int(calm.sum()) // 20000)].astype(np.float32)
    colours = []
    if len(px) > 500:
        lp = cv2.cvtColor(px[None].astype(np.uint8), cv2.COLOR_BGR2LAB)[0].astype(np.float32)
        cv2.setRNGSeed(7)
        _, lab_i, c = cv2.kmeans(lp, 9, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, .5), 2, cv2.KMEANS_PP_CENTERS)
        many = np.bincount(lab_i.ravel(), minlength=9)
        rgb = cv2.cvtColor(np.clip(c, 0, 255).astype(np.uint8)[None], cv2.COLOR_LAB2BGR)[0]
        colours = [[hexa(rgb[i]), round(100 * int(many[i]) / len(lp))] for i in np.argsort(-many) if many[i] > .01 * len(lp)]
    out["colours"], out["calm"] = colours, round(100 * float(calm.mean()))
    # the shadow: two calm tones of one colour side by side, no line between them
    smooth = cv2.blur(calm.astype(np.float32), (5, 5)) > .9
    hit, at = [], np.zeros((H // 40, im.shape[1] // 40), np.float32)
    near_ink = cv2.dilate(ink, disc(181)) > 0 if ink.mean() > .008 else np.ones(L.shape, bool)       # with a line: only the figures, not a blurred place behind them
    for dx, dy in ((14, 0), (0, 14)):
        A, B, a, b = moved(lab, dx, dy), moved(lab, -dx, -dy), moved(lab, dx // 3, dy // 3), moved(lab, -(dx // 3), -(dy // 3))
        d, near = A[..., 0] - B[..., 0], a[..., 0] - b[..., 0]
        ok = moved(smooth, dx, dy) & moved(smooth, -dx, -dy) & (np.abs(d) > 7) & (np.abs(d) < 40) & (np.hypot(A[..., 1] - B[..., 1], A[..., 2] - B[..., 2]) < 18) & (cv2.dilate(ink, disc(25)) == 0)
        near = cv2.dilate(np.abs(near), np.ones((1, 25) if dx else (25, 1), np.uint8))                    # the steepest place of this edge
        ok &= near_ink & (L > np.minimum(A[..., 0], B[..., 0]) - 2) & (L < np.maximum(A[..., 0], B[..., 0]) + 2)
        y, x = np.nonzero(ok)
        z = slice(None, None, max(1, len(y) // 4000))
        y, x = y[z], x[z]
        if len(y):
            Y, X = (y - dy) % H, (x - dx) % im.shape[1]
            Y2, X2 = (y + dy) % H, (x + dx) % im.shape[1]
            p, q = s[Y, X].astype(np.float32), s[Y2, X2].astype(np.float32)
            dark = np.where((L[Y, X] < L[Y2, X2])[:, None], p, q)
            lit = np.where((L[Y, X] < L[Y2, X2])[:, None], q, p)
            hit.append((np.abs(near[y, x]) / np.abs(d[y, x]), light_of(dark), light_of(lit)))
            np.add.at(at, (np.minimum(y // 40, at.shape[0] - 1), np.minimum(x // 40, at.shape[1] - 1)), 1)
    v, u = np.unravel_index(int(np.argmax(cv2.blur(at, (5, 5)))), at.shape)
    spot = (u * 40 + 20, v * 40 + 20) if at.any() else None
    if hit and sum(len(h[0]) for h in hit) > 60:
        r, dk, lt = (np.concatenate([h[i] for h in hit]) for i in range(3))
        f = np.median((dk + .002) / (lt + .002), 0)
        out["shadow"] = dict(hard=round(100 * float((r > .8).mean())), dark_of_light=round(float(np.median((dk.mean(1) + .002) / (lt.mean(1) + .002))), 2), r=round(float(f[2]), 2), g=round(float(f[1]), 2), b=round(float(f[0]), 2))
    # the light of the whole picture
    hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
    lo, hi = np.percentile(L, (4, 97))
    fine = im.astype(np.float32) - cv2.GaussianBlur(im, (0, 0), 1.5).astype(np.float32)
    h4, w4 = H // 5, im.shape[1] // 5
    edge = np.concatenate([L[:h4, :w4].ravel(), L[:h4, -w4:].ravel(), L[-h4:, :w4].ravel(), L[-h4:, -w4:].ravel()]).mean()
    out["light"] = dict(mean=round(float(L.mean())), dark=round(float(lo)), bright=round(float(hi)), colour=round(float(hsv[..., 1].mean() / 2.55)), darkest=hexa(np.median(im[L <= lo], 0)), brightest=hexa(np.median(im[L >= hi], 0)),
                        corners=round(float(edge - L[H // 3:2 * H // 3, im.shape[1] // 3:2 * im.shape[1] // 3].mean())), grain=round(float(fine[calm].std()), 2) if calm.any() else 0)
    blur = cv2.resize(np.abs(cv2.Laplacian(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.CV_32F)), (16, 9), interpolation=cv2.INTER_AREA)
    y, x = np.unravel_index(int(np.argmax(cv2.blur(cv2.resize(ink.astype(np.float32), (48, 27), interpolation=cv2.INTER_AREA) if ink.any() else cv2.resize(blur, (48, 27)), (11, 11)))), (27, 48))
    v, u = np.unravel_index(int(np.argmax(cv2.blur(cv2.resize(calm.astype(np.float32), (48, 27), interpolation=cv2.INTER_AREA), (9, 9)))), (27, 48))
    return out, [("line", x * 40 + 20, y * 40 + 20), ("shadow", *(spot or (im.shape[1] // 2, H // 2))), ("ground", u * 40 + 20, v * 40 + 20)], im


def crop(im, x, y, n=420):
    x0, y0 = int(np.clip(x - n // 2, 0, im.shape[1] - n)), int(np.clip(y - n // 2, 0, im.shape[0] - n))
    return im[y0:y0 + n, x0:x0 + n]


def write_on(im, t, at=(8, 22), k=.6):
    im = im if im.flags.c_contiguous and im.flags.writeable else im.copy()
    (w, h), _ = cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, k, 1)
    cv2.rectangle(im, (at[0] - 4, at[1] - h - 4), (at[0] + w + 4, at[1] + 5), (24, 24, 24), -1)
    cv2.putText(im, t, at, cv2.FONT_HERSHEY_SIMPLEX, k, (245, 245, 245), 1, cv2.LINE_AA)
    return im


def save(f, im, q=90):
    Path(f).parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(str(f))


def middle(rows):
    """the middle of the numbers of several pictures; colours: the ones that hold most of the picture"""
    out = {}
    for k in ("line", "shadow", "light"):
        have = [r[k] for r in rows if k in r]
        if have:
            out[k] = {n: round(float(np.median([h[n] for h in have])), 2) if not isinstance(have[0][n], str) else sorted((h[n] for h in have), key=lambda c: sum(int(c[i:i + 2], 16) for i in (1, 3, 5)))[len(have) // 2] for n in have[0]} | dict(pictures=len(have))
    out["calm"] = round(float(np.median([r["calm"] for r in rows])))
    return out


def study(specs, out=None):
    got, rows, strips = pictures(specs), {}, []
    for name, im in got:
        rows[name], marks, big = one(im)
        a = write_on(cv2.resize(big, (round(420 * big.shape[1] / H), 420), interpolation=cv2.INTER_AREA), name)
        pal = np.full((420, 90, 3), 30, np.uint8)
        y = 0
        for c, n in rows[name]["colours"]:
            h = max(16, round(4.2 * n))
            pal[y:y + h] = [int(c[i:i + 2], 16) for i in (5, 3, 1)]
            write_on(pal, c, (6, min(414, y + 14)), .4)
            y += h
        strips.append(np.hstack([a, *(write_on(crop(big, x, y).copy(), k) for k, x, y in marks), pal]))
    m = dict(all=middle(list(rows.values())), pictures=rows)
    if out:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        w = max(x.shape[1] for x in strips)
        save(out / "study.jpg", np.vstack([np.pad(x, ((0, 6), (0, w - x.shape[1]), (0, 0))) for x in strips]))
        (out / "STUDY.json").write_text(json.dumps(m, indent=1), encoding="utf-8")
    return m


def words(m):
    a, L = m["all"], []
    if q := a.get("line"):
        L.append(f"line: {q['width']:g} points wide in a picture 1080 high (from {q['thin']:g} to {q['thick']:g}: {'alive, it swells and thins' if q['thick'] > 2.2 * q['thin'] else 'nearly even'}), colour {q['colour']}, {q['share']:g} % of the picture" + (". That little is perhaps only lettering or thin things: look whether BODIES have a line" if q["share"] < 3 else ""))
    else:
        L.append("line: none found (bodies are told apart by light and colour)")
    if q := a.get("shadow"):
        L.append(f"shadow: {q['dark_of_light']:g} of the light beside it (red x{q['r']:g}, green x{q['g']:g}, blue x{q['b']:g}), {q['hard']:.0f} % of its edges hard: {'one step, no gradient' if q['hard'] >= 60 else 'soft light' if q['hard'] <= 25 else 'both kinds, look'}. Corners of boxes and walls count as hard edges too: judge it on something round (head, arm, ball)")
    else:
        L.append("shadow: no two calm tones of one colour side by side were found. Look at study.jpg: no shadow at all, or everything has a gradient or a texture")
    q = a["light"]
    L.append(f"light: middle {q['mean']:g} of 100, dark parts {q['dark']:g} ({q['darkest']}), bright parts {q['bright']:g} ({q['brightest']}), colour {q['colour']:g} of 100, corners {q['corners']:+g}, grain {q['grain']:g}, {a['calm']} % calm areas")
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------------------- movement
def stream(f, a, b, w=480, h=270):
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{a:.3f}", "-i", str(f), "-t", f"{b - a:.3f}", "-an", "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    with p:
        while len(x := p.stdout.read(w * h)) == w * h:
            yield np.frombuffer(x, np.uint8).reshape(h, w)


def motion(f, a, b):
    """a stretch of a film -> new pictures a second, cuts, camera. The camera is what the whole picture does together between two pictures .4 s apart"""
    from drawn_cuts import rate
    fps, P = rate(f), list(stream(f, a, b))
    if len(P) < 12:
        raise SystemExit("too short: ten seconds at least")
    d = np.array([0.0] + [float(cv2.absdiff(x, y).mean()) for x, y in zip(P, P[1:])])
    new = d > max(.12, .06 * float(np.median(d[d > .12])) if (d > .12).any() else .12)
    cut = [i for i in range(1, len(d)) if d[i] > 14 and d[i] >= 3 * np.median(np.r_[d[max(1, i - 6):i], d[i + 1:i + 7], .6])]
    orb, gap, rows = cv2.ORB_create(700, fastThreshold=8), max(2, round(.4 * fps)), []
    for i in range(0, len(P) - gap, gap):
        if any(i < c <= i + gap for c in cut):
            continue
        (ka, da), (kb, db) = orb.detectAndCompute(P[i], None), orb.detectAndCompute(P[i + gap], None)
        if da is None or db is None or min(len(ka), len(kb)) < 20:
            continue
        m = [x[0] for x in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2) if len(x) == 2 and x[0].distance < .75 * x[1].distance]
        if len(m) < 15:
            continue
        p, q = np.float32([ka[x.queryIdx].pt for x in m]), np.float32([kb[x.trainIdx].pt for x in m])
        M, ok = cv2.estimateAffinePartial2D(p, q, ransacReprojThreshold=2)
        if M is None:
            continue
        zoom, c = float(np.hypot(M[0, 0], M[1, 0])), M @ np.array([240, 135, 1.])
        rows.append((abs(c[0] - 240) / 4.8 / (gap / fps), abs(c[1] - 135) / 2.7 / (gap / fps), (zoom - 1) * 100 / (gap / fps), 1 - float(ok.mean())))
    sec, w = len(P) / fps, max(4, round(fps / 2))
    half = [int(new[i:i + w].sum()) for i in range(1, len(new) - w + 1, w)]                       # half seconds; one in which nothing moves says nothing about how it is drawn
    alive = [n for n in half if n > 1]
    out = dict(seconds=round(sec, 1), fps=round(fps, 2), new_pictures_a_second=round(float(np.median(alive)) * fps / w, 1) if alive else 0.0, moves=round(100 * len(alive) / max(1, len(half))), cuts=len(cut), shot_s=round(sec / (len(cut) + 1), 1))
    if rows:
        r = np.array(rows)
        still = (np.hypot(r[:, 0], r[:, 1]) < .6) & (np.abs(r[:, 2]) < .6)
        out["camera"] = dict(still=round(100 * float(still.mean())), pan=round(float(np.median(r[~still, 0])), 1) if (~still).any() else 0, tilt=round(float(np.median(r[~still, 1])), 1) if (~still).any() else 0,
                             zoom=round(float(np.median(np.abs(r[~still, 2]))), 1) if (~still).any() else 0, depth=round(100 * float(np.median(r[~still, 3]))) if (~still).any() else 0)
    return out


def motion_words(m):
    n, c = m["new_pictures_a_second"], m.get("camera")
    t = f"{m['seconds']:g} s: something moves in {m['moves']} % of the half seconds; there {n:g} new pictures a second in a film of {m['fps']:g} ({'every picture is new' if n > .8 * m['fps'] else 'nothing to count' if not n else 'each drawing is held for about %.1f pictures' % (m['fps'] / n)}), {m['cuts']} cuts, a shot lasts {m['shot_s']:g} s"
    return t + (f"\ncamera: still in {c['still']} % of the moments; when it moves {c['pan']:g} % of the width and {c['tilt']:g} % of the height a second, zoom {c['zoom']:g} % a second; {c['depth']} % of the points do not go along"
                + (" (figures, or a place with depth: near things pass faster than far ones)" if c["depth"] > 25 else " (the place moves as one plane)") if c else "\ncamera: could not be followed, look at a strip")


# ------------------------------------------------------------------------------------------------------------- theirs and ours
def fit(im, w=800, h=450):
    k = min(w / im.shape[1], h / im.shape[0])
    im = cv2.resize(im, (round(im.shape[1] * k), round(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
    y, x = (h - im.shape[0]) // 2, (w - im.shape[1]) // 2
    return np.pad(im, ((y, h - im.shape[0] - y), (x, w - im.shape[1] - x), (0, 0)))


BRIEF = """# Theirs and ours

`beside.jpg`: left theirs, right ours, one pair a row. Write for each pair and each column `same`, `-` (does not apply) or `OPEN: what is different, and what to change`.
**line** width, colour, where it swells, where there is none. **colour** how many, how strong, which against which. **shadow** where, how dark, hard or soft, which colour.
**light** from where, how bright, haze, blur, grain. **body** size of the head, hands, joints, how it stands. **camera** height, distance, lens, what is cut off.
Only ever ONE thing changed at a time, then `drawn.py beside` again: what was answered stays.

`Stranger:` give `stranger.jpg` alone to an agent that has not seen the build: "these eight pictures come from two films. Which belong together, and by what do you know?" Its answer comes here, word for word.
`Shown:` when the user saw beside.jpg, and what they said. Before the first render.

"""


def beside(style, theirs, ours):
    import drawn_mode as D
    A, B, out = pictures(theirs), pictures(ours), Path(style) / "match"
    if len(A) != len(B):
        raise SystemExit(f"{len(A)} of theirs, {len(B)} of ours: pairs, the same kind of picture beside each other")
    ma, mb = [one(im)[0] for _, im in A], [one(im)[0] for _, im in B]
    save(out / "beside.jpg", np.vstack([np.hstack([write_on(fit(a), f"{i + 1} theirs"), np.zeros((450, 10, 3), np.uint8), write_on(fit(b), f"{i + 1} ours")]) for i, ((_, a), (_, b)) in enumerate(zip(A, B))]))
    mix = sorted([("theirs", n, im) for n, im in A] + [("ours", n, im) for n, im in B], key=lambda q: hashlib.sha1(q[1].encode() + q[2][::97, ::97].tobytes()).hexdigest())      # mixed, the same way every time
    tiles = [write_on(fit(im), str(i + 1), (12, 40), 1.2) for i, (_, _, im) in enumerate(mix)]
    tiles += [np.zeros_like(tiles[0])] * (len(tiles) % 2)
    save(out / "stranger.jpg", np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]))
    (out / "stranger_key.json").write_text(json.dumps({i + 1: w for i, (w, _, _) in enumerate(mix)}), encoding="utf-8")
    old, was = D.match_answers(style)
    keep = {k: (re.search(rf"(?mi)^{k}\s*:.*$", was) or [f"{k}:"])[0] for k in ("Stranger", "Shown")}
    t = BRIEF + "| pair | " + " | ".join(D.MATCH) + " |\n|" + "---|" * (len(D.MATCH) + 1) + "\n" + "".join(f"| {i} | " + " | ".join(old.get(i) or [""] * len(D.MATCH)) + " |\n" for i in range(1, len(A) + 1))
    x, y = middle(ma), middle(mb)
    N = [("line, width", "line", "width"), ("line, colour", "line", "colour"), ("line, % of the picture", "line", "share"), ("shadow, of the light beside it", "shadow", "dark_of_light"), ("shadow, % hard edges", "shadow", "hard"), ("light, middle", "light", "mean"),
         ("dark parts", "light", "dark"), ("bright parts", "light", "bright"), ("colour strength", "light", "colour"), ("corners against middle", "light", "corners"), ("grain", "light", "grain")]
    t += f"\n{keep['Stranger']}\n{keep['Shown']}\n\n## Measured (points of a picture 1080 high, light 0 to 100)\n\n| | theirs | ours |\n|---|---|---|\n" + "".join(f"| {n} | {x.get(k, {}).get(q, 'none')} | {y.get(k, {}).get(q, 'none')} |\n" for n, k, q in N)
    (out / "MATCH.md").write_text(t, encoding="utf-8", newline="\n")
    return out
