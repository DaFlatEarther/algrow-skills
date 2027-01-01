"""pack_parts.py - one source per effect: style/parts/<ID>.json. Everything else that is written about a kit is made from the parts.

    python analyze.py pack init  REAP --out style --name "Own name"    from the list reap/effects.md: the parts, the starter, the shared files
    python analyze.py pack merge STYLE [--reap REAP]                   the parts, the proofs and the review -> style.json, STYLE.md, BREAKDOWN.md, proof/PROOF.md,
                                                                       ASSETS.md, COMPARE.md, BACKLOG.md, pack/README.md, pack/index.html

The list, one line per effect (reap/effects.md):  D07 | post_opener | VIDEO_ID@0:12.0 | 11.0 | what it is, one line | main
A part, written by its builder (about 100 words):
    id, name, what, priority, moment "VIDEO_ID@4:12.3-4:15.6"                          from the list (reference {video, start, end, clip, clip_at}: the same moment, cut)
    box [x, y, w, h] as shares of the frame, or full_frame "why"                      where the effect is in that picture
    trigger, needs {footage, text, data, min_s}, not_when, call                       when a film uses it, and how
    look                                                                              2 or 3 sentences: layout, colours, font, how it enters, moves and leaves
    assets [{file, src, what}]                                                        [] when it is only type
    differs                                                                           what a viewer could still see, if anything; with verdict "cannot": why it cannot be made
The verdicts are the reviewer's (`run.py review`, lib/pack_verdicts.py), never the builder's.
Files somebody wrote by hand before are kept once in style/by_hand/. A kit without parts is left as it is."""
import hashlib
import json
import re
import shutil
from pathlib import Path

MARK = "made by `pack merge` from style/parts: change the part, not this file"
ID = re.compile(r"[A-Za-z]{1,3}\d{1,3}[a-z]?")
MOMENT = re.compile(r"(\S+)@(\d+(?::\d+)*(?:\.\d+)?)-(\d+(?::\d+)*(?:\.\d+)?)")
WHOLE = .8                                                # a box over this share of the frame measures the background, not the effect
LINE = re.compile(r"^\s*[-*]?\s*\**([A-Za-z][\w.-]*?)\**\s*:\s*\**(same|match|close|different|cannot)\b\**\s*[|:,.-]*\s*(.*)$", re.I)


