#!/usr/bin/env python3
"""
Events map: WHERE to look in a video when studying its style (labels popping in, counters ticking, cards switching,
flashes, holds, sound effects landing on a pop).

    python analyze.py events VIDEO --out DIR [--analysis analysis.json] [--strips N] [--grid 8x6] [--fps F]

One decode at ~160x90 (grey + a colour mean per cell). The frame is split into a grid of cells. Per cell and frame:
the difference to the previous frame (d_prev, plus the share of pixels that moved) and to the cell's state at its
last hold (d_ref: the cell as it was the last time it sat still for a few frames). Changes are grouped into regions
(neighbouring cells changing at overlapping times) and typed:

    cut        most of the frame changes in one frame (taken from analysis.json when given)
    flash      the whole frame brightens and comes back down within a few frames
    appear     a region goes from background to content (more edges) and stays
    disappear  the reverse
    step       an instant (1-2 frame) change in a few cells that stays: a card switching, a counter ticking,
               an icon popping
    motion     sustained change in a region (global=true: the camera or the whole picture moves)
    hold       the whole frame still for more than 0.5 s

Audio: mono 16 kHz, spectral-flux onsets, a beat period by autocorrelation when the track has a steady beat.
An event within 2 frames of a strong onset gets audio_hit=true (a sound effect on a pop is a device sign); compare
the hit rate with the chance rate in events.json before reading anything into it.

Then device events (appear / disappear / step / flash) are grouped into WINDOWS (dense clusters inside one shot),
a region that keeps changing in the same place becomes a PATTERN (a ticking counter, labels always at one spot),
and windows are ranked. Writes into DIR:

    events.json     meta, audio (onsets, beat), every event, patterns, ranked windows
    timeline.png    time on x, one row per event kind (+ activity, audio onsets, windows): the rhythm at a glance
    strips/wNN_*/   with --strips N: a dense frame strip (analyze.py frames) per top window, region box drawn in yellow,
                    event frames tagged - VIEW THESE

Coordinates: box = [x0, y0, x1, y1] as fractions of the frame (0-1). Times in seconds from the start of the file.
Needs ffmpeg/ffprobe on PATH, numpy, opencv-python.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
DEVICE_KINDS = ("appear", "disappear", "step", "flash")
KIND_ROWS = ["cut", "flash", "hold", "motion", "appear", "disappear", "step"]
KIND_COL = {"cut": (230, 230, 230), "flash": (120, 255, 255), "hold": (110, 110, 110), "motion": (200, 120, 60),
            "appear": (90, 220, 90), "disappear": (80, 80, 230), "step": (60, 200, 255)}   # BGR

# thresholds (grey levels on the 160x90 picture)
PIX_MOVE = 18        # a pixel "moved" when it changes more than this between frames
ACT_SHARE = 0.02     # a cell is active when this share of its pixels moved ...
ACT_MEAN = 3.5       # ... or its mean change is over this
HOLD_K = 4           # still frames before a cell's reference state is refreshed
PERSIST_REF = 3.0    # mean change vs the hold state for a change to count as lasting
PERSIST_SHARE = 0.03
INK_GAIN = 1.2       # edge-energy change for appear / disappear
JITTER_CLEAN = 1.2   # median frame-to-frame change around a pop: graphics sit near 0, camera footage over 1.2
BUSY_MAX = 0.3       # a pop whose own cells are active more than this share of the 0.4 s before / after is dropped


def run(cmd, binary=False):
    return subprocess.run(cmd, capture_output=True, text=not binary,
                          **({} if binary else {"encoding": "utf-8", "errors": "replace"}))


def r3(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 3)


# ---------------------------------------------------------------- probe / decode
def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)])
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:400]}")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    if not v:
        sys.exit("no video stream")
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    w, h = int(v["width"]), int(v["height"])
    for sd in v.get("side_data_list", []) or []:
        if abs(int(sd.get("rotation", 0) or 0)) in (90, 270):
            w, h = h, w
    dur = float(d["format"].get("duration") or v.get("duration") or 0)
    has_audio = any(s["codec_type"] == "audio" for s in d["streams"])
    return {"width": w, "height": h, "fps": fps, "duration": dur, "has_audio": has_audio}


def decode(path, W, H, rows, cols, fps_opt):
    """grey frames (list of HxW uint8) and the colour mean of every cell (T x rows x cols x 3, RGB)."""
    vf = (f"fps={fps_opt}," if fps_opt else "") + f"scale={W}:{H}:flags=area,format=rgb24"
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", vf, "-f", "rawvideo", "-"],
                            stdout=subprocess.PIPE)
    fsz = W * H * 3
    greys, cols_mean = [], []
    ch, cw = H // rows, W // cols
    wts = np.array([0.299, 0.587, 0.114], np.float32)
    while True:
        buf = proc.stdout.read(fsz * 64)
        if not buf:
            break
        n = len(buf) // fsz
        fr = np.frombuffer(buf[:n * fsz], np.uint8).reshape(n, H, W, 3)
        g = (fr.astype(np.float32) @ wts).round().clip(0, 255).astype(np.uint8)
        greys.extend(list(g))
        cols_mean.append(fr.reshape(n, rows, ch, cols, cw, 3).mean(axis=(2, 4)).astype(np.float32))
    proc.wait()
    if not greys:
        sys.exit("no frames decoded (codec not supported by this ffmpeg?)")
    return greys, np.concatenate(cols_mean)


def cellview(g, rows, cols):
    H, W = g.shape
    return g.reshape(rows, H // rows, cols, W // cols).transpose(0, 2, 1, 3)


# ---------------------------------------------------------------- per-cell curves
def camera_step(prev_u8, cur_u8, corners):
    """global move between two small frames (shift + zoom + roll) from tracked corners, RANSAC so a label popping or
    a character walking does not bend it. Returns the 2x3 matrix or None (no reliable move / no move)."""
    pts = cv2.goodFeaturesToTrack(prev_u8, maxCorners=160, qualityLevel=0.01, minDistance=4)
    if pts is None or len(pts) < 12:
        return None
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev_u8, cur_u8, pts, None, winSize=(15, 15), maxLevel=2)
    good = st.ravel() == 1
    if good.sum() < 12:
        return None
    M, inl = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC, ransacReprojThreshold=0.6)
    if M is None or inl.sum() < max(10, 0.5 * good.sum()):
        return None
    moved = np.abs(corners @ M[:, :2].T + M[:, 2] - corners).max()
    return M if 0.25 <= moved <= 15 else None


def cell_curves(greys, rows, cols):
    """per frame and cell: d_prev (mean change), share (pixels that moved), ink (edge energy); global luma and the
    camera move (dx, dy in px of the small picture, zoom per frame). The camera move (pan, zoom, roll) is removed
    before differencing, so labels on a panning or zooming map still read as still."""
    T = len(greys)
    dprev = np.zeros((T, rows, cols), np.float32)
    share = np.zeros((T, rows, cols), np.float32)
    ink = np.zeros((T, rows, cols), np.float32)
    luma = np.zeros(T, np.float32)
    cam = np.zeros((T, 3), np.float32)
    H, W = greys[0].shape
    corners = np.float32([[0, 0], [W, 0], [0, H], [W, H]])
    ones = np.ones((H, W), np.float32)
    prev = None
    for t, g in enumerate(greys):
        f = g.astype(np.int16)
        luma[t] = f.mean()
        gx = np.zeros_like(f)
        gy = np.zeros_like(f)
        gx[:, 1:] = np.abs(np.diff(f, axis=1))
        gy[1:, :] = np.abs(np.diff(f, axis=0))
        ink[t] = cellview(gx + gy, rows, cols).mean(axis=(2, 3))
        if prev is not None:
            M = camera_step(greys[t - 1], g, corners)
            if M is not None:
                cam[t] = (M[0, 2], M[1, 2], math.hypot(M[0, 0], M[1, 0]))
                ref = cv2.warpAffine(greys[t - 1], M, (W, H), flags=cv2.INTER_LINEAR,
                                     borderMode=cv2.BORDER_REPLICATE).astype(np.int16)
                valid = cv2.warpAffine(ones, M, (W, H), flags=cv2.INTER_NEAREST) > 0.5
                ad = np.abs(f - ref) * valid      # the strip that scrolled in is unknown, not a change
            else:
                ad = np.abs(f - prev)
            cv = cellview(ad, rows, cols)
            dprev[t] = cv.mean(axis=(2, 3))
            share[t] = (cv > PIX_MOVE).mean(axis=(2, 3))
        prev = f
    return dprev, share, ink, luma, cam


def ref_curves(greys, active, cut_frames, rows, cols):
    """d_ref: each cell vs its state at its last hold (still for HOLD_K frames). Reset at cuts."""
    T = len(greys)
    dref = np.zeros((T, rows, cols), np.float32)
    ref = cellview(greys[0].astype(np.int16), rows, cols).copy()
    still = np.zeros((rows, cols), np.int32)
    cuts = set(cut_frames)
    for t in range(T):
        cv = cellview(greys[t].astype(np.int16), rows, cols)
        if t in cuts:
            ref = cv.copy()
            still[:] = 0
            continue
        dref[t] = np.abs(cv - ref).mean(axis=(2, 3))
        still = np.where(active[t], 0, still + 1)
        upd = still >= HOLD_K
        if upd.any():
            ref[upd] = cv[upd]
    return dref


# ---------------------------------------------------------------- cuts / flashes
def own_cuts(dprev, share, fps, min_gap_s=0.25):
    D = dprev.mean(axis=(1, 2))
    S = (share > 0.25).mean(axis=(1, 2))
    n = len(D)
    out, last = [], -10 ** 9
    gap = max(1, int(min_gap_s * fps))
    for i in range(1, n):
        if S[i] < 0.7 or D[i] < 10:
            continue
        nb = np.concatenate([D[max(1, i - 5):i - 1], D[i + 2:i + 7]])
        med = float(np.median(nb)) if len(nb) else 0.0
        if D[i] < 3 * max(med, 1.0):
            continue
        if (i > 1 and D[i - 1] > 0.5 * D[i]) or (i + 1 < n and D[i + 1] > 0.5 * D[i]):
            continue
        if i - last < gap:
            continue
        out.append(i)
        last = i
    return out


def find_flashes(luma, fps, max_len=6, rise=22):
    out = []
    n = len(luma)
    i = 1
    while i < n - 1:
        base = luma[i - 1]
        j = i if luma[i] - base >= rise else (i + 1 if luma[min(n - 1, i + 1)] - base >= rise and
                                                   luma[i] - base >= rise * 0.4 else None)
        if j is None:
            i += 1
            continue
        peak = luma[i:j + 1].max()
        end = None
        for k in range(j + 1, min(n, j + 1 + max_len)):
            if luma[k] <= base + 0.4 * (peak - base):
                end = k
                break
        if end is not None:
            out.append((i, end, float(peak - base)))
            i = end + 1
        else:
            i += 1
    return out


# ---------------------------------------------------------------- runs -> regions
def cell_runs(active, seg_of, rows, cols, gap=1):
    runs = []
    T = active.shape[0]
    for r in range(rows):
        for c in range(cols):
            a = active[:, r, c]
            idx = np.flatnonzero(a)
            if not len(idx):
                continue
            s = idx[0]
            p = idx[0]
            for x in idx[1:]:
                if x - p > gap + 1 or seg_of[x] != seg_of[p]:
                    runs.append((int(s), int(p) + 1, r, c))
                    s = x
                p = x
            runs.append((int(s), int(p) + 1, r, c))
    return runs


def cluster_runs(runs):
    """union-find: runs of 8-neighbour cells whose time spans overlap (1 frame slack) join one region."""
    parent = list(range(len(runs)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    order = sorted(range(len(runs)), key=lambda k: runs[k][0])
    live = []
    for k in order:
        a, b, r, c = runs[k]
        live = [j for j in live if runs[j][1] + 1 >= a]
        for j in live:
            if abs(runs[j][2] - r) <= 1 and abs(runs[j][3] - c) <= 1:
                pa, pb = find(j), find(k)
                if pa != pb:
                    parent[pa] = pb
        live.append(k)
    groups = {}
    for k in range(len(runs)):
        groups.setdefault(find(k), []).append(runs[k])
    return list(groups.values())


def tight_box(greys, before, after, cells, rows, cols):
    H, W = greys[0].shape
    ch, cw = H // rows, W // cols
    rs = [r for r, _ in cells]
    cs = [c for _, c in cells]
    y0, y1, x0, x1 = min(rs) * ch, (max(rs) + 1) * ch, min(cs) * cw, (max(cs) + 1) * cw
    d = np.abs(greys[after][y0:y1, x0:x1].astype(np.int16) - greys[before][y0:y1, x0:x1].astype(np.int16)) > 20
    m = np.zeros((rows, cols), bool)
    for r, c in cells:
        m[r, c] = True
    cellmask = np.kron(m, np.ones((ch, cw), bool))[y0:y1, x0:x1]
    d &= cellmask
    if d.sum() >= 3:
        ys, xs = np.nonzero(d)
        return [(x0 + xs.min()) / W, (y0 + ys.min()) / H, (x0 + xs.max() + 1) / W, (y0 + ys.max() + 1) / H]
    return [x0 / W, y0 / H, x1 / W, y1 / H]


def hexcol(rgb):
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in rgb)


# ---------------------------------------------------------------- audio
def audio_onsets(path, sr=16000, hop=160, win=512):
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
              binary=True).stdout
    x = np.frombuffer(raw, np.float32)
    if len(x) < sr:
        return None
    n = 1 + (len(x) - win) // hop
    hann = np.hanning(win).astype(np.float32)
    prev = None
    flux = np.zeros(n, np.float32)
    rms = np.zeros(n, np.float32)
    hf = np.zeros(n, np.float32)
    k_hf = int(3000 / (sr / win))
    for s in range(0, n, 4096):
        e = min(n, s + 4096)
        idx = np.arange(s, e)[:, None] * hop + np.arange(win)[None, :]
        fr = x[idx]
        rms[s:e] = np.sqrt((fr ** 2).mean(axis=1) + 1e-12)
        mag = np.log1p(200 * np.abs(np.fft.rfft(fr * hann, axis=1)))
        if prev is not None:
            mag_d = np.diff(np.vstack([prev[None], mag]), axis=0)
        else:
            mag_d = np.vstack([np.zeros((1, mag.shape[1]), np.float32), np.diff(mag, axis=0)])
        pos = np.maximum(mag_d, 0)
        flux[s:e] = pos.sum(axis=1)
        hf[s:e] = pos[:, k_hf:].sum(axis=1) / np.maximum(pos.sum(axis=1), 1e-6)
        prev = mag[-1]
    hop_s = hop / sr
    env = flux
    # adaptive threshold: local median (1 s) + k * global MAD
    L = int(1.0 / hop_s)
    pad = np.pad(env, (L // 2, L // 2), mode="edge")
    step = 5   # median every 50 ms, interpolated
    pts = np.arange(0, n, step)
    med_pts = np.array([np.median(pad[p:p + L]) for p in pts])
    loc = np.interp(np.arange(n), pts, med_pts)
    mad = float(np.median(np.abs(env - np.median(env)))) * 1.4826 + 1e-6
    z = (env - loc) / mad
    onsets = []
    lm = 5   # local max over +-50 ms
    for i in range(1, n - 1):
        if z[i] < 2.5:
            continue
        if env[i] < env[max(0, i - lm):i + lm + 1].max():
            continue
        if onsets and i - onsets[-1][0] < lm:
            continue
        onsets.append((i, float(z[i]), float(hf[i])))
    # beat period by autocorrelation of the onset envelope (0.3 - 1.5 s)
    e = np.clip(z, 0, None)
    e = e - e.mean()
    beat = {"steady": False}
    if n > int(8 / hop_s):
        f = np.fft.rfft(e, 2 * n)
        ac = np.fft.irfft(f * np.conj(f))[:n]
        ac /= ac[0] + 1e-9
        lo, hi = int(0.3 / hop_s), int(1.5 / hop_s)
        if hi < n:
            lag = lo + int(np.argmax(ac[lo:hi]))
            conf = float(ac[lag])
            beat = {"period_s": r3(lag * hop_s), "bpm": r3(60 / (lag * hop_s)), "confidence": r3(conf),
                    "steady": conf >= 0.2}
            if beat["steady"]:
                phases = [e[p::lag].sum() for p in range(lag)]
                beat["phase_s"] = r3(int(np.argmax(phases)) * hop_s)
    return {"hop_s": hop_s, "onsets": onsets, "env": env, "rms": rms, "beat": beat}


# ---------------------------------------------------------------- main analysis
def build_events(greys, colmean, fps, rows, cols, cut_frames, flashes, cc):
    T = len(greys)
    dprev, share, ink, luma, cam = cc
    # noise floor per cell (grain, compression shimmer): activity must stand out of it
    noise = np.median(dprev, axis=0)
    active = (share >= ACT_SHARE) | (dprev >= np.maximum(ACT_MEAN, 3 * noise)[None])
    blocked = np.zeros(T, bool)
    for c in cut_frames:
        blocked[c] = True
    for a, b, _ in flashes:
        blocked[a:b + 1] = True
    blocked[0] = True
    active[blocked] = False
    dref = ref_curves(greys, active, cut_frames, rows, cols)

    bounds = [0] + sorted(set(c for c in cut_frames if 0 < c < T)) + [T]
    seg_of = np.zeros(T, np.int32)
    for k in range(len(bounds) - 1):
        seg_of[bounds[k]:bounds[k + 1]] = k

    events = []
    for c in cut_frames:
        events.append({"kind": "cut", "f": int(c), "f_end": int(c) + 1})
    for a, b, rise in flashes:
        carries = float(np.abs(greys[min(T - 1, b + 1)].astype(np.int16) -
                           greys[max(0, a - 1)].astype(np.int16)).mean()) > 25
        events.append({"kind": "flash", "f": int(a), "f_end": int(b), "rise": r3(rise), "hides_cut": carries})

    # holds: the whole frame still
    still = ~active.any(axis=(1, 2))
    still[blocked] = False
    t = 0
    while t < T:
        if still[t]:
            u = t
            while u < T and still[u]:
                u += 1
            if (u - t) / fps > 0.5:
                events.append({"kind": "hold", "f": t, "f_end": u})
            t = u
        else:
            t += 1

    # regions: short runs and long runs clustered apart so a looping animation does not swallow a pop next to it
    runs = cell_runs(active, seg_of, rows, cols)
    long_f = int(1.0 * fps)
    groups = cluster_runs([r for r in runs if r[1] - r[0] <= long_f]) + \
        cluster_runs([r for r in runs if r[1] - r[0] > long_f])
    ncell = rows * cols
    act_count = active.sum(axis=(1, 2))
    blips = busy_n = 0
    for g in groups:
        a = min(r[0] for r in g)
        b = max(r[1] for r in g)
        cells = sorted({(r[2], r[3]) for r in g})
        seg = seg_of[a]
        s0, s1 = bounds[seg], bounds[seg + 1]
        before = a - 1 if a - 1 >= s0 and not blocked[a - 1] else a
        after = min(b + 1, s1 - 1)
        cr = tuple(np.array(cells).T)
        dur_f = b - a
        glob = float(np.mean(act_count[a:b] / ncell)) >= 0.6 and len(cells) >= 0.6 * ncell
        d_after = float(dref[after][cr].mean())
        d_direct = np.abs(greys[after].astype(np.int16) - greys[before].astype(np.int16))
        ch, cw = greys[0].shape[0] // rows, greys[0].shape[1] // cols
        sh = float(np.mean([(d_direct[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] > 20).mean() for r, c in cells]))
        persistent = d_after >= PERSIST_REF or sh >= PERSIST_SHARE
        ink_b = float(ink[before][cr].mean())
        ink_a = float(ink[after][cr].mean())
        gain = ink_a - ink_b
        rel = (ink_a + 1) / (ink_b + 1)
        instant = dur_f <= 2
        dur_s = dur_f / fps
        content = "in" if gain > INK_GAIN and rel > 1.2 else ("out" if gain < -INK_GAIN and rel < 0.83 else "swap")
        if glob:
            kind = "motion"
        elif persistent:
            if instant and len(cells) <= 6:
                kind = "step"
            elif content == "in":
                kind = "appear"
            elif content == "out":
                kind = "disappear"
            elif dur_s >= 1.0:
                kind = "motion"
            else:
                kind = "step"
        else:
            if dur_s >= 0.3:
                kind = "motion"
            else:
                blips += 1
                continue
        # how busy the region is around the change, and the rest of the frame: a pop in a still picture is a
        # device; the same change in living footage (walkers, leaves, a slow zoom) is content
        q = max(3, int(0.4 * fps))
        pre = active[max(s0 + 1, a - q):a][(slice(None),) + cr]
        post = active[b:min(s1, b + q)][(slice(None),) + cr]
        busy = max(float(pre.mean()) if pre.size else 0.0, float(post.mean()) if post.size else 0.0)
        jw = np.concatenate([dprev[max(s0 + 1, a - q):a][(slice(None),) + cr].ravel(),
                             dprev[b:min(s1, b + q)][(slice(None),) + cr].ravel()])
        jitter = float(np.median(jw)) if jw.size else 0.0
        near = np.zeros((rows, cols), bool)
        for r, c in cells:
            near[max(0, r - 1):r + 2, max(0, c - 1):c + 2] = True
        span = active[max(s0 + 1, a - q):min(s1, b + q)][:, ~near] if (~near).any() else np.zeros((1, 1))
        around = float(span.mean()) if span.size else 0.0
        clean = jitter <= JITTER_CLEAN
        if kind in DEVICE_KINDS and (busy > BUSY_MAX or (kind == "step" and not clean)):
            busy_n += 1
            continue
        ev = {"kind": kind, "f": int(a), "f_end": int(b), "cells": len(cells), "global": bool(glob),
              "busy": r3(busy), "jitter": r3(jitter), "clean": bool(clean), "still_around": r3(1 - around),
              "instant": bool(instant), "content": content, "ink_gain": r3(gain), "d_ref": r3(d_after),
              "changed_share": r3(sh)}
        ev["box"] = [r3(v) for v in (tight_box(greys, before, after, cells, rows, cols)
                                     if kind != "motion" else
                                     [min(c for _, c in cells) / cols, min(r for r, _ in cells) / rows,
                                      (max(c for _, c in cells) + 1) / cols, (max(r for r, _ in cells) + 1) / rows])]
        if kind in ("appear", "step"):
            ev["cell_color_after"] = hexcol(colmean[after][cr].mean(axis=0))
        events.append(ev)
    curves = {"active_share": act_count / ncell, "luma": luma, "cam": cam}
    return events, curves, {"blips": blips, "busy": busy_n}


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / u if u > 0 else 0.0


def union_box(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def find_patterns(events):
    dev = [e for e in events if e["kind"] in ("appear", "disappear", "step")]
    pats = []
    for e in sorted(dev, key=lambda e: e["t"]):
        best, bi = None, 0.0
        for p in pats:
            v = iou(p["box"], e["box"])
            if v > bi:
                best, bi = p, v
        if best is not None and bi >= 0.35:
            best["members"].append(e)
            n = len(best["members"])
            best["box"] = [(best["box"][k] * (n - 1) + e["box"][k]) / n for k in range(4)]
        else:
            pats.append({"box": list(e["box"]), "members": [e]})
    out = []
    for p in pats:
        m = p["members"]
        if len(m) < 3:
            continue
        ts = [e["t"] for e in m]
        iv = np.diff(ts)
        kinds = {}
        for e in m:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        out.append({"id": len(out) + 1, "box": [r3(v) for v in p["box"]], "count": len(m), "kinds": kinds,
                    "times": [r3(t) for t in ts], "median_interval_s": r3(np.median(iv)),
                    "regularity": r3(1 - min(1, float(np.std(iv) / (np.mean(iv) + 1e-6)))),
                    "audio_hits": sum(1 for e in m if e.get("audio_hit"))})
        for e in m:
            e["pattern"] = out[-1]["id"]
    return out


def is_local_motion(e):
    """motion confined to a small part of an otherwise still picture: a counter rolling, a line drawing on,
    an animated icon. Worth a look like a pop."""
    if e["kind"] != "motion" or e.get("global"):
        return False
    bx = e["box"]
    return (bx[2] - bx[0]) * (bx[3] - bx[1]) <= 0.35 and e.get("still_around", 0) >= 0.85


def build_windows(events, cut_times, gap_s=0.8, max_s=4.0):
    dev = sorted([e for e in events if e["kind"] in DEVICE_KINDS or is_local_motion(e)], key=lambda e: e["t"])
    shot_of = lambda t: int(np.searchsorted(cut_times, t + 1e-6))
    wins, cur = [], []
    for e in dev:
        if cur and (e["t"] - max(x["end"] for x in cur) > gap_s or shot_of(e["t"]) != shot_of(cur[0]["t"])):
            wins.append(cur)
            cur = []
        cur.append(e)
    if cur:
        wins.append(cur)

    def split(w):
        """a chain longer than max_s is cut at its largest pause, until every part fits a strip"""
        if len(w) < 2 or max(e["end"] for e in w) - w[0]["t"] <= max_s:
            return [w]
        gaps = [w[i + 1]["t"] - w[i]["t"] for i in range(len(w) - 1)]
        k = int(np.argmax(gaps)) + 1
        return split(w[:k]) + split(w[k:])
    wins = [part for w in wins for part in split(w)]
    W = {"appear": 1.5, "step": 1.2, "disappear": 0.8, "flash": 1.0}
    out = []
    for w in wins:
        boxes = [e["box"] for e in w if "box" in e]
        box = union_box(boxes) if boxes else [0, 0, 1, 1]
        kinds = {}
        for e in w:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        hits = sum(1 for e in w if e.get("audio_hit"))
        pats = sorted({e["pattern"] for e in w if e.get("pattern")})
        small = sum(1 for e in w if "box" in e and (e["box"][2] - e["box"][0]) * (e["box"][3] - e["box"][1]) < 0.15)
        still = float(np.mean([e.get("still_around", 1.0) for e in w]))
        clean = float(np.mean([e.get("clean", True) for e in w]))
        base = sum(W.get(e["kind"], 1.0 + min(2.0, e["dur"]) / 2) for e in w)
        score = (base + 0.6 * hits + (1.0 if pats else 0) + 0.3 * small) * (0.4 + 0.6 * still) * (0.4 + 0.6 * clean)
        start, end = min(e["t"] for e in w), max(e["end"] for e in w)
        out.append({"start": r3(start), "end": r3(end), "box": [r3(v) for v in box], "n_events": len(w),
                    "kinds": kinds, "audio_hits": hits, "patterns": pats, "still_around": r3(still),
                    "clean": r3(clean), "score": r3(score),
                    "events": [{"kind": e["kind"], "t": e["t"], "box": e.get("box"), "audio_hit": e.get("audio_hit")}
                               for e in w]})
    # rank, keeping variety: a window whose patterns are all shown twice already counts half
    out.sort(key=lambda w: (-w["score"], w["start"]))
    shown = {}
    for w in out:
        w["rank_score"] = w["score"]
        if w["patterns"] and all(shown.get(p, 0) >= 2 for p in w["patterns"]):
            w["rank_score"] = r3(w["score"] * 0.5)
        for p in w["patterns"]:
            shown[p] = shown.get(p, 0) + 1
    out.sort(key=lambda w: (-w["rank_score"], w["start"]))
    for i, w in enumerate(out):
        w["rank"] = i + 1
    return out


def add_motion_windows(windows, events, cut_times, want):
    """when a video has few device events (character animation, 3D), local motion regions are worth a look too."""
    if len(windows) >= want:
        return windows
    mot = [e for e in events if e["kind"] == "motion" and not e.get("global")]
    mot.sort(key=lambda e: -(e["dur"] * (e["box"][2] - e["box"][0]) * (e["box"][3] - e["box"][1])))
    for e in mot[:want - len(windows)]:
        windows.append({"start": e["t"], "end": e["end"], "box": e["box"], "n_events": 1, "kinds": {"motion": 1},
                        "audio_hits": 0, "patterns": [], "score": r3(0.3), "events": [
                            {"kind": "motion", "t": e["t"], "box": e["box"], "audio_hit": None}],
                        "rank": len(windows) + 1})
    return windows


# ---------------------------------------------------------------- pictures
def timeline_png(path, events, windows, curves, audio, fps, dur, top_n):
    band_s = dur if dur <= 150 else 120.0
    nb = int(math.ceil(dur / band_s))
    W, LM = 1800, 96
    px = (W - LM - 10) / band_s
    rows = KIND_ROWS + ["activity", "audio", "windows"]
    rh = 22
    bh = len(rows) * rh + 34
    img = np.full((nb * bh + 10, W, 3), 24, np.uint8)
    font = cv2.FONT_HERSHEY_SIMPLEX
    act = curves["active_share"]
    onsets = audio["onsets"] if audio else []
    for b in range(nb):
        t0 = b * band_s
        y0 = b * bh + 6
        X = lambda t: int(LM + (t - t0) * px)
        for k, name in enumerate(rows):
            y = y0 + k * rh
            cv2.rectangle(img, (LM, y + 2), (W - 10, y + rh - 2), (34, 34, 34), -1)
            cv2.putText(img, name, (6, y + 16), font, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
        # time ticks
        yb = y0 + len(rows) * rh
        step = 1 if band_s <= 20 else (5 if band_s <= 150 else 10)
        for s in range(int(t0), int(min(dur, t0 + band_s)) + 1, step):
            x = X(s)
            cv2.line(img, (x, y0), (x, yb), (48, 48, 48), 1)
            cv2.putText(img, f"{s}s", (x - 8, yb + 14), font, 0.38, (170, 170, 170), 1, cv2.LINE_AA)
        for e in events:
            if e["end"] < t0 or e["t"] > t0 + band_s or e["kind"] not in KIND_ROWS:
                continue
            k = KIND_ROWS.index(e["kind"])
            y = y0 + k * rh
            col = KIND_COL[e["kind"]]
            x1, x2 = X(max(t0, e["t"])), X(min(t0 + band_s, e["end"]))
            if e["kind"] in ("hold", "motion") and x2 - x1 > 2:
                cv2.rectangle(img, (x1, y + 6), (x2, y + rh - 6), col if not e.get("global") else (140, 80, 40), -1)
            else:
                cv2.line(img, (x1, y + 3), (x1, y + rh - 3), col, 2)
                if e.get("audio_hit"):
                    cv2.circle(img, (x1, y + 4), 3, (255, 255, 255), -1)
        # activity: share of active cells per frame
        y = y0 + KIND_ROWS.__len__() * rh
        f0, f1 = int(t0 * fps), min(len(act), int((t0 + band_s) * fps))
        for x in range(LM, W - 10):
            fa = int(f0 + (x - LM) / px * fps)
            fb = max(fa + 1, int(f0 + (x + 1 - LM) / px * fps))
            if fa >= f1:
                break
            v = float(act[fa:min(fb, f1)].max())
            hgt = int(v * (rh - 4))
            if hgt:
                cv2.line(img, (x, y + rh - 2), (x, y + rh - 2 - hgt), (160, 160, 160), 1)
        # audio onsets, strong ones taller
        y = y0 + (len(KIND_ROWS) + 1) * rh
        if not audio:
            cv2.putText(img, "no audio track", (LM + 6, y + 15), font, 0.4, (150, 150, 150), 1, cv2.LINE_AA)
        for t, z, _ in onsets:
            if t0 <= t <= t0 + band_s:
                hgt = int(min(1.0, z / 12) * (rh - 4))
                cv2.line(img, (X(t), y + rh - 2), (X(t), y + rh - 2 - max(2, hgt)),
                         (90, 200, 250) if z >= audio.get("zthr", 6) else (90, 120, 150), 1)
        if audio and audio["beat"].get("steady"):
            per, ph = audio["beat"]["period_s"], audio["beat"].get("phase_s", 0)
            t = ph
            while t < t0 + band_s:
                if t >= t0:
                    cv2.circle(img, (X(t), y + 3), 1, (250, 250, 250), -1)
                t += per
        # windows
        y = y0 + (len(KIND_ROWS) + 2) * rh
        for w in windows:
            if w["end"] < t0 or w["start"] > t0 + band_s:
                continue
            top = w["rank"] <= top_n
            x1, x2 = X(max(t0, w["start"])), max(X(max(t0, w["start"])) + 3, X(min(t0 + band_s, w["end"])))
            cv2.rectangle(img, (x1, y + 4), (x2, y + rh - 4), (0, 200, 255) if top else (90, 90, 90), -1)
            if w["rank"] <= max(top_n, 10):
                cv2.putText(img, str(w["rank"]), (x1, y + 2), font, 0.35, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), img)


def strip_for_window(video, w, outdir, fps_native, rank):
    span = min(4.0, max(1.0, w["end"] - w["start"] + 0.7))
    at = (w["start"] + w["end"]) / 2
    if w["end"] - w["start"] + 0.7 > 4.0:          # long window: start at its beginning
        at = w["start"] - 0.3 + span / 2
    sfps = min(fps_native, max(6.0, 30.0 / span))
    d = outdir / f"w{rank:02d}_{w['start']:.1f}s"
    r = subprocess.run([sys.executable, str(HERE / "frames.py"), str(video), "--at", f"{at:.3f}",
                        "--span", f"{span:.3f}", "--fps", f"{sfps:.3f}", "--width", "400", "--out", str(d)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print(f"  strip {rank} failed: {r.stderr[-300:]}")
        return None
    # annotate frames.py's strip: region box on every tile, tags on the tiles where an event starts
    sp = d / "strip.jpg"
    img = cv2.imread(str(sp))
    files = sorted(d.glob("frame_*.jpg"))
    if img is None or not files:
        return str(sp)
    fh, fw = cv2.imread(str(files[0])).shape[:2]
    cols = min(6, len(files))
    start = max(0.0, at - span / 2)
    bx = w["box"]
    for i in range(len(files)):
        y, x = (i // cols) * (fh + 20), (i % cols) * fw
        cv2.rectangle(img, (x + int(bx[0] * fw), y + int(bx[1] * fh)),
                      (x + int(bx[2] * fw) - 1, y + int(bx[3] * fh) - 1), (0, 230, 255), 1)
        t = start + i / sfps
        tags = [e["kind"][0].upper() + ("*" if e.get("audio_hit") else "") for e in w["events"]
                if abs(e["t"] - t) < 0.5 / sfps]
        if tags:
            cv2.rectangle(img, (x, y), (x + 14 + 12 * len(" ".join(tags)), y + 16), (0, 0, 0), -1)
            cv2.putText(img, " ".join(tags), (x + 3, y + 12), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 230, 255), 1,
                        cv2.LINE_AA)
    cv2.imwrite(str(sp), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return str(sp)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--analysis", help="analysis.json from analyze.py: its shot starts are used as the cuts")
    ap.add_argument("--strips", type=int, default=0, help="dense frame strips for the top N windows")
    ap.add_argument("--grid", default="8x6", help="COLSxROWS (swapped automatically for vertical video)")
    ap.add_argument("--fps", type=float, default=None, help="analyse at this frame rate (default: native; "
                    "use 15 for videos over ~20 min to save memory)")
    a = ap.parse_args()

    video = Path(a.video)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    meta = probe(video)
    cols, rows = (int(v) for v in a.grid.lower().split("x"))
    if meta["height"] > meta["width"] and cols > rows:
        cols, rows = rows, cols
    long_side = 160
    if meta["width"] >= meta["height"]:
        W = max(cols, round(long_side / cols) * cols)
        H = max(rows, round(W * meta["height"] / meta["width"] / rows) * rows)
    else:
        H = max(rows, round(long_side / rows) * rows)
        W = max(cols, round(H * meta["width"] / meta["height"] / cols) * cols)
    fps = a.fps or meta["fps"]
    print(f"[1/4] decode {video.name} at {W}x{H}, {fps:.2f} fps, grid {cols}x{rows}")
    greys, colmean = decode(video, W, H, rows, cols, a.fps)
    T = len(greys)
    dur = T / fps

    # cuts
    cc = cell_curves(greys, rows, cols)
    dprev0, share0, _, luma0, _ = cc
    if a.analysis:
        an = json.loads(Path(a.analysis).read_text(encoding="utf-8"))
        cut_frames = sorted({int(round(s["start"] * fps)) for s in an["shots"][1:] if 0 < s["start"] * fps < T})
        cut_src = "analysis.json"
    else:
        cut_frames = own_cuts(dprev0, share0, fps)
        cut_src = "events.py"
    flashes = find_flashes(luma0, fps)
    flash_frames = {f for fa, fb, _ in flashes for f in range(fa, fb + 1)}
    cut_frames = [c for c in cut_frames if c not in flash_frames or a.analysis]

    print(f"[2/4] cells: {len(cut_frames)} cuts ({cut_src}), {len(flashes)} flashes")
    events, curves, blips = build_events(greys, colmean, fps, rows, cols, cut_frames, flashes, cc)
    for e in events:
        e["t"] = r3(e["f"] / fps)
        e["end"] = r3(e["f_end"] / fps)
        e["dur"] = r3((e["f_end"] - e["f"]) / fps)

    print("[3/4] audio")
    audio = audio_onsets(video) if meta["has_audio"] else None
    audio_json = None
    if audio:
        ons = audio["onsets"]
        hop_s = audio["hop_s"]
        audio["onsets"] = [(i * hop_s, z, hfr) for i, z, hfr in ons]
        zs = np.array([z for _, z, _ in audio["onsets"]]) if audio["onsets"] else np.zeros(0)
        zthr = max(6.0, float(np.percentile(zs, 75))) if len(zs) else 6.0   # music: only its loudest hits
        strong = np.array([t for t, z, _ in audio["onsets"] if z >= zthr])
        audio["zthr"] = zthr
        tol = 2.0 / fps + 0.01
        chance = float(min(1.0, len(strong) * 2 * tol / max(dur, 1e-6)))
        per_kind = {}
        for e in events:
            if e["kind"] in ("motion", "hold"):
                continue
            if len(strong):
                k = int(np.argmin(np.abs(strong - e["t"])))
                dt = float(strong[k] - e["t"])
                e["audio_hit"] = abs(dt) <= tol
                if e["audio_hit"]:
                    e["audio_dt"] = r3(dt)
            else:
                e["audio_hit"] = False
            pk = per_kind.setdefault(e["kind"], {"n": 0, "hits": 0})
            pk["n"] += 1
            pk["hits"] += int(e["audio_hit"])
        for k, v in per_kind.items():
            v["rate"] = r3(v["hits"] / v["n"]) if v["n"] else None
        beat = audio["beat"]
        if beat.get("steady"):
            per, ph = beat["period_s"], beat.get("phase_s", 0.0)
            beat["on_beat_chance"] = r3(min(1.0, 2 * tol / per))     # share of events on the beat by luck
            for e in events:
                if e["kind"] in ("cut", "appear", "step", "flash"):
                    off = (e["t"] - ph) % per
                    e["on_beat"] = min(off, per - off) <= tol
        audio_json = {"onsets": [{"t": r3(t), "strength": r3(z), "hf_share": r3(h)} for t, z, h in audio["onsets"]],
                      "strong_onsets": len(strong), "strong_threshold_z": r3(zthr), "hit_tolerance_s": r3(tol),
                      "chance_hit_rate": r3(chance), "hits_by_kind": per_kind, "beat": beat,
                      "note": "an event kind whose hit rate is well above chance_hit_rate is cued by a sound effect"}

    events.sort(key=lambda e: (e["t"], KIND_ROWS.index(e["kind"])))
    patterns = find_patterns(events)
    cut_times = np.array(sorted(c / fps for c in cut_frames))
    windows = build_windows(events, cut_times)
    windows = add_motion_windows(windows, events, cut_times, max(a.strips, 5))

    print(f"[4/4] pictures ({len(windows)} windows)")
    timeline_png(out / "timeline.png", events, windows, curves, audio, fps, dur, max(a.strips, 5))
    if a.strips:
        sdir = out / "strips"
        sdir.mkdir(exist_ok=True)
        for w in windows[:a.strips]:
            w["strip"] = strip_for_window(video, w, sdir, meta["fps"], w["rank"])

    counts = {}
    for e in events:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    for e in events:
        e.pop("f_end", None)
        e["frame"] = e.pop("f")
    res = {"meta": {"file": video.name, "width": meta["width"], "height": meta["height"], "fps": r3(fps),
                    "duration": r3(dur), "frames": T, "grid": f"{cols}x{rows}", "analysis_size": f"{W}x{H}",
                    "cuts_from": cut_src},
           "counts": counts, "per_min": {k: r3(v / dur * 60) for k, v in counts.items()}, "dropped": blips,
           "audio": audio_json, "patterns": patterns, "windows": windows, "events": events}
    (out / "events.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("counts " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    if audio_json:
        b = audio_json["beat"]
        print(f"audio: {audio_json['strong_onsets']} strong onsets, chance hit {audio_json['chance_hit_rate']}, "
              f"hits {{{', '.join(f'{k}: {v['hits']}/{v['n']}' for k, v in audio_json['hits_by_kind'].items())}}}, "
              f"beat {'%s bpm (conf %s)' % (b.get('bpm'), b.get('confidence')) if b.get('steady') else 'none'}")
    for p in patterns[:6]:
        print(f"pattern {p['id']}: {p['count']}x {p['kinds']} at box {p['box']}, every ~{p['median_interval_s']} s")
    for w in windows[:max(a.strips, 8)]:
        print(f"window {w['rank']:2d}: {w['start']:7.2f}-{w['end']:7.2f}s score {w['score']} {w['kinds']} "
              f"box {w['box']} hits {w['audio_hits']}")
    print(f"-> {out / 'events.json'}\n-> view {out / 'timeline.png'}" +
          (f" and {out / 'strips'}/*/strip.jpg" if a.strips else ""))


if __name__ == "__main__":
    main()
