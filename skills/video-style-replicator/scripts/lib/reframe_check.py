#!/usr/bin/env python3
"""
reframe.py - is the subject in the frame, and does every push end on it? (gate rows 10 and 12)

The subject of a frame = spectral-residual saliency (Hou & Zhang 2007: what stands out from the picture's own texture)
mixed 50/50 with motion minus the median (camera) motion, borders tapered, blurred into blobs, with a weak centre
prior: the strongest blob is the subject point. A frame whose strongest blob is under 3.5x the map's mean has no
single subject (aerials, cityscapes, foliage, crowds) and is never judged: by eye on 25 stock and official clips,
11 of 12 points at peak >= 3.5 sat on the real subject (1 borderline), against 4 of 13 under it.

Checks, on the first, middle and last frame of each shot:
  centre     the subject point lies in the middle 60 % of the frame (x and y in 0.2..0.8)
  push end   with a push / zoom ("push": {"scale": 1.15, "cx": 0.5, "cy": 0.5} = the end crop's scale and centre, in
             source fractions), the subject point at the push's end lies in the middle 60 % of the END crop (look);
             within 15 % of the end crop's edge it is a blocker (the push pushes the subject out of the picture)
The suggested push centre (the subject point, clamped so the crop stays inside the picture) is printed per shot:
use it as the push's end point in the builder.

    python reframe.py clips CLIP [CLIP ...] [--push '{"scale":1.15,"cx":0.5,"cy":0.5}']    before the render
    python reframe.py plan SHOTS.json [--root DIR]      shots: [{"id", "file" (or "src" + "src_in"), "dur", "push"}]
    python reframe.py render FINAL.mp4 --timeline TIMELINE.json      on the render, every footage shot (has "src")

Exit 1 when a push ends off its subject (pre-render). Off-centre subjects without a push are listed to look at:
saliency is a heuristic, and a wide shot can be right. numpy only (FFT), CPU, low priority.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

try:                              # the shared CPU priority (priority.py: below normal by default, unthrottled)
    from priority import flags as _prio_flags
    BELOW_NORMAL = _prio_flags()
except ImportError:
    BELOW_NORMAL = 0x00004000
GW = 192
MID_LO, MID_HI = 0.2, 0.8
PUSH_EDGE = 0.15                 # a push ending with the subject this close to the crop's edge is a blocker
TEXTURE_PEAK = 3.5               # blob max / mean; below it the point was wrong on most test frames


def _run(cmd):
    kw = {"creationflags": BELOW_NORMAL} if os.name == "nt" else {}
    return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, **kw)


def grab_pair(path, t, fps=6.0):
    """two RGB frames 1/fps apart ending at t (the second is the one judged; the first gives the motion)"""
    p = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0",
              str(path)]).stdout.decode().strip().split(",")
    try:
        sw, sh = int(p[0]), int(p[1])
    except (ValueError, IndexError):
        return None
    gh = max(8, int(round(GW * sh / sw / 2)) * 2)
    a = max(0.0, t - 1.0 / fps)
    raw = _run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(path), "-frames:v", "2", "-vf",
                f"fps={fps},scale={GW}:{gh}:flags=area,format=rgb24", "-f", "rawvideo", "-"]).stdout
    n = len(raw) // (GW * gh * 3)
    if n == 0:
        return None
    fr = np.frombuffer(raw[: n * GW * gh * 3], np.uint8).reshape(n, gh, GW, 3).astype(np.float32)
    return fr[0], fr[-1]


def spectral_saliency(rgb):
    """h x w map 0..1 of what sticks out of the picture's own texture (luma and two colour-opponent channels)"""
    g = rgb.mean(axis=2)
    out = np.zeros_like(g)
    for ch in (g, rgb[..., 0] - rgb[..., 1], 0.5 * (rgb[..., 0] + rgb[..., 1]) - rgb[..., 2]):
        F = np.fft.fft2(ch - ch.mean())
        A = np.log(np.abs(F) + 1e-6)
        P = np.angle(F)
        Ab = sum(np.roll(np.roll(A, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
        S = np.abs(np.fft.ifft2(np.exp((A - Ab) + 1j * P))) ** 2
        out += S / (S.max() + 1e-9)
    for _ in range(4):
        out = (out + np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 5.0
    return out / (out.max() + 1e-9)


def _blur(m, r):
    """separable box blur, radius r px, applied 3 times (about a Gaussian), edges clamped"""
    for _ in range(3):
        for ax in (0, 1):
            pad = [(0, 0), (0, 0)]
            pad[ax] = (r, r)
            q = np.pad(m, pad, mode="edge")
            c = np.cumsum(q, axis=ax)
            c = np.concatenate([np.zeros_like(np.take(c, [0], axis=ax)), c], axis=ax)
            n = m.shape[ax]
            m = (np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), axis=ax) - np.take(c, np.arange(0, n), axis=ax)) / (2 * r + 1)
    return m


def subject_point(prev, cur):
    """-> {"x", "y" (0..1), "peak" (blob max / map mean), "mode": "subject" | "texture"}.
    The saliency map (borders tapered off: the FFT wraps the frame round, so its edges light up) is blurred into
    blobs about 1/8 of the frame wide, with a weak centre prior; the subject is the strongest blob. A frame whose
    strongest blob is under TEXTURE_PEAK x the mean has no single subject."""
    sal = spectral_saliency(cur)
    if prev is not None:
        mot = np.abs(cur - prev).sum(axis=2)
        mot = np.clip(mot - np.median(mot), 0, None)           # minus the camera's own motion
        if mot.max() > 8:
            sal = 0.5 * sal + 0.5 * mot / mot.max()
    h, w = sal.shape
    ys, xs = (np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w
    taper = lambda v: np.clip(np.minimum(v, 1 - v) / 0.06, 0, 1)
    sal = sal * taper(ys)[:, None] * taper(xs)[None, :]
    prior = (1.0 - 0.35 * np.abs(ys - 0.5) * 2)[:, None] * (1.0 - 0.35 * np.abs(xs - 0.5) * 2)[None, :]
    m = _blur(sal, max(2, w // 24)) * prior
    k = int(np.argmax(m))
    yi, xi = divmod(k, w)
    peak = float(m.max() / (m.mean() + 1e-9))
    return {"x": round(float(xs[xi]), 3), "y": round(float(ys[yi]), 3), "peak": round(peak, 2),
            "mode": "texture" if peak < TEXTURE_PEAK else "subject"}


def in_mid(pt):
    return MID_LO <= pt["x"] <= MID_HI and MID_LO <= pt["y"] <= MID_HI


def suggest(pt, scale):
    """push centre on the subject, clamped so the end crop stays inside the picture"""
    half = 0.5 / max(scale, 1.0)
    return round(min(1 - half, max(half, pt["x"])), 3), round(min(1 - half, max(half, pt["y"])), 3)


def check_shot(path, t0, dur, push=None, label=""):
    """first / middle / last frame of [t0, t0+dur] in `path` -> record"""
    rec = {"shot": label, "points": {}, "flags": [], "push_fail": False}
    for name, t in (("first", t0 + 0.05), ("middle", t0 + dur / 2), ("last", t0 + max(0.05, dur - 0.08))):
        fr = grab_pair(path, t)
        if fr is None:
            continue
        pt = subject_point(*fr)
        rec["points"][name] = pt
        if pt["mode"] == "subject" and not in_mid(pt):
            rec["flags"].append(f"{name}: subject at ({pt['x']:.2f}, {pt['y']:.2f}), outside the middle 60 %")
    last = rec["points"].get("last")
    if push and last and last["mode"] == "subject":
        s = float(push.get("scale", 1.0))
        cx, cy = float(push.get("cx", 0.5)), float(push.get("cy", 0.5))
        rx, ry = 0.5 + (last["x"] - cx) * s, 0.5 + (last["y"] - cy) * s      # subject inside the END crop (0..1)
        rec["push_end"] = {"x_in_crop": round(rx, 3), "y_in_crop": round(ry, 3)}
        if not (PUSH_EDGE <= rx <= 1 - PUSH_EDGE and PUSH_EDGE <= ry <= 1 - PUSH_EDGE):
            rec["push_fail"] = True
            rec["flags"].append(f"push ends off the subject: subject at ({rx:.2f}, {ry:.2f}) of the end crop, at its edge")
        elif not (MID_LO <= rx <= MID_HI and MID_LO <= ry <= MID_HI):
            rec["flags"].append(f"push ends off-centre: subject at ({rx:.2f}, {ry:.2f}) of the end crop")
        rec["suggest_push_centre"] = suggest(last, s)
    elif last:
        rec["suggest_push_centre"] = suggest(last, float((push or {}).get("scale", 1.1)))
    return rec


def render_records(video, shots):
    """qa_gate entry: every footage shot of the timeline (those with "src"), checked on the rendered frames"""
    out = []
    for s in shots:
        if not s.get("src") or s["dur"] < 0.5:
            continue
        r = check_shot(video, s["start"], s["dur"], None, s.get("id"))
        if r["flags"]:
            out.append({"t": round(s["start"], 2), "shot": s.get("id"), "flags": r["flags"]})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clips")
    c.add_argument("clips", nargs="+")
    c.add_argument("--push")
    c.add_argument("--start", type=float, default=0.0)
    c.add_argument("--dur", type=float)
    p = sub.add_parser("plan")
    p.add_argument("shots")
    p.add_argument("--root", default=".")
    r = sub.add_parser("render")
    r.add_argument("video")
    r.add_argument("--timeline", required=True)
    a = ap.parse_args()
    recs = []
    if a.cmd == "clips":
        push = json.loads(a.push) if a.push else None
        for f in a.clips:
            d = a.dur
            if d is None:
                o = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).stdout
                d = float(o.decode().strip() or 0) - a.start
            recs.append(check_shot(f, a.start, d, push, Path(f).name))
    elif a.cmd == "plan":
        js = json.loads(Path(a.shots).read_text(encoding="utf-8"))
        for s in js.get("shots", js) if isinstance(js, dict) else js:
            name = s.get("file") or s.get("src")
            if not name:                                  # a card, a number, a chapter: no picture to reframe
                continue
            f = Path(a.root) / name
            dur = s.get("dur") if s.get("dur") is not None else float(s["end"]) - float(s["start"])
            recs.append(check_shot(f, float(s.get("src_in", 0.0)), float(dur), s.get("push"), s.get("id")))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # scripts/ (qa_gate)
        import qa_gate
        shots, _ = qa_gate.load_timeline(a.timeline)
        for s in shots:
            if s.get("src") and s["dur"] >= 0.5:
                recs.append(check_shot(a.video, s["start"], s["dur"], None, s.get("id")))
    fails = 0
    for rec in recs:
        fails += rec["push_fail"]
        tag = "PUSH OFF" if rec["push_fail"] else ("look" if rec["flags"] else "ok")
        sug = rec.get("suggest_push_centre")
        print(f"{tag:8s} {rec['shot']}  " + ("; ".join(rec["flags"]) or "subject in the middle 60 %")
              + (f"  (push centre on the subject: {sug[0]:.2f}, {sug[1]:.2f})" if sug else ""))
    print(f"{len(recs)} shots, {sum(1 for r_ in recs if r_['flags'])} to look at, {fails} push(es) off the subject")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
