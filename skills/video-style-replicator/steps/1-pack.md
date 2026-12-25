# Step 1: the style pack

**Goal.** Turn a reference channel into a set of reusable devices that look and move like the originals, each with a
clear note on when to use it. A *device* is any effect that repeats with a rule: a title treatment, a framed screenshot,
a counter, a transition, a camera move on a card.

**You need** a channel link or 2 or 3 of its videos, and a job started with `run.py start --job pack`. Run the commands
from the job folder. `S=<skill_dir>/scripts`.

**You leave behind** `reap/` (the measurements) and `style/` (the pack):

```
style/DNA.md              the channel as a whole: era, worlds, pace, type, camera, storyboarded scenes, what it never does
style/fingerprint.json    the same in numbers; the finished film must fall inside its range
style/style.json          palette, fonts, pace, and one entry per device with its usage
style/STYLE.md            the style in words and numbers, with the feasibility table
style/BREAKDOWN.md        what each device looks like and how it moves, from frames you viewed
style/camera.json, style/sfx_map.json     camera presets; which sound lands on what, and the music bed
style/pack/devices/<id>.py                one function per device: content in, shot out
style/pack/compositions/<name>.html       each device filled with real content (what is proven and rendered)
style/pack/assets/, style/pack/README.md  icons, fonts, textures; the table of devices
style/proof/<ID>/                         each device measured against its reference moment
style/review/, style/proof/PROOF.md       what a reviewer who did not build them said about each device
```

**Size and time.** A pack is the 40 effects the channel uses most, unless the user wants all of them (a busy channel has 80 or
more): say so once, when you start, and start with `--effects all` if they do. The rarer ones you found go in `style/BACKLOG.md`
as `- D31: seen twice`, so they can be added later. Never promise a time before you have one: after the first batch, tell the user how long a batch took and how many are left.
Once the user has decided something, do it and do not ask again.

**Never wait with nothing to do.** Start downloads, the inventory and renders with your tool's own background option (never
`nohup ... &` inside a call: it dies with the call), and go on with what is on disk. Do not end your turn on a wait while
other work is possible. Give every download a time limit, and search in named folders, never from `/`.

## Who does what

If you have a tool that starts subagents, use it, and follow [the timetable](0-timetable.md): it has the minutes, the two waves and the way to
hand out work. One agent alone took 4 hours for 88 devices, half of it waiting for clips and photo searches.

| Who | When | What |
|---|---|---|
| one background command | right after `pick` | the videos to study, whole at 1080p (`channel full`): every sharp picture is then on disk |
| the lead (you) | from the start | sweep and inventory in the background; the labels, `DNA.md`, `pack init`, the `moment` of every device; tells the user what will not match; hands out the work and merges it |
| one agent for pictures, one for sounds | at the same time | real pages, photos and footage into `style/pack/assets/<ID>_*`: the hardest device first, then one device of each builder in turn; the recordings of `sfx_map.json` and the music bed |
| the lead | next | the hardest frequent device. It settles the shared fonts and colours |
| builders, 6 to 8, at most 5 devices each at a time, the main wave (`pack waves`) first | as soon as the list of moments is checked, all in one go | study, build and prove their own devices (sections 3 and 4) |
| fresh reviewers, one for each line `run.py review` prints, all in one go | when every device is proven, before the reel | compare devices they did not build with the originals (section 5) |

**Limits.** `compare.py prove`, `compare.py device` and `stills_check.py` wait for their turn by themselves (2 to 4 browsers on the machine): start
them in the background, always with `--only` and your own ids, and write the next device meanwhile. Two agents never edit the same file.
Only the lead writes `style.json`, `theme.css`, `index.html` and the shared `.md` files, and runs `run.py`, `pack sync` and `hyperframes`.

