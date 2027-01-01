#!/usr/bin/env python3
"""
Real screens of the subject, captured instead of redrawn: YouTube thumbnails + titles, web pages, PDF pages.
No login, no cookies, no paid API.

    python source.py capture yt    VIDEO_ID_OR_URL ... --out DIR             thumbnail (max resolution) + title + channel
    python source.py capture page  URL --out DIR [--name N] [--full] [--selector CSS] [--scroll PX] [--width 1920]
                                   [--height 1080] [--dark] [--wait MS] [--narrow] [--find "phrase" ...] [--raw]
    python source.py capture pdf   URL_OR_FILE --page N --out DIR [--find "phrase" ...] [--zoom 2.5]

yt    The thumbnail comes from YouTube's image CDN (i.ytimg.com: maxresdefault, else sddefault / hqdefault), the title
      and channel from the public oEmbed endpoint (1 request per video, logged in the YouTube request budget of
      source.py yt when that module is present). Writes DIR/yt_<id>.jpg + DIR/yt_<id>.json. Use them for YouTube UI
      devices (a video page, a grid of thumbnails, a channel row): the real thumbnail and title in the channel's
      layout, never an invented one. The YouTube page itself is rebuilt in HTML around these real parts (the watch
      page needs a consent click in some countries and changes often).
page  A headless Chromium screenshot of a public page: viewport (DIR/<name>.png) and with --full the whole page
      (DIR/<name>_full.png, for scrolling devices). --images PX also saves the page's own pictures (product
      screens, photos, banners) at full size when their short side is >= PX; --scale 2 for sharp text. --selector crops to one element (an article, a post, a table)
      with a transparent-free tight box; --scroll scrolls first. Common cookie / consent banners are clicked away
      (Accept / Agree / OK / Got it / Reject all) and pop-ups closed (close button, else Escape); LOOK at
      the PNG before using it. A login wall or bot check is reported, not worked around.
      --narrow is the window for a page the camera comes close to (470 css px wide, scale 3): the text column then fits
      the frame at a readable size. A desktop page cuts the quoted words off as soon as the camera is near.
      --find writes the boxes of each phrase, line by line, to DIR/<name>.json (pixels of the _full picture).
      Empty advert slots and cookie bars are closed (--raw leaves the page as it is).
      It waits until the style sheets, the fonts and the pictures are there and something can be read, 10 s at most, asks once more for a style
      sheet that did not come, and says NOT COMPLETE with their names when some are missing in the end. A whole page has 16,000 px at most: a
      longer one is cut round the asked phrases (CUT: ...), --top shows another part.
pdf   One page of a PDF (URL or local file) rendered at --zoom (2.5 = ~200 dpi) with PyMuPDF to DIR/<name>_p<N>.png.
      --find returns the box of each phrase on that page (pixels of the PNG) in the .json, ready for a highlight /
      box / underline device on the REAL document.

Every capture adds a row to DIR/manifest.json: kind (thumbnail / page / document), url, retrieved (UTC), title,
rights note. Credit the source in CREDITS.md. These are the subject's own public material shown for commentary:
fine to use with credit, unlike the REFERENCE video's finished edit, which is never copied.
"""
import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import host  # noqa: E402
import one_browser  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ------------------------------------------------------------------ shared with source_queue.py
NARROW = (470, 836, 3)            # css width, css height, scale: the column of an article then fills a 16:9 frame

# hides cookie bars, pop-ups and empty advert slots, and asks for pictures that load late. First collect, then hide:
# hiding while measuring makes the browser lay the page out again for every element.
TIDY_JS = r"""(hide)=>{
 const out=[],vw=innerWidth,vh=innerHeight,all=(document.body.innerText||'').length||1;
 const known=['#wm-ipp-base','#wm-ipp','#wm-ipp-print','#donato','#onetrust-consent-sdk','.fc-consent-root','#didomi-host','.qc-cmp2-container',
  '#CybotCookiebotDialog','#CybotCookiebotDialogBodyUnderlay','.truste_overlay','.truste_box_overlay','#truste-consent-track','.osano-cm-window','[id^=sp_message_container]','#usercentrics-root'];
 for(const s of known.concat(hide||[]))try{document.querySelectorAll(s).forEach(e=>out.push(e))}catch(e){}
 const cookie=/cookie|consent|gdpr|your privacy/i,ask=/subscribe|newsletter|sign up|ad ?blocker|download the app/i;
 const ad=/(^|[-_ ])(ads?|adv|advert\w*|ad[-_]?(slot|unit|wrap|container|box|banner|space|holder)\w*|dfp|gpt|google[-_]?ads?|taboola|outbrain|sponsor(ed)?)([-_ \d]|$)/i;
 const label=/^(advertisement|advertising|ad|sponsored|(story|article) continues (below|after)( this| the)?( ad\w*)?)$/i;
 for(const e of document.querySelectorAll('body *')){
  if(/^(SCRIPT|STYLE|NOSCRIPT|BR|PATH)$/i.test(e.tagName))continue;
  const c=getComputedStyle(e);
  if(c.position==='fixed'){const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;const t=e.innerText||'';
   if(t.length>.5*all)continue;                                       // the page itself lives in a fixed box
   const bar=r.top<=4&&r.height<=140;                                 // the site's own head, with its name
   if(cookie.test(t)||r.width*r.height>.3*vw*vh||r.top>.5*vh||(ask.test(t)&&!bar))out.push(e);continue}
  if(c.position==='sticky')e.style.setProperty('position','static','important');
  const id=e.id+' '+(e.getAttribute('class')||''),frame=e.tagName==='IFRAME';
  if(e.tagName==='INS'&&/adsby/.test(id)||ad.test(id)||frame&&(ad.test(e.name||'')||!e.src||/^about:/.test(e.src))){
   if((e.innerText||'').trim().length<=60&&![...e.querySelectorAll('img')].some(i=>i.naturalWidth>80))out.push(e)}
  else if(e.childElementCount<2&&label.test((e.textContent||'').trim()))out.push(e)}
 for(const e of out)e.style.setProperty('display','none','important');
 const st=document.createElement('style');st.textContent='html,body{overflow:visible!important}*{animation:none!important;transition:none!important}';document.head.appendChild(st);
 for(const i of document.images){i.loading='eager';if(i.complete&&i.naturalWidth>50)continue;
  for(const k of ['data-lazy-src','data-src','data-original','data-lazy']){const v=i.getAttribute(k);if(v&&!v.startsWith('data:')){i.removeAttribute('srcset');i.src=v;i.style.opacity=1;break}}}
 return out.length}"""

