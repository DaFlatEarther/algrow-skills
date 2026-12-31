#!/usr/bin/env python3
"""
Measure the on-screen text of a reference video from its pixels: caption timing, text size, font, colours.

    python analyze.py text cards VIDEO --out DIR [--band 0.70,0.92] [--transcript transcript.json]
                                    [--start 0] [--end 60] [--fps 30] [--thresh 40]
    python analyze.py text font  VIDEO --at 12.4 --box 0.20,0.78,0.60,0.10 --text "THE WORDS SHOWN" --out DIR
                                    [--fonts "Montserrat,Poppins,Anton"] [--font-dir DIR] [--polarity auto|light|dark]
                                    [--line "31.0;0.10,0.40,0.50,0.08;Another line" ...]
    python analyze.py text patch FONT.ttf --name "Kit Mono" --out DIR [--map 0=O] [--foot 1] [--track upper=26,digit=34]
    python analyze.py text boxes VIDEO --at 12.4 --out DIR
    python analyze.py text typeon VIDEO --start 9.2 --end 10.6 --box 0.30,0.08,0.40,0.12 --out DIR [--text "LA VIE D'UN"]

cards  Caption cards over time. A card = a run of frames where the text in the caption band stays the same.
       --band y0,y1 (fractions of the frame height); without it the band is found automatically: the rows where
       text-like ink appears and changes most often. Per card: start / end (frame and s), ink box (x,y,w,h
       fractions of the frame), lines, line height and core height (% of frame height; the core is the dense
       middle of a line: about the cap height for ALL CAPS, the x-height for lower case), entry (hard or fade,
       with the fade length), whether words build up inside the card, and a highlighted word colour if a
       coloured part of the text moves inside the card. With --transcript (analyze.py --transcribe output) also
       the words of each card and the card start minus the first word start (ms, negative = card comes early).
       Writes DIR/cards.json and DIR/cards.jpg (one strip per card: view it to check the cards).
font   Which font is it. Measures the text in --box at --at (cap height, x-height, stroke width, ink width),
       renders --text in each candidate font (and weight) at the same height with Pillow, and scores the
       match: soft F1 of the ink masks after the best shift (+-3 px) and scale (+-4 %), the letter spacing it
       needed, and the stroke ratio. Fonts come from the public Google Fonts repo on GitHub, downloaded once to
       ~/.cache/video-style-replicator/fonts (or give --font-dir with .ttf/.otf files). Use "|" in --text for a
       line break. --line "AT;BOX;TEXT" adds a line of the same face from another moment: compare on THREE lines
       that hold M, I, i, l, t, 0 and 1 between them, else a sister face wins (it says which are missing). When all
       letters advance equally, monospaced faces are tried. Writes DIR/font.json and DIR/font_match.jpg (reference on top, best candidates below, side by
       side for every line: reference, candidate, overlay: green = reference only, magenta = candidate only, white = both).
patch  One detail changed in a renamed copy of an open font (a plain zero, a foot under the 1, spacing): lib/patch_font.py.
boxes  Every text block on one frame: box, height %, text colour, background colour and whether the text sits
       on a box. Writes DIR/boxes.json and DIR/boxes.jpg (numbered boxes drawn on the frame).
typeon Text typed on letter by letter (or word by word): finds the letters in the box on the last frame, the
       frame where each one appears (half of its final ink there) and how long each takes to grow in, in
       reading order. Gives characters per second, frames per letter, the mode (per letter / per word / all at
       once / a wipe), the pause at word gaps and each letter's own grow time. With --text the character count
       is checked, and a reveal front (columns) is used when the letters touch. Writes DIR/typeon.json and
       DIR/typeon.jpg (letters numbered with their appearance frame; view it).

Font candidates: without --fonts, the reference ink is classified first (serif cue: stroke contrast thick /
thin and serif feet at the baseline, then a quick probe render of one sans and one serif): serif ink is
matched against serif, slab and a few sans controls (EB Garamond, Libre Caslon, Gelasio, Playfair, Merriweather,
Lora, Cormorant, Georgia, Roboto Slab ...), sans ink against sans and display faces (Arial / Liberation Sans =
the libass default, Nunito, Oswald, Anton, Bebas Neue ...). Italic: the slant is measured (shear that makes the
strokes most vertical); from about 6 degrees the italic faces are tried and each upright face is also slanted
by the measured angle ("oblique"). Small text (under ~48 px tall) is upscaled before it is measured.
--transcript takes analyze.py's transcript.json, plain whisper / faster-whisper JSON (segments with or without
words), {"words": [...]}, a bare word list, whisper.cpp -oj or [[start, end, text]] subtitles, as they are.

Pixels only: there is no OCR, so the tool does not read the words; give --text for the font match.
Needs ffmpeg / ffprobe on PATH, numpy, opencv-python, Pillow. Fonts need internet once (no account, no key).
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import cv2
import numpy as np

DEFAULT_FONTS = ("Montserrat,Poppins,Inter,Roboto,Open Sans,Lato,Oswald,Anton,Bebas Neue,Raleway,"
                 "Nunito,League Spartan,Archivo Black,Bangers,Roboto Condensed")      # sans + display (as before)
SANS_FONTS = ("Arial,Liberation Sans,Roboto,Open Sans,Montserrat,Poppins,Inter,Lato,Nunito,Raleway,League Spartan,"
              "Source Sans 3,Oswald,Anton,Bebas Neue,Archivo Black,Bangers,Roboto Condensed")
SERIF_FONTS = ("EB Garamond,Libre Caslon Text,Gelasio,Georgia,Playfair Display,Merriweather,Lora,Cormorant Garamond,"
               "Crimson Text,PT Serif,Libre Baskerville,Source Serif 4,Noto Serif,Times New Roman,Roboto Slab,Arvo,"
               "Zilla Slab")
MONO_FONTS = ("Roboto Mono,IBM Plex Mono,JetBrains Mono,Source Code Pro,Fira Mono,Space Mono,DM Mono,Inconsolata,Ubuntu Mono,"
              "Cousine,Courier Prime,Red Hat Mono,Geist Mono,Iosevka Charon Mono,Iosevka Charon,Share Tech Mono,Overpass Mono,"
              "Anonymous Pro,Special Elite")
TELL = "MIilt01"                                 # the letters that tell sister faces apart
SERIF_CONTROLS = "Arial,Roboto,Oswald"           # a few sans in a serif run, so a wrong cue still shows
SANS_CONTROLS = "Gelasio,EB Garamond,Roboto Slab"
# system fonts (Windows / Linux / macOS file names) with a metric-compatible Google Fonts stand-in
SYSTEM_FONTS = {
    "arial": ([("arial.ttf", 400, False), ("arialbd.ttf", 700, False), ("ariali.ttf", 400, True), ("arialbi.ttf", 700, True),
               ("LiberationSans-Regular.ttf", 400, False), ("LiberationSans-Bold.ttf", 700, False),
               ("LiberationSans-Italic.ttf", 400, True), ("LiberationSans-BoldItalic.ttf", 700, True),
               ("Arial.ttf", 400, False), ("Arial Bold.ttf", 700, False), ("Arial Italic.ttf", 400, True)], "Arimo"),
    "liberationsans": ([("LiberationSans-Regular.ttf", 400, False), ("LiberationSans-Bold.ttf", 700, False),
                        ("LiberationSans-Italic.ttf", 400, True), ("LiberationSans-BoldItalic.ttf", 700, True)], "Arimo"),
    "georgia": ([("georgia.ttf", 400, False), ("georgiab.ttf", 700, False), ("georgiai.ttf", 400, True),
                 ("georgiaz.ttf", 700, True), ("Georgia.ttf", 400, False), ("Georgia Bold.ttf", 700, False),
                 ("Georgia Italic.ttf", 400, True)], "Gelasio"),
    "timesnewroman": ([("times.ttf", 400, False), ("timesbd.ttf", 700, False), ("timesi.ttf", 400, True),
                       ("timesbi.ttf", 700, True), ("LiberationSerif-Regular.ttf", 400, False),
                       ("LiberationSerif-Bold.ttf", 700, False), ("LiberationSerif-Italic.ttf", 400, True),
                       ("Times New Roman.ttf", 400, False)], "Tinos"),
}
SYSTEM_DIRS = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts/truetype/liberation"),
               Path("/usr/share/fonts/truetype/liberation2"), Path("/usr/share/fonts/liberation"),
               Path("/usr/share/fonts/truetype/msttcorefonts"), Path("/Library/Fonts"),
               Path("/System/Library/Fonts/Supplemental"), Path.home() / ".fonts"]
FONT_CACHE = Path.home() / ".cache" / "video-style-replicator" / "fonts"
UA = {"User-Agent": "video-style-replicator-font-fetch"}


# ================================================================ helpers
def r3(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 3)


def odd(n):
    n = int(round(n))
    return max(3, n | 1)


def to_hex(rgb):
    return "%02X%02X%02X" % tuple(int(round(max(0, min(255, c)))) for c in rgb)


def stats(vals, nd=3):
    v = [x for x in vals if x is not None]
    if not v:
        return None
    a = np.asarray(v, float)
    return {"median": round(float(np.median(a)), nd), "p10": round(float(np.percentile(a, 10)), nd),
            "p90": round(float(np.percentile(a, 90)), nd), "n": len(v)}


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-print_format", "json",
                        "-show_streams", "-show_format", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:300]}")
    d = json.loads(r.stdout)
    if not d.get("streams"):
        sys.exit("no video stream")
    v = d["streams"][0]
    num, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    if not (5 <= fps <= 120):
        fps = 30.0
    w, h = int(v["width"]), int(v["height"])
    for sd in v.get("side_data_list", []) or []:
        if abs(int(sd.get("rotation", 0) or 0)) in (90, 270):
            w, h = h, w
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    return {"w": w, "h": h, "fps": fps, "duration": dur}


def frames(path, start, dur, fps, vf, out_w, out_h):
    """Yield RGB frames (out_h x out_w x 3 uint8) from ffmpeg at a constant fps."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start > 0:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-an", "-sn", "-vf", f"fps={fps:.5f},{vf}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=out_w * out_h * 3 * 4)
    n = out_w * out_h * 3
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(out_h, out_w, 3)
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


