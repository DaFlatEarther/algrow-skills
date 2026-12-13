#!/usr/bin/env python3
"""
Finish audit: find the small finish defects of a HyperFrames build before anyone sees it.

    python qa_gate.py audit PROJECT_DIR [--out DIR] [--fps 30] [--from S] [--to S] [--gpu auto]
                           [--ref-text-h PCT] [--brands "Name,Other name"] [--allow allow.json]
    python qa_gate.py audit PROJECT_DIR --probe-dir DIR      # analyse a probe that already ran (no browser)

It loads the project in headless Chrome (through the HyperFrames CLI), seeks every frame and reads the DOM, the SVG
and every 2D canvas draw call (scripts/lib/finish_probe.js), then checks the finish rules of references/finish-review.md:

  tilt        text, tags and cards rotated, skewed or in perspective (DOM transforms, canvas transforms, text
              drawn into a WebGL texture)
  pop-in      lines / arrows that appear whole instead of drawing on, lines that draw off screen, graphics that
              appear with no eased entrance (hard cuts excused), targets that do not react when an arrow lands
  arrow       tip not on its target (data-target), shaft crossing over its subject, arrowhead not on the end
              tangent, arrowhead not riding the tip, label sitting on its subject
  circle      circles / rings used as highlights; underline bars under text (use a marker sweep)
  text        too small, hero text too small on a text-led frame, low contrast or busy background with no stroke /
              shadow / plate, cut by the frame or outside title-safe, text over text, ghosting, the same text twice,
              held too briefly for its word count, a map line running through a name
  look        plain dark box with default type, default or failed fonts, logo-styled type (fake brand), props with
              no shadow
  physics     squash / stretch (scaleY) used as motion, e.g. a page turn
  variety     the same text entrance twice in a row (warning), one entrance type over 25 % of the film (blocker)

Cuts and render glitches are checked on the rendered video by scripts/qa_gate.py frame-scan (blocking): single-frame black
flashes at cuts, flat ellipses / boxes from GPU filter bugs, frozen stretches.

Writes DIR/FINISH_AUDIT.md, DIR/findings.json, DIR/finish_audit_sheet.jpg (one crop per finding with its time and
element) and DIR/entrances.json (for qa_gate.py review). Exit code: 1 if there is any blocker, 0 otherwise.
Loading and seeking the page is a render: run it on the render host, not on a machine that must stay responsive.
The defaults are 30 fps and every frame; --fps 15 halves the time (pop-in detection gets coarser). (There is no
--step option: an earlier version of this text named one.)

--allow FILE: a JSON list of {"rule": "...", "match": "text or element name", "why": "justification"}; matching
findings stay in the report as ACCEPTED with the reason, and do not block.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent

# ----------------------------------------------------------------------------------------------------------- tunables
TILT_DEG = 0.3          # a settled text / box rotated more than this is tilted
SKEW_DEG = 0.6
TILT3D_DEG = 2.0        # rotateX / rotateY (perspective) on text
POP_FROM, POP_TO = 0.03, 0.6   # presence jumps from below POP_FROM to at least POP_TO in one frame = pop-in
TIP_TOL = 14            # px an arrow tip may sit outside its target box
HEAD_TAN_DEG = 15       # arrowhead axis vs end tangent
SAFE = 0.05             # title-safe margin (fraction of each side)
MIN_PX_BLOCK, MIN_PX_WARN = 20, 28        # font px floor at 1080p (scaled with the frame height)
HERO_CAP, BODY_CAP = 0.075, 0.048         # cap height / frame height on a text-led frame (phone test)
READ_WPS = 3.0          # words per second a viewer reads
FIG_HOLD = 3.5          # a card with figures stays this long
SEV_ORDER = {"blocker": 0, "warning": 1, "info": 2, "accepted": 3}


# --------------------------------------------------------------------------------------------------------- helpers
def fmt_t(t):
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def parse_col(s):
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    m = re.match(r"rgba?\(([^)]+)\)", s)
    if m:
        v = [float(x) for x in re.split(r"[ ,/]+", m.group(1)) if x]
        return (v[0], v[1], v[2], v[3] if len(v) > 3 else 1.0)
    m = re.match(r"#([0-9a-fA-F]{3,8})$", s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (r, g, b, a)
    named = {"black": (0, 0, 0, 1), "white": (255, 255, 255, 1), "red": (255, 0, 0, 1), "transparent": (0, 0, 0, 0)}
    return named.get(s.lower())


def lum(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def lum_arr(img_rgb):
    c = img_rgb.astype(np.float32) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def inter(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def area(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def quad_box(q):
    xs, ys = [p[0] for p in q], [p[1] for p in q]
    return [min(xs), min(ys), max(xs), max(ys)]


def plen(pts):
    s = 0.0
    for i in range(1, len(pts)):
        if pts[i] is None or pts[i - 1] is None:
            continue
        s += math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])
    return s


def clip_len(pts, W, H):
    """length of a polyline inside the frame (points sampled densely enough to count by midpoints)"""
    s = 0.0
    for i in range(1, len(pts)):
        p, q = pts[i - 1], pts[i]
        if p is None or q is None:
            continue
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 20))
        for k in range(n):
            a = (k + 0.5) / n
            x, y = p[0] + (q[0] - p[0]) * a, p[1] + (q[1] - p[1]) * a
            if 0 <= x < W and 0 <= y < H:
                s += math.hypot(q[0] - p[0], q[1] - p[1]) / n
    return s


def words_of(s):
    return [w for w in re.split(r"\s+", s or "") if re.search(r"[A-Za-z0-9À-ɏ]", w)]


def figures_of(s):
    return [w for w in words_of(s) if re.search(r"\d", w)]


def angdiff(a, b):
    d = (a - b + 180) % 360 - 180
    return abs(d)


def norm_ang(a):
    """rotation of a text: 0 and 180 both mean 'level', report the smallest tilt"""
    a = (a + 180) % 360 - 180
    return a


# ------------------------------------------------------------------------------------------------------ the probe
def run_probe(project, out, args, shots=None):
    cmd = ["node", str(HERE / "finish_probe.mjs"), str(project), "--out", str(out), "--fps", str(args.fps), "--gpu", args.gpu]
    if args.frm is not None:
        cmd += ["--from", str(args.frm)]
    if args.to is not None:
        cmd += ["--to", str(args.to)]
    if args.hf:
        cmd += ["--hf", args.hf]
    if shots:
        cmd += ["--shots", str(shots)]
    print("+", " ".join(cmd), flush=True)
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit(f"finish_probe failed ({r.returncode})")


def load_probe(pdir):
    frames = {}
    names = {}
    with open(pdir / "frames.jsonl", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("text"):                              # a count-up's passing frames: the count is one text
                r["text"] = [t for t in r["text"] if t.get("role") != "countup"]
            names.update(r.pop("names", {}) or {})
            frames[r["f"]] = r
    meta = json.loads((pdir / "meta.json").read_text(encoding="utf-8"))
    return frames, {int(k): v for k, v in names.items()}, meta


def cut_frames(pdir, fids, frames, W, H):
    """hard cuts: big whole-frame change in the thumbnails, or a full-frame layer that appears at once"""
    thumbs = {}
    for f in fids:
        p = pdir / "thumbs" / f"{f:06d}.jpg"
        im = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) if p.exists() else None
        thumbs[f] = im.astype(np.float32) if im is not None else None
    cuts, diffs = set(), {}
    prev = None
    for f in fids:
        a = thumbs.get(f)
        if prev is not None and a is not None and thumbs.get(prev) is not None and a.shape == thumbs[prev].shape:
            d = np.abs(a - thumbs[prev])
            diffs[f] = (float(d.mean()), float((d > 30).mean()))
        prev = f
    vals = [v[0] for v in diffs.values()] or [0]
    med = float(np.median(vals))
    for f, (m, frac) in diffs.items():
        if m > max(14.0, 4 * med) and frac > 0.25:
            cuts.add(f)
    # a full-frame background (video, image, plate) that is not there on the frame before
    prev_ff = set()
    for f in fids:
        r = frames[f]
        ff = {m["k"] for m in r.get("media", []) if m.get("ff") and m.get("op", 0) > 0.5 and m.get("tag") != "svg"}
        ff |= {b["k"] for b in r.get("boxes", []) if area(b["b"]) >= 0.85 * W * H and b.get("op", 0) > 0.5}
        if f != fids[0] and ff - prev_ff:
            cuts.add(f)
        prev_ff = ff
    return cuts


# --------------------------------------------------------------------------------------------------- the findings
class Findings:
    def __init__(self):
        self.items = []
        self.seen = set()

    def add(self, sev, rule, f, t, elem, msg, box=None, key=None, extra=None):
        dk = (rule, key if key is not None else elem, msg if key is None else "")
        if dk in self.seen:
            return
        self.seen.add(dk)
        self.items.append({"sev": sev, "rule": rule, "f": f, "t": round(t, 3), "elem": elem, "msg": msg,
                           "box": [round(v) for v in box] if box else None, **(extra or {})})


def run_checks(frames, names, meta, cuts, args, F):
    fps = meta["fps"]
    W, H = meta["w"], meta["h"]
    fids = sorted(frames)
    sc = H / 1080.0
    nm = lambda k: names.get(k, f"#{k}")
    entrances = []

    # ------------------------------------------------------------ DOM series
    texts = defaultdict(dict)
    strokes = defaultdict(dict)
    media = defaultdict(dict)
    boxes = defaultdict(dict)
    for f in fids:
        r = frames[f]
        for t in r.get("text", []):
            texts[t["k"]][f] = t
        for s in r.get("strokes", []):
            strokes[s["k"]][f] = s
        for m in r.get("media", []):
            media[m["k"]][f] = m
        for b in r.get("boxes", []):
            boxes[b["k"]][f] = b

    def settled(series, f, key="b", tol=4.0):
        a, b = series.get(f), series.get(f - 1)
        if not a or not b:
            return False
        return all(abs(a[key][i] - b[key][i]) <= tol for i in range(4))

    def near_cut(f, w=1):
        return any((f + d) in cuts for d in range(-w, w + 1)) or f == fids[0]

    def moving_after(series, f, n=6):
        """the element changes size / position / clip over the next frames (an animated entrance)"""
        a = series.get(f)
        if not a:
            return False
        for g in range(f + 1, f + n + 1):
            b = series.get(g)
            if not b:
                continue
            if "b" in a and "b" in b:
                wa, ha = a["b"][2] - a["b"][0], a["b"][3] - a["b"][1]
                wb, hb = b["b"][2] - b["b"][0], b["b"][3] - b["b"][1]
                if abs(wb - wa) > 0.06 * max(wa, 1) or abs(hb - ha) > 0.06 * max(ha, 1):
                    return True
                if math.hypot((b["b"][0] + b["b"][2] - a["b"][0] - a["b"][2]) / 2, (b["b"][1] + b["b"][3] - a["b"][1] - a["b"][3]) / 2) > 10:
                    return True
            if b.get("clip") != a.get("clip"):
                return True
            if abs(b.get("op", 1) - a.get("op", 1)) > 0.05:
                return True
        return False

    # ------------------------------------------------------------ text: tilt, size, safe area, squash
    tilt_runs = {}
    for k, ser in texts.items():
        fs_sorted = sorted(ser)
        name = nm(k)
        sample_txt = ser[fs_sorted[len(fs_sorted) // 2]]["tx"]
        label = f'{name} "{sample_txt[:40]}"'
        settled_tilt, moving_tilt = [], []
        for f in fs_sorted:
            t = ser[f]
            if t["op"] < 0.3 or t["va"] < 0.3:
                continue
            ang = abs(norm_ang(t["ang"]))
            ang = min(ang, abs(180 - ang))
            bad = ang >= TILT_DEG or abs(t.get("skew", 0)) >= SKEW_DEG or t.get("tilt", 0) >= TILT3D_DEG
            if bad:
                (settled_tilt if settled(ser, f) else moving_tilt).append(f)
        if len(settled_tilt) >= 3:
            f = settled_tilt[len(settled_tilt) // 2]
            t = ser[f]
            what = []
            a = norm_ang(t["ang"])
            if abs(a) >= TILT_DEG:
                what.append(f"rotated {a:+.1f} deg")
            if abs(t.get("skew", 0)) >= SKEW_DEG:
                what.append(f"skewed {t['skew']:+.1f} deg")
            if t.get("tilt", 0) >= TILT3D_DEG:
                what.append(f"in perspective ({t['tilt']:.0f} deg 3D tilt)")
            F.add("blocker", "tilt", f, f / fps, label, f"text is {', '.join(what)}; every text, tag and card must be screen-aligned",
                  t["b"], key=("tilt", k))
        elif len(moving_tilt) >= 4:
            f = moving_tilt[0]
            t = ser[f]
            a = norm_ang(t["ang"])
            if abs(a) >= 2 or t.get("tilt", 0) >= 8:
                F.add("warning", "tilt", f, f / fps, label, f"text tilts by {a:+.1f} deg while it moves (entrance / exit); keep it level",
                      t["b"], key=("tiltm", k))
        # size floor
        vis = [f for f in fs_sorted if ser[f]["op"] >= 0.8 and ser[f]["va"] > 0.8]
        if vis:
            f = vis[len(vis) // 2]
            t = ser[f]
            px = t["fs"] / sc
            if px < MIN_PX_BLOCK and len(vis) >= 3:
                F.add("blocker", "text-size", f, f / fps, label, f"text is {px:.0f} px at 1080p (minimum {MIN_PX_WARN}); unreadable on a phone", t["b"], key=("size", k))
            elif px < MIN_PX_WARN and len(vis) >= 3:
                F.add("warning", "text-size", f, f / fps, label, f"text is {px:.0f} px at 1080p (aim for {MIN_PX_WARN}+)", t["b"], key=("size", k))
        # frame edge / title-safe, on settled frames
        cut_f, unsafe_f = [], []
        for f in fs_sorted:
            t = ser[f]
            if t["op"] < 0.8 or not settled(ser, f):
                continue
            b = t.get("ib") or t["b"]
            if t["va"] < 0.05:
                continue                         # fully off screen (a pan carried it out): not a cut text
            if b[0] < -1 or b[1] < -1 or b[2] > W + 1 or b[3] > H + 1:
                cut_f.append(f)
            elif b[0] < SAFE * W - 2 or b[1] < SAFE * H - 2 or b[2] > (1 - SAFE) * W + 2 or b[3] > (1 - SAFE) * H + 2:
                unsafe_f.append(f)
        if len(cut_f) >= 3:
            f = cut_f[len(cut_f) // 2]
            F.add("blocker", "text-cut", f, f / fps, label, "text is cut by the frame edge while it holds still", ser[f]["b"], key=("cut", k))
        elif len(unsafe_f) >= 3:
            f = unsafe_f[len(unsafe_f) // 2]
            b = ser[f].get("ib") or ser[f]["b"]
            over = max(SAFE * W - b[0], SAFE * H - b[1], b[2] - (1 - SAFE) * W, b[3] - (1 - SAFE) * H)
            F.add("blocker" if over > 8 else "warning", "title-safe", f, f / fps, label, f"text is {over:.0f} px outside the title-safe area (5 %)", b, key=("safe", k))
        # squash / stretch on text (a page turn done with scaleY, etc.)
        sq = []
        for f in fs_sorted:
            t, p = ser[f], ser.get(f - 1)
            if not p or t["op"] < 0.2 or t.get("tilt", 0) > 5 or p.get("tilt", 0) > 5:
                continue
            r1 = abs(t["sy"]) / max(abs(t["sx"]), 1e-3)
            r0 = abs(p["sy"]) / max(abs(p["sx"]), 1e-3)
            if (r1 < 0.8 or r1 > 1.25) and abs(r1 - r0) > 0.02:
                sq.append((f, r1))
        if len(sq) >= 2:
            f, r1 = sq[len(sq) // 2]
            F.add("blocker", "squash", f, f / fps, label, f"text is squashed / stretched as it moves (scale y/x = {r1:.2f}); move objects physically (a page curls and falls), never with scaleY",
                  ser[f]["b"], key=("squash", k))
        # logo-styled type, brand names set in type
        t = ser[vis[len(vis) // 2]] if vis else ser[fs_sorted[0]]
        brands = [b.strip().lower() for b in (args.brands or "").split(",") if b.strip()]
        txt_l = (t.get("btx") or t["tx"]).lower()
        display = t["fs"] / sc >= 72 or t.get("bgclip") or t.get("tsw", 0) >= 2 or len(words_of(txt_l)) <= 3
        if brands and display and any(b in txt_l for b in brands):
            F.add("blocker", "fake-brand", fs_sorted[0], fs_sorted[0] / fps, label, "a brand name is set in type: use the real, current logo (press kit / wiki / Wikimedia)", t["b"], key=("brand", t.get("blk", k)))
        elif t.get("bgclip") or (t.get("tsw", 0) >= 2 and t["fs"] / sc >= 90):
            F.add("warning", "fake-brand", fs_sorted[0], fs_sorted[0] / fps, label, "text is styled like a logo (gradient-filled / outlined display type). If it names a real brand, game or product, use its real logo instead",
                  t["b"], key=("logo", t.get("blk", k)))
        if t.get("fst") in ("default", "failed"):
            F.add("blocker" if t.get("fst") == "failed" else "warning", "default-font", fs_sorted[0], fs_sorted[0] / fps, label,
                  f"font '{t['ff']}' " + ("failed to load (a fallback font shows)" if t.get("fst") == "failed" else "is a default system font: use the style's own type"),
                  t["b"], key=("font", t["ff"]))

    # ------------------------------------------------------------ text: hero size on text-led frames (phone test)
    hero_bad = {}
    ref = (args.ref_text_h / 100.0) if args.ref_text_h else None
    for f in fids:
        r = frames[f]
        pics = [m for m in r.get("media", []) if m.get("op", 0) > 0.5 and not m.get("ff") and m.get("tag") != "svg"
                and area(inter(m["b"], [0, 0, W, H])) >= 0.04 * W * H]
        if pics or r.get("cv"):
            continue
        plates = [b for b in r.get("boxes", []) if b.get("op", 0) > 0.5 and b.get("bgi") != "url" and area(b["b"]) < 0.6 * W * H
                  and ((parse_col(b.get("bg")) or (0, 0, 0, 0))[3] > 0.5 or b.get("bgi") == "grad")]
        blocks = defaultdict(list)
        for t in r.get("text", []):
            if t["op"] >= 0.9 and t["va"] > 0.9 and abs(norm_ang(t["ang"])) < 5:
                cx, cy = (t["b"][0] + t["b"][2]) / 2, (t["b"][1] + t["b"][3]) / 2
                if any(p["b"][0] <= cx <= p["b"][2] and p["b"][1] <= cy <= p["b"][3] for p in plates):
                    continue                     # text inside a card / plate: a UI or document device, not a title
                blocks[t["blk"]].append(t)
        if not blocks or len(blocks) > 4:
            continue                             # no text, or a list / feed / UI layout rather than a text-led card
        big = max(blocks.values(), key=lambda L: max(x["cap"] for x in L))
        cap = max(x["cap"] for x in big) / H
        btxt = big[0].get("btx") or " ".join(x["tx"] for x in big)
        nw = len(words_of(btxt))
        nlines = sum(x.get("nl", 1) for x in big)
        body = nw > 6 or nlines > 1 and nw > 4
        need = (ref * 0.85) if ref else (BODY_CAP if body else HERO_CAP)
        if cap < need:
            k = big[0]["blk"]
            hero_bad.setdefault(k, []).append((f, cap, need, big, btxt, body))
    for k, L in hero_bad.items():
        if len(L) < max(6, int(0.4 * fps)):
            continue
        f, cap, need, big, btxt, body = L[len(L) // 2]
        bb = [min(x["b"][0] for x in big), min(x["b"][1] for x in big), max(x["b"][2] for x in big), max(x["b"][3] for x in big)]
        sev = "blocker" if cap < 0.9 * need else "warning"
        F.add(sev, "text-size", f, f / fps, f'{nm(k)} "{btxt[:40]}"',
              f"{'body' if body else 'title'} text on a text-led frame has a cap height of {100 * cap:.1f} % of the frame (needs {100 * need:.1f} %): too small to read on a phone / weaker than the style",
              bb, key=("hero", k))

    # ------------------------------------------------------------ text over text, ghosting, the same text twice
    ovl = defaultdict(list)
    for f in fids:
        r = frames[f]
        tk = {t["k"]: t for t in r.get("text", [])}
        for a, b, frac, seen, n in r.get("ov", []):
            if frac >= 0.15 and a in tk and b in tk:
                ovl[(min(a, b), max(a, b))].append((f, frac, tk[a], tk[b]))
        vis = [t for t in r.get("text", []) if t["op"] >= 0.15 and t["va"] > 0.3]
        seen_t = {}
        for t in vis:
            s = t["tx"].strip()
            if len(s) < 2 or not re.search(r"\w", s):
                continue
            if s in seen_t and seen_t[s]["blk"] != t["blk"]:
                o = seen_t[s]
                ca = ((o["b"][0] + o["b"][2]) / 2, (o["b"][1] + o["b"][3]) / 2)
                cb = ((t["b"][0] + t["b"][2]) / 2, (t["b"][1] + t["b"][3]) / 2)
                if math.hypot(ca[0] - cb[0], ca[1] - cb[1]) < 0.3 * W:
                    ovl[("dup", min(o["k"], t["k"]), max(o["k"], t["k"]))].append((f, 1.0, o, t))
            seen_t[s] = t
    for key, L in ovl.items():
        if len(L) < 2:
            continue
        f, frac, a, b = L[len(L) // 2]
        bb = [min(a["b"][0], b["b"][0]), min(a["b"][1], b["b"][1]), max(a["b"][2], b["b"][2]), max(a["b"][3], b["b"][3])]
        def trend(k, f):
            a0 = texts.get(k, {}).get(f - 2) or texts.get(k, {}).get(f - 1)
            a1 = texts.get(k, {}).get(f + 2) or texts.get(k, {}).get(f + 1)
            return 0 if not a0 or not a1 else (a1["op"] - a0["op"])
        # the same text twice, both half transparent, is always a ghost; two different texts only when one fades out as the other fades in
        ghost = [x for x in L if 0.1 < x[2]["op"] < 0.9 and 0.1 < x[3]["op"] < 0.9 and (key[0] == "dup" or trend(x[2]["k"], x[0]) * trend(x[3]["k"], x[0]) < -1e-4)]
        if key[0] == "dup":
            if ghost:
                g = ghost[len(ghost) // 2]
                F.add("blocker", "ghosting", g[0], g[0] / fps, f'{nm(a["k"])} + {nm(b["k"])} "{a["tx"][:30]}"',
                      "the same text is on screen twice, both half transparent: the old and new copies ghost through each other mid-transition", bb, key=key)
            elif any(min(x[2]["op"], x[3]["op"]) < 0.9 for x in L):
                F.add("warning", "duplicate-text", f, f / fps, f'{nm(a["k"])} + {nm(b["k"])} "{a["tx"][:30]}"', "the same text is on screen twice at once", bb, key=key)
        elif ghost:
            g = ghost[len(ghost) // 2]
            F.add("blocker", "ghosting", g[0], g[0] / fps, f'{nm(a["k"])} + {nm(b["k"])}', f'"{a["tx"][:24]}" and "{b["tx"][:24]}" ghost through each other (both half transparent, overlapping)', bb, key=key)
        else:
            F.add("blocker", "text-overlap", f, f / fps, f'{nm(a["k"])} + {nm(b["k"])}', f'"{a["tx"][:24]}" overlaps "{b["tx"][:24]}" ({100 * frac:.0f} % of the smaller one)', bb, key=key)

    # ------------------------------------------------------------ held long enough to read (per block)
    blk_frames = defaultdict(list)
    blk_txt = {}
    blk_box = {}
    for k, ser in texts.items():
        for f, t in ser.items():
            if t["op"] >= 0.5 and t["va"] >= 0.5:
                blk_frames[t["blk"]].append(f)
                blk_txt.setdefault(t["blk"], t.get("btx") or t["tx"])
                blk_box.setdefault(t["blk"], t["b"])
    for k, fl in blk_frames.items():
        for run in runs(sorted(set(fl))):
            if run[0] <= fids[0] + 1 or run[-1] >= fids[-1] - 1:
                continue
            dur = (run[-1] - run[0] + 1) / fps
            txt = blk_txt[k]
            nw = len(words_of(txt))
            need = max(1.0, nw / READ_WPS)
            if dur < 0.75 * need and dur < need - 0.25:
                F.add("blocker", "read-time", run[0], run[0] / fps, f'{nm(k)} "{txt[:40]}"', f"{nw} words held {dur:.2f} s; needs {need:.1f} s (1 s per 3 words)", blk_box[k], key=("read", k, run[0]))
            elif dur < need - 0.1:
                F.add("warning", "read-time", run[0], run[0] / fps, f'{nm(k)} "{txt[:40]}"', f"{nw} words held {dur:.2f} s; aim for {need:.1f} s", blk_box[k], key=("read", k, run[0]))
            elif len(figures_of(txt)) >= 2 and dur < FIG_HOLD - 0.1:
                F.add("warning", "read-time", run[0], run[0] / fps, f'{nm(k)} "{txt[:40]}"', f"a card with figures held {dur:.2f} s; aim for {FIG_HOLD} s", blk_box[k], key=("readfig", k, run[0]))

    # ------------------------------------------------------------ pop-ins (DOM): text, boxes, media
    def presence_series(ser, kind):
        mx_area = max((area(x["b"]) for x in ser.values()), default=1) or 1
        mx_len = max((len(x.get("tx", "")) for x in ser.values()), default=1) or 1
        out = {}
        for f, x in ser.items():
            p = x.get("op", 0) * x.get("va", 1)
            if kind in ("text", "box", "media"):
                p *= min(1.0, area(x["b"]) / mx_area) ** 0.5
            if kind == "text":
                p *= len(x.get("tx", "")) / mx_len
            out[f] = p
        return out

    def onsets(pres):
        fl = sorted(pres)
        res = []
        prev_f, prev_p = None, 0.0
        for f in fl:
            p = pres[f]
            pp = prev_p if prev_f == f - 1 else 0.0
            if pp < POP_FROM and p > POP_FROM:
                res.append((f, p))
            prev_f, prev_p = f, p
        return res

    for kind, series in (("text", texts), ("box", boxes), ("media", media)):
        for k, ser in series.items():
            pres = presence_series(ser, kind)
            for f, p in onsets(pres):
                x = ser[f]
                if kind == "media" and (x.get("ff") or x.get("tag") == "svg"):
                    continue
                if kind == "box" and area(x["b"]) < 400:
                    continue
                if kind != "text" and not near_cut(f):
                    entrances.append({"f": f, "kind": kind, "elem": nm(k), "box": x["b"]})
                elif kind == "text":
                    entrances.append({"f": f, "kind": kind, "elem": nm(k), "box": x["b"], "text": x["tx"][:40],
                                      "motion": entr_type(ser, f)})
                if f == fids[0] or near_cut(f):
                    continue
                if kind == "text" and len(x.get("tx", "").strip()) <= 2:
                    continue                     # one character of a typewriter: typing is the entrance
                nxt = pres.get(f + 1, p)
                if p >= POP_TO and not moving_after(ser, f) and nxt >= p - 0.05:
                    lab = f'{nm(k)}' + (f' "{x["tx"][:40]}"' if kind == "text" else "")
                    F.add("blocker", "pop-in", f, f / fps, lab, f"{kind} appears at once (0 -> {p:.0%} in one frame) with no eased entrance and no cut",
                          x["b"], key=("pop", k, f))

    # ------------------------------------------------------------ SVG strokes: draw-on, arrows, circles, underlines
    heads = {}
    for k, ser in strokes.items():
        anyf = ser[sorted(ser)[0]]
        all_pts = [p for p in anyf["all"] if p]
        if anyf.get("role") == "arrowhead" or (len(all_pts) >= 3 and anyf["L"] < 140 and is_v(all_pts)):
            heads[k] = ser
    for k, ser in strokes.items():
        fl = sorted(ser)
        x0 = ser[fl[len(fl) // 2]]
        role = x0.get("role", "")
        lab = nm(k)
        # circles used as highlights
        if (x0.get("circ") and not x0.get("fill") and min(x0["circ"]) >= 12 * sc) or (x0.get("closed") and not x0.get("fill") and is_circle([p for p in x0["all"] if p]) and x0["L"] > 80):
            vis = [f for f in fl if ser[f]["op"] > 0.3]
            if vis:
                f = vis[len(vis) // 2]
                F.add("blocker", "circle", f, f / fps, lab, "a circle / ring is used as a highlight: use an arrow, an outline of the real shape or a marker sweep", ser[f]["b"], key=("circ", k))
            continue
        if k in heads:
            continue
        is_arrow = role in ("arrow", "leader", "connector", "line", "route") or x0.get("me") or x0.get("tgt")
        if not is_arrow:
            continue
        # draw-on: visible drawn length over time
        Lmax = max((clip_len([p for p in ser[f]["vis"]], W, H) for f in fl), default=0)
        Lfull = max((ser[f]["L"] for f in fl), default=0)
        if Lmax < 30:
            continue
        lv = {f: clip_len(ser[f]["vis"], W, H) * ser[f]["op"] for f in fl}
        for f in fl:
            p = lv.get(f - 1, 0.0)
            if p < POP_FROM * Lmax and lv[f] >= 0.7 * Lmax and f != fids[0]:
                cutf = near_cut(f)
                drawn_whole = ser[f]["df"] >= 0.95
                why = "fades in whole" if (ser[f]["op"] < 0.95 and drawn_whole) else "appears whole"
                if cutf:
                    F.add("warning", "draw-on", f, f / fps, lab, f"{role or 'line'} is already drawn when its shot cuts in: draw it on after the cut", ser[f]["b"], key=("drawcut", k))
                else:
                    F.add("blocker", "draw-on", f, f / fps, lab, f"{role or 'line'} {why} in one frame instead of drawing on along its path", ser[f]["b"], key=("draw", k, f))
                entrances.append({"f": f, "kind": "line", "elem": lab, "box": ser[f]["b"]})
        # does the drawing happen on screen? (tip inside the frame while 2 % < drawn < 98 %)
        drawing = [f for f in fl if 0.02 < ser[f]["df"] < 0.98 and ser[f]["op"] > 0.3]
        if len(drawing) >= 3:
            entrances.append({"f": drawing[0], "kind": "line", "elem": lab, "box": ser[drawing[0]]["b"]})
            on = 0
            for f in drawing:
                vp = [p for p in ser[f]["vis"] if p]
                tip = vp[-1] if vp else None
                if tip and 8 <= tip[0] <= W - 8 and 8 <= tip[1] <= H - 8:
                    on += 1
            if on < 0.5 * len(drawing):
                f = drawing[len(drawing) // 2]
                F.add("blocker", "draw-on", f, f / fps, lab, f"{role or 'line'} draws with its tip outside the frame ({100 * (1 - on / len(drawing)):.0f} % of the draw): the viewer sees it pop in, not draw",
                      ser[f]["b"], key=("drawoff", k))
            if x0.get("me"):
                f = drawing[len(drawing) // 2]
                F.add("blocker", "arrowhead", f, f / fps, lab, "a marker arrowhead sits at the path end while the line is still drawing: the head must ride the tip", ser[f]["b"], key=("marker", k))
        # landing, crossing, label on subject: on frames where it is fully drawn
        done = [f for f in fl if ser[f]["df"] >= 0.98 and ser[f]["op"] >= 0.5]
        if not done:
            continue
        f = done[len(done) // 2]
        x = ser[f]
        pts = [p for p in x["all"] if p]
        if len(pts) < 2:
            continue
        tip = pts[-1]
        tb = x.get("tb")
        if x.get("tgt") and tb is None:
            F.add("blocker", "arrow-target", f, f / fps, lab, f"data-target \"{x['tgt']}\" matches nothing", x["b"], key=("tgtmiss", k))
        elif tb:
            d = box_dist(tip, tb)
            if d > TIP_TOL * sc:
                F.add("blocker", "arrow-target", f, f / fps, lab, f"tip lands {d:.0f} px from its target {x['tgt']}", bbox_of([x["b"], tb]), key=("tip", k))
            sh = shrink(tb, 0.08)
            n_in = sum(1 for p in pts[: int(len(pts) * 0.85)] if sh[0] <= p[0] <= sh[2] and sh[1] <= p[1] <= sh[3])
            frac_in = n_in / max(1, int(len(pts) * 0.85))
            fb = x.get("fb")
            if frac_in > 0.12 and not (fb and area(inter(fb, tb)) > 0):
                F.add("blocker", "arrow-cross", f, f / fps, lab, f"the shaft runs over its target for {100 * frac_in:.0f} % of its length: stop at the subject's edge, coming from empty space",
                      bbox_of([x["b"], tb]), key=("cross", k))
            if fb and area(inter(fb, tb)) > 0.05 * area(fb):
                F.add("blocker", "callout-space", f, f / fps, lab, "the label sits on its own subject: put callouts in empty space", bbox_of([fb, tb]), key=("lab", k))
        else:
            hitd = 1e9
            for t in frames[f].get("text", []) + frames[f].get("media", []) + frames[f].get("boxes", []):
                if t.get("ff") or t.get("tag") == "svg" or t.get("op", 0) < 0.3:
                    continue
                hitd = min(hitd, box_dist(tip, t["b"]))
            if hitd > TIP_TOL * sc * 2:
                F.add("warning", "arrow-target", f, f / fps, lab, "the arrow ends in empty space (no element at its tip); give it a data-target so the landing can be checked", x["b"], key=("tipnone", k))
        # arrowhead tangent, for a head path that meets this shaft's end
        for hk, hser in heads.items():
            h = hser.get(f)
            if not h or h["op"] < 0.3:
                continue
            hp = [p for p in h["all"] if p]
            apex = hp[len(hp) // 2]
            if math.hypot(apex[0] - tip[0], apex[1] - tip[1]) > 12 * sc:
                continue
            tan = end_tangent(pts)
            axis = math.degrees(math.atan2(apex[1] - (hp[0][1] + hp[-1][1]) / 2, apex[0] - (hp[0][0] + hp[-1][0]) / 2))
            dd = angdiff(tan, axis)
            if dd > HEAD_TAN_DEG:
                F.add("blocker", "arrowhead", f, f / fps, lab, f"arrowhead points {dd:.0f} deg off the line's end tangent", h["b"], key=("tan", k))
            # riding: is the head on the moving tip while the shaft draws?
            for g in sorted(ser):
                s2, h2 = ser[g], hser.get(g)
                if not h2 or not (0.05 < s2["df"] < 0.95) or h2["op"] < 0.3 or h2["df"] < 0.5:
                    continue
                vp = [p for p in s2["vis"] if p]
                hp2 = [p for p in h2["all"] if p]
                if vp and hp2:
                    ap = hp2[len(hp2) // 2]
                    if math.hypot(ap[0] - vp[-1][0], ap[1] - vp[-1][1]) > 20 * sc:
                        F.add("blocker", "arrowhead", g, g / fps, lab, "the arrowhead is visible away from the drawing tip: it must ride the tip", h2["b"], key=("ride", k))
                        break

    # rings (CSS circles)
    seen_r = set()
    for f in fids:
        for rg in frames[f].get("rings", []):
            if rg["k"] in seen_r or rg.get("op", 0) < 0.3:
                continue
            seen_r.add(rg["k"])
            F.add("blocker", "circle", f, f / fps, nm(rg["k"]), "a CSS ring (round border) is used as a highlight", rg["b"], key=("ring", rg["k"]))

    # underline bars: DOM bars and straight horizontal SVG lines just under a text
    for f in fids:
        r = frames[f]
        T = [t for t in r.get("text", []) if t["op"] > 0.5 and t["va"] > 0.5]
        bars = [(b["k"], b["b"]) for b in r.get("bars", []) if b.get("op", 0) > 0.5 and (b["b"][2] - b["b"][0]) > (b["b"][3] - b["b"][1])]
        for s in r.get("strokes", []):
            ap = [p for p in s["all"] if p]
            if s.get("op", 0) > 0.5 and len(ap) >= 2 and not s.get("closed") and abs(ap[0][1] - ap[-1][1]) < 4 and max(abs(p[1] - ap[0][1]) for p in ap) < 4 and abs(ap[-1][0] - ap[0][0]) > 30 and s.get("role") not in ("arrow", "arrowhead"):
                bars.append((s["k"], [min(ap[0][0], ap[-1][0]), ap[0][1] - s["w"] / 2, max(ap[0][0], ap[-1][0]), ap[0][1] + s["w"] / 2]))
        for bk, bb in bars:
            for t in T:
                if underline(bb, t["b"]):
                    F.add("blocker", "underline", f, f / fps, f'{nm(bk)} under "{t["tx"][:30]}"', "a bar under the words: mark words with a marker highlight swept behind them, not an underline",
                          bbox_of([bb, t["b"]]), key=("ul", bk))
                    break

    # plain dark boxes with default type, flat props
    for k, ser in boxes.items():
        fl = sorted(ser)
        x = ser[fl[len(fl) // 2]]
        col = parse_col(x.get("bg"))
        if not col or col[3] < 0.6 or x.get("bgi") or x.get("sh") or x.get("sh2") or x.get("bd") or x.get("cp") or x.get("rad", 0) > 16:
            continue
        if lum(col) > 0.06:
            continue
        f = fl[len(fl) // 2]
        inside = [t for t in frames[f].get("text", []) if contains(x["b"], t["b"]) and t["op"] > 0.5]
        if not inside:
            continue
        dflt = any(t.get("fst") in ("default", "failed") for t in inside)
        F.add("blocker" if dflt else "warning", "plain-box", f, f / fps, f'{nm(k)} "{inside[0]["tx"][:30]}"',
              "a plain dark rectangle behind text (no texture, shadow, border or accent shape)" + (" with a default font" if dflt else "") + ": design it in the channel's own style",
              x["b"], key=("plain", k))
    for k, ser in media.items():
        fl = sorted(ser)
        x = ser[fl[len(fl) // 2]]
        a = area(inter(x["b"], [0, 0, W, H])) / (W * H)
        if x.get("ff") or x.get("tag") not in ("img", "svg") or not (0.02 <= a <= 0.6) or x.get("op", 0) < 0.5:
            continue
        if x.get("tag") == "img" and not re.search(r"\.(png|webp|svg|gif)$", x.get("src", ""), re.I):
            continue
        if x.get("sh"):
            continue
        f = fl[len(fl) // 2]
        F.add("warning", "flat-prop", f, f / fps, nm(k) + (f' ({x.get("src")})' if x.get("src") else ""), "cut-out prop with no shadow: give it depth (contact shadow, cast shadow, lit and shaded faces)",
              x["b"], key=("flat", k))
    # squash on media and boxes holding text
    for series, kind in ((media, "media"), (boxes, "box")):
        for k, ser in series.items():
            sq = []
            for f in sorted(ser):
                a, p = ser[f], ser.get(f - 1)
                if not p or a.get("op", 0) < 0.2 or a.get("tilt", 0) > 5 or p.get("tilt", 0) > 5:
                    continue
                r1 = abs(a["sy"]) / max(abs(a["sx"]), 1e-3)
                r0 = abs(p["sy"]) / max(abs(p["sx"]), 1e-3)
                if (r1 < 0.8 or r1 > 1.25) and abs(r1 - r0) > 0.02 and min(a["b"][2] - a["b"][0], a["b"][3] - a["b"][1]) > 20:
                    sq.append(f)
            if len(sq) >= 2:
                fl_ = sorted(ser)
                a0 = ser[fl_[0]]
                sweep = all(max(abs(ser[g]["sx"]), abs(ser[g]["sy"])) > 0.97 and max(abs(ser[g]["sx"]), abs(ser[g]["sy"])) < 1.03 for g in sq) and min(abs(a0["sx"]), abs(a0["sy"])) <= 0.15
                if sweep:
                    continue                     # a marker / bar wiping on from nothing
                f = sq[len(sq) // 2]
                F.add("blocker", "squash", f, f / fps, nm(k), f"the {kind} squashes / stretches as it moves (scaleX / scaleY): move it physically instead", ser[f]["b"], key=("squash", k))

    # lines through text (computed in the page on the full geometry)
    lx = defaultdict(list)
    for f in fids:
        r = frames[f]
        tk = {t["k"]: t for t in r.get("text", [])}
        cv = r.get("cv", [])
        for kind, a, b, n in r.get("lx", []):
            if kind == "d" and a in tk and tk[a]["op"] >= 0.8:
                t = tk[a]
                halo = bool(t.get("tsh")) or t.get("tsw", 0) >= 1.5
                lx[("d", a, b)].append((f, t["tx"], t["b"], halo, nm(a)))
            elif kind == "c" and a < len(cv) and cv[a].get("a", 0) >= 0.8:
                t = cv[a]
                halo = any(o.get("k") == "T" and o.get("s") == t.get("s") for o in cv)
                lx[("c", t.get("s"), b)].append((f, t.get("s", ""), quad_box(t["q"]), halo or bool(t.get("sh")), f'canvas {t.get("cv")}'))
    for key, L in lx.items():
        if len(L) < 3:
            continue
        f, tx, bb, halo, el = L[len(L) // 2]
        F.add("warning" if halo else "blocker", "line-through-text", f, f / fps, f'{el} "{tx[:30]}"',
              "a line (coast, border, route) runs through this text" + (" (it has a halo, check it reads)" if halo else ": move the name into open space or give it a halo"), bb, key=("lx", key[0], key[1]))

    # ------------------------------------------------------------ canvas: text tracks, tilt, pop-in, read time, size
    canvas_checks(frames, fids, fps, W, H, sc, cuts, F, entrances, args)

    # ------------------------------------------------------------ text drawn into WebGL textures (text on a 3D surface)
    tex = meta.get("textures") or []
    if tex:
        sample = ", ".join(sorted({f'"{t["s"][:24]}"' for t in tex})[:8])
        F.add("warning", "tilt", fids[0], fids[0] / fps, f"{len(tex)} texts in 3D textures",
              f"text is painted into a 3D texture ({sample}...): it is seen in perspective. Fine for writing on a prop (a logbook, a sign); a label or map name must be a flat overlay pinned to its projected anchor",
              None, key=("tex",))
    return entrances


def entr_type(ser, f, span=10):
    """what kind of entrance a text makes, from its box, opacity and visible share at the onset and ~span frames later:
    slide_l / slide_r / rise / drop / scale / wipe (visible share grows: a mask wipe or a type-on) / flip / fade"""
    a = ser.get(f)
    b = next((ser[g] for g in range(f + span, f, -1) if g in ser), None)
    if not a or not b:
        return "fade"
    ca = ((a["b"][0] + a["b"][2]) / 2, (a["b"][1] + a["b"][3]) / 2)
    cb = ((b["b"][0] + b["b"][2]) / 2, (b["b"][1] + b["b"][3]) / 2)
    wa, wb = max(1, a["b"][2] - a["b"][0]), max(1, b["b"][2] - b["b"][0])
    ha, hb = max(1, a["b"][3] - a["b"][1]), max(1, b["b"][3] - b["b"][1])
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    if a.get("va", 1) < 0.8 * b.get("va", 1):
        return "wipe"
    if wa / wb > 1.12 or wa / wb < 0.88:
        return "scale"
    if ha / hb < 0.75 and abs(wa / wb - 1) < 0.1:
        return "flip"
    if abs(dx) > max(24, abs(dy)):
        return "slide_r" if dx < 0 else "slide_l"
    if abs(dy) > 24:
        return "rise" if dy < 0 else "drop"
    return "fade"


def entrance_variety(entrances, fps, F, cap=0.25):
    """no animation spam: the same text entrance twice in a row, or one type over ~25 % of the film's entrances.
    Entrances that start within 6 frames of each other are one device (a staggered list counts once)."""
    ev = sorted((e for e in entrances if e.get("kind") == "text" and e.get("motion")), key=lambda e: e["f"])
    groups = []
    for e in ev:
        if groups and e["f"] - groups[-1][-1]["f"] <= 6:
            groups[-1].append(e)
        else:
            groups.append([e])
    seq = [(g[0]["f"], g[0]["motion"], g[0]["elem"], g[0].get("text", "")) for g in groups]
    for (f0, m0, _, _), (f1, m1, el, tx) in zip(seq, seq[1:]):
        if m0 == m1:
            F.add("warning", "entrance-repeat", f1, f1 / fps, el,
                  f'the same "{m1}" entrance as the device before it ({(f1 - f0) / fps:.1f} s earlier): vary it (slide, '
                  f'scale-settle, mask wipe, type-on, pin drop, card flip, highlight sweep, split reveal)')
    if len(seq) >= 8:
        from collections import Counter
        for m, n in Counter(x[1] for x in seq).most_common():
            if n / len(seq) > cap:
                f = next(x[0] for x in seq if x[1] == m)
                F.add("blocker", "entrance-spam", f, f / fps, m,
                      f'"{m}" is {n} of {len(seq)} text entrances ({100 * n / len(seq):.0f} %, cap {100 * cap:.0f} %): '
                      'animation spam, give the devices varied entrances')
    return seq


def runs(fl):
    out, cur = [], []
    for f in fl:
        if cur and f != cur[-1] + 1:
            out.append(cur)
            cur = []
        cur.append(f)
    if cur:
        out.append(cur)
    return out


def is_v(pts):
    """a head drawn as one open path barb - tip - barb"""
    if len(pts) < 3:
        return False
    a, b = pts[0], pts[-1]
    mid = pts[len(pts) // 2]
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    h = abs((b[0] - a[0]) * (a[1] - mid[1]) - (a[0] - mid[0]) * (b[1] - a[1])) / max(d, 1e-6)
    return h > 0.3 * d and plen(pts) < 140


def is_circle(pts):
    if len(pts) < 10:
        return False
    c = np.mean(np.array(pts), axis=0)
    r = np.hypot(*(np.array(pts) - c).T)
    return r.mean() > 12 and r.std() / r.mean() < 0.12


def box_dist(p, b):
    dx = max(b[0] - p[0], 0, p[0] - b[2])
    dy = max(b[1] - p[1], 0, p[1] - b[3])
    return math.hypot(dx, dy)


def shrink(b, f):
    w, h = b[2] - b[0], b[3] - b[1]
    return [b[0] + w * f, b[1] + h * f, b[2] - w * f, b[3] - h * f]


def bbox_of(L):
    L = [b for b in L if b]
    return [min(b[0] for b in L), min(b[1] for b in L), max(b[2] for b in L), max(b[3] for b in L)]


def contains(outer, inner, tol=4):
    return outer[0] - tol <= inner[0] and outer[1] - tol <= inner[1] and inner[2] <= outer[2] + tol and inner[3] <= outer[3] + tol


def end_tangent(pts):
    e = pts[-1]
    L = 0.0
    for i in range(len(pts) - 2, -1, -1):
        L += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
        if L > 12:
            return math.degrees(math.atan2(e[1] - pts[i][1], e[0] - pts[i][0]))
    return math.degrees(math.atan2(e[1] - pts[0][1], e[0] - pts[0][0]))


def underline(bar, tb):
    bw, bh = bar[2] - bar[0], bar[3] - bar[1]
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    if bh > 14 or bw < 0.4 * tw or bw > 1.6 * tw or th < 6:
        return False
    ov = min(bar[2], tb[2]) - max(bar[0], tb[0])
    if ov < 0.6 * min(bw, tw):
        return False
    top = bar[1]
    return tb[3] - 0.25 * th <= top <= tb[3] + 0.6 * th


# --------------------------------------------------------------------------------------------- 2D canvas overlays
def canvas_checks(frames, fids, fps, W, H, sc, cuts, F, entrances, args):
    if not any(frames[f].get("cv") for f in fids):
        return
    near_cut = lambda f, w=1: any((f + d) in cuts for d in range(-w, w + 1)) or f == fids[0]
    # ---- text tracks (typing, sliding): same font, string equal or a prefix, anchor close
    tracks, live = [], []
    for f in fids:
        items = [it for it in frames[f].get("cv", []) if it.get("k") == "t" and area(inter(quad_box(it["q"]), [0, 0, W, H])) > 0]   # off-screen text is not shown
        nxt_live = []
        used = set()
        for it in items:
            box = quad_box(it["q"])
            best, bd = None, 1e9
            for tr in live:
                if id(tr) in used:
                    continue
                last = tr["items"][tr["last"]]
                if last["font"] != it["font"] or last.get("cv") != it.get("cv"):
                    continue
                s0, s1 = last["s"], it["s"]
                if not (s0 == s1 or s1.startswith(s0) or s0.startswith(s1)):
                    continue
                d = math.hypot(last["q"][0][0] - it["q"][0][0], last["q"][0][1] - it["q"][0][1])
                if d < (400 if s0 == s1 else 120) * sc and d < bd:   # the same string can slide fast
                    best, bd = tr, d
            if best is None:
                best = {"items": {}, "first": f}
                tracks.append(best)
            used.add(id(best))
            best["items"][f] = it
            best["last"] = f
            nxt_live.append(best)
        live = nxt_live
    for tr in tracks:
        fl = sorted(tr["items"])
        if not fl:
            continue
        full = max((tr["items"][f]["s"] for f in fl), key=len)
        lab = f'canvas "{full[:40]}"'
        mxl = max(len(tr["items"][f]["s"]) for f in fl) or 1
        boxes = {f: quad_box(tr["items"][f]["q"]) for f in fl}
        settled = lambda f: (f - 1) in boxes and all(abs(boxes[f][i] - boxes[f - 1][i]) <= 4.0 for i in range(4))
        # tilt
        st_t, mv_t = [], []
        for f in fl:
            it = tr["items"][f]
            if it["a"] < 0.3:
                continue
            a = abs(norm_ang(it["ang"]))
            a = min(a, abs(180 - a))
            if a >= TILT_DEG or abs(it.get("skew", 0)) >= SKEW_DEG:
                (st_t if settled(f) else mv_t).append(f)
        if len(st_t) >= 3:
            f = st_t[len(st_t) // 2]
            it = tr["items"][f]
            F.add("blocker", "tilt", f, f / fps, lab, f"canvas text is rotated {norm_ang(it['ang']):+.1f} deg" + (f", skewed {it['skew']:+.1f} deg" if abs(it.get('skew', 0)) >= SKEW_DEG else "") + ": every text, tag and card must be screen-aligned",
                  boxes[f], key=("ctilt", full))
        elif len(mv_t) >= 4:
            f = mv_t[0]
            it = tr["items"][f]
            if abs(norm_ang(it["ang"])) >= 2:
                F.add("warning", "tilt", f, f / fps, lab, f"canvas text tilts {norm_ang(it['ang']):+.1f} deg while it moves; keep it level", boxes[f], key=("ctiltm", full))
        # size
        vis = [f for f in fl if tr["items"][f]["a"] >= 0.8]
        if vis:
            f = vis[len(vis) // 2]
            px = tr["items"][f]["px"] / sc
            if px < MIN_PX_BLOCK and len(vis) >= 3:
                F.add("blocker", "text-size", f, f / fps, lab, f"text is {px:.0f} px at 1080p; unreadable on a phone", boxes[f], key=("csize", full))
            elif px < MIN_PX_WARN and len(vis) >= 3:
                F.add("warning", "text-size", f, f / fps, lab, f"text is {px:.0f} px at 1080p (aim for {MIN_PX_WARN}+)", boxes[f], key=("csize", full))
        # edge / safe area on settled frames
        cut_f = [f for f in fl if settled(f) and tr["items"][f]["a"] >= 0.8 and (boxes[f][0] < -1 or boxes[f][1] < -1 or boxes[f][2] > W + 1 or boxes[f][3] > H + 1)]
        uns = [f for f in fl if settled(f) and tr["items"][f]["a"] >= 0.8 and f not in cut_f and
               (boxes[f][0] < SAFE * W - 8 or boxes[f][1] < SAFE * H - 8 or boxes[f][2] > (1 - SAFE) * W + 8 or boxes[f][3] > (1 - SAFE) * H + 8)]
        if len(cut_f) >= 3:
            f = cut_f[len(cut_f) // 2]
            F.add("blocker", "text-cut", f, f / fps, lab, "text is cut by the frame edge while it holds still", boxes[f], key=("ccut", full))
        elif len(uns) >= 3:
            f = uns[len(uns) // 2]
            F.add("blocker", "title-safe", f, f / fps, lab, "text sits outside the title-safe area (5 %)", boxes[f], key=("csafe", full))
        # pop-in
        f0 = fl[0]
        it0 = tr["items"][f0]
        if f0 != fids[0] and not near_cut(f0):
            entrances.append({"f": f0, "kind": "text", "elem": lab, "box": boxes[f0], "text": full[:40]})
            p0 = it0["a"] * len(it0["s"]) / mxl
            moved = any(f in boxes and (abs(boxes[f][2] - boxes[f][0] - (boxes[f0][2] - boxes[f0][0])) > 0.06 * (boxes[f0][2] - boxes[f0][0] + 1) or
                                        math.hypot(boxes[f][0] - boxes[f0][0], boxes[f][1] - boxes[f0][1]) > 10) for f in range(f0 + 1, f0 + 7))
            alpha_moves = any(f in tr["items"] and abs(tr["items"][f]["a"] - it0["a"]) > 0.05 for f in range(f0 + 1, f0 + 7))
            if p0 >= POP_TO and len(it0["s"]) > 2 and not moved and not alpha_moves and not it0.get("clip"):
                F.add("blocker", "pop-in", f0, f0 / fps, lab, "text appears at once with no eased entrance and no cut", boxes[f0], key=("cpop", full, f0))
        # read time (whole track)
        for run in runs([f for f in fl if tr["items"][f]["a"] >= 0.5]):
            if run[0] <= fids[0] + 1 or run[-1] >= fids[-1] - 1:
                continue
            dur = (run[-1] - run[0] + 1) / fps
            nw = len(words_of(full))
            need = max(1.0, nw / READ_WPS)
            if dur < 0.75 * need and dur < need - 0.25:
                F.add("blocker", "read-time", run[0], run[0] / fps, lab, f"{nw} words held {dur:.2f} s; needs {need:.1f} s", boxes[run[0]], key=("cread", full, run[0]))
            elif dur < need - 0.1:
                F.add("warning", "read-time", run[0], run[0] / fps, lab, f"{nw} words held {dur:.2f} s; aim for {need:.1f} s", boxes[run[0]], key=("cread", full, run[0]))
        # default fonts
        fam = tr["items"][fl[0]].get("ff", "")
        if re.match(r"^(serif|sans-serif|monospace|arial|helvetica|times|times new roman|system-ui)$", fam, re.I):
            F.add("warning", "default-font", fl[0], fl[0] / fps, lab, f"canvas font '{fam}' is a default font", boxes[fl[0]], key=("cfont", fam))

    # ---- canvas arrows: a short head (V or triangle) whose apex meets the end of a longer stroke
    arrows = []
    for f in fids:
        cv = frames[f].get("cv", [])
        shafts = []
        for i, it in enumerate(cv):
            if it.get("k") != "s" or it.get("a", 1) < 0.2:
                continue
            for part in it["parts"]:
                p = part["p"]
                if len(p) >= 4 and not part.get("r") and plen(p) >= 50 * sc:
                    bb = quad_box(p)
                    closed = part.get("c") or math.hypot(p[0][0] - p[-1][0], p[0][1] - p[-1][1]) < 2
                    diag = math.hypot(bb[2] - bb[0], bb[3] - bb[1])
                    if closed or (diag <= 90 * sc and plen(p) > 1.6 * diag):
                        continue                 # a closed outline (card, head) or a small icon: not a shaft
                    shafts.append((i, p, it))
        heads = []
        for i, it in enumerate(cv):
            if it.get("k") not in ("s", "f"):
                continue
            for part in it["parts"]:
                p = part["p"]
                if 3 <= len(p) <= 5 and not part.get("r"):
                    bb = quad_box(p)
                    if math.hypot(bb[2] - bb[0], bb[3] - bb[1]) <= 90 * sc:
                        heads.append((i, p, it))
        for si, sp, sit in shafts:
            e = sp[-1]
            for hi, hp, hit in heads:
                if hi == si and hp is sp:
                    continue
                d = [math.hypot(q[0] - e[0], q[1] - e[1]) for q in hp]
                j = int(np.argmin(d))
                if d[j] <= 12 * sc:
                    uniq = []
                    for q in hp:
                        if all(math.hypot(q[0] - u[0], q[1] - u[1]) > 2 for u in uniq):
                            uniq.append(q)
                    if len(uniq) < 3:
                        continue
                    cx = sum(q[0] for q in uniq) / len(uniq)
                    cy = sum(q[1] for q in uniq) / len(uniq)
                    tan = end_tangent(sp)
                    # the tip is the vertex pointing away from the head's centre most nearly along the line; a head turned
                    # off the tangent (or backwards) still shows up as a large angle, a dart's notch is never picked
                    cands = [math.degrees(math.atan2(q[1] - cy, q[0] - cx)) for q in uniq if math.hypot(q[0] - cx, q[1] - cy) > 2]
                    if not cands:
                        continue
                    axis = min(cands, key=lambda a_: angdiff(a_, tan))
                    arrows.append({"f": f, "shaft": sp, "head": hp, "axis": axis, "tan": end_tangent(sp), "col": sit.get("col"), "w": sit.get("w"), "a": sit.get("a", 1)})
                    break
    # track arrows by their start point
    atr = []
    for a in arrows:
        s0 = a["shaft"][0]
        best = None
        for tr in atr:
            l = tr[-1]
            if l["f"] in (a["f"] - 1, a["f"] - 2, a["f"]) and l["col"] == a["col"] and math.hypot(l["shaft"][0][0] - s0[0], l["shaft"][0][1] - s0[1]) < 40 * sc:
                best = tr
                break
        if best is None or best[-1]["f"] == a["f"]:
            if best is None:
                atr.append([a])
            continue
        best.append(a)
    F.canvas_arrows = []
    for tr in atr:
        L = [plen(a["shaft"]) for a in tr]
        Lmax = max(L)
        lab = f"canvas arrow at {tr[0]['shaft'][0][0]:.0f},{tr[0]['shaft'][0][1]:.0f}"
        f0 = tr[0]["f"]
        entrances.append({"f": f0, "kind": "line", "elem": lab, "box": quad_box(tr[-1]["shaft"])})
        if L[0] >= 0.8 * Lmax and Lmax > 60 * sc and f0 != fids[0]:
            F.add("blocker" if not near_cut(f0) else "warning", "draw-on", f0, f0 / fps, lab, "arrow appears whole instead of drawing on along its path", quad_box(tr[0]["shaft"]), key=("cdraw", lab))
        done = [a for a, l in zip(tr, L) if l >= 0.97 * Lmax]
        if not done:
            continue
        a = done[len(done) // 2]
        dd = angdiff(a["tan"], a["axis"])
        if dd > HEAD_TAN_DEG:
            F.add("blocker", "arrowhead", a["f"], a["f"] / fps, lab, f"arrowhead points {dd:.0f} deg off the line's end tangent", bbox_of([quad_box(a["head"])]), key=("ctan", lab))
        F.canvas_arrows.append(dict(a, lab=lab))

    # ---- canvas: circles, underline rects, rotated plates, overlaps
    for f in fids:
        cv = frames[f].get("cv", [])
        texts = [(i, it, quad_box(it["q"])) for i, it in enumerate(cv) if it.get("k") == "t" and it.get("a", 0) > 0.5]
        for i, it in enumerate(cv):
            if it.get("k") == "s":
                for part in it["parts"]:
                    for arc in part.get("arcs", []):
                        if arc[4] >= 300 and min(arc[2], arc[3]) >= 12 * sc and it.get("a", 1) > 0.3:
                            F.add("blocker", "circle", f, f / fps, f"canvas {it.get('cv')}", "a stroked circle is used as a highlight: use an arrow, an outline of the real shape or a marker sweep",
                                  [arc[0] - arc[2], arc[1] - arc[3], arc[0] + arc[2], arc[1] + arc[3]], key=("ccirc", round(arc[0] / 40), round(arc[1] / 40)))
                    p = part["p"]
                    if len(p) >= 2 and not part.get("c") and abs(p[0][1] - p[-1][1]) < 4 and max(abs(q[1] - p[0][1]) for q in p) < 4 and abs(p[-1][0] - p[0][0]) > 30:
                        bb = [min(p[0][0], p[-1][0]), p[0][1] - it["w"] / 2, max(p[0][0], p[-1][0]), p[0][1] + it["w"] / 2]
                        for ti, t, tb in texts:
                            if ti < i + 40 and underline(bb, tb):
                                F.add("blocker", "underline", f, f / fps, f'canvas line under "{t["s"][:30]}"', "a bar under the words: use a marker highlight swept behind them", bbox_of([bb, tb]), key=("cul", t["s"]))
            elif it.get("k") == "r" and it.get("a", 0) > 0.5:
                rb = quad_box(it["q"])
                if (rb[3] - rb[1]) <= 14 and (rb[2] - rb[0]) > 30:
                    for ti, t, tb in texts:
                        if underline(rb, tb):
                            F.add("blocker", "underline", f, f / fps, f'canvas bar under "{t["s"][:30]}"', "a bar under the words: use a marker highlight swept behind them", bbox_of([rb, tb]), key=("cul", t["s"]))
                col = parse_col(it.get("col"))
                if col and col[3] >= 0.6 and lum(col) < 0.06 and not it.get("sh") and (rb[2] - rb[0]) > 60 and (rb[3] - rb[1]) > 30 and area(rb) < 0.6 * W * H:
                    ins = [t for ti, t, tb in texts if ti > i and contains(rb, tb)]
                    if ins:
                        F.add("warning", "plain-box", f, f / fps, f'canvas box "{ins[0]["s"][:30]}"', "a plain dark rectangle behind text (no texture, shadow or accent): design it in the channel's own style", rb, key=("cplain", ins[0]["s"]))
        # visible text over text (canvas draw order: a later opaque fill / rect / image over the lower one hides it)
        for x in range(len(texts)):
            for y in range(x + 1, len(texts)):
                i1, t1, b1 = texts[x]
                i2, t2, b2 = texts[y]
                if t1["s"] == t2["s"] or t1["s"].startswith(t2["s"]) or t2["s"].startswith(t1["s"]):
                    continue
                I = inter(b1, b2)
                if area(I) <= 0 or area(I) < 0.15 * min(area(b1), area(b2)):
                    continue
                cx, cy = (I[0] + I[2]) / 2, (I[1] + I[3]) / 2
                hidden = False
                for j in range(i1 + 1, i2):
                    o = cv[j]
                    if o.get("k") in ("r", "i") and o.get("a", 0) >= 0.9 and contains(quad_box(o["q"]), [cx, cy, cx, cy], 0):
                        hidden = True
                        break
                    if o.get("k") == "f" and o.get("a", 0) >= 0.9 and any(contains(quad_box(pp["p"]), [cx, cy, cx, cy], 0) for pp in o["parts"] if len(pp["p"]) >= 3):
                        hidden = True
                        break
                if not hidden:
                    F.add("blocker", "text-overlap", f, f / fps, f'canvas "{t1["s"][:20]}" + "{t2["s"][:20]}"', "text overlaps text", bbox_of([b1, b2]), key=("cov", t1["s"], t2["s"]))


# ------------------------------------------------------------------------------- image checks (after screenshots)
def nearest_shot(pdir, sub, f, maxd=8):
    for d in range(0, maxd + 1):
        for g in ((f - d, f + d) if d else (f,)):
            p = pdir / sub / f"{g:06d}.jpg"
            if p.exists():
                return g, p
    return None, None


def image_checks(pdir, frames, meta, F, contrast_plan):
    W, H, fps = meta["w"], meta["h"], meta["fps"]
    cache = {}

    def img(p):
        if p not in cache:
            im = cv2.imread(str(p), cv2.IMREAD_COLOR)
            cache[p] = cv2.cvtColor(im, cv2.COLOR_BGR2RGB) if im is not None else None
        return cache[p]

    # ---- contrast of text against the pixels behind it
    for item in contrast_plan:
        f = item["f"]
        g, p = nearest_shot(pdir, "bg", f, 0)
        if p is None:
            continue
        bg = img(p)
        if bg is None:
            continue
        b = [int(max(0, item["box"][0])), int(max(0, item["box"][1])), int(min(W, item["box"][2])), int(min(H, item["box"][3]))]
        if b[2] - b[0] < 4 or b[3] - b[1] < 4:
            continue
        patch = bg[b[1]:b[3], b[0]:b[2]]
        L = lum_arr(patch).ravel()
        col = parse_col(item["col"])
        if not col:
            continue
        a = col[3] * item.get("op", 1)
        mean_bg = patch.reshape(-1, 3).mean(axis=0)
        tcol = [col[i] * a + mean_bg[i] * (1 - a) for i in range(3)]
        lt = lum(tcol)
        ratios = (np.maximum(L, lt) + 0.05) / (np.minimum(L, lt) + 0.05)
        p10 = float(np.percentile(ratios, 10))
        busy = float(np.std(L))
        halo = item.get("halo")
        hcon = contrast(lt, lum(halo)) if halo else 0
        protected = hcon >= 3.0
        need = 3.0 if item["px"] >= 32 else 4.5
        lab = item["label"]
        flat = busy < 0.03
        if p10 < (1.25 if flat else 2.0) and not protected:
            F.add("blocker", "contrast", f, f / fps, lab, f"contrast {p10:.1f}:1 against its background (needs {need:.1f}:1) and no stroke, shadow or plate; background spread {busy:.2f}", item["box"], key=("con", item["key"]))
        elif p10 < (need if not flat else 2.5) and not protected:
            F.add("warning", "contrast", f, f / fps, lab, f"contrast {p10:.1f}:1 against its background (aim for {need:.1f}:1)", item["box"], key=("con", item["key"]))
        elif busy > 0.12 and not protected and p10 < 2 * need:
            F.add("warning", "contrast", f, f / fps, lab, f"text sits on a busy background (luminance spread {busy:.2f}) with no stroke, shadow or plate", item["box"], key=("busy", item["key"]))

    # ---- arrows crossing their subject (pixels): walk the shaft, compare with the empty space it starts from
    for a in getattr(F, "arrow_plan", []):
        f = a["f"]
        sub = "world" if (pdir / "world" / f"{f:06d}.jpg").exists() else "bg"
        g, p = nearest_shot(pdir, sub, f, 0)
        if p is None:
            continue
        im = img(p)
        if im is None:
            continue
        blur = cv2.GaussianBlur(im, (0, 0), 3).astype(np.float32)
        pts = densify(a["shaft"], 4)
        if len(pts) < 12:
            continue
        side = a.get("w", 4) + 5
        cols = []
        for i in range(len(pts)):
            p0 = pts[max(0, i - 1)]
            p1 = pts[min(len(pts) - 1, i + 1)]
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            n = math.hypot(dx, dy) or 1
            nx, ny = -dy / n, dx / n
            cs = []
            for s in (side, -side):
                x, y = int(round(pts[i][0] + nx * s)), int(round(pts[i][1] + ny * s))
                if 0 <= x < W and 0 <= y < H:
                    cs.append(blur[y, x])
            cols.append(np.mean(cs, axis=0) if cs else None)
        n0 = max(3, len(pts) // 6)
        start = [c for c in cols[:n0] if c is not None]
        if not start:
            continue
        ref = np.median(np.array(start), axis=0)
        endc = [c for c in cols[-n0:] if c is not None]
        if not endc:
            continue
        tip_ref = np.median(np.array(endc), axis=0)   # what the tip lands on: the subject
        if float(np.linalg.norm(tip_ref - ref)) <= 30:
            continue                                  # tip lands on the same kind of area it starts from: nothing to cross
        # over the subject = looks like what the tip lands on, not like the empty space it starts from
        sub_flags = [c is not None and float(np.linalg.norm(c - ref)) > 30 and float(np.linalg.norm(c - tip_ref)) < 30 for c in cols]
        # length of the subject run that ends at the tip (the stretch travelled over the subject before landing)
        run_len = 0
        for i in range(len(pts) - 1, n0, -1):
            if sub_flags[i]:
                run_len += 1
            elif run_len > 0 and not any(sub_flags[max(n0, i - 3):i]):
                break
        frac = run_len / max(1, len(pts) - n0)
        total = plen(pts)
        travel = frac * total
        if frac > 0.3 and travel > 60:
            F.add("blocker" if frac > 0.38 else "warning", "arrow-cross", f, f / fps, a["lab"],
                  f"the shaft runs over the subject for the last {100 * frac:.0f} % of its length ({travel:.0f} px) before its tip: start from empty space and stop at the subject's edge",
                  bbox_of([quad_box(a["shaft"])]), key=("pxcross", a["lab"]))


def densify(pts, step):
    out = []
    pts = [p for p in pts if p]
    for i in range(1, len(pts)):
        p, q = pts[i - 1], pts[i]
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / step))
        for k in range(n):
            out.append((p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n))
    if pts:
        out.append(tuple(pts[-1]))
    return out


# --------------------------------------------------------------------------------------- plan the screenshots
def plan_shots(frames, meta, F, entrances):
    fps = meta["fps"]
    fids = sorted(frames)
    want = {}

    def add(f, bg=False, world=False):
        if f not in frames:
            return
        w = want.setdefault(f, {"f": f, "bg": False, "world": False})
        w["bg"] |= bg
        w["world"] |= world
    for it in sorted(F.items, key=lambda x: SEV_ORDER[x["sev"]])[:80]:
        add(it["f"])
    for f in fids:                               # one frame per second for the overview sheet
        if f % max(1, round(fps)) == 0:
            add(f)
    # entrances: 6-frame strips (merged when they start within 6 frames)
    ent = sorted(entrances, key=lambda e: e["f"])
    merged = []
    for e in ent:
        if merged and e["f"] - merged[-1]["f"] <= 6:
            merged[-1].setdefault("also", []).append(e["elem"])
            continue
        merged.append(dict(e))
    if len(merged) > 80:
        step = len(merged) / 80
        merged = [merged[int(i * step)] for i in range(80)]
    for e in merged:
        e["strip"] = [g for g in (e["f"] - 2, e["f"], e["f"] + 2, e["f"] + 4, e["f"] + 8, e["f"] + 15) if g in frames]
        for g in e["strip"]:
            add(g)
    # contrast samples: every text block once in its settled middle, then every 3 s
    plan = []
    seen = {}
    for f in fids:
        r = frames[f]
        for t in r.get("text", []):
            if t["op"] < 0.95 or t["va"] < 0.9 or t.get("bgclip"):
                continue
            k = ("d", t["k"])
            if k in seen and f - seen[k] < 3 * fps:
                continue
            nxt = frames.get(f + 3)
            if not nxt or not any(x["k"] == t["k"] and x["b"] == t["b"] for x in nxt.get("text", [])):
                continue
            seen[k] = f
            halo = None
            m = re.search(r"(rgba?\([^)]*\))", t.get("tsh") or "")
            if t.get("tsw", 0) >= 1.5 and t.get("tsc"):
                halo = parse_col(t["tsc"])
            elif m:
                halo = parse_col(m.group(1))
            elif t.get("fsh") and "drop-shadow" in (t.get("filt") or ""):
                m2 = re.search(r"(rgba?\([^)]*\))", t.get("filt"))
                halo = parse_col(m2.group(1)) if m2 else None
            plan.append({"f": f, "key": t["k"], "box": t.get("ib") or t["b"], "col": t["col"], "op": t["op"], "px": t["fs"], "halo": halo,
                         "label": f'{F.names.get(t["k"], t["k"])} "{t["tx"][:40]}"'})
        cv = r.get("cv", [])
        for i, it in enumerate(cv):
            if it.get("k") != "t" or it.get("a", 0) < 0.95:
                continue
            k = ("c", it["s"])
            if k in seen and f - seen[k] < 3 * fps:
                continue
            if it.get("clip"):
                continue                         # clipped (being wiped on, or masked): its box is not what shows
            nxt = frames.get(f + 3)
            qb = quad_box(it["q"])
            if not nxt or not any(o.get("k") == "t" and o.get("s") == it["s"] and max(abs(u - v) for u, v in zip(quad_box(o["q"]), qb)) <= 2 for o in nxt.get("cv", [])):
                continue
            seen[k] = f
            halo = None
            if any(o.get("k") == "T" and o.get("s") == it["s"] for o in cv):
                halo = parse_col(next(o.get("col") for o in cv if o.get("k") == "T" and o.get("s") == it["s"]))
            elif it.get("sh"):
                halo = parse_col(it["sh"])
            plan.append({"f": f, "key": it["s"], "box": quad_box(it["q"]), "col": it["col"], "op": 1, "px": it["px"], "halo": halo, "label": f'canvas "{it["s"][:40]}"'})
    if len(plan) > 160:
        step = len(plan) / 160
        plan = [plan[int(i * step)] for i in range(160)]
    for p in plan:
        add(p["f"], bg=True)
    # arrows: one frame where each is fully drawn
    arrow_plan = []
    for a in getattr(F, "canvas_arrows", []):
        arrow_plan.append({"f": a["f"], "shaft": a["shaft"], "lab": a["lab"], "w": a.get("w", 4)})
        add(a["f"], world=True)
    seen_s = set()
    for f in fids:
        for s in frames[f].get("strokes", []):
            if s["k"] in seen_s or s.get("df", 0) < 0.98 or s.get("op", 0) < 0.8 or s.get("role") not in ("arrow", "leader", "connector"):
                continue
            pts = [p for p in s["all"] if p]
            if len(pts) < 2 or plen(pts) < 60:
                continue
            seen_s.add(s["k"])
            arrow_plan.append({"f": f + 2 if (f + 2) in frames else f, "shaft": pts, "lab": F.names.get(s["k"], str(s["k"])), "w": s.get("w", 4)})
            add(arrow_plan[-1]["f"], bg=True)
    F.arrow_plan = arrow_plan
    return sorted(want.values(), key=lambda w: w["f"]), plan, merged


# ------------------------------------------------------------------------------------------------- the report
def contact_sheet(pdir, out, items, W, H, fps):
    tiles = []
    for i, it in enumerate(items[:60]):
        g, p = nearest_shot(pdir, "shots", it["f"], 10)
        if p is None:
            continue
        im = cv2.imread(str(p))
        if im is None:
            continue
        b = it.get("box") or [0, 0, W, H]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        bw, bh = max(320, (b[2] - b[0]) + 140), max(180, (b[3] - b[1]) + 140)
        bw, bh = max(bw, bh * 16 / 9), max(bh, bw * 9 / 16)
        bw, bh = min(bw, W), min(bh, H)
        x0, y0 = int(min(max(0, cx - bw / 2), W - bw)), int(min(max(0, cy - bh / 2), H - bh))
        crop = im[y0:y0 + int(bh), x0:x0 + int(bw)].copy()
        sx = 480 / crop.shape[1]
        crop = cv2.resize(crop, (480, int(crop.shape[0] * sx)), interpolation=cv2.INTER_AREA)
        crop = cv2.resize(crop, (480, 270))
        kx, ky = 480 / bw, 270 / bh
        col = (40, 40, 230) if it["sev"] == "blocker" else (30, 180, 240) if it["sev"] == "warning" else (160, 160, 160)
        if it.get("box"):
            cv2.rectangle(crop, (int((b[0] - x0) * kx), int((b[1] - y0) * ky)), (int((b[2] - x0) * kx), int((b[3] - y0) * ky)), col, 2)
        cap = np.full((54, 480, 3), 24, np.uint8)
        cv2.putText(cap, f"{it['id']} {it['sev'].upper()} {fmt_t(it['t'])} {it['rule']}" + ("" if g == it["f"] else f" (~{(g - it['f']) / fps:+.2f}s)"), (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)
        cv2.putText(cap, it["elem"][:62], (6, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (230, 230, 230), 1, cv2.LINE_AA)
        tiles.append(np.vstack([crop, cap]))
    if not tiles:
        return None
    cols = 3
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    sheet = np.vstack(rows)
    cv2.imwrite(str(out), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out


RULE_HELP = {
    "tilt": "Every text box, tag, card and label is straight and screen-aligned. On a 3D table, map or document, draw the label as a flat overlay pinned to its projected anchor.",
    "pop-in": "Every graphic enters with an eased move (fade, rise, wipe, scale) unless the whole shot cuts.",
    "draw-on": "Lines, arrows, connectors and leaders draw on along their path, on screen, with the head riding the tip.",
    "arrowhead": "The arrowhead rides the drawing tip and points along the curve's end tangent.",
    "arrow-target": "Every arrow lands exactly on the thing it names (data-target).",
    "arrow-cross": "The leader starts from empty space and stops at the subject's edge, never crossing over it.",
    "callout-space": "Callout labels sit in the empty space of the frame, never over the subject.",
    "circle": "No circles or rings as highlights: arrows, outlines of the real shape, marker sweeps.",
    "underline": "Mark words with a marker sweep behind them, not a bar under them.",
    "text-size": "Text reads on a phone: at least 28 px at 1080p; a title on a text-led frame fills the frame like the reference does.",
    "contrast": "Text has contrast against what is behind it; on busy pictures it gets a stroke, a shadow or a plate.",
    "text-cut": "Nothing is cut by the frame edge.",
    "title-safe": "Text stays inside the title-safe area (5 % margins).",
    "text-overlap": "No text sits on other text.",
    "ghosting": "Two texts never ghost through each other mid-transition: one leaves before the other lands, or one covers the other.",
    "duplicate-text": "The same text is not on screen twice.",
    "read-time": "Text stays up long enough to read: 1 s per 3 words, 3.5 s for a card with figures.",
    "line-through-text": "No coastline, border or route runs through a place name.",
    "plain-box": "Cards and boxes are designed in the channel's own style, not a plain dark rectangle with default type.",
    "default-font": "Use the style's own typefaces, loaded by the page.",
    "fake-brand": "A real brand, game or product shows its real, current logo, never a made-up title typeface.",
    "flat-prop": "Props have depth: thickness, lit and shaded faces, contact shadows; nothing floats.",
    "squash": "Objects move physically (a page curls and falls); never squash them with scaleX / scaleY.",
}


def write_report(out, items, meta, project, n_frames, cuts, sheet, allowed):
    nb = sum(1 for i in items if i["sev"] == "blocker")
    nw = sum(1 for i in items if i["sev"] == "warning")
    na = sum(1 for i in items if i["sev"] == "accepted")
    L = [f"# Finish audit: {Path(project).name}", "",
         f"- Frames checked: {n_frames} at {meta['fps']} fps ({meta.get('from', 0):.2f}-{meta.get('to', meta['duration']):.2f} s of {meta['duration']:.2f} s), {meta['w']}x{meta['h']}",
         f"- Hard cuts found: {len(cuts)}",
         f"- **{nb} blocker(s), {nw} warning(s)**" + (f", {na} accepted" if na else ""),
         f"- Contact sheet: `{sheet.name}`" if sheet else "- Contact sheet: none (no screenshots)", "",
         "A blocker must be fixed before anyone sees the video. A warning is fixed or justified in `--allow` with a reason.",
         "The code checks do not replace the vision review (references/finish-review.md): run both.", ""]
    for sev in ("blocker", "warning", "accepted", "info"):
        S = [i for i in items if i["sev"] == sev]
        if not S:
            continue
        L += [f"## {sev.capitalize()}s ({len(S)})", "", "| id | time | rule | element | finding |", "|---|---|---|---|---|"]
        for i in S:
            msg = i["msg"] + (f" (accepted: {i['why']})" if i.get("why") else "")
            L.append(f"| {i['id']} | {fmt_t(i['t'])} | {i['rule']} | {i['elem'].replace('|', '/')} | {msg.replace('|', '/')} |")
        L.append("")
    rules = sorted({i["rule"] for i in items})
    if rules:
        L += ["## The rules behind these findings", ""]
        L += [f"- **{r}**: {RULE_HELP.get(r, '')}" for r in rules]
        L.append("")
    out.write_text("\n".join(L), encoding="utf-8")


# ------------------------------------------------------------------------------------------- severity policy
# Default: a blocker is only what a viewer notices (tilted boxes, pop-ins, arrows crossing or missing, circles,
# underlines, clearly unreadable main text, clipped text, overlaps, map lines through names, squash, ghosting).
# Broadcast niceties (title-safe margin, small angle errors, short shortfalls, secondary UI text) are warnings.
# --strict keeps every check at its broadcast severity.
SECONDARY_RE = re.compile(r"^\s*(reply|like|share|views?|subscribe|\d{1,2}[-/.:]\d{1,2}([-/.:]\d{2,4})?|\d+\s*(s|m|h|d|w|y|mo)\s*(ago)?)\s*$"
                          r"|\b(source|credit|courtesy|photo|image|via|getty|wikimedia|archive|iwm|©|\(c\))\b"
                          r"|^[A-Z]{2,5}\s+[A-Z]{0,4}\s*\d{2,6}$", re.I)
CORE_RULES = {"entrance-spam", "tilt", "pop-in", "draw-on", "arrow-cross", "arrow-target", "circle", "underline", "text-cut", "text-overlap",
              "ghosting", "squash", "line-through-text", "fake-brand"}


def _quoted(elem):
    m = re.search(r'"([^"]*)"', elem or "")
    return m.group(1) if m else ""


def is_secondary(it):
    txt = _quoted(it.get("elem", ""))
    return bool(txt and SECONDARY_RE.search(txt))


def apply_policy(items, strict=False):
    if strict:
        return items
    for it in items:
        if it["sev"] != "blocker":
            continue
        r, msg = it["rule"], it.get("msg", "")
        demote = False
        if r == "title-safe" or r == "default-font":
            demote = True                            # nothing is clipped / a fallback font is a warning
        elif r == "arrowhead":
            m = re.search(r"points (\d+) deg", msg)
            demote = bool(m) and int(m.group(1)) < 25
        elif r == "read-time":
            m = re.search(r"held ([\d.]+) s; (?:needs|aim for) ([\d.]+) s", msg)
            demote = bool(m) and float(m.group(1)) >= 0.6 * float(m.group(2))
        elif r == "text-size":
            if "text-led frame" not in msg:          # the absolute px rule: blocker only when tiny and not secondary
                m = re.search(r"text is (\d+) px", msg)
                demote = is_secondary(it) or not m or int(m.group(1)) >= 14
        elif r == "contrast":
            m = re.search(r"background spread ([\d.]+)", msg)
            demote = is_secondary(it) or (m is not None and float(m.group(1)) < 0.06)   # only really low contrast on busy footage
        elif r not in CORE_RULES:
            demote = True
        if demote:
            it["sev"] = "warning"
            it["msg"] = msg + " [warning by default; a blocker with --strict]"
    return items


def renumber(items):
    items.sort(key=lambda x: (SEV_ORDER[x["sev"]], x["t"]))
    for i, it in enumerate(items):
        it["id"] = ("B" if it["sev"] == "blocker" else "W" if it["sev"] == "warning" else "A" if it["sev"] == "accepted" else "I") + str(
            1 + sum(1 for j in items[:i] if j["sev"] == it["sev"]))
    return items


def rescore(paths, strict):
    """Re-apply the severity policy to saved findings.json files (no browser)."""
    worst = 0
    for p in paths:
        p = Path(p)
        d = json.loads(p.read_text(encoding="utf-8"))
        items = d["items"]
        for it in items:                             # start again from the measured severities
            if it.get("sev0"):
                it["sev"], it["msg"] = it["sev0"], it.get("msg0", it["msg"])
            else:
                it["sev0"], it["msg0"] = it["sev"], it["msg"]
        renumber(apply_policy(items, strict))
        p.write_text(json.dumps(d, indent=1), encoding="utf-8")
        nb = sum(1 for i in items if i["sev"] == "blocker")
        nw = sum(1 for i in items if i["sev"] == "warning")
        print(f"{p.parent.name}: {nb} blocker(s), {nw} warning(s)")
        for it in items:
            if it["sev"] == "blocker":
                print(f"  {it['id']:>4} {fmt_t(it['t'])} {it['rule']:<18} {it['elem'][:50]:<50} {it['msg'][:90]}")
        worst = max(worst, 1 if nb else 0)
    return worst


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?")
    ap.add_argument("--strict", action="store_true", help="broadcast thresholds: title-safe, small arrowhead errors, short reads and secondary text block too")
    ap.add_argument("--rescore", nargs="+", metavar="FINDINGS_JSON", help="re-apply the severity policy to saved findings.json files and exit")
    ap.add_argument("--out")
    ap.add_argument("--probe-dir")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--from", dest="frm", type=float)
    ap.add_argument("--to", type=float)
    ap.add_argument("--gpu", default="auto")
    ap.add_argument("--hf", help="path to the HyperFrames CLI dist folder")
    ap.add_argument("--ref-text-h", type=float, help="reference title cap height, %% of frame height (measure_text.py cards)")
    ap.add_argument("--brands", help="comma-separated brand / game / product names that must use their real logo")
    ap.add_argument("--allow", help="JSON list of {rule, match, why}: accepted findings")
    ap.add_argument("--no-shots", action="store_true", help="skip the screenshot pass (no contrast, no pixel arrow check, no crops)")
    ap.add_argument("--part", type=int, help="audit partN.html of an hf_build project (index.html is part 1); without it "
                    "every part of parts.json is audited, each into OUT/partN")
    args = ap.parse_args()
    if args.rescore:
        sys.exit(rescore(args.rescore, args.strict))
    if not args.project:
        ap.error("PROJECT is required (or use --rescore)")
    project = Path(args.project).resolve()
    out = Path(args.out).resolve() if args.out else project / "finish_audit"
    pj = project / "parts.json"
    parts = (json.loads(pj.read_text(encoding="utf-8")).get("parts") or []) if pj.exists() else []
    if args.part is None and len(parts) > 1 and not args.probe_dir:
        # index.html is part 1 only: audit every part, each in its own folder, and block if any part blocks
        worst = 0
        for p in parts:
            cmd = [sys.executable, str(Path(__file__).resolve()), str(project), "--part", str(p["part"]),
                   "--out", str(out / f"part{p['part']}"), "--fps", str(args.fps), "--gpu", args.gpu]
            for flag, v in (("--from", args.frm), ("--to", args.to), ("--hf", args.hf), ("--ref-text-h", args.ref_text_h),
                            ("--brands", args.brands), ("--allow", args.allow)):
                if v is not None:
                    cmd += [flag, str(v)]
            cmd += (["--strict"] if args.strict else []) + (["--no-shots"] if args.no_shots else [])
            print(f"== part {p['part']} ({p['file']})", flush=True)
            worst = max(worst, subprocess.run(cmd).returncode)
        print(f"finish audit, {len(parts)} parts: {'BLOCKED' if worst else 'clean'} -> {out}/partN/FINISH_AUDIT.md")
        sys.exit(worst)
    swap = None
    if args.part:
        p = next((x for x in parts if int(x["part"]) == args.part), None)
        if p is None:
            sys.exit(f"no part {args.part} in {pj}")
        if args.part != 1:
            swap = (project / "index.html").read_bytes()
            (project / "index.html").write_bytes((project / p["file"]).read_bytes())
    try:
        audit_one(project, out, args)
    finally:
        if swap is not None:
            (project / "index.html").write_bytes(swap)


def audit_one(project, out, args):
    out.mkdir(parents=True, exist_ok=True)
    pdir = Path(args.probe_dir).resolve() if args.probe_dir else out / "probe"
    if not args.probe_dir and (pdir / "frames.jsonl").exists() \
            and (project / "index.html").stat().st_mtime > (pdir / "frames.jsonl").stat().st_mtime:
        import shutil                                     # a probe of an older build: never report it again
        print(f"stale probe in {pdir} (the page is newer): probing again", flush=True)
        shutil.rmtree(pdir)
    if not (pdir / "frames.jsonl").exists():
        run_probe(project, pdir, args)
    frames, names, meta = load_probe(pdir)
    fids = sorted(frames)
    cuts = cut_frames(pdir, fids, frames, meta["w"], meta["h"])
    F = Findings()
    F.names = names
    entrances = run_checks(frames, names, meta, cuts, args, F)
    entrance_variety(entrances, meta["fps"], F)
    want, contrast_plan, strips = plan_shots(frames, meta, F, entrances)
    (out / "entrances.json").write_text(json.dumps({"fps": meta["fps"], "entrances": strips}, indent=1), encoding="utf-8")
    (out / "text_samples.json").write_text(json.dumps(contrast_plan), encoding="utf-8")
    if not args.no_shots:
        sw = pdir / "shots_wanted.json"
        have = all((pdir / "shots" / f"{w['f']:06d}.jpg").exists() and (not w["bg"] or (pdir / "bg" / f"{w['f']:06d}.jpg").exists()) for w in want)
        if not have:
            sw.write_text(json.dumps(want), encoding="utf-8")
            run_probe(project, pdir, args, shots=sw)
        image_checks(pdir, frames, meta, F, contrast_plan)
    # accepted findings
    allowed = json.loads(Path(args.allow).read_text(encoding="utf-8")) if args.allow else []
    for it in F.items:
        for a in allowed:
            if a.get("rule") in (it["rule"], "*") and (a.get("match", "") in it["elem"] or a.get("match", "") in it["msg"]):
                it["sev"], it["why"] = "accepted", a.get("why", "")
    for it in F.items:
        it["sev0"], it["msg0"] = it["sev"], it["msg"]   # measured severity, kept for --rescore
    items = renumber(apply_policy(list(F.items), args.strict))
    sheet = None if args.no_shots else contact_sheet(pdir, out / "finish_audit_sheet.jpg", items, meta["w"], meta["h"], meta["fps"])
    (out / "findings.json").write_text(json.dumps({"project": str(project), "cuts": sorted(cuts), "items": items}, indent=1), encoding="utf-8")
    write_report(out / "FINISH_AUDIT.md", items, meta, project, len(fids), cuts, sheet, allowed)
    nb = sum(1 for i in items if i["sev"] == "blocker")
    nw = sum(1 for i in items if i["sev"] == "warning")
    print(f"finish audit: {nb} blocker(s), {nw} warning(s) -> {out / 'FINISH_AUDIT.md'}")
    for it in items:
        if it["sev"] in ("blocker", "warning"):
            print(f"  {it['id']:>4} {fmt_t(it['t'])} {it['rule']:<18} {it['elem'][:50]:<50} {it['msg'][:110]}")
    if getattr(args, "part", None):
        print(f"  (part {args.part}: times are in the part, with its pre-roll; film time = time - pre-roll + part start)")
    sys.exit(1 if nb else 0)


if __name__ == "__main__":
    main()