# where the asked phrases stand, line by line, the text column round each, the pictures of the page, and what is no text of it: videos, buttons, adverts (css px)
FIND_JS = r"""(phrases)=>{
 window.__want=[];window.__at=[...document.querySelectorAll('p,h1,h2,h3,li,blockquote,td,img')].map(e=>[e,e.getBoundingClientRect().top+scrollY]);      // where all stood when the boxes were taken: see screens()
 const norm=s=>s.replace(/[\u2018\u2019]/g,"'").replace(/[\u201c\u201d]/g,'"').replace(/[\u2013\u2014]/g,'-').replace(/\s+/g,' ').toLowerCase();
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);const N=[];let T='',last=' ',block=null;
 const home=e=>{while(e&&e!==document.body&&/^inline/.test(getComputedStyle(e).display))e=e.parentElement;return e};
 if(phrases.length)while(w.nextNode()){const n=w.currentNode,p=n.parentElement;if(!p||/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(p.tagName))continue;
  const r=p.getBoundingClientRect();if(!r.width||!r.height)continue;
  const h=home(p);if(h!==block&&last!==' '){T+=' ';N.push([n,0]);last=' '}block=h;                 // two paragraphs do not run into one word
  for(let i=0;i<n.data.length;i++){const c=norm(n.data[i]);if(c===' '&&last===' ')continue;for(const k of c){T+=k;N.push([n,i])}last=c}}
 const lines=R=>{const L=[];for(const b of R.getClientRects()){if(b.width<2||b.height<4)continue;const x=b.left+scrollX,y=b.top+scrollY;
   const m=L.find(l=>Math.abs(l[1]+l[3]/2-y-b.height/2)<Math.min(l[3],b.height)*.6);
   if(m){const x2=Math.max(m[0]+m[2],x+b.width),y2=Math.max(m[1]+m[3],y+b.height);m[0]=Math.min(m[0],x);m[1]=Math.min(m[1],y);m[2]=x2-m[0];m[3]=y2-m[1]}else L.push([x,y,b.width,b.height])}return L};
 const boxes={},column={};
 for(const p of phrases){const q=norm(p).trim(),a=q?T.indexOf(q):-1;if(a<0){boxes[p]=null;continue}
  const R=document.createRange(),s=N[a],e=N[a+q.length-1];R.setStart(s[0],s[1]);R.setEnd(e[0],e[1]+1);boxes[p]=lines(R);window.__want.push(R);
  const P=document.createRange();P.selectNodeContents(home(s[0].parentElement)||document.body);const L=lines(P);
  if(L.length)column[p]=[Math.min(...L.map(l=>l[0])),Math.max(...L.map(l=>l[0]+l[2]))]}
 const pics=[];for(const e of document.querySelectorAll('img,svg,video,canvas,picture,[style*="background"]')){const r=e.getBoundingClientRect();
  if(r.width<40||r.height<40||e.tagName==='IMG'&&e.naturalWidth<2)continue;pics.push([r.top+scrollY,r.bottom+scrollY])}
 const aside=[];for(const e of document.querySelectorAll('video,iframe,ins,button,[role=button],input[type=submit],a[class*="btn" i],a[class*="button" i],[class*="video" i],[class*="player" i],[id*="player" i],[class*="advert" i],[class*="taboola" i],[class*="outbrain" i]')){
  const r=e.getBoundingClientRect();if(r.width<40||r.height<16||getComputedStyle(e).visibility==='hidden'||(e.innerText||'').trim().length>60||window.__want.some(R=>R.intersectsNode(e)))continue;
  aside.push([r.left+scrollX,r.top+scrollY,r.width,r.height])}                                             // videos, buttons, adverts: a piece of the page ends before them
 return {boxes,column,pics,aside:aside.slice(0,400),h:Math.max(document.documentElement.scrollHeight,document.body.scrollHeight),w:document.documentElement.clientWidth||innerWidth}}"""