def grab(path, t):
    """One full-resolution RGB frame at time t."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0, t):.3f}", "-i", str(path),
                        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    img = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
    if img is None:
        sys.exit(f"could not read a frame at {t}s")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def luma(rgb):
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


# ================================================================ ink and text lines
def ink(gray, k, thresh):
    """Pixels far from the local median: strokes of text (and other sharp detail). Returns mask, |diff|, sign."""
    med = cv2.medianBlur(gray, k)
    diff = cv2.absdiff(gray, med)
    return diff > thresh, diff, gray > med


def text_lines(mask, fh, diff=None, thresh=40, min_letters=2):
    """Keep the ink that looks like letters and group it into text lines.
    mask: bool image, fh: full frame height in this image's pixel scale, diff: |pixel - local median| (for the
    contrast test). Returns (letter mask, list of line boxes (x, y, w, h, n_letters))."""
    m8 = mask.astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m8, connectivity=8)
    if n <= 1:
        return np.zeros_like(mask), []
    x, y, w, h, a = st[:, 0], st[:, 1], st[:, 2], st[:, 3], st[:, 4]
    fill = a / np.maximum(1, w * h)
    W = mask.shape[1]
    keep = ((h >= 0.008 * fh) & (h <= 0.22 * fh) & (a >= max(4, (0.003 * fh) ** 2))
            & (w <= 14 * h) & (w <= 0.85 * W)
            & ~((fill > 0.88) & (np.minimum(w, h) > 0.035 * fh))      # solid blobs
            & ~((fill < 0.13) & (np.maximum(w, h) > 0.03 * fh))        # hollow frames (box outlines)
            & ~((h < 0.02 * fh) & (w > 6 * h))                         # rules / underlines
            & ~((w < 0.01 * fh) & (h > 8 * np.maximum(w, 1))))         # thin verticals (edges)
    keep[0] = False
    if not keep.any():
        return np.zeros_like(mask), []
    contrast = None
    if diff is not None:      # mean distance from the local median, per component
        contrast = np.bincount(lab.ravel(), weights=diff.ravel().astype(np.float64), minlength=n) / np.maximum(1, a)
    letters = keep[lab]
    # join letters into lines: each letter paints a bar over the middle of its height, widened by half its
    # height on both sides; letters of one line (same size, same baseline) touch, other lines do not
    canvas = np.zeros(mask.shape, np.uint8)
    idx = np.where(keep)[0]
    for j in idx:
        hj = int(h[j])
        pad = max(1, int(0.45 * hj))
        cv2.rectangle(canvas, (int(x[j]) - pad, int(y[j] + 0.25 * hj)), (int(x[j] + w[j]) + pad, int(y[j] + 0.75 * hj)),
                      1, -1)
    n2, lab2 = cv2.connectedComponents(canvas, connectivity=4)
    owner = np.zeros(n, np.int64)
    owner[idx] = lab2[np.clip((y[idx] + h[idx] // 2), 0, mask.shape[0] - 1), np.clip(x[idx] + w[idx] // 2, 0, W - 1)]
    order = np.argsort(owner[idx], kind="stable")
    kept_idx = idx[order]
    groups = np.split(kept_idx, np.flatnonzero(np.diff(owner[kept_idx])) + 1)
    lines = []
    for members in groups:
        if len(members) == 0:
            continue
        hs, ws = h[members], w[members]
        n_let = len(members)
        x0 = int(x[members].min()); x1 = int((x[members] + ws).max())
        y0 = int(y[members].min()); y1 = int((y[members] + hs).max())
        lw, lh = x1 - x0, y1 - y0
        widest = ws.max()
        if n_let < min_letters and not (widest > 1.6 * hs.max()):
            continue
        if lh < 0.01 * fh or lw < 1.2 * lh:
            continue
        med_h = float(np.median(hs))
        if n_let >= 3:
            # letters of a line share a size and a baseline
            if np.median(np.abs(hs - med_h)) > 0.3 * med_h:
                continue
            bottoms = y[members] + hs
            if np.median(np.abs(bottoms - np.median(bottoms))) > 0.25 * med_h:
                continue
        mf = float(np.median(fill[members]))
        if not (0.12 <= mf <= 0.85):
            continue
        if contrast is not None:
            c = float(np.average(contrast[members], weights=a[members]))
            if c < thresh + 25 + (15 if n_let < 3 else 0):
                continue
        lines.append((x0, y0, lw, lh, n_let))
    if lines:
        line_mask = np.zeros_like(mask)
        for (lx, ly, lw, lh, _) in lines:
            line_mask[ly:ly + lh, lx:lx + lw] = True
        letters = letters & line_mask
    else:
        letters = np.zeros_like(mask)
    return letters, lines


def polar_lines(gray, fh, thresh, sdiv):
    """Text lines in the light ink and in the dark ink separately (so the fill of outlined text separates into
    letters), merged. Returns (letter mask, lines, |diff|)."""
    med = cv2.medianBlur(gray, odd(fh / sdiv))
    g16, m16 = gray.astype(np.int16), med.astype(np.int16)
    diff = cv2.absdiff(gray, med)
    out, letters = [], np.zeros(gray.shape, bool)
    for m in (g16 - m16 > thresh, m16 - g16 > thresh):
        let, lines = text_lines(m, fh, diff, thresh)
        for l in sorted(lines, key=lambda l: -l[4]):
            x, y, w, h, _ = l
            clash = [o for o in out if min(x + w, o[0] + o[2]) - max(x, o[0]) > 0
                     and min(y + h, o[1] + o[3]) - max(y, o[1]) > 0]
            if clash:
                continue
            out.append(l)
            letters[y:y + h, x:x + w] |= let[y:y + h, x:x + w]
    return letters, out, diff


def detect_text(gray, fh, thresh, scales=(20, 40, 12)):
    """Text lines at several local-median kernel sizes (fh/20 first; fh/40 finds small labels in tight boxes,
    fh/12 keeps the thick strokes of big titles whole). A line is taken from the first size that finds it.
    Returns (letter mask, lines, |diff| at the first size)."""
    out, letters, diff0 = [], np.zeros(gray.shape, bool), None
    for sdiv in scales:
        let, lines, diff = polar_lines(gray, fh, thresh, sdiv)
        if diff0 is None:
            diff0 = diff
        for l in lines:
            x, y, w, h, _ = l
            if any(min(x + w, o[0] + o[2]) - max(x, o[0]) > 0 and min(y + h, o[1] + o[3]) - max(y, o[1]) > 0
                   for o in out):
                continue
            out.append(l)
            letters[y:y + h, x:x + w] |= let[y:y + h, x:x + w]
    return letters, out, diff0


def row_lines(mask):
    """Split a text mask into lines by its row projection. Returns list of (y0, y1, core0, core1)."""
    prof = mask.sum(1).astype(float)
    if prof.max() <= 0:
        return []
    sm = np.convolve(prof, np.ones(3) / 3, "same")
    on = sm > 0.06 * sm.max()
    out, y = [], 0
    H = len(on)
    while y < H:
        if on[y]:
            y0 = y
            while y < H and on[y]:
                y += 1
            seg = prof[y0:y]
            if (y - y0) >= 3 and seg.sum() > 0:
                # split a run that holds two lines touching through descenders: deep valley in the middle
                out.append((y0, y))
        else:
            y += 1
    res = []
    for (y0, y1) in out:
        seg = prof[y0:y1]
        pk = seg.max()
        core = np.where(seg >= 0.4 * pk)[0]
        res.append((y0, y1, y0 + int(core.min()), y0 + int(core.max()) + 1))
    # drop slivers (accents, dots) much smaller than the biggest line
    if res:
        big = max(r[1] - r[0] for r in res)
        res = [r for r in res if (r[1] - r[0]) >= 0.35 * big]
    return res


def mask_box(mask):
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)


# ================================================================ cards
def find_band(path, info, fps_s, thresh, start, dur):
    """Rows where caption-like text sits: text lines that hold still from one sample to the next AND change
    content often. Moving text (pages, maps, credits) is rarely still; logos and labels rarely change."""
    sc = min(1.0, 640 / max(info["w"], info["h"]))
    ow, oh = int(info["w"] * sc) // 2 * 2, int(info["h"] * sc) // 2 * 2
    k = odd(oh / 20)
    fps_s = min(fps_s, 900 / max(1.0, dur))           # at most ~900 samples
    still = np.zeros(oh)
    change = np.zeros(oh)
    prev = None
    n = 0
    one = np.ones((3, 3), np.uint8)
    contrib = []
    changed_prev = np.zeros(oh, bool)
    for rgb in frames(path, start, dur, fps_s, f"scale={ow}:{oh}", ow, oh):
        let, lines, diff = polar_lines(luma(rgb), oh, thresh, 20)
        changed_now = np.zeros(oh, bool)
        if prev is not None:
            dp = cv2.dilate(prev.astype(np.uint8), one) > 0
            dn = cv2.dilate(let.astype(np.uint8), one) > 0
            for (lx, ly, lw, lh, nl) in lines:
                cur = let[ly:ly + lh, lx:lx + lw]
                old = prev[ly:ly + lh, lx:lx + lw]
                kept_new = (dp[ly:ly + lh, lx:lx + lw] & cur).sum() / max(1, cur.sum())
                kept_old = (dn[ly:ly + lh, lx:lx + lw] & old).sum() / max(1, old.sum()) if old.sum() else 0.0
                if kept_new > 0.85 and kept_old > 0.85:
                    still[ly:ly + lh] += 1
                    contrib.append((ly, lh))
                    # a change counts only when the new text then holds still (flicker does not)
                    hit = changed_prev[ly:ly + lh]
                    if hit.any():
                        change[ly:ly + lh] += 1
                        changed_prev[ly:ly + lh] = False
                elif kept_new < 0.5:
                    changed_now[ly:ly + lh] = True
        changed_prev = changed_now
        prev = let
        n += 1
    score = np.sqrt(still * change)
    if n < 3:
        return None, {}
    sm = np.convolve(score, np.ones(odd(oh * 0.03)) / odd(oh * 0.03), "same")
    peak = int(np.argmax(sm))
    if sm[peak] < max(2, 0.06 * n):
        return None, {"samples": n, "peak_changes": r3(sm[peak])}
    # the band = where the lines that make the peak sit (10th-90th percentile of their tops and bottoms)
    at = np.array([(ly, ly + lh) for (ly, lh) in contrib if ly <= peak < ly + lh], float)
    if len(at) >= 3:
        lo, hi = np.percentile(at[:, 0], 10), np.percentile(at[:, 1], 90)
        lh = float(np.median(at[:, 1] - at[:, 0]))
    else:
        lo, hi, lh = peak - 0.03 * oh, peak + 0.03 * oh, 0.05 * oh
    pad = 0.6 * lh
    y0 = max(0.0, (lo - pad) / oh)
    y1 = min(1.0, (hi + pad) / oh)
    if y1 - y0 < 0.10:
        c = (y0 + y1) / 2
        y0, y1 = max(0.0, c - 0.05), min(1.0, c + 0.05)
    prof = (sm / max(1e-9, sm.max()))
    return (y0, y1), {"samples": n, "peak_row": r3(peak / oh), "score_at_peak": r3(sm[peak]),
                      "still_at_peak": int(still[peak]), "changes_at_peak": int(change[peak]),
                      "changes_per_min": r3(change[peak] / max(1e-6, n / fps_s / 60)),
                      "row_profile_20": [r3(v) for v in prof[:: max(1, oh // 20)]]}


def _ts(v):
    """seconds from a number or an 'HH:MM:SS,mmm' string"""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"(?:(\d+):)?(\d+):(\d+(?:[.,]\d+)?)$", str(v).strip())
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3).replace(",", "."))
    try:
        return float(v)
    except ValueError:
        return None


def _norm_word(w):
    if isinstance(w, (list, tuple)) and len(w) >= 3:          # [start, end, text]
        return {"s": _ts(w[0]), "e": _ts(w[1]), "w": str(w[2])}
    if not isinstance(w, dict):
        return None
    s_ = w.get("s", w.get("start", w.get("from")))
    e_ = w.get("e", w.get("end", w.get("to")))
    if isinstance(w.get("offsets"), dict):                    # whisper.cpp -oj: milliseconds
        s_, e_ = w["offsets"].get("from", 0) / 1000.0, w["offsets"].get("to", 0) / 1000.0
    elif isinstance(w.get("timestamps"), dict) and s_ is None:
        s_, e_ = w["timestamps"].get("from"), w["timestamps"].get("to")
    txt = w.get("w", w.get("word", w.get("text", "")))
    return {"s": _ts(s_), "e": _ts(e_), "w": str(txt).strip()}


def _spread(seg):
    """a segment without word timings: its words spread evenly over its time"""
    toks = str(seg["w"]).split()
    if not toks or seg["s"] is None or seg["e"] is None:
        return []
    d = (seg["e"] - seg["s"]) / len(toks)
    return [{"s": seg["s"] + i * d, "e": seg["s"] + (i + 1) * d, "w": t} for i, t in enumerate(toks)]


def load_words(p):
    """Word timings from analyze.py transcript.json ({segments: [{words: [{w, s, e}]}]}), openai-whisper /
    faster-whisper JSON ({segments: [{start, end, text, words: [{word, start, end}]}]}, words optional),
    {"words": [...]}, a bare list of words, whisper.cpp -oj ({transcription: [{offsets: {from, to}, text}]}) or
    subtitles [[start, end, text], ...]. Returns [{"s", "e", "w"}] sorted by start."""
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    out = []
    if isinstance(d, dict):
        if d.get("words"):
            out = [_norm_word(w) for w in d["words"]]
        else:
            segs = d.get("segments") or d.get("transcription") or d.get("chunks") or []
            for sg in segs:
                ws = sg.get("words") if isinstance(sg, dict) else None
                if ws:
                    out += [_norm_word(w) for w in ws]
                else:
                    n = _norm_word(sg)
                    if n:
                        if isinstance(sg, dict) and isinstance(sg.get("timestamp"), (list, tuple)):
                            n["s"], n["e"] = _ts(sg["timestamp"][0]), _ts(sg["timestamp"][1])
                        out += _spread(n)
    elif isinstance(d, list):
        for w in d:
            n = _norm_word(w)
            if n is None:
                continue
            if len(str(n["w"]).split()) > 1:                    # a subtitle line: spread its words
                out += _spread(n)
            else:
                out.append(n)
    out = [w for w in out if w and w.get("s") is not None and w.get("e") is not None and str(w.get("w", "")).strip()]
    return sorted(out, key=lambda w: w["s"])


def cards_mode(a):
    info = probe(a.video)
    W, H = info["w"], info["h"]
    start = a.start or 0.0
    dur = (a.end - start) if a.end else max(0.0, info["duration"] - start)
    fps = a.fps or min(info["fps"], 30.0)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    band_info = {}
    if a.band:
        y0, y1 = [float(v) for v in a.band.split(",")]
        band_src = "given"
    else:
        band, band_info = find_band(a.video, info, 10.0, a.thresh, start, dur)
        if band is None:
            y0, y1 = 0.62, 0.95
            band_src = "default (no caption band found: text in this video rarely changes in one place)"
        else:
            y0, y1 = band
            band_src = "auto"
            if band_info.get("changes_per_min", 0) < 45:
                band_src = ("auto, WEAK: text there changes only %.0f times/min (burnt-in captions give 60+): "
                            "probably labels, not captions; check cards.jpg" % band_info["changes_per_min"])
    print(f"band {y0:.3f}-{y1:.3f} ({band_src})")

    sc = min(1.0, 960 / max(W, H))
    fw, fh = int(W * sc) // 2 * 2, int(H * sc) // 2 * 2
    by0, by1 = int(y0 * H) // 2 * 2, int(math.ceil(y1 * H / 2) * 2)
    by1 = min(H, by1)
    bh = int((by1 - by0) * sc) // 2 * 2
    vf = f"crop={W}:{by1 - by0}:0:{by0},scale={fw}:{bh}"
    k = odd(fh / 20)
    yoff = by0 * sc           # band top in analysis pixels (full-frame scale fh)
    min_ink = 0.0015 * fw * bh

    keep_pre = 4
    ring = []                 # (frame idx, rgb, diff) of the last frames
    cards = []
    cur = None
    pending = []              # frames that do not fit the current card (a change must last 2 frames)
    one = np.ones((3, 3), np.uint8)
    fi = -1

    def start_card(items):
        c = {"f0": items[0][0], "sum": None, "n": 0, "growth": 0, "cov": 1.0, "pre": list(ring[-keep_pre:]), "early": [],
             "rgbs": [], "lets": [], "fh": fh}
        for it in items:
            add(c, it)
        return c

    def add(c, it):
        f, let, rec, rgb = it
        c["sum"] = let.astype(np.float32) if c["sum"] is None else c["sum"] + let
        c["n"] += 1
        c["f1"] = f
        c["last"] = let
        if len(c["early"]) < 12:
            c["early"].append(rec)
        if c["n"] % 2 == 1 and len(c["rgbs"]) < 90:   # every 2nd frame for colour / highlight
            c["rgbs"].append(rgb)
            c["lets"].append(let)

    for fi, rgb in enumerate(frames(a.video, start, dur, fps, vf, fw, bh)):
        g = luma(rgb)
        let, lines, diff = polar_lines(g, fh, a.thresh, 20)
        present = let.sum() >= min_ink and len(lines) > 0
        rec = (fi, rgb, diff)
        item = (fi, let, rec, rgb)
        if cur is None:
            if present:
                cur = start_card([item])
        else:
            # the card's own ink: pixels inked in at least half of its frames so far
            ref = (cur["sum"] / cur["n"] >= 0.5) if cur["n"] >= 3 else cur["last"]
            cov = (let & ref).sum() / max(1, ref.sum())                 # share of the card's ink still there
            # a new card: most of the ink gone, or a sudden drop (text swapped in place); confirmed next frame
            if pending:
                fits = present and cov >= 0.8
            else:
                fits = present and cov >= a.split and not (cov < 0.8 and cur["cov"] - cov > 0.2)
            cur["cov"] = cov
            if fits:
                for it in pending:                                     # a one-frame glitch: keep it
                    add(cur, it)
                pending = []
                rows = np.where(ref.any(1))[0]
                if len(rows):
                    r0, r1 = rows.min(), rows.max() + 1
                    dr = cv2.dilate(ref.astype(np.uint8), one, iterations=2) > 0
                    newink = let[r0:r1] & ~dr[r0:r1]
                    if newink.sum() > 0.15 * max(1, ref.sum()):
                        cur["growth"] += 1                             # words added on the card's line(s)
                add(cur, item)
            else:
                pending.append(item)
                if len(pending) >= 2:
                    cards.append(close_card(cur))
                    live = [it for it in pending if it[1].sum() >= min_ink]
                    cur = start_card(live) if pending[-1][1].sum() >= min_ink and live else None
                    pending = []
        ring.append(rec)
        if len(ring) > keep_pre:
            ring.pop(0)
    if cur is not None:
        for it in pending:
            add(cur, it)
        cards.append(close_card(cur))
    nframes = fi + 1
    if nframes <= 0:
        sys.exit("no frames decoded")

    # merge cards split by a background change that show the same text, drop 1-frame flickers
    merged = []
    for c in cards:
        if c is None:
            continue
        if merged and c["f0"] - merged[-1]["f1"] <= 1 and same_text(merged[-1]["stable"], c["stable"]):
            merged[-1] = merge_cards(merged[-1], c)
        else:
            merged.append(c)
    min_frames = max(2, int(round(fps * a.min_card)))
    merged = [c for c in merged if c["n"] >= min_frames]

    words = load_words(a.transcript) if a.transcript else None
    res_cards, sheet = [], []
    for i, c in enumerate(merged):
        rc = describe_card(c, i, fps, start, sc, yoff, fw, fh, W, H, a.thresh, words)
        res_cards.append(rc)
        sheet.append((rc, c["thumb"]))

    total_min = nframes / fps / 60
    summ = {
        "cards": len(res_cards),
        "cards_per_min": r3(len(res_cards) / total_min) if total_min else None,
        "on_screen_share": r3(sum(c["frames"] for c in res_cards) / nframes),
        "duration_s": stats([c["dur"] for c in res_cards]),
        "gap_s": stats([res_cards[i + 1]["start"] - res_cards[i]["end"] for i in range(len(res_cards) - 1)]),
        "lines": stats([c["lines"] for c in res_cards], 1),
        "line_h_pct": stats([c["line_h_pct"] for c in res_cards], 2),
        "core_h_pct": stats([c["core_h_pct"] for c in res_cards], 2),
        "box_center_y": stats([c["box"][1] + c["box"][3] / 2 for c in res_cards]),
        "box_w": stats([c["box"][2] for c in res_cards]),
        "entry_share": {e: r3(sum(c["entry"] == e for c in res_cards) / max(1, len(res_cards)))
                        for e in ("hard", "fade")},
        "fade_ms": stats([c["fade_ms"] for c in res_cards if c["entry"] == "fade"], 0),
        "build_up_share": r3(sum(c["builds_up"] for c in res_cards) / max(1, len(res_cards))),
        "text_color": common_hex([c["text_color"] for c in res_cards]),
        "highlight_share": r3(sum(c["highlight"] is not None for c in res_cards) / max(1, len(res_cards))),
        "highlight_color": common_hex([c["highlight"] for c in res_cards if c["highlight"]]),
    }
    if words is not None:
        summ["words_per_card"] = stats([c["words"] for c in res_cards if c.get("words")], 1)
        summ["start_vs_first_word_ms"] = stats([c["lead_ms"] for c in res_cards if c.get("lead_ms") is not None], 0)
        summ["note_lead"] = "card start minus first word start; negative = the card shows before the word is said"
    result = {"mode": "cards", "video": str(a.video), "fps": r3(fps), "range_s": [r3(start), r3(start + nframes / fps)],
              "frame": [W, H], "band": [r3(y0), r3(y1)], "band_source": band_src, "band_search": band_info,
              "summary": summ, "cards": res_cards}
    (out / "cards.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    write_card_sheet(sheet, out / "cards.jpg")
    print(json.dumps(summ, indent=1))
    print(f"-> {out / 'cards.json'}  {out / 'cards.jpg'}")


def close_card(c):
    n = c["n"]
    frac = c["sum"] / max(1, n)
    stable = frac >= (0.5 if n >= 4 else 0.99)
    if stable.sum() < 10:
        stable = frac >= 0.25
    # keep only text lines in the stable ink (moving background detail is not stable, but specks can be)
    let, lines = text_lines(stable, c["fh"], None, 40)
    if not lines:
        return None
    keep = np.zeros_like(stable)
    for (lx, ly, lw, lh, _) in lines:
        keep[ly:ly + lh, lx:lx + lw] = True
    stable = stable & keep
    if stable.sum() < 10:
        return None
    c["stable"] = stable
    c["frac"] = frac
    mid = len(c["rgbs"]) // 2
    c["thumb"] = c["rgbs"][mid] if c["rgbs"] else c["early"][-1][1]
    return c


def same_text(m1, m2):
    d1 = cv2.dilate(m1.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    d2 = cv2.dilate(m2.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    return (d2 & m1).sum() / max(1, m1.sum()) > 0.8 and (d1 & m2).sum() / max(1, m2.sum()) > 0.8


def merge_cards(c1, c2):
    n = c1["n"] + c2["n"]
    s = c1["frac"] * c1["n"] + c2["frac"] * c2["n"]
    c1["frac"] = s / n
    c1["stable"] = (c1["frac"] >= 0.5) & ((c1["stable"] | c2["stable"]))
    c1["n"] = n
    c1["f1"] = c2["f1"]
    c1["growth"] += c2["growth"]
    c1["rgbs"] = (c1["rgbs"] + c2["rgbs"])[:90]
    c1["lets"] = (c1["lets"] + c2["lets"])[:90]
    return c1


def entry_of(c, fps):
    """Hard cut or fade: contrast of the card's ink pixels over the frames around its start."""
    st = c["stable"]
    seq = c["pre"] + c["early"]
    curve = [float(d[st].mean()) for (_, _, d) in seq]
    i0 = len(c["pre"])
    plateau = float(np.median(curve[i0 + min(len(c["early"]) - 1, 4):])) if len(curve) > i0 + 4 else max(curve)
    plateau = max(plateau, max(curve[i0:]) * 0.85)
    base = min(curve[:i0]) if i0 else 0.0
    span = plateau - base
    if span <= 1:
        return "hard", 0, curve
    norm = [(v - base) / span for v in curve]
    # first frame at >= 90 % of plateau, last frame before it at <= 15 %
    t90 = next((i for i in range(len(norm)) if norm[i] >= 0.9), len(norm) - 1)
    t15 = max([i for i in range(t90) if norm[i] <= 0.15], default=-1)
    if t15 < 0:                               # never "off" before: it replaced another card in place (a cut)
        return "hard", 0, curve
    ramp = t90 - t15 - 1                      # frames strictly between "off" and "on"
    if ramp >= 2:
        return "fade", int(round((ramp + 1) * 1000 / fps)), curve
    return "hard", 0, curve


