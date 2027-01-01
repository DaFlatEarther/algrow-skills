#!/usr/bin/env python3
"""
transitions_pairs.py - every change of picture as nine moments in a row, both sides together (references/transitions.md).

    python transitions_pairs.py PROJECT  OUT.jpg [S02 S03 S07:7.1-7.9 | all] [--scenes build/scenes.json]     before the render: read from the scenes' pages
    python transitions_pairs.py FILM.mp4 OUT.jpg [S02 S03 S07:7.1-7.9 12.4-13.2 | all] [--scenes ...]         after it: the same rows from the film

S02          the change into scene S02: a two-sided one from its first frame to its 16th, any other from 8 frames before it to 8 after
S07:7.1-7.9  nine moments inside one scene (a through(), a lift()), in seconds of that scene
12.4-13.2    nine moments of the film, in film seconds (a film only; needs no scene list)
all          every change (the default)
The scenes come from --scenes, else from PROJECT/shots.json, ../build/scenes.json or ../scenes.json: {"scenes": [{"id", "f0", "f1", "arrive"?}]}, 30 frames a second.
Eight rows a sheet; more go to OUT_2.jpg, OUT_3.jpg... The look of finish_film.py is not on the pages yet, only on the film.
Look for: both sides move, no empty frame, no jump of place or of light, never two pictures readable at once.
"""
import functools, http.server, io, json, os, re, subprocess, sys, threading, types
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE / 'lib')]
import one_browser  # noqa: E402
N, W, H, ROWS = 9, 400, 225, 8
SEEK = """async([id,t])=>{const w=document.getElementById('w_'+id);window.__timelines[id].time(t);await Promise.all([...w.querySelectorAll('img')].map(i=>i.decode().catch(()=>0)));
 for(const v of w.querySelectorAll('video'))if(!v._b){v._b=1;const b=await(await fetch(v.src)).blob();v.src=URL.createObjectURL(b);await new Promise(r=>{v.onloadeddata=r;setTimeout(r,4000)});}
 await Promise.all([...w.querySelectorAll('video')].map(v=>new Promise(r=>{const a=+(v.dataset.start||0),d=+(v.dataset.duration||1e9),m=+(v.dataset.mediaStart||0);if(!(t>=a&&t<a+d)){v.style.visibility='hidden';return r()}
  v.style.visibility='visible';v.muted=true;v.onseeked=()=>r();v.currentTime=t-a+m+.001;setTimeout(r,2500)})))}"""


def scenes(src, given):
    base = src if src.is_dir() else src.parent
    for p in [Path(given)] if given else [base / 'shots.json', base.parent / 'build/scenes.json', base / 'scenes.json', base.parent / 'scenes.json']:
        if p.exists():
            d = json.loads(p.read_text(encoding='utf-8')); d = d.get('scenes') or d.get('shots') if isinstance(d, dict) else d
            return [dict(id=s['id'], f0=s.get('f0', s.get('start_f')), f1=s.get('f1', s.get('end_f')), arrive=s.get('arrive') or (s.get('meta') or {}).get('transition_in') or 'cut') for s in d]
    if given: sys.exit(f'{given}: no such file')
    return []


def moments(args, S):
    """-> rows of (label, film second, scenes to show from the lowest to the highest)"""
    ids = [s['id'] for s in S]; rows = []
    if not args or args == ['all']: args = ids[1:] or sys.exit('no scene list found: give --scenes')
    for a in args:
        m = re.fullmatch(r'(?:([^:]+):)?([\d.]+)-([\d.]+)', a); sid = m.group(1) if m else a
        if sid and sid not in ids: sys.exit(f'{sid}: not in the scene list ({", ".join(ids[:12]) or "none found: give --scenes"})')
        s = S[ids.index(sid)] if sid else None
        if m: t0, t1 = float(m.group(2)), float(m.group(3)); T = [(f'{(sid + " ") if sid else ""}{t:.2f} s', (s['f0'] / 30 if s else 0) + t, [s] if s else []) for t in (t0 + (t1 - t0) * k / (N - 1) for k in range(N))]
        elif ids.index(sid) == 0: sys.exit(f'{sid} is the first scene: nothing changes into it')
        else:
            P = S[ids.index(sid) - 1]; T = []; two = s['arrive'] not in ('cut', 'match') and 0 < P['f1'] - s['f0'] <= 30          # the two scenes share their frames
            for k in range(N):
                f = k * 2 if two else k * 2 - 8; n = s['f0'] + f; T.append((f"{sid} {s['arrive']} {f:+d}", n / 30, [q for q in (P, s) if q['f0'] <= n < q['f1']]))
        rows.append(T)
    return rows


