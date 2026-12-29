#!/usr/bin/env python3
"""analyze.py channel inventory - EVERYTHING the sweep saw, as numbered groups the agent must label one by one.

    python analyze.py channel inventory --out REAP_DIR [--inv-fps 10] [--inv-minutes 10] [--force]

Time: two videos of an hour take 6 minutes at most on a processor. A video over 20 minutes is read in windows of 2.5 minutes
spread from its start to its end, 10 minutes in all (--inv-minutes; 0 reads every video whole). Several windows are measured
at once. The picture model sees every DIFFERENT picture once, the most different ones first, for 2.5 minutes at most on a
processor; a picture it did not reach takes the group of the one closest to it. With a graphics card it sees them all.
Everything is saved on the way: a run that was stopped goes on where it was.

Reads REAP_DIR/sweep.json (analyze.py channel sweep: whole videos at low resolution) and writes REAP_DIR/inventory/.
Nothing is dropped for being rare: a look seen once is a candidate like any other; how often it comes back (count,
videos, per minute) is written next to it, never used as a filter.

1. Measure (10 frames a second, 320x180, per video): frame difference after the camera move is taken out (LK flow +
   a similarity transform), 8x6 cells of change, colour, RGB split (red vs blue edges shifted), row stripes (scanlines),
   frame-to-frame noise, the camera transform.
2. Moments (each one an ITEM with a strip of frames):
     shot        every shot (cut to cut), with its camera move and its living / fx attributes
     transition  a change of picture that takes 2+ frames (dissolve, wipe, tear, whip, slide, zoom-through, glitch cut,
                 through black / white)
     pop         something appears on or leaves the same picture (text, a box, a card, an arrow, a UI element)
     tick        one region changes again and again while the rest holds: counters, typing, a graph drawing, progress
     anim        a region animates in for a while (slides, builds, highlights sweeping)
     burst       a short change that lands back on the same picture: flash, glitch, shake, blink
     fx          a screen-wide effect over 2+ frames: RGB split, scanlines / stripes, noise / static
     move        the camera move of a shot (push / pull / pan / tilt-scroll / rotate / shake), grouped by kind and speed
     sound       an effect in the sound (analyze.py sound: booms, whooshes / risers), grouped by kind and by what it lands on
3. Groups: shots and events are grouped by look (SigLIP image embedding, average linkage, per family); moves by kind and
   speed; sounds by kind and by the picture event they land on. A group of one item goes to a RARE bucket (R###) of its
   family and best category: every item stays visible with its own number.
4. Sheets: OVERVIEW_NN.jpg (12 groups a page, ten numbered pictures each), INDEX_NN.jpg (one tile per group), groups/G###.jpg / R###.jpg (strips of frames, each labelled
   VIDEO_ID@MM:SS), categories/<key>.jpg (the items a picture model ranks highest for each catalogue category),
   LABELS.md (one line per group, `-> ?` to replace), CATEGORIES.md (one `answer:` per category), inventory.json.
   Re-running keeps the labels of groups whose members stayed together.

Then: view every OVERVIEW page, and the group sheet where that does not settle it, label every group in LABELS.md, answer CATEGORIES.md, and run
`run.py status`: it blocks while a group is unlabelled or a labelled device has no composition / BREAKDOWN section.
"""
import json
import math
import os
import re
import subprocess
import sys
import time
import types
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inventory_labels as IL  # noqa: E402
import priority  # noqa: E402

LONG_S, READ_MIN, WIN_S = 20 * 60, 10, 150.0       # a video over LONG_S is read for READ_MIN minutes, in windows of WIN_S s
MODEL_S = 150                       # seconds the picture model may take on a processor
SAME = 3.0                          # two pictures closer than this (mean difference in grey levels) are one picture

W, H = 320, 180
G64 = (64, 36)
CELLS = (8, 6)                     # 8 x 6 cells of 8 x 6 px on the 64 x 36 grey
FAM_ORDER = ["shot", "transition", "pop", "tick", "anim", "burst", "fx", "move", "sound"]
CLUSTER_T = {"shot": 0.30, "transition": 0.34, "pop": 0.32, "tick": 0.32, "anim": 0.32, "burst": 0.36, "fx": 0.36}
BACKGROUND = ["a photo", "real camera footage", "a photo of a city street", "a photo of people", "a landscape photo",
              "a video game screenshot", "a black screen", "a white screen", "text on a plain background",
              "a cartoon drawing", "a 3D render"]
MAX_PER_SHEET = 24
SPLIT_T, STRIPES_T = 0.45, 9.0        # calibrated by eye on contact sheets of the top-scoring frames


def r2(x):
    return round(float(x), 2)


def mmss(t):
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{t % 60:04.1f}"


# ================================================================ measure
def decode(path, fps, w=W, h=H):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path), "-an", "-vf", f"fps={fps},scale={w}:{h}:flags=area",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, bufsize=1 << 22)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.wait()


def _corr(A0, B0, k):
    A, B = (A0[:, k:], B0[:, :-k]) if k > 0 else ((A0[:, :k], B0[:, -k:]) if k < 0 else (A0, B0))
    A = A - A.mean()
    B = B - B.mean()
    return float((A * B).sum() / (math.sqrt(float((A * A).sum()) * float((B * B).sum())) + 1e-6))


def split_score(f):
    """RGB split (chromatic aberration on titles, glitches): in some 4x3 cell of the frame the red and blue edges line up
    best at a shift of 2-5 px (at 320 px) rather than 0. -> (best gain over the cells, its shift). Calibrated by eye:
    gain >= 0.45 = a visible red / cyan split (titles, quotes); a plain picture stays under 0.2."""
    r = f[::2, :, 2].astype(np.float32)
    b = f[::2, :, 0].astype(np.float32)
    rx, bx = np.diff(r, axis=1), np.diff(b, axis=1)
    hh, ww = rx.shape[0] // 3, (rx.shape[1] + 1) // 4
    best, bk = -1.0, 0
    for cy in range(3):
        for cx in range(4):
            A0, B0 = rx[cy * hh:(cy + 1) * hh, cx * ww:(cx + 1) * ww], bx[cy * hh:(cy + 1) * hh, cx * ww:(cx + 1) * ww]
            if A0.size < 100 or np.abs(A0).mean() < 3:
                continue
            c0 = _corr(A0, B0, 0)
            g, k = max((_corr(A0, B0, k), k) for k in (-5, -4, -3, -2, 2, 3, 4, 5))
            if g - c0 > best:
                best, bk = g - c0, k
    return best, bk


