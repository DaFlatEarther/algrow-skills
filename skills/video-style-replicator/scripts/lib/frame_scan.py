"""Blocking frame scan of a rendered video (run it where the video is: on the render pod).

  (a) flashes: single-frame luma dips / near-black frames, every frame
  (b) solid shapes: a flat dark slab (one exact grey level, wide, >= 5 % of the frame, not touching the edge) over
      lit footage: the GPU glitch of a blurred shadow / filter on text or a logo (2 fps). Other flat regions (white
      cards, crushed black shadows) are listed under flat_to_look_at.
  (c) boxes: a uniform rectangle inside the picture around a graphic (2 fps; reported for an eye check)
  (d) frozen stretches >= 2.5 s (ffmpeg freezedetect)
  (e) grade pops: the corner luma steps (by > max(8, 15 %)) while the centre picture stays the same, within 60 frames
      after a cut (a late vignette or grade), every frame

usage: python3 frame_scan.py VIDEO.mp4 [--offset SECONDS] > scan.json      (alone on a bare pod)
       python3 qa_gate.py frame-scan VIDEO.mp4 [--offset SECONDS] > scan.json   (inside the skill)
Needs only ffmpeg and the Python standard library (no numpy), so it runs on a bare pod.
(a), (b) and (d) are blocking: the counts must be 0. (c) lists candidates for a look.
"""
import json, subprocess, sys
from collections import deque

W, H = 160, 90


