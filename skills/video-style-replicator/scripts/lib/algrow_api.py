"""YouTube through the Algrow API, with the user's own key (ALGROW_API_KEY): helper of `source.py clips`, never required (no key: the
clips come over the user's own connection, paced, or from the files and libraries). With it, that connection never touches YouTube.

Short videos are fetched whole: one download gives every moment of them. In long ones the captions find the passages, and only
those are fetched (asking the server for the frames of a film of an hour took 12 minutes, so that is kept for shorter ones). Everything lands in JOB/given/ with its source, where `find` reads it like any other file.
A download takes 30 to 250 s, whatever the length of the video, and one in twelve never answers (72 measured). So the time is what is
shared out: a first video for every line, the ones that serve several lines before the others, and a clock (`find --minutes`).
Downloads count against the plan (Starter 5 an hour, one at a time; Professional 100, three; Ultimate no limit, six). Some accounts may run
many more at once: all are asked for together, and the first "too many at a time" brings the run back to the plan's number."""
import base64
import io
import json
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import moments as ym

API = "https://api.algrow.online"
LOG = Path.home() / ".cache" / "video-style-replicator" / "algrow.jsonl"
LOGS = (LOG, Path.home() / ".cache" / "script-to-broll" / "algrow.jsonl")      # another skill can use the same key: the hour is shared
PLANS = {"starter": (1, 5), "professional": (3, 100), "ultimate": (6, 10 ** 6)}      # at once, per hour
WIDE = int(os.environ.get("BROLL_AT_ONCE", "60"))                  # asked for together, as long as the server takes them
PATIENCE, PER_MIN = 200, 28           # seconds a download may take before its place goes to another; requests a minute, all kinds together (the limit is 30)
KEEP = 30                             # downloads of the hour that wait for the wishes of the writers and for repairs: `--wish` or VSR_REPAIR=1 opens them (a plan of 100; of a small plan a fifth)
WHOLE, LOOK, TALK = 600, 1500, 150    # seconds: fetched whole up to here; frames asked for up to here; captions worth a download from here


MANY = re.compile(r"(?i)at a time|concurrent|at once|running")


def key():
    k = os.environ.get("ALGROW_API_KEY", "").strip()
    if not k and os.name == "nt":                                    # set in Windows after this terminal was opened
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = str(winreg.QueryValueEx(h, "ALGROW_API_KEY")[0]).strip()
        except OSError:
            pass
    return k


NOT_NOW = {401: "Algrow does not accept the key of this computer", 402: "the Algrow subscription is not active (a payment is open, or the plan ended): the billing page on Algrow shows it",
           403: "the Algrow plan does not include downloads for this key"}


def not_now(wait=6):
    """why Algrow takes no downloads with this key, "" when it does. One question that costs no download: a key alone says nothing, with an ended
    subscription the first request is refused"""
    try:
        q = urllib.request.Request(API + "/api/usage", headers={"Authorization": "Bearer " + key(), "Accept": "application/json", "User-Agent": "video-style-replicator/1.0"})
        urllib.request.urlopen(q, timeout=wait).close()
    except urllib.error.HTTPError as e:
        e.close()
        return NOT_NOW.get(e.code, "")                           # any other answer: it is there, the downloads themselves will tell
    except (OSError, ValueError):
        return "Algrow cannot be reached right now"
    return ""


class Stop(RuntimeError):
    """no more downloads in this run"""


class Late(RuntimeError):
    """no answer in time. The server goes on with it: the same request can find it ready later"""


def used():
    """downloads of the last hour, by every skill that uses this key"""
    n = 0
    for f in LOGS:
        try:
            n += sum(1 for x in f.read_text().splitlines()[-2000:] if json.loads(x)["t"] > time.time() - 3600)
        except (OSError, ValueError, KeyError):
            pass
    return n


def repair():
    return os.environ.get("VSR_REPAIR", "").lower() in ("1", "on", "yes")


