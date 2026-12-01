#!/usr/bin/env python3
"""Measure a reference video's editing style -> numbers + contact sheets Claude reads to write the style spec.

  "$SV_PY" -I tools/scan.py research/ref/pop1.mp4 research/scan/pop1 [--detail full|light] [--subs file.vtt]

Writes into the out dir:
  metrics.json   cuts (scene changes), shot lengths overall / hook / per minute, on-screen text (captions vs graphics:
                 position, size, words, case, colours), colour look (brightness, saturation, contrast, black & white,
                 warm/cool, letterbox, vignette), audio (loudness, narration wpm, pauses, pitch, music-bed level)
  summary.md     the same, readable
  sheet_hook_*.jpg   0-30 s every 0.5 s (full) / 1 s (light), then 30-90 s every 2 s - LOOK at these
  sheet_body_*.jpg   one frame from the middle of shots across the rest of the video
  stills/        full-size frames with text on them (caption / title close-ups)
  transcript.txt the words (subtitles if given, else Whisper on the first 3 minutes) for the script structure
Numbers are measurements, not the style - always look at the sheets too (zooms, transitions, layouts, graphics)."""
import json, os, re, subprocess, sys, tempfile, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

args = sys.argv[1:]
if len(args) < 2:
    print(__doc__); sys.exit(2)
VID, OUT = args[0], args[1]
DETAIL = args[args.index("--detail") + 1] if "--detail" in args else "full"
SUBS = args[args.index("--subs") + 1] if "--subs" in args else None
os.makedirs(os.path.join(OUT, "stills"), exist_ok=True)
FONT = None
for fp in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
    if os.path.exists(fp):
        FONT = ImageFont.truetype(fp, 20); break
FONT = FONT or ImageFont.load_default()


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def probe(p):
    j = json.loads(sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", p]).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    num, den = (v.get("avg_frame_rate") or "30/1").split("/")
    return {"dur": float(j["format"]["duration"]), "w": int(v["width"]), "h": int(v["height"]),
            "fps": round(float(num) / max(1.0, float(den)), 2), "audio": any(s["codec_type"] == "audio" for s in j["streams"])}


def frame(t, w=480):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", VID, "-frames:v", "1", "-vf", f"scale={w}:-2",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if not r.stdout:
        return None
    import io
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def sheet(times, prefix, cols=4, per=20, w=480):
    names = []
    for s in range(0, len(times), per):
        chunk = times[s:s + per]
        ims = [(t, frame(t, w)) for t in chunk]
        ims = [(t, im) for t, im in ims if im is not None]
        if not ims:
            continue
        fw, fh = ims[0][1].size
        rows = math.ceil(len(ims) / cols)
        sh_ = Image.new("RGB", (cols * (fw + 4), rows * (fh + 4)), (12, 12, 12))
        d = ImageDraw.Draw(sh_)
        for i, (t, im) in enumerate(ims):
            x, y = (i % cols) * (fw + 4), (i // cols) * (fh + 4)
            sh_.paste(im.resize((fw, fh)), (x, y))
            d.rectangle([x, y + fh - 26, x + 74, y + fh], fill=(0, 0, 0))
            d.text((x + 4, y + fh - 24), f"{int(t // 60)}:{t % 60:04.1f}", fill=(255, 220, 60), font=FONT)
        n = os.path.join(OUT, f"{prefix}_{s // per + 1:02d}.jpg")
        sh_.save(n, quality=82)
        names.append(os.path.basename(n))
    return names


meta = probe(VID)
DUR = meta["dur"]
print(f"{VID}: {DUR:.0f}s {meta['w']}x{meta['h']} {meta['fps']} fps")

# ------------------------------------------------------------------ cuts
r = sh(["ffmpeg", "-hide_banner", "-i", VID, "-an", "-vf", "scale=320:-2,scdet=threshold=9:sc_pass=1,metadata=print:file=-", "-f", "null", "-"])
cuts = []
cur_t = None
for ln in r.stdout.splitlines():
    m = re.search(r"pts_time:([\d.]+)", ln)
    if m:
        cur_t = float(m.group(1)); continue
    m = re.search(r"lavfi\.scd\.score=([\d.]+)", ln)
    if m and cur_t is not None:
        cuts.append((round(cur_t, 3), float(m.group(1))))
cut_t = [c[0] for c in cuts if c[0] > 0.2]
# merge flickers closer than 4 frames
merged = []
for t in cut_t:
    if not merged or t - merged[-1] > 4 / max(1, meta["fps"]):
        merged.append(t)
bounds = [0.0] + merged + [DUR]
shots = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] - bounds[i] > 0.05]
lens = np.array([b - a for a, b in shots]) if shots else np.array([DUR])


