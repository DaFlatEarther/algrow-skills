#!/usr/bin/env python3
"""
scenekit.py - build a film in SCENES, not in effects. One scene = one world of DNA.md, held 5 to 25 seconds in real 3D
space; things are ADDED in it on the exact words of the voice while one camera glides through. For channels whose
fingerprint shows long worlds; a channel of quick cuts is built with shotbook.py directly. Both book into one project.

1. The clock. build/scenes.txt, one scene per line: `id | first words of the scene | world`. `id | +0.9 | card` = no
   words: it starts 0.9 s after the last spoken word and lasts until the next scene; the scene before it stays under it for 2.6 s and
   sinks away by itself (rule R18; let the camera pull out too): do not call ground() in a card, it is see-through. Scenes start on words, so a new voice only needs this command again and a rebuild:
       python scenekit.py clock build/scenes.txt --words build/words.json --total 164.0 --out build/scenes.json
   A 4th column says how the scene arrives (references/transitions.md). Nothing = through black. Two-sided, 16 frames, both cameras move and
   the two scenes overlap: `dive`, `pull`, `lens #7a0907`, `whip u` (l r u d), `pass figure.png`, `burn`, `glitch`; a colour after dive or pull
   makes them pass through it. One-sided: `cut`, `match` (you open on the same object, same place and size), `open` (from black, after a card):
       S04 | He showed it to his | desk | dive

2. A scene file (scenes/S09.py):
       import sys; sys.path.insert(0, r"<skill_dir>/scripts"); from scenekit import *
       setup("project", "build/scenes.json", "build/words.json", fonts={"UI": "InterTight-600.ttf"}, src=["src"], accent="#e8141c")
       s = Scene('S09', ref=("../<slug>-pack/reap/hd/VIDEO.mp4", 505.0))     # the reference scene it is built after
       s.ground(); s.grid()                                        # the world
       s.logo('acme.svg', 0, 0, h=150, on=s.w('Acme'), label='Acme')
       s.cam(0, x=0, y=0, s=1, rx=50); s.cam(s.w('quietly'), x=900, s=1.4, rx=40)
       s.save()                                                             # composition + shot record, as shotbook.py does
   Changes of picture, one example each (motion_blur.py finds the arrivals and the dives in the page):
       s.goes = dict(x=-262, y=-112); s.comes = dict(x=0, y=40, s=6)     # the point this scene dives into / the close-up it comes out of (s = zoom, rz = roll)
       s.through(t, x=310, y=-60, s=12, to=dict(x=2400, y=0, s=1.1))        # inside a scene: into the lens at (310, -60), out in the next place
       p = s.page('article.png', (0, 300, 1200, 900), 1300); s.lift(p, [((90, 410, 1080, 446), s.w('nobody')), ((90, 452, 640, 488), s.w('about it'))], up=s.w('about it', end=True))

3. shotbook.py book, stills_check.py, the render, motion_check.py (it reads the scenes' own clock from the pages).

SPACE. Units = pixels at zoom 1. x right, y DOWN, z toward the viewer. The map plane is z=0 (the grid lies on it).
CAMERA. s.cam(t, x, y, z, s, rx, ry, rz, ease): looks AT the point (x, y, z), s = zoom there (1 = life size; the frame shows
1920 x 1080 units), rx > 0 = the top of the map leans away (55-62 = a floor, 0 = seen from the front), ry = turn, rz = roll. Keys
are eased ('io' smooth, 'snap' fast start and long settle, 'lin'). A slow drift is added. One direction at a time (rule R17).
TIMES are seconds inside the scene. s.w('phrase') = when that phrase is SAID (use it for everything), s.w('phrase', end=True).
FOCUS: things far in front of / behind the looked-at point go soft (dof=0 turns it off for one element).
on / off = when an element enters / leaves (never seen before `on`, whatever its enter); enter = 'blur' (soft -> sharp), 'swing' (rises steeply tilted and settles), 'fade',
'rise', 'pop', 'cut', 'none': take the one the channel uses. bb=True = billboard: it faces the camera whatever the tilt.
"""
import argparse, html as _h, json, math, re, shutil, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / 'lib')]
import one_browser  # noqa
from shotbook import Book, vid  # noqa
from PIL import Image, ImageFont, ImageStat
Image.MAX_IMAGE_PIXELS = None
FPS, UNDER = 30, 2.6                 # UNDER = how long a scene stays under the chapter card that follows it
TR, TWO, ONE = 16, ('dive', 'pull', 'lens', 'whip', 'pass', 'burn', 'glitch'), ('cut', 'match', 'open')      # TR = frames two scenes share in a two-sided transition
PROJECT = AS = BOOK = None; SRC, SC, WORDS, FONTS = [], {}, [], {}
ACCENT, LIGHT = '#e8141c', '#f4f7fb'
BLACK = '<div style="position:absolute;inset:0;background:#000"></div>'
GLOW = 'drop-shadow(0 0 5px rgba(225,236,255,.75)) drop-shadow(0 0 20px rgba(150,185,255,.42))'

GLITCH = ('<filter id="gl@" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="0.0008 0.021" numOctaves="1" seed="3" result="n"/>'
          '<feColorMatrix in="n" values="3.4 0 0 0 -1.2  0 0 0 0 .5  0 0 0 0 .5  0 0 0 0 1" result="q"/><feComponentTransfer in="q" result="m"><feFuncR type="discrete" tableValues=".5 .12 .5 .5 .34 .5 .5 .5 .72 .5 .95 .5"/></feComponentTransfer>'
          '<feDisplacementMap in="SourceGraphic" in2="m" scale="0" xChannelSelector="R" yChannelSelector="G"/></filter>')


def setup(project, scenes, words, fonts, src=(), accent=ACCENT, light=LIGHT, glow=GLOW):
    """fonts = {'UI': 'file in assets', ...}: 'UI' is the channel's label font, add one key per role; src = folders of sourced files"""
    global PROJECT, AS, BOOK, SRC, SC, WORDS, FONTS, ACCENT, LIGHT, GLOW
    PROJECT = Path(project).resolve(); AS = PROJECT / 'assets'; BOOK = Book(str(PROJECT), fps=FPS); SRC = [Path(x).resolve() for x in src]
    SC = {x['id']: x for x in json.loads(Path(scenes).read_text(encoding='utf-8'))['scenes']}; WORDS = load_words(words)
    FONTS, ACCENT, LIGHT, GLOW = dict(fonts), accent, light, glow


def load_words(p):
    W = json.loads(Path(p).read_text(encoding='utf-8')); W = W.get('words', W) if isinstance(W, dict) else W
    return [dict(word=w.get('word', w.get('text', w.get('w'))), start=w['start'], end=w['end']) for w in W]


def find(phrase, after=0.0, end=False, words=None):
    """film second at which a phrase is said, the first time after `after`"""
    W = words if words is not None else WORDS; n = lambda x: re.sub(r"[^\w$']", '', x.lower()); q = [n(x) for x in phrase.split()]
    for i in range(len(W)):
        if W[i]['start'] >= after - .01 and [n(w['word']) for w in W[i:i + len(q)]] == q: return W[i + len(q) - 1]['end'] if end else W[i]['start']
    raise SystemExit(f'phrase not said after {after:.1f} s: {phrase!r}')


def clock(a):
    W = load_words(a.words); rows = [[c.strip() for c in x.split('|')] for x in Path(a.plan).read_text(encoding='utf-8').splitlines() if x.strip() and not x.startswith('#')]; S = []; last = 0.0; n = 0
    for sid, ph, world, *ar in rows:
        if ph.startswith('+'):
            nxt = next((r[1] for r in rows[n + 1:] if not r[1].startswith('+')), None); lim = find(nxt, last, words=W) if nxt else 1e9
            t = max(w['end'] for w in W if w['start'] < lim - .01) + float(ph[1:])
        else: t = 0.0 if not S else find(ph, last, words=W) - .22; last = max(last, t)
        ar, how = ((ar or [''])[0].split(None, 1) + ['', ''])[:2]; card, after = world.startswith('card'), bool(S) and S[-1]['world'].startswith('card')
        if ar and (ar not in TWO + ONE or card or not S or (after and ar in TWO)): sys.exit(f'{sid}: arrival {ar!r}: one of {", ".join(TWO + ONE)}; a card and the first scene have none, after a card: open or cut')
        S.append(dict(id=sid, f0=round(t * FPS), world=world, arrive=ar, how=how, leave='', leave_how='')); n += 1
    for k, s in enumerate(S): s['f1'] = S[k + 1]['f0'] if k + 1 < len(S) else round(a.total * FPS)
    for k, s in enumerate(S[:-1]):
        if S[k + 1]['world'].startswith('card'): s['f1'] = S[k + 1]['f0'] + round(UNDER * FPS)
        if S[k + 1]['arrive'] not in ('', 'open'): s['leave'], s['leave_how'] = S[k + 1]['arrive'], S[k + 1]['how']
    for s in S: s['text'] = ' '.join(w['word'] for w in W if s['f0'] / FPS - .1 <= w['start'] < s['f1'] / FPS - .1); print(f"{s['id']:5} {s['f0'] / FPS:7.2f} -{s['f1'] / FPS:7.2f}  {s['world']:16} {s['arrive']:7} {s['text'][:80]}")
    bad = [s['id'] for s in S if s['f1'] - s['f0'] < 12 + TR * (s['arrive'] in TWO)]
    if bad: sys.exit('scenes shorter than 0.4 s (after their arrival) or out of order: ' + ', '.join(bad))
    for s in S: s['f1'] += TR * (s['leave'] in TWO)
    Path(a.out).write_text(json.dumps(dict(total=a.total, scenes=S), indent=1), encoding='utf-8')


