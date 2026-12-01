#!/usr/bin/env python3
"""Free pictures + clips: Wikimedia Commons (public domain / CC; no key) and, when the client added free keys,
Pexels + Pixabay stock video (~/.config/stylevid/pexels.key, ~/.config/stylevid/pixabay.key).

  "$SV_PY" -I tools/commons.py img "<query>" [N]         Commons photos: title | size | licence | author
  "$SV_PY" -I tools/commons.py get "<File:Title.jpg>" sources/img/<name>.jpg   (prints the credit line)
  "$SV_PY" -I tools/commons.py vid "<query>" [N]         Commons video clips (webm / ogv): title | size | length | licence
  "$SV_PY" -I tools/commons.py get "<File:Clip.webm>" sources/stock/<name>.mp4  (converted to H.264)
  "$SV_PY" -I tools/commons.py stock "<query>" [N]       Pexels / Pixabay videos: id | size | length | link
  "$SV_PY" -I tools/commons.py stockget <link> sources/stock/<name>.mp4

Always LOOK at what you download (contact sheet / Read the image) before using it. Commons credits (CC BY / BY-SA)
go into script/image_credits.txt automatically."""
import json, os, sys, time, urllib.parse
import requests

PROJ = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = {"User-Agent": "channel-style-video/1.0 (video research tool)"}
API = "https://commons.wikimedia.org/w/api.php"


def api(params, tries=4):
    """Commons API with retries (it rate-limits bursts and then answers with an HTML page)"""
    import time
    for i in range(tries):
        r = requests.get(API, params=params, headers=UA, timeout=40)
        try:
            return r.json()
        except ValueError:
            time.sleep(3 * (i + 1))
    raise SystemExit("Wikimedia Commons is not answering (rate limit) - wait a minute and try again")


def key(name):
    p = os.path.expanduser(f"~/.config/stylevid/{name}.key")
    return open(p).read().strip() if os.path.exists(p) else None


def img(q, n=12):
    j = api({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                  "gsrsearch": f"filetype:bitmap {q}", "gsrlimit": max(n * 2, 20), "prop": "imageinfo",
                                  "iiprop": "url|size|extmetadata|mime"})
    pages = (j.get("query") or {}).get("pages", {})
    rows = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        lic = (meta.get("LicenseShortName") or {}).get("value", "?")
        w, h = ii.get("width", 0), ii.get("height", 0)
        if w < 800 or "svg" in ii.get("mime", ""):
            continue
        rows.append((w * h, p["title"], w, h, lic, strip((meta.get("Artist") or {}).get("value", ""))[:40]))
    rows.sort(reverse=True)
    for _, t, w, h, lic, a in rows[:n]:
        print(f"{t} | {w}x{h} | {lic} | {a}")
    if not rows:
        print("nothing >= 800 px wide - try other words")


def vid(q, n=10):
    j = api({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                  "gsrsearch": f"filetype:video {q}", "gsrlimit": max(n * 2, 20), "prop": "imageinfo",
                                  "iiprop": "url|size|extmetadata|mime|mediatype"})
    pages = (j.get("query") or {}).get("pages", {})
    rows = []
    for p in pages.values():
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        w, h = ii.get("width", 0), ii.get("height", 0)
        if w < 640:
            continue
        rows.append((w, p["title"], w, h, round(float(ii.get("duration") or 0)), (meta.get("LicenseShortName") or {}).get("value", "?")))
    rows.sort(reverse=True)
    for _, t, w, h, d, lic in rows[:n]:
        print(f"{t} | {w}x{h} | {d}s | {lic}")
    if not rows:
        print("no video >= 640 px wide")


def strip(html):
    import re
    return re.sub(r"<[^>]+>", "", html or "").strip()


