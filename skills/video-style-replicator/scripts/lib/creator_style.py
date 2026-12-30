"""creator_style.py - how a channel shows a person: the values of the kit's style/creator.json (used by scripts/creator.py).

BASE is what holds when the file or a value is missing: plain white words, the footage as it was filmed, nothing else. PARTS are the pieces that are
off until the style names them ("pill": {...}); what such a piece leaves out comes from here too. Keys that begin with "_" are notes. Colours are
"#RRGGBB" or "#RRGGBBAA", triples of numbers are red, green, blue. A name that is not known here is reported: a typing error never passes in silence.
"""
import json
import os
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "assets" / "creator"
STATE = Path(os.environ.get("BROLL_STATE_DIR") or Path.home() / ".cache" / "video-style-replicator")

BASE = {
    "output": {"size": [1920, 1080], "fps": 30, "ground": "#000000"},
    "frame": {"face": None, "eyes": None, "sizes": [1.0], "push": 0},
    "natural": True,
    "caption": {"when": "plan", "over": ["person", "clip"], "font": None, "weight": 600, "size": None, "spacing": 0, "colour": "#FFFFFF", "case": None,
                "typographic": True, "at": [.5, .84], "align": "center", "anchor": "middle", "max_words": None, "max_lines": 2, "width": .8, "word_gap": None,
                "line_spacing": 1.15, "line_spacing_low": None, "hold": .4,
                "animation": {"on": False, "by": "word", "lead": .03, "first": 0, "first_time": .07, "time": .3, "move": [0, 0], "move_time": None, "scale": 1},
                "active": None, "strong": None, "box": None, "outline": None,
                "shadow": {"colour": "#000000A0", "blur": .12, "at": [0, .04]}},
    "pill": None,
    "card": {"at": [.78, .5], "h": .5, "mode": "auto", "enter": "fade", "enter_time": .35, "leave": "cut", "leave_time": .25, "delay": 0, "drift": 0, "behind": False,
             "frame": None, "scan": {"line": "#FFFFFF", "glow": "#808080"}},
    "stage": None,
    "window": {"at": [.84, .8], "w": .24, "h": .28, "radius": .08, "border": None, "shadow": None, "face": None, "eyes": None, "enter": "cut", "enter_time": .35},
    "clip": {"zoom": 0, "power": 1, "gain": [1, 1, 1], "sat": 1, "soften": 1},
    "finish": {"grain": 0, "glow": 0, "glow_from": .7, "vignette": 0, "on": ["clip"]},
    "light": None,
    "take": {"pause": .35, "lead": .07, "breath": .22, "language": None, "fillers": None},
    "mask": {"model": None},
}
PARTS = {
    "pill": {"text": None, "font": None, "weight": 500, "size": 27, "spacing": 0, "colour": "#FFFFFF", "ground": "#202020F2", "border": None, "height": 92, "radius": None,
             "pad": [28, 40, 44], "at": [.5, .84], "button": None, "cursor": False, "enter": "rise", "enter_time": .5, "leave": "drop", "leave_time": .4, "press": None},
    "pill.button": {"text": "SUBSCRIBE", "after": "SUBSCRIBED", "font": None, "size": 20, "weight": 700, "spacing": 0, "height": 60, "width": None, "radius": None,
                    "ground": "#FFFFFF", "colour": "#101010", "ground_after": "#B8B8B8", "colour_after": "#101010", "icon": None, "icon_after": None},
    "caption.active": {"colour": None, "box": None, "scale": 1},
    "caption.active.box": {"colour": "#000000", "pad": [.18, .1], "radius": .15, "per": "word"},
    "caption.strong": {"colour": "#FFD400"},
    "caption.box": {"colour": "#000000B0", "pad": [.35, .22], "radius": .2, "per": "line"},
    "caption.outline": {"colour": "#000000", "width": .06},
    "caption.shadow": {"colour": "#000000A0", "blur": .12, "at": [0, .04]},
    "card.frame": {"radius": .03, "border": None, "shadow": {"colour": "#00000080", "blur": 40, "at": [0, 14]}},
    "window.shadow": {"colour": "#00000080", "blur": 40, "at": [0, 14]},
    "stage": {"screen": "#101010", "line": "#FFFFFF", "tube": "#FFFFFF", "glow": "#FFFFFF", "top": [.07, .15], "spot": [.72, .30], "time": .33},
    "light": {"person": {"power": 1, "gain": [1, 1, 1], "sat": 1, "dark": None, "hold": 0, "lift": 0, "soften": 1}, "key": {"side": "left", "amount": 0},
              "room": {"power": 1, "gain": 1, "keep": 1, "cap": 1, "soft": 0, "split": [.10, .34, .62], "dark": [1, 1, 1], "mid": [1, 1, 1], "light": [1, 1, 1], "lamp": None},
              "pool": [], "shade": [], "edge": {"amount": 0, "start": .42, "bottom": 0}, "sharp": 0, "dither": 1},
}
NOTES = {      # what the starter file says beside each value
    "": "How this channel shows a person who talks to the camera, for scripts/creator.py. Measure, then fill in: references/creator.md. Lines that begin with _ are notes; a value that is "
        "taken out goes back to the plain default. Places: parts of the picture, [0, 0] = top left. Colours: #RRGGBB or #RRGGBBAA. File names: beside this file.",
    "output": {"size": "of the film, 1080 x 1920 for a vertical one", "fps": "24, 25, 29.97, 30, 50, 60; the take is brought to it once", "ground": "what shows where no picture lies (split screen)"},
    "frame": {"face": "height of the face (hairline to chin) in parts of the picture; null = as large as it was filmed", "eyes": "[x, y] of the middle between the eyes; null = where they are in the take",
              "sizes": "the sizes the channel cuts between, [1.0, 1.07] = a hard punch-in of 7 %; [1.0] = none", "push": "slow zoom, % a second; 0 = locked"},
    "natural": "true = the footage stays as it was filmed. false only when the person asks in words for another light: then `light` counts",
    "caption": {"when": "plan = only where the plan has captions; always = all the time; never", "over": "always: over which shots, person / clip / effect",
                "font": "ttf, otf or woff2 with a licence that allows it, beside this file; null = Roboto", "weight": "for a variable font", "size": "pixels in the film; null = 6 % of the shorter side",
                "spacing": "between letters, in parts of the size: -0.03", "case": "upper, lower or null = as written", "typographic": "' becomes a real apostrophe",
                "at": "place of the block", "align": "left, center, right", "anchor": "which line stands at the height `at`: first, middle (of the block), last",
                "max_words": "words a line, null = as many as fit; the whole look of one-word captions is max_words 1, max_lines 1", "width": "the widest line, in parts of the picture",
                "word_gap": "between words, in parts of the size; null = the font's own space, 0 for Chinese and Japanese", "line_spacing": "from line to line, in parts of the size", "line_spacing_low": "the same when the upper line has g j p q y; null = no difference",
                "hold": "seconds a text stays after its last word", "animation": "by word / line / page: lead = seconds before the voice, first = strength at once and first_time how fast, time = until full, move = pixels it comes from, scale = size it starts at",
                "active": "the word that is being said (one that grows needs a wider word_gap): {\"colour\": \"#FFD400\", \"scale\": 1.08, \"box\": {\"colour\": \"#E02020\"}}", "strong": "words the plan marks: {\"colour\": \"#FFD400\"}",
                "box": "a ground behind the words: {\"colour\", \"pad\": [x, y], \"radius\", \"per\": line, block or word}, in parts of the size", "outline": "{\"colour\", \"width\": 0.06}", "shadow": "{\"colour\", \"blur\", \"at\": [x, y]} or null"},
    "pill": "the subscribe sign, null = the channel has none. Copy the example below without its underscore. A sign the kit has as an effect of its own goes into the plan as a card instead",
    "card": {"at": "centre of the thing beside the person", "h": "its height", "mode": "auto = alpha when the file has it, else a plain picture; screen = a thing on black, added as light", "enter": "cut, fade, pop, rise, drop, left, right, scan",
             "leave": "the same ways, not scan", "delay": "seconds after the time in the plan", "drift": "slow zoom of the whole picture towards the thing, % a second", "behind": "true = it stands behind the person: needs the mask model",
             "frame": "for a plain picture: {\"radius\": 0.03, \"border\": [6, \"#FFFFFF\"], \"shadow\": {\"colour\", \"blur\": pixels, \"at\": [x, y] pixels}}", "scan": "colours of the line that builds the thing"},
    "stage": "a light tube that pulls a dark screen behind the person. It changes their room: only when they ask for it, needs the mask model. {} = its plain form",
    "window": {"at": "the person in a small window over a graphic (\"window\": true in the plan): its centre", "w": "width", "h": "height; split screen = w 1, h .5, radius 0", "radius": "in parts of its shorter side, 0.5 = round",
               "border": "[pixels, colour]", "face": "height of the face in parts of the window", "eyes": "[x, y] in the window", "enter": "like a card"},
    "clip": {"zoom": "slow zoom of footage, % a second", "power": "the grade of footage that is not the person: curve, then gain (red, green, blue), then colour strength; 1 = untouched"},
    "finish": {"grain": "levels out of 255: 2 is just visible", "glow": "of the bright parts, 0 to 1", "vignette": "how much darker the corners are", "on": "clip, effect; person only when they ask for it: it changes their picture"},
    "light": "only with natural false: the grade of person and room; `creator.py look` writes a first one",
    "take": {"pause": "longer pauses are shortened", "lead": "seconds kept before a word", "breath": "seconds kept after a sentence", "language": "null = heard by itself", "fillers": "sounds to cut, null = the usual ones of the language"},
    "mask": {"model": "file of the person mask, null = the usual place; only for `behind`, `stage` and natural false (REQUIREMENTS.md)"},
}
PILL_EXAMPLE = {"text": "SUBSCRIBE FOR MORE", "font": "fonts/YourFont.ttf", "size": 27, "height": 92, "ground": "#303030", "button": {"ground": "#E02020", "colour": "#FFFFFF"}, "cursor": True, "at": [.5, .84]}