def jload(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def text(p):
    p = Path(p)
    return p.read_text(encoding="utf-8-sig", errors="replace") if p.exists() else ""


def put(p, new):
    """write only what changed, so that no time stamp moves for nothing"""
    p = Path(p)
    if p.exists() and text(p) == new:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(new, encoding="utf-8", newline="\n")
    return True


def dump(x):
    return json.dumps(x, indent=1, ensure_ascii=False) + "\n"


# ------------------------------------------------------------------------------------------------------------- the list
def seconds(s):
    n = 0.0
    for x in str(s).split(":"):
        n = n * 60 + float(x)
    return round(n, 3)


def clock_time(s):
    """252.3 -> 4:12.3, the way the inventory and the parts write times"""
    s = round(float(s), 2)
    return f"{int(s // 60)}:{f'{s % 60:05.2f}'.rstrip('0').rstrip('.')}"


def moment(r):
    return f"{r['video']}@{clock_time(r['start'])}-{clock_time(r['end'])}"


def entry_errors(d):
    """what is wrong with the moment and the box of an effect, in words; [] when it can be measured"""
    out, m = [], MOMENT.fullmatch(str(d.get("moment") or "").strip())
    if not m:
        out.append('no "moment" ("VIDEO_ID@4:12.3-4:15.6", the exact seconds the effect plays)')
    elif seconds(m.group(3)) - seconds(m.group(2)) < .15:
        out.append(f"its moment {d['moment']} is shorter than 0.15 s")
    box, full = d.get("box"), str(d.get("full_frame") or "").strip()
    if full:
        return out + (['"full_frame" says in 3 words or more why the whole picture is the effect'] if len(full.split()) < 3 else [])
    if not isinstance(box, list) or len(box) != 4 or not all(isinstance(v, (int, float)) for v in box):
        out.append('no "box" ([x, y, w, h] round the effect itself, as shares of the frame) and no "full_frame" ("why the whole picture is the effect")')
    elif not all(0 <= v <= 1 for v in box) or box[0] + box[2] > 1.005 or box[1] + box[3] > 1.005 or min(box[2:]) < .01:
        out.append(f"its box {box} is not inside the frame (shares from 0 to 1)")
    elif box[2] * box[3] > WHOLE:
        out.append(f"its box covers {box[2] * box[3] * 100:.0f} % of the frame: draw it round the effect, or write \"full_frame\": \"why\"")
    return out


def list_file(reap):
    return Path(reap) / "effects.md"


def read_list(path):
    """-> ([{id, name, what, priority, reference, more}], [what is wrong with a line])"""
    out, bad = [], []
    v = {f"V{i}": q.get("id") for i, q in enumerate((jload(Path(path).parent / "start.json") or {}).get("videos") or [], 1)}      # V1 = the first video
    for n, x in enumerate(text(path).splitlines(), 1):
        c = [q.strip() for q in x.strip().strip("|").split("|")]
        if not x.strip() or x.lstrip().startswith("#") or len(c) < 2 or not ID.fullmatch(c[0]):
            continue
        i = c[0]
        ms = re.findall(r"([\w.-]+)@((?:\d+:){0,2}\d+(?:\.\d+)?)(?:\s*-\s*((?:\d+:){0,2}\d+(?:\.\d+)?))?", c[2] if len(c) > 2 else "")
        if not ms:
            bad.append(f"line {n}, {i}: no moment (VIDEO_ID@m:ss.s)")
            continue
        m = re.search(r"\d+(?:\.\d+)?", c[3]) if len(c) > 3 else None
        a = seconds(ms[0][1])
        length = seconds(ms[0][2]) - a if ms[0][2] else float(m.group()) if m else 4.0
        short = re.sub(r"[^a-z0-9]+", "_", c[1].lower()).strip("_") or "effect"
        if any(q["id"] == i for q in out):
            bad.append(f"line {n}: {i} is there twice")
            continue
        rank = next((q.lower() for q in c[4:] if q.lower() in ("main", "second")), "")
        what = next((q for q in c[4:] if q and q.lower() not in ("main", "second")), "") or ("" if not ms[0][2] or len(c) < 4 else c[3])
        out.append(dict(id=i, name=short if short.startswith(i.lower() + "_") else f"{i.lower()}_{short}", what=what, priority=rank or "second",
                        reference=dict(video=v.get(ms[0][0]) or ms[0][0], start=a, end=round(a + length, 3)), more=[f"{v.get(w) or w}@{t}" for w, t, _ in ms[1:]]))
    return out, bad


def read_line(line):
    """one line of the list alone (a line of BACKLOG.md holds the same cells) -> the effect, or None"""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "effects.md"
        f.write_text(line + "\n", encoding="utf-8")
        d = next(iter(read_list(f)[0]), None)
    if d:
        b = re.search(r"\|\s*box=(full|[\d.,]+)\s*$", line)
        d.update({} if not b else dict(full_frame="the whole picture changes") if b[1] == "full" else dict(box=[float(x) for x in b[1].split(",")]))
        d["moment"] = moment(d["reference"])
    return d


def list_line(d):
    """an effect as its line of the list, made from what the kit knows; None when nobody wrote its moment down"""
    r = d.get("reference") or {}
    if not r.get("video") or r.get("start") is None or r.get("end") is None:
        return None
    short = re.sub(rf"^{re.escape(d['id'])}_", "", str(d.get("name") or "effect"), flags=re.I)
    box = "box=" + ",".join(f"{v:g}" for v in d["box"]) if d.get("box") else "box=full" if d.get("full_frame") else ""
    return " | ".join([d["id"], short, ", ".join([moment(r), *map(str, d.get("more") or [])]), f"{float(r['end']) - float(r['start']):.4g}", cell(d.get("what")) or short.replace("_", " "),
                       "main" if str(d.get("priority", "")).lower() == "main" else "second", *([box] if box else [])])


# ------------------------------------------------------------------------------------------------------------ the parts
def old_words(md):
    """the four headings a builder used to write (parts/<ID>.md) -> look, assets, verdict, differs"""
    sec = {k.upper(): v.strip() for k, v in re.findall(r"(?ms)^##\s+(\w+)[^\n]*\n(.*?)(?=^##\s|\Z)", md)}
    plain = lambda s: re.sub(r"(?m)^#+ .*\n?", "", s or "").strip()
    out, rows = {}, [[c.strip() for c in x.split("|")] for x in sec.get("ASSETS", "").splitlines() if x.strip().startswith("-") and "|" in x]
    if plain(sec.get("BREAKDOWN")):
        out["look"] = plain(sec["BREAKDOWN"])
    if "ASSETS" in sec:
        out["assets"] = [dict(file=next(iter(re.findall(r"[\w-]+\.(?:png|jpe?g|webp|mp4|webm|svg)\b", " ".join(r[1:]))), ""), src=r[1], what=" ".join(r[2:])) for r in rows if len(r) > 2]
    m = next((LINE.match(x) for x in sec.get("PROOF", "").splitlines() if LINE.match(x)), None)
    if m:
        cells = [c.strip() for c in m.group(3).split("|")]
        out.update(verdict=m.group(2).lower(), differs=(cells[1] if len(cells) > 1 else cells[0]))
    return out


def read_parts(style, reap=None):
    """{id: the effect as its list line, its old style.json entry, its part and its old .md say it, the later one wins}, [problems]"""
    style, out, bad = Path(style), {}, []
    listed = []
    if reap and list_file(reap).exists():
        listed, bad = read_list(list_file(reap))
    old = {d["id"]: d for d in (jload(style / "style.json") or {}).get("devices", []) if d.get("id")}
    files = {f.stem: f for f in sorted((style / "parts").glob("*.json")) if ID.fullmatch(f.stem)}
    ids = list(dict.fromkeys([d["id"] for d in listed] + (list(old) if not listed else []) + list(files)))
    if not listed:                                       # no list to follow: D9 before D10
        ids.sort(key=lambda i: (re.sub(r"\d.*", "", i), int(re.search(r"\d+", i).group()) if re.search(r"\d", i) else 0, i))
    line = {d["id"]: d for d in listed}
    for i in ids:
        p = jload(files[i]) if i in files else {}
        if not isinstance(p, dict):
            bad.append(f"parts/{i}.json cannot be read: it is not valid JSON")
            p = {}
        d = {**old.get(i, {}), **line.get(i, {})}
        d.update({k: v for k, v in old_words(text(style / "parts" / f"{i}.md")).items() if v})
        d.update({k: v for k, v in p.items() if v not in (None, "", {}) or k == "assets"})
        ref = {**(old.get(i, {}).get("reference") or {}), **(line.get(i, {}).get("reference") or {}), **(p.get("reference") or {})}
        m = MOMENT.fullmatch(str(p.get("moment") or ("" if ref.get("video") else d.get("moment")) or "").strip())       # the builder corrected the seconds: the moment counts
        if m:
            a, was = seconds(m.group(2)), (p.get("reference") or {}).get("start")
            if isinstance(was, (int, float)) and isinstance(ref.get("clip_at"), (int, float)):
                ref["clip_at"] = round(max(0.0, ref["clip_at"] + a - was), 3)          # the clip was cut for the first moment
            ref.update(video=m.group(1), start=a, end=seconds(m.group(3)))
        elif all(ref.get(k) is not None for k in ("video", "start", "end")):
            m = MOMENT.fullmatch(str(old.get(i, {}).get("moment") or "").strip())      # the same seconds stay written as they were: a proof of version 4 hangs on it
            d["moment"] = m[0] if m and moment(dict(video=m[1], start=seconds(m[2]), end=seconds(m[3]))) == moment(ref) else moment(ref)
        d.update(id=i, reference=ref, name=d.get("name") or i.lower())
        out[i] = d
    return out, bad


def page(style, d):
    """the composition of an effect: pack/compositions/<name>.html, or the only page that starts with its id"""
    comps = Path(style) / "pack" / "compositions"
    for n in (f"{d.get('name')}.html", Path(str(d.get("template") or "")).name):
        if n and (comps / n).is_file():
            return comps / n
    f = [p for p in comps.glob("*.html") if re.match(re.escape(d["id"].lower()) + r"(?![a-z0-9])", p.stem.lower())]
    return f[0] if len(f) == 1 else comps / f"{d.get('name')}.html"


def lacks(d):
    """the fields of a part a film cannot do without"""
    miss = [k for k in ("trigger", "not_when", "call") if not str(d.get(k) or "").strip() or "TODO" in str(d.get(k))]
    if not d.get("needs"):
        miss.append("needs")
    if len(str(d.get("look") or "").split()) < 10:
        miss.append("look (2 or 3 sentences)")
    if "assets" not in d:
        miss.append("assets ([] when it is only type)")
    return miss


def reviews(style):
    """{id: (verdict, what differs, where it is written)}: the reviewer's rounds (style/review/round-N), else the lines of an older kit
    (parts/review*.md, the last round of COMPARE.md)"""
    import own_effects
    import pack_verdicts
    return {**in_words(style), **{i: (v["verdict"], v["note"], v["round"]) for i, v in pack_verdicts.verdicts(style)[0].items()},
            **{i: ("own" if v[0] else "different", v[1], v[3]) for i, v in own_effects.verdicts(style)[0].items()}}


def in_words(style):
    """the verdicts of an older kit, written as lines and not on the sheets of a round"""
    style, out = Path(style), {}

    def says(m):                                         # what matches | what differs | the seconds
        c = [q.strip() for q in m.group(3).split("|")]
        return c[1] if len(c) > 2 else " ".join(c)
    for f in sorted((style / "parts").glob("review*.md")):
        for x in text(f).splitlines():
            m = LINE.match(x)
            if m:
                out[m.group(1)] = (m.group(2).lower(), says(m), f.name)
    old = text(style / "COMPARE.md")                     # written by hand in an older kit: its second round was the last word
    old = old if MARK not in old else text(style / "by_hand" / "COMPARE.md")
    last = re.split(r"(?im)^##\s+Round\s+[2-9]\b.*$", old)
    for x in (last[-1] if len(last) > 1 else old if not out else "").splitlines():
        m = LINE.match(x)
        if m:
            c = [q.strip() for q in m.group(3).split("|")]
            out[m.group(1)] = (m.group(2).lower(), c[3] if len(c) == 4 else says(m), "COMPARE.md")
    return out


# --------------------------------------------------------------------------------------- the proof of an effect, as it is now
# (the names of lib/pack_verdicts.py: load, current, source)
_seen, _changed = {}, [lambda p: Path(p).stat().st_mtime if Path(p).exists() else 0.0]


def remember(seen, changed):
    """run.py keeps between its runs which page was filmed, and when the content of a file last changed"""
    global _seen
    _seen = seen
    _changed[0] = changed


load = jload


def looks(f):
    """what a page draws: without its comments and its spacing. Words about a page are no reason to film it again"""
    t = re.sub(r"<!--.*?-->|(?m:^[ \t]*//[^\n]*$)", "", text(f), flags=re.S)
    return hashlib.sha1(re.sub(r"\s+", " ", t).strip().encode()).hexdigest()


def same_page(f, was, at):
    """is a proof (the page's sha1 when it was made, else its time) still of the page as it is now?"""
    if not was:
        return at >= _changed[0](f) - 1
    if was == sha(f):
        _seen[was] = looks(f)
        return True
    return _seen.get(was) == looks(f)


def strip(style, i):
    f = Path(style) / "proof" / i
    return next((p for p in (f / "strip.jpg", f / "side_by_side.mp4", Path(style) / "look" / f"{i}_strip.jpg") if p.exists()), None)


def filmed(style, d):
    """"" or what is missing: the clip of the page as it is now, and its strip beside the reference"""
    f, pg = Path(style) / "proof" / d["id"], page(style, d)
    clip = f / "ours" / "clip.mp4"
    if not clip.exists():
        return "not filmed yet"
    was = [x for x in ((jload(p) or {}).get("scene_sha1") for p in (f / "ours" / "clip.json", f / "measured.json") if p.exists()) if x]
    if not (any(same_page(pg, x, 0) for x in was) if was else same_page(pg, None, clip.stat().st_mtime)):
        return "its page changed after it was filmed"
    return "" if strip(style, d["id"]) else "no strip beside its reference (proof/<ID>/strip.jpg)"


def version4(style, d):
    """the mark of a proof of version 4 (page, moment and box): while it is the one in proof.json, that proof still counts"""
    f = page(style, d)
    return hashlib.sha1((f.read_bytes() if f.is_file() else b"") + json.dumps([1, d.get("moment"), d.get("box"), d.get("full_frame"), bool(d.get("same_words"))]).encode()).hexdigest()[:16]


def current(style, d):
    """the proof of an effect when it still counts, else None: {print: changes when the picture, the moment or the box does; off: bars a reviewer
    accepts in words (proof.json of `compare.py prove`); hints: what prove.py measured}"""
    if filmed(style, d):
        return None
    f = Path(style) / "proof" / d["id"]
    p, m = jload(f / "proof.json") or {}, jload(f / "measured.json") or {}
    key = json.dumps([d.get("moment"), d.get("box"), d.get("full_frame")]) + looks(page(style, d))
    v4 = version4(style, d)
    return dict(id=d["id"], print=v4 if p.get("print") == v4 else hashlib.sha1(key.encode()).hexdigest()[:16], off=p.get("off") or [], timed=p.get("timed", True), full_frame=d.get("full_frame") if p else None, hints=(m.get("diffs") or [])[:3])


def source(style, reap, d):
    """(file, from, to) of the moment in the reference: the clip its part names, what its proof was measured on, or the whole video"""
    style, reap, r = Path(style), Path(reap), d.get("reference") or {}
    n = float(r["end"]) - float(r["start"]) if r.get("end") is not None and r.get("start") is not None else float(d.get("duration_s") or 3)
    m = (jload(style / "proof" / d["id"] / "measured.json") or {}).get("reference") or {}
    if m.get("file") and Path(m["file"]).is_file():
        return Path(m["file"]), float(m.get("at") or 0), float(m.get("at") or 0) + n
    for root in (style.parent, reap.parent, Path()):
        if r.get("clip") and (root / r["clip"]).is_file():
            return root / r["clip"], float(r.get("clip_at") or 0), float(r.get("clip_at") or 0) + n
    if (reap / "hd" / f"{d['id']}.mp4").is_file():
        return reap / "hd" / f"{d['id']}.mp4", 0.0, n
    import pack_review
    got = pack_review.moment(style, d["id"], reap.parent)
    if got:
        return got
    for f in [*reap.glob("*/*.mp4"), *(reap.parent / "ref").rglob("*.mp4")]:
        if r.get("video") and f.stem == r["video"]:
            return f, float(r["start"]), float(r["end"])
    return None


def measured(style, i):
    return jload(Path(style) / "proof" / i / "measured.json") or {}


def sha(p):
    return hashlib.sha1(Path(p).read_bytes()).hexdigest() if Path(p).is_file() else ""


# ------------------------------------------------------------------------------------------------------------- the start
def exact(part, at):
    """the reference of a new part, moved to its exact seconds"""
    m = MOMENT.fullmatch(part.get("moment") or "")
    r = dict(part["reference"], clip_at=at.get(part["id"], part["reference"].get("clip_at", 1.0)))
    return dict(r, video=m.group(1), start=seconds(m.group(2)), end=seconds(m.group(3))) if m else r


def new_part(i, name, what, priority, ref, more=(), box=None, full_frame=""):
    """the empty part of an effect: its builder fills the rest"""
    ref = dict(ref, clip=f"reap/hd/{i}.mp4", clip_at=round(min(1.0, float(ref["start"])), 3)) if not ref.get("clip") else ref
    return dict(id=i, name=name, what=what, priority=priority, moment=moment(ref), box=box, full_frame=full_frame, reference=ref, **({"more": more} if more else {}),
                trigger="", needs=dict(footage="", text="", data="", min_s=None), not_when="", call="", look="", sound="", assets=[], differs="")


def list_changed(style, reap):
    """the list was corrected after the parts were made -> ([ids whose seconds are other ones now], [ids that are no longer listed]).
    Only parts nobody has worked on: what a builder wrote is never touched, and its own `moment` counts"""
    now = {d["id"]: moment(d["reference"]) for d in read_list(list_file(reap))[0]} if reap and list_file(reap).exists() else {}
    other, gone = [], []
    for f in sorted((Path(style) / "parts").glob("*.json")) if now else []:
        p = jload(f)
        if not (ID.fullmatch(f.stem) and isinstance(p, dict)) or any(p.get(k) for k in ("trigger", "call", "look", "origin", "from_film")) or page(style, p).is_file():
            continue
        if f.stem not in now:
            gone.append(f.stem)
        elif p.get("listed") and now[f.stem] != p["listed"]:        # a kit made before this was written down: nobody can tell
            other.append(f.stem)
    return other, gone


def init(a):
    """a kit from the list alone: nothing here needs a sweep, an inventory or a report. Run again after a change in the list: new lines are added, corrected seconds
    go into the parts nobody has worked on, and the empty parts of lines that are gone go to parts/out"""
    import drawn_mode
    import style_pack as SP
    reap, out = Path(a.reap), Path(a.out)
    listed, bad = read_list(list_file(reap))
    for x in bad:
        print(f"effects.md {x}")
    if not listed:
        raise SystemExit(f"{list_file(reap)} lists no effect: one line each, `D07 | post_opener | VIDEO_ID@0:12.0 | 11.0 | what it is | main`")
    for d in ("pack/compositions", "pack/assets", "pack/devices", "parts", "proof", "stills"):
        (out / d).mkdir(parents=True, exist_ok=True)
    rep, merged = jload(reap / "style_report.json") or {}, (jload(reap / "merged.json") or {}).get("summary", {})
    picks, st, col = jload(reap / "picks.json") or {}, jload(out / "style.json") or {}, rep.get("colours") or {}
    new = dict(name=a.name or "style", source=picks.get("url"), videos=sorted({d["reference"]["video"] for d in listed}), studied_min=rep.get("studied_min"),
               pace=rep.get("pace") or merged.get("pace"), mix=rep.get("mix"), footage_moves=rep.get("footage_moves"), camera_path=merged.get("camera_path"),
               camera_moves=merged.get("camera_moves"),
               palette=dict(accents=[c["hex"] for c in col.get("accents", [])] or ["#f2b544"], backgrounds=[c["hex"] for c in col.get("common_backgrounds", [])] or ["#101010"], text="#ffffff"),
               fonts=dict(title="Inter", body="Inter", note="the starting value: put the real ones into pack/devices/kit.json"), devices=[])
    st = {**{k: v for k, v in new.items() if v not in (None, "")}, **{k: v for k, v in st.items() if v not in (None, "", [], {})}}
    added, found = [], jload(reap / "moments.json") or {}            # `channel moments`: the exact seconds, a proposal for the box
    found = {i: {k: v for k, v in (q if isinstance(q, dict) else {}).items() if k in ("moment", "box", "full_frame") and v} for i, q in found.items()}
    at = {i: q["clip_at"] for i, q in (jload(reap / "moments.json") or {}).items() if isinstance(q, dict) and isinstance(q.get("clip_at"), (int, float))}
    other, gone = list_changed(out, reap)
    for i in gone:
        (out / "parts" / "out").mkdir(exist_ok=True)
        (out / "parts" / f"{i}.json").replace(out / "parts" / "out" / f"{i}.json")
    for d in listed:
        f = out / "parts" / f"{d['id']}.json"
        if not f.exists() and any(x.get("id") == d["id"] and page(out, x).is_file() for x in st.get("devices") or []):
            continue                                                     # finished before there were parts: style.json says all of it
        if f.exists() and d["id"] not in other:
            part = jload(f)                                          # what its builder wrote stays; an empty place is filled
            if part and part.get("reference") and found.get(d["id"]) and not part.get("box") and not part.get("full_frame"):
                part.update(found[d["id"]])
                part["reference"] = exact(part, at)
                put(f, dump(part))
            continue
        r = dict(d["reference"], clip=f"reap/hd/{d['id']}.mp4", clip_at=at.get(d["id"], 1.0))
        part = new_part(d["id"], d["name"], d["what"], d["priority"], r, d["more"])
        part.update(found.get(d["id"], {}), listed=moment(d["reference"]))
        part["reference"] = exact(part, at)
        put(f, dump(part))
        if d["id"] not in other:
            added.append(d["id"])
    if not (out / "camera.json").exists():
        put(out / "camera.json", dump(SP.camera_stub(reap, merged)))
    if not (out / "sfx_map.json").exists():
        put(out / "sfx_map.json", dump(dict(events={}, music_bed=dict(kind="TODO: what kind of track, its pulse, how loud under the voice (analyze.py sound)"))))
    put(out / "style.json", dump(st))
    drawn = drawn_mode.of(out, reap) == "drawn"
    SP.starter(out, st, reap, drawn)
    if drawn:
        drawn_mode.starter(out, reap)
    if not (out / "pack" / "theme.css").exists():
        SP.write_theme(out, st)
    s = merge(out, reap)
    print(f"kit -> {out}: {len(listed)} effects in the list, {len(added)} new parts{' (' + ', '.join(added[:12]) + (' ...' if len(added) > 12 else '') + ')' if added else ''}. "
          + (f"New seconds from the list: {', '.join(other)}. " if other else "") + (f"No longer in the list, moved to parts/out: {', '.join(gone)}. " if gone else "")
          + (f"Next: `drawn.py study` on the channel, write toon/look.json (line, colours, shadow, light, `\"hero\"`, `\"measured\"`), draw L01 and the hero first and lay that still beside theirs (`drawn.py beside`), show the user, then each builder draws toon/shots/<name>.js and writes parts/<ID>.json (BUILDER.md). " if drawn else
             "Next: correct pack/devices/kit.json, then each builder writes parts/<ID>.json and its page. ") + f"{len(s['open'])} still to build{_asked(out, s['open'], st)}.")


def _asked(out, open_, st):
    """the list may hold more than the job wants (run.py start --effects 14): those that carry the channel come first, the others may wait"""
    n = str((jload(Path(out).parent / "RUN.json") or {}).get("effects") or "")
    left = int(n) - (len(st["devices"]) - len(open_)) if n.isdigit() else len(open_)
    return f" ({n} are asked for: the most used ones first, {len(open_) - left} may wait)" if 0 < left < len(open_) else ""


# ------------------------------------------------------------------------------------------------------------- the merge
def sheet_words(st, D, rv, name):
    p, cp = st.get("pace") or {}, st.get("camera_path") or {}
    L = [f"# STYLE: {name}", f"<!-- {MARK} -->", "", "The channel as a whole is in DNA.md, every effect in BREAKDOWN.md, how to call one in pack/README.md.", "", "## Pace"]
    L += [f"- median shot {p.get('median_shot_s')} s (10 % under {p.get('p10_s')}, 10 % over {p.get('p90_s')}), {p.get('cuts_per_min')} cuts a minute"] if p.get("median_shot_s") else ["- see DNA.md"]
    L += ["", "## Camera"]
    push = (cp.get("push_pct_s") or {}).get("median")
    L += [f"- pushes in on {100 * (cp.get('push_share') or 0):.0f} % of the shots ({push} % a second), pulls out on {100 * (cp.get('pull_share') or 0):.0f} %, held on {100 * (cp.get('hold_share') or 0):.0f} %"] if push else ["- see DNA.md and camera.json"]
    pal = st.get("palette") or {}
    flat = lambda v: ", ".join(map(str, v.values() if isinstance(v, dict) else [v] if isinstance(v, str) else v or []))
    L += ["", "## Colours and type", f"- accents {flat(pal.get('accents'))}; grounds {flat(pal.get('backgrounds'))}; text {pal.get('text')}"]
    L += [f"- {r}: {v.get('font')}" + "".join(f", {v[k]}" for k in ("weight", "case", "colour", "effect") if v.get(k) not in (None, "")) for r, v in (st.get("type_roles") or {}).items() if isinstance(v, dict)]
    say = lambda d: ("cannot be made", d.get("differs") or "") if d.get("verdict") == "cannot" else rv.get(d["id"]) or ("not judged yet", d.get("differs") or "", "")
    near = [d for d in D if d.get("verdict") != "cannot"]
    L += ["", "## Feasibility: what will match and what will not", f"{len(near)} of {len(D)} effects are rebuilt. What a viewer could still see:", "", "| ID | effect | verdict | what differs |", "|---|---|---|---|"]
    L += [f"| {d['id']} | {cell(d.get('what') or d['name'])} | {say(d)[0]} | {cell(say(d)[1] or d.get('differs')) or 'nothing'} |" for d in D]
    return "\n".join(L) + "\n"


def cell(x):
    return re.sub(r"\s*\n\s*", " ", str(x or "")).replace("|", "/").strip()


def needs_words(n):
    return "; ".join(f"{k}: {v}" for k, v in n.items() if v not in (None, "", "none")) if isinstance(n, dict) else str(n or "")


def type_roles(style, st):
    """font roles from pack/devices/kit.json when nobody wrote them in style.json"""
    have = {r: v for r, v in (st.get("type_roles") or {}).items() if isinstance(v, dict) and v.get("font") not in (None, "", "TODO") and "TODO" not in json.dumps(v)}
    kit = jload(Path(style) / "pack" / "devices" / "kit.json") or {}
    for role, f in (kit.get("fonts") or {}).items():
        if role not in have and f:
            have[role] = dict(font=re.sub(r"[-_ ]?(VF|Variable|Regular|\[.*\])$", "", Path(str(f)).stem), file=f, colour=(kit.get("colours") or {}).get("text"))
    return have


PAGES = ("style.json", "STYLE.md", "BREAKDOWN.md", "proof/PROOF.md", "ASSETS.md", "COMPARE.md", "BACKLOG.md", "pack/README.md", "pack/index.html", "pack/theme.css")


def merge(style, reap=None):
    """all pages of the kit or none: when it stops half way, the pages of before stand again, so that a kit in use stays usable"""
    before = {f: f.read_bytes() if f.is_file() else None for f in (Path(style) / n for n in PAGES)}
    try:
        return write_pages(style, reap)
    except BaseException:
        for f, b in before.items():
            if b is None:
                f.unlink(missing_ok=True)
            elif not f.is_file() or f.read_bytes() != b:
                f.write_bytes(b)
        raise


def by_hand(style, i, name):
    """what an older kit's own page says about an effect that has no part: its section of BREAKDOWN.md, its lines of ASSETS.md"""
    if (style / "parts" / f"{i}.json").is_file():
        return []
    old = style / "by_hand" / name
    t = text(old if old.exists() else style / name)
    if MARK in t:
        return []
    if name == "ASSETS.md":
        return re.findall(rf"(?m)^- {re.escape(i)}:.*$", t)
    m = re.search(rf"(?ms)^### {re.escape(i)}\b.*?(?=^#|\Z)", t)
    return [m[0].rstrip(), ""] if m else []


def write_pages(style, reap=None):
    """-> {effects, open: [ids without a page], lacks: {id: [fields]}, bad: [...], changed: [files]}"""
    import drawn_mode
    import own_effects
    import style_pack as SP
    style = Path(style)
    needed = drawn_mode.lacks if drawn_mode.of(style) == "drawn" else lacks
    if reap is None:
        reap = style.parent / "reap"
    if not any((style / "parts").glob("*.json")):
        raise SystemExit(f"{style / 'parts'} holds no <ID>.json: this kit was written by hand and stays as it is (`pack init` makes the parts from the list)")
    parts, bad = read_parts(style, reap)
    st, rv, changed = jload(style / "style.json") or {}, reviews(style), []
    D, open_, lack = [], [], {}
    mins = float(st.get("studied_min") or 0)
    for i, d in parts.items():
        f, r = page(style, d), d.get("reference") or {}
        d["name"], d["template"] = f.stem, f"compositions/{f.name}"
        clip = jload(style / "proof" / i / "ours" / "clip.json") or {}
        if r.get("start") is not None and r.get("end") is not None:
            d["duration_s"] = round(float(r["end"]) - float(r["start"]), 2)
        d.setdefault("duration_s", clip.get("dur_s") or 3.0)
        d.setdefault("per_min", round((1 + len(d.get("more") or [])) / mins, 3) if mins else None)
        d.setdefault("source", "seen on frames")
        d.setdefault("kind", "graphic")
        d.setdefault("looks_like", d.get("what") or d["name"])
        d.setdefault("videos", len({r.get("video"), *(m.split("@")[0] for m in d.get("more") or [])} - {None}))
        m = measured(style, i)
        if m.get("diffs"):
            d["measured"] = m["diffs"][:3]
        if not f.is_file() and d.get("verdict") != "cannot":
            open_.append(i)
        elif d.get("verdict") != "cannot" and needed(d):
            lack[i] = needed(d)
        D.append(d)

    def save(name, new):
        p = style / name
        now = text(p)
        if now and MARK not in now and p.suffix in (".md", ".html") and not re.search(r"Demo reel of the style pack|Every number here is measured; every device was", now):
            keep = style / "by_hand" / Path(name).name
            if not keep.exists():
                keep.parent.mkdir(exist_ok=True)
                shutil.copy2(p, keep)
        if put(p, new):
            changed.append(name)
    roles = type_roles(style, st)
    st = {**st, "devices": [{k: v for k, v in d.items() if k not in ("more", "assets", "look", "variables", "verdict") and v not in (None, "")} for d in D], **({"type_roles": roles} if roles else {})}
    if not roles:
        st.pop("type_roles", None)
    if "TODO" in json.dumps(st.get("fonts") or {}):
        st["fonts"]["note"] = "see pack/devices/kit.json"
    save("style.json", dump(st))
    head = lambda t: [f"# {t}", f"<!-- {MARK} -->", ""]
    save("STYLE.md", sheet_words(st, D, rv, st.get("name") or "style"))
    B, P, A, C, R, Q = (head(t) for t in ("BREAKDOWN: every effect, from frames", "PROOF: ours beside the reference", "ASSETS: where every picture comes from", "COMPARE: the review by eyes that did not build it",
                                           f"{st.get('name') or 'style'}: the effects", "BACKLOG: what is not in the kit"))
    R += ["Shared parts and values: devices/common.py and devices/kit.json. A film may use an effect only when its trigger, needs and not-when allow it.", "",
          "| ID | Call | When | Needs | Not when | Reference moment | Proof |", "|---|---|---|---|---|---|---|"]
    for d in D:
        i, r, m = d["id"], d.get("reference") or {}, measured(style, d["id"])
        at = f"{r.get('video')}@{int(float(r.get('start') or 0) // 60)}:{float(r.get('start') or 0) % 60:04.1f}, {d['duration_s']:g} s" if r.get("video") else "-"
        if own_effects.is_own(d):                                # nobody shall take it for an effect of the channel
            at = own_effects.about(d)
        if d.get("verdict") == "cannot":
            Q.append(f"- {i}: cannot be made: {cell(d.get('differs'))}")
            continue
        if i in open_:
            Q.append(f"- {i}: not built yet" + (" | " + list_line(d).split(" | ", 1)[1] if list_line(d) else ""))
            continue
        B += by_hand(style, i, "BREAKDOWN.md") or [f"### {i} {d['name']}", f"{cell(d.get('what'))}. Reference: {at}.", f"Trigger: {cell(d.get('trigger'))}", str(d.get("look") or "").strip(), *([f"Sound: {cell(d['sound'])}"] if d.get("sound") else []), ""]
        v = rv.get(i)
        P.append(f"- {i}: {v[0] if v else 'not judged yet'} | {cell(v[1] if v else d.get('differs')) or 'nothing'} | measured: {'; '.join(m.get('diffs') or []) or 'nothing'}")
        A += by_hand(style, i, "ASSETS.md") or [f"- {i}: real | {cell(x.get('src') or x.get('file'))} | {cell(x.get('file'))} {cell(x.get('what'))}" for x in d.get("assets") or [] if isinstance(x, dict)] or [f"- {i}: procedural | text only | title and type"]
        C.append(f"- {i}: {v[0]} | {cell(v[1]) or 'nothing'}" if v else f"- {i}: not reviewed yet")
        R.append(f"| {i} | `{cell(d.get('call'))}` | {cell(d.get('trigger'))} | {cell(needs_words(d.get('needs')))} | {cell(d.get('not_when'))} | {at} | {(v or ['not judged yet'])[0]} |")
    for n, L in (("BREAKDOWN.md", B), ("proof/PROOF.md", P), ("ASSETS.md", A), ("COMPARE.md", C), ("pack/README.md", R), ("BACKLOG.md", Q)):
        save(n, "\n".join(L).rstrip() + "\n")
    built = [d for d in st["devices"] if d["id"] not in open_ and d.get("verdict") != "cannot"]
    idx = text(style / "pack" / "index.html")
    if built and (not idx or MARK in idx or "Demo reel of the style pack" in idx):
        save("pack/index.html", SP.demo_page({**st, "devices": built}).replace("<!doctype html>\n", f"<!doctype html>\n<!-- {MARK} -->\n", 1))
    if (style / "pack" / "theme.css").exists() and roles:
        SP.add_font_roles(style, st)
    return dict(effects=len(D), open=open_, lacks=lack, bad=bad, changed=changed, reviewed=sum(d["id"] in rv for d in D))


def cmd_merge(a):
    s = merge(a.style, a.reap)
    print(f"{s['effects']} effects merged, {s['reviewed']} reviewed; written: {', '.join(s['changed']) or 'nothing changed'}")
    for x in s["bad"]:
        print(f"  {x}")
    if s["open"]:
        print(f"  not built yet ({len(s['open'])}): {', '.join(s['open'])}")
    for i, k in s["lacks"].items():
        print(f"  parts/{i}.json lacks: {', '.join(k)}")
