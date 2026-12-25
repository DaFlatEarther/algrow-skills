#!/usr/bin/env python3
"""
source.py window - one continuous camera take per footage window (gate row 2, also rows 1 and 3).

A window cut from a source video must show NO hard cut, dissolve, black frame or slow cross-dissolve of the source,
anywhere in what is decoded and shown (the pre-roll and the tail included). A window that holds one is EXCLUDED, never
just ranked lower: a cut 2 frames into a clip is exactly the "stray frame of another scene" a viewer sees.

    python source.py window scan  VIDEO [--start S] [--dur D]                   bad times + cut events (JSON)
    python source.py window find  VIDEO --want S --need D [--pre 0.3] [--lo A] [--hi B] [--search 60]
    python source.py window check CLIP [CLIP ...]                                re-check cut clips; exit 1 on a dirty one

What counts as bad (one ffmpeg decode at the FULL frame rate, 320 px wide, plus 4 fps 64x36 grey histograms):
  hard cut        ffmpeg scene score > 0.28
  dissolve        6 frames in a row with scene score > 0.06
  black frame     average luma (YAVG, 0-255) < 18 (the source's own black flashes at its cuts)
  slow dissolve   32-bin luma histograms 1 s apart differ by L1 > 0.6 (a long cross-fade never spikes the scene score)
                  AND the middle frame is a mix of the two ends or one of them (a pan or exposure ramp is neither);
                  a drift within 0.8 s of a hard cut is that cut, counted once
Bad frames < 0.4 s apart are ONE cut event. A candidate window with 2 or more cut events is a MONTAGE: its other moments
are cut the same way, so the caller leaves that source for this shot. One event: the next try starts 0.1 s after it.
A window is clean when no bad time falls in [first decoded frame - 0.05, last frame + 0.05].

Library use (every window picker calls this, never its own coarse cut list):
    import clean_window as cw
    bad = cw.bad_times_in(src, a - 1.0, need + 4.0)        # one cached decode around the candidate
    v = cw.judge(bad, a, need, pre=0.3)                     # {"clean", "events", "after", "montage", "hits"}
    a2 = cw.find_clean(bad, a, need, lo, hi, pre=0.3)       # nearest clean start inside the scanned span, or None
    ok, why = cw.check_clip(dest)                           # AFTER the re-encode: never trust the raw verdict alone

Scans are cached on disk (path + size + mtime + window) in CLEAN_WINDOW_CACHE (default: the system temp folder).
CPU only; the decode runs at low priority. Thresholds were tuned on an internal b-roll tool's tests, not on one film.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HARD, SOFT, DISSOLVE_N, BLACK_Y = 0.28, 0.06, 6, 18.0
DRIFT_FPS, DRIFT_GAP, DRIFT_THR, DRIFT_MERGE = 4, 1.0, 0.6, 0.8
BLEND_RES = 0.35                  # a dissolve's middle frame sits within this share of the ends' difference from their mix
TOL = 0.05                       # s around the seen span
EVENT_GAP = 0.4                  # s: bad frames closer than this are one cut
AFTER_CUT = 0.1                  # s: the take after a single cut starts this far past it
PRE = 0.3                        # s of pre-roll decoded before the first shown frame (builder rule: media start >= 0.3)
SCAN_V = 1                       # bump when the scan output changes (invalidates the cache)
try:                              # the shared CPU priority (priority.py: below normal by default, unthrottled)
    from priority import flags as _prio_flags
    BELOW_NORMAL = _prio_flags()
except ImportError:
    BELOW_NORMAL = 0x00004000
_CACHE = Path(os.environ.get("CLEAN_WINDOW_CACHE") or Path(tempfile.gettempdir()) / "clean_window_cache")
_RX_T = re.compile(r"pts_time:([\d.]+)")
_RX_S = re.compile(r"lavfi\.scene_score=([\d.]+)")
_RX_Y = re.compile(r"lavfi\.signalstats\.YAVG=([\d.]+)")


def _popen(cmd, **kw):
    if os.name == "nt":
        kw.setdefault("creationflags", BELOW_NORMAL)
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, **kw)       # POSIX: the child inherits our nice level


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0.0


def _key(path, t0, dur):
    st = os.stat(path)
    raw = f"{SCAN_V}|{os.path.abspath(path).lower()}|{st.st_size}|{st.st_mtime_ns}|{t0:.3f}|{'' if dur is None else f'{dur:.3f}'}"
    return hashlib.sha1(raw.encode()).hexdigest()


def scan(path, t0=0.0, dur=None):
    """ONE decode of [t0, t0+dur] -> (scores [(t, scene, yavg)] with t in FILE seconds, histograms (n, 32) at 4 fps).
    The 4 fps 64x36 grey frames are kept too (scan.frames[key]) for the slow-dissolve blend test.
    Cached on disk; a decode that failed is not cached."""
    path = str(path)
    t0 = max(0.0, float(t0))
    k = _key(path, t0, dur)
    cf = _CACHE / f"{k}.npz"
    if cf.exists():
        try:
            z = np.load(cf)
            if "fr" in z.files:
                _FRAMES[(path, round(t0, 3))] = z["fr"]
                return [tuple(r) for r in z["sc"].tolist()], z["h"]
        except Exception:                                       # noqa: BLE001 - a broken cache file: scan again
            pass
    win = ["-ss", f"{t0:.3f}"] + (["-t", f"{dur:.3f}"] if dur else [])
    fc = (f"[0:v]split=2[a][b];[a]scale=320:-2,select='gte(scene,0)',signalstats,metadata=print[ao];"
          f"[b]fps={DRIFT_FPS},scale=64:36:flags=area,format=gray[bo]")
    with tempfile.TemporaryFile() as err:
        p = _popen(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-v", "info", *win, "-i", path, "-an", "-filter_complex", fc,
                    "-map", "[ao]", "-f", "null", "-", "-map", "[bo]", "-f", "rawvideo", "pipe:1"],
                   stdout=subprocess.PIPE, stderr=err)
        raw = p.stdout.read()
        p.wait()
        err.seek(0)
        log = err.read().decode("utf-8", "replace")
    sc, cur = [], {}
    for line in log.splitlines():
        m = _RX_T.search(line)
        if m:
            if cur:
                sc.append((t0 + cur.get("t", 0.0), cur.get("s", 0.0), cur.get("y", 128.0)))
            cur = {"t": float(m.group(1))}
            continue
        m = _RX_S.search(line)
        if m:
            cur["s"] = float(m.group(1))
            continue
        m = _RX_Y.search(line)
        if m:
            cur["y"] = float(m.group(1))
    if cur:
        sc.append((t0 + cur.get("t", 0.0), cur.get("s", 0.0), cur.get("y", 128.0)))
    n = len(raw) // (64 * 36)
    fr = np.frombuffer(raw[: n * 64 * 36], np.uint8).reshape(n, 64 * 36) if n else np.zeros((0, 64 * 36), np.uint8)
    h = np.stack([np.bincount(f >> 3, minlength=32) for f in fr]).astype(np.float32) / (64 * 36) if n else np.zeros((0, 32), np.float32)
    if p.returncode == 0 and sc:
        try:
            _CACHE.mkdir(parents=True, exist_ok=True)
            np.savez(cf, sc=np.array(sc, np.float64), h=h, fr=fr)
        except OSError:
            pass
    if len(_FRAMES) > 64:                                       # keep memory flat on a long library run
        _FRAMES.clear()
    _FRAMES[(path, round(t0, 3))] = fr
    return sc, h


_FRAMES = {}


def bad_from_scores(sc):
    """hard cuts, dissolve runs and black frames (film seconds). The first frame has no previous one: no scene test there,
    but a black first frame counts."""
    bad, run = [], 0
    for i, (t, s, y) in enumerate(sc):
        if y < BLACK_Y:
            bad.append(t)
            continue
        if i == 0:
            continue
        run = run + 1 if s > SOFT else 0
        if s > HARD or run >= DISSOLVE_N:
            bad.append(t)
    return bad


def drift_from_hist(h, t0, fr=None):
    """slow cross-dissolves: histograms DRIFT_GAP s apart differ by more than DRIFT_THR -> the middle times (film s).
    With the frames (fr), a drift only counts when the middle frame is a MIX of the two ends (a dissolve) or one of
    the ends itself (a cut or wipe in between): pixel residual < BLEND_RES x the ends' difference. A pan, a fast move
    or a game camera changes the histogram as much, but its middle frame is a moved picture, near none of the three.
    (On 58 real clips, checked by eye: an exposure ramp and two camera moves dropped, every cut and dissolve kept.)"""
    k = max(1, int(round(DRIFT_GAP * DRIFT_FPS)))
    if len(h) <= k:
        return []
    d = np.abs(h[k:] - h[:-k]).sum(axis=1)
    out = []
    for i in np.nonzero(d > DRIFT_THR)[0]:
        if fr is not None and len(fr) > i + k:
            a, b, m = (fr[j].astype(np.float32) for j in (i, i + k, i + k // 2))
            diff = float(np.abs(a - b).mean())
            res = min(float(np.abs(m - x).mean()) for x in (0.5 * (a + b), a, b))
            if diff > 1e-3 and res >= BLEND_RES * diff:
                continue
        out.append(round(float(t0 + (i + k / 2) / DRIFT_FPS), 3))
    return out


def bad_times_in(path, t0=0.0, dur=None):
    """every time in [t0, t0+dur] that must not be seen: hard cuts, dissolves, black frames, slow dissolves (sorted)"""
    t0 = max(0.0, float(t0))
    sc, h = scan(path, t0, dur)
    cuts = bad_from_scores(sc)
    drift = [d for d in drift_from_hist(h, t0, _FRAMES.get((str(path), round(t0, 3)))) if not any(abs(d - c) <= DRIFT_MERGE for c in cuts)]
    return sorted(cuts + drift)


def events(bad, gap=EVENT_GAP):
    """bad times -> cut events [[first, last], ...] (frames of one dissolve or one black flash are one event)"""
    ev = []
    for t in sorted(bad):
        if ev and t - ev[-1][1] <= gap:
            ev[-1][1] = t
        else:
            ev.append([t, t])
    return ev


def judge(bad, start, need, pre=PRE, tol=TOL):
    """the window whose first SHOWN frame is `start`, `need` s long, decoded from start-pre.
    -> {"clean", "events", "after" (end of its last cut event, or None), "montage" (>= 2 events), "hits"}"""
    a, b = start - pre - tol, start + need + tol
    hits = [t for t in bad if a <= t <= b]
    ev = events(hits)
    return {"clean": not hits, "events": len(ev), "after": round(ev[-1][1], 3) if ev else None,
            "montage": len(ev) >= 2, "hits": [round(t, 3) for t in hits]}


def find_clean(bad, want, need, lo, hi, pre=PRE, step=0.1, search=60.0, tol=TOL):
    """nearest start (outward from `want`, 0.1 s steps, up to +-search) whose window [start-pre, start+need] is clean and
    fits in [lo, hi] (lo = the first decodable second incl. pre-roll, hi = the last). None when there is none."""
    for k in range(int(search / step) + 1):
        for c in ((want + k * step), (want - k * step)) if k else (want,):
            if c - pre < lo or c + need > hi:
                continue
            if not any(c - pre - tol <= t <= c + need + tol for t in bad):
                return round(c, 3)
    return None


def pick(path, want, need, lo, hi, pre=PRE, slack=3.0):
    """the picker's one call: scan [want-pre-1, want+need+slack] once (cached) and return
    ("ok", start, info) | ("moved", start, info) (a clean take right after a single cut) | ("montage", None, info) |
    ("cut", None, info). The caller leaves the source for this shot on "montage"."""
    a = max(lo, want - pre - 1.0)
    b = min(hi, want + need + slack)
    bad = bad_times_in(path, a, b - a)
    v = judge(bad, want, need, pre)
    if v["clean"]:
        return "ok", round(want, 3), v
    if v["montage"]:
        return "montage", None, v
    s = find_clean(bad, max(want, v["after"] + AFTER_CUT + pre), need, max(lo, a), b, pre, search=slack)
    if s is not None and s >= v["after"] + AFTER_CUT:
        return "moved", s, v
    return "cut", None, v


def check_clip(path, pre=0.0):
    """re-check a re-encoded clip over its WHOLE length (from `pre` - 0.05 when the builder skips a pre-roll).
    -> (clean?, reason)"""
    d = duration(path)
    if d <= 0:
        return False, "unreadable clip"
    bad = bad_times_in(path, 0.0, None)
    hits = [t for t in bad if t >= pre - TOL]
    if not hits:
        return True, "clean"
    ev = events(hits)
    return False, f"{len(ev)} cut event(s) at {', '.join(f'{e[0]:.2f}' for e in ev[:6])} s" + (" (a montage)" if len(ev) >= 2 else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("video")
    s.add_argument("--start", type=float, default=0.0)
    s.add_argument("--dur", type=float)
    f = sub.add_parser("find")
    f.add_argument("video")
    f.add_argument("--want", type=float, required=True)
    f.add_argument("--need", type=float, required=True)
    f.add_argument("--pre", type=float, default=PRE)
    f.add_argument("--lo", type=float, default=0.0)
    f.add_argument("--hi", type=float)
    f.add_argument("--search", type=float, default=60.0)
    c = sub.add_parser("check")
    c.add_argument("clips", nargs="+")
    c.add_argument("--pre", type=float, default=0.0, help="skip this head (s) when the builder never shows it")
    a = ap.parse_args()
    try:
        import priority
        priority.apply()                                  # the shared level: below normal, unthrottled
    except ImportError:
        pass
    if a.cmd == "scan":
        bad = bad_times_in(a.video, a.start, a.dur)
        ev = events(bad)
        print(json.dumps({"video": a.video, "start": a.start, "dur": a.dur, "bad": [round(t, 3) for t in bad],
                          "events": [[round(x, 3), round(y, 3)] for x, y in ev], "n_events": len(ev)}, indent=1))
    elif a.cmd == "find":
        hi = a.hi if a.hi is not None else duration(a.video)
        lo0 = max(a.lo, a.want - a.search - a.pre)
        hi0 = min(hi, a.want + a.need + a.search)
        bad = bad_times_in(a.video, lo0, hi0 - lo0)
        v = judge(bad, a.want, a.need, a.pre)
        s = find_clean(bad, a.want, a.need, max(a.lo, lo0), hi0, a.pre, search=a.search)
        print(json.dumps({"want": a.want, "need": a.need, "want_window": v, "clean_start": s}, indent=1))
        sys.exit(0 if s is not None else 1)
    else:
        dirty = 0
        for p in a.clips:
            ok, why = check_clip(p, a.pre)
            dirty += not ok
            print(f"{'clean' if ok else 'DIRTY'}  {p}  {why}")
        print(f"{dirty} dirty of {len(a.clips)}")
        sys.exit(1 if dirty else 0)


if __name__ == "__main__":
    main()
