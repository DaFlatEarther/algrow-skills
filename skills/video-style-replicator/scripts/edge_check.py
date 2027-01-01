#!/usr/bin/env python3
"""edge_check.py - is any text cut by the frame edge, or touching it, while the camera moves? Can its letters be told from what is behind them? (no render: reads the layout in the browser)

    python edge_check.py PROJECT_DIR S01,S02 | all  [--margin 4] [--step 0.2] [--hold 0.5]

Opens each composition of PROJECT_DIR/compositions, walks its timeline and reads the real place of every line of text (camera included).
Reports lines that stay closer than --margin % to the left or right edge, or are cut by it, for --hold seconds or more; and lines whose letters are cut by
the top or bottom edge while they stand still, or closer to it than 2.5 % (their letters, not their line box: a sum has nothing below its base line). Text that only passes by (scrolling page, slide in or out) is left alone.
A line that stands and has nearly the brightness of its ground (white on a yellow marker) is reported as too pale (lib/pale_text.py; --no-pale leaves it out).

Pages that are pictures: a mark on them (an element with data-mark="the words", or a class that starts with mark, mk, hl or highlight) must be
whole inside the frame, also when the camera is closest. When the capture's NAME.json lies beside the picture (source_queue.py capture --find writes
it: copy it along), the marked words themselves are followed, and the lines they stand in: none may begin or end outside the frame."""
import functools, http.server, json, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path[:0] = [p for p in [str(Path(__file__).resolve().parent / 'lib')] if p not in sys.path]
import one_browser
import pale_text

NEAR = .025                    # of the height: closer to the top or bottom edge a line looks pushed out of the picture
PAGE = """<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/theme.css"><script src="/assets/gsap.min.js"></script>
<style>html,body{margin:0;background:#000;width:1920px;height:1080px;overflow:hidden}#stage{position:relative;width:1920px;height:1080px;overflow:hidden}</style></head><body><div id="stage"></div></body></html>"""
LOAD = """async id=>{const t=await(await fetch('/compositions/'+id+'.html')).text();const d=document.createElement('div');d.innerHTML=t;const c=d.querySelector('template').content;const s=document.getElementById('stage');s.innerHTML='';
 const sc=[...c.querySelectorAll('script')].map(x=>{x.remove();return x.textContent});s.appendChild(c);for(const x of sc){const e=document.createElement('script');e.textContent=x;s.appendChild(e)}await document.fonts.ready;const tl=window.__timelines[id];tl.time(0.01);return tl.duration()}"""
READ = """([id,t])=>{window.__timelines[id].time(t);const out=[];const R=document.createRange();const S=document.getElementById('stage');
 const seen=new Map();const op=e=>{if(!e||e===S)return 1;if(seen.has(e))return seen.get(e);const c=getComputedStyle(e);const b=(c.filter.match(/blur\\(([\\d.]+)px\\)/)||[])[1]||0;const v=(c.visibility==='hidden'||c.display==='none'||b>4)?0:(+c.opacity)*op(e.parentElement);seen.set(e,v);return v};
 const w=document.createTreeWalker(S,NodeFilter.SHOW_TEXT);const L=new Map();const cv=window.__cv||(window.__cv=document.createElement('canvas').getContext('2d')),K=window.__ink||(window.__ink=new Map());
 /* where the letters themselves begin and end inside their line box (the share of it above and below them): a sum without a g or a p does not reach the bottom of its box */
 const ink=n=>{const c=getComputedStyle(n.parentElement),s=(c.textTransform==='uppercase'?n.data.toUpperCase():n.data).trim(),f=c.fontStyle+' '+c.fontWeight+' '+c.fontSize+' '+c.fontFamily,k=f+'|'+s;let v=K.get(k);
  if(!v){cv.font=f;const m=cv.measureText(s),A=m.fontBoundingBoxAscent||1,D=m.fontBoundingBoxDescent||0;K.set(k,v=[Math.max(0,(A-m.actualBoundingBoxAscent)/(A+D)),Math.max(0,(D-m.actualBoundingBoxDescent)/(A+D))])}return v};
 while(w.nextNode()){const n=w.currentNode;if(!n.data.trim()||/^(STYLE|SCRIPT)$/.test(n.parentElement.tagName))continue;if(op(n.parentElement)<.5)continue;R.selectNodeContents(n);let r=R.getBoundingClientRect();if(!r.width)continue;if(R.getClientRects().length===1){const [a,b]=ink(n);r={left:r.left,right:r.right,width:r.width,top:r.top+a*r.height,bottom:r.bottom-b*r.height,height:(1-a-b)*r.height}}
  const p=n.parentElement.closest('[data-part^=e],[data-part^=c]')||S;const k=(p.dataset.part||'front');let g=L.get(p);if(!g)L.set(p,g=[]);let q=g.find(q=>Math.abs((q.y0+q.y1)/2-(r.top+r.bottom)/2)<.45*(r.height)&&r.left-q.x1<1.6*r.height&&q.x0-r.right<1.6*r.height);if(!q)g.push(q={k,x0:1e9,y0:1e9,x1:-1e9,y1:-1e9,s:''});q.x0=Math.min(q.x0,r.left);q.x1=Math.max(q.x1,r.right);q.y0=Math.min(q.y0,r.top);q.y1=Math.max(q.y1,r.bottom);q.s+=n.data}
 for(const g of L.values())for(const q of g)out.push(q);return out}"""

