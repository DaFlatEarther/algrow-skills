#!/usr/bin/env python3
"""
Dense frame strip around a moment, for studying one device (a transition, a text animation, a zoom punch).

    python analyze.py frames VIDEO --at 83.4 [--span 1.2] [--fps 12] [--width 360] --out DIR

Writes DIR/frame_XXX.jpg (each frame) and DIR/strip.jpg (all frames tiled, each labelled with its
frame number and time offset). View strip.jpg, then single frames for detail. With the strip you can count
how many frames an animation lasts, see the easing (big jumps early = ease-out) and sample colours.
"""
import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np


def strip(video, start, span, out, fps=12., width=360, cols=6):
    """every frame of [start, start + span) at `fps` as OUT/frame_XXX.jpg, and all of them on OUT/strip.jpg; returns the files"""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frame_*.jpg"):
        old.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{span:.3f}",
                    "-vf", f"fps={fps},scale={width}:-2", "-q:v", "3", str(out / "frame_%03d.jpg")],
                   check=True, stdin=subprocess.DEVNULL)
    files = sorted(out.glob("frame_*.jpg"))
    if not files:
        raise SystemExit("no frames extracted (time past the end?)")
    imgs = [cv2.imread(str(f)) for f in files]
    h, w = imgs[0].shape[:2]
    cols = min(cols, len(imgs))
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.full((rows * (h + 20), cols * w, 3), 20, np.uint8)
    for i, img in enumerate(imgs):
        y, x = (i // cols) * (h + 20), (i % cols) * w
        sheet[y:y + h, x:x + w] = cv2.resize(img, (w, h))
        cv2.putText(sheet, f"f{i + 1}  {start + i / fps:.2f}s", (x + 4, y + h + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (235, 235, 235), 1, cv2.LINE_AA)
    cv2.imwrite(str(out / "strip.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--at", type=float, required=True, help="centre time in seconds")
    ap.add_argument("--span", type=float, default=1.2, help="total seconds to cover")
    ap.add_argument("--fps", type=float, default=12)
    ap.add_argument("--width", type=int, default=360)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    out = Path(a.out)
    start = max(0.0, a.at - a.span / 2)
    files = strip(a.video, start, a.span, out, a.fps, a.width, a.cols)
    print(f"{len(files)} frames, {start:.2f}s-{start + a.span:.2f}s at {a.fps} fps -> {out / 'strip.jpg'}")
    print(f"1 strip frame = {1000 / a.fps:.0f} ms")


if __name__ == "__main__":
    main()
