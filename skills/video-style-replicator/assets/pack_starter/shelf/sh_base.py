"""sh_base.py - what the ready effects of the shelf share. A builder calls the effects (`from shelf import *`), this file is only for a new one.

The look of an effect: every size, colour, time and ease has a name. It comes from three places, the later one wins:
    the default in the effect   <-   kit.json "shelf": {"counter": {"size": 300, "come_s": 0.4}}   <-   look_=dict(size=300) in the call
So the channel's measured values stand once in kit.json, and every call of the effect has them. A wrong name stops with the list of the right ones.
Times are seconds of the shot (frames / fps). An `at` is the moment a thing BEGINS to come, `*_s` how long that takes.
Ways in: up down left right (px = how far), scale, near (from close to the lens, out of focus), fade, blur, cut. Eases: out, out5, in, soft, inout, lin, back.
"""
import functools
import inspect  # noqa: F401
from types import SimpleNamespace as NS

from common import *  # noqa: F401,F403
from common import _h, C, CAM, KIT, MARK, PACK, Image, ImageFont, Path, asset, behind, flat, grown, json, keys, math, re, shot, subprocess, svgblur, sys, vid


def look(name, given=None, **defaults):
    v = dict(defaults)
    for where, d in ((f'kit.json "shelf" "{name}"', KIT.get("shelf", {}).get(name, {})), ("look=", given or {})):
        bad = set(d) - set(defaults)
        if bad:
            sys.exit(f"{name}: {where} has {', '.join(sorted(bad))}. It knows: {', '.join(defaults)}")
        v.update(d)
    return NS(**v)


# ------------------------------------------------------------------------------------------------- type, measured
@functools.lru_cache(None)
def _font(role, weight):
    f = KIT["fonts"].get(role)
    try:
        t = ImageFont.truetype(str(PACK / f) if f else "arial.ttf", 200)
    except OSError:
        return None
    try:
        if weight:
            t.set_variation_by_axes([weight if x["name"] in (b"Weight", "Weight") else x["default"] for x in t.get_variation_axes()])
    except OSError:
        pass
    return t


def tw(role, size, text, weight=None, track=0):
    """px a line is wide (track = letter spacing in em)"""
    f, text = _font(role, weight), text.replace("\x01", " ")
    return (f.getlength(text) * size / 200 if f else .58 * size * len(text)) + track * size * len(text)


def ink(role, text="H", weight=None):
    """(above, below) the base line, in em: where the ink of these letters really is"""
    f = _font(role, weight)
    if not f:
        return .72, .22 if re.search("[gjpqy,;()]", text) else 0
    b = f.getbbox(text, anchor="ls")
    return -b[1] / 200, max(0, b[3] / 200)


def faces():
    """the kit's fonts with the base line at .8 em on every system: a box round a word sits the same on Windows, macOS and Linux"""
    o = ""
    for r, f in KIT["fonts"].items():
        o += (f"@font-face{{font-family:s_{r};src:{f'url(assets/{Path(f).name})' if f else 'local(Arial),local(Helvetica),local(Liberation Sans)'};font-weight:100 900;"
              "ascent-override:80%;descent-override:20%;line-gap-override:0%}")
    return f"<style>{o}.sl{{position:relative;white-space:pre}}.sl i{{font-style:normal}}</style>"


def wrap(role, size, text, room, weight=None, track=0, even=True):
    """the text in lines that fit in `room` px, about equally long (even=False: every line as full as it gets, as in a post). \\n in the text is a break that stays"""
    out = []
    for para in text.split("\n"):
        W = para.split()

        def lay(r):
            L = [[]]
            for w in W:
                if L[-1] and tw(role, size, " ".join(L[-1] + [w]), weight, track) > r:
                    L.append([])
                L[-1].append(w)
            return L
        n, lo, hi = len(lay(room)), max([tw(role, size, w, weight, track) for w in W] or [0]), room
        for _ in range(12 if even else 0):
            m = (lo + hi) / 2
            lo, hi = (lo, m) if len(lay(m)) <= n else (m, hi)
        out += [" ".join(x) for x in lay(hi + .5)]
    return out


