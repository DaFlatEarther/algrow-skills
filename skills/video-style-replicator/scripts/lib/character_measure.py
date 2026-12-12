#!/usr/bin/env python3
"""Measure flat 2D (vector / cut-out) characters on one frame: outline, proportions, eyes, colours, shading.

    python analyze.py character IMAGE.png --out DIR [--box x,y,w,h] [--max 4] [--scale 2]
    python analyze.py character VIDEO.mp4 --at 48.0 --out DIR [--box x,y,w,h]

--box is in pixels or in fractions of the frame (all four values <= 1): the biggest face inside it is measured.
Without it every drawn face is found by itself. The frame is worked on at 2x up to 1200 px tall (--scale), so a
wide-shot face keeps its eyes apart; every px result is given back in frame pixels.
  lines    dark thin strokes: black-hat filter on the brightest channel (a near-black line stays dark in every
           channel, a navy or wine fill does not), kernel ~H/45, brightest channel < 80
  regions  areas bounded by those lines or by a hard colour step (hair against skin often has no line)
  face     a round region (>= 0.78 of its convex hull), ringed by a line on >= half its edge, with two eyes: holes
           of its hull side by side near the middle, each holding something lighter than the skin and something
           much darker (white, iris, pupil). Closed eyes, side views and faces without an outline are missed.
  figure   the line network around the face, within 2.3 face widths of its centre, from the top of the head down
Per character (characters.json, characters.jpg):
  outline_px          body line width as a viewer reads it: full width at half depth of the brightness profile
                      across the line, median of up to 500 profiles (a dark ground on one side: the bright side,
                      mirrored); face_line_px the same for the face's own lines; outline_core_px the dark core only
  outline_rel_head    outline / head height; outline_rel_face outline / face height (more stable: no hair)
  head_h_px           top of the hair (regions sitting on the face, stepped up through inner lines, at most 0.6
                      face heights) to the chin; face_h_px the face region only
  head_to_body        head height / figure height; cut_by_frame.bottom = the figure runs off the frame, the
                      ratio is then too big (use a wide shot where the feet show)
  eye_w_rel_head      mean eye width / face width (eye_h_rel_head the same for the height; tears and lashes that
                      touch the eye count in)
  regions, palette    flat colour regions inside the figure (>= 0.3 % of it) and the colours they use (Lab
                      clusters merged under dE ~10), with the share of each
  shading             per region: flat (luma spread < 4), gradient (smooth ramp), cel (two plateaus with a hard
                      step) or textured; shading_share = the figure's area in each kind
VIEW the jpg: red = lines found, green = figure, yellow = face (and the head-top line), cyan = eyes. A wrong pick
shows at once: fix it with --box around one character. Set edges near a figure can join its line network, so the
figure box can be wider than the character (its height, head and eyes are what count). Needs ffmpeg (video),
numpy, opencv-python, scipy.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


def odd(n):
    n = int(round(n))
    return max(3, n | 1)


def to_hex(rgb):
    return "#%02X%02X%02X" % tuple(int(round(max(0, min(255, c)))) for c in rgb)


def grab(path, t):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    img = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
    if img is None:
        sys.exit(f"could not read a frame at {t}s from {path}")
    return img


def line_mask(bgr):
    """Dark thin lines: black-hat response (closing minus image) over a kernel ~H/45 on the brightest channel (a
    near-black line stays dark in every channel, a navy or wine fill does not), and dark in absolute terms."""
    H = bgr.shape[0]
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    mx = bgr.max(2)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (odd(H / 45), odd(H / 45)))
    bh = cv2.morphologyEx(mx, cv2.MORPH_BLACKHAT, k)
    m = (bh > 22) & (mx < 80)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    return m, g


def stroke_width(mask):
    m = mask.astype(np.uint8)
    if m.sum() < 30:
        return None
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt >= 1.0)
    if ridge.sum() < 10:
        return None
    return float(2 * np.median(dt[ridge]))


def line_fwhm(mx, core, n=500):
    """Width of the drawn line as a viewer reads it: the full width at half depth of the brightness profile taken
    across the line (perpendicular to it, from the structure tensor of the line mask) at up to n points of its
    centre ridge. mx = brightest channel (float), core = the line mask. Returns (median width px, profiles used)."""
    from scipy.ndimage import map_coordinates
    m = core.astype(np.float32)
    if m.sum() < 40:
        return None, 0
    dt = cv2.distanceTransform(core.astype(np.uint8), cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt >= 1.0)
    ys, xs = np.nonzero(ridge)
    if len(xs) < 10:
        return None, 0
    B = cv2.GaussianBlur(m, (0, 0), 2)
    ix, iy = cv2.Sobel(B, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(B, cv2.CV_32F, 0, 1, ksize=3)
    jxx, jxy, jyy = [cv2.GaussianBlur(v, (0, 0), 3) for v in (ix * ix, ix * iy, iy * iy)]
    pick = np.random.default_rng(0).choice(len(xs), min(n, len(xs)), replace=False)
    widths = []
    for k in pick:
        y, x = ys[k], xs[k]
        th = 0.5 * np.arctan2(2 * jxy[y, x], jxx[y, x] - jyy[y, x])          # normal to the line
        R = 3 * dt[y, x] + 6
        t = np.arange(-R, R + 0.01, 0.25)
        prof = map_coordinates(mx, [y + t * np.sin(th), x + t * np.cos(th)], order=1, mode="nearest")
        c = len(t) // 2
        i = int(np.argmin(prof[c - 8:c + 9])) + c - 8
        lo, left, right = prof[i], prof[:i + 1].max(), prof[i:].max()
        if max(left, right) - lo < 20:
            continue

        def half_width(side):                                  # from the minimum to the half-depth crossing
            top = left if side < 0 else right
            hv = (lo + top) / 2
            j = i
            while 0 < j < len(prof) - 1 and prof[j] < hv:
                j += side
            if j in (0, len(prof) - 1):
                return None
            prev = j - side
            frac = (hv - prof[prev]) / (prof[j] - prof[prev] + 1e-9)
            return abs(prev + side * frac - i) * 0.25
        hl_, hr_ = half_width(-1), half_width(1)
        cl, cr = left - lo, right - lo
        if hl_ is not None and hr_ is not None and min(cl, cr) >= 0.5 * max(cl, cr):
            widths.append(hl_ + hr_)
        elif cl >= cr and hl_ is not None and cl >= 20:        # one side on a dark ground: mirror the bright side
            widths.append(2 * hl_)
        elif cr > cl and hr_ is not None and cr >= 20:
            widths.append(2 * hr_)
    if len(widths) < 8:
        return None, len(widths)
    line_fwhm.p75 = float(np.percentile(widths, 75))
    return float(np.median(widths)), len(widths)


def fill_holes(m):
    m8 = m.astype(np.uint8) * 255
    h, w = m8.shape
    pad = cv2.copyMakeBorder(m8, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    ff = pad.copy()
    cv2.floodFill(ff, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 255)
    holes = cv2.bitwise_not(ff)[1:-1, 1:-1]
    return (m8 > 0) | (holes > 0)


def segment(bgr, lines):
    """Regions bounded by the drawn lines or by a hard colour step (hair against skin often has no line).
    Returns (label image, stats, edge mask)."""
    lab = cv2.GaussianBlur(cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32), (3, 3), 0)
    g = np.zeros(lab.shape[:2], np.float32)
    for c in range(3):
        g += np.hypot(cv2.Sobel(lab[..., c], cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(lab[..., c], cv2.CV_32F, 0, 1, ksize=3)) / 8
    edges = lines | (g > 9)
    edges = cv2.dilate(edges.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    n, labimg, st, _ = cv2.connectedComponentsWithStats((~edges).astype(np.uint8), 4)
    return labimg, st, edges


def faces(labimg, st, lines, box=None, luma=None):
    """Drawn faces: round regions, mostly ringed by a drawn line, with a pair of holes (eyes) side by side."""
    H, W = lines.shape
    dline = cv2.distanceTransform((~lines).astype(np.uint8), cv2.DIST_L2, 3)
    out = []
    for i in range(1, len(st)):
        x, y, w, h, a = st[i]
        if a < (0.018 * H) ** 2 or h > 0.6 * H or w > 0.5 * W or min(w, h) < 0.6 * max(w, h):
            continue
        if box is not None and not (box[0] <= x + w / 2 <= box[0] + box[2] and box[1] <= y + h / 2 <= box[1] + box[3]):
            continue
        rm = labimg[y:y + h, x:x + w] == i
        filled = fill_holes(rm)
        cnts, _ = cv2.findContours(filled.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cnts:
            continue
        c = max(cnts, key=cv2.contourArea)
        round_ = cv2.contourArea(c) / max(1.0, cv2.contourArea(cv2.convexHull(c)))
        if round_ < 0.78:
            continue
        # ring: share of the face's outer edge with a drawn line within ~1 % of the frame height outside it
        cpts = c[:, 0, :] + np.array([x, y])
        line_share = float(np.mean(dline[np.clip(cpts[:, 1], 0, H - 1), np.clip(cpts[:, 0], 0, W - 1)] <= max(6, 0.01 * H)))
        if line_share < 0.5:
            continue
        # eye candidates: what is not face inside the face's convex hull, shrunk a little (an eye whose lashes touch
        # the face's edge, or a fringe cutting into the face, still counts)
        hullm = np.zeros(rm.shape, np.uint8)
        cv2.fillConvexPoly(hullm, cv2.convexHull(c), 1)
        k_er = max(3, int(0.06 * min(w, h)))
        hullm = cv2.erode(hullm, np.ones((k_er, k_er), np.uint8)) > 0
        holes = hullm & ~rm
        holes = cv2.morphologyEx(holes.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        nh, hl, hst, hcen = cv2.connectedComponentsWithStats(holes.astype(np.uint8), 8)
        cand = [k for k in range(1, nh) if hst[k, 4] >= 0.002 * filled.sum() and hcen[k][1] < 0.72 * h and hst[k, 2] < 0.45 * w]
        if luma is not None:                                   # a drawn eye holds light and dark (white, iris, pupil)
            Lc = luma[y:y + h, x:x + w]
            face_l = float(np.median(Lc[rm]))

            def eyelike(k):                                    # holds a white or highlight lighter than the skin
                v = Lc[hl == k]
                return len(v) > 8 and float(np.percentile(v, 97)) >= face_l + 12 and float(np.percentile(v, 5)) <= face_l - 40
            cand = [k for k in cand if eyelike(k)]
        if len(cand) > 10:                                     # lettering (a sign, a label), not a face
            continue
        pair, pbest = None, 1e9
        for a_ in cand:
            for b_ in cand:
                if b_ <= a_:
                    continue
                dy = abs(hcen[a_][1] - hcen[b_][1]) / h
                dx = abs(hcen[a_][0] - hcen[b_][0]) / w
                sz = abs(np.log((hst[a_, 4] + 1) / (hst[b_, 4] + 1)))
                mid = (hcen[a_][0] + hcen[b_][0]) / 2 / w
                if dy > 0.12 or dx < 0.15 or sz > 1.2 or abs(mid - 0.5) > 0.15:
                    continue
                cost = dy * 4 + sz - (hst[a_, 4] + hst[b_, 4]) / max(1, filled.sum()) * 2
                if cost < pbest:
                    pbest, pair = cost, (a_, b_)
        if not pair:
            continue
        eyes = [(int(x + hst[k, 0]), int(y + hst[k, 1]), int(hst[k, 2]), int(hst[k, 3])) for k in pair]
        out.append({"label": i, "box": (int(x), int(y), int(w), int(h)), "eyes": eyes, "line_share": round(line_share, 2),
                    "round": round(float(round_), 3), "gap": abs(hcen[pair[0]][0] - hcen[pair[1]][0])})
    out.sort(key=lambda f: -f["box"][2] * f["box"][3])
    return out


def figure_of(face, lines, box=None):
    """The figure around a face: the drawn-line network that rings the face, kept within 2.3 face widths of the
    face's centre and from one face height above it down. Returns (x, y, w, h, line mask of the figure)."""
    H, W = lines.shape
    fx, fy, fw, fh = face["box"]
    cx = fx + fw / 2
    X0, X1 = int(max(0, cx - 2.3 * fw)), int(min(W, cx + 2.3 * fw))
    Y0, Y1 = int(max(0, fy - 1.0 * fh)), H
    if box is not None:
        X0, X1 = max(X0, box[0]), min(X1, box[0] + box[2])
        Y0, Y1 = max(Y0, box[1]), min(Y1, box[1] + box[3])
    clamp = np.zeros_like(lines)
    clamp[Y0:Y1, X0:X1] = True
    m = lines & clamp
    j = cv2.dilate(m.astype(np.uint8), np.ones((7, 7), np.uint8))
    n, lab = cv2.connectedComponents(j, connectivity=8)
    ring = np.zeros_like(lines)
    ring[max(0, fy - 10):fy + fh + 10, max(0, fx - 10):fx + fw + 10] = True
    ids = set(np.unique(lab[ring & (j > 0)]).tolist()) - {0}
    # with --box the user framed one character: every line in the box belongs to it (a neck or a gap can split the
    # network); without, only the network that rings the face
    comp = m if box is not None or not ids else np.isin(lab, list(ids)) & m
    ys, xs = np.nonzero(comp)
    if not len(xs):
        return X0, Y0, X1 - X0, Y1 - Y0, comp
    x0, x1 = int(min(xs.min(), fx)), int(max(xs.max() + 1, fx + fw))
    y0, y1 = int(min(ys.min(), fy)), int(max(ys.max() + 1, fy + fh))
    return x0, y0, x1 - x0, y1 - y0, comp