def highlight_of(c, box):
    """A coloured part of the text that moves inside the card (the active word). Returns hex or None."""
    if len(c["rgbs"]) < 3:
        return None, None
    x, y, w, h = box
    st = c["stable"][y:y + h, x:x + w]
    if st.sum() < 50:
        return None, None
    near = cv2.dilate(st.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    sats, cols, xs = [], [], []
    for rgb in c["rgbs"]:
        crop = rgb[y:y + h, x:x + w]
        hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
        colr = (hsv[..., 1] > 100) & (hsv[..., 2] > 110) & near
        sats.append(colr)
    stack = np.stack(sats).astype(np.float32)
    always = stack.mean(0) > 0.9
    shares, cents = [], []
    for i, colr in enumerate(sats):
        mv = colr & ~always
        share = mv.sum() / max(1, near.sum())
        shares.append(share)
        if mv.sum() > 20:
            cents.append(np.nonzero(mv)[1].mean() / max(1, w))
            cols.append(c["rgbs"][i][y:y + h, x:x + w][mv])
    on = [s for s in shares if 0.02 <= s <= 0.6]
    if len(on) < 0.3 * len(shares) or len(cents) < 2:
        return None, None
    moves = (max(cents) - min(cents)) > 0.08 or np.std(shares) > 0.03
    if not moves:
        return None, None
    px = np.concatenate(cols)
    return to_hex(np.median(px, 0)), r3(float(np.median(on)))


def describe_card(c, i, fps, start, sc, yoff, fw, fh, W, H, thresh, words):
    st = c["stable"]
    box = mask_box(st)
    x, y, w, h = box
    lines = row_lines(st[y:y + h, x:x + w])
    lh = [l[1] - l[0] for l in lines] or [h]
    ch = [l[3] - l[2] for l in lines] or [h]
    entry, fade_ms, curve = entry_of(c, fps)
    hl, hl_share = highlight_of(c, box)
    # text colour: median of the brighter-than-median or darker-than-median ink, whichever is the fill
    mid = c["thumb"]
    g = luma(mid)
    med = cv2.medianBlur(g, odd(fh / 20))
    fill_l = st & (g.astype(int) - med > thresh)
    fill_d = st & (med.astype(int) - g > thresh)
    fill = fill_l if fill_l.sum() >= fill_d.sum() else fill_d
    tcol = to_hex(np.median(mid[fill], 0)) if fill.sum() > 10 else None
    t0 = start + c["f0"] / fps
    t1 = start + (c["f1"] + 1) / fps
    rc = {"i": i, "f0": c["f0"], "f1": c["f1"], "frames": c["f1"] - c["f0"] + 1,
          "start": r3(t0), "end": r3(t1), "dur": r3(t1 - t0),
          "box": [r3(x / fw), r3((y + yoff) / fh), r3(w / fw), r3(h / fh)],
          "lines": len(lines) or 1,
          "line_h_pct": r3(100 * float(np.median(lh)) / fh), "core_h_pct": r3(100 * float(np.median(ch)) / fh),
          "entry": entry, "fade_ms": fade_ms, "builds_up": bool(c["growth"] >= 2),
          "text_color": tcol, "text_polarity": "light" if fill is fill_l else "dark",
          "highlight": hl, "highlight_share": hl_share}
    if words is not None:
        inside = [wd for wd in words if t0 - 0.05 <= (wd["s"] + wd["e"]) / 2 <= t1 + 0.05]
        rc["words"] = len(inside)
        rc["text_heard"] = " ".join(str(wd["w"]).strip() for wd in inside)
        rc["lead_ms"] = int(round((t0 - inside[0]["s"]) * 1000)) if inside else None
    return rc


def common_hex(hexes):
    hexes = [h for h in hexes if h]
    if not hexes:
        return None
    q = {}
    for hx in hexes:
        rgb = tuple(int(hx[i:i + 2], 16) // 32 for i in (0, 2, 4))
        q.setdefault(rgb, []).append(hx)
    best = max(q.values(), key=len)
    arr = np.array([[int(hx[i:i + 2], 16) for i in (0, 2, 4)] for hx in best])
    return {"hex": to_hex(np.median(arr, 0)), "share": r3(len(best) / len(hexes))}


def write_card_sheet(sheet, path, per_page=40):
    if not sheet:
        return
    rows = []
    for rc, rgb in sheet[:per_page * 3]:
        img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        tw = 640
        img = cv2.resize(img, (tw, max(1, int(img.shape[0] * tw / img.shape[1]))))
        lab = np.full((22, tw, 3), 25, np.uint8)
        hl = f" hl #{rc['highlight']}" if rc.get("highlight") else ""
        txt = (f"#{rc['i']} {rc['start']:.2f}-{rc['end']:.2f}s {rc['lines']}L h{rc['core_h_pct']}% "
               f"{rc['entry']}{'+' + str(rc['fade_ms']) + 'ms' if rc['entry'] == 'fade' else ''}{hl}")
        if rc.get("text_heard"):
            txt += "  | " + rc["text_heard"][:40]
        cv2.putText(lab, txt.encode("ascii", "replace").decode(), (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (235, 235, 235), 1, cv2.LINE_AA)
        rows.append(np.vstack([lab, img]))
    # two columns
    half = (len(rows) + 1) // 2
    col1, col2 = rows[:half], rows[half:]
    h1 = sum(r.shape[0] for r in col1)
    h2 = sum(r.shape[0] for r in col2)
    canvas = np.full((max(h1, h2), 640 * (2 if col2 else 1) + (8 if col2 else 0), 3), 10, np.uint8)
    yy = 0
    for r in col1:
        canvas[yy:yy + r.shape[0], :640] = r
        yy += r.shape[0]
    yy = 0
    for r in col2:
        canvas[yy:yy + r.shape[0], 648:] = r
        yy += r.shape[0]
    cv2.imwrite(str(path), canvas, [cv2.IMWRITE_JPEG_QUALITY, 85])


# ================================================================ fonts: fetch
def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


STYLE_WEIGHT = {"Thin": 100, "ExtraLight": 200, "Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600,
                "Bold": 700, "ExtraBold": 800, "Black": 900}


def system_font_files(family, italic=False):
    """(path, weight, italic) of a system font (Arial, Liberation Sans, Georgia, Times New Roman) or []."""
    key = re.sub(r"[^a-z0-9]", "", family.lower())
    if key not in SYSTEM_FONTS:
        return []
    out, seen = [], set()
    for name, wt, it in SYSTEM_FONTS[key][0]:
        if it != italic or (wt, it) in seen:
            continue
        for d in SYSTEM_DIRS:
            f = d / name
            if f.exists():
                out.append((f, wt, it))
                seen.add((wt, it))
                break
    return out


def google_font_files(family, italic=False):
    """Download one family's TTFs (upright, or the italic ones) from github.com/google/fonts into the cache.
    Returns paths."""
    slug = re.sub(r"[^a-z0-9]", "", family.lower())
    d = FONT_CACHE / slug / ("italic" if italic else "")
    have = sorted(p for p in d.glob("*.[ot]tf")) if d.exists() else []
    if have:
        return have
    if italic and (FONT_CACHE / slug / "italic" / ".none").exists():
        return []
    d.mkdir(parents=True, exist_ok=True)
    listing = None
    for lic in ("ofl", "apache", "ufl"):
        try:
            listing = json.loads(fetch(f"https://api.github.com/repos/google/fonts/contents/{lic}/{slug}"))
            if isinstance(listing, list):
                break
        except Exception:
            listing = None
    urls = []
    if isinstance(listing, list):
        ttfs = [f for f in listing if f.get("name", "").lower().endswith(".ttf")
                and ("italic" in f["name"].lower()) == italic]
        var = [f for f in ttfs if "[" in f["name"]]
        if var:
            urls = [f["download_url"] for f in var]
        else:
            static = [f for f in ttfs if "static" not in f.get("path", "")]
            want = [f for f in static if f["name"].rsplit("-", 1)[-1][:-4].replace("Italic", "") in STYLE_WEIGHT
                    or f["name"].rsplit("-", 1)[-1][:-4] == "Italic"] or static
            urls = [f["download_url"] for f in want]
        if not urls:   # variable family with only a static/ folder listing
            pass
    else:                              # API refused (rate limit): guess the usual file names
        base = family.replace(" ", "")
        names = ((f"{base}-Italic[wght].ttf", f"{base}-Italic[wdth,wght].ttf", f"{base}-Italic[opsz,wght].ttf",
                  f"{base}-Italic.ttf", f"{base}-BoldItalic.ttf") if italic else
                 (f"{base}[wght].ttf", f"{base}[wdth,wght].ttf", f"{base}[opsz,wght].ttf",
                  f"{base}-Regular.ttf", f"{base}-Bold.ttf", f"{base}-Black.ttf"))
        for lic in ("ofl", "apache"):
            for name in names:
                urls.append(f"https://raw.githubusercontent.com/google/fonts/main/{lic}/{slug}/"
                            + urllib.parse.quote(name))
    got = []
    for u in urls:
        name = urllib.parse.unquote(u.rsplit("/", 1)[-1])
        try:
            data = fetch(u, timeout=60)
        except Exception:
            continue
        if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            continue
        (d / name).write_bytes(data)
        got.append(d / name)
    if italic and not got and isinstance(listing, list):
        (d / ".none").write_text("no italic in this family", encoding="utf-8")   # do not ask GitHub again
    return sorted(got)


def font_variants(paths, ImageFont):
    """(label, loader(size) -> FreeTypeFont) for each weight worth trying."""
    out = []
    for p in paths:
        try:
            f0 = ImageFont.truetype(str(p), 40)
        except Exception:
            continue
        axes = []
        try:
            axes = f0.get_variation_axes()
        except Exception:
            axes = []
        wi = next((i for i, ax in enumerate(axes) if str(ax.get("name", b"")).lower().find("weight") >= 0
                   or ax.get("name") in (b"Weight", "Weight")), None)
        if axes and wi is not None:
            lo, hi = axes[wi]["minimum"], axes[wi]["maximum"]
            for wt in sorted({max(lo, min(hi, v)) for v in (400, 500, 600, 700, 800, 900)}):
                vals = [ax["default"] for ax in axes]
                vals[wi] = wt

                def load(size, p=p, vals=vals):
                    f = ImageFont.truetype(str(p), max(4, int(round(size))))
                    f.set_variation_by_axes(vals)
                    return f
                out.append((f"{wt}", load))
        else:
            stem = p.stem.rsplit("-", 1)[-1].replace("Italic", "") or "Regular"
            wt = STYLE_WEIGHT.get(stem, 400)
            if wt < 400:
                continue
            out.append((f"{wt}", lambda size, p=p: ImageFont.truetype(str(p), max(4, int(round(size))))))
    return out


# ================================================================ fonts: measure and match
def render_line(font, text, track=0.0, slant=0.0):
    """Anti-aliased glyph coverage (float 0..1) cropped to the ink box, with extra letter spacing in px and an
    optional synthetic slant (degrees, + = leaning right like an italic)."""
    a = _render_line(font, text, track)
    if a is None or not slant:
        return a
    h, w = a.shape
    t = math.tan(math.radians(slant))
    M = np.float32([[1, t, max(0.0, -t * (h - 1))], [0, 1, 0]])   # x' = x + t*y on the flipped image: top leans right
    out = cv2.warpAffine(a[::-1], M, (w + int(abs(t) * h) + 2, h), flags=cv2.INTER_LINEAR)[::-1]
    box = mask_box(out > 0.5)
    if box is None:
        return None
    x, y, ww, hh = box
    return out[y:y + hh, x:x + ww]


def _render_line(font, text, track=0.0):
    from PIL import Image, ImageDraw
    l, t, r, b = font.getbbox(text)
    pad = int(abs(track) * len(text)) + 8
    img = Image.new("L", (int(r - l + 2 * pad + abs(track) * len(text)), int(b - t + 2 * pad)), 0)
    dr = ImageDraw.Draw(img)
    if abs(track) < 0.25:
        dr.text((pad - l, pad - t), text, fill=255, font=font)
    else:
        for i, ch in enumerate(text):
            x = font.getlength(text[:i]) + i * track
            dr.text((pad - l + x, pad - t), ch, fill=255, font=font)
    a = np.asarray(img, np.float32) / 255
    box = mask_box(a > 0.5)
    if box is None:
        return None
    x, y, w, h = box
    return a[y:y + h, x:x + w]


def stroke_px(mask):
    """Typical stroke width: twice the distance-to-edge on the stroke ridges."""
    m = mask.astype(np.uint8)
    if m.sum() < 20:
        return None
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt > 0.5)
    if ridge.sum() < 5:
        return None
    return float(2 * np.median(dt[ridge]))


def measure_slant(mask):
    """Slant of the strokes in degrees (+ = top leans right): the shear that makes the column projection of the
    ink sharpest (upright strokes stack into tall columns)."""
    m = mask.astype(np.float32)
    h, w = m.shape
    if m.sum() < 30 or h < 6:
        return 0.0
    best, arg = -1.0, 0.0
    for deg in np.arange(-24, 24.5, 1.0):
        t = math.tan(math.radians(deg))
        M = np.float32([[1, t, max(0.0, -t * (h - 1))], [0, 1, 0]])   # undo a lean of +deg (top right)
        sh = cv2.warpAffine(m, M, (w + int(abs(t) * h) + 2, h), flags=cv2.INTER_LINEAR)
        col = sh.sum(0)
        sc = float((col ** 2).sum())
        if sc > best:
            best, arg = sc, float(deg)
    # refine around the best whole degree
    for deg in np.arange(arg - 0.8, arg + 0.81, 0.2):
        t = math.tan(math.radians(deg))
        M = np.float32([[1, t, max(0.0, -t * (h - 1))], [0, 1, 0]])
        col = cv2.warpAffine(m, M, (w + int(abs(t) * h) + 2, h), flags=cv2.INTER_LINEAR).sum(0)
        sc = float((col ** 2).sum())
        if sc > best:
            best, arg = sc, float(deg)
    return round(arg, 1)


def serif_cue(mask):
    """Serif or sans, from the ink alone: stroke contrast (thick / thin stroke width along the stroke ridges)
    and serif feet (the ink widens where a vertical stem meets the baseline). Returns a dict with a score
    (> 0 = serif, < 0 = sans) and the two measures."""
    m = mask.astype(np.uint8)
    if m.sum() < 60:
        return {"score": 0.0, "stroke_contrast": None, "feet": None}
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8))) & (dt > 0.7)
    vals = dt[ridge]
    contrast = float(np.percentile(vals, 90) / max(0.5, np.percentile(vals, 25))) if len(vals) > 20 else None
    # feet: for each vertical stem (a run of columns with tall ink), compare the ink width in its bottom 12 %
    # with its width at mid height
    h = m.shape[0]
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    ratios = []
    for j in range(1, n):
        x, y, w, hh, area = st[j]
        if hh < 0.6 * h or w < 2:
            continue
        comp = (lab[y:y + hh, x:x + w] == j)
        mid = comp[int(hh * 0.45):int(hh * 0.55)].sum(1).mean()
        bot = comp[int(hh * 0.9):].sum(1).max() if hh >= 8 else 0
        if mid > 0:
            ratios.append(bot / mid)
    feet = float(np.median(ratios)) if ratios else None
    score = 0.0
    if contrast is not None:
        score += float(np.clip((contrast - 1.7) / 0.6, -1.5, 1.5))
    if feet is not None:
        score += float(np.clip((feet - 1.6) / 0.8, -1.0, 1.0))
    return {"score": round(score, 3), "stroke_contrast": r3(contrast), "feet": r3(feet)}


