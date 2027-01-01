#!/usr/bin/env python3
"""
stills_check.py - the cheap checks BEFORE the full render (route C / shotbook projects, any project with a
timeline.json + shots.json): a handful of stills per shot instead of a render -> gate -> fix loop.

    python stills_check.py times PROJECT                 -> the --at list (entry, middle, exit of every shot, and the
                                                            first and last settled frame of every declared text)
    npx hyperframes@0.8.162 snapshot PROJECT --at <list> --no-end --keep --describe false -o STILLS   (on the render
                                                            host: about 1 min on a GPU pod)
    python stills_check.py check PROJECT --stills STILLS [--out PROJECT/audit] [--jobs N] [--strict]
    python stills_check.py check PROJECT --video FINAL.mp4 --out review/fidelity     (the end review: the same checks
                                                            and pair sheets from the delivered film's frames)

check writes
    audit/STILLS.md          | B1 | 0:08.50 | text-cut | ... |  rows, the same table format as FINISH_AUDIT.md (run.py's
                             audit step reads either; dismiss a row in review/DISMISSED.md as `- part1 B1 text-cut: why`)
    audit/pairs_NN.jpg       every shot's entry / middle / exit still next to its reference moment at the same offsets
                             (shots.json: ref, at): LOOK AT THEM before rendering - scale, closeness, stacking, what moves
    audit/stills_NN.jpg      the stills in order, with their times
Checks (blockers): a declared title / headline found by OCR closer than 2.5 % of the frame to an edge (text-cut);
finish rules (RULES.md): `check` also opens every shot page and measures it (lib/finish_rules.py: outlines,
insets, short shots and layers, cut text, labels that leave, card margins, split phrases), and looks at what the devices
declare on the stills themselves:
  card-margin  text inside a card closer than its `pad` (>= 6 % of the card width) to a card edge (cards=[...])
  inset-fit    footage inside a frame (TV / laptop / phone / window) that does not cover the screen region: an edge band
               of the screen that is not the footage (the photo's old screen, a gap, the bezel), or content whose
               aspect (vertical, letterboxed, phone-over-blur) does not match the screen (insets=[...])
  box-fit      an outline that does not hug its target (cuts into it, or a gap wider than 35 % of the target height /
               36 px) (boxes=[...]); box-missing when the outline's own colour is not found there.
    python stills_check.py rules PROJECT [--only S03,S04] [--style style.json] [--out DIR]   (no stills: a builder checks
                                                            its own shots right after writing them)
    python stills_check.py pack STYLE_DIR [--only ID,ID]    (the same rules on every device's proof project:
                                                            STYLE_DIR/proof/FINISH.md, required by run.py)
    python stills_check.py byeye PROJECT --out review/FINISH_BYEYE.md   (the by-eye sheet: one row per shot to answer)
  empty-share  (rule R37, lib/empty_share.py) more than 1.6 times as many pictures of empty white, paper or one flat colour as the channel's emptiest video,
               read from the style's fingerprint.json; the worst scenes are named. A kit without that number: a note, no blocker.
    python stills_check.py empty PROJECT [--stills DIR | --video FILM] [--style style.json] [--beside VIDEO...]   (this check alone; without stills it takes
                                                            them itself, only of scenes that changed; --beside: PROJECT/audit/beside.jpg,
                                                            ten pictures of the channel beside ten of the film)
Warnings: a declared title / headline the OCR could not read as written (text-ocr-miss: look at the still; it is
mostly a stylised title that reads cleanly by eye; --strict makes it a blocker again, text-unreadable), a
still that is almost flat (one colour over > 92 % of the frame) outside the first and last 0.2 s.
Speed: frames, reference frames and the OCR run in --jobs threads (default 3/4 of the CPU threads); reference frames
are kept in OUT/_refcache (the reference does not change between checks); with --video the frames in OUT/_frames are
pulled again only when the video changed.
Needs: rapidocr_onnxruntime, Pillow, numpy, ffmpeg.
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

EDGE = 0.025
THUMB = (320, 180)


def load(pr):
    if not (pr / "timeline.json").exists():
        sys.exit(f"{pr / 'timeline.json'} is not there: book the scenes first (shotbook.py book {pr} --style STYLE/style.json --words build/words.json)")
    tl = json.loads((pr / "timeline.json").read_text(encoding="utf-8"))
    sh = json.loads((pr / "shots.json").read_text(encoding="utf-8")) if (pr / "shots.json").exists() else {"shots": []}
    return tl, sh


def shot_times(tl, sh):
    fps = tl.get("fps", 30)
    rows = []
    if sh.get("shots"):
        for r in sh["shots"]:
            s0, s1 = r["start_f"] / fps, r["end_f"] / fps
            rows.append((r["id"], s0, s1, r))
    else:
        for r in tl["shots"]:
            rows.append((r["id"], r["start"], r["end"], r))
    return rows


def texts_of(r):
    """the texts of one row of the timeline that have a time: [{"text", "start", "end"}] in film seconds; without an end they stay to the end of the scene"""
    _lib()
    import shotbook
    return [dict(x, start=float(x["start"]), end=float(x["end"] if x.get("end") is not None else r["end"])) for x in shotbook.declared(r.get("texts")) if x.get("start") is not None and x.get("text")]


def at_list(tl, sh):
    ts = set()
    for _, s0, s1, _ in shot_times(tl, sh):
        d = s1 - s0
        for f in (min(0.12, d / 4), d / 2, d - min(0.12, d / 4)):
            ts.add(round(s0 + f, 2))
    for r in tl["shots"]:
        for x in texts_of(r):
            ts.add(round(x["start"] + 0.05, 2))
            ts.add(round(x["end"] - 0.05, 2))
        for t in finish_times(r):
            ts.add(t)
    return sorted(ts)


# ------------------------------------------------------------------ finish checks on the stills
# Devices declare what they place (shotbook meta, copied into timeline.json shots):
#   cards  = [{box:[x0,y0,x1,y1], zone:[...], pad:px, settled:t, end:t}]   text inside a card keeps `pad` px from its edges
#   insets = [{quad:[[x,y]x4 TL,TR,BR,BL], at:t, src:'assets/x.mp4'|image, src_t:s}]  footage inside a frame's screen
#   boxes  = [{box:[x0,y0,x1,y1], target:[x0,y0,x1,y1], at:t, kind:'text'|'screen'|'object'}]  an outline drawn around a
#            target: the drawn line must hug the target (both declared AND measured on the still, in its own colour)
def finish_times(r):
    out = []
    for c in r.get("cards") or []:
        out += [round(float(c["settled"]), 2), round(float(c["end"]) - 0.1, 2)]
    for i in (r.get("insets") or []) + (r.get("boxes") or []):
        out.append(round(float(i["at"]), 2))
    return out


def card_margin(im, c):
    """measured text margin inside a card: ink = pixels far from the card's dominant colour inside its text zone;
    returns (margin px, side) or None when the zone holds no ink"""
    a = np.asarray(im.convert("RGB")).astype(int)
    x0, y0, x1, y1 = [int(v) for v in c["box"]]
    zx0, zy0, zx1, zy1 = [int(v) for v in c.get("zone") or c["box"]]
    z = a[max(0, zy0):zy1, max(0, zx0):zx1]
    if z.size == 0:
        return None
    q = (z // 16).reshape(-1, 3)
    keys, cnt = np.unique(q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2], return_counts=True)
    k = keys[cnt.argmax()]
    fill = np.array([k // 256, (k // 16) % 16, k % 16]) * 16 + 8
    ink = np.abs(z - fill).sum(axis=2) > 110
    cols, rows_ = np.where(ink.sum(axis=0) > 2)[0], np.where(ink.sum(axis=1) > 2)[0]
    if not len(cols) or not len(rows_):
        return None
    ix0, ix1, iy0, iy1 = zx0 + cols[0], zx0 + cols[-1], zy0 + rows_[0], zy0 + rows_[-1]
    sides = {"left": ix0 - x0, "top": iy0 - y0, "right": x1 - ix1, "bottom": y1 - iy1}
    side = min(sides, key=sides.get)
    return sides[side], side


def content_aspect(im):
    """aspect (w/h) of the real picture inside a 16:9 frame: drops black letterbox rows / pillar columns and a blurred
    fill on the sides (a vertical phone capture over its own blur). Returns (aspect, kind)."""
    g = np.asarray(im.convert("L").resize((320, 180))).astype(float)
    k = (im.width / im.height) / (16 / 9)      # the thumb squeezes a non-16:9 source (a square panel clip): give its shape back
    if g.mean() < 6:
        return 16 / 9 * k, "dark"

    def picture(ax):
        """rows / columns inside the bars. A bar is black, flat and there on both sides; a dark corner of a set is not"""
        bar = (np.percentile(g, 98, axis=ax) < 26) & (g.std(axis=ax) < 4)
        n, a, b = len(bar), 0, 0
        while a < n and bar[a]:
            a += 1
        while b < n - a and bar[n - 1 - b]:
            b += 1
        return np.arange(a, n - b) if min(a, b) >= .02 * n and abs(a - b) <= .05 * n else np.arange(n)
    rows_, cols = picture(1), picture(0)
    g2 = g[rows_[0]:rows_[-1] + 1, cols[0]:cols[-1] + 1]
    sharp = np.abs(np.diff(g2, axis=1))[:-1, :] + np.abs(np.diff(g2, axis=0))[:, :-1]
    prof = sharp.mean(axis=0)
    n = len(prof)
    mid = np.median(prof[int(n * .4):int(n * .6)]) or 1e-6
    soft = prof < .3 * mid
    l = 0
    while l < n and soft[l]:
        l += 1
    r_ = 0
    while r_ < n and soft[n - 1 - r_]:
        r_ += 1
    strip = min(l, r_) > .08 * n
    if strip:                                                  # a recording over its blur ENDS on two straight upright edges at the
        up = (np.abs(g2[:, 2:] - g2[:, :-2]) > 7).mean(axis=0)  # same distance from the middle; a logo on a soft sky does not
        h = len(up) // 2
        a, b = int(up[:h].argmax()), int(up[h:].argmax()) + h
        sides = np.concatenate([g2[:, :max(1, l)].ravel(), g2[:, n - max(1, r_):].ravel()])
        strip = min(up[a], up[b]) >= .6 and abs(a + b - len(up) + 1) <= .03 * n and sides.std() >= 3
        l, r_ = a + 1, len(up) - b                             # and those edges are the picture's
    w = len(cols) - (l + r_ if strip else 0)
    kind = "blur-sides" if strip else ("letterbox" if len(rows_) < 170 or len(cols) < 310 else "full")
    return w / max(1, len(rows_)) * k, kind


def side_light(im, asp):
    """how bright the blurred sides are next to the picture (1 = as bright, under .55 = a screen floating on a dark ground)"""
    g = np.asarray(im.convert("L").resize((320, 180))).astype(float)
    half = int(160 * min(1., asp / (im.width / im.height)))
    mid, side = g[:, 160 - half:160 + half], np.concatenate([g[:, :160 - half - 4].ravel(), g[:, 164 + half:].ravel()])
    return float(side.mean() / max(1., mid.mean())) if side.size else 1.


def src_frame(src, t, pr, cache):
    p = Path(src) if Path(src).is_absolute() else pr / src
    key = (str(p), round(float(t), 2))
    if key in cache:
        return cache[key]
    im = None
    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        im = Image.open(p).convert("RGB")
    elif p.exists():
        f = cache.setdefault("_dir", Path(os.environ.get("TEMP", ".")) / "stills_check_src")
        f.mkdir(exist_ok=True)
        o = f / (re.sub(r"\W", "_", p.stem) + f"_{t:.2f}.png")
        if not o.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{float(t):.3f}", "-i", str(p), "-frames:v", "1", str(o)],
                           stdin=subprocess.DEVNULL)
        im = Image.open(o).convert("RGB") if o.exists() else None
    cache[key] = im
    return im


def inset_fit(im, ins, srcim):
    """is the inset's screen fully covered by its footage? The still's screen quad is warped back to a rectangle and
    compared (normalised correlation) with the source frame cover-fitted to it: the centre must match; an edge band
    that does not (the photo's old screen, a gap, the bezel) = foreign pixels. Returns (ok, detail)."""
    q = ins["quad"]
    xs, ys = [p[0] for p in q], [p[1] for p in q]
    sw = (abs(q[1][0] - q[0][0]) + abs(q[2][0] - q[3][0])) / 2
    sh = (abs(q[3][1] - q[0][1]) + abs(q[2][1] - q[1][1])) / 2
    W = 256
    H = max(16, int(W * sh / max(1, sw)))
    data = [q[0][0], q[0][1], q[3][0], q[3][1], q[2][0], q[2][1], q[1][0], q[1][1]]
    scr = np.asarray(im.convert("L").transform((W, H), Image.QUAD, data, Image.BILINEAR)).astype(float)
    detail = []
    if srcim is not None:
        sa, ta = srcim.width / srcim.height, W / H
        if sa > ta:
            cw = srcim.height * ta
            box = ((srcim.width - cw) / 2, 0, (srcim.width + cw) / 2, srcim.height)
        else:
            ch = srcim.width / ta
            box = (0, (srcim.height - ch) / 2, srcim.width, (srcim.height + ch) / 2)
        ref = np.asarray(srcim.convert("L").crop([int(v) for v in box]).resize((W, H))).astype(float)

        def corr(a, b):
            a, b = a - a.mean(), b - b.mean()
            d = np.sqrt((a * a).sum() * (b * b).sum())
            return float((a * b).sum() / d) if d > 1e-6 else 0.0
        bw, bh = max(2, int(W * .03)), max(2, int(H * .03))
        centre = corr(scr[int(H * .2):int(H * .8), int(W * .2):int(W * .8)], ref[int(H * .2):int(H * .8), int(W * .2):int(W * .8)])
        bands = {"left": (slice(None), slice(0, bw)), "right": (slice(None), slice(W - bw, W)),
                 "top": (slice(0, bh), slice(None)), "bottom": (slice(H - bh, H), slice(None))}
        if centre < .35:
            return None, f"centre does not match its source (corr {centre:.2f}): look at the still"
        for side, sl in bands.items():
            c = corr(scr[sl], ref[sl])
            # a flat band (sky, black) correlates poorly by itself: also compare the band's mean level
            lvl = abs(scr[sl].mean() - ref[sl].mean())
            if c < .15 and lvl > 28:
                detail.append(f"{side} edge is not its footage (corr {c:.2f}, level off {lvl:.0f})")
        a_src, kind = content_aspect(srcim)
        a_scr = sw / max(1, sh)
        if kind in ("blur-sides", "letterbox") or abs(a_src / a_scr - 1) > .15:
            detail.append(f"content aspect {a_src:.2f} ({kind}) in a {a_scr:.2f} screen")
    return not detail, "; ".join(detail)


def outline_colours(audit):
    """the outlines' own colours as measured in the page (lib/finish_rules.py): {shot: [(box, (r, g, b))]}"""
    try:
        geo = json.loads((audit / "_geometry.json").read_text(encoding="utf-8"))
    except Exception:                                           # noqa: BLE001
        return {}
    out = {}
    for sid, g in geo.items():
        for b in g["geo"].get("boxes") or []:
            m = re.findall(r"[\d.]+", b.get("color") or "")
            if len(m) >= 3:
                out.setdefault(sid, []).append((b["box"], tuple(int(float(v)) for v in m[:3])))
    return out


def outline_bbox(im, box, rgb, grow=60):
    """the drawn outline near a declared box: bbox of the pixels of its colour in the box grown by `grow` px"""
    a = np.asarray(im.convert("RGB")).astype(int)
    x0, y0, x1, y1 = [int(v) for v in box]
    X0, Y0 = max(0, x0 - grow), max(0, y0 - grow)
    X1, Y1 = min(a.shape[1], x1 + grow), min(a.shape[0], y1 + grow)
    hit = np.abs(a[Y0:Y1, X0:X1] - np.array(rgb)).sum(axis=2) < 110
    # a side of the box is a long run of its colour; stray pixels of the same colour are not
    cols, rows_ = np.where(hit.sum(axis=0) > .3 * (y1 - y0))[0], np.where(hit.sum(axis=1) > .3 * (x1 - x0))[0]
    if len(cols) < 2 or len(rows_) < 2:
        return None
    return [X0 + cols[0], Y0 + rows_[0], X0 + cols[-1], Y0 + rows_[-1]]


def still(stills, t, listing=None):
    for name in (f"at-{t:g}s", f"at-{t:.2f}s", f"at-{t:.1f}s"):
        for ext in (".png", ".jpg"):
            p = stills / (name + ext)
            if p.exists():
                return p
    cands = []
    for p in listing if listing is not None else list(stills.glob("at-*s.png")) + list(stills.glob("at-*s.jpg")):
        m = re.match(r"at-([\d.]+)s\.(png|jpg)", p.name)
        if m:
            cands.append((abs(float(m.group(1)) - t), p))
    cands.sort()
    return cands[0][1] if cands and cands[0][0] < 0.02 else None


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def ocr_lines(engine, img):
    res, _ = engine(np.asarray(img.convert("RGB")))
    out = []
    for box, text, conf in res or []:
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        out.append((text, (min(xs), min(ys), max(xs), max(ys)), conf))
    return out


def find(lines, want, W, H):
    w = norm(want)
    best = (0, None)
    for text, box, _ in lines:
        r = difflib.SequenceMatcher(None, w, norm(text)).ratio()
        if w and w in norm(text):
            r = max(r, 0.99)
        if r > best[0]:
            best = (r, box)
    # a line split in two by the OCR: try neighbours joined
    for i, (t1, b1, _) in enumerate(lines):
        for t2, b2, _ in lines[i + 1:i + 3]:
            r = difflib.SequenceMatcher(None, w, norm(t1 + t2)).ratio()
            if r > best[0]:
                best = (r, (min(b1[0], b2[0]), min(b1[1], b2[1]), max(b1[2], b2[2]), max(b1[3], b2[3])))
    return best


def ref_frame(ref, t, w, h, tmp):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{max(t, 0):.3f}", "-i", ref, "-frames:v", "1", "-vf",
                    f"scale={w}:{h}", str(tmp)], check=False, stdin=subprocess.DEVNULL)
    return Image.open(tmp).convert("RGB") if tmp.exists() else Image.new("RGB", (w, h), "gray")


