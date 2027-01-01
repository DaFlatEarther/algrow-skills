"""true motion blur for the fast moments (changes of scene, dives inside a scene): each frame is the average, in linear light, of 6 to 36 pictures taken while the shutter is open.
    python motion_blur.py JOB [--procs 2] [--only S08,S17] [--shutter 230] [--resume]      -> JOB/build/blur/f000123.png (frame numbers of the film) + windows.json
    python motion_blur.py join FILM.mp4 OUT.mp4 [--blur build/blur] [--crf 12]             puts them over the film's own frames, only there: same length to the frame, sound copied
    python motion_blur.py join project/renders project/renders_blur                        the same for the parts of local_render.py (times from project/parts.json)
JOB holds build/scenes.json (the clock of scenekit.py) and project/compositions/<id>.html; a composition names its arrival (AR='dive') and its fast moments
inside the scene (FAST=[[t0, t1], ...]). A glitch stays sharp. --resume keeps the frames an interrupted run has made. Each worker is a browser: 1 with `lib/priority.py power light`, when somebody
works on the PC.
A worker that misses a picture or a font films nothing and is started again. Every run keeps its marks in its own folder in Temp, so two runs never clean up each other's. Run motion_blur_check.py on the result before the join. The pages have no look (vignette, grain,
grade): join BEFORE finish_film.py, which then treats every frame alike. The picture is encoded again (--crf 0 = without any loss, large files)."""
import functools, http.server, io, json, multiprocessing as mp, os, re, shutil, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
import numpy as np
from PIL import Image

SRGB = ((np.arange(256) / 255.0) ** 2.2).astype('f4')


def windows(film):
    P = json.loads((film / 'build/scenes.json').read_text(encoding='utf-8'))['scenes']; W = []
    for k, p in enumerate(P):
        h = (film / f"project/compositions/{p['id']}.html").read_text(encoding='utf-8'); ar = (re.search(r"AR='(\w+)'", h) or [0, ''])[1]; m = re.search(r'FAST=(\[.*?\]),BG=', h); d = p['f1'] - p['f0']
        if ar in ('dive', 'pull', 'lens', 'whip', 'pass', 'burn', 'slit'): W.append([p['f0'], p['f0'] + 17, p['id']])
        if ar == 'open': W.append([p['f0'], p['f0'] + 20, p['id']])
        for a, b in json.loads(m.group(1)) if m else []: W.append([p['f0'] + max(0, int(a * 30)), p['f0'] + min(d, int(b * 30) + 1), p['id']])
    W.sort(); O = []
    for a, b, i in W:
        if O and a <= O[-1][1]: O[-1][1] = max(b, O[-1][1])
        else: O.append([a, b, i])
    return P, O