def stripes_score(g):
    """horizontal lines over the WHOLE picture (scanlines, VHS bands): the row profiles of the left, middle and right
    thirds all peak at the same 2-8 px period (text lines and tile grids do not line up across the thirds)"""
    peaks = []
    for c in range(3):
        rp = g[:, c * g.shape[1] // 3:(c + 1) * g.shape[1] // 3].mean(axis=1)
        rp = rp - cv2.blur(rp.reshape(-1, 1), (1, 9)).ravel()
        sp = np.abs(np.fft.rfft(rp))
        f = np.fft.rfftfreq(len(rp))
        band = np.where((f >= 1 / 8) & (f <= 1 / 2.2))[0]
        if not len(band):
            return 0.0
        j = band[np.argmax(sp[band])]
        peaks.append((j, float(sp[j] / (np.median(sp[1:]) + 1e-3))))
    if max(p[0] for p in peaks) - min(p[0] for p in peaks) > 1:
        return 0.0
    return min(p[1] for p in peaks)


def _ncc(a, b):
    a, b = a - a.mean(), b - b.mean()
    d = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 1.0


def measure(path, fps):
    """per-frame arrays of one file"""
    feats = cv2.goodFeaturesToTrack
    A = defaultdict(list)
    s64s, thumbs = [], []
    prev = prev160 = prev_hf = None
    for f in decode(path, fps):
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        g160 = cv2.resize(g, (160, 90), interpolation=cv2.INTER_AREA)
        s64 = cv2.resize(g, G64, interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(cv2.resize(f, (80, 45), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV)
        thumb = cv2.cvtColor(cv2.resize(f, (16, 9), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB)
        hf = g160.astype(np.float32) - cv2.blur(g160, (3, 3)).astype(np.float32)
        M = None
        sc = rot = cdx = cdy = 0.0
        inl = 0.0
        npts = 0
        if prev160 is not None:
            p0 = feats(prev160, 120, 0.01, 4)
            if p0 is not None and len(p0) >= 8:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev160, g160, p0, None, winSize=(15, 15), maxLevel=2)
                ok = st.ravel() == 1
                npts = int(ok.sum())
                if npts >= 8:
                    M, mask = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
                    if M is not None:
                        inl = float(mask.mean())
                        sc = math.hypot(M[0, 0], M[1, 0])
                        rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
                        c = M @ np.array([80.0, 45.0, 1.0])
                        cdx, cdy = float(c[0] - 80), float(c[1] - 45)
        if prev is not None:
            raw = np.abs(s64.astype(np.int16) - prev.astype(np.int16))
            comp = prev
            if M is not None and inl >= 0.5:
                M64 = M.copy()
                M64[:, 2] *= 0.4
                comp = cv2.warpAffine(prev, M64, G64, borderMode=cv2.BORDER_REPLICATE)
            res = np.abs(s64.astype(np.int16) - comp.astype(np.int16)).astype(np.float32)
            cells = res.reshape(CELLS[1], 6, CELLS[0], 8).mean(axis=(1, 3)).ravel()
            A["D"].append(float(raw.mean()))
            A["R"].append(float(res.mean()))
            A["cells"].append(np.round(cells).astype(np.uint8))
        else:
            A["D"].append(0.0)
            A["R"].append(0.0)
            A["cells"].append(np.zeros(CELLS[0] * CELLS[1], np.uint8))
        sp, sk = split_score(f)
        A["split"].append(sp)
        A["split_k"].append(sk)
        A["stripes"].append(stripes_score(g.astype(np.float32)))
        hfe = float(np.abs(hf).mean())
        A["hf"].append(hfe)
        A["hfc"].append(_ncc(hf, prev_hf) if prev_hf is not None and hfe > 0.5 else 1.0)
        A["luma"].append(float(g.mean()))
        A["sat"].append(float(hsv[..., 1].mean()))
        A["mot"].append((sc or 1.0, rot, cdx, cdy, inl, npts))
        s64s.append(s64)
        thumbs.append(thumb)
        prev, prev160, prev_hf = s64, g160, hf
    out = {k: np.array(v) for k, v in A.items()}
    out["s64"] = np.array(s64s)
    out["thumb"] = np.array(thumbs)
    return out


# ================================================================ moments
def same_picture(m, i, j):
    """frames i and j show the same picture (coarse: 64x36 correlation + 16x9 colour)"""
    a, b = m["s64"][i].astype(np.float32), m["s64"][j].astype(np.float32)
    a, b = a - a.mean(), b - b.mean()
    ncc = float((a * b).sum() / (math.sqrt(float((a * a).sum()) * float((b * b).sum())) + 1e-6))
    col = float(np.abs(m["thumb"][i].astype(np.float32) - m["thumb"][j].astype(np.float32)).mean())
    flat = a.std() < 6 and b.std() < 6                        # two flat frames: colour decides
    return (col < 12) if flat else (ncc > 0.55 and col < 22), ncc, col


def runs(mask, gap=0):
    out, s, last = [], None, None
    for i, v in enumerate(mask):
        if v:
            if s is None:
                s = i
            elif i - last > gap + 1:
                out.append((s, last))
                s = i
            last = i
    if s is not None:
        out.append((s, last))
    return out


def detect(m, fps):
    """-> shots [(a, b)], events [dict] in frame indices of this file"""
    n = len(m["R"])
    R, L = m["R"], m["luma"]
    med = np.array([np.median(R[max(0, i - 15):i + 16]) for i in range(n)])
    cand = (R > np.maximum(9.0, 3.0 * med)) | (L < 10)
    bounds, events = [], []
    for a, b in runs(cand, gap=1):
        pre = max(0, a - 1)
        post = min(n - 1, b + 1)
        while post < min(n - 1, b + 4) and R[post] > 5:
            post += 1
        same, ncc, col = same_picture(m, pre, post)
        span = (a, post)
        mot = m["mot"][a:post + 1]
        fast = bool(len(mot) and np.median(np.hypot(mot[:, 2], mot[:, 3])) > 6 and np.median(mot[:, 4]) > 0.5)
        how = ("through black" if L[a:post + 1].min() < 15 else "through white" if L[a:post + 1].max() > 235 else
               "fast move" if fast else "")
        if not same:
            nfr = b - a                                   # changing frames (at 10 fps a hard cut is one)
            if nfr == 0 and not how:
                bounds.append((a, "cut", span, ""))
            else:
                if not how and nfr >= 1:
                    mid = (a + post) // 2
                    blend = 0.5 * (m["s64"][pre].astype(np.float32) + m["s64"][post].astype(np.float32))
                    err = float(np.abs(m["s64"][mid].astype(np.float32) - blend).mean())
                    how = "dissolve-like" if err < 8 else "wipe / other"
                bounds.append((a, "transition", span, how))
        else:
            d = np.abs(m["s64"][pre].astype(np.int16) - m["s64"][post].astype(np.int16)).astype(np.float32)
            cells = d.reshape(CELLS[1], 6, CELLS[0], 8).mean(axis=(1, 3))
            share = float((cells > 12).mean())
            if share >= 0.02:
                ys, xs = np.where(cells > 12)
                events.append({"fam": "pop", "a": a, "b": post, "box": [r2(xs.min() / 8), r2(ys.min() / 6), r2((xs.max() + 1) / 8),
                                                                        r2((ys.max() + 1) / 6)], "area": r2(share),
                               "how": "appears" if m["hf"][post] > m["hf"][pre] else "leaves / changes"})
            else:
                flash = L[a:post + 1].max() > L[pre] + 25
                events.append({"fam": "burst", "a": a, "b": post, "how": "flash" if flash else ("fast move" if fast else "glitch / shake / blink")})
    # shots
    cuts = [0] + [x[0] for x in bounds] + [n]
    shots = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1) if cuts[i + 1] - cuts[i] >= 2]
    for a, kind, span, how in bounds:
        if kind == "transition":
            events.append({"fam": "transition", "a": span[0], "b": span[1], "how": how})
    busy = np.zeros(n, bool)
    for e in events:
        busy[e["a"]:e["b"] + 1] = True
    # local activity: runs of a few cells changing on a held picture
    cells = m["cells"].astype(np.float32)
    act = cells > 6
    share = act.mean(axis=1)
    for s0, s1 in shots:
        dur = (s1 - s0) / fps
        loc = (share[s0:s1] > 0.01) & (share[s0:s1] < 0.75) & ~busy[s0:s1]
        rr = [(a + s0, b + s0) for a, b in runs(loc, gap=3) if (b - a + 1) / fps >= 0.3]
        if dur >= 2 and sum(b - a + 1 for a, b in rr) > 0.85 * (s1 - s0):
            continue                                                  # living footage: the subject moves all along
        rr.sort(key=lambda ab: -(ab[1] - ab[0]) * act[ab[0]:ab[1] + 1].any(axis=0).mean())
        for a, b in rr[:6]:
            reg = act[a:b + 1].any(axis=0).reshape(CELLS[1], CELLS[0])
            ys, xs = np.where(reg)
            on = share[a:b + 1] > 0.01
            pulses = int(((~on[:-1]) & on[1:]).sum()) + 1 if len(on) > 1 else 1
            area = float(reg.mean())
            d = (b - a + 1) / fps
            fam = "tick" if d >= 1.0 and area <= 0.4 and pulses >= 3 else "anim"
            events.append({"fam": fam, "a": a, "b": b, "box": [r2(xs.min() / 8), r2(ys.min() / 6), r2((xs.max() + 1) / 8), r2((ys.max() + 1) / 6)],
                           "area": r2(area), "pulses": pulses, "how": ""})
    # screen-wide effects
    sp, st, hf, hfc = m["split"], m["stripes"], m["hf"], m["hfc"]
    hf_med = float(np.median(hf)) + 1e-3
    fx = {"rgb split": sp >= SPLIT_T, "stripes / scanlines": st > STRIPES_T, "noise / static": (hf > 2.2 * hf_med) & (hfc < 0.25)}
    for name, mask in fx.items():
        for a, b in runs(mask, gap=4):                    # one effect = one event, even when it flickers
            if b - a + 1 >= 2:
                events.append({"fam": "fx", "a": a, "b": b, "how": name, "score": r2(float((sp if name == 'rgb split' else st if 'stripes' in name else hf)[a:b + 1].max()))})
    return shots, events, bounds


def camera(m, s0, s1, fps, busy):
    """the camera move of one shot from the per-frame similarity transforms"""
    mot = m["mot"][s0 + 1:s1]
    ok = (mot[:, 4] >= 0.5) & (mot[:, 5] >= 10) & ~busy[s0 + 1:s1] if len(mot) else np.zeros(0, bool)
    dur = (s1 - s0) / fps
    if len(mot) < 3 or ok.mean() < 0.5 or dur < 0.6:
        return {"kind": "unknown", "valid": r2(ok.mean() if len(mot) else 0)}
    mo = mot[ok]
    zoom = float(np.log(np.clip(mo[:, 0], 0.5, 2)).sum() / dur)               # log-scale per s
    px, py = float(mo[:, 2].sum() / 160 / dur), float(mo[:, 3].sum() / 90 / dur)   # frame widths / heights per s
    rot = float(mo[:, 1].sum() / dur)
    jit = float(np.std(mo[:, 2] - np.convolve(mo[:, 2], np.ones(5) / 5, "same"))) if len(mo) >= 5 else 0.0
    kinds = []
    if abs(zoom) > 0.01:
        kinds.append("push" if zoom > 0 else "pull")
    if abs(px) > 0.03:
        kinds.append("pan")
    if abs(py) > 0.03:
        kinds.append("tilt/scroll")
    if abs(rot) > 1.5:
        kinds.append("rotate")
    if jit > 0.8:
        kinds.append("shake")
    return {"kind": "+".join(kinds) or "static", "zoom_pct_s": r2((math.exp(zoom) - 1) * 100), "pan_x_s": r2(px),
            "pan_y_s": r2(py), "rot_deg_s": r2(rot), "jitter": r2(jit), "valid": r2(ok.mean())}


def speed_bin(c):
    k = c["kind"].split("+")[0]
    if k in ("push", "pull"):
        v = abs(c["zoom_pct_s"])
        return f"{k} {'slow (<3 %/s)' if v < 3 else 'medium (3-8 %/s)' if v < 8 else 'fast (>8 %/s)'}"
    if k == "pan":
        v = abs(c["pan_x_s"])
        return f"pan {'slow' if v < 0.08 else 'fast'}"
    if k == "tilt/scroll":
        v = abs(c["pan_y_s"])
        return f"tilt/scroll {'slow' if v < 0.1 else 'fast'} {'down' if c['pan_y_s'] < 0 else 'up'}"
    return k


# ================================================================ per file
def file_items(fspan, vid, k, fps, mdir, fdir, force):
    """measure one sweep file (cached) -> items with frame indices"""
    path = Path(fspan["file"])
    cache = mdir / f"{vid}_{k}.json"
    if cache.exists() and not force and cache.stat().st_mtime >= path.stat().st_mtime:
        old = json.loads(cache.read_text(encoding="utf-8"))
        if old.get("file") == str(path) and old.get("fps") == fps and (fdir / f"{vid}_{k}").exists():
            return old
    t0 = time.time()
    m = measure(path, fps)
    n = len(m["R"])
    shots, events, bounds = detect(m, fps)
    busy = np.zeros(n, bool)
    for e in events:
        if e["fam"] in ("transition", "burst", "pop"):
            busy[e["a"]:e["b"] + 1] = True
    items = []
    off = float(fspan["start"])
    for a, b in shots:
        cam = camera(m, a, b, fps, busy)
        fxs = {name: float(mask[a:b].mean()) for name, mask in
               (("rgb split", m["split"] >= SPLIT_T), ("stripes", m["stripes"] > STRIPES_T))}
        dur = (b - a) / fps
        strip = [a + 1, (2 * a + b) // 3, (a + 2 * b) // 3, b - 1] if b - a >= 6 else [a + (b - a) // 2]
        items.append({"fam": "shot", "a": a, "b": b, "key": (a + b) // 2, "strip": sorted(set(min(max(x, a), b - 1) for x in strip)),
                      "dur": r2(dur), "cam": cam, "fx": {k_: r2(v) for k_, v in fxs.items() if v > 0.3},
                      "luma": r2(m["luma"][a:b].mean()), "sat": r2(m["sat"][a:b].mean())})
        if cam["kind"] not in ("static", "unknown"):
            items.append({"fam": "move", "a": a, "b": b, "key": (a + b) // 2, "strip": [a + 1, (a + b) // 2, b - 1], "dur": r2(dur),
                          "cam": cam, "bin": speed_bin(cam)})
    for e in events:
        a, b = e["a"], e["b"]
        lo, hi = max(0, a - 3), min(n - 1, b + 4)
        strip = sorted(set(int(round(x)) for x in np.linspace(lo, hi, 6)))
        key = b + 2 if e["fam"] in ("pop", "tick", "anim") else (a + b) // 2
        items.append(dict(e, key=int(min(n - 1, key)), strip=strip, dur=r2((b - a + 1) / fps)))
    for it in items:
        it.update(vid=vid, k=k, t=r2(off + it["a"] / fps), t_end=r2(off + it["b"] / fps))
    res = {"file": str(path), "vid": vid, "k": k, "start": off, "fps": fps, "frames": n,
           "cuts": [r2(off + x[0] / fps) for x in bounds], "items": items,
           "stats": {"R_median": r2(np.median(m["R"])), "split_p95": r2(np.percentile(m["split"], 95)),
                     "stripes_p95": r2(np.percentile(m["stripes"], 95)), "hf_median": r2(np.median(m["hf"]))}}
    save_frames(path, fps, items, fdir / f"{vid}_{k}")
    cache.write_text(json.dumps(res), encoding="utf-8")
    res["said"] = f"{n} frames, {len(shots)} shots, {len(items) - len(shots)} events ({time.time() - t0:.0f} s)"
    return res


# ================================================================ what is read: whole videos, or windows of long ones
def pieces(videos, wdir, minutes):
    """[{vid, k, src, at, len, start, file}]: `at` s into the file src, which is `start` s into the video"""
    out = []
    for v in videos:
        spans = []
        for s in v.get("spans") or []:
            if Path(s["file"]).exists():
                spans.append(s)
            else:
                print(f"  {s['file']} missing: skipped")
        total = sum(float(s["len"]) for s in spans)
        want = min(total, (minutes or 0) * 60) or total
        cut = []
        if total > LONG_S and want < total:
            n = max(1, round(want / WIN_S))
            for i in range(n):                                  # even steps over the whole video, from its first to its last second
                pos = i * (total - WIN_S) / max(1, n - 1)
                for s in spans:
                    if pos < float(s["len"]) or s is spans[-1]:
                        at = max(0.0, min(pos, float(s["len"]) - WIN_S))
                        cut.append((s, at, min(WIN_S, float(s["len"]) - at)))
                        break
                    pos -= float(s["len"])
            cut = list({(s["file"], round(at)): (s, at, ln) for s, at, ln in cut}.values())
            print(f"  {v['id']}: {total / 60:.0f} min: {sum(c[2] for c in cut) / 60:.0f} of them are read, in {len(cut)} windows from start to end "
                  "(--inv-minutes 0: all)")
        for k, (s, at, ln) in enumerate(cut or [(s, 0.0, float(s["len"])) for s in spans]):
            u = {"vid": v["id"], "k": k, "src": s["file"], "at": round(at, 2), "len": round(ln, 2), "start": round(float(s["start"]) + at, 2), "file": s["file"]}
            if cut or _tall(s["file"]):
                u["file"] = str(wdir / f"{v['id']}_{k}_{int(at)}_{int(ln)}.mp4")
            out.append(u)
    return out


def _tall(f):
    """a file over 480p is read from a small copy: it is decoded three times"""
    import hd_clips
    p = hd_clips.probe(f)
    return bool(p) and min(p["w"], p["h"]) > 480


def small(u):
    """the window (or the small copy) of one piece, once"""
    f, src = Path(u["file"]), Path(u["src"])
    if f == src or f.exists() and f.stat().st_mtime >= src.stat().st_mtime:
        return
    part = f.with_suffix(".part.mp4")
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-ss", f"{u['at']:.2f}", "-t", f"{u['len']:.2f}", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
                        "-vf", "scale=-2:'min(360,ih)'", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "2",
                        "-c:a", "aac", "-b:a", "160k", str(part)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if p.returncode or not part.exists():
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{src.name} at {u['at']:.0f} s: {p.stderr.strip()[-160:]}")
    part.replace(f)


def _worker():
    priority.apply()
    cv2.setNumThreads(1)                                        # one core each: they work side by side


def one_piece(u, fps, inv, force):
    """everything that is read from one piece: moments, their frames, the sounds and theirs"""
    mdir, fdir, sdir = (Path(inv) / x for x in ("measure", "frames", "sound"))
    small(u)
    fr = file_items(u, u["vid"], u["k"], fps, mdir, fdir, force)
    snd, mus = sound_items(u, u["vid"], u["k"], fps, sdir, fr["items"])
    missing = [it for it in snd if not all(frame_path(fdir, it, x).exists() for x in it["strip"] + [it["key"]])]
    if missing:
        save_frames(Path(u["file"]), fps, missing, fdir / f"{u['vid']}_{u['k']}")
    return fr["items"] + snd, mus, fr["cuts"], fr.get("said", "read before")


def _read_before(u, inv):
    """this piece was measured by an earlier run: no other process is started for it"""
    f, c = Path(u["file"]), Path(inv) / "measure" / f"{u['vid']}_{u['k']}.json"
    return f.exists() and c.exists() and c.stat().st_mtime >= f.stat().st_mtime and (Path(inv) / "sound" / f"{u['vid']}_{u['k']}" / "sound_map.json").exists()


def measure_all(units, fps, inv, force):
    """{index: result}: several pieces at once; a line for each as it ends"""
    t0, out = time.time(), {}
    there = set() if force else {i for i, u in enumerate(units) if _read_before(u, inv)}
    n = min(len(units) - len(there), max(1, priority.jobs(8)))
    print(f"  measuring {len(units) - len(there)} pieces, {sum(u['len'] for i, u in enumerate(units) if i not in there) / 60:.0f} min, {n} at once"
          + (f"; {len(there)} were read by an earlier run" if there else ""), flush=True)

    def said(i):
        u = units[i]
        print(f"  {len(out)}/{len(units)} {u['vid']} {mmss(u['start'])}: {out[i][3]}, {time.time() - t0:.0f} s in all", flush=True)
    for i in sorted(there):
        out[i] = one_piece(units[i], fps, str(inv), force)
    if n <= 1:
        for i, u in enumerate(units):
            if i not in there:
                out[i] = one_piece(u, fps, str(inv), force)
                said(i)
        return out
    priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))       # the workers are born in efficiency mode
    with ProcessPoolExecutor(n, initializer=_worker) as ex:
        jobs = {ex.submit(one_piece, u, fps, str(inv), force): i for i, u in enumerate(units) if i not in there}
        for f in as_completed(jobs):
            out[jobs[f]] = f.result()
            said(jobs[f])
    return out


