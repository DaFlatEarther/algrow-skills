#!/usr/bin/env python3
"""sounds.py - the recorded sound effects of a film: which ones it needs, where they are found, how they are cut. Run it from the film's folder.

    python sounds.py names                                 mat/sounds.md: every sound a cue can name now, `name | what is heard | seconds`. Brings the kit's sounds into audio/sfx (--style DIR: another kit)
    python sounds.py want "trap_snap | a mousetrap snaps | 0.4 | mouse trap / snap trap" ...     what the film needs besides (or a FILE with such lines); in mat/sounds.md at once, marked `coming`
    python sounds.py find [trap_snap ...]                  up to 4 recordings for each name (--n), one sheet for 6 names in look/: wave, spectrum, ID, title, seconds
    python sounds.py find --without commons openverse       a site that refuses this computer today is not asked
    python sounds.py find "trap_snap = door latch"         the same with other words; or with recordings somebody found: "trap_snap = 108524 https://freesound.org/people/.../sounds/..."
    python sounds.py make "trap_snap = 108524 1.02-1.42 lp 7000" "sign = R09-07 0.3-0.6 -4dB + SSE-0a1b2c 0.4-0.8 @0.2 fade .2" ...     cuts them into audio/sfx/NAME.wav

The film sounds of archive.org (IDs with G, R or SSE) begin with a voice or a beep that names them: `heard at` marks it as SLATE; take a later event and look at look/sounds_made.jpg.
Search words: two plain words of the thing and what it does; ` / ` between two ways to say it. The kit's sounds first: want only what the pictures of this film need besides.
make: after the ID the seconds of the recording, then for this recording `lp 6000` (less shrill), `hp 90` (no rumble), `-6dB`, `@0.2` (starts so much after the first); ` + ` lays another one over it.
  For the whole sound: `fade .15` its end, `in .3` a soft start (rooms, motors, wind), `: what is heard`. Without `in` the silence before the hit is cut off, so the cue's time is the hit.
  All become 48 kHz stereo, peak -6 dB; a hit (up to 1.5 s) whose loudest tenth of a second lies above -20 dB comes down to it, and the line says by how much. A steady beep with the peak of a click is 10 to 20 dB louder.
  Written with it: the row in audio/SOUNDS.md, and title, author, page and licence in build/audio-sources.json, which the mix reads.
Only recordings under CC0 (free for everything, nobody has to be named), each licence read from its source; another licence, or none to be read, is refused. Nothing is made by code (rule R44).
Where: the USC and Sunset Editorial film sounds on archive.org (3600, their titles are on this computer after the first search), Wikimedia Commons, and Freesound through Openverse,
which allows 10 searches a day without an account and is asked only for what the others do not have. Freesound's own search page is closed to programs (its robots.txt), the pages of
single sounds are open: that is why an ID or an address found by hand works. All requests go one after the other through source_queue.py; a site that refuses is left alone."""
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))
import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import wave
import zlib
from pathlib import Path

import numpy as np

import ears
import frontdoor
import recorded_audio

SR = 48000
PEAK, HIT, TOP, LOW = 10 ** (-6 / 20), 1.5, -20.0, -28.0      # a hit: so many seconds at most; its loudest 0.1 s lies between LOW and TOP (dB), measured on 140 sounds of a finished film
STATE, SFX, FOUND, ROWS = Path("audio/sounds.json"), Path("audio/sfx"), Path("audio/found"), Path("build/audio-sources.json")
LIB = Path(__file__).resolve().parent.parent / "assets" / "sfx"
PLAIN = dict(whoosh="air, for a move of the camera or of a thing", hit="a soft low hit, for something heavy that lands", paper="paper moves", pen="one pen stroke on paper")      # sfx_vary.py puts a recording in their place
AUDIO = (".wav", ".mp3", ".flac", ".ogg", ".oga", ".m4a", ".aif", ".aiff")
HIDDEN = {"creationflags": 0x08000000} if os.name == "nt" else {}
CC0 = re.compile(r"creativecommons\.org/publicdomain/zero", re.I)
MADE = re.compile(r"(?i)synth|sfxr|\b8.?bit\b|chiptune|generated|\bsine\b|tone generator|electronic.fantas|_DESIGNED$|sci.?fi|\bai\b")      # sounds made by code or a machine: not for us
SPEECH = re.compile(r"(?i)^(ll-q|(en|de|fr|es|it|nl|pl|pt|sv|ru|cs|da|no|fi|eo|hu|tr|uk|zh|ja|ko|vi)(-[a-z]{2,4})?-)|pronunc|pronounc|spoken|wikipedia|anthem|sonata|symphony|\bsong\b|\bop\.")
USC = "USC Cinema / Sunset Editorial collection"
CATALOGUE = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode({"q": "collection:usc-sound-effect-archive", "fl[]": ["identifier", "licenseurl", "description"], "rows": 400, "output": "json"}, doseq=True)
say = lambda *a: print(*a, flush=True)
db = lambda v: 20 * math.log10(max(float(v), 1e-7))


