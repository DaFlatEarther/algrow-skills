"""empty_share.py - how much of a film is empty: white, paper or one flat colour with nothing on it (rule R37)

A plan can say "photos" and the picture is still a slip on white. So the finished pictures are measured, and held against the channel's own, never against a taste:

    empty_pct         % of the pictures in which 40 % of the frame is white or paper without any detail
    empty_fifth_pct   the same with a fifth of the frame
    one_colour_pct    % of the pictures in which 40 % of the frame is one flat colour, neither pale nor nearly black
    black_flat_pct    the same in nearly black: said, never a stop (night, space and the bars of an old film are black too; black cards have rule R19)

The channel: `fingerprint.py measure` (key pictures of its whole videos, seconds a video) writes them into fingerprint.json; an older kit gets them with
`fingerprint.py empty VIDEO... --into style/fingerprint.json`. The film: `stills_check.py check` on its stills, `stills_check.py empty PROJECT` with stills it takes
itself (also when only some scenes stand), fast_render.py and local_render.py before they film a whole film, `fingerprint.py gate` on the finished one. `fast_render.py --watch`
films scene by scene and does not ask: the call that joins the film does.
What stops: more than 1.6 times the emptiest video of the channel, and 8 points more. It then says how many scenes bring the film back to the channel, not to the limit."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

W, H, B = 192, 108, 6                               # the small picture, and the side of its blocks
KEYS = {"empty_pct": "40 % of the frame or more is empty white or paper", "empty_fifth_pct": "a fifth of the frame or more is empty white or paper", "one_colour_pct": "40 % of the frame or more is one flat colour"}
SAID = "black_flat_pct"
TIMES, POINTS, BACK = 1.6, 8.0, 3.0
AT = (.2, .5, .85)                                  # where in a scene its stills are taken


def of(a):
    """a picture of 192 x 108 (RGB) -> (share of white or paper without detail, share of its largest flat colour, how bright that colour is)"""
    g = np.asarray(a)[:H, :W, :3].astype(np.float32).reshape(H // B, B, W // B, B, 3).transpose(0, 2, 1, 3, 4).reshape(-1, B * B, 3)
    y, c = g.mean(2), g.mean(1)
    sd, m, sat = y.std(1), y.mean(1), c.max(1) - c.min(1)
    pale = float(((sd < 2.2) & (m > 205) & (sat < 22)).mean())
    q = c[sd < 1.6]
    if not len(q):
        return pale, 0.0, 0.0
    k = np.round(q / 16).astype(int) @ np.array([10000, 100, 1])
    v, n = np.unique(k, return_counts=True)
    mid = q[k == v[n.argmax()]].mean(0)
    return pale, float((np.abs(q - mid).max(1) < 16).sum() / len(g)), float(mid.mean())


def of_image(im):
    """a still of any size (PIL)"""
    from PIL import Image
    return of(np.asarray(im.convert("RGB").resize((W, H), Image.BOX)))


def of_video(v, every=None):
    """[of()] of the key pictures of a video, or of one picture every `every` seconds"""
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *([] if every else ["-skip_frame", "nokey"]), "-threads", "3", "-i", str(v), "-an", "-vf", (f"fps=1/{every}," if every else "") + f"scale={W}:{H}:flags=area",
                        "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    n = W * H * 3
    return [of(np.frombuffer(r[k:k + n], np.uint8).reshape(H, W, 3)) for k in range(0, len(r) - n + 1, n)]


def is_(x):
    """of() -> which of the four things this picture is"""
    pale, one, light = x
    return {"empty_pct": pale > .4, "empty_fifth_pct": pale > .2, "one_colour_pct": one > .4 and pale <= .4 and light >= 20, SAID: one > .4 and light < 20}


def numbers(shares, weights=None):
    """[of()] -> {"empty_pct": ...}; weights: the seconds each picture stands for"""
    if not shares:
        return {}
    w = np.asarray(weights if weights is not None else [1.0] * len(shares), float)
    L = [is_(x) for x in shares]
    return {k: round(100 * float((w * [q[k] for q in L]).sum() / w.sum()), 1) for k in (*KEYS, SAID)}


def over(film, ref):
    """[(key, film, the channel's highest)] that are too much. ref: the "range" of fingerprint.json"""
    return [(k, film[k], ref[k][1]) for k in KEYS if k in ref and k in film and film[k] > TIMES * ref[k][1] and film[k] >= ref[k][1] + POINTS]


OLD = ("the kit's fingerprint.json does not say how empty the channel's pictures are (measured by an older version): `fingerprint.py empty reap/full/*.mp4 --into style/fingerprint.json` adds it in seconds. "
       "Until then nobody has compared the empty pictures")
DO = "put what stands on them into a real picture (held, printed, stuck on, in the place), or fill the frame with the thing itself"


SORT = ("Look at them on one sheet and sort. Keep a scene where something HAPPENS to a real object, and a screen or a form everybody knows that is well drawn and nearly fills the frame. "
        "Change those that are only words, a number, a price or a slip on an empty ground: " + DO)


def enough(rows, ref, ids):
    """how many of the emptiest scenes have to become full pictures until the film is as full as the channel (its emptiest video, 3 points more)"""
    keys = [k for k, *_ in over(numbers([x for _, _, L in rows for x in L], [s / len(L) for _, s, L in rows for _ in L]), ref)]
    left = dict((i, (s, L)) for i, s, L in rows)
    for n, i in enumerate(ids, 1):
        left[i] = (left[i][0], [(0.0, 0.0, 128.0)])
        now = numbers([x for s, L in left.values() for x in L], [s / len(L) for s, L in left.values() for _ in L])
        if all(now[k] <= ref[k][1] + BACK for k in keys):
            return n
    return len(ids)


def judge(rows, ref):
    """rows: [(scene id, seconds, [of()])] -> (what stops, notes, the film's numbers). The worst scenes are named, the longest empty ones first"""
    pics = [(x, s / len(L)) for _, s, L in rows for x in L]
    film = numbers([x for x, _ in pics], [w for _, w in pics])
    if not any(k in (ref or {}) for k in KEYS):
        return [], [OLD], film
    stop, bad = [], over(film, ref)
    if bad:
        k = bad[0][0]
        worst = sorted(((s * np.mean([is_(x)[k] for x in L]) * (.3 + np.mean([x[1 if k == "one_colour_pct" else 0] for x in L])), i) for i, s, L in rows), reverse=True)
        ids = [i for v, i in worst if v > 0]
        need = enough(rows, ref, ids)
        stop.append("; ".join(f"in {f:.0f} % of the film {KEYS[k]} (the channel's emptiest video: {c:.0f} %)" for k, f, c in bad)
                    + f". About {need} of these {len(ids)} have to change, not all: {', '.join(ids[:24])}{f' and {len(ids) - 24} more' if len(ids) > 24 else ''} (the emptiest first). {SORT}")
    note = []
    if SAID in ref and film.get(SAID, 0) > TIMES * ref[SAID][1] and film[SAID] >= ref[SAID][1] + POINTS:
        note.append(f"{film[SAID]:.0f} % of the film is mostly plain black, the channel's darkest video has {ref[SAID][1]:.0f} %: fine for night and space, else see R19")
    return stop, note, film


# ------------------------------------------------------------------ the film before it is filmed
def style_range(project, style=None):
    """the channel's numbers for a film's project folder, or None when no kit is there"""
    import origin_check
    pack = None if style else origin_check.find_pack(Path(project).resolve().parent)
    f = Path(style).parent / "fingerprint.json" if style else pack and pack.parent / "fingerprint.json"
    try:
        return json.loads(Path(f).read_text(encoding="utf-8")).get("range")
    except (OSError, ValueError, TypeError):
        return None


def _shots(project):
    """[(id, start, end)] of a booked project, or of the scenes written so far"""
    f = Path(project) / "shots.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        return [(r["id"], r["start_f"] / d.get("fps", 30), r["end_f"] / d.get("fps", 30)) for r in d.get("shots") or []]
    R = [json.loads(p.read_text(encoding="utf-8")) for p in (Path(project) / "build" / "shots").glob("*.json")]
    import film_rate
    rate = film_rate.of(project)
    return sorted(((r["id"], r["start_f"] / rate, r["end_f"] / rate) for r in R), key=lambda x: x[1])


def _key(project, i):
    f = Path(project) / "compositions" / f"{i}.html"
    return hashlib.sha1(f.read_bytes()).hexdigest() if f.exists() else ""


def of_project(project, stills=None, video=None, say=print):
    """[(id, seconds, [of()])] of every scene: from a film, from a folder of stills at-<second>s.png, or from stills taken now (look.py; only the scenes whose page has changed since)"""
    P, S = Path(project).resolve(), _shots(project)
    at = lambda a, b: [round((b - a) * k, 2) for k in AT]
    if video:
        fps = 5
        all_ = of_video(video, 1 / fps)
        return [(i, b - a, [all_[min(len(all_) - 1, int((a + t) * fps))] for t in at(a, b)]) for i, a, b in S] if all_ else []
    if stills:
        from PIL import Image
        files = sorted((float(m[1]), f) for f in Path(stills).glob("at-*s.*") if (m := re.match(r"at-([\d.]+)s\.(?:png|jpg)$", f.name)))
        got = [(i, b - a, [of_image(Image.open(f)) for t, f in files if a <= t < b]) for i, a, b in S]
        return [x for x in got if x[2]]
    keep = P / "audit" / "empty.json"
    try:
        old = json.loads(keep.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    old = old if isinstance(old, dict) else {}
    todo = [(i, a, b) for i, a, b in S if (P / "compositions" / f"{i}.html").exists() and ((old.get(i) or {}).get("key") != _key(P, i) or not all((keep.parent / f).exists() for f in old[i].get("pics") or ["-"]))]
    if todo:
        from PIL import Image
        keep.parent.mkdir(parents=True, exist_ok=True)
        sheet = keep.with_name("empty.jpg")
        keys = {i: _key(P, i) for i, *_ in todo}
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "look.py"), "stills", str(P), *(f"{i}@{','.join(f'{t:g}' for t in at(a, b))}" for i, a, b in todo), "--cols", "6", "--out", str(sheet)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        lost = r.stderr.strip()[-300:] if r.returncode else ""
        L = {}
        for x in json.loads(sheet.with_suffix(".json").read_text(encoding="utf-8")) if sheet.with_suffix(".json").exists() else []:
            im = Image.open(sheet.with_name(x["file"])).convert("RGB").crop((x["x"], x["y"], x["x"] + x["w"], x["y"] + x["h"]))
            f = keep.parent / "empty" / f"{x['id']}_{len(L.setdefault(x['id'], []))}.jpg"      # each scene's own stills: the sheet holds only the scenes that changed
            f.parent.mkdir(exist_ok=True)
            im.save(f, quality=90)
            L[x["id"]].append(([round(v, 4) for v in of_image(im)], f"empty/{f.name}"))
        old.update({i: dict(key=keys[i], at=[v for v, _ in L[i]], pics=[f for _, f in L[i]]) for i in keys if i in L})
        keep.write_text(json.dumps(old), encoding="utf-8")
        if lost:
            say(f"stills for the empty pictures: {lost}")
    return [(i, b - a, [tuple(v) for v in old[i]["at"]]) for i, a, b in S if (old.get(i) or {}).get("at") and old[i]["key"] == _key(P, i)]


def stills_of(project):
    """{scene: [the pictures the last look at the scenes took of it, at AT of its length]}, only of scenes whose page is still the same"""
    P = Path(project).resolve()
    try:
        old = json.loads((P / "audit" / "empty.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    L = {i: [P / "audit" / f for f in x.get("pics") or []] for i, x in old.items() if isinstance(x, dict) and x.get("key") == _key(P, i)} if isinstance(old, dict) else {}
    return {i: fs for i, fs in L.items() if fs and all(f.exists() for f in fs)}


def beside(project, videos, rows, stills=None, video=None, n=10, shots=None):
    """PROJECT/audit/beside.jpg: ten pictures spread over the channel's videos (left) beside ten spread over the film (right)"""
    import glob
    from PIL import Image
    import fingerprint
    P, w, h = Path(project).resolve(), 480, 270
    V = [v for x in videos for v in (sorted(glob.glob(str(x))) or [x])]
    theirs = []
    for k in range(n):
        v = V[k % len(V)]
        raw = fingerprint.key_picture(v, fingerprint.duration(v) * (.08 + .84 * k / max(1, n - 1)))[1]
        if len(raw) == fingerprint.CELL:
            theirs.append(Image.fromarray(np.frombuffer(raw, np.uint8).reshape(180, 320, 3)[:, :, ::-1]).resize((w, h)))
    S = {i: (a, b) for i, a, b in shots or _shots(P)}
    ids = [i for i, *_ in rows]
    ids, ours = [ids[round(k * (len(ids) - 1) / max(1, n - 1))] for k in range(min(n, len(ids)))], []
    took = {} if stills or video else stills_of(P)
    for i in dict.fromkeys(ids):
        a, b = S[i]
        m = (a + b) / 2
        if video:
            raw = fingerprint.stretch(video, m, 1, .2)[0][1]
            im = Image.fromarray(np.frombuffer(raw, np.uint8).reshape(180, 320, 3)[:, :, ::-1]) if len(raw) == fingerprint.CELL else None
        elif stills:
            f = min((f for f in Path(stills).glob("at-*s.*")), key=lambda f: abs(float(re.match(r"at-([\d.]+)s", f.name)[1]) - m), default=None)
            im = f and Image.open(f)
        else:
            im = Image.open(took[i][len(took[i]) // 2]) if took.get(i) else None
        if im:
            ours.append(im.convert("RGB").resize((w, h)))
    out = Image.new("RGB", (4 * w + 40, 5 * h), "#c8102e")
    for side, L in enumerate((theirs, ours)):
        for k, im in enumerate(L[:n]):
            out.paste(im, (side * (2 * w + 40) + k % 2 * w, k // 2 * h))
    f = P / "audit" / "beside.jpg"
    f.parent.mkdir(parents=True, exist_ok=True)
    out.save(f, quality=88)
    return f


def dismissed(project):
    """`- empty-share: why, in four words or more` in review/DISMISSED.md"""
    f = Path(project).resolve().parent / "review" / "DISMISSED.md"
    return bool(re.search(r"(?mi)^\s*-\s*empty-share\b[^:\n]*:\s*(?:\S+\s+){3,}\S", f.read_text(encoding="utf-8", errors="replace"))) if f.exists() else False


def require(project, style=None, say=print):
    """before a whole film is filmed: stops (exit 1) when it is far emptier than the channel. No kit, or a kit without the numbers: a note, nothing else"""
    ref = style_range(project, style)
    if ref is None:
        return
    if not any(k in ref for k in KEYS):
        say(f"note: {OLD}")
        return
    try:
        rows = of_project(project, say=say)
    except Exception as e:                                                       # noqa: BLE001   the look of the pictures is not worth a film that does not start
        say(f"note: the empty pictures were not measured ({type(e).__name__}: {str(e)[:160]})")
        return
    stop, note, _ = judge(rows, ref) if rows else ([], ["no stills: the empty pictures were not measured"], {})
    for x in note:
        say(f"note: {x}")
    if stop and not dismissed(project):
        sys.exit(f"NOT FILMED: {stop[0]}. Or `- empty-share: why` in review/DISMISSED.md, after a look at ten pictures of the channel beside ten of these")
