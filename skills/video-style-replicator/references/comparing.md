# Comparing a build with the reference

Open this when you score a device of a kit, when a bar is OFF and you do not know why, when `run.py check fidelity`
reports something, or when a whole draft does not feel like the channel. `S="<skill_dir>/scripts"`.

## One device: `compare.py diff`

```bash
python "$S"/compare.py device PROJECT --scene compositions/NAME.html --fps REF_FPS --out DIR      # up to 10 s, frame by frame
python "$S"/compare.py device PROJECT --start 8.6 --dur 1.6 --out DIR --ref REF.mp4 --ref-at 27.83 # a stretch of a film
python "$S"/compare.py diff REF.mp4 --ref-from 27.83 --ref-to 29.43 DIR/clip.mp4 --mode device --box x,y,w,h --out DIR
```

Render at the reference's frame rate: a 30 fps clip against a 60 fps reference repeats every frame and blurs the timing.
Starting the browser takes most of the time (about 90 s for a 3 s device on a laptop), so score a device when it is
finished, not after each change.

| `--mode` | Use it when | It scores |
|---|---|---|
| `device` | normal case: your content differs from the reference's | only the element in `--box`: structure, ink, colours, and its movement at 10, 50 and 90 % |
| `full` | you rebuilt the same content | the whole frame, the movement windows, ink and colours in the box |
| `style` | two different videos | colours, brightness, contrast, grain, vignette, text size and place, pace |

Bars: timing within 80 ms, ink F1 at least 0.85, worst-cell similarity (p5) at least 0.6, colour difference (delta E) at
most 8. `FIX FIRST` names the largest gap; when both look and timing are off, the timing comes first.

- Your words differ from the reference's: `--curves-only`, which leaves ink and colour out, with `--ref-words a,b --build-words c,d` (first and last word of
  each side, in seconds). Without them the timing is not scored. The same words: add `--same-text`.
- The element rides on a moving layer: `--follow`, or the box the tool prints for the build.
- Moving footage inside the box adds noise: tighten the box, or exclude an area with `--hide-box`.
- In `device` mode the build is not shifted to match, so a late start shows as a timing error.
- A bar that cannot apply is explained in `PROOF.md` as `off-ok: <bar>: <6 words or more>`. The names are those in
  `diff.json`: `timing`, `motion curves`, `element ink`, `element colour`, `look`.

Passing every bar is not proof of a good device. A wireframe can score well. Watch `side_by_side.mp4`.

## What to preserve

- **Content density.** A video grid has many different real thumbnails and titles. A document has readable copy with
  real line breaks under its highlight. Match how much the reference shows, not only its layout.
- **Hierarchy.** What the eye sees first, second, third.
- **Rhythm.** Entry, hold and exit in frames, and what moves while the rest is still.
- **If the effect disappears when you pause**, look at the frames before and after.

## The reel and the film against their references: `run.py check fidelity`

For a pack it samples each interval of `style/reel_marks.json`; for a film on routes A and B, each beat of
`build/reference-beats.json`. It compares them with `reap/style/zoom/<ID>/frame_*.jpg` and writes pairs (reference
above, yours below) and `comparison.json` in `review/fidelity/`. For a film of the shot book the pairs come from
`stills_check.py check project --video FILM --out review/fidelity`.

- Missing evidence is extracted from the reference with `analyze.py frames`, in one continuous sequence with the
  pictures just before and after the device, at least three distinct moments, dense enough for the fastest change.
- `reel_marks.json` needs real boundaries. A single number is read as a centre with a guessed window.
- The numbers cover changes in motion, tone, density, colour, composition, lettering, sweeps, flashes and camera
  direction. They cannot say whether the content, the words or the timing are right. Compare by eye.

## Assigning reference beats in a plan

The plan's `reference_device` is used as written. Three other forms exist for shots that need them (times in film
seconds):

```json
{"id": "b", "reference_devices": ["D02", "D03"]}
{"id": "c", "reference_beats": [{"device": "D04", "start": 6.2, "end": 7.5}, {"device": "D05", "start": 7.5, "end": 9}]}
{"id": "d", "reference_category": "charts"}
```

The first is for two devices at the same time, the second for one after the other in a shot, the third lets `run.py`
choose the category's measured device. Without any of them it guesses from words in the line, which can be wrong.

## A whole draft against the channel

```bash
python "$S"/analyze.py out/final.mp4 --out analysis/draft
python "$S"/compare.py REF/merged.json analysis/draft/analysis.json                       # PASS / CLOSE / OFF per metric
python "$S"/compare.py REF/analysis.json STILLS_DIR --timeline project/timeline.json      # before a render: look and planned pace
python "$S"/compare.py stats FILE_OR_STILLS                                               # the look numbers alone
```

- Tolerances follow the spread of the reference. Add `--camera REF_CAMERA DRAFT_CAMERA` and `--lighting REF_LOOK
  DRAFT_LOOK` for those parts.
- Pace is scored per kind of stretch: runs of three or more shots under 1.2 s are montage, the rest is documentary, and
  each is compared with its own kind.
- A draft at the right pace can still feel wrong because it moves too much inside the shots, or because its cuts are
  bare where the reference carries them.

Use it to find what to correct, once. It does not have to be all PASS: a difference that comes from the new subject
(darker footage, longer sentences) is not a fault.

**The fingerprint** of the whole film is part of `run.py review`. A value out of range names a cause: too many places = scenes too short, too much colour = raw footage without the channel's grade. A short extract can be out of range because it holds one place only.

**The camera**, on the first test clip already, for every kind of channel: `python "$S"/lib/camera_pace.py REFERENCE.mp4 --ours CLIP.mp4 --out review/camera`. Five numbers of both, and for each one that is off a sentence that says what to change. A camera three times too slow is an hour's work there and a new film at
the end.

**The blind test**: `python "$S"/fingerprint.py blind FILM --ref REFERENCE.mp4 --out review/blind` makes strips without names. A fresh agent gets the strips and nothing else (not the key, not your notes, nothing of what you suspect), sorts them into "the channel" and "somebody else" and says what gave it away. Take passages of
the channel on a subject near to the film's, or the subject alone gives ours away. Write the answer into `review/BLIND.md`, open the key, end with `Verdict: ...`. What gave ours away goes into the fix pass.
