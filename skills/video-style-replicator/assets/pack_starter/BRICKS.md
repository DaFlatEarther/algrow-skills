# The bricks: all you need to write an effect
Start from this page. `common.py` and the `sh_*.py` files are opened only for a detail (`python shelf.py NAME` prints one effect with its look names). Times are seconds of the shot, px are those of a 1920x1080 frame,
`a, b` are frames. The channel's colours, fonts and sizes come from `kit.json` by themselves. Files: `"photo/crew_portrait.jpg"` of `pack/material/`, or a name in `pack/assets/`: every brick brings it in.

## Whole effects: one call, or a wrapper with your name
All: `name(book, sid, a, b, CONTENT, ref=(clip, second), device="D07", look_=dict(...), **meta)`; the measured look goes into `kit.json` `"shelf": {"counter": {"size": 300}}`. `from shelf import *`
| Call (after `book, sid, a, b`) | What it gives |
|---|---|
| `sentence(text, hits={"two words": "mark"}, bg=None)` | a sentence written while it is said, words in colour, marked, underlined, struck through |
| `title_over(text, src)` | a line or a date over the running picture, which goes soft and darker |
| `chapter_card(number, title, under=None)` | number, then title |
| `name_tag(src, name, sub, at=.6, x=160, y=800)` | a name on the picture of the person |
| `quote_face(cut, quote, who, bg=None)` | what a person said, beside the cut-out |
| `list_fill([("a", .2), ("b", .6, "strike", 1.5)], title)` | a list, line by line, ticked or crossed out |
| `page_scroll(file, [(phrase, t0, t1), ...])` | a real page: headline marked, camera glides down to a sentence |
| `post_card(name, text, handle, date)`, `post_wall([dict(name=, text=, date=), ...])` | one real post; one, then many |
| `two_people([(cut, "One", 0), (cut, "Two", 1)], bg)` | one to three cut-outs with labels |
| `photo_cards([(photo, 0), (photo, 1, "words")])` | photos laid down one after the other |
| `split_screen([dict(src=, label=, at=0, lit=1), ...])` | two or three pictures side by side |
| `clip_framed(src, caption="")` | a clip of any shape on its own soft copy |
| `phone_screen([(src, 0), (src, 1.5)])` | a phone, tablet or television with a real recording |
| `wall([src, ...], lit=[(1, 2.0)])` | logos, faces or clips in a grid, single ones lit |
| `counter(to, prefix="$", title=, sub=)` | a number that runs up |
| `bars([("a", 10, .3), ...], title)`, `line_chart([(x, y), ...], title, marks=[(x, "text")])` | bars; a line that draws itself |
| `timeline([("1961", "text", 0, photo), ...])` | dates on one line, the camera travels |
| `map_push(img, [(x, y, "Here", 1.5), ...], route=False)` | a real map picture, camera to a pin |
| `change(old, new, at)` | one camera move through two pictures |
| `page_marked(file, [("the words", .4, 1.6)])` | a real page, soft but for the marked lines |
| `words_typed([("The", .1), ...])`, `person_front(cut, ground)` | a typed sentence; a cut-out before its blurred world |
| `picture_card(src)`, `footage([("clip", .5)])` | a photo or clip on a card; full-frame clips |

## Bricks for an effect of your own: `from common import *`
HTML, later ones lie on top:
| Brick | What it gives |
|---|---|
| `flat("#101010")` | one colour |
| `dusk(book, "photo/ground_dust.jpg", grid=0, depth=5)` | the dark ground: the texture of a real surface as a trace on the kit's colour; grid=120 with thin lines. Also `ground_wall`, `ground_cloth`, `ground_paper` |
| `behind(book, src, blur=26, light=.4)` | a picture or clip as a soft ground (part "far") |
| `ghost(book, P, hide=(), colour="#ffffff")` | the letters of a page piece alone, in one colour, without its ground or ruled lines, for a page on black |
| `picture(book, src, "pic", focus=(.5, .4), zoom=1, blur=0, light=1, grey=False)` | a photo that fills the frame, with room for a push; a clip: `dur=sec, clip_in=2, wins=W` and `windows=W` in meta; one that comes in later: `start=` its first second, `dur=` how long it is seen |
| `cropped(book, src, w, h, focus, zoom, blur, light, grey)` | the file name of a photo cut to a shape, for your own `<img src="assets/...">` |
| `cutout(book, "man", src, h=980, x=960)` | a cut-out h px high, its foot outside the frame when it was cut there |
| `panel("card", html, x, y, w, h)` | a card with the kit's corners and shadow |
| `shade(.6, inner=52)` | light that falls to the edges, last layer over a page, wall or photo (not over film) |
| `soft(words, size=70, weight=500, hits={"word": "#f00"}, by="word")` | words, or letters, out of a blur; move: `softly(t)` |
| `typed(words, size=64)` | words typed on the voice; move: `typing(t)` |
| `page(book, "page", P, marks, focus, zoom)`, `pen(book, P, marks)` | the real page with its marker, `P = capture(book, file)`; the marker alone; `kit.json "marker"`: `tip` = pale head in px, `high` = .82 leaves a white line between two; move: `pagefx(t)` |
| `drawn("line", points, t0, t1, colour, px, glow=0, head=0)` | a line that draws itself, one clean stroke; move: `drawing(t)` |
| points: `smooth([(x, y), ...])` `ring(x0, y0, x1, y1)` `thread(p, q, slack=.05)` | exactly through your points; a pen stroke round a box; a line that hangs a little |
| `from sh_map import *`: `L = lands(dict(hero=["FRA"], land=None), mercator(6, 48, 46))`, `land(L["hero"], fill, edge, px, "hero", glow)` | real outlines (countries, `L["lakes"]`); zero = the point given to `mercator(lon, lat, px a degree)` or `albers(...)` for a wide country; `mercator(...)(lon, lat)` = px of a town |
Times (before everything else): `words_at(words.json, "the phrase", a)` or `paced("a string", on)`, then `in_time(book, sid, a, b, words, "soft")` ("text" for typed, "marker" for `[(phrase or [box], t0, t1)]`): complete before the cut.
`fit(role, size, text, room)` = the size at which a line fits.
Moves, in `function draw(t){...}`, `get('part')` = the element with that data-part:
| Move | What it does |
|---|---|
| `drift(get('far'),t,k)` | grows for the whole shot, k a second, 12 % in all at most |
| `aim(get('cam'),t,K)` with `const K={keys((0, x, y, dict(s=1)), (2, x, y, dict(s=1.3)))}` | the camera: the point x, y of the layer to the middle of the frame, on one curve, never still |
| `curve(T,Y,t)` | **what you measured, played back**: seconds T, values Y, smooth, no overshoot (the same in Python) |
| `enter(get('card'),t,on,'rise')` | rise, scale, fade |
| `pct(t,a,b)`, `mid(t,a,b)` | 0 to 1 from a to b, straight or with a soft start and end |
A clip needs `source(t);` first in draw.

