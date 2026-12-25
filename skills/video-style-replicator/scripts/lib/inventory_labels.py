#!/usr/bin/env python3
"""The category checklist and the label grammar of the inventory, shared by lib/inventory.py (which writes LABELS.md and
CATEGORIES.md) and run.py (which refuses to go on while a group is unlabelled or a category unanswered). Standard library
only.

LABELS.md: one line per group, the label after the last `->`:
    - G012 shot 37x 9/12 videos ... sheet groups/G012.jpg -> device date-title
  A label is one of
    device ID            a device of the style (new id, or an id the pack already has: D03, L01, C01 ...)
    preset ID            a camera preset (style/camera.json)                  - for camera-move groups
    sfx ID               a sound-design entry (style/sfx_map.json)            - for sound groups
    base: WHY            the channel's base footage / everyday picture, not a device (WHY: 3 words at least)
    one-off: WHY         content-specific, seen once, not the style (WHY: 3 words at least)
    same as G007         the same thing as another group (that group carries the label)
  Any group (G### or R###) whose sheet shows different things may mix labels, separated by `;`. The numbers are those on the sheet:
    -> #3 device bar-chart; #7 one-off: a sponsor logo; rest base: stock city footage
  In a rare bucket (R###: single items) every item needs a label, or `rest ...`.
  Group ids in WHY texts are fine. `?` (or nothing) is unlabelled.

CATEGORIES.md: a `## key` section per category, with one `answer:` line:
    answer: yes | VIDEO_ID@4:12, VIDEO_ID@10:03 | device yt-counter; device stat-card
    answer: no | looked at categories/counters.jpg and every tick group: none
  yes: at least one example (VIDEO_ID@MM:SS from the sweep, checked against the studied spans) and the pack outputs
       that rebuild it: `device ID` (style.json / labels), `preset ID` (style/camera.json), `role NAME`
       (style.json type_roles + theme.css --font-NAME), `sfx ID` (style/sfx_map.json).
  no:  a reason of 4 words at least.
"""
import re

