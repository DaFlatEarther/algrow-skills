"""drawn_cuts.py - the shots of a DRAWN film. The usual cut counters take every new pose on flat colour and every quick zoom for a cut (one cartoon: 525 "cuts", 157 real shots).

    python drawn.py cuts FILM [--fixed .02,.02,.24,.2] [--out DIR]      -> DIR/cuts.json {shots, a_minute, median_s ...}, DIR/cuts_N.jpg: before | after of every new picture

Two questions for every jump: does ONE picture change far more than its neighbours, and does the picture before it still fit on the picture after it
(same points, moved, turned or zoomed as a whole)? It fits = the same place, a quick camera move or a pose, no cut.
--fixed: the part of the screen that always stays (a number sign, a logo), as shares x, y, w, h: it fits on itself and would hide cuts. A change made of a wipe,
an iris or a thing that covers the picture has no jump and is not in the list: find those on the sheets."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

W, H = 480, 270


def stream(f, w, h, pix):
    k = 3 if pix == "bgr24" else 1
    with subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(f), "-an", "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", pix, "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as p:
        while len(b := p.stdout.read(w * h * k)) == w * h * k:
            yield np.frombuffer(b, np.uint8).reshape((h, w, 3) if k == 3 else (h, w))


def rate(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    a, b = r.strip().strip(",").split("/")
    return int(a) / int(b)


def jumps(f):
    """the pictures that change far more than the ones around them, and how many pictures there are"""
    d, last = [0.0], None
    for im in stream(f, 160, 90, "bgr24"):
        if last is not None:
            d.append(float(cv2.absdiff(im, last).mean()))
        last = im
    d, out = np.array(d), []
    for i in range(3, len(d) - 3):
        if d[i] < 4 or d[i] < d[max(0, i - 3):i + 4].max():
            continue
        around = np.median(np.r_[d[max(0, i - 7):i - 1], d[i + 2:i + 8]])
        if d[i] / (around + .6) >= 3 or d[i] >= 18:
            out.append(i)
    return out, len(d)


def cuts(f, fixed=None, out=None):
    fps = rate(f)
    J, n = jumps(f)
    need, G = {k for i in J for k in (max(0, i - 2), i + 1)}, {}
    for k, im in enumerate(stream(f, W, H, "bgr24")):
        if k in need:
            G[k] = im.copy()
    mask = np.full((H, W), 255, np.uint8)
    if fixed:
        x, y, w, h = fixed
        mask[int(y * H):int((y + h) * H), int(x * W):int((x + w) * W)] = 0
    orb = cv2.ORB_create(1000, fastThreshold=8)
    K = {k: orb.detectAndCompute(cv2.cvtColor(v, cv2.COLOR_BGR2GRAY), mask) for k, v in G.items()}

    def same(i):
        a, b = max(0, i - 2), i + 1
        (ka, da), (kb, db) = K[a], K[b]
        if da is None or db is None or min(len(ka), len(kb)) < 20:
            return False
        m = [x[0] for x in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2) if len(x) == 2 and x[0].distance < .75 * x[1].distance]
        if len(m) < 8:
            return False
        A, st = cv2.estimateAffinePartial2D(np.float32([ka[x.queryIdx].pt for x in m]), np.float32([kb[x.trainIdx].pt for x in m]), ransacReprojThreshold=3)
        if A is None:
            return False
        v = (cv2.warpAffine(np.full((H, W), 255, np.uint8), A, (W, H)) > 0) & (mask > 0)
        fit = float((cv2.absdiff(cv2.warpAffine(G[a], A, (W, H)), G[b]).max(2)[v] < 30).mean()) if v.mean() > .1 else 0.0
        return int(st.sum()) >= 14 and fit > .5 or int(st.sum()) >= 40 and fit > .4
    J = [i for i in J if i - 2 >= 0 and i + 1 in G]
    with ThreadPoolExecutor(3) as ex:
        new = [i for i, s in zip(J, ex.map(same, J)) if not s]
    t = [0.0] + [round(i / fps, 3) for i in new] + [round(n / fps, 3)]
    L = np.diff(t)
    long = L[L > .8] if (L > .8).any() else L
    r = dict(film=Path(f).name, seconds=t[-1], jumps=len(J), shots=int(len(L)), shots_over_0_8_s=int(len(long)), a_minute=round(60 * len(long) / t[-1], 1), median_s=round(float(np.median(long)), 2),
             quarter_s=[round(float(x), 2) for x in np.percentile(long, [25, 75])], longest_s=round(float(L.max()), 1), cuts=t[1:-1])
    if out:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "cuts.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        for q in range(0, len(new), 60):
            S = np.zeros((10 * 104, 6 * 276, 3), np.uint8)
            for k, i in enumerate(new[q:q + 60]):
                y, x = k // 6 * 104, k % 6 * 276
                S[y + 13:y + 90, x:x + 136], S[y + 13:y + 90, x + 137:x + 273] = (cv2.resize(G[j], (136, 77), interpolation=cv2.INTER_AREA) for j in (i - 2, i + 1))
                cv2.putText(S, f"{int(i / fps // 60)}:{i / fps % 60:05.2f}", (x + 2, y + 11), 0, .4, (0, 255, 255), 1)
            cv2.imwrite(str(out / f"cuts_{q // 60 + 1}.jpg"), S, [cv2.IMWRITE_JPEG_QUALITY, 86])
    return r
