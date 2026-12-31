"""
scene_clock.py - the clock inside the scenes: when a scene must be complete, whether it is, and sounds that follow what they belong to.
Used by shotbook.py (plan, book, cues, and while a scene is written), motion_check.py and the pack's common.py.

  done_by   the second of a shot at which its texts and markers must be complete: 0.5 s before the next picture begins to come in (0.3 s in a shot under
            2 s). A picture that arrives by slide, whip, push or dissolve begins before the cut, so the arrival counts, not the cut.
  settle    brings the wanted times of typed text and markers forward, or makes them faster, until all is done by then. Nothing starts more than 0.25 s
            before its word, nothing is written faster than the eye takes in. When both cannot be had it says so in one line.
  pauses    the real pauses of the voice, from its sound. A transcript is off by up to 0.3 s.
  events    what happens in a scene and when, read from the scene's own page in a browser without a picture being made (kept by the page's content).
            Without a browser: from the data-on / data-a / data-b marks of the page.
  cue       a sound written as scene + event, ["paper_land", "d05 part slip", 1.2, 0.3], is put on the film's clock, and moves when its scene moves.
"""
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REST, REST_SHORT, SHORT = .5, .3, 2.0          # s a complete text or marker stands before the next picture begins; in a shot under SHORT s
EARLY = .25                                    # s a text may start before its word
LETTER, TEXT_MIN = .018, .2                    # s a letter needs to be written, s a text needs at least
SWEEP, SWEEP_MIN = .012, .25                   # the same for a marker that runs over printed letters
AFTER = .1                                     # s between the end of the last word and the first moment of the next picture
ARRIVE = 10                                    # frames an arrival takes when nobody has said yet how the next shot comes in
SLACK = .05                                    # s that nobody sees
PAGE_S = 8                                     # s the reading of one scene may take; a heavier page is read in bigger steps
JS = Path(__file__).with_name("scene_events.js")


def read(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def say_time(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


# ------------------------------------------------------------------------------------------------- the voice
def pauses(voice, least=.08):
    """[(start, end)] of the silences of the voice (alone, on the film's clock): 30 dB under its loud parts"""
    import numpy as np
    b = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(voice), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], stdin=subprocess.DEVNULL, capture_output=True).stdout
    x = np.frombuffer(b, np.int16).astype(np.float32) / 32768
    n = len(x) // 160
    if not n:
        return []
    db = 20 * np.log10(np.sqrt((x[:n * 160].reshape(n, 160) ** 2).mean(1)) + 1e-6)
    q = np.concatenate([[False], db < max(-60., float(np.percentile(db, 90)) - 30), [False]]).astype(int)
    a, z = np.where(np.diff(q) == 1)[0], np.where(np.diff(q) == -1)[0]
    return [(int(i) / 100, int(j) / 100) for i, j in zip(a, z) if (j - i) / 100 >= least]


def cut_in_pause(cut, words, quiet, lead=0.0):
    """(where the cut belongs, end of the last word, start of the next, is there a pause?): words = [{"word", "start", "end"}], quiet = pauses().
    `lead` = seconds the next picture begins before its cut. In a pause: just before the next word, and late enough that the arrival does not touch the last word"""
    nxt = min(range(len(words)), key=lambda i: abs(words[i]["start"] - .07 - cut), default=None)
    if nxt is None or not nxt:
        return cut, None, None, False
    a, b = words[nxt - 1], words[nxt]
    here = [(p, q) for p, q in quiet if p <= cut <= q + .13]                                  # it lies in a pause already
    hit = here or [(p, q) for p, q in quiet if p > a["start"] + .05 and abs(q - b["start"]) < .7 and q < b["end"] + .15]
    if not hit:
        return b["start"] - .06, b["start"], b["start"], False
    p, q = min(hit, key=lambda h: abs(h[1] - b["start"]) - .5 * min(.4, h[1] - h[0]))          # a transcript often gives the pause to the word after it
    return max(q - .06, min(p + AFTER + lead, q + .12)), p, q, True


# ------------------------------------------------------------------------------------------------- when a scene must be complete
def rest(sec):
    return REST if sec >= SHORT else REST_SHORT