# ------------------------------------------------------------------ is the page whole before it is photographed?
SETTLE_S = 10.0                   # at most this long for style sheets, fonts, pictures and the words of an embed
TALL_PX = 16000                   # a higher picture is shrunk or black in the browser that shows it
SHEET, FONT, PIC = "style sheets", "fonts", "pictures"
# a post or a player made for another site: its few words come from a script, seconds after the page itself
EMBED = re.compile(r"^https?://([\w.-]+\.)?(platform\.(twitter|x)\.com/embed|(twitter|x|reddit|redditmedia|instagram|facebook|threads|tiktok|bsky)\.\w+/.*\b(embed|plugins)\b|embed\.)"
                   r"|/embed/", re.I)

# what is there and what is still coming. A picture under 40 px (a counter, an icon) is not waited for, one that loads when it is scrolled to neither
STATE_JS = r"""()=>{
 const b=document.body,big=i=>{const r=i.getBoundingClientRect();return r.width>=40&&r.height>=40||!i.getAttribute('width')&&!i.getAttribute('height')&&!i.complete};
 let on=0,coming=0;for(const i of document.images){if(i.complete&&i.naturalWidth>40)on++;else if(!i.complete&&i.loading!=='lazy'&&(i.currentSrc||i.src)&&big(i))coming++}
 return {text:((b&&b.innerText)||'').trim().length,on:on+document.querySelectorAll('canvas,video,iframe').length,coming,fonts:document.fonts.status==='loading',
  h:Math.max(document.documentElement.scrollHeight,b?b.scrollHeight:0)}}"""

# what did not come: sheets without rules, fonts with an error, pictures that would be seen
LOST_JS = r"""()=>{
 const css=[];for(const l of document.querySelectorAll('link[rel~="stylesheet"][href]'))
  if(!l.sheet&&!l.disabled&&!/alternate/.test(l.rel)&&(!l.media||matchMedia(l.media).matches)&&/^http/.test(l.href))css.push(l.href);
 const pics=[];for(const i of document.images){const u=i.currentSrc||i.src;if(!u||u.startsWith('data:')||i.complete&&i.naturalWidth)continue;
  const w=i.getAttribute('width'),h=i.getAttribute('height'),r=i.getBoundingClientRect();
  if(getComputedStyle(i).display==='none'||w&&+w<40||h&&+h<40||w===null&&h===null&&r.width<40&&/pixel|beacon|track|count|1x1|\.gif/i.test(u))continue;pics.push(u)}
 return {css:[...new Set(css)],pics:[...new Set(pics)],fonts:[...new Set([...document.fonts].filter(f=>f.status==='error').map(f=>f.family.replace(/["']/g,'')))]}}"""

PUT_CSS_JS = r"""([u,css])=>{const l=[...document.querySelectorAll('link[rel~="stylesheet"]')].find(l=>l.href===u),s=document.createElement('style');
 s.textContent=css;if(l&&l.media)s.media=l.media;if(l)l.after(s);else document.head.appendChild(s)}"""

# one screen after the other: what is fixed to the window belongs to the first one only
HOLD_JS = r"""()=>{for(const e of document.querySelectorAll('body *')){const p=getComputedStyle(e).position;
  if(p==='fixed'||p==='sticky')e.style.setProperty('visibility','hidden','important')}}"""     # not `static`: the page would move under the next screen
# just before each picture: what came late (a cookie question, a pop-up: TIDY_JS did not see it yet), a head that lies over the first lines, and whatever covers a phrase asked for
CLEAR_JS = r"""()=>{const vw=innerWidth,vh=innerHeight,all=(document.body.innerText||'').length||1,cookie=/cookie|consent|gdpr|your privacy/i,text=[...document.querySelectorAll('h1,h2,p')];
 const hide=(e,how)=>{for(const x of [e,...(how?[]:e.querySelectorAll('*'))])x.style.setProperty(how||'visibility',how?'none':'hidden','important')};
 for(const e of document.querySelectorAll('body *')){const c=getComputedStyle(e);if(c.position!=='fixed'||c.visibility==='hidden')continue;
  const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;const t=e.innerText||'';if(t.length>.5*all)continue;
  if(cookie.test(t)||r.width*r.height>.3*vw*vh||r.top>.5*vh)hide(e,'display');
  else if(r.top<=4&&text.some(p=>{if(e.contains(p))return false;const q=p.getBoundingClientRect();return q.height>8&&q.top<r.bottom-4&&q.bottom>r.top+4}))hide(e,'display')}
 for(const R of window.__want||[]){const own=R.startContainer.parentElement;if(!own)continue;
  for(const b of R.getClientRects())if(b.width>2)for(const x of [.1,.5,.9])for(let k=0;k<5;k++){
   const e=document.elementFromPoint(b.left+b.width*x,b.top+b.height/2);if(!e||e===document.body||e.contains(own)||own.contains(e)||R.intersectsNode(e))break;
   let a=e;while(a.parentElement&&!a.parentElement.contains(own))a=a.parentElement;hide(a)}}}"""
