#!/usr/bin/env python3
"""
source_queue.py - ONE sourcing queue per machine: every builder asks it, nobody hits Commons / Openverse / archive.org /
Wayback / news sites on its own. Per-host pacing, 429 back-off, a shared persistent cache, de-duplication across
builders, one headless browser pool for page captures, and a wall-time cap per film with a report of what is missing.

    python source_queue.py search  commons|openverse|flickr|images|archive|nasa "QUERY" [--n 20] [--video]
    python source_queue.py meta    ARCHIVE_ID                       archive.org item: title, description, media files
    python source_queue.py info    "File:A.jpg" "File:B.jpg" ...    Commons file info (url, size, licence, author), batched
    python source_queue.py cat     CATEGORY [--n 200]               Commons category members (files + subcats)
    python source_queue.py get     URL [--out PATH]                 download through the cache (a file seen once is never fetched again)
    python source_queue.py wayback URL [--when YYYYMMDD]            closest Wayback snapshot
    python source_queue.py cdx     URL [--from Y] [--to Y]          Wayback captures list (status 200)
    python source_queue.py capture URL --out DIR/NAME [--when YYYYMMDD] [--alt URL ...] [--story "words"] [--live-first]
                                   page screenshot NAME.png (1920x1080 @2x) + NAME_full.png; Wayback -> live -> same story elsewhere
           [--narrow] [--find "phrase" ...] [--scale 2] [--width 1920] [--hide CSS ...] [--limit 45] [--raw]
                                   --narrow: 470 css px wide at scale 3, for a quote the camera comes close to (a desktop page cuts it off);
                                   --find: the boxes of each phrase, line by line, in NAME.json (pixels of NAME_full.png).
                                   A page over 16,000 px high is cut and says so ("cut"); a phrase further down gets a picture of its own
                                   part, NAME_2 (_3, _4), named under "more" in NAME.json; --top PX: another part.
                                   Many pages: `batch` with {"kind": "capture", "url": ..., "out": "DIR/NAME", "narrow": true, "find": [...]}
    python source_queue.py window  SRC --ss S --t T --out CLIP.mp4 [--vf "crop=..,"]   1920x1080 30 fps cut + scdet + strip
    python source_queue.py cut     FILM ORDER [ORDER ...] [--record mat/w1.md]          many clips in one call, seconds of work, with their source lines
                                   and one picture of all: ORDER = "clip_name = FILE START-END [0,.02,.88 | -tr] : what is seen" (all of it: cut -h)
    python source_queue.py sheet   SRC --out SHEET.jpg [--n 24 | --times 10,70,130]     contact sheet (remote seeks for big files)
    python source_queue.py batch   REQUESTS.json --cap 600 --report REPORT.json         a whole film's requests, capped
    python source_queue.py serve | status | stop

How it works
  The first call starts a small local server (127.0.0.1:$VSR_QUEUE_PORT, default 8765, below-normal priority, exits after
  1 h idle). Every later call, from any shell or builder, goes through it. The server holds:
  - lanes: one per host family with its own concurrency + minimum spacing (Commons API 1 at a time, Openverse 1 per 3.5 s
    and a daily cap, archive.org API 2, archive.org downloads 6, Wayback 1 API call/s + 2 page loads, news sites 2 each,
    ffmpeg that reads over the web $VSR_QUEUE_CPU = 2). A cut or a sheet from a file on disk asks nobody: it has places of its
    own (lane "local": by processor and memory, up to 8, $VSR_QUEUE_LOCAL sets another number);
  - back-off: a 429 / 503 / "too busy" / "throttled" answer blocks that lane (Retry-After or "available in N seconds" is
    honoured; else 15 s, 30 s, 60 s ... 10 min). The block is stored on disk, so a restart does not hit the host again.
    Searches do not wait on a blocked lane: they go straight to the fallback (Commons full-text -> the matching Commons
    category / Wikipedia article images -> Openverse; Openverse -> Commons; `images` last asks Flickr's search with its licence
    filter: CC BY, CC0, public domain, 1024 px at most);
  - footage: `sheet` uses archive.org's own derived frames (<id>.thumbs) instead of downloading or seeking the video;
    `window` reads only the window over HTTP ranges when asked (--remote) and checks it (scdet + strip) in the same call;
  - a cache (sqlite + files) in $VSR_QUEUE_CACHE (default ~/.cache/vsr_source_queue), keyed by request / URL: searches
    7 days, item metadata 30 days, files and captures for good;
  - de-duplication: the same request in flight from two builders is done once, both get the answer;
  - one Chromium with a pool of pages ($VSR_QUEUE_PAGES, else 3 to 8 by free memory) and a hard per-page timeout (Wayback 20 s
    without JS, then with JS only when it answered, live 25 s, 45 s of page loads per capture in all (--limit), so a
    dead archive page never holds the others; empty advert slots and cookie bars are closed (--raw: not); screenshots through CDP, so a page
    never hangs on its web fonts; before them it waits for style sheets, fonts, pictures and the words of an embed, 10 s at most, and asks
    once more for a style sheet an archive did not give; what is missing in the end is named: "not_loaded"): a blank / unstyled / walled page counts as a miss and the next route is tried: another
    Wayback timestamp, the live page, then the same story from another outlet (--alt URLs, else news links cited by the
    Wikipedia article of the story's subject whose URL shares >= 2 non-subject words with the story).
  Refused by rule: YouTube, Pexels, Pixabay, Dailymotion. No cookies, proxies or accounts.
  batch: a list of request objects ({"kind": "search", "provider": "commons", "q": "..."}, {"kind": "fetch", "url": ...},
  {"kind": "capture", "url": ..., "story": ...}, {"kind": "window", "src": ..., "ss": .., "t": ..}, ...) all sent at once
  with ONE deadline (--cap seconds, default 600); what is not done by then is reported as missing, with the reason.
  A request with "out" also gets its file there (a capture: NAME.png, NAME_full.png, NAME.json).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
if __name__ == "__main__" and sys.argv[1:2] == ["cut"]:                                        # a thin command: the server of this computer does the work
    import desk
    if (_code := desk.ask("cut", sys.argv[2:])) is not None:
        sys.exit(_code)
import argparse
import hashlib
import http.client
import json
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from pathlib import Path

HERE = Path(__file__).resolve().parent
asyncio = sqlite3 = None                 # only the server needs them: _server_parts()
import host  # noqa: E402
import one_browser  # noqa: E402
import web_capture  # noqa: E402  (what a page needs before it is photographed; standard library only)
try:
    import priority  # shared CPU priority helper (below normal, no efficiency-mode throttling)
except Exception:  # noqa: BLE001
    priority = None

PORT = int(os.environ.get("VSR_QUEUE_PORT", "8765"))
CACHE = Path(os.environ.get("VSR_QUEUE_CACHE") or (Path.home() / ".cache" / "vsr_source_queue"))
# /status answers with this. The cache folder is what a server's work belongs to (its files, quota and pauses), so every
# copy of the skill that uses the folder shares one server. Another number when copies can't share one any more.
QUEUE_ID = hashlib.sha256(f"algrow-queue-1 {CACHE.resolve()}".encode("utf-8")).hexdigest()
VERSION = 5                              # raised when the server's answers change: an older idle server is replaced
PAGES = int(os.environ.get("VSR_QUEUE_PAGES") or 0)                         # 0: 3 to 8, by the memory that is free when the browser starts
IDLE_EXIT = float(os.environ.get("VSR_QUEUE_IDLE", "3600"))
BROWSER_IDLE = 60.0                          # its browser goes long before the server does
API_UA = "vsr-source-queue/1.0 (video research tool; paced, low request rate)"
WEB_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
REFUSED = re.compile(r"(^|\.)(youtube\.com|youtu\.be|googlevideo\.com|ytimg\.com|youtube-nocookie\.com|pexels\.com|"
                     r"pixabay\.com|dailymotion\.com|dmcdn\.net|dai\.ly)$", re.I)

# lane: (concurrency, min spacing between request starts in s, daily cap or None)
LANES = {
    "wikimedia": (1, 1.0, None),         # commons API + upload.wikimedia.org + wikipedia: ONE per-IP limit (429s with
                                         # Retry-After 10-58 s seen at ~17 req/min on 2026-12-21), so one shared lane
    "commons-search": (1, 1.0, None),    # CirrusSearch "too busy" pool: own lane, but its 429s block "wikimedia" too
    "openverse": (1, 3.5, 150),          # anonymous: ~20/min burst, ~200/day sustained
    "archive-api": (2, 0.4, None),       # advancedsearch, metadata
    "archive-dl": (6, 0.2, None),        # archive.org/download: ~1-2 MB/s per connection, ~10 MB/s with 6 (measured)
    "wayback-api": (1, 1.0, None),       # availability API, CDX
    "wayback-page": (2, 1.0, None),      # page loads in the browser
    "wikipedia": (1, 0.3, None),
    "nasa": (1, 0.5, None),
    "cpu": (int(os.environ.get("VSR_QUEUE_CPU", "2")), 0.0, None),   # ffmpeg that reads a window over the web
    "local": (max(1, int(os.environ.get("VSR_QUEUE_LOCAL") or min(8, max(2, (os.cpu_count() or 4) // 3)))), 0.0, None),   # files on disk
}
CUT_GB, KEEP_GB = 0.6, 3.0               # memory of one 1080p cut; what stays free for the others
SITE_LANE = (2, 1.0, None)               # any other host (news sites, blogs, mixkit, flickr static)
FLICKR = {4: "CC BY 2.0", 7: "No known copyright restrictions", 8: "US government work", 9: "CC0", 10: "Public domain mark", 11: "CC BY 4.0"}      # its numbers for the free licences
TTL = {"search": 7 * 86400, "meta": 30 * 86400, "info": 30 * 86400, "cat": 7 * 86400, "wayback": 30 * 86400,
       "cdx": 7 * 86400, "alts": 7 * 86400}


def _server_parts():
    global asyncio, sqlite3
    import asyncio
    import sqlite3


class Throttled(Exception):
    pass


class Failed(Exception):
    pass


class BrowserDown(Exception):
    """no browser to capture with: every route would fail the same way"""


class Deadline(Exception):
    pass


def now():
    return time.time()


def host_of(url):
    return (urllib.parse.urlparse(url).hostname or "").lower()


def lane_of(url):
    h, p = host_of(url), urllib.parse.urlparse(url).path
    if h.endswith("wikimedia.org") or h.endswith("wikipedia.org"):
        return "wikimedia"
    if h == "api.openverse.org":
        return "openverse"
    if h == "web.archive.org":
        return "wayback-api" if p.startswith("/cdx/") else "wayback-page"
    if h in ("archive.org", "www.archive.org"):
        if p.startswith("/wayback/available"):
            return "wayback-api"
        return "archive-dl" if p.startswith("/download/") else "archive-api"
    if h.endswith(".archive.org"):
        return "archive-dl"
    if h.endswith("nasa.gov"):
        return "nasa"
    return "site:" + re.sub(r"^www\.", "", h)


def refused(url):
    h = host_of(url)
    return bool(REFUSED.search(h))


def made_by_ai(*words):
    """the mark of a generated clip or photo (lib/sources.py), else \"\""""
    from sources import generated
    return generated(*words)


