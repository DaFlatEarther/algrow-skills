"""The pauses of a voice: where a performance differs from a reading.

A synthetic voice leaves the same half second after every sentence. A channel that is funny or tense runs its sentences together and then stops for a second or two, while the
picture answers. Most channels do not do that: their pauses are only breath. The script says where: `[1.4]` = nothing is said for 1.4 s. Everything else gets the channel's own usual pause. The words are the same recording, nothing is paid again."""
import json
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

import scene_clock

MARK = re.compile(r"\[(\d+(?:\.\d+)?)\s*s?\]")
END = re.compile(r"[.!?\u2026][\"'\u201d\u2019)\]]*$")
SR, EDGE = 48000, .015                                   # a cut in a silence fades over so many seconds
LONG, SAME = .8, (.4, 1.0)                               # a pause a viewer notices; the length of all pauses in a voice that only reads


def tokens(t):
    return re.findall(r"[a-z0-9]+", re.sub(r"['\u2019]", "", str(t).lower()))


def flat(doc):
    """[{w, s, e}] of a transcript, words.json or a plain list: the same dictionaries as in it"""
    if isinstance(doc, dict):
        doc = [w for s in doc["segments"] for w in s.get("words", [])] if "segments" in doc else doc["words"]
    return doc


def of(w):
    """(word, start, end) of a row, whatever its keys are called"""
    if isinstance(w, (list, tuple)):
        return w[0], float(w[1]), float(w[2])
    return w.get("w", w.get("word", "")), float(w.get("s", w.get("start", 0))), float(w.get("e", w.get("end", 0)))


def marks(script):
    """[(tokens said before it, seconds)] of every [1.4] in the script"""
    out, n, last = [], 0, 0
    for m in MARK.finditer(script):
        n += len(tokens(script[last:m.start()]))
        last = m.end()
        out.append((n, float(m[1])))
    return out


def gaps(words):
    """[(index of the word before it, start, end, does a sentence end there?)]"""
    W = [of(w) for w in words]
    return [(i, W[i][2], W[i + 1][1], bool(END.search(W[i][0].strip()))) for i in range(len(W) - 1)]


def place(script, words):
    """{index of the word before the pause: seconds}: the marks of the script, found in what was really said (numbers are written differently in both)"""
    said, at = [], []
    for i, w in enumerate(words):
        for t in tokens(of(w)[0]):
            said.append(t)
            at.append(i)
    text = tokens(MARK.sub(" ", script))
    near = {}
    for a, b, n in SequenceMatcher(None, text, said, autojunk=False).get_matching_blocks():
        near |= {a + k: b + k for k in range(n)}
    G, out = {i: e - s for i, s, e, _ in gaps(words)}, {}
    for n, sec in marks(script):
        lo = next((near[k] for k in range(n - 1, -1, -1) if k in near), None)
        hi = next((near[k] for k in range(n, len(text)) if k in near), None)
        if lo is None:
            continue
        a, b = at[lo], at[hi] if hi is not None else len(words)
        out[max(range(a, max(a + 1, b)), key=lambda i: G.get(i, 0))] = sec        # between the two words: where the voice stops longest
    return out


def numbers(words, quiet=None):
    """how a voice pauses: the usual one between two sentences, how many a viewer notices, how many are alike"""
    G = [g for g in gaps(words)]
    if quiet is not None:                                                         # the silence itself is exact, a transcript is not
        G = [(i, *max([(max(a, s - .15), min(b, e + .15)) for a, b in quiet if b > s - .15 and a < e + .15], key=lambda x: x[1] - x[0], default=(s, s)), z) for i, s, e, z in G]
    ends = [e - s for _, s, e, z in G if z]
    if len(ends) < 5:
        return {}
    W = [of(w) for w in words]
    T = (W[-1][2] - W[0][1]) / 60
    every = [e - s for _, s, e, _ in G if e - s >= .25]
    return dict(usual_s=round(float(np.median(ends)), 2), long_per_min=round(sum(x >= LONG for x in every) / T, 1), longest_s=round(max(e - s for _, s, e, _ in G), 2),
                same_pct=round(100 * float(np.mean([SAME[0] <= x < SAME[1] for x in ends]))), pause_pct=round(100 * sum(every) / T / 60, 1), wpm=round(len(tokens(" ".join(w for w, _, _ in W))) / T))


def seldom(style):
    """why this kit's channel is no channel of long stops, or None (it is one, or nobody measured it)"""
    try:
        v = json.loads((Path(style) / "fingerprint.json").read_text(encoding="utf-8"))["common"]["numbers"]["halts"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    x = [q for q in v["each"] if q is not None]
    return f"the voice of this channel hardly ever stops ({float(np.median(x)):.1f} pauses of {LONG:g} s and more a minute in its videos)" if x and np.median(x) < .5 else None


def said(N):
    return f"{N['usual_s']:.2f} s between sentences, {N['long_per_min']:g} pauses of {LONG:g} s and more a minute (longest {N['longest_s']:.1f} s), {N['same_pct']} % all alike, {N['pause_pct']:g} % of the time, {N['wpm']} words a minute"


def whole(x, quiet, starts):
    """a silence can lie INSIDE a word (before the d of "proceed", before the s of "shares"): a stop put there cuts the word in two. Where loud sound follows a silence and the next word is still far, the silence
    is moved behind that sound, to the quietest place before the next word. A breath is far softer and stays where it is."""
    h = int(.005 * SR)
    db = 20 * np.log10(np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1)) + 1e-6)
    loud, starts, out = float(np.percentile(db, 90)) - 20, np.asarray(sorted(starts)), []
    for a, b in quiet:
        k = int(np.searchsorted(starts, b - .02))
        i, j = int(b * SR / h), int(((starts[k] if k < len(starts) else b) - .015) * SR / h)
        seg = db[i:min(j, i + 110)]
        if b - a < .16 and len(seg) >= 16:                                        # inside a word the voice is silent for a moment only
            c = int(np.argmin(np.convolve(seg, np.ones(5) / 5, "same")[6:-2])) + 6
            if (seg[:c] > loud).sum() >= 4 and seg[c] < loud - 6:
                at = (i + c) * h / SR
                a, b = at - .01, at + .01
        out.append((a, b))
    return out


