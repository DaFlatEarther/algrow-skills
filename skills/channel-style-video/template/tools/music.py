#!/usr/bin/env python3
"""Licensed music for the user's videos: Kevin MacLeod / incompetech (CC BY 4.0 - free in monetised videos WITH the credit
line in the description). 1,400+ tracks searchable by feel; downloads on demand.

  "$SV_PY" -I tools/music.py search --feel "Dark,Suspenseful" [--avoid "Humorous,Bouncy"] [--bpm 70-110]
                                     [--min 120] [--words "piano,ambient,drone"] [--n 15]
  "$SV_PY" -I tools/music.py get "Track Title"            -> music/<Track Title>.mp3 + credit in script/music_credits.txt
  "$SV_PY" -I tools/music.py profile music/<file>.mp3     -> loudness per 10 s + tempo (pick a start point / section)

Feels in the catalogue: Dark, Grooving, Relaxed, Bright, Calming, Bouncy, Driving, Mysterious, Intense, Eerie,
Unnerving, Somber, Mystical, Uplifting, Humorous, Epic, Action, Suspenseful, Aggressive.
If the channel uses music this catalogue can't match (e.g. trending phonk, lo-fi beats, famous film scores), say so
in the delivery note - never download copyrighted music."""
import json, os, sys, re, urllib.parse
import requests

PROJ = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.environ.get("SV_SKILL") or os.path.expanduser("~/.claude/skills/channel-style-video")
CAT = os.path.join(SKILL, "library", "incompetech_pieces.json")
URL = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/"


def catalog():
    if not os.path.exists(CAT):
        r = requests.get("https://incompetech.com/music/royalty-free/pieces.json", timeout=60)
        r.raise_for_status()
        os.makedirs(os.path.dirname(CAT), exist_ok=True)
        open(CAT, "wb").write(r.content)
    return json.load(open(CAT))


def secs(s):
    try:
        h, m, x = [int(v) for v in s.split(":")]
        return h * 3600 + m * 60 + x
    except Exception:
        return 0


def arg(name, default=None):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


def search():
    want = [f.strip().lower() for f in (arg("--feel", "") or "").split(",") if f.strip()]
    avoid = [f.strip().lower() for f in (arg("--avoid", "") or "").split(",") if f.strip()]
    words = [w.strip().lower() for w in (arg("--words", "") or "").split(",") if w.strip()]
    bpm = arg("--bpm"); mn = float(arg("--min", 0)); n = int(arg("--n", 15))
    lo, hi = (0, 999)
    if bpm:
        lo, hi = [float(x) for x in bpm.split("-")]
    rows = []
    for p in catalog():
        feel = [f.strip().lower() for f in str(p.get("feel", "")).split(",")]
        if any(a in feel for a in avoid):
            continue
        try:
            b = float(p.get("bpm") or 0)
        except ValueError:
            b = 0
        if bpm and not (lo <= b <= hi):
            continue
        L = secs(p.get("length", "0:0:0"))
        if L < mn:
            continue
        text = (str(p.get("description", "")) + " " + str(p.get("instruments", "")) + " " + p["title"]).lower()
        score = sum(2 for f in want if f in feel) + sum(1 for w in words if w in text)
        if want and not any(f in feel for f in want):
            continue
        rows.append((score, L, p))
    rows.sort(key=lambda r: (-r[0], -min(r[1], 300)))
    for score, L, p in rows[:n]:
        d = re.sub(r"\s+", " ", str(p.get("description", "")))[:110]
        print(f"{p['title']} | {p.get('feel')} | {p.get('bpm')} bpm | {p.get('length')} | {p.get('instruments')} | {d}")
    if not rows:
        print("no match - loosen --feel / --bpm / --min")


def get(title):
    p = next((x for x in catalog() if x["title"].lower() == title.lower()), None)
    if not p:
        print(f"not in the catalogue: {title!r}"); sys.exit(1)
    os.makedirs(os.path.join(PROJ, "music"), exist_ok=True)
    out = os.path.join(PROJ, "music", p["filename"])
    if not os.path.exists(out):
        r = requests.get(URL + urllib.parse.quote(p["filename"]), timeout=180)
        if r.status_code != 200 or len(r.content) < 50000:
            print(f"download failed ({r.status_code}) for {p['filename']}"); sys.exit(2)
        open(out, "wb").write(r.content)
    credit = (f"\"{p['title']}\" Kevin MacLeod (incompetech.com)\nLicensed under Creative Commons: By Attribution 4.0 License\n"
              "http://creativecommons.org/licenses/by/4.0/")
    cf = os.path.join(PROJ, "script", "music_credits.txt")
    os.makedirs(os.path.dirname(cf), exist_ok=True)
    have = open(cf).read() if os.path.exists(cf) else ""
    if p["title"] not in have:
        open(cf, "a").write(credit + "\n\n")
    print(f"music/{p['filename']}  ({p.get('length')}, {p.get('bpm')} bpm, {p.get('feel')})")


def profile(path):
    import numpy as np, librosa
    y, sr = librosa.load(path, sr=22050, mono=True)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    print(f"{path}: {len(y) / sr:.0f}s, tempo ~{float(np.atleast_1d(tempo)[0]):.0f} bpm")
    hop = sr * 10
    for i in range(0, len(y), hop):
        seg = y[i:i + hop]
        db = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        print(f"  {i // sr // 60}:{i // sr % 60:02d}  {db:6.1f} dB  " + "#" * max(0, int((db + 40) / 1.5)))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "search":
        search()
    elif cmd == "get":
        get(sys.argv[2])
    elif cmd == "profile":
        profile(sys.argv[2])
    else:
        print(__doc__)
