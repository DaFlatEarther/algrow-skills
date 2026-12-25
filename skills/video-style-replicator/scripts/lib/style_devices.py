#!/usr/bin/env python3
"""What repeats across a channel's videos: the shot mix, the pace, the graphic devices, the text on footage, the colours.

    python lib/style_devices.py REAP_DIR            (analyze.py channel devices runs it)

Reads REAP_DIR/analysis/<video>_<k>/analysis.json + keyframes (from analyze.py) and REAP_DIR/windows.json.

1. Kind of every shot, from its keyframe: footage / graphic / talking_head / drawn. SigLIP (the model source.py subject
   already uses) scores the frame against a few prompts per kind; flat colour areas (graphics) and text-like edges
   back it up. SigLIP follows the CONTENT, not the layout, so a kind is a hint: the montages are what you judge.
2. Graphic devices: the graphic shots are grouped by look (SigLIP embedding + a coarse colour layout), average
   linkage. A group is a STYLE DEVICE only when it appears in enough different videos (3 of 6, see need()): a look
   seen in one video belongs to that video's subject. Each device gets devices/Dxx.jpg (up to 12 examples, labelled
   with the video, the time in the original video and the shot length) and its numbers.
3. Text on footage: OCR on the footage keyframes. Text that sits at the same place in many videos (a caption band, a
   location label, a source line) is a device too (devices/Txx.jpg). Signs and screens filmed by the camera are
   scene text: the montage tells.
4. Colours: the accent colours of the graphic shots (chroma > 30) present in enough videos, and the usual background.

Writes style_report.json and REPORT.md in REAP_DIR.

Without a graphics card, and with an inventory (analyze.py channel inventory) already there, the picture model and the OCR
are skipped: the inventory has grouped the same looks and you label those. The report then holds the pace, the camera and the
colours only, in seconds. `channel devices --force` runs everything.
"""
import json
import math
import os
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

KINDS = {
    "footage": ["a photo", "real camera footage", "aerial drone footage of a landscape", "a photo of a city street",
                "archival news footage", "a photo of people", "a photo of a building", "a photo of a vehicle",
                "a photo of a factory", "a photo of nature", "a photo of a protest with people holding signs",
                "a photo of a sign on a building", "a photo of a company logo on a building", "a blurry photo",
                "a photo of graffiti on a wall"],
    "graphic": ["a map", "a map with labels and borders", "an infographic", "a bar chart", "a line graph",
                "text on a plain background", "a title card with big text", "a motion graphic with icons",
                "a diagram", "a screenshot of a website", "a newspaper clipping", "a document with text",
                "a timeline graphic", "a flat vector illustration", "a table of numbers", "a quote on screen",
                "a logo on a plain background", "a split screen comparison graphic"],
    "talking_head": ["a person talking to the camera", "a presenter in a studio", "a webcam video of a person speaking",
                     "an interview with a person"],
    "drawn": ["a cartoon drawing", "a hand-drawn animation", "a 3D render, CGI", "a paper cut-out animation",
              "an anime frame", "a video game screenshot"],
}
CACHE = {}
CLUSTER_DIST = 0.48          # average-linkage cosine distance (siglip-base) under which two graphic shots are "the same
                             # device"; calibrated on 32 graphic shots of 6 videos: 0.4 splits one map style, 0.6 merges all
TEXT_MIN_H = 0.025           # OCR boxes shorter than this share of the frame height are ignored (scene text noise)


def need(n):
    """different videos a look must appear in to count as the channel's style"""
    return min(3, math.ceil(0.6 * n)) if n <= 10 else max(2, math.ceil(0.3 * n))


# ---------------------------------------------------------------- loading
def load(reap):
    wins = {Path(w["file"]).stem: w for w in json.loads((reap / "windows.json").read_text(encoding="utf-8"))}
    shots = []
    for d in sorted((reap / "analysis").glob("*/analysis.json")):
        stem = d.parent.name
        w = wins.get(stem)
        if not w:
            continue
        js = json.loads(d.read_text(encoding="utf-8"))
        ss = js["shots"]
        for i, s in enumerate(ss):
            kf = d.parent / "keyframes" / f"{s['idx']:04d}.jpg"
            if not kf.exists():
                continue
            shots.append(dict(s, video=w["id"], win=w["k"], stem=stem, kf=str(kf), t=round(w["start"] + s["start"], 2),
                              edge_cut=(i == 0 or i == len(ss) - 1)))     # cut by the window: its length is not real
    return shots, wins


