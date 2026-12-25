#!/usr/bin/env python3
"""asset_check.py - are the pictures clean enough to be on screen? Rule R30. Before anything is built with them.

    asset_check.py project/assets --kit style/pack/assets --out review     -> review/CLEAN.md + review/clean.jpg (the kit's own files are left out)
    asset_check.py PROJECT --used [--out review]                           only what the scenes show, with the size they show it at (after the stills)

Cut-outs:   cut-flat   the photo was already cropped there: a straight side on the top, the left or the right
            cut-foot   the same at the bottom: half a machine, a person that ends in the air. A thing that stands in the picture must be whole.
                       With --used it is dropped when the cut stays on the lower edge of the frame every time it is shown
            halo       a light or dark line of the old background round the edge
            crumbs     bits of the old background left beside it
            ghost      see-through inside, where it should be solid
            smear      one side fades out softly while the others are sharp: the model lost that edge. Cut it again or take another photo
All:        small      fewer pixels than the place it fills (needs --used); without it: under 450 px on its long side
            soft       a big file with little in it: a small picture that was blown up
            blocky     heavy jpeg squares
Look at every line on the sheet (each picture on green, faults named). Clean it or take another picture and run this again; when you looked and it is
fine (the straight side stays outside the frame, the blur is wanted), `- asset NAME: why` in review/DISMISSED.md. Check pictures before the kit treats
them: a red rim light looks like a halo. About 0.2 s per picture."""
import argparse, json, re, sys, warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
warnings.filterwarnings('ignore', category=RuntimeWarning)            # nothing solid in a row of a cut-out
EXT = {".png", ".jpg", ".jpeg", ".webp"}


def lum(a): return a[..., :3].astype(np.float32) @ np.array([.2126, .7152, .0722], np.float32)


def smear(a, x0, y0, x1, y1):
    """a side that fades out over many px while the others are sharp: the model lost it. A drop shadow (one flat colour) is none"""
    al, ramp = a[..., 3], {}
    if y1 - y0 < 40 or x1 - x0 < 40:
        return []
    for name, B, C in (("left", al[y0:y1 + 1], a[y0:y1 + 1]), ("right", al[y0:y1 + 1, ::-1], a[y0:y1 + 1, ::-1]),
                       ("top", al[:, x0:x1 + 1].T, a[:, x0:x1 + 1].swapaxes(0, 1)), ("bottom", al[::-1, x0:x1 + 1].T, a[::-1, x0:x1 + 1].swapaxes(0, 1))):
        hi, lo = B > 225, B > 20                                                        # from the first trace of the thing to its solid part
        f = np.where(hi.any(1), hi.argmax(1) - lo.argmax(1), 0)[int(.1 * len(B)):int(.9 * len(B))]
        ramp[name] = (f, B, C)
    out = []
    for name, (f, B, C) in ramp.items():
        side = (x1 - x0) if name in ("left", "right") else (y1 - y0); others = float(np.median([np.median(g[0]) for n, g in ramp.items() if n != name]))
        if (f > max(12, .03 * side)).mean() > .55 and np.median(f) > 3 * (others + 1):
            t = int(np.median(f)); z = C[:, :int((B > 20).argmax(1).min()) + 2 * t]; z = z[(z[..., 3] > 20) & (z[..., 3] < 225)][:, :3]
            if len(z) > 200 and z.std(0).max() > 9:
                out.append(("smear", f"its {name} side fades out over {t} px where the others need {others:.0f}"))
    return out


