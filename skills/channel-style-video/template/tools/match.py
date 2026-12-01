#!/usr/bin/env python3
"""MATCH CHECK: our video vs the MASTER, second by second - find what is missing / different, so it gets fixed before
the user sees it. Run it on a draft render (fast) or the final MP4:

  tools/sv render out/draft.mp4 --scale=0.5        (half-size draft, ~4x faster than the final)
  tools/sv match out/draft.mp4 [--ref research/ref/pop1.mp4] [--len 60]

Writes qa/match/:
  sheet_*.jpg      reference | ours, the same second side by side (every 1 s for the first --len s, then every 15 s)
  trans_*.jpg      0.2-s strips around the master's flashes / dips (easy to miss on 1-s sheets)
  report.md        numbers for both (pace, motion, static stretches, flashes / dips, brightness, colour, sound effects)
                   + OUR static stretches with the shot that is on screen + the checklist to fill in
Then: open every sheet, fill qa/match_fixes.md (references/qa.md "Match check"), fix, rebuild, render, run it again.
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw

PROJ = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(PROJ, "qa", "match")


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def dur(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def gray(src, t0, t1, fps=10, w=160, h=90):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-to", str(t1), "-i", src, "-vf",
                        f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(-1, h, w).astype(np.float32)


def rgb(src, t0, t1, fps=2, w=96, h=54):
    b = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-to", str(t1), "-i", src, "-vf",
                        f"fps={fps},scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(-1, h, w, 3).astype(np.float32) / 255


def grab(src, t, out, w=480):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", f"scale={w}:-2", out])


def stats(src, L):
    F = gray(src, 0, L)
    d = np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))
    br = F.mean(axis=(1, 2))
    cuts = [i / 10 for i in range(1, len(d)) if d[i - 1] > 22 and d[i - 1] > 3 * np.median(d[max(0, i - 6):i + 6])]
    merged = []
    for c in cuts:
        if not merged or c - merged[-1] > 0.35:
            merged.append(c)
    mot = []
    for s in range(int(len(d) / 10)):
        seg = d[s * 10:(s + 1) * 10]; seg = seg[seg < 22]
        mot.append(float(seg.mean()) if len(seg) else 0.0)
    mot = np.array(mot)
    # a flash / dip is SHORT: the picture on both sides (0.4 s before and after) is clearly darker / brighter
    flashes = [round(i / 10, 1) for i in range(4, len(br) - 4) if br[i] > 150 and br[i] - max(br[i - 4], br[i + 4]) > 40]
    dips = [round(i / 10, 1) for i in range(4, len(br) - 4) if br[i] < 15 and min(br[i - 4], br[i + 4]) - br[i] > 30]
    C = rgb(src, 0, L)
    mx, mn = C.max(axis=3), C.min(axis=3)
    sat = float(np.mean((mx - mn) / np.maximum(mx, 1e-3)))
    runs, cur = [], None
    for i, m in enumerate(mot):
        if m < 0.6:
            cur = [i, i + 1] if cur is None else [cur[0], i + 1]
        else:
            if cur and cur[1] - cur[0] >= 2:
                runs.append(tuple(cur))
            cur = None
    if cur and cur[1] - cur[0] >= 2:
        runs.append(tuple(cur))
    first30 = [c for c in merged if c < 30]
    return {"cuts": merged, "cuts_first30": len(first30), "avg_shot_first30": round(30 / (len(first30) + 1), 2),
            "avg_shot": round(L / (len(merged) + 1), 2), "motion_median": round(float(np.median(mot)), 2),
            "static_share": round(float(np.mean(mot < 0.6)), 2), "static_runs": runs, "flashes": dedupe(flashes),
            "dips": dedupe(dips), "brightness": round(float(br.mean() / 255), 3), "saturation": round(sat, 3), "motion": mot}


def dedupe(ts):
    out = []
    for t in ts:
        if not out or t - out[-1] > 0.5:
            out.append(t)
    return out


def ocr_pops(src, L):
    """times where NEW on-screen text appears in the reference (label / card / title pops), 2 fps OCR"""
    try:
        from ocrmac import ocrmac
    except Exception:
        return []
    pops, prev = [], set()
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-t", str(L), "-vf", "fps=2,scale=960:-2", f"{td}/f%05d.jpg"])
        for i, f in enumerate(sorted(os.listdir(td))):
            try:
                res = ocrmac.OCR(os.path.join(td, f), recognition_level="fast").recognize()
            except Exception:
                continue
            cur = {re.sub(r"[^a-z0-9]", "", r[0].lower()) for r in res if len(re.sub(r"[^a-z0-9]", "", r[0].lower())) >= 3}
            new = cur - prev
            # a POP = a new text block (label / card / screen), not a line that keeps typing out:
            # most of what is on screen now must be new, and at least 2 new words
            if i > 0 and len(new) >= 2 and len(new) >= 0.6 * len(cur):
                pops.append(round(i / 2, 1))
            prev = cur
    return dedupe(pops)


def sfx_test(src, times, L):
    import librosa
    sr = 22050
    y = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-t", str(L + 2), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                                     capture_output=True).stdout, np.float32)
    if len(y) < sr:
        return None
    S = np.abs(librosa.stft(y, n_fft=1024, hop_length=256)); fr = librosa.fft_frequencies(sr=sr, n_fft=1024)
    on = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[fr > 5000]), sr=sr, hop_length=256)
    t = librosa.frames_to_time(np.arange(len(on)), sr=sr, hop_length=256)
    pk = lambda x: float(on[(t > x - 0.5) & (t < x + 0.5)].max()) if ((t > x - 0.5) & (t < x + 0.5)).any() else 0.0
    base = np.array([pk(x) for x in np.random.default_rng(0).uniform(1, L, 300)])
    loud = [x for x in times if np.mean(base < pk(x)) >= 0.75]
    return len(loud), len(times)


def shot_at(tl, sec):
    fps = tl.get("fps", 30)
    for s in tl.get("shots", []):
        if s["from_"] / fps <= sec < (s["from_"] + s["dur"]) / fps:
            src = (s.get("media") or [{}])[0].get("src", "") if s.get("media") else s.get("src", "")
            return f"{s['id']} {s.get('layout', '')} {os.path.basename(str(src))}"
    return "?"


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("--"):
        print(__doc__); sys.exit(2)
    ours = sys.argv[1]
    ref = arg("--ref", os.path.join(PROJ, "research", "ref", "pop1.mp4"))
    do, dr = dur(ours), dur(ref)
    L = min(float(arg("--len", 60)), do, dr)
    os.makedirs(OUTD, exist_ok=True)
    for f in os.listdir(OUTD):
        os.remove(os.path.join(OUTD, f))
    # ---- sheets
    times = [float(t) for t in range(0, int(L))] + [float(t) for t in range(int(L) + 15, int(min(do, dr)) - 1, 15)]
    fdir = tempfile.mkdtemp()
    for t in times:
        grab(ref, t, f"{fdir}/r_{t:07.1f}.jpg"); grab(ours, t, f"{fdir}/o_{t:07.1f}.jpg")
    per = 16
    for n, s in enumerate(range(0, len(times), per)):
        chunk = times[s:s + per]; rows = (len(chunk) + 1) // 2
        sh = Image.new("RGB", (4 * 480 + 30, rows * 270), (15, 15, 15)); d = ImageDraw.Draw(sh)
        for i, t in enumerate(chunk):
            x, y = (i % 2) * 990, (i // 2) * 270
            for k, (pre, lab, col) in enumerate((("r", "MASTER", (120, 200, 255)), ("o", "OURS", (255, 210, 0)))):
                p = f"{fdir}/{pre}_{t:07.1f}.jpg"
                if os.path.exists(p):
                    sh.paste(Image.open(p).resize((480, 270)), (x + k * 480, y))
                d.rectangle([x + k * 480, y, x + k * 480 + 112, y + 18], fill=(0, 0, 0)); d.text((x + k * 480 + 4, y + 3), f"{lab} {t:.0f}s", fill=col)
        sh.save(os.path.join(OUTD, f"sheet_{n + 1}.jpg"), quality=82)
    # ---- numbers
    R, O = stats(ref, L), stats(ours, L)
    # strips around the master's flashes / dips
    for j, t in enumerate((R["flashes"] + R["dips"])[:6]):
        strip = Image.new("RGB", (8 * 240, 135)); d = ImageDraw.Draw(strip)
        for i in range(8):
            tt = max(0, t - 0.6 + i * 0.2); grab(ref, tt, f"{fdir}/s.jpg", 240)
            strip.paste(Image.open(f"{fdir}/s.jpg").resize((240, 135)), (i * 240, 0)); d.text((i * 240 + 3, 3), f"{tt:.1f}", fill=(255, 255, 0))
        strip.save(os.path.join(OUTD, f"trans_{j + 1}.jpg"), quality=85)
    tl = json.load(open(os.path.join(PROJ, "studio", "src", "timeline.json")))
    style = {}
    try:
        style = json.load(open(os.path.join(PROJ, "research", "style.json")))
    except Exception:
        pass
    pops = ocr_pops(ref, L)
    st = sfx_test(ref, pops, L) if len(pops) >= 4 else None
    rep_sfx = ""
    br = os.path.join(PROJ, "edit", "build_report.md")
    if os.path.exists(br):
        m = re.search(r"(\d+) sound effects", open(br).read()); rep_sfx = m.group(1) if m else ""
    L_ = []
    w = L_.append
    w(f"# Match check - ours vs the master, first {L:.0f} s (+ every 15 s after)\n")
    w(f"master: {os.path.relpath(ref, PROJ)}   ours: {ours}\n")
    w("| | MASTER | OURS | look at |\n|---|---|---|---|")
    rows = [("cuts in first 30 s", R["cuts_first30"], O["cuts_first30"], "hook pace"),
            ("avg shot, first 30 s", R["avg_shot_first30"], O["avg_shot_first30"], "hook pace"),
            (f"avg shot, first {L:.0f} s", R["avg_shot"], O["avg_shot"], "pace"),
            ("median motion (frame change)", R["motion_median"], O["motion_median"], "stills / maps / text cards that don't move"),
            ("share of near-static seconds", R["static_share"], O["static_share"], "keep within ~+0.10 of the master"),
            ("white flashes at (s)", R["flashes"] or "-", O["flashes"] or "-", "trans_*.jpg - copy them where the master has them"),
            ("dips to black at (s)", R["dips"] or "-", O["dips"] or "-", ""),
            ("brightness", R["brightness"], O["brightness"], "theme.look"), ("saturation", R["saturation"], O["saturation"], "theme.look")]
    for a, b, c, e in rows:
        w(f"| {a} | {b} | {c} | {e} |")
    if st:
        w(f"| graphics with a sound | {st[0]}/{st[1]} text pops stand out in the audio | {rep_sfx or '?'} sound effects in our mix (sfx.auto = {style.get('sfx', {}).get('auto', True)}) | "
          + ("master's TEXT pops are silent -> no sounds on labels / typed text (screen changes + glitches may still have one: tools/sv sfxcheck at those times)" if st[0] < st[1] / 2 else "master puts sounds on its graphics") + " |")
    else:
        w(f"| graphics with a sound | not measured (run tools/sv sfxcheck with pop times) | {rep_sfx or '?'} sound effects in our mix | |")
    w("\n## Our near-static stretches (2 s+) - give them motion like the master (push, animated graphic, moving background)")
    fps = tl.get("fps", 30)
    for a, b in O["static_runs"] or []:
        w(f"- {a}-{b} s: {shot_at(tl, a + 0.5)}")
    if not O["static_runs"]:
        w("- none")
    w("\n## Checklist - answer EVERY line in qa/match_fixes.md (MATCH / FIX: what + how), looking at sheet_*.jpg")
    for q in ["Pictures: same kind of source on screen at the same moment (moving footage vs stills vs maps vs cards)? Stills share close to the master's?",
              "Graphics: every graphic the master shows in this stretch has our equivalent (same position, size, colours, how it animates IN)? Sizes measured, not guessed?",
              "Maps / charts: do the master's MOVE (lines drawing on, fills growing, slow push)? Do ours?",
              "Text lines / questions: words appear in sync with the voice? key word bigger / heavier? flash or dip into them (trans_*.jpg)?",
              "Tags / labels: only where the master uses them, and true for the picture (era tags over footage of that era, names only on that person)?",
              "Transitions: hard cuts vs flashes / dips at the same kind of moment?",
              "Sound: sound effects only if the master has them (table above); music bed level and mood; silence moments?",
              "Colour / grade, vignette, logo bug, safe margins - same at a glance?",
              "Hook structure: same beats in the same order and at about the same times (cold fact, event, map, record, question, channel intro / promise)?",
              "Anything in OURS the master never does? (remove it)"]:
        w(f"- [ ] {q}")
    open(os.path.join(OUTD, "report.md"), "w").write("\n".join(L_) + "\n")
    print("\n".join(L_[:16 + (1 if st else 1)]))
    print(f"\n-> {os.path.relpath(OUTD, PROJ)}/report.md, sheet_*.jpg ({len(range(0, len(times), per))}), trans_*.jpg")


if __name__ == "__main__":
    main()
