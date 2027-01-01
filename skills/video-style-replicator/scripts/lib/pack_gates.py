"""pack_gates.py - when is a kit finished? The questions a viewer would ask, answered from files, in seconds, all in one pass.

    list      a video of the channel is here, every effect has its line, the channel is described once (DNA.md), the kit is made
    build     every effect has its page, filled with real pictures and words, and its part (parts/<ID>.json) says when a film uses it
    film      every effect was filmed as it is now, with a strip beside its reference
    faults    nothing a viewer sees as a mistake: text outside its box or the frame, a cropped object, unreadable, an empty first frame, a flash, a
              picture that did not load
    review    a reviewer who did not build it compared every effect with its original (`run.py review`, lib/pack_verdicts.py)
    kit       the joined reel, the map of music and sounds, no material of the channel inside
    recordings    every sound of the reel is a credited recording, never made by code (lib/recorded_audio.py; a silent reel has none to trace)

Everything else the tools measure (scores, OFF, warnings, categories, fidelity, missing sections) is information: `info()` lists it for the report, it
never keeps a kit open. Each check returns rows; the same reason for many effects is one row. Used by run.py."""
import fnmatch
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import channel_feel
import drawn_mode
import finish_rules
import music_answer
import own_effects
import pack_parts as PP
import pack_review
import pack_verdicts

PLACEHOLDER = ("rebuild THAT look here", ">Main text<")
CANNOT = .07                                                     # of the list may be given up, with a reason; more is a kit that was not built


def mt(p):
    try:
        return Path(p).stat().st_mtime
    except OSError:
        return 0.0


def rows(by):
    """{reason: [ids]} -> one row per reason"""
    return [f"{', '.join(v[:30])}{f' and {len(v) - 30} more' if len(v) > 30 else ''}: {k}" for k, v in by.items()]


class Kit:
    """the files of a kit, read once"""

    def __init__(self, style, reap, cache=None, changed=mt, effects="all", wanted=None, done=()):
        """changed(file) -> when its content last changed (run.py remembers it), else the time of the file.
        An update of a finished kit (lib/more_effects.py): `wanted`(effects) -> the ids it must hold, `done` = the finished ones nobody films or reviews again"""
        self.style, self.reap, self.cache, self.changed = Path(style), Path(reap), cache if cache is not None else {}, changed
        self.by_parts = any((self.style / "parts").glob("*.json"))
        self.st = PP.jload(self.style / "style.json") or {}
        if self.by_parts or PP.list_file(self.reap).exists():
            self.effects, self.bad = PP.read_parts(self.style, self.reap)
        else:
            self.effects, self.bad = {d["id"]: dict(d) for d in self.st.get("devices", []) if d.get("id")}, []
        self.parked = set(re.findall(r"(?m)^\s*[-*]\s*([A-Za-z]{1,3}\d{1,3}[a-z]?)\s*:\s*\S", PP.text(self.style / "BACKLOG.md")))
        if not self.by_parts:                                    # an effect somebody parked by hand is an effect to build
            for i in sorted(self.parked - set(self.effects)):
                self.effects[i] = dict(id=i, name=i.lower(), parked=True)
        self.page = {i: PP.page(self.style, d) for i, d in self.effects.items()}
        self.given_up = [i for i, d in self.effects.items() if str(d.get("verdict") or "").lower() == "cannot"]
        self.todo = [i for i in self.effects if i not in self.given_up]
        self.reviews = PP.reviews(self.style)

        PP.remember(self.cache.setdefault("filmed", {}), changed)
        self._filmed = {}
        # the size of the job (start --effects): the most used ones come first, the rarer ones may stay in the backlog
        n = int(effects) if str(effects).isdigit() else len(self.todo)
        first = sorted(self.todo, key=lambda i: str(self.effects[i].get("priority", "")).lower() != "main")
        made = [i for i in first if self.page[i].is_file()]
        self.rare = [i for i in first if i not in made] if len(made) >= n else [i for i in first[n:] if i not in made]
        want = wanted(self.effects) if wanted else []
        if want:                                                 # chosen by name: neither the number nor the order counts
            self.rare = [i for i in self.todo if i not in want]
        self.need = [i for i in self.todo if i not in self.rare]
        self.done = set(done) & set(self.todo)

    def clip(self, i):
        return self.style / "proof" / i / "ours" / "clip.mp4"

    def filmed(self, i):
        if i not in self._filmed:
            self._filmed[i] = PP.filmed(self.style, self.effects[i])
        return self._filmed[i]


