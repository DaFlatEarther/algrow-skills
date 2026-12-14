# Reaping a channel's style (faceless channels and documentaries)

A style is what repeats across a channel's videos. One video mixes the style with its subject. So study several videos, measure what comes back in most of them, look at every montage, then rebuild one device at a time in HyperFrames.

**Two passes.** The windows (about 19 min at 720p+) measure the pace and give sharp frames to zoom on. They are NOT the extraction: a device used twice a video, a transition that lasts 0.4 s or a screen effect between shots is easily missed in 19 minutes, and the detector steps keep only shot looks seen in 3 of 6 videos. The **sweep** (10 whole videos at 360p, about 2 hours of footage for a channel of 5-15 min videos) and the **inventory** (every shot and every event inside shots, in numbered groups) are the extraction, and `run.py` does not let a job past them until every recurring group (in >= 40 % of the swept videos and >= 10 times) is labelled and every catalogue category answered. Rarer groups stay listed in LABELS.md; the category checklist is what catches a rare device.

## The chain for a faceless documentary channel

```bash
S=<skill_dir>/scripts; R=work/<slug>/reap
python $S/analyze.py channel pick  "https://www.youtube.com/@channel" --out $R --n 6 [--seed VIDEO_URL]
python $S/analyze.py channel fetch --out $R --audio            # windows only, byte ranges, no cookies (--no-subs: whisper on the windows instead)
python $S/analyze.py channel sweep --out $R --plan-only         # the exhaustive pass: videos, minutes, MB, requests, free disk
python $S/analyze.py channel sweep --out $R                     # 3 most watched + picks + bench, 10 videos WHOLE at 360p + sound + subs
python $S/analyze.py channel analyze --out $R                  # 1. analyze.py per window -> merged.json (compare.py needs it)
python $S/analyze.py channel devices --out $R                  # 2. -> $R/style_report.json, REPORT.md (analyze.py pack init needs it)
python $S/analyze.py channel style --out $R                    # 3. -> $R/style/CHANNEL_STYLE.md, dev_*.jpg, captions.jpg, fixed_*.jpg, palette.png, look.jpg, sheets/
python $S/analyze.py sound $R/windows/<id>_0.mp4 --out $R/sound/<id> --words $R/subs/<id>.json
python $S/analyze.py channel inventory --out $R                 # every moment, grouped: inventory/INDEX_*.jpg, groups/, categories/, LABELS.md, CATEGORIES.md
#   label EVERY group in inventory/LABELS.md, answer EVERY category in inventory/CATEGORIES.md (run.py checks both)
python $S/analyze.py channel clip --out $R VIDEO_ID@4:12 --dur 8   # 720p+ clip of a moment the windows missed (zoom, font, motion)
# look, zoom, write the breakdown
python $S/analyze.py seq  $R v1_w1 title:12.0:3.5 --out $R/style/seq
python $S/analyze.py zoom $R v1_w1 13.2 --out $R/style/zoom
python $S/analyze.py motion $R/windows/<id>_0.mp4 --from 12.0 --to 15.5 --out $R/style/motion/title
python $S/analyze.py text font $R/windows/<id>_0.mp4 --at 13.2 --box ... --text "..." --out $R/style/font/title
# build, preview, check
python $S/analyze.py pack init $R --out work/<slug>/style       # + camera.json, sfx_map.json, type_roles from the labels
python $S/analyze.py pack sync work/<slug>/style --reap $R      # devices labelled after init (never rewrites a composition)
python $S/analyze.py clips $R v2_w2 calm:20:6 --out work/<slug>/preview_clips      # local demo only
npx hyperframes render work/<slug>/style/pack -o work/<slug>/style/pack/renders/reel.mp4
python $S/analyze.py reel work/<slug>/style/pack/renders/reel.mp4 --out work/<slug>/style/reel_sheet.jpg
python $S/analyze.py done work/<slug>/style --reap $R          # or --snapshots DIR when the reel renders later on the render host
```
`analyze.py pack init` runs `analyze` and `devices` itself when `style_report.json` is missing. It templates the devices step's devices, channel_style's style devices it did not list, the caption band (C01) and the screen-fixed elements (F01...). Never the base layer, the bug or the intro.

