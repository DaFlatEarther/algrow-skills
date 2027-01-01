"""cut_orders.py - many clips cut in one call: `source_queue.py cut FILM ORDER ...`. Standard library only (its picture comes from clip_index.py).

    python source_queue.py cut FILM [--record mat/w1.md] [--orders FILE] ORDER [ORDER ...]

ORDER   [SCENE] NAME = FILE START-END [crop] [slow=N] [eq=...]  [+ FILE START-END ...]  [: what is seen]      SCENE: one word, the id of the plan (a09) or of a list of wishes (pull)
        "clip_lowe = 9cGjDSYDlik 171-177"                            the file's own seconds (also 2:51-2:57); 1920x1080, 30 fps, no sound
        "a09 clip_lowe = 9cGjDSYDlik 171-177 0,.02,.88 : Mitch Lowe in an interview"     left, top, width of the part to keep, as shares; 16:9
        "clip_hall = RNduJayfL3w 30-32.1 -tr"                         away from a logo at the top right (-tl -tr -bl -br -top -bottom -left -right: 88 % stays; -tr20: 80 %)
        "clip_open = RNdu 30-32.1 + RNdu 15.6-19.2"                   two moments in one clip, joined by a hard cut
        "clip_vine = hQx9ivYw 42-46 blur"                             a square or upright picture, whole, on its own blurred picture;
                                                                      blur=.225,.01,.55 only the square at left, top, width (never copy a whole download for this)
        slow=1.5 half as slow again, with real pictures in between (slow=0.8 is quicker); smooth: a steady walk or pan that stutters because the source has 24 or 25 pictures a second, or was brought to 30 with every fifth one doubled: same speed, real pictures in between; eq=gamma=1.4:contrast=1.08 a dark take made lighter
FILE    a path, a file name or its beginning, in FILM/clips/** or FILM/project/assets. Two parts of one video: the one that holds these seconds is taken, and said. Black bars go by themselves (crop=none keeps them).
--orders FILE   the orders from a file, one per line; - reads them from the shell
--record FILE   the record line of every order that names its scene and says what is seen goes into this file

The first lines, before anything is cut: "SAME SECONDS: ..." = another scene shows these seconds of the video already, or somebody orders them at this moment:
the viewer would see the same picture twice, so take other seconds. "SAME VIDEO: ..." = other seconds of it are taken or ordered by these scenes. Then one line per order. "THIS VIDEO ALREADY SERVES a05 d04" = other scenes show the same
video; the last lines name other downloads of the same thing: take one of those unless the scene is about this very video. "A CUT INSIDE at ..." too.

Result: FILM/project/assets/NAME.mp4 (cut on the processor: the graphics card belongs to the film camera; a key picture every half second), one line each in FILM/mat/clips_cut.md
with source, seconds and what is seen, and ONE picture with all clips of the call (24 on each, then the next one): look at it, nothing else is needed.
The work is done by a small server of this computer (desk.py), so a command that waits costs nothing, and one that is stopped leaves no half clip: what it
ordered is finished. The orders of all writers share a few places, the short ones first. A NEWER order for the clip of the same scene, or for the same moment, replaces the older one
("REPLACED", "INSTEAD OF"). A name that holds another moment is NOT written over: take another name, or --again when it is meant. A clip is whole in its place or not there. Files without a byte that a stopped program left in project/assets are named and removed after a minute.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SERVED = False                          # True in the server (desk.py)
LINE = None                             # the server's places for clips and looks (desk.Line); without a server every command has its own four
SLOW = threading.BoundedSemaphore(2)    # one slower take holds 300 MB
NEWEST, NEWER = {}, threading.Lock()    # {(film, clip): the newest order for it}: an older one that ends late must not write over it
NOWIN = 0x08000000 if os.name == "nt" else 0
VIDEO = (".mp4", ".mov", ".webm", ".mkv", ".m4v")
KEEP = .88
PAGE = 24                               # clips on one picture of an order
AWAY = {"tl": (1, 1), "tr": (0, 1), "bl": (1, 0), "br": (0, 0), "top": (.5, 1), "bottom": (.5, 0), "left": (1, .5), "right": (0, .5)}     # of what is cropped, the part at the left and at the top
AWAY_RE = re.compile(rf"-?({'|'.join(AWAY)})(\d\d)?")      # -tr, or -tr20: 20 % goes instead of 12


def ff(name):
    """ffmpeg through the gate (scripts/bin), also when the shell has not put it on PATH; ffprobe the installed one: the gate only passes it on, and on
    Windows every program that starts is looked at by the virus scanner, which costs more than the probe"""
    gate = Path(__file__).resolve().parents[1] / "bin" / f"{name}.exe"
    if os.name != "nt" or not gate.exists():
        return name
    if name == "ffprobe" and name not in _REAL:
        dirs = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not os.path.exists(os.path.join(d, "ffgate.rs"))]
        _REAL[name] = os.environ.get("VSR_REAL_FFPROBE") or shutil.which(name, path=os.pathsep.join(dirs)) or str(gate)
    return _REAL.get(name) or str(gate)


_REAL = {}


def label_time(t):
    return f"{t:.1f}" if t < 600 else f"{int(t // 60)}:{t % 60:04.1f}"


def probe(path):
    """(width, height, pictures a second, seconds) as they are shown: a phone film that is turned counts turned"""
    r = subprocess.run([ff("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate,duration:stream_side_data=rotation:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    try:
        j = json.loads(r.stdout)
        s = j["streams"][0]
        a, b = (float(x) for x in s["avg_frame_rate"].split("/"))
        w, h = int(s["width"]), int(s["height"])
        if any(abs(int(d.get("rotation") or 0)) % 180 == 90 for d in s.get("side_data_list") or []):
            w, h = h, w
        return w, h, a / b if b else 0.0, float(s.get("duration") or j["format"]["duration"])
    except (ValueError, KeyError, IndexError):
        raise ValueError(f"{Path(path).name}: no video in it ({(r.stderr or 'not readable').strip()[-120:]})") from None


class Several(SystemExit):
    """a short name that begins several files"""


def find_file(film, name, base=None):
    """a path, a file name or its beginning -> the file. A name with its folder ("s2_tower/coverr_1") is only the file of that folder. A short name that
    several files bear is no answer: they are named. base: the folder a path is meant from"""
    film, name = Path(film).resolve(), str(name).strip().strip('"')
    for p in (Path(base or ".") / name, film / name, film / "project" / "assets" / name):
        if p.is_file():
            return p.resolve()
    pool = [Path(d) / n for d, _, ns in os.walk(film / "clips") for n in ns if n.lower().endswith(VIDEO) and not n.startswith(".")]
    a = film / "project" / "assets"
    pool += [a / n for n in os.listdir(a) if n.lower().endswith(VIDEO) and not n.startswith(".")] if a.is_dir() else []
    low = name.replace("\\", "/").lower()
    bare = low[: low.rfind(".")] if low.endswith(VIDEO) else low
    short = low.rsplit("/", 1)[-1]
    whole = lambda p: "/" + p.with_suffix("").as_posix().lower()  # noqa: E731
    ways = [lambda p: whole(p).endswith("/" + bare), lambda p: "_".join(p.relative_to(film).with_suffix("").parts[1:]).lower() == bare.replace("/", "_")]
    if "/" in low:                                                   # the folder is said: the beginning of the name is enough, another folder is not
        ways.append(lambda p: ("/" + bare) in whole(p).replace(film.as_posix().lower(), "", 1))
    if "/" not in low or not (film / "clips").is_dir() or not any(low.split("/")[-2] in (q.lower() for q in p.parts) for p in pool):
        ways += [lambda p: p.stem.lower() == short, lambda p: p.name.lower().startswith(short), lambda p: short in p.stem.lower()]
    for fits in ways:
        got = [p for p in pool if fits(p)]
        if len({p.stem.lower() for p in got}) == 1 and len(got) > 1 and re.fullmatch(r"(coverr|mixkit|commons|openverse|nasa|archive|stock|youtube)_?\d+", got[0].stem.lower()):
            raise SystemExit(f"{name!r} is the name of {len(got)} files, say the folder too: " + ", ".join(sorted(f"{p.parent.name}/{p.stem}" for p in got)[:12]))
        if len({p.stem.lower() for p in got}) > 1:
            e = Several(f"{name!r} begins {len(got)} files, say which: " + ", ".join(sorted(p.name for p in got)[:12]))
            e.files = got
            raise e
        if got:
            return max(got, key=lambda p: p.stat().st_size)
    raise SystemExit(f"no video like {name!r} in {film.name}/clips or project/assets")


def find_part(film, name, a, b, base=None):
    """(file, seconds to take off) for the seconds a to b. Two downloads of one video (ID__170, ID__286): the only one that holds them, as its own seconds or as those of the video, and it is said"""
    try:
        return find_file(film, name, base), 0.0
    except Several as e:
        at = lambda p: float(m[1]) if (m := re.search(r"__(\d+(?:\.\d+)?)$", p.stem)) else 0.0  # noqa: E731
        long = {p: probe(p)[3] for p in e.files[:12]}
        got = [(p, off) for p, n in long.items() for off in dict.fromkeys((0.0, at(p))) if a >= off - .05 and b <= off + n + .05]
        if len(got) != 1:
            raise SystemExit(f"{e}. {'Several of them hold' if got else 'None of them holds'} {a:g}-{b:g}: " + ", ".join(f"{p.stem} has 0-{n:.0f}" + (f" ({at(p):g}-{at(p) + n:.0f} of the video)" if at(p) else "") for p, n in long.items())) from None
        p, off = got[0]
        print(f"{name}: {len(e.files)} files begin like this, {p.name} is taken: only it holds {a:g}-{b:g}" + (f" (seconds of the video, {a - off:g}-{b - off:g} of the file)" if off else ""), flush=True)
        return p, off


def with_dash(argv):
    """a video's id may begin with "-": a space before it, and argparse does not read it as an option (every reader of these words strips them)"""
    return [f" {x}" if re.match(r"-(?=[\w-]*[A-Z0-9_])[\w-]{10}(?:[:@ ]|$)", x) else x for x in argv]


