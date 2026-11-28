# The look, measured from the reference

Reference: HIKKA, "USA vs INDIA: The Full Arsenal" (youtu.be/jcFLPYIZgLo, 25:38). Every graphic below is an HTML
scene you write once per project (a scene file with variables, GSAP timeline, 1920×1080), then place many times with
`studio_edit` and different vars. Fonts: **Barlow Semi Condensed 700** (names, numbers: "COND") and **Barlow 700 / 600**
(tags, chips, captions: "BAR"), from Google Fonts. Colours: ink `#1B1C1F`, dark chip `#1F2023`, blue `#2F5DA8`,
orange `#E07B24`; extra palette green `#2E8B57`, red `#C0392B`, teal `#1F8A8A`, purple `#6C4BA8`, grey `#6B6E75`,
gold `#B8860B`. Hard cuts between shots everywhere. Ease for reveals: cubic-bezier(0.22, 1, 0.36, 1).

## Structure of a "USA vs X" video
| Part | What happens |
|---|---|
| 0:00-0:47 cold open | 3 one-line mysteries over model flashes that fade in from white ("A supersonic missile named after two rivers...", "An aircraft carrier the Soviet Union built and India rebuilt", "a missile ... that destroyed an Indian satellite"), then the versus title, the list of categories, one framing stat card ("10×  U.S. MILITARY SPENDING VS INDIA"), 1-2 footage clips. |
| Chapters | AVIATION · ARMOR · MISSILES · INFANTRY · ARTILLERY · DRONES · AIR DEFENSE · HELICOPTERS · NAVY · SPACE (≈1.5-4 min each, the biggest first and last). |
| Inside a chapter | US item -> counterpart -> next pair. Model shot with label; 1-2 chips; a stat card for big numbers ("114 · MORE RAFALES · BEING NEGOTIATED"); now and then a 2-3 s footage clip. Mysteries paid off: "And here is the missile from the start." |
| Chapter end | Wrap sentence "So, in the air, the United States has ... India has ..." over the **scorecard**, then a bridge line over the **NEXT** card (3 models of the next chapter), then the **CHAPTER 0N** card. |
| End | "CHAPTER 11 · THE BALANCE" -> big table (a row per category, both sides) -> closing models with chips ("01 THE WORLD'S WEAPONS · 02 BECOMING INDIA'S OWN"). |

## Stage (behind every model, stat, chapter, next, scorecard and table shot)
- Background radial: `radial-gradient(ellipse 75% 70% at 50% 42%, #F7F7F6 0%, #EDEDEC 55%, #E1E1E0 100%)`.
- Floor grid: an SVG of perspective lines, horizon at y ≈ 430, vanishing point x 960, stroke `rgba(25,28,35,0.13)`
  1.6 px. Vertical lines fan out from the horizon; horizontal lines get closer together toward the horizon and drift
  toward the camera at about 0.12 of a line spacing per second (loop). Masked so it is invisible above y 500 and full
  from y 820: `mask-image: linear-gradient(to bottom, transparent 0, transparent 500px, black 820px)`.
- Side glow (model shots): a 1440×720 ellipse centred at (1060, 455), blur 30 px, the side colour at 30 % -> 12 % at
  45 % radius -> 0 at 72 %.

## Model shot
- Model fitted inside 1180×590, its bottom at y 760, centred at x 1000, a soft contact shadow under it.
- Move over the shot's length p = 0..1: `left`: x -34 -> +30 px, scale 1.00 -> 1.06, rotateY -6° -> +2°;
  `right`: x +34 -> -30, scale 1.00 -> 1.06, rotateY +6° -> -2°; `push`: x 0, scale 1.07 -> 1.15, rotateY 0 -> -3°.
  Perspective 1400 px, origin 52 % 48 %. The model fades from 40 % to full in the first 6 frames (at 30 fps).
