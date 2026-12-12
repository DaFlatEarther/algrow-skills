# Style match: compare the build with the reference

Used at two points of SKILL.md: before the render (stills, the timeline, short device clips) and after it (the whole
render). Fix the biggest gap first, re-render, and compare again. Stop when every metric is PASS or CLOSE and a
side-by-side look gives no device-level difference you can name. **Two or three rounds is normal.**

## Before any render
- **Look and pacing from stills:** `compare.py REF/analysis.json STILLS_DIR --timeline TIMELINE.json` scores the look
  from snapshot stills and the pacing from the planned shots. It lists what it leaves out (motion, cadence, camera
  moves, seams, audio, speech, faces); check those on a render.
- **Short device clips:** `compare.py device PROJECT --start 8.6 --dur 1.6 --out DIR --ref REF.mp4 --ref-at 27.83`, or
  `--scene compositions/s05.html` for one scene.
  - It snapshots every frame into a temporary copy (about a minute to start), encodes `clip.mp4` and prints the
    match_diff command.
  - With `--ref` it also writes `side_by_side.mp4` and `pairs.jpg`.
  - It is for device clips only (≤ 10 s); full previews and finals go to the render host.

## On a render
```bash
python <skill_dir>/scripts/analyze.py work/<slug>/out/draft.mp4 --out work/<slug>/analysis/draft [--transcribe]
python <skill_dir>/scripts/compare.py work/<slug>/analysis/merged.json work/<slug>/analysis/draft/analysis.json
```
`compare.py` prints each metric with reference vs draft and PASS / CLOSE / OFF, using tolerances based on the
reference's spread. It covers the energy curve and the cut seams too: a draft at the right cuts per minute can still
feel wrong because it moves too much inside the shots, or because its cuts are bare where the reference keeps the same
set across them.

**Camera.** `analyze.py camera DRAFT.mp4 --out .../draft_camera`, then
`analyze.py camera compare camera_style.json draft_camera/camera_moves.json`, or add `--camera REF_CAMERA DRAFT_CAMERA` to
compare.py. It scores the move mix, the speed per type, easing, shake amplitude and frequency, the event rates and the
trigger alignment, each PASS / CLOSE / OFF. `compare.py diff --mode style --camera` does the same for two windows. On our
build, add `--sources build/index.html` to analyze.py camera: each placed clip's own motion is taken out, so the score
covers only the camera we add.

**Pace.** One detector, `scripts/analyze.py changes`, finds the shot changes for `analyze.py`, `analyze.py camera` and
`compare.py diff`, so the three give the same cuts per minute on the same window. A shot change is a `cut`, `reframe`,
`dissolve`, `whip_cut` or `flash_cut`. A `whip`, `flash`, `shake`, `motion`, `pop_in`, `dim` or `fade` on the same
picture is not a cut. The pace is split by segment type: a run of three or more shots under 1.2 s each is a montage
beat, the rest is a documentary stretch. compare.py, compare.py diff and `analyze.py changes compare REF OURS` score the
draft's documentary stretches against the reference's documentary stretches, and its montage beats against the
reference's montage beats, not against one global average. The whole-window number is printed for reference.

**Lighting.** `analyze.py look DRAFT.mp4 --out .../draft_look`, then `analyze.py look compare REF/look.json draft_look/look.json`,
or `--lighting REF_LOOK DRAFT_LOOK` on compare.py. Each lighting target is scored PASS / CLOSE / OFF.

Then look again: make a contact sheet of the draft and put it next to the reference sheet. Check the devices at full
size with `analyze.py frames`.

## Score each rebuilt device (`compare.py diff`)
After rendering a device, compare it with the reference moment:
```bash
python <skill_dir>/scripts/compare.py diff ref.mp4 --ref-from 83.0 --ref-to 87.0 build.mp4 --build-from 0 --box 120,820,900,160 --out work/<slug>/diff/lt1
```
- **How the frames are paired:** both videos are decoded at the reference size and fps. An auto offset (±0.5 s) pairs
  the frames, and the timing is measured without that offset.
- **Whole frame:** SSIM over the full picture and on a 4×4 grid, plus the motion windows (start / peak / mid / end
  errors in ms).
- **Inside `--box`:** ink precision / recall / F1, and ΔE of the ink and background colours.
- **Footage you are not rebuilding:** leave it out with `--hide-box`.

Default bars:

| Measure | Bar |
|---|---|
| Timing | ≤ 80 ms |
| Ink F1 | ≥ 0.85 |
| Worst-cell SSIM p5 (graphics) | ≥ 0.6 |
| ΔE | ≤ 8 |

Fix the `FIX FIRST` line, look at `worst.jpg` (ref | build | heat map) and `activity.png`, re-render, and repeat until
everything passes. Render the build at the reference fps, and keep the box tight on the element: moving footage inside
the box adds noise to the timing.

**When your content differs from the reference** (an original script, another subject), whole-frame scores are noise.
Use these instead:
- **Device mode:** `compare.py diff --mode device --box …` scores only the element.
  - It gives SSIM inside the box, ink F1, colour, and the element's 10/50/90 % motion curves.
  - The build is not shifted to match, so a timing error shows. `worst.jpg` zooms to the box.
  - Add `--curves-only` when the build's text differs from the reference's.
  - If the element rides a moving layer and leaves the box, match_diff warns and prints a box for the build. Rerun with
    `--follow` or that box.
- **Style mode:** `--mode style` compares two different videos by distributions only:
  - colour histogram, palette, brightness, saturation, contrast and warmth;
  - detail, grain and vignette;
  - text-line size and position;
  - cuts, shot length and motion.

  Use it to check a whole build against the channel. `compare.py stats` gives the same table on its own, for videos or
  folders of stills.
