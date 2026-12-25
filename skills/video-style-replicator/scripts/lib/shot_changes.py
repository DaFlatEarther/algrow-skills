#!/usr/bin/env python3
"""
analyze.py changes - the ONE shot-change detector of the skill. analyze.py, analyze.py camera and compare.py diff (style mode,
through compare.py stats) all call it, so a cut means the same thing everywhere and the three give the same cuts per minute.

    python analyze.py changes VIDEO [--from S] [--to S] [--fps 60] [--json OUT.json]
    python analyze.py changes compare REF.json OURS.json [--json report.json]
        (REF / OURS: a changes.json from this script, an analysis.json, a merged.json or a camera_moves.json)

Definitions
  Shot changes (each starts a new shot and counts in cuts_per_min):
    cut        the frame shares no geometry with the frame before it: a new picture in one frame
    reframe    a one-frame jump to a tighter or wider framing of the same picture (a punch-in by cut)
    dissolve   a run of frames that blend picture A into picture B
    whip_cut   a run of blurred or fast-moving frames (a whip pan, or the next picture sliding or pushing in) that ends
               on a new picture
    flash_cut  a light (or dark) flash that hides the change to a new picture
  Not shot changes (the same picture before and after; listed with their kind, never counted as cuts):
    whip       a blurred fast move that lands back on the same picture
    flash      a light flash or a blink on the same picture
    shake      the same picture moved or blurred by the camera (an impact shake, a fast move, a focus pull)
    motion     the same picture, held, with a subject moving inside it
    pop_in     something appears on or leaves the same picture (text, a box, a card or a photo sliding in)
    dim        the same picture made darker or brighter
    fade       a fade to black (or the opening fade from black): the change is counted when the next picture arrives

How a change is found
  1. A 64x36 grey pass gives the frame difference. Candidates are one-frame spikes (against the frames that change
     around them, so footage animated on twos does not fire) and runs of frames that all change (dissolves, whips,
     slides, flashes that fade). A spike inside a run belongs to the run.
  2. For each candidate, the last frame before it (A) and the first frame after it (B) are compared at 480 px:
     same geometry (ORB + RANSAC, and the warped A must match B) or the same coarse picture means the same picture.
     That single test decides "change" or "not a change"; the frames inside the run only name the kind.
     A cut that lands inside a whip or a flash is therefore never merged into it: A and B differ.

Pace
  cuts_per_min = shot changes per minute. Segments: a run of 3+ shots that each last under --montage-s (default
  1.2 s) is a montage beat; the rest is a documentary stretch. pace.by_segment gives cuts per minute for each type,
  and compare scores a sample against the reference's matching segment type, not against a global average.

Needs ffmpeg / ffprobe on PATH, numpy, opencv-python.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

CHANGE_KINDS = ("cut", "reframe", "dissolve", "whip_cut", "flash_cut")
NOT_CHANGE_KINDS = ("whip", "flash", "shake", "motion", "pop_in", "dim", "fade")
MONTAGE_S = 1.2
LOOK = 8                       # frames looked at on each side of a candidate
ORB = cv2.ORB_create(1500, scaleFactor=1.2, nlevels=8, edgeThreshold=15, fastThreshold=10)
BF = cv2.BFMatcher(cv2.NORM_HAMMING)


def r3(x):
    return None if x is None else round(float(x), 3)


# ================================================================ decoding
def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    fps = 30.0
    for k in ("avg_frame_rate", "r_frame_rate"):
        try:
            n, d = s.get(k, "0/0").split("/")
            v = float(n) / float(d)
            if 1 <= v <= 240:
                fps = v
                break
        except (ValueError, ZeroDivisionError):
            pass
    return int(s.get("width", 0)), int(s.get("height", 0)), fps, float(j.get("format", {}).get("duration") or 0)


def decode(path, t0, t1, fps, w, h):
    """grey frames (h, w) uint8 from t0 to t1 at fps"""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, t0):.4f}", "-i", str(path), "-t", f"{t1 - t0:.4f}", "-an",
           "-vf", f"fps={fps},scale={w}:{h}:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = w * h
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w)
    p.stdout.close()
    p.wait()


def coarse_curves(path, t0, t1, fps, blends=None):
    """64x36 grey pass: diff (mean |f - previous|, first value 0), luma, dk (mean |f - the frame K back|, K = fps / 6:
    a slow dissolve changes little per frame but a lot over K frames)"""
    K = max(2, int(round(fps / 6)))
    diff, luma, dk, ring = [], [], [], []
    # In a long crossfade no single frame has a large jump. Check the actual
    # midpoint picture, independently of how busy the rest of the film is.
    spans = [2 * max(2, round(fps*sec/2)) for sec in (.6, 1.0, 1.5)]
    recent = []
    step = max(1, round(fps/8))
    for f in decode(path, t0, t1, fps, 64, 36):
        f = f.astype(np.int16)
        diff.append(0.0 if not ring else float(np.abs(f - ring[-1]).mean()))
        dk.append(float(np.abs(f - ring[0]).mean()) if len(ring) == K else 0.0)
        luma.append(float(f.mean()))
        if blends is not None:
            recent.append(f)
            if len(recent) > spans[-1]+1:
                recent.pop(0)
            end = len(diff)-1
            if end % step == 0:
                for span in spans:
                    if span >= len(recent):
                        break
                    a, m, b = recent[-1-span], recent[-1-span//2], recent[-1]
                    distance = float(np.abs(a-b).mean())
                    if distance < 20 or max(diff[end-span+1:]) > distance*.39:
                        continue
                    residual = float(np.abs(a+b-2*m).mean())/(2*distance)
                    if residual < .25 and is_blend(a, m, b):
                        blends.append((residual, end-span+1, end))
        ring.append(f)
        if len(ring) > K:
            ring.pop(0)
    return np.array(diff), np.array(luma), np.array(dk)


# ================================================================ pair tests (shared by every tool)
def sharpness(g):
    b = cv2.GaussianBlur(g, (3, 3), 0)
    return float(cv2.Laplacian(b, cv2.CV_32F).var())


def anisotropy(g):
    gx = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)).mean()
    gy = np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)).mean()
    return float(gx / max(gy, 1e-6))


def low_freq_corr(a, b):
    """best correlation of the two coarse pictures (40x22, blurred) over shifts of up to 3 px"""
    ta, tb = [cv2.GaussianBlur(cv2.resize(g, (40, 22), interpolation=cv2.INTER_AREA).astype(np.float32), (3, 3), 0)
              for g in (a, b)]
    best = -1.0
    for dy in range(-2, 3):
        for dx in range(-3, 4):
            A = ta[max(0, dy):22 + min(0, dy), max(0, dx):40 + min(0, dx)]
            B = tb[max(0, -dy):22 + min(0, -dy), max(0, -dx):40 + min(0, -dx)]
            A, B = A - A.mean(), B - B.mean()
            d = float(np.sqrt((A * A).sum() * (B * B).sum()))
            if d > 1e-3:
                best = max(best, float((A * B).sum()) / d)
    return best


def to3(M):
    return np.vstack([M, [0, 0, 1]])


def _orb(g):
    return ORB.detectAndCompute(g, None)


def pair_similarity(a, b, fa=None, fb=None, thr=3.0):
    """similarity a -> b from ORB + RANSAC: (M 3x3, inliers, ratio) or None"""
    ka, da = fa or _orb(a)
    kb, db = fb or _orb(b)
    if da is None or db is None or len(ka) < 25 or len(kb) < 25:
        return None
    pairs = BF.knnMatch(da, db, k=2)
    good = [m[0] for m in pairs if len(m) == 2 and m[0].distance < 0.8 * m[1].distance]
    if len(good) < 18:
        return None
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=thr,
                                         maxIters=2000, confidence=0.99)
    if M is None or inl is None:
        return None
    n = int(inl.sum())
    if n < 15 or n / len(good) < 0.3:
        return None
    sc_ = math.hypot(M[0, 0], M[1, 0])
    if not 0.4 < sc_ < 2.5:                       # a degenerate fit (all points on a line, a scale of 0)
        return None
    pts = src[inl.ravel().astype(bool)]
    hull = cv2.contourArea(cv2.convexHull(pts)) / float(a.shape[0] * a.shape[1]) if len(pts) >= 3 else 0.0
    return to3(M), n, n / len(good), hull


def _hp(x):
    """structure only: a brightness change (a dim, a flash, a card's glow) does not count"""
    return cv2.GaussianBlur(x, (0, 0), 2) - cv2.GaussianBlur(x, (0, 0), 12)


def warp_agrees(a, b, M):
    """does the similarity M (a -> b) explain b? The warped a must match b much better than a does as it is, or
    match it closely: features on a screen-fixed overlay (grain, vignette, a bug) can fit a transform across a cut.
    Tested on the raw picture and on its structure (high-pass), and cell by cell (a card or a word over part of the
    picture leaves the other cells agreeing)."""
    h, w_ = a.shape
    af, bf = a.astype(np.float32), b.astype(np.float32)
    wa = cv2.warpAffine(af, M[:2], (w_, h), flags=cv2.INTER_LINEAR)
    valid = cv2.warpAffine(np.ones_like(a, np.uint8), M[:2], (w_, h), flags=cv2.INTER_NEAREST) > 0
    valid = cv2.erode(valid.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    if valid.mean() < 0.4:
        return False
    sa, sb, ra = cv2.GaussianBlur(wa, (0, 0), 2), cv2.GaussianBlur(bf, (0, 0), 2), cv2.GaussianBlur(af, (0, 0), 2)
    res = float(np.abs(sa - sb)[valid].mean())
    raw = float(np.abs(ra - sb).mean())
    if res <= 12 or res <= 0.6 * raw:
        return True
    ha, hb, hr = _hp(wa), _hp(bf), _hp(af)
    res_h, raw_h = float(np.abs(ha - hb)[valid].mean()), float(np.abs(hr - hb).mean())
    if res_h <= 0.6 * raw_h and raw_h >= 2:
        return True
    return warp_cell_share(ha, hb, valid, hr) >= 0.6


def warp_cell_share(sa, sb, valid, ra, rows=4, cols=6):
    """share of the 4x6 cells where the warped frame matches the next one (a local overlay leaves the rest agreeing)"""
    h, w = sb.shape
    ok = tot = 0
    for r in range(rows):
        for c in range(cols):
            sl = (slice(r * h // rows, (r + 1) * h // rows), slice(c * w // cols, (c + 1) * w // cols))
            v = valid[sl]
            if v.mean() < 0.5:
                continue
            tot += 1
            res = float(np.abs(sa[sl] - sb[sl])[v].mean())
            raw = float(np.abs(ra[sl] - sb[sl]).mean())
            if res <= 3 or res <= 0.6 * raw:
                ok += 1
    return ok / tot if tot else 0.0


def ncc_cell_share(a, b, valid=None, rows=4, cols=6):
    """share of the textured 4x6 cells whose structure (high-pass) correlates between a and b (>= 0.5): a dim or a
    flash keeps it, a new picture breaks it, a card over part of the frame breaks only its own cells"""
    ha, hb = _hp(a.astype(np.float32)), _hp(b.astype(np.float32))
    h, w = ha.shape
    ok = tot = 0
    for r in range(rows):
        for c in range(cols):
            sl = (slice(r * h // rows, (r + 1) * h // rows), slice(c * w // cols, (c + 1) * w // cols))
            x, y = ha[sl], hb[sl]
            if valid is not None:
                v = valid[sl]
                if v.mean() < 0.5:
                    continue
                x, y = x[v], y[v]
            if x.std() < 1.5 and y.std() < 1.5:
                continue
            tot += 1
            x, y = x - x.mean(), y - y.mean()
            if float((x * y).sum()) / max(math.sqrt(float((x * x).sum() * (y * y).sum())), 1e-6) >= 0.5:
                ok += 1
    return ok / tot if tot >= 4 else 0.0


def jump_of(M, w):
    s = math.sqrt(abs(np.linalg.det(M[:2, :2])))
    return s, math.hypot(M[0, 2], M[1, 2]) / w


def is_blend(a, m, b):
    """frame m looks like the average of a and b (the middle of a dissolve)"""
    def small(g):
        return cv2.GaussianBlur(cv2.resize(g, (48, 27), interpolation=cv2.INTER_AREA).astype(np.float32), (3, 3), 0).ravel()
    A, M, B = small(a), small(m), small(b)

    def corr(x, y):
        x, y = x - x.mean(), y - y.mean()
        return float((x * y).sum() / max(math.sqrt(float((x * x).sum() * (y * y).sum())), 1e-6))
    cm = corr(M, (A + B) / 2)
    gap = float(B.mean() - A.mean())
    between = abs(gap) >= 20 and 0.2 <= float(M.mean() - A.mean()) / gap <= 0.8
    return cm >= 0.85 and (between or cm > max(corr(M, A), corr(M, B)) + 0.01) and corr(A, B) < 0.9


def change_kind(a, b):
    """grey frames a (before) and b (after) of the SAME picture: 'pop' (something added or removed in a region),
    'dim' (the picture darker or brighter) or 'other'. (analyze.py's pop-in test, on grey frames)"""
    A, B = [cv2.GaussianBlur(cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA), (3, 3), 0).astype(np.float32)
            for f in (a, b)]
    k3 = np.ones((3, 3), np.uint8)
    ch = (A > cv2.dilate(B, k3) + 22) | (A < cv2.erode(B, k3) - 22) | (B > cv2.dilate(A, k3) + 22) | (B < cv2.erode(A, k3) - 22)
    s = float(ch.mean())
    fa = np.abs(A - np.median(A)) > 26
    ink_a = np.abs(A - np.median(A)) > 60
    ink_b = np.abs(B - np.median(B)) > 60
    kept_ink = float((ink_a & ~ch).sum()) / float(ink_a.sum()) if ink_a.mean() >= 0.002 else 1.0
    ratio = (B.mean() + 1) / (A.mean() + 1)
    if s < 0.6 and kept_ink >= 0.5 and 0.7 <= ratio <= 1.45:
        return "pop"
    if s < 0.3 and 0.75 <= ratio <= 1.33 and ink_b.mean() >= 0.002:
        if float((ink_b & ~ch).sum()) / float(ink_b.sum()) >= 0.8:
            return "pop"
    m = cv2.dilate((ink_a | ink_b | fa).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if m.sum() >= 200 and (ratio < 0.7 or ratio > 1.4) and A[m].std() > 4 and B[m].std() > 4:
        if float(np.corrcoef(A[m], B[m])[0, 1]) >= 0.85:
            return "dim"
    return "other"


def held_share(a, b, thr=3.0):
    """share of the frame (32x18 cells, blurred) where nothing changed between a and b"""
    A, B = [cv2.GaussianBlur(cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32), (3, 3), 0)
            for f in (a, b)]
    return float((np.abs(A - B) < thr).mean())


def is_black(g):
    return float(g.mean()) < 14 and float(g.std()) < 8


def is_blank(g):
    """a black or a white frame (a dip, a flash frame): no picture to compare"""
    m, sd = float(g.mean()), float(g.std())
    return (m < 14 and sd < 8) or (m > 232 and sd < 12)


def contained(A, B, scales=(1.25, 1.5, 1.8, 2.2, 2.7, 3.3, 4.0, 5.0)):
    """is B a zoomed-in part of A, or A a zoomed-in part of B (a zoom whip on the same picture)?
    -> (best correlation, signed scale). The small picture and the matched patch must both hold structure."""
    def prep(g, w=192):
        return cv2.GaussianBlur(cv2.resize(g, (w, max(2, int(g.shape[0] * w / g.shape[1]))), interpolation=cv2.INTER_AREA),
                                (0, 0), 1.5).astype(np.float32)
    best = (-1.0, None)
    for big, small, sign in ((A, B, 1), (B, A, -1)):
        P = prep(big)
        for s in scales:
            q = prep(small, int(round(192 / s)))
            if q.shape[0] < 10 or q.std() < 6:
                continue
            res = cv2.matchTemplate(P, q, cv2.TM_CCOEFF_NORMED)
            _, v, _, loc = cv2.minMaxLoc(res)
            patch = P[loc[1]:loc[1] + q.shape[0], loc[0]:loc[0] + q.shape[1]]
            if patch.std() < 6 or not 0.5 < patch.std() / q.std() < 2.0:
                continue
            if v > best[0]:
                best = (float(v), sign * s)
    return best


def same_picture(A, B, w):
    """(same, info): do A and B show the same picture (moved, blurred, flashed, dimmed or with something added)?"""
    r = pair_similarity(A, B, thr=4.0)
    if r is None and (A.mean() < 70 or B.mean() < 70):          # dark frames: match on equalised copies
        r = pair_similarity(cv2.equalizeHist(A), cv2.equalizeHist(B), thr=4.0)
    if r is not None:
        s, sh = jump_of(r[0], w)
        ok = warp_agrees(A, B, r[0])
        if not ok and r[1] >= 60 and r[2] >= 0.6:
            # strong geometry: the same picture, with a card, a word, a dim or a flash over part of it. Across a real
            # cut only a screen-fixed overlay (grain, a bug, a frame) fits, and it fits "no move": then the picture's
            # structure must agree too
            moved = abs(s - 1) > 0.004 or sh > 0.004
            if moved:
                ok = (r[1] >= 100 and r[2] >= 0.7) or r[3] >= 0.25
            elif r[3] >= 0.1:
                h_, w_ = A.shape
                valid = cv2.warpAffine(np.ones_like(A, np.uint8), r[0][:2], (w_, h_), flags=cv2.INTER_NEAREST) > 0
                ok = ncc_cell_share(cv2.warpAffine(A, r[0][:2], (w_, h_)), B, valid) >= 0.4
        if ok:
            return True, {"scale": round(s, 4), "shift": round(sh, 4), "via": "geometry", "inliers": r[1]}
    lf = low_freq_corr(A, B)
    if lf >= 0.93:
        return True, {"via": "coarse", "corr": round(lf, 3)}
    # a big card or photo over a held, flat ground: few features, but most of the frame is unchanged
    ck = change_kind(A, B)
    if held_share(A, B) >= 0.55 and ck == "pop":
        return True, {"via": "held ground", "held": round(held_share(A, B), 3)}
    if ck == "dim":
        return True, {"via": "dim"}
    return False, {"corr": round(lf, 3)}


def blur_streak(sharp, blurred, horizontal=True, lengths=(2, 4, 6, 9, 13, 18, 25, 35, 50, 70)):
    """length of the motion-blur streak in `blurred`, as a share of the frame width: the box-blur length (along the
    whip's axis) that brings the sharp neighbour frame to the same sharpness. A whip's speed (and so its distance:
    streak x blurred frames) can be read across a cut, where no transform links the two pictures."""
    target = sharpness(blurred)
    best, w = None, sharp.shape[1]
    ra = anisotropy(blurred) / max(anisotropy(sharp), 1e-6)
    if 0.85 <= ra <= 1.18:
        return None                    # a round blur (a defocus or a gaussian whip): no streak to read
    for L in lengths:
        k = (L, 1) if horizontal else (1, L)          # cv2 ksize is (width, height)
        v = sharpness(cv2.blur(sharp, k))
        if v <= target:
            best = L
            break
    if best is None:
        return None                    # blurrier than any streak along one axis: a heavy round blur
    return round(best / w, 4)


def zoom_chain(frames, i_from, i_to, w, links=5):
    """a zoom whip on the same picture: frames sampled across the run, each linked to the next one (the same picture,
    or a zoomed part of it), and the links zoom the same way by 1.4x or more in total -> (True, total zoom) or (False, None)"""
    idx = sorted(set(np.linspace(i_from, i_to, links + 1).astype(int).tolist()))
    total, signs = 1.0, []
    for i, j in zip(idx[:-1], idx[1:]):
        cv_, sc_ = contained(frames[i], frames[j], (1.1, 1.25, 1.5, 1.8, 2.2))
        if cv_ >= 0.8 and sc_:
            total *= abs(sc_)
            signs.append(1 if sc_ > 0 else -1)
        elif not same_picture(frames[i], frames[j], w)[0]:
            return False, None
    if total >= 1.4 and signs and abs(sum(signs)) == len(signs):
        return True, round(total if signs[0] > 0 else 1 / total, 2)
    return False, None


def _blurred_fast(frames, s0, s1, w):
    """(blur frames, directional, moving) of the run s0..s1 (indices into frames), against the frames around it"""
    n = len(frames)
    base = [k for k in list(range(max(0, s0 - LOOK), max(0, s0 - 1))) + list(range(min(n, s1 + 2), min(n, s1 + 1 + LOOK)))]
    if len(base) < 2:
        return 0, False, False
    sh_b = float(np.median([sharpness(frames[k]) for k in base]))
    an_b = float(np.median([anisotropy(frames[k]) for k in base]))
    blur, ratios = 0, []
    for k in range(s0, s1 + 1):
        if sh_b > 5 and sharpness(frames[k]) < 0.45 * sh_b:
            blur += 1
            ratios.append(anisotropy(frames[k]) / max(an_b, 1e-6))
    directional = bool(ratios) and (np.median(ratios) < 0.75 or np.median(ratios) > 1.33)
    fast = 0
    for k in range(max(0, s0 - 1), min(n - 1, s1 + 1)):
        (dx, dy), _ = cv2.phaseCorrelate(cv2.GaussianBlur(frames[k], (0, 0), 2).astype(np.float32),
                                         cv2.GaussianBlur(frames[k + 1], (0, 0), 2).astype(np.float32))
        if math.hypot(dx, dy) >= 0.03 * w:
            fast += 1
    return blur, directional, fast >= 1


def _isolated(diff, i):
    if i < 1 or i >= len(diff) - 1:
        return True
    return max(diff[i - 1], diff[i + 1]) <= 0.5 * diff[i]


def _still_around(frames, k):
    """a reframe is a jump between two held framings: the frames on each side barely zoom"""
    for p_, q_ in ((k - 2, k - 1), (k, k + 1)):
        if p_ < 0 or q_ >= len(frames):
            continue
        r = pair_similarity(frames[p_], frames[q_])
        if r is not None and abs(jump_of(r[0], frames[0].shape[1])[0] - 1) >= 0.012:
            return False
    return True


def classify(frames, k0, s0, s1, peak, w, luma=None, diff=None):
    """Classify one candidate. frames: grey frames of the window (index 0 = video frame k0); s0..s1 = the changing
    frames (video indices; for a one-frame spike s0 = s1 = the first new frame); peak = the spike frame or None.
    Returns (kind, info)."""
    i0, i1 = s0 - k0, s1 - k0
    A, B = frames[max(0, i0 - 1)], frames[min(len(frames) - 1, i1 + 1 if s1 > s0 else i1)]
    if s1 == s0:                                  # one-frame spike: A = the last old frame, B = the first new frame
        A, B = frames[max(0, i0 - 1)], frames[i0]
    if is_blank(B) and not is_blank(A):
        return "to_blank", {"blank": "white" if B.mean() > 128 else "black", "_A": A}
    if is_blank(A) and not is_blank(B):
        return "from_blank", {"blank": "white" if A.mean() > 128 else "black", "_B": B}
    same, info = same_picture(A, B, w)
    lum = [float(f.mean()) for f in frames[max(0, i0 - 1):i1 + 2]]
    lum_ab = (float(A.mean()) + float(B.mean())) / 2
    bright = max(lum) - max(float(A.mean()), float(B.mean())) >= 25 or min(lum) <= min(float(A.mean()), float(B.mean())) - 35
    nblur, directional, moving = _blurred_fast(frames, max(0, i0 - 1), min(len(frames) - 1, i1 + 1), w)
    run = s1 - s0 + 1
    if same:
        s = info.get("scale", 1.0)
        if run == 1 and abs(s - 1) >= 0.035 and info.get("via") == "geometry" and _still_around(frames, i0) \
                and (diff is None or _isolated(diff, s0)):
            return "reframe", info
        if bright and run <= int(LOOK * 1.5):
            return "flash", info
        if nblur >= 1 and directional and moving:
            return "whip", {**info, "blur_frames": nblur}
        if info.get("via") == "held ground":
            return "pop_in", info
        if info.get("via") == "dim":
            return "dim", info
        if abs(float(A.mean()) - float(B.mean())) >= 12 and info.get("shift", 0) < 0.02 and abs(s - 1) < 0.02 \
                and change_kind(A, B) != "pop":
            return "dim", info
        if info.get("via") == "geometry" and abs(s - 1) < 0.006 and info.get("shift", 1) < 0.004:
            ck = change_kind(A, B)
            return ({"pop": "pop_in", "dim": "dim"}.get(ck, "motion")), info
        if info.get("via") == "coarse" and abs(float(A.mean()) - float(B.mean())) >= 12:
            return "dim", info
        return "shake", info
    # a new picture
    if bright:
        return "flash_cut", {**info, "lum_peak": round(max(lum) - lum_ab, 1)}
    if run >= 3:
        m = frames[(i0 + i1) // 2]
        if is_blend(A, m, B):
            return "dissolve", {**info, "dur_frames": run}
    if nblur >= 2 and run >= 3:
        ok_, z_ = zoom_chain(frames, max(0, i0 - 1), min(len(frames) - 1, i1 + 1), w)
        if ok_:                          # a zoom whip into (or out of) the same picture
            return "whip", {**info, "axis": "zoom", "zoom": z_, "blur_frames": nblur}
    if nblur >= 1 and (directional or moving):
        bi = [k for k in range(i0, i1 + 1) if 0 <= k < len(frames)]
        sh_ = [sharpness(frames[k]) for k in bi]
        if bi:
            kb = bi[int(np.argmin(sh_))]
            horiz = anisotropy(frames[kb]) / max(anisotropy(A), 1e-6) <= 1.0
            streak = blur_streak(A, frames[kb], horiz)
            info.update(axis="x" if horiz else "y", streak=streak, blur_kind="directional" if streak else "round",
                        dist_est=round(streak * nblur, 3) if streak else None)
            if not streak and not moving:      # a cut hidden in a round blur (a focus pull across the cut): no whip
                return "cut", {**info, "through": "defocus", "blur_frames": nblur}
        return "whip_cut", {**info, "blur_frames": nblur}
    if run >= 3 and moving:
        return "whip_cut", {**info, "through": "slide"}
    # a big card or photo popping onto a held ground with too few features: the change is local
    if held_share(A, B) >= 0.55 and change_kind(A, B) == "pop":
        return "pop_in", info
    if run >= 6:
        # a long run of change (a moving shot with words popping over it): the two ends can be far apart, but if
        # every short step through the run keeps the same picture there is no cut in it
        idx = sorted(set(np.linspace(max(0, i0 - 1), min(len(frames) - 1, i1 + 1), max(2, run // 6 + 2)).astype(int).tolist()))

        def link(a, b, depth=0):
            if same_picture(frames[a], frames[b], w)[0]:
                return True
            if b - a <= 1 or depth >= 3:          # a real cut fails even between neighbouring frames
                return False
            m = (a + b) // 2                       # a fast move: split the step until it holds
            return link(a, m, depth + 1) and link(m, b, depth + 1)
        if all(link(a, b) for a, b in zip(idx[:-1], idx[1:])):
            return "motion", {**info, "via": "chain", "links": len(idx) - 1}
    return "cut", info


# ================================================================ candidates
def spike_candidates(d, extra=()):
    c = set(int(x) for x in extra if 0 < int(x) < len(d))
    for i in range(1, len(d)):
        nb = np.concatenate([d[max(1, i - 8):max(1, i - 1)], d[i + 2:i + 9]])
        moving = nb[nb > 0.35]          # pictures animated on twos / threes: compare with the frames that change
        med = float(np.median(moving)) if len(moving) >= 2 else 0.0
        if d[i] >= 5 and d[i] > 3 * max(med, 0.6):
            c.add(i)
    out = []
    for i in sorted(c):
        if out and i - out[-1] < 3:
            if d[i] > d[out[-1]]:
                out[-1] = i
            continue
        out.append(i)
    return out


def run_candidates(d, fps):
    """runs of frames that all change more than the frames around them (dissolves, whips, slides, fading flashes)"""
    n = len(d)
    out = []
    minlen = max(3, int(round(0.07 * fps)))
    i = 1
    while i < n:
        lo, hi = max(1, i - int(fps)), min(n, i + int(fps))
        med = float(np.median(d[lo:hi]))
        if d[i] >= 1.0 and d[i] >= 2.0 * max(med, 0.3):
            j = i
            while j + 1 < n and d[j + 1] >= 1.0 and d[j + 1] >= 1.5 * max(med, 0.3):
                j += 1
            if minlen <= j - i + 1 <= int(1.5 * fps):
                out.append((i, j))
            i = j + 1
            continue
        i += 1
    return out


def gradual_candidates(dk, diff, fps):
    """slow transitions: the change over K frames stands out while no single frame jumps (a long dissolve)"""
    K = max(2, int(round(fps / 6)))
    med = float(np.median(dk[K:])) if len(dk) > K else 0.0
    out = []
    for a, b in _runs(dk >= max(8.0, 5 * med)):
        s0, s1 = max(1, a - K + 1), b
        if s1 - s0 + 1 <= int(1.5 * fps) + K and float(diff[s0:s1 + 1].max(initial=0)) < 14:
            out.append((s0, s1))
    return out


def _runs(mask):
    out, s = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and s is None:
            s = i
        elif not m and s is not None:
            out.append((s, i - 1))
            s = None
    return out


def candidates(diff, fps, extra=(), dk=None):
    """[(s0, s1, peak)]: one-frame spikes (s0 = s1 = peak) and runs (with the strongest spike inside, if any)"""
    spikes = spike_candidates(diff, extra)
    runs = run_candidates(diff, fps) + (gradual_candidates(dk, diff, fps) if dk is not None else [])
    items, used = [], set()
    for s0, s1 in runs:
        inside = [c for c in spikes if s0 - 2 <= c <= s1 + 2]
        used.update(inside)
        pk = max(inside, key=lambda c: diff[c]) if inside else None
        # a sharp jump at the start or end of a run whose other frames are calm: the run is the fade after a cut
        items.append((min(s0, pk) if pk else s0, max(s1, pk) if pk else s1, pk))
    items += [(c, c, c) for c in spikes if c not in used]
    items.sort()
    merged = []
    for it in items:
        if merged and it[0] <= merged[-1][1] + 1:
            a0, a1, ap = merged[-1]
            pk = ap if it[2] is None or (ap is not None and diff[ap] >= diff[it[2]]) else it[2]
            merged[-1] = (a0, max(a1, it[1]), pk)
        else:
            merged.append(it)
    return merged


# ================================================================ detect
def detect(path, t0=None, t1=None, fps=None, width=480, extra_times=(), verbose=False):
    """Find and classify every shot change (and every non-change spike) of VIDEO between t0 and t1.
    Returns {"fps", "from", "to", "duration", "changes": [{t, kind, change, frame, span, info}], "pace": {...}}.
    Times are seconds from t0."""
    VW, VH, sfps, vdur = probe(path)
    fps = fps or min(60.0, round(sfps, 3))
    t0 = 0.0 if t0 is None else float(t0)
    t1 = vdur if not t1 else float(t1)
    h = max(2, int(round(VH * width / max(VW, 1) / 2)) * 2) if VW else 270
    blends = []
    diff, luma, dk = coarse_curves(path, t0, t1, fps, blends)
    n = len(diff)
    extra = [int(round((t - t0) * fps)) for t in extra_times]
    for a_, b_ in _runs((luma < 14) | (luma > 232)):       # dips to black and white frames: both ends are candidates
        if b_ - a_ >= 1:
            extra += [a_, b_ + 1]
    items = candidates(diff, fps, extra, dk)
    for _, start, end in sorted(blends):
        if not any(start <= hi and end >= lo for lo, hi, _ in items):
            items.append((start, end, None))
    items.sort()
    # windows to keep from the 480 px pass
    wins = [(max(0, s0 - LOOK - 1), min(n - 1, s1 + LOOK + 1)) for s0, s1, _ in items]
    out = []
    buf, k = {}, 0
    pend = list(range(len(items)))
    for fi, g in enumerate(decode(path, t0, t1, fps, width, h)):
        if any(wins[j][0] <= fi <= wins[j][1] for j in pend):
            buf[fi] = g
        while pend and fi >= wins[pend[0]][1]:
            j = pend.pop(0)
            a, b = wins[j]
            fr = [buf[x] for x in range(a, b + 1) if x in buf]
            if len(fr) == b - a + 1:
                s0, s1, pk = items[j]
                kind, info = classify(fr, a, s0, s1, pk, width, luma, diff)
                out.append(_rec(kind, info, s0, s1, pk, fps))
            lo = wins[pend[0]][0] if pend else fi + 1
            for x in [x for x in buf if x < lo]:
                del buf[x]
    for j in pend:                                   # the window ran past the end: classify with what is there
        a, b = wins[j]
        fr = [buf[x] for x in range(a, b + 1) if x in buf]
        s0, s1, pk = items[j]
        if len(fr) >= (s1 - a) + 2:
            kind, info = classify(fr, a, s0, min(s1, a + len(fr) - 2), pk, width, luma, diff)
            out.append(_rec(kind, info, s0, s1, pk, fps))
    out = pair_blanks(sorted(out, key=lambda c: c["t"]), width)
    dur = n / fps
    res = {"video": str(path), "fps": fps, "from": r3(t0), "to": r3(t1), "duration": r3(dur), "frames": n,
           "changes": out, "pace": pace(out, dur)}
    if verbose:
        for c in out:
            print(f"  {c['t']:8.3f}  {c['kind']:9s} {'CHANGE' if c['change'] else ''}  {c.get('info', {})}")
    return res


def pair_blanks(out, w):
    """a change through a black or white frame is counted once: when the picture before the blank differs from the
    picture after it, the cut is the moment the old picture leaves (flash_cut for white, cut for a dip to black);
    the same picture on both sides is a flash or a blink (not a change); a blank to the end is a fade out"""
    res = []
    for k, c in enumerate(out):
        if c["kind"] == "to_blank":
            A = c["info"].pop("_A")
            nxt = next((d for d in out[k + 1:] if d["kind"] in ("from_blank", "to_blank")), None)
            if nxt is None or nxt["kind"] != "from_blank":
                c.update(kind="fade", change=False)
                c["info"]["note"] = "fades out (no picture after the blank in this window)"
            else:
                same, inf = same_picture(A, nxt["info"]["_B"], w)
                white = c["info"]["blank"] == "white"
                if same:
                    c.update(kind="flash" if white else "fade", change=False)
                else:
                    c.update(kind="flash_cut" if white else "cut", change=True)
                    c["info"]["through"] = c["info"]["blank"]
                c["info"]["blank_s"] = r3(nxt["t"] - c["t"])
        elif c["kind"] == "from_blank":
            c["info"].pop("_B", None)
            c.update(kind="fade", change=False)
            c["info"]["note"] = "the picture comes back from the blank (the change, if any, is counted where it left)"
        res.append(c)
    return res


def _rec(kind, info, s0, s1, pk, fps):
    f = pk if pk is not None else (s0 + s1 + 1) // 2
    if kind == "dissolve":
        f = (s0 + s1 + 1) // 2
    return {"t": r3(f / fps), "kind": kind, "change": kind in CHANGE_KINDS, "frame": int(f),
            "span": [int(s0), int(s1)], "span_s": [r3(s0 / fps), r3((s1 + 1) / fps)], "info": info}


# ================================================================ pace
def pace(changes, duration, montage_s=MONTAGE_S):
    """cuts per minute (shot changes), per kind, and by segment type (documentary stretch vs montage beat)"""
    dur = float(duration or 0)
    if dur <= 0:
        return {}
    ts = sorted(c["t"] for c in changes if c.get("change", c.get("kind") in CHANGE_KINDS))
    mins = dur / 60
    bounds = [0.0] + [t for t in ts if 0 < t < dur] + [dur]
    shots = [(a, b) for a, b in zip(bounds[:-1], bounds[1:]) if b > a]
    fast = [b - a < montage_s for a, b in shots]
    label = ["documentary"] * len(shots)
    i = 0
    while i < len(shots):
        if fast[i]:
            j = i
            while j + 1 < len(shots) and fast[j + 1]:
                j += 1
            if j - i + 1 >= 3:
                for k in range(i, j + 1):
                    label[k] = "montage"
            i = j + 1
        else:
            i += 1
    segs = []
    for (a, b), lab in zip(shots, label):
        if segs and segs[-1]["type"] == lab:
            segs[-1]["t1"] = r3(b)
            segs[-1]["shots"] += 1
        else:
            segs.append({"t0": r3(a), "t1": r3(b), "type": lab, "shots": 1})
    by = {}
    for lab in ("documentary", "montage"):
        ss = [s for s in segs if s["type"] == lab]
        sec = sum(s["t1"] - s["t0"] for s in ss)
        n = sum(s["shots"] for s in ss)
        by[lab] = {"seconds": r3(sec), "shots": n, "cuts_per_min": r3(n / sec * 60) if sec >= 3 else None}
    for s in segs:
        s["cuts_per_min"] = r3(s["shots"] / max(s["t1"] - s["t0"], 1e-3) * 60)
    kinds = {}
    for c in changes:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    lens = [b - a for a, b in shots]
    return {"duration_s": r3(dur), "changes": len(ts), "cuts_per_min": r3(len(ts) / mins),
            "hard_cuts_per_min": r3(sum(kinds.get(k, 0) for k in ("cut", "reframe")) / mins),
            "per_min": {k: r3(v / mins) for k, v in sorted(kinds.items())},
            "shot_len_median": r3(np.median(lens)) if lens else None,
            "montage_share": r3(by["montage"]["seconds"] / dur), "montage_s": montage_s,
            "by_segment": by, "segments": segs,
            "rule": "cuts_per_min = cut + reframe + dissolve + whip_cut + flash_cut per minute (shot_changes.py); "
                    "whips, flashes, shakes, pop-ins and dims on the same picture are not cuts"}


def merge_pace(paces):
    """pool several pace blocks (reference windows) into one"""
    ps = [p for p in paces if p and p.get("duration_s")]
    if not ps:
        return {}
    dur = sum(p["duration_s"] for p in ps)
    mins = dur / 60
    out = {"duration_s": r3(dur), "changes": sum(p["changes"] for p in ps), "windows": len(ps)}
    out["cuts_per_min"] = r3(out["changes"] / mins)
    out["hard_cuts_per_min"] = r3(sum((p.get("hard_cuts_per_min") or 0) * p["duration_s"] / 60 for p in ps) / mins)
    kinds = set(k for p in ps for k in (p.get("per_min") or {}))
    out["per_min"] = {k: r3(sum((p.get("per_min") or {}).get(k, 0) * p["duration_s"] / 60 for p in ps) / mins) for k in sorted(kinds)}
    by = {}
    for lab in ("documentary", "montage"):
        sec = sum(p["by_segment"][lab]["seconds"] for p in ps)
        n = sum(p["by_segment"][lab]["shots"] for p in ps)
        vals = [p["by_segment"][lab]["cuts_per_min"] for p in ps if p["by_segment"][lab]["cuts_per_min"] is not None
                and p["by_segment"][lab]["seconds"] >= 10]
        by[lab] = {"seconds": r3(sec), "shots": n, "cuts_per_min": r3(n / sec * 60) if sec >= 3 else None,
                   "spread": [r3(min(vals)), r3(np.percentile(vals, 25)), r3(np.percentile(vals, 75)), r3(max(vals))]
                   if len(vals) >= 2 else None}
    out["by_segment"] = by
    out["montage_share"] = r3(by["montage"]["seconds"] / dur)
    shares = [p.get("montage_share") or 0 for p in ps]
    out["montage_share_spread"] = [r3(min(shares)), r3(max(shares))]
    out["rule"] = ps[0].get("rule")
    return out


def load_pace(path_or_doc):
    """the pace block of a changes.json / analysis.json / merged.json / camera_moves.json (or a camera summary)"""
    d = path_or_doc if isinstance(path_or_doc, dict) else json.loads(Path(path_or_doc).read_text(encoding="utf-8"))
    for keys in (("pace",), ("summary", "pace"), ("summary", "shot_changes"), ("shot_changes", "pace")):
        x = d
        for k in keys:
            x = x.get(k) if isinstance(x, dict) else None
        if isinstance(x, dict) and x.get("by_segment"):
            return x
    if isinstance(d.get("changes"), list) and d.get("duration"):
        return pace(d["changes"], d["duration"])
    return None


def compare_pace(ref, ours):
    """rows (metric, reference, ours, status, err, hint): the sample's documentary stretches against the reference's
    documentary stretches, its montage beats against the reference's montage beats"""
    rows = []
    if not ref or not ours:
        return rows
    od = ours.get("duration_s") or 60

    def row(label, rv, ov, tol, key):
        if rv is None or ov is None:
            rows.append({"metric": label, "key": key, "reference": rv, "ours": ov, "status": "n/a", "err": 0, "hint": ""})
            return
        err = abs(ov - rv) / max(tol, 1e-6)
        st = "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF")
        rows.append({"metric": label, "key": key, "reference": r3(rv), "ours": r3(ov), "status": st, "err": round(err, 2),
                     "hint": "" if st == "PASS" else ("raise" if ov < rv else "lower")})
    for lab, name in (("documentary", "documentary stretches"), ("montage", "montage beats")):
        rs, os_ = ref["by_segment"][lab], ours["by_segment"][lab]
        if (rs.get("seconds") or 0) < 3 and (os_.get("seconds") or 0) < 3:
            continue
        rv, ov = rs.get("cuts_per_min"), os_.get("cuts_per_min")
        tol = 0.15 * (rv or 0)
        if rs.get("spread"):
            tol = max(tol, rs["spread"][2] - rs["spread"][1])
        if ov is not None:
            tol = max(tol, 60.0 / max(os_["seconds"], 1))     # one shot more or less in our sample's seconds
        row(f"cuts per minute, {name}", rv, ov, tol, f"pace.{lab}.cuts_per_min")
    sp = ref.get("montage_share_spread") or [ref.get("montage_share"), ref.get("montage_share")]
    row("share of time in montage beats", ref.get("montage_share"), ours.get("montage_share"),
        max(0.1, (sp[1] or 0) - (sp[0] or 0)) / (2 if ref.get("windows") else 1), "pace.montage_share")
    for k, lab in (("whip", "whips per minute (same picture)"), ("whip_cut", "whip cuts per minute"),
                   ("flash", "flashes per minute (same picture)"), ("pop_in", "pop-ins per minute")):
        rv, ov = (ref.get("per_min") or {}).get(k, 0.0), (ours.get("per_min") or {}).get(k, 0.0)
        if rv or ov:
            row(lab, rv, ov, max(0.35 * rv, 60.0 / od), f"pace.per_min.{k}")
    row("cuts per minute, whole window (for reference)", ref.get("cuts_per_min"), ours.get("cuts_per_min"),
        max(0.15 * (ref.get("cuts_per_min") or 0), 60.0 / od), "pace.cuts_per_min")
    return rows


def print_rows(rows, head="pace metric"):
    print(f"{head:48} {'reference':>10} {'ours':>10}  status")
    for r in rows:
        f = lambda v: "-" if v is None else f"{v:.3f}"
        print(f"{r['metric']:48} {f(r['reference']):>10} {f(r['ours']):>10}  {r['status']}"
              + (f"  ({r['hint']})" if r.get("hint") else ""))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        ap = argparse.ArgumentParser(prog="shot_changes.py compare")
        ap.add_argument("cmd")
        ap.add_argument("ref", nargs="+", help="reference pace sources (several windows are pooled), then OURS last")
        ap.add_argument("--json")
        a = ap.parse_args()
        refs, ours = a.ref[:-1], a.ref[-1]
        rp = merge_pace([load_pace(p) for p in refs]) if len(refs) > 1 else load_pace(refs[0])
        rows = compare_pace(rp, load_pace(ours))
        print_rows(rows)
        if a.json:
            Path(a.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--from", dest="t0", type=float)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--montage-s", type=float, default=MONTAGE_S)
    ap.add_argument("--json")
    a = ap.parse_args()
    try:
        import priority
        priority.apply()                       # the shared level: below normal, efficiency-mode throttling off
    except ImportError:
        pass
    r = detect(a.video, a.t0, a.t1, a.fps, verbose=True)
    if a.montage_s != MONTAGE_S:
        r["pace"] = pace(r["changes"], r["duration"], a.montage_s)
    p = r["pace"]
    print(f"{p['changes']} shot changes in {p['duration_s']} s: {p['cuts_per_min']} cuts/min "
          f"(documentary {p['by_segment']['documentary']['cuts_per_min']}, montage {p['by_segment']['montage']['cuts_per_min']}, "
          f"montage share {p['montage_share']}); per kind / min {p['per_min']}")
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1), encoding="utf-8")
        print(f"-> {a.json}")


if __name__ == "__main__":
    main()
