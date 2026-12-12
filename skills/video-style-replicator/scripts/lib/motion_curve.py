#!/usr/bin/env python3
"""
Measure how one on-screen element animates (a label popping in, a box sliding, a title fading) and name its easing.

    python analyze.py motion VIDEO --from 13.2 --to 15.0 [--box x,y,w,h | auto] [--bg auto|first|last|median|SECONDS]
                           [--thr 22] [--width 640] --out DIR

--box   the region that holds the element, as fractions of the frame (x, y = top-left corner), e.g. 0.1,0.6,0.5,0.25.
        auto (default) = the region that changes most inside the time window. Keep other moving things out of it.
--bg    the background the element is measured against: a frame where the element is absent. auto picks the
        first or last frame of the window when one of them is clearly emptier (an entrance or an exit), otherwise
        the temporal median of the region (an element moving across). SECONDS = a time where it is absent.
        A radial layer turning behind the element (sunburst rays) is found automatically (or force it with
        --bg rotating): its centre and the angle of every frame are measured, the layer is modelled as
        rays(angle) x gain(radius) and taken out of each frame before the element is measured.

Per frame: the element mask = the pixels that differ from the background by more than --thr levels. From it:
centre x, y (fractions of the frame width / height), box, size (weighted spread of the mask, so it is sub-pixel;
scale 1.0 = its size while fully visible) and opacity (mean contrast against the background, 1.0 = fully visible).
The animation windows of each property (x, y, scale, opacity) are found from the per-frame change, and each is
fitted with analyze.py easing (named easing, CSS / GSAP, overshoot -> spring, stepped motion on twos / threes).

Writes into DIR:
    motion.json   per-frame tracks, the windows with their fits, one summary line per window
    plot.png      per window: measured progress (dots) and the fitted curve (line), frame numbers on the axis
    strip.jpg     the frames of the animation with the region (blue) and the element box (green) - VIEW IT to check
                  that the mask follows the element and not something else
Example line:  scale 0.6->1.0 over 9 frames (0.30 s) starting at frame 412, back.out(1.4), overshoot 6 %

Continuous moves: when a property is already moving at the first usable frame of the window (or of the shot) and
still moving at the last one (a print pushing in for the whole shot), no ease-in / ease-out is visible. It is then
reported as a constant rate (%/s of the start value for scale, % of the frame per s for x / y) with linear easing,
R2 and the rmse of the straight line, and the speed ratio end / start (1.0 = linear). Hard cuts inside the window
(the element swaps for another one) are found and each piece is measured on its own (--cuts none to switch off).

Limits: the background must hold still under the element (a camera move or a second animation in the region
breaks the mask: pick a tighter --box, or a window without the camera move). Text revealed by a wipe reads as a
growing box (x + scale). Needs ffmpeg/ffprobe, numpy, opencv-python.
"""
import argparse
import json
import math
import subprocess
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from easing import fit_curve, fit_constant_rate, spring_curve, summary_line, LIB  # noqa: E402


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:300]}")
    s = json.loads(r.stdout)["streams"][0]
    num, den = (s.get("avg_frame_rate") or s.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    return int(s["width"]), int(s["height"]), fps


def decode(path, start, end, w, h, grey=False):
    """frames between start and end (s) scaled to w x h, as a list of uint8 arrays"""
    ch = 1 if grey else 3
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start:.4f}", "-i", str(path), "-t", f"{end - start:.4f}", "-an",
           "-vf", f"scale={w}:{h}", "-pix_fmt", "gray" if grey else "bgr24", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = w * h * ch
    out = []
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        f = np.frombuffer(buf, np.uint8).reshape(h, w, ch)
        out.append(f[..., 0] if grey else f)
    proc.wait()
    return out


def auto_box(path, start, end, W, H):
    """region that changes most in the window, as fractions (x, y, w, h)"""
    lw = 160
    lh = max(2, int(round(H * lw / W / 2)) * 2)
    fr = decode(path, start, end, lw, lh, grey=True)
    if len(fr) < 3:
        sys.exit("window too short")
    st = np.stack(fr).astype(np.float32)
    rng = np.percentile(st, 95, axis=0) - np.percentile(st, 5, axis=0)
    rng = cv2.GaussianBlur(rng, (3, 3), 0)
    thr = max(20.0, 0.45 * float(np.percentile(rng, 99.5)))
    mask = (rng > thr).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n <= 1:
        sys.exit("nothing changes in this window: give --box")
    energy = {i: float(rng[lab == i].sum()) for i in range(1, n)}
    top = max(energy.values())
    keep = [i for i, e in energy.items() if e >= 0.25 * top]     # an element moving between two places = 2 blobs
    x = min(stats[i][0] for i in keep)
    y = min(stats[i][1] for i in keep)
    bw = max(stats[i][0] + stats[i][2] for i in keep) - x
    bh = max(stats[i][1] + stats[i][3] for i in keep) - y
    px, py = 0.15 * bw + 2, 0.15 * bh + 2
    x0, y0 = max(0, x - px), max(0, y - py)
    x1, y1 = min(lw, x + bw + px), min(lh, y + bh + py)
    return (x0 / lw, y0 / lh, (x1 - x0) / lw, (y1 - y0) / lh), float((x1 - x0) * (y1 - y0) / (lw * lh))


