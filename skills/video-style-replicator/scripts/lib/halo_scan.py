#!/usr/bin/env python3
"""
qa_gate.py halo-scan - coloured halo / fringe around inserted cut-outs on their entrance frames (editing-qa.md row 20).

    python qa_gate.py halo-scan FINAL.mp4 [--timeline TIMELINE.json] [--times 41.2,97.0] [--from S --to S] [--out DIR]

What a viewer sees: a green (or blue / magenta) glow or rim around a phone, a logo, a character cut-out while it
scales or slides in - chroma-key spill, un-premultiplied alpha, a coloured placeholder behind a screen, a glow
layer. Per entrance:

  1. the entrance window: 1.5 s from the insert's start. Starts come from the timeline (shots with no "src" - devices,
     cards, graphics -, shots with "device", and every "inserts": [{"t", "box": [x0, y0, x1, y1] (1080p px)}],
     top level or per shot), from --times, or, without either, from the film itself: every shot change and every
     moment where a compact region (2-45 % of the frame) changes while the frame's border stays still (a pop-in);
  2. the background reference B = the window's first frame (the insert is not in yet: inserts enter from
     opacity 0 / off-screen / scale 0; when it is already there, only later changes count);
  3. per frame, the insert = the region that differs from B (filled), or the given box;
  4. the near ring = 3-12 px (at 1080p) outside the insert; the control = the frame's outer border band.

Flags (one per entrance; a glow on >= 8 frames of the window with the same tint, a fringe on >= 3; inserts larger
than 35 % of the frame are the picture changing, not an insert):
  glow    the near ring's colour cast (the chroma of each pixel minus that of B, averaged) differs from the
          control's by >= 3 levels, on >= 3 of the ring's 4 sides in the same direction (a glow is all round;
          footage moving behind the insert shifts the sides at random). Low-saturation tints count: a 5-level
          cyan-green glow round a phone was reported by a viewer.
  fringe  saturated key-colour pixels (green, blue or magenta, the channel >= 35 above the other two) in the near
          ring or the insert's outer 2 px rim that were not there in B, >= 4 % of the ring (or rim share >= 20 % and >= 3x
          the insert's own interior share + 5 %): spill or a placeholder colour at the edges. Not judged when
          the background round the insert is itself of a key colour (> 30 % of the ring in B).
Windows where the background itself moves (the border band changes > 8 levels: footage behind, a whip) are
listed as not judged. Decoding is at 640x360 colour.

Writes DIR/halo_scan.json and, per flag, DIR/halo_XX.png: the flagged frame next to B, cropped round the insert,
saturation x3 on the right half (look at it before calling it real). Exit 0; qa_gate decides what blocks.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np

W, H = 640, 360
S = 1080 / H                      # 1080p px per px here
try:                              # the shared CPU priority (priority.py: below normal by default, unthrottled)
    from priority import flags as _prio_flags
    BELOW_NORMAL = _prio_flags()
except ImportError:
    BELOW_NORMAL = 0x00004000
WIN = 1.5                         # s of entrance judged
CAST_MIN = 3.0                    # levels (0-255) of colour cast near the insert, vs the border control (real glows: 3.6-3.9 at peak)
KEY_SAT = 35                      # a key-colour pixel: its channel >= 35 above both others
FRINGE_SHARE = 0.04
MAX_BOX = 0.5                     # and its bounding box < 50 % (a phone: 16 %; a text card over a regraded plate: 53 %)
RIM_SHARE = 0.2                   # key colour on >= 20 % of the insert's own 2 px rim (a game UI's coloured cell borders: 13 %)
MAX_AREA = 0.35                   # an insert covers < 35 % of the frame (a phone read 16 %); larger = the footage moved
MIN_FRAMES = {"glow": 8, "fringe": 3}   # entrance frames with the same finding (the real glows held 18 and 22 frames;
                                        # a cube fading in and a text card over a regraded plate: 5)


def _run(cmd, **kw):
    if os.name == "nt":
        kw.setdefault("creationflags", BELOW_NORMAL)
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, **kw)


def probe(path):
    out = _run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=r_frame_rate:format=duration", "-of", "json", str(path)], capture_output=True, text=True,
               check=True).stdout
    j = json.loads(out)
    n, d = j["streams"][0]["r_frame_rate"].split("/")
    return float(n) / float(d), float(j["format"]["duration"])


def decode(path, t0, dur, w=W, h=H, gray=False):
    p = _run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0.0, t0):.3f}", "-i", str(path), "-t", f"{dur:.3f}",
              "-an", "-vf", f"scale={w}:{h}:flags=area,format={'gray' if gray else 'rgb24'}", "-f", "rawvideo", "-"],
             capture_output=True)
    c = 1 if gray else 3
    n = len(p.stdout) // (w * h * c)
    a = np.frombuffer(p.stdout[: n * w * h * c], np.uint8)
    return a.reshape(n, h, w) if gray else a.reshape(n, h, w, 3)


# ----------------------------------------------------------------------------------------- entrance events
def events_from_film(smalls, fps, t0=0.0):
    """shot changes and pop-ins from 64x36 grey frames: [(t, kind)]"""
    ev = []
    n = len(smalls)
    md = [0.0] + [float(np.abs(smalls[k] - smalls[k - 1]).mean()) for k in range(1, n)]
    last = -1e9
    border = np.ones((36, 64), bool)
    border[4:-4, 6:-6] = False
    for k in range(1, n):
        if md[k] > 22:
            ev.append((t0 + k / fps, "cut"))
            last = k
            continue
        j = k - 6
        if j < 0 or k - last < int(fps):
            continue
        d = np.abs(smalls[k] - smalls[j])
        ch = d > 12
        share = ch.mean()
        if 0.02 <= share <= 0.45 and float(np.median(d[border])) < 2.0 and ch[border].mean() < 0.15:
            n_lab, lab, st, _ = cv2.connectedComponentsWithStats(ch.astype(np.uint8), connectivity=8)
            if n_lab > 1 and st[1:, cv2.CC_STAT_AREA].max() >= 0.6 * ch.sum():
                ev.append((t0 + j / fps, "pop-in"))
                last = k
    return ev


def events_from_timeline(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    meta = d if isinstance(d, dict) else {}
    items = d if isinstance(d, list) else next((d[k] for k in ("shots", "scenes", "clips") if isinstance(d.get(k), list)), [])
    ev = []
    for it in meta.get("inserts", []) or []:
        if isinstance(it, dict) and "t" in it:
            ev.append((float(it["t"]), "insert", it.get("box"), it.get("id")))
    for s in items:
        if not isinstance(s, dict) or "start" not in s:
            continue
        a = float(s["start"])
        for it in s.get("inserts", []) or []:
            if isinstance(it, dict):
                ev.append((float(it.get("t", a)), "insert", it.get("box"), s.get("id")))
        if not s.get("src") or s.get("device"):
            ev.append((a, s.get("device") or s.get("dev") or "graphic", None, s.get("id")))
    return sorted(ev, key=lambda e: e[0])


# ----------------------------------------------------------------------------------------------- judging
def luma(f):
    f = f.astype(np.float32)
    return 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]


def chroma(f):
    return f.astype(np.float32) - luma(f)[..., None]


def key_mask(f):
    f = f.astype(np.int16)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    return ((g - np.maximum(r, b) >= KEY_SAT) | (b - np.maximum(r, g) >= KEY_SAT) |
            (np.minimum(r, b) - g >= KEY_SAT)) & (f.max(axis=2) >= 60)


def fill_holes(m):
    m = m.astype(np.uint8)
    inv = (1 - m).copy()
    ff = np.zeros((m.shape[0] + 2, m.shape[1] + 2), np.uint8)
    cv2.floodFill(inv, ff, (0, 0), 2)
    return (m == 1) | (inv == 1)


def object_mask(f, b, box=None):
    if box:
        m = np.zeros((H, W), bool)
        x0, y0, x1, y1 = [int(round(v / S)) for v in box]
        m[max(0, y0):y1, max(0, x0):x1] = True
        return m
    d = np.abs(f.astype(np.int16) - b.astype(np.int16)).max(axis=2) > 28
    d = cv2.morphologyEx(d.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    d = cv2.morphologyEx(d, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(d, connectivity=8)
    keep = np.zeros((H, W), bool)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] >= 0.002 * H * W:
            keep |= lab == i
    return fill_holes(keep)


BORDER = np.ones((H, W), bool)
BORDER[int(0.08 * H):int(0.92 * H), int(0.08 * W):int(0.92 * W)] = False


def judge_window(fr, box=None):
    """fr: frames of the entrance window (first = background). Returns (verdict dict | None, note)"""
    if len(fr) < 6:
        return None, "too short"
    b = fr[0]
    cb = chroma(b)
    kb = key_mask(b)
    k1 = np.ones((3, 3), np.uint8)
    near_in, near_out = 1, 4                                  # 3-12 px at 1080p
    flags, moving = [], 0
    for i in range(2, len(fr)):
        f = fr[i]
        bd = float(np.median(np.abs(f.astype(np.int16) - b.astype(np.int16)).max(axis=2)[BORDER]))
        if bd > 8:
            moving += 1
            continue
        o = object_mask(f, b, box)
        area = o.mean()
        if area < 0.003 or area > MAX_AREA:          # bigger than an insert: the picture itself changed
            continue
        o8 = o.astype(np.uint8)
        x, y, w, h = cv2.boundingRect(o8)
        if w * h > MAX_BOX * o.size:                 # changes scattered over the frame: a grade / crossfade, not one insert
            continue
        ring = (cv2.dilate(o8, k1, iterations=near_out) > 0) & ~(cv2.dilate(o8, k1, iterations=near_in) > 0)
        rim = o & ~(cv2.erode(o8, k1, iterations=2) > 0)
        inner = cv2.erode(o8, k1, iterations=4) > 0
        if ring.sum() < 50:
            continue
        cf = chroma(f)
        # a soft black shadow takes light away and, on a coloured ground, colour in the same measure: that is no tint
        lf, lb = luma(f), luma(b)
        dc = cf - cb * np.clip((lf + 2) / (lb + 2), 0, 1)[..., None]
        ctrl = BORDER & ~(cv2.dilate(o8, k1, iterations=12) > 0)
        cast_ctrl = dc[ctrl].mean(axis=0) if ctrl.sum() > 200 else np.zeros(3)
        cast = dc[ring].mean(axis=0) - cast_ctrl
        mag = float(np.linalg.norm(cast))
        # per side, relative to the insert's centre
        ys, xs = np.nonzero(o)
        cy, cx = ys.mean(), xs.mean()
        ry, rx = np.nonzero(ring)
        ang = np.arctan2(ry - cy, (rx - cx) * (H / W))
        side = ((ang + np.pi / 4) // (np.pi / 2)).astype(int) % 4
        u = cast / max(mag, 1e-6)
        agree = 0
        for sd in range(4):
            sel = side == sd
            if sel.sum() < 10:
                continue
            c_sd = dc[ry[sel], rx[sel]].mean(axis=0) - cast_ctrl
            if float(c_sd @ u) >= 0.5 * mag:
                agree += 1
        far = (cv2.dilate(o8, k1, iterations=16) > 0) & ~(cv2.dilate(o8, k1, iterations=8) > 0)
        far_proj = float((dc[far].mean(axis=0) - cast_ctrl) @ u) if far.sum() > 50 else 0.0
        kf = key_mask(f)
        new_key = kf & ~kb
        ring_share = float(new_key[ring].mean())
        rim_share = float(kf[rim].mean()) if rim.sum() else 0.0
        in_share = float(kf[inner].mean()) if inner.sum() > 50 else 0.0
        kind = None
        on_key_bg = float(kb[ring].mean()) > 0.3     # a blue / green background: a fringe of that colour cannot show
        if on_key_bg:
            pass
        elif ring_share >= FRINGE_SHARE or (rim.sum() > 50 and rim_share >= max(RIM_SHARE, 3 * in_share + 0.05)):
            kind = "fringe"
        elif mag >= CAST_MIN and agree >= 3:
            kind = "glow"
        if kind:
            x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
            flags.append({"i": i, "kind": kind, "cast_rgb": [round(float(v), 1) for v in cast], "cast": round(mag, 1),
                          "sides": agree, "far": round(far_proj, 1), "ring_key_share": round(ring_share, 3), "rim_key_share": round(rim_share, 3),
                          "inner_key_share": round(in_share, 3),
                          "box_1080": [int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)]})
    if moving > 0.5 * (len(fr) - 2):
        return None, "background moves: not judged"
    # a halo is the same tint on frame after frame; footage moving behind or inside the insert shifts it at random
    for kind in ("fringe", "glow"):
        fl = [f for f in flags if f["kind"] == kind]
        if kind == "glow" and fl:
            m = np.mean([f["cast_rgb"] for f in fl], axis=0)
            m /= max(np.linalg.norm(m), 1e-6)
            fl = [f for f in fl if np.dot(f["cast_rgb"], m) >= 0.7 * np.linalg.norm(f["cast_rgb"])]
        if len(fl) >= MIN_FRAMES[kind]:
            best = max(fl, key=lambda x: x["cast"])
            return dict(best, frames=len(fl), first_i=fl[0]["i"]), "flag"
    return None, "clean" if not flags else "a tint on too few frames: not a halo"


def look_png(path, fr, v, out_png):
    b, f = fr[0], fr[v["i"]]
    x0, y0, x1, y1 = [int(c / S) for c in v["box_1080"]]
    pad = 40
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    crop_f, crop_b = f[y0:y1, x0:x1], b[y0:y1, x0:x1]
    hsv = cv2.cvtColor(crop_f, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 3, 0, 255)
    sat = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    img = np.hstack([crop_b, crop_f, sat])
    img = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(out_png), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))


def scan(video, timeline=None, times=None, t0=0.0, t1=None, out=None, smalls=None, fps=None):
    if fps is None:
        fps, dur = probe(video)
    else:
        dur = None
    if timeline:
        ev = events_from_timeline(timeline)
    elif times:
        ev = [(float(t), "given", None, None) for t in times]
    else:
        if smalls is None:
            g = decode(video, t0, (t1 or 1e9) - t0, 64, 36, gray=True)
            smalls = [x.astype(np.float32) for x in g]
            base = t0
        else:
            base = 0.0
        ev = [(t, k, None, None) for t, k in events_from_film(smalls, fps, base)]
    ev = [e for e in ev if e[0] >= t0 - 1e-6 and (t1 is None or e[0] < t1)]
    hits, notes = [], {"clean": 0}
    for t, kind, box, sid in ev:
        start = t if kind != "cut" else t
        fr = decode(video, start, WIN)
        if kind in ("cut", "insert", "given") or True:
            # start on the first frame of the new shot (a cut can sit 1 frame either side of the event time)
            if len(fr) > 3:
                d = [float(np.abs(fr[k].astype(np.int16) - fr[k - 1]).mean()) for k in range(1, min(4, len(fr)))]
                j = int(np.argmax(d)) + 1
                if d[j - 1] > 20:
                    fr = fr[j:]
        v, note = judge_window(fr, box)
        if v:
            v.update({"t": round(start + v["first_i"] / fps, 2), "event": kind, "shot": sid})
            hits.append(v)
            if out:
                Path(out).mkdir(parents=True, exist_ok=True)
                look_png(video, fr, v, Path(out) / f"halo_{len(hits) - 1:02d}_{v['t']:.2f}.png")
        else:
            notes[note] = notes.get(note, 0) + 1
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
        (Path(out) / "halo_scan.json").write_text(json.dumps({"video": str(video), "entrances": len(ev), "hits": hits,
                                                              "not_flagged": notes}, indent=1), encoding="utf-8")
    return hits, len(ev), notes


def gate_rows(hits, n_ev, notes, with_inserts):
    note = f"{n_ev} entrances judged; " + ", ".join(f"{v} {k}" for k, v in notes.items())
    return [dict(check="halo", gate="20", source="halo_scan", count=len(hits), blocker=with_inserts,
                 hits=[{k: h[k] for k in ("t", "kind", "cast", "cast_rgb", "ring_key_share", "box_1080", "shot")}
                       for h in hits],
                 note=note + ("" if with_inserts else " (no timeline: shot starts and pop-ins found in the film; look)"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--timeline")
    ap.add_argument("--times", help="comma list of entrance times (s)")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--out")
    a = ap.parse_args()
    times = [float(x) for x in a.times.split(",")] if a.times else None
    hits, n, notes = scan(a.video, a.timeline, times, a.t0, a.t1, a.out)
    for h in hits:
        print(f"{h['t']:8.2f} s  {h['kind']:6s} cast {h['cast']:5.1f} {h['cast_rgb']}  ring key {h['ring_key_share']}"
              f"  rim {h['rim_key_share']} / inner {h['inner_key_share']}  frames {h['frames']}  box {h['box_1080']}")
    print(json.dumps({"entrances": n, "hits": len(hits), "not_flagged": notes}))


if __name__ == "__main__":
    main()