def css(role, size, colour, weight=None, track=0, shadow="", lh=1.0):
    return (f"font-family:s_{role};font-size:{size:.2f}px;line-height:{lh}em;color:{colour};letter-spacing:{track}em;font-weight:{weight or 400};"
            + (f"text-shadow:{shadow};" if shadow else ""))


def say(text, role="title", size=96, room=1560, high=900, colour=None, lh=1.16, align="center", weight=None, track=0, caps=False, on=.1, end=None, cps=24, by=None, way="none", px=30,
        come_s=None, hits=None, shadow="", mark=None, letters=None, pad=(.10, .07), line=.075, still=False, even=True):
    """a text whose words come on their time. -> .html (a block of .w x .h px), .end (s, complete), .text, .size
    text = [(word, second), ...] from words_at(), or a string that is written from `on` at `cps` letters a second (or until `end`); still=True: it is there from the start.
    hits = {"some words": how}: how = "colour", "mark" (a bar behind exactly these words), "line" (under them), "strike" (straight through their middle), or a dict
           {"how":, "colour":, "letters":, "at":, "end":}. Without "at" it runs while the words come; several words, also over a line break, are one mark."""
    col, by = colour or C["text"], by or KIT["type"]["by"]
    fade = KIT["type"]["fade"] if come_s is None else come_s
    if isinstance(text, str):
        toks, p = [], 0
        rate = (end - on) / max(1, len(text)) if end is not None else 1 / cps
        for x in re.findall(r"\S+\n*", text):
            toks.append([x.strip(), round(on + p * rate, 3), x.count("\n")])
            p += len(x.strip()) + 1
    else:
        toks = [[x.strip(), s, x.count("\n")] for x, s in text]
        rate = 1 / cps
    if caps:
        toks = [[w.upper(), s, n] for w, s, n in toks]
    norm = lambda s: re.sub(r"[^\w$%]+", "", s.lower())
    N, H = [norm(w) for w, _, _ in toks], {}
    for q, how in (hits or {}).items():
        q_ = [norm(x) for x in q.split()]
        i = next((i for i in range(len(N)) if N[i:i + len(q_)] == q_), None)
        if i is None:
            sys.exit(f"{q!r} is not in the text: {' '.join(w for w, _, _ in toks)[:80]!r}")
        h = dict(how) if isinstance(how, dict) else dict(how=how)
        for j in range(i, i + len(q_)):
            H[j] = (q, h)
    whole = {q for q, _ in H.values() if tw(role, size, q, weight, track) < .7 * room}                    # marked words stay on one line when they fit
    glue = lambda i: "\x01" if i in H and i + 1 in H and H[i][0] == H[i + 1][0] and H[i][0] in whole else " "
    plain = "".join(w + ("\n" * n or glue(i)) for i, (w, _, n) in enumerate(toks)).strip()
    while True:                                         # as big as asked, smaller only when the place is too small
        L = wrap(role, size, plain, room - sum(2 * _gap(role, size, weight, track, pad[0]) for h in (hits or {}).values() if (h if isinstance(h, str) else h["how"]) == "mark"), weight, track, even)
        big = max(tw(role, size, x, weight, track) for x in L)
        if (big <= room + 1 and len(L) * lh * size <= high) or size < 14:
            break
        size *= .97
    L, plain = [x.replace("\x01", " ") for x in L], plain.replace("\x01", " ")
    stop = [toks[i + 1][1] if i + 1 < len(toks) else toks[i][1] + .05 * len(toks[i][0]) for i in range(len(toks))]
    st = [min(rate, max(.012, (stop[i] - w[1]) / max(1, len(w[0])))) for i, w in enumerate(toks)]
    last = max(w[1] + (st[i] * (len(w[0]) - 1) if by == "letter" else 0) + fade for i, w in enumerate(toks))

    def word(i, copy=False, c=""):
        w, s, _ = toks[i]
        if copy or still:
            return f"<i>{_h.escape(w)}</i>"
        c = f"color:{c};" if c else ""
        if by == "letter":
            return "".join(f'<i class="lt" data-on="{s + k * st[i]:.3f}" style="opacity:0;{c}">{_h.escape(x)}</i>' for k, x in enumerate(w))
        if way == "none":
            return f'<i class="lt" data-on="{s:.3f}" style="opacity:0;{c}">{_h.escape(w)}</i>'
        return f'<i class="wd" data-on="{s:.3f}" style="display:inline-block;opacity:0;{c}">{_h.escape(w)}</i>'
    o, i, done = "", 0, 0 if still else last
    width_of = lambda a, b: tw(role, size, " ".join(toks[k][0] for k in range(a, b)), weight, track)
    total = {}
    for ln in L:
        n = len(ln.split())
        j = i
        while j < i + n:
            k = j
            while k < i + n and (H.get(k) or (None,))[0] == (H.get(j) or (None,))[0]:
                k += 1
            if H.get(j):
                total.setdefault(H[j][0], []).append((j, k, width_of(j, k)))
            j = k
        i += n
    i = 0
    for ln in L:
        n, j, row = len(ln.split()), i, []
        while j < i + n:
            q, h = H.get(j) or (None, {})
            run = next((r for r in total.get(q, []) if r[0] == j), (j, j + 1, 0))
            how, ws = h.get("how"), range(run[0], run[1])
            if how in (None, "colour"):
                row.append(" ".join(word(k, c=(h.get("colour") or C["accent"]) if how else "") for k in ws))
            else:
                R, at = total[q], h.get("at")
                a0 = at if at is not None else toks[R[0][0]][1]
                e0 = h.get("end") or (a0 + max(.3, .028 * len(q)) if at is not None or still else stop[R[-1][1] - 1])
                sm, before = sum(r[2] for r in R), sum(r[2] for r in R[:R.index(run)])
                ta, tb = a0 + (e0 - a0) * before / sm, a0 + (e0 - a0) * (before + run[2]) / sm
                if at is None and not still:
                    ta, tb = toks[run[0]][1], stop[run[1] - 1]
                done = max(done, tb)
                words = " ".join(toks[k][0] for k in ws)
                end_ = tw(role, 1, words, weight, track) - tw(role, 1, words.rstrip(".,;:!?"), weight, track)      # a line does not run under or through the comma
                up, dn = ink(role, "H" + words, weight)
                hc = h.get("colour") or (mark or MARK["colour"] if how == "mark" else C["accent"])
                base = (lh - 1) / 2 + .8
                tag = f'class="pm" data-mark="{_h.escape(words, quote=True)}" data-a="{ta:.3f}" data-b="{tb:.3f}"'
                if how == "mark":
                    top, bot, x = base - up - pad[1], base + max(dn, .02) + pad[1], pad[0]
                    side = (0 if j == i else _gap(role, 1, weight, track, x), 0 if run[1] == i + n else _gap(role, 1, weight, track, x))
                    gap = (lh - (bot - top)) / 2                         # two marked lines never bite each other
                    if gap < .01 and len(R) > 1:
                        top, bot = max(top, .005), min(bot, lh - .005)
                    ic = h.get("letters") or letters or (C["ink"] if _light(hc) > 110 else "#ffffff")
                    bar = (f'<span {tag} style="position:absolute;left:{-x}em;right:{-x}em;top:{top:.3f}em;height:{bot - top:.3f}em;background:{hc};overflow:hidden;clip-path:inset(0 100% 0 0)">'
                           f'<span aria-hidden="true" style="position:absolute;left:{x}em;top:{-top:.3f}em;color:{ic};white-space:pre;text-shadow:none">{" ".join(word(k, True) for k in ws)}</span></span>')
                elif how == "line":
                    bar = f'<span {tag} style="position:absolute;left:0;right:{end_:.3f}em;top:{base + dn + .07:.3f}em;height:{line}em;background:{hc};clip-path:inset(0 100% 0 0)"></span>'
                else:                                                    # through the middle of the small letters, or of the capitals when there are no small ones
                    up = ink(role, "x", weight)[0] if re.search("[a-z]", words) else up
                    bar = f'<span {tag} style="position:absolute;left:-.03em;right:{end_ - .03:.3f}em;top:{base - up / 2 - line / 2:.3f}em;height:{line}em;background:{hc};clip-path:inset(0 100% 0 0)"></span>'
                side = f"margin:0 {side[1]:.3f}em 0 {side[0]:.3f}em;" if how == "mark" else ""       # a bar never touches the word beside it
                row.append(f'<span style="position:relative;display:inline-block;vertical-align:top;height:{lh}em;{side}">{" ".join(word(k) for k in ws)}{bar}</span>')
            j = run[1] if q else j + 1
        o += f'<div class="sl" style="height:{lh}em">{" ".join(row)}</div>'
        i += n
    W = max(tw(role, size, x, weight, track) for x in L) + 2 * sum(_gap(role, size, weight, track, pad[0]) for _, h in {v[0]: v for v in H.values()}.values() if h.get('how') == 'mark')
    return NS(html=f'<div style="width:{W * 1.02 + 2:.0f}px;text-align:{align};{css(role, size, col, weight, track, shadow, lh)}">{o}</div>', w=W * 1.02 + 2, h=len(L) * lh * size, end=round(done, 3),
              text=plain.replace("\n", " "), size=size, lines=L, way=way, px=px, fade=fade, start=0 if still else toks[0][1])


