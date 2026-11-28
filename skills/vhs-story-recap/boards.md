# Evidence boards

A board is a narration stretch whose picture is an animated corkboard instead of footage: one full-screen scene
(`board.html`) per board on the `boards` track, with its items in the scene's vars (or written straight into a copy
of the scene for that board). Times inside the board are seconds from the board's start: take them from the voice
(`studio_find_words` for the word each item lands on, minus the board's start). Coordinates are px on a 1920×1080
board; items may sit outside it (the camera pans there). `x, y` = the item's centre.

## The board
- Background: a big dark-brown plane (#2A2018) far larger than the frame, with fine noise and a radial shade
  (#3A2C20 centre → #241B14 at 55 % → #16110C at the edge), plus a fixed vignette on top of the frame
  (`radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,0.6) 100%)`).
- Camera = one transform on the board plane: translate so (cam.x, cam.y) sits at the frame centre, scale cam.z.
  - Each camera key eases in / out over **22 frames** (0.73 s) from where the camera was.
  - A gentle push on top: z × (1 + 0.012 × seconds).
  - Handheld drift: x + 3·sin(frame/23), y + 2.5·sin(frame/31 + 1) px.
  - A stamp landing shakes the board for 9 frames: up to 9 px in x and 7 px in y, fading out.
  - Default key per new clipping / polaroid / photo / index card / calendar / year page / timeline: centre on it, zoom
    so a clipping fills ~55 % of the width (z = 1920 × 0.55 / item width, kept between 0.85 and 1.3); a polaroid
    never fills the frame. **Always write the camera by hand**: whole board → push into the words being highlighted →
    each new item. The automatic camera parks on the last big item and hides the stickies and stamps.
- Exit (zoom-through): over the last ~20 frames (ease in cubic) the camera flies into the exit polaroid's picture
  until it covers the frame (z ≈ max(1920 / picture width, 1080 / picture height) × 1.04). The next segment starts on
  that same picture / the same moment of footage, title card ~0.5 s later.

## Items
| kind | key fields (defaults) | lands with |
|---|---|---|
| `clipping` | masthead, dateline [left, centre, right], headline, deck, body paragraphs, photo (shown halftone), photo label strip, italic caption, highlights [{text, at}], a red handwritten photo note, enter side, w 1000 | slides in from a side (from 1500 px off, rotation +9° settling to its own), paper swoosh |
| `polaroid` | picture or a silhouette ("man" / "woman"), handwritten caption, aspect 4:3 (16:9 for the exit polaroid), tape, halftone, red handwriting on the photo, w 400 | drops in (from 50 px above, scale 1.28 → 1, rotation +7° settling), plop |
| `photo` | a plain print: picture, italic caption, halftone, aspect, w 520 | drops in |
| `sticky` | handwriting, w 230 | pops (scale 0.3 → 1, rotation −12° settling), pop |
| `ticket` | band, title, sub, line 3, number, w 560 | slides up from 700 px below |
| `stamp` | text (two lines allowed), colour, w 300 | slams: scale 2.3 → 1 in a few frames + the board shake, thud |
| `note` | free red handwriting, size 54, written at 16 characters a second | written letter by letter |
| `index` | a lined index card, lines, written at 15 characters a second, w 780 | drops in, then written |
| `calendar` | title, subtitle, days (23), days crossed one by one (an X every 3 frames), a circled day + its label, an extra note ("+3 days"), w 760 | drops in |
| `year` | a year page, crossed out unless told not to, w 560 | drops in |
| `timeline` | title, points [{label, sub}], an arc [from, to, label], last point crossed, w 980 | drops in, the line and the arc draw on |
| `string` | red thread from [x, y] to [x, y] | draws on, pins at both ends |
| `mark` | circle / x / underline / arrow / question, w, h, colour | draws on |

Common fields: `at`, `x`, `y`, `w`, `rot` (degrees), whether the camera re-centres on it, its zoom, a camera offset.

Looks:
- **Clipping**: aged paper (#EEE8DA with noise), torn edges (a jagged clip-path, fixed per item). Masthead in
  UnifrakturMaguntia 70 px (at w 1000; everything scales with w), centred; a dateline row in caps 19 px between rules;
  headline Old Standard TT Bold 76 px caps, line-height 1.02, centred; italic deck 32 px; a short rule; justified
  body 25 px, line-height 1.42 (Tinos); a B&W halftone photo beside or under it with a label strip (Old Standard 27 px
  on #F2F0EA) or an italic caption 19 px. Highlighter: #FDE94A sweeping left → right behind the exact words over
  8 frames, on the word the narrator says them.
- **Halftone photo** (CSS only): a dot screen (`radial-gradient(closest-side, #777, #fff)`, ~7 px cells) multiplied
  with the blurred grey picture at 60 % opacity, then a strong `contrast()` on the wrapper, so dark areas give big dots.
- **Polaroid**: white frame #F8F6F0, padding 5 % (4 % at the bottom strip), shadow `0 14px 30px rgba(0,0,0,0.6)`;
  caption in Patrick Hand (7.5 % of w) dark grey #2B2B2B centred in the bottom strip; red writing (10 % of w) on the
  photo. Silhouette: a grey studio backdrop (radial #D9D9D9 → #9A9A9A → #5C5C5C) with a black head-and-shoulders shape.
- **Sticky**: a square, yellow gradient (#FBE65A → #F6DC3C → #E9C92C), shadow `0 10px 18px rgba(0,0,0,0.45)`,
  Patrick Hand ~17 % of w, #2A2A2A.
- **Ticket**: cream #F1E6C8 with noise, a 2 px #8A7A58 border, a red #C3161C band with Special Elite caps in #FBE9D0.
- **Stamp**: Anton caps, marker red #D3181F at ~90 %, a double border, a grunge mask (holes in the ink).

## Composition rules (from the reference)
- One idea per item, landed on the word that says it. **4–8 items per 15 s.** Never two items landing in the same
  frame.
- Pile up: a new clipping covers part of the last one (offset 200–500 px, rotation −3…3°). Keep the camera's subject
  inside 1920×1080 around its centre; stamps and stickies sit on or next to the item they comment on (within
  ~450 px).
- **Mastheads are invented and generic** ("The Screen Gazette", "The County Record", "The Evening Chronicle", "The
  Horror Dispatch", "Hollywood Daily Wire"). Never a real outlet's name or logo, never a real person's quote that isn't
  on record. Headlines and body state only sourced facts.
- People never shown on camera = silhouettes; real people = public photos (halftone) with their name written in red.
- Highlight the 2–4 words the narration stresses, at the moment it says them.
- Board sounds (when the user has the files): clipping / ticket / index / calendar / year / timeline = a soft paper
  swoosh at 0.3; polaroid / photo = a plop at 0.3; sticky = a pop at 0.3; stamp = a thud at 0.6.

## Examples of items from the reference
Stickies: "Where are they?", "2001 + 23 = 2024 ?!", "next awakening: 2024", "you'll see why...", "one detail left
behind...", "3 days left...". Tickets: "ADMIT ONE • SPECIAL EVENT", "SENIOR PROM 1978". Stamps: "MISSING",
"BUDGET $10 MILLION", "WORLDWIDE $59 MILLION", "THE 23-YEAR RULE", "STALLED", "MOVED TO LOUISIANA", "LAWSUIT",
"0% Rotten Tomatoes", "LEFT OUT", "STILL ALIVE", "NEVER SHOWN". Polaroid captions: "Kenny", "the car was found",
"behind the scenes, 2001". Red marker: string between photos, "?" on a silhouette's head, circles, Xs, a calendar with
each day crossed and the key day circled ("+3 days"), a timeline with an arc ("3 days later"), a year page crossed
out, notes written letter by letter ("more on this later...").