def stats(ls):
    if not len(ls):
        return None
    return {"n": int(len(ls)), "avg": round(float(np.mean(ls)), 2), "median": round(float(np.median(ls)), 2),
            "p10": round(float(np.percentile(ls, 10)), 2), "p90": round(float(np.percentile(ls, 90)), 2),
            "under_1s": round(float(np.mean(np.array(ls) < 1.0)), 2), "over_6s": round(float(np.mean(np.array(ls) > 6.0)), 2)}


def window(a, b):
    return [min(e, b) - max(s, a) for s, e in shots if e > a and s < b and min(e, b) - max(s, a) > 0.05]


per_min = []
for m0 in range(0, int(math.ceil(DUR / 60))):
    per_min.append(sum(1 for t in merged if m0 * 60 <= t < (m0 + 1) * 60))
pace = {"all": stats(lens), "first_30s": stats(window(0, 30)), "first_60s": stats(window(0, 60)),
        "after_60s": stats(window(60, DUR)), "cuts_per_min_series": per_min,
        "cuts_per_min": round(len(merged) / max(1e-6, DUR / 60), 1),
        "note": "scene-change detection: hard cuts are reliable; slow dissolves / zooms inside one picture are not counted"}
print("cuts:", len(merged), "avg shot", pace["all"]["avg"] if pace["all"] else None)

# ------------------------------------------------------------------ frame samples
hook_end = min(30.0, DUR)
step = 0.5 if DETAIL == "full" else 1.0
hook_t = list(np.arange(0.2, hook_end, step))
mid_t = list(np.arange(30.0, min(90.0, DUR), 2.0)) if DETAIL == "full" else list(np.arange(30.0, min(60.0, DUR), 3.0))
body_shots = [(a, b) for a, b in shots if a >= 90.0] or [(a, b) for a, b in shots if a >= 30.0]
nb = 40 if DETAIL == "full" else 20
if body_shots:
    idx = np.linspace(0, len(body_shots) - 1, min(nb, len(body_shots))).astype(int)
    body_t = [round((body_shots[i][0] + body_shots[i][1]) / 2, 2) for i in sorted(set(idx))]
else:
    body_t = list(np.linspace(30, DUR - 1, nb)) if DUR > 40 else []
sheets = {"hook": sheet(hook_t, "sheet_hook"), "hook2": sheet(mid_t, "sheet_hook_30_90") if mid_t else [], "body": sheet(body_t, "sheet_body")}

# ------------------------------------------------------------------ on-screen text (macOS Vision OCR)
ocr_t = sorted(set([round(t, 1) for t in np.arange(0.5, min(60.0, DUR), 1.0)] + [round(t, 1) for t in body_t]))
texts = []
try:
    from ocrmac import ocrmac
    tmp = tempfile.mkdtemp()
    for t in ocr_t:
        im = frame(t, 1280)
        if im is None:
            continue
        pth = os.path.join(tmp, "f.png"); im.save(pth)
        try:
            res = ocrmac.OCR(pth, recognition_level="accurate").recognize()
        except Exception:
            res = []
        for txt, conf, (x, yb, w, h) in res:
            if conf < 0.5 or len(txt.strip()) < 2:
                continue
            y_top = 1 - yb - h
            box = im.crop((int(x * im.width), int(y_top * im.height), int((x + w) * im.width), int((y_top + h) * im.height)))
            arr = np.asarray(box).reshape(-1, 3).astype(float)
            cols = []
            if len(arr) > 20:
                lum = arr.mean(1)
                hi = arr[lum >= np.percentile(lum, 85)].mean(0); lo = arr[lum <= np.percentile(lum, 15)].mean(0)
                cols = ["#%02x%02x%02x" % tuple(int(c) for c in hi), "#%02x%02x%02x" % tuple(int(c) for c in lo)]
            texts.append({"t": t, "text": txt, "x": round(x, 3), "y": round(y_top, 3), "w": round(w, 3), "h": round(h, 3),
                          "cx": round(x + w / 2, 3), "cy": round(y_top + h / 2, 3), "bright_dark": cols})
