"""what_of.py - the shares of "## Materials" (DNA.md), counted and not guessed: pictures at even distances over whole videos of the channel, numbered on sheets; somebody says of each number what it is, the program counts.

    python materials_check.py sheet reap/full/*.mp4 [--out reap] [--many 120]      -> reap/what_1.jpg ... (40 pictures each) + reap/what.txt to fill in
    python materials_check.py count reap/what.txt                                  -> the lines for DNA.md, largest first

what.txt, one line a material, its numbers behind it (ranges allowed):   footage: 1-9 14 17-22      slips of paper: 10-13      other: 15      left out: 16 (adverts, logos)"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

W, H, COLS, PAGE = 384, 216, 8, 40


def seconds(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    try:
        return float(r.stdout.strip())
    except ValueError:
        sys.exit(f"{f}: no video that can be read")


def picture(x):
    from PIL import Image
    f, t = x
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-noaccurate_seek", "-skip_frame", "nokey", "-ss", f"{t:.2f}", "-i", str(f), "-frames:v", "1", "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:-1:-1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL)
    return Image.frombytes("RGB", (W, H), r.stdout) if len(r.stdout) == W * H * 3 else None


def sheet(files, out, many=120):
    """the videos share the pictures by their length; the first and the last seconds (logo, end card) are left out"""
    from PIL import Image, ImageDraw
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    L = [(f, seconds(f)) for f in files]
    whole = sum(d for _, d in L) or 1
    at = []
    for f, d in L:
        n = max(1, round(many * d / whole))
        a, b = min(3, d * .02), d - min(20, d * .05)
        at += [(f, a + (b - a) * (k + .5) / n) for k in range(n)]
    with ThreadPoolExecutor(6) as ex:
        P = [(x, im) for x, im in zip(at, ex.map(picture, at)) if im]
    names = []
    for p in range(0, len(P), PAGE):
        part = P[p:p + PAGE]
        s = Image.new("RGB", (COLS * W // 2, -(-len(part) // COLS) * (H // 2 + 2)), "#111")
        d = ImageDraw.Draw(s)
        for k, ((f, t), im) in enumerate(part):
            x, y = k % COLS * (W // 2), k // COLS * (H // 2 + 2)
            s.paste(im.resize((W // 2 - 2, H // 2)), (x, y))
            d.rectangle((x, y, x + 12 + 9 * len(str(p + k + 1)), y + 19), fill="#000")
            d.text((x + 4, y + 1), str(p + k + 1), fill="#ffe000", font_size=16)
        names.append(out / f"what_{p // PAGE + 1}.jpg")
        s.save(names[-1], quality=90)
    t = out / "what.txt"
    if not t.exists():
        t.write_text(f"# {len(P)} pictures at even distances over {len(L)} videos. One line a material, the way the channel uses it, with its numbers: every number once\n# footage: 1-9 14 17-22\n# left out: 16 (adverts of a sponsor, logos: they do not count)\n", encoding="utf-8")
    print(f"{len(P)} pictures of {len(L)} videos: {' '.join(str(x) for x in names)}\nLook at them, write into {t} which number is what, then: materials_check.py count {t}")
    return len(P)


def numbers(text):
    return [n for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", text) for n in range(int(a), int(b or a) + 1)]


def count(path):
    head, got = Path(path).read_text(encoding="utf-8"), {}
    n = int((re.search(r"^# (\d+) pictures", head, re.M) or [0, 0])[1])
    for line in head.splitlines():
        m = re.match(r"\s*-?\s*([^#:]+?)\s*:\s*([\d\s,-]+)(?:\(.*)?$", line)
        if m:
            got.setdefault(m[1].lower(), []).extend(numbers(m[2]))
    every = [x for v in got.values() for x in v]
    n, out = n or max(every, default=0), len(got.pop("left out", []))
    twice, lost = sorted({x for x in every if every.count(x) > 1}), sorted(set(range(1, n + 1)) - set(every))
    if twice or lost or not every or max(every) > n:
        print("STOP " + "; ".join(x for x in (f"named twice: {' '.join(map(str, twice))}" if twice else "", f"not named: {' '.join(map(str, lost))}" if lost else "", f"there are only {n} pictures" if every and max(every) > n else "") if x))
        return 1
    for k, v in sorted(got.items(), key=lambda q: -len(q[1])):
        print(f"- {k}: {100 * len(v) / (n - out):.0f} %")
    if not any(k.startswith("3d") for k in got):
        print("- 3d: none")
    print(f"({n - out} pictures: one of them is {100 / max(1, n - out):.1f} %)")
    return 0


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="materials_check.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="do", required=True)
    a = s.add_parser("sheet"); a.add_argument("videos", nargs="+"); a.add_argument("--out", default="reap"); a.add_argument("--many", type=int, default=120)
    b = s.add_parser("count"); b.add_argument("file")
    q = ap.parse_args(argv)
    if q.do == "sheet":
        from glob import glob
        files = [Path(f) for v in q.videos for f in (sorted(glob(v)) or [v])]
        return 0 if sheet(files, q.out, q.many) else 1
    return count(q.file)
