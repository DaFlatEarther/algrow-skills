# Finish review: the reviewer's checklist, the code audit, and render traps

Open this in step 5: the fresh reviewer gets the first section, and you use the rest when you fix a finding or audit a
route B project. `S="<skill_dir>/scripts"`. Small finish faults (a label on its subject, an arrow that stops short, a box
that cuts its target) make a good style match look amateur.

## Checklist for the reviewer

You get the review sheets, the pair sheets (reference and film side by side) and one line about the film. You have not
seen how it was built. List what someone watching at normal speed would notice: sheet, tile, time, what is wrong, in one
sentence each. A fault counts even when it lasts a few frames, if it can be seen. The reference decides style: a tilted
card or a circle is right when the reference does it, and a fault when it is accidental or the reference never does.

1. **Fit to the words.** The picture shows what the line says. The device suits the moment and is not a decoration.
2. **Frames and insets.** Footage inside a TV, phone, laptop or window fills the screen exactly: no gap, no bezel covered,
   no black bars, no vertical clip in a landscape screen. Its subject is visible and centred.
3. **Boxes, circles, underlines, highlights.** They hug their target with an even margin. None cuts through it, misses it or
   leaves a large gap. They stay on it while the page moves. **Their colour stands out from the ground**: no red marker on a
   red room, no accent letters on a ground of the same colour. Change the marker or the ground.
   A highlight takes the shape of the thing: a flat square round a block, a rounded tag or a cut-out is a fault.
   A bar that crosses words out, and an underline, are parallel to the words and exactly as long.
4. **Arrows and leaders.** The tip lands on the thing it names, not short, not past, not on a neighbour. The shaft comes
   from empty space and does not cross the subject. The head follows the line's direction. Lines draw on; they do not pop
   in whole. A label sits in empty space, not on the subject. **A thread or string starts and ends at the centre of its pin**,
   under the pin's head: compute the pin from the card's place, size and tilt (`Scene.pin`, `Scene.thread`), never by hand.
   A guiding line is one light from its start to its target: no step, gap, seam, thinner end or flare, and no words crossed.
5. **Text.** Readable on a phone. Nothing cut by the frame, by a card's edge or by a crop: captured pages show whole lines.
   Even margins inside cards. No text over other text, and no letter that touches the line under it. Nothing flies across words.
   A label is centred on the face it is written on. Enough contrast with what is behind it. Held long enough: about 1 s
   per 3 words, 3.5 s for a card with figures. **A sentence that follows the voice stays 0.3 s or more after its last word,
   and the next picture waits for it.** Time its exit on the end of its own last word, never on the start of the next one. No
   room in the voice: open a breath of 0.3 to 0.5 s there (cut in a measured silence).
6. **Entrances and exits.** Everything arrives and leaves with a movement, unless the whole shot cuts. Nothing jumps
   between two frames. Nothing leaves before it could be read, and no part of a graphic drops away while the rest stays.
7. **Cuts.** No black frame, no stray frame of another scene. No picture that shows before its card or its line arrives. No fragment shorter than a second between two related shots. No
   zoom that ends in an unrelated cut. A date or a title is followed directly by what it announces.
8. **Repetition.** The same effect, entrance, clip or background coming back too soon.
9. **Level of finish.** An effect clearly rougher than the others. A plain dark rectangle with default type. A flat object
   without shadow or thickness. Something floating, or poking through something else.
    **No person and no picture is cut in two.** A cut-out shows a whole head at least: hair, chin and neck, then the
    shoulders or more. The line where it ends is under the frame's bottom edge or behind something solid (a desk, a card),
    never in the open. A picture that is painted only halfway (its top is there, the rest is missing) was photographed
    before it had loaded: take the still again, and look at that moment in the finished film.
10. **Real things.** Logos, icons and screens are the real ones, current for the period, unaltered and sharp. No invented
    title typeface for a brand.
11. **Movement.** Smooth, with no steps: a camera that stops for a moment and goes on is a stutter. Objects keep their proportions and move as real ones do. The camera never pushes the
    subject or the text out of the frame and never shows the edge of a picture.
12. **Maps.** Routes and borders end where they should, with no line through a place name.

Also report anything that looks unfinished: a hard edge, a seam, a halo round a cut-out, a flicker, a ghost behind a counting number,
something gone for a few frames. With the sound on: a noise that does not say what the eye sees (glass where nothing breaks).

## Acting on findings

Group them by cause and fix each in the device or the shot file, once ([step 5](../steps/5-check-and-render.md)). There is
no second review: look at the fixed stills yourself.

Design notes for the usual ones:

- **Text in a card**: at least 6 % of the card's width free on each side, measured to the letters and not to the text box.
- **Letters cut at the bottom or at an italic edge**: the clipping box is as tall as the line. Give it 0.25 em of padding
  and a line height of 1.2 or more.
- **Shadow or box round a logo**: bake a tight shadow into the PNG, with alpha 0 on its outer 4 pixels.
- **An arrow**: end the shaft at the base of the head (butt cap) and put the tip within 6 px of the target.
- **A label on a 3D table, map or document**: a flat overlay attached to its projected point, unless the reference paints
  its text on the object.
