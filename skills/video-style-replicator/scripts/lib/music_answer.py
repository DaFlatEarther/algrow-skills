"""music_answer.py - does the user want music in the video? Asked once, before the first film with a kit, and what follows from the answer.

    style/music.json       the answer of the kit, for every later film: yes, no, or own (the user's own tracks), with the user's words
    RUN.json of a film     "music": an answer for that film alone (run.py music --this-film); it goes before the kit's
                           "profile": the answer of the first use on this computer (onboard.py), for every video whose film and kit have none of their own:
                           yes, no, or each (then the question comes for every film, and an answer is for that film alone)
    out/DESCRIPTION.txt    the credits the user pastes into the video's description, written by `run.py finish` from the sounds that are really in the
                           mix (out/final.mp4.audio.json) and from the pictures, clips and maps of CREDITS.md and ASSETS.md that ask for one

Nobody there to answer: the film is made with music and the report says so first. `stops()` is what `run.py check recordings` and `finish` refuse: music
against the user's word, a track without author, address or licence, a licence that forbids a monetised video."""
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

import more_effects
import pack_parts as PP

FILE = more_effects.MUSIC
AUDIO = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".aif", ".aiff", ".opus")
ROOM = 5000                                                      # characters a YouTube description holds
SAY = ("Do you want music in your video? If yes, I use tracks that are free to use, also on monetised videos, but you have to paste their credits into the "
       "description; I give you the text ready to copy, or you give me tracks of your own.")


# ------------------------------------------------------------------------------------------------------------------ the answer
def of_kit(style):
    a = PP.jload(Path(style) / FILE)
    return a if isinstance(a, dict) and a.get("answer") in ("yes", "no", "own") else {}


def of_setup(st):
    return ((st or {}).get("profile") or {}).get("music") or ""


def each_time(st):
    """the user wants to be asked for each video"""
    return of_setup(st) == "each"


def holds(style, st=None):
    """(the answer that counts, whose it is: film, kit, setup or "")"""
    own = (st or {}).get("music")
    if isinstance(own, dict) and own.get("answer"):
        return own, "film"
    a = of_kit(style)
    if not a and of_setup(st) in ("yes", "no"):
        return dict(answer=of_setup(st), words=""), "setup"
    return a, "kit" if a else ""


def read(ask, words, home):
    """what was typed (yes | no | FILES or a folder) -> the answer, or stops with what is wrong. Files are kept relative to `home`: no user name in a kit that is handed on"""
    low = [x.lower() for x in ask]
    out = dict(answer="own", words=words or "", date=dt.date.today().isoformat())
    if low in (["yes"], ["no"]):
        return dict(out, answer=low[0])
    files = [f for x in ask for f in (sorted(q for q in Path(x).iterdir() if q.suffix.lower() in AUDIO) if Path(x).is_dir() else [Path(x)])]
    bad = [str(f) for f in files if not f.is_file() or f.suffix.lower() not in AUDIO]
    if bad or not files:
        raise SystemExit(f"no sound file: {', '.join(bad) or 'the folder is empty'}. The answer is yes, no, or the user's own tracks (files, or their folder). Nothing was changed")

    def path(f):
        try:
            return Path(os.path.relpath(f.resolve(), Path(home).resolve())).as_posix()
        except ValueError:                                       # another drive
            return f.resolve().as_posix()
    return dict(out, files=[path(f) for f in files])


