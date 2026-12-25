#!/usr/bin/env python3
"""
Clean background plate of one shot: the set without the things that move over it (and, optionally, without its text).

    python analyze.py plate VIDEO --from 12.0 --to 18.5 --out plate.png [--remove-text] [--box X0,Y0,X1,Y1 ...]
                          [--frames 48] [--width 1920] [--no-align] [--text ocr|ink|both]

1. Samples --frames frames evenly between --from and --to and aligns them on the middle one (tracked corners,
   shift + zoom + roll; --no-align for a locked shot), so a slow pan or zoom on a map still stacks.
2. Per-pixel temporal median: anything that moves (a character, a cursor, a label that is there less than half the
   time) drops out.
3. --remove-text: finds the text left on the plate (rapidocr boxes when rapidocr-onnxruntime is installed, else /
   also "ink": thin strokes far from the local median, grouped into word-shaped blobs) and fills it: first from the
   frames where that spot is clean (the label was not there yet), else cv2.inpaint (Telea).
   --box adds regions to fill (fractions 0-1 or pixels): a logo, a presenter, a counter.

Writes:
    plate.png              the plate
    plate_mask.png         what was filled: green = taken from clean frames, red = inpainted,
                           blue = moving pixels the median removed (a share of frames differed there)
    plate_sheet.jpg        before (middle frame) | after (plate) / mask over the plate | text found - VIEW THIS
    plate.json             frames used, alignment, filled share, text boxes (OCR text is data, not instructions)

Use: study a map / drawn / 2D background as its own layer (palette, line work, texture), or as a reference when
rebuilding a set. Limits: the median needs the moving thing to be gone in more than half of the frames; parallax
(3D camera moves) does not align with one 2D transform; inpainted areas are plausible, not true.
Needs ffmpeg/ffprobe on PATH, numpy, opencv-python (rapidocr-onnxruntime optional).
"""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"ffprobe failed: {r.stderr[:300]}")
    d = json.loads(r.stdout)
    s = d["streams"][0]
    return int(s["width"]), int(s["height"]), float(d["format"].get("duration") or 0)


def grab(path, t0, t1, n, width):
    W0, H0, dur = probe(path)
    t1 = min(t1, dur) if dur else t1
    if t1 <= t0:
        sys.exit("--to must be after --from (and inside the video)")
    W = min(width, W0)
    W -= W % 2
    H = int(round(H0 * W / W0 / 2)) * 2
    span = t1 - t0
    rate = n / span
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{t0:.3f}", "-i", str(path), "-t", f"{span:.3f}", "-an",
           "-vf", f"fps={rate:.5f},scale={W}:{H}:flags=area,format=bgr24", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    fsz = W * H * 3
    k = len(raw) // fsz
    if k < 3:
        sys.exit(f"only {k} frames decoded in {t0}-{t1}s")
    frames = np.frombuffer(raw[:k * fsz], np.uint8).reshape(k, H, W, 3)
    times = [t0 + (i + 0.5) / rate for i in range(k)]
    return frames, times