def save_frames(path, fps, items, d):
    """second pass: the frames the items show (256x144 jpg, named by frame index)"""
    d.mkdir(parents=True, exist_ok=True)
    need = set()
    for it in items:
        need.add(it["key"])
        need.update(it["strip"])
    for i, f in enumerate(decode(path, fps, 256, 144)):
        if i in need:
            cv2.imwrite(str(d / f"{i:06d}.jpg"), f, [cv2.IMWRITE_JPEG_QUALITY, 82])


def frame_path(fdir, it, idx):
    return fdir / f"{it['vid']}_{it['k']}" / f"{idx:06d}.jpg"


# ================================================================ sound
def sound_items(span, vid, k, fps, sdir, visual):
    """analyze.py sound on one sweep file (cached): effects as items, each tied to the picture event it lands on"""
    f = Path(span["file"])
    out = sdir / f"{vid}_{k}"
    js = out / "sound_map.json"
    if not js.exists() or js.stat().st_mtime < f.stat().st_mtime:
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(f)],
                            capture_output=True, text=True)
        if not pr.stdout.strip():
            return [], None
        out.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, str(HERE.parent / "analyze.py"), "sound", str(f), "--out", str(out)], capture_output=True, text=True)
    sm = json.loads(js.read_text(encoding="utf-8")) if js.exists() else None
    if not sm:
        return [], None
    off = float(span["start"])
    vis = sorted(((it["t"] - off, it["fam"], it.get("how") or "") for it in visual if it["fam"] not in ("shot", "move", "sound")))
    items = []
    for e in sm.get("events") or []:
        t = float(e["t"])
        near = min(vis, key=lambda v: abs(v[0] - t), default=None)
        on = near[1] if near and abs(near[0] - t) <= 0.25 else ("cut" if e.get("on_cut") else "nothing")
        a = int(round(t * fps))
        items.append({"fam": "sound", "a": a, "b": a + max(1, int(round(float(e.get("dur") or 0.3) * fps))), "key": a,
                      "strip": [max(0, a - 3), a, a + 3], "dur": r2(e.get("dur") or 0), "how": e.get("kind"), "on": on,
                      "db": e.get("db"), "vid": vid, "k": k, "t": r2(off + t), "t_end": r2(off + t + float(e.get("dur") or 0))})
    return items, sm.get("music")