# kind: device = rebuilt as a composition; camera = camera presets; type = font roles; sound = the SFX map + music bed
CATEGORIES = [
    ("counters", "device", "Animated counters: subscriber / view / like / money / date numbers that tick or roll",
     "tick groups, categories/counters.jpg", ["a big number counter on screen", "a subscriber count", "a view count number",
                                              "a large number with a plus sign"]),
    ("charts", "device", "Graphs and statistics: bar / line / pie charts that grow, stat cards, rankings, tables",
     "categories/charts.jpg", ["a bar chart", "a line graph going up", "a pie chart", "a statistics infographic",
                               "a table of numbers"]),
    ("platform_ui", "device", "Platform UI mock-ups: YouTube page / player / channel / comments, X, Reddit, Discord, TikTok, "
     "app or website screens, notifications", "categories/platform_ui.jpg",
     ["a YouTube video page", "a YouTube channel page with subscribe button", "a social media post", "a tweet",
      "a reddit post", "a discord chat window", "a phone screen showing an app", "a website screenshot", "a notification popup"]),
    ("comments", "device", "Comments / messages / reviews shown as cards (stacked, popping, torn)", "categories/comments.jpg",
     ["a list of user comments", "a chat message bubble", "a comment card with a profile picture and username"]),
    ("search", "device", "Search animations: a search bar typed into, results appearing, a cursor clicking",
     "categories/search.jpg", ["a search bar with text typed in", "search engine results page", "a mouse cursor clicking a button"]),
    ("documents", "device", "Documents and scrolling pages: articles, PDFs, terms, chat logs scrolled, zoomed or highlighted",
     "categories/documents.jpg + scroll moves", ["a document with paragraphs of text", "a newspaper article", "a web article page",
                                                  "a long page of text being scrolled"]),
    ("highlights", "device", "Highlights and markers on text: highlighter sweeps, underlines, progressive word highlight",
     "categories/highlights.jpg", ["highlighted text with a coloured marker", "underlined words in a text"]),
    ("arrows_boxes", "device", "Arrows, boxes, circles, scribbles drawn or popped over pictures", "categories/arrows_boxes.jpg",
     ["a red arrow pointing at something", "a red circle drawn around something", "a red rectangle outline around something"]),
    ("diagrams", "device", "Diagrams and connection maps: nodes and lines, family trees, flow charts, timelines",
     "categories/diagrams.jpg", ["a diagram with connected boxes and lines", "a network of connected profile pictures",
                                 "a flow chart", "a timeline graphic"]),
    ("maps", "device", "Maps and locations: flat / 3D maps, pins, routes, zoom to a place", "categories/maps.jpg",
     ["a map", "a map with a location pin"]),
    ("screenshots_3d", "device", "Floating screenshots / cards / photos in 3D: tilted, rotating, stacked, with shadow",
     "categories/screenshots_3d.jpg + rotate moves", ["a tilted screenshot floating in 3D space", "a photo card floating with a drop shadow",
                                                      "several images stacked in perspective"]),
    ("comparisons", "device", "Comparisons: split screen, side by side, before / after, versus cards", "categories/comparisons.jpg",
     ["a split screen comparison", "two pictures side by side", "a versus screen"]),
    ("titles", "device", "Titles and chapter cards: chapter numbers, date titles, place / name titles, glitch titles",
     "categories/titles.jpg", ["a chapter title card", "a big title on a dark background", "a date written in big letters"]),
    ("kinetic_text", "device", "Kinetic text and captions: words with the voice, quotes, lower thirds, labels, name tags",
     "categories/kinetic_text.jpg", ["big bold words on screen", "a quote on screen", "subtitles at the bottom of the screen",
                                     "a name label under a person"]),
    ("people", "device", "People framing: face-cam, interview / call frames, avatars, profile pictures, cut-outs",
     "categories/people.jpg", ["a person talking to the camera", "a video call with a person", "a webcam face in a small frame",
                               "a profile picture with a username"]),
    ("framing", "device", "Footage framing: device / TV / phone / monitor mock-ups, borders, rounded cards, blurred-copy fill, "
     "picture-in-picture", "categories/framing.jpg", ["a video inside a television screen", "a video playing on a phone",
                                                       "a video inside a computer monitor", "a picture with a white border"]),
    ("game_footage", "device", "Game / screen-recording footage and how it is treated (base footage or a device)",
     "categories/game_footage.jpg", ["a video game screenshot", "a screen recording of a computer desktop"]),
    ("transitions_paper", "device", "Paper transitions: torn / ripped paper, page turns, paper textures, stickers",
     "transition groups, categories/transitions_paper.jpg", ["torn paper edges", "a ripped paper texture", "a page being turned"]),
    ("transitions_other", "device", "Other transitions: whip, zoom-through, slide, push, wipe, shape mask, flash, dip, dissolve, "
     "glitch cut", "transition and burst groups", []),
    ("screen_fx", "device", "Screen-wide effects: CRT / old TV, VHS, glitch, RGB split, noise / static, scanlines, film burn, "
     "shake, blur, colour flash", "fx and burst groups, categories/screen_fx.jpg",
     ["an old CRT television screen", "VHS tape distortion", "a glitch effect with RGB colour split", "TV static noise",
      "scan lines on a screen"]),
    ("overlays", "device", "Persistent overlays and grade: grain, dust, paper / film texture, light leaks, vignette, edge blur, "
     "watermark-like frames", "shot groups, look", ["film grain and dust", "a light leak", "a dark vignette around the picture"]),
    ("segments", "device", "Recurring segments: intro sting, subscribe / like reminder, sponsor read, end card, outro",
     "categories/segments.jpg", ["a subscribe button", "an end screen with video thumbnails", "a sponsor advertisement"]),
    ("camera", "camera", "Camera moves on footage AND graphics: push, pull, pan, tilt / scroll, rotate / 3D orbit, shake, whip, "
     "punch-in", "move groups (camera.json presets)", []),
    ("typography", "type", "Typography per role: titles, chapter cards, captions, labels, quotes, numbers, UI text "
     "(font, weight, case, size, colour, effect)", "zoom on 720p clips (channel clip)", []),
    ("sound", "sound", "Sound design: SFX kinds (whoosh, pop, click, boom, riser, typing, glitch, paper) on which events, "
     "and the music bed", "sound groups, analyze.py sound", []),
]
CATEGORY_KEYS = [c[0] for c in CATEGORIES]
OUTPUT_KINDS = ("device", "preset", "role", "sfx")

GROUP_RE = re.compile(r"^\s*[-*]\s*((?:G|R)\d{3,4})\b(.*)$")
TIME_RE = re.compile(r"([A-Za-z0-9_-]{6,40})\s*@\s*(\d+(?::\d{1,2})*(?:\.\d+)?)")
ID_RE = r"[A-Za-z0-9][A-Za-z0-9_.-]*"