def cutout(a, place=None):
    out, al = [], a[..., 3]
    n, m = al.shape; solid = al > 128; g = lum(a)
    lab, k = nd.label(solid)
    if not k or a[solid][:, :3].std(0).max() < 9:                                       # one colour: a logo, a letter, a shadow
        return out
    size = np.bincount(lab.ravel())[1:]; big = size.max()
    main = lab == size.argmax() + 1
    ys, xs = np.where(main.any(1))[0], np.where(main.any(0))[0]
    y0, y1, x0, x1 = ys[0], ys[-1], xs[0], xs[-1]; h, w = y1 - y0 + 1, x1 - x0 + 1
    out += smear(a, x0, y0, x1, y1)
    if solid[y0:y1 + 1, x0:x1 + 1].mean() > .97:                                       # a print or a page, not a cut-out
        return out
    for name, line, full in (("top", main[y0:y0 + 3].all(0), w), ("left", main[:, x0:x0 + 3].all(1), h), ("right", main[:, x1 - 2:x1 + 1].all(1), h), ("bottom", main[y1 - 2:y1 + 1].all(0), w)):
        run = max((len(r) for r in re.findall("1+", "".join("1" if v else "0" for v in line))), default=0)
        at_border = {"top": y0 <= 2, "left": x0 <= 2, "right": x1 >= m - 3, "bottom": y1 >= n - 3}[name]
        if run > (.14 if at_border else .3) * full and run > 24:
            if name == "bottom":
                if not (place and len(place) > 2 and place[2] >= 1074):
                    out.append(("cut-foot", f"its foot is cut straight over {run / full:.0%} of its width: find the whole thing, or let the lower edge of the frame hide the cut"))
                continue
            out.append(("cut-flat", f"straight on the {name} over {run / full:.0%} of its side: the photo was cropped there"))
    d = nd.distance_transform_edt(np.pad(main, 1))[1:-1, 1:-1]
    r = max(1.5, min(h, w) / 400)
    rim, body = main & (d <= r), main & (d > 3 * r) & (d <= 7 * r)
    if rim.sum() > 200 and body.sum() > 200:
        near = nd.uniform_filter(np.where(body, g, 0), int(14 * r)) / np.maximum(nd.uniform_filter(body.astype(np.float32), int(14 * r)), 1e-3)
        ok = rim & (nd.uniform_filter(body.astype(np.float32), int(14 * r)) > .05); e = (g - near)[ok]
        if len(e) > 200:
            for word, s in (("light", (e > 45).mean()), ("dark", 0)):
                if s > .34:
                    out.append(("halo", f"a {word} line on {s:.0%} of the edge"))
    rest = [int(s) for s in size if 12 < s < .02 * big]
    if len(rest) > 6 or sum(rest) > .012 * big:
        out.append(("crumbs", f"{len(rest)} loose bits beside it"))
    hull = nd.binary_fill_holes(main); inner = nd.binary_erosion(hull, iterations=int(max(3, 4 * r)))
    gh = (inner & (al > 25) & (al < 225)).sum() / max(1, inner.sum())
    if gh > .05:
        out.append(("ghost", f"{gh:.0%} of the inside is see-through"))
    return out


