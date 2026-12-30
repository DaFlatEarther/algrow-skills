"""moves.py - when an element moves, read above whatever goes on behind it, on both sides of a proof (prove.py).

224 rebuilt effects with known answers (4 kinds of movement, 4 kinds of ground; the rebuild with other words, colours and footage) were
judged with and without it. In 160 bad ones (200 or 400 ms late, frozen, never leaving, much too slow) the times taken from the edges in the
picture named 145, with this in their place 159; of 64 good ones 53 and 51 were sent back. Letters that come one by one stay hard to time."""
import numpy as np
from match_diff import motion_windows, smooth

NEAR, REACH, OFF_MS = 4, .6, 160            # frames beside a move that still belong to it; seconds two moves may lie apart to be a pair; more than this is seen


def bursts(curve, rel, floor, merge_gap):
    """device mode: the moves of an element, over whatever goes on behind it. Footage in or behind the element changes in
    every frame, so each curve is read above its own resting level and against its own peak: another picture, a busier
    ground or less contrast then gives the same times. [] when nothing stands out of the rest: not measurable"""
    s = smooth(curve)
    if len(s) < 6:
        return []
    rest = float(np.percentile(s, 20))
    top, ground = float(s.max()) - rest, float(np.percentile(s, 60)) - rest
    cut = max(rel * top, 1.5 * ground)       # over what the ground does by itself
    if top < max(floor, 0.35 * rest, 1.8 * cut):
        return []
    wins = motion_windows(np.maximum(0.0, curve - rest), cut, merge_gap)[0]
    quiet = np.ones(len(s), bool)
    for w in wins:
        quiet[max(0, int(w["start"]) - 1):int(np.ceil(w["end"])) + 2] = False
    if quiet.sum() < 3:
        return wins
    around = float(np.percentile(s[quiet], 90)) - rest     # footage that jumps about all the time has no moves to time
    return [w for w in wins if w["peak_value"] >= 2.2 * around]


def stirs(curve, w, near):
    """does this curve rise at all where the other one has the move w? A small move beside a big one is still there"""
    s = smooth(curve)
    a, b = max(0, int(w["start"]) - near), min(len(s), int(np.ceil(w["end"])) + near + 1)
    beside = np.concatenate([s[max(0, a - 3 * near):a], s[b:b + 3 * near]])
    return len(beside) > 0 and b > a and float(s[a:b].max()) >= 1.6 * max(float(np.median(beside)), 0.1)


def match_bursts(ref_ws, bld_ws, reach, ref_c, bld_c, near):
    """pairs by time (both within reach frames), then the ones left alone on either side that a viewer would miss"""
    mid = lambda w: (w["start"] + w["end"]) / 2
    pairs, free = [], list(bld_ws)
    for r in sorted(ref_ws, key=lambda w: -w["peak_value"]):
        b = min(free, key=lambda w: abs(mid(w) - mid(r)), default=None)
        if b is not None and abs(mid(b) - mid(r)) <= reach:
            pairs.append((r, b))
            free.remove(b)
    alone = lambda ws, used: [w for w in ws if not any(w is u for u in used) and w["peak_value"] >= 0.5 * max(x["peak_value"] for x in ws)]
    return (sorted(pairs, key=lambda p: p[0]["start"]), [w for w in alone(ref_ws, [r for r, _ in pairs]) if not stirs(bld_c, w, near)],
            [w for w in alone(bld_ws, [b for _, b in pairs]) if not stirs(ref_c, w, near)])


def curve(G, box):
    """how much the picture changes inside the box, picture by picture. G: grey pictures; box: x, y, w, h as shares of the frame"""
    import cv2
    H, W = G[0].shape
    x0, y0, x1, y1 = [int(round(min(1, max(0, v)) * (W, H)[k % 2])) for k, v in enumerate((box[0], box[1], box[0] + box[2], box[1] + box[3]))]
    return np.array([0.] + [float(cv2.absdiff(b[y0:y1, x0:x1], a[y0:y1, x0:x1]).mean()) for a, b in zip(G, G[1:])])


def compare(theirs, ours, box, fps):
    """[(weight, words)] of what is wrong in the movement, both sides from the picture where the effect begins; [] = right, or nothing of theirs can be timed"""
    n = min(len(theirs), len(ours))
    if n < 6 or min(box[2], box[3]) <= 0:
        return []
    a, b = curve(theirs[:n], box), curve(ours[:n], box)
    ra, rb = bursts(a, .25, .4, 3), bursts(b, .25, .4, 3)
    if not ra:
        return []
    both, less, more = match_bursts(ra, rb, REACH * fps, a, b, NEAR)
    out = [(8., f"the original moves at {w['start'] / fps:.1f} s, ours does not") for w in less] + [(6., f"ours moves at {w['start'] / fps:.1f} s, the original does not") for w in more]
    for r, q in both:
        s, t = r["cut_at_start"] or q["cut_at_start"], r["cut_at_end"] or q["cut_at_end"]
        x, k = max((((q[k] - r[k]) / fps * 1000, k) for k, no in (("start", s), ("end", t), ("mid", s or t)) if not no), key=lambda e: abs(e[0]), default=(0., ""))
        if abs(x) > OFF_MS:
            what = {"start": "begins", "end": "is over", "mid": "is half done"}[k]
            out.append((3 + min(4., (abs(x) - OFF_MS) / 100), f"the move at {r['start'] / fps:.1f} s {what} {abs(x) / 1000:.2f} s too {'late' if x > 0 else 'early'}"))
    return out