MARKS = """([id,pages])=>{const S=document.getElementById('stage');const op=e=>{let v=1;while(e&&e!==S){const c=getComputedStyle(e);const b=(c.filter.match(/blur\\(([\\d.]+)px\\)/)||[])[1]||0;
  if(c.display==='none'||c.visibility==='hidden'||b>4)return 0;v*=+c.opacity;e=e.parentElement}return v};
 const is=e=>e.dataset&&e.dataset.mark!==undefined||/(^|\\s)(mk|marks?|marker|hl|highlight)[\\w-]*(\\s|$)/i.test(e.getAttribute&&e.getAttribute('class')||'');
 const M=[...S.querySelectorAll('[data-mark],[class]')].filter(e=>is(e)&&!(e.parentElement&&e.parentElement.closest('[data-mark]'))).map(e=>[e,e.getBoundingClientRect()]).filter(([e,r])=>r.width>30&&r.height>6&&op(e)>.5);
 const out=[];const seen=new Set();const put=(k,s,x0,y0,x1,y1)=>{const q=k+s+Math.round(x0/12)+','+Math.round(y0/12);if(seen.has(q))return;seen.add(q);out.push({k,s,x0,y0,x1,y1})};let known=false;
 for(const i of S.querySelectorAll('img')){const p=pages[i.getAttribute('src')];if(!p||op(i)<.5)continue;const r=i.getBoundingClientRect(),kx=r.width/i.naturalWidth,ky=r.height/i.naturalHeight;
  for(const [w,bs] of Object.entries(p.boxes||{})){if(!bs)continue;const B=bs.map(b=>[r.left+b[0]*kx,r.top+b[1]*ky,r.left+(b[0]+b[2])*kx,r.top+(b[1]+b[3])*ky]);
   const hit=M.some(([e,m])=>B.some(b=>Math.min(b[2],m.right)-Math.max(b[0],m.left)>.4*(b[2]-b[0])&&Math.min(b[3],m.bottom)-Math.max(b[1],m.top)>.4*(b[3]-b[1])));if(!hit)continue;known=true;
   B.forEach((b,n)=>put('mark',w+(n?' (line '+(n+1)+')':''),...b));const c=(p.column||{})[w];if(c)put('lines',w,r.left+c[0]*kx,B[0][1],r.left+c[1]*kx,B[B.length-1][3])}}
 if(!known)M.forEach(([e,r],n)=>put('mark',e.dataset.mark||e.className.baseVal||e.className||'mark '+n,r.left,r.top,r.right,r.bottom));
 return out}"""


def pages_of(root, comp):
    """{src as written: the capture's record} for every picture of a scene that has its NAME.json beside it"""
    out = {}
    for src in set(re.findall(r'src="([^"]+\.(?:png|jpe?g|webp))"', comp.read_text(encoding='utf-8', errors='replace'))):
        f = root / src.lstrip('/')
        for j in (f.with_suffix('.json'), f.with_name(f.stem.removesuffix('_full') + '.json')):
            if j.is_file():
                try: d = json.loads(j.read_text(encoding='utf-8'))
                except ValueError: continue
                if isinstance(d, dict) and d.get('boxes'): out[src] = d
                break
    return out