def deep(a, b):
    """b over a, piece by piece"""
    r = dict(a)
    for k, v in (b or {}).items():
        r[k] = deep(r[k], v) if isinstance(v, dict) and isinstance(r.get(k), dict) else v
    return r


def clean(d):
    """without the notes"""
    return {k: clean(v) for k, v in d.items() if not k.startswith("_")} if isinstance(d, dict) else d


def full(d, path=""):
    """every piece that is switched on gets its plain values for what it leaves out"""
    r = {}
    for k, v in d.items():
        p = f"{path}.{k}" if path else k
        r[k] = full(deep(PARTS.get(p, {}), v), p) if isinstance(v, dict) else v
    return r


def unknown(d, base=BASE, path=""):
    out = []
    for k, v in d.items():
        p = f"{path}.{k}" if path else k
        if k not in base:
            out.append(p)
        elif isinstance(v, dict):
            known = PARTS.get(p) or base[k]
            if isinstance(known, dict):
                out += unknown(v, known, p)
    return out


def rgb(c):
    """a colour of the style -> (blue, green, red) from 0 to 1, and how much it covers"""
    if isinstance(c, (list, tuple)):
        return tuple(float(v) for v in c[2::-1]), 1.0
    h = str(c).lstrip("#")
    if len(h) not in (6, 8):
        sys.exit(f"creator.json: {c} is no colour (#RRGGBB or #RRGGBBAA)")
    v = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
    return (v[2], v[1], v[0]), v[3] if len(v) > 3 else 1.0