def _json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def source_of(film, path):
    """(page, second of the source where the file begins) or None: from an earlier order, a sources.json / manifest.json near the file, the name (ID__START)
    or a line of mat/*.md that names file and page"""
    film, path = Path(film), Path(path)
    for x in reversed(cuts(film)):
        if x["file"] == path.name and path.parent.name == "assets" and x.get("page"):
            return [x["page"], x["at"]]
    d = path.parent
    for _ in range(3):
        s = _json(d / "sources.json")
        if isinstance(s, dict) and isinstance(s.get(path.name), dict) and s[path.name].get("page"):
            return [s[path.name]["page"], float(s[path.name].get("at") or 0)]
        for x in _walk(_json(d / "manifest.json")):
            said = str(x.get("file") or "").replace("\\", "/")
            if x.get("page") and said.rsplit("/", 1)[-1] == path.name:            # "st_checkout/coverr_1.mp4" is not "st_tower/coverr_1.mp4"
                if path.as_posix().endswith("/" + said) if "/" in said else path.parent == d or _in_shot(d, path, x):
                    return [re.sub(r"&t=\d+s$", "", x["page"]), float(x.get("at") or 0)]
        if d == film or d.parent == d:
            break
        d = d.parent
    m = re.search(r"(?:^|__)([\w-]{11})(?:__(\d+(?:\.\d+)?))?$", path.stem)
    if m and not re.match(r"(clip|coverr|mixkit|page|cut|stock)_", m[1]):
        return [f"https://www.youtube.com/watch?v={m[1]}", float(m[2] or 0)]
    for f in sorted((film / "mat").glob("*.md")) if (film / "mat").is_dir() else []:
        if f.name in ("clips_index.md", "clips_cut.md"):
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if path.name in line and (u := re.search(r"https?://[^\s|)]+", line)):
                t = re.search(re.escape(u[0]) + r"\s*\+\s*([\d.]+)", line)
                return [u[0], float(t[1]) if t else 0.0]
    return None