def arrival(word):
    """frames the next picture is on screen before its cut, from its arrive= word"""
    import transitions
    return transitions.spec(word)[2]


def _next(project, sid, b):
    """(id, arrive word or None) of the shot that begins where this one ends, as far as anybody has written it"""
    pr = Path(project)
    for d in ("plain", "shots"):
        for f in (pr / "build" / d).glob("*.json"):
            r = read(f, {})
            if r.get("id") != sid and r.get("cut_f", r.get("start_f")) == b:
                return r["id"], (read(pr / "build" / "arrive.json", {}) or {}).get(r["id"]) or (r.get("meta") or {}).get("arrive") or "cut"
    return None, None


def table(project):
    """build/done_by.json of the plan: in the project or in the film's folder above it"""
    for d in (Path(project), Path(project).resolve().parent):
        t = read(d / "build" / "done_by.json")
        if t:
            return t
    return {}


def done_by(project, sid, a, b, fps=30):
    """(the second of the shot at which all must be complete, the second at which the next picture begins to come in)"""
    sec, row = (b - a) / fps, table(project).get(str(sid)) or {}
    nid, word = _next(project, sid, b)
    if word is not None:
        lead = arrival(word)
    elif row.get("frames") == [a, b]:
        lead = row.get("lead_f", ARRIVE)
    else:
        lead = 0 if row.get("last") else ARRIVE
    leaves = sec - lead / fps
    return round(max(.1, leaves - rest(sec)), 3), round(leaves, 3)


def timing(rows, words, quiet, fps=30):
    """the clock of the plan. rows = [{"id", "start", "end", "arrive"?, "built"?}] in film order -> ({id: {"frames", "lead_f", "leaves", "done_by", "pause", "said"}}, [(id of the next shot, its cut, where
    the cut belongs, end of the last word, is there a pause?)]). An arrival nobody has named yet counts as a dissolve when the next shot is a built one"""
    out, cuts = {}, []
    for i, r in enumerate(rows):
        q, a, b = rows[i + 1] if i + 1 < len(rows) else None, round(r["start"] * fps), round(r["end"] * fps)
        sec = (b - a) / fps
        lead = 0 if q is None else arrival(q["arrive"]) if q.get("arrive") else ARRIVE if q.get("built") else 0
        leaves = sec - lead / fps
        row = dict(frames=[a, b], lead_f=lead, leaves=round(leaves, 2), done_by=round(max(.1, leaves - rest(sec)), 2), last=q is None)
        if q and words:
            to, said, nxt, there = cut_in_pause(b / fps, words, quiet, lead / fps)
            if said is not None:
                row.update(pause=[round(said, 2), round(nxt, 2)] if there else None, said=round(said - a / fps, 2))
                cuts.append((q["id"], b / fps, round(to * fps) / fps, said, there))
        out[str(r["id"])] = row
    # a picture without a word (the last one, an insert in a long pause): its cuts lie in one pause, or after the last word. They stay where the plan has them, or all would fall on one place
    last = max(words, key=lambda w: w["start"]) if words else None
    for k, (i, at, to, said, there) in enumerate(cuts):
        if last["start"] < at - .02:
            cuts[k] = (i, at, round(max(at, last["end"] + AFTER) * fps) / fps, last["end"], there)
        elif any(abs(cuts[j][3] - said) < .01 for j in (k - 1, k + 1) if 0 <= j < len(cuts)):
            cuts[k] = (i, at, round(max(at, said + AFTER) * fps) / fps, said, there)
    return out, cuts


# ------------------------------------------------------------------------------------------------- bring the times forward
def _letters(x):
    return max(1, len(re.sub(r"\s", "", str(x))))