def _gap(role, size, weight, track, pad):
    """what a word space lacks so that a bar with this margin leaves clear air before the next word"""
    return max(0, (pad + .12) * size - tw(role, size, ' ', weight, track))


def _light(c):
    c = c.lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    return .299 * int(c[:2], 16) + .587 * int(c[2:4], 16) + .114 * int(c[4:6], 16)


def tag(part, text, role="title", size=54, bg="#ffffff", colour=None, pad=(.34, .26), radius=0, weight=None, track=0, edge="", style=""):
    """a label: the box is measured from the ink of its words, the same margin above and below. -> .html (put it in a div with left/top), .w, .h"""
    up, dn = ink(role, "H" + text, weight)
    dn = dn if dn > .03 else 0
    w, h = tw(role, size, text, weight, track) - track * size + 2 * pad[0] * size, (up + dn + 2 * pad[1]) * size
    col = colour or (C["ink"] if _light(bg) > 130 else "#ffffff")
    return NS(w=w, h=h, html=f'<div data-part="{part}" style="position:absolute;left:0;top:0;width:{w:.1f}px;height:{h:.1f}px;background:{bg};border-radius:{radius}px;overflow:hidden;{"box-shadow:" + edge + ";" if edge else ""}{style}">'
              f'<div style="position:absolute;left:{pad[0] * size:.1f}px;top:{(pad[1] + up - .8) * size:.1f}px;white-space:pre;{css(role, size, col, weight, track)}">{_h.escape(text)}</div></div>')