def on_disk(folder, v, a=None, b=None):
    """a file of this video that holds the seconds a to b (None: any file that begins at its start), wherever it lies under folder; its name says where it
    begins (ID.mp4, ID__120.mp4), its length is asked. None: it must be fetched"""
    import subprocess
    for d, sub, names in os.walk(folder):
        sub[:] = [s for s in sub if not s.startswith(".")]
        for n in names:
            m = re.match(re.escape(v) + r"(?:__(\d+(?:\.\d+)?))?\.(?:mp4|mkv|webm|mov)$", n)
            if not m or os.path.getsize(os.path.join(d, n)) < 50000:
                continue
            at = float(m[1] or 0)
            if a is None:
                if not m[1]:
                    return Path(d) / n
                continue
            if at > a + .5:
                continue
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", os.path.join(d, n)], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                               creationflags=0x08000000 if os.name == "nt" else 0)
            try:
                if at + float(r.stdout) >= b - .5:
                    return Path(d) / n
            except ValueError:
                continue
    return None


class Algrow:
    def __init__(self):
        self.k, self.dead, self.why, self.lock, self.asked = key(), False, "", threading.Lock(), []
        if not self.k:
            self.dead, self.why = True, "no ALGROW_API_KEY"
            return
        try:
            plan = str(self.call("GET", "/api/health", tmo=30).get("plan") or "").lower()
        except RuntimeError as e:
            self.dead, self.why = True, str(e)
            return
        if plan not in PLANS and (why := not_now()):      # the health page answers without a plan too
            self.dead, self.why = True, why
            return
        self.plan = plan
        self.few, self.hour = PLANS.get(plan, PLANS["starter"])
        self.slots = self.few if self.few == 1 else max(self.few, WIDE)
        self.gate, self.now = threading.Condition(), 0

    def used(self):
        return used()

    def kept_back(self):
        return 0 if repair() or self.hour >= 10 ** 6 else min(KEEP, self.hour // 5 if self.hour < 100 else KEEP)

    def left(self):
        """what may be fetched now: the hour's rest without what is kept for wishes and repairs"""
        return max(0, self.hour - self.used() - self.kept_back())

    def says(self):
        """one line for every command that downloads"""
        if self.hour >= 10 ** 6:
            return f"{self.used()} downloads in this hour, no limit"
        left, back = max(0, self.hour - self.used()), self.kept_back()
        return f"{left} of {self.hour} downloads left this hour" + (f" ({back} of them are kept for wishes: --wish)" if back else "")

    def call(self, method, path, body=None, tmo=270):
        h = {"Authorization": "Bearer " + self.k, "Accept": "application/json", "User-Agent": "video-style-replicator/1.0"}
        if body is not None:
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(API + path, method=method, headers=h, data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(r, timeout=tmo) as f:
                return json.loads(f.read())
        except urllib.error.HTTPError as e:
            t = e.read()[:600].decode("utf-8", "replace").replace(self.k, "[key]")
            x = RuntimeError(f"Algrow {e.code}: {t[:200]}")
            x.code, x.text = e.code, t
            raise x from None
        except (OSError, ValueError) as e:
            x = RuntimeError(f"Algrow: {type(e).__name__}")
            if "timed out" in str(e).lower() or isinstance(e, TimeoutError):
                x.code, x.text = 504, ""
            raise x from None

    def media(self, path, body, wait=PATIENCE):
        """a download or a look: a place in the queue, `wait` seconds for the answer, a full stop at the hourly limit"""
        self.enter()
        try:
            if self.left() < 1:
                raise Stop("no download is left: " + self.says())
            self.turn()
            t0 = time.time()
            end = t0 + wait
            while True:
                if self.dead:
                    raise Stop(self.why)
                try:
                    d = self.call("POST", path, body, max(5, end - time.time()))
                    if not d.get("cached"):
                        with self.lock:
                            LOG.parent.mkdir(parents=True, exist_ok=True)
                            with LOG.open("a") as f:
                                f.write(json.dumps({"t": time.time(), "path": path, "v": body["video_url"][-11:], "took": round(time.time() - t0)}) + "\n")
                    return d
                except RuntimeError as e:
                    c, t = getattr(e, "code", 0), getattr(e, "text", "")
                    if c in (401, 402, 403) or c == 429 and re.search(r"(?i)hour|upgrade|plan", t) and not MANY.search(t):
                        self.dead, self.why = True, NOT_NOW.get(c) or str(e)
                        raise Stop(self.why) from None
                    if c not in (429, 504):
                        raise
                    if c == 429 and (m := re.search(r"requests/min.*?in (\d+)\s*s", t)):      # too fast, not too many: the same request a minute later
                        time.sleep(int(m[1]) + 1)
                        self.turn()
                        end = time.time() + wait
                        continue
                    if c == 429 and self.slots > self.few and MANY.search(t):
                        with self.gate:                              # this account has the plan's number: the others wait their turn
                            self.slots = self.few
                        print(f"  algrow takes {self.few} at a time on this account", flush=True)
                    if c == 429 and self.now > self.slots:            # out of the way, and back in the queue
                        self.leave()
                        self.enter()
                        self.turn()
                        end = time.time() + wait
                        continue
                    if time.time() + 15 > end:
                        raise Late("not ready in time") from None
                time.sleep(15)
                self.turn()
        finally:
            self.leave()

    def turn(self):
        """searches and downloads share one limit of requests a minute"""
        with self.lock:
            at = max(time.time(), self.asked[-PER_MIN] + 61 if len(self.asked) >= PER_MIN else 0)
            self.asked.append(at)
        time.sleep(max(0, at - time.time()))

    def enter(self):
        with self.gate:
            self.gate.wait_for(lambda: self.now < self.slots)
            self.now += 1

    def leave(self):
        with self.gate:
            self.now -= 1
            self.gate.notify_all()

    def save(self, url, f):
        tmp = Path(str(f) + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "video-style-replicator/1.0"}), timeout=120) as r, tmp.open("wb") as o:
            while b := r.read(1 << 20):
                o.write(b)
        os.replace(tmp, f)

    # ---- what the skill needs
    def search(self, q, n=20):
        for k in range(4):
            self.turn()
            try:
                d = self.call("GET", "/api/search?" + urllib.parse.urlencode({"q": q, "type": "video", "limit": n}), tmo=60)
                break
            except RuntimeError as e:
                if getattr(e, "code", 0) != 429 or k == 3:
                    raise
                m = re.search(r"in (\d+)\s*s", e.text)
                time.sleep((int(m[1]) if m else 15) + 1)
        return [{"id": x["video_id"], "title": x.get("title"), "channel": x.get("channel_name"), "duration": x.get("duration_seconds") or 0,
                 "views": x.get("view_count"), "published": x.get("published_text"), "shorts": "/shorts/" in str(x.get("url"))}
                for x in d.get("results") or [] if x.get("video_id")]

    def captions(self, v, wait=45):
        d = self.media("/api/download-video", {"video_url": f"https://www.youtube.com/watch?v={v}", "format": "subtitles"}, wait)
        with urllib.request.urlopen(urllib.request.Request(d["download_url"], headers={"User-Agent": "video-style-replicator/1.0"}), timeout=60) as r:
            return srt(r.read().decode("utf-8", "replace"))

    def look(self, v, n):
        """n frames spread over the video -> times, 224 px pictures (one download of the plan, whatever n is)"""
        T, F, at = [], [], 0
        while at is not None:
            d = self.media("/api/video-frames", {"video_url": f"https://www.youtube.com/watch?v={v}", "count": n, "layout": "sheet", "from_frame": at})
            for p in d.get("pictures") or []:
                t, f = cells(p)
                T += t
                F += f
            at = d.get("next_from_frame")
        return np.array(T, float), np.stack(F) if F else np.zeros((0, ym.SZ, ym.SZ, 3), np.uint8)


