#!/usr/bin/env python3
"""motion_check.py - what stills hide: things that are wrong only at the moment they arrive, or at a scene's end.
Run it on every render, previews included, BEFORE anybody sees the clip.

  motion_check.py FILM.mp4 --project PROJECT --scenes scenes.json [--words words.json --voice voice.wav] --out review/motion [--only S02,S05]

It writes MOTION.md (measured faults, exit 1 when there are any) and one sheet per scene, `<scene>_NN.jpg`: a row per event
(something arrives, a box is drawn, a scene ends) with the frames 0.1 s before and 0.1 / 0.3 / 0.6 / 1.1 s after it. LOOK AT
EVERY SHEET: the measures catch these faults, your eyes catch the rest.

  strip-overflow   text wider or taller than the dark strip / card / pill painted behind it
  box-early        a pointing box starts while its target is not there yet, or the target changes under it
  box-uneven       a pointing box with clearly different margins on its sides
  bar-tilted       a bar that crosses words out or underlines them is turned against them: it runs parallel to its words
  box-off-frame    part of a pointing box is outside the picture while it is held
  abrupt-end       before a chapter card the picture stops on the last word or drops to black at once, instead of sinking
                   away under the card
  ground-shift     the dark ground gets darker or lighter for a moment and comes back (a blur filter without
                   color-interpolation-filters="sRGB", a glow or a grade that switches on during a move)
  black-level      a dark scene or card that stands on a lighter black than the rest of the film
  text-cut-short   a sentence on screen leaves less than 0.3 s after its last word is said (needs --words)
  word-cut         the next scene arrives before the last word of this one is finished (needs --words; --voice, the voice alone on
                   the film's clock, gives the real end of the word: a transcript is off by up to 0.3 s). `shotbook.py book` prints the
                   same before the render. A plain picture may come 0.2 s early; a word that opens the next scene's line is no fault
  frozen           the picture does not change at all for 1.5 s or more (a broken join or a stuck clip; a real hold keeps a drift)
  black-gap        0.7 s or more of black inside the film (a part rendered without its scene)
  zoom-yoyo        the camera pushes in and pulls out again (or the reverse) without a hold between the two
  camera-stop      the camera stops dead between two fast moves in the same direction: a stutter, worst when it then flies through
                   what it stopped at. One move = one curve (scenes made with scenekit.py)
  blink            a part of the picture is gone for 1 to 9 frames and comes back, or goes in the last half second before a cut: a picture
                   that was not loaded in one render worker, a layer that ends too early

scenes.json (or the project's shots.json): {"scenes": [{"id", "f0", "f1", "text"}]} in frames; an empty text = a silent card. Compositions made with
scenekit.py carry their own list of events; for any other, events are the jumps found in the picture.
"""
import argparse, json, os, re, subprocess, sys, tempfile, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import priority, shotbook

