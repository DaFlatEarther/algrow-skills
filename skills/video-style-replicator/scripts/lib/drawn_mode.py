"""drawn_mode.py - channels that are DRAWN: which mode a job is in, what the kit of such a channel holds, when its film is right. Used by run.py, drawn.py, pack_gates.py.

The mode, the first that is there:
    1. the user's word       style/mode.json, `run.py mode drawn|normal --said "their words"`
    2. DNA.md, ## Materials  `- drawn: 95 %`   60 % or more = a drawn channel, 1 to 59 % = mixed (the normal way; the drawn mode for its drawn parts only)
    3. nothing written yet   reap/drawn.json (lib/drawn_look.py) only proposes, it never decides
A channel without the line, the word and the proposal is not touched by anything here.

The variant "drawn people in 3D sets" (sets3d): a drawn channel whose DNA.md also has `- 3d: 90 %`, 40 % or more = share of the time in places that are really modelled in 3D; or the user's word,
`run.py mode drawn --sets 3d`. Same kit, same plan, same gates; the places are three.js sets and scripts/toon3d.py films, not toon.py.

The kit of a drawn channel: the list, the parts, the clips, the review and the reel are those of every kit. What is in it is another thing: see KINDS. The files lie in
style/toon/ (look.json, fonts/, cast/, sets/, shots/<id>.js = one demo each), a folder toon.py can film.
The film of a drawn channel: STEPS["drawn"] of run.py. No footage, no ASSETS.md; the plan says for every sentence who does what where, and the checks look at drawings."""
import colorsys
import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path

DRAWN = 60                                                  # % of the time that makes a channel a drawn one
SETS3D = 40                                                 # % of the time in places built in 3D that makes a drawn channel "drawn people in 3D sets"
# letter of the id: (kind, how many a kit has at least, how many are usual, what it is)
KINDS = {
    "L": ("look", 1, "2 or 3", "line, colours, hatching, grain, light; and what the picture becomes at night or in bad years"),
    "C": ("cast", 3, "4 to 6", "OUR hero, OUR second character, one maker of passers-by, an animal: how such people are built, walk and look"),
    "S": ("set", 4, "5 or 6", "kinds of places: a street in perspective, a room with a counter, a table from above, an empty stage, an open landscape"),
    "P": ("prop", 1, "1 or 2", "a sheet of things in the channel's manner: what is held, stacked, sold, driven"),
    "A": ("move", 4, "5 or 6", "acting: a walk, showing something, a look between two, a fall, a reaction of the crowd, somebody thrown out"),
    "J": ("joke", 3, "4 or 5", "kinds of jokes: how the picture goes one step further than the words"),
    "T": ("transition", 1, "2 or 3", "how one place becomes the next"),
    "K": ("camera", 1, "1 or 2", "what the camera does in a set"),
    "N": ("sign", 1, "1 or 2", "the number sign and other things that stay or come back"),
}
NAMES = {k: letter for letter, (k, *_) in KINDS.items()}
MUST = "LCSA"                                               # a channel can do without the others: `- no jokes: why` in DNA.md
OURS = ("cast", "joke", "sign")                             # these say what makes them ours
HEADS = ("Materials", "Line", "Cast", "Worlds", "Pace", "Jokes", "Returning", "Camera", "Scenes", "Never")
STILL = re.compile(r"(?i)^\W*(?:he|she|they|it|the hero|hero|\w+)?\s*(?:is |are |just )?(?:stands?|standing|talks?|talking|looks?|looking|waits?|waiting|sits?|sitting|smiles?|smiling|appears?|is there|idle)\b[\w\s,]{0,24}$")
# what the check of a drawn film can find -> what it means. ALWAYS: never left to the eye alone
CHECKS = {"error": "the page threw an error, or a picture depends on more than its time", "empty": "a picture with nothing in it, or nearly white", "dead": "nothing moves for 1.5 s",
          "flash": "one picture unlike its neighbours", "eye-out": "an iris outside its white, a white outside its head", "foot-slide": "a foot on the floor that slides", "foot-float": "feet off the floor, or no shadow",
          "arm-stretch": "an arm that gets longer or shorter", "text-out": "lettering over the edge of its board, or mirrored", "hero-lost": "the hero too small, covered, or in the colour of what is behind",
          "face-covered": "something lies over a face by accident", "slow": "a picture takes too long to draw"}
