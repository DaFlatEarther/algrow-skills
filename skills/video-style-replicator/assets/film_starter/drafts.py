"""drafts.py - first versions of all scenes from the plan, the kit and the lists of the material. Copied to shots/ beside film.py, which starts it:

    python shots/film.py tables 12            one page per writer (build/tables/wN.md: scenes, words, the material that fits, the devices with their calls) AND shots/wN.py with a draft of every scene
    python shots/film.py draft w6 | d04 d05   the drafts again, with the material that has arrived since: a scene somebody has changed is never touched
    python shots/film.py go w6 [d04 d05]      the loop of a writer in one call: go.py
    python shots/film.py clips w6             look/w6_clips.jpg: every clip the drafts of w6 use, and the next best ones, as strips with their seconds
    python shots/film.py card                 build/card.md: every device of the kit in three lines (arguments, when, one call)

How a draft is made: the device's own arguments and the demo call in the kit say WHAT an argument is (a clip, a page, boxes with times, lines, a second), the plan's picture text and
`text` say the words on screen, the lists in mat/ say which clip, page, photo or post was found for the line. What cannot be filled is footage for now, with the reason in the comment above the scene."""
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

NOWIN = 0x08000000 if sys.platform == "win32" else 0
PIC, CLIP = (".png", ".jpg", ".jpeg", ".webp", ".svg"), (".mp4", ".webm", ".mov")
STOP = set("a an the of to in on at it its is was were be been and or but so by for with as that this these those there then than he she they them his her their you your we our i had has have did do does not no from into over out up down "
           "what how who which just even will would could can one two clip clips page picture photo real another moment shot over blurred".split())
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
MISS = object()


# ---------------------------------------------------------------- words
def toks(text):
    """[(plain form, first word, last word)]: numbers alike however they are written ($9 .95, nine ninety-five stays apart, seventy-five thousand = 75,000 = 75000)"""
    raw, out = [w for w in re.split(r"\s+", text) if w], []
    for k, w in enumerate(raw):
        if re.match(r",\d{3}\b", w) and out and out[-1][0].isdigit():        # "400" ",000", as some transcripts write it
            out[-1] = (out[-1][0] + w[1:4], out[-1][1], k)
            continue
        w = re.sub(r"[^\w$.%'-]", "", w.lower().replace("’", "'").replace(",", "")).strip("-'")
        if re.fullmatch(r"\$?\.\d+", w.rstrip(".")) and out and re.fullmatch(r"\d+", out[-1][0]):
            out[-1] = (out[-1][0] + w.rstrip(".").lstrip("$"), out[-1][1], k)
            continue
        for q in re.split(r"[-]", w):
            q = q.strip(".$%'")
            m = re.fullmatch(r"(\d[\d.]*)(k|m|bn|million|billion)?", q)
            if m:
                out.append((m[1], k, k))
                out += [({"k": "1000", "m": "million", "bn": "billion"}.get(m[2], m[2]), k, k)] if m[2] else []
            elif q:
                out.append((q, k, k))
    done, n = [], 0
    while n < len(out):
        v, k, last = 0, n, None
        while k < len(out) and (out[k][0] in ONES or out[k][0] in TENS or out[k][0] in ("hundred", "thousand") and last is not None or out[k][0] == "and" and last in ("hundred", "thousand") and k + 1 < len(out) and (out[k + 1][0] in ONES or out[k + 1][0] in TENS)):
            w = out[k][0]
            if w in ONES and last is not None and last not in ("tens", "hundred", "thousand", "and") or w in TENS and last in ("ones", "tens"):
                break
            v = v * 100 if w == "hundred" else v * 1000 if w == "thousand" else v + ONES.get(w, TENS.get(w, 0))
            last, k = w if w in ("hundred", "thousand", "and") else "ones" if w in ONES else "tens", k + 1
        if k > n:
            done.append((str(v), out[n][1], out[k - 1][2]))
            n = k
        else:
            w = out[n][0]
            done.append((re.sub(r"(ies|es|s|ed|ing)$", "", w) if len(w) > 4 else w, *out[n][1:]))
            n += 1
    return done


@lru_cache(None)
def words(text):
    """the plain forms of a text, read once: a film asks for the same 2000 texts some 300 000 times (90 s of the 95 that `tables` took)"""
    return frozenset(x[0] for x in toks(text))


class Lang:
    """how rare a word is in this film: the subject's own name says nothing, 'helicopter' says everything"""
    def __init__(self, texts):
        self.n, self.df = max(1, len(texts)), {}
        for t in texts:
            for w in words(t):
                self.df[w] = self.df.get(w, 0) + 1

    def w(self, tok):
        return .08 if tok in STOP or len(tok) < 2 and not tok.isdigit() else min(1.0, 1.25 / (1 + self.df.get(tok, 0)) ** .33)

    def share(self, want, have):
        """how much of the words `want` is in `have`, 0..1"""
        W, H = words(want), words(have)
        a = sum(map(self.w, W))
        return sum(self.w(x) for x in W & H) / a if a else 0.0

    def both(self, a, b):
        A, B = words(a), words(b)
        return sum(self.w(x) for x in A & B)


# ---------------------------------------------------------------- the kit
def value(node, env):
    """the literal an argument of a demo call is; ... for what only the running demo knows"""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Tuple, ast.List)):
        v = [value(x, env) for x in node.elts]
        return tuple(v) if isinstance(node, ast.Tuple) else v
    if isinstance(node, ast.Dict):
        return {value(k, env): value(v, env) for k, v in zip(node.keys, node.values) if k is not None}
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "dict":
        return {k.arg: value(k.value, env) for k in node.keywords if k.arg}
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "f" and len(node.args) == 4:      # f(x0, y0, x1, y1): a box moved by the demo's own crop
        return tuple(value(a, env) for a in node.args)
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("int", "round", "float") and node.args:
        return value(node.args[0], env)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = value(node.operand, env)
        return -v if isinstance(v, (int, float)) else ...
    if isinstance(node, ast.JoinedStr):
        return "text"
    if isinstance(node, ast.Name):
        return env.get(node.id, ...)
    if isinstance(node, ast.BinOp):
        a, b = value(node.left, env), value(node.right, env)
        if isinstance(node.op, (ast.Mult, ast.Div)) and all(isinstance(q, (int, float)) for q in (a, b)) and b:
            return a * b if isinstance(node.op, ast.Mult) else a / b
        return a + b if isinstance(node.op, ast.Add) and type(a) is type(b) and isinstance(a, (str, int, float, tuple, list)) else a if isinstance(a, (int, float)) else ...
    return ...


class Device:
    def __init__(self, id_, file, fn, text, doc, call=None, env=None, src=""):
        self.id, self.file, self.name, self.doc = id_, file, fn.name, " ".join((ast.get_docstring(fn) or doc or "").split())
        a, d = fn.args.args[4:], fn.args.defaults
        d = [None] * (len(fn.args.args) - len(d)) + list(d)
        self.args = [(x.arg, MISS if q is None else value(q, {})) for x, q in zip(a, d[4:])] + [(x.arg, MISS if q is None else value(q, {})) for x, q in zip(fn.args.kwonlyargs, fn.args.kw_defaults)]
        self.args = [(n, v) for n, v in self.args if n not in ("ref", "why", "device", "meta")]
        self.demo, self.call, self.length = {}, "", None
        if call is not None:
            names = [x.arg for x in fn.args.args]
            self.demo = {n: value(v, env) for n, v in [*zip(names, call.args), *((k.arg, k.value) for k in call.keywords if k.arg)]}
            a, b = self.demo.get(names[2]), self.demo.get(names[3])
            self.length = (b - a) / __import__("film").FPS if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b - a > 20 else None
            seg = [ast.get_source_segment(src, x) or "" for x in call.args[4:]] + [f"{k.arg}={ast.get_source_segment(src, k.value)}" for k in call.keywords if k.arg not in ("line", "type", "subject", "ref", "why", "role", "texts", "layers", None)]
            self.call = re.sub(r"\s+", " ", f"{self.name}(B, i, *F(i), " + ", ".join(seg) + ")")

    def signature(self):
        lit = lambda v: "" if v is MISS else "=…" if v is ... or len(repr(v)) > 24 else "=" + repr(v)
        return f"{self.name}(B, i, *F(i), " + ", ".join(n + lit(v) for n, v in self.args) + ", **M(i))"

    def card(self, long=420):
        doc = re.sub(r"^" + self.id + r"\W*", "", self.doc)
        cut = lambda s, n: s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " …"
        return f"**{self.id}** `from {self.file} import {self.name}`: {cut(doc, long)}\n    {cut(self.signature(), 420)}" + (f"\n    demo: {cut(self.call, 330)}" if self.call else "")


def devices(folder):
    """{D07: Device}: read from the files, nothing is started"""
    folder, trees, out, calls = Path(folder), {}, {}, {}
    for f in sorted(folder.glob("*.py")):
        try:
            src = f.read_text(encoding="utf-8")
            trees[f] = (src, ast.parse(src))
        except (SyntaxError, UnicodeDecodeError):
            continue
    for f, (src, t) in trees.items():
        env = {}
        for n in t.body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                env[n.targets[0].id] = value(n.value, env)
        for n in ast.walk(t):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) > 3 and (f.stem.startswith("demo") or n.func.id not in calls):
                calls.setdefault(n.func.id, (n, env, src)) if not f.stem.startswith("demo") else calls.__setitem__(n.func.id, calls[n.func.id] if n.func.id in calls and calls[n.func.id][2] == src else (n, env, src))
    for f, (src, t) in trees.items():
        m = re.match(r"([a-z])(\d{2,3})(?!\d)", f.stem)
        if not m:
            continue
        fns = [n for n in t.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_") and len(n.args.args) > 4 and n.args.args[0].arg.lower() in ("b", "book", "sb")]
        shot = [n for n in fns if [x.arg for x in n.args.args[2:4]] == ["a", "b"]]        # a scene (book, sid, a, b, ...), not a brick of the device like pen(book, P, marks)
        fns = shot or fns
        demo = lambda n: n.name in calls and [x.arg for x in n.args.args][1:2] == ["sid"]
        fns.sort(key=lambda n: (not demo(n), n.name not in calls))
        for n in fns[:1]:
            out[m[1].upper() + m[2]] = Device(m[1].upper() + m[2], f.stem, n, src, ast.get_docstring(t), *calls.get(n.name, (None, {}, "")))
    try:                                                       # a kit of version 4 has several effects in one file: style.json names the function
        listed = json.loads((folder.parents[1] / "style.json").read_text(encoding="utf-8")).get("devices") or []
    except (OSError, ValueError):
        listed = []
    for d in listed:
        c = re.match(r"(\w+)\.(\w+)", str(d.get("call") or ""))
        src, t = trees.get(folder / f"{c[1]}.py", ("", None)) if c and d.get("id") not in out else ("", None)
        n = next((n for n in t.body if isinstance(n, ast.FunctionDef) and n.name == c[2] and len(n.args.args) > 4), None) if t else None
        if not n:
            continue
        got = calls.get(n.name, (None, {}, ""))
        for f, (s, u) in trees.items() if not got[0] else ():
            q = next((q for q in ast.walk(u) if isinstance(q, ast.Call) and isinstance(q.func, ast.Attribute) and q.func.attr == n.name and q.args), None)
            if q:                                              # m.effect(*a, "clip.mp4"): the four of the scene come in one
                got = (ast.Call(q.func, [ast.Constant(None)] * 4 + q.args[1:], q.keywords) if isinstance(q.args[0], ast.Starred) else q, {}, s)
                break
        out[d["id"]] = Device(d["id"], c[1], n, src, ast.get_docstring(t), *got)
    return out


# ---------------------------------------------------------------- the material
class Thing:
    """one file or post of the lists: name, kind (clip, page, photo, cut, logo, post), what is seen, address, the script's words it was found for"""
    def __init__(self, name, kind, seen="", url="", hint="", part="", length=None, clean=None, at=None, row=None):
        self.name, self.kind, self.seen, self.url, self.hint, self.part, self.length, self.at, self.row = name, kind, seen, url, hint, part, length, at, row
        self.clean, self.used, self.runs = clean or (0.0, length), [], []       # runs: [(address, from, to)] = the seconds of the source, one after the other


def seconds_of(text):
    m = re.search(r"\+\s?(?:(\d+):)?(\d+(?:\.\d+)?)", text)
    return (int(m[1] or 0) * 60 + float(m[2])) if m else None


def material(film, assets):
    """every line of mat/*.md whose first field is a file of the project, and mat/posts.json. The fields stand in any order behind the name"""
    out, have = {}, {p.name: p for p in Path(assets).iterdir()} if Path(assets).is_dir() else {}
    for f in sorted((Path(film) / "mat").glob("*.md")):
        if re.fullmatch(r"w\d+|used", f.stem):
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            c = [x.strip(" `-*") for x in line.split("|")]
            name = c[0].split("/")[-1]
            if len(c) < 3 or name not in have and not any(name + e in have for e in (*PIC, *CLIP)):
                continue
            name = name if name in have else next(name + e for e in (*PIC, *CLIP) if name + e in have)
            stem, url = Path(name).stem, re.search(r"https?://[^\s|)]+", line)
            head = line.split(url[0])[0] if url else line
            q = re.findall(r"[\"“]([^\"”]{4,})[\"”]", "|".join(c[2:]).split(url[0])[-1] if url else "|".join(c[2:]))
            part = re.findall(r"\b(?:Part |P)(\d+)\b|\b(Open|Opening)\b", line.split(url[0])[-1] if url else line)
            n = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:s\b|\||,|$)", " | ".join(c[1:2]))
            length = float(n[1]) if n and Path(name).suffix in CLIP else None
            u = re.search(r"\buse(?: only)?(?: from)? (\d+(?:\.\d+)?)(?:\s*(?:to|-)\s*(\d+(?:\.\d+)?))?", " ".join(c[1:3]))
            clean = (float(u[1]), float(u[2]) if u[2] else length) if u else (0.0, length)
            kind = "clip" if Path(name).suffix in CLIP else "page" if (Path(assets) / (stem + ".json")).exists() and not re.match(r"(ph|photo|cut|logo|icon|av)_", stem) else \
                "cut" if stem.startswith("cut") else "logo" if re.match(r"(logo|icon)", stem) else "av" if stem.startswith("av_") else "photo"
            seen = max(head.split("|")[1:], key=len, default="").strip() if len(c) > 2 else ""
            key = stem if kind in ("clip", "page") else name
            new = Thing(key, kind, seen, url[0] if url else "", " / ".join(q), next((a or "0" for a, b in part), ""), length, clean, seconds_of(line.split(url[0])[-1][:40]) if url else None)
            if f.stem.startswith("clips_index"):               # measured, not described: it only fills what the lists left open
                new.seen = re.sub(r"^clip_|_", " ", stem)
            new.runs = [(m[1], float(m[2]), float(m[3])) for m in re.finditer(r"(https?://\S+) (\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)(?= |$)", line)] if kind == "clip" else []
            new.at = new.runs[0][1] if new.runs else new.at
            old = out.get(key)
            if old and new.runs:                               # the same name cut again: the last order is the file that lies there
                old.url, old.at, old.length, old.runs, old.seen = new.url, new.at, new.length or old.length, new.runs, new.seen or old.seen
                old.clean = (0.0, old.length)
                continue
            if old and (len(old.seen) + len(old.hint) >= len(new.seen) + len(new.hint)):
                old.url, old.at, old.length = old.url or new.url, old.at if old.at is not None else new.at, old.length or new.length
                if old.clean[1] is None:
                    old.clean = (old.clean[0], old.length)
            else:
                out[key] = new
    for n in have:                                  # not listed yet, but there: found by its name
        stem, ext = Path(n).stem, Path(n).suffix.lower()
        if re.match(r"(clip|page|ph|photo|cut|logo|icon)_", stem) and not stem.endswith("_strip") and stem not in out and n not in out and not re.search(r"_(dark|grey|inv|light)$", stem):
            kind = "clip" if ext in CLIP else "page" if ext in PIC and (Path(assets) / (stem + ".json")).exists() else "cut" if stem.startswith("cut") else "logo" if re.match(r"(logo|icon)", stem) else "photo" if ext in PIC else None
            if kind and (kind != "page" or ext in PIC):
                out[stem if kind in ("clip", "page") else n] = Thing(stem if kind in ("clip", "page") else n, kind, re.sub(r"^\w+?_|_", " ", stem))
    pj = Path(film) / "mat" / "posts.json"
    for p in (json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else []):
        p = {k: v for k, v in p.items() if v is not None}
        if p.get("text"):
            m = re.search(r"part (\d+)", str(p.get("for", "")), re.I)
            out["post:" + str(p.get("id") or p["text"][:20])] = Thing(str(p.get("id") or p["text"][:20]), "post", f"{p.get('name', '')} {p['text']}", p.get("url", ""), str(p.get("for", "")), m[1] if m else "", row=p)
    return out


