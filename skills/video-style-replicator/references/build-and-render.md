# Build, render and mix: the details

The commands are in SKILL.md, steps 4, 6 and 8. This file holds what each one does, its options, and the traps.

## Voice-over and timeline (step 4)

**Level the voice once, before anything is cut on it:**
```bash
python <skill_dir>/scripts/mix_audio.py voice build/voice_layout.json --out build/voice.wav        # one file per chapter
python <skill_dir>/scripts/mix_audio.py voice --in VOICE.mp3 --out build/voice.wav --total 91.7   # one voice-over file
```
(`--total` = the timeline's `total`, so the voice runs to the end of the film's tail.)
- Gains every chunk (one file per chapter or line) to the median of the chunks (BS.1770, gain only, ±6 dB at most).
- Places each chunk at its offset, then gains the whole to -20 LUFS.
- Runs a gentle leveller (±6 dB, 6 s smoothing; pauses get no gain of their own).
- Prints the loudness per chapter. Gate: voice level, every chapter within ±2 LU.

The music is set later, relative to this measured voice (step 8).

**Plan entries.** `move` may be a word (`zoom_in`, `pan_left`, `hold`) or a full camera record in `analyze.py camera` units
(`{"main": {...}, "overlays": [...], "events": [...]}`).
`analyze.py camera plan plan.json --style camera_style.json --out plan_moves.json` fills every shot with a full record:
- words keep their type and get the measured numbers;
- shots with no counterpart draw a move from the measured mix;
- events land on the planned triggers of the same kind (cut, `sfx` cue, word), with the measured chance per trigger.

`"transition_in"` is `cut` by default. `dissolve`, `fade` or `crossfade` force a designed transition; `hard` forbids
the builder's automatic dissolve on that cut.

**Timeline from the words** (`build_timeline.py`, with `--words transcript.json`, or `--chunks chunks.json` for one TTS
file per chapter):
- Every shot starts on its anchor's first word, minus a 0.06 s lead.
- A shot whose phrase ended more than 1 s before the next anchor is cut 0.5 s after its phrase, unless
  `same_topic_next` is set.
- Shots with no anchor (chapter cards) start 0.25 s after the previous line.
- The tail holds the end fade and the black.
- It also writes `words.json` (film time) and, with `--chunks`, `voice_layout.json` (the chunks' offsets, read by
  `mix_audio.py voice`). With `--words` the voice starts at 0: level it with `mix_audio.py voice --in`.
- A missing anchor stops it.

## Normalise every clip (step 6)

```bash
python <skill_dir>/scripts/normalize_clips.py work/<slug>/broll/picked --out work/<slug>/build/clips --fps 30 [--speeds speeds.json]
```
- Drops slowed or low-fps footage.
- Conforms 24/25 fps and duplicate-frame sources to the film's rate: mpdecimate, then interpolation. Look at every
  `_warp/` strip. A 24/25 fps cadence left in a 30 fps film is **not** a defect: the gate never reports it.
- Tone-maps HDR and crops letterbox or pillarbox bars.
- Cover-scales to the frame and encodes closed-GOP H.264 BT.709 with a keyframe every second.
- A slow-down below 0.8x is blended or interpolated.

Build only from its output, and play every clip from ≥ 0.3 s into its file.

On the render host, right before a part renders, run
`normalize_clips.py PROJECT/assets/footage --in-place --recursive --jobs 8`. It re-checks the project's own clips and
re-encodes only the ones that need a fix, keeping the same name and length. Reframed `_rf` clips get no bar crop,
because their blurred sides are by design.

`normalize_clips.py` runs alone on a bare render host, with no other file of the skill.

## Portrait, boxed and screen clips (step 6)

`reframe.py check / fix / selection`:
- `fix` crops the sharp box. `--box auto` uses the sharpness map; `--box x0,x1,y0,y1` is needed for dark, low-detail
  pictures.
- It fits the box to 86 % of the height and centres it over a blurred, dimmed copy of the clip.
- It re-centres a screen to within 2 % of the frame centre.
- `selection --screens` repoints every flagged or screen clip of a selection.

Look at a frame of every `_rf` clip. A screen shot keeps a locked camera: static, or a push of at most 1.03x, never a
pan. `reframe.py clips CLIP --push '{"scale":1.15,"cx":0.5,"cy":0.5}'` prints the centre that puts a push's end on
the subject.

## The route B builder: `hf_build.py` (step 6)

It turns the timeline into HyperFrames parts and enforces the gate's builder rules:

**Footage windows**
- Each footage window is fitted to its on-screen time. The builder moves the in-point, slows the clip to at least
  0.8x, or uses the second clip. It never loops and never holds a last frame.
- Windows stay free of source cuts, flat lead-ins, source titles, and burnt-in text under our own text.

**Sources**
- A source window is used once.
- A source video is used at most 3 times, 90 s apart.
- Sources are grouped by `source_id` (see `broll-sourcing.md`), so a renamed or reframed copy still counts as the same
  source.

**Automatic dissolves.** A footage-to-footage cut gets a dissolve when:
1. The two frames at the cut are near-identical: grey correlation ≥ `--same-corr` 0.80 and mean difference
   ≤ `--same-mad` 22.
