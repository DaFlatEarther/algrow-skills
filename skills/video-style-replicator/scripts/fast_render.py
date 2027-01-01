#!/usr/bin/env python3
"""
fast_render.py - a whole film, or a range of it, on THIS machine, in several kept browsers side by side (the engine of look.py).

    python fast_render.py PROJECT --out PROJECT/renders [--browsers 6] [--fps 30]      -> renders/part1.mp4 + PROJECT/parts.json
    python fast_render.py PROJECT --out PROJECT/renders --range 1:02.5 1:07.5          -> renders/range_62.50_67.50.mp4
    python fast_render.py PROJECT --check                                              -> can this film be made here? (seconds)

  AHEAD: in the background, from the first written scene until the film is complete
    python fast_render.py PROJECT --out PROJECT/renders --watch --total 607.5 --theme STYLE/pack/theme.css --look STYLE/look.json --fade 0.8 --black 0.6
    python fast_render.py PROJECT --out PROJECT/renders --stop                         -> ends it; a normal call below takes over by itself
    python fast_render.py PROJECT --stretch 0-90 --out review/0_90.mp4 [--audio build/mix.wav]      -> what is filmed of it as one file, in seconds, while the camera goes on
  THE FINISHED FILE: films what changed since, lays the look on it, joins everything without encoding, adds the sound
    python fast_render.py PROJECT --out PROJECT/renders --look STYLE/look.json --audio build/mix.wav --final out/final.mp4 --send out/final_1080p.mp4

The film (index.html of a shotbook project) is cut into pieces of about two seconds; every browser takes the next piece, sets the
scenes to the exact time of each picture and photographs it; the pieces are joined without encoding again. Scenes that lie over
one another (a card that lights up over the end of the shot before) are filmed together. finish_film.py takes part1.mp4 from there.
Go on after a stop, or after a change: call it again. A piece is kept as long as its scenes, their pictures and clips, the theme
and the settings are the same (OUT/pieces/), so a corrected shot costs only its own seconds. --fresh makes everything again.
--browsers   how many at once; without it the camera's own number (lib/priority.py, cameras(): 4 with the full switch), and never more. Stills and clips that
             somebody takes meanwhile make only the number of --watch smaller. The camera runs one step above the other jobs, and its ffmpeg does not queue with theirs
--stretch    FROM-TO in seconds or m:ss: joins the pieces that are there, from the start of the first to the end of the last one, with a sheet of its shots beside it.
             It stops nobody and encodes nothing. A part that is not filmed yet goes to the front of the camera's line, --wait 240 waits for it; else exit 1, and it says what is missing and which stretches are complete.
             FILE_1.jpg, FILE_2.jpg ... are for the reviewer: a picture a second, each scene's first and last one too, read from the pieces, no browser.
             Pictures that are entirely white or black are named, here and at the end of the film (a line, nothing stops)
--encoder    auto (the graphics card's h264_nvenc when it works, else libx264), nvenc or x264. A film that has pieces keeps the encoder they were made with, also when
             every place of the card is taken: the camera waits for one
--watch      films each scene that is written, has its files and its line in ASSETS.md or in mat/*.md (--records; --final asks by the same rule) and has not changed for --quiet seconds (90; twice and four times
             as long when it was filmed before), at once when its writer has handed it back (FILM/build/handed/wN: the ids) or --stretch asks for it. PEOPLE FIRST: while writers
             wait for clips or stills it uses two browsers (one when the memory is short), all when nobody waits: on a free machine a whole film takes minutes. A changed scene is filmed again. No `shotbook.py book` is needed for it. What is not ready is
             named and left out, nothing stops. Pieces of older versions stay until the final file is there: a scene or a theme.css that
             is put back finds its pieces again. First what was written again after a review named it
             (review/*.md, a line with MUST that begins with the scene), then the accepted scenes, last those without a record yet; an untouched draft never. Of a changed scene
             only the pieces that look different are filmed: each piece keeps what its pictures were made of, and one that would be the same is taken over (`same`).
             A status line a minute: pictures a second, what is left, what it waits for and why; the same in OUT/pieces/state.json. It ends when all --total seconds are there; with --stay (the usual way: repairs are filmed too) only with --stop
--theme      the kit's theme.css, the same as for `shotbook.py book`: --watch puts it into the project as book does. Every piece hangs on that file
--look       the kit's look (lib/film_look.py says what the file holds), or --grade, --vignette, --look-png, --grain. It is laid on each
             piece and kept with it; another look does not film anything again. The fade at the end is on the last pieces
--final      the film with its look and the sound of --audio. Like every call for the whole film it first writes the arrivals and index.html as
             `shotbook.py book` does (a few seconds), so scenes written after the last book are in it, and it says how many pieces it films; --send: the copy to send, 1080 lines, from the same pass, under
             --send-mb (200, as copies.py; when it would be bigger its pieces are made again with less); --prelook: the film without the look, for qa_gate.py --vignette-free
It ends with OUT/film_sheet.jpg, the middle of every shot: look at it. Exit 1 when a file did not load, a piece is missing or a picture has
no source (the film is not joined then, all other pieces are made), exit 3 when a scene needs HyperFrames' own runtime (Lottie, a scene inside
a scene, ...): then local_render.py makes the film; it is slower and always works.
Somebody works on the PC: `lib/priority.py power light`. It asks origin_check.py (rule R20) and, for a whole film, lib/empty_share.py (rule R37), like local_render.py.
"""
import argparse
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "lib")]
import desk  # noqa: E402
import film_look  # noqa: E402
import look  # noqa: E402
import priority  # noqa: E402
import shotbook  # noqa: E402

HOST = re.compile(r"<div\b[^>]*data-composition-src=[^>]*>\s*</div>")
ASSET = re.compile(r"assets/[^\s\"'()<>\\?#&;]+")
MEDIA = re.compile(r"\.(png|jpe?g|webp|svg|gif|mp4|webm|mov|woff2?|ttf|otf|js|json|glb)$", re.I)
CAMERA = re.compile(r"^(-?[\d:.]+)\s*-\s*(-?[\d:.]+)$")
PIECE_S = 2.0                                          # short: more browsers share one changed scene, and a look of somebody else waits less


class Sign:
    """"a camera films just now", for the common gate: while it stands the long jobs of the others get fewer places. Windows takes it back when this process ends"""
    h = None

    def on(self, yes):
        if os.name != "nt" or bool(self.h) == bool(yes):
            return
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.CreateMutexW.restype, k.CreateMutexW.argtypes, k.CloseHandle.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p], [ctypes.c_void_p]
        if yes:
            self.h = k.CreateMutexW(None, 0, "Local\\vsr_camera")
        else:
            k.CloseHandle(self.h)
            self.h = None


def frames(f, count=False):
    """how many pictures a file has: from its own table, or counted"""
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0"] + (["-count_packets", "-show_entries", "stream=nb_read_packets"] if count else ["-show_entries", "stream=nb_frames"])
                       + ["-of", "csv=p=0", str(f)], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip().split(",")[0]
    return int(o) if o.isdigit() else 0 if count else frames(f, True)


def refuses(card):
    """why this encoder does not work here, or nothing"""
    r = subprocess.run(look.FF + ["-f", "lavfi", "-i", "color=s=640x360:d=0.2", "-pix_fmt", "yuv420p", *card, "-f", "null", "-"], stdin=subprocess.DEVNULL, capture_output=True)
    return "" if r.returncode == 0 else r.stderr.decode(errors="replace")[-300:] or "it does not start"


TAKEN = re.compile(r"OpenEncodeSession|No capable devices|Could not open encoder")          # the card opens 8 encoders at once, for all programs together


def codec(which, fps, W=None):
    """the same settings for every piece, or they cannot be joined without encoding again. No B-frames: a piece begins and ends clean. W: the pieces that are there:
    `auto` keeps their encoder. A card whose encoders are all taken this second is still the card: with the other encoder every finished piece would count as not filmed"""
    both = ["-bf", "0", "-g", str(max(1, round(fps))), "-video_track_timescale", str(fps.numerator * 512)]
    card = ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "13", *both]
    was = str(json.loads(look._read(W / "todo.json") or "{}").get("codec")) if W and next(W.glob("*.ok"), None) else ""
    if which == "nvenc" or which == "auto" and "libx264" not in was:
        for go in range(5):
            why = refuses(card)
            if not why:
                return "nvenc", card
            if TAKEN.search(why) and ("nvenc" in was or which == "nvenc" or "OpenEncodeSession" in why):
                print("every encoder of the graphics card is taken just now: the camera keeps to the card and waits for one", flush=True)
                return "nvenc", card
            time.sleep(2 if TAKEN.search(why) else .2)
        if which == "nvenc" or "nvenc" in was:
            sys.exit("h264_nvenc does not work on this machine: " + why + ("" if which == "nvenc" else "\nThe pieces that are there were made with it. --encoder x264 films everything again on the processor"))
    return "x264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", *both]


def codecs(enc, fps, q):
    """the finished pieces: (master, copy to send in quality q)"""
    both = lambda s: ["-bf", "0", "-g", str(max(1, round(fps * s))), "-video_track_timescale", str(fps.numerator * 512)]
    if enc == "nvenc":
        card = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-b:v", "0"]
        return [*card, "-cq", "15", *both(1)], [*card, "-tune", "hq", "-cq", str(q), "-maxrate", "12M", "-bufsize", "24M", "-spatial-aq", "1", *both(2)]
    cpu = ["-c:v", "libx264", "-preset", "veryfast"]
    return [*cpu, "-crf", "14", *both(1)], [*cpu, "-crf", str(q - 7), "-maxrate", "12M", "-bufsize", "24M", *both(2)]


def quality(mb, total):
    """the quality of the copy to send that comes out a little under mb for a film of this length (measured on a film of footage and pages: 34 = 2.5 Mb/s; 6 more
    = half as much). A film that needs another one is caught by Works.fit"""
    return max(20, min(40, round(34 + 6 * math.log2(200 / mb * total / 607))))


