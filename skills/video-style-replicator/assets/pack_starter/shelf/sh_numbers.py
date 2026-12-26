"""sh_numbers.py - counter, bars, line_chart, timeline, map_push, change"""
from sh_base import *  # noqa: F403
from sh_base import C, KIT, _h, build, camdiv, css, ground, grown, ink, json, look, math, media, p, put, size_of, svgblur, sys, tag, tw  # noqa: F401


def _num(v, dec, sep, pre, suf):
    return f"{pre}{v:,.{dec}f}{suf}".replace(",", "\0").replace("\0", sep)


NJS = """const fmt=(v,o)=>{let s=Math.abs(v).toFixed(o.dec).split('.');s[0]=s[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g,o.sep);return (v<0?'-':'')+o.pre+s.join('.')+o.suf};
/* a number in cells of one width: it does not shake while it runs */
const cells=(el,s)=>{if(el.dataset.s===s)return;el.dataset.s=s;el.innerHTML=[...s].map(c=>'<span style="display:inline-block;text-align:center;'+(/\\d/.test(c)?'width:'+el.dataset.w+'em':'white-space:pre')+'">'+c+'</span>').join('')};
"""


def _cell(role, weight):
    return max(tw(role, 1, d, weight) for d in "0123456789")


def counter(book, sid, a, b, to, start=0, prefix="", suffix="", title="", sub="", at=.2, run=1.6, bg=None, clip_in=0.0, dec=0, ref=("", 0), device="none", look_=None, **meta):
    """One big number that runs up (or down) to its value, with a line above and below.
    When: an amount is the point. Needs: the number with its source, better a real picture of the thing as bg. Not when: two amounts are compared: bars. steps: run it twice with start= in the next shot"""
    L = look("counter", look_, role="title", size=330, weight=None, colour="", title_role="title", title_size=84, title_weight=None, title_track=.04, title_colour="", sub_role="body", sub_size=44, sub_weight=500, sub_colour="", caps=True, gap=30, sep=",", ease="out5",
             bump=.0, room=1640, shadow="", blur=None, light=.35, way="up", px=40, come_s=.4, push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    last, cw = _num(to, dec, L.sep, prefix, suffix), _cell(L.role, L.weight)
    wide = lambda s, z: sum(cw * z if c.isdigit() else tw(L.role, z, c, L.weight) for c in s)
    most = max((last, _num(start, dec, L.sep, prefix, suffix)), key=lambda s: wide(s, 1))
    size = min(L.size, L.size * min(L.room, 1800 / g) / wide(most, L.size))
    up = ink(L.role, "0", L.weight)[0]
    T = title.upper() if L.caps else title
    tup = ink(L.title_role, "H", L.title_weight)[0]
    H = up * size + (tup * L.title_size + L.gap * 1.5 if T else 0) + (.75 * L.sub_size + L.gap * 2 if sub else 0)
    y, inner, parts = 540 - H / 2, "", []

    def row(part, text, role, sz, weight, colour, track, y, u):
        sz2 = min(sz, sz * 1700 / g / max(1, tw(role, sz, text, weight, track)))
        return f'<div data-part="{part}" style="position:absolute;left:0;right:0;top:{y - (.8 - u) * sz2:.1f}px;text-align:center;white-space:pre;{css(role, sz2, colour, weight, track, L.shadow)}">{_h.escape(text)}</div>'
    if T:
        inner += row("title", T, L.title_role, L.title_size, L.title_weight, L.title_colour or C["text"], L.title_track, y, tup)
        parts.append(p("title", max(0, at - .15), L.come_s, L.way, L.px))
        y += tup * L.title_size + L.gap * 1.5
    inner += f'<div data-part="num" data-w="{cw:.4f}" data-a="{at}" data-b="{at + run}" style="position:absolute;left:0;right:0;top:{y - (.8 - up) * size:.1f}px;text-align:center;white-space:pre;{css(L.role, size, L.colour or C["accent"], L.weight, 0, L.shadow)}"></div>'
    y += up * size + L.gap * 2
    parts.append(p("num", at, .25, "fade"))
    if sub:
        inner += row("sub", sub, L.sub_role, L.sub_size, L.sub_weight, L.sub_colour or C["text"], 0, y, .75)
        parts.append(p("sub", at + run * .55, L.come_s, L.way, L.px))
    code = (NJS + f"const FO={json.dumps(dict(dec=dec, sep=L.sep, pre=prefix, suf=suffix))};function more(t){{const f=Math.round(t*fps)/fps,u=ez('{L.ease}',f,{at},{run}),v={start}+({to}-({start}))*u,e=get('num');cells(e,fmt(u>=.9995?{to}:v,FO));"
            f"e.style.transform='scale('+(1+{L.bump}*Math.sin(Math.PI*pct(t,{at + run - .05:.3f},{at + run + .35:.3f}))).toFixed(4)+')'}}")
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, push=L.push, sway=L.sway, wins=wins, code=code, ev=dict(num=at, num_done=round(at + run, 3)), ref=ref, device=device, what="one big number", moves="it runs to its value and stays", meta=meta)