def region_shading(L, mask, G):
    """flat / gradient / cel / textured from the luma inside one region (eroded so the anti-aliased rim is out).
    G = luma gradient magnitude per pixel (Sobel / 8, ~ luma step per pixel)."""
    er = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if er.sum() < 80:
        return None, None
    v = L[er].astype(np.float32)
    lo, hi = np.percentile(v, 3), np.percentile(v, 97)
    spread = float(hi - lo)
    if spread < 4:
        return "flat", round(spread, 1)
    gm = G[er]
    hard = float(np.mean(gm > max(4.0, 0.25 * spread)))      # share of pixels on a hard inner step
    hist, _ = np.histogram(v, 24, (lo, hi + 1e-3))
    hist = hist / max(1, hist.sum())
    mid = hist[6:18].sum()                                    # a ramp fills the middle; two plateaus leave it empty
    if hard < 0.03 and mid > 0.25:
        return "gradient", round(spread, 1)
    if hard < 0.08 and mid < 0.25:
        return "cel", round(spread, 1)
    if spread < 12 and hard < 0.05:
        return "gradient", round(spread, 1)
    return "textured", round(spread, 1)


def palette(lab_px, rgb_px, max_k=12, merge_de=10.0):
    if len(lab_px) < 50:
        return []
    sample = lab_px[np.random.default_rng(0).choice(len(lab_px), min(len(lab_px), 20000), replace=False)].astype(np.float32)
    k = min(max_k, len(sample) // 20)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _, lab_, cen = cv2.kmeans(sample, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab_.ravel(), minlength=k).astype(float)
    cl = [[cen[i], cnt[i]] for i in range(k)]
    merged = True
    while merged:
        merged = False
        for i in range(len(cl)):
            for j in range(i + 1, len(cl)):
                if np.linalg.norm(cl[i][0] - cl[j][0]) < merge_de:
                    w = cl[i][1] + cl[j][1]
                    cl[i] = [(cl[i][0] * cl[i][1] + cl[j][0] * cl[j][1]) / w, w]
                    cl.pop(j)
                    merged = True
                    break
            if merged:
                break
    tot = sum(c[1] for c in cl)
    out = []
    for c, n in sorted(cl, key=lambda c: -c[1]):
        if n / tot < 0.01:
            continue
        lab8 = np.uint8([[np.clip(c, 0, 255)]])
        bgr = cv2.cvtColor(lab8, cv2.COLOR_LAB2BGR)[0, 0]
        out.append({"hex": to_hex(bgr[::-1]), "share": round(float(n / tot), 3)})
    return out


def measure(bgr, lines, labimg, st, face, idx, box=None):
    H, W = lines.shape
    x, y, w, h, comp = figure_of(face, lines, box)
    fx, fy, fw, fhh = face["box"]
    # head top: the segments sitting right on top of the face (hair, buns, hat), not much wider than the face
    head_top = fy
    for _ in range(4):                                         # step up through hair bands split by inner lines
        start, found = head_top, head_top
        for col in range(fx + fw // 6, fx + fw - fw // 6, max(1, fw // 24)):
            for row in range(start - 2, max(0, start - int(0.25 * fhh)), -1):
                lb = labimg[row, col]
                if lb == 0 or lb == face["label"]:
                    continue
                rx, ry, rw, rh, ra = st[lb]
                if rw <= 2.2 * fw and rh <= 4 * fhh and ry >= fy - 0.6 * fhh:
                    found = min(found, int(ry))
                break
        if found >= start:
            break
        head_top = found
    h, y = y + h - head_top, head_top                          # the figure starts at the top of the head
    sl = (slice(y, y + h), slice(x, x + w))
    jn = cv2.dilate(comp[sl].astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    sil = fill_holes(jn)                                       # silhouette (lines + what they enclose)
    sil[fy - y:fy - y + fhh, fx - x:fx - x + fw] |= labimg[fy:fy + fhh, fx:fx + fw] == face["label"]
    lm = lines[sl]
    inner = sil & ~cv2.dilate(lm.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    # regions: segments that lie >= 80 % inside the silhouette
    L = cv2.cvtColor(bgr[sl], cv2.COLOR_BGR2LAB)
    lab_sub = labimg[sl]
    ids, cnt_in = np.unique(lab_sub[inner], return_counts=True)
    area_min = max(60, 0.003 * sil.sum())
    regs = [int(i) for i, c in zip(ids, cnt_in) if i > 0 and c >= area_min and c >= 0.8 * st[i, 4]]
    res = {"i": idx, "box_px": [int(x), int(y), int(w), int(h)], "cut_by_frame": {
        "top": y <= 2, "bottom": y + h >= H - 2, "left": x <= 2, "right": x + w >= W - 2}}
    core = stroke_width(lm & sil)
    # body lines (the outline of arms, torso, legs) apart from the face's own lines (eyes, mouth: thinner)
    headbox = np.zeros_like(sil)
    hx0, hx1 = max(0, fx - x - fw // 10), max(0, fx - x + fw + fw // 10)
    headbox[max(0, fy - y - fhh // 3):max(0, fy - y + fhh + fhh // 10), hx0:hx1] = True
    mxs = bgr[sl].max(2).astype(np.float32)
    fw_, nprof = line_fwhm(mxs, lm & sil & ~headbox)
    res["outline_p75_px"] = round(line_fwhm.p75, 1) if fw_ else None
    iw_, _ = line_fwhm(mxs, lm & sil & headbox)
    sw = fw_ or core
    res["outline_profiles"] = nprof
    res["face_line_px"] = round(iw_, 1) if iw_ else None
    res["outline_px"] = round(sw, 1) if sw else None
    res["outline_core_px"] = round(core, 1) if core else None
    res["outline_hex"] = to_hex(np.median(bgr[sl][lm & sil], 0)[::-1]) if (lm & sil).sum() > 30 else None
    head_h = fy + fhh - head_top
    res.update(face_box_px=[fx, fy, fw, fhh], face_h_px=int(fhh), face_w_px=int(fw), head_h_px=int(head_h),
               head_to_body=round(head_h / h, 3), face_to_body=round(fhh / h, 3),
               outline_rel_head=round(sw / head_h, 4) if sw else None, outline_rel_face=round(sw / fhh, 4) if sw else None,
               face_line_ring=face["line_share"])
    ew = float(np.mean([e[2] for e in face["eyes"]]))
    eh = float(np.mean([e[3] for e in face["eyes"]]))
    res.update(eye_w_px=round(ew, 1), eye_h_px=round(eh, 1), eye_w_rel_head=round(ew / fw, 3), eye_h_rel_head=round(eh / fhh, 3),
               eye_gap_rel_head=round(face["gap"] / fw, 3))
    # regions, colours, shading
    G = np.hypot(cv2.Sobel(L[..., 0].astype(np.float32), cv2.CV_32F, 1, 0, ksize=3),
                 cv2.Sobel(L[..., 0].astype(np.float32), cv2.CV_32F, 0, 1, ksize=3)) / 8.0
    kinds, reg_out = {}, []
    for i in regs:
        rx, ry, rw, rh, ra = st[i]
        rx, ry = rx - x, ry - y
        sub = (slice(max(0, ry - 3), max(0, ry + rh + 3)), slice(max(0, rx - 3), max(0, rx + rw + 3)))
        rm = (lab_sub[sub] == i) & inner[sub]
        kind, spread = region_shading(L[sub][..., 0], rm, G[sub])
        reg_out.append({"area_share": round(float(rm.sum() / max(1, sil.sum())), 4),
                        "hex": to_hex(np.median(bgr[sl][sub][rm], 0)[::-1]), "shading": kind, "luma_spread": spread})
        if kind:
            kinds[kind] = kinds.get(kind, 0) + int(rm.sum())
    tot = sum(kinds.values()) or 1
    res["regions"] = len(reg_out)
    res["shading_share"] = {k: round(v / tot, 3) for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])}
    res["shading"] = max(kinds, key=kinds.get) if kinds else None
    reg_mask = np.isin(lab_sub, regs) & inner
    res["palette"] = palette(L[reg_mask].reshape(-1, 3), None)
    res["palette_colours"] = len(res["palette"])
    res["region_list"] = sorted(reg_out, key=lambda r: -r["area_share"])[:20]
    draw = {"fig": (x, y, w, h), "face": (fx, fy, fw, fhh), "eyes": face["eyes"], "head_top": head_top}
    return res, draw


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="an image, or a video with --at")
    ap.add_argument("--at", type=float, help="time in s when src is a video")
    ap.add_argument("--box", help="x,y,w,h in px, or fractions of the frame")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=4, help="at most this many characters (auto mode)")
    ap.add_argument("--scale", type=float, help="work on the frame scaled by this (default 2 up to 1200 px tall, so "
                    "small faces keep their eyes apart; px results are given back in frame pixels)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        import priority
        priority.apply()                       # the shared level: below normal, efficiency-mode throttling off
    except ImportError:
        pass
    src = Path(a.src)
    if a.at is not None or src.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
        bgr = grab(src, a.at or 0.0)
    else:
        bgr = cv2.imread(str(src), cv2.IMREAD_COLOR)
        if bgr is None:
            sys.exit(f"cannot read {src}")
    H, W = bgr.shape[:2]
    box = None
    if a.box:
        v = [float(t) for t in a.box.split(",")]
        if all(t <= 1 for t in v):
            v = [v[0] * W, v[1] * H, v[2] * W, v[3] * H]
        box = [int(round(t)) for t in v]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    orig = bgr
    sc = a.scale or (2.0 if H <= 1200 else 1.0)
    if sc != 1.0:
        bgr = cv2.resize(orig, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        box = [int(round(t * sc)) for t in box] if box else None
    lines, gray = line_mask(bgr)
    labimg, st, _ = segment(bgr, lines)
    fcs = faces(labimg, st, lines, box, gray)
    # one face per figure: drop a face inside another one's figure column above it (a face inside a face = eyes)
    keep = []
    for f in fcs:
        fx, fy, fw, fh = f["box"]
        if any(abs((fx + fw / 2) - (k["box"][0] + k["box"][2] / 2)) < 0.5 * k["box"][2] and abs(fy - k["box"][1]) < 1.5 * k["box"][3]
               for k in keep):
            continue
        keep.append(f)
    fcs = keep[:1] if box else keep[:a.max]
    res, draws = [], []
    for k, f in enumerate(fcs):
        r, d = measure(bgr, lines, labimg, st, f, k, box)
        if sc != 1.0:                                          # back to frame pixels
            for key in ("outline_px", "outline_core_px", "outline_p75_px", "face_line_px", "eye_w_px", "eye_h_px"):
                if r.get(key) is not None:
                    r[key] = round(r[key] / sc, 1)
            for key in ("face_h_px", "face_w_px", "head_h_px"):
                r[key] = int(round(r[key] / sc))
            for key in ("box_px", "face_box_px"):
                r[key] = [int(round(t / sc)) for t in r[key]]
            d = {"fig": tuple(int(round(t / sc)) for t in d["fig"]), "face": tuple(int(round(t / sc)) for t in d["face"]),
                 "eyes": [tuple(int(round(t / sc)) for t in e) for e in d["eyes"]], "head_top": int(round(d["head_top"] / sc))}
        res.append(r)
        draws.append(d)
    if sc != 1.0:
        lines = cv2.resize(lines.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0
        bgr = orig
        box = [int(round(t / sc)) for t in box] if box else None
    # sheet
    im = bgr.copy()
    im[lines] = (0.4 * im[lines] + 0.6 * np.array([0, 0, 255])).astype(np.uint8)
    for d, r in zip(draws, res):
        x, y, w, h = d["fig"]
        cv2.rectangle(im, (x, y), (x + w, y + h), (0, 220, 0), 2)
        fx, fy, fw, fh = d["face"]
        cv2.rectangle(im, (fx, fy), (fx + fw, fy + fh), (0, 230, 255), 2)
        cv2.line(im, (fx - 10, d["head_top"]), (fx + fw + 10, d["head_top"]), (0, 230, 255), 2)
        for (ex, ey, ew, eh) in d["eyes"]:
            cv2.rectangle(im, (ex, ey), (ex + ew, ey + eh), (255, 255, 0), 2)
        txt = [f"#{r['i']} line {r['outline_px']}px", f"head/body {r.get('head_to_body')}",
               f"eye/head {r.get('eye_w_rel_head')}", f"{r['regions']} reg {r['palette_colours']} col {r['shading']}"]
        for j, t in enumerate(txt):
            yy = max(20, y + 22 + 24 * j)
            cv2.putText(im, t, (x + 4, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(im, t, (x + 4, yy), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)
        sx = x
        for p in r["palette"][:10]:
            c = tuple(int(p["hex"][i:i + 2], 16) for i in (5, 3, 1))
            sy = min(H - 24, y + h + 4)
            cv2.rectangle(im, (sx, sy), (sx + 22, sy + 20), c, -1)
            cv2.rectangle(im, (sx, sy), (sx + 22, sy + 20), (255, 255, 255), 1)
            sx += 24
    cv2.imwrite(str(out / "characters.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
    doc = {"source": str(src), "at": a.at, "frame": [W, H], "box": box, "work_scale": sc, "characters": res,
           "how": "lines = black-hat dark thin strokes; head = hair top to chin; eyes = holes of the face; "
                  "regions = areas enclosed by the lines; shading per region from its luma spread and inner edges"}
    (out / "characters.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    for r in res:
        print(f"#{r['i']} box {r['box_px']}: outline {r['outline_px']} px ({r.get('outline_rel_head')} of head), "
              f"head {r.get('head_h_px')} px = {r.get('head_to_body')} of the figure"
              f"{' (cut by the frame: ratio too big)' if r['cut_by_frame']['bottom'] else ''}, "
              f"eye width {r.get('eye_w_rel_head')} of the face, {r['regions']} regions, {r['palette_colours']} colours, "
              f"shading {r['shading']} {r['shading_share']}")
    if not res:
        print("no drawn face found (a round region ringed by a line, with two eye holes): give --box, or the "
              "characters have no outline / are seen from the side")
    print(f"-> {out / 'characters.json'}, VIEW {out / 'characters.jpg'}")


if __name__ == "__main__":
    main()
