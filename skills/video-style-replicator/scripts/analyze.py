#!/usr/bin/env python3
"""
Measure the editing style of a video.

    python analyze.py VIDEO --out DIR [--transcribe] [--whisper-model small]
                      [--threshold 27] [--min-shot 0.25] [--no-sheets] [--keep-pops]

Writes into DIR:
    analysis.json   summary + per-shot records
    shots.csv       per-shot records
    keyframes/      one jpg per shot (middle frame)
    sheets/         contact sheets (labelled keyframes) - VIEW THESE
    transcript.json (with --transcribe) word-level transcript

Cuts: found by analyze.py changes, the one detector the skill shares with analyze.py camera and compare.py diff, so the
three tools give the same cuts per minute. cuts_per_min = shot changes (cut, reframe, dissolve, whip_cut, flash_cut)
per minute; summary.pace has the per-kind counts and cuts per minute by segment type (documentary stretch vs montage
beat); changes.json in DIR keeps every candidate with its kind (pass it to analyze.py camera / compare.py diff with
--changes to skip the detection there). Pop-ins and dims over the same picture are transitions.pop_ins ({t, kind,
box}), not cuts. --legacy-cuts runs the older PySceneDetect + frame-difference pipeline instead (--keep-pops,
--keep-motion-cuts and --threshold only apply there). Dark text cards (white words on black, a title box on charcoal) are not black
transitions: transitions.dark_cards lists them. camera_path (summary) measures each whole shot first frame against
last frame: push / pull / pan / hold share and push speed in % a second (per shot: zoom_total_pct, push_pct_s, path;
move_sample keeps the 0.2 s label, move becomes zoom_in / zoom_out when the whole shot pushes or pulls).

Needs ffmpeg/ffprobe on PATH, numpy, opencv-python. Uses PySceneDetect if installed
(more accurate cuts), otherwise its own frame-difference detector.
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
import speech_holes  # noqa: E402
if __name__ == "__main__":
    frontdoor.start("analyze.py", frontdoor.ANALYZE, "VIDEO --out DIR [--transcribe]   (measure one video)")
import argparse
import csv
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import cv2

LOW_W, LOW_H = 64, 36  # low-res grey stream used for luma / difference curves


def run(cmd, binary=False):
    return subprocess.run(cmd, capture_output=True, text=not binary,
                          **({} if binary else {"encoding": "utf-8", "errors": "replace"}))


def r3(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 3)


def pct(arr, q):
    return r3(np.percentile(arr, q)) if len(arr) else None


# ---------------------------------------------------------------- probe
def probe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)])
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:400]}")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    if not v:      # a voice-over (audio only): only --transcribe makes sense
        dur = float(d["format"].get("duration") or (a or {}).get("duration") or 0)
        return {"duration": r3(dur), "width": 0, "height": 0, "fps": None, "aspect": None, "orientation": None,
                "has_audio": a is not None, "audio_only": True}
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = abs(int(sd["rotation"]))
    if rot in (90, 270):
        w, h = h, w
    dur = float(d["format"].get("duration") or v.get("duration") or 0)
    return {"duration": r3(dur), "width": w, "height": h, "fps": r3(fps),
            "aspect": f"{w}:{h}" if not (w and h) else _aspect(w, h),
            "orientation": "vertical" if h > w else ("square" if h == w else "landscape"),
            "has_audio": a is not None}


def _aspect(w, h):
    for name, val in [("16:9", 16 / 9), ("9:16", 9 / 16), ("4:3", 4 / 3), ("1:1", 1.0),
                      ("4:5", 0.8), ("21:9", 21 / 9), ("2.39:1", 2.39)]:
        if abs(w / h - val) < 0.02:
            return name
    return f"{w}:{h}"


# ---------------------------------------------------------------- low-res pass
def lowres_curves(path, fps):
    """One ffmpeg decode at 64x36 grey -> per-frame curves (dict of numpy arrays):
    luma, diff (to the previous frame), d10 (to 10 frames back), border (mean of the outer 3 px ring),
    sharp (mean absolute gradient), changed (share of pixels that moved over 25 levels since the previous frame),
    hrow / hstr (row and strength of the strongest horizontal edge: the horizon)."""
    proc = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-an",
                             "-vf", f"scale={LOW_W}:{LOW_H},format=gray", "-f", "rawvideo", "-"],
                            stdout=subprocess.PIPE)
    fsz = LOW_W * LOW_H
    keys = ("luma", "diff", "d10", "border", "sharp", "changed", "hrow", "hstr")
    c = {k: [] for k in keys}
    ring = []
    prev = None
    edge = np.ones((LOW_H, LOW_W), bool)
    edge[3:-3, 3:-3] = False
    while True:
        buf = proc.stdout.read(fsz * 256)
        if not buf:
            break
        n = len(buf) // fsz
        frames = np.frombuffer(buf[:n * fsz], dtype=np.uint8).reshape(n, LOW_H, LOW_W).astype(np.int16)
        for f in frames:
            c["luma"].append(float(f.mean()))
            if prev is not None:
                ad = np.abs(f - prev)
                c["diff"].append(float(ad.mean()))
                c["changed"].append(float((ad > 25).mean()))
            else:
                c["diff"].append(0.0)
                c["changed"].append(0.0)
            ring.append(f)
            if len(ring) > 11:
                ring.pop(0)
            c["d10"].append(float(np.abs(f - ring[0]).mean()) if len(ring) == 11 else 0.0)
            c["border"].append(float(f[edge].mean()))
            c["sharp"].append(float(np.abs(np.diff(f, axis=1)).mean() + np.abs(np.diff(f, axis=0)).mean()))
            prof = np.abs(np.diff(f.mean(axis=1)))
            c["hrow"].append(int(prof.argmax()))
            c["hstr"].append(float(prof.max()))
            prev = f
    proc.wait()
    return {k: np.array(v) for k, v in c.items()}


def local_cuts(diff, fps, min_shot):
    """Hard cuts found against each frame's own neighbourhood, not a global threshold: a one-frame jump at least
    3x the median change of the 4 frames either side. Catches cuts between two shots of the same set (same
    background, same colours) that a global content threshold misses. Camera motion is removed later by
    drop_false_cuts (the same check as for the other detector)."""
    n = len(diff)
    min_gap = max(1, int(min_shot * fps))
    out, last = [], -min_gap
    for i in range(2, n - 1):
        nb = np.concatenate([diff[max(1, i - 4):i - 1], diff[i + 2:i + 6]])   # skip the immediate neighbours
        med = float(np.median(nb)) if len(nb) else 0.0
        if diff[i] < 4.0 or diff[i] < 3.0 * max(med, 0.5):
            continue
        if diff[i] < diff[i - 1] or diff[i] < diff[i + 1]:
            continue
        if max(diff[i - 1], diff[i + 1]) > 0.5 * diff[i]:      # a ramp (dissolve, fast move), not a one-frame jump
            continue
        if i - last < min_gap:
            continue
        out.append(i / fps)
        last = i
    return out


def merge_cut_lists(a, b, fps, tol_frames=2):
    """union of two cut lists (seconds); cuts within tol_frames of each other count once"""
    out = sorted(a)
    for t in b:
        if all(abs(t - x) * fps > tol_frames for x in out):
            out.append(t)
    return sorted(out)


def seam_devices(cv, i, fps):
    """What carries a hard cut between frame i-1 and frame i (the cut is not 'bare' when at least one holds):
    ground  - the frame edges and the overall brightness stay within 30 levels (same set / same tone)
    anchor  - under 35 % of the picture changes, or the horizon line stays in place
    blur    - both sides of the cut are softer than their own shot a few frames away (a blur or defocus seam)
    motion  - the outgoing shot speeds up into the cut and the incoming one starts moving at a similar speed"""
    n = len(cv["diff"])
    dev = []
    if abs(cv["border"][i] - cv["border"][i - 1]) <= 30 and abs(cv["luma"][i] - cv["luma"][i - 1]) <= 30:
        dev.append("ground")
    strong = cv["hstr"][i] > 6 and cv["hstr"][i - 1] > 6
    if cv["changed"][i] < 0.35 or (strong and abs(int(cv["hrow"][i]) - int(cv["hrow"][i - 1])) <= 1):
        dev.append("anchor")
    sh = cv["sharp"]
    before = sh[max(0, i - 12):max(0, i - 6)]
    after = sh[min(n, i + 6):min(n, i + 12)]
    if len(before) and len(after) and sh[i - 1] < 0.7 * np.median(before) and sh[i] < 0.7 * np.median(after):
        dev.append("blur")
    d = cv["diff"]
    pre_end = d[max(1, i - 3):i].mean() if i > 1 else 0.0
    pre_old = d[max(1, i - 9):max(1, i - 3)].mean() if i > 4 else pre_end
    post = d[i + 1:i + 4].mean() if i + 1 < n else 0.0
    if pre_end > 0.3 and pre_end > 1.15 * pre_old and 0.4 <= post / max(pre_end, 1e-6) <= 1.4:
        dev.append("motion")
    return dev


def black_runs(luma, fps, path=None):
    """runs of near-black frames (mean luma < 14 on the 64x36 copy, 2+ frames) -> (black runs, dark cards).
    With the video path: a run that never reaches true black and whose middle or darkest frame holds text or a graphic
    in its centre is a dark CARD (a title card on a dark ground, a dark scene), not black."""
    rs = [(a, b) for a, b in runs(luma < 14) if b - a >= 2]
    if path is None or not rs:
        return rs, []
    cap = cv2.VideoCapture(str(path))
    black, cards = [], []
    for a, b in rs:
        # a fade from / to black passes through TRUE black (its darkest frame: 98 % of the pixels <= 12) while its middle
        # frame already shows the picture; a dark card's empty ground (smoke, a vignette) or a dark scene never gets there
        k = a + int(np.argmin(luma[a:b]))
        fk = read_at(cap, k)
        true_black = fk is None or float(np.percentile(cv2.cvtColor(fk, cv2.COLOR_BGR2GRAY), 98)) <= 12
        card = not true_black and (dark_card(read_at(cap, (a + b) // 2)) or dark_card(fk))
        (cards if card else black).append((a, b))
    cap.release()
    return black, cards


def black_transitions(luma, fps, path=None):
    """Each run of black frames, typed by the brightness ramp around it: dip (the picture fades down, then the next
    one fades up: a fade through black), fade_down_cut_in, cut_fade_up (hard cut to black, next picture fades up),
    cut_cut (black arrives and leaves at once), plus open_from_black / fade_to_end at the edges of the file.
    darken_frames / brighten_frames = length of each ramp. With path: dark text cards are left out (black_runs)."""
    out = []
    n = len(luma)
    for a, b in black_runs(luma, fps, path)[0]:
        k = a - 1
        while k > 0 and luma[k - 1] > luma[k] + 0.5:
            k -= 1
        ramp_in = a - k
        k = b
        while k < n - 1 and luma[k + 1] > luma[k] + 0.5:
            k += 1
        ramp_out = k - b + 1
        fin, fout = ramp_in >= 3, ramp_out >= 3
        kind = "dip" if fin and fout else ("fade_down_cut_in" if fin else ("cut_fade_up" if fout else "cut_cut"))
        if a == 0:
            kind = "open_from_black" if fout else "black_start"
        elif b >= n:
            kind = "fade_to_end" if fin else "black_end"
        out.append({"t": r3(a / fps), "black_s": r3((b - a) / fps), "kind": kind,
                    "darken_frames": int(ramp_in) if fin else 0, "brighten_frames": int(ramp_out) if fout else 0})
    return out


def dark_card(frame):
    """True when a near-black frame holds text or a graphic (a dark title card on a dark ground), not a black frame.
    Looks only inside the frame centre (8-92 % wide, 8-78 % high): a caption band, a channel bug or a corner label that
    stays on screen during a real dip to black does not make the dip a card. Ink = pixels brighter than 80 on a near-black
    frame, or text-like edges."""
    if frame is None:
        return False
    g = cv2.cvtColor(cv2.resize(frame, (480, max(2, int(frame.shape[0] * 480 / frame.shape[1])))), cv2.COLOR_BGR2GRAY)
    H, W = g.shape
    c = g[int(0.08 * H):int(0.78 * H), int(0.08 * W):int(0.92 * W)]
    ink = float((c > 80).mean())
    edges = float((cv2.Canny(c, 60, 150) > 0).mean())
    return ink >= 0.0015 or edges >= 0.004


def change_kind(a, b):
    """What a one-frame change between frame a (before) and frame b (after) is: 'cut', 'pop' or 'dim'.
    pop = something appears or leaves over the SAME picture (a pop-out: everything left in the new frame was there before,
          >= 80 %, the change under 30 % of the frame): the change stays in a region (under 45 % of the frame), the
          old content mostly stays (>= 50 %) and the changed region was empty ground on one side (a line of text, a red box,
          a label, a pin added on a held background; a caption that changes over a held shot). A pop that builds a card
          from an empty ground (under 20 % of the frame changes) is that card's entry, not a new scene.
    dim = the same picture made darker or brighter (same edges, brightness x0.7 or x1.4).
    cut = a new picture (a new card on the same dark ground is a cut: the old text leaves)."""
    if a is None or b is None:
        return "cut"
    A, B = [cv2.GaussianBlur(cv2.cvtColor(cv2.resize(f, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY),
                             (3, 3), 0).astype(np.float32) for f in (a, b)]
    k3 = np.ones((3, 3), np.uint8)
    # changed = A is outside B's 3x3 neighbourhood range by 22+ levels (a slow push or a 1 px jitter is not a change;
    # letters of a new word over the old word's place are)
    ch = (A > cv2.dilate(B, k3) + 22) | (A < cv2.erode(B, k3) - 22) | (B > cv2.dilate(A, k3) + 22) | (B < cv2.erode(A, k3) - 22)
    s = float(ch.mean())
    fa = np.abs(A - np.median(A)) > 26
    fb = np.abs(B - np.median(B)) > 26
    ink_a = np.abs(A - np.median(A)) > 60            # the strong content of the old picture (letters, a print, a box)
    ink_b = np.abs(B - np.median(B)) > 60
    kept_ink = float((ink_a & ~ch).sum()) / float(ink_a.sum()) if ink_a.mean() >= 0.002 else 1.0
    ratio = (B.mean() + 1) / (A.mean() + 1)
    if s < 0.45 and kept_ink >= 0.5 and 0.75 <= ratio <= 1.33:   # the old main content stays, nothing replaced it, and the
        # frame is not fading down or up (the start of a dip to black is a scene boundary, not a pop)
        fa_share = float(fa.mean())
        kept = float((fa & ~ch).sum()) / float(fa.sum()) if fa_share >= 0.002 else 1.0
        if fa_share < 0.03:
            # the old picture is (nearly) empty: a word or two on a plain ground. Only a small addition is a pop
            # (the card building up); a photo or a new card over that ground is a new scene
            if s < 0.12 and kept >= 0.6:
                return "pop"
        else:
            ra = float(fa[ch].mean()) if ch.any() else 0.0
            rb = float(fb[ch].mean()) if ch.any() else 0.0
            if (s < 0.12 and kept >= 0.6) or (s < 0.3 and kept >= 0.5 and min(ra, rb) < 0.3):
                return "pop"
    # pop-out: the mirror case - an overlay (a word, a sound-effect label, a gauge) LEAVES a held picture: the new frame's
    # strong content was all there before (>= 80 % unchanged), the change stays in a region
    if s < 0.3 and 0.75 <= ratio <= 1.33 and ink_b.mean() >= 0.002:
        kept_b = float((ink_b & ~ch).sum()) / float(ink_b.sum())
        if kept_b >= 0.8:
            return "pop"
    # dim: the same picture darker / brighter - its pixels stay proportional where either frame has content
    m = cv2.dilate((ink_a | ink_b | fa | fb).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    if m.sum() >= 200 and (ratio < 0.7 or ratio > 1.4) and A[m].std() > 4 and B[m].std() > 4:
        cc = float(np.corrcoef(A[m], B[m])[0, 1])
        if cc >= 0.85:
            return "dim"
    return "cut"


def change_box(a, b):
    """bounding box (x0, y0, x1, y1, 0-1) of what changed between two frames"""
    A, B = [cv2.cvtColor(cv2.resize(f, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.int16) for f in (a, b)]
    ys, xs = np.nonzero(np.abs(A - B) > 22)
    if not len(xs):
        return None
    return [r3(np.percentile(xs, 2) / 160), r3(np.percentile(ys, 2) / 90), r3((np.percentile(xs, 98) + 1) / 160),
            r3((np.percentile(ys, 98) + 1) / 90)]


def split_pops(path, cuts, fps):
    """the detected hard cuts that are pop-ins over the same picture -> (real cuts, pop-in records).
    Frames compared: the last frame before the change and the third frame after it (a pop that eases in over 2 frames)."""
    cap = cv2.VideoCapture(str(path))
    keep, pops = [], []
    for t in cuts:
        f = int(round(t * fps))
        a, b = read_at(cap, f - 1), read_at(cap, f + 2)
        k = change_kind(a, b)
        if k != "pop":          # a dim here is the start of a fade (a dip, a dissolve): it stays a scene boundary
            keep.append(t)
        else:
            pops.append({"t": r3(t), "kind": k, **({"box": change_box(a, b)} if a is not None and b is not None else {})})
    cap.release()
    return keep, pops


def energy_curve(diff, fps, cuts):
    """Picture change per second (mean frame difference, cut frames left out): the pacing felt inside the shots."""
    e = diff.astype(float).copy()
    for t in cuts:
        f = int(round(t * fps))
        e[max(0, f - 1):f + 2] = np.nan
    secs = []
    for s in range(int(math.ceil(len(e) / fps))):
        seg = e[int(s * fps):int((s + 1) * fps)]
        seg = seg[~np.isnan(seg)]
        secs.append(r3(seg.mean()) if len(seg) else 0.0)
    if not secs:
        return {}
    arr = np.array([x or 0.0 for x in secs])
    w = 2
    wins = [arr[i:i + w].sum() for i in range(0, max(1, len(arr) - w + 1))]
    med = float(np.median(wins)) if wins else 0.0
    moving = np.nonzero(arr > 0.3)[0]
    return {"per_second": secs,
            "median": r3(np.median(arr)),
            "peak_at_pct": r3((int(arr.argmax()) + 0.5) / len(arr)),
            "first_2s_vs_median": r3(float(arr[:w].sum()) / med) if med > 0 else None,
            "first_moving_second": int(moving[0]) if len(moving) else None,
            "calm_share": r3(float((arr < 0.3).mean())),
            "longest_calm_s": int(max((b - a for a, b in runs(arr < 0.3)), default=0))}


def fallback_cuts(diff, fps, min_shot):
    """Frame-difference cut detector (used when PySceneDetect is missing)."""
    if len(diff) < 3:
        return []
    med = float(np.median(diff[1:])) or 1.0
    thr = max(14.0, med * 6)
    min_gap = max(1, int(min_shot * fps))
    cuts, last = [], -min_gap
    for i in range(1, len(diff) - 1):
        if diff[i] > thr and diff[i] >= diff[i - 1] and diff[i] >= diff[i + 1] and i - last >= min_gap:
            cuts.append(i / fps)
            last = i
    return cuts


def scenedetect_cuts(path, fps, threshold, min_shot):
    try:
        from scenedetect import detect, ContentDetector
    except ImportError:
        return None
    scenes = detect(str(path), ContentDetector(threshold=threshold, min_scene_len=max(1, int(min_shot * fps))),
                    show_progress=False)
    return [s.get_seconds() for s, _ in scenes[1:]]


def runs(mask):
    """[(start_idx, end_idx_exclusive)] of True runs."""
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        elif not m and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def transitions_from_curves(luma, diff, d10, fps, cuts, path=None):
    black = [(a / fps, b / fps) for a, b in black_runs(luma, fps, path)[0]]
    # white flashes: short bright spikes well above neighbours
    flashes = []
    for a, b in runs(luma > 200):
        if b - a <= max(2, int(0.25 * fps)):
            before = luma[max(0, a - 4):a].mean() if a > 0 else 255
            after = luma[b:b + 4].mean() if b < len(luma) else 255
            if min(before, after) < luma[a:b].mean() - 50:
                flashes.append((a / fps, b / fps))
    # gradual changes: big 10-frame change with no single hard cut inside -> dissolve / whip / fast move
    cutf = set(int(round(c * fps)) for c in cuts)
    med = float(np.median(diff[1:])) if len(diff) > 1 else 1.0
    thr10 = max(20.0, med * 8)
    cand = (d10 > thr10)
    grads = []
    for a, b in runs(cand):
        lo, hi = max(0, a - 10), b
        if any(f in cutf for f in range(lo - 1, hi + 2)):
            continue
        if diff[lo:hi].max(initial=0) > max(14.0, med * 6):
            continue
        grads.append(((lo + b) / 2 / fps, (b - lo) / fps))
    return black, flashes, grads


# ---------------------------------------------------------------- per shot
try:   # OpenCV 5 dropped the Haar cascades from the main package: faces are then not measured
    FACE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
except AttributeError:
    FACE = None


def read_at(cap, frame_idx):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(frame_idx)))
    ok, f = cap.read()
    return f if ok else None


_ORB = None


def low_freq_corr(ga, gb):
    """best correlation of the two coarse pictures (40x22, blurred) over shifts of up to 3 px"""
    ta, tb = [cv2.GaussianBlur(cv2.resize(g, (40, 22), interpolation=cv2.INTER_AREA).astype(np.float32), (3, 3), 0)
              for g in (ga, gb)]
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


def same_scene(a, b):
    """(same, jump). same is True when frame b is frame a moved (handheld shake, fast pan, a flash): enough ORB matches agree on one
    camera motion. A real cut shares no geometry between the two frames. jump = how far the picture moved
    (scale change or shift as a share of the width)."""
    global _ORB
    if _ORB is None:
        _ORB = (cv2.ORB_create(800), cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True))
    orb, bf = _ORB
    ga, gb = [cv2.cvtColor(cv2.resize(f, (320, int(f.shape[0] * 320 / f.shape[1]))), cv2.COLOR_BGR2GRAY) for f in (a, b)]
    if low_freq_corr(ga, gb) >= 0.93:            # a focus pull or a blur: the coarse picture stays the same
        return True, 0.0
    ka, da = orb.detectAndCompute(ga, None)
    kb, db = orb.detectAndCompute(gb, None)
    if da is None or db is None or len(ka) < 40 or len(kb) < 40:
        return False, None
    m = bf.match(da, db)
    if len(m) < 30:
        return False, None
    src = np.float32([ka[x.queryIdx].pt for x in m])
    dst = np.float32([kb[x.trainIdx].pt for x in m])
    M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=4.0)
    if M is None or inl is None:
        return False, None
    n = int(inl.sum())
    scale = float(np.hypot(M[0, 0], M[1, 0]))
    jump = max(abs(scale - 1.0), float(np.hypot(M[0, 2], M[1, 2])) / ga.shape[1])
    return n >= 30 and n / min(len(ka), len(kb)) >= 0.12, jump


def isolated_jump(diff, f):
    """True when the change at frame f happens in one frame: both neighbours change less than half as much
    (a cut or a reframe; a pan or a whip spreads its change over several frames)"""
    if f < 1 or f >= len(diff) - 1:
        return False
    return diff[f] >= 4.0 and max(diff[f - 1], diff[f + 1]) <= 0.5 * diff[f]


def drop_false_cuts(path, cuts, fps, half=None, diff=None):
    """remove the detected cuts that are camera motion inside one shot (the detector fires on fast handheld moves,
    flashes and focus pulls). half: per cut, how far (s) the transition reaches on each side (dissolves).
    With diff: a cut to a new framing of the same set (punch-in, reframe on the same page or room) shares geometry
    with the frame before, but it happens in one frame and moves the picture a lot: it is kept, as a reframe.
    Returns (kept cuts, number dropped, the kept cuts that are reframes)."""
    cap = cv2.VideoCapture(str(path))
    keep, dropped, reframes = [], 0, []
    for i, t in enumerate(cuts):
        h = (half[i] if half else 0.0) * fps + 2
        a = read_at(cap, t * fps - h)
        b = read_at(cap, t * fps + h)
        if a is not None and b is not None:
            same, jump = same_scene(a, b)
            if same:
                f = int(round(t * fps))
                if diff is not None and not half and jump and jump > 0.04 and isolated_jump(diff, f):
                    reframes.append(t)
                else:
                    dropped += 1
                    continue
        keep.append(t)
    cap.release()
    return keep, dropped, reframes


def classify_move(f1, f2, dt):
    """Optical flow between two frames -> (label, speed, dx, dy, radial) normalised to frame width / s."""
    w = 192
    h = max(2, int(f1.shape[0] * w / f1.shape[1]))
    g1 = cv2.cvtColor(cv2.resize(f1, (w, h)), cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(cv2.resize(f2, (w, h)), cv2.COLOR_BGR2GRAY)
    flow = cv2.calcOpticalFlowFarneback(g1, g2, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    fx, fy = flow[..., 0], flow[..., 1]
    ys, xs = np.mgrid[0:h, 0:w]
    rx, ry = xs - w / 2, ys - h / 2
    rn = np.sqrt(rx ** 2 + ry ** 2) + 1e-6
    radial = float(((fx * rx + fy * ry) / rn).mean()) / w / dt
    dx, dy = float(fx.mean()) / w / dt, float(fy.mean()) / w / dt
    speed = float(np.sqrt(fx ** 2 + fy ** 2).mean()) / w / dt
    if speed < 0.01:
        label = "static"
    elif abs(radial) > 0.012 and abs(radial) > 0.6 * max(abs(dx), abs(dy)):
        label = "zoom_in" if radial > 0 else "zoom_out"
    elif abs(dx) > 0.015 and abs(dx) > 1.5 * abs(dy):
        label = "pan_left" if dx > 0 else "pan_right"  # content moves right => camera pans left
    elif abs(dy) > 0.015 and abs(dy) > 1.5 * abs(dx):
        label = "tilt_up" if dy > 0 else "tilt_down"
    else:
        label = "moving"  # handheld, subject motion or mixed
    return label, speed, dx, dy, radial


PUSH_MIN_TOTAL, PUSH_MIN_RATE = 0.02, 0.003     # a push / pull: >= 2 % scale over the shot AND >= 0.3 %/s


ECC_MIN_CC = 0.85


def frame_transform(f1, f2):
    """similarity transform from f1 to f2 -> (scale, dx, dy as shares of the width, method) or None.
    ORB features + RANSAC first (photos, maps, footage); ECC on a blurred copy when there are too few features
    (a few words on a smoke ground)."""
    w = 640
    h = max(2, int(f1.shape[0] * w / f1.shape[1]))
    g1, g2 = [cv2.cvtColor(cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for f in (f1, f2)]
    orb = cv2.ORB_create(2000)
    k1, d1 = orb.detectAndCompute(g1, None)
    k2, d2 = orb.detectAndCompute(g2, None)
    if d1 is not None and d2 is not None and len(k1) >= 30 and len(k2) >= 30:
        m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
        if len(m) >= 25:
            src = np.float32([k1[x.queryIdx].pt for x in m])
            dst = np.float32([k2[x.trainIdx].pt for x in m])
            M, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=3.0)
            if M is not None and inl is not None and inl.sum() >= 20 and inl.sum() / len(m) >= 0.25:
                s = float(np.hypot(M[0, 0], M[1, 0]))
                # translation of the frame centre (not of the corner) as a share of the width
                cx, cy = w / 2, h / 2
                nx, ny = M[0, 0] * cx + M[0, 1] * cy + M[0, 2], M[1, 0] * cx + M[1, 1] * cy + M[1, 2]
                return s, float(nx - cx) / w, float(ny - cy) / w, "orb"
    try:
        a, b = [cv2.GaussianBlur(cv2.resize(g, (320, max(2, h // 2))), (5, 5), 0).astype(np.float32) / 255 for g in (g1, g2)]
        if a.std() < 0.01 or b.std() < 0.01:
            return None
        M = np.eye(2, 3, dtype=np.float32)
        cc, M = cv2.findTransformECC(a, b, M, cv2.MOTION_AFFINE,
                                     (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-5), None, 5)
        if cc < ECC_MIN_CC:          # two different pictures (a cut the detector missed, a sprite that walked in):
            return None              # ECC still returns its best warp, a fake zoom
        s = float(math.sqrt(abs(np.linalg.det(M[:2, :2]))))
        if not 0.5 < s < 2.0:
            return None
        cx, cy = 160, a.shape[0] / 2
        nx, ny = M[0, 0] * cx + M[0, 1] * cy + M[0, 2], M[1, 0] * cx + M[1, 1] * cy + M[1, 2]
        return s, float(nx - cx) / 320, float(ny - cy) / 320, "ecc"
    except cv2.error:
        return None


def shot_path(cap, start, end, fps):
    """the camera path over the WHOLE shot: the first frame against the last one (0.2 s in from each edge, so a dissolve
    or a pop at the cut is left out). A slow linear push on a still (Ken Burns, 1-15 %/s) moves too little in 0.2 s for
    the optical-flow sample, so it is measured here. -> {zoom_total_pct, push_pct_s (signed: + push in, - pull out),
    pan_pct_s, path: push | pull | hold | pan | unknown, path_method}"""
    dur = end - start
    if dur < 0.8:
        return {}
    edge = min(0.2, 0.1 * dur)
    a, b = start + edge, end - edge - 1.0 / fps
    f1, f2 = read_at(cap, a * fps), read_at(cap, b * fps)
    if f1 is None or f2 is None:
        return {}
    tr = frame_transform(f1, f2)
    if tr is None:
        return {"path": "unknown"}
    s, dx, dy, how = tr
    span = max(0.1, b - a)
    rate = (s ** (1.0 / span) - 1.0)
    pan = math.hypot(dx, dy) / span
    if abs(s - 1) >= PUSH_MIN_TOTAL and abs(rate) >= PUSH_MIN_RATE:
        path = "push" if s > 1 else "pull"
    elif pan >= 0.015 and math.hypot(dx, dy) >= 0.02:
        path = "pan"
    else:
        path = "hold"
    return {"zoom_total_pct": r3((s - 1) * 100), "push_pct_s": r3(rate * 100), "pan_pct_s": r3(pan * 100), "path": path,
            "path_method": how}


def shot_features(cap, start, end, fps, kf_path):
    mid = (start + end) / 2
    f = read_at(cap, mid * fps)
    rec = {}
    if f is None:
        return rec, None
    small = cv2.resize(f, (480, max(2, int(f.shape[0] * 480 / f.shape[1]))))
    cv2.imwrite(str(kf_path), small, [cv2.IMWRITE_JPEG_QUALITY, 85])
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    rec["brightness"] = r3(hsv[..., 2].mean() / 255)
    rec["saturation"] = r3(hsv[..., 1].mean() / 255)
    rec["contrast"] = r3(hsv[..., 2].std() / 255)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    rec["warmth"] = r3((lab[..., 2].mean() - 128) / 128)  # + warm / - cool (b* channel)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    faces = FACE.detectMultiScale(gray, 1.15, 5, minSize=(28, 28)) if FACE is not None else []
    area = max((fw * fh for (_, _, fw, fh) in faces), default=0) / (gray.shape[0] * gray.shape[1])
    rec["face_area"] = r3(area)
    rec["edge_density"] = r3((cv2.Canny(gray, 80, 160) > 0).mean())  # high on text / graphics / detail
    dur = end - start
    if dur >= 0.3:
        k = max(2, int(round(min(0.2, dur / 3) * fps)))
        a_idx = int(mid * fps) - k // 2
        f1 = read_at(cap, a_idx)
        f2 = None
        if f1 is not None:
            for _ in range(k):
                ok, f2 = cap.read()
                if not ok:
                    f2 = None
                    break
        if f1 is not None and f2 is not None:
            label, speed, dx, dy, radial = classify_move(f1, f2, k / fps)
            rec.update(move=label, motion=r3(speed), pan_x=r3(dx), pan_y=r3(dy), zoom_rate=r3(radial))
    rec.setdefault("move", "too_short")
    cp = shot_path(cap, start, end, fps)
    if cp:
        rec.update(cp)
        rec["move_sample"] = rec["move"]          # the 0.2 s optical-flow label, before the whole-shot check
        if cp.get("path") in ("push", "pull") and rec["move"] in ("static", "moving", "too_short", "handheld") + \
                ("pan_left", "pan_right", "tilt_up", "tilt_down") * (abs(cp["push_pct_s"]) > cp["pan_pct_s"]):
            rec["move"] = "zoom_in" if cp["path"] == "push" else "zoom_out"
    pix = cv2.resize(small, (32, 18)).reshape(-1, 3)
    rec["_sig"] = setup_signature(small)
    return rec, pix


def shot_cadence(diff, fps, start, end):
    """How often the picture really changes inside one shot: animation on ones, twos or threes, or a held still.
    A frame is 'new' when its change is well above the compression noise of the shot. Returns None for shots
    under 0.5 s (too few frames to tell)."""
    a, b = int(round(start * fps)) + 2, int(round(end * fps)) - 1
    if b - a < max(8, int(0.5 * fps)):
        return None
    d = diff[a:b]
    thr = max(0.35, 0.3 * float(np.percentile(d, 90)))
    new = d > thr
    share = float(new.mean())
    if share < 0.08:
        return {"on": "still", "new_frame_share": r3(share), "hold_share": 1.0}
    idx = np.flatnonzero(new)
    gaps = np.diff(idx) if len(idx) > 1 else np.array([1])
    g = int(np.median(gaps))
    long_hold = gaps[gaps > 3 * max(1, g)]
    return {"on": {1: "ones", 2: "twos", 3: "threes"}.get(g, f"{g}s"), "new_frame_share": r3(share),
            "hold_share": r3(float(long_hold.sum()) / len(d)) if len(long_hold) else 0.0}


def setup_signature(small):
    """coarse picture of a camera setup: 8x6 grid of edge strength + 16x9 brightness, both z-scored"""
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = cv2.resize(g, (160, 90), interpolation=cv2.INTER_AREA)
    mag = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    e = cv2.resize(mag, (8, 6), interpolation=cv2.INTER_AREA).ravel()
    l = cv2.resize(g, (16, 9), interpolation=cv2.INTER_AREA).ravel()
    z = lambda v: (v - v.mean()) / (v.std() + 1e-6)
    return z(e), z(l)


def returns_to_setup(sigs, min_back=2, thr=0.88):
    """for each shot, the earlier shot (at least min_back shots back) filmed from the same camera setup:
    the edit cut away and came back (a 'continue'). Both the edge grid and the brightness grid must match."""
    out = [None] * len(sigs)
    for i, si in enumerate(sigs):
        if si is None:
            continue
        best, bj = thr, None
        for j in range(i - min_back, -1, -1):
            sj = sigs[j]
            if sj is None:
                continue
            ce = float(np.dot(si[0], sj[0]) / len(si[0]))
            cl = float(np.dot(si[1], sj[1]) / len(si[1]))
            c = min(ce, cl)
            if c > best:
                best, bj = c, j
        out[i] = bj
    return out


def palette(pixels, k=6):
    if pixels is None or len(pixels) < k:
        return []
    data = pixels.astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    _, labels, centers = cv2.kmeans(data, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=k)
    order = np.argsort(-counts)
    return [{"hex": "#%02x%02x%02x" % (int(centers[i][2]), int(centers[i][1]), int(centers[i][0])),
             "share": r3(counts[i] / counts.sum())} for i in order]


# ---------------------------------------------------------------- audio
def audio_stats(path, cuts, duration):
    out = {}
    r = run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-i", str(path), "-vn",
             "-af", "silencedetect=noise=-35dB:d=0.35,loudnorm=print_format=json", "-f", "null", "-"])
    err = r.stderr
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if m:
        j = json.loads(m[-1])
        out["integrated_lufs"] = r3(float(j["input_i"]))
        out["loudness_range_lu"] = r3(float(j["input_lra"]))
        out["true_peak_db"] = r3(float(j["input_tp"]))
    sil = [float(x) for x in re.findall(r"silence_duration: ([0-9.]+)", err)]
    out["silences_over_350ms"] = len(sil)
    out["silence_ratio"] = r3(sum(sil) / duration) if duration else None
    out["silences_per_min"] = r3(len(sil) / duration * 60) if duration else None

    # sound-effect spikes on cuts: energy just around the cut vs the surrounding 4 s
    sr = 8000
    raw = run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr),
               "-f", "f32le", "-"], binary=True).stdout
    a = np.frombuffer(raw, dtype=np.float32)
    if len(a) > sr:
        win = sr // 50  # 20 ms
        n = len(a) // win
        rms = np.sqrt((a[:n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
        hop = 0.02

        def spike(t):
            i0, i1 = int((t - 0.12) / hop), int((t + 0.25) / hop)
            j0, j1 = int((t - 2) / hop), int((t + 2) / hop)
            if i0 < 0 or i1 >= n or j0 < 0 or j1 >= n:
                return None
            base = np.median(rms[j0:j1]) + 1e-9
            return rms[i0:i1].max() / base

        cut_r = [s for s in (spike(c) for c in cuts) if s is not None]
        rng = np.random.default_rng(0)
        rand_t = rng.uniform(2.5, max(2.6, duration - 2.5), size=max(30, len(cuts)))
        rand_r = [s for s in (spike(t) for t in rand_t) if s is not None]
        if cut_r and rand_r:
            out["sfx_spike_on_cuts"] = r3(np.mean(np.array(cut_r) > 2.0))
            out["sfx_spike_baseline"] = r3(np.mean(np.array(rand_r) > 2.0))
            out["sfx_note"] = ("cuts often carry a hit / whoosh"
                               if out["sfx_spike_on_cuts"] > out["sfx_spike_baseline"] + 0.2
                               else "no clear sound effect pattern on cuts")
        # how steady is the bed under the voice? low = constant music bed, high = voice only
        db = 20 * np.log10(rms + 1e-9)
        out["energy_floor_db"] = r3(np.percentile(db, 10))
        out["energy_median_db"] = r3(np.percentile(db, 50))
    return out


# ---------------------------------------------------------------- transcript
def transcribe(path, model_size, outdir, cuts, duration):
    try:
        import whisper_card
        whisper_card.find()
        from faster_whisper import WhisperModel
    except ImportError:
        print("faster-whisper not installed: skipping transcript (pip install faster-whisper)")
        return None
    try:
        model = WhisperModel(model_size, device="auto", compute_type="default")
        segs, info = model.transcribe(str(path), word_timestamps=True, vad_filter=True)
        segs = list(segs)                      # the work happens here: a missing CUDA library fails now
    except RuntimeError as e:                  # CUDA listed but its libraries missing (cublas64_12.dll ...): the CPU
        print(f"  whisper on the GPU failed ({str(e)[:60]}): CPU instead")
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segs, info = model.transcribe(str(path), word_timestamps=True, vad_filter=True)
        segs = list(segs)
    end = duration or float(info.duration or 0)
    segs, holes5, back = speech_holes.fill(model, path, segs, end, info.language)
    if back or holes5:
        print(f"  over 5 s without a word: {back} words found on a second reading; still empty and not counted: "
              + (", ".join(f"{a:.0f}-{b:.0f} s" for a, b in holes5) or "nothing"))
    segments, words = [], []
    for s in segs:
        ws = [{"w": w.word.strip(), "s": r3(w.start), "e": r3(w.end)} for w in (s.words or [])]
        segments.append({"s": r3(s.start), "e": r3(s.end), "text": s.text.strip(), "words": ws})
        words += ws
    (outdir / "transcript.json").write_text(json.dumps({"language": info.language, "segments": segments},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")
    speech = sum(s["e"] - s["s"] for s in segments)
    timed = [w for w in words if w["s"] is not None and w["e"] is not None]
    holes = [(b["s"] - a["e"]) for a, b in zip(timed, timed[1:]) if .12 < b["s"] - a["e"] <= speech_holes.HOLE_S]
    lost = sum(b - a for a, b in holes5)                      # no text there: neither speech nor a pause that was measured
    inner = sum(b - a for a, b in holes5 if timed and a >= timed[0]["s"] and b <= timed[-1]["e"])
    res = {"language": info.language, "words": len(words),
           "pause_pct": r3(100 * sum(holes) / max(.1, timed[-1]["e"] - timed[0]["s"] - inner)) if len(timed) > 1 else None,
           "pause_median_s": r3(np.median(holes)) if holes else None,
           "wpm_overall": r3(len(words) / max(1.0, duration - lost) * 60) if duration else None,
           "no_text": [[r3(a), r3(b)] for a, b in holes5],
           "wpm_while_speaking": r3(len(words) / speech * 60) if speech else None,
           "avg_sentence_words": r3(np.mean([len(s["words"]) for s in segments])) if segments else None,
           "hook_first_30s": " ".join(s["text"] for s in segments if s["s"] < 30)}
    ws_starts = np.array([w["s"] for w in words if w["s"] is not None])
    seg_starts = np.array([s["s"] for s in segments])
    if len(ws_starts) and cuts:
        def near(ts, arr, tol):
            return float(np.mean([np.min(np.abs(arr - t)) <= tol for t in ts]))
        rng = np.random.default_rng(1)
        rand = rng.uniform(0, duration, size=200)
        res["cut_alignment"] = {
            "cuts_on_word_start_120ms": r3(near(cuts, ws_starts, 0.12)),
            "random_on_word_start_120ms": r3(near(rand, ws_starts, 0.12)),
            "cuts_on_sentence_start_300ms": r3(near(cuts, seg_starts, 0.3)),
            "random_on_sentence_start_300ms": r3(near(rand, seg_starts, 0.3)),
        }
    return res


# ---------------------------------------------------------------- sheets
def contact_sheets(shots, kf_dir, out_dir, vertical):
    out_dir.mkdir(exist_ok=True)
    tw, th = (180, 320) if vertical else (320, 180)
    cols, rows = (8, 3) if vertical else (5, 6)
    per = cols * rows
    paths = []
    for p in range(0, len(shots), per):
        chunk = shots[p:p + per]
        sheet = np.full((rows * (th + 22), cols * tw, 3), 24, np.uint8)
        for i, s in enumerate(chunk):
            img = cv2.imread(str(kf_dir / f"{s['idx']:04d}.jpg"))
            if img is None:
                continue
            img = cv2.resize(img, (tw, th))
            y, x = (i // cols) * (th + 22), (i % cols) * tw
            sheet[y:y + th, x:x + tw] = img
            t = s["start"]
            lab = f"#{s['idx']} {int(t // 60)}:{t % 60:04.1f} {s['dur']:.1f}s {s.get('move', '')[:8]}"
            cv2.putText(sheet, lab, (x + 4, y + th + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (230, 230, 230), 1,
                        cv2.LINE_AA)
        path = out_dir / f"sheet_{p // per + 1:02d}.jpg"
        cv2.imwrite(str(path), sheet, [cv2.IMWRITE_JPEG_QUALITY, 82])
        paths.append(str(path))
    return paths


# ---------------------------------------------------------------- main
def legacy_cuts(a, path, fps, cv, luma, diff, d10):
    """the older pipeline (PySceneDetect + frame difference): kept for comparison (--legacy-cuts)"""
    cuts = scenedetect_cuts(path, fps, a.threshold, a.min_shot)
    detector = "pyscenedetect"
    if cuts is None:
        cuts = fallback_cuts(diff, fps, a.min_shot)
        detector = "frame-diff fallback (pip install scenedetect for better cuts)"
    loc = local_cuts(diff, fps, a.min_shot)
    nloc = len(merge_cut_lists(cuts, loc, fps)) - len(cuts)
    cuts = merge_cut_lists(cuts, loc, fps)
    detector += f" + local-neighbour detector ({nloc} cuts only it found)"
    black, flashes, grads = transitions_from_curves(luma, diff, d10, fps, cuts, path)
    dissolves = [t for t, l in grads if l <= 1.5]
    if not a.keep_motion_cuts:
        cuts, nfalse, reframes = drop_false_cuts(path, cuts, fps, diff=diff)
        dl = [l for t, l in grads if l <= 1.5]
        dissolves, nd, _ = drop_false_cuts(path, dissolves, fps, half=[l / 2 for l in dl])
        detector += (f", {nfalse} motion-only cuts and {nd} motion-only dissolves removed, "
                     f"{len(reframes)} reframes of the same set kept as cuts")
    else:
        reframes = []
    pop_ins = []
    if not a.keep_pops:
        cuts, pop_ins = split_pops(path, cuts, fps)
        reframes = [t for t in reframes if t in cuts]
        detector += f", {len(pop_ins)} pop-ins / dims over the same picture split off (transitions.pop_ins)"
    return cuts, dissolves, reframes, pop_ins, flashes, black, grads, detector + " [legacy]"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--threshold", type=float, default=27.0, help="PySceneDetect ContentDetector threshold")
    ap.add_argument("--min-shot", type=float, default=0.25, help="shortest shot in seconds")
    ap.add_argument("--transcribe", action="store_true")
    ap.add_argument("--whisper-model", default="small")
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--keep-motion-cuts", action="store_true",
                    help="keep the cuts that are only camera motion (by default they are checked and removed)")
    ap.add_argument("--keep-pops", action="store_true",
                    help="count pop-ins (text or a box added over the same picture) as cuts, as before")
    ap.add_argument("--legacy-cuts", action="store_true",
                    help="the older cut pipeline (PySceneDetect + frame difference) instead of shot_changes.py")
    ap.add_argument("--changes", help="reuse a changes.json written by shot_changes.py / an earlier run")
    a = ap.parse_args()
    try:
        import priority
        priority.apply()                       # the shared level: below normal, efficiency-mode throttling off
    except ImportError:
        pass

    path = Path(a.video)
    out = Path(a.out)
    (out / "keyframes").mkdir(parents=True, exist_ok=True)
    meta = probe(path)
    if meta.get("audio_only"):                 # a voice-over: word timings only (SKILL.md step 4)
        if not (a.transcribe and meta["has_audio"]):
            sys.exit("no video stream (for a voice-over file, add --transcribe: it writes transcript.json)")
        print(f"[1/1] {path.name}: audio only, {meta['duration']:.1f}s -> transcript")
        res = transcribe(path, a.whisper_model, out, [], meta["duration"])
        if res is None:
            sys.exit("faster-whisper is needed for a voice-over's word timings (pip install faster-whisper)")
        (out / "analysis.json").write_text(json.dumps({"video": str(path), "meta": meta, "transcript": res},
                                                      ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {res['words']} words, {res['wpm_overall']} wpm, pauses {res['pause_pct']} % of the time (median {res['pause_median_s']} s) -> {out / 'transcript.json'}")
        return
    fps, dur = meta["fps"], meta["duration"]
    print(f"[1/5] {path.name}: {meta['width']}x{meta['height']} {fps}fps {dur:.1f}s")

    print("[2/5] luma / difference curves")
    cv = lowres_curves(path, fps)
    luma, diff, d10 = cv["luma"], cv["diff"], cv["d10"]
    if not dur:
        dur = len(luma) / fps
        meta["duration"] = r3(dur)

    print("[3/5] cut detection")
    dark_cards = [(a_ / fps, b_ / fps) for a_, b_ in black_runs(luma, fps, path)[1]]
    det = None
    if a.legacy_cuts:
        cuts, dissolves, reframes, pop_ins, flashes, black, grads, detector = legacy_cuts(a, path, fps, cv, luma, diff, d10)
    else:
        import shot_changes as shc
        det = json.loads(Path(a.changes).read_text(encoding="utf-8")) if a.changes else shc.detect(path)
        (out / "changes.json").write_text(json.dumps(det, indent=1), encoding="utf-8")
        ch = [c for c in det["changes"] if c["change"]]
        cuts = [c["t"] for c in ch if c["kind"] != "dissolve"]
        dissolves = [c["t"] for c in ch if c["kind"] == "dissolve"]
        reframes = [c["t"] for c in ch if c["kind"] == "reframe"]
        cap_ = cv2.VideoCapture(str(path))
        pop_ins = []
        for c in det["changes"]:
            if c["kind"] in ("pop_in", "dim"):
                f = int(round(c["t"] * fps))
                fa, fb = read_at(cap_, f - 1), read_at(cap_, f + 2)
                pop_ins.append({"t": r3(c["t"]), "kind": "pop" if c["kind"] == "pop_in" else "dim",
                                **({"box": change_box(fa, fb)} if fa is not None and fb is not None else {})})
        cap_.release()
        flashes = [tuple(c["span_s"]) for c in det["changes"] if c["kind"] in ("flash", "flash_cut")]
        black = [(x / fps, y / fps) for x, y in black_runs(luma, fps, path)[0]]
        grads = [(c["t"], r3(c["span_s"][1] - c["span_s"][0])) for c in det["changes"] if c["kind"] in ("dissolve", "whip_cut", "whip")]
        kinds = {}
        for c in ch:
            kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
        detector = (f"shot_changes.py (shared with camera_moves.py and match_diff.py): {len(ch)} shot changes "
                    f"{kinds}; {len(det['changes']) - len(ch)} candidates on the same picture are not cuts")
    hard_cuts = list(cuts)
    cuts = sorted(cuts + dissolves)
    seams = []
    for t in hard_cuts:
        f = int(round(t * fps))
        if 1 <= f < len(diff):
            seams.append({"t": r3(t), "devices": seam_devices(cv, f, fps),
                          **({"reframe": True} if any(abs(t - x) < 1e-6 for x in reframes) else {})})
    dev_count = {}
    for s in seams:
        for d in s["devices"]:
            dev_count[d] = dev_count.get(d, 0) + 1
    seam_summary = {"reframe_share": r3(len(reframes) / len(seams)) if seams else None,
                    "carried_share": r3(np.mean([bool(s["devices"]) for s in seams])) if seams else None,
                    "bare_share": r3(np.mean([not s["devices"] for s in seams])) if seams else None,
                    "device_share": {k: r3(v / len(seams)) for k, v in sorted(dev_count.items())} if seams else {},
                    "note": "ground = same edges and brightness across the cut, anchor = most of the picture or the "
                            "horizon stays, blur = cut hidden in a blur, motion = movement carried through the cut"}
    btrans = black_transitions(luma, fps, path)
    energy = energy_curve(diff, fps, cuts)

    bounds = [0.0] + sorted(cuts) + [dur]
    shots = []
    cap = cv2.VideoCapture(str(path))
    allpix = []
    sigs = []
    print(f"[4/5] {len(bounds) - 1} shots: per-shot features")
    for i in range(len(bounds) - 1):
        s, e = bounds[i], bounds[i + 1]
        if e - s <= 0:
            continue
        rec = {"idx": len(shots) + 1, "start": r3(s), "end": r3(e), "dur": r3(e - s)}
        feats, pix = shot_features(cap, s, e, fps, out / "keyframes" / f"{rec['idx']:04d}.jpg")
        sigs.append(feats.pop("_sig", None))
        rec.update(feats)
        cad = shot_cadence(diff, fps, s, e)
        if cad:
            rec["cadence"], rec["new_frame_share"], rec["hold_share"] = cad["on"], cad["new_frame_share"], cad["hold_share"]
        if pix is not None:
            allpix.append(pix)
        shots.append(rec)
    cap.release()
    back = returns_to_setup(sigs)
    for rec, j in zip(shots, back):
        if j is not None:
            rec["returns_to"] = shots[j]["idx"]
    cad_count = {}
    for x in shots:
        if x.get("cadence"):
            cad_count[x["cadence"]] = cad_count.get(x["cadence"], 0) + 1
    ncad = sum(cad_count.values())

    durs = np.array([s["dur"] for s in shots])
    moves = {}
    for s in shots:
        moves[s.get("move", "?")] = moves.get(s.get("move", "?"), 0) + 1
    bucket = 30.0
    nb = max(1, int(math.ceil(dur / bucket)))
    curve = [0] * nb
    for c in cuts:
        curve[min(nb - 1, int(c // bucket))] += 1
    curve_cpm = [r3(n / min(bucket, dur - i * bucket) * 60) if dur - i * bucket > 1 else None
                 for i, n in enumerate(curve)]

    def mean_of(key):
        v = [s[key] for s in shots if s.get(key) is not None]
        return r3(np.mean(v)) if v else None

    paths = [s for s in shots if s.get("path") in ("push", "pull", "hold", "pan")]
    pushes = [s["push_pct_s"] for s in paths if s["path"] == "push"]
    pulls = [s["push_pct_s"] for s in paths if s["path"] == "pull"]
    camera_path = {
        "measured_shots": len(paths),
        "push_share": r3(len(pushes) / len(paths)) if paths else None,
        "pull_share": r3(len(pulls) / len(paths)) if paths else None,
        "pan_share": r3(sum(s["path"] == "pan" for s in paths) / len(paths)) if paths else None,
        "hold_share": r3(sum(s["path"] == "hold" for s in paths) / len(paths)) if paths else None,
        "push_pct_s": {"median": pct(pushes, 50), "p10": pct(pushes, 10), "p90": pct(pushes, 90)} if pushes else None,
        "pull_pct_s": {"median": pct(pulls, 50)} if pulls else None,
        "note": "first vs last frame of each shot (>= 0.8 s): push / pull = >= 2 % scale and >= 0.3 %/s; push_pct_s = "
                "zoom speed in % per second (a linear Ken Burns on a still shows here, not in camera_moves' 0.2 s sample)"}

    summary = {
        "file": path.name, **meta,
        "cut_detector": detector,
        "shots": len(shots),
        "cuts_per_min": r3(len(cuts) / dur * 60) if dur else None,
        "pace": det["pace"] if det else None,
        "shot_len": {"mean": r3(durs.mean()), "median": pct(durs, 50), "p10": pct(durs, 10),
                     "p90": pct(durs, 90), "min": r3(durs.min()), "max": r3(durs.max()),
                     "std": r3(durs.std())},
        "shot_len_histogram_s": {k: int(((durs >= lo) & (durs < hi)).sum()) for k, lo, hi in
                                 [("<0.5", 0, .5), ("0.5-1", .5, 1), ("1-2", 1, 2), ("2-3", 2, 3), ("3-5", 3, 5),
                                  ("5-8", 5, 8), ("8+", 8, 1e9)]},
        "pacing_curve_cuts_per_min_30s": curve_cpm,
        "first_30s_cuts_per_min": curve_cpm[0] if curve_cpm else None,
        "energy": energy,
        "cadence": {"share": {k: r3(v / ncad) for k, v in sorted(cad_count.items(), key=lambda x: -x[1])} if ncad else {},
                    "hold_share_mean": mean_of("hold_share"),
                    "note": "ones/twos/threes = the picture changes every 1/2/3 frames (animation on twos etc.); "
                            "still = a held picture; shots under 0.5 s are left out"},
        "returns": {"share": r3(sum(1 for x in shots if "returns_to" in x) / len(shots)) if shots else None,
                    "note": "share of shots that come back to the camera setup of an earlier shot (cut away and back)"},
        "camera_moves": {k: r3(v / len(shots)) for k, v in sorted(moves.items(), key=lambda x: -x[1])},
        "camera_path": camera_path,
        "pop_ins_per_min": r3(sum(p["kind"] == "pop" for p in pop_ins) / dur * 60) if dur else None,
        "changes_per_min": r3((len(cuts) + len(pop_ins)) / dur * 60) if dur else None,
        "transitions": {
            "hard_cuts": len(hard_cuts),
            "dissolves": len(dissolves),
            "dissolve_share": r3(len(dissolves) / max(1, len(cuts))),
            "black_frames": [[r3(x), r3(y)] for x, y in black],
            "black_transitions": btrans,
            "black_transitions_per_min": r3(sum(1 for b in btrans if b["kind"] in ("dip", "fade_down_cut_in",
                                                    "cut_fade_up", "cut_cut")) / dur * 60) if dur else None,
            "dark_cards": [[r3(x), r3(y)] for x, y in dark_cards],
            "dark_cards_note": "near-black frames that hold text or a graphic in the centre: dark title cards, not black "
                               "transitions (left out of black_frames and black_transitions)",
            "pop_ins": pop_ins,
            "pop_ins_note": "one-frame changes confined to a region over the same picture (a line of text, a box, a label "
                            "added or removed) or a dim: not cuts, left out of shots and cuts_per_min",
            "seams": seam_summary,
            "cut_seams": seams,
            "white_flashes": [[r3(x), r3(y)] for x, y in flashes],
            "gradual_candidates": [{"t": r3(t), "len": r3(l)} for t, l in grads],
            "note": "gradual_candidates = dissolves, whip pans, zoom transitions OR fast motion: check them with frames.py",
        },
        "look": {"brightness": mean_of("brightness"), "saturation": mean_of("saturation"),
                 "contrast": mean_of("contrast"), "warmth": mean_of("warmth"),
                 "edge_density": mean_of("edge_density"),
                 "palette": palette(np.concatenate(allpix) if allpix else None)},
        "faces": {"shots_with_face": r3(np.mean([(s.get("face_area") or 0) > 0 for s in shots])),
                  "shots_with_big_face": r3(np.mean([(s.get("face_area") or 0) > 0.03 for s in shots]))},
    }
    print("[5/5] audio" + (" + transcript" if a.transcribe else ""))
    if meta["has_audio"]:
        summary["audio"] = audio_stats(path, cuts, dur)
        if a.transcribe:
            t = transcribe(path, a.whisper_model, out, cuts, dur)
            if t:
                summary["speech"] = t
    if not a.no_sheets:
        summary["contact_sheets"] = contact_sheets(shots, out / "keyframes", out / "sheets",
                                                   meta["orientation"] == "vertical")

    (out / "analysis.json").write_text(json.dumps({"summary": summary, "shots": shots}, indent=1),
                                       encoding="utf-8")
    keys = sorted({k for s in shots for k in s})
    with open(out / "shots.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(shots)

    sl = summary["shot_len"]
    print(f"\nshots {len(shots)} | {summary['cuts_per_min']} cuts/min | ASL {sl['mean']}s "
          f"(median {sl['median']}, p10 {sl['p10']}, p90 {sl['p90']})")
    print(f"moves {summary['camera_moves']}")
    cpth = summary["camera_path"]
    print(f"path  push {cpth['push_share']} (median {(cpth['push_pct_s'] or {}).get('median')} %/s), pull {cpth['pull_share']}, "
          f"hold {cpth['hold_share']} | pop-ins {len(pop_ins)} | dark cards {len(dark_cards)} | black transitions/min "
          f"{summary['transitions']['black_transitions_per_min']}")
    print(f"look  bright {summary['look']['brightness']} sat {summary['look']['saturation']} "
          f"palette {[p['hex'] for p in summary['look']['palette']]}")
    if "audio" in summary:
        au = summary["audio"]
        print(f"audio {au.get('integrated_lufs')} LUFS | sfx on cuts {au.get('sfx_spike_on_cuts')} "
              f"(baseline {au.get('sfx_spike_baseline')})")
    if "speech" in summary:
        print(f"speech {summary['speech']['wpm_while_speaking']} wpm")
    print(f"-> {out / 'analysis.json'}")
    if not a.no_sheets:
        print(f"-> view the contact sheets in {out / 'sheets'}")


if __name__ == "__main__":
    main()
