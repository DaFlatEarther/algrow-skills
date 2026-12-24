"""every change of picture of a video, frame by frame: list.json + sheets of 14 frames per change (references/transitions.md)
    python transitions_find.py REFERENCE_CLIPS_DIR_OR_VIDEO OUT_DIR [--plan build/scenes.json]      the same command measures the reference and our own film, so the two sets of sheets compare"""
import json, subprocess, sys, numpy as np
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
SRC = Path(sys.argv[1]); O = Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True); F = [SRC] if SRC.is_file() else sorted(p for p in SRC.iterdir() if p.suffix.lower() in ('.mp4', '.mkv', '.webm', '.mov')); PATH = {f.stem: f for f in F}
def read(f): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-vf', 'fps=30,scale=48:27', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout, np.uint8).reshape(-1, 27, 48, 3).astype(np.int16)
def one(f):
    a = read(f); n = len(a); K = 12; d = np.zeros(n)                              # distance between the picture 0.4 s before and 0.4 s after
    for i in range(K, n - K): d[i] = np.abs(a[i + K] - a[i - K]).mean()
    s = np.r_[0, np.abs(a[1:] - a[:-1]).mean((1, 2, 3))]; T = []
    for i in range(K, n - K):
        if d[i] > 22 and d[i] == d[max(0, i - 20):i + 21].max() and (not T or i - T[-1][0] > 20):
            j = i - 10 + int(np.argmax(s[i - 10:i + 11])); T.append((j, round(float(d[i]), 1), round(float(s[j]), 1), round(float(s[i - 10:i + 11].sum() and s[j] / s[i - 10:i + 11].sum()), 2)))
    return f.stem, T
with ThreadPoolExecutor(6) as ex: L = dict(ex.map(one, F))
json.dump(L, open(O / 'list.json', 'w')); A = [(k, *t) for k, v in L.items() for t in v]; print(len(A), 'changes', {k: len(v) for k, v in L.items()}, 'hard cuts (all in one frame):', sum(x[4] > .75 for x in A))
PL = json.loads(Path(sys.argv[sys.argv.index('--plan') + 1]).read_text()) if '--plan' in sys.argv else []; PL = PL['scenes'] if isinstance(PL, dict) else PL
def name(k, i): return ([p['id'] for p in PL if p['f0'] <= i] or [''])[-1] if PL else (k[:4] + k[-2:] if len(F) > 1 else '')
def strip(x):
    k, i, d, s, r = x; q = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(0, i - 13) / 30:.3f}', '-i', str(PATH[k]), '-frames:v', '14', '-vf', "select='not(mod(n,2))',scale=228:128", '-fps_mode', 'vfr', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    f = np.frombuffer(q, np.uint8).reshape(-1, 128, 228, 3); im = Image.fromarray(np.concatenate(list(f), 1)); ImageDraw.Draw(im).text((4, 2), f'{name(k, i)} {i / 30:.1f}s {"CUT" if r > .75 else ""}', fill='#ff0', font_size=20); return im
B = A if SRC.is_file() else [x for x in A if x[4] <= .75]                                                  # the worked ones
with ThreadPoolExecutor(8) as ex: S = list(ex.map(strip, B))
for p in range(0, len(S), 16):
    W = Image.new('RGB', (228 * 14, 130 * len(S[p:p + 16]))); [W.paste(m, (0, 130 * i)) for i, m in enumerate(S[p:p + 16])]; W.save(O / f'sheet{p // 16}.jpg', quality=88)
print(len(B), 'worked transitions', (len(S) + 15) // 16, 'sheets')