def tsec(s):
    v = 0.0
    for p in str(s).split(":"):
        v = v * 60 + float(p)
    return v


def parse_labels(text):
    """{group id: label text} from LABELS.md (label = after the last '->'; '' when there is none)"""
    out = {}
    for line in text.splitlines():
        m = GROUP_RE.match(line)
        if m:
            rest = m.group(2)
            out[m.group(1)] = rest.rsplit("->", 1)[1].strip() if "->" in rest else ""
    return out


def _one(part):
    """one label -> (kind, value) or (None, error)"""
    p = part.strip().rstrip(".")
    if not p or p == "?":
        return None, "unlabelled"
    m = re.fullmatch(rf"(device|preset|sfx)\s+({ID_RE})(?:\s*[:(-].*)?", p, re.I)
    if m:
        return m.group(1).lower(), m.group(2)
    m = re.fullmatch(r"(base|one-off|oneoff|one off)\s*:\s*(.+)", p, re.I)
    if m:
        why = m.group(2).strip()
        if len(why.split()) < 3:
            return None, f"'{p}': say why in 3 words at least"
        return ("base" if m.group(1).lower() == "base" else "one-off"), why
    m = re.fullmatch(r"same as\s+((?:G|R)\d{3,4})", p, re.I)
    if m:
        return "same", m.group(1).upper()
    return None, f"'{p[:60]}' is not a label (device ID / preset ID / sfx ID / base: why / one-off: why / same as G012)"


def parse_label(label, n_items=None):
    """-> (entries [(scope, kind, value)], errors). scope: 'all', 'rest' or an item number (rare buckets)"""
    label = (label or "").strip()
    if not label or label == "?":
        return [], ["unlabelled"]
    parts = [p for p in re.split(r";\s*(?=#\d|rest\b)", label) if p.strip()]
    ent, err = [], []
    if len(parts) == 1 and not re.match(r"\s*(#\d|rest\b)", parts[0]):
        k, v = _one(parts[0])
        return ([("all", k, v)], []) if k else ([], [v])
    for p in parts:
        m = re.match(r"\s*(#(\d+)(?:\s*,\s*#\d+)*|rest)\s+(.*)$", p)
        if not m:
            err.append(f"'{p[:50]}': a mixed label names items (#3 ...; rest ...)")
            continue
        k, v = _one(m.group(3))
        if not k:
            err.append(v)
            continue
        if m.group(1) == "rest":
            ent.append(("rest", k, v))
        else:
            for n in re.findall(r"#(\d+)", m.group(1)):
                if n_items and not 1 <= int(n) <= n_items:
                    err.append(f"#{n}: the bucket has {n_items} items")
                ent.append((int(n), k, v))
    if n_items and ent and not any(s == "rest" for s, _, _ in ent):
        named = {s for s, _, _ in ent if isinstance(s, int)}
        if len(named) < n_items:
            err.append(f"{n_items - len(named)} item(s) of the bucket have no label: add `rest ...`")
    return ent, err


def resolve(labels, groups):
    """labels {gid: text}, groups {gid: n_items or None} -> (per-group entries, errors {gid: [..]}, outputs {kind: {id: [gids]}})"""
    ents, errs, outs = {}, {}, {"device": {}, "preset": {}, "sfx": {}}
    for g, n in groups.items():
        e, er = parse_label(labels.get(g, ""), n if g.startswith("R") else None)
        if er:
            errs[g] = er
        ents[g] = e
    for g, e in ents.items():
        for scope, k, v in e:
            if k == "same":
                if v not in groups:
                    errs.setdefault(g, []).append(f"same as {v}: no such group")
                elif v == g:
                    errs.setdefault(g, []).append("same as itself")
                elif any(kk == "same" for _, kk, _ in ents.get(v, [])):
                    errs.setdefault(g, []).append(f"same as {v}, which is itself 'same as': point at the labelled one")
                elif not ents.get(v):
                    errs.setdefault(g, []).append(f"same as {v}, which has no label yet")
            elif k in outs:
                outs[k].setdefault(v, []).append(g)
    return ents, errs, outs


def parse_categories(text):
    """{key: answer text} from CATEGORIES.md ('' when the answer line is missing)"""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+([a-z0-9_]+)\b", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, "")
            continue
        m = re.match(r"^\s*answer\s*:\s*(.*)$", line, re.I)
        if m and cur:
            out[cur] = m.group(1).strip()
    return out


