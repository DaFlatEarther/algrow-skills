#!/usr/bin/env python3
"""
Real screens of the subject, captured instead of redrawn: YouTube thumbnails + titles, web pages, PDF pages.
No login, no cookies, no paid API.

    python source.py capture yt    VIDEO_ID_OR_URL ... --out DIR             thumbnail (max resolution) + title + channel
    python source.py capture page  URL --out DIR [--name N] [--full] [--selector CSS] [--scroll PX] [--width 1920]
                                   [--height 1080] [--dark] [--wait MS]
    python source.py capture pdf   URL_OR_FILE --page N --out DIR [--find "phrase" ...] [--zoom 2.5]

yt    The thumbnail comes from YouTube's image CDN (i.ytimg.com: maxresdefault, else sddefault / hqdefault), the title
      and channel from the public oEmbed endpoint (1 request per video, logged in the YouTube request budget of
      source.py yt when that module is present). Writes DIR/yt_<id>.jpg + DIR/yt_<id>.json. Use them for YouTube UI
      devices (a video page, a grid of thumbnails, a channel row): the real thumbnail and title in the channel's
      layout, never an invented one. The YouTube page itself is rebuilt in HTML around these real parts (the watch
      page needs a consent click in some countries and changes often).
page  A headless Chromium screenshot of a public page: viewport (DIR/<name>.png) and with --full the whole page
      (DIR/<name>_full.png, for scrolling devices). --images PX also saves the page's own pictures (product
      screens, photos, banners) at full size when their short side is >= PX; --scale 2 for sharp text. --selector crops to one element (an article, a post, a table)
      with a transparent-free tight box; --scroll scrolls first. Common cookie / consent banners are clicked away
      (Accept / Agree / OK / Got it / Reject all) and pop-ups closed (close button, else Escape); LOOK at
      the PNG before using it. A login wall or bot check is reported, not worked around.
pdf   One page of a PDF (URL or local file) rendered at --zoom (2.5 = ~200 dpi) with PyMuPDF to DIR/<name>_p<N>.png.
      --find returns the box of each phrase on that page (pixels of the PNG) in the .json, ready for a highlight /
      box / underline device on the REAL document.

Every capture adds a row to DIR/manifest.json: kind (thumbnail / page / document), url, retrieved (UTC), title,
rights note. Credit the source in CREDITS.md. These are the subject's own public material shown for commentary:
fine to use with credit, unlike the REFERENCE video's finished edit, which is never copied.
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def add_manifest(out, row):
    mf = out / "manifest.json"
    rows = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    rows = [r for r in rows if r.get("file") != row["file"]] + [row]
    mf.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


def vid_id(s):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})", s)
    return m.group(1) if m else (s if re.fullmatch(r"[\w-]{11}", s) else None)


def log_yt(n):
    """one line in source.py yt's request log, so the oEmbed calls count in the same YouTube budget view"""
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        import time
        import yt_fast
        with yt_fast.LOG.open("a", encoding="utf-8") as f:
            for _ in range(n):
                f.write(json.dumps({"t": round(time.time(), 1), "lane": "direct", "kind": "oembed", "status": 200}) + "\n")
    except Exception:
        pass


def cmd_yt(a):
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ok = 0
    for s in a.videos:
        v = vid_id(s)
        if not v:
            print(f"  {s}: not a video id / url"); continue
        img = None
        for q in ("maxresdefault", "sddefault", "hqdefault"):
            try:
                b = get(f"https://i.ytimg.com/vi/{v}/{q}.jpg")
                if len(b) > 3000:          # the 120x90 grey placeholder is ~1 kB
                    img, qual = b, q; break
            except Exception:
                continue
        meta = {}
        try:
            u = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={v}")
            meta = json.loads(get(u)); log_yt(1)
        except Exception as e:
            print(f"  {v}: no oEmbed ({e.__class__.__name__}: private, removed or blocked)")
        if not img:
            print(f"  {v}: no thumbnail"); continue
        f = out / f"yt_{v}.jpg"; f.write_bytes(img)
        info = {"id": v, "url": f"https://www.youtube.com/watch?v={v}", "title": meta.get("title"),
                "channel": meta.get("author_name"), "channel_url": meta.get("author_url"), "thumbnail": qual}
        (out / f"yt_{v}.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        add_manifest(out, {"file": f.name, "kind": "thumbnail", "url": info["url"], "retrieved": now(),
                           "title": info["title"], "channel": info["channel"],
                           "rights": "the channel's thumbnail, shown for commentary with credit"})
        print(f"  {v}: {qual} -> {f.name}  {info['title']!r} / {info['channel']!r}")
        ok += 1
    return 0 if ok else 1