def from_pages(root, rows):
    """each scene in its own layer of one page, as in the film: the one that arrives lies over the one that leaves"""
    import edge_check as e
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
        def do_GET(self):
            if self.path != '/_edge': return super().do_GET()
            b = e.PAGE.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    http.server.ThreadingHTTPServer.handle_error = lambda *x: None; http.server.ThreadingHTTPServer.request_queue_size = 512
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(root))); threading.Thread(target=srv.serve_forever, daemon=True).start()
    load = e.LOAD.replace("s.innerHTML='';", '').replace('s.appendChild(c)', "{const w=document.createElement('div');w.id='w_'+id;w.style.cssText='position:absolute;inset:0';w.appendChild(c);s.appendChild(w)}"); out = []
    with sync_playwright() as p:
        gpu = ['--enable-gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist'] if os.name == 'nt' else []
        try: b = p.chromium.launch(**one_browser.how(channel='chrome'), args=gpu)
        except Exception:
            if one_browser.named(): raise                      # that one and no other: its error
            b = p.chromium.launch()
        g = b.new_page(viewport={'width': 1920, 'height': 1080})
        for T in rows:
            g.goto(f'http://127.0.0.1:{srv.server_port}/_edge'); use = list({s['id']: s for _, _, L in T for s in L}.values()); use.sort(key=lambda s: s['f0'])
            for s in use: g.evaluate(load, s['id'])
            for _, t, L in T:
                g.evaluate("([on])=>{for(const w of document.querySelectorAll('#stage>div'))w.style.display=on.includes(w.id)?'block':'none'}", [['w_' + s['id'] for s in L]])
                for s in L: g.evaluate(SEEK, [s['id'], min(max(t - s['f0'] / 30, .0005), (s['f1'] - s['f0']) / 30 - .0005)])
                g.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))'); out.append(Image.open(io.BytesIO(g.screenshot(type='jpeg', quality=94))).convert('RGB').resize((W, H), Image.LANCZOS))
        b.close()
    srv.shutdown(); return out


def from_film(film, rows):
    from concurrent.futures import ThreadPoolExecutor

    def grab(t, d):
        q = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-threads', '2', '-ss', f'{max(0, t - .008):.4f}', '-i', str(film), '-t', f'{d + .1:.3f}', '-an', '-vf', f'fps=30,scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        return [q[k:k + W * H * 3] for k in range(0, len(q) - W * H * 3 + 1, W * H * 3)]

    def row(T):                                   # one short decode for a row, single seeks when it is long
        T = [t for _, t, _ in T]; F = grab(T[0], T[-1] - T[0]) if T[-1] - T[0] < 8 else None; out = []
        for t in T:
            f = (F[k] if (k := round((t - T[0]) * 30)) < len(F) else None) if F is not None else next(iter(grab(t, 0)), None)
            out.append(Image.frombytes('RGB', (W, H), f) if f else Image.new('RGB', (W, H), '#603'))          # purple = no such moment in the film
        return out
    with ThreadPoolExecutor(2) as ex: return [im for r in ex.map(row, rows) for im in r]


def main():
    a = sys.argv[1:]; given = None
    if '--scenes' in a: i = a.index('--scenes'); given = a[i + 1]; del a[i:i + 2]
    if len(a) < 2 or a[0] in ('-h', '--help'): sys.exit(__doc__)
    src, out = Path(a[0]).resolve(), Path(a[1]).resolve()
    if not src.exists(): sys.exit(f'{src}: no such project or film')
    import priority; priority.apply(); priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))      # below normal, but the browser not in efficiency mode (it would take minutes)
    rows = moments(a[2:], scenes(src, given)); P = from_pages(src, rows) if src.is_dir() else from_film(src, rows); L = [n for T in rows for n, _, _ in T]; out.parent.mkdir(parents=True, exist_ok=True)
    try: font = ImageFont.load_default(17)
    except TypeError: font = ImageFont.load_default()
    for k in range(0, len(rows), ROWS):
        n = len(rows[k:k + ROWS]); s = Image.new('RGB', (W * N, (H + 26) * n), '#161616'); d = ImageDraw.Draw(s)
        for i in range(n * N): x, y = i % N * W, i // N * (H + 26); s.paste(P[k * N + i], (x, y + 24)); d.text((x + 6, y + 2), L[k * N + i], fill='#ffe14d', font=font); d.line((x, y + 24, x, y + 24 + H), fill='#161616', width=2)
        f = out if k == 0 else out.with_name(f'{out.stem}_{k // ROWS + 1}{out.suffix}'); s.save(f, quality=88); print(f, f'{n} rows')


if __name__ == '__main__': main()