def settle(items, by, kind="text", say=print, name="", lines=1):
    """the wanted times, moved so that all is complete at `by` (seconds of the shot). items, in one of the shapes the devices take:
        [(word, second), ...]            a text typed word by word on the voice        -> the same shape, plus how long the last word may take: see typed()
        [(text or box, t0, t1, ...), ...] texts or markers, each from t0 to t1          -> the same shape
    The times given are those of the words. What is early enough comes back untouched"""
    items = [tuple(x) for x in items]
    if not items:
        return items
    per, least = (LETTER, TEXT_MIN) if kind == "text" else (SWEEP, SWEEP_MIN)
    head = f"{name}: " if name else ""
    if len(items[0]) == 2:                                    # words on the voice: the later a word, the more it comes forward
        need = lambda w: max(.06, per * _letters(w))
        s = [float(x[1]) for x in items]
        late = s[-1] + need(items[-1][0]) - by
        if late <= 0:
            return items
        span = max(1e-6, s[-1] - s[0])
        t = [max(v - EARLY, v - late * (.35 + .65 * (v - s[0]) / span)) for v in s]
        t[0] = max(t[0], min(s[0], 0.0))
        for i in range(len(t) - 1, 0, -1):                    # room for the letters of each word before the next one
            t[i - 1] = max(s[i - 1] - EARLY, min(t[i - 1], t[i] - need(items[i - 1][0])))
        end = t[-1] + need(items[-1][0])
        for i in range(1, len(t)):
            t[i] = max(t[i], t[i - 1] + .03)
        if end > by + SLACK:
            say(f"  LOOK {head}'{' '.join(str(x[0]) for x in items).split(chr(10))[-1][-40:]}' cannot be complete by {by:.2f} s: its last word is said at {s[-1]:.2f}, it is complete at {end:.2f}. "
                f"Let the next scene begin {end - by:.2f} s later, or leave out the last words")
        return [(x[0], round(v, 3)) for x, v in zip(items, t)]
    out = []
    for i, x in enumerate(items):                             # texts or markers from t0 to t1, one after the other or beside each other
        what, t0, t1 = x[0], float(x[1]), float(x[2])
        n = _letters(what) if isinstance(what, str) else 24
        short = min(t1 - t0, max(least * (lines if isinstance(what, str) else 1), per * n))
        rest_ = sum(min(float(y[2]) - float(y[1]), max(least, per * (_letters(y[0]) if isinstance(y[0], str) else 24))) for y in items[i + 1:] if float(y[1]) >= t1 - .02)
        goal = by - rest_
        if t1 > goal + 1e-6:
            e = max(goal, t0 - EARLY + short)                 # first faster, then earlier
            b = max(t0 - EARLY, min(t0, e - short))
            if out and float(items[i - 1][2]) <= t0 + .02:    # one after the other, as it was wanted
                b = max(b, min(out[-1][2], e - short)) if out[-1][2] <= e - .05 else out[-1][2]
                e = max(e, b + short)
            if e > by + SLACK:
                say(f"  LOOK {head}'{str(what)[:40]}' cannot be complete by {by:.2f} s: from {b:.2f} it needs until {e:.2f}. Let the next scene begin {e - by:.2f} s later, or a shorter text")
            t0, t1 = b, e
        out.append((what, round(t0, 3), round(t1, 3), *x[3:]))
    return out


# ------------------------------------------------------------------------------------------------- what happens in a scene
def marks(doc, lead=0.0):
    """events from the marks a page carries: data-on on letters or words, data-a / data-b on markers. For the moment a scene is written, and where there is no browser"""
    out = []
    for block in re.findall(r"<div[^>]*>(?:(?!</?div).)*?data-on=(?:(?!</?div).)*</div>", doc, re.S):
        L = [(float(t), re.sub(r"<[^>]+>", "", c)) for t, c in re.findall(r'data-on="(-?[\d.]+)"[^>]*>([^<]*)<', block)]
        if L:
            txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", block))).strip()
            out.append(dict(kind="text", part="", text=txt[:90], on=min(t for t, _ in L), done=round(max(t + .04 * (len(c.strip()) > 1) * len(c.strip()) for t, c in L) + .08, 3), off=None, n=_letters(txt)))
    for tag in re.findall(r'<div class="(?:pm|hl)"[^>]*>', doc):
        a, b, m = (re.search(rf'data-{k}="([^"]*)"', tag) for k in ("a", "b", "mark"))
        if a and b:
            out.append(dict(kind="marker", part="", text=m[1] if m else "", on=float(a[1]), done=float(b[1]), off=None, n=_letters(m[1]) if m else 20))
    return number(out)


