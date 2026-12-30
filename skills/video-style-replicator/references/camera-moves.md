# Camera moves: measure, rebuild, verify

Open this when you measure the reference's camera, write a move by numbers, or zoom into a document or a screenshot.
`S="<skill_dir>/scripts"`, paths are relative to the job folder.

On the shot book route, moves are a few lines inside `draw(t)`; take the numbers and the zoom recipe from this page.
`assets/camera-rig.js` plays full records on route B and in hand-made compositions.

## 1. Measure

```bash
python "$S"/analyze.py camera REF.mp4 --out analysis/camera/<win> \
       --analysis analysis/<win>/analysis.json --words analysis/voice/words.json
python "$S"/analyze.py camera summary analysis/camera/*/camera_moves.json \
       --out analysis/camera_style.json --md analysis/CAMERA.md
```

- It runs at below-normal priority and decodes every frame. With many windows, `--fps 30 --no-strips` halves the time. Keep the strips for one or two windows, so you can check them by eye.
- `--words` takes `[{w, start, end}]`, `{"words": [...]}` or subtitle segments `[start, end, text]`. Use `--words-offset` when the window starts later in the source.
- 2D motion graphics, 3D renders, live footage and talking heads all go through the same command. Flat graphics with no texture hide pushes and focus pulls. A note in the shot record says so.

### What one shot record holds (`camera_moves.json` -> `shots[]`)

| field | meaning |
|---|---|
| `main.type` | `static`, `push_in`, `pull_out`, `zoom_out_reveal`, `pan`, `tilt`, `roll`, `parallax_2_5d`, `orbit_3d`, `dolly_3d`, `truck_3d`, `crane_3d` |
| `main.flow` | the tracked-point flow behind a 2.5D / 3D label: `kind` (flat, layered, 3d, too_slow), `res1` (what one flat transform leaves, share of the motion), `res2` (what two flat layers leave), `zoom_px` / `shift_px` |
| `main.rate_main`, `main.dir` | speed in % of the frame width a second (zoom: % a second; roll: degrees a second) and direction |
| `main.active`, `runs_from_cut`, `runs_to_end` | where the move runs inside the shot |
| `main.easing` | `mode` (constant, ease_in_out, ease_in, ease_out, snap_settle, overshoot), `pts` = the times (0..1) where the move reaches 10 / 50 / 90 %, and a GSAP name |
| `overlays[]` | `handheld` (slow wander) and `constant_shake`, each with `amp_px` (px of a 1920-wide frame) and `freq_hz` |
| `events[]` | `impact_shake` (amp_px, freq_hz, decay_s), `punch_in` / `punch_out` (total_pct, dur_s, or kind `cut` for a cut to a tighter framing), `whip` (dir, axis, dur_s, `dist` in frame widths, `streak` = blur length of the most blurred frame, joins_shots), `focus_pull` / `rack_focus` (dir, depth, dur_s) |
| `source_motion` | our build only (`--sources`): the stock clip's own motion (zoom, pan, roll), left out of the shot's numbers |
| `trigger` | on every move start and event: `cut`, `sfx_hit`, `reveal` (something appears while the camera holds), `word`, or `none`, with the gap in seconds |

`boundaries[]` lists every candidate with its kind, from `scripts/analyze.py changes` (the one detector that `analyze.py` and `compare.py diff` use too). Shot changes are `cut`, `reframe` (a punch-in by cut), `dissolve`, `whip_cut` and `flash_cut`. The candidates that are NOT shot changes are `whip`, `flash`, `shake`, `motion`, `pop_in`, `dim` and `fade`. `changes.json` in the output folder keeps them all; pass it back with `--changes` to skip the detection on a second run.

