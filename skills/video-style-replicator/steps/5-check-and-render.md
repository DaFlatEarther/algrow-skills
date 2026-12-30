# Step 5: check, render, review once, fix once

**Goal.** A finished film in which a viewer notices no fault and believes they are on the channel, reached with one check
before the render, one review after it and one fix pass.

**You need** a booked project without blockers (step 4), `build/voice.wav`, the music and effects as recordings, and
`audio/cues.json`. Run the commands from the film's job folder. `S="<skill_dir>/scripts"`,
`STYLE=../<slug>-pack/style`.

**You leave behind** `project/audit/STILLS.md`, `out/final.mp4`, `out/qa_gate/qa_gate.json`, `review/fidelity/`,
`review/motion/`, `review/fingerprint.json`, `review/BLIND.md`, `review/FRESH_REVIEW.md`, `review/BYEYE.md`, `review/FINISH_BYEYE.md`. `run.py` checks: `audit`, `render`, `recordings`, `fidelity`, `gate`,
`motion`, `feel`, `byeye`.

**A channel made in code**: `drawn.py check .` before the render, the tool's own `render project` (`run.py status` prints the line), in parts, the mix as in section 2, `drawn.py join . --audio build/mix.wav`, `drawn.py motion .`, then the fingerprint and the blind test (section 5) and one fresh reviewer on `review/REVIEW.md`, one round of repairs.
Its hero has another colour than the channel's on purpose: these two colour families of the fingerprint keep nothing open. Sections 1, 1b, 1c, 4 and 6 are not for it.

## 1. The stills check, before the render

A render takes 6 to 30 minutes and stills take one or two, so faults of layout, text and fit are found here.

```bash
T=$(python "$S"/stills_check.py times project)
npx hyperframes@0.8.162 snapshot project --at "$T" --no-end --keep --describe false --browser-gpu -o project/stills
python "$S"/stills_check.py check project --stills project/stills
```

(On a rented host: `python "$S"/pod_pipeline.py snap project --state <slug> --at "$T" --out project/stills`.)