**The brief of a builder** holds: its device ids, each with its reference moment; the shared fonts, colours and
textures, to use and not to change; sections 3 and 4 of this file; the finish rules of `SKILL.md`. It builds the devices whose
pictures are there first, and looks for one itself only when nothing else is left. It may write `style/pack/devices/<id>.py`,
`style/pack/compositions/<name>.html`, `style/pack/assets/<ID>_*`, `reap/style/*/<ID>/`, `style/proof/<ID>/`,
`style/parts/<ID>.json` (its entry for `style.json`: `moment`, `box` or `full_frame`, `trigger`, `needs`, `not_when`) and `style/parts/<ID>.md`
(its BREAKDOWN, STYLE and ASSETS lines, under three headings). `prove` reads the moment and the box from the part while it is there. The lead
merges the parts with a script and then deletes them: `run.py` reads only `style.json`. A builder says what is left over, never that a
number outside its limit is fine: that is the reviewer's to say.

**Without subagents**, keep this order: downloads, pictures and sounds run in the background while you build, and the review of section 5
comes before the reel.

- If the user has the videos, use them: `local`, `sweep FILE...`, `clip --from FOLDER`.
- `run.py status` prints the minutes of each step. Look at a slow step while it is slow.

## 1. Take the channel apart

`run.py` checks: `reference`, `sweep`, `measure`, `dna`, `inventory`.

**One era, one format.** A channel changes its look every year or so. Put a sheet of its last 6 to 10 videos side by side
(`fingerprint.py sheet`), choose the newest look unless the user names another, and keep only videos of that look and of one
format (documentary, or challenge, or short). Effects of two eras in one film are the main reason a film "doesn't feel like
them", however good each effect is.

```bash
python $S/analyze.py channel pick "CHANNEL_URL" --out reap --n 6     # the videos that did best for their age
python $S/analyze.py channel full --out reap                         # the videos to study, whole at 1080p: in the background
python $S/analyze.py channel fetch --out reap --audio                # short windows at 720p or more: sharp frames
python $S/analyze.py channel sweep --out reap --plan-only            # what the next line will cost
python $S/analyze.py channel sweep --out reap                        # 10 whole videos at 360p: nothing is missed
python $S/analyze.py channel analyze --out reap                      # pace, cuts, camera, loudness -> merged.json
python $S/analyze.py channel inventory --out reap                    # every moment, grouped, on numbered sheets -> reap/inventory/
python $S/analyze.py channel devices --out reap                      # after the inventory: it then has much less to do
python $S/analyze.py channel style --out reap                        # -> reap/style/CHANNEL_STYLE.md
```

**With Algrow, download everything at once.** Inside the Algrow app the commands above already do it: go on with them. Outside it, when you
have Algrow's `download_video` tool, use it instead of `full`, `fetch` and the sweep's own download. Right after `pick`, ask for the 10 videos to study (the picks, then the bench, in `reap/picks.json`), each one whole, twice:
`quality: "360p"` for the sweep and `"1080p"` for everything sharp. Send all the requests together, never one after the other, 28 a
minute at most. Save them as `ref/360/VIDEO_ID.mp4` and `reap/full/VIDEO_ID.mp4`, then:

```bash
python $S/analyze.py channel local reap/full/*.mp4 --out reap      # the windows
python $S/analyze.py channel sweep --out reap ref/360/*.mp4       # start it as soon as the small files are there
```

Check them at once: `python $S/source.py yt --check ref/360/*.mp4 reap/full/*.mp4` names every file that was cut short. A video over 40 minutes comes in the
ranges that `source.py yt --ranges SECONDS` prints, and `--join OUT PART...` puts them together.

Every sharp clip is then cut on this machine, with no other download. Details and limits:
[youtube access](../references/youtube-access.md). Without Algrow, go on with the commands above. Either way
look and measure on the 360p files as soon as they are there, and never wait for the sharp ones.

For files on disk, replace pick and fetch with `analyze.py channel local FILE... --out reap`, and give the files to the
sweep: `analyze.py channel sweep --out reap FILE...`. Run the downloads and the inventory in the background and look at
the first sheets meanwhile. If YouTube blocks the connection, read [youtube access](../references/youtube-access.md);
finished videos are kept.