def _in_shot(d, path, x):
    """manifest.json of `source.py stock`: {shot: {"candidates": [{"file": "mixkit_1.mp4", ...}]}} with the files in d/shot/"""
    m = _json(d / "manifest.json")
    return isinstance(m, dict) and x in list(_walk(m.get(path.parent.name)))


def cuts(film):
    """what was cut in this film so far"""
    try:
        L = (Path(film) / "mat" / "strips" / "data" / "cuts.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in L:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def scene_of(x):
    """the scene of a clip that was cut: said in the order, else read from its name (clip_a05b.mp4 -> a05)"""
    m = re.match(r"(?:clip_|cut_)?([a-z]{1,2}\d{2,3})(?![0-9])", x["file"], re.I)
    return x.get("scene") or (m[1] if m else x["file"].rsplit(".", 1)[0])


def serves(film, but=()):
    """{page or file name of a video: the scenes that show it}, from the last order of every clip that is still there; but: clips left out"""
    a, out = Path(film) / "project" / "assets", {}
    for x in {x["file"]: x for x in cuts(film)}.values():
        if x["file"] not in but and (a / x["file"]).exists():
            for s in x["src"]:
                have = out.setdefault(s["page"] or s["from"], [])
                if scene_of(x) not in have:
                    have.append(scene_of(x))
    return {k: sorted(v) for k, v in out.items()}


SMALL_WORDS = set("a an the of in on at to and or for with from by his her its their this that is are was were it he she they as up one two into out over about then video videos clip hd full "
                  "youtube com www https watch real film man woman people hands new best part how what who all news".split())


def _words(s):
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]{3,}", s.lower())} - SMALL_WORDS


def others(film, page, what, used, n=3):
    """downloads on disk that show the same thing as this video: [(file, scenes it serves, its title)]. Told by the words of the lists (mat/videos.md: title,
    search, what is really seen) and of the clips cut from it; a word that many downloads share counts little"""
    film, text, name = Path(film), {}, {}
    for d, sub, names in os.walk(film / "clips"):
        sub[:] = [s for s in sub if not s.startswith(".")]
        for f in names:
            m = re.match(r"([\w-]{11})(?:__\d+(?:\.\d+)?)?$", f.rsplit(".", 1)[0]) if f.lower().endswith(VIDEO) else None
            if m:
                name.setdefault(m[1], f)
    title = {}
    for f in sorted((film / "mat").glob("*.md")):
        if f.name != "clips_index.md" and not re.match(r"w\d", f.name):
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                q = line.split(" | ")
                for v in {v for v in re.findall(r"[\w-]{11}", line) if v in name}:
                    text[v] = text.get(v, "") + " " + (q[2] if f.name == "clips_cut.md" and len(q) > 2 else line)
                    if q[0] == v and (k := next((i for i, c in enumerate(q) if c.endswith(" views")), None)) and len(q) > k + 1:
                        title[v] = q[k + 1]
    me = page.rsplit("=", 1)[-1] if page else ""
    W = {v: _words(re.sub(re.escape(v), " ", s)) for v, s in text.items()}
    many = {}
    for w in W.values():
        for x in w:
            many[x] = many.get(x, 0) + 1
    want = {x: 1 / many.get(x, 1) for x in _words(what)}
    mine = {x: .4 / many[x] for x in W.get(me, ())}
    score = {v: sum(want.get(x, 0) + mine.get(x, 0) for x in w) for v, w in W.items() if v != me}
    top = max(score.values(), default=0)
    good = [v for v in score if score[v] > max(.15, top * .4)]
    good.sort(key=lambda v: (len(used.get(f"https://www.youtube.com/watch?v={v}", [])), -score[v]))
    return [(name[v], used.get(f"https://www.youtube.com/watch?v={v}", []), title.get(v, "")) for v in good[:n]]


def _sec(t):
    return sum(float(v) * 60 ** k for k, v in enumerate(reversed(t.split(":"))))


def parse(text):
    """one order -> {"scene", "name", "what", "parts": [{"file", "a", "b", "box", "slow", "eq", "bars"}]}"""
    m = re.match(r"^\s*(?:([\w-]+)\s+)?([\w.-]+?)(?:\.mp4)?\s*=\s*(.+)$", text, re.I | re.S)
    if not m:
        raise SystemExit(f"cut: not understood: {text!r}. Write \"SCENE clip_name = FILE START-END [crop] : what is seen\". SCENE may be left out; it is ONE word, the id of the plan (a09) or of your list of wishes (pull)")
    body, what = m[3], ""
    if w := re.search(r"\s:\s*(.+)$", body, re.S):
        body, what = body[: w.start()], " ".join(w[1].split())
    parts = []
    for p in re.split(r"\s\+\s", body):
        q = re.match(r"^\s*(\"[^\"]+\"|.+?)\s+([\d.:]+)\s*-\s*([\d.:]+)\s*(.*)$", p, re.S)
        if not q:
            raise SystemExit(f"cut: no FILE START-END in {p.strip()!r} (order {m[2]})")
        d = {"file": q[1].strip('"'), "a": _sec(q[2]), "b": _sec(q[3]), "box": None, "slow": 1.0, "eq": "", "bars": True, "blur": None, "smooth": False}
        if d["b"] - d["a"] < .1:
            raise SystemExit(f"cut: {m[2]}: {q[2]}-{q[3]} is no stretch of time")
        for w in q[4].split():
            w = re.sub(r"^crop=", "", w)
            n = re.findall(r"[\d.]+", w)
            if w.startswith("slow="):
                d["slow"] = float(w[5:])
            elif w.startswith("eq="):
                d["eq"] = w
            elif w == "smooth":
                d["smooth"] = True
            elif w == "blur":
                d["blur"] = True
            elif re.fullmatch(r"blur=[\d.]+(,[\d.]+){2}", w) and 0 < float(n[2]) <= 1:
                d["blur"] = tuple(float(x) for x in n)
            elif w == "none":
                d["bars"] = False
            elif (m_ := AWAY_RE.fullmatch(w)) and int(m_[2] or 12) <= 40:
                off = int(m_[2]) / 100 if m_[2] else 1 - KEEP
                d["box"] = (*(round(x * off, 4) for x in AWAY[m_[1]]), round(1 - off, 4))
            elif re.fullmatch(r"[\d.]+(,[\d.]+){2}", w) and 0 < float(n[2]) <= 1:
                d["box"] = tuple(float(x) for x in n)
            else:
                raise SystemExit(f"cut: {m[2]}: {w!r} not understood. Crop: LEFT,TOP,WIDTH as shares (0,.02,.88) or -tl -tr -bl -br -top -bottom -left -right (a larger logo: -bl20, 20 % goes), or none; blur; slow=1.5; smooth; eq=gamma=1.4")
        parts.append(d)
    return {"scene": m[1], "name": m[2], "what": what, "parts": parts}


