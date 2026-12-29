#!/usr/bin/env python3
"""
Real demo material that is ready before the first builder starts: clips, photos, cut-outs, pages, posts, quotes, numbers, a map, logos.

    python analyze.py pack material get [--bg] [--into KIT/pack]     fetch what is missing (once per computer), then index it
    python analyze.py pack material status                           what is there, what is still coming, what a host refused
    python analyze.py pack material into KIT/pack                    put the set into a kit: KIT/pack/material/ + MATERIAL.md + sheets
    python analyze.py pack material check                            read every file again: checksum, size, the picture itself

The list is assets/material_set.json: addresses and facts, no picture is shipped. Every piece in it was looked at before it went in.
The files go to a store of the user (~/.cache/video-style-replicator/material/<set>, or --store DIR). The first computer fetches it
once; the next kit takes nothing from the network: `into` makes hard links, so it costs no disk either (a copy on another drive).

--bg      returns at once and works in the background (log: <store>/get.log). Start it in the first minute of a kit, look with `status`.
--only    clip,photo,... or ids: fetch these alone. --no-cutouts: leave the cut-outs (they need rembg and its model).

Gentle: one request at a time per host and one a second, a plain User-Agent. Commons and the pages go through source_queue.py, which
paces every program of this computer together. A host that refuses is left alone for this run and named; each piece then tries its
second address (`also`). Stopped half way? The same command goes on where it was.
A file that is not the one that was checked by eye (other checksum AND another picture) is refused, never put in the index.
MATERIAL.md is written again as pieces arrive: pick by eye from the sheets, take the file named there."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import priority  # noqa: E402

LIST = HERE.parents[1] / "assets" / "material_set.json"
UA = "material-set/1.0 (video research tool; one request at a time)"
NASA = "https://images-assets.nasa.gov"
KINDS = [("clip", "Clips"), ("photo", "Photos"), ("cutout", "Cut-outs"), ("page", "Pages"), ("paper", "Papers and documents"),
         ("map", "Maps"), ("logo", "Logos and emblems"), ("icon", "Icons")]
FACTS = [("quote", "Quotes"), ("post", "Posts"), ("numbers", "Numbers")]
NEAR = 10                                       # of 64: two files of the same picture differ by less
REFUSES = (401, 403, 407, 429, 451, 503)


def store_of(a=None):
    d = getattr(a, "store", None) or os.environ.get("VSR_MATERIAL")
    return Path(d) if d else priority.POWER_FILE.parent / "material" / load()["set"]


def load():
    return json.loads(LIST.read_text(encoding="utf-8"))


def name_of(p):
    return f"{p['kind']}/{p['id']}{p['ext']}"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def look(path):
    """64 bits of what the picture shows (a clip: its middle frame): the same picture in another file gives nearly the same bits"""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    if Path(path).suffix == ".mp4":
        path = still(path)
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (128, 128, 128, 255)), im)
    px = list(im.convert("L").resize((9, 8), Image.BILINEAR).tobytes())
    return f"{sum((px[r * 9 + c] < px[r * 9 + c + 1]) << (r * 8 + c) for r in range(8) for c in range(8)):016x}"


def apart(a, b):
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def still(clip):
    """the middle frame of a clip, kept beside it for the sheet"""
    clip = Path(clip)
    out = clip.parent.parent / "_stills" / (clip.stem + ".jpg")
    if not out.exists() or out.stat().st_mtime < clip.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{seconds(clip) / 2:.2f}", "-i", str(clip), "-frames:v", "1", "-q:v", "3", str(out)], check=True)
    return out


def seconds(clip):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def size_of(path):
    if Path(path).suffix == ".mp4":
        path = still(path)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(path) as im:
        return list(im.size)


class Refused(Exception):
    pass


class Fetch:
    def __init__(self, store, pieces, say):
        self.d, self.pieces, self.say = store, pieces, say
        self.state = {}
        f = store / "state.json"
        if f.exists():
            try:
                self.state = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                pass
        self.lock, self.last, self.shut, self.asked = threading.RLock(), {}, {}, 0
        self.pool, self.work = ThreadPoolExecutor(max(1, priority.jobs(3))), []

    # -- what is known
    def file(self, p):
        return self.d / name_of(p)

    def ready(self, p):
        f, s = self.file(p), self.state.get(p["id"]) or {}
        return f.exists() and s.get("bytes") == f.stat().st_size and s.get("recipe") == recipe(p)

    def note(self, p, **kw):
        with self.lock:
            if kw.get("ok"):
                f = self.file(p)
                kw.update(bytes=f.stat().st_size, sha256=sha(f), look=look(f), px=size_of(f), recipe=recipe(p))
            self.state[p["id"]] = {"t": round(time.time()), **kw}
            tmp = self.d / "state.tmp"
            tmp.write_text(json.dumps(self.state, indent=0), encoding="utf-8")
            os.replace(tmp, self.d / "state.json")
        self.say(("ready    " if kw.get("ok") else "MISSING  ") + name_of(p) + ("" if kw.get("ok") else f"  {kw.get('why')}"))

    # -- the network
    def turn(self, host):
        """one a second for this host; a host that refused is not asked again in this run"""
        if host in self.shut:
            raise Refused(f"{host} refuses ({self.shut[host]})")
        time.sleep(max(0.0, self.last.get(host, 0) + 1.0 - time.time()))
        self.last[host] = time.time()
        self.asked += 1

    def direct(self, url, out):
        host = urllib.parse.urlparse(url).hostname
        self.turn(host)
        part = Path(str(out) + ".part")
        have = part.stat().st_size if part.exists() else 0
        q = urllib.request.Request(url, headers={"User-Agent": UA, **({"Range": f"bytes={have}-"} if have else {})})
        try:
            with urllib.request.urlopen(q, timeout=60) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
        except urllib.error.HTTPError as e:
            if e.code == 416:                                  # the part on disk was already whole or is not of this file
                part.unlink()
            if e.code in REFUSES and not (e.code == 403 and host == urllib.parse.urlparse(NASA).hostname):
                self.shut[host] = f"HTTP {e.code}"             # the NASA store says 403 for a file it does not have
            raise RuntimeError(f"HTTP {e.code} from {host}") from None
        os.replace(part, out)

    def queue(self, req):
        import source_queue as sq
        if not getattr(self, "q_up", False):
            sq.ensure_server()
            self.q_up = True
        self.asked += 1
        r = sq.call(req, deadline=time.time() + 150)
        if not r.get("ok"):
            raise RuntimeError(str(r.get("error") or r)[:160])
        return r["result"]

    def commons_urls(self):
        """one question for all Commons files instead of one each"""
        want = [s[8:] for p in self.pieces if not self.ready(p) for s in p.get("from", [])[:1] if s.startswith("commons:")]
        out = {}
        for k in range(0, len(want), 40):
            try:
                out.update(self.queue({"kind": "info", "titles": ["File:" + t for t in want[k:k + 40]], "width": 1920}))
            except RuntimeError as e:
                self.say(f"Commons did not answer: {e}")
        self.commons = {t[5:].replace("_", " "): i for t, i in out.items() if i}

    def from_commons(self, title, out):
        i = getattr(self, "commons", {}).get(title) or next(iter(self.queue({"kind": "info", "titles": ["File:" + title], "width": 1920}).values()), None)
        if not i or not i.get("url"):
            raise RuntimeError("not on Commons any more")
        big = (i.get("w") or 0) > 1920 or not str(i.get("mime")).startswith(("image/jpeg", "image/png"))
        shutil.copyfile(self.queue({"kind": "fetch", "url": i["thumb"] if big and i.get("thumb") else i["url"], "max_mb": 60})["path"], out)

    def from_nasa(self, nid, out):
        why = ""
        for v in ("large", "orig", "medium"):
            try:
                return self.direct(f"{NASA}/image/{urllib.parse.quote(nid)}/{urllib.parse.quote(nid)}~{v}.jpg", out)
            except RuntimeError as e:
                why = str(e)
        raise RuntimeError(why)

    def clip(self, src, p, out):
        """only the seconds of the clip are read from the long film, over HTTP ranges, as they are; encoded beside the next download"""
        self.turn(urllib.parse.urlparse(src).hostname)
        raw = out.with_suffix(".raw.mkv")
        raw.unlink(missing_ok=True)
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-user_agent", UA, "-rw_timeout", "30000000", "-copyts", "-ss", str(p["ss"]), "-t", str(p["t"] + 0.6),
                            "-i", src, "-map", "0:v:0", "-c", "copy", str(raw)], capture_output=True, text=True, errors="replace", timeout=150)
        if r.returncode or not raw.exists() or raw.stat().st_size < 50000:
            raw.unlink(missing_ok=True)
            raise RuntimeError((r.stderr.strip().splitlines() or ["nothing came"])[-1][:140])

    def encode(self, p, src):
        """the seconds exactly, the empty border of the film off, H.264 with a key picture twice a second"""
        out = self.file(p)
        raw, part = out.with_suffix(".raw.mkv"), out.with_suffix(".part.mp4")
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=start_time", "-of", "csv=p=0", str(raw)], capture_output=True, text=True)
            off = max(0.0, p["ss"] - float(r.stdout.strip() or p["ss"]))
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-ss", f"{off:.3f}", "-t", str(p["t"]), "-i", str(raw), "-an", "-vf", p.get("vf", "null") + ",setsar=1",
                                "-c:v", "libx264", "-preset", "superfast", "-crf", "19", "-maxrate", "16M", "-bufsize", "24M", "-g", "15", "-pix_fmt", "yuv420p", "-threads", "2",
                                "-movflags", "+faststart", str(part)], capture_output=True, text=True, errors="replace", timeout=240)
            if r.returncode or seconds(part) < p["t"] - 0.3:
                raise RuntimeError((r.stderr.strip().splitlines() or ["the clip is too short"])[-1][:140])
            os.replace(part, out)
            if p.get("look") and apart(look(out), p["look"]) > NEAR:
                out.unlink()
                raise RuntimeError("another picture than the one that was checked by eye")
            self.note(p, ok=True, src=src)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
            self.note(p, ok=False, why=f"{src[:70]}: {e}")
        finally:
            raw.unlink(missing_ok=True)
            part.unlink(missing_ok=True)

    def page(self, p, out):
        import source_queue as sq
        base = str(out)[:-len(p["ext"])]
        r = self.queue({"kind": "capture", "url": p["page"], "live_first": True, "full": True, "width": 1280, "scale": 2, "top": 0, "budget": 45, "find": p.get("find") or []})
        tmp = base + "_cap"
        info = sq.save_capture({"ok": True, "result": r}, tmp)["result"]
        if host_word(info.get("used_url") or "") != host_word(p["page"]):
            raise RuntimeError(f"got another page: {info.get('used_url')}")
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        im = Image.open(tmp + "_full.png").convert("RGB")
        im = im.crop((0, 0, round(im.width * (p.get("crop") or [0, 0, 1, 1])[2]), min(im.height, p.get("high", 6000))))
        im.save(out, quality=93, subsampling=0)
        boxes = json.loads(Path(tmp + ".json").read_text(encoding="utf-8")).get("boxes") or {}
        Path(base + ".json").write_text(json.dumps({"file": Path(out).name, "page": info.get("used_url"), "boxes_px": {k: v for k, v in boxes.items() if v}}, indent=1, ensure_ascii=False), encoding="utf-8")
        for s in (".png", "_full.png", ".json"):
            Path(tmp + s).unlink(missing_ok=True)

    # -- one piece
    def one(self, p):
        out, why = self.file(p), []
        out.parent.mkdir(parents=True, exist_ok=True)
        srcs = list(p.get("from") or []) + list(p.get("also") or []) if p["kind"] != "page" else [p["page"]]
        for k, s in enumerate(srcs):
            try:
                if p["kind"] == "page":
                    self.page(p, out)
                elif p["kind"] == "clip":
                    self.clip(s, p, out)
                    self.work.append(self.pool.submit(self.encode, p, s))
                    return None
                else:
                    raw = out.with_name(out.stem + ".raw")
                    (self.from_nasa(s[5:], raw) if s.startswith("nasa:") else self.from_commons(s[8:], raw) if s.startswith("commons:") else self.direct(s, raw))
                    finish(raw, out, p, first=k < len(p.get("from") or []))
                if p.get("look") and p["kind"] != "page" and apart(look(out), p["look"]) > NEAR and sha(out) != p.get("sha256"):
                    out.unlink()
                    raise RuntimeError("another picture than the one that was checked by eye")
                return self.note(p, ok=True, src=s)
            except (RuntimeError, Refused, OSError, SystemExit, subprocess.SubprocessError, ValueError) as e:
                why.append(f"{s[:70]}: {str(e)[:120]}")
        self.note(p, ok=False, why=" | ".join(why))

    def run(self, cutouts=True):
        todo = [p for p in self.pieces if not self.ready(p)]
        net = [p for p in todo if p["kind"] != "cutout"]
        lanes = {"nasa": [p for p in net if p["kind"] == "clip" or (p["kind"] != "page" and not p["from"][0].startswith("commons:"))],
                 "commons": [p for p in net if p["kind"] != "page" and p["kind"] != "clip" and p["from"][0].startswith("commons:")],
                 "pages": [p for p in net if p["kind"] == "page"]}
        first = {p["of"] for p in todo if p["kind"] == "cutout"}
        for x in lanes.values():                                        # the photos of the cut-outs first, the clips last
            x.sort(key=lambda p: (p["kind"] == "clip", p["id"] not in first))

        def lane(name):
            if name == "commons" and lanes[name]:
                self.commons_urls()
            for p in lanes[name]:
                self.one(p)
        ts = [threading.Thread(target=lane, args=(n,), daemon=True) for n in lanes]
        cut = threading.Thread(target=self.cut, args=([p for p in todo if p["kind"] == "cutout"], lambda: any(t.is_alive() for t in ts)), daemon=True)
        [t.start() for t in ts]
        if cutouts:
            cut.start()
        while any(t.is_alive() for t in [*ts, *([cut] if cutouts else [])]) or not all(w.done() for w in self.work):
            time.sleep(5)
            index(self.d, self.state, sheets=False)
        return todo

    def cut(self, want, coming):
        """the skill's own cut-out command, one job for all: it takes the photos as they arrive"""
        if not want:
            return
        box, by = self.d / "_cut", {p["id"]: p for p in self.pieces + load()["pieces"]}
        box.mkdir(parents=True, exist_ok=True)
        lst, left, job = box / "list.txt", list(want), None
        lst.write_text("", encoding="utf-8")
        t0 = time.time()
        while left or (job and job.poll() is None):
            for p in list(left):
                src = by[p["of"]]
                if self.ready(src) and p.get("how") in ("disc", "box"):           # a whole planet on black: its circle, no model
                    disc(self.file(src), self.file(p), p["how"] == "disc")
                    self.note(p, ok=True, src=p["of"])
                    left.remove(p)
                elif self.ready(src):
                    photo = self.file(src)
                    if p.get("crop"):
                        from PIL import Image
                        im, photo = Image.open(photo).convert("RGB"), box / f"{p['id']}_in.jpg"
                        w, h = im.size
                        im.crop([round(v * s) for v, s in zip(p["crop"], (w, h, w, h))]).save(photo, quality=96)
                    with open(lst, "a", encoding="utf-8") as f:
                        f.write(f"{photo} > {p['id']}\n")
                    left.remove(p)
                elif not coming():
                    self.note(p, ok=False, why=f"its photo {p['of']} is missing")
                    left.remove(p)
            if not left:
                with open(lst, "a", encoding="utf-8") as f:
                    f.write("END\n")
            if job is None and lst.stat().st_size > 5:
                job = subprocess.Popen([sys.executable, str(HERE / "cutout.py"), "--batch", str(lst), "--out", str(box / "out"), "--wait", "300", "--max", "2000"],
                                       stdin=subprocess.DEVNULL, stdout=open(box / "log.txt", "w"), stderr=subprocess.STDOUT)
            for p in want:
                f = box / "out" / f"{p['id']}.png"
                if p not in left and f.exists() and time.time() - f.stat().st_mtime > 2 and not self.ready(p) and not (self.state.get(p["id"]) or {}).get("why"):
                    self.take(p, f)
            if job and job.poll() is not None and not left:
                break
            time.sleep(1)
        log = box / "log.txt"
        why = (log.read_text(encoding="utf-8", errors="replace").strip().splitlines() if log.exists() else [])[-1:] or ["no result"]
        for p in want:
            f = box / "out" / f"{p['id']}.png"
            if not self.ready(p):
                self.take(p, f) if f.exists() else self.note(p, ok=False, why=f"cutout: {why[0][:140]}")
        self.say(f"cut-outs: {time.time() - t0:.0f} s")
        shutil.rmtree(box, ignore_errors=True)

    def take(self, p, f):
        from PIL import Image
        im = whole(Image.open(f).convert("RGBA"))
        im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())
        out = self.file(p)
        out.parent.mkdir(parents=True, exist_ok=True)
        im.save(out)
        self.note(p, ok=True, src=p["of"])