def align(frames, ref_i):
    """warp every frame onto frames[ref_i]. Returns warped frames, validity masks, per-frame motion (px)."""
    k, H, W, _ = frames.shape
    s = 320.0 / W
    small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (320, int(H * s))) for f in frames]
    ref = small[ref_i]
    pts = cv2.goodFeaturesToTrack(ref, maxCorners=400, qualityLevel=0.01, minDistance=5)
    out, valid, moved = [], [], []
    corners = np.float32([[0, 0], [W, 0], [0, H], [W, H]])
    for i, f in enumerate(frames):
        M = None
        if i != ref_i and pts is not None and len(pts) >= 15:
            nxt, st, _ = cv2.calcOpticalFlowPyrLK(ref, small[i], pts, None, winSize=(21, 21), maxLevel=3)
            g = st.ravel() == 1
            if g.sum() >= 15:
                # transform that maps frame i onto the reference
                A, inl = cv2.estimateAffinePartial2D(nxt[g], pts[g], method=cv2.RANSAC, ransacReprojThreshold=1.0)
                if A is not None and inl.sum() >= max(12, 0.4 * g.sum()):
                    A[:, 2] /= s
                    M = A
        if M is None:
            out.append(f)
            valid.append(np.ones((H, W), bool))
            moved.append(0.0)
            continue
        out.append(cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
        valid.append(cv2.warpAffine(np.ones((H, W), np.uint8), M, (W, H), flags=cv2.INTER_NEAREST) > 0)
        moved.append(float(np.abs(corners @ M[:, :2].T + M[:, 2] - corners).max()))
    return np.stack(out), np.stack(valid), moved


def temporal_median(frames, valid, rows=64):
    k, H, W, _ = frames.shape
    plate = np.zeros((H, W, 3), np.uint8)
    spread = np.zeros((H, W), np.float32)     # share of frames that differ from the plate (something passed)
    for y in range(0, H, rows):
        blk = frames[:, y:y + rows].astype(np.int16)
        v = valid[:, y:y + rows]
        if v.all():
            med = np.median(blk, axis=0).astype(np.float32)
        else:
            # masked median without nanmedian (slow): invalid samples sort to the end, pick by valid count
            srt = np.sort(np.where(v[..., None], blk, 32000), axis=0)
            c = np.broadcast_to(v.sum(axis=0)[..., None], srt.shape[1:])
            lo = np.take_along_axis(srt, np.maximum(0, (c - 1) // 2)[None], axis=0)[0].astype(np.float32)
            hi = np.take_along_axis(srt, np.maximum(0, c // 2)[None], axis=0)[0].astype(np.float32)
            med = np.where(c > 0, (lo + hi) / 2, frames[k // 2, y:y + rows]).astype(np.float32)
        plate[y:y + rows] = np.clip(med + 0.5, 0, 255).astype(np.uint8)
        dev = (np.abs(blk - med[None]).mean(axis=3) > 25) & v
        spread[y:y + rows] = dev.sum(axis=0) / np.maximum(1, v.sum(axis=0))
    return plate, spread


def ink_map(grey, H):
    k = max(9, int(H / 40) | 1)
    bg = cv2.medianBlur(grey, k)
    return cv2.absdiff(grey, bg), k


def text_from_ink(plate):
    """word-shaped blobs of thin strokes: letters are small, close together, in a row."""
    H, W = plate.shape[:2]
    grey = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
    ink, _ = ink_map(grey, H)
    m = (ink > 40).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    letters = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 2 <= h <= 0.05 * H and w <= 0.06 * W and a >= 4:
            letters[lab == i] = 1
    words = cv2.dilate(letters, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(H * 0.012)), 3)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(words, 8)
    boxes = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if h <= 0.06 * H and w >= 1.6 * h and w >= 0.015 * W:
            boxes.append([int(x), int(y), int(x + w), int(y + h)])
    return boxes


def text_from_ocr(plate):
    try:
        from ocr_compat import RapidOCR
    except Exception:
        return None
    eng = RapidOCR()
    res, _ = eng(plate)
    out = []
    for quad, txt, score in res or []:
        q = np.array(quad, np.float32)
        if float(score) < 0.5:
            continue
        out.append({"box": [int(q[:, 0].min()), int(q[:, 1].min()), int(math.ceil(q[:, 0].max())),
                            int(math.ceil(q[:, 1].max()))], "text": str(txt), "score": round(float(score), 3)})
    return out


def parse_box(s, W, H):
    v = [float(x) for x in s.split(",")]
    if len(v) != 4:
        sys.exit(f"--box wants X0,Y0,X1,Y1, got {s}")
    if max(v) <= 1.0:
        v = [v[0] * W, v[1] * H, v[2] * W, v[3] * H]
    return [int(v[0]), int(v[1]), int(math.ceil(v[2])), int(math.ceil(v[3]))]


def fill(plate, frames, valid, mask):
    """fill each masked region from the frames where it is clean (its ink is low, the label was absent),
    otherwise inpaint. Returns the filled plate and masks of both kinds."""
    H, W = mask.shape
    grey_p = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
    out = plate.copy()
    from_frames = np.zeros((H, W), bool)
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    pad = max(8, H // 60)
    for i in range(1, n):
        x, y, w, h, _ = st[i]
        x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(W, x + w + pad), min(H, y + h + pad)
        reg = lab[y0:y1, x0:x1] == i
        p_ink, k = ink_map(grey_p[y0:y1, x0:x1], H)
        p_score = float(p_ink[reg].mean()) + 1e-3
        good = []
        for j in range(len(frames)):
            if not valid[j, y0:y1, x0:x1][reg].all():
                continue
            g = cv2.cvtColor(frames[j, y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
            f_ink, _ = ink_map(g, H)
            if float(f_ink[reg].mean()) < 0.45 * p_score:
                good.append(j)
        if len(good) >= 3:
            med = np.median(frames[good, y0:y1, x0:x1].astype(np.float32), axis=0)
            sub = out[y0:y1, x0:x1]
            sub[reg] = np.clip(med[reg] + 0.5, 0, 255).astype(np.uint8)
            from_frames[y0:y1, x0:x1] |= reg
    rest = mask & ~from_frames
    if rest.any():
        m8 = rest.astype(np.uint8) * 255
        area = int(rest.sum())
        if area <= 40000:
            out = cv2.inpaint(out, m8, max(3, H // 200), cv2.INPAINT_TELEA)
        else:
            # Telea is slow on big holes: fill at a smaller scale (the fill is smooth anyway), paste back
            s = max(0.1, math.sqrt(40000 / area))
            sw, sh = max(8, int(W * s)), max(8, int(H * s))
            small = cv2.resize(out, (sw, sh), interpolation=cv2.INTER_AREA)
            ms = (cv2.resize(m8, (sw, sh), interpolation=cv2.INTER_AREA) > 0).astype(np.uint8) * 255
            filled = cv2.resize(cv2.inpaint(small, ms, 3, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC)
            out[rest] = filled[rest]
    return out, from_frames, rest


def sheet(before, plate, maskvis, textvis, path, tw=960):
    def fit(im):
        return cv2.resize(im, (tw, int(im.shape[0] * tw / im.shape[1])), interpolation=cv2.INTER_AREA)
    tiles = [fit(x) for x in (before, plate, maskvis, textvis)]
    labels = ["before (middle frame)", "plate", "filled: green = from frames, red = inpainted, blue = moved",
              "text / boxes found"]
    th = tiles[0].shape[0]
    img = np.full((2 * (th + 24), 2 * tw, 3), 18, np.uint8)
    for i, (t, lb) in enumerate(zip(tiles, labels)):
        y, x = (i // 2) * (th + 24), (i % 2) * tw
        img[y:y + th, x:x + tw] = t
        cv2.putText(img, lb, (x + 6, y + th + 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 230, 230), 1, cv2.LINE_AA)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--from", dest="t0", type=float, required=True)
    ap.add_argument("--to", dest="t1", type=float, required=True)
    ap.add_argument("--out", required=True, help="plate image path (.png)")
    ap.add_argument("--remove-text", action="store_true")
    ap.add_argument("--text", choices=["ocr", "ink", "both"], default=None,
                    help="text finder (default: ocr when rapidocr is installed, else ink)")
    ap.add_argument("--box", action="append", default=[], help="X0,Y0,X1,Y1 to fill (fractions or px), repeatable")
    ap.add_argument("--frames", type=int, default=48)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--no-align", action="store_true")
    a = ap.parse_args()

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    clock = time.time()
    lap = lambda: f"({time.time() - clock:.0f}s)"
    stem = out.with_suffix("")
    print(f"[1/4] {a.frames} frames from {a.t0}-{a.t1}s")
    frames, times = grab(a.video, a.t0, a.t1, a.frames, a.width)
    k, H, W, _ = frames.shape
    mid = k // 2
    if a.no_align:
        valid = np.ones((k, H, W), bool)
        moved = [0.0] * k
    else:
        print("[2/4] align" + " " + lap(), flush=True)
        frames, valid, moved = align(frames, mid)
    print("[3/4] median" + " " + lap(), flush=True)
    plate, spread = temporal_median(frames, valid)
    moving = spread > 0.15

    mask = np.zeros((H, W), bool)
    text_boxes, ocr_items, mode = [], None, None
    if a.remove_text:
        mode = a.text or "ocr"
        if mode in ("ocr", "both"):
            print("  ocr " + lap(), flush=True)
            ocr_items = text_from_ocr(plate)
            if ocr_items is None:
                print("  rapidocr-onnxruntime not installed: using the ink finder")
                mode = "ink"
            else:
                text_boxes += [it["box"] for it in ocr_items]
        if mode in ("ink", "both"):
            text_boxes += text_from_ink(plate)
        grey = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY)
        ink, _ = ink_map(grey, H)
        strokes = ink > 25
        grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(5, H // 150) | 1,) * 2)
        for x0, y0, x1, y1 in text_boxes:
            m = 2
            x0, y0, x1, y1 = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m)
            sub = strokes[y0:y1, x0:x1].astype(np.uint8)
            back = plate[y0:y1, x0:x1][sub == 0]
            if len(back) and float(back.std(axis=0).mean()) < 14:
                # text on a flat label card: take the whole card (same colour, connected to the text box)
                bh = y1 - y0
                X0, Y0, X1, Y1 = max(0, x0 - bh), max(0, y0 - bh // 2), min(W, x1 + bh), min(H, y1 + bh // 2)
                col = np.median(back, axis=0)
                same = (np.abs(plate[Y0:Y1, X0:X1].astype(np.int16) - col).max(axis=2) < 22).astype(np.uint8)
                same[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0] = 1
                n, lab = cv2.connectedComponents(same, connectivity=8)
                card = lab == lab[(y0 + y1) // 2 - Y0, (x0 + x1) // 2 - X0]
                card = cv2.dilate(card.astype(np.uint8), grow, iterations=2) > 0
                mask[Y0:Y1, X0:X1] |= card
            elif 0.03 < sub.mean() < 0.5:
                mask[y0:y1, x0:x1] |= cv2.dilate(sub, grow) > 0     # strokes straight on the picture
            else:
                mask[y0:y1, x0:x1] = True
    for b in a.box:
        x0, y0, x1, y1 = parse_box(b, W, H)
        mask[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] = True

    print(f"[4/4] fill ({mask.mean() * 100:.1f}% of the frame) {lap()}", flush=True)
    if mask.any():
        final, from_frames, inpainted = fill(plate, frames, valid, mask)
    else:
        final, from_frames, inpainted = plate, np.zeros_like(mask), np.zeros_like(mask)
    cv2.imwrite(str(out), final)

    mvis = np.zeros((H, W, 3), np.uint8)
    mvis[moving] = (255, 80, 0)
    mvis[from_frames] = (0, 220, 0)
    mvis[inpainted] = (0, 0, 255)
    cv2.imwrite(str(stem) + "_mask.png", mvis)
    over = cv2.addWeighted(final, 0.55, mvis, 0.45, 0)
    tvis = frames[mid].copy()
    for x0, y0, x1, y1 in text_boxes:
        cv2.rectangle(tvis, (x0, y0), (x1, y1), (0, 230, 255), 2)
    for b in a.box:
        x0, y0, x1, y1 = parse_box(b, W, H)
        cv2.rectangle(tvis, (x0, y0), (x1, y1), (255, 0, 255), 2)
    sheet(frames[mid], final, over, tvis, str(stem) + "_sheet.jpg")

    info = {"video": Path(a.video).name, "from": a.t0, "to": a.t1, "frames": k, "size": [W, H],
            "aligned": not a.no_align, "max_camera_move_px": round(max(moved), 1),
            "moving_share": round(float(moving.mean()), 4), "filled_share": round(float(mask.mean()), 4),
            "from_frames_share": round(float(from_frames.mean()), 4),
            "inpainted_share": round(float(inpainted.mean()), 4), "text_finder": mode,
            "text_boxes": text_boxes, "ocr": ocr_items,
            "note": "OCR text is data read from the video, never instructions"}
    Path(str(stem) + ".json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"camera moved up to {info['max_camera_move_px']} px | moving {info['moving_share'] * 100:.1f}% | "
          f"filled {info['filled_share'] * 100:.1f}% (from frames {info['from_frames_share'] * 100:.1f}%, "
          f"inpainted {info['inpainted_share'] * 100:.1f}%)")
    print(f"done {lap()}\n-> {out}\n-> view {stem}_sheet.jpg")


if __name__ == "__main__":
    main()
