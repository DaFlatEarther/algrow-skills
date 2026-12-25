#!/usr/bin/env python3
"""The study and finish steps of a style rebuild: look at the reference, cut clean preview clips, check the pack.

    python analyze.py sheets REF --out DIR [--every 5]          time contact sheets (6 x 9, labelled) + cuts.txt (rhythm)
    python analyze.py seq    REF name:start:dur [...] --out DIR  4 fps strips of moments (how a device enters, holds, exits)
    python analyze.py zoom   REF t [t ...] --out DIR             full-size frames (fonts, colours, sizes, positions)
    python analyze.py clips  REF name:start:dur [...] --out DIR  clean 1920x1080 clips, no sound, for a LOCAL preview only
    python analyze.py reel   RENDER.mp4 --out sheet.jpg          one frame a second of a rendered reel, 8 x 8 a page (look at it)
    python analyze.py pair   REF OURS --out compare.jpg [--pairs 6] [--at-times]   our frames next to the closest reference frames
    python analyze.py done   STYLE_DIR --reap REAP_DIR [--preview RENDER.mp4 | --snapshots DIR]   is the pack finished and clean?

REF is a video file, or a window of a reap as "REAP_DIR vN_wK" (style/channel_style.json names the windows: v1_w1 is
the opening window of the best video). Times are seconds inside REF.

sheets  one frame every --every s (ffmpeg's fps filter keeps the frame nearest each slot), each tile labelled with its
        time; cuts.txt: scene detections (> 0.32 on a 320 px copy), the median shot, shots under 2 s and over 8 s.
seq     4 frames a second, 6 per row, labelled: count the frames of an entrance, see the easing (big jumps early =
        ease-out), the hold and the exit. For exact curves use analyze.py motion, for text analyze.py text.
clips   footage stretches to put UNDER the rebuilt templates in a local demo reel. They must be clean: no text, no
        graphic, no logo. Each clip is checked on 5 frames (rapidocr when installed, else text-like edges) and gets a
        WARNING when text shows. A clip with a cut inside also gets a warning. They are analysis copies: the folder gets a
        LOCAL_PREVIEW_ONLY.txt, and `done` fails when a pack file points at one. For a real video, use licensed b-roll.
pair    the side-by-side check of a whole sample: --pairs frames spread over OURS (first and last 4 % skipped), each next
        to the reference frame that looks most like it (8x5 colour signature), reference frames kept apart.
        OURS (and REF) can also be a FOLDER of stills (png / jpg snapshots, e.g. HyperFrames snapshot output) when the
        render happens later on a render host: each still's time is read from its file name (the last number:
        "s04_12.5.png", "t=12.5s.jpg", "0012.50.png") or from times.json ({"file": seconds}) in the folder. With
        --at-times a still is paired with the reference frame at ITS time (a sample cut on the reference's timing),
        otherwise with the reference frame that looks most like it.
done    the last gate before a style is called finished:
          - every pack/compositions/*.html was rewritten (the analyze.py pack placeholder is gone);
          - STYLE.md and style.json have no TODO left;
          - no pack file names the reference channel (its name, @handle, uploader) or points at reference media
            (windows/, a clips folder, a reap folder, a .mp4 / .webm / .mov inside the pack that is not licensed b-roll);
          - GSAP exits to opacity 0 have a hard kill (tl.set opacity 0 right after): a renderer that seeks out of order
            can otherwise land on a half-faded element;
          - a rendered preview of the demo reel exists (--preview, or pack/renders/*.mp4) and its reel sheet was made;
            OR, with --snapshots DIR (when rendering is left to the user's render host), a set of snapshot stills of
            the reel: at least one per device template, and their sheet (analyze.py pair / analyze.py pack sheet).
Needs ffmpeg, numpy, opencv-python.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
VIDEO_EXT = (".mp4", ".mov", ".webm", ".mkv", ".m4v")


def ref_path(ref):
    """a file, or 'REAP_DIR vN_wK'"""
    parts = ref if isinstance(ref, list) else [ref]
    if len(parts) == 2 and re.fullmatch(r"v\d+_w\d+", parts[1]):
        reap = Path(parts[0])
        cs = json.loads((reap / "style" / "channel_style.json").read_text(encoding="utf-8"))
        rel = (cs.get("windows") or {}).get(parts[1])
        if not rel:
            sys.exit(f"no window {parts[1]} in {reap}/style/channel_style.json ({', '.join(cs.get('windows') or {})})")
        return reap / rel
    p = Path(parts[0])
    if not p.exists():
        sys.exit(f"no such video: {p}")
    return p


def duration(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                                capture_output=True, text=True).stdout.strip() or 0)


def grab(f, fps, start=None, dur=None, width=320):
    """frames (BGR) of a stretch at fps"""
    cmd = ["ffmpeg", "-nostdin", "-v", "error"] + (["-ss", f"{start:.3f}"] if start is not None else []) + (["-t", f"{dur:.3f}"] if dur else [])
    cmd += ["-i", str(f), "-an", "-vf", f"fps={fps},scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    out, i = [], 0
    sig = b"\x89PNG\r\n\x1a\n"
    starts = [m.start() for m in re.finditer(re.escape(sig), raw)]
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(raw)
        im = cv2.imdecode(np.frombuffer(raw[s:e], np.uint8), cv2.IMREAD_COLOR)
        if im is not None:
            out.append(im)
    return out


def label(im, txt):
    cv2.rectangle(im, (0, 0), (im.shape[1], 18), (0, 0, 0), -1)
    cv2.putText(im, txt, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return im


def tile(ims, cols):
    if not ims:
        return None
    h = max(i.shape[0] for i in ims)
    ims = [cv2.copyMakeBorder(i, 0, h - i.shape[0], 0, 0, cv2.BORDER_CONSTANT) for i in ims]
    while len(ims) % cols:
        ims.append(np.zeros_like(ims[0]))
    return np.vstack([np.hstack(ims[r * cols:(r + 1) * cols]) for r in range(len(ims) // cols)])


def mmss(s):
    return f"{int(s // 60)}:{s % 60:04.1f}"


# ---------------------------------------------------------------- study
def sheets(a):
    f = ref_path(a.ref)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fr = grab(f, 1 / a.every)
    per = 54
    for s in range(0, len(fr), per):
        ims = [label(cv2.resize(im, (320, int(im.shape[0] * 320 / im.shape[1]))), f"{mmss((s + i) * a.every)}") for i, im in enumerate(fr[s:s + per])]
        cv2.imwrite(str(out / f"sheet_{s // per + 1:02d}.jpg"), tile(ims, 6), [cv2.IMWRITE_JPEG_QUALITY, 84])
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(f), "-vf", "scale=320:-2,select='gt(scene,0.32)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    ts = [float(x.split("pts_time:")[1].split()[0]) for x in p.stderr.splitlines() if "pts_time:" in x]
    d = duration(f)
    gaps = sorted(b - a_ for a_, b in zip([0] + ts, ts + [d]) if b > a_)
    med = gaps[len(gaps) // 2] if gaps else 0
    txt = (f"duration {d:.0f}s, {len(ts)} scene detections, median shot {med:.1f}s, shots<2s {sum(g < 2 for g in gaps)}, "
           f"shots>8s {sum(g > 8 for g in gaps)} (detections < 0.5 s apart are often one animated event, not cuts: see "
           "channel_style.py)\n" + " ".join(f"{t:.1f}" for t in ts))
    (out / "cuts.txt").write_text(txt, encoding="utf-8")
    print(f"{(len(fr) + per - 1) // per} sheet(s) in {out}, one frame every {a.every} s\n{txt.splitlines()[0]}")


def seq(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    specs = [x for x in a.items if x.count(":") == 2]
    ref = [x for x in a.items if x.count(":") != 2]
    f = ref_path(ref)
    for spec in specs:
        name, s, d = spec.split(":")
        s, d = float(s), float(d)
        fr = grab(f, 4, s, d)
        ims = [label(im, f"{mmss(s + i / 4)}  f{i}") for i, im in enumerate(fr)]
        p = out / f"{name}.jpg"
        cv2.imwrite(str(p), tile(ims, 6), [cv2.IMWRITE_JPEG_QUALITY, 86])
        print(p)


def zoom(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ts = [x for x in a.items if re.fullmatch(r"[\d.]+", x)]
    f = ref_path([x for x in a.items if x not in ts])
    for t in ts:
        p = out / f"f_{f.stem}_{t}.jpg"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", t, "-i", str(f), "-frames:v", "1", "-q:v", "2", str(p)], check=True)
        print(p)


# ---------------------------------------------------------------- clean clips
def text_on(frames):
    """[(frame index, what)] of frames that show text (rapidocr when installed, else text-like edges)"""
    hits = []
    try:
        from ocr_compat import RapidOCR
        ocr = RapidOCR()
        for i, im in enumerate(frames):
            res, _ = ocr(im, use_cls=False)
            words = [t for _, t, c in res or [] if float(c) >= 0.6 and len(t.strip()) >= 2]
            if words:
                hits.append((i, "text: " + " / ".join(words[:4])))
        return hits
    except ImportError:
        import channel_style
        for i, im in enumerate(frames):
            b = channel_style.static_text_boxes(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
            if b:
                hits.append((i, f"{len(b)} text-like line(s)"))
        return hits


def clips(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "LOCAL_PREVIEW_ONLY.txt").write_text(
        "These clips are cut from a REFERENCE video, for a local demo reel only. Never render them into a video you "
        "deliver or publish, never ship them with a style pack. Use licensed b-roll for real videos.\n", encoding="utf-8")
    specs = [x for x in a.items if x.count(":") == 2]
    f = ref_path([x for x in a.items if x.count(":") != 2])
    for spec in specs:
        name, s, d = spec.split(":")
        p = out / f"{name}.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", s, "-t", d, "-i", str(f), "-an", "-vf",
                        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080", "-c:v", "libx264", "-crf", "18",
                        "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(p)], check=True)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{float(d) / 2:.2f}", "-i", str(p), "-frames:v", "1", "-q:v", "3",
                        str(p.with_suffix(".jpg"))], check=True)
        fr = grab(p, 5 / max(0.5, float(d)), width=960)[:5]
        warn = [f"{w} at {i * float(d) / 5:.1f}s" for i, w in text_on(fr)]
        g = [cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (64, 36)).astype(float) for im in grab(p, 10, width=160)]
        jumps = [i / 10 for i in range(1, len(g)) if np.abs(g[i] - g[i - 1]).mean() > max(18, 6 * np.median([np.abs(g[k] - g[k - 1]).mean() for k in range(1, len(g))] or [3]))]
        if jumps:
            warn.append(f"a cut inside at {', '.join(f'{t:.1f}s' for t in jumps[:3])}")
        print(p, ("  WARNING: " + "; ".join(warn) + " -> pick another moment") if warn else "  clean")


# ---------------------------------------------------------------- after a render
def reel(a):
    f = Path(a.render)
    fr = grab(f, 1, width=320)
    ims = [label(im, f"{i}s") for i, im in enumerate(fr)]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for k in range(0, len(ims), 64):                     # a reel over a minute goes on in <name>_2.jpg
        p = out if not k else out.with_name(f"{out.stem}_{k // 64 + 1}{out.suffix}")
        cv2.imwrite(str(p), tile(ims[k:k + 64], 8), [cv2.IMWRITE_JPEG_QUALITY, 84])
        print(f"{p} ({len(ims[k:k + 64])} frames) - LOOK at it")


IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def stills(folder):
    """[(time or None, name, BGR 640 px)] of the images in a folder; time from times.json or the file name's last number"""
    folder = Path(folder)
    tj = {}
    if (folder / "times.json").exists():
        tj = json.loads((folder / "times.json").read_text(encoding="utf-8"))
    out = []
    for f in sorted(p for p in folder.iterdir() if p.suffix.lower() in IMG_EXT):
        im = cv2.imread(str(f))
        if im is None:
            continue
        t = tj.get(f.name, tj.get(f.stem))
        if t is None:
            nums = re.findall(r"\d+(?:\.\d+)?", f.stem)
            t = float(nums[-1]) if nums else None
        out.append((None if t is None else float(t), f.name, cv2.resize(im, (640, int(im.shape[0] * 640 / im.shape[1])))))
    return out