Then look at every `project/audit/pairs_NN.jpg`: each shot at its start, middle and end next to its reference moment.
Ask of each row: is it the same kind of picture, at the same scale and density? Is anything cut, covered, off-centre or
too small to read? Does the device suit this line? Read the picture against the [finish rules](../SKILL.md#finish-rules).

`STILLS.md` lists what the script found on the stills and in the pages (the finish rules). Look at the still for each line, then fix it, or dismiss it in
`review/DISMISSED.md` with the reason and the image you looked at:
`- text-cut 41.9: a street sign in the footage, not our title (project/stills/at-41.9s.png)`: the check, the second in the
film, the reason, the image.

Stills miss a line that leaves the frame between two of them, because the camera keeps pushing in. `edge_check.py` follows every line of text
through the whole move and names the ones cut by an edge or too close to it (about a minute for 34 scenes in 5 parallel runs, no render):

```bash
python "$S"/edge_check.py project all --step .3 --margin 5        # or S01,S06,S11 ...: split the scenes over 4-5 runs at once
```

It also names a marked phrase, or the lines round it, that the frame cuts. A calendar or a card that the camera crosses on purpose is a false alarm; a sentence, a number or a headline is not.

Fix everything in one go, in the shot files or in the device, book again, take the stills of the fixed shots only into
the same folder, and look at them. Run `check` once more, because `run.py` wants `STILLS.md` newer than the project;
do not go through all the sheets again.

## 1b. Filler (rule R20)

`python "$S"/origin_check.py check .` takes a second. `BLOCK` lines are placeholder text filling the frame, a picture that no line of `ASSETS.md` or `mat/*.md` accounts
for, or a drawing of something real: fix them, the render scripts refuse them too. Then `python "$S"/origin_check.py sheet .` puts every scene on
sheets for the reviewer of section 1c, who names what looks made up in `review/REAL.md`. `look` lines are hints: look at the still, and leave the scene alone when it is clean. While you have the pair sheets open, ask one thing of every new effect: has it lost a part
that the reference moment has (the logo on the line, the label, the light)?

## 1c. Nothing outside the kit (rule R29)

```bash
python "$S"/kit_check.py check project --style style --stills project/stills     # -> review/KIT.md, review/kit_blind_*.jpg
```
It looks at every scene, whatever the scene says it is. `BLOCK`: a scene that names no real device of the kit, a font the kit does not have, a remix with a
colour of its own. `look`: a still brighter, flatter or busier than every device. A colour that comes from a real logo or page: `- kit S03: why` in
`review/DISMISSED.md`.

Each remixed scene is on a blind sheet among real devices. Give the sheets to a **fresh reviewer** with one question and nothing else: "Every
picture should come from the same channel. Which one does not, and what gives it away? One number, or none." Do not say that something is new. Write the answers
in `review/KITBLIND.md` (`- sheet 1: 4 | flat white ground, thin letters`), then `python "$S"/kit_check.py judge project`. A scene that was picked out
gets what was named fixed, once, and one new sheet.

## 2. The mix

Make it while the stills are being fixed, and before the final render: `mix` ends with the voice check, and a mix that fails gets no receipt, so the finish refuses it.

```bash
python "$S"/mix_audio.py mix --audio-sources build/audio-sources.json --voice build/voice.wav --timeline project/timeline.json \
  --music audio/music1.mp3 --music audio/music2.mp3@312.5 --cues audio/cues.json --sfx-dir audio/sfx \
  --target -16 --fade 3.5 --black 1.0 --out build/mix.wav --stems build/stems
```

**The user wants no music** (`run.py music --dir .` shows the answer): leave out `--music`. The rest is the same, the stem `music_ducked.wav` is silent then and the gate takes it.

`audio-sources.json` lists each recording with its origin and licence (more than is heard may stand in it, the voice adds itself); without it the mix is refused
([recorded audio](../references/recorded-audio.md)). Music is not needed everywhere: where the voice or the real sound of the footage carries a scene, let it fade out for 10 to 25 s and come back softly. The defaults put the music 19 dB under the voice and the effects 18
dB under it; the check refuses an effect that comes closer than 12 dB (R31). Use the reference's measured levels when they differ, and its loudness for `--target`.

## 3. The render

Book the last version first; the film must be newer than the project. Pick one of the two:

**On this machine.** Works on a normal PC with a graphics card:

```bash
python "$S"/fast_render.py project --out project/renders --look $STYLE/look.json --audio build/mix.wav \
  --final out/final.mp4 --send out/final_1080p.mp4 --prelook out/final_prelook.mp4
```

It takes over from the `--watch` of step 4, so most of the film is there already. The look (`look.json`: `fringe`, `png`, `grade`, `vignette`, `grain`), the fade and the copy to send are made per piece, and the join is a copy:
after a fix call it again, only the changed seconds are filmed. It writes the arrivals and `index.html` of the scenes as they are now and says how many pieces it films (the checks read what `book` writes, so book as well). During the reviews `--watch --stay` keeps it ready. A kit without `look.json`, and films of `local_render.py`, go through
`finish_film.py project --renders project/renders --audio build/mix.wav --vignette 0.35 --grain 2 --fade 3.5 --black 1.0 --out out/final.mp4 --prelook out/final_prelook.mp4`.

Exit 1 means a file did not load: it is named, repair it and call the command again, finished pieces are kept. Exit 3 means a scene needs
HyperFrames' own player: use the slower way, `local_render.py project --out project/renders --parts 12 --at-once 3 --workers 3` (`--only 4,7` makes
parts again, `--resume` keeps finished ones, also in `motion_blur.py`).

**Somebody works on this computer meanwhile**: `python "$S"/lib/priority.py power light`. Every script reads it, `power normal` ends it.

