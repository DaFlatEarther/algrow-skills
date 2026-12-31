#!/usr/bin/env python3
"""
material.py - the material of a film in whole batches, from the script and the facts alone, before the plan is ready (assets/film_starter/MATERIAL.md).
Run it from the film's folder. Everything lands in captures/, clips/raw/, photos/, project/assets/ and is listed in mat/.

    python material.py pages  FACTS.md [--more "address ; words"]     every page of the facts file: read, the words found, captured, one sheet with the marks. What is there already stays: only new pages are taken (--again NAME)
    python material.py crops  [build/plan.json] [--only s014,s020]    the piece of a page each scene shows, cut round its words, with their boxes
    python material.py videos SEARCHES.txt | --say "words|words" ID ...   one list of videos for the whole film; the seconds at which somebody says it (--say: ONE DOWNLOAD of the hour a video)
    python material.py fetch  VIDEOS.txt | ID[:from-to][@place] ...   all downloads asked for together -> clips/raw/ (a file that is there is kept), listed in mat/footage.md; --wish: from the 30 kept for later; --wait: when the hour is used up
    python material.py photos WANTS.txt | --take "name=B other=C"     Commons, Openverse, Flickr and the pages' own pictures: one lettered sheet per wish, then the big files
    python material.py still  CLIP@SECONDS ...                        the sharpest frame round that second of the same shot, full size -> photos/
    python material.py straight PICTURE "x,y x,y x,y x,y" [W H]       a sign, a screen, a page photographed from the side: its four corners -> upright, seen from the front, in its own size
    python material.py posts  [ADDRESS ...] [--pages] [--account NAME] [--about WORD] --from 201707 --to 201809     real posts: embedded in articles, and on pages of X the archive kept -> mat/posts.json
    python material.py free   build FILM_DIR ... --channel NAME | find "hands money" | take NUMBER name     clips with a clear free licence that earlier films of this computer hold

pages: FACTS.md is any list or table in which an address (http...) stands in the same line as its fact. Short names count too ("W = https://... ; H = https://...").
  Words between quotes and the numbers of the line are looked up on the page, so nobody has to know its exact wording: the page's own sentence is marked.
  captures/NAME.txt holds the text of the page: the plan copies its marks from there, word for word. A price alone on its line counts too (a fact that says "price" without the number: the first one after the headline).
  The call stops at its time (--cap) and says so; the same command goes on with what is left. A page that refused (http 403, 404) is not asked again.
crops: a scene names its page in plan.json: "page": {"name": "variety_moviepass", "mark": ["$9.95 monthly fee"], "head": true}. Several: a list. A phrase the capture
  does not have yet is captured first, all of them in one batch. Any capture serves, also one of `source_queue.py capture --out captures/NAME`. Words far down a page lie in NAME_2: name the page itself.
  A piece ends on a whole line and before a video, a button or an advert. Words too far apart to be read on one piece get one each: page_e01, page_e01b; words that would be under 16 px high on the film are a STOP. Result: project/assets/page_<scene>.png + .json, boxes as x, y, width, height.
videos: one search a line (YouTube through the Algrow key when there is one, else source.py yt's ways). --say asks for the captions, and each video costs one download of the
  hour (100), like a film: only for long ones, a few at a time. Captions once asked for stay in mat/captions/, other words of the same video cost nothing.
fetch: @place = where in the film it is needed, a scene (@a05) or a second of the voice (@2:15; in a list file: `ID:120-200 | a05 | ...`). What the first half of the film needs is
  fetched first, then what has no place, last the second half. 30 of the 100 downloads of an hour stay for the wishes of the writers: `fetch --wish ID:10-40` takes from them.
  The hour rolls and is shared by all jobs of the account. Is it used up, the call says when the next ones are free and ends with code 3; with --wait (in the background) it fetches them as they come.
photos: `name | words or address | which line it serves`. An address is a picture, a page, or a `File:` page of Commons; several lines with one name make one sheet to choose from.
  Sizes are those of the original, nothing is enlarged. Flickr (CC BY, CC0, public domain) is asked when the others give little: 1024 px at most.
straight: W H are the true proportions when they are known; the result is never larger than what the photo holds. A corner outside the photo is refused: no missing part is made up.
Nothing here loads a model, and nothing asks YouTube over the own connection when BROLL_NO_DIRECT=1.
"""
import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib")]
if __name__ == "__main__" and sys.argv[1:2] == ["crops"]:                                      # a thin command: the server of this computer does the work
    import desk
    if (_code := desk.ask("crops", sys.argv[2:])) is not None:
        sys.exit(_code)
import argparse
import difflib
import html
import json
import re
import subprocess
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
import source_queue as Q  # noqa: E402
from cut_orders import probe, with_dash  # noqa: E402  (standard library only)

HIDDEN = {"creationflags": 0x08000000} if os.name == "nt" else {}
HOME = Path.home() / ".cache" / "video-style-replicator"
BAD = re.compile(r"(?i)gettyimages|alamy|shutterstock|istock|dreamstime|depositphotos|123rf|stock\.adobe|ftcdn|agefotostock|imago|bigstock|zumapress|pexels|pixabay|dailymotion|loc\.gov|freepik|vecteezy")
FREE = re.compile(r"(?i)(https?://(?:[\w-]+\.)?(?:mixkit\.co|coverr\.co|commons\.wikimedia\.org|archive\.org|images\.nasa\.gov)/[^\s|;,)]+)")
norm = lambda s: re.sub(r"\s+", " ", str(s).translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"', 0x2013: "-", 0x2014: "-", 0xa0: " "})).strip()
say = lambda *a: print(*a, flush=True)


def note(name, rows, head=""):
    """one line per file in mat/NAME; a line for the same file replaces the old one"""
    f = Path("mat") / name
    f.parent.mkdir(exist_ok=True)
    old = f.read_text(encoding="utf-8").splitlines() if f.exists() else ([head] if head else [])
    new = {r.split("|")[0].strip() for r in rows}
    keep = [l for l in old if l.split("|")[0].strip() not in new]
    f.write_text("\n".join(keep + rows) + "\n", encoding="utf-8")
    return f


def ask(reqs, jobs=8, each=60, whole=None):
    """requests to the machine's queue, side by side, `each` seconds for all of them; with `whole` every one has its own `each`, and all together that long"""
    Q.ensure_server()
    end = time.time() + (whole or each)

    def one(r):
        try:
            return Q.call(r, min(end, time.time() + each))
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)[:120]}
    with ThreadPoolExecutor(jobs) as p:
        return list(p.map(one, reqs))


# ------------------------------------------------------------------------------------------------ pages
def quoted(s):
    """the words in quotes, straight or curly, also short ones ("25%")"""
    return [q for m in re.findall(r'"([^"]{1,240})"|[\u201c\u201e]([^\u201c\u201d]{1,240})[\u201d\u201c]', s) if len(q := (m[0] or m[1]).strip()) > 1]


def read_facts(f):
    """{address: [facts]}: addresses with the text of their line; `F01 | the fact | source | https://... | sure | "words of the page"` as well as free lines. A short name given anywhere as `W = https://...` stands for its address in every cell, "no. 5" for the addresses of row 5"""
    text = Path(f).read_text(encoding="utf-8-sig")
    short = dict(re.findall(r"\b([A-Z][A-Za-z0-9]{0,11})\s*=\s*(https?://\S+)", text))
    out, of_row = {}, {}
    for l in text.splitlines():
        if re.search(r"\b[A-Z][A-Za-z0-9]{0,11}\s*=\s*https?://", l):
            continue
        row = re.match(r"\|\s*(\d+)\s*\|", l)
        urls = [u.rstrip(").,;|") for u in re.findall(r"https?://[^\s|<>]+", l)]
        fact = re.sub(r"https?://[^\s|<>]+", " ", l)
        cells = [c.strip() for c in fact.split("|") if c.strip()]
        names = " ".join(re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', " ", c) for c in cells[1:])      # the source stands in any cell (a date may follow it), never inside quoted words
        urls += [short[k] for k in re.findall(r"\b[A-Z][A-Za-z0-9]{0,11}\b", names) if k in short]
        urls += [u for n in re.findall(r"\bno\.\s*(\d+)", names) for u in of_row.get(n, [])[:1]]
        if row:
            of_row[row[1]] = urls
        fact = cells[1] if len(cells) > 1 and re.fullmatch(r"[-*\s]*[A-Z]{1,2}\d+\.?", cells[0]) else max(cells, key=len) if cells else ""
        fact += "".join(f' "{q}"' for c in cells for q in quoted(c) if q not in fact)      # the words to show may have a cell of their own
        for u in dict.fromkeys(urls):
            if not re.search(r"(youtube\.com|youtu\.be|twitter\.com|//x\.com)", u):
                out.setdefault(u, []).append(fact)
    return out


def name_of(u):
    """variety_moviepass_1202527956 -> short, readable, the same every time"""
    p = urllib.parse.urlparse(re.sub(r"^https?://web\.archive\.org/web/\w+/", "", u))
    site = re.sub(r"^(www|news|en|m|edition|blog)\.", "", p.hostname or "page").split(".")[0]
    slug = [w for w in re.split(r"[^a-z0-9]+", re.sub(r"\.\w{2,5}$", "", p.path.lower())) if len(w) > 2 and not w.isdigit() and w not in ("the", "and", "for", "news", "article", "wiki", "html", "index", "web", "story", "com")]
    return re.sub(r"[^a-z0-9_]", "", "_".join([site] + (slug[-4:] if len(slug) < 6 else slug[:4])))[:48] or "page"


PRICE = re.compile(r"(?i)(?:(?:from|now|only|starting at|our price:?)\s+)?[$\u20ac\u00a3]\s?\d[\d,]*(?:\.\d\d)?(?:\s?(?:/|per|an?)\s?(?:month|mo|year|yr|week|day|page)\b\.?)?")


def read_page(raw):
    """headline, sentences, the page's own large pictures [(address, words)]"""
    pic = re.search(r'<meta[^>]+(?:property|name)="(?:og|twitter):image(?::src)?"[^>]+content="([^"]+)"|<meta[^>]+content="([^"]+)"[^>]+property="og:image"', raw)
    t = re.sub(r"(?is)<!--.*?-->|<(script|style|noscript|svg|nav|footer|form|template)\b.*?</\1>", " ", raw)
    clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"(?i)<sup[^>]*>.*?</sup>|<[^>]+>", lambda m: "" if m[0].lower().startswith("<sup") or re.match(r"</?(a|b|i|em|strong|span|u)\b", m[0], re.I) else " ", x))).strip()
    head = next((clean(x) for x in re.findall(r"(?is)<h1\b[^>]*>(.*?)</h1>", t) if len(clean(x)) > 12), "").split(" (")[0]
    out = []
    for x in re.findall(r"(?is)<(?:p|li|blockquote|h2|h3|figcaption|td)\b[^>]*>(.*?)</(?:p|li|blockquote|h2|h3|figcaption|td)>", t):
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“‘$])", clean(x)):
            if len(s) > 15 and s not in out:
                out.append(s)
    a = max(0, t.lower().find("<h1"))
    for x in (re.sub(r"(?i)</?(?:a|b|i|em|strong|span|u|sup|small)\b[^>]*>", "", t[a:] + t[:a]), t[a:] + t[:a]):      # a price that stands alone, also one in pieces ($ 47 .99), those after the headline first
        out += [s for s in dict.fromkeys(clean(y) for y in re.findall(r">([^<>]{2,60})<", re.sub(r"\s+", " ", x))) if PRICE.fullmatch(s) and not any(s in o for o in out if PRICE.fullmatch(o))]
    pics = {html.unescape(next(g for g in pic.groups() if g)): head} if pic else {}
    for tag in re.findall(r"(?is)<img\b[^>]+>", t):                          # what the article shows: people, places, things, with the words under it
        at = {k.lower(): html.unescape(v) for k, v in re.findall(r"""([\w-]+)=["']([^"']*)["']""", tag)}
        many = [x.strip().split() for x in re.split(r",\s+", at.get("srcset") or at.get("data-srcset") or "") if x.strip()]
        big = max(many, key=lambda x: int(re.sub(r"\D", "", x[1]) or 0) if len(x) > 1 else 0, default=[""])[0]
        u, wide = big or at.get("data-src") or at.get("src") or "", re.sub(r"\D", "", at.get("width", ""))
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("http") and not (wide and int(wide) < 400) and not re.search(r"(?i)logo|icon|avatar|gravatar|sprite|badge|pixel|1x1|\.svg|\.gif", u):
            pics.setdefault(u, at.get("alt") or head)
    return head, out, list(pics.items())[:7]


