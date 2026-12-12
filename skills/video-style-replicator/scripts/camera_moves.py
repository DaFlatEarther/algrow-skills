#!/usr/bin/env python3
"""
Camera moves of a video, shot by shot: what kind of move, its numbers, its easing, and what triggers it.

    python camera_moves.py VIDEO --out DIR [--analysis analysis.json] [--from S --to S] [--words WORDS.json]
                           [--words-offset S] [--fps 60] [--width 480] [--no-strips]
    python camera_moves.py summary A/camera_moves.json [B/camera_moves.json ...] --out camera_style.json [--md CAMERA.md]
    python camera_moves.py compare REF_camera.json OURS_camera.json [--json report.json]
    python camera_moves.py plan PLAN.json --style camera_style.json --out PLAN_WITH_MOVES.json [--seed 7]

What it measures (per shot; shots are found here, or taken from analysis.json and re-checked):
  main move    static, push_in, pull_out, zoom_out_reveal, pan (left/right), tilt (up/down), roll (cw/ccw),
               parallax_2_5d (flat layers sliding at different speeds), orbit_3d / dolly_3d / crane_3d (a rendered
               or filmed 3D move: the picture does not follow one flat transform)
               numbers: total (% of the frame, or degrees), rate (%/s or deg/s), peak rate, the active span inside the
               shot, whether it runs from the cut / to the end, and the easing (constant, ease_in_out, ease_out,
               ease_in, snap_settle, overshoot) fitted on its 10 / 50 / 90 % points, with a GSAP name
  overlays     handheld (slow wander, px and Hz) and constant_shake (px and Hz) on top of the main move
  events       impact_shake (px, Hz, decay time, length), punch_in / punch_out (a snap zoom: % and length, or a
               cut to a tighter framing of the same picture), whip (a fast blurred pan, inside a shot or between two
               shots), focus_pull and rack_focus (sharpness moves while the picture holds)
  triggers     for every move start and event: the nearest cut, sound hit (an energy spike, like analyze.py's
               sfx_spike), element reveal (something appears while the camera holds) and word (with --words)

Camera motion vs element motion vs cuts:
  - The camera is the transform shared by most of the picture: ORB features + RANSAC (camera_path.py), with a
    second fit when the first one locks on a still overlay (a title over moving footage).
  - A shake, a fast move, a flash or a focus pull is never a cut: a candidate cut is a cut only when the two
    frames share no geometry (a transform found on a screen-fixed overlay - grain, vignette, a bug - does not count:
    the warped frame must match the next one). A cut to a tighter framing of the same picture is a reframe (punch_in). A blurred run of
    frames with a large one-direction move is a whip, and a whip that lands on a new picture is a whip transition,
    not a hard cut. `boundaries` lists each with its kind.
  - Blurred runs (whips, zoom whips, defocus) are found from the sharpness, and count only when the blur covers
    most of the textured picture: a card sliding in with motion blur over a still background is not a whip.
  - Element motion (a subject walking, a card popping) is what is left after the camera transform: it is reported
    per shot (element_motion_share) and used for the reveal triggers, never as a camera move.

Units: px are px of a 1920-wide frame, whatever the video size. Pans are % of the frame width.

Writes into DIR: camera_moves.json (shots, events, boundaries, summary), camera.md (the "## Camera" section for
STYLE.md), timeline.png (main move per shot, events as marks) and strips/*.jpg (frames of each event and of the
main moves, with a red cross on the tracked picture centre: check them by eye).

Limits: a 3D move is labelled from the flow pattern and is approximate. Focus pulls on flat graphics (no texture)
are not visible. Shakes faster than fps/2 cannot be measured (60 fps sources: up to ~25 Hz). Needs ffmpeg/ffprobe,
numpy, opencv-python.
"""
import argparse
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from camera_path import (probe, track_shot, curves_from, bars_mask, ORB, BF, to3)  # noqa: E402
from easing import fit_curve  # noqa: E402

import camera_path as _cp  # noqa: E402

_ORB_MANY = cv2.ORB_create(4000, scaleFactor=1.2, nlevels=8, edgeThreshold=15, fastThreshold=10)


def balanced_features(img, mask, rows=4, cols=6, per_cell=60):
    """ORB features spread over the frame: at most per_cell in each cell of a grid, so big text or one busy object
    cannot outvote the rest of the picture in the RANSAC camera fit"""
    kps = _ORB_MANY.detect(img, mask)
    if not kps:
        return [], None
    h, w = img.shape
    cells = {}
    for k in kps:
        c = (min(rows - 1, int(k.pt[1] * rows / h)), min(cols - 1, int(k.pt[0] * cols / w)))
        cells.setdefault(c, []).append(k)
    keep = []
    for ks in cells.values():
        keep += sorted(ks, key=lambda k: -k.response)[:per_cell]
    return _ORB_MANY.compute(img, keep)


_cp.features = balanced_features      # track_shot (camera_path.py) uses it through the module

REF_W = 1920.0          # px units are px of a 1920-wide frame
HALF_DIAG = 0.5 * math.hypot(1920, 1080)
MAIN_TYPES = ["static", "push_in", "pull_out", "zoom_out_reveal", "pan", "tilt", "roll",
              "parallax_2_5d", "orbit_3d", "dolly_3d", "truck_3d", "crane_3d"]
EVENT_TYPES = ["impact_shake", "punch_in", "punch_out", "whip", "focus_pull", "rack_focus"]
OVERLAY_TYPES = ["handheld", "constant_shake"]


def r3(x):
    return None if x is None else round(float(x), 3)


def pct(v, q):
    v = [x for x in v if x is not None]
    return float(np.percentile(v, q)) if v else None


# ================================================================ decoding
def decode(path, t0, t1, fps, w, h):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t0):.4f}", "-i", str(path), "-t", f"{t1 - t0:.4f}", "-an",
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


def audio_rms(path, t0, t1, sr=8000, hop=0.01):
    """short-time RMS of the mono sound (hop 10 ms) -> (times, rms) or (None, None) when there is no audio"""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t0):.4f}", "-i", str(path), "-t", f"{t1 - t0:.4f}", "-vn",
           "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    if len(x) < sr:
        return None, None
    k = int(sr * hop)
    m = len(x) // k
    rms = np.sqrt(np.mean(x[:m * k].reshape(m, k) ** 2, axis=1) + 1e-12)
    return np.arange(m) * hop, rms


def spike_ratio(at, rms, t):
    """energy just after t (-50..+100 ms) over the median of the 4 s around it (as analyze.py's sfx_spike)"""
    if at is None:
        return None
    i0, i1 = np.searchsorted(at, [t - 0.05, t + 0.10])
    j0, j1 = np.searchsorted(at, [t - 2.0, t + 2.0])
    if i1 <= i0 or j1 - j0 < 20:
        return None
    return float(np.max(rms[i0:i1]) / max(float(np.median(rms[j0:j1])), 1e-6))


def audio_hits(at, rms, min_gap=0.25, thr=2.5):
    """sound hits: onsets where the energy jumps to >= thr x the median of the 4 s around"""
    if at is None:
        return []
    k = 200
    med = np.array([np.median(rms[max(0, i - k):i + k]) for i in range(0, len(rms), 10)])
    med = np.repeat(med, 10)[:len(rms)]
    ratio = rms / np.maximum(med, 1e-6)
    rise = np.concatenate([[0], np.diff(np.log(rms + 1e-6))])
    hits = []
    for i in range(1, len(rms) - 1):
        if ratio[i] >= thr and ratio[i] >= ratio[i - 1] and ratio[i] >= ratio[i + 1]:
            # onset = the steepest rise in the 80 ms before the peak
            j0 = max(0, i - 8)
            on = j0 + int(np.argmax(rise[j0:i + 1]))
            t = float(at[on])
            if hits and t - hits[-1][0] < min_gap:
                if ratio[i] > hits[-1][1]:
                    hits[-1] = (t, float(ratio[i]))
                continue
            hits.append((t, float(ratio[i])))
    return hits