def soft_f1(a, b):
    inter = np.minimum(a, b).sum()
    return float(2 * inter / max(1e-6, a.sum() + b.sum()))


def best_overlap(ref, cand, shift):
    """Best soft F1 of two coverage maps over integer shifts, centres aligned first."""
    H = max(ref.shape[0], cand.shape[0]) + 2 * shift + 2
    Wd = max(ref.shape[1], cand.shape[1]) + 2 * shift + 2
    R = np.zeros((H, Wd), np.float32)
    ry, rx = (H - ref.shape[0]) // 2, (Wd - ref.shape[1]) // 2
    R[ry:ry + ref.shape[0], rx:rx + ref.shape[1]] = ref
    cy, cx = (H - cand.shape[0]) // 2, (Wd - cand.shape[1]) // 2
    best, arg = -1.0, (0, 0)
    for dy in range(-shift, shift + 1):
        for dx in range(-shift, shift + 1):
            C = np.zeros_like(R)
            y0, x0 = cy + dy, cx + dx
            C[y0:y0 + cand.shape[0], x0:x0 + cand.shape[1]] = cand
            f = soft_f1(R, C)
            if f > best:
                best, arg = f, (dy, dx)
    C = np.zeros_like(R)
    C[cy + arg[0]:cy + arg[0] + cand.shape[0], cx + arg[1]:cx + arg[1] + cand.shape[1]] = cand
    return best, R, C


