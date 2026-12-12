# Finish review: the checklist and how to run it

Small finish defects make a good style match look amateur: a tilted tag, an arrow that pops in, a label that sits on its
subject. The person who asked for the video must never be the one who finds them.

This file holds the design checklist and the detail behind several gate rows. The delivery gate itself (every defect,
its automatic check and its by-eye check, numbered) is `editing-qa.md`; the post-render checks run in one command,
`scripts/qa_gate.py`. Two layers check every build before
anyone sees it, and both must pass:

- **A. Code checks** (`scripts/qa_gate.py audit`). They read the DOM, the SVG and every 2D canvas draw call on every frame,
  and they block on what can be measured.
- **B. Vision review.** A separate reviewer looks at dense review sheets (`scripts/qa_gate.py review`) with the checklist
  below. It catches what code cannot judge: flat clip-art, a made-up logo, an arrow that lands on the wrong part.

## A. Code checks

```bash
python <skill_dir>/scripts/qa_gate.py audit PROJECT_DIR [--brands "Product Name,Other Brand"] [--ref-text-h 9.5] [--allow allow.json] [--strict]
python <skill_dir>/scripts/qa_gate.py audit --rescore PROJECT_DIR/finish_audit/findings.json [--strict]
python <skill_dir>/scripts/qa_gate.py review PROJECT_DIR/finish_audit
```

- **Where it runs.** It loads the project in headless Chrome through the HyperFrames CLI and seeks every frame. That is a
  render: run it on the render host. It takes about 1-4 minutes per minute of film.
- **What it writes** (in `PROJECT_DIR/finish_audit/`):
  - `FINISH_AUDIT.md`: every finding, with its time, element and rule;
  - `finish_audit_sheet.jpg`: one crop per finding, boxed;
  - `findings.json`, `entrances.json`, `text_samples.json` and `probe/` (the raw records and screenshots).
- **Exit code.** It exits 1 if there is any blocker.
- **Severity.** By default a blocker is only what a viewer notices:
  - tilted or perspective text boxes;
  - lines, arrows or connectors that pop in instead of drawing on;
  - an arrow that crosses its subject or misses its target;
  - circles used as highlights, and underline bars;
  - clearly unreadable main text: a caption or title too small on a text-led frame, text under 14 px, or really low contrast on busy footage;
  - text actually clipped by the frame edge;
  - text over text, ghosting, and squash animations;
  - map lines through place names;
  - a `--brands` name set as display type.

  The following are warnings:
  - title-safe overruns where nothing is clipped;
  - an arrowhead off its tangent by less than 25°;
  - a read-time shortfall under 40 %;
  - small or low-contrast secondary text: credits, source lines, timestamps, and card metadata such as "Reply" or a date;
  - low contrast on a flat background;
  - every other rule.

  `--strict` brings back broadcast thresholds: all of those block again, as the table below gives them. Each finding keeps
  its measured severity, so `--rescore` re-applies the policy (with or without `--strict`) without a browser.
- **Accepting a warning.** A warning is fixed, or accepted with a written reason in `--allow` (a JSON list of
  `{"rule", "match", "why"}`). Never use `--allow` to silence a blocker you can fix.
- **Options.**
  - `--brands` lists the real brands, games or products in the script. Any of them set as display type (a title or a logo, not a word in a sentence) is a blocker.
  - `--ref-text-h` is the reference's title cap height in % of the frame (`analyze.py text cards`). Titles on text-led
    frames are then held to 85 % of it.
  - `--probe-dir` re-analyses an earlier probe without a browser.

### Conventions the audit reads

| Attribute | Put it on | What it does |
|---|---|---|
| `data-role="arrow"` (or `leader`, `connector`, `line`, `route`) | the stroked SVG path, or its group | marks a line that must draw on, and whose landing is checked |
| `data-role="arrowhead"` | the head path | pairs the head with its shaft: tangent and tip-riding checks |
| `data-target="#selector"` | the arrow (or its group) | the element the tip must land on, within 14 px; the shaft must not run over it |
| `data-from="#selector"` | the arrow | the label it starts from; that label must not sit on the target |
| `data-finish-ignore` | any element | leaves it, and everything inside it, out of the audit (debug layers, hidden helpers) |

