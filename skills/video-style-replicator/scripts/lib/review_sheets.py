#!/usr/bin/env python3
"""
Dense review sheets for the vision finish review (references/finish-review.md).

    python qa_gate.py review AUDIT_DIR                   # after qa_gate.py audit: uses its screenshots
    python qa_gate.py review --video DRAFT.mp4 --out DIR  # any render: frames come from the mp4 (ffmpeg)

From an audit folder (qa_gate.py audit output, with probe/shots/):
  review/entrances_NN.jpg  every graphic entrance as a 6-frame strip (frames -2, 0, +2, +4, +8, +15), cropped
                           around the element and zoomed, one entrance per row, with its time and element
  review/text_NN.jpg       every text element zoomed to its own size, at a settled frame, with its time
  review/frames_NN.jpg     the whole film, one frame per second, 4 across
From a video (no DOM to read): entrances are found from where the picture changes locally (not at cuts), each as a
6-frame strip of the whole frame, plus one frame per second. Use it on a render made outside the audit.

The sheets are for a reviewer that has not built the video: give it the sheets and references/finish-review.md,
nothing else, and ask for a list of defects with sheet, row and time.
"""
import argparse
import json
import math
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np


def fmt_t(t):
    m = int(t // 60)
    return f"{m}:{t - 60 * m:05.2f}"


def label(img, text, pos, scale=0.5, col=(235, 235, 235)):
    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, cv2.LINE_AA)


def crop_box(b, W, H, minw=420, aspect=16 / 9, pad=90):
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    w, h = max(minw, b[2] - b[0] + 2 * pad), max(minw / aspect, b[3] - b[1] + 2 * pad)
    w, h = max(w, h * aspect), max(h, w / aspect)
    w, h = min(w, W), min(h, H)
    x0, y0 = min(max(0, cx - w / 2), W - w), min(max(0, cy - h / 2), H - h)
    return int(x0), int(y0), int(w), int(h)


def save_pages(rows, out, stem, per=7):
    paths = []
    for i in range(0, len(rows), per):
        page = np.vstack(rows[i:i + per])
        p = out / f"{stem}_{i // per + 1:02d}.jpg"
        cv2.imwrite(str(p), page, [cv2.IMWRITE_JPEG_QUALITY, 86])
        paths.append(p)
    return paths


def nearest(pdir, f, maxd=4):
    for d in range(maxd + 1):
        for g in ((f,) if d == 0 else (f - d, f + d)):
            p = pdir / "shots" / f"{g:06d}.jpg"
            if p.exists():
                return g, p
    return None, None


