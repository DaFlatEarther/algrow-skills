# 3D with real light: how to get there

For channels whose people and places are full 3D with soft shadows, lit rooms and a lens: bodies of blocks, bodies of soft shapes, toy-like worlds, small sets. Everything is code (three.js in a hidden browser), a function of time. No Blender, no generated pictures, no accounts; three.js and esbuild come once through npm.

**This is a tool, not a look.** `scripts/blox.py` and `assets/blox` hold the technique: light added up from many sub-pictures, lens and focus, film curve, bodies with joints, hands that hold, faces, hair, clothes, worn materials, places, small effects. Every size, colour, material and light is a number with a neutral default. The look comes from the reference: you measure it and put the numbers in.
The way every code-made channel is done (study, story, voice, sound, checks, own characters) is in [code-made channels](code-made-channels.md). Here is only what is special about this mode. All calls: `assets/blox/CALLS.md`.

## 1. Is it this mode?
| the reference shows | mode |
|---|---|
| flat people, flat places | `toon.py`, [drawn animation](drawn-animation.md) |
| flat people in 3D places | `toon3d.py` |
| 3D people with two flat tones and dark outlines | `cel.py`, [3D ink and paint](cel-animation.md) |
| **3D people and places with soft shadows, light that bounces, a lens, no outlines** | **this one: `blox.py`** |
| real footage, photo-real faces, fur, crowds of hundreds, water as the main actor | not this one: say so |

## 2. Measure the look, put the numbers in
Take 10 to 15 pictures of the reference in full size: a whole standing body from the front, one from the side, a face, a hand that holds, a room by day, a room by night, a place outside, the widest shot, the closest shot. Write the numbers down before you build anything.

| what | how to measure | where it goes |
|---|---|---|
| **proportions** | the standing body from the front: pixels of head height and width, trunk height and width, leg length and width, arm width and length. Decide how tall it is in metres; every pixel is then a length. Depth from the side picture | `size` of the person; `tall` for the others; children have other proportions, not a smaller scale |
| **roundness** | width of the light band on an edge, divided by the width of the arm: roughly: under .08 hard, .15 soft, .5 a pill. Head: compare its outline with a circle and a square | `round` (metres), `skull.n` (2 round .. 6 cube), `skull.rt`, `rb`; `r` of every `G.box` in the places too |
| **face** | place of eyes and mouth as shares of the head's height, their size, how much the lid covers, thickness of brows, what moves when they talk | `face.eye`, `face.mouth`, `face.lid`, `face.brow` |
| **direction of light** | shadow of an upright thing: its angle on the floor = the side, height / length of the shadow = the tangent of the sun's height. Indoors: which side of the faces is dark, where the window or lamp would be | `sun.dir`, lamp `p` and `dir` |
| **softness** | width of a shadow's edge / distance to what throws it: .01 = sun (`size` .5), .05 = 3 degrees, more = a window or a big lamp | `sun.size`, lamp `size` or `area` |
| **light against shadow** | the same material in light and in shadow, linear (value/255 to the power 2.2): about 8 : 1 hard, 3 : 1 friendly. Also the HUE of the shadow | `fill.k`, `fill.up`, `sky.power`, `gi.bounce` |
| **colours** | the lit side of cloth, skin, walls, floor; then `analyze.py look VIDEO --out DIR` for black, contrast, saturation, warmth, vignette. A colour on screen = material x light: correct the light first, then the material | `color` of materials, then `expo`, `contrast`, `sat`, `warm`, `lift` |
| **lens** | put your still beside theirs. Body as big as theirs but the background too small: longer lens (smaller fov) and further away. Background blur: compare the size of a blurred lamp | `fov`, `p`, `ap`, `focus` |
| **camera moves** | `analyze.py camera VIDEO --out DIR`: kind, speed, easing, how often it stands still, length of the shots | `CAM.*`, `times.json` |
| **how full a place is** | count things wider than 2 % of the picture in five wide shots; look at what lies on floors, hangs on walls, stands in corners | at least the same number in yours |
| **material** | go near: is there grain, cloth, scratches, dirt, or plain colour? How sharp is the reflection of a lamp? | `tex`, `bump`, `rough`, `clear`, `worn`, `wear` |

## 3. The loop
1. `blox.py new DIR`: six plain shots in grey that show how things are done (a body walks, sits, takes a cup, drinks; one room with one window; one place outside). **Read them, look at them, then delete them: they are not your style.** `new DIR --empty` = one body in two places, best for the loop below.
2. **One body** (`people/NAME.js`) standing in the light of one picture of theirs. `blox.py still DIR s01 --samples 12`. Put yours and theirs side by side in one picture, same size, same height of the head.
3. Write down the three biggest differences, in the order a viewer notices them: outline and proportions, light, colour, face, material. Correct these three, still again. Go on until the list is empty or yours is better. Look at the FULL picture, not only at the small sheet.
4. The same with **one place**, then with the place at another time of day, then with the closest and the widest shot. Expect several rounds each.
5. **Motion**: `blox.py strip DIR s02 --fps 10` beside a strip of theirs (`analyze.py frames`): how long a pose is held, how fast it changes, whether the head goes first, what the camera does meanwhile. [Comparing](comparing.md) has the tools.
6. Only then the film. The numbers that were found stay in `people/`, `sets/` and `look.json` of the film: they are the kit of this channel.

Where the reference is weak (faces that never move, frozen bodies, grey nights, bare floors), do not copy the weakness: that is where yours gets better.