def whole(im):
    """loose bits beside the object off (the end of a hose, a piece of the next chair)"""
    import cv2
    import numpy as np
    from PIL import Image
    a = np.array(im)
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 40).astype("uint8"), connectivity=8)
    if n > 2:
        big = st[1:, cv2.CC_STAT_AREA].max()
        off = np.isin(lab, [k for k in range(1, n) if st[k, cv2.CC_STAT_AREA] < big * 0.04])
        a[cv2.dilate(off.astype("uint8"), np.ones((7, 7), "uint8")).astype(bool) & ~np.isin(lab, [k for k in range(1, n) if st[k, cv2.CC_STAT_AREA] >= big * 0.04]), 3] = 0
    return Image.fromarray(a)


def disc(photo, out, limb=True):
    """a planet on black: the circle through its lit limb (a shadow side lies inside it) or, limb=False, in the box of its light; a soft edge"""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw
    im = Image.open(photo).convert("RGB")
    m = (cv2.GaussianBlur(np.array(im.convert("L")), (0, 0), 1.5) > 36).astype("uint8")
    c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    q = cv2.convexHull(c)[:, 0].astype(float)
    for _ in range(12):
        (u, v, w), *_x = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q ** 2).sum(1), rcond=None)
        r = float(np.sqrt(w + u * u + v * v))
        far = np.hypot(q[:, 0] - u, q[:, 1] - v) - r
        if far.min() > -1.5 or len(q) < 40:
            break
        q = q[far > max(-1.0, np.percentile(far, 10))] if (far > -1.0).sum() > 30 else q[far > np.percentile(far, 10)]
    if not limb:
        x, y, w, h = cv2.boundingRect(c)
        u, v, r = x + w / 2, y + h / 2, min(w, h) / 2
    cx, cy, r, k = float(u), float(v), r - 1.5, 4
    a = Image.new("L", (im.width * k, im.height * k), 0)
    ImageDraw.Draw(a).ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=255)
    im.putalpha(a.resize(im.size, Image.LANCZOS))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.crop([round(v) for v in (cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2)]).save(out)