def bars(book, sid, a, b, items, title="", dec=0, prefix="", suffix="", flat_=False, bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """Amounts of the same kind as bars that grow on their word, each with its number; all from zero, on one scale.
    When: 2 to 7 amounts are compared. Needs: items = [(label, value, at[, colour]), ...] with a source; the point of the scene gets the accent colour, the rest stays grey. flat_=True: lying bars, for long labels. Not when: a run over time: line_chart"""
    L = look("bars", look_, role="body", size=40, weight=600, colour="", num_role="title", num_size=72, num_weight=None, num_colour="", title_role="title", title_size=84, title_weight=None, title_colour="", caps=False, bar="#8a8f98", hot="", radius=4, fill=.62, rule="rgba(255,255,255,.35)",
             rule_px=3, grow_s=.8, ease="out", left=200, right=200, top=0, foot=0, sep=",", blur=None, light=.3, push=None, sway=0)
    sec, wins, n = (b - a) / book.fps, [], len(items)
    hi = max(v for _, v, *_ in items)
    hot = max(range(n), key=lambda i: items[i][1])
    top, inner, parts, code = L.top or (250 if title else 150), "", [], ""
    if title:
        T = title.upper() if L.caps else title
        inner += put(L.left, 96, f'<div style="white-space:pre;{css(L.title_role, min(L.title_size, L.title_size * (1920 - 2 * L.left) / tw(L.title_role, L.title_size, T, L.title_weight)), L.title_colour or C["text"], L.title_weight)}">{_h.escape(T)}</div>', "title")
        parts.append(p("title", 0, .4, "up", 30))
    nup, W = ink(L.num_role, "0", L.num_weight)[0], 1920 - L.left - L.right
    fo = json.dumps(dict(dec=dec, sep=L.sep, pre=prefix, suf=suffix))
    if flat_:
        lw = max(tw(L.role, L.size, i[0], L.weight) for i in items) + 40
        nw = max(tw(L.num_role, L.num_size, _num(i[1], dec, L.sep, prefix, suffix), L.num_weight) for i in items) + 40
        step = (1000 - top) / n
        x0, room = L.left + lw, W - lw - nw
        for i, (lab, v, at, *c) in enumerate(items):
            y, h, w, col = top + i * step + step * (1 - L.fill) / 2, step * L.fill, room * v / hi, (c or [(L.hot or C["accent"]) if i == hot else L.bar])[0]
            inner += put(L.left, y + h / 2 - (.8 - .36) * L.size, f'<div style="white-space:pre;width:{lw - 40:.0f}px;text-align:right;{css(L.role, L.size, L.colour or C["text"], L.weight)}">{_h.escape(lab)}</div>', f"lab{i}")
            inner += f'<div data-part="bar{i}" data-a="{at}" data-b="{at + L.grow_s}" style="position:absolute;left:{x0:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;background:{col};border-radius:0 {L.radius}px {L.radius}px 0;clip-path:inset(0 100% 0 0)"></div>'
            inner += f'<div data-part="n{i}" data-w="{_cell(L.num_role, L.num_weight):.4f}" style="position:absolute;left:{x0 + 24:.1f}px;top:{y + h / 2 - (.8 - nup / 2) * L.num_size:.1f}px;white-space:pre;{css(L.num_role, L.num_size, L.num_colour or C["text"], L.num_weight)}"></div>'
            parts += [p(f"lab{i}", max(0, at - .15), .35, "fade"), p(f"n{i}", at, .2, "fade")]
            code += f"{{const u=ez('{L.ease}',Math.round(t*fps)/fps,{at},{L.grow_s});get('bar{i}').style.clipPath='inset(0 '+(100-100*u).toFixed(2)+'% 0 0)';const e=get('n{i}');cells(e,fmt({v}*u,FO));e.style.transform='translateX('+({w:.1f}*u).toFixed(1)+'px)'}}"
        inner += f'<div data-part="axis" style="position:absolute;left:{x0 - L.rule_px:.1f}px;top:{top}px;width:{L.rule_px}px;height:{1000 - top}px;background:{L.rule}"></div>'
    else:
        foot = L.foot or 940
        step = W / n
        bw = step * L.fill
        room = foot - top - 1.35 * L.num_size
        for i, (lab, v, at, *c) in enumerate(items):
            x, h, col = L.left + i * step + (step - bw) / 2, room * v / hi, (c or [(L.hot or C["accent"]) if i == hot else L.bar])[0]
            ls = min(L.size, L.size * (step - 20) / tw(L.role, L.size, lab, L.weight))
            ns = min(L.num_size, L.num_size * (step - 16) / tw(L.num_role, L.num_size, _num(v, dec, L.sep, prefix, suffix), L.num_weight))
            inner += f'<div data-part="bar{i}" data-a="{at}" data-b="{at + L.grow_s}" style="position:absolute;left:{x:.1f}px;top:{foot - h:.1f}px;width:{bw:.1f}px;height:{h:.1f}px;background:{col};border-radius:{L.radius}px {L.radius}px 0 0;clip-path:inset(100% 0 0 0)"></div>'
            inner += f'<div data-part="lab{i}" style="position:absolute;left:{x + bw / 2 - step / 2:.1f}px;width:{step:.1f}px;top:{foot + 26}px;text-align:center;white-space:pre;{css(L.role, ls, L.colour or C["text"], L.weight)}">{_h.escape(lab)}</div>'
            inner += f'<div data-part="n{i}" data-w="{_cell(L.num_role, L.num_weight):.4f}" style="position:absolute;left:{x + bw / 2 - step / 2:.1f}px;width:{step:.1f}px;top:{foot - .8 * ns - .3 * L.num_size:.1f}px;text-align:center;white-space:pre;{css(L.num_role, ns, L.num_colour or C["text"], L.num_weight)}"></div>'
            parts += [p(f"lab{i}", max(0, at - .15), .35, "fade"), p(f"n{i}", at, .2, "fade")]
            code += f"{{const u=ez('{L.ease}',Math.round(t*fps)/fps,{at},{L.grow_s});get('bar{i}').style.clipPath='inset('+(100-100*u).toFixed(2)+'% 0 0 0)';const e=get('n{i}');cells(e,fmt({v}*u,FO));e.style.transform='translateY('+(-{h:.1f}*u).toFixed(1)+'px)'}}"
        inner += f'<div data-part="axis" style="position:absolute;left:{L.left}px;top:{foot}px;width:{W}px;height:{L.rule_px}px;background:{L.rule}"></div>'
    parts.append(dict(p("axis", 0, .5), **{"from": "bottom" if flat_ else "left"}))
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, push=L.push, sway=L.sway, wins=wins, code=f"{NJS}const FO={fo};function more(t){{{code}}}", ev={f"bar{i}": it[2] for i, it in enumerate(items)}, ref=ref, device=device,
                 what="bars from zero with their numbers", moves="each grows on its word, its number runs with it", meta=meta)