### How it keeps the camera, the elements and the cuts apart
- **Camera vs element.** The camera is the transform shared by most of the picture (ORB + RANSAC, with features spread over a grid so big text cannot win). Every event and main move is then checked on a high-passed 4×6 grid: does the transform explain the cells better than "nothing moved"? A card that slides or scales over a still background is element motion, not camera.
- **Shake vs cut.** A candidate is a cut only when the last frame before it and the first frame after it share no geometry. A shake, a flash (the low frequencies stay), a focus pull, a whip or a card sliding in is not a cut. Because only the two ends decide, a cut hidden inside a whip or a flash is never merged into it. A long run of change is walked in short steps: a fast pan with words popping over it holds the same picture at every step, so it is not a cut. A dip to black or white counts once, where the old picture leaves, and only when the picture after the blank is a new one. A blurred zoom into a part of the same picture is a zoom whip, not a cut. `summary.pace` gives cuts per minute, per kind, and by segment type.
- **2D, 2.5D or 3D.** Points are tracked across the move. If one flat similarity explains them, the move is 2D (push, pan, tilt). If two flat layers explain them, it is `parallax_2_5d`. If neither does (the speed changes smoothly with depth), it is 3D: `dolly_3d` when the zoom part is larger than the sideways part, `crane_3d` when the flow is mostly vertical, `orbit_3d` when things move both ways sideways, and `truck_3d` when everything slides one way with near things faster. Moves too slow to read (under 1.5 px between the sampled frames at 320 px) keep their 2D label. A zoom of 60 % or more that keeps its detail sharp is a forward `dolly_3d`: a 2D zoom that deep would soften the picture. When the active part of the move ends on a flat wall, the 2D/3D test also looks at the whole shot. A snap zoom only counts as a punch-in when it is four times the shot's own zoom speed and calm on at least one side, so a fast 3D dolly is not read as a string of punch-ins.
- **Roll vs element.** A roll must turn one way, with the tracked features spread over the frame. A rotation that goes back and forth, or that rests on one small object (a cube turning on a flat backdrop), is not a roll. On such a low-texture picture, impact shakes are found by phase correlation with the moving element masked out. Their timing holds; their size reads low.
- **Element over a held ground.** A photo card that slides in over a dark or flat background leaves most of the textured cells unchanged. Then the motion is element motion, even when the card is the only thing with features. On a dark, busy ground (grain, dust, a faint grid) fewer cells hold still, so a share of 0.3 is enough when the features that do follow the move sit on one small object, or when there are too few features to carry a camera move at all. In-shot whips must travel at least a tenth of the frame and pass the same camera test; whip bursts closer than 0.3 s are one whip.
- **Shake vs wander.** An impact shake must oscillate (at least 3 Hz and 1.5 cycles) and decay. A slow drift of a few px at about 1 Hz is handheld.
- **Blurred runs** (whips, zoom whips into a flash, defocus) are found from the sharpness first, and the tracker is not trusted inside them.

### Check by eye
Open `timeline.png`, then `strips/*.jpg`. Each strip shows the frames of one event or main move. A red cross marks where the tracked picture centre went, and a small orange cross marks the frame centre. A push keeps the cross still while the picture grows. A pan moves the cross. On a shake the cross wobbles. If a strip shows a card moving over a still picture, the record is wrong: note it in STYLE.md and leave it out.

## 2. Write it into STYLE.md

`CAMERA.md` (written by `summary --md`) is the `## Camera` section. Paste it into STYLE.md, then read it against the strips. It holds:
- **the move mix**: the share of each main move, and the static share;
- **numbers per type**: median speed with p10 / p90, the usual easing, and how often the move runs from the cut;
- **overlays**: handheld and constant shake, with px, Hz and the share of shots;
- **events**: rate per minute, typical numbers, which trigger they sit on, and the chance that a trigger of that kind carries one. For example: "impact shake 23 px / 4 Hz / 0.48 s decay, 100 % on a word, 1 % of words carry one".
- **rules**, written as instructions: "push-in at 4.6 %/s, constant, from the cut", or "punch-in +28 % in 0.12 s on a sound hit".

## 3. Plan

Each shot in `plan.json` gets a `move` field with the full record (`main`, `overlays`, `events`), in the same units. When a new shot has no direct counterpart in the reference, draw it from the measured distribution:

```bash
python "$S"/analyze.py camera plan build/plan.json --style analysis/camera_style.json \
       --out build/plan_moves.json --seed 7
```

