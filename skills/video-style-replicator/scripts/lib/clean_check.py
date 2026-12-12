#!/usr/bin/env python3
"""
Automatic cleanliness check of b-roll candidates: rejects what a viewer would see as not clean footage.

    python source.py clean BROLL_DIR            # checks every candidate, writes flags into manifest.json
    python source.py clean FILE [FILE ...]      # prints the flags of single files

Hard flags (reject):
  overlay   burnt-in logo, channel bug, ticker, caption or title: text (OCR) that stays at the same place on screen
            while the picture moves, or text in the corner / lower-third bands of a still shot
  slide     a slide, web page, document or end card: 3+ lines of text
  graphic   animation, cartoon, game, motion graphic: very saturated flat colours
  dark      too dark to read            soft    blurry          lowres  short side under 720 px
  static    a still picture inside a video file (a slideshow)
  caption   subtitles or an animated title that OCR read but that moves or changes from frame to frame: a sentence-case
            phrase of 3+ words, words trailing off with "...", or text that moves over a still picture (soft
            maybe_caption: a 2-word phrase in the lower half)
Soft flags (depend on the story, the agent decides): bw (black and white: fine for archival), bars (4:3 or
letterbox: fine for archival), scene_text (text that belongs to the scene: a sign, a ship's name), document (a still
picture that is a document or scan: paper with grain over >= 55 % of the frame and dark ink spread over the page; its
own printed / written text is neither an overlay nor a slide (on a still scan, even a one-line caption). Text off the page, light text or text on a bar is still
judged as an overlay).
Text detection uses rapidocr-onnxruntime (pip install rapidocr-onnxruntime, runs offline on CPU). Without it,
only the picture checks run and the sheet review must catch every logo and caption.
source.py stock runs this on every download and moves on to the next candidate when a clip is flagged.
Automatic checks catch most problems, not all: still look at the candidate sheets (references/broll-sourcing.md).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".ogv", ".m4v"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


_FCACHE = {}


def frames_of(path, n=8, width=480):
    """n frames spread over the clip, resized to `width` (cached: the subject check and this check read the same frames)"""
    try:
        key = (str(path), n, width, Path(path).stat().st_mtime)
    except OSError:
        key = None
    if key in _FCACHE:
        return _FCACHE[key]
    got = _frames_of(path, n, width)
    if key:
        if len(_FCACHE) > 64:
            _FCACHE.clear()
        _FCACHE[key] = got
    return got


def _frames_of(path, n=8, width=480):
    out, size = [], (0, 0)
    if path.suffix.lower() in IMAGE:
        f = cv2.imread(str(path))
        if f is None:
            return [], size
        size = (f.shape[1], f.shape[0])
        return [cv2.resize(f, (width, int(f.shape[0] * width / f.shape[1])))], size
    # one ffmpeg pass at a low frame rate (seeking 8 times with OpenCV costs ~2 s on H.264)
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                         "-of", "default=nw=1", str(path)], capture_output=True, text=True)
    kv = dict(ln.split("=", 1) for ln in pr.stdout.split() if "=" in ln)
    try:
        size, dur = (int(kv["width"]), int(kv["height"])), float(kv.get("duration") or 0)
    except (KeyError, ValueError):
        return [], (0, 0)
    hh = int(size[1] * width / size[0]) // 2 * 2
    rate = n / dur if dur > 0 else 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", f"fps={rate:.4f},scale={width}:{hh}",
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    fsz = width * hh * 3
    out = [np.frombuffer(raw[k * fsz:(k + 1) * fsz], np.uint8).reshape(hh, width, 3).copy() for k in range(len(raw) // fsz)][:n]
    return out, size


_OCR = None
BOXSTD = []
LAST_FRAMES = {}   # path -> the frames read by the last check (reused by subject_check)   # last check: text-box stillness values (debug)


def ocr(img):
    """[(box [x0, y0, x1, y1] in frame fractions, text)] or None when no OCR is installed."""
    global _OCR
    if _OCR is None:
        try:
            from ocr_compat import RapidOCR
            _OCR = RapidOCR()
        except Exception:
            _OCR = False
    if not _OCR:
        return None
    h, w = img.shape[:2]
    res, _ = _OCR(img, use_cls=False)   # (the angle classifier: +40 % time, footage text is upright)
    out = []
    for pts, txt, conf in res or []:
        if float(conf) < 0.6 or len(txt.strip()) < 2:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append(([min(xs) / w, min(ys) / h, max(xs) / w, max(ys) / h], txt.strip()))
    return out


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0


def page_of(img):
    """The paper of a document or scan: the largest connected area of light, low-saturation pixels close to their
    median colour. Returns {area (share of the frame), bbox [x0, y0, x1, y1] fractions, gray (its median level),
    tex (median |Laplacian| on it: paper grain; 0 on a flat screenshot / slide)} or None."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    cand = (hsv[..., 1] < 90) & (hsv[..., 2] > 110)
    if cand.mean() < 0.3:
        return None
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    med = np.median(lab[cand], 0)
    bg = (cand & (np.linalg.norm(lab - med, axis=2) < 28)).astype(np.uint8)
    bg = cv2.morphologyEx(bg, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))   # through the lines of text
    n, lab_, st, _ = cv2.connectedComponentsWithStats(bg, 8)
    if n <= 1:
        return None
    j = 1 + int(np.argmax(st[1:, 4]))
    h, w = bg.shape
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    on = lab_ == j
    lap = np.abs(cv2.Laplacian(g.astype(np.float32), cv2.CV_32F))
    x, y, bw, bh = st[j, :4]
    return {"area": float(st[j, 4] / (h * w)), "bbox": [x / w, y / h, (x + bw) / w, (y + bh) / h],
            "gray": float(np.median(g[on])), "tex": float(np.median(lap[on]))}