Without `data-role`, an id or class containing `arrow`, `arr`, `leader`, `connector`, `pointer` or `string` counts as an
arrow, and one ending in `-h` or containing `head` counts as an arrowhead.

On a 2D canvas, draw the head as its own short path (a V or a triangle) whose point is the shaft's last point. The audit
then finds the arrow, checks the tangent, and checks that it draws on. A canvas cannot carry `data-target`. The audit
instead checks the landing from the pixels: it compares the shaft with the empty space it starts from.

### What the code checks catch

With `--strict`, every rule below blocks at the level given. By default, some are demoted to warnings (see **Severity** above).

| Rule | Blocks when |
|---|---|
| tilt | a settled text, tag or card is rotated ≥ 0.3°, skewed ≥ 0.6°, or in perspective (3D tilt ≥ 2°), as a DOM transform or a canvas transform. Text painted into a WebGL texture is a warning (fine on a prop, wrong for a label). |
| pop-in | a graphic goes from invisible to ≥ 60 % in one frame, with no eased entrance and no hard cut |
| draw-on | an arrow or line appears or fades in whole; or it draws with its tip off screen most of the time (the viewer sees a pop); or a marker head waits at the end while the line draws |
| arrow-target | the tip lands more than 14 px from its `data-target`, or the selector matches nothing (warning: an arrow that ends in empty space) |
| arrow-cross | the shaft runs over its target box, or (pixels) over what its tip lands on for the last 30 % or more of its length (blocker above 38 %) |
| arrowhead | the head points more than 15° off the end tangent, or is visible away from the drawing tip |
| callout-space | the label (`data-from`) overlaps its target |
| circle | a stroked circle, ellipse or ring (SVG, CSS or canvas) |
| underline | a thin bar or straight line just under a text |
| text-size | text under 20 px at 1080p (warning under 28 px). A title on a text-led frame (no picture subject, at most 4 text blocks, not inside a card) with a cap height under 7.5 % of the frame, or body text under 4.8 % (blocker below 90 % of that). |
| contrast | contrast against the pixels behind the text (measured with the text hidden) under 2:1, with no stroke, shadow or plate (on a flat background only under 1.25:1; warning under 3:1 or 4.5:1, or a busy background). Canvas text is sampled once it holds still and unclipped. |
| text-cut, title-safe | a settled text crosses the frame edge, or sits more than 8 px outside the 5 % title-safe margin |
| text-overlap, ghosting | two texts overlap where both are really visible (paint order checked); or two half-transparent texts cross through each other; or the same text is on screen twice while both are half transparent |
| read-time | a text block is up less than 75 % of 1 s per 3 words (warning under 100 %; under 3.5 s for a card with figures) |
| line-through-text | a map line, border or route crosses a name for 3+ frames (warning if the name has a halo) |
| plain-box, default-font | a plain dark rectangle behind text with a default font; a font that failed to load |
| fake-brand | a `--brands` name set in type (warning: any gradient-filled or outlined logo-like type) |
| squash | a text, image or box squashes or stretches (scale x ≠ y, changing) as it moves |
| flat-prop | warning: a cut-out PNG / SVG prop with no shadow |

## B. Vision review

### Making the sheets

`qa_gate.py review PROJECT_DIR/finish_audit` writes the sheets to `finish_audit/review/`:

- **`entrances_NN.jpg`:** every graphic entrance as a 6-frame strip: frames −2, 0, +2, +4, +8 and +15 around its first
  frame, cropped around the element and zoomed;
- **`text_NN.jpg`:** every text element, zoomed, at a settled frame;
- **`frames_NN.jpg`:** one frame per second.

For a render made outside the audit, `qa_gate.py review --video DRAFT.mp4 --out DIR` makes the same strips from the mp4.
It finds the entrances from local changes in the picture.

### Who reviews

**The builder does not review its own work.** Start a fresh subagent and give it only:

1. the review sheets (and `finish_audit_sheet.jpg`, if there is one);
2. this file, from the heading "The checklist" to the end;
3. one line about what the video is: its topic and the brands, places and people it names.