def c_list(kit, grows=False):
    """grows: a finished kit gets more effects, its DNA.md is not asked for anything new"""
    miss, S = [], kit.style
    if not kit.effects:
        return [f"no list of effects: one line each in {PP.list_file(kit.reap)}, then `analyze.py pack init`"]
    miss += [f"effects.md {x}" if not x.startswith("parts/") else x for x in kit.bad]
    if not (S / "style.json").exists():
        miss.append("the kit is not made yet: `analyze.py pack init`")
    other, gone = PP.list_changed(S, kit.reap)
    if other or gone:
        miss.append(f"the list was changed after the kit was made ({', '.join([*other, *(f'{i} is gone' for i in gone)][:8])}): `channel moments`, then `analyze.py pack init` again")
    if len(PP.text(S / "DNA.md").split()) < 80:
        miss.append("DNA.md: the channel as a whole on one page (its worlds, pace, type, finish, camera, what it never does)")
    if drawn_mode.of(S) == "drawn":                              # another kind of kit: look, cast, sets, moves, jokes (lib/drawn_mode.py)
        miss += drawn_mode.list_rows(kit)
    elif drawn_mode.proposed(S, kit.reap):
        miss.append(drawn_mode.line(S, kit.reap))
    elif not grows:
        miss += channel_feel.dna_rows(PP.text(S / "DNA.md"), kit.reap)
    return miss


def c_build(kit, waived=False):
    if not kit.effects:
        return ["waits for list: no effect is listed yet"]
    by, A = {}, kit.style / "pack" / "assets"
    lacks = drawn_mode.lacks if drawn_mode.of(kit.style) == "drawn" else PP.lacks
    names = {p.name.lower() for p in A.rglob("*") if p.is_file()} if A.is_dir() else set()
    empty = "not drawn yet (no toon/shots/<name>.js that `drawn.py demo` has filmed)" if drawn_mode.of(kit.style) == "drawn" else "not built yet (no page in pack/compositions)"

    def say(i, why):
        by.setdefault(why, []).append(i)
    for i in kit.need:
        if i in kit.done:
            continue
        d, t = kit.effects[i], PP.text(kit.page[i])
        if not t:
            if not (waived and i in kit.parked):
                say(i, empty)
            continue
        if any(p in t for p in PLACEHOLDER):
            say(i, "still the empty starting page")
        elif pack_review.scaffold(i, t):
            say(i, "grey boxes where real pictures belong")
        if (kit.style / "parts" / f"{i}.json").is_file():
            for k in lacks(d):
                say(i, f"its part lacks {k}")
            for k in PP.entry_errors(d) if d.get("moment") else []:
                if d.get("box") or d.get("full_frame"):          # neither: prove.py finds the element by itself
                    say(i, k)
            # one entry may name several files ("a.png, bird_*.png"); a name without an ending ("-", "(words)") is a source and no file
            each = [f.strip() for x in d.get("assets") or [] if isinstance(x, dict) and x.get("file") for f in str(x["file"]).split(",") if re.search(r"\.\w{2,5}$", f.strip())]
            gone = [f for f in each if not any(fnmatch.fnmatch(n, Path(f).name.lower()) for n in names) and not (kit.style.parent / f).exists()]
            if gone and re.search(r"assets/", t) and not any(Path(g).name in t for g in gone):
                gone = []                                        # the list names a source file, the page uses its finished copy
            if gone:
                say(i, f"a picture of its list is not in pack/assets ({', '.join(gone[:2])})")
        elif not str(d.get("trigger") or "").strip() or "TODO" in str(d.get("trigger")):
            say(i, "no trigger in style.json: which line calls it?")
    for i, why in own_effects.build_rows(kit):
        say(i, why)
    miss = rows(by)
    for i in kit.given_up:
        if len(str(kit.effects[i].get("differs") or "").split()) < 5:
            miss.append(f"{i}: \"cannot\" needs its reason in `differs` (what was tried, 5 words or more)")
    most = max(1, round(CANNOT * len(kit.effects)))
    if len(kit.given_up) > most:
        miss.append(f"{len(kit.given_up)} effects are given up ({', '.join(kit.given_up)}), {most} at most in a list of {len(kit.effects)}: build the others")
    return miss


