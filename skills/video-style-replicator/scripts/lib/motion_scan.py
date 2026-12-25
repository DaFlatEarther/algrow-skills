#!/usr/bin/env python3
"""
qa_gate.py motion-scan - smoothness of camera moves and footage motion in a RENDERED film (editing-qa.md row 11).

    python qa_gate.py motion-scan FINAL.mp4 [--timeline TIMELINE.json] [--from S --to S] [--out DIR] [--sheets]

Per shot (the timeline's shots, or shot changes found here), between every pair of consecutive frames (480 px wide,
grey) the dominant motion is measured as a similarity transform (scale, shift): Shi-Tomasi corners tracked with
Lucas-Kanade, then RANSAC, so the content's own moving parts (people, cars, a game character) are outvoted by the
background. Each channel (zoom, x, y) is judged on its own, because a smooth CSS move on top of a stuttering source
leaves the stutter in one channel only (a 24 fps zoom under a 30 fps pan: every 5th frame the zoom stops while the
pan goes on). Flags:

  judder      a moving channel (steady direction, zoom >= 0.06 %/frame or shift >= 0.6 px/frame at 1080p) that
              stops on >= 4 frames in a REGULAR pattern (period 2 = a move on twos; 4-6 = a 24/25 fps source or a
              conform by duplication). Holds are counted relative to the neighbouring frames, so slow eases do
              not count. Blocker on footage shots with a timeline.
  stepped     the same channel holds on >= 35 % of its frames without a period (a quantised / whole-pixel move,
              a low-fps re-upload). Blocker on footage shots with a timeline.
  hitch       1 frame where the whole picture stops (no motion, no pixel change) inside a steady move, >= 2 in
              a shot (a dropped / repeated frame). Blocker with a timeline.
  frozen_end  the content stops for good >= 0.3 s before the cut while the camera move goes on: frame i-6, moved onto
              frame i by the measured move, matches it as well as the next frame does (live content drifts away
              over 6 frames, a frozen picture does not), after >= 0.5 s where it did not (residual >= 3, and the
              tail <= 0.45x of it). A clip that ran out under a push: the pixel freeze checks cannot see it.
              Blocker on footage shots with a timeline.
  creep_jitter a SLOW push or pan (0.01-0.15 %/frame, 0.05-0.8 px/frame) held >= 1 s that steps unevenly: viewers
              see it stop and go. Blocker with a timeline.
  speed_step  the speed of a channel jumps >= 2.5x (and >= 1.2 px/frame) between two steady stretches of >= 8
              frames each, mid-shot (two tweens joined without easing). Look only: a game camera can do it.

Shots shorter than 1 s, pairs with few tracked corners (flat cards, black) and the first / last 2 frames of each shot
are not judged. Without a timeline every stretch between shot changes is judged and the rows are "look".
The flagged stretches go to DIR/motion_scan.json with the per-frame curves of the flagged shots; --sheets also
writes a strip of 10 consecutive frames at full resolution per flag (look at it before calling a flag real).

Tested (see references/editing-qa.md, row 11): a source zoom at 24 fps inside a 30 fps film, under a smooth CSS
move, was found (scale channel held every 5th frame); on clean footage shots of a finished film no flag.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 480, 270
K = 1920 / W                                   # px at 480 -> px at 1080p
try:                              # the shared CPU priority (priority.py: below normal by default, unthrottled)
    from priority import flags as _prio_flags
    BELOW_NORMAL = _prio_flags()
except ImportError:
    BELOW_NORMAL = 0x00004000

MOVE_SHIFT = 0.6       # px/frame at 1080p: a channel moves
MOVE_ZOOM = 0.0006     # scale step per frame (0.06 %): a channel zooms (0.29 px at the frame edge)
HOLD = 0.3             # a frame holds when its step is < 0.3 x the median of its 6 neighbours
MIN_HOLDS = 4


def _popen(cmd):
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            creationflags=BELOW_NORMAL if os.name == "nt" else 0)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    n, d = j["streams"][0]["r_frame_rate"].split("/")
    return float(n) / float(d), float(j["format"]["duration"])


def frames(path, t0=None, t1=None):
    ss = ["-ss", f"{t0:.3f}"] if t0 else []
    tt = ["-t", f"{t1 - (t0 or 0):.3f}"] if t1 else []
    p = _popen(["ffmpeg", "-nostdin", "-v", "error"] + ss + ["-i", str(path)] + tt +
               ["-an", "-vf", f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"])
    n = W * H
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(H, W)
    p.wait()


CORNERS = np.float32([[0, 0], [W, 0], [0, H], [W, H]])
INNER = (slice(int(0.1 * H), int(0.9 * H)), slice(int(0.1 * W), int(0.9 * W)))


def pair_motion(a, b):
    """dominant similarity a -> b: (scale step, dx, dy at 1080p, inliers, mean corner displacement px at 1080p,
    residual, content speed px at 1080p)"""
    pts = cv2.goodFeaturesToTrack(a, 300, 0.01, 8, blockSize=5)
    if pts is None or len(pts) < 15:
        return None
    q, st, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(21, 21), maxLevel=3,
                                        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03))
    ok = st.ravel() == 1
    if ok.sum() < 15:
        return None
    M, inl = cv2.estimateAffinePartial2D(pts[ok], q[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0,
                                         maxIters=500, confidence=0.99)
    if M is None or inl is None or int(inl.sum()) < 12 or inl.sum() < 0.35 * ok.sum():
        return None
    s = math.hypot(M[0, 0], M[1, 0])
    # the shift of the frame centre (so a zoom about another point does not read as a pan)
    c = np.float32([W / 2, H / 2])
    d = c @ M[:, :2].T + M[:, 2] - c
    corner = float(np.linalg.norm(CORNERS @ M[:, :2].T + M[:, 2] - CORNERS, axis=1).mean()) * K
    # what is left once the camera move is taken out: the content's own motion (0 = a frozen picture under a move)
    wa = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    m = INNER
    resid = float(np.abs(wa[m].astype(np.float32) - b[m].astype(np.float32)).mean())
    # the speed a viewer follows: the fitted move at the tracked (textured) points, median, 1080p px. Corners
    # overstate a zoom whose subject sits near the centre; a whole-frame translation misses a zoom and a small
    # moving picture inside a dark frame
    P = pts[ok].reshape(-1, 2)[inl.ravel() == 1]
    content = float(np.median(np.linalg.norm(P @ M[:, :2].T + M[:, 2] - P, axis=1))) * K
    return s - 1.0, float(d[0]) * K, float(d[1]) * K, int(inl.sum()), corner, resid, content


def detect_cuts(smalls):
    def ncc(x, y):
        x = x - x.mean(); y = y - y.mean()
        return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum() + 1e-6))
    md = [0.0] + [float(np.abs(smalls[k] - smalls[k - 1]).mean()) for k in range(1, len(smalls))]
    return [k for k in range(1, len(smalls)) if md[k] > 22 and ncc(smalls[k], smalls[k - 1]) < 0.5], md


def local_med(v, r=3):
    pad = np.pad(np.abs(v), r, mode="edge")
    return np.array([np.median(np.r_[pad[i:i + r], pad[i + r + 1:i + 2 * r + 1]]) for i in range(len(v))])


def period_of(idx, n):
    best, per = 0.0, None
    if len(idx) < MIN_HOLDS:
        return None
    for p in (2, 3, 4, 5, 6):
        conc = np.bincount(np.asarray(idx) % p, minlength=p).max() / len(idx)
        if conc >= 0.7 and len(idx) >= 0.55 * n / p and conc > best:
            best, per = conc, p
    return per


def judge_channel(v, thr, fps):
    """v: per-frame steps of one channel (NaN where unmeasured). Returns a dict of findings or None."""
    ok = ~np.isnan(v)
    if ok.sum() < max(12, 0.7 * len(v)):
        return None
    x = np.where(ok, v, 0.0)
    med = float(np.median(x[ok]))
    if abs(med) < thr:
        return None
    same = float(np.mean(np.sign(x[ok]) == np.sign(med)))
    lm = local_med(x)
    live = ok & (lm >= thr)
    if live.sum() < 12 or same < 0.75:
        return None
    hold = live & (np.abs(x) < HOLD * lm)
    idx = np.nonzero(hold)[0]
    share = len(idx) / max(1, int(live.sum()))
    per = period_of(idx, int(live.sum()))
    out = {"median_step": round(med, 5 if thr < 0.01 else 2), "holds": int(len(idx)), "hold_share": round(share, 3),
           "period": per, "hold_frames": [int(i) for i in idx[:40]]}
    if per and len(idx) >= MIN_HOLDS:
        out["kind"] = "on twos" if per == 2 else "judder"
    elif share >= 0.35 and len(idx) >= 6:
        out["kind"] = "stepped"
    return out


def speed_steps(sp, fps, run=8):
    """a jump of the speed between two steady stretches (CV < 0.3), mid-shot"""
    hits = []
    n = len(sp)
    k = run
    while k < n - run:
        a, b = sp[k - run:k], sp[k:k + run]
        if np.isnan(a).any() or np.isnan(b).any():
            k += 1
            continue
        ma, mb = float(a.mean()), float(b.mean())
        lo, hi = min(ma, mb), max(ma, mb)
        steady = a.std() < 0.3 * max(ma, 1e-6) and b.std() < 0.3 * max(mb, 1e-6)
        if steady and lo >= MOVE_SHIFT and hi >= 2.5 * lo and hi - lo >= 1.2:
            hits.append({"frame": k, "before_px": round(ma, 2), "after_px": round(mb, 2)})
            k += run
        else:
            k += 1
    return hits


def frozen_end(fr, res, lo, hi, fps, gap=6):
    k0 = max(lo + gap, hi - int(4 * fps))
    idx = list(range(k0, hi, 2))
    if len(idx) < 12:
        return []
    r6 = np.full(len(idx), np.nan)
    for n_, i in enumerate(idx):
        r = pair_motion(fr[i - gap], fr[i])
        if r:
            r6[n_] = r[5]
    j = len(idx)
    floor = float(np.nanmedian(res[lo:hi])) if np.isfinite(res[lo:hi]).any() else 1.0
    def r1(i):                                     # the 1-frame residual around frame i: the resampling floor
        w = res[i - gap + 1:i + 1]
        return float(np.nanmedian(w)) if np.isfinite(w).any() else floor
    while j > 0 and np.isfinite(r6[j - 1]) and r6[j - 1] <= 1.6 * max(r1(idx[j - 1]), 0.5):
        j -= 1
    tail_frames = (len(idx) - j) * 2
    before = r6[max(0, j - int(fps / 2)):j]
    before = before[np.isfinite(before)]
    if tail_frames < max(9, int(0.3 * fps)) or len(before) < 6:
        return []
    mb, mt = float(np.median(before)), float(np.nanmedian(r6[j:]))
    if mb < 3.0 or mt > 0.45 * mb:
        return []
    return [{"kind": "frozen_end", "channel": "content", "frame": idx[j], "holds": tail_frames, "hold_frames": [idx[j]],
             "moving_before": round(mb, 2), "frozen_resid": round(mt, 2)}]


JIT = 0.15   # median distance to its 7-frame median curve / median step: the stutter viewers saw 0.18, clean moves 0.00-0.11


def creep(z, x, y, lo, fps):
    """creep_jitter: a SLOW push / pan (zoom 0.01-0.15 %/frame, shift 0.05-0.8 px/frame) that runs >= 1 s in one
    direction but steps unevenly frame to frame (text and thin lines snapping to the pixel grid, a sub-pixel transform):
    on screen it stops and goes. Measured on a stutter viewers saw: zoom 0.02-0.10 %/frame jumping x2 from frame to
    frame (distance to its own 7-frame median curve: 0.25-0.35 of the step); a clean push stays under 0.06."""
    out = []
    for name, v, a, b in (("zoom", z, 0.0001, 0.0015), ("x", x, 0.05, 0.8), ("y", y, 0.05, 0.8)):
        v = np.asarray(v, float)
        ok = np.isfinite(v)
        if ok.sum() < fps:
            continue
        w = v[ok]
        sgn = np.sign(np.median(w))
        mag = np.abs(w)
        run = (np.sign(w) == sgn) & (mag >= a) & (mag <= b)
        if sgn == 0 or run.mean() < 0.7 or len(w) < fps:
            continue
        med = float(np.median(mag))
        smooth = np.array([np.median(w[max(0, i - 3):i + 4]) for i in range(len(w))])   # the intended curve
        jit = float(np.median(np.abs(w - smooth))) / max(med, 1e-9)
        if med < a or med > b or jit < JIT:
            continue
        idx = np.where(ok)[0]
        out.append({"kind": "creep_jitter", "channel": name, "frame": int(idx[0]) + lo,
                    "median_step": round(med * (100 if name == "zoom" else 1), 3),
                    "unit": "%/frame" if name == "zoom" else "px/frame", "jitter": round(jit, 2)})
    return out


def analyse_shot(fr, md_px, fps):
    """fr: grey frames of one shot. Returns (records per frame, findings)"""
    n = len(fr)
    z = np.full(n, np.nan); x = np.full(n, np.nan); y = np.full(n, np.nan); sp = np.full(n, np.nan)
    inl = np.zeros(n, int)
    res = np.full(n, np.nan)
    cs = np.full(n, np.nan)
    for i in range(1, n):
        r = pair_motion(fr[i - 1], fr[i])
        if r:
            z[i], x[i], y[i], inl[i], sp[i], res[i], cs[i] = r
    lo, hi = 2, n - 2                                    # off the cut frames and the builder's overlap
    find = []
    for name, v, thr in (("zoom", z, MOVE_ZOOM), ("x", x, MOVE_SHIFT), ("y", y, MOVE_SHIFT)):
        r = judge_channel(v[lo:hi], thr, fps)
        if r and r.get("kind"):
            r["hold_frames"] = [h + lo for h in r["hold_frames"]]
            find.append(dict(r, channel=name))
    # hitches: the whole picture stops for one frame inside a steady move
    sp_l = local_med(np.nan_to_num(sp))
    md_l = local_med(np.asarray(md_px))
    hitches = [i for i in range(lo + 1, hi - 1)
               if sp_l[i] >= 1.0 and not np.isnan(sp[i]) and sp[i] < 0.2 * sp_l[i] and md_px[i] < 0.2 * max(md_l[i], 1e-6)]
    if len(hitches) >= 2:
        find.append({"kind": "hitch", "channel": "all", "holds": len(hitches), "hold_frames": hitches[:40]})
    # frozen_end: the content stops for good before the cut (the clip ran out) while the camera move goes on, so the
    # pixel-based freeze checks miss it. Measured over 6 frames (frame i-6 moved onto frame i by the measured move):
    # live content keeps drifting away (the residual grows with the gap), a frozen picture does not (it stays at the
    # resampling floor). On a test clip: 5-6.5 while the crowd walked, 1.7-1.9 once the clip froze under a push.
    find += frozen_end(fr, res, lo, hi, fps)
    find += creep(z[lo:hi], x[lo:hi], y[lo:hi], lo, fps)
    steps = speed_steps(sp[lo:hi], fps)
    for s in steps:
        find.append({"kind": "speed_step", "channel": "speed", "frame": s["frame"] + lo,
                     "before_px": s["before_px"], "after_px": s["after_px"]})
    # how fast the picture moves on the frames that do move (1080p px a frame, the fitted move at the tracked points):
    # a held frame is only visible in a move a viewer can follow
    # whose hold is it? On a repeated SOURCE frame (24/25 fps footage in the 30 fps film) the content does not change:
    # once our camera move is taken out, the residual drops to the resampling floor. When OUR move steps (a CSS /
    # camera transform updating on twos or in steps) the footage keeps playing under the held transform: the residual
    # stays at its moving level. Source cadence is never a defect (viewers did not see it at 0.2-11 px a frame).
    for f in find:
        held = set(f.get("hold_frames") or [])
        mv = [cs[i] for i in range(lo, hi) if i not in held and np.isfinite(cs[i])]
        f["speed_px"] = round(float(np.median(mv)), 2) if mv else 0.0
        if f["kind"] in ("judder", "on twos", "stepped", "hitch") and held:
            rh = [res[i] for i in held if np.isfinite(res[i])]
            rm = [res[i] for i in range(lo, hi) if i not in held and np.isfinite(res[i])]
            ratio = float(np.median(rh)) / max(float(np.median(rm)), 1e-6) if rh and rm else 0.0
            f["resid_ratio"] = round(ratio, 2)
            # a 4-6 frame period is a 24/25 fps source in 30 even when the conform blended the frames (the content
            # changes on the hold, so the residual does not drop): our renderer draws every frame, its own steps
            # come on twos or irregularly
            src = ratio < SOURCE_RATIO or f.get("period") in (4, 5, 6)
            f["cause"] = "source frames repeat" if src else "our move steps"
    rec = {"zoom": z, "x": x, "y": y, "speed": sp, "inliers": inl, "resid": res}
    return rec, find


def strip(video, t, out_png, n=10):
    """n consecutive frames at full resolution, centre crop 960x540, for the by-eye check"""
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{max(0, t):.3f}", "-i", str(video),
                    "-vf", f"crop=960:540:(iw-960)/2:(ih-540)/2,scale=480:-2,tile={n // 2}x2", "-frames:v", "1",
                    str(out_png)], creationflags=BELOW_NORMAL if os.name == "nt" else 0)


def load_shots(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    items = d if isinstance(d, list) else next((d[k] for k in ("shots", "scenes", "clips") if isinstance(d.get(k), list)), [])
    out = []
    for s in items:
        if isinstance(s, dict) and "start" in s:
            a = float(s["start"])
            b = float(s["end"]) if "end" in s else a + float(s.get("dur", 0))
            out.append({"id": s.get("id"), "start": a, "end": b, "footage": bool(s.get("src")),
                        "move": s.get("move")})
    return sorted(out, key=lambda s: s["start"])


def scan(video, timeline=None, t0=0.0, t1=None, out=None, sheets=False):
    fps, dur = probe(video)
    shots = load_shots(timeline) if timeline else None
    fr, smalls = [], []
    for f in frames(video, t0 or None, t1):
        fr.append(f)
        smalls.append(cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32))
    N = len(fr)
    cuts, md = detect_cuts(smalls)
    md_px = np.asarray(md)
    if shots:
        spans = [(max(0, int(round((s["start"] - t0) * fps))), min(N, int(round((s["end"] - t0) * fps))), s)
                 for s in shots if s["end"] > t0 and (t1 is None or s["start"] < t1)]
    else:
        b = [0] + cuts + [N]
        spans = [(p, q, None) for p, q in zip(b, b[1:])]
    hits, curves = [], {}
    for a, b, s in spans:
        if b - a < max(12, int(fps)):
            continue
        # a timeline shot may contain a montage / planned cut: judge each continuous part
        inner = [c for c in cuts if a < c < b - 1]
        for p, q in zip([a] + inner, inner + [b]):
            if q - p < max(12, int(fps)):
                continue
            rec, find = analyse_shot(fr[p:q], md_px[p:q], fps)
            for f in find:
                fr_i = f.get("hold_frames", [f.get("frame", 0)])
                first = (fr_i[0] if fr_i else 0) + p
                h = {"t": round(t0 + first / fps, 2), "shot_start": round(t0 + p / fps, 2),
                     "shot_end": round(t0 + q / fps, 2), "shot": s.get("id") if s else None,
                     "footage": s["footage"] if s else None, **{k: v for k, v in f.items() if k != "hold_frames"},
                     "hold_times": [round(t0 + (p + i) / fps, 3) for i in f.get("hold_frames", [])][:12]}
                hits.append(h)
                key = f"{h['shot_start']:.2f}"
                if key not in curves:
                    curves[key] = {k: [None if (isinstance(v, float) and math.isnan(v)) else round(float(v), 5)
                                       for v in rec[k]] for k in ("zoom", "x", "y", "speed", "resid")}
    if out:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        if sheets:
            for i, h in enumerate(hits[:40]):
                strip(video, h["t"] - 4 / fps, out / f"motion_{i:02d}_{h['t']:.2f}.png")
        (out / "motion_scan.json").write_text(json.dumps({"video": str(video), "fps": fps, "from": t0, "frames": N,
                                                          "timeline": bool(shots), "hits": hits, "curves": curves},
                                                         indent=1), encoding="utf-8")
    return hits, bool(shots)


SOURCE_RATIO = 0.5  # residual on the held frames / on the moving frames: below = the source repeated a frame


def gate_rows(hits, with_timeline):
    """qa_gate rows: our own stepped / on-twos / judder transform and frozen_end (blockers on footage shots with a
    timeline), speed_step (look). Holds from the source's frame rate (cause "source frames repeat") are never a
    defect: kept in a hidden row (JSON only), not in the table."""
    rows = []
    cadence = [h for h in hits if h.get("cause") == "source frames repeat"]
    hits = [h for h in hits if h not in cadence]
    blk, seen = [], {}
    for h in hits:                                   # one hit per shot: the channels and kinds it showed are listed
        if h["kind"] not in ("judder", "on twos", "stepped", "hitch", "frozen_end"):
            continue
        key = (h["shot_start"], h["shot_end"], h["kind"] == "frozen_end")
        if key in seen:
            seen[key].setdefault("also", []).append(f'{h["kind"]} {h["channel"]}')
            continue
        seen[key] = h = dict(h)
        blk.append(h)
    real = [h for h in blk if with_timeline and h.get("footage") is not False]
    rows.append(dict(check="move_judder", gate="11", source="motion_scan", count=len(real) if with_timeline else len(blk),
                     blocker=with_timeline, hits=real if with_timeline else blk,
                     note=None if with_timeline else "no timeline: every stretch between shot changes (look only)"))
    other = [h for h in blk if h not in real] if with_timeline else []
    if other:
        rows.append(dict(check="move_judder_card", gate="11", source="motion_scan", count=len(other), blocker=False,
                         hits=other, note="on graphics / cards (no src): look"))
    minor = [h for h in real if h["kind"] == "hitch" and h.get("holds", 0) < 3 and not h.get("also")]
    if minor:                                        # 1-2 single dropped / doubled frames in fast handheld: look
        real = [h for h in real if h not in minor]
        rows[0].update(count=len(real), hits=real)
        rows.append(dict(check="move_hitch_minor", gate="11", source="motion_scan", count=len(minor), blocker=False,
                         hits=minor, note="1-2 isolated held frames in a shot: look"))
    if cadence:
        rows.append(dict(check="source_cadence", gate="11", source="motion_scan", count=len(cadence), blocker=False,
                         hidden=True, hits=cadence, note="the source's own frame rate (repeated source frames): "
                                                         "not a defect, JSON detail only"))
    cj = [h for h in hits if h["kind"] == "creep_jitter"]
    # footage moves by itself (a hand, a game, a page that somebody scrolls): what stops and goes there is the source's. By eye 11 of 11 false,
    # and a channel's own videos show it too. Our own slow moves are on cards, pictures and pages
    # A drift of a few pixels a second (under .15 px a frame) is smaller than what the measure can tell apart: look as well
    run = [h for h in cj if h.get("footage") or h.get("speed_px", 9) < .15] if with_timeline else []
    cj = [h for h in cj if h not in run]
    if run:
        rows.append(dict(check="creep_jitter_soft", gate="11", source="motion_scan", count=len(run), blocker=False, hits=run,
                         note="a slow move that stops and goes inside running footage (most likely the source's own), or a drift too slow to see: look"))
    rows.append(dict(check="creep_jitter", gate="11", source="motion_scan", count=len(cj), blocker=with_timeline and bool(cj),
                     hits=cj, note="slow push / pan that stops and goes (sub-pixel steps, text snapping): make it a real "
                                   "move (log-space zoom, references/camera-moves.md), hold still, or move a rasterised layer"))
    st = [h for h in hits if h["kind"] == "speed_step"]
    rows.append(dict(check="speed_step", gate="11", source="motion_scan", count=len(st), blocker=False, hits=st))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--timeline")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--out")
    ap.add_argument("--sheets", action="store_true")
    a = ap.parse_args()
    hits, tl = scan(a.video, a.timeline, a.t0, a.t1, a.out, a.sheets)
    for h in hits:
        extra = f"period {h.get('period')} holds {h.get('holds')} ({h.get('hold_share')})" if h["kind"] != "speed_step" \
            else f"{h['before_px']} -> {h['after_px']} px/frame"
        print(f"{h['t']:8.2f} s  {h['kind']:10s} {h['channel']:5s} shot {h['shot_start']}-{h['shot_end']}  {extra}")
    print(json.dumps({"hits": len(hits), "timeline": tl}))


if __name__ == "__main__":
    main()
