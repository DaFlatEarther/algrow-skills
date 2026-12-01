#!/usr/bin/env python3
"""Timestamped contact sheets: contact.py CLIP STEP_SECONDS OUT_PREFIX [start end]"""
import subprocess, sys, tempfile, glob, os
from PIL import Image, ImageDraw, ImageFont
clip, step, prefix = sys.argv[1], float(sys.argv[2]), sys.argv[3]
start = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
end = float(sys.argv[5]) if len(sys.argv) > 5 else None
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
with tempfile.TemporaryDirectory() as td:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", str(start)]
    if end: cmd += ["-to", str(end)]
    cmd += ["-i", clip, "-vf", f"fps=1/{step},scale=384:-2", "-q:v", "5", os.path.join(td, "f%05d.jpg")]
    subprocess.run(cmd, check=True)
    frames = sorted(glob.glob(os.path.join(td, "f*.jpg")))
    per = 48; cols = 6
    for s in range(0, len(frames), per):
        chunk = frames[s:s + per]
        ims = [Image.open(f) for f in chunk]
        w, h = ims[0].size
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (w + 4), rows * (h + 4)), (10, 10, 10))
        d = ImageDraw.Draw(sheet)
        for i, im in enumerate(ims):
            x, y = (i % cols) * (w + 4), (i // cols) * (h + 4)
            sheet.paste(im, (x, y))
            t = start + (s + i) * step
            label = f"{int(t // 60)}:{t % 60:04.1f}"
            d.rectangle([x, y, x + 92, y + 28], fill=(0, 0, 0))
            d.text((x + 5, y + 3), label, fill=(255, 220, 60), font=font)
        sheet.save(f"{prefix}_{s // per + 1:02d}.jpg", quality=80)
    print(clip, len(frames), "frames")
