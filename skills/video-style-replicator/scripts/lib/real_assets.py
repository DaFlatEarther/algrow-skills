#!/usr/bin/env python3
"""
Real, subject-specific pictures and clips for every shot of a plan, BEFORE any generic stock.

    python source.py real PLAN.json --out BROLL_DIR [--per-shot 6] [--only s02,s05]
                          [--exclude-channel UCxxxx --exclude-channel @handle] [--wiki https://wiki.example/api.php]
                          [--providers logo,official_yt,event_yt,x_media,appstore,site,wiki,commons,enwiki,archive,nasa]
                          [--dry-run] [--yt]   (no YouTube request unless --yt: official videos come from source.py library)

What it does, per shot:
  1. Works out the real subject of the line: shot["real"]["entities"] when the plan names them, otherwise the
     plan's topic entities that the line mentions, otherwise capitalised names in the line. Dates in the line
     ("May 2019", "January 5th, 2021") are read too.
  2. Resolves each entity on Wikidata (no key): official websites, logos (current one first), the rights holder's
     YouTube channels and X handles (the entity's own, then its developer / publisher / owner / organiser / parent),
     App Store and Google Play ids, Fandom wiki ids, start and end dates. The result is cached in
     BROLL_DIR/_real/entities.json: correct it there (a wrong match, a missing channel) and run again.
  3. Searches the real sources, most official first:
       logo        current brand logo: Wikidata P154 on Commons, else the wiki's "<name> logo" file, else Wikipedia
       official_yt the rights holder's own YouTube channel (search inside the channel, title must name the subject);
                   the video is read once, cut into scenes, and the scenes that best show the shot's "subject" are
                   cut out (SigLIP), 2-3 per shot. Every official video fetched in the run (YouTube or X) is kept in
                   _real/official_videos.json and scanned again for each later line: one trailer covers many lines,
                   and when YouTube is off (bot check, --no-yt) the X copy of the trailer still serves them
       event_yt    shot["real"]["event"] (e.g. "WWDC 2019"): the organiser's channel, the moment found in the video's
                   captions (shot["real"]["event_terms"]), then the best scenes around it
       x_media     videos and photos attached to the official X posts (Wayback list of post URLs + the public embed
                   endpoint, no login), near the line's date
       appstore    App Store screenshots (iTunes lookup, or the archived store page when the app is gone)
       site        the official site's media (og:image and big pictures; the Wayback copy when the site is gone)
       wiki        the game / product wiki (Fandom ids from Wikidata, or --wiki API URLs): screenshots, renders, logos
       commons     Wikimedia Commons files that name the subject (free licences)
       enwiki      the pictures used on the subject's Wikipedia article (non-free ones marked editorial)
       archive     Internet Archive films that name the subject (CC / public domain only)
       nasa        NASA library (space subjects only)
  4. Checks every file: clean_check (dark, blurry, low resolution, slideshow, burnt-in captions) and subject_check
     (SigLIP score against the shot's "subject"; presenters are a soft note for official / event footage). Real
     logos and interface inside official material are wanted, so text and UI are not rejected there; text that
     names another channel (@handle, subscribe, a URL that is not the subject's) is ("foreign_brand").
  5. Adds the kept files to BROLL_DIR/manifest.json under the shot (same format as source.py stock), with
     tier = official | real, kind = video | photo | screen | logo, the source page, the author, and a licence or
     an editorial-use note. source.py vision / pick ranks them against generic stock and writes CREDITS.md.

Plan fields used (all optional except id + line):
  {"topic": {"entities": ["Minecraft Earth"], "exclude_channels": ["UC..."]},
   "shots": [{"id": "s02", "line": "...", "dur": 3.9, "subject": "a phone showing blocks on a real street",
              "real": {"entities": ["Minecraft Earth"], "terms": ["castle", "table"], "date": "2019-05-17",
                       "want": ["official_yt", "appstore"], "yt_queries": ["reveal trailer"],
                       "event": "WWDC 2019", "event_terms": ["Minecraft"]}}]}
  "real": false on a shot = generic line, no real search (source.py stock takes it).

Rules kept: no cookies, no login, no proxies needed, no paid API. YouTube requests go through yt_fast's lanes
(hourly budget, rest after a bot check: the run then skips YouTube). Never pass the cloned channel's footage:
give its channel id / handle with --exclude-channel (or topic.exclude_channels); it is refused everywhere.
Official material is used as short, credited clips for commentary (editorial use): the licence field says so.
"""
import argparse
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clean_check  # noqa: E402
import sources  # noqa: E402
import subject_check  # noqa: E402
import yt_fast  # noqa: E402
from broll_search import http_get, UA, relevant  # noqa: E402

CACHE_LOCK = threading.Lock()
X_CACHE = {"dir": None}          # set by main(): BROLL_DIR/_real (Wayback answers slowly and not always: cached)
EDITORIAL = "editorial use (commentary): official material of the rights holder, short excerpt, credited"
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october "
                                          "november december".split())}
PROVIDERS_ALL = ["logo", "official_yt", "event_yt", "x_media", "appstore", "site", "wiki", "commons", "enwiki",
                 "archive", "nasa"]
SPACE = re.compile(r"(?i)\b(space|nasa|rocket|satellite|planet|moon|mars|spacecraft|astronaut|telescope|orbit)\b")
FOREIGN = re.compile(r"(?i)(subscribe|youtube\.com|youtu\.be|tiktok|patreon|twitch\.tv|instagram|@[a-z0-9_]{3,}|"
                     r"\bwww\.[a-z0-9-]+\.[a-z]{2,}|[a-z0-9-]+\.(com|net|org|tv|gg)\b)")
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")


def low_priority():
    """heavy work (SigLIP, ffmpeg) must not slow the user's computer: the shared priority level (priority.py)"""
    import priority
    priority.apply()


# ---------------------------------------------------------------- dates and subjects
DATE_RE = re.compile(r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december)"
                     r"(?:\s+(\d{1,2})(?:st|nd|rd|th)?)?(?:,?\s+(\d{4}))?|\b(?:in|by|since|until)\s+(\d{4})\b")


def line_dates(line, year_hint=None):
    """[(year, month or None, day or None)] read from the words of a line"""
    out = []
    for m in DATE_RE.finditer(line or ""):
        if m.group(4):
            out.append((int(m.group(4)), None, None))
            continue
        y = int(m.group(3)) if m.group(3) else year_hint
        if m.group(1).lower() == "may" and not (m.group(2) or m.group(3)):
            continue                               # "may" the verb
        if y:
            out.append((y, MONTHS[m.group(1).lower()], int(m.group(2)) if m.group(2) else None))
    return out


def date_window(shot, year_hint=None):
    """(t0, t1) unix seconds around the shot's date, or None"""
    real = shot.get("real") or {}
    if real.get("date"):
        parts = [int(x) for x in re.findall(r"\d+", str(real["date"]))]
        y, mo, d = (parts + [None, None])[:3]
    else:
        ds = line_dates(shot.get("line"), year_hint)
        if not ds:
            return None
        y, mo, d = ds[0]
    import calendar
    import datetime as dt
    if d:
        c = dt.datetime(y, mo, d, tzinfo=dt.timezone.utc).timestamp()
        return c - 3 * 86400, c + 4 * 86400
    if mo:
        a = dt.datetime(y, mo, 1, tzinfo=dt.timezone.utc).timestamp()
        return a - 2 * 86400, a + (calendar.monthrange(y, mo)[1] + 2) * 86400
    return dt.datetime(y, 1, 1, tzinfo=dt.timezone.utc).timestamp(), dt.datetime(y, 12, 31, tzinfo=dt.timezone.utc).timestamp()


CAPS = re.compile(r"\b([A-Z][\w'&.-]+(?:\s+(?:of|the|and|de|&)?\s*[A-Z0-9][\w'&.-]+)*)")
NOT_NAMES = set("in on at and but so the a an you your we our i it he she they this that what why how when where "
                "well honestly then there here also just".split()) | set(MONTHS)


def shot_entities(shot, topic_entities):
    real = shot.get("real") or {}
    if real.get("entities"):
        return list(real["entities"])
    line = shot.get("line") or ""
    low = line.lower()
    got = [e for e in topic_entities if e.lower() in low or e.split()[0].lower() in low]
    for m in CAPS.finditer(line):
        name = m.group(1).strip(" .,")
        if name.lower() in NOT_NAMES or name.split()[0].lower() in NOT_NAMES or len(name) < 3:
            continue
        if not any(name.lower() in e.lower() or e.lower() in name.lower() for e in got):
            got.append(name)
    return got


# ---------------------------------------------------------------- Wikidata profiles
def wd_get(params):
    r = http_get("https://www.wikidata.org/w/api.php", params={**params, "format": "json"}, timeout=30)
    r.raise_for_status()
    return r.json()


