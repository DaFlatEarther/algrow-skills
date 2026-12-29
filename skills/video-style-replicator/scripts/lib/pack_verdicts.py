"""The second opinion on a pack: somebody who did not build the devices compares each one with its original.

`run.py review` makes a round in style/review/round-N/: one sheet per device that has no verdict yet (the original above,
ours below, at the same moments), in random order and without device IDs, and ANSWERS.md to fill. A few sheets pair an
original with ANOTHER device's clip. A reviewer who passes one of those did not look, and the round does not count.

A bar that stays OFF is accepted here only, by the reviewer, never by the builder. A verdict belongs to the exact build it
was given on (the fingerprint of pack_parts.current: the picture, the moment, the box): change the device and it is asked for
again, notes in the page do not count. Whoever works alone answers the sheets itself, after a pause, from the pictures only.
"""
import json
import random
import re
from pathlib import Path

import drawn_mode
import pack_parts as prove

TRIES = 2       # sent back this often, a device goes out with its difference named: more rounds stop helping
PART = 30       # sheets for one reviewer: more, and the last ones are not looked at
SAME = 0.5      # the same bar excused on more of the pack than this: it was measured wrong, or the style was not matched
BRIEF = """# Compare each rebuild with its original

You did not build these. Someone will use them believing they look and move like the originals, so find what does not.
Open every sheet in this folder. The three double rows show the first moments, the whole effect, and the last moments; in
each, the ORIGINAL is above and the REBUILD below, at the same time. "clip over" means that this side has ended: no freeze
and no fault by itself, only a part of the effect that is never seen counts. Words, pictures and people differ on purpose. Judge
the effect: layout, size, type, colour, texture, depth, and when and how things arrive, move and leave.

Do not open key.json. Some sheets do not belong together, on purpose: call those different.

Judge as somebody who watches this channel would, seeing the rebuild once at normal speed, without the original beside it:

- **same**: they would take it for the channel's own.
- **close**: the same effect. The difference shows here, side by side, but would not strike them.
- **different**: something would feel wrong or missing to them. A part of the effect is not there or should not be; it covers, sits
  or looks clearly unlike; it comes, moves or goes at a clearly other moment; the blur, glow or glitch that makes the effect is gone.
  It is then rebuilt, so do not spend it on a trifle, and do not spare it to be kind.

Fill in every line. One sentence of your own, naming the largest difference you see on that sheet:

- 00: same | what you compared, with a time
- 00: close | the difference that is left, with a time
- 00: different | what is wrong, with a time

A sheet with a `measured` line under it has a number outside its limit. When the sheet shows why that number does not matter,
add `| accept <name>: why` to your answer, once for each name. When it does matter, the answer is `different`.
"""

DRAWN_BRIEF = """# Compare each drawing of ours with the channel's

You did not draw these. Somebody will make films with them that should feel like the channel, so find what does not.
Open every sheet in this folder. The three double rows show the first moments, the whole moment, and the last moments; in
each, the ORIGINAL is above and OURS below. "clip over" means that this side has ended: no fault by itself.

**The people, the places, the joke and the words differ on purpose**: ours are our own. A figure, a sign or a joke that is clearly the
channel's own one is a fault (answer different: "copied"). Judge the manner:

- the line: how thick, how alive, how much hatching, the same on people and things
- the colours: how many, how strong, who stands out, the light and the paper
- how full the picture is: things in front and behind, on the walls, on the tables
- the acting: does the body lean, do hands and eyes do something, or does it only stand there
- the timing: how fast things come, how long they stay, how much happens at the same time

Do not open key.json. Some sheets do not belong together, on purpose: call those different.

- **same**: in one film with the original nobody would ask who drew it.
- **close**: the same manner, a little plainer or stiffer. It shows here, side by side.
- **different**: another manner: clip art, empty, stiff, wrong line or colours, a broken body, nothing that happens. It is drawn again.

Fill in every line. One sentence of your own, naming the largest difference you see on that sheet:

- 00: same | what you compared, with a time
- 00: close | the difference that is left, with a time
- 00: different | what is wrong, with a time

A `measured` line under a sheet is a number outside its limit. Other content makes other numbers: when the sheet shows that this is
all, add `| accept <name>: other content` to your answer, once for each name.
"""


