"""shimmer.py - a still picture whose fine lines flicker while the camera creeps over it (rule R40)

An engraving, a banknote, a map, a woven cloth or small print has lines thinner than a pixel of the film. Under a slow push they fall on other pixels in every frame: the ground of a portrait
glows, a grey field crawls. A still never shows it. Used by motion_check.py on the filmed file, never on scenes of moving footage.

    how    bursts of 13 frames (0.4 s) at full size, one at the start of every scene that is no footage and one every 2 s. Each frame is laid on the next one along the picture's own smooth move (the push, or a thing that
           travels in it), then what is left of the fine detail (under about 5 px) is held against the detail that stands there, block by block (40 px)
    fault  a field of 9 blocks or more in which 40 % of the detail is another one in the next frame, by 6 levels or more, in 6 of 10 frames, while the broad tones stay. Grain is weaker, a
           particle smaller; a number that counts or a thing that lands changes the broad tones as well; what goes faster than 2.5 px a frame is a move, and no eye sees a pattern in it"""
import subprocess
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

W, H, B, N = 1920, 1080, 40, 13
LEVELS, SHARE, BROAD, OFTEN, FIELD, CREEP = 6.0, .4, .5, .6, 9, 2.5     # FIELD: smaller fields were single lines of one pixel that look the same in every frame
DO = "its lines are finer than the film can show: give the picture its size in the film first and turn what is finer than about 2.5 px into its own tone"


def grab(film, t, n=N):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(0, t):.3f}", "-i", str(film), "-frames:v", str(n), "-an", "-vf", f"fps=30,scale={W}:{H}:flags=bicubic", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(r, np.uint8)[:len(r) // (W * H) * W * H].reshape(-1, H, W)


def blocks(x):
    return x.reshape(H // B, B, W // B, B).mean((1, 3))


def carried(a, b, flow, _grid=[]):
    """picture a laid on picture b along its own smooth move -> (picture, px of the move)"""
    if not _grid:
        _grid.append(np.mgrid[0:H, 0:W].astype(np.float32))
    y, x = _grid[0]
    A, C = (cv2.resize(cv2.GaussianBlur(q, (0, 0), 2.), (W // 4, H // 4), interpolation=cv2.INTER_AREA) for q in (a, b))
    f = flow.calc(C, A, None)
    f = cv2.blur(np.dstack([cv2.medianBlur(f[..., 0], 5), cv2.medianBlur(f[..., 1], 5)]), (21, 21))      # smooth: it follows the push, never the flicker
    f = cv2.resize(f, (W, H)) * 4
    return cv2.remap(a.astype(np.float32), x + f[..., 0], y + f[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), np.hypot(f[..., 0], f[..., 1])


def pair(a, b, flow):
    """-> (blocks whose fine detail is another one in the next frame, levels)"""
    fine = lambda x: np.sqrt(blocks((x - cv2.GaussianBlur(x, (0, 0), 2.)) ** 2))
    w, move = carried(a, b, flow)
    b = b.astype(np.float32)
    d = b - w
    left = fine(d)
    if not (left > LEVELS).any():
        return np.zeros(left.shape, bool), left
    return (left > LEVELS) & (left > SHARE * (fine(b) + 3)) & (np.sqrt(blocks(cv2.GaussianBlur(d, (0, 0), 4.) ** 2)) < BROAD * left) & (blocks(move) < CREEP), left


def held(g, box, pairs=4):
    """the same field once more, laid on the next frame by its own points alone: a thing that travels on its own in front of a ground is not fine lines that flicker -> levels that are left"""
    x0, y0, x1, y1 = box
    out = []
    for a, b in list(zip(g, g[1:]))[1:1 + pairs]:
        A, C = a[y0:y1, x0:x1], b[y0:y1, x0:x1]
        p = cv2.goodFeaturesToTrack(cv2.GaussianBlur(A, (0, 0), 1.2), 200, .02, 6)
        if p is None or len(p) < 8:
            return 1e9
        q, s, _ = cv2.calcOpticalFlowPyrLK(cv2.GaussianBlur(a, (0, 0), 1.2), cv2.GaussianBlur(b, (0, 0), 1.2), p + np.float32([x0, y0]), None, winSize=(31, 31), maxLevel=2)
        s = s.ravel() == 1
        M = cv2.estimateAffinePartial2D((p + np.float32([x0, y0]))[s], q[s], method=cv2.RANSAC, ransacReprojThreshold=.6)[0] if s.sum() >= 8 else None
        if M is None:
            return 1e9
        d = C.astype(np.float32) - cv2.warpAffine(a.astype(np.float32), M.astype(np.float32), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[y0:y1, x0:x1]
        out.append(float(np.sqrt(((d - cv2.GaussianBlur(d, (0, 0), 2.)) ** 2).mean())))
    return float(np.mean(out)) if out else 1e9


def fields(g):
    """a burst of frames (grey, 1920 x 1080) -> [(box in px, levels, blocks)] of the fields that flicker all through it"""
    if len(g) < 9:
        return []
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    hit, lev, n = np.zeros((H // B, W // B)), np.zeros((H // B, W // B)), 0
    for a, b in zip(g, g[1:]):
        q = pair(a, b, flow)
        hit, lev, n = hit + q[0], lev + q[1], n + 1
        if n == 2 and (hit > 0).sum() < FIELD:                                   # most pictures are done here
            return []
    k, lab, st, _ = cv2.connectedComponentsWithStats((hit >= OFTEN * n).astype(np.uint8), connectivity=8)
    out = [((int(x) * B, int(y) * B, int(x + w) * B, int(y + h) * B), float(lev[lab == i].mean() / n), int(m)) for i, (x, y, w, h, m) in enumerate(st) if i and m >= FIELD]
    return sorted([q for q in out if held(g, q[0]) >= .9 * LEVELS], key=lambda q: -q[2])


def look_at(film, scenes, first=0.0, jobs=3, step=2.0):
    """scenes: [(id, start, end)] in film seconds, without the moving footage -> [(second, scene, what is wrong)], one line a scene"""
    todo = [(i, round(a + .1 + k * step, 3)) for i, a, b in scenes for k in range(max(1, int((b - a - .15 - N / 30) / step) + 1)) if a + .1 + k * step + N / 30 <= b + .01 and a + .1 + k * step >= first]
    was = cv2.getNumThreads()
    cv2.setNumThreads(1)
    try:
        with ThreadPoolExecutor(max(1, jobs)) as ex:
            got = list(ex.map(lambda q: (*q, fields(grab(film, q[1] - first))), todo))
    finally:
        cv2.setNumThreads(was)
    out = []
    for i in dict.fromkeys(q[0] for q in got):
        L = [(t, f) for s, t, F in got if s == i for f in F[:1]]
        if L:
            t, (box, lev, n) = max(L, key=lambda q: q[1][2])
            out.append((round(L[0][0], 2), i, f"the fine lines at {box[0]},{box[1]} to {box[2]},{box[3]} flicker by {lev:.0f} levels from frame to frame while the picture only creeps: {DO}"))
    return out
