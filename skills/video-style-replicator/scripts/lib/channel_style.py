#!/usr/bin/env python3
"""What a channel's edit is made of, read ACROSS its videos (made for faceless channels and documentaries).

    python lib/channel_style.py REAP_DIR [--every 1.5] [--cluster 0.30] [--force] [--style-dir DIR]
    (analyze.py channel style --out REAP_DIR runs it; analyze.py channel local makes a REAP_DIR from video files on disk)

Reads REAP_DIR/picks.json, windows.json, windows/*.mp4 and meta/<id>.json (chapters, uploader). Writes REAP_DIR/style/:
  CHANNEL_STYLE.md     the draft breakdown: rhythm, palette, grade, devices by class, structure, what to build
  channel_style.json   every number (+ "windows": the vN_wK name of each window file, for analyze.py seq / zoom)
  dev_<k>.jpg          one montage per device, ONE ROW PER VIDEO (pink box = the text / overlay found)
  palette.png          per video: footage colours, graphic colours, card background; accents; colours shared by videos
  look.jpg             per video: palette, shadow / mid / highlight tints, sample frames (analyze.py look)
  sheets/vN_wK_NN.jpg  labelled contact sheets of every window (a frame every 3 s, events marked) - READ THEM ALL
  captions.jpg         the always-on caption band, when there is one (channel_style.json "caption_band")
  fixed_<i>.jpg        each screen-fixed element (bug, pill, gauge: "screen_fixed"), the box marked
New keys (added, nothing renamed): render_mix (real / 2d / 3d share of the shots), rendered_3d, caption_band,
screen_fixed, devices_step (style_report.json's devices matched to these, or flagged "missed by channel_style").

How it reads a window (one ffmpeg decode, cached in style/.frames):
  1. Scene detections (ffmpeg scene > 0.32 on a 320 px copy). Detections < 0.5 s apart are ONE event (an animated
     arrow fires the detector 22 times in 2.4 s). Each event is typed on 32x18 grey thumbnails before / after it:
       cut = a new picture; pop = something pops in or out over the SAME picture (>= half the cells unchanged and
       >= 40 % of the old content still there); dim = the same picture darker / brighter (cells correlate >= 0.6,
       brightness x0.7 or x1.4). Big one-frame changes the detector missed (a text card cut to a page of the same
       colour) are added as events too ("m"). Each event is then typed again on two FULL frames with analyze.py's
     change_kind (shift-tolerant, ink kept): the thumbnails call a cut between two dark cards a dim (kind_thumb keeps
     their first guess).
     -> "new scene every X s" (median shot between hard cuts) and "something new every Y s" (cuts + pop-ins / dims).
  2. A SHOT (event to event) is the unit, judged as a whole: a card that builds up is ONE shot, and its finished
     state (the last frame >= 0.3 s before its end) is what represents it. A near-empty page that then fills is
     that scene's ENTRY, not a device of its own.
  3. SigLIP (the model source.py subject uses) labels each shot with documentary layouts (date card, framed photos,
     map, route map, newspaper, document, quote card, portrait card, timeline, lower third, big number...) and the
     footage kind (real, archive, illustrated, screen recording). Graphic = SigLIP sure, or flat colour + edges.
     How a picture was MADE is read on the full frame (render_kind): grain left in the flat areas = camera / film;
     few flat fills = flat 2D vector; neither = a clean 3D render. Per video the 2D / 3D minority follows the majority.
     A light rectangle with a border band on a dark ground is a framed print ("framed photos"), a device.
  4. Looks: the mean image embedding of each graphic shot, grouped across ALL videos (average linkage, cosine),
     INSIDE each label (a print, a film still and a card on the same dark ground are three devices).
     A look is a STYLE device only when it comes back in >= need(N) videos (N <= 10: min(3, 60 % of N); above:
     max(2, 30 % of N)). Classes: style / label only (only the label repeats, no shared look) / occasional (2 videos)
     / one-off / base layer (a label over 35 % of the graphic frames with 8+ looks, or on >= 45 % of all frames: the
     channel's everyday picture, never a template).
  5. Text devices: letters that APPEAR inside a shot (typed or popped in): new edges that form a row of letter-high
     strokes, whose change stays inside the box (a moving mouth, hand or snow is not text), with an ink share of
     0.2-0.9. Matched across videos by letter colour + size + background, so they match whatever the words say.
  6. Overlays over moving footage (edges that stay put while the picture moves): lower thirds, labels, captions.
     A small box in a corner on > 30 % of the footage frames is the channel's bug / watermark: NEVER copy it.
  6b. Caption band: a line of high-contrast letters in one band of the lower frame on >= 45 % of the frames of most
     videos; its fill colours are read on the letters' brightest pixels, the outline on the darkest.
  6c. Screen-fixed elements: edges at the same place of the SCREEN across many shots (a bug, an age pill, a depth
     gauge). Same pixels every time in a corner = bug; a frame whose inside changes = a device.
  7. Palette per video, card background per video (flags when the videos differ: pick one, never an average),
     accents counted once per shot (text accents read inside text boxes, fill accents >= 0.3 % of the frame),
     colours shared by the videos, and the grade of the footage (analyze.py look: tints, haze, vignette, focus).
  8. Structure per window position (opening / middle / ending): graphic time, overlay share, black share, how often
     a graphic comes, the longest run of footage without one, back-to-back graphics; first graphic; chapters;
     what the video ends on (only from a window that reaches the end).

Everything here is a DRAFT for your eyes: read every sheet and montage before you build. These windows are analysis
copies: never put them in an output video, never publish them. Needs ffmpeg, numpy, opencv-python, Pillow;
torch + transformers for SigLIP (without them, graphics are found by flat colour + edges only and nothing is matched
across videos by look).
"""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

VERSION = 1
SCENE = 0.32
MERGE_GAP = 0.5
THUMB_FPS, TW, TH = 10, 32, 18
MIN_FRAMES = 2
BASE_SHARE, BASE_LOOKS = 0.35, 8
SCENE_LABELS = {"character card", "3d render", "illustrated scene", "cartoon", "graphic"}   # a phone screen or a print never is
BASE_TIME = 0.45         # a graphic label on >= 45 % of ALL studied frames is the base layer (the footage), not a device
GAP_AD = 40              # s without subtitles early in a video: likely a sponsor read the channel left out of its subtitles
INTRO_S = 15             # a device seen only in the first 15 s of each video is the channel's intro / logo: never copied
AD = re.compile(r"(?i)\b(sponsor(ed|s|ing)?|promo code|use (my |the )?code|discount|free trial|\d+ ?% off|link (is )?in the description|"
                r"first \d+ (people|users|subscribers)|patreon|sign up (now|today|for free)|download (it|the app) (now|today|for free))\b")
INK_MIN, INK_MAX = 0.2, 0.9
GRAPHIC_P = [
    ("date card", "a date or a year written on a plain background"),
    ("character card", "a cartoon character on a plain background with a short handwritten caption"),
    ("headline over picture", "a big headline text over a picture"),
    ("title card", "a title card with big bold text on a plain background"),
    ("text on black", "white text on a black screen"),
    ("framed photos", "old photographs in frames on a dark background"),
    ("map", "a map with country names"),
    ("route map", "a map with arrows and a route line"),
    ("globe", "a 3d globe of the earth seen from space"),
    ("lower third", "a name caption box at the bottom of a video frame"),
    ("big number", "a big number on screen"),
    ("chart", "a bar chart or a line graph"),
    ("timeline", "a timeline with years along a line"),
    ("checklist", "a list of points with ticks or crosses next to the text"),
    ("crossed-out icons", "icons crossed out with red X marks"),
    ("framed inset", "a framed picture over a darkened scene"),
    ("document", "an old document or a letter"),
    ("newspaper", "an old newspaper page with headlines"),
    ("quote card", "a quote in large text with quotation marks"),
    ("portrait card", "a portrait photo in a frame with a name label"),
    ("photo collage", "a collage of several photographs on a background"),
    ("infographic", "an infographic with icons and labels"),
    ("diagram", "a labelled technical diagram"),
    ("3d render", "a 3d rendered model on a dark background"),
    ("logo card", "a logo on a plain background"),
    ("screenshot", "a screenshot of a website or an app"),
    ("end screen", "a youtube end screen with video thumbnails"),
    ("split screen", "a split screen comparing two pictures side by side"),
    # added after real reaps: dark satellite maps, charts as tables, framed prints, cartoon chapter / fact cards
    ("map", "a dark blue satellite map of a country seen from above"),
    ("chart", "a table of numbers with bars on a dark background"),
    ("framed photos", "a black and white photograph with a white border lying on a dark background"),
    ("chapter card", "a chapter title card with a round icon, a number and a big title"),
    ("sunburst card", "a cartoon object on a background of radial sunburst rays"),
    ("calendar", "a calendar page showing a date"),
]
FOOTAGE_P = [
    ("footage", "a photo of a real scene"), ("people", "a photo of people"), ("archive film", "a black and white film still"),
    ("landscape", "a landscape photo"), ("street", "a photo of a city street"), ("talking head", "a person talking to the camera"),
    ("aerial", "an aerial drone photo"), ("object", "a close-up photo of an object"), ("soldiers", "a photo of soldiers"),
    ("old photo", "an old historical photograph"), ("painting", "a classical oil painting"), ("vehicle", "a photo of a vehicle"),
    ("interior", "a photo of a room interior"), ("crowd", "a photo of a crowd"),
    ("illustrated scene", "a cartoon illustration of a scene with several characters"),
    ("screen recording", "a screen recording of video editing software"),
    ("screen recording", "a screenshot of a computer program interface"),
]
DRAWN_P = [("drawn", "a cartoon drawing"), ("drawn", "a hand-drawn illustration with simple characters"),
           ("photo", "a real photograph"), ("photo", "a still frame from a filmed video")]
ARCHIVE = ("archive film", "old photo")
HUES = [(20, "crimson / pink"), (55, "red"), (75, "orange"), (105, "yellow"), (140, "yellow-green"), (190, "green"),
        (230, "teal / cyan"), (275, "blue"), (310, "violet"), (345, "purple / magenta"), (361, "crimson / pink")]
TUTORIAL = r"\b(guide|tutorial|course|masterclass|lesson|walkthrough|how i (made|edit|animate))\b"
PINK = (160, 64, 255)


def need(nv):
    """videos a look must appear in to be a STYLE device (3 of 30 videos is a coincidence, not the style)"""
    if nv <= 1:
        return 1
    return min(nv, max(min(3, math.ceil(0.6 * nv)), max(2, math.ceil(0.3 * nv))))


def lowprio():
    """heavy work: keep the computer usable (the shared priority level, 4 cores; ffmpeg children follow it)"""
    try:
        import priority
        priority.apply()
    except ImportError:
        pass
    try:
        import os
        import psutil
        p = psutil.Process()
        cores = list(range(min(4, os.cpu_count() or 1)))
        if hasattr(p, "cpu_affinity"):
            p.cpu_affinity(cores)
    except Exception:
        pass


def mmss(s):
    s = float(s or 0)
    return f"{int(s // 60)}:{s % 60:04.1f}"


def _j(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


# ---------------------------------------------------------------- one decode per window
def window_pass(src, cdir, every, force=False):
    """scene detections, frames every `every` s (384 px), grey thumbnails at 10 fps (32x18) - cached"""
    cdir.mkdir(parents=True, exist_ok=True)
    st = src.stat()
    key = {"src": f"{src.name}|{st.st_size}|{int(st.st_mtime)}", "every": every, "v": VERSION}
    cache, thf = cdir / "pass.json", cdir / "thumbs.raw"
    c = _j(cache)
    frames = sorted(cdir.glob("f_*.jpg"))
    if not force and c and c.get("key") == key and thf.exists() and len(frames) == c.get("nframes"):
        ts, dur = c["ts"], c["dur"]
    else:
        for f in frames + [thf, cache]:
            Path(f).unlink(missing_ok=True)
        fc = (f"[0:v]split=3[a][c][e];[a]scale=320:-2,select='gt(scene,{SCENE})',showinfo[ao];"
              f"[c]fps=1/{every},scale=384:-2[co];[e]fps={THUMB_FPS},scale={TW}:{TH}:flags=area,format=gray[eo]")
        r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-y", "-i", str(src), "-an", "-filter_complex", fc,
                            "-map", "[co]", "-q:v", "4", str(cdir / "f_%04d.jpg"),
                            "-map", "[eo]", "-f", "rawvideo", "-pix_fmt", "gray", str(thf),
                            "-map", "[ao]", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        ts = [float(l.split("pts_time:")[1].split()[0]) for l in r.stderr.splitlines() if "pts_time:" in l and "Parsed_showinfo" in l]
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                   capture_output=True, text=True).stdout.strip() or 0)
        frames = sorted(cdir.glob("f_*.jpg"))
        cache.write_text(json.dumps({"key": key, "ts": ts, "dur": dur, "nframes": len(frames)}), encoding="utf-8")
    th = np.fromfile(thf, dtype=np.uint8) if thf.exists() else np.zeros(0, np.uint8)
    th = th[:len(th) // (TW * TH) * TW * TH].reshape(-1, TH, TW)
    return {"cuts": ts, "events": events(ts, th), "dur": dur, "frames": [str(f) for f in frames], "thumbs": th}


def cut_kind(A, B):
    """32x18 grey thumbnails before / after a change -> 'pop', 'dim' or 'cut'"""
    same = np.abs(A - B) <= 14
    content = np.abs(A - np.median(A)) > 24
    kept = same[content].mean() if content.sum() >= 8 else 1.0
    if same.mean() >= 0.5 and kept >= 0.4:
        return "pop"
    if A.std() > 6 and B.std() > 6:
        cc = float(np.corrcoef(A.ravel(), B.ravel())[0, 1])
        ratio = (B.mean() + 1) / (A.mean() + 1)
        if cc >= 0.6 and (ratio < 0.7 or ratio > 1.4):
            return "dim"
    return "cut"


def events(ts, th, fps=THUMB_FPS):
    groups = []
    for t in sorted(ts):
        if groups and t - groups[-1][1] < MERGE_GAP:
            groups[-1][1] = t
            groups[-1][2] += 1
        else:
            groups.append([t, t, 1])
    out = []
    for a, b, k in groups:
        kind = "cut"
        if len(th):
            i0 = min(len(th) - 1, max(0, int(math.floor(a * fps)) - 1))
            i1 = min(len(th) - 1, int(math.ceil(b * fps)) + 3)
            kind = cut_kind(th[i0].astype(float), th[i1].astype(float))
        out.append({"t": round(a, 2), "end": round(b, 2), "n": k, "kind": kind})
    if len(th) > 2:
        f = th.astype(float)
        d = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
        for i in range(len(d)):
            if d[i] < 20:
                continue
            nb = np.concatenate([d[max(0, i - 10):i], d[i + 1:i + 11]])
            t = (i + 1) / fps
            if d[i] < 4 * (np.median(nb) if len(nb) else 0) + 2 or any(e["t"] - MERGE_GAP < t < e["end"] + MERGE_GAP for e in out):
                continue
            out.append({"t": round(t, 2), "end": round(t, 2), "n": 0,
                        "kind": cut_kind(f[max(0, i - 1)], f[min(len(f) - 1, i + 4)]), "missed": True})
    return sorted(out, key=lambda e: e["t"])


def segments(bounds, d, first_real, last_real):
    out, a = [], 0.0
    pts = sorted(bounds) + [(d, d)]
    for k, (t, end) in enumerate(pts):
        if t - a > 0.04:
            out.append({"a": round(a, 2), "b": round(t, 2), "edge_a": not out and a == 0.0 and not first_real,
                        "edge_b": k == len(pts) - 1 and not last_real})
        a = max(a, end)
    return out


def ad_spans(reap, vid):
    """sponsor reads and channel ads, from the subtitles (source time): [(start, end, words)]. Two hits make a span
    (one passing "discount" does not), padded 15 s each side. Their shots are left out of every number."""
    subs = _j(Path(reap) / "subs" / f"{vid}.json") or []
    hits = [(float(a), float(b), AD.search(t).group(0)) for a, b, t in subs if AD.search(t or "")]
    out = []
    for a, b, w in hits:
        if out and a - 15 <= out[-1][1]:
            out[-1][1], out[-1][2], out[-1][3] = max(out[-1][1], b + 15), out[-1][2] + [w], out[-1][3] + 1
        else:
            out.append([max(0.0, a - 15), b + 15, [w], 1])
    res = [(round(a, 1), round(b, 1), ", ".join(dict.fromkeys(ws))) for a, b, ws, n in out if n >= 2]
    # the channel's own subtitles often skip the sponsor read: a hole of >= 40 s in the speech, inside the first 40 %
    dur = float((_j(Path(reap) / "meta" / f"{vid}.json") or {}).get("duration") or 0)
    for (a0, b0, t0), (a1, _, _) in zip(subs, subs[1:]):
        b0 = min(float(b0), float(a0) + 0.4 * len((t0 or "").split()))   # a line held for a minute (a chapter title) is not speech
        if a1 - b0 >= GAP_AD and (not dur or b0 < 0.4 * dur) and not any(x <= b0 <= y for x, y, _ in res):
            res.append((round(max(a0, b0 - 3), 1), round(a1 - 1, 1), f"no subtitles for {a1 - b0:.0f} s: a sponsor read or a music-only part"))
    return sorted(res)


def stats(shots, cuts, span, pops=0, units=None):
    out = {"shots": len(shots), "cuts": cuts, "pops": pops, "span_s": round(span, 1),
           "cuts_per_min": round(cuts / span * 60, 1) if span else 0, "changes_per_min": round((cuts + pops) / span * 60, 1) if span else 0}
    if units:
        out["unit_median"] = round(statistics.median(units), 2)
    if not shots:
        return out
    s = sorted(shots)
    n = len(s)
    q = lambda f: s[min(n - 1, int(round(f * (n - 1))))]
    out.update(median=round(statistics.median(s), 2), mean=round(statistics.mean(s), 2), p10=round(q(0.1), 2), p90=round(q(0.9), 2),
               under2=round(sum(x < 2 for x in s) / n, 2), over8=round(sum(x > 8 for x in s) / n, 2))
    return out


# ---------------------------------------------------------------- colour helpers (OpenCV 8-bit Lab, BGR pictures)
def labf(px8):
    px = np.asarray(px8, dtype="float32").reshape(-1, 3)
    return np.stack([px[:, 0] * 100 / 255, px[:, 1] - 128, px[:, 2] - 128], 1)


def labf_hex(lab):
    px = np.clip(np.array([lab[0] * 255 / 100, lab[1] + 128, lab[2] + 128], dtype="float32").reshape(1, 1, 3), 0, 255).astype("uint8")
    b, g, r = cv2.cvtColor(px, cv2.COLOR_LAB2BGR)[0, 0]
    return f"#{int(r):02X}{int(g):02X}{int(b):02X}"


def de(a, b):
    return float(math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b))))


