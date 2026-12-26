"""sh_people.py - two_people, photo_cards, split_screen, clip_framed, phone_screen, wall"""
from sh_base import *  # noqa: F403
from sh_base import C, KIT, Path, _h, build, camdiv, css, cutout, frame_of, ground, grown, look, media, p, put, size_of, stand, sys, tag, tw  # noqa: F401


def two_people(book, sid, a, b, cast, bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """One to three cut-outs side by side on a soft ground, each with its label under the face; box and words are uncovered together.
    When: people or things are named together or set against each other. Needs: cast = [(cut-out, label, at[, height]), ...] with whole heads, bg = a real picture or clip of their world. Not when: only one: person_front"""
    L = look("two_people", look_, role="title", size=64, weight=None, track=.01, caps=True, tag_bg="#ffffff", tag_colour="", pad=(.36, .26), radius=0, h=900, xs=None, label_y=850, label_at=None, label_after=.35, label_s=.4, label_ease="out", way="up", px=140, come_s=.55, ease="out",
             outline="", outline_px=5, blur=None, light=.6, soft_at=0.0, soft_s=0.0, push=None, sway=0)
    sec, wins, n = (b - a) / book.fps, [], len(cast)
    xs = L.xs or {1: [960], 2: [560, 1360], 3: [380, 960, 1540]}[n]
    body, parts, code = ground(book, bg, sec, wins, clip_in, L.blur, L.light), [], ""
    if L.soft_s and bg and "." in bg:                         # the running picture is sharp first and goes out of focus as they come
        body = f'<div data-part="sharp" style="position:absolute;inset:0">{media(book, "sharpv", bg, [], sec, clip_in)}</div>' + body
        code += f"{{const u=ez('soft',t,{L.soft_at},{L.soft_s});get('far').style.opacity=ez('soft',t,{L.soft_at + .25 * L.soft_s},{L.soft_s}).toFixed(3);get('sharp').style.transform=get('far').style.transform;get('sharp').style.filter=u>.01?'blur('+(18*u).toFixed(1)+'px)':'none'}}"
    f = "" if not L.outline else " ".join(f"drop-shadow({x}px {y}px 0 {L.outline})" for x, y in ((L.outline_px, 0), (-L.outline_px, 0), (0, L.outline_px), (0, -L.outline_px))) + " "
    f += KIT["cutout"]["shadow"]
    xs = [stand(book, c[0], c[3] if len(c) > 3 else L.h, x) for c, x in zip(cast, xs)]
    for i, (src, label, at, *h) in enumerate(cast):
        body += f'<div data-part="n{i}" style="position:absolute;inset:0">{cutout(book, f"man{i}", src, h[0] if h else L.h, xs[i])}</div>'
        parts.append(p(f"man{i}", at, L.come_s, L.way, L.px, L.ease, f=f))
        code += f"drift(get('n{i}'),t,CK.push*{1.3 + .3 * (i % 2)},{'-3' if i == 0 and n > 1 else '3' if i == n - 1 and n > 1 else '0'});"
    for i, (src, label, at, *_) in enumerate(cast):
        if not label:
            continue
        T = label.upper() if L.caps else label
        size = min(L.size, L.size * ((1780 / n) - 40) / tag("", T, L.role, L.size, "#ffffff", None, L.pad, 0, L.weight, L.track).w)
        g = tag(f"tag{i}", T, L.role, size, L.tag_bg, L.tag_colour, L.pad, L.radius, L.weight, L.track)
        mx, my = L.label_at[i] if L.label_at else (xs[i], L.label_y)          # label_at = [(middle x, top y), ...] when it stands beside the head
        body += put(min(max(56, mx - g.w / 2), 1864 - g.w), min(my, 1024 - g.h), g.html)
        parts.append(dict(p(f"tag{i}", at + L.label_after, L.label_s, ease=L.label_ease), **{"from": "left"}))
    return build(book, sid, a, b, body, parts, wins=wins, code=f"function more(t){{{code}}}", ref=ref, device=device, what="cut-outs side by side with labels", moves="each rises on its name, then its label is uncovered", meta=meta)


def photo_cards(book, sid, a, b, photos, bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """Photos laid down one after the other, each new one beside or over the last, all of them whole; the older ones go a little back.
    When: several pictures of one story in one sentence. Needs: photos = [(picture or clip, at[, caption]), ...], 2 to 5 real ones. Not when: one is enough: picture_card"""
    L = look("photo_cards", look_, h=640, border=16, border_colour="#ffffff", radius=4, shadow="0 26px 60px rgba(0,0,0,.45)", way="near", px=120, come_s=.5, ease="out", spots=None, back=.045, dim=.0, tilt=0.0, tilts=(-1, 1, -.6, .8, -.4), role="body", size=36,
             weight=600, cap_colour="#111111", blur=None, light=.5, push=None, sway=.3)
    sec, wins, n = (b - a) / book.fps, [], len(photos)
    spots = L.spots or {1: [(960, 540)], 2: [(620, 500), (1300, 580)], 3: [(480, 380), (1440, 390), (960, 700)], 4: [(480, 380), (1440, 390), (560, 720), (1370, 710)], 5: [(430, 370), (1480, 380), (480, 740), (1440, 730), (960, 550)]}[n]
    k0 = {1: 1.15, 2: 1, 3: .82, 4: .72, 5: .72}[n]
    inner, parts, code = "", [], ""
    for i, (src, at, *cap) in enumerate(photos):
        W, H, _ = size_of(book, src)
        h = L.h * k0
        w = h * W / H
        if w > 1080 * k0:
            w, h = 1080 * k0, 1080 * k0 * H / W
        foot = 1.9 * L.size if cap else 0
        ow, oh = w + 2 * L.border, h + 2 * L.border + foot
        x, y = spots[i]
        x, y = min(max(x, 50 + ow / 2), 1870 - ow / 2), min(max(y, 46 + oh / 2), 1034 - oh / 2)
        c = f'<div style="position:absolute;left:{L.border}px;top:{h + L.border + .45 * L.size:.0f}px;width:{w:.0f}px;text-align:center;white-space:pre;{css(L.role, min(L.size, .94 * w / max(1, tw(L.role, 1, cap[0], L.weight))), L.cap_colour, L.weight)}">{_h.escape(cap[0])}</div>' if cap else ""
        inner += (f'<div data-part="b{i}" style="position:absolute;left:{x - ow / 2:.1f}px;top:{y - oh / 2:.1f}px;width:{ow:.1f}px;height:{oh:.1f}px;transform:rotate({L.tilt * L.tilts[i % 5]:.2f}deg)"><div data-part="ph{i}" style="position:absolute;inset:0;background:{L.border_colour};border-radius:{L.radius}px;'
                  f'box-shadow:{L.shadow}"><div style="position:absolute;left:{L.border}px;top:{L.border}px;width:{w:.1f}px;height:{h:.1f}px;overflow:hidden;border-radius:{max(0, L.radius - L.border / 2)}px">{media(book, f"m{i}", src, wins, sec)}</div>{c}</div></div>')
        parts.append(p(f"ph{i}", at, L.come_s, L.way, L.px, L.ease))
        later = [q[1] for q in photos[i + 1:]]
        if later:
            code += f"{{const e=get('b{i}'),k=[{','.join(map(str, later))}].reduce((s,x)=>s+ez('soft',t,x,.6),0);e.style.scale=(1-{L.back}*k).toFixed(4);e.style.filter=k>0&&{L.dim}?'brightness('+(1-{L.dim}*Math.min(1,k)).toFixed(3)+')':'none'}}"
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, push=L.push, sway=L.sway, wins=wins, code=f"function more(t){{{code}}}", ref=ref, device=device, what="photos laid one after the other",
                 moves="each comes from close to the lens and lands, the older ones go back a little", meta=meta, role="cards")


def split_screen(book, sid, a, b, sides, ref=("", 0), device="none", look_=None, **meta):
    """Two (or three) pictures or clips side by side with a straight division, a label under each; one after the other is lit.
    When: two things are compared. Needs: sides = [dict(src=, label=, at=, clip_in=, focus=(50, 50), lit=second), ...] whose subject stands in the middle of its part. Not when: a picture loses its subject in an upright crop: two_people, clip_framed"""
    L = look("split_screen", look_, gap=8, line="#ffffff", role="title", size=76, weight=None, track=.01, caps=True, tag_bg="", tag_colour="", pad=(.36, .24), radius=0, label_y=884, label_after=.35, label_s=.4, come_s=.55, ease="out5", dim=.45, dim_s=.35, zoom=.018, desat=0.0)
    sec, wins, n = (b - a) / book.fps, [], len(sides)
    w, body, parts, code = (1920 - (n - 1) * L.gap) / n, f'<div data-part="line" style="position:absolute;inset:0;background:{L.line}"></div>', [], ""
    lit = [(i, s["lit"]) for i, s in enumerate(sides) if s.get("lit") is not None]
    for i, s in enumerate(sides):
        x, at, T = i * (w + L.gap), s.get("at", 0), (s.get("label") or "")
        W, H, _ = size_of(book, s["src"])
        if W / H > 1.5 * 16 / 9:
            print(f"LOOK {sid}: {s['src']} loses most of its width in this part")
        yields = n == 2 and i == 0 and sides[1].get("at", 0) > at             # alone it fills the frame, then it makes way for the other one
        way = "right" if i == 0 else "left" if i == n - 1 else "up"
        fr = s.get("focus", (50, 50))
        wide, px = (max(1920, 1080 * W / H), 0) if yields else (w, 0)
        if yields:
            px = min(0, max(w - wide, w / 2 - wide * fr[0] / 100))
            code += f"{{const u=ez('{L.ease}',t,{sides[1]['at']},{L.come_s});get('s0').style.width=(1920-{1920 - w:.1f}*u).toFixed(1)+'px';get('y0').style.transform='translateX('+({(1920 - wide) / 2:.1f}+({px - (1920 - wide) / 2:.1f})*u).toFixed(1)+'px)'}}"
        body += (f'<div data-part="s{i}" style="position:absolute;left:{x:.1f}px;top:0;width:{w:.1f}px;height:1080px;overflow:hidden;background:#000"><div data-part="y{i}" style="position:absolute;left:0;top:0;width:{wide:.1f}px;height:1080px"><div data-part="z{i}" style="position:absolute;inset:0">'
                 f'{media(book, f"m{i}", s["src"], wins, sec, s.get("clip_in", 0), focus=fr)}</div></div></div>')
        parts.append(p(f"s{i}", at, L.come_s, way if at > 0 else "cut", w, L.ease, solid=1))
        tg = ""
        if T:
            T = T.upper() if L.caps else T
            size = min(L.size, L.size * (w - 90) / tag("", T, L.role, L.size, "#ffffff", None, L.pad, 0, L.weight, L.track).w)
            g = tag(f"tag{i}", T, L.role, size, L.tag_bg or C["accent"], L.tag_colour, L.pad, L.radius, L.weight, L.track)
            body += put(x + w / 2 - g.w / 2, min(L.label_y, 1030 - g.h), g.html)
            parts.append(dict(p(f"tag{i}", (sides[1]["at"] if yields else at) + L.label_after, L.label_s), **{"from": "left"}))
        dark = "0"
        for k, (j, when) in enumerate(lit):                  # the last side whose word was said is lit
            dark = f"({dark})+(({0 if j == i else 1})-({dark}))*mid(t,{when},{when + L.dim_s})"
        code += f"{{const k={dark};get('m{i}').style.filter=k>.004?'brightness('+(1-{L.dim}*k).toFixed(3)+') saturate('+(1-{L.desat}*k).toFixed(3)+')':'none';get('z{i}').style.transform='scale('+Math.exp({L.zoom}*(t+.6)).toFixed(5)+')'}}"
    if any(s.get("at", 0) > 0 for s in sides) and n > 2:
        code += f"get('line').style.opacity=t>={max(s.get('at', 0) for s in sides)}?1:0;"
    return build(book, sid, a, b, body, parts, wins=wins, code=f"function more(t){{{code}}}", ref=ref, device=device, what="two pictures side by side, a label under each", moves="the sides come in from left and right, the one that is spoken of is lit", meta=meta,
                 kind="broll", role="footage")


def clip_framed(book, sid, a, b, src, clip_in=0.0, caption="", caption_at=.6, bg="own", ref=("", 0), device="none", look_=None, **meta):
    """A clip or a photo of any shape, whole, in a frame on its own big soft copy (or on a colour).
    When: an upright phone recording, an old 4:3 clip, a small picture that would be cropped full frame. Needs: at least 700 px of real height. Not when: it is 16:9 and sharp: footage"""
    L = look("clip_framed", look_, h=900, widest=1560, border=0, border_colour="#ffffff", radius=None, shadow=None, blur=30, light=.42, way="scale", px=80, come_s=.5, ease="out", role="body", size=46, weight=600, colour="", tag_bg="", pad=(.5, .34), zoom=.022, sway=.4, turn=0.0)
    sec, wins, g = (b - a) / book.fps, [], grown(book, a, b)
    W, H, _ = size_of(book, src)
    cap = tag("cap", caption, L.role, L.size, L.tag_bg or "#000000", L.colour or None, L.pad, 0, L.weight) if caption else None
    room = (1010 - (cap.h + 26 if cap else 0)) / g
    h = min(L.h, room - 2 * L.border)
    w = min(h * W / H, L.widest)
    h = w * H / W
    y = 540 - (h + 2 * L.border + (cap.h + 26 if cap else 0)) / 2
    inner = (f'<div data-part="card" style="position:absolute;left:{960 - w / 2 - L.border:.1f}px;top:{y:.1f}px;width:{w + 2 * L.border:.1f}px;height:{h + 2 * L.border:.1f}px;{frame_of(None, L.border, L.border_colour, L.radius, L.shadow)}">'
             f'{media(book, "clip", src, wins, sec, clip_in)}</div>')
    parts = [p("card", 0, L.come_s, L.way, L.px, L.ease)]
    if cap:
        inner += put(960 - cap.w / 2, y + h + 2 * L.border + 26, cap.html)
        parts.append(dict(p("cap", caption_at, .4), **{"from": "left"}))
    G = ground(book, src if bg == "own" else bg, sec, [], clip_in if bg == "own" else 0, L.blur, L.light)
    return build(book, sid, a, b, G + camdiv(inner), parts, cam=[(-.2, 960, 540, dict(ry=-L.turn)), (sec, 960, 540, dict(ry=L.turn))], push=L.zoom, sway=L.sway, wins=wins, ref=ref, device=device, what="a clip in a frame on its own soft copy",
                 moves="it comes in, then slowly closer", meta=meta, kind="broll", role="footage")


def phone_screen(book, sid, a, b, shows, frame=None, screen=None, bg=None, clip_in=0.0, to=(), ref=("", 0), device="none", look_=None, **meta):
    """A phone (or a tablet, a laptop, a television) with a real recording, a screenshot or a long page on its screen.
    When: an app, a site or a clip is seen as people saw it. Needs: frame = a photo of the device without its background (PNG) and screen = (x, y, w, h) of its screen in px of that photo; without them a plain black rim is used.
    shows = [(clip or picture, at[, clip_in]), ...]: each one takes over from the last; a picture taller than the screen can scroll: ("page.png", at, 0, (y0, y1, t0, t1)) in px of the picture.
    to = camera: [(second, x, y, zoom), ...] in parts of the screen (0..1). Not when: the clip alone says it: clip_framed"""
    L = look("phone_screen", look_, h=980, x=960, y=560, way="up", px=700, come_s=.7, ease="out5", rim=16, radius=64, corner=0, change="left", change_s=.45, blur=None, light=.45, shadow="drop-shadow(0 40px 60px rgba(0,0,0,.5))", turn=2.5, push=None, sway=.6)
    sec, wins = (b - a) / book.fps, []
    if frame:
        FW, FH, _ = size_of(book, frame)
        k = L.h / FH
        w, h = FW * k, L.h
        sx, sy, sw, sh = (v * k for v in screen)
        shell, corner = f'<img src="assets/{Path(frame).name}" style="position:absolute;left:0;top:0;width:100%;height:100%">', L.corner
    else:
        W0, H0, _ = size_of(book, shows[0][0])
        ratio = W0 / H0 if .4 < W0 / H0 < 2.4 else 9 / 19.5
        h = min(L.h, 1500 / ratio)
        sh, sw = h - 2 * L.rim, (h - 2 * L.rim) * ratio
        w, sx, sy, corner = sw + 2 * L.rim, L.rim, L.rim, max(0, L.radius - L.rim)
        shell = f'<div style="position:absolute;inset:0;background:#0b0b0d;border-radius:{L.radius}px;box-shadow:inset 0 0 0 2px #3a3b40"></div>'
    scr, code, parts = "", "", [p("dev", 0, L.come_s, L.way, L.px, L.ease, f=L.shadow, solid=1)]
    for i, (src, at, *r) in enumerate(shows):
        W, H, _ = size_of(book, src)
        roll = r[1] if len(r) > 1 else None
        if roll or (H / W > 1.25 * sh / sw and not src.endswith(".mp4")):
            q = sw / W
            y0, y1, t0, t1 = roll or (0, 0, 0, 1)
            inner = f'<img data-part="roll{i}" src="assets/{Path(src).name}" style="position:absolute;left:0;top:0;width:{sw:.1f}px;height:{H * q:.1f}px">'
            media(book, "x", src, [], 0)
            top = max(0, H * q - sh)
            code += f"get('roll{i}').style.transform='translateY('+(-({min(y0 * q, top):.1f}+({min(y1 * q, top) - min(y0 * q, top):.1f})*ez('inout',t,{t0},{t1 - t0:.3f}))).toFixed(2)+'px)';"
        else:
            if abs((W / H) / (sw / sh) - 1) > .12:
                print(f"LOOK {sid}: {src} ({W} x {H}) loses {100 * (1 - min(W / H, sw / sh) / max(W / H, sw / sh)):.0f} % on this screen")
            inner = media(book, f"v{i}", src, wins, sec - (at if i else 0), r[0] if r else 0.0, at if i else 0.0)
        scr += f'<div data-part="on{i}" style="position:absolute;inset:0;overflow:hidden;background:#000">{inner}</div>'
        if i:                                                 # the last picture goes out as the next one comes in: one strip
            ax, sg = ("X", 1) if L.change in ("left", "right") else ("Y", 1)
            sg, dist = (-1 if L.change in ("right", "down") else 1), (sw if ax == "X" else sh)
            code += f"{{const u=ez('inout',t,{at},{L.change_s});get('on{i}').style.transform='translate{ax}('+({sg * dist:.1f}*(1-u)).toFixed(2)+'px)';get('on{i - 1}').style.translate={('(' + str(-sg * round(dist, 1)) + '*u).toFixed(2)+' + repr('px 0')) if ax == 'X' else repr('0 ') + '+(' + str(-sg * round(dist, 1)) + '*u).toFixed(2)+' + repr('px')}}}"
    x0, y0 = L.x - w / 2, L.y - h / 2
    dev = (f'<div data-part="dev" style="position:absolute;left:{x0:.1f}px;top:{y0:.1f}px;width:{w:.1f}px;height:{h:.1f}px">{shell}<div style="position:absolute;left:{sx:.1f}px;top:{sy:.1f}px;width:{sw:.1f}px;height:{sh:.1f}px;border-radius:{corner:.0f}px;overflow:hidden;background:#000">{scr}</div></div>')
    cam = [(-.2, 960, 540, dict(ry=-L.turn))]
    for t, u, v, z in to:
        X, Y = x0 + sx + u * sw, y0 + sy + v * sh
        cam.append((t, X, Y, dict(s=z, ry=L.turn * .4)))
    if not to:
        cam.append((sec, 960, 540, dict(ry=L.turn)))
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(dev), parts, cam=cam, push=L.push, sway=L.sway, wins=wins, code=f"function more(t){{{code}}}", ref=ref, device=device, what="a device with a real recording on its screen",
                 moves="it comes up, the picture on its screen changes, the camera goes closer", meta=meta, kind="broll", role="footage")