# ---------------------------------------------------------------- rotating radial background (sunburst)
def radial_centre(grey, exclude=None):
    """Centre of a radial pattern (sunburst rays): every strong edge lies on a line through the centre, so the
    centre is the least-squares meeting point of the edge lines. Returns (cx, cy, median residual px) or None."""
    g = cv2.GaussianBlur(grey.astype(np.float32), (5, 5), 0)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.hypot(gx, gy)
    sel = mag > np.percentile(mag, 90)
    if exclude is not None:
        sel &= ~exclude
    ys, xs = np.nonzero(sel)
    if len(xs) < 200:
        return None
    if len(xs) > 20000:
        k = np.random.default_rng(0).choice(len(xs), 20000, replace=False)
        ys, xs = ys[k], xs[k]
    nx, ny = gx[ys, xs] / mag[ys, xs], gy[ys, xs] / mag[ys, xs]
    b = nx * xs + ny * ys
    w = np.ones(len(xs))
    c = np.array([grey.shape[1] / 2, grey.shape[0] / 2])
    for _ in range(8):
        A = np.vstack([nx * w, ny * w]).T
        sol, *_ = np.linalg.lstsq(A, b * w, rcond=None)
        c = sol
        res = np.abs(nx * c[0] + ny * c[1] - b)
        sig = max(1.0, float(np.median(res)) * 1.5)
        w = 1.0 / (1.0 + (res / sig) ** 2)
    res = np.abs(nx * c[0] + ny * c[1] - b)
    return float(c[0]), float(c[1]), float(np.median(res))


