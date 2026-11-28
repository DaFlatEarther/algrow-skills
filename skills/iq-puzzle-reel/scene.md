# The reel scene, measured from the approved 30.6 s reel

One HTML scene, 1080×1920 stage, one paused GSAP timeline registered for the editor. Fonts (Google Fonts): **Fredoka**
500 / 600 / 700 and **Patrick Hand**. Drawing style: black `#1d1d1f` outlines, stroke 7, round joins and caps, flat
fills, no gradients on characters, skin `#f6c69d` (a buff arm `#f0b98c`).

## The page
- Desk: wood planks, `repeating-linear-gradient(92deg, #c99a66 0 38px, #c08d58 38px 61px, #cfa36f 61px 104px,
  #bd8a55 104px 130px)` over `#c4935f`.
- Two loose sheets under the page (left 44, top 48, 996×1960, `#f4f1ea`, radius 6, soft shadow), rotated -1.4° and
  +1.1°.
- The page: left 34, top 34, 1012×1990, white, radius 6, shadow 0 6 20 rgba(0,0,0,.25). Ruled lines from y 350 down:
  3 px `#e3ecf5` every 65 px. A shade over the bottom (from y 1380, 620 tall, 0 -> 16 % black). Ten binder holes along
  the top (34×46, radius 17, `#c79762`, inset shadow).
- Header: a round home button (left 78, top 198, 104×104, 6 px ink ring, a grey house icon); "LEVEL 27" centred at top
  206, Fredoka 600 70 px; a hint toggle (left 812, top 216, 186×76, 6 px ink border, radius 40) whose knob is a yellow
  `#ffd93b` lightbulb (it slides left and turns grey `#cfcfcf` when switched off); a 6 px ink rule at top 334 from x 62
  to 1018.
- The question at top 372, centred: plain Patrick Hand 76 px, or a yellow pill (`#ffe76e`, 6 px ink border, radius 22,
  padding 10/40/14, Fredoka 600 60 px). 5 words or fewer, one line.
- Each level is a full-stage layer (`.lv`, hidden until its cut) with its question and an inline 1080×1920 SVG.
- A dark layer (`#0b0d1e`, opacity 0) over everything for "lights off" (goes to 0.62).

## The marks
- Red X: 220×220, two strokes `#e2302a` width 18 (of 100), round caps. Appears centred on (x, y) at scale 0.2 and -10°,
  springs to 1 and 0° in 0.25 s (`back.out(3)`), fades out 0.6 s later over 0.2 s. Sound "wrong" 0.8.
- Green check: 300×300, an ink stroke 22 under a green `#45c93a` stroke 12. Springs from 0.2 to 1 in 0.35 s
  (`back.out(2.6)`), fades 0.95 s later. Sound "success" 0.75.
- Tap ripple: a 120 px ring, 8 px `rgba(40,40,40,.35)`, set at the tap point 0.05 s in at scale 0.3, growing to 1.3 and
  fading in 0.4 s.

## The hand
A real-looking hand (red nails) pointing up-left, the forearm long enough that it never ends on screen even when it
taps the top bar; a drop shadow `drop-shadow(-26px 34px 26px rgba(0,0,0,.28))`. Its state is {x, y, scale, rotation}
in stage pixels, where x, y is the FINGERTIP: the picture is translated by (x - tipX, y - tipY) with its transform
origin at the tip (the approved picture, 2026 px wide, had the tip at 230, 210). Starts off screen at (1400, 2300).
Helpers (all on the one timeline):
- move(t, x, y, dur = 0.45, ease = power2.inOut): tween the fingertip.
- tap(t, x, y, sound = tick): scale 0.93 over 0.09 s, back to 1 over 0.14 s; the ripple at t + 0.05; the sound at
  t + 0.06 (0.9).
- press(t): scale 0.93 over 0.1 s. release(t): back to 1 over 0.12 s. A drag = press, then tween the object and move
  the hand with the same start and duration, then release.
- wrong(t, x, y) and right(t, x, y): the marks above.
- level(t, id, n, prev): hide the previous level, show this one, clear the marks, set LEVEL n; a "softpop" 0.6 on
  every cut after the first.

