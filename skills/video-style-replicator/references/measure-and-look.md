# Measure and look: the analysis tools in detail

Step 2 of SKILL.md. The scripts find *when* things happen; you still have to see *what* happens. Every claim in
STYLE.md comes from a number in `analysis.json` or from a frame you actually viewed.

## 1. Get the reference (for analysis only)

```bash
yt-dlp -f "bv*[vcodec^=avc1][height<=1080]+ba[ext=m4a]/b[vcodec^=avc1]/bv*[height<=1080]+ba" -S vcodec:h264 --merge-output-format mp4 \
  --write-info-json --write-auto-subs --sub-langs "en.*,orig" --convert-subs srt \
  -o "work/<slug>/ref/%(id)s.%(ext)s" "<URL>"
```

- H.264 (avc1) is forced: many ffmpeg / OpenCV builds cannot decode AV1, and the analysis then sees black frames. A long
  reference: add `--download-sections "*0-240"` to study the first 4 minutes (the hook + the body pace).
- These files are working material. They never appear in the output, and you never publish or redistribute them.
- A local file is best. Links are downloaded without cookies: TikTok, Vimeo and many YouTube videos work; YouTube
  sometimes asks to sign in. If the download fails (login, age, region, bot check), ask the user for the file. Never use
  cookies, accounts or proxies, and never try to get around a platform's access controls.

## 2. Measure

```bash
python <skill_dir>/scripts/analyze.py work/<slug>/ref/<id>.mp4 --out work/<slug>/analysis/<id> [--transcribe]
```

Output:
- `analysis.json`: `summary` (format, shot stats, cuts per minute, pacing curve, energy curve (motion inside the shots
  per second), frame cadence per shot (on ones / twos / threes, holds), shots that return to an earlier camera setup,
  camera-move mix, how each cut is carried (same set, anchor, blur, motion, or bare), reframes of the same set, black
  transitions by type, palette, brightness and saturation, face-on-screen ratio, loudness, silence, sound-effect spikes
  on cuts, words per minute) plus one record per shot.
- `shots.csv`: the same per-shot data, for sorting.
- `sheets/sheet_XX.jpg`: contact sheets with one keyframe per shot, labelled with shot number, time and length.
- `transcript.json` (with `--transcribe`): word timings, the hook (first 30 s) and speaking speed.

With several references, analyse each one, then:
```bash
python <skill_dir>/scripts/analyze.py merge work/<slug>/analysis/*/analysis.json --out work/<slug>/analysis/merged.json
```
It gives the mean and spread of each metric. A metric that is stable across videos is part of the style. One that
varies a lot belongs to the content. How to read the numbers: `reading-the-numbers.md`.

### On-screen text, from the pixels (`analyze.py text`, no OCR)

`cards VIDEO --out DIR [--transcript transcript.json]` finds the caption band by itself, or takes `--band 0.70,0.85`.
- **Per card:** start and end, ink box, line count, text height (% of the frame), text colour and highlight colour.
- **With a transcript:** the words on each card, and the card start minus the first word (ms).
- **Totals in `summary`:** cards per minute, durations, size and lead/lag.
- **Check `cards.jpg` before trusting it.** Card splits are the least reliable part, especially over moving text. A band
  marked "WEAK" holds labels, not captions.

`font VIDEO --at S --box x,y,w,h --text "EXACT WORDS"` renders those words in about 15 common Google Fonts and weights at
the measured height, then ranks them.
- A score above about 0.85, with a clear gap to the second font, is a match.
- Otherwise write "closest: X". Check `font_match.jpg`.

`boxes VIDEO --at S` lists every text block: size, text colour, background colour, and whether it sits on a box. Use it
for the device table.

## 3. Look (the part most people skip)

