"""common.py - what all devices and scenes of this kit share. The channel's values stand in kit.json beside this file (colours, font files, marker, camera, blur, card):
change them there, once, and every device follows. A device file begins with `from common import *`; when something is missing here, write it in your own file.

A device is a function that writes one shot: name(book, sid, a, b, CONTENT, ref=(clip, second), **meta), a and b in frames, all other times in seconds of the shot.
Five are here, to call as they are or to copy into your own file and change:
    page_marked(book, sid, a, b, "captures/NAME.png", [("the quoted words", .4, 1.6)])     a real page, out of focus but for the marked lines, camera on them
    words_typed(book, sid, a, b, [("The", .1), ("end.", .4)])                             a sentence that types itself on the voice
    person_front(book, sid, a, b, "person_cut.png", "office.jpg")                          a cut-out in front of its own blurred world
    picture_card(book, sid, a, b, "photo.jpg")                                             a photo, or a clip, on a card
    footage(book, sid, a, b, [("clip", .5)])                                               full frame, always moving; two clips = a cut in the middle

All bricks with their call in one line, and one finished device to copy: BRICKS.md of the pack.
Times:  in_time(book, sid, a, b, WHAT) = the same texts or markers, all complete before the next picture comes in (the five devices do it by themselves)
Bricks (HTML):  flat(colour)  dusk(book, picture)  behind(book, picture or clip)  picture(book, picture or clip, part)  shade(k)  page(...)  pen(...)  typed(...)  soft(...)  panel(...)  cutout(...)
        drawn(part, points, t0, t1) with smooth(points), ring(box), thread(p, q)   words_at(...) = the real times of a phrase   cropped(...) = a file cut to a shape
Moves (JS, call them in draw(t)):
    aim(el, t, K)            the camera: K = keys(...), it puts a point of the picture on a point of the frame, goes through all its keys in one curve and never stops
    drift(el, t, k)          grows by k a second as long as the shot lasts (a ground slower than what stands before it); in a long shot slower, so that nothing leaves the
                             frame: at most 12 % in all, or "most" of `camera` in kit.json
    enter(el, t, on, how)    'rise', 'scale', 'fade', 'none' (default: kit.json "enter"); at on = 0 it is there already when the shot arrives by a two-sided change
    typing(t), pagefx(t)     the letters of typed(), the focus and the markers of page() and pen()
    softly(t), drawing(t)    the words of soft(), the lines of drawn()
    curve(T, Y, t)           the value at t on one smooth curve through what you measured: seconds T, values Y (Python has the same function)
All of them accept t < 0: a two-sided change of picture (scripts/lib/transitions.py: meta arrive="whip l") lets the shot run before its cut.
No vignette, grain or colour fringe in a page: finish_film.py lays them over the whole film.
"""
import html as _h
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _s in (os.environ.get("VSR_SCRIPTS"), r"@SCRIPTS@", *(p / q for p in HERE.parents for q in ("scripts", "skill/scripts"))):
    if _s and (Path(_s) / "shotbook.py").exists():
        sys.path[:0] = [str(_s), str(Path(_s) / "lib"), str(HERE)]
        break
else:
    sys.exit("common.py: the skill's scripts are not where they were: set VSR_SCRIPTS to its scripts folder")
from PIL import Image, ImageFilter, ImageFont  # noqa: E402
from calm import calm, fine, quiet  # noqa: E402,F401
from scenekit import cutclip, find, lit, load_words, melts  # noqa: E402,F401
from shotbook import Book, card, chars, layer, svgblur, vid  # noqa: E402,F401
import scene_clock  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
PACK = HERE.parent / "assets"                      # the pack's own files: fonts, textures
KIT = json.loads((HERE / "kit.json").read_text(encoding="utf-8"))
C, MARK, CAM = KIT["colours"], KIT["marker"], KIT["camera"]
# values a kit.json from before may not have yet
DUSK = {"picture": "", "depth": 5.0, "speck": 60, **KIT.get("dusk", {})}
SHADE = {"k": .5, "inner": 52, "power": 1.3, "colour": "0,0,0", **KIT.get("shade", {})}
SOFT = {"step": .16, "come": .42, "blur": 13, "shift": [26, 0], "glow": 0, **KIT.get("soft", {})}
LINE = {"colour": "", "px": 3.2, "glow": 0, **KIT.get("line", {})}


# ------------------------------------------------------------------------------------------------- files, type, time
def made(A, out, src):
    """is the copy `out` there, and made from the picture that lies under this name now? A photo that was changed behind its old name gets new copies"""
    o, s = Path(A) / out, Path(A) / src
    return o.exists() and (not s.exists() or o.stat().st_mtime >= s.stat().st_mtime)


def asset(book, name):
    """a file of the pack, of the ready material ("photo/moon_flag.jpg"), or a path, brought into the project's assets once. -> its name there"""
    A = Path(book.pr) / "assets"
    p = next((q for q in (A / name, PACK / name, Path(name), HERE.parent / "material" / name) if q.is_file()), None)
    if not p:
        sys.exit(f"{name}: not in {A}, not in {PACK}, not in {HERE.parent / 'material'}")
    here = A / p.name
    if not here.exists() or not here.samefile(p) and p.stat().st_mtime > here.stat().st_mtime:       # also when it was cut again behind its old name
        A.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, A / p.name)
    return p.name


def family(role):
    """what to write after font-family: for a role of kit.json"""
    return role if KIT["fonts"].get(role) else f"var(--font-{role},sans-serif)"


def width(role, size, text, weight=None):
    """px a line of type is wide (0 when the role has no font file yet)"""
    f = KIT["fonts"].get(role)
    if not f:
        return 0
    t = ImageFont.truetype(str(PACK / f), 200)
    try:
        if weight:
            t.set_variation_by_axes([weight if x["name"] in (b"Weight", "Weight") else x["default"] for x in t.get_variation_axes()])
    except OSError:                                # no variable font
        pass
    return t.getlength(text) * size / 200


def fit(role, size, text, room, weight=None):
    """the size at which the longest line of a text fits in `room` px, never above `size`"""
    w = max(width(role, size, x, weight) for x in text.split("\n"))
    return size if w <= room else int(size * room / w)


def words_at(words, phrase, a, fps=30, after=0.0):
    """[(word as written in `phrase`, second of the shot it is said), ...]. words = words.json of the film, a = first frame of the shot"""
    W = load_words(words)
    s = find(phrase, a / fps + after, words=W)
    i = next(k for k, w in enumerate(W) if w["start"] == s)
    return [(x, round(W[i + n]["start"] - a / fps, 3)) for n, x in enumerate(phrase.split())]


