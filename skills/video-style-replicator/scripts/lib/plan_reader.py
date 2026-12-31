"""plan_reader.py - a fresh reader reads the plan before anything is fetched or built (rules R5, R41, R11)

    a picture that does not say its sentence costs a line here, a search and a scene later, and another film after the render. Three rounds of one test film were lost on exactly that.

`page()` writes review/ASK_PLAN.md: every line of the voice beside the picture planned for it. Somebody who has not made the plan answers in review/ANSWERS_PLAN.md:
    id | MUST or small | what does not work | a better picture
`open_rows()` is asked by the plan step of run.py. A MUST is closed when its row of the plan says another picture, or by `- no-fault-plan ID: why` in review/DISMISSED.md. It is asked once a film;
once scenes are written the fresh reader of the stills (gatekeeper.before_filming) sees more than this one could."""
import hashlib
import json
import re
from pathlib import Path

SHOWS = ("type", "subject", "show", "text", "page", "world", "running", "reference_device")
ASK = """## What to ask

Read the voice from top to bottom once, then every row. You know nothing about this film but what stands here, like its viewer.

- **Sound off.** Would the picture alone tell this sentence, its noun, its year, its joke? "Nobody was fired" is not told by an office building.
- **Taken for something else.** Another shop, another year, the opposite ("he cut them back" over shelves full of discounts), an object of today in a story of 1971?
- **The same thing again and again.** One object, one ground or one kind of picture in several rows one after the other, or in a quarter of the film: say where another one has to come.
- **Can a camera see it?** "Success" cannot be filmed. Is it likely that this very picture exists, or that it can be put together from real things?
- **Numbers and names.** Does the picture carry the number that is said, in the order it is said? Who is this, which report is it?
- **Lazy.** Flat paper, notes or pages where the thing itself could stand; a picture that only repeats a word and adds nothing.

A better picture is one line and names a real thing: "the first shop front, 1971, with its old sign", not "something more fitting"."""
FUNNY = """## This channel amuses: read the plan for that too

Cover the pictures and read the voice alone, then the rows. Do not be kind.

- **It reports.** Facts one after another, nothing decided for "you"; fewer than two sentences a minute that cannot stand without their picture: `film | MUST`.
- **Holes.** Fewer than 3 amusing places a minute, fewer than 4 in the first 30 s, 30 s without one: name the seconds. No object that comes back changed, no place where all sound stops, every pause alike: `film | MUST`.
- **The voice tells the joke.** Funny without the picture: the words have to become plain. The caption or the next sentence explains it: that goes out. The voice must go on as if nothing had happened.
- **It only shows the noun.** What HAPPENS to the thing in the picture? A label or a camera move is nothing.
- **Late.** The picture that turns has to stand before the word that turns, unless it ends the beat after the voice.
- **It would fit any film** ("funny dog"), or the way is the same as in the beat before.
- **Out:** a private person or a victim as the joke, somebody shown doing what they did not do, a listener who believes something false while the true figure is not in the picture."""