ALWAYS = ("error", "empty", "dead")
EYE = ("eye-out", "foot-slide", "foot-float", "arm-stretch", "text-out", "hero-lost", "face-covered")


def text(p):
    p = Path(p)
    return p.read_text(encoding="utf-8-sig", errors="replace") if p.is_file() else ""


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def dump(p, x):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(x, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def section(t, head):
    m = re.search(rf"(?mis)^##\s+{re.escape(head)}\b[^\n]*\n(.*?)(?=^##\s|\Z)", t)
    return m[1] if m else ""


def number(t, name):
    """`- jokes: 8 a minute` -> 8.0 (a range gives its middle), None when it is not there"""
    m = re.search(rf"(?mi)^\s*[-*]\s*{name}\s*:\s*([^\n]+)", t)
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\([^)]*\)", "", m[1]))][:2] if m else []
    return sum(n) / len(n) if n else 0.0 if m and re.match(r"\s*(?:none|no)\b", m[1], re.I) else None


# ------------------------------------------------------------------------------------------------------------- the mode
def share(style):
    """% of the time that is drawn, from DNA.md; None when nobody wrote it"""
    return number(section(text(Path(style) / "DNA.md"), "Materials"), "drawn")


def word(style):
    return jload(Path(style) / "mode.json") or {}


def of(style, reap=None):
    """-> "drawn" | "mixed" | "" """
    w, s = word(style), share(style)
    if w.get("mode") in ("drawn", "normal"):
        return "drawn" if w["mode"] == "drawn" else "mixed" if s else ""
    return "" if not s else "drawn" if s >= DRAWN else "mixed"


def sets3d(style):
    """drawn people in places that are really 3D? The user's word, else `- 3d: NN %` in DNA.md. Only ever true for a drawn channel (rule R21)"""
    if of(style) != "drawn":
        return False
    w = word(style).get("sets")
    return w == "3d" if w else (number(section(text(Path(style) / "DNA.md"), "Materials"), "3d") or 0) >= SETS3D


def maker(style):
    """the script that films this kind of channel"""
    return "toon3d.py" if sets3d(style) else "toon.py"


def say(style, mode, words="", sets=""):
    """the user's word into the kit"""
    dump(Path(style) / "mode.json", dict(mode=mode, said=words, at=dt.datetime.now().isoformat(timespec="seconds"), **({"sets": sets} if sets else {})))


def proposed(style, reap):
    """the pictures look drawn and neither DNA.md nor the user has said a word"""
    m = jload(Path(reap) / "drawn.json") or {}
    return m if m.get("says") in ("drawn", "people") and share(style) is None and not word(style) else {}


def line(style, reap=None):
    """the mode in one line; "" for a channel nobody calls drawn"""
    mode, s, w = of(style), share(style), word(style)
    why = f'the user: "{w["said"]}"' if w.get("mode") and w.get("said") else "the user's word" if w.get("mode") else f"DNA.md: drawn {s:.0f} %" if s else ""
    if mode == "drawn" and sets3d(style):
        return (f"Mode: DRAWN ANIMATION, DRAWN PEOPLE IN 3D SETS ({why}). Kit and film follow references/drawn-animation.md, section 9 for the sets, the light and the commands (toon3d.py): "
                "no footage, every sentence gets its own drawn idea")
    if mode == "drawn":
        return f"Mode: DRAWN ANIMATION ({why}). Kit and film follow references/drawn-animation.md: no footage, every sentence gets its own drawn idea"
    if mode == "mixed":
        return f"Mode: normal, with drawn parts ({why}). Footage, pages and cards as always; references/drawn-animation.md for the drawn parts only"
    if w.get("mode") == "normal":
        return f"Mode: normal ({why})"
    p = proposed(style, reap) if reap else {}
    if p.get("says") == "people":
        return (f"Mode: not decided. {p['people']} % of the first pictures hold drawn figures (drawn.jpg). Write under Materials in DNA.md `- drawn: NN %`, and `- 3d: NN %` when the places behind them are built in 3D; "
                "or `run.py mode normal --said \"...\"`")
    return f"Mode: not decided. {p['ink']} % of the first pictures look drawn (drawn.jpg): write `- drawn: NN %` under Materials in DNA.md, or `run.py mode normal --said \"...\"`" if p else ""