def inside_outline(crop, inner):
    """the letters of outlined type: what the line closes in. The ground seen through an o or an e is closed in as well: it has the colour of the ground, the letters have another, or fill far more"""
    g, best = luma(crop), None
    thr = cv2.threshold(g[inner.any(1)][:, inner.any(0)], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0]
    lab_ = cv2.cvtColor(crop, cv2.COLOR_RGB2LAB).astype(np.float32)
    for line in (g < thr * .8, g > 255 - (255 - thr) * .8):                    # a dark line, a light line
        n, lab, st, _ = cv2.connectedComponentsWithStats((~line).astype(np.uint8), 4)
        shut = [j for j in range(1, n) if st[j][0] > 0 and st[j][1] > 0 and st[j][0] + st[j][2] < g.shape[1] and st[j][1] + st[j][3] < g.shape[0] and st[j][4] >= 12]
        if not shut:
            continue
        open_ = np.isin(lab, [j for j in range(1, n) if j not in shut]) & ~line
        ground = np.median(lab_[open_], 0) if open_.sum() > 50 else np.zeros(3)
        core = {j: np.median(lab_[lab == j], 0) for j in shut}
        face = max(shut, key=lambda j: st[j][4])                                # the largest closed piece is a letter
        far = {j: float(np.linalg.norm(c - core[face])) for j, c in core.items()}
        same = float(np.linalg.norm(core[face] - ground)) < 6                    # letters and ground of one colour: size alone tells them apart
        keep = [j for j in shut if far[j] < 25 and (same or np.linalg.norm(core[j] - core[face]) <= np.linalg.norm(core[j] - ground))]
        mk = np.isin(lab, keep) & inner
        if mk.sum() > 30 and (best is None or len(keep) * mk.sum() > best[0]):
            best = (len(keep) * int(mk.sum()), mk)
    return best


