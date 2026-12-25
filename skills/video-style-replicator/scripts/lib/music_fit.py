"""Which music track carries a voice, and sounds like the channel's own bed?

    python mix_audio.py music TRACK.mp3 [TRACK2.mp3 ...] [--ref "reap/sweep/*.mp4"] [--clips 12] [--seconds 150]
        [--out music.json]

A tag ("dark", "tense") does not say whether a track holds under a voice for minutes. These numbers do. Per track, first
--seconds of it (give the length its part of the film needs):
  beat    tempo in bpm from the pulse at 30 to 90 Hz, "-" when there is no clear one
  notes   note starts per second: under 2.5 the track is a drone or a slow pad
  secs    seconds of music, without the fade and the silence at its end (shown with the name)
  holes   % of the seconds 8 dB or more under the track's own median: the bed goes away and comes back
  swing   dB between its loud and its quiet seconds (90th minus 10th percentile): over 8 it pumps under the voice
  start   dB of its first 15 s against the median: under -6 the opening of the film stays empty
  tone    centre of its spectrum in Hz: high = it sits where the voice sits
With --ref (clips of the channel that have sound; the voice may speak in them), the bed is read in the pauses of the voice:
its tone, its level under the voice, and the tempo from the low end where a voice has little. A voice laid over known tracks
gave their tone back within 5 % and their level within 3 dB; the tempos called clear were right, and voices alone gave none.
Notes, holes and swing cannot be read under a voice, so they are judged on the track alone. At most --clips clips (12), spread
over the list, 100 s of each; give 6 or more, with fewer the tone is not judged.
fits = no hole, no swing, no empty start, a tone inside the channel's range, and movement when the channel's music has a beat.
Tempo is shown, not judged: one channel uses many. The numbers sort tracks; the ear decides between those that fit.
"""
import glob
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

import sound_map as sm
from priority import run

HOLES, SWING, START, NOTES = 5.0, 8.0, -6.0, 2.5        # % / dB / dB / per second
FEW = 6                                                 # clips: with less the channel's range is chance, shown but not judged


def load(path, seconds):
    p = run(["ffmpeg", "-nostdin", "-v", "error", "-t", str(seconds), "-i", str(path), "-vn", "-ac", "1", "-ar", str(sm.SR), "-f", "f32le", "-"])
    return np.frombuffer(p.stdout, np.float32).copy()