def wd_entity(qid, _c={}):
    if qid not in _c:
        r = http_get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", timeout=30)
        r.raise_for_status()
        _c[qid] = r.json()["entities"][qid]
    return _c[qid]


def claims(e, p):
    """[(value, qualifiers)] of a property"""
    out = []
    for c in (e.get("claims") or {}).get(p, []):
        if c.get("rank") == "deprecated":
            continue
        v = (c.get("mainsnak") or {}).get("datavalue", {}).get("value")
        if isinstance(v, dict):
            v = v.get("id") or v.get("time") or v.get("text") or v
        out.append((v, c.get("qualifiers") or {}))
    return out


def wd_time(v):
    m = re.match(r"\+?(\d{4})-(\d\d)-(\d\d)", str(v or ""))
    return "-".join(g for g in m.groups() if g != "00") if m else None


RELATED = {"P178": "developer", "P123": "publisher", "P127": "owner", "P749": "parent", "P664": "organiser",
           "P179": "series", "P361": "part of", "P144": "based on", "P176": "manufacturer"}


def wd_find(name):
    hits = wd_get({"action": "wbsearchentities", "search": name, "language": "en", "limit": 7}).get("search", [])
    nl = name.lower()
    exact = [h for h in hits if (h.get("label") or "").lower() == nl or nl in [a.lower() for a in h.get("aliases", [])]
             or (h.get("match") or {}).get("text", "").lower() == nl]
    return (exact or hits or [None])[0]


def profile(name, depth=1):
    h = wd_find(name)
    if not h:
        return {"name": name, "qid": None}
    e = wd_entity(h["id"])
    logos = []
    for v, q in claims(e, "P154"):
        logos.append({"file": v, "current": "P582" not in q})
    logos.sort(key=lambda x: not x["current"])
    p = {"name": name, "qid": h["id"], "label": (e.get("labels", {}).get("en") or {}).get("value", name),
         "description": (e.get("descriptions", {}).get("en") or {}).get("value", ""),
         "enwiki": (e.get("sitelinks", {}).get("enwiki") or {}).get("title"),
         "logos": logos, "image": [v for v, _ in claims(e, "P18")],
         "sites": [v for v, _ in claims(e, "P856")], "x": [v for v, _ in claims(e, "P2002")],
         "youtube": [v for v, _ in claims(e, "P2397")], "appstore": [v for v, _ in claims(e, "P3861")],
         "gplay": [v for v, _ in claims(e, "P3418")], "fandom": [v for v, _ in claims(e, "P6262")],
         "fandom_wiki": [v for v, _ in claims(e, "P4073")],
         "start": wd_time(next((v for p_ in ("P577", "P571", "P580", "P585") for v, _ in claims(e, p_)), None)),
         "end": wd_time(next((v for p_ in ("P2669", "P576", "P582") for v, _ in claims(e, p_)), None)),
         "related": []}
    if depth:
        seen = set()
        for prop, role in RELATED.items():
            for v, _ in claims(e, prop):
                if not isinstance(v, str) or not v.startswith("Q") or v in seen:
                    continue
                seen.add(v)
                try:
                    r = wd_entity(v)
                except requests.RequestException:
                    continue
                ryt = [x for x, _ in claims(r, "P2397")]
                if not ryt:                       # a series / brand without a channel: its organiser's or owner's
                    for p2 in ("P664", "P127", "P749", "P178", "P123", "P176"):
                        for v2, _ in claims(r, p2)[:1]:
                            try:
                                ryt = [x for x, _ in claims(wd_entity(v2), "P2397")]
                            except requests.RequestException:
                                ryt = []
                            if ryt:
                                break
                        if ryt:
                            break
                rl = [{"file": x, "current": "P582" not in q} for x, q in claims(r, "P154")]
                rl.sort(key=lambda x: not x["current"])
                p["related"].append({"role": role, "qid": v,
                                     "label": (r.get("labels", {}).get("en") or {}).get("value", v),
                                     "youtube": ryt, "x": [x for x, _ in claims(r, "P2002")],
                                     "logos": rl, "sites": [x for x, _ in claims(r, "P856")][:2]})
    return p


class Entities:
    """BROLL_DIR/_real/entities.json: one profile per name, editable by hand"""

    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, name):
        with CACHE_LOCK:
            if name in self.d:
                return self.d[name]
        try:
            p = profile(name)
        except requests.RequestException as e:
            print(f"  wikidata: {name}: {e}")
            p = {"name": name, "qid": None}
        with CACHE_LOCK:
            self.d[name] = p
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.d, indent=1, ensure_ascii=False), encoding="utf-8")
        return p


# ---------------------------------------------------------------- small helpers
def words(s):
    return [w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2 and w not in NOT_NAMES]


def overlap(title, terms):
    t = " " + " ".join(words(title.replace("_", " "))) + " "
    return sum(1 for w in terms if f" {w.rstrip('s')}" in t)


def safe(s, n=40):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)[:n].strip("_")


def get_html(url, timeout=25):
    try:
        r = http_get(url, timeout=timeout)
        if r.status_code == 200 and "html" in (r.headers.get("content-type") or ""):
            return r.text
    except requests.RequestException:
        pass
    return None


def wayback(url, when=None):
    """(raw HTML, snapshot page URL, timestamp, original URL) of the archived copy of url closest to `when`
    (YYYYMMDD), or (None, None, None, None)"""
    cf = Path(X_CACHE["dir"]) / "wayback" / (hashlib.md5(f"{url}|{when}".encode()).hexdigest()[:12] + ".json") \
        if X_CACHE["dir"] else None
    if cf and cf.exists():
        d = json.loads(cf.read_text(encoding="utf-8"))
        return d["html"], d["snap"], d["ts"], d["orig"]
    snap = {}
    for attempt in range(3):                         # the availability API answers empty now and then
        try:
            r = http_get("https://archive.org/wayback/available", params={"url": url, "timestamp": when or "2024"},
                         timeout=30)
            snap = ((r.json().get("archived_snapshots") or {}).get("closest") or {})
        except (requests.RequestException, ValueError):
            snap = {}
        if snap.get("available"):
            break
        time.sleep(3 * (attempt + 1))
    if not snap.get("available"):
        return None, None, None, None
    m = re.match(r"https?://web\.archive\.org/web/(\d+)/(.+)$", snap["url"])
    if not m:
        return None, None, None, None
    ts, orig = m.groups()
    htm = get_html(f"https://web.archive.org/web/{ts}id_/{orig}", 60) or get_html(f"https://web.archive.org/web/{ts}id_/{orig}", 90)
    if cf and htm:
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps({"html": htm, "snap": snap["url"], "ts": ts, "orig": orig}), encoding="utf-8")
    return htm, snap["url"], ts, orig


def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return (0, 0)


REFUSED = set()                 # hosts that answered 403 this run: not asked again, never worked around


def download(url, dest, timeout=60, max_mb=400):
    """True, or the reason it failed ("HTTP 403" = the host refuses this client: never worked around)"""
    if dest.exists() and dest.stat().st_size > 0:
        return True
    host = re.sub(r"^https?://([^/]+).*$", r"\1", url)
    if host in REFUSED:
        return "HTTP 403 earlier this run"
    try:
        with http_get(url, stream=True, timeout=timeout) as r:
            if r.status_code == 403:
                REFUSED.add(host)
            if r.status_code != 200:
                return f"HTTP {r.status_code}"
            tmp = dest.with_suffix(dest.suffix + ".part")
            n = 0
            with open(tmp, "wb") as fh:
                for ch in r.iter_content(1 << 16):
                    n += len(ch)
                    if n > max_mb << 20:
                        break
                    fh.write(ch)
        tmp.replace(dest)
        return dest.stat().st_size > 2000 or "empty file"
    except (requests.RequestException, OSError) as e:
        return type(e).__name__


def svg_to_png(src, dest, width=1600):
    """an SVG logo to a PNG with cairosvg, or inkscape / rsvg-convert when installed; False otherwise"""
    try:
        import cairosvg
        cairosvg.svg2png(url=str(src), write_to=str(dest), output_width=width)
        return True
    except Exception:
        pass
    for cmd in (["rsvg-convert", "-w", str(width), "-o", str(dest), str(src)],
                ["inkscape", str(src), "--export-type=png", f"--export-filename={dest}", f"--export-width={width}"]):
        try:
            if subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0 and dest.exists():
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


# ---------------------------------------------------------------- MediaWiki (Commons, Wikipedia, Fandom, any wiki)
def mw_imageinfo(api, titles, width=1920):
    out = {}
    for i in range(0, len(titles), 40):
        try:
            r = http_get(api, timeout=30, params={"action": "query", "format": "json", "titles": "|".join(titles[i:i + 40]),
                                                  "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
                                                  "iiurlwidth": width})
            if r.status_code != 200 or "json" not in (r.headers.get("content-type") or ""):
                return out
            for p in (r.json().get("query") or {}).get("pages", {}).values():
                if p.get("imageinfo"):
                    out[p["title"]] = p["imageinfo"][0]
        except (requests.RequestException, ValueError):
            return out
    return out