# ---------------------------------------------------------------- one scene
class Need(Exception):
    pass


LEAD = r"(?:title|date|tag|sentence|question|labels?|chart|strip|quote|caption|words?|text|headline|card|counter)"


def on_screen(x):
    """the words the plan wants on screen: its own `text`, else what stands behind 'title', 'tag', 'date' ... in the picture text, else a run of capitals"""
    t = x.get("text") or x.get("texts")
    if t:
        t = t if isinstance(t, list) else str(t).split("/")
        return [str(q.get("text", "") if isinstance(q, dict) else q).strip() for q in t if q]
    s = x.get("subject", "")
    got = " / ".join(m.strip(" ,") for m in re.findall(r"\b" + LEAD + r":\s+((?!(?:the|a|an|his|her|exact|real) )[^;(]{4,}?)(?=, " + LEAD + r"\b|[;(]|$)", s))
    got = got or " / ".join(m.strip(" ,") for m in re.findall(r"\b" + LEAD + r"\s+(?=[\"“'A-Z0-9$])(.+?)(?=\s+(?:over|with|on|in|under|behind|from|leaves|card)\s+(?=[a-z\d$'\"‘“])|[;(]|, (?:the|then|each|" + LEAD[3:-1] + r")\b|$)", s))
    if not got:
        run = re.findall(r"(?:(?<![\w$])[A-Z0-9$][A-Z0-9$.,:’'&-]*\b[?!.]?(?:\s*/\s*|\s+)?){2,}", s)
        got = " / ".join(r for r in run if re.search(r"[A-Z]{3}", r))
    return [q.strip(" \"“”") for q in re.split(r"\s*/\s*" if "/" in got else r",\s(?=[A-Z]{3})", got) if q.strip()]