def line_chart(book, sid, a, b, points, title="", at=.3, run=2.6, marks=(), xlabels=(), ylines=(), dec=0, prefix="", suffix="", bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """A line that draws itself from left to right, one clean stroke, with a dot at its head and numbers at its peaks.
    When: something rises or falls over time. Needs: points = [(x, y), ...] of a real source, x as a number; xlabels = [(x, "2013"), ...], ylines = [(y, "10k"), ...], marks = [(x, "12,609"[, second]), ...] = points that get a dot and their number as the line passes; with a second the line is there at that moment and waits (look hold) before it goes on. Not when: fewer than 4 points: bars"""
    L = look("line_chart", look_, colour="", px=9, glow="", area=.16, dot=15, role="body", size=36, weight=500, label_colour="", mark_role="title", mark_size=72, mark_weight=None, mark_colour="", title_role="title", title_size=88, title_weight=None, title_colour="", title_align="left", caps=False, hold=.5, grid="rgba(255,255,255,.16)",
             grid_px=2, box=(250, 270, 1690, 900), ease="soft", zero=True, follow=1.0, blur=None, light=.25, push=None, sway=0)
    sec, wins, col = (b - a) / book.fps, [], L.colour or C["accent"]
    x0, y0, x1, y1 = L.box
    X, Y = [q[0] for q in points], [q[1] for q in points]
    lo, hi = 0 if L.zero and min(Y) >= 0 else min(Y), max([v for v, _ in ylines] + [max(Y) * (1 if ylines else 1.12)])
    fx, fy = (lambda v: x0 + (x1 - x0) * (v - X[0]) / (X[-1] - X[0])), (lambda v: y1 - (y1 - y0) * (v - lo) / (hi - lo))
    pts = [[round(fx(x), 2), round(fy(y), 2)] for x, y in points]
    inner, parts = "", []
    lc = L.label_colour or C["text"]
    if title:
        T = title.upper() if L.caps else title
        inner += put(x0, 92, f'<div style="white-space:pre;width:{x1 - x0}px;text-align:{L.title_align};{css(L.title_role, min(L.title_size, L.title_size * (x1 - x0) / tw(L.title_role, L.title_size, T, L.title_weight)), L.title_colour or C["text"], L.title_weight)}">{_h.escape(T)}</div>', "title")
        parts.append(p("title", 0, .4, "up", 30))
    rows = list(ylines) or [(lo + (hi - lo) * k / 4, "") for k in range(5)]
    for i, (v, s) in enumerate(rows):
        inner += f'<div data-part="gr{i}" style="position:absolute;left:{x0}px;top:{fy(v) - L.grid_px / 2:.1f}px;width:{x1 - x0}px;height:{L.grid_px}px;background:{L.grid}"></div>'
        parts.append(dict(p(f"gr{i}", 0, .6), **{"from": "left"}))
        if s:
            inner += f'<div style="position:absolute;right:{1920 - x0 + 24}px;top:{fy(v) - (.8 - .36) * L.size:.1f}px;white-space:pre;{css(L.role, L.size, lc, L.weight)}">{_h.escape(s)}</div>'
    for x, s in xlabels:
        inner += put(fx(x) - 200, y1 + 26, f'<div style="width:400px;text-align:center;white-space:pre;{css(L.role, L.size, lc, L.weight)}">{_h.escape(s)}</div>')
    glow = f"filter:drop-shadow(0 0 {2 * L.px}px {L.glow});" if L.glow else ""
    inner += (f'<svg viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:1920px;height:1080px;overflow:visible"><polygon data-part="area" points="" fill="{col}" opacity="{L.area}"/>'
              f'<polyline data-part="line" data-a="{at}" data-b="{at + run}" points="" fill="none" stroke="{col}" stroke-width="{L.px}" stroke-linejoin="round" stroke-linecap="round" style="{glow}"/><circle data-part="head" r="{L.dot}" fill="{col}" style="{glow}"/></svg>')
    code, ev = "", dict(line=at, line_done=round(at + run, 3))
    mup = ink(L.mark_role, "0", L.mark_weight)[0]
    legs, t_, x_ = [], at, x0                                 # the way of the head: [start, length, from x, to x], one leg unless a mark has its own second
    for x, _, *when in marks:
        if when:
            legs.append([round(t_, 3), round(max(.1, when[0] - t_), 3), x_, fx(x)])
            t_, x_ = when[0] + L.hold, fx(x)
    legs.append([round(t_, 3), round(max(.2, at + run - t_), 3), x_, x1])
    free = lambda xa, xb, ya, yb: not any(ya - 8 < _at(pts, xa + (xb - xa) * j / 24) < yb + 8 for j in range(25) if x0 <= xa + (xb - xa) * j / 24 <= x1)

    def spot(px, py, w, hh):
        """where the number of a point stands: beside it, above, under or left of it, clear of the line, of its dot and of the grid; None when there is no such place"""
        cx, d = min(max(60, px - w / 2), 1860 - w), L.dot + 10
        for lx, ly in [(px + 34, py - hh / 2)] * (px + 34 + w < 1860) + [(cx, py - L.dot - 22 - hh), (cx, py + L.dot + 22), (px - 34 - w, py - hh / 2)]:
            near = [ly] + [q for v, _ in rows for q in (fy(v) + 12, fy(v) - hh - 12) if abs(q - ly) < hh]
            for y in sorted(near, key=lambda q: abs(q - ly)):
                dot = lx < px + d and lx + w > px - d and y < py + d and y + hh > py - d
                if free(lx, lx + w, y, y + hh) and not dot and all(abs(y + hh / 2 - fy(v)) >= hh / 2 + 8 for v, _ in rows):
                    return lx, y
        return None

    at_ = [pts[min(range(len(X)), key=lambda j: abs(X[j] - m[0]))] for m in marks]
    for ms in [L.mark_size * k / 20 for k in range(20, 12, -1)]:                   # all numbers a little smaller before one of them touches something
        spots = [spot(*q, tw(L.mark_role, ms, m[1], L.mark_weight), ms * mup) for q, m in zip(at_, marks)]
        if all(spots):
            break
    else:
        ms = L.mark_size
        print(f"LOOK {sid}: no clear place for every number of the line: fewer marks, fewer ylines, or look mark_size")
    for i, (x, s, *_) in enumerate(marks):
        px, py = at_[i]
        w = tw(L.mark_role, ms, s, L.mark_weight)
        lx, ly = spots[i] or (min(max(60, px - w / 2), 1860 - w), py - L.dot - 22 - ms * mup)
        inner += f'<div data-part="dot{i}" style="position:absolute;left:{px - L.dot:.1f}px;top:{py - L.dot:.1f}px;width:{2 * L.dot}px;height:{2 * L.dot}px;border-radius:50%;background:{col}"></div>'
        inner += put(lx, ly - (.8 - mup) * ms, f'<div style="white-space:pre;{css(L.mark_role, ms, L.mark_colour or C["text"], L.mark_weight)}">{_h.escape(s)}</div>', f"mk{i}")
        leg = next(q for q in legs if q[2] <= px <= q[3] + .01)
        when = leg[0] + leg[1] * _back(L.ease, (px - leg[2]) / max(1e-6, leg[3] - leg[2]))
        ev[f"mk{i}"] = when
        parts += [p(f"dot{i}", when, .2, "scale"), p(f"mk{i}", when, .3, "fade")]
    code = (f"const PT={json.dumps(pts)};function more(t){{const q=[];let h=PT[0],x={x0};for(const g of {json.dumps(legs)})if(t>=g[0])x=g[2]+(g[3]-g[2])*ez('{L.ease}',t,g[0],g[1]);for(let i=0;i<PT.length;i++){{if(PT[i][0]<=x){{q.push(PT[i]);h=PT[i]}}else{{const a=PT[i-1]||PT[0],b=PT[i],k=(x-a[0])/(b[0]-a[0]);h=[x,a[1]+(b[1]-a[1])*k];q.push(h);break}}}}"
            f"const s=q.map(v=>v[0].toFixed(2)+','+v[1].toFixed(2)).join(' ');get('line').setAttribute('points',s);get('area').setAttribute('points',{x0}+',{y1} '+s+' '+h[0].toFixed(2)+',{y1}');const c=get('head');c.setAttribute('cx',h[0].toFixed(2));c.setAttribute('cy',h[1].toFixed(2));"
            f"const on=t>={at}?1:0;for(const n of ['line','head'])get(n).style.opacity=on}}")
    z = 1 + .16 * L.follow
    cam = [(-.2, 960 - 130 * L.follow, 560, dict(s=z, at=(960, 560))), (at + run + .3, 960, 540, dict(s=1.0, at=(960, 540)))] if L.follow else None
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, cam=cam, push=L.push if not L.follow else .004, sway=L.sway, wins=wins, code=code, ev=ev, ref=ref, device=device, what="a line chart with its peaks", moves="the line draws itself in one stroke, the numbers come as it passes", meta=meta)


