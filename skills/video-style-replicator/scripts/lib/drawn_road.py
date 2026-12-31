"""drawn_road.py - what gatekeeper.py needs to know about a film whose pictures are made in code (drawn.py and the tools of engines.py), so that it goes the same road as every
other film: run.py look | film | review | release. The scenes are shots/*.js on one clock, not pages; everything else (the lock, the judged-false list, the reviewer's page) is gatekeeper.py."""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import drawn_mode as D

HERE = Path(__file__).resolve().parent
S = HERE.parent
NOWIN = 0x08000000 if sys.platform == "win32" else 0
# of the questions of every film, those a drawing can fail
ASK = ("R41", "R39", "R6", "R5", "R7", "R33", "R4", "R34", "R11", "R25")
QUESTIONS = [("eyes", "Is an eye outside its white or its head, do the two look different ways, does something lie over a face?"),
             ("feet", "Does somebody hang in the air, slide while they walk or stand, or stand without a shadow where the channel has one?"),
             ("weight", "Does somebody who sits, lies or leans look like a board on top of the thing, not sunk in and bent?"),
             ("arms", "Does an arm grow, bend the wrong way, or miss what the hand holds?"),
             ("lettering", "Does lettering leave its board, stand mirrored, is it spelled wrong or covered?"),
             ("hero", "Do you need more than half a second to find the hero?"),
             ("joke", "Does a joke need explaining, or miss its word, or get no pause?"),
             ("alive", "Does a scene stand still: nobody does anything, nobody reacts, nothing moves behind them?"),
             ("ours", "Is a line, a shadow, a shine or an empty wall not the channel's manner, or is a person, a sign or a joke the channel's own?")]


def files_of(project, i):
    """the files a shot is drawn from: its own, and those of the people and places it names. Files nobody names (look.json, what all shots share) count for every shot"""
    P = Path(project)
    code = {f: D.text(f) for f in D.sources(P) if f.name not in ("00_times.js", "times.json")}
    mine = [f for f, t in code.items() if f.parent.name == "shots" and i in D.shot_ids_in(t)]
    said = {f: "\n".join(t for g, t in code.items() if g.parent.name == "shots" and f != g and D.shot_ids_in(t)) for f in code}
    named = lambda f, t: re.search(rf"(?<![\w-]){re.escape(f.stem)}(?![\w-])", t)
    own = "\n".join(code[f] for f in mine)
    rest = [f for f in code if f not in mine and not (f.parent.name == "shots" and D.shot_ids_in(code[f]))]
    return mine, [f for f in rest if f.parent.name not in ("cast", "people", "sets") or named(f, own) or not named(f, said[f])]


def shots(film):
    """[(id, start, end)] of the shots that are written, on the clock of build/timeline.json"""
    there = D.shot_ids(film.project)
    tl = D.jload(film.build / "timeline.json") or {}
    return sorted(((str(s["id"]), float(s["start"]), float(s["end"])) for s in tl.get("shots", []) if str(s.get("id")) in there and s.get("end") is not None), key=lambda x: x[1])


def prints(film):
    """{shot: what its picture is made of}: its code, the people and places in it, its seconds"""
    out, seen = {}, {}
    for i, a, b in shots(film):
        h = hashlib.sha1(f"{a:.3f}-{b:.3f}".encode())
        for f in [q for L in files_of(film.project, i) for q in L]:
            if f not in seen:
                seen[f] = hashlib.sha1(f.read_bytes()).hexdigest()
            h.update(f"{f.name}={seen[f]}".encode())
        out[i] = h.hexdigest()[:16]
    return out


def page_of(film, i):
    """the file of a shot: a picture in DISMISSED.md has to be newer"""
    return next(iter(files_of(film.project, i)[0]), film.project / "shots" / f"{i}.js")


def look_tools(film, of_stops, _row, _lost):
    def of_drawing(film_, code, text):
        for x in D.cast_rows(D.jload(film.d / "build" / "plan.json") or {}, film.project, film.review / "CAST.md"):      # people and places, before their shots are judged
            yield _row(True, "cast", None, None, x)
        j = D.jload(film.project / "check" / "CHECK.json")
        if not isinstance(j, dict) or j.get("sha1") != D.sha(film.project):
            yield _lost("drawing", "the drawing was not looked at to the end: " + text.strip()[-300:])
            return
        for f in j.get("faults") or []:
            if f["check"] != "slow":                                             # the machine's affair, not the viewer's
                yield _row(True, f["check"], f.get("shot"), f.get("t"), f["what"])
    return [("plan", ["drawn.py", "plan", film.d], of_stops("plan")), ("drawing", ["drawn.py", "check", film.d], of_drawing)]