def load_words(path, offset, t0, t1):
    """[(t, word)] from a whisper / analyze transcript, a words list ({w|word|text, s|start}), or subtitle segments
    [start, end, text] (words spread evenly: approximate). Times shifted by -offset, kept inside t0..t1."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    out, approx = [], False

    def add(t, w):
        t = float(t) - offset
        if t0 - 0.5 <= t <= t1 + 0.5:
            out.append((t, str(w).strip()))
    items = d
    if isinstance(d, dict):
        items = d.get("words") or d.get("segments") or []
    for it in items:
        if isinstance(it, dict):
            if "words" in it and it["words"]:
                for w in it["words"]:
                    add(w.get("s", w.get("start")), w.get("w", w.get("word", "")))
            elif any(k in it for k in ("w", "word")):
                add(it.get("s", it.get("start")), it.get("w", it.get("word")))
            elif "text" in it and "start" in it:
                ws = str(it["text"]).split()
                s, e = float(it["start"]), float(it.get("end", it["start"]))
                approx = True
                for k, w in enumerate(ws):
                    add(s + (e - s) * k / max(1, len(ws)), w)
        elif isinstance(it, (list, tuple)) and len(it) >= 3:
            s, e, txt = float(it[0]), float(it[1]), str(it[2])
            ws = txt.split()
            approx = True
            for k, w in enumerate(ws):
                add(s + (e - s) * k / max(1, len(ws)), w)
    return sorted(out), approx


# ================================================================ pair tests: shot_changes.py (one definition of a cut for every tool)
from shot_changes import (sharpness, anisotropy, low_freq_corr, pair_similarity, warp_agrees as _warp_agrees,  # noqa: E402
                          blur_streak,
                          is_blend, held_share, classify as _sc_classify, detect as detect_changes,
                          pace as changes_pace, merge_pace, compare_pace, CHANGE_KINDS, LOOK as _SC_LOOK)


def cell_sharpness(g, rows=4, cols=6):
    lap = cv2.Laplacian(cv2.GaussianBlur(g, (3, 3), 0), cv2.CV_32F)
    h, w = g.shape
    return np.array([[float(lap[r * h // rows:(r + 1) * h // rows, c * w // cols:(c + 1) * w // cols].var())
                      for c in range(cols)] for r in range(rows)])


def blur_is_widespread(fr, s0, s1, ok_idx):
    """a camera blur (whip, defocus) softens most of the textured picture; a card sliding in with motion blur over
    a still background only softens its own cells, and leaves the rest of the frame held"""
    if len(ok_idx) < 2:
        return True
    a, b = fr[max(0, s0 - 2)], fr[min(len(fr) - 1, s1 + 2)]
    if held_textured_share(a, b) >= 0.4:
        return False
    base = np.median([cell_sharpness(fr[k]) for k in ok_idx[:: max(1, len(ok_idx) // 8)]], axis=0)
    run = np.median([cell_sharpness(fr[k]) for k in range(s0, s1 + 1)], axis=0)
    tex = base > 20
    if tex.sum() < 3:
        return True
    return float((run[tex] < 0.5 * base[tex]).mean()) >= 0.5


def held_textured_share(a, b, rows=9, cols=16):
    """share of the cells WITH CONTENT (even faint texture, a dark patterned ground) that did not change at all between
    a and b: a camera move changes every such cell, an element sliding over a held ground leaves most of them"""
    A, B = [cv2.resize(f, (cols * 8, rows * 8), interpolation=cv2.INTER_AREA).astype(np.float32) for f in (a, b)]
    tex = held = 0
    for r in range(rows):
        for c in range(cols):
            x, y = A[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8], B[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
            if max(x.std(), y.std()) < 1.2:
                continue
            tex += 1
            if float(np.abs(x - y).mean()) < max(1.2, 0.25 * float(x.std())):
                held += 1
    return held / tex if tex >= 12 else 0.0


def _orb(g):
    return ORB.detectAndCompute(g, None)


def classify_pair(frames, i, w):
    """compat wrapper (older callers): is frame i of `frames` a new shot? -> (kind, info), kinds of shot_changes.py"""
    return _sc_classify(frames, 0, i, i, i, w)


# ================================================================ curve tools
def isotonic(y, increasing=True):
    """pool-adjacent-violators: the closest monotone curve"""
    y = np.asarray(y, float)
    if not increasing:
        return -isotonic(-y, True)
    vals, wts, lens = [], [], []
    for v in y:
        vals.append(v)
        wts.append(1.0)
        lens.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            v2, w2, l2 = vals.pop(), wts.pop(), lens.pop()
            v1, w1, l1 = vals.pop(), wts.pop(), lens.pop()
            vals.append((v1 * w1 + v2 * w2) / (w1 + w2))
            wts.append(w1 + w2)
            lens.append(l1 + l2)
    return np.repeat(vals, lens)


def monotone_fit(y):
    inc, dec = isotonic(y, True), isotonic(y, False)
    return inc if np.sum((y - inc) ** 2) <= np.sum((y - dec) ** 2) else dec


def smooth(v, k):
    k = max(1, int(k) | 1)
    if len(v) < 3 or k <= 1:
        return np.asarray(v, float)
    pad = k // 2
    vp = np.concatenate([np.full(pad, v[0]), v, np.full(pad, v[-1])])
    return np.convolve(vp, np.ones(k) / k, mode="valid")


def medfilt(v, k=5):
    if len(v) < k:
        return np.asarray(v, float)
    pad = k // 2
    vp = np.concatenate([np.full(pad, v[0]), v, np.full(pad, v[-1])])
    return np.median(np.lib.stride_tricks.sliding_window_view(vp, k), axis=1)


def progress_points(v):
    """times (0..1 of the span) where the move reaches 10 / 50 / 90 % of its change"""
    v = np.asarray(v, float)
    if len(v) < 3 or abs(v[-1] - v[0]) < 1e-12:
        return None
    p = (v - v[0]) / (v[-1] - v[0])
    t = np.linspace(0, 1, len(v))
    out = []
    for q in (0.1, 0.5, 0.9):
        k = int(np.argmax(p >= q))
        if p[k] < q:
            return None
        if k == 0:
            out.append(0.0)
            continue
        f = (q - p[k - 1]) / max(p[k] - p[k - 1], 1e-9)
        out.append(float(t[k - 1] + f * (t[k] - t[k - 1])))
    return out


def easing_mode(pts, overshoot, open_both):
    if overshoot:
        return "overshoot"
    if pts is None:
        return "unknown"
    t10, t50, t90 = pts
    if open_both or (abs(t10 - 0.1) < 0.07 and abs(t50 - 0.5) < 0.08 and abs(t90 - 0.9) < 0.07):
        return "constant"
    if t50 < 0.3 and t10 < 0.08:
        return "snap_settle"
    if t50 < 0.42:
        return "ease_out"
    if t50 > 0.58 and t90 > 0.85:
        return "ease_in"
    if t10 > 0.15 and t90 < 0.85:
        return "ease_in_out"
    return "constant" if abs(t50 - 0.5) < 0.1 else ("ease_out" if t50 < 0.5 else "ease_in")


GSAP_FOR = {"constant": "none", "ease_in_out": "sine.inOut", "ease_out": "power2.out", "ease_in": "power2.in",
            "snap_settle": "expo.out", "overshoot": "back.out(1.7)", "unknown": "none"}


# ================================================================ per-shot measures
def two_layer(fa, fb, w, h):
    """two similarity fits between two frames: the main one and one on its outliers.
    Returns (M1, n1, M2 or None, n2, pts2 hull share)"""
    ka, da = _orb(fa)
    kb, db = _orb(fb)
    if da is None or db is None or len(ka) < 40 or len(kb) < 40:
        return None
    pairs = BF.knnMatch(da, db, k=2)
    good = [m[0] for m in pairs if len(m) == 2 and m[0].distance < 0.8 * m[1].distance]
    if len(good) < 30:
        return None
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    M1, in1 = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M1 is None:
        return None
    in1 = in1.ravel().astype(bool)
    rest_s, rest_d = src[~in1], dst[~in1]
    M2, n2, hull2, hull1 = None, 0, 0.0, 0.0
    if in1.sum() >= 3:
        hull1 = cv2.contourArea(cv2.convexHull(src[in1])) / (w * h)
    if len(rest_s) >= 25:
        M2_, in2 = cv2.estimateAffinePartial2D(rest_s, rest_d, method=cv2.RANSAC, ransacReprojThreshold=2.0)
        if M2_ is not None and in2 is not None and in2.sum() >= 20 and in2.sum() / len(rest_s) >= 0.45:
            M2, n2 = M2_, int(in2.sum())
            hull2 = cv2.contourArea(cv2.convexHull(rest_s[in2.ravel().astype(bool)])) / (w * h)
    return M1, int(in1.sum()), M2, n2, hull2, hull1


def _motion_at(M, w, h):
    """displacement of the frame centre and the zoom of a 2x3 similarity"""
    s = math.hypot(M[0, 0], M[1, 0])
    cx, cy = w / 2, h / 2
    return np.array([M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx, M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy]), s


def is_identity(M, w, k):
    """no motion between two frames k frames apart (k capped: a still overlay does not move over any span)"""
    k = min(k, 6)
    s = math.hypot(M[0, 0], M[1, 0])
    return abs(s - 1) < 0.0015 * k and math.hypot(M[0, 2], M[1, 2]) < 0.4 * k * (w / 480)


def depth_layers(frames, idx, k, w, h):
    """flow-layer check over a few frame pairs: layered (2.5D) parallax, a 3D move (no single transform), or none"""
    lay, res = [], []
    for i in idx:
        if i + k >= len(frames):
            continue
        r = two_layer(frames[i], frames[i + k], w, h)
        if r is None:
            continue
        M1, n1, M2, n2, hull2, hull1 = r
        if M2 is None or is_identity(M2, w, k) or is_identity(M1, w, k) or hull2 < 0.12:
            lay.append(None)
            continue
        d1, s1 = _motion_at(M1, w, h)
        d2, s2 = _motion_at(M2, w, h)
        m1, m2 = np.linalg.norm(d1) + 1e3 * abs(math.log(s1)), np.linalg.norm(d2) + 1e3 * abs(math.log(s2))
        cos = float(d1 @ d2 / max(np.linalg.norm(d1) * np.linalg.norm(d2), 1e-9))
        ratio = max(m1, m2) / max(min(m1, m2), 1e-6)
        lay.append(ratio if (cos > 0.5 or np.linalg.norm(d1) < 1) and ratio >= 1.35 else None)
    hits = [x for x in lay if x is not None]
    if lay and len(hits) >= max(2, 0.5 * len(lay)):
        return {"layered": True, "ratio": round(float(np.median(hits)), 2), "pairs": len(lay)}
    return {"layered": False, "pairs": len(lay)}


def _lk_pairs(a, b, small=320):
    """features spread over a (corners), tracked into b with a forward-backward check -> (pts_a, pts_b) in small px"""
    h, w = a.shape
    f = small / w
    sa = cv2.resize(a, (small, int(round(h * f))), interpolation=cv2.INTER_AREA)
    sb = cv2.resize(b, (small, int(round(h * f))), interpolation=cv2.INTER_AREA)
    pts = []
    H, W = sa.shape
    for r in range(4):                       # corners per cell: a big busy object does not take all the points
        for c in range(6):
            y0, y1, x0, x1 = r * H // 4, (r + 1) * H // 4, c * W // 6, (c + 1) * W // 6
            q = cv2.goodFeaturesToTrack(sa[y0:y1, x0:x1], 25, 0.01, 5)
            if q is not None:
                pts.append(q.reshape(-1, 2) + [x0, y0])
    if not pts:
        return None
    p0 = np.float32(np.concatenate(pts)).reshape(-1, 1, 2)
    if len(p0) < 40:
        return None
    p1, st, _ = cv2.calcOpticalFlowPyrLK(sa, sb, p0, None, winSize=(21, 21), maxLevel=4)
    p0b, st2, _ = cv2.calcOpticalFlowPyrLK(sb, sa, p1, None, winSize=(21, 21), maxLevel=4)
    good = (st.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm((p0 - p0b).reshape(-1, 2), axis=1) < 0.5)
    if good.sum() < 40:
        return None
    return p0.reshape(-1, 2)[good], p1.reshape(-1, 2)[good], (W, H)


def flow_structure(frames, idx, k):
    """How the picture moves inside a shot, from tracked points (not one transform): does one flat similarity explain
    the flow (a 2D move on a picture), do two flat layers (2.5D cut-out parallax), or neither (a 3D move: the speed
    changes smoothly with depth)? For a 3D move, which one: dolly (flow spreading out from / into a centre),
    truck (sideways, all one way, near things faster), orbit (sideways both ways: foreground and background move
    in opposite directions around the subject, or the subject holds while the background slides), crane (vertical).
    Returns a dict with the medians over the sampled pairs, or None."""
    rows = []
    for i in idx:
        if i + k >= len(frames):
            continue
        r = _lk_pairs(frames[i], frames[i + k])
        if r is None:
            continue
        pa, pb, (W, H) = r
        v = pb - pa
        mag = float(np.median(np.linalg.norm(v, axis=1)))
        if mag < 0.25:                                     # no measurable motion between these frames
            continue
        M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=1.0)
        if M is None:
            continue
        pred = pa @ M[:, :2].T + M[:, 2]
        res1 = np.linalg.norm(pb - pred, axis=1)
        # two flat layers: a second similarity on the points the first one leaves
        out = res1 > 1.0
        res2 = res1.copy()
        layer2 = 0.0
        if out.sum() >= 15:
            M2, in2 = cv2.estimateAffinePartial2D(pa[out], pb[out], method=cv2.RANSAC, ransacReprojThreshold=1.0)
            if M2 is not None:
                r2 = np.linalg.norm(pb - (pa @ M2[:, :2].T + M2[:, 2]), axis=1)
                res2 = np.minimum(res1, r2)
                layer2 = float((r2 < res1).mean())
        c = np.array([W / 2, H / 2])
        rel = pa - c
        rn = np.linalg.norm(rel, axis=1)
        vm = v - np.median(v, axis=0)                      # flow around the shared translation
        radial = float(np.median(((vm * rel).sum(1) / np.maximum(rn, 1e-6))[rn > 0.15 * W]))
        # does the outward speed grow with the distance from the centre like a zoom (flat), or scatter (depth)?
        vx = v[:, 0]
        moving = np.abs(vx) > 0.3 * mag
        pos = float((vx[moving] > 0).mean()) if moving.any() else 0.5
        zpx = abs(math.log(max(math.hypot(M[0, 0], M[1, 0]), 1e-6))) * 0.5 * math.hypot(W, H)   # zoom, px at the corners
        tpx = float(np.hypot(*(pa.mean(0) @ M[:, :2].T + M[:, 2] - pa.mean(0))))
        rows.append({"mag": mag, "res_px": float(np.median(res1)), "zoom_px": zpx, "shift_px": tpx,
                     "res1": float(np.median(res1)) / mag, "res2": float(np.median(res2)) / mag,
                     "layer2": layer2, "radial": radial / mag, "x_pos": pos,
                     "x_share": float(np.median(np.abs(v[:, 0]))) / max(float(np.median(np.abs(v[:, 1]))) + float(np.median(np.abs(v[:, 0]))), 1e-6),
                     "scale": float(math.hypot(M[0, 0], M[1, 0]))})
    if not rows:
        return None
    med = {key: float(np.median([r_[key] for r_ in rows])) for key in rows[0]}
    med["pairs"] = len(rows)
    # LK points are good to ~0.15 px: a residual must be both a large share of the motion and well above that
    if med["mag"] < 1.5:
        kind = "too_slow"
    else:
        flat = med["res1"] < 0.2 or med["res_px"] < 0.5
        layered = not flat and med["res2"] < 0.12 and 0.15 <= med["layer2"] <= 0.85
        kind = "flat" if flat else ("layered" if layered else "3d")
    sub = None
    if kind == "3d":
        both = min(med["x_pos"], 1 - med["x_pos"]) >= 0.2
        if med["zoom_px"] >= med["shift_px"]:
            sub = "dolly_3d"
        elif med["x_share"] < 0.4:
            sub = "crane_3d"
        elif both:
            sub = "orbit_3d"
        else:
            sub = "truck_3d"
    return {"kind": kind, "move": sub, **{k_: round(v_, 3) for k_, v_ in med.items()}}


def cell_grid(img, rows, cols):
    h, w = img.shape
    return np.array([[float(img[r * h // rows:(r + 1) * h // rows, c * w // cols:(c + 1) * w // cols].mean())
                      for c in range(cols)] for r in range(rows)])


def sharp_cells(g, rows=3, cols=3):
    b = cv2.GaussianBlur(g, (3, 3), 0)
    lap = cv2.Laplacian(b, cv2.CV_32F) ** 2
    return np.log(cell_grid(lap, rows, cols) + 1.0).ravel()


def comp_diff(a, b, D, small=160):
    """|b - a moved by the camera delta D| on a 4x6 grid (element motion left after the camera)"""
    h, w = a.shape
    f = small / w
    S = np.array([[f, 0, 0], [0, f, 0], [0, 0, 1]])
    Ds = S @ D @ np.linalg.inv(S)
    sa = cv2.resize(a, (small, int(h * f)), interpolation=cv2.INTER_AREA)
    sb = cv2.resize(b, (small, int(h * f)), interpolation=cv2.INTER_AREA)
    wa = cv2.warpAffine(sa, Ds[:2], (sa.shape[1], sa.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    d = cv2.absdiff(cv2.GaussianBlur(wa, (5, 5), 0), cv2.GaussianBlur(sb, (5, 5), 0))
    d[:3], d[-3:], d[:, :3], d[:, -3:] = 0, 0, 0, 0
    return cell_grid(d.astype(np.float32), 4, 6)


def _cells(img, rows=4, cols=6):
    h, w = img.shape
    return [img[r * h // rows:(r + 1) * h // rows, c * w // cols:(c + 1) * w // cols]
            for r in range(rows) for c in range(cols)]


BORDER = [k for k in range(24) if k // 6 in (0, 3) or k % 6 in (0, 5)]


def _hp(g):
    """detail only: a still vignette, a light leak or a gradient backdrop is taken out (it does not move with the camera)"""
    f = g.astype(np.float32)
    return cv2.GaussianBlur(f, (0, 0), 1.0) - cv2.GaussianBlur(f, (0, 0), 6.0)


def camera_evidence(fa, fb, D, w, h, small=320):
    """Is the motion from fa to fb (measured as D) a camera move, or an element moving over a still picture?
    The camera moves the whole picture: in most of the textured cells (detail only, so a screen-fixed vignette or
    edge blur does not count), D must explain the change better than "no move". A picture with little texture
    (a flat backdrop) must have the features that follow D spread over a large part of the frame.
    Returns (camera | element | unclear, info)."""
    f = small / w
    S = np.array([[f, 0, 0], [0, f, 0], [0, 0, 1]])
    Ds = S @ D @ np.linalg.inv(S)
    sa = cv2.resize(fa, (small, int(h * f)), interpolation=cv2.INTER_AREA)
    sb = cv2.resize(fb, (small, int(h * f)), interpolation=cv2.INTER_AREA)
    wa = cv2.warpAffine(sa, Ds[:2], (sa.shape[1], sa.shape[0]), borderMode=cv2.BORDER_REPLICATE)
    ha, hb, hw = _hp(sa), _hp(sb), _hp(wa)
    ca, cD, cI = _cells(ha), _cells(np.abs(hw - hb)), _cells(np.abs(ha - hb))
    follow = still = textured = 0
    for k in range(24):
        if float(ca[k].std()) < 3.0:
            continue
        textured += 1
        eD, eI = float(cD[k][3:-3, 3:-3].mean()), float(cI[k][3:-3, 3:-3].mean())
        if max(eD, eI) < 1.2:
            continue                                    # nothing moved there: neutral
        if eD < 0.75 * eI:
            follow += 1
        elif eI < 0.75 * eD:
            still += 1
    info = {"textured_cells": textured, "follow_move": follow, "still": still}
    held = held_textured_share(fa, fb)
    info["held_share"] = round(held, 3)
    mv = _motion_at(D[:2], w, h)
    moved = np.linalg.norm(mv[0]) >= 0.02 * w or abs(mv[1] - 1) >= 0.02
    if held >= 0.45 and moved:
        return "element", info                      # most of the picture (even faint, dark texture) did not move
    if held >= 0.3 and moved:
        # a dark, busy ground (grain, dust, a faint grid) holds less, but then the features that follow the move sit
        # on one small object: a card sliding in, not the camera
        r_ = two_layer(fa, fb, w, h)
        if r_ is None:
            return "element", info                  # too few features to carry a camera move over that ground
        info["inlier_hull"] = round(r_[5], 3)
        if r_[5] < 0.3:
            return "element", info
    if textured >= 10:              # a textured picture: RANSAC already follows the majority, overrule it only on
        if still >= max(3, 2 * follow):            # clear proof that most of the picture holds still
            return "element", info
        if follow >= 2 or still <= 1:
            return "camera", info
    r = two_layer(fa, fb, w, h)
    if r is not None:
        info["inlier_hull"] = round(r[5], 3)
        if follow > still and r[5] >= 0.4:
            return "camera", info
        if r[5] < 0.4 or still > follow:
            return "element", info
    return "unclear", info


def measure_shot(frames, f0, fps, w, h, boundary_in, boundary_out, trim_in=2, trim_out=2, source=None):
    """frames: grey frames of one shot (index 0 = frame f0). Returns the shot record (times in s from the clip
    start) and per-frame data for the strips. source (our build only): the placed stock clip's own transforms
    ({"clip", "frames"}): the camera is then measured as the clip's placement in the render, so the move measured is
    the camera we add."""
    n_all = len(frames)
    a0, a1 = min(trim_in, n_all), max(min(trim_in, n_all), n_all - trim_out)
    fr = frames[a0:a1]
    n = len(fr)
    rec = {"start": r3(f0 / fps), "end": r3((f0 + n_all) / fps), "dur": r3(n_all / fps),
           "boundary_in": boundary_in, "boundary_out": boundary_out, "measured_frames": n}
    if n < max(8, int(0.3 * fps)):
        rec["main"] = {"type": "n/a", "note": "too short to measure"}
        rec["events"], rec["overlays"] = [], []
        return rec, None
    mask = bars_mask(fr[0], fr[-1])
    Ts, infos = track_shot(fr, mask, w)
    Ts, layer_note = prefer_moving_layer(fr, Ts, infos, w, h, mask)
    if source is not None and len(source["frames"]) >= n:
        # our build: the camera we add = the placement of the source clip in the render, frame by frame (the clip's
        # own motion - a stock pan, a walk, a 3D render's dolly - is in both and drops out)
        Pl, share = placement_path(source["frames"][:n], fr, w)
        Ts_s, _ = track_shot(source["frames"][:n], bars_mask(source["frames"][0], source["frames"][n - 1]), w)
        zs, xs_s, ys_s, rs_ = curves_from(Ts_s, w, h)
        span_s = max((n - 1) / fps, 1e-3)
        rec["source_motion"] = {"clip": Path(source["clip"]["src"]).name, "placement_fit_share": r3(share),
                                "zoom_total_pct": r3((zs[-1] / zs[0] - 1) * 100), "pan_x_pct": r3((xs_s[-1] - xs_s[0]) * 100),
                                "pan_y_pct": r3((ys_s[-1] - ys_s[0]) * 100), "roll_deg": r3(rs_[-1] - rs_[0]),
                                "x_pct_s": r3((xs_s[-1] - xs_s[0]) * 100 / span_s),
                                "zoom_pct_s": r3(math.log(max(zs[-1], 1e-6) / max(zs[0], 1e-6)) * 100 / span_s),
                                "note": "the stock clip's own motion (in the clip's frame), left out of this shot's numbers"}
        if Pl is not None:
            Ts = Pl
            rec["camera_added_only"] = True
        else:
            rec["source_motion"]["note"] += "; the placement could not be fitted: numbers include the clip's motion"
    zoom, xs, ys, rot = curves_from(Ts, w, h)
    meth = [i["method"] for i in infos]
    lost = np.array([m == "lost" for m in meth])
    lz = np.log(np.maximum(zoom, 1e-6))
    for arr in (lz, xs, ys, rot):          # lost frames: interpolate from their neighbours
        if lost.any() and (~lost).sum() >= 2:
            ii = np.arange(n)
            arr[lost] = np.interp(ii[lost], ii[~lost], arr[~lost])
    t = (np.arange(n) + a0 + f0) / fps                   # absolute time of each measured frame
    dur = (n - 1) / fps
    # blurred runs (a whip, a zoom whip into a flash, a defocus): tracking is unreliable there
    shp = np.array([sharpness(g) for g in fr])
    bright = np.array([float(g.mean()) for g in fr])
    an_ = np.array([anisotropy(g) for g in fr])
    sbase = float(np.median(shp))
    blur_run = (shp < 0.45 * sbase) & (bright > 18) & (sbase > 5)
    blur_events, blur_mask = [], np.zeros(n, bool)
    ok_sharp = [k for k in range(n) if not blur_run[k]]
    for s0, s1 in runs(blur_run):
        if s1 - s0 + 1 < 2 or not blur_is_widespread(fr, s0, s1, ok_sharp):
            continue
        ratio = float(np.median(an_[s0:s1 + 1])) / max(float(np.median(an_[~blur_run])) if (~blur_run).any() else 1.0, 1e-6)
        pre_ = slice(max(0, s0 - int(0.2 * fps)), max(1, s0))
        vz = float(np.median(np.diff(lz[pre_]))) * fps if s0 - pre_.start >= 3 else 0.0
        vx = float(np.median(np.diff(xs[pre_]))) * fps if s0 - pre_.start >= 3 else 0.0
        vy = float(np.median(np.diff(ys[pre_]))) * fps if s0 - pre_.start >= 3 else 0.0
        if ratio < 0.75:
            axis, dname = "x", ("right" if vx >= 0 else "left")
        elif ratio > 1.33:
            axis, dname = "y", ("down" if vy >= 0 else "up")
        elif abs(vz) >= 0.25:
            axis, dname = "zoom", ("in" if vz > 0 else "out")
        else:
            axis, dname = "focus", None
        e1 = min(n - 1, s1 + 1)
        ev_ = {"t": r3(t[s0]), "end": r3(t[e1]), "dur_s": r3((s1 - s0 + 1) / fps),
               "blur": r3(1 - float(shp[s0:s1 + 1].min()) / max(sbase, 1e-6)), "joins_shots": bool(s1 >= n - 3 or s0 <= 2)}
        if axis == "focus":
            ev_.update({"type": "focus_pull", "dir": "to_blur" if s1 >= n - 3 else ("to_sharp" if s0 <= 2 else "blur_and_back"),
                        "depth": ev_["blur"]})
        else:
            ev_.update({"type": "whip", "dir": dname, "axis": axis})
            kb = s0 + int(np.argmin(shp[s0:s1 + 1]))
            pre_f = fr[max(0, s0 - 1)]
            if axis in ("x", "y"):
                st_ = blur_streak(pre_f, fr[kb], axis == "x")
                ev_["streak"] = st_                       # blur length of the most blurred frame (frame widths)
                ev_["blur_kind"] = "directional" if st_ else "round"
                if st_:
                    ev_["dist"] = r3(st_ * (s1 - s0 + 1))  # distance estimate: streak x blurred frames
                if s0 >= 1 and s1 + 1 < n:                # the same picture on both sides: measure the jump itself
                    pr = pair_similarity(fr[s0 - 1], fr[s1 + 1], thr=4.0)
                    if pr is not None:
                        ev_["dist"] = r3(math.hypot(pr[0][0, 2], pr[0][1, 2]) / w)
        blur_events.append(ev_)
        blur_mask[max(0, s0 - 1):min(n, s1 + 2)] = True
    lost = lost | blur_mask
    for arr in (lz, xs, ys, rot):
        if blur_mask.any() and (~lost).sum() >= 2:
            ii = np.arange(n)
            arr[blur_mask] = np.interp(ii[blur_mask], ii[~lost], arr[~lost])

    # ---------------------------------------------------------- punch-ins (snap zooms) and in-shot whips
    events = []
    dlz = np.diff(lz) * fps                              # zoom speed (log units / s)
    dxy = np.hypot(np.diff(xs), np.diff(ys)) * fps       # pan speed (frame widths / s)
    dz_f = np.abs(medfilt(dlz, 3))
    dz_base = float(np.median(dz_f)) if len(dz_f) else 0.0
    # a snap zoom stands out from the shot's own zoom speed (a 3D dolly or a steady push is fast all along)
    fast = (dz_f >= max(0.35, 4.0 * dz_base)) & ~blur_mask[1:]
    punch_mask = np.zeros(n, bool)
    for s0, s1 in runs(fast):
        tot = float(lz[min(s1 + 1, n - 1)] - lz[s0])
        pre_ = dz_f[max(0, s0 - int(0.25 * fps)):s0]
        post_ = dz_f[s1 + 1:s1 + 1 + int(0.25 * fps)]
        calm = [float(np.median(x)) for x in (pre_, post_) if len(x) >= 3]
        if calm and min(calm) > 0.5 * float(dz_f[s0:s1 + 1].max()):
            continue                                   # no calm on either side: part of a longer move, not a snap
        if s1 - s0 + 1 <= int(0.45 * fps) + 1 and abs(tot) >= 0.035:
            e0, e1 = s0, min(s1 + 1, n - 1)
            # settle: the zoom keeps moving a little after the snap
            seg = lz[e0:min(n, e1 + int(0.3 * fps))]
            pts = progress_points(seg) if len(seg) >= 3 else None
            events.append({"type": "punch_in" if tot > 0 else "punch_out", "t": r3(t[e0]), "end": r3(t[e1]),
                           "total_pct": r3((math.exp(tot) - 1) * 100), "dur_s": r3((e1 - e0) / fps),
                           "kind": "zoom", "easing": {"mode": easing_mode(pts, False, False) if pts else "snap_settle",
                                                      "pts": [r3(p) for p in pts] if pts else None}})
            punch_mask[max(0, e0 - 2):min(n, e1 + 3)] = True
    whipm = dxy >= 1.0
    gap = int(0.3 * fps)                                # whip bursts closer than 0.3 s are one whip
    wr = []
    for s0, s1 in runs(whipm):
        if wr and s0 - wr[-1][1] <= gap:
            wr[-1] = (wr[-1][0], s1)
        else:
            wr.append((s0, s1))
    whip_mask = np.zeros(n, bool)
    for s0, s1 in wr:
        if s1 - s0 + 1 >= 2 and not blur_mask[s0:s1 + 2].any():
            e1 = min(s1 + 1, n - 1)
            dx, dy = float(xs[e1] - xs[s0]), float(ys[e1] - ys[s0])
            dist = math.hypot(dx, dy)
            whip_mask[max(0, s0 - 2):min(n, s1 + 3)] = True
            if dist < 0.1:                              # under a tenth of the frame: a jolt, not a whip
                continue
            events.append({"type": "whip", "t": r3(t[s0]), "end": r3(t[e1]), "axis": "x" if abs(dx) >= abs(dy) else "y",
                           "dir": _dirname(dx, dy), "peak_pct_s": r3(float(dxy[s0:s1 + 1].max()) * 100),
                           "dist": r3(dist), "dur_s": r3((s1 - s0 + 1) / fps), "joins_shots": False, "source": "tracked"})
    # remove the snaps from the curves before the main-move fit (a punch is an event, not a push)
    lz_c = lz.copy()
    if punch_mask.any():
        d = np.diff(lz)
        d[punch_mask[1:]] = np.median(d[~punch_mask[1:]]) if (~punch_mask[1:]).any() else 0
        lz_c = np.concatenate([[lz[0]], lz[0] + np.cumsum(d)])

    # ---------------------------------------------------------- trend (the intended move) and residual (shake)
    ktr = max(5, int(round(0.3 * fps)))
    tr = {"zoom": smooth(medfilt(lz_c, 5), ktr), "x": smooth(medfilt(xs, 5), ktr),
          "y": smooth(medfilt(ys, 5), ktr), "rotation": smooth(medfilt(rot, 5), ktr)}
    raw = {"zoom": lz_c, "x": xs, "y": ys, "rotation": rot}
    res_px = {"x": (xs - tr["x"]) * REF_W, "y": (ys - tr["y"]) * REF_W,
              "zoom": (lz_c - tr["zoom"]) * HALF_DIAG, "rotation": np.radians(rot - tr["rotation"]) * HALF_DIAG}
    ok = ~(punch_mask | whip_mask | lost)
    for k in res_px:
        res_px[k][~ok] = 0.0

    # ---------------------------------------------------------- main move from the trend
    mono = {k: monotone_fit(v) for k, v in tr.items()}
    reach = {"zoom": 0.5 * abs(mono["zoom"][-1] - mono["zoom"][0]), "x": abs(mono["x"][-1] - mono["x"][0]),
             "y": abs(mono["y"][-1] - mono["y"][0]),
             "rotation": 0.5 * abs(math.radians(mono["rotation"][-1] - mono["rotation"][0]))}
    totals = {"zoom_total_pct": (math.exp(mono["zoom"][-1] - mono["zoom"][0]) - 1) * 100,
              "pan_x_pct": (mono["x"][-1] - mono["x"][0]) * 100, "pan_y_pct": (mono["y"][-1] - mono["y"][0]) * 100,
              "roll_deg": mono["rotation"][-1] - mono["rotation"][0]}
    span = max(dur, 1e-3)
    named = []
    if abs(totals["zoom_total_pct"]) >= 1.0 and abs(totals["zoom_total_pct"]) / span >= 0.3:
        named.append("zoom")
    if abs(totals["pan_x_pct"]) >= 1.0 and abs(totals["pan_x_pct"]) / span >= 0.3:
        named.append("x")
    if abs(totals["pan_y_pct"]) >= 1.0 and abs(totals["pan_y_pct"]) / span >= 0.3:
        named.append("y")
    if abs(totals["roll_deg"]) >= 0.5 and abs(totals["roll_deg"]) / span >= 0.2:
        named.append("rotation")
    big = max([reach[k] for k in named], default=0.0)
    named = [k for k in named if reach[k] >= 0.3 * big]
    main = {"type": "static"}
    if named:
        dom = max(named, key=lambda k: reach[k])
        v = tr[dom]
        sp = np.abs(np.diff(v)) * fps
        peak = float(sp.max()) if len(sp) else 0.0
        mov = np.nonzero(sp > 0.15 * peak)[0] if peak > 0 else np.array([], int)
        ia, ib = (int(mov[0]), int(mov[-1]) + 1) if len(mov) else (0, n - 1)
        from_cut, to_end = ia <= 2, ib >= n - 3
        seg = v[ia:ib + 1]
        pts = progress_points(seg)
        change = float(v[ib] - v[ia])
        over = False
        if abs(change) > 1e-9 and ib < n - 3:
            after = v[ib:]
            beyond = (after - v[ib]) / change
            back = (v[ia:] - v[ia]) / change
            over = float(back.max()) > 1.04 and float(beyond.min()) < -0.02
        mode = easing_mode(pts, over, from_cut and to_end)
        act = max((ib - ia) / fps, 1e-3)
        rate = {"zoom_pct_s": (v[ib] - v[ia]) / act * 100 if dom == "zoom" else (mono["zoom"][-1] - mono["zoom"][0]) / span * 100,
                "x_pct_s": (mono["x"][-1] - mono["x"][0]) / span * 100,
                "y_pct_s": (mono["y"][-1] - mono["y"][0]) / span * 100,
                "roll_deg_s": (mono["rotation"][-1] - mono["rotation"][0]) / span}
        key = {"zoom": "zoom_pct_s", "x": "x_pct_s", "y": "y_pct_s", "rotation": "roll_deg_s"}[dom]
        if dom != "zoom":
            rate[key] = (v[ib] - v[ia]) / act * (100 if dom in ("x", "y") else 1)
        peak_rate = peak * (100 if dom in ("zoom", "x", "y") else 1)
        typ = {"zoom": "push_in" if totals["zoom_total_pct"] > 0 else "pull_out", "x": "pan", "y": "tilt",
               "rotation": "roll"}[dom]
        if typ == "pull_out" and totals["zoom_total_pct"] <= -15 and (mode != "constant" or abs(rate["zoom_pct_s"]) >= 8):
            typ = "zoom_out_reveal"
        fit = fit_curve(np.arange(len(seg)), seg, fps=fps) if len(seg) >= 6 else {}
        main = {"type": typ, "axis": dom, "with": [_partname(k, totals) for k in named if k != dom],
                "dir": _dirname(totals["pan_x_pct"], totals["pan_y_pct"]) if typ in ("pan", "tilt") else
                ("cw" if totals["roll_deg"] > 0 else "ccw") if typ == "roll" else None,
                **{k: r3(v_) for k, v_ in totals.items()},
                "rate": {k: r3(v_) for k, v_ in rate.items()}, "rate_main": r3(rate[key]),
                "peak_rate": r3(peak_rate), "active": [r3(ia / fps), r3(ib / fps)],
                "runs_from_cut": bool(from_cut), "runs_to_end": bool(to_end),
                "easing": {"mode": mode, "pts": [r3(p) for p in pts] if pts else None, "gsap": GSAP_FOR[mode],
                           "fit": (fit.get("best") or [{}])[0].get("gsap") if "best" in fit else None,
                           "css": (fit.get("best") or [{}])[0].get("css") if "best" in fit else None}}

    # a roll must turn one way, with features spread over the frame: a low-texture picture shaking back and forth
    # (an impact) gives a noisy rotation that goes both ways
    if main["type"] == "roll":
        rv = np.diff(smooth(rot, max(3, int(0.08 * fps))))
        big = np.abs(rv) > 0.25 * (float(np.percentile(np.abs(rv), 90)) if len(rv) else 0)
        sg = np.sign(rv[big])
        flips = int(np.sum(sg[1:] != sg[:-1])) if len(sg) > 1 else 0
        hulls = []
        for j in np.linspace(0, max(0, n - 1 - max(2, int(0.2 * fps))), 3).astype(int):
            r_ = two_layer(fr[j], fr[min(n - 1, j + max(2, int(0.2 * fps)))], w, h)
            if r_ is not None:
                hulls.append(r_[5])
        spread = float(np.median(hulls)) if hulls else 0.0
        if flips >= 2 or spread < 0.25:
            main = {"type": "static", "note": f"rotation goes both ways ({flips} reversals) or rests on a small part of the "
                    f"frame (feature spread {spread:.2f}): an element turning or a shake on a low-texture picture, not a roll",
                    "rejected": {"type": "roll", "roll_deg": r3(totals["roll_deg"])}}
            rec["low_texture"] = True


    # ---------------------------------------------------------- 3D / layered parallax (tracked-point flow structure)
    q_resid = [i.get("resid_px") for i in infos if i.get("method") == "orb" and i.get("resid_px") is not None]
    resid_med = float(np.median(q_resid)) if q_resid else None
    if main["type"] in ("push_in", "pull_out", "zoom_out_reveal", "pan", "tilt") and dur >= 0.5 \
            and not rec.get("camera_added_only"):        # the camera we add on a clip is a flat 2D transform
        ia, ib = int(main["active"][0] * fps), int(main["active"][1] * fps)
        # frame gap for ~3 px of motion at 320 px (slow moves need a longer gap to rise above the tracking noise)
        sp = (abs(float(xs[ib] - xs[ia])) + abs(float(ys[ib] - ys[ia])) + 0.5 * abs(float(lz[ib] - lz[ia]))) * 320 / max(ib - ia, 1)
        k = int(np.clip(math.ceil(3.0 / max(sp, 1e-3)), 2, max(2, min(int(0.5 * fps), (ib - ia) // 2))))
        idx = np.linspace(ia, max(ia, ib - k), num=min(6, max(1, (ib - ia) // k))).astype(int).tolist()
        fs = flow_structure(fr, idx, k)
        if fs is not None and fs["kind"] in ("flat", "too_slow") and ib - ia < 0.8 * n:
            # the active span can sit on a flat wall at the end of the move: look at the whole shot too
            idx2 = np.linspace(0, max(0, n - 1 - k), num=8).astype(int).tolist()
            fs2 = flow_structure(fr, idx2, k)
            if fs2 is not None and fs2["kind"] in ("3d", "layered"):
                fs = fs2
        if fs is not None and fs["kind"] in ("flat", "too_slow", "layered") and main["type"] == "push_in" \
                and totals["zoom_total_pct"] >= 60:
            # a 2D zoom this deep would soften the picture; a camera that travels forward keeps finding new detail
            s0_, s1_ = sharpness(fr[ia]), sharpness(fr[min(n - 1, ib)])
            if s1_ >= 0.7 * s0_:
                fs = {**fs, "kind": "3d", "move": "dolly_3d",
                      "note": f"zoom {totals['zoom_total_pct']:.0f} % with the detail kept (sharpness {s1_ / max(s0_, 1e-6):.2f}x): a camera travelling forward"}
        if fs is not None:
            main["flow"] = fs
            if fs["kind"] == "layered":
                dl = depth_layers(fr, idx, k, w, h)
                main["parallax"] = {"ratio": dl.get("ratio"), "base_type": main["type"], "layer_share": fs["layer2"]}
                main["type"] = "parallax_2_5d"
            elif fs["kind"] == "3d":
                main["parallax"] = {"resid": fs["res1"], "base_type": main["type"]}
                main["type"] = fs["move"]
                if fs["move"] == "dolly_3d":
                    main["dir"] = "in" if fs["scale"] > 1 else "out"
                elif fs["move"] in ("truck_3d", "orbit_3d"):
                    main["dir"] = "right" if totals["pan_x_pct"] > 0 else "left"
                elif fs["move"] == "crane_3d":
                    main["dir"] = "down" if totals["pan_y_pct"] > 0 else "up"
        if main["type"] in ("dolly_3d", "truck_3d", "orbit_3d", "crane_3d", "parallax_2_5d"):
            # a 3D move is the main move: snap-zoom "punches" inside it are its own speed changes
            events = [e for e in events if not e["type"].startswith("punch")]

    # ---------------------------------------------------------- shakes and handheld
    overlays = []
    axes = ["x", "y", "zoom", "rotation"]
    R = np.stack([res_px[a] for a in axes], 1)
    mag = np.sqrt((R ** 2).sum(1))
    ke = max(3, int(round(0.15 * fps)))
    env = np.sqrt(smooth(mag ** 2, ke)) * math.sqrt(2)
    base = float(np.median(env[ok])) if ok.any() else 0.0
    floor = 2.5
    shake_events = []
    if ok.sum() >= int(0.3 * fps):
        high = env >= max(floor, 0.5 * float(np.percentile(env[ok], 90)))
        ax = axes[int(np.argmax(np.abs(R[ok]).mean(0)))]
        fz_all = zero_cross_hz(res_px[ax][ok], fps) or 0
        if high[ok].mean() >= 0.6 and float(np.percentile(env[ok], 50)) >= floor and dur >= 0.8 and fz_all >= 3.0:
            overlays.append({"type": "constant_shake", "amp_px": r3(np.percentile(mag[ok], 95)),
                             "freq_hz": r3(fz_all), "axis": ax})
        else:
            thr = max(floor * 1.6, 3.0 * base)
            i = 0
            while i < n:
                if env[i] >= thr and ok[i]:
                    pk = i
                    while pk + 1 < n and env[pk + 1] >= env[pk]:
                        pk += 1
                    on = pk
                    while on > 0 and env[on - 1] >= 0.3 * env[pk] and pk - on < int(0.25 * fps):
                        on -= 1
                    off = pk
                    while off + 1 < n and env[off + 1] >= max(0.3 * env[pk], 1.5 * base, floor) and off - pk < int(1.5 * fps):
                        off += 1
                    seg = slice(on, off + 1)
                    ax = axes[int(np.argmax(np.abs(R[seg]).mean(0)))]
                    fz = zero_cross_hz(res_px[ax][seg], fps)
                    cycles = (fz or 0) * (off - on + 1) / fps
                    if (pk - on) / fps <= 0.2 and (off - on) / fps <= 1.6 and fz and fz >= 3.0 and cycles >= 1.5:
                        e_seg = env[pk:off + 1]
                        tau = decay_time(e_seg, fps)
                        amps = np.sort(mag[seg])
                        shake_events.append({"type": "impact_shake", "t": r3(t[on]), "end": r3(t[off]),
                                             "amp_px": r3(amps[-2] if len(amps) >= 2 else amps[-1]),
                                             "freq_hz": r3(zero_cross_hz(res_px[ax][seg], fps)),
                                             "decay_s": r3(tau), "dur_s": r3((off - on) / fps), "axis": ax})
                    i = off + max(2, int(0.15 * fps))
                    continue
                i += 1
    events += shake_events + blur_events
    if rec.get("low_texture") and not shake_events:
        events += flat_shake_events(fr, t, fps, w)
    # handheld: slow wander of the trend around its monotone fit
    wander = np.stack([(tr["x"] - mono["x"]) * REF_W, (tr["y"] - mono["y"]) * REF_W,
                       (tr["zoom"] - mono["zoom"]) * HALF_DIAG, np.radians(tr["rotation"] - mono["rotation"]) * HALF_DIAG], 1)
    wmag = np.sqrt((wander[ok] ** 2).sum(1)) if ok.any() else np.zeros(1)
    if dur >= 0.8 and len(wmag) and float(np.percentile(wmag, 95)) >= 3.0:
        ax = int(np.argmax(np.abs(wander[ok]).mean(0)))
        vel = np.diff(smooth(wander[:, ax], max(3, int(0.1 * fps))))
        thr_v = 0.2 * float(np.percentile(np.abs(vel), 90)) if len(vel) else 0
        sgn = np.sign(vel[np.abs(vel) > thr_v]) if len(vel) else np.array([])
        rev = int(np.sum(sgn[1:] != sgn[:-1])) if len(sgn) > 1 else 0
        if rev >= 2 and float(np.percentile(wmag, 95)) > 80:
            rec.setdefault("notes", []).append("wander over 80 px: tracking jumps between layers, not handheld")
        elif rev >= 2:
            overlays.append({"type": "handheld", "amp_px": r3(np.percentile(wmag, 95)),
                             "freq_hz": r3(rev / 2 / max(dur, 1e-3)), "axis": axes[ax]})

    # ---------------------------------------------------------- focus pulls / rack focus
    cells = np.array([sharp_cells(g) for g in fr])
    textured = cells.max(0) > 2.5
    if textured.sum() >= 4 and n >= int(0.4 * fps):
        cs = np.stack([smooth(cells[:, j], max(3, int(0.08 * fps))) for j in range(cells.shape[1])], 1)
        gmed = np.median(cs[:, textured], axis=1)
        still = (dxy < 0.35) if len(dxy) else np.ones(n - 1, bool)
        events += focus_events(cs, gmed, textured, still, lz, t, fps, fr)

    # ---------------------------------------------------------- element motion and reveals
    reveals, elem = [], []
    step = max(1, int(round(fps / 30)))
    for i in range(step, n, step):
        D = Ts[i] @ np.linalg.inv(Ts[i - step])
        c = comp_diff(fr[i - step], fr[i], D)
        elem.append(float((c >= 6).mean()))
        jumped = (c >= 14).sum()
        if 1 <= jumped <= 12 and ok[i]:
            j0, j1 = max(0, i - 2 * step), min(n - 1, i + 3 * step)
            D2 = Ts[j1] @ np.linalg.inv(Ts[j0])
            c2 = comp_diff(fr[j0], fr[j1], D2)
            if ((c >= 14) & (c2 >= 10)).sum() >= 1 and (not reveals or t[i] - reveals[-1] > 0.3):
                reveals.append(float(t[i]))
    # ---------------------------------------------------------- camera or element? (checked at the frame border)
    def idx_at(tt):
        return int(np.clip(np.searchsorted(t, tt), 0, n - 1))
    kept = []
    for e in events:
        if e["type"] in ("focus_pull", "rack_focus") or (e["type"] == "whip" and e.get("source") != "tracked") \
                or rec.get("camera_added_only") or str(e.get("source", "")).startswith("phase"):         # measured on the placement itself: it is the camera
            kept.append(e)
            continue
        i0 = max(0, idx_at(e["t"]) - 1)
        i1 = idx_at(e["end"]) if e["type"].startswith("punch") or e["type"] == "whip" else min(n - 1, i0 + max(2, int(0.06 * fps)))
        if e["type"] == "impact_shake":                     # the frame with the largest displacement
            seg_ = np.arange(i0, min(n, idx_at(e["end"]) + 1))
            i1 = int(seg_[np.argmax(mag[seg_])]) if len(seg_) else i1
        if i1 <= i0:
            kept.append(e)
            continue
        v_, info_ = camera_evidence(fr[i0], fr[i1], Ts[i1] @ np.linalg.inv(Ts[i0]), w, h)
        if v_ != "camera":                       # an event needs positive proof that the whole picture moved
            continue
        e["evidence"] = v_
        kept.append(e)
    # whips (blurred or tracked) closer than 0.3 s are one whip: a stack of cards smearing past is one move
    merged_ = []
    for e in sorted(kept, key=lambda e: e["t"]):
        pw = next((m for m in reversed(merged_) if m["type"] == "whip"), None)
        if e["type"] == "whip" and pw is not None and e["t"] - pw["end"] < 0.3:
            pw["end"] = e["end"]
            pw["dur_s"] = r3(pw["end"] - pw["t"])
            pw["parts"] = pw.get("parts", 1) + 1
            if e.get("dist") is not None:
                pw["dist"] = r3((pw.get("dist") or 0) + e["dist"])
            if e.get("streak") is not None:
                pw["streak"] = max(pw.get("streak") or 0, e["streak"])
            continue
        merged_.append(e)
    events = merged_
    if main["type"] != "static" and not rec.get("camera_added_only"):
        ia, ib = int(main["active"][0] * fps), min(n - 1, int(main["active"][1] * fps))
        L = min(n - 1, max(int(0.8 * fps), (ib - ia) // 3))
        starts = sorted(set(int(x) for x in np.linspace(max(0, min(ia, n - 1 - L)), max(0, ib - L), 3)))
        votes, info_ = [], {}
        for j0 in starts:
            j1 = min(n - 1, j0 + L)
            if j1 > j0:
                vv, info_ = camera_evidence(fr[j0], fr[j1], Ts[j1] @ np.linalg.inv(Ts[j0]), w, h)
                votes.append(vv)
        nc, ne = votes.count("camera"), votes.count("element")
        v_ = "camera" if nc > ne else ("element" if ne > nc else "unclear")
        main["evidence"] = {"verdict": v_, "votes": votes, **info_}
        if v_ == "element":
            main = {"type": "static", "note": "the tracked motion is an element on a still picture, not the camera",
                    "evidence": {"verdict": v_, **info_}}
            overlays = [o for o in overlays if o["type"] != "handheld"]
    if overlays and main["type"] == "static" and main.get("note"):
        overlays = []
    if overlays and not rec.get("camera_added_only"):
        L = min(n - 1, int(0.8 * fps))
        votes = []
        for j0 in sorted(set(int(x) for x in np.linspace(0, max(0, n - 1 - L), 3))):
            j1 = min(n - 1, j0 + L)
            if j1 > j0 and not blur_mask[j0] and not blur_mask[j1]:
                votes.append(camera_evidence(fr[j0], fr[j1], Ts[j1] @ np.linalg.inv(Ts[j0]), w, h)[0])
        if votes.count("element") > votes.count("camera"):
            overlays = []
    rec.update({"main": main, "overlays": overlays, "events": sorted(events, key=lambda e: e["t"]),
                "element_motion_share": r3(np.mean(elem)) if elem else None, "reveals": [r3(x) for x in reveals],
                "quality": {"orb_share": r3(meth.count("orb") / max(1, len(meth))), "lost_frames": int(lost.sum()),
                            "median_resid_px": r3(resid_med) if resid_med is not None else None,
                            "layer": layer_note}})
    per_frame = {"t": t, "Ts": Ts, "frames": fr, "env": env, "trend": tr, "raw": raw}
    return rec, per_frame


def flat_shake_events(fr, t, fps, w):
    """impact shakes on a low-texture picture (a soft backdrop, a light pool, a floor line), where features sit only on
    a moving element: phase correlation of the blurred frames with the element's cells masked out. Returns events."""
    n = len(fr)
    if n < int(0.5 * fps):
        return []
    h_ = fr[0].shape[0]
    st = np.std(np.stack([cv2.resize(f, (24, 14), interpolation=cv2.INTER_AREA).astype(np.float32) for f in fr[::3]]), 0)
    # the element = the box around the cells that change most (largest blob of the top 10 %), padded
    hot = (st > np.percentile(st, 90)).astype(np.uint8)
    k_, lab, stats, _ = cv2.connectedComponentsWithStats(hot)
    m = np.ones((h_, w), np.float32)
    if k_ > 1:
        j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        x0, y0, bw, bh = stats[j, :4]
        sx, sy = w / 24, h_ / 14
        m[max(0, int((y0 - 1.5) * sy)):int((y0 + bh + 1.5) * sy), max(0, int((x0 - 1.5) * sx)):int((x0 + bw + 1.5) * sx)] = 0
    if m.mean() < 0.3:
        return []
    win = cv2.createHanningWindow((w, h_), cv2.CV_32F)
    v = np.zeros((n, 2))
    prev = cv2.GaussianBlur(fr[0], (0, 0), 2).astype(np.float32) * m
    for i in range(1, n):
        cur = cv2.GaussianBlur(fr[i], (0, 0), 2).astype(np.float32) * m
        (dx, dy), resp = cv2.phaseCorrelate(prev, cur, win)
        v[i] = (dx, dy) if resp > 0.3 else (0, 0)
        prev = cur
    sp = np.hypot(v[:, 0], v[:, 1]) * REF_W / w                  # px of a 1920 frame per frame
    base = float(np.median(sp)) + 1e-3
    env = smooth(sp, max(3, int(0.1 * fps)))
    out = []
    i = 0
    while i < n:
        if env[i] >= max(0.25, 4 * base):
            j = i
            while j + 1 < n and env[j + 1] >= max(0.2, 2.5 * base) and j - i < int(1.5 * fps):
                j += 1
            j = max(j, min(n - 1, i + int(0.8 * fps)))      # an impact rings on after its first jolt
            seg = slice(max(0, i - 1), j + 1)
            ax = int(np.argmax(np.abs(v[seg]).mean(0)))
            vel = v[seg, ax]
            sg = np.sign(vel[np.abs(vel) > 0.25 * np.abs(vel).max()])
            flips = int(np.sum(sg[1:] != sg[:-1])) if len(sg) > 1 else 0
            dur_ = (j - i + 1) / fps
            if flips >= 1:                       # a jolt and its swing back (the ringing is faint on soft gradients)
                pos = np.cumsum(vel) * REF_W / w
                pos = pos - smooth(pos, max(3, int(0.2 * fps)))
                big = np.nonzero(np.abs(vel) > 0.25 * np.abs(vel).max())[0]
                fz = flips / 2 / max((big[-1] - big[0] + 1) / fps if len(big) > 1 else dur_, 1e-3)
                out.append({"type": "impact_shake", "t": r3(t[i]), "end": r3(t[j]), "amp_px": r3(float(np.abs(pos).max())),
                            "freq_hz": r3(fz), "decay_s": r3(decay_time(env[i:j + 1], fps)), "dur_s": r3(dur_),
                            "axis": "x" if ax == 0 else "y", "source": "phase correlation (low-texture picture)",
                            "note": "amplitude under-read on soft gradients: trust its time and frequency more than its size"})
            i = j + max(2, int(0.15 * fps))
            continue
        i += 1
    return out