class Draft:
    """fills one call. `film` = the module film.py with its F, W, D, DONE"""
    def __init__(self, film, i, stuff, lang, scores, taken):
        self.film, self.i, self.x, self.stuff, self.lang, self.scores, self.taken = film, i, film.T[i], stuff, lang, scores, taken
        a, b = film.F(i)
        self.waits = False
        self.d, self.done, self.notes, self.mine, self.imports = (b - a) / film.FPS, film.DONE(i), [], [], set()
        self.said = [(w["word"], w["start"] - a / film.FPS, w["end"] - a / film.FPS) for w in film._WORDS if a / film.FPS - .1 <= w["start"] < b / film.FPS - .05]
        self.speech = " ".join(w[0] for w in self.said)
        self.t = toks(self.speech)
        self.text, self.spans, self.pre, self.used_ph = on_screen(self.x), {}, [], []
        self.page = self.size = self.post = self.last_pic = None

    # --- seconds, always as W(i, "words")
    def word(self, k, end=False, plus=0.0):
        k = max(0, min(k, len(self.said) - 1))
        if not self.said:
            return f"{self.d / 2:.2f}"
        clean = lambda q: re.sub(r"[^\w$' ]", "", q.replace("’", "'")).strip()
        want = self.said[k][2 if end else 1]
        for lo, hi in ((k, k), (k - 1, k) if end else (k, k + 1), (k - 2, k) if end else (k, k + 2)):
            if lo < 0 or hi >= len(self.said):
                continue
            q = " ".join(clean(w[0]) for w in self.said[lo:hi + 1])
            try:
                if q and all(q.split()) and abs(self.film.W(self.i, q, end=end) - want) < .02:
                    return f'W(i, "{q}"{", end=True" if end else ""})' + (f" {'+' if plus > 0 else '-'} {abs(plus):.2f}".replace(" 0.", " .") if plus else "")
            except SystemExit:
                pass
        q = clean(self.said[k][0])
        return f'W(i, "{q}"{", end=True" if end else ""}, after={max(0, self.said[k][1] - .05):.2f})' + (f" {plus:+.2f}" if plus else "")

    def span(self, text, lo=0):
        """(first, last) said word that belongs to a text, or None"""
        W, best, run, a, hit = {x[0] for x in toks(text)}, (0.0, None, 0), 0.0, None, set()
        for tok, k0, k1 in self.t:
            if k0 < lo:
                continue
            v = self.lang.w(tok) if tok in W and not (run > 0 and tok in hit) else -.22
            if tok in W and tok not in STOP and 0 < v < .3:
                v = .3
            if run <= 0:
                run, a = 0.0, (k0 if tok in W and tok not in STOP else None)
            run = run + v if a is not None else 0.0
            hit = {tok} if run == v else hit | {tok}
            if a is not None and tok in W and tok not in STOP and run > best[0]:
                best = (run, (a, k1), len(hit & W - STOP))
        own = len(W - STOP)
        return best[1] if best[0] >= .28 and (best[2] > 1 or own <= 3 or any(c.isdigit() for c in "".join(W)) and own <= 8) else None

    def times(self, text, lead=0.0):
        """(expression of the start, of the end, second of the start) of a text: when its words are said, else the first strong word to the last one in time"""
        s = self.span(text) if text else None
        if s is None:
            n = next((k for k, w in enumerate(self.said) if toks(w[0]) and toks(w[0])[0][0] not in STOP and w[1] >= 0), 0)
            m = max((k for k, w in enumerate(self.said) if w[2] <= self.done + .05), default=n)
            s = (n, max(n, m))
        a, b = s
        need = min(.03 * len(text or ""), .55 * self.d)                      # a long text on one short word: it takes the words round it
        while self.said and self.said[b][2] - self.said[a][1] < need:
            if b + 1 < len(self.said) and self.said[b + 1][2] <= self.done:
                b += 1
            elif a and self.said[a - 1][1] >= .1:
                a -= 1
            else:
                break
        e = f"min({self.word(b, True)}, DONE(i) - .15)" if self.said and self.said[b][2] > self.done - .15 else self.word(b, True)
        return self.word(a, plus=-lead), e, self.said[a][1] if self.said else 0.0

    # --- things
    def rank(self, kind, extra="", over=None):
        out = []
        for t in self.stuff.values():
            if t.kind != kind or t.used and kind != "clip" and kind not in ("logo", "av"):
                continue
            s = self.scores[self.i].get(t, 0.0) if over is None and not extra else score(self.lang, dict(self.x, subject=extra or self.x.get("subject", "")), over or self.speech, t)
            s += .5 * self.lang.both(extra, f"{t.name.replace('_', ' ')} {t.seen}") if extra else 0
            top = self.scores["best"].get(t, 0.0)
            out.append((s - .6 * max(0.0, top - s - .15), t))
        return sorted(out, key=lambda q: (-q[0], q[1].name))

    def room(self, t, need):
        """(first free second of a clip, seconds left), after what other scenes took"""
        a, b = t.clean[0], t.clean[1] or t.length or 6.0
        for x0, x1 in sorted(t.used):
            if x0 - .4 < a + need and x1 > a:
                a = x1 + .3
        return a, b - a

    def clip(self, extra="", need=None, over=None):
        need = need or self.d
        move = .5 if (self.x.get("arrive") or "cut").split()[0] not in ("cut", "") else .1
        best = None
        for s, t in self.rank("clip", extra, over)[:14]:
            a, left = self.room(t, need)
            full = left >= need + move - .05
            v = s + (.2 if "close" in t.seen and "name" in dict(self.dev.args if self.dev else ()) else 0) - (0 if full else .5) - (.45 if t.used else 0) - (.7 if t in self.mine else 0)
            if left > .9 and (best is None or v > best[0]):
                best = (v, t, a + move if left >= need + move else a, left)
        if not best or best[0] < .12:
            near = re.search(r"\d+", str(self.x.get("chapter", "")))
            for t in self.stuff.values():
                if t.kind == "clip" and self.room(t, need)[1] >= min(need + move, 5.0):
                    v = (0 if t.used else .1) + (.3 if t.part == (near[0] if near else "0") else 0) + .1 * self.lang.both(self.speech, t.seen)
                    if best is None or best[0] < .12 or best[0] == best[0] and v > best[0] - .12:
                        best = (.12 + v, t, self.room(t, need)[0] + move, self.room(t, need)[1])
            if self.waits and (best is None or best[0] < .7):               # its own file is still on its way: the name is fixed, the scene is written
                own = next((n for n in given(self.x) if n.startswith("clip")), f"clip_{self.i}")
                name = own + "".join(("_" if own != f"clip_{self.i}" else "") + "bcde"[k - 1] for k in [sum(q.name.startswith(own) for q in self.mine)] if k)
                if name not in self.stuff:
                    self.notes.append(f"WAITS for {name}: {(extra or self.x.get('subject', ''))[:60]}" + (f"; nearest now {best[1].name}" if best else ""))
                    best = (1.0, Thing(name, "clip", "not there yet", length=need + move), move, need)
            elif best and best[0] < .7:
                self.notes.append(f"NOTHING FITS, {best[1].name} only holds the place: " + (extra or self.x.get("subject", ""))[:60])
        if not best or best[0] < .12:
            raise Need("no clip fits: " + (extra or self.x.get("subject", ""))[:70])
        v, t, a, left = best
        t.used.append((a, a + min(need, left)))
        self.mine.append(t)
        self.last_in, self.last_left = round(a, 2), left
        if left < need - .05:
            self.notes.append(f"{t.name} has only {left:.1f} s")
        if v < .5 and not any(t.name in q for q in self.notes):
            self.notes.append(f"{t.name}: weak match, look")
        return t

    def thing(self, kind, extra=""):
        r = self.rank(kind, extra)
        if not r or r[0][0] < .12:
            raise Need(f"no {kind} fits: " + (extra or self.x.get("subject", ""))[:70])
        t = r[0][1]
        t.used.append((0, 0))
        self.mine.append(t)
        if r[0][0] < .5:
            self.notes.append(f"{t.name}: weak match, look")
        return t

    def take_page(self):
        if self.page:
            return self.page
        two = {"head", "sent"} <= {n for n, _ in self.dev.args}
        own = self.stuff.get("page_" + self.i)                                  # the piece the plan cut for this scene
        if own and (self.film.ASSETS / f"{own.name}.json").exists() and self.film.boxes(own.name)[1]:
            self.size, self.bx = self.film.boxes(own.name)
            self.page = own
            own.used.append((0, 0))
            self.mine.append(own)
            self.pre.append(f'size, bx = boxes("{own.name}")')
            return own
        for s, t in sorted(self.rank("page")[:8], key=lambda q: -q[0] + (.6 if two and len(self.film.boxes(q[1].name)[1]) < 2 else 0)):
            size, bx = self.film.boxes(t.name)
            if s < .12:
                break
            if bx:
                self.page, self.bx, self.size = t, bx, size
                t.used.append((0, 0))
                self.mine.append(t)
                self.pre.append(f'size, bx = boxes("{t.name}")')
                if s < .5:
                    self.notes.append(f"{t.name}: weak match, look")
                return t
        raise Need("no page fits: " + self.x.get("subject", "")[:70])

    def phrase(self, head=False, number=False):
        """the phrase of the page that belongs to what is said; each one once"""
        self.take_page()
        y = lambda p: self.bx[p][0][1]
        high = lambda p: max(b[3] - b[1] for b in self.bx[p])
        left = [p for p in self.bx if p not in self.used_ph and not any(p in q or q in p for q in self.used_ph)]
        if not left:
            return None
        top = max(map(high, left))
        if head:
            left = [p for p in left if high(p) >= top * .92]
        want = self.x.get("subject", "")
        fit = lambda p: (.5 * min(1, len(toks(p)) / 4) if head else 0) + .4 * self.lang.both(p, want) + self.lang.both(p, self.speech) + .3 * self.lang.share(p, self.speech) - (y(p) / 9000 if head else 0) + (.8 if number and re.search(r"\d", p) else 0) - .012 * max(0, len(p) - (90 if head else 60))
        p = max(left, key=fit)
        self.used_ph.append(p)
        return p

    def lit(self, p):
        return f"bx[{json.dumps(p, ensure_ascii=False)}]"

    # --- one argument after its form in the demo
    def is_time(self, n):
        return bool(re.fullmatch(r"(on|at|end|start|t0|t1|off|mark_on|turn|brk|curl|rise|count_on|leave|switch)\d?|.*_(on|end|at|off)\d?|(on|end|at)_.*|.*\don", n))

    def fill(self, n, v, kit):
        """the text of the argument `n`, whose value in the demo is `v`"""
        low = n.lower()
        if self.post and low in ("name", "handle", "av", "avatar", "date", "stats", "verified_badge", "verified", "text", "quote", "at_name"):
            return self.of_post(low, v)
        if self.has_post and low in ("name", "handle", "av", "avatar", "date", "stats", "verified_badge"):
            self.take_post()
            return self.of_post(low, v)
        if low in ("file", "page", "capture") and isinstance(v, str) and v.lower().endswith(PIC) and {"quote", "head", "headline", "sent", "sentence", "phrase", "marks"} & {q for q, _ in self.dev.args}:
            t = self.take_page()
            self.pre = [q for q in self.pre if not q.startswith("size, bx = ")]
            if hasattr(self.film, "paper") and any(isinstance(q, str) and q.lower() in ("#fff", "#ffffff", "white") or a == "beside" for a, q in self.dev.args) and coloured(self.film.ASSETS / f"{t.name}.png"):
                return f'paper("{t.name}") + ".png"'                              # a white page device, a page on a coloured ground: black on white, the boxes go along
            return f'"{t.name}.png"'
        if self.page and low in ("quote", "head", "headline", "sent", "sentence", "phrase") and (isinstance(v, str) or v in (MISS, ...)):          # a phrase of the page itself: the device finds its boxes
            p = self.phrase(head=low.startswith("head")) or (self.used_ph[-1] if self.used_ph else self.miss(n))
            self.spans[low] = p
            return json.dumps(p, ensure_ascii=False)
        if self.page and low == "marks" and isinstance(v, (list, tuple)) and v and isinstance(v[0], (list, tuple)) and len(v[0]) == 3 and not isinstance(v[0][0], (int, float)):      # (phrase or boxes, from, to)
            said = next((self.spans[q] for q in ("quote", "sent", "sentence", "phrase") if q in self.spans), None)      # the marker runs over the lines that are quoted
            if said:
                left = [q for q in self.bx if q not in self.used_ph and not any(q in u or u in q for u in self.used_ph)]
                if left:
                    self.notes.append(f"the page also has {left[0]!r}")
            p = said or self.phrase() or self.used_ph[-1]
            a, b, _ = self.times(p)
            return f"[({json.dumps(p, ensure_ascii=False)}, {a}, {b})]"
        film_too = any(isinstance(q, str) and q.lower().endswith(".mp4") for q in self.dev.demo.values())
        if isinstance(v, str) and (v.lower().endswith(".mp4") or film_too and v.lower().endswith(PIC) and low in ("old", "new", "under", "one", "two", "back")):
            c = self.clip()
            q = next((q for q in (low + "_in", "clip_in") if q in dict(self.dev.args) and q not in self.named), None)
            if q:
                self.named[q] = f"{self.last_in:g}"
            return f'"{c.name}.mp4"'
        if isinstance(v, str) and v.lower().endswith(PIC) and low in ("scene", "bg", "ground", "back", "behind"):
            try:
                return self.picture(low, v)
            except Need:
                return f'blurred("{self.clip().name}")'
        if v is ... and low in ("text", "title", "quote", "label", "caption"):
            v = ""
        if low.endswith("_size") and self.last_pic:
            return f"pic({self.last_pic})"
        if low in ("size", "wh"):
            return "size" if self.page else f'pic("{self.photo.name}")' if getattr(self, "photo", None) else self.miss(n)
        if low in ("w", "hw") and self.page or low in ("h", "hh") and self.page:
            return f"size[{0 if low in ('w', 'hw') else 1}]"
        if low.endswith("_in") and not isinstance(v, str):
            return None                                                     # written with its clip
        if low in ("clip", "clips", "clip1", "clip2", "clip_a", "clip_b", "video", "footage", "next_clip") or isinstance(v, str) and (kit / (v + ".mp4")).exists():
            if low in ("clips",) or isinstance(v, (list, tuple)):
                return "[" + ", ".join(f'"{self.clip(need=2.0).name}"' for _ in v) + "]"
            extra = self.halves[0 if re.search(r"(1|_a|left)$", low) else 1] if self.halves and re.search(r"(1|2|_a|_b|left|right)$", low) else ""
            c = self.clip(extra)
            for q in (low + "_in", re.sub(r"clip", "in", low), "clip_in"):
                if q in dict(self.dev.args) and q not in self.named:
                    self.named[q] = f"{self.last_in:g}"
                    break
            return f'"{c.name}"'
        if low == "light" and self.dark_page:
            self.take_page()
            return "inv"
        if isinstance(v, str) and v.lower().endswith(PIC) or v is MISS and re.search(r"(img|page|photo|picture|cutout|icon|logo|ground)", low):
            return self.picture(low, v)
        if low in ("points", "ticks") and (v is ... or isinstance(v, (list, tuple))):
            return self.chart(n, v[0] if isinstance(v, (list, tuple)) and v else ())
        if low == "month":
            m = re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b", self.x.get("subject", "") + " " + self.speech)
            return json.dumps(m[1].upper()) if m else self.miss(n)
        if v is ... and re.search(rf"\b{low}\b[^.;]{{0,24}}= ?\(png", self.dev.doc):
            t = self.picture(low, "x.png")
            return f"({t}, *pic({t}))"
        if v is ... and re.search(rf"\b{low}\b[^.;]{{0,24}}: html", self.dev.doc):
            self.notes.append(f"{n} is empty: html of a group of cut-outs")
            return '""'
        if low in ("n0", "n1", "number", "total", "amount") and isinstance(v, (int, float)):
            N = [float(q.replace(",", "")) for q in re.findall(r"\d[\d,]*(?:\.\d+)?", re.sub(r"\b(?:19|20)\d\d\b", "", self.x.get("subject", ""))) if q]
            k = 1 if low == "n1" and len(N) > 1 else 0
            return f"{N[k]:g}" if N and not (low == "n0" and len(N) < 2) else "0" if low == "n0" else f"{v:g}"
        if isinstance(v, (list, tuple)) and v and low not in ("size",):
            return self.rows(n, v)
        if isinstance(v, str) or v is MISS and low in ("text", "title", "name", "sub", "label", "value", "question", "head", "quote", "caption", "date", "month"):
            return self.words(n, v)
        if self.is_time(low):
            return self.second(low)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return f"{v:g}"
        return self.miss(n)

    def miss(self, n):
        raise Need(f"{self.dev.id} needs `{n}`")

    def take_post(self):
        if self.post:
            return self.post
        t = self.thing("post")
        self.post = t.row
        return self.post

    def of_post(self, n, v):
        p = self.post
        date = str(p.get("date", ""))[:10]
        try:
            y, m, d = map(int, date.split("-"))
            date = f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[m - 1]} {d}, {y}"
        except ValueError:
            pass
        num = lambda k: f"{p[k]:,}" if isinstance(p.get(k), int) else ""
        if n in ("text", "quote"):
            return json.dumps(p["text"], ensure_ascii=False)
        return {"name": json.dumps(p.get("name", ""), ensure_ascii=False), "handle": json.dumps("@" + p.get("handle", "").lstrip("@")), "av": json.dumps(p["avatar"]) if p.get("avatar") else "None", "avatar": json.dumps(p.get("avatar") or ""),
                "date": json.dumps(date), "stats": f"dict(reply={num('replies')!r}, rt={num('retweets')!r}, like={num('likes')!r})", "verified_badge": str(bool(p.get("verified"))), "verified": str(bool(p.get("verified")))}.get(n) or json.dumps("")

    def picture(self, n, v):
        self.last_pic = self.picture_(n, v)
        return self.last_pic

    def picture_(self, n, v):
        if re.search(r"^(img|page|page_img|headline|head)$|page", n) and "photo" not in n and any(t.kind == "page" for t in self.stuff.values()):
            try:
                self.take_page()
                need_dark = self.dark_page
                white = re.search(r"white (?:letters )?on black", self.dev.doc)
                if need_dark:
                    self.pre.append(f'grey, inv, black = dark("{self.page.name}")')
                    return "black" if white else "grey"
                return f'"{self.page.name}.png"'
            except Need:
                if n not in ("img", "headline"):
                    pass
                else:
                    raise
        if n == "ground":
            c = next((t for t in self.mine if t.kind == "clip"), None) or next((t for s, t in self.rank("clip")[:1]), None)
            return f'blurred("{c.name}")' if c else self.miss(n)
        who = self.person() if not re.search(r"icon|logo|ground", n) else ""
        kinds = ("logo", "cut", "photo") if re.search(r"icon|logo", n) else ("cut", "logo", "photo") if re.search(r"cut|left|right|hero|fly", n) else ("photo", "page")
        for k in kinds:
            try:
                t = self.thing(k, self.halves[n.endswith(("2", "right"))] if self.halves else who)
                self.photo = t
                return f'"{t.name}{".png" if k == "page" else ""}"'
            except Need:
                continue
        return self.miss(n)

    def person(self):
        """the name of the picture text that is also said"""
        return next((" ".join(q) for q in re.findall(r"\b([A-Z][a-z]+) ([A-Z][a-z]+)\b", self.x.get("subject", "")) if self.span(" ".join(q))), "")

    def words(self, n, v):
        used = self.spans.setdefault("texts", [])
        left = [t for t in self.text if t not in used]
        if not left and not used and n in ("name", "title", "person"):
            left = [self.person()] if self.person() else []
            left = [q.upper() if isinstance(v, str) and v.isupper() else q for q in left]
        if not left:
            if dict(self.dev.args).get(n, MISS) is not MISS:
                return '""' if n in ("small", "sub", "label") and used else None
            return self.miss(n)                                              # never the narration as a caption
        t = left[0]
        used.append(t)
        if self.dev and {"points", "ticks"} & {q for q, _ in self.dev.args} and ":" in t:
            t = t.split(":")[0]                                              # the title of a chart, its numbers go into the points
        if isinstance(v, str) and "\n" in v:
            t = "\n".join(left if len(left) > 1 else t.split())
            used += left
        self.spans[n] = t
        return json.dumps(t, ensure_ascii=False)

    def second(self, n):
        """a second: of the text or the page words it belongs to by its name (sub_on, on_head), else of the first text"""
        key = re.sub(r"_?(on|end|at|off)_?|\d$", "", n)
        t = self.spans.get(key) or next((q for k, q in self.spans.items() if key and k.startswith(key + "_")), None) or self.spans.get("first") or next((v for k, v in self.spans.items() if k != "texts" and isinstance(v, str)), "") or " ".join(self.text)
        a, e, s0 = self.times(t, 0 if n.startswith("on_") else .1)
        if re.search(r"end|off|t1", n):
            return e
        ask = self.dev.demo.get(n)
        if isinstance(ask, tuple) and len(ask) == 2 and n not in ("on", "at") and all(isinstance(q, (int, float)) for q in ask):
            a, e, _ = self.times("" if self.post else t)
            return f"({a}, {e})"
        if isinstance(ask, (list, tuple)) or n == "on" and re.search(r"\bon\b ?= ?(?:the )?(?:second|start) of (?:each|every) word|one start per word|start of each word", self.dev.doc):
            return self.each(t)
        return a if s0 >= .12 else "0.1"

    def headline(self):
        """is the first of the two phrases really bigger than the text under it?"""
        h = [max(b[3] - b[1] for b in self.bx[p]) for p in self.used_ph[:2]]
        return len(h) > 1 and h[0] > 1.15 * h[1] and len(toks(self.used_ph[0])) > 2

    def one_after_the_other(self, got):
        """headline first, then the sentence: never both at the same second"""
        h, s = self.span(self.spans.get("head", "")), self.span(self.spans.get("sent", ""))
        last = max((k for k, w in enumerate(self.said) if w[2] <= self.done + .05), default=len(self.said) - 1)
        first = next((k for k, w in enumerate(self.said) if w[1] >= .3 and toks(w[0]) and toks(w[0])[0][0] not in STOP), 0)
        if s and self.said[s[0]][1] > .32 * self.d:
            a, b = s
        else:
            a = min(range(first, last + 1), key=lambda k: abs(self.said[k][1] - .5 * self.d) - (.6 if k and re.search(r"[,.;:]$", self.said[k - 1][0]) else 0), default=first)
            b = last
        while self.said[b][2] - self.said[a][1] < .8 and b < last:
            b += 1
        ha, hb = h if h and h[1] < a else (first, a - 1)
        while hb + 1 < a and self.said[hb][2] - self.said[ha][1] < 1.0:
            hb += 1
        if hb < ha:
            ha = hb = max(0, a - 1)
        got.update(on_head=self.word(ha), end_head=self.word(hb, True), on_sent=self.word(a), end_sent=self.word(b, True) if self.said[b][2] <= self.done else "DONE(i)")

    def each(self, text):
        """the start of every word of a text: where it is said, else a little after the one before"""
        out, lo, ks = [], 0, {}
        S = self.span(text)
        lo = S[0] if S else 0
        words = text.split()
        for w in words:
            q = {x[0] for x in toks(w)}
            k = next((k0 for tok, k0, _ in self.t if k0 >= lo and tok in q), None)
            if k is not None and (not S or k <= S[1] + 1):
                out.append(self.word(k))
                lo = k + 1
            else:
                out.append(None)
        if not any(out):
            a = self.times(text)[0]
            return "[" + ", ".join([a] + [f"{a} + {.22 * n:.2f}" for n in range(1, len(words))]) + "]"
        first = next(k for k, v in enumerate(out) if v)
        for k in range(len(out)):
            if out[k] is None:
                out[k] = f"{out[first]} - {.2 * (first - k):.2f}" if k < first else f"{out[k - 1]} + .2" if " + " not in out[k - 1] else re.sub(r"\+ ([\d.]+)$", lambda m: f"+ {float(m[1]) + .2:.2f}", out[k - 1])
        return "[" + ", ".join(out) + "]"

    def rows(self, n, v):
        e = v[0]
        nums = lambda q: isinstance(q, (list, tuple)) and len(q) >= 4 and all(isinstance(x, (int, float)) or x is ... for x in q)
        if nums(e) or nums(v):
            head = n.startswith("head")
            p = self.phrase(head=head or bool(self.halves is None and False))
            if p is None:
                if not self.used_ph:
                    self.miss(n)
                self.notes.append("this page has one marked phrase only: name a second one in the capture, or use a device with one mark")
                p = self.used_ph[-1]
            self.spans[n] = p
            if nums(v):
                return self.lit(p) + "[0]"
            if len(e) == 4:
                return self.lit(p)
            out = []
            for _ in range(2 if len(v) > 2 and self.d > 4.5 else 1):
                a, b, s = self.times(p)
                out.append((s, f"*timed({self.lit(p)}, {a}, {b})"))
                p = self.phrase()
                if p is None or self.span(p) is None:
                    break
                if any(abs(self.times(p)[2] - q[0]) < .5 for q in out):
                    break
            return "[" + ", ".join(q[1] for q in sorted(out)) + "]"
        if isinstance(e, str) and e.lower().endswith(PIC) and len(v) >= 3 and all(isinstance(q, (int, float)) or q is ... for q in v[1:3]):
            t = self.picture(n, e)
            return f"({t}, *pic({t}))"
        if isinstance(e, (tuple, list)) and len(e) == 2 and all(isinstance(q, (int, float)) for q in e) and n.endswith("_on"):
            t = self.spans.get(n[:-3]) or self.miss(n)
            out, k = [], 0
            for w, x in zip(t.split(), self.each(t)[1:-1].split(", W(")):
                k += len(w)
                out.append(f"({k}, {x if x.startswith('W(') else 'W(' + x})")
            return "(" + ", ".join(out) + ",)"
        if isinstance(e, dict):
            if any(k in e for k in ("num", "box", "label", "lines")) and any(isinstance(q, (tuple, list)) for q in e.values()):
                p = self.phrase(number="num" in e) or self.miss(n)
                a, b, _ = self.times(p)
                must = ["num"] if "num" in e else [k for k, q in e.items() if isinstance(q, (tuple, list))]
                lit, m = self.lit(p), re.search(r"\$?\d[\d.,]*%?(?: to \$?\d[\d.,]*%?)?(?: (?:million|billion|thousand|cents|percent))?", p)
                if "num" in e and m and len(p.split()) > 2 and self.page:      # one box: the number itself, not the first line of a long phrase
                    w = p[p.rfind(" ", 0, m.start()) + 1:(p.find(" ", m.end()) + 1 or len(p) + 1) - 1]
                    lit = f'part("{self.page.name}", {json.dumps(p, ensure_ascii=False)}, {json.dumps(w, ensure_ascii=False)})'
                    a, b, _ = self.times(w)
                got = [f"{k}={lit}{'' if isinstance(e[k], list) else '[0]'}" for k in must] + [f"{k}={q!r}" for k, q in e.items() if isinstance(q, str) and k not in must] + [f"on={a}", f"end={b}"]
                return "[dict(" + ", ".join(got) + ")]"
            return self.miss(n)
        if isinstance(e, str):
            if self.post and n in ("lines", "paras"):
                return json.dumps(broken(self.post["text"], max(map(len, (q for q in v if isinstance(q, str))))), ensure_ascii=False)
            wide = max(12, max(len(q) for q in v if isinstance(q, str)))
            L = [q for t in self.text for q in (broken(t, wide) if len(t) > wide + 6 else [t])] or self.miss(n)
            self.spans[n] = " ".join(L)
            self.spans.setdefault("texts", []).extend(L)
            return json.dumps(L[:max(len(v), 3) + 1], ensure_ascii=False)
        if isinstance(e, (list, tuple)) and e and isinstance(e[0], str):
            strs = [q for q in e if isinstance(q, str)]
            if len(strs) >= 3:                                                     # rows of posts: @name, words, picture, date
                got = []
                own = {x[0] for q in self.film._line.get("topic", {}).get("entities", []) for x in toks(q)}
                short = [t for s, t in self.rank("post") if len(t.row["text"]) < 125 and "http" not in t.row["text"] and not {x[0] for x in toks(t.row.get("handle", ""))} & own]
                for t in short[:len(v)]:
                    keep, self.post = self.post, t.row
                    cell = lambda q: json.dumps(t.row.get("handle", "")) if q == strs[0] and " " not in q and not q.startswith("@") else self.of_post("avatar", q) if q.lower().endswith(PIC) else self.of_post("handle", q) if q.startswith("@") else self.of_post("date", q) if re.search(r"\b(19|20)\d\d\b|\bago\b", q) and len(q) < 40 else json.dumps("\n".join(broken(t.row["text"], 34)), ensure_ascii=False)
                    got.append("(" + ", ".join(cell(q) if isinstance(q, str) else repr(q) for q in e) + ")")
                    self.post = keep
                    t.used.append((0, 0))
                    self.mine.append(t)
                return "[" + ",\n        ".join(got) + "]" if got else self.miss(n)
            wide = max(len(q[0]) for q in v if isinstance(q, (tuple, list)) and isinstance(q[0], str))
            words = self.post["text"] if self.post else " ".join(self.text) or self.miss(n)
            L = broken(words, max(14, wide))[:4]
            self.spans[n] = words
            if not self.post and len(self.text) > 1 and len(e) in (2, 3):
                each = [f"*rows({json.dumps(broken(c, max(14, wide)), ensure_ascii=False)}, {', '.join(self.times(c)[:2])})" for c in self.text]
                return "[" + ", ".join(each) + "]" if isinstance(e[1], (tuple, list)) else f"[(x, *t) for x, t in [{', '.join(each)}]]"
            a, b, s0 = self.times("" if self.post and self.lang.share(words, self.speech) < .5 else words)
            if len(e) > 1 and isinstance(e[1], (tuple, list)):
                return f"rows({json.dumps(L, ensure_ascii=False)}, {a}, {b})"
            return f"[(x, *t) for x, t in rows({json.dumps(L, ensure_ascii=False)}, {a}, {b})]" if len(e) == 3 else self.miss(n)
        if len(v) == 2 and all(isinstance(q, (int, float)) for q in v) and isinstance(v, tuple) and self.is_time(n) and n != "on":
            a, b, _ = self.times("" if self.post else self.spans.get("first") or " ".join(self.text))
            return f"({a}, {b})"
        if all(isinstance(q, (int, float)) for q in v) and self.is_time(n):
            return self.each(self.spans.get("first") or next((q for k, q in self.spans.items() if isinstance(q, str)), " ".join(self.text)))
        return self.miss(n)

    def chart(self, n, e):
        """points and ticks of a chart from `24 July 8 cents, 25 July $21.25` or `20,000 (Aug 2017), 400,000 (Sep)` in the picture text"""
        mon = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
        rows_ = []
        for q in re.split(r",\s+(?!(?:19|20)\d\d\b)|;", self.x.get("subject", "").split(":", 1)[-1]):
            day = re.search(rf"\b\d{{1,2}} {mon}(?: \d{{4}}\b)?|\b{mon} \d{{1,2}},? \d{{4}}\b|\b{mon}(?: \d{{4}}\b)?|\b(?:19|20)\d\d\b", q)
            num = re.search(r"\$?\d[\d,.]*\s*(?:million|billion|thousand|cents|percent|%)?", q.replace(day[0], " ") if day else q)
            if day and num:
                v = float(re.sub(r"[^\d.]", "", num[0]).strip(".")) * {"million": 1e6, "billion": 1e9, "thousand": 1e3, "cents": .01}.get(num[0].split()[-1], 1)
                rows_.append((day[0].upper(), num[0].strip().upper(), v))
        if len(rows_) < 2:
            self.miss(n)
        at, year = [], next((int(y[0]) for q in rows_ if (y := re.search(r"(?:19|20)\d\d", q[0]))), 2000)
        for q in rows_:                                                      # the real distances between the dates
            m, y = re.search(mon, q[0], re.I), re.search(r"\b(?:19|20)\d\d\b", q[0])
            dd = re.search(r"\b\d{1,2}\b", q[0])
            mm = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC".index(m[0][:3].upper()) / 3 if m else 0
            year = int(y[0]) if y else year
            v = year + mm / 12 + (int(dd[0]) - 1) / 365 if dd else year + mm / 12
            if at and v < at[-1] and not y:
                year, v = year + 1, v + 1
            at.append(v)
        fine = all(b > a for a, b in zip(at, at[1:]))
        X = [round((v - at[0]) / (at[-1] - at[0]) if fine else k / (len(rows_) - 1), 3) for k, v in enumerate(at)]
        top = max(q[2] for q in rows_)
        if n == "ticks" or len(e) == 2:
            free = [k for k, x in enumerate(X) if k in (0, len(X) - 1) or x - X[k - 1] > .09 and X[-1] - x > .09]      # no date on top of another
            return "[" + ", ".join(f'({X[k]:g}, "{rows_[k][0]}")' for k in free) + "]"
        out = []
        lo = 0
        for k, (x, q) in enumerate(zip(X, rows_)):                           # each number at its own word, after the one before
            sp = self.span(q[1], lo) or self.span(re.sub(r"[.,]\d\d?$", "", q[1].strip("$")), lo) or self.span(q[0], lo)
            k0 = sp[0] if sp else min(lo + 2, len(self.said) - 1)
            a, lo = self.word(k0, plus=-.05), (sp[1] if sp else k0) + 1
            out.append(f'({x:g}, {q[2] / top:.4g}, {a}, "{q[1]}", "{"r" if k == len(X) - 1 else "a"}")')
        return "[" + ", ".join(out) + "]"

    # --- a whole scene
    def footage(self, why=""):
        """1 to 3 clips on their words, a push that differs from its neighbours"""
        self.waits = not why
        s, n = self.x.get("subject", ""), int((re.search(r"\b([2-4]) clips?\b", self.x.get("subject", "")) or [0, 0])[1])
        body = re.sub(r"^.*?clips?\b[^:;]{0,30}:|\(\d clips?[^)]*\)", "", s)
        items = [q.strip() for q in re.split(r";|, (?=[^,]{3,40} on ['‘\"])| then ", body) if len(q.strip()) > 2]
        want = n or (len(items) if 1 < len(items) <= 4 and self.d > 1.2 * len(items) else 2 if self.d > 5.4 else 1)
        want = max(1, min(want, int(self.d / .9)))
        cuts, L = [0.0], ["0"]
        ends = [k + 1 for k, w in enumerate(self.said[:-1]) if re.search(r"[,.;:?!]$", w[0])]
        for q in range(1, want):
            item = items[q] if q < len(items) else ""
            m = re.search(r"\bon ['‘\"](.+?)['’\"](?=\W|$)", item)
            sp = self.span(m[1]) if m else self.span(item) if item else None
            k = sp[0] if sp and self.said[sp[0]][1] > cuts[-1] + .7 else None
            if k is None:
                aim = self.d * q / want
                k = min((e for e in ends or range(1, len(self.said)) if self.said[e][1] > cuts[-1] + .7), key=lambda e: abs(self.said[e][1] - aim), default=None)
                if k is None or abs(self.said[k][1] - aim) > self.d / want * .7:
                    k = min(range(len(self.said)), key=lambda e: abs(self.said[e][1] - aim), default=None)
            if k is None or not .5 < self.said[k][1] < self.d - .6 or self.said[k][1] <= cuts[-1] + .5:
                continue
            cuts.append(self.said[k][1])
            L.append(self.word(k, plus=-.1))
        got = []
        for q, (c, e) in enumerate(zip(cuts, L)):
            to = cuts[q + 1] if q + 1 < len(cuts) else self.d
            now = " ".join(w[0] for w in self.said if c - .3 <= w[1] < to)
            try:
                t = self.clip(items[q] if q < len(items) and len(cuts) > 1 else s, need=to - c + .1, over=now if len(cuts) > 1 else None)
            except Need:
                if not got and q == len(cuts) - 1:
                    raise
                continue
            left = self.last_left
            got.append((t.name, self.last_in, e if got else "0"))
            if left < to - c - .1 and q == len(cuts) - 1 and self.d - c - left > .7:            # the clip is too short: a second one from there on
                try:
                    t2, at = self.clip(s, need=to - c - left), c + left - .05
                    got.append((t2.name, self.last_in, f"{at:.2f}"))
                except Need:
                    pass
        if not got:
            raise Need("no clip fits: " + s[:70])
        h = int(hashlib.sha1(self.i.encode()).hexdigest(), 16)
        push = (1.4, 2.0, -1.3, 1.7, 2.4, -1.8)[h % 6] if self.d < 4.6 else (1.2, 1.5, -1.0)[h % 3]
        arg = f'"{got[0][0]}", clip_in={got[0][1]:g}' if len(got) == 1 else "[" + ", ".join(f'("{a}", {b:g}, {c})' for a, b, c in got) + "]"
        return f"plain(i, {arg}, push={push}{self.arrive()})"

    def walk(self, name=None):
        """walk(i, "page_x", [...]) with the phrases of the page of this scene in the order they are said, each on its words; "" when the page has none. Far = they never fit the frame together"""
        if not hasattr(self.film, "walk"):
            return "", False
        if name:
            size, bx = self.film.boxes(name)
        elif self.page:
            name, bx = self.page.name, self.bx
        else:
            return "", False
        keep = [p for p in bx if not any(p != q and p in q for q in bx)][:3]
        stops, free = [], .3
        for p in keep:
            t0, t1, at = self.times(p)
            stops.append((at if self.span(p) else -1, bx[p][0][1], p, t0, t1))
        stops.sort(key=lambda q: (q[0], q[1]))
        L = []
        for k, (at, _, p, t0, t1) in enumerate(stops):
            if at < free:                                                             # not said, or said before the camera is there: its share of the scene
                a = max(free, self.d * k / len(stops) + .1)
                t0, t1, at = f"{a:.2f}", f"{min(self.done, a + max(.8, .45 * self.d / len(stops))):.2f}", a
            L.append(f"({json.dumps(p, ensure_ascii=False)}, {t0}, {t1})")
            free = at + 1.3
        if not L or free - 1.3 > self.done:
            return "", False
        line = min(b[3] - b[1] for p in keep for b in bx[p])
        far = len(keep) > 1 and (max(b[3] for p in keep for b in bx[p]) - min(b[1] for p in keep for b in bx[p])) / max(1, line) * 84 > 820
        return f'walk(i, "{name}", [{", ".join(L)}]{", **M(i" + self.arrive() + ")"})', far

    def arrive(self):
        a = self.x.get("arrive") or self.x.get("transition_in") or "cut"
        a = a if a.split()[0] in ("cut", "hard", "slide", "whip", "push", "dissolve") else "cut"          # a device of the kit ("leak") lies over a cut
        return f', arrive="{a}"'

    def make(self, dev, kit):
        """-> source of the function"""
        i, self.dev, self.named, self.photo = self.i, dev, {}, None
        s = self.x.get("subject", "")
        m = re.split(r"\b(?:left|LEFT)\b,?;?", s)
        self.halves = [m[0].split(":")[-1], m[1]] if len(m) == 2 and "right" in m[1] else None
        weak = ""
        if dev:
            L = dict(dev.args).get("light", 0)
            self.dark_page = L is MISS or isinstance(dev.demo.get("light"), str)
            self.has_post = any(a in ("handle", "av") for a, _ in dev.args)
            keep = [(t, list(t.used)) for t in self.stuff.values()]
            self.notes = [q for q in self.notes if "no headline" in q]
            try:
                got, late = {}, []
                for n, default in dev.args:
                    v = dev.demo.get(n, default if default is not MISS else MISS)
                    must = default is MISS
                    own = isinstance(default, str) and self.text and isinstance(v, str) and re.search(r"[A-Za-z0-9]{2}", default) and not re.search(r"^#|%|px|\.(png|jpe?g|mp4)$", default) and default not in ("type", "stand", "left", "right", "white", "dark", "black", "green") and n in ("big", "small", "label", "title", "text", "name")
                    own = own or n.endswith("_on") and isinstance(default, tuple) and n[:-3] in got
                    if not must and not own and not (n in dev.demo and (self.is_time(n) or n in ("stats", "clip", "video", "sub", "verified_badge") or n == "light" and self.dark_page)) and n not in ("on", "at"):
                        continue
                    if self.is_time(n) and not (isinstance(v, (list, tuple)) and v and not isinstance(v[0], (int, float))):
                        late.append((n, must))
                        continue
                    r = self.fill(n, v, kit)
                    if r is not None:
                        got[n] = r
                for n, must in late:
                    d = dict(dev.args)[n]
                    if d is None and n not in dev.demo and re.search(rf"\b{n}\b = the seconds? (?:of )?(?:each|every)", dev.doc):          # a list, one second a sign or a word: the device has its own
                        continue
                    if must or n in ("on", "at", "sub_on", "sub_end") or n.endswith("_on") or n == "end" and n in dev.demo:
                        got[n] = self.second(n)
                    elif isinstance(d, (int, float)) and d > self.d - .6:
                        got[n] = f"{self.d * min(.8, d / (dev.length or d * 1.4)):.2f}"
                for n, d in dev.args:                       # seconds of the device's own clock that this scene is too short for
                    if n not in got and self.is_time(n) and isinstance(d, (int, float)) and d > self.d - .5 and dev.length:
                        got[n] = f"{d * self.d / dev.length:.2f}"
                if self.marker and self.page and not self.dark_page and {"head", "sent"} <= set(got) and not self.headline():
                    self.notes.append(f"this page has no headline: {self.marker.id} instead of {dev.id}")
                    self.pre, self.page, self.used_ph, self.spans = [], None, [], {}
                    for t, u in keep:
                        t.used = u
                    self.mine = []
                    return self.make(self.marker, kit)
                if {"on_head", "end_head", "on_sent", "end_sent"} <= set(got) and self.said:
                    self.one_after_the_other(got)
                if isinstance(dict(dev.args).get("ground"), str) and dict(dev.args)["ground"].lower().endswith(PIC) and self.mine:
                    got["ground"] = self.picture("ground", "")                # never the ground of the kit's demo
                got.update({k: v for k, v in self.named.items() if k not in got})
                pos, kw, free = [], [], False
                for n, d in dev.args:
                    if n in got:
                        (kw if free or d is not MISS else pos).append(got[n] if not free and d is MISS else f"{n}={got[n]}")
                    elif d is MISS:
                        self.miss(n)
                    else:
                        free = True
                if self.page and "scale" in dict(dev.args) and "scale" not in got and not self.dark_page and self.used_ph:
                    k = min(1.5, 1860 / self.size[0])                       # the whole column of the page stays in the frame
                    kw.append(f"scale={k:.2f}")
                    if isinstance(dict(dev.args).get("left"), (int, float)) and "marks" in got:
                        kw.append(f"left={round((1920 - self.size[0] * k) / 2 + min(b[0] for p in self.used_ph for b in self.bx[p]) * k)}")
                for who in re.findall(r"\b[A-Z][a-z]+ ([A-Z][a-z]+)\b", s):          # a name on the screen without a picture of that person
                    if any(who.upper() in t.split() for t in self.text) and self.mine and not any(who in t.seen for t in self.mine):
                        has = [t.name for t in self.stuff.values() if who in t.seen and t.kind in ("photo", "cut", "clip")][:3]
                        self.notes.insert(0, f"WRONG PERSON for {who}" + (f", take {', '.join(has)}" if has else ", no picture of them in the lists"))
                call = f"{dev.name}(B, i, *F(i), " + "".join(q + ", " for q in pos + kw) + f"**M(i{self.arrive()}))"
                self.imports.add((dev.file, dev.name))
                other, far = self.walk()
                if far:
                    self.notes.append("the phrases lie far apart on the page; when they do not stand together in the frame: " + other)
                return self.source(call)
            except Need as e:
                weak = f"{e}. Device: {dev.signature()}"
                for t, u in keep:
                    t.used = u
                self.pre, self.mine, self.page = [], [], None
                self.notes = []
        try:
            pages = self.x.get("page") or []                              # the device cannot take what is there, but the page of the plan is there: a real page before a plain clip
            name = next((q for q in ("page_" + i, *(p.get("name", "") for p in (pages if isinstance(pages, list) else [pages]) if isinstance(p, dict))) if q and (self.film.ASSETS / f"{q}.json").exists()), None) if weak and pages else None
            call = self.walk(name)[0] if name else ""
            if call:
                return self.source(call)[0], "A PAGE FOR NOW, " + weak
            call = self.footage()
        except Need as e:
            return f"@scene\ndef {i}(i): raise RuntimeError({json.dumps('open: ' + str(e), ensure_ascii=False)})\n", (weak + " | " if weak else "") + "OPEN, " + str(e)
        src, note = self.source(call)
        return src, ("FOOTAGE FOR NOW, " + weak + (" | " + note if note else "")) if weak else note

    def source(self, call):
        note = "; ".join(self.notes)
        if self.pre or len(call) > 170:
            body = "\n".join("    " + q for q in [*self.pre, call])
            return f"@scene\ndef {self.i}(i):\n{body}\n", note
        return f"@scene\ndef {self.i}(i): {call}\n", note