def hue_name(h):
    return next(nm for b, nm in HUES if h < b)


def light_name(lab):
    L, a, b = lab
    c = math.hypot(a, b)
    if c < 2.5:
        return "white" if L >= 97 else "light grey"
    if b > 2 and b >= abs(a):
        return "cream / warm white"
    if b < -2:
        return "cool white"
    return "off-white"


def kmeans_lab(px, k):
    """[(Lab float centre, share)] biggest first"""
    if len(px) < k * 4:
        return []
    px = px.astype("float32")
    if len(px) > 25000:
        px = px[np.random.default_rng(0).choice(len(px), 25000, replace=False)]
    _, lab, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=k) / len(px)
    return [(cen[i], float(cnt[i])) for i in np.argsort(-cnt)]


# ---------------------------------------------------------------- text and overlays
def glyph_boxes(m, H, W):
    """components of an edge mask that read as a line of text: wider than tall, many small strokes"""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(9, W // 40), max(3, H // 70)))
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k), 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if w < W * 0.05 or h < H * 0.022 or h > H * 0.2 or w < h * 1.3 or w > W * 0.96:
            continue
        nc, _, cst, _ = cv2.connectedComponentsWithStats(m[y:y + h, x:x + w], 8)
        if sum(1 for j in range(1, nc) if cst[j][4] >= 4) < max(4, 0.6 * w / max(h, 1)):
            continue
        out.append((int(x), int(y), int(w), int(h)))
    return out


def static_text_boxes(g):
    return glyph_boxes((cv2.Canny(g, 80, 200) > 0).astype("uint8"), *g.shape)


def ink(bgr, gray, box, changed=None, detail=None):
    """text colour inside a box -> (L*a*b* or None, 'light' | 'dark' | '<hue> box' background, hue | 'white' | 'black', ink pixels).
    The background is read on a thin ring just OUTSIDE the box (big bold letters fill most of their own box). When the
    pixels that differ from that ring are two colours, one solid (a filled box behind the words) and one in thin strokes
    (the letters), the letters are the strokes: "cream letters on a red box", not "red letters". detail (a dict) gets
    the box colour ('box_lab')."""
    x, y, w, h = box
    H, W = gray.shape
    gb = gray[y:y + h, x:x + w].astype(int)
    pad = max(2, h // 8)
    x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(W, x + w + pad), min(H, y + h + pad)
    ring = np.ones((y1 - y0, x1 - x0), bool)
    ring[y - y0:y - y0 + h, x - x0:x - x0 + w] = False
    rv = gray[y0:y1, x0:x1][ring]
    bg = float(np.median(rv)) if rv.size >= 8 else float(np.median(gb))
    m = np.abs(gb - bg) > 30
    if changed is not None:
        m &= changed[y:y + h, x:x + w]
    if m.sum() < 8:
        return None, ("light" if bg > 128 else "dark"), None, 0
    lab = labf(cv2.cvtColor(np.ascontiguousarray(bgr[y:y + h, x:x + w]), cv2.COLOR_BGR2LAB)[m])
    bgname = "light" if bg > 128 else "dark"
    # the box is tight around the words and the ring is ONE saturated colour: the words sit in a filled box (cream
    # letters in a red title box). The letters are the pixels farthest from the box colour (the rest is their blur into it)
    rl = labf(cv2.cvtColor(np.ascontiguousarray(bgr[y0:y1, x0:x1]), cv2.COLOR_BGR2LAB)[ring]) if ring.any() else None
    if rl is not None and len(rl) >= 8:
        rmed = np.median(rl, 0)
        if math.hypot(rmed[1], rmed[2]) > 22 and gray[y0:y1, x0:x1][ring].std() < 14 and len(lab) >= 12:
            bh = (math.degrees(math.atan2(rmed[2], rmed[1])) + 360) % 360
            bgname = f"{hue_name(bh)} box"
            if detail is not None:
                detail["box_lab"] = [round(float(v), 1) for v in rmed]
            dist = np.linalg.norm(lab - rmed, axis=1)
            lab = lab[dist >= np.percentile(dist, 60)]
            col = np.median(lab, 0)
            C_ = math.hypot(col[1], col[2])
            hue = (hue_name((math.degrees(math.atan2(col[2], col[1])) + 360) % 360) if C_ > 22 and de(col, rmed) > 25
                   else ("white" if col[0] > 60 else "black"))
            return [round(float(v), 1) for v in col], bgname, hue, int(m.sum())
    if len(lab) >= 40:
        cl = kmeans_lab(lab, 2)
        if len(cl) == 2 and cl[1][1] >= 0.12 and de(cl[0][0], cl[1][0]) > 35:
            full = labf(cv2.cvtColor(np.ascontiguousarray(bgr[y:y + h, x:x + w]), cv2.COLOR_BGR2LAB).reshape(-1, 3))
            dd = np.stack([np.linalg.norm(full - c, axis=1) for c, _ in cl], 1)
            lab_img = np.where(m.ravel(), dd.argmin(1), -1).reshape(h, w)
            solid = []
            for j in range(2):
                mj = (lab_img == j).astype(np.uint8)
                solid.append(float((cv2.erode(mj, np.ones((3, 3), np.uint8)) > 0).sum()) / max(1, mj.sum()))
            bi = int(np.argmax(solid))
            if solid[bi] >= 0.55 and solid[bi] >= solid[1 - bi] + 0.2 and (lab_img == bi).mean() >= 0.3:
                boxc, letc = cl[bi][0], cl[1 - bi][0]
                bc = math.hypot(boxc[1], boxc[2])
                bh = (math.degrees(math.atan2(boxc[2], boxc[1])) + 360) % 360
                bgname = f"{hue_name(bh)} box" if bc > 22 else ("light box" if boxc[0] > 60 else "dark box")
                if detail is not None:
                    detail["box_lab"] = [round(float(v), 1) for v in boxc]
                lab = labf(cv2.cvtColor(np.ascontiguousarray(bgr[y:y + h, x:x + w]), cv2.COLOR_BGR2LAB)[lab_img == 1 - bi])
    C = np.hypot(lab[:, 1], lab[:, 2])
    sat = C > 22
    if sat.mean() >= 0.35:
        hh = (np.degrees(np.arctan2(lab[sat, 2], lab[sat, 1])) + 360) % 360
        names = [hue_name(v) for v in hh]
        hue = max(set(names), key=names.count)
        keep = np.array([nm == hue for nm in names])
        col = np.median(lab[sat][keep], 0)
    else:
        col = np.median(lab, 0)
        hue = "white" if col[0] * 255 / 100 > bg or (bgname.endswith("box") and col[0] > 60) else "black"
    return [round(float(v), 1) for v in col], bgname, hue, int(m.sum())


def glyph_row(m, h):
    nc, _, st, _ = cv2.connectedComponentsWithStats(m, 8)
    return sum(1 for j in range(1, nc) if st[j][4] >= 4 and st[j][3] >= 0.4 * h) >= 3


def moves_around(d, box, share):
    """the change does not stop at the box: a mouth, a hand, snow, a sliding picture - not letters appearing"""
    x, y, w, h = box
    H, W = d.shape
    py, px = max(3, int(h * 0.8)), max(3, int(w * 0.25))
    X0, Y0, X1, Y1 = max(0, x - px), max(0, y - py), min(W, x + w + px), min(H, y + h + py)
    inner = float(d[y:y + h, x:x + w].sum())
    ring = (float(d[Y0:Y1, X0:X1].sum()) - inner) / max(1, (X1 - X0) * (Y1 - Y0) - w * h)
    return ring > 0.45 * max(inner / max(1, w * h), 1e-3) and ring > 2.5 * max(share, 1e-3)


def text_in(g1, g2, bgr2):
    """text that APPEARS between two frames of one shot -> [{box (0-1), h, bg, hue, lab, ink}]"""
    if g1.shape != g2.shape:
        return []
    H, W = g2.shape
    d = cv2.absdiff(g1, g2) > 28
    share = d.mean()
    if share < 0.0015 or share > 0.25:
        return []
    k3, k5 = np.ones((3, 3), "uint8"), np.ones((5, 5), "uint8")
    old = cv2.dilate((cv2.Canny(g1, 80, 200) > 0).astype("uint8"), k3) > 0
    new = ((cv2.Canny(g2, 80, 200) > 0) & ~old & (cv2.dilate(d.astype("uint8"), k5) > 0)).astype("uint8")
    if new.sum() < 40:
        return []
    e2 = cv2.Canny(g2, 80, 200) > 0
    boxes = []
    for box in glyph_boxes(new, H, W):
        x, y, w, h = box
        if new[y:y + h, x:x + w].sum() < 0.5 * max(1, e2[y:y + h, x:x + w].sum()):
            continue
        if not glyph_row(new[y:y + h, x:x + w], h) or moves_around(d, box, share):
            continue
        boxes.append(box)
    if boxes and callable(bgr2):
        bgr2 = bgr2()
    out = []
    for box in boxes:
        col, bg, hue, n = ink(bgr2, g2, box, cv2.dilate(d.astype("uint8"), k3) > 0)
        x, y, w, h = box
        share_ink = n / float(w * h)
        if not hue or not INK_MIN <= share_ink <= INK_MAX:
            continue
        out.append({"box": (round(x / W, 3), round(y / H, 3), round((x + w) / W, 3), round((y + h) / H, 3)), "h": round(h / H, 3),
                    "bg": bg, "hue": hue, "lab": col, "ink": round(share_ink, 3)})
    return out


def overlay_boxes(g, gp, gn):
    """static text / panels laid OVER moving footage: edges that stay put between this frame and a neighbour 1.5 s
    away while most of the picture moves -> [(x0, y0, x1, y1)] 0-1"""
    H, W = g.shape
    e = cv2.Canny(g, 80, 200) > 0
    best = None
    for nb in (gp, gn):
        if nb is None or nb.shape != g.shape:
            continue
        d = cv2.absdiff(g, nb)
        if (d > 14).mean() < 0.35:
            continue
        se = ((d <= 6) & e).astype("uint8")
        best = se if best is None else (best & se)
    if best is None:
        return []
    m = cv2.morphologyEx(best, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (11, 5)))
    n, _, st, _ = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if w < W * 0.06 or h < H * 0.03 or area < 220 or h > H * 0.45 or w > W * 0.98 or w < h * 1.2:
            continue
        roi = best[y:y + h, x:x + w]
        if roi.mean() < 0.10 or roi.sum() < 60:
            continue
        nc, _, cst, _ = cv2.connectedComponentsWithStats(roi, 8)
        if sum(1 for j in range(1, nc) if cst[j][4] >= 4) < max(4, 0.5 * w / max(h, 1)):
            continue
        if (y <= 1 or y + h >= H - 1) and h < 8:
            continue
        out.append((x / W, y / H, (x + w) / W, (y + h) / H))
    return out


def zone(b):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    xs = "left" if cx < 0.36 else ("right" if cx > 0.64 else "centre")
    ys = "top" if cy < 0.2 else ("upper" if cy < 0.45 else ("middle" if cy < 0.62 else ("lower third" if cy < 0.85 else "bottom")))
    return f"{ys}, {xs}"


def zone9(b):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return f"{'top' if cy < 0.33 else ('bottom' if cy > 0.66 else 'middle')} {'left' if cx < 0.36 else ('right' if cx > 0.64 else 'centre')}"


def tsize(h):
    return "small" if h < 0.045 else ("medium" if h < 0.09 else "big")


# ---------------------------------------------------------------- picture kind, prints, captions, screen-fixed elements
def reclassify(src, ev):
    """type each event on two FULL frames (before the first detection, after the last) with analyze.change_kind: the
    32x18 thumbnails called a cut between two dark cards on the same smoke ground a 'dim' (the vignette dominates them)"""
    import analyze
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    for e in ev:
        a = analyze.read_at(cap, e["t"] * fps - 2)
        b = analyze.read_at(cap, e["end"] * fps + 4)
        if a is not None and b is not None:
            e["kind_thumb"], e["kind"] = e["kind"], analyze.change_kind(a, b)
    cap.release()
    return ev


