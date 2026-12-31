#!/usr/bin/env python3
"""sound_dna.py - how a channel uses music and silence, in numbers, and whether our mix does the same

    python analyze.py soundtrack VIDEO [VIDEO2 ...] [--out style/sound.json]      whole videos, 10 to 40 s each -> the section `## Sound` for DNA.md, ready to paste
    python analyze.py soundtrack VIDEO --like 181.0 [--long 0.3]                  you saw what a sound belongs to (a purchase, a counter): every second where the same recording comes back

How it reads music and effects without taking the voice off: the voice stands in the middle, so left minus right (the sides) holds none of it. In the pauses of
the voice the mix is music alone, and says how much louder music is than its own sides. Held against separated sound and our own stems on six films: the level
within 1 dB, dead air within 2 places, 13 of 17 hard stops, pieces of music within a fifth. All levels are dB under the speaking voice, 50 ms at a time.
    music            the middle level of music and effects while something is heard (and the quiet and loud tenth)
    pieces           stretches of 1.5 s or more between two gaps, a minute. One piece that turns into the next without a gap counts as one
    dead stops       gaps of 0.35 s or more before which the music falls 20 dB in 0.2 s or less, a minute
    without music    share of the time with neither music nor effects
    dead air         places where NOTHING is heard for 0.2 s or more, a minute
    sides            how far the sides lie under the voice: a small number is a wide, present sound
    came back        the same recording three times or more, spread over the video, that is no loop of the music. Look at the picture there: what does it belong to?
What it cannot see: a video in mono, or one with its music in the middle, has no sides: then only dead air is told, and the level in the pauses. An effect over
music is not counted (hats and strings look the same): count effects and their kinds on two minutes, by the pictures. What a sound IS, nobody knows from a number.

For our own film `mix_audio.py mix` measures the same on its stems (MIX.wav.sound.json) and holds it against the kit; `run.py film` says it again before it films.
From another program: measure(video), of_mix(...), kit(out), under(out), compare(ours, theirs), before_film(mix, job)."""
import json
import re
import sys
from pathlib import Path

import numpy as np

STEP, WIN = 100, 5                       # values a second; how many of them one level is
GAP, PIECE, AIR = .35, 1.5, .2           # seconds: a gap in the music, a piece of it, dead air
HARD = .2                                # seconds: a stop falls 20 dB in this time or less
LOUDEST, QUIETEST = 18.0, 24.0           # --under is never set outside these, whatever the channel does: the voice stays on top (R27)
FAR = "sound-far"                        # the row of a sound that is far from the channel's (R28)
SECTION = re.compile(r"(?ims)^##\s+Sound\b[^\n]*\n(.*?)(?=^##\s|\Z)")
LINES = dict(music=r"music", pieces=r"pieces(?: of music)?", stops=r"dead stops", without=r"without music", air=r"dead air", sides=r"sides", effects=r"effects")


# ---------------------------------------------------------------------------------------------------- numbers
def _runs(b, least, join=0):
    e, out = np.flatnonzero(np.diff(np.r_[0, np.asarray(b, int), 0])), []
    for a, z in zip(e[::2], e[1::2]):
        if out and a - out[-1][1] <= join:
            out[-1][1] = int(z)
        else:
            out.append([int(a), int(z)])
    return [(a, z) for a, z in out if z - a >= least]