@lru_cache(500)
def coloured(f):
    """does this page stand on a grey, coloured or dark ground?"""
    from PIL import Image
    try:
        with Image.open(f) as im:
            g = im.convert("RGB").resize((60, 60), Image.BOX)
            px = sorted(min(p) for p in (g.getpixel((x, y)) for x in range(60) for y in range(60)))
            return px[len(px) * 7 // 10] < 236
    except OSError:
        return False


def broken(text, wide):
    """a text in lines of about `wide` letters, no single word left over"""
    text = " ".join(text.split())
    n = max(1, -(-len(text) // max(8, wide)))
    aim, out, line = len(text) / n + 3, [], ""
    for w in text.split():
        if line and len(line) + 1 + len(w) > max(aim, 1) and len(out) < n:
            out.append(line)
            line = w
        else:
            line = f"{line} {w}".strip()
    return out + [line] if line else out


def given(x):
    """the names of files that the plan gives to a scene: "clip": "clip_milk", "page": {"name": "ohio"} -> clip_milk, page_ohio"""
    out = []
    for kind in ("clip", "page", "photo", "cut"):
        v = x.get(kind)
        for n in v if isinstance(v, list) else [v]:
            n = n.get("name") if isinstance(n, dict) else n
            if isinstance(n, str) and n:
                n = re.sub(r"\.\w{3,4}$", "", n)
                out += [n] if "_" in n else [n, f"{kind}_{n}"]
    return out


def score(lang, x, speech, t):
    """how well a thing fits a scene: the script's words it was found for, what is seen on it, the part of the film"""
    own = re.fullmatch(r"(?:clip|page|ph|cut)_([a-z]{1,2}\d{2,3})[b-e]?(?:\.\w+)?", t.name)        # the plan fixes these names: clip_a09, page_a09, clip_a09b
    s = 0.0 if not own else 3.0 - .1 * (t.name[-1:] in "bcde") if own[1] == x.get("id") else -1.0
    if t.name in given(x) or re.sub(r"_[b-e]$", "", t.name) in given(x):                          # the plan names the file itself: "clip": "clip_milk"; clip_milk_b is its second one
        s += 3.0 - .1 * (t.name not in given(x))
    if t.hint:
        s += max(1.6 * lang.share(h, speech) * min(1, .35 + .25 * len(toks(h))) for h in t.hint.split(" / "))
    s += .55 * lang.both(x.get("subject", ""), f"{t.name.replace('_', ' ')} {t.seen}") + .2 * lang.both(speech, f"{t.name.replace('_', ' ')} {t.seen}")
    s += .6 * any(b in t.seen or b.lower() in t.name for a, b in re.findall(r"\b([A-Z][a-z]+) ([A-Z][a-z]+)\b", x.get("subject", "")))      # the person who is named
    s -= .5 * bool(re.search(r"\(weak|\bdo not use\b|\bnot clean\b", t.seen + t.hint))
    part = re.search(r"\d+", str(x.get("chapter", "")))
    if t.part:
        s += .25 if t.part == (part[0] if part else "0") else -.4
    return s


def order(i):
    m = re.match(r"w(\d+)$", i)
    return int(m[1]) if m else None


# ---------------------------------------------------------------- files
BLOCK = re.compile(r"^(?:# (?:draft|ok) (\w+)[^\n]*\n(?:#[^\n]*\n)*)?@scene\ndef (\w+)\(", re.M)


def blocks(src):
    """{id: (hash of the draft or None, text of the scene without its comment, start, end)}"""
    ms, out = list(BLOCK.finditer(src)), {}
    for m, n in zip(ms, [*ms[1:], None]):
        text = src[m.start():n.start() if n else len(src)]
        body = text[text.index("@scene"):].rstrip() + "\n"
        tail = re.split(r"\n(?=\S)", body)                       # the function only: a helper written behind it is not part of it
        keep = [tail[0]] + ([tail[1]] if len(tail) > 1 and tail[1].startswith("def ") else [])
        out[m[2]] = (m[1], "\n".join(keep).rstrip() + "\n", m.start(), n.start() if n else len(src))
    return out


def around(src):
    """the file of a writer without its scenes and their marks: imports, helpers, also a helper that stands behind a scene. When it changes, every scene of the file is made again"""
    out = src
    for i, (_, body, a, b) in sorted(blocks(src).items(), key=lambda q: -q[1][2]):
        out = out[:a] + re.sub(r"\A(?:#[^\n]*\n)*", "", out[a:b]).replace(body.rstrip(), "", 1) + out[b:]
    return "\n".join(x for x in out.splitlines() if x.strip())


def sha(s):
    return hashlib.sha1("".join(s.split()).encode()).hexdigest()[:8]


def draft(film, groups, only=None, say=print):
    """groups = {"w1": [ids]}. Writes the scenes that are not there yet or still are untouched drafts"""
    T, kit = film.T, film.STYLE / "pack" / "assets"
    dev, assets = devices(film.STYLE / "pack" / "devices"), Path(film.B.assets) if hasattr(film.B, "assets") else film.FILM / film._paths["project"] / "assets"
    stuff = material(film.FILM, assets)
    speech = {i: " ".join(w["word"] for w in film._WORDS if film.F(i)[0] / film.FPS - .1 <= w["start"] < film.F(i)[1] / film.FPS - .05) for i in T}
    lang = Lang([f"{speech[i]} {T[i].get('subject', '')}" for i in T])
    scores = {i: {t: score(lang, T[i], speech[i], t) for t in stuff.values()} for i in T}
    scores["best"] = {t: max(scores[i][t] for i in T) for t in stuff.values()}
    files, kept = {}, {}
    for w, ids in groups.items():
        f = film.FILM / "shots" / f"{w}.py"
        src = f.read_text(encoding="utf-8") if f.exists() else ""
        have = blocks(src)
        files[w] = (f, src, have)
        for i, (h, body, a, _) in have.items():
            if h != sha(body) or not re.match(r"# draft \w+ (?!HELD)", src[a:]):
                kept[i] = body
    for i, body in kept.items():                                         # what writers use already belongs to them
        for name, sec in re.findall(r'"(\w[\w.-]*)"(?:, (?:clip_in=)?([\d.]+))?', body):
            t = stuff.get(name) or stuff.get(Path(name).stem)
            if t:
                a = float(sec or 0) if (sec or "0").replace(".", "", 1).isdigit() else 0.0
                t.used.append((a, a + film.D(i)) if t.kind == "clip" else (0, 0))
    todo = [i for w, ids in groups.items() for i in ids if i not in kept]
    made = {}
    marker = next((d for _, d in sorted(dev.items()) if {"img", "size", "marks"} <= {n for n, _ in d.args}), None)
    for i in sorted(todo, key=lambda i: ("blur" in T[i].get("subject", ""), -max(scores[i].values(), default=0))):       # the surest pairs first, what is blurred anyway last
        d = Draft(film, i, stuff, lang, scores, None)
        want = T[i].get("reference_device") or T[i].get("device")
        try:
            d.marker = marker
            src, note = d.make(dev.get(str(want).upper()) if want else None, kit)
        except Exception as e:                                                       # noqa: BLE001  a draft is a help: it never stops a writer
            src, note = f'@scene\ndef {i}(i): raise RuntimeError("open: no draft")\n', f"OPEN, no draft: {type(e).__name__}: {e}"
        kinds = {t.kind for t in d.mine} or {"clip"}
        other = [t for k in sorted(kinds) for s, t in d.rank(k)[:5] if s > .3 and t not in d.mine and not t.used][:3]
        made[i] = (src, note, d.imports, other, d.mine)
    for w, ids in groups.items():
        f, src, have = files[w]
        imp = sorted({x for i in ids if i in made for x in made[i][2]})
        head = src[:min((h[2] for h in have.values()), default=0)] if have else f'"""{w}: {ids[0]} to {ids[-1]}"""\nfrom film import *\n'
        for m, n in imp:
            if not re.search(rf"^from {m} import .*\b{n}\b", head, re.M):
                head = head.rstrip("\n") + f"\nfrom {m} import {n}\n"
        body = []
        for i in [*ids, *(k for k in have if k not in ids)]:
            if i in made and (only is None or i in only or i not in have):
                s, note, _, other, _ = made[i]
                x = T[i]
                note, one = " ".join(note.split()), lambda v: " ".join(str(v).split())             # a line break in the text of a post would end the comment
                line = f"# draft {sha(s)} {x.get('reference_device') or 'footage'}: {one(x.get('subject', ''))[:150]}"
                more = ([f"#   {note[:420]}"] if note else []) + ([f"#   or: " + "; ".join(f"{t.name} ({(str(t.length) + ' s, ') if t.length else ''}{one(t.seen)[:46]})" for t in other)] if other else [])
                body.append("\n".join([line, *more]) + "\n" + s)
            elif i in have:
                body.append(src[have[i][2]:have[i][3]].rstrip() + "\n")
        out = head.rstrip("\n") + "\n\n\n" + "\n\n".join(body)
        if out != src:
            swap(f, out)
        n = [i for i in ids if i in made]
        foot = sum("FOOTAGE FOR NOW" in made[i][1] for i in n)
        openn = [i for i in n if "OPEN" in made[i][1]]
        say(f"shots/{w}.py: {len(n)} drafts" + (f", {foot} of them footage in the place of a device" if foot else "") + (f", no material yet for {' '.join(openn)}" if openn else "") + (f"; {len(ids) - len(n)} scenes already in work, not touched" if len(ids) > len(n) else ""))
    return made, dev, stuff, scores


def groups_of(film):
    """{"w1": [ids]} from the tables"""
    out = {}
    for f in sorted((film.FILM / "build" / "tables").glob("w*.md"), key=lambda f: int(re.sub(r"\D", "", f.stem) or 0)):
        out[f.stem] = [i for i in re.findall(r"^## (\S+) \|", f.read_text(encoding="utf-8"), re.M) if i in film.T]
    return out


def material_lines(film, i, mine, other):
    say = lambda t: f"{t.name}" + (f" ({t.length:g} s" + (f", clean {t.clean[0]:g} to {t.clean[1] or t.length:g}" if t.clean != (0.0, t.length) else "") + ")" if t.length else "") + f": {t.seen[:90]}" + \
        (f" | phrases: {' ; '.join(list(film.boxes(t.name)[1])[:6])[:330]}" if t.kind == "page" else "") + (f" | {t.url}" if t.kind == "post" else "")
    return ["   found: " + say(t) for t in mine[:4]] + ["   or: " + say(t) for t in other[:3]]


# ---------------------------------------------------------------- one command for the loop
def shot_files(film, i):
    P = film.FILM / film._paths["project"]
    j, h = P / "build" / "shots" / f"{i}.json", P / "compositions" / f"{i}.html"
    if not j.exists() or not h.exists():
        return [], []
    d = json.loads(j.read_text(encoding="utf-8"))
    h = h.read_text(encoding="utf-8", errors="replace")
    pics = sorted(set(re.findall(r"assets/([\w.\- ]+?\.(?:png|jpe?g|webp|svg))", h)))
    win = d["meta"].get("windows") or [{"src": f"assets/{m[3]}", "in": float(m[2]), "out": float(m[2]) + float(m[1])} for m in
                                       re.finditer(r'data-duration="([\d.]+)" data-media-start="([\d.]+)"[^>]*? src="assets/([^"]+)"', h)]
    return win, pics


class Films(HTMLParser):
    """the clips of a scene: when each plays and in which layers it lies"""
    ALONE = {"img", "br", "hr", "input", "meta", "link", "source", "path", "line", "circle", "rect", "polyline", "polygon", "ellipse", "stop", "use", "image"}

    def __init__(self):
        super().__init__()
        self.stack, self.out = [], []

    def handle_starttag(self, tag, a):
        a = dict(a)
        up = [x for _, x in self.stack]
        if tag == "video" and a.get("src"):
            css, num = [x.get("style") or "" for x in up], lambda k: float(a.get(k) or 0)
            small = any(float(m) < 1900 for x in css for m in re.findall(r"(?<![-\w])width:([\d.]+)px", x)) or any(re.search(r"(?<![-\w])(left|top):[1-9]\d\d", x) for x in css)
            self.out.append(dict(name=a["src"].split("/")[-1], at=num("data-start"), dur=num("data-duration"), into=num("data-media-start"), parts=[a.get("data-part")] + [x.get("data-part") for x in up],
                                 full=not small and bool(re.search(r"inset:0|width:(19|2\d)\d\dpx", a.get("style") or ""))))
        if tag not in self.ALONE:
            self.stack.append((tag, a))

    def handle_startendtag(self, tag, a):
        pass

    def handle_endtag(self, tag):
        k = next((k for k in range(len(self.stack) - 1, -1, -1) if self.stack[k][0] == tag), None)
        if k is not None:
            del self.stack[k:]


def seen_clips(film, i, E):
    """[(clip, from, to, its own second then)] as a viewer sees them: not before its layer is shown, not under another clip that fills the frame"""
    P, d, p = film.FILM / film._paths["project"], film.D(i), Films()
    try:
        p.feed((P / "compositions" / f"{i}.html").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []
    ev, L = {e.get("part"): e for e in E if e["kind"] in ("part", "clip") and e.get("part")}, []
    for c in p.out:
        a, b = max(0.0, c["at"]), min(d, c["at"] + c["dur"])
        for n in c["parts"]:
            if n in ev:
                a, b = max(a, ev[n]["on"]), min(b, ev[n]["off"]) if ev[n].get("off") else b
        L.append((c, a, b))
    out, step = [], .05
    top = [max((k for k, (c, a, b) in enumerate(L) if c["full"] and a <= t < b), default=-1) for t in (n * step for n in range(int(d / step) + 1))]
    for k, (c, a, b) in enumerate(L):
        T = [n * step for n, m in enumerate(top) if a <= n * step < b and m <= k]
        if T and T[-1] - T[0] > .15:
            a, b = max(a, T[0]) if T[0] - a > step else a, min(b, T[-1] + step) if b - T[-1] > 2 * step else b
            out.append((Path(c["name"]).stem, round(a, 2), round(b, 2), round(c["into"] + a - c["at"], 2)))
    return out


def clip_cards(film):
    """{clip: what clip_index.py measured: len, cuts, still, first}"""
    d = film.FILM / "mat" / "strips" / "data"
    try:
        now = d.stat().st_mtime_ns
    except OSError:
        return {}
    if _CARDS.get("at") != (str(d), now):
        _CARDS.update(at=(str(d), now), cards=_CARDS.get("cards", {}) if _CARDS.get("at", [0])[0] == str(d) else {}, files=_CARDS.get("files", {}))
        for f in d.glob("clip_*.json"):
            try:
                st = f.stat().st_mtime_ns
                if _CARDS["files"].get(str(f)) != st:
                    x = json.loads(f.read_text(encoding="utf-8"))
                    _CARDS["files"][str(f)] = st
                    if x.get("clip") and x.get("len"):
                        _CARDS["cards"][f.stem] = x
            except (OSError, ValueError):
                pass
    return _CARDS["cards"]


_CARDS = {}


def of_the_clips(film, ids, ev, stuff=()):
    """what the reviewers and the shot book of two films said too late about clips: another shot inside, a clip that has run out, hardly any motion, a logo in a corner, the same shot in two scenes"""
    import clip_facts as cf
    cards, out, prints, order = clip_cards(film), [], {}, list(film.T)
    strip = lambda n: cf.strip(film.FILM / "mat" / "strips" / f"{n}.jpg", cards[n]["len"])
    shown = {i: [q for q in seen_clips(film, i, ev(i)) if q[0] in cards] for i in order}
    for i in ids:
        push = re.search(r"push (-?[\d.]+) %", _moves(film, i))
        for n, a, b, s in shown[i]:
            x, e = cards[n], s + b - a
            runs, joints, k = getattr(stuff.get(n) if stuff else None, "runs", None) or [], [], 0.0          # two moments joined on purpose
            for _, p, q in runs[:-1]:
                k += (q - p) * x["len"] / max(.1, sum(v - u for _, u, v in runs))
                joints.append(k)
            cuts = [c for c in x.get("cuts") or [] if s + .04 < c < min(e, x["len"]) - .04 and not any(abs(c - j) < .2 for j in joints)]
            if cuts:
                one = " and ".join(f"{c - s:.1f} s" for c in cuts[:3])
                near = " (a flash)" if cuts[0] - s < .5 or min(e, x["len"]) - cuts[-1] < .4 else ""
                out.append(f"{i}: {n} has another shot inside, {one} after it comes in{near}: one take a clip, start at {cuts[0] + .04:.2f} or end before")
            if e > x["len"] + .12:
                out.append(f"{i}: {n} is over at {a + max(0, x['len'] - s):.1f} s and stands still for {e - max(s, x['len']):.1f} s: it is {x['len']:.1f} s long and played from {s:.1f}. Start it earlier in the source or cut it longer")
            elif b - a > 2.5 and (x.get("still") or (cf.moves([q for q in strip(n) if s - .3 <= q[0] <= e + .3]) or 9) < 2) and not (push and abs(float(push[1])) >= 2.5):
                out.append(f"{i}: {n} hardly moves for {b - a:.1f} s, like a photo: a clearer push (3), or a take with motion")
            where = _corner(film, n, x)
            if where:
                out.append(f"{i}: something stays {where} in {n} while the picture moves, a logo? Crop it away in the cut, or take another")
            prints.setdefault(i, []).append((n, a, s, e))
    look = lru_cache(None)(lambda n, s, e: [q for q in cf.prints(strip(n)) if s - .1 <= q[0] <= e + .1])
    done = set()
    for i in prints:
        for n, a, s, e in prints[i]:
            for j in order:
                if j == i or (j, i) in done or film.T[i].get("again") or film.T[j].get("again"):
                    continue
                for m, a2, b2, s2 in shown[j]:
                    A, B = look(n, s, e), look(m, s2, s2 + b2 - a2)
                    if max(cf.same(A, B), cf.same(B, A)) >= 2:
                        done.add((i, j))
                        (p, pn, pa), (q, qn, qa) = sorted([(i, n, a), (j, m, a2)], key=lambda z: order.index(z[0]))
                        out.append(f"{q}: SAME SHOT as {p}: {qn} at film second {film.F(q)[0] / film.FPS + qa:.0f} looks like {pn} at {film.F(p)[0] / film.FPS + pa:.0f}: take another")
                        break
    return list(dict.fromkeys(out))


def _moves(film, i):
    try:
        return json.loads((film.FILM / film._paths["project"] / "build" / "shots" / f"{i}.json").read_text(encoding="utf-8")).get("moves") or ""
    except (OSError, ValueError):
        return ""


def _corner(film, n, x):
    import clip_facts as cf
    key = (str(film.FILM), n, str(x.get("stamp")))
    if key not in _CORNERS:
        _CORNERS[key] = cf.corner(cf.strip(film.FILM / "mat" / "strips" / f"{n}.jpg", x["len"]))
    return _CORNERS[key]


_CORNERS = {}


def cut_by_frame(film, i, E):
    """words that the edge of the frame slices, and a page whose own cut goes through a line of letters that is in the picture"""
    out, P = [], film.FILM / film._paths["project"]
    for e in E:
        for k, when in (("box", "when it is complete"), ("box_end", "at the end of the way")):
            b = e.get(k) if e["kind"] in ("text", "marker") else None
            if b and 20 < b[2] - b[0] < 1900 and b[3] - b[1] > 8:
                part = max(0, min(1920, b[2]) - max(0, b[0])) / (b[2] - b[0]) * max(0, min(1080, b[3]) - max(0, b[1])) / (b[3] - b[1])
                if .15 < part < .93:
                    side = max((-b[0], "left"), (b[2] - 1920, "right"), (-b[1], "upper"), (b[3] - 1080, "lower"))[1]
                    out.append(f"{i}: the {side} edge of the frame cuts '{(e.get('text') or e['name'])[:40]}' {when} ({100 * (1 - part):.0f} % is outside): smaller, or further in")
                    break
    try:
        h = (P / "compositions" / f"{i}.html").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    pens = [(float(m[1]), *map(float, m.groups()[1:])) for m in re.finditer(r'class="pm"[^>]*?data-a="([\d.]+)"[^>]*?left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px;height:([\d.]+)px', h)]
    for n in sorted({m for m in re.findall(r"assets/([\w-]+)\.png", h) if (P / "assets" / f"{m}.json").exists()}) if pens else ():
        f = P / "assets" / f"{n}.png"
        for side, y in (_sliced(str(f), f.stat().st_mtime_ns) if f.exists() else ()):
            for e in E:
                pen = next((q for q in pens if e["kind"] == "marker" and abs(q[0] - e["on"]) < .12 and q[3] > 20), None)
                at = [b[1] + (y - pen[2]) * (b[2] - b[0]) / pen[3] for b in (e.get("box"), e.get("box_end")) if b and pen]
                if any(12 < v < 1068 for v in at):
                    out.append(f"{i}: the {side} line of {n} is sliced through its letters and in the picture: cut the page a line further out or in (paper(..., top=, bottom=))")
                    break
    return list(dict.fromkeys(out))


@lru_cache(500)
def _sliced(f, stamp):
    """[("top" | "bottom", y)]: the edges of a page picture that go through letters: many changes between paper and ink in its first or last rows"""
    import numpy as np
    from PIL import Image
    out = []
    with Image.open(f) as im:
        w, h = im.size
        for name, y in (("top", 0), ("bottom", h - 3)):
            a = np.asarray(im.crop((0, y, w, y + 3)).convert("L")).astype(int)
            ink = np.abs(a - np.median(a)) > 70
            if min((np.diff(r.astype(int)) != 0).sum() for r in ink) >= 14 and ink.mean() < .6:
                out.append((name, 0 if name == "top" else h))
    return out


def records(film, w, ids, stuff):
    """the lines of mat/wN.md: where each picture of a scene comes from. The camera films a scene that has one. Lines this function wrote are written anew when the scene has other pictures,
    lines of a writer stay. A picture that no list names gets a line with its file, so that nothing waits for an address. -> number of new lines, what no list knows"""
    f, mine = film.FILM / "mat" / f"{w}.md", film.FILM / "build" / "tmp" / f"records_{w}.json"
    old = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    try:
        auto = json.loads(mine.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        auto = {}
    of = lambda x: (re.match(r"\s*-\s*(\w+)\s*:", x) or [0, ""])[1]
    count, unknown, kit = 0, [], film.STYLE / "pack" / "assets"
    for i in ids:
        win, pics = shot_files(film, i)
        rows, open_ = [], []
        for q in win:
            t = stuff.get(Path(q["src"]).stem)
            if not t or not t.url:
                open_.append(Path(q["src"]).name)
                continue
            rows += [f"- {i}: real | {url} | {t.seen[:120]}, {a:.1f}-{b:.1f} s" for url, a, b in source_seconds(t, q["in"], q["out"])]
        for p in pics:
            if (kit / p).exists():
                continue
            t = known_as(stuff, p, film)
            if not t or not t.url:
                open_.append(p)
                continue
            rows.append(f"- {i}: {'capture' if t.kind in ('page', 'post', 'av') else 'real'} | {t.url} | {t.seen[:120]}")
        hand = [x for x in old if of(x) == i and x not in auto.get(i, [])]
        unknown += [f"{i} {n}" for n in dict.fromkeys(open_) if not any(n in x for x in hand)]
        rows += [] if hand else [f"- {i}: real | project/assets/{n} | its address is in no list yet" for n in open_]
        rows = [x for x in dict.fromkeys(rows) if x not in hand and not (hand and x.split(" | ")[1] in " ".join(hand))]
        if rows != auto.get(i) or any(x not in old for x in rows):
            count += len([x for x in rows if x not in old])
            old = [x for x in old if x not in auto.get(i, []) or of(x) != i] + rows
            auto[i] = rows
    text = "\n".join(old) + ("\n" if old else "")
    if old and (not f.exists() or f.read_text(encoding="utf-8") != text):
        f.parent.mkdir(exist_ok=True)
        mine.parent.mkdir(parents=True, exist_ok=True)
        for q, x in ((mine, json.dumps(auto, ensure_ascii=False)), (f, text)):
            tmp = q.with_suffix(".tmp")
            tmp.write_text(x, encoding="utf-8")
            os.replace(tmp, q)
    return count, unknown


def known_as(stuff, p, film=None):
    """the thing of the lists behind a file of a scene: page_a07_dark.png, page_a07_lit_140_448.png, soft_ph_x_1_26_0.5.jpg are page_a07 and ph_x. The longest name with an address counts;
    a capture that a device cut out of a long page says its address in its own .json"""
    stem, first = re.sub(r"^soft_", "", Path(p).stem), stuff.get(p)
    if first and first.url:
        return first
    while stem:
        got = stuff.get(stem) or next((stuff[stem + e] for e in PIC if stem + e in stuff), None)
        first = first or got
        if got and got.url:
            return got
        for j in (film.ASSETS / f"{stem}.json", film.FILM / "captures" / f"{stem}.json") if film else ():
            url, title = address(str(j))
            if url:
                return Thing(stem, "page", title or re.sub("_", " ", stem), url)
        if "_" not in stem:
            break
        stem = stem.rsplit("_", 1)[0]
    return next((v for v in stuff.values() if v.kind == "post" and v.row.get("avatar") == p), None) or first


@lru_cache(2000)
def address(j):
    """(address, title) of a captured page from its .json"""
    try:
        d = json.loads(Path(j).read_text(encoding="utf-8"))
        return (d.get("page") or d.get("url") or "", d.get("title") or "") if isinstance(d, dict) else ("", "")
    except (OSError, ValueError):
        return "", ""


def video(url):
    """the source behind an address: the video, not the second and not the way it is written"""
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/|/vi/)([\w-]{11})", url or "")
    return m[1] if m else re.sub(r"^https?://(www\.)?|[?#].*$|/$", "", url or "")


def source_seconds(t, a, b):
    """[(address, from, to)] of the source for the seconds a to b of a clip that may hold several moments, slowed down or not"""
    if not t.runs:
        return [(t.url, (t.at or 0) + a, (t.at or 0) + b)]
    k = (t.length or 0) / sum(e - s for _, s, e in t.runs) if t.length else 1.0
    k, out, at = k if k > 1.08 else 1.0, [], 0.0
    for url, s, e in t.runs:
        long = (e - s) * k
        x, y = max(a, at), min(b, at + long)
        if y - x > .04:
            out.append((url, s + (x - at) / k, s + (y - at) / k))
        at += long
    return out or [(t.runs[-1][0], t.runs[-1][1], t.runs[-1][2])]


def taken(film, stuff):
    """[(scene, film second, source, from, to, file, what is seen)] of every clip in the scenes, in film order; from and to are seconds of the source"""
    out = []
    for i in film.T:
        for q in shot_files(film, i)[0]:
            n, t = Path(q["src"]).stem, stuff.get(Path(q["src"]).stem)
            at, seen = film.F(i)[0] / film.FPS, t.seen if t else ""
            for url, a, b in source_seconds(t, q["in"], q["out"]) if t and t.url else [(n, q["in"], q["out"])]:
                out.append((i, at, video(url), a, b, n, seen))
    return out


def twice(film, ids, stuff=None):
    """the same picture in two scenes: the same seconds of one source, whatever the clips are called; and one source in more than two scenes, or in two that are less than two minutes apart.
    A scene that comes back on purpose says so in the plan: "again": "why" """
    use, out, many = {}, [], []
    for x in taken(film, stuff or {}):
        use.setdefault(x[2], []).append(x)
    for src, L in use.items():
        same = [(x, y) for k, x in enumerate(L) for y in L[k + 1:] if x[0] != y[0] and min(x[4], y[4]) - max(x[3], y[3]) > .7]
        for x, y in same:
            if x[0] in ids or y[0] in ids:
                out.append(f"SAME PICTURE {y[0]} and {x[0]}: by their records {y[5]} and {x[5]} show the same seconds of {src} ({max(x[3], y[3]):.1f}-{min(x[4], y[4]):.1f}): take another"
                           + " (a file you made anew by hand: correct its line in mat/clips_cut.md)")
        at = {i: t for i, t, *_ in L}                                                                       # one line a source, not one a pair
        free = [i for i in at if not film.T[i].get("again")]
        near = [(i, j) for i, j in zip(free, free[1:]) if at[j] - at[i] < 120]
        if (len(free) > 2 or near) and set(free) & set(ids) and not any({x[0], y[0]} == set(free) for x, y in same):
            many.append(f"{src} {' '.join(f'{i}@{at[i]:.0f}s' for i in free)}")
    if many:
        out.append("same source, fine only when a viewer sees another moment AND another framing in each: " + "; ".join(many))
    return sorted(dict.fromkeys(out), key=lambda x: x[:4] != "SAME")


def once(pairs, more):
    """a pair that the records call the same picture is not told again by its looks"""
    known = {frozenset(m.groups()) for m in (re.match(r"SAME PICTURE (\w+) and (\w+)", x) for x in pairs) if m}
    return [*pairs, *(x for x in more if not ((m := re.match(r"(\w+): SAME SHOT as (\w+)", x)) and frozenset(m.groups()) in known))]


def shows(film, ids, stuff):
    """what a scene should show beside what its files are said to show: a clip that only resembles the line is seen here first"""
    out = []
    for i in ids:
        win, pics = shot_files(film, i)
        things = dict.fromkeys(t for t in [stuff.get(Path(q["src"]).stem) for q in win] + [known_as(stuff, p, film) for p in pics] if t)
        plain = lambda x: re.sub(r"[\W_]+", " ", x).strip().lower()
        got = list(dict.fromkeys(t.seen for t in things if len(t.seen.strip()) > 5 and plain(t.seen) not in plain(t.name) and not re.search(r"\d+ of \d+ phrases", t.seen)))       # only a file name says nothing
        if got:
            out.append(f"{i}: plan: {film.T[i].get('subject', '')[:110]} | in it: {'; '.join(re.sub(r'\s+', ' ', x)[:70] for x in got[:4])}")
    return out


def faults(film, ids, cells, events=None, stuff=None):
    """what the reviews of earlier films found most and a program can see. One line each, nothing stops"""
    out, P = [], film.FILM / film._paths["project"]
    ev = lru_cache(None)(lambda i: (events or {}).get(i) or kept_events(P, i))
    try:
        out += of_the_clips(film, ids, ev, stuff or {})
    except Exception as e:                           # noqa: BLE001  a help, never a stop
        print(f"of_the_clips: {type(e).__name__}: {e}", file=sys.stderr)
    order = list(film.T)
    for i in ids:
        x, d, nxt = film.T[i], film.D(i), order[order.index(i) + 1] if order.index(i) + 1 < len(order) else None
        out += cut_by_frame(film, i, ev(i))
        for e in ev(i):                                                      # words that a viewer has to read
            n, goes = len(e.get("text", "").split()), min(d, e["off"]) if e.get("off") else d
            if e["kind"] == "text" and n > 3 and goes - e["on"] < .25 + .2 * n:
                out.append(f"{i}: '{e['text'][:40]}' ({n} words) is on screen {goes - e['on']:.1f} s, reading takes {.25 + .2 * n:.1f}")
            tip = e["done"] - e["on"] < .02 and not e.get("n")                # the pale head of a marker: it leaves when the marker has run, nothing is gone
            if e["kind"] == "marker" and goes - e["on"] < .9 and nxt and not tip:
                out.append(f"{i}: {e['name']} runs and is gone within {goes - e['on']:.1f} s: begin earlier, or let the page rest")
        L = sum(e.get("lines", 1) for e in ev(i) if e["kind"] == "marker")    # a marker that stops in the middle of its phrase
        if L:
            page, sums = [], {0}
            for n in {m for m in re.findall(r"assets/(\w+?)(?:_dark|_grey|_inv)?\.png", (P / "compositions" / f"{i}.html").read_text(encoding="utf-8", errors="replace")) if (P / "assets" / f"{m}.json").exists()}:
                try:
                    page += [(len(v), k) for k, v in (json.loads((P / "assets" / f"{n}.json").read_text(encoding="utf-8")).get("boxes") or {}).items()]
                except (ValueError, AttributeError):
                    pass
            for n, _ in page:
                sums |= {n + q for q in sums}
            if page and L < max(sums) and L not in sums:
                out.append(f"{i}: the markers cover {L} lines, the phrases of the page have {' + '.join(f'{n}' for n, _ in page)}: does one stop in the middle of '{max(page)[1][:50]}'?")
        for p in shot_files(film, i)[1]:
            if p.startswith("av_") and (P / "assets" / p).exists() and grey_head(P / "assets" / p):
                out.append(f"{i}: {p} looks like the grey head of an empty account: the real picture, or none")
        dead = [c for c in cells if c["id"] == i and (.25 if c["empty"] == "almost empty" else .5) < c["t"] < d - .3 and c["empty"]]
        for side in dict.fromkeys(c["empty"] for c in dead):
            t = [c["t"] for c in dead if c["empty"] == side]
            if side != "almost empty" or t[-1] - t[0] > .9:
                out.append(f"{i}: {side} at {', '.join(f'{q:g}' for q in t)} s: " + ("no flash and no empty white frame in this film: something stands there, or the white stays warm and lets the picture through" if side == "white"
                                                                                       else "fill it, start in the middle, or bring the second thing earlier"))
    return out


def grey_head(f):
    try:
        import numpy as np
        from PIL import Image
        a = np.asarray(Image.open(f).convert("RGB").resize((48, 48))).astype(int)
        return np.percentile(a.max(2) - a.min(2), 95) < 22 and len(np.unique((a // 24).reshape(-1, 3), axis=0)) <= 12
    except Exception:                                # noqa: BLE001
        return False


def look_at(film, w):
    """the cells of look/wN.jpg (look.py writes wN.json beside it) with what is empty in them: a half without any drawing in it"""
    f = film.FILM / "look" / f"{w}.json"
    try:
        import numpy as np
        from PIL import Image
        cells, ims, out = json.loads(f.read_text(encoding="utf-8")), {}, []
        for c in cells if isinstance(cells, list) else cells["cells"]:
            im = ims.setdefault(c["file"], None) or ims.__setitem__(c["file"], np.asarray(Image.open(f.with_name(Path(c["file"]).name)).convert("L")).astype(float)) or ims[c["file"]]
            out.append({**c, "empty": empty(im[c["y"]:c["y"] + c["h"], c["x"]:c["x"] + c["w"]])})
        return out
    except Exception:                                # noqa: BLE001  a help, never a stop
        return []


def empty(g):
    """'left half empty' | 'right half empty' | 'almost empty' | 'nearly black' | 'white' | '' of one small grey picture. The label of the sheet (top left) is left out"""
    import numpy as np
    g = g[int(g.shape[0] * .12):]
    if np.percentile(g, 99.5) < 56:
        return "nearly black"
    if np.percentile(g, .5) > 225:
        return "white"
    edge = np.hypot(np.diff(g, axis=1)[1:], np.diff(g, axis=0)[:, 1:]) > 14                       # letters, faces, things; a soft ground has none
    h, w = edge.shape
    busy = [edge[:, int(a * w):int(b * w)].mean() for a, b in ((.03, .47), (.53, .97))]
    if max(busy) >= .012 and min(busy) <= .0012:
        return "left half empty" if busy[0] < busy[1] else "right half empty"
    return "almost empty" if sum(edge[r * h // 3:(r + 1) * h // 3, k * w // 4:(k + 1) * w // 4].mean() > .004 for r in range(3) for k in range(4)) <= 4 else ""


def scripts():
    import shotbook
    return Path(shotbook.__file__).resolve().parent


def run(cmd, limit):
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limit, creationflags=NOWIN)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 1, f"no answer within {limit} s"


# ---------------------------------------------------------------- what go.py uses
def swap(f, text, was=None):
    """writes f in one step. Windows refuses it for a moment while another program reads the file: tried again for 3 s. was: the text it had, False = somebody has saved it since"""
    tmp = f.with_name(f".{f.stem}.{os.getpid()}_{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    end = time.time() + 3
    try:
        while True:
            if was is not None and f.read_text(encoding="utf-8") != was:
                return False
            try:
                os.replace(tmp, f)
                return True
            except PermissionError:
                if time.time() > end:
                    raise
                time.sleep(.05)
    finally:
        tmp.unlink(missing_ok=True)


def accept(f, ok=(), hold=()):
    """marks scenes in shots/wN.py: `ok` = good as it is, `hold` = not for the camera, also while it is being changed, until it is accepted. -> the text of the file"""
    text = old = f.read_text(encoding="utf-8")
    for i, (h, body, a, _) in sorted(blocks(text).items(), key=lambda q: -q[1][2]):
        m = re.match(r"# (draft|ok) (\w+)( HELD)?", text[a:])
        held = bool(m and m[3])
        if i in ok and m and m[1] == "draft" and "FOOTAGE FOR NOW" in text[a:text.find("@scene", a)]:      # the plan wants a device here: plain footage in its place is no answer
            print(f"NOT ACCEPTED {i}: it is plain footage where the plan has a device. Build the device, or put footage into the plan")
        elif i in ok and m and m[1] == "draft":
            text = text[:a] + f"# ok {m[2]}" + text[a + m.end():]
        elif i not in ok and (i in hold or held and h != sha(body)):       # the mark goes with the scene: fast_render.py leaves alone what is "an untouched draft"
            text = text[:a] + (f"# draft {sha(body)} HELD" + (text[a + m.end():] if m else "\n" + text[a:]) if m or text[a:].startswith("@scene") else text[a:])
    if text != old and not swap(f, text, old):
        return accept(f, ok, hold)
    return text


def marks(f):
    """{scene: "ok" | "draft" | "held"}. A scene somebody has changed is ok: only an untouched draft has to be accepted"""
    text, out = f.read_text(encoding="utf-8"), {}
    for i, (h, body, a, _) in blocks(text).items():
        out[i] = "held" if re.match(r"# draft \w+ HELD", text[a:]) else "draft" if text[a:].startswith("# draft ") and h == sha(body) else "ok"
    return out


def missing(film, i, body):
    """files with fixed names in the text of a scene that are not in project/assets yet: clip_d05, page_d05.png ..."""
    names = {n for n in re.findall(r'"((?:clip|page|ph|photo|cut|av|logo)_[\w-]+(?:\.\w{3,4})?)"', body)}
    return sorted(n if "." in n else n + (".mp4" if n.startswith("clip") else "") for n in names if not any((film.ASSETS / f"{n}{e}").exists() for e in ("", *CLIP, *PIC)))


def kept_events(P, i):
    try:
        return json.loads((P / "build" / "events" / f"{i}.json").read_text(encoding="utf-8")).get("events") or []
    except (OSError, ValueError, AttributeError):
        return []


def named(E, most=12):
    return ", ".join(f"{e['name']}" + (f" '{e['text'][:18].strip()}'" if e.get("text") and e["kind"] == "text" else "") + f" {e['on']:.1f}" for e in E[:most]) + (" ..." if len(E) > most else "")


def scenes_md(film, dev):
    """build/SCENES.md, the first version for materials_check.py: each scene with what it is made of. From the plan's "materials" ("pages 4, footage 3") or guessed from its device; a file the lead has written stays.
    A scene somebody makes is never guessed to be footage: it stands there with a question mark until the plan says it (rule R37)"""
    f, head = film.FILM / "build" / "SCENES.md", "# Scenes of the film, made by `film.py tables` from the plan"
    if f.exists() and not f.read_text(encoding="utf-8", errors="replace").startswith(head):
        return ""
    dna = next((q for q in (Path(film.STYLE) / "DNA.md", film.FILM / "DNA.md") if q.exists()), None)
    part = re.search(r"(?ms)^## Materials\s*$(.*?)(?=^## |\Z)", dna.read_text(encoding="utf-8", errors="replace")) if dna else None
    import materials_check
    import real_pictures as rp
    shares = materials_check.shares(dna.read_text(encoding="utf-8", errors="replace")) if part else {}
    names, sj = [n for n, v in shares.items() if v], Path(film.STYLE) / "style.json"
    kit = {q["id"]: q for q in json.loads(sj.read_text(encoding="utf-8")).get("devices") or []} if sj.exists() else {}
    say = {s["id"]: s for s in rp.scenes([dict(x, id=i, start=0.0, end=film.D(i)) for i, x in film.T.items()], kit, shares)}
    looks = (("pages", r"\bpage|headline|article|book|post\b|comment|document|quote"), ("people", r"portrait|person|people|face|cut-?out|photo"), ("sentence", r"sentence|words|title|typed|text on"),
             ("place", r"\bmap|timeline|chart|curve|bars|network|tree|logo|count|calendar|icon"))
    out, none = [head, "Look over the materials once: they are guessed from the devices. A scene with two says both: footage 4, pages 3. A question mark: write \"materials\" into build/plan.json", ""], []
    for i, x in film.T.items():
        d = dev.get(str(x.get("reference_device") or "").upper())
        text = " ".join(str(v) for v in (d.name.replace("_", " "), d.doc) if v)[:240].lower() if d else ""
        got = next((n for n, r in looks if n in names and re.search(r, text)), "footage")
        q = say[i]
        mat = ", ".join(f"{k} {v:.1f}" for k, v in q["mat"].items()) if q["mat"] and not q["lost"] else str(x.get("materials") or "") or ("?" if q["made"] and got == "footage" else f"{got} {film.D(i):.1f}")
        none += [i] if mat == "?" else []
        out.append(f"### {i} {x.get('anchor', '')}\n- Materials: {mat}\n- Device: {x.get('reference_device') or (('new: ' + str(x.get('new_effect') or 'made by hand')) if q['made'] else 'plain footage')}\n- Picture: {x.get('subject', '')}\n")
    f.write_text("\n".join(out), encoding="utf-8")
    return f"build/SCENES.md: {len(film.T)} scenes, for materials_check.py" + (f"\n{len(none)} made scenes do not say what they are made of ({' '.join(none)}): \"materials\" in build/plan.json, one of: {rp.allowed(shares)}" if none else "")


def event_names(events, told):
    """what happens in the scenes, by the names that a cue takes. Each list once, until it changes"""
    out = []
    for i, E in events.items():
        line = f"{i}: {named([e for e in E if e['kind'] != 'clip'] or E)}"
        if E and line not in told:
            told.add(line)
            out.append(line)
    return out


def cue_faults(film, w, events):
    """the sounds of a writer against what the scenes really have: at the mix 30 of 127 names of the last film did not exist"""
    f = film.FILM / "audio" / f"cues_{w}.json"
    try:
        rows = json.loads(f.read_text(encoding="utf-8"))
    except OSError:
        return []
    except ValueError as e:
        return [f"audio/cues_{w}.json cannot be read: {e}"]
    try:
        import scene_clock as sc
    except ImportError:
        return []
    P, out, turned = film.FILM / film._paths["project"], [], 0
    said = film.FILM / "mat" / "sounds.md"                                      # the names that there are: a wrong one stopped the mix of a film
    known = set(re.findall(r"\w+", said.read_text(encoding="utf-8"))) if said.exists() else set()
    known |= {q for f2 in (film.FILM / "audio" / "sfx").glob("*.*") for q in (f2.stem, re.sub(r"_\d+$", "", f2.stem))} if known else set()
    R = sc.shots_of(P)
    there, wrong, kind = {r["id"] for r in R}, {}, {}
    for n, c in enumerate(rows.get("cues", rows) if isinstance(rows, dict) else rows, 1):
        c = list(c.values()) if isinstance(c, dict) else list(c)
        if known and c and str(c[0]) not in known:
            out.append(f"cue {n}: there is no sound '{c[0]}' in mat/sounds.md or audio/sfx")
        if len(c) < 2 or not isinstance(c[1], str) or re.fullmatch(r"\s*\d+(\.\d+)?\s*", c[1]):
            continue
        plain = re.fullmatch(r"(\S+)\s+\+?(\d*\.?\d+)", c[1].strip())                      # 'g01 0.13' = 0.13 s after the cut: written so that the mix understands it
        if plain and plain[1] in film.T:
            at = f"{plain[1]} cut +{float(plain[2]):g}"
            old = next(q for q in (rows.get("cues", rows) if isinstance(rows, dict) else rows)[n - 1:n])
            old[next(k for k, v in old.items() if v == c[1]) if isinstance(old, dict) else 1] = c[1] = at
            turned += 1
        i = (c[1].split() or ["?"])[0]
        if i not in there:
            if i not in film.T:
                out.append(f"cue {n} {c[0]}: '{c[1]}': there is no scene {i}")
            continue
        E = events.get(i) or kept_events(P, i)
        try:
            sc.cue_time(c[1], R, {i: E}, film.FPS)
        except ValueError:
            if E:
                wrong.setdefault(i, []).append(f"'{c[1].split(None, 1)[-1]}' (cue {n})")
                kind[i] = [e for e in E if e["kind"] in {q.split()[0].strip("'") for q in wrong[i]}] or E
    out += [f"sounds of {i}: it has no {', '.join(L)}. It has {named(kind[i], 8)}; or write '{i} cut +1.2'" for i, L in wrong.items()]
    if turned:
        tmp = f.with_suffix(".tmp")
        tmp.write_text("[" + ",\n ".join(json.dumps(c, ensure_ascii=False) for c in rows) + "]\n" if isinstance(rows, list) else json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)
    return out


def look_alone(P, w, ids, sheet, wait):
    """without the server of film_server.py: look.py and shotbook.py themselves, ended when the time is over"""
    S, end, t = scripts(), time.time() + wait, time.time()
    jobs = {n: subprocess.Popen([sys.executable, *map(str, c)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
            for n, c in (("stills", [S / "look.py", "stills", P, "--changed", *ids, "--out", sheet]), ("late", [S / "shotbook.py", "late", P, *ids]))}
    got = {}
    for n, p in jobs.items():
        try:
            got[n] = [x for x in p.communicate(timeout=max(1, end - time.time()))[0].splitlines() if x.strip() and not re.match(r"wait(ing|ed)\b", x)]
        except subprocess.TimeoutExpired:
            p.kill()
    new = sheet.exists() and sheet.stat().st_mtime >= t
    late = [x for x in got.get("late", []) if re.match(r"\s*\w+: ", x) and " OK: " not in x]
    return {"ready": len(got) == 2, "waiting": [] if new else ids, "stills": got.get("stills", []), "late": late, "sheets": [str(sheet)], "changed": ids if new else [], "events": {}, "errors": {}}


def downloads(film, ids, each=2):
    """for scenes without a clip: the downloads that fit best by title, search and the words of the plan. -> [(scene, "VIDEO: title", picture)]; the writer orders the cut himself"""
    M, B = film.FILM / "mat", film.FILM / "build"
    try:
        plan = json.loads((B / "plan.json").read_text(encoding="utf-8"))
        X = {x["id"]: x for x in (plan if isinstance(plan, list) else plan["shots"])}
        L = [x.split(" | ") for x in (M / "videos.md").read_text(encoding="utf-8").splitlines() if " | " in x and x[0] != "#"]
    except (OSError, ValueError, KeyError):
        return []
    words = lambda s: {q for q in re.findall(r"[^\W\d_]{3,}|\d{4}", str(s).lower())} - {"the", "and", "for", "with", "from", "into", "his", "her", "that", "clip", "video"}
    have = {}
    for q in (M / "strips").glob("raw_*.jpg"):
        have.setdefault(re.sub(r"__\d+$", "", q.stem[4:]), q)
    V = [(x[0].strip(), x[-2], words(" ".join(x[-2:])), have[x[0].strip()]) for x in L if x[0].strip() in have and len(x) > 2]
    n = {}
    for v in V:
        for q in v[2]:
            n[q] = n.get(q, 0) + 1
    out = []
    for i in ids:
        x = X.get(i, {})
        a, b = words(x.get("queries")), words(f"{x.get('show')} {x.get('subject')}")
        best = sorted(((sum((2 if q in a else 1) / n[q] ** .5 for q in v[2] & (a | b)), v) for v in V), key=lambda s: -s[0])
        out += [(i, f"{v[0]}: {v[1][:60]}", v[3]) for s, v in best[:each] if s > .8]
    return out


def strips(film, w, say=print):
    """the clips of a writer as strips on one sheet, and for scenes without one the downloads that fit"""
    from PIL import Image, ImageDraw
    A = film.FILM / film._paths["project"] / "assets"
    src = (film.FILM / "shots" / f"{w}.py").read_text(encoding="utf-8")
    names = []
    for i, (_, body, a, b) in blocks(src).items():
        names += [(i, n, "" if n in body else "or") for n in dict.fromkeys(re.findall(r"\bclip_\w+", src[a:b])) if (A / f"{n}.mp4").exists()]
    rows = []
    want = [i for i, (_, body, *_) in blocks(src).items() if i not in {i for i, _, alt in names if not alt} and re.search(r"\bclip_\w+", body)]
    raw = downloads(film, want)

    def one(row):
        i, n, alt = row
        if alt == "DOWNLOAD":
            im = Image.open(raw_of[n]).convert("RGB")
            return row, im.crop((0, 0, im.width, min(im.height, round(im.width * .42))))
        f = next((q for q in (film.FILM / "mat" / "strips" / f"{n}.jpg", A / f"{n}_strip.jpg") if q.exists()), None)
        if not f:
            t = film.FILM / "build" / "tmp" / "strips" / f"{n}.jpg"
            t.parent.mkdir(parents=True, exist_ok=True)
            if not t.exists():
                run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(A / f"{n}.mp4"), "-vf", "fps=1,scale=240:135,tile=8x1", "-frames:v", "1", str(t)], 60)
            f = t
        try:
            return row, Image.open(f).convert("RGB")
        except OSError:
            return row, None
    raw_of = {n: q for _, n, q in raw}
    with ThreadPoolExecutor(2) as ex:
        rows = [r for r in ex.map(one, names + [(i, n, "DOWNLOAD") for i, n, _ in raw]) if r[1]]
    if not rows:
        return say("no clips in the drafts")
    W = 960
    ims = [(r, im.resize((W, round(im.height * W / im.width)))) for r, im in rows]
    half = (len(ims) + 1) // 2
    H = max(sum(im.height + 24 for _, im in q) for q in (ims[:half], ims[half:] or ims[:1]))
    S = Image.new("RGB", (2 * W + 10, H), "#111")
    g = ImageDraw.Draw(S)
    for c, q in enumerate((ims[:half], ims[half:])):
        y = 0
        for (i, n, alt), im in q:
            g.text((c * (W + 10) + 6, y + 5), f"{i}  {alt}  {n}", fill="#ffe14a" if not alt else "#9ab")
            S.paste(im, (c * (W + 10), y + 22))
            y += im.height + 24
    out = film.FILM / "look" / f"{w}_clips.jpg"
    out.parent.mkdir(exist_ok=True)
    S.save(out, quality=84)
    say(f"look/{w}_clips.jpg: {len(rows) - len(raw)} clips, {S.size[0]}x{S.size[1]}" + (f"; no clip yet: {' '.join(want)}, with {len(raw)} downloads that fit: order your seconds, all in one call: go {w} --cut \"{want[0]} clip_{want[0]} = VIDEO 12-17 : what is seen\" ..." if want else ""))


QUIET = 40                                           # s a scene has to rest before a reviewer gets it: its writer may be at the second round


def review_blocks(film):
    """[(writer, [4 to 6 neighbouring scenes])]: what one reviewer looks at in one go. Whole scenes of one writer, so that a finding goes to one place"""
    out = []
    for w, ids in groups_of(film).items():
        n = max(1, round(len(ids) / 5))
        out += [(w, ids[len(ids) * k // n:len(ids) * (k + 1) // n]) for k in range(n)]
    return [(w, g) for w, g in out if g]


def rev_file(film, g, end=".md"):
    return film.FILM / "build" / "tables" / f"rev_{g[0]}_{g[-1]}{end}"


def looks_now(film, i, body):
    """another value = this scene shows something else than before: its text, or a file it plays"""
    out = [sha(body)]
    win, pics = shot_files(film, i)
    for n in sorted({Path(q["src"]).name for q in win} | set(pics)):
        try:
            st = (film.ASSETS / n).stat()
            out.append(f"{n} {st.st_size} {st.st_mtime_ns}")
        except OSError:
            out.append(n)
    return hashlib.sha1("|".join(out).encode()).hexdigest()[:12]


def made(film, w, new=None):
    """{scene: hash of the text its page was made from}, kept by go in build/made/wN.json. new: more of them"""
    f = film.FILM / "build" / "made" / f"{w}.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if new:
        f.parent.mkdir(parents=True, exist_ok=True)
        swap(f, json.dumps({**d, **new}))
    return d


def gone(film, page):
    """files a finished page names that are not there: it would be black at that place"""
    names = set(re.findall(r"assets/([\w.\-]+\.(?:mp4|webm|png|jpe?g|webp|svg))", page.read_text(encoding="utf-8", errors="replace")))
    return sorted(n for n in names if not (film.ASSETS / n).exists())


def not_ready(film, w, g, now=None):
    """why these scenes cannot be shown to a reviewer yet, '' = they can: every one accepted, made from its text of now, with all its files, and left alone for a while (or handed over with go --done)"""
    f, P = film.FILM / "shots" / f"{w}.py", film.FILM / film._paths["project"]
    if not f.exists():
        return "no file yet"
    mark, src = marks(f), blocks(f.read_text(encoding="utf-8"))
    out, handed, was, saved = {}, (film.FILM / "build" / "handed" / w).exists(), made(film, w), f.stat().st_mtime

    def why(i):
        page = P / "compositions" / f"{i}.html"
        if i not in src:
            return "not there"
        if mark.get(i) in ("draft", "held"):
            return "untouched draft" if mark[i] == "draft" else "held"
        if not page.exists():
            return "not made"
        at = page.stat().st_mtime
        if i in was and was[i] != sha(src[i][1]) and at <= saved:        # a page that is newer than the file was made without go
            return "changed and not made again yet"
        if files := missing(film, i, src[i][1]):
            return f"waits for {files[0]}"
        if not handed and (now or time.time()) - at <= QUIET:
            return "changed just now"
        return f"waits for {files[0]}" if (files := gone(film, page)) else ""
    for i in g:
        if x := why(i):
            out.setdefault(x, []).append(i)
    return "; ".join(f"{' '.join(v)} {k}" for k, v in out.items())


FINDING = re.compile(r"^[\s*\-|]*`?(\w+)`?[\s*]*\|\s*([^|]*?)\s*\|[\s*]*(MUST|small)[\s*]*\|\s*(.+?)[\s|]*$", re.M | re.I)


def _shut(film, *line):
    return film.FILM / "build" / "closed" / hashlib.sha1("|".join(" ".join(x.split()) for x in line).encode()).hexdigest()[:16]


def close(film, ids):
    """the MUST lines of these scenes are repaired (or no fault): said by the writer, go wN --fixed ID, or by the lead, film.py review --fixed ID. -> what to print"""
    out = []
    for i in ids:
        n = 0
        for f, k, sec, kind, text in _lines(film):
            if k == i and kind.upper() == "MUST" and not _shut(film, f.stem, k, sec, text).exists():
                _shut(film, f.stem, k, sec, text).parent.mkdir(parents=True, exist_ok=True)
                _shut(film, f.stem, k, sec, text).write_text(f"{i} | {sec} | {text}", encoding="utf-8")
                n += 1
        out.append(f"{i}: {n} closed" if n else f"{i}: no open MUST line")
    return "MUST lines: " + ", ".join(out)


def _lines(film):
    for f in sorted((film.FILM / "review").glob("rev_*.md")):
        for x in FINDING.findall(f.read_text(encoding="utf-8", errors="replace")):
            yield (f, *x)


def findings(film, w=None):
    """[(scene, "second | MUST | what a viewer sees | what to do")] of the reviewers that still stand, MUST first. A MUST line stands until it is closed (close()): a writer who saves while the
    reviewer still looks has not repaired what he will write. A small one is over when the scene shows something else than the reviewer was given"""
    out, src = [], {}
    every = {i: k for k, v in groups_of(film).items() for i in v}
    looked = {}
    for f, i, sec, kind, text in _lines(film):
        v, must = every.get(i), kind.upper() == "MUST"
        if not v or w and v != w:
            continue
        if f.stem not in looked:
            try:
                looked[f.stem] = json.loads((film.FILM / "build" / "tables" / f"{f.stem}.json").read_text(encoding="utf-8"))["looked"]
            except (OSError, ValueError, KeyError):
                looked[f.stem] = {}
        if v not in src:
            src[v] = blocks((film.FILM / "shots" / f"{v}.py").read_text(encoding="utf-8"))
        if i not in src[v]:
            continue
        same = (now := looks_now(film, i, src[v][i][1])) == looked[f.stem].get(i, now)
        if same and not must or must and not _shut(film, f.stem, i, sec, text).exists():
            out.append((i, f"{sec} | {'MUST' if must else 'small'} | {text}" + ("" if same else " | CHANGED since the reviewer got it: repaired?")))
    return sorted(dict.fromkeys(out), key=lambda x: " | MUST | " not in x[1])


def open_reviews(film, w):
    """(blocks of this writer that a reviewer looks at now, those that wait for one, those that are back)"""
    out = [], [], []
    for v, g in review_blocks(film):
        if v == w:
            back = (film.FILM / "review" / rev_file(film, g).name).exists()
            out[2 if back else 0 if rev_file(film, g).exists() else 1].append(f"{g[0]} to {g[-1]}")
    return out


def stretches(film, say=print):
    """film.py review: every block of scenes, whether it can be reviewed, who has it, and the findings nobody has repaired"""
    now, ready, n = time.time(), 0, {}
    for w, g in review_blocks(film):
        f, back = rev_file(film, g), film.FILM / "review" / rev_file(film, g).name
        why = "" if f.exists() else not_ready(film, w, g)
        state = "reviewed" if back.exists() else f"with a reviewer for {(now - f.stat().st_mtime) / 60:.0f} min" if f.exists() else f"not yet: {why}" if why else "READY"
        ready += state == "READY"
        n[state.split(" ")[0]] = n.get(state.split(" ")[0], 0) + 1
        say(f"{film.F(g[0])[0] / film.FPS:6.1f}-{film.F(g[-1])[1] / film.FPS:.1f} {w} {g[0]} to {g[-1]}: {state}")
    say(f"{ready} ready now, {n.get('with', 0)} with a reviewer, {n.get('reviewed', 0)} reviewed. A reviewer takes the next one himself: python shots/film.py review next")
    for w in groups_of(film):
        L = [f"  {i} | {x}" for i, x in findings(film, w) if " | MUST | " in x]
        if L:
            say(f"{w}: MUST lines still open (repaired: film.py review --fixed ID)" + (" (" + w + " has handed over: send them to that writer)" if (film.FILM / "build" / "handed" / w).exists() else ", its `go` shows them") + "\n" + "\n".join(L))
    return 0


def review_next(film, say=print, wait=85):
    """film.py review next: the next block that is ready goes to the reviewer who asks: its page and its sheets. Waits a while for one"""
    end = time.time() + wait
    (film.FILM / "review").mkdir(exist_ok=True)
    while True:
        rest = [(w, g) for w, g in review_blocks(film) if not rev_file(film, g).exists()]
        if not rest:
            say("ALL SCENES ARE WITH A REVIEWER: nothing is left for you. Hand back")
            return 0
        for w, g in rest:
            if not not_ready(film, w, g):
                f = rev_file(film, g)
                try:
                    os.close(os.open(f, os.O_CREAT | os.O_EXCL))             # two reviewers ask at once: one gets it
                except OSError:
                    continue
                try:
                    say(review_page(film, g, f))
                    say(sheets(film, g, max(20, end - time.time())))
                except BaseException:
                    f.unlink(missing_ok=True)
                    raise
                say(f"WRITE review/{f.name}, one line a finding: scene | film second | MUST or small | what a viewer sees | what to do. Nothing found: the one line `no MUST`. Then: python shots/film.py review next")
                return 0
        if time.time() > end:
            say(f"no block is ready yet ({len(rest)} to come). Ask again: python shots/film.py review next")
            return 3
        time.sleep(2)


def sheets(film, g, wait):
    """the pictures for a reviewer from the stills server, without the camera: each scene just after it begins, once a second, just before it ends -> what to print"""
    P, out = film.FILM / film._paths["project"], film.FILM / "review" / f"{g[0]}_{g[-1]}"
    r = None
    try:
        import film_server
        r = film_server.review(str(P), list(g), str(out), wait=wait)
    except Exception as e:                           # noqa: BLE001
        return f"no sheets ({type(e).__name__}: {e}): python \"$S\"/look.py stills {film._paths['project']} {' '.join(f'{i}@events' for i in g)} --out review/{out.name}.jpg"
    if r is None:
        return f"the stills server does not answer: python \"$S\"/look.py stills {film._paths['project']} {' '.join(g)} --out review/{out.name}.jpg"
    files = [f"review/{Path(x).name}" for x in r.get("sheets") or []]
    return "LOOK AT, in one call: " + ", ".join(files) + (f"\nnot on them yet: {' '.join(r['waiting'])}: python \"$S\"/lib/film_server.py review {film._paths['project']} {' '.join(g)} --out review/{out.name}" if r.get("waiting") else "") + "".join(
        f"\nCANNOT BE SHOWN {i}: {e}" for i, e in (r.get("errors") or {}).items())


def review_page(film, ids, f):
    """the page of a reviewer: words with film seconds, what each scene is meant to be, what its files are said to show, where to look twice. Beside it what the scenes looked like then"""
    A, Z = film.F(ids[0])[0] / film.FPS, film.F(ids[-1])[1] / film.FPS
    stuff = material(film.FILM, film.ASSETS)
    seen, hints = {x.split(":")[0]: x.split("| in it: ")[-1] for x in shows(film, ids, stuff)}, [*once(twice(film, set(ids), stuff), faults(film, ids, [], stuff=stuff))]
    k = list(film.T).index(ids[0])
    out = [f"# Film second {A:.1f} to {Z:.1f}: {len(ids)} scenes ({ids[0]} to {ids[-1]}). scene | film seconds | what it is meant to show", ""]
    if k:
        p = list(film.T)[k - 1]
        out.append(f"(before: {p}, {film.T[p].get('subject', '')[:100]})")
    for i in ids:
        x, (p, q) = film.T[i], film.F(i)
        out += [f"## {i} | {p / film.FPS:.1f}-{q / film.FPS:.1f} | {x.get('is') or x.get('subject', '')}"]
        out += [f"   on purpose: {x['again']}"] if x.get("again") else []
        out += [f"   words on screen: {x['text']}"] if x.get("text") else []
        out += ["   voice: " + " ".join(f"{y['word']}" + (f"@{y['start']:.1f}" if n % 4 == 0 else "") for n, y in enumerate(y for y in film._WORDS if p / film.FPS - .1 <= y["start"] < q / film.FPS - .05))]
        out += [f"   its files are said to show: {seen[i]}"] if i in seen else []
    out += ["", "# Look twice (found by a program, often harmless)", *(hints[:20] or ["nothing"])]
    try:
        import rulebook
        out += ["", "# Ask of every scene. To the first one the answer has to be yes, to all others no; everything else is a finding", *(f"- {i} {q}" for i, q in rulebook.questions())]
    except (ImportError, OSError, ValueError):          # a project beside a skill without them
        pass
    src = {i: b for w in groups_of(film) if (film.FILM / "shots" / f"{w}.py").exists() for i, b in blocks((film.FILM / "shots" / f"{w}.py").read_text(encoding="utf-8")).items() if i in ids}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.with_suffix(".json").write_text(json.dumps({"at": time.time(), "looked": {i: looks_now(film, i, src[i][1]) for i in ids if i in src}}), encoding="utf-8")
    text = "\n".join(out) + "\n"
    f.write_text(text, encoding="utf-8")
    return text


def review(film, a, b, say=print):
    """film.py review A B: the filmed stretch, for what only shows in motion. It takes whole scenes, those that begin between a and b: the stretch then begins with the first picture of its first scene"""
    ids = [i for i in film.T if a - .05 <= film.F(i)[0] / film.FPS < b - .05]
    if not ids:
        raise SystemExit(f"no scene begins between {a:g} and {b:g} s")
    A, Z, name = film.F(ids[0])[0] / film.FPS, film.F(ids[-1])[1] / film.FPS, f"{a:g}_{b:g}"
    f = film.FILM / "build" / "tables" / f"rev_{name}.md"
    review_page(film, ids, f)
    say(f"build/tables/{f.name}: {len(ids)} scenes")
    P = film._paths["project"]
    recs = [json.loads(q.read_text(encoding="utf-8")) for q in sorted((film.FILM / P / "build" / "shots").glob("*.json"))]
    f.with_name("rev_shots.json").write_text(json.dumps({"fps": film.FPS, "shots": sorted((r for r in recs if "start_f" in r), key=lambda r: r["start_f"])}), encoding="utf-8")
    import host
    told = host.stretch(P, A, Z, name, ids)
    say(f"in the background, then look at review/motion_{name}/ and write review/{f.name}:\n  {told}" if told else
        f"in the background, then look at review/motion_{name}/ and write review/{f.name}:\n  python \"$S\"/fast_render.py {P} --stretch {A:.2f}-{Z:.2f} --out review/{name}.mp4 --audio build/voice.wav --wait 240 && "
        f"python \"$S\"/motion_check.py review/{name}.mp4 --project {P} --scenes build/tables/rev_shots.json --words build/words.json --voice build/voice.wav --only {','.join(ids)} --no-pages --out review/motion_{name}")


def card(film):
    dev = devices(film.STYLE / "pack" / "devices")
    out = film.FILM / "build" / "card.md"
    out.write_text("# The devices of the kit\n" + "\n".join(d.card(300) for _, d in sorted(dev.items())) + "\n", encoding="utf-8")
    print(f"build/card.md: {len(dev)} devices")