class Set(look.Stage):
    """a stage whose index.html lies in another folder than its assets (the film as far as it is written, see Ahead)"""
    pages = None

    def html(self):
        own, self.project = self.project, self.pages or self.project
        try:
            return super().html()
        finally:
            self.project = own


def sheets(P):
    """the text of the project's css files. Line ends do not count, and base rules that an older `book` wrote twice count once: the pictures are the same"""
    base = shotbook.BASE_CSS.encode()
    out = [f.read_bytes().replace(b"\r\n", b"\n") for f in sorted(P.glob("*.css"))]
    return b"".join(x.replace(base + base, base) for x in out)


KNOWN = {}


def scene(pages, src):
    """the composition file, read again only when it changed"""
    f = pages / src
    st = f.stat() if f.is_file() else None
    x = KNOWN.get(f)
    if not x or not st or x[0] != (st.st_mtime_ns, st.st_size):
        sc = look.Scene(pages, src)
        sc.why = sc.needs_render()
        plain = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "", sc.src)
        sc.text, sc.files = hashlib.sha1(sc.src.replace("\r\n", "\n").encode()).hexdigest(), sorted(set(ASSET.findall(plain)))      # what it says, what it asks for
        x = KNOWN[f] = (st and (st.st_mtime_ns, st.st_size), sc)
    return x[1]