## 4. What makes a picture good here
1. **One clear direction of light**, a reason for it in the room (window, lamp, sun), a dark side. Two or three lamps, not eight.
2. **The face is lit and seen**, also at night and under a cap. If it is dark, move the lamp or turn the body before you add a helper lamp (`shadow: false`, weak, warm).
3. **Hands really hold.** The hand goes to the thing (`reach`), the thing goes with the hand, it has a place before and after. Never a thing that floats beside a fist.
4. **People really sit, stand, lean.** Hips on the seat, feet on the floor. Furniture follows the body: seat = leg length - knee - half the thickness of the leg; table = seat + leg + .13. Short legs on a normal chair hang in the air.
5. **The angle changes**: no two neighbours with the same distance and height. One big thing near the lens in every third shot.
6. **Dirt and small things**: walls worn where people touch them, a skirting, a switch, a pipe, books, dust in the light. Bare floors and walls look like a test.
7. **One idea a picture.** One thing happens, one joke, readable without the sound.

## 5. From script to film
1. Script, voice, word times, `times.json` (cuts on words, no gaps; begin and end on a picture = steps of 1/30 s): see [code-made channels](code-made-channels.md).
2. List of the shots: place, light, who, what they do, camera, one line each. A place that carries more than three shots needs a second light or a second side.
3. Bodies (`people/`), places (`sets/`), things. Several people can write at the same time, one file each: a shot without a file is a grey card with its name.
4. All shots roughly. `blox.py over DIR --per 3` = the film as a contact sheet. Correct the composition here, before any detail.
5. **Numbers before pictures**: `testing/test_blox_mode.py dry DIR` builds and poses the whole film in Node, without a browser, in seconds: errors, how far a hand misses, height of the feet, place of the head in the picture. `dry DIR "S.seen[0].a.at('mouth')"` prints any point.
6. Every shot once in full size, every action as a strip. `blox.py check DIR`.
7. `blox.py render DIR`, later only what changed: `--missing` or `--only s07`. Always whole shots.
8. Sound: `mix_audio.py`, real recordings on what is seen (steps, cloth, the cup on the table); then `blox.py join DIR --sound mix.wav`.

## 6. Time and the computer
- Look with 12 samples, film with **48**. With 32, fine cloth on arms shows crossed stripes.
- Measured on one desktop card with other work beside it: .85 to 8.9 s a picture at 1080p and 48 samples, mostly 1.6 to 4.5, in a full film with two pages side by side; .7 to 1.1 s in the plain starter with one page. Calculated from that: one minute of film (1800 pictures) = 20 to 70 minutes.
- **The very first run on a computer is slow**: Windows compiles the shaders, five stills took 133 s. They are kept in `~/.cache/video-style-replicator/blox_browser` (outside the skill, about 10 MB, may be deleted at any time): the next five stills took 20 s, the overview of a short film 5 s. A new kind of material or a changed engine file costs some seconds again.
- Never more than two pages: three gave time-outs. `lib/priority.py power light` = one page and a rest after every picture (`BLOX_REST`), for a computer somebody is using.
- What costs: lamps that shine all round (six shadow pictures each), leaves and grass near the camera, more than 1.5 million triangles.

## 7. Faults to look for (* = met while this was made)
| you see | why | do |
|---|---|---|
| * two suns in a room, light from behind the camera | the front of the set is open | `unseen()` wall (sets/kit.js) |
| * a room by day is nearly black in the wide shot, fine in the close one | only a patch of sun comes in, and in a wide shot the bounce is looked for outside the house | `gi.window: { c, r }` = the hole the sun comes through, `fill.k` .3 to .4, a strong soft lamp in the window, the lamp on (sets/room.js, `day`) |
| * a hand hides an eye while somebody drinks | the hand holds the thing from above | hold it from the side: middle of the hand .03 above the foot of the cup, elbow out (starter: `UP`) |
| * a leg cuts through the shirt in a walk | legs nearly as deep as the trunk | `legD` at least .05 smaller than `torD` |
| dark face under a cap or in front of a window | the light comes from behind | turn the body 20 to 40 degrees, lamp to the side of the camera |
| feet slide | `legH` of `ACT.go` is not the leg of this body, or place and `dist` do not belong together | take `p`, `ry` and `st` all from `ACT.go` |
| arm through the table, elbow through the body | the elbow goes the short way | `elbow: [out, up, front]`, hand higher by half its thickness |
| * the thing turns when the hand turns | it hangs on the hand | let it stand in the room and move with the hand (starter: `drink`) |
| * hand beside the thing | the thing was placed by eye | place it from points: `.at('handR')`, `.at('mouth')` |
| grey milk over everything | too much `fill` or `air` | `fill.k` down, one stronger lamp |
| burnt faces near a lamp | power grows with the square of the nearness | lamp further away and stronger, bigger `size` |
| cheap plastic | sharp edges, one roughness, no wear | `r` .01 to .04 on every box, a texture with `tint: 'grey'`, `worn` |
| stiff people | everything moves at once and stops at once | `ACT.keys`, head before trunk, look before turn, small second pose |
| * crossed stripes on sleeves | 32 samples are not enough for fine cloth | film with 48 |
| * feet hang in the air on a chair | the chair was made for longer legs | seat from the leg (section 4) or let them swing |
| * a lying person's head turns the wrong way | the trunk lies, so the three angles of `headTurn` mix | set it by strips, a little of each angle |
| flicker from picture to picture | something depends on a clock or on the last picture | only `t` and `G.rnd(seed)` |
| a thing looks fine near and dirty far away | texture tile too small | `size` up, `texK` down |

## 8. Not in it
Upright formats (the picture is 1920 x 1080), animals, vehicles, real water, cloth that falls by itself, fingers (hands are soft blocks that hold), lips as geometry (the mouth is drawn on the skin). Animals and vehicles can be built as things of their own; plan the time.