JS = r"""
const PP=1600,rad=Math.PI/180;
const EA={io:u=>u*u*u*(u*(6*u-15)+10),snap:u=>1-Math.pow(1-u,4),lin:u=>u,in:u=>u*u*u};
function camAt(t){let a=CAM[0],b=CAM[0],u=0;for(let i=1;i<CAM.length;i++){if(t<=CAM[i][0]){a=CAM[i-1];b=CAM[i];u=EA[b[8]]((t-a[0])/Math.max(1e-6,b[0]-a[0]));break}a=b=CAM[i];}
 const c=[];for(let j=1;j<8;j++)c.push(a[j]+(b[j]-a[j])*u);
 c[3]=Math.exp(Math.log(a[4])+(Math.log(b[4])-Math.log(a[4]))*u);
 c[4]+=DR*.9*Math.sin(t*.41+SEED);c[5]+=DR*1.3*Math.sin(t*.33+SEED*2);c[6]+=DR*.35*Math.sin(t*.27+SEED*3);c[3]*=1+DR*.0045*t;return c;}
function rot(c,p){let [x,y,z]=[p[0]-c[0],p[1]-c[1],p[2]-c[2]];
 let a=c[6]*rad,q=x*Math.cos(a)-y*Math.sin(a);y=x*Math.sin(a)+y*Math.cos(a);x=q;
 a=c[5]*rad;q=x*Math.cos(a)+z*Math.sin(a);z=-x*Math.sin(a)+z*Math.cos(a);x=q;
 a=c[4]*rad;q=y*Math.cos(a)-z*Math.sin(a);z=y*Math.sin(a)+z*Math.cos(a);return [x,q,z];}
/* ONE line of light through points of the world: one shape per colour, so no seams, no steps, no second line glued to it. o.from / o.to = px of its length that show,
   o.a(l) = its light along it, o.al = its light as a whole, cols = [[width, light, colour], ...] from the glow to the core. It returns where it ends on the screen (x, y, size) */
const hexa=(h,a)=>'rgba('+parseInt(h.slice(1,3),16)+','+parseInt(h.slice(3,5),16)+','+parseInt(h.slice(5,7),16)+','+Math.max(0,Math.min(1,a)).toFixed(4)+')';
function bend(P,r){const O=[P[0]];for(let i=1;i<P.length-1;i++){const a=P[i-1],b=P[i],d=P[i+1],m=(u,v)=>{const l=Math.hypot(v[0]-u[0],v[1]-u[1],v[2]-u[2])||1,k=Math.min(r,l/2)/l;return [0,1,2].map(j=>u[j]+(v[j]-u[j])*k)},p=m(b,a),q=m(b,d);
 for(let k=0;k<=8;k++){const u=k/8;O.push([0,1,2].map(j=>(1-u)*(1-u)*p[j]+2*u*(1-u)*b[j]+u*u*q[j]));}}O.push(P[P.length-1]);return O;}
const plen=P=>P.slice(1).reduce((s,p,i)=>s+Math.hypot(p[0]-P[i][0],p[1]-P[i][1],p[2]-P[i][2]),0);
function pline(g,c,P,w,cols,o){o=o||{};const D=PP/c[3],lim=D-(o.near||60),A=o.from||0,B=o.to===undefined?1e9:o.to,Q=[];let L=0;
 for(let i=1;i<P.length;i++){const a=P[i-1],b=P[i],d=Math.hypot(b[0]-a[0],b[1]-a[1],b[2]-a[2]),u0=Math.max(0,(A-L)/d),u1=Math.min(1,(B-L)/d);if(d>0&&u1>u0){const n=Math.max(1,Math.ceil(d*(u1-u0)/28));
  for(let j=0;j<=n;j++){const u=u0+(u1-u0)*j/n,p=rot(c,[0,1,2].map(k=>a[k]+(b[k]-a[k])*u));if(p[2]>lim)continue;const k=PP/(D-p[2]),X=960+p[0]*k,Y=540+p[1]*k,z=Q[Q.length-1];if(X<-900||X>2820||Y<-900||Y>1980||(z&&Math.hypot(X-z[0],Y-z[1])<.08))continue;Q.push([X,Y,k,o.a?o.a(L+d*u):1]);}}L+=d;}
 if(Q.length<2)return null;const N=Q.map((q,i)=>{const a=Q[Math.max(0,i-1)],b=Q[Math.min(Q.length-1,i+1)],l=Math.hypot(b[0]-a[0],b[1]-a[1])||1;return [-(b[1]-a[1])/l,(b[0]-a[0])/l]}),S=Q[0],E=Q[Q.length-1],dx=E[0]-S[0],dy=E[1]-S[1],l2=dx*dx+dy*dy||1;g.globalAlpha=1;
 for(const [m,op,col] of cols){if(o.a){const G2=g.createLinearGradient(S[0],S[1],E[0],E[1]);for(const q of Q)G2.addColorStop(Math.min(1,Math.max(0,((q[0]-S[0])*dx+(q[1]-S[1])*dy)/l2)),hexa(col,q[3]*op));g.fillStyle=G2;}else g.fillStyle=hexa(col,op*(o.al===undefined?1:o.al));
  g.beginPath();Q.forEach((q,i)=>{const u=Math.min(70,w*q[2]*m/2);g[i?'lineTo':'moveTo'](q[0]+N[i][0]*u,q[1]+N[i][1]*u);});for(let i=Q.length-1;i>=0;i--){const q=Q[i],u=Math.min(70,w*q[2]*m/2);g.lineTo(q[0]-N[i][0]*u,q[1]-N[i][1]*u);}g.fill();}
 return E;}
function screen(c,p){const D=PP/c[3],v=rot(c,p),d=D-v[2];return [960+v[0]*PP/d,540+v[1]*PP/d,d,D];}
const OV=16/30,SWAP={dive:.4,pull:.4,lens:.44,burn:.5,glitch:.5};
let TZ=1,TW=1,TON=0,TD=0,TV=1,TX=0,TY=0,TG=0;
/* a change of scene has two sides on one clock: LV moves the camera of the scene that leaves, AR the camera of the one that arrives; SWAP = the moment one takes over from the other.
   TZ zoom, TW zoom of the ground, TD the colour that covers, TV seen or not, TX TY the strip of a whip, TG the slip of a glitch, TON = a fast moment (motion_blur.py films it, no CSS blur) */
function trans(t,c){TZ=TW=TV=1;TON=TD=TX=TY=TG=0;for(const f of FAST)if(t>=f[0]&&t<f[1])TON=1;
 const zoom=(z,k,P,r)=>{TZ=Math.pow(z,k);for(const [j,v] of [[0,P.x],[1,P.y]])if(v!==undefined)c[j]=v-(v-c[j])*(1-k)/Math.max(1,TZ);c[6]+=r*k;c[3]*=TZ;},
  st=u=>u<.5?8*u*u*u*u:1-8*Math.pow(1-u,4),D={l:[1,0],r:[-1,0],u:[0,1],d:[0,-1]};
 if(AD&&t<AD-1e-6){const u=t/AD,s=SWAP[AR]||0,w=Math.max(0,(u-s)/(1-s)),k=Math.pow(1-w,3.4),P=AP;TON=1;if(u<s-1e-6)TV=0;
  if(AR==='dive')zoom(P.s||.4,k,P,P.rz||0);
  else if(AR==='pull'||AR==='lens'||AR==='open'){zoom(P.s||4.2,k,P,P.rz??9);TW=Math.pow(1.9,k);}
  else if(AR==='burn')zoom(1.5,k,P,0);
  else if(AR==='pass')zoom(.94,1-EA.io(u),P,0);
  else if(AR==='whip'){const q=1-st(u),d=D[P.d||'l'];TX=1920*d[0]*q;TY=1080*d[1]*q;}
  else if(AR==='glitch')TG=t<AD*s+.1?260*(1-7*(t-AD*s)):0;
  if(AR==='lens'||P.col)TD=1-mid(w,0,.34);if(AR==='open')TD=1-mid(w,0,.12);}
 if(LO&&t>DUR-OV-1e-6){const u=pct(t,DUR-OV,DUR),s=SWAP[LV]||1,v=Math.min(1,u/s),e=Math.pow(v,2.5),P=LP;TON=1;if(SWAP[LV]&&u>=s-1e-6)TV=0;
  if(LV==='dive'||LV==='lens'){zoom(P.s||5,e,P,P.rz||0);TW=Math.pow(1.7,e);}
  else if(LV==='pull')zoom(P.s||.34,e,P,P.rz??-5);
  else if(LV==='burn'){zoom(1.7,e,P,0);TW=1+.3*e;}
  else if(LV==='pass')zoom(1.06,EA.io(u),P,0);
  else if(LV==='whip'){const q=st(u),d=D[P.d||'l'];TX=-1920*d[0]*q;TY=-1080*d[1]*q;}
  else if(LV==='glitch')TG=v>.62?200*(.3+1.84*(v-.62)):0;
  if(LV==='lens'||P.col)TD=mid(v,.5,1);}}
function setCam(t){const c=camAt(t);trans(t,c);const D=PP/c[3];get('back').style.transform=TW>1?'scale('+TW.toFixed(4)+')':'none';
 get('world').style.transform='translate3d(0,0,'+(PP-D).toFixed(2)+'px) rotateX('+c[4].toFixed(3)+'deg) rotateY('+c[5].toFixed(3)+'deg) rotateZ('+c[6].toFixed(3)+'deg) translate3d('+(-c[0]).toFixed(2)+'px,'+(-c[1]).toFixed(2)+'px,'+(-c[2]).toFixed(2)+'px)';
 const g=get('grid');if(g){const s=+g.dataset.cell;g.style.transform='translate3d('+(c[0]-5000).toFixed(2)+'px,'+(c[1]-5000).toFixed(2)+'px,'+g.dataset.z+'px)';
  const m=v=>(((-v)%s)+s)%s;g.firstChild.style.backgroundPosition=m(c[0]-5000).toFixed(2)+'px '+m(c[1]-5000).toFixed(2)+'px';g.style.opacity=pct(t,+g.dataset.on,+g.dataset.on+.9)*+g.dataset.o;}
 if(BG)for(const bg of root.querySelectorAll('[data-part=bgp]'))bg.style.transform='translate3d('+(-c[5]*7-c[0]*.02).toFixed(1)+'px,'+(c[4]*5-c[1]*.02).toFixed(1)+'px,0) scale('+(1.12+.05*Math.log(c[3])).toFixed(4)+')';
 // motion blur on fast camera moves only
 const c0=camAt(Math.max(0,t-1/30)),q=screen(c,[c0[0],c0[1],c0[2]]);let bx=Math.abs(q[0]-960),by=Math.abs(q[1]-540);const f=root.querySelector('#mb'+SID+' feGaussianBlur');
 bx=bx>14?Math.min(26,(bx-14)*.32):0;by=by>14?Math.min(26,(by-14)*.32):0;f.setAttribute('stdDeviation',bx.toFixed(1)+' '+by.toFixed(1));get('stage').style.filter=!TON&&(bx+by)>.3?'url(#mb'+SID+')':'none';
 return c;}
function drawEls(t,c){for(const n of ['under','above']){const v=get(n);if(v){const x=v.getContext('2d');x.setTransform(1,0,0,1,0,0);x.clearRect(0,0,1920,1080);}}
 for(const e of E){const el=get(e.n);if(!el)continue;
 let o=1,b=0,s=e.s,dy=0,sw=0;const ui=e.i==='none'||e.on<=0&&e.i==='blur0'?1:pct(t,e.on,e.on+e.d),k=1-Math.pow(1-ui,3);
 if(t<e.on)o=0;else if(e.i!=='none'){if(e.i==='blur'){o=Math.min(1,k*1.15);b=16*(1-k);s*=.955+.045*k;}else if(e.i==='fade')o=k;else if(e.i==='rise'){o=Math.min(1,k*1.3);dy=70*(1-k);b=7*(1-k);}
  else if(e.i==='swing'){const v=1-Math.pow(1-pct(t,e.on,e.on+Math.max(1.05,e.d)),3.4);o=pct(t,e.on,e.on+.14);dy=720*(1-v);sw=1-v;s*=.88+.12*v;}
  else if(e.i==='pop'){o=Math.min(1,ui*4);s*=ui<.55?.6+.46*(1-Math.pow(1-ui/.55,3)):1.06-.06*mid(ui,.55,1);}}
 if(e.off!==null&&t>e.off){const q=mid(t,e.off,e.off+e.od);o*=1-q;b=Math.max(b,14*q);}
 if(e.soft){const q=mid(t,e.soft,e.soft+.5);b=Math.max(b,7*q);o*=1-.45*q;}
 o*=e.o;if(o<=.002){el.style.visibility='hidden';el.style.opacity=0;continue;}
 const p=[e.p[0],e.p[1]+dy,e.p[2]];const q=screen(c,p);if(q[2]<60){el.style.visibility='hidden';el.style.opacity=0;continue;}
 if(e.f)b=Math.max(b,Math.min(9,Math.max(0,Math.abs(q[2]-q[3])/q[3]-.16)*e.f));
 el.style.visibility='visible';el.style.opacity=o.toFixed(3);el.style.filter=b>.35?'blur('+(Math.round(b*2)/2)+'px)':'none';
 el.style.transform='translate3d('+(p[0]-e.w/2).toFixed(2)+'px,'+(p[1]-e.h/2).toFixed(2)+'px,'+p[2]+'px) '+(e.bb?'rotateZ('+(-c[6]).toFixed(3)+'deg) rotateY('+(-c[5]).toFixed(3)+'deg) rotateX('+(-c[4]).toFixed(3)+'deg) ':'')+'rotateX('+(e.r[0]+24*sw).toFixed(3)+'deg) rotateY('+(e.r[1]+28*sw).toFixed(3)+'deg) rotateZ('+e.r[2]+'deg) scale('+s.toFixed(4)+')';}
 for(const g of G){const el=get(g.n);if(!el)continue;const u=pct(g.k==='count'||g.k==='type'?Math.round(t*30)/30:t,g.on,g.on+g.d);      /* numbers and typed letters change on whole frames: between two of them, motion blur would mix two values */

  if(g.k==='wipe'){const v=1-Math.pow(1-u,2.4);el.style.clipPath='inset(-40px calc('+(100-100*v).toFixed(2)+'% - '+(40*v).toFixed(1)+'px) -40px -40px)';el.style.opacity=u>0?1:0;}
  else if(g.k==='draw'){el.style.strokeDashoffset=(1-EA.io(u)).toFixed(4);el.style.opacity=u>0?1:0;}
  else if(g.k==='grow'){el.style.transform=g.t+' scaleX('+(1-Math.pow(1-u,3)).toFixed(4)+')';el.style.opacity=u>0?1:0;}
  else if(g.k==='fade')el.style.opacity=(1-Math.pow(1-u,2)).toFixed(3);
  else if(g.k==='type'){const sent=g.co&&t>=g.co,n=sent?0:Math.floor(u*g.c+1e-6);Array.from(el.querySelectorAll('.k')).forEach((x,i)=>{x.style.display=i<n?'inline-block':'none';});const cu=el.querySelector('.cur');if(cu)cu.style.opacity=t>=g.on-.35&&(u>0&&u<1||Math.floor(t*2.4)%2===0)&&!sent?1:0;}
  else if(g.k==='chars'){Array.from(el.querySelectorAll('.k')).forEach((x,i)=>{const v=1-Math.pow(1-pct(t,g.on+i*g.st,g.on+i*g.st+.42),3);x.style.opacity=v.toFixed(3);x.style.filter=v<.98?'blur('+(14*(1-v)).toFixed(1)+'px)':'none';});}
  else if(g.k==='guide'){if(t<g.on)continue;const x=el.getContext('2d'),al=g.off===null?1:1-mid(t,g.off,g.off+g.od),W=[[5,.05,g.c],[3,.1,g.c],[1.8,.24,g.c],[1,1,g.c]],B=g.B&&bend(g.B,9),P=bend(g.P,g.r),lb=B?plen(B):0,q=(lb+plen(P))*(.72*u*u*(3-2*u)+.28*u);if(al<=.003)continue;
   let e=B?pline(x,c,B,g.w,W,{to:Math.min(q,lb),al}):null;if(q>lb)e=pline(x,c,P,g.w,W,{to:q-lb,al})||e;
   const h=al*(1-mid(u,.8,1));if(e&&h>.01){const r=4.7*g.w*Math.min(3,e[2]),z=x.createRadialGradient(e[0],e[1],0,e[0],e[1],r);z.addColorStop(0,hexa(g.c,.8*h));z.addColorStop(.25,hexa(g.c,.4*h));z.addColorStop(1,hexa(g.c,0));x.fillStyle=z;x.fillRect(e[0]-r,e[1]-r,2*r,2*r);}}      /* the light at its tip is out before it arrives: nothing shoots past the target */
  else if(g.k==='count'){const v=g.a+(g.b-g.a)*(1-Math.pow(1-u,3));el.textContent=(g.pre||'')+(g.dec?v.toFixed(g.dec):Math.round(v).toLocaleString('en-US'))+(g.suf||'');}
  else if(g.k==='dim')el.style.opacity=(1-(1-g.to)*mid(t,g.on,g.on+g.d)).toFixed(3);
  else if(g.k==='gone')el.style.opacity=(1-mid(t,g.on,g.on+g.d)).toFixed(3);
  else if(g.k==='cover')el.style.opacity=(mid(t,g.on,g.a)*(1-mid(t,g.b,g.on+g.d))).toFixed(3);
  else if(g.k==='lift')el.style.transform='scale('+(1+(g.to-1)*EA.io(u)).toFixed(4)+')';}}
function edges(t){let k=1;if(FI>0)k*=mid(t,0,FI);if(FO>0)k*=1-mid(t,DUR-FO,DUR-1/30);const st=get('stage');
 const q=SK===null?0:mid(t,SK,SK+1.7);st.style.opacity=(k*(1-.9*q)).toFixed(3);      // SK: the picture sinks away under a card
 const b=15*(1-k)+7*q;if(b>.1){const f=st.style.filter;st.style.filter=(f&&f!=='none'?f+' ':'')+'blur('+b.toFixed(1)+'px)';}
 const sh=get('shell'),dk=get('dusk'),u=AD?Math.min(1,t/AD):1;let cp='none';dk.style.background=(u<1?AP.col:LP.col)||'#000';dk.style.opacity=TD.toFixed(3);
 if(AR==='pass'){const P=get('passer'),W=+P.dataset.w,x=1920+W/2-(1920+W)*lim(.5+.62*(u-.5)+1.52*Math.pow(u-.5,3));P.style.visibility=u<1?'visible':'hidden';P.style.transform='translate3d('+(x-W/2).toFixed(1)+'px,0,0)';if(u<1)cp='inset(0 0 0 '+Math.max(0,Math.min(1920,x)).toFixed(1)+'px)';}
 if(AR==='burn'){const h=Math.pow(1-Math.abs(2*u-1),1.7);get('burn').style.visibility=u>0&&u<1?'visible':'hidden';for(let i=0;i<4;i++){const e=get('burn'+i),z=.35+h*(1.05+.22*i);e.style.transform='translate3d('+((.5-u)*(1500-520*i)).toFixed(1)+'px,'+((u-.5)*(260-210*i)).toFixed(1)+'px,0) rotate('+(u*50*(i%2?1:-1)).toFixed(1)+'deg) scale('+z.toFixed(3)+','+(z*(.8+.15*i)).toFixed(3)+')';e.style.opacity=Math.min(1,h*2.1).toFixed(3);}get('burnk').style.opacity=mid(h,.55,.95).toFixed(3);}
 if(TG){const F=root.querySelector('#gl'+SID);F.querySelector('feTurbulence').setAttribute('seed',3+Math.round(t*30)*7);F.querySelector('feDisplacementMap').setAttribute('scale',TG.toFixed(0));st.style.filter='url(#gl'+SID+') saturate(1.5)';}
 sh.style.opacity=TV;sh.style.transform=TX||TY?'translate3d('+TX.toFixed(2)+'px,'+TY.toFixed(2)+'px,0)':'none';sh.style.clipPath=cp;}
"""


