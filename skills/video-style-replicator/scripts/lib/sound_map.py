#!/usr/bin/env python3
"""The sound design of a reference: where its effects land, what kind they are, and how loud its music sits.

    python analyze.py sound VIDEO --out DIR [--analysis analysis.json] [--words transcript.json|subs.json] [--stems [--stems-wait 3]]

1. Audio: mono 22.05 kHz from ffmpeg. With --stems the voice is taken off first and every effect is read on the rest. Two ways, the
   output says which one was taken and why:
     demucs   (pip install demucs; free, local): seconds on a graphics card, about 25 s per second of sound on the processor. It is taken
              when a card can do it, or when the processor needs no more than --stems-wait minutes.
     sides    left minus right: the voice stands in the middle and cancels, seconds for a whole video. Low booms stand in the middle too
              and are read on the full mix. Needs stereo with something at its sides; without that the plain reading below is used.
2. Effects with --stems: a band's energy (under 150 Hz, 150 Hz-5 kHz, over 5 kHz) jumping >= 9 dB over its own last
   second, at a local peak, >= 0.15 s apart; it lasts until its band is back within 3 dB of the level before it (max 3 s).
   Without --stems (see plain_events): only booms (under 60 Hz, >= 8 dB above the voice) and whooshes / risers (over
   5 kHz for >= 0.3 s, close to the voice level) are counted, strictly, so narration never counts as effects. Clicks,
   ticks and dings sit in the voice's range and are not counted: say so, or run with --stems.
   With --stems each is typed on the full mix (booms live in the low end), checked in this order:
     riser   longer than 1 s, loudness peak past 55 % of it
     boom    over 45 % of its energy under 150 Hz
     click   shorter than 0.12 s and bright (centroid > 3 kHz)   (else a short one is a hit)
     ding    tonal (spectral flatness < 0.01) and centroid > 1.5 kHz
     hit     peak in its first 25 % and shorter than 0.6 s
     whoosh  everything else
   on_cut = within 0.12 s of a picture cut (cuts from --analysis, else ffmpeg scene > 0.15).
   chance = are the hits on the cuts because somebody put them there? The same hits are moved along the video 1000 times: when they fall
   on the cuts as often then, they are probably the music's bass notes and hats (against_chance). The inventory makes the same test
   with the graphics of all videos together (sound_check in inventory.json): that one decides.
3. Music: the tempo from the autocorrelation of the onset envelope (60-180 bpm, needs > 4 s), and the continuous bed
   (music, pad or drone) read in the pauses of the voice (music.bed): pauses = gaps >= 0.25 s between words when --words
   has word timings (or sentence timings that do not overlap), else the quiet class of the 250-8000 Hz loudness (Otsu);
   rolling auto-captions overlap and are too coarse, so they fall back to the loudness. In the pauses: level (median
   dBFS) and db_under_voice (against the voice's active level), spectral centroid, share under 200 / 100 Hz, flatness,
   steady tonal peaks, note onsets per second (a >= 6 dB jump that holds 0.25 s inside a pause), level spread between
   pauses, and ducking (the bed under 80 Hz in speech vs pauses, and the rise inside long pauses). kind = drone / tonal
   pad / tonal music with notes / noise / none. db_under_voice and bed_db now come from this reading.
   --words takes, with no conversion: reap subs [[s, e, text]]; analyze.py transcript.json; openai / faster-whisper JSON
   (segments with or without words); {"words": [...]} (reap/words); a bare list of words; {"segments": [[s, e, text]]};
   whisper.cpp -oj ({transcription: [{offsets: {from, to}}]}, ms).

Writes DIR/sound_map.json {duration, cuts, events[{t, dur, kind, db, on_cut}], per_min, on_cut_share, kinds,
chance{n, on, by_chance, p, verdict},
music{tempo, db_under_voice, voice_db, bed_db, how, bed{...}}} and DIR/sound_map.png (waveform, events coloured by kind, cuts as ticks): VIEW it, then
LISTEN to 3-4 events before you write the sound rules into STYLE.md. Never copy the reference's music or sounds:
pick your own licensed effects of the same kind at the same moments. Needs ffmpeg, numpy, opencv-python.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

SR, HOP, NFFT = 22050, 256, 1024
COL = {"riser": (255, 160, 60), "boom": (60, 60, 255), "click": (220, 220, 220), "ding": (80, 220, 255), "hit": (60, 200, 60),
       "whoosh": (255, 80, 200)}


def load(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def stft(y):
    if len(y) < NFFT:
        y = np.pad(y, (0, NFFT - len(y)))
    n = 1 + (len(y) - NFFT) // HOP
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    return np.abs(np.fft.rfft(y[idx] * np.hanning(NFFT), axis=1))       # (frames, bins)


def rms(y):
    n = max(1, 1 + (len(y) - 1024) // HOP)
    idx = np.arange(1024)[None, :] + HOP * np.arange(n)[:, None]
    idx = np.minimum(idx, len(y) - 1)
    return np.sqrt((y[idx] ** 2).mean(1))


CPU_RATE = 25                                             # seconds the processor needs for one second of sound (demucs, htdemucs)
NEAR = 0.25                                               # a hit this close to an event of the picture is "on" it (s)


def stems_way(path, dur, wait_min):
    """(which way takes the voice off, what to say about it): "demucs" or "sides". The time is known before anything starts"""
    have = shutil.which("demucs") or not subprocess.run([sys.executable, "-c", "import demucs"], capture_output=True).returncode
    if not have:
        return "sides", "demucs is not installed"
    p = subprocess.run([sys.executable, "-c", "import torch; print(int(torch.cuda.is_available() or getattr(torch.backends, 'mps', None) is not None "
                        "and torch.backends.mps.is_available()))"], capture_output=True, text=True)
    if p.stdout.strip() == "1":
        return "demucs", "on the graphics card"
    need = dur * CPU_RATE / 60
    card = " (there is a graphics card, but this torch is the build for processors: a CUDA build does it in seconds)" if shutil.which("nvidia-smi") else ""
    if need <= wait_min:
        return "demucs", f"on the processor, about {max(1, round(need))} min{card}"
    return "sides", f"demucs would take about {round(need)} min on the processor, --stems-wait is {wait_min:g}{card}"


def sides(path):
    """left minus right: what does not stand in the middle, without the voice. None when the sound is mono or nearly so"""
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    y = np.frombuffer(raw, np.float32)
    y = y[:len(y) // 2 * 2].reshape(-1, 2)
    if not len(y):
        return None
    side, mid = (y[:, 0] - y[:, 1]) / 2, y.mean(1)
    return side.copy() if 20 * np.log10((side.std() + 1e-9) / (mid.std() + 1e-9)) > -30 else None


def against_chance(tracks, near=NEAR, goes=1000):
    """do the hits land on the events more often than they would by accident? tracks: [(times of the hits, times of the events, seconds)], one per
    video or piece. Every go moves all hits of a piece by the same random time (round its end): as many hits, in the same rhythm, at other
    moments. -> {n, on, by_chance, p, better}; on and by_chance are shares, p = how often accident does as well. better is None under 8 hits"""
    tr = [(np.asarray(t, float), np.sort(np.asarray(m, float)), float(d)) for t, m, d in tracks if len(t) and d > 0]

    def on(t, m):
        if not len(m):
            return 0
        i = np.searchsorted(m, t)
        return int((np.minimum(np.abs(m[np.clip(i, 0, len(m) - 1)] - t), np.abs(m[np.clip(i - 1, 0, len(m) - 1)] - t)) <= near).sum())
    n = sum(len(t) for t, _, _ in tr)
    if not n:
        return {"n": 0, "on": 0.0, "by_chance": 0.0, "p": 1.0, "better": None}
    rnd = np.random.default_rng(7)
    real = sum(on(t, m) for t, m, _ in tr)
    luck = np.array([sum(on((t + rnd.uniform(0, d)) % d, m) for t, m, d in tr) for _ in range(goes)])
    p = float((luck >= real).mean())
    return {"n": n, "on": round(real / n, 2), "by_chance": round(float(luck.mean()) / n, 2), "p": round(p, 3), "better": None if n < 8 else p <= 0.02}


def separate(path, tmp):
    """(voice, rest) with Demucs, or None"""
    if not shutil.which("demucs") and subprocess.run([sys.executable, "-c", "import demucs"], capture_output=True).returncode:
        return None
    wav = Path(tmp) / "mix.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", str(wav)], check=True)
    p = subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems", "vocals", "-o", str(tmp), str(wav)],
                       capture_output=True, text=True)
    d = Path(tmp) / "htdemucs" / "mix"
    if p.returncode or not (d / "vocals.wav").exists():
        print("demucs failed, reading the voice-free bands instead:", p.stderr[-200:])
        return None
    return load(d / "vocals.wav"), load(d / "no_vocals.wav")


def onsets(S, freqs, bands=None):
    """spectral-flux onset frames (peaks, >= 0.15 s apart)"""
    X = S if bands is None else S[:, bands]
    flux = np.maximum(0, np.diff(np.log1p(X), axis=0)).sum(1)
    flux = np.concatenate([[0], flux])
    flux = flux / (flux.max() + 1e-9)                         # librosa's rule: normalised envelope, local mean + 0.25
    k = max(1, int(0.15 * SR / HOP))
    m = max(1, int(0.1 * SR / HOP))
    thr = np.convolve(flux, np.ones(2 * m + 1) / (2 * m + 1), "same") + 0.25
    pk = [i for i in range(1, len(flux) - 1) if flux[i] > thr[i] and flux[i] >= flux[max(0, i - k):i + k + 1].max()]
    out = []
    for i in pk:
        if not out or i - out[-1] >= k:
            out.append(i)
    return np.array(out, int), flux


def before(e, pre_n):
    """for every moment, the usual level (median) of the second before it"""
    out = np.array([np.median(e[max(0, i - pre_n):max(1, i - 2)]) for i in range(min(len(e), pre_n))])
    if len(e) > pre_n:
        win = np.lib.stride_tricks.sliding_window_view(e, pre_n - 2)[:len(e) - pre_n]
        out = np.concatenate([out, np.median(win, axis=1)])
    return out


def band_events(X, freqs, bands, voice_band=None):
    """effects = a band's energy jumping >= 9 dB over its own last second, at a local peak (>= 0.15 s apart).
    Without voice separation the band must rise >= 8 dB more than the voice band, and a high-band jump that comes
    with a voice-band jump (a consonant) needs >= 18 dB.
    An effect lasts until its band falls back within 3 dB of the level before it (at most 3 s)."""
    fps = SR / HOP
    pre_n, k = int(fps), max(1, int(0.15 * fps))
    dbb = lambda m: 10 * np.log10((X[:, m] ** 2).sum(1) + 1e-10)
    vdb = dbb(voice_band) if voice_band is not None else None
    out = []
    for name, m in bands.items():
        e = np.convolve(dbb(m), np.ones(3) / 3, "same")
        pre = before(e, pre_n)
        rise = e - pre
        p50 = np.median(e)
        for i in range(pre_n, len(e) - 1):
            if rise[i] < 9 or e[i] < p50 + 6 or rise[i] < rise[max(0, i - k):i + k + 1].max():
                continue
            if vdb is not None:
                # speech raises every band at once; an effect shifts the balance toward its own band
                vr = vdb[i] - np.median(vdb[max(0, i - pre_n):max(1, i - 2)])
                if rise[i] - max(vr, 0.0) < 8 or (name == "high" and vr >= 6 and rise[i] < 18):
                    continue
            j0 = i
            while j0 > i - int(0.3 * fps) and rise[j0 - 1] >= 4:
                j0 -= 1
            j1 = i
            while j1 < min(len(e) - 1, j0 + int(3 * fps)) and e[j1] > pre[i] + 3:
                j1 += 1
            out.append({"i": j0, "n": max(2, j1 - j0), "band": name, "rise_db": round(float(rise[i]), 1), "db": round(float(e[i]), 1)})
    out.sort(key=lambda x: x["i"])
    merged = []
    for x in out:
        if merged and x["i"] - merged[-1]["i"] < k:
            if x["rise_db"] > merged[-1]["rise_db"]:
                merged[-1] = x
            continue
        merged.append(x)
    return merged


def plain_events(S, freqs):
    """effects without voice separation, kept strict so speech never counts (tested on narration with known effects
    mixed in: all booms and whooshes found, speech gave none):
      boom   = the band under 60 Hz jumps >= 9 dB over its last second AND peaks >= 8 dB above the median voice level
               (a voice's own low end stays near it), peaks merged within 0.4 s;
      whoosh = the band over 5 kHz stays >= 8 dB above its last second for >= 0.3 s AND its mean is within 8 dB of the
               voice band (sibilants are far weaker than the voice there); over 1 s and still rising = riser.
    Clicks, ticks and dings sit in the voice's range: they need --stems (Demucs)."""
    fps = SR / HOP
    pre_n = int(fps)
    sm3 = lambda e: np.convolve(e, np.ones(3) / 3, "same")
    dbb = lambda m: sm3(10 * np.log10((S[:, m] ** 2).sum(1) + 1e-10))
    prev = lambda e: before(e, pre_n)
    v, sub, hi = dbb((freqs >= 300) & (freqs <= 3400)), dbb(freqs < 60), dbb(freqs > 5000)
    vmed = float(np.median(v))
    out = []
    sr_, hr = sub - prev(sub), hi - prev(hi)
    peaks = []
    for i in np.flatnonzero((sr_ >= 9) & (sub >= vmed + 8)):
        if peaks and i - peaks[-1] < 0.4 * fps:
            if sub[i] > sub[peaks[-1]]:
                peaks[-1] = i
            continue
        peaks.append(int(i))
    for i in peaks:
        j = i
        while j < min(len(sub) - 1, i + int(3 * fps)) and sub[j] > sub[i] - 12:
            j += 1
        out.append({"i": i, "n": max(2, j - i), "band": "low", "rise_db": round(float(sr_[i]), 1),
                    "db": round(float(sub[i]), 1), "kind": "boom"})
    m, i = hr >= 8, 0
    while i < len(m):
        if not m[i]:
            i += 1
            continue
        j = i
        while j < len(m) and m[j]:
            j += 1
        if (j - i) / fps >= 0.3 and float((hi[i:j] - v[i:j]).mean()) >= -8:
            seg = hi[i:j]
            kind = "riser" if (j - i) / fps > 1.0 and int(np.argmax(seg)) > 0.6 * len(seg) else "whoosh"
            out.append({"i": i, "n": j - i, "band": "high", "rise_db": round(float(hr[i:j].max()), 1),
                        "db": round(float(seg.max()), 1), "kind": kind})
        i = j
    return sorted(out, key=lambda x: x["i"])


def classify(seg_S, seg_rms, freqs, dur):
    tot = seg_S.sum() + 1e-9
    low = seg_S[:, freqs < 150].sum() / tot
    spec = seg_S.mean(0) + 1e-9
    cen = float((freqs * spec).sum() / spec.sum())
    flat = float(np.exp(np.log(spec).mean()) / spec.mean())
    pk = int(np.argmax(seg_rms)) / max(1, len(seg_rms))
    if dur > 1.0 and pk > 0.55:
        return "riser"
    if low > 0.45:
        return "boom"
    if dur < 0.12:
        return "click" if cen > 3000 else "hit"
    if flat < 0.01 and cen > 1500:
        return "ding"
    if pk < 0.25 and dur < 0.6:
        return "hit"
    return "whoosh"


def picture_cuts(video, analysis):
    if analysis and Path(analysis).exists():
        sh = json.loads(Path(analysis).read_text(encoding="utf-8")).get("shots") or []
        return [s["start"] for s in sh[1:]]
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-an", "-vf", "scale=160:-2,select='gt(scene,0.15)',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return [float(x.split("pts_time:")[1].split()[0]) for x in p.stderr.splitlines() if "pts_time:" in x]


def window_start(video):
    """a reap window (REAP/windows/<id>_<k>.mp4): its start in the source video, from REAP/windows.json"""
    wj = Path(video).resolve().parent.parent / "windows.json"
    try:
        return next(float(w["start"]) for w in json.loads(wj.read_text(encoding="utf-8")) if w["file"] == Path(video).name)
    except Exception:
        return 0.0


def _wt(w, *keys):
    for k in keys:
        if w.get(k) is not None:
            return float(w[k])
    return None


def read_spans(words, offset=0.0, dur=None):
    """(spans, word_level) from any of: reap subs [[start, end, text]] (SOURCE time, shifted by offset); analyze.py
    transcript.json {segments:[{words:[{w, s, e}]}]}; openai / faster-whisper JSON {segments:[{start, end, text,
    words:[{word, start, end}]}]} (segments without words too); {"words":[{word, start, end}]} (reap/words); a bare list
    of word dicts; {"segments":[[start, end, text]]}; whisper.cpp -oj {transcription:[{offsets:{from, to} (ms), text}]}.
    word_level = the spans are words (reliable pauses), not caption lines."""
    if not words or not Path(words).exists():
        return [], False
    j = json.loads(Path(words).read_text(encoding="utf-8"))

    def rows(rs, shift=0.0):
        sp = [(float(r[0]) - shift, float(r[1]) - shift) for r in rs if isinstance(r, (list, tuple)) and len(r) >= 2]
        return [(max(0.0, a), b) for a, b in sp if b > 0 and (dur is None or a < dur)]

    def dicts(ds):
        sp = [(_wt(w, "s", "start"), _wt(w, "e", "end")) for w in ds if isinstance(w, dict)]
        return [(a, b) for a, b in sp if a is not None and b is not None and b >= a]

    if isinstance(j, list):
        if j and isinstance(j[0], (list, tuple)):                # reap subs: [[start, end, text]] in SOURCE time
            return rows(j, offset), False
        return dicts(j), True
    if isinstance(j.get("transcription"), list):                 # whisper.cpp -oj: offsets in ms
        sp = [((t.get("offsets") or {}).get("from"), (t.get("offsets") or {}).get("to")) for t in j["transcription"]]
        return [(a / 1000, b / 1000) for a, b in sp if a is not None and b is not None], False
    if isinstance(j.get("words"), list) and j["words"]:
        return dicts(j["words"]), True
    segs = j.get("segments") or []
    ws = [w for s in segs if isinstance(s, dict) for w in (s.get("words") or [])]
    if ws:
        return dicts(ws), True
    if segs and isinstance(segs[0], (list, tuple)):
        return rows(segs), False
    return dicts(segs), False


def speech_spans(words, offset=0.0, dur=None):
    return read_spans(words, offset, dur)[0]


def music_bed(y, S, freqs, spans, word_level):
    """The continuous music / drone bed: read on the pauses of the voice.
    Pauses = gaps >= 0.25 s between words (word-level timings), else frames where the voice band (250-8000 Hz) sits in
    the lower class of its loudness histogram (Otsu split) for >= 0.25 s; 60 ms are trimmed at each edge of a pause.
    Returns a dict (all levels in dBFS, frames of NFFT samples every HOP)."""
    fps = SR / HOP
    n = S.shape[0]
    P = S ** 2 * 2 / (NFFT * (np.hanning(NFFT) ** 2).sum())    # one-sided power per bin; P.sum(1) ~ mean square
    tot_db = 10 * np.log10(P.sum(1) + 1e-12)
    vb = (freqs >= 250) & (freqs <= 8000)                         # voice incl. fricatives, above a drone
    vdb = np.convolve(10 * np.log10(P[:, vb].sum(1) + 1e-12), np.ones(5) / 5, "same")
    silent = tot_db < -70                                          # digital silence (fades, black slates)
    how = None
    cover = 0.0
    if spans:
        sp = np.zeros(n, bool)
        for s0, s1 in spans:
            sp[max(0, int(s0 * fps)):max(0, int(s1 * fps)) + 1] = True
        cover = float(sp.mean())
    overlap = bool(spans) and any(b0 > a1 + 0.05 for (a0, b0), (a1, b1) in zip(spans, spans[1:]))
    if spans and (word_level or not overlap) and cover < 0.9:
        speech = sp
        how = "word timings" if word_level else "sentence timings (pauses inside sentences are missed)"
    else:
        h = vdb[~silent]
        if len(h) < 20:
            return None
        lo_, hi_ = np.percentile(h, 2), np.percentile(h, 98)
        hist, edges = np.histogram(np.clip(h, lo_, hi_), 60)
        c = (edges[:-1] + edges[1:]) / 2
        best, thr = -1, np.median(h)
        for i in range(1, 60):                                     # Otsu on the voice-band loudness
            w0, w1 = hist[:i].sum(), hist[i:].sum()
            if not w0 or not w1:
                continue
            m0, m1 = (hist[:i] * c[:i]).sum() / w0, (hist[i:] * c[i:]).sum() / w1
            v = w0 * w1 * (m0 - m1) ** 2
            if v > best:
                best, thr = v, edges[i]
        speech = vdb > thr
        how = "voice-band loudness (Otsu)" + (" - the given spans %s, too coarse for pauses"
                                               % ("overlap (rolling captions)" if overlap else "cover %d %% of the time" % (100 * cover))
                                               if spans else "")
    # pauses: runs of non-speech >= 0.25 s, trimmed
    # energy-found pauses lose more at the edges (syllable tails and breaths sit under the threshold)
    trim, minrun = int((0.06 if how.startswith("word") or how.startswith("sentence") else 0.12) * fps), int(0.25 * fps)
    pause = np.zeros(n, bool)
    runs, i = [], 0
    while i < n:
        if speech[i]:
            i += 1
            continue
        j = i
        while j < n and not speech[j]:
            j += 1
        if j - i >= minrun:
            a, b = i + trim, j - trim
            if b - a >= 2:
                pause[a:b] = True
                runs.append((a, b))
        i = j
    pause &= ~silent
    talk = speech & ~silent
    res = {"pauses_s": round(pause.sum() / fps, 1), "pause_count": len(runs), "speech_from": how, "_pause": pause}
    if pause.sum() < 0.6 * fps or talk.sum() < fps:
        res["note"] = "too few pauses to read the bed"
        return res
    lin = lambda d: 10 ** (d / 10)
    voice_db = 10 * np.log10(lin(tot_db[talk]).mean())
    bed_med = float(np.median(tot_db[pause]))
    bed_rms = 10 * np.log10(lin(tot_db[pause]).mean())
    # spectrum of the bed: per-bin median over the pause frames (breaths and voice tails do not pull it)
    spec = np.median(P[pause], 0) + 1e-14
    band = (freqs >= 20) & (freqs <= 10000)
    fs, sp_ = freqs[band], spec[band]
    cen = float((fs * sp_).sum() / sp_.sum())
    low = float(sp_[fs < 200].sum() / sp_.sum())
    sub = float(sp_[fs < 100].sum() / sp_.sum())
    flat = float(np.exp(np.log(sp_).mean()) / sp_.mean())
    # tonal peaks: bins >= 10 dB over a smoothed baseline of the long-term bed spectrum, and how steady they are
    ldb = 10 * np.log10(sp_)
    base = np.array([np.median(ldb[max(0, k - 12):k + 13]) for k in range(len(ldb))])
    pk = [k for k in range(1, len(ldb) - 1) if ldb[k] - base[k] >= 10 and ldb[k] >= ldb[k - 1] and ldb[k] >= ldb[k + 1]]
    pk = sorted(pk, key=lambda k: -ldb[k])[:8]
    peaks_hz = sorted(round(float(fs[k]), 1) for k in pk)
    steady = None
    if pk:
        Pb = 10 * np.log10(P[pause][:, band] + 1e-14)
        hits = []
        for k in pk:
            lo_k, hi_k = max(0, k - 12), k + 13
            hits.append(float(np.mean(Pb[:, k] - np.median(Pb[:, lo_k:hi_k], 1) >= 6)))
        steady = round(float(np.mean(hits)), 2)
    # how the bed level moves: per pause run (>= 0.4 s) the median level, and note onsets inside pauses
    lv = [float(np.median(tot_db[a:b])) for a, b in runs if b - a >= int(0.4 * fps)]
    lvl_sd = round(float(np.std(lv)), 1) if len(lv) >= 3 else None
    # notes: the 100-5000 Hz level jumping >= 8 dB over its last 50 ms, holding >= 6 dB up for 0.25 s and ending above
    # the pauses' usual level, all inside one pause (a speech start at the pause's end cannot count), with a tonal
    # spectrum over that 0.25 s (flatness < 0.2: a breath or a click is noise). A drone has none.
    nbm = (freqs >= 100) & (freqs <= 5000)
    nb = np.convolve(10 * np.log10(P[:, nbm].sum(1) + 1e-12), np.ones(2) / 2, "same")
    nb_med = float(np.median(nb[pause]))
    cnt, k4, hold, room = 0, max(2, int(0.05 * fps)), int(0.25 * fps), 0
    for a, b in runs:
        last = -99
        room += max(0, b - hold - a - k4)
        for k in range(a + k4, b - hold):
            pre = nb[k - k4:k].min()
            if nb[k] - pre < 8 or k - last < int(0.12 * fps):
                continue
            m_ = float(np.median(nb[k:k + hold]))
            if m_ < pre + 6 or m_ < nb_med + 3:
                continue
            sp_k = P[k:k + hold][:, nbm].mean(0) + 1e-14
            if float(np.exp(np.log(sp_k).mean()) / sp_k.mean()) >= 0.2:
                continue
            cnt += 1
            last = k
    on_rate = round(cnt / (room / fps), 2) if room >= fps else None
    # how much the bed changes from pause to pause: correlation of the median log spectra (60-2000 Hz) of
    # consecutive long pauses (a drone or a held pad stays near 1, chord changes and melodies drop it)
    sim = None
    band2 = (freqs >= 60) & (freqs <= 2000)
    specs = [10 * np.log10(np.median(P[a:b][:, band2], 0) + 1e-14) for a, b in runs if b - a >= int(0.3 * fps)]
    if len(specs) >= 3:
        cs = [float(np.corrcoef(specs[k] - specs[k].mean(), specs[k + 1] - specs[k + 1].mean())[0, 1]) for k in range(len(specs) - 1)]
        sim = round(float(np.median(cs)), 3)
    # ducking: the bed under 80 Hz (little voice there) in speech vs in pauses, and the bed's level just after
    # speech stops vs later in long pauses (a ducker's release lets it rise)
    lb = 10 * np.log10(P[:, freqs < 80].sum(1) + 1e-12)
    duck_low = None
    if float(np.median(lb[pause])) > -75:
        duck_low = round(float(np.median(lb[pause]) - np.median(lb[talk])), 1)
    early, late = [], []
    for a, b in runs:
        if b - a >= int(1.0 * fps):
            early.append(np.median(tot_db[a:a + int(0.25 * fps)]))
            late.append(np.median(tot_db[b - int(0.4 * fps):b]))
    rise = round(float(np.median(np.array(late) - np.array(early))), 1) if len(early) >= 2 else None
    ducks = None
    if duck_low is not None or rise is not None:
        ducks = bool((duck_low is not None and duck_low >= 4) or (rise is not None and rise >= 4))
    # kind
    if bed_med < -65:
        kind = "none (near silence in the pauses)"
    elif flat > 0.25 and not peaks_hz:
        kind = "noise / room tone"
    elif on_rate is None:
        kind = "tonal bed (pauses too short to tell notes from a pad: listen)"
    elif on_rate < 0.5:
        kind = ("low drone / sustained pad (no notes in the pauses)" if low >= 0.5
                else "sustained pad (no notes in the pauses)")
    else:
        kind = ("bed with note onsets in the pauses (%.1f/s): music with notes, or breaths and word tails "
                "the timings missed: listen" % on_rate)
    res.update({"voice_dbfs": round(float(voice_db), 1), "bed_dbfs_median": round(bed_med, 1),
                "bed_dbfs_rms": round(float(bed_rms), 1), "db_under_voice": round(bed_med - float(voice_db), 1),
                "centroid_hz": int(round(cen)), "low_share_under_200hz": round(low, 2), "sub_share_under_100hz": round(sub, 2),
                "flatness": round(flat, 3), "tonal_peaks_hz": peaks_hz, "peaks_steady": steady,
                "level_sd_db_between_pauses": lvl_sd, "spectrum_similarity_between_pauses": sim, "note_onsets_per_s_in_pauses": on_rate,
                "duck_db_under_80hz": duck_low, "rise_db_inside_long_pauses": rise, "ducks": ducks, "kind": kind})
    return res


def tempo(env):
    """bpm from the autocorrelation of an onset envelope (60-180), or None"""
    fps = SR / HOP
    if len(env) < 4 * fps:
        return None
    e = env - env.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    lo, hi = int(fps * 60 / 180), int(fps * 60 / 60)
    if hi >= len(ac):
        return None
    lag = lo + int(np.argmax(ac[lo:hi]))
    strength = ac[lag] / (ac[0] + 1e-9)
    return round(60 * fps / lag, 1) if strength > 0.1 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--analysis")
    ap.add_argument("--words")
    ap.add_argument("--offset", type=float, help="the video's start in the --words timeline (default: read from a reap's windows.json)")
    ap.add_argument("--stems", action="store_true", help="take the voice off first (Demucs, or left minus right when that would take too long)")
    ap.add_argument("--stems-wait", type=float, default=3.0, help="the most minutes the processor may take for Demucs (0: never, always left minus right)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        import priority
        priority.apply()                       # the shared level: below normal, efficiency-mode throttling off
    except ImportError:
        pass
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    y = load(a.video)
    if not len(y):
        sys.exit("no audio track")
    dur = len(y) / SR
    voice = rest = side = None
    if a.stems:
        way, why = stems_way(a.video, dur, a.stems_wait)
        if way == "demucs":
            print(f"taking the voice off with demucs, {why}", flush=True)
            with tempfile.TemporaryDirectory() as tmp:
                sp = separate(a.video, tmp)
            if sp:
                voice, rest = sp
            else:
                why = "demucs failed"
        if rest is None:
            side = sides(a.video)
            print(f"{why}: " + ("the quick way, left minus right (the voice in the middle cancels)" if side is not None
                                else "and the sound is mono, so the voice stays in: booms and whooshes only"), flush=True)
    S = stft(y)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    R = rms(y)
    cuts = picture_cuts(a.video, a.analysis)
    if rest is not None:
        X, bands = stft(rest), {"low": freqs < 150, "mid": (freqs >= 150) & (freqs <= 5000), "high": freqs > 5000}
        src = "demucs (voice removed)"
    elif side is not None:
        X = stft(side)
        src = "left minus right (the voice in the middle cancels; booms on the full mix)"
    else:
        X = S
        src = "no voice separation: booms and whooshes only (clicks / dings need --stems)"
    _, flux = onsets(X, freqs)
    hats = 0
    if rest is not None:
        ev = band_events(X, freqs, bands)
    elif side is not None:
        n = min(len(X), len(S))
        ev = [e for e in plain_events(S, freqs) if e["kind"] == "boom"]
        top = band_events(X[:n], freqs, {"mid": (freqs >= 150) & (freqs <= 5000), "high": freqs > 5000})
        bright = [e for e in top if e["band"] == "high"]
        if len(bright) > 40 * dur / 60 and not against_chance([([e["i"] * HOP / SR for e in bright], cuts, dur)])["better"]:
            hats, top = len(bright), [e for e in top if e["band"] != "high"]      # more than 40 a minute, anywhere: the music's hats
        ev = sorted(ev + top, key=lambda e: e["i"])
    else:
        ev = plain_events(S, freqs)
    for e in ev:
        i, n = e["i"], e["n"]
        kind = e.pop("kind", None) or classify(S[i:i + n], R[i:i + n], freqs, n * HOP / SR)
        e.update(t=round(i * HOP / SR, 2), dur=round(n * HOP / SR, 2), kind=kind,
                 on_cut=any(abs(i * HOP / SR - c) <= 0.12 for c in cuts))
        del e["i"], e["n"]
    off = a.offset if a.offset is not None else window_start(a.video)
    spans, word_level = read_spans(a.words, off, dur)
    bed = music_bed(y, S, freqs, spans, word_level)
    pause_mask = bed.pop("_pause", None) if bed else None
    db = lambda v: float(20 * np.log10(np.sqrt(np.mean(v ** 2)) + 1e-9)) if len(v) else None
    vv = voice if voice is not None else y
    if bed and bed.get("db_under_voice") is not None and rest is None:
        voice_db, bed_db = bed["voice_dbfs"], bed["bed_dbfs_median"]
    elif spans:
        sp = np.zeros(len(y), bool)
        for s0, s1 in spans:
            sp[int(s0 * SR):int(s1 * SR)] = True
        pauses = y[~sp]
        voice_db, bed_db = db(vv[sp]), (db(rest) if rest is not None else db(pauses[np.abs(pauses) > 1e-4]))
    else:
        nz = R[R > 1e-3]
        voice_db = float(20 * np.log10(np.percentile(nz, 80))) if len(nz) else None
        bed_db = db(rest) if rest is not None else (float(20 * np.log10(np.percentile(nz, 20))) if len(nz) else None)
    luck = against_chance([([e["t"] for e in ev], cuts, dur)])
    luck["verdict"] = ("too few hits or cuts to tell" if luck["better"] is None or len(cuts) < 5 else "the hits follow the cuts" if luck["better"]
                       else "no better than chance on the cuts: count none of them as an effect until the inventory has compared them with the graphics too (sound_check)")
    kinds = {}
    for e in ev:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    res = {"video": Path(a.video).name, "duration": round(dur, 1), "effects_read_on": src, "cuts": len(cuts), "events": ev, "chance": luck,
           "per_min": round(len(ev) / dur * 60, 1) if dur else 0, "kinds": kinds,
           "on_cut_share": round(sum(e["on_cut"] for e in ev) / len(ev), 2) if ev else 0,
           "cuts_with_effect": round(sum(any(abs(e["t"] - c) <= 0.12 for e in ev) for c in cuts) / len(cuts), 2) if cuts else None,
           "music": {"tempo": tempo(flux), "db_under_voice": round(bed_db - voice_db, 1) if voice_db is not None and bed_db is not None else None,
                     "voice_db": round(voice_db, 1) if voice_db is not None else None, "bed_db": round(bed_db, 1) if bed_db is not None else None,
                     "how": ("median level in the pauses vs the voice (%s)" % bed["speech_from"]) if bed and bed.get("db_under_voice") is not None and rest is None
                     else "speech spans vs pauses" if spans else "80th vs 20th percentile of the loudness (no words given)",
                     "bed": bed}}
    (out / "sound_map.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    Wd, Hd = 1600, 220
    im = np.full((Hd, Wd, 3), 20, np.uint8)
    env = R / (R.max() + 1e-9)
    xs = (np.arange(len(env)) * Wd / len(env)).astype(int)
    for x in range(Wd):
        v = env[xs == x]
        if len(v):
            h = int(v.max() * 80)
            cv2.line(im, (x, 110 - h), (x, 110 + h), (110, 110, 110), 1)
    for c in cuts:
        x = int(c / dur * Wd)
        cv2.line(im, (x, 190), (x, 215), (255, 255, 255), 1)
    for e in ev:
        x = int(e["t"] / dur * Wd)
        cv2.rectangle(im, (x, 20), (max(x + 2, int((e["t"] + e["dur"]) / dur * Wd)), 30), COL[e["kind"]], -1)
    x = 8
    for k, c in COL.items():
        cv2.putText(im, k, (x, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)
        x += 80
    if pause_mask is not None:                                 # the pauses where the bed was read: a blue strip
        xs_p = (np.flatnonzero(pause_mask) * Wd / len(pause_mask)).astype(int)
        im[176:182, xs_p] = (220, 140, 40)
        if bed.get("kind"):
            cv2.putText(im, f"bed (blue = pauses read): {bed['kind'][:48]}, {bed['bed_dbfs_median']} dBFS = {bed['db_under_voice']} dB under the voice",
                        (8, 172), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (220, 170, 90), 1, cv2.LINE_AA)
    cv2.putText(im, "cuts", (Wd - 50, 186), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(out / "sound_map.png"), im)
    print(f"{len(ev)} effects ({res['per_min']}/min, read on {src}): " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])))
    print(f"on a cut: {int(res['on_cut_share'] * 100)} % of effects; cuts carrying an effect: "
          f"{'-' if res['cuts_with_effect'] is None else str(int(res['cuts_with_effect'] * 100)) + ' %'}; music tempo {res['music']['tempo']} bpm, "
          f"bed {res['music']['db_under_voice']} dB under the voice -> {out / 'sound_map.json'}, VIEW {out / 'sound_map.png'}")
    if hats:
        print(f"{hats} short bright hits ({hats / dur * 60:.0f} a minute, not on the cuts) are the music's hats: left out")
    print(f"against chance: {int(100 * luck['on'])} % of the hits are within {NEAR} s of a cut, {int(100 * luck['by_chance'])} % at random moments: {luck['verdict']}")
    if bed and bed.get("kind"):
        print(f"music bed: {bed['kind']}; pauses at {bed['bed_dbfs_median']} dBFS, voice {bed['voice_dbfs']} dBFS "
              f"({bed['db_under_voice']} dB); centroid {bed['centroid_hz']} Hz, {int(100 * bed['low_share_under_200hz'])} % under 200 Hz, "
              f"flatness {bed['flatness']}, peaks {bed['tonal_peaks_hz']} (steady {bed['peaks_steady']}), "
              f"{bed['note_onsets_per_s_in_pauses']} note onsets/s in pauses; ducks under the voice: {bed['ducks']} "
              f"(<80 Hz {bed['duck_db_under_80hz']} dB, rise in long pauses {bed['rise_db_inside_long_pauses']} dB)")
    elif bed:
        print("music bed: " + bed.get("note", "not read"))


if __name__ == "__main__":
    main()