def put(x, y, inner, part="", style=""):
    return f'<div {f"data-part={chr(34)}{part}{chr(34)} " if part else ""}style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;{style}">{inner}</div>'


# ------------------------------------------------------------------------------------------------- pictures and clips
def size_of(book, src):
    """(w, h, seconds) of a picture or a clip of the project"""
    p = Path(book.pr) / "assets" / asset(book, src)
    if p.suffix.lower() in (".mp4", ".mov", ".webm"):
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "csv=p=0", str(p)], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.split()
        w, h = o[0].split(",")[:2]
        return int(w), int(h), float(o[1])
    if p.suffix.lower() == ".svg":
        m = re.search(r'viewBox="[\d.\-]+[ ,]+[\d.\-]+[ ,]+([\d.]+)[ ,]+([\d.]+)', p.read_text(encoding="utf-8", errors="replace"))
        return (float(m[1]), float(m[2]), 0) if m else (100, 100, 0)
    with Image.open(p) as im:
        return *im.size, 0


def media(book, part, src, wins, sec, clip_in=0.0, start=0.0, focus=(50, 50), fit="cover", style=""):
    """a picture or a clip that fills the box round it. wins = the list for meta windows. A clip that is too short is named, never shown frozen"""
    n = asset(book, src)
    st = f"position:absolute;left:0;top:0;width:100%;height:100%;object-fit:{fit};object-position:{focus[0]}% {focus[1]}%;{style}"
    if not n.lower().endswith(".mp4"):
        return f'<img data-part="{part}" src="assets/{n}" style="{st}">'
    long_ = size_of(book, n)[2]
    if clip_in + sec > long_ + .05:
        print(f"LOOK {src}: {long_:.2f} s long, the shot needs {clip_in:.2f} to {clip_in + sec:.2f}")
    wins.append(dict(src=f"assets/{n}", at=round(start, 5), **{"in": clip_in, "out": round(clip_in + sec, 3)}))
    return vid(Path(n).stem, part, start, sec, clip_in, st, 1, part)