def _level(E, w=WIN):
    """energy per 10 ms -> loudness of a window of w of them"""
    c, i = np.r_[0, np.cumsum(E)], np.arange(len(E))
    a, b = np.clip(i - w // 2, 0, len(E)), np.clip(i - w // 2 + w, 0, len(E))
    return -.691 + 10 * np.log10((c[b] - c[a]) / np.maximum(b - a, 1) / 480 + 1e-12)


def _speaking(E):
    """the level of the voice while it speaks: the louder 60 % of all moments of 0.4 s"""
    v = _level(E, 40)[::10]
    v = v[v > -60]
    if not len(v):
        return None
    v = v[v >= np.percentile(v, 40)]
    return float(-.691 + 10 * np.log10(np.mean(10 ** ((v + .691) / 10))))


def _shape(rest, mix, out=None):
    """rest: music and effects, mix: everything, both dB against the voice, every 10 ms -> the numbers that say how the music is used"""
    n, on = len(mix), rest[rest > -45]
    if out is None:                                                        # quiet music has its own bottom
        out = min(-27.0, float(np.percentile(on, 60)) - 12) if len(on) else -27.0
    q = rest > out
    gaps = _runs(~q, int(GAP * STEP), 4)
    stops = []
    for a, z in gaps:
        if a < STEP or z > n - STEP // 2 or q[max(0, a - 2 * STEP):a - 4].mean() < .7:      # nothing was playing before it
            continue
        ref = float(np.percentile(rest[max(0, a - 80):a - 20], 60))
        i = a
        while i > 0 and rest[i] < ref - 3 and a - i < 3 * STEP:
            i -= 1
        j = i
        while j < n - 1 and rest[j] > max(ref - 20, -45) and j - i < 4 * STEP:
            j += 1
        if j - i <= HARD * STEP:
            stops.append(a / STEP)
    edge = [0, *(k for g in gaps for k in g), n]
    parts = [(a / STEP, z / STEP) for a, z in zip(edge[::2], edge[1::2]) if z - a >= PIECE * STEP]
    m = 60 * STEP / max(1, n)
    return dict(music=round(-float(np.median(rest[q])), 1) if q.any() else None, quiet=round(-float(np.percentile(rest[q], 10)), 1) if q.any() else None,
                loud=round(-float(np.percentile(rest[q], 90)), 1) if q.any() else None, pieces=round(len(parts) * m, 1), stops=round(len(stops) * m, 1),
                without=round(100 * sum(z - a for a, z in gaps) / n), air=round(len(_runs(mix < -30, int(AIR * STEP), 2)) * m, 1),
                at=dict(stops=[round(t, 1) for t in stops], pieces=[[round(a, 1), round(z, 1)] for a, z in parts]))


def measure(path, most=1500.0):
    """the numbers of a finished video (its first 25 minutes)"""
    import mix_audio as mx
    x = mx.load(path, 2, wide=False, secs=most)
    n = len(x)
    E, D = mx.energy(x), mx.energy(lambda i, j: (x[i:j, 0] - x[i:j, 1]) * .5 ** .5, n)
    x = None                                                               # a quarter of a gigabyte
    V = _speaking(E)
    if V is None:
        return dict(seconds=round(n / mx.SR, 1), seen=False, why="nobody speaks in it")
    mix, sides = _level(E) - V, _level(D) - V
    on = sides > -45
    base = dict(seconds=round(n / mx.SR, 1), voice_lufs=round(V, 1), sides=round(-float(np.median(sides)), 1))
    if on.mean() < .25:                                                    # mono, or nothing at the sides: the pauses only
        low = mix[(mix < -9) & (mix > -45)]
        return dict(base, seen=False, why="mono, or its music stands in the middle: pieces, stops and gaps cannot be read", music=round(-float(np.median(low)), 1) if len(low) > STEP else None,
                    air=round(len(_runs(mix < -30, int(AIR * STEP), 2)) * 60 * STEP / len(mix), 1))
    more = float(np.clip(np.percentile((mix - sides)[on], 5), 0, 15))      # where nobody speaks: how much louder music is than its own sides
    return dict(base, seen=True, **_shape(np.minimum(mix, sides + more), mix))


def of_mix(voice, music, effects, playing=None, cues=()):
    """the same numbers of our own mix, from its stems (arrays of 48 kHz; a mono one plays in both channels). playing: True where a piece should be heard"""
    import mix_audio as mx
    import sound_runs
    two = lambda x: mx.energy(x) * (2 if x.ndim == 1 else 1)               # noqa: E731
    Ev, Em, Ex = two(voice), two(music), two(effects)
    V = _speaking(Ev)
    if V is None:
        return None
    both = lambda i, j: (music[i:j] + (effects[i:j] if effects.ndim == 2 else effects[i:j][:, None]))      # noqa: E731
    D = mx.energy(lambda i, j: (lambda b: (b[:, 0] - b[:, 1]) * .5 ** .5)(both(i, j)), len(music))
    m = _level(Em) - V
    N = _shape(m, _level(Ev + Em + Ex) - V, out=-45.0)
    fx = _level(Ex) - V
    N["without"] = round(100 * sum(z - a for a, z in _runs((m < -45) & (fx < -45), int(GAP * STEP), 4)) / max(1, len(m)))
    H, L = sound_runs.hits(sound_runs.listed(list(cues))), {}
    for h in H:
        for k in h["names"]:
            L[k] = L.get(k, 0) + 1
    holes = []
    if playing is not None:                                                # where a recording falls silent inside its own span: nobody planned that
        p = playing[:: mx.SR // STEP][: len(m)]
        inside = np.r_[p, np.zeros(len(m) - len(p), bool)]
        holes = [[round(a / STEP, 1), round(z / STEP, 1)] for a, z in _runs((m < -45) & inside, int(GAP * STEP), 4)]
    return dict(seconds=round(len(m) / STEP, 1), seen=True, voice_lufs=round(V, 1), sides=round(-float(np.median(_level(D) - V)), 1), **N,
                effects=round(60 * STEP * len(cues) / max(1, len(m)), 1), again={k: v for k, v in sorted(L.items(), key=lambda q: -q[1]) if v >= 3}, holes=holes)


# ---------------------------------------------------------------------------------------------------- the same recording again
def _find(y, t, long, least=.4):
    """[(second, how alike 0 to 1)] where the piece of y at t comes back"""
    import sound_map as sm
    from scipy.signal import butter, fftconvolve, sosfiltfilt
    y = sosfiltfilt(butter(4, 2000, "hp", fs=sm.SR, output="sos"), y).astype(np.float32)
    a = int(t * sm.SR)
    p = y[a:a + int(long * sm.SR)]
    p = p - p.mean()
    e = float((p ** 2).sum())
    if e <= 1e-9:
        return []
    c = np.r_[0, np.cumsum(y.astype(np.float64) ** 2)]
    r = np.abs(fftconvolve(y, p[::-1], mode="valid")) / np.sqrt(np.maximum(c[len(p):] - c[:-len(p)], e * 1e-3) * e)
    out, at = [], np.flatnonzero(r > least)
    while len(at):
        k = int(at[np.argmax(r[at])])
        out.append((k / sm.SR, round(float(r[k]), 2)))
        at = at[np.abs(at - k) > .08 * sm.SR]
    return sorted(out)


def _loop(T):
    """do these seconds repeat like a bar of music? The same distance between many pairs of them"""
    d = np.sort(np.abs(np.subtract.outer(T, T))[np.triu_indices(len(T), 1)])
    near = np.diff(d) < .04
    return len(d) > 2 and (np.r_[near, False] | np.r_[False, near]).mean() > .3


def came_back(path, most=5):
    """[{"times": [...], "n"}] sounds that are the same recording three times or more in three places of the video, none of them a loop of the music"""
    import sound_map as sm
    y = sm.sides(path)
    if y is None:
        return []
    Z = sm.stft(y).astype(np.float32) ** 2
    e = np.geomspace(400, 10500, 73) * sm.NFFT / sm.SR
    M = np.zeros((Z.shape[1], 72), np.float32)
    for j in range(72):
        a, b = int(e[j]), max(int(e[j]) + 1, int(np.ceil(e[j + 1])))
        M[a:b, j] = 1 / (b - a)
    L = 10 * np.log10(Z @ M + 1e-7)
    del Z
    up = np.r_[0, 0, 0, np.maximum(L[3:] - L[:-3], 0).mean(1)]
    at = [i for i in range(20, len(up) - 24) if up[i] >= 4 and up[i] == up[max(0, i - 9):i + 10].max()][:4000]
    X = np.array([np.clip(L[i - 2:i + 20] - np.maximum(L[i - 7:i - 2].max(0), -45), 0, 30).ravel() for i in at], np.float32)      # what is new against the moment before
    if len(X) < 3:
        return []
    ok = X.mean(1) > 1
    X, T = X[ok], np.array(at)[ok] * sm.HOP / sm.SR
    X -= X.mean(1, keepdims=True)
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    C, free, out = X @ X.T >= .8, np.ones(len(X), bool), []
    while len(out) < 40:
        n = (C & free).sum(1) * free
        j = int(n.argmax()) if len(n) else 0
        if not len(n) or n[j] < 3:
            break
        g = C[j] & free
        free &= ~g
        t = T[g]
        if len({int(k // 20) for k in t}) >= 3 and not _loop(t):
            out.append((T[j], t))
    rows = []
    for j, t in sorted(out, key=lambda q: -len(q[1]))[:2 * most]:
        F = [k for k, _ in _find(y, max(0, j - .03), .3)]
        F = F if len(F) >= len(t) else [float(k) for k in t]
        if len(rows) < most and not any(sum(min(abs(k - z) for z in r["times"]) < .5 for k in F) > len(F) / 2 for r in rows):
            rows.append(dict(n=len(F), times=[round(k, 1) for k in F]))
    return sorted(rows, key=lambda r: -r["n"])


# ---------------------------------------------------------------------------------------------------- the page of the channel
def section(rows):
    """[numbers of a video] -> the lines of `## Sound`"""
    S = [r for r in rows if r.get("seen")]
    mid = lambda k: (lambda L: round(float(np.median(L)), 1) if L else None)([r[k] for r in (S or rows) if r.get(k) is not None])      # noqa: E731
    out = ["## Sound", ""]
    if mid("music") is not None:
        out.append(f"- music: {mid('music'):.0f} dB under the voice" + (f" (quiet moments {mid('quiet'):.0f}, loud ones {mid('loud'):.0f})" if S else " (read in its pauses only)"))
    if S:
        out += [f"- pieces of music: {mid('pieces')} a minute | TODO: what one piece belongs to (a gag, a place, a chapter) and what starts it",
                f"- dead stops: {mid('stops')} a minute | " + ("TODO: on which words" if mid("stops") >= .3 else "its music fades or goes on"), f"- without music: {mid('without'):.0f} %"]
    if mid("air") is not None:
        out.append(f"- dead air: {mid('air')} a minute")
    out += [f"- sides: {mid('sides'):.0f} dB under the voice"] if S else []
    out += ["- effects: TODO a minute | TODO: their kinds, counted on two minutes by the pictures", "- its own sound: TODO: the thing = its sound, how often (or `none`)"]
    return "\n".join(out)


def read(text):
    """`## Sound` of a DNA.md -> {"music": 16.0, "pieces": 2.9, ..., "own": True}; {} when nobody measured it"""
    m = SECTION.search(text or "")
    out = {}
    for k, name in LINES.items():
        if m and (g := re.search(rf"(?mi)^\s*-\s*{name}\s*:\s*(\d+(?:[.,]\d+)?)", m[1])):
            out[k] = float(g[1].replace(",", "."))
    if m and (g := re.search(r"(?mi)^\s*-\s*its own sounds?\s*:\s*(\S.*)$", m[1])):
        out["own"] = not re.match(r"\W*(none|no|TODO)\b", g[1], re.I)
    return out


def kit(out):
    """what the kit of this film says about sound, {} without a kit or without the section"""
    import origin_check
    for d in [Path(out).resolve(), *list(Path(out).resolve().parents)[:4]]:
        if (d / "RUN.json").is_file() or (d / "build").is_dir() and (d / "project").is_dir():
            try:
                return read((origin_check.find_pack(d).parent / "DNA.md").read_text(encoding="utf-8", errors="replace"))
            except (AttributeError, OSError):
                return {}
    return {}


def shared(out):
    """what the videos of the channel share (lib/common_ground.py), from the kit of this film; {} when nobody measured it"""
    import origin_check
    for d in [Path(out).resolve(), *list(Path(out).resolve().parents)[:4]]:
        if (d / "RUN.json").is_file() or (d / "build").is_dir() and (d / "project").is_dir():
            try:
                return json.loads((origin_check.find_pack(d).parent / "fingerprint.json").read_text(encoding="utf-8")).get("common") or {}
            except (AttributeError, OSError, ValueError):
                return {}
    return {}


def under(out):
    """(--under for the film this mix belongs to, why). The mixer counts the voice as one channel, what is heard is 3 dB more"""
    k = kit(out).get("music")
    if not k:
        return 19.0, "the usual level, no kit says how loud the music of the channel is (`## Sound` in DNA.md)"
    u = min(QUIETEST, max(LOUDEST, k - 3))
    return round(u, 1), f"the channel's music lies {k:.0f} dB under its voice" + ("" if u == k - 3 else f", here {u + 3:.0f} are heard: the voice stays on top (R27)" if u > k - 3 else f", here {u + 3:.0f} are heard: quieter nobody hears it")


# ---------------------------------------------------------------------------------------------------- ours beside theirs
def compare(o, c, music=True):
    """ours, theirs -> (lines to print, those that stop). It stops only what is far off in a film of 90 s or more: a channel that plays with its music, and a film with one bed"""
    say, far = [], []

    def row(name, a, b, unit, look="", stop=False):
        if a is None or b is None:
            return
        line = f"{name}: {a:g}{unit}, the channel {b:g}{unit}" + (f". {look}" if look else "")
        (far if stop else say).append(line if look else line + "  ok")
    long, k = o.get("seconds", 0) >= 90, c.get
    worn = lambda x: "Far more often than the channel: it wears off" if c.get(x, 0) >= .3 and o.get(x, 0) > 2.5 * c[x] else ""      # noqa: E731
    if music and o.get("music") is not None:
        d = o["music"] - k("music", o["music"])
        want = min(QUIETEST, max(LOUDEST, k("music", 0) - 3)) + 3                          # as loud as we may
        row("music under the voice", o["music"], k("music"), " dB", "Too quiet to be part of the film: leave --under out, the kit knows it" if d > 4 and o["music"] > want + 3 else "Louder than the channel" if d < -3 else "")
        few = k("pieces", 0) >= 1 and o["pieces"] < .5 * k("pieces", 0)
        row("pieces of music", o["pieces"], k("pieces"), " a minute", "One piece for each gag or place, not one bed under all of them" if few else worn("pieces"), few and long and k("pieces") >= 1.5 and o["pieces"] < .25 * k("pieces"))
        none = k("stops", 0) >= .3 and o["stops"] < .4 * k("stops", 0)
        row("dead stops", o["stops"], k("stops"), " a minute", "Cut the music dead on the word where the script turns: --music stop@SECONDS" if none else worn("stops"), none and long and k("stops") >= .7 and not o["stops"])
        w = k("without", 0)
        row("without music", o["without"], k("without"), " %", "Leave more of the film to the voice alone" if w >= 8 and o["without"] < w / 3 else "More silence than the channel" if o["without"] > w + 15 else "")
    a = k("air", 0)
    row("dead air", o.get("air"), k("air"), " a minute", "Let nothing be heard for 0.2 to 1 s after a stop or before the punch line" if a >= 1 and o["air"] < a / 3 else worn("air"))
    row("sides under the voice", o.get("sides"), k("sides"), " dB", "Narrow and far away: effects and music in stereo, a cue may stand left or right" if o.get("sides", 0) > k("sides", 99) + 8 else "")
    e = k("effects", 0)
    row("effects", o.get("effects"), k("effects"), " a minute", "More than the channel: keep the ones for what lands or breaks" if e and o.get("effects", 0) > 1.5 * e else "Fewer than the channel" if o.get("effects", 0) < .5 * e else "")
    if k("own") and not o.get("again") and long:
        say.append("its own sound: no recording is heard three times. The channel gives the thing that comes back one sound, always the same")
    say += [f"holes: the music is silent {a:.1f} to {z:.1f} s and nobody planned it: the recording has a hole or ends there" for a, z in (o.get("holes") or [])[:4]]
    return say, far


def before_film(mix, job):
    """what `run.py film` says about the sound -> (lines, those that stop). One line in review/DISMISSED.md takes a stop away: `- sound-far film: why`"""
    f, c = Path(f"{mix}.sound.json"), kit(Path(job))
    if not c:
        return ["sound: the kit has no `## Sound` in DNA.md, so nobody knows whether music and silence are used as on the channel (analyze.py soundtrack VIDEO, half a minute)"], []
    try:
        o = json.loads(f.read_text(encoding="utf-8")) if f.stat().st_mtime >= Path(mix).stat().st_mtime - 5 else None
    except (OSError, ValueError):
        o = None
    if not o:
        return [f"sound: {Path(mix).name} was not measured beside the channel (made by an older mix, or copied without {f.name}): mix again to know"], []
    say, far = compare(o, c, o.get("has_music", True))
    d = Path(job) / "review" / "DISMISSED.md"
    if far and d.is_file() and re.search(rf"(?mi)^\s*-\s*{FAR}\b[^:]*:\s*\S.{{8,}}", d.read_text(encoding="utf-8", errors="replace")):
        say, far = say + [x + "  (judged right for this film)" for x in far], []
    return ["sound, ours beside the channel:"] + ["  " + x for x in say], far


def main():
    import argparse
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="analyze.py soundtrack", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--out", help="the numbers as JSON")
    ap.add_argument("--like", type=float, metavar="SECOND", help="where is the sound that starts at this second heard again?")
    ap.add_argument("--long", type=float, default=.3, help="how many seconds of it are compared")
    ap.add_argument("--no-again", action="store_true", help="without the search for sounds that come back")
    a = ap.parse_args()
    if a.like is not None:
        import sound_map as sm
        y = sm.sides(a.videos[0])
        if y is None:
            sys.exit("mono, or nearly so: the voice cannot be taken away, no search")
        F = _find(y, a.like, a.long)
        print(f"{len(F)} times (0.4 to 1, how alike): " + ", ".join(f"{int(t // 60)}:{t % 60:05.2f} ({r})" for t, r in F))
        return
    rows = []
    for v in a.videos:
        t0 = time.time()
        r = dict(video=Path(v).name, **measure(v))
        if r["seen"] and not a.no_again:
            r["came_back"] = came_back(v)
        rows.append(r)
        print(f"{r['video']}: " + ", ".join(f"{k} {r[k]:g}" for k in ("music", "pieces", "stops", "without", "air", "sides") if r.get(k) is not None) + (f". NOT SEEN: {r['why']}" if not r["seen"] else "") + f"  [{time.time() - t0:.0f} s]", flush=True)
        if r["seen"]:
            print("  dead stops at " + (", ".join(f"{int(t // 60)}:{t % 60:04.1f}" for t in r["at"]["stops"][:24]) or "none"))
        for c in r.get("came_back") or []:
            print(f"  the same recording {c['n']} times: " + ", ".join(f"{int(t // 60)}:{t % 60:04.1f}" for t in c["times"][:12]) + ("  ..." if c["n"] > 12 else "") + "  -> look at the picture there")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("\n" + section(rows))


if __name__ == "__main__":
    main()