0. **Find where things happen first.**
   ```bash
   python <skill_dir>/scripts/analyze.py events REF.mp4 --out work/<slug>/analysis/<id>/events --analysis work/<slug>/analysis/<id>/analysis.json --strips 8
   ```
   - **What it marks:** it splits the frame into cells and cancels camera pans and zooms. Then it marks every cut,
     flash, appear, disappear, step (a card switching, a counter ticking, an icon popping), local motion and hold, each
     as a region with a box. Pops inside live footage are dropped as noise.
   - **Read `timeline.png` first.** It has one row per event kind and shows the rhythm at a glance, for example "camera
     move, card pop, counter tick, every 3.5 s".
   - **Then view `strips/w01…/strip.jpg`:** the top-ranked windows, with the region boxed in yellow.
   - **In `events.json`:** `patterns` lists the regions that change again and again (counters, label spots).
     `audio_hit` marks events within 2 frames of a strong audio onset. It only means sound effects are cued to events
     when the hit rate beats `chance_hit_rate`.

   **Study a drawn or map background as its own layer** with `analyze.py plate`:
   ```bash
   python <skill_dir>/scripts/analyze.py plate REF.mp4 --from S --to S --out plate.png --remove-text
   ```
   - View `plate_sheet.jpg`. Red areas in it are inpainted guesses, not the real set.
   - Use `--no-align` when overlays are fixed to the screen.
1. **View every contact sheet** with the Read tool on the jpgs. For each shot, label its type: stock b-roll, archival /
   real event, talking head, screen recording, still photo with a move, full-screen graphic, text card, map, chart, 3D
   render, AI-generated, or meme / reaction insert.
2. **Zoom in on devices.** For each recurring element (captions, lower thirds, zoom punches, transitions, highlight
   boxes, counters...), extract dense frames around 2-3 examples:
   ```bash
   python <skill_dir>/scripts/analyze.py frames work/<slug>/ref/<id>.mp4 --at 83.4 --span 1.2 --fps 12 --out work/<slug>/analysis/<id>/device_zoomflash
   ```
   That makes a numbered strip at 12 fps. From it, read the duration in frames, the easing, the direction, overshoot,
   blur and the colour. Use `device-catalog.md` as the checklist of what to look for.

   **Measure the motion instead of guessing it.**
   - **One element:** `python <skill_dir>/scripts/analyze.py motion REF.mp4 --from 13.2 --to 15.0 [--box x,y,w,h] --out DIR`.
     - It tracks the element (x, y, scale, opacity) against a background frame where the element is absent.
     - It fits each animation window with `analyze.py easing`, which gives lines like "scale 0.6->1.0 over 9 frames from frame
       412, back.out(1.4), overshoot 6 %".
     - Each fit gives a GSAP name and a CSS cubic-bezier. When the element overshoots, you also get spring stiffness and
       damping. Stepped animation is flagged "on twos".
     - View `strip.jpg` to check that the green box follows the element.
     - If the element stays on screen for the whole window, pass `--bg SECONDS`: a moment when it is absent.
     - It splits the window at hard cuts inside the box (`--cuts none` to switch off) and measures each piece on its own.
     - A move that runs through the whole window, such as a Ken Burns push on a still, is reported as a constant rate:
       `constant_rate.rate_pct_per_s`, `linear` or speeding up / slowing down, and R². Scale comes from feature tracking
       when the print is clipped by the box. Build these with GSAP `ease: "none"` at that %/s, not with an ease.
     - On a rotating sunburst or radial background, `--bg auto` finds the centre and the turn and takes the layer out
       before measuring; `--bg rotating` forces it.
   - **Type-on titles:** `python <skill_dir>/scripts/analyze.py text typeon REF.mp4 --start S --end S --box x,y,w,h [--text "…"] --out DIR`.
     - It gives the frame each letter appears on, chars/s and frames per letter, and whether text arrives per letter,
       per word or all at once.
     - Measure the reference and your build the same way and match chars/s. View `typeon.jpg`.
   - **2D characters:** `python <skill_dir>/scripts/analyze.py character FRAME.png --out DIR` (or `VIDEO --at S`, plus
     `--box` around one character).
     - It measures the outline width as seen (in px, and relative to face and head), the head/body ratio, eye width
       relative to the face, the palette, and flat / gradient / cel shading.
     - Check `characters.jpg`: yellow = face, cyan = eyes, green = figure.
     - Use a frame where the feet show; `cut_by_frame.bottom` flags a figure cut by the frame. Compare reference and
       build at the same framing.
   - **Camera move records (every kind of video):** `python <skill_dir>/scripts/analyze.py camera REF.mp4 --out DIR/camera --analysis DIR/analysis.json --words WORDS.json`,
     then `analyze.py camera summary DIR*/camera/camera_moves.json --out camera_style.json --md CAMERA.md` over all windows.
     - Per shot: the main move (push-in, pull-out, zoom-out reveal, pan, tilt, roll drift, 2.5D parallax, 3D orbit /
       dolly / crane, static) with speed (%/s or deg/s), active span and easing fitted on its 10 / 50 / 90 % points.
       Overlays: handheld drift and constant shake (px, Hz). Events: impact shake (px, Hz, decay), punch-in / punch-out,
       whip, focus pull, rack focus.
     - Each move and event carries its trigger: the cut, a sound hit, an element reveal or a word.
     - It separates camera motion from element motion (a card sliding over a still picture is not a camera move) and
       from cuts: a shake, flash, focus pull or whip is never a cut.
     - View `timeline.png` and `strips/*.jpg`: the red cross follows the tracked picture centre. Full guide:
       `camera-moves.md`.
   - **Camera path detail:** `python <skill_dir>/scripts/analyze.py path REF.mp4 --analysis DIR/analysis.json --out DIR/camera`.
     - Per shot, you get the zoom %, the pan as a % of the width, the rotation and the speed in %/s.
     - It also says whether the move is constant or eased, and whether it was already running at the cut.
     - Moving subjects are handled; `--ignore-centre 0.35` helps more. Cuts inside a shot are split.
     - Check `check/*.jpg`: a dark third panel means the measured move is right.
     - Moves flagged `parallax` (3D orbits) are approximate.
   - **Lighting (graphics, 3D and footage):** `python <skill_dir>/scripts/analyze.py look REF.mp4 --out DIR/look` writes
     `look.json` (with a `lighting` block) and `look.md`, the `## Lighting` section for STYLE.md.
     - It measures where the key light comes from and how steady it is, the key-to-fill ratio in stops, the falloff and
       any light pool on the background (a bright centre on a white tile room), shadow hardness and direction, the
       colour temperature of highlights and shadows, bloom, and the black and white levels.
     - `lighting.build` says how to rebuild it: a media-treatment grading payload for footage (never raw CSS filters on
       footage), soft-light key and pool overlays for 2D (`assets/light-rig.js`, `LightRig.overlay`), and a key / fill /
       rim rig for three.js (`LightRig.three`).
   - `analyze.py easing --values "..."` fits any curve you have measured yourself.

   Copy the numbers into STYLE.md and the HyperFrames timings.