def to_accept(proof):
    """[(name, detail)] a reviewer has to accept in words: the bars that are OFF, a move no number could time, and a score
    taken on the whole picture"""
    whole = [("whole picture", f"scored on the whole picture, not on the effect, because: {proof['full_frame']}")] if proof.get("full_frame") else []
    eye = [] if proof.get("timed", True) else [("not timed", "no move stands out from the footage in the box, so no number says when it moves")]
    return [(x["what"], x["detail"]) for x in proof["off"]] + eye + whole


def hints(proof):
    """what prove.py measured: it helps the reviewer to look at the right place, nobody has to accept it"""
    return list(proof.get("hints") or [])


def rounds(style):
    return sorted((Path(style) / "review").glob("round-*"), key=lambda p: int(p.name.split("-")[1]))


def answers(folder):
    """{number: (verdict, note, {bar: why})} of the lines that are filled in"""
    out = {}
    text = (folder / "ANSWERS.md").read_text(encoding="utf-8").split("## Answers", 1)[-1] if (folder / "ANSWERS.md").exists() else ""
    for n, rest in re.findall(r"(?m)^\s*[-*]\s*(\d+)\s*:\s*(.*)$", text):
        parts = [x.strip() for x in rest.split("|")]
        if not re.fullmatch(r"same|close|different", parts[0], re.I):
            continue
        bars, note = {}, ""
        for x in parts[1:]:
            m = re.match(r"accept\s+([^:]+):\s*(.+)", x, re.I)
            if m:
                bars[m.group(1).strip().lower()] = m.group(2)
            elif x:
                note = note or x
        out[int(n)] = (parts[0].lower(), note, bars)
    return out


def read_round(folder):
    """(verdicts {device id: {...}}, problems) of one round; verdicts are empty while it is unfinished or refused. A refused
    round (the last problem starts with REFUSED) stays refused: another reviewer gets another one"""
    key, got, bad = prove.load(folder / "key.json") or [], answers(folder), []
    left = [k["n"] for k in key if k["n"] not in got]
    if left:
        return {}, [f"{folder}/ANSWERS.md: {len(left)} of {len(key)} sheets without an answer ({', '.join(f'{n:02d}' for n in left[:12])})"]
    fooled = [k["n"] for k in key if k.get("decoy") and got[k["n"]][0] != "different"]
    if fooled:
        return {}, [f"REFUSED {folder}: sheet {', '.join(f'{n:02d}' for n in fooled)} pairs two different effects and was passed. This round does not count. "
                    "Run run.py review again and give the new round to another reviewer"]
    notes = {}
    for k in key:
        verdict, note, _ = got[k["n"]]
        if len(note.split()) < 5:
            bad.append(f"{folder}/ANSWERS.md {k['n']:02d}: say in a sentence what was seen on this sheet")
        notes.setdefault(re.sub(r"[\d\W_]+", " ", note.lower()).strip(), []).append(k["n"])
    bad += [f"{folder}/ANSWERS.md: {', '.join(f'{n:02d}' for n in ns)} have the same sentence. Look at each sheet and write what is on it"
            for ns in notes.values() if len(ns) > 1]
    if bad:
        return {}, bad
    return {k["id"]: dict(k, verdict=got[k["n"]][0], note=got[k["n"]][1], accepted=got[k["n"]][2], round=folder.name)
            for k in key if not k.get("decoy")}, []


def verdicts(style):
    """the last verdict on each device (with how many builds of it were sent back), and [(folder, what stops this round
    from counting)] while nothing newer replaced it"""
    out, problems, later, back = {}, [], set(), {}
    for folder in reversed(rounds(style)):
        got, bad = read_round(folder)
        ids = {k["id"] for k in prove.load(folder / "key.json") or [] if not k.get("decoy")}
        if bad and ids - later:
            problems += [(folder, b) for b in bad]
        for i, v in got.items():
            out.setdefault(i, v)
            if v["verdict"] == "different":
                back.setdefault(i, set()).add(v["print"])
        later |= ids
    for i, v in out.items():
        v["sent_back"] = len(back.get(i, ()))
    return out, problems


