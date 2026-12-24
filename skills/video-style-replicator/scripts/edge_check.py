#!/usr/bin/env python3
"""edge_check.py - is any text cut by the frame edge, or touching it, while the camera moves? (no render: reads the layout in the browser)

    python edge_check.py PROJECT_DIR S01,S02 | all  [--margin 4] [--step 0.2] [--hold 0.5]

Opens each composition of PROJECT_DIR/compositions, walks its timeline and reads the real place of every line of text (camera included).
Reports lines that stay closer than --margin % to the left or right edge, or are cut by it, for --hold seconds or more; and lines cut by
the top or bottom edge while they stand still. Text that only passes by (scrolling page, slide in or out) is left alone."""
import functools, http.server, json, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGE = """<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/theme.css"><script src="/assets/gsap.min.js"></script>
<style>html,body{margin:0;background:#000;width:1920px;height:1080px;overflow:hidden}#stage{position:relative;width:1920px;height:1080px;overflow:hidden}</style></head><body><div id="stage"></div></body></html>"""
LOAD = """async id=>{const t=await(await fetch('/compositions/'+id+'.html')).text();const d=document.createElement('div');d.innerHTML=t;const c=d.querySelector('template').content;const s=document.getElementById('stage');s.innerHTML='';
 const sc=[...c.querySelectorAll('script')].map(x=>{x.remove();return x.textContent});s.appendChild(c);for(const x of sc){const e=document.createElement('script');e.textContent=x;s.appendChild(e)}await document.fonts.ready;const tl=window.__timelines[id];tl.time(0.01);return tl.duration()}"""
READ = """([id,t])=>{window.__timelines[id].time(t);const out=[];const R=document.createRange();const S=document.getElementById('stage');
 const seen=new Map();const op=e=>{if(!e||e===S)return 1;if(seen.has(e))return seen.get(e);const c=getComputedStyle(e);const b=(c.filter.match(/blur\\(([\\d.]+)px\\)/)||[])[1]||0;const v=(c.visibility==='hidden'||c.display==='none'||b>4)?0:(+c.opacity)*op(e.parentElement);seen.set(e,v);return v};
 const w=document.createTreeWalker(S,NodeFilter.SHOW_TEXT);const L=new Map();
 while(w.nextNode()){const n=w.currentNode;if(!n.data.trim()||/^(STYLE|SCRIPT)$/.test(n.parentElement.tagName))continue;if(op(n.parentElement)<.5)continue;R.selectNodeContents(n);const r=R.getBoundingClientRect();if(!r.width)continue;
  const p=n.parentElement.closest('[data-part^=e],[data-part^=c]')||S;const k=(p.dataset.part||'front');let g=L.get(p);if(!g)L.set(p,g=[]);let q=g.find(q=>Math.abs((q.y0+q.y1)/2-(r.top+r.bottom)/2)<.45*(r.height));if(!q)g.push(q={k,x0:1e9,y0:1e9,x1:-1e9,y1:-1e9,s:''});q.x0=Math.min(q.x0,r.left);q.x1=Math.max(q.x1,r.right);q.y0=Math.min(q.y0,r.top);q.y1=Math.max(q.y1,r.bottom);q.s+=n.data}
 for(const g of L.values())for(const q of g)out.push(q);return out}"""

def main():
    a = sys.argv; g = lambda n, d: float(a[a.index(n) + 1]) if n in a else d
    if len(a) < 3: sys.exit(__doc__)
    root = Path(a[1]).resolve(); ids = sorted(p.stem for p in (root / 'compositions').glob('*.html')) if a[2] == 'all' else a[2].split(',')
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
        try: b = p.chromium.launch(channel='chrome')
        except Exception: b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1920, 'height': 1080})
        for i in ids:
            pg.goto(f'http://127.0.0.1:{srv.server_port}/_edge'); d = pg.evaluate(LOAD, i); prev, run, t = {}, {}, .05
            while t < d - .05:
                now = {}
                for q in pg.evaluate(READ, [i, round(t, 3)]):
                    k = (q['k'], q['s'][:60]); now[k] = q; w = q['x1'] - q['x0']; o = prev.get(k)
                    if q['x1'] < 0 or q['x0'] > 1920 or q['y1'] < 0 or q['y0'] > 1080: continue
                    if not o: continue
                    v = max(abs(q['x0'] - o['x0']), abs(q['y0'] - o['y0'])) / ST          # px per second
                    side = max(-q['x0'], q['x1'] - 1920) if min(q['x0'], 1920 - q['x1']) < 0 else -min(q['x0'], 1920 - q['x1'])
                    lr = side > -M * 1920 and v < 260; ud = (q['y0'] < 0 < q['y1'] - 4 or q['y1'] > 1080 > q['y0'] + 4) and v < 60 and min(q['y1'], 1080) - max(q['y0'], 0) > .15 * (q['y1'] - q['y0'])
                    if lr or ud:
                        r = run.setdefault(k, dict(t0=t, n=0, side=-1e9, ud=False)); r['n'] += 1; r['t1'] = t; r['ud'] |= bool(ud and not lr)
                        if side > r['side']: r['side'], r['t'], r['e'] = side, t, 'left' if q['x0'] < 1920 - q['x1'] else 'right'
                prev = now; t += ST
            L = [(k, r) for k, r in run.items() if r['n'] * ST >= HO]
            for (k, s), r in sorted(L, key=lambda x: x[1]['t0']):
                what = 'cut by the top or bottom edge' if r['ud'] and r['side'] < -M * 1920 else (f"cut by the {r['e']} edge ({r['side']:.0f} px outside)" if r['side'] > 0 else f"{-r['side'] / 19.2:.1f} % from the {r['e']} edge")
                print(f"{i} {r['t0']:.1f}-{r['t1']:.1f} s  {what}  \"{s[:48].strip()}\"")
            bad += bool(L); worst[i] = len(L)
        b.close()
    srv.shutdown(); print(f"{len(ids) - bad} of {len(ids)} scenes clean" + ('' if not bad else ': fix ' + ', '.join(k for k, v in worst.items() if v))); return bad > 0

if __name__ == '__main__': sys.exit(main())