def quality(a, place, full):
    out = []; m, n = full; long = max(n, m)
    if place:
        k = max(place[0] / m, place[1] / n)
        if k > 1.35:
            out.append(("small", f"{m}x{n} shown {place[0]:.0f}x{place[1]:.0f}: {k:.1f} times its size"))
    elif long < 450:
        out.append(("small", f"only {m}x{n}"))
    g = lum(a); hh, ww = g.shape
    if a.shape[2] == 4:
        g = np.where(a[..., 3] > 200, g, np.nan)
    if long > 1000:                                              # how much is lost when it goes through a third of its size
        f = 3; c = g[:hh // f * f, :ww // f * f]; s = c.reshape(hh // f, f, ww // f, f).mean((1, 3)); u = np.repeat(np.repeat(s, f, 0), f, 1)
        lost, whole = np.nanmean(np.abs(c - nd.uniform_filter(u, 3))), np.nanstd(c)
        if whole > 12 and lost / whole < .012:
            out.append(("soft", f"no fine detail for its {m}x{n} pixels: a smaller picture blown up, or out of focus"))
    dx = np.abs(np.diff(g, axis=1)); col = np.nanmean(dx, 0)
    if len(col) > 64:
        on = np.nanmean(col[7::8]); off = np.nanmean(np.delete(col, np.s_[7::8]))
        if on > 1.6 * off and on - off > 1.2:
            out.append(("blocky", "jpeg squares show"))
    return out


def one(p, place=None):
    try:
        im = Image.open(p); im.load()
    except Exception as e:                                                               # noqa: BLE001
        return [("broken", str(e)[:80])], None
    k = 1400 / max(im.size); im2 = im if k >= 1 else im.resize((int(im.width * k), int(im.height * k)), Image.BOX)
    al = "A" in im.getbands() or "transparency" in im.info
    a = np.asarray(im2.convert("RGBA" if al else "RGB")); alpha = al and (a[..., 3] < 20).mean() > .02
    out = cutout(a, place) if alpha else []
    c = im                                                       # the middle, at its own size: detail and jpeg squares are read there
    if k < 1:
        x, y = max(0, im.width // 2 - 700) // 8 * 8, max(0, im.height // 2 - 500) // 8 * 8; c = im.crop((x, y, min(im.width, x + 1400), min(im.height, y + 1000)))
    out += quality(np.asarray(c.convert("RGBA" if al else "RGB")), place, im.size)
    return out, im2.convert("RGBA")


def used(pr):
    """{file: the biggest size it is shown at, or None}; sizes come from the stills check when it has run (audit/_geometry.json)"""
    pr, out = Path(pr), {}
    docs = "".join(f.read_text(encoding="utf-8", errors="replace") for f in (pr / "compositions").glob("*.html"))
    for a in set(re.findall(r"assets/[\w./@%+-]+\.(?:png|jpe?g|webp)", docs)):
        if (pr / a).exists():
            out[pr / a] = None
    geo = pr / "audit" / "_geometry.json"

    def walk(x):
        if isinstance(x, dict):
            f = pr / str(x.get("src") or "")
            if x.get("src") and x.get("box") and f in out and not x.get("video"):
                b = x["box"]; w = [abs(b[2] - b[0]), abs(b[3] - b[1]), max(b[1], b[3])]; o = out[f]
                out[f] = w if o is None else (w if w[0] > o[0] else o)[:2] + [min(w[2], o[2])]          # [2] = the highest place its foot is seen at
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    if geo.exists():
        walk(json.loads(geo.read_text(encoding="utf-8")))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="+"); ap.add_argument("--used", action="store_true"); ap.add_argument("--kit"); ap.add_argument("--out"); a = ap.parse_args()
    kit = {f.name for f in Path(a.kit).rglob("*")} if a.kit else set()
    F = {}
    for w in a.what:
        w = Path(w)
        F.update(used(w) if a.used else {f: None for f in (sorted(w.rglob("*")) if w.is_dir() else [w]) if f.suffix.lower() in EXT})
    F = {f: v for f, v in F.items() if f.name not in kit}
    with ThreadPoolExecutor(4) as ex:
        R = dict(zip(F, ex.map(lambda f: one(f, F[f]), F)))
    bad = [(f, r, im) for f, (r, im) in R.items() if r]
    lines = [f"- look {f.name}: " + "; ".join(f"{k} ({w})" for k, w in r) for f, r, _ in bad] + ["", f"{len(F)} pictures, {len(bad)} to look at"]
    print("\n".join(lines))
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True); (Path(a.out) / "CLEAN.md").write_text("\n".join(["# Are the pictures clean (R30)", ""] + lines) + "\n", encoding="utf-8")
    if a.out and bad:
        W, H = 460, 400; cols = 4; rows = -(-len(bad) // cols); s = Image.new("RGB", (W * cols, H * rows), "#222"); d = ImageDraw.Draw(s)
        for i, (f, r, im) in enumerate(bad):
            x, y = i % cols * W, i // cols * H; bg = Image.new("RGB", (W - 10, H - 70), "#1faa4b")
            if im:
                im.thumbnail((W - 10, H - 70)); bg.paste(im, ((W - 10 - im.width) // 2, (H - 70 - im.height) // 2), im)
            s.paste(bg, (x + 5, y + 5)); d.text((x + 8, y + H - 62), f.name[:44], fill="#fff", font_size=18); d.text((x + 8, y + H - 38), ", ".join(k for k, _ in r)[:46], fill="#ffd23c", font_size=20)
        s.save(Path(a.out) / "clean.jpg", quality=88); print(Path(a.out) / "clean.jpg")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
