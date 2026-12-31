"""Film-level fingerprint: does the whole film feel like the channel, not only its effects?

  fingerprint.py measure VIDEO... --out style/fingerprint.json     the reference's range (whole videos of ONE era)
  fingerprint.py gate FILM --ref style/fingerprint.json --out review/fingerprint.json    exit 1 when out of range
  fingerprint.py empty VIDEO... --into style/fingerprint.json      adds the share of empty pictures to a kit measured before (key pictures only, seconds a video)
  fingerprint.py sheet VIDEO --out sheet.jpg [--from 0 --to 60 --step 1 --cols 10]       timeline sheet with times (no --step: the
                       whole stretch in about 120 pictures; from 4 s a step on, the nearest key picture with its true time, --exact: not)
  fingerprint.py blind FILM --ref VIDEO... --out review/blind       unlabelled strips for a reviewer; key kept apart

What is measured, on 4 small pictures per second: share of dark, white and coloured pixels, each colour family, black
gaps, movement, and WORLDS. A world is a stretch that keeps the same ground and palette; things may be added in it and
the camera may travel. Worlds per minute, the time spent in long worlds and the pictures a minute (cuts_per_min, counted like
`channel start` counts the channel) are together what a viewer feels as "his pacing". And how many pictures are empty: white, paper or one flat colour
with nothing on it (lib/empty_share.py, rule R37); a film may have 1.6 times the channel's emptiest video, not more.
"""
import argparse, json, random, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import channel_feel, empty_share, priority  # noqa: E401,E402  (shared level, and no efficiency mode)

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
    "cuts_per_min": (.15, "more or fewer pictures a minute than the channel: let them stand until their words are over, or give each noun its own"),
}
SHARE = {"cuts_per_min"}                                 # tolerance as a share of the channel's own value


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
    o["_each"] = {k: [round(100 * float(x), 1) for x in m.reshape(n, -1).mean(1)] for k, m in
                  dict({k + "_pct": col & m for k, m in fam.items()}, dark_pct=val < 60, white_pct=(val > 200) & (s < 40), coloured_pct=col).items()}      # every picture by itself: which scenes make the number
    o["black_time_pct"] = pc(val.reshape(n, -1).mean(1) < 4)
    g = f[..., 1].astype(np.int16)
    o["moving_time_pct"] = pc(np.abs(np.diff(g, axis=0)).reshape(n - 1, -1).mean(1) > .25)
    hist, lit = [], np.flatnonzero(val.reshape(n, -1).mean(1) >= 8)          # the black before the first and after the last picture is no place
    lit = (lit[0], lit[-1] + 1) if len(lit) else (0, n)
    n_lit = lit[1] - lit[0]
    for x in hsv[lit[0]:lit[1]:2]:                       # half seconds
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
    o["worlds_per_min"] = round(len(L) / (n_lit / FPS / 60), 1)
    o["world_median_s"] = round(float(np.median(L)), 1)
    o["long_world_pct"] = round(100 * float(L[L >= 8].sum() / L.sum()), 1)
    o["worlds"] = [[round(a + lit[0] / FPS, 1), round(b + lit[0] / FPS, 1)] for a, b in runs]
    import first_look
    o["cuts_per_min"], o["shot_median_s"], o["short_picture_s"], o["shot_spread"] = first_look.pace(v, n / FPS, short=True)
    o.update(empty_share.numbers(empty_share.of_video(v)))
    return o


def ends(rows):
    """the lowest and the highest of every number over the videos"""
    return {k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in (*GATE, *empty_share.KEYS, empty_share.SAID, "short_picture_s", "shot_spread") if all(k in r for r in rows)}


def cmd_empty(a):
    f = Path(a.into); d = json.loads(f.read_text(encoding="utf-8")); got = {}
    with ThreadPoolExecutor(2) as ex:
        for v, n in zip(a.videos, ex.map(lambda v: empty_share.numbers(empty_share.of_video(v)), a.videos)):
            got[Path(v).name] = n; print(Path(v).name, json.dumps(n), flush=True)
    for r in d.get("videos") or []:
        r.update(got.get(r.get("video"), {}))
    rows = [n for n in got.values() if n]
    if not rows:
        sys.exit("no picture could be read from these videos")
    d.setdefault("range", {}).update({k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in rows[0]})
    f.write_text(json.dumps(d, indent=1), encoding="utf-8"); print("->", f)


def room(k, span):
    return GATE[k][0] * (span[0] + span[1]) / 2 if k in SHARE else GATE[k][0]