def canon(req):
    k = {k: v for k, v in req.items() if k not in ("out", "deadline", "client", "sec", "t0", "fresh", "note")}
    return json.dumps(k, sort_keys=True, ensure_ascii=False)


def sha(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------ store
class Store:
    def __init__(self, root):
        _server_parts()
        self.root = Path(root)
        (self.root / "files").mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(str(self.root / "cache.sqlite"), check_same_thread=False, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, val TEXT, t REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS blocks (lane TEXT PRIMARY KEY, until REAL, why TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS quota (lane TEXT, day TEXT, n INTEGER, PRIMARY KEY (lane, day))")
        self.db.commit()

    def get(self, key, ttl=None):
        with self.lock:
            row = self.db.execute("SELECT val, t FROM kv WHERE key=?", (key,)).fetchone()
        if not row or (ttl and now() - row[1] > ttl):
            return None
        v = json.loads(row[0])
        for p in (v.get("path"), v.get("full"), v.get("strip"), *(x["full"] for x in v.get("parts") or [])) if isinstance(v, dict) else ():
            if p and not Path(p).exists():       # cached file deleted by hand: redo
                return None
        return v

    def put(self, key, val):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES (?,?,?)", (key, json.dumps(val, ensure_ascii=False), now()))
            self.db.commit()

    def file(self, key, ext):
        h = sha(key)
        d = self.root / "files" / h[:2]
        d.mkdir(parents=True, exist_ok=True)
        return d / (h + ext)

    def blocks(self):
        with self.lock:
            return {l: (u, w) for l, u, w in self.db.execute("SELECT lane, until, why FROM blocks WHERE until > ?", (now(),))}

    def set_block(self, lane, until, why):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO blocks VALUES (?,?,?)", (lane, until, why))
            self.db.commit()

    def count(self, lane):
        day = time.strftime("%Y-%m-%d", time.gmtime())
        with self.lock:
            self.db.execute("INSERT INTO quota VALUES (?,?,1) ON CONFLICT(lane, day) DO UPDATE SET n = n + 1", (lane, day))
            self.db.commit()
            return self.db.execute("SELECT n FROM quota WHERE lane=? AND day=?", (lane, day)).fetchone()[0]


# ------------------------------------------------------------------------------------------------ lanes
GROUP = {"commons-search": "wikimedia"}     # a 429 on one blocks the other (same per-IP limit)


def free_gb():
    try:
        import psutil
        return psutil.virtual_memory().available / 2 ** 30
    except ImportError:
        return None


def pages():
    """browser pages side by side: $VSR_QUEUE_PAGES, else one per 0.7 GB over the 4 GB that stay free, 3 to 8"""
    gb = free_gb()
    return PAGES or (3 if gb is None else max(3, min(8, int((gb - 4) / .7))))


def cut_threads():
    """CPU threads of one local cut: together the cuts fill the processor once, not eight times"""
    return max(2, round((os.cpu_count() or 4) * 1.25 / LANES["local"][0]))


class Lane:
    def __init__(self, name, conc, spacing, daily, store):
        self.name, self.spacing, self.daily, self.store = name, spacing, daily, store
        self.group = None                          # set by Engine.lane
        self.sem = threading.BoundedSemaphore(conc)
        self.lock = threading.Lock()
        self.busy = 0
        self.next_t = 0.0
        self.blocked_until, self.why, self.strikes = 0.0, "", 0
        self.stats = {"requests": 0, "throttled": 0, "errors": 0, "bytes": 0, "busy_s": 0.0}

    def acquire(self, deadline, wait_block=True):
        if self.group and self.group.blocked_until > self.blocked_until:
            self.blocked_until, self.why = self.group.blocked_until, self.group.why + " (shared)"
        t = now()
        if self.blocked_until > t:
            limit = (deadline - 3) if deadline else t + 120          # no deadline: wait at most 2 min for a block
            if not wait_block:
                limit = t                                            # a fallback exists: do not wait at all
            if self.blocked_until > limit:
                raise Throttled(f"{self.name} blocked {self.blocked_until - t:.0f} s more ({self.why})")
            time.sleep(self.blocked_until - t)
        rem = (deadline - now()) if deadline else None
        if rem is not None and rem <= 0:
            raise Deadline(self.name)
        got = self.sem.acquire() if rem is None else self.sem.acquire(timeout=rem)
        if not got:
            raise Deadline(f"{self.name}: no slot before the deadline")
        with self.lock:
            start = max(now(), self.next_t, self.blocked_until)
            self.next_t = start + self.spacing
        if deadline and start > deadline:
            self.sem.release()
            raise Deadline(self.name)
        if start > now():
            time.sleep(start - now())
        if self.daily and self.store.count(self.name) > self.daily:
            self.sem.release()
            self.block(12 * 3600, "daily cap of this tool reached")
            raise Throttled(f"{self.name}: daily cap {self.daily} reached")
        self.stats["requests"] += 1
        return now()

    def release(self, t0):
        self.stats["busy_s"] += now() - t0
        self.sem.release()

    def acquire_local(self, deadline):
        """a place for a cut from the disk: free when the processor has one and the memory too (the first one always starts)"""
        t0 = self.acquire(deadline)
        while True:
            with self.lock:
                gb = free_gb() if self.busy else None
                if gb is None or gb >= KEEP_GB + CUT_GB:
                    self.busy += 1
                    return t0
            if deadline and now() > deadline:
                self.sem.release()
                raise Deadline(f"{self.name}: no memory before the deadline")
            time.sleep(0.5)

    def release_local(self, t0):
        with self.lock:
            self.busy -= 1
        self.release(t0)

    def block(self, secs, why):
        with self.lock:
            self.strikes += 1
            until = now() + secs
            if until > self.blocked_until:
                self.blocked_until, self.why = until, why
        self.stats["throttled"] += 1
        self.store.set_block(self.name, self.blocked_until, why)
        log(f"lane {self.name} blocked {secs:.0f} s: {why}")

    def backoff(self, retry_after, why):
        secs = retry_after or 15
        if self.strikes:                           # refused again after the wait it asked for (Commons says "10 s" every time): longer each time
            secs = max(secs, min(600, 15 * 2 ** self.strikes))
        self.block(secs, why)
        if self.group and "HTTP 429" in why:
            self.group.block(secs, why + f" (via {self.name})")

    def ok(self):
        self.strikes = 0


def log(msg):
    try:
        with open(CACHE / "server.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------------------------------------ browser pool
CONSENT = re.compile(r"^\s*(accept|agree|allow|i agree|i accept|reject all|reject optional|got it|ok|okay|continue)"
                     r"( all)?( cookies)?\s*$", re.I)
WALL = ("verify you are human", "captcha", "access denied", "unusual traffic", "are you a robot", "enable javascript and cookies")


def _choice():
    """the Chrome setup chose last, None for the fallback. The app's file: this server outlives the command it came with"""
    try:
        return json.loads(Path(os.environ["ALGROW_BROWSER_FILE"]).read_text(encoding="utf-8"))["chrome"]
    except (KeyError, OSError, ValueError):
        return os.environ.get("ALGROW_CHROME") or None


class Browser:
    """one Chromium, some pages side by side, run on its own asyncio thread; every page load has a hard timeout"""

    def __init__(self, pages):
        self.pages, self.choice = pages, _choice()
        self.lock, self.users, self.retired, self.left = threading.Lock(), 0, False, now()
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.err = None
        threading.Thread(target=self._run, daemon=True, name="browser").start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._start())
        self.ready.set()
        if self.err:
            return self.loop.close()
        self.loop.run_forever()

    async def _start(self):
        try:
            from playwright.async_api import async_playwright
            os.environ.pop("ALGROW_CHROME", None)
            if self.choice:
                os.environ["ALGROW_CHROME"] = self.choice
            self.pw = await async_playwright().start()
            host.no_youtube(self.pw)
            try:
                self.browser = await self.pw.chromium.launch(**one_browser.how(headless=True))
            except Exception:  # noqa: BLE001
                if one_browser.named(): raise                  # that one and no other: its error
                self.browser = await self.pw.chromium.launch(channel="chrome", headless=True)
            self.sem = asyncio.Semaphore(self.pages)
        except Exception as e:  # noqa: BLE001
            self.failed_at = now()
            self.err = f"browser start failed: {e}"
            try:
                await asyncio.wait_for(self.pw.stop(), 10)
            except Exception:  # noqa: BLE001
                pass

    def stale(self):
        """another browser was chosen since, this one crashed or was closed, or its start failed a while ago: start one again"""
        if self.retired:
            return True
        if not self.ready.is_set():
            return False
        if self.choice != _choice():
            return True
        return now() - self.failed_at > 10 if self.err else not self.browser.is_connected()

    def enter(self):
        """a capture takes the browser, unless it was retired: then there is a newer one"""
        with self.lock:
            self.users += not self.retired
            return not self.retired

    def leave(self):
        with self.lock:
            self.users, self.left = self.users - 1, now()
            last = self.retired and not self.users
        if last:
            self._close()

    def retire(self):
        """no new captures; closed when the last one in work has left"""
        with self.lock:
            idle = not self.users and not self.retired
            self.retired = True
        if idle:
            self._close()

    def _close(self):
        async def close():
            try:
                await self.browser.close()
                await self.pw.stop()
            except Exception:  # noqa: BLE001
                pass
            self.loop.call_soon(self.loop.stop)      # after the answer to who waits for this
        if not self.err:
            return asyncio.run_coroutine_threadsafe(close(), self.loop)

    def shot(self, url, png, full_png, timeout, scale=2, width=1920, height=1080, wait_ms=300, js=True, opt=None):
        if not self.ready.wait(120) or self.err:
            raise BrowserDown(self.err or "browser not ready after 120 s")
        fut = asyncio.run_coroutine_threadsafe(
            self._shot(url, png, full_png, timeout, scale, width, height, wait_ms, js, opt or {}), self.loop)
        try:
            return fut.result(timeout + 900)                 # the page timeout is enforced inside; this only waits a free page
        except FutTimeout:
            fut.cancel()
            return {"ok": False, "why": f"hard timeout {timeout} s"}

    async def _shot(self, url, png, full_png, timeout, scale, width, height, wait_ms, js, opt):
        async with self.sem:
            ctx = await self.browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                                                 user_agent=WEB_UA, locale="en-US", java_script_enabled=js)
            await ctx.route(NOISE, lambda route: route.abort())          # ads / trackers / video: never wait on them
            if host.NO_PLAYER:
                await ctx.add_init_script(host.NO_PLAYER)
            page = await ctx.new_page()
            page.set_default_timeout(8000)
            try:
                # the page has `timeout` s to answer; then come up to 10 s for its parts, 12 s for sheets asked again, 15 s for the pictures, 25 s for words further down
                return await asyncio.wait_for(self._do(page, url, png, full_png, timeout, wait_ms, scale, opt), timeout + 65)
            except asyncio.TimeoutError:
                try:                                   # rescue: whatever is on screen now (page JS may be stuck)
                    await asyncio.wait_for(_cdp_shot(page, png), 5)
                    usable = not _flat(png)
                except Exception:  # noqa: BLE001
                    usable = False
                return {"ok": False, "usable": usable, "partial": True, "why": f"hard timeout {timeout} s"}
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "why": str(e).split("\n")[0][:200]}
            finally:
                try:
                    await asyncio.wait_for(ctx.close(), 4)
                except Exception:  # noqa: BLE001
                    pass

    async def _do(self, page, url, png, full_png, timeout, wait_ms, scale, opt):
        """commit, DOM ready, then until its style sheets, fonts and pictures are there (each step bounded); the screenshot is taken at
        the end whatever still loads, and the answer names what is missing"""
        W = web_capture
        t0 = now()
        left = lambda: timeout - (now() - t0)
        cdp = await page.context.new_cdp_session(page)              # CDP screenshots: no wait on web fonts
        parts, do, embed = W.Parts(page, NOISE), W.ahands(page, cdp), bool(W.EMBED.search(url))
        resp = await page.goto(url, wait_until="commit", timeout=max(3000, left() * 0.6 * 1000))
        status = resp.status if resp else None
        try:
            await page.wait_for_load_state("domcontentloaded", timeout=max(500, left() * 1000))
        except Exception:  # noqa: BLE001
            pass
        good, waited = status is None or status < 400, 0.0
        if good:
            waited = await W.afollow(W.settle(parts, embed=embed), do)
        t1 = now()
        clicked = None
        for frame in [page.main_frame] + [f for f in page.frames if f is not page.main_frame][:4]:
            try:
                b = frame.get_by_role("button", name=CONSENT)
                for k in range(min(await b.count(), 3)):
                    if await b.nth(k).is_visible(timeout=500):
                        clicked = (await b.nth(k).inner_text(timeout=1000)).strip()
                        await b.nth(k).click(timeout=1500)
                        break
            except Exception:  # noqa: BLE001
                pass
            if clicked or now() - t1 > 5:
                break
        try:
            await page.keyboard.press("Escape")
            await page.evaluate("""()=>{for(const s of ['#wm-ipp-base','#wm-ipp','#donato','#wm-ipp-print'])
                                         {const e=document.querySelector(s); if(e) e.remove()}}""")
            if not opt.get("raw"):
                await page.evaluate(web_capture.TIDY_JS, opt.get("hide") or [])
        except Exception:  # noqa: BLE001
            pass
        missing, put = {}, 0
        if good:                                                     # the tidy page asks for its late pictures
            waited += await W.afollow(W.settle(parts, max(2.0, W.SETTLE_S - waited), embed), do)
            missing, put = await W.afollow(W.complete(parts), do)
        await page.wait_for_timeout(wait_ms)
        info = await page.evaluate("""()=>{const b=document.body; const t=(b&&b.innerText)||'';
            const ff=b?getComputedStyle(b).fontFamily:''; let css=0;
            for(const s of document.styleSheets){try{css+=s.cssRules.length}catch(e){css+=50}}
            return {title:document.title, text:t.length, head:t.slice(0,3000).toLowerCase(), font:ff, css:css,
                    h:Math.max(document.documentElement.scrollHeight, b?b.scrollHeight:0)}}""")
        Path(png).write_bytes(await do("shot"))
        got, y0, whole, cut, why_not, further = {}, 0, False, None, None, []
        try:
            got = await page.evaluate(web_capture.FIND_JS, opt.get("find") or [])
        except Exception:  # noqa: BLE001
            pass
        if full_png:
            try:
                boxes = got.get("boxes") or {}
                y0, tall = W.part_of(info["h"], scale, boxes, int(opt.get("top") or 0))
                shots = await asyncio.wait_for(W.afollow(W.screens(y0, tall, page.viewport_size["height"]), do), 15)
                W.join_screens(shots, y0, tall, scale, full_png)
                whole, cut = True, W.said_cut(info["h"], y0, tall, scale, boxes)
                low = {k: boxes[k] for k in cut["outside"]} if cut and not opt.get("top") else {}
                if cut:
                    boxes.update({k: None for k in cut["outside"]})
                t2 = now()
                while low and len(further) < 3 and now() - t2 < 15:      # words asked for that stand further down: a picture of their part, in the same visit
                    y, tall = W.part_of(info["h"], scale, low)
                    to = f"{full_png}.{len(further) + 2}.png"
                    W.join_screens(await asyncio.wait_for(W.afollow(W.screens(y, tall, page.viewport_size["height"]), do), 10), y, tall, scale, to)
                    c = W.said_cut(info["h"], y, tall, scale, low)
                    out = set(c["outside"]) if c else set()
                    if len(out) == len(low):
                        break
                    further.append({"full": to, "y0": y, "cut": c, "boxes": {**dict.fromkeys(boxes), **{k: v for k, v in low.items() if k not in out}}})
                    low = {k: v for k, v in low.items() if k in out}
            except Exception as e:  # noqa: BLE001
                if not whole:
                    y0, why_not = 0, f"no picture of the whole page: {type(e).__name__} {e}"[:160]
        found = {"boxes": got.get("boxes"), "column": got.get("column"), "pics": got.get("pics"), "aside": got.get("aside"), "y0": y0, "whole": whole, "further": further}
        flat = _flat(png, 0.6 if embed else 6.0)            # a post is a small card on a wide white page
        wall = any(w in info["head"] for w in WALL)
        few = info["text"] <= (20 if embed else 150)
        unstyled = not embed and (info["css"] < 5 or re.fullmatch(r"\W*(times new roman|times|serif)\W*", (info["font"] or "").lower() or "x") is not None)
        ok = good and not flat and not wall and not few
        return {"ok": ok and not unstyled, "usable": ok, "status": status, "title": info["title"], "text_chars": info["text"],
                "found": found, "blank": flat, "wall": wall, "unstyled": unstyled, "consent": clicked, "secs": round(now() - t0, 1),
                "not_loaded": missing, "asked_again": put, "cut": cut, "no_full": why_not, "waited": round(waited, 1),
                "why": None if ok and not unstyled else ("http %s" % status if not good else
                                                         "blank" if flat else "wall" if wall else
                                                         "unstyled" if unstyled else "no text")}


NOISE = re.compile(r"(doubleclick\.net|googlesyndication|googletagmanager|google-analytics|googletagservices|adservice|"
                   r"scorecardresearch|quantserve|chartbeat|outbrain|taboola|criteo|amazon-adsystem|adnxs|moatads|"
                   r"facebook\.net|connect\.facebook|hotjar|optimizely|newrelic|nr-data|segment\.io|krxd|"
                   r"\.mp4(\?|$)|\.m3u8|\.webm(\?|$))", re.I)


async def _cdp_shot(page, path):
    """what is on screen now, even when the page's own scripts are stuck"""
    Path(path).write_bytes(await web_capture.ahands(page, await page.context.new_cdp_session(page))("shot"))


def _flat(png, least=6.0):
    try:
        from PIL import Image, ImageStat
        im = Image.open(png).convert("L").resize((192, 108))
        return ImageStat.Stat(im).stddev[0] < least
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------------------------------------ engine
STOP = set("the a an and or of to in on for with from by at is are was were be its it this that as how why what who "
           "html htm php www com net org article news story index amp".split())
WB = re.compile(r"^https?://web\.archive\.org/web/(\d{4,14})[a-z_]*/(.+)$")


class Engine:
    def __init__(self, root=CACHE):
        self.store = Store(root)
        self.lanes = {}
        self.llock = threading.Lock()
        self.inflight = {}
        self.ilock = threading.Lock()
        self.pool = ThreadPoolExecutor(1024, thread_name_prefix="q")  # workers mostly sleep on lanes: never let a slow lane starve others
        self.browser = None
        self.block_lock = threading.Lock()
        self.last = now()
        self.counts = {"done": 0, "cached": 0, "dedup": 0, "failed": 0}
        for l, (u, w) in self.store.blocks().items():
            self.lane(l).blocked_until, self.lane(l).why = u, w

    def lane(self, name):
        with self.llock:
            if name not in self.lanes:
                c, s, d = LANES.get(name, SITE_LANE)
                self.lanes[name] = Lane(name, c, s, d, self.store)
                if name in GROUP:
                    g = GROUP[name]
                    if g not in self.lanes:
                        gc, gs, gd = LANES[g]
                        self.lanes[g] = Lane(g, gc, gs, gd, self.store)
                    self.lanes[name].group = self.lanes[g]
            return self.lanes[name]

    # ---- requests
    def submit(self, req, deadline=None):
        self.last = now()
        req = dict(req)
        kind = req.get("kind")
        if kind == "capture":                   # one key per page: http/https, :80 and if_/id_ variants of a snapshot
            req["url"] = _norm_wb(req.get("url", ""))
            req["v"] = VERSION                  # captures of an older version have no boxes and open advert slots
            if req.pop("narrow", None):
                req = {"width": web_capture.NARROW[0], "height": web_capture.NARROW[1], "scale": web_capture.NARROW[2], **req}
            req = {"full": True, "scale": 2, **req}
        if kind in ("window", "sheet") and not re.match(r"https?://", str(req.get("src"))):
            try:                                # a file on disk: another file under the same name is another cut
                st = Path(req["src"]).stat()
                req["stamp"] = f"{st.st_size}|{st.st_mtime_ns}"
            except OSError:
                return {"ok": False, "error": f"no such file: {req.get('src')}"}
        if not hasattr(self, "h_" + str(kind)):
            return {"ok": False, "error": f"unknown kind {kind!r}"}
        key = canon(req)
        if not req.get("fresh"):
            c = self.store.get(key, TTL.get(kind))
            if c is not None:
                self.counts["cached"] += 1
                return {"ok": True, "result": c, "cached": True}
        with self.ilock:
            f = self.inflight.get(key)
            dedup = f is not None
            if not f:
                f = Future()
                self.inflight[key] = f
                self.pool.submit(self._run, key, req, deadline, f)
        if dedup:
            self.counts["dedup"] += 1
        rem = (deadline - now() + 20) if deadline else None
        try:
            res = f.result(timeout=rem)
        except FutTimeout:
            return {"ok": False, "error": "deadline", "missing": True}
        res = dict(res)
        res["dedup"] = dedup
        return res

    def sub(self, req, dl):
        """a request made by a handler: cache, else run inline in this worker (never waits on the pool)"""
        key = canon(req)
        c = self.store.get(key, TTL.get(req["kind"]))
        if c is not None:
            return {"ok": True, "result": c, "cached": True}
        try:
            out = getattr(self, "h_" + req["kind"])(req, dl)
            self.store.put(key, out)
            return {"ok": True, "result": out}
        except (Throttled, Failed) as e:
            return {"ok": False, "error": str(e)}

    def _run(self, key, req, deadline, f):
        t0 = now()
        try:
            out = getattr(self, "h_" + req["kind"])(req, deadline)
            self.store.put(key, out)
            res = {"ok": True, "result": out, "secs": round(now() - t0, 2)}
            self.counts["done"] += 1
        except Deadline as e:
            res = {"ok": False, "error": f"deadline ({e})", "missing": True, "secs": round(now() - t0, 2)}
            self.counts["failed"] += 1
        except Exception as e:  # noqa: BLE001
            res = {"ok": False, "error": f"{type(e).__name__}: {e}"[:400], "secs": round(now() - t0, 2)}
            self.counts["failed"] += 1
        with self.ilock:
            self.inflight.pop(key, None)
        try:
            with open(CACHE / "ledger.jsonl", "a", encoding="utf-8") as lf:
                lf.write(json.dumps({"t": round(t0, 1), "secs": res.get("secs"), "kind": req["kind"], "ok": res["ok"],
                                     "error": res.get("error"), "req": key[:300]}, ensure_ascii=False) + "\n")
        except Exception:  # noqa: BLE001
            pass
        f.set_result(res)

    # ---- http
    def http(self, url, deadline, dest=None, max_mb=900, timeout=40, web=False, lane=None, wait_block=True):
        if refused(url):
            raise Failed(f"refused by rule (YouTube / Pexels / Pixabay / Dailymotion): {url}")
        if re.search(r"(?i)//(cdn\.)?(coverr|mixkit)\.|assets\.mixkit\.|\.(mp4|webm|mov|ogv)(\?|$)", url) and made_by_ai(url):
            raise Failed(f"refused by rule, a generated clip ({made_by_ai(url)}): {url}")
        ln = self.lane(lane or lane_of(url))
        last = None
        for attempt in range(4):
            t0 = ln.acquire(deadline, wait_block)
            try:
                rem = (deadline - now()) if deadline else 600
                req = urllib.request.Request(url, headers={"User-Agent": API_UA, "Accept": "*/*", "Accept-Encoding": "identity"})
                with urllib.request.urlopen(req, timeout=max(5, min(timeout, rem))) as r:
                    ctype = r.headers.get("Content-Type", "")
                    size = int(r.headers.get("Content-Length") or 0)
                    if size and size > max_mb * 1e6:
                        raise Failed(f"{size / 1e6:.0f} MB > {max_mb} MB cap")
                    if dest:
                        part = Path(str(dest) + ".part")
                        n = 0
                        with open(part, "wb") as fo:
                            while True:
                                if deadline and now() > deadline:
                                    raise Deadline(f"download cut at {n / 1e6:.0f} MB")
                                b = r.read(1 << 20)
                                if not b:
                                    break
                                fo.write(b)
                                n += len(b)
                        if size and n < size:
                            raise Failed(f"short read {n}/{size}")
                        os.replace(part, dest)
                        ln.stats["bytes"] += n
                        ln.ok()
                        return {"path": str(dest), "bytes": n, "type": ctype, "final": r.geturl()}
                    data = r.read()
                    ln.stats["bytes"] += len(data)
                busy = self._busy_body(data)
                if busy:
                    ln.backoff(busy[0], busy[1])
                    last = Throttled(busy[1])
                    if not wait_block:
                        break
                    continue
                ln.ok()
                return data
            except urllib.error.HTTPError as e:
                body = b""
                try:
                    body = e.read()[:2000]
                except Exception:  # noqa: BLE001
                    pass
                if e.code in (429, 503) or (e.code == 403 and b"rate" in body.lower()):
                    ra = _retry_after(e.headers.get("Retry-After"), body)
                    ln.backoff(ra, f"HTTP {e.code}")
                    last = Throttled(f"HTTP {e.code} on {ln.name}")
                    if not wait_block:
                        break
                    continue
                ln.stats["errors"] += 1
                if e.code >= 500 and attempt < 2:
                    last = Failed(f"HTTP {e.code}")
                    time.sleep(3 + 5 * attempt)
                    continue
                raise Failed(f"HTTP {e.code} {url[:120]}")
            except (Deadline, Failed):
                raise
            except Exception as e:  # noqa: BLE001  (timeouts, resets)
                ln.stats["errors"] += 1
                last = Failed(f"{type(e).__name__}: {e}")
                if attempt >= 1:
                    break
            finally:
                ln.release(t0)
        raise last or Failed("failed")

    @staticmethod
    def _busy_body(data):
        if not data or len(data) > 4000 or data[:1] not in (b"{", b"<"):
            return None
        s = data[:4000].decode("utf-8", "replace").lower()
        if "too-busy" in s or "too busy" in s or "ratelimited" in s or ("maxlag" in s and '"error"' in s):
            return (20, "too busy")
        if "throttled" in s and "detail" in s:
            return (_retry_after(None, data) or 120, "throttled")
        return None

    def jget(self, url, deadline, **kw):  # noqa: D102
        return json.loads(self.http(url, deadline, **kw))

    # ---- search
    def h_search(self, r, dl):
        prov = r.get("provider", "images")
        order = {"commons": ["commons", "commons_cat", "openverse"], "openverse": ["openverse", "commons", "commons_cat"],
                 "images": ["commons", "commons_cat", "openverse", "flickr"], "archive": ["archive"], "nasa": ["nasa"]}.get(prov, [prov])
        errs = []
        for p in order:
            try:
                res = getattr(self, "s_" + p)(r["q"], int(r.get("n", 20)), bool(r.get("video")), dl)
                res = [c for c in res if not made_by_ai(c.get("url"), c.get("page"), c.get("title"), c.get("description"), c.get("author"), c.get("categories"))]
                return {"provider": p, "fallback_from": prov if p != order[0] else None, "results": res, "errors": errs}
            except (Throttled, Failed) as e:
                errs.append(f"{p}: {e}")
        raise Failed("; ".join(errs))

    def s_commons(self, q, n, video, dl):
        sr = q + (" filetype:video" if video else "")
        u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrsearch": sr, "gsrnamespace": 6,
            "gsrlimit": min(n, 50), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 2560,
            "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|DateTimeOriginal|Categories"})
        d = self.jget(u, dl, lane="commons-search", wait_block=False)
        if "error" in d:
            raise Failed(d["error"].get("code", "error"))
        pages = sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
        return [_ii(p) for p in pages if p.get("imageinfo")]

    def s_commons_cat(self, q, n, video, dl):
        """no full-text search (CirrusSearch "too busy"): the matching Commons category, else the images of the
        matching Wikipedia article. Both use title lookups (completion index), a different, lighter backend."""
        api = "https://commons.wikimedia.org/w/api.php?"
        o = self.jget(api + urllib.parse.urlencode({"action": "opensearch", "search": q, "namespace": 14, "limit": 2,
                                                     "format": "json"}), dl)
        titles = []
        for cat in (o[1] if len(o) > 1 else [])[:2]:
            d = self.jget(api + urllib.parse.urlencode({"action": "query", "format": "json", "list": "categorymembers",
                                                         "cmtitle": cat, "cmtype": "file", "cmlimit": min(n, 50)}), dl)
            titles += [x["title"] for x in d.get("query", {}).get("categorymembers", [])]
        if not titles:
            w = self.jget("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "opensearch", "search": q, "namespace": 0, "limit": 1, "format": "json"}), dl)
            if len(w) > 1 and w[1]:
                d = self.jget("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                    {"action": "query", "format": "json", "prop": "images", "titles": w[1][0], "imlimit": 50}), dl)
                for p in d.get("query", {}).get("pages", {}).values():
                    titles += [x["title"] for x in p.get("images", []) if re.search(r"\.(jpe?g|png|tiff?|webm|ogv)$", x["title"], re.I)]
        if video:
            titles = [t for t in titles if re.search(r"\.(webm|ogv|mpe?g|mp4)$", t, re.I)]
        if not titles:
            raise Failed("no category / article images")
        info = self.h_info({"titles": titles[:n]}, dl)
        return [v for v in info.values() if not v.get("missing")]

    def s_openverse(self, q, n, video, dl):
        if video:
            raise Failed("openverse: images only here")
        u = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": q, "page_size": min(n, 20)})
        d = self.jget(u, dl, wait_block=False)
        return [{"title": x.get("title"), "url": x.get("url"), "page": x.get("foreign_landing_url"),
                 "w": x.get("width"), "h": x.get("height"), "source": x.get("source"),
                 "license": f"CC {x.get('license', '').upper()} {x.get('license_version') or ''}".strip(),
                 "author": x.get("creator")} for x in d.get("results", [])]

    def s_flickr(self, q, n, video, dl):
        """Flickr's own search page with its licence filter; without an account a picture has 1024 px at most"""
        if video:
            raise Failed("flickr: photos only here")
        t = self.http("https://www.flickr.com/search/?" + urllib.parse.urlencode({"text": q, "license": ",".join(map(str, FLICKR))}), dl, wait_block=False).decode("utf-8", "replace")
        out, seen = [], set()
        for m in re.finditer(r'\{"_flickrModelRegistry":"photo-lite-models"', t):
            try:
                o = json.JSONDecoder().raw_decode(t[m.start():])[0]
                S = sorted((x["data"] for x in o["sizes"]["data"].values()), key=lambda x: int(x["width"]))
                lic, who = FLICKR[int(o["license"])], o.get("pathAlias") or o["ownerNsid"]
            except (ValueError, KeyError, TypeError):
                continue
            if S and o["id"] not in seen:
                seen.add(o["id"])
                small = next((x for x in S if int(x["width"]) >= 320), S[-1])
                out.append({"title": o.get("title"), "url": "https:" + S[-1]["displayUrl"], "thumb": "https:" + small["displayUrl"], "page": f"https://www.flickr.com/photos/{who}/{o['id']}/",
                            "w": int(S[-1]["width"]), "h": int(S[-1]["height"]), "source": "flickr", "license": lic, "author": o.get("realname") or o.get("username")})
        if not out:
            raise Failed("flickr: nothing (it wants every word: ask with fewer)")
        return out[:n]

    def s_archive(self, q, n, video, dl):
        if video and "mediatype" not in q:
            q = f"({q}) AND mediatype:movies"
        u = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(
            [("q", q)] + [("fl[]", f) for f in ("identifier", "title", "date", "downloads", "mediatype", "licenseurl")] +
            [("rows", min(n, 100)), ("output", "json")])
        d = self.jget(u, dl)
        return [{"id": x["identifier"], "title": x.get("title"), "date": x.get("date"), "mediatype": x.get("mediatype"),
                 "downloads": x.get("downloads"), "license": x.get("licenseurl"),
                 "page": "https://archive.org/details/" + x["identifier"]} for x in d.get("response", {}).get("docs", [])]

    def s_nasa(self, q, n, video, dl):
        u = "https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": q, "media_type": "video" if video else "image"})
        d = self.jget(u, dl)
        out = []
        for it in d.get("collection", {}).get("items", [])[:n]:
            m = (it.get("data") or [{}])[0]
            out.append({"id": m.get("nasa_id"), "title": m.get("title"), "date": m.get("date_created"),
                        "page": f"https://images.nasa.gov/details/{m.get('nasa_id')}", "manifest": it.get("href"),
                        "license": "NASA (public domain, check the item)"})
        return out

    # ---- archive.org item
    def h_meta(self, r, dl):
        d = self.jget("https://archive.org/metadata/" + urllib.parse.quote(r["id"]), dl)
        if not d:
            raise Failed("no such item")
        m = d.get("metadata", {})
        files = []
        for f in d.get("files", []):
            nm = f.get("name", "")
            if nm.lower().endswith((".mp4", ".webm", ".mkv", ".mov", ".m4v", ".ogv", ".mpeg", ".avi", ".jpg", ".png", ".mp3", ".wav")):
                files.append({"name": nm, "size": int(f.get("size") or 0), "length": f.get("length"),
                              "w": f.get("width"), "h": f.get("height"), "format": f.get("format"),
                              "url": f"https://archive.org/download/{r['id']}/{urllib.parse.quote(nm)}"})
        desc = m.get("description", "")
        return {"id": r["id"], "title": m.get("title"), "date": m.get("date"), "license": m.get("licenseurl"),
                "description": re.sub(r"<[^>]+>", " ", " ".join(desc) if isinstance(desc, list) else str(desc))[:800],
                "files": files}

    # ---- Commons file info (batched, cached per title)
    def h_info(self, r, dl):
        titles = [_ftitle(t) for t in r["titles"]]
        out, todo = {}, []
        w = int(r.get("width", 2560))
        for t in titles:
            c = self.store.get(f"info1|{w}|{t}", TTL["info"])
            if c is not None:
                out[t] = c
            else:
                todo.append(t)
        for i in range(0, len(todo), 50):
            part = todo[i:i + 50]
            u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
                "action": "query", "format": "json", "prop": "imageinfo", "titles": "|".join(part),
                "iiprop": "url|size|mime|extmetadata", "iiurlwidth": w,
                "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|DateTimeOriginal|Categories"})
            d = self.jget(u, dl)
            norm = {x["to"]: x["from"] for x in d.get("query", {}).get("normalized", [])}
            for p in d.get("query", {}).get("pages", {}).values():
                t = norm.get(p.get("title"), p.get("title"))
                v = _ii(p) if p.get("imageinfo") else {"title": p.get("title"), "missing": True}
                out[t] = v
                self.store.put(f"info1|{w}|{t}", v)
        return out

    def h_cat(self, r, dl):
        u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "list": "categorymembers", "cmtype": "file|subcat",
            "cmtitle": "Category:" + r["category"].replace("Category:", ""), "cmlimit": min(int(r.get("n", 200)), 500)})
        d = self.jget(u, dl)
        mem = [x["title"] for x in d.get("query", {}).get("categorymembers", [])]
        return {"files": [m for m in mem if m.startswith("File:")], "subcats": [m for m in mem if m.startswith("Category:")]}

    # ---- files
    def h_fetch(self, r, dl):
        url = r["url"]
        ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
        ext = ext if re.fullmatch(r"\.[a-z0-9]{1,5}", ext or "") else ".bin"
        dest = self.store.file("fetch|" + url, ext)
        if dest.exists():
            return {"path": str(dest), "bytes": dest.stat().st_size}
        web = not (lane_of(url) in ("wikimedia", "archive-api", "archive-dl", "openverse", "nasa"))
        return self.http(url, dl, dest=dest, max_mb=float(r.get("max_mb", 900)), timeout=60, web=web)

    # ---- Wayback
    def h_wayback(self, r, dl):
        q = {"url": r["url"]}
        if r.get("when"):
            q["timestamp"] = r["when"]
        d = self.jget("https://archive.org/wayback/available?" + urllib.parse.urlencode(q), dl, timeout=45)
        s = (d.get("archived_snapshots") or {}).get("closest")
        if not s or not s.get("available"):
            return {"snapshot": None}
        return {"snapshot": s["url"].replace("http://", "https://", 1), "timestamp": s.get("timestamp"), "status": s.get("status")}

    def h_cdx(self, r, dl):
        q = [("url", r["url"]), ("output", "json"), ("fl", "timestamp,original,statuscode,length"),
             ("filter", "statuscode:200"), ("collapse", "timestamp:8"), ("limit", int(r.get("limit", 25)))]
        for k in ("from", "to"):
            if r.get(k):
                q.append((k, r[k]))
        if r.get("match"):
            q.append(("matchType", r["match"]))
        raw = self.http("https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(q), dl, timeout=60)
        rows = json.loads(raw or b"[]") if raw.strip() else []
        return {"captures": [dict(zip(rows[0], x)) for x in rows[1:]] if rows else []}

    def open_browser(self):
        """the browser for a page now: started, or started again, when there is none to use"""
        if self.browser is None or self.browser.stale():
            with self.block_lock:
                old = self.browser
                if old is None or old.stale():
                    self.browser = Browser(pages())
                    if old:
                        old.retire()
        return self.browser

    def close_idle(self):
        """no page for BROWSER_IDLE s: the browser closes, the server stays (its lanes and pauses), the next page opens one"""
        b = self.browser
        if b and b.ready.is_set() and not b.err and not b.retired and not b.users and now() - b.left > BROWSER_IDLE:
            log("browser idle: closing it")
            b.retire()

    def shot(self, *a, **k):
        """in the current browser, held until the page is done. One retired meanwhile is refused, and another is opened"""
        while True:
            b = self.open_browser()
            if b.enter():
                try:
                    return b.shot(*a, **k)
                finally:
                    b.leave()

    # ---- page capture with fallback
    def h_capture(self, r, dl):
        url = r["url"]
        if refused(url):
            raise Failed("refused by rule")
        self.open_browser()
        key = canon({k: v for k, v in r.items() if k in ("url", "when", "full", "scale", "v", "width", "height", "find", "hide", "raw", "top")})
        png, full = self.store.file("cap|" + key, ".png"), self.store.file("capfull|" + key, ".png")
        m = WB.match(url)
        orig, snap_ts = (m.group(2), m.group(1)) if m else (url, None)
        order = r.get("order") or (["live"] if web_capture.EMBED.search(url) else ["live", "wayback", "alt"] if r.get("live_first") else ["wayback", "live", "alt"])
        tries, best = [], None
        t_wb, t_live = float(r.get("timeout_wayback", 35)), float(r.get("timeout_live", 25))
        budget = float(r.get("budget", 45))                          # page-load seconds for the whole chain
        spent = [0.0]

        def attempt(u, route, lane, tmo, js=True):
            nonlocal best
            if budget - spent[0] < 10:
                raise Failed("capture budget used up")
            if dl and dl - now() < 12:
                raise Deadline("film cap reached")
            tmo = min(tmo, budget - spent[0], (dl - now() - 4) if dl else 1e9)
            ln = self.lane(lane)
            t0 = ln.acquire(dl)
            ts = now()
            try:
                res = self.shot(u, str(png), str(full) if r.get("full", True) else None, tmo,
                                        scale=float(r.get("scale", 2)), js=js, width=int(r.get("width", 1920)),
                                        height=int(r.get("height", 1080)), opt=r)
            finally:
                ln.release(t0)
                spent[0] += now() - ts
            res.update({"route": route + ("" if js else " (no JS)"), "url": u})
            if res.get("status") == 429:                         # the site (often Wayback) rate-limits us: back off
                ln.backoff(None, "HTTP 429 on a page load")
                tries.append({"route": res["route"], "url": u, "ok": False, "why": "HTTP 429"})
                raise Throttled(f"{lane} answered 429")
            tries.append({k: res.get(k) for k in ("route", "url", "ok", "why", "secs", "title")})
            if res.get("ok"):
                return res
            if res.get("usable") and best is None:             # unstyled but readable: keep as last resort
                keep = Path(str(png) + ".best.png")
                shutil.copyfile(png, keep)
                if full.exists():
                    shutil.copyfile(full, Path(str(full) + ".best.png"))
                best = dict(res, path=str(keep), full=str(full) + ".best.png" if full.exists() else None)
            return None

        def ask(req, secs):
            """a lookup that may not eat the page's own time"""
            try:
                return self.sub(req, min(dl or 1e12, now() + secs)).get("result")
            except Deadline:
                return None

        def finish(res, one, whole, part=None):
            """close the empty bands, give the boxes in pixels of the picture they belong to; part: a picture from further down the page"""
            f, sc = {**(res.get("found") or {}), **(part or {})}, float(r.get("scale", 2))
            big = whole if whole and f.get("whole") and Path(whole).exists() else None
            row, y0 = None, f.get("y0", 0) if big else 0
            if big and not r.get("raw") and not web_capture.EMBED.search(r["url"]):      # (an embed is one small card on an empty page: all of it stays)
                try:
                    row = web_capture.close_gaps(big, sc, [(a - y0, b - y0) for a, b in f.get("pics") or []])
                    if row and not y0 and one:                        # the first screen of the tidy page
                        from PIL import Image
                        with Image.open(big) as im:
                            im.crop((0, 0, im.width, min(im.height, int(r.get("height", 1080) * sc)))).save(one, format="PNG", compress_level=3)
                except Exception as e:  # noqa: BLE001
                    log(f"close_gaps: {e}")
            boxes = web_capture.boxes_px(f.get("boxes") or {}, sc, y0, row)
            tall = (f.get("cut") or res.get("cut") or {}).get("to", 1e9)
            aside = web_capture.boxes_px({"": [b for b in f.get("aside") or [] if y0 <= b[1] and b[1] + b[3] <= tall]}, sc, y0, row)[""]
            return {"scale": sc, "boxes_in": "full" if big else "path", "boxes": boxes, "missing": [k for k, v in boxes.items() if not v], "aside": aside,
                    "column": {k: [round(x * sc) for x in v] for k, v in (f.get("column") or {}).items()}}

        def parts(res):
            """the pictures of the words further down, each with its boxes"""
            return [{"full": p["full"], "cut": p["cut"], **finish(res, None, p["full"], p)} for p in (res.get("found") or {}).get("further") or []]

        def done(res):
            return {"parts": parts(res), **finish(res, str(png), str(full) if r.get("full", True) else None),
                    "path": str(png), "full": str(full) if full.exists() else None, "route": res["route"],
                    "used_url": res["url"], "title": res.get("title"), "status": res.get("status"),
                    "consent": res.get("consent"), "tries": tries, **more(res)}

        def more(res):
            """what is not in the picture, for the one who uses it"""
            out = {k: res[k] for k in ("not_loaded", "asked_again", "cut", "no_full") if res.get(k)}
            if str(res.get("route")).startswith("alt"):              # the same story from another outlet: nobody may take it for the page of the record
                out["warning"] = f"ANOTHER PAGE, not the one asked for: {res['url']}"
            return out

        for route in order:
            try:
                if route == "wayback":
                    stamps = [snap_ts] if snap_ts else []
                    if not stamps:
                        w = ask({"kind": "wayback", "url": orig, "when": r.get("when")}, 12)
                        if w is None:                                 # the lookup is slow: the archive itself goes to the closest date
                            stamps.append(str(r.get("when") or time.strftime("%Y")))
                        elif w.get("snapshot"):
                            stamps.append(WB.match(w["snapshot"]).group(1))
                    tried = 0
                    for k in range(2):
                        if k and budget - spent[0] < 45:                     # keep the rest for the live page
                            break
                        if k == len(stamps) and stamps:                      # first one(s) failed: other captures
                            caps = [x["timestamp"] for x in (ask({"kind": "cdx", "url": orig, "limit": 40}, 12) or {}).get("captures", [])]
                            target = int((r.get("when") or stamps[0])[:8].ljust(8, "0"))
                            caps = sorted((x for x in caps if x not in stamps), key=lambda x: abs(int(x[:8]) - target))
                            stamps += caps[:2]
                        if k >= len(stamps):
                            break
                        wu = f"https://web.archive.org/web/{stamps[k]}if_/{orig}"
                        # archived pages are mostly server-rendered and their old scripts hang: plain HTML first
                        # (Reuters 2014: 13 s without JS, 29-40 s with), JS only when that shows no article
                        res = attempt(wu, "wayback", "wayback-page", 20, js=False)
                        if res:
                            return done(res)
                        why = str(tries[-1].get("why"))
                        if "unstyled" not in why and "timeout" not in why.lower():      # it answered: its scripts may bring the text
                            res = attempt(wu, "wayback", "wayback-page", max(12, min(t_wb, budget - spent[0] - 18)))
                            if res:
                                return done(res)
                        tried += 1
                elif route == "live" and "web.archive.org" not in orig:
                    res = attempt(orig, "live", lane_of(orig), t_live)
                    if res:
                        return done(res)
                elif route == "alt":
                    alts = list(r.get("alts") or [])
                    if not alts:
                        a = self.sub({"kind": "alts", "url": orig, "story": r.get("story", "")}, dl)
                        alts = [x["url"] for x in (a.get("result") or {}).get("alts", [])]
                    for au in alts[:3]:
                        res = attempt(au, "alt", lane_of(au), t_live)
                        if res:
                            return done(res)
                        s = (ask({"kind": "wayback", "url": au}, 12) or {}).get("snapshot")
                        if s:
                            res = attempt(re.sub(r"/web/(\d+)/", r"/web/\1if_/", s), "alt-wayback", "wayback-page", t_wb)
                            if res:
                                return done(res)
            except (Throttled, Failed) as e:
                tries.append({"route": route, "ok": False, "why": str(e)[:200]})
            except Deadline:
                break
        if best:
            return {"parts": parts(best), **finish(best, best["path"], best.get("full")), "path": best["path"], "full": best.get("full"), "route": best["route"] + " (unstyled)",
                    "used_url": best["url"], "title": best.get("title"), "tries": tries, **more(best), "warning": "unstyled page" + (f"; {w}" if (w := more(best).get("warning")) else "")}
        raise Failed("no usable capture: " + "; ".join(f"{t['route']}:{t.get('why')}" for t in tries))

    def h_alts(self, r, dl):
        """the same story from other outlets: news links cited by the Wikipedia articles that match the story words"""
        words = _words(r.get("story") or "") or _words(urllib.parse.urlparse(r["url"]).path)
        if not words:
            return {"alts": [], "why": "no story words"}
        bad = re.sub(r"^www\.", "", host_of(r["url"]))
        bad = ".".join(bad.split(".")[-2:])                        # same outlet on another subdomain is not an alt
        need = max(3, round(0.5 * len(set(words))))
        outlet = set(_words(host_of(r["url"]).replace(".", " ")))
        core = [w for w in words if w not in outlet] or words
        titles = []
        for q in dict.fromkeys((" ".join(core[:8]), " ".join(core[-3:]))):          # whole story, then its subject
            d = self.jget("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"}), dl)
            titles += [x["title"] for x in d.get("query", {}).get("search", []) if x["title"] not in titles]
        for subj in re.findall(r"\b([A-Z][\w'.-]+(?:\s+[A-Z][\w'.-]+)+)", r.get("story") or "")[:2]:   # "Google Glass"
            o = self.jget("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "opensearch", "search": subj, "limit": 1, "namespace": 0, "format": "json"}), dl)
            if len(o) > 1 and o[1] and o[1][0] not in titles:
                titles.insert(0, o[1][0])
        titles = titles[:5]
        subj_words = set(_words(" ".join(re.findall(r"\b([A-Z][\w'.-]+(?:\s+[A-Z][\w'.-]+)+)", r.get("story") or ""))))
        cands = {}
        for t in titles:
            e = self.jget("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "query", "prop": "extlinks", "titles": t, "ellimit": 500, "format": "json"}), dl)
            for p in e.get("query", {}).get("pages", {}).values():
                for x in p.get("extlinks", []):
                    u = x.get("*") or x.get("url") or ""
                    h = re.sub(r"^www\.", "", host_of(u))
                    if not u.startswith("http") or not h or h.endswith(bad) or refused(u) or any(
                            s in h for s in ("archive.org", "wikipedia", "wikimedia", "doi.org", "books.google", "worldcat", "jstor")):
                        continue
                    hit = set(words) & set(_words(urllib.parse.urlparse(u).path))
                    score = len(hit)
                    if score >= need and len(hit - subj_words) >= 2:            # same story, not just same subject
                        cands[u] = max(cands.get(u, 0), score)
        alts = sorted(cands.items(), key=lambda kv: -kv[1])[:6]
        return {"alts": [{"url": u, "score": s} for u, s in alts], "articles": titles}

    # ---- footage windows: cut + vet (scdet + strip), on the cpu lane at low priority
    def h_window(self, r, dl):
        src, ss, t = r["src"], float(r["ss"]), float(r["t"])
        key = canon({k: r.get(k) for k in ("src", "ss", "t", "vf", "stamp")})
        out, strip = self.store.file("win|" + key, ".mp4"), self.store.file("winstrip|" + key, ".jpg")
        local = src
        if re.match(r"https?://", src):
            remote = bool(r.get("remote"))
            if not remote:
                try:
                    local = self.h_fetch({"url": src, "max_mb": r.get("max_mb", 400)}, dl)["path"]
                except Failed as e:
                    if "MB cap" not in str(e):
                        raise
                    remote = True
            if remote:                                  # ffmpeg reads only the window (HTTP range), from the final host
                ln_ = self.lane(lane_of(src))
                t1 = ln_.acquire(dl)
                try:
                    rq = urllib.request.Request(src, method="HEAD", headers={"User-Agent": API_UA})
                    with urllib.request.urlopen(rq, timeout=30) as hr:
                        local = hr.geturl()
                except Exception:  # noqa: BLE001
                    local = src
                finally:
                    ln_.release(t1)
        web = local.startswith("http")
        ln = self.lane("cpu" if web else "local")
        t0 = ln.acquire(dl) if web else ln.acquire_local(dl)
        try:
            vf = ",".join(x for x in ((r.get("vf") or "").strip(" ,"), "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,setsar=1") if x)
            net = ["-reconnect", "1", "-reconnect_streamed", "1", "-rw_timeout", "30000000"] if web else []
            thr = [] if web else ["-threads", str(cut_threads())]
            enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "15", "-pix_fmt", "yuv420p", *thr, str(out)]
            cuts, vet = [], bool(r.get("vet", True))
            head = ["ffmpeg", "-nostdin", "-v", "error", "-y", *thr, "-ss", f"{ss}", "-t", f"{t}"] + net + ["-i", local, "-an"]
            if vet:                                 # one reading of the source for the cut, its hard cuts and its strip
                p = _run(head + ["-filter_complex", f"[0:v:0]{vf},split=3[a][b][c];[b]scdet=threshold=10,metadata=print:file=-[s];[c]fps=2,scale=320:-1,tile=6x1[t]",
                                 "-map", "[a]", *enc, "-map", "[s]", "-f", "null", "-", "-map", "[t]", "-frames:v", "1", str(strip)], dl)
                cuts = [float(x) for x in re.findall(r"lavfi\.scd\.time=([\d.]+)", p.stdout + p.stderr)]
            else:
                _run(head + ["-vf", vf, *enc], dl)
        finally:
            ln.release(t0) if web else ln.release_local(t0)
        return {"path": str(out), "strip": str(strip) if strip.exists() else None, "cuts": cuts,
                "clean": not [c for c in cuts if 0.04 < c < t - 0.04]}

    def h_sheet(self, r, dl):
        src = r["src"]
        key = canon({k: r.get(k) for k in ("src", "n", "times", "stamp")})
        out = self.store.file("sheet|" + key, ".jpg")
        times = r.get("times")
        local = src
        remote = bool(re.match(r"https?://", src))
        m = re.match(r"https?://(?:www\.)?archive\.org/download/([^/]+)/", src)
        if m:                                   # archive.org derives frames (<id>.thumbs/<id>_<seconds>.jpg): no video seek
            meta = self.sub({"kind": "meta", "id": m.group(1)}, dl)
            th = sorted(((int(re.search(r"_(\d+)\.jpg$", f["name"]).group(1)), f["url"])
                         for f in (meta.get("result") or {}).get("files", [])
                         if f.get("format") == "Thumbnail" and re.search(r"_(\d+)\.jpg$", f["name"])))
            if len(th) >= 4:
                if times:
                    pick = [min(th, key=lambda x: abs(x[0] - float(tt))) for tt in times]
                else:
                    n = int(r.get("n", 24))
                    pick = [th[round(i * (len(th) - 1) / max(1, n - 1))] for i in range(min(n, len(th)))]
                from PIL import Image, ImageDraw
                ims = []
                with ThreadPoolExecutor(6) as tp:                  # the archive-dl lane still caps the connections
                    paths = list(tp.map(lambda pu: self.h_fetch({"url": pu[1]}, dl)["path"], list(dict.fromkeys(pick))))
                for (sec_, u), pth in zip(dict.fromkeys(pick), paths):
                    im = Image.open(pth).convert("RGB")
                    im = im.resize((320, max(1, round(im.height * 320 / im.width))))
                    ImageDraw.Draw(im).text((4, 4), f"{sec_}s", fill=(255, 255, 0))
                    ims.append(im)
                cols = 8
                rows_ = (len(ims) + cols - 1) // cols
                h = max(i.height for i in ims)
                sheet = Image.new("RGB", (320 * cols, h * rows_))
                for i, im in enumerate(ims):
                    sheet.paste(im, ((i % cols) * 320, (i // cols) * h))
                sheet.save(out, quality=88)
                return {"path": str(out), "from": "archive.org thumbs", "frames": [p_[0] for p_ in dict.fromkeys(pick)]}
        if remote and not times:
            local = self.h_fetch({"url": src}, dl)["path"]
            remote = False
        ln = self.lane("local" if not remote else "archive-dl" if lane_of(src) == "archive-dl" else "cpu")
        t0 = ln.acquire(dl) if remote else ln.acquire_local(dl)
        try:
            if times:
                tmp = Path(str(out) + "_f")
                tmp.mkdir(exist_ok=True)
                for i, tt in enumerate(times):
                    if dl and now() > dl:
                        raise Deadline("sheet")
                    _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(tt), "-i", local, "-frames:v", "1",
                          "-vf", "scale=320:-1", str(tmp / f"{i:04d}.jpg")], dl)
                cols = 8
                _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(tmp / "%04d.jpg"), "-vf",
                      f"tile={cols}x{(len(times) + cols - 1) // cols}", "-frames:v", "1", str(out)], dl)
            else:
                n = int(r.get("n", 24))
                d = float(_run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", local], dl).stdout or 1)
                _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", local, "-vf",
                      f"fps={n / max(d, 1):.5f},scale=320:-1,tile=8x{(n + 7) // 8}", "-frames:v", "1", str(out)], dl)
        finally:
            ln.release(t0) if remote else ln.release_local(t0)
        return {"path": str(out)}

    def status(self):
        return {"pid": os.getpid(), "version": VERSION, "hidden": True, "port": PORT, "cache": str(CACHE), "inflight": len(self.inflight), "counts": self.counts,
                "lanes": {n: dict(l.stats, blocked_s=round(max(0, l.blocked_until - now())), why=l.why)
                          for n, l in sorted(self.lanes.items())}}


