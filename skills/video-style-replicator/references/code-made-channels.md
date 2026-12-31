# Channels made in code: from a link to a picture that belongs to the channel

For every channel whose pictures are MADE, not filmed: cartoons, inked 3D, block people, toys, paper, machines cut open, pixels, things nobody here has seen before. There is no list of styles in this skill and none is needed. There are **tools** (line, light, bodies, joints, cameras, words, sound, film) and this **method**. The look always comes from the reference, by measuring, and lies in the job's own folder.

Everything is code, a function of time. No generated pictures, no Blender, no accounts. What is taken over is the manner. The channel's people, signs, jokes, frames and sounds never are: ours are new.

`S="<skill_dir>/scripts"`, `STYLE` = the kit's folder `style/`. Each step has: do, good when, command, usual mistake.

**The first hour**, one agent alone:

| minute | you have |
|---|---|
| 0 to 10 | the newest videos on disk, their pictures sorted by kind (1) |
| 10 to 20 | numbers for line, colour, shadow, light, body, camera (2), five sentences on what makes it good (3) |
| 20 to 25 | a technique, and the reason in one sentence (4) |
| 25 to 45 | look file, one person, one place, the first still beside one of theirs (5, 6) |
| 45 to 60 | three or four corrections, one thing each time (6) |

Then four stills, the user's eye, motion, and only then a film. After an hour without a still beside theirs, stop building and lay down what there is, however bad.

## 1. Look: the newest videos, sorted by kind
**Do.** Take the channel's 3 newest videos (after `channel start` they lie in `reap/full/`, sharp clips in `reap/hd/`) and one from a year ago. A manner changes: build the newest one. Go through their time sheets from start to end and sort the pictures by KIND, with a share of the time for each: person near, people in a place, wide place alone, hand or thing in close-up, a second look (memory, night, print, chart), words alone. Write down two or three good moments (video and second) for each kind.
**Good when** you can say "a minute of this channel is 40 % this, 30 % that", and each kind has its moments. Four to seven kinds are normal.
```
python "$S"/analyze.py channel start "CHANNEL_URL" --out reap      # downloads, first sheets; says if it looks made in code and which technique to try
python "$S"/drawn.py measure --reap reap                           # the same again by hand -> reap/drawn.json, reap/drawn.jpg
python "$S"/drawn.py study "VIDEO.mp4" --out reap/study            # six pictures over the whole video, at full size
```
**Usual mistake.** Looking at one nice frame, or at thumbnails: these are often made by another hand than the film. And mixing two eras. When the channel changed its manner, make one still in each (6) and let the user choose. Do not choose the newer one silently: on a drawn channel the older, hand-drawn manner may be the one people love.

## 2. Measure
**Do.** Choose 8 to 12 calm, sharp moments, at least one of each kind, in 1080p. Run `study`, then look at every crop yourself: the numbers help the eye, they do not replace it. Fill this list; each line ends up in the look file, a body or a camera.

| | measure | ask |
|---|---|---|
| **line** | width in points of a picture 1080 high, near figure and far figure; colour; share of the picture | who has one, who has none (often the hero, or everything that is not a person)? Does it swell, tremble, break, overshoot at corners? Is it the same line on faces and walls? |
| **colour** | the five colours that hold most of a picture, in %, for four kinds of place | how many families are in ONE picture? What is the one strong colour, and who wears it? Is there a texture (paper, grain, brush)? |
| **shadow** | pairs: the same skin, cloth, wall in light and in shadow; the ratio for red, green, blue | one hard edge, several steps, or a gradient? Which colour does the shadow turn to? Hatching? On people at all? |
| **light** | middle, darkest, brightest; corners; grain | from where, how high? Does it have a body (beam, glow, haze)? What does night look like, and how bright do faces stay in it? |
| **body** | height in heads; width of the shoulders in heads; eye, hand and foot against the head | what are arms: tubes, two bones, blocks? How do hands hold? What moves in a face when it talks? |
| **camera** | where the horizon lies, how large people are, what is cut off by the frame, blur | how many of ten shots have nothing near the lens? How many are not at eye level? |
| **fullness** | things you can count in three wide pictures; folds, seams, buttons on one coat | what lies in the corners? What is behind the window? |
| **motion** | new pictures a second; seconds a pose is held; seconds an action takes; length of a shot; still, push or flight | does it move on every picture or on every second one? Pull back before an action? What lives in the background? |

