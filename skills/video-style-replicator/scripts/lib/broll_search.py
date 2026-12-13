#!/usr/bin/env python3
"""
Find and download licensed b-roll for every shot of a plan.

    python source.py stock PLAN.json --out BROLL_DIR [--providers mixkit,coverr,commons,openverse,nasa,archive,loc,nara,youtube]
                           [--orientation landscape|portrait|square] [--min-height 1080]
                           [--per-query 3] [--kind auto|video|photo] [--dry-run]
                           [--allow-portrait-prints] [--style STYLE.md|style.json] [--originals]

PLAN.json: a list (or {"shots": [...]}) of shots. Shots that need b-roll have a "query":
    {"id": "s014", "query": "container ship port aerial", "dur": 2.3, "kind": "video"}
"kind" (optional) = video | photo. Shots with "type" graphic / text / talking_head are skipped.
"people_ok": true (a line about people at close range: a teen filming herself, a user on a phone) keeps clips the
subject check reads as a talking head, as a soft note for the review; "loose_subject": true uses the loose subject
threshold. A first run of a phone-heavy film (2026-12-13) lost 99 candidates to "talking_head" and 262 to "off_subject".
You can give "queries": ["first try", "fallback"] instead of "query".

Prints: a style that shows archive photos as framed prints on a background (not full frame) can use portrait and
square photos. They are kept (photos only, video stays landscape) when --allow-portrait-prints is given, when --style
points at a STYLE.md / style.json that describes framed prints, or per shot with "framing": "print", a "device" that
names a print / frame / polaroid, or "portrait_ok": true. For those photos the size test is on the long side
(>= 0.75 x --min-height: a portrait print fills about 73 % of the frame height).

Providers: youtube (OFF by default since the library pass, source.py library, covers specific footage with one lookup per
video; add it to --providers or set BROLL_PER_SHOT_YT=1 for the per-shot pass: fast path in source.py yt, only the needed
seconds, no cookies, optional proxies in BROLL_PROXIES / BROLL_PROXIES_FILE; Creative Commons filter unless
--yt-any-license) | commons, openverse, nasa, archive (no key, no login)
| loc (Library of Congress JSON API, only items marked "no known restrictions" / public domain; when loc.gov refuses the
connection (Cloudflare bot check) it falls back to the Library of Congress copies on Wikimedia Commons, template
LOC-image) | nara (US National Archives catalog API v2 with a free key in NARA_API_KEY; without a key, the NARA copies on
Wikimedia Commons, template NARA-image-full: public domain US government records, no key)
| mixkit, coverr (free stock video libraries, no key). Generic stock comes from the stock libraries first; YouTube is for
specific / official footage only. Blocked sources (never used): Dailymotion, Pexels, Pixabay.
Wikimedia: photos come as standard thumbnail sizes (1280 / 1920 px wide, enough for a 1080p frame and a push) instead of
the originals (often 20-100 MB scans); --originals gets the full files. A 429 (too many requests) waits Retry-After or
2, 4, 8, 16 s and retries.
Every clip passes two automatic checks before it is kept: source.py clean (logos, burnt-in text and captions, slides,
graphics, dark, soft, low resolution) and source.py subject (SigLIP: does the picture show the query, with the strict
threshold for stock, and no talking head / presenter). Shots run in parallel (4 at once without YouTube), at below-
normal priority (BROLL_PRIORITY=normal to keep the normal priority). Run it AT THE SAME TIME as source.py library: different hosts, and
the YouTube downloads only need the network while these checks need the CPU.
Real first: run source.py real before this script. A shot that already has --real-enough (default 2) real or official
candidates in the manifest is skipped (stock only comes when nothing real fits); --also-generic searches anyway.
Candidates already in the manifest (real assets, post cards) are kept; this script only replaces its own (tier generic).
Writes BROLL_DIR/<shot id>/<provider>_<n>.<ext> and BROLL_DIR/manifest.json (provider, page URL, author, licence,
size, duration): it is the source ledger, keep it with the project. Nothing is ever burnt into the picture as a credit.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clean_check  # noqa: E402
import subject_check  # noqa: E402
import yt_fast  # noqa: E402
import sources  # noqa: E402
import threading  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

# Wikimedia rate-limits (429) user agents without a link; set BROLL_USER_AGENT to add your own contact (URL or email)
UA = {"User-Agent": os.environ.get("BROLL_USER_AGENT") or
      "Mozilla/5.0 (compatible; video-style-replicator/1.0; +https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia)"}
SKIP_TYPES = {"graphic", "text", "talking_head", "screen", "title", "map", "chart"}


class _Opts:
    prints = False        # every photo may be portrait / square (--allow-portrait-prints or --style with prints)
    originals = False     # --originals: full Wikimedia files instead of thumbnails


OPTS = _Opts()
_TL = threading.local()          # per shot (each shot runs in its own worker thread): _TL.prints


def prints_on():
    return bool(OPTS.prints or getattr(_TL, "prints", False))


def orient_ok(w, h, orientation, kind="photo", prints=None):
    """Orientation test. A photo shown as a framed print (prints=True) may be portrait or square."""
    if not w or not h:
        return True
    r = w / h
    if (prints_on() if prints is None else prints) and kind == "photo" and orientation == "landscape":
        return True
    return {"landscape": r > 1.1, "portrait": r < 0.9, "square": 0.9 <= r <= 1.1}.get(orientation, True)


def size_ok(w, h, min_h, kind="photo", prints=None):
    """Size test of a still: the short side normally, the long side for a framed print (a portrait print fills
    ~73 % of the frame height, a landscape print ~55 % of its width)."""
    if not w or not h:
        return True
    if (prints_on() if prints is None else prints) and kind == "photo":
        return max(w, h) >= min(min_h, 1080) * 0.75
    return min(w, h) >= min(min_h, 1080) * 0.7


PRINT_STYLE = re.compile(r"(?i)framed\s+(archive\s+|archival\s+)?(prints?|photos?|photographs?)|polaroid|"
                         r"\bprints?\b[^\n]{0,60}\b(border|frame|tilt|drop shadow)")


def style_wants_prints(path):
    """True when a STYLE.md / style.json describes photos shown as framed prints."""
    try:
        return bool(PRINT_STYLE.search(Path(path).read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return False


def shot_wants_prints(s):
    dev = " ".join(str(s.get(k) or "") for k in ("framing", "device", "move", "treatment")).lower()
    return bool(s.get("portrait_ok")) or bool(re.search(r"print|polaroid|photo.?frame|framed", dev))


# ---------------------------------------------------------------- polite HTTP (Wikimedia 429)
_HTTP_LOCK = threading.Lock()
_NEXT_OK = {}            # host -> time before which it is not called again (after a 429)


def http_get(url, params=None, timeout=30, tries=5, stream=False, headers=None):
    """requests.get with backoff on 429 / 503: waits Retry-After (capped at 60 s) or 2, 4, 8, 16 s. Other threads
    calling the same host wait for the same pause."""
    host = re.sub(r"^https?://([^/]+).*$", r"\1", url)
    r = None
    for k in range(tries):
        with _HTTP_LOCK:
            wait = _NEXT_OK.get(host, 0) - time.time()
        if wait > 0:
            time.sleep(wait)
        r = requests.get(url, params=params, headers=headers or UA, timeout=timeout, stream=stream)
        if r.status_code not in (429, 503) or k == tries - 1:
            return r
        ra = (r.headers.get("Retry-After") or "").strip()
        pause = min(60.0, float(ra)) if ra.isdigit() else 2.0 * 2 ** k
        with _HTTP_LOCK:
            _NEXT_OK[host] = max(_NEXT_OK.get(host, 0), time.time() + pause)
        print(f"  {host}: HTTP {r.status_code}, waiting {pause:.0f} s (try {k + 2}/{tries})")
        r.close()
    return r


THUMB_STEPS = (960, 1280, 1920)      # Wikimedia standard thumbnail widths (other widths may be refused / throttled)


def thumb_width(w, h, min_h):
    """Standard thumbnail width that keeps a 1080p frame sharp: the smallest step whose short side reaches
    min(min_h, 1080) in height, capped at 1920 px wide. None = use the original (already small)."""
    if not w or not h:
        return None
    need = min(min_h, 1080)
    for tw in THUMB_STEPS:
        if tw >= w:
            return None
        if tw * h / w >= need or tw == THUMB_STEPS[-1]:
            return tw
    return None


# ---------------------------------------------------------------- providers
# Blocked sources (the user's rule): never searched, and any candidate whose URL or page is on one of these hosts is
# dropped wherever it comes from.
BLOCKED_HOSTS = ("dailymotion.com", "dai.ly", "pexels.com", "pixabay.com")


def blocked_source(c):
    u = f"{c.get('url') or ''} {c.get('page') or ''}".lower()
    return any(h in u for h in BLOCKED_HOSTS)


def commons(q, kind, orientation, min_h, n, extra="", provider="commons", via=None):
    """Wikimedia Commons search. extra = more CirrusSearch terms (hastemplate:... for the LoC / NARA mirrors)."""
    ft = "video" if kind == "video" else "bitmap"
    r = http_get("https://commons.wikimedia.org/w/api.php", timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"{q} filetype:{ft} {extra}".strip(), "gsrlimit": 40,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": THUMB_STEPS[-1]})
    r.raise_for_status()
    out = []
    for p in (r.json().get("query") or {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        if not lic or "fair use" in lic.lower() or "non-free" in lic.lower():
            continue
        w, h = ii.get("width"), ii.get("height")
        if kind == "photo" and h and not size_ok(w, h, min_h, kind):
            continue
        if not orient_ok(w, h, orientation, kind):
            continue
        title = p.get("title", "").replace("File:", "")
        if BAD_TITLE.search(title) or relevant(title, q) < 0.5:
            continue
        artist = re.sub("<[^>]+>", "", html.unescape((meta.get("Artist") or {}).get("value", ""))).strip()
        url = ii.get("url")
        ext = url.split("?")[0].rsplit(".", 1)[-1].lower() if url else "jpg"
        c = {"provider": provider, "kind": kind, "url": url, "page": ii.get("descriptionurl"),
             "author": artist or None, "licence": lic,
             "licence_url": (meta.get("LicenseUrl") or {}).get("value"),
             "attribution_required": (meta.get("AttributionRequired") or {}).get("value") == "true",
             "width": w, "height": h, "duration": ii.get("duration"),
             "ext": "mp4" if kind == "video" else (ext or "jpg"), "segment": kind == "video"}
        if via:
            c["via"] = via
        tw = None if (kind == "video" or OPTS.originals) else thumb_width(w, h, min_h)
        tu = ii.get("thumburl") or ""
        px = r"(/(?:lossy-|lossless-)?(?:page\d+-)?)\d+px-"            # .../1920px-x.jpg, .../lossy-page1-1920px-x.tif.jpg
        if tw and "/thumb/" in tu and re.search(px, tu):
            # a standard-size thumbnail instead of the original scan; tif / pdf / svg thumbnails are served as jpg/png
            c.update(url=re.sub(px, rf"\g<1>{tw}px-", tu.split("?")[0], count=1), original_url=url,
                     original_size=[w, h], width=tw, height=int(round(tw * h / w)))
            c["ext"] = c["url"].rsplit(".", 1)[-1].lower()
        elif kind == "photo" and ext in ("tif", "tiff", "pdf", "djvu", "svg") and tu:
            c.update(url=tu.split("?")[0], original_url=url, ext=tu.split("?")[0].rsplit(".", 1)[-1].lower())
        out.append(c)
    return out


# ---------------------------------------------------------------- Library of Congress / US National Archives
LOC_FREE = re.compile(r"(?i)no known restrictions|public domain|no known copyright|free to use")


def _loc_pick_image(urls, min_h):
    """LoC image_url entries end with #h=..&w=..; take the smallest one whose height reaches the frame (or the
    biggest). Returns (url, w, h)."""
    best = []
    for u in urls or []:
        m = re.search(r"#h=(\d+)&w=(\d+)", u)
        h, w = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        best.append((u.split("#")[0], w, h))
    if not best:
        return None
    ok = sorted([b for b in best if max(b[1], b[2]) >= min(min_h, 1080)], key=lambda b: b[1] * b[2])
    return ok[0] if ok else max(best, key=lambda b: b[1] * b[2])


class _Skip(Exception):
    pass


_LOC_BLOCKED = [None]      # why loc.gov refused this run (a Cloudflare bot check on some connections)


def loc(q, kind, orientation, min_h, n):
    """Library of Congress (loc.gov JSON API, no key): photos, prints and documents marked "no known restrictions".
    Falls back to the LoC copies on Wikimedia Commons when loc.gov refuses this connection."""
    if kind == "video":
        return []
    out, blocked = [], _LOC_BLOCKED[0]
    try:
        if blocked is not None:
            raise _Skip()
        r = http_get("https://www.loc.gov/photos/", params={"q": q, "fo": "json", "c": max(n * 5, 15),
                                                          "fa": "online-format:image"}, timeout=30)
        if r.status_code != 200 or "json" not in (r.headers.get("content-type") or ""):
            blocked = f"HTTP {r.status_code}" + (" (Cloudflare bot check)" if "cloudflare" in
                                                 (r.headers.get("server") or "").lower() else "")
        else:
            for it in r.json().get("results", []):
                if it.get("access_restricted"):
                    continue
                title = it.get("title") or ""
                if BAD_TITLE.search(title) or relevant(title, q) < 0.5:
                    continue
                rights = " ".join(str(x) for x in (it.get("rights_advisory") or (it.get("item") or {}).get("rights_advisory")
                                                   or it.get("rights") or []))
                page = it.get("id") or it.get("url")
                if not rights and page:                      # rights are on the item record
                    try:
                        d = http_get(page.rstrip("/") + "/", params={"fo": "json"}, timeout=30).json()
                        itm = d.get("item") or {}
                        rights = " ".join(str(x) for x in (itm.get("rights_advisory") or itm.get("rights") or []))
                    except (requests.RequestException, ValueError):
                        continue
                if not LOC_FREE.search(rights):
                    continue
                pick = _loc_pick_image(it.get("image_url"), min_h)
                if not pick:
                    continue
                url, w, h = pick
                if not size_ok(w, h, min_h, "photo") or not orient_ok(w, h, orientation, "photo"):
                    continue
                url = url if url.startswith("http") else "https:" + url
                contrib = it.get("contributor") or it.get("contributor_names") or []
                out.append({"provider": "loc", "kind": "photo", "url": url, "page": page,
                            "author": (contrib[0] if isinstance(contrib, list) and contrib else contrib) or None,
                            "licence": "No known restrictions (Library of Congress rights advisory)",
                            "rights_advisory": rights[:300], "attribution_required": False,
                            "width": w or None, "height": h or None,
                            "ext": url.split("?")[0].rsplit(".", 1)[-1].lower() or "jpg"})
                if len(out) >= n * 3:
                    break
    except _Skip:
        pass
    except (requests.RequestException, ValueError) as e:
        blocked = str(e)[:80]
    if blocked is not None:
        if _LOC_BLOCKED[0] is None:          # said once per run; loc.gov is not asked again
            _LOC_BLOCKED[0] = blocked
            print(f"  loc: loc.gov refused ({blocked}); using the Library of Congress copies on Wikimedia Commons")
        out = commons(q, kind, orientation, min_h, n, extra='hastemplate:"LOC-image"', provider="loc",
                      via="commons mirror (LOC-image)")
    return out


def nara(q, kind, orientation, min_h, n):
    """US National Archives. With NARA_API_KEY (free, asked by e-mail from catalog_api@nara.gov, no account): the
    catalog API v2, records available online with an unrestricted use status. Without a key: the NARA copies on
    Wikimedia Commons (template NARA-image-full, public domain US government works), no key."""
    key = os.environ.get("NARA_API_KEY")
    if key and kind == "photo":
        out = []
        try:
            r = http_get("https://catalog.archives.gov/api/v2/records/search", timeout=30,
                         params={"q": q, "availableOnline": "true", "limit": max(n * 5, 15)},
                         headers={**UA, "x-api-key": key, "Content-Type": "application/json"})
            r.raise_for_status()
            for hit in ((r.json().get("body") or {}).get("hits") or {}).get("hits", []):
                rec = (hit.get("_source") or {}).get("record") or {}
                title = rec.get("title") or ""
                if BAD_TITLE.search(title) or relevant(title, q) < 0.5:
                    continue
                use = str((rec.get("useRestriction") or {}).get("status") or "")
                if use and use.lower() not in ("unrestricted",):
                    continue
                for obj in rec.get("digitalObjects") or []:
                    u = obj.get("objectUrl") or ""
                    if not re.search(r"\.(jpe?g|png|tiff?)$", u, re.I):
                        continue
                    out.append({"provider": "nara", "kind": "photo", "url": u,
                                "page": f"https://catalog.archives.gov/id/{rec.get('naId')}", "author": "US National Archives",
                                "licence": "Public domain (US federal record, NARA use status: unrestricted)",
                                "attribution_required": False, "width": None, "height": None,
                                "ext": u.rsplit(".", 1)[-1].lower()})
                    break
            if out:
                return out
        except (requests.RequestException, ValueError) as e:
            print(f"  nara: catalog API failed ({str(e)[:80]}); using the NARA copies on Wikimedia Commons")
    return commons(q, kind, orientation, min_h, n, extra='hastemplate:"NARA-image-full"', provider="nara",
                   via="commons mirror (NARA-image-full)")


STOP = set("a an the of in on at to for and or with from by into over under near during new old".split())
BAD_TITLE = re.compile(r"(?i)\b(trailer|gameplay|game|games|advert|advertisement|commercial|promo|logo|intro|outro|"
                       r"slideshow|lecture|interview|podcast|webinar|tutorial|screencast|animation|animated|cartoon|"
                       r"wikipedia|wikimedia|presentation|meme|reaction|subtitles?|lyrics?|karaoke)\b")


DESIGNATION = re.compile(r"(?<![a-z0-9])[a-z]{1,3}-?\d{1,4}[a-z]{0,2}(?![a-z0-9])")   # A-10, F-15EX, B-52, MQ-9


def relevant(title, q):
    """Share of the query's key words found in a file title (Commons / Archive search also matches descriptions,
    which brings game ads and lectures). Plural / singular tolerant. A designation in the query (A-10, F-35, MQ-9)
    is required as a whole: "A-10" must not match "10 minutes", and a title without it scores 0."""
    t = " " + re.sub(r"[^a-z0-9\- ]", " ", (title or "").lower().replace("_", " ")) + " "
    ql, had = q.lower(), False
    for m in DESIGNATION.finditer(ql):
        had = True
        letters, digits = re.match(r"([a-z]+)-?(\d+)", m.group(0)).groups()
        if not re.search(r"(?<![a-z0-9])" + letters + r"[- ]?" + digits + r"(?![0-9])", t):
            return 0.0
        ql = ql.replace(m.group(0), " ")
    words = [w for w in re.findall(r"[a-z0-9]+", ql) if w not in STOP]
    if not words:
        return 1.0
    hit = sum(1 for w in words if re.search(r"\b" + re.escape(w.rstrip("s")) + r"s?\b", t))
    return max(hit / len(words), 0.6 if had else 0.0)   # the designation itself is the strongest match


def openverse(q, kind, orientation, min_h, n):
    """Openverse (Flickr CC and other open collections): photos only, no key."""
    if kind == "video":
        return []
    prm = {"q": q, "page_size": max(n * 4, 12), "license_type": "commercial,modification",
           "aspect_ratio": {"landscape": "wide", "portrait": "tall", "square": "square"}.get(orientation, "wide"),
           "size": "large"}
    if prints_on() and orientation == "landscape":
        prm.pop("aspect_ratio")                  # framed prints: portrait and square photos too
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, timeout=30, params=prm)
    r.raise_for_status()
    out = []
    for h in r.json().get("results", []):
        w, hh = h.get("width"), h.get("height")
        if w and hh and not size_ok(w, hh, min_h, "photo"):
            continue
        lic = f"CC {(h.get('license') or '').upper()} {h.get('license_version') or ''}".strip()
        out.append({"provider": "openverse", "kind": "photo", "url": h.get("url"), "page": h.get("foreign_landing_url"),
                    "author": h.get("creator"), "licence": lic, "licence_url": h.get("license_url"),
                    "attribution_required": (h.get("license") or "") not in ("cc0", "pdm"),
                    "width": w, "height": hh, "ext": (h.get("filetype") or "jpg").lower()})
    return out


def nasa(q, kind, orientation, min_h, n):
    """NASA Image and Video Library: public domain (NASA logo / people's likeness rules apply), no key."""
    mt = "video" if kind == "video" else "image"
    r = requests.get("https://images-api.nasa.gov/search", headers=UA, timeout=30,
                     params={"q": q, "media_type": mt, "page_size": max(n * 3, 10)})
    r.raise_for_status()
    out = []
    for it in (r.json().get("collection") or {}).get("items", [])[: n * 3]:
        d = (it.get("data") or [{}])[0]
        try:
            files = requests.get(it["href"], headers=UA, timeout=30).json()
        except (requests.RequestException, ValueError, KeyError):
            continue
        if mt == "video":
            pick = next((f for f in files if f.endswith("~orig.mp4")), None) or next((f for f in files if f.endswith(".mp4")), None)
        else:
            pick = next((f for f in files if "~large." in f), None) or next((f for f in files if "~orig." in f), None)
        if not pick:
            continue
        out.append({"provider": "nasa", "kind": kind, "url": pick.replace("http://", "https://"),
                    "page": f"https://images.nasa.gov/details/{d.get('nasa_id')}", "author": d.get("center") or "NASA",
                    "licence": "Public domain (NASA media guidelines)", "ext": pick.rsplit(".", 1)[-1].lower(),
                    "width": None, "height": None, "segment": mt == "video"})
    return out


def archive(q, kind, orientation, min_h, n):
    """Internet Archive films (newsreels, documentaries, public-domain films): no key. Video: a segment is cut later."""
    if kind != "video":
        return []
    r = requests.get("https://archive.org/advancedsearch.php", headers=UA, timeout=30, params={
        "q": "(" + " AND ".join(re.findall(r"\w+", q)) + ") AND mediatype:movies AND (licenseurl:*creativecommons* OR licenseurl:*publicdomain*)",
        "fl[]": ["identifier", "title", "licenseurl", "creator"], "rows": 30, "output": "json", "sort[]": "downloads desc"})
    r.raise_for_status()
    out = []
    for d in r.json().get("response", {}).get("docs", []):
        if BAD_TITLE.search(str(d.get("title", ""))) or relevant(str(d.get("title", "")), q) < 0.5:
            continue
        try:
            meta = requests.get(f"https://archive.org/metadata/{d['identifier']}", headers=UA, timeout=30).json()
        except (requests.RequestException, ValueError):
            continue
        mp4s = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp4")]
        if not mp4s:
            continue
        f = max(mp4s, key=lambda f: int(f.get("height") or 0) or int(f.get("size") or 0))
        out.append({"provider": "archive", "kind": "video", "page": f"https://archive.org/details/{d['identifier']}",
                    "url": f"https://archive.org/download/{d['identifier']}/{requests.utils.quote(f['name'])}",
                    "author": d.get("creator") if isinstance(d.get("creator"), str) else None,
                    "licence": d.get("licenseurl") or "see page", "licence_url": d.get("licenseurl"),
                    "width": int(f.get("width") or 0) or None, "height": int(f.get("height") or 0) or None,
                    "duration": _secs(f.get("length")), "ext": "mp4", "segment": True})
    return out


def mixkit(q, kind, orientation, min_h, n):
    """Mixkit free stock video (mixkit.co): no key, no account, direct 1080p mp4s. Mixkit Stock Video Free License
    (free for commercial use, no attribution required). Its search page is read once per query (polite: one page)."""
    if kind != "video" or orientation != "landscape":
        return []
    slug = "-".join(re.findall(r"[a-z0-9]+", q.lower()))
    try:
        r = requests.get(f"https://mixkit.co/free-stock-video/discover/{slug}/", headers=UA, timeout=30)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    out, seen = [], set()
    for path, title, vid in re.findall(r'href="(/free-stock-video/(([a-z0-9-]+?))-(\d{3,6})/)"', r.text) and \
            [(m.group(1), m.group(2), m.group(3)) for m in re.finditer(r'href="(/free-stock-video/([a-z0-9-]+?)-(\d{3,6})/)"', r.text)]:
        if vid in seen:
            continue
        seen.add(vid)
        t = title.replace("-", " ")
        if relevant(t, q) < 0.34:
            continue
        url, w, h = f"https://assets.mixkit.co/videos/{vid}/{vid}-1080.mp4", 1920, 1080
        try:                                           # some clips have no 1080p file: take the 720p one
            r1 = requests.get(url, headers=dict(UA, Range="bytes=0-0"), timeout=15)   # (HEAD is refused by the CDN)
            if r1.status_code not in (200, 206):
                url, w, h = url.replace("-1080.mp4", "-720.mp4"), 1280, 720
        except requests.RequestException:
            pass                                       # keep the 1080p link; the downloader falls back to 720p
        out.append({"provider": "mixkit", "kind": "video", "url": url,
                    "page": "https://mixkit.co" + path, "title": t, "author": "Mixkit",
                    "licence": "Mixkit Stock Video Free License (free, no attribution required)",
                    "width": w, "height": h, "ext": "mp4", "segment": True})
        if len(out) >= n * 2:
            break
    return out


def coverr(q, kind, orientation, min_h, n):
    """Coverr free stock video (coverr.co): no key, no account; the public search page lists each video with its CDN
    folder, the 1080p mp4 sits at <folder>/1080p.mp4. Coverr License (free, no attribution required)."""
    if kind != "video" or orientation != "landscape":
        return []
    try:
        r = requests.get("https://coverr.co/s", params={"q": q}, headers=UA, timeout=30)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    out, seen = [], set()
    for m in re.finditer(r'class="video-link" title="([^"]+)" href="(/videos/[^"]+)".{0,3000}?(https://cdn\.coverr\.co/videos/[a-z0-9-]+)/thumbnail',
                         r.text, re.S):
        title, page, base = m.group(1), m.group(2), m.group(3)
        if base in seen or "premium" in base:           # Coverr+ premium clips carry a watermark: never used
            continue
        seen.add(base)
        if relevant(title, q) < 0.34:
            continue
        out.append({"provider": "coverr", "kind": "video", "url": base + "/1080p.mp4", "page": "https://coverr.co" + page,
                    "title": title, "author": "Coverr", "licence": "Coverr License (free, no attribution required)",
                    "width": 1920, "height": 1080, "ext": "mp4", "segment": True})
        if len(out) >= n * 2:
            break
    return out


PROVIDERS = {"commons": commons, "openverse": openverse, "nasa": nasa,
             "archive": archive, "loc": loc, "nara": nara, "mixkit": mixkit, "coverr": coverr}
FREE = "mixkit,coverr,commons,openverse,nasa,archive"  # need no key, no login (loc and nara too: add them with --providers)
# Generic stock goes to the stock libraries first; YouTube is for specific / official footage only.
STOCK_FIRST = "mixkit,coverr,commons,archive,nasa,openverse"


def yt_fast_ok():
    try:
        import yt_dlp  # noqa: F401
        return True
    except ImportError:
        print("note: yt-dlp not installed (pip install yt-dlp) - YouTube skipped")
        return False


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


def grab_segment(c, dest, dur):
    """Cut only the seconds a shot needs out of a long source (skip intros: start at 25 % of the source)."""
    dur = float(dur or 4.0)                              # a plan shot has no "dur" until build_timeline.py runs
    total = c.get("duration") or 0
    start = max(0.0, total * 0.25) if total > dur * 2 else 0.0
    length = max(2.0, dur + 1.5)
    tmp = dest.with_suffix(".part.mp4")
    if c.get("ytdlp"):
        cmd = ["yt-dlp", "-q", "--no-playlist", "-f",                  # H.264 <= 1080p <= 30 fps first
               "bv*[vcodec^=avc1][height<=1080][fps<=30]/bv*[height<=1080][fps<=30][ext=mp4]/bv*[height<=1080][ext=mp4]/bv*[height<=1080]/b",
               "--download-sections", f"*{start:.1f}-{start + length:.1f}", "--force-keyframes-at-cuts",
               "-o", str(tmp), c["url"]]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-user_agent", UA["User-Agent"], "-ss", f"{start:.2f}", "-i", c["url"].split("?")[0], "-t", f"{length:.2f}",
               "-an", "-vf", "scale=-2:'min(1080,ih)'", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(tmp)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    except subprocess.TimeoutExpired:
        return False
    got = next(iter(sorted(dest.parent.glob(tmp.stem + "*"))), None)
    if p.returncode != 0 or not got or got.stat().st_size < 10000:
        for f in dest.parent.glob(tmp.stem + "*"):   # no half-written files left behind
            f.unlink(missing_ok=True)
        return False
    got.replace(dest)
    # one continuous take (clean_window.py): a cut, dissolve or black frame of the source inside the segment -> the
    # clean stretch long enough for the shot, re-cut; none -> the candidate is refused
    import clean_window
    ok, _why = clean_window.check_clip(dest)
    if not ok:
        need = (dur or 4) + 0.3
        bad = clean_window.bad_times_in(dest)
        s0 = clean_window.find_clean(bad, 0.0, need, 0.0, clean_window.duration(dest), pre=0.0, search=length)
        trimmed = dest.with_suffix(".clean.mp4")
        if s0 is None or subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-i", str(dest), "-t", f"{need:.3f}",
                                         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(trimmed)],
                                        capture_output=True).returncode or not clean_window.check_clip(trimmed)[0]:
            dest.unlink(missing_ok=True)
            trimmed.unlink(missing_ok=True)
            return False
        trimmed.replace(dest)
        start += s0
    c["segment_from"] = round(start, 2)
    return True


