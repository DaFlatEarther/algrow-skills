#!/usr/bin/env python3
"""
build_timeline.py - the voice-over's word timings + plan.json -> one timed shot list (steps/2-plan.md).

Every shot is placed on the words it illustrates, so the picture changes with the phrase (gate row 16) and the voice
chunks are stitched at the SAME offsets the mixer uses (no drift between the cuts and the voice).

    python build_timeline.py PLAN.json --words WORDS.json --out build/timeline.json
    python build_timeline.py PLAN.json --chunks CHUNKS.json --out build/timeline.json [--fps 30]
                             [--lead 0.06] [--linger 1.0] [--cut-after 0.5] [--card-after 0.25]
                             [--tail auto] [--fade 3.5] [--black 1.0] [--min-shot 0.4]
    python build_timeline.py --say WORDS.json        the transcript as sentences with their seconds. Print it before the plan: anchors take ITS spelling; a word it heard wrong
                                                     is put right from the script of the film (RUN.json), and what the voice left out is named

Words (any of): analyze.py's transcript.json ({"segments": [{"words": [{"w", "s", "e"}]}]}), a words file
({"words": [{"w", "start", "end"}]}) or a plain list of those.

Chunks (a voice-over delivered as one file per chapter or line, the usual TTS case):
  {"head": 0.35,                 silence before the first chunk (s)
   "gap": 2.6,                   silence before every later chunk (a chapter card plays there); per chunk "gap_before"
   "chunks": [{"audio": "vo/ch0.mp3", "words": "vo/ch0.words.json"}, ...]}      (paths relative to CHUNKS.json)
  Each chunk's offset = the previous offset + the previous chunk's DECODED length + the gap. The offsets go to
  voice_layout.json, which `mix_audio.py voice` reads: the voice is placed at exactly the times the cuts were planned on.

Plan (plan.json of steps/2-plan.md; a list or {"shots": [...]}), per shot, in film order:
  "id"         unique id
  "anchor"     the first words of the shot's line, matched IN ORDER in the transcript (default: the first 5 words of
               "line"); with chunks, "chapter": k limits the search to chunk k
  "start"      instead of an anchor: a fixed film time (kept as is)
  a shot with no anchor, no line and no start (a chapter card, a title) fills the pause before the next anchored shot:
  it starts "card_after" s after the previous line's last word
  every other field (type, overlay, items, move, device, look, transition_in, same_topic_next, ...) is passed through
  to the timeline for hf_build.py / render_edl.py.

Timing rules:
  - a shot starts `lead` s before its first word (the first shot at 0) and ends where the next one starts;
  - line / line_end: the words over the shot and the end of its last word;
  - cut on the phrase: when the next anchored shot would start more than `linger` s after this shot's phrase ends
    (a pause), the cut moves to line_end + `cut_after` (unless "same_topic_next": true) - the picture never lingers
    on an idea that is over (qa_gate: linger);
  - the last shot runs `tail` s past the last word: by default fade + black + 1.6 s: the picture holds, then fades to
    true black and hold about 1 s of black (finish_film.py / mix_audio.py use the same --fade / --black);
  - shots shorter than `min_shot` are reported (a text-free shot under 0.4 s reads as a stray frame);
  - a shot with something to read or a joke to get (text, label, note, arrow, price) needs 1.5 s, or the time the channel gives such pictures (min_s of the
    kit's device, `- pictures with words: 1.2 s` in DNA.md). Shorter: a STOP line that says on which words to begin it (lib/real_pictures.py). The timeline is
    written all the same, `shotbook.py plan` refuses it. `"montage": true` or `"designed": "why, in three words"` in the plan: short on purpose.

Writes OUT (timeline.json: total, fps, chapters, words file, voice layout, shots with start / end / dur / line /
line_end), words.json (film-time words) and, with --chunks, voice_layout.json, next to OUT. Exit 1 when an anchor is
not found (the list is printed, with what the transcript says there). It also prints `look` lines, which never stop: a last card that has nothing to
do with the last line of the voice (the last card says what the line says, or shows a picture alone), and one kind of picture that comes too often. Light: no video is decoded; the chunks are decoded once to measure their length.
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("build_timeline.py")
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

SR = 48000


def norm(t):
    """a word for matching: lower case, accents and punctuation removed, curly apostrophes straightened"""
    t = unicodedata.normalize("NFKD", str(t).replace("’", "'").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", t)


def load_words(path):
    """-> [{"w", "start", "end"}] from a transcript.json, a words file or a list"""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(d, dict) and isinstance(d.get("words"), list):
        items = d["words"]
    elif isinstance(d, dict) and isinstance(d.get("segments"), list):
        items = [w for s in d["segments"] for w in (s.get("words") or [])]
    elif isinstance(d, list):
        items = d
    else:
        raise SystemExit(f"{path}: no words found (expected 'words', 'segments' or a list)")
    out = []
    for w in items:
        txt = w.get("w", w.get("word", w.get("text")))
        s, e = w.get("start", w.get("s")), w.get("end", w.get("e"))
        if txt is None or s is None:
            continue
        out.append({"w": str(txt).strip(), "start": float(s), "end": float(e if e is not None else s)})
    return out


def sentences(words, longest=22):
    """[(start, end, text)]: a new line after . ? ! or a pause of 0.7 s, a long sentence also at a comma"""
    out, run = [], []
    for k, w in enumerate(words):
        run.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        stop = nxt is None or re.search(r"[.?!][\"')]?$", w["w"]) and not re.fullmatch(r"(?:[A-Z]|Mr|Mrs|Ms|Dr|St|vs|No)\.", w["w"]) or nxt["start"] - w["end"] > .7
        if stop or len(run) >= longest and w["w"].endswith((",", ";", ":")):
            out.append((run[0]["start"], w["end"], " ".join(x["w"] for x in run)))
            run = []
    return out


FILLER = set("""a an the of to in on at it its is was were be been and or but so by for with as that this these those there then than he she they them his her their you your we our i had has have did do does not no
    from into over out up down what how who which one two three four several clip clips real another shot then while first last new old video videos film films photo page article headline says sentence marked text name typed small left right slow tag app apps screen""".split())


def content(t):
    return {re.sub(r"(ies|es|s)$", "", x) if len(x) > 4 else x for x in re.findall(r"[a-z0-9$]+", str(t).lower()) if x not in FILLER and len(x) > 1}


def look_lines(shots, words, topic=""):
    """what a plan can already be told; nothing here stops"""
    out, last = [], next((s for s in reversed(shots) if s.get("text") or s.get("line")), None)
    say = sentences(words)
    if last and say:
        if last.get("text") and not content(last["text"]) & content(say[-1][2]):
            out.append(f"the voice ends on '{say[-1][2][:90]}', the last card ({last['id']}) says '{str(last['text'])[:60]}': two subjects. The card says what the line says, or the picture stands alone")
    foot, know = [s for s in shots if s.get("type") in ("footage", "broll")], content(topic)
    count = {}
    for s in foot:
        for w in content(s.get("subject", "")) - know:
            count.setdefault(w, []).append(s["id"])
    for w, ids in sorted(count.items(), key=lambda x: -len(x[1]))[:1]:
        if len(ids) >= 5 and len(ids) > .12 * len(foot):
            out.append(f"'{w}' is in {len(ids)} of {len(foot)} footage scenes ({' '.join(ids[:14])}): a viewer sees the same picture again. Give half of them another one: a person, a place, a crowd, the thing itself")
    return out


def audio_len(path):
    """decoded length of an audio file in seconds (the length the mixer will place, encoder padding included)"""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise SystemExit(f"cannot decode {path}: {p.stderr.decode(errors='replace')[-300:]}")
    return len(p.stdout) / 2 / SR


def load_chunks(path):
    """-> (words with "ch", layout {"sr", "chunks": [{"audio", "offset", "dur"}]}, chapters [{start, end}])"""
    cj = json.loads(Path(path).read_text(encoding="utf-8"))
    base = Path(path).resolve().parent
    t = float(cj.get("head", 0.35))
    gap = float(cj.get("gap", 2.6))
    words, layout, chapters = [], [], []
    for k, c in enumerate(cj["chunks"]):
        if k > 0:
            t += float(c.get("gap_before", gap))
        audio = (base / c["audio"]).resolve()
        dur = audio_len(audio)
        ws = load_words(base / c["words"]) if c.get("words") else []
        for w in ws:
            words.append({"w": w["w"], "ch": k, "start": round(w["start"] + t, 3), "end": round(w["end"] + t, 3)})
        layout.append({"audio": str(audio), "offset": round(t, 4), "dur": round(dur, 4)})
        chapters.append({"start": round(t, 3), "end": round(t + dur, 3)})
        t += dur
    return words, {"sr": SR, "chunks": layout}, chapters


def find_anchor(words, anchor, pos, ch=None):
    toks = [norm(x) for x in str(anchor).split() if norm(x)]
    if not toks:
        return None
    said = [i for i in range(pos, len(words)) if norm(words[i]["w"]) and (ch is None or words[i].get("ch") == ch)]      # "20 % off": the sign alone is no word
    for n in (len(toks), min(3, len(toks))):              # the whole anchor, then its first 3 words
        tk = toks[:n]
        for k in range(len(said) - n + 1):
            if all(tk[j] in (norm(words[said[k + j]]["w"]), norm(words[said[k + j]].get("heard", ""))) for j in range(n)):
                return said[k]
    return None


def nearest(words, anchor, pos):
    """' the transcript says ...': the words after `pos` that look most like the anchor"""
    import difflib
    want = [norm(x) for x in str(anchor).split() if norm(x)]
    n, best = max(1, len(want)), (0.0, None)
    for i in range(pos, min(len(words), pos + 400)):
        r = difflib.SequenceMatcher(None, " ".join(want), " ".join(norm(w["w"]) for w in words[i:i + n])).ratio()
        best = max(best, (r, i), key=lambda x: x[0])
    return f"   the transcript says {' '.join(w['w'] for w in words[best[1]:best[1] + n])!r} at {words[best[1]]['start']:.1f} s" if best[0] > .55 else "   nothing like it comes later: is the order right?"


def build(plan, words, fps=30.0, lead=0.06, linger=1.0, cut_after=0.5, card_after=0.25, tail=None, fade=3.5,
          black=1.0, min_shot=0.4):
    shots_in = plan["shots"] if isinstance(plan, dict) else plan
    if tail is None:
        tail = fade + black + 1.6           # 1.5 s of held picture after the last word (RULES.md R14), then the fade
    total = round((words[-1]["end"] if words else 0.0) + tail, 3)
    fr = lambda x: round(round(x * fps) / fps, 4)
    shots, missing, pos = [], [], 0
    for k, s in enumerate(shots_in):
        s = dict(s)
        s.setdefault("id", f"s{k + 1:03d}")
        ch = s.get("chapter", s.get("ch"))
        ch = int(ch) if isinstance(ch, (int, float)) or (isinstance(ch, str) and ch.isdigit()) else None
        if "start" in s and "anchor" not in s:
            s["_mode"] = "fixed"
            s["start"] = float(s["start"])
        else:
            anchor = s.get("anchor") or (" ".join(str(s.get("line", "")).split()[:5]) or None)
            if anchor:
                i = find_anchor(words, anchor, pos, ch)
                if i is None:
                    missing.append((s["id"], anchor, ch, nearest(words, anchor, pos)))
                    s["_mode"] = "gap"
                else:
                    s["_mode"], s["i0"], pos = "anchor", i, i + 1
            else:
                s["_mode"] = "gap"
        shots.append(s)
    if missing:
        for sid, a, ch, near in missing:
            print(f"ANCHOR NOT FOUND  {sid}: {a!r}" + (f" (chapter {ch})" if ch is not None else "") + near)
        raise SystemExit(f"{len(missing)} anchor(s) not found: fix the plan's anchors (they must match the transcript, in order)")
    # word span of each anchored shot: from its first word to the next anchored shot's first word
    anchored = [s for s in shots if s["_mode"] == "anchor"]
    for a, b in zip(anchored, anchored[1:] + [None]):
        a["i1"] = b["i0"] if b else len(words)
    for idx, s in enumerate(shots):
        if s["_mode"] == "anchor":
            s["start"] = 0.0 if idx == 0 else max(0.0, words[s["i0"]]["start"] - lead)
        elif s["_mode"] == "gap":
            prev = next((shots[j] for j in range(idx - 1, -1, -1) if shots[j]["_mode"] == "anchor"), None)
            nxt = next((shots[j] for j in range(idx + 1, len(shots)) if shots[j]["_mode"] == "anchor"), None)
            if prev is not None:
                s["start"] = words[prev["i1"] - 1]["end"] + card_after
            elif nxt is not None:
                s["start"] = 0.0 if idx == 0 else max(0.0, words[nxt["i0"]]["start"] - 2.0)
            else:
                s["start"] = 0.0
    for idx, s in enumerate(shots):                      # gap shots stacked in one pause share it in order
        if s["_mode"] == "gap" and idx > 0 and shots[idx - 1]["_mode"] == "gap":
            s["start"] = max(s["start"], shots[idx - 1]["start"] + 0.5)
    for s in shots:
        if s["_mode"] == "anchor":
            ws = words[s["i0"]:s["i1"]]
            s.setdefault("line", " ".join(w["w"] for w in ws))
            s["line_end"] = round(ws[-1]["end"], 3)
            s["words_span"] = [s["i0"], s["i1"]]
    # cut on the phrase: a pause after a line never keeps its picture up for more than `linger` s
    moved = []
    for a, b in zip(shots, shots[1:]):
        if a.get("line_end") is None or b["_mode"] != "anchor" or a.get("same_topic_next"):
            continue
        if b["start"] - a["line_end"] > linger:
            nb = a["line_end"] + cut_after
            moved.append((b["id"], round(b["start"] - nb, 2)))
            b["start"] = nb
    for s in shots:
        s["start"] = 0.0 if s is shots[0] else fr(s["start"])
    for a, b in zip(shots, shots[1:]):
        if b["start"] <= a["start"]:
            raise SystemExit(f"shot {b['id']} starts at or before {a['id']} ({b['start']} <= {a['start']}): check the plan order")
    for idx, s in enumerate(shots):
        s["end"] = shots[idx + 1]["start"] if idx + 1 < len(shots) else fr(total)
        s["dur"] = round(s["end"] - s["start"], 4)
        for k in ("_mode", "i0", "i1"):
            s.pop(k, None)
    short = [(s["id"], s["dur"]) for s in shots if s["dur"] < min_shot and not s.get("montage")]
    return shots, fr(total), moved, short


def too_short(shots, words, plan):
    """what is gone before it is read, by the kit of this film when there is one"""
    import origin_check
    import real_pictures
    pack = origin_check.find_pack(Path(plan).resolve().parent.parent)
    st, dev, dna = pack.parent if pack else None, {}, ""
    if st and (st / "style.json").exists():
        dev = {d["id"]: d for d in json.loads((st / "style.json").read_text(encoding="utf-8")).get("devices") or []}
    if st and (st / "DNA.md").exists():
        dna = (st / "DNA.md").read_text(encoding="utf-8", errors="replace")
    return real_pictures.too_short(shots, dev, dna, [dict(word=w["w"], start=w["start"]) for w in words])


def script_of(near):
    """the script of the film that `near` belongs to (RUN.json: content), or None"""
    for d in Path(near).resolve().parents:
        if (d / "RUN.json").is_file():
            try:
                c = json.loads((d / "RUN.json").read_text(encoding="utf-8")).get("content")
            except ValueError:
                return None
            f = d / str(c or "")
            return f if c and f.is_file() and f.suffix.lower() in (".txt", ".md") else None
    return None


def as_written(words, script):
    """the words of the transcript with the script's spelling where it heard them wrong ("Nook" for "Milk"): a scene that hangs on such a word would come too late. What it heard stays in "heard".
    Numbers keep the transcript's form -> what to tell"""
    import difflib
    text = re.sub(r"(?m)^\s*#.*$|<!--.*?-->|\[[^\]]*\]|\*+", " ", Path(script).read_text(encoding="utf-8-sig"))
    S = [w for w in text.split() if norm(w)]
    num = re.compile(r"[\d$€£%]"); tell = []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, [norm(w["w"]) for w in words], [norm(w) for w in S], autojunk=False).get_opcodes():
        if op == "replace" and a1 - a0 == b1 - b0 <= 3 and not any(num.search(w["w"]) for w in words[a0:a1]):
            for w, s in zip(words[a0:a1], S[b0:b1]):
                tell.append(f"heard {w['w']!r} at {w['start']:.1f} s, the script says {s!r}: taken from the script")
                w["heard"], w["w"] = w["w"], s
        elif op == "insert" and b1 - b0 >= 4:
            tell.append(f"NOT SAID, after {words[a0 - 1]['end'] if a0 else 0:.1f} s: {' '.join(S[b0:b1])[:90]!r}. Listen there: the voice left it out, or the transcript did")
    return tell