def get(title, out):
    j = api({"action": "query", "format": "json", "titles": title, "prop": "imageinfo",
             "iiprop": "url|extmetadata", "iiurlwidth": 1920})   # 1920 = a standard thumbnail size (others are throttled)
    p = next(iter(j["query"]["pages"].values()))
    ii = p["imageinfo"][0]
    is_video = title.lower().rsplit(".", 1)[-1] in ("webm", "ogv", "ogg", "mpg", "mpeg", "mp4", "mov")
    url = ii["url"].split("?")[0] if is_video else (ii.get("thumburl") or ii["url"])
    os.makedirs(os.path.dirname(os.path.join(PROJ, out)) or ".", exist_ok=True)
    urls = [url]
    if is_video:   # Commons' own 1080p / 720p transcodes are smaller and less rate-limited than the originals
        base, name = url.rsplit("/", 1)
        tb = base.replace("/commons/", "/commons/transcoded/", 1) + "/" + name + "/" + name
        urls = [tb + ".1080p.vp9.webm", tb + ".720p.vp9.webm", tb + ".1080p.webm", tb + ".720p.webm", url]
    data = None
    for u in urls:
        for i in range(4):
            r = requests.get(u, headers=UA, timeout=300)
            if r.status_code == 429:
                time.sleep(8 * (i + 1)); continue
            break
        if r.status_code == 200 and not r.headers.get("content-type", "").startswith("text/html"):
            data = r.content; break
    if data is None:
        raise SystemExit(f"could not download {title} (HTTP {r.status_code}) - Commons is rate-limiting; wait a few minutes or pick another file")
    if is_video:
        import subprocess, tempfile
        tmp = os.path.join(tempfile.mkdtemp(), "src." + title.rsplit(".", 1)[-1])
        open(tmp, "wb").write(data)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-movflags", "+faststart", os.path.join(PROJ, out)], check=True)
    else:
        open(os.path.join(PROJ, out), "wb").write(data)
    meta = ii.get("extmetadata", {})
    lic = (meta.get("LicenseShortName") or {}).get("value", "?")
    art = strip((meta.get("Artist") or {}).get("value", ""))
    credit = f"{title.replace('File:', '')} - {art or 'unknown author'} - {lic} - via Wikimedia Commons"
    if "public domain" not in lic.lower() and "cc0" not in lic.lower():
        cf = os.path.join(PROJ, "script", "image_credits.txt")
        have = open(cf).read() if os.path.exists(cf) else ""
        if credit not in have:
            open(cf, "a").write(credit + "\n")
    print(f"{out}  ({len(data) // 1024} KB)  {credit}")
    time.sleep(2)   # be gentle: Commons blocks bursts of downloads for ~30 min


def stock(q, n=10):
    found = False
    k = key("pexels")
    if k:
        r = requests.get("https://api.pexels.com/videos/search", params={"query": q, "per_page": n, "orientation": "landscape", "size": "medium"},
                         headers={"Authorization": k, **UA}, timeout=40)
        for v in r.json().get("videos", []):
            best = max((f for f in v.get("video_files", []) if (f.get("width") or 0) <= 2560), key=lambda f: f.get("width") or 0, default=None)
            if best:
                found = True
                print(f"pexels {v['id']} | {best.get('width')}x{best.get('height')} | {v.get('duration')}s | {best['link']} | {v.get('url')}")
    k = key("pixabay")
    if k:
        r = requests.get("https://pixabay.com/api/videos/", params={"key": k, "q": q, "per_page": max(3, n), "safesearch": "true"}, headers=UA, timeout=40)
        for h in r.json().get("hits", []):
            v = h.get("videos", {}).get("large") or h.get("videos", {}).get("medium")
            if v and v.get("url"):
                found = True
                print(f"pixabay {h['id']} | {v.get('width')}x{v.get('height')} | {h.get('duration')}s | {v['url']} | {h.get('pageURL')}")
    if not found:
        print("no stock results" + ("" if key("pexels") or key("pixabay") else " - no Pexels / Pixabay key set (free keys: pexels.com/api, pixabay.com/api/docs; "
                                     "save to ~/.config/stylevid/pexels.key or pixabay.key). Use YouTube / Commons instead."))


def stockget(link, out):
    data = requests.get(link, headers=UA, timeout=300).content
    os.makedirs(os.path.dirname(os.path.join(PROJ, out)) or ".", exist_ok=True)
    open(os.path.join(PROJ, out), "wb").write(data)
    print(f"{out} ({len(data) // 1024 // 1024} MB)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(0)
    {"img": lambda: img(a[1], int(a[2]) if len(a) > 2 else 12), "get": lambda: get(a[1], a[2]),
     "vid": lambda: vid(a[1], int(a[2]) if len(a) > 2 else 10),
     "stock": lambda: stock(a[1], int(a[2]) if len(a) > 2 else 10), "stockget": lambda: stockget(a[1], a[2])}[a[0]]()