def sound_check(items, units):
    """do the hits belong to the picture? Booms and whooshes read without taking the voice off are often bass notes and hats of the music: when they
    land on the graphics (and on the cuts) no more often than the same hits at random moments, the channel puts no effects on its graphics"""
    import sound_map
    seen = ("transition", "pop", "tick", "anim", "burst")

    def test(kinds, fams):
        tr = []
        for u in units:
            a, b = float(u["start"]), float(u["start"]) + float(u["len"])
            here = [it for it in items if it["vid"] == u["vid"] and it["k"] == u["k"]]
            tr.append(([it["t"] - a for it in here if it["fam"] == "sound" and (not kinds or it["how"] in kinds) and a <= it["t"] < b],
                       [it["t"] - a for it in here if it["fam"] in fams and a <= it["t"] < b], b - a))
        return sound_map.against_chance(tr)
    kinds = sorted({it["how"] for it in items if it["fam"] == "sound" and it["how"]})
    res = {"graphics": test(None, seen), "cuts": test(None, ("shot",)), "kinds": {k: test((k,), seen + ("shot",)) for k in kinds}}
    tests = [res["graphics"], res["cuts"], *res["kinds"].values()]
    n = res["graphics"]["n"]
    res["effects"] = None if n < 8 else any(t["better"] for t in tests)
    pct = lambda t: f"{round(100 * t['on'])} % ({round(100 * t['by_chance'])} % at random moments)"
    res["verdict"] = (f"too few hits to tell ({n})" if res["effects"] is None else
                      f"effects on its graphics: {pct(res['graphics'])} of {n} hits are on a graphic, {pct(res['cuts'])} on a cut" if res["effects"] else
                      f"no effects on its graphics: {pct(res['graphics'])} of {n} hits are on a graphic, {pct(res['cuts'])} on a cut: they are notes of the music, or they belong to what people and things do inside the picture "
                      "(a cartoon, a game, a filmed scene): listen to half a minute before you write down that there are none")
    return res