def render_feats(bgr):
    """pixel cues of how a picture was made (on a 960 px copy): noise = sensor / film grain left in the smooth areas
    (real footage keeps some after YouTube's compression; renders and vector art have none); flat = share of 16x16
    blocks of one flat colour; top12 = share of pixels covered by the 12 most common colours (4 bits a channel): flat
    vector art uses few fills, lit 3D sets spread over many shades"""
    im = cv2.resize(bgr, (960, 540), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bl = cv2.GaussianBlur(g, (0, 0), 1.2)
    res = g - bl
    gm = np.abs(cv2.Sobel(bl, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(bl, cv2.CV_32F, 0, 1))
    sm = gm < 6
    noise = float(1.4826 * np.median(np.abs(res[sm] - np.median(res[sm])))) if sm.mean() > 0.02 else 0.0
    std = g[:528].reshape(33, 16, 60, 16).std(axis=(1, 3))
    q = (im >> 4).reshape(-1, 3).astype(np.int32)
    cnt = np.sort(np.bincount(q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2], minlength=4096))[::-1]
    return {"noise": round(noise, 3), "flat": round(float((std < 1.2).mean()), 3), "top12": round(float(cnt[:12].sum() / cnt.sum()), 3),
            "luma": round(float(g.mean()), 1)}


def render_kind(f):
    """'real' (camera / film: grain in the flat areas), '2d' (flat vector: few flat fills), '3d' (a clean render: no grain,
    smooth shading over many shades). Measured on the three test reaps: real archive noise ~0.3, 3D sets ~0.1, flat 2D ~0.02;
    flat 2D top12 ~0.88 and flat ~0.5 against 3D ~0.51 / ~0.34. A dark frame (luma < 25) is not judged."""
    if f is None or f["luma"] < 25:
        return None
    if f["noise"] >= 0.22:
        return "real"
    if f["top12"] >= 0.72 and f["flat"] >= 0.38:
        return "2d"
    return "3d"


def framed_print(bgr):
    """a photo print laid on a dark ground: one light, nearly rectangular object (any tilt) covering 6-75 % of the
    frame, not touching the frame edges, with a light border band and a dark ground around it"""
    g = cv2.cvtColor(cv2.resize(bgr, (384, 216), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    H, W = g.shape
    ring = np.concatenate([g[:8].ravel(), g[-8:].ravel(), g[:, :8].ravel(), g[:, -8:].ravel()])
    ground = float(np.median(ring))
    if ground > 70:
        return False
    m = (g > ground + 45).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        return False
    i = 1 + int(np.argmax(st[1:, 4]))
    x, y, w, h, area = st[i]
    if not 0.06 <= area / (H * W) <= 0.75 or x <= 3 or y <= 3 or x + w >= W - 3 or y + h >= H - 3:
        return False
    cnts, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    hull = cv2.convexHull(max(cnts, key=cv2.contourArea))
    (cx, cy), (rw, rh), ang = cv2.minAreaRect(hull)
    if rw * rh <= 0 or cv2.contourArea(hull) / (rw * rh) < 0.9:
        return False
    # the border band: a thin ring just inside the rectangle is lighter and flatter than the picture inside
    box = cv2.boxPoints(((cx, cy), (rw, rh), ang)).astype(np.int32)
    inner = cv2.boxPoints(((cx, cy), (rw * 0.94, rh * 0.94), ang)).astype(np.int32)
    mo, mi = np.zeros_like(g), np.zeros_like(g)
    cv2.fillPoly(mo, [box], 1)
    cv2.fillPoly(mi, [inner], 1)
    band = g[(mo > 0) & (mi == 0)]
    core = g[mi > 0]
    return bool(len(band) > 30 and np.median(band) > 150 and np.median(band) >= np.median(core) + 10 and core.std() > 18)


def text_lines(g):
    """lines of high-contrast text (light letters with a dark outline or shadow, or dark letters on light) on a ~960 px
    grey frame: pixels whose 3x3 range is >= 180 levels, grouped into rows of letter-like strokes"""
    k3 = np.ones((3, 3), np.uint8)
    m = ((cv2.dilate(g, k3).astype(np.int16) - cv2.erode(g, k3).astype(np.int16)) >= 180).astype(np.uint8)
    return glyph_boxes(m, *g.shape)


def caption_colour(bgr, box):
    """fill and outline of caption letters: the fill is read on the letters' own extreme pixels (brightest 15 % for light
    letters, darkest for dark ones), not averaged with the outline or the picture behind"""
    x, y, w, h = box
    crop = bgr[y:y + h, x:x + w]
    if crop.size == 0:
        return None, None
    L = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3)
    l = L[:, 0].astype(float)
    hi, lo = l >= np.percentile(l, 85), l <= np.percentile(l, 10)
    fill, out = np.median(labf(L[hi]), 0), np.median(labf(L[lo]), 0)
    if fill[0] < 55:              # dark letters: swap
        fill, out = out, fill
    return fill, out


def caption_band(frames, nd, nv):
    """a caption band: a line of text in the same horizontal band (lower 35 % of the frame) on most frames of most videos.
    frames = [(video n, bgr 960 px)] -> dict or None"""
    per_v = {}
    for vn, bgr in frames:
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        H, W = g.shape
        d = per_v.setdefault(vn, {"n": 0, "rows": Counter(), "hits": []})
        if g.mean() < 18:
            continue
        d["n"] += 1
        seen = set()
        for x, y, w, h in text_lines(g):
            cx, cy = (x + w / 2) / W, (y + h / 2) / H
            if abs(cx - 0.5) < 0.3 and w / W >= 0.05 and cy >= 0.62:
                b = int(cy * 50)
                if b not in seen:
                    seen.add(b)
                    d["rows"][b] += 1
                    d["hits"].append((b, bgr, (x, y, w, h)))
    tot = Counter()
    for d in per_v.values():
        for b, c in d["rows"].items():
            tot[b] += c / max(1, d["n"])
    if not tot:
        return None
    best = max(tot, key=lambda b: tot[b - 1] + tot[b] + tot[b + 1])
    share = {vn: round(sum(d["rows"][b] for b in (best - 1, best, best + 1)) / max(1, d["n"]), 2) for vn, d in per_v.items()}
    strong = [vn for vn, s in share.items() if s >= 0.45]
    if len(strong) < (nd if nv > 1 else 1):
        return None
    fills, outs, hs, ys = [], [], [], []
    for vn in strong:
        for b, bgr, box in per_v[vn]["hits"]:
            if abs(b - best) <= 1:
                f, o = caption_colour(bgr, box)
                if f is not None:
                    fills.append(f)
                    outs.append(o)
                hs.append(box[3] / bgr.shape[0])
                ys.append((box[1] + box[3] / 2) / bgr.shape[0])
    styles = []
    if fills:
        F_ = np.array(fills, "float32")
        k = 2 if len(F_) >= 12 else 1
        for c, s in kmeans_lab(F_, k):
            styles.append({"fill": labf_hex(c), "share": round(s, 2), "name": light_name(c) if c[0] > 80 else "coloured / dark"})
        if len(styles) == 2 and de(_hex_lab(styles[0]["fill"]), _hex_lab(styles[1]["fill"])) < 6:
            styles = [dict(styles[0], share=1.0)]
    out_med = np.median(np.array(outs), 0) if outs else None
    return {"videos": strong, "share_of_frames": share, "y_centre": round(float(np.median(ys)), 3) if ys else None,
            "line_height_pct": round(float(np.median(hs)) * 100, 1) if hs else None, "styles": styles,
            "outline": labf_hex(out_med) if out_med is not None and out_med[0] < 35 else None, "frames": len(fills)}


def _hex_lab(hx):
    rgbv = np.array([[[int(hx[i:i + 2], 16) for i in (5, 3, 1)]]], "uint8")
    return labf(cv2.cvtColor(rgbv, cv2.COLOR_BGR2LAB))[0]


def fixed_elements(grays_by_v, nd, nv, band=None):
    """screen-fixed elements: edges that stay at the same place of the SCREEN on many shots while the pictures change (a
    channel bug, an age / score pill, a depth gauge, a progress bar, a counter frame). grays_by_v = {video n or (video n,
    window): [grey frame of each shot]}: per WINDOW finds an element that is on only in one part of a video (a depth gauge
    during the dive). A corner element whose pixels never change is the channel's bug / watermark (never copy it); one
    whose border stays but whose inside changes is a device (a pill with a changing number). "on" = for each video, the
    indices (into its list) of the shots where the element is on, for the montage."""
    found = []
    for key, gs0 in grays_by_v.items():
        vn = key[0] if isinstance(key, tuple) else key
        idx = [i for i, g in enumerate(gs0) if g.mean() >= 18]
        gs = [gs0[i] for i in idx]
        if len(gs) < 6:
            continue
        H, W = gs[0].shape
        E = np.stack([cv2.dilate((cv2.Canny(g, 30, 90) > 0).astype(np.uint8), np.ones((3, 3), np.uint8)) for g in gs]).astype(np.float32)
        freq = E.mean(0)
        # (stricter edge levels were tried for a thin gauge on flat 2D scenes: they add more set edges than they find)
        m = (freq >= 0.2).astype(np.uint8)
        n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), 8)
        for x, y, w, h, a in ((int(v) for v in st[i]) for i in range(1, n)):
            bx = (x / W, y / H, (x + w) / W, (y + h) / H)
            if a < 25 or w * h > 0.12 * W * H or (w > 0.9 * W) or (h > 0.95 * H and w > 0.1 * W):
                continue
            if band and bx[1] >= band - 0.08 and bx[3] <= band + 0.08 and w > 0.15 * W:
                continue            # the caption band itself
            crops = np.stack([g[y:y + h, x:x + w].astype(np.float32) for g in gs])
            on = E[:, y:y + h, x:x + w].mean(axis=(1, 2)) >= 0.5 * float(freq[y:y + h, x:x + w].mean())
            sub = crops[on]
            same = float(np.mean(np.abs(sub - np.median(sub, 0)).mean(axis=(1, 2)) < 8)) if len(sub) else 0.0
            # screen-fixed means fixed OVER CHANGING PICTURES: when the rest of the frame is the same set too (a static
            # camera in one room), the edges are the set's, not an overlay's
            if on.sum() >= 3:
                full = np.stack([gs[i] for i in np.nonzero(on)[0]]).astype(np.float32)
                outside = np.ones((H, W), bool)
                outside[max(0, y - 4):y + h + 4, max(0, x - 4):x + w + 4] = False
                if float(np.abs(full - np.median(full, 0))[:, outside].mean()) < 14:
                    continue
            found.append({"v": vn, "key": key, "box": [round(float(v), 3) for v in bx], "on_share": round(float(on.mean()), 2),
                          "same_content": round(same, 2), "on_idx": [idx[i] for i in np.nonzero(on)[0]],
                          "corner": (bx[2] < 0.25 or bx[0] > 0.75) and (bx[3] < 0.25 or bx[1] > 0.75)})
    # match across videos by box overlap
    groups = []
    for f in sorted(found, key=lambda f: -f["on_share"]):
        b = f["box"]
        g = next((g for g in groups if f["key"] not in g["keys"] and _iou(b, g["box"]) >= 0.25), None)
        if g:
            g["keys"][f["key"]] = f
            g["videos"].setdefault(f["v"], f)
        else:
            groups.append({"box": b, "keys": {f["key"]: f}, "videos": {f["v"]: f}})
    out = []
    for g in groups:
        vs = g["videos"]
        on_by_v = {}
        for f in g["keys"].values():
            on_by_v.setdefault(f["v"], []).extend(f["on_idx"])
        if len(vs) < (min(2, nd) if nv > 1 else 1):
            continue
        same = statistics.median(f["same_content"] for f in vs.values())
        on = statistics.median(f["on_share"] for f in vs.values())
        bug = all(f["corner"] for f in vs.values()) and same >= 0.6 and on >= 0.3
        out.append({"box": g["box"], "zone": zone(g["box"]), "videos": sorted(vs), "on_share": round(on, 2), "same_content": round(same, 2),
                    "bug": bug, "class": "style" if len(vs) >= nd else "occasional", "on": on_by_v, "windows": len(g["keys"]),
                    "label": (f"channel bug / watermark: {zone(g['box'])} (never copy it)" if bug else
                              f"screen-fixed element: {zone(g['box'])} ({'its inside changes: a pill / counter / gauge' if same < 0.6 else 'a fixed frame or label'})")})
    return sorted(out, key=lambda d: (-len(d["videos"]), -d["on_share"]))


def _iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


# ---------------------------------------------------------------- pictures
def put(img, txt, org, scale=0.45, col=(235, 235, 240), th=1):
    for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):      # a thicker outline drifts right (OpenCV's advance grows with thickness)
        cv2.putText(img, txt, (org[0] + dx, org[1] + dy), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), th, cv2.LINE_AA)
    cv2.putText(img, txt, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, th, cv2.LINE_AA)


