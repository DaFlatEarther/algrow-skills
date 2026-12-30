#!/usr/bin/env python3
"""
camera_pace.py - is OUR camera as alive as theirs? Five numbers of both films side by side, and what to type when one is off.

    python lib/camera_pace.py THEIRS.mp4 [--ours OURS.mp4] [--out DIR] [--seconds 180] [--from S --to S] [--no-strips]
    (a camera_pace.json of an earlier run may stand for THEIRS or OURS: nothing is measured twice)

The five numbers (median of all shots):
  middle   speed of the camera in the middle third of a shot, % of the frame width a second. Zoom and roll count as the
           speed they give a point half way to the edge
  ends     the same on the first and on the last fifth of the shot: does the cut come into a running move?
  size     how many times larger or smaller the picture content is at the end of the shot (1.3 = 1.3 x, in or out)
  depth    speed of the upper third of the picture against the lower third: near things against far ones
  still    share of the shots that hardly move (middle under 3 %/s)

It prints one table, and one sentence for each number that is more than a third off (depth: nearly half). A number is only called off when the
difference is large enough to see and holds when the shots are drawn again at random (few shots, always under 5: "maybe" in
the table, no sentence). Exit 0: nothing is off. Exit 1: something is.
With --ours it writes DIR/theirs_1..3.jpg, the three shots of theirs that differ most from ours (10 pictures each), and
DIR/camera_pace.json with every shot of both.

Films over 3 minutes are measured in three pieces (start, middle, end; --seconds is the sum). Shot changes come from
shot_changes.py, shot ranges from camera_moves.py. The camera is the one shift, size change and turn that most followed
points of the picture share, over 0.1 s; text that stays in place over a moving picture is left out. In a crowd of runners
or in a close shot of one person a part of the speed is theirs. For the kind and the ease of each move: `analyze.py camera`.
Measured: 1.5 minutes for 3 minutes of theirs and
1 of ours, up to 5 while other jobs fill the computer. Needs ffmpeg / ffprobe, numpy, opencv-python.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from camera_moves import boundaries_from_changes, is_identity  # noqa: E402
from shot_changes import decode, detect, probe  # noqa: E402

W = 480
STILL = 3.0                    # %/s: under it a shot hardly moves
ZOOM, ROLL = .35, .6           # 1 %/s of zoom, 1 degree/s of roll -> %/s at a point half way to the edge
OFF = {"depth": 1.8}           # how many times apart is off: 1.5 = a third less or half more. Depth 1.8: two parts of ONE film were 1.6 apart
ENOUGH = 5                     # shots a side: with fewer nothing is called off
NAMES = {"middle": "camera in the middle of a shot, %/s", "ends": "on the first / last picture, %/s",
         "size": "size change in a shot", "depth": "near against far things, %/s", "still": "shots that hardly move, of 100"}
FLOOR = {"middle": 2.0, "ends": 2.0, "size": .08, "depth": 2.0, "still": 10.0}       # a smaller difference is not seen


# ================================================================ measuring
def pieces(dur, seconds, t0=None, t1=None):
    """the whole film, or three pieces of it: (start, end) in seconds"""
    a, b = t0 or 0.0, min(t1 or dur, dur)
    if b - a <= seconds * 1.25:
        return [(a, b)]
    w, d = seconds / 3, b - a
    return [(s, s + w) for s in np.linspace(a + .02 * d, a + .96 * d - w, 3)]


def points(g):
    """corners spread over the picture, so that one busy object does not speak for all of it"""
    h, out = g.shape[0], []
    ch, cw = h // 3, W // 4
    for r in range(3):
        for c in range(4):
            p = cv2.goodFeaturesToTrack(g[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw], 22, .02, 7)
            if p is not None:
                out.append(p.reshape(-1, 2) + [c * cw, r * ch])
    return np.concatenate(out).astype(np.float32).reshape(-1, 1, 2) if out else None


def fit(a, b):
    return cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=.7, maxIters=800, confidence=.99)


def step(ga, gb, k):
    """the camera between two pictures k frames apart: dx, dy, scale, degrees, share of points that agree, depth dx, dy"""
    p = points(ga)
    if p is None or len(p) < 12:
        return None
    lk = dict(winSize=(19, 19), maxLevel=3)
    q, s1, _ = cv2.calcOpticalFlowPyrLK(ga, gb, p, None, **lk)
    r, s2, _ = cv2.calcOpticalFlowPyrLK(gb, ga, q, None, **lk)
    ok = (s1.ravel() == 1) & (s2.ravel() == 1) & (np.linalg.norm((r - p).reshape(-1, 2), axis=1) < .6)
    if ok.sum() < 12:
        return None
    a, b = p.reshape(-1, 2)[ok], q.reshape(-1, 2)[ok]
    M, inl = fit(a, b)
    if M is None:
        return None
    inl = inl.ravel() == 1
    if is_identity(M, W, k) and (~inl).sum() >= max(12, .35 * len(a)):        # still text or a logo over a moving picture?
        M2, in2 = fit(a[~inl], b[~inl])
        if M2 is not None and in2.mean() > .6:
            far = a[~inl][in2.ravel() == 1]
            if np.ptp(far[:, 0]) > .5 * W and np.ptp(far[:, 1]) > .4 * ga.shape[0]:
                a, b, M, inl = a[~inl], b[~inl], M2, in2.ravel() == 1
    h = ga.shape[0]
    c = M @ np.array([W / 2, h / 2, 1]) - [W / 2, h / 2]
    d, up, low = b - a, a[:, 1] < .33 * h, a[:, 1] > .62 * h
    dep = np.median(d[up], 0) - np.median(d[low], 0) if up.sum() > 7 and low.sum() > 7 else np.array([np.nan, np.nan])
    return [c[0], c[1], math.hypot(M[0, 0], M[1, 0]), math.degrees(math.atan2(M[1, 0], M[0, 0])), inl.mean(), dep[0], dep[1]]


def one_shot(F, a, b, k, fps, at):
    """the numbers of one shot from its steps F [(frame, step)]"""
    s = {"start": round(at + a / fps, 2), "len": round((b - a) / fps, 2)}
    if len(F) < 2:
        return s
    v = np.array([f for _, f in F])
    sec = k / fps
    speed = (np.hypot(v[:, 0], v[:, 1]) / W + np.abs(v[:, 2] - 1) * ZOOM) * 100 / sec + np.abs(v[:, 3]) / sec * ROLL
    n, m = len(speed), max(1, len(speed) // 5)
    dep = np.hypot(v[:, 5], v[:, 6]) / W * 100 / sec
    z = float(np.prod(v[:, 2]))
    s.update(first=float(np.median(speed[:m])), middle=float(np.median(speed[n // 3:max(n // 3 + 1, 2 * n // 3)])),
             last=float(np.median(speed[-m:])), zoom=z, size=max(z, 1 / max(z, 1e-3)),
             depth=float(np.nanmedian(dep)) if np.isfinite(dep).any() else None, agree=float(np.median(v[:, 4])))
    return {q: round(x, 3) if isinstance(x, float) else x for q, x in s.items()}


def measure(path, seconds, t0=None, t1=None, say=print):
    """every shot of a film (or of three pieces of it) with its numbers"""
    if not Path(path).is_file():
        sys.exit(f"{path}: this file does not exist")
    vw, vh, sfps, dur = probe(path)
    if not vw or not dur:
        sys.exit(f"{path}: no picture to measure")
    fps = sfps if sfps <= 35 else sfps / round(sfps / 30)
    h, k = max(2, round(vh * W / vw / 2) * 2), max(1, round(fps / 10))
    eq, shots, blind, wins = cv2.createCLAHE(2.5, (6, 4)), [], 0, pieces(dur, seconds, t0, t1)
    with tempfile.TemporaryDirectory(prefix="camera_pace_", ignore_cleanup_errors=True) as tmp:
        for i, (a, b) in enumerate(wins):
            small = Path(tmp) / f"{i}.mp4"                 # one full-size decode, everything after reads the small copy
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-ss", f"{a:.3f}", "-i", str(path), "-t", f"{b - a:.3f}",
                                "-an", "-sn", "-vf", f"fps={fps:.5f},scale={W}:{h}:flags=area,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
                                "-crf", "12", "-threads", "2", str(small)], capture_output=True, text=True)
            if r.returncode or not small.exists():
                sys.exit(f"{path}: ffmpeg cannot read it: {r.stderr[-300:]}")
            det = detect(small, fps=fps)
            ranges = [(q[0], q[1]) for q in boundaries_from_changes(det, fps)[0]]
            if len(ranges) > 2:                            # a shot cut by the edge of a piece has no first or last picture
                ranges = ranges[int(a > .1):len(ranges) - int(b < dur - .1)]
            steps, key, j = [[] for _ in ranges], None, 0
            for f, g in enumerate(decode(small, 0, b - a + 1, fps, W, h)):
                while j < len(ranges) and f >= ranges[j][1] - 1:
                    j, key = j + 1, None
                if j == len(ranges):                       # read on to the end, ffmpeg does not like a closed door
                    continue
                if f <= ranges[j][0] or (key and f - key[0] < k):
                    continue
                g = eq.apply(g)
                if key:
                    st = step(key[1], g, k)
                    if st:
                        steps[j].append((key[0], st))
                key = (f, g)
            for (x, y), F in zip(ranges, steps):
                if y - x < .4 * fps:
                    continue
                s = one_shot(F, x, y, k, fps, a)
                blind += "middle" not in s
                shots.append(s)
    good = [s for s in shots if "middle" in s]
    if not good:
        sys.exit(f"{path}: no shot with enough detail to follow")
    say(f"{Path(path).name}: {len(good)} shots measured in {sum(b - a for a, b in wins):.0f} s of film" + (f", {blind} without anything to follow" if blind else ""))
    return {"video": str(Path(path).resolve()), "pieces": [[round(a, 2), round(b, 2)] for a, b in wins], "without_detail": blind, "shots": good}


# ================================================================ comparing
def numbers(shots):
    med = lambda q: float(np.median([s[q] for s in shots if s.get(q) is not None] or [0]))
    return {"middle": med("middle"), "first": med("first"), "last": med("last"), "ends": (med("first") + med("last")) / 2, "size": med("size"),
            "depth": med("depth"), "still": 100 * sum(s["middle"] < STILL for s in shots) / len(shots),
            "size_big": float(np.percentile([s["size"] for s in shots], 67)), "len": med("len")}


def ratio(name, a, b):
    """how many times b is larger than a (the change itself for the size: 1.3 x against 1.1 x is 3 times)"""
    lo = {"size": .04, "still": 4.0}.get(name, .8)
    a, b = (a - 1, b - 1) if name == "size" else (a, b)
    return max(b, lo) / max(a, lo)


def judge(theirs, ours, draws=400):
    """name -> "ok", "maybe" or "off" """
    A, B, rng = numbers(theirs), numbers(ours), np.random.default_rng(7)
    again = [(numbers([theirs[i] for i in rng.integers(0, len(theirs), len(theirs))]), numbers([ours[i] for i in rng.integers(0, len(ours), len(ours))]))
             for _ in range(draws)]
    out = {}
    for q in NAMES:
        r = ratio(q, A[q], B[q])
        if abs(A[q] - B[q]) < FLOOR[q] or 1 / OFF.get(q, 1.5) <= r <= OFF.get(q, 1.5):
            out[q] = "ok"
            continue
        same = np.mean([(ratio(q, a[q], b[q]) > 1.15) if r > 1 else (ratio(q, a[q], b[q]) < 1 / 1.15) for a, b in again])
        out[q] = "off" if same >= .95 and min(len(theirs), len(ours)) >= ENOUGH else "maybe"
    return A, B, out


def n(x):
    return f"{x:.0f}" if x >= 3 else f"{x:.1f}"


def sentence(q, A, B):
    less = B[q] < A[q]
    span = f"{n(A['middle'] * .85)} to {n(A['middle'] * 1.45)}"
    runs = A["ends"] >= .6 * A["middle"]
    if q == "middle":
        return f"Your camera moves at {n(B[q])} %/s in the middle of a shot, theirs at {n(A[q])}: " + (f"type {span}." if A[q] >= STILL else "let it stand, or drift that slowly.")
    if q == "ends":
        return (f"On the first and last picture of a shot yours moves at {n(B['first'])} and {n(B['last'])} %/s, theirs at {n(A['first'])} and {n(A['last'])}: "
                + ("let the move run already when the shot begins and do not brake before the cut, no slow start and no landing." if less and runs
                   else f"start at {n(A['first'])} and end at {n(A['last'])}, the fast part lies in the middle." if less
                   else "start and end more quietly, let the move come to rest."))
    if q == "size":
        return (f"The subject changes its size {B[q]:.1f} x in a shot of yours, {A[q]:.1f} x in theirs: "
                + (f"type {A[q]:.1f} x in a normal shot and {max(A['size_big'], A[q] + .1):.1f} x or more in one of three." if less else f"stay near {A[q]:.1f} x, move the camera less far in and out."))
    if q == "depth":
        return (f"Near things move {n(B[q])} %/s against far ones in yours, {n(A[q])} in theirs: "
                + ("put something close to the lens (2 to 4 m in a 3D place, a front layer in a flat picture) and move past it." if less
                   else "keep the layers closer together, or move sideways less."))
    return (f"{B[q]:.0f} of 100 of your shots hardly move, {A[q]:.0f} of 100 of theirs: "
            + ("let more shots stand still." if less else "give the still ones a move, the slow drifts first."))


def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def most_different(theirs, ours, off):
    """three shots of theirs that lie furthest from ours, in the direction of what is off"""
    A, B = numbers(theirs), numbers(ours)
    keys = [q for q in ("middle", "ends", "size", "depth") if off.get(q) == "off"] or ["middle"]

    def far(s):
        v = {"middle": s["middle"], "ends": (s["first"] + s["last"]) / 2, "size": s["size"], "depth": s.get("depth") or 0}
        return sum(max(-1.6, min(1.6, math.log(ratio(q, B[q], v[q])))) * (1 if A[q] > B[q] else -1) for q in keys)
    ok = [s for s in theirs if s["agree"] >= .3 and s["len"] >= 1] or theirs
    return sorted(ok, key=far, reverse=True)[:3]


def strip(video, s, path, count=10, w=384):
    """ten pictures of one shot at even times, with the numbers above"""
    ims, cap = [], cv2.VideoCapture(str(video))
    for i in range(count):
        t = s["start"] + .06 + (s["len"] - .16) * i / (count - 1)
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        good, im = cap.read()
        if not good:
            continue
        im = cv2.resize(im, (w, round(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
        for col, th in (((0, 0, 0), 4), ((255, 255, 255), 1)):
            cv2.putText(im, clock(t), (8, 22), 0, .6, col, th, cv2.LINE_AA)
        ims.append(im)
    cap.release()
    if not ims:
        return False
    ims += [np.zeros_like(ims[0])] * (count - len(ims))
    body = np.vstack([np.hstack(ims[r:r + 5]) for r in range(0, count, 5)])
    head = np.full((34, body.shape[1], 3), 24, np.uint8)
    cv2.putText(head, f"{clock(s['start'])}, {s['len']:.1f} s   speed {n(s['first'])} / {n(s['middle'])} / {n(s['last'])} %/s   size x {s['zoom']:.2f}   near against far {n(s.get('depth') or 0)} %/s",
                (10, 23), 0, .62, (230, 230, 230), 1, cv2.LINE_AA)
    good, buf = cv2.imencode(".jpg", np.vstack([head, body]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    Path(path).write_bytes(buf.tobytes())                  # imwrite fails on accents in Windows paths
    return True


def load(p, side, a):
    if str(p).lower().endswith(".json"):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d.get(side) or d["theirs"]
    return measure(p, a.seconds, a.t0 if side == "theirs" else None, a.t1 if side == "theirs" else None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("theirs")
    ap.add_argument("--ours")
    ap.add_argument("--out", default="camera_pace")
    ap.add_argument("--seconds", type=float, default=180, help="how much of a long film is measured, in three pieces")
    ap.add_argument("--from", dest="t0", type=float, help="THEIRS only: from this second")
    ap.add_argument("--to", dest="t1", type=float, help="THEIRS only: to this second")
    ap.add_argument("--no-strips", action="store_true")
    a = ap.parse_args()
    both = a.ours and not any(str(p).lower().endswith(".json") for p in (a.theirs, a.ours))
    try:
        import priority
        priority.apply()
        both = both and priority.power() != "light"
    except ImportError:
        pass
    cv2.setNumThreads(2)
    began, out = time.time(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("theirs_[123].jpg"):
        old.unlink()
    with tempfile.TemporaryDirectory(prefix="camera_pace_", ignore_cleanup_errors=True) as tmp:
        if both:                                           # ours in a second process beside theirs: half the wait
            beside = subprocess.Popen([sys.executable, "-X", "utf8", __file__, a.ours, "--out", tmp, "--seconds", str(a.seconds)],
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        T = load(a.theirs, "theirs", a)
        if both:
            said = beside.communicate()[1]
            if beside.returncode:
                sys.exit(said.strip()[-600:])
            O = load(Path(tmp) / "camera_pace.json", "theirs", a)
            print(f"{Path(a.ours).name}: {len(O['shots'])} shots measured")
        else:
            O = load(a.ours, "ours", a) if a.ours else None
    doc = {"theirs": T, "numbers": {"theirs": numbers(T["shots"])}}
    show = lambda q, N: f"{N['first']:.1f} / {N['last']:.1f}" if q == "ends" else f"{N[q]:.2f} x" if q == "size" else f"{N[q]:.0f}" if q == "still" else f"{N[q]:.1f}"
    off = {}
    if O:
        A, B, off = judge(T["shots"], O["shots"])
        doc.update(ours=O, verdict=off)
        doc["numbers"]["ours"] = B
    else:
        A, B = doc["numbers"]["theirs"], None
    print(f"\n{'':38}{'theirs':>13}" + (f"{'ours':>13}" if B else ""))
    for q, name in NAMES.items():
        print(f"{name:38}{show(q, A):>13}" + (f"{show(q, B):>13}  {'' if off[q] == 'ok' else off[q]}" if B else ""))
    print(f"{'length of a shot, s':38}{A['len']:>13.1f}" + (f"{B['len']:>13.1f}" if B else "") + "\n")
    wrong = [q for q in NAMES if off.get(q) == "off"]
    doc["say"] = [sentence(q, A, B) for q in wrong]
    if B:
        maybe = "maybe" in off.values()
        print("\n".join(doc["say"]) or ("Nothing is surely off." if maybe else "Nothing is off: the camera of both films moves alike."))
        if maybe:
            print("maybe = too few shots to be sure: look at them, or measure a longer clip.")
    if wrong and not a.no_strips:
        made = []
        for i, s in enumerate(most_different(T["shots"], O["shots"], off), 1):
            if Path(T["video"]).exists() and strip(T["video"], s, out / f"theirs_{i}.jpg"):
                made.append(f"theirs_{i}.jpg ({clock(s['start'])})")
        if made:
            print(f"Look at their shots that differ most from yours: {', '.join(made)} in {out}")
    (out / "camera_pace.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"-> {out / 'camera_pace.json'} ({time.time() - began:.0f} s)")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