def prefer_moving_layer(fr, Ts, infos, w, h, mask):
    """When the main fit locked on a still overlay (title, logo) over a moving picture, re-track on the moving layer:
    mask the overlay (the area of still features) and track again. Returns (Ts, note)."""
    n = len(fr)
    if n < 8:
        return Ts, None
    zoom, xs, ys, rot = curves_from(Ts, w, h)
    if abs(zoom[-1] - 1) > 0.01 or abs(xs[-1]) > 0.01 or abs(ys[-1]) > 0.01:
        return Ts, None                          # the main fit already moves
    r = two_layer(fr[0], fr[-1], w, h)
    if r is None:
        return Ts, None
    M1, n1, M2, n2, hull2, hull1 = r
    if M2 is None or not is_identity(M1, w, n) or is_identity(M2, w, n) or hull2 < max(0.2, hull1):
        return Ts, None
    # mask the still layer: the bounding box of the still features, slightly grown
    ka, da = _orb(fr[0])
    kb, db = _orb(fr[-1])
    pairs = BF.knnMatch(da, db, k=2)
    good = [m[0] for m in pairs if len(m) == 2 and m[0].distance < 0.8 * m[1].distance]
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    still = np.linalg.norm(src - dst, axis=1) < 1.5
    if still.sum() < 10:
        return Ts, None
    m = np.full((h, w), 255, np.uint8) if mask is None else mask.copy()
    x0, y0 = src[still].min(0) - 8
    x1, y1 = src[still].max(0) + 8
    m[max(0, int(y0)):int(y1), max(0, int(x0)):int(x1)] = 0
    Ts2, _ = track_shot(fr, m, w)
    return Ts2, f"still overlay masked at {int(x0)},{int(y0)},{int(x1 - x0)},{int(y1 - y0)} (analysis px)"


