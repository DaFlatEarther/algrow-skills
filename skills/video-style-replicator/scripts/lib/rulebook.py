#!/usr/bin/env python3
"""rulebook.py - reads RULES.md, the one place where the rules of a film are written, and hands them out when they are needed

    rulebook.py                   every rule in one line, with the steps at which it is handed out
    rulebook.py card build        the rules of one step, one line each (plan material build sound look film review); build holds the ones of sound as well
    rulebook.py R39               one rule, everything about it
    rulebook.py row tilted        the rule a line of a check belongs to: its name, or the whole printed line
    rulebook.py questions         what a fresh reviewer answers. The first one wants a yes, all others a no
    rulebook.py check             is the file itself in order? exit 1 when not

From another program: load() -> {id: {title, theme, when, measured, asked, do, more}}, card(step), page(what), questions(), rule(id), of_row(row), faults(). RULES.md is read once a run."""
import re
import sys
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "RULES.md"
STEPS = ("plan", "material", "build", "sound", "look", "film", "review")
FIELDS = ("when", "measured", "asked", "do", "drawn", "more")
FIRST = ("R41", "R39", "R6")                                    # the questions a reviewer gets first
DO, CARD, BUILD, ASKED = 300, 14, 3500, 16                      # characters of a `do`; rules of a step; characters of the `build` ones; questions
WIDE = set("plan book materials kit asset fingerprint rules motion picture pairs gate".split())      # whole checks: what their line says comes first
HEAD = re.compile(r"^###\s+(R\d+)\s+(.+?)\s*$")
FIELD = re.compile(rf"^- ({'|'.join(FIELDS)}):\s*(.*?)\s*$")
CELL = r"(?:\|\s*|^\s*-?\s*(?:BLOCK|OUT|look|[BW]\d+)\s+(?:[^\s:]+:?\s+)?|^\s*){}\s*(?:\||\(|:|\s{{2,}}|$)"      # where a check prints the name of its row: a table cell, or behind the scene


def _read(path):
    """-> (rules as they stand in the file, [(id, field written twice or line that belongs to nothing)])"""
    out, odd, theme, r, last = [], [], "", None, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            theme, r = line[3:].strip(), None
        elif m := HEAD.match(line):
            r, last = dict(id=m[1], title=m[2], theme=theme, **dict.fromkeys(FIELDS, "")), None
            out.append(r)
        elif line.startswith("###"):
            odd.append(("", f"no rule: {line[:60]}"))
            r = None
        elif r and (m := FIELD.match(line)):
            if r[m[1]]:
                odd.append((r["id"], f"`{m[1]}` is there twice"))
            r[m[1]], last = m[2], m[1]
        elif r and line.strip():
            if last is None or not line.startswith("  "):
                odd.append((r["id"], f"a line that belongs to no field: {line.strip()[:60]}"))
            else:
                r[last] += ("\n" if last == "more" else " ") + line.strip()
    return out, odd


def _rows(text):
    """`tilted "cut by the"` -> ['tilted', 'cut by the']"""
    return [a or b for a, b in re.findall(r'"([^"]+)"|([^\s",]+)', "" if text == "-" else text)]


@lru_cache(maxsize=8)
def _load(path, when):
    out = {}
    for r in _read(path)[0]:
        r = dict(r, when=r["when"].split(), measured=_rows(r["measured"]), asked="" if r["asked"] == "-" else r["asked"])
        out.setdefault(r.pop("id"), r)
    return out


def load(path=None, drawn=False):
    """{id: {"title", "theme", "when": [steps], "measured": [rows], "asked", "do", "more"}} in the order of the file. drawn: for a film whose pictures are made in code, with the `do` meant for it, without the rules about footage"""
    p = Path(path or FILE)
    L = _load(str(p), p.stat().st_mtime_ns)
    if not drawn:
        return L
    parts = lambda r: (r["drawn"].partition(" | ")[::2] if " | " in r["drawn"] else (r["title"], r["drawn"] or r["do"]))
    return {i: dict(r, title=parts(r)[0], do=parts(r)[1]) for i, r in L.items() if r["drawn"] != "-"}


def card(step, path=None, drawn=False):
    """the rules somebody can act on at this step, ready to print, those of `sound` behind those of `build`; "" for a step without any"""
    L = load(path, drawn).items()
    return "\n".join(f"{i} {r['title']}: {r['do']}" for s in ((step, "sound") if step == "build" else (step,)) for i, r in L if s in r["when"] and (s == step or step not in r["when"]))


def page(what="", path=None, drawn=False):
    """for `run.py rules [WHAT]`: nothing = every rule in one line, a step = its card, an id = the whole rule"""
    what = str(what or "").strip()
    if not what:
        return "\n".join(f"{i} {r['title']}  ({' '.join(r['when'])})" for i, r in load(path, drawn).items())
    if re.fullmatch(r"[Rr]?\d+", what):
        return rule(what, path, drawn)
    return card(what.lower(), path, drawn) or f"no rules for `{what}`: give an id (R39) or a step ({' '.join(STEPS)})"


def questions(path=None):
    """[(id, question)] for the eyes of a reviewer. The first one (R41) wants a yes, every other one a no"""
    q = [(i, r["asked"]) for i, r in load(path).items() if r["asked"]]
    return sorted(q, key=lambda x: FIRST.index(x[0]) if x[0] in FIRST else len(FIRST))