class No(Exception):
    """a request, a recording or an order that cannot be used, in words for the reader"""


# ---------------------------------------------------------------- the list of the film
def load():
    s = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    return {"style": s.get("style"), **{k: s.get(k, {}) for k in ("want", "rec", "made", "secs")}}


def put(f, text):
    f.parent.mkdir(parents=True, exist_ok=True)
    t = f.with_name(f.name + ".part")
    t.write_text(text, encoding="utf-8")
    os.replace(t, f)


def save(s):
    put(STATE, json.dumps(s, indent=1, ensure_ascii=False))


def rows_of(f):
    return json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else []


def add_rows(new):
    """rows of build/audio-sources.json; the row of a file that was made again is replaced"""
    if new:
        have = {r["file"] for r in new}
        put(ROWS, json.dumps([r for r in rows_of(ROWS) if r.get("file") not in have] + new, indent=1, ensure_ascii=False))


def row(name, source, credit, licence, **more):
    f = SFX / name
    return dict(file=Path(os.path.relpath(f, ROWS.parent)).as_posix(), role="sfx", origin="library", source=source, credit=credit, license=licence, **more)


def length(f, kept):
    size = f.stat().st_size
    if kept.get(f.name, [0])[0] != size:
        try:
            with wave.open(str(f)) as w:
                n = w.getnframes() / w.getframerate()
        except (wave.Error, EOFError):
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, **HIDDEN)
            n = float(r.stdout.strip() or 0)
        kept[f.name] = [size, round(n, 2)]
    return kept[f.name][1]


def plain_title(credit):
    t = re.sub(r"(?i)\.(wav|mp3|flac|ogg|aiff?|m4a)\b", "", str(credit).split(" by ")[0])
    return re.sub(r"[\s_|]+", " ", t).strip()


def kit_sounds(style, s):
    """the kit's recordings into audio/sfx, each with its row; (what each is, what the kit has no row for)"""
    if not style or not style.is_dir():
        return {}, []
    event = {Path(f).stem: k for k, e in ((json.loads((style / "sfx_map.json").read_text(encoding="utf-8")) if (style / "sfx_map.json").exists() else {}).get("events") or {}).items()
             if isinstance(e, dict) for f in e.get("files") or []}
    got, new = {}, []
    for m in (style / "audio-sources.json", style / "audio" / "audio-sources.json", style / "audio" / "SOURCES.json", style / "sfx" / "audio-sources.json"):
        for r in rows_of(m):
            f = m.parent / str(r.get("file"))
            who = r.get("credit") or r.get("author")
            if r.get("role") == "music" or "music/" in f.as_posix() or f.stem in got or not (who and r.get("source") and r.get("license")) or not f.is_file():
                continue
            title = r.get("heard") or plain_title(who)
            got[f.stem] = f"{event[f.stem]}: {title}" if f.stem in event else title
            if f.stem in s["want"] or f.stem in s["made"]:                                # the film has its own of that name
                continue
            if not (SFX / f.name).exists():
                SFX.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, SFX / f.name)
            new.append(row(f.name, r["source"], who, r["license"]))
    add_rows(new)
    return got, sorted({f.stem for f in style.rglob("*") if f.suffix.lower() in AUDIO and f.parent.name == "sfx"} - set(got))


def names(style=None):
    s = load()
    if not style:
        st = json.loads(Path("RUN.json").read_text(encoding="utf-8")) if Path("RUN.json").exists() else {}
        style = s["style"] or (st.get("paths") or {}).get("style")
    else:
        s["style"] = str(style)
    kit, bare = kit_sounds(Path(style) if style else None, s)
    rows = rows_of(ROWS)
    there = [r for r in rows if r.get("role") != "sfx" or not str(r["file"]).startswith("../audio/sfx/") or (ROWS.parent / r["file"]).exists()]
    if len(there) < len(rows):                                                            # a sound that was thrown away: its row would stop the mix
        put(ROWS, json.dumps(there, indent=1, ensure_ascii=False))
    credit = {Path(r["file"]).stem: r.get("credit") for r in there if r.get("role") == "sfx"}
    ready = {Path(w["file"]).stem for w in rows_of(LIB / "index.json")}
    own, theirs, none = [], [], []
    for f in sorted(SFX.glob("*.*")) if SFX.is_dir() else []:
        n = f.stem
        if f.suffix.lower() not in AUDIO or n in ready:                                   # copied by sfx_vary.py: nobody calls them by name
            continue
        if n not in credit:
            none.append(n)
            continue
        heard = (s["made"].get(n) or s["want"].get(n) or {}).get("heard") or kit.get(n) or plain_title(credit[n])
        (theirs if n in kit and n not in s["made"] else own).append(f"{n} | {heard} | {length(f, s['secs']):.2f} s")
    done = {l.split(" | ")[0] for l in own}
    s["made"] = {n: m for n, m in s["made"].items() if n in done}
    coming = [f"{n} | {w['heard']} | {w['seconds']:g} s | coming" for n, w in s["want"].items() if n not in done]
    head = "# The sounds of this film: name | what is heard | seconds. Written by sounds.py. A cue takes the name; `coming` is being fetched under this name"
    put(Path("mat/sounds.md"), "\n".join([head, *own, *coming, *(["", "# of the kit"] if theirs else []), *theirs, "", "# a plain word: sfx_vary.py gives every cue its own recording",
                                          *(f"{k} | {v} | as long as the move" for k, v in PLAIN.items())]) + "\n")
    save(s)
    say(f"mat/sounds.md: {len(own)} of this film, {len(coming)} coming, {len(theirs)} of the kit, {len(PLAIN)} plain words" + ("" if style else ". No kit found: --style DIR"))
    for who, l in (("in audio/sfx", none), ("of the kit", bare)):
        if l:
            say(f"left out, no row with page, author and licence for them ({who}): {', '.join(l[:12])}{f' and {len(l) - 12} more' if len(l) > 12 else ''}")