def built(kit):
    return [i for i in kit.todo if kit.page[i].is_file()]


def fresh(kit):
    """the built effects that still have to prove themselves: all of them, or in an update the new ones"""
    return [i for i in built(kit) if i not in kit.done and (i in kit.need or not kit.done)]


def c_film(kit):
    ids = fresh(kit)
    if not ids:
        return ["waits for build: no effect has its page yet"]
    by = {}
    for i in ids:
        why = kit.filmed(i)
        if why:
            by.setdefault(why, []).append(i)
    return rows(by)


def finish_rows(kit):
    """the table of `stills_check.py pack` -> {id: [(level, check, detail)]}, the time it was made, the ids it could not measure"""
    f = kit.style / "proof" / "FINISH.md"
    out, t = {}, PP.text(f)
    for lv, chk, i, detail in re.findall(r"(?m)^\|\s*([BW])\d+\s*\|\s*[\d:.]+\s*\|\s*([\w-]+)\s*\|\s*([A-Za-z]{1,3}\d{1,3}[a-z]?):\s*(.*?)\s*\|\s*$", t):
        out.setdefault(i, []).append((lv, chk, detail))
    m = re.search(r"NOT MEASURED: (.*)", t)
    return out, mt(f), set(re.findall(r"[A-Za-z]{1,3}\d{1,3}[a-z]?", m.group(1))) if m else set()


def dismissed(kit):
    """`- D10 text-cut, card-margin: why` in proof/DISMISSED.md -> {(id, check)}"""
    out = set()
    for x in PP.text(kit.style / "proof" / "DISMISSED.md").splitlines():
        m = re.match(r"\s*-\s*([A-Za-z]{1,3}\d{1,3}[a-z]?)\s+([\w ,-]+?)\s*:\s*(.+)$", x)
        if m and len(m.group(3).split()) >= 3:
            out |= {(m.group(1), c) for c in re.split(r"[ ,]+", m.group(2)) if c}
    return out


def c_faults(kit):
    ids = [i for i in fresh(kit) if kit.clip(i).exists()]
    if not ids:
        return ["waits for film: no effect is filmed yet"]
    fin, when, blind = finish_rows(kit)
    ok, miss, unseen = dismissed(kit), [], []
    for i in ids:
        m, found = PP.measured(kit.style, i), []
        for u in (PP.jload(kit.clip(i).with_name("clip.json")) or {}).get("did_not_load") or []:
            found.append(("missing", f"did not load: {str(u)[-90:]}", ""))
        if isinstance(m.get("faults"), list) and PP.same_page(kit.page[i], m.get("scene_sha1"), mt(kit.style / "proof" / i / "measured.json")):
            found += [(str(q.get("check")), f"{q.get('what')} (at {q.get('t')} s)", q.get("image") or "") for q in m["faults"] if isinstance(q, dict)]
        elif when and i not in blind and when >= kit.changed(kit.page[i]) - 1:
            found += [(c, d.split(") ", 1)[-1][:150], "") for lv, c, d in fin.get(i, []) if lv == "B" and finish_rules.seen_by_viewer(c, d)]
        else:
            unseen.append(i)
        left = {}
        for c, what, image in found:
            if (i, c) not in ok:
                left.setdefault(c, []).append(what + (f" [{image}]" if image else ""))
        miss += [f"{i} {c}: {v[0]}{f' (and {len(v) - 1} more like it)' if len(v) > 1 else ''}" for c, v in left.items()]
    if unseen:
        miss.append(f"{', '.join(unseen[:30])}: not looked over yet for text outside its box, crops and flashes")
    return miss


