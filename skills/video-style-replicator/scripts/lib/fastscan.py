"""Cached moment search in long videos: each video is decoded once at 2 fps and every frame embedded once with the
same SigLIP model source.py subject uses; hard cuts are found once. After that, finding the best moment for a line is a
text embedding and a dot product (milliseconds) instead of ~160 fresh frame grabs + SigLIP passes per line.

  scan(path, text, need, k=3, avoid=None, prefer=None) -> [(start, score, length)]   (same contract as
  real_assets.scan_video, which it replaces through ra_fast.py)
Cache: <video dir>/../emb/<video name>.npz
"""
import subprocess, sys, threading
from pathlib import Path
import numpy as np

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import subject_check  # noqa: E402
import yt_fast  # noqa: E402

FPS = 2.0
_MEM, _LOCK = {}, threading.Lock()


def _probe(path):
    q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    w, h = (int(x) for x in q.stdout.strip().split(",")[:2])
    return w, h


def grid(path):
    path = Path(path)
    key = str(path.resolve())
    with _LOCK:
        if key in _MEM:
            return _MEM[key]
        cache = path.parent.parent / "emb" / (path.name + ".npz")
        if cache.exists() and cache.stat().st_mtime >= path.stat().st_mtime:
            z = np.load(cache)
            _MEM[key] = (z["t"], z["e"], list(z["cuts"]), float(z["dur"]))
            return _MEM[key]
        import torch
        from PIL import Image
        m = subject_check._load()
        proc = subject_check._M["p"]
        w, h = _probe(path)
        W, H = 384, max(2, int(round(384 * h / w / 2)) * 2)
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", f"fps={FPS},scale={W}:{H}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        a = np.frombuffer(p.stdout, np.uint8)
        n = a.size // (W * H * 3)
        frames = a[: n * W * H * 3].reshape(n, H, W, 3)
        embs = []
        with torch.no_grad():
            for i in range(0, n, 16):
                ims = [Image.fromarray(f) for f in frames[i:i + 16]]
                inp = proc(images=ims, return_tensors="pt")
                e = m.get_image_features(**inp)
                e = e.pooler_output if hasattr(e, "pooler_output") else e
                embs.append(torch.nn.functional.normalize(e, dim=-1).numpy())
        e = np.concatenate(embs) if embs else np.zeros((0, 768), np.float32)
        t = (np.arange(n) + 0.5) / FPS
        cuts = yt_fast.hard_cuts(path, fps=8)
        dur = n / FPS
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache, t=t, e=e, cuts=np.array(cuts), dur=dur)
        _MEM[key] = (t, e, cuts, dur)
        return _MEM[key]


def text_scores(e, text):
    import torch
    m = subject_check._load()
    proc = subject_check._M["p"]
    with torch.no_grad():
        inp = proc(text=[text], padding="max_length", return_tensors="pt")
        te = m.get_text_features(**inp)
        te = te.pooler_output if hasattr(te, "pooler_output") else te
        te = torch.nn.functional.normalize(te, dim=-1).numpy()[0]
        scale, bias = float(m.logit_scale.exp()), float(m.logit_bias)
    return 1 / (1 + np.exp(-(e @ te * scale + bias)))


def scan(path, text, need, k=3, avoid=None, prefer=None, cut_penalty=0.5):
    t, e, cuts, dur = grid(path)
    if len(t) == 0 or dur < need:
        return []
    sc = text_scores(e, text if text.startswith("a photo") else f"a photo of {text}")
    edges = [0.0] + [c for c in cuts] + [dur]
    out = []
    step = 0.5
    st = 0.3
    while st + need <= dur - 0.2:
        a, b = st, st + need
        inside = [c for c in cuts if a + 0.1 < c < b - 0.1]
        sel = (t >= a) & (t <= b)
        if sel.any():
            s = float(sc[sel].mean()) - cut_penalty * len(inside) * float(sc.std() + 1e-6)
            if prefer:
                s += 0.02 * any(a - 20 <= p <= b + 60 for p in prefer)
            if not (avoid and any(a < y - 0.3 and b > x + 0.3 for x, y in avoid)):
                out.append((round(a, 2), s, round(need, 2), len(inside)))
        st += step
    out.sort(key=lambda r: -r[1])
    picked = []
    for a, s, ln, nc in out:
        if all(abs(a - p[0]) > need for p in picked):
            picked.append((a, round(s, 4), ln))
        if len(picked) >= k:
            break
    return picked