def in_time(book, sid, a, b, what, kind="text"):
    """texts or markers whose wanted times are those of the voice -> the same, complete 0.5 s before the next picture begins to come in (0.3 s in a shot under 2 s):
    earlier by .25 s at most, then faster, never too fast to read; where that is not enough it says so in one line. what = [(word, second), ...] for typed(), or
    [(text or boxes, t0, t1, ...), ...] for page() (kind="marker") and for typed(text, t0, t1). kind="soft": the words of soft(). Use it in every device of your own"""
    by, _ = scene_clock.done_by(book.pr, sid, a, b, book.fps)
    return scene_clock.settle(what, by - dict(text=KIT["type"]["fade"], soft=SOFT["come"]).get(kind, 0), "text" if kind == "soft" else kind, name=sid)


def paced(text, on=0.0, step=None):
    """a string -> [(word, second), ...], one word each `step` seconds (kit.json "soft"), for a text that no voice says"""
    return [(w, round(on + i * (SOFT["step"] if step is None else step), 3)) for i, w in enumerate(re.findall(r"\S+\n?", text))]


# ------------------------------------------------------------------------------------------------- grounds
def flat(col=None):
    return f'<div style="position:absolute;inset:0;background:{col or C["ground"]}"></div>'


def dusk(book, src=None, grid=0, part="far", colour=None, depth=None):
    """a dark ground with a real surface in it: src = a photo of cloth, paper, soil, a worn wall (kit.json "dusk" "picture"), however bright. Only its texture is kept and laid as a trace on the kit's ground
    colour: depth = how strong (3 to 9 levels of 255). grid = px between thin lines (120 for a curve or a chart), 0 = none. Made once, larger than the frame: drift(get('far'),t) may move it"""
    from PIL import ImageChops, ImageColor, ImageStat
    src, depth, col = src or DUSK["picture"], depth or DUSK["depth"], ImageColor.getrgb(colour or C["ground"])[:3]
    lines = (f'<div style="position:absolute;inset:-60px;background:repeating-linear-gradient(0deg,rgba(255,255,255,.10) 0 2px,transparent 2px {grid}px),repeating-linear-gradient(90deg,rgba(255,255,255,.10) 0 2px,transparent 2px {grid}px)"></div>' if grid else "")
    if not src:
        return f'<div data-part="{part}" style="position:absolute;inset:0">{flat(colour)}{lines}</div>'
    A, n = Path(book.pr) / "assets", asset(book, src)
    out = f"{Path(n).stem}_dusk{'%02x%02x%02x' % col}_{round(10 * depth)}.jpg"
    if not made(A, out, n):
        g = Image.open(A / cropped(book, src, 2040, 1200)).convert("L")
        d = ImageChops.subtract(g, g.filter(ImageFilter.GaussianBlur(24)), 1, 128)                       # the surface without its light
        k = depth / max(1, ImageStat.Stat(d).stddev[0])
        top = DUSK["speck"]
        Image.merge("RGB", [d.point([max(0, min(255, round(c + max(-2.5 * depth, min(top, (v - 128) * k))))) for v in range(256)]) for c in col]).save(A / out, quality=94)
    return f'<div data-part="{part}" style="position:absolute;inset:0;background:{colour or C["ground"]}"><img src="assets/{out}" style="position:absolute;left:-60px;top:-60px;width:2040px;height:1200px">{lines}</div>'


def shade(k=None, inner=None, colour=None, power=None, part="shade"):
    """light that falls to the edges, the last layer over a page, a wall or a photo of a channel that lights them so (kit.json "shade"): k = how dark the corner is (a page .3, a photo .55, a dark scene .8),
    inner = where it begins, in %. Not over full-frame film: the vignette of the film is made by finish_film.py"""
    k, inner, colour, p = (v if v is not None else SHADE[n] for v, n in ((k, "k"), (inner, "inner"), (colour, "colour"), (power, "power")))
    stops = ",".join(f"rgba({colour},{k * (i / 10) ** p:.3f}) {inner + (100 - inner) * i / 10:.1f}%" for i in range(11))
    return f'<div data-part="{part}" style="position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse 72% 78% at 50% 50%,{stops})"></div>'


def cropped(book, src, w, h, focus=(.5, .5), zoom=1.0, blur=0, light=1.0, grey=False, k=1.0):
    """a photo cut once to the shape w x h round its point `focus` (0 to 1 from the left and from the top), 1/zoom of the largest cut that fits. -> the name of the file; blur (px), light and grey cost nothing at the render"""
    A, n = Path(book.pr) / "assets", asset(book, src)
    tag = "_".join(str(round(v)) for v in (w * k, h * k, 100 * focus[0], 100 * focus[1], 100 * zoom)) + (f"_b{blur}" if blur else "") + (f"_l{round(100 * light)}" if light != 1 else "") + ("_g" if grey else "")
    out = f"{Path(n).stem}_{tag}.jpg"
    if not made(A, out, n):
        im = Image.open(A / n)
        if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getchannel("A").getextrema()[0] < 250:
            sys.exit(f"{src}: a cut-out is not cropped, use cutout()")
        im = im.convert("RGB")
        cw = min(im.width, im.height * w / h) / zoom
        ch = min(cw * h / w, im.height)                                         # a hair more than the picture has, by rounding: PIL refuses the box
        x, y = min(max(0, focus[0] * im.width - cw / 2), im.width - cw), min(max(0, focus[1] * im.height - ch / 2), im.height - ch)
        if cw < .55 * w:
            print(f"LOOK {src}: only {cw:.0f} real px for a width of {w:.0f}, it will be soft")
        im = im.resize((round(w * k), round(h * k)), Image.LANCZOS, box=(x, y, x + cw, y + ch))
        im = im.convert("L").convert("RGB") if grey else im
        im = quiet(im, k)                                                      # an engraving, a map, a barcode: lines finer than the film can show would flicker under the push
        im = im.filter(ImageFilter.GaussianBlur(blur * k)) if blur else im
        (im.point(lambda v: min(255, round(v * light))) if light != 1 else im).save(A / out, quality=93)
    return out


def picture(book, src, part="pic", focus=(.5, .5), zoom=1.0, blur=0, light=1.0, grey=False, dur=0.0, clip_in=0.0, wins=None, style="", start=0.0):
    """a photo of any shape that fills the frame, with room round it for a push: focus = the point that stays in the frame. A clip: dur = how long it is seen, clip_in = its second, wins = a list that takes its
    window for meta (windows=wins); a soft or dark clip is behind(). A clip that comes in later has start = the second it is first seen: begun with the shot it runs out and stands still. Move it with drift(get(part),t)"""
    at = "position:absolute;left:-96px;top:-54px;width:2112px;height:1188px;"
    if str(src).endswith(".mp4"):
        if blur or grey or light != 1 or not dur:
            sys.exit(f"picture({src}): a clip needs dur= and stays as it is; for a soft or dark one use behind()")
        n = asset(book, src)
        if wins is not None:
            wins.append(dict(src=f"assets/{n}", at=round(start, 5), **{"in": clip_in, "out": round(clip_in + dur, 3)}))
        inner = vid(Path(n).stem, part + "v", start, dur, clip_in, f"{at}object-fit:cover;object-position:{100 * focus[0]:.0f}% {100 * focus[1]:.0f}%", 1, n)
    else:
        inner = f'<img src="assets/{cropped(book, src, 2112, 1188, focus, zoom, blur, light, grey)}" style="{at}">'
    return f'<div data-part="{part}" style="position:absolute;inset:0;{style}">{inner}</div>'


