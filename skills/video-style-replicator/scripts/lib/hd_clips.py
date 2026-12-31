#!/usr/bin/env python3
"""
hd_clips.py - sharp clips (720p or more) of many moments of a channel, in one call. Run it through the front door:

    python analyze.py channel clip --out reap VIDEO_ID@4:12 VIDEO_ID@1:02:03 ... [--dur 8]
    python analyze.py channel clip --out reap --list moments.txt [--from FILE_OR_DIR ...] [--proxies FILE] [--jobs N] [--force]

moments.txt: one VIDEO_ID@M:SS per line (blank lines and # comments are skipped, words after the time are ignored), or
JSON: a list of such strings, a list of {"video", "t", "dur"}, or {"D07": ["VIDEO_ID@4:12", ...]}. style/style.json works too: the
moment of every device and 2 of its examples (3 without a moment).

Each clip is reap/hd/<id>_<whole second>.mp4, picture only, and starts exactly at t - dur/2 (0 when t is nearer to the
start), so the moment is at dur/2 in the clip. VIDEO_ID@4:12.3-4:15.6 is exactly those seconds: <id>_<from>-<to>.mp4. reap/hd/clips.json has one record per clip: file, video, t (asked), start, dur,
source (local / youtube), width, height, check, offset, path (the file it was cut from).

Where the picture comes from, in this order:
  1. a file of that video on disk at 720p or more: those in full/ (`channel start`), the files given to `channel local` and `channel sweep FILE...` (read
     from picks.json and sweep.json), and --from: a file, a folder (that folder only, not the ones inside it), or
     VIDEO_ID=FILE when the name does not hold the video id. A file whose length is not the video's is refused;
  2. a window that `channel fetch` already downloaded, when it holds the whole clip;
  3. YouTube: one lookup per video, and one download for the moments of a video that touch, overlap or are under 5 s
     apart, cut on this machine. One video per connection at a time; several at once only with proxies the user gave, or where
     yt_fast.AT_ONCE says the connection takes many (the Algrow app).
     Pacing, budgets and stops are yt_fast's. A connection that meets a block stops, and its video is not asked again
     from another one.

The wrong-moment check: when the low-resolution sweep holds the moment, small grey frames of the new clip are compared with the
sweep at the same times, and up to 5 s before and after. A clip that fits another time is a MISMATCH: it is cut again
with the difference taken off when the file allows it, and reported either way.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import priority  # noqa: E402

MIN_H = 720
MAX_SIDE = 1920
JOIN_S = 5.0            # moments of one video closer than this share a download (a stream comes in pieces of about 5 s)
SEARCH_S = 5.0          # how far the check looks for the right moment
MAX_JOBS = 6
FPS, GW, GH = 20, 64, 36
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
YT_ID = re.compile(r"[A-Za-z0-9_-]{11}")
SPEC = re.compile(r"\s*(?:[-*]\s+)?([A-Za-z0-9_-]{1,40})[@ ](\d+(?::\d+)*(?:\.\d+)?)(?:-(\d+(?::\d+)*(?:\.\d+)?))?(?:[\s,;|].*)?")


def _j(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def seconds(s):
    """'4:12' / '1:02:03' / '252.5' -> seconds"""
    v = 0.0
    for p in str(s).split(":"):
        v = v * 60 + float(p)
    return v


def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def safe_id(stem):
    """the id `channel local` and `channel sweep FILE` give a file"""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", stem)[:40]


# ---------------------------------------------------------------- what is asked
def of_devices(devices, n=3):
    """up to n moments of every device of a style.json: its own "moment", then spread over its examples (whose "dur" is the device's, not a clip's)"""
    out, none = [], []
    for d in devices:
        ex = [f"{e.get('video')}@{e.get('t')}" if isinstance(e, dict) else str(e) for e in d.get("examples") or []]
        ex = [e for e in ex if "@" in e and SPEC.fullmatch(e)]
        own = [str(d["moment"])] if SPEC.fullmatch(str(d.get("moment") or "")) else []
        k = n - len(own)
        out += own + ex[::-(-len(ex) // k) or 1][:k]
        none += [] if own or ex else [str(d.get("id"))]
    if none:
        print(f"  no example moment in this file for {', '.join(none)}: give theirs in another list")
    return out


def parse(specs, list_file=None, dur=8.0):
    """-> [{"id", "t", "start", "dur", "file"}], one per file name; stops before any work when a line cannot be read"""
    items, bad = list(specs or []), []
    if list_file:
        text = Path(list_file).read_text(encoding="utf-8-sig")
        try:
            data = json.loads(text)
            flat = lambda v: [y for x in v for y in flat(x)] if isinstance(v, list) else \
                ([v] if not isinstance(v, dict) or "t" in v or "time" in v else [y for x in v.values() for y in flat(x)])
            items += of_devices(data["devices"]) if isinstance(data, dict) and isinstance(data.get("devices"), list) else flat(data)
        except ValueError:
            items += [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    out = {}
    for it in items:
        d = dur
        if isinstance(it, dict):
            d = float(it.get("dur") or dur)
            it = f"{it.get('video') or it.get('id')}@{it.get('t', it.get('time'))}"
        m = SPEC.fullmatch(str(it))
        if not m:
            bad.append(str(it).strip()[:60])
            continue
        vid, t = m.group(1), seconds(m.group(2))
        if m.group(3):                                         # exactly these seconds
            end = seconds(m.group(3))
            if end <= t:
                bad.append(str(it).strip()[:60])
                continue
            name = f"{vid}_{t:g}-{end:g}.mp4"
            out.setdefault(name, {"id": vid, "t": round(t, 3), "start": round(t, 3), "dur": round(end - t, 3), "file": name})
            continue
        name = f"{vid}_{int(t)}.mp4"
        out.setdefault(name, {"id": vid, "t": round(t, 3), "start": round(max(0.0, t - d / 2), 3), "dur": d, "file": name})
    if bad:
        raise SystemExit(f"not a moment: {'; '.join(bad[:8])}. Give VIDEO_ID@M:SS (or @seconds), e.g. abcdefghijk@4:12, or a stretch: @4:12-4:15.5")
    return list(out.values())


# ---------------------------------------------------------------- files on disk
_PROBED = {}


def probe(path):
    """{"w", "h", "q", "dur"}: q is the class of the picture (1920x800 counts as 1080p, as on YouTube)"""
    key = str(path)
    if key not in _PROBED:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                            "-of", "json", key], capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
            w, h = int(j["streams"][0]["width"]), int(j["streams"][0]["height"])
            _PROBED[key] = {"w": w, "h": h, "q": max(min(w, h), round(max(w, h) * 9 / 16)), "dur": float(j["format"].get("duration") or 0)}
        except (ValueError, KeyError, IndexError):
            _PROBED[key] = None
    return _PROBED[key]


class Files:
    """the files of each video that the reap, or --from, knows about. Nothing else on the disk is ever looked at."""

    def __init__(self, out, extra=()):
        self.out, self.whole, self.length, self.spans, self.windows, self.notes = out, {}, {}, {}, {}, []
        pj, sw = _j(out / "picks.json") or {}, _j(out / "sweep.json") or {}
        for v in (pj.get("picked") or []) + (pj.get("bench") or []) + (pj.get("by_views") or []):
            if v.get("id"):
                self.length.setdefault(v["id"], v.get("duration") or 0)
                if v.get("source"):
                    self._add(v["id"], v["source"])
        for v in sw.get("videos") or []:
            self.length[v["id"]] = v.get("duration") or self.length.get(v["id"], 0)
            for s in v.get("spans") or []:
                f = self._path(s["file"])
                if f:
                    self.spans.setdefault(v["id"], []).append((f, float(s["start"]), float(s["len"])))
                    if sw.get("source") == "local":
                        self._add(v["id"], f)
        for w in _j(out / "windows.json") or []:
            f = self._path(out / "windows" / w["file"])
            if f:
                self.windows.setdefault(w["id"], []).append((f, float(w["start"])))
        self.extra, self.named = [], {}
        own = [(out / d).resolve() for d in ("windows", "sweep", "hd")]
        for e in extra or ():
            m = None if Path(e).exists() else re.fullmatch(r"([A-Za-z0-9_-]{1,40})=(.+)", str(e))
            p = Path(m.group(2) if m else e)
            if not p.exists() or m and not p.is_file():
                raise SystemExit(f"--from {p}: no such file or folder")
            if m:
                self.named[m.group(1)] = p
            else:
                self.extra += [p] if p.is_file() else sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_EXT)
        self.extra += [f for f in sorted((out / "full").glob("*.mp4")) if not f.name.endswith(".part.mp4")]      # the sharp copies of `channel start`
        self.extra = [f for f in self.extra if f.resolve().parent not in own]      # parts of videos, already known with their times

    def _path(self, p):
        """a path written by an earlier command, which may have been relative to the job folder"""
        p = Path(p)
        return next((q for q in (p, self.out.parent / p, self.out / "sweep" / p.name) if q.is_file()), None)

    def _add(self, vid, f):
        f = self._path(f)
        if f and f not in self.whole.setdefault(vid, []):
            self.whole[vid].append(f)

    def length_of(self, vid):
        if not self.length.get(vid):
            self.length[vid] = (_j(self.out / "meta" / f"{vid}.json") or {}).get("duration") or 0
        return self.length[vid]

    def known(self, vid):
        return vid in self.length or vid in self.whole or vid in self.windows or any(safe_id(f.stem) == vid for f in self.extra) or vid in self.named

    def candidates(self, vid):
        """[(quality, path)] of whole files of this video, best first (1080p before 4K: same clip, faster to read)"""
        fs = list(self.whole.get(vid, []))
        if vid in self.named:
            fs.append(self.named[vid])
        fs += [f for f in self.extra if safe_id(f.stem) == vid or (YT_ID.fullmatch(vid) and vid in f.name)]
        good, want = [], self.length_of(vid)
        for f in dict.fromkeys(f.resolve() for f in fs):
            p = probe(f)
            if not p:
                self.notes.append(f"{f.name}: not a readable video, not used")
            elif want and abs(p["dur"] - want) > max(3.0, 0.03 * want):
                self.notes.append(f"{f.name}: {p['dur']:.0f} s long, the video is {want:.0f} s: not the whole video, not used")
            else:
                good.append((p["q"], f))
        return sorted(good, key=lambda c: (-min(c[0], 1080), c[0]))

    def pick(self, m, cands):
        """(path, video time of its first frame) of the file to cut this moment from, or None"""
        if cands and cands[0][0] >= MIN_H:
            return cands[0][1], 0.0
        for f, s in self.windows.get(m["id"], []):
            p = probe(f)
            if p and p["q"] >= MIN_H and s <= m["start"] + 0.02 and s + p["dur"] >= m["start"] + m["dur"] - 0.05:
                return f, s
        return None

    def sweep_span(self, m):
        """the low-resolution span that holds most of this clip"""
        need = 0.6 * m["dur"]
        return next(((f, s, l) for f, s, l in self.spans.get(m["id"], [])
                     if min(s + l, m["start"] + m["dur"]) - max(s, m["start"]) >= need), None)


# ---------------------------------------------------------------- cut and check
def cpus():
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        try:
            import psutil
            return len(psutil.Process().cpu_affinity())
        except Exception:  # noqa: BLE001  (no psutil, or no affinity on macOS)
            return os.cpu_count() or 2


def cut(src, at, dur, dest, threads=2):
    """[at, at + dur] of src -> dest, re-encoded so that the first frame is the one asked for; the error text or None"""
    side = f"'if(gte(iw,ih),trunc(min({MAX_SIDE},iw)/2)*2,-2)':'if(gte(iw,ih),-2,trunc(min({MAX_SIDE},ih)/2)*2)'"
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", str(threads), "-ss", f"{max(0.0, at):.3f}", "-i", str(src), "-t", f"{dur:.3f}", "-map", "0:v:0",
                        "-an", "-sn", "-vf", f"scale={side}", "-c:v", "libx264", "-preset", "superfast", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-threads", str(threads), "-movflags", "+faststart", str(dest)], capture_output=True, text=True, timeout=600)
    if p.returncode or not Path(dest).exists() or Path(dest).stat().st_size < 1000:
        Path(dest).unlink(missing_ok=True)
        return p.stderr.strip()[-160:] or "no picture there (the file ends before it)"
    return None


def grey(path, at, dur, threads=2):
    """small grey frames, FPS a second from `at` on, each without its mean (a grade or a fade level does not count)"""
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", str(threads), "-ss", f"{max(0.0, at):.3f}", "-t", f"{dur:.3f}",
                        "-i", str(path), "-map", "0:v:0", "-an", "-vf", f"fps={FPS}:start_time=0,scale={GW}:{GH}:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=300)
    a = np.frombuffer(p.stdout, np.uint8)
    a = a[: a.size // (GW * GH) * GW * GH].reshape(-1, GW * GH).astype(np.float32)
    return a - a.mean(axis=1, keepdims=True) if len(a) else a


def compare(clip, start, dur, span, threads=2):
    """does the clip show the sweep's picture of the same times? -> (verdict, offset): "ok"; "still" (the picture hardly
    changes: any time fits); "moved" (it fits `offset` s later, negative = earlier); "none" (it fits nowhere near)"""
    f, s0, ln = span
    a = max(s0, start - SEARCH_S)
    ref = grey(f, a - s0, min(s0 + ln, start + dur + SEARCH_S) - a, threads)
    mine = grey(clip, 0.0, dur, threads)
    step = max(1, FPS // 2)
    pick = np.arange(step // 2, len(mine), step)                       # 2 frames a second
    if not len(pick) or not len(ref):
        return "no sweep", 0.0
    zero, cost = round((start - a) * FPS), {}
    for o in range(-int(SEARCH_S * FPS), int(SEARCH_S * FPS) + 1):
        k = pick + zero + o
        ok = (k >= 0) & (k < len(ref))
        if ok.sum() >= 0.6 * len(pick):
            cost[o] = float(np.abs(mine[pick[ok]] - ref[k[ok]]).mean())
    if 0 not in cost:
        return "no sweep", 0.0
    best = min(cost.values())
    at = min((o for o, c in cost.items() if c <= best + 0.3), key=abs) / FPS
    if best > 10:
        return "none", 0.0
    if cost[0] <= 1.6 * best + 1.0 or abs(at) <= 0.15:
        return ("still" if max(cost.values()) - best < 1.5 else "ok"), 0.0
    return "moved", at


# ---------------------------------------------------------------- the records
class Records:
    """hd/clips.json, safe when two commands add clips at the same time"""

    def __init__(self, hd):
        self.path, self.lock_path, self.lock = hd / "clips.json", hd / "clips.json.lock", threading.Lock()

    def read(self):
        return {r["file"]: r for r in _j(self.path) or [] if isinstance(r, dict) and r.get("file")}

    def add(self, rec):
        with self.lock:
            t0, fd = time.time(), None
            while fd is None and time.time() - t0 < 10:
                try:
                    fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL)
                except OSError:
                    try:
                        if time.time() - self.lock_path.stat().st_mtime > 10:          # left by a command that was stopped
                            self.lock_path.unlink(missing_ok=True)
                    except OSError:
                        pass
                    time.sleep(0.05)
            try:
                rows = self.read()
                rows[rec["file"]] = rec
                tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
                tmp.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows.values()) + "\n]\n", encoding="utf-8")
                for k in range(20):
                    try:
                        tmp.replace(self.path)
                        break
                    except OSError:                                    # Windows: somebody is reading it
                        time.sleep(0.05 * (k + 1))
            finally:
                if fd is not None:
                    os.close(fd)
                    self.lock_path.unlink(missing_ok=True)


def join(moments):
    """moments of one video -> [(start, end, [moments])]: one download each"""
    out = []
    for m in sorted(moments, key=lambda m: m["start"]):
        end = m["start"] + m["dur"]
        if out and m["start"] <= out[-1][1] + JOIN_S:
            out[-1] = (out[-1][0], max(out[-1][1], end), out[-1][2] + [m])
        else:
            out.append((m["start"], end, [m]))
    return out


# ---------------------------------------------------------------- the command
class Job:
    def __init__(self, out, jobs=0):
        self.hd = out / "hd"
        self.tmp = self.hd / f".tmp_{os.getpid()}"
        self.tmp.mkdir(parents=True, exist_ok=True)
        for d in self.hd.glob(".tmp_*"):                       # left by a command that was stopped
            try:
                if d != self.tmp and time.time() - d.stat().st_mtime > 6 * 3600:
                    shutil.rmtree(d, ignore_errors=True)
            except OSError:                                    # another command has just removed its own
                pass
        self.files, self.records = None, Records(self.hd)
        n = cpus()
        self.jobs = max(1, min(MAX_JOBS, jobs or min(n // 2, priority.jobs())))
        self.threads = max(1, min(4, n // self.jobs))
        self.n = {k: 0 for k in ("local", "youtube", "there", "mismatched", "fixed", "failed")}
        self.lock, self.made, self.left, self.wrong, self.cuts = threading.Lock(), set(), [], {}, []

    def say(self, line):
        with self.lock:
            print("  " + line, flush=True)

    def make(self, m, src, at0, source, height=None):
        """one clip, cut from src (whose first frame is at at0 s of the video), checked, moved into hd/ and recorded"""
        try:
            part = self.tmp / m["file"]
            start = max(m["start"], at0)
            err = cut(src, start - at0, m["dur"], part, self.threads)
            if err:
                raise RuntimeError(err)
            if start + probe(part)["dur"] < m["t"] - 0.1:
                raise RuntimeError(f"{Path(src).name} ends before this moment")
            span, check, offset = self.files.sweep_span(m), "no sweep", 0.0
            if span and Path(span[0]).resolve() == Path(src).resolve():
                check = "same file"
            elif span:
                check, offset = compare(part, start, m["dur"], span, self.threads)
                if check in ("moved", "none"):
                    again = start - at0 - offset
                    fixed = False
                    if check == "moved" and again >= 0:
                        part2 = part.with_name("again_" + part.name)
                        fixed = not cut(src, again, m["dur"], part2, self.threads) and probe(part2)["dur"] >= m["dur"] - 0.3 \
                            and compare(part2, start, m["dur"], span, self.threads)[0] in ("ok", "still")
                        if fixed:
                            part2.replace(part)
                            _PROBED.pop(str(part), None)
                        part2.unlink(missing_ok=True)
                    with self.lock:
                        self.n["mismatched"] += 1
                        self.n["fixed"] += fixed
                        self.wrong.setdefault((m["id"], round(offset, 1) if check == "moved" else None, fixed), []).append(m["file"])
                    check = "fixed" if fixed else "MISMATCH"
            p = probe(part)
            part.replace(self.hd / m["file"])
            rec = {"file": m["file"], "video": m["id"], "t": m["t"], "start": round(start, 3), "dur": round(p["dur"], 2) if p else m["dur"],
                   "source": source, "width": p and p["w"], "height": p and p["h"], "check": check}
            if offset:
                rec["offset"] = round(offset, 2)
            if source == "local":
                rec["path"] = str(src)
            self.records.add(rec)
            with self.lock:
                self.n[source] += 1
                self.made.add(m["file"])
        except Exception as e:  # noqa: BLE001  (one bad moment never stops the others)
            self.fail(m, str(e))

    def fail(self, ms, why):
        """ms: a moment, or all those of one video that fail for the same reason (one line)"""
        ms = ms if isinstance(ms, list) else [ms]
        with self.lock:
            self.n["failed"] += len(ms)
            self.left += ms
        self.say(f"FAILED {ms[0]['id']}@{clock(ms[0]['t'])}" + (f" and {len(ms) - 1} more of this video" if len(ms) > 1 else "")
                 + f": {' '.join(str(why).split())[:150]}")

    def mismatches(self):
        """one line per video and difference, not one per clip"""
        for (vid, offset, fixed), names in sorted(self.wrong.items(), key=str):
            what = f"show the picture of {abs(offset):.1f} s {'later' if offset > 0 else 'earlier'} than asked" if offset is not None else \
                f"look like nothing within {SEARCH_S:.0f} s of their time in the sweep"
            self.say(f"MISMATCH {vid}: {len(names)} clip(s) {what}: " + ("cut again, now right" if fixed else "look before you use them")
                     + f" ({', '.join(names[:6])}{' ...' if len(names) > 6 else ''})")

    def video(self, vid, moments, lane, pool, low):
        """every moment of one video from YouTube: one lookup, one download per group, cut here"""
        import yt_fast
        try:
            with self.looking[vid]:                            # its other downloads then find the answer in the cache
                info = yt_fast.lookup(vid, lane)
        except yt_fast.Blocked:
            raise
        except Exception as e:  # noqa: BLE001
            if low:                                            # no such stream: the smaller file on disk is what there is
                self.say(f"{vid}: YouTube has no sharper picture ({str(e)[:60]}): cut from the {low[0]}p file")
                list(pool.map(lambda m: self.make(m, low[1], 0.0, "local"), moments))
                return
            self.fail(moments, e)
            return
        fresh = False

        def group_cut(raw, got, group):                        # the next download starts while these are cut
            left = [len(group)]

            def one(m):
                self.make(m, raw, got, "youtube")
                with self.lock:
                    left[0] -= 1
                    last = not left[0]
                if last:
                    raw.unlink(missing_ok=True)
            self.cuts.extend(pool.submit(one, m) for m in group)
        for a, b, group in join(moments):
            raw = self.tmp / f"{vid}_{int(a)}.raw.mp4"
            try:
                try:
                    got = yt_fast.window(info, lane, a, b - a, raw)
                except yt_fast.StreamRefused:                  # an expired link: one fresh lookup, as everywhere else
                    if fresh:
                        raise
                    fresh, info = True, yt_fast.lookup(vid, lane, fresh=True)
                    got = yt_fast.window(info, lane, a, b - a, raw)
                group_cut(raw, got, group)
            except yt_fast.Blocked:
                raw.unlink(missing_ok=True)
                raise
            except Exception as e:  # noqa: BLE001
                raw.unlink(missing_ok=True)
                self.fail(group, e)

    def youtube(self, todo, low, pool, proxies):
        """todo {video: [moments]}: one worker per connection, one video each at a time. Where a connection takes many at once
        (yt_fast.AT_ONCE, the Algrow app) every download is a job of its own"""
        import yt_fast
        lanes = yt_fast.load_lanes(proxies)
        at_once = getattr(yt_fast, "AT_ONCE", 1)
        lp = yt_fast.LanePool(lanes, per_lane=at_once)
        queue = [(v, ms) for v in sorted(todo, key=lambda v: -len(todo[v]))
                 for ms in ([g for _, _, g in join(todo[v])] if at_once > 1 else [todo[v]])]
        ql, n_jobs, self.looking = threading.Lock(), len(queue), {v: threading.Lock() for v in todo}

        def worker():
            while True:
                lane = lp.take()
                if lane is None:                               # every connection rests
                    return
                try:
                    with ql:
                        if not queue:
                            return
                        vid, moments = queue.pop(0)
                    self.video(vid, moments, lane, pool, low.get(vid))
                except yt_fast.Blocked as e:                   # this connection stops; its video is not tried from another
                    lane.rest(str(e))
                    if at_once > 1:                            # nothing to rest there: the rest would meet the same answer
                        with ql:
                            queue.clear()
                    self.say(f"YouTube stopped {lane.name} at {vid}: {re.sub(r'//[^/@ ]+@', '//', str(e))[:90]}")
                finally:
                    lp.give(lane)
        ts = [threading.Thread(target=worker) for _ in range(min(len(lanes) * at_once, n_jobs))]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        for c in self.cuts:
            c.result()
        self.left += [m for ms in todo.values() for m in ms if m["file"] not in self.made and m not in self.left]


def run(out, specs, dur=8.0, list_file=None, extra=(), proxies=None, jobs=0, force=False):
    """-> exit code: 0 when every clip asked for is in hd/"""
    t0, out = time.time(), Path(out)
    moments = parse(specs, list_file, dur)
    if not moments:
        raise SystemExit("no moment given: VIDEO_ID@M:SS, or --list FILE")
    files = Files(out, extra)
    unknown = sorted({m["id"] for m in moments if not YT_ID.fullmatch(m["id"]) and not files.known(m["id"])})
    if unknown:
        raise SystemExit(f"unknown video: {', '.join(unknown[:5])}. A YouTube id has 11 characters; the ids of files on disk are in "
                         f"{out / 'sweep.json'} and {out / 'picks.json'}")
    job = Job(out, jobs)
    job.files, have, old, other, doubt = files, job.records.read(), [], [], []
    todo_local, todo_yt, low = [], {}, {}
    cands = {v: files.candidates(v) for v in dict.fromkeys(m["id"] for m in moments)}
    for m in moments:
        if (job.hd / m["file"]).exists() and not force:
            job.n["there"] += 1
            r = have.get(m["file"])
            if not r:
                old.append(m["file"])
            elif r.get("check") == "MISMATCH":
                doubt.append(m["file"])
            elif abs(r["start"] - m["start"]) > 0.1 or r["dur"] < m["dur"] - 0.5 and r["dur"] > 0 and not _to_end(r, files):
                other.append(f"{m['file']} holds {r['start']:.1f}-{r['start'] + r['dur']:.1f} s")
            continue
        src = files.pick(m, cands[m["id"]])
        if src:
            todo_local.append((m, *src))
        elif YT_ID.fullmatch(m["id"]):
            todo_yt.setdefault(m["id"], []).append(m)
            if cands[m["id"]]:
                low[m["id"]] = cands[m["id"]][0]
        elif cands[m["id"]]:                                   # a file of the user's under 720p: there is nothing sharper
            todo_local.append((m, cands[m["id"]][0][1], 0.0))
        else:
            job.fail(m, "no file of this video on disk; give it with --from")
    for note in dict.fromkeys(files.notes):
        job.say(note)
    if old:
        job.say(f"{len(old)} clip(s) already there without a record in clips.json (an older version started them up to 5 s early): "
                f"{', '.join(old[:4])}{' ...' if len(old) > 4 else ''}. --force cuts them again")
    if other:
        job.say(f"{len(other)} clip(s) already there with other times: {'; '.join(other[:4])}{' ...' if len(other) > 4 else ''}. --force cuts them again")
    if doubt:
        job.say(f"{len(doubt)} clip(s) already there are marked MISMATCH: {', '.join(doubt[:6])}{' ...' if len(doubt) > 6 else ''}. "
                "Look at them, or give a better file with --from and --force")
    if todo_yt:
        print(f"[clip] {len(moments)} moments: {len(todo_local)} from files on disk, {sum(map(len, todo_yt.values()))} from YouTube "
              f"({len(todo_yt)} videos, {sum(len(join(v)) for v in todo_yt.values())} downloads)", flush=True)
    with ThreadPoolExecutor(job.jobs) as pool:
        fs = [pool.submit(job.make, m, f, at0, "local") for m, f, at0 in todo_local]
        if todo_yt:
            job.youtube(todo_yt, low, pool, proxies)
        for f in fs:
            f.result()
    shutil.rmtree(job.tmp, ignore_errors=True)
    job.mismatches()
    n = job.n
    if len(moments) <= 12:
        have = job.records.read()
        for m in moments:
            r = have.get(m["file"])
            if r:
                print(f"  {job.hd / m['file']}: {r['start']:.1f}-{r['start'] + r['dur']:.1f} s of the video, {r['height']}p, {r['source']}")
    left = {m["file"]: m for m in job.left}
    if len(left) > n["failed"]:
        print(f"  {len(left)} moment(s) without a clip: " + " ".join(f"{m['id']}@{clock(m['t'])}" for m in list(left.values())[:20])
              + (" ..." if len(left) > 20 else "") + "\n  The clips made are kept. Give the videos with --from, or run the same command again in about an hour")
    print(f"clips: {n['local']} local, {n['youtube']} downloaded, {n['there']} already there, {n['mismatched']} mismatched"
          + (f" ({n['fixed']} cut again and right)" if n["fixed"] else "") + (f", {len(left)} missing" if left else "")
          + f", {time.time() - t0:.0f} s -> {job.records.path}", flush=True)
    return 1 if left else 0


def _to_end(rec, files):
    """a clip that is short because the video ends there"""
    ln = files.length_of(rec["video"])
    return bool(ln) and rec["start"] + rec["dur"] >= ln - 1.5
