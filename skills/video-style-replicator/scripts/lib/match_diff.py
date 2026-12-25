#!/usr/bin/env python3
"""
Score a rebuilt moment (a lower third, a map zoom, a caption card, a 3D shot) against the reference moment, with numbers.

    python compare.py diff REF_VIDEO --ref-from S --ref-to S BUILD_VIDEO [--build-from S] --out DIR
                         [--box x,y,w,h] [--hide-box x,y,w,h ...] [--offset auto|FRAMES] [--width 960]
                         [--bar-timing-ms 80] [--bar-f1 0.85] [--bar-ssim 0.6] [--bar-de 8]

Boxes are in reference pixels (x,y,w,h), or fractions of the frame when every value is <= 1.
--box      the element to score (ink, colours, and its activity drives the timing)
--hide-box regions left out of the whole-frame scores and the frame activity (e.g. the footage under a lower third)

1. Both windows are decoded at the same size and at the reference fps (the build is resampled). The build window
   starts at --build-from (default 0) and lasts as long as the reference window.
2. Alignment: the activity curves (mean change per frame) are cross-correlated within +-0.5 s (near-ties settled by
   the pixel match of small thumbnails); the offset found (positive = the build is late) pairs the frames for the
   look scores. Timing errors are measured WITHOUT it.
3. Look: SSIM (Gaussian, standard constants, on grey) of the whole frame and of a 4x4 grid; per frame the worst cell.
4. Timing: motion windows (activity above one threshold, a share of the smaller peak) of both curves, paired by order:
   start / peak / mid (half the motion done) / end errors in ms.
5. Element (--box): ink = pixels far from their local median (Lab distance), best shift within +-3 px, then
   precision / recall / F1 of the ink masks (1 px tolerance) per frame and overall, and the delta E (CIE76) of the
   mean ink colour and of the mean background colour.

Modes (--mode):
  full    (default) everything above.
  device  only the element in --box counts: SSIM on a grid inside the box, alignment and timing from the box
          activity, ink F1 / colour in the box, and the element's motion curves (ink area, centre x / y, width,
          height per frame): the times where each curve reaches 10 / 50 / 90 % of its change, ref vs build (ms).
          --curves-only: another text in the same device. Ink F1 and colour are reported, not scored, and a window clock says
          nothing about other words: give the first and the last word of both sides (--ref-words, --build-words: "first,last" in
          seconds of each file, or a words.json) and the timing is scored from word to word: when the device comes before its
          first word, when it is done after its last one. Without them the timing is reported, not scored.
          --curves-only --same-text: the same words after all: timing scored on the clock, as without --curves-only.
  style   the build tells another story in the same style: no whole-frame SSIM and no whole-frame timing; the
          distributions are compared instead (compare.py stats): colour histogram and palette distance, brightness,
          saturation, contrast, warmth, edge density, grain, vignette, text lines (share, height, position,
          width) and motion (activity, moving share, cuts, shot length). With --box the box tests stay: colour dE
          always, ink F1 only with --same-text (the same words in both).
--follow   the box follows the element (template matching of the reference element, frame by frame, in both
           videos): for a label riding a scaling map or a moving print. Without it, when the element leaves the
           box the report warns and suggests a box that covers it, or --follow.

Proof of a pack's device (--out JOB/style/proof/<ID>): it also writes what the later checks look for, so that nobody has to:
JOB/reap/style/zoom/<ID>/frame_*.jpg (the reference moment at 15 a second, for the fidelity check) and JOB/style/ref/<ID>.jpg
(the reference device at its fullest). Pictures somebody put there by hand are left alone. --no-pack-frames skips it.
diff.json holds `scene_sha1`, the sha1 of the composition file this clip shows (from the clip.json next to the clip, or
--scene FILE): a proof is good as long as the file is the same, however often it was written again.

Writes DIR/diff.json (all numbers, PASS / CLOSE / OFF per bar), DIR/worst.jpg (the 5 worst moments: ref | build |
heat map of 1-SSIM), DIR/side_by_side.mp4 (aligned, labelled), DIR/activity.png (both curves, windows marked).
Verdicts: PASS inside the bar, CLOSE inside twice the gap (timing <= 2x bar; F1 / SSIM within 0.1 under the bar;
delta E <= 2x bar), OFF beyond. The report ends with the single biggest thing to fix.
Needs ffmpeg/ffprobe on PATH, numpy, opencv-python.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import warnings
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from camera_moves import classify_pair  # noqa: E402,F401  (older callers; style mode uses shot_changes.detect)

C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2


# ---------------------------------------------------------------- decoding

def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,avg_frame_rate,r_frame_rate:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ffprobe failed on {path}: {r.stderr.strip()[:300]}")
    j = json.loads(r.stdout)
    if not j.get("streams"):
        raise SystemExit(f"no video stream in {path}")
    s = j["streams"][0]
    fr = None
    for key in ("avg_frame_rate", "r_frame_rate"):
        try:
            f = Fraction(s.get(key, "0/0"))
            if 1 <= f <= 240:
                fr = f
                break
        except (ValueError, ZeroDivisionError):
            pass
    return {"w": int(s["width"]), "h": int(s["height"]), "fps": fr or Fraction(30),
            "duration": float(j.get("format", {}).get("duration") or 0)}


def decode(path, start, dur, fps, w, h):
    """Yield BGR frames (h, w, 3) uint8 of [start, start+dur) resampled to fps."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, start):.4f}", "-i", str(path), "-t", f"{dur:.4f}", "-an",
           "-vf", f"fps={fps.numerator}/{fps.denominator},scale={w}:{h}:flags=area,setsar=1",
           "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


def parse_box(s, src_w, src_h, W, H):
    v = [float(x) for x in s.replace(" ", "").split(",")]
    if len(v) != 4:
        raise SystemExit(f"box must be x,y,w,h: {s}")
    if all(0 <= x <= 1 for x in v):
        v = [v[0] * src_w, v[1] * src_h, v[2] * src_w, v[3] * src_h]
    sx, sy = W / src_w, H / src_h
    x0, y0 = int(round(v[0] * sx)), int(round(v[1] * sy))
    x1, y1 = int(round((v[0] + v[2]) * sx)), int(round((v[1] + v[3]) * sy))
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 4 or y1 - y0 < 4:
        raise SystemExit(f"box {s} is empty or too small at the working size")
    return x0, y0, x1 - x0, y1 - y0


# ---------------------------------------------------------------- measures

def ssim_map(a, b):
    a, b = a.astype(np.float32), b.astype(np.float32)
    g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)
    mu_a, mu_b = g(a), g(b)
    aa, bb, ab = mu_a * mu_a, mu_b * mu_b, mu_a * mu_b
    va, vb, cov = g(a * a) - aa, g(b * b) - bb, g(a * b) - ab
    return ((2 * ab + C1) * (2 * cov + C2)) / ((aa + bb + C1) * (va + vb + C2))


def activity_curve(frames_grey, mask):
    """Mean absolute change per frame (0..255) inside mask; frame 0 gets 0."""
    out, prev = [], None
    for g in frames_grey:
        if prev is None:
            out.append(0.0)
        else:
            out.append(float(np.abs(g - prev)[mask].mean()) if mask.any() else 0.0)
        prev = g
    return np.array(out)


def smooth(x):
    if len(x) < 3:
        return x.copy()
    return np.convolve(np.pad(x, 1, mode="edge"), np.ones(3) / 3, mode="valid")


def motion_windows(curve, thr, merge_gap):
    """Windows where the smoothed activity is above thr. Times are sub-frame (frame units)."""
    s = smooth(curve)
    peak = float(s.max()) if len(s) else 0.0
    if peak <= thr:
        return [], peak, thr
    on = s > thr
    runs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j + 1 < len(on) and on[j + 1]:
                j += 1
            runs.append([i, j])
            i = j + 1
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] - 1 <= merge_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    wins = []
    for a, b in merged:
        start = float(a)
        if a > 0 and s[a] != s[a - 1]:
            start = a - 1 + (thr - s[a - 1]) / (s[a] - s[a - 1])
        end = float(b)
        if b + 1 < len(s) and s[b] != s[b + 1]:
            end = b + (s[b] - thr) / (s[b] - s[b + 1])
        k = a + int(np.argmax(s[a:b + 1]))
        pk = float(k)
        if 0 < k < len(s) - 1:
            den = s[k - 1] - 2 * s[k] + s[k + 1]
            if den < 0:
                pk = k + 0.5 * (s[k - 1] - s[k + 1]) / den
        seg = s[a:b + 1]
        cum = np.cumsum(seg)
        m = int(np.searchsorted(cum, cum[-1] / 2))  # mid: half of the window's motion is done
        mid = a + m - 1 + (cum[-1] / 2 - (cum[m - 1] if m else 0)) / max(seg[m], 1e-9) + 0.5
        wins.append({"start": start, "peak": pk, "mid": float(mid), "end": end, "peak_value": round(float(s[k]), 3),
                     "flat_top": int((seg >= 0.9 * s[k]).sum()) >= 3,
                     "cut_at_start": a == 0, "cut_at_end": b == len(s) - 1})
    return wins, peak, thr


def bursts(curve, rel, floor, merge_gap):
    """device mode: the moves of an element, over whatever goes on behind it. Footage in or behind the element changes in
    every frame, so each curve is read above its own resting level and against its own peak: another picture, a busier
    ground or less contrast then gives the same times. [] when nothing stands out of the rest: not measurable"""
    s = smooth(curve)
    if len(s) < 6:
        return []
    rest = float(np.percentile(s, 20))
    top, ground = float(s.max()) - rest, float(np.percentile(s, 60)) - rest
    cut = max(rel * top, 1.5 * ground)       # over what the ground does by itself
    if top < max(floor, 0.35 * rest, 1.8 * cut):
        return []
    wins = motion_windows(np.maximum(0.0, curve - rest), cut, merge_gap)[0]
    quiet = np.ones(len(s), bool)
    for w in wins:
        quiet[max(0, int(w["start"]) - 1):int(np.ceil(w["end"])) + 2] = False
    if quiet.sum() < 3:
        return wins
    around = float(np.percentile(s[quiet], 90)) - rest     # footage that jumps about all the time has no moves to time
    return [w for w in wins if w["peak_value"] >= 2.2 * around]