TO_JS = "(y)=>{scrollTo({top:y,left:0,behavior:'instant'});return scrollY}"
# a page can move under the next screen (its head leaves the flow, an advert opens): where its lines stood at first, and how far those of one screen have gone since
MARK_JS = "()=>{window.__at=window.__at||[...document.querySelectorAll('p,h1,h2,h3,li,blockquote,td,img')].map(e=>[e,e.getBoundingClientRect().top+scrollY])}"
MOVED_JS = """([y,h])=>{const d=[];for(const [e,t] of window.__at||[])if(t>=y&&t<y+h&&e.isConnected){const r=e.getBoundingClientRect();if(r.height)d.push(r.top+scrollY-t)}
 d.sort((a,b)=>a-b);return d.length?Math.round(d[d.length>>1]):0}"""


class Parts:
    """the style sheets, fonts, pictures and data a page has asked for: on their way, or lost. For the page of either playwright"""
    KIND = {"stylesheet": SHEET, "font": FONT, "image": PIC, "xhr": "data", "fetch": "data", "script": "data"}

    def __init__(self, page, ignore=None):
        self.open, self.lost, self.ignore = {}, {}, ignore
        page.on("request", lambda q: self._kind(q) and self.open.update({q.url: self._kind(q)}))
        page.on("requestfinished", lambda q: self.open.pop(q.url, None))
        page.on("requestfailed", self._fail)
        page.on("response", lambda a: a.status >= 400 and self._fail(a.request))

    def _kind(self, q):
        return None if q.url.startswith("data:") or self.ignore and self.ignore.search(q.url) else self.KIND.get(q.resource_type)

    def _fail(self, q):
        self.open.pop(q.url, None)
        if self._kind(q):
            self.lost[q.url] = self._kind(q)

    def coming(self, *kinds):
        return [u for u, k in self.open.items() if k in kinds]


# The steps below are generators: they yield what the browser has to do, and `follow` (or `afollow`) does it. So the two tools, one with
# the plain playwright and one with the async one, wait and photograph in the same way.
def follow(steps, do):
    out = None
    while True:
        try:
            op = steps.send(out)
        except StopIteration as e:
            return e.value
        out = do(*op)


async def afollow(steps, do):
    out = None
    while True:
        try:
            op = steps.send(out)
        except StopIteration as e:
            return e.value
        out = await do(*op)


GEO_JS = "()=>[scrollX,scrollY,innerWidth,innerHeight,devicePixelRatio]"


class Shutter:
    """the window at its full sharpness. A screenshot over a connection of our own resets the window's scale, so that connection sets it
    first (`hold`); a version of Chrome that leaves the scale out all the same gets it with the clip"""

    def __init__(self):
        self.k, self.g = 1.0, None

    def hold(self, g):
        self.g = g
        return "Emulation.setDeviceMetricsOverride", {"width": g[2], "height": g[3], "deviceScaleFactor": g[4], "mobile": False}

    def ask(self, at):
        g = self.g
        return "Page.captureScreenshot", {"format": "png", "clip": {"x": at[0], "y": at[1], "width": g[2], "height": g[3], "scale": self.k}}

    def ok(self, r):
        """the png, or None: ask again, the size is right then"""
        import base64
        b = base64.b64decode(r["data"])
        off = int.from_bytes(b[16:20], "big") / self.g[2] / self.g[4]
        if abs(off - 1) > .05 and self.k == 1.0:
            self.k = 1 / off
            return None
        return b


def hands(page, cdp):
    """what `follow` needs for a page of playwright.sync_api"""
    eye = Shutter()

    def do(kind, *a):
        if kind == "js":
            return page.evaluate(*a)
        if kind == "wait":
            return page.wait_for_timeout(a[0])
        if kind == "freeze":
            return cdp.send("Emulation.setScriptExecutionDisabled", {"value": a[0]})
        if kind == "shot":
            at = page.evaluate(GEO_JS)
            if not eye.g:
                cdp.send(*eye.hold(at))
            return eye.ok(cdp.send(*eye.ask(at))) or eye.ok(cdp.send(*eye.ask(at)))
        try:                                                # "get": one file, in the page's own name
            r = page.context.request.get(a[0], timeout=a[1])
            return r.body() if r.ok else None
        except Exception:  # noqa: BLE001
            return None
    return do


def ahands(page, cdp):
    """the same for playwright.async_api"""
    eye = Shutter()

    async def do(kind, *a):
        if kind == "js":
            return await page.evaluate(*a)
        if kind == "wait":
            return await page.wait_for_timeout(a[0])
        if kind == "freeze":
            return await cdp.send("Emulation.setScriptExecutionDisabled", {"value": a[0]})
        if kind == "shot":
            at = await page.evaluate(GEO_JS)
            if not eye.g:
                await cdp.send(*eye.hold(at))
            return eye.ok(await cdp.send(*eye.ask(at))) or eye.ok(await cdp.send(*eye.ask(at)))
        try:
            r = await page.context.request.get(a[0], timeout=a[1])
            return await r.body() if r.ok else None
        except Exception:  # noqa: BLE001
            return None
    return do


def settle(parts, limit=SETTLE_S, embed=False):
    """waits until sheets, fonts and pictures are there and something can be read, `limit` seconds at most. -> seconds waited"""
    t0, last = time.time(), None
    while True:
        st, t = (yield "js", STATE_JS), time.time() - t0
        busy = parts.coming(SHEET, FONT) or st["coming"] or st["fonts"] or (embed and parts.coming("data")) or (t < 3 and parts.coming(PIC))
        there = st["text"] >= 20 or st["on"] > 0
        if t >= limit or there and not busy and (st == last or t > 3 and not embed):
            return round(t, 1)
        last = st
        yield "wait", 250


