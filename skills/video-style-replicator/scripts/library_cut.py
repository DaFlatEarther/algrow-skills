"""Cut every footage shot from the downloaded library, locally (no YouTube request).

  1. index: each library video decoded once at 1 fps, every frame embedded with SigLIP + its hard cuts (fastscan.grid), cached
  2. match: every shot's description against the frames of the videos its source allows (official game footage
     for game lines, Creative Commons stock for generic lines); global greedy so one moment serves one shot
  3. cut: up to 3 candidates per shot -> broll_lib/<shot>/lib_<video>_<t>.mp4 + broll_lib/manifest.json
     (the manifest format rank_pick.py reads), and review sheets (6 lines per sheet, 3 lettered candidates each)

usage (from the project folder, or LIBCUT_ROOT=<folder>):
  python library_cut.py --index            index the library while library.py downloads (stops when its log says EXIT)
  python library_cut.py [--sheets-only] [--partial]
The shot list is LIBCUT_SHOTS (default build/shots.json: {"shots": [{"id", "dev": "foot", "src": "T", "subj", "dur",
"line"}]}); source tags -> library tags in LIBCUT_TAGS (a JSON file, default below). A later round:
LIBCUT_OUT=broll_lib2 LIBCUT_ONLY=<json list of ids> LIBCUT_AVOID=broll_lib/picks.json LIBCUT_MIN=0.003 (min stock score).
library/exclude.json: video ids never used (duplicates, watermarks). broll_free/manifest.json (broll_search.py with the
free archives) is merged in as extra candidates. Then lib_verdicts.py turns the eye check into picks.json.

Clean takes only (gate rows 2 and 14):
  - windows come from the video's BODY: past min(25 s, 15 %) and before the last max(15 s, 10 %) (3 s / 2 s under 90 s),
    unless the intro is wanted: "intro_ok": true on the library entry, or "keep_intro": true on the shot;
  - every picked window is scanned at the full frame rate (clean_window.py: hard cuts, dissolves, the source's black
    frames, slow dissolves) and EXCLUDED when any falls within 0.05 s of the clip; one cut moves the window just past it,
    2+ cuts mark the video a montage for that shot (its other windows are skipped); the cut clip is checked again after
    the re-encode and thrown away when dirty;
  - the first 0.6 s of every cut clip is checked for a flat opening (lead_in.py: an empty frame, a fade, a title still
    building; dark / still are reported with it): marked "IN?" on the
    review sheet and "lead_in" in the manifest, for the reviewer.
LIBCUT_NO_CLEAN=1 skips the full-frame-rate scan (never for a delivery).
"""
import io, json, subprocess, sys
from pathlib import Path
import numpy as np

import os
HERE = Path(__file__).resolve().parent
FULL = Path(os.environ.get("LIBCUT_ROOT", ".")).resolve()
sys.path.insert(0, str(HERE))
import fastscan  # noqa: E402
import clean_window  # noqa: E402
import lead_in  # noqa: E402

LIB = FULL / "library"
import os
OUT = FULL / os.environ.get("LIBCUT_OUT", "broll_lib")
ONLY = set(json.loads(Path(os.environ["LIBCUT_ONLY"]).read_text(encoding="utf-8"))) if os.environ.get("LIBCUT_ONLY") else None
AVOID = json.loads(Path(os.environ["LIBCUT_AVOID"]).read_text(encoding="utf-8")) if os.environ.get("LIBCUT_AVOID") else {}
lib = json.loads((LIB / "library.json").read_text(encoding="utf-8"))
# same video twice (the X post's video is the YouTube reveal trailer): keep one copy, or one moment shows up twice
for _v in json.loads((LIB / "exclude.json").read_text(encoding="utf-8")) if (LIB / "exclude.json").exists() else []:
    lib.pop(_v, None)
shots = json.loads(Path(os.environ.get("LIBCUT_SHOTS", FULL / "build" / "shots.json")).read_text(encoding="utf-8"))["shots"]
TAGS = {"T": ["mce", "wwdc"], "WWDC": ["wwdc"], "MC": ["mc", "mce"], "POGO": ["pogo"], "HPWU": ["hpwu"], "DUN": ["dun"],
        "HOLO": ["holo"], "S": ["stock"], "P": ["stock"]}
if os.environ.get("LIBCUT_TAGS"):
    TAGS = json.loads(Path(os.environ["LIBCUT_TAGS"]).read_text(encoding="utf-8"))


fastscan.FPS = 1.0                    # 1 frame a second is enough to match a description; hard cuts are found at 8 fps


def index(vid, meta):
    """frames at 1 fps embedded once + hard cuts, cached in library/emb (fastscan.grid)"""
    f = (LIB / meta["file"]).resolve()
    fastscan.FPS = 1.0 if meta.get("official") else 0.5     # stock: long slow takes, one frame every 2 s is enough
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
    fr = a[: n * W * H].reshape(n, H, W).astype(np.float32)
    side = np.maximum(fr[:, :, :6].mean(axis=(1, 2)), fr[:, :, -6:].mean(axis=(1, 2)))
    tb = np.maximum(fr[:, :3, :].mean(axis=(1, 2)), fr[:, -3:, :].mean(axis=(1, 2)))
    mid = fr[:, :, 16:48].mean(axis=(1, 2))
    out = ((side < 14) & (mid > 30)) | ((tb < 10) & (mid > 30) & (fr[:, :3, :].std(axis=(1, 2)) < 3))
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, out)
    return out


def index_loop():
    """index each library video as soon as it lands (runs while the downloads wait for the request budget)"""
    import time
    done = set()
    while True:
        L = json.loads((LIB / "library.json").read_text(encoding="utf-8")) if (LIB / "library.json").exists() else {}
        new = [v for v in L if v not in done and (LIB / L[v]["file"]).exists()]
        for v in new:
            t0 = time.time()
            t, e, cuts, dur = index(v, L[v])
            done.add(v)
            print(f"  indexed {v}: {len(t)} frames, {len(cuts)} cuts, {dur:.0f} s in {time.time() - t0:.0f} s", flush=True)
        log = (LIB / "library.log").read_text(encoding="utf-8", errors="ignore") if (LIB / "library.log").exists() else ""
        if not new and ("EXIT" in log):
            break
        time.sleep(20)


def main():
    if "--index" in sys.argv:
        return index_loop()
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
        need = round(s["dur"] + 1.0, 2)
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
                        montage.add((sid, v))
                    continue
                if verdict == "moved":
                    stats["moved"] += 1
                    st = st2
                    if any(st < b - 0.2 and st + need > a + 0.2 for a, b in used[v]):
                        continue
                dest = OUT / sid / f"lib_{v}_{int(round(st * 10))}.mp4"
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
            dest = OUT / sid / f"lib_{v}_{int(round(st * 10))}.mp4"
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
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
    plan = {"shots": [{"id": s["id"], "line": s.get("line"), "subject": s.get("subj"), "dur": s["dur"], "role": "footage"} for s in foot]}
    (OUT / "plan_lib.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    n0 = sum(1 for v in man.values() if not v["candidates"])
    print(f"{len(man)} footage lines, {sum(len(v['candidates']) for v in man.values())} candidates, {n0} with none")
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
