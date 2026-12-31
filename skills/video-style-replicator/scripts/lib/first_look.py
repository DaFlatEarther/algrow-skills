"""The first look at a channel: everything a person needs to write the list of its effects, made while the videos come in.

One pass over each video (5 pictures a second, 320 x 180, a small copy is enough) gives: its sheets with times, its cuts and pace, its
sound check, and its stretches: pieces in which the picture keeps one layout. `candidates` puts the stretches of all videos together,
leaves plain footage behind, and groups what looks alike: up to 168 small pictures on three pages, each with VIDEO@m:ss and the
other moments of its group. Pixels only: no picture model, no graphics card.

    analyze.py channel start URL --out reap            asks for the videos, and does all this as each one lands (lib/first_files.py)
    analyze.py channel look FILE ... --out reap        the same from files on disk (ref/360/ID.mp4 and ref/1080/ID.mp4: give both)
    analyze.py channel candidates --out reap           the pages again, from what was measured

    reap/look/<V1>_1.jpg ...       the whole video in pictures with times          reap/look/<V1>.json   cuts, pace, stretches, sound
    reap/candidates_1.jpg ...      the candidates                                  reap/candidates.json  every group, every moment
    reap/effects.md                made once with the rules on top; the list is yours to write (`channel moments` reads it)
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import priority  # noqa: E402

FPS, W, H = 5, 320, 180
MOST, COLS, ROWS, TILE = 168, 8, 7, 240                 # candidates in all; pictures on one page
FONT = cv2.FONT_HERSHEY_SIMPLEX
K3 = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
ROW = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 1))

RULES = """# The effects of this channel: one line each, then `analyze.py channel moments reap/effects.md --out reap`
# ID | short_name | VIDEO@m:ss.s-m:ss.s | length in s | what it is and how it moves, one line | main (or: second)
# VIDEO is V1, V2 ... as on the pages, or the id of the video (`channel moments` writes the ids for you). More moments of the same effect: after a comma, V1@0:12.0-0:23.0, V4@3:41
#
# One effect or two?
# 1. Same thing with other words, pictures, side, colour or number of items: ONE line. The difference is an argument of its function.
# 2. Another ground, another build (what is there, in which order) or another way to come in or leave: a line of its own.
# 3. It must come back (two videos, or three times in one). Seen once: only when it is the opening, the ending, or what people remember.
# 4. Plain footage, a cut and the grade of the picture are no effects: they belong into DNA.md. 25 to 45 lines are normal for one channel.
# The most used first: a kit is the 40 most used ones, or all of them when the job was started with --effects all (the rest goes into the backlog).
"""


def clock(t, d=0):
    t = round(max(0.0, float(t)) + 1e-6, d)
    m, s = int(t // 60), t % 60
    return f"{m}:{s:0{3 + d if d else 2}.{d}f}" if m < 60 else f"{m // 60}:{m % 60:02d}:{s:0{3 + d if d else 2}.{d}f}"


def label(im, words, h=18, scale=.42, col=(0, 235, 255)):
    bar = np.full((h, im.shape[1], 3), 24, np.uint8)
    cv2.putText(bar, words, (4, h - 5), FONT, scale, col, 1, cv2.LINE_AA)
    return np.vstack([bar, im])


def grid(tiles, cols, title=None):
    h, w = tiles[0].shape[:2]
    rows = [np.hstack([np.pad(t, ((0, 4), (0, 4), (0, 0))) for t in tiles[i:i + cols]] + [np.zeros((h + 4, w + 4, 3), np.uint8)] * (cols - len(tiles[i:i + cols])))
            for i in range(0, len(tiles), cols)]
    out = np.vstack(rows)
    return label(out, title, 26, .55, (255, 255, 255)) if title else out


def write(path, im, q=84):
    ok, b = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, q])
    tmp = Path(str(path) + ".tmp")
    tmp.write_bytes(b.tobytes())
    os.replace(tmp, path)


# ---------------------------------------------------------------- one picture
def lines(f):
    """boxes of the lines of text in a 320 x 180 picture"""
    return written(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))[0]


def written(g):
    gr = cv2.morphologyEx(g, cv2.MORPH_GRADIENT, K3)
    b = (gr > 70).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(b, cv2.MORPH_CLOSE, ROW), connectivity=4)
    out = []
    for x, y, w, h, a in st[1:]:
        if 5 <= h <= 64 and w >= 2.2 * h and w >= 18 and a > .45 * w * h and b[y:y + h, x:x + w].mean() > .3:
            p = g[y:y + h, x:x + w]
            lo, hi = np.percentile(p, (12, 88))
            if hi - lo > 70 and ((p < lo + 25) | (p > hi - 25)).mean() > .55:        # letters: two tones, nothing between
                out.append((int(x), int(y), int(w), int(h)))
    return out, gr


def signs(f):
    """what tells a made picture from a filmed one: flat blocks, lines of text, long straight edges, few colours, pure white or black"""
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    rows, gr = written(g)
    bl = cv2.resize(gr.astype(np.float32), (40, 22), interpolation=cv2.INTER_AREA)
    tmap, tall = np.zeros((H, W), np.uint8), 0
    for x, y, w, h in rows:
        tmap[y:y + h, x:x + w] = 1
        tall = max(tall, h)
    gx, gy = np.abs(cv2.Sobel(g, cv2.CV_16S, 1, 0, ksize=3)), np.abs(cv2.Sobel(g, cv2.CV_16S, 0, 1, ksize=3))
    line = max(float((gx[:, 6:-6] > 60).mean(0).max()), float((gy[6:-6] > 60).mean(1).max()))
    q = (f >> 5).reshape(-1, 3).astype(np.int32)
    hist = np.bincount(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2], minlength=512) / len(q)
    lab = cv2.cvtColor(cv2.resize(f, (16, 9), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
    s = [float((bl < 5).mean()), float((bl > 45).mean()), float(tmap.mean()), tall, line, float((hist > .004).sum()), float(np.sort(hist)[-3:].sum()),
         float(g.mean()), float((g > 225).mean()), float((g < 22).mean())]
    return s, lab, cv2.resize(tmap.astype(np.float32), (16, 9), interpolation=cv2.INTER_AREA), cv2.resize(bl, (16, 9), interpolation=cv2.INTER_AREA)


def made(s):
    """0 to 1: how much a picture looks made and not filmed"""
    flat, sharp, text, tall, line, cols, top, luma, white, black = s
    v = 1.1 * min(1, max(0, text - .015) / .04) + .5 * min(1, max(0, flat - .3) / .4) + .6 * min(1, max(0, top - .55) / .35) + .7 * min(1, white / .4) \
        + .35 * min(1, max(0, line - .7) / .25) - .5 * min(1, max(0, cols - 22) / 20)
    return float(np.clip(v / 2.2, 0, 1))


def look_of(s, lab, tm, ed):
    """one vector per picture: where it is light, coloured, written and busy"""
    small = lambda a, k: cv2.resize(a, (8, 5), interpolation=cv2.INTER_AREA).ravel() * k
    c = cv2.resize(lab, (8, 5), interpolation=cv2.INTER_AREA)
    return np.concatenate([(c[..., 0].ravel() - 128) / 128 * .55, (c[..., 1:].ravel() - 128) / 64 * .4, small(np.minimum(tm, .6), 1.3), small(np.minimum(ed, 60) / 60, .7),
                           np.array([s[0], min(1, s[2] / .12), min(1, s[3] / 40), min(1, s[5] / 40), s[6], s[8], s[9]]) * 1.2]).astype(np.float32)


# ---------------------------------------------------------------- one file
def pictures(path):
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path), "-an", "-vf", f"fps={FPS},scale={W}:{H}:flags=fast_bilinear",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, bufsize=W * H * 12)
    n = W * H * 3
    while len(b := p.stdout.read(n)) == n:
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def cut_list(D):
    """differences from picture to picture -> the pictures that begin a new shot"""
    med = np.array([np.median(D[max(0, i - 5):i + 6]) for i in range(len(D))])
    return [i for i in range(1, len(D)) if D[i] > max(7.0, 3.2 * med[i]) and D[i] >= D[max(0, i - 1):i + 2].max()]


def pace(path, seconds, short=False):
    """(cuts a minute, median shot in s) of a whole file, by the same rule as the sheets: 10 minutes in about 10 s. short: and the seconds under which 5 % of its pictures stand,
    and how uneven they are (spread / mean: 0.4 = all alike, 1 = rows of quick ones and long scenes)"""
    from concurrent.futures import ThreadPoolExecutor
    k = 4 if seconds > 60 else 1

    def part(i):
        c = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{i * seconds / k:.3f}", "-t", f"{seconds / k:.3f}", "-i", str(path), "-an", "-vf",
             f"fps={FPS},scale={W}:{H}:flags=fast_bilinear,scale=16:9:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        return np.frombuffer(subprocess.run(c, capture_output=True, stdin=subprocess.DEVNULL, check=True).stdout, np.uint8).reshape(-1, 9, 16, 3)
    with ThreadPoolExecutor(k) as ex:
        f = np.concatenate(list(ex.map(part, range(k))))
    if len(f) < 2:
        return (0.0, 0.0, 0.0, 0.0) if short else (0.0, 0.0)
    lab = np.stack([cv2.cvtColor(x, cv2.COLOR_BGR2LAB) for x in f]).astype(np.float32)
    cuts = cut_list(np.concatenate([[0], np.abs(np.diff(lab, axis=0)).reshape(len(lab) - 1, -1).mean(1)]))
    L = np.diff([0, *cuts, len(f)]) / FPS
    own = (round(len(cuts) / (len(f) / FPS / 60), 1), round(float(np.median(L)), 1))
    return (*own, round(float(np.percentile(L, 5)), 2), round(float(L.std() / L.mean()), 2)) if short else own


def read(path, start, name, vid, out):
    """one file of one video -> its sheets, cuts, stretches. start: where the file begins in the whole video"""
    priority.apply()
    cv2.setNumThreads(1)
    out, part = Path(out), int(start)
    S, LAB, TM, ED, D, J, T = [], [], [], [], [], [], []
    prev, step = None, 2.0
    for i, f in enumerate(pictures(path)):
        s, lab, tm, ed = signs(f)
        D.append(0.0 if prev is None else float(np.abs(lab - prev).mean()))
        prev = lab
        S.append(s), LAB.append(lab), TM.append(tm), ED.append(ed)
        J.append(cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 80])[1])
        if i % int(step * FPS) == int(step * FPS) // 2:
            T.append((start + i / FPS, J[-1]))
    n = len(S)
    if not n:
        return None
    S, D = np.array(S, np.float32), np.array(D)
    cuts = cut_list(D)
    # stretches: from cut to cut, and a new one where the layout has become another inside a shot
    edges, a = [0], 0
    V = np.array([look_of(S[i], LAB[i], TM[i], ED[i]) for i in range(n)])
    cut = set(cuts)
    ref = V[0]
    for i in range(1, n):
        if i in cut:
            edges.append(i)
            ref = V[i]
        elif i - edges[-1] >= 6 and np.linalg.norm(V[i] - ref) > 1.5 and i + 3 < n and np.linalg.norm(V[i + 3] - ref) > 1.5:
            edges.append(i)
            ref = V[i]
        else:
            ref = .85 * ref + .15 * V[i]
    edges.append(n)
    M = np.array([made(s) for s in S])
    seg = []
    for a, b in zip(edges, edges[1:]):
        if b - a < 3:
            continue
        lo, hi = a + (b - a) // 4, max(a + (b - a) // 4 + 1, b - 1)
        k = lo + int(np.argmax(M[lo:hi] + .5 * np.minimum(S[lo:hi, 2] / .1, 1) + .1 * np.arange(hi - lo) / max(1, hi - lo)))      # the fullest picture, rather late than early
        seg.append({"video": vid, "v": name, "t0": round(start + a / FPS, 1), "t1": round(start + b / FPS, 1), "t": round(start + k / FPS, 1), "made": round(float(np.percentile(M[a:b], 70)), 3),
                    "pop": a > 0 and a not in cut, "signs": [round(float(x), 3) for x in S[k]], "jpg": f"{name}_{part}_{len(seg):03d}.jpg", "look": [round(float(x), 3) for x in V[k]]})
        (out / "s" / seg[-1]["jpg"]).write_bytes(J[k].tobytes())
    tiles = [label(cv2.imdecode(j, 1), f"{name}@{clock(t)}") for t, j in T]
    pages = []
    for i in range(0, len(tiles), 120):
        pages.append(f"{name}_{part}{chr(97 + i // 120)}.jpg")
        im = grid(tiles[i:i + 120], 12, f"{name} = {vid}   {clock(T[i][0])} to {clock(T[min(len(T), i + 120) - 1][0])}, one picture every {step:g} s")
        write(out / pages[-1], cv2.resize(im, None, fx=.62, fy=.62, interpolation=cv2.INTER_AREA))
    L = np.diff([0, *cuts, n]) / FPS
    r = {"video": vid, "v": name, "part": part, "file": str(path), "start": start, "seconds": round(n / FPS, 1), "cuts": [round(start + c / FPS, 1) for c in cuts],
         "cuts_per_min": round(len(cuts) / (n / FPS / 60), 1), "shot_median_s": round(float(np.median(L)), 1), "made_pct": round(100 * float((M > .4).mean())),
         "sheets": pages, "stretches": seg}
    (out / f"{name}_{part}.json").write_text(json.dumps(r), encoding="utf-8")
    return r


# ---------------------------------------------------------------- the candidates
def spacing(X, Y):
    return np.sqrt(np.maximum(0, (X * X).sum(1)[:, None] + (Y * Y).sum(1)[None] - 2 * X @ Y.T))


WORTH = (.3, .08, 1.5, 2.0)                                # looks made, comes back, unlike the others (up to this distance)
PAGES, SHARE, SPLIT = .8, .65, 1                                    # two pages are nearer than two pictures; share of the places for what looks made; and for what is unlike the rest
BLOCKS = np.repeat(np.float32([1, 1, .55, .7, 1]), [40, 80, 40, 40, 7])          # light, colour, where the words are, where it is busy, the signs


def apart(seg):
    """how different the stretches look. Two pages full of words are one kind of thing sooner than two pictures"""
    X = np.array([s["look"] for s in seg], np.float32) * BLOCKS
    page = np.array([s["signs"][8] > .3 and s["signs"][2] > .03 for s in seg])
    return spacing(X, X) * np.where(page[:, None] & page[None], PAGES, 1)


def groups_of(seg, most=MOST, least=.3):
    """the stretches worth a look, in at most `most` groups, the best filled picture in front. -> [[stretch, ...], ...]
    Two pots: what looks made (two places in three), and what does not but changes its layout without a cut or has a long straight edge
    (people cut out, clips in frames, two halves). In each: first four times as many small groups; those that say most (come back, in
    several videos, look made) and look like none before them keep a place, the others join the nearest one"""
    first = [s for s in seg if s["made"] >= least]
    second = [s for s in seg if s["made"] < least and (s["pop"] or s["signs"][4] >= .88 or s["made"] >= .15) and s["signs"][7] > 14 and s["t1"] - s["t0"] >= 1]
    n2 = min(len(second), most - min(len(first), round(most * SHARE)))
    return pot(first, most - n2) + pot(second, n2)


def pot(good, most):
    if not good or most < 1:
        return []
    good = sorted(good, key=lambda s: -s["made"] - .3 * min(1, (s["t1"] - s["t0"]) / 3))
    D = apart(good)
    lo, hi, best = .05, 4.0, None
    for _ in range(14):                                      # the smallest distance that gives no more than four times `most` groups
        thr, left, out = (lo + hi) / 2, np.ones(len(good), bool), []
        while left.any():
            i = int(np.argmax(left))
            near = np.where(left & (D[i] <= thr))[0]
            left[near] = False
            out.append(sorted(near.tolist(), key=lambda k: (k != i, D[i, k])))
        if len(out) <= 4 * most:
            best, hi = out, thr
        else:
            lo = thr
    heads = np.array([g[0] for g in best])
    worth = np.array([WORTH[0] * good[g[0]]["made"] + WORTH[1] * np.log2(len(g)) + .08 * (len({good[k]["video"] for k in g}) - 1) for g in best])
    far, keep = np.full(len(best), WORTH[3]), []
    while len(keep) < min(round(most * SPLIT), len(best)):   # one after the other: what says most and is unlike all that is there already
        i = int(np.argmax(worth + WORTH[2] * far))
        keep.append(i)
        far = np.minimum(far, D[heads, heads[i]])
        worth[i] = -99
    out = [list(best[i]) for i in keep]
    for i in set(range(len(best))) - set(keep):
        out[int(np.argmin(D[heads[i], heads[keep]]))].extend(best[i])
    while len(out) < most and max(map(len, out)) > 3:         # the other places: the biggest group gives its member most unlike its head, with those nearer to it
        g = max(out, key=len)
        far = D[g[0], g] * (.5 + np.array([good[k]["made"] for k in g]))
        new = g[int(np.argmax(far))]
        go = [k for k in g[1:] if k != new and D[new, k] < D[g[0], k]]
        g[:] = [k for k in g if k != new and k not in go]
        out.append([new, *sorted(go, key=lambda k: D[new, k])])
    return [[good[k] for k in g] for g in out]


def chain(gs):
    """an order in which neighbours look alike"""
    D = apart([g[0] for g in gs])
    todo, now, out = set(range(len(gs))), int(np.argmax([len(g) for g in gs])), []
    while todo:
        todo.discard(now)
        out.append(gs[now])
        if todo:
            now = min(todo, key=lambda k: D[now, k])
    return out


def measured(reap):
    rs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(reap) / "look").glob("V*_*.json"))]
    return rs


def tile(reap, i, g):
    a = g[0]
    im = cv2.imdecode(np.frombuffer((Path(reap) / "look" / "s" / a["jpg"]).read_bytes(), np.uint8), 1)
    im = cv2.resize(im, (TILE, TILE * 9 // 16), interpolation=cv2.INTER_AREA)
    more = [f"{x['v']}@{clock(x['t'])}" for x in g[1:]]
    vs = len({x["v"] for x in g})
    im = label(im, ("also " + " ".join(more[:2]) + (f" +{len(more) - 2}" if len(more) > 2 else "")) if more else "", 15, .36, (190, 190, 190))
    return label(im, f"{i}  {a['v']}@{clock(a['t'])}   {len(g)}x in {vs}", 19, .45)


def candidates(reap, most=MOST, least=.3):
    reap = Path(reap)
    rs = measured(reap)
    seg = [s for r in rs for s in r["stretches"]]
    gs = chain(groups_of(seg, most, least)) if seg else []
    names = {r["v"]: r["video"] for r in rs}
    for p in reap.glob("candidates_*.jpg"):
        p.unlink()
    tiles = [tile(reap, i, g) for i, g in enumerate(gs, 1)]
    pages = []
    for k in range(0, len(tiles), COLS * ROWS):
        pages.append(reap / f"candidates_{k // (COLS * ROWS) + 1}.jpg")
        write(pages[-1], grid(tiles[k:k + COLS * ROWS], COLS, "   ".join(f"{v}={i}" for v, i in names.items())))
    keep = lambda s: {k: s[k] for k in ("video", "v", "t0", "t1", "t", "made", "jpg")}
    (reap / "candidates.json").write_text(json.dumps({"videos": names, "groups": [[keep(s) for s in g] for g in gs], "stretches": len(seg)}, indent=0), encoding="utf-8")
    return pages, gs, len(seg)


def rules(reap):
    f = Path(reap) / "effects.md"
    if not f.exists():
        f.write_text(RULES, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- the letters
def spans(reap, video, sharp=True):
    """[(file, start, end)] of a video on the disk, the sharp ones or the small ones"""
    reap = Path(reap)
    try:
        d = json.loads((reap / "files.json").read_text(encoding="utf-8")).get(video) or []
    except (OSError, ValueError):
        d = []
    whole = reap / "full" / f"{video}.mp4"                      # `channel full`, or our own sharp copy
    if sharp and whole.exists():
        return [(whole, 0.0, 1e9)]
    low = 720
    if d and max(x["height"] for x in d) < 720:                  # nothing better is on its way: an old video, or a file of the user's own. Its best is then the sharp one
        try:
            low = max(x["height"] for x in d) if json.loads((reap / "start.json").read_text(encoding="utf-8")).get("sharp") == "done" else 720
        except (OSError, ValueError):
            pass
    out = [(p, x["start"], x["start"] + x["seconds"]) for x in d if (x["height"] >= low) == sharp for p in [reap.resolve().parent / x["file"]] if p.exists()]
    if sharp:                                                    # single moments `channel clip` brought: a kit that came without its videos
        try:
            cut = json.loads((reap / "hd" / "clips.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cut = []
        out += [(reap / "hd" / r["file"], r["start"], r["start"] + r["dur"]) for r in cut if r.get("video") == video and r.get("check") != "MISMATCH" and (reap / "hd" / r["file"]).exists()]
    return out


def one(path, at, vf=None):
    """one picture of a file, BGR, or None"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(0, at):.3f}", "-i", str(path), "-an", "-frames:v", "1", *(["-vf", vf] if vf else []),
                        "-c:v", "bmp", "-f", "image2pipe", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
    return cv2.imdecode(np.frombuffer(r, np.uint8), 1) if r else None