def focus_events(cs, gmed, textured, still, lz, t, fps, frames=None):
    out = []
    n = len(gmed)
    v = smooth(gmed, max(3, int(0.1 * fps)))
    d = np.diff(v)
    i = 0
    while i < n - 1:
        sgn = np.sign(d[i])
        if sgn == 0:
            i += 1
            continue
        j = i
        while j + 1 < n - 1 and np.sign(d[j + 1]) == sgn:
            j += 1
        tot = float(v[j + 1] - v[i])
        L = (j + 1 - i) / fps
        if (abs(tot) >= 0.9 and 0.12 <= L <= 2.5 and still[i:j + 1].mean() > 0.8 and abs(lz[j + 1] - lz[i]) < 0.08
                and frames is not None and low_freq_corr(frames[i], frames[j + 1]) >= 0.9):
            same = np.sign(cs[j + 1, textured] - cs[i, textured]) == sgn
            pts = progress_points(v[i:j + 2])
            if same.mean() >= 0.66:
                out.append({"type": "focus_pull", "t": r3(t[i]), "end": r3(t[j + 1]), "dur_s": r3(L),
                            "dir": "to_sharp" if tot > 0 else "to_blur", "depth": r3(1 - math.exp(-abs(tot) / 2)),
                            "easing": {"mode": easing_mode(pts, False, False), "pts": [r3(p) for p in pts] if pts else None}})
        i = j + 1
    # rack focus: two groups of cells swap their sharpness (one gets sharper while the other blurs)
    k = max(2, int(0.15 * fps))
    for i in range(0, n - k, k):
        for L in (int(0.4 * fps), int(0.8 * fps), int(1.5 * fps)):
            j = i + L
            if j >= n:
                break
            dc = cs[j] - cs[i]
            up, dn = (dc >= 0.7) & textured, (dc <= -0.7) & textured
            if (up.sum() >= 2 and dn.sum() >= 2 and still[i:j].mean() > 0.8 and abs(lz[j] - lz[i]) < 0.05
                    and frames is not None and low_freq_corr(frames[i], frames[j]) >= 0.9):
                if not any(e["type"] == "rack_focus" and abs(e["t"] - t[i]) < 1.0 for e in out):
                    out.append({"type": "rack_focus", "t": r3(t[i]), "end": r3(t[j]), "dur_s": r3(L / fps),
                                "depth": r3(1 - math.exp(-float(np.abs(dc[up | dn]).mean()) / 2))})
                break
    return out