FPS, W, H = 10, 640, 360
OFFS = (-.1, .1, .3, .6, 1.1)
PAGE = r"""
()=>{const seen=[];const px=v=>{const m=(v||'').match(/rgba?\(([^)]+)\)/);if(!m)return 0;const p=m[1].split(',').map(Number);return p.length>3?p[3]:1};
 const st=document.createElement('style');st.textContent='*{transform:none!important;perspective:none!important;filter:none!important}.k{display:inline-block!important}';document.head.appendChild(st);
 const root=document.getElementById('root').getBoundingClientRect();
 const w=document.createTreeWalker(document.getElementById('root'),NodeFilter.SHOW_TEXT);const done=new Map();
 while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim()||['STYLE','SCRIPT'].includes(n.parentElement.tagName))continue;
  const r=document.createRange();r.selectNodeContents(n);const b=r.getBoundingClientRect();if(b.width<2)continue;
  let e=n.parentElement,p=null;while(e&&e.id!=='root'){const c=getComputedStyle(e);if(px(c.backgroundColor)>.2){p=e;break}
   const s=[...e.children].find(k=>{const q=getComputedStyle(k);return q.position==='absolute'&&!k.textContent.trim()&&px(q.backgroundColor)>.2&&k.getBoundingClientRect().height>=b.height*.7});if(s){p=s;break}
   e=e.parentElement}
  if(!p)continue;const q=p.getBoundingClientRect();if(q.width>=1500&&q.height>=700)continue;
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


def probe(project, sc, only):
    """layout and box positions, straight from the scene's own page"""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome"); pg = b.new_page(viewport=dict(width=1920, height=1080))
        tmp = project / "_motion_probe.html"
        for s in sc:
            f = project / "compositions" / f"{s['id']}.html"
            if (only and s["id"] not in only) or not f.exists(): continue
            doc = f.read_text(encoding="utf-8"); m = re.search(r"<template[^>]*>(.*)</template>", doc, re.S); body = m.group(1) if m else doc
            css = '<link rel="stylesheet" href="theme.css">' if (project / "theme.css").exists() else ""
            tmp.write_text(f'<!doctype html><meta charset="utf-8">{css}<style>body{{margin:0;background:#000}}</style><script src="assets/gsap.min.js"></script>'
                           f'<div id="root" style="position:relative;width:1920px;height:1080px;overflow:hidden">{body}</div>', encoding="utf-8")
            pg.goto(tmp.resolve().as_uri(), wait_until="load"); pg.evaluate("document.fonts.ready")
            d = (s["f1"] - s["f0"]) / 30; tr = []; bars = {}
            for k in range(int(d * FPS)):
                pg.evaluate(f"()=>{{const T=window.__timelines&&window.__timelines['{s['id']}'];if(T)T.time({k / FPS})}}")
                tr.append(pg.evaluate(BOXES))
                if k % 4 == 3:
                    for x, g in pg.evaluate(BARS): bars.setdefault(x, (k / FPS, g))
            ev = []
            m = re.search(r"\bE=(\[.*?\]),G=(\[.*?\]),DUR=", doc, re.S)
            if m:
                ev = [(e["on"], "in " + e["n"]) for e in json.loads(m.group(1))] + [(e["off"], "out " + e["n"]) for e in json.loads(m.group(1)) if e.get("off")]
                ev += [(g["on"], g["k"] + " " + g["n"]) for g in json.loads(m.group(2))]
            m = re.search(r"\bCAM=(\[\[.*?\]\]),E=", doc, re.S); cam = json.loads(m.group(1)) if m else []
            out[s["id"]] = dict(cam=cam, strips=pg.evaluate(PAGE), boxes=tr, bars=bars, events=sorted(ev))
        b.close(); tmp.unlink(missing_ok=True)
    return out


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