except ImportError:
    print("ocrmac missing - on-screen text not measured")

# captions = text boxes centred horizontally in the lower 45 % that recur
cap = [b for b in texts if b["cy"] > 0.55 and abs(b["cx"] - 0.5) < 0.18]
frames_with_cap = len(set(b["t"] for b in cap))
graphics = [b for b in texts if b not in cap]
caption = None
if cap:
    hs = np.array([b["h"] for b in cap]); ys = np.array([b["cy"] for b in cap])
    words = [len(b["text"].split()) for b in cap]
    up = np.mean([b["text"].upper() == b["text"] for b in cap if re.search(r"[A-Za-z]", b["text"])] or [0])
    caption = {"frames_with_captions": round(frames_with_cap / max(1, len(ocr_t)), 2),
               "y_center": round(float(np.median(ys)), 3), "box_height_frac": round(float(np.median(hs)), 3),
               "font_px_at_1080": int(round(float(np.median(hs)) * 1080 * 1.18)),
               "words_per_caption_median": float(np.median(words)), "words_per_caption_max": int(max(words)),
               "uppercase_share": round(float(up), 2), "bright_dark_colours_examples": [b["bright_dark"] for b in cap[:6]],
               "examples": [f"{b['t']}s: {b['text']}" for b in cap[:14]]}
    cv = float(np.std(hs) / max(1e-6, np.mean(hs)))
    caption["verdict"] = ("burned-in captions likely" if caption["frames_with_captions"] >= 0.5 and cv < 0.35
                          else "probably NOT captions (text inside the footage / graphics) - confirm on the sheets")
gfx = {"boxes": len(graphics), "frames_with_graphics_text": round(len(set(b["t"] for b in graphics)) / max(1, len(ocr_t)), 2),
       "examples": [f"{b['t']}s @({b['cx']:.2f},{b['cy']:.2f}) h={b['h']:.3f}: {b['text']}" for b in graphics[:30]]}
# stills with text for close reading (largest caption + some graphics)
keep = sorted(cap, key=lambda b: -b["h"])[:4] + sorted(graphics, key=lambda b: -b["h"])[:4]
for b in keep:
    im = frame(b["t"], 1280)
    if im:
        im.save(os.path.join(OUT, "stills", f"text_{b['t']:07.1f}.jpg"), quality=90)

