#!/usr/bin/env python3
"""
mix_audio.py - the soundtrack as its own step: a levelled voice, music set relative to the voice, sound effects under
it, one loudness target, and the ending faded with the picture (gate rows 23 and 24, the SFX and ending rules).

    python mix_audio.py voice LAYOUT.json --out voice.wav [--target -20] [--max-gain 6] [--no-leveller]
    python mix_audio.py voice --in VO.wav --out voice.wav [...]                  (one file: gain + leveller only)
    python mix_audio.py mix --voice voice.wav --audio-sources SOURCES.json --out mix.wav
                        [--music A.mp3 --music B.mp3@121.4 --music C.mp3@180+42 --music silence@201 ...]
                        [--under 19] [--gap-lift 5] [--dip 0] [--xfade 1.5]
                        [--cues sfx_cues.json --sfx-dir DIR [--sfx-dir DIR2]] [--sfx-under 14] [--sfx-gain gains.json]
                        [--total S | --timeline timeline.json] [--fade 3.5] [--black 1.0]
                        [--target -16] [--tp -1] [--stems DIR]
    python mix_audio.py check STEMS_DIR [--margin 4] [--music-gap 15] [--out balance.json]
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
        skipped), silence@START leaves the film without music until the next --music (a stop on purpose) (a track shorter than its span fails: pick a longer one). Set RELATIVE to
        the measured voice: --under dB under the voice while it speaks (default 19, the gate wants 18-22), --gap-lift
        dB higher in the pauses (default 5), --dip dB taken out of 1-4 kHz under speech (optional, 2-3 dB).
        sources (required): SOURCES.json lists every voice, music and effect file that is heard, one row each:
        [{"role": "music", "origin": "library", "file": "A.mp3", "credit": "...", "source": "https://...", "license": "..."}]
        (role voice | music | sfx, origin library | user_supplied | artist_release; paths from the folder of the JSON;
        sfx_vary.py --sources writes the rows of the effects)
        sfx: sfx_cues.json from hf_build.py ([name, t, dur, vol] in film seconds; name = a file stem found in the
        --sfx-dir folders: real recordings, never synthesized). Each hit's loudest 400 ms is set to --sfx-under dB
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
check   is the voice clearly above music plus effects over the whole film? Reads voice.wav, music_ducked.wav and sfx.wav of one
        mix (K-weighted, a mono stem counts in both channels). Three limits, each miss named with its seconds, exit 1:
          1. every 0.4 s of speech: the voice --margin dB (4) above music and effects together. Windows lie inside the
             spoken stretches, soft words included (down to 18 dB under the voice's level), so a pause is no false alarm,
          2. every 5 s: the music alone --music-gap dB (15, as in qa_gate.py) under the voice while it speaks,
          3. where nobody speaks: music and effects still --margin dB under the voice's usual level.
music   which track carries a voice and sounds like the channel's bed: see lib/music_fit.py. Exit 1 when no track fits.
report  integrated loudness, true peak, short-term loudness per chapter / 30 s section, and with stems the
        music-to-voice gap per 10 s block (the qa_gate rows).

numpy + scipy + ffmpeg (decode / encode only). Light, but run it at low priority anyway (it is, on Windows).
"""
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402
_sys.path.insert(0, str(_Path(__file__).resolve().parent / "lib"))   # helper modules live in scripts/lib
import recorded_audio
import frontdoor  # noqa: E402  (shared CPU priority + sub-commands)
if __name__ == "__main__":
    frontdoor.start("mix_audio.py")
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, lfilter, resample_poly, sosfilt
from priority import apply as lower_self, run as run_low  # noqa: E402  (shared priority: below normal, unthrottled)

SR = 48000
AUDIO_EXT = (".wav", ".flac", ".mp3", ".m4a", ".ogg", ".aac", ".opus")


def low_priority():
    lower_self()