def behind(book, src, part="far", blur=None, light=None, start=0.0, dur=None, clip_in=0.0):
    """a picture (or a clip: .mp4, shown from clip_in) as a soft ground. It is blurred once, small, so it costs nothing at the render"""
    b, l = KIT["behind"]["blur"] if blur is None else blur, KIT["behind"]["light"] if light is None else light
    A, p = Path(book.pr) / "assets", Path(asset(book, src))
    out = f"{p.stem}_far{round(b)}_{round(100 * l)}{'.mp4' if p.suffix == '.mp4' else '.jpg'}"
    at = "position:absolute;left:-96px;top:-54px;width:2112px;height:1188px;object-fit:cover"
    if not made(A, out, p.name):
        if p.suffix == ".mp4":
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(A / p), "-an", "-vf", f"scale=640:360:force_original_aspect_ratio=increase,crop=640:360,gblur=sigma={b / 3:.2f},"
                            f"colorchannelmixer=rr={l}:gg={l}:bb={l}", "-c:v", "libx264", "-crf", "14", "-g", "15", "-pix_fmt", "yuv420p", str(A / f".{os.getpid()}_{out}")], check=True)
            os.replace(A / f".{os.getpid()}_{out}", A / out)                                  # whole or not there, a name of its own: two makers at once broke each other's file
        else:
            im = Image.open(A / p).convert("RGB")
            k = 960 / im.width
            im.resize((960, max(1, round(im.height * k))), Image.LANCZOS).filter(ImageFilter.GaussianBlur(b / 2)).point(lambda v: round(v * l)).save(A / out, quality=93)
    if p.suffix == ".mp4":
        return f'<div data-part="{part}" style="position:absolute;inset:0">{vid(Path(out).stem, part + "v", start, dur, clip_in, at, 1, str(p))}</div>'
    return f'<div data-part="{part}" style="position:absolute;inset:0"><img src="assets/{out}" style="{at}"></div>'


# ------------------------------------------------------------------------------------------------- a captured page
class Page(dict):
    """a capture in the project: img, w, h, and the real boxes of its phrases, one per line"""

    def lines(self, what):
        """a phrase of the capture's record, one box (x0, y0, x1, y1) or a list of boxes -> [box, ...]"""
        if not isinstance(what, str):
            return [tuple(what)] if isinstance(what[0], (int, float)) else [tuple(b) for b in what]
        n = lambda s: re.sub(r"\W+", " ", s.lower()).strip()
        got = self["boxes"].get(what) or next((v for k, v in self["boxes"].items() if n(k) == n(what)), None)
        if not got:
            sys.exit(f"{self['img']}: no boxes for {what!r}. It has: {'; '.join(self['boxes']) or 'none'}. Capture it with --find \"{what}\"")
        return got


def column(book, P, boxes):
    """(x0, x1): the whole lines of the page in which these boxes stand, so that the camera cuts none of them at its start or end"""
    im = Image.open(Path(book.pr) / "assets" / P["img"]).convert("L")
    x0, x1 = min(b[0] for b in boxes), max(b[2] for b in boxes)
    for _, a, _, e in boxes:
        band = im.crop((0, max(0, round(a)), P["w"], min(P["h"], round(e))))
        paper = max(range(256), key=band.histogram().__getitem__)
        ink = band.point(lambda v: 255 if abs(v - paper) > 60 else 0).resize((P["w"], 1), Image.BOX).tobytes()
        gap = 1.3 * (e - a)                          # wider than any space between two words: there the line ends
        for way in (-1, 1):
            x = last = int(x0 if way < 0 else min(x1, P["w"] - 1))
            while 0 <= x < P["w"] and abs(x - last) < gap:
                if ink[x]:
                    last = x
                x += way
            x0, x1 = min(x0, last), max(x1, last)
    return x0, x1


def capture(book, file, near=None, tall=2600):
    """NAME.png with its NAME.json (source.py capture page --find, or source_queue.py) -> Page. A long page: near = a phrase, only `tall` px round it are kept"""
    src = next((q for q in (Path(file), Path(book.pr) / "assets" / file, PACK / file) if q.is_file()), None) or sys.exit(f"{file}: no such capture")
    j = next((q for q in (src.with_suffix(".json"), src.with_name(src.stem.removesuffix("_full") + ".json")) if q.is_file()), None)
    d = json.loads(j.read_text(encoding="utf-8")) if j else {}
    boxes = {k: [(x, y, x + w, y + h) for x, y, w, h in v] for k, v in (d.get("boxes") or d.get("boxes_px") or {}).items() if v}
    with Image.open(src) as im:
        W, H = im.size
    P = Page(img=src.name, w=W, h=H, boxes=boxes)
    A = Path(book.pr) / "assets"
    A.mkdir(parents=True, exist_ok=True)
    y0 = 0
    if H > tall and near:
        L = P.lines(near)
        y0 = round(min(max(0, (L[0][1] + L[-1][3] - tall) / 2), H - tall))
        P["img"], P["h"] = f"{src.stem}_y{y0}.png", tall
        P["boxes"] = {k: [(a, b - y0, c, e - y0) for a, b, c, e in v] for k, v in boxes.items() if v[0][1] >= y0 and v[-1][3] <= y0 + tall}
    elif H > 8000:
        sys.exit(f"{src.name} is {H} px high: say near=\"a phrase\", no browser shows such a picture sharp")
    if not made(A, P["img"], src):
        Image.open(src).convert("RGB").crop((0, y0, W, y0 + P["h"])).save(A / P["img"])
    (A / P["img"]).with_suffix(".json").write_text(json.dumps(dict(file=P["img"], page=d.get("page"), size=[P["w"], P["h"]], boxes={k: [[a, b, c - a, e - b] for a, b, c, e in v] for k, v in P["boxes"].items()})),
                                                   encoding="utf-8")          # edge_check.py follows the marked words with it
    return P


def grounds(L):
    """grey page (h, w) -> each row's own paper (h, 1) and which rows are a ruled line. A line of text can fill the page: the row of its letter feet is mostly ink and would be taken for a dark bar,
    a thin grey rule across the picture. So a row that is unlike the rows round it takes their paper"""
    import numpy as np
    m, k = np.median(L, axis=1), 20
    near = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(m, k, mode="edge"), 2 * k + 1), axis=1)
    odd = np.abs(near - m) > 60
    return np.where(odd, near, m)[:, None], odd & ((np.abs(L - m[:, None]) < 24).mean(axis=1) > .86)


