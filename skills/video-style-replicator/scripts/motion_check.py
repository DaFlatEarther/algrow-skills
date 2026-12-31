#!/usr/bin/env python3
"""motion_check.py - what stills hide: things that are wrong only at the moment they arrive, or at a scene's end.
Run it on every render, previews included, BEFORE anybody sees the clip.

  motion_check.py FILM.mp4 --project PROJECT --scenes scenes.json [--words words.json --voice voice.wav] --out review/motion [--only S02,S05]

It writes MOTION.md (measured faults, exit 1 when there are any) and one sheet per scene, `<scene>_NN.jpg`: a row per event
(something arrives, a box is drawn, a scene ends) with the frames 0.1 s before and 0.1 / 0.3 / 0.6 / 1.1 s after it. LOOK AT
EVERY SHEET: the measures catch these faults, your eyes catch the rest. The film is read once, small, in pieces side by side (10 minutes of film:
half a minute, two on a PC that is busy with other work); --only reads just the pieces of those scenes. What a page says is kept in build/motion/ until the page changes.

  strip-overflow   text wider or taller than the dark strip / card / pill painted behind it (a ground nobody can see, black on black, is none)
  box-early        a pointing box starts while its target is not there yet, or the target changes under it
  box-uneven       a pointing box with clearly different margins on its sides
  bar-tilted       a bar that crosses words out or underlines them is turned against them: it runs parallel to its words
  box-off-frame    part of a pointing box is outside the picture while it is held
  abrupt-end       before a chapter card the picture stops on the last word or drops to black at once, instead of sinking
                   away under the card
  ground-shift     the dark ground gets darker or lighter for a moment and comes back (a blur filter without
                   color-interpolation-filters="sRGB", a glow or a grade that switches on during a move)
  black-level      a dark scene or card that stands on a lighter black than the rest of the film (a grey one: a ground with a colour, a night sky, is none)
  text-cut-short   a sentence the voice reads along leaves less than 0.3 s after its last word is said (needs --words). A name, a date or a tag may
                   leave with its shot
  word-cut         the next scene arrives before the last word of this one is finished (needs --words; --voice, the voice alone on
                   the film's clock, gives the real end of the word: a transcript is off by up to 0.3 s). `shotbook.py book` prints the
                   same before the render. A plain picture may come 0.2 s early; a word that opens the next scene's line is no fault
  flash-picture    a whole picture stands under 0.8 s, or under 1.5 s with something to read, also inside a scene (or the channel's own times; lib/flash_pictures.py, rule
                   R38). `montage` or a `designed` reason in the meta of the scene: on purpose
  shimmer          the fine lines of a still picture (an engraving, a banknote, a map) flicker from frame to frame while the camera creeps (lib/shimmer.py, rule R40). Scenes of
                   moving footage are left out
  frozen           the picture does not change at all for 1.5 s or more (a broken join or a stuck clip; a real hold keeps a drift)
  late-text        a text or a marker is complete only just before the next picture comes in, before the page moves on or before something is laid over it
                   (read from the scenes' own pages, lib/scene_clock.py; the line gives the seconds to write)
  black-gap        0.7 s or more of black inside the film (a part rendered without its scene)
  zoom-yoyo        the camera pushes in and pulls out again (or the reverse) without a hold between the two
  camera-stop      the camera stops dead between two fast moves in the same direction: a stutter, worst when it then flies through
                   what it stopped at. One move = one curve (scenes made with scenekit.py)
  blink            a part of the picture is gone for 1 to 9 frames and comes back, or goes in the last half second before a cut: a picture
                   that was not loaded in one render worker, a layer that ends too early

scenes.json, or PROJECT/shots.json (the scenes of PROJECT/build/shots are taken when it is not there yet): {"scenes": [{"id", "f0", "f1", "text"}]} in frames; an empty text = a silent card. Compositions made with
scenekit.py carry their own list of events; for any other, events are the jumps found in the picture.
"""
import argparse, difflib, hashlib, json, os, re, subprocess, sys, threading, types
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import film_rate, flash_pictures, look, priority, scene_clock, shimmer, shotbook

FPS, W, H = 10, 640, 360
OFFS = (-.1, .1, .3, .6, 1.1)
PAGE = r"""
()=>{const seen=[];const px=v=>{const m=(v||'').match(/rgba?\(([^)]+)\)/);if(!m)return 0;const p=m[1].split(',').map(Number);return p.length>3?p[3]:1};
 const rgb=v=>((v||'').match(/[\d.]+/g)||[0,0,0]).slice(0,3).map(Number),z=e=>parseInt(getComputedStyle(e).zIndex)||0;
 const now=(Object.values(window.__timelines||{})[0]||{time:()=>0}).time(),on=e=>{const d=e.dataset||{};if(d.start&&d.duration&&(now<+d.start||now>+d.start+ +d.duration))return false;
  let o=1;while(e&&e.id!=='root'){const c=getComputedStyle(e);if(c.visibility==='hidden'||c.display==='none')return false;o*=+c.opacity;e=e.parentElement}return o>.1};
 const pics=[...document.querySelectorAll('#root img,#root video,#root canvas,#root image')].filter(on).map(e=>e.getBoundingClientRect()).filter(r=>r.width*r.height>40000);
 /* can anybody see where the ground ends? not when it has the colour of what lies behind it and no picture is there */
 const seen_=p=>{let a=p.parentElement,g=[0,0,0];while(a){const c=getComputedStyle(a).backgroundColor;if(px(c)>.9){g=rgb(c);break}a=a.parentElement}
  const q=p.getBoundingClientRect(),c=rgb(getComputedStyle(p).backgroundColor);return Math.max(...c.map((v,i)=>Math.abs(v-g[i])))>=24||pics.some(r=>r.left<q.right&&r.right>q.left&&r.top<q.bottom&&r.bottom>q.top)};
 /* a bar beside other things in one big layer is the ground of the words that lie on it, not of all words of that layer */
 const on_=(k,b)=>{const q=k.getBoundingClientRect(),x=(b.left+b.right)/2,y=(b.top+b.bottom)/2;return x>q.left&&x<q.right&&y>q.top&&y<q.bottom};
 const st=document.createElement('style');st.textContent='*{transform:none!important;perspective:none!important;filter:none!important}.k{display:inline-block!important}';document.head.appendChild(st);
 const root=document.getElementById('root').getBoundingClientRect();
 const w=document.createTreeWalker(document.getElementById('root'),NodeFilter.SHOW_TEXT);const done=new Map();
 while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim()||['STYLE','SCRIPT'].includes(n.parentElement.tagName))continue;
  const r=document.createRange();r.selectNodeContents(n);let b=r.getBoundingClientRect();if(b.width<2)continue;
  /* letters drawn narrow or small on purpose: a transform that only scales is how they look, not how they move */
  for(let a=n.parentElement;a&&a.id!=='root';a=a.parentElement){const m=/^\s*scale(X|Y)?\(\s*([\d.]+)\s*\)\s*$/.exec(a.style.transform||'');if(!m||+m[2]>=1)continue;const x=(b.left+b.right)/2,y=(b.top+b.bottom)/2,k=+m[2],w=b.width/2*(m[1]==='Y'?1:k),h=b.height/2*(m[1]==='X'?1:k);b={left:x-w,right:x+w,top:y-h,bottom:y+h,width:2*w,height:2*h};break}
  let e=n.parentElement,p=null;while(e&&e.id!=='root'){const c=getComputedStyle(e);if(px(c.backgroundColor)>.2){p=e;break}
   const s=[...e.children].find(k=>{const q=getComputedStyle(k);return q.position==='absolute'&&!k.textContent.trim()&&px(q.backgroundColor)>.2&&on_(k,b)&&k.getBoundingClientRect().height>=b.height*.7&&(z(k)<0||k.compareDocumentPosition(n)&4)});if(s){p=s;break}
   e=e.parentElement}
  if(!p)continue;const q=p.getBoundingClientRect();if(q.width>=1500&&q.height>=700||!seen_(p))continue;
  const o=done.get(p)||{l:1e9,t:1e9,r:-1e9,b:-1e9,txt:'',q:[q.left,q.top,q.right,q.bottom]};
  o.l=Math.min(o.l,b.left);o.t=Math.min(o.t,b.top);o.r=Math.max(o.r,b.right);o.b=Math.max(o.b,b.bottom);o.txt+=n.textContent;done.set(p,o)}
 st.remove();return [...done.values()]}"""
