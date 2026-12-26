"""sfx_vary.py - no film with three whooshes that come back seventy times. Rule R31. Run it on the cue list, before mix_audio.py.

    sfx_vary.py audio/cues.json --out audio/sfx --sources build/audio-sources.json     gives every plain "whoosh", "hit", "paper" and "pen" cue its own recording, copied to --out
    sfx_vary.py audio/cues.json --check                                                only counts what is heard how often

Write the cue with the plain name of the event. The recording comes from assets/sfx (real ones, CC0, with their pages in index.json): long and low for a big slow move, short
and bright for a small fast one, its loudest point on the middle of the move, a deep hit for a loud one. The last 8 whooshes, 5 hits, 2 papers and 2 pen strokes never come again. A cue
that names a file of the channel's own pack is left alone. The check fails when a whoosh is heard twice within 8, or when a family of 10 cues or more (hit_01 and hit_02
are one family) has fewer than one recording for every five cues, up to 8. Where the library itself has fewer of a family, all of them in turn are enough, and it says so
once ("note"): then use some strokes less, or bring your own recordings. Small sounds of one object (key, click, tick, switch) may repeat.
Every cue named after something that breaks (glass, crack, shatter, smash, glitch) is listed as `look`, with its time: does the eye see it break there?"""
import argparse, collections, json, math, os, re, shutil, sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "assets" / "sfx"
PLAIN = dict(whoosh="whoosh", swish="whoosh", swoosh="whoosh", hit="hit", impact="hit", thud="hit", paper="paper", page="paper", pen="pen", marker="pen", strike="pen"); GAP = dict(whoosh=8, hit=5, paper=2, pen=2)
SAME_OK = ("key", "click", "tick", "switch", "type", "pop", "enter")
load = lambda: json.loads((LIB / "index.json").read_text(encoding="utf-8"))


def pick(fam, move, size, used, lib):
    """move = seconds, size = 0 (a small thing) .. 1 (the whole picture)"""
    A = [w for w in lib if w["family"] == fam]; C = [w for w in A if w["file"] not in used[-min(GAP[fam], len(A) - 1):]] if len(A) > 1 else A; far = lambda a, b: abs(math.log(max(a, 1e-3) / b))
    if fam == "whoosh":
        rise = min(1.4, max(.06, move * .55)); bright = 3000 * (1 - size) + 500 * size
        cost = lambda w: far(max(.05, w["rise"]), rise) + .8 * far(w["bright"], bright) + .15 * used.count(w["file"]) + 9 * (w["rise"] > 2.2)
    else:
        cost = lambda w: .5 * far(w["bright"], 1300 * (1 - size) + 230 * size) + .4 * used.count(w["file"])
    w = min(C, key=cost); used.append(w["file"]); return w


BREAKS = re.compile(r"glass|crack|shatter|smash|glitch|(?<![a-z])break", re.I)


def breaks(cues):
    """a sound says what the eye sees: the cues to look at, never a block"""
    return [f"{c[0]} at {c[1]:.1f} s: does something break in the picture there? If not, take the sound of what the eye sees" for c in sorted(cues, key=lambda c: c[1]) if BREAKS.search(c[0])]


NOTES = []


def check(cues):
    NOTES.clear(); out, air, fam = [], [], collections.defaultdict(list); lib = {Path(w["file"]).stem: w["family"] for w in load()}
    for c in sorted(cues, key=lambda c: c[1]):
        k = lib.get(c[0]) or re.sub(r"[-_ ]*\d+$", "", c[0]); k = PLAIN.get(k.lower(), "whoosh" if re.search("whoosh|swish|swoosh", k.lower()) else k); fam[k].append(c[0])
        if k == "whoosh":
            if c[0] in air[-8:]:
                out.append(f"{c[0]} at {c[1]:.1f} s was heard less than 8 whooshes ago")
            air.append(c[0])
    has = collections.Counter(lib.values())
    for k, v in fam.items():
        need = min(8, -(-len(v) // 5)); own = all(x in lib or x.lower() in PLAIN for x in v)      # what the library cannot give is no fault of the cue list
        if len(v) >= 10 and own and has[k] and need > has[k]:
            NOTES.append(f"{k}: {len(v)} cues, and the library has {has[k]} recordings of it ({need} would be better): all of them in turn, or fewer cues"); need = has[k]
        if len(v) >= 10 and len(set(v)) < need and not k.lower().startswith(SAME_OK):
            out.append(f"{k}: {len(v)} times with {len(set(v))} recording(s), it needs {need}")
    return out, {k: (len(v), len(set(v))) for k, v in fam.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cues"); ap.add_argument("--out", default="audio/sfx"); ap.add_argument("--sources"); ap.add_argument("--check", action="store_true")
    ap.add_argument("--move", type=float, default=.55, help="seconds of a move whose cue has no length"); a = ap.parse_args()
    p = Path(a.cues); text = p.read_text(encoding="utf-8"); cues = [(list(c) + [None, None])[:4] for c in json.loads(text)]
    if not a.check:
        lib, used, took = load(), collections.defaultdict(list), {}; d = Path(a.out); d.mkdir(parents=True, exist_ok=True)
        for c in sorted(cues, key=lambda c: c[1]):
            fam = PLAIN.get(c[0].lower())
            if fam and not any((d / f"{c[0]}{e}").exists() for e in (".wav", ".mp3")):
                v = .4 if c[3] is None else float(c[3]); move = float(c[2] or a.move); w = pick(fam, move, min(1, max(0, (v - .2) / .4)), used[fam], lib)
                c[0], c[2] = Path(w["file"]).stem, None; took[w["file"]] = w; c[1] = round(max(0, float(c[1]) + (move / 2 if fam == "whoosh" else 0) - w["peak_at"]), 3)   # its loudest point falls on the move
        for f in took:
            shutil.copy2(LIB / f, d / f)
        if took:
            p.with_suffix(".plain.json").write_text(text, encoding="utf-8"); p.write_text(json.dumps(cues), encoding="utf-8")
        if a.sources and took:
            s = Path(a.sources); S = json.loads(s.read_text(encoding="utf-8")) if s.exists() else []; have = {Path(x["file"]).name for x in S}
            S += [dict(file=Path(os.path.relpath(d / f, s.parent)).as_posix(), role="sfx", origin="library", source=w["source"], credit=w["credit"], license=w["license"]) for f, w in took.items() if f not in have]
            s.write_text(json.dumps(S, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{sum(map(len, used.values()))} cues got {len(took)} different recordings -> {d}")
    bad, n = check(cues); print(", ".join(f"{k} {x} times / {y} recordings" for k, (x, y) in sorted(n.items(), key=lambda v: -v[1][0])))
    for b in NOTES:
        print("note  " + b)
    for b in breaks(cues):
        print("look  " + b)
    print("\n".join("BLOCK " + b for b in bad[:12]) or "OK: varied"); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