def real_bars(w, h, x, y, cw, ch):
    """is what lies outside this box (left, top, width, height) a pair of black bars? Both equally wide, on one pair of sides, round a shape films have"""
    if w - cw < w * .015 and h - ch < h * .015 or cw < w * .3 or ch < h * .4:
        return False
    even = abs(w - cw - 2 * x) <= w * .014 and abs(h - ch - 2 * y) <= h * .014
    one = w - cw < w * .015 or h - ch < h * .015
    return even and one and any(abs(cw / ch / r - 1) < .025 for r in (9 / 16, 3 / 4, 1, 4 / 3, 1.5, 1.66, 16 / 9, 1.85, 1.9, 2, 2.2, 2.35, 2.4, 2.55, 2.76))


def _bars(path, a, b, w, h):
    """the black bars round this moment as [width, height, x, y] of what stays, or None. A dark scene is no bar: both sides must be black
    to the last point, equally wide, and leave a shape that films have"""
    r = subprocess.run([ff("ffmpeg"), "-nostdin", "-v", "info", "-ss", f"{a:.2f}", "-t", f"{min(b - a, 1.9):.2f}", "-i", str(path), "-an", "-vf", "fps=5,cropdetect=limit=18:round=2:reset=0", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, creationflags=NOWIN)
    got = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    if not got:
        return None
    cw, ch, x, y = (int(v) for v in got[-1])
    return [cw, ch, x, y] if real_bars(w, h, x, y, cw, ch) else None


def _torn(cv2, np, a0, a1, d, most=35):
    """do the two real pictures, each moved half way, disagree somewhere? Somebody rushes past the lens: a picture in between is torn there, and the nearest real one is better (measured: calm takes 0 to 15, torn ones 80 to 200)"""
    h, w = a0.shape
    at = np.dstack(np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)))
    A, B = (cv2.remap(p, at + d * np.float32(k), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for p, k in ((a0, -.5), (a1, .5)))
    return float(np.percentile(cv2.blur(cv2.absdiff(A, B).astype(np.float32), (15, 15)), 99)) > most


def _slow(path, vf, a, b, slow, tmp):
    """a take made slower with real pictures in between (optical flow; ffmpeg's minterpolate needs a minute for one second): a file of 30 pictures a second.
    Brightness and colour are moved apart, as they lie in the file, on one thread: 2.4 s of a take cost 8 s of processor time, with all threads it was 26. Three pictures are made side by side"""
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    fps = min(60.0, max(12.0, probe(path)[2] or 30.0))
    r = subprocess.run([ff("ffmpeg"), "-nostdin", "-v", "error", "-filter_threads", "2", "-ss", f"{a:.3f}", "-t", f"{b - a + 1.5 / fps:.3f}", "-i", str(path), "-an", "-vf", f"{vf},fps={fps:.4f},scale=1920:1080:flags=lanczos",
                        "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], capture_output=True, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    W, H = 1920, 1080
    size, y0, c0 = W * H * 3 // 2, W * H, W * H // 4
    n = len(r.stdout) // size
    if n < 2:
        raise ValueError("too short to make slower")
    raw = np.frombuffer(r.stdout, np.uint8, n * size).reshape(n, size)
    # a source that was brought to its rate by doubling holds every fifth or twenty-fifth picture twice: without the copies the others lie at even distances
    tiny = raw[:, :y0].reshape(n, H, W)[:, ::9, ::9].astype(np.int16)
    step = np.array([9e9, *(float(np.abs(tiny[i] - tiny[i - 1]).mean()) for i in range(1, n))])
    usual = float(np.median(step[1:]))
    one_ = [i for i in range(n) if step[i] >= .25 * usual] if usual > .5 else list(range(n))
    even = (n - 1) / max(1, len(one_) - 1) if n // 40 < n - len(one_) <= n // 3 else 1.0
    if even == 1.0:
        one_ = list(range(n))
    n = len(one_)
    F = lambda i: (raw[one_[i], :y0].reshape(H, W), cv2.merge((raw[one_[i], y0:y0 + c0].reshape(H // 2, W // 2), raw[one_[i], y0 + c0:].reshape(H // 2, W // 2))))  # noqa: E731
    S = lambda f: cv2.resize(f[0], (640, 360), interpolation=cv2.INTER_AREA)  # noqa: E731
    sizes, mine = ((W, H), (W // 2, H // 2)), threading.local()
    here = [np.dstack(np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))) for w, h in sizes]
    go = lambda f, m, by, at: cv2.remap(f, cv2.scaleAdd(m, by, at), None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)  # noqa: E731
    want = {}                                                         # the new pictures that lie between two real ones, by the first of the two
    for j in range(max(1, round((b - a) * slow * 30))):
        t = min(j / 30 / slow * fps / even, n - 1.001)
        want.setdefault(int(t), []).append(t - int(t))

    def between(i):
        if not hasattr(mine, "dis"):
            mine.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)      # a third of the time of MEDIUM; to the real picture in between 0.85 of 255 apart, not 0.79 (a plain mix: 1.59)
        f0, f1, flow, torn, out = F(i), F(i + 1), None, False, []
        for q in want[i]:
            if flow is None and not (q < .06 or q > .94):
                a0, a1 = S(f0), S(f1)
                d = mine.dis.calc(a0, a1, None)
                torn = _torn(cv2, np, a0, a1, d)
            if q < .06 or q > .94 or torn:
                y, c = f0 if q < .5 else f1
            else:
                if flow is None:
                    flow = [cv2.resize(d, s, interpolation=cv2.INTER_LINEAR) * np.float32(s[0] / 640) for s in sizes]
                y, c = (cv2.addWeighted(go(one, m, -q, at), 1 - q, go(two, m, 1 - q, at), q, 0) for one, two, m, at in zip(f0, f1, flow, here))
            out.append(y.tobytes() + c[..., 0].tobytes() + c[..., 1].tobytes())
        return out
    enc = subprocess.Popen([ff("ffmpeg"), "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "1920x1080", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10",
                            "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    try:
        with ThreadPoolExecutor(3) as pool:                           # three at once, written in order; six wait at most: each new picture is 3 MB
            line = []
            for i in sorted(want):
                line.append(pool.submit(between, i))
                if len(line) >= 6:
                    enc.stdin.write(b"".join(line.pop(0).result()))
            for x in line:
                enc.stdin.write(b"".join(x.result()))
        enc.stdin.close()
    except OSError:                                                  # the encoder gave up
        pass
    if enc.wait() == 0:
        return
    raise ValueError("the slower take could not be written")


def _slow_apart(*job):
    """_slow in a program of its own: in the server its pictures held up every strip and every short cut (one Python does one thing at a time)"""
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_slow", json.dumps([str(x) if isinstance(x, Path) else x for x in job])], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, creationflags=NOWIN, timeout=900)
    if r.returncode:
        raise ValueError((r.stderr.strip().splitlines() or ["the slower take could not be made"])[-1][-300:])


def _may_have_bars(told, a, b):
    """what the picture of the file already says about black bars at this moment; without one: look"""
    if not told or "barred" not in told or told.get("sampled"):
        return True
    return bool(told.get("bars")) or any(x < b and y > a for x, y in told["barred"])


def _blur(w, h, x, y, cw, ch, pick):
    """a chain of filters: the whole picture (without its black bars), or the square `pick` of it, 1080 high in the middle of its own soft, darker picture"""
    if pick is not True:
        s = min(pick[2] * cw, ch, w - x)
        x, y, cw, ch = x + min(pick[0] * cw, cw - s), y + min(pick[1] * ch, ch - s), s, s
    k = min(1920 / cw, 1080 / ch)
    fw, fh = round(cw * k / 2) * 2, round(ch * k / 2) * 2
    return (f"crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(x)}:{int(y)},setsar=1,split[a][b];"
            "[a]scale=160:90:force_original_aspect_ratio=increase:flags=area,crop=160:90,gblur=sigma=5,scale=1920:1080:flags=bicubic,eq=brightness=-0.12:saturation=1.1[back];"
            f"[b]scale={fw}:{fh}:flags=lanczos[front];[back][front]overlay={(1920 - fw) // 2}:{(1080 - fh) // 2}")


class Replaced(Exception):
    """a newer order for the same clip is there"""


def cut(film, o, out, told=lambda p: None, ready=lambda tmp, x, small: None, old=lambda: False):
    """one order -> (the entry for the list, its small pictures); told(path) = what clip_index.py has written about a file. ready(...) is called when the
    clip is whole and not yet in its place: its picture is made there, so that nobody measures it a second time. old() = a newer order has replaced this one"""
    inputs, graph, src, warn, parts = [], [], [], [], []
    for k, p in enumerate(o["parts"]):
        f = p["path"]
        c = told(f)
        if c and c.get("stands") and not p["box"]:
            warn.append(f"LOGO OR CAPTION {' '.join(c['stands'])} in {f.name}: is it in this moment?")
        w, h, dur = (c["w"], c["h"], c["len"]) if c and c.get("len") else [probe(f)[i] for i in (0, 1, 3)]
        if p["a"] >= dur - .1:
            raise ValueError(f"{f.name} is {dur:.1f} s long, {p['a']:g} is behind its end")
        if p["b"] > dur + .05:
            warn.append(f"{f.name} ends at {dur:.1f}")
            p["b"] = dur
        x, y, cw, ch = 0, 0, w, h
        if p["bars"] and _may_have_bars(c, p["a"], p["b"]) and (q := _bars(f, p["a"], p["b"], w, h)):
            cw, ch, x, y = q
            warn.append("black bars cut off")
        whole = (x, y, cw, ch)
        if ch * 16 > cw * 9:                                         # a 16:9 picture out of what is there, in the middle
            nh = cw * 9 / 16
            y, ch = y + (ch - nh) / 2, nh
        else:
            nw = ch * 16 / 9
            x, cw = x + (cw - nw) / 2, nw
        if p["box"]:
            l, t, s = p["box"]
            x, y, cw, ch = x + cw * min(l, 1 - s), y + ch * min(t, 1 - s), cw * s, ch * s
        if cw < 1000 and not p["blur"]:
            warn.append(f"only {cw:.0f} px wide: soft")
        n = p["b"] - p["a"]
        vf = _blur(w, h, *whole, p["blur"]) if p["blur"] else f"crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(x)}:{int(y)}"
        vf = re.sub(r"\[(a|b|back|front)\]", rf"[\g<1>{k}]", vf)
        if p["slow"] > 1.02 or p.get("smooth"):
            part = out.with_name(f".{out.stem}.{os.getpid()}.part{k}.mp4")
            parts.append(part)
            out.parent.mkdir(parents=True, exist_ok=True)
            with SLOW:
                (_slow_apart if SERVED else _slow)(f, vf, p["a"], p["b"], p["slow"], part)
            inputs += ["-i", str(part)]
            vf = "setpts=PTS-STARTPTS"
        else:
            inputs += ["-ss", f"{p['a']:.3f}", "-t", f"{n:.3f}", "-i", str(f)]
            vf += ",setpts=PTS-STARTPTS" + (f",setpts=PTS*{p['slow']:.4f}" if p["slow"] < .98 else "")
        vf += (f",{p['eq']}" if p["eq"] else "") + ",fps=30,scale=1920:1080:flags=lanczos,setsar=1,format=yuv420p"
        graph.append(f"[{k}:v:0]{vf}[v{k}]")
        s = source_of(film, f)
        src.append({"page": s[0] if s else None, "a": round((s[1] if s else 0) + p["a"], 2), "b": round((s[1] if s else 0) + p["b"], 2), "from": f.name})
    n = len(o["parts"])
    graph.append("".join(f"[v{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=0,split[o][s]" if n > 1 else "[v0]split[o][s]")
    graph.append("[s]fps=15:round=up:start_time=0,scale=320:180:flags=area,format=rgb24[small]")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.stem}.{os.getpid()}.mp4")
    try:                                                             # ultrafast at 14 is as good as veryfast at 17 (SSIM .982 and .981), a third to a half of its processor time, quicker to read, twice as big
        if old():
            raise Replaced
        r = subprocess.run([ff("ffmpeg"), "-nostdin", "-v", "error", "-y", "-filter_complex_threads", "2", *inputs, "-filter_complex", ";".join(graph), "-map", "[o]", "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
                            "-g", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp), "-map", "[small]", "-f", "rawvideo", "-"], capture_output=True, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        if r.returncode or not tmp.exists() or tmp.stat().st_size < 1000:
            raise ValueError((r.stderr.decode("utf-8", "replace") or "ffmpeg failed").strip()[-300:])
        if old():
            raise Replaced
        x = {"file": out.name, "len": round(sum((p["b"] - p["a"]) * p["slow"] for p in o["parts"]), 2), "page": src[0]["page"], "at": src[0]["a"], "src": src, "what": o["what"],
             "scene": o["scene"], "warn": list(dict.fromkeys(warn))}
        ready(tmp, x, r.stdout)
        for k in range(30):
            try:
                with NEWER:                                          # nobody can order it again between the question and the move
                    if old():
                        raise Replaced
                    os.replace(tmp, out)
                break
            except PermissionError:                                  # a browser is filming the old one
                if k == 29:
                    raise
                time.sleep(.2)
    finally:
        for f in (tmp, *parts):
            f.unlink(missing_ok=True)
    return x, r.stdout


def record(x, scene="SCENE", what="WHAT IS SEEN"):
    """the lines for the record of a scene, one per source moment"""
    return [f"- {x['scene'] or scene}: real | {s['page'] or 'SOURCE OF ' + s['from'] + '?'} | {x['what'] or what}, {s['a']:g}-{s['b']:g} s" for s in x["src"]]


def _append(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:       # one write per call: lines of two writers never mix
        f.write("".join(x + "\n" for x in lines))


CLAIMS, CLAIM = {}, threading.Lock()      # what is being cut at this moment, by all writers: {film: {number: [(video, from, to, clip, scene)]}}


def left_behind(film):
    """files without a byte, videos of some bytes (or the working files of a clip) that no program has touched for a minute: their maker was stopped. They are removed, and said:
    a scene that uses one would wait for ever ("is being written")"""
    gone, a = [], Path(film) / "project" / "assets"
    try:
        there = list(os.scandir(a))
    except OSError:
        return gone
    for e in there:
        work = re.match(r"\..+\.\d+(\.part\d+)?\.mp4$", e.name)
        if e.name.lower().endswith((*VIDEO, ".jpg", ".png")):
            try:
                st = os.stat(e.path)                                  # not the size of the folder's list: Windows brings that up to date late
                if (st.st_size < (1000 if e.name.lower().endswith(VIDEO) else 1) or work) and time.time() - st.st_mtime > (600 if work and st.st_size else 60):
                    os.unlink(e.path)
                    gone += [] if work else [e.name]
            except OSError:                                          # somebody holds it: it is at work
                pass
    return gone


def same_seconds(film, todo, also=None):
    """the seconds of these orders that another scene shows already, or that somebody else orders at this moment: one loud line each. also: a dictionary that gets
    {(clip, scene, video): the other scenes with other seconds of the same video}"""
    a, mine, out = Path(film) / "project" / "assets", {f"{o['name']}.mp4" for o in todo}, []
    have = [(s["page"] or s["from"], s["a"], s["b"], x["file"], scene_of(x)) for x in {x["file"]: x for x in cuts(film)}.values() if x["file"] not in mine and (a / x["file"]).exists() for s in x["src"]]
    with CLAIM:
        have += [c for L in CLAIMS.get(str(film), {}).values() for c in L if c[3] not in mine]
    new = []
    for o in todo:
        me = o["scene"] or scene_of({"file": o["name"] + ".mp4"})
        for p in o["parts"]:
            s = source_of(film, p["path"])
            key, at = (s[0], s[1]) if s else (p["path"].name, 0)
            c = (key, round(at + p["a"], 2), round(at + p["b"], 2), o["name"] + ".mp4", me)
            for h in dict.fromkeys(have + new):
                if h[0] == key and h[4] != me:
                    if min(h[2], c[2]) - max(h[1], c[1]) > .2:
                        out.append((c, h))
                    elif also is not None:
                        also.setdefault((c[3], me, key), {})[h[4]] = 1
            new.append(c)
    return new, out


def taken(film, todo, new):
    """a name is not written over in silence. o["taken"]: it holds another moment, cut or being cut for another scene or for nobody in particular: not cut without --again.
    o["was"]: the clip of the same scene, or the same moment: cut again, and it is said what was there"""
    a, busy = Path(film) / "project" / "assets", {}
    had = {x["file"]: [(s["page"] or s["from"], s["a"], s["b"], x["file"], scene_of(x)) for s in x["src"]] for x in cuts(film) if (a / x["file"]).exists()}
    with CLAIM:
        for c in (c for L in CLAIMS.get(str(film), {}).values() for c in L):
            busy.setdefault(c[3], []).append(c)
    had.update(busy)
    for o in todo:
        me, old = [c for c in new if c[3] == f"{o['name']}.mp4"], had.get(f"{o['name']}.mp4")
        if not old or [c[:3] for c in me] == [c[:3] for c in old]:
            continue
        said = " + ".join(f"{h[0].rsplit('=', 1)[-1]} {h[1]:g}-{h[2]:g}" for h in old) + (f" (scene {old[0][4]})" if old[0][4] != o["name"] else "")
        mine = me[0][4] == old[0][4] != o["name"] or any(c[0] == h[0] and min(c[2], h[2]) - max(c[1], h[1]) > .2 for c in me for h in old)
        o["was" if mine else "taken"] = said


def prepare(film, orders, rec=None, jobs=4, force=False, base=None):
    """everything is understood, and what is wrong with it is said, before anything is cut"""
    film = Path(film if base is None else Path(base) / film).resolve()
    if not film.is_dir():
        raise SystemExit(f"cut: no such folder: {film}")
    todo = [parse(o) for o in orders if o.strip() and not o.lstrip().startswith("#")]
    if not todo:
        raise SystemExit("cut: no order")
    for n in left_behind(film):
        print(f"EMPTY FILE REMOVED: project/assets/{n}. Its maker was stopped: make it again")
    for o in todo:
        for p in o["parts"]:
            p["path"], off = find_part(film, p["file"], p["a"], p["b"], base)
            p["a"], p["b"] = p["a"] - off, p["b"] - off
    also = {}
    new, twice = same_seconds(film, todo, also)
    taken(film, todo, new)
    lost = set() if force else {f"{o['name']}.mp4" for o in todo if "taken" in o}
    for c, h in twice:
        print(f"SAME SECONDS: {c[3]} ({c[4]}) shows {c[0].rsplit('=', 1)[-1]} {c[1]:g}-{c[2]:g}, {h[3]} (scene {h[4]}) shows {h[1]:g}-{h[2]:g} of it. The viewer sees the same picture twice: take other seconds or another video", flush=True)
    for (clip, scene, video), others_ in also.items():
        print(f"SAME VIDEO: {clip} ({scene}) comes from {video.rsplit('=', 1)[-1]}, which {' '.join(sorted(others_)[:8])} show{'s' if len(others_) == 1 else ''} or order{'s' if len(others_) == 1 else ''} too. "
              "Fine with another moment and another framing, else take another download", flush=True)
    k = object()
    with CLAIM:
        CLAIMS.setdefault(str(film), {})[k] = [c for c in new if c[3] not in lost]
    with NEWER:                                                      # from now on an older order for one of these clips is of no use
        NEWEST.update({(str(film), o["name"].lower()): k for o in todo if f"{o['name']}.mp4" not in lost})
    return {"film": film, "todo": todo, "rec": rec, "jobs": jobs, "force": force, "claim": k, "t0": time.time(), "twice": {c[3]: f"{h[3]} (scene {h[4]})" for c, h in twice}}


def run(film, orders, rec=None, jobs=4, force=False):
    return carry_out(prepare(film, orders, rec, jobs, force))


def carry_out(plan):
    try:
        return _carry_out(**plan)
    finally:
        with CLAIM:
            CLAIMS.get(str(plan["film"]), {}).pop(plan["claim"], None)


def parser():
    import argparse
    ap = argparse.ArgumentParser(prog="source_queue.py cut", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("order", nargs="*")
    ap.add_argument("--orders", metavar="FILE", help="orders from a file, one per line (- = from the shell)")
    ap.add_argument("--record", metavar="FILE", help="the record of the writer, for example mat/w1.md")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--again", "--force", dest="force", action="store_true", help="write over a clip that holds another moment, or that no order has made")
    return ap


def first_words(argv, cwd=None, stdin=None):
    a = parser().parse_intermixed_args(argv)
    orders = list(a.order)
    if a.orders:
        orders += (stdin if stdin is not None else sys.stdin.read()).splitlines() if a.orders == "-" else (Path(cwd or ".") / a.orders).read_text(encoding="utf-8-sig").splitlines()
    return prepare(a.film, orders, a.record, a.jobs, a.force, cwd)


def main(argv, cwd=None, stdin=None, plan=None):
    return carry_out(plan or first_words(argv, cwd, stdin))


def _carry_out(film, todo, rec, jobs, force, claim, t0, twice):
    bad, before = 0, {x["file"]: x for x in cuts(film)}
    (film / "mat" / "strips" / "data").mkdir(parents=True, exist_ok=True)
    try:
        import clip_index
        F = clip_index.Film(film)
    except Exception as e:  # noqa: BLE001                           # no numpy or Pillow: the clips are cut all the same
        F = None
        print(f"cut: no pictures, {e}", file=sys.stderr)

    def ready(p, tmp, x, small):
        """its picture and its line, before the clip is in its place: the background job then finds it done"""
        import numpy as np
        px = np.frombuffer(small, np.uint8)
        px = px[: px.size // 172800 * 172800].reshape(-1, 180, 320, 3)
        if len(px):
            F.make(p, tmp.stat(), (list(px), x["len"]), [x["page"], x["at"]] if x["page"] else None)

    def one(o):
        out = film / "project" / "assets" / f"{o['name']}.mp4"

        def quiet(*q):
            try:
                ready(out, *q)
            except Exception as e:  # noqa: BLE001  (the clip is what counts)
                print(f"cut: no picture of {out.name} ({type(e).__name__}: {e})", file=sys.stderr)
        try:
            if any(p["path"] == out.resolve() for p in o["parts"]):
                raise ValueError("a clip cannot be cut out of itself: give it another name")
            if "taken" in o and not force:
                raise ValueError(f"the name is taken: it holds {o['taken']}{time.strftime(', cut at %H:%M', time.localtime(out.stat().st_mtime)) if out.exists() else ', being cut'}. Another name, or --again to replace it on purpose")
            if out.exists() and out.name not in before and not force:
                raise ValueError(f"{out.name} is there already and was not cut by an order: choose another name, or --again")
            old = lambda: NEWEST.get((str(film), o["name"].lower())) is not claim
            return cut(film, o, out, F.known, quiet, old)[0] if F else cut(film, o, out, old=old)[0]
        except Replaced:
            return {"file": out.name, "replaced": True}
        except (ValueError, OSError, SystemExit) as e:
            return {"file": out.name, "error": str(e)}
    used = serves(film, {f"{o['name']}.mp4" for o in todo if force or "taken" not in o})          # said before the work begins, and again in the line of the clip
    if LINE:
        done = LINE.map(one, todo, "clips", big=lambda o: any(p["slow"] > 1.02 or p.get("smooth") for p in o["parts"]))
    else:
        with ThreadPoolExecutor(max(1, min(jobs, len(todo)))) as pool:
            done = list(pool.map(one, todo))
    for x in (x for x in done if "replaced" in x):
        print(f"REPLACED {x['file']}: a newer order for this clip is there, this one was thrown away")
    done = [x for x in done if "replaced" not in x]
    good = [x for x in done if "error" not in x]
    again = {}
    was = {f"{o['name']}.mp4": o.get("was") or o.get("taken") for o in todo}
    for x in good:                                                   # a moment belongs to one scene of the film, a video to as few as can be
        x["warn"] += [f"INSTEAD OF {was[x['file']]}"] if was[x["file"]] else []
        for y in before.values():
            if y["file"] != x["file"] and any(a["page"] and a["page"] == b["page"] and min(a["b"], b["b"]) - max(a["a"], b["a"]) > .5 for a in x["src"] for b in y["src"]):
                x["warn"].append(f"THE SAME MOMENT is in {y['file']}")
        for s in x["src"]:
            key = s["page"] or s["from"]
            got = sorted({*used.get(key, []), *(scene_of(y) for y in good if any((q["page"] or q["from"]) == key for q in y["src"]))} - {scene_of(x)})
            if got:
                x["warn"].append(f"THIS VIDEO ALREADY SERVES {' '.join(got[:8])}" + (f" and {len(got) - 8} more" if len(got) > 8 else ""))
                again.setdefault(key, []).append(x)
        x["warn"] = list(dict.fromkeys(x["warn"]))
    if good:
        _append(film / "mat" / "strips" / "data" / "cuts.jsonl", [json.dumps(x, ensure_ascii=False) for x in good])
        _append(film / "mat" / "clips_cut.md", [f"- {x['file']} | {x['len']:.1f} s | {x['what'] or '?'} | " + " + ".join(f"{s['page'] or s['from']} {s['a']:g}-{s['b']:g}" for s in x["src"])
                                                + (f" | {x['scene']}" if x["scene"] else "") + (f" | SAME SECONDS AS {twice[x['file']]}" if x["file"] in twice else "") + "".join(f" | {w}" for w in x["warn"] if w.startswith("THIS VIDEO")) for x in good])
    pic = None
    try:
        rows = []
        for x in good if F else ():
            c = F.read(film / "project" / "assets" / x["file"]) or {}
            x["cuts"] = c.get("cuts") or []
            if (F.out / "data" / f"{x['file'][:-4]}.row.jpg").exists():
                rows.append(F.out / "data" / f"{x['file'][:-4]}.row.jpg")
        if rows:
            from PIL import Image
            ims = [Image.open(r).convert("RGB") for r in rows]
            pic, at = [], time.strftime("%H%M%S")
            for k in range(0, len(ims), PAGE):                       # 49 clips on one picture were 7350 high: nobody could read it
                page = ims[k:k + PAGE]
                s, y = Image.new("RGB", (max(i.width for i in page), sum(i.height for i in page))), 0
                for i in page:
                    s.paste(i, (0, y))
                    y += i.height
                pic.append(F.out / f"order_{at}_{good[0]['file'][:-4]}{f'_{k // PAGE + 1}' if k else ''}.jpg")
                s.save(pic[-1], quality=88)
        if F:
            F.write_later() if SERVED else F.write()
    except Exception as e:  # noqa: BLE001  (the clips are there; only their picture is missing)
        print(f"cut: no picture ({type(e).__name__}: {e})", file=sys.stderr)
    lines, loose = [], 0
    for x in done:
        if "error" in x:
            bad += 1
            print(f"NOT CUT {x['file']}: {x['error']}")
            continue
        joins, at = [], 0.0
        for o in todo:
            if o["name"] + ".mp4" == x["file"]:
                for p in o["parts"][:-1]:
                    at += (p["b"] - p["a"]) * p["slow"]
                    joins.append(at)
        inside = [c for c in x.get("cuts", []) if not any(abs(c - j) < .15 for j in joins)]
        same = [w.rsplit(" ", 1)[-1] for w in x["warn"] if w.startswith("THE SAME MOMENT")]
        say = ([f"A CUT INSIDE at {', '.join(f'{c:g}' for c in inside[:4])}{' ...' if len(inside) > 4 else ''}"] if inside else []) + [w for w in x["warn"] if not w.startswith("THE SAME MOMENT")]
        say += [f"THE SAME MOMENT is in {', '.join(same[:3])}{' ...' if len(same) > 3 else ''}"] if same else []
        print(f"{x['file']}  {x['len']:.2f} s" + "".join(f" | {w}" for w in say))
        if rec and x["scene"] and x["what"]:
            lines += record(x)
        else:
            loose += 1
    for key, xs in list(again.items())[:4]:
        try:
            got = others(film, xs[0]["page"], " ".join(x["what"] for x in xs), used)
        except OSError:
            got = []
        if got:
            print(f"  instead of {key.rsplit('=', 1)[-1]}, on disk: " + "; ".join(f"{f} ({'serves ' + ' '.join(s[:5]) if s else 'free'}{', ' + t[:44] if t else ''})" for f, s, t in got))
    if lines:
        r = Path(rec) if Path(rec).is_absolute() else film / rec
        have = r.read_text(encoding="utf-8").splitlines() if r.exists() else []
        _append(r, [x for x in lines if x not in have])
        print(f"{len(lines)} record lines in {rec}")
    if loose:
        print("source and seconds of each: mat/clips_cut.md (the record lines by themselves: --record mat/wN.md, with SCENE before the name and : what is seen)")
    print(f"{len(good)} of {len(done)} cut in {time.time() - t0:.1f} s" + (f". Look at: {', '.join(map(str, pic))}" if pic else ""))
    return 2 if bad else 0


if __name__ == "__main__" and sys.argv[1:2] == ["_slow"]:
    import priority
    priority.apply()
    _slow(*json.loads(sys.argv[2]))