def grab(film, t0, t1):
    r = subprocess.run(["ffmpeg", "-v", "error", "-threads", "2", "-ss", f"{max(0, t0):.3f}", "-t", f"{t1 - max(0, t0):.3f}", "-i", str(film), "-an", "-vf",
                        f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, H, W, 3)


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


def scene(a, sc, k, P, words, T0):
    s = sc[k]; t0, t1 = s["f0"] / 30 - T0, s["f1"] / 30 - T0; bad = []; p = P.get(s["id"], dict(cam=[], strips=[], boxes=[], events=[]))
    tail = 1.2 if k + 1 < len(sc) else 0; F = grab(a.film, t0, t1 + tail); n = int((t1 - t0) * FPS)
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
        m = [np.bincount(f.max(2).ravel(), minlength=256) for f in F[4:n - 4:3]]; v = [int(b.argmax()) for b in m if b.argmax() <= 24 and b[max(0, b.argmax() - 1):b.argmax() + 2].sum() > .45 * W * H]
        if len(v) > .5 * len(m): BLACK[s["id"]] = (t0, int(np.median(v)))
    if n > 12:                                          # the ground: the most common dark value of each frame
        G = F[2:n - 2].reshape(max(0, min(n, len(F)) - 4), -1, 3) if len(F) > 8 else np.zeros((0, 1, 3), np.uint8)
        lum = [np.median(g[g.max(1) < 40], 0) if (g.max(1) < 40).mean() > .5 else None for g in G]
        j = 1
        while j < len(lum):
            a0, b0 = lum[j - 1], lum[j]
            if a0 is not None and b0 is not None and np.abs(b0 - a0).max() >= (2 if a0.max() <= 10 else 4):
                back = next((q for q in range(j + 1, min(j + 16, len(lum))) if lum[q] is not None and np.abs(lum[q] - a0).max() <= 1), None)
                if back and (back - j) / FPS > .15:
                    add((j + 2) / FPS, "ground-shift", f"the dark ground goes from {a0.astype(int).tolist()} to {b0.astype(int).tolist()} (blue, green, red) and is back {(back - j) / FPS:.1f} s later"); j = back
            j += 1
    if s.get("text") and k + 1 < len(sc) and not sc[k + 1].get("text"):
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
        d = np.abs(np.diff(F[..., 1].astype(np.int16), axis=0)).reshape(len(F) - 1, -1).mean(1); thr = np.median(d) * 3 + 1.5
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


def blinks(F, ends=()):
    """a part of the picture that is gone for a few frames: (first empty frame, how many, share of the picture, back or not). F = grey frames, 30 a second; ends = first frame of the next scene.
    It was still, loses its detail in one frame, stays empty, and is whole again in one frame, or the scene ends. What moves, fades, flickers or cuts does none of this"""
    D = [cv2.absdiff(x, y) for x, y in zip(F, F[1:])]; out = []; ed = lambda f, m: float((np.abs(cv2.Sobel(f, cv2.CV_16S, 1, 0)).astype(np.float32) + np.abs(cv2.Sobel(f, cv2.CV_16S, 0, 1)))[m].mean())
    for i, d in enumerate(D):
        if not 2 <= i < len(D) - 1 or not .01 < (d > 16).mean() < .6: continue
        M = cv2.morphologyEx((d > 16).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
        if M.mean() < .01: continue
        jump = float(d[M].mean()); full = ed(F[i], M)
        if max(D[i - 1][M].mean(), D[i - 2][M].mean()) > .6 * jump or ed(F[i + 1], M) > .5 * full: continue
        end = next((e for e in ends if 0 < e - i <= 16), None)
        for k in range(i + 1, min(i + 16, len(D))):
            if end is not None and k >= end - 1:
                if k - i >= 2: out.append((i + 1, k - i, float(M.mean()), False))
                break
            if k - i <= 9 and (D[k][M] > 16).mean() > .7 and cv2.absdiff(F[k + 1], F[i])[M].mean() < .35 * jump and ed(F[k + 1], M) > .6 * full: out.append((i + 1, k - i, float(M.mean()), True)); break
            if D[k][M].mean() > .5 * jump: break
    return out


def stuck(film, first, dur, sc=()):
    """the whole film, not scene by scene: pictures that stand still, black holes, and what is gone for a few frames. All came from a join or a worker that looked fine on stills"""
    def rd(t):
        b = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{t:.3f}", "-t", "30.6", "-i", str(film), "-an", "-vf", "fps=30,scale=320:180", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        A = np.frombuffer(b, np.uint8).reshape(-1, 180, 320); at = lambda f: f - round((first + t) * 30)
        gone = [(round(first + t + i / 30, 2), next((s["id"] for s in sc if s["f0"] <= i + round((first + t) * 30) < s["f1"]), "film"), "blink", f"{m:.0%} of the picture is empty for {n} frame{'s' * (n > 1)}" + ("" if back else ", then the scene ends") + ": a picture that was not loaded, or a layer that ends too early") for i, n, m, back in blinks(A, [at(s["f1"]) for s in sc]) if i < 900]
        F = A[:900:3].astype(np.int16); return F.mean((1, 2)), [float((np.abs(y - x) > 2).mean()) for x, y in zip(F, F[1:])] + [1.0] * bool(len(F)), gone
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(rd, np.arange(0, dur, 30)))
    lum = np.concatenate([r[0] for r in R]); mv = np.concatenate([r[1] for r in R]); bad = [b for r in R for b in r[2]]
    for name, on, least, say in (("black-gap", lum < 2.5, .7, "of black"), ("frozen", (mv < .0004) & (lum >= 2.5), 1.5, "without any movement")):
        k = 0
        for i, v in enumerate(list(on) + [False]):
            if v: k += 1; continue
            if k / FPS >= least and not (name == "black-gap" and (i >= len(on) - 5 or i - k < 3)): bad.append((round(first + (i - k) / FPS, 2), "film", name, f"{k / FPS:.1f} s {say}"))
            k = 0
    return bad


def spoken(texts, sc, words, E):
    """texts that leave, and scenes that change, before the words are finished"""
    nm = lambda v: re.sub(r"[^a-z0-9]", "", v.lower()); N = [nm(w.get("word") or w.get("w") or "") for w in words]; bad = []
    for sid, t in texts:
        q = [nm(v) for v in t["text"].split()]; q = [v for v in q if v][-3:]
        hit = [i + len(q) - 1 for i in range(len(N) - len(q) + 1) if q and N[i:i + len(q)] == q]
        hit = [i for i in hit if t["start"] - 4 < words[i]["start"] < t["end"] + 2]
        if hit:
            i = min(hit, key=lambda i: abs(E[i] - t["end"])); h = t["end"] - E[i]
            if h < .28: bad.append((round(t["end"], 2), sid, "text-cut-short", f"'{t['text'][-40:]}' leaves {h:+.2f} s after its last word is said: hold it 0.3 s or more, and open a breath in the voice if there is no room"))
    on = {}
    for sid, t in texts: on.setdefault(sid, []).append(t["text"])
    rows = [dict(id=s["id"], start=s["f0"] / 30, end=s["f1"] / 30, line=s.get("text"), words_span=s.get("words_span"), built=s.get("built", True), texts=on.get(s["id"])) for s in sc]
    silent = {s["id"] for s in sc if not s.get("text", "x")}       # a silent card closes the scene before it: abrupt-end looks at that
    for sid, t, nxt, late, word, _ in shotbook.last_words(rows, shotbook.word_clock(words), E):
        if late > .05 and nxt not in silent: bad.append((round(t, 2), sid, "word-cut", f"the next scene arrives {late:.2f} s before '{word}' is finished"))
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", type=Path); ap.add_argument("--project", type=Path, required=True); ap.add_argument("--scenes", type=Path, required=True)
    ap.add_argument("--words", type=Path); ap.add_argument("--voice", type=Path, help="the voice alone, on the film's clock"); ap.add_argument("--out", type=Path, required=True); ap.add_argument("--only", default="")
    ap.add_argument("--first", type=float, default=0, help="film second at which this file starts (a preview of one passage)")
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); priority.apply(); priority.guard_tree(types.SimpleNamespace(pid=os.getpid(), poll=lambda: None))      # below normal, and no efficiency mode for the browsers
    d = json.loads(a.scenes.read_text(encoding="utf-8")); sc = d.get("scenes") or [dict(id=x["id"], f0=x["start_f"], f1=x["end_f"], built=shotbook.built((x.get("meta") or {}).get("type"), (x.get("meta") or {}).get("role"), shotbook.devices_named(x), {}), **{k: v for k, v in (("text", (x.get("meta") or {}).get("line")), ("words_span", (x.get("meta") or {}).get("words_span"))) if v}) for x in d["shots"]] if isinstance(d, dict) else d; only = set(filter(None, a.only.split(",")))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(a.film)], capture_output=True, text=True).stdout)
    sc = [s for s in sc if s["f0"] / 30 >= a.first - .02 and s["f0"] / 30 - a.first < dur - .2]
    words = json.loads(a.words.read_text(encoding="utf-8")) if a.words else []; words = words.get("words", words) if isinstance(words, dict) else words
    P = probe(a.project, sc, only); bad = [b for b in stuck(a.film, a.first, dur, sc) if not only or b[1] in only or b[1] == 'film']
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(lambda k: scene(a, sc, k, P, words, a.first), [k for k, s in enumerate(sc) if not only or s["id"] in only]): bad += r
    if words:
        T = [(x["id"], t) for x in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((a.project / "build/shots").glob("*.json"))) if x.get("start_f") is not None
             for t in shotbook.film_texts((x.get("meta") or {}).get("texts"), x["start_f"] / 30, x["end_f"] / 30)[0] or [] if t.get("text") and t.get("end") is not None]
        bad += [b for b in spoken(T, sc, words, shotbook.word_ends(shotbook.word_clock(words), a.voice)) if not only or b[1] in only]
    lo = min((v for _, v in BLACK.values()), default=0)      # one black for the whole film
    bad += [(round(t, 2), s, "black-level", f"this scene stands on black {v}, the film's black is {lo}: a lighter ground hides under it") for s, (t, v) in BLACK.items() if v > lo + 2]
    bad.sort(); md = ["# Motion check", "", f"{a.film.name}: {len(bad)} measured faults. Look at every sheet in this folder as well.", "", "| time | scene | check | what |", "|---|---|---|---|"]
    md += [f"| {int(t // 60)}:{t % 60:04.1f} | {s} | {c} | {m} |" for t, s, c, m in bad]
    (a.out / "MOTION.md").write_text("\n".join(md) + "\n", encoding="utf-8"); print("\n".join(md[2:])); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