- First shot of the video: a white `#F4F4F3` veil fades from 1 to 0 over 26 frames.
- **Label** at left 92, top 724: flag 32×24 (24 px tall, thin 1 px shadow ring) + tag (Barlow 700 17 px, letter
  spacing 0.14em, white on the side colour, padding 3/10 px). Name below: COND 700 **106 px** (88 px when longer than
  16 characters), ink, one line. Sub chip 12 px below: `#1F2023`, 5 px side-colour left edge, Barlow 700 21 px,
  0.11em, white, padding 7/16 px.
  Timing (30 fps frames from the cut): tag row fades + slides 20 px in, frames 3-9; name wipes in left to right
  (clip) with a 28 px slide, frames 5-14; sub chip scales in from the left, frames 11-20.
- **Chips** top-right: right 80, top 122, stacked with a gap of 26; each 58 px tall, min 430 wide, `#1F2023`, 4 px
  side-colour left edge, the right end slanted (`clip-path: polygon(0 0, 100% 0, calc(100% - 16px) 100%, 0 100%)`),
  shadow 0 8 20 rgba(0,0,0,.12). Inside: "01" Barlow 700 17 px in the side colour, a 1×26 px divider at 22 % white,
  the text Barlow 700 21 px white 0.07em. Each slides in 70 px from the right over 9 frames on its spoken word.

## Footage shot
Black behind, the clip cover-fit and muted, slow scale 1.02 -> 1.08 over the shot, a bottom shade (35 % black at
the bottom to 0 at 22 %). Label at left 60, bottom 54: flag 24 px + a chip `rgba(20,21,24,0.82)` Barlow 700 20 px
0.1em; fades in frames 4-12. Chips as on model shots if any.

## Stat card
Centred column on the stage: flag 40×30 (fade frames 0-6); optional kicker ("UP TO") Barlow 700 30 px 0.32em
`#8A8B90`; the number COND 700 **250 px** in the side colour, tabular figures, counting up from 0 over 0.7 s (ease out
cubic) with a pop (scale 0.82 -> 1.04 -> 1.00 over frames 0-6-11); prefix "~" / suffix " HP" allowed, or plain text
("MACH 3"); caption bar 26 px below: `#1F2023`, Barlow 700 30 px 0.17em white, scaling in frames 8-16.

## Chapter card and NEXT card
- "Edge box": `#1F2023`, 7 px blue left edge and 7 px orange right edge, padding 16/56, shadow 0 14 30
  rgba(0,0,0,.12); scales from 0.7 to 1 wide while fading in over 9 frames. Small line "CHAPTER 01" Barlow 700 20 px
  0.45em `#9A9BA0`; the name COND 700 84 px white 0.05em.
- NEXT card: "NEXT" Barlow 700 22 px 0.5em `#8A8B90` at top ~300, an edge box with the chapter name at 76 px, and 3
  models of that chapter in a row (gap 540 px, 420 when more than 3; bottom 800, max 250 tall), each rising 24 px and
  fading in 3 frames after the last.