def ghost(book, P, hide=(), colour="#ffffff"):
    """a page without its paper, for its real words over a dark picture: its own letters in one colour on nothing, its ruled lines and what lies in the boxes `hide` left out -> PNG name"""
    import numpy as np
    A, out = Path(book.pr) / "assets", f"{Path(P['img']).stem}_ghost_{colour.strip('#')}.png"
    if hide or not made(A, out, P["img"]):
        L = np.asarray(Image.open(A / P["img"]).convert("L")).astype(float)
        g, rule = grounds(L)
        al = np.clip((np.where(g > 128, (g - L) / np.maximum(g, 1), .38 * (L - g) / np.maximum(255 - g, 1)) - .06) / .8, 0, 1)
        al[rule] = 0
        for x0, y0, x1, y1 in hide:
            al[round(y0):round(y1), round(x0):round(x1)] = 0
        im = Image.new("RGBA", (L.shape[1], L.shape[0]), colour)
        im.putalpha(Image.fromarray((al * 255).astype("uint8")))
        im.save(A / out)
    return out


def page(book, part, P, marks=(), focus=None, zoom=1.0, colour=None, letters=None):
    """the page (1 px of it = 1 px, move it with aim()), out of focus but for some lines, with a marker that runs over the real lines of a phrase.
    marks = [(phrase or boxes, t0, t1[, colour]), ...]: from its first letter at t0 to its last at t1, one line after the other
    focus = [(phrase or boxes, t_in, t_out), ...]; None = the marked phrases, from the start; () = the whole page is sharp. t_out None = to the end
    zoom = the usual zoom of the camera on it, so that blur and marker have the size of kit.json on the screen"""
    A = Path(book.pr) / "assets"
    img = lambda f: f'<img src="assets/{f}" style="position:absolute;left:0;top:0;width:{P["w"]}px;height:{P["h"]}px;display:block">'
    focus = [(m[0], -9, None) for m in marks] if focus is None else focus
    o = img(P["img"])
    if focus:
        soft = f"{Path(P['img']).stem}_soft{KIT['focus']['blur'] / zoom:.1f}.jpg"
        if not made(A, soft, P["img"]):
            Image.open(A / P["img"]).convert("RGB").filter(ImageFilter.GaussianBlur(KIT["focus"]["blur"] / zoom)).save(A / soft, quality=92)
        o = img(soft)
    f = KIT["focus"]["edge"] / zoom
    for what, a, b in focus:
        for x0, y0, x1, y1 in P.lines(what):
            x, y, w, h = x0 - 1.6 * f, y0 - f, x1 - x0 + 3.2 * f, y1 - y0 + 2 * f
            g = lambda d: f"linear-gradient({d}deg,transparent 0,#000 {f:.1f}px,#000 calc(100% - {f:.1f}px),transparent 100%)"
            o += (f'<div class="pf" data-a="{a}" data-b="{1e6 if b is None else b}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;overflow:hidden;'
                  f'-webkit-mask-image:{g(90)},{g(180)};-webkit-mask-composite:source-in;mask-composite:intersect"><div style="position:absolute;left:{-x:.1f}px;top:{-y:.1f}px">{img(P["img"])}</div></div>')
    o += pen(book, P, marks, zoom, colour, letters)
    return f'<div data-part="{part}" style="position:absolute;left:0;top:0;width:{P["w"]}px;height:{P["h"]}px">{o}</div>'


def pen(book, P, marks, zoom=1.0, colour=None, letters=None, tip=None, high=None):
    """the marker alone, for a page you build yourself (lay it into the same box as the page): marks = [(phrase or boxes, t0, t1[, colour]), ...]. Moves with pagefx(t).
    tip = px on the screen in which the head of the stroke is still pale (kit.json "marker" "tip", 0 = a hard edge); high = height of the bar as a share of the line pitch, a white line stays between two (None = by "pad")"""
    A, o = Path(book.pr) / "assets", ""
    tip, high = MARK.get("tip", 0) if tip is None else tip, MARK.get("high") if high is None else high
    for what, t0, t1, *col in marks:
        L, col, lt = P.lines(what), (col or [colour or MARK["colour"]])[0], letters or MARK["letters"]
        px, py = (v / zoom for v in MARK["pad"])
        total, t = sum(x1 - x0 for x0, _, x1, _ in L), t0
        pitch = min((q[1] - p[1] for p, q in zip(L, L[1:]) if q[1] - p[1] > 5), default=1.25 * (L[0][3] - L[0][1]))
        for n, (x0, y0, x1, y1) in enumerate(L):           # neighbours meet half way at most: no line of the marker eats the letters of the next
            up = y0 - py if not n else max(y0 - py, (L[n - 1][3] + y0) / 2)
            dn = y1 + py if n + 1 == len(L) else min(y1 + py, (y1 + L[n + 1][1]) / 2)
            if high:
                up, dn = (y0 + y1 - high * pitch) / 2, (y0 + y1 + high * pitch) / 2
            b = [max(0, round(x0 - px)), max(0, round(up)), min(P["w"], round(x1 + px)), min(P["h"], round(dn))]
            e = t + (t1 - t0) * (x1 - x0) / total
            words = f"{what if isinstance(what, str) else 'marked'}{f' (line {n + 1})' if n else ''}"
            at = f"position:absolute;left:{b[0]}px;top:{b[1]}px;width:{b[2] - b[0]}px;height:{b[3] - b[1]}px;clip-path:inset(0 100% 0 0)"
            ink = f'<img src="assets/{lit(P["img"], b, col, lt, A)}" style="position:absolute;inset:0;width:100%;height:100%;display:block">'
            o += f'<div class="pl" style="{at};opacity:0">{ink}</div>' if tip else ""
            o += f'<div class="pm" data-mark="{_h.escape(words, quote=True)}" data-a="{t:.3f}" data-b="{e:.3f}"' + (f' data-w="{b[2] - b[0]}" data-e="{tip / zoom:.0f}"' if tip else "") + f' style="{at}">{ink}</div>'
            t = e
    return o