One reference file instead of a channel: `analyze.py channel local FILE [FILE ...] --out $R` cuts the same windows from files on disk (`--whole` keeps a short file whole). Then `style` as above. With one video every device is "single": nothing is checked across videos.

Order matters: `analyze.py pack init` needs `style_report.json` from `devices`, which needs `analyze`. If it is missing, init runs `analyze` (only when `analysis/` is empty) and `devices` itself. `style` run after `devices` lists the devices step's findings next to its own and flags what it missed. (`analyze.py channel all URL --out ...` runs every step.)

## What each step does

1. **pick** keeps the N videos that did best for their age (views / the median of the 10 uploads around them). It skips the newest 2, lives, trailers, compilations and second parts of one series. It never pads with flops: below x0.5 it says "only K". The next 6 go to a bench that replaces a members-only or private pick. It prints a `[plan]` line: footage, MB and YouTube requests (about 26 for 3 videos, 60-120 for 6). `--kind short` picks Shorts.
2. **fetch** downloads only windows (about 19 min in all, fewer seconds a video as N grows; byte ranges, no cookies), the subtitles, the page facts (`meta/<id>.json`: chapters, date, uploader) and with `--audio` the sound of each window. Title, subtitles and audio track are the video's ORIGINAL language (YouTube serves translations and dubs to a viewer abroad). A subtitle 429 rests only the subtitles for an hour: the windows keep downloading, and with `--audio` faster-whisper writes `subs/<id>.json` and `words/<window>.json` from the windows' own sound. `--no-subs` skips YouTube's subtitles from the start; `analyze.py channel words` transcribes later.
3. **style** (`lib/channel_style.py`) writes `style/CHANNEL_STYLE.md`: new scene every X s against something new every Y s (cuts vs pop-ins and dims), how the pictures are made (camera footage / flat 2D vector / 3D render, from grain and flat fills), documentary device labels (maps, framed prints, charts, cards, each look clustered inside its label), a persistent caption band (position, fill and outline colour read on the letters), screen-fixed elements (bug, pill, gauge: `fixed_<i>.jpg`), text that appears (by colour, size and background, whatever the words), overlays and the channel bug, device classes (style / label only / occasional / one-off / base layer), card background and accents, grade (`analyze.py look`: haze, tints, vignette, depth of field) and structure (graphic share per part, graphic every X s, chapters). Plus `dev_<k>.jpg` (one row per video), `palette.png`, `look.jpg` and labelled `sheets/`.
4. **analyze + devices** (`analyze.py` and `lib/style_devices.py` per window): shot kinds with SigLIP, OCR text on footage, `REPORT.md`, `devices/Dxx.jpg`, `merged.json` for `compare.py`. analyze.py splits pop-ins (an element appears on a held picture) from cuts, leaves dark text cards out of the black transitions (`dark_cards`), and measures each whole shot's camera path: `camera_path` = push / pull / pan / hold share and push speed in % a second (a slow push reads "static" in a 0.2 s sample).
5. **Look before you trust.** View every sheet and montage. Then zoom: `analyze.py seq REAP v1_w1 name:start:dur` (4 fps strips: entrance, hold, exit) and `analyze.py zoom REAP v1_w1 t` (full-size frame), `analyze.py motion` and `analyze.py text` for exact curves and fonts. Read the subtitles around each example for its **trigger**. Sound: `analyze.py sound WINDOW --words reap/subs/<id>.json` (effects per minute by kind, share on cuts, music bed under the voice). Write `style/BREAKDOWN.md` by eye.
6. **`analyze.py pack init`** writes the style as code: `style.json`, `STYLE.md` pre-filled with the measured numbers, `pack/` a HyperFrames project with `theme.css` and one sub-composition per device, each a placeholder to **rewrite** until it looks like `ref/<id>.jpg`, and `pack/index.html`, a demo reel of every device.
7. **Preview:** `analyze.py clips` cuts clean reference stretches for a LOCAL demo reel only (checked for text and cuts). Render the reel, `analyze.py reel RENDER --out reel_sheet.jpg`, `analyze.py pack sheet` per device, `analyze.py pair REF RENDER` for a whole sample (RENDER may be a folder of snapshot stills, time in the file name, `--at-times` pairs by time). Fix the biggest difference. Two rounds, then report what is left.
8. **Done gate:** `analyze.py done work/<slug>/style --reap work/<slug>/reap` fails while a placeholder or TODO is left, a file names the reference channel or points at reference media, or no preview was rendered. When rendering happens later on a render host, `--snapshots DIR` (at least one still per device template) stands in for the render.
9. **New videos in this style:** plan the shots with the pace and mix of `style.json`, use the device templates where their triggers appear, footage elsewhere (sourcing, SKILL.md step 5), and build in HyperFrames.

