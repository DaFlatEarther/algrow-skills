"""Cut every footage shot from the downloaded library, locally (no YouTube request).

  1. index: each library video decoded once at 1 fps, every frame embedded with SigLIP + its hard cuts (fastscan.grid), cached
  2. match: every shot's description against the frames of the videos its source allows (official game footage
     for game lines, Creative Commons stock for generic lines); global greedy so one moment serves one shot
  3. cut: up to 3 candidates per shot -> broll_lib/<shot>/lib_<video>_<t>.mp4 + broll_lib/manifest.json
     (the manifest format source.py vision / pick reads), and review sheets (6 lines per sheet, 3 lettered candidates each)

usage (from the project folder, or LIBCUT_ROOT=<folder>; the library folder is <root>/library or LIBCUT_LIB):
  python source.py cut --index            index the library while source.py library downloads, at below-normal priority (stops when
                                           source.py library writes library/.done, or its log says EXIT). source.py library --index
                                           starts this for you.
  python source.py cut [--sheets-only] [--partial]
The shot list is LIBCUT_SHOTS (default build/shots.json: {"shots": [{"id", "dev": "foot", "src": "T", "subj", "dur",
"line"}]}; without it, the footage lines of build/timeline.json or build/plan.json: "src" "S" for "real": false lines); a shot's "src" tag matches library entries with the same tag (lower case); "S" / "P" match "stock";
other mappings in LIBCUT_TAGS (a JSON file: {"T": ["trailer", "keynote"], ...}). A later round:
LIBCUT_OUT=broll_lib2 LIBCUT_ONLY=<json list of ids> LIBCUT_AVOID=broll_lib/picks.json LIBCUT_MIN=0.003 (min stock score).
library/exclude.json: video ids never used (duplicates, watermarks). broll_free/manifest.json (source.py stock with the
free archives) is merged in as extra candidates. Then source.py verdicts turns the eye check into picks.json.

Clean takes only (gate rows 2 and 14):
  - windows come from the video's BODY: past min(25 s, 15 %) and before the last max(15 s, 10 %) (3 s / 2 s under 90 s),
    unless the intro is wanted: "intro_ok": true on the library entry, or "keep_intro": true on the shot;
  - every picked window is scanned at the full frame rate (source.py window: hard cuts, dissolves, the source's black
    frames, slow dissolves) and EXCLUDED when any falls within 0.05 s of the clip; one cut moves the window just past it,
    2+ cuts mark the video a montage for that shot (its other windows are skipped); the cut clip is checked again after
    the re-encode and thrown away when dirty;
  - the first 0.6 s of every cut clip is checked for a flat opening (source.py lead-in: an empty frame, a fade, a title still
    building; dark / still are reported with it): marked "IN?" on the
    review sheet and "lead_in" in the manifest, for the reviewer.
LIBCUT_NO_CLEAN=1 skips the full-frame-rate scan (never for a delivery).
Fast-cut sources (trailers, ads: takes of 1-3 s): a window is the shot's length + LIBCUT_PAD (default 1.0 s), times
LIBCUT_SLOW (default 1.0). hf_build slows a short clean take down to 0.8x by itself, so LIBCUT_SLOW=0.8 LIBCUT_PAD=0.2
asks for the shortest take the builder can still use (a 3 s line then needs a 2.6 s take instead of 4 s).

Fast index (default; LIBCUT_FAST_INDEX=0 = the old fastscan.grid path, three decodes per video):
  ONE ffmpeg decode per video gives the SigLIP frames (224 x 224, straight to the model, no PIL), the 8 fps grey frames
  for the hard cuts and the black-bar test. A frame that looks like the last embedded one (no cut in between, 64x36
  grey difference < LIBCUT_DEDUP, default 3.0 of 255, at most LIBCUT_DEDUP_MAX s apart, default 4) reuses its embedding
  instead of running the model (LIBCUT_DEDUP=0 embeds every frame). Same cache files as before (library/emb/*.npz +
  *.bars.npy), so the match step and fastscan read them unchanged. Measured on 1080p trailers and stock: see references/broll-sourcing.md (speed).
"""
import io, json, os, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
FULL = Path(os.environ.get("LIBCUT_ROOT", ".")).resolve()
sys.path.insert(0, str(HERE))
import fastscan  # noqa: E402
import clean_window  # noqa: E402
import lead_in  # noqa: E402
import sources  # noqa: E402