def rule(i, path=None, drawn=False):
    """one rule with all that is said about it; ids as people write them: R39, r39, 39"""
    i = "R" + re.sub(r"\D", "", str(i))
    r = load(path, drawn).get(i) or load(path).get(i)
    if not r:
        return f"{i}: no such rule"
    by = ", ".join(r["measured"]) or "no program, by eye"
    return "\n".join([f"{i} {r['title']}  ({r['theme']}; steps: {', '.join(r['when'])})", r["do"], *([] if drawn or not r["drawn"] else ["In a film whose pictures are made in code: " + (r["drawn"] if r["drawn"] != "-" else "this rule is not for it")]), *([r["more"]] if r["more"] else []), f"Measured: {by}", *([f"Asked: {r['asked']}"] if r["asked"] else [])])


@lru_cache(maxsize=4)
def _index(path, when):
    """({name: id}, [(piece of a line, id)], the longest first)"""
    L = [(x, i) for i, r in _load(path, when).items() for x in r["measured"]]
    return {x: i for x, i in reversed(L)}, sorted(((x, i) for x, i in L if " " in x or not re.fullmatch(r"[\w-]+", x)), key=lambda q: -len(q[0]))


def of_row(row, path=None):
    """the rule that a row of a check stands for, None when it is nobody's. row: its name (`tilted`), the line as the check printed it, or `name: line`: of a whole check (`plan`) only the line says which rule"""
    p, row = Path(path or FILE), str(row).strip()
    names, pieces = _index(str(p), p.stat().st_mtime_ns)
    if row in names:
        return names[row]
    words = [w for w in dict.fromkeys(re.findall(r"[A-Za-z]+(?:[-_][a-z]+)*", row)) if w in names and w not in WIDE]
    for w in words:                                             # where a check writes its name; elsewhere in a line "small" is only a word
        if re.search(CELL.format(re.escape(w)), row) or re.search(rf":\s+{re.escape(w)}\s\(", row):
            return names[w]
    if hit := next((i for x, i in pieces if x in row), None):
        return hit
    return next((names[w] for w in words if re.search(r"[-_]", w)), None) or names.get(row.partition(":")[0])


def faults(path=None):
    """what is wrong with RULES.md itself -> lines, [] when it is in order"""
    L, odd = _read(path or FILE)
    bad, seen, owner = [f"{i}: {w}" if i else w for i, w in odd], set(), {}
    for r in L:
        i, steps, rows = r["id"], r["when"].split(), _rows(r["measured"])
        say = lambda t: bad.append(f"{i}: {t}")                # noqa: B023 (used at once)
        if i in seen:
            say("is there twice")
        seen.add(i)
        for f in ("when", "measured", "asked", "do"):
            if not r[f]:
                say(f"has no `{f}`" + (" (write - for none)" if f in ("measured", "asked") else ""))
        if not r["theme"]:
            say("stands under no theme (##)")
        for s in [s for k, s in enumerate(steps) if s not in STEPS or s in steps[:k]]:
            say(f"`{s}` is no step, or is there twice: {' '.join(STEPS)}")
        if not rows and r["asked"] in ("", "-"):
            say("is neither measured nor asked: nobody would find a breach of it")
        if r["asked"] not in ("", "-") and not (r["asked"].endswith("?") and r["asked"].count("?") == 1):
            say("`asked` is one question")
        for f in ("do", "drawn"):
            if len(r[f]) > DO:
                say(f"`{f}` has {len(r[f])} characters, {DO} at most: the rest belongs in `more`")
            if len(re.findall(r"[.!?](?=\s|$)", re.sub(r"`[^`]*`", "x", r[f]))) > 2:
                say(f"`{f}` has more than two sentences")
        for x in rows:
            if x in owner:
                say(f"`{x}` belongs to {owner[x]} already")
            owner.setdefault(x, i)
    for s in STEPS:
        C = [f"{r['id']} {r['title']}: {r['do']}" for r in L if s in r["when"].split()]
        n = sum(map(len, C)) + max(0, len(C) - 1)
        if not C or len(C) > CARD:
            bad.append(f"card {s}: {len(C)} rules, 1 to {CARD}: take out one that a program finds at once")
        if s == "build" and n > BUILD:
            bad.append(f"card build: {n} characters, {BUILD} at most")
    if (n := sum(r["asked"] not in ("", "-") for r in L)) > ASKED:
        bad.append(f"{n} questions, {ASKED} at most: a reviewer who gets more answers none well")
    return bad


def main(a):
    if a and a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    if not a:
        print(page())
        return 0
    if a[0] == "card" and len(a) > 1:
        t = card(a[1])
        print(t or f"no card for `{a[1]}`; there are: {' '.join(STEPS)}")
        return 0 if t else 2
    if a[0] == "questions":
        print("\n".join(f"{i} {q}" for i, q in questions()))
        return 0
    if a[0] == "row" and len(a) > 1:
        i = of_row(" ".join(a[1:]))
        print(rule(i) if i else f"no rule is measured by {' '.join(a[1:])}")
        return 0 if i else 1
    if a[0] == "check":
        bad = faults()
        print("\n".join(bad) or f"OK: {len(load())} rules, {len(questions())} questions, cards: " + ", ".join(f"{s} {len(card(s).splitlines())} ({len(card(s))} characters)" for s in STEPS))
        return bool(bad)
    if all(re.fullmatch(r"[Rr]?\d+", x) for x in a):
        print("\n\n".join(rule(x) for x in a))
        return 0 if all("R" + re.sub(r"\D", "", x) in load() for x in a) else 1
    sys.exit(__doc__)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
