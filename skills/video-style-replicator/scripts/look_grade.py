#!/usr/bin/env python3
"""The LOOK of a reference, measured on its picture: exposure, black floor (haze), split-tone tints, practical light
colour, vignette, depth of field, palette, and the flat 2D layers (paper, dark board, terminal green, monochrome).

    python look_grade.py VIDEO [VIDEO ...] --out DIR [--fps 2] [--from 0] [--to 0]
    (channel_style.py calls measure() on the footage frames of every video of a channel)

Built for cinematic faceless documentaries (3D, archive, b-roll): the numbers say how to grade the rebuild
(a CSS filter / a three.js tone map / an ffmpeg curve), and they are measured only on SCENE frames: frames that are
not a dip to black and not a flat 2D layer (a paper card or a dark board would pull the grade off).

Per frame (320x180, at most ~900 frames per video):
  luma p05 / p50 / p95 (median over the frames), contrast = p95 - p05, haze = p02 (how lifted the blacks are)
  sat = mean (max-min)/max, warm = mean (R-B)/255
  tints: the mean colour of the pixels in each luma band (shadows .03-.18, mids .18-.55, highlights .55-.93),
         given at a fixed lightness (shadows at L .12, highlights at L .85) so two grades compare by hue only
  practical = mean colour of the bright saturated pixels (luma > .7, sat > .25): lamps, screens, fire
  vignette = 1 - corner / centre luma (centre = middle third, corners = 1/5 x 1/6 boxes)
  sharp = depth of field: the sharpest 4x4 tile of the Laplacian over the median tile (1-2 = deep focus,
          3+ = shallow focus, a subject against a blurred background); shallow_share = frames with sharp > 3
  2D layers (share of frames): paper (> 30 % of pixels bright and unsaturated), board (dark flat card),
          terminal (dark frame with green glyphs), mono (black and white), accents (small saturated shapes with
          hard edges on a dark frame: pills, tags, neon icons; a lamp's glow fades out softly and does not count)

Lighting (look.json "lighting", same scene frames; works on graphics and 3D renders as well as footage):
  key_dir_deg / key_from   where the light comes from: the slope of the large-scale brightness (the picture blurred
                           to its light, not its detail), 0 deg = from the right, 90 = from the top; key_consistency
                           0-1 (1 = the same side in every frame)
  light_ratio_stops        key-to-fill: log2 of the bright side over the dark side of that light map (p90 / p10)
  falloff                  how much the light map drops from its peak to its floor (0 = even, 1 = a pool in black)
  pool                     a spotlight or light pool on the background (a bright centre on a white tile room): centre
                           x / y (0-1), radii rx / ry (share of the frame), share of frames that have one
  shadow_hardness          sharp (shadow and light) edges over blurred ones on the strongest light edges: ~1 soft
                           light, 2+ hard light; shadow_dir_deg = the side the shadows fall to (opposite the key)
  kelvin_highlights / kelvin_shadows  colour temperature of the bright and the dark pixels (McCamy, approximate),
                           temp_split = highlight warmth minus shadow warmth ((R-B)/(R+B))
  bloom                    glow around the brightest areas: the light in a ring just outside them over a ring further
                           out (0 = clean edges); bloom_share = frames with a bright source
  black_level / white_level  luma p0.5 / p99.5; crushed / clipped = share of pixels at 0-2 % / 98-100 %
  python look_grade.py compare REF/look.json OURS/look.json   scores them PASS / CLOSE / OFF
  look.md (written next to look.json) is the "## Lighting" section for STYLE.md, with the build: a media-treatment
  grading payload for footage (HyperFrames: data-color-grading), CSS overlays for the key gradient and the light pool,
  and a three.js key / fill / rim rig (assets/light-rig.js reads the same JSON).

Writes DIR/look.json (one block per video + the mean) and DIR/look.jpg (per video: palette, tints, sample frames).
Read it with the frames: archive or news clips inside a reference pull its brightness and colour; grade by eye
on the shots you will rebuild. Needs ffmpeg, numpy, opencv-python.
"""
import argparse
import colorsys
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 320, 180