# ------------------------------------------------------------------------------------------------------------- the kit
def kind(d):
    """the kind of an entry: its own word, else the letter of its id"""
    k = str(d.get("kind") or "").lower()
    return k if k in NAMES else (KINDS.get(str(d.get("id") or "")[:1].upper()) or ("",))[0] if re.fullmatch(r"[A-Za-z]\d{1,3}[a-z]?", str(d.get("id") or "")) else ""


def waived_kinds(dna):
    """`- no jokes: this channel never jokes` -> {"joke"}"""
    return {k for k in NAMES if NAMES[k] not in MUST for m in [re.search(rf"(?mi)^\s*[-*]\s*no {k}s?(?: moves?)?\s*:\s*(\S.*)$", dna)] if m and len(m[1].split()) >= 4}


def rgb(x):
    m = re.search(r"#([0-9a-fA-F]{6})\b", str(x or ""))
    return tuple(int(m[1][i:i + 2], 16) for i in (0, 2, 4)) if m else None


def same_colour(a, b):
    """would a viewer call the two the same colour? Hue first, then how light"""
    a, b = rgb(a), rgb(b)
    if not a or not b:
        return False
    (h1, s1, v1), (h2, s2, v2) = (colorsys.rgb_to_hsv(*(x / 255 for x in c)) for c in (a, b))
    if min(s1, s2) < .2:
        return max(s1, s2) < .3 and abs(v1 - v2) < .25
    return min(abs(h1 - h2), 1 - abs(h1 - h2)) < 22 / 360 and abs(v1 - v2) < .4


def theirs(dna):
    """what belongs to the channel, from ## Cast: (colour of its hero, [names nobody may use])"""
    c = section(dna, "Cast")
    hero = re.search(r"(?mi)^\s*[-*]\s*hero\s*:\s*([^\n]+)", c)
    names = re.search(r"(?mi)^\s*[-*]\s*theirs\s*:\s*([^\n]+)", c)
    return (hero[1] if hero else ""), [x.strip().lower() for x in re.split(r"[,;]", names[1]) if x.strip()] if names else []


def list_steps(style, reap, scripts, listed, missing=()):
    """what to do for the list of a drawn channel: in the order in which it is still open"""
    out = [] if listed else [f"write {Path(reap) / 'effects.md'}: 24 to 30 entries of nine kinds, the letter of the id says which (references/drawn-animation.md, 3): " + ", ".join(f"{k} {v[0]}" for k, v in KINDS.items())
                             + ". One line each: `S01 | kitchen | VIDEO_ID@2:26.0-2:29.0 | 3 | what it is and how it moves | main`"]
    if any("DNA.md" in x for x in missing) or not listed:
        out.append(f"{Path(style) / 'DNA.md'}: references/drawn-animation.md, 2" + (" and 9 (## Light)" if sets3d(style) else ""))
    if not (Path(style) / "toon" / "look.json").exists() or any("pack init" in x for x in missing):
        out.append(f"{scripts}/analyze.py pack init {reap} --out {style} --name \"a name of your own\"")
    out.append(f"measure {Path(style) / 'toon' / 'look.json'}: the line, its colour, the fonts, and `\"hero\": \"#rrggbb\"` = the strong colour of OUR hero, another one than theirs")
    return out