def beat(x):
    """(bpm, how far it stands out, strength) of the 30-90 Hz pulse: autocorrelation read at 1, 2, 3, 4, 6 and 8 beats"""
    if len(x) < 20 * sm.SR:
        return None
    y = sosfiltfilt(butter(4, [30, 90], btype="band", fs=sm.SR, output="sos"), x)
    h = sm.SR // 100
    e = np.sqrt((y[: len(y) // h * h].reshape(-1, h) ** 2).mean(axis=1))
    if e.max() < 1e-5:
        return None
    lv = np.log(e + 0.03 * np.percentile(e, 95) + 1e-9)
    d = np.maximum(lv[4:] - lv[:-4], 0)
    d = d - np.convolve(d, np.ones(200) / 200, "same")
    size = 2 ** int(np.ceil(np.log2(2 * len(d))))
    ac = np.fft.irfft(np.abs(np.fft.rfft(d, size)) ** 2)[: len(d) // 2]
    ac = ac / (ac[0] + 1e-12)
    rate = sm.SR / h
    bpm = np.arange(60, 181, 0.5)
    sc = []
    for b in bpm:
        at = [int(round(60 * rate / b * m)) for m in (1, 2, 3, 4, 6, 8)]
        sc.append(np.mean([ac[i - 1:i + 2].max() for i in at if i + 2 < len(ac)]))
    sc = np.array(sc)
    i = int(sc.argmax())
    if i < 2 or i > len(bpm) - 3:                                # at the edge the real tempo may lie outside
        return None
    return float(bpm[i]), float((sc[i] - np.median(sc)) / (np.std(ac[30:]) + 1e-9)), float(sc[i])


def tone(spec, freqs):
    b = (freqs > 20) & (freqs < 10000)
    return float((freqs[b] * spec[b]).sum() / (spec[b].sum() + 1e-20))


def read_track(path, x, ended=False):
    x = x.astype(float)
    if len(x) < 20 * sm.SR:
        return None
    lead = np.flatnonzero(np.abs(x) > 1e-3)
    x = x[lead[0]:(lead[-1] + 1 if ended else None)] if len(lead) else x      # the mix starts a track at its first sound too
    n = len(x) // sm.SR
    lv = 20 * np.log10(np.sqrt((x[: n * sm.SR].reshape(n, sm.SR) ** 2).mean(axis=1)) + 1e-6)
    med = float(np.median(lv))
    if ended:                                                    # the fade and the silence after the last note are no holes
        body = np.flatnonzero(lv >= med - 8)
        n = int(body[-1]) + 1 if len(body) else n
        x, lv = x[: n * sm.SR], lv[:n]
    # note starts: spectral flux at 11 kHz, 93 ms windows every 23 ms, peaks over one standard deviation
    y = resample_poly(x, 1, 2)
    k = np.lib.stride_tricks.sliding_window_view(y, 1024)[::256] * np.hanning(1024)
    s = np.log1p(50 * np.abs(np.fft.rfft(k, axis=1)))
    fl = np.maximum(s[1:] - s[:-1], 0).sum(axis=1)
    fl = (fl - np.median(fl)) / (fl.std() + 1e-9)
    notes = ((fl[1:-1] > fl[:-2]) & (fl[1:-1] >= fl[2:]) & (fl[1:-1] > 1)).sum() / (len(y) / 11025)
    p = beat(x)
    clear = bool(p and p[1] >= 2.5 and p[2] >= 0.1)
    return dict(track=Path(path).name, seconds=round(len(x) / sm.SR), beat_bpm=round(p[0]) if clear else None,
                notes_per_s=round(float(notes), 1), holes_pct=round(float((lv < med - 8).mean() * 100), 1),
                swing_db=round(float(np.percentile(lv, 90) - np.percentile(lv, 10)), 1), start_db=round(float(lv[:15].mean() - med), 1),
                tone_hz=round(tone(np.median(sm.stft(x) ** 2, axis=0), np.fft.rfftfreq(sm.NFFT, 1 / sm.SR))))


def read_channel(clips, kw):
    """the bed under the channel's voice, clip by clip"""
    freqs = np.fft.rfftfreq(sm.NFFT, 1 / sm.SR)
    d = np.zeros(48000)
    d[0] = 1
    ear = np.interp(freqs, np.arange(24001), np.abs(np.fft.rfft(kw(d))) ** 2)      # the K-weighting of BS.1770, per bin
    rows = []
    for f, x in ((c, load(c, 100)) for c in clips):
        if len(x) < 20 * sm.SR:
            continue
        s = sm.stft(x)
        bed = sm.music_bed(x, s, freqs, [], False)
        if not bed or bed.get("db_under_voice") is None or bed["bed_dbfs_median"] < -65:
            continue
        pause = bed["_pause"]
        heard = (s ** 2 * ear).sum(axis=1)
        p = beat(x.astype(float))
        rows.append(dict(clip=Path(f).name, tone_hz=round(tone(np.median(s[pause] ** 2, axis=0), freqs)),
                         under_voice_db=round(float(10 * np.log10(heard[~pause].mean() / (np.median(heard[pause]) + 1e-20))), 1),
                         beat_bpm=round(p[0]) if p and p[1] >= 2.5 else None))
    return rows


def judge(t, ch):
    why = []
    if t["holes_pct"] > HOLES:
        why.append(f"holes: {t['holes_pct']:.0f} % of it drops away")
    if t["swing_db"] > SWING:
        why.append(f"swings {t['swing_db']:.0f} dB")
    if t["start_db"] < START:
        why.append(f"starts {-t['start_db']:.0f} dB too quiet")
    if ch and ch["clips"] >= FEW:
        lo, hi = ch["tone_range_hz"]
        if t["tone_hz"] < lo:
            why.append(f"darker than the channel ({lo} to {hi} Hz)")
        if t["tone_hz"] > hi:
            why.append(f"brighter than the channel ({lo} to {hi} Hz)")
    still = t["notes_per_s"] < NOTES and not t["beat_bpm"]
    if still and (not ch or ch["clips"] < FEW or ch["with_beat"] >= ch["clips"] / 3):
        why.append("a drone, " + ("the channel's music has a beat" if ch and ch["clips"] >= FEW else "right only if the channel uses one"))
    return why


def main(tracks, refs, seconds, most, out, kw):
    def files(patterns):
        return [g for p in patterns for g in (sorted(glob.glob(p)) or [p])]
    ch, rows = None, []
    if refs:
        clips = files(refs)
        if len(clips) > most:
            clips = [clips[i] for i in np.linspace(0, len(clips) - 1, most).round().astype(int)]
        rows = read_channel(clips, kw)
        if not rows:
            print("no clip of the channel has sound with pauses to read: give longer clips, with their audio")
            return 2
        q = lambda k, p: float(np.percentile([r[k] for r in rows], p))      # noqa: E731
        beats = sorted(r["beat_bpm"] for r in rows if r["beat_bpm"])
        ch = dict(clips=len(rows), tone_hz=round(q("tone_hz", 50)), tone_range_hz=[round(q("tone_hz", 10) / 1.25), round(q("tone_hz", 90) * 1.25)],
                  under_voice_db=round(q("under_voice_db", 50), 1), with_beat=len(beats), beats_bpm=beats)
        print(f"channel, {ch['clips']} clips: bed {ch['under_voice_db']} dB under the voice in its pauses, tone {ch['tone_hz']} Hz "
              f"(accepted {ch['tone_range_hz'][0]} to {ch['tone_range_hz'][1]}), clear beat in {len(beats)}"
              + (f" ({beats[0]} to {beats[-1]} bpm)" if beats else "")
              + (f". Under {FEW} clips: the tone is shown, not judged" if len(rows) < FEW else ""))
    print(f"{'track':34s} beat  notes/s  holes%  swing  start  tone")
    res = []
    for f in files(tracks):
        x = load(f, seconds)
        t = read_track(f, x, ended=len(x) < (seconds - 0.5) * sm.SR)
        if not t:
            print(f"{Path(f).name[:33]:34s} unreadable or under 20 s")
            continue
        t["why_not"] = judge(t, ch)
        t["fits"] = not t["why_not"]
        res.append(t)
        print(f"{t['track'][:27] + ' ' + str(t['seconds']) + ' s':34s} {t['beat_bpm'] or '-':>4}  {t['notes_per_s']:7.1f} {t['holes_pct']:7.0f} {t['swing_db']:6.1f} {t['start_db']:6.1f} "
              f"{t['tone_hz']:5d}  " + ("FITS" if t["fits"] else "no: " + "; ".join(t["why_not"])))
    if out:
        Path(out).write_text(json.dumps(dict(channel=ch, clips=rows, tracks=res), indent=1), encoding="utf-8")
    good = sum(t["fits"] for t in res)
    print(f"{good} of {len(res)} fit" + (": listen to them under the voice and choose by ear" if good else ": look for other tracks"))
    return 0 if good else 1
