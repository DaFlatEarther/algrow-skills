"""finish_rules.py - the finish rules as measurements on a shotbook project (route C), before the render.

    run(project, out, style=None, jobs=2) -> {"rows": [...], "warns": [...], "shots": n, "failed": [...], "seconds": s}

It opens every shot page in headless Chrome (shot_probe.mjs), reads the REAL bounds of what the shot puts on screen,
and compares them; nothing is taken from what a device says about itself except where the page cannot know the answer
(what a box on a picture is meant to surround). Unchanged shots are not measured again (OUT/_geometry.json).

Rules measured here (row check -> rule):
    box-fit, box-cut, box-through-text, box-undeclared   R1   an outline hugs its target and stays inside its card
    arrow-short, arrow-under, arrow-undrawn, arrow-target R1  an arrow lies above its card, ends inside it, is complete
    inset-gap, inset-spill, inset-aspect, inset-undeclared R2 footage covers its screen exactly, right shape
    strip-fullframe                                        R2 no vertical recording as a thin strip between two blurs
    short-shot, short-layer, empty-card                  R3 R4 nothing on screen under the reference's minimum hold
    text-cut, picture-text-cut                           R6   no text cut by a card or the frame
    cut-early                                            R6   a marker, line, typed text or counter is complete and rests before it goes
    unfinished-move                                      R3   a short shot cut while its picture still moves fast
    label-leaves, label-moving                           R8   a label stays, still, until the cut
    tilted                                               R39  nothing stands turned: texts, cards, labels, stickers, signs, documents, cut pictures (more than 0.5 degrees at rest)
    page-soft                                            R41  the marked words of a page (meta type "page", or a marker with data-mark) are sharp enough to be read
    flash-picture                                        R38  two whole pictures in one scene, one of them gone before it is seen
    card-margin                                          R10  text keeps its margin inside a card
    text-list (a hint)                                   R13  a list of words where the real things could be shown
    phrase-punctuation, phrase-order, phrase-fragment    R12  a phrase split over several texts reads as one sentence
Shot record fields (meta of Book.shot; every time in film seconds, every box in output px):
    designed = "why"                                     the shot is short on purpose (a flash the reference has)
    layers   = [{"part"|"src": name, "designed": "why"}] a picture layer that is short on purpose
    labels   = [{"part"|"text": name, "leaves"|"moves": "why"}]   a text that goes or moves before the cut on purpose
    boxes    = [{"box": [x0,y0,x1,y1], "target": [x0,y0,x1,y1], "at": t, "kind": "text|screen|object"}]
    insets   = [{"quad": [[x,y] TL,TR,BR,BL], "at": t, "src": file, "src_t": s}]
    cards    = [{"box": [...], "zone": [...], "pad": px, "settled": t, "end": t}]
    (an outline in the page may say it itself: data-target="the data-part, or a selector, of what stands inside")
    in_place = "why" | {part: "why"}                     a thing that lies turned because its own photo is seen from there
    turn     = degrees | {part: degrees}                 how far a canvas draws a thing turned (its page cannot be measured)
A reason must have at least 3 words: it is printed in the report for the reviewer.
A device can say the same in itself, once, so that no shot and no proof has to repeat it. On the root of its page, or on one part of it:
    data-ends="handover 5.4"    from second 5.4 of the scene it gives the screen to the next clip: its words go, its layers are short
    data-ends="exit 5.4"        from second 5.4 it leaves on purpose (without a second: the last one)
    data-starts="handover .5"   the clip of the scene before lies under its first .5 s (without a number: 1 s)
    data-role="marker"          the coloured bar behind a line of text is a marker, not a card (a copy of the line laid over the line is
                                recognised without it)
or in the shot record (ends="handover 5.4", starts="handover"), or in the device's entry of style.json ("ends", "starts")."""
import hashlib
import json
import sys
import math
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import priority  # noqa: E402
W, H = 1920, 1080
SEQ = re.compile(r"^(.*?)[_-]?(\d+)\.(png|jpg|jpeg|webp)$", re.I)


# what somebody who only watches would call a mistake; every other row of the finish rules is a hint for the one who builds
VIEWER = {"text-cut", "picture-text-cut", "box-cut", "box-through-text", "empty-card", "inset-gap", "inset-spill", "strip-fullframe", "arrow-undrawn", "not-measured",
          "text-box", "tilted", "page-soft", "flash-picture", "off-frame", "cropped", "unreadable", "empty-start", "flash", "missing"}


def seen_by_viewer(check, detail=""):
    """does a row of the finish rules name something a viewer sees? A text outside its card, not one 2 px too near its edge; a flash, not the last
    half second of the clip before"""
    if check == "card-margin":
        return bool(re.search(r"\bis -\d", detail))
    if check == "short-layer":
        m = re.search(r"for ([\d.]+) s only", detail)
        return bool(m) and float(m.group(1)) <= .1
    return check in VIEWER


def min_hold(style):
    """the shortest a shot or a picture may stay without being marked as designed: 0.6 s, less in a style that itself
    cuts faster (40 % of the reference's median shot). Returns (seconds, share of shots the reference has under it)."""
    p = {}
    if style and Path(style).is_file():
        p = (json.loads(Path(style).read_text(encoding="utf-8")).get("pace") or {})
    med, p10 = p.get("median_shot_s"), p.get("p10_s")
    thr = max(.12, min(.6, .4 * float(med))) if med else .6
    share = .1
    if med and p10 and float(p10) < thr and float(med) > float(p10):
        share = .1 + .4 * (math.log(thr) - math.log(float(p10))) / (math.log(float(med)) - math.log(float(p10)))
    return round(thr, 3), round(min(.5, max(.02, share)), 2)


def flash_least(style):
    import flash_pictures
    return flash_pictures.own_time(Path(style).with_name("fingerprint.json")) if style else flash_pictures.ANY


def _why(d, *keys):
    for k in keys:
        v = str((d or {}).get(k) or "")
        if len(v.split()) >= 3:
            return v
    return ""


# ------------------------------------------------------------------------------------------------- measuring
def _key(project, sid, salt):
    f = project / "compositions" / f"{sid}.html"
    doc = f.read_text(encoding="utf-8")
    h = hashlib.sha1((salt + doc).encode())
    for a in sorted(set(re.findall(r"assets/[\w./@%+-]+\.(?:png|jpe?g|webp|svg|ttf|otf|woff2?)", doc))):
        p = project / a
        if p.exists():
            st = p.stat()
            h.update(f"{a}|{st.st_size}|{int(st.st_mtime)}".encode())
    return h.hexdigest()