LIB = Path(os.environ["LIBCUT_LIB"]).resolve() if os.environ.get("LIBCUT_LIB") else FULL / "library"
OUT = FULL / os.environ.get("LIBCUT_OUT", "broll_lib")
FAST_INDEX = os.environ.get("LIBCUT_FAST_INDEX", "1") != "0"
DEDUP = float(os.environ.get("LIBCUT_DEDUP", "3.0"))          # 64x36 grey mean difference (0-255) below which a frame
DEDUP_MAX = float(os.environ.get("LIBCUT_DEDUP_MAX", "4.0"))  # reuses the last embedding, at most this many s apart
lib, shots, TAGS, ONLY, AVOID = {}, [], {}, None, {}


VIDEO_TYPES = {"broll", "footage", "video", "stock", "official", "game", "screen", "foot", "b-roll"}


def load_shots():
    """LIBCUT_SHOTS / build/shots.json, else derived from build/timeline.json (durations) or build/plan.json:
    every video footage line becomes {"id", "dev": "foot", "src", "subj", "dur", "line"}; "src" is the shot's own
    "src" (a library tag), else "S" (stock) for generic lines ("real": false) and "T" (tag "t") for the rest"""
    f = Path(os.environ["LIBCUT_SHOTS"]) if os.environ.get("LIBCUT_SHOTS") else FULL / "build" / "shots.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["shots"]
    for g in (FULL / "build" / "timeline.json", FULL / "build" / "plan.json"):
        if g.exists():
            d = json.loads(g.read_text(encoding="utf-8"))
            out = []
            for x in (d.get("shots") if isinstance(d, dict) else d) or []:
                if str(x.get("type") or "").lower() not in VIDEO_TYPES or x.get("kind") == "photo":
                    continue
                dur = float(x["end"]) - float(x["start"]) if "end" in x and "start" in x else float(x.get("dur") or 4.0)
                out.append({"id": x["id"], "dev": "foot", "src": x.get("src") or ("S" if x.get("real") is False else "T"),
                            "subj": x.get("subject") or x.get("literal") or x.get("query") or x.get("line"),
                            "dur": round(dur, 2), "line": x.get("line")})
            print(f"shot list: {len(out)} footage lines from {g.name} (no {f.name})")
            return out
    sys.exit(f"no shot list: {f}, build/timeline.json or build/plan.json")


def load_project():
    """the library, the shot list and the tag map (not needed by --index)"""
    global lib, shots, TAGS, ONLY, AVOID
    only = os.environ.get("LIBCUT_ONLY", "").strip()           # the doc says "<json list of ids>": inline JSON or a file
    ONLY = set(json.loads(only if only.startswith("[") else Path(only).read_text(encoding="utf-8"))) if only else None
    AVOID = json.loads(Path(os.environ["LIBCUT_AVOID"]).read_text(encoding="utf-8")) if os.environ.get("LIBCUT_AVOID") else {}
    lib = json.loads((LIB / "library.json").read_text(encoding="utf-8"))
    # the same video twice (an official post's video is the reveal trailer): keep one copy, or one moment shows up twice
    for v in json.loads((LIB / "exclude.json").read_text(encoding="utf-8")) if (LIB / "exclude.json").exists() else []:
        for k in [k for k in lib if k == v or k.startswith(v + "@")]:          # a video id drops all its parts
            lib.pop(k, None)
    shots = load_shots()
    TAGS = {"S": ["stock"], "P": ["stock"]}
    if os.environ.get("LIBCUT_TAGS"):
        TAGS.update(json.loads(Path(os.environ["LIBCUT_TAGS"]).read_text(encoding="utf-8")))
    for s in shots:                                   # a shot's own tag matches library entries with that tag
        if s.get("src") and s["src"] not in TAGS:
            TAGS[s["src"]] = [s["src"].lower()]