def mw_search_files(api, q, n=40):
    try:
        r = http_get(api, timeout=30, params={"action": "query", "format": "json", "list": "search", "srsearch": q,
                                              "srnamespace": 6, "srlimit": n})
        if r.status_code != 200 or "json" not in (r.headers.get("content-type") or ""):
            return None                                   # a bot check page: not worked around
        return [s["title"] for s in (r.json().get("query") or {}).get("search", [])]
    except (requests.RequestException, ValueError):
        return None


def mw_page_files(api, title):
    try:
        r = http_get(api, timeout=30, params={"action": "query", "format": "json", "titles": title, "prop": "images",
                                              "imlimit": 200, "redirects": 1})
        pages = (r.json().get("query") or {}).get("pages", {})
        return [i["title"] for p in pages.values() for i in p.get("images", [])]
    except (requests.RequestException, ValueError):
        return []


def file_kind(title, w=0, h=0):
    t = title.lower()
    if "logo" in t or "wordmark" in t:
        return "logo"
    if re.search(r"screen ?shot|screen|\bui\b|menu|interface|map|app", t) or (h and w and h > w * 1.4):
        return "screen"
    return "photo"


SKIP_FILE = re.compile(r"(?i)(icon|sprite|achievement|favicon|button|edit-ltr|symbol category|commons-logo|"
                       r"wiki\.png|ambox|question_book|\.ogg$|\.oga$|\.wav$|\.mp3$|\.pdf$|flag of)")


def wiki_candidates(api, label, terms, provider, tier, licence_note, article=None, n=8):
    """files of a MediaWiki wiki that name the subject and, when given, the shot's terms"""
    titles = []
    if article:
        titles += mw_page_files(api, article)
    for q in ([f"{label} {' '.join(terms)}"] if terms else []) + [label]:
        got = mw_search_files(api, q)
        if got is None:
            print(f"  {provider}: {api} refused the API (bot check or block): skipped")
            break
        titles += got
    titles = [t for t in dict.fromkeys(titles) if not SKIP_FILE.search(t)]
    if not titles:
        return []
    info = mw_imageinfo(api, titles)
    lw = words(label)
    out = []
    for t, ii in info.items():
        w, h = ii.get("width") or 0, ii.get("height") or 0
        kind = file_kind(t, w, h)
        if (ii.get("mime") or "").startswith("video/"):
            kind = "video"
        elif not (ii.get("mime") or "").startswith("image/"):
            continue
        if kind != "logo" and max(w, h) < 900 or kind == "logo" and max(w, h) < 300:
            continue
        meta = ii.get("extmetadata") or {}
        lic = re.sub("<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
        nonfree = not lic or re.search(r"(?i)fair use|non-free|copyright", lic)
        rel = overlap(t, terms) * 2 + overlap(t, lw)
        if article is None and overlap(t, lw) == 0:
            continue
        web = (ii.get("mime") or "") in ("image/jpeg", "image/png", "image/webp", "image/gif")
        url = ii.get("thumburl") if (ii.get("thumburl") and kind != "video" and (w > 1920 or not web)) else ii.get("url")
        if kind != "video" and not web and not ii.get("thumburl"):
            continue                                   # DjVu / TIFF / PDF scans: only their rendered JPEG is usable
        out.append({"provider": provider, "tier": tier, "kind": kind, "url": url, "page": ii.get("descriptionurl"),
                    "title": t.replace("File:", ""), "author": re.sub("<[^>]+>", "", html.unescape(
                        (meta.get("Artist") or {}).get("value", ""))).strip() or None,
                    "licence": (f"{lic}; " if lic else "") + (licence_note if nonfree else ""),
                    "use": "editorial" if nonfree else "free licence", "width": w, "height": h, "pre": rel,
                    "ext": (url or "").split("?")[0].rsplit(".", 1)[-1].lower()[:4]})
    out.sort(key=lambda c: -c["pre"])
    return out[:n]


COMMONS = "https://commons.wikimedia.org/w/api.php"
ENWIKI = "https://en.wikipedia.org/w/api.php"


def fandom_apis(prof):
    out = []
    for v in prof.get("fandom") or []:                 # "minecraft:Minecraft_Earth" or "en.wiki:Article"
        wiki, _, art = str(v).partition(":")
        lang, _, w = wiki.rpartition(".")
        out.append((f"https://{w}.fandom.com/{lang + '/' if lang else ''}api.php", art.replace("_", " ")))
    for w in prof.get("fandom_wiki") or []:
        out.append((f"https://{w}.fandom.com/api.php", None))
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- providers
def p_logo(ctx):
    out = []
    for prof in ctx["profiles"]:
        sources = [(prof, "own")] + [(r, r["role"]) for r in prof.get("related", []) if r["role"] in
                                     ("developer", "publisher", "owner", "parent", "series", "manufacturer")]
        for p, role in sources:
            for lg in (p.get("logos") or [])[:2]:
                info = mw_imageinfo(COMMONS, ["File:" + lg["file"]], width=1600)
                for t, ii in info.items():
                    meta = ii.get("extmetadata") or {}
                    lic = re.sub("<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", "")).strip()
                    url = ii.get("thumburl") or ii.get("url")
                    out.append({"provider": "logo", "tier": "official", "kind": "logo", "url": url,
                                "page": ii.get("descriptionurl"), "title": f"{p.get('label')} logo"
                                + ("" if lg["current"] else " (older)"), "author": p.get("label"),
                                "licence": f"{lic or 'see page'}; trademark of {p.get('label')}: show unaltered, "
                                           "editorial use", "use": "editorial", "entity_role": role,
                                "width": ii.get("thumbwidth") or ii.get("width"),
                                "height": ii.get("thumbheight") or ii.get("height"),
                                "pre": (6 if role == "own" else 3) + (1 if lg["current"] else -2),
                                "ext": (url or "").split("?")[0].rsplit(".", 1)[-1].lower()[:4]})
        if not any(c.get("entity_role") == "own" for c in out):         # no logo on Wikidata: the wiki's logo file
            for api, art in fandom_apis(prof):
                for c in wiki_candidates(api, prof["label"] + " logo", [], "logo", "official",
                                         EDITORIAL.replace("official material", "logo") + "; trademark", None, n=3):
                    if c["kind"] == "logo" and overlap(c["title"], words(prof["label"])) >= len(words(prof["label"])):
                        out.append(dict(c, entity_role="own", pre=c["pre"] + 4))
            if prof.get("enwiki"):                      # the logo file on the Wikipedia article (often non-free)
                files = mw_page_files(ENWIKI, prof["enwiki"])
                for t, ii in mw_imageinfo(ENWIKI, files, width=1600).items():
                    meta = ii.get("extmetadata") or {}
                    cats = (meta.get("Categories") or {}).get("value", "").lower()
                    if "logo" not in cats and "logo" not in t.lower():
                        continue
                    w, h = ii.get("width") or 0, ii.get("height") or 0
                    url = ii.get("url")
                    out.append({"provider": "logo", "tier": "official", "kind": "logo", "url": url,
                                "page": ii.get("descriptionurl"), "title": f"{prof['label']} logo ({t[5:]})",
                                "author": prof["label"], "entity_role": "own", "use": "editorial",
                                "licence": "non-free logo used on Wikipedia; trademark of the rights holder; editorial use",
                                "width": w, "height": h, "pre": 8,
                                "ext": (url or "").split("?")[0].rsplit(".", 1)[-1].lower()[:4]})
                    # the file page often names the official source of the logo: take it from there too
                    for src in re.findall(r'href="(https?://[^"]+\.(?:png|svg|jpg|webp))"', (meta.get("Credit") or {}).get("value", "")):
                        out.append({"provider": "logo", "tier": "official", "kind": "logo", "url": src, "page": src,
                                    "title": f"{prof['label']} logo (official site file)", "author": prof["label"],
                                    "entity_role": "own", "use": "editorial", "pre": 9,
                                    "licence": "official logo file from the rights holder's site; trademark; editorial use",
                                    "ext": src.rsplit(".", 1)[-1].lower()})
    return out


def p_wiki(ctx):
    out = []
    for prof in ctx["profiles"]:
        apis = fandom_apis(prof) + [(a, None) for a in ctx["extra_wikis"]]
        for api, art in apis:
            note = ("fan wiki file; the picture belongs to the rights holder (game screenshot / promo art): "
                    "editorial use, credit the rights holder and the wiki")
            out += wiki_candidates(api, prof["label"], ctx["terms"], "wiki", "real", note, art)
    return out


