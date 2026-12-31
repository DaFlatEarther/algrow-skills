# Measuring a reference: tools and how to read them

Open this when a step asks you to measure something (motion, type, light, sound, camera), or when you need to know what
a number in `analysis.json` means. `S="<skill_dir>/scripts"`. The scripts find *when* things happen; you still have to
look to know *what* happens. Every script lists all its options with `-h`.

## Which tool answers which question

| Question | Command | Look at |
|---|---|---|
| pace, cuts, loudness of a whole video | `analyze.py REF.mp4 --out DIR [--transcribe]` | `analysis.json`, `sheets/` |
| what is stable across several videos | `analyze.py merge DIR/*/analysis.json --out merged.json` | the `cv` of each metric |
| where something happens | `analyze.py events REF.mp4 --out DIR/events --analysis DIR/analysis.json --strips 8` | `timeline.png` first, then `strips/` |
| what a device looks like, frame by frame | `analyze.py frames REF.mp4 --at 83.4 --span 1.2 --fps 12 --out DIR` | the numbered strip |
| how one element moves | `analyze.py motion REF.mp4 --from 13.2 --to 15.0 --box x,y,w,h --out DIR` | `strip.jpg`: the green box follows the element |
| which font | `analyze.py text font REF.mp4 --at S --box x,y,w,h --text "EXACT WORDS" --out DIR` | `font_match.jpg` |
| how captions work | `analyze.py text cards REF.mp4 --out DIR [--transcript T.json]` | `cards.jpg` |
| size, colour and box of every text | `analyze.py text boxes REF.mp4 --at S --out DIR` | the list |
| how a title types on | `analyze.py text typeon REF.mp4 --start S --end S --box x,y,w,h --out DIR` | `typeon.jpg` |
| camera moves | `analyze.py camera REF.mp4 --out DIR/camera --analysis DIR/analysis.json --words W.json` | [camera moves](camera-moves.md) |
| zoom %, pan and speed of each shot | `analyze.py path REF.mp4 --analysis DIR/analysis.json --out DIR` | `check/*.jpg`: a dark third panel means the measure is right |
| light, grade, grain, vignette | `analyze.py look REF.mp4 --out DIR/look` | `look.md`, ready for STYLE.md |
| sound effects and the music bed | `analyze.py sound WINDOW.mp4 --out DIR --words W.json` | the effects by kind; listen to 2 or 3 pauses |
| a drawn or map background without its text | `analyze.py plate REF.mp4 --from S --to S --out plate.png --remove-text` | `plate_sheet.jpg`: red areas are guesses |
| proportions of a 2D character | `analyze.py character FRAME.png --out DIR` | `characters.jpg` |
| the ease of a curve you measured yourself | `analyze.py easing --values "..."` | |

## Getting a reference file

Channels go through `analyze.py channel` ([the pack](../steps/1-pack.md)). For one link:

```bash
yt-dlp -f "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[vcodec^=avc1]/bv*[height<=1080]+ba" -S vcodec:h264 --merge-output-format mp4 \
  --write-info-json --write-auto-subs --sub-langs "en.*,orig" --convert-subs srt -o "ref/%(id)s.%(ext)s" "<URL>"
```

H.264 is forced because many ffmpeg and OpenCV builds read AV1 as black frames. For a long video add
`--download-sections "*0-240"`. On a login or age wall, ask the user for the file. These files are for measuring only.

## Notes per tool

**motion.** It tracks position, scale and opacity against a frame where the element is absent, and fits each window:
"scale 0.6 to 1.0 over 9 frames, back.out(1.4), overshoot 6 %", with a GSAP name, a cubic-bezier, spring values when it
overshoots, and "on twos" when the animation is stepped. If the element is always on screen, give `--bg SECONDS` (a
moment without it). On a rotating background `--bg auto` finds the centre and removes the turn. A move that runs through
the whole window comes back as `constant_rate` in % per second: rebuild it with a linear move at that rate, not an ease.
It splits the window at hard cuts (`--cuts none` turns that off).

**text font.** A score above about 0.85 with a clear gap to the second font is a match; otherwise write "closest: X".
Slant is measured: from about 6 degrees it tries italics. Text under about 48 px is enlarged first; under 20 px the top
candidates are close, so choose by eye. Compression thickens strokes: check a suggested weight against the measured
width.

**text cards.** It finds the caption band itself, or takes `--band 0.70,0.85`. Splitting cards is its weakest part,
especially over moving footage. A band marked WEAK holds labels, not captions.

**text typeon.** It gives the frame of each letter, characters per second, and whether text arrives per letter, per
word or at once. Measure your build the same way.

