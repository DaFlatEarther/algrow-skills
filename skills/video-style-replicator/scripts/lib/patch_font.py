"""One detail of an open font changed, saved as a renamed copy: the kit's own face, so that no device needs its own tracking.

    python analyze.py text patch FONT.ttf [FONT-Bold.ttf ...] --name "Kit Mono" --out project/assets
        [--map 0=O] [--foot 1] [--track upper=26,digit=34,lower=4,space=34] [--weight 600]

--map A=B    the letter A is drawn as B (a plain zero: 0=O)
--foot 1     a flat foot under the 1, as thick as the font's hyphen (.ttf only)
--track      extra space after capitals, digits, small letters (with their signs) and the space, in thousandths of the size
--weight     one weight of a variable font, as a file of its own
Only for fonts under an open licence (OFL, Apache): the OFL asks for another name, so --name is required and may not be the
old one; copyright and licence lines stay in the file. Compare again after it: `analyze.py text font ... --font-dir DIR`.
Needs: fonttools."""
import argparse
import re
import sys
from pathlib import Path


def patch(src, name, out, maps, foot, track, weight):
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    f = TTFont(src); names = f["name"]
    old = names.getDebugName(16) or names.getDebugName(1) or ""
    lic = f"{names.getDebugName(13) or ''} {names.getDebugName(14) or ''}"
    if not re.search(r"open font|\bOFL\b|apache", lic, re.I):
        print(f"WARNING {src.name}: its licence line does not say OFL or Apache ({lic.strip()[:80] or 'none'}): check that it may be changed")
    if old.lower().replace(" ", "") == name.lower().replace(" ", ""):
        sys.exit("give it another --name: the licence keeps the old one for the original")
    if weight and "fvar" in f:
        from fontTools.varLib.instancer import instantiateVariableFont
        f = instantiateVariableFont(f, {ax.axisTag: (weight if ax.axisTag == "wght" else ax.defaultValue) for ax in f["fvar"].axes}); names = f["name"]
    elif "fvar" in f:
        sys.exit(f"{src.name} is a variable font: say which --weight")
    up = f["head"].unitsPerEm; cm = f.getBestCmap(); hm = f["hmtx"]; gs = f.getGlyphSet()

    def bounds(ch):
        b = BoundsPen(gs); gs[cm[ord(ch)]].draw(b); return b.bounds
    if foot:
        if "glyf" not in f:
            sys.exit("--foot needs a .ttf")
        g = cm[ord(foot)]; x0, _, x1, _ = bounds(foot); h = bounds("-"); th = h[3] - h[1]; adv = hm[g][0]
        pen = TTGlyphPen(gs); gs[g].draw(pen)
        a, z = round(max(.03 * up, x0 - up * .02)), round(min(adv - .02 * up, x1 + up * .115))
        pen.moveTo((a, 0)); pen.lineTo((a, th)); pen.lineTo((z, th)); pen.lineTo((z, 0)); pen.closePath()
        f["glyf"][g] = pen.glyph(); hm[g] = (adv, a)
    sets = {"upper": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "digit": "0123456789$%", "lower": "abcdefghijklmnopqrstuvwxyz.,;:'\"!?-()>/&\u2019\u201c\u201d\u2026", "space": " "}
    done = set()
    for k, v in track.items():
        if k not in sets:
            sys.exit(f"--track knows {', '.join(sets)}, not {k}")
        for ch in sets[k]:
            g = cm.get(ord(ch))
            if g and g not in done:
                done.add(g); hm[g] = (max(0, hm[g][0] + round(v * up / 1000)), hm[g][1])
    for a, b in maps:
        if ord(b) not in cm:
            sys.exit(f"the font has no {b!r}")
        for t in f["cmap"].tables:
            if ord(a) in t.cmap:
                t.cmap[ord(a)] = cm[ord(b)]
    style = (f"w{weight}" if weight else src.stem.rsplit("-", 1)[-1] if "-" in src.stem else "Regular")
    ps = re.sub(r"[^A-Za-z0-9]", "", name) + "-" + style
    for n in names.names:
        if n.nameID in (1, 16): n.string = name
        elif n.nameID in (3, 4, 6, 25): n.string = ps
    p = Path(out) / f"{ps}.ttf" if "glyf" in f else Path(out) / f"{ps}.otf"
    p.parent.mkdir(parents=True, exist_ok=True); f.save(p); print(f"-> {p}  (from {old}; font-family \"{name}\")"); return p


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyze.py text patch", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fonts", nargs="+", type=Path); ap.add_argument("--name", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--map", action="append", default=[]); ap.add_argument("--foot"); ap.add_argument("--track", default=""); ap.add_argument("--weight", type=float)
    a = ap.parse_args(argv)
    try:
        import fontTools  # noqa: F401
    except ImportError:
        sys.exit("text patch needs fonttools: pip install fonttools")
    maps = [tuple(m.split("=", 1)) for m in a.map]
    if any(len(m) != 2 or len(m[0]) != 1 or len(m[1]) != 1 for m in maps):
        sys.exit("--map takes one letter for another, like 0=O")
    track = {k.strip(): float(v) for k, v in (x.split("=") for x in a.track.split(",") if x.strip())}
    for f in a.fonts:
        patch(f, a.name, a.out, maps, a.foot, track, a.weight)
    return 0


if __name__ == "__main__":
    sys.exit(main())