def stand(book, src, h, x):
    """x of a cut-out h px high so that a side on which its photo was cut straight lies outside the frame; the other way round it says so"""
    with Image.open(Path(book.pr) / "assets" / asset(book, src)) as im:
        al = im.convert("RGBA").getchannel("A")
        W, H = im.size
    bx = al.getbbox()
    k, tall = h / H, bx[3] - bx[1]
    side = lambda c: sum(al.crop((c, bx[1], c + 1, bx[3])).histogram()[128:]) > .22 * tall
    half = (bx[2] - bx[0]) * k / 2
    left, right = side(bx[0] + 1), side(bx[2] - 2)
    if left and right:
        print(f"LOOK {src}: straight on both sides: right for a box or a house, else its photo was cut there: another picture")
    elif left and x - half > -14:
        x = half - 14
    elif right and x + half < 1934:
        x = 1934 - half
    return x


def ground(book, g, sec, wins, clip_in=0.0, blur=None, light=None):
    """None = the kit's colour, "#...", HTML, or a picture or clip: its own soft copy"""
    if not g or g.startswith("#"):
        return flat(g)
    if g.lstrip().startswith("<"):
        return g
    if g.endswith(".mp4"):
        wins.append(dict(src=f"assets/{asset(book, g)}", at=0.0, **{"in": clip_in, "out": round(clip_in + sec, 3)}))
    return behind(book, g, dur=sec, clip_in=clip_in, blur=blur, light=light)


ICON = dict(
    reply='M1.751 10c0-4.42 3.584-8 8.005-8h4.366c4.49 0 8.129 3.64 8.129 8.13 0 2.96-1.607 5.68-4.196 7.11l-8.054 4.46v-3.69h-.067c-4.49.1-8.183-3.51-8.183-8.01zm8.005-6c-3.317 0-6.005 2.69-6.005 6 0 3.37 2.77 6.08 6.138 6.01l.351-.01h1.761v2.3l5.087-2.81c1.951-1.08 3.163-3.13 3.163-5.36 0-3.39-2.744-6.13-6.129-6.13H9.756z',
    share='M4.5 3.88l4.432 4.14-1.364 1.46L5.5 7.55V16c0 1.1.896 2 2 2H13v2H7.5c-2.209 0-4-1.79-4-4V7.55L1.432 9.48.068 8.02 4.5 3.88zM16.5 6H11V4h5.5c2.209 0 4 1.79 4 4v8.45l2.068-1.93 1.364 1.46-4.432 4.14-4.432-4.14 1.364-1.46 2.068 1.93V8c0-1.1-.896-2-2-2z',
    like='M16.697 5.5c-1.222-.06-2.679.51-3.89 2.16l-.805 1.09-.806-1.09C9.984 6.01 8.526 5.44 7.304 5.5c-1.243.07-2.349.78-2.91 1.91-.552 1.12-.633 2.78.479 4.82 1.074 1.97 3.257 4.27 7.129 6.61 3.87-2.34 6.052-4.64 7.126-6.61 1.111-2.04 1.03-3.7.477-4.82-.561-1.13-1.666-1.84-2.908-1.91zm4.187 7.69c-1.351 2.48-4.001 5.12-8.379 7.67l-.503.3-.504-.3c-4.379-2.55-7.029-5.19-8.382-7.67-1.36-2.5-1.41-4.86-.514-6.67.887-1.79 2.647-2.91 4.601-3.01 1.651-.09 3.368.56 4.798 2.01 1.429-1.45 3.146-2.1 4.796-2.01 1.954.1 3.714 1.22 4.601 3.01.896 1.81.846 4.17-.514 6.67z',
    save='M4 4.5C4 3.12 5.119 2 6.5 2h11C18.881 2 20 3.12 20 4.5v18.44l-8-5.71-8 5.71V4.5zM6.5 4c-.276 0-.5.22-.5.5v14.56l6-4.29 6 4.29V4.5c0-.28-.224-.5-.5-.5h-11z')