def rotating_background(frames, region_px, note, force=False):
    """A background layer that turns around a centre (sunburst cards): find the centre and the angle of every
    frame, model the layer as rays(angle) x gain(radius) from all frames (elements in front are outliers), and
    return per-frame backgrounds, or None when the background does not turn."""
    H, W = frames[0].shape[:2]
    x0, y0, x1, y1 = region_px
    excl = np.zeros((H, W), bool)
    excl[y0:y1, x0:x1] = True
    grey0 = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
    cen = radial_centre(grey0, excl)
    if cen is None or cen[2] > 0.01 * W:
        if force:
            note.append("--bg rotating: no radial pattern found (no sunburst centre), using the temporal median")
        return None
    cx, cy = cen[0], cen[1]
    R = math.hypot(max(cx, W - cx), max(cy, H - cy))
    NA, NR = 1440, 256                                    # 0.25 degree bins
    def polar(img):
        return cv2.warpPolar(img, (NR, NA), (cx, cy), R, cv2.WARP_POLAR_LINEAR + cv2.INTER_LINEAR)
    pm = polar(excl.astype(np.uint8) * 255) > 0
    valid = polar(np.full((H, W), 255, np.uint8)) > 250        # inside the frame (corners only reach some angles)
    valid = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    ring = np.zeros_like(pm)
    ring[:, int(0.15 * NR):] = True
    use = ring & ~pm & valid
    profs = []
    for f in frames:
        pg = polar(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)).astype(np.float32)
        pr = np.where(use, pg, np.nan)
        prof = np.nanmean(pr, axis=1)
        prof = np.nan_to_num(prof - np.nanmean(prof))
        profs.append(prof)
    ang = [0.0]
    corrs = []
    for i in range(1, len(profs)):
        a_, b_ = profs[i - 1], profs[i]
        cc = np.real(np.fft.ifft(np.fft.fft(b_) * np.conj(np.fft.fft(a_))))
        k = int(np.argmax(cc))
        sub = 0.0
        y_1, y0_, y1_ = cc[(k - 1) % NA], cc[k], cc[(k + 1) % NA]
        den = y_1 - 2 * y0_ + y1_
        if den < 0:
            sub = 0.5 * (y_1 - y1_) / den
        sh = ((k + sub + NA / 2) % NA) - NA / 2
        corrs.append(float(cc[k] / (np.linalg.norm(a_) * np.linalg.norm(b_) + 1e-9)))
        ang.append(ang[-1] + sh * 360.0 / NA)
    total = ang[-1] - ang[0]
    if not force and (abs(total) < 0.3 or np.median(corrs) < 0.8):
        return None
    # model in the orientation of frame 0: G(radius) x rays(angle), per channel, medians over frames
    stack, vstack = [], []
    step = max(1, int(math.ceil(len(frames) / 16)))
    for f, an in zip(frames[::step], ang[::step]):
        pc = polar(f).astype(np.float32)
        sh = an * NA / 360.0
        M = np.float32([[1, 0, 0], [0, 1, -sh]])
        stack.append(cv2.warpAffine(pc, M, (NR, NA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP))
        vstack.append(cv2.warpAffine(valid.astype(np.uint8), M, (NR, NA), flags=cv2.INTER_NEAREST,
                                     borderMode=cv2.BORDER_WRAP) > 0)
    st = np.stack(stack)                                   # frames, angle, radius, channel
    vm = np.stack(vstack)[..., None]                       # where each derotated sample lies inside the frame
    st = np.where(vm, st, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        G = np.nanmedian(st, axis=(0, 1)) + 1.0            # radius, channel
        G = np.where(np.isnan(G), np.nanmedian(G, axis=0, keepdims=True), G)
        rr = st[:, :, int(0.12 * NR):, :] / G[None, None, int(0.12 * NR):]
        rays = np.nanmedian(rr, axis=(0, 2))               # angle, channel
    rays = np.where(np.isnan(rays), np.nanmedian(rays, axis=0, keepdims=True), rays)
    model = rays[:, None, :] * G[None, :, :]               # angle, radius, channel
    bgs = []
    for an in ang:
        sh = an * NA / 360.0
        M = np.float32([[1, 0, 0], [0, 1, sh]])
        mr = cv2.warpAffine(model, M, (NR, NA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        bg = cv2.warpPolar(mr, (W, H), (cx, cy), R, cv2.WARP_POLAR_LINEAR + cv2.WARP_INVERSE_MAP + cv2.INTER_LINEAR)
        bgs.append(np.clip(bg, 0, 255).astype(np.uint8))
    note.append(f"rotating radial background (sunburst) around ({cx / W:.3f}, {cy / H:.3f}) of the frame: turns "
                f"{total:+.2f} deg over the window ({total / max(1e-6, len(frames) - 1):+.3f} deg/frame); measured "
                f"against a modelled background turned with it")
    return {"bgs": bgs, "angles": ang, "centre": [cx / W, cy / H], "total_deg": total}


def edge_energy(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return float(np.abs(cv2.Laplacian(g, cv2.CV_32F)).mean())


def pick_background(crops, mode, start, fps, path, region_px, size):
    if mode == "first":
        return crops[0], "first frame"
    if mode == "last":
        return crops[-1], "last frame"
    if mode == "median":
        return np.median(np.stack(crops), axis=0).astype(np.uint8), "temporal median"
    if mode != "auto":
        t = float(mode)
        x0, y0, x1, y1 = region_px
        fr = decode(path, t, t + 1.5 / fps, size[0], size[1])
        if not fr:
            sys.exit("could not read the background frame")
        return fr[0][y0:y1, x0:x1].copy(), f"frame at {t:.3f}s"
    a, b = crops[0], crops[-1]
    differ = float(np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2).mean())
    ea, eb = edge_energy(a), edge_energy(b)
    if differ > 2.0:
        if ea * 1.15 < eb:
            return a, f"first frame (auto: emptier than the last, edges {ea:.1f} vs {eb:.1f})"
        if eb * 1.15 < ea:
            return b, f"last frame (auto: emptier than the first, edges {eb:.1f} vs {ea:.1f})"
    return np.median(np.stack(crops), axis=0).astype(np.uint8), "temporal median (auto)"


def measure(crop, bg, thr, kernel):
    """element mask and its numbers in one region crop"""
    d = np.abs(crop.astype(np.int16) - bg.astype(np.int16)).max(axis=2).astype(np.float32)
    m = (d > thr).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, kernel)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kernel)
    area = int(m.sum())
    if area < max(12, 0.0005 * m.size):
        return None
    ys, xs = np.nonzero(m)
    wts = d[ys, xs]
    sw = float(wts.sum())
    cx, cy = float((xs * wts).sum() / sw), float((ys * wts).sum() / sw)
    sx = math.sqrt(max(float((wts * (xs - cx) ** 2).sum() / sw), 0.25))
    sy = math.sqrt(max(float((wts * (ys - cy) ** 2).sum() / sw), 0.25))
    x0, x1 = np.percentile(xs, [0.5, 99.5])
    y0, y1 = np.percentile(ys, [0.5, 99.5])
    contrast = sw / (12 * sx * sy)        # mean difference over the element's area (a solid w x h box: area = 12 sx sy)
    return {"cx": cx, "cy": cy, "size": math.sqrt(sx * sy), "sx": sx, "sy": sy,
            "box": [float(x0), float(y0), float(x1 + 1), float(y1 + 1)], "contrast": contrast, "area": area}


def find_cuts(crops, opacity, bg=None, thr=22):
    """Hard cuts inside the region: the picture in the region changes structure from one frame to the next while
    an element is visible on both sides (an element popping in over an empty background is not a cut).
    Returns frame indices i where frame i is the first frame after the cut."""
    if len(crops) < 3:
        return []
    g = [cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32)
         for c in crops]
    corr = [1.0]
    for i in range(1, len(g)):
        a, b = g[i - 1] - g[i - 1].mean(), g[i] - g[i].mean()
        den = math.sqrt(float((a * a).sum() * (b * b).sum()))
        corr.append(float((a * b).sum() / den) if den > 1e-6 else 1.0)
    corr = np.array(corr)
    med = float(np.median(corr[1:]))
    out = []
    for i in range(1, len(g)):
        if corr[i] < min(0.8, med - 0.15) and opacity[i - 1] > 0.5 and opacity[i] > 0.5:
            if bg is not None:
                # a cut replaces the element: most of the previous element's pixels change. Letters typing on,
                # a part popping in or a slow move keep the old pixels (only new ink is added).
                prev = cv2.blur(crops[i - 1], (3, 3)).astype(np.int16)
                cur = cv2.blur(crops[i], (3, 3)).astype(np.int16)
                el = np.abs(prev - bg.astype(np.int16)).max(axis=2) > thr
                if el.sum() < 20:
                    continue
                changed = np.abs(cur - prev).max(axis=2) > 2 * thr
                if float(changed[el].mean()) < 0.5:
                    continue
                # a fast slide is not a cut: the previous picture shifted explains the new one
                ga = cv2.cvtColor(crops[i - 1], cv2.COLOR_BGR2GRAY).astype(np.float32)
                gb = cv2.cvtColor(crops[i], cv2.COLOR_BGR2GRAY).astype(np.float32)
                (sx, sy), _ = cv2.phaseCorrelate(ga, gb)
                M = np.float32([[1, 0, sx], [0, 1, sy]])
                sh = cv2.warpAffine(ga, M, (ga.shape[1], ga.shape[0]), borderMode=cv2.BORDER_REPLICATE)
                a_, b_ = sh - sh.mean(), gb - gb.mean()
                den = math.sqrt(float((a_ * a_).sum() * (b_ * b_).sum()))
                if den > 1e-6 and float((a_ * b_).sum() / den) > 0.8:
                    continue
            if out and i - out[-1] <= 1:
                continue
            out.append(i)
    return out


def registration_scale(crops, bg, thr, i0, i1):
    """Scale of the element from frame i0 to each frame up to i1 by tracking corner features inside it (a
    similarity transform per frame pair, chained). Robust to a noisy mask (drifting smoke, grain) and to an
    element cut by the region edge. Returns a list (1.0 at i0) or None when tracking fails."""
    out = [1.0]
    acc = 1.0
    bgf = bg.astype(np.int16)
    for i in range(i0, i1):
        g0 = cv2.cvtColor(crops[i], cv2.COLOR_BGR2GRAY)
        g1 = cv2.cvtColor(crops[i + 1], cv2.COLOR_BGR2GRAY)
        m = (np.abs(crops[i].astype(np.int16) - bgf).max(axis=2) > thr).astype(np.uint8)
        m = cv2.erode(m, np.ones((5, 5), np.uint8))
        p0 = cv2.goodFeaturesToTrack(g0, 400, 0.01, 4, mask=m)
        if p0 is None or len(p0) < 8:
            return None
        p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, winSize=(21, 21), maxLevel=3)
        ok = st.ravel() == 1
        if ok.sum() < 8:
            return None
        M, inl = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
        if M is None or inl is None or inl.sum() < 6:
            return None
        acc *= math.hypot(M[0, 0], M[1, 0])
        out.append(acc)
    return out


