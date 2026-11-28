# Quality rules: motion, smoothness, detail, look

Merged from the original production's "perfection pass" ("the repeating animations kinda piss me off... make
perfection, smoother, everything corrected even the smallest detail"), its "smooth and subtle pass" ("make the
motions smoother and subtle the bounce... track the words properly... a little smoother so it doesn't look too
fast") and the measured house style. Where an older note conflicts with these, these win.

Timings are in seconds. The original ran at 60 fps; the app renders at 30 fps, so a 0.03 s step is one frame.

## 1. Zero visible loops
- No repeated cycle the eye can lock onto: no `Math.sin(t)` of time, no modulo-of-time cycles, no GSAP
  `repeat: -1`, `yoyo` or repeating keyframe lists. That includes weapon swings every N frames, arm wobble,
  blinking anger marks, looping sweat drops, breathing sines, plume sines, soldier bobs, flag ripples on a sine,
  stick waves, sine trembles, pulsing rays or motes. Search your scene files for `sin(`, `repeat`, `yoyo` and `%`
  on a time value, and remove every one.
- Replace them with **authored, one-shot acting**. Each motion has: a reason in the narration; a start word;
  anticipation (0.05-0.1 s); a fast action, with a smear or speed arc only on the 1-2 fastest frames; overshoot,
  then a settle; a **still hold**.
- **Weapons.** Each arm gets 1-2 distinct, differently timed swings (different angles and speeds) landing on the
  narrator's stresses. Then it rests, raised and nearly still.
- **One-shot effects.** Sweat: one drop that forms, slides, falls and is gone, timed to a word. Anger marks pop
  once and stay.
- **Ambient life** only where a still drawing would look dead, and only from smooth seeded noise: value noise
  (seeded random values at integer steps, joined with a quintic smoothstep so velocity is continuous), two layers
  (0.75 x noise at a period of about 0.67 s + 0.25 x noise at 0.43 of that period), at most 1 px and 0.5°, a
  different seed per element so nothing moves in sync. Compute it from the scene's time, never from
  `Math.random()` per frame (the render seeks frames out of order and must get the same picture every time).
- **Shakes and trembles** use the same noise with an envelope (attack then decay), never a fixed-frequency sine.

## 2. Pose-to-pose timing (measured on the references)
- **Moves** take 0.25-0.5 s, eased, with a long ease-out tail (0.3-0.8 s).
- **Holds** are dead still, 0.75-3 s. Motion clusters on the word; between words, things rest.
- One focal motion at a time; the rest of the frame holds.
- Expression, mouth, eye and brow changes are drawing swaps (instant, optionally a 0.07-0.08 s squash/pop).
  Body, arm and head moves are tweened.
- **The camera is mostly locked:** hold perfectly still, then glide (cubic-bezier(0.39, 0.01, 0.51, 1.05); in
  GSAP a `power2.inOut` is close) and hold again. Never faster than about 2100 px/s of screen motion at the peak.
  No drift, no shake, no continuous slow push ("screensaver" motion). A new framing is reached by CUTTING (a
  crop-jump), not by travelling.

## 3. Bounce and overshoot (characters, faces, tags, icons, labels)
- Overshoot at most 4 % (a pop goes about 85 → 103 → 100 %), and only ONE overshoot. No second bounce.
- Springs: damping ratio at least 0.75 (0.75-0.9), low frequency for a slow settle.
- Squash and stretch at most 5 %, only on real impacts (landing, punch contact): 1 → 0.96 → 1 over about 0.27 s.
- Hops, bobs and recoils stay small. No idle bounce at all.

## 4. Speed minimums
| Thing | Minimum |
|---|---|
| pops and entrances | 0.2 s |
| exits | 0.27 s (exits finish fully; never cut off mid-animation) |
| letter rise (labels) | 0.15 s each, 0.05 s stagger |
| fill fades | 0.2 s |
| circle wipes | 0.23 s |
| colour crossfades | 0.5-0.6 s |
| character pose changes | 0.17 s |
| head turns | 0.13 s |
| blinks | 0.1-0.13 s |
| follow-through (beard, plume, sleeves) | lags the main move by 0.03-0.07 s, settles over at least 0.2 s |
| camera glides | 1.6-4.5 s |

Fast actions that must stay fast (punch contact, spit, a goblet drop) keep their speed, but get a softer
anticipation and a longer settle (at least 0.23 s).