def main():
    a = sys.argv; g = lambda n, d: float(a[a.index(n) + 1]) if n in a else d
    if len(a) < 3: sys.exit(__doc__)
    root = Path(a[1]).resolve(); ids = sorted(p.stem for p in (root / 'compositions').glob('*.html')) if a[2] == 'all' or a[2].startswith('--') else a[2].split(',')
    M, ST, HO = g('--margin', 4) / 100, g('--step', .2), g('--hold', .5); page = root / '_edge.html'; bad = 0; worst = {}
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
        def do_GET(self):
            if self.path == '/_edge': b = PAGE.encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
            else: super().do_GET()
    http.server.ThreadingHTTPServer.handle_error = lambda *x: None          # the browser drops videos it no longer needs
    http.server.ThreadingHTTPServer.request_queue_size = 512      # the default of 5 refuses files when several pages load at once
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=str(root))); threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        try: b = p.chromium.launch(**one_browser.how(channel='chrome'))
        except Exception:
            if one_browser.named(): raise                      # that one and no other: its error
            b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1920, 'height': 1080})
        for i in ids:
            pg.goto(f'http://127.0.0.1:{srv.server_port}/_edge'); d = pg.evaluate(LOAD, i); prev, run, t, still = {}, {}, .05, {}; pages = pages_of(root, root / 'compositions' / f'{i}.html')
            while t < d - .05:
                now = {}
                for q in pg.evaluate(READ, [i, round(t, 3)]) + pg.evaluate(MARKS, [i, pages]):
                    k = (q['k'], q['s'][:60]); now[k] = q; w = q['x1'] - q['x0']; o = prev.get(k)
                    if q['x1'] < 0 or q['x0'] > 1920 or q['y1'] < 0 or q['y0'] > 1080: continue
                    if not o: continue
                    v = max(abs(q['x0'] - o['x0']), abs(q['y0'] - o['y0'])) / ST          # px per second
                    if v < 100 and q['k'] not in ('mark', 'lines') and q['y1'] - q['y0'] >= 16 and q['x0'] >= 0 and q['x1'] <= 1920 and q['y0'] >= 0 and q['y1'] <= 1080: still.setdefault(k, {})[round(t, 3)] = (q['x0'], q['y0'], q['x1'], q['y1'])
                    side = max(-q['x0'], q['x1'] - 1920) if min(q['x0'], 1920 - q['x1']) < 0 else -min(q['x0'], 1920 - q['x1'])
                    page = q['k'] in ('mark', 'lines')                           # marks lie on a page: near the edge is fine, outside is not
                    if page and side <= 6: side = -1e9
                    lr = side > -M * 1920 and v < 260; ud = (q['y0'] < 0 < q['y1'] - 4 or q['y1'] > 1080 > q['y0'] + 4) and v < 60 and min(q['y1'], 1080) - max(q['y0'], 0) > .15 * (q['y1'] - q['y0'])
                    tb = min(q['y0'], 1080 - q['y1']); near = not page and not ud and tb < NEAR * 1080 and v < 60 and q['y1'] - q['y0'] < 400      # whole, but nearly on the edge: said, not cut
                    if lr or ud or near:
                        r = run.setdefault(k, dict(t0=t, n=0, side=-1e9, ud=False, tb=1e9)); r['n'] += 1; r['t1'] = t; r['ud'] |= bool(ud and not lr)
                        if near and tb < r['tb']: r['tb'], r['at'] = tb, 'top' if q['y0'] < 1080 - q['y1'] else 'bottom'
                        r.setdefault('at_', (round(t, 3), (q['x0'], q['y0'], q['x1'], q['y1'])))
                        if side > r['side']: r['at_'] = round(t, 3), (q['x0'], q['y0'], q['x1'], q['y1'])
                        if side > r['side']: r['side'], r['t'], r['e'] = side, t, 'left' if q['x0'] < 1920 - q['x1'] else 'right'
                prev = now; t += ST
            seek = lambda t, i=i: pg.evaluate('([i,t])=>{window.__timelines[i].time(t)}', [i, t])
            L = [(k, r) for k, r in run.items() if r['n'] * ST >= HO and (k[0] in ('mark', 'lines') or not pale_text.covered(pg, seek, *r['at_']))]      # under another picture: nobody sees it
            for (k, s), r in sorted(L, key=lambda x: x[1]['t0']):
                if k == 'lines': s = 'the lines round: ' + s
                elif k == 'mark': s = 'marked: ' + s
                what = 'cut by the top or bottom edge' if r['ud'] and r['side'] < -M * 1920 else (f"cut by the {r['e']} edge ({r['side']:.0f} px outside)" if r['side'] > 0 else f"{max(0, r['tb']) / 10.8:.1f} % from the {r['at']} edge" if r['tb'] < 1e9 and r['side'] < -M * 1920 else f"{-r['side'] / 19.2:.1f} % from the {r['e']} edge")
                print(f"{i} {r['t0']:.1f}-{r['t1']:.1f} s  {what}  \"{s[:48].strip()}\"")
            low = [] if '--no-pale' in a else pale_text.pale(pg, seek, {k: at for k, at in still.items() if len(at) * ST >= HO})
            for (k, s), t, r in low: print(f"{i} {t:.1f}-{t:.1f} s  too pale: letters and ground are nearly equally bright ({r:.1f} to 1, a line reads from 2)  \"{s[:48].strip()}\"")
            bad += bool(L or low); worst[i] = len(L) + len(low)
        b.close()
    srv.shutdown(); print(f"{len(ids) - bad} of {len(ids)} scenes clean" + ('' if not bad else ': fix ' + ', '.join(k for k, v in worst.items() if v))); return bad > 0

if __name__ == '__main__': sys.exit(main())