3. **Fill the device table.** For each device: name, how often it appears (count it, don't guess), what triggers it (a
   keyword, every Nth sentence, a section change, a number), how it enters and leaves (in frames), the font, colours
   (hex sampled from frames), position, and how to rebuild it.
4. **Typography.** Name the closest free font (Google Fonts) and give size relative to frame height, weight, case,
   stroke / shadow, and the highlight colour of the active word.
   - **How `analyze.py text font` picks candidates** when you don't pass `--fonts`:
     - It first reads the ink: stroke contrast, serif feet and a probe render.
     - It then tries serif and slab faces (EB Garamond, Libre Caslon, Gelasio, Georgia, Playfair, Merriweather, Lora,
       Cormorant…) or sans and display faces (Arial / Liberation Sans, which is the libass default, Nunito, Oswald,
       Anton, Bebas Neue…).
   - **Slant:** it measures it. From about 6° it tries italic faces and a slanted upright ("oblique"); `--italic yes|no`
     overrides.
   - **Small text:** text under about 48 px tall is enlarged before measuring. Under ~20 px the top candidates are close,
     so pick by eye in `font_match.jpg`.
   - **Transcripts:** `--transcript` takes any whisper, analyze or subtitle JSON as is.
   - **Weight:** compression makes strokes look heavier, so check a suggested weight against the measured box width
     before trusting it.
5. **Sound bed.** `analyze.py sound WINDOW --out DIR --words WORDS` also measures the music or drone bed in the pauses of the
   voice (`music.bed`):
   - level in dBFS and in dB under the voice;
   - spectral centroid and share under 200 Hz;
   - tonal peaks and note onsets;
   - whether it ducks.

   `--words` takes any transcript as is; word timings give the truest pauses. `kind` is only a hint: listen to 2-3
   pauses before writing the bed into STYLE.md.
6. **Script shape** (from the transcript): the hook formula of the first 5-15 s, how sections are structured, the open
   loops, the CTA and the sentence length.
