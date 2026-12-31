"""doubled.py - does a clip show two pictures at once? A take made slower by mixing its neighbours (ffmpeg's framerate, tblend, minterpolate mi_mode=blend) shows every word and edge twice.

    python doubled.py CLIP...        -> share of the pictures that are the mix of the one before and the one after (from .08 on it is seen)

A real picture between two others has the moving thing in between, once and sharp. A mixed one is their exact mean, with every moving edge there twice and half as strong.
Old films that were converted from 24 to 30 pictures have one such picture in five: that is their look, only our own files are judged (asset_check.py --used)."""
import re
import subprocess
import sys
from pathlib import Path

W, H, SEEN = 480, 270, .08
NOWIN = 0x08000000 if sys.platform == "win32" else 0


def share(f, seconds=8):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-t", str(seconds), "-i", str(f), "-an", "-vf", f"scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    n = len(r.stdout) // (W * H)
    if n < 6:
        return 0.0
    a, bad = np.frombuffer(r.stdout, np.uint8, n * W * H).reshape(n, H, W), 0
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
    for k in range(1, n - 1):
        A, B = a[k - 1], a[k + 1]
        d = cv2.absdiff(A, B)
        if (d > 20).mean() < .01:
            continue
        v = flow.calc(A, B, None)
        far = np.hypot(v[..., 0], v[..., 1])
        moves = (d > 20) & (far > 2) & (far < 40)
        if moves.mean() < .006:
            continue
        edges = lambda z: float((cv2.Sobel(z, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(z, cv2.CV_32F, 0, 1) ** 2)[moves].mean())  # noqa: B023, E731
        mean = np.abs(a[k].astype(np.float32) - (A.astype(np.float32) + B) / 2)[moves].mean() / d[moves].mean()
        bad += mean < .16 and edges(a[k]) < .8 * max(1.0, (edges(A) + edges(B)) / 2)
    return bad / n


def own_clips(project):
    """the clips the scenes show that no cutter of the skill has made: no line in mat/clips_cut.md, no still made to move"""
    pr = Path(project)
    cut = pr.parent / "mat" / "clips_cut.md"
    known = cut.read_text(encoding="utf-8", errors="replace") if cut.exists() else ""
    docs = "".join(f.read_text(encoding="utf-8", errors="replace") for f in (pr / "compositions").glob("*.html"))
    return [pr / "assets" / n for n in sorted(set(re.findall(r"assets/([\w.-]+\.mp4)", docs))) if known and n not in known and not re.search(r"_far\d+_\d+\.mp4$", n) and (pr / "assets" / n).exists()]


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(f"{share(f):.2f} {f}")