def _at(pts, x):
    """y of the line at x"""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if xa <= x <= xb:
            return ya + (yb - ya) * (x - xa) / (xb - xa)
    return -999


def _back(ease, u):
    """the time (0..1) at which an ease has reached u"""
    f = dict(lin=lambda x: x, soft=lambda x: x * x * (3 - 2 * x), out=lambda x: 1 - (1 - x) ** 3, out5=lambda x: 1 - (1 - x) ** 5, inout=lambda x: 4 * x ** 3 if x < .5 else 1 - (2 - 2 * x) ** 3 / 2).get(ease)
    lo, hi = 0.0, 1.0
    if not f:
        sys.exit(f"ease {ease!r} is not for a line: lin, soft, out, out5, inout")
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) < u else (lo, m)
    return lo


def timeline(book, sid, a, b, stops, bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """Dates on one line; the camera travels from one to the next, the line grows ahead of it and ends exactly on each dot.
    When: 2 to 6 dates of one story. Needs: stops = [(date, text, at[, picture or clip]), ...], best with a real picture for each. Not when: only one date: title_over"""
    L = look("timeline", look_, gap=900, y=0, line_px=6, line="", back="rgba(255,255,255,.22)", dot=17, date_role="title", date_size=120, date_weight=None, date_colour="", role="body", size=42, weight=500, colour="", travel=.75, pic=(560, 315), border=0, border_colour="#ffffff", radius=None, dim=.35,
             blur=None, light=.3, ease="inout", push=.008, room=640, shadow=None)
    sec, wins, n = (b - a) / book.fps, [], len(stops)
    pics = any(len(s) > 3 for s in stops)
    Y = L.y or (690 if pics else 560)
    x = [960 + i * L.gap for i in range(n)]
    acc = L.line or C["accent"]
    far = x[-1] + 960
    o = f'<div style="position:absolute;left:{x[0]}px;top:{Y - L.line_px / 2}px;width:{x[-1] - x[0]:.0f}px;height:{L.line_px}px;background:{L.back}"></div><div data-part="run" style="position:absolute;left:{x[0]}px;top:{Y - L.line_px / 2}px;width:{x[-1] - x[0]:.0f}px;height:{L.line_px}px;background:{acc};transform-origin:0 50%"></div>'
    parts, go = [], []
    for i, (date, text, at, *pic) in enumerate(stops):
        ds = min(L.date_size, L.date_size * L.room / tw(L.date_role, L.date_size, date, L.date_weight))
        up = ink(L.date_role, "H", L.date_weight)[0]
        t = say_block(text, L, L.room)
        dy = Y + 50
        it = (f'<div data-part="d{i}" style="position:absolute;left:{x[i] - 600}px;top:{dy:.0f}px;width:1200px;text-align:center"><div style="white-space:pre;margin-top:{-(.8 - up) * ds:.1f}px;{css(L.date_role, ds, L.date_colour or C["text"], L.date_weight)}">{_h.escape(date)}</div>'
              f'<div style="margin-top:{.22 * ds:.0f}px;{css(L.role, L.size, L.colour or C["text"], L.weight, 0, "", 1.25)}">{t[0]}</div></div>')
        o += f'<div data-part="w{i}" style="position:absolute;inset:0">{it}'
        if pic:
            w, h = L.pic
            t_ = max(0, at - L.travel - .1) if i else 0                             # a clip runs from the moment it is seen until the camera has left it
            r, sh = KIT["card"]["radius"] if L.radius is None else L.radius, KIT["card"]["shadow"] if L.shadow is None else L.shadow
            o += (f'<div data-part="pc{i}" style="position:absolute;left:{x[i] - w / 2 - L.border:.0f}px;top:{Y - 56 - h - 2 * L.border:.0f}px;width:{w + 2 * L.border}px;height:{h + 2 * L.border}px;border-radius:{r}px;overflow:hidden;box-shadow:{sh};{f"border:{L.border}px solid {L.border_colour}" if L.border else ""}">'
                  f'{media(book, f"m{i}", pic[0], wins, (min(sec, stops[i + 1][2] + .3) if i + 1 < n else sec) - t_, 0, t_)}</div>')
            if not i:
                parts.append(p("pc0", 0, .5, "up", 50))
        o += "</div>"
        o += f'<div data-part="o{i}" style="position:absolute;left:{x[i] - L.dot}px;top:{Y - L.dot}px;width:{2 * L.dot}px;height:{2 * L.dot}px;border-radius:50%;background:{acc}"></div>'
        parts += [p(f"o{i}", at if i else 0, .25, "scale")] + ([] if i else [p("d0", 0, .4, "up", 34)])       # the next dates are there already: the camera comes to them
        go.append((max(0, at - L.travel + .1) if i else 0, at + .1 if i else 0))
    if L.room > L.gap - 60:
        print(f"LOOK {sid}: room {L.room} is wider than the distance of two dates ({L.gap}): their texts could touch")
    code = (f"const GO={json.dumps(go)};function more(t){{let k=0;for(let i=1;i<GO.length;i++)k+=ez('{L.ease}',t,GO[i][0],GO[i][1]-GO[i][0]);const cx={x[0]}+{L.gap}*k,z=Math.exp({L.push}*t);let r=0;for(let i=1;i<GO.length;i++)r+=ez('{L.ease}',t,GO[i][0]-.06,GO[i][1]-GO[i][0]-.04);"
            f"get('band').style.transform='translate('+(960-cx*z).toFixed(2)+'px,'+(540-540*z).toFixed(2)+'px) scale('+z.toFixed(5)+')';get('run').style.transform='scaleX('+(GO.length>1?r/(GO.length-1):1).toFixed(5)+')';"
            f"for(let i=0;i<GO.length;i++){{const d=Math.abs({x[0]}+{L.gap}*i-cx);get('w'+i).style.opacity=((1-{1 - L.dim:.2f}*mid(d,{L.gap * .3:.0f},{L.gap * .8:.0f}))*(1-mid(d,{960 - L.room / 2 - 60:.0f},{max(960 - L.room / 2 + 40, 0):.0f}))).toFixed(3)}}}}")
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + f'<div data-part="band" style="position:absolute;left:0;top:0;width:{far}px;height:1080px;transform-origin:0 0">{o}</div>', parts, wins=wins, code=code, ev={f"stop{i}": s[2] for i, s in enumerate(stops)}, ref=ref, device=device,
                 what="dates on one line", moves="the camera travels along the line, each date comes as the line reaches its dot", meta=meta)