def document_text(page, small_gray, boxes):
    """The OCR boxes that are the page's own printed / written text: inside the page and dark ink on the paper
    (the box's lightest pixels are the paper, its darkest pixels are ink). A caption or logo added on top of a scan
    sits on a dark bar, is light text, or is outside the page."""
    hh, ww = small_gray.shape
    inside = []
    px0, py0, px1, py1 = page["bbox"]
    for b, t in boxes:
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if not (px0 - 0.01 <= cx <= px1 + 0.01 and py0 - 0.01 <= cy <= py1 + 0.01):
            continue
        y0, y1 = int(b[1] * hh), max(int(b[3] * hh), int(b[1] * hh) + 2)
        x0, x1 = int(b[0] * ww), max(int(b[2] * ww), int(b[0] * ww) + 2)
        crop = small_gray[y0:y1, x0:x1]
        if crop.size < 10:
            continue
        # the box's lightest pixels are the paper itself (not brighter: light text, not much darker: a bar or a
        # caption box) and its darkest pixels are ink
        if abs(float(np.percentile(crop, 85)) - page["gray"]) < 35 and float(np.percentile(crop, 15)) < page["gray"] - 20:
            inside.append((b, t))
    return inside


def caption_text(boxes, moving):
    """Burnt-in captions and animated titles that the still-overlay test misses because they move or change
    (subtitles in a script font, a title sliding over a still window view). boxes: [(frame, box, text)] of text read
    as scene text. Returns (hard texts, soft texts). A real sign rarely reads as a sentence: captions are sentence case
    phrases of 3+ words, trail off with '...', or move across a picture that itself stays still."""
    hard, soft = [], []
    for k, b, t in boxes:
        words = re.findall(r"[A-Za-z]{2,}", t)
        letters = sum(len(w) for w in words)
        if (len(words) >= 3 and letters >= 12 and not t.isupper()) or (len(words) >= 2 and re.search(r"(\.\.\.|\u2026)\s*$", t)):
            hard.append(t)
            continue
        norm = re.sub(r"[^a-z]", "", t.lower())
        for k2, b2, t2 in boxes:                # the same words at another place in another frame, over a still picture
            n2 = re.sub(r"[^a-z]", "", t2.lower())
            if k2 != k and len(norm) >= 6 and (norm in n2 or n2 in norm) and moving < 0.25 and \
                    abs((b[0] + b[2]) / 2 - (b2[0] + b2[2]) / 2) + abs((b[1] + b[3]) / 2 - (b2[1] + b2[3]) / 2) > 0.06:
                hard.append(t)
                break
        else:
            if len(words) >= 2 and letters >= 10 and b[1] > 0.55:
                soft.append(t)
    return sorted(set(hard)), sorted(set(soft))


