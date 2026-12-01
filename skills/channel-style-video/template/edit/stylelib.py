#!/usr/bin/env python3
"""channel-style-video build engine: edit/plan.json (+ research/style.json) -> studio/src/timeline.json + m/mix.wav.

    source tools/env.sh && "$SV_PY" -I edit/stylelib.py            (--force re-cuts all media)

What it does
  - lays the BACKBONE (voice-over takes, pauses, source clips with their own sound) end to end -> output time map
  - resolves every anchor (a spoken phrase, a clip's source time or plain seconds) to a frame
  - cuts every video shot (30 fps x264, speed / crop baked in, cached by its parameters) and copies stills into
    studio/public/m/; turns transitions into enter / exit halves + cut overlays
  - captions from the voice-over word timings, spelled like the script when vo/<take>.txt exists
  - ONE audio mix (m/mix.wav): voice at -16 LUFS, source clips levelled to the voice, music cues ducked under speech,
    sound effects placed by their hit (whoosh peak on the cut, riser ending on the hit), master -14 LUFS, peak <= -1 dBFS
  - lint: missing media, frozen / too-short / too-long shots, repeated footage, text clashing with captions, pace vs the
    channel's measured pace (style.json "pace") -> edit/build_report.md. ERRORs stop the build; WARNs must be read.
Plan format: references/engine.md.
"""
import hashlib, json, os, re, shutil, subprocess, sys, difflib
import numpy as np

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(P, "studio", "public")
M = os.path.join(PUB, "m")
SRC_DIR = os.path.join(P, "studio", "src")
FORCE = "--force" in sys.argv
SKILL = os.environ.get("SV_SKILL") or os.path.expanduser("~/.claude/skills/channel-style-video")
SFXLIB = os.path.join(SKILL, "library", "sfx")
SR = 48000

ERR, WARN, INFO = [], [], []


def err(m): ERR.append(m)
def warn(m): WARN.append(m)
def info(m): INFO.append(m)


