#!/usr/bin/env python3
"""
Style statistics of a set of frames, and a comparison of two sets, for builds whose CONTENT differs from the
reference (an original story in the same style): pixel-by-pixel scores (SSIM, ink F1) mean nothing there, the
distributions do.

    python compare.py stats REF_VIDEO|REF_DIR  BUILD_VIDEO|BUILD_DIR  [--ref-from S --ref-to S] [--build-from S --build-to S]
                          [--fps 2] [--json OUT.json]

As a module: frame_stats(bgr), pooled(stats_list), text_stats(bgr), motion_stats(activity, fps),
compare(ref_summary, build_summary) -> rows.

Per frame (at 480 px wide, the same definitions as analyze.py): brightness (HSV V mean), saturation (HSV S mean),
contrast (V std), warmth (b* mean), edge density (Canny 80/160), plus
  grain     std of the fine detail (frame - 3x3 median) in flat areas, 0..255 levels
  vignette  1 - mean brightness of the outer ring / of the centre (0 = none, 0.3 = corners 30 % darker)
  lab hist  8x8x8 Lab histogram (for a histogram distance) and pooled pixels for a 6-colour palette
Text (from measure_text.detect_text, pixels only): share of frames with text, lines per frame, median line core
height (% of the frame height), median centre x / y of the text lines, median line width.
Motion (from an activity curve: mean |frame - previous frame|): mean, p90, moving share, hard cuts (spikes),
shot length median.

Comparison: each metric with a tolerance -> PASS / CLOSE (<= 2x) / OFF, plus colour histogram distance
(Hellinger, 0 = same, 1 = disjoint) and palette distance (mean dE76 from each colour of one palette to the
nearest of the other, weighted by share, both ways).
Needs numpy, opencv-python (and ffmpeg for videos).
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


def r3(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 4)


# ---------------------------------------------------------------- per frame
def frame_stats(bgr, with_text=True):
    small = cv2.resize(bgr, (480, max(2, int(bgr.shape[0] * 480 / bgr.shape[1]))), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    v = hsv[..., 2].astype(np.float32) / 255
    rec = {"brightness": float(v.mean()), "saturation": float(hsv[..., 1].mean() / 255),
           "contrast": float(v.std()), "warmth": float((lab[..., 2].astype(np.float32).mean() - 128) / 128),
           "edge_density": float((cv2.Canny(gray, 80, 160) > 0).mean())}
    # grain: fine detail in flat areas (where the 5x5 gradient is low)
    g = gray.astype(np.float32)
    fine = g - cv2.medianBlur(gray, 3).astype(np.float32)
    grad = cv2.GaussianBlur(np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (5, 5), 0), cv2.CV_32F)), (5, 5), 0)
    flat = grad < np.percentile(grad, 40)
    rec["grain"] = float(fine[flat].std()) if flat.sum() > 100 else None
    # vignette: outer ring vs centre (ellipse coordinates)
    h, w = gray.shape
    yy, xx = np.mgrid[0:h, 0:w]
    rr = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    c, o = v[rr < 0.45], v[rr > 1.05]
    rec["vignette"] = float(1 - o.mean() / c.mean()) if c.mean() > 0.02 and len(o) else None
    hist = cv2.calcHist([lab], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256]).ravel()
    rec["_hist"] = hist / max(1.0, hist.sum())
    rec["_pix"] = small.reshape(-1, 3)[::97]
    if with_text:
        rec.update(text_stats(bgr))
    return rec


def text_stats(bgr):
    """Text lines on one frame (pixels only)."""
    try:
        from measure_text import detect_text
    except Exception:
        return {}
    H, W = bgr.shape[:2]
    sc = min(1.0, 1280 / max(W, H))
    small = cv2.resize(bgr, (int(W * sc), int(H * sc)), interpolation=cv2.INTER_AREA) if sc < 1 else bgr
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    fh, fw = g.shape
    _, lines, _ = detect_text(g, fh, 40)
    lines = [l for l in lines if l[4] >= 3]
    if not lines:
        return {"_text_lines": []}
    return {"_text_lines": [((x + w / 2) / fw, (y + h / 2) / fh, h / fh, w / fw) for (x, y, w, h, _) in lines]}


# ---------------------------------------------------------------- pooled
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


def pooled(recs):
    """Summary of a list of frame_stats records (keys starting with _ are pooled, others averaged)."""
    out = {}
    for k in ("brightness", "saturation", "contrast", "warmth", "edge_density", "grain", "vignette"):
        vals = [r[k] for r in recs if r.get(k) is not None]
        out[k] = r3(np.mean(vals)) if vals else None
        out[k + "_spread"] = r3(np.std(vals)) if len(vals) > 1 else None
    hs = [r["_hist"] for r in recs if "_hist" in r]
    out["_hist"] = (np.mean(hs, axis=0) if hs else None)
    pix = [r["_pix"] for r in recs if "_pix" in r]
    out["palette"] = palette(np.concatenate(pix)) if pix else []
    if any("_text_lines" in r for r in recs):
        tl = [r.get("_text_lines", []) for r in recs if "_text_lines" in r]
        allx = [l for ls in tl for l in ls]
        out["text"] = {"frames_with_text_share": r3(np.mean([len(ls) > 0 for ls in tl])),
                       "lines_per_frame": r3(np.mean([len(ls) for ls in tl])),
                       "line_h_pct": r3(100 * np.median([l[2] for l in allx])) if allx else None,
                       "centre_x": r3(np.median([l[0] for l in allx])) if allx else None,
                       "centre_y": r3(np.median([l[1] for l in allx])) if allx else None,
                       "line_w": r3(np.median([l[3] for l in allx])) if allx else None}
    out["frames"] = len(recs)
    return out


def motion_stats(activity, fps, kinds=None, changes=None):
    """activity: mean |frame - previous| (0..255) per frame, first value 0.
    changes: shot_changes.detect() output for the same window: the cuts come from it (preferred: the same count as
    analyze.py and camera_moves.py). kinds (older callers): {frame index: kind} from camera_moves.classify_pair. With it,
    a spike counts as a cut only when the two frames share no geometry (a cut) or jump to a new framing of the same
    picture (a reframe): lens shakes, flashes, focus pulls and whips are left out, whips are counted on their own.
    Without it (no frames to check), every big spike counts, as before."""
    a = np.asarray(activity, float)[1:]
    if len(a) < 3:
        return {}
    if changes is not None:
        # shot_changes.detect output (the one detector shared with analyze.py and camera_moves.py)
        P = changes["pace"]
        return {"activity_mean": r3(a.mean()), "activity_p90": r3(np.percentile(a, 90)),
                "moving_share": r3((a > max(0.6, 0.25 * np.percentile(a, 90))).mean()),
                "cuts": int(P["changes"]), "cuts_per_min": P["cuts_per_min"], "shot_len_median": P.get("shot_len_median"),
                "whips": int(sum(1 for c in changes["changes"] if c["kind"] in ("whip", "whip_cut"))),
                "spikes_not_cuts": int(sum(1 for c in changes["changes"] if not c["change"])),
                "pace": P, "cut_rule": P.get("rule")}
    med = float(np.median(a))
    spikes = np.nonzero((a > max(25.0, 6 * med)))[0]
    if kinds is not None:
        cuts = np.array([c for c in spikes if kinds.get(int(c) + 1, "cut") in ("cut", "reframe")], int)
        whips = sum(1 for c in spikes if kinds.get(int(c) + 1) in ("whip", "whip_cut"))
        not_cuts = len(spikes) - len(cuts) - whips
    else:
        cuts, whips, not_cuts = spikes, None, None
    bounds = [0] + [int(c) + 1 for c in cuts] + [len(a) + 1]
    shots = [(b - a_) / fps for a_, b in zip(bounds[:-1], bounds[1:]) if b > a_]
    out = {"activity_mean": r3(a.mean()), "activity_p90": r3(np.percentile(a, 90)),
           "moving_share": r3((a > max(0.6, 0.25 * np.percentile(a, 90))).mean()),
           "cuts": int(len(cuts)), "cuts_per_min": r3(len(cuts) / (len(a) / fps) * 60),
           "shot_len_median": r3(np.median(shots)) if shots else None}
    if kinds is not None:
        out["spikes_not_cuts"] = int(not_cuts)
        out["whips"] = int(whips)
        out["cut_rule"] = "hard cuts + reframes; shakes, flashes, focus pulls and whips are not cuts"
    return out


# ---------------------------------------------------------------- compare
def hellinger(p, q):
    if p is None or q is None:
        return None
    return float(math.sqrt(max(0.0, 1 - float(np.sum(np.sqrt(p * q))))))


def _hex_lab(h):
    h = h.lstrip("#")
    bgr = np.uint8([[[int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]]])
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)[0, 0]
    return lab


def palette_distance(pa, pb):
    if not pa or not pb:
        return None
    la = [(_hex_lab(c["hex"]), c["share"] or 0) for c in pa]
    lb = [(_hex_lab(c["hex"]), c["share"] or 0) for c in pb]

    def one(x, y):
        tot = sum(s for _, s in x) or 1
        return sum(s * min(float(np.linalg.norm(c - d)) for d, _ in y) for c, s in x) / tot
    return (one(la, lb) + one(lb, la)) / 2


# metric, label, tolerance (absolute), group
STYLE_METRICS = [
    ("brightness", "brightness", 0.06, "look"), ("saturation", "saturation", 0.06, "look"),
    ("contrast", "contrast", 0.04, "look"), ("warmth", "warmth", 0.04, "look"),
    ("edge_density", "detail / text density", 0.03, "look"), ("grain", "grain (levels)", 1.0, "look"),
    ("vignette", "vignette", 0.08, "look"),
    ("text.frames_with_text_share", "frames with text", 0.2, "text"),
    ("text.lines_per_frame", "text lines per frame", 0.8, "text"),
    ("text.line_h_pct", "text line height (% frame)", 1.0, "text"),
    ("text.centre_x", "text centre x", 0.08, "text"), ("text.centre_y", "text centre y", 0.08, "text"),
    ("text.line_w", "text line width", 0.12, "text"),
    ("motion.activity_mean", "motion (mean activity)", None, "motion"),
    ("motion.moving_share", "moving share", 0.15, "motion"),
    ("motion.cuts_per_min", "cuts per minute", None, "motion"),
    ("motion.shot_len_median", "median shot length (s)", None, "motion"),
]


def _get(d, dotted):
    for p in dotted.split("."):
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d if isinstance(d, (int, float)) and not isinstance(d, bool) else None


def compare(ref, bld):
    rows = []
    for key, label, tol, grp in STYLE_METRICS:
        rv, bv = _get(ref, key), _get(bld, key)
        if rv is None or bv is None:
            continue
        t = tol if tol is not None else max(0.25 * abs(rv), 0.3)
        sp = _get(ref, key + "_spread")
        if sp:
            t = max(t, sp)
        err = abs(bv - rv) / max(t, 1e-6)
        rows.append({"metric": label, "key": key, "group": grp, "reference": r3(rv), "build": r3(bv),
                     "tolerance": r3(t), "status": "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF"),
                     "severity": r3(err), "hint": "raise" if bv < rv else "lower"})
    hd = hellinger(ref.get("_hist"), bld.get("_hist"))
    if hd is not None:
        err = hd / 0.35
        rows.append({"metric": "colour histogram distance (Hellinger)", "key": "colour_hist", "group": "look",
                     "reference": 0.0, "build": r3(hd), "tolerance": 0.35,
                     "status": "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF"), "severity": r3(err),
                     "hint": "lower"})
    pdist = palette_distance(ref.get("palette"), bld.get("palette"))
    if pdist is not None:
        err = pdist / 12
        rows.append({"metric": "palette distance (dE76)", "key": "palette", "group": "look", "reference": 0.0,
                     "build": r3(pdist), "tolerance": 12, "status": "PASS" if err <= 1 else ("CLOSE" if err <= 2 else "OFF"),
                     "severity": r3(err), "hint": "lower"})
    return rows


def public(summary):
    return {k: v for k, v in summary.items() if not k.startswith("_")}


# ---------------------------------------------------------------- inputs
def video_frames(path, start, end, fps, width=960):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "json", str(path)], capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    W = width
    H = int(round(s["height"] * W / s["width"] / 2)) * 2
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if end:
        cmd += ["-t", f"{end - (start or 0):.3f}"]
    cmd += ["-an", "-vf", f"fps={fps},scale={W}:{H}", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = W * H * 3
    out = []
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n:
            break
        out.append(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
    p.wait()
    return out


def image_frames(d):
    exts = (".png", ".jpg", ".jpeg", ".webp")
    files = sorted(p for p in Path(d).iterdir() if p.suffix.lower() in exts)
    return [im for im in (cv2.imread(str(p)) for p in files) if im is not None], files


def activity(frames):
    out, prev = [0.0], None
    for f in frames:
        g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(f, (320, int(f.shape[0] * 320 / f.shape[1]))),
                                          cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.int16)
        if prev is not None:
            out.append(float(np.abs(g - prev).mean()))
        prev = g
    return out


def summarise(src, t0=None, t1=None, fps=2.0):
    p = Path(src)
    if p.is_dir():
        frames, _ = image_frames(p)
        mot = {}
    else:
        frames = video_frames(p, t0, t1, fps)
        dense = video_frames(p, t0, t1, min(30.0, max(fps, 10.0)), width=320) if (t1 or 0) - (t0 or 0) <= 120 else []
        mot = motion_stats(activity(dense), min(30.0, max(fps, 10.0))) if dense else {}
    s = pooled([frame_stats(f) for f in frames])
    if mot:
        s["motion"] = mot
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref")
    ap.add_argument("build")
    ap.add_argument("--ref-from", type=float, default=None)
    ap.add_argument("--ref-to", type=float, default=None)
    ap.add_argument("--build-from", type=float, default=None)
    ap.add_argument("--build-to", type=float, default=None)
    ap.add_argument("--fps", type=float, default=2.0, help="frames per second sampled for the look / text stats")
    ap.add_argument("--json")
    a = ap.parse_args()
    ref = summarise(a.ref, a.ref_from, a.ref_to, a.fps)
    bld = summarise(a.build, a.build_from, a.build_to, a.fps)
    rows = compare(ref, bld)
    print(f"{'metric':38} {'reference':>10} {'build':>10}  status")
    for r in sorted(rows, key=lambda r: -r["severity"]):
        print(f"{r['metric']:38} {r['reference'] if r['reference'] is not None else '-':>10} "
              f"{r['build'] if r['build'] is not None else '-':>10}  {r['status']}"
              + (f"  ({r['hint']})" if r["status"] != "PASS" else ""))
    print("palettes: ref " + " ".join(c["hex"] for c in ref.get("palette", [])) + " | build "
          + " ".join(c["hex"] for c in bld.get("palette", [])))
    if a.json:
        Path(a.json).write_text(json.dumps({"reference": public(ref), "build": public(bld), "rows": rows}, indent=1),
                                encoding="utf-8")


if __name__ == "__main__":
    main()