def continuous_drift(vals, min_total):
    """True when the values move one way through the whole piece, too slowly per frame for find_windows maybe,
    but steadily: total change >= min_total, smoothed steps of one sign in >= 85 % of frames, and each third of
    the piece carries >= 12 % of the change (so it is not a short eased move with still frames around it)."""
    v = np.asarray(vals, float)
    idx = np.arange(len(v))
    ok = ~np.isnan(v)
    if ok.sum() < 6:
        return False
    v = np.interp(idx, idx[ok], v[ok])
    total = v[-1] - v[0]
    if abs(total) < min_total:
        return False
    k = 3 if len(v) >= 9 else 1
    sm = np.convolve(v, np.ones(k) / k, "valid")
    d = np.diff(sm)
    if not len(d) or (np.sign(d) == np.sign(total)).mean() < 0.85:
        return False
    thirds = np.array_split(np.arange(len(v)), 3)
    parts = [(v[t[-1]] - v[t[0]]) / total for t in thirds if len(t) >= 2]
    return len(parts) == 3 and min(parts) >= 0.12


PROPS = {   # name: (smallest per-frame step, smallest total change)
    "x": (0.0012, 0.01), "y": (0.0012, 0.01), "scale": (0.004, 0.03), "opacity": (0.01, 0.08)}


def find_windows(vals, min_step, min_total, merge_gap=3):
    """[(a, b)] frame-index ranges where the property animates: a = last still frame, b = last changing frame"""
    v = np.asarray(vals, float)
    ok = ~np.isnan(v)
    if ok.sum() < 4:
        return [], 0.0
    idx = np.arange(len(v))
    vi = np.interp(idx, idx[ok], v[ok])
    d = np.abs(np.diff(vi))
    d[~(ok[1:] & ok[:-1])] = 0.0
    noise = 1.4826 * float(np.median(np.abs(d - np.median(d))))
    thr = max(min_step, 3 * noise)
    moving = d > thr
    runs, s = [], None
    for i, m in enumerate(moving):
        if m and s is None:
            s = i
        elif not m and s is not None:
            runs.append([s, i])
            s = None
    if s is not None:
        runs.append([s, len(moving)])
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] <= merge_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    out = []
    for a, b in merged:
        seg = vi[a:b + 1]
        if max(abs(seg[-1] - seg[0]), float(seg.max() - seg.min())) >= min_total and b - a >= 2:
            out.append((a, b))
    return out, thr


