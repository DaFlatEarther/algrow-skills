#!/usr/bin/env python3
"""Fast YouTube b-roll: only the seconds a shot needs, no cookies, optional proxies, as few requests as possible.

How it stays fast and quiet (see references/youtube-access.md for the why):
  1. one search request per query, straight to YouTube's own search API (the page YouTube's web app calls); the answer
     already holds title, duration, channel, badges and thumbnails, so nothing is looked up before a video is picked.
     Searches are cached on disk (14 days) and deduplicated;
  2. a lookup only for PICKED videos, through yt-dlp: first its lightest path (the watch page + the visionos player
     client, which needs no JavaScript and no proof-of-origin token, manifests skipped: 2 requests), then its full
     default client order (JS challenge solving, any PO-token plugin you installed) only when that finds no stream.
     The answer gives the direct URL of a 720-1080p H.264 video-only DASH stream. Lookups are cached on disk until the
     stream URL expires. (Our own cookie-free player request, BROLL_YT_CLIENTS, is off by default: YouTube answers it
     with the bot check from any IP, since it carries no visitor session.);
  3. the stream's index (sidx, cached per video) says which fragments cover the wanted window: only those bytes are
     downloaded, in requests of at most 8 MB;
  4. the raw window is checked for hard cuts BEFORE any re-encode; a cut moves the shot after it or to another moment;
  5. one ffmpeg cut, video only.

Pacing: every YouTube request goes through its connection's pacer (random gaps, BROLL_YT_GAP="2,6" seconds for the API,
BROLL_YT_GAP_MEDIA="0.3,1.0" for stream bytes) and its budget (API: BROLL_YT_PER_HOUR, default 150; BROLL_YT_PER_DAY,
default 1500; stream byte ranges: BROLL_YT_MEDIA_PER_HOUR 1200 / BROLL_YT_MEDIA_PER_DAY 6000, or counted with the API when
BROLL_YT_SHARED_BUDGET=1, the old way), kept across runs. Each request is logged (one JSON line, with its bytes and
seconds) in <state dir>/youtube_requests.jsonl.
Stream speed (measured 2026-12-12, home line ~8.7 MB/s): YouTube serves a byte range of up to ~10 MB at line speed
(5-11 MB/s) but throttles any larger range to ~0.7 MB/s for its whole length. So ranges stay at 8 MB (BROLL_YT_CHUNK_MB)
and long downloads run BROLL_YT_STREAMS ranges at once (window(..., streams=4): 7-8.4 MB/s, the line's speed).
At the first bot-check sign ("Sign in to confirm you're not a bot", HTTP 429) the connection stops at once and rests
(1 h, doubled for each new block within a day, up to 12 h); with no connection left, YouTube is skipped for the run and
the other providers take over. Nothing crashes.

No cookies: no browser or account cookies are ever read or passed, and this module's own requests keep no cookie at all
(the anonymous visitor ID from YouTube's answers is sent back as a header only). yt-dlp's lookup runs without --cookies;
inside that one extraction yt-dlp itself holds, in memory, the anonymous cookies the watch page sets (as it always does).

Proxies (optional): BROLL_PROXIES="http://user:pass@host:port,socks5://host:port" or a file with one per line
(BROLL_PROXIES_FILE or --proxies). BROLL_NO_DIRECT=1 keeps the home connection out of the lanes; with no proxy given, every
command that would contact YouTube then refuses and says so.

Is a file whole?  python source.py yt --check FILE [FILE ...]        a download can end early behind a correct header
A video over 40 minutes, asked for in ranges (a downloader often gives up on the whole of it):
                  python source.py yt --ranges SECONDS               the ranges to ask for, all at once
                  python source.py yt --join OUT.mp4 PART PART ...   checks each part and joins them without encoding again

Whole videos to study, the small copies first: 360p files are there in seconds and are enough to look and to measure, the 1080p files
come behind them while you work (a file that is there is kept, wherever it comes from):
                  python source.py yt --list ID ... --out ref        what to ask a downloader for (Algrow's download_video), in this order
                  python source.py yt --whole ID ... --out ref --small-first     the same over your own connection, paced:
                      ref/360/ID.mp4, then a process behind for ref/1080/ID.mp4 (its log: ref/1080.log; --wait stays until they are there)

Library use: see fetch(). CLI test:  python source.py yt "A-10 Warthog flyby" --dur 4 --out test_clips [--any-license]
Request log summary:                 python source.py yt --log [--since 3600]
"""
import argparse
import base64
import hashlib
import http.cookiejar
import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import numpy as np
import requests

CC_FILTER = "EgIwAQ%253D%253D"          # YouTube search filter: Creative Commons (as it appears in a results URL)
CC_PARAMS = "EgIwAQ=="                  # the same filter for the search API
CHUNK = int(float(os.environ.get("BROLL_YT_CHUNK_MB") or 8) * (1 << 20))   # bytes per stream request (yt-dlp: 10 MB)
# Media streams at once per download (BROLL_YT_STREAMS, default 4; 1 = the old serial path). Each stream is its own
# byte-range request on the same signed URL: no extra API request, the same number of media requests, only in parallel.
# Measured: 1 stream 2.9-5.8 MB/s (the media pacing gap idles the line), 4 streams 7.0-8.4 MB/s (the line's speed).
STREAMS = max(1, int(os.environ.get("BROLL_YT_STREAMS") or 4))
REST_S = 3600                           # a bot check lasts about an hour: retrying sooner only extends it
REST_MAX = 12 * 3600
PER_HOUR = int(os.environ.get("BROLL_YT_PER_HOUR") or 150)   # requests one connection may send per hour. Measured from a
#   home IP: ~1200 in 27 minutes passed, then the IP got the bot check about an hour later. Another day the check came after 495 requests, another after 260 in 2 h 27:
#   150/h and 450/day stay below all three.
PER_DAY = int(os.environ.get("BROLL_YT_PER_DAY") or 450)
# Stream byte ranges (googlevideo, not the API) have their own budget, so a fast library download in 8 MB ranges does
# not eat the API budget and stall the lookups. The bot check comes from the API side (search / watch / player).
# BROLL_YT_SHARED_BUDGET=1: the old way, media requests counted in the API budget above.
SHARED_BUDGET = os.environ.get("BROLL_YT_SHARED_BUDGET") == "1"
MEDIA_PER_HOUR = int(os.environ.get("BROLL_YT_MEDIA_PER_HOUR") or 1200)    # 1200 x 8 MB = ~9.6 GB an hour
MEDIA_PER_DAY = int(os.environ.get("BROLL_YT_MEDIA_PER_DAY") or 6000)


def _gap(name, default):
    try:
        a, b = (float(x) for x in (os.environ.get(name) or default).split(","))
        return (min(a, b), max(a, b))
    except ValueError:
        return tuple(float(x) for x in default.split(","))


GAP_API = _gap("BROLL_YT_GAP", "2,6")
GAP_MEDIA = _gap("BROLL_YT_GAP_MEDIA", "0.3,1.0")
# Our own cookie-free player request (no page view first). Off by default: in Dec 2026 YouTube answered it with the
# bot check from every IP tested (home, residential proxy, datacenter), because it carries no visitor session.
FAST_CLIENTS = [c.strip() for c in (os.environ.get("BROLL_YT_CLIENTS") or "").split(",") if c.strip()]
# yt-dlp's lookup: first its lightest path (the watch page + one no-JavaScript player client, no manifests: 2 requests),
# then its full default client order (JS challenges, more requests) only when that finds no stream.
YTDLP_LIGHT = [c.strip() for c in (os.environ.get("BROLL_YT_LIGHT_CLIENTS") or "visionos").split(",") if c.strip()]
STATE_DIR = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator")
STATE = STATE_DIR / "youtube_lanes.json"
CACHE = STATE_DIR / "yt_cache"
LOG = Path(os.environ.get("BROLL_YT_LOG") or STATE_DIR / "youtube_requests.jsonl")
SEARCH_TTL = 14 * 86400
_SLOCK = threading.Lock()
_LLOCK = threading.Lock()


