#!/usr/bin/env python3
"""
filler_check.py - generic stock where the line names something: named from the records, before a viewer names it.

    python filler_check.py FILM_DIR [--assets ASSETS.md] [--plan build/plan.json]        (also: source.py filler)

The rule: anonymous people "using a phone", "in an office", "looking happy", an empty sofa or an empty desk are a right picture only when the
line speaks of people in general. Every other line gets the subject's own footage, page, app or place, or a device of the kit.
Read from ASSETS.md (a row that points to another list, "see F2.md sofa_phone", is followed into mat/ and build/) and the lines of plan.json.
FILLER = stock people or empty rooms under a line that names the subject, a fact or a figure: exit 1. LOOK = a line about people in general whose
picture does not show the thing it says, or whose record says so itself. A picture that is right all the same: `- filler f05: why` in review/DISMISSED.md.
"""
import argparse
import json
import re
import sys
from pathlib import Path

STOCK = re.compile(r"(?i)mixkit|coverr|pexels|pixabay|videvo|videezy|vecteezy|istock|shutterstock|storyblocks|artgrid|envato|free stock")
WHO = re.compile(r"(?i)\b(wom[ae]n|m[ae]n|people|persons?|someone|somebody|girls?|boys?|guys?|friends?|famil(?:y|ies)|father|mother|daughter|son|couple|teen(?:ager)?s?|kids?|child(?:ren)?|workers?|"
                 r"employees?|colleagues?|team|travell?ers?|commuters?|users?|crowd|student|business(?:wo)?m[ae]n|hands?|fingers?|thumb)\b")
IDLE = re.compile(r"(?i)\b(phones?|smartphones?|laptops?|computers?|tablets?|screens?|keyboard|typing|scroll\w*|offices?|desks?|meeting|sofas?|couch|bed|laugh\w*|smil\w*|happy|sad|think\w*|look\w*|"
                  r"walk\w*|sit\w*|wait\w*|television|tv)\b")
BARE = re.compile(r"(?i)\b(empty|deserted|vacant|minimalist)\b.{0,40}\b(sofas?|couch|offices?|rooms?|desks?|chairs?|corridor|street)\b")
ANYONE = re.compile(r"(?i)\b(people|person|everybody|everyone|anybody|anyone|nobody|no one|somebody|someone|users?|viewers?|customers?|subscribers?|fans?|kids|children|teenagers?|parents|famil(?:y|ies)|"
                    r"workers?|employees?|executives|startups?|companies|friends?|millions|billions|you|your|we|us|our|ordinary|each other|most of (?:them|us))\b")
ADMITS = re.compile(r"(?i)\bnot (?:an? |the |really )?(?:real|actual|true|exact)\b|\bstand[- ]?in\b|\bnearest\b|\binstead of\b|\bplaceholder\b")
LEFT = set("""the a an and or of in on at to for with from by as is are was were be been it its this that they them their he she his her you your we our so but not no now then most more just even only into over
 under up down out off all any every each some one two three first last still also very much many than too there here what when who how why if had has have did do does could would can may might will get got
 people everybody everyone""".split())


def sentences(rows):
    """[(id, line)] -> {id: (the sentence the line is a part of, what it goes on from)}. A short one that names nobody ("The bus, the queue, the
    coffee break.") goes on from the sentence before it"""
    out, run, before = {}, [], ""
    for k, (i, text) in enumerate(rows):
        run.append((i, str(text or "").strip()))
        if re.search(r"[.!?][\"'”’)]*$", run[-1][1]) or k == len(rows) - 1:
            s = " ".join(t for _, t in run)
            old = before if len(s.split()) <= 9 and not re.search(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]{2,}", s) and not ANYONE.search(s) else ""
            out.update({j: (s, old) for j, _ in run})
            before, run = s, []
    return out


def words(s):
    return {w.rstrip("s") for w in re.findall(r"[a-z]{3,}", re.sub(r"(?<=[a-z])-(?=[a-z])", "", str(s).lower()))} - {w.rstrip("s") for w in LEFT}


def judge(line, shown, stock=True, names=()):
    """"" or why this picture is filler under this line. line: (its sentence, what it goes on from); names: the subject of the film"""
    if not stock or not shown or any(n and str(n).lower() in str(shown).lower() for n in names):
        return ""
    line, before = (line, "") if isinstance(line, str) else line
    t = re.sub(r"\([^)]*\)", " ", str(shown))                          # file names and notes in brackets
    who, bare = WHO.search(t) and IDLE.search(t), BARE.search(t)
    if not who and not bare:
        return ""
    # the subject in a sentence that also speaks of people ("built for people on the move") may be told with people; alone, it wants itself
    named = next((n for n in names for s in re.split(r"(?<=[.!?])\s+", line) if n and re.search(rf"(?i)\b{re.escape(str(n))}\b", s) and not ANYONE.search(s)), None)
    figure = re.search(r"(?i)\$|%|\b(?:million|billion|percent)\b", line)
    if not named and not figure and ANYONE.search(f"{before} {line}") and not bare:
        return ""
    what = "an empty room or sofa" if bare else "anonymous people"
    return f"{what}, " + (f"but the line speaks of {named}" if named else "but the line gives a figure" if figure else "and the line is not about people in general")