def tw(font, size, text):
    """width in px of a line of type (font = a key of setup's fonts)"""
    return ImageFont.truetype(str(AS / FONTS[font]), 200).getlength(text) * size / 200


def asset(name):
    """copy a sourced file (from the folders of setup's src, or one level below) into the project once; returns its asset name"""
    if not (AS / name).exists():
        hit = next((q for d in SRC for q in (d / name, *d.glob(f'*/{name}')) if q.exists()), None)
        if not hit: raise FileNotFoundError(name)
        shutil.copy2(hit, AS / name)
    return name


def _ink(p):
    """svg -> large transparent png cropped to its ink (assets/<name>_ink.png, baked once with the local Chrome)"""
    out = p.with_name(p.stem + '_ink.png')
    if not out.exists():
        import re as _re
        from playwright.sync_api import sync_playwright
        svg = p.read_text(encoding='utf-8'); svg = svg[svg.index('<svg'):]; m = _re.search(r'viewBox="([\d.\-\s,]+)"', svg); v = [float(q) for q in m.group(1).replace(',', ' ').split()] if m else [0, 0, 512, 512]
        w = 1600; h = max(60, round(w * v[3] / v[2])); w, h = (w, h) if h < 1800 else (round(1600 * v[2] / v[3]), 1600)
        with sync_playwright() as pw:
            b = pw.chromium.launch(**one_browser.how(channel='chrome')); pg = b.new_page(viewport=dict(width=w, height=h))
            pg.set_content(f'<style>*{{margin:0}}body{{background:transparent}}svg{{width:{w}px!important;height:{h}px!important;display:block}}</style>{svg}'); pg.screenshot(path=str(out), omit_background=True); b.close()
        im = Image.open(out).convert('RGBA'); im.crop(im.getchannel('A').getbbox()).save(out)
    return out.name


