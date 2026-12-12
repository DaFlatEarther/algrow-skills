#!/usr/bin/env python3
"""
Measure the camera move of a shot frame by frame: zoom, pan, tilt and roll curves, speed, and the easing.

    python analyze.py path VIDEO --from 12.0 --to 17.5 --out DIR [--ignore-centre 0.35] [--width 480]
    python analyze.py path VIDEO --analysis DIR/analysis.json --out DIR [--shots 3,5,9] [--min-dur 1.0]

Between consecutive frames (480 px wide, grey) a similarity transform (scale, rotation, shift) is estimated with
ORB features + RANSAC (cv2.estimateAffinePartial2D); RANSAC keeps the background and drops moving subjects.
--ignore-centre 0.35 also leaves the middle 35 % of the frame out (a subject filling the centre). Flat pictures
(maps, drawings, gradients) with too few features fall back to direct intensity alignment (similarity, Gauss-Newton,
coarse to fine), started from phase correlation (log-polar for zoom and roll, then the shift). Each frame is matched against a keyframe, not only the previous frame, so slow moves do not
drift; the keyframe is renewed when the overlap gets small.

Per shot (JSON + curves):
  zoom      content scale vs the first frame (1.12 = the camera zoomed in 12 %)
  x, y      where the centre of the view has moved, in frame-0 coordinates, as a fraction of the frame width
            (x + = the camera pans right / content slides left; y + = the camera tilts down)
  rotation  content rotation in degrees (+ = clockwise on screen)
  totals, mean and peak speed (% per second), the dominant move, constant speed or eased (fitted with
  analyze.py easing on the dominant axis), whether the move is already running on the first frame (the cut was made
  inside a continuous move) or still running on the last, and a quality block (feature inliers, frames on the
  fallback, lost frames, alignment check).

Writes into DIR: camera.json, curves.png (one panel per shot: zoom red, x blue, y green, rotation grey),
check/shot_XXX.jpg (first frame, last frame, |last - first moved by the measured transform|: a dark third
picture = the measured move is right; view it).

Limits: a 3D camera move (orbit, dolly with parallax) is not a similarity transform; the result follows the
dominant plane (usually the background) and quality.parallax says so. A cut inside --from/--to shows as lost
frames. Needs ffmpeg/ffprobe, numpy, opencv-python.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from easing import fit_curve  # noqa: E402

ORB = cv2.ORB_create(1500, scaleFactor=1.2, nlevels=8, edgeThreshold=15, fastThreshold=10)
BF = cv2.BFMatcher(cv2.NORM_HAMMING)


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:300]}")
    d = json.loads(r.stdout)
    s = d["streams"][0]
    num, den = (s.get("avg_frame_rate") or s.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return int(s["width"]), int(s["height"]), fps, float(d.get("format", {}).get("duration") or 0)


def frames_between(path, start, end, w, h):
    """yield grey frames (uint8 h x w) from start to end seconds"""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, start):.4f}", "-i", str(path), "-t", f"{end - start:.4f}",
           "-an", "-vf", f"scale={w}:{h}", "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = w * h
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w)
    proc.stdout.close()
    proc.wait()


# ---------------------------------------------------------------- frame-to-frame estimators
def to3(M):
    return np.vstack([M, [0, 0, 1]])


def features(img, mask):
    kp, des = ORB.detectAndCompute(img, mask)
    return kp, des


def orb_similarity(fa, fb):
    """similarity mapping points of frame a to frame b, from ORB matches + RANSAC. Returns (M 3x3, info) or None"""
    ka, da = fa
    kb, db = fb
    if da is None or db is None or len(ka) < 20 or len(kb) < 20:
        return None
    pairs = BF.knnMatch(da, db, k=2)
    good = [m[0] for m in pairs if len(m) == 2 and m[0].distance < 0.8 * m[1].distance]
    if len(good) < 20:
        return None
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0,
                                         maxIters=3000, confidence=0.995, refineIters=10)
    if M is None or inl is None:
        return None
    inl = inl.ravel().astype(bool)
    n = int(inl.sum())
    if n < 20 or n / len(good) < 0.3:
        return None
    proj = src[inl] @ M[:, :2].T + M[:, 2]
    resid = float(np.median(np.linalg.norm(proj - dst[inl], axis=1)))
    return to3(M), {"inliers": n, "ratio": round(n / len(good), 3), "resid_px": round(resid, 3)}


_HANN = {}


def _hann(shape):
    if shape not in _HANN:
        _HANN[shape] = cv2.createHanningWindow((shape[1], shape[0]), cv2.CV_32F)
    return _HANN[shape]


def _logpolar_mag(img):
    f = img.astype(np.float32)
    f = (f - f.mean()) * _hann(f.shape)
    F = np.fft.fftshift(np.abs(np.fft.fft2(f)))
    h, w = F.shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((yy - h / 2) / h, (xx - w / 2) / w)
    F = np.log1p(F) * (1 - np.cos(np.clip(r * 2, 0, 1) * math.pi)) / 2      # damp the lowest frequencies
    rad = min(h, w) / 2
    lp = cv2.warpPolar(F.astype(np.float32), (256, 360), (w / 2, h / 2), rad,
                       cv2.WARP_POLAR_LOG + cv2.INTER_LINEAR)
    return lp, rad


def phase_similarity(a, b):
    """Fourier-Mellin: scale and rotation from the log-polar magnitude spectra, then the shift by phase
    correlation. Mapping a -> b as 3x3, with the correlation response as confidence."""
    h, w = a.shape
    la, rad = _logpolar_mag(a)
    lb, _ = _logpolar_mag(b)
    (sx, sy), resp1 = cv2.phaseCorrelate(la, lb)
    scale = math.exp(sx * math.log(rad) / la.shape[1])
    ang = sy * 360.0 / la.shape[0]
    if ang > 180:
        ang -= 360
    # the spectrum is symmetric: only small rotations are trusted
    if abs(ang) > 30 or not (0.7 < scale < 1.4) or resp1 < 0.03:
        scale, ang = 1.0, 0.0
    # undo scale / rotation on b, then measure the shift
    R = cv2.getRotationMatrix2D((w / 2, h / 2), -ang, 1 / scale)
    bu = cv2.warpAffine(b, R, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    hn = _hann((h, w))
    (dx, dy), resp = cv2.phaseCorrelate(a.astype(np.float32) * hn, bu.astype(np.float32) * hn)
    # a -> b: scale/rotate about the centre, then shift (expressed in b's frame)
    S = cv2.getRotationMatrix2D((w / 2, h / 2), ang, scale)
    T = to3(S)
    T[0, 2] += dx * scale * math.cos(math.radians(ang)) + dy * scale * math.sin(math.radians(ang))
    T[1, 2] += -dx * scale * math.sin(math.radians(ang)) + dy * scale * math.cos(math.radians(ang))
    return T, {"response": round(float(resp), 3)}


def _tr(x, y):
    return np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], float)


def direct_similarity(a, b, init, mask=None, levels=3, iters=30):
    """Direct (intensity) alignment of b onto a with a 4-parameter similarity, Gauss-Newton, coarse to fine.
    For flat pictures where features are few. init: 3x3 guess (a -> b). Returns (M 3x3, correlation) or (None, 0)."""
    H0, W0 = a.shape
    c0 = np.array([W0 / 2, H0 / 2])
    Mc = _tr(-c0[0], -c0[1]) @ init @ _tr(c0[0], c0[1])           # in coordinates centred on the frame
    A, B, tx, ty = Mc[0, 0], Mc[1, 0], Mc[0, 2], Mc[1, 2]
    pa, pb, pm = [a.astype(np.float32)], [b.astype(np.float32)], [None if mask is None else mask.astype(np.float32)]
    for _ in range(levels - 1):
        pa.append(cv2.pyrDown(pa[-1]))
        pb.append(cv2.pyrDown(pb[-1]))
        pm.append(None if pm[-1] is None else cv2.resize(pm[-1], (pa[-1].shape[1], pa[-1].shape[0])))
    ncc = 0.0
    for lv in range(levels - 1, -1, -1):
        f = 0.5 ** lv
        ai, bi = pa[lv], pb[lv]
        h, w = ai.shape
        cx, cy = c0[0] * f, c0[1] * f
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        xs -= cx
        ys -= cy
        gax = cv2.Sobel(ai, cv2.CV_32F, 1, 0, ksize=3) / 8
        gay = cv2.Sobel(ai, cv2.CV_32F, 0, 1, ksize=3) / 8
        border = np.zeros((h, w), bool)
        border[3:-3, 3:-3] = True
        if pm[lv] is not None:
            border &= pm[lv] > 0.5
        for _ in range(iters):
            mx = (A * xs - B * ys + tx * f + cx).astype(np.float32)
            my = (B * xs + A * ys + ty * f + cy).astype(np.float32)
            bw = cv2.remap(bi, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            valid = border & (mx >= 1) & (mx < w - 2) & (my >= 1) & (my < h - 2)
            if valid.sum() < 0.2 * h * w:
                return None, 0.0
            gx = (gax + cv2.Sobel(bw, cv2.CV_32F, 1, 0, ksize=3) / 8)[valid] / 2
            gy = (gay + cv2.Sobel(bw, cv2.CV_32F, 0, 1, ksize=3) / 8)[valid] / 2
            av, bv = ai[valid], bw[valid]
            r = (bv - bv.mean()) - (av - av.mean())                   # brightness offsets do not count
            x, y = xs[valid], ys[valid]
            J = np.stack([gx * x + gy * y, -gx * y + gy * x, gx * f, gy * f], 1).astype(np.float64)
            JtJ = J.T @ J
            if not np.all(np.isfinite(JtJ)) or np.linalg.cond(JtJ) > 1e12:
                return None, 0.0
            d = -np.linalg.solve(JtJ, J.T @ r.astype(np.float64))
            A, B, tx, ty = A + d[0], B + d[1], tx + d[2], ty + d[3]
            if abs(d[0]) < 1e-6 and abs(d[1]) < 1e-6 and abs(d[2]) < 0.01 and abs(d[3]) < 0.01:
                break
        if lv == 0:
            am, bm = av - av.mean(), bv - bv.mean()
            ncc = float((am * bm).sum() / max(math.sqrt(float((am * am).sum() * (bm * bm).sum())), 1e-9))
    Mc = np.array([[A, -B, tx], [B, A, ty], [0, 0, 1]], float)
    M = _tr(c0[0], c0[1]) @ Mc @ _tr(-c0[0], -c0[1])
    dd = M @ np.linalg.inv(init)
    ds = math.sqrt(abs(np.linalg.det(dd[:2, :2])))
    if not np.all(np.isfinite(M)) or abs(math.log(max(ds, 1e-6))) > 0.08 or math.hypot(dd[0, 2], dd[1, 2]) > 0.25 * W0:
        return None, 0.0
    return M, ncc


# ---------------------------------------------------------------- one shot
def track_shot(frames, mask, w):
    """frames: list of grey arrays. Returns per-frame list of 3x3 (frame 0 -> frame i) and per-frame info.
    Each frame is matched to a keyframe (ORB + RANSAC); when ORB fails, direct intensity alignment (similarity, Gauss-Newton) against the same
    keyframe, started from the previous frame's transform, with phase correlation (Fourier-Mellin) as the
    starting guess after a keyframe change."""
    n = len(frames)
    Ts = [np.eye(3)]
    infos = [{"method": "ref"}]
    ref_i = 0
    ref_feat = features(frames[0], mask)
    ref_n = None
    small = [cv2.GaussianBlur(f, (0, 0), 1.2) for f in frames]
    emask = None if mask is None else (mask > 0).astype(np.uint8)
    for i in range(1, n):
        cur_feat = features(frames[i], mask)
        r = orb_similarity(ref_feat, cur_feat)
        method = "orb"
        if r is None and ref_i != i - 1:                    # renew the keyframe and try again
            ref_i, ref_feat, ref_n = i - 1, features(frames[i - 1], mask), None
            r = orb_similarity(ref_feat, cur_feat)
        if r is None:
            init = Ts[i - 1] @ np.linalg.inv(Ts[ref_i])      # the motion so far relative to the keyframe
            M, cc = direct_similarity(small[ref_i], small[i], init, emask)
            inf = {"ncc": round(cc, 4)}
            method = "direct"
            if M is None or cc < 0.9:
                ref_i, ref_feat, ref_n = i - 1, features(frames[i - 1], mask), None
                P, pinf = phase_similarity(frames[i - 1], frames[i])
                M, cc = direct_similarity(small[i - 1], small[i], P, emask)
                inf = {"ncc": round(cc, 4), **pinf}
                if M is None or cc < 0.8:
                    if pinf["response"] >= 0.05:
                        M, method = P, "phase"
                    else:
                        M, method = np.eye(3), "lost"
        else:
            M, inf = r
            if inf["inliers"] < 100:              # few features (a map, a drawing): polish with direct alignment
                M2, cc = direct_similarity(small[ref_i], small[i], M, emask)
                if M2 is not None and cc >= 0.97:
                    M, inf = M2, {**inf, "ncc": round(cc, 4), "polished": True}
        T = M @ Ts[ref_i]
        Ts.append(T)
        infos.append({"method": method, **inf})
        sc = math.sqrt(abs(np.linalg.det(M[:2, :2])))
        far = abs(math.log(max(sc, 1e-6))) > 0.12 or math.hypot(M[0, 2], M[1, 2]) > 0.15 * w
        if method == "orb":
            if ref_n is None:
                ref_n = inf["inliers"]
            if inf["inliers"] < 0.5 * ref_n or far:
                ref_i, ref_feat, ref_n = i, cur_feat, None
        elif method == "direct":
            if far or inf["ncc"] < 0.95:
                ref_i, ref_feat, ref_n = i, cur_feat, None
        else:
            ref_i, ref_feat, ref_n = i, cur_feat, None
    return Ts, infos


def bars_mask(first, last, mask=None):
    """leave black letterbox / pillarbox bars (dark, flat, in both the first and last frame) out of the features"""
    h, w = first.shape
    m = np.full((h, w), 255, np.uint8) if mask is None else mask.copy()
    both = np.minimum(first, last).astype(np.float32), np.maximum(first, last).astype(np.float32)
    dark_rows = (both[1].mean(axis=1) < 24) & (both[1].std(axis=1) < 6)
    dark_cols = (both[1].mean(axis=0) < 24) & (both[1].std(axis=0) < 6)
    for flags, axis in ((dark_rows, 0), (dark_cols, 1)):
        n = len(flags)
        top = int(np.argmin(flags)) if not flags.all() else n
        bot = int(np.argmin(flags[::-1])) if not flags.all() else n
        if 0 < top < n // 3:
            (m.__setitem__((slice(0, top + 6), slice(None)), 0) if axis == 0 else
             m.__setitem__((slice(None), slice(0, top + 6)), 0))
        if 0 < bot < n // 3:
            (m.__setitem__((slice(n - bot - 6, n), slice(None)), 0) if axis == 0 else
             m.__setitem__((slice(None), slice(n - bot - 6, n)), 0))
    return None if mask is None and m.min() == 255 else m


def find_cuts(frames):
    """indices i where frame i starts a new shot: a one-frame jump of the coarse picture (64 px wide), much larger
    than the change of the frames around it (camera motion spreads its change over many frames)"""
    if len(frames) < 4:
        return []
    sm = [cv2.resize(f, (64, max(2, int(64 * f.shape[0] / f.shape[1]))), interpolation=cv2.INTER_AREA).astype(np.int16)
          for f in frames]
    d = np.array([0.0] + [float(np.abs(sm[i] - sm[i - 1]).mean()) for i in range(1, len(sm))])
    cuts = []
    for i in range(1, len(d)):
        nb = np.concatenate([d[max(1, i - 5):max(1, i - 1)], d[i + 2:i + 6]])
        med = float(np.median(nb)) if len(nb) else 0.0
        side = max(d[i - 1] if i > 1 else 0.0, d[i + 1] if i + 1 < len(d) else 0.0)
        if d[i] >= 8 and d[i] > 4 * max(med, 0.5) and d[i] > 2 * side:
            if not cuts or i - cuts[-1] >= 4:
                cuts.append(i)
        elif i + 1 < len(d) and d[i] >= 8 and d[i + 1] >= 8 and i not in cuts and (not cuts or i - cuts[-1] >= 4):
            # a cut through one blended frame: two jumps in a row, both far above the frames around them
            out = np.concatenate([d[max(1, i - 5):max(1, i - 1)], d[i + 3:i + 7]])
            om = float(np.median(out)) if len(out) else 0.0
            if min(d[i], d[i + 1]) > 4 * max(om, 0.5):
                cuts += [i, i + 1]          # frame i (the blend) becomes a 1-frame piece that is skipped
    return cuts


def curves_from(Ts, w, h):
    c = np.array([w / 2, h / 2, 1.0])
    zoom, xs, ys, rot = [], [], [], []
    for T in Ts:
        A = T[:2, :2]
        zoom.append(math.sqrt(abs(np.linalg.det(A))))
        rot.append(math.degrees(math.atan2(T[1, 0], T[0, 0])))
        p0 = np.linalg.solve(T, c)
        xs.append((p0[0] - c[0]) / w)
        ys.append((p0[1] - c[1]) / w)
    return np.array(zoom), np.array(xs), np.array(ys), np.array(rot)


def smooth(v, k=5):
    """5-frame median (drops one-frame glitches) then a 5-frame mean"""
    if len(v) < k:
        return v
    pad = k // 2
    vp = np.concatenate([np.full(pad, v[0]), v, np.full(pad, v[-1])])
    v = np.median(np.lib.stride_tricks.sliding_window_view(vp, k), axis=1)
    pad = k // 2
    vp = np.concatenate([np.full(pad, v[0]), v, np.full(pad, v[-1])])
    return np.convolve(vp, np.ones(k) / k, mode="valid")


def describe(zoom, xs, ys, rot, fps, first_frame, infos):
    n = len(zoom)
    dur = (n - 1) / fps
    lz = np.log(zoom)
    axes = {   # value curve, how much of the picture it moves (in frame widths), unit for the report
        "zoom": (lz, 0.5 * np.abs(lz)), "x": (xs, np.abs(xs)), "y": (ys, np.abs(ys)),
        "rotation": (np.radians(rot), 0.5 * np.abs(np.radians(rot)))}
    reach = {k: float(np.max(v[1])) for k, v in axes.items()}
    dom = max(reach, key=reach.get)
    out = {"frames": n, "duration_s": round(dur, 3),
           "zoom_total_pct": round((zoom[-1] - 1) * 100, 2), "pan_x_pct": round(xs[-1] * 100, 2),
           "pan_y_pct": round(ys[-1] * 100, 2), "rotation_deg": round(float(rot[-1]), 2)}
    if dur > 0:
        out["mean_speed"] = {"zoom_pct_s": round(float(lz[-1]) / dur * 100, 3),
                             "x_pct_s": round(float(xs[-1]) / dur * 100, 3),
                             "y_pct_s": round(float(ys[-1]) / dur * 100, 3),
                             "rotation_deg_s": round(float(rot[-1]) / dur, 3)}
    if n >= 3:
        out["peak_speed"] = {"zoom_pct_s": round(float(np.max(np.abs(smooth(np.diff(lz))))) * fps * 100, 3),
                             "x_pct_s": round(float(np.max(np.abs(smooth(np.diff(xs))))) * fps * 100, 3),
                             "y_pct_s": round(float(np.max(np.abs(smooth(np.diff(ys))))) * fps * 100, 3),
                             "rotation_deg_s": round(float(np.max(np.abs(smooth(np.diff(rot))))) * fps, 3)}
    # a component is named when it is over its floor and at least 30 % of the dominant one (in picture motion)
    end = {"zoom": 0.5 * abs(float(lz[-1])), "x": abs(float(xs[-1])), "y": abs(float(ys[-1])),
           "rotation": 0.5 * abs(math.radians(float(rot[-1])))}
    big = max(end.values())
    parts = []
    if abs(zoom[-1] - 1) >= 0.01 and end["zoom"] >= 0.3 * big:
        parts.append("zoom_in" if lz[-1] > 0 else "zoom_out")
    if abs(xs[-1]) >= 0.01 and end["x"] >= 0.3 * big:
        parts.append("pan_right" if xs[-1] > 0 else "pan_left")
    if abs(ys[-1]) >= 0.01 and end["y"] >= 0.3 * big:
        parts.append("tilt_down" if ys[-1] > 0 else "tilt_up")
    if abs(rot[-1]) >= 0.5 and end["rotation"] >= 0.3 * big:
        parts.append("rotate_cw" if rot[-1] > 0 else "rotate_ccw")
    if not parts and max(reach.values()) >= 0.01:
        parts.append("moves_and_returns")
    out["move"] = " + ".join(parts) if parts else "static"
    out["dominant"] = dom if parts else None
    if not parts or n < 6:
        return out
    v = axes[dom][0]
    sp = np.abs(smooth(np.diff(v)))
    peak = float(sp.max())
    moving = sp > 0.15 * peak
    mid = sp[moving]
    med = float(np.median(mid)) if len(mid) else peak
    k = min(3, len(sp))
    out["starts_moving_on_first_frame"] = bool(np.mean(np.abs(np.diff(v[:k + 1]))) >= 0.5 * med)
    out["still_moving_on_last_frame"] = bool(np.mean(np.abs(np.diff(v[-k - 1:]))) >= 0.5 * med)
    idx = np.nonzero(moving)[0]
    a, b = int(idx[0]), int(idx[-1]) + 1
    core = sp[a + (b - a) // 10: b - (b - a) // 10 + 1] if b - a >= 10 else sp[a:b + 1]
    cv_speed = float(np.std(core) / max(np.mean(core), 1e-9)) if len(core) else 0.0
    fr = np.arange(n) + first_frame
    fit = fit_curve(fr, v, fps=fps)
    out["speed_variation"] = round(cv_speed, 3)
    if "best" in fit:
        best = fit["best"][0]
        lin = fit["linear_rmse"]
        constant = best["gsap"] == "none" or lin <= max(0.012, 1.25 * best["rmse"])
        out["speed_profile"] = "constant" if constant else "eased"
        out["easing"] = {"best": [{k: b[k] for k in ("gsap", "rmse", "css")} for b in fit["best"]],
                         "linear_rmse": lin, "start_frame": round(best["start"], 1), "end_frame": round(best["end"], 1),
                         "summary": fit["summary"]}
        if fit.get("spring"):
            out["easing"]["spring"] = {k: fit["spring"][k] for k in ("zeta", "stiffness", "damping", "overshoot_pct")}
        if fit.get("stepped"):
            out["easing"]["stepped"] = fit["stepped"]["label"]
    return out


def quality(infos, Ts, first, last, w, h):
    meth = [i["method"] for i in infos[1:]]
    orb = [i for i in infos[1:] if i["method"] == "orb"]
    q = {"orb_share": round(meth.count("orb") / max(1, len(meth)), 3),
         "direct_share": round(meth.count("direct") / max(1, len(meth)), 3),
         "phase_share": round(meth.count("phase") / max(1, len(meth)), 3),
         "lost_frames": meth.count("lost")}
    if orb:
        q["median_inlier_ratio"] = round(float(np.median([i["ratio"] for i in orb])), 3)
        q["median_resid_px"] = round(float(np.median([i["resid_px"] for i in orb])), 3)
        q["parallax"] = bool(q["median_resid_px"] > 0.9 or q["median_inlier_ratio"] < 0.5)
    # alignment check: the first frame moved by the measured transform should match the last frame
    T = Ts[-1]
    warped = cv2.warpAffine(first, T[:2], (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    valid = cv2.warpAffine(np.full_like(first, 255), T[:2], (w, h), flags=cv2.INTER_NEAREST) > 0
    valid = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if valid.sum() > 0.1 * w * h:
        e_meas = float(np.abs(warped.astype(np.int16) - last.astype(np.int16))[valid].mean())
        e_none = float(np.abs(first.astype(np.int16) - last.astype(np.int16))[valid].mean())
        q["check_diff_moved"] = round(e_meas, 2)
        q["check_diff_unmoved"] = round(e_none, 2)
    diff = np.abs(warped.astype(np.int16) - last.astype(np.int16)).astype(np.uint8)
    diff[~valid] = 0
    return q, np.hstack([first, last, np.clip(diff.astype(np.int16) * 3, 0, 255).astype(np.uint8)])


# ---------------------------------------------------------------- plot
def plot_shot(rec, zoom, xs, ys, rot, first_frame, w=640, h=240):
    img = np.full((h, w, 3), 250, np.uint8)
    L, R, T, B = 50, 10, 30, 26
    curves = [(np.array((zoom - 1) * 100), (40, 40, 220), "zoom %"), (xs * 100, (200, 90, 20), "x %"),
              (ys * 100, (40, 160, 40), "y %"), (rot, (130, 130, 130), "rot deg")]
    allv = np.concatenate([c[0] for c in curves])
    lo, hi = min(-1.0, float(allv.min())), max(1.0, float(allv.max()))
    pad = 0.08 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    n = len(zoom)

    def X(i):
        return int(L + i / max(n - 1, 1) * (w - L - R))

    def Y(v):
        return int(T + (hi - v) / (hi - lo) * (h - T - B))
    cv2.line(img, (L, Y(0)), (w - R, Y(0)), (170, 170, 170), 1)
    for v in (lo + pad, hi - pad):
        cv2.putText(img, f"{v:.1f}", (4, Y(v) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (80, 80, 80), 1, cv2.LINE_AA)
    for i in range(0, n, max(1, n // 8)):
        cv2.putText(img, str(first_frame + i), (X(i) - 12, h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.33, (80, 80, 80), 1,
                    cv2.LINE_AA)
    for j, (v, col, name) in enumerate(curves):
        pts = np.array([[X(i), Y(float(x))] for i, x in enumerate(v)], np.int32)
        cv2.polylines(img, [pts], False, col, 2, cv2.LINE_AA)
        cv2.putText(img, name, (L + 8 + j * 80, T + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, col, 1, cv2.LINE_AA)
    title = (f"shot {rec.get('shot', '')} f{first_frame}-{first_frame + n - 1}  {rec['move']}  zoom {rec['zoom_total_pct']}%"
             f"  x {rec['pan_x_pct']}%  y {rec['pan_y_pct']}%  {rec.get('speed_profile', '')}")
    cv2.putText(img, title[:95], (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (20, 20, 20), 1, cv2.LINE_AA)
    return img


def line_for(rec):
    s = (f"shot {rec.get('shot', '-')}: f{rec['start_frame']}-{rec['end_frame']} ({rec['duration_s']} s) {rec['move']}: "
         f"zoom {rec['zoom_total_pct']:+.1f} %, x {rec['pan_x_pct']:+.1f} %, y {rec['pan_y_pct']:+.1f} %, "
         f"rot {rec['rotation_deg']:+.1f} deg")
    if rec.get("dominant"):
        ms = rec["mean_speed"]
        key = {"zoom": "zoom_pct_s", "x": "x_pct_s", "y": "y_pct_s", "rotation": "rotation_deg_s"}[rec["dominant"]]
        s += f" | {rec['dominant']} {ms[key]:+.2f}/s mean, {rec['peak_speed'][key]:.2f}/s peak"
        if "speed_profile" in rec:
            s += (", constant speed" if rec["speed_profile"] == "constant"
                  else f", eased ({rec['easing']['best'][0]['gsap']})")
        if rec.get("starts_moving_on_first_frame"):
            s += ", moving from frame 1"
        if rec.get("still_moving_on_last_frame"):
            s += ", still moving at the end"
    q = rec.get("quality", {})
    if q.get("parallax"):
        s += " | parallax (3D move): approximate"
    if q.get("lost_frames"):
        s += f" | {q['lost_frames']} lost frames"
    return s


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--from", dest="t0", type=float)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--analysis", help="analysis.json from analyze.py: measure every shot")
    ap.add_argument("--shots", help="with --analysis: only these shot numbers, e.g. 3,5,9")
    ap.add_argument("--min-dur", type=float, default=1.0, help="with --analysis: skip shorter shots (s)")
    ap.add_argument("--trim", type=int, default=2, help="frames left out at each end of a shot (cut / dissolve)")
    ap.add_argument("--ignore-centre", type=float, default=0.0,
                    help="leave the middle of the frame out of the features (share of width / height, e.g. 0.35)")
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    VW, VH, fps, vdur = probe(a.video)
    w = a.width
    h = max(2, int(round(VH * w / VW / 2)) * 2)
    if a.analysis:
        shots = json.loads(Path(a.analysis).read_text(encoding="utf-8"))["shots"]
        want = set(int(x) for x in a.shots.split(",")) if a.shots else None
        jobs = [(s["idx"], s["start"], s["end"]) for s in shots
                if (want is None or s["idx"] in want) and s["dur"] >= a.min_dur]
    elif a.t0 is not None and a.t1 is not None:
        jobs = [(None, a.t0, a.t1)]
    else:
        sys.exit("give --from and --to, or --analysis")
    if not jobs:
        sys.exit("no shot to measure")
    out = Path(a.out)
    (out / "check").mkdir(parents=True, exist_ok=True)
    mask = None
    if a.ignore_centre > 0:
        mask = np.full((h, w), 255, np.uint8)
        cw, ch = int(w * a.ignore_centre / 2), int(h * a.ignore_centre / 2)
        mask[h // 2 - ch:h // 2 + ch, w // 2 - cw:w // 2 + cw] = 0

    # one decode pass over the whole span, frames handed to the shot they belong to
    jobs.sort(key=lambda j: j[1])
    t_start, t_end = jobs[0][1], jobs[-1][2]
    first_abs = int(math.ceil(t_start * fps - 1e-3))
    spans = []
    for sid, s, e in jobs:
        f0 = int(math.ceil(s * fps - 1e-3)) + (a.trim if sid is not None else 0)
        f1 = int(math.ceil(e * fps - 1e-3)) - 1 - (a.trim if sid is not None else 0)
        if f1 - f0 >= 3:
            spans.append((sid, f0, f1))
    buf = {}
    for k, fr in enumerate(frames_between(a.video, t_start, t_end, w, h)):
        fi = first_abs + k
        for sid, f0, f1 in spans:
            if f0 <= fi <= f1:
                buf.setdefault((sid, f0), []).append(fr.copy())
    results, panels = [], []
    pieces = []
    for sid, f0, f1 in spans:
        frs = buf.pop((sid, f0), [])
        cuts = find_cuts(frs)
        if cuts:
            print(f"shot {sid if sid is not None else '-'}: cut inside at frame(s) {[f0 + c for c in cuts]}: "
                  f"measured as separate pieces")
        bounds = [0] + cuts + [len(frs)]
        for k in range(len(bounds) - 1):
            seg = frs[bounds[k]:bounds[k + 1]]
            lab = sid if len(bounds) == 2 else f"{sid if sid is not None else ''}{'abcdefghij'[min(k, 9)]}"
            pieces.append((lab, f0 + bounds[k], seg))
    for sid, f0, frs in pieces:
        if len(frs) < 6:
            continue
        Ts, infos = track_shot(frs, bars_mask(frs[0], frs[-1], mask), w)
        zoom, xs, ys, rot = curves_from(Ts, w, h)
        rec = {"shot": sid, "start_frame": f0, "end_frame": f0 + len(frs) - 1,
               "start_s": round(f0 / fps, 3), "end_s": round((f0 + len(frs) - 1) / fps, 3)}
        rec.update(describe(zoom, xs, ys, rot, fps, f0, infos))
        q, chk = quality(infos, Ts, frs[0], frs[-1], w, h)
        rec["quality"] = q
        name = f"shot_{sid:03d}.jpg" if isinstance(sid, int) else f"shot_{sid or ''}_f{f0}.jpg"
        cv2.imwrite(str(out / "check" / name), chk, [cv2.IMWRITE_JPEG_QUALITY, 85])
        rec["check_image"] = str(out / "check" / name)
        rec["curves"] = {"frame": list(range(f0, f0 + len(frs))), "zoom": [round(float(v), 5) for v in zoom],
                         "x": [round(float(v), 5) for v in xs], "y": [round(float(v), 5) for v in ys],
                         "rotation_deg": [round(float(v), 4) for v in rot],
                         "method": [i["method"] for i in infos]}
        rec["line"] = line_for(rec)
        print(rec["line"])
        results.append(rec)
        panels.append(plot_shot(rec, zoom, xs, ys, rot, f0))
    if not results:
        sys.exit("no frames decoded")
    plots = []
    for k in range(0, len(panels), 20):
        p = out / (f"curves_{k // 20 + 1:02d}.png" if len(panels) > 20 else "curves.png")
        cv2.imwrite(str(p), np.vstack(panels[k:k + 20]))
        plots.append(str(p))
    moves = {}
    for r in results:
        moves[r["move"]] = moves.get(r["move"], 0) + 1
    summary = {"shots": len(results), "moves": moves,
               "constant_share": round(float(np.mean([r.get("speed_profile") == "constant" for r in results
                                                if r.get("speed_profile")])), 3)
               if any(r.get("speed_profile") for r in results) else None,
               "moving_from_first_frame_share": round(float(np.mean([bool(r.get("starts_moving_on_first_frame"))
                                                              for r in results if r["move"] != "static"])), 3)
               if any(r["move"] != "static" for r in results) else None}
    res = {"video": str(a.video), "fps": round(fps, 3), "analysis_width": w, "summary": summary,
           "shots": results, "plots": plots}
    (out / "camera.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"summary: {summary}")
    print(f"-> {out / 'camera.json'}\n-> view {', '.join(plots)} and {out / 'check'}")


if __name__ == "__main__":
    main()