BOXES = r"""
()=>[...document.querySelectorAll('#root svg path')].filter(p=>/z\s*$/i.test(p.getAttribute('d')||'')&&getComputedStyle(p).fill==='none'&&p.hasAttribute('pathLength')).map((p,i)=>{
 let o=1,e=p;while(e&&e.id!=='root'){const c=getComputedStyle(e);if(c.visibility==='hidden')o=0;o*=+c.opacity;e=e.parentElement}
 const r=p.getBoundingClientRect(),d=parseFloat(getComputedStyle(p).strokeDashoffset)||0;return {i,o,d,b:[r.left,r.top,r.right,r.bottom]}})"""


BARS = r"""
()=>{const root=document.getElementById('root'),out=[],P=[],see=e=>{let o=1;while(e&&e.id!=='root'){const c=getComputedStyle(e);if(c.visibility==='hidden'||c.display==='none')return 0;o*=+c.opacity;e=e.parentElement}return o},
 dot=(css,put)=>{const i=document.createElement('i');i.style.cssText=css;put(i);P.push(i);return i},mid=i=>{const b=i.getBoundingClientRect();return [(b.left+b.right)/2,(b.top+b.bottom)/2]};
 const B=[...root.querySelectorAll('div,span,i')].filter(e=>{const w=e.offsetWidth,h=e.offsetHeight;if(!(h>0&&h<30&&w>5*h&&w>60)||e.textContent.trim())return 0;const c=getComputedStyle(e),m=(c.backgroundColor.match(/[\d.]+/g)||[]).map(Number);return c.position!=='static'&&(m.length<4||m[3]>.4)&&see(e)>.3})
  .map(e=>['left:0','right:0'].map(s=>dot('position:absolute;width:1px;height:1px;top:50%;'+s,i=>e.appendChild(i))));
 if(B.length){const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT),N=new Set();while(w.nextNode()){const n=w.currentNode,e=n.parentElement;if(n.textContent.trim()&&!['STYLE','SCRIPT'].includes(e.tagName)&&see(e)>.3)N.add(e.classList.contains('k')?e.parentElement:e)}
  for(const e of N){const s='display:inline-block;width:0;height:1px;vertical-align:.32em',A=dot(s,i=>e.prepend(i)),Z=dot(s,i=>e.append(i)),a=mid(A),b=mid(Z),L=Math.hypot(b[0]-a[0],b[1]-a[1]),w=Z.offsetLeft-A.offsetLeft;
   if(L<40||w<20||Math.abs(Z.offsetTop-A.offsetTop)>2)continue;const ux=(b[0]-a[0])/L,uy=(b[1]-a[1])/L,em=parseFloat(getComputedStyle(e).fontSize)*L/w;      /* one line of words, its direction and size on the screen */
   for(const q of B){const [c,d]=q.map(mid),l=Math.hypot(d[0]-c[0],d[1]-c[1]),x=p=>(p[0]-a[0])*ux+(p[1]-a[1])*uy,y=p=>(p[1]-a[1])*ux-(p[0]-a[0])*uy;if(l<20||l>1.7*L||Math.min(x(d),L)-Math.max(x(c),0)<.6*L||Math.abs(y(c)+y(d))/2>Math.max(em,12))continue;
    const g=Math.atan2(y(d)-y(c),x(d)-x(c))*57.2958;if(Math.abs(g)>1.5)out.push([e.textContent.trim().slice(0,40),g])}}}
 P.forEach(i=>i.remove());return out}"""


WALK = "([id,n,fps])=>{const T=window.__timelines&&window.__timelines[id],B=" + BOXES.strip() + ",R=" + BARS.strip() + r""",boxes=[],bars={},put=k=>{if(T)T.time(k/fps)},
 box=[...document.querySelectorAll('#root svg path')].some(p=>/z\s*$/i.test(p.getAttribute('d')||'')&&p.hasAttribute('pathLength'));
 for(let k=0;k<n;k++){const r=k%4===3;if(!box&&!r&&k<n-1)continue;put(k);if(box)boxes.push(B());if(r)for(const [x,g] of R())if(!(x in bars))bars[x]=[k/fps,g]}
 return {boxes,bars}}"""