def lists(film):
    """{name of a finished file: its line} from the lists the builders wrote (mat/*.md, build/*.md)"""
    out = {}
    for f in sorted([*(film / "mat").glob("*.md"), *(film / "build").glob("*.md")]):
        for x in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"\s*[-*]?\s*`?([\w-]+)\.(?:mp4|mov|webm|jpe?g|png)\b`?\s*\|(.*)", x)
            if m:
                out.setdefault(m[1], m[2])
    return out


def records(film, assets=None):
    """[(shot id, what it shows, is it stock?)] from ASSETS.md, rows for real and other footage only"""
    more, out = None, []
    f = Path(assets) if assets else film / "ASSETS.md"
    if not f.exists():
        sys.exit(f"{f} is missing")
    for x in f.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*[-*]\s*([\w ,+/]+?):\s*(real|alt)\s*\|(.*)", x)
        if not m:
            continue
        cells = [c.strip() for c in m[3].split("|")]
        text = " | ".join(cells)
        for n in re.findall(r"\bsee\s+[\w./-]+\.md\s+([\w-]+)", text) + re.findall(r"\b[\w-]+\.md\s+([\w-]+)", text):
            more = lists(film) if more is None else more
            text += " | " + more.get(n, "")
        shown = " ".join(c for c in re.split(r"\s*\|\s*", text) if not re.match(r"(?i)(https?://|see\s|\d+x\d+|[\d.]+\s*-)", c))
        for i in re.split(r"[\s,+/]+", m[1].strip()):
            out.append((i, re.sub(r"https?://\S+", "", shown).strip(), text))
    return out


def check(film, assets=None, plan=None):
    """-> (filler [(id, line, shown, why)], look [...], the other shots with people from stock, how many footage rows, how many of them stock)"""
    film = Path(film)
    p = json.loads(Path(plan or film / "build" / "plan.json").read_text(encoding="utf-8-sig"))
    shots, names = (p.get("shots", []), (p.get("topic") or {}).get("entities") or []) if isinstance(p, dict) else (p, [])
    line = {str(s["id"]): str(s.get("line") or s.get("anchor") or "") for s in shots}
    ctx = sentences(list(line.items()))
    waived = film / "review" / "DISMISSED.md"
    ok = set(re.findall(r"(?mi)^\s*-\s*filler\s+([\w-]+)\s*:\s*\S", waived.read_text(encoding="utf-8", errors="replace"))) if waived.exists() else set()
    filler, look, fine, n, st = [], [], [], 0, 0
    for i, shown, text in records(film, assets):
        stock = bool(STOCK.search(text))
        n, st = n + 1, st + stock
        if i not in line or i in ok or not stock:
            continue
        why = judge(ctx[i], shown, True, names)
        if why:
            filler.append((i, line[i], shown, why))
        elif ADMITS.search(text):
            look.append((i, line[i], shown, "its own record says it is not the real thing"))
        elif len(line[i].split()) <= 4 and words(line[i]) and not words(line[i]) & words(re.sub(r"\([^)]*\)", " ", shown)):
            look.append((i, line[i], shown, "the record does not name what the line says"))
        elif WHO.search(re.sub(r"\([^)]*\)", " ", shown)):
            fine.append(i)
    return filler, look, fine, n, st


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--assets")
    ap.add_argument("--plan")
    a = ap.parse_args()
    filler, look, fine, n, st = check(a.film, a.assets, a.plan)
    for tag, rows in (("FILLER", filler), ("LOOK  ", look)):
        for i, line, shown, why in rows:
            print(f"{tag} {i}: {why}\n         line: {line}\n         picture: {shown[:150]}")
    if fine:
        print(f"allowed, the line is about people in general; does each show exactly what is said? {', '.join(dict.fromkeys(fine))}")
    print(f"{n} real pictures, {st} from free stock ({100 * st / max(1, n):.0f} %); {len(filler)} filler, {len(look)} to look at" +
          ("\nfix: the subject's own footage, page, app or place (source.py clips find ... --only " + ",".join(x[0] for x in filler) + "), or a device of the kit" if filler else ""))
    return bool(filler)


if __name__ == "__main__":
    sys.exit(main())