def main():
    if sys.argv[1:2] == ["--say"]:
        if len(sys.argv) < 3:
            raise SystemExit("--say WORDS.json")
        W = load_words(sys.argv[2]); s = script_of(sys.argv[2])
        for x in as_written(W, s) if s else []:
            print("  look " + x)
        return print("\n".join(f"{a:7.2f}  {t}" for a, _, t in sentences(W)))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--words", help="transcript.json / words.json of the whole voice-over (film times)")
    src.add_argument("--chunks", help="CHUNKS.json: one audio + words file per chapter / line (see the docstring)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--lead", type=float, default=0.06, help="a cut lands this much before its first word (s)")
    ap.add_argument("--linger", type=float, default=1.0, help="max picture time after a phrase ends (s)")
    ap.add_argument("--cut-after", type=float, default=0.5, help="where the cut moves to after a long pause (s past the phrase)")
    ap.add_argument("--card-after", type=float, default=0.25, help="a card in a pause starts this long after the last word")
    ap.add_argument("--tail", type=float, help="s after the last word (default fade + black + 1.6)")
    ap.add_argument("--fade", type=float, default=3.5, help="the ending's fade to black (s); same value for finish_film / mix_audio")
    ap.add_argument("--black", type=float, default=1.0, help="black held after the fade (s)")
    ap.add_argument("--min-shot", type=float, default=0.4)
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    layout, chapters = None, (plan.get("chapters") if isinstance(plan, dict) else None)
    if a.chunks:
        words, layout, chapters = load_chunks(a.chunks)
    else:
        words = load_words(a.words)
    s = script_of(a.plan)
    for x in as_written(words, s) if s else []:
        print("  look " + x)
    if not words:
        raise SystemExit("no words: the timeline is built on the voice-over's word timings")
    shots, total, moved, short = build(plan, words, a.fps, a.lead, a.linger, a.cut_after, a.card_after, a.tail, a.fade,
                                       a.black, a.min_shot)
    wf = out.with_name("words.json")
    wf.write_text(json.dumps({"total": total, "words": words}, indent=0, ensure_ascii=False), encoding="utf-8")
    meta = {"total": total, "fps": a.fps, "fade": a.fade, "black": a.black, "words": wf.name}
    if layout:
        layout["total"] = total
        lf = out.with_name("voice_layout.json")
        lf.write_text(json.dumps(layout, indent=1), encoding="utf-8")
        meta["voice_layout"] = lf.name
    if chapters:
        meta["chapters"] = chapters
    if isinstance(plan, dict):
        for k, v in plan.items():
            if k not in ("shots", "chapters") and k not in meta:
                meta[k] = v
    meta["shots"] = shots
    out.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    durs = sorted(s["dur"] for s in shots)
    med = durs[len(durs) // 2] if durs else 0
    print(f"{len(shots)} shots over {total:.2f} s ({len(shots) / max(total, 1e-6) * 60:.1f} per min, median {med:.2f} s, "
          f"longest {durs[-1] if durs else 0:.2f} s)")
    if moved:
        print(f"cut on the phrase: {len(moved)} cut(s) moved into the pause: " + ", ".join(f"{i} ({d:+.2f} s)" for i, d in moved))
    if short:
        print(f"WARNING {len(short)} shot(s) under the minimum (a stray-frame risk unless they carry text): {short}")
    stop, look = too_short(shots, words, a.plan)
    for x in stop:
        print("  STOP " + x)
    for x in look:
        print("  look " + x)
    for x in look_lines(shots, words, f"{plan.get('topic', '')} {plan.get('title', '')}" if isinstance(plan, dict) else ""):
        print("  look " + x)
    print(f"-> {out}, {wf}" + (f", {out.with_name('voice_layout.json')}" if layout else ""))


if __name__ == "__main__":
    main()