def frames(video, fps=None, start=0.0, end=0.0, cap=900):
    """RGB frames (n, 180, 320, 3) of a video, about `cap` at most"""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                               capture_output=True, text=True).stdout.strip() or 0)
    span = (end or dur) - start
    fps = fps or min(2.0, cap / max(1.0, span))
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start:.2f}"] + (["-t", f"{span:.2f}"] if end else []) + [
        "-i", str(video), "-an", "-vf", f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw[:n * W * H * 3], np.uint8).reshape(n, H, W, 3), fps


def _luma(f):
    f = f.astype(np.float32) / 255
    return f[..., 0] * .2126 + f[..., 1] * .7152 + f[..., 2] * .0722


def _sat(f):
    f = f.astype(np.float32)
    mx, mn = f.max(-1), f.min(-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)


def layers(f, lum=None):
    """the flat 2D layers one frame shows: a subset of {terminal, paper, accents, board, mono}"""
    lum = _luma(f) if lum is None else lum
    sat = _sat(f)
    r, g, b = (f[..., i].astype(np.int16) for i in range(3))
    m = float(lum.mean())
    out = set()
    if m < .22 and ((g > 140) & (g > 1.6 * r) & (g > 1.35 * b)).mean() > .004:
        out.add("terminal")
    if ((lum > .72) & (sat < .18)).mean() > .30:
        out.add("paper")
    acc = (sat > .55) & (f.max(-1) > 110)
    share = acc.mean()
    if .0015 < share < .05 and m < .3:
        edge = acc & ~cv2.erode(acc.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        if edge.any():
            gy, gx = np.gradient(lum * 255)
            if float(np.hypot(gx, gy)[edge].mean()) > 40:      # hard edges = a graphic; a lamp's glow fades out softly
                out.add("accents")
    if m < .25 and lum.std() < .07 and (sat > .2).mean() < .2 and "terminal" not in out:
        out.add("board")
    if sat.mean() < .06 and m > .06 and "paper" not in out:
        out.add("mono")
    return out


def sharpness(lum):
    """max 4x4 tile of |Laplacian| over the median tile: ~1-2 deep focus, 3+ shallow (None on a flat frame)"""
    g = lum * 255
    lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    h, w = lap.shape
    t = lap[:h // 4 * 4, :w // 4 * 4].reshape(4, h // 4, 4, w // 4).mean(axis=(1, 3))
    if t.max() <= 2:
        return None
    return float(t.max() / max(np.median(t), .5))


def _hex(rgb):
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, round(c)))) for c in rgb)


def _at_light(rgb, L):
    h, _, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return [c * 255 for c in colorsys.hls_to_rgb(h, L, s)]


def _chroma(rgb):
    return (max(rgb) - min(rgb)) / max(max(rgb), 1)


def palette(px, k=6):
    px = px.reshape(-1, 3).astype(np.float32)
    if len(px) < k * 10:
        return []
    _, lab, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 12, 1.0), 2, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=k) / len(px)
    return [{"hex": _hex(cen[i]), "share": round(float(cnt[i]), 3)} for i in np.argsort(-cnt)]