Start `full` as soon as `pick` is done and go on: it takes the longest, and nothing before the fonts needs it. It is 1 to 3 GB,
deleted at the end (section 6). `full` and the sweep download side by side. Never fetch the effects one by one: that once took
111 minutes for 153 clips that were mostly not needed.

The windows give you sharp frames. The sweep and the inventory are the real extraction: an effect used twice per video
rarely falls inside a window.

Then look, in this order: `reap/inventory/INDEX_*.jpg`, `reap/inventory/groups/*.jpg`,
`reap/inventory/categories/*.jpg`, then the sheets in `reap/style/`. The inventory puts 12 groups on each
`OVERVIEW_*.jpg`: label from these. Label every recurring group in
`reap/inventory/LABELS.md`, after the arrow:

```
- G012 shot 37x 9/12 videos ... -> device D07
- G013 ... -> same as G012        - G014 ... -> base: city footage, no effect        - G015 ... -> one-off: a sponsor logo
```

Camera groups take `preset ID` and sound groups `sfx ID`. The label grammar, the kinds of group and the traps of the
detectors are in [channel reap](../references/channel-reap.md); open it when a label is refused or a number looks wrong.

## 2. The channel as a whole (DNA)

`run.py` checks: `dna`. Do this before any device: it decides which devices matter.

```bash
python $S/fingerprint.py measure A.mp4 B.mp4 --out style/fingerprint.json        # whole videos of the chosen era
python $S/fingerprint.py sheet A.mp4 --out reap/style/timeline_1.jpg --from 0 --to 120 --step 1.5
```

`measure` warns when the videos do not share one look. Read the whole of one video as sheets, start to end, then write
`style/DNA.md` with these sections:

- `## Era`: which videos, which look, what was left out and why.
- `## Materials`: what the pictures are made of, one line each with its share of the time, read on the sheets of whole videos: `- footage: 40 %`,
  `- pages: 20 %` (posts, articles, documents), `- people: 15 %` (cut-outs, hanging cards), `- sentence: 10 %`, `- place: 15 %` (built from real
  pictures), `- 3d: none`. The plan of every film is checked against it (rule R21), so write `3d: none` when the channel has none.
- `## Worlds`: the 3 to 6 grounds the channel lives in (black grid floor, dark desktop with floating windows, pale studio...), each
  with exact colours, light, what stands in it, and its share of the film's time.
- `## Pace`: worlds per minute, how long it stays, how often something is *added* inside a world, black gaps, how a chapter opens.
- `## Type`: which font does which job (titles, labels, quotes, numbers), sizes on screen, how text arrives.
- `## Finish`: what lies over every picture: true black or lifted black, bloom round bright things, screen texture on filmed pages, grain,
  vignette, how a marker or a red line glows, how one picture becomes the next (defocus, cut, black). Clean vectors on a flat ground are what gives an
  imitation away.
- `## Camera`: does it glide, cut, push; how tilted; does it ever stop.
- `## Scenes`: 8 to 12 real scenes storyboarded, one `### name VIDEO@m:ss-m:ss` each: the ground, then what is added on which word, the
  camera's path, the last image. These are the recipes the film is planned from.
- `## Never`: what this channel does not do (captions, bright grounds, stock clips, a new effect every line).
- `## Voice and script`: words per minute and share of pauses (`analyze.py CLIP --transcribe` prints both), how often it says "I" and "you", sentence length, how it opens and closes, tone and pitch of the
  voice. The new script and the voice are chosen to match; no cloning.

## 3. Create the pack and study each device

`run.py` checks: `pack-init`, `look`, `categories`, `spec`.

```bash
python $S/analyze.py pack init reap --out style --name "Own name"   # a name of your own, never the channel's
                                                       # -> style.json, STYLE.md, pack/ with a placeholder per device
python $S/analyze.py pack sync style --reap reap --data-only    # later: adds newly labelled devices, touches no page and no theme
python $S/analyze.py pack waves style                  # marks the 15 to 20 devices to build first (priority: main)
```

