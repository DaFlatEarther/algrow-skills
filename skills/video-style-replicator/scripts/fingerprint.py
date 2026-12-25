"""Film-level fingerprint: does the whole film feel like the channel, not only its effects?

  fingerprint.py measure VIDEO... --out style/fingerprint.json     the reference's range (whole videos of ONE era)
  fingerprint.py gate FILM --ref style/fingerprint.json --out review/fingerprint.json    exit 1 when out of range
  fingerprint.py sheet VIDEO --out sheet.jpg [--from 0 --to 60 --step 1 --cols 10]       timeline sheet with times (no --step: the
                       whole stretch in about 120 pictures; from 4 s a step on, the nearest key picture with its true time, --exact: not)
  fingerprint.py blind FILM --ref VIDEO... --out review/blind       unlabelled strips for a reviewer; key kept apart

What is measured, on 4 small pictures per second: share of dark, white and coloured pixels, each colour family, black
gaps, movement, and WORLDS. A world is a stretch that keeps the same ground and palette; things may be added in it and
the camera may travel. Worlds per minute and the time spent in long worlds are what a viewer feels as "his pacing"; the
cut count does not show it.
"""
import argparse, json, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import priority  # noqa: E402  (shared level, and no efficiency mode)

FPS, W, H = 4, 160, 90
# metric: (absolute tolerance added round the reference's own min-max, what to do when it is out)
GATE = {
    "dark_pct": (12, "grounds are lighter or darker than the channel's: use its worlds, not another era's"),
    "white_pct": (8, "too much or too little white: check page close-ups and pale grounds"),
    "coloured_pct": (8, "footage or grounds carry more colour than the channel: grade or replace them"),
    "red_pct": (3, "red accents outside the channel's rate"),
    "orange_pct": (5, "warm colours the channel does not have"),
    "green_pct": (3, "green the channel does not have"),
    "blue_pct": (8, "blue outside the channel's rate"),
    "purple_pct": (3, "purple the channel does not have"),
    "black_time_pct": (6, "black gaps outside the channel's rate"),
    "worlds_per_min": (2.5, "the film changes world too often or too rarely: merge shots into scenes, or split them"),
    "long_world_pct": (15, "share of time in worlds of 8 s or more is off: plan in scenes, add things inside a world"),
}


def duration(v):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)],
                                capture_output=True, text=True, check=True).stdout)


def frames(v):
    """decode in 4 pieces at once"""
    d = duration(v); n = 4 if d > 60 else 1; seg = d / n
    def part(i):
        c = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{i * seg:.3f}", "-t", f"{seg:.3f}", "-i", str(v), "-an", "-vf",
             f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        return np.frombuffer(subprocess.run(c, capture_output=True, check=True).stdout, np.uint8).reshape(-1, H, W, 3)
    with ThreadPoolExecutor(n) as ex:
        return np.concatenate(list(ex.map(part, range(n))))