3D-rendered and talking-head channels are measured the same way, but their devices need a 3D or avatar pipeline (T3 in `feasibility.md`).

## The sweep and the inventory (the exhaustive pass)

- **Sweep** (`channel sweep`): the 3 most watched videos (raw views), then the picks (best for their age), then the bench, up to `--sweep-n` (10). Two parts of one series count once. Each video WHOLE (`--cover 1`, at most 40 min a video; below 1, even spans from the first to the last second) as 360p H.264 (`--height`, 480 at most) with its sound and subtitles. Cost: about 7 API requests a video (lookup, subtitles) + 8 MB byte ranges (a 10-min video at 360p is about 25 MB, 3-4 ranges). It runs through yt_fast's pacer and budgets like every other fetch, checks the free disk first (`--min-free-gb`, 1.5) and stops at the first bot check or 429 (`sweep.json` says why; run it again in about an hour: finished videos are kept). Files on disk: `channel sweep --out $R FILE...` (nothing copied).
- **Inventory** (`channel inventory`, a few minutes per hour of footage at below-normal priority): 10 frames a second at 320x180. Items:
  - `shot` every shot, with its camera move and whether it carries an RGB split / stripes;
  - `transition` a change of picture over 2+ frames (dissolve, wipe, tear, whip, slide, glitch cut, through black / white);
  - `pop` something appears on / leaves the same picture (yellow box on the last frame of the strip);
  - `tick` one region changing again and again while the rest holds: counters, typing, graphs drawing, progress bars;
  - `anim` a region animating for a while (slides, builds, highlight sweeps, a UI element moving);
  - `burst` a short change back to the same picture (flash, glitch, shake, blink);
  - `fx` a screen effect over 2+ frames: RGB split (red / blue edges shifted in some part of the frame), scanlines across the whole width, static noise;
  - `move` the camera move of a shot by kind and speed (push / pull slow-medium-fast, pan, tilt / scroll, rotate, shake);
  - `sound` effects from `analyze.py sound` (booms, whooshes / risers), grouped by kind and by what they land on.
- **Groups**: shots and events by look (SigLIP, per family), moves by kind and speed, sounds by kind x landing. A group of one goes into a RARE bucket (`R###`) of its family and nearest category: nothing is dropped, each rare item has its own number on the sheet. Frequency (count, videos, per minute) is printed on every line; it is an attribute, never a filter.
- **Look**: every `INDEX_NN.jpg` (one tile per group), then every `groups/<id>.jpg` (strips of frames, each tile `VIDEO_ID@MM:SS`), then `categories/<key>.jpg` (what a picture model ranks highest per catalogue category: it is a hint, wrong both ways). For any item you need sharp, `channel clip VIDEO_ID@MM:SS`.
- **Label** every line of `inventory/LABELS.md` after `->`: `device ID` (new or an id the pack has: D03, S01, C01), `preset ID` (camera groups), `sfx ID` (sound groups), `base: why`, `one-off: why`, `same as G012`; a rare bucket may mix: `#3 device bar-chart; #7 one-off: a sponsor's logo; rest base: stock city footage`. Over-split groups are normal: `same as` joins them. Re-running the inventory keeps labels of groups whose members stayed together.
- **Answer** every category of `inventory/CATEGORIES.md` (the list in `device-catalog.md`): `yes | VIDEO_ID@MM:SS, ... | device ID` (camera: `preset ID`, typography: `role NAME`, sound: `sfx ID`) or `no | what you looked at`. Example times must lie in what the sweep studied; every named output must exist: labelled device with a composition, a preset in `style/camera.json`, a role in `style.json type_roles` with `--font-<role>` in `theme.css`, an sfx id in `style/sfx_map.json` (which also needs its `music_bed`).
- Then `pack init` (or `pack sync` on an existing pack) templates every labelled device and writes the camera / sfx / type stubs with the measured numbers; their TODOs block `run.py` until filled.