**events.** It cancels camera moves, then marks cuts, flashes, appearances, steps (a counter ticking), local motion and
holds, each with a box. `patterns` lists regions that change again and again. `audio_hit` means something only when the
hit rate is above `chance_hit_rate`.

**path.** `--ignore-centre 0.35` helps when the subject moves. Moves flagged `parallax` are approximate.

**look.** `lighting.build` says how to rebuild the light: a media-treatment grade for footage, soft-light overlays for 2D
(`assets/light-rig.js`, `LightRig.overlay`), a key, fill and rim rig for Three.js (`LightRig.three`).

**sound.** It measures the bed in the pauses of the voice: its level under the voice, brightness, share of low
frequencies, tonal peaks, whether it ducks. Its `kind` is a hint.

**character.** Outline width, head to body ratio, eye size, palette, shading. Use a frame where the feet show, and
compare at the same framing.

## Reading analysis.json

A metric that is stable across videos is the style; one that varies belongs to the subject. In a merge, `cv` (spread
divided by mean) under 0.15 means copy it exactly, over 0.4 means it depends on the topic.

### Pacing

| Key | Reading |
|---|---|
| `cuts_per_min` | 10 to 15 calm documentary, 20 to 30 explainer, 40 and more shorts or hype |
| `shot_len.median`, `p10`, `p90`, `shot_len_histogram_s` | plan from this distribution: a median of 1.8 s with a p90 of 6 s means a few long holds among quick shots |
| `pacing_curve_cuts_per_min_30s`, `first_30s_cuts_per_min` | almost every channel is faster in the hook; copy the first block, then the level of the body |
| `cut_alignment` | share of cuts on a word or sentence start: high means the editor cuts on the words |

`cuts_per_min` counts new scenes. A label or photo popping up on a held picture is not a cut: it is in
`transitions.pop_ins`, and `changes_per_min` counts both. `reframes` (a one-frame jump to a new framing of the same set)
are cuts. The cut finder joins a global and a local detector, because a global threshold misses cuts between two shots
of the same set (6 of 17 in one test).

### Energy: movement inside the shots

`median` under 0.3 is a calm, posed style, above 1 is constant action. `calm_share` and `longest_calm_s` describe the
still stretches. `first_2s_vs_median` above 1 means the video opens on movement. Cutting pace and energy are two
different things: an edit can cut slowly over busy footage. Copy both.

### Cadence and returns

`ones` is a new picture every frame; `twos` and `threes` are hand-drawn or stylised low frame rates, which look wrong
when rebuilt on ones. `hold_share` is the time spent in long holds inside moving shots. `returns.share` is how often the
edit comes back to an earlier camera setup: high means it lives on a few fixed setups, and so should yours.

### Camera

`camera_moves` compares frames 0.2 s apart, so a slow push reads as static there. `camera_path` measures the whole shot:
`push_share`, `pull_share`, `pan_share`, `hold_share`, and `push_pct_s` with its p10 and p90. The push speed is a large
part of how a documentary feels: copy it. A 5 % zoom in 3 s and a 20 % zoom in 0.4 s are two different devices.

### Transitions

- Most styles are 90 % hard cuts or more. `gradual_candidates` are dissolves, whips, zooms *or* fast action: look at 2
  or 3 before calling them a device.
- `black_transitions` types each passage through black (`dip`, `cut_fade_up`, `fade_down_cut_in`, `cut_cut`). A type
  that returns at the same kind of moment is a device: copy its frame counts. `dark_cards` are dark frames with text,
  not transitions.
- `seams` say what carries each hard cut: `ground` (same edges and tone), `anchor` (part of the picture stays),
  `blur`, `motion`, or nothing (`bare`). When your `bare_share` is far above the reference's, the film feels choppier
  even at the same pace.

### Look, faces, sound, speech

| Key | Reading |
|---|---|
| `brightness` (0 to 255) | under 90 dark, 90 to 140 neutral, above 140 bright |
| `saturation` | under 60 archival, 60 to 110 natural, above 110 punchy |
| `contrast` | under 45 flat, above 65 hard |
| `warmth` | above 10 warm, under -5 cold |
| `edge_density` | high for busy frames, low for clean ones |
| `shots_with_face` | above 0.5 is presenter-led; `shots_with_big_face` is a close talking head |
| `integrated_lufs` | -16 to -12 is normal; `loudness_range_lu` under 6 is a compressed voice |
| `silence_ratio` | under 0.05 means the pauses are cut out |
| `sfx_spike_on_cuts` | above 0.3 means effects on cuts are part of the style |
| `wpm_while_speaking` | 140 to 160 calm, 170 to 190 explainer, 200 and more shorts |

When you match the grade, aim for brightness within 10, saturation within 12, warmth within 4 of the reference. Real
news or archive clips inside a reference pull these averages: judge the grade on the shots you will rebuild.