# ------------------------------------------------------------------------------------------------- words, cards, cut-outs
def typed(text, on=0.0, end=None, role="body", size=64, colour=None, style=""):
    """text that is uncovered while it is said. text = [(word, second), ...] from words_at(), a word may end with \\n; or one string typed from `on` to `end`.
    With a list, `end` = the second at which its last letter must be there (words_typed() takes it from the plan).
    By letter or by word and how soft: kit.json "type"."""
    K, toks = KIT["type"], []
    if isinstance(text, str):
        end = on + .045 * len(text) if end is None else end
        st, p = (end - on) / max(1, len(text)), 0
        for w in re.findall(r"\S+\n?", text):
            toks.append((w, on + p * st, st))
            p += len(w) + 1
    else:
        for i, (w, s) in enumerate(text):
            n = max(1, len(w.strip()))
            room = text[i + 1][1] - s if i + 1 < len(text) else .055 * n if end is None else min(.055 * n, max(scene_clock.LETTER * n, end - s))
            toks.append((w, s, max(0, min(room, .07 * n) / n)))
    out = []
    for w, s, st in toks:
        out.append('<span style="white-space:nowrap">' + "".join(f'<span class="tc" data-on="{s + (i * st if K["by"] == "letter" else 0):.3f}" style="opacity:0">{_h.escape(c)}</span>' for i, c in enumerate(w.strip())) + "</span>"
                   + ("<br>" if w.endswith("\n") else " "))
    return f'<div class="ty" style="font-family:{family(role)};font-size:{size}px;line-height:1.22;color:{colour or C["text"]};{style}">{"".join(out).rstrip()}</div>'


def soft(text, on=0.0, step=None, role="title", size=70, weight=500, colour=None, hits=None, by="word", style=""):
    """words (by="letter": letters) that come out of a blur one after the other. text = in_time(book, sid, a, b, words_at(...) or paced("a string", on), "soft"), or a plain string when time is no matter.
    A word may end with \\n; hits = {"word": colour}. How long, how soft, from where, glow: kit.json "soft". Moves with softly(t)"""
    toks, hits = paced(text, on, step) if isinstance(text, str) else text, hits or {}
    out = []
    for i, (w, s) in enumerate(toks):
        word, room = w.strip(), (toks[i + 1][1] - s if i + 1 < len(toks) else .3)
        col = hits.get(word) or hits.get(word.strip(".,!?:;"))
        one = lambda c, t: f'<span class="sw" data-on="{t:.3f}" style="display:inline-block;opacity:0">{_h.escape(c)}</span>'
        inner = one(word, s) if by == "word" else "".join(one(c, s + j * min(.05, max(0, room) / len(word))) for j, c in enumerate(word))
        out.append(f'<span style="white-space:nowrap{f";color:{col}" if col else ""}">{inner}</span>' + ("<br>" if w.endswith("\n") else " "))
    glow = f'text-shadow:0 0 {size * .35:.0f}px rgba(255,255,255,{SOFT["glow"]});' if SOFT["glow"] else ""
    return f'<div class="soft" style="font-family:{family(role)};font-weight:{weight};font-size:{size}px;line-height:1.18;color:{colour or C["text"]};{glow}{style}">{"".join(out).rstrip()}</div>'


def curve(T, Y, t):
    """the value at t on one smooth curve through measured points: seconds T, values Y. No overshoot, no stop on the way; the page has the same curve(T, Y, t)"""
    n = len(T)
    if t <= T[0] or t >= T[-1]:
        return Y[0] if t <= T[0] else Y[-1]
    h = [q - p for p, q in zip(T, T[1:])]
    d = [(q - p) / g for p, q, g in zip(Y, Y[1:], h)]

    def m(i):
        if i in (0, n - 1):
            return d[min(i, n - 2)]
        p, q = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        return 0 if d[i - 1] * d[i] <= 0 else (p + q) / (p / d[i - 1] + q / d[i])
    i = next(k for k in range(n - 1) if t <= T[k + 1])
    u = (t - T[i]) / h[i]
    return (2 * u**3 - 3 * u**2 + 1) * Y[i] + (u**3 - 2 * u**2 + u) * h[i] * m(i) + (3 * u**2 - 2 * u**3) * Y[i + 1] + (u**3 - u**2) * h[i] * m(i + 1)


def smooth(points, step=8):
    """a smooth line exactly through points [(x, y), ...] -> more points, one each `step` px, for drawn(). It never goes above the highest or below the lowest real point between two of them when x only grows (a chart, a
    timeline); any other way (a road on a map) is as smooth, by its length"""
    P = [tuple(map(float, p[:2])) for p in points]
    if len(P) < 3:
        return P
    X, Y, L = [p[0] for p in P], [p[1] for p in P], [0.0]
    for p, q in zip(P, P[1:]):
        L.append(L[-1] + max(1e-6, math.dist(p, q)))
    n = max(2, round(L[-1] / step))
    way = lambda V: sorted({*V, *(V[0] + (V[-1] - V[0]) * i / n for i in range(1, n))})                # the real points are always among them
    if all(q > p for p, q in zip(X, X[1:])):
        return [(x, curve(X, Y, x)) for x in way(X)]
    return [(curve(L, X, v), curve(L, Y, v)) for v in way(L)]


def ring(x0, y0, x1, y1, pad=.16, turn=384, start=-28):
    """points of a pen stroke once round a box (a face, a word), its end a little past its beginning -> for drawn()"""
    rx, ry = (x1 - x0) * (.5 + pad), (y1 - y0) * (.5 + pad)
    return [((x0 + x1) / 2 + rx * r * math.cos(g), (y0 + y1) / 2 + ry * r * math.sin(g)) for g, r in ((math.radians(start + turn * i / 120), 1 + .05 * (i / 120 - .5)) for i in range(121))]


def thread(p, q, slack=.05):
    """points of a thread between two pins that hangs a little: slack = how deep, as a share of its length (0 = tight) -> for drawn()"""
    d = slack * math.hypot(q[0] - p[0], q[1] - p[1])
    return [(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u + 4 * d * u * (1 - u)) for u in (i / 40 for i in range(41))]


def drawn(part, points, t0, t1, colour=None, px=None, glow=None, head=0, w=1920, h=1080):
    """a line that draws itself from its first point at t0 to its last at t1, one clean stroke (t1 <= t0: it is there). points = smooth(...), ring(...), thread(...) or your own, in px of the layer it lies in.
    glow = px of light round it, head = px of a dot that runs at its end (0 = none); colour, px, glow: kit.json "line". Moves with drawing(t)"""
    col, px, glow = colour or LINE["colour"] or C["accent"], px or LINE["px"], LINE["glow"] if glow is None else glow
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    line = lambda width, more="": f'<path class="dl" data-a="{t0:.3f}" data-b="{t1:.3f}" d="{d}" pathLength="1" stroke-dasharray="1 2" stroke-dashoffset="1" fill="none" stroke="{col}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" style="visibility:hidden{more}"/>'
    return (f'<svg data-part="{part}" width="{w}" height="{h}" style="position:absolute;left:0;top:0;overflow:visible">' + (line(px * 2.4, f";filter:blur({glow}px);opacity:.75") if glow else "") + line(px)
            + (f'<circle class="dh" r="{head / 2}" fill="{col}" style="visibility:hidden"/>' if head else "") + "</svg>")


