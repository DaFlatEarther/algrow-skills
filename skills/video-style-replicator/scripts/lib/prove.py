#!/usr/bin/env python3
"""
prove.py - prove effects with one command: filmed, laid under the channel's own moment, measured and checked, many at once.

    python compare.py prove style --only D07,D12       these ones (also: prove style D07 D12); only what changed is done again
    python compare.py prove style                      every effect with a page whose proof is missing or out of date
    python compare.py prove style --only D07 --again   also when nothing changed
    python compare.py prove style D07=ref/VIDEO.mp4@4:12.5     another reference moment than the one written down
    python compare.py prove style --frames-only        only the reference frames of each moment; needs no page (do this first)

One call for all effects you work on: they share the browser, so 5 in one call are much faster than 5 calls. One agent alone gives it 10.

What it does for each effect
    1. runs style/pack/devices/demo_<id>.py first when it, <id>.py, common.py or kit.json is newer than the page
    2. films the page, every picture at its exact time                    -> style/proof/<ID>/ours/clip.mp4 + clip.json
    3. measures the page: text outside its box or the frame, an object cut by its frame, a picture that did not load, an empty first
       picture, a stray flash
    4. measures both sides with the same eyes: when the main element comes in, when it is complete, when it leaves, its place and size
    5. makes ONE sheet: three large pairs (coming in, settled, last), the differences in words, then theirs over ours at 10 pictures
       a second with one ruler (0 = the effect begins; an orange number: calm pictures before it are left out)     -> style/proof/<ID>/strip.jpg
    beside it: measured.json (the numbers), proof.json and diff.json (what was compared), side_by_side.mp4, worst.jpg (the large pairs),
    style/stills/<ID>.png (settled), and style/proof/NUMBERS.md: one page with the numbers of all effects proven so far

LOOK AT EACH strip.jpg. The numbers say where to look, they do not judge: other words or another picture give a difference on an effect that is
right. Only `FAULT` lines are things a viewer sees and have to go (false alarm: `- D07 text-box: why` in style/proof/DISMISSED.md).

The reference moment, the first that is there: ID=FILE@time on the command line; style/parts/<ID>.json, then style.json, with
    "moment": "VIDEO_ID@4:12.3-4:15.6"      the exact seconds the rebuilt effect plays, or
    "reference": {"clip": FILE, "clip_at": SECOND, "video": ID, "start": s, "end": s}
then the shot record of the demo (its ref and at). The sharpest file of the video that is on disk is taken, nothing is downloaded.
    "box": [0.21, 0.16, 0.57, 0.66]         optional: the main element in the settled picture, x, y, w, h as shares of the frame (or 1920x1080 pixels).
                                            Without it the sheet shows a thin frame round what was found by itself
    "full_frame": "whip to the next scene"  the whole picture is the effect: no place and size are measured

FAULT not-measured "page checks did not run" is one too: nobody has looked for cut texts and crops then. Such an effect never counts as
unchanged: the next call runs its checks again, without filming it again. (Mostly pack/assets/gsap.min.js was missing: it is fetched by itself.)

Several agents may run it at the same time: with VSR_PROOF_DESK=on ONE CAMERA PER KIT (proof_desk.py) takes the orders in the order of their arrival, films several effects side by side in one browser and gives each caller
his lines and his exit code. A call holds 10 MB while it waits; put it in the background and write the next effect. Nothing new is started while less than 6 GB of memory are free (8 with the
light switch); it says so in one line. FAULT lost-pieces: a part of the picture is missing for some pictures and then back (a large <img> under a 3D transform: put it on one canvas).
WARNING: the demo is shorter than its moment, so nobody sees the end of the effect. When style/look.json is there, our clip gets the look of the channel, as the film will. Exit 1 only when an
effect could not be proven. Four pictures are taken with each screenshot, in the browser look.py keeps open; a page that needs HyperFrames' own runtime
goes the slow way by itself. VSR_PROVE_TIMES=1 says where the seconds went.
"""
import base64
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
sys.path[:0] = [str(HERE), str(SCRIPTS)]
import film_look  # noqa: E402
import gsap_file  # noqa: E402
import look  # noqa: E402
import moves  # noqa: E402
import priority  # noqa: E402
import proof_desk  # noqa: E402

SCORER = 3                       # raise it when sheets or numbers change: every proof is then made again from its clip
WHOLE = .8                       # a box over this share of the frame measures the ground, not the effect
FPS, LEAD = 30, 15               # both sides are measured at 30 pictures a second; so many of them lie before the effect begins
MOMENT = re.compile(r"(\S+)@(\d+(?::\d+)*(?:\.\d+)?)-(\d+(?::\d+)*(?:\.\d+)?)")
C, R = 2, 2                      # pictures in one screenshot
PIECE = 120                      # pictures one tab takes before it lets somebody else in
TABS = int(os.environ.get("VSR_PROVE_TABS") or 2)               # tabs of one call, when nobody else waits
SW, SH = 640, 360                # small copies of both sides: side_by_side.mp4 and the large pairs
AW, AH = 480, 270                # the size at which both sides are measured
FF = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
TOLD = os.environ.get("VSR_PROVE_TIMES")                # says where the seconds went
DESK = None                      # the camera of the kit (proof_desk.py) when this runs in its server; None: this call films for itself
ALL = """async ([js, args]) => { const F = [...document.querySelectorAll('iframe')];
  return Promise.all(args.map((a, i) => F[i].contentWindow.eval('(' + js + ')')(a))); }"""
# finish rules a viewer sees -> the name of the fault
SEEN = {"text-cut": "text-box", "picture-text-cut": "text-box", "box-cut": "text-box", "box-through-text": "text-box", "inset-gap": "cropped", "inset-spill": "cropped"}


def told(what, t):
    if TOLD or DESK and getattr(DESK.order(), "times", False):
        print(f"    [{what} {time.time() - t:.1f} s]", file=sys.stderr, flush=True)
    return time.time()


def jload(f, default=None):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def carry(do):
    """a function for another thread; in the server its words go to the caller of this order"""
    return DESK.carry(do) if DESK else do


def put(f, text):
    """written whole or not at all: other agents read these files"""
    f = Path(f)
    f.parent.mkdir(parents=True, exist_ok=True)
    n = f.with_name(f".{f.name}.{os.getpid()}.{threading.get_ident()}")
    n.write_text(text, encoding="utf-8", newline="\n")
    for k in range(20):
        try:
            return os.replace(n, f)
        except OSError:                            # Windows: somebody reads it right now
            time.sleep(.05 * (k + 1))
    n.unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------- what is written about an effect (also used by run.py)
load = jload


def secs(t):
    return look.seconds(t)


def entry_errors(d):
    """what is wrong with an effect's moment and box, in words; [] when it can be measured"""
    out, m, box = [], MOMENT.fullmatch(str(d.get("moment") or "").strip()), d.get("box")
    if not m and not (d.get("reference") or {}).get("clip") and not (d.get("reference") or {}).get("video"):
        out.append('no "moment" ("VIDEO_ID@4:12.3-4:15.6", the exact seconds the effect plays)')
    elif m and secs(m.group(3)) - secs(m.group(2)) < .15:
        out.append(f"its moment {d['moment']} is shorter than 0.15 s")
    if box is not None and not d.get("full_frame"):
        if not isinstance(box, list) or len(box) != 4 or not all(isinstance(v, (int, float)) for v in box):
            out.append(f"its box {box} is not [x, y, w, h]")
        elif shares(box)[2] * shares(box)[3] > WHOLE:
            out.append('its box covers the whole frame: draw it round the effect, or write "full_frame": "why" instead')
    return out


def shares(box):
    """x, y, w, h as shares of the frame, also when they were written in pixels of 1920x1080"""
    return [round(v / (1080 if k % 2 else 1920), 4) for k, v in enumerate(box)] if max(box) > 1.01 else box


def reference(reap, moment):
    """(file, from, to) of a moment in the sweep, or a string that says what is wrong"""
    m, reap = MOMENT.fullmatch(moment.strip()), Path(reap)
    if not m:
        return f"{moment} is no moment (VIDEO_ID@4:12.3-4:15.6)"
    vid, a, b = m.group(1), secs(m.group(2)), secs(m.group(3))
    videos = (jload(reap / "sweep.json", {}) or {}).get("videos") or []
    for v in videos:
        for x in v.get("spans") or [] if v["id"] == vid else ():
            t0 = float(x["start"])
            if t0 - .05 <= a and b <= t0 + float(x["len"]) + .05:
                f = next((p for p in (Path(x["file"]), reap / "sweep" / Path(x["file"]).name) if p.exists()), None)
                if f:
                    return f, max(0., a - t0), b - t0
    job = reap.resolve().parent
    for d in (job / "ref" / "1080", job / "ref", job / "ref" / "360", reap / "sweep"):
        for f in sorted(d.glob(f"*{vid}*.mp4")) if d.is_dir() else ():
            return f, a, b
    return f"{vid} at {m.group(2)}: no file of this video in {reap / 'sweep.json'} or {job / 'ref'}"


def page_file(style, d):
    return Path(style) / "pack" / (d.get("template") or f"compositions/{d.get('name') or '-'}.html")