Do not give it the builder's notes, its opinion, the list of what was already fixed, or "it should be clean now". Ask
for a list of defects. Each defect gives the sheet, the row or tile, the time, which checklist item it breaks, and what
is wrong, in one sentence.

**Every finding gets fixed before the user sees anything.** Fix it in the builder (the code that makes the shot), not
only in the output. Then re-run both layers. Repeat until the audit has no blocker and a fresh reviewer finds nothing.
Only then show the video.

## The checklist

Look at every strip and every zoomed text. A defect counts even if it lasts only a few frames.

1. **Tilted or perspective text.** No text box, tag, card or label is rotated, skewed or in perspective. Everything is
   screen-aligned, even when the reference tilts its boxes. A label on a 3D table, map or document is a flat overlay
   pinned to its projected anchor.
2. **Pop-ins.**
   - Lines, arrows, connectors and leaders draw on along their path, on screen. None appears whole or fades in whole.
   - Every element arrives with an eased entrance (fade, rise, wipe, scale, slide), unless the whole shot hard-cuts.
   - Nothing pops or jumps between two frames: check a frame strip around every entrance and every exit.
   - A label reacts when it arrives, or when its arrow lands: a small settle, bump or press, never a dead stop.
3. **Arrows and leaders.**
   - The tip lands exactly on the thing it names: not short of it, not past it, not on a neighbour. Drop any arrow or
     circle without an exact target. Prefer arrows, highlights and outlines of the real shape over circles.
   - The shaft comes from empty space and stops at the subject's edge. It never crosses over the subject.
   - The arrowhead rides the drawing tip and points along the line's end tangent.
   - Callout labels sit in empty space (open sky, open sea, a blank wall), never on the subject.
4. **Highlights.** No circles or rings as highlights. Words in a document get a marker sweep behind them, never an
   underline bar.
5. **Text.**
   - It reads at 1080p on a phone, at 100 % and at 50 % size. A text-led card fills the frame the way the reference does.
   - It has contrast against what is behind it. On a busy picture it has a stroke, a shadow or a plate.
   - Nothing is cut by the frame edge, and everything sits inside the title-safe area. Labels sit inside their boxes.
   - No text overlaps other text, and no element is half hidden behind another by accident.
   - It is held long enough to read: about 1 s per 3 words, and 3.5 s for a card with figures (full rule: `editing-qa.md`
     row 8).
   - No coastline, border or route runs through a place name: move the name into open space, or give it a halo.
6. **Designed, not default.**
   - No plain dark rectangle with default type (the generic "template" look). Cards use the channel's own type pairing,
     texture, accent shapes, shadow and entrance.
   - Props have depth: thickness, lit and shaded faces, a contact shadow. Nothing is flat clip-art, and nothing floats.
   - Edges join cleanly. Nothing pokes through the ground or a model.
7. **Real brand assets.** A real brand, game, app or product shows its real, current logo, icons and textures. No
   made-up title typeface, no old logo, no old texture.
8. **Physically right motion.**
   - Objects move the way real things do: a page curls and falls. Nothing squashes with scaleY to fake a turn.
   - Two texts never ghost through each other mid-transition. One leaves before the other lands, or one covers the other.

9. **Maps.** Rivers, routes and borders stop at the region they belong to: clipped to it, with smooth polylines (no
   hard corners on a river).
10. **Camera.** Moves never push text or the key subject out of the title-safe area, and never show a layer edge (check a
    still at the end of each push, pan and punch-in). Text shakes with the lens but is not pushed.

Also report anything else that looks unfinished: a hard edge, a seam, a jitter, a frame where something jumps.

The editing defects of the rendered film (flashes, stray frames, freezes, GPU shapes, pops, crops, repeats, sound) are
the rows of `editing-qa.md`; give the reviewer that table's *By eye* column too when it reviews a render.