def srt(s):
    out, last = [], ""
    for b in re.split(r"\r?\n\r?\n", s):
        m = re.search(r"(\d+):(\d\d):(\d\d)[,.](\d+)\s*-->", b)
        if m:
            t = " ".join(re.sub(r"<[^>]+>", "", b[b.index("-->"):].split("\n", 1)[1] if "\n" in b[b.index("-->"):] else "").split())
            if t and t != last:
                out.append([int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + float("0." + m[4]), t])
                last = t
    return out


def cells(p):
    """a contact sheet back to single frames: five to a row, the time printed above each, black bars trimmed"""
    from PIL import Image
    im = np.asarray(Image.open(io.BytesIO(base64.b64decode(p["image"]))).convert("RGB"))
    n = len(p["times"])
    if n == 1:
        return p["times"], [np.asarray(Image.fromarray(im).resize((ym.SZ, ym.SZ)))]
    c = 5 if n > 4 else n
    rows, F = -(-n // c), []
    h, w = im.shape[0] // rows, im.shape[1] // c
    for i in range(n):
        x = im[(i // c) * h + 21:(i // c + 1) * h, (i % c) * w:(i % c + 1) * w]
        lit = np.nonzero(x.max(2).mean(1) > 10)[0]
        if len(lit) > 40:
            x = x[lit[0]:lit[-1] + 1]
        F.append(np.asarray(Image.fromarray(x).resize((ym.SZ, ym.SZ))))
    return p["times"], F


def by_words(vid, needs, lines):
    """the two moments per line where its words are spoken"""
    out = {}
    for lid, n in needs.items():
        sd, keep = vid.said(n), []
        for i in np.argsort(-sd)[:60]:
            if sd[i] < .5 or len(keep) == 2:
                break
            if all(abs(vid.t[i] - k[2]) > 40 for k in keep):
                keep.append((float(sd[i]), vid.key, float(vid.t[i])))
        out[lid] = keep
    return out


def note(folder, name, meta):
    """given/sources.json: where every file comes from"""
    f = Path(folder) / "sources.json"
    with _L:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        d[name] = meta
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        for k in range(20):                                          # Windows refuses while somebody reads it
            try:
                return os.replace(tmp, f)
            except PermissionError:
                time.sleep(.1)


_L = threading.Lock()


def gather(job, needs, lines, api, exclude=(), videos=0, minutes=0, seen=None, tick=None):
    """search, then fetch into given/ until every line has its first video or the time is up. After that, what is under way and the first
    videos still missing go on in the background, for the next `find`.
    seen: {line: video ids it was offered in an earlier run}: they do not count as its first video.
    tick(lack, late): called while waiting; lack(k) names the lines with fewer than k videos of their own, late says that a third of the time
    is over. What it does (a finished part of the film -> its sheet) goes on beside the downloads.
    -> (the needs of the lines without any video, the lines whose first video did not come in time)"""
    t0, g, seen = time.time(), Path(job) / "given", seen or {}
    g.mkdir(parents=True, exist_ok=True)
    kept, qs = Path(job) / "find" / "algrow_searches.json", {}
    kept.parent.mkdir(parents=True, exist_ok=True)
    known = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}      # the second round asks some of the same questions
    clip = {lid for lid, n in needs.items() if n.get("yt") and not n.get("still")}      # the others take what these bring
    stop = t0 + 60 * (minutes or min(12, max(4, 2 + .3 * len(clip))))
    for k in range(max([len(n.get("yt") or []) for n in needs.values()] or [0])):      # the first search of every line, then the second ones
        for lid, n in needs.items():
            for q in (n.get("yt") or [])[k:k + 1]:
                qs.setdefault(" ".join(q.split()), []).append(lid)
    qs = {q: lids for q, lids in qs.items() if clip & set(lids)}
    lk, found, meta, bad, fails, taken, again, more, busy = threading.RLock(), {}, {}, [], [], set(), [], [], {}
    asking, size, look = set(qs), [0], queue.Queue()
    team = api.slots
    cap = min(videos or (len(clip) + 4 if team < 10 else min(100, 2 * len(clip) + 4)), max(1, api.left() // 2))

    def one(q):
        try:
            hs = known.get(q) or api.search(q)
        except Exception as e:                                        # noqa: BLE001 (one search less, never a stopped run)
            bad.append(str(e)[:160])
            hs = []
        with lk:
            known.update({q: hs} if hs else {})
            for lid in qs[q]:
                for pos, h in enumerate([h for h in hs if ym.hits_ok(h, needs[lid], exclude)][:12]):
                    d = h["duration"]
                    s = ym.rank(h, pos, q, needs[lid]) - (.5 if d > WHOLE else 0) - (.5 if d > LOOK else 0) - .2 * min(1, d / WHOLE)
                    meta[h["id"]] = h
                    if h["id"] not in found.get(lid, {}) or s > found[lid][h["id"]][0]:
                        found.setdefault(lid, {})[h["id"]] = (s, h)
            asking.discard(q)

    def firsts(here):
        """{line: how many good videos of its own it has}, without those it was offered before"""
        return ym.firsts({lid: {v: s for v, (s, _) in c.items() if v not in seen.get(lid, ())} for lid, c in found.items()}, here)

    def following():
        """what to fetch now: a video for a line without one, what was not ready the first time, then more for the lines that have one"""
        with lk:
            if api.dead:
                return None
            here = set(found_ids(g)) | taken
            got, pool = firsts(here), {lid: c for lid, c in found.items() if lid in clip}
            for want in ({lid: c for lid, c in pool.items() if not got[lid]}, None, pool):
                if want is None:
                    x = again.pop(0)[1] if again and again[0][0] < time.time() else more.pop(0) if more and time.time() < stop else None
                    if x:
                        return x
                elif want and len(taken) < cap and (want is not pool or time.time() < stop):
                    for v in ym.choose(want, 1, have=here, got={lid: got[lid] for lid in want}):
                        taken.add(v)
                        return {"v": v, "asked": {lid: c[v][0] for lid, c in found.items() if v in c}, "tries": 0}
            return None

    def passages(x, h):
        """the parts of a long video worth fetching: the best one of each line, then the second ones"""
        v, cs, asked = x["v"], x["cap"], {k: needs[k] for k in x["asked"]}
        if cs:                                                        # every 4 s, judged on the words alone
            T = np.arange(8, h["duration"] - 8, 4.0)
            E = np.zeros((len(T), ym.embed(np.zeros((1, ym.SZ, ym.SZ, 3), np.uint8)).shape[1]), np.float32)
        elif h["duration"] <= LOOK:
            T, F = api.look(v, int(min(150, max(40, h["duration"] / 8))))
            E = ym.embed(F) if len(T) else None
        else:
            raise RuntimeError("long, and no captions to find the moment")
        vid = ym.Video(v, dict(h, page=""), T, E, cs)
        mo = by_words(vid, asked, lines) if cs else ym.moments(asked, lines, {k: {v: (s, h)} for k, s in x["asked"].items()}, {v: vid}, 2)
        if not any(mo.values()):
            raise RuntimeError("the words of the line are not spoken in it")
        pad, w = 12 if cs else 6 + vid.gap, []
        for lid, ms in mo.items():
            n = lines[lid]["end"] - lines[lid]["start"]
            w += [[max(0, c[2] - n / 2 - pad), min(h["duration"], c[2] + n / 2 + pad), c[0], i > 0] for i, c in enumerate(ms)]
        w.sort()
        out = []
        for a, b, s, late in w:
            if out and a <= out[-1][1] + 5 and b - out[-1][0] < 120:
                out[-1] = [out[-1][0], max(b, out[-1][1]), max(s, out[-1][2]), late and out[-1][3]]
            else:
                out.append([a, b, s, late])
        return [(int(a), int(b) + 1, late) for a, b, _, late in sorted(out, key=lambda x: (x[3], -x[2]))[:4]]

    def fetch(x):
        v, h = x["v"], meta[x["v"]]
        url = f"https://www.youtube.com/watch?v={v}"
        try:
            if "spans" not in x:
                x["cap"] = []
                if h["duration"] > TALK and any(needs[lid].get("say") for lid in x["asked"]):
                    try:                                              # they come in 5 s, or late to say there are none: only a long video needs them to go on
                        x["cap"] = api.captions(v, 20 if h["duration"] <= WHOLE else 45)
                    except Stop:
                        raise
                    except (RuntimeError, OSError):
                        pass                                          # no captions on this one
                x["spans"] = [(0, None, False)] if h["duration"] <= WHOLE else passages(x, h)
                if x["spans"][0][2] != x["spans"][-1][2]:             # the second passages wait until every line has a first video
                    with lk:
                        more.append(dict(x, spans=[z for z in x["spans"] if z[2]]))
                    x["spans"] = [z for z in x["spans"] if not z[2]]
            while x["spans"]:
                a, b, _ = x["spans"][0]
                d = api.media("/api/download-video", {"video_url": url, "quality": "1080p", **({} if b is None else {"start": a, "end": b})}, 45 if x["tries"] else PATIENCE)
                f = g / f"{v}__{a}.mp4"
                with lk:                                              # lines whose searches answered since then
                    x["asked"] = {**x["asked"], **{lid: c[v][0] for lid, c in found.items() if v in c}}
                note(g, f.name, {"title": h["title"], "channel": h["channel"], "page": url, "licence": "standard YouTube licence: your decision", "lines": x["asked"],
                                 "captions": [[round(t - a, 1), s] for t, s in x["cap"] if a - 5 < t < (b or 1e9) + 5]})       # first: `find` may read the file at once
                api.save(d["download_url"], f)
                with lk:                                              # one that came late counts again
                    for lid, s in x["asked"].items():
                        found[lid][v] = (s, h)
                size[0] += f.stat().st_size / 1e6
                x["spans"].pop(0)
                if time.time() < stop:
                    look.put(f)
        except (RuntimeError, OSError) as e:
            with lk:
                if isinstance(e, Late) and x["tries"] < 3:            # its lines look for another video meanwhile
                    again.append((time.time() + 60, dict(x, tries=x["tries"] + 1)))
                if not list(g.glob(f"{v}__*.mp4")):
                    for c in found.values():
                        c.pop(v, None)
                    fails.append(f"{v}: {str(e)[:120]}")

    def work(i):
        while asking and len(asking) > max(0, len(qs) - 6):           # enough answers to choose from
            time.sleep(.2)
        while True:
            with lk:
                x = busy[i] = following()
            if x:
                fetch(x)
            elif api.dead or not (asking or again):
                break
            else:
                time.sleep(1)

    def read():
        """what the pictures show, looked at while the next ones come"""
        while True:
            f = look.get()
            try:
                ym.read_file(job, f)
            except Exception:                                         # noqa: BLE001 (`find` reads it again, and says so)
                pass
    ex = ThreadPoolExecutor(8)
    for q in qs:
        ex.submit(one, q)
    ex.shutdown(wait=False)
    for f, *p in [(work, i) for i in range(team)] + [(read,)]:   # daemons: the end of `find` never waits for a download
        threading.Thread(target=f, args=p, daemon=True).start()

    def lack(k=1):
        """the lines with fewer than k videos of their own on the disk"""
        n = firsts(set(found_ids(g)))
        return sorted(lid for lid in clip if n.get(lid, 0) < k)
    half = (t0 + stop) / 2                                            # a second video gives the line a choice: worth half of the time, not all of it
    while time.time() < stop:
        time.sleep(.5)
        if tick:
            tick(lack, time.time() > t0 + max(60, (stop - t0) / 3))
        with lk:
            if not asking and not lack(2 if time.time() < half else 1) or len(busy) == team and not any(busy.values()) and not (asking or again):
                break
    with lk:
        stop = 0                                                      # from here on, only the first videos still missing
        kept.write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")
        got, late = set(found_ids(g)), lack()
    print(f"  algrow ({api.plan}): {len(qs)} searches, {len(taken & got)} videos in given/, {size[0]:.0f} MB, {len(clip) - len(late)} of {len(clip)} lines have their own, {api.says()} "
          f"({time.time() - t0:.0f} s)" + (f"; {len(bad)} searches failed ({bad[0]})" if bad else "") + (f"; {len(fails)} failed ({fails[0]})" if fails else ""), flush=True)
    return {lid: needs[lid] for lid in clip if not got & set(found.get(lid) or {})}, late


def found_ids(g):
    return [m[2] for f in Path(g).glob("*__*.mp4") if (m := ym.GIVEN.search(f.stem))]
