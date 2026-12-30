# Step 2: the plan

**Goal.** A film planned in scenes like the channel's own, then a timed list of shots in which every line of the narration
has one clear picture, and every device sits on a line it was made for.

**You need** the pack's `DNA.md` and its list of devices (they need not be built yet: with `run.py start --job both` the plan, the sources and
the sound begin with the first list, only the render waits for the finished pack),
the narration as audio (one file, or one per chapter), and a film job started with `--set reap=...` and
`--set style=...` pointing at the pack. Run the commands from the film's job folder. `S="<skill_dir>/scripts"`, and
`STYLE=../<slug>-pack/style`.

**You leave behind** `build/SCENES.md`, `build/words.json`, `build/plan.json`, `build/timeline.json`, `build/voice.wav`,
`build/reference-beats.json`.

`run.py` checks: `setup`, `intake`, `analyse`, `sweep`, `inventory`, `categories` and `spec` (all already satisfied by
the pack, except `confirm spec` for this film), then `plan`.

**The material starts now, not after the plan.** With subagents, hand out `assets/film_starter/MATERIAL.md` in the first minute: pages, downloads, photos and sounds are fetched from the script and
`input/FACTS.md` while you plan. You plan with what `mat/pages.md`, `mat/videos.md` and `mat/clips_index.md` already show, and nobody waits for the last file.

**A channel made in code**: script, voice and word times as below; `plan.json` says for every sentence place, who, action, joke, camera, `size` (far, whole, half, face, thing) and what comes back ([drawn animation](../references/drawn-animation.md), 4), `python "$S"/drawn.py plan .` checks it. No shares of footage, no device from a photo.

## Actions

**1. Time the words.** The real voice comes before everything: an event placed on an estimated word is wrong by up to a second, and every
scene built on it has to be timed again.

```bash
python "$S"/analyze.py VOICE.mp3 --transcribe --out analysis/voice       # -> analysis/voice/transcript.json
```

The skill does not make a voice, and a film cannot be built without one: the cuts are timed on its words. If the user has
only a script, ask for the recording.

Compare the two numbers it prints with `Voice and script` in `DNA.md`: within about 10 words per minute and 4 points of pauses the film
gets the channel's rhythm. A voice that speaks fast and then stops for long breaks the rhythm of every scene, whatever the pictures do: say so and
ask for another take or voice before building.

To make a pause longer, split the recording in the middle of a real silence (measure the level: below -50 dB for 0.1 s or more), never at a
time taken from the transcript: those times are off by up to 0.3 s, and a split inside a word makes the voice stutter.

**2. Read the pack** before writing any shot: `$STYLE/DNA.md` first (the worlds, the pace, the storyboarded scenes, what
the channel never does), then `$STYLE/pack/README.md` (when, needs, not when, for every device) and
sections 2 to 4 of `$STYLE/STYLE.md` (pace, shot mix, camera). Note four numbers: the median shot length with its p10
and p90, the share of each shot type, the pace of the first 30 seconds, and how long a stretch of plain footage lasts.

**3. Plan the scenes, before any shot or device.** A scene is one stay in one world of `DNA.md`. Write `build/SCENES.md`, one
`### S01 <first words> - <last words>` per scene:

- **World** and length. The lengths and the share of each world follow the `Pace` and `Worlds` sections. If the channel stays
  15 seconds in one dark room, so does the film: a new line adds something to the room, it does not change the room.
- **Materials** with their seconds: `footage 9, pages 4`. Then `python "$S"/materials_check.py $STYLE/DNA.md build/SCENES.md` compares the film with
  the channel, names what is far from its share and stops on a material the channel does not have (3D above all), too little footage, or too many built places (rule R21).
- **Recipe**: which storyboarded scene of `DNA.md` it is built like. Two scenes in a row never use the same recipe.
- **Additions**: what appears on which spoken word, one line each. Times are given as words, never as seconds, so a new
  voice only moves the clock.
- **Camera**: one path through the whole scene, one direction at a time.
- **From** (helps, not required): the reference moment it is built after, `- From: VIDEO@9:32 | C67 | what is kept`, with the pack device or `custom`.

**Density does not fall with length.** About five scene ideas a minute (a new thing to look at, not a new effect), or the channel's own number when
`Pace` gives one. A 10-minute film needs about 50 of them: when the list is short, find more real pictures, do not stretch the scenes you have.

**Check the facts of the script** before the voice is made: every number, date and quote on screen has a source written in the scene, and a line
without one is changed or dropped.

Then read the list as a viewer: could these be scenes of the channel's next video? A channel that cuts to a new picture every
two seconds gets scenes of one or two shots; that is also a pace, and `fingerprint.json` says which one it is.

**4. Split the scenes into shots.** One visual idea per shot, cut where the reference cuts (`cut_alignment` in
`merged.json`: sentence starts, stressed words or music). Take the lengths from the reference's distribution, not from
its average: a few long holds among quick shots is part of a style. When the subject of the picture changes, start a
new shot.

