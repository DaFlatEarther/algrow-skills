#!/usr/bin/env python3
"""
hear.py - ears for somebody who cannot hear: says what a recording is, whether it fits what happens in the picture, and lays the sounds of a film beside its pictures.

  hear.py choose "a cardboard box is dropped on a table" FILE|FOLDER ... [--top 5]
        ranks recordings for an event, before one of them goes into a film. Say what HAPPENS: a thing, what it does, on what.
  hear.py fits FILE "a cardboard box is dropped on a table"
        yes, unsure or no, with the reasons
  hear.py what FILE ... [--at 12.4 --len 1.5] [--voice VOICE.wav] [--json]
        what it is, and its body: start, movement, ring, colour, room, level. FILE may be a video
  hear.py film VIDEO --cues audio/cues.json [--sounds DIR ...] [--stems DIR] [--out review]
        every cue: what is heard, does it fit its note, does its hit meet the picture, is it covered by the voice, is it like the one before. --out writes HEARD.md and heard.jpg, three pictures
        of every sound with what is heard under them: look at them, only the picture says whether the thing is there. It warns, it never stops anything
  hear.py notes FILE.json ... | "a note" ...
        which notes of a cue list say nothing one could hear. By their words alone, no model
  hear.py install
        fetches the two public models once (CLAP 618 MB, Apache-2.0; AST 346 MB, BSD-3-Clause; no account). Needs the packages torch and transformers. Without them all the rest of a sound is still measured

It listens on the processor, at the level of lib/priority.py. It is right often, not always: lib/ears.py says how often.
"""
import argparse
import glob
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import frontdoor  # noqa: E402
import ears  # noqa: E402

VAGUE = 'careful, the note does not say what is heard{}. Write the thing, what it does and on what: "a cup is put on a table"'
MOVES = dict(hit="one hit", run="a run of hits", steady="one long sound", swell="a swell", silent="silence")


def gather(paths):
    out = []
    for p in paths:
        q = Path(p)
        got = sorted(f for f in q.iterdir() if f.suffix.lower() in ears.AUDIO) if q.is_dir() else [q] if q.is_file() else [Path(f) for f in sorted(glob.glob(p))]
        if not got:
            raise SystemExit(f"no sound there: {p}")
        out += got
    return list(dict.fromkeys(out))


def known(E, sounds, events=()):
    """-> (kinds of each sound, how surely it is each event, the events that say too little); all None without the models, which one line says"""
    try:
        a, g = E.listen(sounds)
        B = [E.body(s) for s in sounds]
        return E.what(a, g, B), E.fits(a, g, B, list(events)) if events else None, E.vague(list(events)) if events else None
    except ears.NoEars as e:
        print(e)
        return None, None, None


def heard(sounds, E):
    """without the silent and the unreadable ones, which are named"""
    out = []
    for s in sounds:
        try:
            if not E.body(s)["silent"]:
                out.append(s)
                continue
            print(f"{s.path}: silent")
        except ValueError as e:
            print(e)
    return out


def what(a, E):
    voice = ears.speech_level(ears.load(a.voice)) if a.voice else None
    S = heard([ears.Sound(p, a.at, a.len) for p in gather(a.files)], E)
    W = known(E, S)[0] if S else None
    for i, s in enumerate(S):
        d = E.body(s)
        if a.json:
            print(json.dumps(dict(file=str(s.path), at=s.at, len=s.length, what=W and W[i], body=d, words=ears.words(d, voice)), ensure_ascii=False))
        else:
            print(f"\n{s.path}" + (f" at {s.at:.2f} s" if s.at else "") + f" ({d['seconds']:.2f} s)" + (f"\n  is:   {ears.say_what(W[i])}" if W else "") + f"\n  body: {'; '.join(ears.words(d, voice))}")


def fits(a, E):
    S = heard([ears.Sound(a.file, a.at, a.len)], E)
    if not S:
        return
    d, why = E.body(S[0]), ears.cannot_be_heard(a.event)
    W, P, dim = known(E, S, [a.event])
    miss = ears.shape_miss(a.event, d)
    if why or dim and dim[0]:
        print(VAGUE.format(f" ({why})" if why else ""))
    move = f"the movement does not match, this is {MOVES[ears.shape(d)]}; " if miss >= .4 else ""
    if P is None:
        print(("no" if miss >= .5 else "unsure") + f": {move}judged by the movement alone")
    else:
        print(f"{ears.answer(P[0, 0])} ({P[0, 0] * 100:.0f} %): {move}sounds like {ears.say_what(W[0])}")
    print("  body: " + "; ".join(ears.words(d)))