The first two commands write `style/pack/theme.css` again from `style.json`: change colours and font names there, put the font files into
`style/pack/assets/`, and add one `@font-face` per file.

**The starter.** `pack init` also brings three files (an older pack: `pack starter style --reap reap`). It never writes over yours:

- `pack/devices/common.py`: ground, page with focus and marker, typing on the word times, card, cut-out, a camera that never stops, and five whole devices to start from;
- `pack/devices/kit.json`: every value of the channel in one place. Correct it before anybody builds: fonts, marker colour (only guessed), ground, camera;
- `BUILDER.md`: the one-page brief. Fill the `{{blanks}}` once and give it to each builder with its ids.

Look inside the biggest groups before you label them: the largest often hold several different effects.

**Study every device from the sweep's videos.** They are on disk, whole, and good enough for timing, layout and movement.
Nothing is downloaded for this. Give each device its exact moment in `style.json`, then cut the frames of all of them at once:

```json
{"id": "D07", "moment": "VIDEO_ID@4:12.3-4:15.6"}
```
```bash
python $S/compare.py prove style --frames-only     # -> reap/style/zoom/D07/: strip.jpg, frame_*.jpg, and box.jpg with a grid
```

The moment is what your rebuild will play, from the last picture before the effect to the first one after it. Read the
strip: does it start and end there? Then read the effect's **box** off `box.jpg` (`[x, y, w, h]`, shares of the frame) and write
it beside the moment. The box holds the effect in all its positions, with a little room, and as little else as possible: footage
behind it drowns the movement you want to measure. When the whole picture is the effect (a transition, a camera move, a scene),
write `"full_frame": "why"` instead; the reviewer sees that reason and can refuse it.

```bash
python $S/analyze.py motion reap/sweep/VIDEO_ID_0.mp4 --from 252.3 --to 254 --box x,y,w,h --out reap/style/motion/D07
```

**The sharp picture only where the sweep is not enough**: to name a font, or to see a texture or a fine edge. Read it off the
whole video in `reap/full/`, at the same second as in the sweep:

```bash
python $S/analyze.py text font reap/full/VIDEO_ID.mp4 --at 253.3 --box x,y,w,h --text "EXACT WORDS" --out reap/style/font/D07
python $S/analyze.py channel clip --out reap VIDEO_ID@4:12.3-4:15.6 VIDEO_ID@9:03 ...   # -> reap/hd/, clips.json has the seconds
python $S/analyze.py channel clip --out reap --list style/style.json     # or: the moment of every device and 2 more examples
```

Compare the font on three lines that hold M, I, i, l, t, 0 and 1 (`text font` with `--line "AT;BOX;TEXT"` twice, then look at `font_match.jpg`): one line has misled us
between two faces of the same family. One wrong detail (a plain zero, a footed 1): `text patch`, once, before anybody builds.

`clip` cuts from `reap/full/` at once when the video is there, and downloads only when it is not. Give it every moment in one
call (`--list FILE`: one a line). `@4:12-4:15` is exactly those seconds; `@9:03` alone is 8 s with that moment in the middle. On `MISMATCH` (the
sweep shows another picture at that time), look at the clip before you use it. Make a clip of the moments a film will be compared with: the whole videos are deleted with the pack's end, clips stay.

How to read the curves, and the tools for lighting, sound and camera paths: [measuring](../references/measuring.md).

Write, from what you saw:

- `style/BREAKDOWN.md`: one `### D07` section per device, with the words trigger, entrance and exit, layout, colours,
  font and motion in frames.
- **The usage entry** in `style.json` (next section).
- `reap/inventory/CATEGORIES.md`: answer every category with example times and the device, preset, font role or sound
  that rebuilds it, or `no | what you looked at`. The categories and what to measure in each are in the
  [device catalog](../references/device-catalog.md). They catch the rare devices the grouping misses.
- In `style.json`, `type_roles` (font, weight, case, size and colour of each text role) and the fonts' `note`; in
  `style/camera.json`, the easing of each preset; in `style/sfx_map.json`, the sounds and the music bed.
  Read `sound_check` in `reap/inventory/inventory.json` first: "no effects on its graphics" means that the channel's pops and transitions are silent, and so are yours.