def check(path):
    path = Path(path)
    fr, (W, H) = frames_of(path)
    if not fr:
        return {"flags": ["unreadable"], "m": {}}
    gs = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
    hsv = [cv2.cvtColor(f, cv2.COLOR_BGR2HSV) for f in fr]
    m = {}
    lit = [x[..., 1][x[..., 2] > 60] for x in hsv]          # saturation of lit pixels only (black is noisy)
    m["sat"] = float(np.mean([v.mean() if v.size > 100 else 0.0 for v in lit]))
    m["luma"] = float(np.mean([g.mean() for g in gs]))
    m["sharp"] = float(np.median([cv2.Laplacian(g, cv2.CV_64F).var() for g in gs]))
    # flat colour areas: share of pixels whose 5x5 neighbourhood is (almost) one colour, and colour count
    flat, ncol = [], []
    for f in fr:
        blur = cv2.blur(f.astype(np.float32), (5, 5))
        var = (cv2.blur(f.astype(np.float32) ** 2, (5, 5)) - blur ** 2).sum(axis=2)
        flat.append(float((var < 4).mean()))
        q = (f // 32).reshape(-1, 3)
        ncol.append(len(np.unique(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2])))
    m["flat"], m["colours"] = float(np.median(flat)), float(np.median(ncol))
    # bars: rows / columns at the edges that are uniform and dark in every frame
    g0 = np.median(np.stack(gs), axis=0)
    h, w = g0.shape
    colstd, rowstd = np.stack(gs).std(axis=(0, 1)), np.stack(gs).std(axis=(0, 2))
    dark_c = (g0.mean(axis=0) < 20) & (colstd < 6)
    dark_r = (g0.mean(axis=1) < 20) & (rowstd < 6)
    m["bars"] = float(max(dark_c[: w // 4].mean(), dark_c[-w // 4:].mean(), dark_r[: h // 5].mean() * 0.8, dark_r[-h // 5:].mean() * 0.8))
    # bars that are not black (grey, film grain, a blurred copy of the picture): a hard vertical / horizontal edge at the
    # same place in every frame, mirrored on both sides. Real pictures score <= 2, pillarboxed / letterboxed clips 7-9.
    m["bar_edge"] = 0.0
    for ax in (1, 0):
        prof = np.mean([np.abs(np.diff(g.astype(np.float32), axis=ax)).mean(axis=1 - ax) for g in gs], axis=0)
        n, med = len(prof), float(np.median(prof)) + 1e-3
        for x in range(int(n * 0.04), int(n * 0.3)):
            m["bar_edge"] = max(m["bar_edge"], float(min(prof[max(0, x - 1):x + 2].max(), prof[max(0, n - 3 - x):n - x + 1].max()) / med))
    # overlay: edges that never move while the rest of the picture changes
    tstd = None
    if len(gs) >= 4:
        st = np.stack(gs).astype(np.float32)
        tstd = st.std(axis=0)
        moving = float((tstd > 10).mean())
        edges = cv2.Canny(g0.astype(np.uint8), 60, 160) > 0
        still_edges = edges & (tstd < 3.5)
        m["moving"] = moving
        # look for compact still-edge clusters (a logo / ticker), not a whole still background
        cells, gy, gx = [], 6, 8
        for i in range(gy):
            for j in range(gx):
                c = still_edges[i * h // gy:(i + 1) * h // gy, j * w // gx:(j + 1) * w // gx]
                cells.append(c.mean())
        cells = np.array(cells)
        m["overlay"] = float(np.sort(cells)[-2:].mean()) if moving > 0.45 else 0.0
        m["static"] = float(1 - moving)
    # text: OCR on 3 frames (start, middle, end)
    picks = [fr[0], fr[len(fr) // 2], fr[-1]] if len(fr) >= 3 else fr
    found = [ocr(cv2.resize(f, (640, int(f.shape[0] * 640 / f.shape[1])))) for f in picks]
    overlay_txt, scene_txt, doc_txt, lines = [], [], [], 0
    scene_boxes = []                       # (frame, box, text) of scene text, for the caption rule
    is_doc = False
    if found[0] is not None:
        lines = max(len(x) for x in found)
        moving_pic = m.get("moving", 0) > 0.25

        small = [cv2.cvtColor(cv2.resize(f, (640, int(f.shape[0] * 640 / f.shape[1]))), cv2.COLOR_BGR2GRAY).astype(np.float32) for f in picks]
        # a document or scan filling the frame (a letter, a warrant, a newspaper page, a map sheet): its own printed
        # and written text is the subject, not an overlay. Still picture, paper over most of the frame with grain
        # (a slide / web page is flat), dark ink on the paper spread over the page.
        still = path.suffix.lower() in IMAGE or m.get("moving", 1.0) < 0.05
        page = page_of(picks[len(picks) // 2]) if still else None
        doc_sets = []
        if page:
            m["page_area"], m["page_tex"] = page["area"], page["tex"]
            if page["area"] >= 0.55 and page["tex"] >= 3:
                for k, boxes in enumerate(found):
                    d = document_text(page, small[k], boxes)
                    ys = [(b[1] + b[3]) / 2 for b, _ in d]
                    spread = (max(ys) - min(ys)) / max(1e-3, page["bbox"][3] - page["bbox"][1]) if ys else 0
                    # a still scan (a print, a botanical folio, an engraving with its title): one or two lines in
                    # the paper's own ink are its caption, not a burnt-in title
                    doc_sets.append(d if (len(d) >= 3 or (len(d) >= 2 and spread >= 0.25)
                                          or (d and path.suffix.lower() in IMAGE)) else [])
                is_doc = any(doc_sets)
        doc_keys = {(round(b[0], 3), round(b[1], 3), t) for d in doc_sets for b, t in d}
        if is_doc:
            lines = max(len([1 for b, t in x if (round(b[0], 3), round(b[1], 3), t) not in doc_keys]) for x in found)

        def still_box(b, ks, lim=10):   # the text's pixels are the same in the frames where it was read: painted on
            hh, ww = small[0].shape     # the screen (logo, caption), not part of a moving scene (a ship's name)
            y0, y1, x0, x1 = int(b[1] * hh), max(int(b[3] * hh), int(b[1] * hh) + 2), int(b[0] * ww), max(int(b[2] * ww), int(b[0] * ww) + 2)
            d = [float(np.abs(small[a][y0:y1, x0:x1] - small[c][y0:y1, x0:x1]).mean()) for a in ks for c in ks if a < c]
            BOXSTD.append(round(max(d), 1) if d else -1)
            return bool(d) and max(d) < lim

        for k, boxes in enumerate(found):
            for b, t in boxes:
                if is_doc and (round(b[0], 3), round(b[1], 3), t) in doc_keys:
                    doc_txt.append(t)                 # the document's own text
                    continue
                ks = [q for q, o in enumerate(found) if any(iou(b, b2) > 0.5 for b2, _ in o)]
                same = len(ks)
                edge = b[1] < 0.14 or b[3] > 0.72 or b[0] > 0.78 or b[2] < 0.22
                digits = sum(ch.isdigit() for ch in t) >= max(2, len(t) * 0.6)   # timestamps, counters, scores, years
                # a channel bug: semi-transparent, so its pixels change with the picture behind it, but it stays in
                # its corner in every frame while the picture moves (a ship's name in the middle moves with the ship)
                corner = (b[1] < 0.2 or b[3] > 0.8) and (b[0] > 0.7 or b[2] < 0.3)
                if ((same >= 2 and still_box(b, ks, 24 if edge else 10)) or (edge and digits)
                        or (same >= 2 and corner and moving_pic)
                        or (len(picks) == 1 and edge and b[3] - b[1] < 0.08)):
                    overlay_txt.append(t)
                else:
                    scene_txt.append(t)
                    scene_boxes.append((k, b, t))
    m["text_lines"] = float(lines)
    flags = []
    if overlay_txt:
        flags.append("overlay")
    distinct = {t.lower().replace(' ', '') for t in overlay_txt + scene_txt}
    if lines >= 3 or len(distinct) >= 5:
        flags.append("slide")
    m["document"] = float(is_doc)
    if min(W, H) and min(W, H) < 720:
        flags.append("lowres")
    if m["luma"] < 38:
        flags.append("dark")
    if m["sharp"] < 25:
        flags.append("soft")
    if m["sat"] > 135 or (m["flat"] > 0.42 and m["sat"] > 70):
        flags.append("graphic")
    if m.get("overlay", 0) > 0.06 and "overlay" not in flags:
        flags.append("overlay")
    soft = []
    cap_hard, cap_soft = caption_text(scene_boxes, m.get("moving", 1.0))
    if cap_hard and "overlay" not in flags:
        flags.append("caption")             # subtitles / animated titles that OCR read but that move or change
        overlay_txt += cap_hard
    elif cap_soft:
        soft.append("maybe_caption")
    if path.suffix.lower() in VIDEO and m.get("static", 0) > 0.99:
        soft.append("static")
    if m["sat"] < 14:
        soft.append("bw")
    if m["bars"] > 0.4 or m["bar_edge"] > 4:
        soft.append("bars")
    if scene_txt:
        soft.append("scene_text")
    if is_doc:
        soft.append("document")   # archival document / scan: its printed text is not an overlay (fine for a doc shot)
    return {"flags": flags, "soft": soft, "text": sorted(set(overlay_txt))[:6], "scene_text": sorted(set(scene_txt))[:6],
            "document_text": sorted(set(doc_txt))[:6], "size": [W, H],
            "m": {k: round(v, 3) for k, v in m.items()}}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    p = Path(args[0])
    if p.is_dir():
        mp = p / "manifest.json"
        man = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
        for sid, v in man.items():
            for c in v.get("candidates", []):
                r = check(p / c["file"])
                c["clean_flags"], c["soft_flags"], c["overlay_text"] = r["flags"], r["soft"], r["text"]
                print(f"{c['file']:45} {'CLEAN' if not r['flags'] else 'REJECT ' + ','.join(r['flags']):28} {','.join(r['soft'])} {r['text']}")
        mp.write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    else:
        for f in args:
            r = check(f)
            print(f"{f:55} {','.join(r['flags']) or 'CLEAN':22} {','.join(r['soft']):18} {r['text']} | {r['scene_text']}")


if __name__ == "__main__":
    main()