def ref_cached(ref, t, w, h, folder):
    """a reference frame, kept on disk: the reference video never changes between checks"""
    import hashlib
    f = folder / (hashlib.sha1(f"{Path(ref).resolve()}|{os.path.getsize(ref)}|{max(t, 0):.3f}|{w}x{h}".encode())
                  .hexdigest()[:20] + ".jpg")
    if not f.exists():
        tmp = f.with_name(f.stem + f".{threading.get_ident()}.jpg")
        im = ref_frame(ref, t, w, h, tmp)
        if tmp.exists():
            os.replace(tmp, f)
        return im
    return Image.open(f).convert("RGB")


def video_stamp(v):
    st = os.stat(v)
    return f"{Path(v).resolve()}|{st.st_size}|{int(st.st_mtime)}"


def default_jobs():
    """$VSR_JOBS when set (a machine of its own: VSR_JOBS=12), else half the CPU threads, max 4: the PC stays usable"""
    env = os.environ.get("VSR_JOBS", "").strip()
    if env.isdigit() and int(env) > 0:
        return int(env)
    return max(1, min(4, (os.cpu_count() or 4) // 2))


def below_normal():
    """this process and its ffmpeg children below normal (priority.py), so the PC stays usable; set again with the
    right ctypes types, since priority.apply leaves the calling process itself at normal on Windows"""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
    try:
        import priority
        lv = priority.apply()
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            k32.SetPriorityClass(k32.GetCurrentProcess(), priority.LEVELS[lv][0])
    except Exception:                                           # noqa: BLE001
        pass


def quiet_ocr_threads(n=2):
    """RapidOCR's onnxruntime sessions take every core and spin while they wait: with one engine per thread that
    burns the CPU. Each session here: n threads, no spinning (the same results)."""
    try:
        import onnxruntime as ort
        import rapidocr_onnxruntime.utils as ru
        base = ort.SessionOptions

        def opts():
            so = base()
            so.intra_op_num_threads = n
            so.inter_op_num_threads = 1
            so.add_session_config_entry("session.intra_op.allow_spinning", "0")
            return so
        ru.SessionOptions = opts
        sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
        from ocr_compat import _two_threads
        _two_threads()
    except Exception:                                           # noqa: BLE001
        pass


def _lib():
    for d in (Path(__file__).resolve().parent, Path(__file__).resolve().parent / "lib"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    import finish_rules
    return finish_rules


def _empty():
    _lib()
    import empty_share
    return empty_share


def empty_cmd(a):
    """rule R37 alone: is the film emptier than the channel?"""
    below_normal()
    es, pr = _empty(), Path(a.project)
    ref = es.style_range(pr, a.style)
    rows = es.of_project(pr, a.stills, a.video)
    if a.beside:
        print("ten of the channel | ten of the film ->", es.beside(pr, a.beside, rows, a.stills, a.video))
    if not rows:
        sys.exit("no picture of the film could be read")
    stop, notes, film = es.judge(rows, ref or {})
    for k, v in film.items():
        print(f"{k:16s} film {v:5.1f} %" + (f"   the channel's videos {ref[k][0]:.1f} to {ref[k][1]:.1f}" if ref and k in ref else ""))
    if stop and es.dismissed(pr):
        stop, notes = [], notes + [f"judged false in review/DISMISSED.md: {x}" for x in stop]
    print("\n".join([f"note: {x}" for x in notes] + [f"STOP {x}" for x in stop] or [f"OK: as full as the channel ({len(rows)} scenes)"]))
    sys.exit(1 if stop else 0)


def rules_of(pr, out, style=None, only=None, jobs=2):
    """the finish rules measured in the shot pages (lib/finish_rules.py)"""
    return _lib().run(pr, out, style or find_style(pr), only=only, jobs=max(1, min(4, jobs)))


def find_style(pr):
    """style.json next to the project: JOB/style, or one more level up"""
    for d in list(Path(pr).resolve().parents)[:5]:
        for f in (d / "style.json", d / "style" / "style.json"):
            if f.is_file():
                return str(f)
    return None


def rules_line(fr):
    return (f"finish rules: {fr['measured']} of {fr['shots']} shots measured, minimum hold {fr['min_hold']:.2f} s, "
            f"{fr['seconds']:.0f} s")


def table(rows, warns):
    out = ["| # | time | check | detail |", "|---|---|---|---|"]
    for lv, q in (("B", rows), ("W", warns)):
        out += [f"| {lv}{i} | {int(t // 60)}:{t % 60:05.2f} | {c} | {msg.replace('|', '/')} |" for i, (t, c, msg) in enumerate(q, 1)]
    return out


def rules_cmd(a):
    below_normal()
    quiet_ocr_threads()
    pr = Path(a.project)
    out = Path(a.out or pr / "audit")
    fr = rules_of(pr, out, a.style, a.only.split(",") if a.only else None, a.jobs)
    if not a.only:                                              # a builder's look at its own shots writes no report
        (out / "FINISH_RULES.md").write_text("\n".join(["# Finish rules", "", f"project: {pr}", rules_line(fr), ""] +
                                                       table(fr["rows"], fr["warns"])) + "\n", encoding="utf-8")
    print(rules_line(fr))
    for lv, q in (("B", fr["rows"]), ("W", fr["warns"])):
        for t, c, msg in q:
            print(f"  {lv} {int(t // 60)}:{t % 60:05.2f} {c}: {msg}")
    sys.exit(1 if fr["rows"] else 0)


def proof_projects(style):
    """{device id: its proof project} for STYLE_DIR or STYLE_DIR/pack: proof*/<ID>/project, the newest when several"""
    got = {}
    for root in (style, style / "pack"):
        for f in sorted(root.glob("proof*/*/project/shots.json")):
            i = f.parent.parent.name
            if i not in got or f.stat().st_mtime > got[i].stat().st_mtime:
                got[i] = f
    return {i: f.parent for i, f in got.items()}


def pack_cmd(a):
    """the finish rules on every device of a pack, on its own proof: a sloppy device stops here, not in a film"""
    below_normal()
    quiet_ocr_threads()
    t0, style = time.time(), Path(a.style_dir)
    sj = json.loads((style / "style.json").read_text(encoding="utf-8")) if (style / "style.json").is_file() else {}
    want, blocked, pj = [d["id"] for d in sj.get("devices") or []], sj.get("blocked_devices") or {}, proof_projects(style)
    ids = [i for i in (a.only.split(",") if a.only else sorted(set(want) | set(pj))) if i not in blocked]
    rows, warns = [], []
    res = _lib().run_pack({i: pj[i] for i in ids if i in pj}, style, str(style / "style.json") if sj else None,
                          {d["id"]: d.get("template") for d in sj.get("devices") or [] if d["id"] in ids and d["id"] not in pj and d.get("template")}, a.jobs)
    none = [i for i in ids if i not in res]
    for i in ids:
        if i in res:
            rows += [(t, c, f"{i}: {msg}") for t, c, msg in res[i]["rows"]]
            warns += [(t, c, f"{i}: {msg}") for t, c, msg in res[i]["warns"]]
    head = f"finish rules: {len(ids) - len(none)} of {len(ids)} devices measured, {time.time() - t0:.0f} s"
    if not a.only:
        (style / "proof").mkdir(parents=True, exist_ok=True)
        (style / "proof" / "FINISH.md").write_text("\n".join(
            ["# Finish rules on every device's proof", "", head] + ([f"NOT MEASURED: {', '.join(none)}"] if none else []) + [""] +
            table(rows, warns)) + "\n", encoding="utf-8")
    print(head + (f"; not measured (no proof project or composition): {', '.join(none)}" if none else ""))
    for lv, q in (("B", rows), ("W", warns)):
        for t, c, msg in q:
            print(f"  {lv} {t:.2f} {c}: {msg}")
    sys.exit(1 if rows or none else 0)


BYEYE = (("R5", "means", "would a viewer who hears the line understand why this picture / device is there?"),
         ("R7", "subject", "is the subject centred, whole and visible on the first, middle and last still?"),
         ("R9", "logo", "is every brand mark the clean official one, on a clean ground?"),
         ("R11", "quality", "score 1-5 next to the reference: 4 = nobody would call it sloppy, under 4 = fix or replace"),
         ("R13", "shown", "does it show the real things the line names, instead of a text list of them?"))


def byeye_cmd(a):
    """the by-eye sheet of the end review: one row per shot; answers already written are kept"""
    pr, out, n = Path(a.project), Path(a.out), len(BYEYE)
    tl = json.loads((pr / "timeline.json" if pr.is_dir() else pr).read_text(encoding="utf-8"))
    old = {}
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) >= 4 + n and re.match(r"\d+:\d\d", c[1]):
                old[c[0]] = (c[4:] + [""] * n)[:n + 1]
    L = ["# By-eye sheet of the end review (what no check can judge)", "",
         "Look at each shot's first, middle and last still (review/fidelity/pairs_*.jpg) next to its line and its reference.",
         "Fill every cell: `ok`, `-` (does not apply), or `OPEN: what is wrong`. R11 is a digit.", ""]
    L += [f"- {r} {k}: {q}" for r, k, q in BYEYE]
    L += ["", "| shot | time | device | line | " + " | ".join(f"{r} {k}" for r, k, _ in BYEYE) + " | note |", "|" + "---|" * (5 + n)]
    items = tl.get("shots") or tl.get("scenes") or []
    all_ids, seen = {str(q.get("id")) for q in items}, set()
    for s in items:
        i = str(s.get("id"))
        b = i[:-1] if i[-1:].isalpha() and i[:-1] + "a" in all_ids and s.get("src_in") is not None else i    # one row per shot
        if b in seen:
            continue
        seen.add(b)
        st, line = float(s["start"]), re.sub(r"[|\n]+", " ", str(s.get("line") or ""))[:70]
        L.append(f"| {b} | {int(st // 60)}:{st % 60:05.2f} | {s.get('reference_device') or s.get('device') or '-'} | {line} | " +
                 " | ".join(old.get(b) or [""] * (n + 1)) + " |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{out}: {len(seen)} shots to answer ({sum(1 for v in old.values() if all(v[:n]))} already answered)")


def check(a):
    t_start = time.time()
    below_normal()
    pr = Path(a.project)
    out = Path(a.out or pr / "audit")
    out.mkdir(parents=True, exist_ok=True)
    jobs = a.jobs if a.jobs > 0 else default_jobs()
    ex = ThreadPoolExecutor(max_workers=jobs)
    tl, sh = load(pr)
    times = at_list(tl, sh)
    if a.video:
        stills = out / "_frames"
        stills.mkdir(exist_ok=True)
        stamp = stills / "_video.txt"
        if not stamp.exists() or stamp.read_text(encoding="utf-8") != video_stamp(a.video):
            for old in list(stills.glob("at-*s.png")):          # frames of another render: pulled again
                old.unlink()
            stamp.write_text(video_stamp(a.video), encoding="utf-8")

        def pull(t):
            f = stills / f"at-{t:g}s.png"
            if not f.exists():
                subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{t:.3f}", "-i", a.video, "-frames:v", "1",
                                str(f)], check=False, stdin=subprocess.DEVNULL)
        list(ex.map(pull, times))
    else:
        stills = Path(a.stills)
    t_frames = time.time() - t_start
    listing = list(stills.glob("at-*s.png")) + list(stills.glob("at-*s.jpg"))
    quiet_ocr_threads()
    from rapidocr_onnxruntime import RapidOCR
    local = threading.local()

    def engine():
        if not hasattr(local, "eng"):
            local.eng = RapidOCR()
        return local.eng

    rows, warns, missing = [], [], []
    # every still is read ONCE: its 96x54 colour count (flat check) and a 320x180 thumbnail (sheets) are kept; the
    # full frame only as long as its OCR needs it
    want_ocr = {}
    for r in tl["shots"]:
        for x in texts_of(r):
            if x.get("kind") not in ("title", "headline", None) and not x.get("essential"):
                continue
            for t in (round(x["start"] + 0.05, 2), round(x["end"] - 0.05, 2)):
                want_ocr.setdefault(t, []).append((r, x))
    thumbs, flat, bare = {}, {}, {}

    def read(t):
        p = still(stills, t, listing)
        if p is None:
            return t, None, []
        im = Image.open(p).convert("RGB")
        a_ = np.asarray(im.resize((96, 54))).reshape(-1, 3).astype(int)
        q = (a_ // 24)
        _, counts = np.unique(q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2], return_counts=True)
        fl = counts.max() / len(q) > 0.92
        bare[t] = _empty().of_image(im)
        found = []
        if t in want_ocr:
            W, H = im.size
            lines = ocr_lines(engine(), im)
            for r, x in want_ocr[t]:
                found.append((r, x, find(lines, x["text"], W, H), W, H))
        return t, (im.resize(THUMB), fl), found

    need = sorted(set(times) | set(want_ocr))
    for t, got, found in ex.map(read, need):
        if got is None:
            missing.append(t)
            continue
        thumbs[t], flat[t] = got
        for r, x, (score, box), W, H in found:
            if score < 0.8 or box is None:
                kind = "text-unreadable" if a.strict else "text-ocr-miss"
                (rows if a.strict else warns).append(
                    (t, kind, f'{r["id"]} "{x["text"]}" not read as written by the OCR (best {score:.2f}): look at '
                              f'the still' + ("" if a.strict else "; unreadable to the eye = fix it")))
                continue
            x0, y0, x1, y1 = box
            if min(x0, y0, W - x1, H - y1) < EDGE * W:
                rows.append((t, "text-cut", f'{r["id"]} "{x["text"]}" {min(x0, y0, W - x1, H - y1):.0f} px from the edge'))
    # finish checks: card text margin, inset fit, red box hugging its target (devices declare them; see finish_times)
    cache = {}
    fr, colours = None, {}
    if (pr / "compositions").is_dir() and sh.get("shots"):
        fr = rules_of(pr, out, a.style)
        rows += fr["rows"]
        warns += fr["warns"]
        colours = outline_colours(out)
    seen_decl, sids = set(), {q["id"] for q in sh.get("shots") or []}
    for r in tl["shots"]:
        base = r["id"] if r["id"] in sids else str(r["id"])[:-1]     # a shot with 3 clips is 3 rows with the same fields
        if base in seen_decl:
            continue
        seen_decl.add(base)
        for c in r.get("cards") or []:
            for t in (round(float(c["settled"]), 2), round(float(c["end"]) - 0.1, 2)):
                p = still(stills, t, listing)
                if p is None:
                    missing.append(t)
                    continue
                m = card_margin(Image.open(p), c)
                if m is not None and m[0] < float(c.get("pad", 0)):
                    rows.append((t, "card-margin", f'{r["id"]} text {m[0]:.0f} px from the card\'s {m[1]} edge '
                                                   f'(needs >= {float(c["pad"]):.0f} px): auto-fit the text inside the card'))
        for ins in r.get("insets") or []:
            t = round(float(ins["at"]), 2)
            p = still(stills, t, listing)
            if p is None:
                missing.append(t)
                continue
            ok, why = inset_fit(Image.open(p), ins, src_frame(ins.get("src", ""), ins.get("src_t", 0), pr, cache))
            if ok is False:
                rows.append((t, "inset-fit", f'{r["id"]} footage does not fill its screen: {why}'))
            elif ok is None:
                warns.append((t, "inset-unverified", f'{r["id"]} {why}'))
        for bx in r.get("boxes") or []:
            t = round(float(bx["at"]), 2)
            p = still(stills, t, listing)
            if p is None:
                missing.append(t)
                continue
            tg = [float(v) for v in bx["target"]]
            bb = [float(v) for v in bx.get("box") or tg]
            near = sorted((sum(abs(u - v) for u, v in zip(q[0], bb)), q[1]) for q in colours.get(base, []))
            if not near:                                        # drawn by something the page cannot name: rules only
                continue
            got = outline_bbox(Image.open(p), bb, near[0][1])
            if got is None:
                warns.append((t, "box-missing", f'{r["id"]} the outline round {bx.get("kind", "its target")} is not found on the still: look at it'))
                continue
            tol = max(36.0, .35 * (tg[3] - tg[1]))
            gaps = {"left": tg[0] - got[0], "top": tg[1] - got[1], "right": got[2] - tg[2], "bottom": got[3] - tg[3]}
            bad = {k: v for k, v in gaps.items() if v < -6 or v > tol}
            if bad:
                rows.append((t, "box-fit", f'{r["id"]} the outline does not hug its {bx.get("kind", "target")}: ' +
                             ", ".join(f"{k} {'cuts in' if v < 0 else 'gap'} {abs(v):.0f} px" for k, v in bad.items()) +
                             f" (tolerance {tol:.0f} px): compute the box from the target's real bounds"))
    t_ocr = time.time() - t_start - t_frames
    es = _empty()
    ref_ = es.style_range(pr, a.style)
    if ref_ is not None:                                        # as empty as the channel, not more (R37)
        got_ = [(sid, s1 - s0, [bare[t] for t in sorted(bare) if s0 <= t < s1]) for sid, s0, s1, _ in shot_times(tl, sh)]
        much, notes, _ = es.judge([x for x in got_ if x[2]], ref_) if bare else ([], [], {})
        rows += [(0.0, "empty-share", x) for x in much]
        warns += [(0.0, "empty-share", x) for x in notes]
    for t in times:
        if t in flat and flat[t] and 0.2 < t < tl.get("total", 1e9) - 0.2:
            warns.append((t, "flat", "one colour over 92 % of the frame"))
    # pair sheets: ours (entry / middle / exit) | the reference at the same offsets
    W, H = THUMB
    shots = shot_times(tl, sh)
    refdir = out / "_refcache"
    refdir.mkdir(exist_ok=True)
    jobs_ref = []
    for sid, s0, s1, r in shots:
        dd = s1 - s0
        ref = r.get("ref") or (r.get("reference") or {}).get("file")
        at = r.get("at") if r.get("at") is not None else (r.get("reference") or {}).get("at")
        if ref and at is not None and Path(ref).exists():
            for f in (min(0.12, dd / 4), dd / 2, dd - min(0.12, dd / 4)):
                jobs_ref.append((ref, round(at + f, 3)))
    refs = dict(zip(jobs_ref, ex.map(lambda j: ref_cached(j[0], j[1], W, H, refdir), jobs_ref)))
    sheets = []
    for n in range(0, len(shots), 6):
        grp = shots[n:n + 6]
        o = Image.new("RGB", (W * 6 + 10, H * len(grp)), "black")
        d = ImageDraw.Draw(o)
        for row, (sid, s0, s1, r) in enumerate(grp):
            dd = s1 - s0
            offs = (min(0.12, dd / 4), dd / 2, dd - min(0.12, dd / 4))
            ref = r.get("ref") or (r.get("reference") or {}).get("file")
            at = r.get("at") if r.get("at") is not None else (r.get("reference") or {}).get("at")
            for c, f in enumerate(offs):
                im = thumbs.get(round(s0 + f, 2))
                if im is not None:
                    o.paste(im, (c * W, row * H))
                if (ref, round((at or 0) + f, 3)) in refs:
                    o.paste(refs[(ref, round(at + f, 3))], (3 * W + 10 + c * W, row * H))
            d.text((4, row * H + 4), f"{sid} ours {s0:.2f}s", fill="yellow")
            d.text((3 * W + 14, row * H + 4), f"ref {Path(str(r.get('ref', ''))).stem}@{r.get('at')} "
                                              f"{r.get('reference_device', '')}", fill="cyan")
        p = out / f"pairs_{n // 6 + 1:02d}.jpg"
        o.save(p, quality=85)
        sheets.append(p.name)
    ex.shutdown()
    took = time.time() - t_start
    lines = ["# Stills check (before the render)", "", f"project: {pr}", f"stills: {stills} ({len(thumbs)} used)"] + \
        ([rules_line(fr)] if fr else []) + ["",
             "| # | time | check | detail |", "|---|---|---|---|"]
    for i, (t, c, msg) in enumerate(sorted(rows), 1):
        lines.append(f"| B{i} | {int(t // 60)}:{t % 60:05.2f} | {c} | {msg} |")
    for i, (t, c, msg) in enumerate(sorted(warns), 1):
        lines.append(f"| W{i} | {int(t // 60)}:{t % 60:05.2f} | {c} | {msg} |")
    lines += ["", "Pair sheets (ours | reference) - look at every one before rendering:"] + [f"- {s}" for s in sheets]
    if missing:
        lines += ["", f"MISSING stills for {len(missing)} times: snapshot them (stills_check.py times)"]
    lines += ["", f"time: {took:.0f} s ({jobs} jobs: frames {t_frames:.0f} s, stills + OCR {t_ocr:.0f} s, "
                  f"reference frames + sheets {took - t_frames - t_ocr:.0f} s)"]
    (out / "STILLS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"stills check: {len(rows)} blocker(s), {len(warns)} warning(s), {len(sheets)} pair sheet(s) -> "
          f"{out / 'STILLS.md'}   ({took:.0f} s)")
    for i, (t, c, msg) in enumerate(sorted(rows), 1):
        print(f"  B{i} {t:.2f} {c}: {msg}")
    for i, (t, c, msg) in enumerate(sorted(warns), 1):
        if c != "flat":
            print(f"  W{i} {t:.2f} {c}: {msg}")
    sys.exit(1 if rows or missing else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("times")
    t.add_argument("project")
    c = sp.add_parser("check")
    c.add_argument("project")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--stills", help="snapshot folder (at-<t>s.png)")
    g.add_argument("--video", help="the rendered film: frames are pulled from it")
    c.add_argument("--out")
    c.add_argument("--jobs", type=int, default=0, help="threads for frames, OCR and reference frames (default: 3/4 "
                                                       "of the CPU threads, max 12)")
    c.add_argument("--strict", action="store_true", help="an OCR miss on a declared title blocks (text-unreadable)")
    c.add_argument("--style", help="style.json (default: found next to the project): the reference's shot lengths")
    r = sp.add_parser("rules")
    r.add_argument("project")
    r.add_argument("--only", help="shot ids, comma separated")
    r.add_argument("--style")
    r.add_argument("--out")
    r.add_argument("--jobs", type=int, default=2, help="pages open at once in the one browser (1-4)")
    k = sp.add_parser("pack")
    k.add_argument("style_dir")
    k.add_argument("--only", help="device ids, comma separated")
    k.add_argument("--jobs", type=int, default=2)
    e = sp.add_parser("empty")
    e.add_argument("project")
    e.add_argument("--stills", help="snapshot folder (at-<t>s.png); without it and without --video the stills are taken now")
    e.add_argument("--video", help="the finished film")
    e.add_argument("--style")
    e.add_argument("--beside", nargs="+", metavar="VIDEO", help="whole videos of the channel: writes PROJECT/audit/beside.jpg")
    b = sp.add_parser("byeye")
    b.add_argument("project", help="project folder or its timeline.json")
    b.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd in ("rules", "pack", "byeye", "empty"):
        dict(rules=rules_cmd, pack=pack_cmd, byeye=byeye_cmd, empty=empty_cmd)[a.cmd](a)
    elif a.cmd == "times":
        tl, sh = load(Path(a.project))
        print(",".join(f"{t:g}" for t in at_list(tl, sh)))
    else:
        check(a)


if __name__ == "__main__":
    main()