def list_rows(kit):
    """what a drawn kit still needs before anybody builds"""
    t, miss, built = text(kit.style / "DNA.md"), [], sets3d(kit.style)
    gone = [h for h in (*HEADS, *(["Light"] if built else [])) if not section(t, h).strip()]
    if gone:
        miss.append(f"DNA.md of a drawn channel lacks: {', '.join('## ' + h for h in gone)} (references/drawn-animation.md, 2{' and 9' if 'Light' in gone else ''})")
    if not gone:
        for head, name in (("Pace", "ideas"), ("Jokes", "jokes")):
            if number(section(t, head), name) is None:
                miss.append(f"DNA.md ## {head}: `- {name}: N a minute`, counted on two minutes of the channel. Films are planned with it")
        if not rgb(theirs(t)[0]):
            miss.append("DNA.md ## Cast: `- hero: #rrggbb, what makes the eye find it`, and `- theirs: names` of the characters nobody may copy")
        n = len(re.findall(r"(?m)^###\s+\S+.*@\s*\d", section(t, "Scenes")))
        if n < 6:
            miss.append(f"DNA.md ## Scenes holds {n} real scenes (`### name VIDEO@m:ss-m:ss`: line, picture, joke): 6 at least")
    have, free = {}, waived_kinds(t)
    for d in kit.effects.values():
        have.setdefault(kind(d), []).append(d["id"])
    for letter, (k, least, usual, what) in KINDS.items():
        if len(have.get(k, [])) < least and k not in free:
            miss.append(f"the list has {len(have.get(k, []))} of kind {letter} ({k}), {least} at least, {usual} are usual: {what}" +
                        ("" if letter in MUST else f". The channel has none: `- no {k}s: why` in DNA.md"))
    if have.get(""):
        miss.append(f"{', '.join(have[''][:12])}: which kind? The id begins with its letter ({', '.join(f'{x} {v[0]}' for x, v in KINDS.items())}), or the part has \"kind\"")
    return miss + toon_rows(kit.style / "toon", t, built)


def toon_rows(folder, dna="", built=False):
    """the folder with our look and our cast (of a kit, or of a film). built: 3D sets, whose colours are their materials, so the look has no `pal`"""
    look = jload(folder / "look.json")
    if not isinstance(look, dict):
        return [f"{folder.parent.name}/{folder.name}/look.json is missing or no valid JSON: `drawn.py init STYLE` makes the folder"]
    miss = [] if look.get("ink") and (built or look.get("pal")) else [f"{folder.name}/look.json has no {'`ink`: the colour of the line' if built else '`pal` and `ink`: the channel' + chr(39) + 's colours'}, measured on its pictures"]
    hero, own = theirs(dna)[0], look.get("hero")
    if not rgb(own):
        miss.append(f"{folder.name}/look.json: `\"hero\": \"#rrggbb\"`, the one strong colour of OUR hero")
    elif hero and same_colour(own, hero):
        miss.append(f"{folder.name}/look.json: our hero ({own}) has the colour of the channel's hero ({rgb(hero) and '#%02x%02x%02x' % rgb(hero)}): take another strong colour of the same weight")
    return miss


def lacks(d):
    """the fields a drawn entry needs. No list of pictures: there are none"""
    miss = [k for k in ("trigger", "not_when", "call") if not str(d.get(k) or "").strip() or "TODO" in str(d.get(k))]
    if not d.get("needs") or isinstance(d["needs"], dict) and not any(v not in (None, "") for v in d["needs"].values()):
        miss.append("needs")
    if len(str(d.get("look") or "").split()) < 10:
        miss.append("look (2 or 3 sentences: line, colour, how it moves)")
    if kind(d) in OURS and len(str(d.get("ours") or "").split()) < 5:
        miss.append("ours (what is different from the channel's own character, joke or sign, 5 words or more)")
    return miss


def kit_rows(kit):
    """at the end of a kit: is it ours, and can a film start from it?"""
    folder, miss = kit.style / "toon", []
    miss += toon_rows(folder, text(kit.style / "DNA.md"), sets3d(kit.style))
    js = "\n".join(text(f) for k in ("cast", "sets") for f in sorted((folder / k).glob("*.js")))
    if not js.strip():
        miss.append("toon/cast and toon/sets are empty: a film takes its people and places from there, not from the demos")
    for n in cast_names(folder):
        if n.lower() in theirs(text(kit.style / "DNA.md"))[1]:
            miss.append(f"toon/cast: {n} is a character of the channel")
    return miss


def cast_names(folder):
    return list(dict.fromkeys(m for f in sorted((Path(folder) / "cast").glob("*.js")) for m in re.findall(r"cast\.add\(\s*['\"`]([\w -]+)['\"`]", text(f))))


# ------------------------------------------------------------------------------------------------------------- the plan of a film
def plan_rows(plan):
    return [s for s in (plan.get("shots") if isinstance(plan, dict) else plan) or [] if isinstance(s, dict)]


def as_list(x):
    return [str(v).strip() for v in (x if isinstance(x, list) else re.split(r"[,+]", str(x or ""))) if str(v).strip()]