def pair(a):
    ours = Path(a.ours)
    sig = lambda im: cv2.resize(im, (8, 5), interpolation=cv2.INTER_LINEAR).astype(float)
    if Path(a.ref).is_dir():
        rst = stills(a.ref)
        rf, rtimes = [im for _, _, im in rst], [t if t is not None else i for i, (t, _, _) in enumerate(rst)]
        ref = None
    else:
        ref = ref_path(a.ref)
        rd = duration(ref)
        step = min(1.0, 400 / max(1, rd))
        rf = grab(ref, step, width=640)
        rtimes = [j / step for j in range(len(rf))]
    if ours.is_dir():
        st = stills(ours)
        if len(st) > a.pairs and not a.all_stills:
            st = [st[int(round(i))] for i in np.linspace(0, len(st) - 1, a.pairs)]
        of = [(im, f"OURS {nm}" + (f" @{t:.1f}s" if t is not None else ""), t) for t, nm, im in st]
    else:
        od = duration(ours)
        of = []
        for k in range(a.pairs):
            t = od * (0.04 + 0.92 * (k + 0.5) / a.pairs)
            of += [(im, f"OURS {t:.1f}s", t) for im in grab(ours, 25, t, 0.2, width=640)[:1]]
    rs = [sig(im) for im in rf]
    used, rows = [], []
    if not of:
        sys.exit(f"no frames read from {ours}")
    if not rf:
        sys.exit(f"no frames read from {a.ref}")
    for im, lab_, t in of:
        if a.at_times and t is not None:
            if ref is not None:
                got = grab(ref, 25, t, 0.2, width=640)[:1]
                rim, rlab = (got[0], f"REFERENCE {t:.1f}s") if got else (rf[-1], "REFERENCE (end)")
            else:
                j = int(np.argmin([abs(x - t) for x in rtimes]))
                rim, rlab = rf[j], f"REFERENCE {rtimes[j]:.1f}s"
        else:
            s = sig(im)
            order = np.argsort([np.abs(s - r).mean() for r in rs])
            j = next((int(j) for j in order if all(abs(int(j) - u) > 4 for u in used)), int(order[0]))
            used.append(j)
            rim, rlab = rf[j], f"REFERENCE {rtimes[j]:.0f}s"
        L = label(rim.copy(), rlab)
        R = label(cv2.resize(im, (L.shape[1], L.shape[0])), lab_)
        rows.append(np.hstack([L, np.zeros((L.shape[0], 8, 3), np.uint8), R]))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 86])
    print(f"{out}: {len(rows)} pairs - LOOK at it (layout, grade, type, density), fix the biggest difference, 2 rounds max")


