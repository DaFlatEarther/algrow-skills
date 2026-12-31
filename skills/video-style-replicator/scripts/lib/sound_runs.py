"""sound_runs.py - sounds that rattle: many hits in one go (rule R38), and the same sound again and again (rule R31)

Used by mix_audio.py (mix: thins the runs by itself; check and `runs CUES.json`: says and stops) and by `shotbook.py cues`.

    a hit     a cue of 1.5 s or less; what starts within 0.05 s of it is the same hit (two recordings laid over each other). Longer ones are beds, they do not count
    a run     more than 3 hits inside 0.6 s, or more than 5 inside 1.5 s. Many things that land in one go get ONE sound, a recording as long as the move, or the first and the last
    thinned   the first hit stays, then one at least every 0.3 s, each softer, and the last one
    again     the same recording, or the same kind (the name without its last _a or _1): more than 4 times inside a minute is said, more than 8 stops. Keys
              that are typed in one go are one time
    a mark    a highlight, an underline, a number that changes colour is silent; the first one of a chapter or the punch line may have a sound: more than 1 a minute is said, more than 4 stop"""
import json
import re
from pathlib import Path

FEW, MANY = (3, .6), (5, 1.5)                   # so many hits at most inside so many seconds
GAP, SOFTER, LAYER, LONG, BREATH = .3, .8, .05, 1.5, .5
AGAIN, FAR = 4, 8                               # the same kind a minute: said, stopped
MARKS, MARKS_FAR = 1, 4
SIGNAL = re.compile(r"bell|ding|chime|ting|ping|gong|register|till|jingle")      # sounds that say "look here": one kind, whatever the recording is called
MARK = re.compile(r"mark(?:er)?s?\b|highlight|underlin|colou?r change|(?:turns|goes) (?:green|red|yellow)", re.I)


def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def kind(name):
    return re.sub(r"(?:_[a-z]|_?\d+)$", "", str(name)) or str(name)


def listed(cues):
    """the cues as a list: a file may also say {"cues": [...]}, and a cue {"kind", "at", "len", "vol", "sees"}"""
    return [list(c.values()) if isinstance(c, dict) else c for c in (cues.get("cues", []) if isinstance(cues, dict) else cues)]


def hits(cues, length=None):
    """[{"i": [places in the list], "t", "names", "vol"}] in the order of the film. length(name): seconds of a recording, for a cue without a length"""
    out = []
    for i, c in sorted(enumerate(cues), key=lambda q: float(q[1][1])):
        c = list(c) + [None, None]
        d = float(c[2]) if c[2] else (length(c[0]) if length else None)
        if d is not None and d > LONG:
            continue
        if out and float(c[1]) - out[-1]["t"] <= LAYER:
            out[-1]["i"].append(i)
            out[-1]["names"].append(str(c[0]))
        else:
            out.append(dict(i=[i], t=float(c[1]), names=[str(c[0])]))
    return out


def runs(H):
    """[(first, last)] places in hits() between which it rattles"""
    out = []
    for n, s in (FEW, MANY):
        out += [[k, k + n] for k in range(len(H) - n) if H[k + n]["t"] - H[k]["t"] < s - 1e-6]
    joined = []
    for a, b in sorted(out):
        if joined and a <= joined[-1][1]:
            joined[-1][1] = max(b, joined[-1][1])
        else:
            joined.append([a, b])
    out = []
    for a, b in joined:                                                      # two moves with a breath between them are two runs, each with its own second
        at = [a] + [k for k in range(a + 1, b + 1) if H[k]["t"] - H[k - 1]["t"] > BREATH] + [b + 1]
        parts = [(x, y - 1) for x, y in zip(at, at[1:]) if y - 1 > x]
        out += parts if any(y - x >= FEW[0] for x, y in parts) else [(a, b)]
    return out


def say_run(H, a, b):
    names = list(dict.fromkeys(kind(n) for h in H[a:b + 1] for n in h["names"]))
    return f"{b - a + 1} hits in {H[b]['t'] - H[a]['t']:.1f} s at {clock(H[a]['t'])} ({', '.join(names[:5])})"


