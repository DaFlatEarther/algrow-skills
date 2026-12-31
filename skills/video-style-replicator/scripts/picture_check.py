#!/usr/bin/env python3
"""picture_check.py - faults a viewer sees at once, measured on the picture itself (any style, any kit). Rule R23.

    python picture_check.py VIDEO.mp4 [more parts of the same film, in order] [--json out.json]

sudden-dark    a picture arrives clear, then goes dark almost at once. It must arrive dark already, or stay clear 1.3 s or more and
               dim softly (0.8 s or more).
old-picture    a hard jump in the middle of a fade: a shot ended before the next one was fully in, so an older layer shows for an instant.
same-picture   the same picture comes back later in the film. Use another one.
Times are minutes:seconds of each part. Look at every line before you fix it. About 15 s per minute of film."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
W, H, FPS = 64, 36, 30

def frames(path):
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-threads', '3', '-i', str(path), '-an', '-vf', f'fps={FPS},scale={W}:{H}:flags=area,format=gray', '-f', 'rawvideo', '-'], capture_output=True)
    if not r.stdout: sys.exit(f'{path}: no picture could be read. {r.stderr.decode(errors="ignore")[-300:]}')
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W).astype(np.float32)

def norm(x):
    x = x.reshape(len(x), -1); x = x - x.mean(1, keepdims=True); return x / (np.linalg.norm(x, axis=1, keepdims=True) + .5 * x.shape[1] ** .5)

def blend(f, a, b):
    """is what lies between two pictures a mix of the two (a fade), or something of its own (a clip in which the camera walks)? The share of the picture between them that no mix of both explains: a fade .00 to .05, a camera .35 to .98"""
    A = np.stack([f[a].ravel(), f[b].ravel(), np.ones(f[a].size, np.float32)], 1); out = []
    for m in range(a + 3, b - 2):
        y = f[m].ravel(); w = np.linalg.lstsq(A, y, rcond=None)[0]; out.append(float(((y - A @ w) ** 2).sum() / (((y - y.mean()) ** 2).sum() + 1e-6)))
    return float(np.median(out)) if out else 1.

def moved(x, y):
    """how alike two pictures are when the first may lie a little higher, lower or nearer: a page that is pushed or scrolled is one picture, though its lines of text no longer lie on each other"""
    import cv2
    best = -1.
    for z in np.linspace(.94, 1.06, 13):
        for dy in np.linspace(-2, 2, 17):
            for dx in (-1, 0, 1):
                w = cv2.warpAffine(x, np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2 + dy]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
                u, v = w[3:-3, 4:-4].ravel(), y[3:-3, 4:-4].ravel(); u, v = u - u.mean(), v - v.mean()
                best = max(best, float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-6)))
    return best

def small(x): return x[:, :H // 4 * 4, :].reshape(len(x), H // 4, 4, W // 4, 4).mean((2, 4))      # 16 x 9: a picture and its blurred copy look the same

def shots(q):
    """stretches where the picture is one and the same (moving slowly), as [first, last]"""
    k = 4; same = np.ones(len(q), bool); same[k:] = (q[k:] * q[:-k]).sum(1) > .90; out = []; a = None
    for i, s in enumerate(same):
        if s and a is None: a = i
        if (not s or i == len(same) - 1) and a is not None:
            if i - a >= 12: out.append([a, i - 1])
            a = None
    return out

def look(path):
    f = frames(path); lum = f.mean((1, 2)); q = norm(f); s = norm(small(f)); found = []; S = shots(s)
    for a, b in S:
        if lum[a:a + 4].mean() < 26: continue
        for i in range(a, min(b - 8, a + 26)):                     # the fall must begin within the first .85 s
            n = min(24, b - i); j = i + n; before, after = lum[max(a, i - 2):i + 1].mean(), lum[j - 2:j + 1].mean()
            if after < .72 * before and before - after > 14 and (s[i] * s[j]).sum() > .55:
                found.append(('sudden-dark', i / FPS, f'light {before:.0f} -> {after:.0f} in {n / FPS:.1f} s, {(i - a) / FPS:.1f} s after the picture arrived')); break
    for i in range(10, len(s) - 14):                                # very short: new picture, and already falling
        if lum[i + 14] < .65 * lum[i] and lum[i] - lum[i + 14] > 14 and lum[i] >= lum[i - 2:i + 3].max() - .5 and (s[i] * s[i - 10]).sum() < .5 and (s[i] * s[i + 14]).sum() > .5:
            found.append(('sudden-dark', i / FPS, f'light {lum[i]:.0f} -> {lum[i + 14]:.0f} in 0.5 s, as soon as the picture arrived'))
    d = 1 - (q[1:] * q[:-1]).sum(1)
    for i in np.where(d > .22)[0]:                                  # a cut, and the picture after it is still on its way to another one
        a, b = i + 1, min(i + 16, len(q) - 1)
        if b - a < 10 or lum[a] < 8 or d[i] < 3 * max(d[max(i - 2, 0):i].max(initial=0), d[i + 1:i + 3].max(initial=0)): continue
        step = 1 - (q[a + 1:b + 1] * q[a:b]).sum(1); left = (q[a] * q[b]).sum()
        if left < .45 and step.max() < .16 and step.sum() > .10 and blend(f, a, b) < .15 and moved(f[a], f[b]) < .85: found.append(('old-picture', a / FPS, f'jump, then a fade to something else (what shows here is only there for {(b - a) / FPS:.1f} s)'))
    keys = []
    for a, b in S:
        m = (a + b) // 2; g = f[m]; e = np.abs(np.diff(g, axis=1)).mean()
        if b - a > 20 and lum[m] > 22 and e > 5: keys.append((m / FPS, q[m], g.std()))
    return found, keys

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; js = sys.argv[sys.argv.index('--json') + 1] if '--json' in sys.argv else None
    if js in args: args.remove(js)
    if not args: sys.exit(__doc__)
    tc = lambda t: f'{int(t // 60)}:{t % 60:04.1f}'; out = []; keys = []; off = 0.0
    for p in args:
        f, k = look(p); name = Path(p).stem if len(args) > 1 else ''
        for kind, t, why in f:
            if not any(o['kind'] == kind and o['part'] == name and abs(o['t'] - t) < 1 for o in out): out.append(dict(kind=kind, part=name, t=round(t, 2), why=why))
        keys += [(name, t, off + t, q) for t, q, _ in k]; off += 1000
    Q = np.array([k[3] for k in keys]) if keys else np.zeros((0, W * H)); C = Q @ Q.T
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            if C[i, j] > .90 and keys[j][2] - keys[i][2] > 6: out.append(dict(kind='same-picture', part=keys[j][0], t=round(keys[j][1], 2), why=f'already seen at {keys[i][0]} {tc(keys[i][1])}'))
    for o in out: print(f"{o['kind']:13} {o['part']} {tc(o['t'])}  {o['why']}")
    print(f'{len(out)} to look at' if out else 'OK: no sudden dark, no old picture in a fade, no picture shown twice')
    if js: Path(js).write_text(json.dumps(out, indent=1), encoding='utf-8')

if __name__ == '__main__': main()
