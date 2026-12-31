"""real_pictures.py - is the plan made of what the channel is made of, or of one flat thing again and again? (rules R21 and R37)

Read by shotbook.py plan (and so by `run.py check plan`), by materials_check.py and by the tables of the film starter: one judgement, three places.
Everything is held against `## Materials` of the channel's own DNA.md. A channel that is flat itself has flat films; no number here is a taste.

    what a scene is made of    footage and photos are what the plan calls footage or photo. A scene somebody MAKES (type graphics, a new effect, a device the kit
                               does not know) says it: "materials": "photos", or "white stage 2, photos 1", in the words of DNA.md. It is never taken for footage
    shares                     a main material of the channel (15 % or more) with less than 0.6 of its share; a made kind with more than 1.6 times its share and 8 points more
    the same thing again       slips of paper, pages, phones, charts ...: more than 1.5 times what DNA.md gives them, or more than 6 % of the scenes when it never names them.
                               A slip that is held, printed or stuck on something in a real picture is that picture, not a slip
    time to read               a picture with words, a price or an arrow stands 1.5 s, or as long as the channel lets such pictures stand"""
import re

MAIN, LESS, MORE, POINTS = 15, .6, 1.6, 8
SAME, RARE, LEAST = 1.5, 6, 3                # times the channel's share; % of the scenes when it names none; scenes under which nothing is "again"
FILM = (45, 12)                              # seconds and scenes under which a share says little: then these lines are for the eye
READ, PLAIN = 1.5, 1.0                       # s a picture stands with something to read, and what the one before it keeps at least
REAL = ("footage", "broll", "photo", "clip", "image")
GENERIC = re.compile(r"^(?:graphics?|drawn|drawings?|animat\w*|motion|infographics?|3d|designs?|slides?)\b")      # a material that does not say what is in it

# the same kind of thing: (what the message calls it, words)
FAMILY = {
    "slip": ("slips of paper", r"receipts?|bills?|bank ?notes?|dollars?|cheques?|paychecks?|tickets?|vouchers?|coupons?|boarding pass(?:es)?|price tags?|labels?|stickers?|invoices?|stamps?|slips?|certificates?|notes?"),
    "page": ("pages", r"web ?pages?|pages?|web ?sites?|articles?|headlines?|listings?|adverts?|posts?(?! office)|tweets?|browsers?|newspapers?|documents?|e-?mails?|search results?|screenshots?"),
    "phone": ("phones and apps", r"phones?|smartphones?|apps?|calculators?|notifications?|text messages?|chats?|dashboards?|interfaces?"),
    "chart": ("charts", r"(?:bar |line |pie )?charts?|graphs?|diagrams?|timelines?|calendars?|spreadsheets?"),
    "map": ("maps", r"(?<!seat )maps?"),
    "words": ("words alone", r"sentences?|quotes?|typed|titles?|slogans?|words"),
    "logo": ("logos", r"logos?|icons?|emojis?"),
}
_F = {k: re.compile(rf"\b(?:{w})\b", re.I) for k, (_, w) in FAMILY.items()}
_QUOTED = re.compile(r"(?<!\w)['\"\u201c\u2018\u00ab]\w[^'\"\u201d\u2019\u00bb\n]*['\"\u201d\u2019\u00bb](?!\w)")
_READ = re.compile(r"\b(?:arrows?|labels?|captions?|by hand|hand-?written|notes?|prices?|price tags?)\b|[$\u20ac\u00a3]\s?\d|\d\s?[%\u00a2]", re.I)
_FLAT = re.compile(r"\bon (?:a |the )?(?:plain |pure |flat )?(?:white|black|gr[ae]y|paper|parchment)\b|\bwhite (?:stage|ground|background)\b|\bfills the frame\b|^\s*(?:white|black)\s*:", re.I)


def kind(name):
    """footage (moving or still, people too) | page | card (words) | built: a name of `## Materials`"""
    n = str(name).lower()
    for q, at in ((r"foot|people|person|photo|archive|clip|stock|game|portrait|interview|call", re.match), (r"page|doc|article|post|screen|web|capture", re.match),
                  (r"sentence|text|card|title|word|quote", re.match), (r"\b(?:footage|photos?|pictures?|paintings?|people)\b", re.search), (r"\b(?:pages?|articles?|headlines?|posts?|websites?)\b", re.search),
                  (r"\b(?:sentences?|words|titles?|quotes?)\b", re.search)):
        if at(q, n):
            return "footage" if "foot" in q else "page" if "page" in q else "card"
    return "built"