def montage(rows, out, title, tile=(320, 180)):
    """rows = [(row label, [(frame path, caption, box|None)])] -> one jpg, a row per video"""
    tw, th = tile
    cols = max(1, max(len(r[1]) for r in rows))
    Wd = max(980, 110 + cols * (tw + 8) + 8)
    Hd = 44 + len(rows) * (th + 30) + 6
    im = np.full((Hd, Wd, 3), (24, 18, 16), np.uint8)
    put(im, title[:150], (10, 28), 0.6, (63, 210, 255))
    y = 44
    for lab, items in rows:
        put(im, lab[:12], (8, y + th // 2), 0.6)
        if len(lab) > 12:
            put(im, lab[12:30], (8, y + th // 2 + 20), 0.4, (180, 160, 150))
        x = 110
        for f, cap, box in items:
            t = cv2.imread(f)
            if t is None:
                continue
            s = min(tw / t.shape[1], th / t.shape[0])
            t = cv2.resize(t, (int(t.shape[1] * s), int(t.shape[0] * s)), interpolation=cv2.INTER_AREA)
            ox, oy = x + (tw - t.shape[1]) // 2, y + (th - t.shape[0]) // 2
            im[oy:oy + t.shape[0], ox:ox + t.shape[1]] = t
            if box:
                cv2.rectangle(im, (int(ox + box[0] * t.shape[1]), int(oy + box[1] * t.shape[0])),
                              (int(ox + box[2] * t.shape[1]), int(oy + box[3] * t.shape[0])), PINK, 3)
            put(im, cap[:44], (x + 2, y + th + 18), 0.42, (180, 170, 160))
            x += tw + 8
        y += th + 30
    cv2.imwrite(str(out), im, [cv2.IMWRITE_JPEG_QUALITY, 86])


def palette_png(out, rows):
    """rows = [(label, [(hex, share)])] -> swatch widths = share"""
    Wd, rh = 1100, 54
    im = np.full((20 + len(rows) * (rh + 26), Wd, 3), (24, 18, 16), np.uint8)
    y = 10
    for lab, sw in rows:
        put(im, lab[:120], (10, y + 14), 0.45)
        x, tot = 10, sum(s for _, s in sw) or 1
        for hx, s in sw:
            w = max(26, int((Wd - 20) * s / tot))
            rgb = [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
            cv2.rectangle(im, (x, y + 22), (min(Wd - 10, x + w), y + 22 + rh - 8), rgb[::-1], -1)
            cv2.putText(im, hx, (x + 4, y + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0) if sum(rgb) > 380 else (255, 255, 255), 1, cv2.LINE_AA)
            x += w
        y += rh + 26
    cv2.imwrite(str(out), im)


def contact_sheets(out, tag, frames, every, a, ev, cols=6, rows=6):
    """labelled sheet of a window: a frame every 2 x `every` s, its source time, and the events in its slot
    (C = cut, p = pop-in, d = dim, m = missed by the scene detector)"""
    step = max(1, int(round(3.0 / every)))
    pick = list(range(0, len(frames), step))
    paths = []
    for s in range(0, len(pick), cols * rows):
        part = pick[s:s + cols * rows]
        tiles = []
        for i in part:
            t = i * every
            im = cv2.imread(frames[i])
            im = cv2.resize(im, (320, int(im.shape[0] * 320 / im.shape[1])))
            near = [e for e in ev if t - step * every / 2 <= e["t"] < t + step * every / 2]
            marks = " ".join(("C" if e["kind"] == "cut" else e["kind"][0]) + ("m" if e.get("missed") else "") + f"{e['t']:.1f}" for e in near)
            cv2.rectangle(im, (0, 0), (320, 18), (0, 0, 0), -1)
            put(im, f"{t:5.1f}s (src {mmss(a + t)}) {marks}"[:46], (3, 13), 0.4, (255, 255, 255))
            tiles.append(im)
        h = max(x.shape[0] for x in tiles)
        tiles = [cv2.copyMakeBorder(x, 0, h - x.shape[0], 0, 0, cv2.BORDER_CONSTANT) for x in tiles]
        while len(tiles) % cols:
            tiles.append(np.zeros_like(tiles[0]))
        grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(len(tiles) // cols)])
        p = out / f"{tag}_{s // (cols * rows) + 1:02d}.jpg"
        cv2.imwrite(str(p), grid, [cv2.IMWRITE_JPEG_QUALITY, 84])
        paths.append(p)
    return paths


# ---------------------------------------------------------------- SigLIP
def siglip_probs(paths, cache):
    """-> (E image embeddings, probs over GRAPHIC_P + FOOTAGE_P, drawn prob) or (None, None, None) without torch"""
    try:
        import style_devices
        texts = [p for _, p in GRAPHIC_P] + [p for _, p in FOOTAGE_P] + [p for _, p in DRAWN_P]
        E, lg = style_devices.siglip(paths, texts, cache=str(cache))
    except SystemExit:
        return None, None, None
    except Exception as e:
        print(f"SigLIP unavailable ({str(e)[:80]})")
        return None, None, None
    ngf = len(GRAPHIC_P) + len(FOOTAGE_P)
    a = lg[:, :ngf] - lg[:, :ngf].max(1, keepdims=True)
    pa = np.exp(a)
    pa /= pa.sum(1, keepdims=True)
    b = lg[:, ngf:] - lg[:, ngf:].max(1, keepdims=True)
    pb = np.exp(b)
    pb /= pb.sum(1, keepdims=True)
    drawn = pb[:, [i for i, (lab, _) in enumerate(DRAWN_P) if lab == "drawn"]].sum(1)
    return E, pa, drawn


# ---------------------------------------------------------------- devices
def cat(u):
    """what a non-graphic shot shows. The pixel cue (render_kind: grain = camera, flat fills = 2D vector, clean shading =
    3D render) decides between footage and drawings; SigLIP's guesses only split the footage (archive, screen)"""
    r = u.get("render")
    if r == "clean":
        r = None
    if u.get("foot") == "screen recording" and r != "2d":
        return "screen recording"
    if r == "2d":
        return "illustrated"
    if r == "3d":
        return "3d render"
    if r is None and ((u.get("drawn") is not None and u["drawn"] >= 0.5) or u.get("foot") == "illustrated scene"):
        return "illustrated"
    if u.get("foot") in ARCHIVE or u.get("grey"):
        return "archive"
    return "real footage"


def composition(units):
    tot = sum(u["len"] for u in units)
    if not tot:
        return {}
    out = {}
    for u in units:
        c = cat(u)
        out[c] = out.get(c, 0) + u["len"]
    return {k: round(v / tot, 2) for k, v in sorted(out.items(), key=lambda kv: -kv[1])}


def vids_counted(js, U):
    c = Counter()
    for j in js:
        c[U[j]["v"]] += len(U[j]["frames"])
    return sorted(v for v, n in c.items() if n >= MIN_FRAMES)


def unit_device(js, U, kind):
    """shots -> occurrences per video (neighbouring units of ONE shot are one occurrence); hold = how long it stays,
    ge = cut by a window edge (the real hold is longer)"""
    out = {"kind": kind, "videos": {}, "units": len(js), "frames": sum(len(U[j]["frames"]) for j in js)}
    holds, pos, byv = [], Counter(), {}
    for j in sorted(js, key=lambda j: (U[j]["v"], U[j]["w"], U[j]["a"])):
        byv.setdefault(U[j]["v"], []).append(j)
    for vn, jj in byv.items():
        occ = []
        for j in jj:
            u = U[j]
            o = occ[-1] if occ else None
            if o and o["w"] == u["w"] and o["shot"] == u["shot"] and o["units"][-1] == j - 1:
                o["hold"] = round(u["b"] - o["t"], 1)
                o["ge"] = o["ge"] or u["edge_b"]
                o["units"].append(j)
                o["rep"] = u["rep"]
                continue
            occ.append({"w": u["w"], "t": u["a"], "src": u["src"], "hold": round(u["b"] - u["a"], 1), "ge": bool(u["edge_a"] or u["edge_b"]),
                        "rep": u["rep"], "units": [j], "shot": u["shot"], "entry": u.get("entry")})
        for o in occ:
            holds.append(o["hold"])
            pos[o["w"]] += 1
        out["videos"][vn] = {"occ": occ, "frames": sum(len(U[j]["frames"]) for j in jj)}
    strong = [vn for vn, v in out["videos"].items() if v["frames"] >= MIN_FRAMES]
    out["n_videos"] = len(strong) if strong else (1 if out["videos"] else 0)
    out["once_in"] = sorted(vn for vn in out["videos"] if vn not in strong) if strong else []
    out["occurrences"] = sum(len(v["occ"]) for v in out["videos"].values())
    out["hold_median_s"] = round(statistics.median(holds), 1) if holds else None
    out["hold_ge"] = sum(o["ge"] for v in out["videos"].values() for o in v["occ"])
    out["where"] = dict(pos)
    out["entries"] = dict(Counter(o["entry"] for v in out["videos"].values() for o in v["occ"] if o.get("entry")))
    return out


def text_device(key, byu, U):
    bg, hue, size = key
    byv = {}
    for j, e in sorted(byu.items(), key=lambda kv: (U[kv[0]]["v"], U[kv[0]]["w"], kv[1]["t"])):
        u = U[j]
        byv.setdefault(u["v"], []).append({"w": u["w"], "t": e["t"], "src": e["src"], "hold": round(max(0.5, u["b"] - e["t"]), 1),
                                           "ge": bool(u["edge_b"]), "rep": e["k"], "box": e["box"], "units": [j], "shot": u["shot"],
                                           "lab": e["lab"], "h": e["h"]})
    vids = {vn: {"occ": occ, "frames": len(occ)} for vn, occ in byv.items()}
    occ = [o for v in vids.values() for o in v["occ"]]
    strong = [vn for vn, v in vids.items() if v["frames"] >= 2]
    labs = [o["lab"] for o in occ if o.get("lab")]
    zones = Counter(zone9(o["box"]) for o in occ).most_common()
    z = ", ".join(zz for zz, n in zones[:2] if n * 4 >= len(occ)) or zones[0][0]
    return {"kind": "text", "label": f"text: {size} {hue} letters on a {bg}{'' if bg.endswith('box') else ' background'} ({z})", "videos": vids, "zones": zones,
            "n_videos": len(strong) if strong else 1, "once_in": sorted(vn for vn in vids if vn not in strong) if strong else [],
            "occurrences": len(occ), "frames": len(occ), "units": len(occ), "hold_median_s": round(statistics.median(o["hold"] for o in occ), 1),
            "hold_ge": sum(o["ge"] for o in occ), "where": dict(Counter(o["w"] for o in occ)), "labels": [],
            "size_pct": round(statistics.median(o["h"] for o in occ) * 100, 1),
            "colour": labf_hex(np.median(np.array(labs), 0)) if labs else None, "hue": hue, "bg": bg, "zone": z, "size": size}


def density(uv, span):
    """how often a graphic comes and how long the footage runs between two (units of one window, in order). The footage
    runs include the window's edges, so a window with no graphic reports its whole length (marked >=: cut by the window)"""
    runs, gaps, b2b, last_end, prev_g = 0, [], 0, None, False
    for u in uv:
        if u["graphic"] and not prev_g:
            runs += 1
            if last_end is not None:
                g = u["a"] - last_end
                gaps.append(g)
                if g < 1.5:
                    b2b += 1
        if u["graphic"]:
            last_end = u["b"]
        prev_g = u["graphic"]
    edge = []
    if uv:
        first_g = next((u["a"] for u in uv if u["graphic"]), None)
        edge.append((first_g if first_g is not None else uv[-1]["b"]) - uv[0]["a"])
        if last_end is not None:
            edge.append(uv[-1]["b"] - last_end)
    longest = max(gaps + edge) if gaps + edge else None
    return {"graphic_every_s": round(span / runs, 1) if runs else None, "gap_median_s": round(statistics.median(gaps), 1) if gaps else None,
            "longest_footage_run_s": round(longest, 1) if longest is not None else None,
            "longest_cut_by_window": bool(longest is not None and longest not in gaps), "back_to_back": b2b}


# ---------------------------------------------------------------- main analysis
def run(reap, every=1.5, cluster=0.30, force=False, style_dir=None):
    t0 = time.time()
    reap = Path(reap)
    picks = (_j(reap / "picks.json") or {}).get("picked") or []
    wins = _j(reap / "windows.json") or []
    if not wins:
        sys.exit("no windows.json: run reap_channel.py fetch (or reap_channel.py local) first")
    order = [p["id"] for p in picks] + [w["id"] for w in wins if w["id"] not in [p["id"] for p in picks]]
    meta = {vid: _j(reap / "meta" / f"{vid}.json") or {} for vid in order}
    pinfo = {p["id"]: p for p in picks}
    vids = []
    for vid in order:
        ws = sorted([w for w in wins if w["id"] == vid and (reap / "windows" / w["file"]).exists()], key=lambda w: w["start"])
        if ws and vid not in [v["id"] for v in vids]:
            p = dict(pinfo.get(vid) or {"id": vid})
            p.setdefault("title", meta[vid].get("title") or vid)
            p["duration"] = p.get("duration") or meta[vid].get("duration") or 0
            p["n"] = len(vids) + 1
            p["refs"] = [{"w": f"w{w['k'] + 1}", "file": str(reap / "windows" / w["file"]), "a": float(w["start"]),
                          "b": float(w["start"]) + float(w["len"]), "rel": f"windows/{w['file']}"} for w in ws]
            vids.append(p)
    if not vids:
        sys.exit("no window file found in REAP_DIR/windows")
    res = Path(style_dir) if style_dir else reap / "style"
    res.mkdir(exist_ok=True)
    for f in list(res.glob("dev_*.jpg")) + list((res / "sheets").glob("*.jpg")):
        f.unlink()
    (res / "sheets").mkdir(exist_ok=True)
    nv, nd = len(vids), need(len(vids))
    print(f"{nv} video(s); a STYLE device must come back in >= {nd} of {nv} videos")
    F, U, rhythm, by_pos, winmap = [], [], {}, {}, {}
    for p in vids:
        sh_all, un_all, ncut, npop, span, ndet, nmis, per_w = [], [], 0, 0, 0.0, 0, 0, {}
        ads = ad_spans(reap, p["id"])
        p["ads"] = []
        for x in p["refs"]:
            tag = f"v{p['n']}_{x['w']}"
            winmap[tag] = x["rel"]
            rr = window_pass(Path(x["file"]), res / ".frames" / tag, every, force)
            ev, d = reclassify(Path(x["file"]), rr["events"]), rr["dur"]
            x["dur"] = d
            first_real = x["a"] <= 0.5
            last_real = bool(p.get("duration")) and x["a"] + d >= p["duration"] - 1
            skip = [(max(0.0, a_ - x["a"]), min(d, b_ - x["a"]), w_) for a_, b_, w_ in ads if b_ > x["a"] and a_ < x["a"] + d]
            p["ads"] += [{"w": x["w"], "a": round(a_, 1), "b": round(b_, 1), "src": round(x["a"] + a_, 1), "words": w_} for a_, b_, w_ in skip]
            in_ad = lambda a_, b_, skip=skip: any(min(b_, e_) - max(a_, s_) > 0.5 * max(0.01, b_ - a_) for s_, e_, _ in skip)
            ev = [e for e in ev if not in_ad(e["t"], e["t"] + 0.01)]
            cuts = [(e["t"], e["end"]) for e in ev if e["kind"] == "cut"]
            shots = segments(cuts, d, first_real, last_real)
            units = segments([(e["t"], e["end"]) for e in ev], d, first_real, last_real)
            whole_sh = [s["b"] - s["a"] for s in shots if not s["edge_a"] and not s["edge_b"] and not in_ad(s["a"], s["b"])]
            whole_un = [s["b"] - s["a"] for s in units if not s["edge_a"] and not s["edge_b"] and not in_ad(s["a"], s["b"])]
            nmiss = sum(bool(e.get("missed")) for e in ev)
            d_eff = max(1.0, d - sum(e_ - s_ for s_, e_, _ in skip))
            per_w[x["w"]] = dict(stats(whole_sh, len(cuts), d_eff, len(ev) - len(cuts), whole_un), detections=len(rr["cuts"]), missed=nmiss)
            by_pos.setdefault(x["w"], []).append(per_w[x["w"]])
            sh_all += whole_sh
            un_all += whole_un
            ncut += len(cuts)
            npop += len(ev) - len(cuts)
            span += d_eff
            ndet += len(rr["cuts"])
            nmis += nmiss
            contact_sheets(res / "sheets", tag, rr["frames"], every, x["a"], ev)

            def shot_of(t, shots=shots, x=x, p=p):
                k = next((k for k, s in enumerate(shots) if s["a"] <= t < s["b"]), None)
                return None if k is None else f"{p['n']}/{x['w']}/{k}"
            base = len(U)
            th = rr["thumbs"]
            for s in units:
                i = min(len(th) - 1, int((s["a"] + s["b"]) / 2 * THUMB_FPS)) if len(th) else -1
                blank = bool(i >= 0 and (np.abs(th[i].astype(float) - np.median(th[i])) > 24).mean() <= 0.06)
                U.append(dict(s, v=p["n"], w=x["w"], src=round(x["a"] + s["a"], 1), shot=shot_of(s["a"]), frames=[],
                              len=round(s["b"] - s["a"], 2), blank=blank, ad=in_ad(s["a"], s["b"])))
            for j in range(base, len(U) - 1):
                u, nx = U[j], U[j + 1]
                if u["blank"] and not nx["blank"] and u["len"] <= 4 and nx["a"] - u["b"] < 0.6:
                    u["entry_of"] = j + 1
                    nx["entry"] = "builds from a near-empty page, text first"
            for i, f in enumerate(rr["frames"]):
                t = round(i * every, 2)
                uj = next((base + k for k, s in enumerate(units) if s["a"] <= t < s["b"]), None)
                F.append({"v": p["n"], "w": x["w"], "i": i, "t": t, "src": round(x["a"] + t, 1), "f": f, "a": x["a"], "u": uj, "shot": shot_of(t)})
                if uj is not None:
                    U[uj]["frames"].append(len(F) - 1)
        rhythm[p["n"]] = {"all": dict(stats(sh_all, ncut, span, npop, un_all), detections=ndet, missed=nmis, span_eff=round(span, 1)), "windows": per_w,
                          "shots_whole": sh_all, "units_whole": un_all}
        a_ = rhythm[p["n"]]["all"]
        print(f"v{p['n']}: new scene every {a_.get('median')} s ({a_['cuts']} cuts), something new every {a_.get('unit_median')} s "
              f"({a_['pops']} pop-ins / dims); {ndet} raw detections")
    print(f"rhythm + sheets: {time.time() - t0:.0f} s")
    # ---- pixel features per frame
    grays, labs = [], []
    for r in F:
        bgr = cv2.imread(r["f"])
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        grays.append(g)
        H, W = g.shape
        bh, bw = H // 12, W // 16
        blk = g[:bh * 12, :bw * 16].reshape(12, bh, 16, bw).std(axis=(1, 3))
        r["flat"] = round(float((blk < 3.0).mean()), 3)
        r["edge"] = round(float((cv2.Canny(g, 80, 200) > 0).mean()), 4)
        r["luma"] = round(float(g.mean()), 1)
        r["luma_med"] = float(np.median(g))
        r["black"] = bool(g.mean() < 18 and np.percentile(g, 98) < 45)
        sm = cv2.resize(bgr, (48, max(1, int(round(H * 48 / W)))), interpolation=cv2.INTER_AREA)
        px = cv2.cvtColor(sm, cv2.COLOR_BGR2LAB).reshape(-1, 3)
        labs.append(px)
        lf = labf(px)
        r["L"], r["chroma"], r["warm"], r["contrast"] = float(lf[:, 0].mean()), float(np.hypot(lf[:, 1], lf[:, 2]).mean()), float(lf[:, 2].mean()), float(lf[:, 0].std())
        r["mid"] = round(float(((lf[:, 0] >= 15) & (lf[:, 0] <= 85)).mean()), 3)
        r["text_black"] = (r["luma"] < 26 and r["luma_med"] < 12 and r["flat"] >= 0.6 and r["edge"] >= 0.004 and not r["black"])
        r["print"] = (not r["black"]) and framed_print(bgr)
    print(f"pixel features: {time.time() - t0:.0f} s")
    # ---- SigLIP
    E, PR, DR = siglip_probs([r["f"] for r in F], res / ".frames" / "siglip.npz")
    have_model = E is not None
    ng = len(GRAPHIC_P)
    glabs = list(dict.fromkeys(lab for lab, _ in GRAPHIC_P))
    gsum = np.zeros((ng, len(glabs)))
    for i, (lab, _) in enumerate(GRAPHIC_P):
        gsum[i, glabs.index(lab)] = 1
    flabs = list(dict.fromkeys(lab for lab, _ in FOOTAGE_P))
    fsum = np.zeros((len(FOOTAGE_P), len(flabs)))
    for i, (lab, _) in enumerate(FOOTAGE_P):
        fsum[i, flabs.index(lab)] = 1
    tb = glabs.index("text on black")
    for k, r in enumerate(F):
        r["p_graphic"] = round(float(PR[k, :ng].sum()), 3) if have_model else 0.0
    UE = {}
    for j, u in enumerate(U):
        ks = u["frames"]
        u["ok"] = bool(ks) and not u.get("ad")
        if not ks or u.get("ad"):
            continue
        u["black"] = all(F[k]["black"] for k in ks)
        late = [k for k in ks if F[k]["t"] <= u["b"] - 0.3] or ks
        last2 = late[-2:]
        u["rep"] = late[-1]
        u["p_graphic"] = round(statistics.mean(F[k]["p_graphic"] for k in ks), 3)
        u["flat"] = round(statistics.mean(F[k]["flat"] for k in ks), 3)
        u["edge"] = round(statistics.mean(F[k]["edge"] for k in ks), 4)
        if have_model:
            gp = PR[last2, :ng].sum(0) @ gsum
            if statistics.mean(F[k]["luma"] for k in last2) > 110 or statistics.mean(F[k]["luma_med"] for k in last2) >= 20:
                gp[tb] = -1                       # SigLIP mixes up the polarity (a white card) and calls a dark-grey UI black
            u["gp"] = gp
            u["label"] = glabs[int(gp.argmax())]
            u["foot"] = flabs[int((PR[ks, ng:].mean(0) @ fsum).argmax())]
            u["drawn"] = round(float(DR[ks].mean()), 3)
            e = E[ks].mean(0)
            UE[j] = e / (np.linalg.norm(e) or 1)
        else:
            u["label"], u["foot"], u["drawn"] = "graphic", "footage", None
        texty = u["edge"] >= 0.025
        u["graphic"] = (not u["black"]) and (u["p_graphic"] >= 0.55 or (u["flat"] >= 0.45 and texty and u["p_graphic"] >= 0.2)
                                             or (u["flat"] >= 0.7 and texty))
        if sum(F[k]["text_black"] for k in ks) * 2 > len(ks):
            u["graphic"] = True
            u["label"] = "text on black"
        if sum(F[k]["print"] for k in ks) * 2 > len(ks):
            u["graphic"] = True                   # a photo print laid on a ground is a device, not the base layer
            u["label"] = "framed photos"
            u["print"] = True
        photo = [F[k] for k in ks if F[k]["flat"] < 0.5 and F[k]["mid"] > 0.4]
        u["grey"] = bool(photo) and sum(r["chroma"] < 6 for r in photo) * 2 > len(photo)
        f0 = F[ks[0]]
        if len(ks) >= 2 and f0["flat"] >= 0.85 and min(F[k]["flat"] for k in ks[1:]) <= f0["flat"] - 0.2:
            u["entry"] = u.get("entry") or "builds from a near-empty page"
    print(f"SigLIP + shots: {time.time() - t0:.0f} s")
    for u in U:                                       # units with no sampled frame (shorter than `every`) inherit nothing
        u.setdefault("graphic", False)
        u.setdefault("black", False)
    # ---- how the pictures were made: camera footage, flat 2D vector, or a clean 3D render (render_kind, full-size frames)
    wfile = {(p["n"], x["w"]): x["file"] for p in vids for x in p["refs"]}
    caps = {}
    for u in U:
        if not u["ok"] or u["black"]:
            continue
        key = (u["v"], u["w"])
        if key not in caps:
            caps[key] = cv2.VideoCapture(wfile[key])
        cp = caps[key]
        fps_w = cp.get(cv2.CAP_PROP_FPS) or 30.0
        cp.set(cv2.CAP_PROP_POS_FRAMES, int(F[u["rep"]]["t"] * fps_w))
        okr, fr = cp.read()
        u["render_feats"] = render_feats(fr) if okr else None
        u["render"] = render_kind(u["render_feats"]) if okr else None
    for cp in caps.values():
        cp.release()
    # a channel draws in 2D OR renders in 3D: the minority is noise (a dark deep-sea gradient reads "3D", a flat-shaded
    # 3D wall reads "2D"). The whole channel first, then each video when the channel is mixed
    ua = [u for u in U if u.get("render") in ("2d", "3d")]
    c2a = sum(u["render"] == "2d" for u in ua) / max(1, len(ua))
    for p in vids:
        uv = [u for u in ua if u["v"] == p["n"]]
        c2 = c2a if (c2a >= 0.55 or c2a <= 0.45) else (sum(u["render"] == "2d" for u in uv) / max(1, len(uv)))
        if c2 >= 0.55 or c2 <= 0.45:
            for u in uv:
                u["render_raw"], u["render"] = u["render"], ("2d" if c2 >= 0.55 else "3d")
    rk0 = Counter(u.get("render") for u in U if u.get("render"))
    if rk0["real"] >= 0.5 * max(1, sum(rk0.values())):
        # a footage channel: its clean, grain-free shots are graphics and composites (a print on a smoke ground), not
        # 3D renders - SigLIP's labels decide those
        for u in U:
            if u.get("render") in ("3d", "2d"):
                u.setdefault("render_raw", u["render"])
                u["render"] = "clean"
    for u in U:
        if u.get("label") == "3d render" and u.get("render") in ("2d", "real", "clean") and u.get("gp") is not None:
            gp = u["gp"].copy()                       # SigLIP calls flat vector art "a 3d render": take its next guess
            gp[glabs.index("3d render")] = -1
            u["label"] = glabs[int(gp.argmax())]
        u.pop("gp", None)
    OK = [u for u in U if u["ok"] and not u["black"]]
    comp = composition([u for u in OK if not u["graphic"]])
    ill = comp.get("illustrated", 0)
    r3d = comp.get("3d render", 0)
    rk = Counter(u.get("render") for u in OK if u.get("render"))
    render_mix = {k: round(v / max(1, sum(rk.values())), 2) for k, v in rk.most_common()}
    # ---- text that appears inside a shot
    TX = []
    for k in range(1, len(F)):
        r0, r1 = F[k - 1], F[k]
        if (r0["v"], r0["w"]) != (r1["v"], r1["w"]) or not r1["shot"] or r0["shot"] != r1["shot"] or r0["black"] or r1["black"] or r1["u"] is None or U[r1["u"]].get("ad"):
            continue
        for e in text_in(grays[k - 1], grays[k], lambda f=r1["f"]: cv2.imread(f)):
            TX.append(dict(e, k=k, u=r1["u"], v=r1["v"], w=r1["w"], t=r1["t"], src=r1["src"], zone9=zone9(e["box"])))
    for vn in rhythm:
        n_tx = len({(e["u"], round(e["t"], 1)) for e in TX if e["v"] == vn})
        rhythm[vn]["all"]["text_in_per_min"] = round(n_tx / max(1.0, rhythm[vn]["all"]["span_eff"]) * 60, 1)
    for e in TX:
        u = U[e["u"]]
        if u.get("entry") and e["t"] - u["a"] <= 2 * every:
            u["entry"] = "builds from a near-empty page, text first"
    # ---- static overlays over footage (not on drawn scenes: clouds and waves read as text there)
    skip_ov = ill > 0.6
    for k, r in enumerate(F):
        r["boxes"] = []
        u = U[r["u"]] if r["u"] is not None else None
        if skip_ov or not u or not u["ok"] or u["graphic"] or u["black"] or cat(u) in ("illustrated", "3d render"):
            continue
        gp = grays[k - 1] if k and F[k - 1]["v"] == r["v"] and F[k - 1]["w"] == r["w"] else None
        gn = grays[k + 1] if k + 1 < len(F) and F[k + 1]["v"] == r["v"] and F[k + 1]["w"] == r["w"] else None
        r["boxes"] = overlay_boxes(grays[k], gp, gn)
    # ---- a persistent caption band (always-on subtitles), read on 960 px frames every 3 s
    cframes = []
    for p in vids:
        for x in p["refs"]:
            cp = cv2.VideoCapture(x["file"])
            fps_w = cp.get(cv2.CAP_PROP_FPS) or 30.0
            for r in F:
                if r["v"] == p["n"] and r["w"] == x["w"] and r["i"] % 2 == 0 and not r["black"]:
                    cp.set(cv2.CAP_PROP_POS_FRAMES, int(r["t"] * fps_w))
                    okr, fr = cp.read()
                    if okr:
                        cframes.append((p["n"], cv2.resize(fr, (960, int(fr.shape[0] * 960 / fr.shape[1])), interpolation=cv2.INTER_AREA), r))
            cp.release()
    cap_band = caption_band([(vn, im) for vn, im, _ in cframes], nd, nv)
    if cap_band:
        ex = [(vn, im) for vn, im, _ in cframes if vn in cap_band["videos"]]
        rows = []
        for vn in cap_band["videos"]:
            ims = [im for v_, im in ex if v_ == vn and cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).mean() >= 25]
            pick = ims[::max(1, len(ims) // 4)][:4]
            paths = []
            for i, im in enumerate(pick):
                pth = res / ".frames" / f"cap_v{vn}_{i}.jpg"
                cv2.imwrite(str(pth), im)
                paths.append((str(pth), f"v{vn} caption band", (0.15, cap_band["y_centre"] - 0.04, 0.85, cap_band["y_centre"] + 0.04)))
            rows.append((f"v{vn}", paths))
        montage(rows, res / "captions.jpg", f"caption band at y {cap_band['y_centre']} on " +
                ", ".join(f"v{vn} {int(s * 100)} %" for vn, s in cap_band["share_of_frames"].items()) + " of the frames")
    del cframes
    # ---- screen-fixed elements: a bug, a pill, a gauge - edges that stay at one place of the screen across shots
    gby, gref = {}, {}
    for u in OK:
        gby.setdefault((u["v"], u["w"]), []).append(grays[u["rep"]])
        gref.setdefault((u["v"], u["w"]), []).append(u)
    screen_fixed = fixed_elements(gby, nd, nv, cap_band["y_centre"] if cap_band else None)
    for i, sfx in enumerate([s for s in screen_fixed if s["class"] == "style" or s.get("bug") or (s.get("windows") or 0) >= 3], 1):
        rows = []
        for vn in sfx["videos"]:
            # the shots where it is on, spread over the video (indices are per window: map them back)
            us = [gref[k][j] for k in sorted(gref) if k[0] == vn for j in sorted(set(sfx["on"].get(vn, [])) & set(range(len(gref[k]))))]
            us = us[::max(1, len(us) // 4)][:4]
            rows.append((f"v{vn}", [(F[u["rep"]]["f"], f"v{vn} {u['w']} src {mmss(u['src'])}", sfx["box"]) for u in us]))
        sfx["montage"] = f"fixed_{i}.jpg"
        montage(rows, res / sfx["montage"], f"{sfx['label']} - in {len(sfx['videos'])}/{nv} videos, on ~{int(sfx['on_share'] * 100)} % of the shots")
    print(f"text + overlays + captions + screen-fixed: {time.time() - t0:.0f} s")
    # ---- graphic devices: looks across ALL labels; STYLE = one look in >= need videos
    G = [j for j, u in enumerate(U) if u["ok"] and u["graphic"] and not u["black"] and not u.get("entry_of")]
    gfr = sum(len(U[j]["frames"]) for j in G) or 1
    if UE and len(G) > 1:
        import style_devices
        # looks are grouped INSIDE each label: a framed print, an archive film still and a text card on the same dark
        # ground sit close in the embedding, but they are three devices
        cl, c0 = [0] * len(G), 0
        for lab_ in sorted({U[j]["label"] for j in G}):
            idx = [i for i, j in enumerate(G) if U[j]["label"] == lab_]
            groups = style_devices.avg_linkage(np.stack([UE[G[i]] for i in idx]).astype("float64"), cluster) if len(idx) > 1 else [[0]]
            for m in groups:
                c0 += 1
                for ii in m:
                    cl[idx[ii]] = c0
    else:
        names = sorted({U[j]["label"] for j in G})
        cl = [names.index(U[j]["label"]) + 1 for j in G]
    for j, c in zip(G, cl):
        U[j]["look"] = int(c)
    lab_fr, lab_looks = Counter(), {}
    for j in G:
        lab_fr[U[j]["label"]] += len(U[j]["frames"])
        lab_looks.setdefault(U[j]["label"], set()).add(U[j]["look"])
    # (looks are now clustered inside each label, so a device with many variants - a sunburst card per animal - has many
    # looks too: the share-of-graphics rule only applies to labels that name a scene, not a card layout)
    base_labels = {lab for lab, nfr in lab_fr.items() if nfr > BASE_SHARE * gfr and len(lab_looks[lab]) > BASE_LOOKS and lab in SCENE_LABELS}
    okfr = sum(len(u["frames"]) for u in OK) or 1
    # a "device" on screen most of the time is the channel's everyday picture (a drawn / rendered scene the model calls a
    # card): the base layer, never a template
    base_labels |= {lab for lab, nfr in lab_fr.items() if nfr >= BASE_TIME * okfr and lab != "framed photos"}
    if ill + r3d > 0.6:                   # drawn / rendered channel: a scene-like label on a quarter of the frames is the
        base_labels |= {lab for lab, nfr in lab_fr.items()        # everyday picture (a 2D character in a 3D set)
                        if nfr >= 0.25 * okfr and lab in SCENE_LABELS}
    devices, used = [], set()
    if nv > 1 and have_model:
        for c in sorted({U[j]["look"] for j in G}):
            js = [j for j in G if U[j]["look"] == c]
            d = unit_device(js, U, "graphic")
            if d["n_videos"] < nd:
                continue
            lc = Counter()
            for j in js:
                lc[U[j]["label"]] += len(U[j]["frames"])
            d["label"], d["labels"] = lc.most_common(1)[0][0], lc.most_common(3)
            d["looks"] = [{"look": int(c), "frames": d["frames"], "videos": vids_counted(js, U)}]
            d["same_look_videos"] = d["n_videos"]
            d["class"] = "base layer" if d["label"] in base_labels else "style"
            devices.append(d)
            used |= set(js)
    rest = {}
    for j in G:
        if j not in used:
            rest.setdefault(U[j]["label"], []).append(j)
    for lab, js in rest.items():
        d = unit_device(js, U, "graphic")
        d["label"], d["labels"] = lab, [(lab, d["frames"])]
        lk = {}
        for j in js:
            lk.setdefault(U[j]["look"], []).append(j)
        d["looks"] = sorted(({"look": int(c), "frames": sum(len(U[j]["frames"]) for j in jj), "videos": vids_counted(jj, U)} for c, jj in lk.items()),
                            key=lambda x: (-len(x["videos"]), -x["frames"]))
        d["same_look_videos"] = max((len(x["videos"]) for x in d["looks"]), default=0)
        d["class"] = ("base layer" if lab in base_labels else "single" if nv == 1 else "label only" if d["n_videos"] >= nd
                      else "occasional" if d["n_videos"] >= 2 else "one-off")
        devices.append(d)
    # ---- the channel's intro / logo sting: a look seen only in the first seconds of each video
    intro_units = set()
    for d in devices:
        occ = [o for v in d["videos"].values() for o in v["occ"]]
        if occ and all(o["w"] == "w1" and o["src"] < INTRO_S for o in occ):
            d["class"], d["intro"] = "channel intro", True
            intro_units |= {j for o in occ for j in o["units"]}
    TX = [e for e in TX if e["u"] not in intro_units]
    if cap_band:                          # lines inside the caption band are the captions, not a text device of their own
        yb = cap_band["y_centre"]
        TX = [e for e in TX if not (abs((e["box"][1] + e["box"][3]) / 2 - yb) < 0.05 and abs((e["box"][0] + e["box"][2]) / 2 - 0.5) < 0.25)]
    # ---- text devices: the same letters (colour, size, background) in several videos, whatever the words
    area = lambda b: max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    kept = {}
    for e in sorted(TX, key=lambda e: -(e.get("ink") or 0.1) * area(e["box"])):
        b = e["box"]
        if any(max(0, min(b[2], o[2]) - max(b[0], o[0])) * max(0, min(b[3], o[3]) - max(b[1], o[1])) >= 0.5 * min(area(b), area(o))
               for o in kept.get(e["u"], [])):
            continue
        kept.setdefault(e["u"], []).append(b)
        e["kept"] = True
    tcl = {}
    for e in TX:
        if e.pop("kept", False):
            tcl.setdefault((e["bg"], e["hue"], tsize(e["h"])), {}).setdefault(e["u"], e)
    for key, byu in tcl.items():
        perv = Counter(U[j]["v"] for j in byu)
        nvid = sum(1 for c in perv.values() if c >= 2)
        cls = ("style" if nvid >= nd else ("occasional" if nvid >= 2 else None)) if nv > 1 else ("single" if len(byu) >= 3 else None)
        if cls:
            d = text_device(key, byu, U)
            d["class"] = cls
            devices.append(d)
    # ---- overlay zones over footage, one device per zone; the channel bug is flagged
    zones = {}
    for k, r in enumerate(F):
        for b in r["boxes"]:
            zones.setdefault(zone(b), []).append((k, b))
    zdev = []
    nonG = sum(1 for r in F if r["u"] is not None and U[r["u"]]["ok"] and not U[r["u"]]["graphic"])
    for z, hits in sorted(zones.items(), key=lambda kv: -len(kv[1])):
        per = Counter(F[k]["v"] for k, _ in hits)
        hits = [(k, b) for k, b in hits if per[F[k]["v"]] >= 2]
        if len(hits) < 2:
            continue
        fset = {k for k, _ in hits}
        twin = next((o for o in zdev if len(fset & o["fset"]) >= 0.7 * min(len(fset), len(o["fset"]))), None)
        if twin:
            twin["label"] += f" + {z}"
            twin["fset"] |= fset
            twin["hits"] += hits
            continue
        zdev.append({"label": f"overlay: {z}", "zone": z, "fset": fset, "hits": hits})
    for zd in zdev:
        hitu = {}
        for k, b in zd["hits"]:
            hitu.setdefault(F[k]["u"], (k, b))
        d = unit_device(sorted(hitu), U, "overlay")
        for v in d["videos"].values():
            for o in v["occ"]:
                k, b = next((hitu[j] for j in o["units"] if j in hitu), (o["rep"], None))
                o["rep"], o["box"] = k, b
        per = Counter(F[k]["v"] for k in zd["fset"])
        strong = [vn for vn, c in per.items() if c >= 2]
        d["n_videos"], d["frames"] = len(strong) or 1, len(zd["fset"])
        d["label"], d["labels"] = zd["label"], []
        small = [b for _, b in zd["hits"] if (b[2] - b[0]) < 0.16 and (b[3] - b[1]) < 0.12]
        d["bug"] = bool((("top" in zd["zone"] or "bottom" in zd["zone"]) and ("left" in zd["zone"] or "right" in zd["zone"])
                         and len(small) >= 0.7 * len(zd["hits"]) and len(zd["fset"]) / max(1, nonG) > 0.3))
        if d["bug"]:
            d["label"] = f"channel bug / watermark: {zd['zone']} (never copy it)"
        d["class"] = ("single" if nv == 1 else "style" if d["n_videos"] >= nd else "occasional" if d["n_videos"] >= 2 else "one-off")
        devices.append(d)
    rank = {"style": 0, "single": 0, "label only": 1, "occasional": 2, "one-off": 3, "base layer": 4, "channel intro": 5}
    kr = {"text": 0, "graphic": 1, "overlay": 2}
    devices.sort(key=lambda d: (rank[d["class"]], kr[d["kind"]], -d["n_videos"], -d["occurrences"]))
    k = 0
    for d in devices:
        if d["class"] == "one-off" and d["frames"] < 2:
            continue
        k += 1
        d["k"] = k
        rows = []
        for vn in sorted(d["videos"]):
            occ = sorted(d["videos"][vn]["occ"], key=lambda o: -o["hold"])
            bylook = {}
            for o in occ:
                bylook.setdefault(U[o["units"][0]].get("look", 0), []).append(o)
            pick, queues = [], list(bylook.values())
            while len(pick) < 4 and any(queues):
                for q in queues:
                    if q and len(pick) < 4:
                        pick.append(q.pop(0))
            pick.sort(key=lambda o: (o["w"], o["t"]))
            items = [(F[o["rep"]]["f"], f"{o['w']} {mmss(o['t'])} src {mmss(o['src'])} {'>=' if o['ge'] else ''}{o['hold']:.0f}s", o.get("box"))
                     for o in pick]
            rows.append((f"v{vn}" + (" 1 frame" if vn in (d.get("once_in") or []) else ""), items))
        d["montage"] = f"dev_{k}.jpg"
        montage(rows, res / d["montage"], f"device {k}: {d['label']} - {d['class'].upper()} - in {d['n_videos']}/{nv} videos, {d['occurrences']} times")
    print(f"devices + montages: {time.time() - t0:.0f} s")
    # ---- palette, grade
    import look_grade
    pal = {"videos": {}, "graphics": {}, "card_bg": {}, "accents": [], "shared": []}
    rows_png, look_rows = [], []
    for p in vids:
        vn = p["n"]
        ks = [k for u in OK if u["v"] == vn and not u["graphic"] for k in u["frames"] if not F[k]["black"]]
        px = np.concatenate([labs[k] for k in ks]) if ks else np.zeros((0, 3))
        fr = [F[k] for k in ks]
        photo = [r for r in fr if r["flat"] < 0.5 and r["mid"] > 0.4]
        g = {"L": round(statistics.mean(r["L"] for r in fr), 1) if fr else None,
             "chroma": round(statistics.mean(r["chroma"] for r in fr), 1) if fr else None,
             "warm": round(statistics.mean(r["warm"] for r in fr), 1) if fr else None,
             "contrast": round(statistics.mean(r["contrast"] for r in fr), 1) if fr else None,
             "greyscale": round(sum(r["chroma"] < 6 for r in photo) / len(photo), 2) if photo else 0.0, "photo_frames": len(photo),
             "black_frames": sum(1 for r in F if r["v"] == vn and r["black"])}
        rgbs = [cv2.cvtColor(cv2.resize(cv2.imread(F[k]["f"]), (320, 180)), cv2.COLOR_BGR2RGB) for k in ks[::max(1, len(ks) // 120)]]
        lk = look_grade.measure(np.stack(rgbs)) if rgbs else {}
        g["look"] = {kk: lk.get(kk) for kk in ("p05", "p50", "p95", "contrast", "haze", "sat", "warm", "shadow_tint", "mids", "highlight_tint",
                                               "practical", "vignette", "sharp", "shallow_share", "grade_hint")}
        if rgbs:
            look_rows.append((f"v{vn} footage: {(p.get('title') or '')[:50]}", lk, np.stack(rgbs)))
        pal["videos"][vn] = {"colours": [(labf_hex(labf(np.array([c]))[0]), round(s, 3)) for c, s in kmeans_lab(px, 6)], "grade": g}
        rows_png.append((f"v{vn} footage: {(p.get('title') or '')[:60]}", pal["videos"][vn]["colours"] or [("#333333", 1)]))
        gu = [j for j in G if U[j]["v"] == vn]
        gpx = np.concatenate([labs[U[j]["rep"]] for j in gu]) if gu else np.zeros((0, 3))
        pal["graphics"][vn] = [(labf_hex(labf(np.array([c]))[0]), round(s, 3)) for c, s in kmeans_lab(gpx, 6)]
        if pal["graphics"][vn]:
            rows_png.append((f"v{vn} graphics ({len(gu)} shots)", pal["graphics"][vn]))
        meds = []
        for j in gu:
            lf = labf(labs[U[j]["rep"]])
            m = lf[:, 0] > 92
            if m.mean() >= 0.15:
                meds.append(np.median(lf[m], 0))
        if meds:
            bgc = np.median(np.array(meds), 0)
            pal["card_bg"][vn] = {"hex": labf_hex(bgc), "lab": [round(float(v), 1) for v in bgc], "name": light_name(bgc), "shots": len(meds), "of": len(gu)}
    if look_rows:
        look_grade.sheet(look_rows, res / "look.jpg")
    if pal["card_bg"]:
        rows_png.append(("card / page background per video", [(b["hex"], 1) for b in pal["card_bg"].values()]))
        cb = list(pal["card_bg"].values())
        pal["card_bg_differs"] = max((de(a["lab"], b["lab"]) for a in cb for b in cb), default=0) > 3
    acc, tot_v = {}, Counter()

    def _acc(tag, hue, vn):
        return acc.setdefault((tag, hue), {}).setdefault(vn, {"units": set(), "area": 0, "lab": [], "times": []})
    for j in G:
        u = U[j]
        k = u["rep"]
        bgr = cv2.imread(F[k]["f"])
        small = cv2.resize(bgr, (192, max(1, int(round(bgr.shape[0] * 192 / bgr.shape[1])))), interpolation=cv2.INTER_AREA)
        lf = labf(cv2.cvtColor(small, cv2.COLOR_BGR2LAB))
        tot_v[u["v"]] += len(lf)
        C = np.hypot(lf[:, 1], lf[:, 2])
        sat = C > 30
        if sat.any():
            hh = (np.degrees(np.arctan2(lf[sat, 2], lf[sat, 1])) + 360) % 360
            nm = np.array([hue_name(v) for v in hh])
            for hue in set(nm):
                sel = nm == hue
                a = _acc("fill", hue, u["v"])
                a["area"] += int(sel.sum())
                if sel.sum() / len(lf) >= 0.003:
                    a["units"].add(j)
                    a["lab"].append(np.median(lf[sat][sel], 0))
                    a["times"].append((u["w"], u["src"]))
        for box in static_text_boxes(grays[k])[:14]:
            det = {}
            col, bg, hue, n = ink(bgr, grays[k], box, detail=det)
            if hue and hue not in ("white", "black") and n >= 12:
                a = _acc("text", hue, u["v"])
                if j not in a["units"]:
                    a["units"].add(j)
                    a["lab"].append(col)
                    a["times"].append((u["w"], u["src"]))
            if det.get("box_lab") and math.hypot(det["box_lab"][1], det["box_lab"][2]) > 22:
                bl_ = det["box_lab"]          # the colour of a filled box behind words (a red title box): a theme accent
                a = _acc("box", hue_name((math.degrees(math.atan2(bl_[2], bl_[1])) + 360) % 360), u["v"])
                if j not in a["units"]:
                    a["units"].add(j)
                    a["lab"].append(bl_)
                    a["times"].append((u["w"], u["src"]))
    for e in TX:
        if e["hue"] not in ("white", "black") and e.get("lab"):
            a = _acc("text", e["hue"], e["v"])
            if e["u"] not in a["units"]:
                a["units"].add(e["u"])
                a["lab"].append(e["lab"])
                a["times"].append((e["w"], e["src"]))
    for (tag, hue), pv in acc.items():
        pres = {vn: a for vn, a in pv.items() if len(a["units"]) >= 2 and (tag in ("text", "box") or a["area"] / max(1, tot_v[vn]) >= 0.003)}
        if len(pres) < (nd if nv > 1 else 1) or sum(len(a["units"]) for a in pres.values()) < 3:
            continue
        times = [(vn, a["times"][0][0], a["times"][0][1]) for vn, a in sorted(pres.items(), key=lambda kv: -len(kv[1]["units"]))[:2]]
        allc = [c for a in pres.values() for c in a["lab"]]
        pal["accents"].append({"hue": hue, "tag": f"{tag} accent", "hex": labf_hex(np.median(np.array(allc), 0)) if allc else None,
                               "per_video": {vn: labf_hex(np.median(np.array(a["lab"]), 0)) for vn, a in sorted(pres.items()) if a["lab"]},
                               "videos": sorted(pres), "shots": sum(len(a["units"]) for a in pres.values()), "times": times})
    pal["accents"].sort(key=lambda a: (a["tag"] not in ("text accent", "box accent"), -len(a["videos"]), -a["shots"]))
    if pal["accents"]:
        rows_png.append(("accents (once per shot, in enough videos): " + ", ".join(f"{a['hue']} {a['tag']}" for a in pal["accents"][:5]),
                         [(a["hex"], a["shots"]) for a in pal["accents"] if a["hex"]]))
    entries = []
    for vn in sorted(pal["videos"]):
        for srcn, cols in (("footage", pal["videos"][vn]["colours"]), ("graphics", pal["graphics"].get(vn) or [])):
            for hx, s in cols:
                if s >= 0.05:
                    rgbv = np.array([[[int(hx[i:i + 2], 16) for i in (5, 3, 1)]]], "uint8")
                    entries.append((vn, labf(cv2.cvtColor(rgbv, cv2.COLOR_BGR2LAB))[0], hx, s, srcn))
    groups = []
    for vn, lab, hx, s, srcn in sorted(entries, key=lambda e: -e[3]):
        gq = next((gq for gq in groups if de(gq["lab"], lab) < 8 and vn not in gq["per"]), None)
        if gq:
            gq["per"][vn] = (hx, round(s, 2), srcn)
        else:
            groups.append({"lab": lab, "hex": hx, "per": {vn: (hx, round(s, 2), srcn)}})
    pal["shared"] = [{"hex": gq["hex"], "per_video": gq["per"], "videos": len(gq["per"])} for gq in groups if len(gq["per"]) >= max(2, nd)]
    if pal["shared"]:
        rows_png.append(("colours shared by the videos (>= 5 % of a video's frames)", [(x["hex"], x["videos"]) for x in pal["shared"]]))
    palette_png(res / "palette.png", rows_png)
    # ---- structure, warnings
    struct = {}
    for p in vids:
        uv = [u for u in U if u["v"] == p["n"] and u["ok"]]
        pos = {}
        for w in sorted({u["w"] for u in uv}):
            uw = [u for u in uv if u["w"] == w]
            tl = sum(u["len"] for u in uw) or 1
            ngf = [F[k] for u in uw if not u["graphic"] for k in u["frames"]]
            pos[w] = {"graphic_share": round(sum(u["len"] for u in uw if u["graphic"]) / tl, 2),
                      "overlay_share": round(sum(bool(r["boxes"]) for r in ngf) / len(ngf), 2) if ngf else 0.0,
                      "black_share": round(sum(u["len"] for u in uw if u["black"]) / tl, 2), **density(uw, tl)}
        first_g = next((u for u in uv if u["graphic"] and not u["black"] and F[u["frames"][0]]["a"] <= 0.5), None)
        chm = (meta.get(p["id"]) or {}).get("chapters") or []
        clen = [b["start_time"] - a["start_time"] for a, b in zip(chm, chm[1:])]
        lastx = p["refs"][-1]
        dur_p = p.get("duration") or 0
        ending = bool(dur_p and lastx["a"] + lastx.get("dur", 0) >= 0.85 * dur_p)
        tail = [u for u in uv if u["w"] == lastx["w"]][-4:] if ending else []
        struct[p["n"]] = {"duration": dur_p, "positions": pos,
                          "first_graphic": {"t": first_g["src"], "label": first_g["label"]} if first_g else None,
                          "chapters": len(chm), "chapter_median_s": round(statistics.median(clen)) if clen else None,
                          "chapter_titles": [c.get("title") for c in chm][:14],
                          "ends_on": (Counter([u["label"] if u["graphic"] else ("black" if u["black"] else u.get("foot")) for u in tail]).most_common(1)[0][0]
                                      if tail else None),
                          "ending_fetched": ending,
                          "base_layer": composition([u for u in uv if not u["graphic"] and not u["black"]])}
    warns = []
    screen = sum(u["len"] for u in OK if u.get("foot") == "screen recording" or (u["graphic"] and u.get("label") == "screenshot"))
    tot_ok = sum(u["len"] for u in OK) or 1
    for p in vids:
        sv = sum(u["len"] for u in OK if u["v"] == p["n"] and (u.get("foot") == "screen recording" or (u["graphic"] and u.get("label") == "screenshot")))
        tv = sum(u["len"] for u in OK if u["v"] == p["n"]) or 1
        tut = (p.get("duration") or 0) > 3600 and re.search(TUTORIAL, p.get("title") or "", re.I)
        if sv / tv > 0.4 or tut:
            warns.append(f"v{p['n']} \"{(p.get('title') or '')[:60]}\" looks like a software tutorial / screen recording ({int(sv / tv * 100)} % of its "
                         "studied time shows a program's interface), not an edited video: ask for a channel of finished videos")
    rh_all = stats([s for p in vids for s in rhythm[p["n"]]["shots_whole"]], sum(rhythm[p["n"]]["all"]["cuts"] for p in vids),
                   sum(rhythm[p["n"]]["all"]["span_s"] for p in vids), sum(rhythm[p["n"]]["all"]["pops"] for p in vids),
                   [s for p in vids for s in rhythm[p["n"]]["units_whole"]])
    rh_all["detections"] = sum(rhythm[p["n"]]["all"]["detections"] for p in vids)
    rh_all["missed"] = sum(rhythm[p["n"]]["all"]["missed"] for p in vids)
    by_window = {}
    for w, sts in by_pos.items():
        o = {}
        for key in ("median", "mean", "unit_median", "under2", "over8", "cuts_per_min", "changes_per_min"):
            v = [s[key] for s in sts if s.get(key) is not None]
            if v:
                o[key] = round(statistics.mean(v), 2)
        o["videos"] = len(sts)
        by_window[w] = o
    clean = lambda d: dict({k_: v_ for k_, v_ in d.items() if k_ not in ("videos",)},
                           videos={vn: {"frames": v["frames"], "occ": [{kk: o.get(kk) for kk in ("w", "t", "src", "hold", "ge", "entry", "box")
                                                                       if o.get(kk) is not None} for o in v["occ"]]} for vn, v in d["videos"].items()})
    devices_step = merge_devices_step(reap, devices, nd, {p["n"]: p["id"] for p in vids}, cap_band)
    out = {"version": VERSION, "videos": nv, "need": nd, "every_s": every, "cluster": cluster, "warnings": warns,
           "render_mix": render_mix, "caption_band": cap_band, "screen_fixed": screen_fixed, "devices_step": devices_step,
           "list": [{"n": p["n"], "id": p["id"], "title": p.get("title"), "views": p.get("views"), "outlier": p.get("outlier"),
                     "duration": p.get("duration"), "windows": [f"{x['w']} {mmss(x['a'])}-{mmss(x['a'] + x.get('dur', 0))}" for x in p["refs"]], "ads": p.get("ads") or []}
                    for p in vids],
           "windows": winmap,
           "rhythm": {"combined": rh_all, "videos": {n: {"all": v["all"], "windows": v["windows"]} for n, v in rhythm.items()}, "by_window": by_window},
           "palette": pal, "structure": struct, "base_layer": comp, "illustrated": ill, "rendered_3d": r3d, "screen_share": round(screen / tot_ok, 2),
           "base_labels": sorted(base_labels), "devices": [clean(d) for d in devices if d.get("k")],
           "frames": len(F), "shots": len(OK), "graphic_shots": len(G), "text_events": len(TX),
           "text_in": [{"v": e["v"], "w": e["w"], "t": e["t"], "src": e["src"], "bg": e["bg"], "hue": e["hue"], "size": tsize(e["h"]),
                        "zone": e["zone9"], "box": e["box"]} for e in TX[:400]], "siglip": have_model, "seconds": round(time.time() - t0)}
    (res / "channel_style.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    (res / "CHANNEL_STYLE.md").write_text(style_md(reap, out, devices), encoding="utf-8")
    st = [d for d in devices if d.get("k") and d["class"] in ("style", "single")]
    print(f"\n{len(F)} frames in {len(OK)} shots, {len(G)} graphic shots, {len(TX)} text-in events; "
          f"{sum(1 for d in st if d['kind'] == 'text')} text + {sum(1 for d in st if d['kind'] != 'text')} other "
          f"{'SINGLE-VIDEO' if nv == 1 else 'STYLE'} devices ({time.time() - t0:.0f} s)")
    for w in warns:
        print("WARNING:", w)
    for d in devices:
        if d.get("k"):
            print(f"  dev_{d['k']:<2} {d['class']:11s} {d['kind']:7s} {d['n_videos']}/{nv} videos {d['occurrences']:>3}x  {d['label']}")
    print(f"\nREAD {res / 'CHANNEL_STYLE.md'}, then VIEW every dev_*.jpg, palette.png, look.jpg and sheets/*.jpg")
    return out


def merge_devices_step(reap, devices, nd, vidmap=None, cap_band=None):
    """the devices step (style_devices.py -> style_report.json) labels each analyze.py shot on its own; read its devices
    next to these, so the two lists agree: each of its devices is matched to one here by kind of picture, or listed as
    'missed here' (look at its montage devices/Dxx.jpg)."""
    rep_ = _j(Path(reap) / "style_report.json")
    if not rep_:
        return None
    fam = [("map", ("map", "route map", "globe", "satellite")), ("newspaper", ("newspaper", "document", "clipping")),
           ("chart", ("chart", "graph", "table", "infographic", "big number")), ("print", ("framed photos", "portrait card", "photo collage")),
           ("card", ("title card", "text on black", "quote card", "quote", "headline", "date card", "chapter card", "text")),
           ("drawn", ("character card", "illustrated", "cartoon", "sunburst card", "3d render"))]
    famof = lambda s: next((f for f, ks in fam if any(k in (s or "").lower() for k in ks)), None)
    mine = [d for d in devices if d.get("k") and d["class"] in ("style", "single", "label only", "occasional", "base layer")]
    nby = {vid: vn for vn, vid in (vidmap or {}).items()}

    def by_time(d, pool):
        """the device of pool whose shots hold most of the devices step's examples (same video, same time)"""
        score = Counter()
        for ex in d.get("examples") or []:
            if not isinstance(ex, dict) or ex.get("video") not in nby:
                continue
            vn = nby[ex["video"]]
            for m in pool:
                occ = ((m.get("videos") or {}).get(vn) or (m.get("videos") or {}).get(str(vn)) or {}).get("occ", [])
                if any(o["src"] - 1.0 <= ex["t"] <= o["src"] + max(1.5, o.get("hold") or 0) for o in occ):
                    score[m["k"]] += 1
        k = score.most_common(1)[0][0] if score else None
        return next((m for m in pool if m["k"] == k), None)
    out = []
    for d in rep_.get("graphic_devices", []) + rep_.get("text_devices", []):
        lab = d.get("looks_like") or f"text {d.get('place')} ({d.get('size')})"
        f = famof(lab) if d["id"].startswith("D") else None
        # the same kind of picture first (the two steps cut shots differently: time alone mixes neighbours), the time
        # decides between several of that kind; with no kind in common, the time alone
        fam_pool = [m for m in mine if f and famof(m.get("label")) == f and m["class"] != "base layer"]
        hit = (by_time(d, fam_pool) or (fam_pool[0] if fam_pool else None)) if fam_pool else by_time(d, mine)
        if cap_band and any(w in lab.lower() for w in ("quote", "caption", "subtitle")) and d.get("class") == "base layer":
            hit = {"k": "captions", "label": "the caption band"}
        corner = d["id"].startswith("T") and any(w in (d.get("place") or "") for w in ("left", "right")) and \
            any(w in (d.get("place") or "") for w in ("top", "bottom")) and (d.get("text_height") or 1) < 0.05
        out.append({"id": d["id"], "label": lab, "videos": d.get("videos"), "shots": d.get("shots"), "per_min": d.get("per_min"),
                    "class": d.get("class"), "montage": d.get("montage"), "family": f,
                    "matched": (f"dev_{hit['k']}" if hit["k"] != "captions" else "caption band") if hit else None, "matched_label": hit.get("label") if hit else None,
                    "note": ("small text in a corner in many videos: a channel bug / watermark candidate (never copy it)" if corner
                             else "base layer there too" if d.get("class") == "base layer"
                             else None if hit else ("not matched here (text found by OCR: may be a print edge or a caption): look at its montage"
                                                    if d["id"].startswith("T") else "missed by channel_style: look at its montage"))})
    return out


# ---------------------------------------------------------------- report
def pct(x):
    return f"{int(round((x or 0) * 100))} %"


def comp_line(comp):
    names = {"illustrated": "flat 2D illustrated / cartoon scenes", "3d render": "3D-rendered scenes", "real footage": "real footage", "archive": "archive / greyscale photos",
             "screen recording": "screen recording"}
    return ", ".join(f"{names.get(k, k)} {pct(v)}" for k, v in comp.items()) or "no non-graphic shot studied"


def wname(w):
    return {"w1": "opening", "w2": "middle", "w3": "ending", "w4": "ending"}.get(w, w)


def dev_lines(d, reap, nv, drawn=False):
    occ_all = [o for v in d["videos"].values() for o in v["occ"]]
    ge = d.get("hold_ge") and d["hold_ge"] * 2 >= len(occ_all)
    head = (f"### dev_{d['k']}: {d['label']}  ({d['class']}, {d['kind']}, {d['n_videos']}/{nv} videos, {d['occurrences']} times, "
            f"held {'>=' if ge else '~'}{d['hold_median_s']} s")
    if d["kind"] == "text":
        head += f", text ~{d.get('size_pct')} % of the frame height, colour {d.get('colour')}"
    L = [head + (") - VERIFY BY EYE (drawn channel)" if drawn and d["kind"] == "text" else ")"), ""]
    info = f"Montage: `style/dev_{d['k']}.jpg`" + (" (pink box = the text that appeared)" if d["kind"] == "text" else
                                                   " (pink box = the overlay)" if d["kind"] == "overlay" else "") + "."
    if d["kind"] == "graphic" and d.get("labels"):
        info += " Model labels: " + ", ".join(f"{a} x{b}" for a, b in d["labels"]) + "."
    info += " Where: " + ", ".join(f"{w} ({wname(w)}) x{c}" for w, c in sorted((d.get("where") or {}).items())) + "."
    if d.get("once_in"):
        info += f" Only one frame in v{', v'.join(map(str, d['once_in']))} (not counted)."
    L.append(info)
    if d["kind"] == "graphic" and d.get("looks"):
        if d["class"] in ("style", "base layer") and d.get("same_look_videos", 0) >= 2 and len(d["looks"]) == 1:
            L.append(f"Look: the SAME look (one image cluster of whole shots) in v{'+v'.join(map(str, d['looks'][0]['videos']))}.")
        elif d["class"] == "label only":
            L.append(f"Looks: {len(d['looks'])} - only the model's label repeats; the rows share no look - LOOK before building.")
        else:
            L.append(f"Looks: {len(d['looks'])} variant(s).")
    if d.get("entries"):
        L.append("Entry: " + "; ".join(f"{e} (x{n})" for e, n in d["entries"].items()) + " - the early frames of a build are its entry, not another device.")
    for vn, v in sorted(d["videos"].items()):
        occ = v["occ"]
        L.append(f"- v{vn}: " + ", ".join(f"`{o['w']}` {mmss(o['t'])} (src {mmss(o['src'])}, {'>=' if o['ge'] else ''}{o['hold']:.0f} s)" for o in occ[:8])
                 + (f" ... +{len(occ) - 8}" if len(occ) > 8 else ""))
    o = max(occ_all, key=lambda o: o["hold"])
    vn = next(vn for vn, v in d["videos"].items() if o in v["occ"])
    L += [f"- strip: `python analyze.py seq {reap} v{vn}_{o['w']} dev{d['k']}:{max(0, o['t'] - 1):.1f}:{min(12, o['hold'] + 2.5):.1f}`", ""]
    return L


def style_md(reap, out, devices):
    nv, nd = out["videos"], out["need"]
    R, P, S = out["rhythm"], out["palette"], out["structure"]
    ca = R["combined"]
    ill = out.get("illustrated") or 0
    ks = lambda cls, kind=None: [d for d in devices if d.get("k") and d["class"] == cls and (kind is None or d["kind"] == kind)]
    L = [f"# CHANNEL STYLE ({nv} video{'' if nv == 1 else 's'})", "",
         "> DRAFT: the device list is a detector's draft. Read EVERY `style/sheets/*.jpg` and every `style/dev_<k>.jpg` before you build "
         "any template: your eyes decide, not the labels.", ""]
    for w in out.get("warnings") or []:
        L += [f"> **WARNING:** {w}", ""]
    L += [f"**Base layer** (what the non-graphic shots show, by time): {comp_line(out.get('base_layer') or {})}."]
    rm = out.get("render_mix") or {}
    if rm:
        L.append("**How the pictures are made** (pixel cue on full-size frames, all shots): " + ", ".join(
            f"{ {'real': 'camera / film footage (grain)', '2d': 'flat 2D vector (flat fills, few colours)', '3d': '3D render (clean shading, no grain)',
                'clean': 'clean digital pictures on a footage channel (graphics, composites; no grain)'}.get(k, k)} {pct(v)}"
            for k, v in rm.items()) + ". A channel draws in 2D or renders in 3D: the minority inside one video is set to its majority.")
    if ill > 0.6:
        L.append("**The drawings ARE the footage**: templates can rebuild the text, map and card devices, not the character animation. "
                 "The graphic % per window is unreliable here: a drawn scene and a drawn card look alike to the detector.")
    if (out.get("rendered_3d") or 0) > 0.6:
        L.append("**The 3D renders ARE the footage**: sets and characters need a 3D pipeline (Three.js / Blender); templates rebuild the "
                 "captions, cards and overlays only.")
    L += ["", f"Read from {out['frames']} frames in {out['shots']} shots (a frame every {out['every_s']} s of the windows; a shot = from one cut "
          f"or pop-in to the next, judged as a whole: a card that builds up is ONE shot; {out['graphic_shots']} graphic shots, "
          f"{out['text_events']} text-in events). "
          + (f"A device is STYLE only when the SAME LOOK comes back in >= {nd} of {nv} videos; text devices are matched by letter colour + "
             "size + background, whatever the words. 'Label only' = only the model's label repeats (unverified)." if nv > 1 else
             "ONLY ONE VIDEO: nothing is checked across videos, every device is 'single'; judge each one by eye."), "",
          "## The videos", "", "| # | title | views | x median | length | windows studied |", "|---|---|---|---|---|---|"]
    for p in out["list"]:
        L.append(f"| v{p['n']} | {(p.get('title') or '').replace('|', '/')} | {p.get('views') or '-'} | x{p.get('outlier') or '-'} | "
                 f"{mmss(p.get('duration'))} | {', '.join(p['windows'])} |")
    popm = lambda a: round((a.get("changes_per_min") or 0) - (a.get("cuts_per_min") or 0), 1)
    L += ["", "## Rhythm", "",
          f"Combined: **new scene every {ca.get('median')} s** (median shot between HARD cuts; mean {ca.get('mean')} s, 10-90 % "
          f"{ca.get('p10')}-{ca.get('p90')} s, {pct(ca.get('under2'))} under 2 s, {pct(ca.get('over8'))} over 8 s, {ca.get('shots')} whole shots); "
          f"**something new every {ca.get('unit_median')} s** (cuts + pop-ins / dims). {ca.get('cuts_per_min')} cuts / min + {popm(ca)} pop-ins or dims "
          f"/ min, plus {round(statistics.mean([v['all'].get('text_in_per_min') or 0 for v in R['videos'].values()]), 1)} lines of text or labels "
          f"appearing / min (read every {out['every_s']} s: a floor). ({ca.get('detections')} raw scene detections + {ca.get('missed') or 0} big changes the detector missed; detections < "
          f"{MERGE_GAP} s apart are one event, and an event that keeps most of the picture is a pop-in / dim, not a cut.)", "",
          "| video | whole shots | new scene every (median s) | mean s | 10-90 % s | cuts/min | pop-ins+dims/min | something new every (s) | < 2 s | > 8 s |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for n, v in R["videos"].items():
        a = v["all"]
        L.append(f"| v{n} | {a.get('shots')} | {a.get('median')} | {a.get('mean')} | {a.get('p10')}-{a.get('p90')} | {a.get('cuts_per_min')} | "
                 f"{popm(a)} | {a.get('unit_median')} | {pct(a.get('under2'))} | {pct(a.get('over8'))} |")
    ads = [(p["n"], a) for p in out["list"] for a in p.get("ads") or []]
    if ads:
        L += ["", "**Sponsor reads / channel ads left out of every number** (found in the subtitles; check them on the sheets): " + "; ".join(
            f"v{n} {a['w']} {mmss(a['a'])}-{mmss(a['b'])} (src {mmss(a['src'])}: {a['words']})" for n, a in ads)]
    if R.get("by_window"):
        L += ["", "By position (average over the videos): " + "; ".join(
            f"{w} ({wname(w)}) " + (f"new scene every {s.get('median')} s, " if s.get("median") is not None else "no whole shot inside, ")
            + f"{s.get('cuts_per_min')} cuts/min" for w, s in sorted(R["by_window"].items()))]
    L += ["", "## Palette and grade", "", "See `style/palette.png` and `style/look.jpg`.", ""]
    cb = P.get("card_bg") or {}
    if cb:
        per = ", ".join(f"v{vn} {b['hex']} {b['name']} ({b['shots']}/{b['of']} graphic shots)" for vn, b in cb.items())
        if P.get("card_bg_differs"):
            L.append(f"- Card / page background: {per} - **differs between videos**: pick ONE with the user, never an average.")
        else:
            L.append(f"- Card / page background: {per} - the same in every video.")
    if P.get("accents"):
        L.append(f"- Accents (once per shot, kept only when {'in >= ' + str(nd) + ' videos' if nv > 1 else 'in 3+ shots'}; text colours are read inside "
                 "text boxes, so a map fill cannot win):")
        for a in P["accents"]:
            L.append(f"  - {a['hue']} **{a['tag']}** {a['hex']} (" + ", ".join(f"v{vn} {hx}" for vn, hx in a["per_video"].items())
                     + f") in {len(a['videos'])}/{nv} videos, {a['shots']} shots - e.g. " + ", ".join(f"v{vn} {w} src {mmss(s)}" for vn, w, s in a["times"])
                     + ("  <- THEME accent candidate" if a["tag"] in ("text accent", "box accent") else ""))
    else:
        L.append("- Accents: no strong colour comes back in enough videos - read the colours off the sheets.")
    for n, v in P["videos"].items():
        g = v["grade"]
        lk = g.get("look") or {}
        L.append(f"- v{n} footage: " + " ".join(f"{h} {int(s * 100)}%" for h, s in v["colours"])
                 + (f" | L {g['L']}, colourfulness {g['chroma']}, warmth {g['warm']:+.1f} (b*), contrast {g['contrast']}, greyscale photo frames "
                    f"{pct(g['greyscale'])} of {g['photo_frames']}, {g['black_frames']} black frames" if g.get("L") is not None else ""))
        if lk.get("p50") is not None:
            L.append(f"  - grade: blacks p05 {lk['p05']} (haze {lk['haze']}), mid p50 {lk['p50']}, highlights p95 {lk['p95']}; shadows tint "
                     f"{lk.get('shadow_tint')}, highlights tint {lk.get('highlight_tint')}, practical light {lk.get('practical')}; vignette {lk['vignette']}; "
                     f"focus {lk.get('sharp')} (shallow in {pct(lk.get('shallow_share'))} of frames); start from CSS `{(lk.get('grade_hint') or {}).get('css_filter')}`")
        if (P.get("graphics") or {}).get(n):
            L.append(f"- v{n} graphics: " + " ".join(f"{h} {int(s * 100)}%" for h, s in P["graphics"][n]))
    if P.get("shared"):
        L.append(f"- Colours shared by >= {max(2, nd)} videos: " + "; ".join(x["hex"] for x in P["shared"][:8]))
    cb = out.get("caption_band")
    L += ["", "## Captions (a text band on most frames)", ""]
    if cb:
        L.append(f"- **Always-on caption band** at y {cb['y_centre']} of the frame height (line height ~{cb['line_height_pct']} %), on "
                 + ", ".join(f"v{vn} {pct(s)}" for vn, s in cb["share_of_frames"].items()) + " of the sampled frames (gaps between lines count as off). "
                 "Colours read on the letters' own pixels: " + "; ".join(f"{s['fill']} ({s['name']}, {pct(s['share'])})" for s in cb["styles"])
                 + (f", outline / shadow {cb['outline']}" if cb.get("outline") else "") + ". Montage: `style/captions.jpg`. Build it with "
                 "`captions.py` from the voice-over's word timings; measure the font, size and card timing with `measure_text.py cards`.")
    else:
        L.append("- None: no text band in the same place on most frames (no running captions).")
    sf = [s for s in out.get("screen_fixed") or [] if s["class"] == "style" or s.get("bug") or (s.get("windows") or 0) >= 3]
    L += ["", f"## Screen-fixed elements: the same place of the screen across many shots ({len(sf)})", ""]
    if not sf:
        L.append("- None found (no bug, pill, gauge or fixed frame).")
    for s in sf:
        L.append(f"- {s['label']} - box {s['box']} - in {len(s['videos'])}/{nv} videos, on ~{pct(s['on_share'])} of the shots, content the same on "
                 f"{pct(s['same_content'])} of them ({s['class']}). Montage: `style/{s.get('montage')}`.")
    dstep = out.get("devices_step")
    if dstep:
        L += ["", "## The devices step (style_devices.py, REPORT.md) next to this list", ""]
        for d in dstep:
            L.append(f"- {d['id']} {d['label']} ({d.get('shots')} shots in {d.get('videos')} videos"
                     + (f", {d['per_min']}/min" if d.get("per_min") else "") + f", {d.get('class') or 'text'}): "
                     + (f"= {d['matched']} ({d.get('matched_label')}) here" if d.get("matched") else "") + (f" - {d['note']}" if d.get("note") else "")
                     + f" - `{d.get('montage')}`")
    if nv == 1:
        one = ks("single")
        L += ["", f"## Devices in the one video (not checked across videos) ({len(one)})", ""]
        for d in one:
            L += dev_lines(d, reap, nv, ill > 0.6)
    else:
        tx = ks("style", "text")
        L += ["", f"## Text devices: lines of text that appear, matched by letter colour + size + background ({len(tx)})", ""]
        if not tx:
            L.append(f"None comes back in >= {nd} videos.")
        for d in tx:
            L += dev_lines(d, reap, nv, ill > 0.6)
        st = [d for d in ks("style") if d["kind"] != "text"]
        L += ["", f"## Recurring devices = the STYLE: the same look in >= {nd} of {nv} videos ({len(st)})", ""]
        if not st:
            L.append("None: no graphic look comes back in enough videos (looks follow the content: a card about 1941 and one about Troy look far "
                     "apart). The text devices, the label-only list and the sheets are where the style is.")
        for d in st:
            L += dev_lines(d, reap, nv, ill > 0.6)
        for cls, head in (("label only", "Label only - unverified: only the model's label repeats, LOOK at the montage before building anything"),
                          ("occasional", f"Occasional (in 2 videos, under the {nd}-video bar: build only if it fits)")):
            ds = ks(cls)
            if ds:
                L += ["", f"## {head} ({len(ds)})", ""]
                for d in ds:
                    L += dev_lines(d, reap, nv, ill > 0.6)
    one = ks("one-off")
    if one:
        L += ["", f"## One-offs (in 1 video only: not the style) ({len(one)})", ""]
        for d in one[:25]:
            vn = next((v for v in sorted(d["videos"]) if v not in (d.get("once_in") or [])), sorted(d["videos"])[0])
            o = max(d["videos"][vn]["occ"], key=lambda o: o["hold"])
            L.append(f"- dev_{d['k']}: {d['label']} - v{vn} {o['w']} {mmss(o['t'])} (src {mmss(o['src'])}), {d['occurrences']}x, held ~{o['hold']:.0f} s")
    L += ["", "## Structure", ""]
    for d in ks("base layer"):
        L.append(f"- **Base layer, not a device**: '{d['label']}' (dev_{d['k']}, {d['frames']} frames in {d['n_videos']}/{nv} videos): the "
                 "channel's everyday picture, it is the footage - no template for it.")
    for n, s in S.items():
        pos = "; ".join(f"{w} ({wname(w)}): {pct(v['graphic_share'])} graphic time, a graphic every {v.get('graphic_every_s') or '-'} s, longest "
                        f"footage run {('>= ' if v.get('longest_cut_by_window') else '') + str(v.get('longest_footage_run_s') or '-')} s, {v.get('back_to_back')} back-to-back, {pct(v['overlay_share'])} of footage frames with overlays"
                        for w, v in s["positions"].items())
        L.append(f"- v{n} ({mmss(s['duration'])}): base layer {comp_line(s.get('base_layer') or {})}; "
                 + (f"first graphic at {mmss(s['first_graphic']['t'])} ({s['first_graphic']['label']}); " if s.get("first_graphic") else "no graphic in the opening window; ")
                 + pos + (f"; ends on: {s['ends_on']}" if s.get("ends_on") else "; ending not fetched" if not s.get("ending_fetched") else ""))
        if s.get("chapters"):
            L.append(f"  - {s['chapters']} chapters (median {mmss(s['chapter_median_s'])}): " + " / ".join(t or "" for t in s["chapter_titles"][:10]))
    ref = lambda ds: ", ".join(f"dev_{d['k']}" for d in ds) or "none"
    bugs = [d for d in devices if d.get("k") and d.get("bug")]
    fbugs = [s for s in out.get("screen_fixed") or [] if s.get("bug")]
    L += ["", "## What to build", ""]
    if any("tutorial" in w for w in out.get("warnings") or []):
        L.append("- A software tutorial / screen recording is not an edited video: ask for a channel of finished videos before building anything.")
    if nv == 1:
        L += ["- ONE video only: build only what the sheets show again and again.", f"- Devices to look at first: {ref(ks('single')[:6])}."]
    else:
        L += [f"- Templates ONLY for the STYLE devices ({ref([d for d in ks('style') if d['kind'] != 'text' and not d.get('bug')])}) and the text devices "
              f"({ref(ks('style', 'text'))}), in the card background + text accent above, held as long as listed (a hold marked >= was cut by a window "
              "edge: longer in the real video).",
              f"- Check by eye before building: label-only {ref(ks('label only'))}; occasional {ref(ks('occasional'))}.",
              f"- Never: one-offs ({len(one)}), the base layer ({ref(ks('base layer'))}) - it is the footage itself."]
    intro = ks("channel intro")
    if intro:
        L.append(f"- {ref(intro)} is the channel's intro / logo sting (only in the first {INTRO_S} s of each video): never copy it; make the "
                 "user's own or none.")
    if bugs:
        L.append(f"- {ref(bugs)} is the channel's bug / watermark: never copy it, and never put it in a template or a preview.")
    for s in fbugs:
        L.append(f"- The {s['zone']} corner mark (box {s['box']}) is the channel's bug / watermark: never copy it.")
    for s in [s for s in out.get("screen_fixed") or [] if not s.get("bug") and s["class"] == "style"]:
        L.append(f"- Template for the screen-fixed element at {s['zone']} (`style/{s.get('montage')}`): zoom on it and rebuild its frame and how its value changes.")
    if out.get("caption_band"):
        L.append("- Captions on every line (`style/captions.jpg`): captions.py with the measured colours, then measure_text.py for font and timing.")
    for d in [d for d in out.get("devices_step") or [] if d.get("note") == "missed by channel_style: look at its montage"]:
        L.append(f"- Look at {d['id']} ({d['label']}, `{d.get('montage')}`): the devices step found it in {d.get('videos')} videos, this list did not.")
    L += [f"- Shot length: new scene every {ca.get('median')} s; something new (a pop-in, a line of text) every {ca.get('unit_median')} s.",
          "- Next: `reap_tools.py seq` / `zoom` on each kept device, `motion_curve.py` / `measure_text.py` for exact timings and fonts, then "
          "`style/BREAKDOWN.md` by eye, then `style_pack.py init`.",
          "- Never copy the channel's name, logo, watermark / bug, intro, music or footage."]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reap")
    ap.add_argument("--every", type=float, default=1.5, help="seconds between sampled frames (default 1.5)")
    ap.add_argument("--cluster", type=float, default=0.30, help="cosine distance under which two graphic shots share a look")
    ap.add_argument("--force", action="store_true", help="decode the windows again")
    ap.add_argument("--style-dir", help="write the outputs here instead of REAP_DIR/style (a test run next to an earlier one)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    lowprio()
    run(a.reap, a.every, a.cluster, a.force, a.style_dir)


if __name__ == "__main__":
    main()