def to_review(kit):
    """the effects a round is made of: not those an older kit had already compared in words"""
    rounds, words = pack_verdicts.verdicts(kit.style)[0], PP.in_words(kit.style)
    return [kit.effects[i] for i in built(kit) if not own_effects.is_own(kit.effects[i]) and (i in rounds or words.get(i, ("",))[0] not in ("same", "match", "close"))]


def c_review(kit):
    ids = [i for i in fresh(kit) if not kit.filmed(i)]
    if not ids:
        return ["waits for film: a reviewer compares filmed effects with their originals"]
    mine = [i for i in ids if own_effects.is_own(kit.effects[i])]                # no original to compare with: does it belong, does it do what was asked
    asked = own_effects.review_rows(kit, mine) if mine else []
    devs = [d for d in to_review(kit) if d["id"] in ids]
    missing, good, excused, problems = pack_verdicts.standing(kit.style, devs)
    rounds, words = pack_verdicts.verdicts(kit.style)[0], PP.in_words(kit.style)
    missing = {i: f"the reviewer calls it different: {words[i][1][:160]}" if i in words and i not in rounds else why for i, why in missing.items()}
    waiting = {k["id"] for f, _ in problems for k in PP.jload(Path(f) / "key.json") or []}
    by = {}
    for i, why in missing.items():
        if i not in waiting:
            by.setdefault(why, []).append(i)
    # a number outside its limit on most of the kit is not a row of exceptions: something is measured or matched wrong
    odd = [f"{bar} is outside its limit on {len(q)} of {len(devs)} effects, accepted each time ({', '.join(q[:15])}): the moments, the boxes or the movement are wrong"
           for bar, q in excused.items() if bar != "whole picture" and len(devs) >= 8 and len(q) > pack_verdicts.SAME * len(devs)]
    return [b for _, b in problems] + rows(by) + odd + asked


def c_kit(kit):
    ids, S = [i for i in built(kit) if kit.clip(i).exists()], kit.style
    if not ids:
        return ["waits for film: the reel is joined from the clips"]
    miss, reel = [], max((S / "pack" / "renders").glob("*.mp4"), key=mt, default=None)
    if not reel:
        miss.append("no reel yet: `analyze.py pack reel` joins the clips")
    else:
        marks = PP.jload(S / "reel_marks.json") or {}
        gone = [i for i in ids if i not in marks]
        late = [i for i in ids if i in marks and mt(kit.clip(i)) > mt(reel) + 1]
        if gone or late:
            miss.append(f"the reel is older than {', '.join((gone + late)[:12])}: `analyze.py pack reel` joins it again (nothing is drawn again)")
    sm = PP.jload(S / "sfx_map.json") or {}
    if music_answer.of_kit(S).get("answer") != "no" and not getattr(kit, "no_music", False) and (not sm.get("music_bed") or "TODO" in json.dumps(sm.get("music_bed"))):
        miss.append("sfx_map.json says nothing about the music: `music_bed` {kind, pulse, db_under_voice}")
    if not sm.get("events") and not sm.get("effects") and not sm.get("silent") and not any(d.get("sound") for d in kit.effects.values()):
        miss.append("sfx_map.json names no sound: `events` {what lands on what}, or `silent`: \"why\" when the channel's effects make none")
    for f in (S / "pack").rglob("LOCAL_PREVIEW_ONLY.txt"):
        miss.append(f"{f.parent.name}/ holds clips of the channel itself: they stay out of the kit")
    if drawn_mode.of(S) == "drawn":
        miss += drawn_mode.kit_rows(kit)
    for i in ids:
        m = re.search(r"""(?:src|href|url)\s*[=(:]\s*["']?([^"')\s>]*(?:^|/)(?:windows|preview_clips|reap)/[^"')\s>]*)""", PP.text(kit.page[i]))
        if m or re.search(r"_taken/", PP.text(kit.page[i])):
            miss.append(f"{i}: its page shows the channel's own video ({m.group(1)[:80] if m else 'other/_taken'})")
    return miss