def work(a):
    film, port, P, frames, out, shutter, own = a
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import edge_check as e, os, one_browser
    from playwright.sync_api import sync_playwright
    LOAD = e.LOAD.replace("s.innerHTML='';", '').replace('s.appendChild(c)', "{const w=document.createElement('div');w.id='w_'+id;w.style.cssText='position:absolute;inset:0;display:none';w.appendChild(c);s.appendChild(w)}")
    SEEK = """async L=>{for(const w of document.querySelectorAll('#stage>div'))w.style.display=L.some(q=>'w_'+q[0]===w.id)?'block':'none';
     for(const [id,t] of L){window.__timelines[id].time(t);for(const v of document.querySelectorAll('#w_'+id+' video')){if(!v._b){v._b=1;const b=await(await fetch(v.src)).blob();v.src=URL.createObjectURL(b);await new Promise(r=>{v.onloadeddata=r;setTimeout(r,4000)});}
       const a=+(v.dataset.start||0),d=+(v.dataset.duration||1e9),m=+(v.dataset.mediaStart||0),on=t>=a&&t<a+d;v.style.visibility=on?'visible':'hidden';if(!on)continue;const T=Math.floor((t-a+m)*30+1e-3)/30+.004;if(Math.abs(v.currentTime-T)<.012)continue;v.muted=true;await new Promise(r=>{v.onseeked=r;v.currentTime=T;setTimeout(r,2500)});}}
     await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}"""
    READY = """async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms)),bad=new Set(),one=async u=>{for(let k=0;k<8;k++){const i=new Image();i.src=u;try{await i.decode();(window._keep=window._keep||[]).push(i);return 1}catch(e){try{const r=await fetch(u,{cache:'reload'});await r.blob()}catch(_){}await wait(120*(k+1))}}bad.add(u);return 0};
     const U=new Set();for(const e of document.querySelectorAll('#stage *')){if(e.tagName==='IMG'&&e.src)U.add(e.src);if(e.tagName==='image')U.add(new URL(e.getAttribute('href')||e.getAttribute('xlink:href'),location.href).href);const c=getComputedStyle(e);for(const v of [c.backgroundImage,c.maskImage,c.webkitMaskImage])for(const m of (v||'').matchAll(/url\\("(http[^"]+)"\\)/g))U.add(m[1])}
     await Promise.all([...U].map(one));
     for(const i of document.querySelectorAll('#stage img'))for(let k=0;k<8&&!(i.complete&&i.naturalWidth);k++){const u=i.src;i.src='';i.src=u;try{await i.decode()}catch(e){await wait(120)}if(k===7&&!i.naturalWidth)bad.add(u)}
     for(const f of document.fonts)if(f.status!=='loaded')for(let k=0;k<8;k++){try{await f.load();break}catch(e){await wait(120);if(k===7)bad.add('font '+f.family)}}
     for(const w of document.querySelectorAll('#stage image')){const h=w.getAttribute('href');if(h){w.setAttribute('href',h)}}
     await document.fonts.ready;return [...bad]}"""
    def end(code):                                             # closing Chrome can hang, leaving it open eats the memory of the PC: end this worker's own browser
        import psutil
        for c in psutil.Process().children(recursive=True):
            try: c.kill()
            except psutil.Error: pass
        os._exit(code)
    n = 0; live = own / f'live_{frames[0]}'; live.touch()          # its date tells main() that this worker is moving
    with sync_playwright() as pw:
        b = pw.chromium.launch(**one_browser.how(channel='chrome'), args=['--enable-gpu', '--ignore-gpu-blocklist', '--force-color-profile=srgb'] + (['--use-angle=d3d11'] if os.name == 'nt' else []), timeout=200000); g = b.new_page(viewport={'width': 1920, 'height': 1080}); g.set_default_timeout(200000); live.touch(); g.goto(f'http://127.0.0.1:{port}/_edge'); live.touch()
        for p in P:
            if any(p['f0'] <= f < p['f1'] for f in frames): g.evaluate(LOAD, p['id']); live.touch()
        g.evaluate(READY); ends = sorted({frames[0], frames[-1]} | {q for p in P for q in (p['f0'], p['f1'] - 1) if frames[0] <= q <= frames[-1]})
        for f in ends: g.evaluate(SEEK, [[p['id'], min(max((f - p['f0']) / 30, .0005), (p['f1'] - p['f0']) / 30 - .0005)] for p in P if p['f0'] <= f < p['f1']]); g.wait_for_timeout(250)      # fonts and grounds of a hidden scene only load once it is shown
        bad = g.evaluate(READY)
        live.touch()
        if bad: print('NOT LOADED', frames[0], bad[:4], flush=True); end(3)
        for f in frames:
            L = [p for p in P if p['f0'] <= f < p['f1']]
            def shot(x):
                T = [[p['id'], min(max((x - p['f0']) / 30, .0005), (p['f1'] - p['f0']) / 30 - .0005)] for p in L]
                g.evaluate(SEEK, T); live.touch(); return np.asarray(Image.open(io.BytesIO(g.screenshot(type='jpeg', quality=97))).convert('RGB'))
            w = shutter / 360; lo = lambda x: max(x, L[-1]['f0'] + .001) if len(L) == 1 else x
            A, B, C = shot(lo(f - w / 2)), shot(f), shot(f + w / 2); n += 3; df = lambda p, q: np.abs(p[::6, ::6].astype('i2') - q[::6, ::6]).mean(); v = max(df(A, B), df(B, C))      # how much changes while the shutter is open decides how many pictures the frame needs
            if v < .5: I = [B]
            else: M = 6 if v < 3 else 10 if v < 8 else 20 if v < 22 else 36; I = [shot(lo(f - w / 2 + w * (k + .5) / M)) for k in range(M)]; n += M
            m = sum(SRGB[i] for i in I) / len(I); Image.fromarray((np.clip(m, 0, 1) ** (1 / 2.2) * 255 + .5).astype('uint8')).save(out / f'tmp{os.getpid()}_{f}.png', compress_level=1); os.replace(out / f'tmp{os.getpid()}_{f}.png', out / f'f{f:06d}.png')
        (own / f'done_{frames[0]}.txt').write_text(str(n)); end(0)