def ref_glyphs(rgb, box, polarity, thresh, upscale=False):
    """Text fill mask inside the box (padded), with the colour crop.
    upscale=True: small text (box under ~48 px tall) is enlarged first (bicubic, x2-x4) so thin strokes and
    faint anti-aliased letters survive the ink threshold, the local median is taken over a window sized to the
    text (not to the frame), and the ink threshold follows the text's own contrast. Then returns
    (mask, crop, polarity, origin, scale): mask and crop at the enlarged scale, origin in frame pixels."""
    H, W = rgb.shape[:2]
    x, y, w, h = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    pad = max(4, 0.15 * h)
    X0, Y0 = int(max(0, x - pad)), int(max(0, y - pad))
    X1, Y1 = int(min(W, x + w + pad)), int(min(H, y + h + pad))
    crop = rgb[Y0:Y1, X0:X1]
    sc = 1
    if upscale:
        sc = int(np.clip(math.ceil(48 / max(1.0, h)), 1, 4))
        if sc > 1:
            crop = cv2.resize(crop, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
            x, y, w, h = (x - X0) * sc + X0, (y - Y0) * sc + Y0, w * sc, h * sc
            H = H * sc
    g = luma(crop).astype(np.int16)
    inner = np.zeros(g.shape, bool)
    inner[int(y - Y0):int(y - Y0 + h), int(x - X0):int(x - X0 + w)] = True
    if upscale:
        k = odd(max(min(H / 20, 2.5 * h), 1.2 * h))
    else:
        k = odd(max(H / 20, h * 1.2))
    med = cv2.medianBlur(luma(crop), min(255, k)).astype(np.int16)
    if upscale:
        dd = np.abs(g - med)[inner]
        if dd.size:
            thresh = float(min(thresh, max(14.0, 0.25 * np.percentile(dd, 97))))
    cands = {}
    for pol in ("light", "dark"):
        m = (g - med > thresh) if pol == "light" else (med - g > thresh)
        # alternative: Otsu split, often cleaner on flat backgrounds
        _, ot = cv2.threshold(luma(crop), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        mo = ot > 0 if pol == "light" else ot == 0
        best = None
        for mm in ((m,) if upscale else (m, mo)):      # small text: Otsu splits the paper's shading, not the ink
            if upscale:
                # small text: ink above / below the box (the line above, a torn paper edge) must not join the
                # letters into one big piece that touches the crop edge: cut the rows outside the box first
                rows = np.zeros(mm.shape, bool)
                rows[max(0, int(y - Y0) - 1):int(y - Y0 + h) + 1] = True
                mm = mm & rows
            n, lab, st, _ = cv2.connectedComponentsWithStats(mm.astype(np.uint8), 8)
            keep = np.zeros(n, bool)
            for j in range(1, n):
                cx, cy, cw, ch, ca = st[j]
                touches = cx == 0 or cx + cw >= mm.shape[1] or (
                    not upscale and (cy == 0 or cy + ch >= mm.shape[0]))
                if touches or ca < max(4, (0.004 * (min(H, 10 * h) if upscale else H)) ** 2):
                    continue
                keep[j] = True
            mk = keep[lab] & inner
            if mk.sum() == 0:
                continue
            ncomp = int(keep.sum())
            colstd = float(crop[mk].std(0).mean())
            score = ncomp * (1.0 / (1 + colstd / 25)) * (1 if 0.03 < mk.sum() / inner.sum() < 0.7 else 0.3)
            if best is None or score > best[0]:
                best = (score, mk)
        if best:
            cands[pol] = best
    if not cands:
        sys.exit("no text found in the box: check --box / --at, or try --polarity")
    if polarity == "outline":
        cands["outline"] = inside_outline(crop, inner) or sys.exit("no letters closed in by a line in the box: check --box / --at, or leave --polarity out")
    if polarity in cands:
        pol = polarity
    else:
        pol = max(cands, key=lambda p: cands[p][0])
    mk = cands[pol][1]
    # keep only the main text line(s): drop specks of other text or texture caught in the box
    # (upscale: letter-size limits from the box, not the frame: lowercase of a 15 px caption is under the
    # frame-based minimum letter height)
    let, lines = text_lines(mk, min(H, 10 * h) if upscale else H, None, thresh, min_letters=1)
    if lines:
        big = max(l[3] for l in lines)
        keepm = np.zeros_like(mk)
        main = max(lines, key=lambda l: l[4])
        for (lx, ly, lw, lh, nl) in lines:
            # a word of x-height letters only ("ross") is short but sits on the main line's band
            on_band = upscale and main[1] - 0.2 * main[3] <= ly + lh / 2 <= main[1] + 1.2 * main[3]
            if lh >= 0.6 * big or on_band:
                keepm[ly:ly + lh, lx:lx + lw] = True
        # whole letters inside the kept lines (dots, apostrophes included)
        mk = mk & keepm
    if upscale:
        return mk, crop, pol, (X0, Y0), sc
    return mk, crop, pol, (X0, Y0)


def equal_advance(pieces):
    """True when the letters stand on an even grid (a monospaced face), False when not, None when it cannot be told:
    the middle of every letter against its place in the line"""
    votes = []
    for m, text in pieces:
        x = np.flatnonzero(np.diff(np.r_[0, m.any(0).astype(int), 0]))
        mid = (x[::2] + x[1::2]) / 2
        at = [i for i, ch in enumerate(text) if not ch.isspace()]
        if len(at) != len(mid) or len(at) < 6 or any(ch in '"%' for ch in text):       # touching letters, or one in two parts
            continue
        k, c = np.polyfit(at, mid, 1)
        votes.append(float(np.abs(mid - (k * np.array(at) + c)).max() / k) < 0.24)
    return None if not votes else sum(votes) * 2 > len(votes)


def more_lines(a, W, H):
    """the ink of every --line "AT;BOX;TEXT" (the same face at another moment)"""
    out = []
    for spec in a.line or []:
        at, box, text = spec.split(";", 2)
        rgb = grab(a.video, float(at))
        b = [float(v) for v in box.split(",")]
        if any(v > 1 for v in b):
            b = [b[0] / W, b[1] / H, b[2] / W, b[3] / H]
        m = ref_glyphs(rgb, b, a.polarity, a.thresh, upscale=not a.no_upscale)[0]
        q = mask_box(m)
        if q is None:
            print(f"warning: no text found for --line {spec!r}")
            continue
        out.append((m[q[1]:q[1] + q[3], q[0]:q[0] + q[2]], text.strip()))
    return out


def font_mode(a):
    try:
        from PIL import ImageFont
    except ImportError:
        sys.exit("font mode needs Pillow: pip install Pillow")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rgb = grab(a.video, a.at)
    H, W = rgb.shape[:2]
    box = [float(v) for v in a.box.split(",")]
    if any(v > 1 for v in box):          # pixels (x,y,w,h), like match_diff.py: convert to fractions
        box = [box[0] / W, box[1] / H, box[2] / W, box[3] / H]
    mask, crop, pol, origin, up = ref_glyphs(rgb, box, a.polarity, a.thresh, upscale=not a.no_upscale)
    bx = mask_box(mask)
    if bx is None:
        sys.exit("no text found in the box: check --box / --at, or try --polarity")
    mask = mask[bx[1]:bx[1] + bx[3], bx[0]:bx[0] + bx[2]]
    text_lines_in = [t.strip() for t in a.text.split("|") if t.strip()]
    rl = row_lines(mask)
    if len(rl) != len(text_lines_in):
        print(f"warning: found {len(rl)} text line(s) in the box but --text has {len(text_lines_in)}; "
              "matching the whole box as one line")
        pieces = [(mask, " ".join(text_lines_in))]
    else:
        pieces = []
        for (y0, y1, _, _), t in zip(rl, text_lines_in):
            sub = mask[y0:y1]
            b = mask_box(sub)
            pieces.append((sub[b[1]:b[1] + b[3], b[0]:b[0] + b[2]], t))
    pieces += more_lines(a, W, H)
    lost = [ch for ch in TELL if not any(ch in t for _, t in pieces)]
    if len(pieces) < 3 or lost:
        print(f"note: {len(pieces)} line(s) compared" + (f", without {' '.join(lost)}" if lost else "") + ": sister faces differ in just these "
              'letters. Add lines of the same face with --line "AT;BOX;TEXT" (three in all) before anything is built on the answer')
    mono = equal_advance(pieces)
    # measurements of the reference (first / biggest line)
    m0, t0 = max(pieces, key=lambda p: p[0].shape[1])
    prof_lines = row_lines(m0)
    has_lower = any(ch.islower() for ch in t0)
    ref_h = m0.shape[0]
    core = (prof_lines[0][3] - prof_lines[0][2]) if prof_lines else ref_h
    caps_only = not has_lower
    sw = stroke_px(m0)
    slant = measure_slant(m0)
    cue = serif_cue(m0)
    meas = {"polarity": pol, "ink_box_px": [int(origin[0] + bx[0] / up), int(origin[1] + bx[1] / up),
                                            int(round(bx[2] / up)), int(round(bx[3] / up))],
            "lines": len(rl) or 1, "ink_h_pct": r3(100 * ref_h / up / H),
            "cap_h_pct": r3(100 * ref_h / up / H) if caps_only else None,
            "x_h_pct": r3(100 * core / up / H) if has_lower else None,
            "stroke_px": r3(sw / up) if sw else None, "stroke_rel_h": r3(sw / ref_h) if sw else None,
            "ink_w_pct": r3(100 * m0.shape[1] / up / W),
            "width_per_char_rel_h": r3(m0.shape[1] / ref_h / max(1, len(t0))),
            "fill_color": to_hex(np.median(crop[mask_full(mask, bx, crop.shape)], 0)),
            "upscaled": up, "lines_compared": len(pieces), "monospaced": mono, "slant_deg": slant, "serif_cue": cue}
    print("reference:", json.dumps(meas))

    # downscale big references for speed (keep >= 60 px tall)
    if a.font_dir and not a.fonts:            # no list given: try every font file in --font-dir
        a.fonts = ",".join(sorted({p.stem.split("-")[0].split("[")[0] for p in Path(a.font_dir).glob("*")
                                   if p.suffix.lower() in (".ttf", ".otf")}))
    # italic: measured slant; "auto" tries italic faces + a synthetic slant from ~6 degrees
    want_italic = {"auto": abs(slant) >= 6.0, "yes": True, "no": False}[a.italic]
    want_upright = a.italic == "no" or abs(slant) < 9.0
    slant_deg = slant if abs(slant) >= 3 else (12.0 if a.italic == "yes" else 0.0)
    cue_note = None
    if mono:
        print("the letters stand on an even grid: a monospaced face")
    if mono and not a.fonts and not a.font_dir:
        a.fonts, cue_note = MONO_FONTS + "," + SERIF_CONTROLS, "monospaced"
        meas["candidates_from_cue"] = cue_note
    if not a.fonts and not a.font_dir:
        # serif or sans: the ink cue, settled by a probe render when it is unsure
        sc_ = cue["score"]
        if up > 1:                     # small text: stroke widths are blurred, the cue is weak; the probe decides
            sc_ *= 0.3
        if abs(sc_) < 0.6 or up > 1:
            probe = {}
            for fam_ in ("Roboto", "Gelasio"):
                best_p = None
                for _, ld, _ in faces_for(fam_, ImageFont, False):
                    r_ = score_font(pieces, ld, a, slant=slant_deg if want_italic else 0.0)
                    if r_ and (best_p is None or r_["score"] > best_p):
                        best_p = r_["score"]
                probe[fam_] = best_p or 0.0
            sc_ += 2.0 * (probe["Gelasio"] - probe["Roboto"]) / 0.05 * 0.5
            cue["probe"] = {k_: r3(v_) for k_, v_ in probe.items()}
            cue["score_with_probe"] = r3(sc_)
        if sc_ > 0.3:
            a.fonts, cue_note = SERIF_FONTS + "," + SERIF_CONTROLS, "serif"
        elif sc_ < -0.3:
            a.fonts, cue_note = SANS_FONTS + "," + SANS_CONTROLS, "sans"
        else:
            a.fonts, cue_note = SANS_FONTS + "," + SERIF_FONTS, "unsure: both"
        meas["candidates_from_cue"] = cue_note
        print(f"serif cue {cue['score']} (stroke contrast {cue['stroke_contrast']}, feet {cue['feet']})"
              + (f", probe {cue.get('probe')}" if cue.get("probe") else "") + f" -> {cue_note} candidates; "
              f"slant {slant} deg -> " + ("italic + slanted faces" if want_italic else "upright faces"))
    fams = []
    for f in (a.fonts or DEFAULT_FONTS).split(","):
        if f.strip() and f.strip() not in fams:
            fams.append(f.strip())
    results = []
    for fam in fams:
        if a.font_dir:
            key = re.sub(r"[^a-z0-9]", "", fam.lower())
            paths = [p for p in Path(a.font_dir).glob("*") if p.suffix.lower() in (".ttf", ".otf")
                     and re.sub(r"[^a-z0-9]", "", p.stem.lower().split("-")[0].split("[")[0]) == key]
            faces = [(w_, l_, "upright") for w_, l_ in font_variants(paths, ImageFont)]
        else:
            faces = []
            try:
                if want_upright or want_italic:
                    faces += faces_for(fam, ImageFont, False)
                if want_italic:
                    faces += faces_for(fam, ImageFont, True)
            except Exception as e:
                print(f"  {fam}: download failed ({e})")
        if not faces:
            print(f"  {fam}: no font file, skipped")
            continue
        for wlabel, load, style in faces:
            runs = []
            if style == "italic":
                runs.append(("italic", 0.0))
            else:
                if want_upright:
                    runs.append(("upright", 0.0))
                if want_italic and slant_deg:
                    runs.append((f"oblique {slant_deg:g}deg", slant_deg))
            for st_, sl_ in runs:
                r = score_font(pieces, load, a, slant=sl_)
                if r:
                    r.update({"font": fam, "weight": int(wlabel), "style": st_, "_load": load})
                    results.append(r)
        best = max((r for r in results if r["font"] == fam), key=lambda r: r["score"], default=None)
        if best:
            print(f"  {fam:18} best {best['weight']} {best['style']:<16} score {best['score']:.3f}  F1 {best['f1']:.3f}")
    if not results:
        sys.exit("no candidate font could be rendered")
    # keep the best weight per family for the ranking, list all weights in the json
    by_fam = {}
    for r in results:
        key_ = (r["font"], r.get("style", "upright").split()[0])
        if key_ not in by_fam or r["score"] > by_fam[key_]["score"]:
            by_fam[key_] = r
    ranked = sorted(by_fam.values(), key=lambda r: -r["score"])
    clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in ranked]
    res = {"mode": "font", "video": str(a.video), "at": a.at, "box": box, "text": a.text, "reference": meas,
           "ranked": clean,
           "all_weights": sorted([{k: v for k, v in r.items() if not k.startswith("_")} for r in results],
                                 key=lambda r: -r["score"]),
           "note": "score = soft F1 of the ink after the best shift/scale, lowered when the font needed a lot "
                   "of extra letter spacing or its strokes are thicker/thinner than the reference. "
                   "Above ~0.85 with a clear gap to #2 is a confident match; close scores = same look, "
                   "pick either."}
    (out / "font.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    font_sheet(crop, pieces, ranked[:a.top], out / "font_match.jpg")
    eye_sheet(crop, a.text, ranked[:max(a.top, 6)], out / "font_eye.jpg", pol == "outline")
    print("ranking:")
    for i, r in enumerate(clean[:a.top]):
        print(f"  {i + 1}. {r['font']} {r['weight']} {r.get('style', '')}  score {r['score']}  F1 {r['f1']}  "
              f"width x{r['width_ratio']}  tracking {r['tracking_em']} em  stroke x{r['stroke_ratio']}")
    print(f"-> {out / 'font.json'}  {out / 'font_match.jpg'}")


def mask_full(mask, bx, shape):
    full = np.zeros(shape[:2], bool)
    full[bx[1]:bx[1] + bx[3], bx[0]:bx[0] + bx[2]] = mask
    return full


def faces_for(fam, ImageFont, italic):
    """(weight label, loader, style) for a family: system files when the family is a system font (Arial,
    Liberation Sans, Georgia, Times New Roman; Google stand-in Arimo / Gelasio / Tinos when it is missing),
    otherwise Google Fonts."""
    out = []
    sysf = system_font_files(fam, italic)
    if sysf:
        for pth, wt, it in sysf:
            out.append((str(wt), (lambda size, pth=pth: ImageFont.truetype(str(pth), max(4, int(round(size))))),
                        "italic" if it else "upright"))
        return out
    key = re.sub(r"[^a-z0-9]", "", fam.lower())
    if key in SYSTEM_FONTS:
        fam = SYSTEM_FONTS[key][1]
    paths = google_font_files(fam, italic=italic)
    return [(w_, l_, "italic" if italic else "upright") for w_, l_ in font_variants(paths, ImageFont)]


def score_font(pieces, load, a, slant=0.0):
    f1s, wr, trk, srs, ws, shows = [], [], [], [], [], []
    for ref_m, text in pieces:
        ref = ref_m.astype(np.float32)
        s = 1.0
        if ref.shape[0] > 90:                       # speed: compare at <= 90 px tall
            s = 90 / ref.shape[0]
            ref = cv2.resize(ref, (max(1, int(ref.shape[1] * s)), 90), interpolation=cv2.INTER_AREA)
        rh, rw = ref.shape
        try:
            probe_r = render_line(load(200), text, 0.0, slant)
        except Exception:
            return None
        if probe_r is None:
            return None
        size = 200 * rh / probe_r.shape[0]
        nat = render_line(load(size), text, 0.0, slant)
        if nat is None:
            return None
        size *= rh / nat.shape[0]                   # second pass: hinting changes the height a little
        nat = render_line(load(size), text, 0.0, slant)
        gaps = max(1, len(text) - 1)
        track = (rw - nat.shape[1]) / gaps
        track = float(np.clip(track, -0.08 * size, 0.30 * size))
        ref_b = cv2.GaussianBlur(ref, (0, 0), 0.8)
        best = (-1, None, 1.0)
        for sc in (0.96, 0.98, 1.0, 1.02, 1.04):
            cand = render_line(load(size * sc), text, track * sc, slant)
            if cand is None:
                continue
            cand_b = cv2.GaussianBlur(cand, (0, 0), 0.8)
            f, R, C = best_overlap(ref_b, cand_b, 3)
            if f > best[0]:
                best = (f, (R, C), sc)
        if best[1] is None:
            return None
        cand_final = render_line(load(size * best[2]), text, track * best[2], slant)
        sr = stroke_px(ref > 0.5)
        sc_ = stroke_px(cand_final > 0.5)
        f1s.append(best[0])
        wr.append(nat.shape[1] / rw)
        trk.append(track / size)
        srs.append((sc_ / sr) if (sr and sc_) else 1.0)
        ws.append(rw)
        shows.append(best[1])
    wsum = sum(ws)
    f1 = sum(f * w for f, w in zip(f1s, ws)) / wsum
    tr = sum(t * w for t, w in zip(trk, ws)) / wsum
    sr = float(np.exp(sum(math.log(max(1e-3, x)) * w for x, w in zip(srs, ws)) / wsum))
    wrat = sum(x * w for x, w in zip(wr, ws)) / wsum
    pen_track = math.exp(-3.0 * max(0.0, abs(tr) - 0.03))
    pen_stroke = math.exp(-0.6 * abs(math.log(max(1e-3, sr))))
    score = f1 * pen_track * pen_stroke
    return {"score": r3(score), "f1": r3(f1), "width_ratio": r3(wrat), "tracking_em": r3(tr),
            "stroke_ratio": r3(sr), "_show": shows}


def font_sheet(crop, pieces, ranked, path):
    rows = []
    Wt = 1500                                    # reference | candidate | overlay, one row per line of text

    def fit(img, h):
        s = h / img.shape[0]
        img = cv2.resize(img, (max(1, int(img.shape[1] * s)), h), interpolation=cv2.INTER_AREA)
        if img.shape[1] > Wt:
            img = cv2.resize(img, (Wt, max(1, int(img.shape[0] * Wt / img.shape[1]))), interpolation=cv2.INTER_AREA)
        return img

    def label(t):
        lab = np.full((22, Wt, 3), 25, np.uint8)
        cv2.putText(lab, t, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1, cv2.LINE_AA)
        return lab

    def pad(img):
        o = np.full((img.shape[0], Wt, 3), 12, np.uint8)
        o[:, :img.shape[1]] = img[:, :Wt]
        return o

    rows += [label("reference (frame crop)"), pad(fit(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), 110))]
    for i, r in enumerate(ranked):
        shown = []
        for R, C in r["_show"][:4]:
            ref, cand = ((np.clip(z, 0, 1) * 255).astype(np.uint8) for z in (R, C))
            ov = np.dstack([cand, ref, cand])
            bar = np.full((R.shape[0], 10, 3), 60, np.uint8)
            shown.append(pad(fit(np.hstack([cv2.cvtColor(ref, cv2.COLOR_GRAY2BGR), bar, cv2.cvtColor(cand, cv2.COLOR_GRAY2BGR), bar, ov]), 80)))
        rows += [label(f"{i + 1}. {r['font']} {r['weight']} {r.get('style', '')}  score {r['score']}  F1 {r['f1']}  "
                       f"track {r['tracking_em']}em  stroke x{r['stroke_ratio']}   [reference | render | overlay]")] + shown
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])