## What to look at, in order

0. The inventory (above): it is the complete list; the steps below explain the measured style.
1. `style/CHANNEL_STYLE.md`. It is a draft from a detector. Your eyes decide.
2. Every `style/sheets/vN_wK_NN.jpg`. Each tile shows its time and the events in its slot: `C` cut, `p` pop-in, `d` dim, `m` a change the scene detector missed.
3. `style/captions.jpg` (the caption band, when there is one) and every `style/fixed_<i>.jpg` (a bug, pill or gauge at one place of the screen).
4. Every `style/dev_<k>.jpg`. One row per video. A real device looks the same in every row. A pink box marks the text or overlay that was found.
5. `style/palette.png` and `style/look.jpg`: colours, card background, accents, shadow and highlight tints.
6. Then zoom: `analyze.py seq` (4 frames a second: entrance, hold, exit) and `zoom` (full-size frame: font, colour, size, position) on the times the report lists. For exact curves use `analyze.py motion`; for fonts and caption timing use `analyze.py text`.

## Reading CHANNEL_STYLE.md

- **New scene every X s** = the median shot between hard cuts. That is the shot length to plan with.
- **How the pictures are made**: camera footage (grain), flat 2D vector (few flat fills, uniform outlines) or a 3D render (clean shading, no grain). Over 60 % 2D or 3D means the drawings / renders ARE the footage: templates rebuild cards and overlays, the scenes need a 2D or 3D pipeline.
- **Captions** section: a caption band on most frames is the always-on subtitles; copy its y, line height, fill and outline colours. **Screen-fixed elements**: a pill, gauge or frame at one place of the screen is a device (template it); the same pixels in a corner every time is the bug (never copy).
- **The devices step next to this list**: each `Dxx` / `Txx` of REPORT.md is matched to a `dev_<k>` here or flagged "missed by channel_style": open its `devices/Dxx.jpg` before you decide.
- **Something new every Y s** = cuts plus pop-ins and dims. Faceless documentaries often cut slowly but add a label, an arrow or a line of text every few seconds. Copy both numbers.
- Scene detections less than 0.5 s apart are one event. An animated arrow can fire the detector 22 times in 2.4 s.
- A **pop-in** keeps the same picture and adds or removes something. A **dim** is the same picture made darker or brighter. Neither is a cut.
- A **shot** is judged as a whole. A card that builds up is one shot, represented by its finished state. A near-empty page that then fills is that shot's entry, not a device.
- Device classes:
  - **style**: the same look in at least `need` videos (3 of 6, 3 of 10, 5 of 15, 9 of 30). Build these.
  - **text**: letters that appear, matched by colour, size and background whatever the words. Build these too.
  - **label only**: only the model's label repeats, the rows share no look. Check the montage before building.
  - **occasional**: in 2 videos, under the bar. Build only if it fits.
  - **one-off**: one video. Not the style.
  - **base layer**: the channel's everyday picture (for example its map style on 40 % of the graphic time). It is the footage. No template.