def parse_answer(ans):
    """-> dict(state yes/no/open, examples [(vid, t)], outputs [(kind, id)], reason, errors)"""
    a = (ans or "").strip()
    res = {"state": "open", "examples": [], "outputs": [], "reason": "", "errors": []}
    if not a or a == "?":
        res["errors"].append("not answered")
        return res
    parts = [p.strip() for p in a.split("|")]
    head = parts[0].lower()
    if head.startswith("no"):
        res["state"] = "no"
        res["reason"] = " ".join(parts[1:]).strip() or a[2:].strip(" :-")
        if len(res["reason"].split()) < 4:
            res["errors"].append("a `no` needs a reason of 4 words at least (what was looked at)")
        return res
    if not head.startswith("yes"):
        res["errors"].append("start the answer with yes or no")
        return res
    res["state"] = "yes"
    if len(parts) < 3:
        res["errors"].append("yes | VIDEO_ID@MM:SS, ... | device ID (or preset / role / sfx)")
        return res
    res["examples"] = [(m.group(1), tsec(m.group(2))) for m in TIME_RE.finditer(parts[1])]
    if not res["examples"]:
        res["errors"].append("no example time (VIDEO_ID@MM:SS)")
    for chunk in re.split(r"[;,]", " ".join(parts[2:])):
        m = re.match(rf"\s*(device|preset|role|sfx)\s+({ID_RE})", chunk, re.I)
        if m:
            res["outputs"].append((m.group(1).lower(), m.group(2)))
        elif chunk.strip() and res["outputs"]:          # "device a, b": the kind carries on
            m2 = re.match(rf"\s*({ID_RE})\s*$", chunk)
            if m2:
                res["outputs"].append((res["outputs"][-1][0], m2.group(1)))
    if not res["outputs"]:
        res["errors"].append("name the pack output that rebuilds it: device ID / preset ID / role NAME / sfx ID")
    return res


LABELS_HEAD = """# Inventory labels

Label EVERY line after `->` (replace the `?`). One of: `device ID` | `preset ID` (camera moves) | `sfx ID` (sounds) |
`base: why` | `one-off: why` | `same as G012`. A group that mixes things, G### or R###, takes several labels by the numbers on
its sheet: `#3 device bar-chart; #7, #9 one-off: why here; rest base: why here`.
Look at OVERVIEW_*.jpg first (12 groups a page, `analyze.py pack groups REAP`), then at groups/<id>.jpg where the small pictures do not settle it.
A device id may be one the pack already has (D03, L01, C01) or a new one. Every labelled device gets a composition
and a BREAKDOWN.md section: run.py checks both.

"""


def categories_md(existing=None, sheets=None):
    """the CATEGORIES.md template; answers already written are kept. sheets = the names in categories/ that exist, when they are known"""
    old = parse_categories(existing or "")
    L = ["# Category checklist", "",
         "Answer EVERY category after looking at the inventory (INDEX_*.jpg, groups/, categories/<key>.jpg) and the sweep.",
         "`run.py` reads the `answer:` lines and checks them:",
         "- `answer: yes | VIDEO_ID@MM:SS, VIDEO_ID@MM:SS | device ID; device ID2` - examples must lie inside the studied",
         "  spans of sweep.json; `device` ids must be labelled devices with a composition and a BREAKDOWN section.",
         "  Camera answers name `preset ID` (style/camera.json), typography `role NAME` (style.json type_roles +",
         "  theme.css --font-NAME), sound `sfx ID` (style/sfx_map.json, with its music_bed).",
         "- `answer: no | what you looked at and why it is absent` (4 words at least).",
         "A category sheet shows what a picture model ranked highest: it can be wrong both ways. Your eyes decide. A sheet that is named here and",
         "is not in the folder was not made, because nothing ranked for it: look at the OVERVIEW / INDEX pages before you answer no.", ""]
    for key, kind, title, look, _ in CATEGORIES:
        if sheets is not None and key not in sheets and f"categories/{key}.jpg" in look:
            look = look.replace(f"categories/{key}.jpg", f"the OVERVIEW pages (no sheet categories/{key}.jpg: nothing ranked for it)")
        L += [f"## {key}", f"{title}. Look at: {look}.", f"answer: {old.get(key) or '?'}", ""]
    return "\n".join(L)