def load(path, ch=1):
    p = run_low(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    if p.returncode:
        raise SystemExit(f"cannot decode {path}: {p.stderr.decode(errors='replace')[-300:]}")
    x = np.frombuffer(p.stdout, np.float32).astype(np.float64)
    return x.reshape(-1, ch) if ch > 1 else x


def write(path, x, master=False):
    """the master as 24-bit PCM; the voice and the stems as 32-bit float (their peaks may pass 0 dBFS before the
    master's limiter, and must not be clipped)"""
    x = np.asarray(x)
    ch = 1 if x.ndim == 1 else x.shape[1]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if master:
        pcm = (np.clip(x, -1, 1) * 8388607).astype("<i4")
        b, fmt, codec = pcm.view(np.uint8).reshape(-1, 4)[:, :3].tobytes(), "s24le", "pcm_s24le"
    else:
        b, fmt, codec = x.astype("<f4").tobytes(), "f32le", "pcm_f32le"
    run_low(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", fmt, "-ar", str(SR), "-ac", str(ch), "-i", "-", "-c:a", codec,
             str(path)], input=b, check=True)


# ----------------------------------------------------------------------------------------------- BS.1770
def kw(x):
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)


def power(x):
    y = kw(np.asarray(x, np.float64))
    return (y ** 2).sum(axis=1) if y.ndim == 2 else y ** 2


def lufs(x):
    """integrated loudness, ITU BS.1770-4 gated (mono or stereo); -99 for silence"""
    p = power(x)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    if len(p) < blk:
        return -99.0
    c = np.concatenate([[0.0], np.cumsum(p)])
    idx = np.arange(0, len(p) - blk + 1, hop)
    ms = (c[idx + blk] - c[idx]) / blk
    g = ms[-0.691 + 10 * np.log10(ms + 1e-15) > -70]
    if not len(g):
        return -99.0
    rel = -0.691 + 10 * np.log10(g.mean() + 1e-15) - 10
    g2 = g[-0.691 + 10 * np.log10(g + 1e-15) > rel]
    return float(-0.691 + 10 * np.log10(g2.mean() + 1e-15)) if len(g2) else -99.0


