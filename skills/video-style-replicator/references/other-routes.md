# Other routes: ffmpeg (A), automatic builder (B), and HyperFrames traps

Open this when the film does not use the shot book, when you need burnt-in captions, or when a HyperFrames composition
renders wrongly. `S="<skill_dir>/scripts"`. The plan and the sourcing are the same as in the default path; the build, the checks and the assembly change.

The shot book draws 1920x1080. **An upright film** (`hf_build.py --size 1080x1920`), **a style of only cuts and captions** (route A) and **a long film of footage with standard titles** (route B) are made here. The devices of a kit are drawn for a wide picture: tell the user that they
have to be adapted first, and adapt the two or three the film needs most.

## Route A: ffmpeg

**Use it when** the style is only cuts, zooms and pans on footage or stills, fades, a grade, captions and a music bed. It
needs no browser. A device made elsewhere can still be laid over it as a transparent file.

1. Turn the timeline and the picks into `build/edl.json`. The format is in `render_edl.py -h`: clips with `src`, `in`,
   `dur`, `move`, `zoom`, `fit`, `transition`, then overlays, effects, voice, music, grade and grain.
2. Draft, look, then render:
   ```bash
   python "$S"/render_edl.py build/edl.json --out out/draft.mp4 --preview
   python "$S"/render_edl.py build/edl.json --out out/final.mp4
   ```
3. Transparent overlays are rendered by HyperFrames or Remotion as `.webm` (VP9 with alpha) or `.mov` (ProRes 4444).

## Captions

From the word timings, in the measured style:

```bash
python "$S"/render_edl.py captions analysis/voice/transcript.json --out build/captions.ass --font "Montserrat" --size 0.07 \
  --upper --color FFFFFF --active FFE14D --words 3 --mode highlight --pos 0.75
```

`highlight` recolours the spoken word, `karaoke` fills it, `pop` shows words as they are said, `plain` does neither. On
the shot book route, captions are a device like any other, fed from `build/words.json`.

## Route B: the automatic builder (`hf_build.py`)

**Use it when** the film is long and mostly footage, with standard titles, lists, numbers and quotes. It builds every
shot from the timeline, applies the guard rules by itself, and splits the film into parts.

```bash
python "$S"/normalize_clips.py MY_FILES --out build/clips --fps 30
python "$S"/reframe.py selection build/selection.json --screens
python "$S"/hf_build.py build/timeline.json --project project --selection build/selection.json --css $STYLE/style.css \
  --assets $STYLE/assets --templates $STYLE/pack/compositions --sfx-map build/sfx_map.json [--section 60 120]
```

**Inputs**

- The pictures: `--picks broll/picks.json --broll broll [--clips build/clips]` takes the picks as they are. Several pick
  files or stills need `build/selection.json`: `{"s01": {"a": {"file": "../broll/s01/x.jpg", "kind": "photo", "source":
  "<source id>", "source_in": 0, "provider": "...", "page": "..."}}}`, paths relative to that file.
- `style.css` is yours to write: the measured fonts, colours and sizes of the builder's classes (`.hf-page`, `.hf-card`,
  `.hf-card-title`, `.hf-items`, `.hf-item`, `.hf-number`, `.hf-number-label`, `.hf-chapter`, `.hf-chapter-n`,
  `.hf-chapter-title`, `.hf-quote`, `.hf-qw`, `.hf-image`, `.hf-caption`, the labels `.hf-label`, `.hf-date`,
  `.hf-title`, `.hf-place`, `.hf-kword`, their rows `.hf-row.top|.mid|.low`). It is inlined in every part, so its URLs
  start at the project root (`assets/fonts/X.ttf`).
- `--templates`: the pack's compositions, for shots of `"type": "template"`.
- `--sfx-map`: the effect per cue kind (`{"title": ["whoosh_soft", 0.45], "item": null}`). Without it, every card, item
  and title gets a sound, far more than most references.
- Camera records per shot: `analyze.py camera plan` ([camera moves](camera-moves.md)).

**What it does by itself**

- Fits each footage window to its time on screen: moves the in-point, slows the clip to 0.8x at most, or takes the
  second clip. It never loops and never holds a last frame. Windows avoid source cuts, titles and flat openings.
- Uses a source window once, and a source video at most 3 times, 90 s apart, counted by `source_id`.
- Adds a dissolve on a cut between near-identical frames (grey correlation at least 0.80 and mean difference at most
  22), and between two shots of the same source showing the same subject (SigLIP at least 0.72, or 25 ORB matches).
  `"transition_in": "dissolve"` forces one, `"hard"` forbids it. Same-source cuts left hard are listed under
  `same_source_cut`: look at them.
- Stacks labels in a row into one growing list, holds each long enough to read, and never cuts a card before its last
  item.
- Limits camera moves: screens stay still or are pushed 1.03x at most, devices 7 % at most.

It writes `partN.html` (each with 3 s of pre-roll), `timeline.json`, `parts.json`, `sfx_cues.json`, `entrances.json`,
`build_report.json`, and exits 3 on a blocker. Build one section first and look at it.

