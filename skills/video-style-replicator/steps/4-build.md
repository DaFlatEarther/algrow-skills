# Step 4: build the shots, the sounds and the mix

**Goal.** Every shot of the plan exists as its own composition, made by calling the kit's devices with this film's content; its sounds are placed and mixed.

**You need** `build/timeline.json`, the files in `project/assets/` (scenes can be written before their files arrive), the kit. From the film's folder: `S="<skill_dir>/scripts"`, `STYLE=../<slug>-pack/style`.

**At the end there is** a page for every shot in `project/compositions/`, `audio/cues.json`, `build/mix.wav` with `build/stems/`.

**A channel made in code**: `python "$S"/drawn.py start .` makes `project/` from the kit; first the cast and the empty places are looked at (`review/CAST.md`), then the writers draw, one file of shots each
([drawn animation](../references/drawn-animation.md), 4 and 6). Of this page only section 4 is for it.

## 1. Tables and drafts

Copy `film.py`, `drafts.py` and `go.py` from `<skill_dir>/assets/film_starter/` to `shots/`. They give every scene file the kit, the frames and word times of the plan, and:

```bash
python shots/film.py tables 12            # one page per writer: build/tables/wN.md (words, material, calls of the devices, the rules of this step) and shots/wN.py with a draft of every scene
python shots/film.py tables 6 a e         # only the parts a to e; later the rest: 6 f j 7
python shots/film.py go w3 [--ok IDS] [--hold IDS] [--fixed IDS]     # makes what changed, its records and stills (look/w3.jpg), names what a viewer would notice
python shots/film.py draft w3             # writes the untouched drafts again when more material has come
python shots/film.py review               # who has which block of scenes, which findings are open
```

Give each writer `assets/film_starter/WRITER.md` with its blanks filled, about 10 scenes each; 2 or 3 standing reviewers with `REVIEWER.md` take accepted scenes while the writers are still there. Nobody writes in another's file.
Alone, work through the same page yourself. A draft is a start: a scene somebody changed counts as accepted, an untouched draft only after `--ok ID`. Drafts are as good as the plan: exact `text`; a `;` or "then" in `subject` is a second clip, "on 'word'" its moment.

**Film while you write.** When the first scene is there, in the background:

```bash
python "$S"/fast_render.py project --out project/renders --watch --stay --total SECONDS --theme $STYLE/pack/theme.css --look $STYLE/look.json --fade 3.5 --black 1.0  # to --stop
```

It films every accepted scene that has its record, again when it changed and has been quiet for a minute. It only makes pieces; `run.py film` joins them.

## 2. Write the scenes

The writer's table holds the call of each device. Without `film.py`, for scenes that stay in one place for long (`scenekit.py`) and for motion blur: [shots by hand](../references/shots-by-hand.md).

- `draw(t)` is called for every frame with `t` in seconds since the shot began, and everything is computed from it: no timers, no randomness, no CSS animation. Helpers: top of `"$S"/shotbook.py`.
- `ref`, `at`, `box` name the one moment of the reference the shot is compared with, plain footage too. `windows` lists every piece of footage (seconds in the source).
- `texts` lists every title with its exact words and the film seconds in which it stands settled; marked words on a page carry `data-mark="the words"`; `cards`, `insets`, `boxes` come from the devices. The checks measure what is declared.
- What breaks a rule on purpose says so in the meta, in three words or more: `designed="..."` on a very short shot, `labels=[{"text": "...", "leaves": "..."}]`, `in_place={"wallet": "a hand holds it so"}` for what really lies turned,
  `turn={"ticket": -14}` for what a canvas draws turned.
- Every device of your own sends its times through `in_time()` of the kit's `common.py`; `python "$S"/shotbook.py late project IDS` says which text or marker is complete too late, and the second to write instead.
- A picture with engraved lines, a map's grid, a barcode or small print that no helper of the kit prepares (`cropped()`, `cutout()` do): `python "$S"/lib/calm.py IN OUT --shown WIDTH_IN_THE_FILM` (R40). A page: `type="page"` in the meta.

**Before each shot say in one sentence** what the viewer looks at, what moves, and why it moves at that instant (`look`, `moves`, `why`). No answer to the third: the movement is decoration, take it out.