def check_plan(plan, timeline, style):
    """-> (stops, things to look at): is there a drawn idea for every sentence, and enough life in it?"""
    rows, dna, st = plan_rows(plan), text(Path(style) / "DNA.md"), jload(Path(style) / "style.json") or {}
    ids = {d["id"] for d in st.get("devices", []) if d.get("id")}
    T = {s.get("id"): s for s in plan_rows(timeline or {})}
    stop, look = [], []
    if not rows:
        return ["the plan has no shots"], []
    fields, weak, dull, film = {}, [], [], []
    for s in rows:
        i = str(s.get("id"))
        for k in ("line", "place", "action", "joke", "camera", "kit"):
            if not s.get(k) or k == "action" and len(str(s[k]).split()) < 3:
                fields.setdefault(k, []).append(i)
        if "who" not in s:
            fields.setdefault("who", []).append(i)
        if s.get("action") and STILL.match(str(s["action"])):
            weak.append(i)
        if s.get("queries") or str(s.get("type", "")).lower() in ("footage", "broll", "photo", "page", "stock"):
            film.append(i)
        t = T.get(s.get("id")) or {}
        n = float(t.get("end") or 0) - float(t.get("start") or 0)
        if n > 6 and len(as_list(s.get("beats"))) < n // 4:
            dull.append(f"{i} ({n:.1f} s, {len(as_list(s.get('beats')))} beats)")
    words = dict(line="the words it stands on", place="where", action="who does what, 3 words or more, a verb a viewer can see", joke="the joke, or \"none: why\"", camera="what the camera does", kit="the entries of the kit it is made with", who="who is in it, [] when nobody")
    stop += [f"{', '.join(v[:14])}: no `{k}` ({words[k]})" for k, v in fields.items()]
    if weak:
        stop.append(f"{', '.join(weak)}: somebody only stands, talks or looks. What does he do that shows the sentence?")
    if film:
        stop.append(f"{', '.join(film)}: footage, a photo or a page. A drawn film has none: draw the idea")
    if dull:
        stop.append(f"{', '.join(dull)}: a long shot needs a new thing every 3 or 4 seconds (`beats`: [\"on word X: ...\"])")
    strange = {k for s in rows for k in as_list(s.get("kit"))} - ids
    if strange:
        stop.append(f"not in the kit: {', '.join(sorted(strange))}")
    own = set(theirs(dna)[1])
    copied = sorted({w for s in rows for w in as_list(s.get("who")) if w.lower() in own})
    if copied:
        stop.append(f"{', '.join(copied)} belongs to the channel: our own people only")
    for a, b in zip(rows, rows[1:]):
        if a.get("place") and (a.get("place"), as_list(a.get("who")), str(a.get("action")).lower()) == (b.get("place"), as_list(b.get("who")), str(b.get("action")).lower()):
            stop.append(f"{a.get('id')} and {b.get('id')} are the same picture")
    ends = [float(t.get("end") or 0) for t in T.values()]
    sec = max(ends, default=0) or 3.0 * len(rows)
    minutes = sec / 60
    jokes = [s for s in rows if s.get("joke") and not re.match(r"(?i)\s*(none|no|-)\b", str(s["joke"]))]
    want = number(section(dna, "Jokes"), "jokes")
    if want and len(jokes) < .5 * want * minutes:
        stop.append(f"{len(jokes)} jokes in {sec:.0f} s, the channel has {want:g} a minute: {max(1, round(.8 * want * minutes))} here")
    ideas = number(section(dna, "Pace"), "ideas")
    have = sum(max(1, len(as_list(s.get("beats")))) for s in rows)
    if ideas and have < .6 * ideas * minutes:
        stop.append(f"{have} picture ideas in {sec:.0f} s, the channel has {ideas:g} a minute: {round(.9 * ideas * minutes)} here (shots, and the `beats` inside them)")
    places = [str(s.get("place")).lower() for s in rows if s.get("place")]
    runs = [p for k, p in enumerate(places) if not k or places[k - 1] != p]
    back = {p for p in runs if runs.count(p) > 1}
    running = [n for n in {str(s["running"]).lower() for s in rows if s.get("running")} if sum(str(s.get("running")).lower() == n for s in rows) > 1]
    sign = [s for s in rows if s.get("sign")]
    if sec >= 25:
        if not (back or running or sign):
            stop.append("nothing comes back: a place that returns, a running joke (`running`: \"name\" on two shots) or a sign that changes (`sign`)")
        look += [x for ok, x in ((back, "no place comes back"), (running, "no running joke: `running`: \"name\" on two shots or more"), (sign or "sign" in waived_kinds(dna), "no sign that changes with the story (`sign`)")) if not ok]
        if len(set(places)) < min(5, 2 + sec / 12):
            look.append(f"{len(set(places))} places in {sec:.0f} s: is that the channel?")
    hero = [s for s in rows if any(w.lower() == "hero" or w.lower() == str((plan.get("hero") if isinstance(plan, dict) else "") or "hero").lower() for w in as_list(s.get("who")))]
    if len(hero) < .5 * len(rows):
        look.append(f"the hero is in {len(hero)} of {len(rows)} shots")
    if T and (lost := [str(s.get("id")) for s in rows if s.get("id") not in T]):
        stop.append(f"not in timeline.json: {', '.join(lost)}")
    return stop, look


