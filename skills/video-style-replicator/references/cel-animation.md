# 3D with a hard shadow and an ink line (`cel.py`)

A TECHNIQUE, not a style: people and places are real 3D, the light falls in two or three flat tones, a dark line runs round the bodies, the camera may go anywhere. What the picture looks like (colours, width of the line, how bodies are built, how full the places are, how calm the camera is) comes from the reference: [code-made channels](code-made-channels.md) is the road, this page is what one needs to know about the tool on that road.

Everything is code (three.js in a hidden browser), a function of time. No Blender, no generated pictures, no accounts; three.js and esbuild come once through npm. Calls: `assets/cel/CALLS.md`. `cel.py new DIR` makes a folder that runs, with grey examples to delete.

## 1. When this technique
| their picture shows | technique |
|---|---|
| flat people, flat places, one plane | flat drawing: `toon.py`, [drawn animation](drawn-animation.md) |
| flat drawn people in rooms with perspective and sun | drawn people in 3D places: `toon3d.py` |
| **round people with a HARD shadow shape, mostly a line, a camera that goes round them** | **this one: `cel.py`** |
| shaded bodies without a line, soft shadows, glow, rays | 3D with light added up: `blox.py`, [block animation](block-animation.md) |
| a thing cut open, a machine explained | `scene3d.py --explainer`, [3D](3d.md) |

Not sure? One still of the same scene with each of the two candidates decides it faster than any reading.

## 2. What to measure for it, and where the number goes
| look at | write into |
|---|---|
| colour of the line, its width in % of the picture height, near and far; is it broken, does it swell? | `look.json` `ink`, `line.k`; `line`, `inner` of a material |
| one lit colour and the same colour in the shadow, for skin, cloth, stone, ground: five pairs | `shade` of each material; what they have in common = `day.shade` |
| edge of the shadow: hard, brushy, soft; a third tone? | `edge`, `wobble`, `third` |
| a light band inside the line? colour, width, which side | `day.rim`, `rimW`, `rimK` (0 = none) |
| sky: one colour, a run of colours, strokes of a brush, a photograph | `sky:{...}` of a look, or your own dome |
| far things: do they lose colour? towards which? | `haze` |
| bodies: heads high, width of shoulders, size of eyes, hands, feet; neck or none | `size`, `face` of your people |
| how full: things in one wide picture, folds and seams on one coat | your set, `wear` |
| camera: share of still shots, metres a second when it moves, heights, lenses | `cam` of each shot |
| special pictures (print, two colours, white flash): how often, how long | `look.ink`, `look.print`, only if they are there |

## 3. What nearly always goes wrong, whatever the style
1. Shadows as grey or as the same colour made darker. Measure the pair.
2. Everything many-coloured and equally bright. Count the two strongest hues of their picture and their share, then of yours.
3. Eye level, middle distance, person in the middle, every time. Put their ten last cameras in a list and use the list.
4. A place with a third of the things theirs has: looks like a test, however good the light is.
5. The same person with other colours. Change size, shoulders, hair mass and clothes first, colour last.
6. A line of the same width on a far figure and a near face. The tool scales it; check both.

## 4. Order of work
1. `cel.py new DIR`, delete the examples, write `look.json` from the measurements, `measured: true`.
2. One person, one place, one still: `cel.py still DIR s01`, then `drawn.py beside STYLE THEIRS OURS`. Correct until a stranger cannot sort them.
3. Your other people and places. A thing the maker does not have is a module of your own (CALLS.md).
4. All shots roughly, one overview of the whole film (`cel.py over DIR --per 1`), polish only after that: no two neighbours with the same distance and angle.
5. Voice, word times, then `times.json` (shots follow each other without a gap, cuts on words); mouths with `say:{words, t}`.
6. Every action as a strip (`cel.py strip DIR s05 --fps 10`), every shot once in full size: hands on what they hold, feet on the floor, nothing behind a head that should be seen.
7. `cel.py check`, `cel.py render` in parts (`--only s01-s10`), sound with `mix_audio.py`, `cel.py join DIR --sound mix.wav`.

## 5. Time and machine
Measured on one desktop card while another film rendered: .25 to 1.2 s a picture at 1080p and 12 samples, 21 minutes for 74 s of film. Stills of 48 shots take about 2 minutes. ONE browser at a time; it wants 3 GB of free memory. A near person has more than 60 000 triangles, so eight near people in one shot is the limit.

## 6. Limits of the tool
- The person maker makes people: no animals, no vehicles. Those are things of your own.
- No bounced light, no soft shadow that grows with the distance, no glass that bends: a channel that lives from these is `blox.py`.
- Night gets too dark: give it a second light from the side (`sun.dir` low, `shade` bluish and not below .3).
- Things held near a face can end behind the head: look at the last picture of the shot too.