def _state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(st):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(st), encoding="utf-8")
        tmp.replace(STATE)
    except OSError:
        pass


def _log(lane, kind, status, **extra):
    """one line per YouTube request: time, connection (never credentials), kind, HTTP status / outcome"""
    rec = {"t": round(time.time(), 1), "lane": lane.name, "kind": kind, "status": status, **extra}
    try:
        with _LLOCK:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def log_summary(since=3600.0, path=None):
    """{lane: {kind: count}} of the requests logged in the last `since` seconds"""
    out, t0 = {}, time.time() - since
    try:
        lines = Path(path or LOG).read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if r.get("t", 0) >= t0:
            d = out.setdefault(r["lane"], {})
            k = r["kind"].split(":")[0]
            d[k] = d.get(k, 0) + 1
    return out


def _cache_get(kind, key, ttl=None):
    p = CACHE / kind / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if ttl and time.time() - d.get("_t", 0) > ttl:
        return None
    if d.get("_exp") and time.time() > d["_exp"]:
        return None
    return d.get("v")


def _cache_put(kind, key, value, exp=None):
    p = CACHE / kind / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"_t": time.time(), "_exp": exp, "key": key, "v": value}), encoding="utf-8")
    except (OSError, TypeError, ValueError):
        pass


FMT = ("bv*[ext=mp4][vcodec^=avc1][height>=720][height<=1080][fps<=30]/"
       "bv*[ext=mp4][vcodec^=avc1][height>=720][height<=1080]")
BAD = re.compile(r"(?i)\b(vlog|reaction|react|tiktok|tutorial|how to|explained|review|interview|podcast|conference|"
                 r"unboxing|tips|q&a|lesson|course|talk|gameplay|game|games|trailer|walkthrough|lyrics?|karaoke|meme|"
                 r"compilation of memes|#shorts|shorts|live ?stream|news|breaking|"
                 # games, simulators and renders look like footage in a title but are not
                 r"war ?thunder|dcs|arma ?\d?|gta ?\w?|msfs|flight ?sim\w*|simulator|sim|ace ?combat|battlefield|"
                 r"call of duty|warzone|fortnite|minecraft|roblox|unreal ?engine|ue5|blender|cgi|3d|render(ed|ing)?|"
                 r"animation|animated|ai|a\.i\.|ai-generated|recreation|recreated|reconstruction|concept|model kit|"
                 r"scale model|rc|diorama|toy)\b")
GOOD = re.compile(r"(?i)\b(footage|b-?roll|drone|timelapse|time-lapse|4k|cinematic|aerial|stock|raw|no commentary)\b")
EPISODE = re.compile(r"(?i)\b(ep|e|part|day|week)\.?\s?#?\d+\b|\bs\d+\s?e\d+\b")


def _relevant(title, query):
    """broll_search's title rule (a designation such as A-10 must be in the title as a whole), imported lazily:
    broll_search imports this module too"""
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from broll_search import relevant
    except ImportError:
        return 1.0
    return relevant(title, query)


class Blocked(RuntimeError):
    """YouTube refused this lane (bot check / 429), or the lane is resting / over its budget"""


class StreamRefused(RuntimeError):
    """a stream URL answered 403: usually an expired URL or one that wants a token, not a ban"""


BOT_TEXT = ("not a bot", "sign in to confirm", "http error 429", "too many requests", "unusual traffic", "/sorry/",
            # our own stop signs, raised inside a yt-dlp call and wrapped by it: they must stay stop signs
            "hourly budget", "daily budget", "lane resting")


def _blocked_text(s):
    s = str(s).lower().replace("’", "'")
    return any(k in s for k in BOT_TEXT)