def main():
    film = Path(sys.argv[1]).resolve(); g = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import edge_check as e, one_browser
    P, W = windows(film); only = g('--only', '').split(',') if '--only' in sys.argv else None; W = [w for w in W if not only or w[2] in only]; ALL = windows(film)[1]; out = Path(g('--out', str(film / 'build/blur'))).resolve(); out.mkdir(parents=True, exist_ok=True)
    if '--list' in sys.argv: print(W); return
    for f in out.glob('tmp*.png'):
        if time.time() - f.stat().st_mtime > 3600: f.unlink()       # left by a run that was stopped; a fresh one belongs to a run that is still working
    if not only and '--resume' not in sys.argv: [f.unlink() for f in out.glob('f*.png')]
    F = [f for a, b, _ in W for f in range(a, b)]; ok = set()
    if '--resume' in sys.argv:                                 # keep the frames an interrupted run has finished (a half-written one is made again)
        for f in F:
            try: Image.open(out / f'f{f:06d}.png').load(); ok.add(f)
            except Exception: pass
    for f in F:
        if f not in ok: (out / f'f{f:06d}.png').unlink(missing_ok=True)      # an old frame must not hide one that fails now
    own = Path(tempfile.mkdtemp(prefix='motion_blur_'))
    print(len(W), 'windows', len(F), 'frames', len(ok), 'kept', flush=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
        def do_GET(self):
            if self.path == '/_edge': b = e.PAGE.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
            else: super().do_GET()
    http.server.ThreadingHTTPServer.handle_error = lambda *x: None
    http.server.ThreadingHTTPServer.request_queue_size = 512      # the default of 5 refused files when seven browsers asked at once: scenes were filmed without their pictures
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(film / 'project'))); threading.Thread(target=srv.serve_forever, daemon=True).start()
    J = []                                                     # pieces of a dozen frames, inside one window
    for a, b, _ in W:
        k = max(1, round((b - a) / 12)); c = [a + (b - a) * j // k for j in range(k + 1)]; J += [q for q in ([f for f in range(x, y) if f not in ok] for x, y in zip(c, c[1:])) if q]
    J.sort(key=len, reverse=True); T = time.time(); run = []; todo = list(J); K = int(g('--procs', '1' if priority.power() == 'light' else '2')); tries = {}
    while todo or run:
        while todo and len(run) < K: j = todo.pop(0); p = mp.Process(target=work, args=((film, srv.server_port, P, j, out, float(g('--shutter', '230')), own),)); p.start(); run.append((p, j, time.time()))
        time.sleep(.2); keep = []
        for p, j, t in run:
            f = own / f'live_{j[0]}'; t = max(t, f.stat().st_mtime if f.exists() else 0)          # 4 minutes without any progress, not 4 minutes in all: a slow PC is not a stuck one
            if p.is_alive() and time.time() - t < 240: keep.append((p, j, t)); continue
            if p.is_alive():
                import psutil
                for q in psutil.Process(p.pid).children(recursive=True): q.kill()
                p.kill()
            if not (own / f'done_{j[0]}.txt').exists():
                tries[j[0]] = tries.get(j[0], 0) + 1
                if tries[j[0]] < 5: todo.append(j)
                else: print('FAILED', j[0], j[-1], flush=True)
        run = keep
    n = sum(int(f.read_text()) for f in own.glob('done_*')); miss = [f for f in F if not (out / f'f{f:06d}.png').exists()]; shutil.rmtree(own, ignore_errors=True)
    print(f'{len(F) - len(miss)} frames from {n} pictures in {time.time() - T:.0f} s; missing {miss[:10]}'); (out / 'windows.json').write_text(json.dumps([w for w in ALL if all((out / f'f{f:06d}.png').exists() for f in range(w[0], w[1]))]))
    if miss: sys.exit(1)


def pieces(src):
    """the files of a film and the film frame each one starts with: one film, or the parts of a render"""
    if src.is_file(): return [(src, 0)]
    P = json.loads((src.parent / 'parts.json').read_text(encoding='utf-8'))['parts']; L = [(src / f"part{p['part']}.mp4", round((p['t0'] - p.get('pre', 0)) * 30)) for p in P]; miss = [f.name for f, _ in L if not f.exists()]
    if miss: sys.exit(f'{src}: missing {miss[:6]}')
    return L


def probe(f):
    s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=width,height,r_frame_rate,nb_read_packets,color_range,color_space', '-of', 'json', str(f)], capture_output=True, text=True).stdout)['streams'][0]
    if s['r_frame_rate'] != '30/1': sys.exit(f"{f}: {s['r_frame_rate']} frames a second, the pages are filmed at 30")
    return s['width'], s['height'], int(s['nb_read_packets']), s.get('color_space', 'unknown'), s.get('color_range') == 'pc'


def sound(f): return subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', str(f), '-map', '0:a?', '-vn', '-c', 'copy', '-f', 'md5', '-'], capture_output=True, text=True).stdout          # -vn: without any sound ffmpeg would take the picture


def yuv(png, w, h, space, full):
    """a blurred frame in the film's own colours (yuv 4:2:0)"""
    im = Image.open(png).convert('RGB'); im = im if im.size == (w, h) else im.resize((w, h), Image.LANCZOS); a = np.asarray(im, 'f4') / 255
    r, b = (.299, .114) if space in ('smpte170m', 'bt470bg') else (.2126, .0722); y = a @ np.array([r, 1 - r - b, b], 'f4'); half = lambda c: c.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
    ky, oy, kc = (255, 0, 255) if full else (219, 16, 224); P = [y * ky + oy, half(a[..., 2] - y) / (2 - 2 * b) * kc + 128, half(a[..., 0] - y) / (2 - 2 * r) * kc + 128]
    return b''.join(np.clip(p + .5, 0, 255).astype('u1').tobytes() for p in P)


def put(src, f0, out, blur, have, crf):
    """one file: every frame goes through as it is, the blurred ones take their places by number"""
    w, h, n, space, full = probe(src); mine = {f - f0 for f in have if f0 <= f < f0 + n}; tmp = out.with_name('tmp_' + out.name); size = w * h * 3 // 2; pix = 'yuvj420p' if full else 'yuv420p'; k = 0
    tag = f"setparams=range={'pc' if full else 'tv'}" + (f':colorspace={space}' if space not in ('unknown', 'gbr') else '')
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-nostdin', '-threads', '2', '-i', str(src), '-map', '0:v:0', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', pix, '-'], stdout=subprocess.PIPE, bufsize=size)
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', pix, '-s', f'{w}x{h}', '-r', '30', '-i', '-', '-i', str(src), '-map', '0:v', '-map', '1:a?', '-c:a', 'copy', '-vf', tag, '-c:v', 'libx264', '-crf', str(crf), '-preset', 'medium',
                            '-threads', '3', '-video_track_timescale', '15360', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    while len(b := dec.stdout.read(size)) == size: enc.stdin.write(yuv(blur / f'f{k + f0:06d}.png', w, h, space, full) if k in mine else b); k += 1
    enc.stdin.close(); bad = enc.wait() or dec.wait(); m = probe(tmp)[2] if not bad else 0; same = not bad and sound(src) == sound(tmp)
    if bad or not (n == k == m) or not same: tmp.unlink(missing_ok=True); sys.exit(f'{src.name}: NOT joined: {n} frames in, {m} out, sound {"the same" if same else "changed"}')
    os.replace(tmp, out); print(f'{out}: {m} frames as before, {len(mine)} of them blurred, sound the same', flush=True)