def sh(cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode:
        print(" ".join(map(str, cmd))[:600]); print(r.stderr[-1500:]); sys.exit(1)
    return r


def ab(p):
    return p if os.path.isabs(p) else os.path.join(P, p)


def probe(path):
    r = sh(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path])
    j = json.loads(r.stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    dur = float(j["format"].get("duration") or 0)
    w, h = (int(v["width"]), int(v["height"])) if v else (0, 0)
    rot = 0
    if v:
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(sd["rotation"])
    if abs(rot) in (90, 270):
        w, h = h, w
    return {"dur": dur, "w": w, "h": h, "audio": a is not None, "video": v is not None}


def pcm(path, a=None, b=None, gain_db=0.0):
    cmd = ["ffmpeg", "-loglevel", "error"]
    if a is not None:
        cmd += ["-ss", f"{a:.3f}"]
    if b is not None:
        cmd += ["-to", f"{b:.3f}"] if a is None else ["-t", f"{max(0.01, b - a):.3f}"]
    cmd += ["-i", path, "-vn", "-map", "0:a:0", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    y = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
    if gain_db:
        y *= 10 ** (gain_db / 20)
    return y


_meter = None
def lufs(y):
    global _meter
    try:
        import pyloudnorm as pyln
        if _meter is None:
            _meter = pyln.Meter(SR)
        if len(y) < SR * 0.5:
            raise ValueError
        v = _meter.integrated_loudness(y)
        if np.isfinite(v):
            return float(v)
    except Exception:
        pass
    rms = np.sqrt(np.mean(y ** 2) + 1e-12)
    return float(20 * np.log10(rms + 1e-12) - 0.7)


def norm_tok(w):
    w = w.lower().replace("’", "'")
    w = re.sub(r"(?<=\d),(?=\d)", "", w)
    return re.sub(r"[^\w']+", "", w).replace("'", "")


# ====================================================================== plan + style
def load():
    plan = json.load(open(os.path.join(P, "edit", "plan.json")))
    style = {}
    sp = plan.get("style", "research/style.json")
    if sp and os.path.exists(ab(sp)):
        style = json.load(open(ab(sp)))
    return plan, style


def deep_merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


# ====================================================================== backbone (voice + clips)
class Backbone:
    def __init__(self, plan, fps):
        self.fps = fps
        self.segs = []          # {kind: vo|clip|pause, file, a, b, out, dur, words?, gain_db, txt}
        t = float(plan.get("lead_in", 0))
        for i, it in enumerate(plan.get("timeline", [])):
            if "pause" in it:
                self.segs.append({"kind": "pause", "out": t, "dur": float(it["pause"])}); t += float(it["pause"]); continue
            if "vo" in it:
                f = ab(it["vo"])
                if not os.path.exists(f):
                    err(f"timeline[{i}]: voice file missing: {it['vo']}"); continue
                wj = f.rsplit(".", 1)[0] + ".words.json"
                if not os.path.exists(wj):
                    err(f"timeline[{i}]: no word timings for {it['vo']} - run tools/words.py on it"); continue
                words = json.load(open(wj))
                full = probe(f)["dur"]
                a = float(it.get("a", 0)); b = float(it.get("b", full))
                ws = [w for w in words if w["s"] >= a - 0.02 and w["e"] <= b + 0.05]
                for w in words:
                    for edge in (a, b):
                        if 0 < edge < full - 0.05 and w["s"] + 0.03 < edge < w["e"] - 0.03:
                            err(f"timeline[{i}]: {it['vo']} is cut at {edge:.2f}s, inside the word {w['w']!r} ({w['s']:.2f}-{w['e']:.2f}) - cut in a pause")
                self.segs.append({"kind": "vo", "file": f, "rel": it["vo"], "a": a, "b": b, "out": t, "dur": b - a, "words": ws,
                                  "gain_db": float(it.get("gain_db", 0)), "id": it.get("id", f"vo{i}")})
                t += b - a
                continue
            if "clip" in it:
                f = ab(it["clip"])
                if not os.path.exists(f):
                    err(f"timeline[{i}]: clip missing: {it['clip']}"); continue
                a, b = float(it["a"]), float(it["b"])
                words = []
                wj = it.get("words")
                if wj and os.path.exists(ab(wj)):
                    words = [w for w in json.load(open(ab(wj))) if w["s"] >= a - 0.02 and w["e"] <= b + 0.05]
                self.segs.append({"kind": "clip", "file": f, "rel": it["clip"], "a": a, "b": b, "out": t, "dur": b - a, "words": words,
                                  "gain_db": float(it.get("gain_db", 0)), "id": it.get("id", f"clip{i}"), "show": it.get("show"),
                                  "captions": bool(it.get("captions", False))})
                t += b - a
                continue
            err(f"timeline[{i}]: needs vo / clip / pause: {it}")
        self.end = t

    # output-time words (for anchors + captions + ducking)
    def words(self, kinds=("vo",)):
        out = []
        for si, s in enumerate(self.segs):
            if s["kind"] not in kinds:
                continue
            for w in s.get("words", []):
                out.append({"w": w["w"], "s": s["out"] + w["s"] - s["a"], "e": s["out"] + w["e"] - s["a"], "seg": si})
        return out


class Anchors:
    def __init__(self, bb, fps):
        self.bb, self.fps = bb, fps
        self.W = bb.words(("vo", "clip"))
        self.toks = []        # (token, word index)
        for i, w in enumerate(self.W):
            raw = w["w"].strip()
            # Whisper sometimes splits "1,500" into "1" + ",500": glue it back
            if re.match(r"^[,.]\d", raw) and self.toks and self.toks[-1][0].isdigit():
                self.toks[-1] = (self.toks[-1][0] + norm_tok(raw), self.toks[-1][1])
                continue
            for part in re.split(r"[-–—/]", raw):
                t = norm_tok(part)
                if t:
                    self.toks.append((t, i))

    def phrase(self, p, n=1, end=False, after=None):
        q = [norm_tok(x) for x in re.split(r"[\s\-–—/]+", p) if norm_tok(x)]
        if not q:
            raise KeyError(p)
        hits = 0
        for i in range(len(self.toks) - len(q) + 1):
            if all(self.toks[i + k][0] == q[k] for k in range(len(q))):
                wi0, wi1 = self.toks[i][1], self.toks[i + len(q) - 1][1]
                if after is not None and self.W[wi0]["s"] < after - 1e-6:
                    continue
                hits += 1
                if hits == n:
                    if end:
                        return self.W[wi1]["e"]
                    s = self.W[wi0]["s"]
                    prev = self.W[wi0 - 1]["e"] if wi0 > 0 else 0.0
                    return max(prev, s - 0.06) if s - prev < 0.5 else s - 0.12
        raise KeyError(p)

    def t(self, a, ctx=""):
        """anchor -> output seconds. number | "phrase" | {"p": phrase, "n", "end", "off", "after"} | {"clip": id, "t": src_t} | {"t": s}"""
        if a is None:
            return None
        if isinstance(a, (int, float)):
            return float(a)
        if isinstance(a, str):
            if a == "end":
                return self.bb.end
            if a == "start":
                return 0.0
            try:
                return self.phrase(a)
            except KeyError:
                err(f"{ctx}: phrase not found in the voice-over: {a!r} (use the spelling in vo/*.words.json; numbers as digits)")
                return 0.0
        if isinstance(a, dict):
            off = float(a.get("off", 0))
            if "p" in a:
                after = self.t(a["after"], ctx) if "after" in a else None
                try:
                    return self.phrase(a["p"], int(a.get("n", 1)), bool(a.get("end")), after) + off
                except KeyError:
                    err(f"{ctx}: phrase not found: {a['p']!r} (n={a.get('n', 1)})"); return 0.0
            if "clip" in a:
                for s in self.bb.segs:
                    if s["kind"] == "clip" and s.get("id") == a["clip"]:
                        return s["out"] + (float(a.get("t", s["a"])) - s["a"]) + off
                err(f"{ctx}: no clip with id {a['clip']!r}"); return 0.0
            if "seg" in a:
                for s in self.bb.segs:
                    if s.get("id") == a["seg"]:
                        return s["out"] + (s["dur"] if a.get("end") else 0) + off
                err(f"{ctx}: no timeline item with id {a['seg']!r}"); return 0.0
            if "t" in a:
                return float(a["t"]) + off
        err(f"{ctx}: bad anchor {a!r}")
        return 0.0


# ====================================================================== media cutting
def media_hash(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:12]


def detect_bars(f, t_in, dur, w, h):
    """letterbox / pillarbox baked into the footage -> crop 'w:h:x:y' (None when the picture fills the frame)"""
    r = sh(["ffmpeg", "-hide_banner", "-ss", f"{t_in + min(0.5, dur / 3):.2f}", "-i", f, "-t", f"{max(0.6, min(dur, 6)):.2f}",
            "-vf", "cropdetect=limit=24:round=2:reset=0", "-an", "-f", "null", "-"], check=False)
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    if not m:
        return None
    cw, ch, cx, cy = [int(v) for v in m[-1]]
    if cw < w * 0.5 or ch < h * 0.5:          # a mostly dark shot, not bars
        return None
    if ch < h * 0.94 or cw < w * 0.94:
        return f"{cw}:{ch}:{cx}:{cy}"
    return None


def cut_video(src, t_in, need, fps, speed=1.0, crop=None, canvas=(1920, 1080), ctx="", no_autocrop=False, soft_ok=False):
    f = ab(src)
    if not os.path.exists(f):
        err(f"{ctx}: video missing: {src}"); return None, 0
    pr = probe(f)
    st = os.stat(f)
    room = pr["dur"] - t_in
    src_need = need * speed
    pad = 0.0
    if room <= 0.05:
        err(f"{ctx}: in-point {t_in:.2f}s is past the end of {src} ({pr['dur']:.2f}s)"); return None, 0
    if room < src_need - 0.04:
        pad = (src_need - room) / speed
        if pad > 0.35:
            warn(f"{ctx}: {src} has only {room:.2f}s after {t_in:.2f}s but the shot needs {src_need:.2f}s -> last frame frozen {pad:.2f}s (pick an earlier in-point, a slower speed or a shorter shot)")
    long_side = max(canvas) * 1.0
    w, h = pr["w"], pr["h"]
    if not crop and not no_autocrop:
        crop = detect_bars(f, t_in, src_need, w, h)
        if crop:
            info(f"{ctx}: black bars cropped automatically ({crop}); set \"keep_bars\": true to keep them")
    if crop:
        cw, ch = [int(x) for x in crop.split(":")[:2]]
        w, h = cw, ch
    if min(w, h) < min(canvas) * 0.6 and not soft_ok:
        warn(f"{ctx}: only {w}x{h} after cropping - it will look soft blown up to {canvas[0]}x{canvas[1]}; find a sharper copy "
             f"(1080p), use layout fit / framed, or set \"soft_ok\": true")
    if w >= h:
        scale = f"scale=w='min(iw,{int(long_side)})':h=-2:flags=lanczos"
    else:
        scale = f"scale=w=-2:h='min(ih,{int(long_side)})':flags=lanczos"
    key = media_hash(f, st.st_size, st.st_mtime, round(t_in, 3), round(need, 3), speed, crop, fps, scale)
    out = os.path.join(M, f"v_{key}.mp4")
    if os.path.exists(out) and not FORCE:
        return "m/" + os.path.basename(out), pad
    vf = []
    if crop:
        vf.append(f"crop={crop}")
    if speed != 1.0:
        vf.append(f"setpts=PTS/{speed}")
    vf += [f"fps={fps}", scale, "format=yuv420p"]
    if pad > 0:
        vf.append(f"tpad=stop_mode=clone:stop_duration={pad + 0.2:.3f}")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t_in:.3f}", "-i", f, "-t", f"{need + 0.25:.3f}" if speed == 1.0 else f"{(need + 0.25):.3f}",
           "-vf", ",".join(vf), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-g", str(fps), "-movflags", "+faststart", out]
    # with setpts the -t limits OUTPUT duration, which is what we want
    sh(cmd)
    return "m/" + os.path.basename(out), pad


def inner_cuts(media_rel, dur_s):
    """scene changes inside a cut clip (pre-edited sources like ads / trailers carry their own cuts) -> [seconds]"""
    f = os.path.join(PUB, media_rel)
    cache = f + ".cuts.json"
    if os.path.exists(cache) and not FORCE:
        cuts = json.load(open(cache))
    else:
        r = sh(["ffmpeg", "-hide_banner", "-i", f, "-an", "-vf", "scale=320:-2,scdet=threshold=12:sc_pass=1,metadata=print:file=-",
                "-f", "null", "-"], check=False)
        cuts = [round(float(m), 2) for m in re.findall(r"pts_time:([\d.]+)", r.stdout) if float(m) > 0.15]
        json.dump(cuts, open(cache, "w"))
    return [c for c in cuts if c < dur_s - 0.1]


def prep_image(src, keep_alpha=False, ctx=""):
    f = ab(src)
    if not os.path.exists(f):
        err(f"{ctx}: image missing: {src}"); return None
    from PIL import Image
    st = os.stat(f)
    key = media_hash(f, st.st_size, st.st_mtime, keep_alpha)
    ext = "png" if keep_alpha else "jpg"
    out = os.path.join(M, f"i_{key}.{ext}")
    if os.path.exists(out) and not FORCE:
        return "m/" + os.path.basename(out)
    im = Image.open(f)
    if keep_alpha:
        im = im.convert("RGBA")
    else:
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (0, 0, 0)); bg.paste(im, mask=im.split()[-1]); im = bg
        else:
            im = im.convert("RGB")
    if min(im.size) < 500:
        warn(f"{ctx}: {src} is only {im.size[0]}x{im.size[1]} - it will look soft full screen (use fit/framed or find a bigger one)")
    s = 2560 / max(im.size)
    if s < 1:
        im = im.resize((int(im.size[0] * s), int(im.size[1] * s)), Image.LANCZOS)
    im.save(out, quality=92) if ext == "jpg" else im.save(out)
    return "m/" + os.path.basename(out)


IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".avif")


def is_img(p):
    return p.lower().endswith(IMG_EXT)


# ====================================================================== transitions
TRANS_D = {"fade": 12, "dip": 14, "flash": 8, "whip": 6, "zoom": 8, "slide": 10, "blur": 9, "glitch": 6, "leak": 16, "cut": 0, "pop": 9}


# ====================================================================== sound effects
def sfx_pool():
    pool = {}
    if not os.path.isdir(SFXLIB):
        return pool
    for fn in sorted(os.listdir(SFXLIB)):
        if fn.endswith((".wav", ".mp3")):
            cat = fn.split("-")[0]
            pool.setdefault(cat, []).append(os.path.join(SFXLIB, fn))
    pool.setdefault("whoosh", []).extend(pool.get("swoosh", []))
    return pool


class SfxPicker:
    def __init__(self):
        self.pool = sfx_pool()
        self.i = {}

    def get(self, cat):
        if os.path.exists(ab(cat)):
            return ab(cat)
        lst = self.pool.get(cat) or []
        if not lst:
            return None
        k = self.i.get(cat, 0); self.i[cat] = k + 1
        return lst[(k * 7 + 3) % len(lst)] if len(lst) > 2 else lst[k % len(lst)]


# ====================================================================== build
def build():
    plan, style = load()
    size = plan.get("size") or style.get("size") or [1920, 1080]
    W, H = int(size[0]), int(size[1])
    fps = int(plan.get("fps") or style.get("fps") or 30)
    os.makedirs(M, exist_ok=True)
    theme = deep_merge(style.get("theme", {}), plan.get("theme", {}))
    if isinstance(theme.get("logo"), dict) and theme["logo"].get("img"):
        theme["logo"]["img"] = prep_image(theme["logo"]["img"], keep_alpha=True, ctx="theme.logo")
    if isinstance(theme.get("bg"), dict) and theme["bg"].get("image"):
        theme["bg"]["image"] = prep_image(theme["bg"]["image"], ctx="theme.bg")
    pace = style.get("pace", {})
    sfx_prof = deep_merge(style.get("sfx", {}), plan.get("sfx", {}))
    F = lambda s: int(round(s * fps))

    bb = Backbone(plan, fps)
    A = Anchors(bb, fps)
    tail_s = float(plan.get("tail", 1.5))
    END = bb.end + tail_s
    if plan.get("duration"):
        END = max(END, float(plan["duration"]))
    D = F(END)

    # ---------------------------------------------------------------- shots
    raw = []
    for i, s in enumerate(plan.get("shots", [])):
        t = A.t(s.get("at", 0), f"shots[{i}]")
        raw.append((t, i, s))
    for si, seg in enumerate(bb.segs):           # backbone clips with "show" make their own shot
        if seg["kind"] == "clip" and seg.get("show"):
            sh_ = dict(seg["show"]) if isinstance(seg["show"], dict) else {}
            sh_.setdefault("src", seg["rel"]); sh_.setdefault("in", seg["a"])
            raw.append((seg["out"], 10000 + si, sh_))
    raw.sort(key=lambda x: (x[0], x[1]))
    if not raw:
        err("plan has no shots")
    elif raw[0][0] > 0.05:
        warn(f"first shot starts at {raw[0][0]:.2f}s - pulled to 0")
    shots = []
    for k, (t, i, s) in enumerate(raw):
        f0 = 0 if k == 0 else F(t)
        f1 = D if k == len(raw) - 1 else F(raw[k + 1][0])
        if f1 - f0 < 1:
            warn(f"shots[{i}] has no length (same start as the next shot) - dropped"); continue
        shots.append({"i": i, "f0": f0, "f1": f1, "s": s})
    # merge zero-length drops: recompute ends
    for k in range(len(shots)):
        shots[k]["f1"] = D if k == len(shots) - 1 else shots[k + 1]["f0"]

    out_shots, trans_over = [], []
    used_windows = {}
    for k, it in enumerate(shots):
        s, f0, f1 = it["s"], it["f0"], it["f1"]
        dur = f1 - f0
        ctx = f"shots[{it['i']}] at {f0 / fps:.2f}s"
        layout = s.get("layout", "full")
        shot = {"id": f"s{k}", "from_": f0, "dur": dur, "layout": layout}
        for key in ("move", "kb", "text", "sub", "num", "color", "by", "label", "frame", "look", "size", "gap", "w", "bg", "side", "split", "fill", "anchor", "h"):
            if key in s:
                shot[key] = s[key]
        tr = s.get("trans", "cut") if k > 0 else "cut"
        shot["_trans"] = tr
        shot["_trans_d"] = int(s.get("trans_d", TRANS_D.get(tr, 0)))
        srcs = s.get("srcs") or ([s["src"]] if s.get("src") else [])
        if layout in ("full", "fit", "framed", "split", "cutout", "profile") and not srcs:
            err(f"{ctx}: layout {layout} needs src / srcs")
        if dur < F(0.3) and not s.get("short_ok"):
            warn(f"{ctx}: only {dur / fps:.2f}s on screen (flash frame?) - set short_ok if intended")
        maxs = float(pace.get("max_shot", 12))
        if dur > F(maxs) and layout not in ("card", "black", "color") and not s.get("long_ok"):
            warn(f"{ctx}: {dur / fps:.1f}s on one picture (channel max ~{maxs:.0f}s) - split it or add punch-ins")
        media = []
        for j, src in enumerate(srcs):
            mctx = f"{ctx} src {src}"
            ins = s.get("ins") or []
            t_in = float(ins[j] if j < len(ins) else s.get("in", 0))
            if is_img(src):
                path = prep_image(src, keep_alpha=layout == "cutout", ctx=mctx)
                if path:
                    media.append({"src": path, "kind": "image"})
                if layout in ("full",) and not s.get("move") and not pace.get("static_stills"):
                    shot.setdefault("move", ["push", "right", "pull", "left"][k % 4])
            else:
                need = (dur + TRANS_D["fade"] + 4) / fps
                path, pad = cut_video(src, t_in, need, fps, float(s.get("speed", 1.0)), s.get("crop"), (W, H), mctx,
                                      no_autocrop=bool(s.get("keep_bars")),
                                      soft_ok=bool(s.get("soft_ok")) or layout in ("fit", "framed", "split", "profile"))
                if path:
                    media.append({"src": path, "kind": "video"})
                    ic = inner_cuts(path, dur / fps)
                    if ic and not s.get("cuts_ok"):
                        warn(f"{mctx}: the source cuts to another scene inside this shot at +{', +'.join(f'{c:.1f}s' for c in ic[:4])} "
                             f"(pre-edited footage) - end the shot before it, or check that scene isn't used elsewhere; \"cuts_ok\": true if intended")
                key = ab(src)
                for (a0, a1, who) in used_windows.get(key, []):
                    if t_in < a1 - 0.3 and t_in + dur / fps * float(s.get("speed", 1.0)) > a0 + 0.3 and not s.get("reuse_ok"):
                        warn(f"{ctx}: reuses {os.path.basename(src)} {t_in:.1f}s, already shown in {who} - viewers notice repeats")
                        break
                used_windows.setdefault(key, []).append((t_in, t_in + dur / fps * float(s.get("speed", 1.0)), ctx))
            if media and media[-1]:
                for kk in ("fit", "ox", "oy"):
                    if kk in s:
                        media[-1][kk] = s[kk]
        if media:
            shot["media"] = media
        # punch-ins / shakes anchored to words
        pun = []
        for p in s.get("punch", []) or []:
            if isinstance(p, (str, int, float)) or (isinstance(p, dict) and "p" in p and "scale" not in p):
                p = {"at": p}
            tf = F(A.t(p.get("at"), ctx)) - f0
            if 0 <= tf < dur:
                pun.append({"f": tf, "scale": float(p.get("scale", theme.get("motion", {}).get("punch", 1.18))),
                            "x": p.get("x"), "y": p.get("y"), "ease": int(p.get("ease", 3))})
            else:
                warn(f"{ctx}: punch at {p.get('at')!r} falls outside the shot")
        if pun:
            shot["punch"] = [{k2: v for k2, v in q.items() if v is not None} for q in pun]
        shk = []
        for p in s.get("shake", []) or []:
            if not isinstance(p, dict):
                p = {"at": p}
            tf = F(A.t(p.get("at"), ctx)) - f0
            if 0 <= tf < dur:
                shk.append({"f": tf, "dur": int(p.get("dur", 10)), "amp": float(p.get("amp", 14))})
        if shk:
            shot["shake"] = shk
        out_shots.append(shot)

    # transitions -> enter / exit halves + tails + cut overlays
    for k, shot in enumerate(out_shots):
        tr, d = shot.pop("_trans"), shot.pop("_trans_d")
        if k == 0 or tr == "cut":
            continue
        prev = out_shots[k - 1]
        d = max(2, min(d, shot["dur"] - 1, prev["dur"] - 1))
        if tr in ("fade", "slide"):
            prev["tail"] = d
            shot["enter"] = {"type": tr, "d": d}
            if tr == "slide":
                prev["exit"] = {"type": "slide", "d": d}
        elif tr in ("whip", "zoom"):
            prev["exit"] = {"type": tr, "d": max(2, d // 2)}
            shot["enter"] = {"type": tr, "d": max(2, d - d // 2)}
        elif tr in ("blur", "glitch", "flash", "pop"):
            shot["enter"] = {"type": tr, "d": d}
            if tr == "flash":
                trans_over.append({"at": shot["from_"], "type": "flash", "d": d})
        elif tr in ("dip", "leak"):
            trans_over.append({"at": shot["from_"], "type": tr, "d": d})
        else:
            warn(f"shot {shot['id']}: unknown transition {tr!r} (cut used)")
            continue
        shot["_tr"] = tr

    # ---------------------------------------------------------------- overlays
    DEF_DUR = {"text": 2.0, "title": 2.6, "lower": 4.0, "stat": 3.0, "highlight": 2.5, "image": 2.5, "headline": 4.0,
               "list": 5.0, "subscribe": 3.5, "ytcard": 3.0, "corners": 4.0, "tags": 4.0, "place": 4.0, "pill": 2.5,
               "era": 4.0, "header": 4.0, "label": 3.0, "glow": 3.0, "path": 3.0,
               "vhs": 5.0, "tear": 0.3, "crt": 4.0, "page": 3.0, "win98": 3.0, "posterize": 3.0}
    overlays = []
    nocap = []
    _spoken = None
    for i, o in enumerate(plan.get("overlays", [])):
        ctx = f"overlays[{i}] {o.get('type')}"
        t0 = A.t(o.get("at", 0), ctx)
        if "until" in o:
            t1 = END if o["until"] == "end" else A.t(o["until"], ctx)   # "end" = the end of the VIDEO (incl. the tail)
        else:
            t1 = t0 + float(o.get("dur", DEF_DUR.get(o.get("type"), 2.5)))
        if t1 <= t0:
            warn(f"{ctx}: ends before it starts - given 1.5s"); t1 = t0 + 1.5
        f0, f1 = F(t0), min(D, F(t1))
        ov = {k: v for k, v in o.items() if k not in ("at", "until", "dur")}
        ov.update({"id": f"o{i}", "from_": f0, "dur": max(1, f1 - f0)})
        if o.get("type") in ("image", "ytcard", "crt", "win98", "posterize") and o.get("src"):
            ov["src"] = prep_image(o["src"], keep_alpha=True, ctx=ctx)
        if o.get("type") == "list":
            ov["items"] = [{"t": it["t"], "f": max(0, F(A.t(it.get("at", o.get("at")), ctx)) - f0)} for it in o.get("items", [])]
        if o.get("type") == "tags":
            its = o.get("items") or [{"t": o.get("text", ""), "sub": o.get("sub"), "kind": o.get("kind", "light")}]
            ov["items"] = [{"t": it["t"], "sub": it.get("sub"), "kind": it.get("kind", "light"),
                            "f": max(0, F(A.t(it.get("at", o.get("at")), ctx)) - f0)} for it in its]
            for it in ov["items"]:
                if it["f"] >= ov["dur"] - 6:
                    warn(f"{ctx}: tag {it['t']!r} appears after the overlay ends - lengthen it (until)")
        if o.get("sync") and o.get("type") in ("text", "crt", "posterize") and (o.get("type") != "text" or o.get("anim", "words") in ("words", None)):
            # reveal each word when the voice says it: match the shown words to the spoken words from the start time on
            if _spoken is None:
                _spoken = sorted(script_spelled(bb), key=lambda w: w["s"])
            shown = [norm_tok(w) for w in re.sub(r"[*\n]", " ", str(o.get("text", ""))).split() if norm_tok(w)]
            cand = [w for w in _spoken if w["s"] >= t0 - 0.4]
            wf, j, last = [], 0, 0
            for tok in shown:
                k = next((q for q in range(j, min(len(cand), j + 12)) if norm_tok(cand[q]["w"]) == tok), None)
                if k is None:
                    wf.append(last + 3)
                else:
                    wf.append(max(0, F(cand[k]["s"]) - f0)); j = k + 1
                last = wf[-1]
            if sum(1 for q in range(len(wf)) if q == 0 or wf[q] != wf[q - 1] + 3) < len(wf) // 2:
                warn(f"{ctx}: sync found few of the shown words in the voice - check the text matches what is said")
            ov["wordF"] = wf
            if o.get("type") == "text":
                ov["anim"] = "words"
        if o.get("type") == "path" and isinstance(o.get("ref"), dict):
            r = o["ref"]
            try:
                pts = json.load(open(os.path.join(P, r["file"])))[r["map"]]["paths"][r["path"]]
                ov["points"] = pts; ov.pop("ref", None)
            except Exception as e:
                err(f"{ctx}: path ref not found ({e}) - run tools/sv maps ... --outline \"{r.get('path')}\"")
        if o.get("type") not in DEF_DUR:
            err(f"{ctx}: unknown overlay type ({'/'.join(DEF_DUR)})")
        if o.get("nocap") or o.get("type") in ("title", "list", "headline", "ytcard") and o.get("nocap", True):
            nocap.append((f0, f0 + ov["dur"]))
        overlays.append(ov)
    for sh_ in out_shots:
        if sh_["layout"] in ("card", "quote"):
            nocap.append((sh_["from_"], sh_["from_"] + sh_["dur"]))
    for r in (plan.get("captions") or {}).get("skip", []) if isinstance(plan.get("captions"), dict) else []:
        nocap.append((F(A.t(r[0], "captions.skip")), F(A.t(r[1], "captions.skip"))))

    # ---------------------------------------------------------------- captions
    capth = deep_merge({"mode": "phrase", "maxWords": 3, "maxChars": 22, "y": 0.8}, theme.get("captions", {}))
    caps = []
    if capth.get("mode", "phrase") != "none" and plan.get("captions", True) is not False:
        words = script_spelled(bb)
        cap_clip = [seg for seg in bb.segs if seg["kind"] == "clip" and seg.get("captions")]
        for seg in cap_clip:
            for w in seg["words"]:
                words.append({"w": w["w"], "s": seg["out"] + w["s"] - seg["a"], "e": seg["out"] + w["e"] - seg["a"]})
        words.sort(key=lambda w: w["s"])
        mw = int(capth.get("maxWords", 3)) if capth.get("mode") != "word" else 1
        if capth.get("mode") == "line":
            mw = max(mw, 9)
        mc = int(capth.get("maxChars", 22)) if capth.get("mode") != "line" else max(int(capth.get("maxChars", 22)), 42)
        chunks, cur = [], []
        for j, w in enumerate(words):
            txt = w["w"].strip()
            if not txt:
                continue
            if cur:
                gap = w["s"] - cur[-1]["e"]
                n_chars = len(" ".join(x["w"] for x in cur)) + 1 + len(txt)
                if len(cur) >= mw or n_chars > mc or gap > 0.35 or re.search(r"[.!?;:]$", cur[-1]["w"]) or (re.search(r",$", cur[-1]["w"]) and len(cur) >= 2):
                    chunks.append(cur); cur = []
            cur.append(w)
        if cur:
            chunks.append(cur)
        for k, ch in enumerate(chunks):
            s0 = ch[0]["s"]
            nxt = chunks[k + 1][0]["s"] if k + 1 < len(chunks) else None
            e0 = ch[-1]["e"] + 0.15
            if nxt is not None and nxt - ch[-1]["e"] < 0.5:
                e0 = nxt
            f0, f1 = F(s0), F(e0)
            if any(a <= f0 < b or a < f1 <= b or (f0 <= a and f1 >= b) for a, b in nocap):
                continue
            ws = []
            for w in ch:
                t = re.sub(r"^[\"'“‘(]+|[\"'”’),;:]+$", "", w["w"].strip())
                if capth.get("punct") != "keep":
                    t = re.sub(r"[.!?]+$", "", t) if not re.fullmatch(r"[\d.]+", t) else t
                ws.append({"t": t, "f0": max(0, F(w["s"]) - f0), "f1": max(1, F(w["e"]) - f0)})
            caps.append({"from_": f0, "dur": max(2, f1 - f0), "words": ws})
        # text overlays / lower thirds sitting on the caption line
        cy = float(capth.get("y", 0.8))
        for ov in overlays:
            if ov.get("type") == "lower" and ov.get("y") is not None and abs(float(ov["y"]) - cy) < 0.12:
                warn(f"{ov['id']} lower third y={ov['y']} collides with the captions (y={cy}) - leave y unset (auto) or move it")
        cap_half_w = min(float(capth.get("maxW", 0.8)), int(capth.get("maxChars", 22)) * float(capth.get("size", 64)) * 0.56 / W) / 2
        for ov in overlays:
            if ov.get("type") == "text":
                pos = ov.get("pos", "center")
                oy = pos[1] if isinstance(pos, list) else {"bottom": 0.8, "lower": 0.66, "bl": 0.78, "br": 0.78}.get(pos, 0.5)
                ox = pos[0] if isinstance(pos, list) else {"bl": 0.27, "br": 0.73, "left": 0.27, "right": 0.73}.get(pos, 0.5)
                tw = len(str(ov.get("text", ""))) * float(ov.get("size", 120)) * 0.6 / W / 2   # half width (fraction)
                apart = abs(ox - 0.5) > cap_half_w + tw                                       # side by side, no overlap
                if abs(oy - cy) < 0.1 and not apart:
                    for c in caps:
                        if c["from_"] < ov["from_"] + ov["dur"] and ov["from_"] < c["from_"] + c["dur"]:
                            warn(f"{ov['id']} text {ov.get('text')!r} sits on the caption line while captions show - move it (pos) or set nocap")
                            break

    # ---------------------------------------------------------------- audio mix
    mix_rel, mix_report = mix_audio(plan, style, bb, A, out_shots, overlays, trans_over, D, fps, sfx_prof)

    # ---------------------------------------------------------------- fonts + lint + write
    fonts = collect_fonts(theme, overlays)
    write_fonts(fonts)
    lint_pace(out_shots, pace, fps, D)
    for sh_ in out_shots:
        sh_.pop("_tr", None)
    tl = {"fps": fps, "width": W, "height": H, "durationInFrames": D, "theme": theme, "shots": out_shots,
          "overlays": overlays, "captions": caps, "trans": trans_over, "fadeOut": int(plan.get("fade_out", 20)),
          "audio": {"mix": mix_rel} if mix_rel else {}, "title": plan.get("title", "")}
    out = os.environ.get("SV_TIMELINE_OUT") or os.path.join(SRC_DIR, "timeline.json")
    json.dump(tl, open(out, "w"), indent=1)
    report(plan, tl, bb, mix_report, fps)


def script_spelled(bb):
    """VO words in output time, spelled + punctuated like vo/<take>.txt when it exists (Whisper mishears names)."""
    out = []
    for seg in bb.segs:
        if seg["kind"] != "vo":
            continue
        ws = seg["words"]
        txtf = seg["file"].rsplit(".", 1)[0] + ".txt"
        if os.path.exists(txtf) and ws:
            script = open(txtf).read().split()
            a = [norm_tok(w["w"]) for w in ws]
            b = [norm_tok(w) for w in script]
            sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
            mapped = [w["w"] for w in ws]
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "equal":
                    for k in range(i2 - i1):
                        mapped[i1 + k] = script[j1 + k]
                elif tag == "replace":
                    ni, nj = i2 - i1, j2 - j1
                    n1 = min(ni, nj) - 1
                    for k in range(n1):                      # one to one, then the rest onto the last word
                        mapped[i1 + k] = script[j1 + k]
                    mapped[i1 + n1] = " ".join(script[j1 + n1:j2])
                    for k in range(n1 + 1, ni):              # extra Whisper pieces ("1" ",500") show nothing
                        mapped[i1 + k] = ""
            for w, m in zip(ws, mapped):
                out.append({"w": m, "s": seg["out"] + w["s"] - seg["a"], "e": seg["out"] + w["e"] - seg["a"]})
        else:
            for w in ws:
                out.append({"w": w["w"], "s": seg["out"] + w["s"] - seg["a"], "e": seg["out"] + w["e"] - seg["a"]})
    return out


# ====================================================================== audio
def place(buf, y, at_s, gain=1.0):
    i = int(round(at_s * SR))
    if i < 0:
        y = y[-i:]; i = 0
    if i >= len(buf) or len(y) == 0:
        return
    n = min(len(y), len(buf) - i)
    buf[i:i + n] += y[:n] * gain


def env_follow(active, attack_s=0.12, release_s=0.45):
    """0/1 activity per sample block -> smoothed 0..1 (block = 10 ms)"""
    out = np.zeros_like(active, dtype=np.float32)
    a = 1 - np.exp(-1 / (attack_s * 100)); r = 1 - np.exp(-1 / (release_s * 100))
    v = 0.0
    for i, x in enumerate(active):
        v += (x - v) * (a if x > v else r)
        out[i] = v
    return out


def hit_offset(y, kind):
    """where the 'hit' of a sound file is, in seconds: whoosh = loudest point, riser = its end, others = onset"""
    if len(y) == 0:
        return 0.0
    m = np.abs(y).max(axis=1)
    blk = 480
    e = np.array([m[i:i + blk].max() for i in range(0, len(m), blk)]) if len(m) > blk else np.array([m.max()])
    if kind in ("whoosh", "swoosh"):
        return float(np.argmax(e) * blk / SR)
    if kind == "riser":
        return len(y) / SR - 0.02
    thr = e.max() * 0.25
    on = int(np.argmax(e > thr)) if (e > thr).any() else 0
    return float(on * blk / SR)


def mix_audio(plan, style, bb, A, shots, overlays, trans_over, D, fps, sfx_prof):
    total = D / fps
    n = int(total * SR) + SR
    voice = np.zeros((n, 2), np.float32)
    clipa = np.zeros((n, 2), np.float32)
    music = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    rep = {"voice_lufs": None, "music": [], "sfx": 0}
    VO_T = -16.0
    # voice takes: one gain per take file
    take_gain = {}
    for seg in bb.segs:
        if seg["kind"] == "vo":
            if seg["file"] not in take_gain:
                full = pcm(seg["file"])
                take_gain[seg["file"]] = VO_T - lufs(full)
            y = pcm(seg["file"], seg["a"], seg["b"], take_gain[seg["file"]] + seg["gain_db"])
            place(voice, y, seg["out"])
        elif seg["kind"] == "clip":
            y = pcm(seg["file"], seg["a"], seg["b"])
            if len(y):
                g = VO_T - 1.0 - lufs(y) + seg["gain_db"]
                y = y * 10 ** (g / 20)
                fl = min(len(y) // 4, int(0.012 * SR))         # 12 ms fades: no clicks at the edges
                if fl > 1:
                    ramp = np.linspace(0, 1, fl, dtype=np.float32)[:, None]
                    y[:fl] *= ramp; y[-fl:] *= ramp[::-1]
                place(clipa, y, seg["out"])
            else:
                warn(f"clip {seg['rel']} has no audio track")
    # shot-level clip sound (a video shot with "audio": true plays its own sound under / instead of the voice)
    for i, s in enumerate(plan.get("shots", [])):
        if s.get("audio") and s.get("src") and not is_img(s["src"]):
            t = A.t(s.get("at", 0), f"shots[{i}]")
            match = next((x for x in shots if abs(x["from_"] / fps - t) < 1.5 / fps), None)
            if not match:
                continue
            dur = match["dur"] / fps
            y = pcm(ab(s["src"]), float(s.get("in", 0)), float(s.get("in", 0)) + dur * float(s.get("speed", 1)))
            if len(y):
                g = VO_T - 1.0 - lufs(y) + float(s.get("gain_db", -8 if bb.words() else 0))
                place(clipa, y * 10 ** (g / 20), t)
    # speech activity (10 ms blocks) for ducking
    blocks = int(total * 100) + 100
    act_v = np.zeros(blocks, np.float32)
    for w in bb.words(("vo",)):
        act_v[int(w["s"] * 100):int(w["e"] * 100) + 1] = 1
    for seg in bb.segs:
        if seg["kind"] == "clip":
            act_v[int(seg["out"] * 100):int((seg["out"] + seg["dur"]) * 100) + 1] = np.maximum(act_v[int(seg["out"] * 100):int((seg["out"] + seg["dur"]) * 100) + 1], 1)
    # bridge short gaps so the bed doesn't pump between words
    gap_fill = int(float(style.get("music", {}).get("bridge_s", 0.7)) * 100)
    idx = np.where(act_v > 0)[0]
    for a_, b_ in zip(idx[:-1], idx[1:]):
        if 1 < b_ - a_ <= gap_fill:
            act_v[a_:b_] = 1
    duck = env_follow(act_v)
    clip_act = np.zeros(blocks, np.float32)
    for seg in bb.segs:
        if seg["kind"] == "clip":
            clip_act[int(seg["out"] * 100):int((seg["out"] + seg["dur"]) * 100) + 1] = 1
    clip_duck = env_follow(clip_act)
    # music cues
    mdef = style.get("music", {})
    for i, mc in enumerate(plan.get("music", [])):
        ctx = f"music[{i}]"
        f = ab(mc["file"]) if mc.get("file") else None
        if not f or not os.path.exists(f):
            err(f"{ctx}: music file missing: {mc.get('file')} (tools/music.py get ...)"); continue
        t0 = A.t(mc.get("at", 0), ctx)
        u_ = mc.get("until", "end")
        t1 = total if u_ == "end" else min(total, A.t(u_, ctx))
        if t1 - t0 < 0.5:
            warn(f"{ctx}: shorter than 0.5 s - skipped"); continue
        y = pcm(f, float(mc.get("start", 0)))
        if len(y) < SR:
            err(f"{ctx}: could not decode {mc['file']}"); continue
        need = int((t1 - t0) * SR)
        if len(y) < need:
            if mc.get("loop", True):
                reps = int(np.ceil(need / len(y)))
                xf = int(1.5 * SR)
                seg_ = y.copy()
                for _ in range(reps):
                    if len(seg_) >= need:
                        break
                    ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
                    head = y[:xf] * ramp
                    seg_[-xf:] = seg_[-xf:] * ramp[::-1] + head
                    seg_ = np.concatenate([seg_, y[xf:]])
                y = seg_
            else:
                warn(f"{ctx}: track is {len(y) / SR:.0f}s, cue needs {(t1 - t0):.0f}s - it ends early (loop true or add a cue)")
        y = y[:need].copy()
        y *= 10 ** ((-16.0 - lufs(y)) / 20)          # level the part that is actually used (tracks build up)
        fi = int(float(mc.get("fade_in", 0.8)) * SR); fo = int(float(mc.get("fade_out", 1.5)) * SR)
        if fi > 1:
            y[:fi] *= np.linspace(0, 1, min(fi, len(y)), dtype=np.float32)[:, None]
        if fo > 1:
            y[-fo:] *= np.linspace(1, 0, min(fo, len(y)), dtype=np.float32)[:, None]
        under = float(mc.get("level_db", mdef.get("level_db", -11)))   # dB vs the voice (-16) while someone speaks
        solo = float(mc.get("solo_db", mdef.get("solo_db", -5)))       # dB vs the voice when nobody speaks
        under_clip = under - float(mdef.get("clip_extra_duck_db", 6))
        if mc.get("duck", True):
            b0 = int(t0 * 100); nb = len(y) // 480 + 1
            d = duck[b0:b0 + nb]; dc = clip_duck[b0:b0 + nb]
            if len(d) < nb:
                d = np.pad(d, (0, nb - len(d))); dc = np.pad(dc, (0, nb - len(dc)))
            gdb = solo + (under - solo) * d + (under_clip - under) * dc
            g = 10 ** (gdb / 20)
            gs = np.repeat(g, 480)[:len(y)]
            y *= gs[:, None]
        else:
            y *= 10 ** (under / 20)
        place(music, y, t0)
        rep["music"].append({"file": os.path.basename(f), "from": round(t0, 2), "to": round(t1, 2), "under_db": under, "solo_db": solo})
    # sound effects: automatic from the channel's profile + the plan's own
    pick = SfxPicker()
    level = float(sfx_prof.get("level_db", -14))
    events = []   # (time, category, gain_db)
    if sfx_prof.get("auto", True):
        def cat_of(key):
            v = sfx_prof.get(key)
            if isinstance(v, str):
                return [v]
            return v or [None]
        for sh_ in shots:
            tr = sh_.get("_tr")
            if tr and cat_of("transition")[0]:
                c = cat_of(f"trans_{tr}") if sfx_prof.get(f"trans_{tr}") else cat_of("transition")
                if c and c[0]:
                    events.append((sh_["from_"] / fps, c[0], 0))
            for p in sh_.get("punch", []) or []:
                if cat_of("punch")[0]:
                    events.append(((sh_["from_"] + p["f"]) / fps, cat_of("punch")[0], -2))
            if sh_["layout"] == "card" and cat_of("card")[0]:
                for c in cat_of("card"):
                    events.append((sh_["from_"] / fps, c, 0))
            if sh_.get("shake") and cat_of("shake")[0]:
                for q in sh_["shake"]:
                    events.append(((sh_["from_"] + q["f"]) / fps, cat_of("shake")[0], 0))
        for ov in overlays:
            c = cat_of(ov["type"])
            if c and c[0]:
                if ov["type"] == "tags":
                    for it in ov.get("items", []):
                        events.append(((ov["from_"] + it["f"]) / fps, c[0], -3))
                else:
                    events.append((ov["from_"] / fps, c[0], -3 if ov["type"] in ("text", "highlight") else 0))
    for i, e in enumerate((sfx_prof.get("extra") or []) + (plan.get("sfx_extra") or [])):
        t = A.t(e.get("at"), f"sfx_extra[{i}]")
        events.append((t + float(e.get("off", 0)), e.get("cat") or e.get("file"), float(e.get("gain_db", 0))))
    events.sort()
    min_gap = float(sfx_prof.get("min_gap", 0.35))
    last_t = -9
    for t, cat, gdb in events:
        if cat is None:
            continue
        if t - last_t < min_gap:
            continue
        f = pick.get(cat)
        if not f:
            warn(f"sound effect category {cat!r} has no files in {SFXLIB}"); continue
        y = pcm(f)
        if not len(y):
            continue
        pk = np.abs(y).max() + 1e-9
        y = y / pk * 10 ** ((level + gdb - 4) / 20)     # peak-normalised, then the channel's sfx level vs the voice
        kind = cat.split("-")[0] if not os.path.exists(ab(cat)) else os.path.basename(cat).split("-")[0]
        place(fx, y, t - hit_offset(y, kind))
        last_t = t
        rep["sfx"] += 1
    mixd = voice + clipa + music + fx
    master = float(plan.get("master_lufs", style.get("music", {}).get("master_lufs", -14.0)))   # YouTube plays at -14; some channels master louder
    L = lufs(mixd[: int(total * SR)])
    g = 10 ** ((master - L) / 20) if np.isfinite(L) and L > -70 else 1.0
    mixd *= g
    pk = float(np.abs(mixd).max())
    lim = 10 ** (-1.2 / 20)
    if pk > lim:
        mixd = soft_limit(mixd, lim)
    mixd = mixd[: int(total * SR)]
    import soundfile as sf
    out = os.path.join(M, "mix.wav")
    sf.write(out, mixd, SR, subtype="PCM_24")
    rep["voice_lufs"] = round(lufs((voice * g)[: int(total * SR)]), 1) if voice.any() else None
    rep["master_lufs"] = round(lufs(mixd), 1)
    rep["peak_dbfs"] = round(float(20 * np.log10(np.abs(mixd).max() + 1e-12)), 2)
    rep["music_under_voice_lufs"] = round(float(music_under(music * g, act_v)), 1) if music.any() else None
    # stems for QA (voice only, music only)
    sf.write(os.path.join(P, "qa", "stem_voice.wav") if os.path.isdir(os.path.join(P, "qa")) else os.path.join(M, "stem_voice.wav"), (voice * g)[: int(total * SR)], SR, subtype="PCM_16")
    return "m/mix.wav", rep


def music_under(music, act):
    """loudness (LUFS) of the music bed while someone speaks"""
    blk = 480
    nb = min(len(act), len(music) // blk)
    sel = np.repeat(act[:nb] > 0, blk)
    y = music[: nb * blk][sel]
    if len(y) < SR:
        return -99.0
    return lufs(y)


def soft_limit(y, lim):
    """look-ahead peak limiter (5 ms attack, 80 ms release) so no sample crosses lim"""
    a = np.abs(y).max(axis=1)
    need = np.minimum(1.0, lim / np.maximum(a, 1e-9))
    la = int(0.005 * SR)
    # look-ahead: minimum gain over the next la samples
    from numpy.lib.stride_tricks import sliding_window_view
    padded = np.concatenate([need, np.ones(la)])
    g = sliding_window_view(padded, la + 1).min(axis=1)[: len(need)]
    rel = 1 - np.exp(-1 / (0.08 * SR))
    out = np.empty_like(g)
    v = 1.0
    for i in range(len(g)):
        v = g[i] if g[i] < v else v + (g[i] - v) * rel
        out[i] = v
    return y * out[:, None].astype(np.float32)


# ====================================================================== fonts
FIXED_FONTS = ["Montserrat:800", "Montserrat:600", "Roboto:700", "Merriweather:700"]


def collect_fonts(theme, overlays):
    fs = list(FIXED_FONTS)
    def add(x):
        if isinstance(x, str) and x and x not in fs:
            fs.append(x)
    for sec, d in theme.items():
        if isinstance(d, dict):
            for k, v in d.items():
                if k == "font" or k.endswith("Font"):
                    add(v)
    if any(o.get("type") in ("crt", "page", "win98", "posterize") for o in overlays):
        an = theme.get("analog") or {}
        for k, d in (("vcrFont", "VT323:400"), ("monoFont", "Courier Prime:700"), ("serifFont", "Old Standard TT:400")):
            add(an.get(k, d))
        add("Inter:700")
    for o in overlays:
        f_ = o.get("font")
        if f_ not in ("mono", "serif"):
            add(f_)
        add(o.get("accentFont"))
        if isinstance(o.get("style"), dict):
            add(o["style"].get("font"))
    return fs


def write_fonts(fonts):
    gf = os.path.join(P, "studio", "node_modules", "@remotion", "google-fonts", "dist", "esm")
    lines = ['// Written by edit/stylelib.py from the fonts the plan uses. Do not edit by hand.']
    entries, waits, seen = [], [], set()
    pick = ("const pick = (info: any, want: number, st = \"normal\") => {\n"
            "  const ws = Object.keys(info.fonts?.[st] ?? info.fonts?.normal ?? {}).map(Number).sort((a, b) => Math.abs(a - want) - Math.abs(b - want));\n"
            "  return ws.length ? ws[0] : want;\n};")
    imports = []
    n = 0
    for spec in fonts:
        name, _, w = spec.partition(":")
        mod = re.sub(r"[^A-Za-z0-9]", "", name)
        if os.path.isdir(gf) and not os.path.exists(os.path.join(gf, mod + ".mjs")):
            warn(f"font {name!r} is not a Google font Remotion knows ({mod}.mjs) - using Montserrat instead; pick the closest Google font")
            continue
        if spec in seen:
            continue
        seen.add(spec)
        imports.append(f'import {{ loadFont as f{n}, getInfo as g{n} }} from "@remotion/google-fonts/{mod}";')
        entries.append((spec, n, int(w.rstrip("i") or 700), w.endswith("i")))
        n += 1
    body = [pick]
    for spec, k, w, it in entries:
        st = "italic" if it else "normal"
        body.append(f"const w{k} = pick(g{k}(), {w}, {json.dumps(st)});")
        body.append(f'const l{k} = f{k}({json.dumps(st)}, {{ weights: [String(w{k})] as any, subsets: ["latin"] as any }});')
    body.append("export const FONTS: Record<string, { family: string; weight: number }> = {")
    for spec, k, w, it in entries:
        body.append(f'  {json.dumps(spec)}: {{ family: l{k}.fontFamily, weight: w{k} }},')
    body.append("};")
    body.append("export const FONT_WAIT: Promise<void>[] = [" + ", ".join(f"l{k}.waitUntilDone()" for _, k, _, _ in entries) + "];")
    open(os.path.join(SRC_DIR, "fonts.gen.ts"), "w").write("\n".join(lines + imports + body) + "\n")


# ====================================================================== lint + report
def lint_pace(shots, pace, fps, D):
    if not shots:
        return
    lens = [s["dur"] / fps for s in shots]
    avg = sum(lens) / len(lens)
    ref = pace.get("avg_shot")
    if ref:
        dev = (avg - ref) / ref
        msg = f"average shot {avg:.2f}s vs channel {ref:.2f}s ({dev:+.0%})"
        (warn if abs(dev) > 0.35 else info)(msg + (" - outside +-35%: add / remove cuts" if abs(dev) > 0.35 else ""))
    hl = float(pace.get("hook_len", 0) or 0)
    href = pace.get("hook_avg_shot")
    if hl and href:
        hs = [s["dur"] / fps for s in shots if s["from_"] / fps < hl]
        if hs:
            havg = sum(hs) / len(hs)
            dev = (havg - href) / href
            (warn if abs(dev) > 0.35 else info)(f"hook (first {hl:.0f}s) average shot {havg:.2f}s vs channel {href:.2f}s ({dev:+.0%})")
    # graphics-only time (cards, quotes, colour frames) vs the channel's
    cardf = sum(s["dur"] for s in shots if s["layout"] in ("card", "quote", "color", "black"))
    share = cardf / max(1, D)
    ref = pace.get("card_share")
    if ref is not None:
        (warn if share > ref + 0.12 else info)(f"cards / graphics-only screens are {share:.0%} of the video vs the channel's {ref:.0%}"
                                                + (" - too many: show footage / photos instead" if share > ref + 0.12 else ""))
    else:
        info(f"cards / graphics-only screens: {share:.0%} of the video")
    imgs = sum(1 for s in shots if s.get("media") and s["media"][0]["kind"] == "image")
    vids = sum(1 for s in shots if s.get("media") and s["media"][0]["kind"] == "video")
    info(f"{len(shots)} shots: {vids} video, {imgs} stills, {len(shots) - vids - imgs} cards/other")
    ir = pace.get("image_ratio")
    if ir is not None and (vids + imgs):
        mine = imgs / (vids + imgs)
        if abs(mine - ir) > 0.25:
            warn(f"stills are {mine:.0%} of pictures vs the channel's {ir:.0%} - the look will differ")


def report(plan, tl, bb, mix, fps):
    lines = [f"# Build report - {plan.get('title', '')}", ""]
    D = tl["durationInFrames"]
    lines.append(f"Length {int(D / fps // 60)}:{D / fps % 60:04.1f} ({D} frames @ {fps} fps, {tl['width']}x{tl['height']}), "
                 f"{len(tl['shots'])} shots, {len(tl['overlays'])} overlays, {len(tl['captions'])} caption chunks")
    if plan.get("target_min"):
        tgt = float(plan["target_min"]) * 60
        dev = (D / fps - tgt) / tgt
        (warn if abs(dev) > 0.15 else info)(f"length {D / fps:.0f}s vs target {tgt:.0f}s ({dev:+.0%})")
    lines.append(f"Mix: master {mix.get('master_lufs')} LUFS, voice {mix.get('voice_lufs')} LUFS, music under voice ~{mix.get('music_under_voice_lufs')} LUFS, "
                 f"peak {mix.get('peak_dbfs')} dBFS, {mix.get('sfx')} sound effects, music cues: {len(mix.get('music', []))}")
    if mix.get("peak_dbfs") is not None and mix["peak_dbfs"] > -0.9:
        warn(f"mix peak {mix['peak_dbfs']} dBFS (should be <= -1)")
    if not mix.get("music") and not plan.get("no_music"):
        warn("no music cues (set no_music: true if the channel uses none)")
    lines += ["", f"## ERRORS ({len(ERR)})"] + [f"- {e}" for e in ERR]
    lines += ["", f"## WARNINGS ({len(WARN)})"] + [f"- {w}" for w in WARN]
    lines += ["", "## Info"] + [f"- {i}" for i in INFO]
    open(os.path.join(P, "edit", "build_report.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    if ERR:
        print(f"\nBUILD FAILED: {len(ERR)} error(s) - fix edit/plan.json and run again")
        sys.exit(2)
    print(f"\nBUILD OK ({len(WARN)} warnings)")


if __name__ == "__main__":
    os.makedirs(os.path.join(P, "qa"), exist_ok=True)
    build()