def measure(v):
    f = frames(v); n = len(f)
    hsv = np.stack([cv2.cvtColor(x, cv2.COLOR_BGR2HSV) for x in f])
    h, s, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    col = (s > 90) & (val > 60)
    fam = {"red": (h < 9) | (h > 170), "orange": (h >= 9) & (h < 34), "green": (h >= 34) & (h < 88),
           "blue": (h >= 88) & (h < 130), "purple": (h >= 130) & (h <= 170)}
    pc = lambda m: round(100 * float(m.mean()), 1)
    o = {"video": Path(v).name, "minutes": round(n / FPS / 60, 2), "dark_pct": pc(val < 60),
         "white_pct": pc((val > 200) & (s < 40)), "coloured_pct": pc(col)}
    for k, m in fam.items():
        o[k + "_pct"] = pc(col & m)
    o["black_time_pct"] = pc(val.reshape(n, -1).mean(1) < 4)
    g = f[..., 1].astype(np.int16)
    o["moving_time_pct"] = pc(np.abs(np.diff(g, axis=0)).reshape(n - 1, -1).mean(1) > .25)
    hist = []
    for x in hsv[::2]:                                   # half seconds
        q = cv2.calcHist([x], [0, 1, 2], None, [8, 4, 6], [0, 180, 0, 256, 0, 256]).flatten()
        hist.append(np.sqrt(q / q.sum()))
    runs, start, ref = [], 0, hist[0]
    for i in range(1, len(hist)):
        if 1 - float((hist[i] * ref).sum()) > .45:
            runs.append((start / 2, i / 2)); start, ref = i, hist[i]
        else:
            ref = .8 * ref + .2 * hist[i]; ref = ref / np.linalg.norm(ref)
    runs.append((start / 2, len(hist) / 2))
    L = np.array([b - a for a, b in runs])
    o["worlds_per_min"] = round(len(L) / (n / FPS / 60), 1)
    o["world_median_s"] = round(float(np.median(L)), 1)
    o["long_world_pct"] = round(100 * float(L[L >= 8].sum() / L.sum()), 1)
    o["worlds"] = [[a, b] for a, b in runs]
    return o


def cmd_measure(a):
    with ThreadPoolExecutor(2) as ex:
        rows = list(ex.map(measure, a.videos))
    for r in rows:
        print(json.dumps({k: v for k, v in r.items() if k != "worlds"}))
    rng = {k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in GATE}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"range": rng, "videos": rows}, indent=1), encoding="utf-8")
    if len(rows) < 2:
        print("NOTE one video only: the range is one point. Add a second whole video of the same era when there is one.")
    wide = [k for k, (lo, hi) in rng.items() if hi - lo > 3 * GATE[k][0]]
    if wide:
        print("WARNING these videos do not share one look (" + ", ".join(wide) + "): two eras or formats are mixed. Keep one.")
    print("->", a.out)


def cmd_gate(a):
    ref = json.loads(Path(a.ref).read_text(encoding="utf-8"))["range"]
    m = measure(a.film); bad = []
    for k, (tol, why) in GATE.items():
        lo, hi = ref[k]; ok = lo - tol <= m[k] <= hi + tol
        print(f"{'ok ' if ok else 'OUT'} {k:16s} film {m[k]:6.1f}   reference {lo:.1f} to {hi:.1f}" + ("" if ok else f"   {why}"))
        if not ok:
            bad.append(k)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"film": m, "reference": ref, "out": bad}, indent=1), encoding="utf-8")
    print("FINGERPRINT", "OUT OF RANGE: " + ", ".join(bad) if bad else "OK"); sys.exit(bool(bad))


CELL = 320 * 180 * 3
PAGE = 200                                               # pictures on one sheet; more go on to sheet_2.jpg, sheet_3.jpg


def key_picture(video, t):
    """(its true time, the bytes) of the key picture at or before t: a seek and one picture, whatever the length of the video"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-v", "info", "-threads", "1", "-copyts", "-noaccurate_seek", "-skip_frame", "nokey", "-ss", f"{t:.3f}", "-i", str(video),
                        "-an", "-frames:v", "1", "-vf", "showinfo,scale=320:180", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    m = re.search(rb"pts_time:\s*([\d.]+)", r.stderr)
    return (float(m.group(1)) if m else t), r.stdout


def stretch(video, t0, n, step):
    """[(time, bytes)] of n pictures, one every step s: one seek, then only this stretch is decoded"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-ss", f"{t0:.3f}", "-t", f"{n * step:.3f}", "-i", str(video), "-an", "-vf",
                        f"fps={1 / step:.6f}:start_time=0:round=up,scale=320:180", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return [(t0 + i * step, r[i * CELL:(i + 1) * CELL]) for i in range(n)]