def runs(mask):
    out, s = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and s is None:
            s = i
        elif not m and s is not None:
            out.append((s, i - 1))
            s = None
    return out


def zero_cross_hz(v, fps):
    v = np.asarray(v, float)
    v = v - np.median(v)
    if len(v) < 4 or np.abs(v).max() < 1e-6:
        return None
    s = np.sign(v[np.abs(v) > 0.15 * np.abs(v).max()])
    zc = int(np.sum(s[1:] != s[:-1]))
    return zc / 2 / (len(v) / fps)


def decay_time(e, fps):
    """time constant (s) of an exponential fall fitted to the envelope after its peak"""
    e = np.asarray(e, float)
    if len(e) < 3 or e[0] <= 0:
        return None
    y = np.log(np.maximum(e / e[0], 1e-3))
    x = np.arange(len(e)) / fps
    k = float(np.polyfit(x, y, 1)[0])
    return min(2.0, -1.0 / k) if k < -1e-3 else None


def _dirname(dx, dy):
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


def _partname(k, totals):
    return {"zoom": "push_in" if totals["zoom_total_pct"] > 0 else "pull_out",
            "x": "pan_right" if totals["pan_x_pct"] > 0 else "pan_left",
            "y": "tilt_down" if totals["pan_y_pct"] > 0 else "tilt_up",
            "rotation": "roll_cw" if totals["roll_deg"] > 0 else "roll_ccw"}[k]


# ================================================================ triggers
TRIG_WIN = {"cut": 0.12, "sfx_hit": 0.10, "reveal": 0.12, "word": 0.15}


def attach_triggers(shots, boundaries, hits, words, at, rms):
    bt = [b["t"] for b in boundaries if b["kind"] in ("cut", "whip_cut", "reframe", "start", "dissolve")]
    ht = [h[0] for h in hits]
    for s in shots:
        rev = s.get("reveals", [])
        items = []
        m = s.get("main", {})
        if m.get("type") not in (None, "static", "n/a"):
            t0 = s["start"] + (m.get("active") or [0])[0] + (0.0 if m.get("runs_from_cut") else 0.0)
            items.append((m, s["start"] if m.get("runs_from_cut") else t0))
        for e in s.get("events", []):
            items.append((e, e["t"]))
        for obj, t0 in items:
            found = []
            for kind, times in (("cut", bt), ("sfx_hit", ht), ("reveal", rev)):
                if times:
                    j = int(np.argmin([abs(x - t0) for x in times]))
                    dt = t0 - times[j]
                    if (kind == "cut" and -0.04 <= dt <= TRIG_WIN["cut"]) or (kind != "cut" and abs(dt) <= TRIG_WIN[kind]):
                        found.append({"kind": kind, "dt_ms": round(dt * 1000)})
            if words:
                j = int(np.argmin([abs(w[0] - t0) for w in words]))
                if abs(t0 - words[j][0]) <= TRIG_WIN["word"]:
                    found.append({"kind": "word", "dt_ms": round((t0 - words[j][0]) * 1000), "word": words[j][1]})
            sp = spike_ratio(at, rms, t0)
            if sp is not None and sp >= 2.0 and not any(f["kind"] == "sfx_hit" for f in found):
                found.append({"kind": "sfx_hit", "dt_ms": 0, "ratio": round(sp, 2)})
            order = ["cut", "sfx_hit", "reveal", "word"]
            found.sort(key=lambda f: order.index(f["kind"]))
            obj["trigger"] = found[0] if found else {"kind": "none"}
            obj["triggers"] = found


