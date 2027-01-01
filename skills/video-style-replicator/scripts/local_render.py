"""local_render.py - render a shot-book film on THIS machine, in parts that run side by side.

    python local_render.py project --out project/renders [--parts 12] [--at-once 3] [--workers 3] [--only 2,5] [--resume]

First it asks origin_check.py (rule R20): placeholder text filling the frame stops it, nothing else does.
The film is split at shot starts that no other shot lies over, so a card can light up over the end of the shot before it.
A short or failed part is made again once. Writes OUT/part1.mp4 ... and project/parts.json for finish_film.py.
--resume goes on where a stopped render was: a part that is whole and newer than the project is kept.
Somebody works on the PC: `lib/priority.py power light` (one part, one worker, idle class); nobody is there: `power full`. Measured on an RTX 4060, 2 min 44 s of film: 12 parts, 3 at once, 3 min 20 s.
"""
import argparse, json, os, re, shutil, subprocess, sys, time, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "lib")]
import origin_check, pod_side, priority

HF = "hyperframes@0.8.162"


def frames(f):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True).stdout.strip().split(",")[0]
    return int(o) if o.isdigit() else 0


FOOTAGE = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".m4a", ".mp3", ".wav", ".aac", ".flac", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")


def _clone(src, dst):
    """a copy of its own that takes no space until one of the two is changed (macOS, APFS); else OSError"""
    import ctypes
    clone = getattr(ctypes.CDLL(None, use_errno=True), "clonefile", None)
    if not clone or clone(os.fsencode(src), os.fsencode(dst), 0):
        raise OSError(ctypes.get_errno(), "no clone")


def _file(src, dst):
    try:
        return _clone(src, dst)
    except OSError:
        if not src.lower().endswith(FOOTAGE) or os.path.getsize(src) < 1_000_000:
            return shutil.copy2(src, dst)
    try:                                         # large footage isn't copied for every part: the same file
        os.link(src, dst)
    except OSError:                              # another disk
        os.symlink(src, dst)


def _own(src, dst, root, part, skip=(), seen=()):
    """SRC's content as DST's own files (_file). A link that leads out of the project stays a
    link, so HyperFrames judges it as it would in the project; a folder inside itself is left out"""
    real = os.path.realpath(src)
    if real in seen:
        return
    os.makedirs(dst, exist_ok=True)
    for e in os.scandir(src):
        to, new = os.path.realpath(e.path), os.path.join(dst, e.name)
        if e.name in skip or (part + os.sep).startswith(to + os.sep):   # the output lies in it
            continue
        if e.is_symlink() and not to.startswith(root + os.sep):
            os.symlink(to, new)
        elif os.path.isdir(to):
            _own(e.path, new, root, part, (), (*seen, real))
        elif os.path.isfile(to):
            _file(to, new)


def link(src, dst):
    """the part's folder: the project's files and folders, linked, with its own index.html"""
    if os.name != "nt":                          # new each time: an edited file, a removed one
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        root = os.path.realpath(src)
        return _own(root, dst, root, os.path.realpath(dst), ("renders", "parts", "index.html", "stills", "audit", "build", ".hyperframes"))
    dst.mkdir(parents=True, exist_ok=True)
    for x in src.iterdir():
        t = dst / x.name
        if x.name in ("renders", "parts", "index.html", "stills", "audit", "build", ".hyperframes") or t.exists():
            continue
        if x.is_dir() and os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(t), str(x.resolve())], capture_output=True, check=True)
        elif x.is_dir():
            t.symlink_to(x.resolve(), target_is_directory=True)
        else:
            shutil.copy2(x, t)


PROBE = (Path(__file__).resolve().parent / "lib" / "gpu_probe.mjs").as_uri()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--out", required=True); ap.add_argument("--parts", type=int, default=12)
    light = priority.power() == "light"; ap.add_argument("--at-once", type=int, default=1 if light else 3); ap.add_argument("--workers", type=int, default=1 if light else 3)
    ap.add_argument("--only", default="", help="part numbers to make again"); ap.add_argument("--resume", action="store_true", help="keep the parts that are whole and newer than the project"); ap.add_argument("--fps", type=int, default=30); ap.add_argument("--quality", default="looks")
    a = ap.parse_args()
    P, OUT = Path(a.project).resolve(), Path(a.out).resolve(); priority.apply(); priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))      # below normal, and no efficiency mode for the browsers
    import host
    host.no_export(P)
    origin_check.require(P)
    if not a.only:
        import empty_share; empty_share.require(P)      # rule R37: not emptier than the channel
    OUT.mkdir(parents=True, exist_ok=True)
    idx = (P / "index.html").read_text(encoding="utf-8"); clips = []
    total = round(float(re.search(r'id="stage"[^>]*data-duration="([\d.]+)"', idx).group(1)) * a.fps)
    for m in pod_side.CLIP_RE.finditer(idx):
        d = m.group(0); s = round(float(re.search(r'data-start="([\d.]+)"', d).group(1)) * a.fps)
        clips.append((s, s + round(float(re.search(r'data-duration="([\d.]+)"', d).group(1)) * a.fps), d))
    cut = pod_side.split_parts(clips, total, a.parts, total)
    (P / "parts.json").write_text(json.dumps({"fps": a.fps, "total": total / a.fps, "parts": [
        {"part": k, "t0": x / a.fps, "t1": y / a.fps, "dur": (y - x) / a.fps, "pre": 0} for k, (x, y) in enumerate(cut, 1)]}, indent=1), encoding="utf-8")
    only = {int(x) for x in a.only.split(",") if x} or set(range(1, len(cut) + 1)); npx = shutil.which("npx"); T = time.time()
    newest = max(f.stat().st_mtime for f in [P / "index.html", *(P / "compositions").glob("*.html"), *P.glob("*.css")])

    def one(k):
        x, y = cut[k - 1]; d = OUT / "work" / f"p{k}"; out = OUT / f"part{k}.mp4"
        if a.resume and out.exists() and out.stat().st_mtime > newest and abs(frames(out) - (y - x)) <= 2:
            print(f"part {k}: kept", flush=True); return True
        link(P, d)
        (d / "index.html").write_text(pod_side.part_index(idx, clips, x, y, a.fps, x), encoding="utf-8")
        for go in (1, 2):
            t0 = time.time(); out.unlink(missing_ok=True)
            with open(d / f"render{go}.log", "w", encoding="utf-8") as log:
                rc = subprocess.run([npx, HF, "render", ".", "--fps", str(a.fps), "--quality", a.quality, "--workers", str(a.workers), "--gpu", "--browser-timeout", "180",
                                     "--output", str(out), "--quiet"], cwd=d, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS="240000", NODE_OPTIONS=(os.environ.get("NODE_OPTIONS", "") + " --import " + PROBE).strip())).returncode
            n = frames(out) if out.exists() else 0
            slow = n and b"x264 - core" in out.open("rb").read(40_000_000)      # the encode fell back to the processor
            print(f"part {k}: {n}/{y - x} frames, {time.time() - t0:.0f} s (exit {rc}, attempt {go}), encoded on the {'CPU: slower, close other programs that use the card' if slow else 'GPU'}", flush=True)
            if rc == 0 and abs(n - (y - x)) <= 2:
                return True
        return False

    with ThreadPoolExecutor(a.at_once) as ex:
        ok = list(ex.map(one, sorted(only)))
    print(f"{sum(ok)} of {len(ok)} parts in {time.time() - T:.0f} s"); sys.exit(0 if all(ok) else 1)


if __name__ == "__main__":
    main()