def fingerprint(style, d):
    """changes when the page, the moment or the box does, not when a file is written again unchanged"""
    f = page_file(style, d)
    what = json.dumps([SCORER, d.get("moment"), d.get("reference") if not d.get("moment") else None, d.get("box"), d.get("full_frame"), bool(d.get("same_words"))])
    return hashlib.sha1((f.read_bytes() if f.is_file() else b"") + what.encode()).hexdigest()[:16]


def current(style, d):
    """the proof of an effect when it still counts, else None"""
    f = Path(style) / "proof" / d["id"]
    p = jload(f / "proof.json")
    return p if p and p.get("print") == fingerprint(style, d) and ((f / "strip.jpg").exists() or (f / "side_by_side.mp4").exists()) else None


def entry(style, i):
    """style.json, and what the builder wrote in style/parts/<ID>.json, which counts first"""
    d = dict(next((d for d in (jload(style / "style.json", {}) or {}).get("devices") or [] if d.get("id") == i), {"id": i}))
    part = jload(style / "parts" / f"{i}.json", {}) or {}
    d.update({k: part[k] for k in ("name", "template", "moment", "reference", "box", "full_frame", "same_words") if part.get(k)})
    if part.get("name") and not part.get("template"):
        d["template"] = f"compositions/{part['name']}.html"
    d["box"] = d.get("box") or (d.get("reference") or {}).get("box")
    return d