class Scene:
    def __init__(self, sid, ref, fade_in=None, fade_out=None, drift=1.0, why=''):
        x = SC[sid]; self.sid, self.a, self.b, self.t0 = sid, x['f0'], x['f1'], x['f0'] / 30; self.over = str(x.get('world', '')).startswith('card')
        nxt = next((y for y in SC.values() if str(y.get('world', '')).startswith('card') and x['f0'] < y['f0'] < x['f1']), None); self.sink = None if nxt is None else round(max(0, nxt['f0'] / 30 - self.t0 - .5), 3)
        self.d = (self.b - self.a) / 30; self.said = x['text']; self.ref = ref; self.why = why or 'the scene the words describe'
        self.back = '' if self.over else '<div style="position:absolute;inset:0;background:#000"></div>'; self.front = ''; self.els = []; self.E = []; self.G = []
        self.ar, self.lv = x.get('arrive') or 'fade', x.get('leave') or ''; self.ad = TR / 30 if self.ar in TWO else .6 if self.ar == 'open' else 0; self.stay = self.d - TR / 30 * (self.lv in TWO)      # stay = when the scene starts to leave
        self.comes, self.goes, self.how, self.leave_how = {}, {}, x.get('how') or '', x.get('leave_how') or ''
        self.fast = []; self.pages = {}; fade_in = (.26 if self.ar == 'fade' else 0) if fade_in is None else fade_in; fade_out = (0 if self.lv else .26) if fade_out is None else fade_out
        self.K = []; self.lights = set(); self.fi, self.fo, self.dr = fade_in, fade_out, drift; self.wins = []; self.cues = []; self.texts = []; self.js = ''; self.css = ''; self.n = 0; self.look = 'black'

    # ---- time
    def w(self, phrase, after=0.0, end=False, d=0.0):
        """scene seconds at which `phrase` is said (end=True: when it has been said), + d"""
        return round(find(phrase, self.t0 + after - .3, end) - self.t0 + d, 3)

    def cam(self, t, x=None, y=None, z=None, s=None, rx=None, ry=None, rz=None, ease='io'):
        """camera key; anything left out keeps the previous key's value"""
        p = self.K[-1][1:8] if self.K else [0, 0, 0, 1, 0, 0, 0]; v = [x, y, z, s, rx, ry, rz]
        self.K.append([round(t, 3)] + [p[i] if v[i] is None else v[i] for i in range(7)] + [ease])

    def through(self, t, x, y, s=9.0, to=None, s1=2.4, d=.28, d2=.5, col='#000'):
        """a change of place inside a scene: the camera dives into the point x, y (a lens, a hole, a flat colour), `col` fills the frame at t, and the camera comes out of it in the
        next place, from s1 times closer. `to` = that place, as in cam(): dict(x=, y=, s=, rx=...). Old things: off=t, out=.01; new things: on=t, enter='cut'; new ground: ground(..., on=t)"""
        n = {**dict(x=0, y=0, z=0, s=1.0, rx=0, ry=0, rz=0), **(to or {})}
        if not self.K: self.cam(0)
        if self.K[-1][0] > t - d + .001: raise SystemExit(f'{self.sid}: the dive at {t:.2f} s starts while the camera still moves to its key at {self.K[-1][0]:.2f} s: end that move by {t - d:.2f} s')
        self.cam(t - d, ease='lin'); self.cam(t, x=x, y=y, s=s, ease='in'); self.cam(t + .002, **{**n, 's': n['s'] * s1, 'rz': n['rz'] + 5}, ease='lin'); self.cam(t + d2, **n, ease='snap')
        i = self._id('k'); self.front += f'<div data-part="{i}" style="position:absolute;inset:-4px;background:{col};opacity:0"></div>'
        self.anim('cover', i, t - d * .45, d * .45 + d2 * .36, a=round(t - .02, 3), b=round(t + .02, 3)); self.fast.append([round(t - d, 3), round(t + d2, 3)])

    def sfx(self, name, t, vol=.4, dur=None):
        """a real recorded sound at scene time t: whoosh (fast camera move), swish (small thing slides), pop (thing appears), hit / boom
        (big reveal), riser, glitch, key (typing), enter, click. Few and soft: one per real event, none on every logo."""
        self.cues.append([name, round(self.t0 + t, 3), dur, vol])

    # ---- worlds
    def ground(self, css='#000', look='', image=None, dim=1.0, on=0.0):
        """the world: any CSS background (flat colour, gradient) or a picture that drifts slowly behind the things; on = the ground of the next place, at the t of through()"""
        self.look = look or ('picture ground' if image else 'ground ' + css[:40]); i = self._id('w'); old = self.back if on else ''
        if on: self.anim('fade', i, on, .001)
        h = f'<div style="position:absolute;inset:0;background:{css}"></div>'
        if image: h += (f'<div data-part="bgp" style="position:absolute;inset:0;transform-origin:50% 50%"><img src="assets/{asset(image)}" style="position:absolute;left:-96px;top:-54px;'
                                f'width:2112px;height:1188px;object-fit:cover;filter:brightness({dim})"></div>')
        self.back = old + (f'<div data-part="{i}" style="position:absolute;inset:0;opacity:0">{h}</div>' if on else h)

    def grid(self, cell=100, color='rgba(176,190,214,.30)', op=1.0, z=0, reach=1500, on=0.0):
        """a faint grid on the map plane, fading out around the looked-at point"""
        self.look += ', grid'
        self.els.append(f'<div data-part="grid" data-cell="{cell}" data-z="{z}" data-o="{op}" data-on="{on}" style="position:absolute;left:0;top:0;width:10000px;height:10000px;'
                        f'-webkit-mask-image:radial-gradient(circle {reach}px at 50% 50%,#000 0%,rgba(0,0,0,.72) 38%,transparent 100%)"><div style="position:absolute;inset:0;'
                        f'background-image:linear-gradient({color} 2px,transparent 2px),linear-gradient(90deg,{color} 2px,transparent 2px);background-size:{cell}px {cell}px"></div></div>')

    # ---- elements
    def el(self, inner, x=0, y=0, z=0, w=100, h=100, on=0.0, off=None, enter='blur', dur=.55, out=.4, rx=0, ry=0, rz=0, s=1.0, o=1.0, bb=False, dof=22, name=None, style=''):
        """anything (your own HTML, w x h px, centred on x, y, z). Returns its name."""
        self.n += 1; name = name or f'e{self.n}'
        self.els.append(f'<div data-part="{name}" style="position:absolute;left:0;top:0;width:{w}px;height:{h}px;transform-origin:50% 50%;visibility:hidden;opacity:0;{style}">{inner}</div>')
        self.E.append(dict(n=name, p=[x, y, z], r=[rx, ry, rz], w=w, h=h, on=round(on, 3), off=None if off is None else round(off, 3), i=enter, d=dur, od=out, s=s, o=o, bb=bb, f=dof))
        return name

    def anim(self, kind, name, on, d, **k):
        """an inner animation of a data-part: wipe, draw (svg path with pathLength=1), grow, fade, type, chars, count, gone, dim (to=.3)"""
        self.G.append(dict(n=name, k=kind, on=round(on, 3), d=d, **k))

    def _id(self, p): self.n += 1; return f'{p}{self.n}'

    def _say(self, text, kind, a, b=None):
        """a declared text: readable once the scene has arrived and until it starts to leave (the checks read it there)"""
        self.texts.append(dict(text=text, kind=kind, start=round(self.t0 + max(a, self.ad), 2), end=round(self.t0 + min(self.stay, self.d if b is None else b) - .02, 2)))

    def text(self, txt, x=0, y=0, z=0, size=60, font='UI', color=None, glow=True, chars=False, cps=None, cur=False, italic=False, track=0, declare='label', on=0.0, off=None, **kw):
        """one line of type. chars=True: letter by letter out of blur (titles); cps=N: typed; declare='title' for big ones"""
        color = color or LIGHT; W = tw(font, size, txt) * (1 + track) + 8; H = size * 1.3; i = self._id('t')
        sp = ''.join(f'<span class="k" style="display:inline-block;white-space:pre">{_h.escape(c)}</span>' for c in txt) if (chars or cps) else _h.escape(txt)
        if cur: sp += f'<span class="cur" style="display:inline-block;width:{size * .5:.0f}px;height:{size * .1:.0f}px;background:{color};margin-left:{size * .08:.0f}px"></span>'
        sh = f'text-shadow:0 0 {size * .09:.0f}px rgba(200,218,255,.55),0 0 {size * .34:.0f}px rgba(130,165,255,.32);' if glow and color != ACCENT else (f'text-shadow:0 0 {size * .12:.0f}px rgba(255,20,30,.75),0 0 {size * .5:.0f}px rgba(200,0,10,.55);' if glow else '')
        inner = f'<div data-part="{i}" style="position:absolute;left:-200px;right:-200px;text-align:{"left;padding-left:200px" if cps else "center"};top:0;font-family:{font};font-size:{size}px;line-height:{H:.0f}px;color:{color};white-space:pre;letter-spacing:{track}em;{"font-style:italic;" if italic else ""}{sh}">{sp}</div>'
        if chars: self.anim('chars', i, on, .5, st=min(.045, .7 / max(1, len(txt)))); kw['enter'] = 'cut'
        elif cps: self.anim('type', i, on, len(txt) / cps, c=len(txt)); kw['enter'] = 'cut'
        self._say(txt, declare, on + .3, off)
        return self.el(inner, x, y, z, round(W), round(H), on=on, off=off, **kw)

    def logo(self, src, x=0, y=0, z=0, h=150, on=0.0, label='', side='left', white=True, bb=True, lab_size=40, maxw=560, **kw):
        """a real logo, white and glowing; label = its name on a kinked underline (side left / right)"""
        src = asset(src); p = AS / src
        if p.suffix == '.svg':
            src = _ink(p); q = Image.open(AS / src); ar = q.width / q.height
        else: q = Image.open(p); ar = q.width / q.height
        w = h * ar
        if w > maxw: w, h = maxw, maxw / ar
        f = GLOW          # white=True: give the <name>_white file (a filter would fill the holes of a mark)
        inner = f'<img src="assets/{src}" style="position:absolute;inset:0;width:100%;height:100%;filter:{f}">'
        if label:
            i = self._id('l'); W = tw('UI', lab_size, label) + 26; L = side == 'left'
            inner += (f'<div data-part="{i}" style="position:absolute;{"right" if L else "left"}:{w * .9:.0f}px;{"top" if L else "bottom"}:{h + 12:.0f}px;width:{W:.0f}px;opacity:0;font-family:UI;font-style:italic;font-size:{lab_size}px;'
                      f'line-height:1.25;color:{LIGHT};border-bottom:3px solid rgba(240,244,250,.9);text-align:{"left" if L else "right"};white-space:nowrap;text-shadow:0 0 10px rgba(170,200,255,.6)">{_h.escape(label)}'
                      f'<div style="position:absolute;{"right:-26px" if L else "left:-26px"};bottom:{"10" if L else "-14"}px;width:34px;height:3px;background:rgba(240,244,250,.9);transform:rotate(-40deg)"></div></div>')
            self.anim('fade', i, on + .25, .3); self._say(label, 'label', on + .6)
        return self.el(inner, x, y, z, round(w), round(h), on=on, bb=bb, **kw)

    def page(self, img, crop, w, x=0, y=0, z=3, bars=(), boxes=(), pills=(), light=True, fade='bottom', dim=1.0, radius=0, rim=True, **kw):
        """a REAL page capture as a sheet in space. crop = (x0, y0, x1, y1) image px. bars = [(box, t)] accent marker
        that wipes over a line when it is said (words stay readable); boxes = [(box, t, label?)] thin box drawn round it
        with an optional read-out; pills = [(box, t, seconds, corner radius)] a button or a rounded tag that lights up itself,
        in its own shape (rule R26). Boxes and radius in image px, from the capture's own words."""
        img = asset(img); W0, H0 = Image.open(AS / img).size; k = w / (crop[2] - crop[0]); h = (crop[3] - crop[1]) * k
        inner = f'<img src="assets/{img}" style="position:absolute;left:{-crop[0] * k:.2f}px;top:{-crop[1] * k:.2f}px;width:{W0 * k:.2f}px;height:{H0 * k:.2f}px;filter:brightness({dim})">'
        for n, it in enumerate(bars):
            if melts(ACCENT, Image.open(AS / img).convert('RGB').crop([round(v) for v in it[0]]).resize((1, 1), Image.BOX).getpixel((0, 0))): print(f'WARN {self.sid}: the marker {ACCENT} melts into the ground it lies on: another marker colour')
            (x0, y0, x1, y1), t = it[0], it[1]; i = self._id('b'); d = max(.28, min(.9, (x1 - x0) * k / 1500))
            inner += (f'<div data-part="{i}" style="position:absolute;left:{(x0 - crop[0]) * k - 7:.1f}px;top:{(y0 - crop[1]) * k - 4:.1f}px;width:{(x1 - x0) * k + 14:.1f}px;height:{(y1 - y0) * k + 8:.1f}px;'
                      f'background:{ACCENT};mix-blend-mode:{"multiply" if light else "lighten"};opacity:0"></div>'); self.anim('wipe', i, t, it[2] if len(it) > 2 else d)
        for (x0, y0, x1, y1), t, d, r in pills:                        # its own letters, white on the accent, with its own corners
            i = self._id('b'); b = [round(v) for v in (x0, y0, x1, y1)]
            inner += (f'<div data-part="{i}" style="position:absolute;left:{(b[0] - crop[0]) * k:.2f}px;top:{(b[1] - crop[1]) * k:.2f}px;width:{(b[2] - b[0]) * k:.2f}px;height:{(b[3] - b[1]) * k:.2f}px;border-radius:{r * k:.1f}px;overflow:hidden;opacity:0;'
                      f'box-shadow:0 0 18px 3px {ACCENT}b3,0 0 46px 8px {ACCENT}59"><img src="assets/{lit(img, b, ACCENT)}" style="position:absolute;inset:0;width:100%;height:100%"></div>'); self.anim('fade', i, t, d)
        svg = ''
        for it in boxes:
            (x0, y0, x1, y1), t = it[0], it[1]; i, j = self._id('x'), self._id('c'); g = 12
            X0, Y0, X1, Y1 = (x0 - crop[0]) * k - g, (y0 - crop[1]) * k - g, (x1 - crop[0]) * k + g, (y1 - crop[1]) * k + g
            svg += f'<path data-part="{i}" d="M{X0:.1f} {Y0:.1f}H{X1:.1f}V{Y1:.1f}H{X0:.1f}Z" pathLength="1" fill="none" stroke="{ACCENT}" stroke-width="5" stroke-dasharray="1" stroke-dashoffset="1" style="opacity:0;filter:drop-shadow(0 0 5px rgba(255,30,40,.55))"/>'
            self.anim('draw', i, t, .7)
            lab = it[2] if len(it) > 2 else ''
            if lab: inner += f'<div data-part="{j}" style="position:absolute;left:{X0:.0f}px;top:{Y0 - 38:.0f}px;font-family:UI;font-size:24px;line-height:30px;padding:0 9px;background:rgba(6,7,9,.86);color:#fff;letter-spacing:.06em;white-space:pre;opacity:0">{lab}</div>'; self.anim('fade', j, t + .35, .2)
        inner = f'<div style="position:absolute;inset:0;overflow:hidden;isolation:isolate;border-radius:{radius}px;background:{"#fff" if light else "#0d1117"};{"-webkit-mask-image:linear-gradient(180deg,#000 72%,transparent 100%);" if fade == "bottom" else "-webkit-mask-image:linear-gradient(180deg,transparent 0%,#000 14%,#000 80%,transparent 100%);" if fade == "both" else ""}{"box-shadow:inset 0 0 0 1px rgba(255,255,255,.16);" if rim and not light else ""}">{inner}</div>'
        if svg: inner += f'<svg width="{w}" height="{h:.0f}" style="position:absolute;left:0;top:0;overflow:visible">{svg}</svg>'
        name = self.el(inner, x, y, z, w, round(h), **kw); self.pages[name] = dict(img=img, crop=crop, k=k, at=(x, y, z, w, round(h)), turn={q: kw[q] for q in ('rx', 'ry', 'rz', 's', 'bb') if q in kw}); return name

    def lift(self, page, lines, up=None, k=1.28, col=None, text=''):
        """a sentence of a captured page is lit and comes out of it: ONE block of colour over the page's own words (its own letters, in white), drawn line by line as it is said; at `up`
        the block comes toward us and the page behind it goes soft. page = what page() returned; lines = [(box, t, seconds?), ...], one box per line of the capture, image px; text = its words, for the checks"""
        g = self.pages[page]; q = g['k']; cx, cy = g['crop'][:2]; R = [it[0] for it in lines]; col = col or ACCENT; W0, H0 = Image.open(AS / g['img']).size; B = []
        for n, (x0, y0, x1, y1) in enumerate(R):          # neighbours meet half way: one block, no stripes of page between the lines
            m = [(R[a][3] + R[b][1]) / 2 if 0 <= a and b < len(R) and R[b][1] - R[a][3] < y1 - y0 else None for a, b in ((n - 1, n), (n, n + 1))]; p = (y1 - y0) * .16
            B.append([max(0, round(x0 - 7 / q)), max(0, round(y0 - p if m[0] is None else m[0])), min(W0, round(x1 + 7 / q)), min(H0, round(y1 + p if m[1] is None else m[1]))])
        X, Y, X1, Y1 = min(b[0] for b in B), min(b[1] for b in B), max(b[2] for b in B), max(b[3] for b in B); src = lit(g['img'], (X, Y, X1, Y1), col); h = ''
        for b, it in zip(B, lines):
            j = self._id('u'); self.anim('wipe', j, it[1], it[2] if len(it) > 2 else max(.28, min(.9, (b[2] - b[0]) * q / 1500)))
            h += (f'<div data-part="{j}" style="position:absolute;left:{(b[0] - cx) * q:.2f}px;top:{(b[1] - cy) * q:.2f}px;width:{(b[2] - b[0]) * q:.2f}px;height:{(b[3] - b[1]) * q + 2:.2f}px;overflow:hidden;opacity:0">'
                  f'<img src="assets/{src}" style="position:absolute;left:{(X - b[0]) * q:.2f}px;top:{(Y - b[1]) * q:.2f}px;width:{(X1 - X) * q:.2f}px;height:{(Y1 - Y) * q:.2f}px"></div>')
        i = self._id('l'); x, y, z, w, hh = g['at']; t0 = min(it[1] for it in lines)
        if up is not None: self.anim('lift', i, up, .55, to=k); next(e for e in self.E if e['n'] == page)['soft'] = round(up, 3)
        if text: self._say(text, 'label', max(it[1] for it in lines) + .9)
        return self.el(f'<div data-part="{i}" style="position:absolute;inset:0;transform-origin:{((X + X1) / 2 - cx) * q:.1f}px {((Y + Y1) / 2 - cy) * q:.1f}px">{h}</div>', x, y, z + 1, w, hh, on=max(.001, t0 - .02), enter='cut', dof=0, **g['turn'])

    def window(self, inner, w, h, x=0, y=0, z=0, title='', bar=42, thick=26, on=0.0, enter='swing', **kw):
        """a dark app window with real thickness; inner = HTML filling w x h (video(), page crop, code)"""
        btn = ''.join(f'<span style="display:inline-block;width:42px;text-align:center">{c}</span>' for c in ('&#8211;', '&#9633;', '&#10005;')); H = h + bar
        layers = ''.join(f'<div style="position:absolute;inset:0;background:#0b0c0f;border:1px solid rgba(150,165,190,{.10 if q else .3});transform:translateZ({-q * 6}px)"></div>' for q in range(int(thick / 6), 0, -1))
        body = (f'<div style="position:absolute;left:30px;top:60px;width:100%;height:100%;background:rgba(0,0,0,.75);filter:blur(46px);transform:translateZ(-150px)"></div>{layers}'
                f'<div style="position:absolute;inset:0;background:#0d0f12;overflow:hidden;box-shadow:inset 0 0 0 1px rgba(255,255,255,.2)"><div style="position:absolute;left:0;top:0;right:0;height:{bar}px;background:#1a1c21;color:#cfd3da;font-family:UI;font-size:21px;'
                f'line-height:{bar}px;padding-left:16px;white-space:nowrap">{_h.escape(title)}<span style="position:absolute;right:6px;top:0">{btn}</span></div><div style="position:absolute;left:0;top:{bar}px;width:{w}px;height:{h}px;overflow:hidden">{inner}</div></div>')
        return self.el(body, x, y, z, w, H, on=on, style='transform-style:preserve-3d;', dof=kw.pop('dof', 0), enter=enter, **kw)

    def video(self, clip, media_in, start=0.0, dur=None, style='', box=None):
        """HTML of a real clip (assets/<clip>.mp4, made by cutclip) shown from scene time `start`; put it in window() or el()"""
        dur = round((self.d if dur is None else dur) - (start if dur is None else 0), 4); part = self._id('v')
        self.wins.append(dict(src=f'assets/{clip}.mp4', at=start, **{'in': media_in, 'out': round(media_in + dur, 3)}))
        return vid(clip, part, start, dur, media_in, 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover;' + style, 1, self.sid + part)

    def line(self, x0, y0, x1, y1, on, d=.6, color=None, wd=4, z=2, glow=True, **kw):
        """a straight line on the map that shoots from (x0, y0) to (x1, y1): a strip of its own, for a rule or an axis. A line that leads from one thing to the next, or goes on
        from a box, is guide(): strips laid end to end show their joints"""
        color = color or ACCENT; L = math.hypot(x1 - x0, y1 - y0); a = math.degrees(math.atan2(y1 - y0, x1 - x0)); i = self._id('n')
        g = f'box-shadow:0 0 8px {color},0 0 26px {color}88;' if glow else ''
        self.anim('grow', i, on, d, t='')
        return self.el(f'<div data-part="{i}" style="position:absolute;inset:0;background:{color};transform-origin:0 50%;opacity:0;{g}"></div>', (x0 + x1) / 2, (y0 + y1) / 2, z, round(L, 1), wd, rz=round(a, 3), enter='none', dof=kw.pop('dof', 10), **kw)

    def spot(self, page, box, gap=12):
        """where a box of a page() lies in the world (image px -> centre x, y, width, height, with a margin): for guide(box=), box() and cam(). For a page that is not turned"""
        g = self.pages[page]; k = g['k']; x, y, _, w, h = g['at']; a, b = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        return round(x - w / 2 + (a - g['crop'][0]) * k, 1), round(y - h / 2 + (b - g['crop'][1]) * k, 1), round((box[2] - box[0]) * k + 2 * gap, 1), round((box[3] - box[1]) * k + 2 * gap, 1)

    def guide(self, pts, on, d=.9, box=None, color=None, wd=5.5, z=5, bend=30, over=None, off=None, out=.5):
        """the light that leads the eye from one thing to the next (rule R32): ONE ribbon of the same width and glow from end to end, that runs through pts = [(x, y) or (x, y, z), ...], corners rounded
        by `bend`, and ends exactly on the last point. box = (x, y, w, h) (from spot()): the pen first goes round that box, closes it, and runs on in the same stroke; pts are then the points after it.
        Lay the points beside the words, never over them. over = drawn in front of the things (default with a box) or behind them. Returns the second it arrives: light the target up then"""
        P = [[round(float(v), 1) for v in (*p, z)[:3]] for p in pts]; B = None
        if box:
            x, y, w, h = box; X0, Y0, X1, Y1 = x - w / 2, y - h / 2, x + w / 2, y + h / 2; a, b = min(max(P[0][0], X0), X1), min(max(P[0][1], Y0), Y1)          # it closes where the line leaves
            if X0 < a < X1 and Y0 < b < Y1: raise SystemExit(f'{self.sid}: the line of guide() starts inside its box')
            C = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]; e = 0 if b == Y0 else 1 if a == X1 else 2 if b == Y1 else 3; Q = [(a, b)] + [C[(e + 1 + q) % 4] for q in range(4)] + [(a, b)]
            B = [[round(u, 1), round(v, 1), z] for n, (u, v) in enumerate(Q) if not n or math.dist((u, v), Q[n - 1]) > .1]; P = [B[0]] + P
        if len(P) < 2: raise SystemExit(f'{self.sid}: guide() needs two points, or a box and one point')
        n = 'above' if (over if over is not None else box) else 'under'; self.lights.add(n)
        self.anim('guide', n, on, d, P=P, B=B, c=color or ACCENT, w=wd, r=bend, off=None if off is None else round(off, 3), od=out); return round(on + d, 3)

    def path(self, dpath, x, y, w, h, on, d=1.0, color=None, wd=4, z=2, dash=False, arrow=False, **kw):
        """a drawn curve: svg path in a w x h box centred on x, y. dash=True: dashed (revealed by a mask); arrow=True: a head on its end tangent"""
        color = color or ACCENT; i, m = self._id('p'), self._id('m')
        gl = f'filter:drop-shadow(0 0 5px {color}aa)'
        if dash:
            body = f'<mask id="{self.sid}{m}" maskUnits="userSpaceOnUse" x="-60" y="-60" width="{w + 120}" height="{h + 120}"><path data-part="{i}" d="{dpath}" pathLength="1" fill="none" stroke="#fff" stroke-width="{wd * 5}" stroke-dasharray="1" stroke-dashoffset="1"/></mask><path d="{dpath}" fill="none" stroke="{color}" stroke-width="{wd}" stroke-dasharray="{wd * 3.2} {wd * 2.4}" mask="url(#{self.sid}{m})"/>'
        else: body = f'<path data-part="{i}" d="{dpath}" pathLength="1" fill="none" stroke="{color}" stroke-width="{wd}" stroke-linecap="round" stroke-dasharray="1" stroke-dashoffset="1"/>'
        self.anim('draw', i, on, d)
        if arrow:
            j = self._id('a'); ex, ey, ang = arrow if isinstance(arrow, (tuple, list)) else (w, h / 2, 0)
            body += f'<g data-part="{j}" style="opacity:0"><path d="M{-wd * 5} {-wd * 2.6}L0 0L{-wd * 5} {wd * 2.6}" transform="translate({ex} {ey}) rotate({ang})" fill="none" stroke="{color}" stroke-width="{wd * 1.1}" stroke-linecap="round" stroke-linejoin="round"/></g>'; self.anim('fade', j, on + d * .9, .12)
        return self.el(f'<svg width="{w}" height="{h}" style="position:absolute;left:0;top:0;overflow:visible;{gl}">{body}</svg>', x, y, z, w, h, enter='none', dof=kw.pop('dof', 10), **kw)

    def pin(self, name, x, y, w, h, rz=0.0, on=0.0, inset=18, z=20, color=None):
        """a pin near the top edge of a card (centre x, y, size w x h, tilt rz): its place follows the card's tilt and is kept under `name` for thread()"""
        a = math.radians(rz); r = h / 2 - inset; self.pins = getattr(self, 'pins', {}); self.pins[name] = (x + r * math.sin(a), y - r * math.cos(a)); c = color or ACCENT
        return self.el(f'<div style="position:absolute;inset:0;border-radius:50%;background:radial-gradient(circle at 36% 30%,rgba(255,255,255,.75) 0%,{c} 40%,{c} 62%,rgba(0,0,0,.45) 130%);box-shadow:6px 12px 10px rgba(0,0,0,.5)"></div>', *self.pins[name], z, 34, 34, on=on, enter='fade', dur=.12, dof=0)

    def thread(self, p, q, on, d=.42, color=None, wd=8, z=17):
        """a thread from pin p to pin q: it starts and ends at the pins' own centres, under their heads, with a turn round each"""
        (x0, y0), (x1, y1) = self.pins[p], self.pins[q]; c = color or ACCENT; L = math.hypot(x1 - x0, y1 - y0); w, h = abs(x1 - x0) + 120, abs(y1 - y0) + 160; X, Y = min(x0, x1) - 60, min(y0, y1) - 60; i = self._id('l'); turn = ''
        for (x, y), t in (((x0, y0), on), ((x1, y1), on + d - .06)):
            j = self._id('l'); turn += f'<circle data-part="{j}" cx="{x - X:.1f}" cy="{y - Y:.1f}" r="19.5" fill="none" stroke="{c}" stroke-width="{wd - 1}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>'; self.anim('draw', j, t, .14)
        self.anim('draw', i, on, d); body = f'<path data-part="{i}" data-role="connector" d="M{x0 - X:.1f} {y0 - Y:.1f}Q{(x0 + x1) / 2 - X:.1f} {(y0 + y1) / 2 - Y + L * .035:.1f} {x1 - X:.1f} {y1 - Y:.1f}" pathLength="1" fill="none" stroke="{c}" stroke-width="{wd}" stroke-dasharray="1" stroke-dashoffset="1"/>{turn}'
        return self.el(f'<svg width="{w:.0f}" height="{h:.0f}" style="position:absolute;left:0;top:0;overflow:visible;filter:drop-shadow(7px 14px 6px rgba(0,0,0,.5))">{body}</svg>', X + w / 2, Y + h / 2, z, round(w), round(h), on=-1, enter='none', dof=0)

    def box(self, w, h, x, y, z=6, on=0.0, label=None, name='', **kw):
        """a pointing box in space round a target centred on x, y (w x h = target + the same margin on 4 sides, rule R15: `on` = when the
        target is whole and still), with an optional read-out"""
        i, j = self._id('x'), self._id('c'); lab = label or ''
        self.anim('draw', i, on, .6); self.anim('fade', j, on + .3, .2)
        return self.el(f'<svg width="{w}" height="{h}" style="position:absolute;left:0;top:0;overflow:visible"><path data-part="{i}" d="M0 0H{w}V{h}H0Z" pathLength="1" fill="none" stroke="{ACCENT}" stroke-width="5" stroke-dasharray="1" stroke-dashoffset="1" style="filter:drop-shadow(0 0 6px rgba(255,30,40,.6))"/></svg>'
                       f'<div data-part="{j}" style="position:absolute;left:-2px;top:-40px;font-family:UI;font-size:25px;line-height:32px;color:#fff;letter-spacing:.06em;white-space:pre;opacity:0;text-shadow:0 0 6px #000,0 0 12px #000">{lab}</div>', x, y, z, w, h, on=on, enter='none', dof=0, **kw)

    def strip(self, txt, x=0, y=0, z=0, size=44, font='UI', pad=20, bg='rgba(0,0,0,.6)', color=None, on=0.0, cps=None, **kw):
        """a line of text on its own dark strip; the strip takes its width from the text (rule R15). cps = typed"""
        W = round(tw(font, size, txt) + 2 * pad + (size * .7 if cps else 0)); i = self._id('q')
        sp = ''.join(f'<span class="k" style="display:inline-block;white-space:pre">{_h.escape(c)}</span>' for c in txt) + f'<span class="cur" style="display:inline-block;width:{size * .5:.0f}px;height:{size * .1:.0f}px;background:currentColor;opacity:0"></span>' if cps else _h.escape(txt)
        if cps: self.anim('type', i, on, len(txt) / cps, c=len(txt))
        self._say(txt, 'label', on + (len(txt) / cps if cps else .3) + .1)
        return self.el(f'<div style="position:absolute;inset:0;background:{bg}"></div><div data-part="{i}" style="position:absolute;left:{pad}px;top:0;font-family:{font};font-size:{size}px;line-height:{size * 1.5:.0f}px;color:{color or LIGHT};white-space:pre">{sp}</div>', x, y, z, W, round(size * 1.5), on=on, **kw)

    # ---- out
    def _passing(self):
        """what goes in front of both scenes while they change: a dark figure or object close to the lens (your cut-out, whole along its middle, comes=dict(h=, top=); without one a soft black shape), or film fire"""
        if self.ar == 'pass':
            if self.how: src = asset(self.how); q = Image.open(AS / src); h = self.comes.get('h', 2500); w, y = h * q.width / q.height, self.comes.get('top', -120); body = f'<img src="assets/{src}" style="position:absolute;inset:0;width:100%;height:100%;filter:blur(7px)">'
            else: w, h, y = 1100, 1700, -170; body = '<div style="position:absolute;inset:0 90px;background:#040404;border-radius:48% 48% 0 0/20% 20% 0 0;filter:blur(24px)"></div>'
            return f'<div data-part="passer" data-w="{w:.0f}" style="position:absolute;left:0;top:{y}px;width:{w:.0f}px;height:{h}px;visibility:hidden">{body}</div>'
        if self.ar == 'burn':
            g = 'radial-gradient(ellipse 50% 50% at 50% 50%,rgba(255,196,96,.95) 0%,rgba(255,112,28,.9) 26%,rgba(214,34,8,.78) 52%,rgba(120,8,2,.4) 74%,rgba(60,0,0,0) 100%)'
            return (f'<svg width="0" height="0" style="position:absolute"><filter id="bn{self.sid}" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".0045 .007" numOctaves="3" seed="7"/><feDisplacementMap in="SourceGraphic" scale="420" xChannelSelector="R" yChannelSelector="G"/></filter></svg>'
                    '<div data-part="burn" style="position:absolute;inset:0;overflow:hidden;visibility:hidden"><div data-part="burnk" style="position:absolute;inset:0;opacity:0;background:radial-gradient(ellipse 80% 90% at 42% 50%,#e0480f,#8a1204 60%,#3a0301)"></div>'
                    f'<div style="position:absolute;inset:-160px;mix-blend-mode:screen;filter:url(#bn{self.sid})">' + ''.join(f'<div data-part="burn{k}" style="position:absolute;left:{x - r + 160}px;top:{y - r + 160}px;width:{2 * r}px;height:{2 * r}px;background:{g}"></div>' for k, (x, y, r) in enumerate([(760, 480, 760), (320, 860, 620), (1560, 260, 700), (1240, 900, 640)])) + '</div></div>')
        return ''

    def save(self, moves='', device='', kind='graphics', subject='', transition_in=None, like=None):      # like=['D04', 'D13']: a remix, with the kit devices it comes from
        faces = ''.join(f"@font-face{{font-family:{k};src:url('assets/{v}')}}" for k, v in FONTS.items())
        if not self.K: self.cam(0)
        cv = {n: f'<canvas data-part="{n}" width="1920" height="1080" style="position:absolute;inset:0;width:1920px;height:1080px"></canvas>' if n in self.lights else '' for n in ('under', 'above')}
        body = (f'<style>{faces}{self.css}</style><svg width="0" height="0" style="position:absolute"><filter id="mb{self.sid}" color-interpolation-filters="sRGB" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="0 0"/></filter>{GLITCH.replace("@", self.sid) if "glitch" in (self.ar, self.lv) else ""}</svg>'
                f'<div data-part="shell" style="position:absolute;inset:0;overflow:hidden">{"" if self.over else BLACK}<div data-part="stage" style="position:absolute;inset:0;overflow:hidden"><div data-part="back" style="position:absolute;inset:0">{self.back}</div>{cv["under"]}'
                f'<div style="position:absolute;inset:0;perspective:1600px;perspective-origin:50% 50%"><div data-part="world" style="position:absolute;left:960px;top:540px;width:0;height:0;transform-style:preserve-3d">{"".join(self.els)}</div></div>{cv["above"]}{self.front}</div><div data-part="dusk" style="position:absolute;inset:0;opacity:0"></div></div>{self._passing()}')
        side = lambda kind, how, more: json.dumps({**({'d' if kind == 'whip' else 'col': how} if how and kind != 'pass' else {}), **more})
        code = (f"const AR='{self.ar}',LV='{self.lv}',AD={self.ad:.4f},LO={int(self.lv in TWO)},AP={side(self.ar, self.how, self.comes)},LP={side(self.lv, self.leave_how, self.goes)},SID='{self.sid}',FAST={json.dumps(self.fast)},BG={int('bgp' in self.back)};"
                f"const CAM={json.dumps(self.K)},E={json.dumps(self.E)},G={json.dumps(self.G)},DUR={self.d:.4f},FI={self.fi},FO={self.fo},DR={self.dr},SK={json.dumps(self.sink)},SEED={sum(map(ord, self.sid)) % 7};{JS}"
                f"function draw(t){{source(t);const c=setCam(t);drawEls(t,c);edges(t);{self.js}}}")
        (PROJECT / 'build').mkdir(exist_ok=True); (PROJECT / 'build' / f'cues_{self.sid}.json').write_text(json.dumps(self.cues))
        BOOK.shot(self.sid, self.a, self.b, ref=self.ref[0], at=self.ref[1], box='0,0,1920,1080', device=device, look=f'{self.look}; {len(self.E)} elements added on the words',
                  moves=moves or f'camera glides through {len(self.K)} stops', why=self.why, meta=dict(line=self.said, type=kind, role=kind, subject=subject or self.said[:80], texts=self.texts,
                  windows=self.wins, transition_in=transition_in or (self.ar if self.ad else 'black' if self.fi else 'cut'),
                  **(dict(device_source='derived', derived_beat=self.said, derived_like=list(like)) if like else {}),
                  **(dict(over='the scene before it sinks away under the card') if self.over else dict(over=f'two-sided {self.ar}: the scene before it still moves') if self.ar in TWO else {})), body=body, code=code)
        if self.over or self.ar in TWO:
            p = PROJECT / 'compositions' / f'{self.sid}.html'; p.write_text(p.read_text(encoding='utf-8').replace('overflow:hidden;background:#000">', 'overflow:hidden">', 1).replace('<div class="sc">', '<div class="sc" style="background:none">', 1), encoding='utf-8')
        print(self.sid, f'{self.d:.1f} s', len(self.E), 'elements', len(self.K), 'camera keys')