class Film:
    """index.html: the shots with their frames, and the stretches that can be filmed on their own. pages: the folder of index.html and
    compositions/ when it is not the project itself"""

    def __init__(self, project, fps, pages=None):
        self.P, self.fps = Path(project).resolve(), Fraction(fps).limit_denominator(1001)
        self.pages = Path(pages).resolve() if pages else self.P
        idx = (self.pages / "index.html").read_text(encoding="utf-8")
        root = re.search(r"<[^>]*data-composition-id=[\"']main[\"'][^>]*>", idx)
        if not root:
            sys.exit(f"{self.pages / 'index.html'}: no main composition: is it a film project?")
        self.f = lambda t: round(float(t) * self.fps)
        self.total, self.shots, self.why, self.cannot = self.f(look.attr(root.group(0), "data-duration")), [], [], {}
        for m in HOST.finditer(idx):
            t = m.group(0)
            a = self.f(look.attr(t, "data-start") or 0)
            sc = scene(self.pages, look.attr(t, "data-composition-src"))
            b = min(self.total, a + self.f(look.attr(t, "data-duration") or sc.dur or 0))
            if b > a:
                self.shots.append((a, b, sc, t))
                if sc.why:
                    self.cannot[sc.name] = sc.why
                    self.why.append(f"{sc.name} holds {sc.why}")
        body = re.sub(r"<script.*?</script>|<!--.*?-->|<style.*?</style>", "", HOST.sub("", idx[root.end():]), flags=re.S)
        left = re.findall(r"<(?!/|br|link|meta)(\w+)[^>]*>", body)
        if left:
            self.why.append(f"index.html draws something itself ({', '.join(left[:4])}), outside the scenes")
        extra = re.sub(r"\s+", "", "".join(re.findall(r"<script[^>]*>(.*?)</script>", idx[root.end():], re.S)))
        if re.search(r"\.(to|from|fromTo)\(", extra):
            self.why.append("index.html moves something in its own timeline")
        self.shots.sort(key=lambda s: s[0])
        head = re.sub(r"<title>.*?</title>|\s+", "", (re.search(r"<head[^>]*>(.*?)</head>", idx, re.S | re.I) or [""])[0], flags=re.S)
        self.css = sheets(self.P)
        self.head = hashlib.sha1(head.encode() + self.css + f"engine {look.ENGINE}".encode()).hexdigest()
        self.stamps = {}

    def stretches(self):
        """[(from, to)]: cut wherever no scene is on screen before AND after, so that whatever overlaps stays together"""
        cuts = sorted({0, self.total} | {x for a, b, *_ in self.shots for x in (a, b) if not any(p < x < q for p, q, *_ in self.shots)})
        return [(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]

    def pieces(self, a0, b0):
        """each scene in pieces of about PIECE_S seconds, as far as they lie in a0..b0: a scene can be entered at any picture. They begin where a scene begins, so the
        join of two scenes lies in one piece, and another length of one scene does not move the pieces of the others"""
        out, n, least = [], max(1, round(PIECE_S * self.fps)), max(1, round(.4 * self.fps))
        for a, b in self.stretches():
            begin = [a]
            for x in sorted({s[0] for s in self.shots if a < s[0] < b}):
                if x - begin[-1] >= least and b - x >= least:
                    begin.append(x)
            for p, q in zip(begin, begin[1:] + [b]):
                k = max(1, round((q - p) / n))
                e = [p + (q - p) * i // k for i in range(k + 1)]
                out += [(max(x, a0), min(y, b0)) for x, y in zip(e, e[1:]) if min(y, b0) > max(x, a0)]
        return out

    def on(self, a, b):
        return [s for s in self.shots if s[0] < b and s[1] > a]

    def _stamp(self, rel):
        if rel not in self.stamps:
            try:
                st = (self.P / rel).stat()
                self.stamps[rel] = f"{rel}|{st.st_size}|{st.st_mtime_ns}"
            except OSError:
                self.stamps[rel] = f"{rel}|-"
        return self.stamps[rel]

    def key(self, a, b, how):
        """what this piece is made of: another key = film it again. (The number of a scene in index.html does not count: it changes when one is added)"""
        h = hashlib.sha1(f"{self.head}|{a}|{b}|{self.fps}|{how}".encode())
        for s, e, sc, t in self.on(a, b):
            h.update(f"{s}|{e}|{look.attr(t, 'id')}|{look.attr(t, 'style')}|{sc.text}".encode())
            h.update("|".join(self._stamp(x) for x in sc.files).encode())
        return h.hexdigest()[:20]

    def dates(self, a, b):
        """{file: its size and date} of the scenes on a..b"""
        return {x: self._stamp(x).split("|", 1)[1] for *_, sc, _ in self.on(a, b) for x in sc.files}

    def stage(self, a, b):
        on = self.on(a, b)
        s = Set(self.P, [(sc, float(s / self.fps), float((e - s) / self.fps), t) for s, e, sc, t in on], "+".join(s[2].name for s in on))
        s.pages = self.pages
        return s


# ------------------------------------------------------------------------------------------------- one browser
def swap(path, text):
    """written in one go: nobody reads half of it"""
    t = Path(f"{path}.{os.getpid()}.new")
    t.write_text(text, encoding="utf-8", newline="\n")
    for _ in range(50):
        try:
            return os.replace(t, path)
        except PermissionError:                        # Windows: somebody reads it just now
            time.sleep(.02)
    t.unlink(missing_ok=True)


def worker(out):
    """one browser: takes the next piece from the list until none is left (--watch: until the list says it is the last one)"""
    try:                                           # before the thread below reads: on Windows numpy, loaded while another thread waits at stdin, never comes back
        import numpy  # noqa: F401
        from PIL import Image
        Image.preinit()
    except ImportError:
        pass

    def alone():                                   # the line to the caller breaks when it is stopped or killed: stop too, or two
        while os.read(0, 1):                       # renders would write the same pieces after the next call
            pass
        os._exit(1)
    threading.Thread(target=alone, daemon=True).start()
    out, seen, todo, F, old = Path(out), "", {}, None, {}

    def fresh():
        """the list as it is now, with the film it is about"""
        nonlocal seen, todo, F
        raw = look._read(out / "todo.json")
        if raw and raw != seen:
            try:
                j = json.loads(raw)
                F = Film(j["project"], Fraction(j["fps"]), j.get("pages"))
                seen, todo = raw, j
            except (OSError, ValueError, SystemExit):          # it is being written just now: next time
                if not todo:
                    raise
        return todo

    def claim():
        for a, b, key in fresh()["pieces"]:
            try:
                fd = os.open(out / "claim" / key, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):
                continue
            os.write(fd, b"0")
            os.close(fd)
            if F.key(a, b, todo["how"]) == key:
                return a, b, key
            (out / "claim" / key).unlink(missing_ok=True)       # its scene changed since the list was made
        return None

    with look.Lens() as lens:
        while True:
            left = any(not (out / "claim" / k).exists() for *_, k in fresh()["pieces"])
            lens.want(left)
            if left and not lens.turn(priority.film_hands() if todo.get("watch") else 99):           # people wait for clips or stills, or too little memory: the other browsers go on
                continue
            p = left and claim()
            if p:
                one(out, F, todo, p, lens, old)
                continue
            lens._leave()
            if not todo.get("watch"):
                return
            time.sleep(1)


def earlier(out, F, todo, a, b, old):
    """[(name, states)] of the pieces that were filmed before of the same pictures of the film, when the theme and the settings were the same"""
    for f in out.glob("*.ok"):
        if f.name not in old:
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            old[f.name] = r if r.get("states") else {}
    return [(n[:-3], r["states"]) for n, r in old.items() if r and r["at"] == [a, b] and r["ground"] == ground(F, todo) and (out / f"{n[:-3]}.mp4").exists()]


def ground(F, todo):
    return hashlib.sha1(f"{F.head}|{F.fps}|{todo['how']}".encode()).hexdigest()[:20]


def twin(out, was, key):
    """the piece `was` is the piece `key` too, with the looks it has"""
    for f in [*out.glob(f"{was}.*.mp4"), out / f"{was}.mp4"]:
        to = out / (key + f.name[len(was):])
        if not to.exists():
            try:
                os.link(f, to)
            except OSError:
                shutil.copyfile(f, to.with_suffix(".new"))
                os.replace(to.with_suffix(".new"), to)


def plain(data):
    """"white" or "black" when a picture is nothing but that, else "". Only a small file can be one, so this costs nothing while filming"""
    if len(data) > 160000:
        return ""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.draft("L", (240, 135))
        return all_one(im.convert("L").resize((96, 54)).tobytes())
    except Exception:  # noqa: BLE001
        return ""


def all_one(grey):
    n = len(grey)
    return "white" if sum(x >= 236 for x in grey) >= .985 * n else "black" if sum(x <= 17 for x in grey) >= .995 * n else ""


def runs_of(kinds):
    """["", "white", "white"] -> [[1, 2, "white"]]: first picture, how many, what"""
    out = []
    for i, k in enumerate(kinds):
        if k and out and out[-1][2] == k and out[-1][0] + out[-1][1] == i:
            out[-1][1] += 1
        elif k:
            out.append([i, 1, k])
    return out


def flashes(W, rows, fps, shots, end=None):
    """[line]: pictures that are entirely white or black in the finished pieces. It is written down while filming; a piece from before that is read once, small. rows = [(from, to, key)],
    shots = [(from, to, id)], end = second from which the film may be black"""
    def of(k):
        try:
            r = json.loads((W / f"{k}.ok").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if "plain" not in r and (W / f"{k}.mp4").exists():
            raw = subprocess.run(look.FF[:-1] + ["-threads", "2", "-i", str(W / f"{k}.mp4"), "-an", "-vf", "scale=96:54:flags=area:out_range=pc,format=gray", "-f", "rawvideo", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
            r["plain"] = runs_of([all_one(raw[i:i + 5184]) for i in range(0, len(raw) - 5183, 5184)])
            swap(W / f"{k}.ok", json.dumps(r))
        return r.get("plain") or []
    rows, got = sorted(rows), []
    with ThreadPoolExecutor(6) as ex:
        for (a, _, _), runs in zip(rows, ex.map(lambda r: of(r[2]), rows)):
            for i, n, k in runs:
                if got and got[-1][2] == k and got[-1][0] + got[-1][1] == a + i:
                    got[-1][1] += n
                else:
                    got.append([a + i, n, k])
    out = []
    for kind, what in (("white", "FULL WHITE, a flash nobody may see: less light at its peak"), ("black", "FULL BLACK, is it wanted?")):
        hit = [(a, n) for a, n, k in got if k == kind and not (kind == "black" and end is not None and (a + n) / fps > end)]
        if hit:
            out.append(f"{what}: " + ", ".join(f"{clock_of(float(a / fps))} ({n} picture{'s' * (n > 1)}, {next((i for p, q, i in shots if p <= a < q), 'no scene')})" for a, n in hit[:12]) + (f" and {len(hit) - 12} more" if len(hit) > 12 else ""))
    return out


def one(out, F, todo, p, lens, old=None):
    a, b, key = p
    f, on = out / f"{key}.mp4", F.on(a, b)
    if not on:                                     # nothing on screen: black
        subprocess.run(look.FF + ["-f", "lavfi", "-i", f"color=black:s={todo['size'][0]}x{todo['size'][1]}:r={F.fps}", "-frames:v", str(b - a), "-vf", look.TO709, *todo["codec"], *look.BT709, str(f)],
                       stdin=subprocess.DEVNULL, check=True)
        (out / f"{key}.ok").write_text(json.dumps(dict(n=b - a, seconds=0, plain=[[0, b - a, "black"]])), encoding="utf-8")
        return
    c, kinds, last = look.Clip(f, F.fps, todo["codec"]), {}, [None, ""]

    def add(i, t, data):
        c.add(i, t, data)
        if data is not last[0]:                    # a picture that stands is the same one again
            last[:] = data, plain(data)
        kinds[i] = last[1]
        if i % 10 == 9:                            # how far it is, for the caller
            (out / "claim" / key).write_text(str(i + 1), encoding="utf-8")
    q, was = look.Job(F.stage(a, b), [float(i / F.fps) for i in range(a, b)], add), earlier(out, F, todo, a, b, {} if old is None else old)
    q.files, q.known = F.dates(a, b), [x for _, x in was]
    try:
        for go in range(30):
            try:
                look.film([q], "jpeg", 100, lens=lens)
                if q.same is None:
                    c.stop()
                break
            except look.NoEncoder:                 # others encode just now
                if go == 29:
                    raise
                lens.beat = 0
                time.sleep(2)
        rec = dict(n=b - a, seconds=round(q.seconds, 2), lost=q.lost, warn=q.warn, loose=q.loose, name=q.stage.name, at=[a, b], ground=ground(F, todo), states=q.states, still=q.still, plain=runs_of([kinds.get(i, "") for i in range(b - a)]))
        if q.same is not None:
            first = json.loads(look._read(out / f"{was[q.same][0]}.ok") or "{}")
            rec.update({k: first.get(k, []) for k in ("warn", "loose")}, same=was[q.same][0])
            rec.pop("plain")
            rec.update({k: first[k] for k in ("plain",) if k in first})
    except RuntimeError as e:
        rec = dict(error=str(e), name=q.stage.name)
    F.stamps = {}
    if F.key(a, b, todo["how"]) != key or sheets(F.P) != F.css:            # a file was changed while it was filmed: the list will have it again, under another name
        f.unlink(missing_ok=True)
        (out / "claim" / key).unlink(missing_ok=True)
        return
    if rec.get("same"):
        twin(out, rec["same"], key)
    (out / f"{key}{'.bad' if rec.get('error') or rec['lost'] else '.ok'}").write_text(json.dumps(rec), encoding="utf-8")


# ------------------------------------------------------------------------------------------------- the pieces and who makes them
class Works:
    """OUT/pieces: the browsers, the look on each piece that is ready, and what is there"""

    def __init__(self, out, enc, how, size, lk, small, no_look):
        """small: (MB, seconds of the film) of the copy to send, or None"""
        self.OUT, self.W, self.enc, self.codec, self.size, self.look, self.small, self.no_look = out, out / "pieces", enc, how, size, lk, small, no_look
        said = look._read(self.W / "send.txt").split()
        self.q = small and (int(said[1]) if len(said) == 2 and said[0] == f"{small[0]:g}/{small[1]:.1f}" else quality(*small))
        self.mark = film_look.stamp(lk)
        self.how, self.ws, self.jobs, self.wrong, self.lost = f"{how}{size}", [], {}, {}, 0
        self.pool = ThreadPoolExecutor(max(1, min(2, priority.threads() // 5)))           # two at once: four encoders, and four browsers have one each
        (self.W / "claim").mkdir(parents=True, exist_ok=True)
        (self.W / "thumb").mkdir(exist_ok=True)
        for f in (self.W / "claim").iterdir():
            f.unlink()

    def whole(self, k):
        return (self.W / f"{k}.ok").exists() and (self.W / f"{k}.mp4").exists()

    def forget(self, k):
        for f in self.W.glob(f"{k}.*"):
            f.unlink(missing_ok=True)

    def list(self, F, pieces, watch=False):
        swap(self.W / "todo.json", json.dumps(dict(project=str(F.P), pages=str(F.pages), fps=str(F.fps), size=self.size, codec=self.codec, how=self.how, pieces=pieces, watch=watch)))

    def tell(self, F, pieces, end, ready=None):
        """OUT/pieces/have.json: which pieces are there, for --stretch. -> the complete stretches"""
        rows = []
        for p in pieces:
            f = self.dressed(F, p, end)[0] if not self.no_look else self.W / f"{p[2]}.mp4"
            rows.append([p[0], p[1], f.name if self.whole(p[2]) and f.exists() else ""])
        have = dict(fps=str(F.fps), total=F.total, size=self.size, pieces=rows, shots=[[s, e, sc.name] for s, e, sc, _ in F.shots])
        text = json.dumps(have)
        if text != getattr(self, "told", ""):
            self.told = text
            swap(self.W / "have.json", text)
        return stretches_of(rows, F.fps)

    def hands(self, n):
        """n browsers at work; one that broke is replaced (three times at most)"""
        for w in [w for w in self.ws if w.poll()]:
            self.ws.remove(w)
            self.lost += 1
            for f in (self.W / "claim").iterdir():
                if not self.whole(f.name) and not (self.W / f"{f.name}.bad").exists() and time.time() - f.stat().st_mtime > 60:
                    f.unlink(missing_ok=True)
        while len(self.ws) < n and self.lost < 4:
            self.ws.append(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(self.W)], stdin=subprocess.PIPE))

    def made(self, pieces):
        """pictures there, those of a piece in work too"""
        n = 0
        for x, y, k in pieces:
            c = "" if self.whole(k) else look._read(self.W / "claim" / k)
            n += y - x if self.whole(k) else min(y - x, int(c)) if c.isdigit() else 0
        return n

    # the look: KEY.<look>.mp4 = the finished piece, KEY.<look>.q34.mp4 = the same for the copy to send
    def name(self, F, p, end):
        x, y, k = p
        tail = end and y / F.fps > end[0]
        return f"{k}.{self.mark}" + (f"_{end[0]:g}_{end[1]:g}".replace(".", "-") if tail else ""), bool(tail)

    def dressed(self, F, p, end):
        """(finished piece, piece to send): the clean one when there is nothing to lay on it"""
        nm, tail = self.name(F, p, end)
        a = self.W / f"{p[2]}.mp4" if not self.look and not tail else self.W / f"{nm}.mp4"
        return a, (self.W / f"{nm}.q{self.q}.mp4" if self.small else None)

    def fit(self, F, pieces, end):
        """is the copy to send going to be too big? Then its pieces are made again with less (only the copy, and only once or twice in a film)"""
        got = [(y - x, f.stat().st_size) for x, y, k in pieces for f in [self.dressed(F, (x, y, k), end)[1]] if f and f.exists()]
        n = sum(a for a, _ in got) / float(F.fps)
        if not self.small or n < min(120, self.small[1] - .1) or self.q >= 44:
            return True
        over = sum(b for _, b in got) / 1e6 / n * self.small[1] / (self.small[0] - self.small[1] * .025)         # the sound takes 0.025 MB a second
        if over <= 1:
            return True
        self.q = min(44, self.q + max(1, math.ceil(6 * math.log2(over) + .3)))
        swap(self.W / "send.txt", f"{self.small[0]:g}/{self.small[1]:.1f} {self.q}")
        return False

    def dress(self, F, pieces, end):
        """starts the look on every piece that is filmed and has none yet"""
        if self.no_look:
            return
        for p in pieces:
            outs = [f for f in self.dressed(F, p, end) if f]
            tag = outs[-1].name                    # (also when only the copy to send is wanted in another quality)
            if tag in self.jobs and not self.jobs[tag].done() or p[2] in self.wrong or not self.whole(p[2]) or all(f.exists() for f in outs):
                continue
            if (priority.spare() or 0) < 0 and any(not j.done() for j in self.jobs.values()):          # little memory: one at a time
                return
            self.jobs[tag] = self.pool.submit(self._dress, F, p, end, outs)

    def _dress(self, F, p, end, outs):
        x, y, k = p
        clean, todo = self.W / f"{k}.mp4", []
        for f, args in zip(outs, codecs(self.enc, F.fps, self.q or 34)):
            if not f.exists():
                todo.append((f, f.with_name(f.name + ".new"), args, f is outs[-1] and bool(self.small)))
        try:
            for go in range(30):
                try:
                    film_look.lay(clean, [(t, args, low) for _, t, args, low in todo], self.look, *self.size, F.fps, x, y - x, end and end[0], end and end[1] or 0, threads=4)
                    break
                except RuntimeError as e:          # the graphics card opens 8 encoders at once, for all programs together
                    if go == 29 or not TAKEN.search(str(e)):
                        raise
                    time.sleep(2)
            for f, t, *_ in todo:
                got = frames(t)
                if got != y - x:
                    raise RuntimeError(f"{f.name}: {got} pictures instead of {y - x}")
                os.replace(t, f)
        except (RuntimeError, OSError) as e:
            self.wrong[k] = str(e)

    def dressed_all(self):
        for j in list(self.jobs.values()):
            j.result()
        if self.wrong:
            sys.exit("the look is not on every piece: " + "; ".join(list(self.wrong.values())[:3]))

    def tidy(self, keep, names=None):
        """the final file is there: pieces of older versions go, and looks nobody uses any more (names = the finished pieces that stay)"""
        for f in self.W.glob("*.*"):
            k = f.name.split(".")[0]
            old = k not in keep or names is not None and f.suffix == ".mp4" and f.name != f"{k}.mp4" and f.name not in names
            if len(k) == 20 and old and f.suffix in (".mp4", ".ok", ".bad", ".new"):
                try:
                    f.unlink()
                    if k not in keep:
                        (self.W / "claim" / k).unlink(missing_ok=True)
                except OSError:                    # read just now
                    pass

    def close(self):
        for w in self.ws:
            if w.poll() is None:
                look._end_tree(w)
        self.pool.shutdown(wait=False, cancel_futures=True)


def clock_of(t):
    return f"{int(t // 60)}:{t % 60:04.1f}".removesuffix(".0")


def stretches_of(rows, fps):
    """"0:00-1:12.5, 2:03-2:40": where the finished pieces lie side by side"""
    out = []
    for a, b, f in sorted(rows):
        if f and out and out[-1][1] == a:
            out[-1][1] = b
        elif f:
            out.append([a, b])
    return ", ".join(f"{clock_of(float(a / fps))}-{clock_of(float(b / fps))}" for a, b in out) or "none"


def stretch(a, P):
    """--stretch FROM-TO: the pieces that are there as one file, nothing is encoded and nobody is stopped"""
    from types import SimpleNamespace
    t0, m = time.time(), CAMERA.match(a.stretch.strip())
    if not m:
        sys.exit("--stretch FROM-TO, in seconds or m:ss: --stretch 0-90")
    to = Path(a.out).resolve() if a.out else None
    file = to if to and to.suffix == ".mp4" else None
    W = Path(a.renders).resolve() / "pieces" if a.renders else (P / "renders" if file or not to else to) / "pieces"
    have = json.loads(look._read(W / "have.json") or "{}")
    if not have:
        sys.exit(f"nothing is filmed in {W.parent} yet (no have.json): start `fast_render.py PROJECT --out {W.parent} --watch`")
    fps = Fraction(have["fps"])
    x, y = (round(look.seconds(v) * fps) for v in m.groups())
    want = W / "want" / f"{x}_{y}"
    while True:
        rows = [r for r in have["pieces"] if r[0] < y and r[1] > x]
        gaps, at = [], max(0, x)
        for p, q, f in sorted(rows):
            if p > at:
                gaps.append((at, p))
            if not f or not (W / f).exists():
                gaps.append((p, q))
            at = max(at, q)
        if at < min(y, have["total"]):
            gaps.append((at, min(y, have["total"])))
        if not gaps and rows or time.time() - t0 >= a.wait or not (W / "watching").exists():
            break
        want.parent.mkdir(exist_ok=True)
        want.touch()                               # the camera sees it and films this stretch before all others
        time.sleep(1)
        have = json.loads(look._read(W / "have.json") or "{}") or have
    if not gaps:
        want.unlink(missing_ok=True)
    if gaps and not a.wait and (W / "watching").exists():
        want.parent.mkdir(exist_ok=True)
        want.touch()
    if gaps or not rows:
        print(f"NOT COMPLETE: {a.stretch} still needs " + ", ".join(f"{clock_of(float(p / fps))}-{clock_of(float(q / fps))}" for p, q in gaps[:8]) + (f" and {len(gaps) - 8} more" if len(gaps) > 8 else "")
              + f". Complete now: {stretches_of(have['pieces'], fps)}" + (". The camera films this stretch first now: --wait 240 waits for it" if (W / "watching").exists() else ""))
        sys.exit(1)
    rows.sort()
    a0, b0 = rows[0][0], rows[-1][1]
    file = file or W.parent / f"stretch_{float(a0 / fps):.2f}_{float(b0 / fps):.2f}.mp4"
    file.parent.mkdir(parents=True, exist_ok=True)
    snd = sound(a.audio, SimpleNamespace(W=file.parent), float(a0 / fps), float((b0 - a0) / fps), keep=False) if a.audio else None
    join([W / f for *_, f in rows], file, fps, SimpleNamespace(W=file.parent), snd)
    if snd:
        snd.unlink(missing_ok=True)
    n = frames(file)
    if n != b0 - a0:
        sys.exit(f"{file}: {n} pictures instead of {b0 - a0}")
    file.with_suffix(".first").write_text(f"{float(a0 / fps):.4f}")        # motion_check.py reads it: a piece may begin before the second that was asked for
    F = SimpleNamespace(fps=fps, on=lambda p, q: [(s, e, SimpleNamespace(name=i), "") for s, e, i in have["shots"] if s < q and e > p])
    film_sheet(F, [(p, q, f.split(".")[0]) for p, q, f in rows], SimpleNamespace(W=W), a0, b0, file.with_suffix(".jpg"), tidy=False)
    more = every_second(file, [(s, e, i) for s, e, i in have["shots"] if s < b0 and e > a0], a0, b0, fps)
    for x in flashes(W, [(p, q, f.split(".")[0]) for p, q, f in rows], fps, have["shots"]):
        print(x)
    print(f"for the reviewer, a picture a second, each scene's first and last one too: {', '.join(x.name for x in more)}")
    print(f"{file}: second {float(a0 / fps):.2f} to {float(b0 / fps):.2f} of the film, {n} pictures" + (", with sound" if snd else "") + f", in {time.time() - t0:.1f} s; {file.with_suffix('.jpg').name} is its sheet"
          + ("" if (W / "watching").exists() else f" (no camera runs: as it was at {time.strftime('%H:%M', time.localtime((W / 'have.json').stat().st_mtime))})"))


def every_second(file, shots, a0, b0, fps, step=1.0):
    """FILE_1.jpg, FILE_2.jpg, ...: each scene just after it begins, then once a second, and just before it ends, with film second and second of the scene. Read from the file in one go:
    no browser, no place in any queue"""
    from PIL import Image
    want = []
    for s, e, i in shots:
        s, e = max(s, a0), min(e, b0)
        at = [s + round(.12 * fps)]
        while at[-1] + step * fps < e - .4 * fps:
            at.append(at[-1] + round(step * fps))
        want += [(n, i, s) for n in dict.fromkeys([*at, max(s, e - 1 - round(.1 * fps))]) if s <= n < e]
    want.sort()
    w, h, W, rows = 384, 216, 5, 7
    k = sorted({n - a0 for n, *_ in want})
    raw = subprocess.run(look.FF[:-1] + ["-threads", "6", "-i", str(file), "-an", "-vf", "select='" + "+".join("(" + "+".join(f"eq(n,{x})" for x in k[i:i + 40]) + ")" for i in range(0, len(k), 40)) + f"',scale={w}:{h}:flags=area", "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                         stdin=subprocess.DEVNULL, capture_output=True).stdout
    size, out = w * h * 3, []
    if len(raw) < size * len(k):
        print(f"  THE SHEETS ARE NOT WHOLE: {len(raw) // size} of {len(k)} pictures of {file.name} could be read; a red place has none")
    pic = {n: Image.frombytes("RGB", (w, h), raw[j * size:(j + 1) * size]) for j, n in enumerate(k) if len(raw) >= (j + 1) * size}
    for old in file.parent.glob(f"{file.stem}_[0-9].jpg"):
        old.unlink(missing_ok=True)
    for c in range(0, len(want), W * rows):
        f = file.with_name(f"{file.stem}_{c // (W * rows) + 1}.jpg")
        look.sheet([look.tag(pic.get(n - a0, Image.new("RGB", (w, h), (90, 0, 0))).copy(), f"{i} {clock_of(float(n / fps))} +{float((n - s) / fps):.1f}", 13) for n, i, s in want[c:c + W * rows]], W, f)
        out.append(f)
    return out


# ------------------------------------------------------------------------------------------------- ahead of the writers
def theme(P, kit=None, say=print):
    """theme.css as `shotbook.py book` writes it, from the kit's file or from what is there: every filmed piece hangs on it. -> is there one?"""
    f = P / "theme.css"
    if not kit and not f.exists():
        return False
    was = shotbook.renew(f, shotbook.theme_css(Path(kit or f).read_text(encoding="utf-8")))
    if was is not None:
        say("theme.css " + (f"taken from {kit}" if kit else "of the project: put in order") + ", as `shotbook.py book` does it")
    return True


def arranged(M, fps, total, page):
    """index.html of the shots in M as they are now, as book writes it, written only when it says something else. page: the head and title of this one stay.
    -> are there any shots?"""
    R = sorted((json.loads(f.read_text(encoding="utf-8")) for f in (M / "build" / "shots").glob("*.json")), key=lambda r: r["start_f"])
    if not R:
        return False
    head, n = re.search(r"<head[^>]*>.*?</head>", page, re.S | re.I), max([r["end_f"] for r in R] + [round((total or 0) * fps)])
    page = shotbook.index_page(R, fps, n / float(fps), head=head and head[0])
    if look._read(M / "index.html") != page:
        swap(M / "index.html", page)
    return True


def drafts(job):
    """{scene: why}: the drafts of `shots/film.py` that nobody has changed or accepted yet"""
    out = {}
    try:
        sys.path.append(str(Path(__file__).resolve().parents[1] / "assets" / "film_starter"))
        import drafts as d
        for f in (job / "shots").glob("*.py"):
            text = look._read(f)
            if "# draft " in text:
                out.update({i: "is an untouched draft" for i, (h, body, a, _) in d.blocks(text).items() if h == d.sha(body) and text[a:].startswith("# draft ")})
    except Exception:  # noqa: BLE001        (no drafts, or a file that is being written)
        pass
    finally:
        sys.path.pop()
    return out


class Ahead:
    """the film as far as it is written: what `shotbook.py book` would make of the scenes of this moment, in a folder of its own (OUT/ahead), so that
    nothing is written into the project while others work in it"""

    def __init__(self, P, out, fps, total, quiet, records, say=print):
        self.P, self.J, self.M, self.quiet, self.total, self.records = P, out / "ahead", out / "ahead" / "project", quiet, total, records
        self.fps, self.busy, self.aside, self.state, self.rows, self.no_source, self.new, self.say = fps, {}, {}, None, {}, {}, False, say
        self.born, self.loose, self.repaired, self.named = {}, set(), set(), {}      # when each scene was written; without a record; changed after a review named them
        self.times, self.back, self.wanted, self.calm, self.busy_at = {}, {}, set(), False, time.time()      # how often each scene was filmed; when its writer handed it back; asked for with --stretch; nobody waits
        for d in ("project/compositions", "project/build/shots", "project/build/plain", "review"):
            (self.J / d).mkdir(parents=True, exist_ok=True)

    def scenes(self):
        """takes over every scene that has not changed for a while. -> did anything change?"""
        import transitions
        P, M, now, new, there = self.P, self.M, time.time(), False, set()
        self.busy = {}
        for j in sorted((P / "build" / "shots").glob("*.json")):
            i = j.stem
            there.add(i)
            try:
                page = P / "compositions" / f"{i}.html"
                doc = page.read_bytes()
                if doc.startswith(transitions.MARK.strip().encode()):          # book has been here: the scene as it was written
                    page, j = (P / "build" / "plain" / f"{i}{e}" for e in (".html", ".json"))
                    doc = page.read_bytes()
                doc, rec = doc.replace(b"\r\n", b"\n"), j.read_bytes().replace(b"\r\n", b"\n")
                self.born[i] = max(page.stat().st_mtime, j.stat().st_mtime)
                age = now - self.born[i]
                json.loads(rec)
            except (OSError, ValueError):
                self.busy[i] = "being written"
                continue
            if self.aside.get(i, ("",))[0] == hashlib.sha1(doc + rec).hexdigest():
                continue
            if all((M / "build" / "plain" / f"{i}{e}").is_file() and (M / "build" / "plain" / f"{i}{e}").read_bytes() == x for e, x in ((".html", doc), (".json", rec))) and (M / "compositions" / f"{i}.html").exists():
                continue
            if age < self.quiet_of(i):
                self.busy[i] = f"changed {max(0, age):.0f} s ago"
                continue
            (M / "compositions" / f"{i}.html").write_bytes(doc)
            (M / "build" / "shots" / f"{i}.json").write_bytes(rec)
            self.aside.pop(i, None)
            new = True
        for f in (M / "build" / "shots").glob("*.json"):
            if f.stem not in there:
                self.drop(f.stem)
                new = True
        a, b = look._read(P / "build" / "arrive.json"), M / "build" / "arrive.json"
        if a != look._read(b):
            b.write_text(a, encoding="utf-8") if a else b.unlink(missing_ok=True)
            new = True
        return new or not (M / "index.html").exists()

    def quiet_of(self, i):
        """seconds this scene has to stand unchanged before it is filmed. PEOPLE FIRST: a scene that its writer still works on is not filmed again and again (a film of 18,200 pictures
        took 50,000): 90 s, then 180 and 360 after it was filmed once and twice; without a record 360. At once: what its writer has handed back (build/handed/wN) and what --stretch asks for;
        soon: what was repaired after a review, and everything when nobody has waited for anything for half a minute"""
        if self.quiet <= 0 or self.back.get(i, 0) >= self.born.get(i, 0) - 1:
            return min(self.quiet, 3)
        if i in self.wanted or i in self.repaired:
            return min(self.quiet, 8 if i in self.wanted else 25)
        if self.calm:
            return min(self.quiet, 25)
        return self.quiet * (4 if i in self.loose else 2 ** min(2, round(self.times.get(i, 0))))

    def ask(self, W, F):
        """who waits, what is handed back, what is wanted"""
        now = time.time()
        if priority.waiting():
            self.busy_at = now
        self.calm = now - self.busy_at > 30
        self.back = {}
        for f in (self.P.parent / "build" / "handed").glob("*"):
            try:
                self.back.update(dict.fromkeys(look._read(f).split(), f.stat().st_mtime))
            except OSError:
                pass
        self.wanted = set()
        for f in (W / "want").glob("*_*"):
            try:
                if now - f.stat().st_mtime > 600:
                    f.unlink()
                elif F:
                    a, b = map(int, f.name.split("_"))
                    self.wanted |= {s[2].name for s in F.on(a, b)}
            except (OSError, ValueError):
                pass

    def drop(self, i):
        for f in (self.M / "compositions" / f"{i}.html", self.M / "build" / "shots" / f"{i}.json", *(self.M / "build" / "plain").glob(f"{i}.*")):
            f.unlink(missing_ok=True)

    def book(self):
        """the arrivals, then index.html, as book writes them"""
        import transitions
        while any((self.M / "build" / "shots").glob("*.json")):
            try:
                transitions.apply(self.M, say=lambda *_: None)
                break
            except (SystemExit, KeyError, TypeError, ValueError, OSError) as e:
                i = str(e).split(":")[0].strip()
                src = self.M / "build" / "shots" / f"{i}.json"
                if not src.exists():
                    raise RuntimeError(f"the arrivals cannot be made: {e}") from e
                sums = hashlib.sha1((self.M / "build" / "plain" / f"{i}.html").read_bytes() + (self.M / "build" / "plain" / f"{i}.json").read_bytes()).hexdigest()
                self.aside[i] = sums, str(e)
                self.drop(i)
        return arranged(self.M, self.fps, self.total, look._read(self.P / "index.html"))

    def sources(self):
        """{scene: why} from origin_check.py: only that scene waits"""
        import origin_check
        job = self.P.parent
        if not (self.P / "build" / "shots").is_dir():
            return {s: r for s, r, stop, _ in origin_check.check(job) if stop}
        text = origin_check.records(job, self.records) + "\n- no-scene: real | - | so that a film without any record yet is not taken for one that needs none\n"
        for f, t in ((self.J / "ASSETS.md", text), (self.J / "review" / "DISMISSED.md", look._read(job / "review" / "DISMISSED.md"))):
            if look._read(f) != t:
                f.write_text(t, encoding="utf-8")
        return {s: ("no line in ASSETS.md or mat/*.md" if r == "no-source" else f"{r}: {w}"[:90]) for s, r, stop, w in origin_check.check(self.J, origin_check.find_pack(job)) if stop}

    def look_again(self):
        """-> the film as it is now, or None before the first scene. self.rows: {scene: why it is not filmed yet}"""
        if not theme(self.P, say=self.say):
            self.rows = {"NO theme.css": "in the project: NOTHING is filmed until it is there (--theme STYLE/pack/theme.css puts it there)"}
            return None
        if (self.P / "build" / "shots").is_dir():
            self.new = self.scenes() or self.new
            if self.new and self.book():
                self.new = False
            if not (self.M / "index.html").exists():
                self.rows = dict(self.busy)
                return None
            F = Film(self.P, self.fps, self.M)
        elif (self.P / "index.html").exists():         # a film of another route: as it is booked
            F, now = Film(self.P, self.fps), time.time()
            self.busy = {s[2].name: "changed just now" for s in F.shots if now - s[2].file.stat().st_mtime < self.quiet}
        else:
            return None
        now, state = time.time(), (F.head, tuple(s[2].text for s in F.shots), tuple(look._read(self.P.parent / x) for x in ("ASSETS.md", "review/DISMISSED.md")),
                                   tuple((str(f), f.stat().st_mtime) for g in self.records for f in self.P.parent.glob(g)))
        if state != self.state:
            self.no_source, self.state = self.sources(), state
        raw = drafts(self.P.parent)
        # nobody has written down yet where its pictures come from: it is filmed all the same once it stands, after the others (the finished file still wants the record)
        self.loose = {i for i, w in self.no_source.items() if w.startswith("no line") and i not in raw}
        self.repaired = self.mended()
        self.rows = {**{i: w for i, (_, w) in self.aside.items()}, **{i: w for i, w in self.no_source.items() if i not in self.loose}, **raw, **{i: f"holds {w}: local_render.py has to make this film" for i, w in F.cannot.items()}, **self.busy}
        for *_, sc, _t in F.shots:
            for rel in sc.files:
                try:
                    st = (self.P / rel).stat()
                    why = f"{Path(rel).name} is being written" if now - st.st_mtime < 5 or not st.st_size else f"changed {now - st.st_mtime:.0f} s ago" if now - st.st_mtime < self.quiet_of(sc.name) and self.back.get(sc.name, 0) < st.st_mtime else ""
                except OSError:
                    why = f"{Path(rel).name} is not there" if MEDIA.search(rel) else ""
                if why:
                    self.rows.setdefault(sc.name, why)
        return F

    def mended(self):
        """the scenes a review has named (a line of review/*.md with MUST begins with their id) and that were written again after it"""
        for f in (self.P.parent / "review").glob("*.md"):
            try:
                t = f.stat().st_mtime
                if f.name != "DISMISSED.md" and self.named.get(f, (0,))[0] != t:
                    self.named[f] = t, set(re.findall(r"(?m)^[\s|*#-]*([A-Za-z]+\d+\w*)\b(?=.*\bMUST\b)", look._read(f)))
            except OSError:
                pass
        return {i for t, ids in self.named.values() for i in ids if self.born.get(i, 0) > t}

    def rank(self, F, p):
        """who is filmed first: 0 asked for with --stretch or repaired after a review, 1 accepted, 2 without a record"""
        on = {s[2].name for s in F.on(p[0], p[1])}
        return 0 if on & (self.repaired | self.wanted) else 2 if on & self.loose else 1

    def why(self, F, every, whole):
        """what is not filmed and not to be filmed now, in words: "3 changed just now (c04 48 s ago), 8 untouched drafts (a01 a02 ...)" """
        kinds = {}
        for i, w in self.rows.items():
            k = ("changed just now" if re.match(r"changed|being written", w) else "untouched drafts" if "draft" in w else "whose files are not there yet" if re.search(r"is being written|is not there", w) else
                 "that cannot be filmed")
            kinds.setdefault(k, []).append(f"{i} {w[8:]}" if w.startswith("changed ") else i if "draft" in w else f"{i}: {w}")
        most = {"untouched drafts": 14, "changed just now": 5}
        return ", ".join(f"{len(v)} {k} ({', '.join(v[:most.get(k, 4)])}{' ...' if len(v) > most.get(k, 4) else ''})" for k, v in kinds.items())

    def ready(self, F):
        """[(from, to)] whose scenes are all there and whole, and the pictures nobody has written yet. A scene beside a hole waits: the one that comes there may
        arrive over it, or it over the next one. In a row of scenes that lie over one another each piece counts alone"""
        S, ok, hole = F.shots, [], 0
        total = F.f(self.total) if self.total else 0
        for a, b in F.stretches():
            on = F.on(a, b)
            if not on:
                hole += b - a
                continue
            waits = {s[2].name for s in on if s[2].name in self.rows}
            if a and not any(s[1] == a for s in S):
                waits |= {s[2].name for s in on if s[0] <= a}
            if b != total and not any(s[0] == b for s in S):
                waits |= {s[2].name for s in on if s[1] >= b}
            if not waits:
                ok.append((a, b))
            elif len(waits) < len(on):
                ok += [(x, y) for x, y in F.pieces(a, b) if not any(s[2].name in waits for s in F.on(x, y))]
        return ok, hole


def hands_of(a):
    """how many browsers may film: what the switch and the free memory allow, fewer with --browsers"""
    n = priority.film_hands() if a.watch else priority.cameras()
    return min(a.browsers or n, n)


def watch(a, P, OUT, fps, lk):
    """films what is ready, again and again, until the film is complete or somebody asks for the end"""
    say = lambda s: print(f"{time.strftime('%H:%M:%S')} {s}", flush=True)
    A = Ahead(P, OUT, fps, a.total, a.quiet, a.records, say)
    enc, args = codec(a.encoder, fps, OUT / "pieces")
    W, told, t0, n0, end, every, bad, made, head = None, 0, time.time(), None, None, [], {}, {}, None
    then, flash, now_, of = (t0, 0), [], 0, 0
    if a.total:
        fade, black = ending_of(a, P)
        end = (film_look.ending(a.total, fade, black), fade) if fade else None
    stop, sign, once, whole = OUT / "pieces" / "stop", Sign(), set(), ""
    half = max(1, round(fps / 2))
    slots = lambda x, y: range(x // half, max(x // half + 1, y // half))         # half seconds of the film
    for f in (OUT / "pieces").glob("*.bad"):                                      # tried once more by every new call
        f.unlink(missing_ok=True)
    for f in (OUT / "pieces").glob("*.ok"):                                       # what an earlier call has filmed
        once.update(slots(*(json.loads(look._read(f) or "{}").get("at") or (0, 0))))
    theme(P, a.theme, say)
    say(f"ahead: up to {hands_of(a)} browser(s) (power {priority.power()}), {enc}, look: {', '.join(lk) or 'none'}" + ("" if a.total else "; without --total it cannot know when the film is complete: --stop ends it"))
    F, again = None, set()
    try:
        while True:
            try:
                A.ask(OUT / "pieces", F)
                F = A.look_again() or F
            except (SystemExit, RuntimeError, OSError, ValueError) as e:          # one odd file must not end the watch
                A.rows["film"] = str(e)[:160]
            pieces, left, hole = [], [], 0
            if F and F.shots:
                if W is None:
                    W = Works(OUT, enc, args, [F.shots[0][2].w, F.shots[0][2].h], lk, a.small, a.no_look)
                ok, hole = A.ready(F)
                old = [p for p in every if W.whole(p[2])] if head not in (None, F.head) else []
                if old:
                    say(f"THEME.CSS IS ANOTHER ONE NOW (or the head of index.html): {len(old)} filmed pieces, {sum(y - x for x, y, _ in old) / float(fps):.0f} s, do not fit it and are "
                        f"filmed again. They stay in {W.W}: put the old file back and they count again")
                head = F.head
                every = [(x, y, F.key(x, y, W.how)) for x, y in F.pieces(0, F.total) if F.on(x, y)]
                pieces = [p for p in every if any(s <= p[0] and p[1] <= e for s, e in ok)]
                left = [p for p in pieces if not W.whole(p[2])]
                bad = {k: json.loads(look._read(W.W / f"{k}.bad") or "{}") for *_, k in left if (W.W / f"{k}.bad").exists()}
                for r in bad.values():
                    A.rows.setdefault(r.get("name") or "?", (r.get("error") or "did not load: " + ", ".join(r.get("lost") or ["?"]))[:120])
                left = [p for p in left if p[2] not in bad]
                again = {p for p in left if sum(h in once for h in slots(*p[:2])) * 2 >= len(slots(*p[:2]))}      # filmed before, changed since: somebody waits for it
                left.sort(key=lambda p: (A.rank(F, p), p not in again, p[0]))
                sign.on(left)
                W.list(F, left, watch=True)
                for f in (W.W / "claim").iterdir():                              # a piece that was thrown away and is wanted again
                    if f.name in {k for *_, k in left} and (W.W / f"{f.name}.ok").exists():
                        f.unlink(missing_ok=True)
                if left:
                    W.hands(min(hands_of(a), len(left)))
                    if W.lost > 3 and not W.ws:
                        sys.exit("the browsers break again and again: look at the messages above")
                dress = [p for p in pieces if a.total or p[1] < F.total - F.f(6)]
                W.fit(F, dress, end)
                W.dress(F, dress, end)
                whole = W.tell(F, every, end)
                once.update(h for x, y, k in pieces if W.whole(k) for h in slots(x, y))
                there = {k for *_, k in every if W.whole(k)}                       # as the scenes are now, also of one that somebody has open
                now_, of = sum(y - x for x, y, k in every if k in there), F.f(a.total) if a.total else F.total
                filmed = [sc.name for s, e, sc, _ in F.shots if all(k in there for x, y, k in every if x < e and y > s) and sc.name not in A.busy]
                swap(W.W / "state.json", json.dumps(dict(at=round(time.time(), 1), filmed=filmed, waits=A.rows, s=round(now_ / float(fps), 1), of=round(of / float(fps), 1), left=len(left))))
                for x, y, k in pieces:                                               # older versions of a scene count as work too
                    if k not in made and W.whole(k):
                        made[k] = y - x
                        if n0 is not None and not json.loads(look._read(W.W / f"{k}.ok") or "{}").get("same"):
                            for s, e, sc, _ in F.on(x, y):
                                A.times[sc.name] = A.times.get(sc.name, 0) + (min(e, y) - max(s, x)) / (e - s)
                n0 = sum(made.values()) if n0 is None else n0
            asked = stop.exists()
            dressing = W is not None and any(not j.done() for j in W.jobs.values())
            full = bool(F and F.shots and a.total and F.total == F.f(a.total) and not hole and not left and not dressing and len(pieces) == len(every) and not bad and not A.busy and not A.aside)
            if time.time() - told >= 60 or asked or full and not a.stay:
                told = time.time()
                if F and W:
                    n, kinds = sum(made.values()) - n0, [sum(A.rank(F, p) == r for p in left) for r in (0, 1, 2)]
                    fast, then = (n - then[1]) / max(1, told - then[0]), (told, n)
                    flash = flashes(W.W, [p for p in every if p[2] in there], fps, [(s, e, sc.name) for s, e, sc, _ in F.shots], end and end[0] + end[1] if end else None)
                    sec = lambda P: f"{sum(y - x for x, y, _ in P) / float(fps):.0f} s"
                    waits = A.why(F, every, there)
                    say(f"{now_ / float(fps):.0f} of {of / float(fps):.0f} s filmed as the scenes are now, {fast:.1f} pictures a second since the last line ({n / max(1, told - t0):.1f} in all). "
                        + (f"To film now: {len(left)} pieces, {sec(left)} ({kinds[0]} asked for or repaired after a review, {kinds[1]} accepted, {kinds[2]} without a record), %d browser(s) and %d tab(s) for stills at work." % look.at_work() + (f" PEOPLE FIRST: {priority.waiting()} order(s) for clips or stills in hand, the camera takes {hands_of(a)} browser(s)." if priority.waiting() else "") if left else
                           "THE CAMERA WAITS, nothing is ready to film." if now_ < of else "Nothing left to film.")
                        + (f" Not ready: {waits}" + ("; " if waits and hole > fps else "") + (f"{float(hole / fps):.0f} s of the film have no scene yet" if hole > fps else "") + "." if waits or hole > fps else "") + f" Complete: {whole}" + "".join(f"\n         {x}" for x in flash))
                else:
                    say("no scene to film yet" + "".join(f"; {i} {w}" for i, w in list(A.rows.items())[:5]))
            if asked or full and not a.stay:
                say("everything is there" if full else "stopped: the pieces stay, the same command goes on from here")
                break
            time.sleep(2)
    except KeyboardInterrupt:
        say("stopped: the pieces stay, the same command goes on from here")
    finally:
        if W:
            if F:
                W.list(F, [], watch=False)                                       # the browsers end after the piece in their hands
            t = time.time()
            while any(w.poll() is None for w in W.ws) and time.time() - t < 25:
                time.sleep(.2)
            W.close()
        sign.on(False)
        stop.unlink(missing_ok=True)
        (OUT / "pieces" / "watching").unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------- the end: one file
def ending_of(a, P):
    """--fade and --black: given, else what book wrote for this film, else as finish_film.py"""
    t = {}
    for f in ("timeline.json", "parts.json"):
        try:
            j = json.loads(look._read(P / f) or "{}")
            t = {k: j[k] for k in ("fade", "black") if j.get(k) is not None} or t
        except ValueError:
            pass
        if t:
            break
    return tuple(float(x if x is not None else t.get(k, d)) for x, k, d in ((a.fade, "fade", 3.5), (a.black, "black", 1.0)))


def film_sheet(F, plan, W, a0, b0, out, tidy=True):
    """the middle of every shot, from the pieces themselves; a picture of an unchanged piece is kept"""
    from PIL import Image
    S = [(s, e, sc) for s, e, sc, _ in F.on(a0, b0)]
    cols = 8 if len(S) > 24 else 5
    w, h = 1920 // cols, 1080 // cols
    (W.W / "thumb").mkdir(exist_ok=True)

    def one_(x):
        s, e, sc = x
        m, t = (max(s, a0) + min(e, b0)) // 2, 0
        p = next(p for p in plan if p[0] <= m < p[1])
        f, t = W.W / "thumb" / f"{p[2]}_{m}_{w}.png", float(m / F.fps)
        if not f.exists():
            im = look.pull(W.W / f"{p[2]}.mp4", float((m - p[0]) / F.fps) + .001, 1, 25., w, h)[0]
            (Image.fromarray(im) if im is not None else Image.new("RGB", (w, h), (90, 0, 0))).save(f)
        return look.tag(Image.open(f).convert("RGB"), f"{sc.name} {int(t // 60)}:{t % 60:04.1f}", 12)
    with ThreadPoolExecutor(4) as ex:
        look.sheet(list(ex.map(one_, S)), cols, out)
    keep = {p[2] for p in plan}
    for f in (W.W / "thumb").glob("*.png") if tidy else ():
        if f.name[:20] not in keep:
            f.unlink(missing_ok=True)


def sound(audio, W, start, total, keep=True):
    """the mix (from second `start`) as AAC, kept until the mix changes; the picture's length exactly"""
    st = Path(audio).stat()
    f = W.W / f"sound_{hashlib.sha1(f'{Path(audio).resolve()}|{st.st_size}|{st.st_mtime_ns}|{start:.4f}|{total:.4f}'.encode()).hexdigest()[:12]}.m4a"
    if not f.exists():
        for old in W.W.glob("sound_*") if keep else ():
            old.unlink(missing_ok=True)
        t = f.with_suffix(".new")
        subprocess.run(look.FF + (["-ss", f"{start:.6f}"] if start else []) + ["-i", str(audio), "-vn", "-c:a", "aac", "-b:a", "192k", "-af", f"apad,atrim=0:{total:.4f}", "-f", "mp4", str(t)], stdin=subprocess.DEVNULL, check=True)
        os.replace(t, f)
    return f


def join(files, out, fps, W, audio=None, web=True):
    """pieces -> one file, nothing encoded"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lst, new = W.W / f"list_{out.stem}.txt", out.with_name(out.stem + ".new.mp4")
    lst.write_text("".join(f"file '{f.name if f.parent == W.W else f.resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    subprocess.run(look.FF + ["-f", "concat", "-safe", "0", "-i", str(lst)] + (["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0"] if audio else []) + ["-c", "copy", "-video_track_timescale", str(fps.numerator * 512)]
                   + (["-movflags", "+faststart"] if web else []) + [str(new)], stdin=subprocess.DEVNULL, check=True)
    os.replace(new, out)
    lst.unlink(missing_ok=True)


def finish(a, F, plan, W, end, a0, b0, heard):
    """--final, --send, --prelook, side by side. heard: the sources of the mix and the mix as AAC, begun while the pictures were made"""
    import recorded_audio
    n, total, t0 = b0 - a0, float((b0 - a0) / F.fps), time.time()
    src, snd = [x.result() for x in heard] if heard else (None, None)
    both = [W.dressed(F, p, end) for p in plan]
    want = [(a.final, [x for x, _ in both], snd, False), (a.send, [y for _, y in both], snd, True), (a.prelook, [W.W / f"{k}.mp4" for *_, k in plan], None, False)]
    want = [w for w in want if w[0]]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda w: join(w[1], w[0], F.fps, W, w[2], w[3]), want))
    for f, *_ in want:
        got = frames(f)
        if got != n:
            sys.exit(f"{f}: {got} pictures instead of {n}: call it again with --fresh")
        print(f"{f}: {got} pictures, {total:.2f} s, {Path(f).stat().st_size / 1e6:.0f} MB", flush=True)
    if src and a.final:
        recorded_audio.record(a.final, src)
    if a.send and Path(a.send).stat().st_size / 1e6 > a.send_mb:
        print(f"  {a.send} is over {a.send_mb:g} MB", flush=True)
    print(f"joined in {time.time() - t0:.0f} s" + (f", fade to black from {end[0]:.2f} s" if end else ""), flush=True)


def as_written(a, P, OUT, fps):
    """the film of this moment. The scenes may be newer than the last `shotbook.py book`: without their arrivals and with an old index.html they would be other
    pictures, and pieces made ahead would not fit. So the arrivals and index.html are made here as book makes them: in the project for the whole film,
    beside it for a --range, while others may be writing"""
    if not any((P / "build" / "shots").glob("*.json")):
        return Film(P, fps)
    import transitions
    theme(P, a.theme)
    if a.range:
        A = Ahead(P, OUT, fps, a.total, -60, a.records)
        A.scenes()
        A.book()
        if A.busy or A.aside:
            sys.exit("NOT FILMED: " + "; ".join([f"{i} {w}" for i, w in A.busy.items()] + [w for _, w in A.aside.values()]))
        return Film(P, fps, A.M)
    said = []
    transitions.apply(P, say=said.append)
    arranged(P, fps, a.total, look._read(P / "index.html"))
    print(f"arrivals and index.html as book writes them: {said[-1].strip()}", flush=True)
    return Film(P, fps)


def take(W, want_watch=False):
    """the lock of OUT/pieces. A render ahead gives it up when somebody else needs it"""
    W.mkdir(parents=True, exist_ok=True)
    mine = look._lock(W / "run.lock")
    if not mine and (W / "watching").exists() and not want_watch:
        print("the render ahead is asked to stop, this call goes on with its pieces", flush=True)
        (W / "stop").touch()
        t = time.time()
        while not mine and time.time() - t < 60:
            time.sleep(.3)
            mine = look._lock(W / "run.lock")
    t = time.time()
    while not mine and want_watch and time.time() - t < 40 and ((W / "stop").exists() or not (W / "watching").exists()):          # the one before is just ending
        time.sleep(.3)
        mine = look._lock(W / "run.lock")
    if not mine:
        sys.exit(f"another render works in {W.parent} already: wait for it, or give this one its own --out")
    (W / "stop").unlink(missing_ok=True)
    return mine


def main():
    look.outside()                                 # the camera's decodes are short, and the film waits for them
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        priority.apply(priority.camera())
        return worker(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--out", help="the folder of the renders")
    ap.add_argument("--range", nargs=2, metavar=("FROM", "TO"), help="only this stretch of the film (seconds or m:ss)")
    ap.add_argument("--stretch", "--join", metavar="FROM-TO", help="the filmed pieces of this stretch as one file (--out FILE.mp4, --audio MIX.wav), in seconds, while the camera goes on")
    ap.add_argument("--wait", type=float, default=0, metavar="S", help="with --stretch: wait so long until it is filmed; the camera films it before all others")
    ap.add_argument("--renders", metavar="DIR", help="with --stretch: the --out of the camera, when it is not PROJECT/renders")
    ap.add_argument("--browsers", type=int, default=0)
    ap.add_argument("--fps", default="", help="default: the film's own (data-fps), else 30; 30000/1001 is understood")
    ap.add_argument("--encoder", choices=("auto", "nvenc", "x264"), default="auto")
    ap.add_argument("--fresh", action="store_true", help="make every piece again")
    ap.add_argument("--resume", action="store_true", help="always on: finished pieces are kept (accepted for old calls)")
    ap.add_argument("--check", action="store_true", help="only say whether every scene can be made here")
    g = ap.add_argument_group("ahead of the writers")
    g.add_argument("--watch", action="store_true", help="film every scene as soon as it is ready, until the film is complete")
    g.add_argument("--total", type=float, help="the length of the film in seconds, so that --watch knows its end")
    g.add_argument("--theme", metavar="THEME.css", help="the kit's theme.css, as for `shotbook.py book`: put into the project when the watch starts")
    g.add_argument("--quiet", type=float, default=90, help="a scene is filmed when it has not changed for this many seconds; twice and four times as long after it was filmed once and twice")
    g.add_argument("--records", nargs="*", default=["mat/*.md"], metavar="GLOB", help="files of the job folder that hold lines of ASSETS.md before they are put together")
    g.add_argument("--stay", action="store_true", help="--watch goes on when the film is complete (while reviews are answered)")
    g.add_argument("--stop", action="store_true", help="end the --watch of this --out")
    g = ap.add_argument_group("the look and the finished file")
    g.add_argument("--look", metavar="LOOK.json")
    g.add_argument("--grade", default="")
    g.add_argument("--vignette", type=float, default=0.)
    g.add_argument("--look-png", metavar="PNG")
    g.add_argument("--grain", type=float, default=0.)
    g.add_argument("--fade", type=float, help="seconds of the fade to black at the end (default: as booked)")
    g.add_argument("--black", type=float, help="seconds of black after it (default: as booked)")
    g.add_argument("--audio", metavar="MIX.wav")
    g.add_argument("--final", metavar="FILE.mp4")
    g.add_argument("--send", metavar="FILE.mp4")
    g.add_argument("--send-mb", type=float, default=200)
    g.add_argument("--no-send", action="store_true", help="--watch makes no pieces for a copy to send")
    g.add_argument("--prelook", metavar="FILE.mp4")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    P, T = Path(a.project).resolve(), time.time()
    if not a.check:
        import host
        host.no_export(P, None if a.watch or a.stretch else a.range)
    if a.stretch:
        priority.apply()
        return stretch(a, P)
    priority.apply(priority.camera())
    if a.stop:
        w = Path(a.out or P / "renders") / "pieces"
        if (w / "watching").exists():
            (w / "stop").touch()
        return print("asked to stop" if (w / "watching").exists() else "no render ahead works there")
    lk = film_look.read(a.look, grade=a.grade, vignette=a.vignette, png=a.look_png, grain=a.grain)
    main_ = (re.search(r"<[^>]*data-composition-id=[\"']main[\"'][^>]*>", look._read(P / "index.html")) or [""])[0]
    fps = Fraction(a.fps or look.attr(main_, "data-fps") or "30").limit_denominator(1001)
    if a.watch:
        if not a.out:
            sys.exit("--out DIR is missing")
        OUT = Path(a.out).resolve()
        mine = take(OUT / "pieces", True)  # noqa: F841
        a.small = None if a.no_send or not a.total else (a.send_mb, a.total)
        a.no_look = not lk and not a.small
        (OUT / "pieces" / "watching").write_text(str(os.getpid()), encoding="utf-8")
        return watch(a, P, OUT, fps, lk)
    if a.check:
        F = Film(P, fps)
        if F.why:
            print("not here, use local_render.py: " + "; ".join(F.why[:8]))
            sys.exit(3)
        print(f"{len(F.shots)} shots, {F.total} pictures, {float(F.total / F.fps):.2f} s: every scene can be made here")
        return
    if not a.out:
        sys.exit("--out DIR is missing")
    OUT = Path(a.out).resolve()
    mine = take(OUT / "pieces")                    # noqa: F841    held until this process ends
    F = as_written(a, P, OUT, fps)
    if F.why:
        print("not here, use local_render.py: " + "; ".join(F.why[:8]))
        sys.exit(3)
    import origin_check
    rows = [r for r in origin_check.check(P.parent) if r[2]]
    refused = {r[0] for r in rows}
    a0, b0 = (max(0, F.f(look.seconds(a.range[0]))), min(F.total, F.f(look.seconds(a.range[1])))) if a.range else (0, F.total)
    if b0 <= a0:
        sys.exit("the range is empty")
    if not a.range:
        import empty_share
        empty_share.require(P, say=lambda x: print(x, flush=True))       # rule R37: far emptier than the channel is found on stills, before the film is filmed
    enc, args = codec(a.encoder, F.fps, OUT / "pieces")
    whole_look = bool(a.final or a.send or a.range and lk)
    W = Works(OUT, enc, args, [F.shots[0][2].w, F.shots[0][2].h], lk, (a.send_mb, float((b0 - a0) / F.fps)) if a.send else None, not whole_look)
    end = None
    if whole_look:
        fade, black = ending_of(a, P)
        end = (film_look.ending(float(F.total / F.fps), fade, black), fade) if fade else None
    plan = [(x, y, F.key(x, y, W.how)) for x, y in F.pieces(a0, b0)]
    waits = [p for p in plan if refused & {s[2].name for s in F.on(p[0], p[1])}]
    todo = [p for p in plan if p not in waits and (a.fresh or not W.whole(p[2]))]
    for *_, k in todo:
        W.forget(k)
    n = sum(y - x for x, y, _ in todo)
    N = max(1, min(len(todo), hands_of(a)))
    names = list(dict.fromkeys(s[2].name for x, y, _ in sorted(todo) for s in F.on(x, y)))
    print(f"{len(plan)} pieces, {b0 - a0} pictures at {F.fps} a second; {len(plan) - len(todo)} pieces kept, {len(todo)} to film ({n} pictures"
          + (f", of {len(names)} scenes: {' '.join(names[:12])}{' ...' if len(names) > 12 else ''}" if names else "") + f"), {N} browser(s), {enc}", flush=True)
    good, heard = [p for p in plan if p not in waits], []
    if a.audio and (a.final or a.send):            # the slow part of the join is the sound: it is made while the pictures are
        import recorded_audio
        ears = ThreadPoolExecutor(2)
        heard = [ears.submit(recorded_audio.verify, a.audio), ears.submit(sound, a.audio, W, float(a0 / F.fps), float((b0 - a0) / F.fps))]
    try:
        if todo:
            sign = Sign()
            sign.on(True)
            todo.sort(key=lambda p: p[0] - p[1])      # the long ones first, so that all browsers end together
            W.list(F, todo)
            t0 = told = grew = time.time()
            seen = 0
            W.hands(N)
            while any(w.poll() is None for w in W.ws):
                time.sleep(.3)
                W.dress(F, good, end)
                if time.time() - told >= 15:
                    told = time.time()
                    done = W.made(todo)
                    left = f", about {(n - done) * (told - t0) / done / 60:.1f} min left" if done else ""
                    if done > seen:
                        seen, grew = done, told
                    still = f"; no new picture for {told - grew:.0f} s, {sum(w.poll() is None for w in W.ws)} browser(s) alive: the PC is busy{desk.busy()}. It goes on by itself, do not start it again" if told - grew >= 30 else ""
                    print(f"  {done} of {n} pictures, {told - t0:.0f} s{left}{still}", flush=True)
            sign.on(False)
            print(f"  {n} pictures in {time.time() - t0:.0f} s ({(time.time() - t0) / n:.3f} s a picture)", flush=True)
    except KeyboardInterrupt:
        W.close()
        sys.exit("stopped: the same command goes on from here")
    bad, loose, warns = [], {}, []
    for x, y, k in good:
        r = json.loads(look._read(W.W / f"{k}.ok") or look._read(W.W / f"{k}.bad") or "{\"error\": \"not made\"}")
        nm = r.get("name") or "black"
        if r.get("error") or r.get("lost"):
            bad.append(f"{float(x / F.fps):.2f} s, {nm}: " + (r.get("error") or "did not load: " + ", ".join(r["lost"][:4])))
        warns += [f"{nm}: {w}" for w in r.get("warn") or []]
        for l in r.get("loose") or []:
            loose.setdefault(l, set()).add(nm)
    for w in dict.fromkeys(warns):
        print("  " + w)
    for l, s in loose.items():
        print(f"  no font file in the project for {l} ({', '.join(sorted(s)[:5])}): the computer's own is used")
    if any(look.NOT_HERE in x for x in bad):
        print("not here, use local_render.py: " + "; ".join(x for x in bad if look.NOT_HERE in x)[:600])
        sys.exit(3)
    if bad:
        print(f"{len(bad)} piece(s) not whole, the film is not joined:\n  " + "\n  ".join(bad[:20]) + "\nrepair them and call the same command again")
    if rows and (waits or not a.range):
        print(origin_check.table(rows))
        sys.exit("NOT JOINED: filler or a picture without a source (rule R20); everything else is filmed. Fix it, or `- filler SCENE: why` / `- source SCENE: why` in review/DISMISSED.md, "
                 "and call the same command again")
    if bad:
        sys.exit(1)
    for _ in range(3):
        W.dress(F, plan, end)
        W.dressed_all()
        if W.fit(F, plan, end):
            break
    if not a.range:
        W.tell(F, plan, end)
    white = flashes(W.W, plan, F.fps, [(s, e, sc.name) for s, e, sc, _ in F.shots], end and end[0] + end[1] if end else None)
    out = OUT / (f"range_{float(a0 / F.fps):.2f}_{float(b0 / F.fps):.2f}.mp4" if a.range else "part1.mp4")
    pic = OUT / ("film_sheet.jpg" if not a.range else out.stem + ".jpg")
    with ThreadPoolExecutor(1) as ex:
        s = ex.submit(film_sheet, F, plan, W, a0, b0, pic)
        if (a.final or a.send) and not a.range:
            import gatekeeper
            job = gatekeeper.before_join(P)            # the lock: a film job is joined only after a clean `run.py look`, and its copy to send stays in out/held/ until `run.py release`
            if job and a.send and Path(a.send).resolve() != job.held.resolve():
                print(f"the copy to send goes to {job.held}: run.py release hands it over", flush=True)
                a.send = str(gatekeeper.held(job, a.send))
        if a.final or a.send or a.prelook:
            finish(a, F, plan, W, end, a0, b0, heard)
        if not (a.final or a.send):
            join([W.dressed(F, p, end)[0] if whole_look else W.W / f"{p[2]}.mp4" for p in plan], out, F.fps, W)
            got = frames(out)
            if got != b0 - a0:
                sys.exit(f"{out}: {got} pictures instead of {b0 - a0}: call it again with --fresh")
        else:
            out = Path(a.final or a.send)
        s.result()
    if not a.range:
        d = float(F.total / F.fps)
        (P / "parts.json").write_text(json.dumps({"fps": float(F.fps) if F.fps.denominator > 1 else int(F.fps), "total": d, "parts": [{"part": 1, "t0": 0, "t1": d, "dur": d, "pre": 0}]}, indent=1), encoding="utf-8")
        W.tidy({k for *_, k in plan}, names={f.name for p in plan for f in W.dressed(F, p, end) if f} if whole_look else None)
    shutil.rmtree(W.W / "claim", ignore_errors=True)
    print("\n".join(white or ["no picture is entirely white or black"]))
    print(f"{out}: {b0 - a0} pictures, {float((b0 - a0) / F.fps):.2f} s of film, made in {time.time() - T:.0f} s. Look at {pic.name}")


if __name__ == "__main__":
    main()