def cmd_measure(a):
    with ThreadPoolExecutor(2) as ex:
        rows = [{k: v for k, v in r.items() if k != "_each"} for r in ex.map(measure, a.videos)]
    for r in rows:
        print(json.dumps({k: v for k, v in r.items() if k != "worlds"}))
    rng = ends(rows)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    try:                                                 # what the videos share (lib/common_ground.py) stands in the same file and stays
        more = {k: v for k, v in json.loads(Path(a.out).read_text(encoding="utf-8")).items() if k not in ("range", "videos")}
    except (OSError, ValueError, AttributeError):
        more = {}
    Path(a.out).write_text(json.dumps({"range": rng, "videos": rows, **more}, indent=1), encoding="utf-8")
    if len(rows) < 2:
        print("NOTE one video only: the range is one point. Add a second whole video of the same era when there is one.")
    wide = [k for k, (lo, hi) in rng.items() if k in GATE and hi - lo > 3 * room(k, (lo, hi))]
    if wide:
        print("WARNING these videos do not share one look (" + ", ".join(wide) + "): two eras or formats are mixed. Keep one.")
    print("->", a.out)


def cmd_gate(a):
    kit = json.loads(Path(a.ref).read_text(encoding="utf-8")); ref = kit["range"]
    m = measure(a.film); bad = []; each = m.pop("_each")
    for k, (_, why) in GATE.items():
        if k not in ref:                                 # a kit measured before this number existed
            continue
        lo, hi = ref[k]; tol = room(k, ref[k]); ok = lo - tol <= m[k] <= hi + tol
        print(f"{'ok ' if ok else 'OUT'} {k:16s} film {m[k]:6.1f}   reference {lo:.1f} to {hi:.1f}" + ("" if ok else f"   {why}"))
        if not ok:
            bad.append(k)
    if "shot_spread" in ref:                             # one side only: a film may be more uneven than its channel, never flatter
        low = channel_feel.EVEN * ref["shot_spread"][0]; flat = m["shot_spread"] < low
        print(f"{'OUT' if flat else 'ok '} {'shot_spread':16s} film {m['shot_spread']:6.2f}   reference {ref['shot_spread'][0]:.2f} to {ref['shot_spread'][1]:.2f}" + (f"   {channel_feel.UNEVEN}" if flat else ""))
        bad += ["shot_spread"] if flat else []
    if not any(k in ref for k in empty_share.KEYS):
        print("note:", empty_share.OLD)
    much = {k for k, *_ in empty_share.over(m, ref)}
    for k in [k for k in empty_share.KEYS if k in ref and k in m]:
        print(f"{'OUT' if k in much else 'ok '} {k:16s} film {m[k]:6.1f}   reference {ref[k][0]:.1f} to {ref[k][1]:.1f}" + (f"   {empty_share.KEYS[k]}: {empty_share.DO}" if k in much else ""))
    bad += sorted(much)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"film": m, "reference": ref, "out": bad, "each": {"fps": FPS, **{k: each[k] for k in bad if k in each}}}, indent=1), encoding="utf-8")
    if kit.get("common"):                                # remarks, never a reason to stop
        try:
            import common_ground
            job = Path(a.out).resolve().parent.parent; mix = next((m for m in (job / "build" / "mix.wav", job / "audio" / "mix.wav") if m.exists()), None)
            print("\n".join(common_ground.say_film(common_ground.film(a.film, kit["common"], next((w for w in (job / "build" / "words.json", job / "project" / "words.json") if w.exists()), None), mix), kit["common"])))
        except Exception as e:                           # noqa: BLE001
            print(f"common ground: not measured ({type(e).__name__}: {str(e)[:120]})")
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
    p = sp.add_parser("empty"); p.add_argument("videos", nargs="+"); p.add_argument("--into", required=True); p.set_defaults(f=cmd_empty)
    p = sp.add_parser("sheet"); p.add_argument("video"); p.add_argument("--out", required=True); p.add_argument("--from", dest="frm", type=float, default=0)
    p.add_argument("--to", type=float); p.add_argument("--step", type=float); p.add_argument("--exact", action="store_true", help="the picture of each time itself, also with long steps"); p.add_argument("--cols", type=int, default=10); p.add_argument("--no-times", action="store_true"); p.set_defaults(f=cmd_sheet)
    p = sp.add_parser("blind"); p.add_argument("film"); p.add_argument("--ref", nargs="+", required=True); p.add_argument("--out", default="review/blind")
    p.add_argument("--n", type=int, default=5); p.add_argument("--seed", type=int, default=7); p.set_defaults(f=cmd_blind)
    a = ap.parse_args(); priority.apply(); a.f(a)