def absolute(css, at):
    """the addresses inside a style sheet, written out: it moves from its own file into the page"""
    full = lambda u: u if re.match(r"(?i)data:|https?:|#", u) else urllib.parse.urljoin(at, u)
    css = re.sub(r"(?i)url\(\s*(['\"]?)(.*?)\1\s*\)", lambda m: f"url({m.group(1)}{full(m.group(2))}{m.group(1)})", css)
    return re.sub(r"(?i)@import\s+(['\"])(.+?)\1", lambda m: f"@import {m.group(1)}{full(m.group(2))}{m.group(1)}", css)


def complete(parts, limit=12.0):
    """asks once more, one by one, for the style sheets that did not come (an archive answers slowly and drops some), puts them into the page,
    and says what is missing in the end: {"style sheets": [...], "fonts": [...], "pictures": [...]}, empty lists left out"""
    t0 = time.time()
    got = yield "js", LOST_JS
    late = list(dict.fromkeys(got["css"] + [u for u, k in parts.lost.items() if k == SHEET]))
    put = 0
    for u in late[:12]:
        rest = limit - (time.time() - t0)
        if rest < 1:
            break
        b = yield "get", u, rest * 1000
        if b:
            yield "js", PUT_CSS_JS, [u, absolute(b.decode("utf-8", "replace"), u)]
            late, put = [x for x in late if x != u], put + 1
            parts.lost.pop(u, None)
    if put:
        yield from settle(parts, min(4.0, max(1.0, limit - (time.time() - t0))))
        got = yield "js", LOST_JS
    miss = {SHEET: late, FONT: got["fonts"], PIC: got["pics"]}
    return {k: v for k, v in miss.items() if v}, put


def part_of(h, scale, boxes=None, top=0):
    """(first css row, rows) of the picture of a page h css px high: TALL_PX at most, moved down to the phrases when they stand lower"""
    tall = min(h - top, int(TALL_PX / scale))
    b = [x for v in (boxes or {}).values() if v for x in v]
    if not top and b and max(x[1] + x[3] for x in b) > tall - 200:
        top = max(0, int(min(min(x[1] for x in b) - 300, h - tall)))
    return top, tall


def said_cut(h, y0, tall, scale, boxes=None):
    """None when the whole page is in the picture, else what is not"""
    if y0 <= 0 and tall >= h - 1:
        return None
    out = [k for k, v in (boxes or {}).items() if v and (v[0][1] < y0 or v[-1][1] + v[-1][3] > y0 + tall)]
    return {"page_height": round(h), "from": round(y0), "to": round(y0 + tall), "outside": out,
            "why": f"the page is {h * scale:.0f} px high at scale {scale:g}, a picture may have {TALL_PX}: css rows {y0:.0f} to {y0 + tall:.0f} are in it"
                   + (f" (the rest: --top {y0 + tall:.0f})" if y0 + tall < h - 1 else "")}


def screens(y0, tall, view):
    """css rows y0 to y0 + tall, one window after the other: [(row, png)]. A page of 30,000 px taken in one go takes half a minute or comes out black"""
    out, y = [], y0
    yield "freeze", True                                    # the page's own scripts rest: nothing opens, shrinks or moves between two screens
    yield "js", MARK_JS
    while y < y0 + tall:
        at = yield "js", TO_JS, y
        yield "wait", 120 if out else 60
        if out:                                             # each time: some heads are fastened only once the page has moved
            yield "js", HOLD_JS
        if (gone := (yield "js", MOVED_JS, [y, view]) or 0):
            at = (yield "js", TO_JS, y + gone) - gone
            yield "wait", 60
        yield "js", CLEAR_JS
        out.append((at, (yield "shot",)))
        if at < y - 1:                                      # the end of the page
            break
        y = at + view
    yield "freeze", False
    yield "js", TO_JS, 0
    return out


def join_screens(shots, y0, tall, scale, path):
    import io
    from PIL import Image
    ims = [(y, Image.open(io.BytesIO(b)).convert("RGB")) for y, b in shots]
    end = max(y * scale + im.height for y, im in ims)
    out = Image.new("RGB", (ims[0][1].width, max(1, round(min((y0 + tall) * scale, end) - y0 * scale))), (255, 255, 255))
    for y, im in ims:
        out.paste(im, (0, round((y - y0) * scale)))
    out.save(path, format="PNG", compress_level=3)


def say_missing(miss):
    """one line for each kind that is missing"""
    for k, v in (miss or {}).items():
        print(f"  NOT COMPLETE: {len(v)} {k[:-1] if len(v) == 1 else k} did not come: " + ", ".join(x if k == FONT else x.split("?")[0][-70:] for x in v[:3]) + (" ..." if len(v) > 3 else ""), file=sys.stderr)


