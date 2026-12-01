#!/usr/bin/env python3
"""Self-check before and after the render. Everything lands in qa/report.md (PASS / WARN / FAIL lines).

  "$SV_PY" -I tools/qa.py pre          after edit/stylelib.py: check stills (renders ~100 frames, no video), OCR for
                                       text we didn't put there (watermarks, burned-in subtitles, logos), the mix
                                       (loudness, peaks, dead air), the build warnings, and makes the review sheets:
                                       qa/ours_*.jpg (our frames, labelled) + qa/side_*.jpg (reference | ours)
  "$SV_PY" -I tools/qa.py post <video.mp4>   after tools/render.sh: black frames, frozen picture, length, size, audio

FAIL = must fix before delivery. WARN = look at it (the reviewer decides). The reviewer (tools/review.py) reads the same
sheets + this report."""
import glob, json, os, re, subprocess, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

P = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QA = os.path.join(P, "qa")
ST = os.path.join(QA, "stills")
os.makedirs(QA, exist_ok=True)
FONT = None
for fp in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf"):
    if os.path.exists(fp):
        FONT = ImageFont.truetype(fp, 18); break
FONT = FONT or ImageFont.load_default()
LINES = []


def out(level, msg):
    LINES.append(f"- **{level}** {msg}")
    print(f"{level}: {msg}")


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def norm(s):
    return re.sub(r"[^a-z0-9 ]", " ", s.lower())


def target_lufs():
    """the master loudness the build mixes to: plan master_lufs > style music.master_lufs > -14"""
    try:
        P_ = os.environ.get("PROJ") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        st = json.load(open(os.path.join(P_, "research", "style.json")))
        pl = json.load(open(os.path.join(P_, "edit", "plan.json")))
        return float(pl.get("master_lufs", st.get("music", {}).get("master_lufs", -14.0)))
    except Exception:
        return -14.0


def expected_words(tl):
    words = set()
    def addt(x):
        if isinstance(x, str):
            words.update(w for w in norm(x).split() if w)
    for o in tl.get("overlays", []):
        for k in ("text", "sub", "label", "source", "date", "prefix", "suffix", "num", "by", "kicker", "unit", "title", "channel", "views", "body", "tag", "date", "footer", "file"):
            addt(o.get(k))
        for it in o.get("items", []) or []:
            addt(it.get("t")); addt(it.get("sub"))
        for ln in o.get("lines", []) or []:
            addt(ln if isinstance(ln, str) else "")
    for s in tl.get("shots", []):
        for k in ("text", "sub", "num", "by", "label"):
            addt(s.get(k))
    for c in tl.get("captions", []):
        for w in c["words"]:
            addt(w["t"])
    lg = (tl.get("theme") or {}).get("logo") or {}
    addt(lg.get("text"))
    addt("subscribe subscribed")
    return words


def known(tok, exp):
    """OCR token matches something we put on screen (OCR drops / misreads letters; counters show any number)"""
    import difflib
    if tok in exp or tok.isdigit() or re.fullmatch(r"[\d.,]+[a-z]?", tok):
        return True
    for w in exp:
        if len(tok) >= 3 and (tok in w or w in tok):
            return True
        if len(tok) >= 2 and w.startswith(tok):          # a word still being typed out ("THE DE..." of "THE DEAD")
            return True
        if abs(len(w) - len(tok)) <= 2 and difflib.SequenceMatcher(a=tok, b=w).ratio() >= 0.75:
            return True
    return False