def probe(project, sc, ks, P, pages=True):
    """layout and box positions, straight from the scenes' own pages. P[scene id] is a promise: its answer lands there as soon as it is read"""
    keep = project / "build" / "motion"; keep.mkdir(parents=True, exist_ok=True); todo = []
    theme = (project / "theme.css").read_text(encoding="utf-8") if (project / "theme.css").exists() else ""
    for k in ks:
        s = sc[k]; f = project / "compositions" / f"{s['id']}.html"
        if not f.exists(): P[s["id"]].set_result({}); continue
        doc = f.read_text(encoding="utf-8"); n = int((s["f1"] - s["f0"]) / 30 * FPS); key = hashlib.sha1("|".join((PAGE, WALK, theme, str(n), doc)).encode()).hexdigest(); old = scene_clock.read(keep / f"{s['id']}.json", {})
        if old.get("key") == key: P[s["id"]].set_result(old)
        elif not pages: P[s["id"]].set_result(dict(events=[[e["on"], e["name"]] for e in scene_clock.read(project / "build" / "events" / f"{s['id']}.json", {}).get("events") or [] if e["kind"] != "move"]))
        else: todo.append((s["id"], doc, n, key))
    css = '<link rel="stylesheet" href="theme.css">' if theme else ""

    def work(desk, x):
        i, doc, n, key = x; m = re.search(r"<template[^>]*>(.*)</template>", doc, re.S); body = re.sub(r'(<video[^>]*?) src="[^"]*"', r"\1", m.group(1) if m else doc).replace('preload="auto"', 'preload="none"')
        site = look.Site(project, keep)
        try:
            site.html = (f'<!doctype html><meta charset="utf-8">{css}<style>body{{margin:0;background:#000}}</style><script src="assets/gsap.min.js"></script>'
                         f'<div id="root" style="position:relative;width:1920px;height:1080px;overflow:hidden">{re.sub(r"<img[^>]*>", scene_clock._light, body)}</div>')
            g = desk.page(1920, 1080); g.goto(site.url + "page", timeout=60000); g.evaluate("document.fonts.ready.then(()=>1)"); r = g.evaluate(WALK, [i, n, FPS]); strips = g.evaluate(PAGE)
        finally: site.close()
        ev = []; m = re.search(r"\bE=(\[.*?\]),G=(\[.*?\]),DUR=", doc, re.S)
        if m:
            ev = [(e["on"], "in " + e["n"]) for e in json.loads(m.group(1))] + [(e["off"], "out " + e["n"]) for e in json.loads(m.group(1)) if e.get("off")]
            ev += [(g["on"], g["k"] + " " + g["n"]) for g in json.loads(m.group(2))]
        m = re.search(r"\bCAM=(\[\[.*?\]\]),E=", doc, re.S)
        r.update(key=key, cam=json.loads(m.group(1)) if m else [], strips=strips, events=sorted(ev)); t = keep / f"{i}.{os.getpid()}"
        t.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8", newline="\n"); os.replace(t, keep / f"{i}.json"); P[i].set_result(r)

    def all_():
        try:
            if todo:
                look.chrome_path()
                for x, why in zip(todo, look.with_tabs(todo, work, 4)):
                    if why: print(f"{x[0]}: its page cannot be read ({why[:120]})", flush=True)
        except (Exception, SystemExit) as e:                  # noqa: BLE001
            print(f"no browser ({type(e).__name__}: {str(e)[:120]}): strips, boxes and bars are not checked", flush=True)
        for q in P.values():
            if not q.done(): q.set_result({})
    h = threading.Thread(target=all_, daemon=True); h.start(); return h


EASE = {"io": lambda u: u ** 3 * (u * (6 * u - 15) + 10), "snap": lambda u: 1 - (1 - u) ** 4, "lin": lambda u: u, "in": lambda u: u ** 3}
SPOTS = np.array([(x, y, 0) for x in (-600, 0, 600) for y in (-330, 0, 330)], float)


def camera(K, T):
    """the camera of scenekit.py at the seconds T: looked-at points, zooms, and the matrices that turn the world to the picture"""
    tm = np.array([k[0] for k in K]); i = np.where((T[:, None] <= tm).any(1), (T[:, None] <= tm).argmax(1), len(K) - 1); V = np.array([k[1:8] for k in K], float); a, b = V[np.maximum(i - 1, 0)], V[i]; t0 = tm[np.maximum(i - 1, 0)]
    u = np.array([EASE.get(K[j][8], EASE["io"])(min(1.0, max(0.0, (t - z) / max(1e-6, tm[j] - z)))) if j else 0 for t, z, j in zip(T, t0, i)])[:, None]
    c = a + (b - a) * u; c[:, 3] = a[:, 3] * (b[:, 3] / a[:, 3]) ** u[:, 0]; r = np.radians(c[:, 4:7]); C, S = np.cos(r), np.sin(r); o, e = np.zeros(len(T)), np.ones(len(T)); m = lambda *v: np.stack(v, 1).reshape(-1, 3, 3)
    return c[:, :3], c[:, 3], m(e, o, o, o, C[:, 0], -S[:, 0], o, S[:, 0], C[:, 0]) @ m(C[:, 1], o, S[:, 1], o, e, o, -S[:, 1], o, C[:, 1]) @ m(C[:, 2], -S[:, 2], o, S[:, 2], C[:, 2], o, o, o, e)


