# Step 4: build the shots

**Goal.** Every shot of the plan exists as its own composition, made by calling the pack's devices with the film's
content, and the whole film is booked into one project without a blocker.

**You need** `build/timeline.json`, the files in `project/assets/` (with `gsap.min.js` and the pack's own assets), and
the pack. Run the commands from the film's job folder. `S="<skill_dir>/scripts"`, `STYLE=../<slug>-pack/style`.

**You leave behind** `project/index.html`, `project/timeline.json`, `project/shots.json`,
`project/build_report.json`, and `audio/cues.json`. `run.py` checks: `build`.

**A channel made in code**: `python "$S"/drawn.py start .` makes `project/` from the kit, with the look that was measured on the reference (no gloss on a drawing that has none); first the cast and the empty places are looked at (`review/CAST.md`), then the writers draw, one file of shots each ([drawn animation](../references/drawn-animation.md), 4 and 6). The rest of this page is not for it.

## Actions

**1. Start the render host now** if you use a rented one (`pod_pipeline.py up`, see
[render hosts](../references/render-hosts.md)). It takes a few minutes and is needed at the end of this step.

**2. Turn the timeline into frames.** For each shot, `start_f = round(start * 30)`, and its end is the next shot's
start. Shots touch exactly: no gap, no overlap. With several builders, fix this list first and give each builder one
chapter, one file (`shots/c1.py`, `shots/c2.py`...). Nobody writes in another's file.

**Film while you write.** As soon as the first scene is there, start this in the background, with the look, fade and black of the end and the `--theme` that `book` gets (every filmed piece hangs on that file):

```bash
python "$S"/fast_render.py project --out project/renders --watch --total SECONDS --theme $STYLE/pack/theme.css --look $STYLE/look.json --fade 3.5 --black 1.0      # --stop ends it
```

It films every scene that is there and has its record (`mat/*.md` or `ASSETS.md`), takes a scene again when it changed and has been quiet for a minute, and shares the machine with the stills of the writers: at least half of the browsers stay with the film. A missing file stops only its own scene.

Copy `film.py`, `drafts.py` **and** `go.py` from `<skill_dir>/assets/film_starter/` to `shots/`. They give every scene file the kit, the frames and word times of the plan, plain footage in one line, and:

```bash
python shots/film.py tables 12            # per writer: build/tables/wN.md (words, material, calls of the devices) and shots/wN.py with a draft of every scene
python shots/film.py tables 6 a e         # only the parts a to e, while the end is still being planned; then: tables 6 f j 7
python shots/film.py go w3 [--ok IDS] [--hold IDS] [--fixed IDS]     # makes what changed, its records and stills (look/w3.jpg), names what is late, missing, used twice, empty, gone too soon or a sound without its event
python shots/film.py review               # blocks of 4 to 6 scenes: ready, with a reviewer, open findings; `review next`: a reviewer takes one; `review 0 200`: the filmed stretch, for motion
python shots/film.py stop                 # ends the helper of `go`; it ends by itself 15 minutes after the last call
```

A draft is the call of the planned device with the words, seconds and files that fit best. It is a start: a scene that somebody changed counts as accepted and is filmed (`--hold ID`: not yet); an untouched draft is filmed only after `--ok ID`.
`go` asks one small helper of the film, which keeps the kit loaded; a newer call of the same writer replaces the older one, nothing is left behind. `python shots/film.py draft w3` writes the untouched
ones again when more material has come; a changed scene is never touched. The drafts are as good as the plan and the lists: name in the plan the exact words on screen (`"text": "NEW CEO / JUNE 2016"`), and "2 clips: ...; ... on 'word'".
With several writers, give each one the page `assets/film_starter/WRITER.md` with its blanks filled: about 10 scenes each; 2 or 3 standing reviewers with `REVIEWER.md` take the accepted scenes, 4 to 6 at a time, while the writers are still there. Alone, work through the same page yourself.

**3. Write the shots.** One file per chapter; each call writes `project/compositions/<id>.html` and
`project/build/shots/<id>.json`:

The call of a device is in the writer's table; the same without `film.py`, scenes with one world for many seconds (`scenekit.py`) and motion blur: [shots by hand](../references/shots-by-hand.md).

- `draw(t)` is called for every frame with `t` in seconds since the shot started. Everything on screen is computed from
  `t`: no timers, no randomness, no CSS animation. Helpers (`out`, `ein`, `mid`, `move`, `hl`, `reveal`, `vblur`) are
  listed at the top of `"$S"/shotbook.py`.
- `ref`, `at` and `box` name the one reference moment the shot is compared with. Plain footage has one too: a footage
  shot of the reference with the same role.
- `windows` lists every piece of footage (seconds in the source). The book scans them for hidden cuts.
- `texts` lists every title with its exact words and the film seconds during which it is settled and readable. The
  stills check and the gate read them from the picture.
- An element that marks words on a page carries `data-mark="the words"`, so that the checks can follow it.
- `cards`, `insets` and `boxes` are declared by the devices that place text in a card, footage in a frame or a box round
  a target.
- Something that breaks a finish rule on purpose says so in at least 3 words: `designed="..."` on a very short shot,
  `labels=[{"text": "...", "leaves": "..."}]` on a text that goes before the cut.

**Before each shot, say in one sentence** what the viewer looks at, what moves, and why it moves at that instant. That
is `look`, `moves` and `why`. When you cannot answer the third, the movement is decoration: remove it.

**Everything complete in time.** A text or a marker that is finished only at the cut is the fault viewers name most. Every device of your own sends its times through `in_time()` of the
pack's `common.py`. After writing: `python "$S"/shotbook.py late project IDS`, and write the seconds it gives.

**4. Join the shots.** Most cuts are the plain cut the reference uses. For each cut, check three things on paper:

- The first frame of a shot is already the picture, not an empty background waiting for something to arrive.
- A device finishes: it enters, can be read, and leaves or is cut after its hold. It is not cut mid-movement.
- A zoom arrives somewhere: it settles on its subject and holds for a moment, or it carries into the next shot. A zoom cut
  while it is still fast looks like a mistake.
- Consecutive shots about one thing follow each other directly.

Before the first scene, read [transitions](../references/transitions.md): both pictures move, and `"$S"/transitions_pairs.py` shows every change before the render.
In the shot book the change is one word in the meta of the scene that arrives: `arrive="slide u"` (`whip l`, `push`, `dissolve`; a hard cut is the default), at
the reference's rate. Film length, cues and words stay as they are. `python "$S"/lib/transitions.py project --look look/changes` shows all of them frame by frame. Cut the clip of an
arriving scene with half a second in front (`cutclip(..., before=.5)`); a sentence that types itself arrives by a cut.
`cut` is the default. An entrance style that returns in more than a quarter of the shots becomes visible: vary it with
the pack's other entrances.

**5. Write the sound cues** as you build, as scene + event, so that a sound moves with its picture: `["pen", "d05 marker 1", "run", 0.22]` in `audio/cues_wX.json`. Before the mix, and again after any cut or text moved:
`python "$S"/shotbook.py cues project audio/cues_w*.json --out audio/cues.json`. The file it writes: `audio/cues.json`, a list of `["file-stem", film_second, duration, volume]`.
Follow `style/sfx_map.json` (which event gets which sound) and use recorded files only. A sound lands on the frame
where the thing happens. Write moves, hits, paper and pen strokes with their plain names (`whoosh`, `hit`, `paper`, `pen`), a volume that says how big the thing is (0.2 a
small label, 0.6 the whole picture; a level measured on the channel, in dB under the voice, is `0.5 * 10^((18 - dB) / 10)`) and, for a whoosh, how long the move lasts. Then every one gets its own recording. A sound says
what the eye sees: `pen` for crossing out, never glass or a crack where nothing breaks (R31):

```bash
python "$S"/sfx_vary.py audio/cues.json --out audio/sfx --sources build/audio-sources.json     # OK: varied; answer every `look` line
```

**6. Book the film.**

```bash
python shots/c1.py && python shots/c2.py                 # every shot file
python "$S"/shotbook.py book project --words build/words.json --total TOTAL --theme $STYLE/pack/theme.css \
  --style $STYLE/style.json --fade 3.5 --black 1.0       # TOTAL, fade and black as in step 2
```

It writes the project and prints `BLOCK` lines for gaps, a missing reference moment, a source cut inside a window, a
length that does not match, effects that break in the renderer, and the same device twice in a row. Fix each one in
the shot or the plan. For the device mix, choose another device from the usage entries or give the shot plain footage.
It ends with `look` lines: words that are cut off by the next scene, empty dark starts, a picture that comes back, devices that return early. Go through them
**before** the render, by eye; they never stop you. Give `--voice voice.wav` when it does not lie beside `words.json`.

Settings the book reads from `style.json`, when the defaults do not suit the channel: `"variety":
{"no_repeat_within": 4, "min_distinct_per_min": 5}`, and `"blocked_devices": {"D12": "reason"}` for a device you decided
not to use.

Then let the builders check their own shots, without any still:

```bash
python "$S"/stills_check.py rules project --only s014,s015      # the finish rules, measured in the shot's page
```

It needs one booking first. After that it reads the newest version of each shot.

A film built as several projects passes `--prior PART1/project/timeline.json`, so the device mix is checked across them.

If the clips are cut on a rented host, their files are not here: book with `--no-cut-scan` and let
`pod_pipeline.py scan project` do that check.

## Rules the renderer imposes

- Every `<video>` needs an id and a window; use `vid()`, which sets both.
- No `backdrop-filter`, and no vignette, grain or grade in the page: they are added to the finished film, where they
  stay constant.
- Fonts are local files loaded in the pack's `theme.css`, never a system font that the render machine may not have.
- Above about 70 clips in one composition, extracting frames can fail. Split the render, not the film (step 5).

More traps, for a composition that renders wrongly: [other routes](../references/other-routes.md#hyperframes-traps).
Camera moves with measured numbers: [camera moves](../references/camera-moves.md).

## What good looks like

Shot files are short: mostly calls to pack devices with the film's content. When you find yourself rewriting a device
inside a shot, the pack's version needs an argument; add it there, so the next film has it.

## Common mistakes

- **A device's own icons or fonts missing from `project/assets/`.** They render as nothing, without an error.
- **Longer words than the device was proven with.** Respect the text length in `needs`, or shorten the copy.
- **Coordinates guessed for a highlight or a box.** Take them from the capture (`source.py capture pdf --find` gives
  them) or from text recognition on the image.
- **Rendering shot after shot to look at them.** The next step shows all of them at once, much faster.

## Done when

`project/build_report.json` has an empty `blocking` list and `run.py check build --dir .` passes. Next:
[5-check-and-render.md](5-check-and-render.md).