def win_loud(x, win, hop=0.1):
    """loudness of a centred sliding window every hop s -> (times, LUFS)"""
    p = power(x)
    c = np.concatenate([[0.0], np.cumsum(p)])
    w, h = int(win * SR), int(hop * SR)
    ce = np.arange(0, len(p), h)
    lo, hi = np.clip(ce - w // 2, 0, len(p)), np.clip(ce + w // 2, 0, len(p))
    return ce / SR, -0.691 + 10 * np.log10((c[hi] - c[lo]) / np.maximum(hi - lo, 1) + 1e-15)


def true_peak(x):
    return float(20 * np.log10(np.abs(resample_poly(x, 4, 1, axis=0)).max() + 1e-12))


def limit(x, ceil_db):
    """look-ahead true-peak limiter (4x oversampled peaks, 1.5 ms look-ahead, 80 ms release)"""
    from scipy.ndimage import minimum_filter1d
    st = x if x.ndim == 2 else x[:, None]
    ceil = 10 ** (ceil_db / 20)
    up = np.abs(resample_poly(st, 4, 1, axis=0)).max(axis=1)
    pk = up[: len(up) // 4 * 4].reshape(-1, 4).max(axis=1)
    pk = np.pad(pk, (0, max(0, len(st) - len(pk))))[: len(st)]
    need = np.minimum(1.0, ceil / np.maximum(pk, 1e-12))
    need = minimum_filter1d(need, 2 * int(0.0015 * SR) + 1)
    step = SR // 1000
    nd = need[: len(need) // step * step].reshape(-1, step).min(axis=1)
    gd = np.empty_like(nd)
    cur, r = 1.0, 1 - np.exp(-1 / 80.0)
    for i, v in enumerate(nd):
        cur = v if v < cur else cur + (v - cur) * r
        gd[i] = cur
    gd = minimum_filter1d(gd, 3)
    g = np.minimum(np.interp(np.arange(len(st)), np.arange(len(gd)) * step + step / 2, gd), need)
    out = st * g[:, None]
    return (out if x.ndim == 2 else out[:, 0]), float((g < 0.999).mean())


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
    t, st = win_loud(seg, 3.0)
    ok = st > -60
    if not ok.any():
        return seg
    corr = np.clip(np.median(st[ok]) - st, -6, 6)
    corr[~ok] = 0
    k = np.hanning(101)
    k /= k.sum()
    corr = np.convolve(np.pad(corr, 50, mode="edge"), k, mode="valid")
    g = 10 ** (np.interp(np.arange(len(seg)) / SR, t, corr) / 20)
    return seg * (g[:, None] if seg.ndim == 2 else g)


def soften(x, top=8000.0, attack=0.010):
    """a recorded effect under a voice: no click at its first sample, no shrill top, no sub-bass thump"""
    y = sosfilt(butter(2, [45, top], "band", fs=SR, output="sos"), x, axis=0)
    e = np.abs(y); k = max(0, int(np.argmax(e > e.max() * 0.06)) - int(attack * SR)); y[:k] = 0
    n = min(len(y) - k, int(attack * SR)); y[k:k + n] *= np.linspace(0, 1, n) ** 1.5
    return y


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
        t = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        if t.get("total"):
            return float(t["total"]) - float(t.get("start") or 0.0)
    return vo_len


def cmd_mix(a):
    sources=recorded_audio.load(a.audio_sources)
    used=[("voice",a.voice)]
    vo = load(a.voice)
    total = total_of(a, len(vo) / SR)
    n = int(round(total * SR))
    vo = np.pad(vo[:n], (0, max(0, n - len(vo))))
    L_vo = lufs(vo)
    mask, act, hop = speech_mask(vo)
    gate = np.pad(np.repeat(smooth_gate(act), hop), (0, n))[:n]            # 1 while speaking, 0 in pauses
    # ---- music: tracks at their start times, equal-power crossfades, levelled, never looped
    music, bed = np.zeros((n, 2)), np.zeros(n, bool)
    specs = []
    for m in a.music or []:
        g = re.fullmatch(r"(.+?)(?:@([\d.]+)(?:\+([\d.]+))?)?", m)     # FILE, FILE@START, FILE@START+OFFSET, silence@START
        specs.append((Path(g[1]), float(g[2] or 0), float(g[3] or 0)))
    used.extend(("music",f) for f,_,_ in specs if str(f) != "silence")
    specs.sort(key=lambda x: x[1])
    xf = int(a.xfade * SR)
    for j, (f, st, off) in enumerate(specs):
        if str(f) == "silence":
            continue
        c0 = int(st * SR)
        c1 = int(specs[j + 1][1] * SR) if j + 1 < len(specs) else n
        lo, hi = max(0, c0 - (xf // 2 if j else 0)), min(n, c1 + (xf // 2 if j + 1 < len(specs) else 0))
        tr = load(f, 2)
        loud = np.flatnonzero(np.abs(tr).max(axis=1) > 1e-3)
        s0 = max(int(off * SR), int(loud[0]) if len(loud) else 0)
        seg = tr[s0: s0 + hi - lo].copy()
        if len(seg) < hi - lo:
            raise SystemExit(f"{f.name} has {len(seg) / SR:.0f} s from {s0 / SR:.0f} s on, its span needs {(hi - lo) / SR:.0f} s: pick a longer "
                             "track, start less far inside it, or end it with silence@START (music is never looped)")
        if len(loud) and s0 + hi - lo - loud[-1] > SR:
            print(f"NOTE {f.name} ends {(s0 + hi - lo - loud[-1]) / SR:.1f} s before its span does: that part of the film has no music")
        seg = level_steady(seg)
        seg /= 10 ** (lufs(seg) / 20)
        if j and xf:
            seg[:xf] *= (np.sin(np.linspace(0, np.pi / 2, xf)) ** 2)[:, None]
        if j + 1 < len(specs) and xf:
            seg[-xf:] *= (np.cos(np.linspace(0, np.pi / 2, xf)) ** 2)[:, None]
        music[lo:hi] += seg
        bed[lo:hi] = True
    specs = [x for x in specs if str(x[0]) != "silence"]
    if specs:
        lift = 10 ** (a.gap_lift * (1 - gate) / 20)                       # higher in the pauses
        music *= lift[:, None]
        if a.dip > 0:                                                    # 1-4 kHz dip under speech
            sos = butter(2, [1000, 4000], btype="bandpass", fs=SR, output="sos")
            band = sosfilt(sos, music, axis=0)
            music -= band * ((1 - 10 ** (-a.dip / 20)) * gate)[:, None]
        fi = int(1.5 * SR)
        music[:fi] *= np.linspace(0, 1, fi)[:, None]
        sp = mask & (gate > 0.9) & bed                                   # where a silence was asked for there is nothing to level
        L_mu_sp = lufs(music[sp]) if sp.any() else lufs(music)
        L_vo_sp = lufs(vo[sp]) if sp.any() else L_vo
        music *= 10 ** (((L_vo_sp - a.under) - L_mu_sp) / 20)              # exactly --under dB under the voice
        said = np.flatnonzero(np.abs(vo) > 0.01)
        if a.end_lift and len(said):                                     # the last word is over: the music carries the ending
            up = np.clip((np.arange(n) - said[-1] - 0.05 * SR) / (0.9 * SR), 0, 1)
            music *= (10 ** (a.end_lift * (1 - np.cos(np.pi * up)) / 2 / 20))[:, None]
    # ---- effects: each hit's loudest 400 ms set relative to the voice
    fx = np.zeros(n)
    placed, missing = 0, set()
    gains = json.loads(Path(a.sfx_gain).read_text(encoding="utf-8")) if a.sfx_gain else {}
    if a.cues:
        cache = {}
        for c in json.loads(Path(a.cues).read_text(encoding="utf-8")):
            name, t, dur, vol = (list(c) + [None, None])[:4]
            f = find_sfx(name, a.sfx_dir or [])
            if not f:
                missing.add(name)
                continue
            if name not in cache:
                used.append(("sfx",f))
                cache[name] = soften(load(f))
            x = cache[name]
            if dur:
                x = x[: int(float(dur) * SR)].copy()
                tl_ = min(len(x), int(0.05 * SR))
                if tl_:
                    x[-tl_:] *= np.linspace(1, 0, tl_)
            if len(x) < int(0.05 * SR):
                continue
            _, mom = win_loud(x, 0.4)
            peak_l = float(mom.max())
            v = float(vol) if vol is not None else 0.5
            want = L_vo - a.sfx_under + 10 * np.log10(max(v, 1e-3) / 0.5) + float(gains.get(name, 0.0))
            want = min(want, L_vo - a.sfx_gap - 1.5)                       # the loudest hit of the film stays a detail
            x = x * 10 ** ((want - peak_l) / 20)
            i0 = int(max(0.0, float(t)) * SR)
            i1 = min(n, i0 + len(x))
            if i1 > i0:
                fx[i0:i1] += x[: i1 - i0]
                placed += 1
    # ---- ending: everything fades to silence, then black / silence
    f1 = max(0, n - int(a.black * SR))
    f0 = max(0, f1 - int(a.fade * SR))
    env = np.ones(n)
    env[f0:f1] = np.cos(np.linspace(0, np.pi / 2, f1 - f0)) ** 2
    env[f1:] = 0.0
    vo_e, fx_e, mu_e = vo * env, fx * env, music * env[:, None]
    mix = mu_e + (vo_e + fx_e)[:, None]
    # the limiter only catches stray peaks: if it would work on more than --max-limited of the samples, the gain into
    # it is lowered (0.5 dB steps, at most --max-drop dB under --target) instead of squashing the voice
    pre = mix.copy()
    target = a.target
    while True:
        mix, g_total, limited = pre.copy(), 1.0, 0.0
        for _ in range(3):
            g = 10 ** ((target - lufs(mix)) / 20)
            mix *= g
            g_total *= g
            mix, frac = limit(mix, a.tp - 0.3)
            limited = max(limited, frac)
        g = 10 ** ((target - lufs(mix)) / 20)
        mix *= g
        g_total *= g
        if true_peak(mix) > a.tp - 0.1:
            mix, frac = limit(mix, a.tp - 0.3)
            limited = max(limited, frac)
        if limited <= a.max_limited or target <= a.target - a.max_drop + 1e-6:
            break
        target -= 0.5
    if target < a.target:
        print(f"master: {a.target:.1f} LUFS needed the limiter on too many samples; delivered at {target:.1f} LUFS "
              f"(limiter on {limited * 100:.2f} %)")
    recorded_audio.ensure_used(sources,used)
    if missing:
        sys.exit(f"missing recorded effects: {sorted(missing)}")
    write(a.out, mix, master=True)
    stats, problems = balance(vo_e, mu_e, fx_e, a.margin, a.music_gap, a.sfx_gap)
    if problems:                                       # no receipt: finish_film.py takes no mix that covers the voice
        recorded_audio.receipt(a.out).unlink(missing_ok=True)
    else:
        recorded_audio.record(a.out,sources)
    if a.stems:
        sd = Path(a.stems)
        write(sd / "voice.wav", vo_e * g_total)
        write(sd / "music_ducked.wav", mu_e * g_total)
        write(sd / "sfx.wav", fx_e * g_total)
    # ---- report
    sp = mask & (gate > 0.9) & (env > 0.99) & (bed | (not specs))
    pa = (~mask) & (gate < 0.1) & (env > 0.99) & (bed | (not specs))
    pa[:int(1.5 * SR)] = False                         # the music's own fade-in is not a pause
    msg = f"voice {L_vo:.1f} LUFS"
    if specs:
        msg += (f"; music {lufs(vo[sp]) - lufs(music[sp]):.1f} dB under the voice while it speaks, "
                + (f"{L_vo - lufs(music[pa]):.1f} dB under its level in the pauses" if pa.sum() >= 0.4 * SR
                   else "no pause over 1 s to measure the lift in"))
    if placed:
        fx_on = np.abs(fx) > 1e-6
        msg += f"; effects {L_vo - lufs(fx[fx_on]):.1f} dB under the voice where they play ({placed} hits)"
    print(msg + (f"; MISSING sounds: {sorted(missing)}" if missing else ""))
    print(f"ending: fade {f0 / SR:.2f}-{f1 / SR:.2f} s, silence to {n / SR:.2f} s")
    print(f"-> {a.out}: {n / SR:.3f} s, {lufs(mix):.2f} LUFS, true peak {true_peak(mix):.2f} dBTP, limiter active on {limited * 100:.2f} % of samples"
          + (f"; stems in {a.stems}" if a.stems else ""))
    say_balance(stats, problems)
    if problems:
        sys.exit("the music or an effect covers the voice: no receipt written, so the finish refuses this mix. Lower the cue "
                 "(its volume, --sfx-gain, --sfx-under) or the music (--under) at the seconds above and mix again")


# ----------------------------------------------------------------------------------------------- balance
def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def balance(voice, music, sfx, margin=4.0, music_gap=15.0, sfx_gap=12.0):
    """the voice against music + effects over the whole film -> (stats, problems [{start, end, what, db, need}])"""
    q = SR // 100                                                        # 10 ms frames of K-weighted power
    n = max(len(x) for x in (voice, music, sfx))

    def frames(x):
        p = power(x) * (2 if x.ndim == 1 else 1)                         # a mono stem plays in both channels
        p = np.pad(p, (0, n - len(p)))
        return p[: n // q * q].reshape(-1, q).mean(axis=1)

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
    quiet = []                                                           # 3. where nobody speaks
    free = np.r_[0, np.cumsum(spoken)]
    for i in range(0, len(pv) - 40 + 1, 10):
        if free[i + 40] == free[i]:
            m, s = (cm[i + 40] - cm[i]) / 40, (cs[i + 40] - cs[i]) / 40
            gap = float(level - db(m + s))
            quiet.append((gap, i / 100))
            if gap < margin:
                hits.append((i / 100, (i + 40) / 100, blame(db(m), db(s)), "in a pause", gap, margin))
    loudest = (99.0, 0.0)                                                # 4. an effect by itself, spoken or not
    for i in range(0, len(pv) - 40 + 1, 5):
        gap = float(level - db((cs[i + 40] - cs[i]) / 40)); loudest = min(loudest, (gap, i / 100))
        if gap < sfx_gap:
            hits.append((i / 100, (i + 40) / 100, "effect", "too loud by itself", gap, sfx_gap))
    problems = []
    for where in ("over a word", "under speech", "in a pause", "too loud by itself"):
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
        return load(f, 1 if p.stdout.decode().strip().strip(",") == "1" else 2)
    v, m, s = (stem(d / f) for f in names)
    if max(map(len, (v, m, s))) - min(map(len, (v, m, s))) > SR // 2:
        raise SystemExit("the stems differ in length by more than 0.5 s: they are not from one mix")
    stats, problems = balance(v, m, s, a.margin, a.music_gap, a.sfx_gap)
    say_balance(stats, problems)
    if a.out:
        Path(a.out).write_text(json.dumps(dict(ok=not problems, **stats, problems=problems), indent=1), encoding="utf-8")
    if problems:
        sys.exit(1)


def cmd_music(a):
    import music_fit
    sys.exit(music_fit.main(a.tracks, a.ref or [], a.seconds, max(2, a.clips), a.out, kw))


# ----------------------------------------------------------------------------------------------- report
def cmd_report(a):
    x = load(a.file, 2)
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
            m = load(a.music, 2)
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
    m.add_argument("--music", action="append", help="FILE, FILE@START (film s), FILE@START+OFFSET (s inside the track) or silence@START; repeat")
    m.add_argument("--under", type=float, default=19.0, help="music dB under the voice while it speaks")
    m.add_argument("--gap-lift", type=float, default=5.0, help="music dB higher in the pauses")
    m.add_argument("--end-lift", type=float, default=7.0, help="music dB higher after the last word, over the ending")
    m.add_argument("--dip", type=float, default=0.0, help="dB taken out of 1-4 kHz under speech")
    m.add_argument("--xfade", type=float, default=1.5)
    m.add_argument("--cues")
    m.add_argument("--sfx-dir", action="append")
    m.add_argument("--sfx-under", type=float, default=18.0, help="a hit's loudest 400 ms, dB under the voice (at vol 0.5)")
    m.add_argument("--sfx-gain")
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
    for q in (m, c):
        q.add_argument("--margin", type=float, default=4.0, help="dB the voice must be above music + effects at every moment")
        q.add_argument("--music-gap", type=float, default=15.0, help="dB the music must be under the voice over 5 s of speech")
        q.add_argument("--sfx-gap", type=float, default=12.0, help="dB the loudest effect of the film must be under the voice")
    f = sub.add_parser("music")
    f.add_argument("tracks", nargs="+")
    f.add_argument("--ref", action="append", help="clips of the reference channel with sound (a file or a quoted pattern); repeat")
    f.add_argument("--clips", type=int, default=12, help="how many of the --ref clips are read, spread over the list")
    f.add_argument("--seconds", type=float, default=150.0, help="how much of each track is read")
    f.add_argument("--out", help="write the measures as JSON")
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
    elif a.cmd == "music":
        cmd_music(a)
    else:
        cmd_report(a)


if __name__ == "__main__":
    main()