def lines(args):
    """the orders of a call: words, or a file with one a line"""
    for a in args:
        f = Path(a) if len(a) < 200 and not re.search(r"[|=]", a) else None
        yield from (l for l in f.read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#")) if f and f.is_file() else [a]


def want(args):
    s, bad = load(), []
    for l in lines(args):
        p = [x.strip() for x in l.split("|")]
        n = p[0] if p else ""
        sec = re.search(r"\d*\.?\d+", p[2]) if len(p) > 2 else None
        if not re.fullmatch(r"[a-z][a-z0-9_]*", n) or len(p) < 3 or not p[1] or not sec:
            bad.append(f'{l.strip()[:80]!r}: write "name | what is heard | seconds | search words", the name in small letters, digits and _')
        elif n in PLAIN:
            bad.append(f"{n}: this word gets a recording by itself (sfx_vary.py). Another name, {n}_a")
        else:
            s["want"][n] = dict(heard=p[1], seconds=float(sec[0]), words=p[3] if len(p) > 3 and p[3] else n.replace("_", " "))
            if why := ears.cannot_be_heard(p[1]):
                say(f'look: {n}, "{p[1]}": {why}. Thing + what it does + on what finds a recording: "a cup is put on a table"')
    save(s)
    names()
    if bad:
        raise No("\n".join(bad))


# ---------------------------------------------------------------- where recordings are found
ASKED = [0]


def get(url, mb=15, wait=75):
    """one request through the queue of this computer: paced for each site, waits when a site says so, a file seen once is never asked for again"""
    import source_queue as Q
    r = Q.call({"kind": "fetch", "url": url, "max_mb": mb}, time.time() + wait)
    ASKED[0] += not r.get("cached") and " blocked " not in str(r.get("error"))
    if not r.get("ok"):
        raise No(str(r.get("error"))[:140])
    return Path(r["result"]["path"])


def answer(url):
    try:
        return json.loads(get(url).read_text(encoding="utf-8"))
    except ValueError:
        raise No(f"{urllib.parse.urlparse(url).hostname} gave no answer that can be read") from None


letters = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
stem = lambda w: re.sub(r"([bdgmnprt])\1$", r"\1", re.sub(r"(?:ing|ed|es|s|e)$", "", w)) if len(w) > 4 else w      # snapping, snapped, snaps: snap


def ways(words):
    return [w for w in (re.findall(r"[a-z0-9]{2,}", p.lower()) for p in words.split("/")) if w] or [["?"]]


def share(words, title):
    """how much of the search words a title has, best of the ways to say it: 1 = all of them"""
    T = re.findall(r"[a-z0-9]{2,}", title.lower())
    same = lambda a, b: stem(a) == stem(b) or (min(len(a), len(b)) > 4 and (a.startswith(b) or b.startswith(a)))
    return max(1.0 if "".join(w) in T else sum(any(same(a, b) for b in T) for a in w) / len(w) for w in ways(words))


def catalogue():
    """every sound of the USC archive, out of the descriptions of its 180 boxes: one request, once"""
    out = []
    for d in answer(CATALOGUE)["response"]["docs"]:
        box, text = d["identifier"], d.get("description") or ""
        text = re.sub(r"\s+", " ", " ".join(text) if isinstance(text, list) else text).split("Collection:", 1)
        if len(text) < 2 or MADE.search(box) or box.endswith("_Music") or not CC0.search(str(d.get("licenseurl"))):
            continue
        for c, t in re.findall(r"\b([RG]\d\d-\d+\w?)-(.*?)(?=\s[RG]\d\d-\d+\w?-|$)", text[1]):
            if not re.search(r"\.\w{3,4}$|_spectrogram", t):
                out.append(dict(id=c, box=box, raw=f"{c}-{t}", title=t.strip()))
        for t in re.findall(r"\s*(.+?_CH?S_USC)", text[1]) if box.startswith("SSE") else []:
            out.append(dict(id=f"SSE-{zlib.crc32(letters(t).encode()):08x}"[:10], box=box, raw=t, title=re.sub(r"^.*?/[^_]*_|_CH?S_USC$", "", t)))
    return [q for q in out if not MADE.search(q["title"])]


def box_file(q):
    """the small copy, the seconds and the licence of a sound of the archive, from the list of its box (one request a box)"""
    m = answer(f"https://archive.org/metadata/{q['box']}")
    lic = str((m.get("metadata") or {}).get("licenseurl"))
    f = next((f for f in m.get("files") or [] if f["name"].lower().endswith(".mp3") and letters(f["name"][:-4]) == letters(q["raw"])), None)
    if not f:
        raise No(f"{q['id']}: its box {q['box']} has no such file")
    sec = 0.0
    for p in str(f.get("length") or 0).split(":"):
        sec = sec * 60 + float(p)
    at = f"{q['box']}/{urllib.parse.quote(f['name'])}"
    return dict(id=q["id"], title=q["title"], author=USC, page=f"https://archive.org/details/{at}", licence="CC0 1.0" if CC0.search(lic) else lic, url=f"https://archive.org/download/{at}", seconds=sec, seen=True)


def archive(words, part=False):
    """the titles that hold all the words; part: the nearest ones that hold half of them, when no site has better"""
    C = sorted(((share(words, q["title"]), q) for q in catalogue()), key=lambda c: -c[0])
    C, out, boxes = [q for a, q in C if .5 <= a < 1][:2] if part else [q for a, q in C if a == 1][:8], [], set()
    for q in C:
        if q["box"] in boxes or len(boxes) < 3:
            boxes.add(q["box"])
            out.append(box_file(q))
    return out


def nearest(words):
    return archive(words, True)


def commons(words):
    out = []
    for w in ways(words)[:2]:
        d = answer("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20, "gsrsearch": "filetype:audio haslicense:unrestricted " + " ".join(w),
            "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist"}))
        for p in sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
            i = (p.get("imageinfo") or [{}])[0]
            x = {k: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(v.get("value"))))).strip() for k, v in (i.get("extmetadata") or {}).items()}
            t = plain_title(p["title"].split(":", 1)[-1])
            if SPEECH.search(t) or not CC0.search(x.get("LicenseUrl", "")) or (i.get("size") or 0) > 12e6:
                continue
            out.append(dict(id=f"C{p['pageid']}", title=t, author=x.get("Artist") or "", page=i.get("descriptionurl"), licence="CC0 1.0", url=i["url"].split("?")[0], seconds=float(i.get("duration") or 0), seen=True))
    return out