def p_commons(ctx):
    out = []
    for prof in ctx["profiles"]:
        lab = f'"{prof.get("name") or prof["label"]}"'
        out += wiki_candidates(COMMONS, lab + (" " + " ".join(ctx["terms"]) if ctx["terms"] else ""), [], "commons",
                               "real", "see the file page", None)
        out += wiki_candidates(COMMONS, lab, ctx["terms"], "commons", "real", "see the file page", None)
        for f in prof.get("image") or []:
            out += wiki_candidates(COMMONS, f, [], "commons", "real", "see the file page", None, n=1)
    return [c for c in out if c["use"] == "free licence"]


def p_enwiki(ctx):
    out = []
    for prof in ctx["profiles"]:
        if prof.get("enwiki"):
            out += [c for c in wiki_candidates(ENWIKI, prof["label"], ctx["terms"], "enwiki", "real",
                                               "picture from the Wikipedia article (non-free: editorial use)",
                                               prof["enwiki"]) if c["kind"] != "logo"]
    return out


def p_appstore(ctx):
    out = []
    for prof in ctx["profiles"]:
        for aid in prof.get("appstore") or []:
            shots, page = [], f"https://apps.apple.com/us/app/id{aid}"
            try:
                r = http_get("https://itunes.apple.com/lookup", params={"id": aid}, timeout=30).json()
                res = (r.get("results") or [{}])[0] if r.get("resultCount") else {}
                shots = res.get("screenshotUrls", []) + res.get("ipadScreenshotUrls", [])
                author = res.get("sellerName") or res.get("artistName")
            except (requests.RequestException, ValueError):
                res, author = {}, None
            via = "App Store"
            if not shots:                                  # the app is gone: its archived store page
                slug = re.sub(r"[^a-z0-9]+", "-", prof["label"].lower()).strip("-")
                when = (prof.get("end") or "2024").replace("-", "")
                htm = snap = None
                for u in (f"https://apps.apple.com/us/app/{slug}/id{aid}", f"https://itunes.apple.com/us/app/{slug}/id{aid}",
                          f"https://apps.apple.com/us/app/id{aid}"):
                    htm, snap, _, _ = wayback(u, when)
                    if htm and '"screenshot"' in htm:
                        break
                if htm:
                    m = re.search(r'"screenshot"\s*:\s*\[([^\]]+)\]', htm)
                    shots = re.findall(r'"(https://[^"]+)"', m.group(1)) if m else []
                    a = re.search(r'"author"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"', htm)
                    author, page, via = (a.group(1) if a else None), snap, "archived App Store page (Wayback Machine)"
            for k, u in enumerate(dict.fromkeys(shots)):
                big = re.sub(r"/\d+x\d+\w*\.(jpg|png|webp)$", "/2400x0w.jpg", u)
                out.append({"provider": "appstore", "tier": "official", "kind": "screen", "url": big, "page": page,
                            "title": f"{prof['label']} App Store screenshot {k + 1} ({via})", "author": author,
                            "licence": f"App Store screenshot, (c) {author or 'the publisher'}; {EDITORIAL}",
                            "use": "editorial", "pre": 3 - k * 0.1, "ext": "jpg"})
    return out


def site_images(htm, orig):
    """og:image / twitter:image and big named pictures of a page, as absolute original URLs"""
    from urllib.parse import urljoin
    out = []
    for m in re.finditer(r'<meta[^>]+(?:property|name)="(?:og:image|twitter:image)(?::src)?"[^>]+content="([^"]+)"', htm):
        out.append(m.group(1))
    for m in re.finditer(r'<img[^>]+?(?:data-src|src)="([^"]+)"', htm):
        if re.search(r"(?i)(hero|key.?art|screenshot|press|banner|header|feature|gallery|media|wallpaper)", m.group(1)):
            out.append(m.group(1))
    full = [urljoin(orig, html.unescape(u)) for u in out]
    return [u for u in dict.fromkeys(full) if u.startswith("http") and not re.search(r"(?i)\.svg|logo|icon|sprite|pixel|1x1", u)]


def p_site(ctx):
    from urllib.parse import urljoin
    out = []
    for prof in ctx["profiles"]:
        for site in (prof.get("sites") or [])[:2]:
            htm, ts, via = get_html(site), None, "official site"
            orig = site
            if not htm:
                htm, _, ts, orig = wayback(site, (prof.get("end") or "2024").replace("-", ""))
                via = "official site, archived copy (Wayback Machine)"
            if not htm:
                continue
            wrap = (lambda u, mode="id_": f"https://web.archive.org/web/{ts}{mode}/{u}") if ts else (lambda u, mode="": u)
            pages = [(htm, orig)]
            for m in re.finditer(r'href="([^"]+)"', htm):
                if len(pages) >= 3:
                    break
                h = urljoin(orig, html.unescape(m.group(1)))
                if re.search(r"(?i)/(press|media|presskit|newsroom)\b", h) and h != orig:
                    sub = get_html(wrap(h))
                    if sub:
                        pages.append((sub, h))
            for htm_, page in pages:
                for k, u in enumerate(site_images(htm_, page)[:8]):
                    out.append({"provider": "site", "tier": "official", "kind": "photo", "url": wrap(u, "im_") if ts else u,
                                "page": wrap(page, "") if ts else page,
                                "title": f"{prof['label']} {via} image {k + 1}", "author": prof["label"],
                                "licence": f"official site media, (c) the rights holder; {EDITORIAL}",
                                "use": "editorial", "pre": 2.5 - k * 0.1,
                                "ext": (u.split("?")[0].rsplit(".", 1)[-1].lower() if "." in u[-6:] else "jpg")[:4]})
    return out


def _secs(v):
    """archive.org file lengths come as seconds ("1834.5") or as "MM:SS" / "HH:MM:SS" -> seconds or None"""
    try:
        parts = [float(x) for x in str(v).split(":")] if v else []
    except ValueError:
        return None
    t = 0.0
    for x in parts:
        t = t * 60 + x
    return t or None


def p_archive(ctx):
    out = []
    for prof in ctx["profiles"]:
        try:
            r = http_get("https://archive.org/advancedsearch.php", timeout=30, params={
                "q": f'title:("{prof["label"]}") AND mediatype:movies AND (licenseurl:*creativecommons* OR licenseurl:*publicdomain*)',
                "fl[]": ["identifier", "title", "licenseurl", "creator"], "rows": 10, "output": "json"})
            docs = r.json().get("response", {}).get("docs", [])
        except (requests.RequestException, ValueError):
            continue
        for d in docs[:4]:
            try:
                meta = http_get(f"https://archive.org/metadata/{d['identifier']}", timeout=30).json()
            except (requests.RequestException, ValueError):
                continue
            mp4s = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp4")]
            if not mp4s:
                continue
            f = max(mp4s, key=lambda f: int(f.get("height") or 0) or int(f.get("size") or 0))
            out.append({"provider": "archive", "tier": "real", "kind": "video", "segment": True,
                        "url": f"https://archive.org/download/{d['identifier']}/{requests.utils.quote(f['name'])}",
                        "page": f"https://archive.org/details/{d['identifier']}", "title": str(d.get("title"))[:120],
                        "author": d.get("creator") if isinstance(d.get("creator"), str) else None,
                        "licence": d.get("licenseurl") or "see page", "use": "free licence",
                        "duration": _secs(f.get("length")), "pre": 1.5 + overlap(str(d.get("title")), ctx["terms"]),
                        "ext": "mp4"})
    return out


def p_nasa(ctx):
    if not any(SPACE.search(p.get("description", "") + " " + p.get("label", "")) for p in ctx["profiles"]) \
            and "nasa" not in ctx["want"]:
        return []
    import broll_search
    out = []
    for prof in ctx["profiles"]:
        for kind in ("video", "photo"):
            try:
                out += [dict(c, tier="real", use="free licence", title=prof["label"], pre=1.5)
                        for c in broll_search.nasa(prof["label"] + " " + " ".join(ctx["terms"][:2]), kind, "landscape", 1080, 3)]
            except requests.RequestException:
                pass
    return out


# ---------------------------------------------------------------- X posts (official accounts): media for the shot
def snowflake_time(i):
    return ((int(i) >> 22) + 1288834974657) / 1000.0


def x_token(i):
    """the token the public embed endpoint expects (same formula as the official embed script)"""
    x = (int(i) / 1e15) * math.pi
    s, n = "", int(x)
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    while n:
        s, n = digits[n % 36] + s, n // 36
    frac, f = "", x - int(x)
    for _ in range(12):
        f *= 36
        frac += digits[int(f)]
        f -= int(f)
    return re.sub(r"(0+|\.)", "", (s or "0") + "." + frac)


