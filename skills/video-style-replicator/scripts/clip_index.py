#!/usr/bin/env python3
"""
clip_index.py - one look at every clip and every download of a film, made by itself, so that nobody runs ffmpeg to see what is in a file.

    python clip_index.py start FILM                  once per film, by the lead: a quiet background job (one per film, no window). It ends by itself
    python clip_index.py now   FILM [FILE ...]       the same for what is new, here and now; prints where to look
    python clip_index.py look  FILM OUT.jpg "FILE START-END [STEP]" ...     a closer look: one row per 8 moments, each with its second
    python clip_index.py stop  FILM

It reads  FILM/project/assets/*.mp4 (clips, ready to use; the kit's own demo files D01_... are left out)  and  FILM/clips/** (downloads, not cut yet),
and writes FILM/mat/strips/:
    NAME.jpg       a clip: 12 moments with their seconds, its length, size, cuts and what disturbs. A download: one picture per take, "12.4-17.9", in a take over 12 s more of them ("at 34.0"),
                   only takes long enough for a scene, in the file's own seconds: what you order with `source_queue.py cut`
    sheet_01.jpg   12 clips on one picture, in the order they came (a clip keeps its place); only `now` makes these
and FILM/mat/clips_index.md: one line per file with length, size, hard cuts, black bars, a logo or caption that stands still, the source, and for a download
the scenes it serves already. A clip made by `source_queue.py cut` is measured there, not again here.

What it can see: hard cuts (15 pictures a second in a clip, 4 or 8 in a download; only a change of the whole picture is one), black bars, and in a download whose picture
changes a logo, caption or watermark that stays at one place ("LOGO OR CAPTION tr" = top right; "middle": the mark of a preview). Not found, look at the picture: a soft
cross-fade, running captions, a mark on a scene that itself stands still.
A download over 25 min is only sampled at its key pictures. FILE is a path, a file name or its beginning (an id is enough; "s2_tower/coverr_1" names the folder too).
`look` is done by the small server of this computer (lib/desk.py): it answers in a second or two and holds nothing while it waits. It is the quick way: `now` reads whole files, minutes for many.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
if __name__ == "__main__" and sys.argv[1:2] == ["look"]:                                       # before anything large is loaded
    import desk
    if (_code := desk.ask("look", sys.argv[2:])) is not None:
        sys.exit(_code)
import argparse
import hashlib
import json
import re
import subprocess
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import cut_orders  # noqa: E402
from cut_orders import NOWIN, VIDEO, ff, left_behind, find_file, find_part, label_time, probe, real_bars, serves, source_of, with_dash  # noqa: E402  (standard library only)

W, H = 320, 180                         # the size the pictures are read in
LONG_S = 1500.0                         # a download longer than this: only its key pictures are read
TAKE_S, SHORT_S = 1.6, .9               # the shortest take of a download worth showing; of one under two minutes (an advert is cut fast)
PER_SHEET = 12
IDLE_S = 45 * 60                        # the background job ends when nothing new came for so long
PACE = 20e6, 2.5e6                      # bytes of a download read in a second, on a free computer and beside eight writers: the first guess of `now`
KIT = re.compile(r"^D\d\d_")


# ---------------------------------------------------------------------------------------------------- reading a file
def frames(path, fps, w, h, ss=None, t=None, keys=False, quick=False):
    """small RGB pictures of a file, one after the other: picture k shows second k / fps. quick: half the work (pictures nobody else needs are not
    decoded, block edges not smoothed), a second right to a tenth: for the takes of a long download.
    The processor does it, the graphics card belongs to the film camera: fifty small programs on the card stood still for minutes, on the processor each needs a second"""
    import numpy as np
    head = ["-skip_frame", "nokey"] if keys else ["-skip_frame", "noref", "-skip_loop_filter", "all"] if quick else []
    cmd = [ff("ffmpeg"), "-nostdin", "-v", "error", *head] + (["-ss", f"{ss:.3f}"] if ss else []) + (["-t", f"{t:.3f}"] if t else [])
    cmd += ["-i", str(path), "-an", "-sn", "-vf", f"fps={fps:.5f}:round=up:start_time=0,scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, bufsize=w * h * 3 * 4, creationflags=NOWIN)
    some = False
    try:
        while len(b := p.stdout.read(w * h * 3)) == w * h * 3:
            some = True
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    finally:
        p.stdout.close()
        if p.poll() is None and some:
            p.kill()
        p.wait()


def small(f):
    """64x36 grey, for the cuts"""
    import numpy as np
    g = f[..., 1].astype(np.float32)
    h, w = g.shape[0] // 36 * 36, g.shape[1] // 64 * 64
    return g[:h, :w].reshape(36, h // 36, 64, w // 64).mean(axis=(1, 3)) if h and w else g


def is_cut(d, k):
    """a jump that stands out from the pictures round it (a whip pan or a shaking hand does not)"""
    near = sorted(d[max(0, k - 6):k] + d[k + 1:k + 7])
    return d[k] > 14 and d[k] > 3.0 * (near[len(near) // 2] if near else 0) and d[k] > 1.8 * (near[-2] if len(near) > 3 else 0)


def part_only(a, b):
    """did only a part of the picture change from a to b (both from small)? A machine that works in steps, a hand that comes in: a jump, but no cut. Told by the 4x4 fields with
    something on them: a third of them stays as it was, or an eighth and the light of the whole is the same"""
    import numpy as np
    if a.shape != (36, 64) or b.shape != (36, 64):
        return False
    f, d = lambda x: x.reshape(9, 4, 16, 4), np.abs(a - b)
    lit = np.maximum(f(a).std(axis=(1, 3)), f(b).std(axis=(1, 3))) > 4
    stays = float((f(d).mean(axis=(1, 3))[lit] <= 6).mean()) if lit.sum() > 10 else 0
    return stays >= .35 or stays >= .12 and np.abs(np.sort(a, axis=None) - np.sort(b, axis=None)).mean() < .3 * d.mean()


def bars(pics):
    """black bars as (left, top, right, bottom) shares of the picture that stays, or None"""
    import numpy as np
    top = np.max([p.max(axis=2) for p in pics], axis=0)
    rows, cols = np.percentile(top, 98, axis=1) > 20, np.percentile(top, 98, axis=0) > 20
    if not rows.any() or not cols.any():
        return None
    a, b, c, d = cols.argmax(), len(cols) - cols[::-1].argmax(), rows.argmax(), len(rows) - rows[::-1].argmax()
    h, w = top.shape
    if not real_bars(w, h, a, c, b - a, d - c):
        return None
    return [round(a / w, 3), round(c / h, 3), round(b / w, 3), round(d / h, 3)]


PLACES = (("tl", (0, .33), (0, .4)), ("top", (0, .25), (.4, .6)), ("tr", (0, .33), (.6, 1)), ("middle", (.33, .67), (0, 1)), ("bl", (.67, 1), (0, .4)), ("bottom", (.7, 1), (.4, .6)), ("br", (.67, 1), (.6, 1)))


def _inside(low, box):
    """without the rim of the picture and the edges of its black bars: they are no logo"""
    h, w = low.shape
    for x in (box[0] * w, box[2] * w) if box else ():
        low[:, max(0, int(x) - 3):int(x) + 4] = False
    for y in (box[1] * h, box[3] * h) if box else ():
        low[max(0, int(y) - 3):int(y) + 4] = False
    low[:2] = low[-2:] = low[:, :2] = low[:, -2:] = False
    return low


def marked(pics, box=None):
    """the places of a pale mark (PREVIEW, the name of a station) over a picture that changes, from about 40 moments of the whole file: what lies behind it differs every time, the step
    of brightness at its letters does not. [] = none, or the scene itself stands still and nothing can be told (a clip of some seconds is mostly like that)"""
    import numpy as np
    if len(pics) < 20:
        return []
    g = np.stack([p.astype(np.float32).mean(axis=2) for p in pics])
    on = _inside(np.hypot(np.median(np.diff(g, axis=2, prepend=g[:, :, :1]), axis=0), np.median(np.diff(g, axis=1, prepend=g[:, :1]), axis=0)) > 4, box)
    h, w = on.shape
    if on.mean() > .065:
        return []

    def round_(a):                                                # the mean of the 21 x 13 points round each point
        c = np.cumsum(np.cumsum(np.pad(a, ((7, 6), (11, 10)), mode="edge"), 0, np.float64), 1)
        return (c[13:, 21:] - c[:-13, 21:] - c[13:, :-21] + c[:-13, :-21]) / 273
    thick = round_((on & (round_(g.std(axis=0)) > 7)).astype(np.float32)) > .42
    return [n for n, (y0, y1), (x0, x1) in PLACES if thick[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].sum() >= 25]


def standing(pics, box=None):
    """what stays at one place while the picture changes (a logo, a caption, a banner): words such as ["tr"]; None when the picture hardly changes"""
    import numpy as np
    if len(pics) < 4:
        return None
    g = np.stack([p.astype(np.float32).mean(axis=2) for p in pics])
    if float(np.median(np.abs(np.diff(g, axis=0)).mean(axis=(1, 2)))) < 9:
        return None
    e = np.maximum(np.abs(np.diff(g, axis=2, prepend=g[:, :, :1])), np.abs(np.diff(g, axis=1, prepend=g[:, :1])))
    low = _inside(np.percentile(e, 15, axis=0) > 14, box)         # an edge in nearly every picture
    h, w = low.shape
    out = []
    for name, (y0, y1), (x0, x1) in PLACES:
        if low[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].sum() >= (40 if name == "middle" else 22):
            out.append(name)
    return out if len(out) < 4 else []                            # everywhere: the scene itself stands still


def measure(path, clip, given=None):
    """everything the pictures and the list need, from one reading of the file; given: (its small pictures at 15 a second, seconds), made while it was cut"""
    import numpy as np
    w0, h0, fps0, dur = (1920, 1080, 30.0, given[1]) if given else probe(path)
    k = min(W / w0, H / h0)
    w, h = max(2, round(w0 * k / 2) * 2), max(2, round(h0 * k / 2) * 2)
    keys, least = not clip and dur > LONG_S, SHORT_S if dur < 120 else TAKE_S
    fps = 15.0 if clip else .25 if keys else 8.0 if dur < 240 else 4.0
    info = {"len": round(dur, 2), "w": w0, "h": h0, "fps": round(fps0, 2), "clip": clip}
    if clip:
        F = given[0] if given else [f.copy() for f in frames(path, fps, w, h)]
        if not F:
            raise ValueError("no picture could be read")
        g = [small(f) for f in F]
        d = [0.0] + [float(np.abs(a - b).mean()) for a, b in zip(g, g[1:])]
        cuts = [i for i in range(1, len(d)) if is_cut(d, i) and not part_only(g[i - 1], g[i])]
        cuts = [i for k, i in enumerate(cuts) if not k or i - cuts[k - 1] > 2]
        info["cuts"] = [round(i / fps, 2) for i in cuts]
        at = [round((len(F) - 1) * (i + .5) / 12) for i in range(12)]
        some = [F[i] for i in at]
        pics = [(F[i], f"{i / fps:.1f}") for i in at]
        info["still"] = bool(np.median(d[1:] or [0]) < .15 and max(d) < 2)
    else:
        takes, cur, d, last, n, moved, thin = [], [], [], None, 0, set(), []
        step = max(1, int(dur * fps / 40))
        raw = []                                          # (jump, picture kept) ; the pictures of the running take are thinned out
        for f in frames(path, fps, w, h, keys=keys, quick=fps < 10):
            s = small(f)
            d.append(0.0 if last is None else float(np.abs(s - last).mean()))
            if d[-1] > 14 and part_only(last, s):
                moved.add(n)
            if n % step == 0:
                thin.append(f.copy())
            last = s
            raw.append(f.copy())
            i = n - 7                                     # seven pictures later it is clear whether this was a cut
            if i > 0 and cur and (keys or is_cut(d, i) and i not in moved):
                a = takes[-1][1] if takes else 0
                takes.append((a, i, _middle(cur)))
                cur = []
            if i >= 0:
                cur.append((i, raw.pop(0)))
                if len(cur) > 24:
                    cur = cur[::2]
            n += 1
        a = takes[-1][1] if takes else 0
        cur += [(max(0, n - 7) + j, f) for j, f in enumerate(raw)]
        if cur:
            takes.append((a, n, _middle(cur)))
        if not takes:
            raise ValueError("no picture could be read")
        some = [t[2] for t in takes][:: max(1, len(takes) // 40)]
        pics, info["takes"], dark = [], [], 0
        for a, b, f in takes:
            a, b = a / fps, min(dur, b / fps)
            if keys:
                pics.append((f, label_time(a)))
                continue
            a, b = a + (1.1 / fps if a else 0), b - (1.1 / fps if b < dur - .3 else 0)          # stay clear of the cut itself
            if b - a < least:
                continue
            if f.mean() < 14 or f.std() < 6:
                dark += 1
                continue
            info["takes"].append([round(a + .049, 1), round(b - .049, 1)])
            pics.append((f, f"{label_time(a)}-{label_time(b)}"))
            if b - a > 12 and not keys:                   # a walk without a cut: one picture hides what it passes
                gap, t0 = max(4.0, (b - a) / 14), a
                for k, g in enumerate(thin):
                    s = k * step / fps
                    if a + 1 < s < b - 1 and s - t0 >= gap - .01 and len(pics) < 72:
                        pics.append((g, f"at {label_time(s)}"))
                        t0 = s
        info["cuts"], info["sampled"] = len(takes) - 1 if not keys else None, keys
        info["empty"], info["least"] = dark, least
        info["barred"] = [[round(a / fps, 1), round(b / fps, 1)] for a, b, f in takes if bars([f])]
    info["bars"] = bars(some)
    info["stands"] = None if clip else sorted({*((standing(some, info["bars"]) or []) if len(info["takes"]) > 4 else []), *marked(thin, info["bars"])})
    return info, pics


def _middle(cur):
    return cur[len(cur) // 2][1]


# ---------------------------------------------------------------------------------------------------- pictures
def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def grid(pics, cols, w, h, head=""):
    """labelled pictures in rows, with a line of text on top"""
    from PIL import Image, ImageDraw
    top, rows = (22 if head else 0), (len(pics) + cols - 1) // cols
    s = Image.new("RGB", (cols * w, top + rows * h), (0, 0, 0))
    dr, f, f2 = ImageDraw.Draw(s), _font(14), _font(13)
    for k, (p, text) in enumerate(pics):
        im = Image.fromarray(p)
        q = min(w / im.width, h / im.height)
        im = im.resize((max(1, round(im.width * q)), max(1, round(im.height * q))), Image.BILINEAR)
        x, y = k % cols * w, top + k // cols * h
        s.paste(im, (x + (w - im.width) // 2, y + (h - im.height) // 2))
        dr.rectangle((x, y, x + dr.textlength(text, font=f2) + 6, y + 16), fill=(0, 0, 0))
        dr.text((x + 3, y + 1), text, fill=(255, 225, 0), font=f2)
    if head:
        dr.text((6, 3), head, fill=(255, 255, 255), font=f)
    return s


def save(im, path):
    tmp = Path(path).with_name(f".{os.getpid()}_{Path(path).name}")
    im.save(tmp, quality=86)
    for _ in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:                           # somebody is looking at it
            time.sleep(.1)
    tmp.unlink(missing_ok=True)


def words(x):
    """what a line of the list says about a file, after its name"""
    out = [f"{x['len']:.1f} s", f"{x['w']}x{x['h']}"]
    if x["clip"]:
        out.append("cut at " + ", ".join(f"{c:g}" for c in x["cuts"]) if x["cuts"] else "one take")
        out += [f"STRAY PICTURE AT THE {w}" for w, on in (("START", x["cuts"] and x["cuts"][0] <= .2), ("END", x["cuts"] and x["cuts"][-1] >= x["len"] - .2)) if on]
        if x.get("still"):
            out.append("STANDS STILL")
    elif x.get("sampled"):
        out.append("long: one picture every 4 s, takes not measured")
    else:
        out.append(f"{len(x['takes'])} takes of {x['least']:g} s or more, {x['cuts']} cuts")
    if x["bars"]:
        out.append("BLACK BARS")
    if x["stands"]:
        out.append("LOGO OR CAPTION " + " ".join(x["stands"]))
    return " | ".join(out)


# ---------------------------------------------------------------------------------------------------- one film
_LATER, _WAITS = threading.Lock(), set()


class Film:
    def __init__(self, film):
        self.film = Path(film).resolve()
        if not self.film.is_dir():
            raise SystemExit(f"clip_index: no such folder: {film}")
        self.out = self.film / "mat" / "strips"
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "data").mkdir(exist_ok=True)
        self.size = {}

    def files(self):
        """the videos of the film: [(path, stat)]; a file that is still being written is left for the next look"""
        found = []
        a = self.film / "project" / "assets"
        if a.is_dir():
            found += [Path(e.path) for e in os.scandir(a) if e.name.lower().endswith(VIDEO) and not KIT.match(e.name)]
        for d, sub, names in os.walk(self.film / "clips"):
            sub[:] = [s for s in sub if not s.startswith(".")]
            found += [Path(d) / n for n in names if n.lower().endswith(VIDEO)]
        out = []
        for p in found:
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size > 2000 and not p.name.startswith((".", "~")):
                out.append((p, st))
        return out

    def name(self, p):
        r = p.relative_to(self.film)
        parts = r.parts[2:] if r.parts[0] == "project" else r.parts[1:]
        n = "_".join(parts)
        return re.sub(r"[^\w.-]+", "_", n[: n.rfind(".")])

    def card(self, p):
        return self.out / "data" / (self.name(p) + ".json")

    def read(self, p):
        try:
            return json.loads(self.card(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def known(self, p):
        """the card of a file, when the file is still the one that was measured: nobody has to ask ffprobe again"""
        x = self.read(p)
        try:
            st = Path(p).stat()
        except OSError:
            return None
        return x if x and x.get("len") and x["stamp"] == [st.st_size, st.st_mtime_ns] else None

    def todo(self, only=None):
        new = []
        for p, st in self.files():
            if only is not None and p not in only:
                continue
            x = self.read(p)
            if x and x["stamp"] == [st.st_size, st.st_mtime_ns]:
                continue
            if self.size.get(p) != st.st_size and time.time() - st.st_mtime < 4 and only is None:         # still growing
                self.size[p] = st.st_size
                continue
            new.append((p, st))
        return sorted(new, key=lambda q: ("project" in q[0].relative_to(self.film).parts[:1], q[1].st_mtime))   # downloads first: somebody waits for them

    def make(self, p, st, given=None, source=None):
        """the picture and the card of one file; False when another program makes it at this moment. given: see measure; source: [page, second] when it is known"""
        (self.out / "data").mkdir(exist_ok=True)
        busy = self.card(p).with_suffix(".busy")
        try:
            if time.time() - busy.stat().st_mtime < 240:
                return False
            busy.unlink()
        except OSError:
            pass
        try:
            os.close(os.open(busy, os.O_CREAT | os.O_EXCL))
        except OSError:
            return False
        try:
            old, n = self.read(p) or {}, self.name(p)
            rel = p.relative_to(self.film).as_posix()
            x = {"file": rel, "stamp": [st.st_size, st.st_mtime_ns], "first": old.get("first") or time.time()}
            try:
                info, pics = measure(p, rel.startswith("project/"), given)
            except Exception as e:  # noqa: BLE001  (a broken file is said, once)
                x["error"] = f"{type(e).__name__}: {e}"[:160]
            else:
                x.update(info)
                head = f"{n}   {words(x)}"
                if x["clip"]:
                    save(grid(pics, 6, 266, 150, head), self.out / f"{n}.jpg")
                    save(grid(pics[::2] + pics[-1:], 7, 228, 128, head), self.out / "data" / f"{n}.row.jpg")
                    x["pics"] = [f"{n}.jpg"]
                else:
                    x["pics"] = []
                    for i in range(0, min(len(pics), 192), 48):
                        q = f"{n}{'' if i == 0 else f'_{i // 48 + 1}'}.jpg"
                        save(grid(pics[i:i + 48], 8, 200, 112, head), self.out / q)
                        x["pics"].append(q)
                    x["shown"] = min(len(pics), 192)
            x["source"] = source or source_of(self.film, p)
            tmp = self.card(p).with_suffix(f".{os.getpid()}")
            tmp.write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.card(p))
        finally:
            busy.unlink(missing_ok=True)
        return True

    def cards(self):
        out = []
        for f in (self.out / "data").glob("*.json"):
            try:
                x = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            x["gone"], x["name"] = not (self.film / x["file"]).exists(), f.stem
            out.append(x)
        return sorted(out, key=lambda x: x["first"])

    def write_later(self):
        """the list, two seconds from now, once for all the orders of these seconds (it reads the cards of the whole film)"""
        with _LATER:
            if self.film in _WAITS:
                return
            _WAITS.add(self.film)

        def go():
            time.sleep(2)
            with _LATER:
                _WAITS.discard(self.film)
            try:
                self.write()
            except OSError:                                # the film's folder went away
                pass
        threading.Thread(target=go, daemon=True).start()

    def write(self, sheets=False):
        """the list, from the cards; sheets: also the pictures with 12 clips each (only `now` makes them: in a whole film nobody opened one)"""
        cards = self.cards()
        clips = [x for x in cards if x.get("clip")]
        where = {}
        for i in range(0, len(clips) if sheets else 0, PER_SHEET):
            from PIL import Image
            part, name = clips[i:i + PER_SHEET], f"sheet_{i // PER_SHEET + 1:02d}.jpg"
            for x in part:
                where[x["name"]] = name
            mark = hashlib.sha1(json.dumps([(x["name"], x["stamp"], x["gone"]) for x in part]).encode()).hexdigest()[:16]
            note = self.out / "data" / (name + ".is")
            if (self.out / name).exists() and note.exists() and note.read_text() == mark:
                continue
            rows = []
            for x in part:
                try:
                    if not x["gone"]:
                        rows.append(Image.open(self.out / "data" / f"{x['name']}.row.jpg").convert("RGB"))
                except OSError:
                    pass
            if rows:
                s = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)))
                y = 0
                for r in rows:
                    s.paste(r, (0, y))
                    y += r.height
                save(s, self.out / name)
                note.write_text(mark)
        src = lambda x: f" | {x['source'][0]} +{x['source'][1]:g}" if x.get("source") else ""  # noqa: E731
        used = serves(self.film)
        busy = lambda x: f" | ALREADY SERVES SCENES {' '.join(used[key])}" if used.get(key := (x.get("source") or [None])[0] or Path(x["file"]).name) else ""  # noqa: E731
        L = ["# Clips and downloads of this film (written by clip_index.py; do not edit)", "One picture per file: mat/strips/NAME.jpg.", "",
             "## Clips, ready to use (project/assets)"]
        L += [f"- {Path(x['file']).name} | {words(x)}{src(x)} | {where.get(x['name'], x['pics'][0] if x.get('pics') else '')}" for x in clips if not x["gone"]]
        L += ["", "## Downloads, not cut (clips/): takes in the file's own seconds; order with `source_queue.py cut`"]
        for x in cards:
            if x in clips or x["gone"]:
                continue
            if x.get("error"):
                L.append(f"- {x['file']} | COULD NOT BE READ: {x['error']}")
                continue
            t = x.get("takes") or []
            best = sorted(sorted(t, key=lambda q: q[0] - q[1])[:12])
            L.append(f"- {x['file']} | {words(x)}{src(x)}{busy(x)} | {', '.join(x['pics'])}" + ("" if not best else " | longest: " + ", ".join(f"{a:g}-{b:g}" for a, b in best)))
        tmp = self.film / "mat" / f".clips_index.{os.getpid()}"
        tmp.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
        for _ in range(20):
            try:
                os.replace(tmp, self.film / "mat" / "clips_index.md")
                return
            except PermissionError:
                time.sleep(.1)
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------------------------------- the background job
def hold(film):
    """the lock of the one background job of a film: a file kept open and locked, so that it is free when the job dies"""
    f = open(film.out / "data" / "watch.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def watch(film, hours):
    from concurrent.futures import ThreadPoolExecutor
    (film.out / "data").mkdir(exist_ok=True)
    held = hold(film)
    if not held:
        print("clip_index: this film has its job already")
        return 0
    t0 = last = time.time()
    stop, report = film.out / "data" / "stop", film.film / "RUN_REPORT.md"
    stop.unlink(missing_ok=True)
    print(f"clip_index: watching {film.film.name}, pid {os.getpid()}", flush=True)
    import host
    app = host.owner()

    def over():
        try:
            closed = report.stat().st_mtime > t0 and "## Not finished" not in report.read_text(encoding="utf-8")
        except OSError:
            closed = False
        return host.gone(app) or not film.film.exists() or stop.exists() or (film.film / "watch.stop").exists() or closed or time.time() - t0 > hours * 3600 or time.time() - last > IDLE_S

    def one(job):
        try:
            return film.make(*job)
        except Exception as e:  # noqa: BLE001  (a file that went away, a full disk: said in the log, tried again)
            print(f"{time.strftime('%H:%M:%S')} {job[0].name}: {e}", flush=True)
            return False
    with ThreadPoolExecutor(2) as pool:
        while not over():
            for n in left_behind(film.film):
                print(f"{time.strftime('%H:%M:%S')} EMPTY FILE REMOVED: project/assets/{n}", flush=True)
                with open(film.film / "mat" / "clips_cut.md", "a", encoding="utf-8") as f:
                    f.write(f"- {n} | EMPTY FILE REMOVED, its maker was stopped: make it again\n")
            new = film.todo()
            if new:
                last = time.time()
                if any(pool.map(one, new[:8])):           # a few at a time: the list and the sheets grow while the rest is read
                    film.write()
                print(f"{time.strftime('%H:%M:%S')} {len(new)} new, {time.time() - last:.1f} s", flush=True)
            time.sleep(.3 if len(new) > 8 else 2)
    held.close()
    print("clip_index: over", flush=True)
    return 0


def start(film, hours=8.0):
    (film.out / "data").mkdir(exist_ok=True)
    held = hold(film)
    if not held:
        return "clip_index: runs already"
    held.close()
    log = open(film.out / "data" / "watch.log", "a", encoding="utf-8")
    flags = 0x00000200 | 0x08000000 | 0x00000020 if os.name == "nt" else 0           # own group, no window; normal: below it two downloads
    # took 200 s beside eight writers, and a picture that comes late is a contact sheet somebody makes by hand
    import host
    host.owner()                                            # this command ends at once: the watcher learns from here whose it is
    p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "watch", str(film.film), "--hours", str(hours)], stdout=log, stderr=log,
                         stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True, cwd=str(HERE), start_new_session=os.name != "nt")
    return f"clip_index: watches {film.film.name} (pid {p.pid}); pictures in mat/strips/, list mat/clips_index.md"


def now_(film, names=()):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    only = {find_file(film.film, n) for n in names} if names else None
    for again in (0, 1):                    # a file younger than 4 s is left out by the first look; when it stands still a second later, it is whole
        new, t0, done = film.todo(only), time.time(), 0
        every, told, n = sum(st.st_size for _, st in new) or 1, -20, 0
        if len(new) > 8:
            a, b = (max(1, round(every / x / 60)) for x in PACE)
            print(f"{len(new)} files, {every / 1e6:.0f} MB: about {a} min on a free computer, up to {b} on a full one. The quick way to see one: clip_index.py look FILM OUT.jpg \"FILE 0-60\"", flush=True)
        with ThreadPoolExecutor(2) as pool:                                          # two at once, as the background job
            jobs = {pool.submit(film.make, p, st): st.st_size for p, st in new}
            for j in as_completed(jobs):
                j.result()
                done, n, gone = done + jobs[j], n + 1, time.time() - t0
                if gone - told > 30 and n < len(new):
                    told = gone
                    print(f"  {n} of {len(new)} after {gone:.0f} s, about {gone * (every - done) / done / 60:.1f} min more", flush=True)
        if again or not film.size:
            break
        time.sleep(1)
    film.write(sheets=True)


# ---------------------------------------------------------------------------------------------------- a closer look
def look(film, out, asks, base=None):
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image
    jobs, lost = [], []
    for a in asks:
        m = re.match(r"^\s*(.+?)[\s:]+([\d.:]+)\s*-\s*([\d.:]+)(?:[\s:/]+([\d.]+))?\s*$", a)
        if not m:
            raise SystemExit(f"clip_index look: not understood: {a!r}. Write \"FILE START-END [STEP]\", seconds")
        s = [sum(float(v) * 60 ** k for k, v in enumerate(reversed(t.split(":")))) for t in (m[2], m[3])]
        step = float(m[4]) if m[4] else max(.1, (s[1] - s[0]) / 16)
        try:
            p, off = find_part(film.film, m[1], *s, base)
            jobs.append((p, s[0] - off, s[1] - off, step))
        except SystemExit as e:                           # the others are shown all the same
            lost.append(f"{a.strip()!r}: {e}")

    def one(j):
        p, a, b, step = j
        c = film.known(p)
        w0, h0, dur = (c["w"], c["h"], c["len"]) if c else [probe(p)[i] for i in (0, 1, 3)]
        k = min(W / w0, H / h0)
        n = min(64, int((min(b, dur) - a) / step + 1e-6) + 1)
        if n < 1:
            return lost.append(f"{p.name} is {dur:.1f} s long, {a:g}-{b:g} is not in it")
        F = [(f.copy(), f"{a + i * step:.2f}") for i, f in zip(range(n), frames(p, 1 / step, max(2, round(w0 * k / 2) * 2), max(2, round(h0 * k / 2) * 2), ss=a, t=(n - 1) * step + .12, quick=step >= .2))]
        return grid(F, 8, 200, 112, f"{film.name(p)}   {a:g}-{b:g} s, one picture every {step:g} s")
    if cut_orders.LINE:
        G = cut_orders.LINE.map(one, jobs, "looks")
    else:
        with ThreadPoolExecutor(4) as pool:
            G = list(pool.map(one, jobs))
    G = [g for g in G if g]
    for x in lost:
        print(f"LEFT OUT {x}")
    if not G:
        raise SystemExit("clip_index look: nothing to show")
    s = Image.new("RGB", (1600, sum(g.height for g in G)))
    y = 0
    for g in G:
        s.paste(g, (0, y))
        y += g.height
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    s.save(out, quality=88)
    print(f"{out}: {len(G)} looks, {s.width}x{s.height}")


def main(argv=None, base=None):
    """base: the folder the words are meant from, when the server (desk.py) does the work of a caller elsewhere"""
    if base is None and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("start", "watch"):
        s = sp.add_parser(c); s.add_argument("film"); s.add_argument("--hours", type=float, default=8.0)
    s = sp.add_parser("now"); s.add_argument("film"); s.add_argument("files", nargs="*")
    s = sp.add_parser("look"); s.add_argument("film"); s.add_argument("out"); s.add_argument("asks", nargs="+", metavar="'FILE START-END [STEP]'")
    s = sp.add_parser("stop"); s.add_argument("film")
    a = ap.parse_args(with_dash(sys.argv[1:] if argv is None else argv))
    film = Film(Path(base or ".") / a.film)
    if a.cmd == "start":
        print(start(film, a.hours))
    elif a.cmd == "watch":
        return watch(film, a.hours)
    elif a.cmd == "stop":
        (film.out / "data").mkdir(exist_ok=True)
        (film.out / "data" / "stop").write_text("stop")
        print("clip_index: stops within some seconds")
    elif a.cmd == "look":
        out = Path(a.out)
        if not out.is_absolute():
            there = Path(base or ".") / out
            out = there if str(out.parent) != "." and there.parent.exists() else film.film / out
        look(film, out, a.asks, base)
    else:
        now_(film, a.files)
        print(f"{film.film / 'mat' / 'clips_index.md'}: read it, then the sheets in {film.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