```
python "$S"/drawn.py study "V1.mp4@1:12,2:40,3:05" "V2.mp4@0:31" --out reap/study    # -> study.jpg (picture, crops at full size, colours), STUDY.json
python "$S"/drawn.py study "V1.mp4" --motion 1:10-1:40                                # new pictures a second, cuts, camera
python "$S"/drawn.py cuts "V1.mp4" --out reap/cuts                                    # shots a minute (a counter for footage takes every new pose for a cut)
python "$S"/analyze.py character "V1.mp4" --at 72 --out reap/character                # flat figures: head to body, eyes, outline against the head, flat or shaded. For 3D bodies: a ruler on the picture
```
**Good when** somebody who never saw the channel could draw one flat rectangle, one line and one shadow in the right colours from your notes.
**Usual mistake.** Measuring on small copies (a line of 3 points becomes 1 and "there is none"), and measuring colours in the shadow without their partner in the light.
`study` cannot see: a line that is only a lighter colour, a shadow on a textured ground, who has a line and who has not. You do.

## 3. What makes it good, and funny
**Do.** Watch two videos with sound, once without stopping. Then write five sentences into `DNA.md`: what a viewer would miss if it were gone. Look for: the kind of idea (a word taken at its word, too big, the wrong person for the job, the same place again but worse); who is calm while everything happens; what the picture says that the voice does not; what returns; how long the pause after a joke is; how the first ten seconds hold you; how it closes. Take six real scenes apart: the line, the picture for it, the turn.
**Good when** you can invent a scene on another subject and say which of the five sentences it uses.
**Usual mistake.** "Funny, colourful, dynamic." That is no finding. "The sentence says the army is big; the picture shows one soldier who counts the others and gives up" is one.

## 4. Choose the technique
**Do.** Three pictures decide: a face close up, a person who turns, a wide place with a floor. Take the first line that is true.

| you see | technique | page |
|---|---|---|
| people and places flat, planes behind each other, turning = another drawing | `toon`: flat drawing on a canvas | [drawn animation](drawn-animation.md), 6; words: `assets/toon/CALLS.md` |
| people flat, the place has a floor in perspective, a sun, soft shadows, blur | `toon3d`: drawn people in 3D places | [drawn animation](drawn-animation.md), 9 |
| people round, ONE hard edge of shadow, mostly a line, the camera goes round them | `cel`: 3D with hard shadow and ink line | [3D with ink](cel-animation.md) |
| bodies without a line, soft shadows, light from one thing colours the next, shine, haze | `blox`: 3D with light added up | [3D with real light](block-animation.md) |
| machines and objects cut open, no actors | `explainer` | [3D](3d.md), first section |
| none of these: paper on a table, chalk, sand, pixels, thread, cells | `own`: a small tool written for it | below |
| two of these in one film | the one that carries the people; the other for its own shots, filmed alone and joined | both |

```
python "$S"/run.py mode --dir DIR                                   # without a word: the table of the tools
python "$S"/run.py mode --dir DIR drawn --engine NAME --said "..."  # the user's word; or in DNA.md under ## Materials: `- drawn: 95 %` and `- engine: NAME`
python "$S"/drawn.py init STYLE                                     # style/toon with a grey look file and empty folders for people, places, shots
```
`channel start` proposes one with its reason. It is right for most drawn channels and says when it is not sure. It cannot recognise 3D with real light: that looks like footage to it, so your eye decides. Two candidates left? One still of the same scene with each, 10 minutes, then you know. Still unsure: show the user the three pictures and ask.

**A tool of your own** is smaller than it sounds. Browser, encoder, sheets and checks are shared; you write how a ground, a line and a body are made. `drawn.py init` puts two files into `style/toon/`: `make.py` (the words `still DIR 1,2.5`, `strip DIR 3-5`, `render DIR [--dur S]`, `check DIR`, nothing to change) and `picture.js` (`window.picture = (ctx, t, E) => {...}` on a canvas of 1920 x 1080). Rather in Python? `picture.py` with `def picture(t, E)` that returns 1080 x 1920 x 3 numbers, then no browser is used. Order of work: (1) the ground alone, beside theirs; (2) one line or one edge, enlarged, beside theirs; (3) one body that stands; (4) the same body walking; (5) one place. Three hints for the common cases:
- **cut paper, felt, clay on a table**: each piece = outline + its own texture + a soft shadow moved by its height + a lighter upper edge. The depth is in the shadow, not in perspective.
- **chalk, pencil, brush**: a stroke = hundreds of small dabs along a path, density from a noise that belongs to the ground, so it does not swim. A new drawing every 2nd or 3rd picture with another seed when theirs trembles.
- **pixels, cells, particles**: compute small (320 x 180), enlarge without smoothing; the state at t is computed from the start or stored per second, never kept from the last picture shown.