2. Or both sides come from the **same source video** and show the same subject at another framing:
   - SigLIP similarity of the two cut frames ≥ `--same-siglip` 0.72 (the model `source.py subject` uses, when torch and
     transformers are installed);
   - otherwise, ORB matches on one similarity transform ≥ `--same-orb` 25.

   On the test film, the three same-subject cuts out of eleven same-source cuts measured 0.73-0.75. The other eight
   measured 0.45-0.72.

Same-source cuts that stay hard are listed under `same_source_cut` to look at. `--no-same-subject` turns rule 2 off.
`"transition_in": "dissolve"` in the plan forces a dissolve, and `"hard"` forbids one.

**Text and cards**
- Labels, keywords and place names in a row stack into one growing list.
- Each item is held long enough to read; the time is borrowed from neighbouring shots.
- A card is never cut before its last item is built.
- Text boxes get a clip margin, so no letter is cut.

**Camera moves.** They come from the plan, with rate limits. Screens get a locked camera, and devices are pushed at
most 7 %.

**Outputs and exit code**
- It writes `partN.html` (each with a 3 s pre-roll), the as-built `timeline.json` (the format `qa_gate.py --timeline`
  reads), `parts.json`, `sfx_cues.json`, `entrances.json` and `build_report.json`.
- It exits 3 on a blocker.
- `--section A B` builds one section: look at it before building the whole film.

The look (grade, vignette, grain) is not in the page: `finish_film.py` applies it to the joined film.

## Camera rig (route B)

Setup:
1. Copy `assets/camera-rig.js` into the project and load it after GSAP.
2. Make one `CameraRig.add(tl, {start, dur, move, layers, media, safe, fps, seed})` per shot, using the plan's `move`
   record.

Layers:
- Put the move on a wrapper around the picture.
- Text rides on its own wrapper with `parts: ["shake"]`: it shakes with the lens and is never pushed.

Safe area:
- Camera moves never push text or the key subject out of the title-safe area and never show a layer edge.
- Give `safe` boxes, read `CameraRig.report` (safe-area clamps, cover scale), and check a still at the end of each
  push, pan and punch-in.

Blur:
- Whip blur and focus pulls animate the media treatment (`--hf-color-grading-blur`, with a `data-color-grading` blur
  payload on the `<video>`/`<img>`). Never use CSS filters for them.
- The payload can arrive about 1 s after a cut, so use it only for blur inside a shot.
- Check its first frames on a strip. If it lags, bake the blur into the clip with ffmpeg before the render.
- A grade, vignette or grain is never a per-clip payload: those are applied in post to the joined film.

Three.js scenes: call `CameraRig.three(move, {...}).apply(camera, t, target)` after the base pose in the `hf-seek`
render.

Details: `camera-moves.md`.

## Captions

`render_edl.py captions transcript.json --out captions.ass --font F --size 0.07 --upper --color FFFFFF --active FFE14D --words 3 --mode highlight --pos 0.75`.

Modes:
- `highlight`: the card stays and the spoken word is recoloured.
- `karaoke`: the word fills in.
- `pop`: words appear as they are said.
- `plain`.

## HyperFrames traps (each cost hours on earlier clones)

- A camera driven from `onUpdate` freezes in renders, because HyperFrames seeks with events suppressed. Use
  `camera-rig.js` (fromTo sample chains) or tweens on the transform itself.
- GSAP `x` / `y` / `scale` on an SVG `<g>` that has a `transform` attribute REPLACES that transform, so the group jumps.
  Wrap it in another `<g>` and animate the wrapper.
- The runtime renames scene roots. Select a scene with `[data-composition-id="..."]`, never with `#root` or the id you
  wrote.
- A scene root with an opaque background hides the scene underneath during an iris or wipe transition. Keep scene roots
  transparent and paint the background on an inner layer.
- Never put more than about 70 video clips in one composition. Split long edits into parts of about 18 clips (about
  40 s), with the clips re-encoded with closed GOPs.

## Mix and finish (step 8)

**Mix** (`mix_audio.py mix`):
- Music sits 19 dB under the voice while it speaks (`--under`) and 5 dB higher in the pauses. It is never looped and is
  crossfaded between acts (`--music FILE@START`).
- Every sound effect is a real recording, with its loudest moment 14 dB under the voice (`--sfx-under`).
- The last 3.5 s fade everything to silence, followed by 1 s of silence.
- The master is normalised to `--target` LUFS, with a true-peak limiter at -1 dBTP.
- The stems (`voice.wav`, `music_ducked.wav`) feed `qa_gate.py --voice / --music`.

**Finish** (`finish_film.py`):
- Cuts each part's pre-roll frame-exactly, using `parts.json`.
- Joins the parts in one encode, with the look applied the same way from frame 0.
- Fades to true black over the last 3.5 s, before 1 s of black.
- Muxes the mix.
- A part more than 2 frames short stops it: render that part again. `--check` only counts frames.

## Priority

Every entry point lowers its own priority, and that of every program it starts, to below normal. On Windows it also
turns efficiency-mode throttling off, because idle priority combined with efficiency mode starves ffmpeg and numpy.

| `VSR_PRIORITY` | Effect |
|---|---|
| `below` (default) | below normal, as above |
| `idle` | the lowest |
| `normal` | full speed, on a machine nobody uses |

`python scripts/lib/priority.py CMD ...` runs any other command the same way.