def openverse(words):
    """Freesound's CC0 recordings; the sound's own page is read before it is cut"""
    d = answer("https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode({"q": " ".join(ways(words)[0]), "license": "cc0", "source": "freesound", "page_size": 20}))
    return [dict(id=m[1], title=r.get("title") or "", author=r.get("creator") or "", page=r["foreign_landing_url"], licence="CC0 1.0", url=r["url"], seconds=(r.get("duration") or 0) / 1000, seen=False)
            for r in d.get("results") or [] if r.get("license") == "cc0" and (m := re.search(r"/sounds/(\d+)", r.get("foreign_landing_url") or ""))]


def freesound(i):
    """one sound from its own page: title, author, licence, the public preview"""
    h = get(f"https://freesound.org/s/{i}/", 3).read_text(encoding="utf-8", errors="replace")
    m = re.search(rf'data-sound-id="{i}".*?>', h, re.S)
    of = lambda k: html.unescape((re.search(rf'data-{k}="([^"]*)"', m[0]) or ["", ""])[1]) if m else ""
    who = of("username") or html.unescape((re.search(r'property="og:audio:artist" content="([^"]*)"', h) or ["", ""])[1])
    url = of("mp3").replace("-lq.mp3", "-hq.mp3")
    if not (of("title") and who and url):
        raise No(f"{i}: its page on Freesound cannot be read")
    lic = sorted(set(re.findall(r"creativecommons\.org/((?:licenses/[\w-]+|publicdomain/zero)/\d\.\d)", h)))
    return dict(id=str(i), title=of("title"), author=who, page=f"https://freesound.org/people/{who}/sounds/{i}/",
                licence="CC0 1.0" if lic == ["publicdomain/zero/1.0"] else " or ".join(lic) or "no licence to be read", url=url, seconds=float(of("duration") or 0), seen=True)


def by_id(i):
    """a recording that somebody names: a number or an address of Freesound, an ID of the archive"""
    if m := re.search(r"/sounds/(\d+)", i) or re.fullmatch(r"#?(\d+)", i):
        return freesound(m[1])
    q = next((q for q in catalogue() if q["id"].lower() == i.lower()), None) if re.match(r"(?i)[RG]\d\d-|SSE-", i) else None
    if not q:
        raise No(f"{i}: no such recording. IDs stand on the sheets of `find`; from Freesound the number or the address of a sound")
    return box_file(q)


def usable(q):
    if q["licence"] != "CC0 1.0":
        raise No(f"{q['id']} {q['title']!r}: its licence is {q['licence']}, only CC0 is taken")
    if MADE.search(q["title"]) or recorded_audio.BANNED.search(q["title"].replace("_", " ")):
        raise No(f"{q['id']} {q['title']!r}: made by a machine or by code, not a recording")
    if not q["author"]:
        raise No(f"{q['id']} {q['title']!r}: nobody is named as its author")
    return q


def fetched(q, s):
    """the recording on disk and in the list"""
    usable(q)
    f = FOUND / (q["id"] + (Path(urllib.parse.urlparse(q["url"]).path).suffix.lower() or ".mp3"))
    if not f.exists():
        src = get(q["url"])
        FOUND.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, f)
    x = sound(f)
    s["rec"][q["id"]] = dict({k: v for k, v in q.items() if k != "id"}, file=f.as_posix(), seconds=round(len(x) / SR, 2), heard=events(x, slate=bool(q.get("box"))))
    return q["id"]