def low_priority():
    """the shared priority level (priority.py): below normal for this process and every ffmpeg it starts, with
    efficiency-mode throttling off (Idle, or below normal under efficiency mode, starved it on a busy Windows 11 PC)"""
    import priority
    priority.apply()


fastscan.FPS = 1.0                    # 1 frame a second is enough to match a description; hard cuts are found at 8 fps
CUT_FPS, GW, GH, SZ = 8, 64, 36, 224


def _bars_of(fr):
    """fr: (n, 36, 64) grey frames -> True where the frame has black bars (see bars())"""
    fr = fr.astype(np.float32)
    side = np.maximum(fr[:, :, :6].mean(axis=(1, 2)), fr[:, :, -6:].mean(axis=(1, 2)))
    tb = np.maximum(fr[:, :3, :].mean(axis=(1, 2)), fr[:, -3:, :].mean(axis=(1, 2)))
    mid = fr[:, :, 16:48].mean(axis=(1, 2))
    return ((side < 14) & (mid > 30)) | ((tb < 10) & (mid > 30) & (fr[:, :3, :].std(axis=(1, 2)) < 3))


def _cuts_of(g):
    """yt_fast.hard_cuts on 8 fps 64x36 grey frames already decoded (same threshold)"""
    if len(g) < 3:
        return []
    d = np.abs(np.diff(g.astype(np.int16), axis=0)).mean(axis=(1, 2))
    thr = max(18.0, float(np.median(d)) * 6)
    return [(i + 1) / CUT_FPS for i in range(len(d)) if d[i] > thr]


def fast_index(f, fps, dedup=None, dedup_max=None, model=None):
    """ONE decode -> (t, e, cuts, dur) in fastscan.grid's format + the black-bar flags per index frame, both cached in
    <library>/../emb. Frames go to SigLIP as 224 x 224 tensors (the size the model sees anyway); a frame like the last
    embedded one reuses its embedding (dedup). Returns (t, e, cuts, dur, stats)."""
    import torch
    import subject_check
    f = Path(f)
    dedup = DEDUP if dedup is None else dedup
    dedup_max = DEDUP_MAX if dedup_max is None else dedup_max
    m = model or subject_check._load()
    st = {"decode_s": 0.0, "embed_s": 0.0, "frames": 0, "embedded": 0}
    t0 = time.time()
    with tempfile.TemporaryDirectory() as td:
        grey = Path(td) / "g.raw"
        fc = (f"[0:v]split=2[a][b];[a]fps={fps},scale={SZ}:{SZ}:flags=bicubic,format=rgb24[ao];"
              f"[b]fps={CUT_FPS},scale={GW}:{GH},format=gray[bo]")
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-an", "-filter_complex", fc,
                            "-map", "[ao]", "-f", "rawvideo", "pipe:1", "-map", "[bo]", "-f", "rawvideo", str(grey)],
                           capture_output=True)
        a = np.frombuffer(p.stdout, np.uint8)
        g = np.fromfile(grey, np.uint8) if grey.exists() else np.zeros(0, np.uint8)
    st["decode_s"] = time.time() - t0
    n = a.size // (SZ * SZ * 3)
    frames = a[: n * SZ * SZ * 3].reshape(n, SZ, SZ, 3)
    ng = g.size // (GW * GH)
    g = g[: ng * GW * GH].reshape(ng, GH, GW)
    cuts = _cuts_of(g)
    t = (np.arange(n) + 0.5) / fps
    gi = np.clip(np.round(np.arange(n) / fps * CUT_FPS).astype(int), 0, max(0, ng - 1))   # grey frame at each index time
    gref = g[gi] if ng else np.zeros((n, GH, GW), np.uint8)
    # which frames run the model: the first, any after a cut, any that changed, and at least every dedup_max s
    src, last, ci = np.arange(n), None, np.array(cuts)
    for i in range(n):
        if last is not None and dedup > 0 and t[i] - t[last] < dedup_max \
                and not ((ci > t[last]) & (ci <= t[i] + 0.5 / CUT_FPS)).any() \
                and float(np.abs(gref[i].astype(np.int16) - gref[last]).mean()) < dedup:
            src[i] = last
        else:
            last = i
    todo = np.unique(src)
    t1 = time.time()
    e = np.zeros((n, 768), np.float32)
    with torch.no_grad():
        for k in range(0, len(todo), 32):
            idx = todo[k:k + 32]
            x = torch.from_numpy(frames[idx].copy()).permute(0, 3, 1, 2).float().div_(127.5).sub_(1.0)   # SigLIP: mean .5, std .5
            out = m.get_image_features(pixel_values=x)
            out = out.pooler_output if hasattr(out, "pooler_output") else out
            e[idx] = torch.nn.functional.normalize(out, dim=-1).numpy()
    e = e[src]
    st.update(embed_s=time.time() - t1, frames=int(n), embedded=int(len(todo)))
    dur = n / fps
    cache = f.parent.parent / "emb" / (f.name + ".npz")
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, t=t, e=e, cuts=np.array(cuts), dur=dur)
    np.save(f.parent.parent / "emb" / (f.name + ".bars.npy"), _bars_of(gref) if n else np.zeros(0, bool))
    fastscan._MEM[str(f.resolve())] = (t, e, cuts, dur)
    return t, e, cuts, dur, st


