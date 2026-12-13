#!/usr/bin/env python3
"""
hf_build.py - the HyperFrames builder (route B): timeline + picked clips + the style's CSS -> render-ready parts.

Builds to pass the gate (references/editing-qa.md): every guard below was a defect a viewer saw in a delivered film.

    python hf_build.py TIMELINE.json --project OUT_DIR (--selection SEL.json | --picks PICKS.json --broll DIR [--clips DIR])
                       [--css style.css] [--assets DIR] [--templates DIR] [--fps 30] [--size 1920x1080]
                       [--section START END] [--part-max 60] [--part-clips 24] [--pre 3.0] [--split-min 2.8]
                       [--sfx-map map.json] [--move-limits limits.json] [--entrances rise,slide_l,...] [--seed 11]
                       [--gsap URL] [--no-ocr] [--force]

TIMELINE.json  build_timeline.py's output (shots with start / end / line / line_end + the plan's fields). Per shot:
  "type"       footage types: broll | footage | game | screen | photo | video | stock | official  (a picked clip)
               devices:       card | quote | chapter | number | image | template
  footage      "screen": true (a game / app screen: centred clip from reframe.py, locked camera: static or a push
               <= --screen-push, no pan, no shake); "overlay": {"kind": label | kword | date | place | title,
               "text": "...", "at": "word it lands on"} (or a list); "transition_in": cut | dissolve; "montage": true
  card         "title", "items": [...], "at": ["phrase item 1 lands on", ...], "place": true (place names)
  quote        "text" (each word lands as it is spoken), "bg": a selection slot name (default "bg") or none
  chapter      "n", "title", "bg"
  number       "value" ("18,000,000", "$3,000", "42 %": counts up), "label", "bg"
  image        "images": [{"file": "img/logo.png", "caption": "..."}] (or "file"), "box": [w, h] px, "shadow": true,
               "bg": "page" | a selection slot
  template     a style-pack device: "template": "D03.html" (in --templates), "vars": {...} (its data-var-* values),
               "texts": [{"text", "start", "end", "kind"}] for the read-time check
  any shot     "move": a word (zoom_in, pan_left, hold) or a analyze.py camera record; "device" + "look" (the repeat rule
               counts them; the look is written as classes on the shot and its background layer - "date-paper" ->
               .look-date-paper .look-date .look-paper - so give every look a real rule in --css: another ground,
               colour or layout, never a label alone); "sfx": false (no cue); "same_topic_next"
SELECTION     {"<shot id>": {"a": CLIP, "b": CLIP (a second clip of the same subject, for the split cut), "bg": CLIP}}
  CLIP        {"file": "clips/x.mp4" (relative to SEL.json), "kind": "video" | "photo", "in": 0.3 (preferred in-point),
               "source": "the ORIGINAL video's id or URL" (repeats are counted on it), "source_in": s of the original at
               the file's 0, "official": false, "provider", "page", "screen": false}
  --picks     source.py vision / pick / source.py verdicts picks.json instead: "pick" -> a, the first video of "fallback" -> b;
              file = --broll/<file>, or --clips/<stem>.mp4 when normalize_clips.py wrote it; source = library_video /
              page; source_in = segment_from; official = tier "official" or an official provider.
--css         the style's CSS (from the style pack: fonts, colours, sizes of .hf-* classes). A neutral default is used
              under it; the builder only sets structure and timing. --assets: copied to OUT/assets (fonts, images).

Guards (each one a gate row; a violation BLOCKS the build: exit 3, unless --force):
  clips       the window covers the on-screen time + 2-frame overlap (+ dissolve tail): the in-point moves, or the clip
              is slowed (>= 0.8x, frame-blended, a pre-made file), or the second clip / fallback is used; a clip is
              never looped and never holds its last frame (row 3)
  clean       no source cut, dissolve or black frame inside a window (source.py window; the in-point moves) (row 2)
  in-point    the first 0.6 s is not a flat lead-in and shows no big title text (source.py lead-in + OCR): the in-point moves
              forward while there is room; a shot that cannot be fixed is listed (row 14)
  text under  a shot that carries our text shows no source title / subtitle (OCR on 3 frames; another in-point) (new)
  repeats     a source window is used once; a source video at most 3 times, >= 90 s apart (official may recur at
              another moment) (row 15); a device + look at most every 90 s (row 19)
  phrase      the timeline's cuts (build_timeline.py) are kept; a split cut lands on a word (row 16)
  near-same   two consecutive footage shots whose frames at the cut look alike (grey corr >= 0.80, diff <= 22) get a
              dissolve, never a hard jump; so do two shots from the SAME source video showing the same subject at
              another framing (SigLIP >= 0.72, or ORB >= 25 matches without torch). "transition_in": "dissolve" in
              the plan forces one, "hard" forbids it (new)
  read time   every text visible >= max(0.9 s, 1 s per 3 words), place names 1.2 s, number cards 3.5 s, counted from
              the end of its entrance; runs of labels become a growing list; time is borrowed from neighbours (row 8)
  cards       a card is never cut before its last item is in and read (row 9)
  entrances   varied: never the same twice in a row, none over 25 % (row 21)
  text boxes  clip-path entrances keep a margin round the glyphs; text classes get >= 0.25em padding and
              line-height >= 1.2 (row 7)
  images      native aspect (row 17); overlay PNGs get a transparent margin (no ink on the border) (row 5); shadows baked
  looks       no grade, vignette or grain in the page: finish_film.py applies them to the joined film (rows 4, 6)
  camera      camera-rig.js (never shows a layer edge); screens locked; cards push only; whips on footage only (row 12)
  frame grid  every start snapped to the frame grid 1 ms early; each layer outlives its cut by 2 frames (row 1)

Writes OUT/: part1.html .. partN.html (index.html = part 1), each with --pre s of pre-roll (the content before the
part; for part 1 the film's last seconds) to cut away after the render (finish_film.py); assets/footage/*.mp4 (one
closed-GOP clip per window, played from 0.3 s in); parts.json; timeline.json (AS BUILT, the file to give
qa_gate.py --timeline and finish_film.py); sfx_cues.json ([name, t, dur, vol] for mix_audio.py); designed.json;
entrances.json; selection_resolved.json; build_report.json (every guard, source mix). CPU work (ffmpeg cuts,
scans) runs at low priority (BELOW_NORMAL).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("hf_build.py")
import argparse
import hashlib
import html as _html
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import build_timeline as BT  # noqa: E402

try:
    import clean_window as CW  # noqa: E402
except Exception:  # noqa: BLE001
    CW = None
try:
    import lead_in as LI  # noqa: E402
except Exception:  # noqa: BLE001
    LI = None

from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)
import sources  # noqa: E402  (the original video of a clip: the repeat rule's key)
FOOTAGE = {"broll", "footage", "game", "screen", "photo", "video", "stock", "official", "foot", "b-roll"}
DEVICES = {"card", "quote", "chapter", "number", "image", "template"}
EDUR = {"date": 0.45, "label": 0.35, "kword": 0.3, "place": 0.35, "title": 0.45}
ENTR_TYPES = ["rise", "slide_l", "slide_r", "scale_settle", "wipe", "typeon", "drop"]   # "flip" (3D) only on request:
# the finish audit blocks text seen in perspective
DEFAULT_SFX = {"whip": ["whoosh", 0.5], "date": ["whoosh", 0.45], "label": ["whoosh_soft", 0.35],
               "title": ["whoosh", 0.45], "place": ["whoosh_soft", 0.35], "kword": ["pop", 0.5], "item": ["pop", 0.45],
               "card": ["page", 0.4], "chapter": ["boom", 0.6], "quote": ["boom_low", 0.55], "number": ["boom_low", 0.5],
               "image": ["pop", 0.45], "punch": ["thud", 0.35], "dissolve": None}
MOVE_LIMITS = {"push_in": [1.6, 6.0], "pull_out": [1.2, 2.5], "pan": [1.5, 3.2], "tilt": [1.2, 2.2], "roll": [0.2, 1.0]}
WORD_MOVES = {"zoom_in": ("push_in", None), "push": ("push_in", None), "push_in": ("push_in", None),
              "zoom_out": ("pull_out", None), "pull_out": ("pull_out", None), "pan_left": ("pan", "left"),
              "pan_right": ("pan", "right"), "tilt_up": ("tilt", "up"), "tilt_down": ("tilt", "down"),
              "hold": ("static", None), "static": ("static", None), "none": ("static", None)}
BASE_CSS = """*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(W)dpx;height:%(H)dpx;overflow:hidden;background:#000}
#root{position:relative;width:%(W)dpx;height:%(H)dpx;overflow:hidden;background:#000}
.shot{position:absolute;inset:0}
.wrap{position:absolute;inset:0}
.wrap video,.wrap img.still{position:absolute;inset:0;width:100%%;height:100%%;object-fit:cover;display:block}
.cam{position:absolute;inset:0}
.hf-page{position:absolute;inset:0;background:#f1eee8}
.hf-txt{position:absolute;inset:0}
.hf-t{display:inline-block;padding:.25em .35em;line-height:1.25}
.hf-row{position:absolute;left:0;right:0;text-align:center}
.hf-label,.hf-date,.hf-title,.hf-place{font:700 96px/1.25 sans-serif;color:#fff;text-shadow:0 4px 0 rgba(0,0,0,.35)}
.hf-kword{font:800 150px/1.25 sans-serif;color:#fff;text-shadow:0 6px 0 rgba(0,0,0,.35)}
.hf-row.top{top:120px}.hf-row.mid{top:50%%;transform:translateY(-50%%)}.hf-row.low{bottom:110px}
.hf-stack{position:absolute;left:0;right:0;top:50%%;transform:translateY(-50%%);display:flex;flex-direction:column;align-items:center}
.hf-si.prev{opacity:.55}
.hf-card{position:absolute;left:12%%;right:12%%;top:14%%;bottom:14%%;display:flex;flex-direction:column;justify-content:center}
.hf-card-title{font:800 84px/1.25 sans-serif;color:#1c1b19}
.hf-items{display:flex;flex-direction:column;gap:6px;margin-top:20px}
.hf-item{font:600 64px/1.25 sans-serif;color:#1c1b19}
.hf-quote{position:absolute;left:8%%;right:8%%;top:50%%;transform:translateY(-50%%);text-align:center;font:800 110px/1.25 serif;color:#fff}
.hf-qw{display:inline-block;padding:.12em .12em}
.hf-chapter{position:absolute;left:0;right:0;top:50%%;transform:translateY(-50%%);text-align:center;color:#fff}
.hf-chapter-n{font:600 48px/1.25 sans-serif;letter-spacing:.3em}
.hf-chapter-title{font:800 120px/1.25 sans-serif}
.hf-number{position:absolute;left:0;right:0;top:34%%;height:1.4em;text-align:center;font:800 190px/1.25 sans-serif;color:#1c1b19}
.hf-number .step{position:absolute;left:0;right:0;opacity:0}
.hf-number-label{position:absolute;left:10%%;right:10%%;top:62%%;text-align:center;font:600 56px/1.25 sans-serif;color:#1c1b19}
.hf-onfoot .hf-number,.hf-onfoot .hf-number-label{color:#fff}
.hf-image{position:absolute;display:block}
.hf-caption{position:absolute;text-align:center;font:600 48px/1.25 sans-serif;color:#1c1b19}
"""
GUARD_CSS = """/* hf_build guard: text boxes never clip letters (gate row 7) */
.hf-t,.hf-si,.hf-item,.hf-qw{overflow:visible}
"""


# ------------------------------------------------------------------------------------------------------ utilities
def look_cls(look):
    """a shot's "look" as CSS classes: "date-paper" -> "look-date-paper look-date look-paper" (style each part)"""
    parts = [p for p in re.split(r"[^a-z0-9]+", str(look).lower()) if p]
    return " ".join(["look-" + "-".join(parts)] + ["look-" + p for p in parts if len(parts) > 1])


def low_priority():
    lower_self()


def sh(cmd, **kw):
    return run_low(cmd, **kw)


_PROBE = {}


def probe(path):
    """-> (duration s, width, height) of a media file (cached)"""
    path = str(path)
    if path not in _PROBE:
        o = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                "-of", "json", path], text=True).stdout
        try:
            j = json.loads(o)
            s = (j.get("streams") or [{}])[0]
            _PROBE[path] = (float(j.get("format", {}).get("duration") or 0), int(s.get("width") or 0), int(s.get("height") or 0))
        except (ValueError, KeyError):
            _PROBE[path] = (0.0, 0, 0)
    return _PROBE[path]


def grey(path, t, w=64, h=36):
    raw = sh(["ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1", "-vf",
              f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"]).stdout
    return np.frombuffer(raw[: w * h], np.uint8).reshape(h, w).astype(np.float32) if len(raw) >= w * h else None


def rgb(path, t, w=480):
    d, sw, shh = probe(path)
    h = max(2, int(round(w * (shh or 9) / (sw or 16) / 2)) * 2)
    raw = sh(["ffmpeg", "-v", "error", "-threads", "1", "-ss", f"{max(0.0, t):.3f}", "-i", str(path), "-frames:v", "1", "-vf",
              f"scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"]).stdout
    return np.frombuffer(raw[: w * h * 3], np.uint8).reshape(h, w, 3) if len(raw) >= w * h * 3 else None


_SIGLIP = {}


def same_subject(fa, fb, siglip_min, orb_min):
    """two RGB cut frames of the SAME source video: the same subject at another framing? -> (bool, why).
    SigLIP image similarity when torch + transformers are installed (the model subject_check.py already uses),
    else scale / rotation-invariant ORB matches agreeing on one similarity transform (a close-up of the same object)"""
    if fa is None or fb is None:
        return False, "no frame"
    if "m" not in _SIGLIP:
        try:
            import subject_check as _sc
            _SIGLIP["m"], _SIGLIP["p"] = _sc._load(), _sc._M.get("p")
        except Exception:  # noqa: BLE001
            _SIGLIP["m"] = None
    if _SIGLIP.get("m") is not None:
        try:
            import torch
            from PIL import Image
            with torch.no_grad():
                e = _SIGLIP["m"].get_image_features(**_SIGLIP["p"](images=[Image.fromarray(fa), Image.fromarray(fb)],
                                                                    return_tensors="pt"))
                e = e.pooler_output if hasattr(e, "pooler_output") else e
                e = torch.nn.functional.normalize(e, dim=-1).numpy()
            cos = float(e[0] @ e[1])
            return cos >= siglip_min, f"SigLIP {cos:.2f}"
        except Exception:  # noqa: BLE001
            pass
    try:
        import cv2
        orb, bf = cv2.ORB_create(800), cv2.BFMatcher(cv2.NORM_HAMMING)
        ka, da = orb.detectAndCompute(cv2.cvtColor(fa, cv2.COLOR_RGB2GRAY), None)
        kb, db = orb.detectAndCompute(cv2.cvtColor(fb, cv2.COLOR_RGB2GRAY), None)
        if da is None or db is None or len(ka) < 30 or len(kb) < 30:
            return False, "ORB: too few features"
        good = [m for m, n in (x for x in bf.knnMatch(da, db, k=2) if len(x) == 2) if m.distance < 0.75 * n.distance]
        if len(good) < 8:
            return False, f"ORB {len(good)} matches"
        pa = np.float32([ka[m.queryIdx].pt for m in good])
        pb = np.float32([kb[m.trainIdx].pt for m in good])
        M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=5.0)
        n = int(inl.sum()) if M is not None else 0
        return n >= orb_min, f"ORB {n} inliers"
    except Exception as e:  # noqa: BLE001
        return False, f"no test ({e})"


def esc(t):
    return _html.escape(str(t), quote=False)


def read_need(text, kind):
    """the read time of a text (the same rule as qa_gate.py: max(0.9 s, 1 s per 3 words); place 1.2 s; number 3.5 s)"""
    n = max(0.9, len(str(text).split()) / 3.0)
    if kind == "place":
        n = max(n, 1.2)
    if kind == "card" and re.search(r"\d", str(text)):
        n = max(n, 3.5)
    return n


# ------------------------------------------------------------------------------------------------------ OCR
_OCR = None


def ocr_boxes(img):
    """[(x0, y0, x1, y1) fractions, text] of confident text in an RGB frame, or None without rapidocr"""
    global _OCR
    if _OCR is None:
        try:
            from ocr_compat import RapidOCR
            _OCR = RapidOCR()
        except Exception:  # noqa: BLE001
            _OCR = False
    if not _OCR or img is None:
        return None
    h, w = img.shape[:2]
    res, _ = _OCR(np.ascontiguousarray(img[..., ::-1]), use_cls=False)
    out = []
    for pts, txt, conf in res or []:
        if float(conf) < 0.6 or len(str(txt).strip()) < 3:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append(((min(xs) / w, min(ys) / h, max(xs) / w, max(ys) / h), str(txt).strip()))
    return out


# ------------------------------------------------------------------------------------------------------ the builder
class Builder:
    def __init__(self, a):
        self.a = a
        self.fps = a.fps
        self.W, self.H = (int(v) for v in a.size.lower().split("x"))
        self.OVL = round(2.0 / self.fps, 3)
        self.tl_path = Path(a.timeline).resolve()
        self.T = json.loads(self.tl_path.read_text(encoding="utf-8"))
        self.P = Path(a.project).resolve()
        self.A = self.P / "assets"
        self.rng = random.Random(a.seed)
        wf = a.words or (self.tl_path.parent / self.T["words"] if self.T.get("words") else None)
        self.words = BT.load_words(wf) if wf and Path(wf).exists() else []
        self.sfx_map = dict(DEFAULT_SFX)
        if a.sfx_map:
            self.sfx_map.update(json.loads(Path(a.sfx_map).read_text(encoding="utf-8")))
        self.limits = dict(MOVE_LIMITS)
        if a.move_limits:
            self.limits.update(json.loads(Path(a.move_limits).read_text(encoding="utf-8")))
        self.entr_types = a.entrances.split(",") if a.entrances else list(ENTR_TYPES)
        self.block = defaultdict(list)       # guard -> problems (blocking)
        self.look = defaultdict(list)        # guard -> notes to look at
        self.fixed = defaultdict(list)       # guard -> what the builder changed
        self.cues, self.designed, self.entr_log = [], [], []
        self.used = defaultdict(list)        # source -> [(src_a, src_b, film_t, shot)]
        self.pre_mode = False

    # ---------------------------------------------------------------- timing helpers
    def fr(self, x):
        return round(round(x * self.fps) / self.fps, 4)

    def wt(self, s, word, nth=0):
        k, seen = BT.norm(word), 0
        for w in self.words:
            if s["start"] - 0.1 <= w["start"] < s["end"] and BT.norm(w["w"]).startswith(k) and k:
                if seen == nth:
                    return w["start"]
                seen += 1
        return None

    def phrase_t(self, s, phrase):
        toks = [BT.norm(x) for x in str(phrase).split() if BT.norm(x)]
        ws = [w for w in self.words if s["start"] - 0.1 <= w["start"] < s["end"] + 0.01]
        for i in range(len(ws)):
            if toks and all(i + j < len(ws) and BT.norm(ws[i + j]["w"]) == toks[j] for j in range(len(toks))):
                return ws[i]["start"]
        return None

    def cue(self, kind, t, dur=None):
        if self.pre_mode:
            return
        m = self.sfx_map.get(kind)
        if not m:
            return
        name, vol = (m[0], m[1]) if isinstance(m, (list, tuple)) else (m, None)
        self.cues.append([name, round(t, 3), dur, vol])

    # ---------------------------------------------------------------- shots
    def load_shots(self):
        shots = [dict(s) for s in self.T["shots"]]
        self.total = float(self.T.get("total") or shots[-1]["end"])
        for s in shots:
            s["start"], s["end"] = self.fr(float(s["start"])), self.fr(float(s["end"]))
            s["dur"] = round(s["end"] - s["start"], 4)
            t = str(s.get("type") or s.get("dev") or "footage").lower()
            s["_kind"] = "footage" if t in FOOTAGE else (t if t in DEVICES else "footage")
            ov = s.get("overlay")
            s["_ovs"] = [o for o in (ov if isinstance(ov, list) else [ov]) if isinstance(o, dict) and o.get("text")]
        if self.a.section:
            a0, a1 = self.a.section
            shots = [s for s in shots if a0 - 1e-6 <= s["start"] < a1 - 1e-6]
            if not shots:
                raise SystemExit("no shot starts inside --section")
        self.shots = shots
        self.byid = {s["id"]: s for s in shots}
        self.idx = {s["id"]: k for k, s in enumerate(shots)}

    def load_selection(self):
        a = self.a
        sel = {}
        if a.selection:
            base = Path(a.selection).resolve().parent
            raw = json.loads(Path(a.selection).read_text(encoding="utf-8"))
            for sid, v in raw.items():
                if not isinstance(v, dict) or sid.startswith("_"):
                    continue
                sel[sid] = {}
                for slot, c in v.items():
                    if isinstance(c, dict) and c.get("file"):
                        c = dict(c)
                        c["file"] = str((base / c["file"]).resolve())
                        sel[sid][slot] = c
        if a.picks:
            picks = json.loads(Path(a.picks).read_text(encoding="utf-8"))
            broll = Path(a.broll or Path(a.picks).parent).resolve()
            clips = Path(a.clips).resolve() if a.clips else None

            def entry(p):
                if not p or not p.get("file"):
                    return None
                f = (broll / p["file"]).resolve()
                if clips is not None and (clips / f"{f.parent.name}_{f.stem}.mp4").exists():
                    f = clips / f"{f.parent.name}_{f.stem}.mp4"         # normalize_clips.py: a stem shared by 2 folders
                elif clips is not None and (clips / (f.stem + ".mp4")).exists():
                    f = clips / (f.stem + ".mp4")
                if not f.exists():
                    return None
                kind = "photo" if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else "video"
                prov = str(p.get("provider") or "")
                return {"file": str(f), "kind": kind, "source": sources.source_id(p, f),
                        "_src_known": p.get("segment_from") is not None,
                        "source_in": float(p.get("segment_from") or 0.0), "provider": prov, "page": p.get("page"),
                        "official": p.get("tier") == "official" or prov.startswith("official")}
            for sid, pk in picks.items():
                if sid in sel or not isinstance(pk, dict):
                    continue
                e = entry(pk.get("pick"))
                if not e:
                    continue
                sel[sid] = {"a": e}
                for fb in pk.get("fallback") or []:
                    e2 = entry(fb)
                    if e2 and e2["kind"] == "video" and e2["source"] != e["source"]:
                        sel[sid]["b"] = e2
                        break
        for s in self.shots:                                   # a clip written in the plan itself
            if isinstance(s.get("clip"), dict) and s["clip"].get("file"):
                c = dict(s["clip"])
                c["file"] = str((self.tl_path.parent / c["file"]).resolve())
                sel.setdefault(s["id"], {})["a"] = c
        for v in sel.values():
            for c in v.values():
                c.setdefault("kind", "photo" if Path(c["file"]).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else "video")
                c.setdefault("_src_known", "source_in" in c)          # else windows compare within this file only
                c["source"] = sources.source_id(c, c["file"])         # the ORIGINAL video, whatever the file is called
                c.setdefault("source_in", 0.0)
        self.sel = sel

    # ---------------------------------------------------------------- read time: growing lists, borrowed time
    def fix_text_times(self):
        S = self.shots
        n = len(S)
        istext = lambda x: x["_kind"] == "footage" and x["_ovs"] and x["_ovs"][0].get("kind", "label") in EDUR
        i = 0
        while i < n:
            s = S[i]
            if not istext(s):
                i += 1
                continue
            k0 = s["_ovs"][0].get("kind", "label")
            j = i
            while (j + 1 < n and istext(S[j + 1]) and S[j + 1]["_ovs"][0].get("kind", "label") == k0 and k0 in ("label", "kword", "place")
                   and abs(S[j + 1]["start"] - S[j]["end"]) < 0.02):
                j += 1
            run = S[i:j + 1]
            if len(run) > 1:
                for k, x in enumerate(run):
                    x["_stack"] = [str(y["_ovs"][0]["text"]) for y in run[:k]]
                    x["_stack_n"] = len(run)
                    x["_run_last"] = run[-1]["id"]
                self.fixed["list_runs_stacked"].append([x["id"] for x in run])
            for x in run:                                       # every run shot >= 0.4 s
                if x["dur"] < 0.4 and self.idx[x["id"]] + 1 < n:
                    d = self.fr(0.4 - x["dur"] + 0.001)
                    x["end"] = self.fr(x["end"] + d)
                    S[self.idx[x["id"]] + 1]["start"] = x["end"]
                    self._redur()
            last = run[-1]
            ov = last["_ovs"][0]
            kind = ov.get("kind", "label")
            req = 0.1 + EDUR.get(kind, 0.35) + read_need(ov["text"], kind)
            self.borrow(last, req, run)
            i = j + 1
        for s in S:                                           # number cards: 3.5 s from their first step
            if s["_kind"] == "number" and s.get("value") is not None:
                self.borrow(s, 0.2 + read_need(s["value"], "card"), [s])

    def borrow(self, last, req, run):
        """lengthen a text shot to `req` s: time from the next shot (kept >= its own need, or 1 s), then the previous"""
        S, n = self.shots, len(self.shots)
        istext = lambda x: x["_kind"] == "footage" and x["_ovs"] and x["_ovs"][0].get("kind", "label") in EDUR
        deficit = req - last["dur"]
        if deficit <= 0.001:
            return
        li = self.idx[last["id"]]
        nx = S[li + 1] if li + 1 < n else None
        if nx is not None and nx["_kind"] != "chapter":
            nmin = (0.15 + EDUR.get(nx["_ovs"][0].get("kind", "label"), 0.35) + read_need(nx["_ovs"][0]["text"], "label")) \
                if istext(nx) else 1.0
            take = self.fr(max(0.0, min(deficit, nx["dur"] - nmin)))
            if take > 0:
                last["end"] = self.fr(last["end"] + take)
                nx["start"] = last["end"]
                deficit -= take
        if deficit > 0.001 and li > 0:
            pv = S[li - 1]
            take = self.fr(max(0.0, min(deficit, pv["dur"] - (0.4 if pv in run else 1.0))))
            if take > 0:
                pv["end"] = self.fr(pv["end"] - take)
                last["start"] = pv["end"]
                deficit -= take
        self._redur()
        self.fixed["text_shots_lengthened"].append(last["id"])

    def _redur(self):
        for x in self.shots:
            x["dur"] = round(x["end"] - x["start"], 4)

    # ---------------------------------------------------------------- footage pieces (split cut on a word)
    def plan_pieces(self):
        """each footage shot -> 1 or 2 pieces [{"slot", "a", "b"}]; a long shot with a second clip is cut on a word"""
        for s in self.shots:
            s["_pieces"] = []
            if s["_kind"] != "footage":
                continue
            v = self.sel.get(s["id"], {})
            if not v.get("a"):
                self.block["no_true_visual"].append(s["id"])
                continue
            a_, b_ = s["start"], s["end"]
            if v.get("b") and s["dur"] >= self.a.split_min and not s.get("no_split"):
                mid = a_ + s["dur"] / 2
                ws = [w["start"] for w in self.words if a_ + 1.2 < w["start"] < b_ - 1.2]
                m = self.fr(min(ws, key=lambda x: abs(x - mid)) - 0.04) if ws else self.fr(mid)
                ok = True
                for ov in s["_ovs"]:                               # the text must be read before the split cut
                    if a_ + 0.1 + EDUR.get(ov.get("kind", "label"), 0.35) + read_need(ov["text"], "label") > m - 0.05:
                        ok = False
                if ok and m - a_ >= 1.0 and b_ - m >= 1.0:
                    s["_pieces"] = [{"slot": "a", "a": a_, "b": m}, {"slot": "b", "a": m, "b": b_}]
                    continue
            s["_pieces"] = [{"slot": "a", "a": a_, "b": b_}]

    # ---------------------------------------------------------------- clip windows
    def _bad(self, f):
        if CW is None:
            return []
        try:
            return CW.bad_times_in(f, 0.0, None)
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _tbase(c):
        """the time base of a clip's window: the original video when its offset is known, else the file itself"""
        return "src" if c.get("_src_known") else "file:" + str(c.get("file"))

    def _overlaps(self, src, s0, s1, tb="src"):
        return [u for u in self.used[src] if u[4] == tb and s0 < u[1] - 0.05 and u[0] < s1 - 0.05]

    def fit(self, sid, slot, c, need, has_text, film_t):
        """-> {"file", "m" (in-point), "speed", "win" [s0, s1] in the clip, "notes"} or None (no fit)"""
        if c["kind"] == "photo":
            return {"file": c["file"], "m": 0.0, "speed": 1.0, "win": [0.0, need], "notes": []}
        sd = probe(c["file"])[0]
        if sd <= 0:
            return None
        bad = self._bad(c["file"])
        tol = CW.TOL if CW else 0.05
        src, off, tb = c.get("source"), float(c.get("source_in") or 0.0), self._tbase(c)
        pref = float(c.get("in", 0.3))
        step = 1.0 / self.fps

        def clean(m, ln):
            pre = min(0.3, m)
            return not any(m - pre - tol <= t <= m + ln + tol for t in bad) and not self._overlaps(src, off + m, off + m + ln, tb)
        top = sd - need - 0.05
        cands = []
        if top >= 0:
            grid = [round(k * step, 4) for k in range(int(top / step) + 1)]
            grid.sort(key=lambda m: (m < 0.3 and top >= 0.3, abs(m - pref)))
            cands = [m for m in grid if clean(m, need)]
        notes = []
        if cands:
            chosen, tried = None, []
            pick_from = []
            for m in cands:                                     # distinct tries >= 0.3 s apart
                if all(abs(m - q) >= 0.3 for q in pick_from):
                    pick_from.append(m)
                if len(pick_from) >= 6:
                    break
            for m in pick_from:
                ok, why = self.in_point_ok(c["file"], m, need, has_text)
                tried.append((m, why))
                if ok:
                    chosen = m
                    break
            if chosen is None:
                chosen = pick_from[0]
                notes.append(f"in-point: {tried[0][1]} (no better in-point in the clip; look)")
                (self.block if "source text" in tried[0][1] else self.look)["in_point"].append(f"{sid}{slot}: {tried[0][1]}")
            if abs(chosen - pref) > 0.05:
                notes.append(f"in-point moved {pref:.2f} -> {chosen:.2f} s")
            return {"file": c["file"], "m": chosen, "speed": 1.0, "win": [chosen, chosen + need], "notes": notes}
        # no clean window of the full length: the longest clean span, slowed when >= 0.8x
        pts = sorted({0.0, sd} | {t for t in bad if 0 <= t <= sd})
        best = (0.0, 0.0, 0.0)
        for p0, p1 in zip(pts, pts[1:]):
            s0, s1 = p0 + (tol + 0.02 if p0 > 0 else 0.0), p1 - (tol + 0.02 if p1 < sd else 0.05)
            for u in self._overlaps(src, -1e9, 1e9, tb):        # cut the span around windows already used
                if s0 < u[1] - off and u[0] - off < s1:
                    if u[0] - off - s0 > s1 - (u[1] - off):
                        s1 = u[0] - off
                    else:
                        s0 = u[1] - off
            if s1 - s0 > best[0]:
                best = (s1 - s0, s0, s1)
        ln, s0, s1 = best
        rate = ln / need if need > 0 else 0
        if rate >= self.a.min_speed:
            sp = min(1.0, rate)                                 # never sped up; no pre-roll (it would reach a cut)
            return {"file": c["file"], "m": s0, "speed": round(sp, 4), "win": [s0, s0 + need * sp], "nopre": True,
                    "notes": [f"slowed to {sp:.2f}x (window {need * sp:.2f} s for {need:.2f} s on screen)" if sp < 1 else
                              f"clean span {ln:.2f} s, used without pre-roll"]}
        return None

    def in_point_ok(self, f, m, need, has_text):
        """the window opens on content (no flat lead-in, no big title) and, under our text, shows no source text"""
        if LI is not None:
            try:
                r = LI.open_check(f, m)
                if r.get("weak"):
                    return False, f"flat opening ({', '.join(r.get('why') or [])})"
            except Exception:  # noqa: BLE001
                pass
        if self.a.no_ocr:
            return True, "ok"
        times = [m + 0.05] + ([m + need / 2, m + max(0.05, need - 0.1)] if has_text else [])
        for k, t in enumerate(times):
            boxes = ocr_boxes(rgb(f, t))
            if boxes is None:
                return True, "ok (no OCR installed)"
            big = [b for b in boxes if (b[0][3] - b[0][1]) >= 0.035 and (b[0][2] - b[0][0]) >= 0.08]
            if k == 0 and [b for b in big if (b[0][3] - b[0][1]) >= 0.06]:
                return False, f"a title on the first frame ('{big[0][1][:30]}')"
            if has_text and big:
                return False, f"source text under our text ('{big[0][1][:30]}')"
        return True, "ok"

    def resolve_clips(self):
        """every footage piece and every device background gets its window, in film order"""
        jobs = []
        for s in self.shots:
            for k, pc in enumerate(s["_pieces"]):
                jobs.append((s, pc, self.sel[s["id"]].get(pc["slot"]), bool(s["_ovs"]) and k == 0))
            if s["_kind"] in ("quote", "chapter", "number", "image") and s.get("bg") not in (None, "page", "none", False):
                slot = s["bg"] if isinstance(s.get("bg"), str) else "bg"
                c = self.sel.get(s["id"], {}).get(slot)
                if c:
                    pc = {"slot": slot, "a": s["start"], "b": s["end"], "bg": True}
                    s["_pieces"].append(pc)
                    jobs.append((s, pc, c, True))
                else:
                    self.look["device_bg"].append(f"{s['id']}: no clip for bg '{slot}': plain page used")
        diss = self.plan_dissolves_pre()
        for s, pc, c, has_text in jobs:
            ext = self.a.dissolve if (s["id"], pc["slot"]) in diss else 0.0
            pc["ext"] = ext
            need = round(pc["b"] - pc["a"] + ext + self.OVL, 4)
            r = self.fit(s["id"], pc["slot"], c, need, has_text, pc["a"]) if c else None
            if r is None and c is not None and pc["slot"] == "a" and self.sel[s["id"]].get("b") and len(s["_pieces"]) == 1:
                c2 = self.sel[s["id"]]["b"]                        # the second clip of the subject stands in
                r = self.fit(s["id"], "b", c2, need, has_text, pc["a"])
                if r:
                    c = c2
                    self.fixed["fallback_clip_used"].append(s["id"])
            if r is None:
                why = "no clip"
                if c:
                    bt = [round(t, 2) for t in self._bad(c["file"])]
                    why = (f"{probe(c['file'])[0]:.2f} s clip" + (f", source cuts / dissolves at {bt} s" if bt else "")
                           + (", windows of this source already used" if self.used.get(c.get("source")) else ""))
                self.block["clip_too_short"].append(f"{s['id']}{pc['slot']}: {why}; no clean window of {need:.2f} s "
                                                     f"(or of {need * self.a.min_speed:.2f} s slowed): pick a longer window or another clip")
                pc["clip"] = None
                continue
            pc["clip"], pc["fit"], pc["need"] = c, r, need
            src, off = c.get("source"), float(c.get("source_in") or 0.0)
            s0, s1 = r["win"]
            self.used[src].append((off + s0, off + s1, pc["a"], s["id"] + pc["slot"], self._tbase(c)))
            for nt in r["notes"]:
                self.fixed["clip_windows"].append(f"{s['id']}{pc['slot']}: {nt}")

    def plan_dissolves_pre(self):
        """designed dissolves from the plan ("transition_in": "dissolve" on the incoming shot) -> outgoing pieces"""
        out = set()
        for prev, s in zip(self.shots, self.shots[1:]):
            if str(s.get("transition_in", "")).lower() in ("dissolve", "fade", "crossfade") and prev["_kind"] == "footage" and prev["_pieces"]:
                out.add((prev["id"], prev["_pieces"][-1]["slot"]))
        return out

    # ---------------------------------------------------------------- cut the windows into project clips
    def cut_clips(self):
        out = self.A / "footage"
        out.mkdir(parents=True, exist_ok=True)
        g = int(round(self.fps))
        for s in self.shots:
            for pc in s["_pieces"]:
                if not pc.get("clip"):
                    continue
                c, r = pc["clip"], pc["fit"]
                if c["kind"] == "photo":
                    ext = Path(c["file"]).suffix.lower()
                    h = hashlib.md5(c["file"].encode()).hexdigest()[:8]
                    dest = out / f"{s['id']}_{pc['slot']}_{h}{ext}"
                    if not dest.exists():
                        shutil.copy(c["file"], dest)
                    pc["src"], pc["ms"] = f"assets/footage/{dest.name}", 0.0
                    continue
                m, sp, need = r["m"], r["speed"], pc["need"]
                key = f"{c['file']}|{m:.4f}|{sp}|{need:.4f}|{self.W}x{self.H}|{self.fps}"
                dest = out / f"{s['id']}_{pc['slot']}_{hashlib.md5(key.encode()).hexdigest()[:8]}.mp4"
                cover = (f"scale={self.W}:{self.H}:force_original_aspect_ratio=increase:flags=lanczos,crop={self.W}:{self.H},"
                         f"setsar=1,format=yuv420p")
                if sp >= 0.999 and not r.get("nopre"):
                    pre = min(0.3, m)
                    tail = min(0.25, max(0.0, probe(c["file"])[0] - (m + need)))
                    args = ["-ss", f"{m - pre:.4f}", "-i", c["file"], "-t", f"{pre + need + tail:.4f}",
                            "-vf", f"fps={self.fps},{cover}"]
                else:
                    pre = 0.0
                    w0, w1 = r["win"]
                    args = ["-ss", f"{w0:.4f}", "-t", f"{w1 - w0:.4f}", "-i", c["file"], "-vf",   # INPUT length: slowed out
                            f"setpts=PTS/{sp:.5f},framerate=fps={self.fps}:interp_start=0:interp_end=255:scene=100,{cover}"]
                if not dest.exists() or dest.stat().st_size < 2000 or probe(dest)[0] + 1e-3 < pre + need:
                    rr = sh(["ffmpeg", "-v", "error", "-y", *args, "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                             "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                             "-g", str(g), "-keyint_min", str(g), "-sc_threshold", "0", "-x264-params", "open-gop=0",
                             "-threads", str(self.a.threads), "-movflags", "+faststart", str(dest)], text=True, errors="replace")
                    _PROBE.pop(str(dest), None)                         # the file changed: probe it again
                    if rr.returncode:
                        self.block["clip_cut_failed"].append(f"{s['id']}{pc['slot']}: {rr.stderr.strip()[-200:]}")
                        pc["clip"] = None
                        continue
                have = probe(dest)[0]
                if have + 1e-3 < pre + need:
                    self.block["clip_too_short"].append(f"{s['id']}{pc['slot']}: cut clip {have:.2f} s < {pre + need:.2f} s")
                if CW is not None and not self.a.no_clean_check:
                    ok, why = CW.check_clip(dest, pre)
                    if not ok:
                        self.block["cut_inside_window"].append(f"{s['id']}{pc['slot']}: {why}")
                pc["src"], pc["ms"] = f"assets/footage/{dest.name}", round(pre, 3)

    # ---------------------------------------------------------------- near-identical neighbours -> dissolve
    def near_same(self):
        S = self.shots
        for prev, s in zip(S, S[1:]):
            if prev["_kind"] != "footage" or s["_kind"] != "footage" or not prev["_pieces"] or not s["_pieces"]:
                continue
            po, pi = prev["_pieces"][-1], s["_pieces"][0]
            if not po.get("src") or not pi.get("src") or po.get("ext"):
                continue
            a = grey(self.P / po["src"], po["ms"] + (po["b"] - po["a"]) - 0.04)
            b = grey(self.P / pi["src"], pi["ms"] + 0.02)
            if a is None or b is None:
                continue
            corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1]) if a.std() > 1 and b.std() > 1 else 0.0
            mad = float(np.abs(a - b).mean())
            prev["_sim_next"] = (round(corr, 3), round(mad, 1))
            if str(s.get("transition_in", "")).lower() == "hard":        # the plan wants a hard cut here
                continue
            if corr >= self.a.same_corr and mad <= self.a.same_mad:
                s["transition_in"] = "dissolve"
                self.fixed["near_same_dissolve"].append(f"{prev['id']} -> {s['id']} (corr {corr:.2f}, diff {mad:.1f})")
            elif (not self.a.no_same_subject and po.get("clip") and pi.get("clip")
                  and po["clip"].get("source") and po["clip"].get("source") == pi["clip"].get("source")):
                # the same source video on both sides: the same subject at another framing gets a dissolve too
                ok, why = same_subject(rgb(self.P / po["src"], po["ms"] + (po["b"] - po["a"]) - 0.04),
                                       rgb(self.P / pi["src"], pi["ms"] + 0.02), self.a.same_siglip, self.a.same_orb)
                if ok:
                    s["transition_in"] = "dissolve"
                    self.fixed["same_subject_dissolve"].append(f"{prev['id']} -> {s['id']} (same source, {why})")
                else:
                    self.look["same_source_cut"].append(f"{prev['id']} -> {s['id']}: same source video, cut kept ({why})")
        # the outgoing piece of every dissolve needs its tail: refit the ones that were not planned
        redo = [(p, s) for p, s in zip(S, S[1:]) if str(s.get("transition_in", "")).lower() == "dissolve"
                and p["_kind"] == "footage" and p["_pieces"] and not p["_pieces"][-1].get("ext")]
        for p, s in redo:
            pc = p["_pieces"][-1]
            c = pc.get("clip")
            if not c:
                continue
            need = round(pc["b"] - pc["a"] + self.a.dissolve + self.OVL, 4)
            src, off = c.get("source"), float(c.get("source_in") or 0.0)
            self.used[src] = [u for u in self.used[src] if u[3] != p["id"] + pc["slot"]]
            r = self.fit(p["id"], pc["slot"], c, need, False, pc["a"])
            if r is None:
                s["transition_in"] = "cut"
                r = pc["fit"]
                self.look["near_same"].append(f"{p['id']} -> {s['id']}: alike at the cut but no room for a dissolve tail")
                need = pc["need"]
            else:
                pc["ext"] = self.a.dissolve
            pc["fit"], pc["need"] = r, need
            self.used[src].append((off + r["win"][0], off + r["win"][1], pc["a"], p["id"] + pc["slot"], self._tbase(c)))
        if redo:
            self.cut_clips()

    # ---------------------------------------------------------------- entrances (no animation spam)
    def plan_entrances(self):
        users = [s for s in self.shots if s["_ovs"] or s["_kind"] in ("quote", "image", "chapter", "card", "number")]
        n_items = sum(len(s.get("items") or []) for s in users if s["_kind"] == "card")
        cap = max(1, int(0.25 * (len(users) + n_items)))   # a card's items are entrances too (the audit counts them)
        cnt, last = {k: 0 for k in self.entr_types}, None

        fam = {"typeon": "wipe"}               # the audit sees a type-on and a mask wipe as one kind (a clip reveal)

        def used(k):
            return sum(v for x, v in cnt.items() if fam.get(x, x) == fam.get(k, k))

        def pick(top=False):
            same = lambda k: last is not None and fam.get(k, k) == fam.get(last, last)
            # a top-row tag that drops in starts above the frame: the audit reads it as a wipe, and it is cut off
            types = [k for k in self.entr_types if not (top and k == "drop")] or self.entr_types
            ok = [k for k in types if not same(k) and used(k) < cap] or [k for k in types if not same(k)]
            ok.sort(key=lambda k: (used(k), self.rng.random()))
            return ok[0] if self.rng.random() < 0.6 else self.rng.choice(ok[:3])
        for s in users:
            k = pick(top=any((o.get("pos") or "mid") == "top" for o in s["_ovs"]))
            s["_entr"] = k
            cnt[k] += 1
            last = k
            if s["_kind"] == "card":
                s["_item_entr"] = []
                for _ in s.get("items") or []:
                    k = pick()
                    s["_item_entr"].append(k)
                    cnt[k] += 1
                    last = k

    def entr_props(self, kind, n=12):
        """GSAP from / to of an entrance: transform, opacity or clip-path only (never a CSS filter); the clip-path keeps
        a margin round the glyphs (descenders, accents, italics)"""
        if kind == "rise":
            return {"y": 160, "opacity": 0}, {"y": 0, "opacity": 1, "ease": "power3.out"}
        if kind == "slide_l":
            return {"x": -320, "opacity": 0}, {"x": 0, "opacity": 1, "ease": "expo.out"}
        if kind == "slide_r":
            return {"x": 320, "opacity": 0}, {"x": 0, "opacity": 1, "ease": "expo.out"}
        if kind == "scale_settle":
            return {"scale": 1.45, "opacity": 0}, {"scale": 1, "opacity": 1, "ease": "back.out(1.7)"}
        if kind in ("wipe", "typeon"):
            ease = "power2.inOut" if kind == "wipe" else f"steps({max(4, min(24, n))})"
            return {"clipPath": "inset(-35% 100% -35% -8%)"}, {"clipPath": "inset(-35% -8% -35% -8%)", "ease": ease}
        if kind == "drop":
            return {"y": -180, "opacity": 0}, {"y": 0, "opacity": 1, "ease": "back.out(1.4)"}
        return ({"rotationX": -88, "opacity": 0, "transformPerspective": 900, "transformOrigin": "50% 100%"},
                {"rotationX": 0, "opacity": 1, "ease": "back.out(1.3)"})

    # ---------------------------------------------------------------- camera records
    def move_for(self, s, piece=None):
        mv = s.get("move")
        kind = s["_kind"]
        if isinstance(mv, dict) and mv.get("main"):
            m = json.loads(json.dumps(mv))
        else:
            typ, d = WORD_MOVES.get(str(mv).lower(), (None, None)) if mv else (None, None)
            if typ is None:
                typ = "push_in" if kind != "footage" else ("static" if s.get("screen") else "push_in")
            m = {"main": {"type": typ, "rate_main": None, "easing": {"mode": "constant"}}, "overlays": [], "events": []}
            if d:
                m["main"]["dir"] = d
        mn = m.setdefault("main", {"type": "static"})
        t = mn.get("type", "static")
        if t in ("crane_3d", "dolly_3d", "orbit_3d", "truck_3d", "parallax_2_5d", "zoom_out_reveal"):
            mn["type"] = t = "push_in"                         # flat layers: 3D moves become pushes
        dur = max(0.3, (piece["b"] - piece["a"]) if piece else s["dur"])
        lim = self.limits.get(t)
        if lim:
            r = abs(mn.get("rate_main") or (lim[0] + lim[1]) / 2)
            mn["rate_main"] = round(min(max(r, lim[0]), lim[1]), 3)
        else:
            mn["rate_main"] = None
        if kind != "footage" and t not in ("push_in", "pull_out", "static"):
            mn["type"], mn["rate_main"] = "push_in", self.limits["push_in"][0]      # cards: a slow push only
        if kind != "footage" and mn.get("rate_main"):
            mn["rate_main"] = round(min(mn["rate_main"], 7.0 / dur), 3)          # <= 7 % over the shot
            mn["easing"] = {"mode": "constant"}
        up = piece and piece.get("clip") and self._upscaled(piece["clip"])
        if s.get("screen") or (piece and (piece.get("clip") or {}).get("screen")):
            total = (self.a.screen_push - 1.0) * 100
            m = {"main": {"type": "push_in" if total > 0.1 else "static", "rate_main": round(total / dur, 3) if total > 0.1 else None,
                          "easing": {"mode": "constant"}}, "overlays": [], "events": []}
            return m
        if up and mn.get("type") in ("push_in", "pull_out") and mn.get("rate_main"):
            mn["rate_main"] = round(min(mn["rate_main"], 5.0 / dur), 3)          # a 720p source: <= 1.05x
        ev = []
        for e in m.get("events") or []:
            et = e.get("type")
            if et == "whip" and kind != "footage":
                continue
            if et == "rack_focus":
                continue
            if et == "focus_pull" and (kind != "footage" or float(e.get("t") or 0) < 1.0):
                continue                                      # the media blur arrives late after a cut
            if et in ("punch_in", "punch_out", "snap_zoom_out"):
                e["total_pct"] = max(-12.0, min(12.0, e.get("total_pct") or 10))
            if et == "whip":
                e["dist"] = min(0.6, max(0.14, float(e.get("dist") or 0.3)))
            ev.append(e)
        m["events"] = ev
        m["overlays"] = [o for o in (m.get("overlays") or []) if o.get("type") in ("handheld", "constant_shake")]
        for o in m["overlays"]:
            o["amp_px"] = min(float(o.get("amp_px") or 3), 6.0 if o["type"] == "handheld" else 4.0)
        return m

    def _upscaled(self, c):
        if c.get("kind") != "video":
            return False
        _, w, h = probe(c["file"])
        return bool(w and h and (w < 0.95 * self.W or h < 0.95 * self.H)) or bool(c.get("upscaled"))

    # ---------------------------------------------------------------- HTML emission
    def T_(self, x):
        """film time -> part time, snapped to the frame grid 1 ms early (a start rounded late misses its first frame)"""
        return max(0.0, round(round((x - self.p_t0) * self.fps) / self.fps - 0.001, 4))

    def nz(self):
        self.z += 2
        return self.z

    def tw(self, sel, frm, to, t):
        self.tl.append(f'tl.fromTo("{sel}",{json.dumps(frm)},{json.dumps(to)},{self.T_(t)});')

    def tset(self, sel, props, t):
        self.tl.append(f'tl.set("{sel}",{json.dumps(props)},{self.T_(t)});')

    def camera(self, s, layers, a, b, media=None, sid=None, piece=None):
        move = self.move_for(s, piece)
        rec = {"start": self.T_(a), "dur": round(b - a, 3), "move": move,
               "layers": [{"el": el, "parts": parts, **({"cover": cv} if cv is not None else {})} for el, parts, cv in layers],
               "seed": 101 + 17 * self.idx[s["id"]] + (7 if sid and sid != s["id"] else 0), "fps": self.fps}
        if media:
            rec["media"] = media
        self.tl.append(f"CameraRig.add(tl, {json.dumps(rec)});")
        if not self.pre_mode:
            s.setdefault("_moves", []).append(move)
        for e in move.get("events", []):
            if e["type"] == "whip":
                tw_ = a if e.get("role") == "in" else b
                if not self.pre_mode:
                    self.designed.append(round(tw_, 3))
                self.cue("whip", tw_ - 0.12, 0.55)
            elif e["type"] in ("punch_in", "impact_shake"):
                self.cue("punch", a + float(e.get("t") or 0) - 0.02, 0.6)

    def shot_div(self, s, inner, cls="shot", a=None, b=None, track=1):
        a = s["start"] if a is None else a
        b = s["end"] if b is None else b
        if s.get("look"):                                   # the look is a CSS variant: .look-<name> in --css
            cls += " " + look_cls(s["look"])
        self.html.append(f'<div id="{s["id"]}x{len(self.html)}" class="clip {cls}" data-start="{self.T_(a)}" '
                         f'data-duration="{round(b - a + self.OVL, 3)}" data-track-index="{track}" style="z-index:{self.nz()}">'
                         f'{inner}</div>')

    def media(self, pc, vid, cls="foot", track=0):
        a, b = pc["a"], pc["b"] + pc.get("ext", 0.0)
        dur = round(b - a + self.OVL, 3)
        if pc["clip"]["kind"] == "photo":
            self.html.append(f'<div class="clip" id="{vid}clip" data-start="{self.T_(a)}" data-duration="{dur}" data-track-index="{track}" '
                             f'style="position:absolute;inset:0;z-index:{self.nz()}"><div class="wrap {cls}" id="{vid}w">'
                             f'<img id="{vid}v" class="still" src="{pc["src"]}"></div></div>')
            return None
        self.html.append(f'<div class="wrap {cls}" id="{vid}w" style="z-index:{self.nz()}"><video id="{vid}v" class="clip" '
                         f'src="{pc["src"]}" muted playsinline data-start="{self.T_(a)}" data-duration="{dur}" '
                         f'data-media-start="{pc["ms"]}" data-track-index="{track}"></video></div>')
        return f"#{vid}v"

    def text_rec(self, s, text, start, kind, holder=None):
        """a text for the timeline (qa_gate read_time): start = its entrance finished; holder = the shot it is logged on"""
        if self.pre_mode:
            return
        h = holder or s
        h.setdefault("_texts", []).append({"text": str(text), "start": round(start, 3), "kind": kind})

    def entrance(self, s, sel, t, dur, n=12, log=True):
        k = s.get("_entr", "rise")
        frm, to = self.entr_props(k, n)
        self.tw(sel, frm, dict(to, duration=dur), t)
        if not self.pre_mode and log:
            self.entr_log.append({"t": round(t, 3), "shot": s["id"], "type": k})
        return k

    # ---- footage with overlays
    def dev_footage(self, s, fade_in=False):
        i = s["id"]
        for k, pc in enumerate(s["_pieces"]):
            if not pc.get("src") or pc.get("bg"):
                continue
            vid = f"{i}{pc['slot']}"
            med = self.media(pc, vid, "foot")
            self.camera(s, [(f"#{vid}w", ["main", "shake"], None)], pc["a"], pc["b"] + pc.get("ext", 0.0), media=med,
                        sid=vid, piece=pc)
            if k == 0 and fade_in:
                self.tw(f"#{vid}w", {"opacity": 0}, {"opacity": 1, "duration": self.a.dissolve, "ease": "none"}, pc["a"])
            if k == 1 and not self.pre_mode:
                s["_split_at"] = pc["a"]
        if s["_ovs"]:
            self.overlays(s)

    def overlays(self, s):
        i, a, b = s["id"], s["start"], s["end"]
        ov = s["_ovs"][0]
        kind = ov.get("kind", "label")
        pos = ov.get("pos", "mid")
        txt = str(ov["text"])
        if s.get("_stack") is not None and kind in ("label", "kword", "place"):
            prev = "".join(f'<div class="hf-t hf-si hf-{kind} prev">{esc(t)}</div>' for t in s["_stack"])
            inner = f'<div class="hf-stack">{prev}<div class="hf-t hf-si hf-{kind}" id="{i}o">{esc(txt)}</div></div>'
        else:
            inner = f'<div class="hf-row {pos}"><div class="hf-t hf-{kind}" id="{i}o">{esc(txt)}</div></div>'
        self.shot_div(s, f'<div class="hf-txt" id="{i}t">{inner}</div>', "shot over")
        mv = self.move_for(s)                                  # the text shakes with the lens, never pushed
        rec = {"start": self.T_(a), "dur": round(b - a, 3), "layers": [{"el": f"#{i}t", "parts": ["shake"]}],
               "move": {"main": {"type": "static"}, "overlays": mv.get("overlays", []),
                        "events": [e for e in mv.get("events", []) if e.get("type") == "impact_shake"]},
               "seed": 7 + self.idx[i], "fps": self.fps}
        self.tl.append(f"CameraRig.add(tl, {json.dumps(rec)});")
        ed = EDUR.get(kind, 0.35)
        need = read_need(txt, "place" if kind == "place" else "label")
        last = s.get("_run_last", i) == i
        if kind == "kword" or ov.get("at"):
            w0 = ov.get("at") or next((w for w in txt.split() if len(BT.norm(w)) > 2), txt.split()[0])
            t = self.phrase_t(s, w0) or self.wt(s, w0) or (a + 0.25)
            hi = (b - need - ed - 0.02) if last else (b - 0.1 - ed)
            t = max(a + 0.05, min(t - 0.04, hi))
        else:
            t = a + 0.04
        self.entrance(s, f"#{i}o", t, ed, len(txt))
        holder = self.byid.get(s.get("_run_last", i), s)
        self.text_rec(s, txt, t + ed, "place" if kind == "place" else "label", holder)
        self.cue(kind, t - 0.06, 0.55)

    # ---- devices
    def bg_layer(self, s, cls="foot bg"):
        """a device's footage background (its own window, counted for repeats), or None"""
        pc = next((p for p in s["_pieces"] if p.get("bg") and p.get("src")), None)
        if not pc:
            return None
        vid = f"{s['id']}g"
        if s.get("look"):
            cls += " " + look_cls(s["look"])
        med = self.media(pc, vid, cls)
        self.camera(s, [(f"#{vid}w", ["main", "shake"], None)], pc["a"], pc["b"], media=med, sid=vid, piece=pc)
        return vid

    def dev_card(self, s):
        i, a, b = s["id"], s["start"], s["end"]
        items = [str(x) for x in s.get("items") or []]
        kind = "place" if s.get("place") else "label"
        rows = "".join(f'<div class="hf-t hf-item" id="{i}i{k}">{esc(t)}</div>' for k, t in enumerate(items))
        title = f'<div class="hf-t hf-card-title" id="{i}h">{esc(s["title"])}</div>' if s.get("title") else ""
        self.shot_div(s, f'<div class="cam" id="{i}c"><div class="hf-page"></div><div class="hf-card" id="{i}k">{title}'
                         f'<div class="hf-items">{rows}</div></div></div>')
        self.camera(s, [(f"#{i}c", ["main", "shake"], True)], a, b)
        if title:
            self.entrance(s, f"#{i}h", a + 0.08, 0.4, len(str(s["title"])))
            self.text_rec(s, s["title"], a + 0.48, "label")
        times = s.get("_item_t") or []
        ie = s.get("_item_entr") or []
        for k, t in enumerate(times):
            if k < len(ie):                                    # its own entrance from the variety plan
                frm, to = self.entr_props(ie[k], len(items[k]))
                self.tw(f"#{i}i{k}", frm, dict(to, duration=0.3), t)
                if not self.pre_mode:
                    self.entr_log.append({"t": round(t, 3), "shot": s["id"], "type": ie[k], "item": k})
            else:
                self.tw(f"#{i}i{k}", {"opacity": 0, "x": -30}, {"opacity": 1, "x": 0, "duration": 0.3, "ease": "power3.out"}, t)
            self.text_rec(s, items[k], t + 0.3, kind)
            self.cue("item", t, 0.3)
        if not self.pre_mode:
            s["_builds"] = [round(t, 3) for t in times]
        self.cue("card", a, 1.0)

    def plan_card_items(self):
        """item entrance times: on their spoken phrase, else a cascade; the last item must be in and read before the
        cut: compress the cascade, then borrow time from the next shot, else block"""
        for s in self.shots:
            if s["_kind"] != "card":
                continue
            items = [str(x) for x in s.get("items") or []]
            if not items:
                s["_item_t"] = []
                continue
            kind = "place" if s.get("place") else "label"
            at = s.get("at") or []
            t0 = s["start"] + (0.55 if s.get("title") else 0.2)
            ts = []
            for k in range(len(items)):
                t = self.phrase_t(s, at[k]) if k < len(at) and at[k] else None
                t = t if t is not None else t0 + 0.55 * k
                ts.append(max(t0 + 0.12 * k, t, ts[-1] + 0.12 if ts else 0))
            need_last = read_need(items[-1], kind)
            # every item read before the cut: the latest item that still fits
            def late(ts_):
                return max(t + 0.3 + read_need(items[k], kind) for k, t in enumerate(ts_)) - s["end"]
            over = late(ts)
            if over > 0:
                room = s["end"] - 0.3 - need_last - t0
                step = max(0.12, min(0.55, room / max(1, len(items) - 1))) if len(items) > 1 else 0
                ts = [min(t, t0 + step * k) for k, t in enumerate(ts)]
                over = late(ts)
                if over <= 0:
                    self.fixed["card_cascade_compressed"].append(s["id"])
            if over > 0:
                k = self.idx[s["id"]]
                nx = self.shots[k + 1] if k + 1 < len(self.shots) else None
                if nx is not None and nx["_kind"] != "chapter" and nx["dur"] - over >= 1.0:
                    d = self.fr(over + 0.02)
                    s["end"] = self.fr(s["end"] + d)
                    nx["start"] = s["end"]
                    self._redur()
                    for pc in nx.get("_pieces") or []:
                        if pc["a"] < nx["start"]:
                            pc["a"] = nx["start"]
                    self.fixed["card_lengthened"].append(f"{s['id']} +{d:.2f} s")
                    over = 0
            if over > 0:
                self.block["card_build"].append(f"{s['id']}: the last item needs {over:.2f} s more than the shot has "
                                                f"(fewer items, or a longer line)")
            s["_item_t"] = ts

    def dev_quote(self, s):
        i, a, b = s["id"], s["start"], s["end"]
        self.bg_layer(s, "foot bg quotebg")
        words = str(s.get("text", s.get("line", ""))).split()
        q = " ".join(f'<span class="hf-qw" id="{i}w{k}">{esc(w)}</span>' for k, w in enumerate(words))
        self.shot_div(s, f'<div class="hf-txt" id="{i}t"><div class="hf-quote" id="{i}q">{q}</div></div>', "shot over")
        sw = [w for w in self.words if a - 0.1 <= w["start"] < b + 0.01]
        t0q = self.phrase_t(s, " ".join(words[:2])) or (sw[0]["start"] if sw else a)
        sw = [w for w in sw if w["start"] >= t0q - 0.01]
        spoken, j = [], 0
        for w in words:
            k = BT.norm(w)
            while j < len(sw) and BT.norm(sw[j]["w"]) != k:
                j += 1
            spoken.append(sw[j]["start"] if j < len(sw) else None)
            j += 1
        frm, to = self.entr_props(s.get("_entr", "rise"), 6)
        first = None
        for k in range(len(words)):
            t = spoken[k] if all(spoken) else a + 0.06 + 0.12 * k
            t = max(a + 0.04, min(t - 0.05, b - 0.6))
            first = t if first is None else first
            self.tw(f"#{i}w{k}", frm, dict(to, duration=0.36), t)
        if not self.pre_mode:
            self.entr_log.append({"t": round(a, 3), "shot": i, "type": s.get("_entr", "rise")})
        self.text_rec(s, " ".join(words), (first or a) + 0.36, "label")
        self.tw(f"#{i}q", {"scale": 1.0}, {"scale": 1.04, "duration": round(b - a, 3), "ease": "none"}, a)
        if not self.pre_mode:
            self.designed.append(round(a, 3))
        self.cue("quote", a, 1.6)

    def dev_chapter(self, s):
        i, a, b = s["id"], s["start"], s["end"]
        bg = self.bg_layer(s, "foot bg chapterbg")
        inner = "" if bg else f'<div class="cam" id="{i}c"><div class="hf-page chapter-page"></div></div>'
        inner += (f'<div class="hf-txt" id="{i}t"><div class="hf-chapter" id="{i}h">'
                  + (f'<div class="hf-t hf-chapter-n">{esc(s.get("label", "CHAPTER"))} {esc(s.get("n", ""))}</div>' if s.get("n") else "")
                  + f'<div class="hf-t hf-chapter-title">{esc(s.get("title", ""))}</div></div></div>')
        self.shot_div(s, inner, "shot over" if bg else "shot")
        if not bg:
            self.camera(s, [(f"#{i}c", ["main"], True)], a, b)
        self.entrance(s, f"#{i}h", a + 0.1, 0.45, len(str(s.get("title", ""))))
        self.text_rec(s, f"{s.get('n', '')} {s.get('title', '')}".strip(), a + 0.55, "label")
        self.tw(f"#{i}h", {"opacity": 1}, {"opacity": 0, "duration": 0.22, "ease": "power2.in"}, b - 0.24)
        if not self.pre_mode:
            self.designed.append(round(a, 3))
        self.cue("chapter", a + 0.05, 1.8)

    def steps(self, val, n=14):
        m = re.match(r"^([^\d]*)([\d,\.]+)(.*)$", str(val))
        if not m:
            return [str(val)]
        pre, num, suf = m.groups()
        dec = len(num.split(".")[1]) if "." in num else 0
        target = float(num.replace(",", ""))
        out = []
        for k in range(1, n + 1):
            x = target * (1 - (1 - k / n) ** 3)
            sx = f"{x:,.{dec}f}" if "," in num else f"{x:.{dec}f}"
            out.append(pre + sx + suf)
        out[-1] = str(val)
        return out

    def dev_number(self, s):
        """a count-up as pre-rendered steps (no onUpdate: HyperFrames seeks with events off)"""
        i, a, b = s["id"], s["start"], s["end"]
        bg = self.bg_layer(s, "foot bg numberbg")
        st = self.steps(s.get("value", ""))
        # every step but the last is a frame of the count (data-role="countup": the finish audit reads the count as one
        # text, not as many pop-ins); the last one is the number that is read
        sp = "".join(f'<span class="hf-t step" id="{i}s{k}"' + (' data-role="countup"' if k < len(st) - 1 else "")
                     + f'>{esc(v)}</span>' for k, v in enumerate(st))
        text = (f'<div class="hf-number" id="{i}n">{sp}</div>'
                + (f'<div class="hf-t hf-number-label" id="{i}lb">{esc(s["label"])}</div>' if s.get("label") else ""))
        if bg:
            self.shot_div(s, f'<div class="hf-txt hf-onfoot" id="{i}t">{text}</div>', "shot over")
        else:
            self.shot_div(s, f'<div class="cam" id="{i}c"><div class="hf-page"></div>{text}</div>')
            self.camera(s, [(f"#{i}c", ["main", "shake"], True)], a, b)
        t0, dt = a + 0.15, 0.05
        for k in range(len(st)):
            if k == len(st) - 1 and k:                    # the read number eases in over the last count frame
                self.tw(f"#{i}s{k}", {"opacity": 0}, {"opacity": 1, "duration": 0.15, "ease": "power1.out"}, t0 + k * dt)
                self.tset(f"#{i}s{k - 1}", {"opacity": 0}, t0 + k * dt + 0.15)
                continue
            self.tset(f"#{i}s{k}", {"opacity": 1}, t0 + k * dt)
            if k:
                self.tset(f"#{i}s{k - 1}", {"opacity": 0}, t0 + k * dt)
        self.entrance(s, f"#{i}n", t0, 0.5, len(str(s.get("value", ""))))
        self.text_rec(s, s.get("value", ""), t0, "card")         # read from its first step: the count-up is read too
        if s.get("label"):
            self.tw(f"#{i}lb", {"opacity": 0, "y": 20}, {"opacity": 1, "y": 0, "duration": 0.4, "ease": "power2.out"}, t0 + 0.5)
            self.text_rec(s, s["label"], t0 + 0.9, "label")
        self.cue("number", a + 0.1, 1.6)

    def prep_image(self, src, shadow=False):
        """a project copy of an image: a PNG with alpha gets a transparent margin (ink on the border shows as a cut
        edge / box) and, with shadow, a soft shadow baked in (no CSS filter in the page) -> (rel path, w, h)"""
        from PIL import Image, ImageFilter
        src = Path(src)
        if not src.is_absolute():
            src = (self.tl_path.parent / src).resolve()
        dst = self.A / "img" / (hashlib.md5(f"{src}|{shadow}".encode()).hexdigest()[:8] + "_" + src.stem + ".png")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            im = Image.open(src)
            has_alpha = im.mode in ("RGBA", "LA") or "transparency" in im.info
            im = im.convert("RGBA")
            if has_alpha:
                a = np.array(im)[..., 3]
                if max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max()) > 8 or shadow:
                    pad = max(16, int(0.03 * max(im.size)))
                    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
                    if shadow:
                        r = max(4, int(0.025 * max(im.size)))
                        al = im.getchannel("A").point(lambda v: int(v * 0.42))
                        shd = Image.new("RGBA", out.size, (0, 0, 0, 0))
                        shd.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (pad, pad + r), al)
                        out.alpha_composite(shd.filter(ImageFilter.GaussianBlur(r)))
                    out.alpha_composite(im, (pad, pad))
                    im = out
            im.save(dst)
        from PIL import Image as _I
        with _I.open(dst) as im:
            w, h = im.size
        if not self.pre_mode:
            al = np.array(_I.open(dst).convert("RGBA"))[..., 3].astype(np.float32)
            edge = np.concatenate([al[:4].ravel(), al[-4:].ravel(), al[:, :4].ravel(), al[:, -4:].ravel()]).mean()
            if edge > 2 and (_I.open(src).mode in ("RGBA", "LA")):
                self.block["image_border"].append(f"{src.name}: outer 4 px mean alpha {edge:.1f} > 2")
        return f"assets/img/{dst.name}", w, h

    def dev_image(self, s):
        i, a, b = s["id"], s["start"], s["end"]
        imgs = s.get("images") or ([{"file": s["file"], "caption": s.get("caption")}] if s.get("file") else [])
        bg = self.bg_layer(s, "foot bg imagebg")
        n = max(1, len(imgs))
        bw, bh = s.get("box") or [int(self.W * (0.68 if n == 1 else 0.38)), int(self.H * (0.62 if n == 1 else 0.48))]
        gap = int(self.W * 0.06)
        xs = [self.W / 2] if n == 1 else [self.W / 2 + (k - (n - 1) / 2) * (bw + gap) for k in range(n)]
        parts = ""
        for k, im in enumerate(imgs):
            rel, w, h = self.prep_image(im["file"], shadow=bool(s.get("shadow")))
            sc = min(bw / w, bh / h)                           # contain: one scale for both sides (native aspect)
            pw, ph = round(w * sc), round(h * sc)
            if abs((pw / ph) / (w / h) - 1) > 0.01 and not self.pre_mode:
                self.block["aspect"].append(f"{s['id']}: {rel} {pw}x{ph} vs {w}x{h}")
            x0, y0 = round(xs[k] - pw / 2), round(self.H / 2 - ph / 2 - (40 if im.get("caption") else 0))
            parts += f'<img class="hf-image" id="{i}m{k}" src="{rel}" style="left:{x0}px;top:{y0}px;width:{pw}px;height:{ph}px">'
            if im.get("caption"):
                parts += (f'<div class="hf-t hf-caption" id="{i}cp{k}" style="left:{round(xs[k] - bw / 2)}px;width:{bw}px;'
                          f'top:{y0 + ph + 16}px">{esc(im["caption"])}</div>')
        if bg:
            self.shot_div(s, f'<div class="hf-txt" id="{i}t">{parts}</div>', "shot over")
        else:
            self.shot_div(s, f'<div class="cam" id="{i}c"><div class="hf-page"></div>{parts}</div>')
            self.camera(s, [(f"#{i}c", ["main", "shake"], True)], a, b)
        for k, im in enumerate(imgs):
            t = a + 0.1 + 0.35 * k
            if k < len(s.get("at") or []) and s["at"][k]:
                t = max(t, (self.phrase_t(s, s["at"][k]) or t) - 0.05)
            self.entrance(s, f"#{i}m{k}", t, 0.4, log=(k == 0))
            if im.get("caption"):
                self.tw(f"#{i}cp{k}", {"opacity": 0, "y": 20}, {"opacity": 1, "y": 0, "duration": 0.35, "ease": "power2.out"}, t + 0.15)
                self.text_rec(s, im["caption"], t + 0.5, "label")
            self.cue("image", t, 0.3)

    def dev_template(self, s):
        """a style-pack device: the sub-composition is copied into compositions/ and hosted with its variables"""
        i, a, b = s["id"], s["start"], s["end"]
        tdir = Path(self.a.templates).resolve() if self.a.templates else self.tl_path.parent
        src = tdir / s["template"]
        if not src.exists():
            self.block["template_missing"].append(f"{i}: {src}")
            return
        dst = self.P / "compositions" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            shutil.copy(src, dst)
        name = re.sub(r"[^a-zA-Z0-9_-]", "_", src.stem)
        vals = json.dumps(s.get("vars") or {}).replace("'", "&#39;")
        self.html.append(f'<div id="{i}d" class="clip" data-composition-id="{name}" data-composition-src="compositions/{src.name}" '
                         f'data-start="{self.T_(a)}" data-duration="{round(b - a + self.OVL, 3)}" data-track-index="1" '
                         f'data-width="{self.W}" data-height="{self.H}" style="position:absolute;inset:0;z-index:{self.nz()}" '
                         f"data-variable-values='{vals}'></div>")
        for tx in s.get("texts") or []:
            self.text_rec(s, tx.get("text", ""), float(tx.get("start", a + 0.5)), tx.get("kind", "label"))
        if s.get("sfx_kind"):
            self.cue(s["sfx_kind"], a, 1.0)

    # ---------------------------------------------------------------- parts
    def plan_parts(self):
        S = self.shots
        t_end = S[-1]["end"]
        cuts, t0, clips = [S[0]["start"]], S[0]["start"], 0
        for s in S:
            nclip = sum(1 for p in s["_pieces"] if p.get("src"))
            if s["start"] > t0 + 8 and (s["start"] - t0 >= self.a.part_max or clips + nclip > self.a.part_clips):
                cuts.append(s["start"])
                t0, clips = s["start"], 0
            clips += nclip
        if t_end - cuts[-1] < 8 and len(cuts) > 1:              # no tiny last part
            cuts.pop()
        self.parts = list(zip(cuts, cuts[1:] + [t_end]))

    def build_part(self, t0, t1, off, pre):
        self.pre_mode = pre
        inpart = [s for s in self.shots if t0 - 1e-6 <= s["start"] < t1 - 1e-6]
        for j, s in enumerate(inpart):
            prev = inpart[j - 1] if j else None
            fade_in = str(s.get("transition_in", "")).lower() == "dissolve" and prev is not None and prev["_kind"] == "footage"
            if s["_kind"] == "footage":
                self.dev_footage(s, fade_in=fade_in)
            else:
                getattr(self, f"dev_{s['_kind']}")(s)
                if fade_in:                                   # a device after a dissolve fades in over the held footage
                    self.tw(f"[data-start='{self.T_(s['start'])}']", {"opacity": 0},
                            {"opacity": 1, "duration": self.a.dissolve, "ease": "none"}, s["start"])
            if fade_in and not pre:
                self.designed.append(round(s["start"], 3))
                self.cue("dissolve", s["start"], 1.0)
        self.pre_mode = False

    def page(self, dur):
        css = BASE_CSS % {"W": self.W, "H": self.H}
        user = Path(self.a.css).read_text(encoding="utf-8") if self.a.css else ""
        guard = GUARD_CSS
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", user):            # small line-heights on text classes
            sel, body = m.group(1).strip(), m.group(2)
            if "hf-" not in sel:
                continue
            lh = re.search(r"line-height\s*:\s*([\d.]+)\s*(;|$)", body) or re.search(r"/\s*([\d.]+)\s+[\w\"']", body)
            if lh and float(lh.group(1)) < 1.2:
                guard += f"{sel}{{line-height:1.2 !important}}\n"
                if sel not in self.fixed["line_height_raised"]:
                    self.fixed["line_height_raised"].append(sel)
        gsap = self.a.gsap
        return (f'<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width={self.W}, height={self.H}">\n'
                f'<script src="{gsap}"></script><script src="assets/camera-rig.js"></script>\n'
                f'<style>{css}\n{user}\n{guard}</style></head><body>\n'
                f'<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="{self.W}" data-height="{self.H}">\n'
                + "\n".join(self.html)
                + "\n</div>\n<script>\nwindow.__timelines = window.__timelines || {};\nconst tl = gsap.timeline({paused:true});\n"
                + "\n".join(self.tl)
                + f"\ntl.set({{}},{{}},{dur});\nwindow.__timelines[\"main\"] = tl;\n</script>\n</body></html>\n")

    # ---------------------------------------------------------------- checks after the build
    def checks(self):
        # repeats: a window once; a video <= 3 uses, >= 90 s apart (official: another moment only)
        offi = {}
        for s in self.shots:
            for pc in s["_pieces"]:
                if pc.get("clip"):
                    offi[pc["clip"].get("source")] = offi.get(pc["clip"].get("source")) or bool(pc["clip"].get("official"))
        for src, us in self.used.items():
            if str(src).startswith("own:"):
                # our own designed ground (a starfield behind every polaroid), not footage: the device repeat rule
                # below governs it, the footage rules (one window, 3 uses, 90 s) do not (real-test 2026-12-13)
                continue
            us = sorted(us, key=lambda u: u[2])
            for x in range(len(us)):
                for y in range(x + 1, len(us)):
                    if us[x][4] == us[y][4] and us[x][0] < us[y][1] - 0.05 and us[y][0] < us[x][1] - 0.05:
                        self.block["window_reused"].append(f"{us[y][3]} reuses {us[x][3]}'s window of {Path(str(src)).name}")
            if offi.get(src):
                continue
            if len(us) > 3:
                self.block["video_over_3_uses"].append(f"{Path(str(src)).name}: {[u[3] for u in us]}")
            for u, v in zip(us, us[1:]):
                if v[2] - u[2] < 90:
                    self.block["video_under_90s_apart"].append(f"{Path(str(src)).name}: {u[3]} @{u[2]:.1f} -> {v[3]} @{v[2]:.1f}")
        # read time, on the actual visible time
        for s in self.shots:
            pcs = [p for p in s["_pieces"] if not p.get("bg")]
            t_end = pcs[0]["b"] if s["_kind"] == "footage" and len(pcs) > 1 else s["end"]
            for tx in s.get("_texts") or []:
                vis = t_end - tx["start"]
                need = read_need(tx["text"], tx["kind"])
                if vis + 1e-3 < need:
                    self.block["read_time"].append(f"{s['id']}: '{tx['text'][:30]}' visible {vis:.2f} s < {need:.2f} s")
        # devices + look at most every 90 s
        last = {}
        for s in self.shots:
            dv = s.get("device") or (s.get("template") if s["_kind"] == "template" else None)
            if not dv:
                continue
            key = (dv, s.get("look"))
            if key in last and s["start"] - last[key] < 90:
                self.block["device_repeat"].append(f"{s['id']}: {dv} / {s.get('look')} {s['start'] - last[key]:.1f} s after the last one")
            last[key] = s["start"]
        # entrances
        ent = sorted((e["t"], e["type"]) for e in self.entr_log)
        for x, y in zip(ent, ent[1:]):
            if x[1] == y[1]:
                self.block["entrance_twice"].append(f"{y[1]} at {y[0]:.2f}")
        cnt = defaultdict(int)
        for _, k in ent:
            cnt[k] += 1
        for k, c in cnt.items():
            if len(ent) >= 4 and c / len(ent) > 0.25:
                self.block["entrance_over_25pct"].append(f"{k}: {c} of {len(ent)}")
        # shots without text under 0.4 s (a stray frame)
        for s in self.shots:
            pcs = [p for p in s["_pieces"] if not p.get("bg")]
            for p in pcs:
                if p["b"] - p["a"] < 0.4 and not s["_ovs"] and not s.get("montage"):
                    self.look["micro_shot"].append(f"{s['id']}{p['slot']}: {p['b'] - p['a']:.2f} s on screen")

    def timeline_out(self):
        """the as-built timeline (qa_gate.py --timeline format; split pieces are their own shots)"""
        out = []
        for s in self.shots:
            base = {k: v for k, v in s.items() if not k.startswith("_") and k not in ("start", "end", "dur", "clip")}
            texts = s.get("_texts") or []
            pcs = [p for p in s["_pieces"] if not p.get("bg")]
            if s["_kind"] == "footage" and pcs:
                for k, p in enumerate(pcs):
                    r = dict(base, id=s["id"] + (p["slot"] if len(pcs) > 1 else ""), start=round(p["a"], 4),
                             end=round(p["b"], 4), dur=round(p["b"] - p["a"], 4), type=s.get("type", "footage"))
                    if p.get("clip"):
                        c, f = p["clip"], p["fit"]
                        off = float(c.get("source_in") or 0.0)
                        r.update(src=str(c.get("source")), src_in=round(off + f["win"][0], 3), clip=p.get("src"),
                                 official=bool(c.get("official")), provider=c.get("provider"), speed=f["speed"])
                        if not c.get("_src_known"):
                            r["src_file"] = Path(c["file"]).name       # src_in / src_out count from this file's 0
                        if f["speed"] < 0.999:
                            r["src_dur"] = round(p["b"] - p["a"], 3)       # covered on screen by the slowed window
                        else:
                            r["src_out"] = round(off + f["win"][1], 3)
                    if k > 0:
                        r["transition_in"] = "cut"
                    if k == 0 and len(pcs) > 1:
                        r["texts"] = [dict(t, end=round(p["b"], 3)) for t in texts]
                    elif k == 0:
                        r["texts"] = [dict(t, end=round(s["end"], 3)) for t in texts]
                    if s.get("_moves") and k < len(s["_moves"]):
                        r["move"] = s["_moves"][k]
                    if s.get("_entr") and s["_ovs"] and k == 0:
                        r["entrance"] = s["_entr"]
                    out.append(r)
            else:
                r = dict(base, start=s["start"], end=s["end"], dur=s["dur"])
                r["type"] = s.get("type", s["_kind"])
                if texts:
                    r["texts"] = [dict(t, end=round(s["end"], 3)) for t in texts]
                if s.get("_builds"):
                    r["builds"] = s["_builds"]
                if s.get("_entr") and s["_kind"] != "card":
                    r["entrance"] = s["_entr"]
                bgp = next((p for p in s["_pieces"] if p.get("bg") and p.get("clip")), None)
                if bgp:
                    c, f = bgp["clip"], bgp["fit"]
                    off = float(c.get("source_in") or 0.0)
                    r.update(bg_src=str(c.get("source")), bg_src_in=round(off + f["win"][0], 3), bg_clip=bgp.get("src"))
                if s.get("_moves"):
                    r["move"] = s["_moves"][0]
                out.append(r)
        return out

    # ---------------------------------------------------------------- run
    def run(self):
        a = self.a
        self.load_shots()
        self.load_selection()
        self.fix_text_times()
        self.plan_pieces()
        self.plan_card_items()
        self.resolve_clips()
        self.P.mkdir(parents=True, exist_ok=True)
        self.A.mkdir(parents=True, exist_ok=True)
        shutil.copy(SKILL / "assets" / "camera-rig.js", self.A / "camera-rig.js")
        if a.assets:
            shutil.copytree(a.assets, self.A, dirs_exist_ok=True)
        self.cut_clips()
        self.near_same()
        self.plan_entrances()
        self.plan_parts()
        t_first, t_last = self.shots[0]["start"], self.shots[-1]["end"]
        parts_meta = []
        for k, (t0, t1) in enumerate(self.parts, 1):
            if a.only_parts and k not in a.only_parts:
                continue
            ws, we = (t_last - a.pre, t_last) if k == 1 else (t0 - a.pre, t0)
            ws = max(t_first, ws)
            self.html, self.tl, self.z = [], [], 10
            self.p_t0 = ws                                   # the pre-roll plays from 0 to pre ...
            if we - ws > 0.05:
                self.build_part(ws, we, 0, pre=True)
            # ... with its own ids (the same shots can be in the part itself when the film is one part)
            pre_html = [re.sub(r'(?<![\w-])id="', 'id="pre_', h) for h in self.html]   # not data-composition-id
            pre_tl = [t.replace('"#', '"#pre_') for t in self.tl]
            self.html, self.tl = [], []
            self.z += 2
            self.p_t0 = t0 - (we - ws)                       # ... and the part from pre on
            self.build_part(t0, t1, 0, pre=False)
            self.html = pre_html + self.html
            self.tl = pre_tl + self.tl
            pre = round(we - ws, 4)
            dur = round(t1 - t0 + pre, 4)
            doc = self.page(dur)
            (self.P / f"part{k}.html").write_text(doc, encoding="utf-8")
            if k == 1 or (a.only_parts and k == min(a.only_parts)):
                (self.P / "index.html").write_text(doc, encoding="utf-8")
            parts_meta.append({"part": k, "file": f"part{k}.html", "t0": t0, "t1": t1, "dur": round(t1 - t0, 4), "pre": pre})
            nv = doc.count("<video")
            print(f"part{k}: {t0:.2f}-{t1:.2f} s ({t1 - t0:.1f} s + {pre:.1f} s pre-roll), {nv} video layers, "
                  f"{len(self.tl)} tweens, {len(doc) // 1024} KB")
            if nv > 70:
                self.block["part_too_many_videos"].append(f"part{k}: {nv} videos (> 70): lower --part-clips")
        self.checks()
        tl_out = self.timeline_out()
        meta = {k: v for k, v in self.T.items() if k not in ("shots",)}
        meta.update(fps=self.fps, total=round(t_last, 4), start=round(t_first, 4),
                    designed=sorted(set(self.designed)), entrances=sorted(self.entr_log, key=lambda e: e["t"]),
                    cuts=[], shots=tl_out)
        if a.section:
            meta["section"] = list(a.section)
        (self.P / "timeline.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        (self.P / "parts.json").write_text(json.dumps({"fps": self.fps, "total": round(t_last, 4), "start": round(t_first, 4),
                                                       "fade": self.T.get("fade", 3.5), "black": self.T.get("black", 1.0),
                                                       "parts": parts_meta}, indent=1), encoding="utf-8")
        (self.P / "sfx_cues.json").write_text(json.dumps(sorted(self.cues, key=lambda c: c[1]), indent=0), encoding="utf-8")
        (self.P / "designed.json").write_text(json.dumps(sorted(set(self.designed))), encoding="utf-8")
        (self.P / "entrances.json").write_text(json.dumps(sorted(self.entr_log, key=lambda e: e["t"]), indent=0), encoding="utf-8")
        if not (self.P / "hyperframes.json").exists():
            (self.P / "hyperframes.json").write_text(json.dumps({
                "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                "media": {"autoProxy": True}}, indent=2), encoding="utf-8")
        if not (self.P / "meta.json").exists():
            (self.P / "meta.json").write_text(json.dumps({"id": self.P.name, "name": self.P.name}), encoding="utf-8")
        (self.P / "selection_resolved.json").write_text(json.dumps(
            {s["id"]: {p["slot"]: {"file": p["clip"]["file"], "src": p.get("src"), "in": p["fit"]["m"], "speed": p["fit"]["speed"],
                                    "source": p["clip"].get("source"), "provider": p["clip"].get("provider")}
                       for p in s["_pieces"] if p.get("clip")} for s in self.shots if s["_pieces"]}, indent=1), encoding="utf-8")
        mix = defaultdict(int)
        for s in self.shots:
            p = next((p for p in s["_pieces"] if p.get("clip") and not p.get("bg")), None)
            if p:
                pr = p["clip"].get("provider") or "unknown"
                mix[("official" if p["clip"].get("official") else pr)] += 1
        n_mix = sum(mix.values()) or 1
        report = {"blocking": {k: v for k, v in self.block.items() if v}, "look": {k: v for k, v in self.look.items() if v},
                  "fixed": {k: v for k, v in self.fixed.items() if v},
                  "source_mix": {k: {"lines": v, "pct": round(100 * v / n_mix, 1)} for k, v in sorted(mix.items(), key=lambda x: -x[1])},
                  "counts": {"shots": len(self.shots), "shot_changes": len(tl_out),
                             "per_min": round(len(tl_out) / max(1e-6, (t_last - t_first)) * 60, 1),
                             "sfx_cues": len(self.cues), "entrances": len(self.entr_log), "parts": len(self.parts)}}
        (self.P / "build_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
        for k, v in report["fixed"].items():
            print(f"fixed  {k}: {len(v)}  {v[:4]}{' ...' if len(v) > 4 else ''}")
        for k, v in report["look"].items():
            print(f"look   {k}: {len(v)}  {v[:4]}{' ...' if len(v) > 4 else ''}")
        print("source mix: " + ", ".join(f"{k} {v['pct']} %" for k, v in report["source_mix"].items()))
        print(f"{report['counts']['shot_changes']} shot changes ({report['counts']['per_min']} per min), "
              f"{len(self.cues)} sfx cues, {len(self.entr_log)} entrances -> {self.P}")
        blocking = report["blocking"]
        print("BLOCKING: " + (", ".join(f"{k} {len(v)}" for k, v in blocking.items()) if blocking else "none"))
        for k, v in blocking.items():
            for x in v[:8]:
                print(f"   {k}: {x}")
        return 3 if blocking and not a.force else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline")
    ap.add_argument("--project", required=True)
    ap.add_argument("--selection")
    ap.add_argument("--picks")
    ap.add_argument("--broll", help="the folder picks.json's file paths are relative to (default: its folder)")
    ap.add_argument("--clips", help="normalize_clips.py output: <stem>.mp4 replaces the raw pick")
    ap.add_argument("--words", help="film-time words (default: the timeline's words file)")
    ap.add_argument("--css")
    ap.add_argument("--assets")
    ap.add_argument("--templates", help="folder of style-pack sub-compositions (pack/compositions)")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--section", nargs=2, type=float, metavar=("START", "END"), help="build only these film seconds")
    ap.add_argument("--only-parts", type=lambda x: [int(v) for v in x.split(",") if v])
    ap.add_argument("--part-max", type=float, default=60.0, help="max part length (s)")
    ap.add_argument("--part-clips", type=int, default=24, help="max video clips per part")
    ap.add_argument("--pre", type=float, default=3.0, help="pre-roll rendered before every part, cut away after")
    ap.add_argument("--split-min", type=float, default=2.8, help="footage shots this long get their second clip (s)")
    ap.add_argument("--min-speed", type=float, default=0.8, help="slowest allowed slow-down of a short clip")
    ap.add_argument("--dissolve", type=float, default=0.45, help="dissolve length (s)")
    ap.add_argument("--same-corr", type=float, default=0.80, help="near-identical cut: frame correlation >= this ...")
    ap.add_argument("--same-mad", type=float, default=22.0, help="... and mean grey difference <= this (0-255)")
    ap.add_argument("--same-siglip", type=float, default=0.72,
                    help="same source video on both sides of a cut: SigLIP similarity of the two cut frames >= this = "
                         "the same subject at another framing -> dissolve (test film, 11 same-source cuts: the 3 "
                         "same-subject ones 0.73-0.75, the others 0.45-0.72)")
    ap.add_argument("--same-orb", type=float, default=25,
                    help="... without torch: ORB matches on one similarity transform >= this (a weaker test: it only "
                         "finds the same object seen almost the same way)")
    ap.add_argument("--no-same-subject", action="store_true", help="only near-identical frames get the automatic dissolve")
    ap.add_argument("--screen-push", type=float, default=1.03, help="max push on a screen shot (1.0 = static)")
    ap.add_argument("--sfx-map")
    ap.add_argument("--move-limits")
    ap.add_argument("--entrances")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--gsap", default="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--no-ocr", action="store_true", help="skip the title / text-under-text OCR")
    ap.add_argument("--no-clean-check", action="store_true", help="skip the re-check of every cut clip (never for a delivery)")
    ap.add_argument("--force", action="store_true", help="write the parts even with blockers (exit 0)")
    a = ap.parse_args()
    if not a.selection and not a.picks:
        ap.error("give --selection or --picks")
    low_priority()
    sys.exit(Builder(a).run())


if __name__ == "__main__":
    main()