# ------------------------------------------------------------------------------------------------------------- the film
def sources(project):
    p = Path(project)
    return [f for f in (p / "look.json", p / "film.js", p / "film.json", *p.glob("cast/*.js"), *p.glob("sets/*.js"), *p.glob("shots/*.js"), *p.glob("engine/*.js")) if f.is_file()]


def shot_ids_in(code):
    return set(re.findall(r"""\bid\s*:\s*['"`]([\w-]+)['"`]""", code))


def shot_ids(project):
    """the shots that are written: `id: 's03'` in shots/*.js and film.js"""
    return set().union(*(shot_ids_in(text(f)) for f in [*sorted(Path(project).glob("shots/*.js")), Path(project) / "film.js"]))


def sha(project):
    """the drawing as it is now: a check is of this and of nothing older"""
    h = hashlib.sha1()
    for f in sources(project):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def slug(x):
    return re.sub(r"[^a-z0-9]+", "", str(x).lower())


PICTURE = re.compile(r"[\w./ -]*?([\w./-]+\.(?:jpg|jpeg|png|webp))", re.I)


def pictures_in(t, *folders):
    return [f for m in PICTURE.findall(t) for f in [next((q for d in folders for q in (Path(d) / m, Path(d) / Path(m).name) if q.is_file()), None)] if f]


def cast_rows(plan, project, notes):
    """are the people and places of the plan drawn, and did somebody look at them?"""
    p, miss = Path(project), []
    code = {k: slug(" ".join(f.stem + " " + text(f) for f in sorted((p / k).glob("*.js")))) for k in ("cast", "sets")}
    rows = plan_rows(plan)
    who = list(dict.fromkeys(w for s in rows for w in as_list(s.get("who"))))
    places = list(dict.fromkeys(str(s["place"]) for s in rows if s.get("place")))
    gone = [w for w in who if slug(w) not in code["cast"] and slug(w) not in code["sets"]]
    if gone:
        miss.append(f"not drawn yet: {', '.join(gone)}. One file in {p.name}/cast each (`TOON.cast.add('name', ...)`)")
    if lost := [x for x in places if slug(x) not in code["sets"]]:
        miss.append(f"no set called: {', '.join(lost)}. One file in {p.name}/sets each, with the name of the plan")
    t = text(notes)
    said = {slug(m[1]): m[2] for m in re.finditer(r"(?m)^\s*[-*]\s*([^:\n]+?)\s*:\s*(.+)$", t)}
    blind = [x for x in who + places if slug(x) not in said and not (gone or lost and x in lost)]
    if blind:
        miss.append(f"nobody wrote what they saw of: {', '.join(blind)} (`- name: what you saw (picture.jpg)` in {Path(notes).name})")
    if t and not pictures_in(t, Path(notes).parent, p / "review", p):
        miss.append(f"{Path(notes).name} names no picture that exists")
    return miss + [f"open in {Path(notes).name}: {k}: {v[:120]}" for k, v in said.items() if re.search(r"\bOPEN\b", v)]