**Usual mistake.** Taking the technique one has just used. And building a big tool before one still is right.

## 5. Write the look, then our own people and places
**Do.** Put the numbers of step 2 into `style/toon/look.json` and set `"measured": "VIDEO@m:ss, ..."` (the moments they come from; while it says `false`, the checks stop the film: nobody's film is grey). `"hero": "#rrggbb"` = the strong colour of OUR hero, another one than theirs. What a look file cannot hold goes into code: how a body is built, how a wall is painted.
Then for THIS script, not for every script: one hero, one or two others, two places. For each person five lines before any code: what they want, how many heads high, the one shape that tells them apart as a black outline, the one thing they wear or carry, how they stand when nothing happens. For each place: what is near the lens, what is in the middle, what is behind, where the light comes from, what moves by itself.
**Good when** three of your people, filled with black, can still be told apart, and none of them could be named after somebody in the channel.
**Command.** The calls of the tool: the page named in 4. The examples in a new folder show a technique ("a body that walks", "a place with light", "a line that varies"). They are grey on purpose; read them, then delete them. Every tool has one page of words (`assets/<tool>/CALLS.md`): read it whole, once, it is quicker than guessing.
**Usual mistake.** Changing the colours of an example. It stays the example. Start from an empty file and the numbers.

Where the numbers go: for `toon` and `toon3d` the table in [drawn animation](drawn-animation.md), 6; for `cel` [3D with ink](cel-animation.md), 2; for `blox` [3D with real light](block-animation.md), 2; for `own` wherever your `picture.js` reads them (`E.look`).

## 6. One still beside theirs, then four
**Do.** Choose ONE of their pictures: a whole person who does something in a place, by day. Make the same KIND of picture with your people: same size of the person, same height of the camera, same amount of things. Lay them side by side. Name the ONE largest difference, in this order: brightness and colours, line, shadow, proportions, fullness, camera, small things. Change it. Again. After five or six rounds the largest difference is small. Then the three other kinds: a face close up, a wide place, the other light (night, memory).
```
python "$S"/TOOL still DIR 1,2.5                                                      # toon.py, toon3d.py; cel.py and blox.py take shots: s01
python "$S"/drawn.py beside STYLE --theirs "V1.mp4@1:12" --ours review/a.png          # match/beside.jpg, numbers of both, match/MATCH.md to fill in
python "$S"/drawn.py beside STYLE --theirs "V1.mp4@1:12,2:40;V2.mp4@0:31,3:05" --ours a.png,b.png,c.png,d.png      # four pairs, and match/stranger.jpg
```
**The stranger.** Give `match/stranger.jpg` (eight pictures, mixed) to somebody who has seen neither the build nor your opinion, a fresh agent will do, and ask: "These come from two films. Which belong together, and how do you know?" Its reasons are your next corrections.
**Good when** the stranger sorts them wrong, or only by who and what is in them (another subject always gives itself away). Every other reason they name is a repair.
**Then show the user** the four pairs, before any film is rendered. One sentence on what is weaker than theirs. Their word goes behind `Shown:` in MATCH.md.
**Usual mistakes.** Comparing from memory. Changing five things at once. Judging small copies: open one pair at full size. Repairing details while the whole picture is too dark. Comparing a poor picture of theirs with your best.

## 7. Motion
**Do.** Three actions first: a walk with a stop, somebody takes, holds and puts down a thing, a face that changes when it hears something. Look at them as strips, every picture, beside a strip of theirs with the same action. Count: pull back, action, overshoot, hold.
```
python "$S"/TOOL strip DIR 3-5 --fps 12          # cel.py, blox.py: strip DIR s05 --fps 10
python "$S"/analyze.py frames "V1.mp4" --at 72 --span 2 --fps 12 --out reap/frames      # the same stretch of theirs: 2 seconds round 1:12
```
**Good when** the action can be read in the third picture, feet that stand do not slide, the hand closes round the thing and the thing goes with the hand, who sits really sits (hips on the seat, knees at its edge), the head goes first, one eyelid moves in every quiet stretch.
**Usual mistake.** Everything starts and stops at the same moment; two people breathe in step; a hold in which nothing at all moves.

## 8. The film: voice first
1. **Script** with the findings of step 3: what is said plainly, what only the picture says. Facts are looked up. Each sentence gets a person, a thing or a number.
2. **Voice**, then the time of every word. Nothing is timed by guess. The voice is above everything else in the mix, always.
3. **Plan**, one entry a sentence: place, who, action, joke, camera, `size` (far, whole, half, face, thing), what comes back. `drawn.py plan .` stops it when most shots have the same distance, when people only stand and talk, when nothing returns.
4. `drawn.py start .` makes `project/` from the kit, with the seconds of every shot and word.
5. **All shots roughly**, one overview of the whole film, changed as a whole: distance, light and place from shot to shot. Only then details.
6. **Each shot** once at full size and once as a strip. `run.py look --dir .`: clean, and its page answered by a fresh reviewer.
7. **`run.py film`** draws what changed. On a computer somebody is using: `lib/priority.py power light`, one browser, nothing else at the same time.
8. **Sound**: real recordings on what is seen, music only with a free licence and when the user wants it, everything under the voice. `mix_audio.py mix --out build/mix.wav`, before `run.py film`.
9. **Listen** once with closed eyes, **look** once without sound, then `run.py review` and its page for the fresh reviewer. One round of repairs. `run.py release`, and deliver with the licences ([deliver](../steps/6-deliver.md)).

**Good when** a viewer of the channel stays, and somebody without sound still understands two jokes out of three.
**Usual mistake.** Shots first, voice afterwards. Then every action lands beside its word.

## 9. Say before you build what is out of reach
Tell the user in the message with the technique, not at the end: "comes close: ... simpler: ... not possible: ...".
- **Not possible in code here**: photoreal people, animals, nature; full acting drawn picture by picture by an animator; brush or paint that is really new in every picture; cloth, hair and water that obey physics in close-up; crowds of near people who all act.
- **Simpler than an animator's**: hand poses, lips (mouth shapes, not letters), fights, dances, a drawn person who turns slowly.
- **Costs time**: every new kind of body (animal, machine that walks), places seen from many sides, 3D with real light (25 to 70 minutes of computer time for one minute of film).
Something out of reach carries half of the channel? Say so, and propose what you would do instead, with a still of it.

## 10. Rules that came from viewers
1. **Hand-drawn stays hand-drawn.** On a drawn channel no gloss, no plastic shine, no glow round everything, no lamp cones, even if a machine finds them "richer". A shine is only allowed where theirs has one.
2. **The first still is shown before a render**, always.
3. **Bodies obey**: people sit on seats, stand on floors, hold with fingers round the thing, look at what they talk about.
4. **Never one distance for a whole film.** Far, whole, half, face, thing; never three alike in a row.
5. **The voice above all**: no sound and no music covers a word.
6. **One idea a picture**, readable in half a second; what matters is the brightest, or the only one of its colour.
7. **Nothing dead**: no empty wall over half the picture, no second and a half without any movement, no flash at a cut.
8. **Where the channel is weak, be better.** Its frozen faces and empty corners are not part of the manner.
9. **Who speaks on screen moves the mouth on the words.** A still does not show when it stays shut: draw a strip of one long word for every speaking shot, before the render.

## 11. Keep it: the next video starts here
The kit keeps what was found: `look.json` with its measured moments, `match/` (the four pairs and the verdicts), people and places in `toon/`, shared shot code as `toon/shots/A_*.js`, an own tool, `DNA.md` with the five sentences. A technique that was new goes on as a tool; the look stays in this kit and never becomes a preset for another channel. Later videos: new people and places, `drawn.py start`, and one check that the four pairs still hold. When the user corrects something, change the look file or the body, not only the shot, and write the reason in one line into DNA.md under `## Never`.

## 12. Stuck?
| the still looks | nearly always |
|---|---|
| "cheap", nobody knows why | too few things, all of the same size, nothing near the lens, an even line |
| like plastic | gradients or shine on what theirs keeps flat; every edge equally sharp |
| like a game | light from everywhere, colours too strong, eye level |
| too clean | no texture on the ground, straight lines, corners without anything |
| right as a picture, wrong as this channel | proportions of the body: head, eyes, hands. Measure them again |
| dark and muddy | shadow made darker instead of turned to its colour; too many mid tones |
| right in the still, dead in the film | nothing in the background lives, all holds are equally long, the camera always pushes |

## What this method cannot do yet
Honest limits, so that you plan for them:
- Proportions are measured on flat figures with an outline and open eyes only (`analyze.py character`); 3D bodies, the fullness of a place and the kind of joke are counted by eye.
- 3D with real light is not recognised by the numbers, a line that is lighter than its ground is not found.
- An `own` tool gives you a ground, a line and one walking figure to start from. A body with acting, faces and hands must be written, or taken from `toon` (`assets/toon/actor.js` draws on any canvas).
- The first still within an hour is realistic for the first four techniques. For an `own` tool expect the ground, the line and one body in that hour, not a full picture.