def x_post(i):
    """one public post via the embed endpoint (no login): dict or None. The endpoint drops answers under bursts:
    calls are paced, retried 3 times, and every answer is cached in _real/x_posts/<id>.json"""
    cf = Path(X_CACHE["dir"]) / "x_posts" / f"{i}.json" if X_CACHE["dir"] else None
    d = json.loads(cf.read_text(encoding="utf-8")) if cf and cf.exists() else None
    for attempt in range(3 if d is None else 0):
        time.sleep(0.4 + 1.5 * attempt)
        try:
            r = http_get("https://cdn.syndication.twimg.com/tweet-result",
                         params={"id": str(i), "token": x_token(i), "lang": "en"}, timeout=30)
            if r.status_code == 404:
                return None                              # deleted or private: never used
            if r.status_code == 200 and r.text.strip().startswith("{"):
                d = r.json()
                if d.get("text"):
                    break
        except (requests.RequestException, ValueError):
            continue
    if not d:
        return None
    if cf:
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    if d.get("__typename") not in (None, "Tweet") or not d.get("text"):
        return None
    u = d.get("user") or {}
    media = []
    for m in d.get("mediaDetails") or []:
        if m.get("type") in ("video", "animated_gif"):
            vs = [v for v in (m.get("video_info") or {}).get("variants", []) if v.get("content_type") == "video/mp4"]
            if vs:
                best = max(vs, key=lambda v: v.get("bitrate") or 0)
                media.append({"type": "video", "url": best["url"], "poster": m.get("media_url_https"),
                              "width": (m.get("original_info") or {}).get("width"),
                              "height": (m.get("original_info") or {}).get("height")})
        elif m.get("type") == "photo":
            media.append({"type": "photo", "url": m.get("media_url_https") + "?name=large",
                          "width": (m.get("original_info") or {}).get("width"),
                          "height": (m.get("original_info") or {}).get("height")})
    text = d.get("text") or ""
    for lk in (d.get("entities") or {}).get("urls") or []:         # links read as X shows them (display text)
        if lk.get("url") and lk.get("display_url"):
            text = text.replace(lk["url"], lk["display_url"])
    for m in (d.get("entities") or {}).get("media") or []:         # the attached media's own link is dropped
        text = text.replace(m.get("url") or "\0", "")
    text = html.unescape(re.sub(r"\s*https://t\.co/\w+\s*$", "", text)).strip()
    return {"platform": "x", "id": str(i), "url": f"https://x.com/{u.get('screen_name')}/status/{i}",
            "handle": u.get("screen_name"), "name": u.get("name"), "avatar": u.get("profile_image_url_https"),
            "verified": bool(u.get("verified") or u.get("is_blue_verified")), "text": text,
            "created_at": d.get("created_at"), "likes": d.get("favorite_count"), "replies": d.get("conversation_count"),
            "is_reply": bool((d.get("in_reply_to_screen_name") or "").lower() not in ("", (u.get("screen_name") or "").lower())
                             or re.match(r"@\w", d.get("text") or "")),           # a reply to someone else
            "media": media}




def x_ids(handle, limit=4000):
    """post ids of an account found in the Wayback Machine's URL index (no login), newest first. The index sometimes
    answers empty or times out: up to 3 tries, and a non-empty answer is cached in _real/x_ids_<handle>.json"""
    cf = Path(X_CACHE["dir"]) / f"x_ids_{handle.lower()}.json" if X_CACHE["dir"] else None
    if cf and cf.exists():
        return json.loads(cf.read_text(encoding="utf-8"))
    ids = set()
    for attempt in range(3):
        for host in ("twitter.com", "x.com"):
            try:
                r = http_get("https://web.archive.org/cdx/search/cdx", timeout=90, params={
                    "url": f"{host}/{handle}/status/*", "output": "json", "fl": "original", "collapse": "urlkey",
                    "limit": limit})
                for row in r.json()[1:]:
                    m = re.search(r"/status(?:es)?/(\d{8,20})", row[0])
                    if m:
                        ids.add(m.group(1))
            except (requests.RequestException, ValueError):
                continue
        if ids:
            break
        time.sleep(5 * (attempt + 1))
    out = sorted(ids, key=int, reverse=True)
    if cf and out:
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(out), encoding="utf-8")
    return out


_XCACHE = {}


def x_posts_near(handle, window, n=6):
    """the account's posts inside the date window (or its most liked when no window), fetched from the embed API"""
    key = (handle.lower(), window)
    if key in _XCACHE:
        return _XCACHE[key]
    with CACHE_LOCK:
        if ("ids", handle.lower()) not in _XCACHE:
            _XCACHE[("ids", handle.lower())] = x_ids(handle)
    ids = _XCACHE[("ids", handle.lower())]
    if window:
        sel = [i for i in ids if window[0] <= snowflake_time(i) <= window[1]]
    else:
        sel = ids[: n * 3]
    posts = [p for p in (x_post(i) for i in sel[:30]) if p and (p["handle"] or "").lower() == handle.lower()]
    posts.sort(key=lambda p: (p.get("is_reply", False), -(p.get("likes") or 0)))      # own posts first, then likes
    _XCACHE[key] = posts[:n]
    return _XCACHE[key]


def p_x_media(ctx):
    out = []
    for prof in ctx["profiles"]:
        handles = list(prof.get("x") or []) + [h for r in prof.get("related", []) if r["role"] in
                                               ("developer", "publisher") for h in r.get("x", [])[:1]]
        for h in handles[:3]:
            if h.lower() in ctx["exclude"]:
                continue
            for p in x_posts_near(h, ctx["window"]):
                for k, m in enumerate(p["media"]):
                    out.append({"provider": "x_media", "tier": "official", "kind": m["type"], "url": m["url"],
                                "page": p["url"], "title": f"@{p['handle']} {p['created_at'][:10]}: {p['text'][:80]}",
                                "author": f"{p['name']} (@{p['handle']})",
                                "licence": f"media of an official post; {EDITORIAL}", "use": "editorial",
                                "width": m.get("width"), "height": m.get("height"),
                                "pre": 3 + overlap(p["text"], ctx["terms"]) + min(2, (p.get("likes") or 0) / 5000),
                                "ext": "mp4" if m["type"] == "video" else "jpg", "scan": m["type"] == "video"})
    return out


# ---------------------------------------------------------------- YouTube: the rights holder's own channels
def yt_search_official(lane, query, chans, limit=20):
    """a normal YouTube search, keeping only uploads of the official channels (for channels without a search tab).
    One request to YouTube's search API through yt_fast (paced, counted, cached on disk)."""
    try:
        hits = yt_fast.search_raw(query, lane, cc=False, limit=limit)
    except yt_fast.Blocked:
        raise
    except Exception as e:
        if yt_fast._blocked_text(e):
            raise yt_fast.Blocked(str(e)) from e
        return []
    ok = {c.lower() for c in chans}
    return [{"id": e["id"], "title": e.get("title") or "", "duration": e.get("duration") or 0,
             "channel": e.get("channel") or "", "channel_id": e.get("channel_id") or ""}
            for e in hits[:limit] if e.get("id") and (e.get("channel_id") or "").lower() in ok]


def yt_channel_search(lane, cid, query, limit=12):
    # (yt_fast._ydl paces and counts each request yt-dlp sends)
    base = f"https://www.youtube.com/channel/{cid}" if cid.startswith("UC") else f"https://www.youtube.com/{cid}"
    try:
        with yt_fast._ydl(lane, extract_flat=True, playlistend=limit) as y:
            info = y.extract_info(f"{base}/search?query={requests.utils.quote(query)}", download=False)
    except Exception as e:
        if yt_fast._blocked_text(e):
            raise yt_fast.Blocked(str(e)) from e
        return []
    return [{"id": e["id"], "title": e.get("title") or "", "duration": e.get("duration") or 0,
             "channel": info.get("channel") or info.get("uploader") or cid, "channel_id": info.get("channel_id") or cid}
            for e in (info or {}).get("entries") or [] if e.get("id") and len(e["id"]) == 11]


def yt_captions(info, lane, terms):
    """times (s) where the video's English captions say one of the terms"""
    tracks = {**(info.get("automatic_captions") or {}), **(info.get("subtitles") or {})}
    key = next((k for k in ("en", "en-US", "en-orig", "en-GB") if k in tracks), None) or \
        next((k for k in tracks if k.startswith("en")), None)
    if not key:
        return []
    fmt = next((f for f in tracks[key] if f.get("ext") == "json3"), None)
    if not fmt:
        return []
    lane.spend()
    try:
        r = requests.get(fmt["url"], timeout=30, proxies=lane.requests_proxies())
        if r.status_code in (403, 429):
            raise yt_fast.Blocked(f"HTTP {r.status_code} on captions")
        ev = r.json().get("events", [])
    except (requests.RequestException, ValueError):
        return []
    hits = []
    tl = [t.lower() for t in terms]
    for e in ev:
        txt = "".join(s.get("utf8", "") for s in e.get("segs") or []).lower()
        if any(t in txt for t in tl):
            hits.append(e.get("tStartMs", 0) / 1000)
    merged = []
    for h in hits:
        if not merged or h - merged[-1] > 30:
            merged.append(h)
    return merged