def measure(fr):
    """fr: RGB frames (n, h, w, 3) -> the look numbers (see the module doc)"""
    if not len(fr):
        return {}
    lums = [_luma(f) for f in fr]
    kinds = [layers(f, l) for f, l in zip(fr, lums)]
    scene = [i for i, (l, k) in enumerate(zip(lums, kinds)) if l.mean() > .02 and not k]
    use = scene or list(range(len(fr)))
    pct = lambda q: float(np.median([np.percentile(lums[i], q) for i in use]))
    out = {"frames": len(fr), "scene_frames": len(scene), "luma": round(float(np.mean([lums[i].mean() for i in use])), 3),
           "p05": round(pct(5), 3), "p50": round(pct(50), 3), "p95": round(pct(95), 3), "haze": round(pct(2), 3)}
    out["contrast"] = round(out["p95"] - out["p05"], 3)
    out["sat"] = round(float(np.mean([_sat(fr[i]).mean() for i in use])), 3)
    out["warm"] = round(float(np.mean([(fr[i][..., 0].astype(float) - fr[i][..., 2]).mean() / 255 for i in use])), 3)
    allpx = np.concatenate([fr[i].reshape(-1, 3) for i in use]).astype(np.float32)
    alll = np.concatenate([lums[i].reshape(-1) for i in use])
    for name, a, b, L in (("shadows", .03, .18, .12), ("mids", .18, .55, None), ("highlights", .55, .93, .85)):
        sel = (alll >= a) & (alll < b)
        if sel.sum() >= 50:
            c = allpx[sel].mean(0)
            out[name] = _hex(c)
            out[name + "_chroma"] = round(float(_chroma(c)), 3)
            if L is not None:
                out[name[:-1] + "_tint" if name != "shadows" else "shadow_tint"] = _hex(_at_light(c, L))
    sat_all = np.concatenate([_sat(fr[i]).reshape(-1) for i in use])
    pr = (alll > .7) & (sat_all > .25)
    if pr.sum() >= 50:
        out["practical"] = _hex(allpx[pr].mean(0))
    h, w = lums[0].shape
    cen = np.mean([lums[i][h // 3:2 * h // 3, w // 3:2 * w // 3].mean() for i in use])
    ch, cw = h // 5, w // 6
    cor = np.mean([np.mean([l[:ch, :cw].mean(), l[:ch, -cw:].mean(), l[-ch:, :cw].mean(), l[-ch:, -cw:].mean()])
                   for l in (lums[i] for i in use)])
    out["vignette"] = round(float(1 - cor / max(cen, 1e-3)), 3)
    sh = [s for s in (sharpness(lums[i]) for i in use[::2]) if s is not None]
    out["sharp"] = round(float(np.median(sh)), 2) if sh else None
    out["shallow_share"] = round(float(np.mean([s > 3 for s in sh])), 2) if sh else None
    out["palette"] = palette(allpx[::97])
    n = len(fr)
    out["layers"] = {k: round(sum(k in s for s in kinds) / n, 3) for k in ("paper", "board", "terminal", "mono", "accents")}
    runs, prev = 0, False
    for s in kinds:
        if s and not prev:
            runs += 1
        prev = bool(s)
    out["layer_share"] = round(sum(bool(s) for s in kinds) / n, 3)
    out["layer_runs"] = runs
    out["grade_hint"] = grade_hint(out)
    out["lighting"] = lighting(fr, lums, use)
    return out


# ---------------------------------------------------------------- lighting
def _illum(lum, sigma_frac=1 / 12):
    """the light of a frame: its brightness blurred far past the detail (a light map)"""
    return cv2.GaussianBlur(lum, (0, 0), max(2.0, lum.shape[1] * sigma_frac))


def _mccamy(rgb):
    """approximate colour temperature (K) of an sRGB colour (0-255)"""
    c = np.array(rgb, float) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    X = c @ [.4124, .3576, .1805]
    Y = c @ [.2126, .7152, .0722]
    Z = c @ [.0193, .1192, .9505]
    s_ = X + Y + Z
    if s_ <= 1e-6:
        return None
    x, y = X / s_, Y / s_
    n = (x - .3320) / (.1858 - y) if abs(.1858 - y) > 1e-6 else 0
    k = 449 * n ** 3 + 3525 * n ** 2 + 6823.3 * n + 5520.33
    return int(round(min(20000, max(1500, k)) / 50) * 50)


def light_frame(f, lum):
    """the lighting numbers of one frame (see the module doc)"""
    h, w = lum.shape
    L = _illum(lum)
    yy, xx = np.mgrid[0:h, 0:w]
    xn, yn = (xx - w / 2) / (w / 2), (yy - h / 2) / (w / 2)
    A = np.stack([np.ones(h * w), xn.ravel(), yn.ravel()], 1)
    coef, *_ = np.linalg.lstsq(A, L.ravel(), rcond=None)
    gx, gy = coef[1], -coef[2]                         # image y grows down: light from the top = +y
    mean = max(float(L.mean()), 1e-3)
    out = {"key_dx": float(gx / mean), "key_dy": float(gy / mean)}
    p10, p90 = float(np.percentile(L, 10)), float(np.percentile(L, 90))
    out["ratio_stops"] = float(np.log2(max(p90, 1e-3) / max(p10, 1e-3)))
    pk, fl = float(L.max()), float(np.percentile(L, 5))
    out["falloff"] = float((pk - fl) / max(pk, 1e-3))
    # pool: the region above half-way between floor and peak, compact and inside the frame
    half = fl + .5 * (pk - fl)
    m = L >= half
    share = float(m.mean())
    if pk - fl >= .12 and .02 <= share <= .45 and pk / max(fl, 1e-3) >= 1.5:
        ys, xs = np.nonzero(m)
        cx, cy = xs.mean() / w, ys.mean() / h
        edge = m[0].any() + m[-1].any() + m[:, 0].any() + m[:, -1].any()
        if edge <= 1:                                   # a pool, not a lit side of the frame
            out["pool"] = {"x": float(cx), "y": float(cy), "rx": float(2 * xs.std() / w), "ry": float(2 * ys.std() / h)}
    # light edges: fine over coarse gradient where the coarse light changes most
    g1 = cv2.GaussianBlur(lum, (0, 0), 1.0)
    g4 = cv2.GaussianBlur(lum, (0, 0), 4.0)
    m1 = np.hypot(*np.gradient(g1))
    m4 = np.hypot(*np.gradient(g4))
    thr = np.percentile(m4, 98)
    sel = m4 >= max(thr, .004)
    if sel.sum() >= 30:
        out["hardness"] = float(np.median(m1[sel] / np.maximum(m4[sel], 1e-4)))
    # bloom: light just outside the brightest areas against light further out
    hi = lum >= max(.9, float(np.percentile(lum, 99.5)))
    if .0005 <= hi.mean() <= .15:
        k = lambda r: cv2.dilate(hi.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
        d2, d8, d14, d22 = k(2), k(8), k(14), k(22)
        near, far = d8 & ~d2, d22 & ~d14
        if near.sum() >= 20 and far.sum() >= 20:
            out["bloom"] = float(max(0.0, (lum[near].mean() - lum[far].mean())) / max(float(lum[hi].mean()), 1e-3))
    return out


def lighting(fr, lums, use):
    rows = [light_frame(fr[i], lums[i]) for i in use]
    if not rows:
        return {}
    dx, dy = np.array([r["key_dx"] for r in rows]), np.array([r["key_dy"] for r in rows])
    mag = np.hypot(dx, dy)
    out = {}
    if mag.sum() > 1e-6:
        ang = np.degrees(np.arctan2((dy).sum(), (dx).sum()))
        out["key_dir_deg"] = round(float(ang % 360), 1)
        out["key_from"] = _side(ang)
        out["key_strength"] = round(float(np.median(mag)), 3)
        out["key_consistency"] = round(float(np.hypot(dx.sum(), dy.sum()) / mag.sum()), 3)
        out["shadow_dir_deg"] = round(float((ang + 180) % 360), 1)
    for k, name in (("ratio_stops", "light_ratio_stops"), ("falloff", "falloff"), ("hardness", "shadow_hardness")):
        v = [r[k] for r in rows if r.get(k) is not None]
        if v:
            out[name] = round(float(np.median(v)), 3)
    pools = [r["pool"] for r in rows if r.get("pool")]
    out["pool_share"] = round(len(pools) / len(rows), 3)
    if pools and len(pools) >= .2 * len(rows):
        out["pool"] = {k: round(float(np.median([p_[k] for p_ in pools])), 3) for k in ("x", "y", "rx", "ry")}
        # a pool in the middle of the frame is often the vignette or a centred spot: say which side it sits on
        out["pool"]["centred"] = bool(abs(out["pool"]["x"] - .5) < .06 and abs(out["pool"]["y"] - .5) < .08)
    bl = [r["bloom"] for r in rows if r.get("bloom") is not None]
    out["bloom_share"] = round(len(bl) / len(rows), 3)
    out["bloom"] = round(float(np.median(bl)), 3) if bl else 0.0
    alll = np.concatenate([lums[i].reshape(-1) for i in use])
    allpx = np.concatenate([fr[i].reshape(-1, 3) for i in use]).astype(np.float32)
    out["black_level"] = round(float(np.median([np.percentile(lums[i], .5) for i in use])), 3)
    out["white_level"] = round(float(np.median([np.percentile(lums[i], 99.5) for i in use])), 3)
    out["crushed"] = round(float((alll <= .02).mean()), 4)
    out["clipped"] = round(float((alll >= .98).mean()), 4)
    warmth = lambda c: float((c[0] - c[2]) / max(c[0] + c[2], 1e-3))
    for nm, sel in (("highlights", (alll >= .6) & (alll < .98)), ("shadows", (alll >= .03) & (alll < .2))):
        if sel.sum() >= 50:
            c = allpx[sel].mean(0)
            out[f"kelvin_{nm}"] = _mccamy(c)
            out[f"warmth_{nm}"] = round(warmth(c), 3)
    if "warmth_highlights" in out and "warmth_shadows" in out:
        out["temp_split"] = round(out["warmth_highlights"] - out["warmth_shadows"], 3)
    out["build"] = light_build(out)
    return out


def _side(ang):
    a = ang % 360
    names = ["right", "upper right", "top", "upper left", "left", "lower left", "bottom", "lower right"]
    return names[int(((a + 22.5) % 360) // 45)]


def light_build(L):
    """how to rebuild the measured light: a media-treatment grade (footage), CSS overlays (2D) and a three.js rig (3D)"""
    ang = math.radians(L.get("key_dir_deg", 90.0))
    strength = min(1.0, (L.get("key_strength") or 0) * 2)
    ratio = 2 ** (L.get("light_ratio_stops") or 1.0)
    soft = L.get("shadow_hardness") or 1.3
    pool = L.get("pool")
    out = {}
    # footage: HyperFrames media-treatment grading (data-color-grading) - levels, temperature, bloom
    out["media_treatment"] = {
        "adjust": {"blacks": round(max(-1, min(1, (L.get("black_level", .02) - .02) * 6)), 2),
                   "whites": round(max(-1, min(1, (L.get("white_level", .95) - .95) * 6)), 2),
                   "contrast": round(max(-1, min(1, ((L.get("light_ratio_stops") or 1.5) - 1.5) * .25)), 2),
                   "temperature": round(max(-1, min(1, (L.get("warmth_highlights") or 0) * 2.5)), 2)},
        "wheels": {"shadows": {"hue": 210 if (L.get("temp_split") or 0) > .04 else 30,
                               "amount": round(min(.5, abs(L.get("temp_split") or 0) * 2), 2)}},
        "effects": {"bloom": round(min(3, (L.get("bloom") or 0) * 12), 2), "bloomRadius": 30},
        "note": "apply through the media-treatment path (data-color-grading on the <video>/<img>), not raw CSS filters"}
    # 2D: a key gradient and a light pool laid over the picture (mix-blend-mode soft-light / multiply)
    x0, y0 = 50 + 50 * math.cos(ang), 50 - 50 * math.sin(ang)
    out["css"] = {"key": f"linear-gradient({round(90 - math.degrees(ang) + 180) % 360}deg, rgba(255,255,255,{strength * .35:.2f}) 0%, "
                         f"rgba(0,0,0,{min(.6, (1 - 1 / ratio) * .6):.2f}) 100%)",
                  "key_blend": "soft-light", "key_from_pct": [round(x0), round(y0)]}
    if pool:
        out["css"]["pool"] = (f"radial-gradient(ellipse {round(pool['rx'] * 100)}% {round(pool['ry'] * 100)}% at "
                              f"{round(pool['x'] * 100)}% {round(pool['y'] * 100)}%, rgba(255,255,255,{.25 + .4 * (L.get('falloff') or .5):.2f}) 0%, "
                              f"rgba(0,0,0,{min(.75, (L.get('falloff') or .5)):.2f}) 100%)")
        out["css"]["pool_blend"] = "soft-light"
    # 3D: key / fill / rim
    out["three"] = {"key": {"dir": [round(math.cos(ang), 3), round(math.sin(ang), 3), .6], "intensity": 1.0,
                            "color_k": L.get("kelvin_highlights"), "shadow_radius": round(max(1, 12 / max(soft, .6)), 1),
                            "shadow_softness": "soft" if soft < 1.6 else "hard"},
                    "fill": {"dir": [round(-math.cos(ang), 3), round(-math.sin(ang) * .3, 3), .8],
                             "intensity": round(1 / ratio, 3), "color_k": L.get("kelvin_shadows")},
                    "rim": {"dir": [round(-math.cos(ang) * .5, 3), .4, -1.0], "intensity": round(min(1.2, .4 + strength), 2)},
                    "pool": {"spot_at": [pool["x"], pool["y"]], "angle_share": round(max(pool["rx"], pool["ry"]), 3),
                             "penumbra": round(min(1, .3 + (L.get("falloff") or .5) * .5), 2)} if pool else None,
                    "bloom": {"strength": round(min(2, (L.get("bloom") or 0) * 8), 2)}}
    return out


LIGHT_CMP = [  # key, label, tolerance, relative?
    ("key_dir_deg", "key light direction (deg)", 35.0, False),
    ("light_ratio_stops", "key-to-fill ratio (stops)", 0.5, False),
    ("falloff", "light falloff", 0.15, False),
    ("pool_share", "frames with a light pool", 0.25, False),
    ("shadow_hardness", "shadow hardness", 0.25, True),
    ("kelvin_highlights", "highlight colour temperature (K)", 600.0, False),
    ("kelvin_shadows", "shadow colour temperature (K)", 900.0, False),
    ("temp_split", "warm/cool split (highlights - shadows)", 0.06, False),
    ("bloom", "bloom / glow", 0.04, False),
    ("black_level", "black level", 0.03, False),
    ("white_level", "white level", 0.05, False),
]


def light_rows(ref, ours):
    rows = []
    for k, lab, tol, rel in LIGHT_CMP:
        rv, ov = ref.get(k), ours.get(k)
        if rv is None or ov is None:
            rows.append({"metric": lab, "key": "lighting." + k, "reference": rv, "ours": ov, "status": "n/a", "err": 0})
            continue
        d = abs(ov - rv)
        if k == "key_dir_deg":
            d = min(d, 360 - d)
            if min(ref.get("key_consistency", 1), ours.get("key_consistency", 1)) < .35:
                rows.append({"metric": lab + " (no steady key)", "key": "lighting." + k, "reference": rv, "ours": ov,
                             "status": "n/a", "err": 0})
                continue
        t = tol * abs(rv) if rel else tol
        err = d / max(t, 1e-6)
        st = "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF")
        rows.append({"metric": lab, "key": "lighting." + k, "reference": rv, "ours": ov, "status": st,
                     "err": round(err, 2), "hint": "" if st == "PASS" else ("raise" if ov < rv else "lower")})
    return rows


def lighting_md(L, title="## Lighting"):
    if not L:
        return ""
    b = L.get("build") or {}
    pool = L.get("pool")
    out = [title, "", "Measured with `look_grade.py` (scene frames only). Targets for the rebuild:", "",
           "| measure | target |", "|---|---|",
           f"| key light | from the {L.get('key_from')} ({L.get('key_dir_deg')} deg), steady in {round((L.get('key_consistency') or 0) * 100)} % of the frames |",
           f"| key-to-fill ratio | {L.get('light_ratio_stops')} stops |",
           f"| shadows | hardness {L.get('shadow_hardness')} ({'hard' if (L.get('shadow_hardness') or 0) >= 1.6 else 'soft'} light), falling to {L.get('shadow_dir_deg')} deg |",
           f"| falloff | {L.get('falloff')} (0 even, 1 a pool in black) |",
           f"| light pool | " + (f"centre {pool['x']:.2f}, {pool['y']:.2f}, radii {pool['rx']:.2f} x {pool['ry']:.2f}, in {round(L.get('pool_share', 0) * 100)} % of frames |" if pool else f"none (in {round(L.get('pool_share', 0) * 100)} % of frames) |"),
           f"| colour temperature | highlights {L.get('kelvin_highlights')} K, shadows {L.get('kelvin_shadows')} K, split {L.get('temp_split')} |",
           f"| bloom / glow | {L.get('bloom')} (in {round((L.get('bloom_share') or 0) * 100)} % of frames) |",
           f"| black / white level | {L.get('black_level')} / {L.get('white_level')} (crushed {L.get('crushed')}, clipped {L.get('clipped')}) |", "",
           "Build:", "",
           f"- Footage: `data-color-grading='{json.dumps({k: v for k, v in (b.get('media_treatment') or {}).items() if k != 'note'})}'` "
           "(the media-treatment path; never raw CSS filters on footage).",
           f"- 2D overlays: key `{(b.get('css') or {}).get('key')}` with mix-blend-mode soft-light"
           + (f"; pool `{b['css']['pool']}`" if (b.get('css') or {}).get('pool') else "") + ".",
           f"- 3D (three.js): key / fill / rim from `assets/light-rig.js` with this block (key {b.get('three', {}).get('key')}, "
           f"fill intensity {b.get('three', {}).get('fill', {}).get('intensity')}).", ""]
    return "\n".join(out)


def grade_hint(m):
    """a starting CSS filter for HyperFrames footage (judge it by eye against the reference)"""
    b = m["p50"] / .45 if m.get("p50") else 1
    parts = [f"brightness({max(.6, min(1.3, b)):.2f})", f"contrast({max(.85, min(1.4, m['contrast'] / .75)):.2f})",
             f"saturate({max(.2, min(1.5, m['sat'] / .35)):.2f})"]
    if m.get("warm", 0) > .04:
        parts.append(f"sepia({min(.4, m['warm'] * 3):.2f})")
    return {"css_filter": " ".join(parts),
            "vignette": f"radial-gradient(ellipse at center, transparent 55%, rgba(0,0,0,{max(0, min(.9, m['vignette'])):.2f}) 100%)",
            "lifted_blacks": m["haze"] > m["p05"] + .02,
            "shallow_focus": bool(m.get("shallow_share") and m["shallow_share"] > .4),
            "note": "brightness / contrast / saturate are relative to a neutral 0.45 median, 0.75 range, 0.35 saturation"}


def sheet(rows, path):
    """rows = [(label, look, frames)] -> one jpg: label, palette + tints swatches, 4 sample frames"""
    blocks = []
    for label, m, fr in rows:
        row = np.full((150, 1600, 3), 18, np.uint8)
        cv2.putText(row, label[:90], (8, 20), cv2.FONT_HERSHEY_SIMPLEX, .55, (235, 235, 235), 1, cv2.LINE_AA)
        x = 8
        sw = [(p["hex"], p["share"]) for p in m.get("palette") or []]
        tot = sum(s for _, s in sw) or 1
        for hx, s in sw:
            w = max(24, int(420 * s / tot))
            rgb = [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
            cv2.rectangle(row, (x, 30), (x + w, 80), rgb[::-1], -1)
            x += w
        x = 8
        for k in ("shadow_tint", "mids", "highlight_tint", "practical"):
            if m.get(k):
                rgb = [int(m[k][i:i + 2], 16) for i in (1, 3, 5)]
                cv2.rectangle(row, (x, 90), (x + 100, 140), rgb[::-1], -1)
                cv2.putText(row, k.split("_")[0][:9], (x + 3, 135), cv2.FONT_HERSHEY_SIMPLEX, .4,
                            (0, 0, 0) if sum(rgb) > 380 else (255, 255, 255), 1, cv2.LINE_AA)
                x += 106
        if len(fr):
            for j, i in enumerate(np.linspace(0, len(fr) - 1, 4).astype(int)):
                t = cv2.resize(cv2.cvtColor(fr[i], cv2.COLOR_RGB2BGR), (240, 135))
                row[10:145, 450 + j * 248:690 + j * 248] = t
        blocks.append(row)
    cv2.imwrite(str(path), np.vstack(blocks), [cv2.IMWRITE_JPEG_QUALITY, 85])


def load_lighting(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    if isinstance(d.get("lighting"), dict):
        return d["lighting"]
    if "_mean" in d and d["_mean"].get("lighting"):
        return d["_mean"]["lighting"]
    blocks = [v["lighting"] for k, v in d.items() if isinstance(v, dict) and v.get("lighting")]
    return merge_lighting(blocks)


def merge_lighting(blocks):
    """several videos' lighting -> one (medians; the key direction as a weighted circular mean)"""
    blocks = [b for b in blocks if b]
    if not blocks:
        return {}
    if len(blocks) == 1:
        return blocks[0]
    out = {}
    for k in ("light_ratio_stops", "falloff", "shadow_hardness", "bloom", "bloom_share", "pool_share", "black_level",
              "white_level", "crushed", "clipped", "kelvin_highlights", "kelvin_shadows", "warmth_highlights",
              "warmth_shadows", "temp_split", "key_strength"):
        v = [b[k] for b in blocks if b.get(k) is not None]
        if v:
            out[k] = round(float(np.median(v)), 3)
    vx = sum(math.cos(math.radians(b["key_dir_deg"])) * (b.get("key_strength") or 0) * (b.get("key_consistency") or 0) for b in blocks if "key_dir_deg" in b)
    vy = sum(math.sin(math.radians(b["key_dir_deg"])) * (b.get("key_strength") or 0) * (b.get("key_consistency") or 0) for b in blocks if "key_dir_deg" in b)
    if abs(vx) + abs(vy) > 1e-9:
        ang = math.degrees(math.atan2(vy, vx)) % 360
        out["key_dir_deg"], out["key_from"], out["shadow_dir_deg"] = round(ang, 1), _side(ang), round((ang + 180) % 360, 1)
        tot = sum((b.get("key_strength") or 0) * (b.get("key_consistency") or 0) for b in blocks if "key_dir_deg" in b)
        out["key_consistency"] = round(math.hypot(vx, vy) / max(tot, 1e-9), 3)
    pools = [b["pool"] for b in blocks if b.get("pool")]
    if pools and len(pools) >= .3 * len(blocks):
        out["pool"] = {k: round(float(np.median([p_[k] for p_ in pools])), 3) for k in ("x", "y", "rx", "ry")}
    out["build"] = light_build(out)
    return out


def compare_main(argv):
    ap = argparse.ArgumentParser(prog="look_grade.py compare")
    ap.add_argument("ref")
    ap.add_argument("ours")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = light_rows(load_lighting(a.ref), load_lighting(a.ours))
    print(f"{'lighting metric':44} {'reference':>10} {'ours':>10}  status")
    for r in rows:
        f = lambda v: "-" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
        print(f"{r['metric']:44} {f(r['reference']):>10} {f(r['ours']):>10}  {r['status']}" + (f"  ({r['hint']})" if r.get("hint") else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        return compare_main(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--from", dest="start", type=float, default=0.0)
    ap.add_argument("--to", dest="end", type=float, default=0.0)
    a = ap.parse_args()
    try:                                   # heavy work: keep the computer usable
        import psutil
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 19)
    except Exception:
        pass
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res, rows = {}, []
    for v in a.videos:
        fr, fps = frames(v, a.fps, a.start, a.end)
        m = measure(fr)
        res[Path(v).name] = m
        rows.append((f"{Path(v).name}: luma {m.get('luma')} contrast {m.get('contrast')} sat {m.get('sat')} "
                     f"warm {m.get('warm')} vignette {m.get('vignette')} sharp {m.get('sharp')}", m, fr))
        print(f"{Path(v).name}: {len(fr)} frames at {fps:.2f} fps -> {json.dumps({k: m.get(k) for k in ('luma', 'contrast', 'haze', 'sat', 'warm', 'vignette', 'sharp', 'layer_share')})}")
    keys = ("luma", "p05", "p50", "p95", "contrast", "haze", "sat", "warm", "vignette", "sharp", "shallow_share", "layer_share")
    vals = [m for m in res.values() if m]
    if len(vals) > 1:
        res["_mean"] = {k: round(float(np.mean([m[k] for m in vals if m.get(k) is not None])), 3)
                        for k in keys if any(m.get(k) is not None for m in vals)}
        res["_mean"]["lighting"] = merge_lighting([m.get("lighting") for m in vals])
    (out / "look.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    L = res["_mean"]["lighting"] if len(vals) > 1 else (vals[0].get("lighting") if vals else {})
    (out / "look.md").write_text(lighting_md(L), encoding="utf-8")
    if L:
        print(f"lighting: key from the {L.get('key_from')} ({L.get('key_dir_deg')} deg), ratio {L.get('light_ratio_stops')} stops, "
              f"hardness {L.get('shadow_hardness')}, falloff {L.get('falloff')}, pool {L.get('pool')}, "
              f"{L.get('kelvin_highlights')} K / {L.get('kelvin_shadows')} K, bloom {L.get('bloom')}, "
              f"black {L.get('black_level')} white {L.get('white_level')}  -> {out / 'look.md'}")
    sheet(rows, out / "look.jpg")
    print(f"wrote {out / 'look.json'} and {out / 'look.jpg'} (VIEW the sheet)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