# ---------------------------------------------------------------- innertube clients
# The values yt-dlp keeps up to date are read from the installed yt-dlp; these are only the fallback.
_FALLBACK_CLIENTS = {
    "web": ({"clientName": "WEB", "clientVersion": "2.20260708.00.00"}, 1),
    "visionos": ({"clientName": "VISIONOS", "clientVersion": "1.02", "deviceMake": "Apple", "deviceModel": "RealityDevice17,1",
                  "userAgent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_7_3) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                               "Version/26.0 Safari/605.1.15", "osName": "visionOS", "osVersion": "26.5.23O471"}, 101),
    "ios_producer": ({"clientName": "IOS_PRODUCER", "clientVersion": "0.147.945", "deviceMake": "Apple", "deviceModel": "iPhone16,2",
                      "userAgent": "com.google.ios.youtubeproducer/0.147.945 (iPhone16,2; U; CPU iOS 18_3_2 like Mac OS X;)",
                      "osName": "iPhone", "osVersion": "18.3.2.22D82"}, 92),
}
_CLIENTS = None


def _client(name):
    global _CLIENTS
    if _CLIENTS is None:
        table = {k: (dict(v[0]), v[1]) for k, v in _FALLBACK_CLIENTS.items()}
        try:
            from yt_dlp.extractor.youtube._base import INNERTUBE_CLIENTS as IC
            for k, v in IC.items():
                if not k.startswith("_") and "INNERTUBE_CONTEXT" in v:
                    table[k] = (dict(v["INNERTUBE_CONTEXT"]["client"]), v.get("INNERTUBE_CONTEXT_CLIENT_NAME"))
        except Exception:
            pass
        _CLIENTS = table
    c, num = _CLIENTS[name]
    c = dict(c)
    c.setdefault("hl", "en")
    return c, num


CHROME_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{}.0.0.0 Safari/537.36"


class _NoCookies(http.cookiejar.CookieJar):
    """a cookie jar that never stores anything: no cookies, ever"""

    def set_cookie(self, cookie):
        pass

    def extract_cookies(self, response, request):
        pass


# ---------------------------------------------------------------- lanes
def no_direct():
    """BROLL_NO_DIRECT is set: YouTube must not see the home connection"""
    return os.environ.get("BROLL_NO_DIRECT", "").strip().lower() not in ("", "0", "no", "false")


REFUSED = ("YouTube was NOT contacted: BROLL_NO_DIRECT keeps the home connection off YouTube, and no proxy is given. Give a proxy "
           "(BROLL_PROXIES, BROLL_PROXIES_FILE or --proxies FILE), unset BROLL_NO_DIRECT, or use files on disk")


class Lane:
    def __init__(self, proxy):
        if not proxy and no_direct():
            raise SystemExit(REFUSED)
        self.proxy = proxy or None
        self.rest_until = 0.0
        self.lock = threading.Lock()
        self._next = {"api": 0.0, "media": 0.0}
        self._sess = None
        self.refused = 0                               # stream 403s in a row
        self.ua = CHROME_UA.format(random.Random(self.name).randint(150, 156))   # one steady browser per connection

    @property
    def name(self):
        return "home" if not self.proxy else re.sub(r"//[^@/]*@", "//", self.proxy)   # never print credentials

    def ok(self):
        if not self.rest_until:                       # a block from an earlier run is remembered
            self.rest_until = _state().get(self.name, {}).get("rest_until", 0.0) or -1.0
        return time.time() >= self.rest_until

    def rest(self, why, secs=None):
        why = re.sub(r"//[^/@\s]+@", "//", str(why))        # an error can quote the proxy address: no credentials in logs
        if "hourly budget" in str(why) or "daily budget" in str(why):   # not a block: wait only until the budget frees up
            self.rest_until = max(time.time() + 60, getattr(self, "budget_free", 0))
            print(f"  youtube lane {self.name}: {str(why)[:90]}")
            return
        if "resting" in str(why) and time.time() < self.rest_until:
            return
        with _SLOCK:
            st = _state()
            d = st.setdefault(self.name, {})
            blocks = [t for t in d.get("blocks", []) if t > time.time() - 86400] + [round(time.time())]
            secs = secs or min(REST_MAX, REST_S * 2 ** (len(blocks) - 1))
            self.rest_until = time.time() + secs
            d.update(rest_until=self.rest_until, blocks=blocks, last_block=str(why)[:200])
            _save(st)
        _log(self, "block", "rest", secs=secs, why=str(why)[:120])
        print(f"  youtube lane {self.name}: {str(why)[:80]} at {time.strftime('%H:%M:%S')} - YouTube rests on this "
              f"connection for {secs // 60} min; the other sources carry on")

    def spend(self, n=1, kind="api"):
        """count a request against this connection's hourly and daily budget (kept across runs); resting / over budget
        -> Blocked, so a block seen by one worker stops the others before their next request.
        kind "media" (stream byte ranges) has its own budget unless BROLL_YT_SHARED_BUDGET=1."""
        if not self.ok():
            raise Blocked(f"lane resting until {time.strftime('%H:%M', time.localtime(self.rest_until))}")
        media = kind == "media" and not SHARED_BUDGET
        key, ph, pd, what = ("mlog", MEDIA_PER_HOUR, MEDIA_PER_DAY, " media") if media else ("log", PER_HOUR, PER_DAY, "")
        now = time.time()
        with _SLOCK:
            st = _state()
            d = st.setdefault(self.name, {})
            day = [t for t in d.get(key, []) if t > now - 86400]
            hour = [t for t in day if t > now - 3600]
            if len(hour) + n > ph:
                wait = int(hour[0] + 3600 - now) + 1 if hour else 60
                self.budget_free = now + wait
                raise Blocked(f"hourly budget of {ph}{what} requests used (free again in {wait // 60 + 1} min)")
            if len(day) + n > pd:
                wait = int(day[0] + 86400 - now) + 1 if day else 3600
                self.budget_free = now + wait
                raise Blocked(f"daily budget of {pd}{what} requests used (free again in {wait // 3600 + 1} h)")
            d[key] = day + [round(now, 1)] * n
            _save(st)

    def pace(self, kind="api"):
        """wait a random gap since this connection's previous request of the same kind (bursts look like a bot)"""
        lo, hi = GAP_MEDIA if kind == "media" else GAP_API
        with self.lock:
            now = time.time()
            at = max(now, self._next[kind])
            self._next[kind] = at + random.uniform(lo, hi)
        if at > now:
            time.sleep(at - now)

    def request(self, method, url, kind, log_kind=None, **kw):
        """one paced, budgeted, logged HTTP request to YouTube on this connection"""
        self.pace(kind)
        self.spend(kind=kind)
        if self._sess is None:
            self._sess = requests.Session()
            self._sess.cookies = _NoCookies()
        t0 = time.time()
        try:
            r = self._sess.request(method, url, proxies=self.requests_proxies(), timeout=kw.pop("timeout", 25), **kw)
        except requests.RequestException as e:
            _log(self, log_kind or kind, "error", err=type(e).__name__)
            raise
        _log(self, log_kind or kind, r.status_code, bytes=len(r.content), secs=round(time.time() - t0, 2))
        if r.status_code == 429 or "/sorry/" in r.url:
            raise Blocked(f"HTTP 429 on {log_kind or kind}")
        return r

    def requests_proxies(self):
        return {"http": self.proxy, "https": self.proxy} if self.proxy else None

    # the anonymous visitor ID from YouTube's answers, sent back as a header for the rest of the run (memory only)
    @property
    def visitor(self):
        return getattr(self, "_visitor", None)

    def keep_visitor(self, v):
        if v and not self.visitor:
            self._visitor = v


def proxy_url(line):
    """"host:port:user:pass" or "host:port", as most sellers write them -> the http:// address requests wants"""
    if "://" in line:
        return line
    p = line.split(":", 3)
    if len(p) == 4:
        return f"http://{urllib.parse.quote(p[2], safe='')}:{urllib.parse.quote(p[3], safe='')}@{p[0]}:{p[1]}"
    return "http://" + line


def load_lanes(path=None):
    items = [p.strip() for p in (os.environ.get("BROLL_PROXIES") or "").split(",") if p.strip()]
    f = path or os.environ.get("BROLL_PROXIES_FILE")
    if f and Path(f).exists():
        items += [ln.strip() for ln in Path(f).read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]
    lanes = [] if no_direct() and items else [Lane(None)]          # refuses when neither is allowed
    return lanes + [Lane(proxy_url(p)) for p in dict.fromkeys(items)]


class LanePool:
    """hands a free, rested lane to each worker; None when every lane is resting (YouTube is then skipped)"""

    def __init__(self, lanes, per_lane=3):
        """per_lane: workers one connection serves at the same time (they share its pacer and budget)"""
        self.lanes = lanes
        self.q = queue.Queue()
        for _ in range(per_lane):
            for ln in lanes:
                self.q.put(ln)

    def take(self, timeout=600):
        t_end = time.time() + timeout
        while time.time() < t_end:
            if not any(ln.ok() for ln in self.lanes):
                return None
            try:
                ln = self.q.get(timeout=1)
            except queue.Empty:
                continue
            if ln.ok():
                return ln
            self.q.put(ln)
        return None

    def give(self, ln):
        self.q.put(ln)


# ---------------------------------------------------------------- innertube API
def _api(lane, ep, body, client="web", label=None):
    c, num = _client(client)
    vis = lane.visitor
    if vis:
        c["visitorData"] = vis
    h = {"Content-Type": "application/json", "User-Agent": c.get("userAgent") or lane.ua,
         "X-YouTube-Client-Name": str(num), "X-YouTube-Client-Version": c["clientVersion"],
         "Origin": "https://www.youtube.com", "Accept": "*/*", "Accept-Language": "en-us,en;q=0.5"}
    if vis:
        h["X-Goog-Visitor-Id"] = vis
    r = lane.request("POST", f"https://www.youtube.com/youtubei/v1/{ep}?prettyPrint=false", "api",
                     log_kind=label or f"{ep}:{client}", json={"context": {"client": c}, **body}, headers=h)
    if r.status_code == 403:
        raise Blocked(f"HTTP 403 on the {ep} API")
    r.raise_for_status()
    j = r.json()
    lane.keep_visitor((j.get("responseContext") or {}).get("visitorData"))
    return j


def _secs(txt):
    try:
        n = 0
        for p in str(txt).split(":"):
            n = n * 60 + int(p)
        return n
    except ValueError:
        return 0


def _text(o):
    if not o:
        return ""
    return o.get("simpleText") or "".join(r.get("text", "") for r in o.get("runs") or [])


def _walk(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            else:
                yield from _walk(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v, key)


def _parse_search(j):
    out = []
    for v in _walk(j.get("contents") or j, "videoRenderer"):
        vid = v.get("videoId")
        if not vid:
            continue
        own = (v.get("ownerText") or v.get("longBylineText") or {}).get("runs") or [{}]
        url = (((v.get("navigationEndpoint") or {}).get("commandMetadata") or {}).get("webCommandMetadata") or {}).get("url", "")
        badges = [((b.get("metadataBadgeRenderer") or {}).get("label") or "") for b in v.get("badges") or []]
        out.append({"id": vid, "title": _text(v.get("title")), "duration": _secs(_text(v.get("lengthText"))),
                    "channel": own[0].get("text"),
                    "channel_id": (((own[0].get("navigationEndpoint") or {}).get("browseEndpoint")) or {}).get("browseId"),
                    "views": _secs(re.sub(r"\D", "", _text(v.get("viewCountText"))) or "0"),
                    "published": _text(v.get("publishedTimeText")), "badges": [b for b in badges if b],
                    "thumbnail": ((v.get("thumbnail") or {}).get("thumbnails") or [{}])[-1].get("url"),
                    "shorts": "/shorts/" in url, "live": not v.get("lengthText")})
    return out


def _search_ytdlp(query, lane, limit, cc):
    """the old way (yt-dlp flat search: a page + the search API); used only when the direct search can't be read"""
    url = "https://www.youtube.com/results?search_query=" + requests.utils.quote(query) + (f"&sp={CC_FILTER}" if cc else "")
    with _ydl(lane, extract_flat=True, playlistend=limit) as y:
        info = y.extract_info(url, download=False)
    return [{"id": e["id"], "title": e.get("title") or "", "duration": e.get("duration") or 0,
             "channel": e.get("channel") or e.get("uploader"), "channel_id": e.get("channel_id"),
             "views": e.get("view_count") or 0, "badges": [], "shorts": "/shorts/" in (e.get("url") or ""),
             "thumbnail": ((e.get("thumbnails") or [{}])[-1]).get("url"), "live": False}
            for e in (info or {}).get("entries") or [] if e.get("id")]


def search_raw(query, lane, cc=True, limit=20):
    """every video of one search, cached on disk for 14 days (same query + filter = no request)"""
    key = f"{' '.join(query.lower().split())}|cc={int(bool(cc))}"
    hit = _cache_get("search", key, ttl=SEARCH_TTL)
    if hit is not None:
        return hit
    body = {"query": query}
    if cc:
        body["params"] = CC_PARAMS
    try:
        j = _api(lane, "search", body, "web")
        res = _parse_search(j)
        if not res and '"videoId"' in json.dumps(j):  # videos in the answer but none read: the layout changed
            res = None
    except Blocked:
        raise
    except Exception as e:
        if _blocked_text(e):
            raise Blocked(str(e)) from e
        res = None
    if res is None:                                   # unreadable answer (YouTube changed its layout?): ask yt-dlp
        try:
            res = _search_ytdlp(query, lane, limit, cc)
        except Exception as e:
            if _blocked_text(e):
                raise Blocked(str(e)) from e
            res = []
    _cache_put("search", key, res)
    return res


def search(query, lane, limit=15, cc=True, min_dur=8, max_dur=3600):
    out, seen = [], set()
    for e in search_raw(query, lane, cc=cc)[: max(limit, 20)]:
        t, d = e.get("title") or "", e.get("duration") or 0
        if (e["id"] in seen or e.get("shorts") or e.get("live") or not (min_dur + 6 <= d <= max_dur)
                or BAD.search(t) or EPISODE.search(t) or _relevant(t, query) < 0.5):
            continue
        seen.add(e["id"])
        good = len(GOOD.findall(t)) + (1 if any(b in ("4K", "8K") for b in e.get("badges") or []) else 0)
        out.append(dict(e, good=good))
    out.sort(key=lambda e: -e["good"])
    return out[:limit]


# ---------------------------------------------------------------- lookup
_LOOK = {}
_LOOK_LOCK = threading.Lock()


def _bot_check(pr):
    ps = pr.get("playabilityStatus") or {}
    why = f"{ps.get('reason') or ''} {_text((ps.get('errorScreen') or {}).get('playerErrorMessageRenderer', {}).get('subreason'))}"
    return ps.get("status") == "LOGIN_REQUIRED" and _blocked_text(why)


def _expiry(url):
    try:
        return float(urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["expire"][0])
    except (KeyError, ValueError, IndexError):
        return time.time() + 3 * 3600


def _fmt_entry(f, client):
    m = re.match(r'(\w+)/(\w+);\s*codecs="([^"]+)"', f.get("mimeType") or "")
    kind, ext, codecs = (m.groups() if m else ("", "", ""))
    ext = {"mp4": "mp4" if kind == "video" else "m4a", "webm": "webm" if kind == "video" else "webm"}.get(ext, ext)
    at = f.get("audioTrack") or {}
    note = " ".join(x for x in (at.get("displayName"), f.get("qualityLabel")) if x)
    d = {"format_id": str(f.get("itag")), "ext": ext, "url": f.get("url"), "protocol": "https",
         "width": f.get("width"), "height": f.get("height"), "fps": f.get("fps"),
         "vcodec": codecs if kind == "video" else "none", "acodec": codecs if kind == "audio" else "none",
         "filesize": int(f["contentLength"]) if f.get("contentLength") else None, "tbr": (f.get("bitrate") or 0) / 1000,
         "format_note": note, "language": (at.get("id") or "").split(".")[0] or None,
         "language_preference": 10 if "original" in (at.get("displayName") or "").lower() else (5 if at.get("audioIsDefault") else -1),
         "_client": client}
    for k in ("initRange", "indexRange"):
        if f.get(k):
            d[k] = [int(f[k]["start"]), int(f[k]["end"])]
    return d


def _pick_video(fmts):
    """720-1080p H.264 video-only mp4 with a direct URL (no cipher, no n challenge), 30 fps or less first"""
    ok = [f for f in fmts if f["url"] and f["ext"] == "mp4" and f["vcodec"].startswith("avc1") and f["acodec"] == "none"
          and 720 <= (f.get("height") or 0) <= 1080 and not re.search(r"[?&]n=", f["url"])]
    ok.sort(key=lambda f: ((f.get("fps") or 30) <= 30, f.get("height") or 0, f.get("tbr") or 0), reverse=True)
    return ok[0] if ok else None


def _captions(pr):
    subs, auto = {}, {}
    for t in ((pr.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {}).get("captionTracks") or []:
        u, lang = t.get("baseUrl"), t.get("languageCode")
        if not u or not lang:
            continue
        sep = "&" if "?" in u else "?"
        entry = [{"ext": "json3", "url": f"{u}{sep}fmt=json3"}, {"ext": "srv3", "url": f"{u}{sep}fmt=srv3"}]
        if t.get("kind") == "asr":
            auto[f"{lang}-orig"] = auto[lang] = entry
        else:
            subs[lang] = entry
    return subs, auto


def _player_fast(vid, lane, client):
    """one player request with an app client that needs no JavaScript and no token -> info dict, or None"""
    body = {"videoId": vid, "playbackContext": {"contentPlaybackContext": {"html5Preference": "HTML5_PREF_WANTS"}},
            "contentCheckOk": True, "racyCheckOk": True}
    pr = _api(lane, "player", body, client, label=f"player:{client}")
    if _bot_check(pr):              # a request without a visitor session gets this from any IP: not a sign about the IP
        return None, f"{client}: bot check (no visitor session)"
    vd = pr.get("videoDetails") or {}
    if vd.get("videoId") not in (None, vid):
        raise Blocked("YouTube answered with another video (the IP is likely being blocked)")
    st = (pr.get("playabilityStatus") or {}).get("status")
    sd = pr.get("streamingData") or {}
    fmts = [_fmt_entry(f, client) for f in sd.get("adaptiveFormats") or []]
    best = _pick_video(fmts)
    if st != "OK" or not best:
        return None, f"{client}: {st} {(pr.get('playabilityStatus') or {}).get('reason') or ''}".strip() + \
            ("" if best or st != "OK" else f" (no 720-1080p H.264 stream; best {max([f.get('height') or 0 for f in fmts] or [0])}p)")
    subs, auto = _captions(pr)
    mf = (pr.get("microformat") or {}).get("playerMicroformatRenderer") or {}
    info = {"id": vid, "title": vd.get("title"), "duration": int(vd.get("lengthSeconds") or 0) or None,
            "channel": vd.get("author"), "uploader": vd.get("author"), "channel_id": vd.get("channelId"),
            "view_count": int(vd.get("viewCount") or 0) or None, "description": vd.get("shortDescription"),
            "upload_date": (mf.get("uploadDate") or mf.get("publishDate") or "")[:10].replace("-", "") or None,
            "formats": fmts, "subtitles": subs, "automatic_captions": auto,
            **{k: best.get(k) for k in ("url", "ext", "protocol", "width", "height", "fps", "vcodec", "filesize",
                                        "format_id", "initRange", "indexRange")},
            "http_headers": {"User-Agent": lane.ua, "Accept": "*/*", "Accept-Language": "en-us,en;q=0.5",
                             "Origin": "https://www.youtube.com", "Referer": "https://www.youtube.com/"},
            "_client": client, "_via": "innertube"}
    return info, None


def _ydl(lane, **kw):
    """a yt-dlp instance whose every request goes through this lane's pacer, budget and log"""
    import yt_dlp
    o = {"quiet": True, "no_warnings": True, "socket_timeout": 20, **kw}
    if lane.proxy:
        o["proxy"] = lane.proxy
    o.setdefault("js_runtimes", {"deno": {}, "node": {}})       # JS challenge solving (EJS); a missing runtime is skipped

    class _Counted(yt_dlp.YoutubeDL):
        def urlopen(self, req):
            url = req if isinstance(req, str) else getattr(req, "url", "")
            host = urllib.parse.urlparse(url).netloc
            yt = re.search(r"(youtube\.com|googlevideo\.com|ytimg\.com|youtu\.be)$", host)
            if yt:
                lane.pace("media" if "googlevideo" in host else "api")
                lane.spend(kind="media" if "googlevideo" in host else "api")
            path = urllib.parse.urlparse(url).path
            kind = "ytdlp:" + ("player" if "/player" in path else "search" if "/search" in path or "/results" in path
                               else "watch" if "/watch" in path else "js" if path.endswith(".js") else
                               "next" if "/next" in path else "browse" if "/browse" in path else path.strip("/")[:20] or "home")
            try:
                r = super().urlopen(req)
            except Exception as e:
                if yt:
                    _log(lane, kind, getattr(getattr(e, "response", None), "status", None) or "error")
                raise
            if yt:
                _log(lane, kind, getattr(r, "status", 200))
            return r

    return _Counted(o)


def _player_ytdlp(vid, lane, full=False, clients=None):
    """yt-dlp's own extraction. clients: its player clients to use (None = its default order, with JS challenges and
    any PO-token plugin installed). The HLS / DASH manifests are skipped (one request each, never used here)."""
    ea = {} if full else {"skip": ["hls", "dash", "translated_subs"]}     # full: every field, as plain yt-dlp gives it
    if clients:
        ea["player_client"] = list(clients)        # (not player_skip=configs: yt-dlp 2026.12.6 crashes on it)
    try:
        with _ydl(lane, format=FMT, noplaylist=True, **({"extractor_args": {"youtube": ea}} if ea else {})) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
    except Exception as e:
        if _blocked_text(e):
            raise Blocked(str(e)[:200]) from e
        raise RuntimeError(str(e)[:200]) from e
    if not info.get("url"):
        raise RuntimeError("no 720-1080p H.264 stream")
    return dict(info, _via="yt-dlp", _client=_url_client(info.get("url")))


def _url_client(url):
    """the player client a stream URL was issued to (its c= parameter, e.g. VISIONOS, TVHTML5)"""
    try:
        return urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("c", [None])[0]
    except (TypeError, ValueError):
        return None


def lookup(vid, lane, full=False, fresh=False):
    """the stream of one video: the direct URL of its 720-1080p H.264 video-only stream (+ the page facts).
    full=True: yt-dlp's complete info with its default settings (chapters, every format and caption track), the old
    lookup, for callers that need it (reap_channel.py).
    Two requests (yt-dlp's light path: watch page + visionos); its full client order only when that finds no stream at
    all (a video that simply has no 720-1080p H.264 stream is not asked again). Cached until the stream URL expires
    (the URL is tied to the connection's IP, so the cache is per connection)."""
    key = f"{vid}|{lane.name}|{'full' if full else 'fast'}"
    with _LOOK_LOCK:
        hit = None if fresh else _LOOK.get(key)
    if hit is None and not fresh:
        hit = _cache_get("lookup", key)
    if hit is not None:
        if isinstance(hit, str):
            raise RuntimeError(hit)
        if not hit.get("url") or time.time() < _expiry(hit["url"]) - 900:
            return hit
    if full:
        info = _player_ytdlp(vid, lane, full=True)
        _store_look(key, info)
        return info
    errs = []
    for client in ([] if fresh else FAST_CLIENTS):
        try:
            info, why = _player_fast(vid, lane, client)
        except Blocked:
            raise
        except Exception as e:
            info, why = None, f"{client}: {str(e)[:100]}"
        if info:
            _store_look(key, info)
            return info
        errs.append(why)
    info = None
    if YTDLP_LIGHT and not fresh:
        try:
            info = _player_ytdlp(vid, lane, clients=YTDLP_LIGHT)
        except Blocked:
            raise
        except Exception as e:
            errs.append(f"yt-dlp {'+'.join(YTDLP_LIGHT)}: {str(e)[:100]}")
            if re.search(r"no 720-1080p|requested format is not available", str(e), re.I):            # the video was read: it just has no such stream
                with _LOOK_LOCK:
                    _LOOK[key] = errs[-1]
                _cache_put("lookup", key, errs[-1], exp=time.time() + 7 * 86400)
                raise RuntimeError(errs[-1]) from e
    if info:
        _store_look(key, info)
        return info
    try:
        info = _player_ytdlp(vid, lane)
    except Blocked:
        raise
    except Exception as e:
        msg = "; ".join(errs + [f"yt-dlp: {str(e)[:120]}"])
        with _LOOK_LOCK:
            _LOOK[key] = msg
        if not re.search(r"(?i)timed? ?out|connection|temporar", msg):
            _cache_put("lookup", key, msg, exp=time.time() + 86400)
        raise RuntimeError(msg) from e
    _store_look(key, info)
    return info


def _store_look(key, info):
    with _LOOK_LOCK:
        _LOOK[key] = info
    if info.get("url"):
        slim = {k: v for k, v in info.items() if not k.startswith("__") and k not in ("requested_formats", "thumbnails",
                                                                                       "_format_sort_fields")}
        _cache_put("lookup", key, slim, exp=_expiry(info["url"]) - 900)


def useful_spans(info, span, lo=0.0, hi=None, piece=40.0):
    """the parts of a long video most likely to hold its best moments, `span` s in all, from what the one lookup already
    gave (no request): YouTube's "most replayed" curve (heatmap, read from the watch page) when it exists, else one
    `span` from `lo`. Pieces of `piece` s around the hottest points, merged, inside [lo, hi]. -> [(a, b), ...] sorted."""
    dur = float(info.get("duration") or 0)
    hi = dur if hi is None else hi
    heat = [h for h in info.get("heatmap") or [] if h.get("end_time", 0) > lo and h.get("start_time", 0) < hi]
    if not heat or hi - lo <= span:
        return [(lo, min(hi, lo + span))]
    heat.sort(key=lambda h: -(h.get("value") or 0))
    out = []
    for h in heat:
        if sum(b - a for a, b in out) >= span:
            break
        c = (h["start_time"] + h["end_time"]) / 2
        a, b = max(lo, c - piece / 2), min(hi, c + piece / 2)
        out.append((a, b))
        out.sort()
        merged = []
        for a, b in out:                              # overlapping or near (< 10 s gap) pieces become one download
            if merged and a <= merged[-1][1] + 10:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        out = merged
    return [(round(a, 1), round(b, 1)) for a, b in out]


# ---------------------------------------------------------------- byte ranges of the DASH stream
def _range(info, lane, pos, e):
    """one byte-range request [pos, e] of the stream (3 tries on network errors; 403 is never retried here)"""
    hdr = info.get("http_headers") or {}
    sep = "&" if "?" in info["url"] else "?"
    for attempt in range(3):
        try:
            r = lane.request("GET", f"{info['url']}{sep}range={pos}-{e}", "media", log_kind="media", headers=hdr,
                             timeout=max(30, (e - pos) / (1 << 20) * 4))     # a 48 MB range at ~0.7 MB/s takes ~70 s
            if r.status_code == 403:
                lane.refused += 1
                if lane.refused >= 3:
                    raise Blocked("HTTP 403 on three stream requests in a row")
                raise StreamRefused("HTTP 403 on the stream")
            r.raise_for_status()
            if not r.content:
                raise RuntimeError("empty byte range")
            lane.refused = 0
            return r.content
        except (Blocked, StreamRefused):
            raise
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 + 2 * attempt)


def _get(info, lane, a, b, streams=None, fh=None, base=0):
    """bytes [a, b] of the stream in requests of CHUNK bytes; `streams` of them at once (default STREAMS). With fh, each
    piece is written at base + (its offset - a) as it lands and nothing is held in memory; otherwise the bytes return."""
    streams = max(1, streams or STREAMS)
    pieces, pos = [], a
    while pos <= b:
        pieces.append((pos, min(b, pos + CHUNK - 1)))
        pos += CHUNK
    out = None if fh is not None else bytearray(b - a + 1)
    wl = threading.Lock()

    def one(pe):
        p0, p1 = pe
        data, at = b"", p0
        while at <= p1:                               # a short answer: ask for the rest of this piece
            d = _range(info, lane, at, p1)
            data += d
            at += len(d)
        with wl:
            if fh is not None:
                fh.seek(base + p0 - a)
                fh.write(data)
            else:
                out[p0 - a: p0 - a + len(data)] = data
        return len(data)

    if streams == 1 or len(pieces) == 1:
        for pe in pieces:
            one(pe)
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(min(streams, len(pieces))) as ex:
            for f in [ex.submit(one, pe) for pe in pieces]:
                f.result()                            # the first Blocked / StreamRefused / error is raised here
    return None if fh is not None else bytes(out)


def _u(b, i, n):
    return int.from_bytes(b[i:i + n], "big")


def _parse_index(head):
    i, moov_end, sidx = 0, None, None
    while i + 8 <= len(head):
        sz, typ, hl = _u(head, i, 4), head[i + 4:i + 8], 8
        if sz == 1:
            sz, hl = _u(head, i + 8, 8), 16
        if sz < 8:
            return None, None
        if typ == b"moov":
            moov_end = i + sz
        elif typ == b"sidx":
            sidx = (i, sz, hl)
            break
        elif typ in (b"moof", b"mdat"):
            break
        i += sz
    return moov_end, sidx


def _index(info, lane):
    """(init segment, [(t0, t1, byte0, byte1)]) of a fragmented mp4, or None. Cached on disk per video stream:
    a second window of the same video costs one request."""
    ckey = f"{info.get('id') or info.get('url', '')[:80]}|{info.get('format_id')}|{info.get('filesize')}"
    hit = _cache_get("sidx", ckey) if info.get("id") else None
    if hit:
        return base64.b64decode(hit["init"]), [tuple(s) for s in hit["segs"]]
    size = info.get("filesize") or info.get("filesize_approx") or 0
    end = info["indexRange"][1] if info.get("indexRange") else (min(65535, size - 1) if size else 65535)
    head = _get(info, lane, 0, end)
    moov_end, sidx = _parse_index(head)
    if not moov_end or not sidx:
        return None
    s0, ssz, hl = sidx
    if s0 + ssz > len(head):
        head += _get(info, lane, len(head), s0 + ssz - 1)
    p = s0 + hl
    ver = head[p]
    p += 8
    ts = _u(head, p, 4)
    p += 4
    if ver == 0:
        ept, first = _u(head, p, 4), _u(head, p + 4, 4)
        p += 8
    else:
        ept, first = _u(head, p, 8), _u(head, p + 8, 8)
        p += 16
    p += 2
    cnt = _u(head, p, 2)
    p += 2
    off, t, segs = s0 + ssz + first, ept, []
    for _ in range(cnt):
        rsz, d = _u(head, p, 4) & 0x7FFFFFFF, _u(head, p + 4, 4)
        p += 12
        segs.append((t / ts, (t + d) / ts, off, off + rsz - 1))
        off += rsz
        t += d
    if not (segs and ts):
        return None
    if info.get("id"):
        _cache_put("sidx", ckey, {"init": base64.b64encode(head[:moov_end]).decode(), "segs": segs})
    return head[:moov_end], segs


def window(info, lane, start, dur, path, streams=None):
    """the fragments covering [start, start+dur] -> a playable mp4 at path; returns its start time in the video.
    streams: byte ranges fetched at once (default BROLL_YT_STREAMS); they share the lane's pacer and budget."""
    idx = _index(info, lane) if info.get("protocol") in ("https", "http") and info.get("ext") in ("mp4", "m4a") else None
    if idx:
        init, segs = idx
        base = segs[0][0]
        sel = [s for s in segs if s[1] - base > start and s[0] - base < start + dur]
        if sel:
            tmp = Path(str(path) + ".part")
            with open(tmp, "wb") as fh:                # streamed to disk piece by piece (a whole video is 100+ MB)
                fh.write(init)
                _get(info, lane, sel[0][2], sel[-1][3], streams=streams, fh=fh, base=len(init))
            tmp.replace(path)
            return sel[0][0] - base
    # not a fragmented mp4: ffmpeg reads the window from the stream URL in 10 MB requests (counted as one)
    lane.pace("media")
    lane.spend(kind="media")
    env = dict(os.environ, **({"http_proxy": lane.proxy, "https_proxy": lane.proxy} if lane.proxy else {}))
    ua = (info.get("http_headers") or {}).get("User-Agent", lane.ua)
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-user_agent", ua, "-request_size", str(10 << 20), "-ss", f"{start:.2f}",
                        "-t", f"{dur:.2f}", "-i", info["url"], "-an", "-c", "copy", str(path)],
                       capture_output=True, text=True, timeout=120, env=env)
    _log(lane, "media:ffmpeg", p.returncode)
    if p.returncode != 0:
        if _blocked_text(p.stderr):
            raise Blocked(p.stderr[-120:])
        if "403" in p.stderr:
            raise StreamRefused("HTTP 403 on the stream (ffmpeg)")
        raise RuntimeError("window download failed: " + p.stderr[-120:])
    return start


# ---------------------------------------------------------------- is the file whole?
RANGE_S, LONG_S = 420, 2400              # a video over LONG_S is asked for in ranges of about RANGE_S


def _facts(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,bit_rate,duration:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        j = json.loads(r.stdout)
        return float(j["format"].get("duration") or 0), j.get("streams") or []
    except (ValueError, KeyError, TypeError):
        return 0.0, []


def short(path, secs=None):
    """why this file is not whole, or None. The header of a download that ended early still gives the full length, so the size is
    compared with bit rate x duration, and one second near the end is decoded. secs: the length that was asked for"""
    p = Path(path)
    if not p.exists() or p.stat().st_size < 1000:
        return "no file" if not p.exists() else "empty file"
    dur, streams = _facts(p)
    if not dur or not any(s.get("codec_type") == "video" for s in streams):
        return "not a readable video"
    if secs and dur < 0.9 * secs - 1:
        return f"{dur:.0f} s long, {secs:.0f} s asked for"
    want = sum(int(s["bit_rate"]) * float(s.get("duration") or dur) / 8 for s in streams if str(s.get("bit_rate") or "").isdigit())
    if want and p.stat().st_size < 0.9 * want:
        return f"{p.stat().st_size / 1e6:.1f} MB of about {want / 1e6:.0f}"
    vdur = next((float(s.get("duration") or dur) for s in streams if s.get("codec_type") == "video"), dur)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{max(0.0, vdur - 2.5):.2f}", "-t", "1", "-i", str(p), "-map", "0:v:0", "-an",
                        "-vf", "scale=16:16,format=gray", "-f", "rawvideo", "-"], capture_output=True, stdin=subprocess.DEVNULL, timeout=180)
    return None if len(r.stdout) >= 256 else f"no picture at {max(0.0, vdur - 2.5):.0f} s, near its end"


