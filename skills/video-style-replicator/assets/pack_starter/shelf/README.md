# The starter shelf: 21 ready effects

Most faceless channels use the same families of effects. Here they are ready, with every value of the look as a name. A builder measures the channel and fills the values in, and writes a new device only
for a family that is not here.

A builder starts from `BRICKS.md` one folder up: these effects and all bricks of `common.py`, one line each, and one finished effect to copy.
`sh_map.py` (with `outlines.dat`, which stays in the skill) draws real outlines of countries for a dark map of your own: `lands()`, `land()`, `mercator()`, `albers()`.

## Use it

1. The files `sh_*.py`, `shelf.py` and `demo_shelf.py` stand beside `common.py` in `pack/devices`. If they do not: `cp assets/pack_starter/shelf/*.py STYLE/pack/devices/`.
2. `python shelf.py counter` prints one effect: when to use it, its content, all its look names with their defaults. `python shelf.py` prints the table below.
3. Measure the reference (size in px at 1920, colour, frames, ease, what comes first and last) and write the values once into `kit.json`:
   `"shelf": {"counter": {"size": 300, "come_s": 0.4, "ease": "out5"}}`. A value for one call only: `look_=dict(size=300)`. A wrong name stops with the list of the right ones.
4. In `pack/devices/d12.py`, a wrapper with the name and the default clip of the channel:

```python
from shelf import *

def money_counter(book, sid, a, b, to, title, **meta):
    """When: an amount is the point. Needs: the number with its source. Not when: two amounts are compared."""
    return counter(book, sid, a, b, to, prefix="$", title=title, ref=("reap/hd/D12.mp4", 1.0), device="D12", **meta)
```

5. `demo_shelf.py` holds a call of every effect with real content of the material set; copy one and change its content. Stills: `look.py stills pack sh_counter@0.4,2 --out look/x.jpg`.

Does the channel do something the names do not say? Copy the function into your own device file and change it there. Do not change the shelf: others use it at the same time.

## What all of them do

- Everything is computed from t, also for t < 0, at 24 to 60 frames a second. What comes at second 0 is in the first frame already, on its way. Nothing leaves before the cut.
- Text is measured with the kit's own font file: it gets smaller before it leaves its box or the frame. A label's box is made from the ink of its words, with the same margin above and below.
- A bar, an underline or a strike-through lies exactly on the words it was given (`hits={"these words": "mark"}`), is straight, and never touches the word beside it. Marked words stay on one line when they fit.
- A cut-out whose photo was cut straight on one side is moved until that side is outside the frame. Pictures and clips keep their shape. A clip that is too short is named.
- No tilt unless you give one (`turn`, `tilt`), no pen stroke on a line, no grain or vignette (`finish_film.py` lays them over the film).
- They write `texts`, `windows` and `events` (name of the part, second it begins) into `build/shots/<ID>.json` for the checks, and the same times as `EV` into the page.
- `LOOK` lines are for you to read: a text that is complete too late, a clip that is too short, a post that is too high.

## Which one

`page_marked`, `words_typed`, `person_front`, `picture_card` and `footage` of `common.py` come with `from shelf import *` too.

![the shelf](shelf.jpg)

| Effect | What it is | Content |
|---|---|---|
| `sentence` | A sentence that is written while it is said; some of its words in colour, marked, underlined or struck through. | `text, hits=None, bg=None` |
| `title_over` | A line, a date or a place over the running picture, which goes out of focus and darker first. | `text, src, clip_in=0.0, hits=None` |
| `chapter_card` | The card of a chapter: its number or name lights up, goes back, then the title is there. | `number, title, under=None, clip_in=0.0, title_at=1.0` |
| `name_tag` | A name (and one line under it) on the picture of the person; box and words are uncovered together. | `src, name, sub='', at=0.6, x=160, y=800, clip_in=0.0, focus=(50, 50)` |
| `quote_face` | What a person really said, written beside the cut-out of that person. | `cut, quote, who='', bg=None, side='left', hits=None, clip_in=0.0` |
| `list_fill` | A list that fills in line by line; a line can be ticked or crossed out later, with a straight line exactly as long as its words. | `items, title='', title_at=0, bg=None` |
| `page_scroll` | A real page: first its headline, marked, then the camera glides down to a sentence, marked too; what is not read stays out of focus. | `file, stops, start=None, crop=None` |
| `post_card` | A real post, comment or review: person, words, date. The words are written on the voice (typed=(t0, t1), or text as [(word, second)]) or stand there and are marked (hits). | `name, text, handle='', date='', av=None, stats=None, hits=None, typed=None, bg=None, clip_in=0.0, on=0.15` |
| `post_wall` | One real post close up, then more and more of them, until the frame is full of whole, readable cards; the camera pulls out. | `posts, bg=None, clip_in=0.0, first=0, step=0.28, pull_at=1.2` |
| `two_people` | One to three cut-outs side by side on a soft ground, each with its label under the face; box and words are uncovered together. | `cast, bg=None, clip_in=0.0` |
| `photo_cards` | Photos laid down one after the other, each new one beside or over the last, all of them whole; the older ones go a little back. | `photos, bg=None, clip_in=0.0` |
| `split_screen` | Two (or three) pictures or clips side by side with a straight division, a label under each; one after the other is lit. | `sides` |
| `clip_framed` | A clip or a photo of any shape, whole, in a frame on its own big soft copy (or on a colour). | `src, clip_in=0.0, caption='', caption_at=0.6, bg='own'` |
| `phone_screen` | A phone (or a tablet, a laptop, a television) with a real recording, a screenshot or a long page on its screen. | `shows, frame=None, screen=None, bg=None, clip_in=0.0, to=()` |
| `wall` | Logos, icons, faces, thumbnails or running clips in a grid; they come one after the other, then single ones are lit on their word. | `items, on=0, lit=(), bg=None, clip_in=0.0` |
| `counter` | One big number that runs up (or down) to its value, with a line above and below. | `to, start=0, prefix='', suffix='', title='', sub='', at=0.2, run=1.6, bg=None, clip_in=0.0, dec=0` |
| `bars` | Amounts of the same kind as bars that grow on their word, each with its number; all from zero, on one scale. | `items, title='', dec=0, prefix='', suffix='', flat_=False, bg=None, clip_in=0.0` |
| `line_chart` | A line that draws itself from left to right, one clean stroke, with a dot at its head and numbers at its peaks. | `points, title='', at=0.3, run=2.6, marks=(), xlabels=(), ylines=(), dec=0, prefix='', suffix='', bg=None, clip_in=0.0` |
| `timeline` | Dates on one line; the camera travels from one to the next, the line grows ahead of it and ends exactly on each dot. | `stops, bg=None, clip_in=0.0` |
| `map_push` | A real map; the camera goes in to a place, its pin lands and its name is uncovered; with several places it travels on, along a line when route=True. | `img, pins, wide=None, route=False` |
| `change` | From one picture or clip to the next with ONE camera move that both of them make, with true motion blur along the way. | `old, new, at=None, old_in=0.0, new_in=0.0` |

Two forms of one effect are arguments, not new effects: another side, colour, number of items, lying bars (`flat_=True`), a dark post (`look_=dict(bg="none", ink="#fff")`), a tablet instead of a phone (`frame=`, `screen=`).