def standing(style, devices):
    """({id: what is still missing}, {id: verdict}, {bar: [ids it is excused on]}, what stops the newest round) now"""
    seen, problems = verdicts(style)
    missing, good, excused = {}, {}, {}
    for d in devices:
        i, proof = d["id"], prove.current(style, d)
        if not proof:
            continue                                     # not proven yet: the proof step says so
        v = seen.get(i)
        if not v or v["print"] != proof["print"]:
            missing[i] = "filmed again after its verdict: it needs a new one" if v else "no verdict on this build"
        elif v["verdict"] == "different" and v["sent_back"] >= TRIES:
            good[i] = v
        elif v["verdict"] == "different":
            missing[i] = f"the reviewer calls it different: {v['note'][:160]}"
        else:
            off = to_accept(proof)
            no = [w for w, _ in off if w.lower() not in v["accepted"]]
            if no:
                missing[i] = f"{', '.join(no)} is outside its limit and the reviewer did not accept it: fix it"
                continue
            good[i] = v
            for w, _ in off:
                excused.setdefault(w, []).append(i)
    return missing, good, excused, problems


def frames_at(path, start, dur, times):
    """the pictures at these times, from one read of the stretch (a jump into a long video for each one takes minutes). None: this side is over at that time (two pictures of
    rounding are allowed)"""
    from fractions import Fraction
    from match_diff import decode
    ims = list(decode(path, start, dur, Fraction(30), 960, 540))
    return [ims[min(len(ims) - 1, round(t * 30))] if ims and round(t * 30) <= len(ims) + 1 else None for t in times]


def over():
    """the cell of a side that has ended: a held last picture was read as a freeze"""
    import cv2
    import numpy as np
    im = np.full((180, 320, 3), 62, np.uint8)
    cv2.putText(im, "clip over", (98, 97), cv2.FONT_HERSHEY_SIMPLEX, .8, (70, 170, 255), 2, cv2.LINE_AA)
    return im