def say_block(text, L, room):
    from sh_base import wrap
    T = wrap(L.role, L.size, text, room, L.weight)
    return "<br>".join(_h.escape(s) for s in T), len(T) * 1.25 * L.size


def map_push(book, sid, a, b, img, pins, wide=None, route=False, ref=("", 0), device="none", look_=None, **meta):
    """A real map; the camera goes in to a place, its pin lands and its name is uncovered; with several places it travels on, along a line when route=True.
    When: a place or a way matters. Needs: a sharp map picture (4000 px wide or more for a close look), pins = [(x, y, name, at[, zoom]), ...] in px of the picture; wide = (x, y, width) = the part seen first. Not when: footage of the place would say more"""
    L = look("map_push", look_, zoom=1.0, travel=1.5, pin="", dot=16, ring=74, ring_s=.9, role="title", size=64, weight=None, track=.01, caps=True, tag_bg="#ffffff", tag_colour="", pad=(.36, .26), radius=0, side="right", off=34, line_px=7, line_dash="", dark=0.0, desat=0.0, ease="inout", drift=.02, light=1.0)
    sec, wins, n = (b - a) / book.fps, [], len(pins)
    W, H, _ = size_of(book, img)
    wx, wy, ww = wide or (W / 2, H / 2, min(W, H * 16 / 9))
    zs = [q[4] if len(q) > 4 else L.zoom for q in pins]
    K = [[-1, wx, wy, 1920 / ww]]
    for i, (x, y, name, at, *_) in enumerate(pins):
        t0 = max(K[-1][0] + .1, at - L.travel)
        K += [[t0, *K[-1][1:]], [at, x, y, zs[i]]]
    acc, inner, parts, code = L.pin or C["accent"], "", [], ""
    if route and n > 1:
        d = " ".join(f"{'M' if i == 0 else 'L'}{q[0]} {q[1]}" for i, q in enumerate(pins))
        inner += f'<svg data-part="way" viewBox="0 0 {W} {H}" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;overflow:visible"><path d="{d}" fill="none" stroke="{acc}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
        seg = [math.dist(pins[i][:2], pins[i + 1][:2]) for i in range(n - 1)]
        tot = sum(seg)
        code += ("{let L_=0;" + "".join(f"L_+={seg[i]:.2f}*ez('{L.ease}',t,{max(pins[i][3] + .3, pins[i + 1][3] - L.travel):.3f},{pins[i + 1][3] - max(pins[i][3] + .3, pins[i + 1][3] - L.travel):.3f});" for i in range(n - 1))
                 + f"const e=get('way').firstChild;e.setAttribute('stroke-width',({L.line_px}/v[2]).toFixed(2));e.setAttribute('stroke-dasharray',L_.toFixed(2)+' {2 * tot:.1f}');e.style.opacity=L_>0?1:0}}")
    over = ""
    for i, (x, y, name, at, *_) in enumerate(pins):
        T = name.upper() if L.caps else name
        g = tag(f"tag{i}", T, L.role, L.size, L.tag_bg, L.tag_colour, L.pad, L.radius, L.weight, L.track)
        side = L.side if isinstance(L.side, str) else L.side[i]
        lx, ly = {"right": (L.dot + L.off, -g.h / 2), "left": (-L.dot - L.off - g.w, -g.h / 2), "top": (-g.w / 2, -L.dot - L.off - g.h), "bottom": (-g.w / 2, L.dot + L.off)}[side]
        over += (f'<div data-part="at{i}" style="position:absolute;left:0;top:0;width:0;height:0"><div data-part="ring{i}" style="position:absolute;left:{-L.ring}px;top:{-L.ring}px;width:{2 * L.ring}px;height:{2 * L.ring}px;border-radius:50%;border:{max(3, L.line_px * .7):.0f}px solid {acc}"></div>'
                 f'<div data-part="pin{i}" style="position:absolute;left:{-L.dot}px;top:{-L.dot}px;width:{2 * L.dot}px;height:{2 * L.dot}px;border-radius:50%;background:{acc};box-shadow:0 0 0 5px #fff,0 6px 16px rgba(0,0,0,.45)"></div>{put(lx, ly, g.html)}</div>')
        parts += [p(f"pin{i}", at - .1, .3, "scale"), dict(p(f"tag{i}", at + .2, .4), **{"from": "right" if side == "left" else "left"})]
        code += (f"{{const e=get('at{i}'),r=get('ring{i}'),u=ez('out',t,{at},{L.ring_s}),X=({x}-v[0])*v[2]+960,Y=({y}-v[1])*v[2]+540;e.style.transform='translate('+X.toFixed(2)+'px,'+Y.toFixed(2)+'px)';r.style.transform='scale('+(.15+.85*u).toFixed(3)+')';r.style.opacity=t<{at}?0:(1-u).toFixed(3);"
                 f"e.style.opacity=X-{max(0, -lx) + 20:.0f}<0||X+{max(0, lx + g.w) + 20:.0f}>1920||Y<40||Y>1040?0:1}}")
    f = f"filter:brightness({L.light}) saturate({1 - L.desat});" if L.light != 1 or L.desat else ""
    media(book, "x", img, [], 0)
    body = f'<div style="position:absolute;inset:0;background:#000"></div><div data-part="map" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform-origin:0 0;{f}"><img src="assets/{Path_name(img)}" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px">{inner}</div>{over}'
    code = (f"const MK={json.dumps(K)};function more(t){{let i=0;while(i<MK.length-2&&t>=MK[i+1][0])i++;const a=MK[i],b=MK[i+1],u=ez('{L.ease}',t,a[0],b[0]-a[0]);const z=Math.exp(Math.log(a[3])+(Math.log(b[3])-Math.log(a[3]))*u),"
            "q=Math.abs(b[3]-a[3])<1e-6?u:(1/a[3]-1/z)/(1/a[3]-1/b[3]);const v=[a[1]+(b[1]-a[1])*q,a[2]+(b[2]-a[2])*q,z*Math.exp(" + str(L.drift) + "*t)];"
            f"const hx=960/v[2],hy=540/v[2];v[0]=Math.min(Math.max(v[0],hx),{W}-hx);v[1]=Math.min(Math.max(v[1],hy),{H}-hy);"
            f"get('map').style.transform='translate('+(960-v[0]*v[2]).toFixed(2)+'px,'+(540-v[1]*v[2]).toFixed(2)+'px) scale('+v[2].toFixed(5)+')';{code}}}")
    return build(book, sid, a, b, body, parts, wins=wins, code=code, ev={f"place{i}": q[3] for i, q in enumerate(pins)}, ref=ref, device=device, what="a real map with a pin and a name", moves="the camera goes in to the place, the pin lands, the name is uncovered", meta=meta)