def panel(part, inner, x, y, w, h, bg="#fff", style=""):
    """a card: its corners, edge light and shadow are those of kit.json"""
    k = KIT["card"]
    edge = f"0 0 0 {k['edge_px']}px {k['edge']}," if k["edge"] else ""
    return (f'<div data-part="{part}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;border-radius:{k["radius"]}px;background:{bg};overflow:hidden;'
            f'box-shadow:{edge}{k["shadow"]};{style}">{inner}</div>')


def steady(book, src, h):
    """a cut-out with lines finer than the film can show (a banknote, an engraving), h px high in the frame: its calm copy, 1.5 px for one of the film. Every other one: the file itself. -> the file name"""
    A, n = Path(book.pr) / "assets", Path(asset(book, src)).name
    out = f"{Path(n).stem}_calm{round(h)}.png"
    if made(A, out, n):
        return out
    im = Image.open(A / n).convert("RGBA")
    k = min(1, 1.5 * h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS) if k < 1 else im
    s = im.height / h
    if s <= .75 or not fine(im, s):
        return n
    calm(im, s).save(A / f".{os.getpid()}_{out}")
    os.replace(A / f".{os.getpid()}_{out}", A / out)
    return out


def cutout(book, part, src, h, x=960, foot=None):
    """a cut-out h px high, x = its middle, foot = where it ends below. One whose photo was cropped below always ends under the edge of the frame"""
    im = Image.open(Path(book.pr) / "assets" / asset(book, src)).convert("RGBA")
    al = im.getchannel("A")
    if al.getextrema()[0] > 250:
        sys.exit(f"{src}: nothing in it is transparent, it is no cut-out (source.py cutout)")
    box = al.getbbox()
    h = min(h, 1700 * im.height / (box[2] - box[0]))           # a wide thing: whole in the frame
    k = h / im.height
    w, mid = k * im.width, k * (box[0] + box[2]) / 2
    row = al.crop((0, box[3] - 2, im.width, box[3] - 1)).histogram()
    flat_foot = sum(row[128:]) > .3 * (box[2] - box[0])
    foot = (1080 + .05 * h if flat_foot else 1040) if foot is None else foot
    if flat_foot and foot < 1080 + .03 * h:
        print(f"LOOK {src}: its photo is cut straight below, and that edge is in the frame: foot={1080 + .05 * h:.0f}")
    return (f'<div data-part="{part}" style="position:absolute;left:{x - mid:.1f}px;top:{foot - box[3] * k:.1f}px;width:{w:.1f}px;height:{h:.1f}px;transform-origin:{mid:.1f}px {box[3] * k:.1f}px;'
            f'filter:{KIT["cutout"]["shadow"]}"><img src="assets/{steady(book, src, h)}" style="position:absolute;inset:0;width:100%;height:100%"></div>')


# ------------------------------------------------------------------------------------------------- moves
def grown(book, a, b):
    """how much bigger a picture is at the end of the shot than at its start, by the push alone: words get that much room"""
    return math.exp(CAM["push"] * (b - a) / book.fps)


def keys(*K):
    """camera keys for aim(): (t, x, y) = the point of the picture in the middle of the frame, then any of s= (zoom), at=(frame x, y), rx, ry, rz as a dict:
    keys((0, 700, 300), (1.4, 900, 380, dict(s=1.2, ry=-3))). What is left out stays as in the key before"""
    v, out = dict(x=0, y=0, s=1.0, rx=0, ry=0, rz=0, ax=960, ay=540), []
    for t, x, y, *more in K:
        d = dict(more[0]) if more else {}
        if "at" in d:
            d["ax"], d["ay"] = d.pop("at")
        v = {**v, "x": x, "y": y, **d}
        out.append([round(t, 3)] + [round(float(v[k]), 4) for k in ("x", "y", "s", "rx", "ry", "rz", "ax", "ay")])
    if any(b[0] <= a[0] for a, b in zip(out, out[1:])):
        sys.exit(f"keys(): the times do not go up: {[k[0] for k in out]}")
    return json.dumps(out)


