#!/usr/bin/env python3
"""
fast_render.py - a whole film, or a range of it, on THIS machine, in several kept browsers side by side (the engine of look.py).

    python fast_render.py PROJECT --out PROJECT/renders [--browsers 6] [--fps 30]      -> renders/part1.mp4 + PROJECT/parts.json
    python fast_render.py PROJECT --out PROJECT/renders --range 1:02.5 1:07.5          -> renders/range_62.50_67.50.mp4
    python fast_render.py PROJECT --check                                              -> can this film be made here? (seconds)

The film (index.html of a shotbook project) is cut into pieces of a few seconds; every browser takes the next piece, sets the
scenes to the exact time of each picture and photographs it; the pieces are joined without encoding again. Scenes that lie over
one another (a card that lights up over the end of the shot before) are filmed together. finish_film.py takes it from there.
Go on after a stop, or after a change: call it again. A piece is kept as long as its scenes, their pictures and clips, the theme
and the settings are the same (OUT/pieces/), so a corrected shot costs only its own seconds. --fresh makes everything again.
--browsers   how many at once; without it by the free memory (about 1 GB each, 4 GB stay free) and the processor
--encoder    auto (the graphics card's h264_nvenc when it works, else libx264), nvenc or x264
It ends with OUT/film_sheet.jpg, the middle of every shot: look at it. Exit 1 when a file did not load or a piece is missing (the
film is not joined then), exit 3 when a scene needs HyperFrames' own runtime (Lottie, a scene inside a scene, ...): then
local_render.py makes the film; it is slower and always works.
Somebody works on the PC: --browsers 1 and VSR_PRIORITY=idle. First it asks origin_check.py (rule R20), like local_render.py.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "lib")]
import look  # noqa: E402
import priority  # noqa: E402

HOST = re.compile(r"<div\b[^>]*data-composition-src=[^>]*>\s*</div>")
ASSET = re.compile(r"assets/[^\s\"'()<>\\?#&;]+")
PIECE_S = 4.0


def frames(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(f)],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip().split(",")[0]
    return int(o) if o.isdigit() else 0


def codec(which, fps):
    """the same settings for every piece, or they cannot be joined without encoding again. No B-frames: a piece begins and ends clean"""
    both = ["-bf", "0", "-g", str(max(1, round(fps))), "-video_track_timescale", str(fps.numerator * 512)]
    card = ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "13", *both]
    if which != "x264":
        r = subprocess.run(look.FF + ["-f", "lavfi", "-i", "color=s=640x360:d=0.2", "-pix_fmt", "yuv420p", *card, "-f", "null", "-"], stdin=subprocess.DEVNULL, capture_output=True)
        if r.returncode == 0:
            return "nvenc", card
        if which == "nvenc":
            sys.exit("h264_nvenc does not work on this machine: " + r.stderr.decode(errors="replace")[-300:])
    return "x264", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", *both]


class Film:
    """index.html: the shots with their frames, and the stretches that can be filmed on their own"""

    def __init__(self, project, fps):
        self.P, self.fps = Path(project).resolve(), Fraction(fps).limit_denominator(1001)
        idx = (self.P / "index.html").read_text(encoding="utf-8")
        root = re.search(r"<[^>]*data-composition-id=[\"']main[\"'][^>]*>", idx)
        if not root:
            sys.exit(f"{self.P / 'index.html'}: no main composition: is it a film project?")
        self.f = lambda t: round(float(t) * self.fps)
        self.total, self.shots, self.why = self.f(look.attr(root.group(0), "data-duration")), [], []
        for m in HOST.finditer(idx):
            t = m.group(0)
            a = self.f(look.attr(t, "data-start") or 0)
            sc = look.Scene(self.P, look.attr(t, "data-composition-src"))
            b = min(self.total, a + self.f(look.attr(t, "data-duration") or sc.dur or 0))
            if b > a:
                self.shots.append((a, b, sc, t))
                if sc.needs_render():
                    self.why.append(f"{sc.name} holds {sc.needs_render()}")
        body = re.sub(r"<script.*?</script>|<!--.*?-->|<style.*?</style>", "", HOST.sub("", idx[root.end():]), flags=re.S)
        left = re.findall(r"<(?!/|br|link|meta)(\w+)[^>]*>", body)
        if left:
            self.why.append(f"index.html draws something itself ({', '.join(left[:4])}), outside the scenes")
        extra = re.sub(r"\s+", "", "".join(re.findall(r"<script[^>]*>(.*?)</script>", idx[root.end():], re.S)))
        if re.search(r"\.(to|from|fromTo)\(", extra):
            self.why.append("index.html moves something in its own timeline")
        self.shots.sort(key=lambda s: s[0])
        self.head = hashlib.sha1((re.search(r"<head[^>]*>(.*?)</head>", idx, re.S | re.I) or [""])[0].encode() + b"".join(
            f.read_bytes() for f in sorted(self.P.glob("*.css"))) + f"engine {look.ENGINE}".encode()).hexdigest()
        self.stamps = {}

    def stretches(self):
        """[(from, to)]: cut wherever no scene is on screen before AND after, so that whatever overlaps stays together"""
        cuts = sorted({0, self.total} | {x for a, b, *_ in self.shots for x in (a, b) if not any(p < x < q for p, q, *_ in self.shots)})
        return [(a, b) for a, b in zip(cuts, cuts[1:]) if b > a]

    def pieces(self, a0, b0):
        """each stretch inside a0..b0, in pieces of about PIECE_S seconds: a scene can be entered at any picture"""
        out, n = [], max(1, round(PIECE_S * self.fps))
        for a, b in self.stretches():
            a, b = max(a, a0), min(b, b0)
            if b > a:
                k = max(1, round((b - a) / n))
                e = [a + (b - a) * i // k for i in range(k + 1)]
                out += list(zip(e, e[1:]))
        return out

    def on(self, a, b):
        return [s for s in self.shots if s[0] < b and s[1] > a]

    def _stamp(self, rel):
        if rel not in self.stamps:
            try:
                st = (self.P / rel).stat()
                self.stamps[rel] = f"{rel}|{st.st_size}|{st.st_mtime_ns}"
            except OSError:
                self.stamps[rel] = f"{rel}|-"
        return self.stamps[rel]

    def key(self, a, b, how):
        """what this piece is made of: another key = film it again"""
        h = hashlib.sha1(f"{self.head}|{a}|{b}|{self.fps}|{how}".encode())
        for s, e, sc, t in self.on(a, b):
            h.update(f"{s}|{e}|{t}|{sc.sha1}".encode())
            plain = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "", sc.src)
            h.update("|".join(self._stamp(x) for x in sorted(set(ASSET.findall(plain)))).encode())
        return h.hexdigest()[:20]


def worker(out):
    """one browser: takes the next piece from the list until none is left"""
    def alone():                                   # the line to the caller breaks when it is stopped or killed: stop too, or two
        while os.read(0, 1):                       # renders would write the same pieces after the next call
            pass
        os._exit(1)
    threading.Thread(target=alone, daemon=True).start()
    out = Path(out)
    todo = json.loads((out / "todo.json").read_text(encoding="utf-8"))
    F, notes = Film(todo["project"], Fraction(todo["fps"])), {}
    with look.Lens() as lens:
        for a, b, key in todo["pieces"]:
            try:
                os.close(os.open(out / "claim" / key, os.O_CREAT | os.O_EXCL))
            except FileExistsError:
                continue
            f, on = out / f"{key}.mp4", F.on(a, b)
            if not on:                             # nothing on screen: black
                subprocess.run(look.FF + ["-f", "lavfi", "-i", f"color=black:s={todo['size'][0]}x{todo['size'][1]}:r={F.fps}", "-frames:v", str(b - a), "-vf", look.TO709, *todo["codec"], *look.BT709, str(f)],
                               stdin=subprocess.DEVNULL, check=True)
                (out / f"{key}.ok").write_text(json.dumps(dict(n=b - a, seconds=0)), encoding="utf-8")
                continue
            c = look.Clip(f, F.fps, todo["codec"])
            q = look.Job(look.Stage(F.P, [(sc, float(s / F.fps), float((e - s) / F.fps), t) for s, e, sc, t in on], "+".join(s[2].name for s in on)),
                         [float(i / F.fps) for i in range(a, b)], c.add)
            try:
                look.film([q], lens=lens)
                c.stop()
                rec = dict(n=b - a, seconds=round(q.seconds, 2), lost=q.lost, warn=q.warn, loose=q.loose, name=q.stage.name)
            except RuntimeError as e:
                rec = dict(error=str(e), name=q.stage.name)
            (out / f"{key}{'.bad' if rec.get('error') or rec['lost'] else '.ok'}").write_text(json.dumps(rec), encoding="utf-8")


def film_sheet(F, video, a0, b0, out):
    from PIL import Image
    S = [(s, e, sc) for s, e, sc, _ in F.on(a0, b0)]
    cols = 8 if len(S) > 24 else 5
    w, h = 1920 // cols, 1080 // cols

    def one(x):
        s, e, sc = x
        m = (max(s, a0) + min(e, b0)) // 2
        p = look.pull(video, float((m - a0) / F.fps) + .001, 1, 25., w, h)[0]
        t = float(m / F.fps)
        return look.tag(Image.fromarray(p) if p is not None else Image.new("RGB", (w, h), (90, 0, 0)), f"{sc.name} {int(t // 60)}:{t % 60:04.1f}", 12)
    with ThreadPoolExecutor(4) as ex:
        look.sheet(list(ex.map(one, S)), cols, out)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        priority.apply()
        return worker(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--out", help="the folder of the renders")
    ap.add_argument("--range", nargs=2, metavar=("FROM", "TO"), help="only this stretch of the film (seconds or m:ss)")
    ap.add_argument("--browsers", type=int, default=0)
    ap.add_argument("--fps", default="", help="default: the film's own (data-fps), else 30; 30000/1001 is understood")
    ap.add_argument("--encoder", choices=("auto", "nvenc", "x264"), default="auto")
    ap.add_argument("--fresh", action="store_true", help="make every piece again")
    ap.add_argument("--resume", action="store_true", help="always on: finished pieces are kept (accepted for old calls)")
    ap.add_argument("--check", action="store_true", help="only say whether every scene can be made here")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    priority.apply()
    P, T = Path(a.project).resolve(), time.time()
    fps = a.fps or look.attr((re.search(r"<[^>]*data-composition-id=[\"']main[\"'][^>]*>", look._read(P / "index.html")) or [""])[0], "data-fps") or "30"
    F = Film(P, Fraction(fps))
    if F.why:
        print("not here, use local_render.py: " + "; ".join(F.why[:8]))
        sys.exit(3)
    if a.check:
        print(f"{len(F.shots)} shots, {F.total} pictures, {float(F.total / F.fps):.2f} s: every scene can be made here")
        return
    if not a.out:
        sys.exit("--out DIR is missing")
    import origin_check
    origin_check.require(P)
    a0, b0 = (max(0, F.f(look.seconds(a.range[0]))), min(F.total, F.f(look.seconds(a.range[1])))) if a.range else (0, F.total)
    if b0 <= a0:
        sys.exit("the range is empty")
    OUT, W = Path(a.out).resolve(), Path(a.out).resolve() / "pieces"
    (W / "claim").mkdir(parents=True, exist_ok=True)
    mine = look._lock(W / "run.lock")              # held until this process ends
    if not mine:
        sys.exit(f"another render works in {OUT} already: wait for it, or give this one its own --out")
    enc, args = codec(a.encoder, F.fps)
    size = [F.shots[0][2].w, F.shots[0][2].h]
    plan = [(x, y, F.key(x, y, f"{args}{size}")) for x, y in F.pieces(a0, b0)]
    whole = lambda k: (W / f"{k}.ok").exists() and (W / f"{k}.mp4").exists()
    todo = [p for p in plan if a.fresh or not whole(p[2])]
    for x, y, k in todo:
        for ext in ("ok", "bad", "mp4"):
            (W / f"{k}.{ext}").unlink(missing_ok=True)
    for f in (W / "claim").iterdir():
        f.unlink()
    n = sum(y - x for x, y, _ in todo)
    N = max(1, min(len(todo), a.browsers or look.places(most=8)))
    print(f"{len(plan)} pieces, {b0 - a0} pictures at {F.fps} a second; {len(plan) - len(todo)} pieces kept, {n} pictures to make, {N} browser(s), {enc}", flush=True)
    if todo:
        todo.sort(key=lambda p: p[0] - p[1])      # the long ones first, so that all browsers end together
        (W / "todo.json").write_text(json.dumps(dict(project=str(P), fps=str(F.fps), size=size, codec=args, pieces=todo)), encoding="utf-8")
        env = dict(os.environ, VSR_BROWSERS=os.environ.get("VSR_BROWSERS") or str(N))
        ws = [subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(W)], stdin=subprocess.PIPE, env=env) for _ in range(N)]
        t0, told = time.time(), time.time()
        try:
            while any(w.poll() is None for w in ws):
                time.sleep(.3)
                if time.time() - told >= 15:
                    told = time.time()
                    done = sum(y - x for x, y, k in todo if whole(k))
                    left = f", about {(n - done) * (told - t0) / done / 60:.1f} min left" if done else ""
                    print(f"  {done} of {n} pictures, {told - t0:.0f} s{left}", flush=True)
        except KeyboardInterrupt:
            [w.terminate() for w in ws]
            sys.exit("stopped: the same command goes on from here")
        print(f"  {n} pictures in {time.time() - t0:.0f} s ({(time.time() - t0) / n:.3f} s a picture)", flush=True)
    bad, loose, warns = [], {}, []
    for x, y, k in plan:
        r = json.loads(look._read(W / f"{k}.ok") or look._read(W / f"{k}.bad") or "{\"error\": \"not made\"}")
        nm = r.get("name") or "black"
        if r.get("error") or r.get("lost"):
            bad.append(f"{float(x / F.fps):.2f} s, {nm}: " + (r.get("error") or "did not load: " + ", ".join(r["lost"][:4])))
        warns += [f"{nm}: {w}" for w in r.get("warn") or []]
        for l in r.get("loose") or []:
            loose.setdefault(l, set()).add(nm)
    for w in dict.fromkeys(warns):
        print("  " + w)
    for l, s in loose.items():
        print(f"  no font file in the project for {l} ({', '.join(sorted(s)[:5])}): the computer's own is used")
    if any(look.NOT_HERE in x for x in bad):
        print("not here, use local_render.py: " + "; ".join(x for x in bad if look.NOT_HERE in x)[:600])
        sys.exit(3)
    if bad:
        print(f"{len(bad)} piece(s) not whole, the film is not joined:\n  " + "\n  ".join(bad[:20]) + "\nrepair them and call the same command again")
        sys.exit(1)
    out = OUT / (f"range_{float(a0 / F.fps):.2f}_{float(b0 / F.fps):.2f}.mp4" if a.range else "part1.mp4")
    (W / "list.txt").write_text("".join(f"file '{k}.mp4'\n" for *_, k in plan), encoding="utf-8")
    subprocess.run(look.FF + ["-f", "concat", "-safe", "0", "-i", str(W / "list.txt"), "-c", "copy", "-video_track_timescale", str(F.fps.numerator * 512), "-movflags", "+faststart", str(out)],
                   stdin=subprocess.DEVNULL, check=True)
    got = frames(out)
    if got != b0 - a0:
        sys.exit(f"{out}: {got} pictures instead of {b0 - a0}: call it again with --fresh")
    if not a.range:
        d = float(F.total / F.fps)
        (P / "parts.json").write_text(json.dumps({"fps": float(F.fps) if F.fps.denominator > 1 else int(F.fps), "total": d, "parts": [{"part": 1, "t0": 0, "t1": d, "dur": d, "pre": 0}]}, indent=1), encoding="utf-8")
        keep = {k for *_, k in plan}
        for f in W.glob("*.*"):                    # pieces of older versions
            if f.suffix in (".mp4", ".ok", ".bad") and f.stem not in keep:
                f.unlink()
    shutil.rmtree(W / "claim", ignore_errors=True)
    film_sheet(F, out, a0, b0, OUT / ("film_sheet.jpg" if not a.range else out.stem + ".jpg"))
    print(f"{out}: {got} pictures, {float((b0 - a0) / F.fps):.2f} s of film, made in {time.time() - T:.0f} s. Look at {'film_sheet.jpg' if not a.range else out.stem + '.jpg'}")


if __name__ == "__main__":
    main()