class YT:
    """YouTube access for the run: one lane pool, a request counter, a stop at the first bot check"""

    def __init__(self, enabled):
        self.pool = yt_fast.LanePool(yt_fast.load_lanes(), per_lane=1) if enabled else None
        self.stopped = not enabled
        self.lock = threading.Lock()
        self.infos = {}

    def lane(self):
        if self.stopped:
            return None
        ln = self.pool.take(timeout=5)
        if ln is None:
            self.stopped = True
        return ln

    def give(self, ln):
        if ln:
            self.pool.give(ln)

    def blocked(self, ln, e):
        print(f"  youtube: {str(e)[:100]} - YouTube stops for this run")
        ln.rest(str(e))
        self.stopped = True


def scan_video(path, shot, need, k=3, prefer=None, avoid=None):
    """the k non-overlapping windows of `need` s, inside single scenes, that best show the shot's subject
    -> [(start, score, length)]. prefer: times (s) to look around first (caption hits). avoid: [(a, b)] windows other
    lines already use (each line gets its own moment of a shared trailer)."""
    from PIL import Image
    import numpy as np
    dur = probe_duration(path)
    if not dur or dur < need:
        return []
    cuts = [0.0] + yt_fast.hard_cuts(path, fps=8) + [dur]
    scenes = [(a, b) for a, b in zip(cuts, cuts[1:]) if b - a >= need + 0.2]
    if not scenes:                                   # fast-cut trailer: allow scenes a little shorter than the shot
        scenes = [(a, b) for a, b in zip(cuts, cuts[1:]) if b - a >= max(1.2, need * 0.55)]
    if prefer:
        near = [(a, b) for a, b in scenes if any(a - 20 <= p <= b + 60 for p in prefer)]
        scenes = near or scenes
    # long scenes (trailers with soft transitions have few hard cuts) are split into back-to-back windows
    wins = []
    for a, b in scenes:
        if b - a < need + 0.5:
            wins.append((a + 0.15, min(need, b - a - 0.15)))
        else:
            n = int((b - a - 0.3) // need)
            off = a + 0.15 + (b - a - 0.3 - n * need) / 2
            wins += [(off + i * need, need) for i in range(n)]
    if avoid:
        free = [(st, ln) for st, ln in wins if not any(st < e - 0.3 and st + ln > s_ + 0.3 for s_, e in avoid)]
        wins = free or wins
    if not wins:
        return []
    texts = [f"a photo of {shot.get('subject') or shot.get('line')}"]
    starts, ims = [], []
    for st, ln in wins[:80]:
        starts.append((st, ln))
        for f in (0.25, 0.75):
            t = st + ln * f
            q = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1", "-vf",
                                "scale=448:-2", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
            try:
                import io
                ims.append(Image.open(io.BytesIO(q.stdout)).convert("RGB"))
            except Exception:
                ims.append(Image.new("RGB", (448, 252)))
    pr = subject_check.score_images(ims, texts)
    if pr is None:
        sc = [1.0] * len(starts)
    else:
        sc = [float(np.mean(pr[2 * i:2 * i + 2, 0])) for i in range(len(starts))]
    order = sorted(range(len(starts)), key=lambda i: -sc[i])
    picked = []
    import clean_window                     # one continuous take per window, at the full frame rate (gate row 2)
    for i in order:
        st, ln = starts[i]
        if all(abs(st - p[0]) > need for p in picked):
            verdict, st2, _info = clean_window.pick(path, st, ln, 0.0, dur, pre=0.0)
            if verdict == "montage":        # 2+ cuts inside one window: the source is cut everywhere, leave it
                break
            if verdict == "cut":
                continue
            st = st2
            if all(abs(st - p[0]) > need for p in picked):
                picked.append((st, sc[i], ln))
        if len(picked) >= k:
            break
    return picked


def probe_duration(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(p.stdout.strip())
    except ValueError:
        return 0.0


def cut_clip(src, dest, start, dur):
    p = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.2f}", "-an",
                        "-vf", "scale=-2:'min(1080,ih)'", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)], capture_output=True, timeout=300)
    if not (p.returncode == 0 and dest.exists() and dest.stat().st_size > 5000):
        return False
    import clean_window                     # the re-encoded clip is checked again, never the raw verdict alone
    if not clean_window.check_clip(dest)[0]:
        Path(dest).unlink(missing_ok=True)
        return False
    return True


def yt_source(yt, vid, cache, max_full=900):
    """lookup + full stream of a short official video (cached), or (info, None) for a long one"""
    ln = yt.lane()
    if ln is None:
        return None, None
    try:
        info = yt_fast.lookup(vid, ln)
        full = cache / f"yt_{vid}.mp4"
        if not full.exists() and (info.get("duration") or 0) <= max_full:
            yt_fast.window(info, ln, 0, info.get("duration") or max_full, full)
        return info, (full if full.exists() else None)
    except yt_fast.Blocked as e:
        yt.blocked(ln, e)
        return None, None
    except Exception as e:
        print(f"  youtube {vid}: {str(e)[:90]}")
        return None, None
    finally:
        yt.give(ln)


def p_official_yt(ctx, event=False):
    yt, shot = ctx["yt"], ctx["shot"]
    if yt.stopped:
        return [] if event else pool_scan(ctx, set())
    real = shot.get("real") or {}
    if event:
        if not real.get("event"):
            return []
        ev = ctx["entities"].get(real["event"])
        chans = list(ev.get("youtube") or []) + [c for r in ev.get("related", []) if r["role"] in ("organiser", "owner", "parent",
                                                                                                     "series", "part of") for c in r.get("youtube", [])[:1]]
        queries = real.get("event_queries") or [ev.get("label") or real["event"], f"{real['event']} keynote"]
        must = words(real["event"])
        terms = real.get("event_terms") or [p["label"] for p in ctx["profiles"]]
    else:
        chans = []
        for prof in ctx["profiles"]:
            chans += list(prof.get("youtube") or [])
            chans += [c for r in prof.get("related", []) for c in r.get("youtube", [])[:2]]
        queries = [f"{ctx['profiles'][0]['label']} {q}" for q in real.get("yt_queries") or ["trailer"]] + \
                  [p["label"] for p in ctx["profiles"]]
        must = words(ctx["profiles"][0]["label"]) if ctx["profiles"] else []
        terms = None
    chans = [c for c in dict.fromkeys(chans) if c.lower() not in ctx["exclude"]][:4]
    vids = []
    for q in queries[:2]:                            # one plain search, kept to the official channels
        ckey = ("yso", q, tuple(chans))
        with CACHE_LOCK:
            hits = ctx["memo"].get(ckey)
        if hits is None and chans:
            ln = yt.lane()
            if ln is None:
                return []
            try:
                hits = yt_search_official(ln, q, chans)
            except yt_fast.Blocked as e:
                yt.blocked(ln, e)
                return []
            finally:
                yt.give(ln)
            with CACHE_LOCK:
                ctx["memo"][ckey] = hits
        for h in hits or []:
            if must and sum(1 for w in must if w in words(h["title"])) < len(must):
                continue
            if (not event and h["duration"] > 900) or (h["duration"] and h["duration"] < 20):
                continue
            vids.append(h)
        if vids:
            break
    for cid in ([] if vids else chans):
        for q in queries[:2]:
            ckey = ("yts", cid, q)
            with CACHE_LOCK:
                hits = ctx["memo"].get(ckey)
            if hits is None:
                ln = yt.lane()
                if ln is None:
                    return []
                try:
                    hits = yt_channel_search(ln, cid, q)
                except yt_fast.Blocked as e:
                    yt.blocked(ln, e)
                    return []
                finally:
                    yt.give(ln)
                with CACHE_LOCK:
                    ctx["memo"][ckey] = hits
            for h in hits:
                if h["channel_id"].lower() in ctx["exclude"] or not h["duration"]:
                    continue
                if must and sum(1 for w in must if w in words(h["title"])) < len(must):
                    continue
                if not event and h["duration"] > 900:
                    continue
                if re.search(r"(?i)#shorts|\bshorts?\b", h["title"]) or h["duration"] < 20:
                    continue
                vids.append(h)
            if len(vids) >= 3:
                break
    vids = list({v["id"]: v for v in vids}.values())
    # trailers / reveals first, then the closest in date is unknown from a flat search: keep search order
    vids.sort(key=lambda v: (0 if re.search(r"(?i)trailer|reveal|announce|official|keynote", v["title"]) else 1))
    out, need = [], max(2.0, float(shot.get("dur") or 4) + 1.0)
    cache = ctx["out"] / "_real" / "yt"
    cache.mkdir(parents=True, exist_ok=True)
    for v in vids[: (1 if event else 2)]:
        info, full = yt_source(yt, v["id"], cache, max_full=0 if event else 900)
        if info is None:
            continue
        if full is not None:
            pool_add(ctx, full, {"provider": "official_yt", "page": f"https://www.youtube.com/watch?v={v['id']}",
                                 "title": v["title"], "author": v["channel"], "use": "editorial",
                                 "licence": f"standard YouTube licence of the rights holder's channel; {EDITORIAL}",
                                 "width": info.get("width"), "height": info.get("height")})
        src, offset, prefer = full, 0.0, None
        if event or full is None:                       # long video: find the moment in the captions, read only that
            ln = yt.lane()
            if ln is None:
                break
            try:
                hits = yt_captions(info, ln, terms or [p["label"] for p in ctx["profiles"]])[:2]
                if not hits:
                    continue
                src = cache / f"yt_{v['id']}_{int(hits[0])}.mp4"
                if not src.exists():
                    offset = yt_fast.window(info, ln, max(0, hits[0] - 5), 75, src)
                else:
                    offset = max(0, hits[0] - 5)
                prefer = [5.0]
            except yt_fast.Blocked as e:
                yt.blocked(ln, e)
                break
            except Exception as e:
                print(f"  youtube {v['id']} window: {str(e)[:90]}")
                continue
            finally:
                yt.give(ln)
        if not src or not src.exists():
            continue
        for st, sc, ln_ in scan_video(src, shot, need, k=3, prefer=prefer):
            dest = ctx["out"] / ctx["sid"] / f"official_{v['id']}_{int((offset + st) * 10)}.mp4"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() or cut_clip(src, dest, st, ln_):
                out.append({"provider": "event_yt" if event else "official_yt", "tier": "official", "kind": "video",
                            "page": f"https://www.youtube.com/watch?v={v['id']}&t={int(offset + st)}s",
                            "title": v["title"], "author": v["channel"], "channel_id": v["channel_id"],
                            "licence": f"standard YouTube licence of the rights holder's channel; {EDITORIAL}",
                            "use": "editorial", "width": info.get("width"), "height": info.get("height"),
                            "fps": info.get("fps"), "segment_from": round(offset + st, 2), "duration": round(ln_, 2),
                            "moment_score": round(sc, 4), "pre": 5 + sc * 5, "file_ready": str(dest)})
    if not event:                                     # official videos fetched for other lines (YouTube or X)
        done = {f"_real/yt/yt_{v['id']}.mp4" for v in vids[:2]}
        out += pool_scan(ctx, done)
    return out