**Before the render**, instead of the stills check:

```bash
python "$S"/reframe.py plan project/timeline.json --root project          # every push ends on its subject
python "$S"/qa_gate.py audit project --out project/audit --brands "Brand A,Brand B" --ref-text-h 9.5
python "$S"/qa_gate.py review project/audit/part1                          # sheets for a fresh reviewer, per part
python "$S"/qa_gate.py relevance project/timeline.json --out review/relevance   # each shot next to its words
```

The audit reads every frame in Chrome (1 to 4 minutes per minute of film); its rules are in
[findings](finish-review.md#the-code-audit-route-b-qa_gatepy-audit). Fix each blocker, and fix or accept each warning with a written reason in the
`--allow` file. `run.py` does not accept a dismissal for its tilt rows: when the reference tilts its cards, list them in
the `--allow` file with the reference moment as the reason, and audit again.

**Render and finish**: render each `partN.html` to `out/parts/partN.mp4`, then

```bash
python "$S"/finish_film.py project --renders out/parts --audio build/mix.wav --grade "contrast=1.04:saturation=1.03" \
  --vignette 0.35 --grain 3 --out out/final.mp4 --prelook out/final_prelook.mp4
```

It cuts the pre-rolls on the exact frame, joins the parts in one encode with one constant look, and stops on a part more
than 2 frames short.

**After the render.** `run.py look`, `film` and `review` are for the shot book; here `run.py status` lists the checks one by one, and `run.py release` hands the film over when they are answered. All of them on the same file, side by side:

```bash
python "$S"/qa_gate.py out/final.mp4 --project project --timeline project/timeline.json --out out/qa_gate --voice build/stems/voice.wav \
  --music build/stems/music_ducked.wav --sfx build/stems/sfx.wav --vignette-free out/final_prelook.mp4      # leave the last one out when there is none
python "$S"/motion_check.py out/final.mp4 --project project --scenes project/shots.json --words build/words.json --voice audio/voice.wav --out review/motion
python "$S"/picture_check.py out/final.mp4
python "$S"/fingerprint.py gate out/final.mp4 --ref $STYLE/fingerprint.json --out review/fingerprint.json
python "$S"/run.py check fidelity --dir .                                   # pairs: the channel's moment above, ours below
python "$S"/qa_gate.py review --video out/final.mp4 --out review/sheets     # for the fresh reviewer; the questions: lib/rulebook.py questions
```

Then the [blind test](comparing.md#a-whole-draft-against-the-channel). You keep `review/BYEYE.md`: every sheet of `out/qa_gate/cut_strips/` and every pair by name, `## Motion` with one line a scene, `## Findings` with yours and the reviewer's. A line that says `OPEN` stops the finish; after the one fix pass it says `FIXED`,
and the pictures of the repaired moments stand under `## Fix pass`. The gate has to be newer than the film: run it once more after the repair.

## HyperFrames traps

They apply to any composition, shot book included. `shotbook.py` already avoids the first four.

- **A camera driven from `onUpdate` freezes** in renders, because HyperFrames seeks with events off. Compute from time,
  or use tweens on the transform (`assets/camera-rig.js`).
- **The runtime renames scene roots.** Select a scene with `[data-composition-id="..."]`, not `#root`.
- **Every timeline is a pure function of time**: no `Math.random`, `Date` or `requestAnimationFrame`.
- **An exit to opacity 0 needs a hard end**: `tl.set(sel, {opacity: 0}, end)`, or a frame rendered out of order can show
  it half faded.
- **GSAP `x`, `y`, `scale` on an SVG group with a `transform` attribute replace that transform**, and the group jumps.
  Animate a wrapper group.
- **An opaque scene root hides the scene under it** during a wipe or an iris. Keep roots transparent and paint the
  background on an inner layer.
- **More than about 70 clips in one composition** can break frame extraction. For route B, parts of about 18 clips (40 s)
  with closed GOPs are safe.
- **CSS `filter`, `backdrop-filter`, `mask-image` and full-frame overlays** can render as solid shapes on some graphics
  cards, although stills look right. Details and what to use instead: [findings](finish-review.md#gpu-render-trap).
- **A `<video>` in a card is its own timed clip** (`class="clip"` with start, duration and track), not a background.
- **Type letters word by word**: one inline-block span per word, a span per letter inside, so lines still wrap.
- **Counters are numbers**; the unit is its own element.
- Prefix the ids of a pack's compositions with the style's name, so that two packs never clash.

## Camera rig and a ready-made page

- `assets/camera-rig.js` plays the measured camera records (shake, whip, focus pull, orbit). How to use it:
  [camera moves](camera-moves.md).
- `python "$S"/lib/document_shot.py build/article.json --out build/article-render` makes one dark article page that
  scrolls while a red highlight sweeps over a phrase. Use it only when the reference does this. The JSON holds
  publisher, date, headline, emphasis, subtitle, excerpt, duration (1.2 to 8 s), and the local files photo, font, grain
  and gsap.
