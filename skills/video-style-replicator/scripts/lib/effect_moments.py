"""Everything a builder needs from the reference, for all effects of the list together: nobody cuts or tiles anything afterwards.

    analyze.py channel moments reap/effects.md --out reap [--only D07 D08] [--force]
    analyze.py channel missed  reap/effects.md --out reap          what looks made and belongs to no effect of the list, on one page

One line of the list per effect (the rules stand on top of the file):   D07 | post_opener | V1@0:12.0-0:23.0 | 11.0 | what it is | main

    reap/stills_1.jpg          one picture of each effect with its times and the proposed box of what appears or moves: check both here first, correct
                               the list (a wrong box: `box=x,y,w,h` in shares of the frame, or `box=full`, at the end of the line), run it again
    reap/hd/D07.mp4            the sharp clip, from 1 s before to 1 s after, taken over without a new encode; the effect starts at `clip_at`
    reap/hd/D07_2.mp4          the same for the second moment of the list, when there is one (third: _3)
    reap/hd/D07.jpg            its fullest picture in full size: fonts, boxes, colours
    reap/strips/D07.jpg        ten pictures a second: every row is one second, every column a tenth. 0 is the start of the effect; a red bar = a hard cut
    reap/moments.json          per effect: "moment" ("VIDEO_ID@4:12.3-4:15.6"), "box" ([x, y, w, h], shares of the frame) or "full_frame" (why),
                               how often it was seen, its files
Only what changed in the list is made again. An effect whose sharp copy is still on its way gets its strip now and its clip in the next run.
"""
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import first_look as fl  # noqa: E402
import priority  # noqa: E402

SIDE, RATE, CW, CH, PER = 1.0, 10, 192, 108, 14          # s before and after; pictures a second; one cell; seconds on one sheet
LIKE = 1.2                                               # stretches nearer than this look alike (first_look.apart)
AT = re.compile(r"^\s*([A-Za-z0-9_-]{1,40})@((?:\d+:)*\d+(?:\.\d+)?)(?:\s*-\s*((?:\d+:)*\d+(?:\.\d+)?))?\s*$")


def seconds(s):
    t = 0.0
    for x in s.split(":"):
        t = t * 60 + float(x)
    return t


def names(reap):
    """V1 -> the id of the video"""
    try:
        return {f"V{i}": v["id"] for i, v in enumerate(json.loads((Path(reap) / "start.json").read_text(encoding="utf-8"))["videos"], 1)}
    except (OSError, ValueError, KeyError):
        pass
    return {r["v"]: r["video"] for r in fl.measured(reap)}


def parse(path, reap):
    """the list -> [{id, name, video, t, dur, what, prio, more}]; stops with every wrong line named. V1@ becomes the id of the video in the file too"""
    path, nm = Path(path), names(reap)
    text = path.read_text(encoding="utf-8-sig")
    known = set(nm.values())
    fixed = re.sub(r"(?<![\w-])(V\d{1,2})(?=@\d)", lambda m: nm.get(m[1], m[1]), "\n".join(x for x in text.splitlines()))
    out, bad = [], []
    lines = []
    for raw, l in zip(text.splitlines(), fixed.splitlines()):
        note = l.lstrip().startswith("#") or not l.strip()
        lines.append(raw if note else l)
        if note:
            continue
        f = [x.strip() for x in l.split("|")]
        ms = [AT.match(x) for x in f[2].split(",")] if len(f) > 2 else [None]
        if len(f) < 5 or not re.fullmatch(r"[A-Z]+\d+[a-z]?", f[0]) or not all(ms):
            bad.append(f"{l[:90]}   <- wanted: ID | name | VIDEO@m:ss.s | seconds | what it is")
            continue
        off = [m[1] for m in ms if known and m[1] not in known]
        if off:
            bad.append(f"{f[0]}: no video {off[0]} here ({', '.join(f'{a}={b}' for a, b in nm.items())})")
            continue
        bx = re.search(r"box\s*=\s*(full\w*|[\d.]+(?:\s*,\s*[\d.]+){3})", " ".join(f[5:]))
        n = re.match(r"\d+(\.\d+)?", f[3])
        t0 = seconds(ms[0][2])
        dur = seconds(ms[0][3]) - t0 if ms[0][3] else float(n[0]) if n else 0
        if not .1 <= dur <= 90:
            bad.append(f"{f[0]}: a length of {f[3] or 'nothing'}")
            continue
        out.append({"id": f[0], "name": re.sub(r"\W+", "_", f[1].lower()), "video": ms[0][1], "t": t0, "dur": round(dur, 2), "what": f[4], "prio": next((w for w in " ".join(f[5:]).split() if w in ("main", "second")), ""),
                    "box": None if not bx else "full" if bx[1].startswith("full") else [float(x) for x in bx[1].split(",")],
                    "more": [[m[1], seconds(m[2])] for m in ms[1:]]})
    two = {e["id"] for e in out if sum(x["id"] == e["id"] for x in out) > 1}
    if two:
        bad.append("twice in the list: " + ", ".join(sorted(two)))
    if bad:
        sys.exit("the list needs a correction, nothing was made:\n  " + "\n  ".join(bad))
    new = "\n".join(lines) + "\n"
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
    return out