# ---------------------------------------------------------------- pixels
def active(img):
    """the picture without black bars (pillarbox / letterbox)"""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cols, rows = np.where(g.mean(axis=0) > 14)[0], np.where(g.mean(axis=1) > 14)[0]
    if len(cols) < g.shape[1] * 0.3 or len(rows) < g.shape[0] * 0.3:
        return img
    return img[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]


def pixel_feats(img):
    g = cv2.cvtColor(active(img), cv2.COLOR_BGR2GRAY)
    std = cv2.blur((g.astype(np.float32) - cv2.blur(g.astype(np.float32), (5, 5))) ** 2, (5, 5))
    flat = float((std < 4).mean())                                    # share of the frame in flat colour areas
    edges = float((cv2.Canny(g, 80, 160) > 0).mean())
    return flat, edges


def layout_vec(img):
    """coarse colour layout: 4x7 Lab means, so two cards with the same layout and colours land close"""
    lab = cv2.cvtColor(cv2.resize(img, (7, 4), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
    v = (lab - 128.0).reshape(-1) / 128.0
    return v / (np.linalg.norm(v) + 1e-6)


# ---------------------------------------------------------------- SigLIP
def _feat(o):
    """newer transformers return an output object instead of the embedding tensor"""
    return o if hasattr(o, "norm") else (getattr(o, "pooler_output", None) if getattr(o, "pooler_output", None) is not None
                                         else o[0])


def _key(path):
    """cache key: the file and its time, so a re-run of analyze.py (new keyframes, same names) is not mixed up"""
    return f"{path}|{int(Path(path).stat().st_mtime)}"


def device():
    """where the picture model runs: "cuda" (NVIDIA), "mps" (Mac), else "cpu" """
    try:
        import torch
    except ImportError:
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    mps = getattr(torch.backends, "mps", None)
    return "mps" if mps and mps.is_available() else "cpu"


def _model():
    import subject_check
    m = subject_check._load()
    if m is None:
        sys.exit("style_devices needs torch + transformers (pip install torch transformers)")
    return m, subject_check._M["p"]


def embed_pictures(batches, dev=None):
    """unit SigLIP embeddings (numpy) of each batch of PIL pictures, on the graphics card when there is one. The model goes back
    to the processor at the end: the other checks of the skill use it there"""
    import torch
    m, proc = _model()
    dev = dev or device()
    try:
        m.to(dev)
        for ims in batches:
            x = proc(images=ims, return_tensors="pt")
            with torch.no_grad():
                try:
                    I = _feat(m.get_image_features(**{k: v.to(dev) for k, v in x.items()}))
                except RuntimeError as e:                     # the card is full (a render runs on it): the processor goes on
                    if dev == "cpu":
                        raise
                    print(f"  {dev}: {str(e).splitlines()[0][:80]}: the processor goes on", flush=True)
                    dev = "cpu"
                    m.to(dev)
                    I = _feat(m.get_image_features(**x))
            yield (I / I.norm(dim=-1, keepdim=True)).float().cpu().numpy()
    finally:
        m.to("cpu")


def _save_cache(cache, known):
    tmp = Path(f"{cache}.{os.getpid()}.tmp.npz")
    np.savez(tmp, paths=np.array(list(known)), embs=np.stack(list(known.values())))
    tmp.replace(cache)


def pictures(paths, cache=None, seconds=None, least=200):
    """{path: embedding}. Each picture is read once; the cache is saved every 200 pictures, so a run that was stopped goes on
    where it was. seconds: no new batch after that long (but `least` pictures at least), in the order given"""
    from PIL import Image
    known = {}
    if cache and Path(cache).exists():
        try:
            with np.load(cache, allow_pickle=True) as z:      # closed again: Windows cannot replace an open file
                known = dict(zip(z["paths"].tolist(), z["embs"]))
        except (OSError, ValueError, KeyError):
            pass
    paths = list(dict.fromkeys(paths))
    todo = [p for p in paths if _key(p) not in known]
    if todo:
        dev, t0, said, n = device(), time.time(), 0, 0
        if dev == "cpu" and shutil.which("nvidia-smi"):
            print("  note: there is an NVIDIA card here, but the installed torch only knows the processor (much slower for this "
                  "step). The CUDA build of torch: https://pytorch.org/get-started/locally/", flush=True)
        print(f"  picture model: {len(todo)} pictures on {'the processor' if dev == 'cpu' else dev}"
              + (f", {seconds:.0f} s at most" if seconds else ""), flush=True)
        size = 16 if dev == "cpu" else 64
        parts = [todo[i:i + size] for i in range(0, len(todo), size)]

        def load():
            nonlocal t0
            for k, part in enumerate(parts):
                if k == 1:
                    t0 = time.time()                          # the first batch waits for the model
                if seconds and n >= least and time.time() - t0 > seconds:
                    return
                yield [Image.open(p).convert("RGB") for p in part]
        for part, I in zip(parts, embed_pictures(load(), dev)):
            known.update(zip([_key(p) for p in part], I))
            n += len(part)
            if n - said >= 200 or n == len(todo):
                said, el = n, time.time() - t0
                if cache:
                    _save_cache(cache, known)
                print(f"  picture model: {n}/{len(todo)}, {el:.0f} s", flush=True)
        if cache and n != said:
            _save_cache(cache, known)
    return {p: known[_key(p)] for p in paths if _key(p) in known}


def text_side(texts):
    """(unit text embeddings, scale, bias) of the same model"""
    import torch
    m, proc = _model()
    with torch.no_grad():
        T = _feat(m.get_text_features(**proc(text=texts, padding="max_length", return_tensors="pt")))
        return (T / T.norm(dim=-1, keepdim=True)).numpy(), float(m.logit_scale.exp()), float(m.logit_bias)


def siglip(paths, texts, cache=None):
    """(image embeddings, logits vs texts); image embeddings are cached per keyframe file between runs"""
    known = pictures(paths, cache)
    T, scale, bias = text_side(texts)
    E = np.stack([known[p] for p in paths])
    return E, E @ T.T * scale + bias


def classify(shots):
    texts, owner = [], []
    for k, ps in KINDS.items():
        for p in ps:
            texts.append(p)
            owner.append(k)
    emb, lg = siglip([s["kf"] for s in shots], texts, cache=CACHE.get("path"))
    owner = np.array(owner)
    for s, e, l in zip(shots, emb, lg):
        img = cv2.imread(s["kf"])
        flat, edges = pixel_feats(img)
        pr = np.exp(l - l.max())
        pr /= pr.sum()
        p = {k: float(pr[owner == k].sum()) for k in KINDS}
        best_prompt = texts[int(np.argmax(np.where(owner == "graphic", l, -1e9)))]
        kind = max(p, key=p.get)
        # SigLIP is reliable on graphics when it is sure (>= 0.7); below, a graphic also needs flat colour areas WITH
        # sharp edges (a blurry or dark photo is flat too, but has no edges)
        if p["graphic"] >= 0.7 or (p["graphic"] >= 0.4 and flat >= 0.45 and edges >= 0.03):
            kind = "graphic"
        elif kind == "graphic":
            kind = "footage" if p["footage"] >= p["drawn"] else "drawn"
        if kind == "talking_head" and (s.get("face_area") or 0) < 0.02:
            kind = "footage"                                          # people on screen, nobody facing the camera big
        if float(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean()) < 22:
            kind = "black"                                            # a fade / black frame, not a look
        s.update(kind=kind, p={k: round(v, 3) for k, v in p.items()}, flat=round(flat, 3), edges=round(edges, 4),
                 graphic_kind=best_prompt if kind == "graphic" else None)
        s["_emb"] = e
        s["_lay"] = layout_vec(img)


# ---------------------------------------------------------------- clustering (average linkage, numpy only)
def avg_linkage(X, thr):
    n = len(X)
    if n == 0:
        return []
    D = 1 - X @ X.T
    np.fill_diagonal(D, np.inf)
    size = np.ones(n)
    alive = np.ones(n, bool)
    members = [[i] for i in range(n)]
    while True:
        sub = np.where(alive[:, None] & alive[None, :], D, np.inf)
        i, j = np.unravel_index(np.argmin(sub), sub.shape)
        if not np.isfinite(sub[i, j]) or sub[i, j] > thr:
            break
        nd = (D[i] * size[i] + D[j] * size[j]) / (size[i] + size[j])
        D[i, :], D[:, i] = nd, nd
        D[i, i] = np.inf
        D[j, :], D[:, j] = np.inf, np.inf
        size[i] += size[j]
        alive[j] = False
        members[i] += members[j]
        members[j] = []
    return [m for m in members if m]


# ---------------------------------------------------------------- montages
def montage(items, path, title, cols=4, w=360):
    tiles = []
    for s in items[:12]:
        im = cv2.imread(s["kf"])
        im = cv2.resize(im, (w, int(im.shape[0] * w / im.shape[1])))
        lab = f"{s['video']} {int(s['t'] // 60)}:{s['t'] % 60:04.1f} {s['dur']:.1f}s"
        cv2.rectangle(im, (0, 0), (w, 20), (0, 0, 0), -1)
        cv2.putText(im, lab, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
        if s.get("_box"):
            x0, y0, x1, y1 = s["_box"]
            hh = im.shape[0]
            cv2.rectangle(im, (int(x0 * w), int(y0 * hh)), (int(x1 * w), int(y1 * hh)), (0, 255, 255), 2)
        tiles.append(im)
    h = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in tiles]
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    grid = np.vstack([np.hstack(tiles[r * cols:(r + 1) * cols]) for r in range(len(tiles) // cols)])
    head = np.zeros((34, grid.shape[1], 3), np.uint8)
    cv2.putText(head, title[:110], (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), np.vstack([head, grid]), [cv2.IMWRITE_JPEG_QUALITY, 85])


# ---------------------------------------------------------------- colours
def hexc(bgr):
    return "#%02x%02x%02x" % (int(bgr[2]), int(bgr[1]), int(bgr[0]))


def colours(shots, nvid, req):
    by_vid = defaultdict(list)
    bgs = []
    for s in shots:
        im = cv2.resize(cv2.imread(s["kf"]), (160, 90), interpolation=cv2.INTER_AREA)
        by_vid[s["video"]].append(im.reshape(-1, 3))
        q = (im // 16).reshape(-1, 3)
        vals, cnt = np.unique(q, axis=0, return_counts=True)
        bgs.append(vals[np.argmax(cnt)] * 16 + 8)
    acc = []                                  # (lab, video) of each accent cluster centre
    for vid, px in by_vid.items():
        px = np.concatenate(px).astype(np.float32)
        lab = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
        chroma = np.hypot(lab[:, 1] - 128, lab[:, 2] - 128)
        sel = px[chroma > 30]
        if len(sel) < 200:
            continue
        k = min(5, len(sel) // 100)
        _, lbl, cen = cv2.kmeans(sel, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1), 3,
                                 cv2.KMEANS_PP_CENTERS)
        share = np.bincount(lbl.ravel(), minlength=k) / len(px)
        for c, sh in zip(cen, share):
            if sh >= 0.003:
                acc.append((c, vid, float(sh)))
    groups = []                                # merge accents across videos (RGB distance < 40)
    for c, vid, sh in acc:
        for g in groups:
            if np.linalg.norm(g["c"] - c) < 40:
                g["vids"].add(vid)
                g["share"] += sh
                break
        else:
            groups.append({"c": c, "vids": {vid}, "share": sh})
    accents = [{"hex": hexc(g["c"]), "videos": len(g["vids"]), "share": round(g["share"] / max(1, nvid), 4)}
               for g in groups if len(g["vids"]) >= req]
    accents.sort(key=lambda a: -a["share"])
    bg = Counter(hexc(b) for b in bgs).most_common(4)
    return {"accents": accents[:8], "common_backgrounds": [{"hex": h, "shots": n} for h, n in bg]}


# ---------------------------------------------------------------- text on footage
def _frame(cap, t):
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, f = cap.read()
    return cv2.cvtColor(cv2.resize(f, (480, int(f.shape[0] * 480 / f.shape[1]))), cv2.COLOR_BGR2GRAY) if ok else None


def added_text(reap, s, boxes):
    """keep the boxes that stay still on screen while the picture behind them moves (added in the edit); a sign or a
    screen filmed by the camera moves with the picture. Shots whose picture does not move cannot tell: dropped."""
    if s["dur"] < 0.8:
        return []
    cap = cv2.VideoCapture(str(reap / "windows" / f"{s['stem']}.mp4"))
    span = min(0.6, s["dur"] / 3)
    mid = (s["start"] + s["end"]) / 2
    a, b = _frame(cap, mid - span / 2), _frame(cap, mid + span / 2)
    cap.release()
    if a is None or b is None:
        return []
    d = cv2.absdiff(a, b).astype(np.float32)
    H, W = d.shape
    mask = np.zeros_like(d, bool)
    for bx in boxes:
        mask[int(bx[1] * H):int(bx[3] * H) + 1, int(bx[0] * W):int(bx[2] * W) + 1] = True
    outside = float(d[~mask].mean()) if (~mask).any() else 0.0
    if outside < 6:
        return []
    keep = []
    for bx in boxes:
        inside = float(d[int(bx[1] * H):int(bx[3] * H) + 1, int(bx[0] * W):int(bx[2] * W) + 1].mean())
        if inside < 0.35 * outside and inside < 5:
            keep.append(bx)
    return keep


def text_devices(shots, nvid, req, outdir, reap):
    try:
        from ocr_compat import RapidOCR
    except ImportError:
        return []
    ocr = RapidOCR()
    cpath = reap / "_ocr_cache.json"
    cache = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {}
    hits, new = [], 0
    for n, s in enumerate(shots):
        ck = _key(s["kf"])
        if ck not in cache:
            im = cv2.imread(s["kf"])
            H, W = im.shape[:2]
            res, _ = ocr(im, use_cls=False)
            found = []
            for box, txt, conf in res or []:
                xs, ys = [p[0] for p in box], [p[1] for p in box]
                found.append([min(xs) / W, min(ys) / H, max(xs) / W, max(ys) / H, txt, float(conf)])
            cache[ck] = found
            new += 1
            if new % 50 == 0:
                cpath.write_text(json.dumps(cache), encoding="utf-8")
                print(f"  ocr {n + 1}/{len(shots)}", flush=True)
        bs = [h for h in cache[ck] if h[5] >= 0.6 and len(h[4].strip()) >= 2 and h[3] - h[1] >= TEXT_MIN_H]
        if not bs:
            continue
        still = added_text(reap, s, [h[:4] for h in bs])
        for h in bs:
            if h[:4] in still:
                hits.append({"s": s, "box": tuple(h[:4]), "text": h[4]})
    cpath.write_text(json.dumps(cache), encoding="utf-8")
    # group by place: a 3x3 grid cell of the box centre + its height class
    groups = defaultdict(list)
    for h in hits:
        x0, y0, x1, y1 = h["box"]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hc = "small" if y1 - y0 < 0.05 else "large"
        key = (["left", "centre", "right"][min(2, int(cx * 3))], ["top", "middle", "bottom"][min(2, int(cy * 3))], hc)
        groups[key].append(h)
    out = []
    for key, hs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        vids = {h["s"]["video"] for h in hs}
        shots_in = {id(h["s"]) for h in hs}
        if len(vids) < req or len(shots_in) < 3:
            continue
        tid = f"T{len(out) + 1:02d}"
        items, seen = [], set()
        for h in hs:
            if id(h["s"]) in seen:
                continue
            seen.add(id(h["s"]))
            items.append(dict(h["s"], _box=h["box"]))
        montage(items, outdir / f"{tid}.jpg", f"{tid} text {' '.join(key)} - {len(seen)} footage shots in {len(vids)} videos")
        hgt = [h["box"][3] - h["box"][1] for h in hs]
        out.append({"id": tid, "place": " ".join(key[:2]), "size": key[2], "shots": len(seen), "videos": len(vids),
                    "text_height": round(float(np.median(hgt)), 3), "examples": [h["text"] for h in hs[:6]],
                    "montage": f"devices/{tid}.jpg"})
    return out


# ---------------------------------------------------------------- main
def by_pixels(shots):
    """without the picture model: a graphic is a frame of flat colour areas with sharp edges. Good enough for the colours only"""
    for s in shots:
        flat, edges = pixel_feats(cv2.imread(s["kf"]))
        s.update(kind="graphic" if flat >= 0.45 and edges >= 0.03 else "footage", flat=round(flat, 3), edges=round(edges, 4), graphic_kind=None)


def run(reap, force=False):
    reap = Path(reap)
    light = not force and device() == "cpu" and (reap / "inventory" / "inventory.json").exists()
    shots, wins = load(reap)
    CACHE["path"] = str(reap / "_siglip_cache.npz")
    if not shots:
        sys.exit("no analysed windows: run reap_channel.py analyze first")
    vids = sorted({s["video"] for s in shots})
    nvid, req = len(vids), need(len({s["video"] for s in shots}))
    studied_min = sum(w["len"] for w in wins.values()) / 60
    print(f"{len(shots)} shots from {nvid} videos ({studied_min:.1f} min); a device must repeat in {req} videos")
    if light:
        print("devices: SKIPPED the picture model and the OCR (no graphics card, and the inventory has grouped the same looks: label "
              "those groups). Pace, camera and colours are measured. `channel devices --force` runs all of it.", flush=True)
        by_pixels(shots)
    else:
        classify(shots)
    outdir = reap / "devices"
    outdir.mkdir(exist_ok=True)
    for f in outdir.glob("*.jpg"):
        f.unlink()

    # pace (shots cut by a window edge are left out of the lengths)
    real = [s for s in shots if not s["edge_cut"]]
    durs = np.array([s["dur"] for s in real]) if real else np.array([0.0])
    hook = np.array([s["dur"] for s in real if s["win"] == 0 and s["t"] < 60]) if real else np.array([])
    kinds = Counter(s["kind"] for s in shots)
    tk = defaultdict(float)
    for s in shots:
        tk[s["kind"]] += s["dur"]
    tot = sum(tk.values()) or 1
    pace = {"shots": len(shots), "median_shot_s": round(float(np.median(durs)), 2),
            "p10_s": round(float(np.percentile(durs, 10)), 2), "p90_s": round(float(np.percentile(durs, 90)), 2),
            "cuts_per_min": round(len(shots) / max(0.1, studied_min), 1),
            "hook_median_shot_s": round(float(np.median(hook)), 2) if len(hook) else None,
            "median_by_kind_s": {k: round(float(np.median([s["dur"] for s in real if s["kind"] == k])), 2)
                                 for k in kinds if any(s["kind"] == k for s in real)}}
    mix = {k: {"shots": kinds[k], "time_share": round(tk[k] / tot, 3)} for k in kinds}
    moves = Counter(s.get("move", "?") for s in shots if s["kind"] == "footage")
    nf = sum(moves.values()) or 1
    footage_moves = {k: round(v / nf, 3) for k, v in moves.most_common()}

    # graphic devices
    gs = [s for s in shots if s["kind"] == "graphic"]
    devs = []
    if light:
        mix, pace["median_by_kind_s"] = {}, {}
        moves = Counter(s.get("move", "?") for s in shots)
        footage_moves = {k: round(v / len(shots), 3) for k, v in moves.most_common()}
    elif gs:
        X = np.stack([s["_emb"] for s in gs])          # SigLIP alone groups better than with the colour layout
        X /= np.linalg.norm(X, axis=1, keepdims=True)
        cl = sorted(avg_linkage(X, CLUSTER_DIST), key=len, reverse=True)
        gtime = sum(s["dur"] for s in gs) or 1
        rest = []
        for m in cl:
            items = [gs[i] for i in m]
            v = {s["video"] for s in items}
            if len(v) < req or len(items) < 2:
                rest += items
                continue
            did = f"D{len(devs) + 1:02d}"
            items.sort(key=lambda s: (s["video"], s["t"]))
            pick, byv = [], defaultdict(list)                 # spread the examples over the videos
            for s in items:
                byv[s["video"]].append(s)
            while len(pick) < 12 and any(byv.values()):
                for vv in list(byv):
                    if byv[vv]:
                        pick.append(byv[vv].pop(0))
            label = Counter(s["graphic_kind"] for s in items).most_common(1)[0][0]
            t = sum(s["dur"] for s in items)
            montage(pick, outdir / f"{did}.jpg", f"{did} '{label}' - {len(items)} shots in {len(v)}/{nvid} videos, "
                                                  f"median {np.median([s['dur'] for s in items]):.1f}s")
            devs.append({"id": did, "looks_like": label, "shots": len(items), "videos": len(v),
                         "per_min": round(len(items) / studied_min, 2), "share_of_graphic_time": round(t / gtime, 3),
                         "median_dur_s": round(float(np.median([s["dur"] for s in items])), 2),
                         "moves": dict(Counter(s.get("move", "?") for s in items).most_common(3)),
                         "class": ("base layer" if t / gtime > 0.35 else "recurring"),
                         "montage": f"devices/{did}.jpg",
                         "examples": [{"video": s["video"], "t": s["t"], "dur": s["dur"]} for s in pick[:6]]})
        if rest:
            rest.sort(key=lambda s: (s["video"], s["t"]))
            montage(rest[:12], outdir / "one_offs.jpg", f"graphic shots that do not repeat across videos ({len(rest)})")

    footage = [s for s in shots if s["kind"] in ("footage", "talking_head")]
    if not light:
        print("  text on footage (OCR)", flush=True)
    texts = [] if light else text_devices(footage, nvid, req, outdir, reap)
    print("  colours", flush=True)
    col = colours(gs, nvid, req) if gs else {}

    for k in ("talking_head", "drawn", "black"):
        ks = [s for s in shots if s["kind"] == k]
        if ks:
            montage(sorted(ks, key=lambda s: (s["video"], s["t"]))[:12], outdir / f"kind_{k}.jpg",
                    f"shots read as {k} ({len(ks)})")

    rep = {"videos": vids, "studied_min": round(studied_min, 1), "need_videos": req, "pace": pace, "mix": mix,
           "footage_moves": footage_moves, "graphic_devices": devs, "text_devices": texts, "colours": col,
           **({"skipped": "picture model and OCR: no graphics card, the inventory holds the looks"} if light else {}),
           "shots": [{k: v for k, v in s.items() if not k.startswith("_")} for s in shots]}
    (reap / "style_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    write_md(reap, rep)
    print(f"done: {len(devs)} graphic devices, {len(texts)} text devices -> {reap / 'REPORT.md'}")


def write_md(reap, r):
    p = r["pace"]
    L = [f"# Style report ({len(r['videos'])} videos, {r['studied_min']} min studied)", "",
         "Numbers are measured on the windows; every device below must be checked on its montage before it goes in STYLE.md.",
         *(["", "NOT measured here (no graphics card): shot kinds, graphic devices, text on footage. Take them from the inventory."] if r.get("skipped") else []),
         "", "## Pace",
         f"- median shot {p['median_shot_s']} s (p10 {p['p10_s']} / p90 {p['p90_s']}), {p['cuts_per_min']} cuts/min",
         f"- hook (first minute): median shot {p['hook_median_shot_s']} s",
         f"- median by kind: " + ", ".join(f"{k} {v} s" for k, v in p["median_by_kind_s"].items()), "",
         "## Shot mix (share of screen time)"]
    L += [f"- {k}: {v['time_share'] * 100:.0f} % ({v['shots']} shots)" for k, v in
          sorted(r["mix"].items(), key=lambda kv: -kv[1]["time_share"])]
    L += ["", "## Camera on footage", "- " + ", ".join(f"{k} {v * 100:.0f} %" for k, v in r["footage_moves"].items()), "",
          f"## Graphic devices (seen in >= {r['need_videos']} videos)"]
    for d in r["graphic_devices"]:
        L.append(f"- **{d['id']}** looks like *{d['looks_like']}*: {d['shots']} shots in {d['videos']} videos, "
                 f"{d['per_min']}/min, median {d['median_dur_s']} s, {d['class']} - `{d['montage']}`")
    if not r["graphic_devices"]:
        L.append("- none repeats across videos (see devices/one_offs.jpg)")
    L += ["", "## Text on footage"]
    for t in r["text_devices"]:
        L.append(f"- **{t['id']}** {t['place']} ({t['size']}, height {t['text_height']}): {t['shots']} shots in "
                 f"{t['videos']} videos, e.g. {', '.join(repr(x) for x in t['examples'][:3])} - `{t['montage']}`")
    if not r["text_devices"]:
        L.append("- none that repeats")
    c = r.get("colours") or {}
    L += ["", "## Colours of the graphics",
          "- accents: " + (", ".join(f"{a['hex']} ({a['videos']} videos)" for a in c.get("accents", [])) or "none"),
          "- usual backgrounds: " + ", ".join(f"{b['hex']}" for b in c.get("common_backgrounds", [])), ""]
    (reap / "REPORT.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run(sys.argv[1], "--force" in sys.argv)
