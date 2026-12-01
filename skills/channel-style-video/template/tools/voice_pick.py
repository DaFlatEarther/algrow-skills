#!/usr/bin/env python3
"""Rank candidate voice takes against the channel's narrator (pitch + pitch range + pace; gender/accent you judge from
the voice list and the transcript).
  "$SV_PY" -I tools/voice_pick.py research/ref/pop1.mp4 vo/candidates/ vo/candidates/text.txt [--from 5 --to 95]
Make the candidates first: the same ~300-character paragraph of OUR script voiced by 3-5 Algrow voices into
vo/candidates/<VoiceName>.mp3 (tools/algrow_tts.py). Lower score = closer. Then set the speaking rate so our wpm lands
within ~5 % of the channel's (Stealth speaking_rate 0.85-1.15)."""
import glob, os, subprocess, sys
import numpy as np, librosa

ref, d, txt = sys.argv[1:4]
a0 = float(sys.argv[sys.argv.index("--from") + 1]) if "--from" in sys.argv else 5.0
a1 = float(sys.argv[sys.argv.index("--to") + 1]) if "--to" in sys.argv else 95.0
SR = 16000


def load(p, a=None, b=None):
    cmd = ["ffmpeg", "-loglevel", "error"] + (["-ss", str(a), "-to", str(b)] if a is not None else []) + ["-i", p, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).copy()


def pitch(y):
    f0, v, _ = librosa.pyin(y, fmin=65, fmax=400, sr=SR, frame_length=1024, hop_length=320)
    f = f0[v & ~np.isnan(f0)]
    return (float(np.median(f)), float(np.percentile(f, 90) / max(1, np.percentile(f, 10)))) if len(f) else (0, 1)


def wpm_of(y, words):
    yt, _ = librosa.effects.trim(y, top_db=35)
    return words / (len(yt) / SR) * 60


r = load(ref, a0, a1)
rp, rr = pitch(r)
# reference pace: from the scan if available
ref_wpm = None
mj = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(ref))), "scan")
for m in glob.glob(os.path.join(mj, "*", "metrics.json")):
    import json
    w = json.load(open(m)).get("audio", {}).get("wpm")
    if w:
        ref_wpm = ref_wpm or w
print(f"channel narrator: pitch {rp:.0f} Hz, range x{rr:.2f}, pace {ref_wpm or '?'} wpm")
n = len(open(txt).read().split())
rows = []
for p in sorted(glob.glob(os.path.join(d, "*.mp3")) + glob.glob(os.path.join(d, "*.wav"))):
    y = load(p)
    cp, cr = pitch(y)
    wpm = wpm_of(y, n)
    semis = abs(12 * np.log2(max(cp, 1) / max(rp, 1)))
    score = semis + abs(cr - rr) * 4 + (abs(wpm - ref_wpm) / 15 if ref_wpm else 0)
    rows.append((score, os.path.basename(p), cp, cr, wpm))
for s, name, cp, cr, wpm in sorted(rows):
    print(f"{s:5.2f}  {name:28s} pitch {cp:4.0f} Hz ({cp - rp:+.0f})  range x{cr:.2f}  {wpm:4.0f} wpm" + (f" -> speaking_rate ~{ref_wpm / wpm:.2f}" if ref_wpm else ""))