def join():
    a = sys.argv[2:]; g = lambda n, d: a[a.index(n) + 1] if n in a else d
    if len(a) < 2: sys.exit(__doc__)
    src, out, blur = Path(a[0]).resolve(), Path(a[1]).resolve(), Path(g('--blur', 'build/blur')).resolve()
    if src == out: sys.exit('give another name for the result')
    if not (blur / 'windows.json').exists(): sys.exit(f'{blur}: no windows.json: film the fast moments first')
    have = {f for x, y, _ in json.loads((blur / 'windows.json').read_text()) for f in range(x, y)}; miss = sorted(f for f in have if not (blur / f'f{f:06d}.png').exists())
    if miss: sys.exit(f'{len(miss)} blurred frames are missing ({miss[:6]}): run motion_blur.py JOB --resume')
    L = pieces(src); (out if src.is_dir() else out.parent).mkdir(parents=True, exist_ok=True)
    for f, f0 in L:
        o = out / f.name if src.is_dir() else out
        if src.is_file() or any(f0 <= k < f0 + probe(f)[2] for k in have): put(f, f0, o, blur, have, g('--crf', '12'))
        else: shutil.copy2(f, o); print(f'{o}: no fast moment, copied', flush=True)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'lib')); import priority; priority.apply(); priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))      # below normal, and no efficiency mode for the browsers
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'): sys.exit(__doc__)
    join() if sys.argv[1] == 'join' else main()