def number(ev):
    """in the order of time; the lines of one marker that follow each other are one event; every event gets its name: 'marker 2', 'text 1', 'part eko'"""
    ev, out, count = sorted(ev, key=lambda e: (e["on"], e["done"])), [], {}
    for e in ev:
        p = next((q for q in reversed(out) if q["kind"] == e["kind"] == "marker" and q["part"] == e["part"] and abs(e["on"] - q["done"]) < .13), None)
        if p:
            p["done"], p["n"], p["lines"] = max(p["done"], e["done"]), p["n"] + e["n"], p.get("lines", 1) + 1
            p["off"] = min((x for x in (p["off"], e["off"]) if x is not None and x >= p["done"]), default=None)
            p["text"] = p["text"] or e["text"]
        else:
            out.append(dict(e))
    for e in out:
        count[e["kind"]] = n = count.get(e["kind"], 0) + 1
        e["name"] = f"part {e['part']}" if e["kind"] == "part" else f"{e['kind']} {n + (e['kind'] == 'clip')}"
    return out


def _light(m):
    """a picture whose size stands in the page is not loaded: nobody looks at it here"""
    t = m[0]
    sized = re.search(r"[;\" ]width:[\d.]+(px|%)", t) and re.search(r"[;\" ]height:[\d.]+(px|%)", t)
    return re.sub(r' src="[^"]*"', ' src="data:image/gif;base64,R0lGODlhAQABAAAAACwAAAAAAQABAAA="', t) if sized and "data-part" not in t and " id=" not in t else t


def events(project, ids=None, say=None, fps=30):
    """{shot id: [event, ...]}: read in the kept browser for stills (look.py: it is open already, and beside a film it has its share of the machine), and kept
    in build/events/ until the page changes"""
    pr = Path(project)
    keep = pr / "build" / "events"
    keep.mkdir(parents=True, exist_ok=True)
    js, theme = JS.read_text(encoding="utf-8"), (pr / "theme.css").read_text(encoding="utf-8") if (pr / "theme.css").exists() else ""
    out, todo = {}, []
    for f in sorted((pr / "build" / "shots").glob("*.json")):
        r = read(f, {})
        i, page = r.get("id"), pr / "compositions" / f"{f.stem}.html"
        if not i or (ids is not None and i not in ids) or not page.exists():
            continue
        doc, lead = page.read_text(encoding="utf-8"), (r.get("cut_f", r["start_f"]) - r["start_f"]) / fps
        key = hashlib.sha1((js + theme + doc).encode()).hexdigest()
        old = read(keep / f"{i}.json", {})
        if old.get("key") == key:
            out[i] = old["events"]
        else:
            todo.append((i, doc, lead, key))
    if todo and fps == 30:                                    # the film's server reads them beside the stills (film_server.py); without one: here
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import film_server
            got = film_server.events(pr, [x[0] for x in todo]) or {}
        except Exception:                                     # noqa: BLE001
            got = {}
        finally:
            sys.path.pop(0)
        out.update(got)
        todo = [x for x in todo if x[0] not in got]
    if not todo:
        return out
    css = '<link rel="stylesheet" href="theme.css">' if theme else ""

    def read_page(desk, x):
        i, doc, lead, key = x
        m = re.search(r"<template[^>]*>(.*)</template>", doc, re.S)
        body = re.sub(r'(<video[^>]*?) src="[^"]*"', r"\1", m[1] if m else doc).replace('preload="auto"', 'preload="none"')
        body = re.sub(r"<img[^>]*>", _light, body)
        site = look.Site(pr, keep)
        try:
            site.html = (f'<!doctype html><meta charset="utf-8">{css}<style>body{{margin:0}}</style><script src="assets/gsap.min.js"></script>'
                         f'<div style="position:relative;width:1920px;height:1080px;overflow:hidden">{body}</div>')
            g = desk.page(1920, 1080)
            g.goto(site.url + "page", timeout=60000)
            g.send("Runtime.evaluate", {"expression": js})
            g.s.settimeout(4 * PAGE_S)
            try:
                got = g.evaluate(f"window.__sceneEvents({json.dumps(i)},{lead},{fps},{1000 * PAGE_S})")
            except Exception as e:                            # noqa: BLE001
                if "no answer" not in str(e):
                    raise
                desk.again()                                  # that tab hangs: the other scenes go on in another one
                raise RuntimeError(f"no answer in {4 * PAGE_S} s") from e
            g.s.settimeout(look.STUCK / 2)
        finally:
            site.close()
        if got.get("error"):
            raise RuntimeError(got["error"])
        if say and got.get("step", 1) > 1:
            say(f"{i}: a heavy page ({len(doc) // 1000} KB), read every {got['step']} frames in {got['ms'] / 1000:.0f} s: its times are right to {got['step'] / fps:.2f} s")
        out[i] = number(got["events"])
        t = keep / f"{i}.{os.getpid()}"
        t.write_text(json.dumps(dict(key=key, events=out[i]), ensure_ascii=False), encoding="utf-8", newline="\n")
        os.replace(t, keep / f"{i}.json")
    try:
        sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
        import look
        look.chrome_path()
        for (i, doc, *_), why in zip(todo, look.with_tabs(todo, read_page, 4)):
            if why:
                if say:
                    say(f"{i}: its events cannot be read in the browser ({why[:120]}), taken from the marks of its page")
                out[i] = marks(doc)
                if "too heavy" in why or "no answer" in why:  # kept too: the next call would wait for it again
                    kept = next(x[3] for x in todo if x[0] == i)
                    (keep / f"{i}.json").write_text(json.dumps(dict(key=kept, events=out[i], marks=True), ensure_ascii=False), encoding="utf-8", newline="\n")
    except (Exception, SystemExit) as e:                      # noqa: BLE001
        if say:
            say(f"scene events: no browser ({type(e).__name__}: {str(e).splitlines()[0][:120] if str(e) else ""}), read from the marks of the pages only")
        for i, doc, _, _ in todo:
            out.setdefault(i, marks(doc))
    return out