def lit(img, box, col, letters='#fff', folder=None):
    """a part of a page capture as letters on one flat colour, made from the page's own pixels (assets/<name>_lit_....png). letters = the colour they take, or
    'own': they stay as they are on the page (a marker pen). folder = the assets folder (default: the one of setup())"""
    A = Path(folder or AS); own = '' if letters == '#fff' else '_' + letters.strip('#')
    out = f'{Path(img).stem}_lit_{"_".join(map(str, box))}_{col.strip("#")}{own}.png'
    if not (A / out).exists():
        page = Image.open(A / img).convert('RGB').crop(box); L = page.convert('L'); g = ImageStat.Stat(L).median[0]; lo, hi = L.getextrema(); far = lo if g - lo > hi - g else hi          # g = the paper, far = the ink
        if abs(far - g) < 40: raise SystemExit(f'{img} {box}: no letters found in this box')
        Image.composite(page if letters == 'own' else Image.new('RGB', L.size, letters), Image.new('RGB', L.size, col), L.point([max(0, min(255, round(((v - g) / (far - g) - .1) / .75 * 255))) for v in range(256)])).save(A / out)
    return out


def melts(color, ground, least=40):
    """True when a marker or accent colour is too close to the ground it lies on (red on a red room): Lab distance under `least`"""
    def lab(c):
        r = [((v / 255 + .055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in c]; m = ((.4124, .3576, .1805), (.2126, .7152, .0722), (.0193, .1192, .9505)); f = [(lambda q: q ** (1 / 3) if q > .008856 else 7.787 * q + 16 / 116)(sum(a * b for a, b in zip(k, r)) / n) for k, n in zip(m, (.9505, 1, 1.089))]
        return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])
    rgb = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)] if isinstance(c, str) else list(c)[:3]
    return math.dist(lab(rgb(color)), lab(rgb(ground))) < least