JS = r"""
const CK=%s;
/* one smooth curve through all keys (monotone cubic): no stop at a key unless the move turns round there. After the last key, and under everything, a push and a sway that never end */
function aim(el,t,K,o){o=o||{};const n=K.length,T=K.map(k=>k[0]),v=[];
 for(let j=1;j<9;j++){const Y=K.map(k=>j===3?Math.log(k[j]):k[j]);if(n===1||t<=T[0]){v[j]=Y[0]}else if(t>=T[n-1]){v[j]=Y[n-1]}else{
   const d=[];for(let i=0;i<n-1;i++)d.push((Y[i+1]-Y[i])/(T[i+1]-T[i]));
   const m=i=>{if(i===0||i===n-1)return 0;const a=d[i-1],b=d[i];if(a*b<=0)return 0;const h=T[i+1]-T[i],g=T[i]-T[i-1],p=2*h+g,q=h+2*g;return (p+q)/(p/a+q/b)};
   let i=0;while(t>T[i+1])i++;const h=T[i+1]-T[i],u=(t-T[i])/h,u2=u*u,u3=u2*u;v[j]=(2*u3-3*u2+1)*Y[i]+(u3-2*u2+u)*h*m(i)+(3*u2-2*u3)*Y[i+1]+(u3-u2)*h*m(i+1)}}
 const W=(o.sway===undefined?CK.sway:o.sway),w=o.seed||0,s=Math.exp(v[3]+(o.push===undefined?CK.push:o.push)*t);
 const rx=v[4]+W*1.1*Math.sin(t*.55+w),ry=v[5]+W*1.7*Math.sin(t*.43+1.3+w),rz=v[6]+W*.3*Math.sin(t*.37+.5+w);
 el.style.transformOrigin=v[1].toFixed(2)+'px '+v[2].toFixed(2)+'px';
 el.style.transform='translate('+(v[7]-v[1]).toFixed(2)+'px,'+(v[8]-v[2]).toFixed(2)+'px) perspective('+CK.perspective+'px) rotateX('+rx.toFixed(3)+'deg) rotateY('+ry.toFixed(3)+'deg) rotateZ('+rz.toFixed(3)+'deg) scale('+s.toFixed(5)+')'}
function drift(el,t,k,x){k=k===undefined?CK.push:k;const m=CK.most/CK.len;k=Math.max(-m,Math.min(m,k));el.style.transform='translate3d('+((x||0)*t).toFixed(2)+'px,0,0) scale('+Math.exp(k*t).toFixed(5)+')'}
/* a shot that arrives by a two-sided change brings its first things with it: they do not come in a second time */
function enter(el,t,on,how,d){how=how||CK.enter;if(on<=0&&typeof TWO_!=='undefined'&&TWO_.in.length){how='none';on=-9}
 const u=pct(t,on,on+(d||.36)),e=1-Math.pow(1-u,3);el.style.opacity=how==='none'?(t>=on?1:0):Math.min(1,u*2.4).toFixed(3);
 el.style.translate=how==='rise'?'0 '+(54*(1-e)).toFixed(1)+'px':'none';el.style.scale=how==='scale'?(.9+.1*e).toFixed(4):'none'}
function typing(t){root.querySelectorAll('.tc').forEach(c=>{const a=+c.dataset.on;c.style.opacity=CK.fade>0?pct(t,a,a+CK.fade).toFixed(3):t>=a?1:0})}
function pagefx(t){root.querySelectorAll('.pf').forEach(f=>{const a=+f.dataset.a,b=+f.dataset.b;f.style.opacity=(mid(t,a,a+.3)*(1-mid(t,b,b+.3))).toFixed(3)});
 root.querySelectorAll('.pm').forEach(m=>{const u=pct(t,+m.dataset.a,+m.dataset.b);if(!m.dataset.w){m.style.clipPath='inset(0 '+(100-100*u).toFixed(2)+'%% 0 0)';return}
  const w=+m.dataset.w,q=m.previousElementSibling;m.style.clipPath='inset(0 '+Math.max(0,w-u*w).toFixed(1)+'px 0 0)';q.style.opacity=u>0&&u<1?.38:0;q.style.clipPath='inset(0 '+Math.max(0,w-u*w-m.dataset.e).toFixed(1)+'px 0 0)'})}
/* soft(): each word out of a blur, from a little to the side */
function softly(t,d){const S=CK.soft;root.querySelectorAll('.sw').forEach(c=>{const u=pct(t,+c.dataset.on,+c.dataset.on+(d||S.come)),e=1-Math.pow(1-u,2.4);c.style.opacity=e.toFixed(3);c.style.filter=u<1?'blur('+(S.blur*(1-e)).toFixed(2)+'px)':'none';
 c.style.translate=(S.shift[0]*(1-e)).toFixed(1)+'px '+(S.shift[1]*(1-e)).toFixed(1)+'px'})}
/* drawn(): a line from its first point to its last, a dot at its head */
function drawing(t){root.querySelectorAll('.dl').forEach(l=>{const a=+l.dataset.a,b=+l.dataset.b,u=b<=a?1:pct(t,a,b);l.style.visibility=u>0?'inherit':'hidden';l.style.strokeDashoffset=(1-u).toFixed(5);
 const h=l.parentNode.querySelector('.dh');if(h){const p=l.getPointAtLength(l.getTotalLength()*u);h.setAttribute('cx',p.x);h.setAttribute('cy',p.y);h.style.visibility=u>0?'inherit':'hidden'}})}
/* the value at t on one smooth curve through measured points: seconds T, values Y. No overshoot, no stop on the way */
function curve(T,Y,t){const n=T.length;if(t<=T[0])return Y[0];if(t>=T[n-1])return Y[n-1];const h=i=>T[i+1]-T[i],d=i=>(Y[i+1]-Y[i])/h(i),m=i=>{if(i===0)return d(0);if(i===n-1)return d(n-2);const a=d(i-1),b=d(i);if(a*b<=0)return 0;
  const p=2*h(i)+h(i-1),q=h(i)+2*h(i-1);return (p+q)/(p/a+q/b)};let i=0;while(t>T[i+1])i++;const u=(t-T[i])/h(i),u2=u*u,u3=u2*u;return (2*u3-3*u2+1)*Y[i]+(u3-2*u2+u)*h(i)*m(i)+(3*u2-2*u3)*Y[i+1]+(u3-u2)*h(i)*m(i+1)}
"""


def shot(book, sid, a, b, body, code, ref, device, look, moves, why="on the words", **meta):
    """book.shot() with the kit's fonts and moves. ref = (clip of the channel, second); code holds function draw(t){...}; meta as in shotbook.py (arrive="whip l", texts=...)"""
    faces = ""
    for role, f in KIT["fonts"].items():
        if f:
            n = asset(book, f)                      # the name in the project: a file in a folder of the pack lies in assets/ itself there
            try:
                ImageFont.truetype(str(PACK / f)).get_variation_axes()
                faces += f"@font-face{{font-family:{role};src:url(assets/{n});font-weight:100 900}}"
            except OSError:
                faces += f"@font-face{{font-family:{role};src:url(assets/{n})}}"
    ck = dict(push=CAM["push"], sway=CAM["sway"], perspective=CAM["perspective"], most=CAM.get("most", .12), len=max(1, (b - a) / 30), fade=KIT["type"]["fade"], enter=KIT["enter"], soft={k: SOFT[k] for k in ("come", "blur", "shift")})
    return book.shot(sid, a, b, ref=ref[0], at=ref[1], box=ref[2] if len(ref) > 2 else "0,0,1920,1080", device=device, look=look, moves=moves, why=why, meta=meta,
                     body=f"<style>{faces}*{{font-optical-sizing:none}}.ty span{{display:inline-block;white-space:pre}}</style>" + body, code=JS % json.dumps(ck) + code)


# ------------------------------------------------------------------------------------------------- five devices
def page_marked(book, sid, a, b, file, marks, focus=None, cam=None, ground="#fff", ref=("", 0), device="none", **meta):
    """When: a sentence of a real page is quoted. Needs: its capture with --find, 2 s. Not when: more than 5 lines. marks, focus: page(); cam: keys(), else the marked lines
    are kept whole in the frame and the camera goes down them as they are read"""
    P = capture(book, file, near=marks[0][0] if isinstance(marks[0][0], str) else None)
    marks = in_time(book, sid, a, b, marks, "marker")
    L = [(q, m[1] + (m[2] - m[1]) * n / len(P.lines(m[0]))) for m in marks for n, q in enumerate(P.lines(m[0]))]
    x0, x1 = min(q[0] for q, _ in L), max(q[2] for q, _ in L)
    c0, c1 = column(book, P, [q for q, _ in L])
    if c1 - c0 < 1.8 * (x1 - x0) or 1700 / (c1 - c0) * (L[0][0][3] - L[0][0][1]) > 46:          # whole lines, as long as they can still be read
        x0, x1 = c0, c1
    y0, y1 = min(q[1] for q, _ in L), max(q[3] for q, _ in L)
    s = min(1700 / (x1 - x0), 800 / (y1 - y0), 1.03 * KIT["page"]["line_px"] / (L[0][0][3] - L[0][0][1])) / 1.03 / grown(book, a, b)       # whole in the frame at the closest point too
    if cam is None:
        half = (x1 - x0) * s / 2
        mid = (x0 + x1) / 2 if half > 560 else x0 + 560 / s          # a short phrase stands left of the middle, where the eye begins
        sec = (b - a) / book.fps
        cam = [(-.6, mid, y0 + 20 / s, dict(s=.86 * s, rx=2, ry=-5, rz=.5))]
        cam += [(max(.35, L[0][1]), mid, (y0 + (L[0][0][3])) / 2, dict(s=s, rx=1, ry=-2, rz=.2))]
        if (end := max(L[-1][1] + .3, cam[-1][0] + .5)) < sec + 1:
            cam += [(end, mid, (y0 + y1) / 2 + .18 * (y1 - y0), dict(s=1.03 * s, rx=-1, ry=2, rz=-.2))]
    body = flat(ground) + page(book, "page", P, marks, focus, zoom=s)
    return shot(book, sid, a, b, body, f"const K={keys(*cam)};function draw(t){{source(t);aim(get('page'),t,K);pagefx(t)}}", ref, device,
                "a real page, the marked words sharp, the rest out of focus", "the marker runs with the voice, the camera never stops", **{"type": "photo", "role": "cards", **meta})