**5. Choose the picture of each line, in this order.**

1. **What must be seen?** Say it as an object, a place, a person or a page: `"subject": "the store page with its 4.2
   rating"`. "Success" or "growth" is not a subject.
2. **Is it footage or a device?** The real subject on plain footage is the backbone of most films. A device earns its
   place when the line gives its trigger.
3. **Which device?** Go through the usage entries with three questions. A device needs three yes answers:
   - Does the line match `trigger`? The function must match, not a shared word.
   - Can `needs` be met: will footage of that shape exist, does the text fit, are the facts known, does the shot last
     `min_s`?
   - Is it clear of `not_when`?
4. **If two devices fit**, take the one used least recently. **If none fits**, use plain footage of the subject. When
   the line needs a picture that neither footage nor the pack can give, plan a new device (below). Do not bend the
   nearest device to the line: this is the mistake viewers notice first.

**6. Write `build/plan.json`**, one entry per shot in film order:

```json
{"topic": {"entities": ["<the film's subject>"], "exclude_channels": ["<the reference channel>"]},
 "shots": [
  {"id": "s014", "anchor": "in March the company", "line": "In March the company announced it on stage.",
   "type": "footage", "role": "footage", "reference_device": "D07",
   "why_device": "announced on stage = trigger; landscape keynote footage exists; shot lasts 3.4 s",
   "subject": "the presenter on stage with the product behind them", "text": "March 2019",
   "real": {"entities": ["<name>"], "event": "<event>", "date": "2019-03"},
   "queries": ["<event> keynote stage"], "transition_in": "cut"},
  {"id": "s015", "anchor": "people queued for hours", "line": "People queued for hours.", "type": "broll", "role": "footage",
   "subject": "a long queue outside a shop", "real": false, "queries": ["queue outside store", "people waiting line street"]}
 ]}
```

- `anchor` is the first words of the line exactly as transcribed, wrong names included; the timeline is cut on them. `python "$S"/build_timeline.py --say WORDS.json` prints the transcript as sentences with seconds.
- `"is": "the joke of the chapter, seen to its end"` only where the picture does not explain itself: reviewers read it. `"again": "why"` when the film returns to a person or a picture on purpose.
- `real` names what the line is really about, or `false` for a generic line. Step 3 searches with it.
- `type` decides the search: `footage` and `broll` lines get video candidates in step 3; `graphics`, `cards` and `photo`
  lines do not. A device that holds a clip is `footage`.
- `reference_device` is an id of `style.json`. Leave it out on plain footage.
- `"world": "desk"` names the place the shot stands in, the scene of `SCENES.md` it belongs to. Shots in a row with the same name are
  one place: things come and go in it, the ground stays.
- **The plan fixes the names of the files**: `clip_<id>.mp4`, `page_<id>.png`, `ph_<name>.jpg`, `cut_<name>.png`, `av_<handle>.png` in `project/assets/`. Scenes are written with these names while the files are still on their way.
- A scene that shows a page names it, with the words to mark: `"page": {"name": "variety_moviepass_price", "mark": ["$9.95 a month"], "head": true}` (`head`: the headline too; a list for several pages). The name is
  the one in `mat/pages.md`, the words are **copied from `captures/NAME.txt`**, never from memory: `python "$S"/material.py crops build/plan.json` cuts the pieces of all scenes in one call and gives the box of each mark.
- **Ids are keys, never positions.** All sourced files hang on them. When you add a shot later, give it a new id
  (`s014b`) and never renumber.
- A date and the event it introduces belong together: put the event directly after the date, with nothing between.

Every footage shot also gets what the clip search needs, here or in `build/searches.json`: `show` (what a camera sees), 2 or 3 `queries` (the thing itself, then its surroundings or its
use) and `must` (the name that proves it is the right one). A line about another time: place and years in both ("Milan street, 1930s"). `python "$S"/source.py clips check build/plan.json` names the shots without them. Anonymous people only when the line speaks of people in general.

**7. Check the mix** on the whole list before timing it, and before any shot is written (changing the plan is free now). `python "$S"/shotbook.py plan`
prints black cards, repeated devices, date cards, the share of real pictures and how often the place changes, from `plan.json`; answer its warnings by eye:

- each device at most at its measured rate (`per_min`); when the script has more triggers than that, keep the strongest
  moments and give the others footage or another device;
- never the same device twice in a row, and not again within the next 2 to 6 shots (a larger pack means a wider gap);
- places: "the plan changes place 16 times a minute, the channel 4 to 11" is the fault a viewer feels first (every line a new
  picture, nothing lasts). Two whole films were built that way because it was only measured at the end. Give neighbouring lines one
  world and let the next picture arrive inside it;
- at least half as many *different* devices per minute as the reference shows device shots per minute.

`shotbook.py` blocks on these in step 4. Fixing them now costs nothing.

**8. Build the timeline and level the voice.**

