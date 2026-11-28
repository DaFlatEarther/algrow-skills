# The house style, measured

Every number was measured from the two approved renders (a 61-second demo: 14 shots; an 18-minute film: 254 shots,
17.97 min), plus an earlier measured style reference for the type. Bands, not points: a film passes when it sits
inside a band, never by matching one number. A band is only widened to admit something approved on sight, never to
admit something merely produced. 1920×1080, 30 fps; frame counts below are at 30 fps.

**This describes behaviour, not content.** Learn the motion language and easing, the pacing ratios, composition and
hierarchy, transitions by boundary type, hold times, how type sits over a picture. Never infer: "a person appears at
0:03", "a graph after N seconds", "five images", "the demo's clips", "the demo's shot order".

## Pacing
| Shot kind | Median (demo / long film) | Band |
|---|---|---|
| clip | 3.56 s / 4.40 s | 2.3–6.2 s |
| photo | 4.55 s / 4.60 s | 2.6–6.5 s |
| graphic | 6.47 s / 3.97 s | 2.6–9.0 s (a statement over a bed is shorter than a built chart) |
| evidence (article) | 5.87 s / 8.10 s | 4.5–10.5 s |

- The rhythm is about 3.5–4 s. Don't speed the whole film up unless asked.
- **A shot carrying information is held longer than a shot that only has to be seen.** Ratio of dense to footage
  hold: 1.8 in the demo, 1.09 in the long film, band 1.05–2.6. Never flatten everything to one length.
- Narration controls pace: long for detailed explanation, medium for normal, short for emphasis. The one fast
  exception: an escalating run of 3 shots at 0.7–1.4 s each (three rising figures, each on its own shot at its own
  screen position: left, centre, right).