def index(vid, meta):
    """frames at 1 fps (stock 0.5 fps) embedded once + hard cuts, cached in library/emb (fastscan.grid's format)"""
    f = (LIB / meta["file"]).resolve()
    fps = 1.0 if meta.get("official") else 0.5               # stock: long slow takes, one frame every 2 s is enough
    fastscan.FPS = fps
    cache = f.parent.parent / "emb" / (f.name + ".npz")
    if FAST_INDEX and not (cache.exists() and cache.stat().st_mtime >= f.stat().st_mtime):
        return fast_index(f, fps)[:4]
    return fastscan.grid(f)


def bars(vid, meta, fps):
    """per second: True when the frame has black bars at the sides or top/bottom (portrait phone captures,
    letterboxed 4:3): such moments are not clean 16:9 and are never used"""
    f = (LIB / meta["file"]).resolve()
    cache = f.parent.parent / "emb" / (f.name + ".bars.npy")
    if cache.exists():
        return np.load(cache)
    W, H = 64, 36
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-an", "-vf", f"fps={fps},scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    a = np.frombuffer(p.stdout, np.uint8)
    n = a.size // (W * H)
    out = _bars_of(a[: n * W * H].reshape(n, H, W))
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, out)
    return out


def index_loop():
    """index each library video as soon as it lands (runs while library.py downloads the next one), low priority.
    Stops when library.py writes <library>/.done (or its log says EXIT) and nothing new is left."""
    low_priority()
    done = set()
    while True:
        try:
            L = json.loads((LIB / "library.json").read_text(encoding="utf-8")) if (LIB / "library.json").exists() else {}
        except ValueError:                                  # library.py is writing it: read again next round
            L = {}
        new = [v for v in L if v not in done and (LIB / L[v]["file"]).exists()]
        for v in new:
            t0 = time.time()
            t, e, cuts, dur = index(v, L[v])
            done.add(v)
            print(f"  indexed {v}: {len(t)} frames, {len(cuts)} cuts, {dur:.0f} s in {time.time() - t0:.0f} s", flush=True)
        log = (LIB / "library.log").read_text(encoding="utf-8", errors="ignore") if (LIB / "library.log").exists() else ""
        if not new and ((LIB / ".done").exists() or "EXIT" in log):
            break
        if not new:
            time.sleep(5)