def choose(L, words, sec, n):
    """the best few: all words in the title, long enough for the piece that is needed, not minutes long; otherwise in the order of the site"""
    seen, out = set(), []
    for k, q in enumerate(L):
        if q["id"] in seen or MADE.search(q["title"]):
            continue
        seen.add(q["id"])
        long = q["seconds"] or 10
        out.append((3 * (1 - share(words, q["title"])) + 2 * (long < .8 * sec) + .4 * max(0, math.log2(long / max(15, 4 * sec))) + .05 * k, k, q))
    return [q for *_, q in sorted(out, key=lambda c: c[:2])[:n]]


def find(args, n, skip=()):
    s, todo, shut, empty = load(), [], {}, []
    for a in lines(args):
        name, _, words = (x.strip() for x in a.partition("="))
        if name not in s["want"]:
            raise No(f'{name!r} is not in the list of this film: sounds.py want "{name} | what is heard | seconds | search words"')
        ids = [w for w in words.split() if re.fullmatch(r"#?\d{3,}|https?://\S+/sounds/\d+\S*|(?i:[RG]\d\d-\d+\w?|SSE-\w+)", w)]
        if words and not ids:
            s["want"][name]["words"] = words
        todo.append((name, ids))
    todo = todo or [(k, []) for k, w in s["want"].items() if k not in s["made"] and not w.get("found")]
    if not todo:
        raise No("Nothing to look for: every sound of the list is made or has its recordings (`find NAME` looks again)")
    for name, ids in todo:
        w, L, why = s["want"][name], [], []
        try:
            for i in ids:
                L.append(by_id(i))
        except No as e:
            why.append(str(e))
        for site in () if ids else (archive, commons, openverse, nearest):
            if site.__name__ in shut or site.__name__ in skip or (site in (openverse, nearest) and sum(share(w["words"], q["title"]) == 1 for q in L) >= 2):
                continue
            try:
                L += site(w["words"])
            except No as e:                                                              # a site that refuses is not asked again in this run
                shut[site.__name__] = str(e)
        got = []
        for q in L if ids else choose(L, w["words"], w["seconds"], n):
            try:
                got.append(fetched(q, s))
            except No as e:
                why.append(str(e))
        w["found"] = list(dict.fromkeys(got))
        save(s)
        say(f"\n{name}: {w['heard']}, {w['seconds']:g} s" + ("" if ids else f" ({w['words']})") + ("" if got else "   NOTHING FOUND"))
        for i in w["found"]:
            r = s["rec"][i]
            part = "" if ids or share(w["words"], r["title"]) == 1 else "   only a part of the words"
            say(f"  {i} | {r['title'][:70]} | {r['author'][:30]} | {r['seconds']:g} s | heard at {r['heard']}{part}")
        for y in why:
            say(f"  left out: {y}")
        empty += [] if got else [name]
    P = [k for k, _ in todo if s["want"][k]["found"]]
    for k in range(0, len(P), 6):
        say(f"\nlook at {sheet(Path(f'look/sounds_{P[k]}.jpg'), [(m, [(i, s['rec'][i]) for i in s['want'][m]['found']]) for m in P[k:k + 6]])}")
    if P:
        say(f"""which one fits: hear.py choose "{s['want'][P[0]]['heard']}" {' '.join(str(s['rec'][i]['file']) for i in s['want'][P[0]]['found'])}""")
    say(f"\n{ASKED[0]} requests" + (". CC0 is read at the source of each recording" if P else ""))
    for k, e in shut.items():
        t = re.search(r"blocked (\d+) s", e)
        say({"openverse": "Freesound through Openverse", "archive": "archive.org", "nearest": "archive.org", "commons": "Wikimedia Commons"}[k] + f" does not answer now{f', again in {int(t[1]) / 3600:.1f} h' if t else ''} ({e})")
    if empty:
        say(f'Without a recording: {", ".join(empty)}. Other words: find "{empty[0]} = ...", or the number of a sound somebody found on freesound.org')


