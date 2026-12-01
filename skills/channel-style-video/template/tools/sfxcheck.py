#!/usr/bin/env python3
"""Does the channel put sound effects on its graphics? Measure, don't guess.

  tools/sv sfxcheck research/ref/pop1.mp4 15.1,16.6,17.6,37.5,48.6 [--win 0.25]

Give the times (seconds in the reference) where a label / card / title pops on (read them off the scan sheets). For
each time it compares the high-frequency attack (clicks, pops, whooshes live above ~5 kHz) in a +-win window with 400
random windows of the same video. Pops that sit in the top ~25 % = a sound is likely there; most pops below the
median = the graphics are silent -> style.json "sfx": {"auto": false} (or only the actions that measured loud).
"""
import subprocess, sys
import numpy as np, librosa


def main():
    if len(sys.argv) < 3:
        print(__doc__); sys.exit(2)
    src, times = sys.argv[1], [float(x) for x in sys.argv[2].split(",") if x.strip()]
    win = float(sys.argv[sys.argv.index("--win") + 1]) if "--win" in sys.argv else 0.25
    end = max(times) + 10
    sr = 22050
    y = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-t", str(end), "-vn", "-ac", "1", "-ar", str(sr),
                                      "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=256))
    fr = librosa.fft_frequencies(sr=sr, n_fft=1024)
    on = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[fr > 5000]), sr=sr, hop_length=256)
    t = librosa.frames_to_time(np.arange(len(on)), sr=sr, hop_length=256)

    def peak(x):
        m = (t > x - win) & (t < x + win)
        return float(on[m].max()) if m.any() else 0.0
    rnd = np.random.default_rng(0).uniform(2, end - 2, 400)
    base = np.array([peak(x) for x in rnd])
    hits = 0
    for x in times:
        p = peak(x); pct = float(np.mean(base < p) * 100)
        loud = pct >= 75; hits += loud
        print(f"  {x:7.2f}s  attack {p:6.2f}  louder than {pct:3.0f}% of random moments" + ("   <- sound likely" if loud else ""))
    share = hits / max(1, len(times))
    print(f"\n{hits}/{len(times)} pops stand out. " + ("The channel puts sounds on its graphics - keep sfx (match the category by ear-free "
          "guess: click / pop for labels, whoosh for cards)." if share >= 0.5 else
          "Most pops are silent -> set style.json sfx.auto = false (graphics appear without sound effects)."))


if __name__ == "__main__":
    main()