def face(book, src, d):
    """a round avatar; without a picture the neutral sign of a person"""
    if src:
        return f'<img src="assets/{asset(book, src)}" style="position:absolute;left:0;top:0;width:{d}px;height:{d}px;border-radius:50%;object-fit:cover">'
    return (f'<svg viewBox="0 0 100 100" width="{d}" height="{d}" style="position:absolute;left:0;top:0"><circle cx="50" cy="50" r="50" fill="#cfd9de"/><circle cx="50" cy="38" r="17" fill="#829aab"/>'
            '<path d="M18 82c0-18 14-27 32-27s32 9 32 27a50 50 0 0 1-64 0z" fill="#829aab"/></svg>')


# ------------------------------------------------------------------------------------------------- moves
SHJS = r"""
const EZ={lin:u=>u,out:u=>1-Math.pow(1-u,3),out5:u=>1-Math.pow(1-u,5),in:u=>u*u*u,soft:u=>u*u*(3-2*u),inout:u=>u<.5?4*u*u*u:1-Math.pow(-2*u+2,3)/2,back:u=>1+2.2*Math.pow(u-1,3)+1.2*Math.pow(u-1,2)};
const ez=(h,t,a,d)=>(EZ[h]||EZ.out)(lim((t-a)/Math.max(1e-6,d)));
const two=()=>typeof TWO_!=='undefined'&&TWO_.in&&TWO_.in.length>0;
/* a part comes in at p.on and, when p.off is given, leaves. What a shot that arrives by a two-sided change brings along does not come in a second time */
function come(p,t){const el=get(p.part);if(!el)return;let u=(p.on<=0&&two())||p.way==='cut'?(t>=p.on||p.on<=0&&two()?1:0):ez(p.ease||'out',t,p.on,p.d),x=0,y=0,s=1,b=0,o=p.solid||p.on<=0&&p.way!=='fade'?(t>=p.on-1e-4||p.on<=0?1:0):Math.min(1,u*2.2);      /* what comes at 0 is there in the first frame, on its way */
 const q=(w,k,px)=>{if(w==='up')y+=px*k;if(w==='down')y-=px*k;if(w==='left')x+=px*k;if(w==='right')x-=px*k;if(w==='scale')s*=1-.12*k;if(w==='near'){s*=1+.45*k;b+=14*k}if(w==='blur')b+=18*k};
 q(p.way,1-u,p.px||60);if(p.way==='cut')o=u;if(p.blur)b+=p.blur*(1-u);
 if(p.off!==undefined&&t>p.off){const v=ez('in',t,p.off,p.od||.3);q(p.oway||'fade',v,-(p.opx||90));o*=1-v}
 el.style.opacity=o.toFixed(3);el.style.translate=x.toFixed(2)+'px '+y.toFixed(2)+'px';el.style.scale=s.toFixed(4);el.style.filter=b>.15?'blur('+b.toFixed(2)+'px)'+(p.f?' '+p.f:''):(p.f||'none')}
/* a box and its words are uncovered together, from p.from (left, right, middle) */
function wipe(p,t){const el=get(p.part);if(!el)return;const h=(100-100*ez(p.ease||'out',t,p.on,p.d)).toFixed(2);
 el.style.clipPath=p.from==='right'?'inset(0 0 0 '+h+'%)':p.from==='middle'?'inset(0 '+h/2+'% 0 '+h/2+'%)':p.from==='bottom'?'inset('+h+'% 0 0 0)':'inset(0 '+h+'% 0 0)'}
function sayfx(t){root.querySelectorAll('.lt').forEach(c=>{const a=+c.dataset.on;const u=SAY.fade>0?pct(t,a,a+SAY.fade):t>=a?1:0;c.style.opacity=u.toFixed(3);if(SAY.way==='blur')c.style.filter=u>0&&u<.98?'blur('+(14*(1-u)).toFixed(1)+'px)':'none'});
 root.querySelectorAll('.wd').forEach(c=>{const a=+c.dataset.on,d=Math.max(.08,SAY.fade),u=ez('out',t,a,d),k=1-u;c.style.opacity=Math.min(1,u*2).toFixed(3);
  c.style.translate=SAY.way==='up'?'0 '+(SAY.px*k).toFixed(1)+'px':'none';c.style.scale=SAY.way==='scale'?(1-.25*k).toFixed(3):SAY.way==='near'?(1+.6*k).toFixed(3):'none';c.style.filter=(SAY.way==='blur'||SAY.way==='near')&&k>.02?'blur('+(12*k).toFixed(1)+'px)':'none'})}
function base(t){source(t);PARTS.forEach(p=>p.from?wipe(p,t):come(p,t));sayfx(t);pagefx(t);const g=get('far');if(g)drift(g,t,CK.push*.4);const c=get('cam');if(c)aim(c,t,KEYS,AIM)}
"""