```bash
python "$S"/build_timeline.py build/plan.json --words analysis/voice/transcript.json --out build/timeline.json
python "$S"/mix_audio.py voice --in VOICE.mp3 --out build/voice.wav --total TOTAL      # "total" in timeline.json
# one audio file per chapter: write build/chunks.json (format: build_timeline.py -h), then
python "$S"/build_timeline.py build/plan.json --chunks build/chunks.json --out build/timeline.json
python "$S"/mix_audio.py voice build/voice_layout.json --out build/voice.wav
```

**Then put the cuts into the voice's pauses, once, before any scene is written:**

```bash
python "$S"/shotbook.py plan build/plan.json --style $STYLE/style.json --timeline build/timeline.json --voice build/voice.wav --cuts
```

A transcript gives a word's start up to 0.7 s wrong, so cuts taken from it fall on the last word. This moves each cut to just before the next word, inside the real pause, and writes `build/done_by.json`:
the second at which everything in a scene must be complete. Write `arrive` in the plan before it, because an arrival needs room after the last word. Cuts do not move any more after this.

**Design the ending here; it is a shot like any other.** Watch the last 20 s of two or three reference videos and take the
ending they share: a subscribe word on black or on the last image, credits, an end card, or a last picture that fades.
Then plan the last shot around the script's last line: the picture says that line, holds after the last word, and the
reference's closing element comes in on the hold. Rules:

- Write it in `style.json`: `"ending": {"kind": "subscribe word", "hold": 1.5, "evidence": "VIDEO_ID@TIME"}`. `hold` = seconds
  of still picture between the last word and the fade. For more than 1.5 s, give `build_timeline.py` `--tail` =
  hold + fade + black. `shotbook.py` refuses a film that holds less (1.5 s by default).
- Leave the 5 to 20 s that YouTube's end-screen cards need only when the reference does.
- Never the same outro on every channel, and nothing the reference would not show.

Use the reference's fade and black too. When nothing is measured, 3.5 s of fade and 1 s of black. Pass the same `--fade` and `--black` to `build_timeline.py` now, and later to
`shotbook.py`, `mix_audio.py mix` and the finish.

`build_timeline.py` stops on an anchor it cannot find and prints what the transcript says there. It also names shots that are too short, a last card that has nothing to do with the last line, and a kind of picture
that comes too often.

**9. Check the pairing.** `python "$S"/run.py check plan --dir .` writes `build/reference-beats.json`: each designed shot
with the measured device it will be compared with. Read it once. It also guesses devices from words in the lines, and
those guesses can be wrong; set `reference_device` explicitly where it guessed badly.

Tell the user in a few lines what this film will show and what cannot match, then
`python "$S"/run.py confirm spec --dir . --how "..."`.

## A line no device fits

First try the kit again: another device, plain footage of the subject, or two devices one after the other. When none of them carries the
line, **remix, never draw from nothing** (rule R29). A scene that comes out of your own head is what viewers notice first, however clean it is.

How, step by step (`kit_check.py sheet`, `kit_check.py brief`, what a remix may change, how it is named and kept): [remix](../references/remix.md). In short: two or three devices of the kit as parents, the main one's code copied and changed only where the line needs it,
no font, colour, card shape, shadow or ease that the kit does not have, its still beside `parents.jpg`, `device_source="derived"` in the shot. Remix when a line needs it, not to add variety.

## What good looks like

Read only the `line` and `subject` columns, aloud. Each pair makes sense without explanation. Reading only the
`reference_device` column, you see a varied sequence with stretches of footage between, not a parade of effects.

## Common mistakes

- **Redrawn evidence.** The reference films real software, pages and games with their clutter; a tidy redraw with only the needed
  words looks like somebody else. Redraw only what cannot be captured.
- **Filler.** The reference links one real logo to three pills; the copy scatters 46 pills to say "everywhere". Use 46 real names, or three.
- **A pack effect made again from memory.** The date line came back without the logo that stood on it. Call the device.
- **A tic.** A small label, arrow or frame seen once in the reference and then put on every scene.
- **One device per line.** Every effect is right and the film still feels like a showreel. Devices are parts of a scene.
- **Matching on a word.** "Television" in a sentence about sales is not a reason for the TV frame.
- **Choosing the device first and looking for footage to fill it.** That is how a vertical clip ends up in a landscape
  screen.
- **A text list of things that could be shown.** A line that names features, places or products shows them, one after the
  other. A list card only where the reference uses one for that kind of line.
- **Two ideas in one shot.** The picture then fits one half of the line.
- **A device too short to be understood.** If a viewer needs 2 seconds to read it and the line lasts 1.2, merge lines or
  use footage.
- **A one-second fragment between two related shots.** It reads as an editing error. Attach it to a neighbour.

## Done when

`run.py check plan --dir .` passes, every shot has a `subject`, and every `reference_device` has a `why_device` that
answers the three questions. Next: [3-source.md](3-source.md).