## One finished effect, from end to end
Copy the three files, change them. `pack/devices/d07.py`:
```python
"""d07.py - D07 face_ringed: an old group photo, a red ring round one of them, the name out of a blur"""
from common import *


def face_ringed(book, sid, a, b, photo, face, name, focus=(.5, .5), name_at=(1290, 240), on=.2, ring_at=(.9, 1.7), ref=("reap/hd/D07.mp4", 1.0), device="D07", **meta):
    """When: one person is picked out of a group. Needs: a real photo of 2000 px or more, sure from its caption who is who; face = (x0, y0, x1, y1) in px of the frame, read off a still; a quiet place for the name; 3 s.
    Not when: the person has a portrait of their own (name_tag); the name accuses and nothing proves it"""
    words = in_time(book, sid, a, b, name if isinstance(name, list) else paced(name, on), "soft")          # on the voice: name = words_at(...)
    (_, r0, r1), = in_time(book, sid, a, b, [([face], *ring_at)], "marker")
    mx, my = (face[0] + face[2]) / 2, (face[1] + face[3]) / 2
    body = (f'<div data-part="cam" style="position:absolute;inset:0;transform-origin:{mx}px {my}px">'      # the ring lies in the same layer as the photo: it moves with it
            + picture(book, photo, "pic", focus, grey=True, light=.85) + drawn("ring", ring(*face), r0, r1, px=7) + "</div>" + shade(.6)
            + f'<div data-part="name" style="position:absolute;left:{name_at[0]}px;top:{name_at[1]}px">{soft(words, size=84, weight=600)}</div>')
    code = """const T=[-.3,0,.35,.8,1.5,3,8],Y=[1.16,1.13,1.075,1.045,1.03,1.045,1.095];        /* measured: it settles fast, then comes closer to the end */
function draw(t){const z=curve(T,Y,t);get('cam').style.transform='scale('+z.toFixed(5)+')';softly(t);drawing(t);drift(get('name'),t,.006)}"""
    f = a / book.fps
    meta.setdefault("texts", [dict(text=" ".join(w.strip() for w, _ in words), kind="title", start=round(f + words[-1][1] + SOFT["come"], 2), end=round(b / book.fps, 2))])
    return shot(book, sid, a, b, body, code, ref, device, "a black and white group photo, a red ring round one face, the name beside it",
                "the photo settles in .8 s, the name comes word by word out of a blur, the ring is drawn in one stroke", **{"type": "photo", "role": "graphics", **meta})
```
`pack/devices/demo_d07.py`, run it with `python pack/devices/demo_d07.py`:
```python
"""demo of D07"""
from d07 import *

B = Book(HERE.parent)
face_ringed(B, "d07_face_ringed", 0, 105, "photo/crew_portrait.jpg", (835, 175, 1040, 465), "Michael\nCollins", focus=(.5, .35), name_at=(1300, 120))
```
Then `python "$S"/look.py stills pack d07_face_ringed@0,0.6,1.3,3.3 --out look/D07.jpg` and `python "$S"/compare.py prove style --only D07`.

`parts/D07.json` (the file is there with id, moment and reference: fill these):
```json
{
 "trigger": "one person is picked out of an old group photo and named",
 "needs": {"footage": "none", "text": "a name in one or two short lines", "data": "a real photo of 2000 px or more, its caption says who is who", "min_s": 3},
 "not_when": "the person has a portrait of their own (name_tag); nobody is named",
 "call": "face_ringed(book, sid, a, b, photo, face, name, focus, name_at): face = its box in px of the frame",
 "look": "A black and white group photo fills the frame and settles from 1.13 to 1.045 in .8 s. The name comes word by word out of a blur from .2 s, 84 px, beside the head. At .9 s a red ring, 7 px, is drawn round the face in .8 s; the photo goes on coming closer to the cut.",
 "assets": [{"file": "crew_portrait.jpg", "src": "https://images.nasa.gov/details/S69-31739", "what": "the crew of Apollo 11 before a picture of the Moon, 1969; public domain"}],
 "full_frame": "the photo fills the frame",
 "differs": "three people in place of a crowd, so the face is larger"
}
```