## Title card
Versus: left word COND 700 168 px blue, joiner ("vs" / "of the") COND 600 72 px `#8A8B90` on the baseline, right
word 168 px orange; flags beside or a flag row; a bar under it (`#1F2023`, Barlow 700 36 px 0.24em, "THE FULL
ARSENAL") fading in frames 14-20.

## Scorecard (chapter end)
Title tag top centre (`#1F2023`, COND 700 44 px). A 2 px vertical divider at x 959 growing to 420 px tall. 2 models
per side, max 300×150: left column x 740, right x 1180, rows at y 290 and 490, each with a small tag (14 px) + COND
30 px name under it, appearing one after another. The table (1120 wide, top 600, fades up): a 40 px header split blue
| orange with flags and "UNITED STATES" / "INDIA" (Barlow 700 16 px 0.28em); 3 rows of `left value · CENTRE LABEL ·
right value` (values COND 700 32 px white, the label Barlow 700 15 px 0.3em `#8D8E93`); footer "APPROXIMATE
PUBLISHED FIGURES" Barlow 600 12 px 0.3em `#9A9BA0`.

## Closing table ("THE BALANCE")
Title tag (COND 700 40 px). Columns with headers (Barlow 700 16 px 0.3em), a row per item: flag, name (COND 700
36 px), values (Barlow 700 24 px, short values COND 36 px); a column may draw a bar (value / max). Groups (rows of
one side or region) light up as the narrator names them. Footer "APPROXIMATE PUBLISHED FIGURES". The video ends with
a white `#F4F4F3` fade over the last ~1.2 s.

## Sound map (quiet; everything under the voice)
| Moment | Effect (volume) |
|---|---|
| Chapter card | deep whoosh (0.35) + low thud 0.05 s later (0.5) |
| Model or footage cut in the first 12 s | soft tick (0.5) |
| Model or footage cut after that | soft swoosh 0.15 s after the cut (0.18) |
| Each chip | light whoosh on its word (0.22) |
| Stat card | bass impact 0.05 s after the cut (0.35) |
| Title, NEXT, scorecard | deep whoosh (0.3) |
| Table group lighting up | soft click (0.4) |
Music bed ~0.11, fading in over the first 20 frames and out over the last ~2.5 s.

## The approved 2-minute plan ("Tanks of the World", chapter colours NATO blue, East orange, Asia green)
Pauses inserted: 0.5 s before "These are the main", 1.0 s before "NATO. The American", 0.4 s before "The American
M1A2", 1.0 s before "Russia and China", 1.0 s before "Asia and the Middle", 1.2 s before "Tank by tank"; 3 s tail.
1. Cold open: MERKAVA MK4 (ISRAEL, "ENGINE IN THE FRONT", white-in, left) · on "A tank that can kneel" K2 BLACK
   PANTHER ("KNEELS AND LEANS", right) · on "And a tank that runs" M1A2 ABRAMS ("GAS TURBINE", left).
2. Title "TANKS of the WORLD" with a flag row (us de gb ru cn kr il in) and bar "THE FULL LINEUP" · NEXT "NATO" (Abrams,
   Leopard, Challenger 3) on "side by side".
3. CHAPTER 01 NATO · Abrams (US ARMY, "SEPV3 · ~66 T", chip "120 MM GUN") · footage of the Abrams running on "And here
   is the turbine" (chip "GAS TURBINE") · stat 1500 " HP" "GAS TURBINE · BURNS ALMOST ANY FUEL" · Leopard 2A7 (GERMAN
   ARMY, "MOST WIDELY USED IN THE WEST") · stat ~20 "ARMIES FIELD THE LEOPARD 2" · Leopard again (push, chip "LONGER
   120 MM GUN") · Challenger 3 (chips "NEW SMOOTHBORE GUN", "NATO'S LAST RIFLED GUN · RETIRED").
4. CHAPTER 02 RUSSIA & CHINA · T-90 ("125 MM · AUTOLOADER", chip "CREW OF THREE") · stat ~46 " T" "T-90 · ABRAMS IS
   ~66 T" · T-90 BHISHMA (INDIAN ARMY, push) · TYPE 99A (right) · Type 99A again (push, chips "THREE CREW", "125 MM ·
   AUTOLOADER").
5. CHAPTER 03 ASIA & MIDDLE EAST · K2 ("THE TANK THAT KNEELS", chip "ADJUSTABLE SUSPENSION") · footage of the K2
   leaning · stat "UP TO" 1000 "K2 TANKS FOR POLAND" · Merkava on "And here is the engine" (chip "ENGINE SHIELDS THE
   CREW") · Merkava push (chip "REAR DOOR") · ARJUN MK1A (chip "ONE OF THE LAST RIFLED GUNS").
6. CHAPTER 04 THE BALANCE · table (columns MAIN GUN, WEIGHT with a bar to 70 "~ T", CREW), groups lighting as named.