## 5. Smoothness
- Velocity is continuous everywhere. No linear position, scale or rotation ramps (GSAP `ease: "none"`); opacity
  fades of 0.13 s or less may be linear.
- Every start eases in, and every stop decelerates into its rest pose. Nothing stops dead, except at cuts and
  impacts.
- No element appears or disappears on a single frame, unless it is a deliberate drawing swap or a cut.
- Nothing jitters from sub-pixel rounding. Check slow moves at 1:1 on still holds.
- No picture may be missing on a shot's first frame (build-chapter.md: preload images).

## 6. Word sync
- Every visual accent (pop, swap, impact, fill, label) and every sound effect lands **0 to +33 ms after the word
  starts**, never before.
- Accents always come from the word timings: anchor the clip to its word (`w:<index>`), and give in-scene accent
  times as vars computed from `studio_find_words` minus the clip's start. Re-compute them after any voice change
  (words moved 0.08-0.25 s when the voice was re-timed once).
- At most one accent per sentence. The rest of the frame stays calm.

## 7. Detail at 1:1
Inspect stills at full size and 1:1 crops, not only thumbnails:
- brows fused into the eye construction, eyes and pupils aligned, the expression readable;
- stroke weights consistent; outlines closed, no gaps between fill and outline;
- no z-order mistakes (arms over or under borders correctly);
- no clipping at the frame edges;
- text kerning and legibility; labels never awkwardly over borders or faces;
- colours on the palette; one light and shadow direction;
- nothing in the date badge box (x 1534-1882, y 903-1006).

## 8. Composition and clarity
- 3-7 elements on screen, empty space, rule of thirds. Every element serves the narration.
- One idea per shot. New information is held readable at least 1.5 s.
- Mean shot at least 4.5 s per chapter; no shot under 2 s except at most 2 single-word punches.
- At most one gag per 3 s; never a gag on top of a new fact.

## 9. Text budget
Only: the date badge; a first-appearance name tag; a spoken number; map labels for named places. At most one text
element besides the badge (one map's labels count as one). No captions, stamps, signs, speech bubbles or title
cards.

## 10. House look (defaults from the references)
**Format.** 1920x1080 landscape. Hard cuts by default.

**Map**
- Parchment land and sea (`#E8DBB3`), a brown ink coast of about 2 px with a soft shadow band on the sea side.
- Borders smoky and faint, never black.
- Flat saturated fills ONLY for the named polities; everything else is neutral parchment.
- No grain, no vignette, no boil.

**Map labels**
- Big: at least 54 px on screen.
- A rounded handwritten face (Patrick Hand), written on letter by letter as they are named (0.15 s per letter,
  0.05 s stagger).
- Placed clear of borders and faces.

**Territory faces** only when the polity reacts to the narration, never as decoration: brush-mark eyes fused with
V brows, at about 40 % of the territory's width. Arms grow from behind the border, then settle and rest. They
don't loop.

**Characters**
- Painterly vector: appealing chibi proportions (big head, small body), a heavy short brow, a clean warm-brown
  outline, one cel shade, one consistent light direction. Variable-width brush outlines and layered shading where
  it adds polish.
- On maps they get a contact shadow.

**Name tag**
- A small yellow role word (`#F5FC62`) over a white name (`#FEFEFE`), both heavy rounded capitals (Nunito Black)
  with a black outline about 10 % of the cap height (stroke painted under the fill), the letters jostled very
  slightly (a fixed small offset and 2° tilt per letter, not animated). The name's cap height is about 92 px, the
  role word 0.44 of that. The whole tag is tilted -8.6°.
- It pops in on the word: scale 85 → 103 → 100 % over 0.33 s (ease out, then ease in-out), the role word 0.05 s
  after the name. Exit over 0.27 s. Held at least 1.5 s.
- It never covers a face or the badge.

**Date badge**
- Bottom-right: a 348x103 px slanted box (the left edge slanted by 30 px) at x 1534, y 903; yellow (`#FFF180`)
  with an 8 px black outline and a darker band (`#C3AF5E`) across its lower-left diagonal; the year in black
  Poppins Black at 74 px.
- Slides in over about 0.22 s, decelerating, with no overshoot.
- When the year changes the digits roll like an odometer, clipped inside the outline, easing in and landing
  decelerating (a year never ticks back).
- Continuous across chapter seams (the same year shows on both sides unless a new year is spoken).

**Sets** are designed (depth, light, props), each with a colour key: warm gold for power, purple or magenta for
madness, grey for doom, near-black for sombre beats.