def _plain(t):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", str(t).lower()).split())


def find(word, shares):
    """'white stage' -> 'white stage with cut-outs', 'page' -> 'pages'; None when it is no word of DNA.md, or could be two"""
    w, one = _plain(word), lambda x: re.sub(r"s$", "", x)
    if not w:
        return None
    C = [(_plain(n), n) for n in shares]
    for hit in (lambda c: one(c) == one(w), lambda c: len(w) > 2 and c.startswith(w + " "), lambda c: one(w) in map(one, c.split()), lambda c: one(c) in map(one, w.split())):
        got = [n for c, n in C if hit(c)]
        if len(got) == 1:
            return got[0]
    return None


def allowed(shares):
    return ", ".join(n for n, v in sorted(shares.items(), key=lambda q: -q[1]) if v) or "none"


def largest(shares, ok):
    return max((n for n, v in shares.items() if v and ok(n)), key=lambda n: shares[n], default=None)


def devices(r):
    d = r.get("reference_devices") or str(r.get("reference_device") or "").split("+")
    return [x.strip() for x in ([d] if isinstance(d, str) else d) if x and not str(x).startswith("none")]


def made(r, dev):
    """does somebody make this scene? Then it says itself what it is made of"""
    ds = devices(r)
    if r.get("new_effect") or dev and any(d not in dev for d in ds):
        return True
    if r.get("type") in REAL or r.get("role") == "footage":
        return False
    clip = r.get("windows") or re.search(r"\.(mp4|mov|webm|mkv|m4v)$", str(r.get("src") or ""), re.I)
    return not (not ds and (clip or re.search(r"\bfootage\b", str(r.get("look") or ""), re.I)))


def _needs(d, k):
    n = d.get("needs") if isinstance(d.get("needs"), dict) else {}
    v = str(n.get(k) or "").strip()
    return "" if re.match(r"(?:none|no|-)\b|-$", v, re.I) else v


def of_device(d, page):
    """what fills the screen with this device of the kit: footage | page | card, '' when it does not say so"""
    need = _needs(d, "footage")
    if d.get("kind") in ("footage", "text_on_footage"):
        return "footage"
    if need:
        return "page" if page.search(need) else "" if re.search(r"\bcut\b|\bcut-?outs?\b", need, re.I) else "footage"
    return "page" if page.search(f"{str(d.get('name', '')).replace('_', ' ')} {d.get('looks_like')}") else "card" if d.get("kind") in ("text", "card", "cards", "quote") else ""


def head(t):
    """the thing itself, not what stands on it or beside it: 'the ship against the sky, small label "ocean"' -> 'the ship against the sky'; 'a hot dog with its price tag' -> 'a hot dog'"""
    return re.split(r"[,;:(]|(?<=\w)\s(?:with|under|beside|next to|above|whose|wearing|carrying)\s", str(t or ""), maxsplit=1)[0]


def thing(r, dev):
    """slip | page | phone | chart | map | words | logo, or '': which kind of flat thing this made scene shows. The plan may say it itself: "family": "..." """
    if r.get("family"):
        return next((k for k, q in _F.items() if k == str(r["family"]).lower() or q.search(str(r["family"]))), _plain(r["family"]))
    m = r.get("materials")                                                   # "pages" in the plan: a page, whatever the device that holds it is called
    if m and len(own := [k for k, q in _F.items() if q.search(str(max(m, key=m.get) if isinstance(m, dict) else re.split(r"[,;+]", str(m))[0]))]) == 1:
        return own[0]
    names = [re.sub(r"\b[A-Z]+\d+\w*\b", " ", str(r.get("new_effect") or "")), *(re.sub(r"^\w\d+ ", "", str((dev.get(d) or {}).get("name", "")).replace("_", " ")) for d in devices(r)), head(r.get("subject"))]
    for t in names:
        hit = min(((m.start(), k) for k, q in _F.items() if (m := q.search(t))), default=None)
        if hit:
            return hit[1]
    return ""


