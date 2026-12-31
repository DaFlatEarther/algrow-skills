# Findings: is it a fault, and how is it repaired

Open this when `look` or `review` stops and you have to decide. `S="<skill_dir>/scripts"`. The rules themselves: `run.py rules R6`. Rows of the finished film that come from the gate: [the gate's rows](editing-qa.md).

**Look at the picture of that second first, at full size.** If a viewer would see it, repair the device or the way the scene is made. If the picture is right and only the program cannot know why, say it **in the scene**, once, and the row is gone
for good. Only the rest goes into `review/DISMISSED.md`.

## What a scene can say about itself

| In the record of the scene, or in the device's entry of `style.json` | It says |
|---|---|
| `designed="why"` | the shot is short on purpose, as on the channel |
| `layers=[{"part": name, "designed": "why"}]` | one picture layer is short on purpose |
| `labels=[{"text": name, "leaves": "why"}]` (or `moves`) | this text goes or moves before the cut on purpose |
| `boxes=[{"box": [...], "target": [...], "at": t}]` | what a box surrounds, measured from the real thing, one box a line |
| `insets=[{"quad": [[x,y] ...], "at": t, "src": file}]` | the four corners of the screen that footage has to fill |
| `in_place="why"`, `turn=degrees` | a thing lies turned because its own photo is seen from there |
| `ends="handover 5.4"`, `ends="exit 5.4"`, `starts="handover"` (in a page: `data-ends`, `data-starts` on its root) | from here the scene gives the screen to the next one, or leaves on purpose |
| `data-role="marker"` in the page | the coloured bar behind a line is a marker, not a card |
| `"montage": true` | pictures under the usual time on purpose |

A reason has three words or more; the reviewer reads it.

## Rows before the render

| Row | Usually a fault when | Usually none when | Repair |
|---|---|---|---|
| text-cut, picture-text-cut, text-at-edge | a sentence, a number or a headline leaves the frame, also only at the end of a push | a calendar, a street sign or a card that the camera crosses on purpose | another crop, a shorter push, the page captured narrow |
| text-pale | white letters on a yellow marker, on a bright sky or on white paper: the eye has to look for them | letters that are to be found slowly, on purpose | dark letters on a light ground; else the channel's own shadow or outline |
| cut-early, unfinished-move, short-layer | a marker or a counter is not complete at the cut | the scene hands over to the next one on purpose (`ends`) | start it earlier |
| tilted | anything at rest leans | an arrow, a thing in motion, water or a hand holds it | take the turn out of the device, not out of the scene |
| page-soft | the marked words cannot be read | the page is only the ground of something else | a crop nearer to the words; at most twice its size |
| box-fit, box-cut, box-undeclared | the margin differs from side to side | the box is measured round the wrong layer | compute it from the target's bounds, declare it |
| inset-gap, inset-aspect | the ground shows at an edge of a screen | the screen is round, or partly covered | read the four corners from the photo, bezel on top |
| source | nobody knows where a picture is from | it is a piece of a file that has its line | one line in `ASSETS.md` or `mat/` |
| filler, drawn | words like "www." fill the frame, or a real thing was drawn | the drawing is a map or a chart: call it so in `ASSETS.md` | a real picture of it |
| kit | a font, a colour or a card that the kit does not have | the colour comes from a real logo or page | the kit's own, from its code |
| empty-share | slips and white grounds instead of pictures | (it is measured against the channel: seldom wrong) | the scenes it names: the thing itself fills the frame |

Remixed scenes and the blind sheet that tests them: [remix](remix.md).

## Rows in motion

| Row | Look at | Repair |
|---|---|---|
| box-early, late-text | the sheet of that scene in `review/motion/` | the line prints the second to write |
| box-uneven, strip-overflow | is there a strip that anybody can see? | size the strip from the measured words |
| camera-stop, zoom-yoyo | was the stop a hold of a second or more? then it is none | one move, one curve |
| blink, black-gap | the last half second of the scene | film that piece again; a layer that ends too early gets its end |
| ground-shift, black-level | does the ground jump beside its neighbours? | `color-interpolation-filters="sRGB"` in SVG blurs; one black in every device |
| shimmer | does a grey field crawl at full size? | `python "$S"/lib/calm.py IN OUT --shown WIDTH`, then that scene again |
| flash-picture | two whole pictures in one scene | give the second one its time, or leave one out |
| sudden-dark, old-picture | the first second of the picture | it arrives dark already, or dims slowly; a shot lasts until the next is fully in |
| frozen | is it a still on purpose? then it still wants a drift | a clip that ran out: a longer window |

## Repairs with numbers

- **Text in a card**: at least 6 % of the card's width free on each side, measured to the letters and not to the text box.
- **Letters cut at the bottom or at an italic edge**: 0.25 em of padding for the clipping box, a line height of 1.2 or more.
- **Time to read**: about 1 s for 3 words, 3.5 s for a card with figures. No room in the voice for the end of a sentence: open a breath of 0.3 to 0.5 s there, cut in a measured silence.
- **A marker nobody sees**: its colour stands out from the ground. No red marker on a red room, no accent letters on a ground of the same colour.
- **An arrow**: the shaft ends at the base of the head (butt cap), the tip lands within 6 px of its target, the shaft comes from empty space, the head follows the line.
- **A thread or a string** starts and ends at the centre of its pin, computed from the card's place and size (`Scene.pin`, `Scene.thread`), never by hand.
- **A cut-out of a person** shows a whole head at least: hair, chin and neck, then the shoulders or more. The line where it ends lies under the frame's bottom edge or behind something solid.
- **A picture that is painted only halfway** was photographed before it had loaded: take the still again, and look at that moment in the film.
- **Shadow or box round a logo**: bake a tight shadow into the PNG, with alpha 0 on its outer 4 pixels.
- **A label on a map, a table or a document**: a flat overlay fixed to its place, unless the channel paints its text on the object. Routes and borders of a map cross no place name.
- **Two crossing texts**: one leaves before the other lands.
- **A date or a title** is followed directly by what it announces.

## Clean cuts

A single black frame between two shots is always visible. In the shot book, shots touch on whole frames, so the cause is usually a clip shorter than its window: extend the source window. On route B and in hand-made timelines:

- Start times sit on the frame grid, a hair early: `round(t * fps) / fps - 0.001`. A start rounded to 3 decimals (49.967 for 49.9667) misses its first frame.
- The incoming clip lies on top and overlaps the outgoing one by 2 frames (0.067 s), and plays from 0.3 s or more into its file.
- A dip to black only where the channel uses one.

## Varied entrances

Lists, labels, dates, words and logos do not all arrive in the same way, even on a channel that does it: repetition is what viewers complain about first. Draw from the pack's entrances: a slide with a stagger, scale and settle, a mask wipe, a type-on, a pin drop, a card flip, a highlight sweep.
Not the same twice in a row, and none above 25 % of the film.

## GPU render trap

On some graphics cards a CSS `filter` on text, logos or cards renders as a flat solid shape, although stills look right.

- Concerned: `filter: blur()`, `drop-shadow()`, `brightness()`, `backdrop-filter`, `mask-image`, `mix-blend-mode` over filtered layers, a large blur radius in `text-shadow`.
- Instead: entrances with transform, opacity and `clip-path`; stacked hard shadows (`0 4px 0 rgba(0,0,0,.45), 0 8px 0 rgba(0,0,0,.18)`) or a gradient plate behind text; shadows baked into images; an overlay colour to shade a 3D face.
- The shot book's `reveal()` and `vblur()` use a blur for a fraction of a second: look at those frames in the film. A colour filter on a `<video>` or on a full-frame picture is safe.
- No vignette, grain or colour treatment in a page: it arrives about 1 s after each cut. The look is laid over the finished film.
- Parts of route B are rendered with 3 s of the scene before, which `finish_film.py` cuts away: in the first seconds of a part, footage was sometimes not drawn.

## The code audit (route B): `qa_gate.py audit`

It opens the project in headless Chrome, reads every frame, and writes `FINISH_AUDIT.md` with a crop for each finding, `findings.json` and `entrances.json`. Only what a viewer notices blocks; `--strict` applies all thresholds. `--rescore findings.json` weighs them again without a browser, `--brands` lists the real names of the script, `--ref-text-h` is the channel's title height in % of the frame.

| Name | Reports |
|---|---|
| tilt | settled text or card rotated 0.3 degrees or more, skewed 0.6 or more, or in perspective |
| pop-in | a graphic from invisible to 60 % or more in one frame, without a hard cut |
| draw-on | an arrow or line that appears whole, or draws with its tip off screen |
| arrow-target, arrow-cross, arrowhead | tip more than 14 px from its target; shaft over the target; head more than 15 degrees off the line |
| callout-space, line-through-text | a label over its own target; a map line across a name |
| circle, underline | rings and bars as highlights |
| text-size | under 20 px (warning under 28); on a text-led frame a title under 7.5 % of the height, body text under 4.8 % |
| contrast | under 2:1 without stroke, shadow or plate (warning under 3:1 or 4.5:1, or on a busy ground) |
| text-cut, title-safe | text across the frame edge, or more than 8 px outside the 5 % margin |
| text-overlap, ghosting | two visible texts over each other |
| read-time | up for less than 75 % of 1 s per 3 words |
| plain-box, default-font, fake-brand | a plain dark rectangle with default type; a font that failed to load; a brand set in type |
| squash, flat-prop | proportions that change in a move; a cut-out without a shadow |

`circle` and `underline` are the channel's choice: accept them in the `--allow` file, a JSON list of `{"rule": "...", "match": "...", "why": "the channel does this at VIDEO_ID@4:12"}`.

**Attributes the audit reads**: `data-role="arrow"` (or `leader`, `connector`, `line`, `route`) on a line that draws on; `data-role="arrowhead"` on its head; `data-target="#sel"` for what the tip lands on; `data-from="#sel"` for its label;
`data-finish-ignore` to leave an element out. Without them, ids and classes containing arrow, leader, connector, pointer or head are recognised. On a canvas, draw the head as its own short path whose point is the shaft's last point.

`qa_gate.py review AUDIT_DIR` makes the reviewer's sheets of this route: `entrances_NN.jpg`, `text_NN.jpg`, `frames_NN.jpg`; `--video FILM --out DIR` makes them from any film. Their questions: `python "$S"/lib/rulebook.py questions`.