def stirs(curve, w, near):
    """does this curve rise at all where the other one has the move w? A small move beside a big one is still there"""
    s = smooth(curve)
    a, b = max(0, int(w["start"]) - near), min(len(s), int(np.ceil(w["end"])) + near + 1)
    beside = np.concatenate([s[max(0, a - 3 * near):a], s[b:b + 3 * near]])
    return len(beside) > 0 and b > a and float(s[a:b].max()) >= 1.6 * max(float(np.median(beside)), 0.1)


def match_bursts(ref_ws, bld_ws, reach, ref_c, bld_c, near):
    """pairs by time (both within reach frames), then the ones left alone on either side that a viewer would miss"""
    mid = lambda w: (w["start"] + w["end"]) / 2
    pairs, free = [], list(bld_ws)
    for r in sorted(ref_ws, key=lambda w: -w["peak_value"]):
        b = min(free, key=lambda w: abs(mid(w) - mid(r)), default=None)
        if b is not None and abs(mid(b) - mid(r)) <= reach:
            pairs.append((r, b))
            free.remove(b)
    alone = lambda ws, used: [w for w in ws if not any(w is u for u in used) and w["peak_value"] >= 0.5 * max(x["peak_value"] for x in ws)]
    return (sorted(pairs, key=lambda p: p[0]["start"]), [w for w in alone(ref_ws, [r for r, _ in pairs]) if not stirs(bld_c, w, near)],
            [w for w in alone(bld_ws, [b for _, b in pairs]) if not stirs(ref_c, w, near)])


def steady(vals, tol):
    """a curve that goes from A to B once: it crosses 10, 50 and 90 % of the way and stays past them (within tol frames). An
    ink curve over moving footage wanders back and forth, and its times then say nothing"""
    v = np.array([x for x in vals if x is not None], float)
    if len(v) < 6:
        return False
    v = smooth(v)
    a, b = float(np.median(v[:3])), float(np.median(v[-3:]))
    if abs(b - a) < 1e-6:
        return False
    p = (v - a) / (b - a)
    return all(np.flatnonzero(p < q)[-1] + 1 - np.argmax(p >= q) <= tol for q in (0.1, 0.5, 0.9))


