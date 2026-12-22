#!/usr/bin/env python3
"""
source_queue.py - ONE sourcing queue per machine: every builder asks it, nobody hits Commons / Openverse / archive.org /
Wayback / news sites on its own. Per-host pacing, 429 back-off, a shared persistent cache, de-duplication across
builders, one headless browser pool for page captures, and a wall-time cap per film with a report of what is missing.

    python source_queue.py search  commons|openverse|images|archive|nasa "QUERY" [--n 20] [--video]
    python source_queue.py meta    ARCHIVE_ID                       archive.org item: title, description, media files
    python source_queue.py info    "File:A.jpg" "File:B.jpg" ...    Commons file info (url, size, licence, author), batched
    python source_queue.py cat     CATEGORY [--n 200]               Commons category members (files + subcats)
    python source_queue.py get     URL [--out PATH]                 download through the cache (a file seen once is never fetched again)
    python source_queue.py wayback URL [--when YYYYMMDD]            closest Wayback snapshot
    python source_queue.py cdx     URL [--from Y] [--to Y]          Wayback captures list (status 200)
    python source_queue.py capture URL --out DIR/NAME [--when YYYYMMDD] [--alt URL ...] [--story "words"] [--live-first]
                                   page screenshot NAME.png (1920x1080 @2x) + NAME_full.png; Wayback -> live -> same story elsewhere
    python source_queue.py window  SRC --ss S --t T --out CLIP.mp4 [--vf "crop=..,"]   1920x1080 30 fps cut + scdet + strip
    python source_queue.py sheet   SRC --out SHEET.jpg [--n 24 | --times 10,70,130]     contact sheet (remote seeks for big files)
    python source_queue.py batch   REQUESTS.json --cap 600 --report REPORT.json         a whole film's requests, capped
    python source_queue.py serve | status | stop

How it works
  The first call starts a small local server (127.0.0.1:$VSR_QUEUE_PORT, default 8765, below-normal priority, exits after
  1 h idle). Every later call, from any shell or builder, goes through it. The server holds:
  - lanes: one per host family with its own concurrency + minimum spacing (Commons API 1 at a time, Openverse 1 per 3.5 s
    and a daily cap, archive.org API 2, archive.org downloads 6, Wayback 1 API call/s + 2 page loads, news sites 2 each,
    ffmpeg $VSR_QUEUE_CPU = 2);
  - back-off: a 429 / 503 / "too busy" / "throttled" answer blocks that lane (Retry-After or "available in N seconds" is
    honoured; else 15 s, 30 s, 60 s ... 10 min). The block is stored on disk, so a restart does not hit the host again.
    Searches do not wait on a blocked lane: they go straight to the fallback (Commons full-text -> the matching Commons
    category / Wikipedia article images -> Openverse; Openverse -> Commons);
  - footage: `sheet` uses archive.org's own derived frames (<id>.thumbs) instead of downloading or seeking the video;
    `window` reads only the window over HTTP ranges when asked (--remote) and checks it (scdet + strip) in the same call;
  - a cache (sqlite + files) in $VSR_QUEUE_CACHE (default ~/.cache/vsr_source_queue), keyed by request / URL: searches
    7 days, item metadata 30 days, files and captures for good;
  - de-duplication: the same request in flight from two builders is done once, both get the answer;
  - one Chromium with a pool of pages ($VSR_QUEUE_PAGES, default 3) and a hard per-page timeout (Wayback 20 s
    without JS then 35 s with JS, live 25 s, 150 s of page loads per capture in all; screenshots through CDP, so a page
    never hangs on its web fonts): a blank / unstyled / walled page counts as a miss and the next route is tried: another
    Wayback timestamp, the live page, then the same story from another outlet (--alt URLs, else news links cited by the
    Wikipedia article of the story's subject whose URL shares >= 2 non-subject words with the story).
  Refused by rule: YouTube, Pexels, Pixabay, Dailymotion. No cookies, proxies or accounts.
  batch: a list of request objects ({"kind": "search", "provider": "commons", "q": "..."}, {"kind": "fetch", "url": ...},
  {"kind": "capture", "url": ..., "story": ...}, {"kind": "window", "src": ..., "ss": .., "t": ..}, ...) all sent at once
  with ONE deadline (--cap seconds, default 600); what is not done by then is reported as missing, with the reason.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
try:
    import priority  # shared CPU priority helper (below normal, no efficiency-mode throttling)
except Exception:  # noqa: BLE001
    priority = None

PORT = int(os.environ.get("VSR_QUEUE_PORT", "8765"))
CACHE = Path(os.environ.get("VSR_QUEUE_CACHE") or (Path.home() / ".cache" / "vsr_source_queue"))
PAGES = int(os.environ.get("VSR_QUEUE_PAGES", "3"))
IDLE_EXIT = float(os.environ.get("VSR_QUEUE_IDLE", "3600"))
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
    "cpu": (int(os.environ.get("VSR_QUEUE_CPU", "2")), 0.0, None),   # ffmpeg cuts / scans here, below normal
}
SITE_LANE = (2, 1.0, None)               # any other host (news sites, blogs, mixkit, flickr static)
TTL = {"search": 7 * 86400, "meta": 30 * 86400, "info": 30 * 86400, "cat": 7 * 86400, "wayback": 30 * 86400,
       "cdx": 7 * 86400, "alts": 7 * 86400}


class Throttled(Exception):
    pass


class Failed(Exception):
    pass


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


def canon(req):
    k = {k: v for k, v in req.items() if k not in ("out", "deadline", "client", "sec", "t0", "fresh", "note")}
    return json.dumps(k, sort_keys=True, ensure_ascii=False)


def sha(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------ store
class Store:
    def __init__(self, root):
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
        for p in (v.get("path"), v.get("full"), v.get("strip")) if isinstance(v, dict) else ():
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


class Lane:
    def __init__(self, name, conc, spacing, daily, store):
        self.name, self.spacing, self.daily, self.store = name, spacing, daily, store
        self.group = None                          # set by Engine.lane
        self.sem = threading.BoundedSemaphore(conc)
        self.lock = threading.Lock()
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
        secs = retry_after if retry_after else min(600, 15 * 2 ** max(0, self.strikes))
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


class Browser:
    """one Chromium, PAGES concurrent pages, run on its own asyncio thread; every page load has a hard timeout"""

    def __init__(self, pages):
        self.pages = pages
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.err = None
        threading.Thread(target=self._run, daemon=True, name="browser").start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._start())
        self.ready.set()
        self.loop.run_forever()

    async def _start(self):
        try:
            from playwright.async_api import async_playwright
            self.pw = await async_playwright().start()
            try:
                self.browser = await self.pw.chromium.launch(headless=True)
            except Exception:  # noqa: BLE001
                self.browser = await self.pw.chromium.launch(channel="chrome", headless=True)
            self.sem = asyncio.Semaphore(self.pages)
        except Exception as e:  # noqa: BLE001
            self.err = f"browser start failed: {e}"

    def shot(self, url, png, full_png, timeout, scale=2, width=1920, height=1080, wait_ms=1200, full_max=9000, js=True):
        if not self.ready.wait(120) or self.err:
            raise Failed(self.err or "browser not ready after 120 s")
        fut = asyncio.run_coroutine_threadsafe(
            self._shot(url, png, full_png, timeout, scale, width, height, wait_ms, full_max, js), self.loop)
        try:
            return fut.result(timeout + 900)                 # the page timeout is enforced inside; this only waits a free page
        except FutTimeout:
            fut.cancel()
            return {"ok": False, "why": f"hard timeout {timeout} s"}

    async def _shot(self, url, png, full_png, timeout, scale, width, height, wait_ms, full_max, js):
        async with self.sem:
            ctx = await self.browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                                                 user_agent=WEB_UA, locale="en-US", java_script_enabled=js)
            await ctx.route(NOISE, lambda route: route.abort())          # ads / trackers / video: never wait on them
            page = await ctx.new_page()
            page.set_default_timeout(8000)
            try:
                return await asyncio.wait_for(self._do(page, url, png, full_png, timeout, wait_ms, full_max), timeout + 6)
            except asyncio.TimeoutError:
                try:                                   # rescue: whatever is on screen now (page JS may be stuck)
                    await asyncio.wait_for(_cdp_shot(page, png, None), 5)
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

    async def _do(self, page, url, png, full_png, timeout, wait_ms, full_max):
        """soft load: commit -> DOM ready -> load, each bounded; the screenshot is taken at the end whatever still loads"""
        t0 = now()
        left = lambda: timeout - (now() - t0)
        resp = await page.goto(url, wait_until="commit", timeout=max(3000, left() * 0.6 * 1000))
        for state, cap in (("domcontentloaded", 1e9), ("load", 6), ("networkidle", 3)):
            try:
                await page.wait_for_load_state(state, timeout=max(500, min(cap, left() - 9) * 1000))
            except Exception:  # noqa: BLE001
                pass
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
            if clicked or left() < 8:
                break
        try:
            await page.keyboard.press("Escape")
            await page.evaluate("""()=>{for(const s of ['#wm-ipp-base','#wm-ipp','#donato','#wm-ipp-print'])
                                         {const e=document.querySelector(s); if(e) e.remove()}}""")
        except Exception:  # noqa: BLE001
            pass
        await page.wait_for_timeout(max(0, min(wait_ms, (left() - 6) * 1000)))
        info = await page.evaluate("""()=>{const b=document.body; const t=(b&&b.innerText)||'';
            const ff=b?getComputedStyle(b).fontFamily:''; let css=0;
            for(const s of document.styleSheets){try{css+=s.cssRules.length}catch(e){css+=50}}
            return {title:document.title, text:t.length, head:t.slice(0,3000).toLowerCase(), font:ff, css:css,
                    h:Math.max(document.documentElement.scrollHeight, b?b.scrollHeight:0)}}""")
        await _cdp_shot(page, png, None)                                  # CDP: no wait on web fonts
        if full_png and left() > 3:
            try:
                await asyncio.wait_for(_cdp_shot(page, full_png, min(info["h"], full_max)), max(2, left() - 1))
            except Exception:  # noqa: BLE001
                pass
        status = resp.status if resp else None
        flat = _flat(png)
        wall = any(w in info["head"] for w in WALL)
        unstyled = info["css"] < 5 or re.fullmatch(r"\W*(times new roman|times|serif)\W*", (info["font"] or "").lower() or "x") is not None
        ok = (status is None or status < 400) and not flat and not wall and info["text"] > 150
        return {"ok": ok and not unstyled, "usable": ok, "status": status, "title": info["title"], "text_chars": info["text"],
                "blank": flat, "wall": wall, "unstyled": unstyled, "consent": clicked, "secs": round(now() - t0, 1),
                "why": None if ok and not unstyled else ("http %s" % status if status and status >= 400 else
                                                         "blank" if flat else "wall" if wall else
                                                         "unstyled" if unstyled else "no text")}


NOISE = re.compile(r"(doubleclick\.net|googlesyndication|googletagmanager|google-analytics|googletagservices|adservice|"
                   r"scorecardresearch|quantserve|chartbeat|outbrain|taboola|criteo|amazon-adsystem|adnxs|moatads|"
                   r"facebook\.net|connect\.facebook|hotjar|optimizely|newrelic|nr-data|segment\.io|krxd|"
                   r"\.mp4(\?|$)|\.m3u8|\.webm(\?|$))", re.I)


async def _cdp_shot(page, path, full_h):
    import base64
    cdp = await page.context.new_cdp_session(page)
    try:
        args = {"format": "png"}
        if full_h:
            vw = await page.evaluate("()=>document.documentElement.clientWidth || window.innerWidth")
            args.update({"captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": vw, "height": full_h, "scale": 1}})
        r = await cdp.send("Page.captureScreenshot", args)
        Path(path).write_bytes(base64.b64decode(r["data"]))
    finally:
        try:
            await cdp.detach()
        except Exception:  # noqa: BLE001
            pass


def _flat(png):
    try:
        from PIL import Image, ImageStat
        im = Image.open(png).convert("L").resize((192, 108))
        return ImageStat.Stat(im).stddev[0] < 6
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
                 "images": ["commons", "commons_cat", "openverse"], "archive": ["archive"], "nasa": ["nasa"]}.get(prov, [prov])
        errs = []
        for p in order:
            try:
                res = getattr(self, "s_" + p)(r["q"], int(r.get("n", 20)), bool(r.get("video")), dl)
                return {"provider": p, "fallback_from": prov if p != order[0] else None, "results": res, "errors": errs}
            except (Throttled, Failed) as e:
                errs.append(f"{p}: {e}")
        raise Failed("; ".join(errs))

    def s_commons(self, q, n, video, dl):
        sr = q + (" filetype:video" if video else "")
        u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrsearch": sr, "gsrnamespace": 6,
            "gsrlimit": min(n, 50), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 2560,
            "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|DateTimeOriginal"})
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
                "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|DateTimeOriginal"})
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

    # ---- page capture with fallback
    def h_capture(self, r, dl):
        url = r["url"]
        if refused(url):
            raise Failed("refused by rule")
        if self.browser is None:
            with self.block_lock:
                if self.browser is None:
                    self.browser = Browser(PAGES)
        key = canon({k: v for k, v in r.items() if k in ("url", "when", "full", "scale")})
        png, full = self.store.file("cap|" + key, ".png"), self.store.file("capfull|" + key, ".png")
        m = WB.match(url)
        orig, snap_ts = (m.group(2), m.group(1)) if m else (url, None)
        order = r.get("order") or (["live", "wayback", "alt"] if r.get("live_first") else ["wayback", "live", "alt"])
        tries, best = [], None
        t_wb, t_live = float(r.get("timeout_wayback", 35)), float(r.get("timeout_live", 25))
        budget = float(r.get("budget", 150))                         # page-load seconds for the whole chain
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
                res = self.browser.shot(u, str(png), str(full) if r.get("full", True) else None, tmo,
                                        scale=float(r.get("scale", 2)), js=js)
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

        def done(res):
            return {"path": str(png), "full": str(full) if full.exists() else None, "route": res["route"],
                    "used_url": res["url"], "title": res.get("title"), "status": res.get("status"),
                    "consent": res.get("consent"), "tries": tries}

        for route in order:
            try:
                if route == "wayback":
                    stamps = [snap_ts] if snap_ts else []
                    if not stamps:
                        w = self.sub({"kind": "wayback", "url": orig, "when": r.get("when")}, dl)
                        s = (w.get("result") or {}).get("snapshot")
                        if s:
                            stamps.append(WB.match(s).group(1))
                    tried = 0
                    for k in range(2):
                        if k == len(stamps) and stamps:                      # first one(s) failed: other captures
                            c = self.sub({"kind": "cdx", "url": orig, "limit": 40}, dl)
                            caps = [x["timestamp"] for x in (c.get("result") or {}).get("captures", [])]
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
                        if "unstyled" not in str(tries[-1].get("why")):
                            res = attempt(wu, "wayback", "wayback-page", t_wb)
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
                        w = self.sub({"kind": "wayback", "url": au}, dl)
                        s = (w.get("result") or {}).get("snapshot")
                        if s:
                            res = attempt(re.sub(r"/web/(\d+)/", r"/web/\1if_/", s), "alt-wayback", "wayback-page", t_wb)
                            if res:
                                return done(res)
            except (Throttled, Failed) as e:
                tries.append({"route": route, "ok": False, "why": str(e)[:200]})
            except Deadline:
                break
        if best:
            return {"path": best["path"], "full": best.get("full"), "route": best["route"] + " (unstyled)",
                    "used_url": best["url"], "title": best.get("title"), "tries": tries, "warning": "unstyled page"}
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
        key = canon({k: r.get(k) for k in ("src", "ss", "t", "vf")})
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
        ln = self.lane("cpu")
        t0 = ln.acquire(dl)
        try:
            vf = (r.get("vf") or "") + "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"
            net = ["-reconnect", "1", "-reconnect_streamed", "1", "-rw_timeout", "30000000"] if local.startswith("http") else []
            _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{ss}", "-t", f"{t}"] + net + ["-i", local, "-an", "-vf", vf,
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "15", "-pix_fmt", "yuv420p", str(out)], dl)
            cuts = []
            if r.get("vet", True):
                p = _run(["ffmpeg", "-nostdin", "-v", "info", "-i", str(out), "-vf", "scdet=threshold=10,metadata=print:file=-",
                          "-an", "-f", "null", "-"], dl)
                cuts = [float(x) for x in re.findall(r"lavfi\.scd\.time=([\d.]+)", p.stdout + p.stderr)]
                _run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(out), "-vf", "fps=2,scale=320:-1,tile=6x1",
                      "-frames:v", "1", str(strip)], dl)
        finally:
            ln.release(t0)
        return {"path": str(out), "strip": str(strip) if strip.exists() else None, "cuts": cuts,
                "clean": not [c for c in cuts if 0.04 < c < t - 0.04]}

    def h_sheet(self, r, dl):
        src = r["src"]
        key = canon({k: r.get(k) for k in ("src", "n", "times")})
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
        ln = self.lane("archive-dl" if remote and lane_of(src) == "archive-dl" else "cpu")
        t0 = ln.acquire(dl)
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
            ln.release(t0)
        return {"path": str(out)}

    def status(self):
        return {"pid": os.getpid(), "port": PORT, "cache": str(CACHE), "inflight": len(self.inflight), "counts": self.counts,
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
            "author": g("Artist")[:120], "description": g("ImageDescription")[:300], "date": g("DateTimeOriginal")}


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


class Handler(BaseHTTPRequestHandler):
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
            self._send(ENGINE.status())
        elif self.path.startswith("/stop"):
            self._send({"stopping": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            self._send({"error": "unknown"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        self._send(ENGINE.submit(body.get("req", {}), body.get("deadline")))


def serve(_a=None):
    global ENGINE
    CACHE.mkdir(parents=True, exist_ok=True)
    if priority:
        priority.apply("below")
    ENGINE = Engine(CACHE)
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    httpd.daemon_threads = True
    (CACHE / "server.json").write_text(json.dumps({"pid": os.getpid(), "port": PORT, "started": now()}), encoding="utf-8")
    log(f"server up pid {os.getpid()} port {PORT}")

    def idle():
        while True:
            time.sleep(30)
            if now() - ENGINE.last > IDLE_EXIT and not ENGINE.inflight:
                log("idle: exiting")
                httpd.shutdown()
                return
    threading.Thread(target=idle, daemon=True).start()
    httpd.serve_forever()


def _get(path, timeout=2):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout) as r:
        return json.loads(r.read())


def ensure_server():
    try:
        return _get("/status")
    except Exception:  # noqa: BLE001
        pass
    CACHE.mkdir(parents=True, exist_ok=True)
    flags = 0
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200 | 0x08000000 | 0x00004000   # detached, new group, no window, below normal
    logf = open(CACHE / "server.out", "a")
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve"], stdout=logf, stderr=logf,
                     stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True,
                     start_new_session=(os.name != "nt"))
    for _ in range(60):
        time.sleep(0.25)
        try:
            return _get("/status")
        except Exception:  # noqa: BLE001
            continue
    raise SystemExit("source_queue: could not start the server (see %s)" % (CACHE / "server.out"))


def call(req, deadline=None):
    data = json.dumps({"req": req, "deadline": deadline}).encode("utf-8")
    for k in range(2):
        try:
            rq = urllib.request.Request(f"http://127.0.0.1:{PORT}/q", data=data, headers={"Content-Type": "application/json"})
            tmo = (deadline - now() + 60) if deadline else 3600
            with urllib.request.urlopen(rq, timeout=max(30, tmo)) as r:
                return json.loads(r.read())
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
    s.add_argument("--no-full", action="store_true"); s.add_argument("--scale", type=float, default=2)
    s = sp.add_parser("window"); s.add_argument("src"); s.add_argument("--ss", type=float, required=True); s.add_argument("--t", type=float, required=True)
    s.add_argument("--out", required=True); s.add_argument("--vf", default=""); s.add_argument("--remote", action="store_true"); s.add_argument("--no-vet", action="store_true")
    s = sp.add_parser("sheet"); s.add_argument("src"); s.add_argument("--out", required=True); s.add_argument("--n", type=int, default=24); s.add_argument("--times")
    s = sp.add_parser("batch"); s.add_argument("requests"); s.add_argument("--cap", type=float, default=600); s.add_argument("--report"); s.add_argument("--jobs", type=int, default=512)
    sp.add_parser("serve"); sp.add_parser("status"); sp.add_parser("stop")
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
        req = {"kind": "capture", "url": a.url, "when": a.when, "alts": a.alt, "story": a.story, "full": not a.no_full, "scale": a.scale}
        if a.live_first:
            req["live_first"] = True
        res = copy_out(call(req), a.out, (("path", ".png"), ("full", "_full.png")))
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
    sys.exit(main())