def _run(cmd, dl):
    """ffmpeg / ffprobe; the server applied priority.apply('below'), so children start below normal, unthrottled"""
    tmo = max(10, dl - now()) if dl else 1800
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=tmo, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise Failed((p.stderr or "")[-300:])
    return p


def _retry_after(h, body):
    if h:
        try:
            return float(h)
        except ValueError:
            pass
    m = re.search(rb"available in (\d+) seconds", body or b"")
    return float(m.group(1)) if m else None


def _ftitle(t):
    t = urllib.parse.unquote(t).replace("_", " ").strip()
    return t if t.lower().startswith("file:") else "File:" + t


def _ii(p):
    ii = p["imageinfo"][0]
    m = ii.get("extmetadata", {})
    g = lambda k: re.sub(r"<[^>]+>", "", str((m.get(k) or {}).get("value", ""))).strip()
    return {"title": p.get("title"), "page": ii.get("descriptionurl"), "url": ii.get("url"), "thumb": ii.get("thumburl"),
            "w": ii.get("width"), "h": ii.get("height"), "mime": ii.get("mime"), "license": g("LicenseShortName"),
            "author": g("Artist")[:120], "description": g("ImageDescription")[:300], "categories": g("Categories")[:400], "date": g("DateTimeOriginal")}