# ================================================================ summary, rules, markdown
def summarize(docs):
    """docs: list of camera_moves.json dicts -> one summary (pooled shots + per-file spread)"""
    shots, bounds, hits_n, words_n, rev_n, total = [], [], 0, 0, 0, 0.0
    for d in docs:
        shots += [s for s in d["shots"] if s.get("main", {}).get("type") not in (None, "n/a")]
        bounds += d.get("boundaries", [])
        hits_n += len(d.get("sound_hits", []))
        words_n += d.get("words_count", 0) or 0
        rev_n += sum(len(s.get("reveals", [])) for s in d["shots"])
        total += float(d.get("duration") or 0)
    S = {"files": len(docs), "duration_s": r3(total), "shots": len(shots)}
    if not shots or total <= 0:
        return S
    mins = total / 60.0
    types = [s["main"]["type"] for s in shots]
    S["mix"] = {k: r3(types.count(k) / len(shots)) for k in MAIN_TYPES if types.count(k)}
    S["mix_moving"] = r3(1 - types.count("static") / len(shots))
    ov = {k: r3(sum(1 for s in shots if any(o["type"] == k for o in s.get("overlays", []))) / len(shots))
          for k in OVERLAY_TYPES}
    S["overlays"] = ov
    per = {}
    for k in MAIN_TYPES:
        ms = [s["main"] for s in shots if s["main"]["type"] == k and k != "static"]
        if not ms:
            continue
        rates = [abs(m.get("rate_main") or 0) for m in ms]
        modes = [m.get("easing", {}).get("mode") for m in ms]
        pts = [m.get("easing", {}).get("pts") for m in ms if m.get("easing", {}).get("pts")]
        tot_key = {"push_in": "zoom_total_pct", "pull_out": "zoom_total_pct", "zoom_out_reveal": "zoom_total_pct",
                   "pan": "pan_x_pct", "tilt": "pan_y_pct", "roll": "roll_deg"}.get(k)
        per[k] = {"n": len(ms), "rate_median": r3(pct(rates, 50)), "rate_p10": r3(pct(rates, 10)),
                  "rate_p90": r3(pct(rates, 90)), "unit": "deg/s" if k == "roll" else "%/s",
                  "total_median": r3(pct([abs(m.get(tot_key) or 0) for m in ms], 50)) if tot_key else None,
                  "easing": {mo: r3(modes.count(mo) / len(modes)) for mo in sorted(set(modes))},
                  "easing_pts": [r3(np.median([p[i] for p in pts])) for i in range(3)] if pts else None,
                  "from_cut_share": r3(np.mean([bool(m.get("runs_from_cut")) for m in ms])),
                  "dirs": {d_: sum(1 for m in ms if m.get("dir") == d_) for d_ in set(m.get("dir") for m in ms) if d_}}
        if k in ("parallax_2_5d",):
            per[k]["ratio_median"] = r3(pct([m.get("parallax", {}).get("ratio") for m in ms], 50))
    S["main"] = per
    ovs = {}
    for k in OVERLAY_TYPES:
        os_ = [o for s in shots for o in s.get("overlays", []) if o["type"] == k]
        if os_:
            ovs[k] = {"n": len(os_), "amp_px": r3(pct([o["amp_px"] for o in os_], 50)),
                      "freq_hz": r3(pct([o["freq_hz"] for o in os_], 50))}
    S["overlay_numbers"] = ovs
    ev = [e for s in shots for e in s.get("events", [])]
    whip_cuts = [b for b in bounds if b["kind"] == "whip_cut"]
    evs = {}
    trig_counts = {"cut": sum(1 for b in bounds if b["kind"] in ("cut", "whip_cut", "reframe", "dissolve")),
                   "sfx_hit": hits_n, "reveal": rev_n, "word": words_n}
    for k in EVENT_TYPES:
        es = [e for e in ev if e["type"] == k]
        if k == "whip":
            es = es + [{"type": "whip", "joins_shots": True, "dir": b.get("info", {}).get("axis"),
                        "dist": (b.get("info") or {}).get("dist_est"), "streak": (b.get("info") or {}).get("streak"),
                        "blur_kind": (b.get("info") or {}).get("blur_kind"),
                        "dur_s": round((b.get("info") or {}).get("blur_frames", 0) / max(float(docs[0].get("fps") or 30), 1), 3)
                        if (b.get("info") or {}).get("blur_frames") else None,
                        "trigger": {"kind": "cut"}} for b in whip_cuts]
        if not es:
            continue
        r = {"n": len(es), "per_min": r3(len(es) / mins)}
        for f in ("amp_px", "freq_hz", "decay_s", "dur_s", "total_pct", "peak_pct_s", "depth", "dist", "streak", "blur"):
            vals = [e.get(f) for e in es if e.get(f) is not None]
            if vals:
                r[f] = r3(pct(vals, 50))
                if f in ("amp_px", "freq_hz", "decay_s", "total_pct", "dist"):
                    r[f + "_p10"], r[f + "_p90"] = r3(pct(vals, 10)), r3(pct(vals, 90))
        trig = [e.get("trigger", {}).get("kind", "none") for e in es]
        r["triggers"] = {tk: r3(trig.count(tk) / len(trig)) for tk in sorted(set(trig))}
        r["on_trigger_share"] = r3(1 - trig.count("none") / len(trig))
        r["rate_per_trigger"] = {tk: r3(trig.count(tk) / trig_counts[tk]) for tk in trig_counts
                                 if trig_counts.get(tk) and trig.count(tk)}
        if k == "whip":
            r["between_shots_share"] = r3(np.mean([bool(e.get("joins_shots")) for e in es]))
            bk = [e.get("blur_kind") for e in es if e.get("blur_kind")]
            if bk:
                r["directional_blur_share"] = r3(bk.count("directional") / len(bk))
        evs[k] = r
    S["events"] = evs
    S["trigger_counts"] = trig_counts
    # pace: one definition for every tool (shot_changes.py)
    paces = [d["pace"] for d in docs if d.get("pace")]
    if paces:
        P = merge_pace(paces) if len(paces) > 1 else dict(paces[0])
        pm = P.get("per_min") or {}
        S["pace"] = {"shot_changes_per_min": P.get("cuts_per_min"), "hard_cuts_per_min": P.get("hard_cuts_per_min"),
                     "whip_transitions_per_min": pm.get("whip_cut"), "by_segment": P.get("by_segment"),
                     "montage_share": P.get("montage_share"), "per_min": pm,
                     "note": "shot changes (cut, reframe, dissolve, whip_cut, flash_cut) per minute, from shot_changes.py; "
                             "whips, flashes, shakes, pop-ins and dims are not changes", "detail": P}
    else:                                           # older files measured before the shared detector
        cuts = sum(1 for b in bounds if b["kind"] in ("cut", "reframe"))
        changes = sum(1 for b in bounds if b.get("change") or b["kind"] in CHANGE_KINDS)
        S["pace"] = {"hard_cuts_per_min": r3(cuts / mins), "shot_changes_per_min": r3(changes / mins),
                     "whip_transitions_per_min": r3(len(whip_cuts) / mins),
                     "note": "older measure (before shot_changes.py)"}
    mains = [s["main"] for s in shots if s["main"]["type"] != "static"]
    on = [m.get("trigger", {}).get("kind", "none") for m in mains]
    S["main_triggers"] = {tk: r3(on.count(tk) / len(on)) for tk in sorted(set(on))} if on else {}
    S["metrics"] = flat_metrics(S)
    if len(docs) > 1:
        per_doc = [flat_metrics(summarize([d])) for d in docs]
        spread = {}
        for k in S["metrics"]:
            vals = [p[k] for p in per_doc if p.get(k) is not None]
            if len(vals) >= 2:
                spread[k] = {"min": r3(min(vals)), "max": r3(max(vals)),
                             "p25": r3(np.percentile(vals, 25)), "p75": r3(np.percentile(vals, 75))}
        S["spread"] = spread
    S["rules"] = rules(S)
    return S


def flat_metrics(S):
    m = {}
    for k in ("static", "push_in", "pull_out", "pan", "tilt", "roll", "zoom_out_reveal", "parallax_2_5d"):
        m[f"mix.{k}"] = (S.get("mix") or {}).get(k, 0.0)
    m["mix.3d"] = sum((S.get("mix") or {}).get(k, 0.0) for k in ("orbit_3d", "dolly_3d", "truck_3d", "crane_3d"))
    for k in OVERLAY_TYPES:
        m[f"overlay.{k}"] = (S.get("overlays") or {}).get(k, 0.0)
    main = S.get("main") or {}
    for k in ("push_in", "pull_out", "pan"):
        if k in main:
            m[f"{k}.rate_median"] = main[k]["rate_median"]
            m[f"{k}.constant_share"] = main[k]["easing"].get("constant", 0.0)
    ev = S.get("events") or {}
    for k in EVENT_TYPES:
        m[f"{k}.per_min"] = ev.get(k, {}).get("per_min", 0.0)
    wh = ev.get("whip") or {}
    for f in ("dist", "streak", "dur_s", "directional_blur_share"):
        if wh.get(f) is not None:
            m[f"whip.{f}"] = wh[f]
    sh = ev.get("impact_shake") or {}
    for f in ("amp_px", "freq_hz", "decay_s"):
        if sh.get(f) is not None:
            m[f"impact_shake.{f}"] = sh[f]
    if sh:
        m["impact_shake.on_trigger_share"] = sh.get("on_trigger_share")
    cs = (S.get("overlay_numbers") or {}).get("constant_shake") or {}
    if cs:
        m["constant_shake.amp_px"] = cs.get("amp_px")
    hh = (S.get("overlay_numbers") or {}).get("handheld") or {}
    if hh:
        m["handheld.amp_px"] = hh.get("amp_px")
    pu = ev.get("punch_in") or {}
    if pu.get("total_pct") is not None:
        m["punch_in.total_pct"] = pu["total_pct"]
    if S.get("main_triggers"):
        m["main.from_cut_share"] = S["main_triggers"].get("cut", 0.0)
    m["pace.hard_cuts_per_min"] = (S.get("pace") or {}).get("hard_cuts_per_min")
    m["pace.shot_changes_per_min"] = (S.get("pace") or {}).get("shot_changes_per_min")
    for lab in ("documentary", "montage"):
        v = (((S.get("pace") or {}).get("by_segment") or {}).get(lab) or {}).get("cuts_per_min")
        if v is not None:
            m[f"pace.{lab}.cuts_per_min"] = v
    return {k: r3(v) for k, v in m.items() if v is not None}


NAMES = {"static": "static (no move)", "push_in": "push-in", "pull_out": "pull-out", "zoom_out_reveal": "zoom-out reveal",
         "pan": "pan", "tilt": "tilt", "roll": "roll drift", "parallax_2_5d": "2.5D parallax", "orbit_3d": "3D orbit",
         "dolly_3d": "3D dolly", "truck_3d": "3D truck (sideways)", "crane_3d": "3D crane", "impact_shake": "impact shake", "punch_in": "punch-in",
         "punch_out": "snap zoom-out", "whip": "whip", "focus_pull": "focus pull", "rack_focus": "rack focus",
         "handheld": "handheld drift", "constant_shake": "constant shake"}
TRIG_NAMES = {"cut": "the cut", "sfx_hit": "a sound hit", "reveal": "an element reveal", "word": "a word", "none": "no trigger"}


def rules(S):
    out = []
    mix = S.get("mix") or {}
    for k, v in sorted(mix.items(), key=lambda x: -x[1]):
        if k == "static" or v < 0.05:
            continue
        m = (S.get("main") or {}).get(k, {})
        ease = max(m.get("easing", {}).items(), key=lambda x: x[1])[0] if m.get("easing") else "constant"
        line = (f"{NAMES[k]} on {v * 100:.0f} % of shots: {m.get('rate_median')} {m.get('unit')} "
                f"(p10 {m.get('rate_p10')} / p90 {m.get('rate_p90')}), {ease.replace('_', ' ')}")
        if m.get("from_cut_share") is not None:
            line += f", running from the cut in {m['from_cut_share'] * 100:.0f} %"
        if m.get("dirs"):
            line += ", " + ", ".join(f"{d} x{c}" for d, c in sorted(m["dirs"].items(), key=lambda x: -x[1]))
        out.append(line + ".")
    if mix.get("static"):
        out.append(f"Static shots: {mix['static'] * 100:.0f} %.")
    for k, o in (S.get("overlay_numbers") or {}).items():
        out.append(f"{NAMES[k]} on {S['overlays'][k] * 100:.0f} % of shots: {o['amp_px']} px at {o['freq_hz']} Hz.")
    for k, e in (S.get("events") or {}).items():
        tr = max(e["triggers"].items(), key=lambda x: x[1]) if e.get("triggers") else ("none", 0)
        nums = []
        if e.get("amp_px") is not None:
            nums.append(f"{e['amp_px']:.0f} px")
        if e.get("freq_hz") is not None:
            nums.append(f"{e['freq_hz']:.0f} Hz")
        if e.get("decay_s") is not None:
            nums.append(f"{e['decay_s']:.2f} s decay")
        if e.get("total_pct") is not None:
            nums.append(f"{e['total_pct']:+.0f} %")
        if e.get("dur_s") is not None and k != "impact_shake":
            nums.append(f"{e['dur_s']:.2f} s")
        line = f"{NAMES[k]}: {e['per_min']} per minute" + (f", {' / '.join(nums)}" if nums else "")
        line += f"; {tr[1] * 100:.0f} % on {TRIG_NAMES.get(tr[0], tr[0])}"
        rpt = e.get("rate_per_trigger") or {}
        if tr[0] in rpt and tr[0] != "none":
            line += f" ({rpt[tr[0]] * 100:.0f} % of all {tr[0].replace('_', ' ')}s carry one)"
        if k == "whip" and e.get("between_shots_share") is not None:
            line += f"; {e['between_shots_share'] * 100:.0f} % join two shots"
        out.append(line + ".")
    p = S.get("pace") or {}
    if p:
        by = p.get("by_segment") or {}
        seg = "; ".join(f"{lab} {by[lab]['cuts_per_min']} per minute over {by[lab]['seconds']} s"
                        for lab in ("documentary", "montage") if (by.get(lab) or {}).get("cuts_per_min") is not None)
        pm = p.get("per_min") or {}
        nc = sum(pm.get(k, 0) for k in ("whip", "flash", "shake", "pop_in", "dim"))
        out.append(f"Pace (shot_changes.py, the same count as analyze.py and match_diff.py): {p.get('shot_changes_per_min')} "
                   f"shot changes per minute ({seg or 'no segment long enough'}); {round(nc, 2)} per minute of whips, "
                   f"flashes, shakes, pop-ins and dims on the same picture, which are NOT cuts.")
    return out


def markdown(S, title="## Camera"):
    L = [title, "", f"Measured with `camera_moves.py` on {S.get('files')} file(s), {S.get('duration_s')} s, "
         f"{S.get('shots')} shots. px = px of a 1920-wide frame.", ""]
    L += ["| move | share of shots | typical speed | p10 / p90 | total | easing |", "|---|---|---|---|---|---|"]
    for k, v in sorted((S.get("mix") or {}).items(), key=lambda x: -x[1]):
        m = (S.get("main") or {}).get(k, {})
        ease = ", ".join(f"{a.replace('_', ' ')} {b * 100:.0f} %" for a, b in sorted(m.get("easing", {}).items(), key=lambda x: -x[1]))
        tot = f"{m.get('total_median')}" if m.get("total_median") is not None else "-"
        L.append(f"| {NAMES[k]} | {v * 100:.0f} % | {m.get('rate_median', '-')} {m.get('unit', '')} | "
                 f"{m.get('rate_p10', '-')} / {m.get('rate_p90', '-')} | {tot} | {ease or '-'} |")
    L += ["", "| event / layer | per minute or share | numbers | trigger |", "|---|---|---|---|"]
    for k, o in (S.get("overlay_numbers") or {}).items():
        L.append(f"| {NAMES[k]} | {S['overlays'][k] * 100:.0f} % of shots | {o['amp_px']} px, {o['freq_hz']} Hz | - |")
    for k, e in (S.get("events") or {}).items():
        nums = ", ".join(f"{f.replace('_', ' ')} {e[f]}" for f in ("amp_px", "freq_hz", "decay_s", "total_pct", "dur_s", "peak_pct_s", "depth")
                         if e.get(f) is not None)
        trig = ", ".join(f"{TRIG_NAMES.get(a, a)} {b * 100:.0f} %" for a, b in sorted(e.get("triggers", {}).items(), key=lambda x: -x[1]))
        L.append(f"| {NAMES[k]} | {e['per_min']} / min | {nums or '-'} | {trig} |")
    L += ["", "Rules:"] + [f"- {r}" for r in S.get("rules", [])]
    L += ["", "Build these with `assets/camera-rig.js` (see SKILL.md, step 6, Camera): pass each shot's measured record as is."]
    return "\n".join(L) + "\n"


