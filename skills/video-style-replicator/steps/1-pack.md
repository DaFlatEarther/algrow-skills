# The pack job: the style pack (the brand kit)

**Goal.** Turn a reference channel into a set of reusable effects ("devices") that look and move like the originals, each with a clear note on
when to use it. An effect is anything that comes back with a rule: a title treatment, a framed screenshot, a counter, a transition, a camera move
on a card.

**You need** a channel link (or 2 or 3 of its videos) and nothing else. `S="<skill_dir>/scripts"`, commands from the job folder.

```bash
python "$S"/run.py start --dir work/<slug>-pack --job pack --ref CHANNEL_URL --effects 40      # the 40 most used effects: a setting, not a limit. Any number, or `all`
```

**You leave behind** `reap/` (the channel's videos and the list) and `style/` (the kit):

```
style/DNA.md, fingerprint.json     the channel as a whole, in words and in numbers
style/parts/<ID>.json              one source per effect: moment, when, needs, not when, look, call
style/pack/devices/<id>.py         one function per effect: content in, shot out        style/pack/compositions/<name>.html   its demo with real content
style/pack/assets/, material/      fonts, icons, pictures                                style/proof/<ID>/                     film and strip beside the original
style.json, STYLE.md, BREAKDOWN.md, proof/PROOF.md, ASSETS.md, COMPARE.md, pack/README.md      made from the parts by `pack merge`: nobody writes these by hand
```

**One hour with 6 to 8 builders** ([the hour of the kit](../references/kit-hour.md): who does what at which minute, how to look at a strip, what cost the most time); alone it takes several. The hour never decides
which effects are built: a slow computer takes longer, and you say so.

## 1. From the link to the list (10 to 15 minutes)

`run.py` checks: `setup`, `list`.

```bash
python "$S"/analyze.py pack material get --bg --into style/pack       # first minute: real demo material (clips, photos, cut-outs, pages, logos), fetched once per computer
python "$S"/analyze.py channel start "CHANNEL_URL" --out reap --subject "words of the films' usual subject"     # picks the videos, asks for all files together, first sheets after 2 or 3 minutes. No subject known: leave --subject out, never wait for it
python "$S"/analyze.py channel start --out reap --wait                # until it says WRITE THE LIST NOW
```

It downloads through Algrow when that works. With an Algrow key the user's own connection is used only after their yes: when the command stops with ASK THE USER NOW, ask. Without a key it uses that connection, slowly ([youtube access](../references/youtube-access.md) when it is blocked). Files the user has:
`channel look FILE...` does the same from the disk.

**One era, one format.** A channel changes its look every year or so. Keep the videos that share the newest look and one format, drop the others. Effects of two eras in one kit are the main reason
a film "doesn't feel like them".

**Look, then write the list.** `reap/candidates_1..3.jpg` show groups of moments that look alike, with how often they come back. They miss small things: name tags, labels with arrows, caption
strips, glitches, cut-outs with a label. So also skim the time sheets `reap/look/V*.jpg` of two videos from start to end. Write `reap/effects.md`, most used first (the rules for one effect or two stand on top of
the file):

```
D07 | post_card | VIDEO_ID@4:12.3-4:15.6 | 11 | a post on a dark blurred ground, words marked on the voice | main
```

**Then find out what the pictures are FOR.** The sheets show how the channel looks; `reap/said/V1_1.jpg` (made by itself, or `channel said --out reap`) shows every picture with the words spoken over it. Read two
videos like that from start to end. For ten pictures say why they stand there: the noun itself, its price, the proof, a joke the voice does not tell, "but". And look for the **running object**: the one thing a whole film hangs on, that
comes back again and again and has changed each time (a sum that shrinks, a line of years, a road with stages, a list that fills). It goes to the top of the list. A kit with forty good cards and without these two does not feel like the
channel, and nobody can say why.

```bash
python "$S"/analyze.py channel moments reap/effects.md --out reap     # per effect: sharp clip, still, strip with one row per second, a proposal for its box
```

It writes the full video ids into the list; read the list again before you change it by hand. Look at `reap/stills_*.jpg`: is it the right second, is the box round the effect and nothing else? Correct the lines and run it again (4 seconds when little changed). A card on a moving ground needs
`box=x,y,w,h` (shares of the frame) at the end of its line. A wrong second costs a builder ten minutes. Then once: `channel missed reap/effects.md --out reap`, one page of pictures that no line explains.

**The look of the whole picture** (shaded corners, grain, lens fringes) is measured, not guessed, as soon as the sharp clips are there:

```bash
python "$S"/lib/film_look.py measure style          # 2 to 4 minutes, in the background -> style/look.json and style/look/look_sheet.jpg: original | ours without | ours with
```

The film takes that file (`--look`), plain footage gets its corners from it. Builders do not draw again what it lays over everything. Run it **once more when the effects are filmed**: it compares each one with its original and takes off what
they shade themselves, so that nothing comes twice. Look at the sheet: the right column may not be darker than the left one.

**Made in code?** (a cartoon, 3D figures, toys, paper: pictures that are made, not filmed) `channel start` says so when it can measure it and proposes a technique with its reason; 3D with soft light it cannot measure, so look at `reap/drawn.jpg` yourself. Yes: read
[code-made channels](../references/code-made-channels.md) and follow it: `- drawn: NN %` and `- engine: NAME` under Materials, `drawn.py study` for the numbers, `drawn.py init`, one still beside theirs, then four, the user sees them. Then the list of [drawn animation](../references/drawn-animation.md), 3: 24 to 30 entries of nine kinds (look, cast, sets, props, moves, jokes, transitions, camera, sign), `drawn.py demo`, `compare.py prove`,
review, reel and `finish` as below. Only some parts of a channel of footage are made: the normal list, `drawn.py demo` for those.

## 2. The channel on one page (`style/DNA.md`)

Write it while the sheets are open; it decides which effects matter, and every film is planned from it. `python "$S"/fingerprint.py measure reap/full/*.mp4 --out style/fingerprint.json` gives the numbers, in the background.

- `## Era`: which videos, which look, what was left out.
- `## Materials`: what the pictures are made of, one line each with its share of the time, counted and not guessed (`python "$S"/materials_check.py sheet reap/full/*.mp4 --out reap`: 120 numbered pictures; say in `reap/what.txt` which number is what; `materials_check.py count reap/what.txt` gives the lines; 3 minutes): `- footage: 40 %`, `- pages: 20 %`, `- people: 15 %`, `- sentence: 10 %`, `- place: 15 %`, `- 3d: none`. Names may have several words (`- white stage with cut-outs: 12 %`). Films are checked against it (rules R21 and R37): name every kind of flat thing the channel shows often (slips of paper, phones, charts), or a film may have hardly any.
- `## Worlds`: the 3 to 6 grounds the channel lives in, with exact colours, light, what stands in them, their share of the time.
- `## Running object`: what carries a whole film, when it is first seen, how it has changed each time, how it ends the film. `- returns: every 35 s`. No such thing: `none: why`, after two whole videos.
- `## Word and picture`: how many words a picture gets, and why each kind of picture stands on its words, with three or more real lines in quotes and what was shown on them.
- `## Humour`: `- humour: none` (under one amusing place a minute) or `- humour: 4 a minute` with the ways and their timing ([funny beats](../references/funny-beats.md), last part): films are written with it, and their plan is read for it.
- `## Editing`: which of [ten ways of cutting](../references/cuts-that-carry.md) the channel uses and how often: `- acts: 2.9 a minute | the thing that is bought turns green in its shape`, or `- editing: plain cuts`.
- `## Pace`: `23 cuts a minute` (the number of `channel start`, of the videos you copy; the plan and the finished film are measured against it), places per minute, how long it stays, how often something is added inside a place, how a chapter opens, whether lists speed up. `- pictures with words: 1.2 s`: the shortest time something to read stands (without it: 1.5 s).
- `## Type`: which font does which job, sizes, how text arrives.
- `## Finish`: true or lifted black, glow, screen texture, grain, vignette, how a marker looks, how one picture becomes the next.
- `## Camera`: glide, cut, push; one direction or not; does it ever stop.
- `## Scenes`: 8 to 12 real scenes, `### name VIDEO@m:ss-m:ss`: the ground, what is added on which word, the camera's path, the last image. The recipes of the film.
- `## Sound`: `python "$S"/analyze.py soundtrack reap/full/*.mp4 --out style/sound.json` prints it, half a minute a video: how far music and effects lie under the voice, pieces of music, dead stops and dead air a minute, the share without music. You add what no number
  knows: what one piece belongs to and on which words it stops, `- effects: 12 a minute | their kinds`, `- its own sound: the purchase = a till, 48 times` (`--like SECOND` finds them all). How a film uses it: [music and sound](../references/sound-design.md).
- `## Common ground`: what 6 to 12 videos share, as spreads. `channel start` measures them in the background; read two of them phrase by phrase against the pictures (one agent a video), then write the page:

  ```bash
  python "$S"/analyze.py common pairs NAME --out reap            # strips and phrases of one video; the lines to fill in: reap/common/NAME.rows
  python "$S"/analyze.py common page --out reap --style style    # the section, its numbers as lowest and highest. Yours: the lines under `### In words`
  ```

  This is what gives a new film the same feel and pace, and every writer reads it: [common ground](../references/common-ground.md) holds the questions and what to do with fewer videos.
- `## Ending`: the last 20 s of two or three videos: what stands there, how it leaves (a word, an end card, a last picture that fades). `- hold: 1.5 s`: how long the last picture stands after the last word.
- `## Never`: what this channel does not do.
- `## Voice and script`: words per minute, share of pauses, sentence length, how it opens and closes, tone. No cloning.

**Tell the user now** which effects cannot be made here (photoreal people in 3D, a presenter without their own take: with one, [creator mode](../references/creator.md)) and what you do instead, then go on without waiting.

**Two things are never copied as they are.** What the channel leaves crooked at rest stands straight here (R39): keep its paper, its torn edge, its shadow and the turn while it lands. A mascot, or a figure that wears the channel's logo or name,
is the channel's own: the kit gets a figure of its own for the same part, in the same place and size, from a real photo of a thing. Say both in the same message.

## 3. Make the kit, settle what is shared, hand out the effects

```bash
python "$S"/analyze.py pack init reap --out style --name "Own name"       # a name of your own, never the channel's; again after new lines in the list, it only adds
```

It writes a part for each effect, `BUILDER.md` (the builders' one page) and, in `pack/devices`: `common.py` (ground, page with focus and marker, typing on the word times, words out of a blur, marker, curves, card, cut-out, a camera that never stops),
`kit.json` (every value of the channel in one place) and **the shelf**: 21 ready effects of the families most channels use (`python style/pack/devices/shelf.py` lists them).

Before anybody builds, the lead alone does this:

1. **Fonts, colours, marker, ground, camera** into `kit.json`, font files into `style/pack/assets/`. Compare a font on lines that hold M, I, i, l, t, 0 and 1: `analyze.py text font CLIP --at S --box x,y,w,h --text "EXACT WORDS" --out look/font` (`reap/fonts.jpg` shows
   where to look; the box must hold whole words, not half-typed ones, that stand straight on a plain ground: tilted or handwritten ones give a sure-looking wrong answer; letters with a line round them: `--polarity outline`). Then look at `font_eye.jpg`, theirs above the same words in each candidate: your eye decides, not the score. One wrong font spoils forty effects.
   A dark ground with a surface: `kit.json` `dusk.picture` names one of the real surfaces of the ready material (`ground_dust`, `ground_wall`, `ground_cloth`, `ground_paper`).
2. **The shelf function beside each effect**, from the table in `assets/pack_starter/shelf/README.md`, into the hand-out. Effects without one go to the strongest builders, first.
3. **The hand-out**: 6 to 8 builders with 5 to 7 effects each, all in one go, similar effects together. The brief is `BUILDER.md` with its blanks filled, no essay. At the same time one agent for the sounds
   and one for missing material.
4. **Sound belongs to the kit**, a film only adds the sounds of its own things: `style/sfx_map.json` (which event gets which recorded sound) and **`style/music/`: 3 to 5 pieces with a free licence** that fit the channel
   (`python "$S"/mix_audio.py music TRACKS --ref "reap/sweep/*.mp4"` says FITS, then the ear decides), each with its line in `style/music/LICENCES.md`: file, title, author, address, licence, where it has its pulse.
   Calm before dramatic. Only licences that allow a monetised video (CC0, CC BY; never NC, ND or "personal use"), and never the channel's own track ([recorded audio](../references/recorded-audio.md)). A channel that cuts its music for each gag needs pieces that begin at once and a sound of its own for each thing that comes back.

**One agent alone** does the same in this order: list, `kit.json`, then the effects by family, five in one file and one `prove` call for the five while the next five are written. Never one effect at a time.

## 4. Build and prove

`run.py` checks: `build`, `film`, `faults`. The builder's page says all of this in short, and `<skill_dir>/assets/pack_starter/BRICKS.md` holds every ready call in one line and one finished effect to copy:
a builder reads those two pages, `DNA.md` and `kit.json`, then writes. First proof within 5 minutes.

- Prove one or two effects as soon as they are ready. One camera films for everybody, in the order of the calls: order, then go on with the next effect.
- `FAULT lost-pieces`: a large moving map or page belongs on one canvas or WebGL, not in a big `<img>` under a 3D transform. `WARNING`: the demo is shorter than its moment, make it as long.
- `FAULT not-measured` means nobody looked for cut texts and crops: do what the line says, then the same `prove` line again. Nothing is filmed again.
- Pictures no larger than the page needs: two of 3600x4800 slow the filming of that effect several times.

**Write the effect as a function**, so that the film calls exactly what was proven. From the shelf, a wrapper with the channel's values is enough; the values go into `kit.json` under `"shelf"`:

```python
# style/pack/devices/d12.py
from shelf import *

def money_counter(book, sid, a, b, to, title, **meta):
    """When: an amount is the point. Needs: the number with its source. Not when: two amounts are compared."""
    return counter(book, sid, a, b, to, prefix="$", title=title, ref=("reap/hd/D12.mp4", 1.0), device="D12", **meta)
```

A family that is not on the shelf: `from common import *`, start from the nearest device, everything on screen computed from t in `draw(t)`. `a` and `b` are frames. Content comes in as arguments; sizes, colours and timing stay
inside. Texts, cards, frames and boxes are declared in `meta`, so that every later film can be measured (top of `"$S"/stills_check.py`). The demo call, with the effect's `name` as the shot id, writes
`style/pack/compositions/<name>.html`. It holds real content of the same kind as the original: from `material/`, else real pages and footage. Grey boxes prove nothing.
The film's drafts are written from the function's line and this demo call (`shots/film.py`): one call with every argument written out in it, and names that say what goes in (`clip`, `img`, `size`, `marks`, `head`, `name`, `sub`, `text`, `on`, `end`).

**Prove all effects you work on in one call:**

```bash
python "$S"/compare.py prove style --only D07,D08,D09
```

It films them, lays each under the channel's own moment, measures both and looks for faults. Open every `style/proof/<ID>/strip.jpg`: the large pairs first, then the row where something comes in or leaves. Repair what a viewer
would see and every `FAULT` line, then run the same line once more: only what changed is done again. The numbers say where to look; other words or another picture give a difference on an effect that is right. A FAULT that is none gets one line in
`style/proof/DISMISSED.md` after you looked at the picture. For a curve, a light or a camera path: [measuring](../references/measuring.md).

**The part** (`style/parts/<ID>.json`) is the only text a builder writes. The plan of every film chooses from it, so write it for somebody who has never seen the channel:

- `trigger`: the kind of line that calls it. The function ("states one number"), never the topic or the look.
- `needs`: footage (shape, length, what must be in it), text (the longest that still fits), data, `min_s` (time to enter, be read and leave).
- `not_when`: what looks tempting and fails, with every shape its frame cannot take.
- `call`, `look` (what comes, holds, leaves, with sizes and seconds), `assets` with their addresses, `differs`.

## 5. One review, one reel

`run.py` checks: `review`, `kit`, `recordings`.

1. `python "$S"/run.py review --dir .` makes sheets of originals and rebuilds. Do it **batch by batch, as soon as effects are filmed**: `--only D07,D12,...` takes any that are ready, open rounds do not block the next one.
   Each fresh reviewer gets only the sentence it prints, about 20 sheets each (2 minutes of work). An agent alone answers them itself, from the pictures, and
   tells the user so.
2. Whatever is "different" is repaired in one pass by the builder who knows it, filmed again, and looked at once more. No third round. A repair that needs new material goes to a free agent at once, alone: one such effect kept a finished kit open for 6 minutes.
   An effect that is filmed again after its verdict needs a new one.
3. `python "$S"/analyze.py pack reel style --audio-sources style/audio-sources.json` joins the proof clips: every effect once, on one subject, with its recorded sounds ([recorded audio](../references/recorded-audio.md)).
4. `python "$S"/run.py finish --dir .` makes the kit's pages from the parts and names everything still open in one pass. Lines under "Information" keep nothing open.

Then look at the reel whole, in sheets of its motion (step 5), and say who has listened to it. Give the user the reel, one sheet of all effects beside their originals, the list of what still differs, and the minutes by kind of work from `RUN_REPORT.md`. Close with the words `finish` prints: they check the effects, change what they like, and say when the first video starts. Nobody has to start one now.

## More effects later

40 is a setting, not a limit: a finished kit can grow at any time. After the second film with it `run.py finish` prints the one question to pass on to the user.
Effects the channel does **not** have (the user's own words, another channel, a picture) go in by `run.py idea`: [new effects](../references/new-effects.md). Both can be open at once.

```bash
python "$S"/run.py more --dir .                     # what is in the kit, what waits, what the films added
python "$S"/run.py more --dir . --effects 10        # opens it for the next 10; or all, or ids: D41 D45, F2:d07 (made in film 2 for its shot d07)
```

It takes what waits in `style/BACKLOG.md` first (each line there holds the video, the seconds, what it is, main or second). When that is not enough, it names the commands that look
through other videos of the channel (`channel start --more 4`, `candidates_*.jpg`, `channel missed`). A kit that came without `reap/` gets its list back from the parts, and only the
missing moments are downloaded again. Then parts 4 and 5 of this page, for the new effects only:

- Prove with `--only` and the new ids. The finished effects are not filmed or reviewed again, and `finish` stops when one of their files has changed.
- `common.py`, `kit.json` and `theme.css` may only grow: a film started before the update calls them. What is new gets a new name, best in the effect's own file.
- An effect made during a film joins like the others: laid beside a real moment of the channel, proven, reviewed.
- The kit as it was is in `style/kept/`. An update that goes wrong: `run.py more --dir . --undo`.

## What good looks like

- Side by side, somebody who knows the channel cannot say at once which is yours.
- All effects are at the same level. One rough effect among good ones is what people remember.
- Reading only `style/pack/README.md`, you could choose the right effect for ten random lines, and reject two for each.

## Common mistakes

- **A shelf effect with its default look.** The shelf saves the writing, not the measuring: its values must become the channel's, and the strip shows whether they did.
- **A trigger that names the look** ("retro TV effect") instead of the moment. The planner cannot use it.
- **Forgetting shapes.** Vertical footage in a landscape screen is one of the most visible faults: `not_when`.
- **Two forms of one effect as two effects** (left and right, two colours). They are arguments.
- **Taking a bad effect out to be finished.** Rebuild it. When it cannot be made, its part says `"verdict": "cannot"` and why, and the user is told.

## Done when

`run.py finish --dir .` prints FINISHED and you have watched the reel. Every rare effect of the channel as well: [the long way](../references/channel-reap.md#the-long-way-sweep-and-inventory-of-10-whole-videos). If a film follows,
start the film job and open [the plan](2-plan.md).