def build_rows(ids, project):
    p, miss = Path(project), []
    if gone := [i for i in ids if i not in shot_ids(p)]:
        miss.append(f"not written yet: {', '.join(gone)}")
    times = text(p / "shots" / "00_times.js")
    if not times or [i for i in ids if f'"{i}"' not in times]:
        miss.append("shots/00_times.js does not know every shot: drawn.py start")
    if left := [f.name for f in sources(p) if "TODO" in text(f)]:
        miss.append(f"TODO in {', '.join(left)}")
    return miss


# what the reviewer of a film answers for every shot
COLS = ("eyes", "feet", "arms", "lettering", "hero", "joke", "alive", "ours")


def review_answers(p):
    """review/REVIEW.md -> ({shot: [an answer for each of COLS]}, is anything answered)"""
    out = {}
    for x in text(p).splitlines():
        c = [q.strip() for q in x.strip().strip("|").split("|")]
        if x.startswith("|") and len(c) == len(COLS) + 3 and c[0] != "shot" and not c[0].startswith("---"):
            out[c[0]] = c[3:]
    return out, any(q for v in out.values() for q in v)


def review_rows(p, ids, folder):
    got, some = review_answers(p)
    name = Path(p).name
    if not got:
        return [f"{name} missing: drawn.py motion writes it, with a sheet of every shot"]
    if not some:
        return [f"{name} has no answers yet"]
    miss = []
    if lost := [i for i in ids if i not in got]:
        miss.append(f"{name} lacks {', '.join(lost)}: drawn.py motion (it keeps the answers)")
    if blank := [i for i, v in got.items() if not all(v)]:
        miss.append(f"{name}: not fully answered: {', '.join(blank)}")
    for i, v in got.items():
        for c, x in zip(COLS, v):
            if re.search(r"\bOPEN\b|\bLOOK AGAIN\b", x):
                miss.append(f"{i} {c}: {x[:160]}")
            elif x.lower().startswith("fixed") and not pictures_in(x, folder, Path(folder) / "motion"):
                miss.append(f"{i} {c}: \"fixed\" names no picture that exists")
    if not re.search(r"(?mi)^verdict\s*:\s*\S+(\s+\S+){5,}", text(p)):
        miss.append(f"{name} has no `Verdict: ...`: the film as a whole, in a sentence or two, weakest shot named")
    return miss


def own_colours(style, project=None):
    """the colour families of fingerprint.py that MUST differ: the channel's hero has one strong colour, ours another"""
    look = jload(Path(project) / "look.json") if project else None
    out = set()
    for c in (rgb(theirs(text(Path(style) / "DNA.md"))[0]), rgb((look or jload(Path(style) / "toon" / "look.json") or {}).get("hero"))):
        if c:
            h, s, _ = colorsys.rgb_to_hsv(*(x / 255 for x in c))
            out.add(next(n for n, top in (("red", 18), ("orange", 68), ("green", 176), ("blue", 260), ("purple", 340), ("red", 361)) if h * 360 < top) + "_pct")
    return out


NOTE = re.compile(r"^(?P<check>[a-z]+(?:-[a-z]+)?)\s+(?P<shot>[\w-]+)?\s*(?:@\s*)?(?P<t>\d+(?:\.\d+)?)\s*s?\b\s*[:,]?\s*(?P<what>.*)$")


def fault_of(x):
    """a line of `toon.py check` -> {check, shot, t, what}"""
    x = x.strip().lstrip("- ").strip()
    m = NOTE.match(x)
    if m and m["check"] in CHECKS:
        return dict(check=m["check"], shot=m["shot"] or "", t=float(m["t"]), what=m["what"] or CHECKS[m["check"]])
    low = x.lower()
    t = re.search(r"(\d+(?:\.\d+)?)\s*(?:to\s*\d+(?:\.\d+)?\s*)?s\b", low)
    c = next((c for c in CHECKS if low.startswith(c)), None) or ("dead" if "nothing moves" in low else "empty" if "empty picture" in low or "nearly white" in low else "slow" if "ms a picture" in low else "error")
    return dict(check=c, shot="", t=float(t[1]) if t and c != "slow" else 0.0, what=x)