def Path_name(f):
    return f.replace("\\", "/").split("/")[-1]


def change(book, sid, a, b, old, new, at=None, old_in=0.0, new_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """From one picture or clip to the next with ONE camera move that both of them make, with true motion blur along the way.
    When: two pictures inside one scene (a place, then the next; before, after). Needs: two sharp full-frame pictures or clips. Between two shots of a film use arrive="whip l" in the later shot instead: it does the same with whole scenes. Not when: the channel cuts there"""
    L = look("change", look_, way="left", frames=10, ease="inout", blur=.5, push=.02, zoom=1.7)
    sec, wins = (b - a) / book.fps, []
    at = sec / 2 if at is None else at
    d = L.frames / 30
    n = round((at + d / 2) * book.fps + 2) / book.fps
    s0 = max(0, math.floor((at - d / 2) * book.fps - 1) / book.fps)
    body = (svgblur("mbx") + f'<div data-part="mb" style="position:absolute;inset:0;background:#000"><div data-part="A" style="position:absolute;inset:0;overflow:hidden"><div data-part="a" style="position:absolute;inset:0">{media(book, "va", old, wins, min(sec, n), old_in)}</div></div>'
            f'<div data-part="B" style="position:absolute;inset:0;overflow:hidden"><div data-part="b" style="position:absolute;inset:0">{media(book, "vb", new, wins, sec - s0, new_in, s0)}</div></div></div>')
    head = f"const AT={at - d / 2:.4f},D={d:.4f},Q=x=>ez('{L.ease}',x,AT,D);function more(t){{const u=Q(t),h=.5/fps,v=(Q(t+h)-Q(t-h)),A=get('A'),B=get('B'),m=get('mb'),g=root.querySelector('#mbx feGaussianBlur');get('a').style.transform='scale('+Math.exp({L.push}*t).toFixed(5)+')';get('b').style.transform='scale('+Math.exp({L.push}*(t-AT)).toFixed(5)+')';"
    if L.way in ("left", "right", "up", "down"):
        ax, size, sg = ("X", 1920, 1) if L.way in ("left", "right") else ("Y", 1080, 1)
        sg = 1 if L.way in ("left", "up") else -1
        code = head + (f"A.style.transform='translate{ax}('+(-{sg * size}*u).toFixed(1)+'px)';B.style.transform='translate{ax}('+({sg * (size - 1)}*(1-u)).toFixed(1)+'px)';A.style.visibility=u<1?'visible':'hidden';B.style.visibility=u>0?'visible':'hidden';"
                       f"const k={size}*v*{L.blur}*.5;if(g)g.setAttribute('stdDeviation',{'k.toFixed(1)+' + repr(' 0') if ax == 'X' else repr('0 ') + '+k.toFixed(1)'});m.style.filter=k>.6?'url(#mbx)':'none'}}")
    elif L.way == "in":                                       # the lens flies into the old picture and is in the new one
        code = head + (f"const z=Math.exp(Math.log({L.zoom})*Math.min(1,2*u)),y=Math.exp(-Math.log({L.zoom})*Math.max(0,2-2*u));A.style.transform='scale('+z.toFixed(4)+')';B.style.transform='scale('+Math.max(y,.0).toFixed(4)+')';const s=u<.5;A.style.visibility=s?'visible':'hidden';"
                       f"B.style.visibility=s?'hidden':'visible';B.style.transform='scale('+(1+({L.zoom}-1)*Math.pow(Math.max(0,2-2*u),2)*.6).toFixed(4)+')';const k=60*v*{L.blur}*4;m.style.filter=k>.6?'blur('+Math.min(16,k).toFixed(1)+'px)':'none'}}")
    else:
        sys.exit("change: way = left, right, up, down or in")
    return build(book, sid, a, b, body, [], wins=wins, code=code, ev=dict(change=at), ref=ref, device=device, what="one picture, then the next, in one camera move", moves="both fly the same way with motion blur, no frame shows two readable pictures", meta=meta, kind="broll", role="footage")