NUMBER = re.compile(r"(?:[$€£]\s?)?\d[\d,.]*\d?(?:\s?(?:%|percent|million|billion|thousand|trillion))?")
STOP = set("the and for that with from this was were has have had its his her their they them said says about after before into over than then when what who which would could will not but are per all one two by of in on to at a an is it as be".split())


def key_words(s):
    return {w for w in re.findall(r"[a-z]{3,}", norm(s).lower())} - STOP


def cut_to(s, a, b, most=14):
    """the piece of sentence s round the characters a..b: at most `most` words, whole words"""
    W = [(m.start(), m.end()) for m in re.finditer(r"\S+", s)]
    i = next((k for k, w in enumerate(W) if w[1] > a), 0)
    j = next((k for k in range(len(W) - 1, -1, -1) if W[k][0] < b), len(W) - 1)
    while j - i + 1 < most and (i > 0 or j < len(W) - 1):
        if j < len(W) - 1:
            j += 1
            if re.search(r"[.,;:!?]$", s[W[j][0]:W[j][1]]) and j - i > 6:
                break
        elif i > 0:
            i -= 1
    return s[W[i][0]:W[j][1]].strip(" ,;:")


def exact(phrase, sentences):
    """the page's own wording of a phrase: the same words, else nearly the same ones (8 of 10 letters alike), else ''"""
    q = norm(phrase).strip(" .,;:\"'").lower()
    for s in sentences:
        a = norm(s).lower().find(q)
        if a >= 0 and len(norm(s)) == len(s):
            return s[a:a + len(q)]
        if a >= 0:
            return norm(s)[a:a + len(q)]
    best, n = (0, ""), len(q.split())
    kw = key_words(q)
    for s in sentences:
        if len(kw & key_words(s)) < max(1, len(kw) * .5):
            continue
        W = norm(s).split()
        for k in range(max(1, len(W) - n + 1)):
            p = " ".join(W[k:k + n])
            r = difflib.SequenceMatcher(None, q, p.lower()).ratio()
            if r > best[0]:
                best = (r, p)
    return best[1].strip(" ,;:\"'") if best[0] >= .8 else ""


def marks(facts, head, sentences, most=6):
    """the words of a page that carry the facts of its lines"""
    out, asked, wall = [head] if head else [], [], sum(len(s) > 15 for s in sentences) < 4      # a wall: the text did not come, the browser may see the page all the same
    for f in facts:
        for q in quoted(f):                                               # not in the text: looked for on the page itself as it stands here, last
            p = exact(q, [head] + sentences)
            (out if p else asked).append(p or q)
        kw = key_words(f)
        nums = [m[0].strip(" .,") for m in NUMBER.finditer(norm(f))]
        real = [x for x in nums if not re.fullmatch(r"(19|20)\d\d|\d{1,2}", x)]
        for x in dict.fromkeys(real):
            got = [(len(kw & key_words(s)), -len(s), s) for s in sentences if re.search(r"(?<![\d.,])" + re.escape(x.lower()) + r"(?![\d])", norm(s).lower())]
            if got or wall and re.search(r"(?<![\w-])" + re.escape(x), norm(f)) or x[0] in "$\u20ac\u00a3":                            # a price the text does not have: a shop's script puts it there, so it is looked for on the page itself
                s = norm(max(got)[2]) if got else x
                a = s.lower().find(x.lower())
                p = cut_to(s, a, a + len(x))
                if not any(p in o or o in p for o in out[1:] + asked):
                    (out if got else asked).append(p)
        if not any(x[0] in "$\u20ac\u00a3" for x in nums) and re.search(r"(?i)[$\u20ac\u00a3]|\bprices?\b", f):      # the price is wanted, and nobody knows it yet
            out += [s for s in sentences if PRICE.fullmatch(s)][:1]
        if not real and len(out) < 2 and sentences:                       # a fact without a number: the sentence that shares most of its words
            n, _, s = max((len(kw & key_words(s)), -len(s), s) for s in sentences)
            if n >= 3:
                out.append(cut_to(norm(s), 0, min(len(s), 90)))
    said = {norm(q).lower() for f in facts for q in quoted(f)}
    return list(dict.fromkeys([o for o in out if len(o) > 5 or PRICE.fullmatch(o) or norm(o).lower() in said] + asked))[:most]


def capture(reqs, cap=240, why=None):
    """one batch for all; -> {name: json of the capture}; `why` gets the reason of each that failed"""
    if not reqs:
        return {}
    Path("build").mkdir(exist_ok=True)
    f = Path("build") / f"pages_{int(time.time())}.json"
    f.write_text(json.dumps(reqs, indent=1, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(HERE / "source_queue.py"), "batch", str(f), "--cap", str(cap), "--report", str(f.with_suffix(".report.json"))],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, **HIDDEN)
    say("  " + (r.stdout.strip().splitlines() or [r.stderr.strip()[-300:] or "no answer"])[0])
    if why is not None and f.with_suffix(".report.json").exists():
        why.update({Path(x["req"]["out"]).name: str(x["why"]) for x in json.loads(f.with_suffix(".report.json").read_text(encoding="utf-8"))["missing"]})
    out = {}
    for q in reqs:
        j = Path(q["out"] + ".json")
        if j.exists():
            out[Path(q["out"]).name] = json.loads(j.read_text(encoding="utf-8"))
    return out


# what stays on top of the text while the page is photographed: tables of contents, headers that follow, "add us on ..." bubbles
OVER = ["[class*='preferred-source']", "[class*='PreferredSource']", "[class*='google-preferred']", "[role='tooltip']", ".vector-page-titlebar-toc", ".vector-sticky-header-container", "[class*='newsletter-signup']",
        "body > div:not([class]):not([id]):not(:has(*))"]                 # an empty box without a name straight in the page: the bubble "How your data is used" of Google hangs in one (TechCrunch)


def order(name, url, find, archive=False):
    return {"kind": "capture", "url": url, "out": str(Path("captures") / name), "narrow": True, "find": find, "hide": OVER, **({} if archive or "web.archive.org" in url else {"live_first": True})}


def pictures_of(name, folder="captures"):
    """the pictures of a captured page, [(name, its json)]: the page, then the parts further down that hold words asked for (NAME_2, NAME_3)"""
    read = lambda n: json.loads(Path(folder, n + ".json").read_text(encoding="utf-8"))  # noqa: E731
    first = [(name, read(name))] if Path(folder, name + ".json").exists() else []
    return first + [(n, read(n)) for _, j in first for n in j.get("more") or [] if Path(folder, n + ".json").exists()]


def png_of(name):
    f = Path("captures") / (name + "_full.png")
    return f if f.exists() else f.with_name(name + ".png")


def same_site(asked, got):
    h = lambda u: ".".join((urllib.parse.urlparse(re.sub(r"^https?://web\.archive\.org/web/\w+/", "", str(u))).hostname or "").split(".")[-2:])
    return h(asked) == h(got)