def names_of(reap):
    """the reference channel's names: they must never be in a pack (channel, uploader, @handle)"""
    out = set()
    pj = json.loads((reap / "picks.json").read_text(encoding="utf-8")) if (reap / "picks.json").exists() else {}
    out.add(str(pj.get("channel") or ""))
    m = re.search(r"/@([\w.-]{3,})", str(pj.get("url") or ""))
    if m:
        out.add(m.group(1))
    for f in (reap / "meta").glob("*.json") if (reap / "meta").exists() else []:
        j = json.loads(f.read_text(encoding="utf-8"))
        out |= {str(j.get(k) or "").lstrip("@") for k in ("uploader", "channel", "uploader_id")}
    return {x for x in out if len(x) >= 3 and not x.startswith("UC")}


def done(a):
    sd = Path(a.style_dir)
    pack = sd / "pack"
    probs, notes = [], []
    if not (pack / "index.html").exists():
        probs.append(f"{pack / 'index.html'} missing (style_pack.py init)")
    for f in sorted((pack / "compositions").glob("*.html")):
        t = f.read_text(encoding="utf-8")
        if "rebuild THAT look here" in t or ">Main text<" in t:
            probs.append(f"{f.name} is still the style_pack placeholder: rebuild it from ref/{f.stem.split('_')[0].upper()}.jpg")
    for f in (sd / "STYLE.md", sd / "style.json"):
        if f.exists() and "TODO" in f.read_text(encoding="utf-8"):
            probs.append(f"{f.name} still has TODO lines")
    names = names_of(Path(a.reap)) if a.reap else set()
    # .hyperframes/ is the CLI's local cache, not part of the pack; local file paths (C:\\...\\<job folder>\\...) in
    # receipts are where the files sat on this machine, not words in the pack, so they are masked before the name test
    texts = [f for f in pack.rglob("*") if f.is_file() and f.suffix.lower() in (".html", ".css", ".js", ".json", ".md", ".txt")
             and ".hyperframes" not in f.relative_to(pack).parts]
    for f in texts + [x for x in (sd / "STYLE.md", sd / "style.json") if x.exists()]:
        t = f.read_text(encoding="utf-8", errors="replace")
        t = re.sub(r"data:[\w/+.;=-]*,[A-Za-z0-9+/=%]+", "data:", t)      # a font or picture written into the page: letters by chance, not words
        low = re.sub(r"(?:[a-z]:|\\\\[^\\/\s]+)(?:\\\\|\\|/)[^\"'\s,<>|]*|(?<![\w.])/(?:home|root|users|mnt|tmp|workspace)/[^\"'\s,<>|]*",
                     " ", t.lower())
        bad = [n for n in names if re.search(r"(?<![a-z0-9])" + re.escape(n.lower()) + r"(?![a-z0-9])", low)]
        if bad:
            probs.append(f"{f.relative_to(sd)} names the reference channel ({', '.join(sorted(bad))}): use your own words")
        if f.suffix in (".html", ".css", ".js", ".json"):
            for m in re.finditer(r"""(?:src|href|url)\s*[=(:]\s*["']?([^"')\s>]+)""", t):
                u = m.group(1).replace("\\", "/")
                if u.startswith("data:"):
                    continue
                if re.search(r"(^|/)(windows|preview_clips|clips|reap|analysis)/", u) or (a.reap and Path(a.reap).name in u):
                    probs.append(f"{f.relative_to(sd)} points at reference media: {u}")
            for m in re.finditer(r"tl\.to\(\s*(['\"][^'\"]+['\"])\s*,\s*\{[^}]*opacity\s*:\s*0\b[^}]*\}", t):
                sel = m.group(1)
                if not re.search(r"tl\.set\(\s*" + re.escape(sel) + r"\s*,\s*\{[^}]*opacity\s*:\s*0", t):
                    notes.append(f"{f.relative_to(sd)}: exit of {sel} to opacity 0 has no hard kill (add tl.set({sel},{{opacity:0}}, end))")
    for f in pack.rglob("*"):
        if f.suffix.lower() in VIDEO_EXT and "renders" not in f.parts:
            notes.append(f"{f.relative_to(sd)}: a video inside the pack - only licensed b-roll may ship (never a reference clip)")
        if f.name == "LOCAL_PREVIEW_ONLY.txt":
            probs.append(f"{f.parent.relative_to(sd)} holds reference preview clips: they must stay out of the pack")
    prev = Path(a.preview) if a.preview else next(iter(sorted((pack / "renders").glob("*.mp4"))), None) if (pack / "renders").exists() else None
    if a.snapshots:
        snap = Path(a.snapshots)
        imgs = [p for p in snap.iterdir() if p.suffix.lower() in IMG_EXT] if snap.is_dir() else []
        ncomp = len(list((pack / "compositions").glob("*.html")))
        if len(imgs) < max(1, ncomp):
            probs.append(f"--snapshots {snap}: {len(imgs)} still(s) for {ncomp} device template(s) - take at least one snapshot per device")
        elif not any(sd.rglob("*compare*.jpg")) and not ((sd / "compare").exists() and any((sd / "compare").glob("*.jpg"))):
            notes.append(f"make and LOOK at the side-by-side sheet: python analyze.py pair REF {snap} --out {sd / 'compare_snapshots.jpg'}")
        notes.append("preview evidence = snapshot stills; render the reel on the render host before delivery")
    elif not prev or not prev.exists():
        probs.append("no rendered preview of the demo reel (render pack/index.html, then reap_tools.py reel RENDER --out ...; "
                     "or, when rendering happens later on the render host, pass --snapshots DIR with one still per device)")
    elif not any(sd.rglob("*reel*.jpg")):
        notes.append(f"make and LOOK at the reel sheet: python analyze.py reel {prev} --out {sd / 'reel_sheet.jpg'}")
    for n in notes:
        print("NOTE:", n)
    if probs:
        print("NOT READY:\n- " + "\n- ".join(probs))
        sys.exit(1)
    print("OK: the pack is rewritten, names no channel, uses no reference media, and has " +
          ("snapshot stills as its preview (render it on the render host)" if a.snapshots else "a rendered preview"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheets")
    s.add_argument("ref", nargs="+")
    s.add_argument("--out", required=True)
    s.add_argument("--every", type=float, default=5)
    for nm in ("seq", "zoom", "clips"):
        s = sub.add_parser(nm)
        s.add_argument("items", nargs="+", help="REF (a file, or REAP_DIR vN_wK) then name:start:dur or times")
        s.add_argument("--out", required=True)
    s = sub.add_parser("reel")
    s.add_argument("render")
    s.add_argument("--out", required=True)
    s = sub.add_parser("pair")
    s.add_argument("ref")
    s.add_argument("ours")
    s.add_argument("--out", required=True)
    s.add_argument("--pairs", type=int, default=6)
    s.add_argument("--at-times", action="store_true", help="pair each of our frames with the reference frame at the same time")
    s.add_argument("--all-stills", action="store_true", help="OURS is a folder: use every still, not --pairs of them")
    s = sub.add_parser("done")
    s.add_argument("style_dir")
    s.add_argument("--reap")
    s.add_argument("--preview")
    s.add_argument("--snapshots", help="a folder of snapshot stills of the reel, accepted as the preview when the render happens later")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "sheets":
        a.ref = a.ref if len(a.ref) > 1 else a.ref[0]
    {"sheets": sheets, "seq": seq, "zoom": zoom, "clips": clips, "reel": reel, "pair": pair, "done": done}[a.cmd](a)


if __name__ == "__main__":
    main()