def eye_sheet(crop, text, ranked, path, outline):
    """the same words, theirs on top and one line for every candidate: the score cannot see that letters are uneven, cut by hand or friendly, an eye can"""
    from PIL import Image, ImageDraw
    k = 120 / crop.shape[0]
    top = Image.fromarray(crop).resize((max(1, int(crop.shape[1] * k)), 120))
    edge = np.concatenate([crop[:2].reshape(-1, 3), crop[-2:].reshape(-1, 3)])
    ground = tuple(int(v) for v in np.median(edge, 0))
    light = sum(ground) < 380
    rows, wide = [("theirs", top)], top.width
    for r in ranked:
        try:
            f = r["_load"](78)
            line = 6 if outline else 0
            b = ImageDraw.Draw(Image.new("RGB", (8, 8))).textbbox((0, 0), text, font=f, stroke_width=line)
            im = Image.new("RGB", (b[2] - b[0] + 40, 120), ground)
            ImageDraw.Draw(im).text((20 - b[0], 60 - (b[1] + b[3]) / 2), text, font=f, fill="#fff" if light or outline else "#111", stroke_width=line, stroke_fill="#111")
        except Exception:                                                        # noqa: BLE001  (a face without one of the letters)
            continue
        rows.append((f"{r['font']} {r['weight']} {r['score']}", im))
        wide = max(wide, im.width)
    S = Image.new("RGB", (min(wide, 2400) + 230, 126 * len(rows)), "#222")
    d = ImageDraw.Draw(S)
    for i, (name, im) in enumerate(rows):
        d.text((8, 126 * i + 52), name[:34], fill="#ffe27a")
        S.paste(im, (230, 126 * i))
    S.save(path, quality=90)
    print(f"{path}: theirs on top, then the same words in every candidate. Your eye decides, not the score")