def panel(frames_abs, p, fit, title, fps, w=560, h=300):
    """progress vs frame: dots = measured, green = best named easing, orange = spring"""
    img = np.full((h, w, 3), 250, np.uint8)
    L, R, T, B = 46, 12, 34, 30
    f0, f1 = float(frames_abs[0]), float(frames_abs[-1])
    lo, hi = min(-0.15, float(np.nanmin(p)) - 0.05), max(1.2, float(np.nanmax(p)) + 0.05)

    def X(f):
        return int(L + (f - f0) / max(f1 - f0, 1e-6) * (w - L - R))

    def Y(v):
        return int(T + (hi - v) / (hi - lo) * (h - T - B))
    for v, c in [(0, (150, 150, 150)), (1, (150, 150, 150))]:
        cv2.line(img, (L, Y(v)), (w - R, Y(v)), c, 1)
        cv2.putText(img, f"{v}", (8, Y(v) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90, 90, 90), 1, cv2.LINE_AA)
    step = max(1, int(round((f1 - f0) / 10)))
    for f in range(int(math.ceil(f0)), int(f1) + 1, step):
        cv2.line(img, (X(f), h - B), (X(f), h - B + 4), (90, 90, 90), 1)
        cv2.putText(img, str(f), (X(f) - 10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (60, 60, 60), 1, cv2.LINE_AA)
    if fit and "best" in fit:
        b = fit["best"][0]
        fs = np.linspace(f0, f1, 300)
        u = np.clip((fs - b["start"]) / max(b["end"] - b["start"], 1e-6), 0, 1)
        ys = LIB[b["name"]][0](u)
        pts = np.array([[X(f), Y(v)] for f, v in zip(fs, ys)], np.int32)
        cv2.polylines(img, [pts], False, (60, 160, 40), 2, cv2.LINE_AA)
        sp = fit.get("spring")
        if sp:
            ys2 = spring_curve(fs / fps - sp["start_s"], sp["zeta"], sp["wn_rad_s"])
            pts = np.array([[X(f), Y(v)] for f, v in zip(fs, ys2)], np.int32)
            cv2.polylines(img, [pts], False, (0, 140, 255), 1, cv2.LINE_AA)
    for f, v in zip(frames_abs, p):
        if not np.isnan(v):
            cv2.circle(img, (X(f), Y(v)), 3, (40, 40, 200), -1, cv2.LINE_AA)
    cv2.putText(img, title[:88], (8, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (20, 20, 20), 1, cv2.LINE_AA)
    if fit and "best" in fit:
        sub = f"green {fit['best'][0]['gsap']}" + ("   orange spring" if fit.get("spring") else "") + "   red = measured"
        cv2.putText(img, sub, (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (60, 60, 60), 1, cv2.LINE_AA)
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--from", dest="t0", type=float, required=True, help="window start (s)")
    ap.add_argument("--to", dest="t1", type=float, required=True, help="window end (s)")
    ap.add_argument("--box", default="auto", help="x,y,w,h as fractions of the frame or source pixels, or auto")
    ap.add_argument("--bg", default="auto", help="auto | first | last | median | rotating | SECONDS "
                    "(rotating: a sunburst / radial layer turning behind the element; auto detects it)")
    ap.add_argument("--thr", type=float, default=22, help="level difference that counts as element (0-255)")
    ap.add_argument("--width", type=int, default=640, help="analysis width in px")
    ap.add_argument("--cuts", default="auto", choices=["auto", "none"],
                    help="auto: split the window at hard cuts inside the region and measure each piece alone")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.t1 <= a.t0:
        sys.exit("--to must be after --from")
    if a.t1 - a.t0 > 30:
        print("warning: long window (> 30 s): memory use grows with it; a tight window around the animation is best")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    VW, VH, fps = probe(a.video)
    W = a.width
    H = max(2, int(round(VH * W / VW / 2)) * 2)
    note = []
    if a.box == "auto":
        box, share = auto_box(a.video, a.t0, a.t1, VW, VH)
        if share > 0.6:
            note.append("auto box covers over 60 % of the frame: probably a camera move or a full-frame change; "
                        "give --box around the element")
    else:
        box = tuple(float(x) for x in a.box.split(","))
        if len(box) != 4:
            sys.exit("--box needs x,y,w,h")
        if max(box) > 1:                      # pixels of the source video (as match_diff.py takes them)
            box = (box[0] / VW, box[1] / VH, box[2] / VW, box[3] / VH)
    x0, y0 = int(box[0] * W), int(box[1] * H)
    x1, y1 = min(W, int(math.ceil((box[0] + box[2]) * W))), min(H, int(math.ceil((box[1] + box[3]) * H)))
    frames = decode(a.video, a.t0, a.t1, W, H)
    if len(frames) < 4:
        sys.exit("fewer than 4 frames in the window")
    first = int(math.ceil(a.t0 * fps - 1e-3))
    crops = [f[y0:y1, x0:x1].copy() for f in frames]
    rot = None
    if a.bg in ("auto", "rotating"):
        rot = rotating_background(frames, (x0, y0, x1, y1), note, force=(a.bg == "rotating"))
    if rot:
        # take the turning layer out: frame - its turned background + the background of the first frame
        b0 = rot["bgs"][0][y0:y1, x0:x1].astype(np.int16)
        crops = [np.clip(c.astype(np.int16) - b[y0:y1, x0:x1].astype(np.int16) + b0, 0, 255).astype(np.uint8)
                 for c, b in zip(crops, rot["bgs"])]
        bg, bg_note = b0.astype(np.uint8), "modelled rotating background (sunburst), turned with each frame"
    else:
        bg, bg_note = pick_background(crops, "auto" if a.bg == "rotating" else a.bg, a.t0, fps, a.video,
                                      (x0, y0, x1, y1), (W, H))
    kernel = np.ones((3, 3), np.uint8)
    meas = [measure(c, bg, a.thr, kernel) for c in crops]
    n = len(meas)
    present = [m is not None for m in meas]
    if sum(present) < 3:
        sys.exit("the element was not found (lower --thr, set --box or --bg)")
    # an element wider / taller than the region is cut by the region's edge: its size on that axis stops growing.
    # Measure the scale on the other axis then (a push grows both axes by the same factor).
    rw, rh = x1 - x0, y1 - y0
    pres0 = [m for m in meas if m]
    tx, ty = 1.5 + 0.02 * rw, 1.5 + 0.02 * rh
    clip_x = sum(m["box"][0] <= tx or m["box"][2] >= rw - tx for m in pres0) > 0.5 * len(pres0)
    clip_y = sum(m["box"][1] <= ty or m["box"][3] >= rh - ty for m in pres0) > 0.5 * len(pres0)
    if clip_x != clip_y:
        for m in pres0:
            m["size"] = m["sy"] if clip_x else m["sx"]
        note.append(f"the element touches the region's {'left/right' if clip_x else 'top/bottom'} edge: scale is "
                    f"measured from its {'height' if clip_x else 'width'} only (widen --box to use both)")
    elif clip_x and clip_y:
        note.append("the element touches the region's edges on both axes: scale is unreliable, widen --box")
    con = np.array([m["contrast"] if m else 0.0 for m in meas])
    full = con[con >= np.percentile(con[np.array(present)], 75)]
    c_ref = float(np.median(full)) if len(full) else 1.0
    sizes = np.array([m["size"] if m else np.nan for m in meas])
    full_idx = [i for i in range(n) if present[i] and con[i] >= 0.95 * c_ref]
    s_ref = float(np.nanmedian(sizes[full_idx])) if full_idx else float(np.nanmedian(sizes))
    # opacity by projection on the nearest fully visible frame (exact for a fade in place, also for faint frames
    # whose mask is incomplete); the contrast ratio is used while the element moves or scales
    bgf = bg.astype(np.float32)
    refs = {}

    def proj_alpha(i):
        if not full_idx:
            return None
        r = min(full_idx, key=lambda j: abs(j - i))
        if r not in refs:
            dr = crops[r].astype(np.float32) - bgf
            mr = cv2.dilate((np.abs(dr).max(axis=2) > a.thr).astype(np.uint8), kernel) > 0
            refs[r] = (dr[mr], mr, float((dr[mr] ** 2).sum()))
        dr, mr, nn = refs[r]
        if nn <= 0:
            return None
        return r, float(((crops[i].astype(np.float32) - bgf)[mr] * dr).sum() / nn) * min(con[r] / c_ref, 1.0)

    # an element that holds its place and size in the whole window: projection for every frame (one method, no
    # jumps where the two measures would hand over)
    pres = [m for m in meas if m]
    cxs = np.array([m["cx"] for m in pres])
    cys = np.array([m["cy"] for m in pres])
    szs = np.array([m["size"] for m in pres])
    static_el = (len(pres) >= 3 and float(np.ptp(cxs)) < 0.01 * W and float(np.ptp(cys)) < 0.01 * W
                 and float(np.ptp(szs)) < 0.05 * float(np.median(szs)))
    tracks = {"x": [], "y": [], "scale": [], "opacity": []}
    rows = []
    for i, m in enumerate(meas):
        fr = first + i
        pa = proj_alpha(i)
        if m:
            x = (x0 + m["cx"]) / W
            y = (y0 + m["cy"]) / H
            sc = m["size"] / s_ref
            op = min(m["contrast"] / c_ref, 1.5)
            if pa:
                mr = meas[pa[0]]
                same = (abs(m["cx"] - mr["cx"]) < 0.01 * W and abs(m["cy"] - mr["cy"]) < 0.01 * W
                        and abs(m["size"] / mr["size"] - 1) < 0.03)
                if static_el or same or m["area"] < 0.6 * mr["area"]:
                    op = min(max(pa[1], 0.0), 1.5)
            if op < 0.35:                       # too faint: the mask is incomplete, position and size unreliable
                x = y = sc = float("nan")
            bx = [(x0 + m["box"][0]) / W, (y0 + m["box"][1]) / H, (m["box"][2] - m["box"][0]) / W,
                  (m["box"][3] - m["box"][1]) / H]
        else:
            x = y = sc = float("nan")
            op = min(max(pa[1], 0.0), 1.5) if pa else 0.0
            bx = None
        tracks["x"].append(x)
        tracks["y"].append(y)
        tracks["scale"].append(sc)
        tracks["opacity"].append(op)
        rows.append({"frame": fr, "t": round(fr / fps, 4), "present": m is not None,
                     "x": None if math.isnan(x) else round(x, 5), "y": None if math.isnan(y) else round(y, 5),
                     "scale": None if math.isnan(sc) else round(sc, 4), "opacity": round(op, 4),
                     "box": [round(v, 4) for v in bx] if bx else None})

    cut_idx = find_cuts(crops, tracks["opacity"], bg, a.thr) if a.cuts == "auto" else []
    if cut_idx:
        note.append(f"hard cut inside the region at frame(s) {[first + c for c in cut_idx]}: each piece is measured "
                    "on its own")
    bounds = [0] + cut_idx + [n]
    segments = [(bounds[i], bounds[i + 1] - 1) for i in range(len(bounds) - 1) if bounds[i + 1] - bounds[i] >= 4]

    windows, panels, lines = [], [], []
    for prop, (mstep, mtot) in PROPS.items():
        v_all = np.array(tracks[prop], float)
        wins = []
        for (sa, sb) in segments:
            okk = np.nonzero(~np.isnan(v_all[sa:sb + 1]))[0]
            if len(okk) >= 6 and continuous_drift(v_all[sa + okk[0]:sa + okk[-1] + 1], mtot):
                wins.append((sa + int(okk[0]), sa + int(okk[-1]), sa, sb))      # one move over the whole piece
                continue
            sw, _ = find_windows(v_all[sa:sb + 1], mstep, mtot)
            wins += [(sa + wa, sa + wb, sa, sb) for (wa, wb) in sw]
        v = v_all
        for k, (wa, wb, sa, sb) in enumerate(wins):
            okk = np.nonzero(~np.isnan(v[sa:sb + 1]))[0]
            if not len(okk):
                continue
            fv, lv = sa + int(okk[0]), sa + int(okk[-1])         # first / last usable frame of the piece
            at_start = wa <= fv + 1
            at_end = wb >= lv - 1
            prev_end = wins[k - 1][1] + 1 if k and wins[k - 1][2] == sa else sa
            next_start = wins[k + 1][0] - 1 if k + 1 < len(wins) and wins[k + 1][2] == sa else sb
            if at_start and at_end and lv - fv >= 5:
                idx = np.arange(fv, lv + 1)
                vals = v[idx]
                fa = first + idx
                fit = fit_constant_rate(fa, vals, fps=fps, unit={"x": "frame widths", "y": "frame heights",
                                                                  "scale": "x", "opacity": ""}[prop],
                                        rel=(prop == "scale"))
                if "error" in fit:
                    continue
                if prop == "scale":
                    reg = registration_scale(crops, bg, a.thr, fv, lv)
                    if reg:
                        rf = fit_constant_rate(fa, np.array(reg) * vals[0], fps=fps, unit="x", rel=True)
                        if "error" not in rf:
                            rc = rf["constant_rate"]
                            cr = fit["constant_rate"]
                            cr["registration"] = {k: rc[k] for k in ("rate_pct_per_s", "r2", "rmse_of_change",
                                                                      "speed_end_over_start", "easing")}
                            cr["registration"]["total_scale"] = round(reg[-1], 4)
                            cr["mask_rate_pct_per_s"] = cr["rate_pct_per_s"]
                            # feature tracking measures the picture itself; the mask spread can be diluted by a
                            # noisy background or by the region edge: prefer tracking when it fits a line well
                            if rc["r2"] >= 0.98:
                                cr["mask"] = {k: cr[k] for k in ("r2", "rmse_of_change", "speed_end_over_start")}
                                for k in ("rate_pct_per_s", "easing", "r2", "rmse_of_change", "speed_end_over_start"):
                                    cr[k] = rc[k]
                                cr["rate_source"] = "feature tracking"
                            else:
                                cr["rate_source"] = "mask size"
                            fit["summary"] = summary_line(fit, fps) + (f"; feature tracking: {rc['rate_pct_per_s']:+.2f} %/s "
                                               f"(x{reg[-1]:.3f} in all, R2 {rc['r2']:.3f}), mask size: "
                                               f"{cr['mask_rate_pct_per_s']:+.2f} %/s")
                if prop in ("x", "y"):
                    cr = fit["constant_rate"]
                    cr["rate_pct_of_frame_per_s"] = round(100 * cr["rate_per_s"], 3)
                    fit["summary"] = fit["summary"].replace(
                        f"{cr['rate_per_s']:+.4g} {cr['unit']}",
                        f"{cr['rate_pct_of_frame_per_s']:+.2f} % of the frame {'width' if prop == 'x' else 'height'}/s")
            else:
                pad = max(3, (wb - wa) // 3)
                lo = max(sa, wa - pad, prev_end)
                hi = min(sb, wb + pad, next_start)
                idx = np.arange(lo, hi + 1)
                vals = v[idx]
                fa = first + idx
                fit = fit_curve(fa, vals, fps=fps)
                if "error" in fit:
                    continue
                edge = []
                if at_start:
                    edge.append("already moving at the first usable frame: the ease may start before the window "
                                "(move --from earlier, or it is a cut-in)")
                if at_end:
                    edge.append("still moving at the last usable frame: the ease may end after the window "
                                "(move --to later)")
                if edge:
                    fit["edge_note"] = "; ".join(edge)
            dv = np.abs(np.diff(v[wa:wb + 1]))
            dv = np.nan_to_num(dv, nan=0.0)
            pk = int(np.argmax(dv)) if len(dv) else 0
            unit = {"x": "frame widths", "y": "frame heights", "scale": "x", "opacity": ""}[prop]
            lab = f"{prop} "
            line = fit["summary"]
            if prop in ("x", "y"):
                line += f"  [{abs(fit['change']) * 100:.1f} % of the frame {'width' if prop == 'x' else 'height'}]"
            win = {"property": prop, "start_frame": int(first + wa), "end_frame": int(first + wb),
                   "frames": int(wb - wa), "seconds": round((wb - wa) / fps, 3),
                   "from": fit["from"], "to": fit["to"],
                   "kind": "constant_rate" if fit.get("constant_rate") else "eased",
                   "segment_frames": [int(first + sa), int(first + sb)],
                   "peak_speed_per_s": round(float(dv[pk]) * fps, 4) if len(dv) else None,
                   "peak_speed_unit": f"{unit} per second".strip(), "peak_frame": int(first + wa + pk + 1),
                   "fit": fit, "line": lab + line}
            if fit.get("edge_note"):
                line += f"  [{fit['edge_note']}]"
                win["line"] = lab + line
            windows.append(win)
            lines.append(lab + line)
            prog = (vals - fit["from"]) / (fit["to"] - fit["from"]) if fit["to"] != fit["from"] else vals * 0
            panels.append(panel(fa, prog, fit, lab + line, fps))
    windows.sort(key=lambda w: w["start_frame"])

    plot_path = out / "plot.png"
    if panels:
        cv2.imwrite(str(plot_path), np.vstack(panels))
    # strip of the frames around the animation, region in blue, element box in green
    if windows:
        fa = max(0, min(w["start_frame"] for w in windows) - first - 3)
        fb = min(n - 1, max(w["end_frame"] for w in windows) - first + 3)
    else:
        fa, fb = 0, n - 1
    picks = list(range(fa, fb + 1))
    if len(picks) > 24:
        picks = [picks[int(round(i))] for i in np.linspace(0, len(picks) - 1, 24)]
    tw = 320
    th = int(round(H * tw / W))
    tiles = []
    for i in picks:
        img = frames[i].copy()
        cv2.rectangle(img, (x0, y0), (x1 - 1, y1 - 1), (255, 120, 0), 2)
        r = rows[i]
        if r["box"]:
            b = r["box"]
            cv2.rectangle(img, (int(b[0] * W), int(b[1] * H)), (int((b[0] + b[2]) * W), int((b[1] + b[3]) * H)),
                          (0, 220, 0), 2)
        img = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        lab = np.full((18, tw, 3), 20, np.uint8)
        cv2.putText(lab, f"f{r['frame']}  {r['t']:.2f}s  op {r['opacity']:.2f}", (4, 13), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (235, 235, 235), 1, cv2.LINE_AA)
        tiles.append(np.vstack([img, lab]))
    cols = 6
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    strip = np.vstack([np.hstack(tiles[r:r + cols]) for r in range(0, len(tiles), cols)])
    cv2.imwrite(str(out / "strip.jpg"), strip, [cv2.IMWRITE_JPEG_QUALITY, 85])

    res = {"video": str(a.video), "fps": round(fps, 3), "from_s": a.t0, "to_s": a.t1, "first_frame": first,
           "frames": n, "box": [round(v, 4) for v in box], "background": bg_note, "threshold": a.thr,
           "reference": {"size_px_at_width": round(s_ref, 2), "analysis_width": W, "contrast": round(c_ref, 2)},
           "notes": note, "windows": windows, "lines": lines, "plot": str(plot_path) if panels else None,
           "strip": str(out / "strip.jpg"), "tracks": rows}
    (out / "motion.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"{n} frames from frame {first} ({a.t0:.2f}-{a.t1:.2f}s), box {', '.join(f'{v:.3f}' for v in box)}, "
          f"background: {bg_note}")
    for s in note:
        print("note:", s)
    if not lines:
        print("no animation found in the region (try --box / --bg / a lower --thr)")
    for s in lines:
        print(" ", s)
    print(f"-> {out / 'motion.json'}\n-> view {out / 'strip.jpg'} and {plot_path}")


if __name__ == "__main__":
    main()