# ================================================================ embeddings + groups
def _look(p):
    """a small description of a picture: its colours and its edges by place. Only used to tell which pictures differ"""
    im = cv2.imread(p)
    if im is None:
        return np.zeros(16 * 9 * 4, np.float32)
    lab = cv2.cvtColor(cv2.resize(im, (16, 9), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
    g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (128, 72), interpolation=cv2.INTER_AREA)
    e = cv2.resize(cv2.morphologyEx(g, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)), (16, 9), interpolation=cv2.INTER_AREA).astype(np.float32)
    return np.concatenate([lab.ravel(), e.ravel()])


def most_different(F):
    """the order in which the pictures say the most: each next one is the farthest from all those before it. Ends when the rest
    is the same picture as one that is in"""
    far, order, i = np.full(len(F), np.inf), [], int(np.argmax(np.abs(F - F.mean(axis=0)).mean(axis=1)))
    while True:
        order.append(i)
        far = np.minimum(far, np.abs(F - F[i]).mean(axis=1))
        i = int(np.argmax(far))
        if far[i] < SAME:
            return order


def seen(paths, cache):
    """an embedding for every path: from the picture model, or from the closest picture it has seen"""
    import style_devices
    names = list(dict.fromkeys(paths))
    F = np.stack([_look(p) for p in names])
    order = most_different(F)
    dev = style_devices.device()
    known = style_devices.pictures([names[i] for i in order], cache, None if dev != "cpu" else MODEL_S)
    have = [i for i in order if names[i] in known]
    print(f"  {len(paths)} items show {len(names)} pictures, {len(order)} of them different; the model has seen {len(have)}, "
          "the others go with the closest one", flush=True)
    of, H_ = {}, F[have]
    for i, p in enumerate(names):
        of[p] = known[p] if p in known else known[names[have[int(np.argmin(np.abs(H_ - F[i]).mean(axis=1)))]]]
    return np.stack([of[p] for p in paths])


