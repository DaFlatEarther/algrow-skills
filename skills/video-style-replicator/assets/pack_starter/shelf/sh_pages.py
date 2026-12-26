"""sh_pages.py - page_scroll, post_card, post_wall (a single passage of a page: page_marked in common.py)"""
from sh_base import *  # noqa: F403
from sh_base import C, ICON, KIT, MARK, PACK, Image, Path, json, sys, _h, build, camdiv, capture, column, css, face, flat, ground, grown, keys, look, media, p, page, put, say, tw  # noqa: F401


def page_scroll(book, sid, a, b, file, stops, start=None, crop=None, ref=("", 0), device="none", look_=None, **meta):
    """A real page: first its headline, marked, then the camera glides down to a sentence, marked too; what is not read stays out of focus.
    When: an article is quoted: who writes it, then the words. Needs: its capture (source.py capture --find) and stops = [("words of the page" or boxes in px, t0, t1[, colour]), ...] in the order of the page.
    crop = (x0, y0, x1, y1) = the part of the capture that is the article, without the menus of the site; stops stay in px of the whole capture.
    start = (x, y, width) of the page that fills the frame first (default: round the first stop, wider). Not when: one passage is enough: page_marked"""
    L = look("page_scroll", look_, bg="#ffffff", line_px=0, least_px=54, closest=1.25, widest=1660, open_zoom=.72, land=.15, y_first=430, y_next=600, tilt=0.0, blur=None, mark="", letters="", push=.006, sway=.35, soft_first=True, glide_s=1.5)
    first = stops[0][0]
    f_ = next((q for q in (Path(file), Path(book.pr) / "assets" / file, PACK / file) if q.is_file()), None) or sys.exit(f"{file}: no such capture")
    if crop:
        ox, oy = crop[:2]
        q = Path(book.pr) / "assets" / f"{f_.stem}_part{ox}_{oy}.png"
        q.parent.mkdir(parents=True, exist_ok=True)
        if not q.exists():
            with Image.open(f_) as im:
                im.convert("RGB").crop(crop).save(q)
        if f_.with_suffix(".json").is_file():
            d = json.loads(f_.with_suffix(".json").read_text(encoding="utf-8"))
            q.with_suffix(".json").write_text(json.dumps(dict(page=d.get("page"), boxes={k: [[x - ox, y - oy, w, h] for x, y, w, h in v] for k, v in (d.get("boxes") or d.get("boxes_px") or {}).items() if v})), encoding="utf-8")
        mv = lambda w: w if isinstance(w, str) else [(c[0] - ox, c[1] - oy, c[2] - ox, c[3] - oy) for c in ([w] if isinstance(w[0], (int, float)) else w)]
        stops = [(mv(x[0]), *x[1:]) for x in stops]
        start, first, file, f_ = start and (start[0] - ox, start[1] - oy, start[2]), stops[0][0], q.name, q
    with Image.open(f_) as im:
        long_ = im.height > 8000                               # no browser shows a longer picture sharp: 7800 px round the first stop
        if long_ and not isinstance(first, str):               # stops given as boxes: the upper 7800 px
            f_ = Path(book.pr) / "assets" / f"{f_.stem}_top.png"
            f_.parent.mkdir(parents=True, exist_ok=True)
            if not f_.exists():
                im.convert("RGB").crop((0, 0, im.width, 7800)).save(f_)
            file, long_ = f_.name, False
    P = capture(book, file, near=first if isinstance(first, str) else None, tall=7800 if long_ else 99999)
    box = [(min(q[0] for q in Q), min(q[1] for q in Q), max(q[2] for q in Q), max(q[3] for q in Q), Q[0][3] - Q[0][1]) for Q in (P.lines(s[0]) for s in stops)]
    g, sec, K, foc, want = grown(book, a, b), (b - a) / book.fps, [], [], L.line_px or KIT["page"]["line_px"]
    Z = [min(L.widest / g / (x1 - x0), want / h, 860 / (y1 - y0)) for x0, y0, x1, y1, h in box]
    cols = [column(book, P, P.lines(s[0])) for s in stops]                  # the whole lines in which the marked words stand: none of them begins outside the frame
    for n, (c0, c1) in enumerate(cols):
        whole = 1740 / g / (c1 - c0)
        if whole < Z[n] and whole * box[n][4] >= L.least_px:
            Z[n] = whole
    Z = [max(min(z, L.closest * Z[0]), min(z, L.least_px / q[4])) for z, q in zip(Z, box)]       # no big jump, but always readable
    for n, ((x0, y0, x1, y1, h), z, s) in enumerate(zip(box, Z, stops)):
        c0, c1 = cols[n]
        cx = (c0 + c1) / 2 if (c1 - c0) * z <= 1800 else max(min(c0 - 80 / z + 960 / z, x0 + 960 / z - 80 / z), x1 + 100 / z - 960 / z)
        cy = (y0 + y1) / 2
        ay, sgn = L.y_first if n == 0 else L.y_next, 1 if n % 2 else -1
        if n == 0:
            if start:
                K.append((-.4, start[0] + start[2] / 2, start[1] + start[2] * .28, dict(s=1920 / start[2])))
            else:
                z0 = z * L.open_zoom
                K.append((-.4, cx, cy + 60 / z0, dict(s=z0, at=(960, ay + 40), ry=-L.tilt)))
            K.append((max(.5, s[1] - L.land), cx, cy, dict(s=z, at=(960, ay), ry=-.4 * L.tilt)))
        else:
            t1 = max(K[-1][0] + .3, s[1] - L.land)
            t0 = max(K[-1][0] + .05, stops[n - 1][2] + .1, t1 - L.glide_s)
            if t0 < t1 - .2:
                q = K[-1]
                K.append((t0, q[1], q[2] + 10 / z, dict(s=q[3]["s"] * 1.006, at=q[3]["at"])))
            K.append((max(t1, K[-1][0] + .25), cx, cy, dict(s=z, at=(960, ay), ry=sgn * L.tilt)))
        foc.append((s[0], -9 if n == 0 else K[-1][0] - .55, None))
    if K[-1][0] < sec - .2:
        q = K[-1]
        K.append((sec + .3, q[1], q[2] + 14 / q[3]["s"], dict(s=q[3]["s"] * 1.012, at=q[3]["at"])))
    body = flat(L.bg) + page(book, "cam", P, [tuple(s) for s in stops], foc if L.soft_first else foc[1:] + [(first, -9, None)], zoom=min(Z), colour=L.mark or None, letters=L.letters or None)
    return build(book, sid, a, b, body, [], cam=K, push=L.push, sway=L.sway, ev={f"mark{n}": s[1] for n, s in enumerate(stops)}, ref=ref, device=device, what="a real page, the headline and then a sentence marked",
                 moves="the camera comes to the headline, then glides down to the sentence", meta=meta, role="cards")