def close_modals(page):
    """newsletter / announcement pop-ups over the page: a close button, else Escape"""
    for sel in ('[aria-label="Close"]', '[aria-label="close"]', 'button:has-text("×")', 'button:has-text("✕")',
                '[class*="modal"] [class*="close"]', '[class*="popup"] [class*="close"]', '[data-dismiss="modal"]'):
        try:
            el = page.locator(sel)
            if el.count() and el.first.is_visible():
                el.first.click(timeout=1500); page.wait_for_timeout(500); return sel
        except Exception:
            continue
    try:
        page.keyboard.press("Escape"); page.wait_for_timeout(300)
    except Exception:
        pass
    return None


CONSENT_RE = re.compile(r"^\s*(accept|agree|allow|i agree|i accept)( all)?( cookies)?\s*$|^\s*reject (all|optional)( cookies)?\s*$"
                        r"|^\s*(got it|ok|okay|tout accepter|j'accepte|accepter|alle akzeptieren)\s*$", re.I)


def dismiss(page):
    """cookie / consent banners: the first visible button (or link-button) whose whole label is an accept / reject"""
    for frame in [page.main_frame] + [f for f in page.frames if f is not page.main_frame]:
        for b in (frame.get_by_role("button", name=CONSENT_RE), frame.get_by_role("link", name=CONSENT_RE),
                  frame.get_by_text(CONSENT_RE)):       # styled <a>/<span> buttons have no button role
            try:
                for k in range(min(b.count(), 5)):
                    if b.nth(k).is_visible():
                        label = b.nth(k).inner_text().strip()
                        b.nth(k).click(timeout=1500); page.wait_for_timeout(700); return label
            except Exception:
                continue
    return None


def cmd_page(a):
    from playwright.sync_api import sync_playwright
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    name = a.name or re.sub(r"[^\w-]+", "_", urllib.parse.urlparse(a.url).netloc + urllib.parse.urlparse(a.url).path).strip("_")[:60]
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(headless=True)
        except Exception:
            b = pw.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=a.scale, user_agent=UA,
                            color_scheme="dark" if a.dark else "light", locale="en-US")
        p = ctx.new_page()
        resp = p.goto(a.url, wait_until="domcontentloaded", timeout=45000)
        try:
            p.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        clicked = dismiss(p)
        modal = close_modals(p)
        p.wait_for_timeout(a.wait)
        status = resp.status if resp else None
        body = (p.inner_text("body") or "")[:4000].lower()
        wall = any(w in body for w in ("verify you are human", "captcha", "access denied", "sign in to continue",
                                       "log in to continue", "unusual traffic"))
        if a.scroll:
            p.mouse.wheel(0, a.scroll); p.wait_for_timeout(800)
        files = []
        if a.selector:
            el = p.locator(a.selector).first
            f = out / f"{name}.png"; el.screenshot(path=str(f)); files.append(f)
        else:
            f = out / f"{name}.png"; p.screenshot(path=str(f)); files.append(f)
            if a.full:
                f2 = out / f"{name}_full.png"; p.screenshot(path=str(f2), full_page=True); files.append(f2)
        title = p.title()
        imgs = []
        if a.images:   # the page's own pictures at full size: better than a screenshot of them (priority 1)
            seen = set()
            for src, w, h in p.evaluate("""()=>[...document.images].map(e=>[e.currentSrc||e.src,e.naturalWidth,e.naturalHeight])"""):
                if not src or src in seen or src.startswith("data:") or src.endswith(".svg") or min(w, h) < a.images:
                    continue
                seen.add(src)
                try:
                    data = get(src)
                except Exception:
                    continue
                ext = Path(urllib.parse.urlparse(src).path).suffix.lower() or ".jpg"
                f = out / f"{name}_img{len(imgs) + 1:02d}{ext if ext in ('.png', '.jpg', '.jpeg', '.webp', '.gif') else '.jpg'}"
                f.write_bytes(data); imgs.append((f, src, w, h))
        b.close()
        for f, src, w, h in imgs:
            add_manifest(out, {"file": f.name, "kind": "page image", "url": src, "page": a.url, "retrieved": now(),
                               "size": [w, h], "rights": "the site's own picture, shown for commentary with credit"})
            print(f"  image {f.name} {w}x{h} <- {src[:90]}")
    for f in files:
        add_manifest(out, {"file": f.name, "kind": "page", "url": a.url, "retrieved": now(), "title": title,
                           "http": status, "consent_clicked": clicked, "modal_closed": modal, "wall": wall,
                           "rights": "screenshot of a public page, shown for commentary with credit"})
    print(f"  {a.url}: HTTP {status}, title {title!r}, consent {clicked or '-'}, pop-up {modal or '-'} -> {', '.join(x.name for x in files)}")
    if wall or (status and status >= 400):
        print("  WARNING: login wall / bot check / error page: LOOK at the PNG, do not use it if it is not the page")
        return 2
    return 0