def close_gaps(png, scale, pics=(), gap=60, keep=28):
    """rows of one flat colour across the whole page, more than `gap` css px high (a closed advert slot), become `keep`
    css px; pictures are left alone. Returns a function: old row -> new row (or None when nothing changed)."""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(png).convert("RGB")
    flat = np.zeros(im.height, bool)
    for y in range(0, im.height, 2000):
        a = np.asarray(im.crop((0, y, im.width, min(im.height, y + 2000))))
        flat[y:y + len(a)] = (a.max(1).astype(int) - a.min(1)).max(1) < 10
    for a, b in pics:
        flat[max(0, int(a * scale)):int(b * scale) + 1] = False
    stay = np.ones(im.height, bool)
    edge = np.flatnonzero(np.diff(np.r_[0, flat.astype(int), 0]))
    for a, b in zip(edge[::2], edge[1::2]):
        if b - a > gap * scale:
            stay[a + int(keep * scale):b] = False
    if stay.all():
        return None
    out, y = Image.new("RGB", (im.width, int(stay.sum()))), 0
    edge = np.flatnonzero(np.diff(np.r_[0, stay.astype(int), 0]))
    for a, b in zip(edge[::2], edge[1::2]):
        out.paste(im.crop((0, int(a), im.width, int(b))), (0, y))
        y += int(b - a)
    out.save(png, format="PNG", compress_level=3)
    new = np.cumsum(stay) - 1
    return lambda v: int(new[min(max(0, int(v)), len(new) - 1)])


def boxes_px(found, scale, y0=0, row=None):
    """css boxes of FIND_JS -> pixels of the saved picture that starts at css row y0"""
    row = row or (lambda v: int(v))
    return {k: None if v is None else [[round(x * scale), row(round((y - y0) * scale)), round(w * scale), round(h * scale)]
                                       for x, y, w, h in v] for k, v in found.items()}


def say_boxes(info):
    """one line per phrase: where it stands and how close the camera may come before its lines are cut"""
    for k, v in (info.get("boxes") or {}).items():
        if not v:
            print(f"  NOT ON THE PAGE: {k!r} (check the spelling, or it is below the part that was captured)")
            continue
        c = (info.get("column") or {}).get(k) or [min(b[0] for b in v), max(b[0] + b[2] for b in v)]
        print(f"  {k!r}: {len(v)} line(s) {v[:3]}; its column is x {c[0]}-{c[1]}: whole in a 1920 frame up to scale {1920 * .94 / max(1, c[1] - c[0]):.2f}")


def add_manifest(out, row):
    mf = out / "manifest.json"
    rows = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    rows = [r for r in rows if r.get("file") != row["file"]] + [row]
    mf.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


def vid_id(s):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([\w-]{11})", s)
    return m.group(1) if m else (s if re.fullmatch(r"[\w-]{11}", s) else None)


def log_yt(n):
    """one line in source.py yt's request log, so the oEmbed calls count in the same YouTube budget view"""
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        import time
        import yt_fast
        with yt_fast.LOG.open("a", encoding="utf-8") as f:
            for _ in range(n):
                f.write(json.dumps({"t": round(time.time(), 1), "lane": "direct", "kind": "oembed", "status": 200}) + "\n")
    except Exception:
        pass


def cmd_yt(a):
    sys.path.insert(0, str(Path(__file__).parent))
    import yt_fast
    if host.YOUTUBE:
        raise SystemExit("the preview picture of a YouTube video can't be had here: show a frame of the downloaded video, or a page about it")
    if yt_fast.no_direct():
        raise SystemExit("the picture and title of a YouTube video come over the user's own connection. " + yt_fast.profile_file.refused() + ". Or take a frame of the downloaded video")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ok = 0
    for s in a.videos:
        v = vid_id(s)
        if not v:
            print(f"  {s}: not a video id / url"); continue
        img = None
        for q in ("maxresdefault", "sddefault", "hqdefault"):
            try:
                b = get(f"https://i.ytimg.com/vi/{v}/{q}.jpg")
                if len(b) > 3000:          # the 120x90 grey placeholder is ~1 kB
                    img, qual = b, q; break
            except Exception:
                continue
        meta = {}
        try:
            u = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={v}")
            meta = json.loads(get(u)); log_yt(1)
        except Exception as e:
            print(f"  {v}: no oEmbed ({e.__class__.__name__}: private, removed or blocked)")
        if not img:
            print(f"  {v}: no thumbnail"); continue
        f = out / f"yt_{v}.jpg"; f.write_bytes(img)
        info = {"id": v, "url": f"https://www.youtube.com/watch?v={v}", "title": meta.get("title"),
                "channel": meta.get("author_name"), "channel_url": meta.get("author_url"), "thumbnail": qual}
        (out / f"yt_{v}.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        add_manifest(out, {"file": f.name, "kind": "thumbnail", "url": info["url"], "retrieved": now(),
                           "title": info["title"], "channel": info["channel"],
                           "rights": "the channel's thumbnail, shown for commentary with credit"})
        print(f"  {v}: {qual} -> {f.name}  {info['title']!r} / {info['channel']!r}")
        ok += 1
    return 0 if ok else 1


