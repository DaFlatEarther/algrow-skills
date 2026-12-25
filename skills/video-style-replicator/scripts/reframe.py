#!/usr/bin/env python3
"""
reframe.py - put the subject of a footage clip in the middle of the frame: the "box method" (gate row 10 + the
"screens are centred and still" rule of references/editing-qa.md).

A clip whose sharp subject sits at one side (a shallow-focus shot: one sharp phone among blurred ones, a game window
in a corner of a capture) is REBUILT: the sharp region, with a margin, is cropped, fitted to --fill of the frame
height (and at most --max-w of its width) and centred over a blurred, darkened copy of the clip itself. The subject is
never pushed off by a camera move afterwards (game / app screens get a locked camera in hf_build.py: "screen": true).
A crop is never re-centred by sliding a column strip: the whole box is moved, so nothing of the subject is cut.

    python reframe.py check CLIP [CLIP ...]                       flag clips whose sharp subject is off-centre (exit 1)
    python reframe.py fix CLIP [--box auto | x0,x1,y0,y1] [--out DIR] [--fill 0.86] [--max-w 0.885]
                      [--blur 28] [--dim 0.12] [--fps 30] [--size 1920x1080]   -> <clip>_rf.mp4 (then screen-centred)
    python reframe.py screen CLIP [CLIP ...] [--fix] [--tol 0.02]  where a screen's centre sits; --fix re-centres it
                                                                  (crop the whole frame around it, same aspect)
    python reframe.py selection SEL.json [--only ID,ID] [--check] [--force] [--screens]
                      every video clip of an hf_build.py selection: check, fix the flagged ones (or --force: all of
                      --only), point the selection at the _rf file (a copy of the old one is kept); --screens also
                      runs the screen centring on every clip marked "screen": true

check: a Laplacian-variance sharpness map (16 x 9 cells) on the first, middle and last frame. The sharp region =
cells above 35 % of the sharpest cell. FLAGGED when, on 2 of the 3 frames, the sharp region covers < 40 % of the frame
and its centroid lies outside the middle 60 %, or its box touches a side with the centroid > 20 % off centre.
--box auto = the union of the sharp boxes of the frames on the majority side (+ a 4 % margin; the 16 x 9 map is
coarse, so the screen step below finishes the centring; dark, low-detail pictures fool both: give a manual box); a manual box is in
frame fractions (x0, x1, y0, y1). After the fix the screen centre is measured (columns of sharp detail, 7 frames)
and, more than --tol of the width off, re-centred: game and app screens end within 2 % of the centre.

Look at the result (`analyze.py frames` or a still) before using it: the method trusts sharpness, and a sharp background
behind a soft subject fools it. CPU only (ffmpeg + numpy + OpenCV), 3-7 frames per check, at low priority (BELOW_NORMAL).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("reframe.py", frontdoor.REFRAME, "check / fix / screen / selection   (the box method, see -h of each)")
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)

GX, GY = 16, 9


def sh(cmd, **kw):
    return run_low(cmd, **kw)


def low_priority():
    lower_self()


def probe(path):
    o = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
            "-of", "json", str(path)], text=True).stdout
    try:
        j = json.loads(o)
        s = j["streams"][0]
        return float(j["format"]["duration"]), int(s["width"]), int(s["height"])
    except (ValueError, KeyError, IndexError):
        return 0.0, 0, 0


def grab(path, t, w=480, h=270):
    p = sh(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1", "-vf",
            f"scale={w}:{h}", "-pix_fmt", "gray", "-f", "rawvideo", "-"])
    if len(p.stdout) < w * h:
        return None
    return np.frombuffer(p.stdout[: w * h], np.uint8).reshape(h, w)


def sharp_box(img):
    """-> {"cover" (share of sharp cells), "cx", "cy" (sharpness-weighted centroid, 0..1), "box" [x0, y0, x1, y1]}"""
    h, w = img.shape
    lap = cv2.Laplacian(img.astype(np.float32), cv2.CV_32F)
    cw, ch = w // GX, h // GY
    v = np.array([[lap[y * ch:(y + 1) * ch, x * cw:(x + 1) * cw].var() for x in range(GX)] for y in range(GY)])
    if v.max() < 20:                       # a flat / dark frame: nothing to judge
        return None
    m = v >= 0.35 * v.max()
    ys, xs = np.nonzero(m)
    wt = v * m
    cx = (wt.sum(axis=0) * (np.arange(GX) + .5)).sum() / wt.sum() / GX
    cy = (wt.sum(axis=1) * (np.arange(GY) + .5)).sum() / wt.sum() / GY
    return {"cover": float(m.mean()), "cx": float(cx), "cy": float(cy),
            "box": [xs.min() / GX, ys.min() / GY, (xs.max() + 1) / GX, (ys.max() + 1) / GY]}


def three(path):
    d = probe(path)[0]
    res = [sharp_box(im) for im in (grab(path, t) for t in (0.05, d / 2, max(0.05, d - 0.15))) if im is not None]
    return [r for r in res if r], d


def is_bad(r):
    return r["cover"] < 0.4 and (not (0.2 <= r["cx"] <= 0.8 and 0.2 <= r["cy"] <= 0.8)
                                 or ((r["box"][0] <= 0.0 or r["box"][2] >= 1.0) and abs(r["cx"] - 0.5) > 0.2))


def check(path):
    res, d = three(path)
    bad = [r for r in res if is_bad(r)]
    return {"clip": str(path), "flag": len(bad) >= 2, "frames": len(res),
            "points": [[round(r["cx"], 2), round(r["cy"], 2), round(r["cover"], 2)] for r in res]}


def auto_box(path, margin=0.04):
    res, _ = three(path)
    if not res:
        return None
    bad = [r for r in res if is_bad(r)] or [r for r in res if r["cover"] < 0.4] or res
    med = sorted(b["cx"] for b in bad)[len(bad) // 2]
    bad = [b for b in bad if abs(b["cx"] - med) <= 0.25]
    return [max(0.0, min(b["box"][0] for b in bad) - margin), min(1.0, max(b["box"][2] for b in bad) + margin),
            max(0.0, min(b["box"][1] for b in bad) - margin), min(1.0, max(b["box"][3] for b in bad) + margin)]


def box_fix(path, box, out, W=1920, H=1080, fill=0.86, max_w=0.885, blur=28, dim=0.12, fps=30.0):
    """the box (x0, x1, y0, y1 fractions), fitted to fill x H (<= max_w x W) and centred over the blurred clip"""
    x0, x1, y0, y1 = box
    fh, fw = int(round(H * fill)) // 2 * 2, int(round(W * max_w)) // 2 * 2
    filt = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,split[a][b];"
            f"[a]boxblur={blur}:2,eq=brightness=-{dim}:saturation=0.8[bg];"
            f"[b]crop=iw*{x1 - x0:.4f}:ih*{y1 - y0:.4f}:iw*{x0:.4f}:ih*{y0:.4f},"
            f"scale=w='if(gt(iw/ih,{fw}/{fh}),{fw},-2)':h='if(gt(iw/ih,{fw}/{fh}),-2,{fh})':flags=lanczos,setsar=1[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[o]")
    g = int(round(fps))
    r = sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(path), "-filter_complex", filt, "-map", "[o]", "-an", "-r", f"{fps:g}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", str(g), "-keyint_min", str(g), "-sc_threshold", "0",
            "-x264-params", "open-gop=0", "-movflags", "+faststart", str(out)], text=True, errors="replace")
    if r.returncode:
        raise SystemExit(f"ffmpeg failed on {path}: {r.stderr[-400:]}")
    return out


def sharp_run(im, y0=0.09, y1=0.91):
    """(x0, x1) px of the widest run of columns whose detail is well above the soft sides (4x the 20th percentile),
    8-95 % of the width wide, small gaps filled; None if there is none"""
    H, W = im.shape
    prof = np.abs(cv2.Laplacian(im, cv2.CV_32F))[int(H * y0):int(H * y1)].mean(axis=0)
    prof = np.convolve(prof, np.ones(9) / 9, mode="same")
    floor = float(np.percentile(prof, 20))
    on = prof > max(4.0 * floor, 0.06 * prof.max(), 1.0)
    runs, s0, gap = [], None, max(4, W // 40)
    for x in range(W):
        if on[x] and s0 is None:
            s0 = x
        if not on[x] and s0 is not None and not on[x:x + gap].any():
            runs.append((s0, x))
            s0 = None
    if s0 is not None:
        runs.append((s0, W))
    runs = [r for r in runs if 0.078 * W <= r[1] - r[0] <= 0.95 * W]
    return max(runs, key=lambda r: r[1] - r[0]) if runs else None


def screen_centre(path, n=7):
    """x of the screen's centre in px (median over n frames): the largest run of columns with detail well above the
    soft sides (4x their level), 8-95 % of the width wide (a game / app picture between soft or blurred sides), or None"""
    d, W, H = probe(path)
    if not W:
        return None, W
    cs = []
    for t in np.linspace(min(0.15, d / 3), max(0.0, d - 0.15), n):
        raw = sh(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", "-pix_fmt", "gray",
                  "-f", "rawvideo", "-"]).stdout
        if len(raw) < W * H:
            continue
        im = np.frombuffer(raw[: W * H], np.uint8).reshape(H, W).astype(np.float32)
        r = sharp_run(im)
        if r:
            cs.append((r[0] + r[1]) / 2)
    return (float(np.median(cs)) if cs else None), W


def screen_fix(path, tol=0.02, fps=30.0):
    """re-centre a screen: crop the whole frame around its centre (same aspect), scale back; in place"""
    c, W = screen_centre(path)
    if c is None:
        return {"clip": str(path), "centre": None, "note": "no screen found"}
    d, W, H = probe(path)
    off = (c - W / 2) / W
    rec = {"clip": str(path), "centre_px": round(c), "off_pct": round(off * 100, 2)}
    if abs(off) <= tol:
        return rec
    w = int(round(W - 2 * abs(c - W / 2))) // 2 * 2
    h = int(round(H * w / W)) // 2 * 2
    x0, y0 = int(round(c - w / 2)), (H - h) // 2
    tmp = Path(str(path)[:-4] + "_ctr.mp4")
    g = int(round(fps))
    r = sh(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(path), "-vf", f"crop={w}:{h}:{x0}:{y0},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p",
            "-an", "-r", f"{fps:g}", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-g", str(g), "-keyint_min", str(g),
            "-sc_threshold", "0", "-x264-params", "open-gop=0", "-movflags", "+faststart", str(tmp)], text=True, errors="replace")
    if r.returncode:
        raise SystemExit(f"ffmpeg failed on {path}: {r.stderr[-400:]}")
    os.replace(tmp, path)
    c2, _ = screen_centre(path)
    rec.update(recentred=True, zoom=round(W / w, 3), after_pct=round(((c2 or W / 2) - W / 2) / W * 100, 2))
    return rec


def do_fix(clip, box, a):
    W, H = (int(v) for v in a.size.lower().split("x"))
    clip = Path(clip)
    out_dir = Path(a.out) if getattr(a, "out", None) else clip.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    base = clip.stem.split("_rf")[0]
    out = out_dir / f"{base}_rf.mp4"
    if box in (None, "auto"):
        box = auto_box(clip)
        if box is None:
            return {"clip": str(clip), "note": "no sharp region found: not reframed"}
    elif isinstance(box, str):
        box = [float(v) for v in box.split(",")]
    box_fix(clip, box, out, W, H, a.fill, a.max_w, a.blur, a.dim, a.fps)
    rec = {"clip": str(clip), "out": str(out), "box": [round(v, 3) for v in box]}
    rec["screen"] = screen_fix(out, a.tol, a.fps)
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--fill", type=float, default=0.86, help="subject height, share of the frame")
    common.add_argument("--max-w", type=float, default=0.885, help="subject width cap, share of the frame")
    common.add_argument("--blur", type=int, default=28)
    common.add_argument("--dim", type=float, default=0.12, help="background darkening (eq brightness)")
    common.add_argument("--fps", type=float, default=30.0)
    common.add_argument("--size", default="1920x1080")
    common.add_argument("--tol", type=float, default=0.02, help="screen centre tolerance, share of the width")
    c = sub.add_parser("check")
    c.add_argument("clips", nargs="+")
    f = sub.add_parser("fix", parents=[common])
    f.add_argument("clip")
    f.add_argument("--box", default="auto")
    f.add_argument("--out")
    s = sub.add_parser("screen", parents=[common])
    s.add_argument("clips", nargs="+")
    s.add_argument("--fix", action="store_true")
    b = sub.add_parser("selection", parents=[common])
    b.add_argument("selection")
    b.add_argument("--only")
    b.add_argument("--check", action="store_true")
    b.add_argument("--force", action="store_true", help="reframe every clip of --only, flagged or not")
    b.add_argument("--screens", action="store_true", help="also centre every clip marked screen: true")
    b.add_argument("--boxes", help="JSON {\"<shot id><slot>\": \"auto\" | [x0, x1, y0, y1]}: manual boxes")
    a = ap.parse_args()
    low_priority()
    if a.cmd == "check":
        flagged = 0
        for clip in a.clips:
            r = check(clip)
            flagged += r["flag"]
            print(f"{'FLAG' if r['flag'] else 'ok  '}  {Path(clip).name}  sharp centroid / cover per frame: {r['points']}")
        sys.exit(1 if flagged else 0)
    if a.cmd == "fix":
        print(json.dumps(do_fix(a.clip, a.box, a), indent=1))
        return
    if a.cmd == "screen":
        for clip in a.clips:
            if a.fix:
                print(json.dumps(screen_fix(clip, a.tol, a.fps)))
            else:
                cx, W = screen_centre(clip)
                print(f"{Path(clip).name}: " + ("no screen found" if cx is None else
                                                f"screen centre {cx:.0f} px ({(cx - W / 2) / W * 100:+.1f} % of the width)"))
        return
    selp = Path(a.selection)
    sel = json.loads(selp.read_text(encoding="utf-8"))
    base = selp.resolve().parent
    only = set(a.only.split(",")) if a.only else None
    boxes = json.loads(Path(a.boxes).read_text(encoding="utf-8")) if a.boxes else {}
    changed, report = False, []
    for sid, v in sel.items():
        if not isinstance(v, dict) or sid.startswith("_"):
            continue
        for slot, c in v.items():
            if not isinstance(c, dict) or not c.get("file") or c.get("kind", "video") != "video":
                continue
            if only is not None and sid not in only and sid + slot not in only:
                continue
            f = (base / c["file"]).resolve()
            if not f.exists() or "_rf" in f.stem:
                continue
            key = sid + slot
            r = check(f)
            want = r["flag"] or key in boxes or (a.force and only is not None)
            line = {"shot": key, "flag": r["flag"], "points": r["points"]}
            if want and not a.check:
                fx = do_fix(f, boxes.get(key, "auto"), argparse.Namespace(**{**vars(a), "out": None}))
                if fx.get("out"):
                    rel = os.path.relpath(fx["out"], base).replace("\\", "/")
                    c["file"], c["reframed"] = rel, True
                    changed = True
                line["fix"] = fx
            elif a.screens and c.get("screen") and not a.check:
                line["screen"] = screen_fix(f, a.tol, a.fps)
            report.append(line)
            print(json.dumps(line))
    if changed:
        shutil.copy(selp, selp.with_name(selp.stem + "_before_reframe.json"))
        selp.write_text(json.dumps(sel, indent=1), encoding="utf-8")
    print(f"{len(report)} clips checked, {sum(1 for r in report if r['flag'])} flagged, "
          f"{sum(1 for r in report if r.get('fix', {}).get('out'))} reframed")


if __name__ == "__main__":
    main()
