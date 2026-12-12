#!/usr/bin/env python3
"""
source.py lead-in - a shot must open on its content, not on a lead-in (gate row 14).

Two guards:
  1. body_range(total, need)  where windows may come from in a library video: past its intro and before its outro.
     Videos >= 90 s: from min(25 s, 15 %) to total - max(15 s, 10 %). Shorter videos: from 3 s to total - 2 s.
     Skipped only when the intro / outro is explicitly wanted (an official logo reveal, a title the line names):
     "intro_ok": true on the library entry or "keep_intro": true on the shot.
  2. open_check(clip)  the first 0.6 s of a clip (or of a shot in a render). FLAT (centre contrast < 18: an empty
     frame, a plain wall, a fade, a logo or title still building) flags it for the reviewer (not blocked). DARK (mean
     luma < 32) and STILL (motion < 1.2) are reported alongside but never flag on their own: by eye on 297 stock and
     official clips, "still" alone was 0 of 13 real lead-ins (calm takes are fine) and "dark" alone 1 of 11; "flat"
     was 3 of 7 (an empty frame, two titles building; the misses were low-contrast landscapes): look only. Titles and rating cards on a textured picture are left to the reviewer's first-frame check.

    python source.py lead-in CLIP [CLIP ...] [--start S]            one line per clip, exit 1 when any is weak
    python source.py lead-in --range TOTAL NEED [--intro-ok]        the window range of a library video

Measured on 96 px wide grey frames at 10 fps (the size the thresholds were tuned at, in an internal b-roll tool).
"""
import argparse
import os
import subprocess
import sys

import numpy as np

DARK, FLAT, STILL, WIN = 32.0, 18.0, 1.2, 0.6
try:                              # the shared CPU priority (priority.py: below normal by default, unthrottled)
    from priority import flags as _prio_flags
    BELOW_NORMAL = _prio_flags()
except ImportError:
    BELOW_NORMAL = 0x00004000


def body_range(total, need, intro_ok=False):
    """(lo, hi) of the window START: a window [s, s+need] with lo <= s <= hi stays in the video's body"""
    if intro_ok:
        return 0.3, max(0.3, total - need - 0.3)
    if total >= 90:
        lo, tail = min(25.0, 0.15 * total), max(15.0, 0.10 * total)
    else:
        lo, tail = 3.0, 2.0
    return lo, total - need - tail


def frames(path, start=0.0, dur=WIN, fps=10, w=96):
    kw = {"creationflags": BELOW_NORMAL} if os.name == "nt" else {}
    h = 54
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, start):.3f}", "-t", f"{dur:.3f}", "-i", str(path),
                          "-an", "-vf", f"fps={fps},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, stdin=subprocess.DEVNULL, **kw).stdout
    n = len(raw) // (w * h)
    return np.frombuffer(raw[: n * w * h], np.uint8).reshape(n, h, w).astype(np.float32) if n else np.zeros((0, h, w))


def strength(luma):
    """(mean luma of frame 0, centre contrast of frame 0, mean motion over the window) of a (n, h, w) grey stack"""
    if not len(luma):
        return None
    h, w = luma.shape[1:]
    c = luma[0, int(h * 0.2):int(h * 0.8), int(w * 0.15):int(w * 0.85)]
    motion = float(np.abs(np.diff(luma, axis=0)).mean()) if len(luma) > 1 else 0.0
    return float(luma[0].mean()), float(c.std()), motion


def judge(mean, contrast, motion):
    why = [w for w, bad in (("dark", mean < DARK), ("flat", contrast < FLAT), ("still", motion < STILL)) if bad]
    return why


def open_check(path, start=0.0):
    """-> {"weak": bool (flat), "why": [every reason, flat / dark / still], "luma", "contrast", "motion"}"""
    s = strength(frames(path, start))
    if s is None:
        return {"weak": True, "why": ["unreadable"], "luma": None, "contrast": None, "motion": None}
    why = judge(*s)
    return {"weak": "flat" in why, "why": why, "luma": round(s[0], 1), "contrast": round(s[1], 1), "motion": round(s[2], 2)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="*")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--range", nargs=2, type=float, metavar=("TOTAL", "NEED"))
    ap.add_argument("--intro-ok", action="store_true")
    a = ap.parse_args()
    if a.range:
        lo, hi = body_range(a.range[0], a.range[1], a.intro_ok)
        print(f"window start between {lo:.1f} s and {hi:.1f} s" + ("" if hi >= lo else "  (no room: the video is too short)"))
        return
    weak = 0
    for c in a.clips:
        r = open_check(c, a.start)
        weak += r["weak"]
        print(f"{'WEAK' if r['weak'] else 'ok  '}  {c}  luma {r['luma']}  contrast {r['contrast']}  motion {r['motion']}"
              + (f"  -> {', '.join(r['why'])}" if r["why"] else ""))
    sys.exit(1 if weak else 0)


if __name__ == "__main__":
    main()
