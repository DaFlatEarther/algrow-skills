#!/usr/bin/env python3
"""
Short device-test clip from a HyperFrames project, without a full render and without editing the project.

    python compare.py device PROJECT_DIR --start 8.6 --dur 1.6 --out DIR [--fps 30]
                          [--ref REF.mp4 --ref-at 27.83] [--batch 150] [--software-gl] [--timeout 30000] [--force]
    python compare.py device PROJECT_DIR --scene compositions/s05.html [--start 0] [--dur S] --out DIR
    python compare.py device PROJECT_DIR/compositions/s05.html --out DIR          (same: a scene path as the argument)

One scene alone: rendering a scene file directly waits for a "main" timeline and renders badly, so the tool
writes a tiny root index.html into its temporary copy that plays only that scene (size from the scene, duration
from its clip in index.html or its own tl.set({}, {}, END)) and registers window.__timelines["main"]. Times
are then scene-local; --dur defaults to the whole scene.

HyperFrames 0.8.162 has no time-range render: `render` always renders the whole timeline. This tool asks
`npx hyperframes@0.8.162 snapshot --at t1,t2,... --no-end --keep` for every frame time start + i/fps (one
browser session per batch, all frames in one batch by default), then encodes the PNGs with ffmpeg.

Writes:
  DIR/frames/f_00000.png ...   one PNG per frame (frame i = project time start + i/fps), deleted at the end
                               unless --keep-frames
  DIR/clip.mp4                 H.264, crf 14, at --fps
  DIR/clip.json                project, times, fps, size, seconds per frame, the compare.py diff command to run
  with --ref: DIR/ref.mp4      the reference from --ref-at for the same duration, at the clip's fps and size
              DIR/side_by_side.mp4 (ref | build, half size) and DIR/pairs.jpg (4 moments, ref on top)

The quick way, taken by itself for one scene (--scene): the scene is shown from its own folder in the browser that look.py keeps
open: no copy of the project, no snapshot run, the same pictures, a fraction of the time. A scene that needs HyperFrames' own
runtime (Lottie, a scene inside a scene, a font that is not in the project) and a range of the whole project take the old way
below, and so does everything with --full-path. clip.json holds the sha1 of the scene file as it was filmed.

Light on purpose: device clips only (refuses more than 10 s or 300 frames unless --force; finals and full
previews render on a cloud GPU). Runs itself at below-normal priority on 4 cores (the browser and ffmpeg inherit it).
The snapshot CLI writes state files into the project's .hyperframes/, so the tool works on a temporary copy
(renders/, .hyperframes/, node_modules/, .git/ and top-level videos that index.html does not use are left out)
and deletes it afterwards (--keep-copy to inspect it).

Score the clip against the reference moment with compare.py diff (the command is printed and saved in clip.json):
    python compare.py diff REF.mp4 --ref-from 27.83 --ref-to 29.43 DIR/clip.mp4 --build-from 0 --box x,y,w,h --out D
Needs Node (npx), ffmpeg on PATH, numpy, opencv-python; psutil optional (priority).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import priority

HF = "hyperframes@0.8.162"
MAX_S, MAX_FRAMES = 10.0, 300
SKIP_DIRS = {"renders", ".hyperframes", "node_modules", ".git", "__pycache__"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}


def lower_priority(cores=None):
    try:
        import priority
        priority.apply()                  # the shared level: below normal, efficiency-mode throttling off
    except ImportError:
        pass
    try:
        import psutil
        p = psutil.Process()
        try:
            if cores and (psutil.cpu_count() or cores) > cores:
                p.cpu_affinity(list(range(cores)))
        except Exception:
            pass
    except Exception:
        pass


def npx():
    exe = (shutil.which("npx.cmd") or shutil.which("npx")) if os.name == "nt" else shutil.which("npx")
    if not exe:
        sys.exit("npx not found: install Node.js")
    return exe


def root_info(project, required=True):
    """data-duration / data-width / data-height of the root composition in index.html (None when absent)."""
    idx = project / "index.html"
    if not idx.exists():
        if not required:
            return {}, ""
        sys.exit(f"{idx} not found: give the HyperFrames project folder (or a scene with --scene)")
    html = idx.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"<[^>]*data-composition-id=\"main\"[^>]*>", html) or re.search(r"<[^>]*data-composition-id=[^>]*>", html)
    info = {}
    if m:
        for k in ("duration", "width", "height", "fps"):
            v = re.search(rf"data-{k}=\"([0-9.]+)\"", m.group(0))
            info[k] = float(v.group(1)) if v else None
    return info, html


def find_root(start):
    """The project folder above a scene file: the first parent with hyperframes.json or index.html."""
    for d in [start] + list(start.parents):
        if (d / "hyperframes.json").exists() or (d / "index.html").exists():
            return d
    return start


def scene_info(scene, project, root_html):
    """Composition id, size and duration of one scene file (a sub-composition <template>)."""
    txt = scene.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"data-composition-id=\"([^\"]+)\"", txt)
    if not m:
        sys.exit(f"{scene}: no data-composition-id found; is it a HyperFrames scene?")
    cid = m.group(1)
    tag = re.search(r"<[^>]*data-composition-id=\"%s\"[^>]*>" % re.escape(cid), txt).group(0)
    get = lambda k, s: (lambda v: float(v.group(1)) if v else None)(re.search(rf"data-{k}=\"([0-9.]+)\"", s))
    rel = scene.relative_to(project).as_posix()
    w, h, dur, src = get("width", tag), get("height", tag), get("duration", tag), None
    if root_html:                                  # the clip that places this scene in the project
        for el in re.finditer(r"<[^>]*data-composition-src=\"([^\"]+)\"[^>]*>", root_html):
            if el.group(1).lstrip("./") == rel:
                dur = dur or get("duration", el.group(0))
                w, h = w or get("width", el.group(0)), h or get("height", el.group(0))
                src = "index.html clip"
                break
    if dur is None:                                # the scene's own timeline end: tl.set({}, {}, 3.084)
        ends = re.findall(r"\.set\(\s*\{\s*\}\s*,\s*\{\s*\}\s*,\s*([0-9.]+)\s*\)", txt)
        if ends:
            dur, src = max(float(e) for e in ends), "scene timeline end"
    return {"id": cid, "rel": rel, "width": int(w or 1920), "height": int(h or 1080), "duration": dur,
            "duration_from": src}


def wrap_scene(si, root_html):
    """A tiny root index.html that plays only this scene and registers the main timeline."""
    head = "<meta charset=\"UTF-8\" />"
    html_open = "<html lang=\"en\">"
    if root_html:
        hm = re.search(r"<head[^>]*>(.*?)</head>", root_html, re.S | re.I)
        if hm:
            head = hm.group(1)
        om = re.search(r"<html[^>]*>", root_html, re.I)
        if om:
            html_open = om.group(0)
    if "gsap" not in head:
        head += '\n<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>'
    W, H, D = si["width"], si["height"], si["duration"]
    return (f"<!doctype html>\n{html_open}\n<head>\n{head}\n<style>html,body{{margin:0;width:{W}px;height:{H}px;"
            f"overflow:hidden}} #dc-root{{position:relative;width:{W}px;height:{H}px;overflow:hidden}}</style>\n"
            f"</head>\n<body>\n<div id=\"dc-root\" data-composition-id=\"main\" data-start=\"0\" "
            f"data-duration=\"{D:g}\" data-width=\"{W}\" data-height=\"{H}\">\n"
            f"<div id=\"{si['id']}\" class=\"clip\" data-composition-id=\"{si['id']}\" "
            f"data-composition-src=\"{si['rel']}\" data-start=\"0\" data-duration=\"{D:g}\" data-track-index=\"1\" "
            f"data-track-kind=\"graphics\" data-width=\"{W}\" data-height=\"{H}\"></div>\n</div>\n"
            f"<script>const tl = gsap.timeline({{ paused: true }}); tl.set({{}}, {{}}, {D:g}); "
            f"window.__timelines[\"main\"] = tl;</script>\n</body>\n</html>\n")


def copy_project(src, dst, index_html):
    """Copy the project without render outputs and state; keep symlinks as links when the OS allows it."""
    def ignore(d, names):
        out = set()
        top = Path(d).resolve() == src.resolve()
        for n in names:
            if n in SKIP_DIRS:
                out.add(n)
            elif top and Path(n).suffix.lower() in VIDEO_EXT and n not in index_html:
                out.add(n)                          # a render output (out.mp4), not a media file of the page
        return out
    try:
        shutil.copytree(src, dst, symlinks=True, ignore=ignore)
    except (OSError, shutil.Error):
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst, symlinks=False, ignore=ignore)   # no symlink right: copy the targets


def fmt_t(t):
    return f"{t:.4f}".rstrip("0").rstrip(".") or "0"


def snap_batch(exe, proj, times, outdir, a, log):
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "--yes", HF, "snapshot", str(proj), "-o", str(outdir), "--at", ",".join(fmt_t(t) for t in times),
           "--no-end", "--keep", "--describe", "false", "--timeout", str(a.timeout)]
    if a.software_gl:
        cmd.append("--no-browser-gpu")
    for attempt in (1, 2):
        env = dict(os.environ)
        # page.goto allows 10 s by default: too short on a busy PC at below-normal priority
        env.setdefault("PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS", str(max(60000, 4 * int(cmd[cmd.index("--timeout") + 1]))))
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env)
        log.write(" ".join(cmd[:6]) + f" ... ({len(times)} times, try {attempt})\n{r.stdout}\n{r.stderr}\n")
        log.flush()
        if r.returncode and attempt == 1 and re.search(r"time(d )?[ -]?out", r.stdout + r.stderr, re.I):
            print("  snapshot timed out (busy PC?): one retry with a 4x longer --timeout")
            i = cmd.index("--timeout")
            cmd[i + 1] = str(4 * int(cmd[i + 1]))
            for old in outdir.glob("at-*s.png"):
                old.unlink()
            continue
        break
    if r.returncode:
        sys.exit(f"snapshot failed (exit {r.returncode}): {(r.stderr or r.stdout)[-800:]}")
    got = []
    for p in outdir.glob("at-*s.png"):
        m = re.match(r"at-([0-9.]+)s\.png$", p.name)
        if m:
            got.append((float(m.group(1)), p))
    got.sort()
    if len(got) != len(times):
        sys.exit(f"snapshot wrote {len(got)} stills for {len(times)} times (see snapshot.log)")
    for (tg, _), t in zip(got, times):
        if abs(tg - t) > 0.002:
            sys.exit(f"still at {tg}s does not match the asked time {t:.4f}s")
    return [p for _, p in got]


def ffmpeg(args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "4"] + args,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"ffmpeg failed: {r.stderr[-600:]}")


def pairs_sheet(ref_mp4, clip_frames, fps, path, n=4):
    cap = cv2.VideoCapture(str(ref_mp4))
    refs = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        refs.append(f)
    cap.release()
    if not refs:
        return
    idx = np.linspace(0, len(clip_frames) - 1, min(n, len(clip_frames))).round().astype(int)
    cols = []
    for i in idx:
        b = cv2.imread(str(clip_frames[i]))
        r = refs[min(i, len(refs) - 1)]
        w = 480
        b = cv2.resize(b, (w, int(b.shape[0] * w / b.shape[1])))
        r = cv2.resize(r, (w, b.shape[0]))
        lab = np.full((22, w, 3), 25, np.uint8)
        cv2.putText(lab, f"frame {i}  +{i / fps:.3f}s  (top ref, bottom build)", (4, 16),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (235, 235, 235), 1, cv2.LINE_AA)
        cols.append(np.vstack([lab, r, b]))
    cv2.imwrite(str(path), np.hstack(cols), [cv2.IMWRITE_JPEG_QUALITY, 88])


def snapshots(a, project, html, wrapper, times, fps, out, fdir):
    """the old way: a copy of the project, one HyperFrames snapshot run per batch of frames"""
    exe = npx()
    tmp = Path(tempfile.mkdtemp(prefix="device_clip_"))
    proj = tmp / "project"
    copy_project(project, proj, html)
    if wrapper:
        (proj / "index.html").write_text(wrapper, encoding="utf-8")
    n = len(times)
    print(f"{n} frames at {fps:g} fps, project time {a.start:g}-{a.start + n / fps:g} s, working copy {proj}")
    done = 0
    try:
        with priority.slot("vsr_device_clip", priority.browsers()), open(out / "snapshot.log", "w", encoding="utf-8") as log:
            for b0 in range(0, n, max(1, a.batch)):
                chunk = times[b0:b0 + a.batch]
                tb = time.time()
                stills = snap_batch(exe, proj, chunk, tmp / f"snap_{b0:05d}", a, log)
                for j, p in enumerate(stills):
                    shutil.move(str(p), str(fdir / f"f_{b0 + j:05d}.png"))
                done += len(chunk)
                print(f"  frames {b0}-{b0 + len(chunk) - 1} in {time.time() - tb:.1f} s")
    finally:
        if a.keep_copy:
            print(f"copy kept: {proj}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def quick(project, scene, times, fps, fdir, clip, crf):
    """the scene filmed in the kept browser (look.py); returns (its warnings, "") or (None, why the old way is needed)"""
    try:
        import look
        sc = look.Scene(project, str(scene))
        why = sc.needs_render()
        if why:
            return None, f"it holds {why}"
        c = look.Clip(clip, fps, ("-c:v", "libx264", "-preset", "medium", "-crf", str(crf)))

        def save(i, t, data):
            (fdir / f"f_{i:05d}.png").write_bytes(data)
            c.add(i, t, data)
        q = look.Job(look.Stage(project, [sc]), times, save)
        look.film([q])
        c.stop()
    except (Exception, SystemExit) as e:  # noqa: BLE001     (whatever it is, the old way still works)
        return None, str(e)[:300]
    if q.loose:
        return None, f"no font file in the project for {', '.join(q.loose)}, HyperFrames brings its own"
    return [f"did not load: {x}" for x in q.lost] + q.warn, ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="HyperFrames project folder (with index.html), or one scene .html file")
    ap.add_argument("--scene", default=None, help="one scene file of the project (e.g. compositions/s05.html): "
                    "played alone in a temporary root, times are scene-local")
    ap.add_argument("--start", type=float, default=0.0, help="time of the first frame (s; project time, or "
                    "scene time with --scene). Default 0")
    ap.add_argument("--dur", type=float, default=None, help="clip length (s); required without --scene, "
                    "default with --scene: the whole scene")
    ap.add_argument("--fps", type=float, default=None, help="default: the reference's fps with --ref, else 30")
    ap.add_argument("--out", default=None, help="output folder (default: PROJECT/../device_clip_<start>)")
    ap.add_argument("--ref", default=None, help="reference video to cut the matching moment from")
    ap.add_argument("--ref-at", type=float, default=None, help="reference time that matches --start")
    ap.add_argument("--batch", type=int, default=300, help="frames per snapshot call (one browser start each)")
    ap.add_argument("--timeout", type=int, default=30000, help="ms to wait for the page runtime (snapshot --timeout; "
                    "a busy PC at below-normal priority needs more than the CLI's 5000)")
    ap.add_argument("--software-gl", action="store_true", help="SwiftShader instead of the GPU (deterministic, "
                    "slower on the CPU, but leaves the GPU alone)")
    ap.add_argument("--crf", type=int, default=14)
    ap.add_argument("--cores", type=int, default=None, help="only these first CPU threads (default: what priority.py power says)")
    ap.add_argument("--keep-copy", action="store_true", help="keep the temporary project copy")
    ap.add_argument("--keep-frames", action="store_true", help="keep DIR/frames (deleted once clip.mp4 is made)")
    ap.add_argument("--full-path", action="store_true", help="the old way: a copy of the project and a HyperFrames snapshot run")
    ap.add_argument("--force", action="store_true", help=f"allow more than {MAX_S:g} s / {MAX_FRAMES} frames")
    a = ap.parse_args()

    lower_priority(a.cores)
    project = Path(a.project).resolve()
    scene = None
    if project.is_file():                          # a scene path given as the project argument
        scene, project = project, find_root(project.parent)
    elif a.scene:
        scene = (project / a.scene) if not Path(a.scene).is_absolute() else Path(a.scene)
        scene = scene.resolve()
    si = None
    if scene is not None:
        if not scene.exists():
            sys.exit(f"{scene} not found")
        info, html = root_info(project, required=False)
        si = scene_info(scene, project, html)
        if si["duration"] is None and a.dur is None:
            sys.exit(f"{si['rel']}: no duration found (no index.html clip, no tl.set({{}}, {{}}, END)): give --dur")
        if si["duration"] is None:
            si["duration"] = a.start + a.dur
        if a.dur is None:
            a.dur = max(0.0, si["duration"] - a.start)
        print(f"scene {si['rel']} (#{si['id']}, {si['width']}x{si['height']}, {si['duration']:g} s from "
              f"{si['duration_from'] or '--dur'}) wrapped in a temporary root")
        wrapper = wrap_scene(si, html)
        info = {"duration": si["duration"], "width": si["width"], "height": si["height"], "fps": info.get("fps")}
    else:
        info, html = root_info(project)
        if a.dur is None:
            sys.exit("--dur is required (without --scene)")
    if a.ref and a.ref_at is None:
        sys.exit("--ref needs --ref-at (the reference time that matches --start)")
    fps = a.fps
    if fps is None and a.ref:
        cap = cv2.VideoCapture(a.ref)
        fps = cap.get(cv2.CAP_PROP_FPS) or None
        cap.release()
        fps = round(fps, 3) if fps and 5 <= fps <= 120 else None
    fps = fps or info.get("fps") or 30.0
    n = int(round(a.dur * fps))
    if n < 1:
        sys.exit("--dur gives no frame")
    if (a.dur > MAX_S or n > MAX_FRAMES) and not a.force:
        sys.exit(f"{a.dur:g} s / {n} frames is more than a device clip ({MAX_S:g} s / {MAX_FRAMES} frames). "
                 "Render longer stretches on a cloud GPU, or pass --force.")
    total = info.get("duration")
    if total and a.start + (n - 1) / fps > total + 1e-3:
        print(f"warning: the clip runs past the timeline end ({total:g} s); late frames hold the last state")
    times = [round(a.start + i / fps, 4) for i in range(n)]
    tag = (si["id"] + "_") if si else ""
    out = Path(a.out) if a.out else project.parent / f"device_clip_{tag}{fmt_t(a.start)}"
    out.mkdir(parents=True, exist_ok=True)
    fdir = out / "frames"
    if fdir.exists():
        shutil.rmtree(fdir)
    fdir.mkdir()

    t0, how, warns, sha = time.time(), "full", [], hashlib.sha1(scene.read_bytes()).hexdigest() if scene else None
    if si is not None and not (a.full_path or a.software_gl or a.keep_copy):
        warns, why = quick(project, scene, times, fps, fdir, out / "clip.mp4", a.crf)
        if warns is not None:
            how = "quick"
            for w in warns:
                print("WARNING: " + w)
        else:
            warns = []
            print(f"the old way for this scene: {why}")
            for f in fdir.glob("*.png"):
                f.unlink()
    if how == "full":
        snapshots(a, project, html, si and wrapper, times, fps, out, fdir)
    t_snap = time.time() - t0
    first = cv2.imread(str(fdir / "f_00000.png"))
    H, W = first.shape[:2]
    if how == "full":
        ffmpeg(["-framerate", f"{fps:g}", "-i", str(fdir / "f_%05d.png"), "-c:v", "libx264", "-preset", "medium",
                "-crf", str(a.crf), "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", str(out / "clip.mp4")])
    res = {"project": str(project), "scene_sha1": sha, "made": how, "warnings": warns, "start_s": a.start, "dur_s": round(n / fps, 4), "fps": fps, "frames": n,
           "size": [W, H], "times": times, "clip": str(out / "clip.mp4"), "frames_dir": str(fdir),
           "seconds": round(t_snap, 1), "seconds_per_frame": round(t_snap / n, 2),
           "gpu": "software (SwiftShader)" if a.software_gl else "auto",
           "scene": si}
    if a.ref:
        ffmpeg(["-ss", f"{a.ref_at:.3f}", "-i", a.ref, "-t", f"{n / fps:.4f}", "-an",
                "-vf", f"fps={fps:g},scale={W}:{H}:flags=lanczos", "-c:v", "libx264", "-crf", str(a.crf),
                "-pix_fmt", "yuv420p", str(out / "ref.mp4")])
        hw, hh = W // 4 * 2, H // 4 * 2
        ffmpeg(["-i", str(out / "ref.mp4"), "-i", str(out / "clip.mp4"), "-filter_complex",
                f"[0:v]scale={hw}:{hh}[a];[1:v]scale={hw}:{hh}[b];[a][b]hstack=inputs=2", "-c:v", "libx264",
                "-crf", "18", "-pix_fmt", "yuv420p", str(out / "side_by_side.mp4")])
        pairs_sheet(out / "ref.mp4", sorted(fdir.glob("f_*.png")), fps, out / "pairs.jpg")
        res.update({"ref": str(a.ref), "ref_at_s": a.ref_at, "ref_clip": str(out / "ref.mp4"),
                    "side_by_side": str(out / "side_by_side.mp4"), "pairs": str(out / "pairs.jpg"),
                    "match_diff": (f"python compare.py diff \"{a.ref}\" --ref-from {a.ref_at:g} "
                                   f"--ref-to {a.ref_at + n / fps:.3f} \"{out / 'clip.mp4'}\" --build-from 0 "
                                   f"--box X,Y,W,H --out DIR")})
    if not a.keep_frames:                          # 100 MB for a 3 s device: they are in clip.mp4 now
        shutil.rmtree(fdir)
        res["frames_dir"] = None
    (out / "clip.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"{n} frames in {t_snap:.1f} s ({t_snap / n:.2f} s/frame, the {'quick way' if how == 'quick' else 'old way: mostly the browser start'})")
    print(f"-> {out / 'clip.mp4'}" + (f"  {out / 'side_by_side.mp4'}  {out / 'pairs.jpg'}" if a.ref else ""))
    if a.ref:
        print("score it: " + res["match_diff"])


if __name__ == "__main__":
    main()