def labelled_sheet(items, name, cols=4, w=480):
    """items: [(image_path, label)] -> sheet(s)"""
    names = []
    per = 20
    for s in range(0, len(items), per):
        chunk = items[s:s + per]
        ims = []
        for p, lab in chunk:
            try:
                im = Image.open(p).convert("RGB")
                im = im.resize((w, int(w * im.height / im.width)))
                ims.append((im, lab))
            except Exception:
                pass
        if not ims:
            continue
        fh = max(im.height for im, _ in ims)
        rows = math.ceil(len(ims) / cols)
        sh_ = Image.new("RGB", (cols * (w + 4), rows * (fh + 4)), (12, 12, 12))
        d = ImageDraw.Draw(sh_)
        for i, (im, lab) in enumerate(ims):
            x, y = (i % cols) * (w + 4), (i // cols) * (fh + 4)
            sh_.paste(im, (x, y))
            tw = min(w, 10 + 9 * len(lab))
            d.rectangle([x, y + fh - 24, x + tw, y + fh], fill=(0, 0, 0))
            d.text((x + 4, y + fh - 22), lab[:52], fill=(255, 220, 60), font=FONT)
        fn = os.path.join(QA, f"{name}_{s // per + 1:02d}.jpg")
        sh_.save(fn, quality=82)
        names.append(fn)
    return names


def ref_frame(t, w=480):
    """frame from the main reference video at t seconds (research/ref/<first .mp4>)"""
    refs = sorted(glob.glob(os.path.join(P, "research", "ref", "*.mp4")))
    if not refs:
        return None
    # the style MASTER video (style.json "master_ref"), else the newest (new1), else pop1
    try:
        mr = json.load(open(os.path.join(P, "research", "style.json"))).get("master_ref")
    except Exception:
        mr = None
    if mr and os.path.exists(os.path.join(P, mr)):
        pref = [os.path.join(P, mr)]
    else:
        pref = [r for r in refs if "new1" in os.path.basename(r)] or [r for r in refs if "pop1" in os.path.basename(r)] or refs
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", pref[0], "-frames:v", "1", "-vf", f"scale={w}:-2",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if not r.stdout:
        return None
    import io
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def side_sheets(index, tl):
    """reference | ours, same moments: the hook second by second, then the body spread evenly"""
    fps = tl["fps"]
    ours = {e["frame"]: os.path.join(ST, e["file"]) for e in index}
    pairs = []
    D = tl["durationInFrames"] / fps
    hook_ts = [1, 2, 3, 5, 7, 9, 12, 15, 18, 22, 26, 30]
    body_ts = list(np.linspace(40, max(41, D - 5), 12)) if D > 45 else []
    refs = sorted(glob.glob(os.path.join(P, "research", "ref", "*.mp4")))
    ref_dur = 0
    if refs:
        try:
            ref_dur = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", refs[0]]).stdout.strip())
        except ValueError:
            ref_dur = 0
    for t in hook_ts + body_ts:
        if t >= D:
            continue
        f = min(ours.keys(), key=lambda k: abs(k - t * fps)) if ours else None
        if f is None:
            continue
        rt = t if t <= 30 or not ref_dur else 40 + (t - 40) / max(1, D - 45) * max(1, ref_dur - 45)
        pairs.append((rt, ref_frame(rt), f / fps, ours[f]))
    W = 480
    files = []
    for s in range(0, len(pairs), 6):
        chunk = pairs[s:s + 6]
        rows = []
        for rt, rim, ot, op in chunk:
            oim = Image.open(op).convert("RGB")
            oim = oim.resize((W, int(W * oim.height / oim.width)))
            rim = (rim or Image.new("RGB", oim.size, (40, 0, 0))).resize(oim.size)
            rows.append((rt, rim, ot, oim))
        h = rows[0][3].height
        sh_ = Image.new("RGB", (2 * W + 12, len(rows) * (h + 4) + 28), (12, 12, 12))
        d = ImageDraw.Draw(sh_)
        d.text((8, 4), "REFERENCE (channel)", fill=(120, 200, 255), font=FONT)
        d.text((W + 20, 4), "OURS", fill=(255, 220, 60), font=FONT)
        for i, (rt, rim, ot, oim) in enumerate(rows):
            y = 28 + i * (h + 4)
            sh_.paste(rim, (0, y)); sh_.paste(oim, (W + 12, y))
            d.rectangle([0, y + h - 22, 70, y + h], fill=(0, 0, 0)); d.text((4, y + h - 20), f"{int(rt // 60)}:{rt % 60:04.1f}", fill=(120, 200, 255), font=FONT)
            d.rectangle([W + 12, y + h - 22, W + 82, y + h], fill=(0, 0, 0)); d.text((W + 16, y + h - 20), f"{int(ot // 60)}:{ot % 60:04.1f}", fill=(255, 220, 60), font=FONT)
        fn = os.path.join(QA, f"side_{s // 6 + 1:02d}.jpg")
        sh_.save(fn, quality=82)
        files.append(fn)
    return files


def pre():
    tl = json.load(open(os.path.join(P, "studio", "src", "timeline.json")))
    fps = tl["fps"]
    # build warnings
    br = os.path.join(P, "edit", "build_report.md")
    if os.path.exists(br):
        txt = open(br).read()
        m = re.search(r"## ERRORS \((\d+)\)", txt)
        if m and int(m.group(1)):
            out("FAIL", f"build has {m.group(1)} errors (edit/build_report.md)")
        m = re.search(r"## WARNINGS \((\d+)\)\n(.*?)\n## ", txt, re.S)
        if m:
            for ln in m.group(2).strip().splitlines():
                if ln.strip():
                    out("WARN", "build: " + ln.strip("- "))
    # stills
    for f in glob.glob(os.path.join(ST, "*.jpg")):
        os.remove(f)
    r = sh(["node", os.path.join(P, "tools", "stills.mjs"), os.path.join(P, "studio"), ST, "auto", os.environ.get("STILL_SCALE", "0.5")])
    if r.returncode:
        out("FAIL", "stills render failed: " + (r.stderr or r.stdout)[-800:])
        return finish()
    index = json.load(open(os.path.join(ST, "index.json")))
    # all-black / blank stills
    for e in index:
        im = np.asarray(Image.open(os.path.join(ST, e["file"])).convert("L"), dtype=float)
        tr_near = any(abs(e["frame"] - t["at"]) <= t["d"] for t in tl.get("trans", []) if t["type"] == "dip")
        if np.percentile(im, 99.5) < 24 and not tr_near and not any("black" in w or "color" in w for w in e["what"]):
            out("WARN", f"frame {e['t']}s is black ({'; '.join(e['what'])}) - missing media?")
    # OCR: text we didn't put there
    exp = expected_words(tl)
    try:
        from ocrmac import ocrmac
        flagged = 0
        scene_text = {}   # shot/overlay label -> texts that look like part of the scene (one WARN line per shot)
        for e in index:
            res = ocrmac.OCR(os.path.join(ST, e["file"]), recognition_level="accurate").recognize()
            for txt, conf, (x, yb, w, h) in res:
                toks = [t for t in norm(txt).split() if len(t) > 1]
                if conf < 0.6 or not toks or len(txt.strip()) < 4:
                    continue
                unknown = [t for t in toks if not known(t, exp)]
                if len(unknown) / len(toks) < 0.5:
                    continue
                cy, cx = 1 - yb - h / 2, x + w / 2
                where = "bottom-centre (burned-in subtitles?)" if cy > 0.7 and abs(cx - 0.5) < 0.25 else \
                        "corner (watermark / channel logo?)" if (cx < 0.25 or cx > 0.75) and (cy < 0.22 or cy > 0.78) else "in picture"
                # subtitles / watermarks are lines of small text; one big word is usually a sign or a shirt in the shot
                line_like = len(toks) >= 2 and h < 0.1
                if where != "in picture" and line_like:
                    out("FAIL", f"{e['t']}s text {txt!r} at {where} ({'; '.join(e['what'])[:90]}) - crop it out (shot \"crop\") or swap the footage")
                else:
                    key = e["what"][0][:70]
                    scene_text.setdefault(key, {"t": e["t"], "texts": []})
                    if txt not in scene_text[key]["texts"]:
                        scene_text[key]["texts"].append(txt)
                flagged += 1
        for key, v in scene_text.items():
            out("WARN", f"{v['t']}s {key}: text in the picture {', '.join(repr(x) for x in v['texts'][:6])} - fine if it is part of the scene (signs, logos, products)")
        if not flagged:
            out("PASS", "no foreign on-screen text found in the check frames")
    except ImportError:
        out("WARN", "ocrmac not installed - watermark / burned-in text check skipped")
    # sheets
    items = [(os.path.join(ST, e["file"]), f"{int(e['t'] // 60)}:{e['t'] % 60:04.1f} {e['what'][0][:38]}") for e in index]
    ours = labelled_sheet(items, "ours")
    side = side_sheets(index, tl)
    out("INFO", f"review sheets: {len(ours)} x qa/ours_*.jpg, {len(side)} x qa/side_*.jpg (reference | ours)")
    # mix
    mix = os.path.join(P, "studio", "public", "m", "mix.wav")
    if os.path.exists(mix):
        r = sh(["ffmpeg", "-hide_banner", "-i", mix, "-af", "ebur128=peak=true", "-f", "null", "-"])
        I = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
        TP = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
        if I:
            i = float(I[-1]); tgt = target_lufs()
            out("PASS" if tgt - 1.5 <= i <= tgt + 1.5 else "WARN", f"mix loudness {i} LUFS (target {tgt:g}, the channel's)")
        if TP:
            tp = float(TP[-1]); out("PASS" if tp <= -0.8 else "WARN", f"mix true peak {tp} dBFS (<= -1 wanted)")
        r = sh(["ffmpeg", "-hide_banner", "-i", mix, "-af", "silencedetect=noise=-50dB:d=2.0", "-f", "null", "-"])
        sil = re.findall(r"silence_start: ([\d.]+)", r.stderr)
        D = tl["durationInFrames"] / fps
        sil = [float(s) for s in sil if float(s) < D - 3]
        if sil:
            out("WARN", f"dead air (>2 s near-silence) at {', '.join(f'{s:.1f}s' for s in sil[:10])} - intended?")
        else:
            out("PASS", "no dead air")
    else:
        out("FAIL", "no studio/public/m/mix.wav - run edit/stylelib.py")
    # captions vs channel
    th = tl.get("theme", {}).get("captions", {})
    out("INFO", f"captions: mode {th.get('mode', 'phrase')}, {len(tl.get('captions', []))} chunks; shots {len(tl['shots'])}, overlays {len(tl['overlays'])}")
    finish()


def post(video):
    if not os.path.exists(video):
        out("FAIL", f"no video at {video}"); return finish(post_=True)
    tl = json.load(open(os.path.join(P, "studio", "src", "timeline.json")))
    j = json.loads(sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", video]).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    dur = float(j["format"]["duration"])
    want = tl["durationInFrames"] / tl["fps"]
    out("PASS" if abs(dur - want) < 0.5 else "FAIL", f"length {dur:.2f}s (timeline {want:.2f}s)")
    out("PASS" if v and int(v["width"]) == tl["width"] and int(v["height"]) == tl["height"] else "FAIL", f"size {v and v['width']}x{v and v['height']}")
    out("PASS" if a else "FAIL", "audio track present" if a else "NO AUDIO TRACK")
    r = sh(["ffmpeg", "-hide_banner", "-i", video, "-vf", "blackdetect=d=0.4:pix_th=0.06", "-an", "-f", "null", "-"])
    bl = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)
    black_ok = [(s["from_"] / tl["fps"], (s["from_"] + s["dur"]) / tl["fps"]) for s in tl["shots"] if s["layout"] in ("black", "color")]
    bad = [(float(s), float(e)) for s, e in bl if not any(a0 - 0.3 <= float(s) and float(e) <= b0 + 0.6 for a0, b0 in black_ok) and float(s) < want - 1.2]
    out("PASS" if not bad else "FAIL", "no unexpected black" if not bad else f"black at {', '.join(f'{s:.1f}-{e:.1f}s' for s, e in bad[:8])}")
    r = sh(["ffmpeg", "-hide_banner", "-i", video, "-vf", "scale=320:-2,freezedetect=n=0.003:d=2.5", "-an", "-f", "null", "-"])
    fr = re.findall(r"freeze_start: ([\d.]+)", r.stderr)
    fr_bad = []
    for s in fr:
        s = float(s)
        shot = next((x for x in tl["shots"] if x["from_"] / tl["fps"] <= s < (x["from_"] + x["dur"]) / tl["fps"]), None)
        if shot and shot.get("media") and shot["media"][0]["kind"] == "video" and shot["layout"] not in ("card", "quote"):
            fr_bad.append(s)
    out("PASS" if not fr_bad else "WARN", "no frozen video" if not fr_bad else f"video frozen 2.5 s+ at {', '.join(f'{s:.1f}s' for s in fr_bad[:8])} (clip ran out / static source?)")
    r = sh(["ffmpeg", "-hide_banner", "-i", video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    if I:
        tgt = target_lufs()
        out("PASS" if tgt - 1.5 <= float(I[-1]) <= tgt + 1.5 else "WARN", f"final loudness {I[-1]} LUFS (target {tgt:g})")
    finish(post_=True)


def finish(post_=False):
    fn = os.path.join(QA, "report.md")
    head = "## After render" if post_ else "# QA report\n\n## Before render"
    prev = open(fn).read() if (post_ and os.path.exists(fn)) else ""
    if post_:
        prev = re.sub(r"\n## After render.*", "", prev, flags=re.S)
    body = prev + ("\n" if prev else "") + head + "\n" + "\n".join(LINES) + "\n"
    open(fn, "w").write(body)
    fails = sum(1 for l in LINES if "**FAIL**" in l)
    warns = sum(1 for l in LINES if "**WARN**" in l)
    print(f"\n{'QA FAILED' if fails else 'QA OK'}: {fails} FAIL, {warns} WARN -> qa/report.md")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "pre":
        pre()
    elif len(sys.argv) > 2 and sys.argv[1] == "post":
        post(sys.argv[2])
    else:
        print(__doc__)