def from_audit(adir):
    pdir = adir / "probe"
    meta = json.loads((pdir / "meta.json").read_text(encoding="utf-8"))
    W, H, fps = meta["w"], meta["h"], meta["fps"]
    out = adir / "review"
    out.mkdir(exist_ok=True)
    made = []
    # ---- entrances
    ent = json.loads((adir / "entrances.json").read_text(encoding="utf-8"))["entrances"]
    rows = []
    TW, TH = 300, 169
    for n, e in enumerate(ent):
        x0, y0, w, h = crop_box(e["box"], W, H)
        tiles = []
        for g in e.get("strip", []):
            gg, p = nearest(pdir, g, 0)
            im = cv2.imread(str(p)) if p else None
            if im is None:
                tile = np.zeros((TH, TW, 3), np.uint8)
            else:
                tile = cv2.resize(im[y0:y0 + h, x0:x0 + w], (TW, TH), interpolation=cv2.INTER_AREA)
            label(tile, f"{(g - e['f']) / fps:+.2f}s", (6, TH - 8), 0.45)
            tiles.append(tile)
        while len(tiles) < 6:
            tiles.append(np.zeros((TH, TW, 3), np.uint8))
        cap = np.full((TH, 260, 3), 28, np.uint8)
        label(cap, f"E{n + 1}  {fmt_t(e['f'] / fps)}", (8, 26), 0.6, (120, 220, 255))
        label(cap, e.get("kind", ""), (8, 52), 0.5)
        words = (e.get("text") or e["elem"])[:90]
        for i in range(0, min(len(words), 88), 22):
            label(cap, words[i:i + 22], (8, 80 + 22 * (i // 22)), 0.45)
        rows.append(np.hstack([cap] + tiles))
    made += save_pages(rows, out, "entrances")
    # ---- text elements, zoomed
    ts = json.loads((adir / "text_samples.json").read_text(encoding="utf-8")) if (adir / "text_samples.json").exists() else []
    seen, tiles = set(), []
    for s in ts:
        if s["key"] in seen:
            continue
        seen.add(s["key"])
        g, p = nearest(pdir, s["f"], 0)
        im = cv2.imread(str(p)) if p else None
        if im is None:
            continue
        b = s["box"]
        pad = 36
        x0, y0 = int(max(0, b[0] - pad)), int(max(0, b[1] - pad))
        x1, y1 = int(min(W, b[2] + pad)), int(min(H, b[3] + pad))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        c = im[y0:y1, x0:x1]
        k = min(880 / c.shape[1], 220 / c.shape[0], 3.0)
        c = cv2.resize(c, (max(1, int(c.shape[1] * k)), max(1, int(c.shape[0] * k))), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
        tile = np.full((c.shape[0] + 30, 900, 3), 28, np.uint8)
        tile[30:30 + c.shape[0], 10:10 + c.shape[1]] = c
        label(tile, f"T{len(tiles) + 1}  {fmt_t(s['f'] / fps)}  {s['label'][:80]}  (shown x{k:.1f})", (8, 20), 0.48, (120, 220, 255))
        tiles.append(tile)
    pages, cur, hsum = [], [], 0
    for t in tiles:
        if hsum + t.shape[0] > 1800 and cur:
            pages.append(cur)
            cur, hsum = [], 0
        cur.append(t)
        hsum += t.shape[0]
    if cur:
        pages.append(cur)
    for i, pg in enumerate(pages):
        p = out / f"text_{i + 1:02d}.jpg"
        cv2.imwrite(str(p), np.vstack(pg), [cv2.IMWRITE_JPEG_QUALITY, 88])
        made.append(p)
    # ---- one frame per second
    frames = sorted(int(p.stem) for p in (pdir / "shots").glob("*.jpg"))
    picks, last = [], -1e9
    for f in frames:
        if f - last >= fps * 0.95:
            picks.append(f)
            last = f
    made += grid([(f / fps, pdir / "shots" / f"{f:06d}.jpg") for f in picks], out, "frames")
    return made


def grid(items, out, stem, cols=4, tw=480):
    tiles = []
    for t, p in items:
        im = cv2.imread(str(p))
        if im is None:
            continue
        th = int(im.shape[0] * tw / im.shape[1])
        tile = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA)
        label(tile, fmt_t(t), (6, 20), 0.55, (120, 220, 255))
        tiles.append(tile)
    if not tiles:
        return []
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    return save_pages(rows, out, stem, per=6)


def ffprobe(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                        "-of", "json", str(video)], capture_output=True, text=True)
    j = json.loads(r.stdout)
    st = j["streams"][0]
    a, b = st["r_frame_rate"].split("/")
    return int(st["width"]), int(st["height"]), float(a) / float(b), float(j["format"]["duration"])


def frame_at(video, t, w=640):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{max(0, t):.3f}", "-i", str(video), "-frames:v", "1", "-vf", f"scale={w}:-2",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if not r.stdout:
        return None
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)


def from_video(video, out, every=1.0):
    out.mkdir(parents=True, exist_ok=True)
    W, H, fps, dur = ffprobe(video)
    sw, sh = 160, 90
    # low-res gray frames at the native rate, for change detection
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", str(video), "-vf", f"scale={sw}:{sh},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    fr = []
    while True:
        buf = p.stdout.read(sw * sh)
        if len(buf) < sw * sh:
            break
        fr.append(np.frombuffer(buf, np.uint8).astype(np.float32))
    p.wait()
    n = len(fr)
    diffs = [0.0] + [float(np.abs(fr[i] - fr[i - 1]).mean()) for i in range(1, n)]
    loc = [0.0] + [float(np.percentile(np.abs(fr[i] - fr[i - 1]), 99)) for i in range(1, n)]
    med = float(np.median(diffs)) if diffs else 0
    cuts = {i for i in range(1, n) if diffs[i] > max(14, 4 * med)}
    events, quiet = [], 0
    for i in range(1, n):
        if i in cuts:
            quiet = 0
            continue
        active = loc[i] > 40 and diffs[i] < max(14, 4 * med)
        if active and quiet >= 4 and not any((i + d) in cuts for d in (-2, -1, 1, 2)):
            events.append(i)
        quiet = 0 if active else quiet + 1
    rows = []
    for k, i in enumerate(events[:120]):
        tiles = []
        for d in (-2, 0, 2, 4, 8, 15):
            im = frame_at(video, (i + d) / fps, 320)
            if im is None:
                im = np.zeros((180, 320, 3), np.uint8)
            im = cv2.resize(im, (320, 180))
            label(im, f"{d / fps:+.2f}s", (6, 172), 0.45)
            tiles.append(im)
        cap = np.full((180, 170, 3), 28, np.uint8)
        label(cap, f"E{k + 1}", (8, 28), 0.6, (120, 220, 255))
        label(cap, fmt_t(i / fps), (8, 56), 0.55)
        rows.append(np.hstack([cap] + tiles))
    made = save_pages(rows, out, "entrances")
    items = []
    tmp = out / "_f"
    tmp.mkdir(exist_ok=True)
    t = 0.5
    while t < dur:
        im = frame_at(video, t, 960)
        if im is not None:
            pth = tmp / f"{int(t * 1000):07d}.jpg"
            cv2.imwrite(str(pth), im)
            items.append((t, pth))
        t += every
    made += grid(items, out, "frames")
    for _, pth in items:
        pth.unlink(missing_ok=True)
    tmp.rmdir()
    return made


def group_pages(inv, per=12, wide=1600):
    """the inventory's groups made easy to look at: groups/<id>.jpg again, never wider than about ten pictures and every item with the number that
    LABELS.md uses (`#3 device D07`), then OVERVIEW_NN.jpg, twelve groups a page with ten numbered pictures each. -> the overview pages"""
    import inventory as I                                # its drawing of an item (strip, box, line of text) is the one the reader knows
    import inventory_labels as IL
    inv = Path(inv)
    j = json.loads((inv / "inventory.json").read_text(encoding="utf-8"))
    items, fdir, cells = j["items"], inv / "frames", []
    for g in j["groups"]:
        num = {i: k for k, i in enumerate(g["members"], 1)}
        show = sorted(g["members"] if g.get("rare") else I.spread(g["members"], items), key=num.get)
        title = (f"{g['id']} {g['fam']} {'RARE ' + str(g.get('cat') or '') if g.get('rare') else ''} {g['n']}x in {len(g['videos'])} videos, {g['per_min']}/min  "
                 f"tags: {', '.join(g['tags'])}")
        if show:
            tiles = [I.strip_tile(items[i], fdir, num=num[i]) for i in show]
            (inv / "groups").mkdir(exist_ok=True)
            cv2.imwrite(str(inv / "groups" / f"{g['id']}.jpg"), I.grid(tiles, max(1, wide // max(x.shape[1] for x in tiles)), title), [cv2.IMWRITE_JPEG_QUALITY, 82])
        pics = []
        for i in show if len(show) <= 10 else [show[round(k)] for k in np.linspace(0, len(show) - 1, 10)]:
            im = I._img(I.frame_path(fdir, items[i], items[i]["key"]), 152, 86)
            cv2.rectangle(im, (0, 0), (10 + 9 * len(str(num[i])) + 6, 17), (0, 0, 0), -1)
            cv2.putText(im, f"#{num[i]}", (3, 13), cv2.FONT_HERSHEY_SIMPLEX, .42, (120, 220, 255), 1, cv2.LINE_AA)
            pics.append(im)
        pics += [np.full((86, 152, 3), 25, np.uint8)] * (10 - len(pics))
        head = np.full((22, 760, 3), 60, np.uint8)
        cv2.putText(head, title[:104], (5, 15), cv2.FONT_HERSHEY_SIMPLEX, .42, (235, 235, 235), 1, cv2.LINE_AA)
        cells.append(cv2.copyMakeBorder(np.vstack([head, np.hstack(pics[:5]), np.hstack(pics[5:])]), 0, 8, 0, 8, cv2.BORDER_CONSTANT, value=(25, 25, 25)))
    for f in inv.glob("OVERVIEW_*.jpg"):
        f.unlink()
    made = []
    for n, k in enumerate(range(0, len(cells), per), 1):
        page = cells[k:k + per]
        page += [np.full_like(page[0], 25)] * (len(page) % 2)
        made.append(inv / f"OVERVIEW_{n:02d}.jpg")
        cv2.imwrite(str(made[-1]), np.vstack([np.hstack(page[r:r + 2]) for r in range(0, len(page), 2)]), [cv2.IMWRITE_JPEG_QUALITY, 84])
    lab, cat = inv / "LABELS.md", inv / "CATEGORIES.md"
    if lab.exists():                                     # the text at the top says what is true now; the labels stay
        old = lab.read_text(encoding="utf-8")
        k = re.search(r"(?m)^## ", old)
        lab.write_text(IL.LABELS_HEAD + (old[k.start():] if k else ""), encoding="utf-8")
    if cat.exists():
        cat.write_text(IL.categories_md(cat.read_text(encoding="utf-8"), {f.stem for f in (inv / "categories").glob("*.jpg")}), encoding="utf-8")
    return made


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audit_dir", nargs="?")
    ap.add_argument("--video")
    ap.add_argument("--out")
    ap.add_argument("--every", type=float, default=1.0)
    a = ap.parse_args()
    if a.video:
        made = from_video(Path(a.video), Path(a.out or Path(a.video).with_suffix("")).resolve() / "review", a.every)
    else:
        made = from_audit(Path(a.audit_dir).resolve())
    print(f"{len(made)} review sheet(s):")
    for p in made:
        print("  ", p)


if __name__ == "__main__":
    main()