def info(kit, passed=()):
    """what the tools measured and nobody has to act on: a few lines for the report"""
    S, L = kit.style, []
    far = [(i, PP.measured(S, i).get("diffs") or []) for i in kit.todo]
    if any(d for _, d in far):
        L.append("largest measured differences: " + "; ".join(f"{i} {d[0]}" for i, d in far if d)[:600])
    off = [i for i in kit.todo if "OFF" in ((PP.jload(S / "proof" / i / "diff.json") or {}).get("verdicts") or {}).values()]
    if off:
        L.append(f"{len(off)} effects have a score away from the reference (often other words or pictures, the eye decides): {', '.join(off[:20])}")
    fin, _, _ = finish_rows(kit)
    n = Counter(c for i, q in fin.items() for lv, c, d in q if not (lv == "B" and finish_rules.seen_by_viewer(c, d)))
    if n:
        L.append("hints of the finish rules: " + ", ".join(f"{k} {v}" for k, v in n.most_common(8)) + " (proof/FINISH.md)")
    t = PP.text(S / "DNA.md")
    gone = [] if drawn_mode.of(S) == "drawn" else [h for h in ("Era", "Materials", "Worlds", "Pace", "Type", "Finish", "Camera", "Scenes", "Never", "Voice and script") if not re.search(rf"(?mi)^##\s+{h}", t)]
    if gone:
        L.append(f"DNA.md says nothing about: {', '.join(gone)}. A film needs them, the kit does not")
    if not (S / "fingerprint.json").exists():
        L.append("no fingerprint.json: `fingerprint.py measure VIDEO... --out style/fingerprint.json` before the first film")
    if len({(d.get("reference") or {}).get("video") for d in kit.effects.values()} - {None}) == 1:
        L.append("every effect comes from one video: a second one shows which of them the channel repeats")
    reel = max((S / "pack" / "renders").glob("*.mp4"), key=mt, default=None)
    if reel and not pack_review.audio(reel):
        L.append("the reel has no sound")
    return L


def told(kit):
    """the plain numbers for the user: what is in the kit, what the reviewer said, what is not in it"""
    ids = [i for i in built(kit) if kit.clip(i).exists()]
    mine = [i for i in ids if own_effects.is_own(kit.effects[i])]
    ids = [i for i in ids if i not in mine]
    v = {i: kit.reviews[i] for i in ids if i in kit.reviews}
    n = Counter("same" if q[0] == "match" else q[0] for q in v.values())
    out = [i for i in kit.rare if kit.reviews.get(i, ("",))[0] == "different"]
    rare = [i for i in kit.rare if i not in out]
    L = [f"- {len(ids)} effects built" + (f", the most used ones; {len(rare)} rarer found and not built ({', '.join(rare[:12])})" if rare else "") +
         f". The reviewer called {n['same']} the same as the original and {n['close']} close, each with its difference in style/proof/PROOF.md."]
    L += [f"- **{i} still differs**: {q[1]}" for i, q in v.items() if q[0] == "different"]
    L += [f"- **{i} was built and taken out again**, the reviewer called it different: {kit.reviews[i][1]}" for i in out]
    L += [f"- **{i} is not in the kit**: {kit.effects[i].get('differs')}" for i in kit.given_up]
    return L + own_effects.told(kit, mine) + ["- Nobody listened to the reel's sound or watched it play: the reviewer saw still pictures. Ask the user to play it once."]
