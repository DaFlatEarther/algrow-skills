#!/usr/bin/env python3
"""
mix_audio.py - the soundtrack as its own step: a levelled voice, music set relative to the voice, sound effects under
it, one loudness target, and the ending faded with the picture (gate rows 23 and 24, the SFX and ending rules).

    python mix_audio.py voice LAYOUT.json --out voice.wav [--target -20] [--max-gain 6] [--no-leveller]
    python mix_audio.py voice --in VO.wav --out voice.wav [...]                  (one file: gain + leveller only)
    python mix_audio.py mix --voice voice.wav --audio-sources SOURCES.json --out mix.wav
                        [--music A.mp3 --music stop@17.3 --music B.mp3@18.2 --music C.mp3@180+42 --music silence@201 ...]
                        [--under 19] [--gap-lift 5] [--dip 0] [--xfade 1.5]
                        [--cues sfx_cues.json --sfx-dir DIR [--sfx-dir DIR2]] [--sfx-under 14] [--sfx-gain gains.json]
                        [--total S | --timeline timeline.json] [--fade 3.5] [--black 1.0]
                        [--target -16] [--tp -1] [--stems DIR]
    python mix_audio.py check STEMS_DIR [--margin 4] [--music-gap 15] [--out balance.json] [--cues CUES.json]
    python mix_audio.py runs CUES.json [--sfx-dir DIR] [--out THINNED.json]     (only the rattle of the cues, in no time)
    python mix_audio.py music TRACK.mp3 [TRACK2.mp3 ...] [--ref "reap/sweep/*.mp4"] [--seconds 150] [--out music.json]
    python mix_audio.py report FILE [--voice voice.wav --music music_ducked.wav] [--timeline timeline.json]

voice   LAYOUT.json is build_timeline.py's voice_layout.json ({"chunks": [{"audio", "offset"}], "total"}): every chunk
        (one per chapter or line, as the TTS delivered it) is
          1. measured (ITU BS.1770 integrated loudness, gated) and gained to the MEDIAN of the chunks (gain only,
             clamped to +-max-gain dB: no compression, no time change, the word timings stay exact),
          2. placed at its offset (the same offsets the cuts were planned on),
          3. gained as a whole to --target LUFS (a measured, linear "two-pass loudnorm"),
          4. levelled gently: the speech-gated loudness of +-2.5 s around each moment held to the film's median,
             smoothed over 6 s, clamped to +-6 dB, two passes; pauses get no gain of their own,
          5. gained to --target again.
        The report gives the short-term loudness of every voiced 10 s point and of every chapter: qa_gate.py's
        voice_level wants every chapter / 30 s section within +-2 LU of the film.
mix     music: each --music FILE[@START] plays from START (film s, default 0; the next one's START ends it, with an
        --xfade s equal-power crossfade), from its first sound, levelled to a steady loudness (3 s windows held to
        their median, +-6 dB), never looped; FILE@START+OFFSET starts OFFSET s inside the track (its calm first minute
        skipped), silence@START lets the music fade out there (over --xfade) and leaves the film without music until the next --music. stop@SECONDS cuts it dead:
        it falls in the 60 ms before that second, nothing rings on, and the piece after a stop is there at once, at full level (references/sound-design.md:
        when a channel does that). One file may come back as often as you like, a piece may be shorter than the crossfade (a track shorter than its span fails: pick a longer one). Set RELATIVE to
        the measured voice: --under dB under the voice while it speaks (without it: the channel's own level, `- music:` under `## Sound` in the kit's DNA.md, never
        louder than 17; no kit: 19; the gate wants 18-22. It counts the voice as one channel: what is heard, and what `check` prints, is 3 dB more), --gap-lift
        dB higher in the pauses (default 5; 2 when --under is less than 19; 0 in a film with stops; under a word that is spoken softly it steps back by itself, up to 6 dB), --dip dB taken out of 1-4 kHz under speech (optional, 2-3 dB).
        sources (required): SOURCES.json has a row for every music and effect file that is heard (a whole library may stand in it, the voice adds itself):
        [{"role": "music", "origin": "library", "file": "A.mp3", "credit": "...", "source": "https://...", "license": "..."}]
        (role voice | music | sfx, origin library | user_supplied | artist_release; paths from the folder of the JSON;
        sfx_vary.py --sources writes the rows of the effects)
        sfx: sfx_cues.json from hf_build.py ([name, t, dur, vol] in film seconds; name = a file stem found in the
        --sfx-dir folders: real recordings, never synthesized; one more number places it, -1 left, 0 the middle, 1 right). A recording in stereo stays as wide as it is. Each hit's loudest 400 ms is set to --sfx-under dB
        under the voice's loudness at vol 0.5 (+3 dB at vol 1.0, -3 dB at 0.25), times an optional per-name gain from --sfx-gain
        ({"whoosh": -2}); clipped to its dur with a 50 ms fade-out.
        ending: the last --fade s before the final --black s fade everything (voice, music, effects) to silence
        (cos^2), then --black s of silence: the same numbers as finish_film.py's picture fade.
        master: normalised to --target LUFS integrated (default -16: set it to the reference's measured loudness)
        with a 4x-oversampled true-peak limiter at --tp dBTP; 48 kHz stereo 24-bit, exactly the film's length.
        The limiter only catches stray peaks: when it would act on more than --max-limited (2 %) of the samples, the
        gain into it is lowered in 0.5 dB steps (at most --max-drop 3 dB under --target) and the report says so.
        --stems DIR writes voice.wav, music_ducked.wav and sfx.wav with the master's gain, for
        qa_gate.py --voice / --music.
        balance: `mix` ends with the check below on its own voice, music and effects. When it fails, the mix is written so you
        can hear it, but it gets no source receipt, so finish_film.py refuses it, and the exit code is 1.
        rattle (rule R38, lib/sound_runs.py): more than 3 hits inside 0.6 s or 5 inside 1.5 s are thinned by themselves: the first hit, then one every 0.3 s at
        least, each softer, and the last; the print names what was taken out. --no-thin-runs leaves them, and the mix gets no receipt. The same kind of sound
        more than 4 times a minute, and highlights with a sound, are named; far more (8) and there is no receipt either.
        --room-answer [DB]: after a stop@ the room answers for half a second, DB (12) under the music, made of the music itself: for a dry mix in which a dead stop sounds like a fault.
        budget: how many sounds a viewer hears a minute, first 10 s, first 40 s, later, beside the channel when they were counted there; and a gesture that has several recordings.
        beside the channel: the last lines hold the use of music and silence against the kit (`## Sound` in DNA.md): level, pieces of music, dead stops, dead
        air, a minute each (lib/sound_dna.py). `run.py film` says them again, and stops at a line that is FAR OFF.
        No second call of `check` is needed. 10 minutes of film take 15 to 30 s and 1 GB, with a line per step: make the whole
        mix again when a sound moves, nothing is kept from the last one.
check   is the voice clearly above music plus effects over the whole film? Reads voice.wav, music_ducked.wav and sfx.wav of one
        mix (K-weighted, a mono stem counts in both channels). Three limits, each miss named with its seconds, exit 1:
          1. every 0.4 s of speech: the voice --margin dB (4) above music and effects together. Windows lie inside the
             spoken stretches, soft words included (down to 18 dB under the voice's level), so a pause is no false alarm,
          2. every 5 s: the music alone --music-gap dB (15, as in qa_gate.py) under the voice while it speaks,
          3. where nobody speaks: music and effects still --margin dB under the voice's usual level.
        And the rattle of the cues, from STEMS_DIR/cues.json (what `mix` really played) or --cues.
music   which track carries a voice and sounds like the channel's bed: see lib/music_fit.py. Exit 1 when no track fits.
report  integrated loudness, true peak, short-term loudness per chapter / 30 s section, and with stems the
        music-to-voice gap per 10 s block (the qa_gate rows).

numpy + scipy + ffmpeg (decode / encode only). Light, but run it at low priority anyway (it is, on Windows).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
if __name__ == "__main__" and _sys.argv[1:2] == ["music"]:           # answered from a notebook most of the time: before anything heavy is loaded
    import music_fit
    for _s in (_sys.stdout, _sys.stderr):
        _s.reconfigure(encoding="utf-8", errors="replace")
    _sys.exit(music_fit.cli(_sys.argv[2:]))
import clock as job_clock
import music_answer
import recorded_audio
import common_ground
import sound_dna
import sound_runs
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("mix_audio.py")
    import os
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # no matrices here, and every thread of theirs takes memory
import argparse
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import priority
from scipy.signal import butter, firwin, lfilter, resample_poly, sosfilt
from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)

SR = 48000
AUDIO_EXT = (".wav", ".flac", ".mp3", ".m4a", ".ogg", ".aac", ".opus")


def low_priority():
    lower_self()


def load(path, ch=1, wide=True, secs=None):
    """the sound of a file at 48 kHz, or its first secs; wide=False keeps it in 32 bit (a third of the memory)"""
    p = run_low(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), *(["-t", f"{secs:.3f}"] if secs else []), "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    if p.returncode:
        raise SystemExit(f"cannot decode {path}: {p.stderr.decode(errors='replace')[-300:]}")
    x = np.frombuffer(p.stdout, np.float32)
    x = x.astype(np.float64) if wide else x
    return x.reshape(-1, ch) if ch > 1 else x


# Long sounds are never held a second time: every step reads them block by block from a "tape", read(i, j) -> the samples i to j,
# made at that moment from what is kept in memory once (voice, music, effects). The blocks are worked on side by side.
BLOCK = 10 * SR
WARM = SR // 4            # a filter that starts this much earlier gives the same numbers as one that ran from the first sample


def side(f, n, step=BLOCK):
    """f(i, j) for every block of n samples, side by side -> the results in order"""
    todo = [(i, min(n, i + step)) for i in range(0, n, step)]
    if len(todo) < 2:
        return [f(*x) for x in todo]
    with ThreadPoolExecutor(min(8, len(todo), priority.threads())) as ex:
        return list(ex.map(lambda x: f(*x), todo))


def tape(x):
    """an array as a tape; a tape stays what it is"""
    return x if callable(x) else (lambda i, j: x[i:j])


def write(path, x, master=False, n=None, ch=None):
    """the master as 24-bit PCM; the voice and the stems as 32-bit float (their peaks may pass 0 dBFS before the
    master's limiter, and must not be clipped). x = an array, or a tape of n samples and ch channels"""
    if not callable(x):
        x = np.asarray(x)
        n, ch = len(x), 1 if x.ndim == 1 else x.shape[1]
    read = tape(x)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fmt, codec = ("s24le", "pcm_s24le") if master else ("f32le", "pcm_f32le")
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", fmt, "-ar", str(SR), "-ac", str(ch), "-i", "-", "-c:a", codec, str(path)],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(0, n, BLOCK):
            b = np.asarray(read(i, min(n, i + BLOCK)))
            if master:
                b = (np.clip(b, -1, 1) * 8388607).astype("<i4").reshape(-1, 1).view(np.uint8)[:, :3].tobytes()
            else:
                b = b.astype("<f4").tobytes()
            p.stdin.write(b)
        p.stdin.close()
    except OSError:                                    # ffmpeg stopped: its own words say why
        pass
    err = p.stderr.read()
    if p.wait():
        raise SystemExit(f"cannot write {path}: {err.decode(errors='replace')[-300:]}")


# ----------------------------------------------------------------------------------------------- BS.1770
def kw(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)


KW = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1.0, -1.69065929318241, 0.73248077421585],
               [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621]])