- **Two crossing texts**: one leaves before the other lands.

## Clean cuts

A single black frame between two shots is always visible. In the shot book, shots touch on whole frames and each holds its
own picture, so the cause is usually a clip shorter than its window: extend the source window. On route B and in hand-made
timelines:

- Start times sit on the frame grid, a hair early: `round(t * fps) / fps - 0.001`. A start rounded to 3 decimals (49.967
  for 49.9667) misses its first frame, and what is underneath shows.
- The incoming clip lies on top and overlaps the outgoing one by 2 frames (0.067 s).
- The first frame of the incoming clip is decoded: it plays from 0.3 s or more into its file.
- A dip to black only where the reference uses one.

## Varied entrances

Lists, labels, dates, words and logos do not all use the same entrance, even when the reference does, because repetition
is what viewers complain about first. Draw from the pack's entrances: a slide with a stagger, scale and settle, a mask
wipe, a type-on, a pin drop, a card flip, a highlight sweep. Not the same twice in a row, and no type above 25 % of the
film. The audit and the gate check this.

## GPU render trap

On some graphics cards, a CSS `filter` on text, logos or cards renders as a flat solid shape, although stills look right.
It comes and goes between machines.

- Concerned: `filter: blur()`, `drop-shadow()`, `brightness()`, `backdrop-filter`, `mask-image`, `mix-blend-mode` over
  filtered layers, and a large blur radius in `text-shadow`.
- Instead: entrances with transform, opacity and `clip-path`; stacked hard shadows (`0 4px 0 rgba(0,0,0,.45), 0 8px 0
  rgba(0,0,0,.18)`) or a gradient plate behind text; shadows baked into images; an overlay colour to shade a 3D face.
- The shot book's `reveal()` and `vblur()` do use a blur, for a fraction of a second. When you use them, look at those frames
  in the final film; the gate's `shape` row scans for solid shapes.
- A colour filter on a `<video>` or a full-frame picture is safe.
- No full-frame translucent layer (vignette, grain) in the page, and no per-clip colour treatment for the overall look: it
  arrives about 1 s after each cut. The look is applied to the finished film.
- **Route B parts** are rendered with 3 s of the preceding content, which `finish_film.py` cuts away: in the first seconds
  of a part, footage was sometimes not drawn.

## The code audit (route B): `qa_gate.py audit`

It opens the project in headless Chrome, reads every frame, and writes `FINISH_AUDIT.md`, one crop per finding,
`findings.json` and `entrances.json`. By default only what a viewer notices blocks; `--strict` applies the thresholds
below in full. `--rescore findings.json` applies the severity again without a browser. `--brands` lists the real names in the script, so one set in type
as a title is reported. `--ref-text-h` is the reference's title height in % of the frame.

| Rule | Reports |
|---|---|
| tilt | settled text or card rotated 0.3 degrees or more, skewed 0.6 or more, or in perspective |
| pop-in | a graphic from invisible to 60 % or more in one frame, without a hard cut |
| draw-on | an arrow or line that appears whole, or draws with its tip off screen |
| arrow-target, arrow-cross, arrowhead | tip more than 14 px from its target; shaft over the target; head more than 15 degrees off the line |
| callout-space | a label over its own target |
| circle, underline | rings and bars as highlights |
| text-size | under 20 px (warning under 28); on a text-led frame, a title under 7.5 % of the height or body text under 4.8 % |
| contrast | under 2:1 without stroke, shadow or plate (warning under 3:1 or 4.5:1, or on a busy background) |
| text-cut, title-safe | text across the frame edge, or more than 8 px outside the 5 % margin |
| text-overlap, ghosting | two visible texts over each other, or crossing while half transparent |
| read-time | up for less than 75 % of 1 s per 3 words (warning under 100 %) |
| line-through-text | a map line across a name for 3 frames or more |
| plain-box, default-font | a plain dark rectangle with default type; a font that failed to load |
| fake-brand | a real brand set in type |
| squash | an element whose proportions change while it moves |
| flat-prop | a cut-out without a shadow |

`tilt`, `circle` and `underline` are the reference's choice. When the reference does it, accept the finding in the
`--allow` file, a JSON list of `{"rule": "...", "match": "...", "why": "the reference does this at VIDEO_ID@4:12"}`.

**Attributes the audit reads**: `data-role="arrow"` (or `leader`, `connector`, `line`, `route`) on a line that draws on;
`data-role="arrowhead"` on its head; `data-target="#sel"` for what the tip lands on; `data-from="#sel"` for its label;
`data-finish-ignore` to leave an element out. Without them, ids and classes containing arrow, leader, connector, pointer
or head are recognised. On a canvas, draw the head as its own short path whose point is the shaft's last point.

`qa_gate.py review AUDIT_DIR` makes the reviewer's sheets: `entrances_NN.jpg` (each entrance as 6 frames), `text_NN.jpg`,
`frames_NN.jpg` (one frame per second). `--video FILM --out DIR` makes them from any film.