## 3. Join them

Read [transitions](../references/transitions.md) before the first scene. How a scene arrives is one word in its meta: `arrive="slide u"` (`whip l`, `push`, `dissolve`; the plain cut is the default), at the channel's rate; both pictures move by themselves.
`python "$S"/lib/transitions.py project --look look/changes` shows every change frame by frame. The clip of an arriving scene is cut with half a second in front (`cutclip(..., before=.5)`); a sentence that types itself arrives by a cut.

For each cut: the first frame is already the picture; a device enters, can be read and is over; a zoom lands and holds, or carries into the next shot. An entrance that returns in more than a quarter of the shots is noticed: vary it.
Moves with measured numbers: [camera moves](../references/camera-moves.md).

## 4. Sounds and the mix

**Cues** hang on what the eye sees, so that a sound moves with its picture: `["paper", "d05 part slip", "run", 0.22, "a slip lands on a table"]` in `audio/cues_wN.json` (sound, event, offset or length, volume 0.2 for a small label to 0.6 for the whole picture; a level measured on the channel, in dB under
the voice, is `0.5 * 10^((18 - dB) / 10)`; the note: for `hear.py choose`). Which event gets which sound: `$STYLE/sfx_map.json`. Many things in one go are one recording as long as the move (R38).

```bash
python "$S"/shotbook.py cues project audio/cues_w*.json --out audio/cues.json                                # again after any cut or text moved
python "$S"/sfx_vary.py audio/cues.json --out audio/sfx --sources build/audio-sources.json                   # every whoosh, hit, paper and pen its own recording; answer each `look` line
python "$S"/mix_audio.py mix --audio-sources build/audio-sources.json --voice build/voice.wav --timeline build/timeline.json \
  --music audio/music1.mp3 --music audio/music2.mp3@312.5 --cues audio/cues.json --sfx-dir audio/sfx \
  --target -16 --fade 3.5 --black 1.0 --out build/mix.wav --stems build/stems
```

- Does the user want music? `run.py music --dir .` shows the answer. No: leave out `--music`. The kit's `$STYLE/music/` comes first; how a track is chosen, where a film has none, the form of `audio-sources.json`: [recorded audio](../references/recorded-audio.md).
- `mix` ends with the voice check and names the seconds that fail: lower that cue or the music, mix again. A mix that failed is refused by `film`. `thinned:` = hits that rattled; give that move one recording.
- Music cut on the word, one sound per thing, levels: [music and sound](../references/sound-design.md). **`--fade` and `--black` are the same** in the timeline, the camera and the mix.

## What the renderer needs

- Every `<video>` has an id and a window: use `vid()`. No `backdrop-filter`, no vignette, grain or grade in the page: they are laid over the finished film. Fonts are local files from the kit's `theme.css`.
- A device's icons and fonts that are missing in `project/assets/` render as nothing, without an error.
- Settings the booking reads from `style.json`, when the defaults do not suit the channel: `"variety": {"no_repeat_within": 4, "min_distinct_per_min": 5}`, `"blocked_devices": {"D12": "reason"}`.
- A composition that renders wrongly: [HyperFrames traps](../references/other-routes.md#hyperframes-traps). A film in several projects, clips cut on a rented host: `shotbook.py book -h` (`--prior`, `--no-cut-scan`).

## Mistakes that really happen

- **A device rewritten inside a shot.** It needs an argument in the kit instead, so that the next film has it. Shot files are short: mostly calls.
- **Longer words than the device was proven with.** Respect the text length in `needs`, or shorten the copy.
- **Places of a highlight guessed by eye.** Take the boxes from the capture (`crops`, `capture --find`).
- **Filming shot after shot to look at them.** `go` and `look` show all of them at once.

What most often lifts a scene from sloppy to clean: the real objects of the line, cut out and lit, instead of a list of words; one sentence read in one go, with the weight on the word the voice stresses; a camera that travels between
things rather than a card that pops; the sound on the moment its effect moves.

**Done:** every scene is accepted and `status` moves on. Next: [look, film, review](5-check-and-render.md).