def told(r, dev, shares, page):
    """the material of a made scene that has no "materials", when its other words say it without doubt. Never a real picture, unless the kit's own device stands on one"""
    ds = [dev[d] for d in devices(r) if d in dev]
    for d in ds:
        if d.get("material") and (n := find(d["material"], shares)):
            return n
    if r.get("running") and (n := largest(shares, lambda n: "running" in n.lower())):
        return n
    said = _plain(f"{r.get('new_effect') or ''} {r.get('subject') or ''}")
    for n, v in shares.items():
        first = " ".join(_plain(n).split()[:2])
        if v and " " in first and kind(n) != "footage" and re.search(rf"\b{re.escape(first)}\b", said):
            return n
    new = r.get("new_effect") or any(d not in dev for d in devices(r))
    k = "" if new else next((x for x in (of_device(d, page) for d in ds) if x), "")
    if k == "footage":
        return real(r, dev, shares)
    f = thing(r, dev)
    if f in _F and (n := largest(shares, lambda n: _F[f].search(n))):
        return n
    k = k or ("page" if f == "page" else "card" if f == "words" or ds and not new and r.get("type") in ("cards", "text") else "")
    return largest(shares, lambda n: kind(n) == k) if k else None


def real(r, dev, shares):
    """footage or photos, by the channel's own word for it"""
    still = re.compile(r"photo|people|person|portrait|still|picture", re.I)
    needs = " ".join(_needs(dev.get(d) or {}, "footage") for d in devices(r))
    photo = r.get("type") in ("photo", "image") or re.search(r"\bphotos?\b", needs, re.I) and not re.search(r"\b(?:clips?|footage|films?|videos?|flight)\b", needs, re.I)
    is_ = lambda n: kind(n) == "footage"
    return photo and largest(shares, lambda n: is_(n) and still.search(n)) or largest(shares, lambda n: is_(n) and not still.search(n)) or largest(shares, is_) or "footage"


def said(v, shares, secs):
    """"photos", "white stage 2, photos 1" or {"photos": 1} -> ({name: seconds}, [words that are none of DNA.md's])"""
    parts = [(k, x) for k, x in v.items()] if isinstance(v, dict) else [re.match(r"^(.*?)(?:\s*(\d+(?:\.\d+)?)\s*(?:s|%)?)?$", x.strip()).groups() for x in (v if isinstance(v, list) else re.split(r"[,;+]", str(v))) if str(x).strip()]
    got, lost = {}, []
    for w, n in parts:
        name = find(w, shares)
        if name is None:
            lost.append(w or str(n))
        else:
            got[name] = got.get(name, 0) + float(n or secs / len(parts))
    total = sum(got.values())
    return {k: x * secs / total for k, x in got.items()} if total else {}, lost


def main_kind(v):
    """"white stage 2, photos 1" -> built: what most of a scene is made of, without asking DNA.md"""
    got = [re.match(r"^(.*?)(?:\s*(\d+(?:\.\d+)?)\s*(?:s|%)?)?$", str(x).strip()).groups() for x in (list(v) if isinstance(v, (list, dict)) else re.split(r"[,;+]", str(v)))]
    if isinstance(v, dict):
        got = list(v.items())
    return kind(max(got, key=lambda q: float(q[1] or 1))[0]) if got else "built"


def scenes(rows, dev, shares):
    """[{"id", "secs", "mat": {name: seconds} or None when it does not say, "lost", "thing", "running", "made", "row"}] of the rows of a plan with start and end"""
    import shotbook
    out = []
    for r in rows:
        secs, mk, lost = r["end"] - r["start"], made(r, dev), []
        if r.get("materials"):
            mat, lost = said(r["materials"], shares, secs)
        else:
            n = told(r, dev, shares, shotbook.PAGE) if mk else real(r, dev, shares)
            mat = {n: secs} if n else None
        out.append(dict(id=str(r["id"]), secs=secs, mat=mat, lost=lost, thing=thing(r, dev) if mk else "", running=bool(r.get("running")), made=mk, row=r))
    return out


def names(ids, most=40):
    return ", ".join(ids[:most]) + (f" and {len(ids) - most} more" if len(ids) > most else "")