def host_word(url):
    return ".".join((urllib.parse.urlparse(url[url.rfind("http"):]).hostname or "").split(".")[-2:])


def recipe(p):
    """a piece whose window, crop or address changed in the list is made again"""
    return hashlib.sha1(json.dumps([p.get(k) for k in ("from", "ss", "t", "vf", "crop", "of", "how", "high", "find")], sort_keys=True).encode()).hexdigest()[:12]


def finish(raw, out, p, first=True):
    """the border of a scan off, the long side 2400 at most; a transparent picture stays one"""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    try:
        im = ImageOps.exif_transpose(Image.open(raw))
        im.load()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"not a picture: {str(e)[:60]}") from None
    finally:
        if "im" not in locals():
            Path(raw).unlink(missing_ok=True)
    if p.get("crop") and first:                                 # measured on the first source; another scan has other borders
        w, h = im.size
        im = im.crop([round(v * s) for v, s in zip(p["crop"], (w, h, w, h))])
    im.thumbnail((2400, 2400))
    if out.suffix == ".png":
        im.convert("RGBA").save(out)
    else:
        im.convert("RGB").save(out, quality=94, subsampling=0)
    Path(raw).unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------ the index
def sheet(d, kind, items):
    from PIL import Image, ImageDraw, ImageFont
    Image.MAX_IMAGE_PIXELS = None
    out = d / f"sheet_{kind}.jpg"
    if out.exists() and all((d / name_of(p)).stat().st_mtime < out.stat().st_mtime for p, _ in items) and LIST.stat().st_mtime < out.stat().st_mtime:
        return out                                              # nothing new since it was drawn
    cols, w, h = {"clip": (5, 380, 250), "page": (5, 380, 520), "paper": (5, 380, 460)}.get(kind, (6, 316, 280))
    try:
        font = ImageFont.load_default(15)
    except TypeError:
        font = ImageFont.load_default()
    bg = "#2f8f4e" if kind == "cutout" else "#8a8f98" if kind in ("logo", "icon") else "#23262b"
    S = Image.new("RGB", (cols * w, -(-len(items) // cols) * h), "#15171a")
    dr = ImageDraw.Draw(S)
    for k, (p, s) in enumerate(items):
        f = d / name_of(p)
        im = Image.open(still(f) if f.suffix == ".mp4" else f).convert("RGBA")
        if kind == "page" and im.height > 2.2 * im.width:      # the top of a long page
            im = im.crop((0, 0, im.width, int(im.width * 1.3)))
        im.thumbnail((w - 10, h - 34))
        x, y = k % cols * w, k // cols * h
        cell = Image.new("RGBA", (w - 6, h - 30), bg)
        cell.alpha_composite(im, ((w - 6 - im.width) // 2, (h - 30 - im.height) // 2))
        S.paste(cell.convert("RGB"), (x + 3, y + 27))
        dr.text((x + 6, y + 5), f"{p['id']}  {s['px'][0]}x{s['px'][1]}" + (f"  {p['t']} s" if kind == "clip" else ""), fill="#ffd84d", font=font)
    S.save(out, quality=86)
    return out


def together(d):
    """all sheets under each other: one picture to pick from"""
    from PIL import Image
    fs = [d / f"sheet_{k}.jpg" for k, _ in KINDS if (d / f"sheet_{k}.jpg").exists()]
    out = d / "sheet_all.jpg"
    if out.exists() and all(f.stat().st_mtime < out.stat().st_mtime for f in fs):
        return
    ims = [Image.open(f) for f in fs]
    S, y = Image.new("RGB", (max(i.width for i in ims), sum(i.height for i in ims)), "#15171a"), 0
    for i in ims:
        S.paste(i, (0, y))
        y += i.height
    S.save(out, quality=84)


def index(d, state, sheets=True):
    """MATERIAL.md: one line per piece, by kind, with what it shows and where it is from"""
    ls = load()
    got = [(p, state[p["id"]]) for p in ls["pieces"] if (state.get(p["id"]) or {}).get("sha256") and (d / name_of(p)).exists()]
    out = [f"# Material that is ready: {ls['title']}", "", ls["about"], "",
           "Pick by eye from sheet_all.jpg (or the sheet of one kind), then use the file named here (paths start in this folder). Not for the kit's own subject? It still shows an effect with real content.", ""]
    for kind, title in KINDS:
        mine = [(p, s) for p, s in got if p["kind"] == kind]
        if not mine:
            continue
        if sheets:
            sheet(d, kind, mine)
        out += [f"## {title} ({len(mine)}): sheet_{kind}.jpg", ""]
        for p, s in mine:
            extra = f"; {p['t']} s, one take" if kind == "clip" else ""
            if kind == "page" and (d / kind / f"{p['id']}.json").exists():
                words = json.loads((d / kind / f"{p['id']}.json").read_text(encoding="utf-8"))["boxes_px"]
                extra = f"; page/{p['id']}.json has the boxes of " + ", ".join(f'"{w}"' for w in words) if words else ""
            out.append(f"- `{name_of(p)}` {s['px'][0]}x{s['px'][1]}: {p['shows']}{extra}. {p['licence']}, {p['by']}. {p['page']}")
        out.append("")
    if sheets and got:
        together(d)
    for kind, title in FACTS:
        out += [f"## {title}", ""]
        for f in ls["facts"].get(kind, []):
            if kind == "quote":
                out.append(f"- \"{f['text']}\" {f['who']}, {f['when']}. {f['page']}")
            elif kind == "post":
                out.append(f"- {f['name']} (@{f['handle']}), {f['when']}: \"{f['text']}\" {f['page']}")
            else:
                out += [f"- **{f['title']}** ({f['unit']}): " + ", ".join(f"{k} {v}" for k, v in f["rows"]) + f". {f['page']}"]
        out.append("")
    gone = [(p, state[p["id"]]) for p in ls["pieces"] if (state.get(p["id"]) or {}).get("why")]
    if gone:
        out += ["## Not there", ""] + [f"- {name_of(p)}: {s['why']}" for p, s in gone] + [""]
    out += ["## Rules", "", *(f"- {r}" for r in ls["rules"]), ""]
    tmp = d / "MATERIAL.tmp"
    tmp.write_text("\n".join(out), encoding="utf-8", newline="\n")
    os.replace(tmp, d / "MATERIAL.md")
    return got


def put_into(d, state, kit):
    """the set inside a kit: hard links, so no disk and no time"""
    out, n = Path(kit) / "material", 0
    Path(kit).mkdir(parents=True, exist_ok=True)     # asked for in the first minute, before `pack init` makes the kit
    files = [name_of(p) for p in load()["pieces"] if (state.get(p["id"]) or {}).get("sha256")]
    files += [f[:-4] + ".json" for f in files if f.startswith("page/")]
    for f in files + ["MATERIAL.md"] + [x.name for x in d.glob("sheet_*.jpg")]:
        a, b = d / f, out / f
        if not a.exists():
            continue
        b.parent.mkdir(parents=True, exist_ok=True)
        if f in files:
            if b.exists() and b.stat().st_size == a.stat().st_size:
                continue
            b.unlink(missing_ok=True)
            try:
                os.link(a, b)
            except OSError:
                shutil.copyfile(a, b)
            n += 1
        else:
            b.unlink(missing_ok=True)
            shutil.copyfile(a, b)
    print(f"{n} new files in {out}, index: {out / 'MATERIAL.md'}")


def busy(d):
    """the other run on this store, if one is alive (its mark is touched every 5 s)"""
    m = d / "running"
    return m.exists() and time.time() - m.stat().st_mtime < 20


def report(d, state, pieces):
    n = {k: [0, 0] for k, _ in KINDS}
    for p in pieces:
        n[p["kind"]][1] += 1
        n[p["kind"]][0] += bool((state.get(p["id"]) or {}).get("sha256")) and (d / name_of(p)).exists()
    done, all_ = (sum(v[k] for v in n.values()) for k in (0, 1))
    print(f"{done} of {all_} ready: " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in n.items() if b))
    for p in pieces:
        s = state.get(p["id"]) or {}
        if s.get("why"):
            print(f"  MISSING {name_of(p)}: {s['why']}")
    print(f"index: {d / 'MATERIAL.md'}")
    return done == all_


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyze.py pack material", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="status", choices=["get", "status", "into", "check"])
    ap.add_argument("kit", nargs="?", help="with `into`: the folder of the kit's pages")
    ap.add_argument("--into", help="with `get`: put the set into this kit when it is ready"); ap.add_argument("--bg", action="store_true")
    ap.add_argument("--only"); ap.add_argument("--no-cutouts", action="store_true"); ap.add_argument("--store")
    ap.add_argument("--record", action="store_true", help=argparse.SUPPRESS)      # maintainer: write checksums of pieces checked by eye into the list
    a = ap.parse_args(argv)
    ls, d = load(), store_of(a)
    d.mkdir(parents=True, exist_ok=True)
    pieces = ls["pieces"]
    if a.only:
        o = set(a.only.split(","))
        pieces = [p for p in pieces if p["kind"] in o or p["id"] in o]
    f = Fetch(d, pieces, lambda m: print(f"{time.strftime('%H:%M:%S')} {m}", flush=True))
    if a.what == "status":
        report(d, f.state, pieces)
        print("still fetching in the background" if busy(d) else "nothing is running")
        return 0
    if a.what == "check":
        bad = [p for p in pieces if f.ready(p) and sha(f.file(p)) != f.state[p["id"]]["sha256"]]
        for p in bad:
            f.file(p).unlink()
            print(f"  damaged, removed: {name_of(p)} (get fetches it again)")
        report(d, f.state, pieces)
        return 1 if bad else 0
    if a.what == "into":
        if not a.kit:
            sys.exit("material into KIT/pack")
        index(d, f.state)
        put_into(d, f.state, a.kit)
        return 0
    # get
    if a.bg:
        if busy(d):
            print("already fetching in the background: `pack material status`")
            return 0
        if any(not f.ready(p) for p in pieces):
            args = [x for x in (argv if argv is not None else sys.argv[1:]) if x != "--bg"]
            kw = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
            subprocess.Popen([sys.executable, str(Path(__file__).resolve()), *args], stdin=subprocess.DEVNULL, stdout=open(d / "get.log", "a"), stderr=subprocess.STDOUT, **kw)
            print(f"fetching {sum(not f.ready(p) for p in pieces)} pieces in the background: log {d / 'get.log'}, look with `pack material status`")
            return 0
    elif busy(d):
        print("another run fetches this set: waiting for it", flush=True)
        while busy(d):
            time.sleep(3)
        f = Fetch(d, pieces, f.say)
    t0, mark = time.time(), d / "running"
    if any(not f.ready(p) and not (a.no_cutouts and p["kind"] == "cutout") for p in pieces):
        stop = threading.Event()

        def beat():
            while not stop.is_set():
                mark.write_text(str(os.getpid()), encoding="utf-8")
                stop.wait(5)
        threading.Thread(target=beat, daemon=True).start()
        try:
            f.run(cutouts=not a.no_cutouts)
        finally:
            stop.set()
            time.sleep(0.1)
            mark.unlink(missing_ok=True)
        print(f"fetched in {time.time() - t0:.0f} s, {f.asked} requests")
        for h, why in f.shut.items():
            print(f"{h} refuses ({why}): wait an hour, then run the same command, it goes on where it stopped")
    index(d, f.state)
    ok = report(d, f.state, pieces)
    if a.record:
        for p in ls["pieces"]:
            s = f.state.get(p["id"]) or {}
            if s.get("sha256"):
                p.update(look=s["look"], px=s["px"])
                if p["kind"] in ("photo", "map", "paper", "logo", "icon"):
                    p["sha256"] = s["sha256"]
        LIST.write_text(dump(ls), encoding="utf-8", newline="\n")
    if a.into:
        put_into(d, f.state, a.into)
    return 0 if ok else 2


def dump(ls):
    """one line per piece, so that a change of the list reads well"""
    one = lambda v: json.dumps(v, ensure_ascii=False)
    head = "".join(f" {one(k)}: {one(v)},\n" for k, v in ls.items() if k not in ("pieces", "facts"))
    facts = ",\n".join(f"  {one(k)}: [\n   " + ",\n   ".join(one(x) for x in v) + "\n  ]" for k, v in ls["facts"].items())
    return "{\n" + head + ' "pieces": [\n  ' + ",\n  ".join(one(p) for p in ls["pieces"]) + '\n ],\n "facts": {\n' + facts + "\n }\n}\n"


if __name__ == "__main__":
    priority.apply()
    sys.exit(main())