def review_tools(film, _row, _lost):
    def of_sheets(film_, code, text):
        m = film.review / "motion" / "MOTION.md"
        if not m.exists() or m.stat().st_mtime < film.final.stat().st_mtime:
            yield _lost("motion", "no sheets of the film: " + text.strip()[-300:])
            return
        for at, i, check, w in re.findall(r"^\|\s*(\d+:[\d.]+)\s*\|\s*(\S+)\s*\|\s*([\w-]+)\s*\|\s*(.*?)\s*\|\s*$", D.text(m), re.M):
            yield _row(True, check, i, int(at.split(":")[0]) * 60 + float(at.split(":")[1]), w)

    def of_print(film_, code, text):
        m, ours = re.search(r"OUT OF RANGE: (.*)", text), D.own_colours(film.style, film.project)
        if not m and "FINGERPRINT OK" not in text:
            yield _lost("fingerprint", "not measured: " + text.strip()[-300:])
        for w in m[1].split(", ") if m else []:
            if re.split(r"[:\s]", w.strip())[0] not in ours:                     # their hero has one strong colour, ours another: that MUST differ
                yield _row(True, "fingerprint", None, None, f"{w}: outside the channel's own range")
    ref = film.style / "fingerprint.json"
    return [("motion", ["drawn.py", "motion", film.d], of_sheets)] + \
        ([("fingerprint", ["fingerprint.py", "gate", film.final, "--ref", ref, "--out", film.review / "fingerprint.json"], of_print)] if ref.exists() else [])


def camera(film, *args):
    """the tool of this kit, with its words still | strip | render | check"""
    import engines
    k = D.technique(film.style)
    return subprocess.run([sys.executable, "-X", "utf8", str(engines.script(k, film.style)), *map(str, args)], cwd=film.d, stdin=subprocess.DEVNULL, creationflags=NOWIN,
                          **(dict(capture_output=True, text=True, encoding="utf-8", errors="replace") if args[0] == "still" else {}))


def stills(film, times, w, h):
    """pictures of film seconds, before there is a film"""
    from PIL import Image
    name, folder, out = "asked", film.project / "review", []
    want = list(dict.fromkeys(round(t, 2) for t in times))
    r = camera(film, "still", film.project, ",".join(f"{t:g}" for t in want), "--out", name)
    made = {t: folder / f"{name}_{t:g}.png" for t in want}
    for t in times:
        f = made[round(t, 2)]
        out.append(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS) if f.exists() else None)
    for f in [*made.values(), folder / f"{name}.jpg"]:
        f.unlink(missing_ok=True)
    if not any(out):
        raise RuntimeError(f"no stills for the reviewer: {(r.stdout + r.stderr).strip()[-300:]}")
    return out


def spoken(film):
    """-> f(shot, second in it): [(word, is it said now)] round that second, as look.spoken gives it for pages"""
    import drawn
    W, T = drawn.words_of(film.build), {i: a for i, a, _ in shots(film)}

    def at(i, t):
        if not W or i not in T:
            return []
        k = max((n for n, q in enumerate(W) if q[1] <= T[i] + t + .05), default=0)
        return [(q[0], n == k) for n, q in enumerate(W[max(0, k - 14):k + 15], max(0, k - 14))]
    return at


def beside(film, videos, still):
    """ten pictures of the channel (left) beside ten of ours (right)"""
    import empty_share
    A = shots(film)
    if not still:
        return empty_share.beside(film.project, videos, [(i, 0) for i, *_ in A], video=str(film.final), shots=A)
    ids = [A[round(k * (len(A) - 1) / 9)] for k in range(10)] if len(A) > 10 else A
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        for (_, a, b), im in zip(ids, stills(film, [(a + b) / 2 for _, a, b in ids], 480, 270)):
            if im:
                im.save(Path(t) / f"at-{(a + b) / 2:.2f}s.png")
        return empty_share.beside(film.project, videos, [(i, 0) for i, *_ in A], stills=t, shots=A)


def sheets(film, ids):
    """[(a sheet of review/motion, [its shot])]: four pictures a second of every shot, made by drawn.py motion"""
    return [(f, [i]) for i in ids for f in sorted((film.review / "motion").glob(f"{i}_[0-9][0-9].jpg"))]


def make(film, mix, changed):
    """films what changed, joins it with the sound -> exit code. changed: the shots whose picture is another one than in the last film; None = all of them; [] = only the sound is new"""
    part = changed is not None and (film.project / "render" / "film.mp4").exists()
    if not part or changed:
        r = camera(film, "render", film.project, *(["--only", ",".join(changed)] if part and D.tool(film.style)["shots"] else []))
        if r.returncode:
            return r.returncode
    tl = D.jload(film.build / "timeline.json") or {}
    return subprocess.run([sys.executable, "-X", "utf8", str(S / "drawn.py"), "join", str(film.d), "--audio", str(mix), "--fade", str(tl.get("fade", 0)), "--black", str(tl.get("black", 0))],
                          cwd=film.d, stdin=subprocess.DEVNULL, creationflags=NOWIN).returncode