# ================================================================ compare
CMP = [  # key, label, tolerance, relative?
    ("mix.static", "share of static shots", 0.12, False),
    ("mix.push_in", "share of push-ins", 0.12, False),
    ("mix.pull_out", "share of pull-outs", 0.10, False),
    ("mix.pan", "share of pans", 0.10, False),
    ("mix.tilt", "share of tilts", 0.08, False),
    ("mix.roll", "share of roll drifts", 0.08, False),
    ("mix.zoom_out_reveal", "share of zoom-out reveals", 0.06, False),
    ("mix.parallax_2_5d", "share of 2.5D parallax", 0.08, False),
    ("mix.3d", "share of 3D moves", 0.10, False),
    ("overlay.handheld", "share with handheld drift", 0.12, False),
    ("overlay.constant_shake", "share with constant shake", 0.10, False),
    ("push_in.rate_median", "push-in speed (%/s)", 0.3, True),
    ("pull_out.rate_median", "pull-out speed (%/s)", 0.35, True),
    ("pan.rate_median", "pan speed (%/s)", 0.35, True),
    ("push_in.constant_share", "push-ins at constant speed", 0.2, False),
    ("main.from_cut_share", "moves running from the cut", 0.2, False),
    ("impact_shake.per_min", "impact shakes per minute", 0.35, True),
    ("impact_shake.amp_px", "impact shake size (px)", 0.35, True),
    ("impact_shake.freq_hz", "impact shake frequency (Hz)", 0.3, True),
    ("impact_shake.decay_s", "impact shake decay (s)", 0.4, True),
    ("impact_shake.on_trigger_share", "impact shakes on a trigger", 0.2, False),
    ("constant_shake.amp_px", "constant shake size (px)", 0.35, True),
    ("handheld.amp_px", "handheld drift size (px)", 0.4, True),
    ("punch_in.per_min", "punch-ins per minute", 0.35, True),
    ("punch_in.total_pct", "punch-in size (%)", 0.35, True),
    ("whip.per_min", "whips per minute", 0.35, True),
    ("whip.dist", "whip distance (frame widths)", 0.35, True),
    ("whip.streak", "whip blur streak (frame widths)", 0.4, True),
    ("whip.dur_s", "whip length (s)", 0.4, True),
    ("whip.directional_blur_share", "whips smeared along their direction (not a round blur)", 0.25, False),
    ("focus_pull.per_min", "focus pulls per minute", 0.4, True),
    ("rack_focus.per_min", "rack focus per minute", 0.4, True),
    ("pace.shot_changes_per_min", "shot changes per minute, whole window", 0.15, True),
    ("pace.documentary.cuts_per_min", "shot changes per minute, documentary stretches", 0.15, True),
    ("pace.montage.cuts_per_min", "shot changes per minute, montage beats", 0.15, True),
]


def compare_rows(ref, ours):
    rm, om = ref.get("metrics", {}), ours.get("metrics", {})
    spread = ref.get("spread", {})
    rows = []
    for key, label, tol, rel in CMP:
        rv, ov = rm.get(key), om.get(key)
        if rv is None and ov is None:
            continue
        if key.endswith("per_min") or key.startswith("mix.") or key.startswith("overlay."):
            rv, ov = rv or 0.0, ov or 0.0
        if rv is None or ov is None:
            rows.append({"metric": label, "key": key, "reference": rv, "ours": ov, "status": "n/a", "err": 0})
            continue
        t = tol * abs(rv) if rel else tol
        if rel and key.endswith("per_min"):
            t = max(t, 0.5)                       # a count: half an event per minute is noise
        if key in spread:   # the reference's own spread across windows: the middle half (one odd window must not
            sp = spread[key]   # open the tolerance to everything)
            t = max(t, (sp["p75"] - sp["p25"]) if "p75" in sp else (sp["max"] - sp["min"]) / 2)
        t = max(t, 1e-6)
        err = abs(ov - rv) / t
        st = "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF")
        rows.append({"metric": label, "key": key, "reference": rv, "ours": ov, "status": st, "err": round(err, 2),
                     "hint": ("raise" if ov < rv else "lower") if st != "PASS" else ""})
    return rows


def print_rows(rows):
    print(f"{'camera metric':42} {'reference':>10} {'ours':>10}  status")
    for r in sorted(rows, key=lambda r: -r["err"]):
        f = lambda v: "-" if v is None else f"{v:.3f}"
        print(f"{r['metric']:42} {f(r['reference']):>10} {f(r['ours']):>10}  {r['status']}"
              + (f"  ({r['hint']})" if r.get("hint") else ""))
    n = {s: sum(1 for r in rows if r["status"] == s) for s in ("PASS", "CLOSE", "OFF")}
    print(f"\nPASS {n['PASS']}  CLOSE {n['CLOSE']}  OFF {n['OFF']}")


