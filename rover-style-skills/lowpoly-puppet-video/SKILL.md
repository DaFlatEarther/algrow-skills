---
name: lowpoly-puppet-video
description: Makes narrated story videos in the "low-poly puppet" style - flat 2D cut-out cartoon characters (one parametric SVG rig, acting on twos at 12 drawings a second) standing in low-poly, flat-shaded Three.js 3D sets with moody practical lighting, a slow frontal stage camera, lowercase name labels with a hooked arrow - rendered with HyperFrames (`npx hyperframes`: every project is a HyperFrames project, narration included). Use it whenever someone wants an animated story, history, biography, explainer-with-characters, documentary re-enactment or "cartoon recap" video with characters in places (a king losing a battle, scientists in a lab, pirates on an island, a family on a farm), asks for "Rover style", "paper puppet", "2D puppets in 3D sets", "low-poly cartoon video", or wants more videos like an existing one made with this kit - even if they only describe the topic and the narration and never name the style.
---

# Low-poly puppet video

A film in this style is a sequence of short shots. Each shot is one JSON entry: which set, a frontal camera with a
slow constant move, who stands where, and what they do when. The engine builds the 3D set, draws every character
as a flat 2D puppet from one parametric rig, composites them into the set with the set's own light, checks every
frame for clipping, and draws the frames. A project is a HyperFrames project: `npx hyperframes render` turns it into
the mp4 with the narration, and one Node script, `scripts/lpv.mjs`, does the rest (new project, checks, stills,
character sheets).

The look comes from a small set of rules (below). They come from corrections over many review rounds; follow them
even when a shot "would look better" another way, because each one fixed something viewers noticed.

## What is in this skill