def holds(sp, a, b):
    """the file that holds a to b, and where. A second may lack at its ends"""
    for f, x, y in sp:
        if x - .05 <= a + SIDE and b - SIDE <= y + .3 and min(b, y) - max(a, x) > .3:
            return f, max(0.0, a - x), min(b, y) - max(a, x), max(a, x)
    return None


def take_over(src, at, secs, dest):
    """the stretch as it is, no new encode: the file keeps the pictures since the last key picture and says to begin at `at`"""
    tmp = dest.with_name(dest.stem + ".part.mp4")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(src), "-t", f"{secs:.3f}", "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", str(tmp)],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode or not tmp.exists() or tmp.stat().st_size < 2000:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(r.stderr.strip()[-120:] or "empty clip")
    tmp.replace(dest)


def film(src, at, secs, w=fl.W, h=fl.H):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{at:.3f}", "-t", f"{secs + .05:.3f}", "-i", str(src), "-an", "-vf",
                        f"fps={RATE}:start_time=0,scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
    n = len(r) // (w * h * 3)
    return np.frombuffer(r[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)


def strip(e, F, zero, dest):
    """rows of one second. zero: which picture is the start of the effect"""
    small = [cv2.resize(f, (CW, CH), interpolation=cv2.INTER_AREA) for f in F]
    g = [cv2.resize(f, (32, 18), interpolation=cv2.INTER_AREA).astype(np.int16) for f in F]
    d = np.array([0] + [np.abs(a - b).mean() for a, b in zip(g[1:], g)])
    cuts = [i for i in range(1, len(d)) if d[i] > 22 and d[i] > 3 * np.median(d[max(0, i - 4):i + 5])]
    off = (-zero) % RATE                                         # the start of the effect stands at the left edge of its row
    cells = [None] * off + list(range(len(F)))
    rows = [cells[i:i + RATE] for i in range(0, len(cells), RATE)]
    files = []
    for p in dest.parent.glob(f"{e['id']}*.jpg"):
        if re.fullmatch(re.escape(e["id"]) + r"(_\d+)?", p.stem):
            p.unlink()
    for k in range(0, len(rows), PER):
        im = []
        for j, r in enumerate(rows[k:k + PER], k):
            s = j - (off + zero) // RATE
            left = np.full((CH + 2, 74, 3), 24, np.uint8)
            on = 0 <= s * 1.0 < e["dur"]
            cv2.putText(left, f"{s:+d} s" if s else "0 s", (6, 46), fl.FONT, .62, (0, 235, 255) if on else (130, 130, 130), 1, cv2.LINE_AA)
            cv2.putText(left, fl.clock(e["t"] + s, 1), (6, 72), fl.FONT, .42, (170, 170, 170), 1, cv2.LINE_AA)
            row = [left]
            for i in r + [None] * (RATE - len(r)):
                c = np.zeros((CH + 2, CW + 2, 3), np.uint8)
                if i is not None:
                    c[:CH, :CW] = small[i]
                    if i in cuts:
                        c[:CH, :4] = (40, 40, 255)
                    t = (i - zero) / RATE
                    if t < 0 or t > e["dur"] + 1e-6:
                        c[:CH, :CW] = (c[:CH, :CW] * .45).astype(np.uint8)
                row.append(c)
            im.append(np.hstack(row))
        head = np.full((24, im[0].shape[1], 3), 24, np.uint8)
        for c in range(RATE):
            cv2.putText(head, f".{c}", (74 + c * (CW + 2) + 4, 17), fl.FONT, .48, (0, 235, 255), 1, cv2.LINE_AA)
        files.append(dest.with_name(f"{e['id']}{f'_{k // PER + 1}' if k else ''}.jpg"))
        fl.write(files[-1], fl.label(np.vstack([head, *im]), f"{e['id']} {e['name']}   {e['video']}@{fl.clock(e['t'], 1)}, {e['dur']:g} s   {e['what'][:150]}", 26, .52, (255, 255, 255)), 85)
    return files, [round((i - zero) / RATE, 1) for i in cuts]


def span(t, dur):
    return f"{fl.clock(t, 1)}-{fl.clock(t + dur, 1)}"


def around(m):
    """the box of the marked blocks: the big blobs, without specks"""
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), connectivity=8)
    if n < 2:
        return None
    big = [s for s in st[1:] if s[4] >= max(3, .12 * st[1:, 4].max())]
    x0, y0 = min(s[0] for s in big), min(s[1] for s in big)
    x1, y1 = max(s[0] + s[2] for s in big), max(s[1] + s[3] for s in big)
    h, w = m.shape
    x0, y0, x1, y1 = max(0, x0 - .5), max(0, y0 - .5), min(w, x1 + .5), min(h, y1 + .5)          # a little room
    return [round(float(v), 3) for v in (x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h)]