def load_summary(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if "metrics" in d:
        return d
    if "summary" in d and "metrics" in d["summary"]:
        return d["summary"]
    if "summary" in d and "camera" in d["summary"]:
        return d["summary"]["camera"]
    if "shots" in d:
        return summarize([d])
    sys.exit(f"{p}: no camera summary")


# ================================================================ plan: give each planned shot a full move record
def plan(plan_path, style_path, out_path, seed):
    P = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    S = load_summary(style_path)
    rng = random.Random(seed)
    shots = P["shots"] if isinstance(P, dict) else P
    mix = {k: v for k, v in (S.get("mix") or {}).items() if v > 0}
    evs = S.get("events") or {}
    ovn = S.get("overlay_numbers") or {}

    def draw(dist):
        r, acc = rng.random() * sum(dist.values()), 0.0
        for k, v in dist.items():
            acc += v
            if r <= acc:
                return k
        return next(iter(dist))

    def jitter(m, lo, hi):
        if m is None:
            return None
        lo, hi = lo if lo is not None else m * 0.8, hi if hi is not None else m * 1.2
        return round(m + (rng.random() - 0.5) * 0.5 * (hi - lo), 3)

    for s in shots:
        given = s.get("move")
        typ = None
        if isinstance(given, str):
            typ = {"zoom_in": "push_in", "push": "push_in", "zoom_out": "pull_out", "pull": "pull_out",
                   "pan_left": "pan", "pan_right": "pan", "tilt_up": "tilt", "tilt_down": "tilt", "hold": "static",
                   "static": "static"}.get(given, given if given in MAIN_TYPES else None)
        elif isinstance(given, dict) and given.get("main"):
            continue                                       # already a full record
        typ = typ or (draw(mix) if mix else "static")
        m = (S.get("main") or {}).get(typ, {})
        ease = draw(m["easing"]) if m.get("easing") else "constant"
        rate = jitter(m.get("rate_median"), m.get("rate_p10"), m.get("rate_p90"))
        dirs = m.get("dirs") or {}
        main = {"type": typ, "rate_main": rate, "easing": {"mode": ease, "gsap": GSAP_FOR.get(ease, "none"),
                                                           "pts": m.get("easing_pts") if ease != "constant" else None},
                "runs_from_cut": True, "runs_to_end": True}
        if dirs:
            main["dir"] = draw(dirs)
        if typ == "parallax_2_5d":
            main["parallax"] = {"ratio": m.get("ratio_median") or 1.6}
        overlays = []
        for k, o in ovn.items():
            if rng.random() < (S.get("overlays") or {}).get(k, 0):
                overlays.append({"type": k, "amp_px": o["amp_px"], "freq_hz": o["freq_hz"]})
        # events: on the planned triggers of the same kind, with the measured chance per trigger
        trig = list(s.get("triggers") or [])
        if not any(t_.get("kind") == "cut" for t_ in trig):
            trig.append({"kind": "cut", "t": 0.0})
        for cue in s.get("sfx") or []:
            trig.append({"kind": "sfx_hit", "t": float(cue.get("t", cue) if isinstance(cue, dict) else cue)})
        events = []
        for t_ in trig:
            for k, e in evs.items():
                p = (e.get("rate_per_trigger") or {}).get(t_["kind"], 0)
                if p and rng.random() < min(1.0, p):
                    rec = {"type": k, "t": t_.get("t", 0.0), "trigger": t_["kind"]}
                    for f in ("amp_px", "freq_hz", "decay_s", "dur_s", "total_pct", "depth", "dist"):
                        if e.get(f) is not None:
                            rec[f] = jitter(e[f], e.get(f + "_p10"), e.get(f + "_p90"))
                    if k == "whip":
                        rec.setdefault("dist", 0.6)
                        rec["dist"] = max(0.25, rec["dist"])            # a whip under a quarter frame reads as a nudge
                        rec["role"] = "in" if t_["kind"] == "cut" and float(t_.get("t", 0.0)) < 0.05 else "out"
                        if e.get("streak") is not None:                  # measured blur length -> peak treatment blur
                            rec["blur"] = round(min(1.0, 0.3 + 8 * e["streak"]), 2)
                        rec["sfx"] = {"kind": "whoosh", "at": "whip start", "lead_s": 0.04,
                                      "gain_db": -6, "file": None,
                                      "rule": "a real recorded whoosh (CC0 / licensed library), length about the whip's "
                                              "dur_s + 0.15 s, peak on the fastest frame; never a synthesized sound"}
                    events.append(rec)
        s["move"] = {"main": main, "overlays": overlays, "events": events,
                     "source": "drawn from the measured distribution" if not given else f"type from plan ({given})"}
    Path(out_path).write_text(json.dumps(P, indent=1), encoding="utf-8")
    print(f"-> {out_path}: {len(shots)} shots with full camera records")


# ================================================================ strips and timeline
def strip_image(pf, ev_t0, ev_t1, label, fps, n=6, w=240):
    t, frames, Ts = pf["t"], pf["frames"], pf["Ts"]
    i0 = int(np.clip(np.searchsorted(t, ev_t0 - 0.05), 0, len(t) - 1))
    i1 = int(np.clip(np.searchsorted(t, ev_t1 + 0.05), i0, len(t) - 1))
    idx = np.unique(np.linspace(i0, i1, n).astype(int))
    tiles = []
    for i in idx:
        g = frames[i]
        h0, w0 = g.shape
        c = Ts[i] @ np.array([w0 / 2, h0 / 2, 1.0])
        img = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        cx, cy = int(c[0]), int(c[1])
        cv2.drawMarker(img, (cx, cy), (0, 0, 255), cv2.MARKER_CROSS, 22, 2)
        cv2.drawMarker(img, (w0 // 2, h0 // 2), (0, 200, 255), cv2.MARKER_TILTED_CROSS, 10, 1)
        img = cv2.resize(img, (w, int(h0 * w / w0)))
        cv2.putText(img, f"{t[i]:.2f}s", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(img)
    strip = np.hstack(tiles)
    bar = np.full((22, strip.shape[1], 3), 30, np.uint8)
    cv2.putText(bar, label[:150], (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (240, 240, 240), 1, cv2.LINE_AA)
    return np.vstack([bar, strip])


def timeline_png(shots, path, t0, t1):
    W, H = 1600, 150
    img = np.full((H, W, 3), 250, np.uint8)
    col = {"static": (200, 200, 200), "push_in": (60, 60, 220), "pull_out": (220, 120, 40), "pan": (40, 160, 40),
           "tilt": (40, 160, 160), "roll": (160, 60, 160), "zoom_out_reveal": (200, 60, 40),
           "parallax_2_5d": (20, 120, 220), "orbit_3d": (0, 0, 0), "dolly_3d": (60, 60, 60), "crane_3d": (90, 90, 90),
           "n/a": (240, 240, 240)}
    X = lambda t: int((t - t0) / max(t1 - t0, 1e-6) * (W - 20)) + 10
    for s in shots:
        c = col.get(s["main"]["type"], (120, 120, 120))
        cv2.rectangle(img, (X(s["start"]), 20), (max(X(s["start"]) + 1, X(s["end"]) - 1), 60), c, -1)
        for e in s.get("events", []):
            y = {"impact_shake": 80, "punch_in": 95, "punch_out": 95, "whip": 110, "focus_pull": 125, "rack_focus": 125}.get(e["type"], 140)
            cv2.circle(img, (X(e["t"]), y), 4, (0, 0, 200) if e["type"] == "impact_shake" else (0, 120, 0), -1)
    for k, (lab, c) in enumerate([("push", col["push_in"]), ("pull", col["pull_out"]), ("pan", col["pan"]),
                                  ("tilt", col["tilt"]), ("static", col["static"]), ("parallax", col["parallax_2_5d"])]):
        cv2.rectangle(img, (10 + k * 90, 4), (22 + k * 90, 14), c, -1)
        cv2.putText(img, lab, (26 + k * 90, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (30, 30, 30), 1, cv2.LINE_AA)
    for lab, y in (("shake", 80), ("punch", 95), ("whip", 110), ("focus", 125)):
        cv2.putText(img, lab, (W - 60, y + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (30, 30, 30), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), img)


# ================================================================ main measurement
def load_sources(path, t0=0.0):
    """placed source clips of OUR build: [{start, dur, src, media_start}] (times on the render's timeline) from a JSON list
    ({"clips": [...]} also works) or from a HyperFrames index.html (every <video> with data-start / data-duration /
    data-media-start; src relative to the html). Used to subtract each clip's own motion from the camera we add."""
    import re
    import html as _html
    p = Path(path)
    out = []
    if p.suffix.lower() in (".html", ".htm"):
        txt = p.read_text(encoding="utf-8")
        for m in re.finditer(r"<video\b[^>]*>", txt):
            tag = m.group(0)
            at = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
            if "src" not in at or "data-start" not in at:
                continue
            src = (p.parent / _html.unescape(at["src"])).resolve()
            out.append({"start": float(at["data-start"]), "dur": float(at.get("data-duration", 0) or 0),
                        "src": str(src), "media_start": float(at.get("data-media-start", 0) or 0),
                        "id": at.get("id")})
    else:
        d = json.loads(p.read_text(encoding="utf-8"))
        items = d.get("clips", d.get("sources", [])) if isinstance(d, dict) else d
        for it in items:
            src = Path(it["src"])
            if not src.is_absolute():
                src = (p.parent / src).resolve()
            out.append({"start": float(it["start"]), "dur": float(it.get("dur", it.get("duration", 0))),
                        "src": str(src), "media_start": float(it.get("media_start", 0)), "id": it.get("id")})
    for c in out:
        c["start"] -= t0
    return [c for c in out if Path(c["src"]).exists()]


def source_for(sources, s0, s1):
    """the placed clip that covers most of the shot s0..s1 (s, from the measured window start)"""
    best, cov = None, 0.0
    for c in sources or []:
        ov = min(s1, c["start"] + c["dur"]) - max(s0, c["start"])
        if ov > cov:
            best, cov = c, ov
    return best if best is not None and cov >= 0.6 * (s1 - s0) else None


def source_frames(clip, t_abs0, n, fps, w):
    """the source clip's frames that the shot shows (grey, w px wide, the clip's own aspect).
    t_abs0: render time (s, from the window start) of the shot's first measured frame."""
    m0 = clip["media_start"] + (t_abs0 - clip["start"])
    VW, VH, _, _ = probe(clip["src"])
    if not VW:
        return None
    sh = max(2, int(round(VH * w / VW / 2)) * 2)
    fr = list(decode(clip["src"], max(0.0, m0), max(0.0, m0) + (n + 1) / fps, fps, w, sh))[:n]
    return fr if len(fr) >= n else None


def placement_path(src, ren, w, step=2):
    """the camera WE add on a placed clip: for each frame, the similarity that maps the source frame onto the render
    frame (ORB + RANSAC; text or cards over the render do not move it), relative to the first frame. Frames where no
    fit holds are interpolated. -> (Ts, share of frames fitted) or (None, 0)"""
    n = min(len(src), len(ren))
    idx = list(range(0, n, step)) + ([n - 1] if (n - 1) % step else [])
    got = {}
    for i in idx:
        r = pair_similarity(src[i], ren[i], thr=3.0)
        if r is not None and r[1] >= 25:
            got[i] = r[0]
    if len(got) < max(3, 0.5 * len(idx)):
        return None, len(got) / max(1, len(idx))
    keys = sorted(got)
    # parameters (log scale, angle, tx, ty) interpolated over every frame
    par = np.array([[math.log(math.hypot(got[k][0, 0], got[k][1, 0])), math.atan2(got[k][1, 0], got[k][0, 0]),
                     got[k][0, 2], got[k][1, 2]] for k in keys])
    full = np.stack([np.interp(np.arange(n), keys, par[:, j]) for j in range(4)], 1)
    Ms = []
    for ls, an, tx, ty in full:
        sc = math.exp(ls)
        Ms.append(np.array([[sc * math.cos(an), -sc * math.sin(an), tx], [sc * math.sin(an), sc * math.cos(an), ty], [0, 0, 1]]))
    M0inv = np.linalg.inv(Ms[0])
    return [M @ M0inv for M in Ms], len(got) / len(idx)


def boundaries_from_changes(det, fps):
    """shot frame ranges from shot_changes.detect: [(f0, f1_exclusive, kind_in, kind_out, trim_in, trim_out)] and the
    boundary records (every candidate, changes and not-changes)"""
    q = fps / float(det["fps"])                   # detection frames -> measuring frames
    n = int(round(det["frames"] * q))
    bounds = [{"t": 0.0, "kind": "start"}]
    cuts = []
    for c in det["changes"]:
        bounds.append({"t": c["t"], "kind": c["kind"], "change": c["change"], "span_s": c["span_s"],
                       "info": {k: v for k, v in (c.get("info") or {}).items() if not k.startswith("_")}})
        if c["change"]:
            s0, s1 = int(round(c["span"][0] * q)), int(round(c["span"][1] * q))
            if s0 == s1 or c["kind"] in ("cut", "reframe", "flash_cut"):
                f_ = int(round(c["frame"] * q))
                cuts.append((f_, f_, c["kind"]))
            else:                       # a dissolve or a whip cut: the frames in between belong to no shot
                s1 = min(s1, s0 + int(1.5 * fps))
                cuts.append((s0, s1 + 1, c["kind"]))
    ranges, f0, k_in = [], 0, "start"
    for a_, b_, kind in sorted(cuts):
        if a_ - f0 >= 2:
            t_out = 1 if kind == "reframe" else 2
            t_in = 1 if k_in == "reframe" else 2
            if a_ != b_ or k_in in ("dissolve", "whip_cut", "flash_cut"):
                t_in = 1 if k_in != "start" and ranges and ranges[-1][1] != f0 else t_in
            ranges.append((f0, a_, k_in, kind, t_in if k_in != "start" else 0, t_out if a_ == b_ else 0))
        f0, k_in = b_, kind
    if n - f0 >= 2:
        ranges.append((f0, n, k_in, "end", 2 if k_in != "start" else 0, 1))
    return ranges, bounds


def measure(a):
    VW, VH, sfps, vdur = probe(a.video)
    fps = a.fps or min(60.0, round(sfps, 3))
    w = a.width
    h = max(2, int(round(VH * w / VW / 2)) * 2)
    t0 = a.t0 if a.t0 is not None else 0.0
    t1 = a.t1 if a.t1 is not None else vdur
    out = Path(a.out)
    (out / "strips").mkdir(parents=True, exist_ok=True)
    for old_strip in (out / "strips").glob("*.jpg"):
        old_strip.unlink()
    print(f"{a.video}: {VW}x{VH} {sfps:.2f} fps, measuring {t0:.2f}-{t1:.2f} s at {fps:g} fps, {w} px")
    extra = []
    if getattr(a, "analysis", None):
        an = json.loads(Path(a.analysis).read_text(encoding="utf-8"))
        extra = [s["start"] for s in an.get("shots", [])[1:] if t0 < s["start"] < t1]
    # the same detection as analyze.py and match_diff.py (default fps and width): the same cuts per minute
    det = None
    if getattr(a, "changes", None):
        det = json.loads(Path(a.changes).read_text(encoding="utf-8"))
        if abs((det.get("from") or 0) - t0) > 0.02 or abs((det.get("to") or vdur) - t1) > 0.05:
            print(f"  {a.changes} covers {det.get('from')}-{det.get('to')} s, not {t0:.2f}-{t1:.2f}: detecting again")
            det = None
    if det is None:
        det = detect_changes(a.video, t0, t1, extra_times=extra)
    (out / "changes.json").write_text(json.dumps(det, indent=1), encoding="utf-8")
    ranges, boundaries = boundaries_from_changes(det, fps)
    sources = load_sources(a.sources, t0) if getattr(a, "sources", None) else []
    at, rms = audio_rms(a.video, t0, t1)
    hits = audio_hits(at, rms)
    words, approx = ([], False)
    if a.words:
        words, approx = load_words(a.words, a.words_offset + t0, 0.0, t1 - t0)
    shots, strips = [], []

    def close_shot(frames_, f0_, kind_in, kind_out, trim_in, trim_out):
        src = None
        if sources:
            clip = source_for(sources, f0_ / fps, (f0_ + len(frames_)) / fps)
            if clip is not None:
                a0 = min(trim_in, len(frames_))
                n_m = max(0, len(frames_) - a0 - trim_out)
                if n_m >= 8:
                    sf = source_frames(clip, (f0_ + a0) / fps, n_m, fps, w)
                    if sf is not None:
                        src = {"clip": clip, "frames": sf}
        rec, pf = measure_shot(frames_, f0_, fps, w, h, kind_in, kind_out, trim_in, trim_out, source=src)
        rec["shot"] = len(shots) + 1
        shots.append(rec)
        if pf is not None and not a.no_strips:
            items = [(e["t"], e["end"], f"shot {rec['shot']} {e['type']} " + ", ".join(
                f"{k} {e[k]}" for k in ("amp_px", "freq_hz", "decay_s", "total_pct", "dir", "dur_s", "dist") if e.get(k) is not None))
                for e in rec["events"]]
            m = rec["main"]
            if m["type"] not in ("static", "n/a"):
                items.append((rec["start"], rec["end"], f"shot {rec['shot']} {m['type']} {m.get('dir') or ''} rate {m.get('rate_main')} "
                              f"zoom {m.get('zoom_total_pct')}% x {m.get('pan_x_pct')}% {m['easing']['mode']}"))
            for o in rec["overlays"]:
                items.append((rec["start"], min(rec["end"], rec["start"] + 1.0), f"shot {rec['shot']} {o['type']} {o['amp_px']} px {o['freq_hz']} Hz"))
            for k_, (e0, e1, lab) in enumerate(items):
                p = out / "strips" / f"s{rec['shot']:03d}_{k_}.jpg"
                cv2.imwrite(str(p), strip_image(pf, e0, e1, lab, fps), [cv2.IMWRITE_JPEG_QUALITY, 80])
                strips.append(str(p))

    max_len = int(15 * fps)            # a very long shot is measured in 15 s pieces (memory)
    ri, cur, cur_f0 = 0, [], None
    for fi, g in enumerate(decode(a.video, t0, t1, fps, w, h)):
        while ri < len(ranges) and fi >= ranges[ri][1]:
            ri += 1
        if ri >= len(ranges):
            break
        f0_, f1_, k_in, k_out, tr_in, tr_out = ranges[ri]
        if fi < f0_:
            continue
        if cur_f0 is None:
            cur_f0 = fi
        cur.append(g)
        if fi == f1_ - 1:
            close_shot(cur, cur_f0, k_in if cur_f0 == f0_ else "split", k_out, tr_in if cur_f0 == f0_ else 0, tr_out)
            cur, cur_f0 = [], None
        elif len(cur) >= max_len and f1_ - 1 - fi > int(2 * fps):
            boundaries.append({"t": r3((fi + 1) / fps), "kind": "split", "change": False})
            close_shot(cur, cur_f0, k_in if cur_f0 == f0_ else "split", "split", tr_in if cur_f0 == f0_ else 0, 0)
            cur, cur_f0 = [], None
    if cur:
        f0_, f1_, k_in, k_out, tr_in, tr_out = ranges[min(ri, len(ranges) - 1)]
        close_shot(cur, cur_f0, k_in if cur_f0 == f0_ else "split", k_out, tr_in if cur_f0 == f0_ else 0, 1)
    boundaries.sort(key=lambda b: b["t"])
    # reframes are punch-ins too (a cut to a tighter framing of the same picture)
    for b in boundaries:
        if b["kind"] == "reframe":
            s_ = (b.get("info") or {}).get("scale", 1.0)
            for s in shots:
                if abs(s["start"] - b["t"]) < 0.04:
                    s["events"].insert(0, {"type": "punch_in" if s_ > 1 else "punch_out", "t": b["t"], "end": b["t"],
                                           "total_pct": r3((s_ - 1) * 100), "dur_s": 0.0, "kind": "cut"})
    attach_triggers(shots, boundaries, hits, words, at, rms)
    doc = {"video": str(a.video), "from": t0, "to": t1, "duration": r3(t1 - t0), "fps": fps, "source_fps": sfps,
           "size": [VW, VH], "analysis_width": w, "units": {"px": "px of a 1920-wide frame", "pan": "% of the frame width"},
           "boundaries": boundaries, "pace": det["pace"], "sound_hits": [[r3(x), r3(y)] for x, y in hits],
           "words_count": len(words), "words_approx": approx, "shots": shots,
           "sources": [{k: c[k] for k in ("start", "dur", "src", "media_start")} for c in sources] or None}
    doc["summary"] = summarize([doc])
    (out / "camera_moves.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    (out / "camera.md").write_text(markdown(doc["summary"]), encoding="utf-8")
    timeline_png(shots, out / "timeline.png", 0.0, t1 - t0)
    for s in shots:
        m = s["main"]
        ev = "; ".join(f"{e['type']}@{e['t']:.2f}" + (f"({e.get('trigger', {}).get('kind')})" if e.get("trigger") else "")
                       for e in s["events"])
        ov = "; ".join(f"{o['type']} {o['amp_px']}px" for o in s["overlays"])
        srcm = s.get("source_motion")
        print(f"shot {s['shot']:3d} {s['start']:7.2f}-{s['end']:7.2f} [{s['boundary_in']}] {m['type']:15s} "
              f"{m.get('dir') or '':6s} rate {m.get('rate_main')} {m.get('easing', {}).get('mode', '')} "
              f"{('| ' + ov) if ov else ''} {('| ' + ev) if ev else ''}"
              + (f" | clip's own motion taken out: zoom {srcm['zoom_total_pct']} %, x {srcm['pan_x_pct']} %" if srcm else ""))
    print("\n".join(doc["summary"].get("rules", [])))
    print(f"-> {out / 'camera_moves.json'}, {out / 'camera.md'}, {out / 'timeline.png'}, {len(strips)} strips in {out / 'strips'}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "summary":
        ap = argparse.ArgumentParser(prog="camera_moves.py summary")
        ap.add_argument("cmd")
        ap.add_argument("files", nargs="+")
        ap.add_argument("--out", required=True)
        ap.add_argument("--md")
        a = ap.parse_args()
        docs = [json.loads(Path(f).read_text(encoding="utf-8")) for f in a.files]
        S = summarize(docs)
        Path(a.out).write_text(json.dumps(S, indent=1), encoding="utf-8")
        if a.md:
            Path(a.md).write_text(markdown(S), encoding="utf-8")
        print("\n".join(S.get("rules", [])))
        print(f"-> {a.out}")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        ap = argparse.ArgumentParser(prog="camera_moves.py compare")
        ap.add_argument("cmd")
        ap.add_argument("reference")
        ap.add_argument("ours")
        ap.add_argument("--json")
        a = ap.parse_args()
        rows = compare_rows(load_summary(a.reference), load_summary(a.ours))
        print_rows(rows)
        if a.json:
            Path(a.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "plan":
        ap = argparse.ArgumentParser(prog="camera_moves.py plan")
        ap.add_argument("cmd")
        ap.add_argument("plan")
        ap.add_argument("--style", required=True)
        ap.add_argument("--out", required=True)
        ap.add_argument("--seed", type=int, default=7)
        a = ap.parse_args()
        plan(a.plan, a.style, a.out, a.seed)
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--analysis", help="analysis.json from analyze.py: its cuts are re-checked here")
    ap.add_argument("--from", dest="t0", type=float)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--words", help="transcript / words / subtitle JSON for the word triggers")
    ap.add_argument("--words-offset", type=float, default=0.0,
                    help="seconds to subtract from the word times (a window cut from a longer video)")
    ap.add_argument("--fps", type=float, help="analysis frame rate (default: the source's, up to 60)")
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--no-strips", action="store_true")
    ap.add_argument("--changes", help="reuse a changes.json (shot_changes.py, or analyze.py's) of the same window")
    ap.add_argument("--sources", help="OUR build only: the placed stock clips (a HyperFrames index.html, or a JSON list "
                    "[{start, dur, src, media_start}] in render time). Each clip's own motion is measured and subtracted, "
                    "so the moves scored are the camera we add")
    a = ap.parse_args()
    try:                                   # heavy work: keep the computer usable
        import psutil
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 19)
    except Exception:
        pass
    measure(a)


if __name__ == "__main__":
    main()