def stops(K, hz=60):
    """seconds at which the camera stands still between two fast moves that go the same way, and whether it then flies through what it stopped at.
    Speed = px a second that nine points of the picture move, at the depth the camera looks at"""
    if len(K) < 3 or K[-1][0] - K[0][0] < .3: return []
    T = np.arange(K[0][0], K[-1][0], 1 / hz); P, s, M = camera(K, T); W = P[:-1, None] + np.einsum("nji,nkj->nki", M[:-1], SPOTS[None] / s[:-1, None, None]); v = np.einsum("nij,nkj->nki", M[1:], W - P[1:, None]); D = 1600 / s
    F = (v[..., :2] * (1600 / np.maximum(D[1:, None] - v[..., 2], 30))[..., None] - SPOTS[None, :, :2]) * hz; V = np.linalg.norm(F, axis=2).mean(1); E = P + M[:, 2] * D[:, None]; out = []
    cut = sorted({int((a[0] - T[0]) * hz) for a, b in zip(K, K[1:]) if b[0] - a[0] < .04 and any(abs(x - y) > 1 for x, y in zip(a[1:4], b[1:4]))} | {-1, len(V)})      # the camera jumps to another place there
    for k in K[1:-1]:
        j = int(round((k[0] - T[0]) * hz)); lo, hi = max([c for c in cut if c < j], default=-1) + 1, min([c for c in cut if c >= j], default=len(V)); a, b = max(lo, j - 6), min(hi, j + 7)
        if b - a < 5: continue
        m = a + int(V[a:b].argmin()); L, R = V[max(lo, m - hz * 4 // 5):m + 1], V[m:min(hi, m + hz * 4 // 5)]; ia, ib = m + 1 - len(L) + int(L.argmax()), m + int(R.argmax()); peak = min(V[ia], V[ib]); f, g = F[ia].ravel(), F[ib].ravel()
        if peak < 700 or V[m] > .1 * peak or f @ g < .2 * np.linalg.norm(f) * np.linalg.norm(g): continue
        q = E[m + 1:min(hi, m + hz * 6 // 5)] - P[m]; z = q @ M[m, 2]; x = int((z < 0).argmax()) if (z < 0).any() else None; through = x is not None and np.linalg.norm(q[x] - z[x] * M[m, 2]) < 600
        zoom = [float((F[i] * SPOTS[:, :2]).sum() / (np.linalg.norm(F[i], axis=1) * np.linalg.norm(SPOTS, axis=1)).sum()) for i in (ia, ib)]      # 1 = it only goes in, -1 = only out
        if (through or (ib - ia) / hz <= .9 and (min(zoom) > .6 or max(zoom) < -.6)) and not (out and T[m] - out[-1][0] < .6): out.append((float(T[m]), float(V[ia]), float(V[ib]), through))
    return out


def frames(film, f0, n, first=0):
    """n frames of the film from frame f0 on (30 a second, `first` = film second at which the file starts), one after the other, 640 x 360, in colour"""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2", "-ss", f"{max(0, f0 / 30 - first - .01):.3f}", "-i", str(film), "-frames:v", str(n), "-an", "-vf",
                          f"fps=30,scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    try:
        while True:
            y = np.empty((H, W, 3), np.uint8); m = memoryview(y).cast("B"); k = 0
            while k < len(m) and (r := p.stdout.readinto(m[k:])): k += r
            if k < len(m): return
            yield y
    finally: p.stdout.close(); p.wait()


def pieces(sc, ks, lo, hi, whole, size=900):
    """[(from, to, scenes)] in film frames, about half a minute each and cut where a scene starts; whole = the parts without a scene too"""
    out = []
    for k in ks:
        a, b = max(lo, sc[k]["f0"]), min(hi, sc[k]["f1"])
        if out and a - out[-1][1] <= 3 and b - out[-1][0] <= size: out[-1][1] = max(b, out[-1][1]); out[-1][2].append(k)
        else: out.append([a, b, [k]])
    if not whole: return [tuple(p) for p in out]
    full, at = [], lo
    for a, b, q in out + [[hi, hi, []]]:
        while a - at > (3 if q else 0): full.append((at, min(a, at + size), [])); at = full[-1][1]
        if q: full.append((at, max(b, at), q)); at = max(b, at)
    return full


def inside(f, b, pad=.05):
    x0, y0, x1, y1 = [v / 3 for v in b]; dx, dy = (x1 - x0) * pad + 2, (y1 - y0) * pad + 2
    x0, y0, x1, y1 = int(max(0, x0 + dx)), int(max(0, y0 + dy)), int(min(W, x1 - dx)), int(min(H, y1 - dy))
    return cv2.resize(cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), (48, 48)).astype(np.float32) if x1 - x0 > 6 and y1 - y0 > 4 else None


def same(a, b):
    """likeness of two small pictures: shape and level"""
    d = float(np.abs(a - b).mean()); a, b = a - a.mean(), b - b.mean(); n = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return (float((a * b).sum()) / n if n > 1 else 1.0), d


def margins(film, t, b):
    """px between a held box and what stands out inside it, on the full-size frame: left, top, right, bottom (None: busy ground)"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(film), "-frames:v", "1", "-vf", "scale=1920:1080", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    if len(r) != 1920 * 1080 * 3: return None
    im = np.frombuffer(r, np.uint8).reshape(1080, 1920, 3).astype(int); x0, y0, x1, y1 = [int(v) for v in b]
    if x0 < 12 or y0 < 12 or x1 > 1908 or y1 > 1068: return None
    ring = np.concatenate([im[y0 - 12:y0 - 6, x0:x1].reshape(-1, 3), im[y1 + 6:y1 + 12, x0:x1].reshape(-1, 3), im[y0:y1, x0 - 12:x0 - 6].reshape(-1, 3), im[y0:y1, x1 + 6:x1 + 12].reshape(-1, 3)])
    if ring.std(0).max() > 26: return None
    c = im[y0 + 7:y1 - 6, x0 + 7:x1 - 6]; ink = np.abs(c - np.median(ring, 0)).max(2) > 70
    xs, ys = np.where(ink.mean(0) > .02)[0], np.where(ink.mean(1) > .02)[0]
    return [xs[0] + 7, ys[0] + 7, c.shape[1] - xs[-1] + 6, c.shape[0] - ys[-1] + 6] if len(xs) and len(ys) else None


BLACK = {}


def scene(a, sc, k, F, p, words, T0):
    """one scene: F = its pictures, 10 a second and 1.2 s of the next one, p = what its page says"""
    s = sc[k]; t0, t1 = s["f0"] / 30 - T0, s["f1"] / 30 - T0; bad = []; p = dict(dict(cam=[], strips=[], boxes=[], events=[], bars={}), **p); n = int((t1 - t0) * FPS); S = F[:, ::2, ::2]
    add = lambda t, c, m: bad.append((round(t0 + t, 2), s["id"], c, m))
    for o in p["strips"]:
        q = o["q"]; over = [round(v) for v in (q[0] - o["l"], o["r"] - q[2]) if v > 3]
        if over or o["t"] < q[1] - (o["b"] - o["t"]) * .35 or o["b"] > q[3] + (o["b"] - o["t"]) * .35:
            add(0, "strip-overflow", f"'{o['txt'].strip()[:46]}' sticks out of the ground painted behind it by {over or 'height'} px")
    for i in range(len(p["boxes"][0]) if p["boxes"] else 0):
        vis = [j for j, fr in enumerate(p["boxes"]) if fr[i]["o"] > .3 and fr[i]["d"] < .999]
        if not vis: continue
        j0, j1 = vis[0], min(vis[-1], n - 1, len(F) - 1)
        # the hold: until the camera leaves (box size or place changes fast) or the scene fades
        js = min(j1, j0 + 9); ref = inside(F[js], p["boxes"][js][i]["b"]) if js < len(F) else None
        if ref is not None:
            low = []
            for j in range(j0, js):
                c = inside(F[j], p["boxes"][j][i]["b"])
                if c is not None:
                    r, d = same(c, ref)
                    if r < .55 and d > 14: low.append(j)
            if low and low[-1] - j0 >= 4: add(j0 / FPS, "box-early", f"the box starts at {j0 / FPS:.1f} s of the scene, its target is there and still only from {(low[-1] + 1) / FPS:.1f} s")
        b = p["boxes"][js][i]["b"]
        if b[0] < 0 or b[1] < 0 or b[2] > 1920 or b[3] > 1080: add(js / FPS, "box-off-frame", f"held box reaches {[round(v) for v in b]}")
        m = margins(a.film, t0 + js / FPS, b)
        if m:
            for x, y, side in ((m[0], m[2], "left / right"), (m[1], m[3], "top / bottom")):
                if abs(x - y) > max(9, .6 * min(x, y) + 6): add(js / FPS, "box-uneven", f"margins {side} {x} / {y} px")
    for u, v, x in zip(p["cam"], p["cam"][1:], p["cam"][2:]):
        i, o = v[4] / u[4], x[4] / v[4]
        if (i > 1.1 and o < .9 or i < .9 and o > 1.1) and v[0] - u[0] < 3.2 and x[0] - v[0] < 1.6:
            add(v[0], "zoom-yoyo", f"scale {u[4]:.2f} -> {v[4]:.2f} -> {x[4]:.2f} around {v[0]:.1f} s: one direction, or hold a second in between")
    for x, (t, g) in p.get("bars", {}).items(): add(t, "bar-tilted", f"the bar on '{x}' is turned {abs(g):.1f} degrees against its words: make it parallel, through their middle, as long as they are")
    for t, u, v, thr in stops(p["cam"]):
        add(t, "camera-stop", f"the camera stops here between two fast moves ({u:.0f} and {v:.0f} px a second)" + (", then flies through what it stopped at" if thr else "") + ": make it one move on one curve")
    if n > 12 and len(F) > 8:                           # the black this scene stands on (None: a picture or a pale ground)
        m = [np.bincount(f.max(2).ravel(), minlength=256) for f in S[4:n - 4:3]]; v = [int(b.argmax()) for b in m if b.argmax() <= 24 and b[max(0, b.argmax() - 1):b.argmax() + 2].sum() > .45 * b.sum()]
        if len(v) > .5 * len(m):
            v = int(np.median(v)); q = np.concatenate([f[np.abs(f.max(2).astype(int) - v) <= 1] for f in S[4:n - 4:3]]).astype(int)
            if np.median(q.max(1) - q.min(1)) <= 8: BLACK[s["id"]] = (t0, v)      # grey: a black. A ground with a colour (a night sky, a dark blue sea) is a ground of its own
    if n > 12:                                          # the ground: the most common dark value of each frame
        def dark(g):
            q = g.max(1) < 40; m = int(q.sum())
            return np.array([int(np.searchsorted(np.cumsum(np.bincount(g[q, c], minlength=40)), (m + 1) // 2)) for c in range(3)], float) if m > .5 * len(g) else None
        lum = [dark(g.reshape(-1, 3)) for g in S[2:min(n, len(F)) - 2]] if len(F) > 8 else []
        j = 1
        while j < len(lum):
            a0, b0 = lum[j - 1], lum[j]
            if a0 is not None and b0 is not None and np.abs(b0 - a0).max() >= (2 if a0.max() <= 10 else 4):
                back = next((q for q in range(j + 1, min(j + 16, len(lum))) if lum[q] is not None and np.abs(lum[q] - a0).max() <= 1), None)
                if back and (back - j) / FPS > .15:
                    add((j + 2) / FPS, "ground-shift", f"the dark ground goes from {a0.astype(int).tolist()} to {b0.astype(int).tolist()} (blue, green, red) and is back {(back - j) / FPS:.1f} s later"); j = back
            j += 1
    if s.get("text") and k + 2 < len(sc) and not sc[k + 1].get("text"):      # the last scene of a film is its end, no chapter card
        c0 = sc[k + 1]["f0"] / 30 - T0 - t0; say = max([w["end"] for w in words if t0 <= w["start"] - T0 < t0 + c0] or [c0]) - T0 - t0
        i0 = max(0, int((min(say, c0) - .5) * FPS)); L = F[i0:int((c0 + 2.6) * FPS), :, :, 1].astype(np.float32).reshape(-1, H, W)
        L = np.concatenate([L[:, :H * 2 // 5], L[:, H * 3 // 5:]], 1).reshape(len(L), -1).mean(1); top, lo = float(L[:4].mean()), float(L.min()); q = (L - lo) / max(top - lo, .1)
        hi = max([j for j in range(len(q)) if q[j] > .85], default=0); dn = next((j for j in range(hi, len(q)) if q[j] < .15), len(q))
        j0 = int(c0 * FPS) - i0; B = np.concatenate([F[i0:, :H * 2 // 5], F[i0:, H * 3 // 5:]], 1)[:len(L)].astype(np.int16)     # the frame the card starts on
        df = np.abs(np.diff(B, axis=0)).mean((1, 2, 3)); near = df[max(0, j0 - 2):j0 + 3]; calm = np.median(df[max(0, j0 - 9):j0 + 12])
        if len(near) and near.max() > max(1.5, 6 * calm):
            add(c0, "abrupt-end", f"the card is cut to: everything round it changes by {near.max():.1f} levels in one frame (usually {calm:.2f}). Is the card see-through?")
        if (dn - hi) / FPS < .6 or i0 / FPS + hi / FPS < say - .05:
            add(i0 / FPS + hi / FPS, "abrupt-end", f"the picture goes in {(dn - hi) / FPS:.1f} s, from {i0 / FPS + hi / FPS - say:+.1f} s after the last word")
    ev = [(t, x) for t, x in p["events"] if -.05 <= t <= t1 - t0]
    if not ev and len(F) > 3:
        d = np.abs(np.diff(S[..., 1].astype(np.int16), axis=0)).reshape(len(F) - 1, -1).mean(1); thr = np.median(d) * 3 + 1.5
        ev = [((j + 1) / FPS, "jump") for j in range(len(d)) if d[j] > thr and j / FPS < t1 - t0]
    rows = []
    for t, x in ev:
        if rows and t - rows[-1][0] < .35: rows[-1][1].append(x)
        else: rows.append([t, [x]])
    rows.append([t1 - t0 - .75, ["scene end"]])
    cw, ch = 384, 216
    for q in range(0, len(rows), 6):
        im = np.zeros((ch * len(rows[q:q + 6]), cw * 5, 3), np.uint8)
        for y, (t, x) in enumerate(rows[q:q + 6]):
            for c, o in enumerate(OFFS if x != ["scene end"] else (0, .25, .5, .75, 1.0)):
                j = int(round((t + o) * FPS))
                if 0 <= j < len(F): im[y * ch:(y + 1) * ch, c * cw:(c + 1) * cw] = cv2.resize(F[j], (cw, ch))
                cv2.putText(im, f"{t0 + t + o:.1f}" + (f"  {s['id']} {', '.join(x)[:60]}" if c == 0 else ""), (c * cw + 5, y * ch + 14), 0, .42, (0, 255, 255), 1, cv2.LINE_AA)
        cv2.imwrite(str(a.out / f"{s['id']}_{q // 6 + 1:02d}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return bad


def share(d, over):
    """the part of a small picture that is brighter than `over`"""
    return cv2.countNonZero(cv2.threshold(d, over, 1, cv2.THRESH_BINARY)[1]) / d.size


def blinks(F, ends=()):
    """a part of the picture that is gone for a few frames: (first empty frame, how many, share of the picture, back or not). F = grey frames, 30 a second; ends = first frame of the next scene.
    It was still, loses its detail in one frame, stays empty, and is whole again in one frame, or the scene ends. What moves, fades, flickers or cuts does none of this"""
    D = [cv2.absdiff(x, y) for x, y in zip(F, F[1:])]; out = []; ed = lambda f, m: float((np.abs(cv2.Sobel(f, cv2.CV_16S, 1, 0)).astype(np.float32) + np.abs(cv2.Sobel(f, cv2.CV_16S, 0, 1)))[m].mean())
    for i, d in enumerate(D):
        if not 2 <= i < len(D) - 1 or not .01 < share(d, 16) < .6: continue
        M = cv2.morphologyEx((d > 16).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        if M.mean() < .01: continue
        jump = float(d[M].mean()); full = ed(F[i], M)
        if max(D[i - 1][M].mean(), D[i - 2][M].mean()) > .6 * jump or ed(F[i + 1], M) > .5 * full: continue
        if sum(float(D[j][M].mean()) > .4 * jump for j in range(max(0, i - 30), min(len(D), i + 45)) if not i - 1 <= j <= i + 16) >= 3: continue      # it changes like this again and again: digits that count
        end = next((e for e in ends if 0 < e - i <= 16), None)
        for k in range(i + 1, min(i + 16, len(D))):
            if end is not None and k >= end - 1:
                if k - i >= 2: out.append((i + 1, k - i, float(M.mean()), False))
                break
            if k - i <= 9 and (D[k][M] > 16).mean() > .7 and cv2.absdiff(F[k + 1], F[i])[M].mean() < .35 * jump and ed(F[k + 1], M) > .6 * full: out.append((i + 1, k - i, float(M.mean()), True)); break
            if D[k][M].mean() > .5 * jump: break
    return out


def piece(a, sc, p, P, words, lo):
    """one piece of the film, read once -> its faults, and its brightness and movement (one number a frame). P = what the pages of its scenes say"""
    u, v, ks = p; lum, mv = [], []; b0 = max(lo, min([u - 2] + [sc[k]["f0"] for k in ks])); want, last, grey, F, bad = {}, {}, [], {k: [] for k in ks}, []
    for k in ks:
        last[k] = sc[k]["f0"]
        for f in range(max(b0, sc[k]["f0"]) + 1, sc[k]["f1"] + (36 if k + 1 < len(sc) else 0), 3): want.setdefault(f, []).append(k); last[k] = f
    left = sorted(ks, key=last.get)

    def done(k): bad.extend(scene(a, sc, k, np.stack(F.pop(k)) if F[k] else np.zeros((0, H, W, 3), np.uint8), P.get(sc[k]["id"], {}), words, a.first))
    for f, y in enumerate(frames(a.film, b0, max([v + 18] + [q + 1 for q in last.values()]) - b0, a.first), b0):
        if f < v + 18: grey.append(cv2.cvtColor(cv2.resize(y, (W // 2, H // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
        for k in want.get(f, ()): F[k].append(y)
        while left and last[left[0]] <= f: done(left.pop(0))
    for k in left: done(k)
    for i, n, m, back in blinks(grey, [sc[k]["f1"] - b0 for k in range(len(sc)) if b0 < sc[k]["f1"] <= v + 18]):
        if u <= b0 + i < v:
            bad.append((round((b0 + i) / 30, 2), next((s["id"] for s in sc if s["f0"] <= b0 + i < s["f1"]), "film"), "blink", f"{m:.0%} of the picture is empty for {n} frame{'s' * (n > 1)}" + ("" if back else ", then the scene ends") + ": a picture that was not loaded, or a layer that ends too early"))
    i = u - b0
    while i < min(v - b0, len(grey)):                                            # a flash to full white: 1.5 % of the picture may be anything
        n = 0
        while i + n < min(v - b0, len(grey)) and share(grey[i + n], 235) >= .985: n += 1
        if n: bad.append((round((b0 + i) / 30, 2), next((s["id"] for s in sc if s["f0"] <= b0 + i < s["f1"]), "film"), "white-flash", f"the whole picture is white for {n} frame{'s' * (n > 1)}: a flash nobody may see, less light at its peak"))
        i += n or 1
    for i in range(u - b0, min(v - b0, len(grey))):
        lum.append(cv2.mean(grey[i])[0]); mv.append(share(cv2.absdiff(grey[i + 3], grey[i]), 2) if i + 3 < len(grey) else 1)
    return bad, lum, mv


def helper():
    """--helper: another copy of this program, that takes pieces from the first one (a line in, a line out). Threads would wait for each other here"""
    a = json.loads(sys.stdin.readline()); sc, words, lo = a["sc"], a["words"], a["lo"]; q = types.SimpleNamespace(film=a["film"], out=Path(a["out"]), first=a["first"]); cv2.setNumThreads(1); priority.apply()
    for line in sys.stdin:
        p, P = json.loads(line); bad, lum, mv = piece(q, sc, p, P, words, lo); print(json.dumps([bad, lum, mv, {i: BLACK[i] for i in P if i in BLACK}]), flush=True)


def read_all(a, sc, ps, P, words, lum, mv, lo):
    """every piece, side by side in helpers; a piece starts as soon as the pages of its scenes are read -> the faults"""
    q, lock, bad = list(ps)[::-1], threading.Lock(), []; me = dict(film=str(a.film), out=str(a.out), first=a.first, sc=sc, words=[dict(start=w["start"], end=w["end"]) for w in words], lo=lo)

    def one(_):
        h = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--helper"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=dict(os.environ, OPENBLAS_NUM_THREADS="1"))
        try:
            h.stdin.write(json.dumps(me) + "\n")
            while True:
                with lock:
                    if not q: return
                    p = q.pop()
                h.stdin.write(json.dumps([p, {sc[k]["id"]: P[sc[k]["id"]].result() for k in p[2]}]) + "\n"); h.stdin.flush(); r = h.stdout.readline()
                if not r: raise RuntimeError(f"a helper stopped at {p[0] / 30:.0f} to {p[1] / 30:.0f} s of the film: see its message above")
                r = json.loads(r); lum[p[0] - lo:p[0] - lo + len(r[1])] = r[1]; mv[p[0] - lo:p[0] - lo + len(r[2])] = r[2]
                with lock: bad.extend(tuple(b) for b in r[0]); BLACK.update(r[3])
        finally: h.stdin.close(); h.wait()
    n = min(len(ps), max(2, min(8, priority.jobs())))
    with ThreadPoolExecutor(n) as ex: list(ex.map(one, range(n)))
    return bad


def shots_of(a):
    """the scenes with their frames: the file that was given, or what the project's scenes say themselves when that one is not there or is only the plan (build/timeline.json)"""
    d = json.loads(a.scenes.read_text(encoding="utf-8")) if a.scenes.exists() else {}
    if not isinstance(d, dict) or d.get("scenes") or any("start_f" in x for x in d.get("shots") or []): return d
    recs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((a.project / "build/shots").glob("*.json"))]; recs = sorted((r for r in recs if "start_f" in r), key=lambda r: r["start_f"])
    if not recs: sys.exit(f"{a.scenes}: no scenes with frames in it, and none in {a.project}/build/shots")
    print(f"{a.scenes} has no frames: the {len(recs)} scenes of {a.project}/build/shots are taken"); return {"shots": recs}

def stuck(lum, mv, first):
    """the whole film, not scene by scene: pictures that stand still, black holes. Both came from a join or a worker that looked fine on stills"""
    bad = []
    for name, on, least, say in (("black-gap", lum < 2.5, 21, "of black"), ("frozen", (mv < .0004) & (lum >= 2.5), 45, "without any movement")):
        k = 0
        for i, v in enumerate(list(on) + [False]):
            if v: k += 1; continue
            if k >= least and not (name == "black-gap" and (i >= len(on) - 15 or i - k < 9)): bad.append((round(first + (i - k) / 30, 2), "film", name, f"{k / 30:.1f} s {say}"))
            k = 0
    return bad


def spoken(texts, sc, words, E):
    """texts that leave, and scenes that change, before the words are finished"""
    nm = lambda v: re.sub(r"[^a-z0-9]", "", v.lower()); N = [nm(w.get("word") or w.get("w") or "") for w in words]; bad = []; over = {s["id"]: s["f1"] / 30 for s in sc}
    for sid, t in texts:
        q = [v for v in map(nm, t["text"].split()) if v]; end = t["end"]
        if len(q) < (3 if re.search(r"[.!?\u2026][\"'\u201d\u2019)]*\s*$", t["text"]) else 5): continue      # a name, a date, a tag: it may leave with its shot
        if end < t["start"] + .1: end = min([x["start"] for s, x in texts if s == sid and x["start"] > t["start"] + .1] + [over.get(sid, end)])      # only its arrival is written down
        hit = [i + 2 for i in range(len(N) - 2) if N[i:i + 3] == q[-3:] and t["start"] - 4 < words[i + 2]["start"] < end + 2]
        hit = [i for i in hit if sum(m.size for m in difflib.SequenceMatcher(None, q, N[max(0, i - len(q) * 3 // 2):i + 1], False).get_matching_blocks()) >= .7 * len(q)]      # the voice reads it along
        if hit:
            i = min(hit, key=lambda i: abs(E[i] - end)); h = end - E[i]
            if h < .25: bad.append((round(end, 2), sid, "text-cut-short", f"'{t['text'][-40:]}' leaves {h:+.2f} s after its last word is said: hold it 0.3 s or more, and open a breath in the voice if there is no room"))
    on = {}
    for sid, t in texts: on.setdefault(sid, []).append(t["text"])
    rows = [dict(id=s["id"], start=s["f0"] / 30, end=s["f1"] / 30, line=s.get("text"), words_span=s.get("words_span"), built=s.get("built", True), texts=on.get(s["id"])) for s in sc]
    silent = {s["id"] for s in sc if not s.get("text", "x")}       # a silent card closes the scene before it: abrupt-end looks at that
    for sid, t, nxt, late, word, _ in shotbook.last_words(rows, shotbook.word_clock(words), E):
        if late > .05 and nxt not in silent: bad.append((round(t, 2), sid, "word-cut", f"the next scene arrives {late:.2f} s before '{word}' is finished"))
    return bad


def moving(r, project):
    """a scene of footage: its page plays a clip, or the plan calls it that and no page is there to ask"""
    f = Path(project) / "compositions" / f"{r['id']}.html"; m = r.get("meta") or {}
    return bool(re.search(r"<video\b", f.read_text(encoding="utf-8", errors="replace"))) if f.exists() else m.get("type") in ("footage", "broll", "clip")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", type=Path); ap.add_argument("--project", type=Path, required=True); ap.add_argument("--scenes", type=Path, required=True)
    ap.add_argument("--words", type=Path); ap.add_argument("--voice", type=Path, help="the voice alone, on the film's clock"); ap.add_argument("--out", type=Path, required=True); ap.add_argument("--only", default="")
    ap.add_argument("--no-pages", action="store_true", help="only the filmed file: no browser is asked, so the sheets are there in seconds while others write (boxes, strips and bars of pages that were not read before are left out)")
    ap.add_argument("--first", type=float, help="film second at which this file starts (a preview of one passage). Not given: what fast_render.py --stretch wrote beside its file (FILM.first), else 0")
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); priority.apply(); priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))      # below normal, and no efficiency mode for the browsers
    if a.first is None: a.first = float(f.read_text()) if (f := a.film.with_suffix(".first")).exists() else 0.0
    d = shots_of(a); k30 = 30 / film_rate.of(a.project)      # everything below counts in 30 a second
    sc = d.get("scenes") or [dict(id=x["id"], f0=round(x["start_f"] * k30), f1=round(x["end_f"] * k30), built=shotbook.built((x.get("meta") or {}).get("type"), (x.get("meta") or {}).get("role"), shotbook.devices_named(x), {}), **{k: v for k, v in (("text", (x.get("meta") or {}).get("line")), ("words_span", (x.get("meta") or {}).get("words_span"))) if v}) for x in d["shots"]] if isinstance(d, dict) else d; only = set(filter(None, a.only.split(",")))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(a.film)], capture_output=True, text=True).stdout)
    sc = [s for s in sc if s["f0"] / 30 >= a.first - .02 and s["f0"] / 30 - a.first < dur - .2]
    words = json.loads(a.words.read_text(encoding="utf-8")) if a.words else []; words = words.get("words", words) if isinstance(words, dict) else words
    ks = [k for k, s in enumerate(sc) if not only or s["id"] in only]; P = {sc[k]["id"]: Future() for k in ks}; lo = round(a.first * 30); n = round(dur * 30); lum, mv = np.full(n, 99.), np.ones(n); probe(a.project, sc, ks, P, not a.no_pages)
    ex = ThreadPoolExecutor(1); seen = ex.submit(flash_pictures.changes, a.film, a.first, dur, [(sc[k]["f0"] / 30 - 2, sc[k]["f1"] / 30 + 2) for k in ks] if only else None)      # beside the rest
    bad = read_all(a, sc, pieces(sc, ks, lo, lo + n, not only), P, words, lum, mv, lo)
    bad += stuck(lum, mv, a.first)
    if words:
        T = [(x["id"], t) for x in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((a.project / "build/shots").glob("*.json"))) if x.get("start_f") is not None and x["id"] in {s["id"] for s in sc}
             for t in shotbook.film_texts((x.get("meta") or {}).get("texts"), x["start_f"] * k30 / 30, x["end_f"] * k30 / 30)[0] or [] if t.get("text") and t.get("end") is not None]
        bad += [b for b in spoken(T, sc, words, shotbook.word_ends(shotbook.word_clock(words), a.voice)) if not only or b[1] in only]
    try:
        first, last = a.first - .02, a.first + dur + .02
        kept = {s["id"]: scene_clock.read(a.project / "build" / "events" / f"{s['id']}.json", {}).get("events") for s in sc if not only or s["id"] in only} if a.no_pages else None
        for x in scene_clock.late(a.project, only or {s["id"] for s in sc}, shotbook.word_clock(words), say=print, E=kept and {i: e for i, e in kept.items() if e is not None}):
            if first <= x["film"] <= last: bad.append((round(x["film"], 2), x["id"], "late-text", scene_clock.late_line(x).split(": ", 1)[1]))
    except Exception as e:                                                       # noqa: BLE001
        print(f"late-text: not checked ({type(e).__name__}: {e})")
    try:
        recs = d.get("shots") or [dict(id=s["id"], start_f=s["f0"], end_f=s["f1"], meta=dict(s.get("meta") or {}, texts=s.get("texts"))) for s in sc]
        shots, least = flash_pictures.for_film(a.project, recs, {r["id"]: scene_clock.read(a.project / "build" / "events" / f"{r['id']}.json", {}).get("events") for r in recs})
        bad += [(t, s, "flash-picture", say) for t, s, say in flash_pictures.judge(seen.result(), shots, a.first, a.first + dur, least) if not only or s in only]
    except Exception as e:                                                       # noqa: BLE001
        bad.append((a.first, "film", "flash-picture", f"could not be checked ({type(e).__name__}: {e}): a check that breaks never passes"))
    try:
        real = {r["id"] for r in d.get("shots") or [] if moving(r, a.project)}
        bad += [(t, s, "shimmer", say) for t, s, say in shimmer.look_at(a.film, [(sc[k]["id"], sc[k]["f0"] / 30, min(sc[k]["f1"] / 30, a.first + dur)) for k in ks if sc[k]["id"] not in real], a.first, max(2, min(4, priority.jobs())))]
    except Exception as e:                                                       # noqa: BLE001
        bad.append((a.first, "film", "shimmer", f"could not be checked ({type(e).__name__}: {e}): a check that breaks never passes"))
    lo = min((v for _, v in BLACK.values()), default=0)      # one black for the whole film
    bad += [(round(t, 2), s, "black-level", f"this scene stands on black {v}, the film's black is {lo}: a lighter ground hides under it") for s, (t, v) in BLACK.items() if v > lo + 2]
    bad.sort(); md = ["# Motion check", "", f"{a.film.name}: {len(bad)} measured faults. Look at every sheet in this folder as well.", "", "| time | scene | check | what |", "|---|---|---|---|"]
    md += [f"| {int(t // 60)}:{t % 60:04.1f} | {s} | {c} | {m} |" for t, s, c, m in bad]
    (a.out / "MOTION.md").write_text("\n".join(md) + "\n", encoding="utf-8"); print("\n".join(md[2:])); sys.exit(bool(bad))


if __name__ == "__main__":
    helper() if sys.argv[1:] == ["--helper"] else main()