def box_of(F, zero, last, full, cuts):
    """a proposal for the box that holds the effect in all its positions: what appears or moves between the picture before it and the settled one.
    When the whole picture changes with it, what is added after its first picture; when that is everything too, what stands out (sharp on
    blurred or flat ground). -> (box or None, how)"""
    big = lambda f: cv2.resize(cv2.GaussianBlur(f, (5, 5), 0), (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
    clean = [c for c in cuts if zero - 3 <= c <= min(full - 1, zero + 6)]
    tries = [("against the picture before", max(0, min(clean[0] - 1 if clean else zero, zero) - (not clean) * 2)),
             ("what is added after its first picture", min(full, (clean[-1] if clean else zero) + 1))]
    for how, k in tries:
        base = big(F[k])
        m = np.any([np.abs(big(F[i]) - base).max(2) > 28 for i in sorted({*range(zero, last + 1, 3), full}) if i > k] or [np.zeros((36, 64), bool)], 0)
        if .01 < m.mean() < .55:
            b = around(m)
            if b and b[2] * b[3] < .8:
                return b, how
    m = np.zeros((36, 64), bool)
    for i in sorted({full, (full + last) // 2, last}):
        e = cv2.resize(cv2.morphologyEx(cv2.cvtColor(F[i], cv2.COLOR_BGR2GRAY), cv2.MORPH_GRADIENT, fl.K3).astype(np.float32), (64, 36), interpolation=cv2.INTER_AREA)
        m |= e > max(14, .35 * np.percentile(e, 96))
    b = around(m)
    if b and b[2] * b[3] < .8 and m.mean() < .6:
        return b, "what stands out in the settled picture"
    ls = fl.lines(F[full])
    if ls:
        x0, y0, x1, y1 = min(l[0] for l in ls) - 12, min(l[1] for l in ls) - 10, max(l[0] + l[2] for l in ls) + 12, max(l[1] + l[3] for l in ls) + 10
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(fl.W, x1), min(fl.H, y1)
        sharp = cv2.resize(m.astype(np.float32), (fl.W, fl.H), interpolation=cv2.INTER_NEAREST)
        if (x1 - x0) * (y1 - y0) < .6 * fl.W * fl.H and sharp[y0:y1, x0:x1].sum() > .75 * sharp.sum():      # nothing else is in focus
            return [round(v, 3) for v in (x0 / fl.W, y0 / fl.H, (x1 - x0) / fl.W, (y1 - y0) / fl.H)], "the words of the settled picture: all of it moves"
    return None, "the whole picture changes"


def own_end(cuts, last):
    """the last picture of the effect, counted from its start. An end written on a cut, or up to two pictures after it: what follows the cut is another moment"""
    return min([c - 1 for c in (round(x * RATE) for x in cuts) if c > 3 and 0 <= last - c <= 2], default=last)


def make(e, reap, old, force):
    """-> the record of one effect"""
    hd, st = reap / "hd", reap / "strips"
    a, b = max(0.0, e["t"] - SIDE), e["t"] + e["dur"] + SIDE
    sharp, small = holds(fl.spans(reap, e["video"]), a, b), holds(fl.spans(reap, e["video"], False), a, b)
    want = {k: e[k] for k in ("video", "t", "dur", "more", "what", "name", "box")}
    was = old.get(e["id"]) or {}
    same = not force and was.get("asked") == want
    if same and was.get("clip") and all((reap.parent / f).exists() for f in (was["clip"], was["still"], *was["strips"])):
        return was
    if not (sharp or small):
        return {"id": e["id"], "asked": want, "problem": f"{fl.clock(e['t'], 1)} is in no file of {e['video']} here"}
    src, at, secs, begin = small or sharp
    F = film(src, at, secs)
    if len(F) < 3:
        return {"id": e["id"], "asked": want, "problem": "no pictures at that time"}
    zero = min(len(F) - 1, round((e["t"] - begin) * RATE))
    files, cuts = strip(e, F, zero, st / f"{e['id']}.jpg")
    last = min(len(F) - 1, zero + round(e["dur"] * RATE))
    S = [fl.signs(f)[0] for f in F]
    last = own_end(cuts, last - zero) + zero
    lo = zero + (last - zero) * 2 // 5
    full = lo + int(np.argmax([fl.made(s) + .5 * min(1, s[2] / .1) + .3 * min(1, s[1] / .3) + .1 * i / max(1, last - lo) for i, s in enumerate(S[lo:last + 1])]))
    fl.write(st / "s" / f"{e['id']}.jpg", F[full], 90)
    box, how = (None, "the list says so") if e["box"] == "full" else (e["box"], "from the list") if e["box"] else box_of(F, zero, last, full, [round(c * RATE) + zero for c in cuts])
    rel = lambda p: Path(p).resolve().relative_to(reap.resolve().parent).as_posix()
    r = {"id": e["id"], "name": e["name"], "moment": f"{e['video']}@{span(e['t'], e['dur'])}", **({"box": box} if box else {"full_frame": how}), "box_from": how,
         "asked": want, "video": e["video"], "start": e["t"], "end": round(e["t"] + e["dur"], 2), "strips": [rel(f) for f in files], "cuts": cuts,
         "still_at": round(begin + full / RATE, 1), "clip": None}
    if sharp:
        f, at, secs, begin = sharp
        take_over(f, at, secs, hd / f"{e['id']}.mp4")
        im = fl.one(f, r["still_at"] - (begin - at))
        fl.write(hd / f"{e['id']}.jpg", im if im is not None else F[full], 95)
        r.update(clip=rel(hd / f"{e['id']}.mp4"), clip_at=round(e["t"] - begin, 2), still=rel(hd / f"{e['id']}.jpg"), others=[])
        for k, (v, t) in enumerate(e["more"], 2):
            o = holds(fl.spans(reap, v), max(0.0, t - SIDE), t + e["dur"] + SIDE)
            if o:
                take_over(*o[:3], hd / f"{e['id']}_{k}.mp4")
                r["others"].append({"clip": rel(hd / f"{e['id']}_{k}.mp4"), "video": v, "start": t, "clip_at": round(t - o[3], 2)})
    return r


def moments(list_file, reap, only=(), force=False):
    t0, reap = time.time(), Path(reap)
    es = parse(list_file, reap)
    for d in ("hd", "strips", "strips/s"):
        (reap / d).mkdir(parents=True, exist_ok=True)
    js = reap / "moments.json"
    try:
        old = json.loads(js.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    lk, new = threading.Lock(), {}

    def go(e):
        try:
            r = make(e, reap, old, force) if not only or e["id"] in only else old.get(e["id"])
        except (RuntimeError, OSError, ValueError) as x:
            r = {"id": e["id"], "problem": str(x)[:160]}
        with lk:
            new[e["id"]] = r
            if time.time() - t0 > 5:                             # a slow run says where it is
                print(f"  {len(new)} of {len(es)}: {e['id']}{' ' + r['problem'] if r and r.get('problem') else ''}", flush=True)
    with ThreadPoolExecutor(max(2, min(4, priority.jobs() // 2))) as ex:
        list(ex.map(go, es))
    rs = {e["id"]: new[e["id"]] for e in es if new.get(e["id"])}
    often(es, rs, reap)
    js.write_text(json.dumps(rs, indent=1, ensure_ascii=False), encoding="utf-8")
    tiles = []
    for e in es:
        r, f = rs.get(e["id"]) or {}, reap / "strips" / "s" / f"{e['id']}.jpg"
        im = cv2.imdecode(np.frombuffer(f.read_bytes(), np.uint8), 1) if f.exists() and not r.get("problem") else np.zeros((fl.H, fl.W, 3), np.uint8)
        if r.get("box"):
            x, y, w, h = r["box"]
            cv2.rectangle(im, (int(x * fl.W), int(y * fl.H)), (int((x + w) * fl.W) - 1, int((y + h) * fl.H) - 1), (255, 230, 0), 2)
        near = min((c for c in r.get("cuts") or [] if -1 <= c <= .8), key=abs, default=None)
        hint = r.get("problem") or (f"cut {near:+.1f} s from the start" if near else "starts on a cut" if near == 0 else "")
        im = fl.label(im, f"{e['name']}   {hint}"[:62], 16, .36, (190, 190, 190))
        n = r.get("seen") or {}
        tiles.append(fl.label(im, f"{e['id']}  {span(e['t'], e['dur'])}  {n.get('times', 0)}x in {n.get('videos', 0)}" + ("" if r.get("box") else "  FULL FRAME"), 20, .43))
    for p in reap.glob("stills_*.jpg"):
        p.unlink()
    pages = []
    for k in range(0, len(tiles), 36):
        pages.append(reap / f"stills_{k // 36 + 1}.jpg")
        fl.write(pages[-1], fl.grid(tiles[k:k + 36], 6))
    bad = [f"{r['id']}: {r['problem']}" for r in rs.values() if r.get("problem")]
    wait = [r["id"] for r in rs.values() if not r.get("problem") and not r.get("clip")]
    print(f"{len(rs)} effects in {time.time() - t0:.0f} s: {len(rs) - len(bad) - len(wait)} sharp clips in {reap / 'hd'}, strips in {reap / 'strips'}. Check the seconds on {', '.join(str(p) for p in pages)}")
    if wait:
        print(f"no sharp copy yet: {' '.join(wait)} (run it again when the downloads say ALL THERE)")
    for b in bad:
        print("  WRONG " + b)
    return rs, bad


def often(es, rs, reap):
    """how often an effect was seen: the stretches nearest to its moments, counted for the effect they look like most"""
    seg = [s for r in fl.measured(reap) for s in r["stretches"]]
    if not seg:
        return
    D, own = fl.apart(seg), []
    for e in es:
        ks = [k for k, s in enumerate(seg) if any(s["video"] == v and min(s["t1"], t + e["dur"]) - max(s["t0"], t) > .4 for v, t in [(e["video"], e["t"]), *e["more"]])]
        own.append(D[:, ks].min(1) if ks else np.full(len(seg), 99.0))
    near = np.array(own)
    who = near.argmin(0)
    for i, e in enumerate(es):
        ks = [k for k in range(len(seg)) if who[k] == i and near[i, k] < LIKE]
        ks = [k for j, k in enumerate(ks) if not j or seg[k]["video"] != seg[ks[j - 1]]["video"] or seg[k]["t0"] - seg[ks[j - 1]]["t1"] > 1.5]      # one use in two stretches
        if e["id"] in rs:
            rs[e["id"]]["seen"] = {"times": max(1, len(ks)), "videos": max(1, len({seg[k]["video"] for k in ks})), "at": [f"{seg[k]['video']}@{fl.clock(seg[k]['t0'], 1)}" for k in ks[:12]]}


def missed(list_file, reap, most=48):
    """what looks made, comes back or stays, and is like no moment of the list"""
    reap = Path(reap)
    es = parse(list_file, reap)
    seg = [s for r in fl.measured(reap) for s in r["stretches"]]
    if not seg:
        sys.exit("nothing measured here: `channel start` or `channel look` first")
    hit = lambda s: any(s["video"] == v and s["t0"] < t + e["dur"] + .3 and s["t1"] > t - .3 for e in es for v, t in [(e["video"], e["t"]), *e["more"]])
    known = np.array([hit(s) for s in seg])
    if known.any():
        D = fl.apart(seg)
        free = [s for s, k, d in zip(seg, known, D[:, known].min(1)) if not k and d > LIKE]
    else:
        free = seg
    gs = fl.chain(fl.groups_of(free, most)) if free else []
    tiles = [fl.tile(reap, i, g) for i, g in enumerate(gs, 1)]
    if tiles:
        fl.write(reap / "missed.jpg", fl.grid(tiles, fl.COLS, f"like nothing in the list ({len(es)} effects, {int(known.sum())} of {len(seg)} stretches). An effect among them?"))
    print(f"{len(gs)} pictures on {reap / 'missed.jpg'}: did the list miss an effect? Add it, run `channel moments` again; plain footage stays out")
    return gs, known


def main():
    print(__doc__)


if __name__ == "__main__":
    main()
