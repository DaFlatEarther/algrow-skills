#!/usr/bin/env python3
"""
Contact sheet of downloaded b-roll candidates, so you can SEE them before choosing.

    python source.py sheet BROLL_DIR [--only s014,s015] [--per-sheet 24]

One row per candidate: 3 frames (start, middle, end), labelled "<shot id>/<file>" + provider, size, soft flags. Writes
BROLL_DIR/_sheets/candidates_XX.jpg. For the scored pick per line (real vs stock, vision verdicts, before / after),
use source.py vision / pick. Reject: watermarks, burnt-in text, wrong subject, low quality,
a look that clashes with the reference grade. Record the pick per shot in the EDL.
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".ogv", ".m4v"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def thumbs(path, n=3):
    """n frames spread over a video (start, middle, end: a logo or a caption may show only part of the time)."""
    if path.suffix.lower() not in VIDEO:
        return [cv2.imread(str(path))]
    cap = cv2.VideoCapture(str(path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    out = []
    for k in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (k + 0.5) / n))
        ok, f = cap.read()
        out.append(f if ok else None)
    cap.release()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("broll_dir")
    ap.add_argument("--only")
    ap.add_argument("--per-sheet", type=int, default=16)
    a = ap.parse_args()
    root = Path(a.broll_dir)
    only = set(a.only.split(",")) if a.only else None
    files = sorted(p for p in root.glob("*/*") if p.suffix.lower() in VIDEO | IMAGE
                   and not p.parent.name.startswith("_") and (only is None or p.parent.name in only))
    if not files:
        raise SystemExit("no candidates found")
    outd = root / "_sheets"
    outd.mkdir(exist_ok=True)
    man = {}
    if (root / "manifest.json").exists():
        import json
        for sid, v in json.loads((root / "manifest.json").read_text(encoding="utf-8")).items():
            for c in v.get("candidates", []):
                man[c["file"]] = c
            man[sid] = v
    tw, th, per_row = 320, 180, 2          # one candidate = 3 frames side by side, 2 candidates per row
    for n in range(0, len(files), a.per_sheet):
        chunk = files[n:n + a.per_sheet]
        rows = (len(chunk) + per_row - 1) // per_row
        sheet = np.full((rows * (th + 40), per_row * (3 * tw + 12), 3), 24, np.uint8)
        for i, f in enumerate(chunk):
            y, x0 = (i // per_row) * (th + 40), (i % per_row) * (3 * tw + 12)
            for k, img in enumerate(thumbs(f)):
                if img is None:
                    continue
                h, w = img.shape[:2]
                sc = min(tw / w, th / h)
                img = cv2.resize(img, (max(1, int(w * sc)), max(1, int(h * sc))))
                oy, ox = (th - img.shape[0]) // 2, (tw - img.shape[1]) // 2
                x = x0 + k * tw
                sheet[y + oy:y + oy + img.shape[0], x + ox:x + ox + img.shape[1]] = img
            rel = f"{f.parent.name}/{f.name}"
            c = man.get(rel, {})
            info = " ".join(x for x in [c.get("provider", ""), c.get("tier", ""), c.get("kind", ""),
                                        f"{c.get('width')}x{c.get('height')}" if c.get("width") else "",
                                        ",".join(c.get("soft_flags") or [])] if x)
            cv2.putText(sheet, rel[:58], (x0 + 4, y + th + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (235, 235, 235), 1, cv2.LINE_AA)
            cv2.putText(sheet, info[:70], (x0 + 4, y + th + 33), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 200, 255), 1, cv2.LINE_AA)
        p = outd / f"candidates_{n // a.per_sheet + 1:02d}.jpg"
        cv2.imwrite(str(p), sheet, [cv2.IMWRITE_JPEG_QUALITY, 82])
        print(p)
    # the line of every shot, to do the line check next to the sheet
    lines = [f"{k}: {v.get('line')}" for k, v in man.items() if isinstance(v, dict) and "queries" in v]
    if lines:
        (outd / "lines.txt").write_text("\n".join(lines), encoding="utf-8")
        print(outd / "lines.txt")


if __name__ == "__main__":
    main()