def _json(f, default):
    try:
        return json.loads(Path(f).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _text(f):
    try:
        return Path(f).read_text(encoding="utf-8")
    except OSError:
        return ""


def plan(build):
    d = _json(Path(build) / "plan.json", [])
    return [s for s in (d.get("shots") or [] if isinstance(d, dict) else d) if isinstance(s, dict) and s.get("id")]


def prints(rows):
    return {str(r["id"]): hashlib.md5(json.dumps([r.get(k) for k in SHOWS], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10] for r in rows}


def spoken(build):
    """{id: (start, what the voice says)} by the clock of the film"""
    T = (_json(Path(build) / "timeline.json", {}) or {}).get("shots") or []
    return {str(t["id"]): (float(t.get("start") or 0), " ".join(str(t.get("line") or "").split())) for t in T if t.get("id")}


def section(text, name):
    m = re.search(rf"(?ms)^##\s+{re.escape(name)}\b[^\n]*\n(.*?)(?=^##\s|\Z)", text)
    return m[1].strip() if m else ""


def cell(x):
    return " ".join(str(x or "").replace("|", "/").split())


def page(job, build, style):
    """review/ASK_PLAN.md. -> how many rows"""
    job, rows, says = Path(job), plan(build), spoken(build)
    names = {str(d.get("id")): d.get("name") or "" for d in (_json(Path(style) / "style.json", {}) or {}).get("devices") or []}
    how = section(_text(Path(style) / "DNA.md"), "Word and picture")
    L = ["# A plan for a film, before anything is made", "",
         "Left what the voice says, right the picture somebody has planned for it. Nothing is searched, bought or built yet: every change is free now.", "", ASK, ""]
    if how:
        L += ["## How this channel puts pictures to words", "", how[:1800] + (" ..." if len(how) > 1800 else ""), ""]
    share = section(_text(Path(style) / "DNA.md"), "Common ground").partition("### In words")[2].strip()
    if share and "TODO" not in share:
        L += ["## What all its videos do", "", share[:1500], ""]
    if re.search(r"(?mi)^\W*humou?r:\s*(?!none)\S", section(_text(Path(style) / "DNA.md"), "Humour")):
        L += [FUNNY, ""]
    L += ["## The film", "", "| id | time | the voice | the picture | words on it | how |", "|---|---|---|---|---|---|"]
    for r in rows:
        i = str(r["id"])
        t, line = says.get(i, (None, r.get("line") or r.get("anchor") or ""))
        pg = r.get("page") if isinstance(r.get("page"), dict) else {}
        words = r.get("text") or ", ".join(map(str, pg.get("mark") or []))
        words = ", ".join(cell(w.get("text") if isinstance(w, dict) else w) for w in words) if isinstance(words, list) else cell(words)
        extra = "; ".join(x for x in (f"the words alone: {cell(r['alone'])}" if r.get("alone") else "", f"what happens: {cell(r['edit'])}" if r.get("edit") else "", f"running object: {cell(r['running'])}" if r.get("running") else "", f"seen before on purpose: {cell(r['again'])}" if r.get("again") else "") if x)
        L.append(f"| {i} | {'' if t is None else f'{int(t // 60)}:{t % 60:04.1f}'} | {cell(line)} | {cell(r.get('subject') or r.get('show'))}{f' ({extra})' if extra else ''} | {words} | "
                 f"{cell(names.get(str(r.get('reference_device'))) or r.get('new_effect') or r.get('type'))} |")
    L += ["", "## Your answer", "", f"Write `{(job / 'review' / 'ANSWERS_PLAN.md').as_posix()}`, nothing else. One line for each row that does not work, worst first:", "",
          "    id | MUST or small | what does not work | a better picture", "",
          "MUST = the viewer would not understand the sentence, or would understand something else. small = it works, another picture would be better (ten at most). Something about the whole film: `film | MUST | ... | ...`. No praise.",
          f"The last line, always: `READ {len(rows)} rows`."]
    (job / "review").mkdir(exist_ok=True)
    old = job / "review" / "ANSWERS_PLAN.md"
    if old.exists():
        old.replace(old.with_name("ANSWERS_PLAN_1.md"))
    (job / "review" / "ASK_PLAN.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (Path(build) / "plan_read.json").write_text(json.dumps(dict(rows=len(rows), prints=prints(rows)), indent=1), encoding="utf-8")
    return len(rows)


def said(job):
    return [dict(id=i, must=lv.upper() == "MUST", what=what, todo=todo) for i, lv, what, todo in
            re.findall(r"^\W*([\w-]+)\s*\|\s*(MUST|small)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*$", _text(Path(job) / "review" / "ANSWERS_PLAN.md"), re.M | re.I)]


def answered(job, asked):
    m = re.search(r"READ\s+(\d+)\s+rows", _text(Path(job) / "review" / "ANSWERS_PLAN.md"), re.I)
    return bool(m and int(m[1]) >= asked["rows"])


def open_rows(job, build, style, project):
    """what the plan step still waits for: [] when nothing"""
    rows = plan(build)
    if not rows or any((Path(project) / "build" / "shots").glob("*.json")):          # scenes are written: the reader of the stills judges them
        return []
    asked = _json(Path(build) / "plan_read.json", None)
    if not asked or not answered(job, asked) and set(asked["prints"]) != set(prints(rows)):       # another list of shots: the page is written again
        asked = dict(rows=page(job, build, style), prints=prints(rows))
    ask = (Path(job) / "review" / "ASK_PLAN.md").as_posix()
    if not answered(job, asked):
        return [f"a fresh reader has not read the plan. Give somebody who did not write it this one sentence, and go on with the material meanwhile: `Read {ask} and do what it says.` "
                f"(nobody there: read it yourself as its viewer, and answer it)"]
    now, dis = prints(rows), _text(Path(job) / "review" / "DISMISSED.md")
    changed = sum(now.get(i) != p for i, p in asked["prints"].items())
    out = []
    for x in said(job):
        if not x["must"] or re.search(rf"(?mi)^\W*no-fault-plan\s+{re.escape(x['id'])}\s*:\s*\S+(\s+\S+){{3,}}", dis):
            continue
        if x["id"] in asked["prints"] and now.get(x["id"]) != asked["prints"][x["id"]] or x["id"] not in asked["prints"] and changed >= 2:
            continue
        out.append(f"the reader of the plan, {x['id']}: {x['what']} -> {x['todo']}   (change its row in the plan, or `- no-fault-plan {x['id']}: why` in review/DISMISSED.md)")
    return out
