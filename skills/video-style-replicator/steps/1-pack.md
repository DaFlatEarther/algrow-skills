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
style/proof/<ID>/, style/proof/PROOF.md   the comparison of each device with its reference moment
```

Target: about 1 hour. The hour never decides which devices are built. If the machine is slow, the pack takes longer
and you say so.

## Who does what

If you have a tool that starts subagents, use it, and follow [the timetable](0-timetable.md): it has the minutes, the two waves and the way to
hand out work. One agent alone took 4 hours for 88 devices, half of it waiting for clips and photo searches.

| Who | When | What |
|---|---|---|
| the lead (you) | from the start | sweep and inventory in the background; the labels, `DNA.md`, `pack init`; tells the user what will not match; hands out the work and merges it |
| one background command | right after `pack init` | the sharp clips of **all** devices (section 3) |
| one agent for pictures, one for sounds | at the same time | real pages, photos and footage into `style/pack/assets/<ID>_*`: the hardest device first, then one device of each builder in turn; the recordings of `sfx_map.json` and the music bed |
| the lead | next | the hardest frequent device. It settles the shared fonts and colours |
| builders, 6 to 8, at most 5 devices each at a time, the main wave (`pack waves`) first | as soon as the list of moments is checked, all in one go | study and build their own devices, and compare each with the reference once built (sections 3 and 4). Nobody compares them all again |
| fresh reviewers, one per 25 devices, all in one go | when every device is proven, before the reel | look at stills of devices they did not build (section 5) |

**Limits.** `compare.py device` and `stills_check.py` wait for their turn by themselves (2 to 4 browsers on the machine): start
them in the background and write the next device meanwhile. Two agents never edit the same file. Only the lead writes
`style.json`, `theme.css`, `index.html` and the shared `.md` files, and runs `run.py`, `pack sync` and `hyperframes`.

**The brief of a builder** holds: its device ids, each with its reference moment and clip path; the shared fonts, colours and
textures, to use and not to change; sections 3 and 4 of this file; the finish rules of `SKILL.md`. It builds the devices whose
pictures are there first, and looks for one itself only when nothing else is left. It may write `style/pack/devices/<id>.py`,
`style/pack/compositions/<name>.html`, `style/pack/assets/<ID>_*`, `reap/style/*/<ID>/`, `style/proof/<ID>/`,
`style/stills/<ID>.png` (one settled still), `style/parts/<ID>.json` (the usage entry) and `style/parts/<ID>.md` (its BREAKDOWN,
STYLE, PROOF and ASSETS lines, under four headings). The lead merges the parts with a script.

**Without subagents**, keep this order: clips, pictures and sounds run in the background while you build, and you review the
stills yourself before the reel.

- Never wait on a search or a download: start it in the background and begin the next device.
- Never search the whole disk for a file. Look in the job folder and the skill folder, then ask.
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
python $S/analyze.py channel fetch --out reap --audio                # short windows at 720p or more: sharp frames
python $S/analyze.py channel sweep --out reap --plan-only            # what the next line will cost
python $S/analyze.py channel sweep --out reap                        # 10 whole videos at 360p: nothing is missed
python $S/analyze.py channel analyze --out reap                      # pace, cuts, camera, loudness -> merged.json
python $S/analyze.py channel inventory --out reap                    # every moment, grouped, on numbered sheets -> reap/inventory/
python $S/analyze.py channel devices --out reap                      # after the inventory: it then has much less to do
python $S/analyze.py channel style --out reap                        # -> reap/style/CHANNEL_STYLE.md
```

**With Algrow, download everything at once.** When you have its `download_video` tool, use it instead of `fetch` and of the sweep's own
download. Right after `pick`, ask for the 10 videos to study (the picks, then the bench, in `reap/picks.json`), each one whole, twice:
`quality: "360p"` for the sweep and `"1080p"` for everything sharp. Send all the requests together, never one after the other, 28 a
minute at most. Save them as `ref/360/VIDEO_ID.mp4` and `ref/1080/VIDEO_ID.mp4`, then:

```bash
python $S/analyze.py channel local ref/1080/*.mp4 --out reap      # the windows
python $S/analyze.py channel sweep --out reap ref/360/*.mp4       # start it as soon as the small files are there
```

Check them at once: `python $S/source.py yt --check ref/360/*.mp4 ref/1080/*.mp4` names every file that was cut short. A video over 40 minutes comes in the
ranges that `source.py yt --ranges SECONDS` prints, and `--join OUT PART...` puts them together.

Every sharp clip is then cut on this machine (`channel clip ... --from ref/1080`), with no other download. Details and limits:
[youtube access](../references/youtube-access.md). Without Algrow: `channel fetch --small-first`, or `source.py yt --whole ID ... --out ref --small-first`. Either way
look and measure on the 360p files as soon as they are there, and never wait for the sharp ones.

For files on disk, replace pick and fetch with `analyze.py channel local FILE... --out reap`, and give the files to the
sweep: `analyze.py channel sweep --out reap FILE...`. Run the downloads and the inventory in the background and look at
the first sheets meanwhile. If YouTube blocks the connection, read [youtube access](../references/youtube-access.md);
finished videos are kept.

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

Then ask for all clips in **one** background call:

```bash
python $S/analyze.py channel clip --out reap --list style/style.json     # 3 examples of every device -> reap/hd/<id>_<second>.mp4
```

Other moments: a text file with one `VIDEO_ID@4:12` per line. Videos on disk come first (`--from FOLDER`: the video id is in
their names). The moment is at 4 s in its clip; `reap/hd/clips.json` has the times. On `MISMATCH` (the sweep shows another
picture at that time), look at the clip before you use it.

For every device, zoom on its best example before you write anything about it:

```bash
python $S/analyze.py frames CLIP.mp4 --at 4 --span 2 --fps 15 --out reap/style/zoom/D07   # entry, hold and exit
python $S/analyze.py motion CLIP.mp4 --from 3.2 --to 5.0 --box x,y,w,h --out reap/style/motion/D07
python $S/analyze.py text font CLIP.mp4 --at 4 --box x,y,w,h --text "EXACT WORDS" --out reap/style/font/D07
```

`frames` must cover the pictures just before and after the device, in one continuous sequence, from a second before it begins. Compare the font
on three lines that hold M, I, i, l, t, 0 and 1 (`text font` with `--line "AT;BOX;TEXT"` twice, then look at `font_match.jpg`): one line has misled us
between two faces of the same family. One wrong detail (a plain zero, a footed 1): `text patch`, once, before anybody builds. How to read the curves, and the tools for lighting, sound and camera paths:
[measuring](../references/measuring.md).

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
{"id": "D07", "name": "d07_tv_frame", "template": "compositions/d07_tv_frame.html", "per_min": 0.4, "duration_s": 3.1,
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

Build **every** device of the inventory, as well as the variants that differ in layout or motion. Start with the
hardest frequent one: it shows whether your fonts, textures and motion reach the channel's level. Then the
builders start. Devices waiting their turn go in `style/BACKLOG.md` as `- D31: why later`. The file must be empty at the end.

**Write the device as a function**, so the film calls exactly what you proved:

```python
# style/pack/devices/d07.py
from shotbook import layer, vid
def tv_frame(book, sid, a, b, clip, clip_in=0.0, ref=("reap/hd/VIDEO_252.mp4", 4.0, "0,0,1920,1080"), **meta):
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

**Prove it once.** Render it alone at the reference's frame rate, score it, and watch it:

```bash
python $S/compare.py device style/pack --scene compositions/d07_tv_frame.html --fps 30 --out style/proof/D07/ours
python $S/compare.py diff REF.mp4 --ref-from 3.2 --ref-to 6.3 style/proof/D07/ours/clip.mp4 --mode device \
  --box x,y,w,h --out style/proof/D07          # your words differ: --curves-only --ref-words a,b --build-words c,d
```

(`a,b` and `c,d`: seconds of the first and last word on each side. Without them the timing is not scored; `--same-text` when the words are the same.)
A device that hands over to the next clip, or leaves on purpose, says so on its root: `data-ends="handover 5.4"` or `"exit 5.4"`, `data-starts="handover .4"`.
A marker behind words is `data-role="marker"`. The finish check then does not list them.

Look at `style/proof/D07/side_by_side.mp4` and `worst.jpg`. Fix the differences a viewer would see, largest first: the
wrong font weight, a flat texture, a move that starts late. Then render and score once more, because `run.py` wants a
score newer than the composition, and write the line in `style/proof/PROOF.md`:

```
- D07: close | frame, texture, caption and 12-frame fade match | the screen glow is weaker | off-ok: element ink: the caption uses other words than the reference
```

Then check the finish rules on it. A fault left in a device returns in every shot that uses it:

```bash
python $S/stills_check.py pack style --only D07      # box, screen, text and card faults, measured in the page
```

A bar that stays OFF because the content differs gets an `off-ok: <bar>: <reason of 6 words or more>`. A device that
still reads as a *different* effect is not close: rebuild it from the frames instead of tuning it. What each bar means:
[comparing](../references/comparing.md).

## 5. One review, one reel

`run.py` checks: `reel`, `recordings`, `fidelity`, `compare`, `backlog`, `done-gate`.

1. Run `npx hyperframes@0.8.162 check --json` in `style/pack`, then `python $S/stills_check.py pack style` (every device,
   -> `style/proof/FINISH.md`), and fix what they report. `run.py` wants that file newer than the last device edit and every
   row closed: fixed, or dismissed in `style/proof/DISMISSED.md` as `- D07 box-fit: why (D07/worst.jpg)`.
2. **The review comes before the reel**, so that the reel is rendered once. With one settled still per device from its proof
   clip (`style/stills/D07.png`):
   ```bash
   python $S/analyze.py pack sheet style --frames style/stills      # -> style/compare/D07.jpg, reference above yours
   ```
   Round 1 is split: each fresh reviewer looks at the pairs of 25 devices and writes one line per device in its own file
   (`style/parts/review_1.md`, `review_2.md`...). The lead puts these lines together under `## Round 1` in `style/COMPARE.md`. The
   builders fix everything marked different in one pass and prove those devices again.
3. Order `style/pack/index.html` so that every device plays once at its real duration, on one subject. The reel is joined from the proof
   clips (nothing is rendered twice), with the sounds the sounds agent has ready by now ([recorded audio](../references/recorded-audio.md) has the
   manifest format):
   ```bash
   python $S/analyze.py pack reel style --audio-sources style/audio-sources.json     # -> style/pack/renders/, reel_marks.json, the sheet
   ```
   The newest MP4 in `style/pack/renders/` is the one checked. If the user asked for a silent reel, quote them in
   `style/SILENT.md`.
4. `pack reel` has written the exact interval of each device in `style/reel_marks.json`. Run `pack sheet` again, then:
   ```bash
   python $S/run.py check fidelity --dir .                          # -> review/fidelity/, movement compared
   ```
5. Round 2 looks only at the pairs that were marked different, and at the motion of every device in the reel at normal speed.
   Split it the same way above 25 devices. Only a device still different there justifies a second render. There is no third
   round.
   ```
   ## Round 1
   - D07: different - the frame hides the subject's face
   ## Round 2
   - D07: close | 13.1 | landscape footage fills the screen, face centred | same 12-frame fade | glow slightly weaker
   ```
   Round 2 needs all five fields (verdict, second in the reel, content, motion, difference left; `none` for a match),
   and exactly one line for every device, also those that were right in Round 1.
6. `python $S/analyze.py done style --reap reap`, then `python $S/run.py finish --dir .`.

## What good looks like

- Side by side, someone who knows the channel cannot say at once which is yours.
- All devices are at the same level. One rough effect among good ones is what people remember.
- Reading only `style/pack/README.md`, you could choose the right device for ten random lines, and reject two devices
  for each.

## Common mistakes

- **Building the common devices and parking the rest.** The film then repeats itself. Build them all before the film.
- **A trigger that names the look** ("retro TV effect") instead of the moment. The planner cannot use it.
- **Forgetting shapes.** Vertical footage in a landscape screen is one of the most visible faults. State it in
  `not_when`.
- **Copying the channel's base footage, corner logo or intro as a device.** Those belong to the channel.
- **A page navigation timeout** in `check`, `compare.py device` or `render` on a busy machine: set
  `PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=240000`, and put a copy of GSAP in `style/pack/assets/gsap.min.js` with
  `index.html` pointing at it, so no page waits for the network.

## Done when

`run.py finish --dir .` prints FINISHED: every labelled device is in `style.json` with its usage entry and has a line in
`PROOF.md`, `BACKLOG.md` is empty, and the user knows what will not match. If the job was only the pack, deliver
`style/` with the reel and the list of remaining differences. Otherwise start the film job and open
[2-plan.md](2-plan.md).