# ---------------------------------------------------------------- hearing with the eyes
def sound(f, ch=1, af=None, until=None):
    cmd = ["ffmpeg", "-nostdin", "-threads", "2", "-v", "error", *(["-t", f"{until:.3f}"] if until else []), "-i", str(f), *(["-af", af] if af else []), "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, **HIDDEN)
    if r.returncode or not r.stdout:
        raise No(f"{Path(f).name} cannot be read as sound: {r.stderr.decode('utf-8', 'replace')[-120:].strip()}")
    x = np.frombuffer(r.stdout, np.float32)
    return x if ch == 1 else x.reshape(-1, ch).copy()


def levels(x):
    """dB, one number for every hundredth of a second"""
    h = SR // 100
    return 20 * np.log10(np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1)) + 1e-6)


def events(x, most=8, slate=False):
    """where something is heard: 'from-to (loudest dB)', in the seconds of the recording. slate: a film sound of the archive, which begins with a voice or a beep that names it"""
    r = levels(x)
    if len(r) < 3:
        return "its whole length"
    on, runs = r > max(np.percentile(r, 15) + 9, r.max() - 32), []
    for k in np.flatnonzero(on):
        if runs and k - runs[-1][1] < 14:
            runs[-1][1] = k + 1
        else:
            runs.append([k, k + 1])
    runs = [q for q in runs if q[1] - q[0] > 2]
    if not runs:
        return "all of it, steady"
    keep = sorted(sorted(runs, key=lambda q: -r[q[0]:q[1]].max())[:most])
    slate = slate and len(runs) > 1 and runs[0][0] < 100 and runs[0][1] < 300
    return ", ".join(("SLATE, not the sound: " if slate and [a, b] == runs[0] else "") + f"{a / 100:.2f}-{b / 100:.2f} ({r[a:b].max():.0f})" for a, b in keep) + (f" and {len(runs) - most} more" if len(runs) > most else "")


def cell(x, title, w, h, font):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), "white")
    d, sec, wh, sh = ImageDraw.Draw(im), len(x) / SR, int((h - 34) * .42), h - 34 - int((h - 34) * .42)
    m = max(float(np.abs(x).max()), 1e-6)
    e = np.linspace(0, len(x), w + 1).astype(int)
    for i in range(w):
        v = float(np.abs(x[e[i]:max(e[i + 1], e[i] + 1)]).max()) / m * wh / 2 if e[i] < len(x) else 0
        d.line([(i, 18 + wh / 2 - v), (i, 18 + wh / 2 + v)], fill=(40, 70, 140))
    n, xx = 1024, np.pad(x, (0, 1024))
    F = np.array([np.abs(np.fft.rfft(xx[i:i + n] * np.hanning(n)))[:256] for i in np.linspace(0, max(0, len(x) - n), w).astype(int)]).T       # up to 12 kHz
    G = 20 * np.log10(F + 1e-7)
    im.paste(Image.fromarray((255 * (1 - np.clip((G - G.max() + 75) / 75, 0, 1)[::-1])).astype(np.uint8)).resize((w, sh)).convert("RGB"), (0, 18 + wh))
    st = next(q for q in (.05, .1, .2, .5, 1, 2, 5, 10, 20, 60, 120, 600) if sec / q <= w / 34)
    for k in range(int(sec / st) + 1):
        X = int(k * st / sec * w)
        d.line([(X, 18), (X, h - 14)], fill=(230, 160, 160))
        d.text((X + 2, h - 15), f"{k * st:g}", fill="black", font=font)
    d.text((3, 0), title, fill=(190, 0, 0), font=font)
    return im