def cmd_pdf(a):
    import fitz
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    src = a.src
    if re.match(r"https?://", src):
        data = get(src.split("#")[0], timeout=60)
        doc = fitz.open(stream=data, filetype="pdf")
    else:
        doc = fitz.open(src)
    n = a.page - 1
    if not 0 <= n < doc.page_count:
        print(f"  page {a.page} outside 1..{doc.page_count}"); return 1
    pg = doc[n]
    name = a.name or Path(urllib.parse.urlparse(src).path).stem[:50]
    pix = pg.get_pixmap(matrix=fitz.Matrix(a.zoom, a.zoom), alpha=False)
    f = out / f"{name}_p{a.page}.png"; pix.save(str(f))
    found = {}
    for phrase in a.find or []:
        found[phrase] = [[round(r.x0 * a.zoom), round(r.y0 * a.zoom), round((r.x1 - r.x0) * a.zoom), round((r.y1 - r.y0) * a.zoom)]
                         for r in pg.search_for(phrase)]
    info = {"file": f.name, "page": a.page, "pages": doc.page_count, "size": [pix.width, pix.height], "find": found}
    (out / f"{name}_p{a.page}.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    add_manifest(out, {"file": f.name, "kind": "document", "url": src, "retrieved": now(), "page": a.page,
                       "rights": "page of a public document, shown for commentary with credit"})
    print(f"  {f.name} {pix.width}x{pix.height}; " + "; ".join(f"{k!r}: {len(v)} box(es) {v[:2]}" for k, v in found.items()))
    return 0


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="source.py capture", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    y = sub.add_parser("yt"); y.add_argument("videos", nargs="+"); y.add_argument("--out", required=True)
    p = sub.add_parser("page"); p.add_argument("url"); p.add_argument("--out", required=True); p.add_argument("--name")
    p.add_argument("--full", action="store_true"); p.add_argument("--selector"); p.add_argument("--scroll", type=int, default=0)
    p.add_argument("--width", type=int, default=1920); p.add_argument("--height", type=int, default=1080)
    p.add_argument("--dark", action="store_true"); p.add_argument("--wait", type=int, default=1500)
    p.add_argument("--images", type=int, default=0, metavar="PX", help="also save the page's own pictures whose short side is >= PX")
    p.add_argument("--scale", type=float, default=1, help="device scale factor (2 = sharp 2x screenshots)")
    d = sub.add_parser("pdf"); d.add_argument("src"); d.add_argument("--page", type=int, required=True)
    d.add_argument("--out", required=True); d.add_argument("--name"); d.add_argument("--find", action="append")
    d.add_argument("--zoom", type=float, default=2.5)
    a = ap.parse_args(argv)
    return {"yt": cmd_yt, "page": cmd_page, "pdf": cmd_pdf}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