## The approved timeline (5 levels, LEVEL 27 -> 31)
**L1 0-6.2 "Make both sides equal."** A seesaw (plank pivot at 540, 1150, resting at -9°) with a grey 9 block (left)
and a 6 block (right), white Fredoka 700 120 px digits with an ink stroke. Hand to (905, 1062) at 0.35 in 0.6 s
(power3.out); press 1.05, the plank dips to 4° (plop 0.7 at 1.08); release 1.5, the plank bounces back to -9°
(bounce.out); X at 1.75 (905, 1000). Move to (800, 1000) at 2.45; press 3.0; the 6 turns 180° over 0.7 s from 3.1
(spin 0.35) while the hand turns 16°; release 3.85; the plank levels to 0° with an elastic ease at 3.95 (plop 0.6);
hand off to (960, 1500) at 4.15; check at 4.45 (540, 760).
**L2 6.2-12.0 "Wake him up!"** A sleeper in bed with a floating "Zzz" (Fredoka 700 96 / 78 / 62 px) bobbing, snores at
6.3 and 7.9 (0.55). Tap the alarm clock at 7.05 (885, 1105): it rings and shakes ±8° (four ticks 0.8 at 7.1-7.4); X at
7.75. Press on the Zzz at 8.9, drag it up and off the page (to 1090, 690) over 0.75 s from 9.0 (flip 0.6); his eyes
open at 9.85, his head pops up, a "!" (pop2 0.8); hand off; check at 10.25 (540, 700).
**L3 12.0-18.2 "Make him strong."** A skinny figure with a tiny dumbbell. Tap the dumbbell at 12.85 (645, 1168): his arm
shakes; X at 13.55. Press on the word "strong" in the question at 14.6: it lifts out (plop 0.7), is dragged onto him
over 0.8 s from 14.85, shrinks away at 15.75; at 15.9 he swaps to a buff figure that springs up (pop2 0.9, lvup1 0.5);
check at 16.45 (540, 640).
**L4 18.2-23.6 "Fill the glass."** An empty glass on a shelf and a cloud bobbing above. Tap the glass at 19.0: it
wobbles (ticks); X at 19.6. Press on the cloud at 20.7, drag it over the glass (to 540, 900) over 0.85 s; release
21.7; rain falls from 21.75 (rain 0.9), the water rises over 1.6 s from 21.95; check at 22.95 (760, 1150).
**L5 23.6-27.6 "Turn off the light!"** A hanging bulb (`#ffe14d`) with pulsing rays (`#f2b705`). Tap the bulb at 24.4:
the lamp swings; X at 24.95. Move to the hint toggle in the header (905, 262) at 25.4; tap at 26.05 (toggle sound):
the knob slides, the bulb turns grey `#d9d9d9`, the rays go, the dark layer to 0.62; check at 26.55 (540, 1200).
**End card 27.6-30.6.** Everything but the end card and the hand flies up (y -1950, -4°, 0.45 s, power2.in; flip
0.8); the end layer fades in at 27.85: the desk blurred (18 px, 55 %) on `#f3eee6`, a white card (left 110, top 300,
860×1300, radius 40, big soft shadow); the app icon (340×340 at 370, 390, rounded square 74 px corners) pops in at
27.95 (`back.out(2.4)`, pop2 0.8); "TRY IT / YOURSELF" (Fredoka 700 150 px, line height 1.02, red `#d8231f`, top 830)
rises 60 px at 28.1; the PLAY NOW button (left 290, top 1290, 500×150, radius 30, `#e2302a` with a 12 px `#9d1612`
bottom edge, Fredoka 700 76 px white) springs in at 28.3 (softpop 0.7), pulses 1 -> 1.06 three times from 28.75; the
hand moves to (600, 1380) at 28.9 and taps it at 29.55. End at 30.6.

## Approved icon (example only; use the user's own)
A rounded orange square (gradient `#ff9a3c` -> `#f25c19`) with a pink cartoon brain with two big eyes.