def score(c, dur, min_h, orientation):
    s = 0.0
    w0, h0 = c.get("original_size") or (c.get("width"), c.get("height"))   # a thumbnail is chosen to fit the frame
    h = min(w0 or 0, h0 or 0)
    if prints_on() and c.get("kind") == "photo":
        h = max(w0 or 0, h0 or 0) / 0.75 * 0.7 if (w0 and h0) else 0          # prints: long side (see size_ok)
    s += 2 if h >= min_h else (1 if h >= min_h * 0.66 else (-6 if h and c["kind"] == "video" and h < 600 else -2))
    if c["kind"] == "video" and c.get("duration") and dur:
        s += 1.5 if c["duration"] >= dur + 0.5 else -3
    s += {"mixkit": 1.0, "coverr": 0.9, "commons": 0.8, "archive": 0.3, "nasa": 0.4, "loc": 0.8,
          "nara": 0.7}.get(c["provider"], 0)
    if orient_ok(c.get("width"), c.get("height"), orientation, c.get("kind", "photo")):
        s += 1
    return s


def download(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        return True
    tmp = dest.with_suffix(dest.suffix + ".part")
    with http_get(url, stream=True, timeout=60) as r:          # waits and retries on 429 (Wikimedia)
        if r.status_code != 200:
            return False
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(1 << 16):
                fh.write(chunk)
    tmp.replace(dest)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--out", required=True)
    # No per-shot YouTube by default: specific / official footage comes from the library (library.py, one lookup per
    # VIDEO); add ",youtube" to --providers (or BROLL_PER_SHOT_YT=1) for the old per-shot YouTube pass.
    ap.add_argument("--providers", default=FREE + (",youtube" if os.environ.get("BROLL_PER_SHOT_YT") == "1" else ""))
    ap.add_argument("--yt-any-license", action="store_true", help="all of YouTube, not only Creative Commons uploads")
    ap.add_argument("--proxies", help="file with one proxy per line for the YouTube lanes (or BROLL_PROXIES)")
    ap.add_argument("--workers", type=int, default=0,
                    help="shots at once (default: 3 per YouTube lane; 4 without YouTube)")
    ap.add_argument("--orientation", default="landscape", choices=["landscape", "portrait", "square"])
    ap.add_argument("--min-height", type=int, default=1080, help="min short side in px")
    ap.add_argument("--per-query", type=int, default=3)
    ap.add_argument("--kind", default="auto", choices=["auto", "video", "photo"])
    ap.add_argument("--dry-run", action="store_true", help="search only, no downloads")
    ap.add_argument("--no-check", action="store_true", help="skip the automatic clean check (clean_check.py)")
    ap.add_argument("--allow-portrait-prints", action="store_true",
                    help="keep portrait / square photos: the style shows stills as framed prints, not full frame")
    ap.add_argument("--style", help="STYLE.md or style.json: framed prints in it turn on --allow-portrait-prints")
    ap.add_argument("--originals", action="store_true", help="full-size Wikimedia files instead of 1280/1920 px thumbnails")
    ap.add_argument("--real-enough", type=int, default=2,
                    help="skip a shot that already has this many real / official candidates (real_assets.py)")
    ap.add_argument("--also-generic", action="store_true", help="search stock even for shots with real candidates")
    ap.add_argument("--generic-only", action="store_true",
                    help='only the generic lines ("real": false, or "src" S / P, or "source" stock / generic): the run '
                         'library.py starts next to the YouTube downloads; the specific lines wait for the library')
    a = ap.parse_args()
    import priority                                   # the checks (SigLIP, OCR) are CPU-heavy: keep the PC usable
    priority.apply("normal" if os.environ.get("BROLL_PRIORITY") == "normal" else None)
    OPTS.originals = a.originals
    OPTS.prints = a.allow_portrait_prints or bool(a.style and style_wants_prints(a.style))
    if OPTS.prints:
        print("framed prints: portrait and square photos are kept" + (f" ({a.style} describes prints)"
                                                                      if not a.allow_portrait_prints else ""))

    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    shots = plan.get("shots", plan) if isinstance(plan, dict) else plan
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mpath = out / "manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    import manifest_io  # noqa: E402  (scripts/lib)
    provs = [p.strip() for p in a.providers.split(",") if p.strip() in PROVIDERS]
    for bad in [p.strip() for p in a.providers.split(",") if p.strip() in ("pexels", "pixabay", "dailymotion")]:
        print(f"note: {bad} is a blocked source - skipped")

    todo = [s for s in shots if (s.get("query") or s.get("queries")) and s.get("type") not in SKIP_TYPES]
    if a.generic_only:
        todo = [s for s in todo if s.get("real") is False or str(s.get("src", "")).upper() in ("S", "P")
                or str(s.get("source", "")).lower() in ("stock", "generic")]
    if not a.also_generic:
        def n_real(s):
            return sum(1 for c in (manifest.get(str(s.get("id"))) or {}).get("candidates", [])
                       if c.get("tier") in ("official", "real") and c.get("kind") != "post")
        skipped = [str(s.get("id")) for s in todo if n_real(s) >= a.real_enough]
        todo = [s for s in todo if str(s.get("id")) not in skipped]
        if skipped:
            print(f"real material already found for {', '.join(skipped)}: no stock search there (--also-generic to force)")
    use_yt = "youtube" in [p.strip() for p in a.providers.split(",")] and yt_fast_ok()
    pool = yt_fast.LanePool(yt_fast.load_lanes(a.proxies)) if use_yt else None
    if use_yt:
        print(f"youtube lanes: {', '.join(ln.name for ln in pool.lanes)}")
    print(f"{len(todo)} shots need b-roll")
    lock, used = threading.Lock(), set()
    if not a.no_check and subject_check._load() is None:
        print("note: torch + transformers not installed - no subject check (SigLIP); review the sheets with extra care")

    hashes = []

    def seen_pic(path):
        """True when this clip's middle frame matches a clip already kept (re-uploads of the same footage)"""
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", str(path), "-frames:v", "1", "-vf",
                            "scale=17:16,format=gray", "-f", "rawvideo", "-"], capture_output=True)
        if len(p.stdout) < 17 * 16:
            return False
        a_ = __import__("numpy").frombuffer(p.stdout[:17 * 16], "uint8").reshape(16, 17).astype(int)
        h = (a_[:, 1:] > a_[:, :-1]).flatten()                    # difference hash, 256 bits
        with lock:
            if any((h != o).sum() < 40 for o in hashes):
                return True
            hashes.append(h)
        return False

    SOFT = {}                                     # clip path -> soft notes (for the clips the YouTube path keeps)

    def checks(path, s, q):
        """hard flags of a downloaded clip ([] = keep) + the soft notes"""
        if a.no_check:
            return [], {}
        # a framed-print shot searches named archive works by title ("Satire on Tulip Mania Brueghel"): the work
        # found is the point, its "subject" text is only a description, so it is held to the loose threshold
        loose = s.get("loose_subject") or (shot_wants_prints(s) and path.suffix.lower() in clean_check.IMAGE)
        # "people_ok": true on a line whose subject IS people at close range (someone filming herself, a user on a
        # phone): the presenter / talking-head look becomes a soft note for the sheet review instead of a reject
        sub, sub_soft, _ = subject_check.check_full(path, s.get("subject") or q, strict=not loose,
                                                    people_ok=bool(s.get("people_ok")))
        if sub:                                   # off subject / watermark / render: no need to run the OCR
            return sub, {}
        r = clean_check.check(path)
        r["soft"] = r.get("soft", []) + (sub_soft or [])
        SOFT[str(path)] = r["soft"]
        hard = [f for f in r["flags"] if not (f == "bw" and s.get("bw_ok"))]
        if "lowres" in hard and prints_on() and path.suffix.lower() in clean_check.IMAGE:
            sz = r.get("size") or (0, 0)             # a print is judged on its long side (see size_ok)
            if size_ok(sz[0], sz[1], a.min_height, "photo", prints=True):
                hard.remove("lowres")
        if "bars" in r.get("soft", []) and not s.get("bw_ok"):     # 4:3 with bars: only archival shots may keep them
            hard.append("bars")
        if not hard and seen_pic(path):
            hard.append("duplicate")                              # the same footage uploaded twice
        return hard, r

    def do_shot(s):
        sid = str(s.get("id"))
        queries = s.get("queries") or [s["query"]]
        kind = s.get("kind") or ("video" if a.kind == "auto" else a.kind)
        _TL.prints = shot_wants_prints(s)
        need = max(2.0, float(s.get("dur") or 4) + 1.0)
        entries, rejected = [], []
        if use_yt and kind == "video" and not a.dry_run:
            for q in queries:
                if len(entries) >= a.per_query:
                    break
                kept, rej = yt_fast.fetch(q, need, out / sid, pool, n=a.per_query - len(entries), cc=not a.yt_any_license,
                                          used=used, check=lambda pth, q=q: checks(pth, s, q)[0],
                                          prefix=f"youtube{len(entries)}" if entries else "youtube")
                entries += [dict(c, query=q, provider="youtube", file=f"{sid}/{c['file']}",
                                 soft_flags=SOFT.get(str(out / sid / c["file"]), [])) for c in kept]
                rejected += rej
        found = []
        if len(entries) < a.per_query:
            for q in queries:
                for p in provs:
                    try:
                        found += [dict(c, query=q) for c in PROVIDERS[p](q, kind, a.orientation, a.min_height, a.per_query) if not blocked_source(c)]
                    except requests.RequestException as e:
                        print(f"  {sid} {p}: {e}")
                if len(found) >= a.per_query:
                    break
            if not found and not entries and kind == "video":   # fall back to stills (a move is added at render time)
                for p in provs:
                    try:
                        found += [dict(c, query=queries[0]) for c in PROVIDERS[p](queries[0], "photo", a.orientation,
                                                                                   a.min_height, a.per_query)]
                    except requests.RequestException as e:
                        print(f"  {sid} {p}: {e}")
        found.sort(key=lambda c: -score(c, s.get("dur"), a.min_height, a.orientation))
        seen, tries = set(), 0
        for c in found:
            if len(entries) >= a.per_query or tries >= a.per_query * 4:
                break
            if c["url"] in seen:
                continue
            seen.add(c["url"])
            tries += 1
            dest = out / sid / f"{c['provider']}_{len(entries) + 1}.{c['ext']}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                ok = True if a.dry_run else (grab_segment(c, dest, s.get("dur")) if c.get("segment") else download(c["url"], dest))
            except (requests.RequestException, OSError):
                ok = False
            if ok and not a.dry_run:
                hard, r = checks(dest, s, c["query"])
                if hard:
                    rejected.append({"file": dest.name, "provider": c["provider"], "page": c.get("page"), "flags": hard,
                                     "text": r.get("text")})
                    dest.unlink(missing_ok=True)
                    ok = False
                else:
                    c = dict(c, soft_flags=r.get("soft", []), scene_text=r.get("scene_text"))
            if ok:
                entries.append(dict(c, file=str(dest.relative_to(out)).replace("\\", "/"), source_id=sources.source_id(c)))
        entries = [dict(c, tier="generic") for c in entries]
        with lock:
            mine = set(provs) | ({"youtube"} if use_yt else set())      # this run replaces only its own providers

            def upd(prev):
                other = [c for c in prev.get("candidates", []) if c.get("tier") in ("official", "real")
                         or c.get("kind") == "post" or c.get("provider") not in mine]
                return {**prev, "line": s.get("line"), "queries": queries, "subject": s.get("subject"),
                        "candidates": other + entries,
                        "rejected": [r for r in prev.get("rejected", []) if r.get("provider") not in mine] + rejected}
            fresh = manifest_io.update(mpath, sid, upd)         # re-read + locked: other runs write this file too
            manifest.clear()
            manifest.update(fresh)
            print(f"  {sid}: {len(entries)} candidates, {len(rejected)} rejected by the checks  ({queries[0]})")

    t0 = time.time()
    workers = a.workers or (min(8, 3 * len(pool.lanes)) if pool else 4)
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(do_shot, todo))
    print(f"{len(todo)} shots in {time.time() - t0:.0f} s")
    empty = [k for k, v in manifest.items() if not v["candidates"]]
    print(f"-> {mpath}")
    if empty:
        print(f"no candidates for {len(empty)} shots: {', '.join(empty[:20])} - rewrite their queries "
              f"(more literal / more generic) or plan a graphic there")
        # say WHY they are empty: a run where the picture check threw most clips out needs a broader "subject"
        # (the 'must show' text), not new queries - a narrative subject ("a finger holding an app icon") rejects
        # every plain stock clip the query found ("hands texting on a smartphone")
        flags = {}
        for k in empty:
            for r in manifest[k].get("rejected", []):
                for f in r.get("flags", []):
                    flags[f] = flags.get(f, 0) + 1
        if flags:
            top = sorted(flags.items(), key=lambda x: -x[1])
            print("  why they are empty: " + ", ".join(f"{f} x{n}" for f, n in top[:5]))
            if top[0][0] == "off_subject":
                print("  mostly off_subject: the clips were found but did not show the line's 'subject'. Make the "
                      "subject the plain thing a stock clip can show ('a smartphone in a hand', 'a courtroom'), "
                      "or set \"loose_subject\": true on the line, then run again")


if __name__ == "__main__":
    sys.exit(main())
