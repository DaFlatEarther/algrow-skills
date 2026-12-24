"""every motion-blurred frame against the same frame of the normal render, before the join.
    python motion_blur_check.py FILM.mp4|project/renders [--blur build/blur]        (a film, or the folder of parts of local_render.py; one without the look: grain and vignette count as differences)
The first and last frames of a window hardly move, so a large area that differs there is a picture, a ground or a font that was not loaded (<<<): look at the frame,
delete the frames of that window and run motion_blur.py --resume. A glitch or a very fast start can also be marked: the eye decides."""
import json, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
H = Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H / 'lib')]; import priority; from motion_blur import pieces, probe; priority.apply()
if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
SRC = Path(sys.argv[1]).resolve(); BL = Path(sys.argv[sys.argv.index('--blur') + 1] if '--blur' in sys.argv else 'build/blur').resolve(); W = json.loads((BL / 'windows.json').read_text()); S = (64, 36)
P = [(f, f0, f0 + probe(f)[2]) for f, f0 in pieces(SRC)]
def one(w):
    a, b, sid = w; q = [p for p in P if p[1] <= a < p[2]]
    if not q: return sid, a, b, []
    f, f0, _ = q[-1]          # a part may start with frames of the one before it
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-threads', '2', '-ss', f'{max(0, (a - f0) / 30 - .008):.4f}', '-i', str(f), '-frames:v', str(b - a), '-vf', f'scale={S[0]}:{S[1]}:flags=area,format=rgb24', '-f', 'rawvideo', '-'], capture_output=True).stdout
    N = np.frombuffer(raw, np.uint8).reshape(-1, S[1], S[0], 3).astype(float); D = []
    for k in range(min(len(N), b - a)):
        B = np.asarray(Image.open(BL / f'f{a + k:06d}.png').convert('RGB').resize(S, Image.BOX), float); n = np.abs(B - N[k]).max(-1); D.append((round(float((n > 38).mean()) * 100, 1), round(float(n.mean()), 1)))
    return sid, a, b, D
with ThreadPoolExecutor(2) as ex:
    for sid, a, b, D in ex.map(one, W):
        if not D: print(sid, f'{a / 30:7.2f} s', 'outside this film'); continue
        print(sid, f'{a / 30:7.2f} s', 'first/last 2:', [d[0] for d in D[:2] + D[-2:]], 'worst area', max(d[0] for d in D), '%', '<<<' if max(D[0][0], D[-1][0]) > 6 else '')