def _post(book, L, name, handle, date, text, av, stats, hits, typed, w, sid, i=0, cps=26):
    """one post -> (html, height, say)"""
    P, d = L.pad, L.av
    x = P + (d + .28 * d if L.side else 0)                       # the text stands under the name (side) or under the avatar
    room = w - x - P
    s = say(text, L.role, L.size, room, 760, L.ink, L.lh, "left", L.weight, 0, False, hits=hits, mark=L.mark or None, letters=L.letters or None, line=.07, cps=cps, still=typed is None,
            **(dict(on=typed[0], end=typed[1]) if typed and isinstance(text, str) else {}))
    ns = L.name_size
    o = f'<div style="position:absolute;left:{P}px;top:{P}px;width:{d}px;height:{d}px">{face(book, av, d)}</div>' if d else ""
    nx = P + (1.28 * d if d else 0)
    two = handle and not L.one_line
    ny = P + (0 if L.side else d / 2 - (1.05 * ns if two else .5 * ns))
    o += put(nx, ny, f'<div style="white-space:pre;{css(L.role, ns, L.ink, 700)}">{_h.escape(name)}</div>')
    if handle:
        hx, hy = (nx, ny + 1.18 * ns) if two else (nx + tw(L.role, ns, name, 700) + .4 * ns, ny + .08 * ns)
        o += put(hx, hy, f'<div style="white-space:pre;{css(L.role, .92 * ns, L.grey, 400)}">{_h.escape(handle)}</div>')
    y = P + (1.5 * ns if L.side and not two else 2.6 * ns if L.side else max(d, 2.2 * ns) + .5 * ns)
    o += put(x, y, s.html, f"post{i}")
    y += s.h
    if date:
        o += put(x, y + .5 * ns, f'<div style="white-space:pre;{css(L.role, .84 * ns, L.grey, 400)}">{_h.escape(date)}</div>')
        y += 1.5 * ns
    if L.icons and stats is not None:
        if L.rules:
            o += f'<div style="position:absolute;left:{x}px;right:{P}px;top:{y + .42 * ns:.0f}px;height:2px;background:{L.rule}"></div>'
        y += .85 * ns
        ic, step = L.icon or ns, room / len(ICON)
        for n, (k, dd) in enumerate(ICON.items()):
            o += f'<svg viewBox="0 0 24 24" style="position:absolute;left:{x + n * step:.0f}px;top:{y:.0f}px;width:{ic}px;height:{ic}px"><path fill="{L.grey}" d="{dd}"/></svg>'
            if stats.get(k):
                o += put(x + n * step + 1.25 * ic, y + ic / 2 - .52 * .8 * ns, f'<div style="white-space:pre;{css(L.role, .8 * ns, L.grey, 400)}">{_h.escape(str(stats[k]))}</div>')
        y += ic
    head = nx + max(tw(L.role, ns, name, 700) + (.4 * ns + tw(L.role, .92 * ns, handle, 400) if handle and not two else 0), tw(L.role, .92 * ns, handle or "", 400) if two else 0) + P
    return o, y + P, s, max(head, x + s.w + P)