def judge(S, shares, where="the plan"):
    """scenes() -> (what stops, what to look at, the table)"""
    stop, look, total = [], [], sum(s["secs"] for s in S) or 1
    got = {}
    for s in S:
        for k, x in (s["mat"] or {}).items():
            got[k] = got.get(k, 0) + x
    p = lambda k: 100 * got.get(k, 0) / total
    open_ = [s for s in S if s["mat"] is None]
    dark = 100 * sum(s["secs"] for s in open_) / total
    table = [f"{'material':28} channel  film   ({total:.0f} s in {len(S)} scenes)"] + [f"{k[:28]:28} {shares.get(k, 0):5.0f} % {p(k):5.0f} %" for k in sorted(set(shares) | set(got), key=lambda k: -shares.get(k, 0))]
    if open_:                                                                # said last: these are no faults yet
        table.append(f"{'(does not say)':28}         {dark:5.0f} %")
        ask = (f"{len(open_)} made scenes do not say what they are made of: {names([s['id'] for s in open_], 200)}. Nothing is wrong with them yet: write \"materials\": \"photos\" (or \"white stage 2, photos 1\") into {where}, "
                    f"in the words of DNA.md: {allowed(shares)}. A made scene is never counted as footage by itself")
    lost = [(s["id"], w) for s in S for w in s["lost"]]
    if lost:
        stop.append(f"no words of the channel's DNA.md: {', '.join(f'{i} ({w!r})' for i, w in lost[:12])}. It has: {allowed(shares)}")
    far = []
    # one flat thing again and again
    worst = []
    flat = [s for s in S if s["thing"] and (s["mat"] is None or kind(max(s["mat"], key=s["mat"].get, default="")) != "footage")]
    run = largest(shares, lambda n: "running" in n.lower())
    for f in dict.fromkeys(s["thing"] for s in flat):
        L = [s for s in flat if s["thing"] == f]
        own = [n for n, v in shares.items() if v and f in _F and _F[f].search(n)]
        base = sum(shares[n] for n in own) + (shares[run] if run and any(s["running"] for s in L) else 0)
        part = 100 * sum(s["secs"] for s in L) / total if base else 100 * len(L) / len(S)
        if len(L) < LEAST or part <= max(RARE, SAME * base):
            continue
        what = FAMILY[f][0] if f in FAMILY else f
        only = largest(shares, lambda n: GENERIC.match(n.lower()))
        if not own and only and shares[only] >= MAIN and sum(only in (s["mat"] or {}) for s in L) * 2 > len(L):
            look.append(f"{len(L)} scenes show {what} ({names([s['id'] for s in L])}); DNA.md says only `{only}` and not how much of it are {what}: compare with the channel's sheets")
            continue
        own_, other = [s for s in L if s["running"]], [s for s in L if not s["running"]]
        worst += [s for s in other or L if s not in worst]
        far.append(f"the same kind of picture again and again: {len(L)} scenes are {what}, {part:.0f} % of the film, " + (f"the channel has {base:.0f} %" if base else "the channel's DNA.md does not name them")
                   + f": {names([s['id'] for s in other])}" + (f"{', and' if other else ''} the running object {names([s['id'] for s in own_])}" if own_ else "")
                   + f". Put about {max(1, round(len(L) * (part - (base or RARE)) / part))} of them INTO a real picture: the paper, the price or the sign is held, printed, stuck on or stands in the place (then the scene is \"photos\" or \"footage\")")
    for k, v in shares.items():                                              # a made kind that takes too much
        if v and kind(k) != "footage" and p(k) > MORE * v and p(k) >= v + POINTS:
            L = [s for s in S if k in (s["mat"] or {})]
            worst += [s for s in L if s not in worst]
            far.append(f"{k} {p(k):.0f} % of the film, the channel {v:.0f} %: {names([s['id'] for s in L])}. Give about {(p(k) - v) * total / 100:.0f} s of them to real pictures")
    first = sorted([s for s in worst if not s["running"]] or [s for s in S if s["mat"] and s["made"] and kind(max(s["mat"], key=s["mat"].get)) != "footage"], key=lambda s: -s["secs"])[:8]
    for k, v in shares.items():                                              # a main material that is nearly missing
        if v >= MAIN and p(k) < LESS * v:
            line = f"{k} {p(k):.0f} % of the film, the channel {v:.0f} %" + (f": give scenes back to it, first {names([s['id'] for s in first])}" if first else "")
            if p(k) + dark < LESS * v:
                far.append(line)
            elif open_:
                look.append(line.split(":")[0] + ", as far as the scenes say it: it will stop when the open ones are something else")
    (stop if total >= FILM[0] and len(S) >= FILM[1] else look).extend(far)
    if open_:
        stop.append(ask)
    odd = [s["id"] for s in S if s["made"] and s["row"].get("materials") and s["mat"] and kind(max(s["mat"], key=s["mat"].get)) == "footage" and _FLAT.search(str(s["row"].get("subject") or ""))]
    if odd:
        look.append(f"called footage or photos, but their own words put them on a flat ground: {names(odd)}. The picture fills the frame, or it is another material")
    return stop, look, table