def thin(cues, length=None):
    """-> (the cues without the rattle, what was taken out)"""
    H, gone, soft, said = hits(cues, length), set(), {}, []
    for a, b in runs(H):
        keep = [a]
        for k in range(a + 1, b):
            if H[k]["t"] - H[keep[-1]]["t"] >= GAP - 1e-6 and H[b]["t"] - H[k]["t"] >= GAP - 1e-6:
                keep.append(k)
        for n, k in enumerate(keep):
            for i in H[k]["i"]:
                soft[i] = SOFTER ** n
        out = [k for k in range(a, b) if k not in keep]
        gone |= {i for k in out for i in H[k]["i"]}
        if out:
            said.append(f"{say_run(H, a, b)}: {len(out)} taken out, the others 0.3 s apart and softer. Better: one recording as long as the move")
    new = []
    for i, c in enumerate(cues):
        if i in gone:
            continue
        c = list(c)
        if soft.get(i, 1) < 1:
            c += [None] * (4 - len(c))
            c[3] = round((float(c[3]) if c[3] is not None else .5) * soft[i], 3)
        new.append(c)
    return new, said


def most(times, span=60.0):
    """(how many at most inside `span` seconds, where that minute begins)"""
    best, j = (0, 0.0), 0
    for i, t in enumerate(times):
        while t - times[j] >= span:
            j += 1
        best = max(best, (i - j + 1, -times[j]))
    return best[0], abs(best[1])


def judge(cues, ref=None, length=None):
    """-> (what stops, what to look at). ref: the "range" of the channel's fingerprint.json; with `hits_per_min` in it the film is held against the channel"""
    H, stop, look = hits(cues, length), [], []
    R = runs(H)
    for a, b in [q for q in R if q[1] - q[0] >= FEW[0]] or R:
        stop.append(f"{say_run(H, a, b)}: at most {FEW[0]} inside {FEW[1]} s and {MANY[0]} inside {MANY[1]} s. One sound for the whole move, or the first and the last")
    by, marks = {}, []
    for h in H:
        for n in {kind(n) for n in h["names"]} | ({"bells and chimes"} if any(SIGNAL.fullmatch(p) for n in h["names"] for p in str(n).lower().split("_")) else set()):
            L = by.setdefault(n, ([], []))
            if not L[1] or h["t"] - L[1][-1] > BREATH + .1:                  # keys that are typed, bills that are counted: one move, one time
                L[0].append(h["t"])
            L[1].append(h["t"])
        if any(re.match(r"highlight|underlin", str(cues[i][0])) or len(cues[i]) > 4 and MARK.search(str(cues[i][4] or "")) for i in h["i"]):      # a marker pen that writes or crosses out is none
            marks.append(h["t"])
    for n, (T, _) in sorted(by.items(), key=lambda q: -most(q[1][0])[0]):
        c, at = most(T)
        if c > AGAIN:
            (stop if c > FAR and " " not in n else look).append(f"`{n}` {c} times inside the minute from {clock(at)} (about {AGAIN} is enough): other recordings, or silence where the eye already sees it")
    c, at = most(marks)
    if c > MARKS:
        (stop if c > MARKS_FAR else look).append(f"{c} highlights, underlines or colour changes with a sound inside the minute from {clock(at)}: silent, but for the first one of a chapter or the punch line")
    own = (ref or {}).get("hits_per_min")
    if own and len(H) > 1:
        rate = len(H) / max(1.0, (H[-1]["t"] - H[0]["t"]) / 60)
        if rate > 1.25 * own[1]:
            (stop if rate > 2 * own[1] else look).append(f"{rate:.0f} hits a minute, the channel {own[0]:.0f} to {own[1]:.0f}: keep the ones for what lands or breaks")
    return stop, look


def channel(out):
    """the "range" of the kit's fingerprint.json for a file inside the film's job folder, None without one"""
    import origin_check
    for d in Path(out).resolve().parents[:4]:
        if (d / "RUN.json").exists() or (d / "build").is_dir() and (d / "project").is_dir():
            pack = origin_check.find_pack(d)
            try:
                return json.loads((pack.parent / "fingerprint.json").read_text(encoding="utf-8")).get("range") if pack else None
            except (OSError, ValueError):
                return None
    return None