def _norm_wb(u):
    m = WB.match(u)
    if not m:
        return u
    inner = re.sub(r"^(https?://[^/:]+):80/", lambda x: x.group(1) + "/", m.group(2))
    return f"https://web.archive.org/web/{m.group(1)}/{inner}"


def _words(s):
    return [w for w in re.split(r"[^a-z0-9]+", urllib.parse.unquote(s).lower()) if len(w) > 2 and w not in STOP and not w.isdigit()]


# ------------------------------------------------------------------------------------------------ server / client
ENGINE = None


def _handler():
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"            # more than one request on a connection: see _ask

        def log_message(self, *a):
            pass

        def _send(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path.startswith("/status"):
                self._send({**ENGINE.status(), "port": self.server.server_address[1], "queue_id": QUEUE_ID})
            elif self.path.startswith("/stop"):
                self._send({"stopping": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            else:
                self._send({"error": "unknown"}, 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            self._send(ENGINE.submit(body.get("req", {}), body.get("deadline")))
    return Handler


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)   # this computer only, whatever answers


def _who(port):
    """who listens there: "ours", the server of this cache folder; "older", one on the same folder from before servers said
    so (an earlier version of this skill, or another copy of it); "silent", maybe one of them; "other", another program; None, nobody"""
    try:
        with _LOCAL.open(f"http://127.0.0.1:{port}/status", timeout=3) as r:
            s = json.loads(r.read(1 << 20))
        if s.get("queue_id"):
            return "ours" if s["queue_id"] == QUEUE_ID else "other"
        return "older" if "lanes" in s and Path(s["cache"]).resolve() == CACHE.resolve() else "other"
    except urllib.error.HTTPError:
        return "other"
    except (urllib.error.URLError, OSError) as e:
        if isinstance(getattr(e, "reason", e), ConnectionRefusedError):
            return None
    except Exception:  # noqa: BLE001
        return "other"
    return "silent" if port == _recorded() else "other"  # no answer in time: maybe a busy server, if one was last started there


def _recorded():
    """the port the last server of this folder wrote down, also one before the lock that was given a port of its own"""
    try:
        return int(json.loads((CACHE / "server.json").read_text(encoding="utf-8"))["port"])
    except Exception:  # noqa: BLE001
        return PORT


def _port():
    """where our server is. Asked before every request: a port is no proof of who listens on it. Beside an older server on our
    folder nothing is sent: two double the pace each site allows and write the same files. Only the port itself keeps such
    a server from starting (it can't have ours), so we never move to another one. One that was given another port by hand
    is seen once it wrote that down; it can still start between this look and the request, and nothing here prevents that"""
    for p in dict.fromkeys([_recorded(), PORT]):         # the last one started first: every server writes that down
        who = _who(p)
        if who == "silent":
            who = _who(p)
        if who == "ours":
            return p
        if who == "older":
            raise Failed(f"source_queue: another source_queue server (port {p}) works in {CACHE}, started by another copy of this "
                         "skill. Nothing was sent to it and it was not stopped. It leaves by itself an hour after its "
                         "last request: try again then.")
        if who == "other" and p == PORT:
            raise Failed(f"source_queue: another program uses port {PORT}. Nothing was sent to it. Quit it, or put VSR_QUEUE_PORT="
                         "<a free port> in front of every source_queue command.")
        if who == "silent":
            raise Failed(f"source_queue: the server on port {p} does not answer. Nothing was sent to it. Try again in a minute; if no "
                         f"source_queue runs on this computer, another program has that port: delete {CACHE / 'server.json'}")
    raise urllib.error.URLError("our source_queue server is not running")


def _ask(path, body=None, timeout=2):
    """our server's answer. It says who it is on the same connection that then carries the request, so what is sent can't
    end up with another program that has the port since. URLError: nothing was sent"""
    c = http.client.HTTPConnection("127.0.0.1", _port(), timeout=5)
    try:
        try:
            c.request("GET", "/status")
            if json.loads(c.getresponse().read()).get("queue_id") != QUEUE_ID:
                raise ValueError("not our server")
            c.auto_open = 0                  # never a new connection for the request
            c.sock.settimeout(timeout)
        except (OSError, ValueError, AttributeError, http.client.HTTPException) as e:
            raise urllib.error.URLError(e)
        c.request("POST" if body else "GET", path, body, {"Content-Type": "application/json"} if body else {})
        return json.loads(c.getresponse().read())
    finally:
        c.close()


def _only_one():
    """the open lock file, for the one server of this cache folder (lanes and de-duplication live in one process, and two
    would write the same .part files), else None. The system drops the lock when the process has ended, however it ended,
    so nothing is left to clean up after a crash; until then its downloads may still be running"""
    f = open(CACHE / "server.lock", "a+b")
    for _ in range(40):                      # one that is on its way out holds it a moment longer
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
            if _who(PORT) == "ours":  # another client's start was first
                break
            time.sleep(0.25)
    else:
        print("source_queue: another server still works in", CACHE, "- try again when it is done", flush=True)
    f.close()
    return None


from http.server import ThreadingHTTPServer  # noqa: E402


class _Httpd(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"    # start again right after the last one. Two on 127.0.0.1 are refused all the
    # same, but on Windows not with this set. (macOS lets a program on 0.0.0.0 have the number too: _ask tells them apart.)
    request_queue_size = 128

    def server_bind(self):
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def _listen():
    for _ in range(20):
        try:
            _port()                          # Failed: an older server, or another program on the port
        except urllib.error.URLError:
            pass
        try:
            return _Httpd(("127.0.0.1", PORT), _handler())
        except OSError:                      # taken since the look, or not free yet after the last server
            time.sleep(0.5)
    raise Failed(f"source_queue: port {PORT} is not free")


def serve(_a=None):
    global ENGINE
    CACHE.mkdir(parents=True, exist_ok=True)
    global LOCK                              # never closed here: held until this process is gone
    LOCK = _only_one()
    if not LOCK:
        return
    if priority:
        priority.apply("below")                 # for its children: ffmpeg, the browser
        if os.name == "nt":                     # the server itself only waits and copies: below normal it starves on a busy machine and
            import ctypes                       # every builder with it (its start took over two minutes, the callers gave up after 15 s)
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x20)
    from http.server import ThreadingHTTPServer
    ENGINE = Engine(CACHE)
    httpd = _listen()
    port = httpd.server_address[1]
    httpd.daemon_threads = True
    (CACHE / "server.json").write_text(json.dumps({"pid": os.getpid(), "port": port, "started": now()}), encoding="utf-8")
    log(f"server up pid {os.getpid()} port {port}")

    app = host.owner()

    def idle():
        while True:
            time.sleep(5)
            if host.gone(app):
                log("the app has quit: closing")
                try:
                    ENGINE.browser._close().result(5)
                except Exception:  # noqa: BLE001  (none open, or it was on its way out)
                    pass
                os._exit(0)                      # with what it was fetching: nobody waits for that any more
            ENGINE.close_idle()
            if now() - ENGINE.last > IDLE_EXIT and not ENGINE.inflight:
                log("idle: exiting")
                httpd.shutdown()
                return
    threading.Thread(target=idle, daemon=True).start()
    httpd.serve_forever()
    httpd.server_close()


def _get(path, timeout=2):
    return _ask(path, timeout=timeout)


def ensure_server():
    try:
        st = _get("/status")
        if st.get("version", 0) >= VERSION and st.get("hidden"):
            return st
        if st.get("inflight"):                    # an older copy of this skill is at work: let it finish
            print("source_queue: an older server is busy; new capture options wait for `source_queue.py stop`", file=sys.stderr)
            return st
        _get("/stop")
        time.sleep(1.5)
    except Failed:
        raise
    except Exception:  # noqa: BLE001
        pass
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = CACHE / f"starting_{PORT}"           # several builders call at once: one starts the server, the others wait for it
    mine = not lock.exists() or now() - lock.stat().st_mtime > 100
    if mine:
        lock.write_text(str(os.getpid()), encoding="utf-8")
        flags = 0x00000200 | 0x08000000 | 0x00000020 if os.name == "nt" else 0     # new group, no window, normal. Never "detached" (8): a server
        # without any console makes Windows open a black window on the user's screen for every ffmpeg it starts
        logf = open(CACHE / "server.out", "a")
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve"], stdout=logf, stderr=logf,
                         stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True,
                         start_new_session=(os.name != "nt"))
    t_end = now() + 90                          # a busy machine needs its time to load Python
    while now() < t_end:
        time.sleep(0.25)
        try:
            st = _get("/status")
            if mine:
                lock.unlink(missing_ok=True)
            return st
        except Failed:
            if mine:
                lock.unlink(missing_ok=True)
            raise
        except Exception:  # noqa: BLE001
            continue
    raise SystemExit("source_queue: could not start the server (see %s)" % (CACHE / "server.out"))


def call(req, deadline=None):
    if req.get("kind") in ("window", "sheet") and Path(str(req.get("src"))).exists():
        req = dict(req, src=str(Path(req["src"]).resolve()))      # the server stands in another folder
    data = json.dumps({"req": req, "deadline": deadline}).encode("utf-8")
    for k in range(2):
        try:
            tmo = (deadline - now() + 60) if deadline else 3600
            return _ask("/q", data, max(30, tmo))
        except urllib.error.URLError:
            if k:
                raise
            ensure_server()
    return {"ok": False, "error": "no server"}


def copy_out(res, out, names=(("path", ""),)):
    if not out or not res.get("ok"):
        return res
    r = res["result"]
    for k, suffix in names:
        if r.get(k):
            src = Path(r[k])
            if suffix:
                dst = Path(str(out) + suffix)
            else:
                dst = Path(out)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            r["out_" + k] = str(dst)
    return res


def save_capture(res, out):
    """NAME.png, NAME_full.png and NAME.json (the boxes); a name given with .png does not get it twice"""
    out = re.sub(r"\.(png|jpe?g|webp)$", "", str(out), flags=re.I)
    copy_out(res, out, (("path", ".png"), ("full", "_full.png")))
    if res.get("ok"):
        r = res["result"]
        big = r.get("out_full") if r.get("boxes_in") == "full" else r.get("out_path")
        info = {"page": r.get("used_url"), "title": r.get("title"), "file": Path(big or r.get("out_path") or out).name,
                **{k: r.get(k) for k in ("scale", "boxes", "column", "missing", "aside")}, **{k: r[k] for k in ("not_loaded", "cut") if r.get(k)}}
        name = Path(out).name
        for k, p in enumerate(r.get("parts") or [], 2):                  # what was asked for and stands further down: NAME_2_full.png with its own boxes
            shutil.copyfile(p["full"], f"{out}_{k}_full.png")
            info.setdefault("more", []).append(f"{name}_{k}")
            info["missing"] = [m for m in info["missing"] or [] if not p["boxes"].get(m)]
            Path(f"{out}_{k}.json").write_text(json.dumps({**{x: info[x] for x in ("page", "title")}, "file": f"{name}_{k}_full.png", **{x: p.get(x) for x in ("scale", "boxes", "column", "missing", "aside", "cut")}}, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"  {name}_{k}: further down the page, with " + ", ".join(repr(m) for m, v in p["boxes"].items() if v), file=sys.stderr)
        Path(out + ".json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
        r["out_boxes"] = out + ".json"
        web_capture.say_missing({k: v for k, v in (r.get("not_loaded") or {}).items()})
        for k in ("cut", "no_full", "warning"):
            if r.get(k):
                print(f"  {name}: {'CUT: ' + r[k]['why'] if k == 'cut' else r[k]}", file=sys.stderr)
    return res


# ------------------------------------------------------------------------------------------------ batch (film cap)
def batch(a):
    reqs = json.loads(Path(a.requests).read_text(encoding="utf-8"))
    if isinstance(reqs, dict):
        reqs = reqs.get("requests", [])
    ensure_server()
    before = _get("/status")
    t_start = now()
    deadline = t_start + a.cap
    out = [None] * len(reqs)
    done_t = [None] * len(reqs)

    def one(i):
        r = reqs[i]
        q = {k: v for k, v in r.items() if k not in ("sec", "t0", "note")}
        try:
            res = call(q, deadline)
            if r.get("out"):
                res = save_capture(res, r["out"]) if r["kind"] == "capture" else copy_out(res, r["out"])
        except Exception as e:  # noqa: BLE001
            res = {"ok": False, "error": f"client: {e}"}
        out[i], done_t[i] = res, now()

    pool = ThreadPoolExecutor(a.jobs)
    futs = [pool.submit(one, i) for i in range(len(reqs))]
    for f in futs:
        try:
            f.result(timeout=max(1, deadline + 30 - now()))
        except FutTimeout:
            break
    wall = now() - t_start
    after = _get("/status")
    pool.shutdown(wait=False, cancel_futures=True)

    rows, missing = {}, []
    for i, r in enumerate(reqs):
        k = r["kind"] + ("/" + r.get("provider", "") if r["kind"] == "search" else "")
        row = rows.setdefault(k, {"n": 0, "ok": 0, "cached": 0, "dedup": 0, "fallback": 0, "failed": 0, "missing": 0, "last_done_s": 0})
        row["n"] += 1
        res = out[i] or {"ok": False, "error": "not done before the cap", "missing": True}
        if res.get("ok"):
            row["ok"] += 1
            row["cached"] += bool(res.get("cached"))
            row["dedup"] += bool(res.get("dedup"))
            row["fallback"] += bool((res.get("result") or {}).get("fallback_from")) if isinstance(res.get("result"), dict) else 0
            row["last_done_s"] = max(row["last_done_s"], round((done_t[i] or now()) - t_start, 1))
        else:
            row["missing" if res.get("missing") else "failed"] += 1
            missing.append({"i": i, "req": {k2: v for k2, v in r.items() if k2 != "t0"}, "why": res.get("error")})
    lanes = {}
    for n, l in after["lanes"].items():
        b = before["lanes"].get(n, {})
        lanes[n] = {k: round(l[k] - b.get(k, 0), 1) if isinstance(l[k], (int, float)) else l[k]
                    for k in ("requests", "throttled", "errors", "bytes", "busy_s")}
        lanes[n]["blocked_s_now"], lanes[n]["why"] = l["blocked_s"], l["why"]
    rep = {"requests": len(reqs), "cap_s": a.cap, "wall_s": round(wall, 1), "kinds": rows, "lanes": lanes,
           "missing": missing, "ok": sum(1 for o in out if o and o.get("ok"))}
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"batch: {rep['ok']}/{len(reqs)} done in {wall:.0f} s (cap {a.cap:.0f} s), {len(missing)} missing/failed")
    print(f"{'kind':22s} {'n':>4s} {'ok':>4s} {'cache':>5s} {'dedup':>5s} {'fallbk':>6s} {'fail':>4s} {'miss':>4s} {'last s':>7s}")
    for k, v in sorted(rows.items()):
        print(f"{k:22s} {v['n']:4d} {v['ok']:4d} {v['cached']:5d} {v['dedup']:5d} {v['fallback']:6d} {v['failed']:4d} {v['missing']:4d} {v['last_done_s']:7.1f}")
    print("lanes (requests / throttled / errors / MB / busy s):")
    for n, l in sorted(lanes.items()):
        if l["requests"]:
            print(f"  {n:28s} {l['requests']:5.0f} {l['throttled']:4.0f} {l['errors']:4.0f} {l['bytes'] / 1e6:8.1f} {l['busy_s']:8.1f}"
                  + (f"  blocked {l['blocked_s_now']} s ({l['why']})" if l["blocked_s_now"] else ""))
    return 0 if not missing else 3


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd")
    s = sp.add_parser("search"); s.add_argument("provider"); s.add_argument("q"); s.add_argument("--n", type=int, default=20); s.add_argument("--video", action="store_true")
    s = sp.add_parser("meta"); s.add_argument("id")
    s = sp.add_parser("info"); s.add_argument("titles", nargs="+"); s.add_argument("--width", type=int, default=2560)
    s = sp.add_parser("cat"); s.add_argument("category"); s.add_argument("--n", type=int, default=200)
    s = sp.add_parser("get"); s.add_argument("url"); s.add_argument("--out"); s.add_argument("--max-mb", type=float, default=900)
    s = sp.add_parser("wayback"); s.add_argument("url"); s.add_argument("--when")
    s = sp.add_parser("cdx"); s.add_argument("url"); s.add_argument("--from", dest="frm"); s.add_argument("--to"); s.add_argument("--limit", type=int, default=25)
    s = sp.add_parser("capture"); s.add_argument("url"); s.add_argument("--out", required=True); s.add_argument("--when")
    s.add_argument("--alt", action="append", default=[]); s.add_argument("--story", default=""); s.add_argument("--live-first", action="store_true")
    s.add_argument("--no-full", action="store_true"); s.add_argument("--scale", type=float, help="default 2, 3 with --narrow")
    s.add_argument("--narrow", action="store_true", help="470 css px wide, scale 3: for a quote the camera comes close to")
    s.add_argument("--find", action="append", metavar="PHRASE", help="give the boxes of this phrase, line by line; repeat")
    s.add_argument("--width", type=int); s.add_argument("--height", type=int); s.add_argument("--hide", action="append", metavar="CSS")
    s.add_argument("--limit", type=float, default=45, help="seconds of page loads for this page, all routes together")
    s.add_argument("--raw", action="store_true", help="leave cookie bars and empty advert slots as they are")
    s.add_argument("--top", type=int, help="the css row the picture of the whole page starts at (it has 16,000 px at most)")
    s = sp.add_parser("window"); s.add_argument("src"); s.add_argument("--ss", type=float, required=True); s.add_argument("--t", type=float, required=True)
    s.add_argument("--out", required=True); s.add_argument("--vf", default=""); s.add_argument("--remote", action="store_true"); s.add_argument("--no-vet", action="store_true")
    s = sp.add_parser("sheet"); s.add_argument("src"); s.add_argument("--out", required=True); s.add_argument("--n", type=int, default=24); s.add_argument("--times")
    s = sp.add_parser("batch"); s.add_argument("requests"); s.add_argument("--cap", type=float, default=600); s.add_argument("--report"); s.add_argument("--jobs", type=int, default=512)
    sp.add_parser("cut", add_help=False)                        # lib/cut_orders.py reads its words
    sp.add_parser("serve"); sp.add_parser("status"); sp.add_parser("stop")
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["cut"]:                     # done here, not by the web server: the gate in scripts/bin gives every ffmpeg of the machine its place
        import cut_orders
        return cut_orders.main(argv[1:])
    a = ap.parse_args(argv)
    if not a.cmd:
        print(__doc__)
        return 0
    if a.cmd == "serve":
        return serve(a)
    if a.cmd == "status":
        try:
            print(json.dumps(_get("/status"), indent=1))
        except Exception:  # noqa: BLE001
            print("source_queue: not running")
        return 0
    if a.cmd == "stop":
        try:
            _get("/stop")
            print("stopped")
        except Exception:  # noqa: BLE001
            print("source_queue: not running")
        return 0
    if a.cmd == "batch":
        return batch(a)
    ensure_server()
    if a.cmd == "search":
        res = call({"kind": "search", "provider": a.provider, "q": a.q, "n": a.n, "video": a.video})
    elif a.cmd == "meta":
        res = call({"kind": "meta", "id": a.id})
    elif a.cmd == "info":
        res = call({"kind": "info", "titles": a.titles, "width": a.width})
    elif a.cmd == "cat":
        res = call({"kind": "cat", "category": a.category, "n": a.n})
    elif a.cmd == "get":
        res = copy_out(call({"kind": "fetch", "url": a.url, "max_mb": a.max_mb}), a.out)
    elif a.cmd == "wayback":
        res = call({"kind": "wayback", "url": a.url, "when": a.when})
    elif a.cmd == "cdx":
        res = call({"kind": "cdx", "url": a.url, "from": a.frm, "to": a.to, "limit": a.limit})
    elif a.cmd == "capture":
        req = {"kind": "capture", "url": a.url, "when": a.when, "alts": a.alt, "story": a.story, "full": not a.no_full, "budget": a.limit}
        req.update({k: v for k, v in (("live_first", a.live_first), ("narrow", a.narrow), ("find", a.find), ("width", a.width), ("height", a.height),
                                      ("hide", a.hide), ("raw", a.raw), ("top", a.top), ("scale", a.scale)) if v})
        res = save_capture(call(req), a.out)
    elif a.cmd == "window":
        res = copy_out(call({"kind": "window", "src": a.src, "ss": a.ss, "t": a.t, "vf": a.vf, "remote": a.remote, "vet": not a.no_vet}),
                       a.out, (("path", ""),))
        if res.get("ok") and res["result"].get("strip"):
            shutil.copyfile(res["result"]["strip"], str(Path(a.out).with_suffix("")) + "_strip.jpg")
    elif a.cmd == "sheet":
        times = [float(x) for x in a.times.split(",")] if a.times else None
        res = copy_out(call({"kind": "sheet", "src": a.src, "n": a.n, "times": times}), a.out)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res.get("ok") else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Failed as e:
        sys.exit(str(e))