POST = dict(role="body", w=1300, size=62, weight=400, lh=1.32, name_size=44, av=112, pad=56, side=False, one_line=False, bg="#ffffff", ink="#0f1419", grey="#5b6a76", rule="rgba(120,140,155,.35)", rules=True, icons=True, icon=0, mark="", letters="", radius=None, edge="", shadow=None)


def post_card(book, sid, a, b, name, text, handle="", date="", av=None, stats=None, hits=None, typed=None, bg=None, clip_in=0.0, on=.15, ref=("", 0), device="none", look_=None, **meta):
    """A real post, comment or review: person, words, date. The words are written on the voice (typed=(t0, t1), or text as [(word, second)]) or stand there and are marked (hits).
    When: a real post is read out. Needs: its exact words, name, date, avatar; bg = clip or picture that goes out of focus behind it, or a colour. Not when: the post is not real or longer than 5 lines.
    Dark: look bg="#17232f", ink="#fff", grey="#8b98a5". Full frame instead of a card: look w=1700, bg="none" """
    L = look("post_card", look_, **POST, way="up", px=110, come_s=.6, come_blur=0, ease="out", blur=22, light=.5, soft_s=.5, push=None, sway=0, turn=0.0, ground="")
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    if not isinstance(text, str) and typed is None:
        typed = (text[0][1], None)
    w = min(L.w, 1800 / g)
    o, h, s, need = _post(book, L, name, handle, date, text, av, stats, hits, typed, w, sid)
    if L.bg != "none" and need < .94 * w and "w" not in {**KIT.get("shelf", {}).get("post_card", {}), **(look_ or {})}:                     # a short post gets a narrower card, no empty right half; a width that was measured stays
        w = max(need, .55 * w)
        o, h, s, _ = _post(book, L, name, handle, date, text, av, stats, hits, typed, w, sid)
    if h > 1000 / g:
        print(f"LOOK {sid}: the post is {h:.0f} px high: a smaller size, or fewer lines")
    clip = bg and not bg.startswith("#") and not bg.lstrip().startswith("<")
    G = f'<div data-part="sharp" style="position:absolute;inset:0">{media(book, "sharpv", bg, wins, sec, clip_in)}</div>' + ground(book, bg, sec, [], clip_in, L.blur, L.light) if clip else ground(book, bg or L.ground or ("#17232f" if L.bg == "none" else None), sec, wins)
    r, sh = KIT["card"]["radius"] if L.radius is None else L.radius, KIT["card"]["shadow"] if L.shadow is None else L.shadow
    card = f'<div data-part="card" style="position:absolute;left:{960 - w / 2:.1f}px;top:{540 - h / 2:.1f}px;width:{w:.1f}px;height:{h:.1f}px;' + ("" if L.bg == "none" else f"background:{L.bg};border-radius:{r}px;box-shadow:{L.edge + ',' if L.edge else ''}{sh};") + f'">{o}</div>'
    code = (f"function more(t){{const u=ez('soft',t,0,{L.soft_s}),e=get('sharp'),f=get('far'),z=Math.exp(.02*t);e.style.transform=f.style.transform='scale('+z.toFixed(5)+')';e.style.filter=u>.01?'blur('+(16*u).toFixed(1)+'px)':'none';"
            f"f.style.opacity=ez('soft',t,.1,{L.soft_s}).toFixed(3)}}") if clip else ""
    return build(book, sid, a, b, G + camdiv(card), [p("card", on, L.come_s, L.way, L.px, L.ease, blur=L.come_blur)], [s], cam=[(-.2, 960, 540, dict(ry=-L.turn)), (sec, 960, 540, dict(ry=L.turn))], push=L.push, sway=L.sway, wins=wins, code=code, ref=ref, device=device,
                 what="a real post on a card", moves="it rises over the picture gone soft, its words are written or marked on the voice", meta=meta, role="cards")