def sheet(out, blocks, w=840, h=150):
    """a block for each name, its recordings two in a row; the seconds under each are what `make` takes"""
    from PIL import Image, ImageDraw, ImageFont
    try:
        small, big = ImageFont.load_default(13), ImageFont.load_default(17)
    except TypeError:                                                                   # an old Pillow has one size
        small = big = ImageFont.load_default()
    im = Image.new("RGB", (2 * w + 12, sum(26 + (len(B) + 1) // 2 * (h + 6) for _, B in blocks)), (225, 225, 225))
    d, y = ImageDraw.Draw(im), 0
    for name, B in blocks:
        d.text((4, y + 3), name, fill="black", font=big)
        y += 26
        for k, (i, r) in enumerate(B):
            im.paste(cell(sound(r["file"]), f"{i}  {r['title'][:64]}  {r['seconds']:g} s", w, h, small), (k % 2 * (w + 12), y + k // 2 * (h + 6)))
        y += (len(B) + 1) // 2 * (h + 6)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=88)
    return out.as_posix()


# ---------------------------------------------------------------- cutting
def order(text):
    """'name = ID 0.35-1.10 lp 6000 + ID2 0.1-0.4 @0.2 -6dB fade .1 : what is heard' -> (name, pieces, the whole, what is heard)"""
    m = re.fullmatch(r"\s*([a-z][a-z0-9_]*)\s*=\s*(.+?)(?:\s+:\s*(.+?))?\s*", text)
    if not m or m[1] in PLAIN:
        raise No(f'{text.strip()[:70]!r}: write "name = ID 0.35-1.10", the name in small letters, and none of {", ".join(PLAIN)}')
    L, whole = [], {}
    for part in re.split(r"\s\+\s", m[2]):
        t = part.split()
        q = dict(id=t.pop(0), a=None, b=None, at=0.0, db=0.0)
        while t:
            w = t.pop(0)
            try:
                if r := re.fullmatch(r"(\d*\.?\d+)-(\d*\.?\d+)", w):
                    q["a"], q["b"] = float(r[1]), float(r[2])
                elif w[0] == "@":
                    q["at"] = float(w[1:])
                elif w.lower().endswith("db"):
                    q["db"] = float(w[:-2])
                elif w in ("lp", "hp"):
                    q[w] = float(t.pop(0))
                elif w in ("fade", "in"):
                    whole[w] = float(t.pop(0))
                else:
                    raise ValueError
            except (ValueError, IndexError):
                raise No(f"{m[1]}: what is {w!r}? After an ID: 0.35-1.10, @0.2, -6dB, lp 6000, hp 90; for the whole sound: fade .1, in .3") from None
        if q["a"] is None or q["b"] - q["a"] < .02:
            raise No(f"{m[1]}: which seconds of {q['id']}? {q['id']} 0.35-1.10")
        L.append(q)
    return m[1], L, whole, m[3]


def loudest(y, sec=.1):
    """the level of the loudest tenth of a second, in dB: what the ear compares between two short sounds"""
    p = np.concatenate([[0], np.cumsum((np.asarray(y, float) ** 2).mean(1))])
    n = min(int(sec * SR), len(p) - 1)
    return 10 * math.log10(max((p[n:] - p[:-n]).max() / n, 1e-12))


def cut(L, whole, files):
    """the pieces on top of each other -> (the sound, what was done to it)"""
    n = int(max(q["at"] + q["b"] - q["a"] for q in L) * SR) + 1
    y, said = np.zeros((n, 2)), []
    for q in L:
        af = ",".join([f"{k}pass=f={q[c]:g}" for c, k in (("hp", "high"), ("lp", "low")) if q.get(c)]) or None
        r = levels(sound(files[q["id"]]))
        here = r[int(q["a"] * 100):max(int(q["b"] * 100), int(q["a"] * 100) + 1)]
        if not len(here) or here.max() < max(-60, r.max() - 30):
            raise No(f"nothing but the noise of the room is heard in {q['id']} at {q['a']:g}-{q['b']:g}" if len(here) else f"{q['id']} is only {len(r) / 100:.2f} s long")
        x = sound(files[q["id"]], 2, af, q["b"] + .2)[int(q["a"] * SR):int(q["b"] * SR)]
        top = max(float(np.abs(x).max()), 1e-6)
        i, o = min(120, len(x) // 4), min(960, len(x) // 4)                               # no click where the knife went in
        x[:i] *= np.linspace(0, 1, i)[:, None]
        x[-o:] *= np.linspace(1, 0, o)[:, None]
        p = int(q["at"] * SR)
        x = x[:n - p] * 10 ** (q["db"] / 20) / top
        y[p:p + len(x)] += x
    slow, e = whole.get("in", 0), np.abs(y).max(1)
    if not slow:
        k = max(0, int(np.argmax(e > e.max() * .08)) - 144)                               # 3 ms before the hit
        y, e = y[k:], e[k:]
        said += [f"{k / SR:.2f} s of silence before it cut off"] if k > SR * .01 else []
    y = y[:len(e) - int(np.argmax(e[::-1] > e.max() * .003))]
    i, o = max(int(slow * SR), 96), int(whole.get("fade", .15 if len(y) > HIT * SR else .05) * SR)
    i, o = min(i, len(y) // 2), max(1, min(o, len(y) // 2))
    y[:i] *= np.linspace(0, 1, i)[:, None]
    y[-o:] *= (np.cos(np.linspace(0, np.pi / 2, o)) ** 2)[:, None]
    y *= PEAK / np.abs(y).max()
    now = loudest(y)
    if len(y) <= HIT * SR and not slow:
        if now > TOP:
            y *= 10 ** ((TOP - now) / 20)
            said += [f"{now - TOP:.0f} dB down, to the loudest of the other hits"] if now - TOP >= .5 else []
        elif now < LOW:
            said.append(f"thin, {LOW - now:.0f} dB under the softest usual hit: another recording, or one laid under it")
        late = float(np.abs(y).max(1).argmax()) / SR
        said += [f"its loudest point comes {late:.2f} s after the start: begin the cut later, or the cue so much earlier"] if late > .08 else []
    return y, said


def make(args):
    s, bad, done = load(), [], []
    for text in lines(args):
        try:
            name, L, whole, heard = order(text)
            heard = heard or (s["want"].get(name) or s["made"].get(name) or {}).get("heard")
            if not heard:
                raise No(f'{name}: say what is heard, at the end: "{name} = ... : a mousetrap snaps"')
            for q in L:
                if m := re.search(r"/sounds/(\d+)", q["id"]) or re.fullmatch(r"#(\d+)", q["id"]):
                    q["id"] = m[1]
                q["id"] = next((i for i in s["rec"] if i.lower() == q["id"].lower()), q["id"])
                r = s["rec"].get(q["id"])
                if not r or not Path(r["file"]).exists():
                    q["id"] = fetched(by_id(q["id"]), s)
                elif not r["seen"]:                                                      # known from an index only: its own page has the last word
                    p = usable(freesound(q["id"]))
                    r.update(title=p["title"], author=p["author"], page=p["page"], licence=p["licence"], seen=True)
            R = {q["id"]: usable(dict(s["rec"][q["id"]], id=q["id"])) for q in L}
            y, said = cut(L, whole, {i: r["file"] for i, r in R.items()})
            f = SFX / f"{name}.wav"
            f.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(f), "wb") as w:
                w.setparams((2, 2, SR, 0, "NONE", ""))
                w.writeframes((y * 32767).round().astype("<i2").tobytes())
            for old in SFX.glob(name + ".*"):
                if old != f:
                    old.unlink()
            credit, page = " + ".join(f"{r['title']} by {r['author']}" for r in R.values()), " + ".join(r["page"] for r in R.values())
            line = row(f.name, page, credit, "CC0 1.0")
            recorded_audio.checked([line], ROWS.parent)                                  # what the mix would refuse is said here
            add_rows([line])
            s["made"][name] = dict(heard=heard, order=" ".join(text.split()))
            listed(f, heard, credit, page, len(y) / SR)
            save(s)
            done.append((name, dict(file=f.as_posix(), title=heard, seconds=round(len(y) / SR, 2))))
            say(f"{name}  {len(y) / SR:.2f} s  peak {db(np.abs(y).max()):.0f} dB, loudest 0.1 s {loudest(y):.0f} dB" + "".join(f"\n    {x}" for x in said))
        except (No, ValueError) as e:
            bad.append(f"NOT MADE  {e}")
    if done:
        blocks = [(n, [(n, r)]) for n, r in done]
        say(f"look at {sheet(Path('look/sounds_made.jpg'), [('made now', [b[0] for _, b in blocks])])}")
        names()
    if bad:
        raise No("\n".join(bad))


def listed(f, heard, credit, page, sec):
    """the row of audio/SOUNDS.md"""
    p, key = Path("audio/SOUNDS.md"), f"| sfx/{f.name} |"
    head = ["# Sounds of the film: real recordings, cut, filtered, faded, some laid over each other. None is made by code", "", "| file | what is heard (title by author) | page | licence | seconds |", "|---|---|---|---|---|"]
    old = p.read_text(encoding="utf-8").splitlines() if p.exists() else head
    put(p, "\n".join([l for l in old if not l.startswith(key)] + [f"{key} {heard} ({credit.replace('|', '/')}) | {page} | CC0 1.0 | {sec:.2f} |"]) + "\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("names").add_argument("--style", help="the kit's style folder; without it the one in RUN.json")
    sub.add_parser("want").add_argument("lines", nargs="+")
    f = sub.add_parser("find")
    f.add_argument("lines", nargs="*")
    f.add_argument("--n", type=int, default=4, help="recordings for each name")
    f.add_argument("--without", nargs="+", default=[], choices=["commons", "openverse"], help="leave a site out, when it refuses this computer today")
    sub.add_parser("make").add_argument("lines", nargs="+")
    a = ap.parse_args()
    try:
        names(a.style) if a.cmd == "names" else want(a.lines) if a.cmd == "want" else find(a.lines, a.n, a.without) if a.cmd == "find" else make(a.lines)
    except No as e:
        sys.exit(str(e))


if __name__ == "__main__":
    frontdoor.start("sounds.py")
    main()
