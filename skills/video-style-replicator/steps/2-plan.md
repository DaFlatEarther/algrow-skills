# Steps 1 and 2: start, then the plan

**Goal.** A film planned in scenes like the channel's own, in which every line has one clear picture and every device sits on a line it was made for.

**You need** a kit (finished, or being built with `--job both`: its `DNA.md` and its list of devices are enough for the plan) and the user's script or finished voice-over.
From the film's folder: `S="<skill_dir>/scripts"`, `STYLE=../<slug>-pack/style`.

**At the end there is**, in `build/`: `SCENES.md`, `words.json`, `plan.json`, `timeline.json`, `done_by.json`, `voice.wav`, `reference-beats.json`.

**A channel made in code**: 1, 2 and 9 as here. `plan.json` says for every sentence place, who, action, joke, camera, `size` and what comes back ([drawn animation](../references/drawn-animation.md), 4);
`python "$S"/drawn.py plan .` checks it. No shares of footage, no device from a photo.

## Start

**1. Open the job** (`run.py start`, [SKILL.md](../SKILL.md#the-commands)), pass on what it says to ask (its last lines are the first `status` already). With subagents, **send off the material agents in the first minute**
(`assets/film_starter/MATERIAL.md`, [step 3](3-source.md)): they work from the script while you plan, and you plan with what `mat/pages.md`, `mat/footage.md` and
`mat/clips_index.md` already show. A rented render machine, when the user agreed to one: now ([render hosts](../references/render-hosts.md)).

## Plan

**2. The words with their times.** The real voice comes before every picture: a scene built on an estimated word has to be timed again.

- **No script, no voice-over?** Ask for one of the two and wait: this skill writes none.
- **Check the numbers, dates and quotes of the script** before the voice is made (`input/FACTS.md`: `F01 | the fact | source | https://... | sure or shaky | "words of the page to show"`; the page and its words are captured from it). Wrong or without a source: tell the user, they decide.
- **A script?** You make the voice, with the user's voice ID (`onboard.py` shows it; none yet: ask for an ID or an mp3, or send three voices of `voice.py find "calm narrator"`):

```bash
python "$S"/voice.py make input/script.txt --voice ID --try                    # the first sentences, a small paid take: the right voice and pace? A voice you know: skip it
python "$S"/voice.py make input/script.txt --voice ID --out input/voice.mp3 --pace 175    # the whole script, in one take, brought to the channel's words per minute (DNA.md)
python "$S"/analyze.py input/voice.mp3 --transcribe --out analysis/voice       # -> analysis/voice/transcript.json
```

`voice.py` needs the user's Algrow key on this computer. Without it: the voice tool among your own tools, with the same ID and the text of `voice.py text input/script.txt`. No voice tool at all: ask for the recording.
The script is final first: one changed sentence is a paid take again.

Compare the pace it prints with the channel's: within 10 words per minute and 4 points of pauses. `--pace` closes a gap of up to 8 % by itself; a wider one: `--model eleven_multilingual_v2 --speed 1.2` (eleven_v4 ignores `--speed`), or another voice. `--transcribe` takes about as long as the voice itself: run it in the background.
**Pauses are editing**: some channels stop the voice on purpose, for a laugh or to show something, most never do. Only where `Common ground` counts such stops, or the script asks: `[1.4]` in the script, then `voice.py pauses --style $STYLE` (its `-h`). A voice-over the user brings keeps its pauses.
**`## Humour` in `DNA.md`?** Voice, picture and sound of each beat are written together, before the voice: [funny beats](../references/funny-beats.md).

**3. Read the kit**: `$STYLE/DNA.md`, then `$STYLE/pack/README.md` (when, needs, not when, for every device), then sections 2 to 4 of `$STYLE/STYLE.md`. Note the median shot length with p10 and p90, the
share of each kind of shot, the pace of the first 30 seconds, and how long plain footage lasts.

**4. The scenes, before any shot or device.** A scene is one stay in one place of `DNA.md`. `build/SCENES.md`, one `### S01 <first words> - <last words>` per scene:

```
### S02 It began in 1971 - were rare
- Shots: b01, b02, b04
- World: the first shop, old photos on a dark table; 14 s
- Materials: footage 6, photos 5, pages 3
- From: VIDEO@12:28 | the line stops at one date, its object comes down on it
- Running object: the coupon, whole and bright, on "coupon"
```

- **World** and length, after `Worlds` and `Pace`. A new line adds something to the place, it does not change the place.
- **Materials** with their seconds: `footage 9, pages 4`; `python "$S"/materials_check.py $STYLE/DNA.md build/SCENES.md` holds them against the channel's shares (R21, R37). Plan written first: `film.py tables` makes this file out of it.
- **Recipe**: the scene of `DNA.md` it is built like (`- From: VIDEO@9:32 | what is kept of it` lets the checks lay the two side by side). Two in a row never use the same one.
- **Running object**, when `DNA.md` says the channel has one: which one is this film's own choice, made before the first scene; its state here and when it is seen (R35). A channel without one: only when the subject offers a thing that changes by itself.
- **Why this picture**: the word it stands on, and what it does there: shows the noun, puts the number on it, proves it, makes the joke. A picture without such a word goes out.
- **Additions**: what appears on which spoken word. Words, never seconds, so a new voice only moves the clock.
- **Camera**: one path through the scene.

**5. Split the scenes into shots.** First the number: minutes of film x the channel's cuts a minute (`Pace` in `DNA.md`); 15 % either way passes, more is a STOP later. One visual idea each, cut where the channel cuts (`cut_alignment` in `merged.json`), with its spread of lengths, long holds included. For each line, in this order:

1. **What must be seen?** An object, a place, a person, a page: "the store page with its 4.2 rating". "Success" is none.
2. **Footage or a device?** The subject on plain footage carries most films. A device earns its place when the line gives its trigger.
3. **Which device?** Three yes: the line has the function of `trigger` (not a shared word); `needs` can be met (footage of that shape, text that fits, known facts, at least `min_s`); clear of `not_when`.
   Two fit: the one used least recently. None fits: plain footage, or "A line no device fits" below. Never bend the nearest one.

**6. Write `build/plan.json`**, one entry per shot in film order:

```json
{"topic": {"entities": ["<the film's subject>"], "exclude_channels": ["<the reference channel>"]},
 "shots": [
  {"id": "s014", "anchor": "in March the company", "line": "In March the company announced it on stage.", "type": "footage", "role": "footage",
   "reference_device": "D07", "why_device": "announced on stage = trigger; landscape footage exists; the shot lasts 3.4 s", "world": "stage",
   "subject": "the presenter on stage with the product behind them", "text": "March 2019", "transition_in": "cut",
   "real": {"entities": ["<name>"], "event": "<event>", "date": "2019-03"}, "show": "a person on a stage before a screen", "queries": ["<event> keynote stage"], "must": "<name>"},
  {"id": "s015", "anchor": "people queued for hours", "line": "People queued for hours.", "type": "broll", "role": "footage",
   "subject": "a long queue outside a shop", "real": false, "show": "people in a queue on a pavement", "queries": ["queue outside store", "people waiting line street"]}]}
```

| Field | |
|---|---|
| `id` | a key, never a position: the files hang on it. A shot added later is `s014b` |
| `anchor` | the first words of the line as `python "$S"/build_timeline.py --say WORDS.json` prints them (a word heard wrong already stands there as the script writes it) |
| `type` | `footage` and `broll` get clips in step 3 (also a device that holds a clip); `graphics`, `cards`, `photo` do not |
| `reference_device` | an id of `style.json`; none on plain footage or an idea of this film (`new_effect`) |
| `real` | what the line is really about; `false` for a generic line |
| `show`, `queries`, `must` | for every footage shot: what a camera sees; 2 or 3 searches (the thing, its surroundings or use); the name that proves it. Another time: place and years in both. `python "$S"/source.py clips check build/plan.json` names the gaps |
| `text` | the exact words on the screen; the drafts are made from it |
| `page` | `{"name": "store_price", "mark": ["$9.95 a month"], "head": true}`: the name in `mat/pages.md`, the words copied from `captures/NAME.txt` |
| `materials` | in every scene somebody makes: what fills the frame, in the words of `DNA.md` (`"white stage 2, photos 1"`) |
| `world`, `pictures`, `running` | the place it stands in; how many pictures one shot shows; the state of the running object where it is seen |
| `arrive` | how it comes in ([step 4](4-build.md)); written before the cuts are set |
| `edit` | what happens: `"acts: the car turns green"` ([ten ways](../references/cuts-that-carry.md); the channel's stand in `## Editing`) |
| `new_effect`, `again`, `is` | an idea of this film (below); why a person or picture comes back; what an unclear picture is for |

**File names are fixed here**, so that scenes are written while the files are on their way: `clip_<id>.mp4`, `page_<id>.png`, `ph_<name>.jpg`, `cut_<name>.png`, `av_<handle>.png` in `project/assets/`.
A date and the event it introduces belong together, with nothing between.

**7. The ending is a shot like any other** (R14), built as `## Ending` of `DNA.md` says. An older kit without that section: watch the last 20 s of two or three of the channel's videos and write it, with `- hold: 1.5 s`
(seconds of still picture between the last word and the fade; longer: `--tail` of `build_timeline.py` = hold + fade + black).
Room for end-screen cards only when the channel leaves it. Its own fade and black, else 3.5 s and 1 s.

**8. Timeline, voice, check, cuts**, in this order:

```bash
python "$S"/build_timeline.py build/plan.json --words analysis/voice/transcript.json --out build/timeline.json      # stops on an anchor it cannot find
python "$S"/mix_audio.py voice --in input/voice.mp3 --out build/voice.wav --total TOTAL                              # "total" in timeline.json
python "$S"/shotbook.py plan build/plan.json --style $STYLE/style.json --timeline build/timeline.json --voice build/voice.wav --cuts
```

The last line judges the whole list while a change is free: black cards, devices that come back too soon, places a minute, real pictures against made ones, words that are gone before they are read. **It says STOP: change the plan
and run it again.** Too many places is the commonest one: give neighbouring lines one world and let the next picture arrive inside it. Then it moves every cut into a real pause of the voice, once: cuts do not move any more after this.
One audio file per chapter: `--chunks`, see `build_timeline.py -h`.

**9. Close the step.** `run.py status` writes `review/ASK_PLAN.md`: a fresh reader gets it while you start on the material, and changes a wrong picture while that costs a line. It also pairs each designed shot with its measured device (`build/reference-beats.json`): read it once, set `reference_device` where it guessed wrong. Tell the user in a few lines what the film
will show and what cannot match, and store that with the `confirm` line that `status` prints. Next: [step 3](3-source.md).

## A line no device fits

First the kit again: another device, plain footage, or two devices one after the other. When none of them carries the line, remix two or three devices of the kit, never draw from nothing (R29): [remix](../references/remix.md).

## New ideas in the style

The kit is the language, not the text. Before you look through it, ask of each line: what would this channel show if it had never made a video? About two ideas a minute are this film's own (R36), each with a name, seen
again when it can grow: `"new_effect": "N03 route app"`. Ground, type, colours, light and pace are the kit's; only the idea is new ([new effects](../references/new-effects.md), 2). Lay the list of the channel's jokes
(`reap/said/`) beside the plan: none of them comes back, not even with other names.

## Mistakes that really happen

- **One device per line.** Every effect is right and the film feels like a showreel. Devices are parts of a scene; stretches of footage stand between them.
- **Filler and tics**: 46 pills to say "everywhere" where the channel links one logo to three names.
- **Too short to be understood**: it needs 2 s and the line lasts 1.2. Merge lines, or use footage. A fragment of a second between two related shots belongs to its neighbour.