STEP = SR // 100          # loudness is kept as energy per 10 ms: every window of BS.1770 is a sum of those


def energy(x, n=None):
    """K-weighted energy of every 10 ms, summed over the channels. x = an array, or a tape of n samples"""
    read, n = tape(x), len(x) if n is None else n

    def part(i, j):
        k = max(0, i - WARM)
        y = np.asarray(read(k, j), np.float64)
        y = sosfilt(KW, y.reshape(len(y), -1).T, axis=1)[:, i - k:]
        y *= y
        y = y.sum(0)
        return np.add.reduceat(y, np.arange(0, len(y), STEP))
    return np.concatenate(side(part, n)) if n else np.zeros(0)


def gated(E, n, gain=1.0):
    """integrated loudness (ITU BS.1770-4) of n samples from their energy per 10 ms, as if played `gain` times louder; -99 for silence"""
    if n < 40 * STEP:
        return -99.0
    c = np.concatenate([[0.0], np.cumsum(E)])
    i = np.arange(0, (n - 40 * STEP) // STEP + 1, 10)
    ms = (c[i + 40] - c[i]) / (40 * STEP) * gain * gain
    g = ms[-0.691 + 10 * np.log10(ms + 1e-15) > -70]
    if not len(g):
        return -99.0
    rel = -0.691 + 10 * np.log10(g.mean() + 1e-15) - 10
    g2 = g[-0.691 + 10 * np.log10(g + 1e-15) > rel]
    return float(-0.691 + 10 * np.log10(g2.mean() + 1e-15)) if len(g2) else -99.0


def lufs(x, n=None):
    """integrated loudness, gated (mono or stereo); -99 for silence"""
    n = len(x) if n is None else n
    return gated(energy(x, n), n)


def win_loud(x, win, hop=0.1):
    """loudness of a centred sliding window every hop s -> (times, LUFS); win / 2 and hop are whole 10 ms"""
    c = np.concatenate([[0.0], np.cumsum(energy(x))])
    ce = np.arange(0, len(x), int(round(hop * 100)) * STEP)
    w = int(round(win * 50)) * STEP
    lo, hi = np.clip(ce - w, 0, len(x)), np.clip(ce + w, 0, len(x))
    return ce / SR, -0.691 + 10 * np.log10((c[-(-hi // STEP)] - c[lo // STEP]) / np.maximum(hi - lo, 1) + 1e-15)


def picked(x, mask):
    """the samples of x where mask is true, one after the other, as (tape, how many)"""
    s = STEP * 10
    c = np.concatenate([[0], np.cumsum([int(np.count_nonzero(mask[i:i + s])) for i in range(0, len(mask), s)])])

    def read(i, j):
        a, b = int(np.searchsorted(c, i, "right")) - 1, int(np.searchsorted(c, j, "left"))
        return x[a * s:b * s][mask[a * s:b * s]][i - c[a]:j - c[a]]
    return read, int(c[-1])


FOUR = firwin(81, 1 / 4, window=("kaiser", 5.0))         # what resample_poly makes for itself at every call


def peaks(x, n=None, scale=1.0):
    """for every sample the largest of its four oversampled points, over the channels. Where 10 ms and what lies beside them stay under half the
    loudest sample and, played `scale` times louder, under 0.42, nothing can reach the ceiling: these keep their plain peak"""
    read, n = tape(x), len(x) if n is None else n
    out, pad = np.empty(n, np.float32), 64
    if not n:
        return out

    def plain(i, j):
        y = np.asarray(read(i, j))
        out[i:j] = np.abs(y).max(axis=1) if y.ndim == 2 else np.abs(y)
        return np.maximum.reduceat(out[i:j], np.arange(0, j - i, STEP))
    top = np.concatenate(side(plain, n))
    loud = top >= min(0.42 / scale, 0.5 * float(top.max()))
    loud = np.convolve(loud, np.ones(3), "same") > 0                     # and their neighbours
    edge = np.flatnonzero(np.diff(np.r_[0, loud.astype(int), 0]))
    runs = [(k, min(b, k + 500)) for a, b in zip(edge[::2], edge[1::2]) for k in range(a, b, 500)]

    def over(r):
        i, j = r[0] * STEP, min(n, r[1] * STEP)
        lo, hi = max(0, i - pad), min(n, j + pad)
        y = np.asarray(read(lo, hi), np.float64)
        up = np.abs(resample_poly(y.reshape(len(y), -1).T, 4, 1, axis=1, window=FOUR)).max(axis=0)
        out[i:j] = up[(i - lo) * 4:(j - lo) * 4].reshape(-1, 4).max(axis=1)
    with ThreadPoolExecutor(min(8, priority.threads())) as ex:
        list(ex.map(over, runs, chunksize=1))
    return out


def true_peak(x):
    return float(20 * np.log10((peaks(np.asarray(x)).max() if len(x) else 0.0) + 1e-12))


def ducking(pk, ceil_db, scale=1.0):
    """the look-ahead limiter (4x oversampled peaks, 1.5 ms look-ahead, 80 ms release) for peaks played `scale` times louder
    -> (gain(i, j) = its gain for those samples, share of the samples it touches)"""
    from scipy.ndimage import minimum_filter1d
    ceil, r, step, n = 10 ** (ceil_db / 20), int(0.0015 * SR), SR // 1000, len(pk)
    scale = np.float32(scale)
    hot = np.concatenate(side(lambda i, j: np.maximum.reduceat(pk[i:j], np.arange(0, j - i, STEP)) * scale > ceil, n)) if n else np.zeros(1, bool)
    if not hot.any():                                   # nothing reaches the ceiling
        return (lambda i, j: np.ones(j - i)), 0.0
    edge = np.flatnonzero(np.diff(np.r_[0, (np.convolve(hot, np.ones(3), "same") > 0).astype(int), 0])) * STEP
    A, B = edge[::2], np.minimum(edge[1::2], n)          # only here is there anything to calculate

    def need(i, j):
        out = np.ones(j - i, np.float32)
        for k in range(int(np.searchsorted(B, i, "right")), int(np.searchsorted(A, j, "left"))):
            a, b = max(i, int(A[k])), min(j, int(B[k]))
            lo, hi = max(0, a - r), min(n, b + r)
            out[a - i:b - i] = minimum_filter1d(np.minimum(1.0, ceil / np.maximum(pk[lo:hi] * scale, 1e-12)).astype(np.float32), 2 * r + 1)[a - lo:b - lo]
        return out

    whole = n // step * step
    nd = np.concatenate(side(lambda i, j: need(i, j).reshape(-1, step).min(axis=1), whole)) if whole else np.ones(1)
    gd = np.empty(len(nd))
    cur, q = 1.0, 1 - np.exp(-1 / 80.0)
    for i, v in enumerate(nd.tolist()):
        cur = v if v < cur else cur + (v - cur) * q
        gd[i] = cur
    gd = minimum_filter1d(gd, 3)
    at = np.arange(len(gd)) * step + step / 2

    def gain(i, j):
        a, b = max(0, i // step - 2), j // step + 3
        return np.minimum(np.interp(np.arange(i, j), at[a:b], gd[a:b]) if a < len(gd) else np.full(j - i, gd[-1]), need(i, j))
    return gain, sum(side(lambda i, j: int((gain(i, j) < 0.999).sum()), n)) / max(1, n)


def limit(x, ceil_db):
    """-> (the sound under the ceiling, share of the samples the limiter touched)"""
    x = np.asarray(x)
    gain, hit = ducking(peaks(x), ceil_db)
    out = np.empty(x.shape, np.float32)

    def part(i, j):
        out[i:j] = x[i:j] * (gain(i, j)[:, None] if x.ndim == 2 else gain(i, j))
    side(part, len(x))
    return out, hit


def speech_mask(vo, thr=0.01, hop=None):
    """20 ms RMS envelope of the voice > thr -> per-sample bool"""
    hop = hop or SR // 50
    n = len(vo) // hop
    env = np.sqrt((vo[: n * hop] ** 2).reshape(n, hop).mean(axis=1))
    act = env > thr
    return np.pad(np.repeat(act, hop), (0, len(vo) - n * hop)).astype(bool), act, hop


def smooth_gate(act, attack=0.25, release=0.045):
    g = np.zeros(len(act))
    prev = 0.0
    for i, v in enumerate(act.astype(float)):
        prev = prev + (v - prev) * (attack if v > prev else release)
        g[i] = prev
    return g


# ----------------------------------------------------------------------------------------------- voice
def leveller(y, passes=2, clamp=6.0):
    for _ in range(passes):
        t, mom = win_loud(y, 0.4)
        ok = mom > -45
        if not ok.any():
            return y
        tgt = np.median(mom[ok])
        voiced = mom > tgt - 12
        e = np.where(voiced, 10 ** ((mom + 0.691) / 10), 0.0)
        kk = np.ones(51)
        num, den = np.convolve(e, kk, "same"), np.convolve(voiced.astype(float), kk, "same")
        loc = -0.691 + 10 * np.log10(num / np.maximum(den, 1) + 1e-12)
        good = den >= 10                                     # >= 1 s of voice in the 5 s window
        if not good.any():
            return y
        corr = np.full(len(t), np.nan)
        corr[good] = np.clip(tgt - loc[good], -clamp, clamp)
        idx = np.arange(len(corr))
        corr = np.interp(idx, idx[good], corr[good])
        k = np.hanning(61)
        k /= k.sum()
        corr = np.clip(np.convolve(np.pad(corr, 30, mode="edge"), k, mode="valid"), -clamp, clamp)
        y = y * 10 ** (np.interp(np.arange(len(y)) / SR, t, corr) / 20)
        print(f"  leveller pass: voiced median {tgt:.2f} LUFS, correction {corr.min():+.2f} .. {corr.max():+.2f} dB")
    return y


def voiced_points(x, step=10.0):
    t, st = win_loud(x, 3.0)
    _, mom = win_loud(x, 0.4)
    ok = mom > -45
    if not ok.any():
        return []
    med = np.median(mom[ok])
    rows = []
    for s in np.arange(5, len(x) / SR - 2, step):
        i = int(round(s / 0.1))
        lo, hi = max(0, i - 15), min(len(mom), i + 15)
        if hi > lo and (mom[lo:hi] > med - 12).mean() >= 0.8:
            rows.append((float(s), float(st[min(i, len(st) - 1)])))
    return rows


def section_table(x, chapters=None):
    """voiced loudness per chapter (or 30 s section) vs the film: the qa_gate voice_level rule"""
    if not chapters:
        chapters = [{"start": s, "end": min(len(x) / SR, s + 30)} for s in np.arange(0, len(x) / SR, 30.0)]
    xm = x if x.ndim == 1 else x.mean(axis=1)
    fm, _, _ = speech_mask(xm)
    film = lufs(x[fm]) if fm.any() else lufs(x)                 # voiced film vs voiced sections: like for like
    out = []
    for c in chapters:
        a, b = int(float(c["start"]) * SR), int(float(c["end"]) * SR)
        seg = x[a:b]
        if len(seg) < SR:
            continue
        mask, _, _ = speech_mask(seg if seg.ndim == 1 else seg.mean(axis=1))
        if mask.mean() < 0.2:
            continue
        L = lufs(seg[mask])
        out.append({"start": round(float(c["start"]), 1), "end": round(float(c["end"]), 1), "lufs": round(L, 2),
                    "dev": round(L - film, 2)})
    return film, out


def cmd_voice(a):
    if a.layout:
        lay = json.loads(Path(a.layout).read_text(encoding="utf-8"))
        base = Path(a.layout).resolve().parent
        chunks = [((base / c["audio"]).resolve() if not Path(c["audio"]).is_absolute() else Path(c["audio"]), float(c["offset"]))
                  for c in lay["chunks"]]
        total = float(a.total or lay.get("total") or 0)
    else:
        chunks, total = [(Path(a.inp), 0.0)], float(a.total or 0)
    xs = [load(f) for f, _ in chunks]
    for (f, _), x in zip(chunks, xs):                                     # a cut inside a word is heard as a stutter
        k = int(.03 * SR); ref = np.percentile(np.abs(x), 95) + 1e-9
        for side, e in (("starts", x[:k]), ("ends", x[-k:])):
            if len(chunks) > 1 and len(e) and np.sqrt(np.mean(e ** 2)) > .06 * ref:
                print(f"  WARNING {f.name} {side} inside a word: cut it again in the middle of the nearest silence")
    Ls = [lufs(x) for x in xs]
    med = float(np.median([L for L in Ls if L > -70])) if any(L > -70 for L in Ls) else a.target
    gains = [float(np.clip(med - L, -a.max_gain, a.max_gain)) if L > -70 else 0.0 for L in Ls]
    for (f, off), L, g in zip(chunks, Ls, gains):
        print(f"  {f.name}: {L:6.2f} LUFS at {off:7.2f} s -> {g:+.2f} dB" + ("  (clamped)" if abs(med - L) > a.max_gain else ""))
    end = max(off + len(x) / SR for (f, off), x in zip(chunks, xs))
    n = int(round(max(total, end) * SR))
    y = np.zeros(n)
    for (f, off), x, g in zip(chunks, xs, gains):
        i0 = int(round(off * SR))
        seg = x[: max(0, n - i0)] * 10 ** (g / 20)
        y[i0:i0 + len(seg)] += seg
    before = y.copy()
    y *= 10 ** ((a.target - lufs(y)) / 20)
    if not a.no_leveller:
        y = leveller(y)
        y *= 10 ** ((a.target - lufs(y)) / 20)
    write(a.out, y)
    chapters = [{"start": off, "end": off + len(x) / SR} for (f, off), x in zip(chunks, xs)] if len(chunks) > 1 else None
    for name, z in (("chunks as delivered", before), ("levelled", y)):
        rows = voiced_points(z)
        if rows:
            v = np.array([r[1] for r in rows])
            m = np.median(v)
            print(f"{name}: {len(rows)} voiced 10 s points, short-term median {m:.2f}, spread {v.max() - v.min():.2f} LU, "
                  f"max deviation {np.abs(v - m).max():.2f} LU, beyond +-1.5 LU: {(np.abs(v - m) > 1.5).sum()}")
    film, tab = section_table(y, chapters)
    bad = [r for r in tab if abs(r["dev"]) > 2.0]
    print(f"voice {film:.2f} LUFS; per {'chapter' if chapters else '30 s section'}: "
          + ", ".join(f"{r['start']:.0f}s {r['dev']:+.2f}" for r in tab) + f"  -> {len(bad)} beyond +-2 LU")
    print(f"-> {a.out} ({n / SR:.2f} s, 32-bit float, peak {true_peak(y):.2f} dBTP before the master's limiter)")


# ----------------------------------------------------------------------------------------------- mix
def level_steady(seg):
    """a track held to its own median loudness (3 s windows, +-6 dB), and then set to 0 LUFS"""
    t, st = win_loud(seg, 3.0)
    ok = st > -60
    k = np.hanning(101)
    k /= k.sum()
    corr = np.zeros(len(t))
    if ok.any():
        corr = np.clip(np.median(st[ok]) - st, -6, 6)
        corr[~ok] = 0
        corr = np.convolve(np.pad(corr, 50, mode="edge"), k, mode="valid")

    def part(i, j):
        g = 10 ** (np.interp(np.arange(i, j) / SR, t, corr) / 20)
        seg[i:j] *= g[:, None] if seg.ndim == 2 else g
    side(part, len(seg))
    L = lufs(seg)
    if L < -90:                                          # shorter than the 0.4 s a loudness needs, or silent
        L = -0.691 + 10 * np.log10(energy(seg).sum() / max(1, len(seg)) + 1e-15)
    if L > -90:
        seg /= 10 ** (L / 20)
    return seg


def soft_words(voice, music, room, most=6.0, swell=None):
    """dB, every 10 ms, by which the music steps back under a word that is spoken softly, so that the voice keeps `room` dB; None when there is none.
    Read as `check` reads it: 0.4 s at a time, wholly inside a spoken stretch. swell: no second of music comes nearer than so many dB to the usual voice while somebody speaks:
    a track that climbs is held down there, and only there"""
    db = lambda p: -0.691 + 10 * np.log10(p + 1e-12)                    # noqa: E731
    Ev, Em = energy(voice) * 2 / STEP, energy(music) / STEP
    on = db(np.convolve(Ev, np.ones(5) / 5, "same")) > lufs(voice) + BOTH - 18
    edge = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    cv, cm, need = np.r_[0, np.cumsum(Ev)], np.r_[0, np.cumsum(Em)], np.zeros(len(Ev))
    runs = []
    for a, b in zip(edge[::2], edge[1::2]):
        if runs and a - runs[-1][1] <= 8:
            runs[-1][1] = b
        else:
            runs.append([a, b])
    for a, end in runs:
        w = min(40, end - a)
        for i in range(a, end - w + 1, 5) if w >= 12 else ():
            lack = room - float(db((cv[i + w] - cv[i]) / w) - db((cm[i + w] - cm[i]) / w))
            if lack > 0:
                need[i:i + w] = np.maximum(need[i:i + w], min(most, lack))
    from scipy.ndimage import maximum_filter1d
    if swell is not None:
        said = np.zeros(len(Ev))
        for a, b in runs:
            said[a:b] = b - a >= 12
        lack = swell - (lufs(voice) + BOTH - db(np.convolve(Em, np.ones(100) / 100, "same")))
        lack[np.convolve(said, np.ones(100), "same") < 30] = 0
        need = np.maximum(need, maximum_filter1d(np.clip(lack, 0, 14), 101))
    if not need.any():
        return None
    k = np.hanning(33)[1:-1]
    return np.convolve(maximum_filter1d(need, 31), k / k.sum(), "same")


def soften(x, top=8000.0, attack=0.010):
    """a recorded effect under a voice: no click at its first sample, no shrill top, no sub-bass thump"""
    y = sosfilt(butter(2, [45, top], "band", fs=SR, output="sos"), x, axis=0)
    e = np.abs(y) if y.ndim == 1 else np.abs(y).max(axis=1)
    k = max(0, int(np.argmax(e > e.max() * 0.06)) - int(attack * SR)); y[:k] = 0
    n = min(len(y) - k, int(attack * SR)); y[k:k + n] = (y[k:k + n].T * np.linspace(0, 1, n) ** 1.5).T
    return y


NO_FILE = ("silence", "stop")            # words of --music that are no recordings: the music fades out there, the music is cut dead there
FALL, AT_ONCE = .06, .005                # seconds: how a stop falls, how the piece after it comes in
BOTH = 10 * np.log10(2)                  # dB: a voice of one channel plays in two, the loudness of its file counts one


def pieces(music, n, xfade=1.5):
    """--music as a list in the order of the film: [{"file", "at", "off", "lo", "hi", "up", "down", "stop"}], times in samples; up and down are how long it comes and goes.
    A crossfade lies round the second where one piece ends and the next begins, and is never longer than the shorter of the two"""
    S = []
    for m in music or []:
        g = re.fullmatch(r"(.+?)(?:@([\d.]+)(?:\+([\d.]+))?)?", m)       # FILE, FILE@START, FILE@START+OFFSET, silence@START, stop@SECONDS
        S.append((g[1], float(g[2] or 0), float(g[3] or 0)))
    S.sort(key=lambda x: (x[1], x[0] != "stop"))                       # the piece that starts on the second of a stop comes after it
    at = [min(n, int(s[1] * SR)) for s in S] + [n]
    span = [b - a for a, b in zip(at, at[1:])]
    out = []
    for j, (f, _, off) in enumerate(S):
        if f in NO_FILE or not span[j]:
            continue
        fade = lambda a, b: min(int(xfade * SR), span[a], span[b])     # noqa: E731
        up = int(AT_ONCE * SR) if not j or S[j - 1][0] == "stop" else fade(j - 1, j)
        cut = j + 1 < len(S) and S[j + 1][0] == "stop"
        down = 0 if j + 1 == len(S) else int(FALL * SR) if cut else fade(j, j + 1)
        lo = at[j] - (up // 2 if j and S[j - 1][0] != "stop" else 0)
        hi = at[j + 1] + (0 if cut or j + 1 == len(S) else down // 2)
        out.append(dict(file=Path(f), at=at[j], off=off, lo=max(0, lo), hi=min(n, hi), up=min(up, span[j]), down=min(down, span[j]), stop=cut))
    return out


def find_sfx(name, dirs):
    for d in dirs:
        d = Path(d)
        if not d.exists():
            continue
        for ext in AUDIO_EXT:
            f = d / f"{name}{ext}"
            if f.exists():
                return f
    return None


def total_of(a, vo_len):
    if a.total:
        return float(a.total)
    if a.timeline:
        if not Path(a.timeline).is_file():
            raise SystemExit(f"{a.timeline} is not there: --timeline build/timeline.json (step 2 writes it), or --total SECONDS")
        t = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        if t.get("total"):
            return float(t["total"]) - float(t.get("start") or 0.0)
    return vo_len


def heard_only(rows, a):
    """the rows of the recordings this film plays, out of a list that may be a whole library; the voice-over writes its own row. What is wrong is said at once, all of it, not after the work of a minute"""
    cues = [c[0] for c in (getattr(a, "cue_rows", None) or json.loads(Path(a.cues).read_text(encoding="utf-8")))] if a.cues else []
    files = {n: find_sfx(n, a.sfx_dir or []) for n in dict.fromkeys(cues)}
    want = [("voice", a.voice), *(("music", f) for f in (re.split(r"@[\d.]", str(m))[0] for m in a.music or []) if f not in NO_FILE), *(("sfx", f) for f in files.values() if f)]
    if not any(r["role"] == "voice" and Path(r["file"]) == Path(a.voice).resolve() for r in rows):
        rows = [*rows, dict(role="voice", origin="user_supplied", file=str(Path(a.voice).resolve()), source=Path(a.voice).name, credit="voice-over of this film", license="supplied with the brief", sha256=recorded_audio.digest(a.voice))]
    have = {(r["role"], Path(r["file"])): r for r in rows}
    bad = [f"no file in {', '.join(map(str, a.sfx_dir or ['no --sfx-dir']))} for the effects {', '.join(sorted(n for n, f in files.items() if not f))} (run sfx_vary.py first)"] if not all(files.values()) else []
    gone = sorted({Path(f).name for role, f in want if (role, Path(f).resolve()) not in have})
    if gone:
        bad.append(f"{a.audio_sources} has no row (file, credit, source, license) for {', '.join(gone)}")
    if bad:
        sys.exit("NOT MIXED: " + "\n".join(bad))
    return list({k: have[k] for k in ((role, Path(f).resolve()) for role, f in want)}.values())


def cmd_mix(a):
    t0 = time.time()
    say = lambda x: print(f"[{time.time() - t0:5.1f} s] {x}", flush=True)
    a.cue_rows, rattle = calm(a) if a.cues else (None, [])
    sources=heard_only(recorded_audio.load(a.audio_sources), a)
    for x in music_answer.at_the_mix(sources, job_clock.job([a.out])):      # what the finish would refuse is said before the work
        print("STOP AT THE FINISH: " + x, flush=True)
    used=[("voice",a.voice)]
    vo = load(a.voice, wide=False)
    total = total_of(a, len(vo) / SR)
    n = int(round(total * SR))
    vo = np.pad(vo[:n], (0, max(0, n - len(vo))))
    L_vo = lufs(vo)
    _, act, hop = speech_mask(vo)
    talk = smooth_gate(act)                                              # 1 while speaking, 0 in pauses, every 20 ms

    def every(v, i, j, rest=0):
        """a value per 20 ms -> per sample"""
        k = np.arange(i // hop, -(-j // hop))
        x = np.full(len(k), rest, v.dtype)
        x[k < len(v)] = v[k[k < len(v)]]
        return np.repeat(x, hop)[i - i // hop * hop:][:j - i]
    say(f"1/5 voice read, {total:.0f} s of film")
    # ---- music: tracks at their start times, equal-power crossfades, levelled, never looped
    specs = pieces(a.music, n, a.xfade)
    stops = [q["hi"] for q in specs if q["stop"]]
    if a.under is None:
        a.under, why = sound_dna.under(a.out)
        if specs:
            print(f"--under {a.under:g}: {why}")
    if a.gap_lift is None:                                               # music that is cut on the word does not swell in every breath, and louder music has less room to
        a.gap_lift = 0.0 if stops else 5.0 if a.under >= 19 else 2.0
    used.extend(("music", q["file"]) for q in specs)

    def track(j):
        q = specs[j]
        f, off, lo, hi, up, down = (q[k] for k in ("file", "off", "lo", "hi", "up", "down"))
        for secs in (off + (hi - lo) / SR + 20, None):                   # the whole track only when a long silence opens it
            tr = load(f, 2, wide=False, secs=secs)
            edge = side(lambda i, k: (lambda q: (i + int(q[0]), i + int(q[-1])) if len(q) else None)(np.flatnonzero(np.abs(tr[i:k]).max(axis=1) > 1e-3)), len(tr))
            loud = [q for q in edge if q]
            s0 = max(int(off * SR), loud[0][0] if loud else 0)
            if loud and s0 + hi - lo <= len(tr):
                break
        seg = tr[s0: s0 + hi - lo].copy()
        if len(seg) < hi - lo:
            raise SystemExit(f"{f.name} has {len(seg) / SR:.0f} s from {s0 / SR:.0f} s on, its span needs {(hi - lo) / SR:.0f} s: pick a longer "
                             "track, start less far inside it, or end it with stop@SECONDS or silence@START (music is never looped)")
        note = ""
        if loud and s0 + hi - lo - loud[-1][1] > SR:
            note = f"NOTE {f.name} ends {(s0 + hi - lo - loud[-1][1]) / SR:.1f} s before its span does: that part of the film has no music"
        seg = level_steady(seg)
        if up:
            seg[:up] *= (np.sin(np.linspace(0, np.pi / 2, up)) ** 2)[:, None]
        if down:
            seg[-down:] *= (np.cos(np.linspace(0, np.pi / 2, down)) ** 2)[:, None]
        return lo, hi, seg, note

    music, bed = np.zeros((n, 2), np.float32), np.zeros(n, bool)
    todo, readers = list(range(len(specs))), max(2, min(4, priority.jobs()))
    with ThreadPoolExecutor(readers) as ex:
        for k in range(0, len(todo), readers):                           # a few at a time: a decoded track is 90 MB
            for lo, hi, seg, note in ex.map(track, todo[k:k + readers]):
                music[lo:hi] += seg
                bed[lo:hi] = True
                if note:
                    print(note)
    if specs:
        if a.dip > 0:                                                    # 1-4 kHz dip under speech
            sos = butter(2, [1000, 4000], btype="bandpass", fs=SR, output="sos")
            before = {i: music[max(0, i - WARM):i].copy() for i in range(0, n, BLOCK)}      # the filter starts on what is not changed yet

        def ride(i, j):
            gate = every(talk, i, j)
            x = music[i:j] * (10 ** (a.gap_lift * (1 - gate) / 20))[:, None]                # higher in the pauses
            if a.dip > 0:
                w = before[i]
                k = i - len(w)
                w = np.concatenate([w * (10 ** (a.gap_lift * (1 - every(talk, k, i)) / 20))[:, None], x])
                x -= sosfilt(sos, w, axis=0)[i - k:] * ((1 - 10 ** (-a.dip / 20)) * gate)[:, None]
            music[i:j] = x
        side(ride, n)
        fi = int((AT_ONCE if stops else 1.5) * SR)                         # a film whose music is cut on the word begins with it, too
        music[:fi] *= np.linspace(0, 1, fi)[:min(fi, n), None]
        sp = every(act & (talk > 0.9), 0, n) & bed                       # where a silence was asked for there is nothing to level
        L_mu_sp = lufs(*picked(music, sp)) if sp.any() else lufs(music)
        L_vo_sp = lufs(*picked(vo, sp)) if sp.any() else L_vo
        music *= 10 ** (((L_vo_sp - a.under) - L_mu_sp) / 20)              # exactly --under dB under the voice
        dip = soft_words(vo, music, a.margin + 1.5, swell=12.5)
        if dip is not None:
            def under_them(i, j):
                music[i:j] *= (10 ** (-np.interp(np.arange(i, j) / STEP, np.arange(len(dip)) + .5, dip) / 20))[:, None].astype(np.float32)
            side(under_them, n)
        said = np.flatnonzero(np.abs(vo) > 0.01)
        if a.end_lift and len(said):                                     # the last word is over: the music carries the ending
            k = int(said[-1])
            up = np.clip((np.arange(k, n) - k - 0.05 * SR) / (0.9 * SR), 0, 1)
            music[k:] *= (10 ** (a.end_lift * (1 - np.cos(np.pi * up)) / 2 / 20))[:, None]
        del said
    if stops and a.room_answer is not None:
        room_answer(music, stops, a.room_answer)
    say(f"2/5 {len(specs)} piece{'s' * (len(specs) != 1)} of music levelled and set under the voice" + (f", {len(stops)} cut dead" if stops else "") if specs else "2/5 no music in this film")
    # ---- effects: each hit's loudest 400 ms set relative to the voice
    fx = np.zeros((n, 2), np.float32)
    placed, missing = 0, set()
    gains = json.loads(Path(a.sfx_gain).read_text(encoding="utf-8")) if a.sfx_gain else {}
    if a.cues:
        cues, files = a.cue_rows, {}
        for name in dict.fromkeys(c[0] for c in cues):
            files[name] = find_sfx(name, a.sfx_dir or [])
            if files[name]:
                used.append(("sfx",files[name]))
            else:
                missing.add(name)
        got = [k for k, v in files.items() if v]
        with ThreadPoolExecutor(readers) as ex:
            cache = dict(zip(got, ex.map(lambda k: soften(load(files[k], 2)), got)))
        for c in cues:
            name, t, dur, vol = (list(c) + [None, None])[:4]
            pan = next((x for x in c[4:] if isinstance(x, (int, float))), 0)       # the words beside it say what the eye sees
            if name in missing:
                continue
            x = cache[name]
            if dur:
                x = x[: int(float(dur) * SR)].copy()
                tl_ = min(len(x), int(0.05 * SR))
                if tl_:
                    x[-tl_:] *= np.linspace(1, 0, tl_)[:, None]
            if len(x) < int(0.05 * SR):
                continue
            _, mom = win_loud(x, 0.4)
            peak_l = float(mom.max()) - BOTH                               # counted as the voice is: one channel
            v = float(vol) if vol is not None else 0.5
            want = L_vo - a.sfx_under + 10 * np.log10(max(v, 1e-3) / 0.5) + float(gains.get(name, 0.0))
            want = min(want, L_vo - a.sfx_gap - 1.5)                       # the loudest hit of the film stays a detail
            x = x * 10 ** ((want - peak_l) / 20)
            if pan:                                                        # as loud as in the middle, moved to one side
                w = (np.clip(float(pan), -1, 1) + 1) * np.pi / 4
                x = x * (np.sqrt(2) * np.array([np.cos(w), np.sin(w)]))
            i0 = int(max(0.0, float(t)) * SR)
            i1 = min(n, i0 + len(x))
            if i1 > i0:
                fx[i0:i1] += x[: i1 - i0]
                placed += 1
        cache = None
    if missing:
        sys.exit(f"missing recorded effects: {sorted(missing)}")
    recorded_audio.ensure_used(sources,used)
    say(f"3/5 {placed} effects placed")
    # ---- ending: everything fades to silence, then black / silence
    f1 = max(0, n - int(a.black * SR))
    f0 = max(0, f1 - int(a.fade * SR))
    tail = np.concatenate([np.cos(np.linspace(0, np.pi / 2, f1 - f0)) ** 2, np.zeros(n - f1)]).astype(np.float32)[:, None]
    music[f0:] *= tail
    vo[f0:] *= tail[:, 0]
    fx[f0:] *= tail
    # the limiter only catches stray peaks: if it would work on more than --max-limited of the samples, the gain into
    # it is lowered (0.5 dB steps, at most --max-drop dB under --target) instead of squashing the voice
    bus = lambda i, j: music[i:j] + fx[i:j] + vo[i:j][:, None]           # nothing of the master is kept but its gain
    E0, ceil, target = energy(bus, n), a.tp - 0.3, a.target
    up = lambda L: 10 ** ((target - L) / 20)
    pk0 = peaks(bus, n, scale=up(gated(E0, n)))
    while True:                                                          # the first pass alone tells whether a target is too loud
        g_total = up(gated(E0, n))
        gain, limited = ducking(pk0, ceil, g_total)
        if limited <= a.max_limited or target <= a.target - a.max_drop + 1e-6:
            G = np.empty(n, np.float32)

            def first(i, j):
                G[i:j] = gain(i, j)
            side(first, n)

            def press(ceil, g_total, limited):
                """one more pass: back to the target, and under the ceiling again"""
                g = up(gated(energy(out, n), n))
                gain, frac = ducking(peaks(out, n, g), ceil, g)

                def more(i, j):
                    G[i:j] *= gain(i, j)
                side(more, n)
                return g_total * g, max(limited, frac)
            for _ in range(2):
                out = lambda i, j, s=np.float32(g_total): bus(i, j) * (s * G[i:j])[:, None]
                g_total, limited = press(ceil, g_total, limited)
            out = lambda i, j, s=np.float32(g_total): bus(i, j) * (s * G[i:j])[:, None]
            E = energy(out, n)
            g = up(gated(E, n))
            g_total *= g
            pk = peaks(out, n, g)
            loud, top, touched = gated(E, n, g), 20 * np.log10(float(pk.max()) * g + 1e-12), False
            if top > a.tp - 0.1:
                touched = True
                gain, frac = ducking(pk, ceil, g)

                def last(i, j):
                    G[i:j] *= gain(i, j)
                side(last, n)
                limited = max(limited, frac)
            if limited <= a.max_limited or target <= a.target - a.max_drop + 1e-6:
                break
        target -= 0.5
    pk0 = pk = None
    mix = lambda i, j, s=np.float32(g_total): bus(i, j) * (s * G[i:j])[:, None]
    if touched:
        loud, top = lufs(mix, n), 20 * np.log10(float(peaks(mix, n).max()) + 1e-12)
    if target < a.target:
        print(f"master: {a.target:.1f} LUFS needed the limiter on too many samples; delivered at {target:.1f} LUFS "
              f"(limiter on {limited * 100:.2f} %)")
    say("4/5 loudness and peaks of the master set")
    jobs = [(a.out, mix, True, 2)]
    if a.stems:
        s, sd = np.float32(g_total), Path(a.stems)
        jobs += [(sd / "voice.wav", lambda i, j: vo[i:j] * s, False, 1), (sd / "music_ducked.wav", lambda i, j: music[i:j] * s, False, 2),
                 (sd / "sfx.wav", lambda i, j: fx[i:j] * s, False, 2)]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda q: write(q[0], q[1], q[2], n, q[3]), jobs))
    if a.stems and a.cues:                                                # what is really heard: `check` reads it
        (Path(a.stems) / "cues.json").write_text(json.dumps(a.cue_rows), encoding="utf-8")
    stats, problems = balance(vo, music, fx, a.margin, a.music_gap, a.sfx_gap)
    if problems or rattle:                             # no receipt: finish_film.py takes no mix that covers the voice
        recorded_audio.receipt(a.out).unlink(missing_ok=True)
    else:
        recorded_audio.record(a.out,sources)
    say(f"5/5 written{' with its stems' if a.stems else ''}, and measured against the voice")
    # ---- report (the ending is faded: it is left out)
    here = np.zeros(n, bool)
    here[:f0 + int(np.count_nonzero(tail[:f1 - f0] > 0.99))] = True
    if specs:
        here &= bed
    sp = every(act & (talk > 0.9), 0, n) & here
    pa = every(~act & (talk < 0.1), 0, n, True) & here
    pa[:int(1.5 * SR)] = False                         # the music's own fade-in is not a pause
    msg = f"voice {L_vo:.1f} LUFS"
    if specs:
        msg += (f"; music {lufs(*picked(vo, sp)) - lufs(*picked(music, sp)):.1f} dB under the voice while it speaks, "
                + (f"{L_vo - lufs(*picked(music, pa)):.1f} dB under its level in the pauses" if pa.sum() >= 0.4 * SR
                   else "no pause over 1 s to measure the lift in"))
    if placed:
        msg += f"; effects {L_vo + BOTH - lufs(*picked(fx, np.abs(fx).max(axis=1) > 1e-6)):.1f} dB under the voice where they play ({placed} hits)"
    print(msg)
    print(f"ending: fade {f0 / SR:.2f}-{f1 / SR:.2f} s, silence to {n / SR:.2f} s")
    print(f"-> {a.out}: {n / SR:.3f} s, {loud:.2f} LUFS, true peak {top:.2f} dBTP, limiter active on {limited * 100:.2f} % of samples"
          + (f"; stems in {a.stems}" if a.stems else ""))
    say_balance(stats, problems)
    bed[f0:] = False                                                     # the ending fades on purpose
    N = sound_dna.of_mix(vo[:f1], music[:f1], fx[:f1], bed[:f1], a.cue_rows or [])
    if N:
        N["budget"] = common_ground.budget(a.cue_rows or [], f1 / SR)
        Path(f"{a.out}.sound.json").write_text(json.dumps(dict(N, has_music=bool(specs)), indent=1), encoding="utf-8")
        print("\n".join(common_ground.budget_lines(a.cue_rows or [], f1 / SR, sound_dna.shared(a.out))))
        near, far = sound_dna.compare(N, sound_dna.kit(a.out), bool(specs))
        if near or far:
            print("\n".join(["sound, ours beside the channel:"] + ["  " + x for x in near] + ["  FAR OFF " + x for x in far]))
    if problems:
        sys.exit("the music or an effect covers the voice: no receipt written, so the finish refuses this mix. Lower the cue "
                 "(its volume, --sfx-gain, --sfx-under) or the music (--under) at the seconds above and mix again")
    if rattle:
        sys.exit("the sounds rattle: no receipt written, so the finish refuses this mix (rule R38).\n" + "\n".join("STOP " + x for x in rattle))


def room_answer(music, stops, under=12.0):
    """a dead stop in a dry mix can sound like a fault: the room answers for a moment. Made of the last third of a second of the music itself, `under` dB below it and gone after half a second,
    so that it still falls 20 dB in 0.2 s and stays a dead stop"""
    n, k = len(music), int(.35 * SR)
    t = np.arange(int(.6 * SR)) / SR
    R = np.random.default_rng(7).standard_normal((len(t), 2)) * np.exp(-t / .15)[:, None]
    sos = butter(2, [180, 3800], btype="bandpass", fs=SR, output="sos")
    for s in stops:
        z = min(n, s + len(t))
        e = music[max(0, s - int(.06 * SR) - k):max(0, s - int(.06 * SR))].astype(np.float64)
        if len(e) < k or z - s < SR // 10 or np.abs(music[s + SR // 50:s + SR // 5]).max(initial=0) > 1e-3:       # the next piece is there already: nothing to answer
            continue
        w = np.stack([np.fft.irfft(np.fft.rfft(e[:, c], k + len(t)) * np.fft.rfft(R[:, c], k + len(t)))[k - 1:][:len(t)] for c in (0, 1)], 1)
        w = sosfilt(sos, w, axis=0)
        w *= np.sqrt((e ** 2).mean()) * 10 ** (-under / 20) / (np.sqrt((w[:SR // 10] ** 2).mean()) + 1e-9)
        w[-SR // 20:] *= np.linspace(1, 0, SR // 20 + (1 if SR % 20 else 0))[:, None]
        music[s:z] += w[:z - s].astype(music.dtype)


def lengths(dirs):
    """seconds of a recording by its name, for a cue that does not say how long it is"""
    known = {}

    def one(name):
        if name not in known:
            f = find_sfx(name, dirs or [])
            r = run_low(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]).stdout if f else b""
            known[name] = float(r) if re.match(rb"[\d.]+\s*$", r or b"") else None
        return known[name]
    return one


def calm(a):
    """the cues of the mix without their runs (rule R38) -> (cues, what still stops); says what it took out"""
    cues, ref = sound_runs.listed(json.loads(Path(a.cues).read_text(encoding="utf-8"))), sound_runs.channel(a.out)
    size = lengths(a.sfx_dir)
    if a.thin_runs:
        cues, said = sound_runs.thin(cues, size)
        for x in said:
            print("thinned: " + x)
    stop, look = sound_runs.judge(cues, ref, size)
    for x in look:
        print("look: " + x)
    for x in stop:
        print("STOP AT THE FINISH: " + x, flush=True)
    return cues, stop


def cmd_runs(a):
    cues, size = sound_runs.listed(json.loads(Path(a.cues).read_text(encoding="utf-8"))), lengths(a.sfx_dir)
    stop, look = sound_runs.judge(cues, sound_runs.channel(a.cues), size)
    print("\n".join([f"STOP {x}" for x in stop] + [f"look: {x}" for x in look]) or f"OK: {len(cues)} cues, nothing rattles")
    if a.out:
        cues, said = sound_runs.thin(cues, size)
        Path(a.out).write_text(json.dumps(cues), encoding="utf-8")
        print("\n".join([f"thinned: {x}" for x in said] + [f"-> {a.out}: {len(cues)} cues"]))
    sys.exit(1 if stop else 0)


# ----------------------------------------------------------------------------------------------- balance
def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def balance(voice, music, sfx, margin=4.0, music_gap=15.0, sfx_gap=12.0, swell_gap=11.0):
    """the voice against music + effects over the whole film -> (stats, problems [{start, end, what, db, need}])"""
    n = max(len(x) for x in (voice, music, sfx))

    def frames(x):                                                       # 10 ms frames of K-weighted power
        E = energy(x)[: len(x) // STEP]
        p = np.zeros(n // STEP)
        p[: len(E)] = E / STEP * (2 if x.ndim == 1 else 1)               # a mono stem plays in both channels
        return p

    def db(p):
        return -0.691 + 10 * np.log10(np.maximum(p, 0) + 1e-12)

    pv, pm, ps = frames(voice), frames(music), frames(sfx)
    level = lufs(voice) + (10 * np.log10(2) if voice.ndim == 1 else 0)
    if level < -60:
        raise SystemExit("the voice stem is silent: nothing to compare with")
    on = db(np.convolve(pv, np.ones(5) / 5, "same")) > level - 18
    edge = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    runs = []
    for a, b in zip(edge[::2], edge[1::2]):
        if runs and a - runs[-1][1] <= 8:                                # 80 ms inside a word is not a pause
            runs[-1][1] = int(b)
        else:
            runs.append([int(a), int(b)])
    runs = [r for r in runs if r[1] - r[0] >= 12]
    spoken = np.zeros(len(pv), bool)
    for a, b in runs:
        spoken[a:b] = True
    cv, cm, cs = (np.r_[0, np.cumsum(p)] for p in (pv, pm, ps))
    hits, words = [], []

    def blame(m, s):
        return "music" if m > s + 3 else "effect" if s > m + 3 else "music and effect"

    for a, b in runs:                                                    # 1. every 0.4 s of speech (a short word: its length)
        w = min(40, b - a)
        for i in range(a, b - w + 1, 5):
            v, m, s = ((c[i + w] - c[i]) / w for c in (cv, cm, cs))
            gap = float(db(v) - db(m + s))
            words.append((gap, i / 100))
            if gap < margin:
                hits.append((i / 100, (i + w) / 100, blame(db(m), db(s)), "over a word", gap, margin))
    k = np.ones(500)                                                     # 2. music alone, 5 s of film, spoken frames only
    share = np.convolve(spoken, k, "same") if len(pv) >= 500 else np.full(len(pv), float(spoken.sum()))
    sums = [np.convolve(p * spoken, k, "same") if len(pv) >= 500 else np.full(len(pv), (p * spoken).sum()) for p in (pv, pm)]
    ok = np.flatnonzero(spoken & (share >= min(125, spoken.sum())))
    bed = db(sums[0][ok] / share[ok]) - db(sums[1][ok] / share[ok])
    for i, g in zip(ok, bed):
        if g < music_gap:
            hits.append((i / 100, (i + 1) / 100, "music", "under speech", float(g), music_gap))
    swell = np.convolve(pm, np.ones(100) / 100, "same")                  # 2b. a swell: one second of music against the usual voice, wherever somebody speaks within that second
    near = np.convolve(spoken, np.ones(100), "same") >= 30
    rise = level - db(swell)
    for i in np.flatnonzero(near & (rise < swell_gap))[::5]:
        hits.append((max(0, i - 50) / 100, (i + 50) / 100, "music", "swells up beside the voice", float(rise[i]), swell_gap))
    quiet = []                                                           # 3. where nobody speaks
    free = np.r_[0, np.cumsum(spoken)]
    for i in range(0, len(pv) - 40 + 1, 10):
        if free[i + 40] == free[i]:
            m, s = (cm[i + 40] - cm[i]) / 40, (cs[i + 40] - cs[i]) / 40
            gap = float(level - db(m + s))
            quiet.append((gap, i / 100))
            if gap < margin:
                hits.append((i / 100, (i + 40) / 100, blame(db(m), db(s)), "in a pause", gap, margin))
    at = np.arange(0, len(pv) - 40 + 1, 5)                               # 4. an effect by itself, spoken or not
    gaps = level - db((cs[at + 40] - cs[at]) / 40)
    loudest = min((99.0, 0.0), (float(gaps.min()), float(at[gaps.argmin()] / 100))) if len(at) else (99.0, 0.0)
    hits += [(i / 100, (i + 40) / 100, "effect", "too loud by itself", float(g), sfx_gap) for i, g in zip(at.tolist(), gaps) if g < sfx_gap]
    problems = []
    for where in ("over a word", "under speech", "swells up beside the voice", "in a pause", "too loud by itself"):
        rows = sorted(h for h in hits if h[3] == where)
        for a, b, who, _, g, need in rows:
            last = problems[-1] if problems and problems[-1]["where"] == where else None
            if last and a - last["end"] <= (1.5 if where == "under speech" else 0.5):
                last["end"] = max(last["end"], b)
                if g < last["db"]:
                    last.update(db=g, what=who)
            else:
                problems.append(dict(start=a, end=b, where=where, what=who, db=g, need=need))
    problems.sort(key=lambda p: p["start"])
    stats = dict(voice_lufs=round(level, 1), spoken_pct=round(100 * spoken.mean(), 1), margin=margin, music_gap=music_gap, sfx_gap=sfx_gap, sfx_loudest_db=round(loudest[0], 1), sfx_loudest_at=loudest[1])
    if words:
        stats.update(median_db=round(float(np.median([g for g, _ in words])), 1), tightest_db=round(min(words)[0], 1), tightest_at=min(words)[1])
    if len(ok):
        stats.update(music_median_db=round(float(np.median(bed)), 1), music_tightest_db=round(float(bed.min()), 1),
                     music_tightest_at=float(ok[bed.argmin()] / 100))
    if quiet:
        stats.update(pause_tightest_db=round(min(quiet)[0], 1), pause_tightest_at=min(quiet)[1])
    return stats, [dict(p, start=round(p["start"], 2), end=round(p["end"], 2), db=round(p["db"], 1)) for p in problems]


def say_balance(stats, problems):
    s = stats
    print(f"balance: voice {s['voice_lufs']} LUFS, speaking {s['spoken_pct']} % of the time")
    if "median_db" in s:
        print(f"  words above music + effects: median {s['median_db']} dB, tightest {s['tightest_db']} dB at {clock(s['tightest_at'])} (needs {s['margin']:g})")
    if "music_median_db" in s:
        print(f"  music under speech, 5 s at a time: median {s['music_median_db']} dB, tightest {s['music_tightest_db']} dB at "
              f"{clock(s['music_tightest_at'])} (needs {s['music_gap']:g})")
    if "pause_tightest_db" in s:
        print(f"  where nobody speaks: loudest moment {s['pause_tightest_db']} dB under the voice at {clock(s['pause_tightest_at'])} (needs {s['margin']:g})")
    print(f"  loudest effect: {s['sfx_loudest_db']} dB under the voice at {clock(s['sfx_loudest_at'])} (needs {s['sfx_gap']:g})")
    for p in problems:
        side = f"voice only {p['db']:.1f} dB above" if p["db"] >= 0 else f"{-p['db']:.1f} dB LOUDER than the voice"
        print(f"  FAIL {clock(p['start'])}-{clock(p['end'])} {p['what']} {p['where']}: {side}, needs {p['need']:g}")
    print(f"balance: {'FAIL, ' + str(len(problems)) + ' place(s)' if problems else 'PASS'}")


def cmd_check(a):
    d = Path(a.stems)
    names = ("voice.wav", "music_ducked.wav", "sfx.wav")
    gone = [f for f in names if not (d / f).is_file()]
    if gone:
        raise SystemExit(f"{d} has no {', '.join(gone)}: mix with --stems {a.stems} (it writes the three stems of one mix)")
    def stem(f):                                       # ffmpeg takes 3 dB off a mono file it spreads over two channels
        p = run_low(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels", "-of", "csv=p=0", str(f)])
        return load(f, 1 if p.stdout.decode().strip().strip(",") == "1" else 2, wide=False)
    with ThreadPoolExecutor(3) as ex:
        v, m, s = ex.map(lambda f: stem(d / f), names)
    if max(map(len, (v, m, s))) - min(map(len, (v, m, s))) > SR // 2:
        raise SystemExit("the stems differ in length by more than 0.5 s: they are not from one mix")
    stats, problems = balance(v, m, s, a.margin, a.music_gap, a.sfx_gap)
    say_balance(stats, problems)
    f, rattle = Path(a.cues) if a.cues else d / "cues.json", []
    if f.is_file():
        rattle, look = sound_runs.judge(json.loads(f.read_text(encoding="utf-8")), sound_runs.channel(f), lengths(a.sfx_dir))
        print("\n".join([f"STOP {x}" for x in rattle] + [f"look: {x}" for x in look]) or "rattle: PASS")
    else:
        print("rattle: not checked, no cues.json beside the stems (an older mix): --cues audio/cues.json")
    if a.out:
        Path(a.out).write_text(json.dumps(dict(ok=not problems and not rattle, **stats, problems=problems, rattle=rattle), indent=1), encoding="utf-8")
    if problems or rattle:
        sys.exit(1)


# ----------------------------------------------------------------------------------------------- report
def cmd_report(a):
    x = load(a.file, 2, wide=False)
    chapters = None
    if a.timeline:
        t = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        chapters = t.get("chapters")
    print(f"{Path(a.file).name}: {len(x) / SR:.2f} s, {lufs(x):.2f} LUFS integrated, true peak {true_peak(x):.2f} dBTP")
    if a.voice:
        v = load(a.voice)
        film, tab = section_table(v, chapters)
        print(f"voice {film:.2f} LUFS; sections: " + ", ".join(f"{r['start']:.0f}s {r['dev']:+.2f}" for r in tab)
              + f"  -> {sum(1 for r in tab if abs(r['dev']) > 2)} beyond +-2 LU")
        if a.music:
            m = load(a.music, 2, wide=False)
            n = min(len(v), len(m))
            mask, _, _ = speech_mask(v[:n])
            gaps = []
            for s in range(0, n - 10 * SR, 10 * SR):
                sl = slice(s, s + 10 * SR)
                mk = mask[sl]
                if mk.mean() < 0.3:
                    continue
                gaps.append(lufs(v[sl][mk]) - lufs(m[sl][mk]))
            if gaps:
                g = np.array(gaps)
                print(f"music under the voice (10 s blocks while speaking): median {np.median(g):.1f} dB, "
                      f"range {g.min():.1f}..{g.max():.1f}, blocks > 3 dB off the median: {(np.abs(g - np.median(g)) > 3).sum()}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("voice")
    v.add_argument("layout", nargs="?")
    v.add_argument("--in", dest="inp")
    v.add_argument("--out", required=True)
    v.add_argument("--target", type=float, default=-20.0)
    v.add_argument("--max-gain", type=float, default=6.0)
    v.add_argument("--total", type=float)
    v.add_argument("--no-leveller", action="store_true")
    m = sub.add_parser("mix")
    m.add_argument("--audio-sources",required=True,help="credited raw assets, see references/recorded-audio.md")
    m.add_argument("--voice", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--music", action="append", help="FILE, FILE@START (film s), FILE@START+OFFSET (s inside the track), silence@START (fades out) or stop@SECONDS (cut dead); repeat")
    m.add_argument("--under", type=float, help="music dB under the voice while it speaks (default: the kit's own level, else 19)")
    m.add_argument("--room-answer", type=float, nargs="?", const=12.0, metavar="DB", help="after a stop@ the room answers for half a second, DB (12) under the music")
    m.add_argument("--gap-lift", type=float, help="music dB higher in the pauses (default 5; 2 when --under is less than 19; 0 in a film with stops)")
    m.add_argument("--end-lift", type=float, default=7.0, help="music dB higher after the last word, over the ending")
    m.add_argument("--dip", type=float, default=0.0, help="dB taken out of 1-4 kHz under speech")
    m.add_argument("--xfade", type=float, default=1.5)
    m.add_argument("--cues")
    m.add_argument("--sfx-dir", action="append")
    m.add_argument("--sfx-under", type=float, default=18.0, help="a hit's loudest 400 ms, dB under the voice (at vol 0.5)")
    m.add_argument("--sfx-gain")
    m.add_argument("--thin-runs", action=argparse.BooleanOptionalAction, default=True, help="thin many hits in one go by itself (rule R38)")
    m.add_argument("--total", type=float)
    m.add_argument("--timeline", help="hf_build.py's timeline.json (its total)")
    m.add_argument("--fade", type=float, default=3.5)
    m.add_argument("--black", type=float, default=1.0)
    m.add_argument("--target", type=float, default=-16.0)
    m.add_argument("--tp", type=float, default=-1.0)
    m.add_argument("--max-limited", type=float, default=0.02, help="largest share of samples the limiter may touch (default 2 %%)")
    m.add_argument("--max-drop", type=float, default=3.0, help="how far under --target the master may go to respect --max-limited")
    m.add_argument("--stems")
    c = sub.add_parser("check")
    c.add_argument("stems", help="folder with voice.wav, music_ducked.wav and sfx.wav of one mix")
    c.add_argument("--out", help="write the numbers and the failing seconds as JSON")
    c.add_argument("--cues", help="the cues of an older mix, for its rattle")
    c.add_argument("--sfx-dir", action="append")
    q = sub.add_parser("runs")
    q.add_argument("cues")
    q.add_argument("--sfx-dir", action="append")
    q.add_argument("--out", help="write the thinned cues")
    for q in (m, c):
        q.add_argument("--margin", type=float, default=4.0, help="dB the voice must be above music + effects at every moment")
        q.add_argument("--music-gap", type=float, default=15.0, help="dB the music must be under the voice over 5 s of speech")
        q.add_argument("--sfx-gap", type=float, default=12.0, help="dB the loudest effect of the film must be under the voice")
    sub.add_parser("music", help="see lib/music_fit.py")
    r = sub.add_parser("report")
    r.add_argument("file")
    r.add_argument("--voice")
    r.add_argument("--music")
    r.add_argument("--timeline")
    a = ap.parse_args()
    low_priority()
    if a.cmd == "voice":
        if not a.layout and not a.inp:
            ap.error("voice needs LAYOUT.json or --in")
        cmd_voice(a)
    elif a.cmd == "mix":
        cmd_mix(a)
    elif a.cmd == "check":
        cmd_check(a)
    elif a.cmd == "runs":
        cmd_runs(a)
    else:
        cmd_report(a)


if __name__ == "__main__":
    main()