# ------------------------------------------------------------------ colour look
look_t = body_t[:: max(1, len(body_t) // 24)] if body_t else hook_t[::4]
vals = []
lb = []
for t in look_t:
    im = frame(t, 320)
    if im is None:
        continue
    a = np.asarray(im).astype(float) / 255
    mx, mn = a.max(2), a.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = a @ np.array([0.2126, 0.7152, 0.0722])
    h_ = lum.shape[0]
    rows = lum.mean(1)
    top = 0
    while top < h_ // 4 and rows[top] < 0.04:
        top += 1
    lb.append(top / h_)
    c = lum[h_ // 4: 3 * h_ // 4, lum.shape[1] // 4: 3 * lum.shape[1] // 4].mean()
    corners = np.mean([lum[:h_ // 6, :lum.shape[1] // 6].mean(), lum[-h_ // 6:, -lum.shape[1] // 6:].mean()])
    vals.append({"lum": lum.mean(), "sat": sat.mean(), "con": lum.std(), "bw": sat.mean() < 0.06,
                 "warm": (a[..., 0].mean() - a[..., 2].mean()), "vig": (corners / max(c, 1e-3))})
look = {}
if vals:
    look = {"brightness": round(float(np.mean([v["lum"] for v in vals])), 3),
            "saturation": round(float(np.mean([v["sat"] for v in vals])), 3),
            "contrast": round(float(np.mean([v["con"] for v in vals])), 3),
            "black_white_share": round(float(np.mean([v["bw"] for v in vals])), 2),
            "warm_minus_cool": round(float(np.mean([v["warm"] for v in vals])), 3),
            "corner_to_centre_brightness": round(float(np.median([v["vig"] for v in vals])), 2),
            "letterbox_bar_frac": round(float(np.median(lb)), 3),
            "guide": "saturation ~0.25-0.35 = normal footage, <0.18 = muted/desaturated grade; contrast ~0.2 normal, >0.26 punchy; "
                     "corner/centre < 0.7 = vignette; letterbox 0.12 = 2.39:1 bars"}

# ------------------------------------------------------------------ audio
audio = {}
if meta["audio"]:
    r = sh(["ffmpeg", "-hide_banner", "-i", VID, "-vn", "-af", "ebur128", "-f", "null", "-"])
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    audio["integrated_lufs"] = float(m[-1]) if m else None
    try:
        from faster_whisper import WhisperModel
        import soundfile as sf
        seg_end = min(DUR, 180.0)
        tmpw = os.path.join(tempfile.mkdtemp(), "a.wav")
        sh(["ffmpeg", "-y", "-loglevel", "error", "-t", f"{seg_end}", "-i", VID, "-vn", "-ac", "1", "-ar", "16000", tmpw])
        wm = WhisperModel("small.en", device="cpu", compute_type="int8")
        y, sr = sf.read(tmpw)
        segs, _ = wm.transcribe(y.astype(np.float32), word_timestamps=True, vad_filter=True)
        W = [w for s in segs for w in s.words]
        if W:
            spoken = []
            run_s, run_e = W[0].start, W[0].end
            for w in W[1:]:
                if w.start - run_e > 1.0:
                    spoken.append(run_e - run_s); run_s = w.start
                run_e = w.end
            spoken.append(run_e - run_s)
            talk = sum(spoken)
            gaps = [W[i + 1].start - W[i].end for i in range(len(W) - 1)]
            audio["wpm"] = round(len(W) / max(1e-6, talk / 60), 0)
            audio["speech_share_first_3min"] = round(talk / seg_end, 2)
            audio["pauses_over_0.5s_per_min"] = round(sum(1 for g in gaps if g > 0.5) / (seg_end / 60), 1)
            audio["first_word_at_s"] = round(W[0].start, 2)
            # music bed: energy in word gaps vs during words
            def rms(a, b):
                s = y[int(a * sr):int(b * sr)]
                return float(np.sqrt(np.mean(s ** 2))) if len(s) else 0.0
            # only real pauses, trimmed, so breaths / word tails don't count as music
            gap_r = [rms(W[i].end + 0.12, W[i + 1].start - 0.12) for i in range(len(W) - 1) if W[i + 1].start - W[i].end > 0.5]
            word_r = [rms(w.start, w.end) for w in W if w.end - w.start > 0.12]
            # music bed under the voice: inside spoken stretches the gaps between syllables are near-silent for a dry voice
            # and filled by the bed when music plays -> 10th percentile vs median of 40 ms frame levels
            fr = int(0.04 * sr)
            lv = []
            for w in W:
                seg = y[int(w.start * sr):int(w.end * sr) + int(0.15 * sr)]
                for i in range(0, len(seg) - fr, fr):
                    lv.append(float(np.sqrt(np.mean(seg[i:i + fr] ** 2))) + 1e-9)
            if len(lv) > 200:
                lv = np.array(lv)
                audio["bed_vs_voice_db"] = round(20 * math.log10(np.percentile(lv, 10) / np.median(lv)), 1)
                audio["bed_guide"] = ("bed_vs_voice_db (quietest 10% of speech frames vs median): below about -28 = dry voice, no music; "
                                      "-28..-20 = quiet bed (style.json music.level_db about -18..-14); -20..-14 = clear bed (-13..-10); "
                                      "above -14 = loud bed (-9..-6)")
            if gap_r:
                audio["pause_level_vs_voice_db"] = round(20 * math.log10((np.median(gap_r) + 1e-9) / (np.median(word_r) + 1e-9)), 1) if word_r else None
            try:
                import librosa
                vo = np.concatenate([y[int(w.start * sr):int(w.end * sr)] for w in W[:300]])
                f0, vf, _ = librosa.pyin(vo.astype(np.float32), fmin=65, fmax=400, sr=sr, frame_length=1024, hop_length=320)
                f = f0[vf & ~np.isnan(f0)]
                if len(f):
                    audio["voice_pitch_hz_median"] = round(float(np.median(f)), 0)
                    audio["voice_pitch_hz_p10_p90"] = [round(float(np.percentile(f, 10)), 0), round(float(np.percentile(f, 90)), 0)]
                    audio["voice_guide"] = "median f0: ~85-155 Hz usually a male voice, ~165-255 Hz usually female; wide p10-p90 = lively delivery"
            except Exception as e:
                audio["pitch_error"] = str(e)[:120]
            if not SUBS:
                open(os.path.join(OUT, "transcript.txt"), "w").write(" ".join(w.word.strip() for w in W) + "\n[first 3 minutes only]\n")
        else:
            audio["speech"] = "no speech found in the first 3 minutes (music-only / text-only channel?)"
    except Exception as e:
        audio["whisper_error"] = str(e)[:200]
if SUBS and os.path.exists(SUBS):
    lines = []
    for ln in open(SUBS, encoding="utf-8", errors="ignore"):
        ln = ln.strip()
        if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:")) or ln.isdigit():
            continue
        ln = re.sub(r"<[^>]+>", "", ln)
        if not lines or lines[-1] != ln:
            lines.append(ln)
    txt = " ".join(lines)
    open(os.path.join(OUT, "transcript.txt"), "w").write(txt + "\n")
    audio["words_total"] = len(txt.split())
    audio["wpm_whole_video"] = round(len(txt.split()) / (DUR / 60), 0)

metrics = {"video": os.path.basename(VID), "meta": meta, "pace": pace, "captions": caption, "graphics_text": gfx,
           "look": look, "audio": audio, "sheets": sheets, "cut_times": merged[:2000]}
json.dump(metrics, open(os.path.join(OUT, "metrics.json"), "w"), indent=1)

L = [f"# Scan: {os.path.basename(VID)}", "",
     f"- {DUR / 60:.0f}:{DUR % 60:04.1f}, {meta['w']}x{meta['h']}, {meta['fps']} fps",
     f"- cuts: {len(merged)} ({pace['cuts_per_min']}/min); shot avg {pace['all']['avg']}s median {pace['all']['median']}s "
     f"(p10 {pace['all']['p10']} / p90 {pace['all']['p90']}); <1s {pace['all']['under_1s']:.0%}, >6s {pace['all']['over_6s']:.0%}"]
for k in ("first_30s", "first_60s", "after_60s"):
    if pace.get(k):
        L.append(f"- {k}: avg shot {pace[k]['avg']}s, median {pace[k]['median']}s ({pace[k]['n']} shots)")
L.append(f"- cuts per minute over the video: {per_min}")
if caption:
    L.append(f"- CAPTIONS? {caption['verdict']}. Lower-centre text on {caption['frames_with_captions']:.0%} of sampled frames: centre y {caption['y_center']}, ~{caption['font_px_at_1080']} px cap box at 1080p, "
             f"{caption['words_per_caption_median']} words (max {caption['words_per_caption_max']}), uppercase {caption['uppercase_share']:.0%}, colours (bright, dark) {caption['bright_dark_colours_examples'][:3]}")
    L += [f"    - {e}" for e in caption["examples"][:8]]
else:
    L.append("- no burned-in captions found")
L.append(f"- other on-screen text on {gfx['frames_with_graphics_text']:.0%} of sampled frames ({gfx['boxes']} boxes)")
L += [f"    - {e}" for e in gfx["examples"][:12]]
if look:
    L.append(f"- look: brightness {look['brightness']}, saturation {look['saturation']}, contrast {look['contrast']}, B&W {look['black_white_share']:.0%}, "
             f"warm-cool {look['warm_minus_cool']}, corner/centre {look['corner_to_centre_brightness']}, letterbox {look['letterbox_bar_frac']}")
if audio:
    L.append(f"- audio: {json.dumps(audio)}")
L.append(f"- sheets: {sheets}")
open(os.path.join(OUT, "summary.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