- `style/STYLE.md`: replace the short one `pack init` wrote with the [template](../references/style-spec-template.md), one `### D07` section per device,
  and a Feasibility section made with [feasibility](../references/feasibility.md). Tell the user which effects will
  match, which will be substitutes and which you cannot make, then
  `python $S/run.py confirm spec --dir . --how "told the user: ..."`.

### The usage entry of a device

Films go wrong here: a device that looks right alone is put on a line it does not fit, or filled with footage of the
wrong shape. The plan (step 2) chooses devices only from these entries, so write them for someone who has never seen
the channel. In `style.json`, each device gets three fields next to the measured ones:

```json
{"id": "D07", "name": "d07_tv_frame", "template": "compositions/d07_tv_frame.html", "per_min": 0.4, "duration_s": 3.3,
 "moment": "VIDEO_ID@4:12.3-4:15.6", "box": [0.2, 0.15, 0.6, 0.7],
 "trigger": "the line says something was shown on television or announced on stage",
 "needs": {"footage": "4:3 or 16:9 landscape, 3 s without a cut, subject centred", "text": "none, or a caption of up to 5 words",
           "data": "the date of the broadcast", "min_s": 2.5},
 "not_when": "vertical or letterboxed footage; a screenshot of a page; a line about today"}
```

- `trigger`: the kind of line or moment that calls it. Read the reference's words at several examples
  (`reap/subs/`, `reap/words/`), not one. Write the function ("states one number"), never the topic ("sales figures").
- `needs`: what must exist before it can be used. Footage: shape, length, what must be in the frame. Text: the longest
  string that still fits, measured on your build. Data: the facts it shows. `min_s`: the shortest time in which it
  enters, can be read and leaves.
- `not_when`: what looks tempting and fails. Include every shape its frame cannot take.

`trigger` is created as a TODO and `run.py` blocks until it is written. `needs` and `not_when` are not checked by a
script yet, so check them yourself. Repeat the entries in `style/pack/README.md`, which the plan step reads first:

| ID | Call | When | Needs | Not when | Reference moment | Proof |
|---|---|---|---|---|---|---|

## 4. Build and prove, one device at a time

`run.py` checks: `rebuild`, `proof`.

Build **every** device the job was started for (`--effects`), as well as the variants that differ in layout or motion. Start with the
hardest frequent one: it shows whether your fonts, textures and motion reach the channel's level. Then the builders start.
Devices waiting their turn go in `style/BACKLOG.md` as `- D31: why later`.

**Write the device as a function**, so the film calls exactly what you proved:

```python
# style/pack/devices/d07.py
from shotbook import layer, vid
def tv_frame(book, sid, a, b, clip, clip_in=0.0, ref=("reap/sweep/VIDEO_0.mp4", 252.3, "0,0,640,360"), **meta):
    """D07. When: something was shown on television. Needs: landscape footage, 3 s. Not when: vertical footage."""
    s = (b - a) / book.fps
    body = layer("scr", "", vid(clip, "v", 0, s, clip_in, "width:100%;height:100%"), "position:absolute;left:412px;top:180px;width:1096px;height:720px;overflow:hidden")
    # vid() is 1920x1080 by itself: "width:100%;height:100%" makes it fill its box
    code = "function draw(t){source(t); const k=out(t,0,.4); get('scr').style.opacity=k;}"
    meta.setdefault("windows", [{"src": f"assets/{clip}.mp4", "in": clip_in, "out": clip_in + s, "at": 0.0}])
    return book.shot(sid, a, b, ref=ref[0], at=ref[1], box=ref[2], device="D07", look="footage on an old TV",
                     moves="fades up over 12 frames", why="on the word 'broadcast'", meta=meta, body=body, code=code)
```