| path | what it is |
|---|---|
| `assets/engine/` | the engine source: `lib/` (the kit) and `vendor/roverArt.js` (the puppet rig). Copied into every project. |
| `assets/template/` | the project template, a working 3-shot HyperFrames project: `index.html` (the film page), `lpv-check.html`, `lpv-sheet.html`, `lpv/` (the pages' scripts), `shots.json`, `looks.js` (two characters), `sets/room.js` (a lamp-lit room). Start every film from it. |
| `scripts/lpv.mjs` | the skill's command line: `new`, `sync`, `style`, `check`, `still`, `sheet`, `engine` (run it without arguments for the list) |
| `references/` | the details: read the one you need when you get to that step (list at the end) |

## Setup and the project

Needs Node.js 18+, ffmpeg on PATH (HyperFrames encodes with the system ffmpeg) and a network connection the first
time (`npx` downloads HyperFrames and its Chromium; the pages load GSAP from a CDN). Nothing else to install; details
in `REQUIREMENTS.md`.

```
node <skill>/scripts/lpv.mjs new PROJECT --title "My film"     # copies the template and the engine, runs npm i (three.js)
```

All other commands run in the project folder (or take it as the last argument):

| in the project | what it is |
|---|---|
| `shots.json`, `looks.js`, `sets/`, `audio/` | the film: you write these |
| `index.html` | the film page (1920x1080, 24 fps): one full-frame stage clip, plus the narration as an `<audio>` clip. HyperFrames seeks it frame by frame; `lpv/film.js` builds the shot that holds the frame and draws it |
| `lpv-check.html`, `lpv-sheet.html`, `lpv/` | the check page, the character-sheet page and the pages' scripts |
| `lib/`, `vendor/` | the project's copy of the engine; after a skill update refresh it with `node <skill>/scripts/lpv.mjs engine` |
| `package.json`, `node_modules/` | three.js |
| `qa/`, `renders/` | check output (report, stills, sheets); HyperFrames' render output |

After adding or removing shots, changing the film's length, or adding the narration file, run
`node <skill>/scripts/lpv.mjs sync`: it updates the durations and the narration clip in `index.html` (`check` does
this itself). `sync` rewrites only the elements marked `data-lpv`, so other HyperFrames clips (captions, music,
overlays) can sit on other tracks of `index.html` as in any HyperFrames project. The workflow is render-based (`check`, `still`,
`npx hyperframes render`); it was tested with hyperframes 0.9.102.

## The workflow

Work in this order. Each step has a check; do not move on with a failing one.

**Long films: one agent, in order.** Splitting the writing across sub-agents (one per set, one per chapter) was
measured on a 12-minute film: it took longer (81 minutes against 61 for one agent) and used about seven times the
tokens, because the sub-agents' stills and checks queue on the same graphics card and the director still has to
reconcile their work. Write the film yourself; what does scale is generating `shots.json` from a compact script of
your own (a small Node file that expands one line per shot) instead of typing every shot by hand.

### 1. Script and audio: timings come from the audio

The narration drives everything. Get the final voice-over first (the user's file, or one they generate), then take
word timings from it (a forced aligner or a transcription with word timestamps, e.g. Whisper). Every shot's
`start` / `end` and every acting key is placed on those timings: a gesture lands on the stressed word, a cut lands
between phrases. Without audio, write a timed script (about 2.6 words a second) and render the film silent; re-time when the real
audio arrives.

Put the audio in `PROJECT/audio/`, name it in `shots.json` (`"audio": "audio/voice.mp3"`) and run `lpv.mjs sync`.

### 2. Shot list: one picture per beat, 2-3 s each

First list the places the narration names and where each beat happens: that list is the film's set list (rule 18:
many different places, none over about a quarter of the film).

Split the narration into beats: one idea, one picture. Most shots last 2-3 s; an establishing two-shot may hold 4 s,
a reaction 1.5 s. For each beat decide the framing:

- **two-shot / group shot**: the main characters at 35-50 % of the frame height (lens 35, width 4.5-7 m).
- **close-up**: head and shoulders (lens 50, width 2-2.8 m), background softened with `"blur": 1.4`-`2.5`.
- **insert**: an object that carries information (a letter, a map, a calendar, a sign), lens 50.

Never a wide establishing shot with tiny figures: the place is shown behind the characters, not instead of them.
Write a `"beat"` line on every shot; it is what you review against later. See `references/shots-and-acting.md`.

### 3. The cast: from a description to a look

Every character is one look built from the same rig: skin, hair style and colour, outfit, colours, optional hat,
beard, moustache, glasses, cape, apron. Write them in `PROJECT/looks.js` as plain specs:

```js
export const LOOKS = {
  hana: { skin: '#e9c4a4', hair: '#8e8a8c', hairStyle: 'bun', outfit: 'tunic', top: '#2f3f6a', belt: '#5a4a3a', buckle: false,
          apron: '#c8b89a', pants: '#2f3f6a', boots: '#3a2a24' },
};
```

Then look at the sheet before using a character in a shot:
`node <skill>/scripts/lpv.mjs sheet hana` -> `PROJECT/qa/sheet_hana.png`.
Turning "a weary old king in a dented crown" into colours, hat kinds and outfit options, and the colour rules that
keep faces readable, are in `references/characters.md`. New held items (a tea bowl, a test tube) go in `ITEMS`
of the same file.

### 4. Sets: a 3D place built from faceted props

A set is one JS module in `PROJECT/sets/NAME.js` (copy `sets/room.js`). It builds the ground, the walls or the far
layers, the props, the lights and 2-3 living things, and returns the figures' light. Everything is low-poly and
flat-shaded: lathes, boxes, cylinders and jittered icospheres with a few flat tones per material, no textures except
signs and labels on props.

For a topic far from the Western example (a Japanese workshop, a medieval hall, a lab, a ship's deck), build its
props new in the same language rather than reusing cowboy furniture. Each prop:

- is an `MB` mesh builder with a list of materials, placed with `World.add` / `put()`;
- says what it stands on (`restsOn: ['table']`) so the clipping check knows the contact is meant;
- gets collision boxes automatically from its primitives (so it may not intersect anything it does not rest on);
- is checked by `floatCheck` (more than 4 cm above the ground without `restsOn` = a warning).

Lighting recipes (day exterior, night with fire or lantern as key, lamp-lit interior), backdrops, ground and
facades are in `references/sets-and-props.md`. The prop API is in `references/kit-api.md`.

### 5. Staging and acting

Place the cast on the ground plan (metres; x right, y away from the camera) and act on the narration:

- `o.act`: timed keys for arms, expression, gaze; the kit adds anticipation, an arc and a settle to every arm move.
- `body`: lean, step, hop on the same drawing grid.
- `o.noBlink: true` plus exactly one `o.blinkAt` per character, never in the last 0.3 s.
- `talk: [[t0, t1]]`: the mouth moves while that character speaks.
- one hand-held item per hand (`holds`), continuity of positions and items across cuts.
- a figure turned toward the right shows its left side: `L` is the near arm, `R` the far arm (drawn behind the
  head). An item in the far hand needs a pose that reaches out (`show`, `offer`), or it hides behind the head.

Every field, the arm pose list and timing rules are in `references/shots-and-acting.md` and `references/kit-api.md`.

### 6. Stills first, then review like an animator

Never render a sequence blind. For every shot:

```
node <skill>/scripts/lpv.mjs style                  # instant, no browser: camera, scale, blinks, labels, turns
node <skill>/scripts/lpv.mjs check                  # the style rules, then every shot built in HyperFrames (--only a,b for some)
node <skill>/scripts/lpv.mjs still NAME@1.5         # 1920x1080 -> qa/stills/at-<film seconds>s.png (NAME@0,1.2,2.4 for several)
```

`check` renders `lpv-check.html` (one frame per shot at 960x540, a few seconds per shot) and reports static clipping,
floating props, the measured framing and a clipping sweep over every frame of the shot (`--no-sweep` skips it). It
prints the shots with warnings and writes `qa/report.txt`, which also has the `LAYOUT` lines of every shot (figure
height in % of the frame, x position, `HID` / `CUT` / `STACK` flags at the start, middle and end), and one still per
shot, `qa/NNN_scene.png` (the shot at 60 % of its length): together they are the review strip of the film. It exits
non-zero while any shot has a warning; a style `FAIL` stops it before the browser checks.

Look at each still (Read the image) and go through `references/review-checklist.md`: is the beat readable in the
first half second, are faces lit and unblocked, is anything clipping or floating, are eyes white, is there a card
edge in frame, does the light have a source. Fix, re-render that still, look again. `still` times are shot-local;
plain `npx hyperframes snapshot --at <film seconds>` works too.

### 7. The sweep and the render

```
node <skill>/scripts/lpv.mjs check                            # must end with "CHECK: all N shots clean"
npx hyperframes render -o film.mp4 --workers 1                # 1920x1080, 24 fps, narration included
```

Any `SWEEP` line of the check is a real clip on some frame - fix it and check that shot again (`--only NAME`). Look
at the `qa/NNN_scene.png` stills in order for continuity across cuts before rendering. The render is one step: the
narration is a clip of `index.html`, so there is nothing to join afterwards. `--start S --end E` renders a part
of the film.

**Two ways to render, same film.**

| | command | time per minute of film (laptop RTX 4060) |
|---|---|---|
| fast | `npx hyperframes render -o film.mp4 --workers 3 --variables '{"fast":true}'` | about 1 min 30 s (films of a few minutes) |
| full | `npx hyperframes render -o film.mp4 --workers 1` | about 3 min |

*Fast* draws without 2x supersampling. Side by side at 100 % the two are very hard to tell apart (slightly softer
rims on the figures); use it to review the film and whenever time matters. *Full* is the master.

Workers: every worker draws the 3D set on the same graphics card. In fast mode the card has room, and 3 workers
render almost twice as fast as 1 (4 gain little more). In full mode it does not: 2 workers took as long as 1, 4 took
twice as long, and 8 ran out of memory on a 12-minute film, so full is always `--workers 1`. Never run two renders or
checks at once.

Films over about 5 minutes: memory use grows through the render, and fast mode loses its lead (a 12-minute film
held 7 frames/s with 3 workers, about 3 min 20 s per minute of film, and each render process reached 3 GB halfway).
Render those with `--workers 1`, and count 3 to 4 min 30 s per minute of film.

### 8. Delivery

Deliver the mp4 (1920x1080, 24 fps; without `-o` HyperFrames writes it to `PROJECT/renders/`), the review stills,
and a short note: the shot list with beats, any known weak points
(a pose that reads stiff, a prop that is generic), and what would change for a second pass.

## The style rules, with their reasons

These are not suggestions. `references/review-checklist.md` has the full list as a review sheet.

1. **The camera is frontal, like a stage.** Level (tilt within a few degrees), facing straight into the set. It never
   orbits or tilts to follow action. The characters are flat drawings; any angle but frontal shows they are cards.
   A foreground figure may be seen from behind (`back: true`) - the figure turns, never the camera.
2. **Nothing clips, on any frame.** Not props into props, not characters into furniture, not hands into walls.
   One clipped frame breaks the illusion that the drawings stand in the room. `check` tests every frame; a
   clean sweep is required.
3. **Characters and animals are always 2D puppets; sets and props are 3D.** A 3D animal next to 2D people was tried
   and rejected: the two languages do not mix.
4. **No wide shots.** Main characters at 35-50 % of frame height in group shots, close-ups head and shoulders.
   The audience follows faces; a tiny figure in a big set reads as an empty set.
5. **Moody contrast lighting with a real source.** At night and indoors the fire, lantern or lamp is the actual key
   light, with shadows and falloff. A flat, even re-grade was tried and rejected as lifeless.
6. **On-screen text is only a lowercase name label** with a hooked arrow, once, when a character is introduced.
   Never floating dates, places or captions: those go on props (a calendar, a sign, a letter) so they belong to
   the world. Text in a set takes the lettering of its support (`style`: road sign, shop front, stencil, graffiti...), and shop names and landmarks are raised 3D letters (`text3D`); never the same plain face everywhere (sets-and-props.md, "Choose the lettering").
7. **Nothing is static.** A slow constant camera move (truck about 12-25 px/s, or push 1.25 %/s), 2-3 living things
   in the set (flame, smoke, dust motes, birds, cloth), acting on the beats with anticipation and settle. But head
   movements are rare: a bobbing head reads as nervous.
8. **One controlled blink per character per shot, never in the last 0.3 s.** Automatic blinks doubled up and fell
   on cuts, which reads as a glitch.
9. **Eye whites and teeth stay near white under coloured light.** The compositor protects them; do not tint faces
   so hard that they go salmon.
10. **No ear popping.** A head turn that crosses the front-on angle swaps the ears; do not turn a character back and
    forth across front within a shot.
11. **No gap between torso and legs** when walking or running (use the gaits the kit provides at their own speeds).
12. **Back views show hair over the whole back of the skull** (the kit's back view does this; never a flat skin nape).
13. **No backdrop card edge inside the frame.** Far layers are flat cards; their ends must be outside the frame or
    hidden. The engine reports `BACKDROP EDGE`.
14. **No large animal right behind a face in a close-up.** The 2D animal drawing does not hold up big and it steals
    the face.
15. **Continuity across cuts.** Same positions, same held items, same light from shot to shot of one scene.
16. **Night shots are readable in the first half second.** Faces lit by the practical, a pale band on the horizon,
    lifted blue-violet blacks; never murk.
17. **One heavy job at a time.** One render or check at a time; `--workers 1` for the full render, `--workers 3` only
    with the fast render (more workers on the full render are slower and can exhaust the memory).
18. **Variety of places, without overdoing it.** A film that keeps returning to one street corner feels cheap, however
    good the corner. Before building, list the places the script names and plan a set (or a clearly different zone of
    a set) for each: a place the narration names gets its own picture, not a stand-in. Keep any one place under about
    a quarter of the running time, give big sets 3-5 acting zones that look different (the house front, the driveway,
    the far side of the street), and change angle or place when a scene runs past four or five shots. `lpv.mjs style`
    prints the share of the film per place and warns above 25 %. The limit the other way: do not invent a location
    the story does not go to, and keep one scene in one place (continuity, rule 15).
19. **Objects come from this film's script.** Held items are drawn for the film (empty hands by default), pictures
    on walls show the film's characters, text is fitted to its support, and every prop has a reason and something
    visible to stand on (characters.md "Held items"; sets-and-props.md "Text", "Pictures", "Every prop has a reason").

## Coordinates and units, in one place

- Ground plan in metres, Blender axes: x right, y away from the camera, z up. `T3(x, y, z)` converts to three.js.
- A character's `h` is its height in metres (adult 1.6, child 1.1-1.3). Puppet units: u = h / 5.6; the head centre
  is at 0.79 h.
- Times are seconds in the film for `start` / `end`, and seconds from the start of the shot for everything inside it.
- Acting is on twos: 12 drawings a second at 24 fps. A key lands on the first drawing at or after its time.

## References

- `references/kit-api.md` - the shot entry, the cast entry, the set module contract, the prop language (`MB`, `World`),
  lights, living-things helpers, the pages and every command. Has a table of contents.
- `references/characters.md` - look options, hats, outfits, colour rules, held items and torso props, the sheet.
- `references/sets-and-props.md` - building a new set: lighting recipes, backdrops, ground, facades, interiors,
  new props for any culture or period.
- `references/shots-and-acting.md` - framing numbers, camera moves, acting keys, arm poses, expressions, timing,
  walking, sitting, back views, labels.
- `references/review-checklist.md` - the full rule sheet to review stills and the final film against.
- `references/troubleshooting.md` - error messages and what to do about them.