def fonts(reap, most=24):
    """reap/fonts.jpg: the biggest words of the channel, cut out of the sharp copies, one per kind"""
    reap = Path(reap)
    try:
        gs = json.loads((reap / "candidates.json").read_text(encoding="utf-8"))["groups"]
    except (OSError, ValueError):
        return None
    pick = []
    for g in gs:
        im = cv2.imdecode(np.frombuffer((reap / "look" / "s" / g[0]["jpg"]).read_bytes(), np.uint8), 1)
        rows = lines(im)
        if rows:
            x, y, w, h = max(rows, key=lambda r: min(r[3], 40) * min(r[2], 160))
            pick.append((h * min(w, 160), g[0], (x, y, w, h)))
    pick.sort(key=lambda p: -p[0])

    def cut(p):
        _, s, (x, y, w, h) = p
        f = next(((f, s["t"] - a) for f, a, b in spans(reap, s["video"]) if a <= s["t"] < b - .2), None)
        im = one(*f) if f else None
        if im is None:
            return None
        k = im.shape[1] / W
        c = im[max(0, int((y - 4) * k)):int((y + h + 4) * k), max(0, int((x - 6) * k)):int((x + w + 6) * k)]
        z = min(640 / c.shape[1], 130 / c.shape[0])
        c = cv2.resize(c, None, fx=z, fy=z, interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC)[:130, :640]
        im = np.full((130, 640, 3), 24, np.uint8)
        im[:c.shape[0], :c.shape[1]] = c
        return label(im, f"{s['v']}@{clock(s['t'], 1)}   these words are {h * 1080 / H:.0f} px high in 1920 x 1080")
    with ThreadPoolExecutor(2) as ex:
        tiles = [t for t in ex.map(cut, pick[:most]) if t is not None]
    if tiles:
        write(reap / "fonts.jpg", grid(tiles, 3, "the letters of the channel, close: how many fonts are there, and which job has each (a crop without letters is a window or a pattern: leave it)"), 92)
    return len(tiles)


def main():
    import argparse
    if sys.argv[1:2] == ["read"]:                                # one file, a program of its own
        f, start, name, vid, out = sys.argv[2:7]
        read(f, float(start), name, vid, out)
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pages, gs, n = candidates(a.out)
    print(f"{len(gs)} candidates out of {n} stretches: " + ", ".join(map(str, pages)))


if __name__ == "__main__":
    main()