def ranges(secs, each=RANGE_S):
    """[(start, end)] to ask for: one for a video of 40 minutes or less"""
    n = 1 if secs <= LONG_S else round(secs / each)
    return [(round(i * secs / n), round((i + 1) * secs / n)) for i in range(n)]


def join(out, parts):
    """parts of one video, in order, joined without encoding again; stops on a part that is not whole"""
    bad = [f"{Path(p).name}: {why}" for p in parts for why in [short(p)] if why]
    if bad:
        raise SystemExit("not joined, ask again for " + "; ".join(bad))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lst, tmp = out.with_suffix(".parts.txt"), out.with_suffix(".joining.mp4")
    lst.write_text("".join("file '" + Path(p).resolve().as_posix().replace("'", "'\\''") + "'\n" for p in parts), encoding="utf-8")
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
                        "-movflags", "+faststart", str(tmp)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    lst.unlink(missing_ok=True)
    want, got = sum(_facts(x)[0] for x in parts), _facts(tmp)[0] if tmp.exists() else 0
    why = p.stderr.strip()[-200:] if p.returncode else short(tmp)
    if why or abs(got - want) > 0.5 + 0.2 * len(parts):
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"not joined: {why or f'{got:.1f} s out of {want:.1f} s'}")
    tmp.replace(out)
    return got


