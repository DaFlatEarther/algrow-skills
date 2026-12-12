"""Loop / repeat / freeze scan of a rendered film (numpy).
Per shot (between picture cuts): a frame that matches (mean abs diff < 2 on 64x36 grey) a frame >= 0.3 s earlier in the
same shot, with motion in between, is a loop or a repeat; >= 0.3 s with no change after motion is a freeze.
Both are blockers. usage: python loop_scan.py VIDEO [--offset S] [--designed designed.json] > loops.json"""
import json, subprocess, sys
import numpy as np

W, H, FPS = 64, 36, 30.0


def main():
    path = sys.argv[1]
    off = float(sys.argv[sys.argv.index("--offset") + 1]) if "--offset" in sys.argv else 0.0
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"scale={W}:{H}:flags=area,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    a = np.frombuffer(p.stdout, np.uint8)
    n = a.size // (W * H)
    fr = a[: n * W * H].reshape(n, W * H).astype(np.float32)
    md = np.r_[0, np.abs(np.diff(fr, axis=0)).mean(axis=1)]
    cuts = [0] + [k for k in range(1, n) if md[k] > 22] + [n]
    loops, freezes = [], []
    for s0, s1 in zip(cuts[:-1], cuts[1:]):
        if s1 - s0 < 12:
            continue
        seg = fr[s0:s1]
        k = 9
        while k < len(seg):
            d = np.abs(seg[: k - 8] - seg[k]).mean(axis=1)          # against every frame >= 9 frames (0.3 s) earlier
            hit = None
            if seg[k].std() < 10:                                    # a flat white / dark page: nothing to replay
                k += 1
                continue
            for jj in np.nonzero(d < 2.0)[0][::-1]:
                jj = int(jj)
                # a real replay: substantial motion between the two (sum of frame diffs) and >= 3 consecutive matching frames
                if md[s0 + jj + 1: s0 + k + 1].sum() < 25:
                    continue
                if k + 2 < len(seg) and all(np.abs(seg[jj + q] - seg[k + q]).mean() < 2.0 for q in (1, 2)):
                    hit = jj
                    break
            if hit is not None:
                loops.append({"t": round(off + (s0 + k) / FPS, 2), "matches": round(off + (s0 + hit) / FPS, 2)})
                k += 30
                continue
            k += 1
        k = 15
        while k < len(seg) - 9:
            if md[s0 + k + 1: s0 + k + 10].max() < 0.25 and np.median(md[s0 + k - 14: s0 + k + 1]) > 1.5:
                freezes.append(round(off + (s0 + k) / FPS, 2)); k += 30
            else:
                k += 1
    print(json.dumps({"frames": int(n), "shots": len(cuts) - 1, "loops": loops, "freezes": freezes,
                      "blocking": len(loops) + len(freezes)}, indent=0))


if __name__ == "__main__":
    main()