def wanted(words, stops, usual, quiet):
    """[(start, end, new length)] for every silence of the voice"""
    G, ends = gaps(words), []
    of_gap = {}
    for a, b in quiet:                                                            # each silence belongs to the gap it lies in
        best = min(G, key=lambda g: abs((g[1] + g[2]) / 2 - (a + b) / 2), default=None)
        if best and best[2] + .3 > a and best[1] - .3 < b and (b - a) > (of_gap.get(best[0]) or (0, 0))[1] - (of_gap.get(best[0]) or (0, 0))[0]:
            of_gap[best[0]] = (a, b)
    full = {i for i, _, _, z in G if z}
    ends = [b - a for i, (a, b) in of_gap.items() if i in full] or [usual]
    mid, out = float(np.median(ends)), []
    for i, s, e, z in G:
        a, b = of_gap.get(i, (None, None))
        if i in stops:
            if a is None:
                a = b = (s + e) / 2
            out.append((a, b, stops[i]))
        elif a is not None and z:                                                 # its own ups and downs stay, half as strong
            out.append((a, b, usual * min(1.6, max(.6, ((b - a) / mid) ** .5))))
        elif a is not None and b - a > usual * .7:
            out.append((a, b, usual * .7))
    return sorted(out)


def decode(f):
    b = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(f), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], stdin=subprocess.DEVNULL, capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32).copy()


def rebuild(x, plan):
    """the sound with every silence at its new length -> (sound, [(old second, how much later everything after it is)])"""
    parts, shifts, last, late, f = [], [], 0, 0.0, int(EDGE * SR)
    up = np.linspace(0, 1, f, dtype=np.float32)
    for a, b, new in plan:
        keep = min(b - a, new) / 2                                                # what lies next to the words stays: the end of a word, a breath
        i, j = int((a + keep) * SR), int((b - keep) * SR)
        if i < last or j < i:
            continue
        piece, n = x[last:i].copy(), max(0, int(new * SR) - 2 * int(keep * SR))
        if len(piece) > f:
            piece[-f:] *= up[::-1]
        parts += [piece, np.zeros(n, np.float32)]
        x[j:j + f] *= up[:len(x[j:j + f])]
        late += n / SR - (j - i) / SR
        shifts.append(((a + b) / 2, late))
        last = j
    return np.concatenate([*parts, x[last:]]), shifts


def moved(t, shifts, k=1.0):
    late = 0.0
    for at, by in shifts:
        if t < at:
            break
        late = by
    return round((t + late) / k, 3)


def shift_words(doc, shifts, k=1.0):
    """the transcript on the new clock"""
    doc = json.loads(json.dumps(doc))
    rows = list(flat(doc)) + (doc["segments"] if isinstance(doc, dict) and "segments" in doc else [])
    for w in rows:
        if isinstance(w, list):
            w[1], w[2] = moved(w[1], shifts, k), moved(w[2], shifts, k)
        else:
            for q in ("s", "e", "start", "end"):
                if q in w:
                    w[q] = moved(w[q], shifts, k)
    return doc


def respace(take, out, script, transcript, usual=.33, pace=None):
    """take -> out with the script's stops and the channel's usual pause; the transcript beside it is moved along. -> what to say"""
    import voice_over as vo
    T, out = Path(transcript), Path(out)
    first = T.with_name(T.stem + "_take.json")                                    # always from the untouched take: this may be called as often as the marks change
    if not first.exists():
        first.write_bytes(T.read_bytes())
    doc = json.loads(first.read_text(encoding="utf-8-sig"))
    W, quiet = flat(doc), scene_clock.pauses(take)
    text = Path(script).read_text(encoding="utf-8-sig")
    stops = place(vo.spoken(text, marks=True), W)
    x = decode(take)
    y, shifts = rebuild(x, wanted(W, stops, usual, whole(x, quiet, [of(w)[1] for w in W])))
    k = 1.0
    new = shift_words(doc, shifts)
    was, now = numbers(W, quiet), numbers(flat(new))
    if pace and now:
        k = max(.9, min(1.08, pace / now["wpm"]))
        k = 1.0 if abs(k - 1) < .015 else round(k, 3)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", *(["-af", f"atempo={k}"] if k != 1 else []),
                        *(["-c:a", "libmp3lame", "-q:a", "2"] if out.suffix.lower() == ".mp3" else []), str(out)], input=y.astype(np.float32).tobytes(), capture_output=True)
    if r.returncode:
        raise vo.No(r.stderr.decode(errors="replace").strip()[-200:])
    new = shift_words(doc, shifts, k)
    T.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
    now, at = numbers(flat(new), scene_clock.pauses(out)), flat(new)
    lines = [f"  {int(of(at[i])[2] // 60)}:{of(at[i])[2] % 60:05.2f}  {sec / k:.1f} s after \"{' '.join(of(w)[0] for w in at[max(0, i - 3):i + 1])}\"" for i, sec in sorted(stops.items())]
    return stops, k, was, now, lines