# ---------------------------------------------------------------- checks + cut
def hard_cuts(path, fps=10):
    """times (s into the file) of hard cuts / flashes, from a 64x36 grey decode"""
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-an", "-vf", f"fps={fps},scale=64:36,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True, timeout=120)
    a = np.frombuffer(p.stdout, np.uint8)
    if a.size < 64 * 36 * 3:
        return []
    a = a[: a.size // (64 * 36) * 64 * 36].reshape(-1, 36, 64).astype(np.int16)
    d = np.abs(np.diff(a, axis=0)).mean(axis=(1, 2))
    thr = max(18.0, float(np.median(d)) * 6)
    return [(i + 1) / fps for i in range(len(d)) if d[i] > thr]


def cut(src, dest, off, dur):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{off:.3f}", "-t", f"{dur:.2f}", "-i", str(src), "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(dest)], capture_output=True, text=True, timeout=300)
    return p.returncode == 0 and Path(dest).exists() and Path(dest).stat().st_size > 5000


def starts_for(total, need, n=3):
    """moments to try: past the intro, before the outro, spread out. The body of the video: from max(min(12 %, 20 s),
    min(15 %, 25 s)) to total - max(min(10 %, 15 s), max(10 %, 15 s)) (3 s / 2 s under 90 s; lead_in.body_range)"""
    if total >= 90:
        head, tail = max(min(total * 0.12, 20.0), min(total * 0.15, 25.0)), max(total * 0.10, 15.0)
    else:
        head, tail = max(min(total * 0.12, 20.0), 3.0), max(min(total * 0.1, 15.0), 2.0)
    lo, hi = head, max(0.0, total - need - tail)
    if hi <= lo:
        return [max(0.0, (total - need) / 2)]
    return [lo + (hi - lo) * f for f in (0.35, 0.65, 0.1, 0.9)[:n]]