`a` and `b` are frames. Content always comes in as arguments; sizes, colours and timing stay inside. A device that
places text in a card, footage in a frame or a box round a target also declares it in `meta` (`cards`, `insets`,
`boxes`; the format is at the top of the checks in `$S/stills_check.py`), so the stills check can measure the fit in
every film.

For its proof, call it with the pack as the project and **the device's `name` from `style.json` as the shot id**. That
writes `style/pack/compositions/<name>.html`, the file `run.py` looks at:

```python
import sys; sys.path[:0] = ["<skill_dir>/scripts", "style/pack/devices"]
from shotbook import Book; from d07 import tv_frame
tv_frame(Book("style/pack"), "d07_tv_frame", 0, 93, "broadcast")     # assets/broadcast.mp4 in style/pack/assets/
```

Fill it with real content of the same kind as the reference (a real page, a real post, real footage with a similar
subject and movement), found as in step 3 of the film. Note each asset in `style/ASSETS.md`
(`- D07: real | URL or file | what it shows`). A device proven on grey boxes has not been proven: most of its faults
appear with real text lengths and real pictures.

**No real, identifiable person as sample content** on an effect that accuses, mocks, crosses out or hides somebody (a bar over
the eyes, a red cross, a "liar" stamp), and no private person's name, comment or picture on any effect. The user publishes
these samples without looking twice. Use a public-domain portrait, an object or the user's own material.

**Build in batches of about 10, the most used first, and prove each batch before the next.** Builders working side by side each do so with
their own devices. One command renders, scores and
checks what changed, several devices at once, and tries a failed render again by itself:

```bash
python $S/compare.py prove style                  # every device without a proof of its composition as it is now
python $S/compare.py prove style --only D07,D12   # these
python $S/stills_check.py pack style --only D07   # box, screen, text and card faults, measured in the page
python $S/look.py strips --pair REF.mp4@251.3 style/proof/D07/ours/clip.mp4@0 D07 --seconds 3 --fps 10 --out look/D07.jpg   # its entrance and exit, theirs above
```

A device that hands over to the next clip, or leaves on purpose, says so on its root: `data-ends="handover 5.4"` or `"exit 5.4"`, `data-starts="handover .4"`.
A marker behind words is `data-role="marker"`. The finish check then does not list them.

It says, for each device, what a viewer would notice: "the reference moves at 1.40 s and the build does not", "300 ms late".
Look at `style/proof/D07/worst.jpg` and the strips, fix the largest difference first, run it again. Three answers need care:

- **"no move stands out"**: the box holds too much footage, or the effect really has no clean move. Tighten the box first.
- **A number outside its limit that you believe is right** (other words, another clip inside the screen): leave it. You cannot
  excuse it yourself; the reviewer decides.
- **Lost movement, colour or detail**: always fixed. The finished reel is held to the same check.

A device that reads as a *different* effect is rebuilt from the frames, not tuned. What each number means:
[comparing](../references/comparing.md).

## 5. A second opinion

`run.py` checks: `review`, `excused`.

You built these, so you see what you meant. Somebody else has to look:

```bash
python $S/run.py review --dir .        # -> style/review/round-1/: a sheet per device, in random order, and ANSWERS.md
```

Give the folder to an agent that built nothing here, with only the sentence the command prints. Do not name the devices,
explain a number or say what you think of them. A few sheets pair two effects that do not belong together: a reviewer who
passes one was not looking, and the round does not count. Without subagents, start a fresh session for it, or do it yourself from the sheets only
and say so in the report. Never fill in the answers from a script or from your build notes.

Then `run.py check review` lists what came back. Rebuild what is "different", prove it, and run `review` again: only devices
without a good verdict on their present build are asked about. A device sent back twice goes out as it is, with its difference in the
report to the user, and in its `not_when` when that difference matters on some lines. When the same number is outside its limit on more than half of
the pack, `excused` stays open whatever the reviewer accepted: the moments, the boxes or your movement are wrong. If they are not, only
the user can accept it.

## 6. One reel

`run.py` checks: `reel`, `recordings`, `fidelity`, `backlog`, `done-gate`. Make it once, when every device has its verdict.