## TOP PRIORITY: every cut is clean (blocking, every video; gate rows 1-2)
A one-frame black flash between two shots is never acceptable. Each cut is one of two things:
- A clean hard cut. The incoming clip is on screen at least 2 frames before the outgoing clip ends (the builder adds
  `OVL = 0.067 s` to every shot's duration), the incoming layer sits on top (higher z-index), and its first frame is
  already decoded. Nothing black, empty or half-loaded shows between the two.
- Every start time sits on the frame grid, a hair early (`round(t * fps) / fps - 0.001`). A start rounded to 3
  decimals (49.967 for the frame at 49.9667) makes the incoming clip miss its first frame, and whatever lies under it
  (the outgoing clip's next segment, or the black root) flashes for one frame. The overlap alone does not fix that.
- A designed transition from the channel's own set: a whip pan with motion blur plus a whoosh, a match cut, a push,
  a light leak, a zoom-through. Never a dip to black that the reference does not use.
Do this in the builder, for every device (footage, photos, 3D, phone, logo, number, quote, chapter cards), not by
patching the render. On one 10-minute full run, 13 flashes sat on cuts out of 3D cubes, chapter cards, phone shots
and plain footage-to-footage cuts. Every one came from a shot ending on the exact frame where the next one started.

## No animation spam (gate row 21)
Lists of cities, countries or items, labels, dates, key words and logos do not all use the same entrance, even if the
reference channel does. Each text device draws its entrance from a set: a slide from the side with a stagger, a
scale-and-settle, a mask wipe, a type-on, a pin drop on a real map, cards flipping in, a highlight sweep, a split-screen
reveal. Never the same entrance twice in a row, and no type over about 25 % of the film. It should look designed,
not templated. `qa_gate.py audit` classifies every text entrance (slide_l / slide_r / rise / drop / scale / wipe /
flip / fade). It warns on back-to-back repeats and blocks on a type over 25 %. The builder can log its own choices
(`entrances.json`) as a cross-check.

## GPU render trap: CSS filter on text, logos and cards (gate rows 4-6)
On some GPU render workers, a CSS `filter` on a text or image layer renders as a flat solid shape. This covers blur
tweens (`filter: blur(14px)` to `0`), `drop-shadow()` and `brightness()`, plus `backdrop-filter`, `mix-blend-mode`
and `mask-image` over them. A blur tween on a date card showed as a black ellipse behind the text. A
`drop-shadow` on a logo PNG showed a visible rectangle with a pink and cyan outline. Stills looked right; only the
rendered video showed it.
- Never animate `filter` on text, logos or cards. Entrances use transforms, opacity and `clip-path` only.
- **Render every part with a 3 s pre-roll and cut it.** What it really was on that run: for the first
  ~3 s of a part render, the footage was sometimes not drawn under a transparent layer. The flat root background
  (level ~10) showed through as a black ellipse under the vignette's clear core, or as a full-width band under a
  title block, with the text box punched out. It hit the first text card of a part (a date, Chapter III, Chapter VI),
  never mid-part, and came and went between runs on the same GPU type. Baking the vignette into a PNG made it worse.
  Fixes that hold:
  - Build each part with 3 s of the content before it (the film's last 3 s for part 1), silent (no cues, no entrance
    log). Cut those 3 s on the pod with a frame-accurate re-encode (`ffmpeg -ss 3 -i out.mp4 -c:v libx264 -crf 15`).
  - No full-frame translucent overlay layers (vignette, grain, mix-blend) in the page, and no per-clip media
    treatment either: `data-color-grading` arrives about 1 s after each cut (a vignette pop on every shot). Grades,
    vignettes and looks are constant from frame 0 of every shot: apply ONE vignette (and grain) to the whole film in
    post with ffmpeg (a baked alpha PNG through `overlay`, during the pod's pre-roll trim), and keep only plain CSS
    colour filters on the video elements (they apply from frame 0).
  - Scan for full-width flat bands too, not only closed blobs.
- No blur radius in any `text-shadow` on animated text. On the same run, after the filter tweens were gone, a
  `text-shadow: 0 10px 30px` on a date card and `0 6px 18px` on a chapter card still rendered as a flat black slab
  on one worker (intermittent: the same card rendered clean elsewhere). Use hard stacked offsets
  (`0 4px 0 rgba(0,0,0,.45), 0 8px 0 rgba(0,0,0,.18)`) or a gradient plate behind the text.
- Logo and card shadows are baked into the image: a PNG with its own alpha and a soft shadow that follows the alpha.
  The builder's `bake_imgs()` does this with PIL.
- Shade 3D faces with an inset `box-shadow` or an overlay colour, not `filter: brightness()`.
- No `backdrop-filter` and no `mask-image` anywhere. For a lens blur, use a vignette gradient or the media
  treatment of the video itself.
- A grade filter on a `<video>` or a full-frame background picture is fine. The scan below proves it on every render.

## Frame scan of the rendered video (blocking)
`python scripts/qa_gate.py final.mp4 --project PROJECT --timeline TIMELINE.json` runs every scan below on the final in
one command (SKILL.md step 9) and exits 1 on any blocker; what each scanner looks for is described here.
`python scripts/qa_gate.py render-scan final.mp4 --project PROJECT` is the numpy whole-film scan. On a bare
render pod without numpy, `python3 scripts/qa_gate.py frame-scan part.mp4 --offset START > scan.json` does the same per part (or the
joined film), before anyone sees it. It needs only ffmpeg and the Python standard library.
- **Flashes**, every frame. A frame darker than 55 % of both neighbours, or near black between two lit frames.
- **Flat shapes**, at 2 fps. A closed blob of one exact grey level (no grain), at least 3 % of the frame, that does
  not touch the frame edge and differs from its surroundings. Real dark or bright footage always has texture; a GPU
  glitch is perfectly flat.
- **Box candidates**, at 2 fps. Uniform rectangles inside the frame, listed for a look (a plate can be on purpose).
- **Freezes** of 2.5 s or more (ffmpeg freezedetect).

- **Grade pops**: the corners step against a steady centre within 2 s after a cut (a look arriving late).
- **Micro-shots**: two picture changes < 0.15 s apart (a stray source frame at a cut). Designed transitions (whips,
  quote flashes) are passed with `--designed`.
- **Short freezes**: >= 0.3 s with no change after motion, inside a shot.
- **Edge bands**: a flat dark band at a frame edge that was not in the shot's first frame (a move drifting off the
  picture, letterbox bars).
- **Loops / repeats** (`scripts/qa_gate.py loop-scan`, numpy): >= 3 consecutive frames that replay frames >= 0.3 s earlier in
  the same shot, after real motion.

`blocking` (flashes + flat shapes + freezes + grade pops + micro-shots + short freezes + edge bands) must be 0, and
`qa_gate.py loop-scan` must report 0. Then look at the box candidates and at one frame every 6 s
of the render, not the stills.

## Builder gates (all blocking, all film-wide)
The defect table and the by-eye pass are in `editing-qa.md`; the builder enforces these before any render:
- **Text read time** on the ACTUAL visible time (entrance done, clipped by the cut): >= max(0.9 s, 1 s per 3 words),
  >= 1.2 s for a place name in a list. Runs of list labels become a growing list (earlier names stay up); the last item
  borrows time from its neighbour. No text-free shot under 0.4 s except a deliberate montage beat.
- **Cards** are never cut before every item has entered and been held for its read time.
- **Clip windows**: in-point to end of source >= on-screen time + overlap + pre-roll (else move the in-point, split,
  or slow to >= 0.8x); no source scene cut inside a window (3-frame margin); no `loop`.
- **Repeats**: a source window never twice; a non-official source video at most 3 times, >= 90 s apart; the same
  device with the same look at most every ~90 s; the same screen content never twice.
- **Subject centring**: crops, zooms and push ends keep the sharpest region (Laplacian-variance map) in the middle
  60 % and unclipped on the first, middle and last frame (the builder's own reframe check = 0 flags; no skill script yet).
- **Images** keep their native aspect (rendered vs natural within 1 %; scaleX == scaleY); overlay PNGs have alpha 0 in
  their outer 4 px; clip-path entrances keep a margin round the glyphs (descenders, accents).
- **Arrows**: shaft ends at the head's base (butt cap), tip lands within 6 px of the target, head rides the draw-on.
- **Relevance**: a fresh vision reviewer judges a sheet of every shot (first AND middle frame, with the spoken words);
  keyword-only matches, crypto/AI-chip/money-rain stock and stock with burnt-in words are replaced.
