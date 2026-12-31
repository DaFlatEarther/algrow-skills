# Drawn channels: a cartoon in code

For channels whose people and places are DRAWN: flat colour, usually ink lines, characters who act, sets, jokes in the picture. No generated pictures, no 3D program, no accounts: everything is code on one canvas, a function of time.
**The road is [code-made channels](code-made-channels.md)**: look, measure, choose the technique, one still beside theirs, then the film. Read that first. This page holds what is special about a DRAWN kit and film (list, plan, faults) and the two tools that draw: `toon` (6) and `toon3d` (9).
What the user gets: the channel's manner with **our own** people, places and jokes. What never happens: its characters, its signs, its jokes again.
**The look comes from the reference.** The tools are grey and even until you write what you measured. Hand-drawn stays hand-drawn: no gloss, no crescents of light on things, no cones of lamps, no glossy toys, unless theirs has them: on a drawing that reads as plastic. When the channel has changed its manner, the user sees one still of each and chooses.

## 1. Is it drawn?
- `channel start` measures the first pictures and says so (`reap/drawn.json`, `reap/drawn.jpg`). It only proposes. Look at the sheets: people and places drawn = yes. Title cards, logos, a drawn map between footage = no.
- Write under Materials in `DNA.md`: `- drawn: 95 %` (share of the time, counted on the sheets). **60 % or more: drawn mode.** 1 to 59 %: a mixed channel, everything as always; only its drawn parts are made with this page (`drawn.py init STYLE`, `toon/shots/<name>.js`, `drawn.py demo`), and in ASSETS.md they are `drawn`.
- The user's word wins: `run.py mode --dir DIR drawn|normal --said "..."`. `run.py status` says the mode in its third line. Tell the user in one sentence which mode it is.
- **Drawn people in 3D sets**: flat people with a dark line, no shading on them, in rooms and streets that are built in 3D (perspective floor, sun, shadows of furniture, blur behind). `channel start` says `DRAWN FIGURES`. This is the drawn mode with another kind of set: write a second line `- 3d: NN %` (share of the time in such places; `- engine: toon3d` says the same) and read [section 9](#9-drawn-people-in-3d-sets) before the list. 40 % or more switches it on; the user can say it too: `run.py mode drawn --sets 3d --said "..."`.
- **People who are 3D themselves are not this page.** Round bodies with ONE hard shadow shape, mostly a line: [3D with ink](cel-animation.md), `cel.py`. Soft shadows, light that bounces, no lines: [3D with real light](block-animation.md), `blox.py`. In both people act, sit, hold things and talk. Photoreal people: not in code, say so. Section 3, 4, 7 and 8 of this page (kit, film, faults) hold for them too.
- A collage of cut-out photos that moves, a hand that draws on a board, simple shapes with faces: ask what carries it. Mostly drawn people and places: this page. Mostly photos: the normal way.

## 2. DNA.md of a drawn channel
Ten heads, each with what you counted on the sheets: `## Materials` (`- drawn: NN %`), `## Line` (px at 1080p, on whom, where not, hatching, colours, paper, light), `## Cast` (`- hero: #rrggbb` = THEIR hero's colour (ours goes into look.json and must be another one), `- theirs: names` nobody may use, how the others are built), `## Worlds` (kinds of places, how full),
`## Pace` (`- ideas: N a minute` = new pictures and new things inside a picture, `- cuts: N a minute`), `## Jokes` (`- jokes: N a minute`, the kinds), `## Returning` (sign, place, running joke), `## Camera`, `## Scenes` (6 real ones, `### name VIDEO@m:ss-m:ss`: line, picture, joke), `## Never`.

**How to measure.** `drawn.py cuts FILM --fixed x,y,w,h --out DIR` counts the shots: the other counters take every new pose and quick zoom on flat colour for a cut (once 525 instead of 157). `--fixed` is the corner with a sign that always stays. Then 10 to 12 moments of 5 seconds in 1080p, looked at picture by picture:
which figures have an outline, how thick on near and far people, on things, on walls; hatching (length, distance, where); how many colours a scene has; how long a pull back, an action and a hold last; does the pose change on every picture or on every second one; does the line itself stay still.
Measure the line on the sharpest pictures, never on small copies: which figures have an outline and which have none is the first thing everybody gets wrong. Often the hero has none and stands out by that.

**What a finished measurement looks like**: the numbers of ONE flat cartoon of 16 minutes. They are an example of the form, no recommendation; never take them over, fill the same table with yours:

| | |
|---|---|
| shots | 10 a minute, middle 4.4 s; the cut comes a quarter of a second before the sentence |
| ideas | one a shot, and one change inside it (quick move, prop, reaction); about 14 small jokes a minute, half of them a word taken literally, a quarter on signs and in the background |
| camera | slow push of 1.5 % a second in most shots; on top one quick move of 0.8 s in every second shot, soft at both ends, that shows more of the same place and saves a cut |
| acting | an action every 1.5 to 2 s: pull back 0.10 to 0.17 s, action 0.15 to 0.4 s, a little too far, settle 0.2 s, hold 0.5 to 0.9 s with a blink. New poses on every second picture, walks and falls on every one, the camera on every one. One after the other: A acts, B looks, B acts |
| line | people near 7 px at 1080p, whole figures 5.5, people behind 3.5, things in front 8 to 10; walls and floors no ink, a darker tone of 2 to 4 px; the line does not tremble |
| transitions | 85 % plain cuts; the others are made of something from the story (a door, snow, an eye, an iris that waits 0.3 s on one thing) |

## 3. The kit: grammar, not devices
Sets and jokes change with every subject, so a kit of forty finished scenes would be forty things no film uses. What returns is the manner. **24 to 30 entries, all built**; the letter of the id is the kind:

| | kind | least | usual | what it is |
|---|---|---|---|---|
| L | look | 1 | 2 or 3 | line, colours, paper, light; the other state (night, bad years, a memory) |
| C | cast | 3 | 4 to 6 | our hero, our second character, a maker of passers-by, an animal |
| S | set | 4 | 5 or 6 | kinds of places: street in perspective, room with a counter, table from above, stage, landscape |
| P | prop | 1 | 1 or 2 | a sheet of things: held, stacked, sold, driven; big pictures of hands that do something, when the channel cuts to them |
| A | move | 4 | 5 or 6 | walk, showing, a look between two, a fall, a crowd that reacts, somebody thrown out |
| J | joke | 3 | 4 or 5 | kinds of jokes: too big, taken at its word, the sign says something else, the crowd grows, the price of it |
| T | transition | 1 | 2 or 3 | how one place becomes the next |
| K | camera | 1 | 1 or 2 | what the camera does in a set |
| N | sign | 1 | 1 or 2 | the number sign, whatever stays or comes back |

A channel without jokes, signs, props, transitions or camera moves: `- no jokes: why` in DNA.md. Look, cast, sets and moves are never waived.
**Order:** the lead writes DNA.md and the list, `pack init`, measures `style/toon/look.json` (`"hero": "#rrggbb"`: another strong colour than the channel's hero, just as alone in the picture). Then one builder draws L and the hero **first**, lays the still beside theirs (`drawn.py beside`, [code-made channels](code-made-channels.md), 6) until a stranger cannot sort them, the user sees it, and only then the others start: cast, sets and props, moves and jokes, transitions with camera and signs. Four builders are enough.
Each entry: `toon/shots/<name>.js`, filmed by `drawn.py demo STYLE IDs`, laid beside the channel's moment by `compare.py prove`. The content differs on purpose; the reviewer judges line, colour, fullness, acting and timing, and calls a copied person, sign or joke `different`. Reel, sheet, sounds, `finish`: as for every kit.

## 4. The film
The eight steps and the four commands of every film (`run.py look`, `film`, `review`, `release`); `run.py status` prints the lines. Step 3 is the cast and the places instead of footage: no search, no ASSETS.md. `look` runs `drawn.py plan` and `drawn.py check` and makes the page for a fresh reviewer out of stills; `film` draws what changed and joins it with the mix; `review` runs `drawn.py motion` and the fingerprint and makes the page again, with four pictures a second of every shot.

**Script.** The voice says it plainly, the picture makes the joke. Short sentences, concrete things that can be drawn, `you` or one hero with a wish. Facts are looked up as for every film. A sentence with only an idea in it ("the economy changed") gets a person, a thing and a number first.
**Plan**, one entry a sentence (often two shots for a long one), `build/plan.json`:
```json
{"id": "s04", "line": "one good war horse costs five years of wages", "place": "horse market", "who": ["hero", "horse", "dealer"], "action": "the dealer lets the price tag fall open to the ground, five panels", "joke": "the horse looks at the hero's teeth and shakes its head",
 "camera": "slow pan along the horse, it does not fit into the picture", "beats": ["on horse: tiptoe with a spoon as a sword", "on five: tick tick tick tick tick"], "kit": ["S01", "J02"], "sign": "", "running": "the shoes", "sound": "paper falling"}
```
- `action` is something a viewer sees from across the room. Stands, talks, looks, appears are no actions.
- `joke` in one of the kinds of the kit, or `none: why`. As many as the channel, no more.
- Something comes back: a place (3 to 5 places a minute, two of them twice), a running joke (`running`), the sign (`sign`: what it says now). The last shot pays back something from the first ten seconds.
- `drawn.py plan FILM` says what is missing. It is free to change now.

**Who does what, at the same time**
| | first | then |
|---|---|---|
| lead | script, voice, words, plan | `drawn.py start`, the number sign, joins, looks |
| cast | the new people of this film, from the kit's, all on one sheet beside each other | their special moves (sits in a barrel, wears a bucket) |
| sets | the places, empty, camera path of each | signs and lettering, life in the background |
| writers (2 or 3) | wait for one picture of cast and place, 5 minutes | one place each, all its shots: `assets/drawn_starter/WRITER.md` |
| sound | sounds on the beats of the plan, music when the user wants it | the mix: `build/mix.wav` |

Then `run.py look`, `film`, `review`, one round of repairs, `look`, `film`, `review` again, `release` ([look, film, review](../steps/5-check-and-render.md)). A shot that did not change is not asked again.

**Fingerprint of a drawn film.** Dark, light, colour strength and movement must fit. The two hero colours are left out by themselves. A colour family can be out because the subject plays elsewhere (fields, snow, sea), and `worlds` are told apart by colour alone, so a short film in many places shows more of them: look at both films side by side, and when the subject is the reason, say so in `review/DISMISSED.md` (`- fingerprint green_pct: the film plays in fields, the channel's places are shops`). Too grey, too dark or too bright is never the subject: change the look.

## 5. Voice, music, sound
As for every film: real recordings only, the question about music is asked once, credits ready to paste. A cartoon wants more small sounds than a documentary: steps, paper, wood, a soft knock for the sign, each on its picture, under the voice. Never a sound for a joke itself (no slide whistle) unless the channel does it.

## 6. The engine, in one page
`assets/toon/`: `ink.js` (line, fill, hatching), `stage.js` (space, camera, light), `actor.js` (people, animals, acting), `film.js` (shots, transitions, paper), `looks/` (`plain` = grey, where everybody starts; `ink_paper` = one filled file, to see what a look can say), `fonts/`, `examples/` (three techniques in grey: a line, a walk, a light; to read, then to delete). `scripts/toon.py`: `still`, `strip`, `render`, `check`. A film folder: `look.json`, `cast/`, `sets/`, `shots/`, `film.js`; a folder `engine/` in it wins over the common one.
- **`look.json`, where your numbers go**

  | measured | field |
  |---|---|
  | width of the outline at 1080p on a near and on a far figure | `line.px` = the width when 1 cm of a figure is `line.ref` pixels long; `line.pow` 0 = the same width everywhere, 1 = grows with the figure; `min`, `max` |
  | the line swells, trembles, overshoots at corners, is new in every drawing | `line.amp` and `wave`, `breathe`, `over`, `boil`; 0 = even. `things` = the line of things against that of people |
  | colours, by names you use in code | `ink`, `pal`, `hero`; `greys` for a scene that loses its colour |
  | colour and strength of a shadow on the ground, side the light comes from | `shadow`, `light.side` |
  | paper, grain, specks, dark corners, a tint over everything | `grain`, `sheet`, `vignette`, `wash`: 0 when theirs has none |
  | far things get paler, towards which colour, from which distance in cm | `haze` |
  | lettering | `fonts`, `fontFiles`, `bold` (free licences only) |
  | pictures a second; where all this was measured | `fps`, `measured` |
  | shade lines on people and things; an edge of light on figures without a line | `hatch`: false = none anywhere, true = where the drawing asks for it; `rim`: false or a colour |

  Everything else is given shape by shape (`shade`, `light`): whoever has none in the reference gets none here. All words for people, poses, faces, hands, stage and ink: `assets/toon/CALLS.md`.
- **Space**: cm, x right, y up, z away from the camera, floor at 0. `S.camera({x,y,z, look:[x,y,z], fov, roll})`. `S.sky`, `S.floor`, `S.box`, `S.face` (a wall in perspective), `S.card(name,[x,y,z],fn(K,t))` (a drawing that stands there), `S.wire`, `S.light`, `S.night`, `S.air`, `S.over(fn)` (screen pixels).
  A card is drawn once and kept: what depends on `t` needs `still:false`, or what changes goes into its name.
- **Ink**: on cards and people y goes down. `K.shape(points,{fill, shade, light, hatch, rim, line, seed})`, `K.stroke`, `K.ellipse`, `K.rect`, `K.marks`. `w` is a weight, the line gets thinner with distance by itself. Moving shapes need a `seed`, or the line jumps.
- **People**: `TOON.cast.add(name, {...})`, `S.actor(name, [x,z], state)`. Acting is a score: `TOON.act(name, [{t, do:'walk', to:200}, {t, do:'point', ex:'smug', look:[x,y]}])(t)` pulls back, overshoots, settles, blinks, leads with the head. Its `x` is added to the place of the actor. Never switch from one pose to another by hand: the feet jump.
- **Time**: `TOON.shot({id, dur, cut, draw(S, t, u)})`; `cut`: `'cut'` or `{type:'iris'|'wipe'|'match'|'push', dur, at}`. `TOON.word(id, 'word')` = the second of a word inside the shot. `TOON.ease`, `TOON.key`.
- **Cost**: under 60 ms a picture, `toon.py check` says it. Slower: a crowd that is redrawn for nothing, or a card without a fixed name.

The two other pages of this engine: people in places that are built in 3D, [section 9](#9-drawn-people-in-3d-sets).

## 7. Faults to hunt, most frequent first
1. **It is only pretty.** People stand and look; the sentence is said, not shown. Look at the plan again, not at the drawing.
2. **Clip art**: things centred and apart, bare walls, a line more even than theirs. Overlap things, cut something by the frame, put as many small things on the shelves as they have, let the line do what theirs does.
3. **Stiff**: everything starts and ends at the same moment, both arms alike, no pull back. Look at the strip: can you see the action in the third picture?
4. **Eyes**: irises out of the white, looking past each other, a face without blinking. 5. **Feet**: sliding, floating, no shadow. 6. **Arms**: stretched to reach a thing; move the body closer.
7. **Lettering** over its edge, mirrored on a turned card, wrong word. 8. **The hero lost** in a crowd, before a wall of his colour, or behind a prop. 9. **Copied**: a face, a hat, a sign you remember from the channel.
10. **One distance**: the same size of people in every shot, nothing near in front. 11. **No weight**: a body on a heap, a bed or a chair like a plank; the hips sink in, the back bends, something of it lies in front of the legs. 12. A flash at a cut, a still end, a colour ground of one tone, black shapes instead of people, white over the whole picture.

`run.py look` measures errors, empty and still pictures, sliding feet, long arms, pupils outside the eye, a hero too small, a word that is not said in its shot, and whatever the drawing notes itself. It does not see an odd look, an ugly face, clip art or a joke that is not understood: that is what the sheets and the reviewer are for.

## 8. What to tell the user
Before the work, in plain words: line, colours, fullness, camera, pace and humour come close; the acting is simpler than an animator's (few hand poses, no lip sync letter by letter, no fight, no dance); the people, places and jokes are new. A minute of film is 12 to 20 shots, each one drawn for it: a drawn film takes longer than one from footage, and most of the time goes into looking at motion.

## 9. Drawn people in 3D sets
The people are the ones of this page: flat, a dark line, acting by a score. The places are real 3D: three.js rooms and streets with a sun, soft shadows, a floor that mirrors a little, a blurred background. Mode line in `status`: `DRAWN PEOPLE IN 3D SETS`. Everything above holds (ten heads, nine kinds, plan, review); this section says what is different.
It is allowed for channels that are made like this and for no other one (rule R21): the line `- 3d: NN %` in DNA.md, counted on the sheets, is the permission.

**What is made by what**
| on the screen | made by |
|---|---|
| people, animals, faces, hands, small things that act | the ink of section 6 (`cast/*.js`), each one a flat picture that stands in the room and turns to the camera |
| rooms, furniture, streets, light, air | three.js modules (`sets/*.js`), one file a place: `build(G)` gives the things, its cameras, its named points and its light at every time of the day |
| big close-ups of hands, paws, things | `S.insert`: a large drawing over the blurred set of the shot |
| shadows on the floor and the walls, the mirror image | the stage, from the drawing itself |
| film, sound, checks | `drawn.py` and `run.py` as always, the camera is `toon3d.py` |

**Commands** (`python "$S"/...`, a film folder = `film.json`, `look.json`, `sets/`, `cast/`, `shots/`, `times.json`)
```
toon3d.py new DIR                     an empty folder that already works: a test room, one figure
toon3d.py still DIR 1,2.5             pictures at these seconds and a sheet, in review/
toon3d.py strip DIR 3-5 --fps 12      a stretch picture by picture: look at every action like this
toon3d.py check DIR                   errors, sliding feet, a covered face, a lost hero, empty, dead or white stretches
toon3d.py render DIR [--from --to]    25 pictures a second, 1080p, no sound
```
All calls of a set, a shot, the people, hands and materials: `assets/toon3d/CALLS.md`, one page. The first call fetches three.js and esbuild with npm (free, no account). It wants a graphics card: about 0.05 to 0.1 s a picture on one, many times that without. The kit and the film take the usual steps: `drawn.py demo`, `compare.py prove`, `drawn.py plan`, `start`, `check`, `join`, `motion`.

**Measure these too**, they go into DNA.md: under `## Materials` how much of the time is a 3D set with people, a set alone, a big drawn close-up, a plain ground. `## Light`: where the sun stands in each kind of place, how bright the room is at day and at night and how bright the faces stay, how dark and how soft the shadows are, what the floor mirrors. `## Line`: the width against the size of the head, not in pixels.

**What a finished measurement looks like**, one such channel (two films, picture by picture). An example of the form, never take it over:
| | |
|---|---|
| line | 2 % of the width of the head: 3 px on a small figure, 13 px on a face that fills the picture; a very dark violet, never black. Things of the set have no line |
| light on people | none. Their own colours, a tint that never goes under 0.85: at night the room is at 10 to 30 % brightness and the faces stay at 90. A figure lit like the room looks like a sticker with a stain |
| shadow | the outline of the figure on floor and wall, 0.5 dark outside, 0.7 inside, 6 to 12 px soft; mirror image 15 to 20 % on a shiny floor |
| rooms | 12 to 25 things in a room, low sun with the shape of the window over floor and wall, middle brightness about half |
| acting | on every picture at 25 a second, not on every second one. A blink takes 5 pictures; the mouth is one shape in 4 openings, 4 to 5 changes a second |
| camera | a third of the shots still, slow push in of 3 to 4 % a second (wide pictures, close-ups of things) or 5 to 8 % (faces) |
| cutting | about 30 shots a minute, half of them under 1.8 s: such a film needs three times the shots of a flat cartoon. A place serves 5 to 10 of them from other cameras |
| sound | effects on what is done, one every 2 to 3 s, about 20 dB under the voice; none on cuts |

**Rules**
1. **Sets first, but few and rich.** Two places with six good cameras each beat six empty rooms. Everything that stands in the room shares 30 to 60 materials; what moves is a named part.
2. Build with the units of the page: places in metres, y up, floor 0; drawings in centimetres, y down, origin between the feet. A walk is added by you, `S.walk(start, direction, st.x)`, or the feet slide.
3. A person **behind** a desk is hidden by it by itself. A person **on** a chair needs the seat height of that chair as a named point of the set.
4. A figure is a flat picture: camera heights between the knee and a little over the head, never from the ceiling with people in it. For a view from above use hands as a close-up or things that lie on the table (`lie: true`).
5. The hero's colour is missing from walls and furniture. The face stands before something calmer than itself.
6. Everything is a function of `t`. No three.js object is made inside `draw`.
7. The channel's rooms are not rebuilt: our own places, furniture and pictures on the walls, as with the people.

**What stays simpler**, tell the user: no person turns round smoothly while the camera circles (front, side and back are drawings), no cloth or hair that moves by physics, hands that hold things in a few poses, no crowd of twenty who all act. A minute is about 30 shots, and the first two sets and the first two people take longer than all of them.