class Style:
    """the values, and the folder their files lie in"""
    def __init__(s, file=None, over=None):
        s.file = Path(file).resolve() if file else None
        if s.file and s.file.is_dir():
            s.file = next((f for f in (s.file / "creator.json", s.file / "style/creator.json") if f.exists()), s.file / "creator.json")
        d = {}
        if s.file:
            if not s.file.exists():
                sys.exit(f"{s.file} is missing: creator.py init {s.file.parent}")
            try:
                d = clean(json.loads(s.file.read_text(encoding="utf-8-sig")))
            except ValueError as e:
                sys.exit(f"{s.file}: {e}")
        s.dir = s.file.parent if s.file else None
        d = deep(d, clean(over or {}))
        for k in unknown(d):
            print(f"creator.json: `{k}` is not a value of the style, it does nothing", flush=True)
        s.d = full(deep(BASE, d))

    def __getitem__(s, k):
        return s.d[k]

    def part(s, name, over=None):
        """one piece with what a shot of the plan changes in it"""
        return full(deep(s.d[name] or PARTS.get(name, {}), over if isinstance(over, dict) else {}), name)

    def path(s, f):
        """a file named in the style"""
        p = Path(f)
        for q in [p] if p.is_absolute() else [s.dir / p, s.dir.parent / p] if s.dir else [p]:
            if q.exists():
                return q
        sys.exit(f"creator.json names {f}: no such file beside it")


def write(d, note=NOTES, pad=1, path=""):
    """JSON a person can read: short things on one line, the notes above the values they explain"""
    out, sp = [], " " * pad
    for k, v in d.items():
        n = note.get(k) if isinstance(note, dict) else None
        if isinstance(v, dict) and isinstance(n, dict):
            body = [f'{sp} {json.dumps("_" + x)}: {json.dumps(t, ensure_ascii=False)}' for x, t in n.items()]
            body += [f"{sp} {json.dumps(x)}: {json.dumps(y, ensure_ascii=False)}" for x, y in v.items()]
            out.append(f"{sp}{json.dumps(k)}: {{\n" + ",\n".join(body) + f"\n{sp}}}")
        else:
            if isinstance(n, str):
                out.append(f'{sp}{json.dumps("_" + k)}: {json.dumps(n, ensure_ascii=False)}')
            out.append(f"{sp}{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}")
            if k == "pill":
                out.append(f'{sp}"_pill_example": {json.dumps(PILL_EXAMPLE)}')
    return ",\n".join(out)


def init(where, size=None, fps=None):
    """the starter file; an existing one is never written over"""
    p = Path(where)
    f = p if p.suffix == ".json" else p / "creator.json"
    if f.exists():
        sys.exit(f"{f} is there already: change it, or name another file")
    d = deep(BASE, {"output": {**({"size": size} if size else {}), **({"fps": fps} if fps else {})}})
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("{\n" + f' "_": {json.dumps(NOTES[""], ensure_ascii=False)},\n' + write(d) + "\n}\n", encoding="utf-8")
    json.loads(f.read_text(encoding="utf-8"))
    return f