def sheet(items, out, cols=6, w=330, h=440):
    """pages with their marks: the piece round them; items: (name, picture, {phrase: boxes})"""
    from PIL import Image, ImageDraw
    Image.MAX_IMAGE_PIXELS = None
    S = Image.new("RGB", (w * cols, (h + 18) * -(-len(items) // cols)), "#222")

    def piece(item):
        _, png, boxes = item
        im = Image.open(png)
        ys = sorted(b[1] for v in boxes.values() for b in v or [])
        top = max(0, (ys[0] if ys else 0) - im.width // 6) if im.height > im.width * h // w else 0      # a piece is shown whole: its own edges are what is checked
        x = im.crop((0, top, im.width, min(im.height, top + im.width * h // w))).convert("RGB")
        d = ImageDraw.Draw(x)
        for v in boxes.values():
            for a, b, c, e in v or []:
                d.rectangle((a - 4, b - top - 4, a + c + 4, b - top + e + 4), outline="#e0002a", width=max(3, im.width // 200))
        x.thumbnail((w - 6, h))
        return x
    with ThreadPoolExecutor(6) as pool:
        pieces = list(pool.map(piece, items))
    for k, ((name, _, boxes), x) in enumerate(zip(items, pieces)):
        S.paste(x, (k % cols * w + 3, k // cols * (h + 18) + 16))
        ImageDraw.Draw(S).text((k % cols * w + 4, k // cols * (h + 18) + 3), f"{name}  {len([1 for v in boxes.values() if v])}/{len(boxes)} marked", fill="#ffe27a")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    S.save(out, quality=86)
    return out


def words_of(u):
    """(headline, sentences, pictures) of a page; a wall or a page made by a script: the archived copy has the words"""
    text = lambda g: read_page(Path(g["result"]["path"]).read_bytes().decode("utf-8", "replace")) if g.get("ok") else ("", [], [])
    head, S, pic = text(ask([{"kind": "fetch", "url": u, "max_mb": 12}], each=25)[0])
    if sum(len(x) > 15 for x in S) < 4:
        w = ask([{"kind": "wayback", "url": u}], each=20)[0]
        snap = str((w.get("result") or {}).get("snapshot") or "")
        if snap:
            h2, S2, p2 = text(ask([{"kind": "fetch", "url": re.sub(r"/web/(\d+)[a-z_]*/", r"/web/\1id_/", snap), "max_mb": 12}], each=30)[0])
            head, S, pic = h2 or head, S2 or S, p2 or pic
    return head, S, pic


def pdf_page(u, facts, meta, shown):
    """the page of a PDF that holds the quoted words, as a picture with their boxes, like any other page; -> its line for pages.md"""
    n, C = name_of(u), Path("captures")
    try:
        import fitz
        r = ask([{"kind": "fetch", "url": u, "max_mb": 60}], 1, 90)[0]
        if not r.get("ok"):
            raise OSError(r.get("error"))
        doc = fitz.open(r["result"]["path"], filetype="pdf")
        text = [" ".join(p.get_text().split()) for p in doc]
        S = [x for t in text for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", t) if len(x) > 15]
        find = list(dict.fromkeys(norm(q) for f in facts for q in quoted(f))) or marks(facts, "", S)
        hits = [[q for q in find if p.search_for(q)] for p in doc]
        k = max(range(len(hits)), key=lambda x: (len(hits[x]), -x))
        z = 1700 / doc[k].rect.width
        doc[k].get_pixmap(matrix=fitz.Matrix(z, z), alpha=False).save(str(C / f"{n}_full.png"))
        box = {q: [[round(b.x0 * z), round(b.y0 * z), round(b.width * z), round(b.height * z)] for b in doc[k].search_for(q)] or None for q in find}
        (C / f"{n}.txt").write_text("\n".join([u, f"# PDF, {len(text)} pages, page {k + 1} is the picture"] + S), encoding="utf-8")
        (C / f"{n}.json").write_text(json.dumps({"page": u, "title": f"page {k + 1}", "file": f"{n}_full.png", "scale": z, "boxes": box}, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        return f"{n} | NOT CAPTURED | {u} | a PDF: {str(e)[:80]} | {facts[0][:90]}"
    meta[n] = {"url": u, "find": find, "pics": [], "facts": facts, "words": sum(len(t.split()) for t in text)}
    shown.append((n, C / f"{n}_full.png", box))
    return f"{n} | {len(hits[k])} of {len(find)} phrases | {u} page {k + 1} | " + " ; ".join(f'"{q}"' if box[q] else f'NOT FOUND "{q}"' for q in find) + f" | {facts[0][:110]}"


LATE = re.compile(r"(?i)deadline|not done before|film cap|budget used up|timeout|no slot|blocked \d+ s")


def have_pages():
    """mat/pages.json: {name: what was asked and found}"""
    f = Path("mat/pages.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def still_open(facts, old, again=()):
    """the pages that have to be taken, {address: facts}: those of the list without a capture, or named in `again` (its name, or "all"). A capture that is there may have been repaired by hand"""
    same = lambda u: u.split("#")[0].rstrip("/")
    there = {same(m["url"]): n for n, m in old.items() if re.search(r"(?i)http 4(?!29|08)\d\d", m.get("why") or "") or any(Path("captures", n + e).exists() for e in ("_full.png", ".png"))}      # a site that refused is left alone
    return {u: f for u, f in facts.items() if there.get(same(u)) is None or "all" in again or there[same(u)] in again}


def pages(a):
    t0 = time.time()
    facts, old, more = read_facts(a.facts), have_pages(), {}
    for m in a.more or []:
        u, _, w = m.partition(" ")
        more.setdefault(u.rstrip(";"), []).append(w.strip(" ;"))
    facts = {u: facts.get(u, []) + w for u, w in more.items()} if more and old else {**facts, **{u: facts.get(u, []) + w for u, w in more.items()}}
    every = len(facts)
    facts = still_open(facts, old, {x for q in a.again or [] for x in re.split(r"[,\s]+", q) if x})
    if len(facts) < every:
        say(f"{every - len(facts)} pages are there already (or refused) and stay as they are, {len(facts)} to take. One of them once more: --again NAME (or all); `crops` finds new words on a page by itself")
    if not facts:
        return
    cap = a.cap or min(420, max(240, 18 * len(facts)))
    say(f"{len(facts)} pages take about {len(facts) // 5 + 1} to {len(facts) * 25 // 60 + 2} minutes. This call photographs for {cap / 60:.0f} minutes, then lists what it has; is something left, the same command goes on with it")
    urls = [u for u in facts if not re.search(r"(?i)\.pdf($|\?)", u)]
    pdfs = [u for u in facts if u not in urls]
    Path("captures").mkdir(exist_ok=True)
    Q.ensure_server()
    with ThreadPoolExecutor(12) as pool:                                  # one slow site holds nobody up
        got = list(pool.map(words_of, urls))
    reqs, meta, names = [], {}, {n for n, m in old.items() if m["url"] not in facts}
    for u, (head, S, pic) in zip(urls, got):
        n = name_of(u)
        while n in names:
            n += "b"
        names.add(n)
        find = marks(facts[u], head, S)
        (Path("captures") / f"{n}.txt").write_text("\n".join([u, "# " + head] + S), encoding="utf-8")
        meta[n] = {"url": u, "find": find, "pics": pic, "facts": facts[u], "words": sum(len(s.split()) for s in S)}
        reqs.append(order(n, u, find))
    say(f"{len(urls)} pages read in {time.time() - t0:.0f} s, {sum(1 for m in meta.values() if m['words'] > 60)} with their text -> captures/NAME.txt")
    Path("mat").mkdir(exist_ok=True)
    (Path("mat") / "pages.json").write_text(json.dumps({**have_pages(), **meta}, indent=1, ensure_ascii=False), encoding="utf-8")      # stopped from outside: the next call knows them
    why = {}
    J = capture(reqs, cap, why)
    lost = [n for n in meta if n not in J or not any((J[n].get("boxes") or {}).values()) and meta[n]["find"]]
    if lost:                                                              # a wall in front of the live page: the archived copy, once
        J.update({n: j for n, j in capture([order(n, meta[n]["url"], meta[n]["find"], True) for n in lost], max(90, min(150, 12 * len(lost))), why).items()})
    rows, shown, late = [], [], []
    for n, m in meta.items():
        j = J.get(n)
        if not j and LATE.search(why.get(n, "deadline")) and not re.search(r"(?i)http 4\d\d", why.get(n, "")):
            late.append(n)
            rows.append(f"{n} | NOT YET, its time was over | {m['url']} | the same command takes it | {m['facts'][0][:90]}")
            continue
        if not j or not same_site(m["url"], j.get("page")):
            m["why"] = why.get(n, "")[:200]
            rows.append(f"{n} | NOT CAPTURED | {m['url']} | " + (f"the picture is ANOTHER page ({j.get('page')}): do not use it | " if j else f"{(re.findall(r'(?:http|HTTP) [45][0-9][0-9]|ERR_[A-Z0-9_]+|no text|blank|wall', m['why']) or ['no usable picture'])[-1]} | ") + f"take another outlet with the same fact: {m['facts'][0][:90]}")
            continue
        P = pictures_of(n)
        b = {k: next((x["boxes"][k] for _, x in P if (x.get("boxes") or {}).get(k)), None) for k in j.get("boxes") or {}}
        shown += [(x, png_of(x), {k: v for k, v in (y.get("boxes") or {}).items() if v or not b[k]} if x == n else {k: v for k, v in y["boxes"].items() if v}) for x, y in P]
        rows.append(f"{n} | {sum(1 for v in b.values() if v)} of {len(b)} phrases | {j.get('page') or m['url']} | " + (" ; ".join(f'"{k}"' for k, v in b.items() if v) if b else "nothing was looked for: its line in the facts has no words in quotes")
                    + ("".join(f' ; NOT FOUND "{k}"' for k, v in b.items() if not v)) + f" | {m['facts'][0][:110]}")
    for u in pdfs:
        rows.append(pdf_page(u, facts[u], meta, shown))
    f = note("pages.md", rows, "# pages: name (captures/NAME_full.png, .json, .txt) | phrases | address | the words marked | the fact it serves")
    (Path("mat") / "pages.json").write_text(json.dumps({**have_pages(), **meta}, indent=1, ensure_ascii=False), encoding="utf-8")       # read again: another call may have added some
    first = max([int(m[1]) for p in Path("look").glob("pages_*.jpg") if (m := re.fullmatch(r"pages_(\d+)", p.stem))], default=0) + 1
    for k in range(0, len(shown), 12):
        say("  look:", sheet(shown[k:k + 12], f"look/pages_{k // 12 + first}.jpg"))
    say(f"{sum('NOT CAPTURED' not in r and 'NOT YET' not in r for r in rows)} of {len(rows)} pages in captures/, listed in {f}: {time.time() - t0:.0f} s")
    if late:
        say(f"NOT DONE: {len(late)} pages were not reached in time ({', '.join(late)}). The same command once more goes on with them")


# ------------------------------------------------------------------------------------------------ crops
def free_rows(g, y0, y1, line):
    """the rows of a page no line of text, picture or box runs through: as few strokes as the rows next to the words, and their ground"""
    import numpy as np
    strokes, tone = (np.abs(np.diff(g, axis=1)) > 40).sum(1), np.median(g, axis=1)
    near = [y for y in range(max(0, int(y0 - 3 * line)), min(len(g), int(y1 + 3 * line))) if not y0 <= y < y1]
    if not near or strokes[near].min() > .03 * g.shape[1]:                # the words stand in a photo
        return np.zeros(len(g), bool)
    few = strokes[near].min()
    return (strokes <= few + 2) & (np.abs(tone - np.median(tone[[y for y in near if strokes[y] == few]])) < 40)


def letters(boxes, w, h):
    """how high the smallest marked words of a piece are on the film when all of it is in the frame, in px (R41 wants 16; page-soft measures the same way)"""
    import numpy as np
    return .7 * min(float(np.median([b[3] for b in v])) for v in boxes) * min(2, 1920 / w, 1080 / h)


def together(name, marks_, tall):
    """the marks that can stand on one piece and be read there: one list for each piece, in the order of the plan"""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    at, G = [], []
    for m in marks_:
        for n, (cap, j) in enumerate(pictures_of(name)):
            v = next((v for k, v in (j.get("boxes") or {}).items() if v and norm(k).lower() == norm(m).lower()), None)
            if v:
                at.append((n, min(b[1] for b in v), max(b[1] + b[3] for b in v), m, v, Image.open(png_of(cap)).width))
                break
        else:
            return [marks_]                                               # not there: crop_one says so
    for x in sorted(at, key=lambda x: x[:3]):
        L = [*(G[-1] if G else []), x]
        rows = max(y[2] for y in L) - L[0][1] + 12 * L[0][4][0][3]        # with the lines round them
        if G and L[0][0] == x[0] and letters([y[4] for y in L], x[5], max(rows, tall * x[5])) >= 16:
            G[-1].append(x)
        else:
            G.append([x])
    return sorted((sorted((y[3] for y in g), key=marks_.index) for g in G), key=lambda g: marks_.index(g[0])) or [marks_]


def crop_one(cap, marks_, out, head, tall):
    """the rows round the marks: whole lines of text, and nothing of a video, a button or an advert above or below;
    -> (size, boxes), None when a phrase is missing, or the height of its letters on the film when nobody could read them there: then nothing is written"""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    for cap, j in pictures_of(cap):                                       # words far down the page have a picture of their own
        B = {norm(k).lower(): v for k, v in (j.get("boxes") or {}).items() if v}
        if all(norm(m).lower() in B for m in marks_):
            break
    else:
        return None
    top = next(iter(j.get("boxes") or {}), None)
    want = {m: B[norm(m).lower()] for m in marks_}
    if head and top and (j["boxes"].get(top)):
        want.setdefault(top, j["boxes"][top])
    if not want:
        return None
    im = Image.open(png_of(cap)).convert("RGB")
    line = float(np.median([b[3] for v in want.values() for b in v]))
    y0, y1 = min(b[1] for v in want.values() for b in v), max(b[1] + b[3] for v in want.values() for b in v)
    if y1 > im.height:                                                    # an old capture that ends above these words
        return None
    first, last = int(max(0, y0 - tall * im.width - 6 * line)), int(min(im.height, y1 + tall * im.width + 6 * line))
    g = np.asarray(im.crop((0, first, im.width, last)).convert("L"), np.int16)
    # what does not belong to the text: the boxes the page named, and black ones (a video without its picture) on a light page
    aside, dark = [(b[1], b[1] + b[3]) for b in j.get("aside") or []], np.diff(np.r_[0, ((g < 30).mean(1) > .5) & (np.median(g) > 128), 0].astype(int))
    aside += [(p + first, q + first) for p, q in zip(np.flatnonzero(dark == 1), np.flatnonzero(dark == -1)) if q - p > 2 * line]
    lo, hi = max([first] + [q for p, q in aside if q <= y0 + .3 * line]), min([last] + [p for p, q in aside if p >= y1 - .3 * line])
    a, b = max(lo, y0 - 3.2 * line), min(hi, y1 + 3.2 * line)
    more = tall * im.width - (b - a)
    if more > 0:                                                          # at least this shape: more of the page round it, where there is room
        up = min(more * .4, a - lo)
        down = min(more - up, hi - b)
        a, b = a - min(more - down, a - lo), b + down
    free = free_rows(g, y0 - first, y1 - first, line)

    def edge(y, p, q):
        """the middle of the free rows nearest to y between p and q, so that a line of text is in or out as a whole"""
        p, q = int(max(first, p)), int(min(last, q))
        r = np.flatnonzero(free[p - first:q - first]) + p
        if not len(r):
            return y
        s = e = int(r[np.abs(r - y).argmin()])
        while s > p and free[s - 1 - first]:
            s -= 1
        while e < q - 1 and free[e + 1 - first]:
            e += 1
        m = min(.35 * line, (e - s) / 2)
        return min(max(y, s + m), e - m)
    a, b = int(edge(a, max(lo, a - 2.5 * line), y0 + .3 * line)), int(edge(b, y1 - .3 * line, min(hi, b + 2.5 * line))) + 1
    if b - a < 8:
        return None
    im = im.crop((0, a, im.width, b))
    if (px := letters(want.values(), *im.size)) < 16:
        return px
    k = min(1, 2400 / max(im.size))
    if k < 1:
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    bx = {p: [[round(x * k, 1), round((y - a) * k, 1), round(w * k, 1), round(h * k, 1)] for x, y, w, h in v] for p, v in want.items()}
    tmp = Path(out).with_name(f".{os.getpid()}_{time.time_ns()}_{Path(out).name}")          # whole or not there: a scene may be reading it
    im.save(tmp)
    os.replace(tmp, out)
    Path(out).with_suffix(".json").write_text(json.dumps({"size": list(im.size), "page": j.get("page"), "title": j.get("title"), "boxes": bx}, ensure_ascii=False), encoding="utf-8")
    return im.size, bx


def crops(a):
    t0 = time.time()
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8-sig"))
    meta = json.loads(Path("mat/pages.json").read_text(encoding="utf-8")) if Path("mat/pages.json").exists() else {}
    only, todo, again = set((a.only or "").split(",")) - {""}, [], {}
    shots = plan.get("shots") if isinstance(plan, dict) else plan
    if not isinstance(shots, list) or not all(isinstance(s, dict) and s.get("id") for s in shots):
        sys.exit(f"{a.plan}: " + ('a scene has no "id"' if isinstance(shots, list) else 'the list "shots" is missing') + '. It has to look like {"shots": [{"id": "s014", "page": {"name": "variety_moviepass", "mark": ["exact words"]}}]}')
    for s in shots:
        P = s.get("page") or []
        for i, p in enumerate(P if isinstance(P, list) else [P]):
            if not only or s["id"] in only:
                p = {"name": p} if isinstance(p, str) else p
                if not isinstance(p, dict) or not p.get("name"):
                    sys.exit(f'{a.plan}: the page of {s["id"]} has no "name" (names: mat/pages.md)')
                todo.append((s["id"], f"page_{s['id']}" + (f"_{i + 1}" if i else ""), p))
    if not todo:
        sys.exit('no scene of the plan names a page: "page": {"name": "variety_moviepass", "mark": ["exact words"], "head": true}')
    A = Path("project/assets")
    A.mkdir(parents=True, exist_ok=True)
    bad = []
    for sid, out, p in todo:                                              # the page's own wording, and what the capture does not have yet
        n, f, pics = p["name"], Path(f"captures/{p['name']}.txt"), pictures_of(p["name"])
        if not f.exists() and not pics:
            bad.append(f"{sid}: no page {n!r} in captures/ (names: mat/pages.md)")
            continue
        has = {norm(k).lower(): k for _, j in pics for k, v in (j.get("boxes") or {}).items() if v}
        want = [p.get("mark")] if isinstance(p.get("mark"), str) else p.get("mark") or []
        if not f.exists() and any(norm(m).lower() not in has for m in want):      # captured by hand, and other words are wanted now: its text once
            head, S, _ = words_of(pics[0][1].get("page") or "")
            f.write_text("\n".join([pics[0][1].get("page") or "", "# " + head] + S), encoding="utf-8")
        S = [l.lstrip("# ") for l in f.read_text(encoding="utf-8").splitlines()[1:]] if f.exists() else []
        p["_mark"] = []
        for m in want:
            w = has.get(norm(m).lower()) or exact(m, S) or (m if len(S) < 4 else "")      # its text was behind a wall: looked for in the browser as it stands in the plan
            if not w:
                near = max(S, key=lambda s: len(key_words(m) & key_words(s)), default="")
                bad.append(f"{sid}: {m!r} is not on {n}. Nearest: {near[:240]!r}")
                continue
            if norm(w).lower() != norm(m).lower().strip(" .,;:\"'"):
                say(f"  {sid}: the page says {w!r}, not {m!r}: does the scene still say the truth?")
            p["_mark"].append(w)
        lack = [m for m in p["_mark"] if norm(m).lower() not in has]
        if lack:
            again.setdefault(n, []).extend(m for m in lack if m not in again.get(n, []))
    if again:
        reqs = []
        for n, L in again.items():
            old = list(pictures_of(n)[0][1].get("boxes") or {}) if pictures_of(n) else meta.get(n, {}).get("find", [])
            reqs.append(order(n, Path(f"captures/{n}.txt").read_text(encoding="utf-8").splitlines()[0], old + L))
        say(f"{len(reqs)} pages once more, for words of the plan they were not asked for")
        capture(reqs, 150)
    rows, items, jobs, apart = [], [], [(sid, out, p, None) for sid, out, p in todo if "_mark" not in p], []
    taken = {f"page_{s['id']}" for s in shots} | {o for _, o, _ in todo}
    for sid, out, p in todo:                                              # words far apart on the page: a piece for each group, page_e01 and page_e01b
        if "_mark" not in p:
            continue
        L, tall, P = p["_mark"], p.get("tall", a.tall), pictures_of(p["name"])
        top, f = next(iter(P[0][1].get("boxes") or {}), None) if P else None, Path(f"captures/{p['name']}.txt")
        if p.get("head", not L) and top and (not f.exists() or f.read_text(encoding="utf-8").splitlines()[1:2] != ["# "]) and any((j.get("boxes") or {}).get(top) for _, j in P) and norm(top).lower() not in {norm(m).lower() for m in L}:
            L = L + [top]                                                 # the headline
        G = together(p["name"], L, tall)
        names = [out] + [n for c in "bcdefghijkl" if (n := out + c) not in taken][:len(G) - 1]
        jobs += [(sid, n, p, g) for n, g in zip(names, G)]
        if len(G) > 1:
            apart.append(f"{sid}: its words stand too far apart on {p['name']} to be read on one piece, so there are {len(G)}: " + "; ".join(f"{n}.png = " + " / ".join(f'"{m[:50]}"' for m in g) for n, g in zip(names, G)))
    for sid, out, p, g in jobs:
        if g is None:
            continue
        r = crop_one(p["name"], g, A / f"{out}.png", False, p.get("tall", a.tall)) if g and Path(f"captures/{p['name']}.json").exists() else None
        if not r:
            bad.append(f"{sid}: {p['name']} has no box for its words, look at captures/{p['name']}_full.png")
            continue
        if isinstance(r, float):
            bad.append(f"STOP {sid}: the marked words of {out}.png would be {r:.0f} px high on the film, 16 is the least (R41): not made. Take the page narrow: source_queue.py capture ADDRESS --narrow --find \"{g[0][:40]}\" --out captures/{p['name']}, "
                       "a smaller \"tall\" in the plan if it has one, or another page with the same words")
            continue
        j = json.loads((A / f"{out}.json").read_text(encoding="utf-8"))
        items.append((out, A / f"{out}.png", r[1]))
        rows.append(f"- {sid}: capture | {j.get('page')} | {(j.get('title') or '')[:90]}: " + " / ".join(f'"{k}"' for k in r[1]) + f" ({out}.png, {r[0][0]}x{r[0][1]})")
    f = Path("mat/pages_used.md")
    ids = {r.split(":")[0] for r in rows}
    f.write_text("\n".join([l for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if l.split(":")[0] not in ids] + rows) + "\n", encoding="utf-8")
    for k in range(0, len(items), 12):
        say("  look:", sheet(items[k:k + 12], f"look/crops_{k // 12 + 1}.jpg"))
    for b in apart + bad:
        say("  " + b)
    say(f"{len(items)} of {len(jobs)} pieces in project/assets/page_<scene>.png, their rows for ASSETS.md in {f}: {time.time() - t0:.0f} s")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ videos
def key_api():
    import algrow_api
    api = algrow_api.Algrow()
    return None if api.dead else api


SHOWN = re.compile(r"(?i)\b(footage|b-?roll|stock|free download|no copyright|royalty.free|drone|4k|loop|ambience|walk\w*|vlog|tour|haul|unbox\w*|review|set-?up|install\w*|how to|tutorial|fix\w*|repair\w*|"
                   r"replac\w*|clean\w*|refill\w*|restor\w*|commercial|official)\b")
bare = lambda s: norm(s or "").replace("|", "/")                                                 # a "|" in a title would be read as the next column


def clock_of(s):
    s = int(s or 0)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def videos(a):
    t0, api = time.time(), key_api()
    if a.say:
        if not api:
            sys.exit("the words of a video need the Algrow key; without it: read the description and look at the strip")
        need, C_ = {w: re.compile(rf"(?<!\w){re.escape(w)}(?!\w)") for w in (norm(w).lower() for w in a.say.split("|")) if w}, Path("mat/captions")
        a.what = [v.strip() for v in a.what]
        C_.mkdir(parents=True, exist_ok=True)
        new = [v for v in dict.fromkeys(a.what) if not (C_ / f"{v}.json").exists()]
        say(f"  {len(new)} of {len(a.what)} videos are asked for their words: {len(new)} DOWNLOADS of the hour, {api.says()}")

        def one(v):
            try:
                C = json.loads((C_ / f"{v}.json").read_text(encoding="utf-8")) if v not in new else [[float(t), str(s)] for t, s in api.captions(v)]
                (C_ / f"{v}.json").write_text(json.dumps(C, ensure_ascii=False), encoding="utf-8")
            except Exception as e:  # noqa: BLE001
                return [f"{v}: no captions ({str(e)[:200]})"]
            out = []
            for i, (t, s) in enumerate(C):
                near = norm(" ".join(x[1] for x in C[i:i + 2])).lower()
                for w, r in need.items():
                    if r.search(near) and not r.search(norm(C[i + 1][1] if i + 1 < len(C) else "").lower()):
                        out.append(f"{v} | {t:.0f} s | {w} | ...{near[:110]}")
            return out[:12] + ([f"{v}: and {len(out) - 12} more, the last at {out[-1].split(' | ')[1]}: ask for more of the sentence"] if len(out) > 12 else []) or [f"{v}: none of the words"]
        with ThreadPoolExecutor(10) as p:
            R = list(p.map(one, dict.fromkeys(a.what)))
        say("\n".join(x for r in R for x in r) + f"\n{time.time() - t0:.0f} s, {api.says()}")
        return 3 if any("no download is left" in r[0] for r in R) else 0
    qs = [l.strip() for f in a.what for l in (Path(f).read_text(encoding="utf-8").splitlines() if Path(f).is_file() else [f]) if l.strip() and not l.startswith("#")]
    out = {}
    if not api:
        import yt_fast
        POOL = yt_fast.LanePool(yt_fast.load_lanes(), per_lane=1)

    def find(q):
        try:
            if api:
                return api.search(q, a.n)
            lane = POOL.take(60)
            try:
                return yt_fast.search_raw(q, lane, cc=False)[:a.n] if lane else []
            finally:
                if lane:
                    POOL.give(lane)
        except Exception as e:  # noqa: BLE001
            say(f"  {q}: {str(e)[:100]}")
            return []
    with ThreadPoolExecutor(12) as p:
        for q, R in zip(qs, p.map(find, qs)):
            for x in R:
                if not x.get("shorts"):
                    out.setdefault(x["id"], (x, q, []))[2].append(q)
    def retold(x):
        """a small film of minutes uploaded lately about an old story: another narrator's cut of the same pictures. No stock clip and nobody who shows a thing"""
        return (x.get("duration") or 0) >= 180 and bool(re.search(r"\b(hour|day|week|month)s?\b", str(x.get("published")))) and (x.get("views") or 0) < 20000 and not SHOWN.search(x.get("title") or "")
    out = dict(sorted(out.items(), key=lambda q: retold(q[1][0])))
    rows = [f"{v} | {'RETOLD? ' if retold(x) else ''}{bare(x.get('channel'))} | {clock_of(x.get('duration'))} | {x.get('published') or ''} | {x.get('views') or ''} views | {bare(x.get('title'))[:110]} | {bare(q)}" for v, (x, q, _) in out.items()]
    f = note("videos.md", rows, "# the log of the searches, what was FOUND (what is on disk: footage.md, what was cut: clips_cut.md): id | channel | length | when | views | title | the search that found it. `material.py fetch` takes ids, or id:from-to")
    say("\n".join(rows))
    say(f"{len(rows)} videos of {len(qs)} searches -> {f}: {time.time() - t0:.0f} s" + (f", {api.says()}" if api else ""))


def half_of(places):
    """[0 needed in the first half of the film, 1 not said, 2 in the second half] for places such as "a05" (a scene of the plan) or "2:15" (a second of the voice)"""
    ids, end = [], 0
    for f in ("build/plan.json", "build/timeline.json"):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
            ids = ids or [str(s.get("id")) for s in (d["shots"] if isinstance(d, dict) else d)]
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            pass
    try:
        d = json.loads(Path("build/words.json").read_text(encoding="utf-8-sig"))
        end = max(float(w.get("end") or 0) for w in (d.get("words", []) if isinstance(d, dict) else d))
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    sec = [sum(float(x) * 60 ** k for k, x in enumerate(reversed(p.split(":")))) if re.fullmatch(r"\d+(:\d\d)*(\.\d+)?", p) else None for p in places]
    end = end or max([s for s in sec if s is not None], default=0)
    letters = sorted({p[0] for p in places if re.fullmatch(r"[a-z]\d+\w*", p)})                     # no plan yet: the parts of the film are its letters
    out = []
    for p, s in zip(places, sec):
        if s is not None:
            out.append(0 if s < end / 2 else 2)
        elif re.fullmatch(r"[a-z]{1,2}\d+\w*", p):
            n = next((k for k, i in enumerate(ids) if i == p or p.startswith(i)), None)
            out.append((0 if n < len(ids) / 2 else 2) if n is not None else 1 if ids or len(letters) < 2 else 0 if letters.index(p[0]) < len(letters) / 2 else 2)
        else:
            out.append(1)
    return out


LICENCE = "standard YouTube licence (the lookup does not tell another): your decision"


def seen_size(f):
    """("1920x1080", what speaks against it), said before anybody cuts from the file"""
    try:
        w, h = probe(f)[:2]
    except ValueError as e:
        return "?", f" UNREADABLE ({str(e)[:80]})"
    p = max(min(w, h), round(max(w, h) * 9 / 16))
    return f"{w}x{h}", (" VERTICAL" if h > w else "") + (f" ONLY {p}p: soft on the whole screen" if p < 720 else "")


def fetch(a):
    t0 = time.time()
    if a.repair:
        os.environ["VSR_REPAIR"] = "1"
    rows = [[c.strip() for c in l.split("|")] + [""] for f in a.what for l in (Path(f).read_text(encoding="utf-8").splitlines() if Path(f).is_file() else [f])]
    rows = [(r[0].partition("@")[0], r[0].partition("@")[2] or (r[1] if re.fullmatch(r"@?([a-z]{1,2}\d+\w*|\d+(:\d\d)+)", r[1]) else "").lstrip("@")) for r in rows if re.match(r"[\w-]{11}([:@]|$)", r[0])]
    rows = [r for _, r in sorted(zip(half_of([p for _, p in rows]), rows), key=lambda x: x[0])]          # the sort keeps the order of the list inside each half
    W = list(dict.fromkeys(w for w, _ in rows))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    import algrow_api
    part = lambda w: tuple(map(float, w[12:].split("-"))) if len(w) > 12 else (None, None)  # noqa: E731
    new = []
    for w in W:                                                      # what lies anywhere in clips/ is never asked for again, nor a stretch inside it
        have = next((h for d in dict.fromkeys((out, Path("clips"))) if d.is_dir() and (h := algrow_api.on_disk(d, w[:11], *part(w)))), None)
        if have:
            say(f"  {w} is there: {have.as_posix()}")
        else:
            new.append(w)
    W = new
    api = key_api()
    if not W:
        return say(f"nothing to fetch: {time.time() - t0:.0f} s" + (f", {api.says()}" if api else ""))
    if not api:
        return subprocess.call([sys.executable, str(HERE / "source.py"), "yt", "--whole", *[f"https://youtu.be/{i[:11]}" for i in W], "--out", str(out)], stdin=subprocess.DEVNULL, **HIDDEN)
    left = api.left()
    if not a.repair and len(W) > a.most:                              # a film of 10 minutes had 103 videos and used 66, and none left for the last holes
        say(f"  {len(W)} asked for, {a.most} now. WAITING, the second half of the film and the least certain (say the place of each: ID@a05 or ID@2:15; inside a half the surest first): {' '.join(W[a.most:])}\n  cut from these first; then ask for what is really missing (--most N takes more at once)")
        W = W[:a.most]
    rest, W = W[left:], W[:left]
    if rest:
        say(f"  {api.says()}: {len(W)} of {len(W) + len(rest)} now" + (f", the others as they get free, all at {algrow_api.clock(api.free_at(len(rest) + len(W)))} at the earliest: {' '.join(rest)}" if a.wait else ""))
    found = {c[0]: c for f in (Path("mat/videos.md"),) if f.is_file() for l in f.read_text(encoding="utf-8").splitlines() if len(c := [x.strip() for x in l.split("|")]) > 5}
    length, place = {v: c[2] for v, c in found.items()}, dict(reversed(rows))
    long_ = [w for w in W if ":" not in w and re.fullmatch(r"[\d:]+", length.get(w, "")) and sum(int(x) * 60 ** k for k, x in enumerate(reversed(length[w].split(":")))) > 180]
    if long_:
        say(f"  whole films over 3 minutes: {' '.join(long_[:12])}. When you know the seconds, ask for ID:from-to: the same one download, there much sooner")

    def one(w):
        v, r = w[:11], w[12:]
        s, e = part(w)
        f, t = out / (f"{v}__{int(s)}.mp4" if r else f"{v}.mp4"), time.time()
        for k in range(3):
            try:
                d = api.media("/api/download-video", {"video_url": "https://www.youtube.com/watch?v=" + v, "quality": a.quality, **({"start": int(s), "end": e} if r else {})}, 200)
                api.save(d["download_url"], f)
                break
            except Exception as x:  # noqa: BLE001
                why = str(x)[:110]
                if isinstance(x, algrow_api.Stop) and not api.dead:         # another job of the account was quicker
                    return f"{w} NOT FETCHED: {why}", ""
                if k == 2 or api.dead:
                    return f"{w} FAILED: {why}", None
        size, bad = seen_size(f)
        c = found.get(v) or [v, "", "", "", "", "", ""]
        row = f"{f.name} | {place.get(w, '')} | {size}{bad} | {c[-2]} | {c[1].replace('RETOLD? ', '')} | {LICENCE} | "
        return f"{f.name} {size}{bad} | {f.stat().st_size / 1e6:.0f} MB, {time.time() - t:.0f} s", row
    failed = []
    while W or rest and a.wait and not api.dead and time.time() < t0 + 5400:
        with ThreadPoolExecutor(min(40, len(W) or 1)) as p:
            for r in as_completed([p.submit(one, w) for w in W]):    # in the order in which they are there: nobody waits for the slowest
                told, row = r.result()
                say("  " + told)
                if not row:
                    (failed if row is None else rest).append(told.split(" ")[0])
                    continue
                note("footage.md", [row], "# the downloads of the film: file | for which place | size | title | channel | licence | what is really seen (write it here when you have looked)")
        W = []
        if rest and a.wait and not api.dead:
            time.sleep(min(60, max(1, api.free_at() - time.time() + 1)))      # another job may take them first: asked again every minute
            k = api.left()
            W, rest = rest[:k], rest[k:]
    say(f"{len(list(out.glob('*.mp4')))} files in {out}: {time.time() - t0:.0f} s, {api.says()}\nlisted in mat/footage.md, all as {LICENCE}")
    if rest:
        n, now = len(rest), min(len(rest), max(0, api.hour - api.used()))
        say(f"NOT FETCHED, and nothing brings them by itself: {' '.join(rest)}\n  "
            + (api.why if api.dead else f"The hour of the account is used up: the next one is free at {algrow_api.clock(api.free_at())}, all {n} at {algrow_api.clock(api.free_at(n))}. "
               "The same call with --wait, in the background, fetches them as they get free" + (f"; --wish takes {now} of them now" if now and not a.repair else ""))
            + "\n  Without the account: source.py yt --whole https://youtu.be/ID ... --out clips/raw (the user's proxies, or their own connection if they allowed it). Meanwhile the pages, photos and archives")
    if failed:
        say(f"FAILED: {' '.join(failed)}: the same call once more, or another video")
    return 3 if rest or failed else 0


# ------------------------------------------------------------------------------------------------ photos
PHOTOS_HEAD = "# photos: file | size | what is seen | page | author | licence | line"


def commons_file(u):
    """"File:X.jpg" for any address of a picture on Commons (its page, the original, a thumbnail), else \"\""""
    u = urllib.parse.unquote(u.split("#")[0].split("?")[0])
    m = re.search(r"//upload\.wikimedia\.org/wikipedia/commons/(?:thumb/)?\w/\w\w/([^/]+)", u) or re.search(r"//[\w.-]*wiki[mp]edia\.org/wiki/(?:File|Image|Datei|Fichier|Archivo|Special:FilePath)[:/](.+)$", u)
    return "File:" + m[1].replace("_", " ") if m else ""


def commons_px(c, px):
    """a Commons picture at most px wide, in a width the site keeps ready; the original when that is not larger (it also makes thumbnails larger than the original)"""
    u, w = c["url"].split("?")[0], max(x for x in (330, 500, 960, 1280, 1920, 3840) if x <= px)
    a, _, b = u.partition("/wikipedia/commons/")
    return u if not b or b.startswith("thumb/") or (c.get("w") or 0) <= w else f"{a}/wikipedia/commons/thumb/{b}/{w}px-{b.rsplit('/', 1)[-1]}"


def pictures(urls, each=90, whole=300):
    """the files of these pictures, in their order. Those of Commons one after the other (it answers 429 to more), each with its own time; the others side by side"""
    slow = [k for k, u in enumerate(urls) if "wikimedia.org" in u]
    rest = [k for k in range(len(urls)) if k not in set(slow)]
    get = lambda K, jobs: ask([{"kind": "fetch", "url": urls[k], "max_mb": 60} for k in K], jobs, each, max(each, whole)) if K else []  # noqa: E731
    with ThreadPoolExecutor(2) as p:
        a, b = p.submit(get, slow, 1), p.submit(get, rest, 8)
        got = dict(zip(slow + rest, a.result() + b.result()))
    return [got[k] for k in range(len(urls))]


def candidate(c):
    """one picture of a search, as the sheet and --take need it; w and h are those of the original"""
    u, thumb = c["url"], (c.get("thumb") or "").split("?")[0]
    if (kind := re.search(r"(?i)\.(svg|tiff?)(\?|$)", u)) and thumb:      # only their rendered picture can be used
        u, thumb = thumb, re.sub(r"\d+px-", "330px-", thumb)
    return {"title": norm(re.sub("<[^>]+>", "", str(c.get("title") or c.get("description") or ""))), "page": c.get("page") or u, "url": u, "thumb": thumb if thumb and (kind or "wikimedia.org" not in u) else commons_px(c, 500),
            "licence": str(c.get("license") or c.get("licence") or ""), "author": norm(re.sub("<[^>]+>", "", str(c.get("author") or ""))), "w": c.get("w"), "h": c.get("h"), "drawn": bool(kind and kind[1].lower() == "svg")}


def refusal(err):
    """which place said no and when to ask it again, out of the queue's words"""
    L = {}
    for p in re.split(r";\s+", err):
        site = re.search(r"site:([\w.-]+)|https?://([^/\s]+)", p)
        name = next((n for n, k in (("Openverse", "openverse"), ("Commons", "commons|wikimedia"), ("Flickr", "flickr")) if re.search(k, p, re.I)), site and (site[1] or site[2]) or "the site")
        secs = max((int(x) for x in re.findall(r"(\d+) s more", p)), default=0)
        if secs or re.search(r"(?i)429|503|too busy|throttled|deadline", p):
            secs = max(secs, 300)                                         # no time given: not at once
            L[name] = max(L.get(name, (0, "")), (secs, f"{name} refuses now, again from {time.strftime('%H:%M', time.localtime(time.time() + secs))}" + (f" (in {secs / 3600:.0f} h)" if secs > 5400 else "")))
        elif p.strip():
            L.setdefault(name, (0, f"{name}: ".replace("the site: ", "") + ("nothing with all these words" if "every word" in p else p.strip()[:90])))
    return ", ".join(v[1] for v in L.values())


NO_NOUN = set("the and in on at of to by an with for from new old big small real front back close view inside outside red blue green white black empty full one two man woman people photo picture".split())


def sift(W, F):
    """Flickr answers words it does not find with chance finds, and with packs of paper textures that carry every tag there is. Its pictures with a word of the wish in their title come first,
    the others go as soon as four have one; a picture that answers three different wishes answers none. F = the finds of each wish in W, the same shape comes back"""
    many = {}
    for w, C in zip(W, F):
        for u in {c["url"] for c in C} if isinstance(w[1], str) else ():
            many.setdefault(u, set()).add(w[0])
    out = []
    for w, C in zip(W, F):
        if not isinstance(w[1], str) or w[1].startswith("http"):
            out.append(C)
            continue
        words = {re.sub(r"s$", "", q) for q in re.findall(r"[a-z0-9]{2,}", w[1].lower())} - NO_NOUN
        hits = lambda c: len({q for q in words if re.search(rf"(?<![a-z]){re.escape(q)}", str(c["title"]).lower())}) if "staticflickr.com" in c["url"] else 9
        C = [dict(c, far=not hits(c)) for c in C if len(many[c["url"]]) < 3]
        C.sort(key=hits, reverse=True)                        # stable: what is no Flickr picture keeps its place in front
        out.append([c for c in C if not c["far"]] if sum(not c["far"] for c in C) >= 4 else C)
    return out


def other_picture(A, name, c):
    """ph_NAME is there and came from another address: a scene may use it, it is never replaced without a word"""
    f = next((q for q in (A / f"ph_{name}.jpg", A / f"ph_{name}.png") if q.exists()), None)
    line = next((l for l in Path("mat/photos.md").read_text(encoding="utf-8", errors="replace").splitlines() if l.lstrip("| ").startswith(f"{f.name} |")), "") if f and Path("mat/photos.md").exists() else ""
    return bool(line and (str(c["page"]) not in line or str(c["title"])[:110].strip() not in line))


def photos(a):
    from PIL import Image, ImageDraw
    Image.MAX_IMAGE_PIXELS = None
    t0, box = time.time(), Path("photos")
    box.mkdir(exist_ok=True)
    known = json.loads((box / "found.json").read_text(encoding="utf-8")) if (box / "found.json").exists() else {}
    if a.take:
        A, rows, cut = Path("project/assets"), [], []
        A.mkdir(parents=True, exist_ok=True)
        picks = [re.match(r"(\w+)=([A-Z])(\+?)$", x) for x in a.take.split()]
        if None in picks:
            sys.exit('--take "name=B other=C+" (a letter of the sheet; + = also cut out)')
        if none := [m[0] for m in picks if ord(m[2]) - 65 >= len(known.get(m[1]) or [])]:
            sys.exit(f"not on a sheet: {', '.join(none)} (there are: {', '.join(known) or 'none yet'})")
        L = [(m, known[m[1]][ord(m[2]) - 65]) for m in picks]
        got = pictures([commons_px(c, 3840) for _, c in L], 100, 100 * len(L))
        for k, (_, c) in enumerate(L):                                    # the large thumbnail did not come: the next smaller one
            if not got[k].get("ok") and "wikimedia.org" in c["url"]:
                got[k] = pictures([commons_px(c, 1920)], 100)[0]
        for (m, c), r in zip(L, got):
            n = m[1] if len([1 for x in L if x[0][1] == m[1]]) == 1 and not other_picture(A, m[1], c) else f"{m[1]}_{m[2].lower()}"
            if n != m[1] and other_picture(A, m[1], c):
                say(f"  ph_{m[1]} is another picture of this sheet and stays: this one is ph_{n}")
            try:
                im = Image.open(r["result"]["path"])
                im.load()
            except Exception:  # noqa: BLE001
                say(f"  {n}: {str(r.get('error') or 'not a picture')[:90]}")
                continue
            alpha = im.mode in ("RGBA", "LA", "P") and "transparency" in im.info or im.mode in ("RGBA", "LA")
            im = im.convert("RGBA" if alpha else "RGB")
            W, H = (c.get("w") or im.width, c.get("h") or im.height) if not c.get("drawn") else im.size
            im.thumbnail((min(2400, W), min(2400, H)), Image.LANCZOS)     # never larger than the original
            f = A / f"ph_{n}.{'png' if alpha else 'jpg'}"
            im.save(f, **({} if alpha else {"quality": 93}))
            rows.append(f"{f.name} | {im.width}x{im.height}{'' if max(W, H) <= 2400 else f' of {W}x{H}'} | {c['title'][:110]} | {c['page']} | {c.get('author', '')[:80]} | {c['licence']} | {c.get('for', '')}")
            if m[3]:
                cut.append(f"{f.resolve().as_posix()} > cut_{n}")
        if cut:
            with open(box / "cutouts.txt", "a", encoding="utf-8") as o:
                o.write("\n".join(cut) + "\n")
        say("\n".join(rows))
        say(f"{len(rows)} of {len(L)} pictures -> {note('photos.md', rows, PHOTOS_HEAD)}, {len(cut)} lines for the cut-outs: {time.time() - t0:.0f} s")
        return int(len(rows) < len(L))
    W = [[c.strip() for c in l.split("|")] + ["", ""] for f in a.what for l in Path(f).read_text(encoding="utf-8").splitlines() if "|" in l and not l.startswith("#")]
    if odd := [l.strip() for f in a.what for l in Path(f).read_text(encoding="utf-8").splitlines() if l.strip() and "|" not in l and not l.startswith("#")]:
        say(f"NOT READ, {len(odd)} line(s) that are no wish: {' / '.join(odd[:3])[:200]}. A wish is `name | words to search for, or an address | the sentence it is for`")
    meta = json.loads(Path("mat/pages.json").read_text(encoding="utf-8")) if Path("mat/pages.json").exists() else {}
    pics = list({u.split("?")[0]: {"title": norm(t), "page": m["url"], "url": u, "thumb": u, "licence": "press", "w": 0, "h": 0}
                 for m in meta.values() for u, t in m.get("pics") or [] if not BAD.search(u) and not Q.made_by_ai(u, t)}.values())
    W += [[f"pages{k // 21 + 1}", k, "a picture of the page"] for k in range(0, min(len(pics), 84), 21)]

    why, on_commons = {}, {w[1]: t for w in W if isinstance(w[1], str) and w[1].startswith("http") and (t := commons_file(w[1]))}
    if on_commons:                                                        # their pages and thumbnails: the file itself, with its true size, author and licence
        r = ask([{"kind": "info", "titles": sorted(set(on_commons.values())), "width": 2560}], 1, 150)[0]
        there = {norm(k).lower(): v for k, v in (r.get("result") or {}).items() if not v.get("missing")}
        on_commons = {u: there.get(norm(t).lower()) or str(r.get("error") or "Commons has no such file")[:160] for u, t in on_commons.items() if norm(t).lower() in there or "wikimedia.org" in u}

    def find(w):
        if isinstance(w[1], int):
            return pics[w[1]:w[1] + 21]
        c = on_commons.get(w[1])
        if isinstance(c, dict):
            return [candidate(c)]
        if c:
            why[w[0]] = c
            return []
        if w[1].startswith("http"):
            if re.search(r"(?i)\.(jpe?g|png|webp)($|\?)", w[1]) and "/wiki/" not in w[1]:
                return [{"title": w[0], "page": w[1], "url": w[1], "thumb": w[1], "licence": "see page", "w": 0, "h": 0}]
            r = ask([{"kind": "fetch", "url": w[1], "max_mb": 12}])[0]      # a page: its own large pictures
            if not r.get("ok"):
                why[w[0]] = str(r.get("error"))[:160]
                return []
            return [{"title": norm(t), "page": w[1], "url": u, "thumb": u, "licence": "see its page" if "flickr.com" in w[1] else "press", "w": 0, "h": 0} for u, t in read_page(Path(r["result"]["path"]).read_bytes().decode("utf-8", "replace"))[2]]
        out, end = [], time.time() + 40
        few = re.findall(r"[^\W_][\w'&-]*", w[1])
        few = [" ".join(few[-2:]), " ".join(few[:2])] if len(few) > 2 else []         # Flickr answers two words where five give nothing
        for p, q in [("commons", w[1]), ("openverse", w[1]), ("flickr", w[1]), *(("flickr", x) for x in few)]:
            if p == "flickr" and len(out) >= (7 if q == w[1] else 3):
                break
            while True:
                r = ask([{"kind": "search", "provider": p, "q": q, "n": 14}], 1, 40)[0]
                rest = re.findall(r"(\d+) s more", str(r.get("error") or "")) if not r.get("ok") else []
                if r.get("ok") or not rest or min(map(int, rest)) > 25 or time.time() + min(map(int, rest)) > end:
                    break
                time.sleep(min(map(int, rest)) + 1)                       # Commons is busy for some seconds: the same question once more
            if not r.get("ok"):
                why[w[0]] = (why[w[0]] + "; " if w[0] in why else "") + str(r.get("error"))
            for c in (r.get("result") or {}).get("results") or []:
                u = c.get("url") or ""
                if u and not BAD.search(u + str(c.get("page"))) and not Q.made_by_ai(u, c.get("page"), c.get("title"), c.get("description")) and max(c.get("w") or 9999, c.get("h") or 0) >= 900 and not any(o["url"] == u for o in out) and not re.search(r"(?i)\.(webm|ogv|pdf|tiff?)(\?|$)", u):
                    out.append(candidate(c))
        return out[:14]
    with ThreadPoolExecutor(3) as p:
        F = sift(W, list(p.map(find, W)))
    flat = [(w, C[k]) for k in range(21) for w, C in zip(W, F) if k < len(C)]      # the first of every wish, then the second ...: when the time ends, each has its best ones
    got = pictures([c["thumb"] for _, c in flat])
    keep, cw, ch, cols = {}, 240, 200, 7
    for (w, c), r in zip(flat, got):
        try:
            im = Image.open(r["result"]["path"])
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, "#777")
            bg.alpha_composite(im)
            c = dict(c, w=c["w"] or im.width, h=c["h"] or im.height, **{"for": w[2]})
            if max(c["w"], c["h"]) >= 700:
                keep.setdefault(w[0], []).append((c, bg.convert("RGB")))
            else:
                why.setdefault(w[0], f"the original is only {c['w']}x{c['h']}")
        except Exception:  # noqa: BLE001
            why.setdefault(w[0], str(r.get("error") or "not a picture")[:160])
    for n, L in keep.items():
        S = Image.new("RGB", (cw * cols, (ch + 6) * -(-len(L) // cols)), "#222")
        d = ImageDraw.Draw(S)
        for i, (c, im) in enumerate(L[:26]):
            im.thumbnail((cw - 6, ch - 20))
            x, y = i % cols * cw, i // cols * (ch + 6)
            S.paste(im, (x + 3, y + 18))
            d.text((x + 4, y + 4), f"{chr(65 + i)} {c['w']}x{c['h']} {c['licence'][:9]} {c['title'].replace('File:', '')[:22]}", fill="#ffe27a")
        Path("look").mkdir(exist_ok=True)
        S.save(f"look/photos_{n}.jpg", quality=84)
        known[n] = [c for c, _ in L[:26]]
        f = sum("staticflickr.com" in c["url"] for c, _ in L[:26])
        far = f and f == len(L[:26]) and all(c.get("far") for c, _ in L[:26])
        say(f"  look/photos_{n}.jpg: {len(L)} pictures" + (f", {f} of them from Flickr: 1024 px at most" if f else "") + (". NO TITLE HOLDS A WORD OF THE WISH: chance finds, ask with other words" if far else ""))
    empty = {w[0]: w[1] for w in W if w[0] not in keep and isinstance(w[1], str)}
    for n, q in empty.items():
        say(f"  EMPTY {n}: {refusal(why.get(n, '')) or 'nothing usable was found'}. Else: " + ("words instead of the address (then Flickr is asked too)" if q.startswith("http") else "another wording with fewer words, the address of the maker's own page")
            + ", or a frame of the footage: material.py still CLIP@SECONDS")
    (box / "found.json").write_text(json.dumps(known, indent=1, ensure_ascii=False), encoding="utf-8")
    late = sum("deadline" in str(r.get("error")) for r in got)
    say(f"{len(keep)} of {len({w[0] for w in W})} wishes have a sheet: {time.time() - t0:.0f} s" + (f"; {late} pictures were not reached in time, the same command goes on with them" if late else "")
        + ". Then: material.py photos --take \"name=B other=C+\" (+ = cut out as well)")
    if empty:
        say(f"NOT DONE: {len(empty)} wishes are empty ({', '.join(empty)}), each has its line above")
    return int(bool(empty))


# ------------------------------------------------------------------------------------------------ a still, a thing seen from the front
def still(a):
    """the sharpest frame round a second, of the same shot"""
    import cv2
    import numpy as np
    from PIL import Image
    for x in a.what:
        f, _, t = x.rpartition("@")
        t = sum(float(v) * 60 ** k for k, v in enumerate(reversed(t.split(":")))) if re.fullmatch(r"[\d:.]+", t) else None
        if t is None or not Path(f).is_file():
            sys.exit(f"{x}: CLIP@SECONDS, with a clip that is there")
        cap, near, got = cv2.VideoCapture(str(f)), None, []
        for start in (max(0, t - .5), 0):                                 # a file that cannot jump is read from its start
            cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
            while True:
                (ok, im), at = cap.read(), cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
                if not ok or at > t + .5:
                    break
                if at >= t - .5:
                    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
                    small = cv2.resize(g, (48, 27), interpolation=cv2.INTER_AREA).astype(float)
                    got.append((cv2.Laplacian(g, cv2.CV_64F).var(), at, small, cv2.imencode(".png", im, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1]))
            if got:
                break
        cap.release()
        if not got:
            sys.exit(f"{f} has no frame at {t:g} s")
        near = min(got, key=lambda q: abs(q[1] - t))[2]
        same = [q for q in got if np.abs(q[2] - near).mean() < 22]        # not the shot before or after a cut
        sharp, at, _, png = max(same, key=lambda q: q[0])
        out = Path("photos") / f"{Path(f).stem}_{t:g}.png"
        out.parent.mkdir(exist_ok=True)
        out.write_bytes(png.tobytes())
        v = re.fullmatch(r"([\w-]{11})(?:__(\d+))?", Path(f).stem)
        src = f"https://www.youtube.com/watch?v={v[1]} at {int(v[2] or 0) + at:.1f} s | | see its page" if v else f"{Path(f).as_posix()} at {at:.2f} s"
        with Image.open(out) as im:
            size = f"{im.width}x{im.height}"
        note("photos.md", [f"{out.name} | {size} | a frame of the footage | {src}"], PHOTOS_HEAD)
        say(f"{out.as_posix()} | {size}, the frame at {at:.2f} s, the sharpest of {len(same)} | {src.split(' |')[0]}")


def straight(a):
    """the four corners of a flat thing -> upright and from the front"""
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    P = np.float32([[float(v) for v in x.split(",")] for x in re.split(r"[\s;]+", a.corners.strip())]) if re.fullmatch(r"\s*(-?[\d.]+,-?[\d.]+[\s;]*){4}", a.corners) else None
    if P is None or len(a.size) not in (0, 2):
        sys.exit('straight PICTURE "x,y x,y x,y x,y" [W H]: the four corners of the sign, the screen or the page, in pixels of the picture')
    im = ImageOps.exif_transpose(Image.open(a.picture))
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    c = P.mean(0)
    P = P[np.argsort(np.arctan2(*(P - c).T[::-1]))]                       # round the middle, clockwise, whatever the order they were given in
    P = np.roll(P, -int(P.sum(1).argmin()), 0)
    if not cv2.isContourConvex(P):
        sys.exit("these four corners do not make a surface: one lies inside the others")
    if (P < -1).any() or (P > np.float32(im.size) + 1).any():
        sys.exit(f"a corner lies outside the picture ({im.width}x{im.height}): what the photo does not show is not made up. Take corners inside it, or another photo")
    d = lambda i, k: float(np.hypot(*(P[i] - P[k])))  # noqa: E731
    own = max(d(0, 1), d(3, 2)), max(d(0, 3), d(1, 2))
    w, h = own if not a.size else a.size
    all_ = min(own[0] / w, own[1] / h)                                    # as large as the photo holds it; a smaller size asked for is made from that
    k, (W, H) = min(1, all_), (max(2, round(w * all_)), max(2, round(h * all_)))
    w, h = max(2, round(w * k)), max(2, round(h * k))
    M = cv2.getPerspectiveTransform(P, np.float32([[0, 0], [W, 0], [W, H], [0, H]]))
    out = Path(a.picture).with_name(Path(a.picture).stem + "_straight" + (".jpg" if im.mode == "RGB" and Path(a.picture).suffix.lower() in (".jpg", ".jpeg") else ".png"))
    Image.fromarray(cv2.warpPerspective(np.asarray(im), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)).resize((w, h), Image.LANCZOS).save(out, **({"quality": 95} if out.suffix == ".jpg" else {}))
    note("photos.md", [f"{out.name} <- {Path(a.picture).name} | {w}x{h} | straightened by its four corners"], PHOTOS_HEAD)
    say(f"{out.as_posix()} | {w}x{h}, from the front" + (f": the photo holds no more, asked for {a.size[0]:g}x{a.size[1]:g}" if a.size and k < .999 else "" if a.size else ", its proportions read from the edges (W H when you know them)"))


# ------------------------------------------------------------------------------------------------ posts
def posts_in(t, where, day):
    """the posts inside a page: embedded in an article (words, writer, day), or on a page of X that the archive kept (likes and pictures too)"""
    tidy = lambda x: html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br[^>]*>", "\n", re.sub(r'(?is)<img[^>]*class="[^"]*Emoji[^"]*"[^>]*alt="([^"]*)"[^>]*>', r"\1", re.sub(r'(?is)<a[^>]*u-hidden[^>]*>.*?</a>', "", x))))).strip()
    out = {}
    for q in re.findall(r'(?is)<blockquote[^>]*class="[^"]*twitter-(?:tweet|video)[^"]*".*?</blockquote>', t):
        m = re.search(r"(?:twitter|x)\.com/(\w+)/status(?:es)?/(\d{8,20})[^>]*>([^<]*)</a>\s*(?:</p>\s*)?</blockquote>", q)
        w = re.search(r"(?is)<p[^>]*>(.*?)</p>", q)
        if m and w:
            n = re.search(r"(?:&mdash;|—|&#8212;)\s*(.*?)\s*\(@", q)
            out[m[2]] = {"id": m[2], "name": tidy(n[1]) if n else m[1], "handle": m[1], "date": m[3].strip(), "text": re.sub(r"\s*(https?://t\.co/\S+|pic\.twitter\.com/\S+)", "", tidy(w[1])), "likes": None, "replies": None, "picture": ""}
    for q in re.split(r'(?=<div class="[^"]*\btweet\b[^"]*"[^>]*data-tweet-id=)|(?=<div[^>]+data-tweet-id="\d+"[^>]+class="[^"]*\btweet\b)', t)[1:]:
        g = lambda r: (re.search(r, q) or [None, None])[1]
        i, w = g(r'data-tweet-id="(\d+)"'), re.search(r'(?is)<p class="[^"]*tweet-text[^"]*"[^>]*>(.*?)</p>', q)
        if not i or not w:
            continue
        num = lambda k: (lambda m: int(m[1]) if m else None)(re.search(r'(?s)ProfileTweet-action--' + k + r'.{0,400}?data-tweet-stat-count="(\d+)"', q))
        when = g(r'data-time="(\d+)"')
        out[i] = {"id": i, "name": html.unescape(g(r'data-name="([^"]*)"') or ""), "handle": g(r'data-screen-name="([^"]*)"'), "verified": "Icon--verified" in q[:6000], "text": re.sub(r"\s*(https?://t\.co/\S+|pic\.twitter\.com/\S+)", "", tidy(w[1])),
                  "date": time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(when))) if when else None, "likes": num("favorite"), "retweets": num("retweet"), "replies": num("reply"), "picture": g(r'<img class="avatar[^>]*src="([^"]+)"') or ""}
    for i, p in out.items():
        p.update(kind="x", url=f"https://twitter.com/{p['handle']}/status/{i}", found_on=where, numbers_read=day)
    return out


def posts(a):
    from PIL import Image
    t0, P = time.time(), [x for x in a.what if x.startswith("http")]
    if a.pages and Path("mat/pages.json").exists():
        P += [m["url"] for m in json.loads(Path("mat/pages.json").read_text(encoding="utf-8")).values()]
    W = "http://web.archive.org/"
    look = [f"twitter.com/{x}" for x in a.account or []] + [f"twitter.com/{k}{urllib.parse.quote(x)}*" for x in a.about or [] for k in ("search?q=", "hashtag/", "search?q=%23")]
    got = ask([{"kind": "fetch", "url": W + "cdx/search/cdx?" + urllib.parse.urlencode({"url": u, "from": a.frm, "to": a.to, "fl": "original,timestamp", "filter": "statuscode:200", "collapse": "timestamp:8", "limit": 300}), "max_mb": 5} for u in look], 4, 70)
    for u, r in zip(look, got):
        L = [l.split() for l in Path(r["result"]["path"]).read_text(encoding="utf-8", errors="replace").splitlines() if " " in l] if r.get("ok") else []
        n = min(a.snaps, len(L))                                          # copies spread over the time asked for
        P += [f"{W}web/{L[round(k * (len(L) - 1) / max(1, n - 1))][1]}id_/{L[round(k * (len(L) - 1) / max(1, n - 1))][0]}" for k in range(n)]
        say(f"  {u}: {len(L)} days in the archive" + ("" if r.get("ok") else f" ({str(r.get('error'))[:80]})"))
    P = list(dict.fromkeys(P))
    found = {}
    for u, r in zip(P, ask([{"kind": "fetch", "url": u, "max_mb": 12} for u in P], 8, 110)):
        if r.get("ok"):
            m = re.search(r"/web/(\d{4})(\d\d)(\d\d)", u)
            for i, p in posts_in(Path(r["result"]["path"]).read_bytes().decode("utf-8", "replace"), u, "-".join(m.groups()) if m else time.strftime("%Y-%m-%d")).items():
                if i not in found or (p["likes"] or 0) > (found[i]["likes"] or 0):
                    found[i] = p
        else:
            say(f"  {u}: {str(r.get('error'))[:80]}")
    words = re.compile("|".join(re.escape(x) for x in a.about), re.I) if a.about else None
    keep = [p for p in found.values() if p["text"] and (not words or words.search(p["text"] + " " + p["handle"]) or p["handle"].lower() in [x.lower() for x in a.account or []])]
    keep = sorted(keep, key=lambda p: -(p["likes"] or 0))[:a.n]
    A, f = Path("project/assets"), Path("mat/posts.json")
    A.mkdir(parents=True, exist_ok=True)
    f.parent.mkdir(exist_ok=True)
    who = {p["handle"]: p for p in keep if p["picture"]}
    pics = {h: re.sub(r"^https?://web\.archive\.org/web/\w+/", "", p["picture"]) for h, p in who.items()}
    for h, r in zip(pics, ask([{"kind": "fetch", "url": u, "max_mb": 3} for u in pics.values()], 6, 45)):
        try:
            Image.open(r["result"]["path"]).convert("RGB").resize((200, 200), Image.LANCZOS).save(A / f"av_{h}.png")
        except Exception:  # noqa: BLE001
            pass
    have = {p["id"]: p for p in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else [])}
    for p in keep:
        have[p["id"]] = {**p, "avatar": f"av_{p['handle']}.png" if (A / f"av_{p['handle']}.png").exists() else None}
    f.write_text(json.dumps(list(have.values()), indent=1, ensure_ascii=False), encoding="utf-8")
    note("posts.md", [f"{p['id']} | {p['name']} @{p['handle']} | {p['date']} | {p['likes']} likes, {p['replies']} replies | \"{norm(p['text'])}\" | {p['url']}" for p in keep], "# posts (all of it in mat/posts.json, pictures av_HANDLE.png): exact words, numbers as read on the day of the copy")
    for p in keep[:25]:
        say(f"{p['id']} | @{p['handle']} | {p['date']} | {p['likes']} likes | {norm(p['text'])[:130]}")
    say(f"{len(keep)} posts of {len(P)} pages -> mat/posts.json: {time.time() - t0:.0f} s")


# ------------------------------------------------------------------------------------------------ free clips of earlier films
def free(a):
    f = HOME / "free_clips.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"clips": [], "used": [], "licence": {}}
    if a.do == "build":
        have = {c["file"]: c for c in d["clips"]}
        for film in a.what:
            F, film_name = Path(film).resolve(), Path(film).resolve().parent.name
            for m in [F / "ASSETS.md", *F.glob("mat/*.md")]:
                for l in m.read_text(encoding="utf-8", errors="replace").splitlines() if m.exists() else []:
                    src = FREE.search(l)
                    if not src or Q.made_by_ai(l) or "/videos/" not in src[1] and "/free-stock-video/" not in src[1] and "archive.org" not in src[1]:
                        continue
                    if m.name == "ASSETS.md" and not any(u["source"] == src[1] and u["film"] == film_name for u in d["used"]):
                        d["used"].append({"source": src[1], "film": film_name, "channel": a.channel})      # in that film: not again for its channel
                    c = [x.strip() for x in l.strip("- ").split("|")]
                    for n in {n for n in re.findall(r"\b([\w-]+\.mp4)\b", l)} | {f"{n}.mp4" for n in re.findall(r"\b(clip_\w+|w\d_\w+|s\d+\w*_\w+)\b", l)}:
                        p = next((p for p in (F / "project/assets" / n, F / n) if p.is_file()), None)
                        if p and "_strip" not in n:
                            have[str(p)] = {"file": str(p), "source": src[1], "seen": max((x for x in c if "http" not in x and ".mp4" not in x), key=len, default="")[:160], "film": film_name}
        ask_for = sorted({c["source"] for c in have.values() if "mixkit.co" in c["source"]} - set(d.setdefault("licence", {})))
        for u, r in zip(ask_for, ask([{"kind": "fetch", "url": u, "max_mb": 5} for u in ask_for], 4, 110)):      # Mixkit has two licences: the page of each clip says which
            t = Path(r["result"]["path"]).read_text(encoding="utf-8", errors="replace") if r.get("ok") else ""
            d["licence"][u] = "restricted" if "Mixkit Restricted License" in t else "Mixkit Stock Video Free License" if "Free License" in t else "not read"
        lic = lambda u: d["licence"].get(u, "not read") if "mixkit.co" in u else "Coverr License" if "coverr.co" in u else "see its page"
        d["clips"] = [dict(c, licence=lic(c["source"])) for c in have.values() if not Q.made_by_ai(c["source"], c["seen"]) and Path(c["file"]).exists() and lic(c["source"]) not in ("restricted", "not read", "see its page")]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        return say(f"{len(d['clips'])} free clips of {len(set(c['film'] for c in d['clips']))} films -> {f}; left out: {sum(1 for x in d['licence'].values() if x != 'Mixkit Stock Video Free License')} with a restricted or unread licence")
    if a.do == "find":
        kw = key_words(" ".join(a.what))
        stem = lambda s: {w[:5] for w in key_words(s)}
        hit = sorted(((len(stem(" ".join(kw)) & stem(c["seen"] + " " + c["source"].replace("-", " "))), k, c) for k, c in enumerate(d["clips"])), key=lambda x: -x[0])
        for n, k, c in hit[:12]:
            if n:
                was = [u for u in d["used"] if u["source"] == c["source"] and u.get("channel") == a.channel]
                say(f"{k} | {'USED in ' + was[0]['film'] if was else 'free'} | {c['seen'][:90]} | {c['source']} | {c['licence']} | {c['file']}")
        return None
    k, name = int(a.what[0]), a.what[1]
    c = d["clips"][k]
    if any(u["source"] == c["source"] and u.get("channel") == a.channel for u in d["used"]):
        sys.exit("this clip is in a film of the same channel already: another one")
    import shutil
    to = Path("project/assets") / f"clip_{re.sub(r'^clip_', '', name)}.mp4"
    if to.exists():
        sys.exit(f"{to.name} is there already, another clip has that name: another name")
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(c["file"], to)
    d["used"].append({"source": c["source"], "film": Path.cwd().parent.name, "channel": a.channel})
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    note("clips_free.md", [f"{to.name} | | {c['seen']} | {c['source']} | {c['licence']}, from an earlier film"], "# free clips taken from earlier films: name | seconds | what is seen | source")
    say(f"{to} | {c['source']}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("pages"); x.add_argument("facts"); x.add_argument("--more", action="append"); x.add_argument("--again", action="append", help="take these captures once more: their names, or all"); x.add_argument("--cap", type=float, help="seconds for the photographs (default: by the number of pages, 240 to 420)"); x.set_defaults(go=pages)  # noqa: E702
    x = s.add_parser("crops"); x.add_argument("plan", nargs="?", default="build/plan.json"); x.add_argument("--only"); x.add_argument("--tall", type=float, default=.62, help="least height of a piece, in widths"); x.set_defaults(go=crops)  # noqa: E702
    x = s.add_parser("videos"); x.add_argument("what", nargs="+"); x.add_argument("--n", type=int, default=12); x.add_argument("--say", metavar="WORDS|WORDS", help="the seconds at which somebody says this, whole words (ink is not think). Costs ONE DOWNLOAD of the hour for each video (once: the captions are kept)"); x.set_defaults(go=videos)  # noqa: E702
    x = s.add_parser("fetch"); x.add_argument("what", nargs="+"); x.add_argument("--out", default="clips/raw"); x.add_argument("--quality", default="1080p"); x.add_argument("--most", type=int, default=45, help="so many in one call"); x.add_argument("--wish", "--repair", dest="repair", action="store_true", help="a wish of a writer or a repair: also from the 30 downloads of the hour that are kept for them"); x.add_argument("--wait", action="store_true", help="the hour is used up: wait and fetch the rest as downloads get free (in the background, 90 minutes at most)"); x.set_defaults(go=fetch)  # noqa: E702
    x = s.add_parser("photos"); x.add_argument("what", nargs="*"); x.add_argument("--take"); x.set_defaults(go=photos)  # noqa: E702
    x = s.add_parser("still"); x.add_argument("what", nargs="+", metavar="CLIP@SECONDS"); x.set_defaults(go=still)  # noqa: E702
    x = s.add_parser("straight"); x.add_argument("picture"); x.add_argument("corners", metavar='"x,y x,y x,y x,y"'); x.add_argument("size", nargs="*", type=float, metavar="W H"); x.set_defaults(go=straight)  # noqa: E702
    x = s.add_parser("posts"); x.add_argument("what", nargs="*"); x.add_argument("--pages", action="store_true", help="also every page of mat/pages.json"); x.add_argument("--n", type=int, default=60); x.add_argument("--account", action="append"); x.add_argument("--about", action="append"); x.add_argument("--from", dest="frm", default="2008"); x.add_argument("--to", default="2023"); x.add_argument("--snaps", type=int, default=6); x.set_defaults(go=posts)  # noqa: E702
    x = s.add_parser("free"); x.add_argument("do", choices=("build", "find", "take")); x.add_argument("what", nargs="+"); x.add_argument("--channel", default="", help="name of the channel: a clip is in one of its films only"); x.set_defaults(go=free)  # noqa: E702
    a = p.parse_args(with_dash(sys.argv[1:] if argv is None else argv))
    return a.go(a) or 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    if Q.priority:
        try:
            Q.priority.apply()
        except Exception:  # noqa: BLE001
            pass
    sys.exit(main())