# ------------------------------------------------------------------------------------------------- what is complete too late
def _word(text, on, words, t0):
    """second of the shot at which the first word of a text is said, when it is said near the moment it appears"""
    n = lambda v: re.sub(r"[^a-z0-9]", "", str(v).lower())
    q = [n(x) for x in str(text).split() if n(x)]
    c = [w["start"] - t0 for w in words if q and n(w["word"]) == q[0] and abs(w["start"] - t0 - on) < 1.2]
    return min(c, key=lambda t: abs(t - on)) if c else None


def _covers(a, b):
    """does the box a cover half of the box b?"""
    w, h = (max(0, min(a[i + 2], b[i + 2]) - max(a[i], b[i])) for i in (0, 1)) if a and b else (0, 0)
    return w * h > .5 * max(1, (b[2] - b[0]) * (b[3] - b[1])) if a and b else False


def shots_of(project):
    return sorted((r for f in (Path(project) / "build" / "shots").glob("*.json") if (r := read(f))), key=lambda r: r["start_f"])


def late(project, ids=None, words=(), fps=30, say=None, E=None):
    """[dict]: texts and markers that stand complete for less than the rest before the next picture comes in, before the page moves on or before something
    is laid over them, with the times to write instead (`write`) and what is still missing then (`short`)"""
    R = shots_of(project)
    E, out = events(project, ids, say, fps) if E is None else E, []
    for r, q in zip(R, R[1:] + [None]):
        if r["id"] not in E:
            continue
        cut = r.get("cut_f", r["start_f"])
        leaves = ((q["start_f"] if q else r["end_f"]) - cut) / fps
        need, seen = rest((r["end_f"] - cut) / fps), []
        for e in E[r["id"]]:
            if e["kind"] not in ("text", "marker"):
                continue
            k = re.sub(r"\W", "", e["text"].lower())
            if e["kind"] == "text" and k in seen:                                  # a copy of a text that is there already: a glitch, a shadow
                continue
            seen.append(k)
            inside = e["off"] is not None and e["off"] < leaves - .04
            if inside and e["kind"] == "text" and re.fullmatch(r"[\W\d_]+", e["text"]) and e.get("box") and any(o is not e and o["kind"] == "text" and abs(o["on"] - e["off"]) < .1 and _covers(o.get("box"), e["box"]) for o in E[r["id"]]):
                continue                                                           # a counter that ends in the words that take its place
            goes = e["off"] if inside else leaves
            stands = goes - e["done"]
            if stands >= need - .08:
                continue
            by, w = goes - need, _word(e["text"], e["on"], words, cut / fps)
            t0 = min(e["on"], w) if w is not None and w < e["on"] else e["on"] if w is None else min(w, e["on"] + .25)
            got = settle([(e["text"] or "x" * min(60, max(12, e.get("n", 12))), t0, max(t0 + .05, e["done"] - e["on"] + t0))], by, "marker" if e["kind"] == "marker" and not e["text"] else "text", lambda _: None, lines=e.get("lines", 1))[0]
            out.append(dict(id=r["id"], event=e["name"], text=e["text"], on=e["on"], done=e["done"], goes=round(goes, 2), stands=round(stands, 2), inside=inside, under=bool(e.get("under")),
                            by=round(by, 2), write=(round(min(got[1], e["on"]), 2), round(got[2], 2)), short=round(max(0., got[2] - by), 2), film=cut / fps + e["done"]))
    # a label box and its words come together: one line for both
    keep = []
    for x in out:
        p = next((y for y in keep if y["id"] == x["id"] and abs(y["on"] - x["on"]) < .12 and abs(y["goes"] - x["goes"]) < .05), None)
        if p is None:
            keep.append(x)
        elif x["done"] > p["done"]:
            keep[keep.index(p)] = dict(x, text=x["text"] or p["text"])
    return keep