- **Channel intro**: a look seen only in the first 15 s of each video is the channel's logo sting. Never copy it.
- **Sponsor reads** are found in the subtitles (sponsor words, or a hole of 40 s or more in the channel's own subtitles early on). Their shots are left out of every number. Check them on the sheets.
- **Channel bug / watermark**: a small box in a corner on more than 30 % of the footage frames. Never copy it.
- **Card background differs between videos**: pick one with the user. Never average two backgrounds.
- **Text accent** is the theme accent candidate. A fill accent can be one video's map colour.
- **Grade** (from `analyze.py look`): blacks (p05) and haze (p02, lifted blacks), mid (p50), highlights (p95), shadow and highlight tints, practical light colour, vignette, depth of field. `grade_hint` gives a starting CSS filter. Judge it by eye.
- **Structure**: graphic time per window (opening, middle, ending), how often a graphic comes, the longest footage run, back-to-back graphics, where the first graphic lands, chapters, what the video ends on.

## Build the style in HyperFrames, one device at a time

- Write `style/BREAKDOWN.md` by eye before any template: rhythm, palette, type, and every kept device with its trigger, entrance, hold and exit in frames.
- One composition per kept device. Name its ids with a prefix of the style (`<style>-<device>`), so two styles never clash.
- Footage inside a card is its own timed clip element (`class="clip"` with `data-start`, `data-duration`, `data-track-index`), not a background image.
- Type letters word by word: one inline-block span per word, a span per letter inside. Text still wraps.
- Counter values are numbers, not strings with units. The unit is its own element.
- Every exit to opacity 0 gets a hard kill right after it: `tl.set(sel, {opacity: 0}, end)`. A renderer that seeks out of order can otherwise land on a half-faded element.
- Keep each timeline a pure function of time: no `Math.random`, no `Date`, no `requestAnimationFrame`.
- Palette and fonts live in `theme.css` as variables. Change a colour in one place.
- Never copy the reference channel's name, logo, watermark, intro, music, footage, characters or script: the finished EDIT is the style, not material. This rule is about the reference video, not about the new video's subject: the subject's own real thumbnails, pages, posts, documents and footage are sourced and credited (step 5). The style's name is the user's own.

## Preview and finish

- `analyze.py clips` cuts clean stretches of the reference to sit under the templates in a local demo reel. Each clip is checked for text and for cuts inside it. These clips never go into a delivered or published video, and never ship with a style pack. `done` fails if the pack points at them.
- Render the demo reel, make its reel sheet and look at it. Then compare stills with `analyze.py pack sheet` and a whole sample with `analyze.py pair`. Fix the biggest difference. Stop after 2 rounds and list what is still different.
- `analyze.py done` is the last gate: every placeholder rewritten, no TODO, no channel name, no reference media, hard kills on exits, a rendered preview.

## Pitfalls that cost hours

- AV1 downloads decode 5 to 8 times slower, and some ffmpeg / OpenCV builds read them as black. Fetch H.264 (the scripts do).
- Real news or archive clips inside a reference pull up its measured brightness and pace. Set the grade and the pacing by eye on the shots you will rebuild.
- SigLIP mixes up polarity: a white card can be read as "white text on black". The script corrects it with the frame's brightness. Still check.
- Device names are a model's guess. Judge every device on its montage and the sheets.
- On a drawn (cartoon) channel the drawings are the footage. Text devices there can be a moving mouth or hand: keep one only when its montage shows real words.
- A software tutorial or screen recording is not an edited video. Ask for a channel of finished videos.
- A looks-alike title template ("The History of X") is not a series. Two parts of one series count as one video.
- The flat channel list has no dates. The outlier score compares a video with the 10 uploads around it, so a growing channel does not favour its recent videos.
- The YouTube block can show up late: about 1200 requests in 27 min passed once, then the IP was flagged about an hour later. A reap of 6 videos is about 60 to 120 requests; a sweep of 10-12 whole videos about 150 (half of them 8 MB byte ranges, which have their own budget). Run one reap at a time. After a bot check, wait about an hour.
- Low disk: the sweep refuses to start when it would leave less than `--min-free-gb` free; `--cover 0.5` halves it (spans still spread over each whole video). Delete `sweep/` once the pack is done: the inventory keeps its own frames.
- `ffmpeg -vf fps=1/N` gives the frame nearest each slot. Read times from the tile labels, not by counting.
- Never put more than about 70 video clips in one HyperFrames composition: frame extraction fails. Split long edits into parts of about 18 clips (about 40 s each), with clips re-encoded with closed GOPs.
- Final check of every render: `ffmpeg -i out.mp4 -vf "blackdetect=d=0.05:pix_th=0.06,freezedetect=n=0.003:d=2.5" -an -f null -` must report nothing you did not plan. Source clips often have 0.3 s black flashes at their own cuts.
- Cut b-roll from the body of a source video, never its first seconds (intros and presenters live there), and never across one of its cuts or dissolves.

- Call ffmpeg with `-nostdin` from scripts. Without it ffmpeg can wait on the console forever in a background shell (the scripts do this).
- Map-animation channels barely trigger scene detection: one map can run 60 s with labels and portraits popping in. Read "lines of text appearing / min" and the sheets, not only the cut rate.

## Speed rules

- Look at each sheet once. Write all fixes in one go. Rebuild once.
- Run long steps (fetch, style, renders) in the background at low priority and keep working.
- Two review rounds at most. What is still weak goes in the report, not a third round.