# ------------------------------------------------------------------------------------------------- what to prove
def look_rate(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", str(f)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    m = re.match(r"(\d+)/(\d+)", r.stdout)
    return round(int(m.group(1)) / int(m.group(2)), 3) if m and int(m.group(2)) else FPS


class Effect:
    def __init__(self, style, word, look_stamp, reap=None):
        self.style, (self.id, _, given) = style, word.partition("=")
        self.pack, self.job, self.reap = style / "pack", style.parent, reap or style.parent / "reap"
        self.out, self.d = style / "proof" / self.id, entry(style, self.id)
        self.box = None if self.d.get("full_frame") or not self.d.get("box") else shares(self.d["box"])
        self.full, self.stamp, self.problem, self.faults, self.notes, self.seconds, self.done = bool(self.d.get("full_frame")), look_stamp, "", [], [], 0., threading.Event()
        self.file = None
        self.given = given
        self.unseen = ""                                       # why the page itself could not be measured
        self.lost_files, self.cwd, self.t0 = [], Path("."), None

    def find_page(self):
        f, d, i = page_file(self.style, self.d), self.pack / "compositions", self.id.lower()
        if f.is_file():
            self.file = f
            return self
        got = sorted(d.glob(f"{i}_*.html"), key=lambda f: len(f.stem)) or sorted(d.glob(f"{i}.html"))
        if not got and re.fullmatch(r"\w*\d[b-z]", i):                    # D19b: the second page of D19
            more = sorted(d.glob(f"{i[:-1]}_*.html"), key=lambda f: len(f.stem))
            got = more[ord(i[-1]) - ord("a"):][:1]
        if not got:
            raise LookupError(f"{self.id}: no page {f if self.d.get('name') else d / (i + '_....html')}")
        self.file = got[0]
        self.d["template"] = f"compositions/{self.file.name}"
        return self

    def _find(self, f):
        for base in (self.cwd, self.job, self.style, self.pack):
            if f and (base / f).is_file():
                return (base / f).resolve()
        return None

    def find_moment(self):
        """self.ref (file or None), self.at (second in it where the effect begins), self.length (seconds or None)"""
        r, m = self.d.get("reference") or {}, MOMENT.fullmatch(str(self.d.get("moment") or "").strip())
        self.length = secs(m.group(3)) - secs(m.group(2)) if m else float(r["end"]) - float(r["start"]) if r.get("end") is not None and r.get("start") is not None else None
        if self.given:
            g = re.match(r"^(.*)@([\d:.]+)$", self.given)
            self.ref, self.at = self._find(g.group(1) if g else self.given), secs(g.group(2)) if g else 0.
            if not self.ref:
                raise LookupError(f"{self.id}: {self.given} not found (say {self.id}=FILE.mp4@m:ss.s)")
            return self
        self.ref, self.at = self._find(r.get("clip")), float(r.get("clip_at") or 0)
        rec = jload(self.pack / "build" / "shots" / f"{self.file.stem}.json", {}) or {} if self.file else {}
        old, got = self._find(rec.get("ref")), None
        if not self.ref and (m or not old and r.get("video") and r.get("start") is not None):
            got = reference(self.reap, self.d["moment"] if m else f"{r['video']}@{float(r['start']):g}-{float(r.get('end') or float(r['start']) + 4):g}")
            if not isinstance(got, str):
                self.ref, self.at = Path(got[0]).resolve(), got[1]
        if not self.ref and old:
            self.ref, self.at = old, float(rec.get("at") or 0)
        if not self.ref and got:
            raise LookupError(f"{self.id}: {got}")
        return self

    def rebuild(self):
        """the demo again when the code of the effect is newer than its page"""
        d, i = self.pack / "devices", self.id.lower()
        demo = next((f for f in (d / f"demo_{i}.py", d / f"demo_{self.file.stem}.py") if f.is_file()), None)
        if not demo:
            return
        src = [f for f in (demo, d / f"{i}.py", d / "common.py", d / "kit.json") if f.is_file()]
        if max(f.stat().st_mtime for f in src) <= self.file.stat().st_mtime + 1:
            return
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(SCRIPTS), str(d), os.environ.get("PYTHONPATH", "")]), PYTHONIOENCODING="utf-8")
        with DESK.demo() if DESK else contextlib.nullcontext():
            r = subprocess.run([sys.executable, str(demo)], cwd=str(self.job), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise LookupError(f"{self.id}: {demo.name} failed: {(r.stderr or r.stdout).strip().splitlines()[-1][:300]}")
        print(f"{self.id}: page written again by {demo.name}", flush=True)

    def open(self):
        self.scene = look.Scene(self.pack, str(self.file.resolve()))
        if not self.scene.dur:
            raise LookupError(f"{self.id}: {self.file.name} does not say how long it is (data-duration)")
        rate = look_rate(self.ref) if self.ref else FPS
        self.fps = rate if 23 <= rate <= 30.5 else rate / 2 if 46 <= rate <= 61 else FPS       # theirs; a channel at 60 is filmed at 30
        self.n = max(1, round(self.scene.dur * self.fps))
        self.clip, self.record = self.out / "ours" / "clip.mp4", self.out / "ours" / "clip.json"
        self.film_key = f"{look.made_of(self.scene)} {look.ENGINE} {self.fps:g} {self.stamp}"
        st = self.ref and self.ref.stat()
        self.key = hashlib.sha1(json.dumps([SCORER, self.film_key, st and [str(self.ref), st.st_size, int(st.st_mtime)], self.at, self.length, self.box, self.full]).encode()).hexdigest()[:16]
        return self

    def filmed(self):
        return self.clip.is_file() and (jload(self.record, {}) or {}).get("made_of") == self.film_key

    def proven(self):
        m = jload(self.out / "measured.json", {}) or {}
        return self.filmed() and current(self.style, self.d) and (self.out / "strip.jpg").is_file() and m.get("key") == self.key and not unchecked(m)


def unchecked(m):
    """did the page checks of this proof not run? (a note in the proofs of older versions)"""
    return any(x.get("check") == "not-measured" for x in m.get("faults") or []) or any("page checks did not run" in str(x) or "page was not measured" in str(x) for x in m.get("notes") or [])


# ------------------------------------------------------------------------------------------------- filming
class Turn(look.Desk):
    """a place for stills, handed out by what is left to do: a call with one effect does not stand behind one with eight. Whoever waits writes
    down the second at which it is due (now + its pictures / 40 a second); the earliest goes first, so a long call waits a while, never for ever"""

    def __init__(self, left):
        super().__init__()
        self.left = left                                         # () -> the pictures this call has still to film

    def first(self, due):
        now = time.time()
        for f in self.home.glob("looks_*"):
            try:
                if f != self.me and now - f.stat().st_mtime < 3 and float(f.read_text() or 0) < due:      # empty: a look at stills, always short
                    return False
            except (OSError, ValueError):
                pass
        return True

    def place(self, wait=True):
        if self.f or not wait:
            return bool(self.f) or super().place(False)
        t0, due, said, beat = time.time(), time.time() + self.left() / 40, False, 0.
        while not (self.first(due) and super().place(False)):
            if time.time() - beat > .5:                          # the others see that we still wait
                beat = time.time()
                try:
                    self.me.write_text(f"{due:.2f}")
                except OSError:                                  # Windows: somebody reads it right now
                    pass
            if not said and time.time() - t0 > 3:
                said = True
                print("waiting for a free browser tab: other calls are at work", file=sys.stderr, flush=True)
            time.sleep(.03)
        self.me.unlink(missing_ok=True)
        try:
            import clock
            clock.note("waiting", "for a free browser tab", t0)
        except Exception:  # noqa: BLE001
            pass
        return True


class PageError(RuntimeError):
    """the page itself says why it cannot be measured: another browser would say the same"""


def encoder(path, w, h, fps, first, n, L):
    """ffmpeg that takes screenshots of C x R pictures and writes the n pictures one by one, with the look of the channel when there is one"""
    g = f"[0:v]untile={C}x{R},scale=in_color_matrix=bt601:in_range=pc:flags=accurate_rnd+full_chroma_int,format=gbrp,"
    g += "scale=flags=accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1"
    g += "[u];" + film_look.graph(L, w, h, fps, first, n, src="u") if L else "[v]"
    return subprocess.Popen(FF + ["-f", "image2pipe", "-c:v", "mjpeg", "-framerate", f"{fps / (C * R):.6f}", "-i", "pipe:0"] + (["-i", L["png"]] if L.get("png") else []) +
                            ["-filter_complex_threads", "2", "-filter_complex", g, "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", *look.BT709,
                             "-frames:v", str(n), "-threads", "3", str(path)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def film_piece(desk, e, first, n, path, L):
    """pictures first .. first + n of an effect, C x R in one screenshot: the time of a screenshot is mostly waiting, so four cost little more than one"""
    st, notes = look.Stage(e.pack, [e.scene]), dict(lost=[], short=[])
    tmp = Path(tempfile.mkdtemp(prefix="vsr_prove_"))
    site, k, p, t0 = look.Site(st.project, tmp), C * R, None, time.time()
    try:
        site.html = st.html()
        (tmp / "wall.html").write_text("<!doctype html><body style='margin:0;background:#000;overflow:hidden'>" + "".join(
            f"<iframe src='../page' style='position:absolute;border:0;left:{st.w * (i % C)}px;top:{st.h * (i // C)}px;width:{st.w}px;height:{st.h}px'></iframe>" for i in range(k)), encoding="utf-8")
        g = desk.page(st.w * C, st.h * R)
        t0 = told(f"{e.id} place", t0)
        desk.errors.clear()
        g.goto(site.url + "x/wall.html", wait_until="load", timeout=90000)
        clips = [[s.id, a, d] for s, a, d, _ in st.clips]
        got = g.evaluate(ALL, [look.READY, [clips] * k])
        if got[0].get("error"):
            raise RuntimeError(f"{e.id}: {got[0]['error']} {'; '.join(desk.errors[:2])}")
        times = [round((first + i) / e.fps, 5) for i in range(n)]
        vids = look.Videos(st.project, tmp, got[0]["videos"], times, notes) if got[0]["videos"] else None
        if vids:
            g.evaluate(ALL, [look.SIZES, [vids.sizes] * k])
        t0 = told(f"{e.id} page ready", t0)
        p = encoder(path, st.w, st.h, e.fps, first, n, L)
        ask = {"format": "jpeg", "quality": 95, "captureBeyondViewport": False, "optimizeForSpeed": True}
        for i in range(0, n, k):
            four = (times[i:i + k] + [times[-1]] * k)[:k]
            g.evaluate(ALL, [look.SEEK, [[t, vids.at(t) if vids else []] for t in four]])
            p.stdin.write(base64.b64decode(desk.cdp.send("Page.captureScreenshot", ask)["data"]))
        t0 = told(f"{e.id} {n} pictures", t0)
        p.stdin.close()
        err = p.stderr.read().decode("utf-8", "replace")
        if p.wait():
            raise RuntimeError(f"{e.id}: ffmpeg: {err[-300:]}")
        told(f"{e.id} encoder", t0)
        if g.evaluate("[...document.querySelectorAll('iframe')].some((f) => f.contentWindow.__videoDrawn)"):
            raise RuntimeError(f"{e.id}: it holds {look.NOT_HERE}")
        bad = g.evaluate(ALL, [look.BAD, [None]])[0]
        lost = site.missing + notes["lost"] + [x for x in bad["images"] if not any(x.endswith(m) for m in site.missing)] + [f"font {x}" for x in bad["fonts"]]
        return list(dict.fromkeys(lost)), list(dict.fromkeys(notes["short"] + [f"script error: {x}" for x in desk.errors])), got[0]["loose"]
    finally:
        if p and p.poll() is None:
            p.kill()
            p.wait()
        site.close()
        shutil.rmtree(tmp, ignore_errors=True)


PAGE = """<!doctype html><html><head><meta charset="utf-8"><base href="./"><script>addEventListener('error', e => window.__failed = window.__failed || e.message)</script><link rel="stylesheet" href="theme.css"><script src="assets/gsap.min.js"></script>
<style>html,body{margin:0;padding:0;background:#000;width:1920px;height:1080px;overflow:hidden} #stage{position:relative;width:1920px;height:1080px;overflow:hidden}
*{pointer-events:auto!important}</style></head><body><div id="stage"><div class="clip" style="position:absolute;inset:0">%s</div></div></body></html>"""


def probe(desk, e):
    """the real places of texts, cards, frames and pictures, read from the page and kept where stills_check.py looks for them (it then opens no browser)"""
    import finish_rules as fr
    t0 = time.time()
    js, css, name = (HERE / "shot_probe_page.js").read_text(encoding="utf-8"), e.pack / "theme.css", e.file.stem
    keep = e.style / "proof" / "_finish" / e.id / "_geometry.json"
    key = fr._key(e.pack, name, js + (css.read_text(encoding="utf-8") if css.exists() else ""))
    if ((jload(keep, {}) or {}).get(name) or {}).get("key") == key:
        return
    tmp = Path(tempfile.mkdtemp(prefix="vsr_prove_"))
    site = look.Site(e.pack, tmp)
    try:
        m = re.search(r"<template[^>]*>(.*)</template>", e.scene.src, re.S)
        site.html = PAGE.replace("%s", m.group(1)) if m else re.sub(r"<head[^>]*>", lambda h: h.group(0) + '<base href="./">', e.scene.src, count=1)
        g = desk.page(1920, 1080)
        g.goto(site.url + "page", wait_until="load", timeout=60000)
        g.evaluate(js)
        desk.errors.clear()
        geo = g.evaluate("async ([i, s]) => window.__probeShot(i, s)", [name, 2])
        if not geo or geo.get("error"):
            broke = g.evaluate("() => window.__failed || ''")
            raise PageError(((geo or {}).get("error") or "the page gave no answer") + (f": the script of the page broke: {broke}" if broke else ""))
        put(keep, json.dumps({name: {"key": key, "geo": geo}}))
        told(f"{e.id} page measured", t0)
    finally:
        site.close()
        shutil.rmtree(tmp, ignore_errors=True)


def slow_way(e, why):
    """HyperFrames' own snapshots, for a page that a plain browser cannot show"""
    print(f"{e.id}: the slow way ({why})", flush=True)
    r = subprocess.run([sys.executable, str(SCRIPTS / "compare.py"), "device", str(e.pack), "--scene", f"compositions/{e.file.name}", "--fps", f"{e.fps:g}", "--out", str(e.out / "ours"),
                        "--full-path", "--force"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    shutil.rmtree(e.out / "ours" / "frames", ignore_errors=True)
    if r.returncode or not e.clip.is_file():
        raise RuntimeError(f"{e.id}: not filmed: {(r.stderr or r.stdout).strip()[-300:]}")


class Shoot:
    """what one call has to measure and to film in the browser, piece by piece: work = [(what, effect, piece)]. Each effect is reported (say) as soon as its last piece is there"""

    def __init__(self, todo, checks, L, say, probed):
        self.lock, self.work, self.left, self.probes, self.L, self.say, self.probed = threading.Lock(), [("probe", e, 0) for e in checks], {}, len(checks), L, say, probed
        if not checks:
            probed.set()
        for e in todo:
            e.lost, e.warn, e.loose = [], [], []
            (e.out / "ours").mkdir(parents=True, exist_ok=True)
            why = e.scene.needs_render()
            firsts = [] if why else list(range(0, e.n, PIECE))
            if len(firsts) > 1 and e.n - firsts[-1] < PIECE // 3:
                firsts.pop()                                              # a short rest goes with the piece before it
            e.pieces = [(a, (firsts[k + 1] if k + 1 < len(firsts) else e.n) - a, e.out / "ours" / f".piece{k}.mp4") for k, a in enumerate(firsts)]
            self.left[e.id] = max(1, len(firsts))
            self.work += [("film", e, k) for k in range(len(firsts))] or [("slow", e, why)]
        self.open, self.past = len(self.work), set()                      # pieces that are not done yet, and those that are

    def finish(self, e):
        if e.problem:
            return
        if e.pieces:
            lst = e.out / "ours" / ".pieces.txt"
            lst.write_text("".join(f"file '{p.name}'\n" for _, _, p in e.pieces), encoding="utf-8")
            r = subprocess.run(FF + ["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(e.clip)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            for f in [lst] + [p for _, _, p in e.pieces]:
                f.unlink(missing_ok=True)
            if r.returncode:
                e.problem = f"{e.id}: the pieces do not join: {r.stderr[-200:]}"
                return
        e.seconds = time.time() - e.t0
        q = look.Job(None, [], None)
        q.lost, q.warn, q.seconds = sorted(set(e.lost)), sorted(set(e.warn)), e.seconds
        put(e.record, json.dumps({**look.clip_record(e.scene, 0., e.n, e.fps, e.clip, q), "made_of": e.film_key, "no_font_file": sorted(set(e.loose))}, indent=1))

    def do(self, desk, task):
        """one piece in this tab"""
        what, e, k = task
        e.t0 = e.t0 or time.time()
        for go in (1, 2):
            try:
                if what == "probe":
                    probe(desk, e)
                elif what == "film" and not e.problem:
                    a, n, f = e.pieces[k]
                    x, y, z = film_piece(desk, e, a, n, f, self.L)
                    e.lost += x
                    e.warn += y
                    e.loose += z
                elif what == "slow":
                    desk._leave()
                    slow_way(e, k)
                break
            except Exception as x:  # noqa: BLE001        (the tab closed or hung: once more in a new one)
                if go == 2:
                    if what == "probe":
                        if isinstance(x, PageError):         # anything else: from_page tries once more in a browser of its own
                            e.unseen = e.unseen or str(x)[:200]
                    else:
                        e.problem = f"{e.id}: not filmed: {(str(x).splitlines() or [type(x).__name__])[0][:300]}"
                elif what != "slow":
                    desk.again()
        self.over(task)

    def failed(self, task, x):
        """this piece ended with something nobody expected: the effect is not proven, the others go on"""
        what, e, _ = task
        if what != "probe":
            e.problem = e.problem or f"{e.id}: not filmed: {type(x).__name__}: {str(x)[:200]}"
        self.over(task)

    def over(self, task):
        what, e, _ = task
        with self.lock:
            if task in self.past:
                return
            self.past.add(task)
        try:
            with self.lock:
                if what == "probe":
                    self.probes -= 1
                    if not self.probes:
                        self.probed.set()
                    return
                self.left[e.id] -= 1
                if self.left[e.id]:
                    return
            try:
                self.finish(e)
            except OSError as x:
                e.problem = f"{e.id}: not filmed: {str(x)[:200]}"
            self.say(e)
        finally:
            with self.lock:
                self.open -= 1


def film(todo, checks, L, say, probed):
    """all pieces of all effects. In the server: in the line of the kit's camera. Else from the places for stills: one tab, another while nobody waits"""
    s = Shoot(todo, checks, L, say, probed)
    if DESK:
        return DESK.film(s)
    lock, work = s.lock, s.work

    def one(desk):
        while True:
            if desk is not desks[0]:                              # the others go when somebody waits for a place, and come back when nobody does
                if desk.waiting():
                    desk._leave()
                while not desk.f and work and (desk.waiting() or not desk.place(wait=False)):
                    time.sleep(.2)
            with lock:
                if not work:
                    return
                task = work.pop(0)
            s.do(desk, task)
            desk.give_way()

    def pictures():
        with lock:
            return sum(e.pieces[k][1] if what == "film" else 20 if what == "probe" else 0 for what, e, k in work)
    desks = [Turn(pictures)]
    try:
        desks[0].place()
        desks += [Turn(pictures) for _ in range(min(TABS, len(work)) - 1)]
        with ThreadPoolExecutor(len(desks)) as ex:
            list(ex.map(one, list(desks)))
    finally:
        for d in desks:
            d.close()


# ------------------------------------------------------------------------------------------------- measuring
def read(video, start, n, small):
    """one decode of a side: its n pictures from `start` at 30 a second as (picture, how strongly it changed, its edges), and a small copy for the eye"""
    import cv2
    import numpy as np
    seek, skip, vf = look.grid(start, FPS)
    fit = lambda w, h: f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=area,pad={w}:{h}:-1:-1:0x303030,setsar=1"
    p = subprocess.Popen(FF + ["-threads", "3", "-ss", f"{seek:.6f}", "-i", str(video), "-an", "-filter_complex_threads", "2", "-filter_complex",
                               f"[0:v]{vf},{fit(SW, SH)},trim=start_frame={skip},setpts=N/{FPS}/TB,split[a][b];[a]scale={AW}:{AH}:flags=area[c];[b]{look.TO709}[d]",
                               "-map", "[c]", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-", "-map", "[d]", "-frames:v", str(n), "-c:v", "libx264", "-preset", "ultrafast",
                               "-crf", "16", "-g", "15", *look.BT709, "-threads", "2", str(small)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size, last, k = AW * AH * 3, None, 0
    while True:
        b = p.stdout.read(size)
        if len(b) < size:
            break
        f = np.frombuffer(b, np.uint8).reshape(AH, AW, 3)
        g = cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (0, 0), .8)
        e = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
        yield f, g, 0. if last is None else float(cv2.absdiff(g, last).mean()), cv2.convertScaleAbs(e, alpha=.25)
        last, k = g, k + 1
    p.stdout.close()
    p.wait()


def box_of(mask):
    """x, y, w, h that hold the marked places, a thin tail on each side left out (measuring size)"""
    import numpy as np
    n = int(mask.sum())
    if n < 40:
        return None
    out = []
    for ax in (0, 1):
        c = np.cumsum(mask.sum(axis=ax)) / n
        lo, hi = int(np.searchsorted(c, .003)), int(np.searchsorted(c, .997)) + 1
        k = 2 if hi - lo > 12 else 0                          # an edge is seen 2 pixels wide on its outer side
        out.append((lo + k * (lo > 0), hi - k * (hi < mask.shape[1 - ax])))
    return [out[0][0], out[1][0], out[0][1] - out[0][0], out[1][1] - out[1][0]]


def is_cut(D, i):
    near = sorted(D[max(0, i - 4):i] + D[i + 1:i + 5])
    return D[i] > 6 and D[i] > 5 * (near[len(near) // 2] if near else 0) + 1


def iou(a, b):
    if not a or not b:
        return 0.
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    i = max(0, w) * max(0, h)
    return i / (a[2] * a[3] + b[2] * b[3] - i)


class Side:
    """one side: `total` pictures at 30 a second, the effect begins at picture LEAD. Of the pictures themselves only every third one is kept"""

    look_in = None                                            # the box the builder wrote down, as shares of the frame
    lost_in, shift = False, 0                                 # compare() sets them; a new effect is not compared

    def __init__(self, video, at, total, own, small):
        lead = 0 if own else min(LEAD, int(at * FPS + 1e-6))
        self.video, self.own, self.small, self.gap = video, own, small, LEAD - lead          # gap: pictures at the start of the strip that this side has not
        self.F, self.G, self.D, self.E = {}, [None] * self.gap, [0.] * self.gap, [None] * self.gap
        for f, g, d, e in read(video, at - lead / FPS, total - self.gap, small):
            if len(self.G) % 3 == 0:
                self.F[len(self.G)] = f
            self.G.append(g)
            self.D.append(d)
            self.E.append(e)
        self.n = len(self.G)
        z = max(range(1, min(self.n, 2 * LEAD + 1)), key=lambda i: self.D[i], default=0)
        self.cut = not own and self.n > 2 * LEAD and is_cut(self.D, z)
        self.zero = z if self.cut else LEAD                   # the picture where the effect begins: a hard cut near the marked second says it exactly

    def score(self, i):
        """how good this picture is as the settled one: much to see, little movement"""
        if not self.zero <= i < self.n or i not in self.F:
            return 0.
        if not hasattr(self, "ink"):
            import numpy as np
            x, y, w, h = [int(round(v * (AH if k % 2 else AW))) for k, v in enumerate(self.look_in or (0, 0, 1, 1))]
            E = [None if e is None else e[y:y + h, x:x + w] for e in self.E]
            top = max(float(np.percentile(e, 99.5)) for e in E[self.zero:self.n:5])
            self.ink = [0. if e is None else float((e > .3 * top).mean()) for e in E]
            self.most, self.fast = max(self.ink[self.zero:self.n]) or 1., sorted(self.D[self.zero + 1:self.n] or [1.])[-max(1, (self.n - self.zero) // 10)] + .3
        return self.ink[i] / self.most * (1.3 - min(1., max(self.D[max(0, i - 2):i + 3]) / self.fast))

    def settle(self, s, box=None, found=False):
        import numpy as np
        e = self.E[s]
        self.s, self.thr = s, max(5., .3 * float(np.percentile(e, 99.5)))
        self.keep = np.ones_like(e, bool)
        if box:                                               # the builder named the main element: only what lies there counts
            x, y, w, h = [int(round(v * (AH if k % 2 else AW))) for k, v in enumerate(box)]
            self.given = [x, y, w, h]
            self.keep[:] = False
            self.keep[max(0, y - 6):y + h + 6, max(0, x - 6):x + w + 6] = True
        m = (e > self.thr) & self.keep
        self.box = self.given if box and not found else box_of(m)
        full = max(1, int(m.sum()))
        self.a = [0. if x is None else float(((x > self.thr) & self.keep).sum()) / full for x in self.E]
        z, n = self.zero, self.n
        self.start = next((i for i in range(z, n) if min(self.a[i:i + 3]) >= .1), z)            # a tenth of what is there when it is settled
        self.done = next((i for i in range(self.start, s + 1) if self.a[i] >= .85 and iou(box_of((self.E[i] > self.thr) & self.keep), box_of(m)) >= .8), s)
        self.end = next((i + 1 for i in range(n - 1, s, -1) if self.a[i] >= .5), n)
        quiet = sorted(self.D[z + 1:n] or [0.])[max(0, (n - z) // 4 - 1)]
        d = [0. if i <= z or is_cut(self.D, i) else max(0., self.D[i] - quiet - .05) for i in range(n)]
        half, run = sum(d) / 2, 0.
        self.half = None
        for i, v in enumerate(d):
            run += v
            if half > 1 and run >= half:
                self.half = i
                break
        out = ~(m | ~self.keep) if not box else ~m
        self.ground = [float(self.F[s][..., k][out].mean()) for k in range(3)] if out.any() else None
        return self

    def numbers(self):
        b = self.box and [round(v * 1920 / AW) for v in self.box]
        return {"start_f": self.start, "complete_f": self.done, "half_of_motion_f": self.half, "end_f": self.end, "settled_f": self.s, "box": b}


def frames(n):
    return f"{n} frame{'s' if n != 1 else ''}"


def held(e, total):
    """the pictures of the strip at which the texts of our page stand still and are whole, as the page itself says; all of them when it has no text"""
    geo = ((jload(e.style / "proof" / "_finish" / e.id / "_geometry.json", {}) or {}).get(e.file.stem) or {}).get("geo") or {}
    X = [(x["hold"], (x["ink"][2] - x["ink"][0]) * (x["ink"][3] - x["ink"][1])) for x in geo.get("texts") or [] if x.get("hold") and x.get("ink") and x["hold"][1] - x["hold"][0] > .1]
    there = [sum(a for (t0, t1), a in X if t0 <= (i - LEAD) / FPS <= t1) for i in range(total)]
    return [i for i in range(total) if there[i] >= .8 * max(there)] if X and max(there) else list(range(total))


def goes_on(S):
    """how much the picture still changes once the effect has arrived, cuts left out; None: too short to say"""
    D = [S.D[i] for i in range(S.done + 4, min(S.end, S.n) - 6) if not is_cut(S.D, i)]
    return sum(D) / len(D) if len(D) >= 20 else None


def compare(T, O, full_frame=False):
    """[(weight, kind, words)], the biggest first. Both sides are read with the same eyes, so what the eyes get wrong falls out"""
    d = []

    def add(w, x):
        kind = "ground" if "ground" in x else "size" if "%" in x else "place" if "px" in x else "timing"
        d.append((round(w, 2), kind, x))
    shift = T.start - O.start
    if T.cut and O.start <= LEAD + 1:                         # theirs begins with a cut a little beside the marked second: a matter of the mark, not of our effect
        T.shift = T.zero - LEAD
    else:
        T.shift = 0
        if abs(shift) >= 3:
            add(abs(shift) / 3, f"ours comes in {frames(abs(shift))} {'late' if shift < 0 else 'early'}")
    lt, lo = T.done - T.start, O.done - O.start
    part = [b[2] * b[3] / (AW * AH) if b else 1. for b in (T.box, O.box)]
    lost_in = not T.look_in and not full_frame and max(part) > .55 and max(part) > 1.25 * min(part)       # on one side the footage itself was taken for the element
    if (lost_in or not lt or not lo) and not T.look_in:
        pass
    elif abs(lo - lt) >= max(3, .15 * lt):
        add(min(8., abs(lo - lt) / 4), f"ours is complete {frames(abs(lo - lt))} {'later' if lo > lt else 'sooner'} after its start ({lo} against {lt})")
    elif T.half and O.half and abs((O.half - O.start) - (T.half - T.start)) >= 5:
        x = (O.half - O.start) - (T.half - T.start)
        add(abs(x) / 6, f"half of our movement is done {frames(abs(x))} {'later' if x > 0 else 'sooner'}")
    if T.end < T.n - 2 and O.end < O.n - 2:
        x = (O.end - O.start) - (T.end - T.start)
        if abs(x) >= 8:
            add(min(3., abs(x) / 15), f"ours leaves {frames(abs(x))} {'later' if x > 0 else 'sooner'}")
    elif (T.end < T.n - 2) != (O.end < O.n - 2):
        add(*((4., "theirs leaves before the cut, ours stays: is its leaving missing?") if T.end < T.n - 2 else (1., "ours leaves before the cut, theirs stays to the end of the moment")))
    a, b = goes_on(T), goes_on(O)
    if a and b and a >= .25 and b < .5 * a and b < .35:       # seen on 94 finished effects: 6 say it, each one a slow push or a movement that nobody had built
        add(4., f"theirs goes on moving after it has arrived, ours stands still ({b:.2f} against {a:.2f}): a camera that pushes, a weighing, a second step? Look at theirs in side_by_side.mp4")
    if T.box and O.box and not full_frame and not lost_in:
        full = [b[2] * b[3] > .85 * AW * AH for b in (T.box, O.box)]
        if not all(full):
            (tx, ty, tw, th), (ox, oy, ow, oh) = T.box, O.box
            rw, rh = ow / tw, oh / th
            big = (rw * rh) ** .5
            if abs(rw / rh - 1) <= .1 and abs(big - 1) >= .06:
                add(abs(big - 1) * 100 / 7, f"ours is {abs(big - 1) * 100:.0f} % {'larger' if big > 1 else 'smaller'}")
            else:
                for r, a, b, k in ((rw, "wider", "narrower", 16), (rh, "taller", "less tall", 9)):       # the width is often only another text
                    if abs(r - 1) >= .08:
                        add(abs(r - 1) * 100 / k, f"ours is {abs(r - 1) * 100:.0f} % {a if r > 1 else b}")
            k = 1920 / AW
            dx, dy = (ox + ow / 2 - tx - tw / 2) * k, (oy + oh / 2 - ty - th / 2) * k
            way = [f"{abs(v):.0f} px too far {a if v > 0 else b}" for v, a, b in ((dx, "right", "left"), (dy, "down", "up")) if abs(v) >= 24]
            if way:
                add(max(abs(dx), abs(dy)) / 40, "ours sits " + " and ".join(way))
    if T.ground and O.ground:
        lum = [sum(a * b for a, b in zip(g, (.3, .59, .11))) for g in (T.ground, O.ground)]
        if abs(lum[1] - lum[0]) >= 12:
            add(abs(lum[1] - lum[0]) / 14, f"our ground is {'lighter' if lum[1] > lum[0] else 'darker'} ({lum[1]:.0f} against {lum[0]:.0f} of 255)")
        tint = max(abs((O.ground[k] - lum[1]) - (T.ground[k] - lum[0])) for k in range(3))
        if tint >= 14:
            add(tint / 16, "our ground has another colour (" + " against ".join("#" + "".join(f"{round(v):02x}" for v in g) for g in (O.ground, T.ground)) + ")")
    T.lost_in = lost_in
    return sorted(d, key=lambda x: -x[0])


def flashes(S):
    """pictures that differ from both neighbours while these look the same"""
    import numpy as np
    return [i for i in range(S.zero + 1, S.n - 1) if S.D[i] > 8 and S.D[i + 1] > 8 and float(np.abs(S.G[i + 1].astype(np.int16) - S.G[i - 1]).mean()) < .25 * S.D[i]]


def lost_pieces(S):
    """[(picture, how many pictures)]: a part of the picture is gone for 1 to 8 pictures and then back. The browser drops pieces of a page that is too large for it (a map as a big
    <img> under a 3D transform), and stills do not show it. A piece counts when it differs from what stood there before AND after while these two agree, all at once and by the same
    amount for the whole run (light that fades does not), with less to see in it than before and after (a thing that passes brings its edges), larger than a cursor; and the rest of
    the picture agrees before and after too (else something moves on, or it is a cut). All of the picture at once is a flash, see flashes()"""
    import cv2
    import numpy as np
    W, H = 32, 18                                             # places of 60 x 60 pixels of 1920
    G = S.G[S.zero:S.n]
    if len(G) < 3 or any(g is None for g in G):
        return []
    small = lambda x: cv2.resize(x.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)
    m, d = np.stack([small(g) for g in G]), np.stack([small(e) for e in S.E[S.zero:S.n]])
    step = np.abs(m[1:] - m[:-1])
    jump = (step > 9).sum((1, 2)) >= 6                        # only where enough places change at once can a piece go or come back
    out, k, n = [], 1, len(G)
    while k < n - 1:
        got = 0
        for L in range(1, 9) if jump[k - 1] else ():
            if k + L >= n:
                break
            if not jump[k + L - 1]:
                continue
            a, b, run = m[k - 1], m[k + L], m[k:k + L]
            apart, off = np.abs(a - b), np.minimum(np.abs(run - a), np.abs(run - b))
            less = d[k:k + L].max(0) <= .7 * np.minimum(d[k - 1], d[k + L]) + 1.5
            bad = (off.min(0) > 9) & (off.min(0) > 3 * apart + 4) & (off.min(0) >= .6 * np.abs(run - a).max(0)) & less
            if not 6 <= bad.sum() <= .92 * W * H:
                continue
            near = [j for j in (*range(k - 6, k - 1), *range(k + L, k + L + 5)) if 0 <= j < n - 1]                # what the picture moves by itself just here
            usual = np.median(step[near], 0) * (L + 1) if near else 0.
            if ((apart > 8 + 2 * usual) & ~bad).sum() > max(6, bad.sum() // 3):
                continue
            parts, _, st, _ = cv2.connectedComponentsWithStats(bad.astype(np.uint8), connectivity=8)
            if max((s[cv2.CC_STAT_AREA] for s in st[1:] if min(s[cv2.CC_STAT_WIDTH], s[cv2.CC_STAT_HEIGHT]) >= 2), default=0) >= 6:
                got = L
                out.append((S.zero + k, L))
                break
        k += max(1, got)
    return out


def empty(S, i):
    return i < S.n and S.G[i] is not None and float(S.G[i].std()) < 2.5


def from_pictures(e, T, O):
    """faults that the pictures show, unless the channel does the same at that place"""
    k = 0
    while O.zero + k < O.n and empty(O, O.zero + k):
        k += 1
    j = 0
    while T and LEAD + j < T.n and empty(T, LEAD + j):
        j += 1
    if k >= 2 and k > j + 3:
        e.faults.append(dict(check="empty-start", t=0., what=f"nothing to see in the first {frames(k)}" + (f" (theirs: {j})" if T else ""), image="strip.jpg"))
    f = flashes(O)
    if f and not (T and flashes(T)):
        e.faults.append(dict(check="flash", t=round((f[0] - LEAD) / FPS, 2), what=f"one picture alone differs from the ones beside it ({len(f)}x)", image="strip.jpg"))
    p, theirs = lost_pieces(O), []
    if p and T:
        theirs = lost_pieces(T)                               # a lamp that flickers, a glitch: the channel does it too, at about that time or again and again
        p = [] if len(theirs) >= 3 else [x for x in p if not any(abs((x[0] - O.zero) - (y[0] - T.zero)) <= 10 for y in theirs)]
    if p:
        at = ", ".join(f"{(i - LEAD) / FPS:.2f}" for i, _ in p[:12]) + (" ..." if len(p) > 12 else "")
        e.faults.append(dict(check="lost-pieces", t=round((p[0][0] - LEAD) / FPS, 2), what=f"a piece of the picture is missing and then back, {len(p)}x, at {at} s ({sum(n for _, n in p)} pictures). "
                             "A large picture that moves under a 3D transform loses its pieces in the film, not in stills: draw it on one canvas (or WebGL). Many things that fall fast look the same to this check: look at these pictures, then say so in DISMISSED.md", image="strip.jpg"))


def from_page(todo, style):
    """faults measured in the page (lib/finish_rules.py), in the words of a viewer; the rest of the rules is only counted. Checks that did not run
    are a fault too: silence would read as "nothing found\""""
    t0 = time.time()

    def blind(e, why):
        e.faults.append(dict(check="not-measured", t=0., what=f"page checks did not run: {why[:200]}", image="strip.jpg"))
    for e in todo:
        if e.unseen:
            blind(e, e.unseen)
    todo = [e for e in todo if not e.unseen]
    if not todo:
        return
    try:
        import finish_rules
        import stills_check
        stills_check.quiet_ocr_threads()
        sj = style / "style.json"
        got = finish_rules.run_pack({}, style, str(sj) if sj.is_file() else None, {e.id: f"compositions/{e.file.name}" for e in todo}, 2)
    except Exception as x:  # noqa: BLE001
        for e in todo:
            blind(e, f"{type(x).__name__}: {str(x)[:160]}")
        return
    told("page checks", t0)
    for e in todo:
        r, by = got.get(e.id) or dict(rows=[], warns=[]), {}
        for t, check, what in r["rows"]:
            m = re.search(r"is (-?\d+) px from the", what)
            seen = getattr(finish_rules, "seen_by_viewer", None)
            if seen and check != "not-measured" and not seen(check, what):
                e.notes.append(f"{check} {t:.2f}")
                continue
            kind = "off-frame" if check == "text-cut" and "cut by the frame" in what else "text-box" if check == "card-margin" and m and int(m.group(1)) < 0 else SEEN.get(check, "flash" if check == "short-layer" and seen else None)
            if check == "not-measured":
                blind(e, what)
            elif kind:
                by.setdefault(kind, []).append((t, re.sub(r"^\S+: ", "", re.sub(rf"\b{re.escape(e.file.stem)} \([^)]*\) ", "", what))))
            else:
                e.notes.append(f"{check} {t:.2f}")
        for kind, x in by.items():
            e.faults.append(dict(check=kind, t=round(x[0][0], 2), what=x[0][1][:260] + (f" (and {len(x) - 1} more)" if len(x) > 1 else ""), image="strip.jpg"))


# ------------------------------------------------------------------------------------------------- the sheet
def columns(T, O, total, most=72):
    """the pictures of the strip: every third one, without those where nothing moves on either side, `most` at most"""
    ks = list(range(0, total, FPS // 10))
    move = {k: max((max(S.D[max(0, k - 2):k + 1], default=0.) if S else 0.) for S in (T, O)) for k in ks}
    keep = [k for i, k in enumerate(ks) if k in (0, 3, LEAD) or k == ks[-1] or move[k] >= .25 or i % 5 == 0]
    if len(keep) > most:                                      # the calmest go, never two in a row
        for k in sorted(keep[2:-1], key=lambda k: move[k]):
            i = keep.index(k)
            if keep[i + 1] - keep[i - 1] <= 6 * FPS // 10:
                keep.remove(k)
                if len(keep) <= most:
                    break
    return keep


def grab(S, ks, w, h):
    """{k: picture k of the strip, large}, from the small copy of its side, in one start of ffmpeg (six starts were half of the time of a sheet)"""
    import numpy as np
    at = sorted({k - S.gap for k in ks if S.gap <= k < S.n}) if S else []
    if not at:
        return {}
    r = subprocess.run(FF + ["-threads", "2", "-i", str(S.small), "-an", "-vf", f"select='{'+'.join(f'eq(n,{i})' for i in at)}',scale={w}:{h}:force_original_aspect_ratio=decrease:flags=area,"
                             f"pad={w}:{h}:-1:-1:0x303030,setsar=1", "-fps_mode", "passthrough", "-frames:v", str(len(at)), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    n = w * h * 3
    return {i + S.gap: np.frombuffer(r.stdout, np.uint8, n, j * n).reshape(h, w, 3) for j, i in enumerate(at) if len(r.stdout) >= (j + 1) * n}


def picture(x, w, h, over=False):
    """over: this side has ended before this second. Said in words: a held or an empty picture is read as a freeze"""
    from PIL import Image, ImageDraw
    if x is None:
        im = Image.new("RGB", (w, h), (58, 58, 62))
        if over:
            d, f = ImageDraw.Draw(im), look._font(max(12, w // 12))
            d.text(((w - d.textlength("clip over", font=f)) / 2, h * .42), "clip over", fill=(255, 170, 70), font=f)
        return im
    im = Image.fromarray(x)
    return im if im.size == (w, h) else im.resize((w, h), Image.BILINEAR)


def sheet(e, T, O, total, words):
    from PIL import Image, ImageDraw
    W, cols = 1980, 12
    w, bw = W // cols // 2 * 2, W // 3
    h, bh = round(w * AH / AW), round(bw * AH / AW)
    lines = [f"{e.id}   {e.file.stem}      theirs above, ours below      0.00 = the effect begins"]
    lines += [f"{k}. {x}" for k, x in enumerate(words[:4], 1)] or ["no difference measured: look for yourself" if T else "no reference moment: say " + e.id + "=FILE.mp4@m:ss.s"]
    lines += [f"FAULT {f['check']} at {f['t']:.2f} s: {f['what'][:200]}" for f in e.faults[:5]]
    head = 14 + 26 * len(lines)
    s = (T or O).s if T or O else LEAD
    lead = T or O
    marks = [("coming in", max(lead.start + 2, (lead.start + lead.done) // 2)), ("settled", s), ("last", max(s + 1, min(x.n for x in (T, O) if x) - 2))]
    keep = columns(T, O, total)
    rows = (len(keep) + cols - 1) // cols
    im = Image.new("RGB", (W, head + 2 * bh + 34 + rows * (2 * h + 8)), (40, 40, 44))
    d = ImageDraw.Draw(im)
    for i, x in enumerate(lines):
        d.text((8, 6 + 26 * i), x, fill=(255, 120, 110) if x.startswith("FAULT") else (240, 240, 240), font=look._font(18 if i else 20))
    with ThreadPoolExecutor(2) as ex:
        large = list(ex.map(lambda S: grab(S, [k for _, k in marks], bw, bh), (T, O)))
    for i, (name, k) in enumerate(marks):
        for r, S in enumerate((T, O)):
            p = picture(large[r].get(k), bw, bh, bool(S) and k >= S.n)
            if name == "settled" and S and S.box:
                q = bw / AW
                x, y, a, b = [v * q for v in S.box]
                ImageDraw.Draw(p).rectangle((x - 3, y - 3, x + a + 3, y + b + 3), outline=(0, 230, 230))
            im.paste(look.tag(p, f"{name} {(k - LEAD) / FPS:.2f}" if not r else "ours", 15), (i * bw, head + r * bh))
    y0, before = head + 2 * bh + 8, None
    d.text((8, y0), "10 pictures a second (an orange number: calm pictures before it are left out)", fill=(200, 200, 200), font=look._font(15))
    y0 += 24
    for j, k in enumerate(keep):
        x, y = j % cols * w, y0 + j // cols * (2 * h + 8)
        for r, S in enumerate((T, O)):
            im.paste(picture(S.F.get(k) if S else None, w, h, bool(S) and k >= S.n), (x, y + r * h))
        t = f"{(k - LEAD) / FPS:.2f}"
        f = look._font(12)
        d.rectangle((x, y, x + d.textlength(t, font=f) + 8, y + 17), fill=(0, 0, 0))
        d.text((x + 4, y + 1), t, fill=(255, 150, 40) if before is not None and k - before > FPS // 10 else (255, 235, 60), font=f)
        before = k
    out = e.out / f".strip.{os.getpid()}.jpg"
    im.save(out, quality=88)
    os.replace(out, e.out / "strip.jpg")
    im.crop((0, 0, W, head + 2 * bh)).save(e.out / "worst.jpg", quality=88)


def beside(e, T, O):
    """side_by_side.mp4: theirs left, ours right, from the moment the effect begins"""
    n = min(T.n, O.n) - LEAD
    r = subprocess.run(FF + ["-ss", f"{(LEAD - T.gap) / FPS:.4f}", "-i", str(T.small), "-ss", f"{(LEAD - O.gap) / FPS:.4f}", "-i", str(O.small), "-filter_complex", "[0:v][1:v]hstack[v]", "-map", "[v]",
                             "-frames:v", str(max(1, n)), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", *look.BT709, "-threads", "2", "-movflags", "+faststart", str(e.out / "side_by_side.mp4")],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        e.notes.append(f"side_by_side.mp4 was not written: {r.stderr[-120:]}")


def lost(e, T, O):
    """what the finished film is checked for (lib/film_fidelity.py), on this one effect: marks, page detail and scrolling that got lost"""
    try:
        import film_fidelity
        from beat_routes import index
        f = e.reap / "inventory" / "CATEGORIES.md"
        cats = sorted(index({"devices": [e.d]}, f.read_text(encoding="utf-8") if f.exists() else "")[1].get(e.id) or [])
        a, b = [[S.F[k][..., ::-1].copy() for k in sorted(S.F) if S.zero <= k < S.n] for S in (T, O)]
        return film_fidelity.score_pair(a, b, {"categories": cats, "document": "documents" in cats})[2]
    except Exception as x:  # noqa: BLE001        (a hint only)
        e.notes.append(f"film_fidelity did not run: {str(x)[:100]}")
        return []


def zoom(e, T):
    """the reference moment as pictures, where the later checks look for them, unless somebody has cut them"""
    from PIL import Image
    d = e.reap / "style" / "zoom" / e.id
    if any(d.glob("frame_*.jpg")):
        return
    d.mkdir(parents=True, exist_ok=True)
    for k in sorted(T.F):
        if k >= T.zero:
            Image.fromarray(T.F[k]).save(d / f"frame_{(k - LEAD) // 3:04d}.jpg", quality=88)


def prove(e, checked):
    """the numbers, the settled still and the sheet of one effect. Theirs is read while ours is still being filmed"""
    if DESK:                                                  # nothing is held while it waits; then a place to measure
        e.done.wait()
        if e.problem:
            return None
        checked.result()
    with DESK.comparing() if DESK else contextlib.nullcontext():
        return prove_(e, checked)


def prove_(e, checked):
    tmp, t0 = Path(tempfile.mkdtemp(prefix="vsr_proof_")), time.time()
    try:
        dur = e.n / e.fps
        own = round(dur * FPS)
        total, T = LEAD + max(own, round((min(dur + 1., e.length) if e.length else dur) * FPS)), None       # theirs may be longer: a second of it shows how it goes on
        if e.ref and e.length and not e.d.get("origin") and e.length - dur > max(.25, .05 * e.length):
            e.notes.append(f"WARNING: our clip is {dur:.1f} s, the channel's moment {e.length:.1f} s: the end of the effect is not seen. Make the demo as long as the moment")
        if e.ref:
            T = Side(e.ref, e.at, total, False, tmp / "theirs.mp4")
            if T.n < LEAD + 5:
                e.notes.append(f"{e.ref.name} has no pictures at {e.at:.2f} s")
                T = None
        t0 = told(f"{e.id} theirs read", t0)
        e.done.wait()
        if e.problem:
            return None
        t0 = told(f"{e.id} waited for our clip", t0)
        O = Side(e.clip, 0., LEAD + own, True, tmp / "ours.mp4")
        t0 = told(f"{e.id} ours read", t0)
        checked.result()
        t0 = told(f"{e.id} waited for the page checks", t0)
        O.look_in = e.box
        if T:
            T.look_in = e.box
        both, end = [min(S.score(i) for S in (T, O) if S) for i in range(total)], min([S.n for S in (T, O) if S] + ([LEAD + round(e.length * FPS)] if T and e.length else []))
        end = max(LEAD + 1, end - (8 if end > LEAD + 30 else 0))                                        # not the very last ones: these are shown anyway
        may = [i for i in held(e, total) if i < end and both[i] > 0] or list(range(end))
        s = max(may, key=lambda i: both[i])
        O.settle(s if both[s] > .15 else max(range(O.n), key=O.score), e.box and [max(0, e.box[0] - .1), max(0, e.box[1] - .1), e.box[2] + .2, e.box[3] + .2], found=True)
        if T:
            T.settle(s if both[s] > .15 else max(range(T.n), key=T.score), e.box)
        new = bool(e.d.get("origin"))                                                                    # an effect the channel never made: what stands beside it is a parent, or the idea
        found = compare(T, O, e.full) if T and not new else []
        if T and new:
            e.notes.append("a new effect: the upper row is " + ("the idea of another channel" if e.d["origin"].get("from") == "channel" else "an effect it is made from")
                           + ", to look at ground, light and type; size and timing are its own")
        timed_by_moves = bool(T and not new and e.box and not e.full)         # with a box the movement inside it decides about the times (moves.py); the edges' times are a hint for the eye
        if timed_by_moves:
            found = sorted(found + [(round(w, 2), "moves", x) for w, x in moves.compare(T.G[T.zero:T.n], O.G[LEAD:O.n], e.box, FPS)], key=lambda x: -x[0])
        words = [x for _, _, x in found]
        if T and T.lost_in:
            e.notes.append('the main element was not told from the footage behind it: write "box" in the part of this effect to get its place, size and timing')
        t0 = told(f"{e.id} numbers", t0)
        from_pictures(e, T, O)
        for x in e.lost_files:
            e.faults.append(dict(check="missing", t=0., what=f"did not load: {x}", image="strip.jpg"))
        still = e.style / "stills" / f"{e.id}.png"
        still.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(FF + ["-ss", f"{max(0., (O.s - LEAD) / FPS):.3f}", "-i", str(e.clip), "-frames:v", "1", str(still)], stdin=subprocess.DEVNULL)
        sheet(e, T, O, total, words)
        gone = []
        if T:
            beside(e, T, O)
            gone = [] if new else lost(e, T, O)
            zoom(e, T)
        t0 = told(f"{e.id} sheet", t0)
        now, box = time.strftime("%Y-%m-%dT%H:%M:%S"), T and T.box and [round(v / (AH if k % 2 else AW), 4) for k, v in enumerate(T.box)]
        rec = {"id": e.id, "at": now, "key": e.key, "scene_sha1": e.scene.sha1, "fps": FPS, "seconds": round(dur, 2),
               "reference": {"file": str(e.ref) if e.ref else None, "at": round(e.at, 3)}, "strip_starts": -LEAD / FPS,
               "theirs": T.numbers() if T else None, "ours": O.numbers(), "diffs": words + gone, "faults": e.faults, "notes": e.notes[:12]}
        if T and T.shift:
            rec["reference"]["begins_at"] = round(e.at + (T.zero - LEAD) / FPS, 3)
        issues = [{"what": kind, "severity": w, "verdict": "OFF" if w >= 3 and kind != "ground" and not (kind == "timing" and timed_by_moves) else "CLOSE", "detail": x} for w, kind, x in found]
        for x in issues:                                          # one line for a kind: the biggest
            x["first"] = x is next(y for y in issues if y["what"] == x["what"])
        issues = [{k: v for k, v in x.items() if k != "first"} for x in issues if x["first"]]
        if T:
            put(e.out / "diff.json", json.dumps({"tool": "prove", "scene_sha1": e.scene.sha1, "mode": "device",
                "reference": {"path": str(e.ref), "from": round(e.at, 3), "to": round(e.at + (min(T.n, O.n) - LEAD) / FPS, 3)}, "build": {"path": str(e.clip), "from": 0.},
                "verdicts": {x["what"]: x["verdict"] for x in issues}, "overall": next((v for v in ("OFF", "CLOSE") if any(x["verdict"] == v for x in issues)), "PASS"),
                "fix_first": words[0] if words else "", "issues": issues, "box_found": box}, indent=1, ensure_ascii=False))
        put(e.out / "proof.json", json.dumps({"id": e.id, "print": fingerprint(e.style, e.d), "moment": e.d.get("moment"), "box": e.d.get("box"), "full_frame": e.d.get("full_frame"),
            "off": [x for x in issues if x["verdict"] == "OFF"], "timed": bool(T and T.half), "lost": gone, "box_found": box, "at": now}, indent=1, ensure_ascii=False))
        put(e.out / "measured.json", json.dumps(rec, indent=1, ensure_ascii=False))
        return rec
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def page_of_numbers(style):
    """style/proof/NUMBERS.md from every measured.json: right whoever proved which effect, and when"""
    def cell(m, k):
        a, b = [(m.get(x) or {}).get(k) for x in ("theirs", "ours")]
        a, b = [x - LEAD if isinstance(x, int) else x for x in (a, b)]
        a, b = [" ".join(map(str, x)) if isinstance(x, list) else "-" if x is None else x for x in (a, b)]
        return f"{a} / {b}"
    L = ["# Numbers of all proofs (theirs / ours)", "", "Frames at 30 a second, 0 = the effect begins. Box of the main element in the settled picture: x y w h of 1920x1080.",
         "The biggest difference comes first. The numbers say where to look on the sheet (strip.jpg); eyes decide.", "",
         "| effect | comes in | complete | leaves | box | differences | faults |", "|---|---|---|---|---|---|---|"]
    for f in sorted((style / "proof").glob("*/measured.json")):
        m = jload(f)
        if m:
            L.append(f"| {m['id']} | {cell(m, 'start_f')} | {cell(m, 'complete_f')} | {cell(m, 'end_f')} | {cell(m, 'box')} | " + ("; ".join(m.get("diffs") or []) or "-").replace("|", "/") + " | " +
                     ("; ".join(f"{x['check']} {x['t']:.2f}: {x['what'][:90]}" for x in m.get("faults") or []) or "-").replace("|", "/") + " |")
    put(style / "proof" / "NUMBERS.md", "\n".join(L) + "\n")


def frames_only(e):
    """reap/style/zoom/<ID>/: frame_*.jpg and strip.jpg of the moment, and box.jpg: three moments under a grid of tenths, to read a box off"""
    from PIL import Image, ImageDraw
    d, dur = e.reap / "style" / "zoom" / e.id, e.length or 4.
    fps = min(30., max(8., 24 / dur))
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("frame_*.jpg"):
        f.unlink()
    ims = [Image.fromarray(x) for x in look.pull(e.ref, e.at, max(8, round(dur * fps)), fps, 960, 540) if x is not None]
    if not ims:
        raise LookupError(f"{e.id}: no pictures in {e.ref} at {e.at:.2f} s")
    for k, im in enumerate(ims):
        im.save(d / f"frame_{k:04d}.jpg", quality=90)
    look.sheet([look.tag(im.resize((330, 186)), f"{k / fps:.2f}") for k, im in enumerate(ims)], 6, d / "strip.jpg")
    out = []
    for q in (.25, .5, .75):
        im = ims[min(len(ims) - 1, int(len(ims) * q))].copy()
        g = ImageDraw.Draw(im)
        for i in range(1, 10):
            g.line((96 * i, 0, 96 * i, 540), fill=(0, 255, 255))
            g.line((0, 54 * i, 960, 54 * i), fill=(0, 255, 255))
            g.text((96 * i + 3, 2), f".{i}", fill=(0, 255, 255), font=look._font(13))
            g.text((3, 54 * i - 16), f".{i}", fill=(0, 255, 255), font=look._font(13))
        if e.box:
            x, y, w, h = e.box
            g.rectangle((x * 960, y * 540, (x + w) * 960, (y + h) * 540), outline=(255, 40, 40), width=3)
        out.append(im)
    look.sheet(out, 1, d / "box.jpg")
    print(f"  {e.id}: {len(ims)} frames of {e.ref.name} from {e.at:.2f} s -> {d}", flush=True)


def main(argv=None, cwd=None, no_gsap=None, times=False):
    """argv, cwd, no_gsap, times: the order of a caller, in the server of the kit (proof_desk.py): there it runs in a thread beside others"""
    if not DESK:
        for s in (sys.stdout, sys.stderr):
            s.reconfigure(encoding="utf-8", errors="replace")
    a = proof_desk.parser(__doc__).parse_args(argv)
    if not DESK:
        priority.apply()
        try:
            import clock
            clock.auto("looking" if a.frames_only else "filming")
        except (ImportError, AttributeError):
            pass
    t0, cwd = time.time(), Path(cwd or ".")
    style = proof_desk.kit(a.style, cwd) or sys.exit(f"{a.style}: give the style folder of the kit (the one with pack/)")
    style = Path(style)
    reap = (cwd / a.reap).resolve() if a.reap else style.parent / "reap"
    L = film_look.read(style / "look.json") if (style / "look.json").is_file() and not a.no_look else {}
    known = [d["id"] for d in (jload(style / "style.json", {}) or {}).get("devices") or []] + sorted(f.stem for f in (style / "parts").glob("*.json") if isinstance(q := jload(f, {}), dict) and q.get("id") == f.stem)
    paged = sorted({f.stem.split("_")[0].upper() for f in (style / "pack" / "compositions").glob("*.html")})
    ids = a.effects + [x.strip() for x in (a.only or "").split(",") if x.strip()] or [i for i in dict.fromkeys(known) if a.frames_only or i in paged] or paged
    todo, wrong, same = [], [], []
    if no_gsap is None:                                       # in the server the caller has looked, with his own way to the net
        no_gsap = "" if a.frames_only else gsap_file.ensure(style / "pack" / "assets")
    if DESK:
        DESK.order().times = times
    if DESK and not a.frames_only:
        DESK.hold(w.partition("=")[0] for w in ids)
    if no_gsap:
        print(f"MISSING: {no_gsap}")
    for w in dict.fromkeys(ids):
        try:
            e = Effect(style, w, film_look.stamp(L), reap)
            e.cwd = cwd
            if a.frames_only:
                todo.append(e.find_moment())
                continue
            e.find_page().rebuild()
            e.find_moment().open()
            import pack_parts
            old = not a.effects and not a.only and not pack_parts.filmed(style, e.d) and (jload(style / "proof" / e.id / "proof.json", {}) or {}).get("print") == pack_parts.version4(style, e.d)
            (same if (e.proven() or old) and not a.again else todo).append(e)
        except (LookupError, SystemExit) as x:
            wrong.append(str(x))
    if a.frames_only:
        with DESK.comparing() if DESK else contextlib.nullcontext(), ThreadPoolExecutor(a.jobs or 3) as ex:
            for e, x in [(e, ex.submit(carry(frames_only), e)) for e in todo if e.ref or wrong.append(f"{e.id}: no moment written down")]:
                try:
                    x.result()
                except LookupError as y:
                    wrong.append(str(y))
        print(f"{time.time() - t0:.0f} s")
        sys.exit("NO FRAMES:\n  " + "\n  ".join(wrong) if wrong else 0)
    if same:
        print(f"unchanged since the last proof: {' '.join(e.id for e in same)}")
        for x in [DESK.late(e.id) for e in same] if DESK else ():      # proven for a caller who was stopped: nobody has read it yet
            if x:
                print(x, flush=True)
    if todo:
        for e in todo:
            if not e.ref:
                print(f"{e.id}: no reference moment found (say {e.id}=FILE.mp4@m:ss.s): only ours is on the sheet")
            if no_gsap and re.search(r"\bgsap\b", e.scene.src):
                e.unseen = no_gsap
        ex, page, probed = ThreadPoolExecutor(a.jobs or (len(todo) if DESK else 3)), ThreadPoolExecutor(1), threading.Event()      # in the server the camera gives out the places to measure
        new = [e for e in todo if a.again or not e.filmed()]

        def rules():
            probed.wait()
            with DESK.checking() if DESK else contextlib.nullcontext():
                from_page(todo, style)
        checked = page.submit(carry(rules))

        def ready(e):
            r = jload(e.record, {}) or {}
            e.lost_files = r.get("did_not_load") or []
            e.notes += (r.get("warnings") or []) + [f"no font file in the pack for {f}" for f in r.get("no_font_file") or []]
            if e in new:
                print(e.problem or f"{e.id}: filmed, {e.n} pictures", flush=True)
            e.done.set()

        def one(e):
            r = prove(e, checked)
            if r:
                say = [f"\n{e.id}  LOOK AT {e.out / 'strip.jpg'}"] + [f"  {k}. {x}" for k, x in enumerate(r["diffs"][:4], 1)]
                say += [f"  FAULT {f['check']} at {f['t']:.2f} s: {f['what']}" for f in r["faults"]]
                if r["reference"].get("begins_at"):
                    say.append(f"  their effect begins at {r['reference']['begins_at']:.2f} s of {e.ref.name}, not at {e.at:.2f}")
                say += [f"  {'' if x.startswith('WARNING') else 'note: '}{x}" for x in e.notes if re.search(r"^WARNING|did not run|no pictures|ends |script error|font|not measured|not written|not told", x)]
                print("\n".join(say), flush=True)
                if DESK:
                    DESK.late(e.id, "\n".join(say))
            return r
        jobs = [(e, ex.submit(carry(one), e)) for e in todo]
        for e in todo:
            if e not in new:
                ready(e)
        try:
            film(new, [e for e in todo if not e.unseen], L, ready, probed)
        finally:
            probed.set()
            for e in todo:
                if not e.done.is_set():
                    e.problem = e.problem or f"{e.id}: not filmed"
                    e.done.set()
        t1, n, good = time.time(), sum(e.n for e in new if not e.problem), 0
        for e, x in jobs:
            try:
                good += bool(x.result())
                if e.problem:
                    wrong.append(e.problem)
            except Exception as y:  # noqa: BLE001
                wrong.append(f"{e.id}: filmed, but not measured: {type(y).__name__}: {str(y)[:200]}")
        ex.shutdown()
        page.shutdown()
        page_of_numbers(style)
        print(f"\n{good} of {len(todo)} effects proven in {time.time() - t0:.0f} s ({n} pictures filmed in {t1 - t0:.0f} s). Numbers of all: {style / 'proof' / 'NUMBERS.md'}. "
              "Look at every strip.jpg, correct what a viewer would see, then run the same line once more: only what changed is done again")
    if wrong:
        sys.exit("NOT PROVEN:\n  " + "\n  ".join(wrong))


if __name__ == "__main__":
    main()
