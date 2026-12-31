"""calm.py - fine lines that are thinner than a pixel of the film (a banknote, an etching, a map, a scan of print, a barcode, cloth) flicker under a slow camera (rule R40)

    calm(im, scale)    scale = px of the picture for one px of the film. Everything finer than the film can show is taken out with a sharp cut (Lanczos, down and up again), so that nothing is
                       left that beats with the pixels. Letters and outlines stay sharp
    quiet(im, scale)   the same, but only when the picture has such lines: every other picture comes back untouched. For a helper that prepares any photo
    python calm.py IN OUT --shown 1240      IN fills 1240 px of the film's width (1920) at its largest
Give the picture its size in the film first (two px for one of the film at most), then calm it. shimmer.py finds on the finished film what was forgotten."""
import sys

import numpy as np
from PIL import Image


def calm(im, scale=1.5, keep=.72):
    """keep = the finest detail that stays, as a share of what the film can show (1 = lines of one pixel)"""
    k = keep / scale
    if k >= 1:
        return im
    small = im.convert("RGB").resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    o = small.resize(im.size, Image.BICUBIC)
    if im.mode == "RGBA":
        o.putalpha(im.getchannel("A"))
    return o


def fine(im, scale=1.5, levels=10.0, block=40, fields=6):
    """does it have lines the film cannot show: 6 fields of 40 px of the film or more in which what calm() takes out is worth 10 levels"""
    d = np.asarray(im.convert("L"), np.float32) - np.asarray(calm(im, scale).convert("L"), np.float32)
    if im.mode == "RGBA":
        d = d * (np.asarray(im.getchannel("A")) > 200)
    b = max(4, round(block * scale))
    h, w = d.shape[0] // b * b, d.shape[1] // b * b
    if not h or not w:
        return False
    r = np.sqrt((d[:h, :w].reshape(h // b, b, w // b, b) ** 2).mean((1, 3)))
    return int((r > levels).sum()) >= fields


def quiet(im, scale=1.5):
    return calm(im, scale) if fine(im, scale) else im


if __name__ == "__main__":
    a = sys.argv[1:]
    shown = float(a[a.index("--shown") + 1]) if "--shown" in a else 1920.0
    pic = Image.open(a[0])
    pic = pic if pic.mode in ("RGB", "RGBA") else pic.convert("RGBA" if "A" in pic.getbands() or "transparency" in pic.info else "RGB")
    if pic.width > 2 * shown:
        pic = pic.resize((round(2 * shown), max(1, round(pic.height * 2 * shown / pic.width))), Image.LANCZOS)
    s = pic.width / shown
    had = fine(pic, s)
    calm(pic, s).save(a[1])
    print(f"{a[1]}: {pic.width} x {pic.height}, {s:.2f} px for one of the film, " + ("its fine lines are calmed" if had else "it had no lines too fine for the film"))