def open_faults(rows, dismissed):
    """the faults nobody dismissed. dismissed(check, t) -> True (with its picture), False (without), None"""
    out = []
    for f in rows:
        if f["check"] == "slow":                                 # the machine's affair, not the viewer's
            continue
        ok = dismissed(f["check"], f["t"])
        if ok is not True:
            out.append(f"{f['check']} at {f['t']:.2f}{' in ' + f['shot'] if f.get('shot') else ''}: {f['what'][:170]}" + (" | its dismissal names no picture that exists" if ok is False else ""))
    return out


# ------------------------------------------------------------------------------------------------------------- the start of a kit
def engine():
    """the folder with ink.js, stage.js ...: assets/toon"""
    return Path(__file__).resolve().parents[2] / "assets" / "toon"


def for_sets3d(page):
    """a brief (builder, writer) for drawn people in 3D sets: the same work, another camera and another first shot (assets/drawn_starter/SETS3D.md)"""
    shot = text(Path(__file__).resolve().parents[2] / "assets" / "drawn_starter" / "SETS3D.md").strip()
    if "```js" in page:
        page = re.sub(r"```js.*?```", lambda m: shot, page, flags=re.S)
    else:
        page = page.replace("\n4. **Prove**", "\n\n" + shot + "\n4. **Prove**").replace("`TOON.shot({ id: '<name>', dur: 5, draw(S, t, u) { ... } })`", "`SHOTS.push({ id: '<name>', set, time, cam, dur: 5, draw(S, t, u) { ... } })`, as below")
    return re.sub(r"(?<![\w])toon\.py", "toon3d.py", page).replace("(sections 3 and 6)", "(sections 3 and 9)").replace("`references/drawn-animation.md`, 6", "`references/drawn-animation.md`, 9").replace("assets/toon/`", "assets/toon3d/`") \
        .replace("where hatching lies; how many colours", "how the figure is tinted against its place; where the sun falls, how dark and how soft the shadows are; how many colours")


def starter(style, reap=None, scripts=None):
    """style/toon with the engine's look, fonts and examples, and the builders' page of a drawn kit. What is there stays -> [new files]"""
    style, new, src = Path(style), [], engine()
    toon, scripts = style / "toon", (scripts or Path(__file__).resolve().parents[1]).as_posix()
    for k in ("cast", "sets", "shots", "fonts"):
        (toon / k).mkdir(parents=True, exist_ok=True)
    (style / "pack" / "compositions").mkdir(parents=True, exist_ok=True)

    def put(a, b, untouched=False):
        if a.is_file() and (not b.exists() or untouched):
            shutil.copy2(a, b)
            new.append(b.relative_to(style).as_posix())
    built = src.parent / "toon3d"
    looks = [built / "look.json"] if sets3d(style) and (built / "look.json").is_file() else sorted((src / "looks").glob("*.json"))
    plain = [f.read_bytes() for f in (src / "looks").glob("*.json")] if (src / "looks").is_dir() else []
    if looks:                                                    # a look nobody measured yet goes when the places turn out to be 3D
        put(looks[0], toon / "look.json", (toon / "look.json").is_file() and looks[0].parent == built and (toon / "look.json").read_bytes() in plain)
    for f in sorted((src / "fonts").glob("*")) if (src / "fonts").is_dir() else []:
        put(f, toon / "fonts" / f.name)
    if sets3d(style):                                            # the ready parts of this variant: figure, hands, materials (assets/toon3d/CALLS.md)
        for k in ("cast", "sets"):
            for f in sorted((built / k).glob("*.js")) if (built / k).is_dir() else []:
                put(f, toon / k / f.name)
        put(built / "film.json", toon / "film.json")
    page = Path(__file__).resolve().parents[2] / "assets" / "drawn_starter" / "BUILDER.md"
    if page.is_file():
        t = page.read_text(encoding="utf-8")
        if sets3d(style):
            t = for_sets3d(t)
        t = t.replace("@SCRIPTS@", scripts).replace("@PACK@", style.resolve().as_posix()).replace("@REAP@", Path(reap).resolve().as_posix() if reap else "{{the reap folder}}")
        old = text(style / "BUILDER.md")
        if not old or "drawn kit" not in old or sets3d(style) and "{{two sentences" in old and "toon3d.py" not in old:
            (style / "BUILDER.md").write_text(t, encoding="utf-8", newline="\n")
            new.append("BUILDER.md")
    return new