def embed(paths, cache):
    import style_devices
    texts, owner = [], []
    for key, kind, title, look, prompts in IL.CATEGORIES:
        for p in prompts:
            texts.append(p)
            owner.append(key)
    for p in BACKGROUND:
        texts.append(p)
        owner.append("_bg")
    E = seen(paths, cache)
    T, scale, bias = style_devices.text_side(texts)
    return E, E @ T.T * scale + bias, texts, np.array(owner)


def cluster(E, thr):
    if len(E) == 1:
        return [0]
    from scipy.cluster.hierarchy import fcluster, linkage
    Z = linkage(E.astype(np.float64), method="average", metric="cosine")
    return (fcluster(Z, t=thr, criterion="distance") - 1).tolist()


def build_groups(items, E, catp):
    """-> list of groups {id, fam, members[idx], ...}; singletons go to rare buckets by family + best category"""
    groups, rare = [], defaultdict(list)
    by_fam = defaultdict(list)
    for i, it in enumerate(items):
        by_fam[it["fam"]].append(i)
    for fam in FAM_ORDER:
        idx = by_fam.get(fam, [])
        if not idx:
            continue
        if fam in CLUSTER_T:
            lab = cluster(E[idx], CLUSTER_T[fam])
            cl = defaultdict(list)
            for i, l in zip(idx, lab):
                cl[l].append(i)
            parts = list(cl.values())
        elif fam == "move":
            cl = defaultdict(list)
            for i in idx:
                cl[items[i]["bin"]].append(i)
            parts = list(cl.values())
        else:                                             # sound: kind x what it lands on
            cl = defaultdict(list)
            for i in idx:
                on = items[i]["on"]
                cl[f"{items[i]['how']} on {on}"].append(i)
            parts = list(cl.values())
        for p in sorted(parts, key=lambda p: (-len({items[i]['vid'] for i in p}), -len(p))):
            if len(p) == 1 and fam in CLUSTER_T:
                i = p[0]
                cat = max(catp[i], key=catp[i].get) if catp[i] else "other"
                rare[(fam, cat if catp[i].get(cat, 0) >= 0.15 else "other")].append(i)
            else:
                groups.append({"fam": fam, "members": p})
    for (fam, cat), mem in sorted(rare.items(), key=lambda kv: (FAM_ORDER.index(kv[0][0]), kv[0][1])):
        for c in range(0, len(mem), MAX_PER_SHEET):
            groups.append({"fam": fam, "members": mem[c:c + MAX_PER_SHEET], "rare": True, "cat": cat})
    gi = ri = 0
    for g in groups:
        if g.get("rare"):
            ri += 1
            g["id"] = f"R{ri:03d}"
        else:
            gi += 1
            g["id"] = f"G{gi:03d}"
    return groups


# ================================================================ sheets
def _label(img, text, h=16, scale=0.38):
    bar = np.zeros((h, img.shape[1], 3), np.uint8)
    cv2.putText(bar, text[:int(img.shape[1] / 6)], (3, h - 4), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([bar, img])


def _img(p, w=160, h=90):
    im = cv2.imread(str(p)) if p and Path(p).exists() else None
    if im is None:
        im = np.full((h, w, 3), 40, np.uint8)
    return cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)