def post_wall(book, sid, a, b, posts, bg=None, clip_in=0.0, first=0, step=.28, pull_at=1.2, ref=("", 0), device="none", look_=None, **meta):
    """One real post close up, then more and more of them, until the frame is full of whole, readable cards; the camera pulls out.
    When: "everybody said", a wave of reactions. Needs: 6 to 14 different real posts: [dict(name=, text=, date=, av=, handle=), ...]; the first one stands in the middle. Not when: you have only one or two: post_card"""
    L = look("post_wall", look_, **{**POST, "w": 760, "size": 42, "name_size": 32, "av": 72, "pad": 34, "icons": False}, cols=3, gap=34, close=1.65, way="near", px=60, come_s=.45, faster=.86, blur=24, light=.42, sway=0, pull_s=0.0, ground="")
    sec, wins = (b - a) / book.fps, []
    made = [_post(book, L, q["name"], q.get("handle", ""), q.get("date", ""), q["text"], q.get("av"), None, q.get("hits"), None, L.w, sid, i) for i, q in enumerate(posts)]
    order, H, col = [], [0.0] * L.cols, [[] for _ in range(L.cols)]
    c0 = L.cols // 2
    for i, (_, h, *_) in enumerate(made):
        c = c0 if i == 0 else min(range(L.cols), key=lambda k: (round(H[k], 0), abs(k - c0) if i > 2 else k))
        if i:
            col[c].append(i) if len(col[c]) % 2 else col[c].insert(0, i)
        else:
            col[c].append(i)
        H[c] += h + L.gap
    W, tall = L.cols * L.w + (L.cols - 1) * L.gap, max(H) - L.gap
    pos = {}
    for c, ids in enumerate(col):
        y = 540 - (H[c] - L.gap) / 2
        for i in ids:
            pos[i] = (960 - W / 2 + c * (L.w + L.gap), y)
            y += made[i][1] + L.gap
    r, sh = KIT["card"]["radius"] if L.radius is None else L.radius, KIT["card"]["shadow"] if L.shadow is None else L.shadow
    inner, parts, t = "", [], first
    for i, (o, h, *_) in enumerate(made):
        x, y = pos[i]
        inner += f'<div data-part="c{i}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{L.w}px;height:{h:.1f}px;background:{L.bg};border-radius:{r}px;box-shadow:{L.edge + "," if L.edge else ""}{sh}">{o}</div>'
        parts.append(p(f"c{i}", t, L.come_s, "up" if i == 0 else L.way, L.px))
        t = pull_at if i == 0 else t + max(.07, step * L.faster ** i)
    z = min(1840 / W, 1010 / tall)
    m = (pos[0][0] + L.w / 2, pos[0][1] + made[0][1] / 2)
    stop = max(pull_at + .8, min(sec - .5, t + (L.pull_s or .4)))
    cam = [(-.2, *m, dict(s=L.close)), (pull_at, *m, dict(s=L.close * 1.02)), (stop, 960, 540, dict(s=z)), (max(sec + .2, stop + .5), 960, 540, dict(s=z * .985))]
    return build(book, sid, a, b, ground(book, bg or L.ground, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, cam=cam, push=0, sway=L.sway, wins=wins, ref=ref, device=device, what="one post, then a wall of them",
                 moves="the camera pulls out while more and more cards arrive", meta=meta, role="cards")
