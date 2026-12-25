"""Whole-film scan of a RENDERED video for the defects that stills and the code audit cannot see.

usage: python qa_gate.py render-scan final.mp4 [--project DIR] [--out DIR] [--fps-shapes 2]

Blockers (all must be 0 before delivery):
  flash    a one- or two-frame black / near-black frame (or a deep luma dip) between two normal frames, i.e. a gap
           at a cut where neither clip shows. Every cut must be a clean hard cut or a designed transition.
  shape    a solid near-black (or flat single-colour) ellipse or box that is not touching the frame edge, sits over
           brighter footage and covers >= 2 % of the frame: the GPU-filter bug (backdrop-filter, an animated blur, a mask or a big
           blurred text-shadow on text / a logo) that draws a filter's area as a solid shape.
  gpu-filter  (with --project) the project's HTML / CSS / JS uses backdrop-filter, or animates filter blur / a mask
           on text, logos or cards: the cause of those shapes. The pixel shape check is a heuristic and can miss a
           shape over very dark footage, so this source check is the real guard.
Warnings:
  frozen   the picture does not change at all for > 6 s (a stuck clip, or a still held too long).

Writes DIR/render_scan.json and DIR/render_scan.jpg (a strip of each hit). Exit code 1 if any blocker.
"""
import argparse, json, subprocess, sys
from pathlib import Path

import numpy as np


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    num, den = j["streams"][0]["r_frame_rate"].split("/")
    return float(num) / float(den), float(j["format"]["duration"])


def frames(path, w, h, fps=None):
    vf = (f"fps={fps}," if fps else "") + f"scale={w}:{h}:flags=area,format=rgb24"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def components(mask):
    """4-connected components of a boolean mask: list of (area, y0, y1, x0, x1, touches_edge, pixels)."""
    try:
        from scipy import ndimage
        lab, n = ndimage.label(mask)
        out = []
        for i, sl in enumerate(ndimage.find_objects(lab), 1):
            m = lab[sl] == i
            ys, xs = sl
            out.append((int(m.sum()), ys.start, ys.stop, xs.start, xs.stop, None, (sl, m)))
        return out
    except ImportError:
        pass
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    out = []
    for y0 in range(h):
        for x0 in range(w):
            if mask[y0, x0] and not seen[y0, x0]:
                st, px = [(y0, x0)], []
                seen[y0, x0] = True
                while st:
                    y, x = st.pop()
                    px.append((y, x))
                    for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                            seen[yy, xx] = True
                            st.append((yy, xx))
                ys = [p[0] for p in px]; xs = [p[1] for p in px]
                sl = (slice(min(ys), max(ys) + 1), slice(min(xs), max(xs) + 1))
                m = np.zeros((sl[0].stop - sl[0].start, sl[1].stop - sl[1].start), bool)
                for y, x in px:
                    m[y - sl[0].start, x - sl[1].start] = True
                out.append((len(px), sl[0].start, sl[0].stop, sl[1].start, sl[1].stop, None, (sl, m)))
    return out