def keep(style, a):
    """the kit's answer; "" or why it could not be written. The kit may not be made yet (run.py start --job both)"""
    p = Path(style) / FILE
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(a, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        tmp.replace(p)
    except OSError as e:
        return f"{p} cannot be written ({e.strerror or e})"
    return ""


def line(style, st=None):
    a, whose = holds(style, st)
    if not a:
        return "Music: nobody has answered yet. Until then the film gets music"
    said = f' (the user: "{a["words"]}")' if a.get("words") else ""
    far = {"film": "this film alone", "setup": "every video (the setup of this computer)"}.get(whose, "every film with this kit")
    if a["answer"] == "own":
        home = Path(st["dir"]) if whose == "film" else Path(style)
        fs = [home / f for f in a.get("files") or []]
        gone = [f.name for f in fs if not f.is_file()]
        return (f"Music: the user's own tracks{said}, for {far}: {', '.join(f.resolve().as_posix() for f in fs)}. In audio-sources.json: origin user_supplied, their file name as source, "
                "\"track of the user\" as credit, its licence in the user's words" + (f". NOT FOUND any more: {', '.join(gone)}: ask the user for them" if gone else ""))
    if a["answer"] == "no":
        return f"Music: no{said}, for {far}. No track is searched or mixed: `mix_audio.py mix` without --music; voice, effects and the real sound of the footage carry the film"
    return f"Music: yes{said}, for {far}. Tracks that may be used on a monetised video (CC0, CC BY); `finish` writes the credits for the description"


def question(style, st, run):
    """the block for the agent before the first film with a kit; "" once there is an answer or a finished film"""
    each = each_time(st)
    if holds(style, st)[0] or more_effects.book(style)["films"] and not each:
        return ""
    d = Path(st["dir"]).as_posix()
    d = f'"{d}"' if " " in d else d
    return "\n".join(["ASK THE USER NOW, together with the other questions of the start, in their own language: do they want music in this video?",
                      "  The work goes on meanwhile: only the mix needs the answer.",
                      f"  Say: \"{SAY}\"",
                      f"  Yes:              {run} music --dir {d} yes --said \"their words\"",
                      f"  No:               {run} music --dir {d} no --said \"their words\"",
                      f"  Their own tracks: {run} music --dir {d} FILE FILE --said \"their words\"",
                      ("  They want to be asked for each video: the answer is for this film alone" if each else "  It holds for every later film with this kit (--this-film: for this one alone)") +
                      " and can be changed at any time. Nobody there: the film gets music, and the report says so."])


# ---------------------------------------------------------------------------------------------------------------- the licences
def licence(*texts):
    """{name, url, credit: it asks for one, bad: why it is not for a monetised video, known}"""
    t = " ".join(str(x or "") for x in texts)
    out = dict(name="", url="", credit=False, bad="", known=False, alike=False)
    nc = re.search(r"\bby-nc|-nc\b|\bNC\b|(?i:non[\s-]?commercial|(?:no|not for|without) commercial)", t)
    nd = re.search(r"\bby(?:-nc)?-nd|-nd\b|\bND\b|(?i:no[\s-]?deriv)", t)
    own = re.search(r"(?i)\b(?:personal|private|educational)(?: and (?:personal|private|educational))?[\s-](?:use|projects?)\b|personal only", t) and not re.search(r"(?i)(?<!non-)(?<!non )(?<!non)commercial", t)
    if nc or nd or own or re.search(r"(?i)restricted licen[sc]e|all rights reserved", t):
        out["bad"] = "no commercial use" if nc else "no changes allowed" if nd else "personal use only" if own else "restricted"
    if re.search(r"(?i)\bCC[\s-]?0\b|CC[\s-]?zero|publicdomain/|public domain", t) and not out["bad"]:
        return dict(out, name="CC0" if re.search(r"(?i)CC[\s-]?0|CC[\s-]?zero|/zero/", t) else "public domain", known=True)
    m = re.search(r"(?i)licenses/by((?:-(?:nc|nd|sa))*)/(\d\.\d)", t) or re.search(r"(?i)\bCC[\s-]*BY((?:[\s-]+(?:NC|ND|SA)\b)*)[\s,-]*(?:v(?:ersion)?\s*)?(\d\.\d)?", t) \
        or re.search(r"(?i)(?:creative commons|\bCC\b|^\W*(?=attribution\D{0,40}\d\.\d))[^|]{0,20}?attribution((?:[\s-]*(?:non[\s-]?commercial|no[\s-]?deriv\w*|share[\s-]?alike))*)[^\d|]{0,25}(\d\.\d)?", t)
    if m:
        kind = m[1].lower()
        parts = [k for k, w in (("nc", r"nc|non"), ("nd", r"nd|deriv"), ("sa", r"sa|share")) if re.search(w, kind)]
        no = m[2] or next(iter(re.findall(r"(?i)\bby[a-z-]*[/ ](\d\.\d)", t)), "")
        slug = "-".join(["by", *parts])
        return dict(out, name=f"CC {slug.upper()} {no}".strip(), url=f"https://creativecommons.org/licenses/{slug}/{no}/" if no else "", credit=True, known=True, alike="sa" in parts)
    if re.search(r"(?i)openstreetmap|\bODbL\b", t):
        return dict(out, name="ODbL", url="https://www.openstreetmap.org/copyright", credit=True, known=True)
    bare = re.sub(r"https?://\S+", "", t).strip(" .,;:-")
    vague = not bare or re.search(r"(?i)\bTODO\b|see (?:the |its )?page|unknown|unclear|not (?:known|read|found|stated)|licen[sc]e\?|^(?:none|press|n/?a|\?+|free|royalty[\s-]free)$", bare)
    return dict(out, name=bare[:80], known=not vague, credit=bool(re.search(r"(?i)attribution|credit (?:is )?(?:required|needed)|must (?:be )?credit", bare)))


def address(*texts):
    for u in re.findall(r"https?://[^\s|<>\"]+", " ".join(str(x or "") for x in texts)):
        u = u.rstrip(".,;:")
        while u.endswith(")") and u.count(")") > u.count("("):
            u = u[:-1].rstrip(".,;:")
        if "creativecommons.org" not in u and "openstreetmap.org/copyright" not in u:
            return u
    return ""


# ------------------------------------------------------------------------------------------------------- the tracks of the mix
def table(style):
    """style/music/LICENCES.md: {file name: {title, author, address, licence}}, the columns found by their heads"""
    out, head = {}, []
    for x in PP.text(Path(style) / "music" / "LICENCES.md").splitlines():
        cells = [c.strip().strip("`") for c in x.strip().strip("|").split("|")]
        if len(cells) < 3 or set("".join(cells)) <= set("-: "):
            continue
        if any(c.lower() == "file" for c in cells):
            head = [c.lower() for c in cells]
            continue
        row = dict(zip(head, cells))
        if not row.get("file"):
            continue
        both = row.get("title, author") or row.get("title and author") or ""
        m = re.match(r"(.+),\s*([^,(]+(?:\(.*\))?)$", both)
        out[Path(row["file"]).name.lower()] = dict(title=row.get("title") or (m[1] if m else both), author=row.get("author") or (m[2].strip() if m else ""), address=address(row.get("address")), licence=row.get("licence") or row.get("license") or "")
    return out


def who(row, known):
    """(title, author) of a recording. The credit is written in many ways: "Title" Author | Title by Author | Title, Author | Author, Title"""
    if row.get("title") and row.get("author"):
        return str(row["title"]), str(row["author"])
    credit = str(row.get("credit") or "").strip()
    if known.get("title") and known.get("author"):
        return known["title"], known["author"]
    q = re.search(r"[\"\u201c\u00ab](.+?)[\"\u201d\u00bb]", credit)
    if q:
        return q[1].strip(), re.sub(r"(?i)^(?:by|from)\s+", "", (credit[:q.start()] + " " + credit[q.end():]).strip(" ,.;:-\u2013"))
    m = re.match(r"(?i)(?:music:?\s+)?(.+?)\s+by\s+(.+)$", credit) or re.match(r"(.+),\s*([^,(]+(?:\(.*\))?)$", credit) or re.match(r"(.+?)\s+[-\u2013/|]\s+(.+)$", credit)
    if not m:
        return credit, ""
    a, b = m[1].strip(), m[2].strip()
    flat = lambda x: re.sub(r"[^a-z0-9]", "", unquote(str(x)).lower())
    hint = flat(address(row.get("source")).rsplit("/", 1)[-1]) + " " + flat(Path(row["file"]).stem)
    return (b, a) if flat(b) and flat(b) in hint and flat(a) not in hint else (a, b)


def sounds(rows, style, answer=""):
    """every recording of the mix but the voice: what a credit needs, and `mine` = the user's own track, whose licence is the user's matter"""
    have = table(style)
    for r in rows:
        if r.get("role") == "voice":
            continue
        k = have.get(Path(r["file"]).name.lower()) or {}
        title, author = who(r, k)
        yield dict(role=r["role"], name=Path(r["file"]).name, title=title, author=author, address=address(r.get("source")) or k.get("address", ""),
                   lic=licence(r.get("license"), r.get("source")) if r.get("license") else licence(k.get("licence")), text=str(r.get("license") or k.get("licence") or "")[:90],
                   mine=r["role"] == "music" and answer == "own" and r.get("origin") == "user_supplied")


def stops(rows, style, st=None):
    """what `check recordings` and `finish` refuse, one line per file"""
    a = holds(style, st)[0].get("answer", "")
    all_ = list(sounds(rows, style, a))
    tracks, out = [s for s in all_ if s["role"] == "music"], []
    again = "mix again and put the new sound under the film (steps/4-build.md, section 4; then run.py film: no picture is filmed again)"
    if a == "no" and tracks:
        return [f"the user wants no music, and {', '.join(s['name'] for s in tracks)} is in the mix: leave --music out, {again}"]
    if a in ("yes", "own") and rows and not tracks:
        out.append(f"the user wants {'music' if a == 'yes' else 'their own tracks'}, and the mix has none: {again}. They changed their mind: `run.py music no`")
    for s in all_:
        track = s["role"] == "music"
        if s["mine"]:
            continue
        if a == "own" and track:
            out.append(f"{s['name']}: the user gave their own tracks and this is not one of them (origin user_supplied in audio-sources.json): {again}")
            continue
        L, need = s["lic"], []
        if L["bad"]:
            out.append(f"{s['name']}: its licence is not for a monetised video ({L['bad']}: {s['text']}): take another recording, {again}")
            continue
        if track or L["credit"]:
            need = [w for w, ok in (("author", s["author"]), ("address (the page or file it comes from)", s["address"]), ("licence", L["known"]),
                                    ("number of its licence (CC BY 3.0 or 4.0)", not L["credit"] or L["url"] or not L["name"].startswith("CC"))) if not ok]
        if need:
            out.append(f"{s['name']}: no {', no '.join(need)}: a track without them cannot be credited. Write them into its row of audio-sources.json and mix again, or take another one")
    return out


def at_the_mix(rows, folder):
    """`stops` for `mix_audio.py mix`, run from the folder of a film: said before the work, refused at the finish"""
    st = (PP.jload(Path(folder) / "RUN.json") if folder else None) or {}
    style = (st.get("paths") or {}).get("style")
    return stops(rows, Path(folder) / style, dict(st, dir=str(folder))) if style and st.get("job") == "film" else []


# --------------------------------------------------------------------------------------------- the pictures, clips and maps
SOUND = re.compile(r"(?i)^\W*(?:music|sounds?|sfx|effects?|voice|narration)\b")
SIGHT = re.compile(r"(?i)^\W*(?:pictures?|photos?|images?|clips?|pages?|videos?|footage|maps?|stock|text)\b")
NAMEFILE = re.compile(r"(?i)\b[\w-]+\.(?:png|jpe?g|webp|svg|gif|mp4|webm|mov)\b")


def pictures(*texts, skip=()):
    """[{what, author, address, lic}] of every line whose licence asks for a credit, each address once; and whether a map of OpenStreetMap is there"""
    out, osm = {}, False
    for t in texts:
        sound = False
        for x in t.splitlines():
            x = x.strip()
            if SOUND.search(x):
                sound = True
            elif SIGHT.search(x) or x.startswith("#"):
                sound = False
            if not x or sound or re.search(r"(?i)\.(?:mp3|wav|ogg|flac|m4a)\b", x):
                continue
            L, u = licence(x), address(x)
            if re.search(r"(?i)openstreetmap|\bODbL\b", x):
                osm = True
                if L["name"] == "ODbL":
                    continue
            if not L["credit"] or u in skip:
                continue
            if not L["name"].startswith("CC"):
                L = dict(L, name="", url="")                     # "credit required" in other words: its line is given as it stands
            cells = [c.strip() for c in re.sub(r"^\s*[-*]\s*", "", x).strip().strip("|").split(" | ")]
            author = ""
            at = next((k for k, c in enumerate(cells) if re.match(r"(?i)CC[\s-]BY", c)), 0) if x.lstrip().startswith("|") else 0      # a table: ... | who made it | CC BY 4.0 | address
            if at > 1 and 2 < len(cells[at - 1]) < 60 and not re.search(r"(?i)see the page|unknown|https?:|\d ?s$|^\d+x\d+", cells[at - 1]):
                m = re.match(r"([^(\"]+?)\s*\(\"([^\"]+)\"\)$", cells[at - 1])           # Joe Haupt ("old razor"): the name and the title he gave it
                author, titled = (m[1], m[2]) if m else (cells[at - 1], "")
                cells[at - 1] = author
                cells = [titled] if titled and "File:" not in u else cells
            for p in (r"\"\s+by\s+([^,|(]+),", r"(?i)\bauthor:?\s+(?!on the page)([^,|()]+)", r"(?i)\b(?:photo|picture|image|clip|video)\s+by\s+([^,|()]+)",
                      r"\((?:[^()]*,\s*)?([^(),|]+),\s*CC[\s-]BY", r"CC[\s-]BY[^|(]*\(([^(),|]+), ?(?:flickr|wikimedia|commons|youtube)", r"CC[\s-]BY[\w\s.-]*?\d\.\d,?\s*\(([^(),|]+)\)"):
                m = re.search(p, x)
                if not author and m and not NAMEFILE.search(m[1]) and "author" not in m[1]:
                    author = m[1].strip(" .;:\"")
                    break
            h = re.search(r"flickr\.com/photos/([^/\s]+)/", u)
            author = author or (f"{unquote(h[1])} (flickr)" if h else "")
            q = re.search(r"\"([^\"|]{3,})\"", x) if len(cells) == 1 else None
            text = [re.sub(r"https?://\S+", "", c) for c in cells]
            text = [re.sub(r"(?i)\s*\([^()]*" + NAMEFILE.pattern[4:] + r"[^()]*\)|,?\s*CC[\s-]BY[\w\s.-]*?\d\.\d(?:\s*\([^()]*\))?|^\w+:\s*(?=(?:real|capture|alt|drawn|procedural)\b)", "", c) for c in text]
            text = [c.strip(" .,;:-") for c in text if not re.fullmatch(r"\W*(?:[a-z]?\d*:?\s*(?:real|capture|alt|drawn|procedural)|scenes?\b.*|[\d.]+\s?[sx].*|[a-z]\d+\w?(?:, ?[a-z]\d+\w?)*)?\W*", c) and c != author]
            what = q[1] if q else max((NAMEFILE.sub("", c).strip(" .,;:-") for c in text), key=len, default="")
            what = re.sub(r"\s*\([^()]*$|\s*\(\W*\)", "", what)
            if "File:" in u and (at > 1 or not what):             # the title its author gave it, and what we did to it
                name = unquote(u.split("File:", 1)[1]).rsplit(".", 1)[0].replace("_", " ")
                what = f"{name} ({what})" if re.search(r"(?i)retouch|cut out|turned|drawn|changed|removed|cleaned|mirror", what) else name
            if len(what) > 150:
                what = what[:150].rsplit(" ", 1)[0].rstrip(" ,;(") + (")" if "(" in what[:140] else "")
            key = u or x
            new = dict(what=what if u else re.sub(r"^\s*[-*]\s*", "", x), author=author, address=u, lic=L)
            if key not in out or author and not out[key]["author"]:
                out[key] = new
    return list(out.values()), osm


# ----------------------------------------------------------------------------------------------------------- the text to paste
def description(rows, style, st, credits, assets):
    """(the text for the video's description, "" when nothing asks for a credit; what the agent has to know or tell beside it)"""
    a = holds(style, st)[0].get("answer", "")
    all_, notes, out = list(sounds(rows, style, a)), [], []
    mine = [s for s in all_ if s["mine"]]

    def row(s):
        L = s["lic"]
        return f"\"{s['title']}\" by {s['author']}, {s['address']}, licensed under {L['name']}{' (' + L['url'] + ')' if L['url'] else ''}, cut"
    for title, role in (("Music", ("music",)), ("Sound effects", ("sfx", "ambience"))):
        got = list(dict.fromkeys(row(s) for s in all_ if s["role"] in role and s["lic"]["credit"] and s["author"] and s["address"]))
        if got:
            out += [title, *got, ""]
    pics, osm = pictures(credits, assets, skip={s["address"] for s in all_})
    groups = {}
    for p in pics:
        groups.setdefault((p["lic"]["name"], p["lic"]["url"]), []).append(p)
    if groups:
        out.append("Pictures and clips, cut or cropped")
        for (name, url), ps in sorted(groups.items()):
            out += [f"Licensed under {name}{' (' + url + ')' if url else ''}:"] if name else []
            out += [", ".join(x for x in ((p["what"], p["author"], p["address"]) if p["address"] else (p["what"],)) if x) for p in ps]
        out.append("")
    if osm:
        out += ["Maps", "Map data \u00a9 OpenStreetMap contributors, https://www.openstreetmap.org/copyright", ""]
    text = re.sub(r"[<>]", "", "\n".join(out)).strip()           # YouTube refuses both signs
    if mine:
        notes.append(f"{', '.join(s['name'] for s in mine)}: the user's own, under the licence they have. No credit was made up; if theirs asks for one, they add it")
    odd = sorted({f"{s['name']} ({s['text']})" for s in all_ if s["role"] == "music" and not s["mine"] and not s["lic"]["credit"] and s["lic"]["name"] not in ("CC0", "public domain")})
    if odd:
        notes.append(f"no credit line for {', '.join(odd)}: read on its page whether it asks for one")
    alike = sorted({s["name"] for s in all_ if s["lic"]["alike"] and not s["mine"]})
    if alike:
        notes.append(f"{', '.join(alike)}: share-alike (CC BY-SA). Music under a picture counts as an adaptation, so the film would have to carry the same licence: a CC BY or CC0 track is safer")
    blind = [p["address"] or p["what"][:80] for p in pics if not p["author"] or not p["address"]]
    if blind:
        notes.append(f"{len(blind)} picture(s) without a name or an address in CREDITS.md, add them there and run finish again: {', '.join(blind[:4])}{' ...' if len(blind) > 4 else ''}")
    if not (credits or "").strip() and not pics:
        notes.append("no CREDITS.md in the film's folder: this text credits the sound only. Write the pictures, maps and clips whose licence asks for a credit into it "
                     "(name, author, address, licence) and run finish again, or tell the user that they are missing")
    nc = [p["address"] or p["what"][:80] for p in pics if p["lic"]["bad"]]
    if nc:
        notes.append(f"{len(nc)} picture(s) whose licence is not for a monetised video ({', '.join(nc[:4])}{' ...' if len(nc) > 4 else ''}): tell the user, or take others")
    if len(text) > ROOM:
        notes.append(f"the text has {len(text)} characters and a YouTube description holds {ROOM}: the music stays in the description, the pictures go into a pinned comment or on a page linked there")
    return text, notes


def write(p, text, last=""):
    """DESCRIPTION.txt, new at every finish; no file when nothing needs a credit. What somebody else wrote into it is kept as DESCRIPTION.old.txt.
    -> the fingerprint of what stands there now, for the next finish"""
    p, mark = Path(p), lambda x: hashlib.sha1(x.encode("utf-8")).hexdigest()
    there = PP.text(p) if p.exists() else ""
    if text and text in there:                                   # as it was, perhaps with the user's own lines round it
        return last or mark(there)
    if there and mark(there) != last:
        p.replace(p.with_name("DESCRIPTION.old.txt"))
    elif there:
        p.unlink()
    if text:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    return mark(text + "\n") if text else ""
