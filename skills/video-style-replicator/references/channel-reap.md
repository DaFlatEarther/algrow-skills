# Taking a channel apart: sweep, inventory, labels

Open this during step 1 when a label is refused, a number looks wrong, or the sheets are hard to read.
`S=<skill_dir>/scripts`, `reap/` is the output folder. The commands and their order are in step 1.

A style is what repeats across a channel's videos. The *windows* (about 19 minutes at 720p or more) measure the pace and
give sharp frames. The *sweep* (10 whole videos at 360p) and the *inventory* are the real extraction: an effect used
twice per video, or a transition of 0.4 s, is easily missed in the windows.

## What each command does

- **pick** keeps the videos that did best for their age (views against the 10 uploads around them), skipping the newest
  2, lives, trailers, compilations and second parts. It says "only K" rather than add weak ones. The next 6 wait on a
  bench. `--seed URL` always includes a video; `--kind short` studies Shorts.
- **fetch** downloads windows, subtitles and, with `--audio`, sound, in the video's original language. When subtitles are
  refused, it transcribes the windows itself; `--no-subs` does so from the start, `channel words` later.
- **sweep** takes the 3 most watched videos, then the picks, then the bench. It checks the free disk first
  (`--min-free-gb`) and stops at the first block; run it again later, finished videos are kept. `--cover 0.5` halves the
  size and still spreads over each whole video. Delete `reap/sweep/` when the pack is done.
- **analyze** and **devices** measure each window and group similar shots: `merged.json`, `style_report.json`,
  `REPORT.md`, `devices/*.jpg`.
- **style** writes `CHANNEL_STYLE.md`, a draft from detectors. Your eyes decide.
- **inventory** reads 10 frames per second and lists every shot and event in numbered groups. Running it again keeps your
  labels.
- **clip** makes sharp clips (720p or more) of any moments: all of them in one call, `--list FILE` with one `VIDEO_ID@4:12` per line. It
  cuts from files on disk when it knows them (`full`, `local`, `sweep FILE...`, or `--from FILE_OR_DIR`), then from the windows, and asks
  YouTube last, with one lookup per video. `hd/clips.json` has each clip's exact start. `MISMATCH` means that the sweep shows
  another picture at that time: a file with another cut or intro, or the wrong video. `--force` cuts a clip again.
- `channel all URL --out reap` runs pick to style in one go. `channel local FILE... --out reap` does the same from files
  on disk. With one video nothing can be checked across videos: every device is a guess, so say so.

## The inventory

| Kind | What it holds |
|---|---|
| `shot` | every shot with its camera move |
| `transition` | a change of picture over 2 frames or more: dissolve, wipe, whip, slide, glitch, through black or white |
| `pop` | something appears on, or leaves, the same picture |
| `tick` | one region that changes again and again: counters, typing, progress bars |
| `anim` | a region that animates for a while: builds, highlight sweeps, a moving interface |
| `burst` | a short change back to the same picture: flash, glitch, shake |
| `fx` | a screen effect: colour split, scan lines, static |
| `move` | a camera move by kind and speed |
| `sound` | effects by kind and by what they land on |

Items alone in their group go to a rare bucket (`R###`) with their own number: nothing is dropped. Frequency is printed on
each line for information. `run.py` requires a label on groups found in at least 40 % of the videos (3 at least) and at
least 10 times; label rarer ones when they are devices.

### Labels (`inventory/LABELS.md`, after `->`)

| Label | For |
|---|---|
| `device D07` | an effect to rebuild; a new id or one the pack has |
| `preset P02` | camera groups: a preset in `style/camera.json` |
| `sfx S03` | sound groups: an entry in `style/sfx_map.json` |
| `base: WHY` | the channel's everyday picture, not an effect (3 words or more) |
| `one-off: WHY` | content seen once, not the style (3 words or more) |
| `same as G007` | the same thing as another group |
| `#3 device D21; #7 one-off: sponsor logo; rest base: city footage` | rare buckets, which can mix labels |

Groups are often split too finely; `same as` joins them. Rare does not mean one-off: a device used once per video is
still a device.

### Categories (`inventory/CATEGORIES.md`)

One answer per category of the [device catalog](device-catalog.md): `yes | VIDEO_ID@4:12, VIDEO_ID@10:03 | device D07`,
or `no | looked at categories/counters.jpg and every tick group`. The times must lie in what the sweep studied, and the
output must exist: a device with its composition, a preset in `camera.json`, `role title` in `style.json` `type_roles` with
`--font-title` in `theme.css`, an effect in `sfx_map.json`, which also needs its `music_bed`. The sheets in
`categories/` are a model's suggestions and are wrong both ways.

## Reading CHANNEL_STYLE.md

- **New scene every X s** is the shot length to plan with. **Something new every Y s** adds labels, arrows and dims that
  appear on a held picture: faceless documentaries often cut slowly and add something every few seconds. Copy both.
- **How the pictures are made**: camera footage, flat drawings or 3D. Above 60 % drawn or 3D, those pictures *are* the
  footage, and the pack only covers cards and overlays: the scenes need their own pipeline.
- **Device classes**: *style* repeats in enough videos (3 of 6, 3 of 10, 5 of 15); *text* repeats by colour, size and
  background; *label only* shares a name but not a look: check it; *occasional* is in 2 videos; *one-off* in one; *base
  layer* is the channel's everyday picture and needs no template.
- **The channel's own marks** are measured and never copied: a look only in the first 15 s of each video (the intro), a
  small box in a corner on more than 30 % of the footage (the logo).
- **Sponsor reads** are found in the subtitles and left out of the numbers; check them on the sheets.
- **A background colour that differs between videos**: choose one with the user, do not average.
- **Structure**: how often a graphic comes, the longest stretch of footage, where the first graphic lands, how videos end.

On the sheets: `C` is a cut, `p` a pop-in, `d` a dim, `m` a change the detector missed. In a device montage each row is one
video: a real device looks the same in every row.

## Traps

- **AV1 files** decode slowly and some builds read them as black. The scripts fetch H.264.
- **The picture model confuses polarity** (white card or white text) and device names are guesses. Judge on the montage.
- **Map and drawing channels** barely trigger cuts: one map can run 60 s while labels pop in. Read "lines of text per
  minute". On a cartoon channel, a "text device" can be a moving mouth.
- **An animated arrow can look like 22 cuts in 2.4 s.** Detections under 0.5 s apart are one event.
- **Real archive clips inside the reference** raise the measured brightness and pace.
- **A tutorial or raw screen recording** is not an edited video. Ask for another channel.
- Read times from the labels on the tiles, not by counting frames.
- 3D and presenter channels are measured the same way, but their devices need other tools ([3D](3d.md),
  [feasibility](feasibility.md)).