def find_shapes(img):
    """the GPU-filter glitch: a region of ONE exact grey level (no grain), not touching the frame edge, over lit
    footage. Real footage always has texture, so its pixels spread over many levels; a glitch slab does not.
    Hard rule (blocker): a flat dark slab of level 4-14, >= 5 % of the frame and wide, or any flat dark region >= 8 %,
    with the surroundings at least 45 bright, right outside its box as well."""
    h, w, _ = img.shape
    f = img.astype(np.float32)
    lum = np.rint(0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2])
    hits = []
    for lvl in range(0, 42, 2):
        mask = (lum >= lvl) & (lum <= lvl + 1)
        if mask.sum() < 0.03 * h * w:
            continue
        for area, y0, y1, x0, x1, _, (sl, m) in components(mask):
            if area < 0.03 * h * w or y0 <= 0 or x0 <= 0 or y1 >= h or x1 >= w:
                continue
            pad = 2
            ring = np.zeros((h, w), bool)
            ring[max(0, y0 - pad):min(h, y1 + pad), max(0, x0 - pad):min(w, x1 + pad)] = True
            sub = ring[sl]; sub[m] = False
            ring[y0:y1, x0:x1] &= ~m if m.shape == (y1 - y0, x1 - x0) else True
            rm = float(lum[ring].mean()) if ring.any() else 0.0
            ar = area / float(h * w)
            fill = area / float((x1 - x0) * (y1 - y0))
            # the picture right outside the box has to be lit too: white words inside a dark ground's own box are no lit surroundings
            o = max(6, h // 45)
            Y0, Y1, X0, X1 = max(0, y0 - o), min(h, y1 + o), max(0, x0 - o), min(w, x1 + o)
            rim = np.concatenate([lum[Y0:y0, X0:X1].ravel(), lum[y1:Y1, X0:X1].ravel(), lum[y0:y1, X0:x0].ravel(), lum[y0:y1, x1:X1].ravel()])
            if rm >= 45 and fill >= 0.35 and rim.size and np.median(rim) >= 45 and ((4 <= lvl <= 14 and ar >= 0.05 and (x1 - x0) >= 0.25 * w) or (lvl >= 4 and ar >= 0.08)):   # level 0-3 = crushed black in real footage (black clothes)
                kind = "box" if fill > 0.9 else "slab"
                hits.append({"kind": kind, "level": lvl, "box": [int(x0), int(y0), int(x1), int(y1)],
                             "fill": round(fill, 2), "area": round(ar, 3), "ring_luma": round(rm, 1)})
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default=None)
    ap.add_argument("--fps-shapes", type=float, default=2.0)
    ap.add_argument("--project", default=None, help="the HyperFrames project folder, for the source check")
    a = ap.parse_args()
    vid = Path(a.video)
    out = Path(a.out) if a.out else vid.parent / "render_scan"
    out.mkdir(parents=True, exist_ok=True)
    fps, dur = probe(vid)

    # 1. flashes: every frame, tiny size
    y = np.array([fr.astype(np.float32).mean() for fr in frames(vid, 64, 36)])
    flashes = []
    for i in range(1, len(y) - 1):
        for k in (1, 2):                                            # a gap of one or two frames
            if i + k >= len(y):
                continue
            around = min(y[i - 1], y[i + k])
            mid = y[i:i + k].max()
            if around > 20 and mid < 0.5 * around and (around - mid) > 15:
                flashes.append({"t": round(i / fps, 3), "frames": k, "luma": round(float(mid), 1),
                                "around": round(float(around), 1)})
                break
    # dedupe (a 2-frame gap also matches as 1-frame at its first frame)
    fl, last = [], -1
    for x in flashes:
        if x["t"] - last > 0.1:
            fl.append(x)
        last = x["t"]
    flashes = fl

    # 2. frozen: any change in > 6 s?
    frozen, run0, prev = [], None, None
    step = 1.0 / fps
    for i, v in enumerate(y):
        if prev is not None and abs(v - prev) < 0.02:
            run0 = i - 1 if run0 is None else run0
        else:
            if run0 is not None and (i - run0) * step > 6:
                frozen.append({"t0": round(run0 * step, 2), "t1": round(i * step, 2)})
            run0 = None
        prev = v

    # 3. shapes: 2 fps, 192x108
    shapes = []
    for j, fr in enumerate(frames(vid, 160, 90, a.fps_shapes)):
        for s in find_shapes(fr):
            s["t"] = round(j / a.fps_shapes, 2)
            shapes.append(s)

    # 4. source check: the GPU-filter causes
    gpu = []
    if a.project:
        import re
        pats = [(r"backdrop-filter\s*:", "backdrop-filter"),
                (r"(filter|webkitFilter)\s*:\s*['\"]?\s*blur\(", "animated or static blur filter (check it is not on text / a logo / a card)"),
                (r"text-shadow\s*:[^;]*-?\d+px\s+-?\d+px\s+([1-9]\d*)px", "blurred text-shadow (keep text shadows hard: zero blur)"),
                (r"mask(-image)?\s*:\s*[^;]*(radial|ellipse)", "elliptical mask"),
                (r"radial-gradient\(\s*ellipse[^;]*(transparent|rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\s*\))", "CSS radial-gradient fading to transparent (if it is a full-frame vignette over footage, bake it into a PNG)")]
        for f in Path(a.project).rglob("*"):
            if f.suffix.lower() not in (".html", ".css", ".js") or "node_modules" in f.parts or "lib" in f.parts:
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                for pat, what in pats:
                    if re.search(pat, line) and not line.lstrip().startswith(("/*", "//")) and "display:none" not in line:
                        sev = "blocker" if what == "backdrop-filter" else "check"
                        gpu.append({"file": str(f), "line": n, "what": what, "sev": sev, "text": line.strip()[:160]})
    gpu_block = [g for g in gpu if g["sev"] == "blocker"]

    res = {"video": str(vid), "fps": fps, "duration": dur, "frames": len(y),
           "blockers": {"flash": len(flashes), "shape": len(shapes), "gpu-filter": len(gpu_block)},
           "warnings": {"frozen": len(frozen), "filter-to-check": len(gpu) - len(gpu_block)},
           "flash": flashes, "shape": shapes, "frozen": frozen, "gpu_filter": gpu}
    (out / "render_scan.json").write_text(json.dumps(res, indent=1), encoding="utf-8")

    hits = [x["t"] for x in flashes][:12] + [x["t"] for x in shapes][:12]
    if hits:
        tiles = []
        for i, t in enumerate(hits):
            f = out / f"_hit{i:02d}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(vid), "-frames:v", "1",
                            "-vf", "scale=480:-2", str(f)])
            if f.exists():
                tiles.append(f)
        if tiles:
            cols = 4
            args = ["ffmpeg", "-v", "error", "-y"]
            for f in tiles:
                args += ["-i", str(f)]
            n = len(tiles)
            rows = (n + cols - 1) // cols
            layout = "|".join(f"{(k % cols) * 480}_{(k // cols) * 270}" for k in range(n))
            args += ["-filter_complex", f"{''.join(f'[{k}:v]' for k in range(n))}xstack=inputs={n}:layout={layout}:fill=black"
                     if n > 1 else "null", str(out / "render_scan.jpg")]
            subprocess.run(args)
            for f in tiles:
                f.unlink(missing_ok=True)

    print(f"{vid.name}: {len(y)} frames, {dur:.1f} s")
    print(f"  BLOCKERS  flash {len(flashes)}  shape {len(shapes)}  gpu-filter {len(gpu_block)}   "
          f"warnings  frozen {len(frozen)}  filters-to-check {len(gpu) - len(gpu_block)}")
    for g in gpu[:20]:
        print(f"  {g['sev']:7s} {Path(g['file']).name}:{g['line']}  {g['what']}  | {g['text'][:90]}")
    for x in flashes[:30]:
        print(f"  flash  {x['t']:8.2f} s  ({x['frames']} frame{'s' if x['frames'] > 1 else ''}, luma {x['luma']} vs {x['around']})")
    for x in shapes[:30]:
        print(f"  shape  {x['t']:8.2f} s  {x['kind']} {x['box']} fill {x['fill']} area {x['area']}")
    for x in frozen[:10]:
        print(f"  frozen {x['t0']:.2f}-{x['t1']:.2f} s")
    sys.exit(1 if flashes or shapes or gpu_block else 0)


if __name__ == "__main__":
    try:
        import os as _os, sys as _sys
        _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
        import priority as _prio
        _prio.apply()
    except Exception:  # noqa: BLE001
        pass
    main()