1. Run `npx hyperframes@0.8.162 check --json` in `style/pack`, then `python $S/stills_check.py pack style` (every device,
   -> `style/proof/FINISH.md`), and fix what they report. `run.py` wants that file newer than the last device edit and every
   row closed: fixed, or dismissed in `style/proof/DISMISSED.md` as `- D07 box-fit: why (D07/worst.jpg)`.
2. Order `style/pack/index.html` so that every device plays once at its real duration, on one subject. The reel is joined from the proof
   clips (nothing is rendered twice), with the sounds the sounds agent has ready by now ([recorded audio](../references/recorded-audio.md) has the
   manifest format):
   ```bash
   python $S/analyze.py pack reel style --audio-sources style/audio-sources.json     # -> style/pack/renders/, reel_marks.json, the sheet
   ```
   The newest MP4 in `style/pack/renders/` is the one checked. If the user asked for a silent reel, quote them in
   `style/SILENT.md`.
3. `pack reel` has written the exact interval of each device in `style/reel_marks.json`. Run
   `python $S/run.py check fidelity --dir .` (-> `review/fidelity/`, each device in the reel against its moment).
4. You see still frames and hear nothing. Look at the reel sheet, and at a dense strip of each join between two devices
   (`analyze.py frames REEL --at T --span 0.6 --fps 30`). `finish` tells the user that nobody listened to it; leave that in.
5. `python $S/analyze.py done style --reap reap`, then `python $S/run.py finish --dir .`. It prints what to tell the user: how many
   effects are the same, how many close, how many were outside a limit and accepted by eye. Give them those numbers as they are.
6. `python $S/run.py clean --dir .` deletes the whole videos, 1 to 3 GB. In the Algrow app saving the kit does it, so not before
   that. The pack, its proofs, the 360p videos and the clips stay. To add a device later, run `channel full VIDEO_ID` again.

## What good looks like

- Side by side, someone who knows the channel cannot say at once which is yours.
- All devices are at the same level. One rough effect among good ones is what people remember.
- Reading only `style/pack/README.md`, you could choose the right device for ten random lines, and reject two devices
  for each.

## Common mistakes

- **What reviewers send back most** (83 rebuilds of one channel compared with their originals). Look for these before you call a device done:
  - *It stops too early.* The original still drifts, grows or sharpens for up to a second after ours has parked. Read the last third of the strip.
  - *It is too clean.* The glow, lens blur, motion smear, dark corners or glitch is weaker or missing. That is often what the effect is.
  - *A part is missing*: the exit, the second icon, the marker stroke, the flash it opens with. List what is in the strip, then tick it off.
  - *It starts wrong*: something is already there in our first frame that arrives in the original, or the other way round.
  - *The camera or the lean goes the other way.*
- **Building a few and parking the rest.** The film then repeats itself. Build all the job was started for before the film.
- **A trigger that names the look** ("retro TV effect") instead of the moment. The planner cannot use it.
- **Forgetting shapes.** Vertical footage in a landscape screen is one of the most visible faults. State it in
  `not_when`.
- **Copying the channel's base footage, corner logo or intro as a device.** Those belong to the channel.
- **A page navigation timeout** in `check`, `compare.py device` or `render` on a busy machine: set
  `PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=240000`. (`pack init` puts GSAP in `style/pack/assets/`, so no page waits for the network.)
- **Too much at once.** `prove` picks how many devices run side by side from the computer's cores, and the browsers of several calls wait for
  each other. One call per builder, with `--only`; no reel or film render beside them.
- **Saying more than was checked.** "None of your projects use it" needs a look in every place projects live.

## Done when

`run.py finish --dir .` prints FINISHED: every labelled device is in `style.json` with its usage entry, its moment and its box, a
reviewer who did not build it called it the same or close, what is left in `BACKLOG.md` is beyond the size the job was started for, and the user knows what will not match. If the job was only the pack, deliver
`style/` with the reel and the list of remaining differences. Otherwise start the film job and open
[2-plan.md](2-plan.md).