def best_offset(ref_c, bld_c, pre, max_k, tie=0.001):
    """Offset k (frames, + = build late) maximising the Pearson correlation of ref[i] with build[i+k+pre]."""
    n = len(ref_c)
    scores = {}
    if ref_c.std() < 1e-6:
        return 0, 0.0, scores
    for k in range(-max_k, max_k + 1):
        i0 = max(0, -(k + pre))
        i1 = min(n, len(bld_c) - (k + pre))
        if i1 - i0 < max(8, n // 2):
            continue
        r = ref_c[i0:i1]
        b = bld_c[i0 + k + pre:i1 + k + pre]
        c = float(np.corrcoef(r, b)[0, 1]) if r.std() > 1e-6 and b.std() > 1e-6 else 0.0
        scores[k] = c
    if not scores:
        return 0, 0.0, scores
    top = max(scores.values())
    k = min((k for k, c in scores.items() if c >= top - tie), key=abs)  # near-ties go to the smallest shift
    return k, scores[k], scores


def ink_mask_and_lab(bgr, ksize, thresh):
    h, w = bgr.shape[:2]
    small = cv2.resize(bgr, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    k2 = max(3, ksize // 2) | 1
    med = cv2.resize(cv2.medianBlur(small, k2), (w, h), interpolation=cv2.INTER_LINEAR)
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    lab_m = cv2.cvtColor(med.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)
    return np.linalg.norm(lab - lab_m, axis=2) > thresh, lab


def lab_to_hex(lab):
    px = np.array(lab, np.float32).reshape(1, 1, 3)
    bgr = np.clip(cv2.cvtColor(px, cv2.COLOR_Lab2BGR)[0, 0] * 255, 0, 255).round().astype(int)
    return "#{:02x}{:02x}{:02x}".format(bgr[2], bgr[1], bgr[0])


def verdict(sev):
    return "n/a" if sev is None else ("PASS" if sev <= 1 else ("CLOSE" if sev <= 2 else "OFF"))


def sev_low_is_good(v, bar):
    return None if v is None else v / bar


def sev_high_is_good(v, bar, margin=0.1):
    if v is None:
        return None
    if v >= bar:
        return (1 - v) / max(1 - bar, 1e-6)
    return 1 + (bar - v) / margin


class Tracker:
    """Follows one element by template matching (grey, normalised cross-correlation) near its last position."""

    def __init__(self, tmpl, box, W, H, min_score=0.5):
        self.t = tmpl.astype(np.float32)
        self.box = box                       # x, y, w, h of the scored box (work px)
        self.off = None                      # template top-left minus box top-left
        self.W, self.H, self.min_score = W, H, min_score
        self.last = None

    def _distinct(self, res, ml, mv):
        """a weaker match still counts when it stands well clear of every other place (another background
        behind the same label lowers the score, not the peak's lead)"""
        th, tw = self.t.shape
        r = res.copy()
        x, y = ml
        r[max(0, y - th // 2):y + th // 2 + 1, max(0, x - tw // 2):x + tw // 2 + 1] = -1
        return float(r.max()) < 0.7 * mv

    def find(self, grey):
        th, tw = self.t.shape
        g = grey.astype(np.float32)
        if self.last is None:
            x0, y0, x1, y1 = 0, 0, self.W, self.H
        else:
            lx, ly = self.last
            mx, my = max(2 * tw, 40), max(2 * th, 40)
            x0, y0 = max(0, lx - mx), max(0, ly - my)
            x1, y1 = min(self.W, lx + tw + mx), min(self.H, ly + th + my)
        roi = g[y0:y1, x0:x1]
        if roi.shape[0] < th or roi.shape[1] < tw:
            return None, 0.0
        res = cv2.matchTemplate(roi, self.t, cv2.TM_CCOEFF_NORMED)
        _, mv, _, ml = cv2.minMaxLoc(res)
        if mv < self.min_score and self.last is not None:   # lost: look in the whole frame once
            res = cv2.matchTemplate(g, self.t, cv2.TM_CCOEFF_NORMED)
            _, mv, _, ml = cv2.minMaxLoc(res)
            x0 = y0 = 0
        if mv < self.min_score and not (mv >= 0.3 and self._distinct(res, ml, mv)):
            return None, float(mv)
        pos = (x0 + ml[0], y0 + ml[1])
        self.last = pos
        return pos, float(mv)


def curve_props(mask):
    """Ink area share, centre x / y, width, height (box fractions) of an ink mask, or None when empty."""
    if mask is None or not mask.any():
        return None
    ys, xs = np.nonzero(mask)
    h, w = mask.shape
    return {"area": len(xs) / mask.size, "x": float(xs.mean()) / w, "y": float(ys.mean()) / h,
            "w": float(np.percentile(xs, 98) - np.percentile(xs, 2)) / w,
            "h": float(np.percentile(ys, 98) - np.percentile(ys, 2)) / h}


def progress_times(vals, min_change=0.0):
    """Frame (sub-frame) where a curve first reaches 10 / 50 / 90 % of its change start -> end, or None
    (also None when the net change is under min_change: a still element's jitter is not a move)."""
    v = np.array([np.nan if x is None else x for x in vals], float)
    ok = ~np.isnan(v)
    if ok.sum() < 4:
        return None
    idx = np.arange(len(v))
    v = np.interp(idx, idx[ok], v[ok])
    a, b = float(np.median(v[:3])), float(np.median(v[-3:]))
    if abs(b - a) < max(1e-6, min_change) or abs(b - a) < 0.15 * (v.max() - v.min()):
        return None                          # no net change (a move out and back): no progress times
    p = (v - a) / (b - a)
    out = {}
    for q in (0.1, 0.5, 0.9):
        i = int(np.argmax(p >= q))
        if p[i] < q:
            return None
        out[q] = i - 1 + (q - p[i - 1]) / (p[i] - p[i - 1]) if i > 0 and p[i] != p[i - 1] else float(i)
    return out


WORD_BAR = 250.0          # ms: how far a device's arrival or its end may lie from its first / last word, against the reference


def word_span(v, t0, t1):
    """"first,last" (seconds) or a words.json / transcript.json -> (start of the first word, end of the last) inside t0..t1; None without"""
    if not v:
        return None
    q = re.fullmatch(r"\s*([\d.]+)\s*,\s*([\d.]+)\s*", str(v))
    if q:
        a, b = float(q[1]), float(q[2])
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from shotbook import word_clock
        W = [w for w in word_clock(v) if t0 - .1 <= w["start"] < t1]
        if not W:
            raise SystemExit(f"{v}: no word between {t0:.2f} and {t1:.2f} s")
        a, b = W[0]["start"], max(w["end"] for w in W)
    if b <= a:
        raise SystemExit(f"words {v}: the last word has to end after the first one starts")
    return a, b


def word_timing(ref_ws, bld_ws, ref_span, bld_span, ms, n=None):
    """the moves of a device against its own words. ref_ws / bld_ws: motion windows in frames; spans: (first, last word) in frames of the same
    clocks. -> {"arrives_err_ms", "done_err_ms"}: first move against the first word, last move against the last word, build minus reference
    (+ = late); None for a move that the window cuts, or that begins or ends within 2 frames of its edge (n = frames of the window):
    it was running already"""
    out = {}
    for key, i, edge, cut in (("arrives_err_ms", 0, "start", "cut_at_start"), ("done_err_ms", -1, "end", "cut_at_end")):
        r, b = ref_ws[i], bld_ws[i]
        if any(w[cut] or (w[edge] < 2 if i == 0 else n and w[edge] > n - 2) for w in (r, b)):
            out[key] = None
            continue
        out[key] = round(((b[edge] - bld_span[i]) - (r[edge] - ref_span[i])) * ms, 1)
    return out


# ---------------------------------------------------------------- drawing

def label(img, text, y=18, scale=0.5, color=(240, 240, 240)):
    cv2.putText(img, text, (6, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, (6, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def heat(smap, hidden):
    d = np.clip(1 - smap, 0, 1)
    h = cv2.applyColorMap((d * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    h[hidden] = (h[hidden] * 0.25).astype(np.uint8)
    return h


def draw_activity(path, ref_c, bld_c, ref_w, bld_w, thr_r, thr_b, fps, t0, offset):
    W, H, ml, mr, mt, mb = 1400, 420, 60, 20, 40, 50
    img = np.full((H, W, 3), 255, np.uint8)
    n = len(ref_c)
    top = max(float(ref_c.max()), float(bld_c.max()), 1e-6) * 1.1
    X = lambda i: int(ml + (W - ml - mr) * i / max(n - 1, 1))
    Y = lambda v: int(H - mb - (H - mt - mb) * v / top)
    for w, col, y0 in [(w, (255, 200, 160), 0) for w in ref_w] + [(w, (160, 200, 255), 1) for w in bld_w]:
        x0, x1 = X(w["start"]), X(w["end"])
        band = (mt + (H - mt - mb) // 2 * y0, mt + (H - mt - mb) // 2 * (y0 + 1))
        ov = img.copy()
        cv2.rectangle(ov, (x0, band[0]), (max(x1, x0 + 1), band[1]), col, -1)
        img = cv2.addWeighted(ov, 0.45, img, 0.55, 0)
    for s in range(0, int(n / fps) + 1):
        x = X(s * fps)
        cv2.line(img, (x, H - mb), (x, H - mb + 5), (0, 0, 0), 1)
        cv2.putText(img, f"{t0 + s:.0f}s" if t0 == int(t0) else f"{t0 + s:.1f}s", (x - 12, H - mb + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.line(img, (ml, H - mb), (W - mr, H - mb), (0, 0, 0), 1)
    for c, col, thr in [(ref_c, (180, 90, 20), thr_r), (bld_c, (20, 90, 200), thr_b)]:
        pts = np.array([[X(i), Y(v)] for i, v in enumerate(smooth(c))], np.int32)
        cv2.polylines(img, [pts], False, col, 2, cv2.LINE_AA)
        cv2.line(img, (ml, Y(thr)), (W - mr, Y(thr)), col, 1, cv2.LINE_4)
    for ws, col in [(ref_w, (180, 90, 20)), (bld_w, (20, 90, 200))]:
        for w in ws:
            cv2.circle(img, (X(w["peak"]), Y(w["peak_value"])), 5, col, -1)
    cv2.putText(img, f"activity: reference (blue, top band) vs build (orange, bottom band), raw timing; "
                     f"auto offset {offset:+d} f. Lines = thresholds, dots = peaks", (ml, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), img)


# ---------------------------------------------------------------- what the pack's other checks need

def scene_sha1(build, scene=None):
    """sha1 of the composition file the clip shows: what clip.json noted while filming, else the file as it is now"""
    if scene:
        return hashlib.sha1(Path(scene).read_bytes()).hexdigest()
    b = Path(build)
    for f in (b.with_suffix(".json"), b.parent / "clip.json"):
        try:
            c = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if c.get("scene_sha1"):
            return c["scene_sha1"]
        s = c.get("scene")                       # an older record names the scene only: good when the file is not newer than the clip
        p = Path(c.get("project") or ".") / (s["rel"] if isinstance(s, dict) else f"compositions/{s}.html") if s else None
        if p and p.is_file() and p.stat().st_mtime <= b.stat().st_mtime:
            return hashlib.sha1(p.read_bytes()).hexdigest()
    return None


def pack_frames(out, ref, t0, t1):
    """the reference frames of a pack's device; [what was written]. Ours carry a note, so a new moment replaces them"""
    out = Path(out).resolve()
    if out.parent.name != "proof" or out.parent.parent.name != "style":
        return []
    from frames import strip
    dev, style, said = out.name, out.parent.parent, []
    zoom, pic = style.parent / "reap" / "style" / "zoom" / dev, style / "ref" / f"{dev}.jpg"
    note, now = zoom / "from_diff.json", {"video": Path(ref).name, "from": round(t0, 3), "to": round(t1, 3)}
    try:
        was = json.loads(note.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        was = None
    if was != now and (was or len(list(zoom.glob("frame_*.jpg"))) < 3):
        strip(ref, t0, max(t1 - t0, .27), zoom, fps=15)
        note.write_text(json.dumps(now), encoding="utf-8")
        said.append(str(zoom))
    if not pic.exists() or (was and was != now):
        best, score = None, -1.
        p = probe(ref)
        for f in decode(ref, t0, t1 - t0, Fraction(5), p["w"], p["h"]):       # the fullest picture of the moment, not its first
            s = float(cv2.Canny(cv2.resize(f, (640, 360)), 60, 150).mean())
            if s > score * 1.02:
                best, score = f, s
        if best is not None:
            pic.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(pic), best, [cv2.IMWRITE_JPEG_QUALITY, 92])
            said.append(str(pic))
    return said


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref")
    ap.add_argument("build")
    ap.add_argument("--ref-from", type=float, required=True)
    ap.add_argument("--ref-to", type=float, required=True)
    ap.add_argument("--build-from", type=float, default=0.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--box", help="element box x,y,w,h (reference pixels, or fractions)")
    ap.add_argument("--hide-box", action="append", default=[], help="region left out of the whole-frame scores")
    ap.add_argument("--offset", default=None,
                    help="auto, or a fixed offset in frames (+ = build late). Default: auto; 0 in device mode "
                         "(--build-from is the device's start, so its timing error is reported, not aligned away)")
    ap.add_argument("--max-offset", type=float, default=0.5, help="auto search range in seconds")
    ap.add_argument("--width", type=int, default=960, help="working width (height follows the reference)")
    ap.add_argument("--grid", type=int, default=4)
    ap.add_argument("--rel", type=float, default=0.25, help="motion window threshold: share of the smaller of the two activity peaks")
    ap.add_argument("--floor", type=float, default=0.4, help="minimum activity for a motion window (0-255 scale)")
    ap.add_argument("--ink-thresh", type=float, default=18.0, help="Lab distance from the local median that counts as ink")
    ap.add_argument("--ink-k", type=int, default=0, help="median kernel in px (odd); 0 = H/24")
    ap.add_argument("--ink-tol", type=int, default=1, help="px tolerance when matching ink")
    ap.add_argument("--shift", type=int, default=3, help="ink alignment search, +- px")
    ap.add_argument("--bar-timing-ms", type=float, default=80.0)
    ap.add_argument("--bar-f1", type=float, default=0.85)
    ap.add_argument("--bar-ssim", type=float, default=0.6, help="p5 of the worst-cell SSIM (graphics; lower it for footage)")
    ap.add_argument("--bar-de", type=float, default=8.0, help="delta E of the mean ink / background colour")
    ap.add_argument("--worst", type=int, default=5)
    ap.add_argument("--no-video", action="store_true", help="skip side_by_side.mp4")
    ap.add_argument("--mode", default="full", choices=["full", "device", "style"],
                    help="full | device (only the box counts) | style (other content: distributions, no SSIM)")
    ap.add_argument("--same-text", action="store_true", help="style mode: the box shows the same words: score ink F1")
    ap.add_argument("--curves-only", action="store_true",
                    help="device mode: score timing and motion curves only (another text: ink F1 / colour not scored)")
    ap.add_argument("--ref-words", help="--curves-only: the reference's first and last word, 'first,last' in seconds of its file, or its words.json")
    ap.add_argument("--build-words", help="--curves-only: the same for the build clip")
    ap.add_argument("--follow", action="store_true", help="the box follows the element (template tracking)")
    ap.add_argument("--style-fps", type=float, default=3.0, help="style mode: frames per second for the statistics")
    ap.add_argument("--scene", help="the composition file the build clip shows (default: named by the clip.json next to the clip)")
    ap.add_argument("--no-pack-frames", action="store_true", help="do not write the reference frames of a pack's device")
    ap.add_argument("--camera", action="store_true",
                    help="style mode: also measure the camera moves of both windows (camera_moves.py) and score them")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    cv2.setNumThreads(2)                     # several run side by side (compare.py prove)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.offset is None:
        a.offset = "0" if a.mode == "device" else "auto"
    if a.mode == "device" and not a.box:
        raise SystemExit("--mode device needs --box (the element to score)")
    if a.follow and not a.box:
        raise SystemExit("--follow needs --box")
    pr, pb = probe(a.ref), probe(a.build)
    fps = pr["fps"]
    fpsf = float(fps)
    dur = a.ref_to - a.ref_from
    if dur <= 0:
        raise SystemExit("--ref-to must be after --ref-from")
    W = a.width - a.width % 2
    H = int(round(W * pr["h"] / pr["w"] / 2)) * 2
    box = parse_box(a.box, pr["w"], pr["h"], W, H) if a.box else None
    hidden = np.zeros((H, W), bool)
    for hb in a.hide_box:
        x, y, w, h = parse_box(hb, pr["w"], pr["h"], W, H)
        hidden[y:y + h, x:x + w] = True
    visible = ~hidden
    box_mask = None
    if box:
        box_mask = np.zeros((H, W), bool)
        box_mask[box[1]:box[1] + box[3], box[0]:box[0] + box[2]] = True
    if a.mode == "device":
        hidden = ~box_mask
        visible = box_mask.copy()

    # ---- pass 1: activity curves (blurred grey at working size)
    margin = a.max_offset if a.offset == "auto" else max(a.max_offset, abs(int(a.offset)) / fpsf)
    b_start = max(0.0, a.build_from - margin)
    pre = int(round((a.build_from - b_start) * fpsf))
    b_dur = dur + (a.build_from - b_start) + margin

    TW, TH = 160, max(2, int(round(160 * H / W)))

    kinds_by = {}          # style mode: what each activity spike really is (cut, reframe, shake, flash, whip)

    def curves(path, start, d):
        prev, whole, boxc, thumbs = None, [], [], []
        ring, pend, kinds = [], [], {}
        CW, CH = 480, max(2, int(round(480 * H / W / 2)) * 2)

        def settle(final=False):
            while pend and (final or pend[0] + 8 < len(whole)):
                c = pend.pop(0)
                lo = max(0, c - 8 - (len(whole) - len(ring)))
                k_ = c - (len(whole) - len(ring))
                if 0 < k_ < len(ring):
                    kinds[c] = classify_pair(ring[max(0, k_ - 8):k_ + 8], min(8, k_), CW)[0]
        for f in decode(path, start, d, fps, W, H):
            grey = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
            thumbs.append(cv2.resize(grey, (TW, TH), interpolation=cv2.INTER_AREA).astype(np.float32))
            g = cv2.GaussianBlur(grey, (5, 5), 0).astype(np.int16)
            if prev is None:
                whole.append(0.0)
                boxc.append(0.0)
            else:
                d_ = np.abs(g - prev)
                whole.append(float(d_[visible].mean()) if visible.any() else 0.0)
                boxc.append(float(d_[box_mask].mean()) if box else 0.0)
            prev = g
        return np.array(whole), np.array(boxc), thumbs

    print(f"decoding reference {a.ref_from:.2f}-{a.ref_to:.2f}s and build at {W}x{H}, {fpsf:.3f} fps ...")
    ref_whole, ref_box, ref_th = curves(a.ref, a.ref_from, dur)
    bld_whole, bld_box, bld_th = curves(a.build, b_start, b_dur)
    vis_t = cv2.resize(visible.astype(np.uint8), (TW, TH), interpolation=cv2.INTER_NEAREST).astype(bool)

    def mad(k_):  # mean grey difference of the paired thumbnails (visible part) at offset k_
        ds = [np.abs(ref_th[i] - bld_th[i + k_ + pre])[vis_t].mean() for i in range(len(ref_th))
              if 0 <= i + k_ + pre < len(bld_th)]
        return float(np.mean(ds)) if len(ds) >= max(8, len(ref_th) // 2) else None
    n = len(ref_whole)
    if n < 4:
        raise SystemExit("reference window gave fewer than 4 frames")
    if len(bld_whole) < pre + 4:
        raise SystemExit("build window gave too few frames (is --build-from past its end?)")
    src = "box" if box else "frame"
    ref_c = ref_box if box else ref_whole
    bld_c = bld_box if box else bld_whole

    # ---- alignment
    max_k = int(round(a.max_offset * fpsf))
    if a.offset == "auto":
        k, corr, cscores = best_offset(ref_c, bld_c, pre, max_k)
        if corr < 0.3 and box and a.mode == "full":  # element too quiet: fall back to the whole frame
            k2, corr2, cs2 = best_offset(ref_whole, bld_whole, pre, max_k)
            if corr2 > corr:
                k, corr, cscores = k2, corr2, cs2
        # fine step: among offsets whose activity correlation is close to the best, a clearly better pixel match
        # wins (same footage under a re-timed element); different footage gives similar errors and changes nothing
        cands = [kk for kk, c in cscores.items() if c >= corr - 0.05] + [0]
        errs = {kk: mad(kk) for kk in set(cands)}
        errs = {kk: v for kk, v in errs.items() if v is not None}
        if errs and k in errs:
            kb = min(errs, key=lambda kk: (errs[kk], abs(kk)))
            if errs[kb] < 0.8 * errs[k]:
                k, corr = kb, cscores.get(kb, corr)
        mode = "auto"
    else:
        k, corr, mode, cscores = int(a.offset), None, "fixed", {}
    if a.mode == "style" and not box and a.offset == "auto":
        k, corr, mode, cscores = 0, None, "none (style mode: different content, frames are not paired)", {}
    align = {"mode": mode, "offset_frames": k, "offset_ms": round(k * 1000 / fpsf, 1),
             "correlation": None if corr is None else round(corr, 3),
             "correlation_by_offset": {str(kk): round(v, 4) for kk, v in sorted(cscores.items()) if abs(kk - k) <= 5},
             "meaning": "build is late" if k > 0 else ("build is early" if k < 0 else "in sync")}

    # ---- timing (raw: build window from --build-from, no alignment)
    bld_raw = bld_c[pre:pre + n].copy()
    if len(bld_raw) < n:
        bld_raw = np.pad(bld_raw, (0, n - len(bld_raw)))
    bld_raw[0] = 0.0  # same as the reference curve: no change is measured into the first frame
    merge_gap = max(1, int(round(0.1 * fpsf)))
    # one threshold for both curves (share of the smaller peak), so that a build that moves less (lower contrast,
    # smaller element) does not turn its background motion into extra window time
    rpeak, bpeak = float(smooth(ref_c).max()), float(smooth(bld_raw).max())
    thr = max(a.rel * min(rpeak, bpeak), a.floor)
    alone_r = alone_b = []
    if a.mode == "device":
        rw, bw = (bursts(c, a.rel, a.floor, merge_gap) for c in (ref_c, bld_raw))
        rthr = bthr = thr
        matched, alone_r, alone_b = match_bursts(rw, bw, 0.6 * fpsf, ref_c, bld_raw, max(2, int(round(0.12 * fpsf))))
    else:
        rw, _, rthr = motion_windows(ref_c, thr, merge_gap)
        bw, _, bthr = motion_windows(bld_raw, thr, merge_gap)
        matched = list(zip(rw, bw))
    peak_ratio = round(bpeak / rpeak, 3) if rpeak > 0 else None
    ms = 1000 / fpsf

    def pair(both, shift=0.0):
        """Errors per window pair (build - ref, ms). 'scored' lists the errors that count for the verdict: the peak
        only when neither top is flat (a plateau has no stable peak), start / end only when not cut by the window."""
        rows = []
        for i, (r, b) in enumerate(both):
            row = {"window": i + 1, "ref_start_s": round(a.ref_from + r["start"] / fpsf, 3)}
            for key in ("start", "peak", "mid", "end"):
                row[f"{key}_err_ms"] = round((b[key] - shift - r[key]) * ms, 1)
            row["ref_len_ms"] = round((r["end"] - r["start"]) * ms, 1)
            row["build_len_ms"] = round((b["end"] - b["start"]) * ms, 1)
            cut = r["cut_at_start"] or b["cut_at_start"] or r["cut_at_end"] or b["cut_at_end"]
            sc = [] if cut else ["mid"]  # a move cut by the window edge has no reliable middle
            if not (r["cut_at_start"] or b["cut_at_start"]):
                sc.append("start")
            if not (r["cut_at_end"] or b["cut_at_end"]):
                sc.append("end")
            if not (r["flat_top"] or b["flat_top"]):
                sc.append("peak")
            row["scored"] = sc
            rows.append(row)
        return rows

    worst_err = lambda rows: max((abs(p[f"{m}_err_ms"]) for p in rows for m in p["scored"]), default=None)
    pairs = pair(matched)
    resid = pair(matched, shift=k)
    max_err, max_res = worst_err(pairs), worst_err(resid)
    count_ok = not (alone_r or alone_b) if a.mode == "device" else len(rw) == len(bw)
    t_sev = None
    other_words = a.mode == "device" and a.curves_only and not a.same_text
    spans = (word_span(a.ref_words, a.ref_from, a.ref_to), word_span(a.build_words, a.build_from, a.build_from + dur)) if other_words else (None, None)
    by_word = None
    if a.mode == "style" and not box:
        pass                                 # different content: whole-frame motion is compared as statistics
    elif other_words:                        # other words, other lengths: only the distance to the device's own words means something
        if all(spans) and rw and bw:
            fr = [(x - t0) * fpsf for sp, t0 in zip(spans, (a.ref_from, a.build_from)) for x in sp]
            by_word = word_timing(rw, bw, fr[:2], fr[2:], ms, dur * fpsf)
            errs_ = [abs(v) for v in by_word.values() if v is not None]
            t_sev = sev_low_is_good(max(errs_), WORD_BAR) if errs_ else None
    elif a.mode == "device" and (not rw or count_ok and not pairs):
        pass                                 # no move stands out in the reference: nothing to time
    elif rw or bw:
        t_sev = sev_low_is_good(max_err, a.bar_timing_ms) if pairs else 3.0
        if not count_ok:
            t_sev = max(t_sev or 0, 2.5)
    fmt_w = lambda ws, t0: [{"start_s": round(t0 + w["start"] / fpsf, 3), "peak_s": round(t0 + w["peak"] / fpsf, 3),
                             "mid_s": round(t0 + w["mid"] / fpsf, 3), "end_s": round(t0 + w["end"] / fpsf, 3),
                             "peak_activity": w["peak_value"], "flat_top": w["flat_top"],
                             "runs_past_window_start": w["cut_at_start"], "runs_past_window_end": w["cut_at_end"]}
                            for w in ws]
    timing = {"source": src, "threshold_rel": a.rel, "threshold_activity": round(thr, 3),
              "peak_activity": {"ref": round(rpeak, 3), "build": round(bpeak, 3), "build_over_ref": peak_ratio}, "ref_windows": fmt_w(rw, a.ref_from),
              "build_windows": fmt_w(bw, a.build_from), "pairs": pairs, "max_abs_err_ms": max_err,
              "measurable": bool(rw), "window_count_match": count_ok, "residual_after_offset": {"pairs": resid, "max_abs_err_ms": max_res},
              "verdict": verdict(t_sev)}
    not_scored = None
    if other_words and t_sev is None:
        not_scored = ("other words: timing not scored" + (" (every move runs past the window)" if by_word else " (no move in one of the two)" if all(spans) else
                      ": give --ref-words and --build-words (first and last word of each side) to score it from word to word"))
    if other_words:
        timing.update(verdict="n/a" if t_sev is None else verdict(t_sev), other_words=True, by_word=by_word, note=not_scored)
    short = dur - max(0.0, pb["duration"] - a.build_from) if pb.get("duration") else 0
    if short > 0.1:
        timing["build_shorter_s"] = round(short, 2)

    # ---- pass 2: look scores, ink, side-by-side
    g = a.grid
    ys, xs = np.linspace(0, H, g + 1).astype(int), np.linspace(0, W, g + 1).astype(int)
    SW = min(W, 640)  # SSIM is computed at <= 640 px wide (the usual downsampling for large frames)
    SH = int(round(H * SW / W))
    vis_s = cv2.resize(visible.astype(np.uint8), (SW, SH), interpolation=cv2.INTER_NEAREST).astype(bool)
    vis_f = vis_s.astype(np.float32)
    yss, xss = np.linspace(0, SH, g + 1).astype(int), np.linspace(0, SW, g + 1).astype(int)
    if a.mode == "device":                   # the SSIM grid covers the box only
        g = min(g, max(1, min(box[2], box[3]) * SW // W // 12))
        bx0, by0 = int(box[0] * SW / W), int(box[1] * SH / H)
        bx1, by1 = int(np.ceil((box[0] + box[2]) * SW / W)), int(np.ceil((box[1] + box[3]) * SH / H))
        yss, xss = np.linspace(by0, by1, g + 1).astype(int), np.linspace(bx0, bx1, g + 1).astype(int)
        ys, xs = (yss * H / SH).astype(int), (xss * W / SW).astype(int)
    cell_n = [[float(vis_f[yss[r]:yss[r + 1], xss[c]:xss[c + 1]].sum()) for c in range(g)] for r in range(g)]
    cell_vis = [[cell_n[r][c] / max(1, (yss[r + 1] - yss[r]) * (xss[c + 1] - xss[c])) for c in range(g)] for r in range(g)]
    to_s = lambda img: cv2.resize(img, (SW, SH), interpolation=cv2.INTER_AREA) if SW != W else img
    ksize = a.ink_k if a.ink_k > 0 else max(5, int(round(H / 24)))
    ksize += 1 - ksize % 2
    S = a.shift
    shifts = [(dx, dy) for dy in range(-S, S + 1) for dx in range(-S, S + 1)]
    if box:
        bx, by, bwid, bhei = box
        pad = ksize // 2 + S + 2
        ix = iy = pad

        def crop(img, at=None):  # box + pad on every side, edges replicated when the pad leaves the frame
            cx_, cy_ = at if at is not None else (bx, by)
            x0, y0, x1, y1 = cx_ - pad, cy_ - pad, cx_ + bwid + pad, cy_ + bhei + pad
            c = img[max(0, y0):min(H, y1), max(0, x0):min(W, x1)]
            return cv2.copyMakeBorder(c, max(0, -y0), max(0, y1 - H), max(0, -x0), max(0, x1 - W), cv2.BORDER_REPLICATE)
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * a.ink_tol + 1,) * 2) if a.ink_tol > 0 else None
        dil = (lambda m: cv2.dilate(m.astype(np.uint8), kern).astype(bool)) if kern is not None else (lambda m: m)
        ink_ref_n = []
        tp_p = np.zeros((n, len(shifts)), np.int64)
        tp_r = np.zeros((n, len(shifts)), np.int64)
        bld_n_s = np.zeros((n, len(shifts)), np.int64)
        lab_acc = {"ref_ink": [np.zeros(3), 0], "bld_ink": [np.zeros(3), 0], "ref_bg": [np.zeros(3), 0], "bld_bg": [np.zeros(3), 0]}
        # the reference element as a template: the frame with the most ink in the box, cropped to that ink
        best_i, best_n, tmpl = None, -1, None
        for i_, rf_ in enumerate(decode(a.ref, a.ref_from, dur, fps, W, H)):
            if i_ % 2:
                continue
            m_, _ = ink_mask_and_lab(crop(rf_), ksize, a.ink_thresh)
            m_ = m_[iy:iy + bhei, ix:ix + bwid]
            if m_.sum() > best_n:
                best_n, best_i = int(m_.sum()), i_
                bb = cv2.boundingRect(m_.astype(np.uint8)) if m_.any() else (0, 0, bwid, bhei)
                gx, gy = max(0, bb[0] - 3), max(0, bb[1] - 3)
                gw, gh = min(bwid - gx, bb[2] + 6), min(bhei - gy, bb[3] + 6)
                tmpl = (cv2.cvtColor(rf_, cv2.COLOR_BGR2GRAY)[by + gy:by + gy + gh, bx + gx:bx + gx + gw].copy(),
                        gx, gy)
        trackers = None
        if tmpl is not None and best_n > 20 and tmpl[0].shape[0] >= 6 and tmpl[0].shape[1] >= 6:
            trackers = {"ref": Tracker(tmpl[0], box, W, H), "build": Tracker(tmpl[0], box, W, H)}
            tmpl_off = (tmpl[1], tmpl[2])
        track_log = {"ref": [], "build": []}
        props = {"ref": [], "build": []}

    sbs_w = min(W, 640)
    sbs_h = int(round(H * sbs_w / W / 2)) * 2
    writer = None
    if not a.no_video:
        writer = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                   "-s", f"{sbs_w * 2}x{sbs_h + 28}", "-r", f"{fps.numerator}/{fps.denominator}",
                                   "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                                   "-pix_fmt", "yuv420p", str(out / "side_by_side.mp4")], stdin=subprocess.PIPE)

    per = []
    style_recs = {"ref": [], "build": []}
    style_step = max(1, int(round(fpsf / max(0.1, a.style_fps))))
    if a.mode == "style":
        from style_stats import frame_stats
    ref_gen = decode(a.ref, a.ref_from, dur, fps, W, H)
    bld_gen = decode(a.build, b_start, b_dur, fps, W, H)
    bj = -1
    bframe = None
    for i, rf in enumerate(ref_gen):
        if i >= n:
            break
        j = i + k + pre
        if j < 0:
            continue
        while bj < j:
            bframe = next(bld_gen, None)
            bj += 1
            if bframe is None:
                break
        if bframe is None:
            break
        rg, bg = to_s(cv2.cvtColor(rf, cv2.COLOR_BGR2GRAY)), to_s(cv2.cvtColor(bframe, cv2.COLOR_BGR2GRAY))
        smv = ssim_map(rg, bg) * vis_f
        whole = float(smv.sum() / vis_f.sum()) if vis_f.any() else None
        cells = np.full((g, g), np.nan)
        for r in range(g):
            for c in range(g):
                if cell_vis[r][c] >= 0.25:
                    cells[r, c] = smv[yss[r]:yss[r + 1], xss[c]:xss[c + 1]].sum() / cell_n[r][c]
        wc = int(np.nanargmin(cells)) if not np.all(np.isnan(cells)) else 0
        rec = {"i": i, "ref_t": round(a.ref_from + i / fpsf, 3), "build_t": round(b_start + j / fpsf, 3),
               "ssim": round(whole, 4) if whole is not None else None,
               "worst_cell": round(float(np.nanmin(cells)), 4), "worst_cell_rc": [wc // g + 1, wc % g + 1],
               "cells": cells}
        if box:
            at_r = at_b = None
            if trackers:
                for nm, img in (("ref", rf), ("build", bframe)):
                    pos, sc_ = trackers[nm].find(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
                    bpos = None if pos is None else (pos[0] - tmpl_off[0], pos[1] - tmpl_off[1])
                    track_log[nm].append((bpos, round(sc_, 3)))
                    if a.follow and bpos is not None:
                        if nm == "ref":
                            at_r = bpos
                        else:
                            at_b = bpos
            ri, rlab = ink_mask_and_lab(crop(rf, at_r), ksize, a.ink_thresh)
            bi, blab = ink_mask_and_lab(crop(bframe, at_b), ksize, a.ink_thresh)
            rin = ri[iy:iy + bhei, ix:ix + bwid]
            rin_d = dil(rin)
            bi_d = dil(bi)
            for si, (dx, dy) in enumerate(shifts):
                bs = bi[iy + dy:iy + dy + bhei, ix + dx:ix + dx + bwid]
                bsd = bi_d[iy + dy:iy + dy + bhei, ix + dx:ix + dx + bwid]
                bld_n_s[i, si] = np.count_nonzero(bs)
                tp_p[i, si] = np.count_nonzero(bs & rin_d)
                tp_r[i, si] = np.count_nonzero(rin & bsd)
            ink_ref_n.append(int(np.count_nonzero(rin)))
            bin0 = bi[iy:iy + bhei, ix:ix + bwid]
            rl, bl = rlab[iy:iy + bhei, ix:ix + bwid], blab[iy:iy + bhei, ix:ix + bwid]
            for key, lab, m in [("ref_ink", rl, rin), ("bld_ink", bl, bin0), ("ref_bg", rl, ~rin), ("bld_bg", bl, ~bin0)]:
                if m.any():
                    lab_acc[key][0] += lab[m].sum(axis=0)
                    lab_acc[key][1] += int(m.sum())
            rec["_bld_ink0"] = int(bin0.sum())
            props["ref"].append(curve_props(rin))
            props["build"].append(curve_props(bin0))
        per.append(rec)
        if a.mode == "style" and i % style_step == 0:
            style_recs["ref"].append(frame_stats(rf))
            style_recs["build"].append(frame_stats(bframe))
        if writer:
            L, R = cv2.resize(rf, (sbs_w, sbs_h), interpolation=cv2.INTER_AREA), cv2.resize(bframe, (sbs_w, sbs_h), interpolation=cv2.INTER_AREA)
            bar = np.full((28, sbs_w * 2, 3), 25, np.uint8)
            label(bar, f"REFERENCE {rec['ref_t']:.2f}s", 19, 0.5)
            cv2.putText(bar, f"BUILD {rec['build_t']:.2f}s (offset {k:+d} f)  SSIM {rec['ssim'] or 0:.3f}  worst cell {rec['worst_cell']:.3f}",
                        (sbs_w + 6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
            frame = np.vstack([bar, np.hstack([L, R])])
            try:
                writer.stdin.write(frame.tobytes())
            except (BrokenPipeError, OSError):
                writer = None
    ref_gen.close()
    bld_gen.close()
    if writer:
        writer.stdin.close()
        writer.wait()
    if not per:
        raise SystemExit("no frame pairs (offset pushes the build out of range?)")

    ss = np.array([p["ssim"] for p in per if p["ssim"] is not None])
    wcs = np.array([p["worst_cell"] for p in per])
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        cell_mean = np.nanmean(np.stack([p["cells"] for p in per]), axis=0)
    p5 = float(np.percentile(wcs, 5))
    s_sev = sev_high_is_good(p5, a.bar_ssim)
    look = {"mean_ssim": round(float(ss.mean()), 4) if len(ss) else None,
            "p5_ssim": round(float(np.percentile(ss, 5)), 4) if len(ss) else None,
            "worst_cell_mean": round(float(wcs.mean()), 4), "worst_cell_p5": round(p5, 4), "grid": g,
            "cell_mean_ssim": [[None if np.isnan(v) else round(float(v), 3) for v in row] for row in cell_mean],
            "hidden_share": round(float(hidden.mean()), 3), "verdict": verdict(s_sev)}

    style, st_sev = None, None
    if a.mode == "style":
        from style_stats import pooled, motion_stats, compare as st_compare, public
        rs, bs = pooled(style_recs["ref"]), pooled(style_recs["build"])
        # cuts: the shared detector on both windows (the same count as analyze.py and camera_moves.py)
        from shot_changes import detect as sc_detect, compare_pace
        dets = {}
        for nm, vid, t0_ in (("ref", a.ref, a.ref_from), ("build", a.build, a.build_from)):
            dets[nm] = sc_detect(vid, t0_, t0_ + dur)
            (out / f"changes_{nm}.json").write_text(json.dumps(dets[nm], indent=1), encoding="utf-8")
        rs["motion"] = motion_stats(ref_whole, fpsf, changes=dets["ref"])
        bs["motion"] = motion_stats(bld_whole[pre:pre + n], fpsf, changes=dets["build"])
        rows_ = st_compare(rs, bs)
        for r_ in compare_pace(dets["ref"]["pace"], dets["build"]["pace"]):
            if r_["status"] == "n/a":
                continue
            rows_.append({"metric": "pace: " + r_["metric"], "key": r_["key"], "group": "pace",
                          "reference": r_["reference"], "build": r_["ours"], "tolerance": None,
                          "status": r_["status"], "severity": r_["err"], "hint": r_.get("hint", "")})
        if a.camera:
            import argparse as _ap
            from camera_moves import measure as cam_measure, compare_rows as cam_rows
            cams = {}
            for nm, vid, t0_ in (("ref", a.ref, a.ref_from), ("build", a.build, a.build_from)):
                ns = _ap.Namespace(video=vid, out=str(out / f"camera_{nm}"), analysis=None, t0=t0_, t1=t0_ + dur,
                                   words=None, words_offset=0.0, fps=None, width=480, no_strips=False,
                                   changes=str(out / f"changes_{nm}.json"), sources=None)
                cam_measure(ns)
                cams[nm] = json.loads((out / f"camera_{nm}" / "camera_moves.json").read_text(encoding="utf-8"))["summary"]
            for r_ in cam_rows(cams["ref"], cams["build"]):
                if r_["status"] == "n/a":
                    continue
                rows_.append({"metric": "camera: " + r_["metric"], "key": "camera." + r_["key"], "group": "camera",
                              "reference": r_["reference"], "build": r_["ours"], "tolerance": None,
                              "status": r_["status"], "severity": r_["err"], "hint": r_.get("hint", "")})
        style = {"reference": public(rs), "build": public(bs), "rows": rows_,
                 "note": "style mode: whole-frame SSIM and timing are not scored (different content)"}
        if rows_:
            st_sev = max(r_["severity"] for r_ in rows_)
        look["verdict"] = "n/a"
        s_sev = None
    if a.mode == "device" and a.curves_only:
        # another text / picture in the same device: pixel SSIM inside the box measures the words, not the device;
        # --curves-only scores the curves and timing only (as documented), the look is reported, not scored
        look["verdict"] = "n/a"
        look["note"] = "curves-only: reported, not scored"
        s_sev = None

    element, f1s, e_sev, de_sev = None, None, None, None
    if box:
        idx = [p["i"] for p in per]
        TPP, TPR, BN = tp_p[idx].sum(0), tp_r[idx].sum(0), bld_n_s[idx].sum(0)
        RN = sum(ink_ref_n)
        f1_by = []
        for si in range(len(shifts)):
            P = TPP[si] / BN[si] if BN[si] else (1.0 if RN == 0 else 0.0)
            R = TPR[si] / RN if RN else (1.0 if BN[si] == 0 else 0.0)
            f1_by.append(2 * P * R / (P + R) if P + R else 0.0)
        best = max(range(len(shifts)), key=lambda s_: (round(f1_by[s_], 4), -abs(shifts[s_][0]) - abs(shifts[s_][1])))
        dx, dy = shifts[best]
        P = TPP[best] / BN[best] if BN[best] else (1.0 if RN == 0 else 0.0)
        R = TPR[best] / RN if RN else (1.0 if BN[best] == 0 else 0.0)
        f1 = 2 * P * R / (P + R) if P + R else 0.0
        f1s = []
        for p, rn in zip(per, ink_ref_n):
            i = p["i"]
            bn = bld_n_s[i, best]
            pp = tp_p[i, best] / bn if bn else (1.0 if rn == 0 else 0.0)
            rr = tp_r[i, best] / rn if rn else (1.0 if bn == 0 else 0.0)
            ff = 2 * pp * rr / (pp + rr) if pp + rr else 0.0
            p.update(ink_p=round(pp, 3), ink_r=round(rr, 3), ink_f1=round(ff, 3), ink_px_ref=rn, ink_px_build=int(bn))
            if rn or bn:
                f1s.append(ff)
        mean_lab = {key: (v[0] / v[1] if v[1] else None) for key, v in lab_acc.items()}
        de = lambda x, y: None if x is None or y is None else round(float(np.linalg.norm(x - y)), 2)
        de_ink, de_bg = de(mean_lab["ref_ink"], mean_lab["bld_ink"]), de(mean_lab["ref_bg"], mean_lab["bld_bg"])
        e_sev = sev_high_is_good(f1, a.bar_f1)
        de_max = max([v for v in (de_ink, de_bg) if v is not None], default=None)
        de_sev = sev_low_is_good(de_max, a.bar_de)
        element = {"box_work_px": list(box), "work_size": [W, H], "median_kernel_px": ksize, "ink_thresh": a.ink_thresh,
                   "best_shift_px": [dx, dy], "best_shift_ref_px": [round(dx * pr["w"] / W, 1), round(dy * pr["h"] / H, 1)],
                   "precision": round(P, 4), "recall": round(R, 4), "f1": round(f1, 4),
                   "f1_frames_p10": round(float(np.percentile(f1s, 10)), 4) if f1s else None,
                   "frames_with_ink": len(f1s), "ink_px_ref": RN, "ink_px_build": int(sum(p.get("_bld_ink0", 0) for p in per)),
                   "delta_e_ink": de_ink, "delta_e_background": de_bg,
                   "ink_hex": {"ref": mean_lab["ref_ink"] is not None and lab_to_hex(mean_lab["ref_ink"]) or None,
                               "build": mean_lab["bld_ink"] is not None and lab_to_hex(mean_lab["bld_ink"]) or None},
                   "background_hex": {"ref": mean_lab["ref_bg"] is not None and lab_to_hex(mean_lab["ref_bg"]) or None,
                                      "build": mean_lab["bld_bg"] is not None and lab_to_hex(mean_lab["bld_bg"]) or None},
                   "verdict_f1": verdict(e_sev), "verdict_colour": verdict(de_sev)}

    # ---- motion curves of the element (device mode, or any run with a box)
    curves, c_sev = None, None
    if box and props["ref"]:
        curves = {}
        for key in ("area", "x", "y", "w", "h"):
            rv = [None if q is None else q[key] for q in props["ref"]]
            bv = [None if q is None else q[key] for q in props["build"]]
            # a move = at least 3 % of the box (x, y, w, h) or a quarter of the ink area
            def floor_(vs):
                ok_ = [v for v in vs if v is not None]
                return (0.25 * float(np.median(ok_)) if ok_ else 0.0) if key == "area" else 0.06 if a.curves_only else 0.03
            pr_, pb_ = progress_times(rv, floor_(rv)), progress_times(bv, floor_(bv))
            c = {"ref_range": None, "build_range": None}
            okr = [v for v in rv if v is not None]
            okb = [v for v in bv if v is not None]
            if okr:
                c["ref_range"] = [round(min(okr), 4), round(max(okr), 4)]
            if okb:
                c["build_range"] = [round(min(okb), 4), round(max(okb), 4)]
            if pr_ and pb_ and a.mode == "device" and not all(steady(v, 0.08 * fpsf) for v in (rv, bv)):
                c["not_scored"] = "the ink wanders (moving footage in the box): no clean move to time"
                pr_ = pb_ = None
            if pr_ and pb_:
                # build frames are paired with an offset of k: add it back for the raw timing error
                c["progress_err_ms"] = {f"t{int(q * 100)}": round((pb_[q] + k - pr_[q]) * ms, 1) for q in pr_}
                c["ref_t_s"] = {f"t{int(q * 100)}": round(a.ref_from + pr_[q] / fpsf, 3) for q in pr_}
            pairs_v = [(x, y) for x, y in zip(rv, bv) if x is not None and y is not None]
            if len(pairs_v) >= 3:
                xr, yb = np.array(pairs_v).T
                span = max(float(np.ptp(xr)), 1e-3)
                c["rmse_of_ref_range"] = round(float(np.sqrt(np.mean((yb - xr) ** 2))) / span, 3)
            curves[key] = c
        if a.mode == "device" and a.curves_only:      # how large the ink is follows the words; where it is follows the move
            for key in ("area", "w", "h"):
                if curves[key].pop("progress_err_ms", None):
                    curves[key]["not_scored"] = "other words have another size"
        errs = [abs(e_) for c in curves.values() for e_ in c.get("progress_err_ms", {}).values()]
        if errs and not other_words:         # 10 / 50 / 90 % of the change on the clock: only for the same words
            c_sev = sev_low_is_good(max(errs), a.bar_timing_ms)
        curves["note"] = ("ink inside the box per frame: area (share of the box), centre x / y and width / height "
                          "(box fractions); progress_err_ms = when the build reaches 10 / 50 / 90 % of the change "
                          "minus when the reference does (raw time, + = build late)")

    # ---- does the element stay in the box? (a label riding a scaling map leaves it)
    follow = None
    if box and trackers:
        def outside_share(log):
            hits = [p_ for p_, sc_ in log if p_ is not None]
            if not hits:
                return None, None
            far = sum(1 for (x_, y_) in hits if abs(x_ - bx) > 0.5 * bwid or abs(y_ - by) > 0.5 * bhei)
            return far / len(hits), hits
        fr_r, hits_r = outside_share(track_log["ref"])
        fr_b, hits_b = outside_share(track_log["build"])
        follow = {"active": bool(a.follow), "template_from_ref_s": round(a.ref_from + best_i / fpsf, 3),
                  "found_share": {nm: round(sum(p_ is not None for p_, _ in track_log[nm]) / max(1, len(track_log[nm])), 3)
                                  for nm in ("ref", "build")},
                  "outside_box_share": {"ref": None if fr_r is None else round(fr_r, 3),
                                        "build": None if fr_b is None else round(fr_b, 3)}}
        if hits_r and hits_b:
            dxs = [b_[0] - r_[0] for (r_, _), (b_, _) in zip(track_log["ref"], track_log["build"]) if r_ and b_]
            dys = [b_[1] - r_[1] for (r_, _), (b_, _) in zip(track_log["ref"], track_log["build"]) if r_ and b_]
            if dxs:
                follow["build_minus_ref_px"] = [round(float(np.median(dxs)) * pr["w"] / W, 1),
                                                round(float(np.median(dys)) * pr["h"] / H, 1)]
        warn = []
        for nm, fr_, hits in (("reference", fr_r, hits_r), ("build", fr_b, hits_b)):
            if fr_ is not None and fr_ >= 0.3:
                xs_ = [p_[0] for p_ in hits]
                ys_ = [p_[1] for p_ in hits]
                ux0, uy0 = max(0, min(xs_)), max(0, min(ys_))
                ux1, uy1 = min(W, max(xs_) + bwid), min(H, max(ys_) + bhei)
                sug = [round(ux0 * pr["w"] / W), round(uy0 * pr["h"] / H), round((ux1 - ux0) * pr["w"] / W),
                       round((uy1 - uy0) * pr["h"] / H)]
                warn.append(f"the element sits outside --box in {fr_ * 100:.0f} % of the {nm} frames where it is "
                            f"found (it moves or rides a scaling layer): rerun with --follow, or a box that covers its "
                            f"path in the {nm}: --box {','.join(str(v) for v in sug)}")
        if warn and not a.follow:
            follow["warnings"] = warn
        elif not a.follow and element and element["recall"] < 0.3 and follow["found_share"]["build"] < 0.3:
            follow["warnings"] = ["the reference element is hardly found in the build at all (another look, or it "
                                  "never appears): check worst.jpg"]

    # ---- worst moments
    bad = []
    for p in per:
        sc = p["worst_cell"]
        if box and (p.get("ink_px_ref") or p.get("ink_px_build")):
            sc = min(sc, p["ink_f1"])
        bad.append(1 - sc)
    bad = np.array(bad)
    order, taken, sep = np.argsort(-bad, kind="stable"), [], max(3, int(round(0.25 * fpsf)))
    for o in order:
        if all(abs(int(o) - t) > sep for t in taken):
            taken.append(int(o))
        if len(taken) >= a.worst:
            break
    worst = []
    for rank, o in enumerate(taken, 1):
        p = per[o]
        wm = {"rank": rank, "frame": p["i"], "ref_t": p["ref_t"], "build_t": p["build_t"], "ssim": p["ssim"],
              "worst_cell": p["worst_cell"], "worst_cell_rc": p["worst_cell_rc"]}
        if box:
            wm.update(ink_f1=p.get("ink_f1"), ink_p=p.get("ink_p"), ink_r=p.get("ink_r"))
        worst.append(wm)

    # ---- pass 3: worst.jpg
    want = {per[o]["i"]: per[o] for o in taken}
    grabs = {}
    rf_by_i = {}
    for i, rf in enumerate(decode(a.ref, a.ref_from, dur, fps, W, H)):
        if i in want:
            rf_by_i[i] = rf
        if i >= max(want):
            break
    want_b = {want[i]["i"] + k + pre: i for i in want}
    for j, bf in enumerate(decode(a.build, b_start, b_dur, fps, W, H)):
        if j in want_b:
            grabs[want_b[j]] = bf
        if j >= max(want_b):
            break
    tw = min(W, 480)
    th = int(round(H * tw / W))
    zoom = None
    if box and a.mode == "device":           # device mode: the panels show the box (padded), enlarged
        px_, py_ = max(24, box[2] // 2), max(24, box[3] // 2)
        zx0, zy0 = max(0, box[0] - px_), max(0, box[1] - py_)
        zx1, zy1 = min(W, box[0] + box[2] + px_), min(H, box[1] + box[3] + py_)
        zoom = (zx0, zy0, zx1, zy1)
        th = int(np.clip(round((zy1 - zy0) * tw / (zx1 - zx0)), 60, 480))
    rows = []
    for wmo in worst:
        i = wmo["frame"]
        rf, bf = rf_by_i.get(i), grabs.get(i)
        if rf is None or bf is None:
            continue
        sm = ssim_map(to_s(cv2.cvtColor(rf, cv2.COLOR_BGR2GRAY)), to_s(cv2.cvtColor(bf, cv2.COLOR_BGR2GRAY)))
        hm = cv2.resize(heat(sm, ~vis_s), (W, H), interpolation=cv2.INTER_NEAREST)
        r_, c_ = wmo["worst_cell_rc"]
        panels = []
        for im in (rf.copy(), bf.copy(), hm):
            cv2.rectangle(im, (xs[c_ - 1], ys[r_ - 1]), (xs[c_] - 1, ys[r_] - 1), (0, 255, 255), 2)
            if box:
                cv2.rectangle(im, (box[0], box[1]), (box[0] + box[2], box[1] + box[3]), (255, 255, 0), 1)
            if zoom:
                im = im[zoom[1]:zoom[3], zoom[0]:zoom[2]]
                panels.append(cv2.resize(im, (tw, th), interpolation=cv2.INTER_CUBIC))
                continue
            panels.append(cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA))
        if zoom:                                 # labels under the picture, not over the element
            panels = [np.vstack([p_, np.full((22, tw, 3), 30, np.uint8)]) for p_ in panels]
            for p_, t_ in zip(panels, (f"REF {wmo['ref_t']:.2f}s", f"BUILD {wmo['build_t']:.2f}s", "1 - SSIM (box)")):
                label(p_, t_, y=th + 16)
            panels = [p_ for p_ in panels]
        if not zoom:
            label(panels[0], f"REF {wmo['ref_t']:.2f}s")
            label(panels[1], f"BUILD {wmo['build_t']:.2f}s")
            label(panels[2], "1 - SSIM (yellow = worst cell)")
        head = np.full((26, tw * 3, 3), 30, np.uint8)
        txt = f"#{wmo['rank']}  ref {wmo['ref_t']:.2f}s  SSIM {wmo['ssim'] or 0:.3f}  worst cell r{r_}c{c_} {wmo['worst_cell']:.3f}"
        if box and wmo.get("ink_f1") is not None:
            txt += f"  ink F1 {wmo['ink_f1']:.2f} (P {wmo['ink_p']:.2f} R {wmo['ink_r']:.2f})"
        cv2.putText(head, txt, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
        rows.append(np.vstack([head, np.hstack(panels)]))
    if rows:
        cv2.imwrite(str(out / "worst.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    draw_activity(out / "activity.png", ref_c, bld_raw, rw, bw, rthr, bthr, fpsf, a.ref_from, k)

    # ---- verdicts and the biggest thing to fix
    items = []
    if t_sev is not None and by_word:
        nm_, e = max(((x, v) for x, v in by_word.items() if v is not None), key=lambda q: abs(q[1]))
        items.append(("timing", t_sev, ("the device arrives" if nm_ == "arrives_err_ms" else "the last move is done") + f" {abs(e):.0f} ms {'later' if e > 0 else 'earlier'} than the reference does, "
                      f"counted from its {'first' if nm_ == 'arrives_err_ms' else 'last'} word (bar {WORD_BAR:.0f} ms)"))
    elif t_sev is not None:
        if not count_ok:
            when = lambda ws: ", ".join(f"{w['start'] / fpsf:.2f} s" for w in ws)
            msg = "; ".join([f"the reference moves at {when(alone_r)} and the build does not"] * bool(alone_r)
                            + [f"the build moves at {when(alone_b)} and the reference does not"] * bool(alone_b)) if a.mode == "device" else (
                   f"motion windows: the reference has {len(rw)}, the build {len(bw)} - a move is missing, extra or "
                   f"merged (see activity.png)")
        elif k != 0 and max_res is not None and max_res <= a.bar_timing_ms:
            msg = (f"the whole {'element' if box else 'shot'} is {abs(k) * ms:.0f} ms {'late' if k > 0 else 'early'}: "
                   f"move it {abs(k)} frame(s) {'earlier' if k > 0 else 'later'}")
        elif pairs:
            pw = max(pairs, key=lambda p: max([abs(p[f"{m}_err_ms"]) for m in p["scored"]] or [0]))
            which = max(pw["scored"] or ["start"], key=lambda s_: abs(pw[f"{s_}_err_ms"]))
            e = pw[f"{which}_err_ms"]
            name = {"mid": "the middle of the move (half the motion done)"}.get(which, which)
            msg = (f"the move at {pw['ref_start_s'] - a.ref_from:.2f} s: {name.replace('the middle of the move', 'its middle')} is {abs(e):.0f} ms {'late' if e > 0 else 'early'}; "
                   f"it takes {pw['ref_len_ms']:.0f} ms in the reference and {pw['build_len_ms']:.0f} ms in the build") if a.mode == "device" else (
                   f"motion window {pw['window']} (ref {pw['ref_start_s']:.2f}s): {name} is {abs(e):.0f} ms "
                   f"{'late' if e > 0 else 'early'}; length ref {pw['ref_len_ms']:.0f} ms vs build {pw['build_len_ms']:.0f} ms"
                   + (" - the easing / duration differs (mid early = ease-out, late = ease-in)" if which != "start" else ""))
        else:
            msg = "no motion windows to pair"
        items.append(("timing", t_sev, msg))
    if element is not None and ((a.mode == "device" and a.curves_only) or (a.mode == "style" and not a.same_text)):
        element["verdict_f1"] = "n/a"
        if a.mode == "device":
            element["verdict_colour"] = "n/a"
            de_sev = None
        e_sev = None
    if c_sev is not None and (a.mode == "device" or not box or e_sev is None):
        crv = [(kk, c["progress_err_ms"]) for kk, c in curves.items() if isinstance(c, dict) and c.get("progress_err_ms")]
        kk, pe = max(crv, key=lambda x: max(abs(v) for v in x[1].values()))
        q_ = max(pe, key=lambda z: abs(pe[z]))
        items.append(("motion curves", c_sev, f"the element's {kk} curve reaches {q_[1:]} % of its change "
                      f"{abs(pe[q_]):.0f} ms {'late' if pe[q_] > 0 else 'early'} (10/50/90 %: "
                      + " / ".join(f"{v:+.0f}" for v in pe.values()) + " ms)"))
    if st_sev is not None:
        bad3 = sorted(style["rows"], key=lambda r_: -r_["severity"])[:3]
        items.append(("style", st_sev, "; ".join(f"{r_['metric']} ref {r_['reference']} vs build {r_['build']} "
                                                 f"({r_['status']}, {r_['hint']})" for r_ in bad3)))
    if follow and follow.get("warnings"):
        items.append(("box", 1.5, follow["warnings"][0]))
    if e_sev is not None:
        if abs(element["recall"] - element["precision"]) < 0.05:
            side = "the ink is in other places (another font, size or layout: compare the letters in worst.jpg)"
        elif element["recall"] < element["precision"]:
            side = "the build lacks ink the reference has (thinner / smaller text or a missing mark)"
        else:
            side = "the build has extra ink (bolder / bigger text or an extra mark)"
        items.append(("element ink", e_sev, f"ink F1 {element['f1']:.2f} (P {element['precision']:.2f} / R {element['recall']:.2f}): {side}"
                      + (f"; it also sits {dx:+d},{dy:+d} px off" if (dx, dy) != (0, 0) else "")))
    if de_sev is not None:
        items.append(("element colour", de_sev,
                      f"colour: ink {element['ink_hex']['ref']} vs {element['ink_hex']['build']} (dE {element['delta_e_ink']}), "
                      f"background {element['background_hex']['ref']} vs {element['background_hex']['build']} (dE {element['delta_e_background']})"))
    if s_sev is not None and worst:
        w0 = worst[0]
        items.append(("look", s_sev, f"worst-cell SSIM p5 {p5:.2f}: worst area row {w0['worst_cell_rc'][0]} col "
                                     f"{w0['worst_cell_rc'][1]} at ref {w0['ref_t']:.2f}s (worst.jpg #1)"))
    items.sort(key=lambda x: -x[1])
    # a look gap during a mistimed move is a symptom of the timing: fix the timing first
    if t_sev and t_sev > 1 and worst and items and items[0][0] == "look":
        f0 = worst[0]["frame"]
        if any(w["start"] - 3 <= f0 <= w["end"] + 3 for w in rw + bw):
            ti = next(it for it in items if it[0] == "timing")
            items.remove(ti)
            items.insert(0, (ti[0], ti[1], ti[2] + f" (the worst look moment, {worst[0]['ref_t']:.2f}s, is inside this move)"))
    overall = "NOT SCORED" if not_scored and not items else "PASS"
    for _, sv, _ in items:
        v = verdict(sv)
        if v == "OFF" or (v == "CLOSE" and overall in ("PASS", "NOT SCORED")):
            overall = v
    if items and items[0][1] > 1:
        fix = f"{items[0][0]}: {items[0][2]}"
    elif items and items[0][1] < 0.05:
        fix = "nothing: every score is at (or within noise of) a perfect match"
    elif items:
        fix = f"nothing over the bars; the largest remaining gap is {items[0][0]}: {items[0][2]}"
    else:
        fix = not_scored or "nothing measured"

    for p in per:
        p.pop("cells", None)
        p.pop("_bld_ink0", None)
    report = {"tool": "match_diff", "scene_sha1": scene_sha1(a.build, a.scene), "reference": {"path": str(a.ref), "from": a.ref_from, "to": a.ref_to,
                                                  "fps": round(fpsf, 3), "size": [pr["w"], pr["h"]]},
              "build": {"path": str(a.build), "from": a.build_from, "fps_source": round(float(pb["fps"]), 3),
                        "size": [pb["w"], pb["h"]]},
              "work_size": [W, H], "frames_compared": len(per), "alignment": align, "timing": timing, "look": look,
              "element": element, "worst_moments": worst, "mode": a.mode, "curves": curves, "style": style,
              "follow": follow,
              "bars": {"timing_ms": a.bar_timing_ms, "ink_f1": a.bar_f1, "worst_cell_p5_ssim": a.bar_ssim, "delta_e": a.bar_de},
              "verdicts": {**({"timing": "n/a"} if not_scored else {}), **{name: verdict(sv) for name, sv, _ in items}}, "overall": overall, "fix_first": fix,
              "issues": [{"what": nm, "severity": round(sv, 2), "verdict": verdict(sv), "detail": m} for nm, sv, m in items],
              "per_frame": per}
    (out / "diff.json").write_text(json.dumps(report, indent=1), encoding="utf-8")

    # ---- readable report
    print(f"\n{len(per)} frame pairs at {W}x{H}, {fpsf:.3f} fps")
    if abs(float(pb["fps"]) - fpsf) > 0.01:
        print(f"note: the build is {float(pb['fps']):.3f} fps, resampled to {fpsf:.3f}: repeated / dropped frames lower "
              f"SSIM during motion - render the build at the reference fps")
    print(f"alignment ({mode}): {k:+d} frames = {k * ms:+.0f} ms ({align['meaning']})"
          + (f", correlation {corr:.2f}" if corr is not None else ""))
    print(f"look: mean SSIM {look['mean_ssim']}, worst-cell p5 {look['worst_cell_p5']} (bar {a.bar_ssim}) -> {look['verdict']}")
    if timing.get("build_shorter_s"):
        print(f"note: the build ends {timing['build_shorter_s']:.2f} s before the reference window does: compare the same stretch (--ref-to), or render the whole device")
    if other_words:
        print(not_scored or "timing from word to word: arrives {} ms, done {} ms against the reference (bar {:.0f}) -> {}".format(
            *("-" if v is None else f"{v:+.0f}" for v in by_word.values()), WORD_BAR, timing["verdict"]))
    elif rw or bw:
        print(f"timing ({src} activity): {len(rw)} ref / {len(bw)} build motion windows, "
              f"max error {max_err if max_err is not None else '-'} ms (bar {a.bar_timing_ms:.0f}) -> {timing['verdict']}")
        for p_, r_ in (zip(pairs, resid) if timing["verdict"] != "n/a" or a.mode != "style" else []):
            fm = lambda d: " / ".join(f"{d[f'{m}_err_ms']:+.0f}" + ("" if m in d["scored"] else "*") for m in ("start", "peak", "mid", "end"))
            print(f"  window {p_['window']} @ {p_['ref_start_s']:.2f}s: start / peak / mid / end {fm(p_)} ms"
                  f"  (after offset: {fm(r_)})")
        if any(len(p_["scored"]) < 4 for p_ in pairs):
            print("  * not scored (flat top has no stable peak, or the move runs past the window edge)")
        if peak_ratio and not 0.5 <= peak_ratio <= 2:
            print(f"  note: the build's peak activity is {peak_ratio:.2f}x the reference's - it moves "
                  f"{'less' if peak_ratio < 1 else 'more'} (contrast, size or travel distance)")
    else:
        print("timing: no motion windows in either (static moment)")
    if element:
        print(f"element ink: F1 {element['f1']} (P {element['precision']} / R {element['recall']}, bar {a.bar_f1}) "
              f"shift {dx:+d},{dy:+d} px -> {element['verdict_f1']}")
        print(f"element colour: dE ink {element['delta_e_ink']}, background {element['delta_e_background']} "
              f"(bar {a.bar_de}) -> {element['verdict_colour']}")
    if curves:
        for kk, c in curves.items():
            if isinstance(c, dict) and c.get("progress_err_ms"):
                print(f"curve {kk}: 10/50/90 % reached " + " / ".join(f"{v:+.0f}" for v in c["progress_err_ms"].values())
                      + f" ms (build - ref), rmse {c.get('rmse_of_ref_range')} of the ref range")
    if style:
        print("style (distributions, ref vs build):")
        for r_ in sorted(style["rows"], key=lambda r_: -r_["severity"]):
            print(f"  {r_['metric']:38} {r_['reference']!s:>9} {r_['build']!s:>9}  {r_['status']}")
    if follow:
        print(f"element tracking: found in {follow['found_share']['ref'] * 100:.0f} % of ref / "
              f"{follow['found_share']['build'] * 100:.0f} % of build frames"
              + (f", build sits {follow['build_minus_ref_px']} px from ref" if follow.get("build_minus_ref_px") else "")
              + (" (box follows it)" if a.follow else ""))
        for w_ in follow.get("warnings", []):
            print("WARNING: " + w_)
    print("worst moments: " + ", ".join(f"#{w_['rank']} {w_['ref_t']:.2f}s ({w_['worst_cell']:.2f})" for w_ in worst))
    print(f"OVERALL {overall}  -> {out / 'diff.json'}, worst.jpg, activity.png" + ("" if a.no_video else ", side_by_side.mp4"))
    print(f"FIX FIRST: {fix}")
    if not a.no_pack_frames:
        wrote = pack_frames(out, a.ref, a.ref_from, a.ref_to)
        if wrote:
            print("reference frames for the pack's checks: " + ", ".join(wrote))


if __name__ == "__main__":
    main()