def main():
    if "--index" in sys.argv:
        return index_loop()
    low_priority()
    load_project()
    sheets_only = "--sheets-only" in sys.argv
    OUT.mkdir(exist_ok=True)
    def cached(m):
        f = (LIB / m["file"]).resolve()
        return (f.parent.parent / "emb" / (f.name + ".npz")).exists()
    IDX = {vid: index(vid, m) for vid, m in lib.items() if (LIB / m["file"]).exists() and ("--partial" not in sys.argv or cached(m))}
    BARS = {v: bars(v, lib[v], 1.0 / float(IDX[v][0][1] - IDX[v][0][0]) if len(IDX[v][0]) > 1 else 1.0) for v in IDX}
    print("moments with black bars:", {v: int(b.sum()) for v, b in BARS.items() if b.sum()})
    foot = [s for s in shots if s["dev"] == "foot" and s.get("src") in TAGS and (ONLY is None or s["id"] in ONLY)]
    opts = {}
    for s in foot:
        need = round(s["dur"] * float(os.environ.get("LIBCUT_SLOW", "1.0")) + float(os.environ.get("LIBCUT_PAD", "1.0")), 2)
        vids = [v for v, m in lib.items() if v in IDX and set(m["tags"]) & set(TAGS[s["src"]])]
        cand = []
        for v in vids:
            t, e, cuts, dur = IDX[v]
            if not len(t) or dur < need + 1:
                continue
            sc = fastscan.text_scores(e, f"a photo of {s['subj']}")
            bb = BARS[v]
            sd = float(sc.std() + 1e-6)
            lo, hi = lead_in.body_range(dur, need, bool(lib[v].get("intro_ok") or s.get("keep_intro")))
            lo, hi = max(lo, 0.3), min(hi, dur - need - 0.3)
            st = lo
            while st <= hi:
                sel = (t >= st) & (t <= st + need)
                if sel.any() and not bb[np.nonzero(sel)[0][np.nonzero(sel)[0] < len(bb)]].any():
                    # ranking only (coarse 8 fps cuts, the whole window counted); the exclusion is clean_window's
                    ncut = sum(1 for c in cuts if st - 0.15 <= c <= st + need + 0.15)
                    if not lib[v].get("official") and float(sc[sel].mean()) < float(os.environ.get("LIBCUT_MIN", "0")):
                        st += 0.5
                        continue
                    cand.append((float(sc[sel].mean()) - (0.25 if lib[v].get("official") else 0.6) * ncut * sd, v, round(st, 2)))
                st += 0.5
        cand.sort(key=lambda c: -c[0])
        opts[s["id"]] = (need, cand[:80])
    # global greedy: best (shot, window) first; a moment of a video serves one shot; up to 3 candidates per shot
    used = {v: [] for v in lib}
    for pk in AVOID.values():                                  # moments already picked in an earlier round
        for c in [pk.get("pick")] + pk.get("fallback", []):
            if c and c.get("library_video") in used:
                st = c["segment_from"] - (lib[c["library_video"]].get("offset") or 0)
                used[c["library_video"]].append((st, st + c["duration"]))
    picked = {s["id"]: [] for s in foot}
    pool = sorted(((sc, sid, v, st) for sid, (need, cs) in opts.items() for sc, v, st in cs), key=lambda r: -r[0])
    shot_of = {s["id"]: s for s in foot}
    montage, stats, leads = set(), {"cut": 0, "montage": 0, "moved": 0, "dirty_after_encode": 0, "lead_in": 0}, {}
    # a fast-cut source (a trailer, an ad) gives a montage verdict on many windows but still holds clean takes: a video
    # leaves a shot only after LIBCUT_MONTAGE_TRIES montage windows (default 8; 1 = the old rule, the first one)
    mtries, mcount = int(os.environ.get("LIBCUT_MONTAGE_TRIES", "8")), {}
    check = not sheets_only and os.environ.get("LIBCUT_NO_CLEAN") != "1"

    def cut_clip(src, dest, st, need):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{st:.3f}", "-i", str(src), "-t", f"{need:.3f}", "-an",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-threads", "4", str(dest)], capture_output=True)

    for rnd in range(3):
        for sc, sid, v, st in pool:
            need = opts[sid][0]
            if len(picked[sid]) != rnd or (sid, v) in montage:
                continue
            if any(st < b - 0.2 and st + need > a + 0.2 for a, b in used[v]):
                continue
            if rnd and any(p[1] == v and abs(p[2] - st) < 20 for p in picked[sid]):
                continue                                      # alternatives from somewhere else than the first pick
            if check:
                src = (LIB / lib[v]["file"]).resolve()
                dur = IDX[v][3]
                lo, hi = lead_in.body_range(dur, need, bool(lib[v].get("intro_ok") or shot_of[sid].get("keep_intro")))
                verdict, st2, info = clean_window.pick(src, st, need, max(0.3, lo), min(dur - 0.3, hi + need), pre=0.0)
                if verdict in ("cut", "montage"):
                    stats[verdict] += 1
                    if verdict == "montage":
                        mcount[(sid, v)] = mcount.get((sid, v), 0) + 1
                        if mcount[(sid, v)] >= mtries:
                            montage.add((sid, v))
                    continue
                if verdict == "moved":
                    stats["moved"] += 1
                    st = st2
                    if any(st < b - 0.2 and st + need > a + 0.2 for a, b in used[v]):
                        continue
                dest = OUT / sid / f"lib_{v.replace('@', '-')}_{int(round(st * 10))}.mp4"
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    cut_clip(src, dest, st, need)
                ok, why = clean_window.check_clip(dest)        # the re-encoded clip, never the raw verdict alone
                if not ok:
                    stats["dirty_after_encode"] += 1
                    dest.unlink(missing_ok=True)
                    continue
                r = lead_in.open_check(dest)
                if r["weak"]:
                    stats["lead_in"] += 1
                    leads[str(dest)] = r
            picked[sid].append((sc, v, st))
            used[v].append((st, st + need))
    print("clean windows:", ", ".join(f"{k} {n}" for k, n in stats.items()),
          f"(cut / montage = windows excluded; moved = taken just past a single cut; lead_in = flagged openings)")
    man = {}
    fx = FULL / "broll_free" / "manifest.json"
    EXTRA = json.loads(fx.read_text(encoding="utf-8")) if fx.exists() else {}
    for s in foot:
        sid = s["id"]
        need = opts[sid][0]
        cands = []
        for sc, v, st in picked[sid]:
            m = lib[v]
            src = (LIB / m["file"]).resolve()
            dest = OUT / sid / f"lib_{v.replace('@', '-')}_{int(round(st * 10))}.mp4"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() and not sheets_only:
                cut_clip(src, dest, st, need)
            off = m.get("offset", 0) or 0
            official = m.get("official")
            cands.append({"provider": "official_yt" if official else "youtube", "tier": "official" if official else "generic",
                          "kind": "video", "page": f"{m['page']}&t={int(st + off)}s" if "youtube" in m["page"] else m["page"],
                          "title": m.get("title"), "author": m.get("channel"),
                          "licence": ("standard YouTube licence of the rights holder's channel; editorial use (commentary): official material, short excerpt, credited"
                                      if official else "Creative Commons Attribution (YouTube Creative Commons filter; confirm on the page)"),
                          "use": "editorial" if official else "cc-by", "width": m.get("width") or 1920, "height": m.get("height") or 1080,
                          "segment_from": round(st + off, 2), "duration": round(need, 2), "moment_score": round(sc, 4),
                          "file": f"{sid}/{dest.name}", "library_video": v, "metrics": {"size": [m.get("width") or 1920, m.get("height") or 1080]},
                          "clean_window": "verified" if check else "not checked",
                          **({"lead_in": leads[str(dest)]} if str(dest) in leads else {})})
        for c in EXTRA.get(sid, {}).get("candidates", []):          # free archives (no YouTube) for this line
            if c.get("kind") == "video" and c.get("file"):
                cands.append(dict(c, file=f"../broll_free/{c['file']}", library_video=c.get("provider"), moment_score=0.0))
        man[sid] = {"line": s.get("line"), "candidates": cands, "rejected": [], "source": "library"}
    for v in man.values():                                   # the original video of every clip (the repeat rule's key)
        sources.tag(v.get("candidates"))
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    plan = {"shots": [{"id": s["id"], "line": s.get("line"), "subject": s.get("subj"), "dur": s["dur"], "role": "footage"} for s in foot]}
    (OUT / "plan_lib.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    n0 = sum(1 for v in man.values() if not v["candidates"])
    print(f"{len(man)} footage lines, {sum(len(v['candidates']) for v in man.values())} candidates, {n0} with none")
    if stats["montage"] > 3 * max(1, stats["cut"]) and os.environ.get("LIBCUT_SLOW") is None:
        print(f"  {stats['montage']} windows were montages (fast-cut sources): run again with LIBCUT_SLOW=0.8 LIBCUT_PAD=0.2 "
              f"(the shortest take hf_build can slow to 0.8x), split long lines, or give them another source")
    review_sheets(man, foot)


def review_sheets(man, foot):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("arial.ttf", 20)
    small = ImageFont.truetype("arial.ttf", 16)
    W, H, ROWS = 400, 225, 6
    d = OUT / "_vision"
    d.mkdir(exist_ok=True)
    rows = [s for s in foot]
    for k in range(0, len(rows), ROWS):
        sh = Image.new("RGB", (360 + 4 * (W + 8), ROWS * (H + 10)), "white")
        dr = ImageDraw.Draw(sh)
        for r, s in enumerate(rows[k:k + ROWS]):
            y = r * (H + 10)
            txt = f"{s['id']} [{s['src']}]\n{s['subj'][:44]}\n{s['subj'][44:88]}\n\"{(s.get('line') or '')[:40]}\"\n{(s.get('line') or '')[40:80]}"
            dr.multiline_text((8, y + 10), txt, fill="black", font=small, spacing=6)
            for j, c in enumerate(man[s["id"]]["candidates"][:4]):
                f = OUT / c["file"]
                q = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{(c.get('duration') or 4) / 2:.2f}", "-i", str(f), "-frames:v", "1",
                                    "-vf", f"scale={W}:{H}", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True)
                try:
                    im = Image.open(io.BytesIO(q.stdout)).convert("RGB")
                except Exception:
                    im = Image.new("RGB", (W, H), "grey")
                x = 360 + j * (W + 8)
                sh.paste(im, (x, y))
                dr.rectangle([x, y, x + 34, y + 28], fill="black")
                dr.text((x + 9, y + 3), "ABCD"[j], fill="white", font=font)
                dr.rectangle([x + 36, y, x + 190, y + 24], fill="black")
                dr.text((x + 40, y + 4), f"{str(c['library_video'])[:11]} {c['moment_score']:.2f}", fill="yellow", font=small)
                if c.get("lead_in"):                            # a flat first 0.6 s: judge the FIRST frame too
                    dr.rectangle([x + W - 60, y, x + W, y + 24], fill="red")
                    dr.text((x + W - 54, y + 4), "IN?", fill="white", font=small)
        sh.save(d / f"lib_sheet_{k // ROWS:02d}.jpg", quality=82)
    print(f"review sheets -> {d}")


if __name__ == "__main__":
    main()