def close_modals(page):
    """newsletter / announcement pop-ups over the page: a close button, else Escape"""
    for sel in ('[aria-label="Close"]', '[aria-label="close"]', 'button:has-text("×")', 'button:has-text("✕")',
                '[class*="modal"] [class*="close"]', '[class*="popup"] [class*="close"]', '[data-dismiss="modal"]'):
        try:
            el = page.locator(sel)
            if el.count() and el.first.is_visible():
                el.first.click(timeout=1500); page.wait_for_timeout(500); return sel
        except Exception:
            continue
    try:
        page.keyboard.press("Escape"); page.wait_for_timeout(300)
    except Exception:
        pass
    return None


CONSENT_RE = re.compile(r"^\s*(accept|agree|allow|i agree|i accept)( all)?( cookies)?\s*$|^\s*reject (all|optional)( cookies)?\s*$"
                        r"|^\s*(got it|ok|okay|tout accepter|j'accepte|accepter|alle akzeptieren)\s*$", re.I)


def dismiss(page):
    """cookie / consent banners: the first visible button (or link-button) whose whole label is an accept / reject"""
    for frame in [page.main_frame] + [f for f in page.frames if f is not page.main_frame]:
        for b in (frame.get_by_role("button", name=CONSENT_RE), frame.get_by_role("link", name=CONSENT_RE),
                  frame.get_by_text(CONSENT_RE)):       # styled <a>/<span> buttons have no button role
            try:
                for k in range(min(b.count(), 5)):
                    if b.nth(k).is_visible():
                        label = b.nth(k).inner_text().strip()
                        b.nth(k).click(timeout=1500); page.wait_for_timeout(700); return label
            except Exception:
                continue
    return None


