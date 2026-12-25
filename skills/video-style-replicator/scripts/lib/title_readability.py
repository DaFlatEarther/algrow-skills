"""Read the actual title pixels from a phone-size copy of the encoded film.

Input times are absolute seconds *after* each entrance and *before* each exit.
Only titles and essential copy are checked. Incidental text inside footage is
not a transcript. The QA report contains mobile stills for human review.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

WIDTH = 360
POSITIONS = (.15, .50, .85)
MIN_BOX = 12
MIN_SCORE = .65
MIN_CONTRAST = 3.0
SAFE = .02
TITLES = {"title", "headline", "closing title", "end title", "opening title",
          "main title", "title card", "end card", "endcard", "outro title",
          "closing card", "intertitle", "chapter title", "final title"}
INCIDENTAL = {"caption", "subtitle", "credit", "credits", "watermark", "attribution"}


def role(value):
    return " ".join(re.sub("[-_]+", " ", str(value)).casefold().split())


def key(value):
    # Case, spaces, accents and punctuation vary by OCR engine. Never guess a
    # digit or use fuzzy spelling. Keep meaningful decimal points and units.
    value = unicodedata.normalize("NFKD", str(value)).casefold()
    value = re.sub(r"(?<=\d)[.,](?=\d{1,2}(?!\d))", "·", value)
    return "".join(c for c in value if c.isalnum() or c in "%$€£¥·")


def plan(shots, said=None):
    """Select important lines and clip each settled hold to its actual shot. said(text, start, end) -> the second the voice has read
    it out (None: it says something else): such a line is read along, it has been read when the voice is done (motion_check.py looks at the
    breath after it)."""
    lines, problems = [], []
    last = max((s["end"] for s in shots), default=0)
    for i, shot in enumerate(shots):
        name = shot.get("id", i)
        title = role(shot.get("device", "")) in TITLES or shot.get("essential_text") is True
        final = shot["end"] == last
        group = []
        for tx in shot.get("texts") or []:
            kind = role(tx.get("kind", ""))
            if not (tx.get("essential") is True or kind in TITLES or
                    ((title or final) and kind not in INCIDENTAL)):
                continue
            text = str(tx.get("text") or "").strip()
            start = max(shot["start"], float(tx.get("start", shot["start"])))
            end = min(shot["end"], float(tx.get("end", shot["end"])))
            if not key(text) or not math.isfinite(start + end) or end <= start:
                problems.append(dict(t=shot["start"], shot=name, kind="missing text or invalid title hold"))
                continue
            line = dict(shot=name, text=text, start=start, end=end)
            lines.append(line)
            group.append(line)
        if title and not group:
            problems.append(dict(t=shot["start"], shot=name, kind="declare the visible title lines and settled times"))
        # A stack of short lines is one reading task. Count each set of
        # overlapping lines together, allowing time already spent on builds.
        for start in sorted({line["start"] for line in group}):
            stack = [line for line in group if line["start"] <= start < line["end"]]
            words = sum(len(line["text"].split()) for line in stack)
            have = max(line["end"] for line in stack) - min(line["start"] for line in stack)
            need = max(.9, words / 3.5)
            read = [said(line["text"], line["start"], line["end"]) for line in stack] if said else [None]
            if None not in read:
                need = min(need, max(.3, max(read) - min(line["start"] for line in stack)))
            if have + (.07 if said else .001) < need:                       # two pictures short is rounding
                problems.append(dict(t=start, shot=name, kind="short title hold",
                                     words=words, visible=round(have, 3), need=round(need, 3)))
                break
    return lines, problems


def measure(phone, ocr):
    import cv2
    import numpy as np

    h, w = phone.shape[:2]
    # Enlarge only after downsampling. OCR cannot recover the original detail.
    data, _ = ocr(cv2.resize(phone, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC), use_cls=False)
    boxes = []
    for points, text, score in (data or []):
        xy = np.asarray(points, dtype=float) / 3
        x1, y1 = np.maximum(0, np.floor(xy.min(axis=0))).astype(int).tolist()
        x2, y2 = np.minimum([w, h], np.ceil(xy.max(axis=0))).astype(int).tolist()
        if x1 >= x2 or y1 >= y2 or not key(text):
            continue
        rgb = phone[y1:y2, x1:x2, ::-1].astype(float) / 255.
        lum = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]
        lo, hi = np.quantile(lum, [.10, .90])
        contrast = float((hi + .05) / (lo + .05))
        faults = []
        if float(score) < MIN_SCORE:
            faults.append("uncertain OCR")
        if y2 - y1 < MIN_BOX:
            faults.append("small text")
        if contrast < MIN_CONTRAST:
            faults.append("low local contrast")
        if min(x1 / w, y1 / h, 1 - x2 / w, 1 - y2 / h) < SAFE:
            faults.append("too close to the frame edge")
        boxes.append(dict(text=str(text), score=round(float(score), 3), box=[x1, y1, x2, y2],
                          height=y2 - y1, contrast=round(contrast, 2), faults=faults))
    return boxes


CLIPPED = "cut at the frame edge"


def clipped(text, boxes):
    """the title is there, but a part of it lies outside the frame: a box at the edge reads its beginning or its end (one letter more or
    less, the cut one is misread)"""
    want = key(text)
    for b in boxes:
        have = key(b["text"])
        if "too close to the frame edge" not in b["faults"] or not 3 <= len(have) < len(want):
            continue
        for x, y in ((want, have), (want[::-1], have[::-1])):
            n = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), len(y))
            if n >= max(3, len(y) - 1):
                return True
    return False


def match(text, boxes):
    """Match complete OCR spans, so '11' cannot pass as a fragment of '111'."""
    want = key(text)
    if not want:
        return []
    for start in range(len(boxes)):
        seen = ""
        for end in range(start, len(boxes)):
            seen += key(boxes[end]["text"])
            if seen == want:
                return list(range(start, end + 1))
            if not want.startswith(seen):
                break
    # A highlighted word may be detected twice at the boundary, or the
    # right-hand half may sort first. Only stitch overlapping boxes on
    # the same baseline. Never remove digits or fuzzy-match spelling.
    for i, left in enumerate(boxes):
        x1, y1, x2, y2 = left["box"]
        a = key(left["text"])
        for j, right in enumerate(boxes):
            u1, v1, u2, v2 = right["box"]
            if not (x1 < u1 < x2 < u2 and min(y2, v2) - max(y1, v1) >= .7 * min(y2-y1, v2-v1)):
                continue
            b = key(right["text"])
            if a + b == want:
                return [i, j]
            if len(a) < 2 or len(b) < 2 or a[-1] != b[0] or not a[-1].isalpha():
                continue
            glyph = min((x2 - x1) / len(a), (u2 - u1) / len(b))
            if .6 * glyph <= x2 - u1 <= 1.6 * glyph and a + b[1:] == want:
                return [i, j]
    return []


def read_frames(video, lines, folder):
    import cv2
    from ocr_compat import RapidOCR

    stream = cv2.VideoCapture(str(video))
    try:
        fps = stream.get(cv2.CAP_PROP_FPS)
        if not stream.isOpened() or not (fps > 0):
            raise ValueError(f"cannot decode {video}")
        engine = RapidOCR()
        samples = {}
        for i, line in enumerate(lines):
            for frac in POSITIONS:
                t = line["start"] + (line["end"] - line["start"]) * frac
                frame = math.floor(t * fps + 1e-6)
                samples.setdefault(frame, set()).add(i)
        for frame, indices in sorted(samples.items()):
            stream.set(cv2.CAP_PROP_POS_FRAMES, frame)
            ok, raw = stream.read()
            if not ok:
                raise ValueError(f"cannot read frame {frame} from {video}")
            height = math.ceil(raw.shape[0] * WIDTH / raw.shape[1])
            phone = cv2.resize(raw, (WIDTH, height), interpolation=cv2.INTER_AREA)
            still = folder / f"frame-{frame:07d}.png"
            if not cv2.imwrite(str(still), phone):
                raise OSError(f"could not save {still}")
            yield dict(t=round(frame / fps, 4), frame=frame, image=still.name,
                       lines=sorted(indices), boxes=measure(phone, engine))
    finally:
        stream.release()


def check(video, shots, out):
    lines, hits = plan(shots)
    if not lines and not hits:
        return []
    folder = Path(out) / "title_readability"
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    if lines:
        for record in read_frames(video, lines, folder):
            records.append(record)
            matches = record["matches"] = {}
            for i in record["lines"]:
                line = lines[i]
                span = match(line["text"], record["boxes"])
                matches[str(i)] = span
                faults = {msg for j in span for msg in record["boxes"][j]["faults"]}
                if not span:
                    faults.add(CLIPPED if clipped(line["text"], record["boxes"]) else "expected title not readable as written")
                if faults:
                    hits.append(dict(t=record["t"], shot=line["shot"], text=line["text"],
                                     kind=", ".join(sorted(faults)), image=record["image"]))
    report = folder / "report.json"
    report.write_text(json.dumps(dict(video=str(video), width=WIDTH, lines=lines, samples=records,
                                      hits=hits, passed=not hits), ensure_ascii=False, indent=2), encoding="utf-8")
    noun = "line" if len(lines) == 1 else "lines"
    return [dict(check="title_readability", gate="8", source="render", count=len(hits),
                 blocker=True, hits=hits, note=f"{len(lines)} {noun} at {WIDTH}px wide. Review {report}")]