- A card spans its whole claim: don't cut away mid-sentence while the point is still being made.
- Cut boundaries are floored to the frame, never rounded (rounding can start a shot's own word in the previous shot).

## Transitions
House transition: the **cross-dissolve**, length by what it joins (measured frames → band):
| Boundary | Measured | Band |
|---|---|---|
| clip → clip | 5.5 | 4–16 |
| into a designed frame | 8.5 (clip → graphic) | 5–11 |
| out of a designed frame | 7.0 (graphic → clip) | 2–9 |
| into a photograph | 12.5 | 9–16 (the slowest hand-off) |
| out of a photograph | 2.0 | (the fastest) |
Hard cuts (≤2 frames): 3 of 13 measured, up to 35% of boundaries. **No flashes, no wipes, no effect for its own
sake.** Designed frames get a short blend so two compositions are never readable at once. Transitions carry
continuity: clean cuts, controlled dissolves, match cuts, scale matches (photo → slow push → match the object →
footage of the same subject; article → highlight → related footage). A transition never breaks the alignment of a
picture with its phrase.

## Camera and image motion: restrained, eased hard, mostly pulling back
- Share of shots that move: 0.70 in the demo, 0.857 in the long film; band 0.45–0.92.
- Travel (scale change across the shot): median 4.5%, band 1.5–9%, hard max 11.5%. Footage is capped at 8%.
- Direction: pull-back (6 pull-backs to 1 push-in) on footage.
- **The easing is the signature**: 71% of the move happens in the first quarter of the shot (linear would be 25%;
  band 45–95%). It starts, then settles. Use a strong ease-out, not linear. Copy the curve, not just the distance.
- By kind: clips move (travel ~7%), photos move (~3.8%), **designed frames do not drift (0%)**: movement belongs to
  recorded material.

### Stills: composition first, motion second
> "Do not ask 'how much can I zoom this image?' Ask 'what framing makes this image easiest and most pleasant to
> understand?' Then add only the minimum movement needed."
- Default: 100% framing → very slow push to ~103–108% → hold. **Not** 100% → 120–140%. Not every image moves:
  about every third still stays still. A static image with a small caption and a clean transition is a finished
  shot.
- **Fill or preserve**: filling 16:9 throws away part of the picture (median 15.6% of the long axis across a
  154-still library; a third of the car on the most important photos). If filling would discard ≤8% of the long
  axis: fill. More than 8%: preserve: the whole picture over a dimmed, blurred copy of itself (or a photo card).
  Wide sources (over ~1.9:1) play fit-to-width on a blurred bed.
- A closer crop only with a stated reason written on the clip (a small important detail, evidence, a named
  component, a deliberate wide → detail move). Never because the image is static.
- Framing test: Can I see the main subject? Can I still read the setting? Is anything important cut off? Does the
  crop look natural? Does the zoom add anything? Would the wider framing look better? **If wider is stronger, keep
  it wider.** Never: a face touching the edge, a car heavily cut off, a phone or screen carrying the evidence
  partly removed, text in the image cropped, an object grown too big for the frame.
- Photos are 16:9 or 3:2, not 4:3, and show a WHOLE OBJECT, not an unreadable macro.

## Type
One family: **Montserrat ExtraBold** (fallback Arial Black, Impact), drop shadow only: **no outline, no stroke, no
glow, no decorative underline, no decorative full stop**. Accent yellow **#FAD410** (RGB 250, 212, 16); cream
#FFFDF4; white #FFFFFF; alert red #FF1E1E; dark ground #0A0A0A.

| Treatment | Spec |
|---|---|
| Text over footage (figures, hard claims) | ALL CAPS, accent yellow (or white), **centred** in the frame (centre y 0.498, band 0.40–0.60; x 0.49), cap height 10% of frame height (band 7.5–13.5%), held ~2.2 s (band 1.4–4.2 s), rises in over ~12 frames (band 6–20, ~0.4 s). Not on a lower third by habit. |
| Always one line | fit the size to the width (caps advance ~0.70 em; nothing crosses 86% of the frame width); never wrap |
| Shadow | soft and close: about size/24 px across, size/18 down, size/16 blur, black at 0.78 opacity. A hard zero-blur offset doubles every letter. |
| Technical lower third over live footage | the second weight: Montserrat Regular/Medium, white, soft shadow, no stroke ("Telematics Control Unit (TCU)") |
| Full-screen statement | Montserrat 800, cream, shadow 7px 9px 12px rgba(0,0,0,0.8), two short lines max, over a contextual blurred bed, never on black; optional small kicker above (Montserrat 500, 30 px, letter-spacing 0.16 em, #8C8C80); a slow 1.00 → 1.05 move |

- **Text appears only for a number or a hard claim.** No running captions. At most ~1.2 text events per minute;
  big hero text about once per minute.
- A number never stands alone: NUMBER + 2–4 words ("40% AT BEST", "16:1 COMPRESSION", "100% TARIFF"). Figures
  display as the script says them.
- Text lands ON its spoken words (no more than ~0.25 s early) and is gone or settled before the next idea.
- Hierarchy from scale, weight, spacing, opacity, position and one restrained accent. Image + clean text, never image
  + line + box + dot + label + second label. **Don't make everything yellow**: the accent marks one thing.
- A line on screen is the viewer's takeaway, taken from the SCRIPT sentence (the clause this beat speaks), wrapped
  on word boundaries, never ending a line on a small function word, years written as digits. Never the plan's
  internal reasoning, never a raw character slice.
- **Readability by local darkening only**, measured from the pixels behind the words: a bottom gradient for bottom
  text, a soft radial for centred text, a side gradient for side text, each keeping its far side clear; a global
  vignette only when the frame is bright everywhere. Never a full-frame scrim; dark footage gets none; a light
  evidence page gets none. Faces, vehicles, products and evidence stay visible.

## The cards and designed frames

### Evidence / article card (the approved evidence treatment)
- Light paper ground #F7F5F0 with a faint vignette; a small red date chip (#D6231C, white Montserrat 700, 24 px,
  letter-spacing 0.04 em); a large **serif** headline (Georgia bold, ~78 px; 86 px when there is no subject, black
  #0B0B0B), exactly as published, sentence case; a short standfirst (serif 30 px, #3A3A38); the publication's
  wordmark (serif bold 40 px) over a rule.
- The operative phrase is set **bold italic** and marked with a yellow highlighter that wipes **left to right, one
  line at a time, at constant speed** (so a shorter line takes less time): the first line over roughly 1–3 s, the
  sweep ~118 frames in all (band 60–160), finished by about 70% of the shot. The page must be light: the highlight
  goes muddy on a dark page.
- Headline cap height ~12.6% (band 9–18%), in the upper third, left-set (centre ~0.32, 0.27); held ~4.7 s (band
  3.5–7.0 s); whole card held 6–10 s.
- Optional subject: a black-and-white cut-out outlined in red, standing on the right, facing INTO the frame toward
  the headline (mirror it if needed). A tall portrait centres at ~0.63 of the width and may sit flush on the bottom
  edge; a vehicle is about twice as wide, so it gets its own position clear of the copy and stands slightly above
  the bottom edge (a car cropped at the tyres reads as a mistake). No subject: centre the whole page ("solo") so it
  doesn't read as a missing asset.
- A slow push 1.000 → 1.035 so the page is never fully static. A brand logo may fade in over the page and hold ~1.3 s.
- **Accuracy**: headline, date and masthead belong to a source that actually published the claim. Never our words
  under a real masthead. Read the article before using it. Each evidence card shows its own article: check each one
  at its own time in the render.

### Photo card (limited: a still that can't go full frame)
- The photo with hard edges, no rounded corners, a drop shadow, 68.8% of the frame wide, horizontally centred, top
  edge at 12.5%, over a blurred copy of itself (scale ~1.85, blur 16 px, brightness 0.86) with a vignette. Never blur
  above ~20 px (the subject becomes blobs).
- Label in heavy type below the card, fading in ~0.5 s after the card lands, over ~0.5 s, rising from below, in its
  own band (the card never grows into its label).
- 3–4 s. Real footage never goes inside a bordered card with a burned-in label: footage plays full frame.

### Subject stage (the hook, and an important person or product introduction)
- One isolated subject (transparent PNG) on a neutral ground: dark clean, or a dark grid that stays subtle (never
  graph paper). Real subjects and products, never icons.
- Entrance: starts 5.5% of the frame height below its final place, scale 0.965 → 1.0, over 18 frames, then a slower
  8-frame settle, then HOLD at least 24 frames. No overshoot, no bounce, no pop, no instant exit. Drop shadow under
  the subject.
- Supporting evidence (a headline in our type, attributed; a stat; a second object) arrives only after the subject
  has settled (+6 frames), never competing with its entrance.

### Logo cluster (several companies where identity or relationship is the point)
- Background: live video **still playing**, heavily blurred (not a still).
- Transparent logos in a loose 2×2 grid, each 25–30% of the frame width, bleeding past the edges.
- Staggered: the bottom two together, then top-left ~0.33 s later, then top-right ~0.33 s after that; each fades
  0 → 100% over ~0.35 s while rising slightly; the whole build ~1.0 s; then hold still.

### The two approved graphs, and no others
Only when the viewer needs a trend, a change over time, a comparison, a rise or fall, several data points. "$12
billion" alone is not a graph: a number over the subject is enough. Never invented in-between points; a series drawn
to the shape a sourced figure describes is LABELLED with that figure, not passed off as tick-by-tick data.
- **Graph A, the dark documentary line**: a drawn surface, not a photo (radial ground #22221A → #16160F → #0C0C08;
  a fine grid in yellow at ~5.5% opacity over a coarse white one at ~5%; an edge darkening). A heavy L-shaped axis in
  the accent yellow drawn on as the plot opens; ticks a reader recognises (1, 2, 2.5, 5 × a power of ten); the scale
  in a left gutter; the line DRAWS; a decline turns red; an endpoint guide; the callout arrives only after the chart
  has established itself; real hold. For beats too short to read a full chart, strip the axis furniture and keep the
  fall and the figure.
- **Graph B, the bar comparison**: the same kind of surface, labelled ticks (Montserrat 500, 30 px), dashed value
  guides (4 px) from the axis to the top of each bar, solid bars (#ECECE2; the highlighted one in accent yellow) with
  a hard offset shadow (14 px 14 px, black at 0.42), value labels in Montserrat 800 ~68 px, category labels Montserrat
  700 ~34 px, staggered in. A lighter editorial canvas (light ground, title on top, small context line) suits a
  calmer tone.
- Progression: establish → axes and context → data → the key point → highlight → conclusion → HOLD. Reading time
  decides the length (orient, then each element, compare, hold); a chart that needs ~6.5 s doesn't get 3.2 s. The
  graph's motion is the one praised: clean composition, visible context, the line draws, meaningful points, the
  important part highlighted, the conclusion after.

## The premium treatments are rationed
Four premium styles: **subject cut-out · logo / company · article / evidence · graph / data.** In the first minute
of a long film each appears about **once** at most (graphs up to twice when the narration carries two important data
moments). Ceilings, not quotas: zero is fine. Across the rest of a ~20-minute film they stay occasional highlights.
**Style doesn't decide when to animate**: never map every person to a cut-out, every company to a logo, every number to
a graph. Pick the LOWEST motion level that communicates (visual-concept, levels 0–4).

## Sound
- Voice first; the music bed (`studio_music`) well under it (an early approved cut ducked the bed from 0.42 to 0.16 of
  full under the voice).
- Sound effects mark EVENTS only: a graphic entering, bars settling, a figure landing, evidence landing, a highlighter
  sweep, a section turning. Never an ordinary cut. At least 14 frames apart; lead the visual by ~3 frames so the sound
  arrives just before the picture. Low gain (about 0.12–0.20 of full, never above 0.35).
- Rate scales with the events: the graphics-heavy 61-second demo measured ~18.5 cues/min (band 8–26); a footage-led
  long film runs nearer ~2.7/min. Sound makes motion feel tactile; it never announces it.

## The mix (screen time)
- Footage 45–90% of shots (the approved long film: 85% footage, no statement cards, longest stretch without moving
  footage 20.6 s; another approved reference: 60% clips, 31% photos, 6% evidence, 4% graphics). Photos 4–35% (stills go
  where moving footage truly doesn't exist, never to hit a ratio). Designed (graphics + evidence) 2–30%.
- Full-screen text ≤10% of shots; custom graphics ≤8%; never more than 2 designed frames in a row.
- Per section (opening, early body, middle, late, ending): footage under 35% while photo + text is over 55%, or text
  alone over 25%, is a collapse: go and find more cleared footage. Footage over 50%, photos under 25%, text under 10%
  are guide rails, not quotas: a stronger photograph stays, required evidence stays.
- Shot-type budget of the earlier style reference (for orientation, not a quota): ~40% driving / POV, 20% hands-on
  close-ups, 15% card treatments, 15% screen recordings, 10% dealership / stock. Stock-heavy cuts read as an ad, not an
  investigation.

## Built and rejected: never reintroduce
- Abstract drawn diagrams standing in for a real object (a drawn cockpit with a yellow wheel icon and struck labels:
  "I can't even understand what this is trying to say"): use the real photograph.
- Any clip, still or photo inside a bordered card with a burned-in label.
- Abstract company maps, hub-and-node relationship diagrams, flow diagrams, cause-and-effect cards, custom receipt or
  timeline infographics, preset section-title cards, old annotation overlays.
- Flashes and wipes as transitions; rotating camera-move cycles; running sentence captions; text outlines or strokes;
  blur over ~20 px; a statement card on plain black.
- More than ~1.2 text events per minute; a graphic because the narration contains a noun, a number or a company name.