def choose(a, E):
    S = heard([ears.Sound(p) for p in gather(a.files)], E)
    if not S:
        return
    B, why = [E.body(s) for s in S], ears.cannot_be_heard(a.event)
    W, P, dim = known(E, S, [a.event])
    if why or dim and dim[0]:
        print(VAGUE.format(f" ({why})" if why else ""))
    if P is None:
        for i in sorted(range(len(S)), key=lambda i: ears.shape_miss(a.event, B[i]))[:a.top]:
            print(f"the movement {'fits' if ears.shape_miss(a.event, B[i]) < .2 else 'does not fit'}: {S[i].path}: {'; '.join(ears.words(B[i])[:4])}")
        return
    n = sum(ears.answer(p) == "yes" for p in P[:, 0])
    if long := sum(d["seconds"] > 12 for d in B):
        print(f"{long} of them are longer than 12 s: their loudest 10 s were judged")
    print(f"{len(S)} sounds for \"{a.event}\": {n} fit" + ("" if n else ". None is good enough: look for another recording, or say the event in other words"))
    for r, i in enumerate((-P[:, 0]).argsort()[:a.top], 1):
        print(f"{r}. {ears.answer(P[i, 0]):6s} {P[i, 0] * 100:3.0f} %  {S[i].path}\n        {ears.say_what(W[i])}; {'; '.join(ears.words(B[i])[:4])}")


def cue_list(path):
    """the cues of a file; an event instead of a second is only good for `notes`"""
    out = []
    for c in json.loads(Path(path).read_text(encoding="utf-8-sig")):
        if isinstance(c, dict):
            c = [c.get("name") or c.get("file") or c.get("sound"), c.get("at", c.get("t")), c.get("len", c.get("seconds")), c.get("gain", 1.), c.get("event") or c.get("note")]
        out.append(list(c))
    return out


def film(a, E):
    cues, here = cue_list(a.cues), Path(a.cues).resolve().parent
    if bad := next((c for c in cues if not isinstance(c[1], (int, float))), None):
        raise SystemExit(f"cue {bad[0]}: {bad[1]!r} is no second of the film. Give the cues of the finished mix")
    dirs = a.sounds or [here / "sfx", here.parent / "audio" / "sfx", here.parent / "sfx", here]
    stems = next((d for d in ([a.stems] if a.stems else [here / "stems", here.parent / "build" / "stems", here]) if (Path(d) / "sfx.wav").is_file()), None)
    r = ears.film(a.video, cues, dirs, stems, a.out, a.most)
    if r["said"]:
        print(r["said"])
    if not a.out:
        print(ears.page(r))
    for q in r["sounds"]:
        if a.out and q["flags"]:
            print(f"  {ears.clock(q['hit'])} {q['name']}: {'; '.join(q['flags'])}. Heard: {q['heard']}" + (f". Note: {q['note']}" if q["note"] else ""))
    print(f"HEARD: {ears.summary(r)}" + (f". Look at {', '.join(str(Path(a.out) / p) for p in r['pages'])}, then read {Path(a.out) / 'HEARD.md'}" if a.out else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


def notes(a, E=None):
    n = 0
    for x in a.what:
        if x.lower().endswith(".json"):
            cues = cue_list(x)
            none, bad = ears.notes(cues)
            print(f"{x}: {len(cues)} cues, {len(none)} without a note, {len(bad)} that say nothing one could hear")
            for name, when, t, why in bad:
                print(f'  {name} at {when}: "{t}": {why}')
            n += len(bad)
        elif why := ears.cannot_be_heard(x):
            print(f'"{x}": {why}')
            n += 1
        else:
            print(f'"{x}": can be heard')
    if n:
        print('Write thing + what it does + on what: "a cup is put on a table"')


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=re.sub(r"%", "%%", __doc__), formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("choose")
    c.add_argument("event")
    c.add_argument("files", nargs="+")
    c.add_argument("--top", type=int, default=5)
    f = sub.add_parser("fits")
    f.add_argument("file")
    f.add_argument("event")
    w = sub.add_parser("what")
    w.add_argument("files", nargs="+")
    w.add_argument("--voice", help="a recording of the voice: the level is then said against it")
    w.add_argument("--json", action="store_true")
    for p in (f, w):
        p.add_argument("--at", type=float)
        p.add_argument("--len", type=float)
    m = sub.add_parser("film")
    m.add_argument("video")
    m.add_argument("--cues", required=True)
    m.add_argument("--sounds", nargs="+", help="folders with the recordings")
    m.add_argument("--stems", help="folder with sfx.wav, voice.wav ... of the mix, when it was kept")
    m.add_argument("--out", help="folder for HEARD.md and heard.jpg")
    m.add_argument("--json")
    m.add_argument("--most", type=float, help="seconds: what is not listened to by then stays open, the same command again goes on there")
    sub.add_parser("notes").add_argument("what", nargs="+")
    sub.add_parser("install")
    a = ap.parse_args()
    if a.cmd == "install":
        return ears.install()
    if a.cmd == "notes":
        return notes(a)
    E, t = ears.Ears(), time.time()
    try:
        dict(choose=choose, fits=fits, what=what, film=film)[a.cmd](a, E)
    finally:
        E.close()
    if time.time() - t > 5:
        print(f"[{time.time() - t:.0f} s]")


if __name__ == "__main__":
    frontdoor.start("hear.py")
    main()