def grab(video, lane, dest, need, tmpdir):
    """one clean take of `need` s from a found video -> dest, or None. Raises Blocked."""
    info = lookup(video["id"], lane)
    retried = False
    for st in starts_for(video["duration"], need):
        win = Path(tmpdir) / f"{video['id']}_{int(st)}.win.mp4"
        try:
            try:
                t0 = window(info, lane, st, need + 3.0, win)
            except StreamRefused:
                if retried:
                    raise
                retried = True                                   # expired / refused URL: one fresh lookup through yt-dlp
                info = lookup(video["id"], lane, fresh=True)
                t0 = window(info, lane, st, need + 3.0, win)
            off = max(0.0, st - t0)
            # full-frame-rate scan of the window (clean_window.py): hard cuts, dissolves, the source's black frames and
            # slow dissolves within 0.05 s of the clip exclude it; one cut -> the clean take right after it; 2+ cuts in the
            # window = a montage: this video is left for this shot
            import clean_window
            bad = clean_window.bad_times_in(win)
            v = clean_window.judge(bad, off, need, pre=0.0)
            if not v["clean"]:
                if v["montage"]:
                    return None
                s2 = clean_window.find_clean(bad, max(off, v["after"] + clean_window.AFTER_CUT), need, off,
                                             clean_window.duration(win), pre=0.0, search=3.0)
                if s2 is None:
                    continue
                off = s2
            if cut(win, dest, off, need):
                ok, why = clean_window.check_clip(dest)        # the re-encoded clip, never the raw verdict alone
                if not ok:
                    Path(dest).unlink(missing_ok=True)
                    continue
                return {"start": round(st, 2), "width": info.get("width"), "height": info.get("height"), "fps": info.get("fps"),
                        "client": info.get("_client"), "via": info.get("_via")}
        finally:
            win.unlink(missing_ok=True)
    return None