- A plan shot whose `move` is a word (`zoom_in`, `pan_left`, `hold` ...) keeps that type and gets the measured numbers. A shot with a full record is left alone. Other shots draw a type from the move mix.
- Events go on the planned triggers of the same kind (the shot's cut, the `sfx` cue times, the `triggers` list), each with the measured chance for that trigger. A style that shakes on 30 % of its sound hits gets a shake on about 30 % of yours.
- Read the result and fix it by hand where the story needs it. The draw is a starting point.

## 4. Build: `assets/camera-rig.js` (HyperFrames + GSAP, and Three.js)

Copy the rig into the project's `assets/`, load it after GSAP, and make one call per shot:

```js
CameraRig.add(tl, {
  start: 9.20, dur: 2.60, fps: 60, seed: 3,
  move: plan.shots[4].move,                         // the record from plan.json
  layers: [{ el: "#s04w", parts: ["main", "shake"] },   // the picture wrapper: moves and shakes
           { el: "#s04txt", parts: ["shake"] }],        // text over it: shakes with the lens, never pushed
  media: "#s04v",                                   // the <video>/<img>: whip blur and focus pulls
  safe: [{ x: 560, y: 430, w: 800, h: 200 }],       // boxes that must stay title-safe (text, the subject)
});
```

- **Deterministic.** The rig uses no timers, no `Math.random` (a seeded PRNG), and no onUpdate. Each layer gets a chain of `fromTo` samples (ease `none`) at the render fps, so every frame is a function of timeline time. HyperFrames seeks with events suppressed, so onUpdate-driven cameras freeze in renders.
- **Wrappers, not the media.** Put the move on a wrapper `<div>` around the video or picture. GSAP `x` / `y` / `scale` on an element that has its own tweens would fight them. Text gets `parts: ["shake"]` on its own wrapper, so it shakes with the lens but is never pushed out of frame.
- **Cover.** A moved picture is scaled just enough that its edge never shows (`cover`, on by default for `main` layers). Vertical moves are expensive on 16:9: a tilt of 10 % of the width needs about 1.35× cover. Keep tilts at the low end of the measured range unless the source picture is taller than the frame. Whip frames are blurred, so the cover scale is raised on those frames only.
- **Safe area.** Give `safe` boxes for text and key subjects on a `main` layer. The rig scales the whole move down until they stay inside the title-safe margin, and notes it in `CameraRig.report`.
- **Whips.** Set `dist` from the reference's measured `whip.dist` (a whip of a tenth of the frame reads as a nudge) and `blur` from its streak; `analyze.py camera plan` does both and gives every whip an `sfx` slot. Fill that slot with a real recorded whoosh (a CC0 or licensed library), peaking on the fastest frame. Never synthesize it. The media treatment blur is round, while a real whip smears along one axis. Keep the blur short (two or three frames) so the difference does not show.
- **Blur goes through the media treatment, not CSS filters.** Whip blur and focus pulls animate `--hf-color-grading-blur` (0..1) on the media element. That element needs a grading payload: run `npx hyperframes media-treatment --selector "#s04v" --grading '{"effects":{"blur":0.01}}' --apply`, or write the same `data-color-grading` attribute from your builder. Add `style="--hf-color-grading-blur:0"` on the element. Do not set it at frame zero. Blur of 0.8 is a full defocus. The payload can arrive about 1 s after a cut, so check the effect's first frames on a strip, and bake the blur into the clip with ffmpeg if it lags. Grades, vignettes and grain are never per-clip: they are applied in post to the joined film.
- **Parallax.** Give 2.5D cut-out layers a `depth` (1 = the main plane, 0.5 = moves half as much).
- **Three.js.** Use the same records on a perspective camera: `const rig = CameraRig.three(move, {dur, seed, fov, aspect})`. Then, in the `hf-seek` render: set the base pose, then call `rig.apply(camera, tLocal, target)`. A push dollies toward the target. Pan, tilt, roll and shakes turn the camera. `orbit_3d` / `crane_3d` move it around the target, and `truck_3d` slides it sideways with its target.
- Events can use `at` (timeline time) instead of `t` (seconds from the shot start).
- Tested with HyperFrames 0.8.162 and GSAP 3.14.2. Pin those versions in the project, so a CLI update cannot change how the media treatment or the seek works under you.

## Through an opening, in one curve (`scenekit.py`)

Flying through a letter, a ring or a window with two keys (one that stops in front of it, one that goes on) is a stutter: `motion_check.py` reports `camera-stop`.
Write one curve for the whole way as close `lin` keys. The side move is over before half of the way, the way in goes on, then it glides:

```python
E = lambda u: u * u * (3 - 2 * u); n = round(d * 30)           # from (x0, y0, z0) at t0, d seconds, through the opening at (ox, oy, oz)
for k in range(n + 1):
    u = k / n; c = E(min(1, u / .46))                          # on the centre of the opening long before it passes
    s.cam(t0 + u * d, x=x0 + (ox - x0) * c, y=y0 + (oy - y0) * c, z=z0 + (z1 - z0) * E(u), ease='lin')
s.cam(t0 + d + 2, z=z1 - 60, ease='lin')                       # it keeps gliding
```

The lens is at `z + 1600 / s`: take `z1` so that it ends well behind `oz`. What the camera passes (the ring, the letter) fades out just before it is wider than the frame.

## 5. Verify

First the quick look, on every test clip and on the film: `python "$S"/lib/camera_pace.py REF.mp4 --ours DRAFT.mp4 --out review/camera`, a minute and a half for three minutes of film, up to five while other jobs fill the computer.
It compares speed in the middle of a shot, speed on its first and last picture, size change, near things against far ones and the share of shots that hardly move, and says what to type where ours is off.
Copying the KIND of a move is not enough: the same push at a third of the speed looks dead. The commands below then say which move is wrong.

```bash
python "$S"/analyze.py camera DRAFT.mp4 --out analysis/draft_camera --words ... \
       --sources build/index.html      # our build: score only the camera WE add
python "$S"/analyze.py camera compare analysis/camera_style.json analysis/draft_camera/camera_moves.json
python "$S"/compare.py REF/merged.json DRAFT/analysis.json --camera analysis/camera_style.json analysis/draft_camera/camera_moves.json
python "$S"/compare.py diff REF.mp4 --ref-from 0 --ref-to 47 DRAFT.mp4 --mode style --camera --out DIR
```

`--sources` takes the HyperFrames `index.html` (every `<video>` with `data-start`, `data-duration`, `data-media-start`) or a JSON list `[{start, dur, src, media_start}]`. For each shot on a placed clip, the camera is measured as the clip's placement in the render: the source frame is fitted onto the render frame, frame by frame. The clip's own motion (a stock pan, a walk, a 3D render's dolly) is in both, so it drops out, and text over the render does not pull the fit. The clip's own motion is still reported per shot in `source_motion`. On a reference there is no source to subtract: a whole-frame zoom added on top of handheld footage shows as the main move, and the handheld as the overlay.

The scores cover:
- the move mix;
- speed per type;
- easing;
- handheld and shake amplitude and frequency;
- impact shakes, punch-ins, whips and focus pulls per minute, with their numbers (whips: distance, blur streak, length);
- pace: shot changes per minute for the documentary stretches and for the montage beats ([comparing](comparing.md));
- trigger alignment: the share of events on cuts, sound hits, reveals and words.

Each is reported PASS / CLOSE / OFF, with tolerances widened by the reference's spread across windows. Then watch a side-by-side clip: the numbers do not see taste.

## Limits
- On a reference, real camera motion inside stock footage is camera motion: the measure counts it. On our build, pass `--sources` so only the camera we add is scored. A stock clip that already pans 20 %/s needs no extra pan from the rig.
- The placement fit needs features on the clip. On a clip that is mostly blur or black, it falls back to the render's own motion, and the shot's `source_motion.note` says so.
- A 3D move is labelled from the flow pattern, so it is approximate. A dolly and a slow push differ only by parallax, and on a flat or far scene there is none to see.
- Impact shakes on a low-texture picture read too small (phase correlation on soft gradients): trust their time, not their size.
- Flat, textureless graphics hide pushes and focus pulls.
- Shakes faster than half the frame rate cannot be measured.
- Content animated on twos or threes makes frame differences come in bursts. The cut finder compares only the frames that change, but read its cut counts with care.

## Zooming into a picture (a document, a screenshot, a thumbnail) and back out

A punch-in that looks jerky almost always interpolates the scale linearly or moves the centre on its own curve.
This recipe reads smooth (3x in 1.6 s at 30 fps):
- **Scale in log space**: `sc = exp(lerp(ln sWide, ln sClose, k))`. A linear scale races at the start and crawls at the end.
- **Move the TARGET, not the centre**: pick the point to zoom on (the passage, the face, the button), put it where it
  sits on screen in the wide framing and where it must end (usually the frame centre), and move it in a straight line
  between the two with the SAME `k`. Draw everything as `X(v) = sx + (v - P.x) * sc`. The picture then grows around
  the target with no swing or arc.
- **One ease for both**, in-out (cubic or the reference's measured curve), 1.2-1.8 s for 2-3x. Zoom out: the same
  curve backwards, usually a little faster.
- **A constant slow push under everything** (2-3 % over the shot): the camera never stops dead at the end of the ease.
- Annotations (box, marker, arrow) attach to page coordinates through `X()` / `Y()` so they stay locked to the words,
  and appear only once the zoom has landed; they fade before the zoom out.
- Use a source at least as sharp as the closest framing (a PDF page at 5x, a 2x page capture): never upscale.

### Vary the moves

A film where every picture zooms in is tiring. Take the move mix from the reference
(`analyze.py camera plan` draws it) and vary it; when a shot has no counterpart, pick from these clean moves:
- hold still (with the slow constant push only), let the annotation do the work;
- a cut to a closer framing instead of an animated zoom (punch-in on the cut);
- a slide / scroll along a document or a page (`capture page --full`), constant speed, eased only at the ends;
- a pull-out reveal (the detail first, then the whole page or screen);
- a tilt into 3D for screenshots and cards (`screenshots_3d`), parallax between cut-out layers.
Avoid the same move on two shots in a row, and keep animated zooms to about 1 shot in 3 unless the reference does more.

**Slow moves stutter on live text.** A push slower than about 0.15 %/frame (or a pan under 1 px/frame) drawn as live
text / vector re-rendered every frame snaps to the pixel grid: on screen it stops and goes. Either draw the picture
once into a bitmap (an image, an offscreen canvas, a captured page) and move the bitmap, or make the move fast enough,
or hold still. `qa_gate.py motion-scan` flags it as `creep_jitter` (measured: the stuttering document push 0.18, the
bitmap version 0.00).