def p(part, on, d=.5, way="up", px=60, ease="out", **more):
    """one row of a shot's parts: which, when, how long, how"""
    return dict(part=part, on=round(on, 3), d=d, way=way, px=px, ease=ease, **more)


def build(book, sid, a, b, body, parts=(), says=(), cam=None, code="", push=None, sway=None, ev=None, wins=(), ref=("", 0), device="none", what="", moves="", meta=None, role="graphics", kind="photo"):
    """writes the shot: ground + <div data-part="cam"> in `body`, parts = rows of p(), says = the texts of say(), code = more JS with function more(t)"""
    sec, fps, S = (b - a) / book.fps, book.fps, [s for s in says if s]
    cam = cam or [(0, 960, 540)]
    ev = {**{q["part"]: q["on"] for q in parts}, **(ev or {})}
    fast = S[0] if S else NS(fade=KIT["type"]["fade"], way="none", px=0)
    by, _ = scene_done(book, sid, a, b)
    late = max([s.end for s in S] + [0])
    if late > by + .05:
        print(f"LOOK {sid}: its text is complete at {late:.2f} s, it should be by {by:.2f}: earlier words, a higher cps, or a longer shot")
    meta = dict(meta or {})
    meta.setdefault("type", kind)
    meta.setdefault("role", role)
    meta.setdefault("events", {k: round(float(v), 3) for k, v in ev.items() if isinstance(v, (int, float))})
    if wins:
        meta.setdefault("windows", list(wins))
    if S:
        meta.setdefault("texts", [dict(text=s.text, kind="title", start=round(min(b / fps - .1, a / fps + s.end + .05), 2), end=round(b / fps, 2)) for s in S if s.end < sec])
    o = {k: v for k, v in (("push", push), ("sway", sway)) if v is not None}
    js = (f"const EV={json.dumps(ev)},S={sec:.4f},PARTS={json.dumps(list(parts))},KEYS={keys(*cam)},AIM={json.dumps(o)},SAY={json.dumps(dict(fade=fast.fade, way=fast.way, px=fast.px))};{SHJS}{code}"
          f"\nfunction draw(t){{base(t){';more(t)' if 'function more(' in code else ''}}}")
    return shot(book, sid, a, b, faces() + body, js, ref, device, what, moves, **meta)


def scene_done(book, sid, a, b):
    import scene_clock
    return scene_clock.done_by(book.pr, sid, a, b, book.fps)


def camdiv(inner):
    return f'<div data-part="cam" style="position:absolute;inset:0">{inner}</div>'


def frame_of(k, edge=0, edge_col="#fff", radius=None, shadow=None):
    """the css of a frame round a picture"""
    r, s = KIT["card"]["radius"] if radius is None else radius, KIT["card"]["shadow"] if shadow is None else shadow
    return f"border-radius:{r}px;overflow:hidden;" + (f"border:{edge}px solid {edge_col};" if edge else "") + (f"box-shadow:{s};" if s else "")