def pool_add(ctx, path, meta):
    """remember an official video fetched this run, so later lines can use their own moments of it"""
    f = ctx["out"] / "_real" / "official_videos.json"
    with CACHE_LOCK:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        d[str(Path(path).relative_to(ctx["out"])).replace("\\", "/")] = meta
        f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def pool_used(ctx, rel, mark=None):
    """windows of an official video used by OTHER lines; mark=(start, length) records one for this line"""
    f = ctx["out"] / "_real" / "official_videos.json"
    with CACHE_LOCK:
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        m = d.setdefault(rel, {})
        used = m.setdefault("used", {})
        if mark:
            used.setdefault(ctx["sid"], []).append([round(mark[0], 2), round(mark[0] + mark[1], 2)])
            f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        return [tuple(w) for ws in used.values() for w in ws]


def pool_keep(ctx, kept):
    """after a line is sourced: its recorded windows become exactly the clips it kept (cut but dropped clips free
    their moment for later lines)"""
    f = ctx["out"] / "_real" / "official_videos.json"
    with CACHE_LOCK:
        if not f.exists():
            return
        d = json.loads(f.read_text(encoding="utf-8"))
        for rel, m in d.items():
            ws = [[c["segment_from"], round(c["segment_from"] + (c.get("duration") or 0), 2)] for c in kept
                  if c.get("source_video") == rel and c.get("segment_from") is not None]
            m.setdefault("used", {}).pop(ctx["sid"], None)
            if ws:
                m["used"][ctx["sid"]] = ws
        f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def pool_clear(ctx):
    """forget this line's windows (the line is being sourced again)"""
    f = ctx["out"] / "_real" / "official_videos.json"
    with CACHE_LOCK:
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            for m in d.values():
                (m.get("used") or {}).pop(ctx["sid"], None)
            f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def pool_scan(ctx, done):
    """the shot's best moments in the official videos already fetched (trailers cover many lines)"""
    f = ctx["out"] / "_real" / "official_videos.json"
    if not f.exists():
        return []
    shot, out = ctx["shot"], []
    need = max(2.0, float(shot.get("dur") or 4) + 1.0)
    for rel, meta in json.loads(f.read_text(encoding="utf-8")).items():
        src = ctx["out"] / rel
        if rel in done or not src.exists() or not any(w in words(meta.get("title", "")) for p in ctx["profiles"]
                                                       for w in words(p["label"])):
            continue
        for st, sc, ln_ in scan_video(src, shot, need, k=2, avoid=pool_used(ctx, rel)):
            dest = ctx["out"] / ctx["sid"] / f"{Path(rel).stem}_{int(st * 10)}.mp4"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() or cut_clip(src, dest, st, ln_):
                pool_used(ctx, rel, (st, ln_))
                out.append(dict(meta, tier="official", kind="video", segment_from=round(st, 2), duration=round(ln_, 2),
                                moment_score=round(sc, 4), pre=4 + sc * 5, file_ready=str(dest), source_video=rel,
                                via="official video fetched for another line"))
    return out


def p_event_yt(ctx):
    return p_official_yt(ctx, event=True)


PROVIDERS = {"logo": p_logo, "official_yt": p_official_yt, "event_yt": p_event_yt, "x_media": p_x_media,
             "appstore": p_appstore, "site": p_site, "wiki": p_wiki, "commons": p_commons, "enwiki": p_enwiki,
             "archive": p_archive, "nasa": p_nasa}


# ---------------------------------------------------------------- checks for real material
def check_real(path, c, shot, ctx):
    """(hard flags, soft notes, metrics). Logos, interface and text inside official material are wanted."""
    kind = c.get("kind")
    r = clean_check.check(path)
    m, flags = r.get("m", {}), set(r["flags"])
    hard, soft = [], list(r.get("soft", []))
    W, H = r.get("size") or image_size(path)
    if "dark" in flags and kind not in ("logo",):
        hard.append("dark")
    if "soft" in flags and kind in ("video", "photo"):
        hard.append("blurry")
    if kind in ("video", "photo") and min(W, H) and min(W, H) < 600:
        hard.append("lowres")
    if kind == "screen" and max(W, H) < 1000:
        hard.append("lowres")
    if kind == "logo" and max(W, H) < 300:
        hard.append("lowres")
    if kind == "video" and m.get("static", 0) > 0.99:
        hard.append("slideshow")
    if "caption" in flags:
        soft.append("caption")                        # a trailer's own title card: the vision check decides
    own = [w for p in ctx["profiles"] for w in words(p.get("label", "")) + [h.lower() for h in p.get("x") or []]
           + [re.sub(r"^https?://(www\.)?", "", s).split("/")[0].lower() for s in p.get("sites") or []]]
    texts = (r.get("text") or []) + (r.get("scene_text") or [])
    bad = [t for t in texts if FOREIGN.search(t) and not any(o and o in t.lower() for o in own)]
    if bad:
        hard.append("foreign_brand")
    sub = {}
    if kind in ("video", "photo", "screen"):
        _, s_soft, sub = subject_check.check_full(path, shot.get("subject") or shot.get("line"), people_ok=True)
        soft += s_soft or []
        sub = sub or {}
    return hard, sorted(set(soft)), {"size": [W, H], "sharp": m.get("sharp"), "luma": m.get("luma"),
                                     "moving": m.get("moving"), "subject": sub.get("subject"),
                                     "person_rel": sub.get("person_rel"), "text": texts[:6]}


