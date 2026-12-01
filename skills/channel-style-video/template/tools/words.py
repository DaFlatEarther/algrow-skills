#!/usr/bin/env python3
"""Word timings for voice-over takes (or any audio / video) -> <file>.words.json  [{w, s, e, p}]
   "$SV_PY" -I tools/words.py vo/part1.mp3 [vo/part2.mp3 ...]   [--model small.en] [--from 0 --to 240]
If vo/part1.txt (the text that was voiced) exists next to the take, it is compared word by word with what Whisper
heard: SKIPPED / CHANGED words mean the TTS dropped or garbled them -> re-voice that paragraph.
Names Whisper should know: WORDS_PROMPT="Name One, Name Two"."""
import sys, json, os, re, difflib
from faster_whisper import WhisperModel

args = sys.argv[1:]
model = "medium.en"
t_from = t_to = None
files = []
i = 0
while i < len(args):
    if args[i] == "--model": model = args[i + 1]; i += 2; continue
    if args[i] == "--from": t_from = float(args[i + 1]); i += 2; continue
    if args[i] == "--to": t_to = float(args[i + 1]); i += 2; continue
    files.append(args[i]); i += 1
m = WhisperModel(model, device="cpu", compute_type="int8")


def load16k(path):
    # decode with ffmpeg (not PyAV: its API changes between versions broke faster-whisper's own decoder)
    import subprocess, numpy as np
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).copy()

prompt = os.environ.get("WORDS_PROMPT")
NUM = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUM.update({"thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90"})
norm = lambda w: NUM.get(re.sub(r"[^\w]", "", w.lower()), re.sub(r"[^\w]", "", w.lower().replace(",", "")))


def tokens(ws):
    """Whisper pieces -> comparable tokens: glue "1" ",500" / "co" "-found", expand "$5" -> "5 dollars" """
    out = []
    for w in ws:
        if out and re.match(r"^[-,.]\w", w):
            out[-1] = out[-1] + w
            continue
        out.append(w)
    res = []
    for w in out:
        dollar = w.startswith("$")
        w = w.lstrip("$")
        res.append(norm(w))
        if dollar:
            res.append("dollars")
    res = [t for t in res if t]
    for i in range(len(res) - 1):          # "$1.75 billion" is said "1.75 billion dollars"
        if res[i] == "dollars" and res[i + 1] in ("thousand", "million", "billion", "trillion"):
            res[i], res[i + 1] = res[i + 1], res[i]
    return res
for p in files:
    clip = {}
    if t_from is not None or t_to is not None:
        clip = {"clip_timestamps": [t_from or 0] + ([t_to] if t_to else [])}
    segs, _ = m.transcribe(load16k(p), word_timestamps=True, vad_filter=True, initial_prompt=prompt, **clip)
    words = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 2)} for s in segs for w in s.words]
    # Whisper "hears" phantom words at the end of a take (zero-length, probability ~0): drop them
    words = [w for w in words if not (w["p"] < 0.15 and w["e"] - w["s"] <= 0.12)]
    while words and words[-1]["p"] < 0.3:
        words.pop()
    out = p.rsplit(".", 1)[0] + ".words.json"
    json.dump(words, open(out, "w"))
    print("=====", p, len(words), "words ->", out)
    print(" ".join(w["w"] + ("?" if w["p"] < 0.6 else "") for w in words))
    gaps = [(round(words[k]["e"], 2), round(words[k + 1]["s"] - words[k]["e"], 2), words[k]["w"]) for k in range(len(words) - 1) if words[k + 1]["s"] - words[k]["e"] > 0.6]
    if gaps:
        print("pauses > 0.6 s (time, length, after word):", gaps[:40])
    txt = p.rsplit(".", 1)[0] + ".txt"
    if os.path.exists(txt):
        a = tokens([w["w"] for w in words])
        b = tokens(open(txt).read().split())
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        bad = []
        frac = len(words) / max(1, len(a))
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            heard = " ".join(a[i1:i2]); want = " ".join(b[j1:j2])
            wi = min(len(words) - 1, int(i1 * frac)) if words else 0
            at = words[wi]["s"] if words else 0
            # numbers / contractions Whisper writes differently are not errors
            if tag == "replace" and (re.sub(r"\D", "", heard) and re.sub(r"\D", "", heard) == re.sub(r"\D", "", want)):
                continue
            bad.append((tag, round(at, 1), heard, want))
        ratio = sm.ratio()
        print(f"script match {ratio:.1%}")
        label = {"insert": "SKIPPED", "delete": "EXTRA", "replace": "CHANGED"}
        for tag, at, heard, want in bad[:60]:
            print(f"  {label[tag]:8s} @{at:7.1f}s  heard: {heard!r}  script: {want!r}")
        if ratio < 0.93:
            print("WARNING: the take differs from the script a lot - listen around the marks above; re-voice if words are missing")