def cutclip(name, path, ss, dur, crop=None, size=(1920, 1080), fps=30, folder=None, before=0.0):
    """a window of a sourced clip -> assets/<name>.mp4, every frame a keyframe. crop = (x0, y0, x1, y1) source px. before = seconds kept in front of ss, for a
    shot that arrives over the one before it (lib/transitions.py): show the clip from `before` then. folder = the assets folder (default: the one of setup())"""
    import subprocess
    out = Path(folder or AS) / f'{name}.mp4'; before = min(before, ss); ss, dur = ss - before, dur + before
    if out.exists(): return name
    vf = (f'crop={crop[2] - crop[0]}:{crop[3] - crop[1]}:{crop[0]}:{crop[1]},' if crop else '') + f'scale={size[0]}:{size[1]}:flags=lanczos,fps={fps}'
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', str(ss), '-t', str(dur), '-i', str(path), '-an', '-vf', vf, '-c:v', 'libx264', '-crf', '14', '-g', '1', '-pix_fmt', 'yuv420p', '-threads', '4', str(out)], check=True)
    return name


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q = ap.add_subparsers(dest='cmd', required=True).add_parser('clock')
    q.add_argument('plan'); q.add_argument('--words', required=True); q.add_argument('--total', type=float, required=True); q.add_argument('--out', default='build/scenes.json'); clock(ap.parse_args())
