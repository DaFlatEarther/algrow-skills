#!/usr/bin/env python3
"""clip_facts.py - what a program can see in a cut clip: the same shot in two scenes, a picture that hardly changes, a logo that stays in a corner. Nothing is decoded: it reads the strip that
clip_index.py has made of every clip (mat/strips/NAME.jpg, 12 moments), a few milliseconds a clip. `film.py go` asks it (assets/film_starter/drafts.py): hints in plain words, nothing stops.

    python clip_facts.py FILM NAME ...          prints them
    strip(FILM/mat/strips/NAME.jpg, seconds)    -> [(second, grey picture)] of the 12 moments, or []
    prints(S), moves(S), corner(S), same(A, B)"""
import json
import sys
from functools import lru_cache
from pathlib import Path

W, H, COLS, MANY, TOP = 266, 150, 6, 12, 22            # as clip_index.py lays its grid


@lru_cache(600)
def _read(file, stamp):
    import numpy as np
    from PIL import Image
    with Image.open(file) as im:
        a = np.asarray(im.convert("L"))
    rows = MANY // COLS
    if a.shape != (TOP + rows * H, COLS * W):
        return ()
    return tuple(a[TOP + k // COLS * H:TOP + (k // COLS + 1) * H, k % COLS * W:(k % COLS + 1) * W] for k in range(MANY))


def strip(file, seconds):
    """the 12 moments lie at (k + .5) / 12 of the clip"""
    try:
        P = _read(str(file), Path(file).stat().st_mtime_ns)
    except (OSError, ValueError):
        return []
    return [((k + .5) / MANY * seconds, p) for k, p in enumerate(P)]


def prints(S):
    """[(second, 240 signs, lit)]: lighter or darker than the neighbour, on 16 x 16 fields without the label. A flat or dark picture is not lit: it is like any other"""
    import numpy as np
    from PIL import Image
    out = []
    for t, p in S:
        g = np.asarray(Image.fromarray(p[17:]).resize((17, 16), Image.BOX)).astype(int)
        out.append((t, (np.diff(g, axis=1) > 0).reshape(-1), float(np.abs(np.diff(g, axis=1)).mean()) > 5))
    return out


def same(A, B, most=30):
    """how many moments of clip A have a twin in clip B (prints of the seconds that are seen)"""
    return sum(any(lit and lit2 and int((x != y).sum()) <= most for _, y, lit2 in B) for _, x, lit in A)


def moves(S):
    """how much the picture changes in a second, 0 = a photo; the grain of a film is about 1"""
    import numpy as np
    from PIL import Image
    g = [np.asarray(Image.fromarray(p[17:]).resize((66, 33), Image.BOX)).astype(float) for _, p in S]
    return float(np.abs(g[-1] - g[0]).mean()) if len(g) > 1 else None


def corner(S):
    """"top right", ... when small sharp things stay at their place in ONE corner while all the rest of the picture moves: the logo of a station, a name of a channel. "" = nothing seen"""
    import numpy as np
    if len(S) < 6:
        return ""
    a = np.stack([p for _, p in S]).astype(int)
    if np.median(np.abs(np.diff(a, axis=0)).mean(axis=(1, 2))) < 7:                 # the picture hardly moves: everything stays at its place
        return ""
    e = np.maximum(np.abs(np.diff(a, axis=2, prepend=a[:, :, :1])), np.abs(np.diff(a, axis=1, prepend=a[:, :1])))
    e[:, :18, :44] = 0                                                              # the label of the strip
    k = len(e) // 6                                                                 # an edge in all but one or two of the moments, at the same brightness
    stays = np.partition(e, k, axis=0)[k] > 15
    rows, cols = np.nonzero(stays)
    if not len(rows):
        return ""
    v = a[:, rows, cols]
    keep = (np.abs(v - np.median(v, axis=0)) < 30).mean(axis=0) > .8
    stays[rows[~keep], cols[~keep]] = False
    stays[:3], stays[-3:], stays[:, :3], stays[:, -3:] = False, False, False, False
    every, out = int(stays.sum()), []
    for name, y, x in (("top left", slice(0, 40), slice(0, 80)), ("top right", slice(0, 40), slice(W - 80, W)), ("bottom left", slice(H - 40, H), slice(0, 80)), ("bottom right", slice(H - 40, H), slice(W - 80, W))):
        n = int(stays[y, x].sum())
        if n >= 14 and n > .7 * every:
            out.append(name)
    return out[0] if len(out) == 1 else ""


if __name__ == "__main__":
    for name in sys.argv[2:]:
        f = Path(sys.argv[1]) / "mat" / "strips" / f"{name}.jpg"
        long_ = json.loads((f.parent / "data" / f"{name}.json").read_text(encoding="utf-8"))["len"]
        s = strip(f, long_)
        print(name, long_, "s, changes", moves(s), "| corner:", corner(s) or "nothing")