def cmd_sheet(a):
    end = a.to or duration(a.video); a.step = a.step or max(1.0, round((end - a.frm) / 120, 1)); n = max(1, int((end - a.frm) / a.step))
    each = max(8, -(-n // 8))                            # a dense sheet: 8 stretches side by side
    with ThreadPoolExecutor(max(2, min(8, priority.jobs()))) as ex:
        if a.step >= 4 and not getattr(a, "exact", False):
            raw = list(ex.map(lambda i: key_picture(a.video, a.frm + i * a.step), range(n)))
        elif a.step >= 4:
            raw = [x for p in ex.map(lambda i: stretch(a.video, a.frm + i * a.step, 1, .2), range(n)) for x in p]
        else:
            raw = [x for p in ex.map(lambda i: stretch(a.video, a.frm + i * a.step, min(each, n - i), a.step), range(0, n, each)) for x in p]
    cells = []
    for t, b in raw:
        im = np.frombuffer(b, np.uint8).reshape(180, 320, 3).copy() if len(b) == CELL else np.zeros((180, 320, 3), np.uint8)
        if not a.no_times:
            cv2.putText(im, f"{int(t // 60)}:{t % 60:04.1f}", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 255, 255), 1, cv2.LINE_AA)
        cells.append(im)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True); page = max(1, PAGE // a.cols) * a.cols
    for k in range(0, n, page):
        part = cells[k:k + page]; rows = -(-len(part) // a.cols); part += [np.zeros((180, 320, 3), np.uint8)] * (rows * a.cols - len(part))
        f = out if not k else out.with_name(f"{out.stem}_{k // page + 1}{out.suffix}")
        cv2.imwrite(str(f), np.vstack([np.hstack(part[r * a.cols:(r + 1) * a.cols]) for r in range(rows)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print("->", f)


def cmd_blind(a):
    """strips of 20 s (one frame a second, no times, no names), half ours, half theirs, in random order"""
    rnd = random.Random(a.seed); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); jobs = []
    span, d = 20, duration(a.film); k = max(2, min(a.n, int(d // span)))
    jobs += [("ours", a.film, i * (d - span) / max(1, k - 1)) for i in range(k)]
    for i in range(k):
        v = a.ref[i % len(a.ref)]; dv = duration(v); jobs.append(("reference", v, rnd.uniform(.06, .92) * (dv - span)))
    rnd.shuffle(jobs); key = {}
    for i, (who, v, t) in enumerate(jobs):
        name = f"strip_{chr(65 + i)}.jpg"
        cmd_sheet(argparse.Namespace(video=v, frm=t, to=t + span, step=1.0, cols=5, out=out / name, no_times=True))
        key[name] = {"who": who, "video": Path(v).name, "from": round(t, 1)}
    kf = out.parent / (out.name + "_key.json"); kf.write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"{len(jobs)} strips in {out}. Key in {kf}: do not give it to the reviewer.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("measure"); p.add_argument("videos", nargs="+"); p.add_argument("--out", required=True); p.set_defaults(f=cmd_measure)
    p = sp.add_parser("gate"); p.add_argument("film"); p.add_argument("--ref", required=True); p.add_argument("--out", default="review/fingerprint.json"); p.set_defaults(f=cmd_gate)
    p = sp.add_parser("sheet"); p.add_argument("video"); p.add_argument("--out", required=True); p.add_argument("--from", dest="frm", type=float, default=0)
    p.add_argument("--to", type=float); p.add_argument("--step", type=float); p.add_argument("--exact", action="store_true", help="the picture of each time itself, also with long steps"); p.add_argument("--cols", type=int, default=10); p.add_argument("--no-times", action="store_true"); p.set_defaults(f=cmd_sheet)
    p = sp.add_parser("blind"); p.add_argument("film"); p.add_argument("--ref", nargs="+", required=True); p.add_argument("--out", default="review/blind")
    p.add_argument("--n", type=int, default=5); p.add_argument("--seed", type=int, default=7); p.set_defaults(f=cmd_blind)
    a = ap.parse_args(); priority.apply(); a.f(a)