Run both in the background. Measured on a laptop with an RTX 4060: 30 seconds of film in 70 seconds with 5 browsers (the switch and the free memory decide how many), so about 10 minutes for 4 minutes of film. After a fix only
the changed pieces are made again. A range (`--range 1:02.5 1:07.5`) gets its own `--out`.

**On a rented GPU host.** Faster, costs money, and is only started if the user agreed to it: [render hosts](../references/render-hosts.md#the-three-commands-of-step-5).

`--vignette`, `--look-png`, `--grain` and `--grade` take the values measured in `STYLE.md`; leave out what the
reference does not have. They are applied here and not in the pages, so they never jump at a cut.

## 4. In motion, before anybody sees it

This is for every render that leaves your hands: the film, but also a preview of 20 seconds. It takes about a minute; `--only ID,ID` after a fix reads just those scenes.
Effects or test scenes shown before the film go out as one file per style, joined one after the other, with the voice and its quiet music: loose silent
clips cannot be judged.

```bash
python "$S"/motion_check.py out/final.mp4 --project project --scenes project/shots.json --words build/words.json --voice audio/voice.wav --out review/motion
python "$S"/picture_check.py out/final.mp4        # rule R23; a film rendered in parts: give every part, in order
```

It measures what goes wrong only while things move (rules R4, R15 to R18, tilted bars of R26) and makes sheets with one row per event: each arrival,
box, camera jump and scene end, from 0.1 s before it to 1.1 s after it. **Look at every sheet.** Per row: does the thing arrive whole?
Does the box wait for its target? Does the ground keep its black? Does text ever leave its strip? Does the picture leave, or is it
cut off? Is everything still there in the last half second before each scene end? Fix first, show after. In `BYEYE.md`, write a `## Motion` section with one line per scene saying what you saw.

## 5. Does it feel like the channel

```bash
python "$S"/fingerprint.py gate out/final.mp4 --ref $STYLE/fingerprint.json --out review/fingerprint.json     # numbers in range?
python "$S"/fingerprint.py blind out/final.mp4 --ref REFERENCE.mp4 --out review/blind                          # unlabelled strips
python "$S"/lib/camera_pace.py REFERENCE.mp4 --ours out/final.mp4 --out review/camera                          # is our camera as alive as theirs?
```

- **The gate** compares the whole film with the channel: worlds per minute, share of long stays, dark, pale and coloured picture. A value out of
  range names a cause to look for: too many worlds = scenes too short, too much colour = raw footage without the channel's grade. A short extract can be
  out of range because it holds one world only.
- **The camera**: for every kind of channel, films made in code too. Five numbers of both films; each one that is off comes with a sentence that says what to type.
  Run it on the first test clip already: a camera three times too slow is an hour's work there and a new film at the end. Look at the three strips of theirs it writes.
- **The blind test**: a fresh agent gets the strips of `review/blind` and nothing else (not the key, not your notes, nothing about what you already suspect; pick reference passages on a subject close to the film's when you can, or the subject alone
  gives ours away), sorts them into "the channel"
  and "somebody else" and says what gave it away. Write its answer in `review/BLIND.md`, open the key, and end with `Verdict: ...`. What gave
  ours away goes into the one fix pass.

## 6. The end review, once

Run these three on the same file, at the same time:

```bash
python "$S"/qa_gate.py out/final.mp4 --project project --timeline project/timeline.json --out out/qa_gate \
  --voice build/stems/voice.wav --music build/stems/music_ducked.wav --sfx build/stems/sfx.wav --vignette-free out/final_prelook.mp4
python "$S"/stills_check.py check project --video out/final.mp4 --out review/fidelity
python "$S"/qa_gate.py review --video out/final.mp4 --out review/sheets
```

(Leave `--vignette-free` out when the pre-look file was not made.)

1. **You**: view every sheet in `out/qa_gate/cut_strips/` (the frames around each cut), every
   `review/fidelity/pairs_*.jpg`, and listen to the whole mix once. Watch the film at normal speed: rhythm, abrupt
   cuts and unfinished devices do not show on stills.
2. **In a timed film** the reviews were made before, 2 or 3 standing reviewers, 4 to 6 accepted scenes at a time (`assets/film_starter/REVIEWER.md`, from minute 15 on; `python shots/film.py review next` gives them their page and sheets). Nobody checks a stretch twice:
   you put their lines into `review/FRESH_REVIEW.md` with `FIXED` or `OPEN`, name the changed scenes under `## Fix pass` of `BYEYE.md` (point 5 of section 7), and look at those scenes and the joins in the finished film. Otherwise **a fresh reviewer** gets `review/sheets/`, the pair sheets, the checklist
   [finish review](../references/finish-review.md), the finish rules and one line saying what the film is about.
   Nothing about how it was built. They write `review/FRESH_REVIEW.md`: one line per finding, with the time, what a
   viewer would see, and `OPEN`.
3. **The gate's list**: for each blocker look at the frame. What it means and which hits are usually false:
   [editing qa](../references/editing-qa.md).

For the questions no script can answer, make the by-eye sheet and fill every cell with `ok`, `-` or `OPEN: what is wrong`:
`python "$S"/stills_check.py byeye project --out review/FINISH_BYEYE.md`. An effect scored under 4 out of 5 is fixed or
replaced. `run.py` wants an answer for every shot; running the command again keeps the answers you gave.

Write `review/BYEYE.md`. It names every sheet you viewed, and has a `## Findings` section with your own findings, the
reviewer's and the gate's, each marked to fix or to leave with the reason. Dismiss false gate hits in
`review/DISMISSED.md` with the image (`- halo 16.03: card fade-in, not a glow (review/look/16.jpg)`).

Decide by one question: would someone watching at normal speed notice? If yes, fix it. If no, leave it.

## 7. The one fix pass

1. Group the findings by cause. Five badly fitted boxes are one fault in one device.
2. Fix the devices and shots, book again, take stills of the fixed moments, run `stills_check.py check` again on them, and
   look at them. If a still shows the fault again, correct it now, before rendering.
3. Render again and finish (section 3). Mix again only if the timing or the sound changed.
4. Extract the fixed moments from the new film into `review/fixes/` and look at them. For a cut or a movement, take a
   strip: `python "$S"/analyze.py frames out/final.mp4 --at 192.4 --span 1.5 --fps 10 --out review/fixes/s061`. Run `motion_check.py` on the new
   film too: it is a one-minute check of the render, not a second review.
5. In `BYEYE.md`, add a `## Fix pass` section that names these images, with paths relative to `review/`
   (`fixes/s061.jpg`), change `OPEN` to `FIXED` in both review files, and update the cells of the
   fixed shots in `FINISH_BYEYE.md`. `run.py` then accepts the gate, the pair
   sheets and the review made before the fix.

There is no second gate and no second reviewer. If something is still not right after the fix pass, tell the user what
and where. The exception is a fault that makes the film unfit to show (a black stretch, a missing sound, a shot that
did not render): that is always repaired.

Routes A and B do not have this shortcut in `run.py`: there the gate has to be newer than the film, so run it once more
after the fix render. Unchanged shots come from its cache.

## What good looks like

The pair sheets could be shown to the user without comment. The list left open is short, and nothing on it is visible
at normal speed.

## Common mistakes

- **Rendering to find layout faults.** Stills find them in a tenth of the time.
- **Fixing the flagged second instead of the cause.** The same fault then remains in four other shots.
- **Fixing every flag.** Over-correction damages good shots and uses up the time for the real faults.
- **Showing a clip after looking at stills only.** The chat text that leaves its strip for half a second, the box drawn before
  its window opens: the user sees them first.
- **Judging cuts from stills.** Abruptness is a matter of time: watch the transitions play.
- **Changing the end of the film in one tool only.** `--fade` and `--black` must be equal in the book, the mix and the
  finish.

## Done when

`run.py status --dir .` shows `audit` to `byeye` done, no line in the review files says `OPEN`, and you have watched the
final file from start to end. Next: [6-deliver.md](6-deliver.md).