def cmd_page(a):
    from playwright.sync_api import sync_playwright
    if host.YOUTUBE and re.search(r"(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com|googlevideo\.com|ytimg\.com)$", (urllib.parse.urlparse(a.url).hostname or "").lower()):
        raise SystemExit("pages of YouTube are not opened from this computer: download the video (material.py fetch) and show a frame of it")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    if a.narrow:
        a.width, a.height, a.scale, a.full = NARROW[0], NARROW[1], a.scale or NARROW[2], True
    a.scale, a.full = a.scale or 1, a.full or bool(a.find)
    info = None
    name = a.name or re.sub(r"[^\w-]+", "_", urllib.parse.urlparse(a.url).netloc + urllib.parse.urlparse(a.url).path).strip("_")[:60]
    with sync_playwright() as pw:
        host.no_youtube(pw)
        try:
            b = pw.chromium.launch(**one_browser.how(headless=True))
        except Exception:
            if one_browser.named(): raise                      # that one and no other: its error
            b = pw.chromium.launch(channel="chrome", headless=True)
        ctx = b.new_context(viewport={"width": a.width, "height": a.height}, device_scale_factor=a.scale, user_agent=UA,
                            color_scheme="dark" if a.dark else "light", locale="en-US")
        if host.NO_PLAYER:
            ctx.add_init_script(host.NO_PLAYER)
        p = ctx.new_page()
        parts, do, embed = Parts(p), hands(p, ctx.new_cdp_session(p)), bool(EMBED.search(a.url))
        resp = p.goto(a.url, wait_until="domcontentloaded", timeout=45000)
        waited = follow(settle(parts, embed=embed), do)
        clicked = dismiss(p)
        modal = close_modals(p)
        if not a.raw:
            p.evaluate(TIDY_JS, a.hide or [])
        waited += follow(settle(parts, max(2.0, SETTLE_S - waited), embed), do)
        missing, put = follow(complete(parts), do)
        p.wait_for_timeout(a.wait)
        status = resp.status if resp else None
        body = (p.inner_text("body") or "")[:4000].lower()
        wall = any(w in body for w in ("verify you are human", "captcha", "access denied", "sign in to continue",
                                       "log in to continue", "unusual traffic"))
        if a.scroll:
            p.mouse.wheel(0, a.scroll); p.wait_for_timeout(800)
        files = []
        if a.selector:
            el = p.locator(a.selector).first
            f = out / f"{name}.png"; el.screenshot(path=str(f)); files.append(f)
        else:
            f = out / f"{name}.png"; p.screenshot(path=str(f)); files.append(f)
            if a.full:
                f2 = out / f"{name}_full.png"
                got = p.evaluate(FIND_JS, a.find or [])
                y0, tall = part_of(got["h"], a.scale, got["boxes"], a.top)
                join_screens(follow(screens(y0, tall, a.height), do), y0, tall, a.scale, f2); files.append(f2)
                cut = said_cut(got["h"], y0, tall, a.scale, got["boxes"])
                if cut:
                    print(f"  CUT: {cut['why']}")
                    got["boxes"].update({k: None for k in cut["outside"]})
                row = None if a.raw else close_gaps(f2, a.scale, [(x - y0, y - y0) for x, y in got["pics"]])
                info = {"page": a.url, "file": f2.name, "scale": a.scale, "boxes": boxes_px(got["boxes"], a.scale, y0, row), "cut": cut,
                        "column": {k: [round(x * a.scale) for x in v] for k, v in got["column"].items()}}
        title = p.title()
        imgs = []
        if a.images:   # the page's own pictures at full size: better than a screenshot of them (priority 1)
            seen = set()
            for src, w, h in p.evaluate("""()=>[...document.images].map(e=>[e.currentSrc||e.src,e.naturalWidth,e.naturalHeight])"""):
                if not src or src in seen or src.startswith("data:") or src.endswith(".svg") or min(w, h) < a.images:
                    continue
                seen.add(src)
                try:
                    data = get(src)
                except Exception:
                    continue
                ext = Path(urllib.parse.urlparse(src).path).suffix.lower() or ".jpg"
                f = out / f"{name}_img{len(imgs) + 1:02d}{ext if ext in ('.png', '.jpg', '.jpeg', '.webp', '.gif') else '.jpg'}"
                f.write_bytes(data); imgs.append((f, src, w, h))
        b.close()
        for f, src, w, h in imgs:
            add_manifest(out, {"file": f.name, "kind": "page image", "url": src, "page": a.url, "retrieved": now(),
                               "size": [w, h], "rights": "the site's own picture, shown for commentary with credit"})
            print(f"  image {f.name} {w}x{h} <- {src[:90]}")
    for f in files:
        add_manifest(out, {"file": f.name, "kind": "page", "url": a.url, "retrieved": now(), "title": title,
                           "http": status, "consent_clicked": clicked, "modal_closed": modal, "wall": wall, "not_loaded": missing or None,
                           "rights": "screenshot of a public page, shown for commentary with credit"})
    print(f"  {a.url}: HTTP {status}, title {title!r}, consent {clicked or '-'}, pop-up {modal or '-'}, waited {waited:.1f} s -> {', '.join(x.name for x in files)}")
    if put:
        print(f"  {put} style sheet(s) came only when asked for a second time")
    say_missing(missing)
    if info and a.find:
        (out / f"{name}.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
        say_boxes(info)
    if wall or (status and status >= 400):
        print("  WARNING: login wall / bot check / error page: LOOK at the PNG, do not use it if it is not the page")
        return 2
    return 0


def cmd_pdf(a):
    import fitz
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    src = a.src
    if re.match(r"https?://", src):
        data = get(src.split("#")[0], timeout=60)
        doc = fitz.open(stream=data, filetype="pdf")
    else:
        doc = fitz.open(src)
    n = a.page - 1
    if not 0 <= n < doc.page_count:
        print(f"  page {a.page} outside 1..{doc.page_count}"); return 1
    pg = doc[n]
    name = a.name or Path(urllib.parse.urlparse(src).path).stem[:50]
    pix = pg.get_pixmap(matrix=fitz.Matrix(a.zoom, a.zoom), alpha=False)
    f = out / f"{name}_p{a.page}.png"; pix.save(str(f))
    found = {}
    for phrase in a.find or []:
        found[phrase] = [[round(r.x0 * a.zoom), round(r.y0 * a.zoom), round((r.x1 - r.x0) * a.zoom), round((r.y1 - r.y0) * a.zoom)]
                         for r in pg.search_for(phrase)]
    info = {"file": f.name, "page": a.page, "pages": doc.page_count, "size": [pix.width, pix.height], "find": found, "boxes": {k: v or None for k, v in found.items()}}      # "boxes": what the kit's capture() reads, as for a web page
    (out / f"{name}_p{a.page}.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    add_manifest(out, {"file": f.name, "kind": "document", "url": src, "retrieved": now(), "page": a.page,
                       "rights": "page of a public document, shown for commentary with credit"})
    print(f"  {f.name} {pix.width}x{pix.height}; " + "; ".join(f"{k!r}: {len(v)} box(es) {v[:2]}" for k, v in found.items()))
    return 0


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="source.py capture", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    y = sub.add_parser("yt"); y.add_argument("videos", nargs="+"); y.add_argument("--out", required=True)
    p = sub.add_parser("page"); p.add_argument("url"); p.add_argument("--out", required=True); p.add_argument("--name")
    p.add_argument("--full", action="store_true"); p.add_argument("--selector"); p.add_argument("--scroll", type=int, default=0)
    p.add_argument("--width", type=int, default=1920); p.add_argument("--height", type=int, default=1080)
    p.add_argument("--dark", action="store_true"); p.add_argument("--wait", type=int, default=500, metavar="MS", help="so much longer after everything is there")
    p.add_argument("--top", type=int, default=0, metavar="PX", help="with --full: the css row the picture starts at (a page over 16,000 px high is cut)")
    p.add_argument("--images", type=int, default=0, metavar="PX", help="also save the page's own pictures whose short side is >= PX")
    p.add_argument("--scale", type=float, help="device scale factor (2 = sharp 2x screenshots; default 1, 3 with --narrow)")
    p.add_argument("--narrow", action="store_true", help="470 css px wide, scale 3, whole page: for a quote the camera comes close to")
    p.add_argument("--find", action="append", metavar="PHRASE", help="write the boxes of this phrase, line by line; repeat")
    p.add_argument("--hide", action="append", metavar="CSS", help="also hide this; repeat")
    p.add_argument("--raw", action="store_true", help="leave cookie bars and empty advert slots as they are")
    d = sub.add_parser("pdf"); d.add_argument("src"); d.add_argument("--page", type=int, required=True)
    d.add_argument("--out", required=True); d.add_argument("--name"); d.add_argument("--find", action="append")
    d.add_argument("--zoom", type=float, default=2.5)
    a = ap.parse_args(argv)
    return {"yt": cmd_yt, "page": cmd_page, "pdf": cmd_pdf}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
