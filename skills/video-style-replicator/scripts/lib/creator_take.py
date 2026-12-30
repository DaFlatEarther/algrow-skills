"""creator_take.py - the raw take of scripts/creator.py: its words, a first cut list and a first plan; and what is measured on a reference film: the framing
of its person (measure) and, only when another light was asked for, a first grade (look)."""
import json
import math
import os
import re
import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np

import creator_mask as mask
from creator_media import THREADS, Reader, count, die, probe, sound
from creator_style import ASSETS

END = r"[.?!…。？！؟]$"
FILL = {"en": "um uh uhm umm erm er hmm mm ah", "fr": "euh heu hum hm mmh", "es": "eh em ehm mmm", "pt": "hã hum ahn", "de": "äh ähm öh hm mhm", "it": "ehm eh mmm", "nl": "eh uh uhm ehm",
        "pl": "yyy eee hmm", "ru": "э ээ эм эээ мм хм", "tr": "ııı eee hmm", "ja": "えー えっと あの あのー", "ko": "음 어 그"}
TWICE = set("that had very really so no nous vous très bien muy sehr so ja nein si non da да нет очень".split())        # words people double on purpose


def faces(img):
    """the largest face: box and the middle between the eyes, in pixels; None = nobody"""
    h, w = img.shape[:2]
    k = 640 / max(w, h)
    g = cv2.resize(img, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    _, q = cv2.FaceDetectorYN.create(str(ASSETS / "yunet.onnx"), "", (g.shape[1], g.shape[0]), .6).detect(g)
    if q is None:
        return None
    q = max(q, key=lambda v: v[2] * v[3]) / k
    return dict(x=float(q[0]), y=float(q[1]), w=float(q[2]), h=float(q[3]), ex=float(q[4] + q[6]) / 2, ey=float(q[5] + q[7]) / 2)


def words(f):
    """words.json of this skill (w, start, end) or (w, t0, t1) -> w, t0, t1"""
    d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
    out = []
    for x in d["words"] if isinstance(d, dict) else d:
        a = next(x[k] for k in ("t0", "start", "s") if k in x)
        out.append(dict(w=str(x.get("w", x.get("word", x.get("text", "")))).strip(), t0=float(a), t1=float(next((x[k] for k in ("t1", "end", "e") if k in x), a))))
    return [x for x in out if x["w"]]


def listen(f, lang=None, size="small", fillers=None):
    """the words with their times, "um" included: whisper leaves them out unless it is shown some"""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("pip install faster-whisper \"av<17\", or bring the words with --words words.json")
    x = sound(f, 16000)
    m = WhisperModel(size, device="cpu", compute_type="int8", cpu_threads=THREADS)
    if not lang:
        lang = m.detect_language(audio=x)[0]
        print(f"language heard: {lang}")
    f3 = (fillers or FILL.get(lang, "").split())[:3]
    g, _ = m.transcribe(x, language=lang, word_timestamps=True, beam_size=5, condition_on_previous_text=False, initial_prompt=", ".join(f3 + f3[:2]).capitalize() if f3 else None)
    return [dict(w=w.word.strip(), t0=round(w.start, 2), t1=round(w.end, 2)) for z in g for w in z.words], lang


def drops(W_, fill):
    """which words to leave out, and why: fillers, starts that are said again, a word twice"""
    K, drop = [re.sub(r"[^\w']", "", w["w"].lower()) for w in W_], {}
    for i, k in enumerate(K):
        if k in fill:
            drop[i] = "filler"
    live, j = [i for i in range(len(K)) if i not in drop], 0
    while j < len(live):     # the same 2 to 8 words again within the next 14: the first go is left out, with all that follows it up to the second
        hit = None
        for n in range(8, 1, -1):
            s = [K[i] for i in live[j:j + n]]
            if len(s) < n or (n == 2 and len("".join(s)) < 7):
                continue
            for g in range(1 if n > 2 else 2, 15):
                if [K[i] for i in live[j + g:j + g + n]] == s:
                    pause = max((W_[live[q + 1]]["t0"] - W_[live[q]]["t1"] for q in range(j, min(j + g, len(live) - 1))), default=0)
                    ends = any(re.search(END, W_[live[q]]["w"]) for q in range(j, j + g))
                    if g <= n + 6 and (n >= 3 or pause > .25) and not (ends and g > n + 2 and n < 4):
                        hit = g
                    break
            if hit:
                break
        if hit:
            for i in live[j:j + hit]:
                drop[i] = "said again"
            j += hit
        else:
            if j + 1 < len(live) and K[live[j]] == K[live[j + 1]] and K[live[j]] not in TWICE:
                drop[live[j]] = "word twice"
            j += 1
    return drop


def plan(a, style, rel_style):
    """raw take -> cut.json, words.json, plan.json, left_out.txt"""
    src, out, fps = Path(a.source).resolve(), Path(a.out).resolve(), float(style["output"]["fps"])
    if not src.exists():
        die(f"no source {src}")
    if (out / "plan.json").exists() and not a.force:
        die(f"{out / 'plan.json'} is there already; --force writes a new first plan over it")
    out.mkdir(parents=True, exist_ok=True)
    T, sr = style["take"], 16000
    pause, lead, breath = (getattr(a, k) if getattr(a, k) is not None else T[k] for k in ("pause", "lead", "breath"))
    fillers, lang = T["fillers"], a.lang or T["language"]
    if a.words:
        W_ = words(a.words)
    else:
        W_, lang = listen(src, lang, a.model, fillers)
    if not W_:
        die("no words were heard in this take")
    drop = drops(W_, set(fillers if fillers is not None else (FILL.get(lang) or " ".join(FILL[k] for k in ("en", "fr"))).split()))
    x, hop = sound(src, sr), sr // 100
    e = 10 * np.log10(np.convolve(np.square(x[:len(x) // hop * hop]).reshape(-1, hop).mean(1), np.ones(3) / 3, "same") + 1e-10)
    floor, top = np.percentile(e, 8), np.percentile(e, 90)
    quiet = e < min(top - 24, floor + .35 * (top - floor))
    keep, L, seg = [i for i in range(len(W_)) if i not in drop], len(e) / 100, []
    kept = set(keep)
    for i in keep:
        t0, t1 = W_[i]["t0"], W_[i]["t1"]
        while t1 < L and t1 < W_[i]["t1"] + .25 and (i + 1 >= len(W_) or t1 < W_[i + 1]["t0"] - .02) and not quiet[int(np.clip(t1 * 100, 0, len(quiet) - 1))]:
            t1 += .01                                        # whisper ends words too early: go on until it is quiet
        if i - 1 in kept and seg and seg[-1][2] == i - 1 and t0 - seg[-1][1] <= pause:
            seg[-1][1], seg[-1][2] = t1, i
        else:
            seg.append([t0, t1, i, i])
    P, F, at, n_src = [], [], 0, int(L * fps)
    for k, (t0, t1, i1, i0) in enumerate(seg):
        lo, hi = seg[k - 1][1] if k else 0, seg[k + 1][0] if k + 1 < len(seg) else L
        f0 = max(round(lo * fps), round((t0 - lead) * fps), 0)
        f1 = min(n_src, round(min(hi, t1 + (breath if re.search(END, W_[i1]["w"]) else lead)) * fps))
        if P and f0 < P[-1]["src_frame1"]:
            f0 = P[-1]["src_frame1"]
        if f1 <= f0:
            continue
        P.append(dict(src_frame0=f0, src_frame1=f1, at=at))
        F += [dict(w=W_[i]["w"], start=round((at - f0) / fps + W_[i]["t0"], 2), end=round((at - f0) / fps + W_[i]["t1"], 2)) for i in range(i0, i1 + 1) if i in kept]
        at += f1 - f0
    S, cur = [], []
    for w in F:
        cur.append(w)
        if re.search(END, w["w"]) or (len(cur) > 14 and re.search(r"[,;:、]$", w["w"])):
            S.append(cur)
            cur = []
    if cur:
        S.append(cur)
    sizes, turn, shots, t, joins = style["frame"]["sizes"], 0, [], 0., [p["at"] / fps for p in P[1:]]
    for i, z in enumerate(S):       # one shot a sentence, the sizes of the channel in turn; what is said stands beside it: replace the shots that can be SHOWN
        e1 = at / fps if i == len(S) - 1 else S[i + 1][0]["start"] - .05
        near = [j for j in joins if abs(j - e1) < .4]
        e1 = round(round((near[0] if near else e1) * fps) / fps, 4)
        if e1 <= t:
            continue
        size, pu = sizes[turn % len(sizes)], []
        for j in joins:             # a join inside the sentence would jump: there the size changes too, when the channel has more than one
            if len(sizes) > 1 and t + .02 < j < e1 - .02:
                turn += 1
                pu.append([round(j, 4), sizes[turn % len(sizes)]])
        turn += 1
        shots.append({"n": len(shots) + 1, "name": re.sub(r"[\W_]+", "_", re.sub("['’]", "", " ".join(w["w"] for w in z[:3])).lower()).strip("_"), "kind": "person", "from": t, "to": e1, "size": size,
                      **({"punch": pu} if pu else {}), "says": " ".join(w["w"] for w in z)})
        t = e1
    rel = os.path.relpath(src, out).replace("\\", "/") if src.drive == out.drive else src.as_posix()

    def write(n, d):
        (out / n).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    write("cut.json", dict(fps=style["output"]["fps"], source=rel, segments=P, frames=at))
    write("words.json", F)
    write("plan.json", {"source": rel, "cut": "cut.json", "words": "words.json", **({"style": rel_style(out)} if style.file else {}), "out": "film_picture.mp4", "voice": "voice.wav", "shots": shots})
    rep = [f"{W_[i]['t0']:7.2f}  {W_[i]['w']:<16} {drop[i]}" for i in sorted(drop)]
    (out / "left_out.txt").write_text("second of the take, word, why it is left out (put it back by hand in cut.json if it was wanted)\n" + "\n".join(rep), encoding="utf-8")
    why = ", ".join(f"{sum(v == k for v in drop.values())} {k}" for k in sorted(set(drop.values()))) or "none"
    print(f"take {L:.1f} s -> film {at / fps:.1f} s: {len(P)} pieces, {len(drop)} words left out ({why}), pauses longer than {pause} s shortened\n{out / 'plan.json'}: {len(shots)} shots, one a sentence. "
          "Read left_out.txt, then turn sentences that can be shown into clip / effect shots.")


# ---------------------------------------------------------------- measured on the reference
def grows(a, b, u, v, k, far=False):
    """how much larger the room is in picture b than in a, seen on points outside the person (u, v = the faces); None = not the same shot. far = also after a large jump"""
    free = np.full(a.shape, 255, np.uint8)
    for f in (u, v):
        cv2.rectangle(free, (int((f["ex"] - 1.6 * f["w"]) * k), max(0, int((f["y"] - .5 * f["h"]) * k))), (int((f["ex"] + 1.6 * f["w"]) * k), a.shape[0]), 0, -1)
    if far:
        S = cv2.SIFT_create(1500, contrastThreshold=.01)
        (p, x), (q, y) = S.detectAndCompute(a, free), S.detectAndCompute(b, None)
        two = [m for m in cv2.BFMatcher().knnMatch(x, y, k=2) if len(m) == 2 and m[0].distance < .7 * m[1].distance] if x is not None and y is not None and len(y) > 1 else []
        if len(two) < 12:
            return None
        M, inl = cv2.estimateAffinePartial2D(np.float32([p[m[0].queryIdx].pt for m in two]), np.float32([q[m[0].trainIdx].pt for m in two]), ransacReprojThreshold=2, maxIters=5000)
        return float(math.hypot(M[0, 0], M[1, 0])) if M is not None and inl.sum() > max(10, .5 * len(two)) and abs(math.atan2(M[1, 0], M[0, 0])) < .03 else None
    pts = cv2.goodFeaturesToTrack(a, 400, .005, 8, mask=free)
    if pts is None or len(pts) < 12:
        return None
    to, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(41, 41), maxLevel=4)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(b, a, to, None, winSize=(41, 41), maxLevel=4)
    good = (ok.ravel() == 1) & (ok2.ravel() == 1) & (np.abs(back - pts).reshape(-1, 2).max(1) < .7)
    if good.sum() < 10:
        return None
    M, inl = cv2.estimateAffinePartial2D(pts[good], to[good], ransacReprojThreshold=1.2, maxIters=5000)
    return float(math.hypot(M[0, 0], M[1, 0])) if M is not None and inl.sum() > max(8, .4 * good.sum()) else None


def measure(a):
    """how a channel frames its person: how long they are on camera, face, eyes, slow zoom, the steps between its sizes. Tracked, not guessed"""
    f, p = a.film, probe(a.film)
    fps, n = p["fps"] or 30, count(f)
    lo, hi, step = round(a.start * fps), min(n, round((a.end or 1e9) * fps)), max(1, round(a.every * fps))
    R, k = Reader(f, lo), 960 / max(p["w"], p["h"])
    size = (round(p["w"] * k), round(p["h"] * k))

    def sides(g):
        s = cv2.resize(g, (96, 54), interpolation=cv2.INTER_AREA).astype(np.int16)
        return np.stack([s[:, :26], s[:, 70:]])

    def same(x, y):                                          # the same place behind the person; a thing beside them covers one side at most
        return np.abs(x - y).mean((1, 2, 3)).min() < 12
    looks, rows, runs, key, was, last = 0, [], [], None, None, 1.       # a run = one shot, punch-ins included: [moment, size against its first picture, is it a hard step]
    for i in range(lo, hi, step):
        g = R.read()
        if g is None:
            break
        R.skip(step - 1)
        looks += 1
        v = faces(g)
        if not v or v["h"] / p["h"] < .1:
            key = was = None
            continue
        t, now = i / fps, (cv2.cvtColor(cv2.resize(g, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), v)
        rows.append((t, v, sides(g)))
        z = grows(key[0], now[0], key[1], v, k) if key else None
        if z is None:
            y = grows(was[0], now[0], was[1], v, k, True) if was else None
            if y and abs(y - 1) >= .02 and runs:             # the same room, at once larger or smaller
                runs[-1].append((t, last, y))
            key, last = now, 1.
            runs.append([(t, 1., 0)])
        elif abs(z / last - 1) < .02:
            runs[-1].append((t, z, 0))
            last = z
        else:                                                # a jump counts when the picture just before says the same
            y = grows(was[0], now[0], was[1], v, k, True) or grows(was[0], now[0], was[1], v, k)
            if y and abs(y * last / z - 1) < .015:
                runs[-1].append((t, z, y))
                key, last = now, 1.
                runs.append([(t, 1., 0)])
        was = now
    R.close()
    if len(rows) < 4:
        die(f"{f}: no person who looks at the camera was found (a drawn one? then measure the size of the head on a still)")
    if a.like is not None:
        q = Reader(f, round(a.like * fps))
        like = sides(q.read())
        q.close()
    else:                                                    # the place that is seen most is the channel's own; faces in footage are somebody else
        few = rows[::max(1, len(rows) // 250)]
        like = max(few, key=lambda r: sum(same(r[2], o[2]) for o in few))[2]
    here = {r[0] for r in rows if same(r[2], like)}
    on = [r for r in rows if r[0] in here]
    runs = [q for q in runs if sum(r[0] in here for r in q) > .5 * len(q)]
    steps = sorted(max(r[2], 1 / r[2]) for q in runs for r in q if r[2])
    slow = []                                                # % a second in shots of 2 s and more: the middle of all slopes, a hand in the picture does not move it
    for q in runs:
        q = [r for r in q if not r[2]]
        if len(q) > 4 and q[-1][0] - q[0][0] >= 2:
            slow.append(float(np.median([(y[1] / x[1] - 1) / (y[0] - x[0]) for j, x in enumerate(q) for y in q[j + 1:] if y[0] - x[0] >= 1]) * 100))
    long, gap = [], 1.6 * step / fps                         # stretches on camera, cuts between two shots of the person do not end one
    for t, *_ in on:
        if long and t - long[-1][1] < gap:
            long[-1][1] = t
        else:
            long.append([t, t])
    long = sorted((y - x + step / fps for x, y in long), reverse=True)
    h, x, y = (np.array(v) for v in zip(*[(r[1]["h"] / p["h"], r[1]["ex"] / p["w"], r[1]["ey"] / p["h"]) for r in on]))
    med, push = float(np.median(steps)) if steps else 1., float(np.median(slow)) if slow else 0.
    d = {"frame": {"face": round(float(np.percentile(h, 25) if len(steps) > 2 else np.median(h)), 3), "eyes": [round(float(np.median(x)), 3), round(float(np.median(y)), 3)],
                   "sizes": [1.0, round(med, 3)] if steps else [1.0], "push": round(push, 2) if abs(push) > .15 else 0}}
    print(f"{f}: {looks} looks, one every {step / fps:.2f} s\n on camera {100 * len(on) / looks:.0f} % of the time, {len(long)} stretches, median {np.median(long):.1f} s, longest {long[0]:.1f} s"
          + (f"; a face in another place {100 * (len(rows) - len(on)) / looks:.0f} % (footage, or a second camera: measure it with --like SECOND)" if len(rows) > len(on) else "") +
          f"\n face height {np.median(h):.3f} of the picture (from {np.percentile(h, 10):.3f} to {np.percentile(h, 90):.3f}), eyes at x {np.median(x):.3f}, y {np.median(y):.3f}\n"
          + (f" slow zoom {push:.2f} % a second in {len(slow)} shots of 2 s and more (from {min(slow):.2f} to {max(slow):.2f}); under 0.15 = locked\n" if slow else " slow zoom: no shot is long enough to tell\n")
          + f" hard steps of size: {len(steps)}" + (f", median x{med:.3f} (from {steps[0]:.3f} to {steps[-1]:.3f})" if steps else "") + f"\ninto creator.json: {json.dumps(d)}")
    if a.out:
        Path(a.out).write_text(json.dumps(d, indent=1), encoding="utf-8")
    return d


def look(a, style):
    """a first grade for natural: false: skin and walls of the reference against skin and walls of the take"""
    W, H, Y = 1280, 720, np.float32([.0722, .7152, .2126])
    if not mask.model(style):
        die(mask.help("look"))

    def grab(v):
        f, t = v.rsplit("@", 1)
        n = round(float(t) * (probe(f)["fps"] or 30))
        R = Reader(f, n)
        g = R.read()
        R.close()
        d = Path(tempfile.mkdtemp())
        m = mask.Matte(f, d, style)
        m.need(n, n + 1, lambda *_, **__: 0)
        al = cv2.resize(m.get(n), (W, H))
        shutil.rmtree(d, ignore_errors=True)
        return cv2.resize(g, (W, H), interpolation=cv2.INTER_AREA), al
    R = []
    for v in (a.ref, a.source):
        g, al = grab(v)
        c = faces(g) or die(f"no face at {v}")
        b = g[int(c["y"] + .15 * c["h"]):int(c["y"] + .75 * c["h"]), int(c["x"] + .15 * c["w"]):int(c["x"] + .85 * c["w"])].reshape(-1, 3).astype(np.float32) / 255
        o = np.argsort(b @ Y)
        w = g[al < 8].astype(np.float32) / 255
        lw = w @ Y
        R.append(dict(skin=[np.median(b[o[int(len(o) * q):int(len(o) * (q + .2))]], 0) for q in (.15, .70)], p=np.percentile(lw, [10, 50, 80, 97]),
                      t=[np.median(w[(lw >= x) & (lw <= y)], 0) for x, y in zip(np.percentile(lw, [5, 45, 88]), np.percentile(lw, [35, 80, 97]))]))
    r, s = R
    pw = float(np.clip(np.log(r["skin"][1][2] / r["skin"][0][2] + 1e-6) / np.log(s["skin"][1][2] / s["skin"][0][2] + 1e-6), 1., 1.7))
    gain = [float(np.clip(r["skin"][1][c] / s["skin"][1][c] ** pw, .5, 1.25)) for c in (2, 1, 0)]
    pr = float(np.clip(np.log(r["p"][2] / max(.004, r["p"][0])) / np.log(s["p"][2] / max(.004, s["p"][0])), 1., 2.))
    g = float(np.clip(r["p"][1] / s["p"][1] ** pr, .3, 1.3))

    def tint(c, k):
        return [round(float(v / max(1e-3, c @ Y)) * k, 3) for v in c[::-1]]
    d = {"natural": False, "light": {"person": {"power": round(pw, 3), "gain": [round(v, 3) for v in gain]},
                                     "room": {"power": round(pr, 3), "gain": round(g, 3), "keep": .04, "dark": tint(r["t"][0], .6), "mid": tint(r["t"][1], .66), "light": tint(r["t"][2], .8),
                                              "split": [round(float(v), 3) for v in np.maximum.accumulate(s["p"][[0, 1, 3]] + np.float32([0, .02, .04]))]}}}
    Path(a.out).write_text(json.dumps(d, indent=1), encoding="utf-8")
    print(f"{a.out}: a first guess. Name it in the plan (\"look\"), then `still` beside the reference and move the numbers: skin first, then the walls.")