def geometry_many(items, jobs=2):
    """measured geometry of shots: items = [(name, project, out, ids)] -> {name: (geo {id: g}, failed {id: why})}. Only shots
    whose page or pictures changed are opened again (OUT/_geometry.json); one browser serves every project"""
    page = (HERE / "shot_probe_page.js").read_text(encoding="utf-8")
    st, todo = {}, []
    for name, project, out, ids in items:
        project, out = Path(project), Path(out)
        out.mkdir(parents=True, exist_ok=True)
        css = project / "theme.css"
        salt = page + (css.read_text(encoding="utf-8") if css.exists() else "")
        try:
            cache = json.loads((out / "_geometry.json").read_text(encoding="utf-8"))
        except Exception:                                                   # noqa: BLE001
            cache = {}
        keys = {s: _key(project, s, salt) for s in ids if (project / "compositions" / f"{s}.html").exists()}
        st[name] = (out, cache, keys)
        todo += [(name, project, s) for s, k in keys.items() if (cache.get(s) or {}).get("key") != k]
    errs = {}
    if todo:
        out0 = Path(items[0][2])
        lst, tmp = out0 / "_probe_list.json", out0 / "_probe.json"
        for attempt in range(3):                                             # a page that failed, or a browser that died: again
            tmp.unlink(missing_ok=True)
            lst.write_text(json.dumps([dict(key=f"{n}\t{s}", project=str(p.resolve()), id=s) for n, p, s in todo]), encoding="utf-8")
            with priority.slot("vsr_shot_probe"):                                # one probing browser at a time on this machine
                r = subprocess.Popen(["node", str(HERE / "shot_probe.mjs"), str(lst), str(tmp), "--jobs", str(min(jobs, len(todo)))], text=True, encoding="utf-8",
                                     errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                priority.guard_tree(r)                                       # Chrome's own children too, or a page takes a minute
                said, _ = r.communicate()
            got = json.loads(tmp.read_text(encoding="utf-8"))["shots"] if tmp.exists() else {}
            if not got and attempt == 2:
                raise RuntimeError("the shot probe did not run: " + (said or "")[-600:])
            left = []
            for n, p, s in todo:
                g = got.get(f"{n}\t{s}")
                if g and not g.get("error"):                                 # (kept in the cache even if a later page fails)
                    st[n][1][s] = {"key": st[n][2][s], "geo": g}
                    errs.pop((n, s), None)
                else:
                    errs[(n, s)] = (g or {}).get("error", "not measured")
                    left.append((n, p, s))
            todo = left
            if not todo:
                break
        lst.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    res = {}
    for name, (out, cache, keys) in st.items():
        (out / "_geometry.json").write_text(json.dumps(cache), encoding="utf-8")
        bad = {s: e for (n, s), e in errs.items() if n == name}
        res[name] = ({s: cache[s]["geo"] for s in keys if s not in bad}, bad)
    return res


def geometry(project, out, ids, jobs=2):
    return geometry_many([("p", project, out, ids)], jobs)["p"]


# ------------------------------------------------------------------------------------------------- helpers
def _area(b):
    return max(0., b[2] - b[0]) * max(0., b[3] - b[1])


def _inter(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def _iou(a, b):
    i = _area(_inter(a, b))
    return i / max(1e-6, _area(a) + _area(b) - i)


def _sides(d, tol_out, tol_in):
    """d = how far the outline sits outside the target on each side (negative = it cuts in)"""
    return {k: v for k, v in d.items() if v < -tol_in or v > tol_out}


def _say(bad):
    return ", ".join(f"{k}: {'cuts in' if v < 0 else 'gap'} {abs(v):.0f} px" for k, v in bad.items())


class Eyes:
    """the few looks at picture files: OCR of a page crop, the screen edges of a photo, the shape of a clip"""

    def __init__(self, project, out):
        self.pr, self.lock, self.local = Path(project), threading.Lock(), threading.local()
        self.f = Path(out) / "_eyes.json"
        try:
            self.c = json.loads(self.f.read_text(encoding="utf-8"))
        except Exception:                                                   # noqa: BLE001
            self.c = {}
        self.imgs, self._hole = {}, {}

    def save(self):
        self.f.write_text(json.dumps(self.c), encoding="utf-8")

    def path(self, src):
        p = Path(src)
        return p if p.is_absolute() else self.pr / src

    def stamp(self, src):
        st = self.path(src).stat()
        return f"{src}|{st.st_size}|{int(st.st_mtime)}"

    def cached(self, key, fn):
        if key in self.c:
            return self.c[key]
        v = fn()
        with self.lock:
            self.c[key] = v
        return v

    def image(self, src):
        from PIL import Image
        with self.lock:
            if src in self.imgs:
                return self.imgs[src]
        im = Image.open(self.path(src)).convert("RGB")
        with self.lock:
            if len(self.imgs) > 6:
                self.imgs.pop(next(iter(self.imgs)))
            self.imgs[src] = im
        return im

    def lines(self, src, crop):
        """OCR lines of a crop (image px) as [x0, y0, x1, y1, conf, text] in image px, + how page-like it is"""
        crop = [int(round(v)) for v in crop]

        def go():
            if not hasattr(self.local, "eng"):
                from rapidocr_onnxruntime import RapidOCR
                self.local.eng = RapidOCR()
            im = self.image(src).crop(crop)
            k = min(1., 1500 / max(im.size))
            k = k if k < 1 else min(2., max(1., 700 / max(im.size)))
            a = np.asarray(im.resize((max(8, round(im.width * k)), max(8, round(im.height * k)))))
            res, _ = self.local.eng(a)
            q = (np.asarray(im.resize((96, 96))) // 24).reshape(-1, 3).astype(int)
            _, n = np.unique(q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2], return_counts=True)
            L = []
            for box, text, conf in res or []:
                xs, ys = [p[0] for p in box], [p[1] for p in box]
                L.append([crop[0] + min(xs) / k, crop[1] + min(ys) / k, crop[0] + max(xs) / k, crop[1] + max(ys) / k, round(float(conf), 2), text])
            return {"lines": L, "page": round(float(n.max() / len(q)), 2)}
        return self.cached(f"ocr|{self.stamp(src)}|{crop}", go)

    def ink_at(self, src, x, y0, y1, vertical=True, back=14):
        """share of a 2 px strip at x (or y) that is ink, against the paper colour of the same line"""
        a, hole = np.asarray(self.image(src)).astype(int), self.hole(src)
        y0, y1 = int(max(0, y0)), int(y1)
        if vertical:
            x = int(min(max(1, x), a.shape[1] - 2))
            gone = None if hole is None else hole[y0:y1, x - 1:x + 1].any(axis=1)
            strip, near = a[y0:y1, x - 1:x + 1].mean(axis=1), a[y0:y1, max(0, x - back * 6):x + 1].reshape(-1, 3)
        else:
            x = int(min(max(1, x), a.shape[0] - 2))
            gone = None if hole is None else hole[x - 1:x + 1, y0:y1].any(axis=0)
            strip, near = a[x - 1:x + 1, y0:y1].mean(axis=0), a[max(0, x - back):x + 1, y0:y1].reshape(-1, 3)
        if not len(strip) or not len(near):
            return 0.
        paper = np.median(near, axis=0)
        ink = np.abs(strip - paper).sum(axis=1) > 150
        return float((ink if gone is None else ink & ~gone).mean())             # the torn outline of a cut-out sticker is no letter

    def hole(self, src):
        """where a cut-out picture has nothing (None: a picture without transparency)"""
        if src not in self._hole:
            from PIL import Image
            while len(self._hole) > 6:
                self._hole.pop(next(iter(self._hole)), None)
            with Image.open(self.path(src)) as im:
                self._hole[src] = np.asarray(im.convert("RGBA"))[..., 3] < 200 if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info else None
            return self._hole[src]
        return self._hole.get(src)

    def screen_edges(self, src, quad):
        """where the photo's real screen ends, seen from inside the footage: per side and third, the offset (% of the
        screen's width; negative = the footage goes past the screen's edge) of the first clear edge in the photo"""
        import cv2

        def go():
            im = np.asarray(self.image(src).convert("L")).astype(np.float32)
            q = np.float32(quad)
            sw = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
            sh = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
            if sw < 40 or sh < 40:
                return {}
            N, M = 400, 60                                                   # the screen on 400 px, 60 px of surroundings
            Nh = max(60, int(N * sh / sw))
            T = cv2.getPerspectiveTransform(q, np.float32([[M, M], [M + N, M], [M + N, M + Nh], [M, M + Nh]]))
            r = cv2.GaussianBlur(cv2.warpPerspective(im, T, (N + 2 * M, Nh + 2 * M)), (3, 3), 0)
            out = {}
            D = int(.06 * N)
            for side in ("left", "right", "top", "bottom"):
                a = {"left": r[M:M + Nh, :][:, ::-1], "right": r[M:M + Nh, :], "top": r[:, M:M + N].T[:, ::-1], "bottom": r[:, M:M + N].T}[side]
                e = a.shape[1] - M                                           # the footage's edge in this strip
                g = np.abs(a[:, e - D + 2:e + D + 2] - a[:, e - D - 2:e + D - 2])   # step over 4 px, along the outward axis
                n = a.shape[0]
                for k, part in enumerate((g[int(.05 * n):n // 3], g[n // 3:2 * n // 3], g[2 * n // 3:int(.95 * n)])):
                    strong = (part > 38).mean(axis=0)
                    hit = np.where(strong > .72)[0]
                    if len(hit):
                        i = hit[0]
                        j = i
                        while j + 1 < len(strong) and strong[j + 1] > .72:
                            j += 1
                        out[f"{side}{k}"] = round((int(i + np.argmax(part[:, i:j + 1].mean(axis=0))) - D) / N * 100, 2)
            return out
        return self.cached(f"scr|{self.stamp(src)}|{[[round(v) for v in p] for p in quad]}", go)

    def clip_shape(self, src, t):
        """(aspect of the real picture, kind) of a clip or image: bars and blurred side fill are not picture"""
        import stills_check as SC

        def go():
            im = SC.src_frame(src, t, self.pr, {})
            if im is None:
                return None
            asp, kind = SC.content_aspect(im)
            return [round(asp, 2), kind, im.width, im.height, round(SC.side_light(im, asp), 2)]
        return self.cached(f"clip3|{self.stamp(src)}|{t:.1f}", go)


def _shown(box, nat, pos):
    """the picture's own rectangle inside an object-fit:contain box"""
    k, _, x, y = _fit_map(box, nat, "contain", pos)
    return [x, y, x + nat[0] * k, y + nat[1] * k]


def _fit_map(box, nat, fit, pos):
    """image px -> page px for an <img> box: (scale x, scale y, left, top)"""
    bw, bh = box[2] - box[0], box[3] - box[1]
    if fit in ("cover", "contain"):
        k = (max if fit == "cover" else min)(bw / nat[0], bh / nat[1])
        px, py = [(float(v[:-1]) / 100 if v.endswith("%") else .5) for v in (pos or "50% 50%").split()[:2]]
        return k, k, box[0] + (bw - nat[0] * k) * px, box[1] + (bh - nat[1] * k) * py
    return bw / nat[0], bh / nat[1], box[0], box[1]


# ------------------------------------------------------------------------------------------------- the rules
def _declared(items, name, text=""):
    for d in items or []:
        p = str(d.get("part") or d.get("src") or "")
        x = str(d.get("text") or "")
        if (p and (p == name or p in name)) or (x and x.lower() in text.lower()):
            return d
    return None


PASS = re.compile(r"^\s*(handover|exit)\b\s*([\d.]+)?", re.I)


def _passing(v, dur, start=False):
    """"handover 5.4" -> the second (of the scene) where the exit begins; for a start, where the scene before is gone. None: nothing declared"""
    q = PASS.match(str(v or ""))
    if not q:
        return None
    if q[2]:
        return min(float(q[2]), dur)
    return min(1., dur) if start else max(0., dur - 1.)


def said_in_page(project, sid):
    """what a device says about itself in its page: {"ends", "starts"} of the root, {part: (ends, starts)} of its parts, the parts that are markers"""
    try:
        page = (Path(project) / "compositions" / f"{sid}.html").read_text(encoding="utf-8")
    except OSError:
        return {}, {}, set()
    root, parts, marks = {}, {}, set()
    for tag in re.findall(r"<[a-z][^>]*\bdata-(?:ends|starts|role)=[^>]*>", page, re.I):
        a = {k.lower(): v for k, v in re.findall(r"""\b(data-[a-z-]+)=["']([^"']*)["']""", tag)}
        said = {k: a["data-" + k] for k in ("ends", "starts") if a.get("data-" + k)}
        if "data-composition-id" in a:
            root = said
        elif said and a.get("data-part"):
            parts[a["data-part"]] = said
        if a.get("data-role", "").lower() == "marker":
            marks.add(a.get("data-part") or "")
    return root, parts, marks


def change_of_picture(project, sid):
    """(seconds in which this scene arrives, seconds in which the next one pushes it away), as transitions.py wrote them into the page (`arrive`)"""
    try:
        q = re.search(r"const TWO_=(\{.*?\}),twin_=", (Path(project) / "compositions" / f"{sid}.html").read_text(encoding="utf-8"))
        d = json.loads(q[1]) if q else {}
    except (OSError, ValueError):
        return 0., 0.
    return len(d.get("in") or []) / 30, len(d.get("out") or []) / 30


def own_words(r, m, project, dur, devices=None):
    """the record's meta plus what its device says about itself (_ends, _starts: seconds of the scene; _marks: marker parts)"""
    root, parts, marks = said_in_page(project, r["id"])
    dev = next((devices[d] for d in str(r.get("reference_device") or "").split("+") if d in (devices or {})), {})
    ends, starts = (m.get(k) or root.get(k) or dev.get(k) for k in ("ends", "starts"))
    labels = list(m.get("labels") or []) + [dict(part=p, leaves="the device says so itself") for p, s in parts.items() if _passing(s.get("ends"), dur) is not None]
    layers = list(m.get("layers") or []) + [dict(part=p, designed="the device says so itself") for p in parts]
    out, come = _passing(ends, dur), _passing(starts, dur, True)
    lead, tail = change_of_picture(project, r["id"])
    if tail:                                                                    # from here on the whole picture flies away with the change to the next scene
        out = min(out if out is not None else dur, dur - tail)
    if lead:
        come = max(come or 0., lead)
    return dict(m, labels=labels, layers=layers, _ends=out, _starts=come, _marks=marks)


def is_marker(x, texts, marks=()):
    """a coloured bar one line high behind a line that also stands without it (a copy of the words, or of a part of the line, laid over them)"""
    c = x["card"]
    if c["part"] in marks:
        return True
    if c["lines"] != 1 or c["box"][3] - c["box"][1] > 2 * max(6., c["line_h"]):
        return False
    own = re.sub(r"\W", "", x["text"]).lower()
    return bool(own) and any(y is not x and own in re.sub(r"\W", "", y["text"]).lower() and _area(_inter(x["ink"], y["ink"])) > .6 * _area(x["ink"]) for y in texts)


def shot_rules(r, m, g, eyes, thr, t0):
    """rows of one shot: (level, t, check, message). r = the shot record, m = its meta, g = its geometry"""
    sid, dev, dur, rows = r["id"], str(r.get("reference_device") or ""), g["dur"], []
    tag = f"{sid} ({dev})" if dev and not dev.startswith("none") else sid

    def add(level, t, check, msg):
        rows.append((level, round(t0 + t, 2), check, f"{tag} {msg}"))

    texts = [x for x in g["texts"] if x["op"] >= .5 and x["size"] > 0]
    shape = lambda x: re.sub(r"[^\W\d_]+", "a", re.sub(r"\d+", "0", x["text"]))
    kinds = {}
    for x in texts:
        kinds[shape(x)] = kinds.get(shape(x), 0) + 1
    decor = {k for k, n in kinds.items() if n >= 8 and "0" in k and k != "0"}      # a cloud of coordinates / codes: a texture, not labels
    texts = [x for x in texts if shape(x) not in decor]
    leaving = m["_ends"] if m.get("_ends") is not None else 9e9                # from here on the device goes, on purpose
    going = lambda t: t >= leaving - .1

    # R6: text cut by a card or by the frame
    done = {}
    for x in texts:
        c = x.get("cut")
        if not c or x["hold"][1] - x["hold"][0] < min(.35, thr) or going(c["at"]):
            continue
        why = _why(_declared(m.get("labels"), x["part"], x["text"]), "leaves", "moves", "cut")
        giant = x["ink"][3] - x["ink"][1] > .28 * H and c["share"] < .12     # a giant word that bleeds a little
        soft = why or x.get("wide") or x.get("faded") or giant
        k = (c["by"], c["side"])
        if k in done and (done[k][0] == "B" or soft):
            continue
        by = "the frame" if c["by"] == "frame" else f"its card ({c['by'][5:]})"
        note = why or ("part of a page wider than the frame" if x.get("wide") else "fades out at the edge" if x.get("faded") else "giant word" if giant else "")
        done[k] = ("W" if soft else "B", c["at"], "text-cut", f'"{x["text"][:40]}" is cut by {by} on the {c["side"]}: {c["px"]:.0f} px out'
                   + (f" ({note})" if note else ": move or shrink it so every letter is inside"))
    for v in done.values():
        add(*v)

    # R10: text margin inside a card
    worst = {}
    for x in texts:
        c = x.get("card")
        if not c or x.get("cut") or x["hold"][1] - x["hold"][0] < min(.35, thr) or going(c["at"]) or is_marker(x, texts, m.get("_marks") or ()):
            continue
        if _why(_declared(m.get("labels"), x["part"], x["text"]), "leaves", "moves") and x["hold"][1] - c["at"] < .1:      # measured while it goes
            continue
        l, t, rr, b = c["margin"]
        if (l < 0 and rr < 0) or (t < 0 and b < 0) or c["media"]:            # a word laid across a picture, not text in a card
            continue
        lh, cw = max(6., c["line_h"]), c["box"][2] - c["box"][0]
        pill = c["lines"] == 1 and c["box"][2] - c["box"][0] < .4 * g["w"] and abs(l - rr) < .5 * lh and (c["box"][3] - c["box"][1] < 2.2 * lh or c["box"][3] - c["box"][1] < 3.5 * lh and abs(t - b) < .5 * lh)      # a tag that wraps its own word, a key with its word in the middle
        k = .1 if pill else .3
        side, v, need = min((("left", l, k * lh), ("right", rr, k * lh), ("top", t, .1 * lh), ("bottom", b, .1 * lh)), key=lambda q: q[1] - q[2])
        if v < need - 1.5 and (c["part"], side) not in worst:
            worst[(c["part"], side)] = ("B", c["at"], "card-margin", f'"{x["text"][:40]}" is {v:.0f} px from the {side} edge of its card '
                                        f'({c["part"]}, {cw:.0f} px wide, letters {lh:.0f} px): needs {need:.0f} px or more, shrink the text or grow the card')
    for v in worst.values():
        add(*v)

    # R8: a label stays, still, until the cut
    real = [x for x in texts if x["hold"][1] - x["hold"][0] >= .35 and x["n_on"] <= 2 and not x.get("wide") and x["vis"][1] >= x["hold"][1] - .1]
    gone, move = [], []
    for x in real:
        d = _declared(m.get("labels"), x["part"], x["text"])
        if going(x["vis"][1]):
            continue
        if x["end_op"] >= .3 * x["op"] and x["tail_v"] - g["moves_out"] > 120 and not _why(d, "moves", "leaves"):
            move.append(x)
        elif x["vis"][1] < dur - .15 and re.search(r"\w", x["text"]) and not _why(d, "leaves", "moves"):        # a lone "?" gives way to its answer: it is no label
            if dur - x["vis"][1] < .25:                                      # the last frames: usually the shot's own exit
                rows.append(("W", round(t0 + x["vis"][1], 2), "label-leaves", f'{tag} "{x["text"][:40]}" fades {dur - x["vis"][1]:.2f} s before the cut: better held to it'))
                continue
            nxt = [y for y in g["texts"] if y is not x and y["op"] >= .5 and y["vis"][1] > x["vis"][1] + .1 and x["vis"][1] - .25 <= y["vis"][0] <= x["vis"][1] + .45]
            if not nxt:
                gone.append(x)
    if move:
        x = max(move, key=lambda q: q["tail_v"])
        add("B", dur - .1, "label-moving", f'"{x["text"][:40]}" is still moving at the cut ({x["tail_v"]:.0f} px/s, the picture {g["moves_out"]:.0f}): finish the move, '
            'or keep it still until the cut')
    for x in list(gone):                                                     # the scene goes on: its picture changes and gets a label of its own
        then = next((y for y in g["texts"] if y is not x and y["op"] >= .5 and x["vis"][1] < y["vis"][0] <= x["vis"][1] + 1.5 and y["vis"][1] >= dur - .15), None)
        if then:
            gone.remove(x)
            rows.append(("W", round(t0 + x["vis"][1], 2), "label-leaves", f'{tag} "{x["text"][:40]}" goes away and "{then["text"][:40]}" comes {then["vis"][0] - x["vis"][1]:.1f} s later: look that the picture changes with it'))
    if gone:
        x = max(gone, key=lambda q: q["size"])
        alone = any(q["vis"][1] > x["vis"][1] + .1 and q["seen"] > .2 for q in g["media"]) or g["tops"][-1]["key"] != "bg"
        ends = [y["vis"][1] for y in real]
        together = len(gone) == len(real) and max(ends) - min(ends) < .35      # the whole title fades over its footage: an exit, not a lost label
        alone = alone and not together
        add("B" if alone else "W", x["vis"][1], "label-leaves", f'"{x["text"][:40]}" goes away {dur - x["vis"][1]:.2f} s before the cut' +
            (" while its picture stays: hold it to the cut, or say data-ends=\"exit <second>\" on the device when it leaves on purpose" if alone else " with the rest of the shot: check that the exit reads as designed"))

    # R3: a panel that shows up before anything on it does
    for c in g["cards"]:
        if c["empty"] >= .15 and c["share"] >= .2 and not _why(_declared(m.get("layers"), c["part"]), "designed"):
            add("B", max(0, c["empty_until"] - c["empty"]), "empty-card", f'the card "{c["part"]}" ({c["share"] * 100:.0f} % of the frame) is empty for {c["empty"]:.2f} s: '
                'bring it in with its content')

    # R1: outlines
    for a in g.get("arrows") or []:
        if a["op"] < .1 and (a["drawn"] >= .97 or a["drawn"] <= .02):                                   # gone by the cut: an exit, or never shown
            continue
        T, x, at = a.get("target"), a.get("text"), round(t0 + dur - .05, 2)
        if a["drawn"] < .97 or a["op"] < .5:
            rows.append(("B", at, "arrow-undrawn", f'{tag} the arrow "{a["part"]}" is {a["drawn"] * 100:.0f} % drawn at the cut: finish it earlier'))
        elif dur - a["done"] < min(.2, .2 * dur):
            rows.append(("B", at, "arrow-undrawn", f'{tag} the arrow "{a["part"]}" is complete only {dur - a["done"]:.2f} s before the cut: draw it earlier'))
        if x and x["gap"] <= max(24, .8 * x["line_h"]) and not (T and not T["gap"]):
            continue                                                         # it points at words
        if not T:
            rows.append(("W", at, "arrow-target", f'{tag} the arrow "{a["part"]}" ends on no card or picture: check by eye that its tip is on its subject'))
            continue
        side = abs(a["dir"][0]) * (T["box"][2] - T["box"][0]) + abs(a["dir"][1]) * (T["box"][3] - T["box"][1])
        what = Path(T["src"]).name if T["src"] else T["part"]
        if T["gap"] > (12 if T["outline"] else 0):
            rows.append(("B", at, "arrow-short", f'{tag} the arrow "{a["part"]}" stops {T["gap"]} px before "{what}": bring its tip inside, close to the subject'))
        elif not T["outline"] and T["depth"] < max(a["size"], .05 * side):
            rows.append(("B", at, "arrow-short", f'{tag} the arrow "{a["part"]}" only touches the border of "{what}" ({T["depth"]} px in): bring its tip inside, close to the subject'))
        elif a.get("under"):
            rows.append(("B", at, "arrow-under", f'{tag} the arrow "{a["part"]}" lies under "{what}": put it above the card it points at'))
    decl = list(m.get("boxes") or [])
    outlines = g["boxes"]
    if len(outlines) > 8 and not decl:                                       # tracking marks all over the picture: a texture
        outlines = []
    for b in outlines:
        L, s = b["line"], b["stroke"]
        if b.get("cut") and not b.get("wide"):
            add("B", b["at"], "box-cut", f'the outline "{b["part"]}" runs {b["cut"]["px"]:.0f} px past the {b["cut"]["side"]} edge of '
                f'{"the frame" if b["cut"]["by"] == "frame" else "its card"}: box the exact words / object inside the card')
        d = max(decl, key=lambda q: _iou([float(v) for v in q["box"]], b["box"]), default=None)
        if d and _iou([float(v) for v in d["box"]], b["box"]) < .6:
            d = None
        if not d and b.get("says"):                                          # the page says it itself: data-target="part" on the outline
            d = dict(box=b["box"], target=b["says"], kind="target")
        ok = False
        if d:                                                                # the device says what it surrounds
            tg = [float(v) for v in d["target"]]
            out_ = {"left": tg[0] - b["box"][0], "top": tg[1] - b["box"][1], "right": b["box"][2] - tg[2], "bottom": b["box"][3] - tg[3]}
            tight = d.get("kind") == "screen"
            tol = s + (6 if tight else max(20., .35 * min(tg[3] - tg[1], 200)))
            bad = _sides(out_, tol, 3)
            if bad:
                add("B", b["at"], "box-fit", f'the outline "{b["part"]}" does not hug its {d.get("kind", "target")}: {_say(bad)} (at most {tol:.0f} px)')
            ok = True
        # what the page itself knows: a picture or a text of the page inside the outline
        near = [q for q in b["media"] if _area(q["seen"]) < .8 * W * H and _iou(q["seen"], L) > .55 and (q["same"] or q["inside"])]
        near = near or [q for q in b["media"] if _area(q["seen"]) < .8 * W * H and _iou(q["seen"], L) > .8]
        if near:
            q = max(near, key=lambda q: _iou(q["seen"], L))
            nat = q["nat"]
            if not nat and q["fit"] == "contain" and q["src"].startswith("assets/") and eyes.path(q["src"]).exists():
                nat = (eyes.clip_shape(q["src"], .5) or [0, 0, 0, 0])[2:4]
            q = _inter(q["seen"], _shown(q["box"], nat, q["pos"])) if nat and nat[0] and q["fit"] == "contain" else q["seen"]
            out_ = {"left": q[0] - L[0], "top": q[1] - L[1], "right": L[2] - q[2], "bottom": L[3] - q[3]}     # line centre outside the picture
            bad = _sides(out_, s / 2 + max(5., .012 * max(L[2] - L[0], L[3] - L[1])), s / 2 + 1.5)
            even = max(out_.values()) - min(out_.values()) < 3 and 0 < max(out_.values()) <= max(18., .012 * W)
            if bad and even and not (d and not tight):                       # the same air on all four sides is a choice
                add("W", b["at"], "box-fit", f'the outline "{b["part"]}" keeps an even {max(out_.values()):.0f} px round its picture: check that the picture fills it')
            elif bad and not (d and not tight):
                add("B", b["at"], "box-fit", f'the outline "{b["part"]}" does not follow the picture inside it: {_say(bad)}: give both the same box')
            ok = True
        inT, Lt = [l for q in b["texts"] if q["same"] or q["inside"] for l in q["lines"]], L
        if not inT:                                                          # words that live in another layer: compare in the frame
            inT, Lt = [l for q in b.get("real_texts") or [] for l in q["lines"]], b["real"]
            inT = [l for l in inT if _area(_inter(l, Lt)) > .5 * min(_area(l), _area(Lt))]
        if inT and not near:
            i0 = [Lt[0] + s / 2, Lt[1] + s / 2, Lt[2] - s / 2, Lt[3] - s / 2]
            cut = [l for l in inT if .12 < _area(_inter(l, i0)) / max(1., _area(l)) < .97]
            if cut:
                add("B", b["at"], "box-through-text", f'the outline "{b["part"]}" crosses a line of text: one box per line, from the words\' real bounds')
            ok = True
        und = [q for q in b["media"] if q["nat"] and not q["video"] and q["src"].startswith("assets/") and q["part"] != b["part"] and _area(_inter(q["seen"], L)) > .5 * _area(L)
               and eyes.path(q["src"]).exists()]
        if und and not near and not b.get("round") and not any(q["inside"] for q in b["texts"]):      # an outline on a page picture: read the words under it (a sticker with words of its own is no outline)
            q = und[-1]
            kx, ky, ox, oy = _fit_map(q["box"], q["nat"], q["fit"], q["pos"])
            bi = [(L[0] - ox) / kx, (L[1] - oy) / ky, (L[2] - ox) / kx, (L[3] - oy) / ky]
            hh = bi[3] - bi[1]
            crop = [max(0, bi[0] - .1 * (bi[2] - bi[0]) - 20), max(0, bi[1] - .8 * hh - 12), min(q["nat"][0], bi[2] + .1 * (bi[2] - bi[0]) + 20), min(q["nat"][1], bi[3] + .8 * hh + 12)]
            if crop[2] - crop[0] > 30 and crop[3] - crop[1] > 20:
                o = eyes.lines(q["src"], crop)
                ls = [l for l in o["lines"] if l[4] >= .6 and (l[3] - l[1]) * ky * (b["box"][3] - b["box"][1]) / max(1, L[3] - L[1]) >= 10]
                hitx = [l for l in ls if min(l[2], bi[2]) - max(l[0], bi[0]) > .25 * min(l[2] - l[0], bi[2] - bi[0])]
                fr = [(l, (min(l[3], bi[3]) - max(l[1], bi[1])) / (l[3] - l[1])) for l in hitx]
                through = [l for l, f in fr if .14 < f < .8]
                inside = [l for l, f in fr if f >= .8]
                if through:
                    add("B", b["at"], "box-through-text", f'the outline "{b["part"]}" cuts through the line "{through[0][5][:36]}": box the exact words, one box per line')
                    ok = True
                elif inside:
                    bad = {}
                    for side, xx in (("left", bi[0]), ("right", bi[2])):     # a side that lands on a letter
                        if any(l[0] + 3 < xx < l[2] - 3 and eyes.ink_at(q["src"], xx, l[1] + .1 * (l[3] - l[1]), l[3] - .1 * (l[3] - l[1])) > .3 for l in inside):
                            bad[side] = 1
                    if bad:
                        add("W", b["at"], "box-through-text", f'the {"/".join(bad)} side of the outline "{b["part"]}" lands on a letter: look at the still')
                    lh = max(l[3] - l[1] for l in inside)
                    gap = max(min(l[1] for l in inside) - bi[1], bi[3] - max(l[3] for l in inside))
                    if not d and gap > 1.1 * lh:
                        add("B", b["at"], "box-fit", f'the outline "{b["part"]}" leaves {gap * ky:.0f} px round its words (letters {lh * ky:.0f} px): fit it to them')
                    ok = True
        if not ok:
            if b.get("round") or b.get("radius", 0) >= .4 * min(L[2] - L[0], L[3] - L[1]):
                add("W", b["at"], "box-undeclared", f'the ring "{b["part"]}": check by eye that it is centred on its subject')
            else:
                add("W", b["at"], "box-undeclared", f'the outline "{b["part"]}" does not say what it surrounds: look that it does; data-target="the part inside it" on the outline and it is measured')

    # R2: a vertical recording shown as a thin strip between two blurred copies of itself
    for q in g["media"]:
        if not q["video"] or q["blur"] >= 4 or q["vis"][1] - q["vis"][0] < max(.6, thr) or not q["src"].startswith("assets/") or not eyes.path(q["src"]).exists():
            continue
        if _area(q["box"]) < .95 * W * H or (q.get("clip") and _area(q["clip"]["box"]) < .97 * W * H):
            continue
        sh = eyes.clip_shape(q["src"], q.get("in", 0) + max(0, q["at"] - q.get("t0", 0)))
        if sh and sh[1] == "blur-sides" and sh[0] < .9:
            if sh[4] < .55 or sh[0] / (sh[2] / sh[3]) * (q["box"][2] - q["box"][0]) >= .97 * W:
                continue                                                         # a screen floating on a dark ground, or zoomed until the recording fills the frame
            plain = not any(x["op"] >= .5 for x in g["texts"]) and q["op"] > .9
            add("B" if plain else "W", q["at"], "strip-fullframe", f'"{Path(q["src"]).stem}" is a vertical recording between two blurred copies of itself: show the recording '
                "alone as a floating screen or in a phone (alternate a full and a close view), or use wide footage" + ("" if plain else "; behind a dark layer it may stay"))

    # R2: footage inside a frame
    ins = m.get("insets") or []
    for q in g["media"]:
        if not q.get("quad") or q["blur"] >= 4 or not (q["video"] or q.get("under")) or q["vis"][1] - q["vis"][0] < min(.3, thr):
            continue
        if not q["src"].startswith("assets/") or not eyes.path(q["src"]).exists():
            continue
        name = f'"{Path(q["src"]).stem}"'
        c = q.get("clip")
        fr = None
        if c and _area(c["box"]) < .97 * _area([0, 0, W, H]):
            e, k = c["el"], c["box"]
            fr = k
            gap = {"left": e[0] - k[0], "top": e[1] - k[1], "right": k[2] - e[2], "bottom": k[3] - e[3]}
            bad = {s_: v for s_, v in gap.items() if v > max(2.5, .004 * (k[2] - k[0]))}
            if q["video"] and bad and _area(_inter(e, k)) > .5 * _area(k):
                add("B", q["at"], "inset-gap", f'{name} does not fill its frame "{c["part"]}": ' + ", ".join(f"{s_} {v:.0f} px empty" for s_, v in bad.items()))
        if q["video"]:
            sh = eyes.clip_shape(q["src"], q.get("in", 0) + max(0, q["at"] - q.get("t0", 0)))
            fb = fr or q["box"]
            a = (fb[2] - fb[0]) / max(1., fb[3] - fb[1])
            if sh and (sh[1] in ("blur-sides", "letterbox") or (sh[0] < .9 and a > 1.15)):
                shown = 16 / 9 / a if a < 16 / 9 else 1                      # a crop to the picture itself hides the bars
                mw = max(q["box"][2] - q["box"][0], (q["box"][3] - q["box"][1]) * sh[2] / sh[3])     # width of the whole clip on the page (cover)
                if not (sh[1] != "full" and (a <= sh[0] * 1.08 or sh[0] / (sh[2] / sh[3]) * mw >= .97 * (fb[2] - fb[0]))):
                    add("B", q["at"], "inset-aspect", f'{name} is {sh[0]:.2f} wide ({"bars" if sh[1] == "letterbox" else "blurred sides" if sh[1] == "blur-sides" else "vertical"}) in a '
                        f'{a:.2f} screen: use footage of the screen\'s shape, crop it to its picture, or show it full frame')
        u = q.get("under")
        dq = any(_iou([min(p[0] for p in i["quad"]), min(p[1] for p in i["quad"]), max(p[0] for p in i["quad"]), max(p[1] for p in i["quad"])],
                      [min(p[0] for p in q["quad"]), min(p[1] for p in q["quad"]), max(p[0] for p in q["quad"]), max(p[1] for p in q["quad"])]) > .8 for i in ins)
        if q["video"] and u and u["nat"] and u["src"].startswith("assets/") and u["src"] != q["src"] and _area(u["box"]) > 2 * _area(q["seen_box"]) and eyes.path(u["src"]).exists():
            kx, ky, ox, oy = _fit_map(u["box"], u["nat"], u["fit"], u["pos"])
            ed = eyes.screen_edges(u["src"], [[(p[0] - ox) / kx, (p[1] - oy) / ky] for p in u["quad"]])
            over = {s_: v for s_, v in ed.items() if v < -.9}
            sides = {}
            for s_, v in over.items():
                sides.setdefault(s_[:-1], []).append(v)
            sides = {s_: min(v) for s_, v in sides.items() if min(v) < -1.4 or len(v) > 1}
            has = len({s_[:-1] for s_ in ed}) >= 3                           # three sides of a real screen: this is a device photo
            if has and sides:
                add("B", q["at"], "inset-spill", f'{name} goes past the real screen of {Path(u["src"]).name}: ' +
                    ", ".join(f"{s_} by {abs(v):.1f} % of its width" for s_, v in sides.items()) + ": take the four corners from the photo's screen, bezel on top")
            elif has and not dq and len(ed) < 6:
                add("W", q["at"], "inset-undeclared", f'{name} sits in a photo ({Path(u["src"]).name}): declare insets=[dict(quad=, at=, src=, src_t=)] so the still is checked too')
    return rows


REST, REST_LOOK, REST_MIN = .5, .4, .3        # s between the last bit of a marker, line, typed text or counter and the cut (or its exit): wanted / under this a look / a stop
KINDS = {"sweep": "marker", "stroke": "line", "bar": "bar", "typed": "typed text", "counter": "counter"}


def rest_rules(r, m, g, t0, cover=0.):
    """R6: what is drawn, typed or counted is complete, and rests, before the scene cuts or its element leaves. cover = s at its end during
    which the next scene already comes in over it: half of that still counts as seen"""
    end, bad = g["dur"] - cover / 2, []
    for q in g.get("grows") or []:
        if m.get("_ends") is not None and q["from"] >= m["_ends"] - .1:       # it belongs to an exit the device declares
            continue
        if _why(_declared(m.get("labels"), q["part"], q.get("text") or ""), "leaves", "moves"):
            continue
        if q["kind"] == "counter" and q["gone"] is not None and q.get("box") and any(abs(x["vis"][0] - q["gone"]) < .12 and _area(_inter(x["ink"], q["box"])) > .5 * _area(q["box"]) for x in g.get("texts") or []):
            continue                                                         # the counter ends in the words that take its place
        if q["gone"] is not None and q["gone"] <= q["done"] + .2 and any(o is not q and abs(o["from"] - q["from"]) < .2 and abs(o["done"] - q["done"]) < .2 and
                                                                         (o["gone"] is None or o["gone"] > q["gone"] + .3) for o in g["grows"]):
            continue                                                         # the pale tip of a pen: it runs before its stroke and goes when the stroke stands
        rest = min(end, end if q["gone"] is None else q["gone"]) - q["done"]
        if rest < REST_LOOK - .02:
            bad.append((rest, q))
    if not bad:
        return []
    rest, q = min(bad, key=lambda x: x[0])
    what = f'{KINDS[q["kind"]]} "{q["part"]}"' + (f' ("{q["text"][:36]}")' if q.get("text") else "")
    goes = f'the scene cuts at {end:.2f}' if q["gone"] is None or q["gone"] > end else f'it leaves at {q["gone"]:.2f}'
    return [("B" if rest < REST_MIN - .02 else "W", round(t0 + q["done"], 2), "cut-early", f'{r["id"]}: the {what} is complete at {q["done"]:.2f} s and {goes} s, {max(0., rest):.2f} s later' +
             (f" (and {len(bad) - 1} more)" if len(bad) > 1 else "") + f": start it earlier or make it faster, it rests {REST} s; on purpose: labels=[dict(part=, leaves=why)] or data-ends")]


def _words(t):
    return re.findall(r"[^\W_]+(?:['\u2019.,][^\W_]+)*", t.lower().replace("\u2019", "'"))


def phrase_rules(r, m, g, voice, t0):
    """R12: words of the spoken line spread over several texts keep one sentence: its order, its punctuation at the end,
    and no half phrase left standing after the voice has moved on"""
    line, rows = str(m.get("line") or ""), []
    lw = _words(line)
    if len(lw) < 3 or not g.get("states"):
        return rows
    tag = f'{r["id"]} ({r.get("reference_device")})'
    ends = set()                                                             # words of the line that do carry a stop
    for k in re.finditer(r"([^\W_]+(?:['\u2019.,][^\W_]+)*)[\"'\u201d\u2019)]*([?!.\u2026:;,\u2014])", line.lower().replace("\u2019", "'")):
        ends.add(len(_words(line[:k.end(1)])) - 1)
    ends.add(len(lw) - 1)

    def place(text):
        w = _words(text)
        for i in range(len(lw) - len(w) + 1):
            if w and lw[i:i + len(w)] == w:
                return i, i + len(w) - 1
        return None
    said, done = {}, set()
    runs = []                                                                # only the words of the line: a flickering chip changes nothing
    for a, now in g["states"]:
        now = [q for q in now if place(q[0])]
        if not runs or [q[0] for q in runs[-1][1]] != [q[0] for q in now]:
            runs.append((a, now))
    for i, (a, now) in enumerate(runs):
        b = runs[i + 1][0] if i + 1 < len(runs) else g["dur"]
        big = max((q[3] for q in now), default=0)
        at = [(place(q[0]), q) for q in now if q[3] >= .12 * big]
        at = [(p, q) for p, q in at if p]
        if at and len(at) == 1 and re.search(r"[?!]$", at[0][1][0].strip()) and at[0][0][1] not in ends and ("p", at[0][1][0]) not in done and b - a > .3:
            done.add(("p", at[0][1][0]))                                     # one word of the line with a mark of its own
            rows.append(("W", round(t0 + a, 2), "phrase-punctuation", f'{tag} "{at[0][1][0]}" carries a mark the voice does not give it ("{line[:60]}"): '
                         "drop the mark, or show the whole phrase"))
        if not at or sum(p[1] - p[0] + 1 for p, _ in at) < min(3, .5 * len(lw)):
            continue
        order = sorted(at, key=lambda q: q[0][0])
        last = max(p[1] for p, _ in at)
        parts = " / ".join(q[0] for _, q in order)
        if len(order) > 1 and b - a > .3:
            for p, q in order:
                if p[1] < last and re.search(r"[?!.]$", q[0].strip()) and not q[0].strip().endswith("..") and p[1] not in ends and ("p", q[0]) not in done:
                    done.add(("p", q[0]))
                    rows.append(("B", round(t0 + a, 2), "phrase-punctuation", f'{tag} "{parts}": "{q[0]}" ends in "{q[0].strip()[-1]}" in the middle of the sentence '
                                 f'"{line[:60]}": one mark, at the end of the whole phrase'))
            read = sorted(at, key=lambda q: (round((q[1][2] + q[1][3] / 2) / max(60., .6 * big)), q[1][1]))
            if [p for p, _ in read] != [p for p, _ in order] and len({p for p, _ in at}) == len(at) and "o" not in done:
                done.add("o")
                rows.append(("B" if b - a > .6 else "W", round(t0 + a, 2), "phrase-order", f'{tag} reads "{" / ".join(q[0] for _, q in read)}" from top to bottom, the voice says "{line[:60]}"'))
        # a half phrase that stays after the voice went on to its next word
        if voice and last not in ends and last + 1 < len(lw):
            nxt = [w for w in voice if w[0] > t0 - .5 and w[0] < t0 + g["dur"] + .5 and _words(w[2])[:1] == [lw[last + 1]]]
            first = [w for w in voice if w[0] > t0 - 1.5 and w[0] < t0 + g["dur"] and _words(w[2])[:1] == [lw[last]]]
            nxt = [w for w in nxt if first and w[0] >= first[0][0]]
            if nxt:
                late = t0 + b - max(nxt[0][0], t0 + a)
                k = (min(p[0] for p, _ in at), last)
                said[k] = max(said.get(k, 0), late) if k in said else late
                if said[k] > .7 and ("f", k) not in done:
                    done.add(("f", k))
                    rows.append(("B", round(t0 + a, 2), "phrase-fragment", f'{tag} shows only "{parts}" for {late:.1f} s after the voice has said the next word '
                                 f'("{line[:60]}"): bring the next words in with the voice, or show the whole phrase'))
    return rows


def list_hint(r, g, t0):
    """R13: three or more lines of the same size stacked at one left edge, and no picture beside them"""
    st = g.get("states") or []
    if not st or any(.03 < q["seen"] < .85 and q["op"] > .5 and q["blur"] < 4 for q in g["media"]):
        return []
    a, now = max(st, key=lambda q: len(q[1]))
    col = max(([q for q in now if abs(q[1] - p[1]) < p[3] and abs(q[3] - p[3]) < .2 * p[3] and re.search(r"[^\W\d_]{3}", q[0])] for p in now), key=len, default=[])
    if len(col) < 3 or len({round(q[2] / 10) for q in col}) < 3 or max(q[3] for q in col) < 28:
        return []
    return [("W", round(t0 + a, 2), "text-list", f'{r["id"]} ({r.get("reference_device")}) is a list of {len(col)} texts ("{col[0][0][:30]}"...) and no picture: '
             "show the real things the line names, unless the reference uses a list for this kind of line")]


def picture_text(r, g, eyes, thr, t0):
    """R6 inside pictures: a page or screenshot whose own text is cut at the card's edge"""
    rows, seen = [], set()
    tag = f'{r["id"]} ({r.get("reference_device")})'
    for q in g["media"]:
        if q["video"] or not q["nat"] or q["op"] < .7 or q["blur"] > 1.5 or q["seen"] < .04 or q["vis"][1] - q["vis"][0] < thr or q["src"] in seen:
            continue
        if not q["src"].startswith("assets/") or q["src"].lower().endswith(".svg") or not eyes.path(q["src"]).exists() or min(q["nat"]) < 60:
            continue
        el, cl = (q["clip"]["el"], q["clip"]["box"]) if q.get("clip") else (q["box"], q["box"])
        kx, ky, ox, oy = _fit_map(el, q["nat"], q["fit"], q["pos"])
        v = _inter([ox, oy, ox + q["nat"][0] * kx, oy + q["nat"][1] * ky], cl)
        if _area(v) < 400:
            continue
        crop = [(v[0] - ox) / kx, (v[1] - oy) / ky, (v[2] - ox) / kx, (v[3] - oy) / ky]
        onscreen = (q["box"][2] - q["box"][0]) / max(1., el[2] - el[0])       # page px -> frame px (camera scale)
        b = q["seen_box"]
        free = {"left": b[0] > 4, "top": b[1] > 4, "right": b[2] < W - 4, "bottom": b[3] < H - 4}   # card edges inside the frame
        if not any(free.values()) or q["seen"] > .92:
            continue
        seen.add(q["src"])
        o = eyes.lines(q["src"], crop)
        ls = [l for l in o["lines"] if l[4] >= .55 and (l[3] - l[1]) * ky * onscreen >= 17 and len(re.sub(r"\W", "", l[5])) >= 2]
        if len(ls) < 2 or o["page"] < .3:                                     # a photo or a poster, not a page
            continue
        X0, Y0, X1, Y1 = [int(round(c)) for c in crop]
        for l in ls:
            lh = l[3] - l[1]
            hit = None
            for side, d, x in (("left", l[0] - X0, X0 + 1), ("right", X1 - l[2], X1 - 1)):
                if free[side] and d < .22 * lh and eyes.ink_at(q["src"], x, l[1] + .08 * lh, l[3] - .08 * lh) > .1:
                    hit = ("B", side)
            for side, d, y in (("top", l[1] - Y0, Y0 + 1), ("bottom", Y1 - l[3], Y1 - 1)):
                if not hit and free[side] and d < .12 * lh and eyes.ink_at(q["src"], y, l[0], l[2], vertical=False) > .12:
                    hit = ("B" if len(ls) <= 8 and lh * ky * onscreen >= 30 else "W", side)
            if hit:
                rows.append((hit[0], round(t0 + q["at"], 2), "picture-text-cut", f'{tag} "{l[5][:36]}" is cut at the {hit[1]} edge of its card ({Path(q["src"]).name}): '
                             "crop the page between words / lines, or leave that part out"))
                break
    return rows


def page_sharp(r, m, g, t0):
    """R41: the words that are marked on a printed page are there to be read. A page = type "page" in the meta, or a marker that names printed words (data-mark), whatever the type
    says: a page that is called a graphic is still a page. One line a scene, the worst mark"""
    page = str(m.get("type") or "").lower() in ("page", "document", "scan")
    worst = None
    for x in g.get("grows") or []:
        b = x.get("box")
        if x["kind"] != "sweep" or not (page or x.get("mark")) or not b or not 8 < b[3] - b[1] < 400:
            continue
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        under = [q for q in g["media"] if q.get("nat") and not q["video"] and q["src"].lower().split("?")[0].endswith((".png", ".jpg", ".jpeg", ".webp")) and q["box"][0] - 40 < cx < q["box"][2] + 40 and q["box"][1] - 40 < cy < q["box"][3] + 40]
        if not under:
            continue
        q = min([q for q in under if _area(q["box"]) > 8 * _area(b)] or under, key=lambda q: _area(q["box"]))      # the page, not a cut-out of the marked words that lies on it
        big, tall = (q["box"][2] - q["box"][0]) / max(1, q["nat"][0]), .7 * (b[3] - b[1])
        why = f"the picture is enlarged {big:.1f} times there, its letters are soft" if big > 3 or big > 2 and tall / big < 14 else f"its letters are about {tall:.0f} px high, 16 is the least" if tall < 16 else ""
        if why and (worst is None or big > worst[0]):
            worst = (big, x, why, q)
    if not worst:
        return []
    _, x, why, q = worst
    return [("B", round(t0 + x["done"], 2), "page-soft", f'{r["id"]} the marked words {repr(x["mark"]) + " " if x.get("mark") else ""}cannot be read ({Path(q["src"]).name}): {why}. A sharper scan of the page, or a clear real photo of the same moment')]


TURN = .5                                       # degrees a thing may stand turned: more is seen
POINTS = re.compile(r"arrow|pointer|line\b|leader|\bhand\b|finger|\barm\b|needle|clock_?hand|string|rope", re.I)


def tilt_said(project):
    """the user's own words that this film may have tilted cards ("tilted" in RUN.json): the channel having them is no reason"""
    try:
        v = json.loads((Path(project).resolve().parent / "RUN.json").read_text(encoding="utf-8")).get("tilted")
    except (OSError, ValueError, AttributeError):
        return ""
    return v if isinstance(v, str) and len(v.split()) >= 3 else ""


_BAKED = {}


def baked_turn(f):
    """degrees a cut picture is turned inside its own file: its outline is a (torn) rectangle that does not lie straight. 0 for every other shape"""
    f = Path(f)
    try:
        key = (str(f), f.stat().st_mtime)
        if key not in _BAKED:
            import cv2
            im = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_UNCHANGED)
            _BAKED[key] = 0.
            if im is not None and im.ndim == 3 and im.shape[2] == 4 and im[..., 3].min() < 40:
                k = 640 / max(im.shape[:2])
                a = (cv2.resize(im[..., 3], None, fx=k, fy=k, interpolation=cv2.INTER_AREA) > 128).astype(np.uint8)
                L = cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
                if L:
                    c = max(L, key=cv2.contourArea)
                    (_, (w, h), turn) = cv2.minAreaRect(c)
                    turn -= 90 * round(turn / 90)
                    if min(w, h) > 24 and cv2.contourArea(c) > .92 * w * h and a.sum() > .85 * w * h:
                        _BAKED[key] = turn
        return _BAKED[key]
    except (OSError, ValueError):
        return 0.


def tilt_rules(r, m, g, t0, level="B", project=None):
    """rule R39: a text, card, label, sticker, sign, document or cut picture that stands turned. What moves at that moment, what points, and what lies in a real 3D camera is not measured as standing;
    in_place="why" (or {part: why}) in the meta: it lies in the perspective of its own photo. turn=degrees in the meta: what a canvas draws turned, the page cannot tell"""
    own, rows, seen = m.get("in_place"), [], []
    if isinstance(own, str) and len(own.split()) >= 3:
        return []
    own = {str(k) for k, v in own.items() if len(str(v).split()) >= 3} if isinstance(own, dict) else set()
    said = m.get("turn")
    L = [dict(part=k, names=[k], kind="canvas", what="declared", turn=float(v), t0=0., t1=g["dur"]) for k, v in (said.items() if isinstance(said, dict) else [("canvas", said)] if said else [])]
    known = {(x["what"], x["part"]): x["turn"] for x in g.get("turned") or []}
    for q in (g.get("media") or []) if project else []:                      # turned already in the file: 1.5 degrees at least, an outline tells no less
        b = q.get("seen_box") or [0, 0, 0, 0]
        if q["src"].lower().endswith((".png", ".webp")) and b[2] - b[0] > 80 and b[3] - b[1] > 40 and not re.search(r"(?:^|_)sh(?:adow)?\d*$", q["part"]) and (own_ := baked_turn(Path(project) / q["src"])):
            t = known.get((q["src"], q["part"]), 0.) + own_
            if abs(own_) >= 1.5 and abs(t) >= 1.5:
                L.append(dict(part=q["part"], names=[q["part"]], kind="picture", what=q["src"], turn=t, t0=q["vis"][0], t1=q["vis"][1]))
    for x in sorted(L + list(g.get("turned") or []), key=lambda x: (-abs(x["turn"]), x["t0"])):
        words = " ".join([*x["names"], Path(x["what"]).stem if x["kind"] == "picture" else ""]).replace("_", " ")
        if abs(x["turn"]) <= TURN or own & set(x["names"]) or x["kind"] != "text" and POINTS.search(words):
            continue
        if any(abs(x["turn"] - q["turn"]) < .15 and (set(x["names"][:1]) & set(q["names"]) or set(q["names"][:1]) & set(x["names"])) for q in seen):      # the words on a turned card turn with it
            continue
        seen.append(x)
    one = []                                                                                    # parts that turn by the same angle at the same time are one thing
    for x in seen:
        q = next((q for q in one if abs(q["turn"] - x["turn"]) < .06 and x["t0"] < q["t1"] and q["t0"] < x["t1"] and x["kind"] == q["kind"] == "picture"), None)
        if q:
            q["also"] = [*q.get("also", []), x["part"]]
        else:
            one.append(dict(x))
    seen = one
    for n, x in enumerate(seen[:4]):
        what = f"'{x['what']}'" if x["kind"] == "text" else Path(x["what"]).name if x["what"] else x["kind"]
        rows.append((level, round(t0 + x["t0"], 2), "tilted", f'{r["id"]} "{x["part"]}" ({what}) stands at {x["turn"]:+.1f} degrees from {x["t0"]:.1f} to {x["t1"]:.1f} s' + (f' (with {", ".join(x["also"][:4])})' if x.get("also") else "") +
                     ": stand it straight" + (', or say in "in_place" what holds it so (in water, in flight, in a hand)' if x["kind"] == "picture" else "") +
                     (f" (and {len(seen) - 4} more in this scene)" if n == 3 and len(seen) > 4 else "")))
    return rows


def film_rules(recs, geo, thr, share, fps, least=.8):
    """R3 / R4 along the film: shots and picture layers shorter than the minimum hold"""
    rows, runs, up = [], [], []
    short_designed = 0
    for i, r in enumerate(recs):
        m, d = r.get("meta") or {}, (r["end_f"] - r["start_f"]) / fps
        t0 = r["start_f"] / fps
        g = geo.get(r["id"])
        why = _why(m, "designed")
        if d < thr - 1e-6:
            if why:
                short_designed += 1
            else:
                rows.append(("B", round(t0, 2), "short-shot", f'{r["id"]} lasts {d:.2f} s (the reference\'s minimum hold is {thr:.2f} s): merge it with its neighbour, '
                             f'lengthen it, or mark it designed="why"'))
        if not g:
            continue
        import flash_pictures
        for at, stood in flash_pictures.from_page(r, g, least, fps):              # rule R38: two whole pictures in one scene, one of them gone at once
            up.append((r["id"], ("B", round(t0 + at, 2), "flash-picture", f'{r["id"]} shows a whole picture for {stood:.2f} s only ({least:.1f} s is the least, 1.5 s with something to read): drop one of the pictures of '
                         "this scene or hold it longer; a declared montage has montage=True or designed=\"why\"")))
        nxt = recs[i + 1] if i + 1 < len(recs) else None
        if nxt and not why and m.get("_ends") is None and d < 2 * thr and g["moves_out"] > 100 and str((nxt.get("meta") or {}).get("transition_in") or "cut").lower() in ("cut", "hard"):
            rows.append(("B", round(t0 + d - .1, 2), "unfinished-move", f'{r["id"]} is {d:.2f} s long and its picture still moves at {g["moves_out"]:.0f} px/s when the hard cut comes: '
                         "give it time to settle, slow the move, or carry the cut with one of the style's transitions"))
        # a numbered picture sequence (a baked burn, tear, dissolve) is one effect, not many layers
        stems = {}
        for p in g["tops"]:
            k = SEQ.match(p["key"])
            if k:
                stems.setdefault(k.group(1), set()).add(k.group(2))
        for p in g["tops"]:
            k = SEQ.match(p["key"])
            key = "fx" if (k and len(stems[k.group(1)]) >= 2) or p["key"] in ("bg", "canvas") or p["key"].startswith(("card:", "data:")) else p["key"]
            a, b = t0 + p["t0"], t0 + p["t1"]
            q = next((x for x in g["media"] if x["src"] == p["key"]), None)
            # the clip of the scene before under a handover's first second, the next one's under its last
            over = (m.get("_starts") is not None and p["t0"] < .05 and p["t1"] <= m["_starts"] + .1) or (m.get("_ends") is not None and p["t0"] >= m["_ends"] - .1)
            layer = [t0 + q["vis"][0], t0 + min(d, q["vis"][1] + 1 / fps)] if q else [a, b]
            if runs and runs[-1]["key"] == key and a - runs[-1]["b"] < .05:
                runs[-1].update(b=b, layer=[min(layer[0], runs[-1]["layer"][0]), max(layer[1], runs[-1]["layer"][1])])
            else:
                runs.append(dict(key=key, a=a, b=b, n=p["n"], sid=r["id"], layer=layer, why=why or over or _why(_declared(m.get("layers"), p["key"]), "designed"),
                                 dev=r.get("reference_device")))
    flagged = {}
    for i, u in enumerate(runs):
        if u["key"] == "fx" or u["n"] < 5 or u["why"]:
            continue
        # the same picture shown again right after (a tear or a wipe over it) is one stay
        stem = lambda k: re.sub(r"^(st|bg|soft|blur)_", "", Path(k).stem)      # st_<clip>_<hash>.jpg = a still of that clip
        kin = lambda x, y: x == y or (min(len(stem(x)), len(stem(y))) >= 5 and (stem(x) in stem(y) or stem(y) in stem(x)))
        same = [v for v in runs[max(0, i - 4):i + 5] if kin(v["key"], u["key"]) and v["a"] - .7 < u["b"] and v["b"] > u["a"] - .7]
        a, b = min(v["a"] for v in same), max(v["b"] for v in same)
        a, b = min(a, u["layer"][0]), max(b, u["layer"][1])
        if b - a < thr - .02:
            flagged.setdefault(u["sid"], []).append((u, b - a))
    byid = {r["id"]: r for r in recs}
    for sid, L in flagged.items():
        d = (byid[sid]["end_f"] - byid[sid]["start_f"]) / fps
        if d < thr:                                                          # already reported as a short shot
            continue
        u, dt = min(L, key=lambda q: q[1])
        rows.append(("B", round(u["a"], 2), "short-layer", f'{sid} ({u["dev"]}) shows "{Path(u["key"]).name}" for {dt:.2f} s only' +
                     (f" (and {len(L) - 1} more)" if len(L) > 1 else "") + f": a stray flash between two beats (minimum {thr:.2f} s); drop it, hold it, or declare layers=[dict(src=, designed=)] "
                     "(a device that takes over from the scene before or gives over to the next: data-starts / data-ends=\"handover\" on its root)"))
    rows += [q for sid, q in up if not any(x[2] in ("short-layer", "short-shot") and x[3].split()[0] == sid for x in rows)]      # said once
    if short_designed > max(2, share * 1.5 * len(recs)):
        rows.append(("W", 0., "short-shot", f"{short_designed} of {len(recs)} shots are marked as designed short shots; the reference has about {share * 100:.0f} % of its shots under {thr:.2f} s"))
    return rows


def voice_words(project):
    f = Path(project) / "words.json"
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
        return [(float(w["start"]), float(w.get("end", w["start"])), str(w.get("word") or w.get("text") or "")) for w in (j.get("words", j) if isinstance(j, dict) else j)]
    except Exception:                                                        # noqa: BLE001
        return []


def records(project):
    """the shot records: shots.json, with the newer build/shots/<ID>.json of a shot written since the last booking; scenes that nobody booked yet are read from build/shots"""
    project = Path(project)
    if not (project / "shots.json").exists():
        recs = [r for r in (json.loads(f.read_text(encoding="utf-8")) for f in sorted((project / "build" / "shots").glob("*.json"))) if isinstance(r, dict) and "start_f" in r]
        if not recs:
            sys.exit(f"no scene to measure: neither {project / 'shots.json'} nor {project / 'build' / 'shots'} has one. Write them, then: shotbook.py book {project} --style STYLE/style.json --words build/words.json")
        return sorted(recs, key=lambda r: r["start_f"]), 30
    sj = json.loads((project / "shots.json").read_text(encoding="utf-8"))
    recs = {r["id"]: r for r in sj["shots"]}
    for i in recs:
        f = project / "build" / "shots" / f"{i}.json"
        if f.exists() and f.stat().st_mtime > (project / "shots.json").stat().st_mtime:
            recs[i] = json.loads(f.read_text(encoding="utf-8"))
    return sorted(recs.values(), key=lambda r: r["start_f"]), sj.get("fps", 30)


def pack_devices(style):
    """{id: its entry} of a style.json (a path), {} without one"""
    try:
        return {d["id"]: d for d in json.loads(Path(style).read_text(encoding="utf-8")).get("devices", [])}
    except (TypeError, OSError, ValueError, KeyError):
        return {}


def run(project, out, style=None, jobs=2, only=None, measured=None):
    t = time.time()
    project = Path(project)
    recs, fps = records(project)
    devices = pack_devices(style)
    recs = [dict(r, meta=own_words(r, r.get("meta") or {}, project, (r["end_f"] - r["start_f"]) / fps, devices)) for r in recs]
    all_recs = recs
    if only:
        recs = [r for r in recs if r["id"] in set(only)]
    geo, failed = measured or geometry(project, out, [r["id"] for r in recs], jobs)
    voice = voice_words(project)
    cover = {a["id"]: max(0., (a["end_f"] - b["start_f"]) / fps) for a, b in zip(all_recs, all_recs[1:])}
    t_probe = time.time() - t
    thr, share = min_hold(style)
    eyes, may_tilt = Eyes(project, out), tilt_said(project)
    rows = [("B", r["start_f"] / fps, "not-measured", f'{r["id"]}: the page could not be measured ({failed.get(r["id"], "no composition")[:160]})') for r in recs if r["id"] not in geo]
    rows += [q for q in film_rules(all_recs, geo, thr, share, fps, flash_least(style)) if not only or q[3].split()[0] in only]

    def one(r):
        g, t0 = geo.get(r["id"]), r["start_f"] / fps
        if not g:
            return []
        try:
            m = r.get("meta") or {}
            return shot_rules(r, m, g, eyes, thr, t0) + rest_rules(r, m, g, t0, cover.get(r["id"], 0.)) + phrase_rules(r, m, g, voice, t0) + list_hint(r, g, t0) + picture_text(r, g, eyes, thr, t0) + page_sharp(r, m, g, t0) + ([] if may_tilt else tilt_rules(r, m, g, t0, project=project))
        except Exception as e:                                               # noqa: BLE001  (a check that breaks never passes)
            return [("B", t0, "not-measured", f'{r["id"]}: {type(e).__name__}: {e}')]
    with ThreadPoolExecutor(max_workers=max(1, min(4, jobs))) as ex:
        for x in ex.map(one, recs):
            rows += x
    eyes.save()
    rows.sort(key=lambda q: q[1])
    return dict(rows=[q[1:] for q in rows if q[0] == "B"], warns=[q[1:] for q in rows if q[0] == "W"], shots=len(recs), measured=len(geo), min_hold=thr,
                seconds=round(time.time() - t, 1), probe_seconds=round(t_probe, 1))


def run_pack(projects, style_dir, style=None, templates=None, jobs=2):
    """the rules on every device's proof: {id: {"rows", "warns"}}. projects = {id: proof project (shots.json)};
    templates = {id: "compositions/x.html"} of a pack without proof projects (style_dir/pack/compositions)"""
    style_dir, out = Path(style_dir), {}
    base = style_dir / "proof" / "_finish"
    pages = {i: style_dir / "pack" / t for i, t in (templates or {}).items() if (style_dir / "pack" / t).is_file()}
    items = [(i, p, base / i, [r["id"] for r in records(p)[0]]) for i, p in projects.items()]
    items += [(i, f.parent.parent, base / i, [f.stem]) for i, f in pages.items()]
    if not items:
        return out
    geo = geometry_many(items, jobs)

    def one(i):
        try:
            if i in pages:                                                   # a bare composition: one shot, no record
                f = pages[i]
                g, eyes, thr = geo[i][0].get(f.stem), Eyes(f.parent.parent, base / i), min_hold(style)[0]
                if not g:
                    return i, dict(rows=[(0., "not-measured", geo[i][1].get(f.stem, "no composition")[:200])], warns=[])
                r = dict(id=f.stem, start_f=0, end_f=round(g["dur"] * 30), reference_device=i, meta={})
                rec = f.parent.parent / "build" / "shots" / f"{f.stem}.json"      # the pack's own example: what it declares counts
                m = (json.loads(rec.read_text(encoding="utf-8")).get("meta") or {}) if rec.exists() else {}
                r["meta"] = own_words(r, {k: m[k] for k in ("layers", "labels", "designed", "ends", "starts") if m.get(k)}, f.parent.parent, g["dur"], pack_devices(style))
                rows = shot_rules(r, r["meta"], g, eyes, thr, 0.) + rest_rules(r, r["meta"], g, 0.) + picture_text(r, g, eyes, thr, 0.) + film_rules([r], {f.stem: g}, thr, 1., 30) + tilt_rules(r, r["meta"], g, 0., project=f.parent.parent)
                eyes.save()
                r = dict(rows=[q[1:] for q in rows if q[0] == "B"], warns=[q[1:] for q in rows if q[0] == "W"])
            else:
                r = run(projects[i], base / i, style, jobs=1, measured=geo[i])
            # a proof is a shot on its own: its length and its hard end belong to the proof, not to the device
            r["rows"] = [q for q in r["rows"] if q[1] not in ("short-shot", "unfinished-move")]
            # what the channel itself does is the kit's to know and the film's to ask: a device that turns or flashes is named here, and stops in a film
            r["warns"] = [q for q in r["rows"] if q[1] in ("tilted", "flash-picture")] + r["warns"]
            r["rows"] = [q for q in r["rows"] if q[1] not in ("tilted", "flash-picture")]
            return i, r
        except Exception as e:                                               # noqa: BLE001
            return i, dict(rows=[(0., "not-measured", f"{type(e).__name__}: {str(e)[:200]}")], warns=[])
    with ThreadPoolExecutor(max_workers=max(1, min(4, jobs))) as ex:
        out.update(ex.map(one, list(projects) + list(pages)))
    return out


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(HERE))
    import stills_check as SC
    SC.below_normal()
    SC.quiet_ocr_threads()
    res = run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    for lv in ("rows", "warns"):
        for q in res[lv]:
            print("B" if lv == "rows" else "W", f"{int(q[0] // 60)}:{q[0] % 60:05.2f}", q[1], "|", q[2])
    print({k: v for k, v in res.items() if k not in ("rows", "warns")}, len(res["rows"]), "blockers", len(res["warns"]), "warnings")