def words_typed(book, sid, a, b, text, size=96, role="title", ground=None, room=1560, ref=("", 0), device="none", **meta):
    """When: the sentence itself is the picture. Needs: its words with their times (words_at). Not when: a real thing could be shown. ground = colour or HTML.
    It begins on an empty ground: let it arrive by a cut, unless its first word is said within .1 s"""
    by = scene_clock.done_by(book.pr, sid, a, b, book.fps)[0] - KIT["type"]["fade"]
    if not isinstance(text, str):
        text = in_time(book, sid, a, b, text)
    plain = text if isinstance(text, str) else " ".join(w for w, _ in text).replace("\n ", "\n")
    longest = max(plain.split("\n"), key=len)
    room = round(min(room, 1760 / grown(book, a, b)))
    if width(role, size, longest) > 2.6 * room:
        size = int(size * 2.6 * room / width(role, size, longest))
    g = ground if ground and ground.lstrip().startswith("<") else flat(ground)
    body = g + (f'<div data-part="say" style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center"><div style="width:{room}px;text-align:center">'
                f"{typed(text, .1, max(.1 + scene_clock.LETTER * len(text), min(.1 + .045 * len(text), by)) if isinstance(text, str) else by, role=role, size=size)}</div></div>")
    last = (b - a) / book.fps if isinstance(text, str) else text[-1][1] + .06 * len(text[-1][0])
    f = a / book.fps
    meta.setdefault("texts", [dict(text=plain.replace("\n", " "), kind="title", start=round(min(b / book.fps - .1, f + (last + .15 if not isinstance(text, str) else .1 + .045 * len(text) + .15)), 2), end=round(b / book.fps, 2))])
    return shot(book, sid, a, b, body, "function draw(t){source(t);typing(t);drift(get('say'),t);const g=get('far');if(g)drift(g,t,CK.push*.5)}", ref, device,
                "a sentence on the kit's ground", "each word is uncovered as it is said, the whole keeps coming closer", **{"type": "photo", "role": "graphics", **meta})


def person_front(book, sid, a, b, cut, ground, h=980, x=960, ground_in=0.0, over="", ref=("", 0), device="none", **meta):
    """When: a person or a thing of the story is named. Needs: a clean cut-out with its whole head, a real picture or clip of its world. ground_in = second of the clip;
    over = HTML in front of both (a name: typed(...) in a div)"""
    sec = (b - a) / book.fps
    body = behind(book, ground, dur=sec, clip_in=ground_in) + cutout(book, "front", cut, h, x) + over
    if ground.endswith(".mp4"):
        meta.setdefault("windows", [dict(src=f"assets/{Path(ground).name}", at=0.0, **{"in": ground_in, "out": round(ground_in + sec, 3)})])
    return shot(book, sid, a, b, body, "function draw(t){source(t);drift(get('far'),t,CK.push*.4,-4);drift(get('front'),t,CK.push*1.6,5);typing(t)}", ref, device,
                "a cut-out in front of its own blurred world", "it comes closer faster than the ground behind it", **{"type": "photo", "role": "graphics", **meta})


def picture_card(book, sid, a, b, src, w=1240, on=0.0, clip_in=0.0, ground=None, ref=("", 0), device="none", **meta):
    """When: one photo or one clip is the point and is too small for the full frame. ground = colour or HTML"""
    sec, name = (b - a) / book.fps, asset(book, src)
    if name.endswith(".mp4"):
        o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(Path(book.pr) / "assets" / name)], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
        W, H = map(int, o.strip().split(",")[:2])
        inner = vid(Path(name).stem, "cv", 0, sec, clip_in, "position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover", 1, sid)
        meta.setdefault("windows", [dict(src=f"assets/{name}", at=0.0, **{"in": clip_in, "out": round(clip_in + sec, 3)})])
    else:
        W, H = Image.open(Path(book.pr) / "assets" / name).size
        inner = f'<img src="assets/{name}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover">'
    w = min(w, 1640 / grown(book, a, b), 940 / grown(book, a, b) * W / H)
    h = w * H / W
    g = ground if ground and ground.lstrip().startswith("<") else flat(ground)
    body = g + f'<div data-part="cam" style="position:absolute;inset:0">{panel("card", inner, 960 - w / 2, 540 - h / 2, w, h)}</div>'
    return shot(book, sid, a, b, body, f"const K={keys((-.5, 960, 540, dict(ry=-3, rx=1)), ((b - a) / book.fps + .5, 960, 540, dict(ry=3, rx=-1)))};"
                f"function draw(t){{source(t);aim(get('cam'),t,K);enter(get('card'),t,{on});const g=get('far');if(g)drift(g,t,CK.push*.4)}}", ref, device,
                "a picture on a card", "it turns slowly and comes closer", **{"type": "photo", "role": "cards", **meta})


def footage(book, sid, a, b, clips, ref=("", 0), device="none", **meta):
    """full-frame clips, one after the other. clips = [(name of assets/NAME.mp4 without .mp4, second it starts from[, second of the shot it comes in]), ...]"""
    sec = (b - a) / book.fps
    at = [c[2] if len(c) > 2 else round(round(sec * n / len(clips) * book.fps) / book.fps, 5) for n, c in enumerate(clips)] + [sec]
    body, wins = "", []
    for n, (c, i, *_) in enumerate(clips):
        body += f'<div data-part="f{n}" style="position:absolute;inset:0">{vid(c, f"v{n}", at[n], at[n + 1] - at[n], i, "width:1920px;height:1080px", 1, sid)}</div>'
        wins.append(dict(src=f"assets/{c}.mp4", at=at[n], **{"in": i, "out": round(i + at[n + 1] - at[n], 3)}))
    meta.setdefault("windows", wins)
    return shot(book, sid, a, b, body, f"const AT={json.dumps(at)};function draw(t){{source(t);for(let i=0;i<AT.length-1;i++)drift(get('f'+i),Math.max(-.5,t-AT[i])+.5,CK.push*(i%2?.7:1))}}", ref, device,
                "real footage, edge to edge", "a slow push that never stops", **{"type": "broll", "role": "footage", **meta})