def late_line(x):
    what = x["event"] + (f" '{x['text'][:44]}'" if x["text"] else "")
    later = "at" if x["stands"] < 0 else f"{x['stands']:.2f} s later, at"
    then = ("something is laid over it" if x["under"] else "the picture moves on") if x["inside"] else "the next picture comes in"
    fix = f"write {x['write'][0]:.2f} to {x['write'][1]:.2f} (now {x['on']:.2f} to {x['done']:.2f})"
    if x["short"] > SLACK:
        fix += f", and let {'that' if x['inside'] else 'the next shot'} begin {x['short']:.2f} s later: faster it would be hard to read"
    if x["event"].startswith("marker") and not x["text"]:
        fix += '. A light or a bar that is meant to run on to the cut: data-moves="1" on it, and it is no marker'
    return f"{x['id']}: {what} is complete at {x['done']:.2f} s of the shot ({say_time(x['film'])}), {then} {later} {x['goes']:.2f}: {fix}"


# ------------------------------------------------------------------------------------------------- sounds
AT = re.compile(r"^\s*(\S+)\s+(.+?)(?:\s+(done|off))?(?:\s*([+-]\s*\d*\.?\d+))?\s*$")


def cue_time(at, R, E, fps=30):
    """("d05 marker 1 -0.1") -> (film second, length of the event), or a ValueError that says what the scene has.
    After the shot's id: in (it begins to come in), cut, end (the next picture begins to come in), an event ("marker 2", "text 1", "part eko", "clip 2", "effect 1"),
    or words of a text in quotes ("c20 'sues quibi'"). Then done or off for the end of the event, and seconds more or less"""
    m = AT.match(str(at))
    ids = [r["id"] for r in R]
    if not m or m[1] not in ids:
        raise ValueError(f"{at!r}: write a shot and its event, such as 'd05 marker 1' or 'd05 cut +0.2'" + (f" (there is no shot {m[1]})" if m else ""))
    i = ids.index(m[1])
    r, what, more = R[i], m[2].strip().lower(), float((m[4] or "0").replace(" ", ""))
    cut = r.get("cut_f", r["start_f"])
    ends = R[i + 1]["start_f"] if i + 1 < len(R) else r["end_f"]
    if what in ("in", "cut", "end"):
        t = {"in": r["start_f"], "cut": cut, "end": ends}[what] / fps
        return round(t + more, 3), round((cut - r["start_f"]) / fps, 3) if what == "in" else None
    ev, q = E.get(m[1], []), re.sub(r"[^a-z0-9]", "", what)
    hit = [e for e in ev if e["name"].lower() == what] or ([e for e in ev if q and q in re.sub(r"[^a-z0-9]", "", e["text"].lower())] if what[:1] in "'\"" else [])
    if not hit:
        raise ValueError(f"{at!r}: {m[1]} has no such event; it has: " + (", ".join(e["name"] + (f" '{e['text'][:24]}'" if e["text"] else "") for e in ev[:14]) or "none") + "; in, cut, end")
    e = hit[0]
    t = e["done"] if m[3] == "done" else (e["off"] if e["off"] is not None else ends / fps - cut / fps) if m[3] == "off" else e["on"]
    return round(cut / fps + t + more, 3), round(max(.05, e["done"] - e["on"]), 3)