def _same_title(a, b):
    wa, wb = (set(re.findall(r"[a-z0-9]+", t.lower())) - {"the", "a", "of", "in", "at", "and", "4k", "hd"} for t in (a, b))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.6


# ---------------------------------------------------------------- one query -> up to n clips
def fetch(query, need, out_dir, pool, n=3, cc=True, used=None, check=None, prefix="youtube"):
    """search `query`, keep up to n clean takes in out_dir. check(path) -> list of hard flags ([] = keep).
    used: a shared set of video ids already taken (one video gives one shot). Returns (kept, rejected) candidate dicts.
    A bot check rests the lane and returns what was kept so far: the caller's other providers fill the rest."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    used = used if used is not None else set()
    lane = pool.take()
    if lane is None:
        return [], []
    kept, rejected = [], []
    try:
        hits = search(query, lane, cc=cc, min_dur=need)
        for v in hits:
            if len(kept) >= n:
                break
            if v["id"] in used or any(_same_title(v["title"], k["title"]) for k in kept):
                continue                                 # (a re-upload of a clip already kept has nearly the same title)
            used.add(v["id"])
            dest = out_dir / f"{prefix}_{len(kept) + 1}.mp4"
            try:
                got = grab(v, lane, dest, need, out_dir)
            except Blocked as e:
                lane.rest(str(e))
                pool.give(lane)
                lane = pool.take()
                if lane is None:
                    break
                continue
            except Exception:
                continue
            if not got:
                continue
            page = f"https://www.youtube.com/watch?v={v['id']}"
            flags = check(dest) if check else []
            if flags:
                rejected.append({"file": dest.name, "provider": prefix, "page": page, "flags": flags})
                dest.unlink(missing_ok=True)
                continue
            kept.append({"provider": prefix, "kind": "video", "page": page, "url": page, "title": v["title"],
                         "author": v["channel"], "duration": need, "segment_from": got["start"],
                         "width": got["width"], "height": got["height"],
                         "licence": "CC BY (YouTube Creative Commons filter; confirm on the page)" if cc else "standard YouTube licence",
                         "file": dest.name})
    except Blocked as e:
        if lane:
            lane.rest(str(e))
    finally:
        if lane:
            pool.give(lane)
    return kept, rejected


def whole_wanted(ids, out, heights):
    """[(height, id, file)] still to fetch, all files of the first height before the next one"""
    out, ids = Path(out), list(dict.fromkeys(re.sub(r"^.*(?:v=|youtu\.be/|shorts/)([\w-]{11}).*$", r"\1", i) for i in ids))
    return [(h, i, out / str(h) / f"{i}.mp4") for h in heights for i in ids if not ((out / str(h) / f"{i}.mp4").exists() and not short(out / str(h) / f"{i}.mp4"))]


def whole(ids, out, pool, heights=(360, 1080)):
    """whole videos with their sound, one after the other on each connection. Stops at the first sign of a block. -> (files made, what is missing)"""
    import reap_channel
    made, missing = [], []
    todo = whole_wanted(ids, out, heights)
    for k, (h, vid, dest) in enumerate(todo):
        lane = pool.take()
        if lane is None:
            missing += [f"{v} {hh}p" for hh, v, _ in todo[k:]]
            print("no connection may ask YouTube now: wait about an hour, the files that are there are kept", flush=True)
            break
        dest.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        try:
            info = lookup(vid, lane, full=True)
            fmt = reap_channel._low_video(info, h) if h <= 480 else info
            if not fmt:
                raise RuntimeError(f"no {h}p stream")
            reap_channel.take(fmt, lane, 0.0, float(info.get("duration") or 0), dest, info)
            made.append(dest)
            print(f"  {h}p {vid}: {dest.stat().st_size / 1e6:.0f} MB in {time.time() - t0:.0f} s -> {dest}", flush=True)
        except Blocked as e:
            lane.rest(str(e))
            missing += [f"{v} {hh}p" for hh, v, _ in todo[k:]]
            print(f"  YouTube: {str(e)[:100]}: stopped at the first sign, run it again in about an hour (what is there is kept)", flush=True)
            break
        except Exception as e:
            missing.append(f"{vid} {h}p")
            print(f"  {vid} {h}p: {str(e)[:120]}", flush=True)
        finally:
            pool.give(lane)
    return made, missing


def behind(cmd, log):
    """start a command that goes on by itself; its words go to `log`. -> its process id"""
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=os.name != "nt",
                             creationflags=0x08000000 | 0x00000200 if os.name == "nt" else 0)
    return p.pid


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="?")
    ap.add_argument("--dur", type=float, default=4.0)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--out")
    ap.add_argument("--any-license", action="store_true", help="all of YouTube, not only Creative Commons")
    ap.add_argument("--proxies", help="file with one proxy per line")
    ap.add_argument("--log", action="store_true", help="print the requests logged per connection and kind, then exit")
    ap.add_argument("--since", type=float, default=3600, help="with --log: the last N seconds (default 3600)")
    ap.add_argument("--check", nargs="+", metavar="FILE", help="are these downloads whole? (exit 1 when one is not)")
    ap.add_argument("--ranges", type=float, metavar="SECONDS", help="the ranges to ask a downloader for, for a video of that length")
    ap.add_argument("--join", nargs="+", metavar="FILE", help="OUT.mp4 PART PART ...: join the parts of one video")
    ap.add_argument("--whole", nargs="+", metavar="ID", help="whole videos (ids or links) to study, into OUT/1080 (an id that starts with - : give the link)")
    ap.add_argument("--small-first", action="store_true", help="with --whole: 360p copies now, the 1080p files behind them")
    ap.add_argument("--wait", action="store_true", help="with --small-first: stay until the 1080p files are there too")
    ap.add_argument("--list", nargs="+", metavar="ID", help="print what to ask a downloader for, the small copies first")
    a = ap.parse_args()
    if a.whole or a.list:
        if not a.out:
            ap.error("--out is needed")
        out = Path(a.out).resolve()
        if a.list:
            for h in (360, 1080):
                print("now, all together, and look at them as they land:" if h == 360 else "at the same time, do not wait for them:")
                print("\n".join(f"  {i}  {h}p  -> {f}" for _, i, f in whole_wanted(a.list, out, (h,))) or "  (all there)")
            print("then: source.py yt --check on the files")
            return 0
        pool = LanePool(load_lanes(a.proxies), per_lane=1)
        first = (360, 1080) if a.wait and a.small_first else (360,) if a.small_first else (1080,)
        made, missing = whole(a.whole, out, pool, first)
        if a.small_first and not a.wait and not missing and whole_wanted(a.whole, out, (1080,)):
            ids = [f"https://youtu.be/{i}" for _, i, _ in whole_wanted(a.whole, out, (1080,))]
            pid = behind([sys.executable, str(Path(__file__).resolve()), "--whole", *ids, "--out", str(out), *(["--proxies", a.proxies] if a.proxies else [])], out / "1080.log")
            print(f"the small copies are there: look and measure now ({out / '360'}). {len(ids)} files in 1080p come behind them (process {pid}, {out / '1080.log'})")
        if missing:
            print("missing: " + ", ".join(missing))
        return 1 if missing else 0
    if a.check:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(short, a.check))
        for f, why in zip(a.check, res):
            print(f"{'ok   ' if not why else 'SHORT'} {f}" + (f": {why}: ask for it again" if why else ""))
        return 1 if any(res) else 0
    if a.ranges:
        print(" ".join(f"{x}-{y}" for x, y in ranges(a.ranges)))
        return 0
    if a.join:
        if len(a.join) < 3:
            ap.error("--join OUT.mp4 PART PART ...")
        print(f"{a.join[0]}: {join(a.join[0], a.join[1:]):.1f} s from {len(a.join) - 1} parts")
        return 0
    if a.log:
        for ln, kinds in log_summary(a.since).items():
            print(f"{ln}: {sum(kinds.values())} requests  " + "  ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
        return 0
    if not a.query or not a.out:
        ap.error("a query and --out are needed")
    pool = LanePool(load_lanes(a.proxies))
    t = time.time()
    kept, rej = fetch(a.query, a.dur, a.out, pool, n=a.n, cc=not a.any_license)
    for k in kept:
        print(k["file"], k["width"], k["height"], k["title"][:60])
    print(f"{len(kept)} clips, {len(rej)} rejected, {time.time() - t:.1f} s, lanes: {', '.join(l.name for l in pool.lanes)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