# ================================================================ boxes
def boxes_mode(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rgb = grab(a.video, a.at)
    H, W = rgb.shape[:2]
    sc = min(1.0, 1280 / max(W, H))
    small = cv2.resize(rgb, (int(W * sc), int(H * sc)), interpolation=cv2.INTER_AREA) if sc < 1 else rgb
    fh = small.shape[0]
    g = luma(small)
    let, lines, diff = detect_text(g, fh, a.thresh)
    brighter = g > cv2.medianBlur(g, odd(fh / 20))
    m = let
    def pol(l):
        x, y, w, h, _ = l
        sub = let[y:y + h, x:x + w]
        return bool((sub & brighter[y:y + h, x:x + w]).sum() >= 0.5 * max(1, sub.sum()))

    # words -> lines: join pieces on the same row with a word-sized gap (same polarity only)
    lines = sorted(lines, key=lambda l: l[0])
    rows = []
    for l in lines:
        x, y, w, h, n = l
        lp = pol(l)
        for r in rows:
            rx0, ry0, rx1, ry1 = r["r"]
            vov = min(ry1, y + h) - max(ry0, y)
            gap = x - rx1
            if (r["p"] == lp and vov > 0.6 * min(h, ry1 - ry0) and 0.7 < h / (ry1 - ry0) < 1.4
                    and -h < gap < 1.3 * max(h, ry1 - ry0)):
                r["r"] = [min(rx0, x), min(ry0, y), max(rx1, x + w), max(ry1, y + h)]
                r["n"] += n
                break
        else:
            rows.append({"r": [x, y, x + w, y + h], "n": n, "p": lp})
    lines = [(r["r"][0], r["r"][1], r["r"][2] - r["r"][0], r["r"][3] - r["r"][1], r["n"], r["p"]) for r in rows]
    # lines -> blocks: stack lines of the same polarity that overlap horizontally and sit close
    lines = sorted(lines, key=lambda l: (l[1], l[0]))
    blocks = []
    for l in lines:
        x, y, w, h, n, lp = l
        for b in blocks:
            bx0, by0, bx1, by1 = b["r"]
            ov = min(bx1, x + w) - max(bx0, x)
            gap = y - by1
            if (b["p"] == lp and ov > 0.3 * min(w, bx1 - bx0) and -h < gap < 0.9 * max(h, b["lh"])
                    and 0.6 < h / b["lh"] < 1.6):
                b["r"] = [min(bx0, x), min(by0, y), max(bx1, x + w), max(by1, y + h)]
                b["lines"].append(l)
                break
        else:
            blocks.append({"r": [x, y, x + w, y + h], "lh": h, "lines": [l], "p": lp})
    res, weak = [], []
    vis = cv2.cvtColor(small, cv2.COLOR_RGB2BGR).copy()
    near_ink = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    for b in sorted(blocks, key=lambda b: (b["r"][1], b["r"][0])):
        x0, y0, x1, y1 = b["r"]
        blk = np.zeros_like(let)
        blk[y0:y1, x0:x1] = let[y0:y1, x0:x1]
        lt = blk & brighter
        dk = blk & ~brighter
        fill = lt if lt.sum() >= dk.sum() else dk
        tcol = small[fill].astype(float)
        # how sure: letter count, contrast, flat text colour
        n_let = sum(l[4] for l in b["lines"])
        contrast = float(diff[blk].mean()) if blk.any() else 0.0
        fmad = float(np.median(np.abs(tcol - np.median(tcol, 0)), 0).mean()) if len(tcol) else 99.0
        conf = (min(1.0, max(0.0, (n_let - 1) / 5)) + min(1.0, max(0.0, (contrast - 50) / 80))
                + min(1.0, max(0.0, 1 - fmad / 25))) / 3
        lh = [l[3] for l in b["lines"]]
        rl = row_lines(blk[y0:y1, x0:x1])
        core = [r[3] - r[2] for r in rl] or lh
        # background: pixels around the letters (not ink), in a ring a bit larger than the block
        p = int(max(3, 0.35 * np.median(lh)))
        X0, Y0, X1, Y1 = max(0, x0 - p), max(0, y0 - p), min(small.shape[1], x1 + p), min(fh, y1 + p)
        bgm = np.zeros_like(let)
        bgm[Y0:Y1, X0:X1] = True
        bgm &= ~near_ink
        bg = small[bgm].astype(float)
        bg_hex, boxed, bg_std = None, False, None
        if len(bg) > 20:
            bg_hex = to_hex(np.median(bg, 0))
            bg_std = float(np.median(np.abs(bg - np.median(bg, 0)), 0).mean())
            # a box: the area around the text is flat AND differs from what lies just outside it
            q = int(max(4, 0.9 * np.median(lh)))
            OX0, OY0, OX1, OY1 = max(0, x0 - q * 2), max(0, y0 - q * 2), min(small.shape[1], x1 + q * 2), min(fh, y1 + q * 2)
            outer = np.zeros_like(let)
            outer[OY0:OY1, OX0:OX1] = True
            outer[Y0:Y1, X0:X1] = False
            outside = small[outer & ~near_ink].astype(float)
            flat = bg_std < 10
            if len(outside) > 20:
                dist = float(np.abs(np.median(outside, 0) - np.median(bg, 0)).max())
                out_flat = float(np.median(np.abs(outside - np.median(outside, 0)), 0).mean()) < 6
                boxed = flat and dist > 20 and (dist > 35 or not out_flat)
        rec = {"i": None, "confidence": r3(conf), "letters": int(n_let), "box": [r3(x0 / small.shape[1]), r3(y0 / fh), r3((x1 - x0) / small.shape[1]), r3((y1 - y0) / fh)],
               "lines": len(b["lines"]), "line_h_pct": r3(100 * float(np.median(lh)) / fh),
               "core_h_pct": r3(100 * float(np.median(core)) / fh),
               "text_color": to_hex(np.median(tcol, 0)) if len(tcol) else None,
               "text_polarity": "light" if fill is lt else "dark",
               "background": bg_hex, "background_flat": bool(bg_std is not None and bg_std < 10),
               "on_box": bool(boxed)}
        if conf < a.min_conf:
            weak.append(rec)
            cv2.rectangle(vis, (x0, y0), (x1, y1), (110, 110, 110), 1)
            continue
        rec["i"] = len(res)
        res.append(rec)
        cv2.rectangle(vis, (x0, y0), (x1, y1), (0, 255, 255) if boxed else (0, 200, 0), 2)
        cv2.putText(vis, str(rec["i"]), (x0, max(12, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2,
                    cv2.LINE_AA)
    result = {"mode": "boxes", "video": str(a.video), "at": a.at, "frame": [W, H], "blocks": res,
              "weak": weak,
              "note": "pixel-based: sharp letter-sized detail can pass as text; check boxes.jpg (yellow = text on "
                      "a box, green = text on the picture, thin grey = weak candidates below --min-conf, in 'weak')"}
    (out / "boxes.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    cv2.imwrite(str(out / "boxes.jpg"), vis, [cv2.IMWRITE_JPEG_QUALITY, 88])
    for r in res:
        print(f"  {r['i']:2d} conf {r['confidence']:.2f} box {r['box']}  {r['lines']}L  h {r['core_h_pct']}%  text #{r['text_color']}  "
              f"bg #{r['background']}{' BOX' if r['on_box'] else ''}")
    print(f"-> {out / 'boxes.json'}  {out / 'boxes.jpg'}")


# ================================================================ type-on
def typeon_mode(a):
    """Letters typed on: when each letter of the final text appears, in reading order."""
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    info = probe(a.video)
    W, H = info["w"], info["h"]
    fps = a.fps or info["fps"]
    box = [float(v) for v in a.box.split(",")]
    if any(v > 1 for v in box):
        box = [box[0] / W, box[1] / H, box[2] / W, box[3] / H]
    x0, y0 = int(box[0] * W) // 2 * 2, int(box[1] * H) // 2 * 2
    bw, bh = int(math.ceil(box[2] * W / 2)) * 2, int(math.ceil(box[3] * H / 2)) * 2
    bw, bh = min(bw, W - x0), min(bh, H - y0)
    vf = f"crop={bw}:{bh}:{x0}:{y0}"
    seq = list(frames(a.video, a.start, a.end - a.start, fps, vf, bw, bh))
    if len(seq) < 4:
        sys.exit("fewer than 4 frames in the window")
    k = odd(min(255, max(H / 20, 1.2 * bh)))

    def masks(rgb):
        g = luma(rgb).astype(np.int16)
        med = cv2.medianBlur(luma(rgb), k).astype(np.int16)
        return (g - med > a.thresh), (med - g > a.thresh)
    # the final text: the frame with the most text ink among the last quarter (the text is complete there)
    tail = seq[-max(2, len(seq) // 4):]
    cand = []
    for rgb in tail:
        lm, dm = masks(rgb)
        for pol, m in (("light", lm), ("dark", dm)):
            _, lines = text_lines(m, H, None, a.thresh, min_letters=1)
            cand.append((sum(l[4] for l in lines), pol, rgb, m))
    nlet, pol, final, fmask = max(cand, key=lambda c: c[0])
    if a.polarity in ("light", "dark"):
        pol = a.polarity
        fmask = masks(final)[0 if pol == "light" else 1]
    # the letters' fill colour (or --color): letters = pixels of that colour, so an outline or an extrusion
    # around them keeps them apart, and the background never counts
    if a.color:
        hx = a.color.lstrip("#")
        fill_rgb = np.array([int(hx[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
    else:
        fill_rgb = np.median(final[fmask], 0).astype(np.float32) if fmask.any() else np.array([255, 255, 255], np.float32)
    fill_lab = cv2.cvtColor(fill_rgb.reshape(1, 1, 3) / 255.0, cv2.COLOR_RGB2Lab)[0, 0]

    def colour_mask(rgb):
        lab_ = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
        return np.linalg.norm(lab_ - fill_lab, axis=2) < a.color_tol
    fm = colour_mask(final)
    fm = cv2.morphologyEx(fm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(fm.astype(np.uint8), 8)
    hmax = np.percentile(st[1:, 3], 90) if n > 1 else 0
    comps = [j for j in range(1, n) if st[j, 3] >= 0.35 * hmax and st[j, 4] >= 12
             and not (st[j, 0] == 0 or st[j, 0] + st[j, 2] >= bw)]          # cut by the box edge: not a letter
    letters = []
    for j in sorted(comps, key=lambda j: st[j, 0]):
        x, y, w, h, area = st[j]
        letters.append({"ids": [j], "x": int(x), "y": int(y), "w": int(w), "h": int(h)})
    final_rgb = final
    cover = np.zeros((len(letters), len(seq)))
    pix = [np.isin(lab, L["ids"]) for L in letters]
    for t, rgb in enumerate(seq):
        m = colour_mask(rgb)
        for i, px in enumerate(pix):
            cover[i, t] = (m & px).sum() / max(1, px.sum())
    res_letters = []
    for i, L in enumerate(letters):
        c = cover[i]
        on = np.nonzero(c >= 0.5)[0]
        if not len(on):
            continue
        # the start of the last run of "on" frames that lasts to the end (a flash or a frame before the text
        # that happens to share its colour does not count); a single-frame dropout is ignored
        off = c < 0.5
        lone = off & np.r_[False, ~off[:-1]] & np.r_[~off[1:], False]
        off = off & ~lone
        offs = np.nonzero(off)[0]
        t50 = int(offs[-1]) + 1 if len(offs) else 0
        if t50 >= len(c):
            continue
        t10 = max([t for t in range(t50 + 1) if c[t] < 0.1], default=-1) + 1
        t90 = next((t for t in range(t50, len(c)) if c[t] >= 0.9), t50)
        res_letters.append({**L, "appear_frame": t50, "appear_s": r3(a.start + t50 / fps),
                            "grow_frames": int(max(0, t90 - t10)) + 1})
    if not res_letters:
        sys.exit("no letters found in the box (check --box / --start / --end / --polarity)")
    # reading order: lines by y, then x
    hmed = float(np.median([L["h"] for L in res_letters]))
    ys_ = sorted(res_letters, key=lambda L: L["y"] + L["h"] / 2)
    line_id, cur, last_c = {}, 0, None
    for L in ys_:
        c_ = L["y"] + L["h"] / 2
        if last_c is not None and c_ - last_c > 0.6 * hmed:
            cur += 1
        line_id[id(L)] = cur
        last_c = c_
    res_letters.sort(key=lambda L: (line_id[id(L)], L["x"]))
    tt = np.array([L["appear_frame"] for L in res_letters], float)
    gaps = []
    for i in range(1, len(res_letters)):
        A, B = res_letters[i - 1], res_letters[i]
        gaps.append(B["x"] - (A["x"] + A["w"]))
    gaps = np.array(gaps, float)
    if len(gaps):
        pos_g = gaps[gaps > -0.2 * hmed]
        word_gap = gaps > max(0.22 * hmed, 2.2 * float(np.median(pos_g)) if len(pos_g) else 0.0)
    else:
        word_gap = np.zeros(0, bool)
    d = np.diff(tt)
    span = tt.max() - tt.min()
    if span <= 1:
        mode = "all at once"
    elif len(d) and (d[~word_gap] <= 0.5).mean() > 0.7 and word_gap.any() and (d[word_gap] >= 1).mean() > 0.6:
        mode = "per word"
    else:
        mode = "per letter"
    # frames per letter: the slope of appearance frame over letter index (a typist that alternates 1 and 2
    # frames per letter is 1.5, not the median 1); the median step inside words is kept too
    inside = d[~word_gap] if len(d) else d
    step_median = float(np.median(inside[inside > 0])) if (inside > 0).any() else None
    step = float(np.polyfit(np.arange(len(tt)), tt, 1)[0]) if len(tt) >= 3 and span > 1 else step_median
    if step is not None and step <= 0:
        step = step_median
    n_chars = len(res_letters)
    text_chars = len(re.sub(r"\s", "", a.text)) if a.text else None
    method = "letters"
    front = None
    if text_chars and n_chars < 0.6 * text_chars:
        # letters touch (outlined / extruded type): use the reveal front over the columns instead
        method = "columns (letters touch)"
        colm = fm.any(0)
        cols = np.nonzero(colm)[0]
        first = []
        for cx in cols:
            colpx = fm[:, cx]
            seen = None
            for t, rgb in enumerate(seq):
                m = colour_mask(rgb)[:, cx]
                if (m & colpx).sum() >= 0.5 * colpx.sum():
                    seen = t
                    break
            first.append(seen if seen is not None else len(seq))
        first = np.array(first, float)
        okc = first < len(seq)
        if okc.sum() >= 5 and np.ptp(first[okc]) >= 1:
            sl = np.polyfit(first[okc], cols[okc], 1)[0]          # px per frame
            width = cols.max() - cols.min() + 1
            front = {"px_per_s": r3(sl * fps), "chars_per_s": r3(sl * fps / (width / text_chars))}
    cps = None
    if mode == "all at once":
        cps = None
    elif front:
        cps = front["chars_per_s"]
    elif step:
        cps = fps / step if mode == "per letter" else None
    words = int(word_gap.sum()) + 1
    word_times = [res_letters[0]["appear_frame"]] + [res_letters[i + 1]["appear_frame"] for i in np.nonzero(word_gap)[0]]
    res = {"mode": "typeon", "video": str(a.video), "range_s": [a.start, a.end], "fps": r3(fps), "box": box,
           "polarity": pol, "fill_color": to_hex(fill_rgb), "letters_found": n_chars, "text_chars": text_chars, "method": method,
           "reveal": mode, "frames_per_letter": r3(step) if mode == "per letter" else None,
           "frames_per_letter_median_step": r3(step_median) if mode == "per letter" else None,
           "chars_per_s": r3(cps) if cps else None,
           "words": words, "word_start_frames": [int(v) for v in word_times],
           "frames_per_word": r3(float(np.median(np.diff(word_times)))) if len(word_times) > 1 else None,
           "pause_at_word_gap_frames": r3(float(np.median(d[word_gap]))) if len(d) and word_gap.any() else None,
           "letter_grow_frames": stats([L["grow_frames"] for L in res_letters], 1),
           "first_letter_s": r3(a.start + tt.min() / fps), "last_letter_s": r3(a.start + tt.max() / fps),
           "front": front, "letters": res_letters,
           "note": "appear = first frame with half of the letter's final ink (and it stays); grow = frames from 10 % "
                   "to 90 % of its ink (a letter scaling or fading in). Check typeon.jpg."}
    (out / "typeon.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    # sheet: the final crop with numbered letters, then the frames of the reveal
    vis = cv2.cvtColor(final_rgb, cv2.COLOR_RGB2BGR).copy()
    for i, L in enumerate(res_letters):
        cv2.rectangle(vis, (L["x"], L["y"]), (L["x"] + L["w"], L["y"] + L["h"]), (0, 255, 0), 1)
        cv2.putText(vis, str(L["appear_frame"]), (L["x"], max(10, L["y"] - 3)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (0, 0, 255), 1, cv2.LINE_AA)
    t0f, t1f = int(tt.min()), int(tt.max())
    picks = list(range(max(0, t0f - 1), min(len(seq), t1f + 3)))[:24]
    tiles = [cv2.cvtColor(seq[t], cv2.COLOR_RGB2BGR) for t in picks]
    tw = min(bw, 480)
    th = max(1, int(bh * tw / bw))
    rows = [cv2.resize(vis, (tw, th))]
    for t, im in zip(picks, tiles):
        im = cv2.resize(im, (tw, th))
        cv2.putText(im, f"f{t}", (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1, cv2.LINE_AA)
        rows.append(im)
    cols_ = 4
    while len(rows) % cols_:
        rows.append(np.zeros_like(rows[0]))
    sheet = np.vstack([np.hstack(rows[r:r + cols_]) for r in range(0, len(rows), cols_)])
    cv2.imwrite(str(out / "typeon.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"{n_chars} letters ({method}), {mode}: "
          + (f"{res['chars_per_s']} chars/s, {res['frames_per_letter']} frames per letter, " if res["chars_per_s"] else "")
          + f"{words} word(s) starting at frames {res['word_start_frames']}, letter grow "
          f"{res['letter_grow_frames']['median'] if res['letter_grow_frames'] else '-'} frames, "
          f"first {res['first_letter_s']} s, last {res['last_letter_s']} s")
    print(f"-> {out / 'typeon.json'}  {out / 'typeon.jpg'}")


# ================================================================ main
def main():
    if len(sys.argv) > 1 and sys.argv[1] == "patch":
        import patch_font
        sys.exit(patch_font.main(sys.argv[2:]))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["cards", "font", "boxes", "typeon"])
    ap.add_argument("video")
    ap.add_argument("--out", required=True, help="output folder")
    ap.add_argument("--thresh", type=float, default=40, help="ink = pixels this far (0-255) from the local median")
    # cards
    ap.add_argument("--band", help="y0,y1 fractions of the frame height (default: found automatically)")
    ap.add_argument("--transcript", help="analyze.py --transcribe transcript.json, for words per card and lead/lag")
    ap.add_argument("--start", "--from", dest="start", type=float, default=0.0)
    ap.add_argument("--end", "--to", dest="end", type=float, default=None)
    ap.add_argument("--fps", type=float, default=None, help="analysis fps (default: the video's, max 30)")
    ap.add_argument("--split", type=float, default=0.55,
                    help="new card when less than this share of the previous frame's ink is still there")
    ap.add_argument("--min-card", type=float, default=0.2, help="drop cards shorter than this (s)")
    # font / boxes
    ap.add_argument("--at", type=float, help="time of the frame (s)")
    ap.add_argument("--box", help="x,y,w,h fractions of the frame around the text")
    ap.add_argument("--text", help='the words shown, exactly (case matters); "|" = line break')
    ap.add_argument("--line", action="append", metavar="AT;BOX;TEXT", help="font: one more line of the same face, from another moment; repeat")
    ap.add_argument("--fonts", help=f"candidate Google Fonts families (default: {DEFAULT_FONTS})")
    ap.add_argument("--font-dir", help="use .ttf/.otf files from this folder instead of downloading")
    ap.add_argument("--polarity", default="auto", choices=["auto", "light", "dark", "outline"],
                    help="text lighter or darker than its background; outline: letters with a line round them (white with a black edge), the letters inside the line are compared (leave full stops and commas out of box and text)")
    ap.add_argument("--min-conf", type=float, default=0.6, help="boxes: hide blocks less sure than this (0-1)")
    ap.add_argument("--top", type=int, default=8, help="candidates drawn in font_match.jpg")
    ap.add_argument("--italic", default="auto", choices=["auto", "yes", "no"],
                    help="font: try italic faces and a synthetic slant (auto: when the ink leans >= 6 degrees)")
    ap.add_argument("--no-upscale", action="store_true", help="font: do not enlarge small text before measuring")
    ap.add_argument("--color", help="typeon: the letters' fill colour (hex); default: measured on the last frame")
    ap.add_argument("--color-tol", type=float, default=22.0, help="typeon: Lab distance from the fill colour")
    a = ap.parse_args()
    if not Path(a.video).exists():
        sys.exit(f"not found: {a.video}")
    if a.mode == "cards":
        cards_mode(a)
    elif a.mode == "font":
        if a.at is None or not a.box or not a.text:
            sys.exit("font mode needs --at, --box and --text")
        font_mode(a)
    elif a.mode == "typeon":
        if not a.box or a.end is None:
            sys.exit("typeon mode needs --box and --start / --end")
        typeon_mode(a)
    else:
        if a.at is None:
            sys.exit("boxes mode needs --at")
        boxes_mode(a)


if __name__ == "__main__":
    main()