# ---------------------------------------------------------------- per shot
def do_shot(shot, ctx0, a):
    sid = str(shot["id"])
    real = shot.get("real")
    if real is False:
        return sid, None
    real = real or {}
    names = shot_entities(shot, ctx0["topic_entities"])
    if not names:
        return sid, {"note": "no real subject found in the line"}
    ents = ctx0["entities"]
    profiles = [p for p in (ents.get(n) for n in names) if p.get("qid")]
    if not profiles:
        return sid, {"note": f"no Wikidata match for {names}"}
    pool_clear(dict(ctx0, sid=sid))
    ctx = dict(ctx0, shot=shot, sid=sid, profiles=profiles,
               terms=[w for t in (real.get("terms") or []) for w in words(t)],
               window=date_window(shot, ctx0.get("year_hint")), want=real.get("want") or [])
    provs = [p for p in (real.get("want") or a.providers) if p in a.providers]
    cands = []
    for p in provs:
        try:
            got = PROVIDERS[p](ctx)
        except Exception as e:                      # one source failing never stops the shot
            print(f"  {sid} {p}: {type(e).__name__}: {str(e)[:100]}")
            got = []
        cands += got
    # downloads: best first, a few per provider so one source cannot fill the shot
    cands.sort(key=lambda c: -c.get("pre", 0))
    per_prov, kept, rejected, seen = {}, [], [], set()
    def best_left():                                    # best first; clips cut from a scanned video join the race
        rest = [c for c in cands if (c.get("file_ready") or c.get("url")) not in seen
                and (c.get("file_ready") or c.get("url"))]
        return max(rest, key=lambda c: c.get("pre", 0)) if rest else None
    while (c := best_left()) is not None:
        key = c.get("file_ready") or c.get("url")
        if not key or key in seen:
            continue
        seen.add(key)
        cap = 3 if c["provider"] in ("official_yt", "event_yt") else 2
        if per_prov.get(c["provider"], 0) >= cap or len(kept) >= a.per_shot:
            continue
        if a.dry_run:
            kept.append(c)
            per_prov[c["provider"]] = per_prov.get(c["provider"], 0) + 1
            continue
        if c.get("file_ready"):
            dest = Path(c.pop("file_ready"))
        else:
            ext = c.get("ext") or "jpg"
            ext = ext if ext in ("jpg", "jpeg", "png", "webp", "mp4", "webm", "svg") else "jpg"
            dest = (ctx["out"] / "_real" / "x" if c.get("scan") else ctx["out"] / sid) / \
                f"{c['provider']}_{hashlib.md5(key.encode()).hexdigest()[:8]}.{ext}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if c.get("segment") and c.get("kind") == "video":   # a long archive film: only the seconds the shot needs
                import broll_search                             # (a whole download ran ~1 h at archive.org speed)
                got = True if dest.exists() and dest.stat().st_size > 2000 else \
                    (broll_search.grab_segment(c, dest, shot.get("dur")) or "segment cut failed")
            else:
                got = download(c["url"], dest)
            if got is not True:
                if "earlier this run" in str(got):
                    continue
                rejected.append({"file": dest.name, "provider": c["provider"], "page": c.get("page"),
                                 "flags": [f"download failed: {got}" + (" (host refuses this client; not worked around)"
                                                                         if "403" in str(got) else "")]})
                continue
            if dest.suffix == ".svg":
                png = dest.with_suffix(".png")
                if not svg_to_png(dest, png):
                    rejected.append({"file": dest.name, "provider": c["provider"], "page": c.get("page"),
                                     "flags": ["svg_not_converted (pip install cairosvg)"]})
                    continue
                dest = png
            if c.get("scan"):                         # an official post's video: its best scenes for this line
                pool_add(ctx, dest, {k: c.get(k) for k in ("provider", "page", "title", "author", "licence", "use",
                                                           "width", "height")})
                need = max(2.0, float(shot.get("dur") or 4) + 1.0)
                (ctx["out"] / sid).mkdir(parents=True, exist_ok=True)
                rel_src = str(dest.relative_to(ctx["out"])).replace("\\", "/")
                for st, sc, ln_ in scan_video(dest, shot, need, k=2, avoid=pool_used(ctx, rel_src)):
                    part = ctx["out"] / sid / f"{dest.stem}_{int(st * 10)}.mp4"
                    if cut_clip(dest, part, st, ln_):
                        pool_used(ctx, rel_src, (st, ln_))
                        c2 = dict(c, segment_from=round(st, 2), moment_score=round(sc, 4), duration=round(ln_, 2),
                                  source_video=rel_src)
                        c2.pop("scan", None)
                        cands.append(dict(c2, file_ready=str(part), url=str(part), pre=c["pre"] + sc * 5))
                continue
        if dest.suffix.lower() in IMG_EXT:                # a scan in another format (DjVu, PDF, TIFF) saved as .jpg
            try:
                from PIL import Image as _Im
                with _Im.open(dest) as _im:
                    _im.verify()
            except Exception as e:  # noqa: BLE001
                rejected.append({"file": dest.name, "provider": c["provider"], "page": c.get("page"),
                                 "flags": [f"not a readable image ({type(e).__name__})"]})
                dest.unlink(missing_ok=True)
                continue
        try:
            hard, soft, met = check_real(dest, c, shot, ctx)
        except Exception as e:  # noqa: BLE001         (one bad file never stops the run)
            rejected.append({"file": dest.name, "provider": c["provider"], "page": c.get("page"),
                             "flags": [f"check failed: {type(e).__name__}: {str(e)[:80]}"]})
            dest.unlink(missing_ok=True)
            continue
        rel = str(dest.relative_to(ctx["out"])).replace("\\", "/")
        if hard:
            rejected.append({"file": rel, "provider": c["provider"], "page": c.get("page"), "flags": hard,
                             "text": met.get("text")})
            dest.unlink(missing_ok=True)
            continue
        if c["kind"] == "photo" and dest.suffix.lower() in IMG_EXT:
            w, h = met["size"]
            if h > w * 1.3:
                c["kind"] = "screen" if c["provider"] in ("appstore", "wiki") else c["kind"]
        c.pop("pre", None)
        kept.append(dict(c, file=rel, soft_flags=soft, metrics=met, width=met["size"][0] or c.get("width"),
                         height=met["size"][1] or c.get("height"), entity=", ".join(p["label"] for p in profiles)))
        per_prov[c["provider"]] = per_prov.get(c["provider"], 0) + 1
    if not a.dry_run:
        pool_keep(ctx, kept)
        for f in (ctx["out"] / sid).glob("*.mp4"):           # this script's clips cut but not kept are removed
            if f.name.split("_")[0] in {k.split("_")[0] for k in PROVIDERS} and \
                    not any(c.get("file", "").endswith(f.name) for c in kept):
                f.unlink(missing_ok=True)
    return sid, {"entities": [p["label"] for p in profiles], "date_window": ctx["window"], "candidates": kept,
                 "rejected": rejected, "providers": provs}


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-shot", type=int, default=6)
    ap.add_argument("--only")
    ap.add_argument("--providers", default=",".join(PROVIDERS_ALL))
    ap.add_argument("--exclude-channel", action="append", default=[],
                    help="channel id / @handle / X handle never to take footage from (the cloned channel)")
    ap.add_argument("--wiki", action="append", default=[], help="extra MediaWiki API URL (a game / product wiki)")
    ap.add_argument("--no-yt", action="store_true", help="no YouTube requests this run (the default now)")
    ap.add_argument("--yt", action="store_true",
                    help="the old per-shot YouTube search (official_yt / event_yt); off by default: official footage comes "
                         "from the library pass (library.py, one lookup per VIDEO). Also BROLL_PER_SHOT_YT=1")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    a.providers = [p.strip() for p in a.providers.split(",") if p.strip() in PROVIDERS]
    low_priority()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    shots = plan.get("shots", plan) if isinstance(plan, dict) else plan
    topic = plan.get("topic", {}) if isinstance(plan, dict) else {}
    only = set(a.only.split(",")) if a.only else None
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    excl = {x.lower().lstrip("@") for x in a.exclude_channel + list(topic.get("exclude_channels") or [])}
    per_shot_yt = (a.yt or os.environ.get("BROLL_PER_SHOT_YT") == "1") and not a.no_yt
    yt = YT(per_shot_yt and bool({"official_yt", "event_yt"} & set(a.providers)))
    X_CACHE["dir"] = out / "_real"
    ctx0 = {"out": out, "entities": Entities(out / "_real" / "entities.json"), "topic_entities": topic.get("entities") or [],
            "exclude": excl, "extra_wikis": a.wiki, "yt": yt, "memo": {}}
    mpath = out / "manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    year = None
    t0 = time.time()
    for s in shots:
        ys = line_dates(s.get("line"), year)
        year = ys[0][0] if ys else year
        if only and str(s.get("id")) not in only:
            continue
        ctx0["year_hint"] = year
        sid, res = do_shot(s, ctx0, a)
        if res is None:
            print(f"  {sid}: generic line (real: false), left to broll_search.py")
            continue
        sources.tag(res.get("candidates"))                    # the original video of every clip (repeat rule)

        def upd(prev):
            keep = [c for c in prev.get("candidates", []) if c.get("tier") not in ("official", "real")]
            return {**prev, "line": s.get("line"), "queries": s.get("queries") or prev.get("queries") or [],
                    "subject": s.get("subject"), "real": {k: v for k, v in res.items() if k not in ("candidates", "rejected")},
                    "candidates": res.get("candidates", []) + keep,
                    "rejected": prev.get("rejected", []) + res.get("rejected", [])}
        import manifest_io  # noqa: E402  (scripts/lib)
        fresh = manifest_io.update(mpath, sid, upd)            # re-read + locked: the stock run writes this file too
        manifest.clear()
        manifest.update(fresh)
        got = res.get("candidates", [])
        print(f"  {sid}: {len(got)} real ({', '.join(sorted({c['provider'] for c in got})) or res.get('note', '-')}), "
              f"{len(res.get('rejected', []))} rejected  [{', '.join(res.get('entities', []))}]")
    print(f"done in {time.time() - t0:.0f} s -> {mpath}" + ("  (YouTube stopped: bot check or budget)" if yt.stopped and yt.pool else ""))


if __name__ == "__main__":
    sys.exit(main())
