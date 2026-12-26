"""sh_words.py - sentence, title_over, chapter_card, name_tag, quote_face, list_fill"""
from sh_base import *  # noqa: F403
from sh_base import C, KIT, MARK, _h, build, camdiv, css, cutout, ground, grown, ink, look, media, p, put, say, size_of, stand, tag, tw  # noqa: F401


def sentence(book, sid, a, b, text, hits=None, bg=None, ref=("", 0), device="none", look_=None, **meta):
    """A sentence that is written while it is said; some of its words in colour, marked, underlined or struck through.
    When: the sentence itself is the point. Needs: its words with their times (words_at), 1 to 3 lines. Not when: a real thing could be shown.
    hits = {"these words": "colour" | "mark" | "line" | "strike" | dict(how=, at=, end=, colour=)}; bg = colour, picture or clip (its soft copy)"""
    L = look("sentence", look_, role="title", size=110, weight=None, track=0, caps=False, colour="", lh=1.18, align="center", x=960, y=540, room=1560, by="", way="none", px=30, come_s=None,
             cps=24, shadow="", mark="", letters="", line=.075, mark_pad=(.10, .07), bg="", blur=None, light=None, push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    s = say(text, L.role, L.size, min(L.room, 1800 / g), 900 / g, L.colour, L.lh, L.align, L.weight, L.track, L.caps, by=L.by, way=L.way, px=L.px, come_s=L.come_s, cps=L.cps, hits=hits, shadow=L.shadow,
            mark=L.mark, letters=L.letters, line=L.line, pad=L.mark_pad)
    x = L.x if L.align == "left" else L.x - s.w if L.align == "right" else L.x - s.w / 2
    body = ground(book, bg or L.bg, sec, wins, blur=L.blur, light=L.light) + camdiv(put(x, L.y - s.h / 2, s.html, "say"))
    return build(book, sid, a, b, body, [], [s], push=L.push, sway=L.sway, wins=wins, ref=ref, device=device, what="a sentence, some of its words marked", moves="written on the voice, comes slowly closer", meta=meta)


def title_over(book, sid, a, b, text, src, clip_in=0.0, hits=None, ref=("", 0), device="none", look_=None, **meta):
    """A line, a date or a place over the running picture, which goes out of focus and darker first.
    When: a date, a place or a turn that needs a word on screen while the story goes on. Needs: a clip (or photo) of that place. Not when: the picture must be seen: name_tag"""
    L = look("title_over", look_, role="title", size=150, weight=None, track=.01, caps=True, colour="", lh=1.1, y=540, room=1500, by="", way="none", px=30, come_s=None, cps=22, shadow="0 4px 26px rgba(0,0,0,.45)",
             blur=26, light=.5, grey=0.0, soft_at=0.0, soft_s=.5, zoom=.03, push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    s = say(text, L.role, L.size, min(L.room, 1800 / g), 900 / g, L.colour, L.lh, "center", L.weight, L.track, L.caps, by=L.by, way=L.way, px=L.px, come_s=L.come_s, cps=L.cps, hits=hits, shadow=L.shadow, on=L.soft_at + .6 * L.soft_s)
    body = (f'<div style="position:absolute;inset:0;filter:{f"grayscale({L.grey})" if L.grey else "none"}"><div data-part="sharp" style="position:absolute;inset:0">{media(book, "sharpv", src, wins, sec, clip_in)}</div>' + ground(book, src, sec, [], clip_in, L.blur, L.light)
            + "</div>" + camdiv(put(960 - s.w / 2, L.y - s.h / 2, s.html, "say")))
    code = (f"function more(t){{const u=ez('soft',t,{L.soft_at},{L.soft_s}),z=Math.exp({L.zoom}*t),e=get('sharp'),f=get('far');e.style.transform=f.style.transform='scale('+z.toFixed(5)+')';"
            f"e.style.filter=u>.01?'blur('+({L.blur}*.7*u).toFixed(1)+'px)':'none';f.style.opacity=ez('soft',t,{L.soft_at + .25 * L.soft_s},{L.soft_s}).toFixed(3)}}")
    return build(book, sid, a, b, body, [], [s], push=L.push, sway=L.sway, wins=wins, code=code, ev=dict(soft=L.soft_at), ref=ref, device=device, what="a line over the picture gone out of focus",
                 moves="the picture goes soft and darker, then the line comes", meta=meta, kind="broll")


def chapter_card(book, sid, a, b, number, title, under=None, clip_in=0.0, title_at=1.0, ref=("", 0), device="none", look_=None, **meta):
    """The card of a chapter: its number or name lights up, goes back, then the title is there.
    When: a new part begins. Needs: under = the last picture or clip of the scene before: it moves back, goes soft and dark, the card lights up over it (never cut to a card). Not when: more than one a minute"""
    L = look("chapter_card", look_, num_role="body", num_size=54, num_weight=600, num_track=.32, num_colour="", num_dim=.55, title_role="title", size=170, weight=None, track=.01, caps=True, colour="", lh=1.06, by="word",
             way="up", px=36, come_s=.4, gap=44, rule=220, rule_px=4, rule_colour="", rule_s=.5, bg="#000000", under_s=.9, under_light=.16, num_at=.55, room=1500, push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    n0 = L.num_at if under else min(L.num_at, .1)
    s = say(title, L.title_role, L.size, min(L.room, 1760 / g), 620, L.colour, L.lh, "center", L.weight, L.track, L.caps, by=L.by, way=L.way, px=L.px, come_s=L.come_s, cps=30, on=title_at + (0 if under else -.35))
    num = str(number).upper()
    nw = tw(L.num_role, L.num_size, num, L.num_weight, L.num_track)
    H = L.num_size + L.gap + (L.rule_px + L.gap if L.rule else 0) + s.h
    y = 540 - H / 2
    inner = put(960 - nw / 2 + L.num_track * L.num_size / 2, y, f'<div style="white-space:pre;{css(L.num_role, L.num_size, L.num_colour or C["accent"], L.num_weight, L.num_track)}">{_h.escape(num)}</div>', "num")
    y += L.num_size + L.gap
    if L.rule:
        inner += put(960 - L.rule / 2, y, f'<div data-part="rule" style="width:{L.rule}px;height:{L.rule_px}px;background:{L.rule_colour or C["accent"]}"></div>')
        y += L.rule_px + L.gap
    inner += put(960 - s.w / 2, y, s.html, "say")
    body = ground(book, L.bg, sec, wins)
    if under:
        body += (f'<div data-part="back" style="position:absolute;inset:0"><div data-part="sharp" style="position:absolute;inset:0">{media(book, "sharpv", under, wins, sec, clip_in)}</div>'
                 + ground(book, under, sec, [], clip_in, 30, 1.0) + "</div>")
    code = (f"function more(t){{const n=get('num');n.style.opacity=(+n.style.opacity*(1-(1-{L.num_dim})*mid(t,{s.start - .3:.2f},{s.start:.2f}))).toFixed(3);" + (
        f"const u=ez('soft',t,0,{L.under_s}),k=get('back');k.style.transform='scale('+(1.06-.06*u-.004*t).toFixed(4)+')';k.style.opacity=(1-(1-{L.under_light})*u).toFixed(3);"
        "get('sharp').style.filter=u>.01?'blur('+(20*u).toFixed(1)+'px)':'none';get('far').style.transform='none';get('far').style.opacity=mid(t,.2,1).toFixed(3)" if under else "") + "}")
    parts = [p("num", n0, .5, "fade")] + ([dict(p("rule", n0 + .15, L.rule_s), **{"from": "middle"})] if L.rule else [])
    return build(book, sid, a, b, body + camdiv(inner), parts, [s], push=L.push, sway=L.sway, wins=wins, code=code, ref=ref, device=device, what="chapter card over the last picture", moves="the picture goes back and dark, the number lights up, dims, the title comes", meta=meta)


def name_tag(book, sid, a, b, src, name, sub="", at=.6, x=160, y=800, clip_in=0.0, focus=(50, 50), ref=("", 0), device="none", look_=None, **meta):
    """A name (and one line under it) on the picture of the person; box and words are uncovered together.
    When: somebody appears for the first time. Needs: footage or a photo with free space beside or under the face; x, y = the upper left corner of the box. Not when: the face is unknown to you: check who it is"""
    L = look("name_tag", look_, role="title", size=92, weight=None, track=.01, caps=True, bg="", colour="", pad=(.28, .20), radius=0, sub_role="body", sub_size=36, sub_weight=600, sub_bg="", sub_colour="", sub_pad=(.5, .40),
             gap=0, come_s=.42, sub_after=.18, zoom=.02, frm="left")
    sec, wins, T = (b - a) / book.fps, [], (lambda s: s.upper() if L.caps else s)
    n = tag("name", T(name), L.role, L.size, L.bg or C["accent"], L.colour, L.pad, L.radius, L.weight, L.track)
    s = tag("sub", sub, L.sub_role, L.sub_size, L.sub_bg or "#ffffff", L.sub_colour, L.sub_pad, L.radius, L.sub_weight) if sub else None
    w, h = max(n.w, s.w if s else 0), n.h + (L.gap + s.h if s else 0)
    if x + w > 1872 or y + h > 1032 or x < 48 or y < 48:
        print(f"LOOK {sid}: the label is {w:.0f} x {h:.0f}, at {x}, {y} it leaves the safe frame: moved in")
        x, y = min(max(48, x), 1872 - w), min(max(48, y), 1032 - h)
    body = f'<div data-part="pic" style="position:absolute;inset:0">{media(book, "picv", src, wins, sec, clip_in, focus=focus)}</div>' + put(x, y, n.html) + (put(x, y + n.h + L.gap, s.html) if s else "")
    parts = [dict(p("name", at, L.come_s), **{"from": L.frm})] + ([dict(p("sub", at + L.sub_after, L.come_s), **{"from": L.frm})] if s else [])
    return build(book, sid, a, b, body, parts, wins=wins, code=f"function more(t){{get('pic').style.transform='scale('+Math.exp({L.zoom}*t).toFixed(5)+')'}}", ref=ref, device=device, what="a name on the picture of the person",
                 moves="box and words are uncovered together, the picture comes slowly closer", meta=meta, kind="broll", role="footage")


def quote_face(book, sid, a, b, cut, quote, who="", bg=None, side="left", hits=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """What a person really said, written beside the cut-out of that person.
    When: a real quote is read. Needs: a clean cut-out with the whole head, the words with their times, a picture of the person's world (bg). Not when: the words are not exactly the source's"""
    L = look("quote_face", look_, role="title", size=84, weight=None, track=0, caps=False, colour="", lh=1.22, align="left", by="", way="none", px=24, come_s=None, cps=24, marks=("\u201c", "\u201d"), who_role="body", who_size=40, who_weight=500,
             who_colour="", who_dash="", face_h=940, face_x=430, face_px=70, face_s=.6, foot=None, text_x=880, room=900, blur=None, light=.38, shadow="", push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    q = list(quote) if not isinstance(quote, str) else L.marks[0] + quote + L.marks[1]
    if not isinstance(q, str):
        q[0], q[-1] = (L.marks[0] + q[0][0], q[0][1]), (q[-1][0] + L.marks[1], q[-1][1])
    s = say(q, L.role, L.size, min(L.room, (1850 - L.text_x) / g), 800, L.colour, L.lh, L.align, L.weight, L.track, L.caps, by=L.by, way=L.way, px=L.px, come_s=L.come_s, cps=L.cps, on=.5, hits=hits, shadow=L.shadow)
    fx, tx = (L.face_x, L.text_x) if side == "left" else (1920 - L.face_x, 1920 - L.text_x - s.w)
    h = s.h + (L.who_size * 2.1 if who else 0)
    inner = put(tx, 540 - h / 2, s.html, "say")
    if who:
        inner += put(tx, 540 - h / 2 + s.h + L.who_size * 1.1, f'<div style="white-space:pre;{css(L.who_role, L.who_size, L.who_colour or C["accent"], L.who_weight)}">{_h.escape(L.who_dash + who)}</div>', "who")
    body = ground(book, bg, sec, wins, clip_in, L.blur, L.light) + f'<div data-part="near" style="position:absolute;inset:0">{cutout(book, "face", cut, L.face_h, stand(book, cut, L.face_h, fx), 1080 + .07 * L.face_h if L.foot is None else L.foot)}</div>' + camdiv(inner)
    parts = [p("face", 0, L.face_s, "right" if side == "left" else "left", L.face_px, f=KIT["cutout"]["shadow"])] + ([p("who", min(s.start + .4, 1.2), .4, "fade")] if who else [])
    return build(book, sid, a, b, body, parts, [s], push=L.push, sway=L.sway, wins=wins, code="function more(t){drift(get('near'),t,CK.push*1.5,side_*4)}".replace("side_", "1" if side == "left" else "-1"), ref=ref, device=device,
                 what="a quote beside the person who said it", moves="the person comes in from the side, the words are written on the voice", meta=meta)


def list_fill(book, sid, a, b, items, title="", title_at=0, bg=None, ref=("", 0), device="none", look_=None, **meta):
    """A list that fills in line by line; a line can be ticked or crossed out later, with a straight line exactly as long as its words.
    When: 3 to 6 things are counted up. Needs: items = [(text, at) or (text, at, "strike" | "tick", second)]. Not when: the things can be shown: wall, photo_cards"""
    L = look("list_fill", look_, role="title", size=84, weight=None, track=0, caps=False, colour="", dim=.42, title_role="title", title_size=112, title_weight=None, title_colour="", x=300, room=1320, pitch=1.62, bullet="number", bullet_colour="",
             bullet_role="title", rule="rgba(255,255,255,.16)", rule_px=2, way="right", px=46, come_s=.42, strike_colour="", strike_s=.45, line=.075, bg="", blur=None, light=.35, push=None, sway=0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    T = lambda s: s.upper() if L.caps else s
    indent = 1.35 * L.size if L.bullet else 0
    size = min([L.size] + [int(L.size * (min(L.room, 1800 / g - L.x + 60) - indent - L.size) / max(1, tw(L.role, L.size, T(i[0]), L.weight, L.track))) for i in items])
    n, hd = len(items), 1.5 * L.title_size if title else 0
    pitch = min(L.pitch * size, (940 / g - hd) / n)
    y, inner, parts, marks = 540 - (hd + n * pitch) / 2, "", [], []
    if title:
        inner += put(L.x, y, f'<div style="white-space:pre;{css(L.title_role, L.title_size, L.title_colour or C["accent"], L.title_weight, L.track)}">{_h.escape(T(title))}</div>', "title")
        parts.append(p("title", title_at, L.come_s, L.way, L.px))
        y += hd
    for k, it in enumerate(items):
        text, at, how, when = T(it[0]), it[1], (it[2] if len(it) > 2 else None), (it[3] if len(it) > 3 else it[1] + .5)
        up = ink(L.role, "H", L.weight)[0]
        mid_ = y + pitch / 2
        top = mid_ - (.8 - up / 2) * size                    # the capitals stand in the middle of their row
        row = ""
        bc = L.bullet_colour or C["accent"]
        if L.bullet == "number":
            row += f'<div class="{"gone" if how == "tick" else ""}" data-a="{when - .1}" style="position:absolute;left:0;top:{top:.1f}px;white-space:pre;{css(L.bullet_role, size, bc, L.weight)}">{k + 1}</div>'
        elif L.bullet:
            row += f'<div class="{"gone" if how == "tick" else ""}" data-a="{when - .1}" style="position:absolute;left:0;top:{mid_ - .11 * size:.1f}px;width:{.22 * size:.1f}px;height:{.22 * size:.1f}px;background:{bc}"></div>'
        if how == "tick":
            row += (f'<svg viewBox="0 0 24 24" style="position:absolute;left:0;top:{mid_ - .36 * size:.1f}px;width:{.72 * size:.1f}px;height:{.72 * size:.1f}px;overflow:visible"><path class="tick" data-a="{when}" data-b="{when + .3}" pathLength="1" '
                    f'd="M3 13 L9.5 19.5 L21.5 5" fill="none" stroke="{bc}" stroke-width="3.6" stroke-linecap="square" stroke-dasharray="1.2" stroke-dashoffset="1.2"/></svg>')
        w = tw(L.role, size, text, L.weight, L.track)
        xh = ink(L.role, "x", L.weight)[0] if re.search("[a-z]", text) else up
        st = (f'<div class="pm" data-mark="{_h.escape(text, quote=True)}" data-a="{when}" data-b="{when + L.strike_s}" style="position:absolute;left:{-.05 * size:.1f}px;width:{w + .1 * size:.1f}px;top:{(.8 - xh / 2 - L.line / 2) * size:.1f}px;height:{L.line * size:.1f}px;'
              f'background:{L.strike_colour or C["accent"]};clip-path:inset(0 100% 0 0)"></div>') if how == "strike" else ""
        row += f'<div data-part="t{k}" style="position:absolute;left:{indent:.1f}px;top:{top:.1f}px;white-space:pre;{css(L.role, size, L.colour or C["text"], L.weight, L.track)}"><span class="{"dim" if how == "strike" else ""}" data-a="{when}">{_h.escape(text)}</span>{st}</div>'
        inner += f'<div data-part="r{k}" style="position:absolute;left:{L.x}px;top:0;width:{L.room}px;height:0">{row}</div>'
        if L.rule and k < n - 1:
            inner += f'<div data-part="l{k}" style="position:absolute;left:{L.x}px;top:{y + pitch - L.rule_px / 2:.1f}px;width:{L.room}px;height:{L.rule_px}px;background:{L.rule}"></div>'
            parts.append(dict(p(f"l{k}", at + .1, .5), **{"from": "left"}))
        parts.append(p(f"r{k}", at, L.come_s, L.way, L.px))
        if how:
            marks.append(when + L.strike_s)
        y += pitch
    code = (f"function more(t){{root.querySelectorAll('.tick').forEach(e=>e.setAttribute('stroke-dashoffset',(1.2-1.2*ez('out',t,+e.dataset.a,.3)).toFixed(3)));root.querySelectorAll('.gone').forEach(e=>e.style.opacity=(1-mid(t,+e.dataset.a,+e.dataset.a+.12)).toFixed(3));"
            f"root.querySelectorAll('.dim').forEach(e=>e.style.opacity=(1-{1 - L.dim:.2f}*mid(t,+e.dataset.a+.1,+e.dataset.a+.5)).toFixed(3))}}")
    return build(book, sid, a, b, ground(book, bg or L.bg, sec, wins, 0, L.blur, L.light) + camdiv(inner), parts, push=L.push, sway=L.sway, wins=wins, code=code, ev=dict(last=max(marks + [i[1] for i in items])), ref=ref, device=device,
                 what="a list that fills in", moves="line by line on the voice, some are ticked or struck out", meta=meta)