def _near(t, R, E, fps, reach=.4):
    """the event of the picture nearest to a film second -> (words for a cue, distance)"""
    best = (None, 9.)
    for r in R:
        cut = r.get("cut_f", r["start_f"]) / fps
        if not r["start_f"] / fps - reach <= t <= r["end_f"] / fps + reach:
            continue
        for name, at in [("in" if r["start_f"] / fps < cut else "cut", r["start_f"] / fps)] + [(e["name"], cut + e["on"]) for e in E.get(r["id"], [])]:
            if abs(t - at) < abs(best[1]) - .005:
                best = (f"{r['id']} {name}", t - at)
    return best


def cues(project, files, fps=30, say=print):
    """the cue lists [[kind, "shot event", length, volume, what the eye sees], ...] on the film's clock -> (cues with film seconds, faults, looks). A second as a number stays
    valid; it is named, with the event it belongs to. "run" as length = as long as the event runs"""
    R, rows, bad, look = shots_of(project), [], [], []
    for f in files:
        d = read(f)
        if d is None:
            bad.append(f"{f}: cannot be read")
            continue
        for c in d.get("cues", d) if isinstance(d, dict) else d:
            rows.append((Path(f).name, list(c.values()) if isinstance(c, dict) else list(c)))
    used = {str(c[1]).split()[0] for _, c in rows if isinstance(c[1], str) and c[1].split()}
    free = [float(c[1]) for _, c in rows if not isinstance(c[1], str)]
    used |= {r["id"] for r in R if any(r["start_f"] / fps - .5 <= t <= r["end_f"] / fps + .5 for t in free)}
    E, out, on_marks = events(project, used, say, fps), [], []
    for f, c in rows:
        import sound_runs
        mark = isinstance(c[1], str) and re.search(r"\bmarker\b", c[1]) or len(c) > 4 and sound_runs.MARK.search(str(c[4]))
        what = f"{c[0]}{' (' + str(c[4])[:50] + ')' if len(c) > 4 else ''}"
        run = None
        if isinstance(c[1], str) and not re.fullmatch(r"\s*\d+(\.\d+)?\s*", c[1]):
            try:
                c[1], run = cue_time(c[1], R, E, fps)
            except ValueError as e:
                bad.append(f"{f}: {what}: {e}")
                continue
        else:
            c[1] = float(c[1])
            name, d = _near(c[1], R, E, fps)
            if name is None or abs(d) > .4:
                r = next((r for r in reversed(R) if r["start_f"] / fps <= c[1]), None)
                look.append(f"{f}: {what} at {say_time(c[1])}: nothing begins in the picture within 0.4 s" + (f", the nearest is {name}, {abs(d):.1f} s {'before' if d > 0 else 'after'}" if name and abs(d) < 5 else "")
                            + (f". If it is right there: \"{r['id']} cut {c[1] - r.get('cut_f', r['start_f']) / fps:+.2f}\"" if r else ""))
            else:
                look.append(f"{f}: {what} at {say_time(c[1])} has no event: write \"{name}{f' {d:+.2f}' if abs(d) >= .03 else ''}\", then it moves with the scene")
        if len(c) > 2 and c[2] == "run":
            c[2] = run or .5
        if mark:
            on_marks.append(c[1])
        out.append(c)
    n, at = sound_runs.most(sorted(on_marks)) if on_marks else (0, 0)
    if n > sound_runs.MARKS:
        look.append(f"{n} markers and underlines have a sound inside the minute from {say_time(at)}: silent (rule R38), but for the first one of a chapter or the punch line")
    look += [x + " (the mix thins it)" for x in (sound_runs.judge(sorted(out, key=lambda c: c[1]))[0] if out else []) if "inside 0.6 s" in x]
    return sorted(out, key=lambda c: c[1]), bad, look