def strip_tile(it, fdir, num=None):
    ims = [_img(frame_path(fdir, it, x)) for x in it["strip"]]
    row = np.hstack(ims)
    if it.get("box"):
        x0, y0, x1, y1 = it["box"]
        last = len(ims) - 1
        cv2.rectangle(row, (int(last * 160 + x0 * 160), int(y0 * 90)), (int(last * 160 + x1 * 160) - 1, int(y1 * 90) - 1), (0, 255, 255), 1)
    head = f"{'#' + str(num) + ' ' if num else ''}{it['vid']}@{mmss(it['t'])} {it['dur']}s {it['fam']} {it.get('how') or ''}"
    if it["fam"] == "shot":
        head += f" cam {it['cam']['kind']}"
    if it["fam"] in ("move",):
        head += f" {it['bin']} z{it['cam'].get('zoom_pct_s')}%/s"
    if it["fam"] == "sound":
        head += f" on {it['on']}"
    return _label(row, head)


def grid(tiles, cols, title):
    w = max(t.shape[1] for t in tiles)
    h = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0] + 4, 0, w - t.shape[1] + 4, cv2.BORDER_CONSTANT, value=(25, 25, 25)) for t in tiles]
    while len(tiles) % cols:
        tiles.append(np.full_like(tiles[0], 25))
    g = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(len(tiles) // cols)])
    head = np.zeros((30, g.shape[1], 3), np.uint8)
    cv2.putText(head, title[:int(g.shape[1] / 9)], (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return np.vstack([head, g])


def spread(members, items, k=MAX_PER_SHEET):
    """up to k members, round-robin over the videos, in time order inside each"""
    byv = defaultdict(list)
    for i in sorted(members, key=lambda i: items[i]["t"]):
        byv[items[i]["vid"]].append(i)
    out, q = [], [list(v) for v in byv.values()]
    while len(out) < k and any(q):
        for v in q:
            if v and len(out) < k:
                out.append(v.pop(0))
    return out


# ================================================================ run
def run(reap, every=10.0, force=False, minutes=READ_MIN):
    t0 = time.time()
    reap = Path(reap)
    sw = json.loads((reap / "sweep.json").read_text(encoding="utf-8")) if (reap / "sweep.json").exists() else None
    if not sw or not sw.get("videos"):
        sys.exit(f"no {reap / 'sweep.json'} with videos: run `analyze.py channel sweep --out {reap}` first")
    inv = reap / "inventory"
    mdir, fdir, sdir, gdir, cdir, wdir = (inv / x for x in ("measure", "frames", "sound", "groups", "categories", "windows"))
    for d in (mdir, fdir, sdir, gdir, cdir, wdir):
        d.mkdir(parents=True, exist_ok=True)
    fps = float(every)
    items, music, cuts = [], {}, {}
    print(f"inventory: {len(sw['videos'])} videos, {sw.get('studied_min')} min at {fps:g} fps")
    units = pieces(sw["videos"], wdir, minutes)
    if not units:
        sys.exit("no sweep file left to read")
    got = measure_all(units, fps, inv, force)
    for i, u in enumerate(units):
        its, mus, cc, _ = got[i]
        cuts[f"{u['vid']}_{u['k']}"] = cc
        items += its
        if mus:
            music[f"{u['vid']}_{u['k']}"] = mus
    for i, it in enumerate(items):
        it["n"] = i
    print(f"  {len(items)} items: " + ", ".join(f"{f} {c}" for f, c in Counter(it['fam'] for it in items).most_common()), flush=True)
    # embeddings of every item's key frame (sound and move items borrow theirs too: for the category sheets)
    paths = [str(frame_path(fdir, it, it["key"])) for it in items]
    ok = [Path(p).exists() for p in paths]
    for i, o in enumerate(ok):
        if not o:                                        # a key frame past the end: use the last strip frame there is
            alt = [frame_path(fdir, items[i], x) for x in items[i]["strip"] if frame_path(fdir, items[i], x).exists()]
            if alt:
                paths[i] = str(alt[-1])
    E, lg, texts, owner = embed(paths, str(inv / "_siglip_cache.npz"))
    pr = np.exp(lg - lg.max(axis=1, keepdims=True))
    pr /= pr.sum(axis=1, keepdims=True)
    catp = []
    for i in range(len(items)):
        d = {c: float(pr[i, owner == c].sum()) for c in IL.CATEGORY_KEYS if (owner == c).any()}
        catp.append(d)
        items[i]["cat"] = {c: r2(v) for c, v in sorted(d.items(), key=lambda kv: -kv[1])[:3] if v >= 0.05}
    groups = build_groups(items, E, catp)
    sounds = defaultdict(list)
    for s in items:
        if s["fam"] == "sound":
            sounds[s["vid"]].append((s["t"], s["how"]))
    studied = sum(u["len"] for u in units) / 60
    check = sound_check(items, units)
    if check["graphics"]["n"]:
        print(f"  sound: {check['verdict']}", flush=True)
    if check["effects"] is False:                        # no group of pictures gets a sound that is only near it by accident
        sounds.clear()
    for g in groups:
        mem = g["members"]
        g["n"] = len(mem)
        g["videos"] = sorted({items[i]["vid"] for i in mem})
        g["per_min"] = r2(len(mem) / max(studied, 1e-6))
        cs = Counter()
        for i in mem:
            for c, v in items[i]["cat"].items():
                cs[c] += v
        g["tags"] = [c for c, _ in cs.most_common(3)]
        g["how"] = Counter((items[i].get("how") or items[i].get("bin") or "") for i in mem).most_common(2)
        snd = Counter(h for i in mem if g["fam"] != "sound" for t, h in sounds[items[i]["vid"]] if abs(t - items[i]["t"]) <= 0.25)
        g["sound"] = dict(snd.most_common(3))
        g["sheet"] = f"groups/{g['id']}.jpg"
        for i in mem:
            items[i]["group"] = g["id"]
    # sheets (the groups' own, review_sheets.group_pages, come at the end)
    for old in [*inv.glob("INDEX_*.jpg"), *gdir.glob("*.jpg")]:
        old.unlink()
    for p, c in enumerate(range(0, len(groups), 36), 1):
        tiles = []
        for g in groups[c:c + 36]:
            rep = items[spread(g["members"], items, 1)[0]]
            im = _img(frame_path(fdir, rep, rep["key"]), 256, 144)
            tiles.append(_label(_label(im, f"{g['fam']} {g['n']}x {len(g['videos'])}v {g['tags'][0] if g['tags'] else ''}", 15, 0.36),
                                f"{g['id']} {(g['how'][0][0] if g['how'] and g['how'][0][0] else '')}", 16, 0.42))
        cv2.imwrite(str(inv / f"INDEX_{p:02d}.jpg"), grid(tiles, 6, f"inventory index page {p}: one tile per group (full sheets in groups/)"),
                    [cv2.IMWRITE_JPEG_QUALITY, 80])
    for c in IL.CATEGORY_KEYS:
        sc = sorted(((catp[i].get(c, 0), i) for i in range(len(items)) if items[i]["fam"] not in ("sound",)), reverse=True)
        top = [i for s, i in sc[:MAX_PER_SHEET] if s >= 0.08]
        p = cdir / f"{c}.jpg"
        if not top:
            p.unlink(missing_ok=True)
            continue
        tiles = [_label(_img(frame_path(fdir, items[i], items[i]["key"]), 256, 144),
                        f"{items[i]['group']} {items[i]['vid']}@{mmss(items[i]['t'])} {catp[i].get(c, 0):.2f}", 15, 0.36) for i in top]
        cv2.imwrite(str(p), grid(tiles, 6, f"category {c}: the items a picture model ranks highest (it can be wrong: look)"),
                    [cv2.IMWRITE_JPEG_QUALITY, 80])
    write_labels(inv, groups, items, check)
    cm = inv / "CATEGORIES.md"
    cm.write_text(IL.categories_md(cm.read_text(encoding="utf-8") if cm.exists() else None), encoding="utf-8")
    res = {"made": time.strftime("%Y-%m-%d %H:%M"), "fps": fps,
           "videos": [{"id": v["id"], "title": v.get("title"), "duration": v.get("duration"),
                       "spans": [[u["start"], u["len"]] for u in units if u["vid"] == v["id"]]} for v in sw["videos"]],
           "studied_min": r2(studied), "items": items, "music": music, "sound_check": check,
           "groups": [{k: g[k] for k in ("id", "fam", "n", "videos", "per_min", "tags", "how", "sound", "sheet", "members")}
                      | ({"rare": True, "cat": g.get("cat")} if g.get("rare") else {}) for g in groups],
           "counts": dict(Counter(it["fam"] for it in items))}
    (inv / "inventory.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    import review_sheets                                 # groups/<id>.jpg with a number on every item, and OVERVIEW_NN.jpg, 12 groups a page
    over = review_sheets.group_pages(inv)
    ng, nr = sum(1 for g in groups if not g.get("rare")), sum(1 for g in groups if g.get("rare"))
    print(f"inventory -> {inv}: {len(items)} items, {ng} groups + {nr} rare buckets, "
          f"{len(over)} overview pages, {len(list(inv.glob('INDEX_*.jpg')))} index pages, {len(list(cdir.glob('*.jpg')))} category sheets, {time.time() - t0:.0f} s")
    print(f"Next: view every OVERVIEW page (12 groups each), the group sheet where that does not settle it, label every line of {inv / 'LABELS.md'}, answer {cm}, then run.py status.")


def write_labels(inv, groups, items, check=None):
    """LABELS.md, keeping the labels of an earlier run for groups whose members stayed together"""
    p = inv / "LABELS.md"
    old_lab = IL.parse_labels(p.read_text(encoding="utf-8")) if p.exists() else {}
    old_mem = {}
    oj = inv / "inventory.json"
    if oj.exists() and old_lab:
        try:
            o = json.loads(oj.read_text(encoding="utf-8"))
            key = lambda it: f"{it['fam']}|{it['vid']}|{it['t']:.1f}"
            oi = o["items"]
            old_mem = {g["id"]: {key(oi[i]) for i in g["members"]} for g in o["groups"]}
        except Exception:
            old_mem = {}
    L = IL.LABELS_HEAD.rstrip("\n").split("\n") + [""]
    carried = 0
    for fam in FAM_ORDER:
        gs = [g for g in groups if g["fam"] == fam]
        if not gs:
            continue
        L += [f"## {fam} ({len(gs)} groups)", ""]
        if fam == "sound" and check:
            L += [f"Against chance: {check['verdict']}.", ""]
        for g in gs:
            lab = "?"
            if old_mem:
                mine = {f"{items[i]['fam']}|{items[i]['vid']}|{items[i]['t']:.1f}" for i in g["members"]}
                best = max(old_mem, key=lambda o: len(old_mem[o] & mine), default=None)
                if best and old_lab.get(best) and old_lab[best] != "?":
                    ov = len(old_mem[best] & mine)
                    if (g.get("rare") and old_mem[best] == mine) or (not g.get("rare") and ov >= 0.5 * len(mine) and not best.startswith("R")):
                        lab = old_lab[best]
                        carried += 1
            if lab == "?" and fam == "sound" and check and check["effects"] is False:
                lab = "base: notes of the music, no better than chance"
            how = ", ".join(h for h, _ in g["how"] if h)
            L.append(f"- {g['id']} {fam}{' RARE ' + str(g.get('cat')) if g.get('rare') else ''} {g['n']}x {len(g['videos'])} videos "
                     f"{g['per_min']}/min{' [' + how + ']' if how else ''} tags: {', '.join(g['tags']) or '-'}"
                     f"{' sound: ' + ', '.join(f'{k} {v}' for k, v in g['sound'].items()) if g['sound'] else ''} "
                     f"sheet {g['sheet']} -> {lab}")
        L.append("")
    p.write_text("\n".join(L), encoding="utf-8")
    if carried:
        print(f"  {carried} labels carried over from the last run")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reap")
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--minutes", type=float, default=READ_MIN, help="minutes read of a video over 20 min (0: all)")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    priority.apply()
    run(a.reap, a.fps, a.force, a.minutes)