def sheet(style, reap, orig, ours, path, n):
    """the original's moment above, a clip of ours below: first moments, the whole, last moments"""
    import cv2
    import numpy as np
    f, a, b = prove.source(style, reap, orig)
    clip = Path(style) / "proof" / ours["id"] / "ours" / "clip.mp4"
    dur, near = b - a, min(0.6, (b - a) / 2)
    end = dur - 1 / 30
    blocks = [("first moments", np.linspace(0, near, 7), True), ("the whole effect", np.linspace(0, end, 7), False),
              ("last moments", np.linspace(max(0, end - near), end, 7), True)]
    every = np.concatenate([times for _, times, _ in blocks])
    shots = [frames_at(src, start, dur, every) for src, start in ((f, a), (clip, 0.0))]
    x, y, w, h = orig.get("box") or [0, 0, 1, 1]
    side = min(1.0, max(w, h) * 1.3)                      # the box with room round it, in the frame's own shape
    x0, y0 = min(max(0, x + w / 2 - side / 2), 1 - side), min(max(0, y + h / 2 - side / 2), 1 - side)
    crop = [int(v) for v in (x0 * 960, y0 * 540, (x0 + side) * 960, (y0 + side) * 540)]
    rows = [np.full((30, 7 * 320, 3), 20, np.uint8)]
    cv2.putText(rows[0], f"sheet {n:02d}   ORIGINAL above, REBUILD below", (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    for b_, (name, times, close) in enumerate(blocks):
        head = np.full((22, 7 * 320, 3), 50, np.uint8)
        for i, t in enumerate(times):
            cv2.putText(head, (f"{name}  " if i == 0 else "") + f"{t:.2f}s", (i * 320 + 6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (235, 235, 235), 1, cv2.LINE_AA)
        rows.append(head)
        for side_ in shots:
            row = []
            for im in side_[b_ * 7:b_ * 7 + 7]:
                im = over() if im is None else cv2.resize(im[crop[1]:crop[3], crop[0]:crop[2]] if close else im, (320, 180), interpolation=cv2.INTER_AREA)
                cv2.rectangle(im, (0, 0), (319, 179), (50, 50, 50), 1)
                row.append(im)
            rows.append(np.hstack(row))
    cv2.imwrite(str(path), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])


def unlike(d, looks):
    """the device whose original looks least like this one's (a planted pair must be plain to anyone who looks)"""
    import numpy as np
    return max((float(np.abs(look - looks[d["id"]]).mean()), i) for i, look in looks.items() if i != d["id"])[1]


def first_look(style, reap, d):
    """the settled picture of an original, very small"""
    import cv2
    import numpy as np
    f, a, b = prove.source(style, reap, d)
    cap = cv2.VideoCapture(str(f))
    cap.set(cv2.CAP_PROP_POS_MSEC, (a + (b - a) * .6) * 1000)
    ok, im = cap.read()
    cap.release()
    return cv2.resize(im, (32, 18)).astype(float) if ok else np.zeros((18, 32, 3))


def new_rounds(style, reap, devices, only=()):
    """sheets and ANSWERS.md for every proven device without a good verdict (or for `only` these ids), PART devices to a round (one reviewer
    each), batch after batch while others are still being built: what lies in a round that nobody has answered yet is not asked for again.
    -> ([(folder, sheets)], [what was left out and why]) or a reason why not"""
    style, reap, only = Path(style), Path(reap), {i.upper() for i in only}
    strange = sorted(only - {d["id"].upper() for d in devices})
    if strange:
        return f"no such effect: {', '.join(strange)}"
    proofs = {d["id"]: prove.current(style, d) for d in devices}                  # read once: a builder may film one of them again meanwhile
    unproven = [i for i, p in proofs.items() if not p]
    blind = [d["id"] for d in devices if d["id"] not in unproven and (not only or d["id"].upper() in only) and not prove.source(style, reap, d)]
    if blind:
        return f"no reference to lay beside {', '.join(blind)}: `reference` in style/parts/<ID>.json names its clip (channel moments cuts it)"
    missing, _, _, _ = standing(style, devices)
    seen, problems = verdicts(style)
    asked, notes = {}, []                                                        # {id: (round, the build it was asked on)} of the open rounds
    for folder in {f for f, b in problems if not b.startswith("REFUSED")}:
        asked.update({k["id"]: (folder.name, k["print"]) for k in prove.load(folder / "key.json") or [] if not k.get("decoy")})
    todo = []
    for d in devices:
        i, v = d["id"], seen.get(d["id"])
        if i not in missing or not proofs[i] or only and i.upper() not in only:
            continue
        if i in asked and asked[i][1] == proofs[i]["print"]:
            notes.append(f"{i} is on a sheet of {asked[i][0]} that has no answer yet")
        elif v and v["print"] == proofs[i]["print"]:
            notes.append(f"{i} was sent back and has not changed since: {missing[i]}")
        else:
            todo.append(d)
    if not todo:
        return "nothing to review" + (": " + "; ".join(notes) if notes else f": prove these first: {', '.join(unproven[:12])}" if unproven else ": every device has its verdict")
    proven = [d for d in devices if proofs[d["id"]]]
    random.shuffle(todo)
    parts = -(-len(todo) // PART)
    return [one_round(style, reap, todo[n::parts], proven, proofs) for n in range(parts)], notes


def one_round(style, reap, todo, proven, proofs=None):
    proofs = proofs or {d["id"]: prove.current(style, d) for d in proven}
    from concurrent.futures import ThreadPoolExecutor
    pairs = [(d, d, False) for d in todo]
    if len(proven) > 1:
        from_these = random.sample(proven, min(len(proven), 16))              # enough to find one that is plainly another effect
        with ThreadPoolExecutor(4) as ex:
            seen = dict(zip([x["id"] for x in from_these], ex.map(lambda x: first_look(style, reap, x), from_these)))
        for d in random.sample(from_these, min(len(from_these), max(1, round(len(todo) / 10)))):
            other = unlike(d, seen)
            pairs.append((d, next(x for x in proven if x["id"] == other), True))
    random.shuffle(pairs)
    n = max([int(p.name.split("-")[1]) for p in rounds(style)] or [0]) + 1
    while True:                                                                  # two batches may be asked for in the same second
        folder = style / "review" / f"round-{n}"
        try:
            folder.mkdir(parents=True)
            break
        except FileExistsError:
            n += 1
    key, lines = [], []
    for n, (d, ours, decoy) in enumerate(pairs, 1):
        proof = proofs[d["id"]]
        key.append({"n": n, "id": d["id"], "print": proof["print"], "decoy": decoy})
        lines.append(f"- {n:02d}: ")
        lines += [f"    measured {w}: {why[:200]}" for w, why in to_accept(proofs[ours["id"]])]
        lines += [f"    look here: {x[:200]}" for x in ([] if decoy else hints(proof))]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda p: sheet(style, reap, p[1][0], p[1][1], folder / f"{p[0]:02d}.jpg", p[0]), enumerate(pairs, 1)))
    (folder / "key.json").write_text(json.dumps(key), encoding="utf-8")
    (folder / "ANSWERS.md").write_text((DRAWN_BRIEF if drawn_mode.of(style) == "drawn" else BRIEF) + "\n## Answers\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return folder, len(pairs)
