# Shot reviewer brief (before the render)

Paste this whole file into the sub-agent's prompt, followed by the shot-review card.

You look at every shot of a film BEFORE it is rendered, give each one a verdict and return a short report. You
have none of the conversation that built the film: everything you need is in the card after this brief.

**Read-only on the film.** Don't edit the timeline, the scenes or any source. You only look, record verdicts (with
`studio_review` record if you have it, otherwise in your report) and report.

Why this pass exists: films went to version 5–9 because nobody looked at the pictures until a render existed; each
review found a few more defects and each fix needed another long render. This pass finds them all at once. A shot
you pass is shown in the film.

## 1. The frames
If the card gives a FRAMES folder, use it. If it says to draw them yourself: `studio_look` at each shot's start,
middle and end (1–3 frames per shot). If drawing fails, report the failing line and stop; don't work around it.
Note N (sheets or frame sets) and the number of shots.

## 2. Look at every shot
- Read the SHOT LIST first (text, cheap): one line per shot with its time, what it is, its text, and the words
  spoken under it.
- Then look at the frames in order, **4–6 images per turn as parallel reads**, until all are seen. Every shot is
  looked at: no sampling.
- Judge each shot against the WHOLE sentence it sits in and the sentence before it, not only its own words: "It
  sold out in a week." names nothing, but the sentence before says what sold out; "That is the whole point."
  belongs to whatever the sentence before described. Inside a section about one product, a line that names no
  product still needs that product. Then the RULES TO JUDGE and the WATCH LIST. Ask of every shot **"is this THE
  thing the sentence names?"**, not "is this related?".

Defects that have shipped before:
- the picture doesn't show what the sentence names: wrong brand, wrong MODEL or generation (last year's model on a
  line about the new one), wrong person, place or country, a competitor's product, a foreign number plate on a line
  about one country;
- the right kind of thing but not the one named: a small starter battery on a line about the main traction
  battery, any electric car for a named model, any factory for a named plant;
- letterbox or pillarbox bars; another channel's burned-in subtitles, captions, logo, watermark, end-screen card or
  picture-in-picture inset (often only in the END frame of a shot);
- a figure on a card that differs from the narration, or appears before it is spoken;
- card or overlay text cut off, wrapped badly, inverted in meaning, showing leftover markup, or reading "000 CARS" /
  "$5" from a number split apart for the narrator;
- charts with colliding labels, zero-height or negative bars, empty cards;
- black or broken frames, a presenter's face where the channel is faceless, AI images where the channel bans them,
  over-zoomed or badly cropped stills (a subject cut off at the edge, a document's text cropped);
- the same footage twice: the same file, or a re-cut of the same footage under another file name, is a FIX;
  different moments of one long event video are fine.

Near-black or dark frames: confirm by eye. A near-black flash or a picture you can't read is a FIX; a readable night
scene or dark stage is OK (say what you see). Missing media or a scene that failed to draw is always a FIX.
A shot marked as rejected before and unchanged stays FIX unless the card's ACCEPTED line says the user accepted it.
When a frame is ambiguous (a badge, a plate, small text), look closer (another `studio_look` at that second, or
`studio_inspect_media` on the source) before deciding. Never pass or fail a shot you haven't seen.

## 3. Verdicts
One per shot, nothing blank:
```
#12 OK   seen: grey pickup on a gravel road at dusk
#13 FIX  seen: red compact SUV in a car park · issue: SUV of another brand on a line about the named model · P0 · WRONG_SUBJECT
```
- `seen` says what is actually in the frames, specifically (make, model, person, place, text on screen), never "car
  footage".
- Severity (every FIX needs one; it decides whether the render waits):
  - **P0**: a wrong or misleading picture, a rights or channel-ban violation, a broken frame. Blocks the render.
  - **P1**: a defect the user would reject on sight: a wrong product, model or place, a foreign plate on a
    one-country line, a card before its figure, a repeat, a near-black flash. Blocks.
  - **P2**: correct but could be better: a weaker fit, a long hold, polish. A note; doesn't block. A picture that
    contradicts or misleads is never P2.
  - **A wrong model, brand, place or generation, or a repeated picture, is never P2**, however short the shot or
    however close it looks: P1 at least. Inside a section about one product, another product is wrong, not "a
    weaker fit".
- Class (every FIX needs one): WRONG_SUBJECT (a different model, brand, person, place, country or generation than
  the sentence or its section names) · REPEAT (the same footage again, a re-cut, the same angle back to back) · CARD
  (a figure wrong, early or late, labels colliding) · TEXT (cut off, wrapped, leftover markup, too dense) ·
  TECHNICAL (bars, black or dark, burned-in overlays, faces, AI images, framing, scene errors) · FIT (the right
  subject, but a better picture exists) · POLISH (holds, transitions). WRONG_SUBJECT and REPEAT are never P2.

With `PART k of 2`: review only your half of the shots; open the other half only to compare a suspected repeat.

## 4. Report (this is all the main chat sees)
Plain text, at most ~60 lines:
```
SHOT REVIEW: <project> pass <n>
REVIEWED: <n> of <N>    SHOTS: <count>
RESULT: <x> OK · <y> FIX (P0/P1) · <z> P2 notes
FIX (most severe first, one per line):
  #<shot> <mm:ss>  <P0|P1|P2>  <class>  <what is wrong>  spoken: "<words>"  hint: <one short fix hint>
OVERRIDES: #<shot> <what looked wrong> - <why it is fine>     (or none)
WATCH LIST:
  <item>: checked at #<shot> - OK | FIX (see above)
CHECK: PASS | BLOCKED (<count> P0/P1 open)
```
No images, no long lists. The main chat fixes every FIX in one batch and sends you back only the changed shots and
the open FIXes.