def frames(path, fps=None):
    vf = (f"fps={fps}," if fps else "") + f"scale={W}:{H}:flags=area"
    ss = ["-ss", sys.argv[sys.argv.index("--ss") + 1]] if "--ss" in sys.argv else []   # e.g. skip a render pre-roll
    p = subprocess.Popen(["ffmpeg", "-v", "error"] + ss + ["-i", path, "-vf", vf, "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        yield b


def components(b, test):
    seen = bytearray(W * H)
    out = []
    for s in range(W * H):
        if seen[s] or not test(b[s]):
            continue
        q, pix, edge = deque([s]), [], False
        seen[s] = 1
        while q:
            i = q.popleft()
            pix.append(i)
            x, y = i % W, i // W
            if x in (0, W - 1) or y in (0, H - 1):
                edge = True
            for j in (i - 1, i + 1, i - W, i + W):
                if 0 <= j < W * H and not seen[j] and abs((j % W) - x) <= 1 and test(b[j]):
                    seen[j] = 1
                    q.append(j)
        out.append((pix, edge))
    return out


def ring_mean(b, pix):
    xs = [i % W for i in pix]; ys = [i // W for i in pix]
    x0, x1, y0, y1 = max(0, min(xs) - 6), min(W - 1, max(xs) + 6), max(0, min(ys) - 6), min(H - 1, max(ys) + 6)
    inside = set(pix)
    r = [b[y * W + x] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if (y * W + x) not in inside]
    return sum(r) / max(1, len(r)), (min(xs), min(ys), max(xs), max(ys))


def main():
    path = sys.argv[1]
    off = float(sys.argv[sys.argv.index("--offset") + 1]) if "--offset" in sys.argv else 0.0
    fps = 30.0
    # (a) flashes, every frame; also per frame the corner / centre luma and a coarse picture for cut detection
    lum, cor, cen, small, cpx = [], [], [], [], []
    md, edges, prevb = [], [], None
    for b in frames(path):
        md.append(0.0 if prevb is None else sum(abs(x - y) for x, y in zip(b[::7], prevb[::7])) / len(b[::7]))
        prevb = b
        ed = []
        for row, inner in ((range(0, W), range(3 * W, 4 * W)), (range((H - 1) * W, H * W), range((H - 4) * W, (H - 3) * W)),
                           (range(0, W * H, W), range(3, W * H, W)), (range(W - 1, W * H, W), range(W - 4, W * H, W))):
            e = [b[i] for i in row]; m = sum(e) / len(e); sd = (sum((v - m) ** 2 for v in e) / len(e)) ** 0.5
            iv = [b[i] for i in inner]; mi = sum(iv) / len(iv); isd = (sum((v - mi) ** 2 for v in iv) / len(iv)) ** 0.5
            ed.append(sd < 2.5 and m < 40 and abs(m - mi) > 12 and isd > 6)     # flat dark band against a textured picture
        edges.append(ed)
        lum.append(sum(b) / (W * H))
        c = 0
        for y in list(range(0, 14)) + list(range(H - 14, H)):
            c += sum(b[y * W:y * W + 24]) + sum(b[y * W + W - 24:y * W + W])
        cor.append(c / (4 * 24 * 14))
        cen.append(sum(sum(b[y * W + 56:y * W + 104]) for y in range(31, 59)) / (48 * 28))
        small.append(b[::37])
        cpx.append(bytes(b[y * W + x] for y in range(31, 59, 3) for x in range(56, 104, 3)))
    flashes = []
    for k in range(1, len(lum) - 1):
        a, m, c = lum[k - 1], lum[k], lum[k + 1]
        if m < 0.55 * min(a, c) and min(a, c) > 35:
            flashes.append(round(off + k / fps, 3))
        elif m < 12 and a > 30 and c > 30:
            flashes.append(round(off + k / fps, 3))
    # (b) blobs and (c) boxes at 2 fps
    blobs, looks, boxes, n = [], [], [], 0
    for b in frames(path, 2):
        t = round(off + n / 2, 1); n += 1
        # a rendering glitch is perfectly flat (one grey level, no grain), while dark or bright footage always has texture
        for lvl in list(range(0, 42, 2)) + list(range(214, 256, 2)):
            test = (lambda v, lo=lvl: lo <= v <= lo + 1)
            for pix, edge in components(b, test):
                if len(pix) < 0.03 * W * H:
                    continue
                rm, bb = ring_mean(b, pix)
                band = bb[0] == 0 and bb[2] == W - 1 and bb[1] > 0 and bb[3] < H - 1 and 6 <= lvl <= 14
                if edge and not band:          # a flat band across the full width behind a title is the glitch too
                    continue
                if abs(rm - lvl) > 15:
                    ar = len(pix) / (W * H)
                    fill = len(pix) / ((bb[2] - bb[0] + 1) * (bb[3] - bb[1] + 1))
                    # the GPU glitch: a flat dark slab (not crushed pure black), wide, >= 5 % of the frame, over lit
                    # footage. Pure-black crushed shadows, flat white cards and set walls are listed for a look only.
                    hard = lvl < 128 and rm >= 45 and fill >= 0.35 and (
                        (6 <= lvl <= 14 and ar >= 0.05 and bb[2] - bb[0] >= 40) or (lvl >= 4 and ar >= 0.08))
                    # (pure black, level 0-3, is crushed shadow in real footage: black clothes, night skies)
                    (blobs if hard else looks).append({"t": t, "kind": "dark" if lvl < 128 else "bright", "level": lvl,
                                  "area": round(ar, 3), "fill": round(fill, 2), "box": bb, "ring": round(rm)})
        # uniform rectangle (any level) that is not the whole frame: candidates for a box around a graphic
        for lvl in range(16, 240, 16):
            test = (lambda v, lo=lvl: lo - 3 <= v <= lo + 3)
            for pix, edge in components(b, test):
                if edge or not (0.02 * W * H <= len(pix) <= 0.35 * W * H):
                    continue
                xs = [i % W for i in pix]; ys = [i // W for i in pix]
                bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
                if len(pix) / (bw * bh) > 0.9:
                    boxes.append({"t": t, "level": lvl, "area": round(len(pix) / (W * H), 3), "box": (min(xs), min(ys), max(xs), max(ys))})
    # (e) grade pops: the corners darken or brighten against a steady centre within 2 s after a cut (a vignette, grain or
    # colour grade arriving late). Grades and looks must be constant from frame 0 of every shot.
    n = len(small)
    cuts = [k for k in range(1, n) if sum(abs(a - c) for a, c in zip(small[k], small[k - 1])) / len(small[k]) > 28]
    pops, seen = [], set()
    for c in cuts:
        hit = None
        for f in range(c, min(n - 1, c + 60)):
            for k in (1, 3, 6):
                g = f + k
                if g >= n or cen[f] < 25:
                    break
                same_centre = sum(abs(x - y) for x, y in zip(cpx[f], cpx[g])) / len(cpx[f]) < 5
                if same_centre and abs(cor[g] - cor[f]) > max(8, 0.15 * cor[f]):
                    hit = (f, g)
                    break
            if hit:
                break
        if hit and hit[0] not in seen:
            seen.add(hit[0])
            f, g = hit
            pops.append({"t": round(off + f / fps, 2), "cut": round(off + c / fps, 2),
                         "corner": [round(cor[f]), round(cor[g])], "centre": [round(cen[f]), round(cen[g])]})
    # (f) micro-shots: two picture changes < 0.15 s apart (a stray frame of another scene at a cut), except the
    # designed transitions (whips) listed by the builder (--designed file: film times)
    designed = json.loads(open(sys.argv[sys.argv.index("--designed") + 1]).read()) if "--designed" in sys.argv else []
    micro = []
    for c1, c2 in zip(cuts, cuts[1:]):
        if c2 - c1 < 5:
            t = off + c1 / fps
            if not any(abs(t - d) < 0.3 for d in designed):
                micro.append(round(t, 3))
    # (g) short freezes inside a moving shot: >= 0.3 s with no change after >= 0.5 s of motion
    sfreeze, cutset, k = [], set(cuts), 15
    while k < len(md) - 9:
        run = md[k:k + 9]
        before = sorted(md[k - 15:k])[7]
        if max(run) < 0.25 and before > 1.5 and not any(j in cutset for j in range(k - 15, k + 9)):
            sfreeze.append(round(off + k / fps, 2)); k += 30
        else:
            k += 1
    # (h) edge bands: a flat band at a frame edge that was not there in the shot's first frame (a move drifting past
    # the picture, or letterbox bars)
    bands, shot0 = [], 0
    for k in range(len(edges)):
        if k in cutset:
            shot0 = k
        if any(e and not e0 for e, e0 in zip(edges[k], edges[shot0])) or (k == shot0 and False):
            if not bands or off + k / fps - bands[-1] > 1.0:
                bands.append(round(off + k / fps, 2))
    fz = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-vf", "freezedetect=n=0.002:d=2.5", "-an", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    freezes = [round(off + float(l.split("freeze_start:")[1].split()[0]), 2) for l in fz.splitlines() if "freeze_start:" in l]
    print(json.dumps({"frames": len(lum), "flashes": flashes, "blobs": blobs, "flat_to_look_at": looks, "box_candidates": boxes, "freezes": freezes, "grade_pops": pops, "cuts": len(cuts),
                      "micro_shots": micro, "short_freezes": sfreeze, "edge_bands": bands,
                      "blocking": len(flashes) + len(blobs) + len(freezes) + len(pops) + len(micro) + len(sfreeze) + len(bands)}, indent=0))


if __name__ == "__main__":
    try:
        import os as _os, sys as _sys
        _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
        import priority as _prio
        _prio.apply()
    except Exception:  # noqa: BLE001
        pass
    main()