def wall(book, sid, a, b, items, on=0, lit=(), bg=None, clip_in=0.0, ref=("", 0), device="none", look_=None, **meta):
    """Logos, icons, faces, thumbnails or running clips in a grid; they come one after the other, then single ones are lit on their word.
    When: a list of names that all have a picture; "all of them", "one of them". Needs: 4 to 24 different clean pictures of the same kind (same shape). lit = [(index, second), ...]. Not when: a name has no real picture: list_fill"""
    L = look("wall", look_, cols=0, cell=0, ratio=1.0, gap=46, inset=0.0, cell_bg="", radius=34, shadow="0 14px 34px rgba(0,0,0,.35)", step=.07, way="scale", px=60, come_s=.4, ease="out", order="row", dim=.68, grow=.08, dim_s=.35, open_zoom=1.12, blur=None, light=.4, sway=.3,
             label=False, role="body", size=30, weight=600, colour="")
    n, sec, wins = len(items), (b - a) / book.fps, []
    foot, tall, z = 1.7 * L.size if L.label else 0, 1000 / max(1, L.open_zoom), max(1, L.open_zoom)
    cell = lambda c: min((1840 / z - (c - 1) * L.gap) / c, ((tall - (-(-n // c) - 1) * L.gap) / -(-n // c) - foot) * L.ratio)
    cols = L.cols or max(range(1, n + 1), key=lambda c: cell(c) * (1 - .6 * (-n % c) / n))       # the biggest pictures, a full last row when it can be had
    rows, w = -(-n // cols), L.cell or cell(L.cols or cols)
    h = w / L.ratio
    X0, Y0 = 960 - (cols * w + (cols - 1) * L.gap) / 2, 540 - (rows * (h + foot) + (rows - 1) * L.gap) / 2
    inner, parts, code = "", [], ""
    for i, it in enumerate(items):
        src, name = (it, "") if isinstance(it, str) else it
        r, c = divmod(i, cols)
        short = (cols - (n - (rows - 1) * cols)) * (w + L.gap) / 2 if r == rows - 1 else 0       # a last row that is not full stands in the middle
        x, y = X0 + short + c * (w + L.gap), Y0 + r * (h + foot + L.gap)
        k = r + c if L.order == "slant" else abs(c - (cols - 1) / 2) + abs(r - (rows - 1) / 2) if L.order == "middle" else i
        pad = L.inset * min(w, h)
        inner += (f'<div data-part="g{i}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h + foot:.1f}px"><div data-part="i{i}" style="position:absolute;inset:0"><div style="position:absolute;left:0;top:0;width:{w:.1f}px;height:{h:.1f}px;border-radius:{L.radius}px;overflow:hidden;'
                  f'{f"background:{L.cell_bg};" if L.cell_bg else ""}{f"box-shadow:{L.shadow};" if L.shadow and (L.cell_bg or not L.inset) else ""}"><div style="position:absolute;inset:{pad:.1f}px">{media(book, f"p{i}", src, wins, sec, fit="contain" if L.inset else "cover")}</div></div>'
                  + (f'<div style="position:absolute;left:-20px;right:-20px;top:{h + .45 * L.size:.0f}px;text-align:center;white-space:pre;{css(L.role, min(L.size, L.size * (w + 30) / max(1, tw(L.role, L.size, name, L.weight))), L.colour or C["text"], L.weight)}">{_h.escape(name)}</div>' if foot else "") + "</div></div>")
        parts.append(p(f"i{i}", on + k * L.step, L.come_s, L.way, L.px, L.ease))
        f = "0"
        for j, when in lit:
            f = f"({f})+(({1 if j == i else -1})-({f}))*mid(t,{when},{when + L.dim_s})"
        if lit:
            code += f"{{const k={f},e=get('g{i}');e.style.scale=(1+{L.grow}*Math.max(0,k)).toFixed(4);e.style.filter=k<-.004?'brightness('+(1+{L.dim}*k).toFixed(3)+') saturate('+(1+.6*k).toFixed(3)+')':'none'}}"
    cam = [(-.3, 960, 540, dict(s=L.open_zoom)), (sec + .3, 960, 540, dict(s=1.0))]
    return build(book, sid, a, b, ground(book, bg, sec, wins, clip_in, L.blur, L.light) + camdiv(inner), parts, cam=cam, push=0, sway=L.sway, wins=wins, code=f"function more(t){{{code}}}", ref=ref, device=device, what="a wall of real pictures of one kind",
                 moves="they come one after the other while the camera goes back, then single ones are lit", meta=meta)