# ------------------------------------------------------------------ time to read
def reads(r, dev):
    """is there something to read or a joke to get in this picture?"""
    subject, ds = str(r.get("subject") or ""), [dev[d] for d in devices(r) if d in dev]
    if r.get("text") or r.get("texts") or r.get("page") or _QUOTED.search(subject) or any(_needs(d, "text") for d in ds) or re.search(r"\bjoke\b", subject, re.I):
        return True
    return made(r, dev) and (bool(_READ.search(subject)) or thing(r, dev) in ("slip", "page", "phone", "chart", "words"))


def least(r, dev, dna=""):
    """seconds this picture stands at least: the channel's own time (`- pictures with words: 1.2 s` in DNA.md, or min_s of the kit's device), else 1.5; 0 = nothing to read"""
    if not reads(r, dev):
        return 0.0
    m = re.search(r"(?mi)^\s*-\s*pictures with (?:words|something to read)\s*:\s*(\d+(?:[.,]\d+)?)", dna or "")
    own = [float(v) for d in devices(r) if isinstance(v := ((dev.get(d) or {}).get("needs") or {}).get("min_s") if isinstance((dev.get(d) or {}).get("needs"), dict) else None, (int, float)) and v > 0]
    return min([float(m[1].replace(",", ".")) if m else READ, *own])


def too_short(rows, dev, dna="", words=()):
    """-> (what stops, what to look at): pictures that are gone before they are read; up to a tenth less than they need is for the eye. words: [{"word", "start"}], to name the words
    the picture can begin on"""
    stop, look = [], []
    for k, r in enumerate(rows):
        need, d = least(r, dev, dna), r["end"] - r["start"]
        if not need or d >= need - .04 or r.get("montage") or len(str(r.get("designed") or "").split()) >= 3:
            continue
        miss, a, b = need - d, rows[k - 1] if k else None, rows[k + 1] if k + 1 < len(rows) else None
        room = lambda x: x is not None and x["end"] - x["start"] - miss >= max(PLAIN, least(x, dev, dna)) - .04
        if room(a):
            i = max((i for i, w in enumerate(words) if w["start"] <= r["start"] - miss + .1), default=None)
            on = f" (\"anchor\": \"{re.sub(r'[.,;:!?]', '', ' '.join(w['word'] for w in words[i:i + 3]))}\")" if i is not None and words[i]["start"] > a["start"] + .3 else ""
            do = f"begin it {miss:.1f} s earlier, on the words before{on}: {a['id']} keeps {a['end'] - a['start'] - miss:.1f} s"
        elif room(b):
            do = f"let it stand {miss:.1f} s longer, over the first words of {b['id']}, which keeps {b['end'] - b['start'] - miss:.1f} s"
        else:
            do = f"join it with {(a or b or r)['id']}: one picture for both lines"
        (look if d >= .9 * need else stop).append(f"{r['id']} stands {d:.2f} s and has something to read or a joke to get, {need:.1f} s is the least: {do}")
    return stop, look


def check(rows, dev, dna, timed=False, words=()):
    """-> (stops, looks) for a plan, in the gate that reads it before the first scene is built"""
    from pathlib import Path
    import materials_check
    t = Path(dna).read_text(encoding="utf-8", errors="replace") if dna and Path(dna).is_file() else ""
    stop, look = [], []
    if re.search(r"(?m)^## Materials\b", t) and (shares := materials_check.shares(t)):
        stop, look, _ = judge(scenes(rows, dev, shares), shares)
    short = too_short(rows, dev, t, words) if timed else ([], [])
    return stop + short[0], look + short[1]
