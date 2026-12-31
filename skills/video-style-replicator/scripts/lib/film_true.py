"""film_true.py - is the finished film what the scenes show? A browser under load can lose the transparency of a cut-out or a part of a photo for some pictures; no program reports it, and a viewer sees a black box.

    python film_true.py PROJECT FILM.mp4                 every sudden change inside a scene, and the middle of each scene, held against a still of that scene -> the broken scenes (exit 1)
    python film_true.py PROJECT FILM.mp4 --repair OUT    films the broken scenes again on this computer and puts them in their place, to the picture; the sound of FILM is kept

About 30 s for five minutes of film. `pod_pipeline.py render` does it by itself after the download."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FF = ["ffmpeg", "-nostdin", "-v", "error"]
BAD = 45                                          # a block of the picture is this far off: a wrong picture, not another encoder or a neighbouring frame of footage (those stay under 30)


def shots(project):
    """[(scene, start, end)] as the film was really made: the hosts of index.html"""
    out = []
    for tag in re.findall(r"<div\b[^>]*data-composition-src=[^>]*>", (Path(project) / "index.html").read_text(encoding="utf-8")):
        A = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        out.append((Path(A["data-composition-src"]).stem, float(A["data-start"]), float(A["data-start"]) + float(A["data-duration"])))
    return out


def rate(film):
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,width,height", "-of", "json", str(film)], capture_output=True, text=True).stdout
    s = json.loads(q)["streams"][0]
    a, b = s["r_frame_rate"].split("/")
    return float(a) / float(b), s["width"], s["height"]


def pictures(film, a, b, size):
    w, h = size
    r = subprocess.run(FF + ["-threads", "2", "-ss", f"{a:.4f}", "-t", f"{b - a:.4f}", "-i", str(film), "-an", "-vf", f"scale={w}:{h}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                       stdin=subprocess.DEVNULL, capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, h, w, 3)


def moments(V, fps, most=6):
    """seconds of a scene worth a look: just after its greatest sudden changes, and its middle"""
    n, out = len(V), [len(V) // 2]
    if n > 5:
        h, w = V.shape[1] // 18 * 18, V.shape[2] // 24 * 24
        G = V[:, :h:2, :w:2, 1].astype(np.int16)
        D = np.abs(np.diff(G, axis=0)).reshape(n - 1, 9, G.shape[1] // 9, 12, G.shape[2] // 12).mean((2, 4)).reshape(n - 1, -1)
        m = np.sort(D, 1)[:, -6:].mean(1)
        L = sorted((i for i in range(1, n - 3) if m[i] > 26 and m[i] > 3 * np.median(m[max(0, i - 8):i + 9])), key=lambda i: -m[i])
        kept = []
        for i in L:
            if all(abs(i - j) > 3 for j in kept) and len(kept) < most:
                kept.append(i)
        out += [i + 4 for i in kept]                                              # the neighbours a still is held against must all lie behind the change
    return sorted({float(f"{min(x, n - 2) / fps:.5g}") for x in out})


def far(A, N):
    """how far the worst part of a still is from the film at this picture or a neighbour"""
    h, w = A.shape[0] // 27 * 27, A.shape[1] // 24 * 24
    return min(float(np.sort(np.abs(P.astype(int) - A).max(2)[:h, :w].reshape(27, h // 27, 24, w // 24).mean((1, 3)).ravel())[-12:].mean()) for P in N)


def broken(project, film):
    """[(scene, start, end, [seconds of the film])], how many moments were compared"""
    from PIL import Image
    fps, w, h = rate(film)
    size, S = ((480, max(2, round(480 * h / w / 2) * 2)) if w >= h else (270, max(2, round(270 * h / w / 2) * 2))), shots(project)

    def read(s):
        V = pictures(film, s[1], s[2], size)
        return {t: V[max(0, round(t * fps) - 2):round(t * fps) + 3].copy() for t in moments(V, fps)} if len(V) else {}
    with ThreadPoolExecutor(5) as ex, tempfile.TemporaryDirectory() as d:
        M = list(ex.map(read, S))
        for k in range(0, len(S), 60):                                            # the command line of Windows is short
            r = subprocess.run([sys.executable, str(HERE.parent / "look.py"), "stills", str(project), *[f"{s[0]}@{','.join(f'{t:g}' for t in m)}" for s, m in zip(S[k:k + 60], M[k:k + 60]) if m],
                                "--out", str(Path(d) / f"sheet{k}.jpg"), "--full", d, "--jpg"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                raise SystemExit(f"film_true: the stills of the scenes failed, nothing is proved: {(r.stdout + r.stderr).strip()[-300:]}")
        out, seen = [], 0
        for s, m in zip(S, M):
            bad = []
            for t, N in m.items():
                p = Path(d) / f"{s[0]}_{t:g}.jpg"
                if p.exists():
                    seen += 1
                    v = far(np.asarray(Image.open(p).convert("RGB").resize(size, Image.BOX)).astype(int), N)
                    if os.environ.get("FILM_TRUE_SHOW") and v > 20:
                        print(f"  {s[0]} {t:g} {v:.0f}")
                    moving = max(far(N[j].astype(int), N[j + 1:j + 2]) for j in range(len(N) - 1)) if len(N) > 1 else 0
                    if v > max(BAD, 1.2 * moving + 20):                           # in a fast movement a still is never the same to the pixel
                        bad.append(round(s[1] + t, 2))
            if bad:
                out.append((*s, bad))
        want = sum(map(len, M))
        if seen < want:
            print(f"  {want - seen} of {want} moments had no still: those scenes were not compared")
        return out, seen


def repair(project, film, bad, out):
    """the broken scenes filmed again here, each in the place of the old one; one encode of the whole, so that every player takes it"""
    fps, _, _ = rate(film)
    with tempfile.TemporaryDirectory() as d:
        inp, seg, last = ["-i", str(film)], [], 0
        for n, (i, a, b, _) in enumerate(bad, 1):
            A, B = round(a * fps), round(b * fps)
            r = subprocess.run([sys.executable, str(HERE.parent / "fast_render.py"), str(project), "--range", f"{A / fps:.4f}", f"{B / fps:.4f}", "--fps", f"{fps:g}", "--out", str(Path(d) / str(n)),
                                "--fade", "0", "--black", "0"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
            new = sorted((Path(d) / str(n)).glob("range_*.mp4"))
            if not new:
                raise SystemExit(f"film_true: {i} could not be filmed here: {(r.stdout + r.stderr).strip()[-300:]}")
            inp += ["-i", str(new[0])]
            if A > last:
                seg.append((0, last, A))
            seg.append((n, 0, B - A))
            last = B
        seg.append((0, last, 10 ** 8))
        olds = [k for k, s in enumerate(seg) if s[0] == 0]
        fc = [f"[0:v]split={len(olds)}" + "".join(f"[m{k}]" for k in olds)]
        fc += [f"[{f'm{k}' if s[0] == 0 else f'{s[0]}:v'}]trim=start_frame={s[1]}:end_frame={s[2]},setpts=PTS-STARTPTS,format=yuv420p[s{k}]" for k, s in enumerate(seg)]
        fc.append("".join(f"[s{k}]" for k in range(len(seg))) + f"concat=n={len(seg)}:v=1:a=0,fps={fps:g}[v]")
        subprocess.run(FF + ["-y", *inp, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "0:a?", "-c:a", "copy", "-c:v", "libx264", "-crf", "16", "-preset", "faster", "-colorspace", "bt709",
                             "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", str(out)], stdin=subprocess.DEVNULL, check=True)


def say(project, film):
    bad, seen = broken(project, film)
    for i, a, b, at in bad:
        print(f"  BROKEN PICTURE {i}: the film shows something else than the scene at {', '.join(f'{int(t // 60)}:{t % 60:05.2f}' for t in at[:4])}")
    print(f"FILM = SCENES: {seen} moments compared, " + (f"{len(bad)} scene(s) broken by the render" if bad else "all the same"))
    return bad


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("film"); ap.add_argument("--repair", metavar="OUT")
    a = ap.parse_args()
    bad = say(a.project, a.film)
    if bad and a.repair:
        repair(a.project, a.film, bad, a.repair)
        print(f"{a.repair}: {len(bad)} scene(s) filmed again and put in their place")
        bad = say(a.project, a.repair)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
