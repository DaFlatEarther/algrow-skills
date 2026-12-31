# New effects in a finished kit

A kit holds what its channel does. Sooner or later its owner wants something the channel never did: "a table like this, but in my style", "I saw this on another
channel", "coins that pile up next to the number". This page is that road. More effects of the *same* channel go another way:
[the pack, More effects later](../steps/1-pack.md#more-effects-later).

Do not make a form out of it. The person says what they want in any words, sends a link or a picture, changes their mind; you do the rest. They see three things: what
there is to choose from, two drafts, the moving clip. Nothing joins the kit before they said yes to the clip.

`S="<skill_dir>/scripts"`, KIT = the folder of the kit, or of a film made with it. When you do not know what comes next: `python "$S"/run.py idea --dir KIT`.

## 1. What they want

| they have | you run |
|---|---|
| words: "a countdown that runs fast and brakes at the end" | `python "$S"/run.py idea --dir KIT "their words"` |
| a link, of a channel or of one video | `python "$S"/run.py idea --dir KIT --from LINK` |
| that video as a file, when it cannot be downloaded | the same with the file: `--from "D:/videos/their video.mp4"` |
| a picture or a clip | `python "$S"/run.py idea --dir KIT "what they mean by it" --picture FILE` |
| nothing yet: "I want more, propose something" | look at `style/kit_sheet.jpg` beside their last script; name three lines of it the kit has no good picture for, with one idea each, and let them choose |

- **Words.** Vague is fine. Do not ask five questions: the drafts are the question. One question at most, when two readings would give two different effects.
  The command proposes the nearest effects of the kit; look at the sheet and choose two or three with your eyes: the first gives ground, light and type,
  the second how a thing is shown, the third how it moves. Then the same line with `--like D32 D37 D31`.
- **Another channel.** The command says what to run until its effects are listed (its videos go into `KIT/other/`, beside the kit and never in it). Then it makes one
  picture with all of them, numbered: send them that picture and say which three to five you would take, those this kit has nothing like. They answer with numbers:
  `--from LINK --take X03 X07`. They pointed at one moment ("the thing at 2:14")? Write that one line into `effects.md` and take it, nothing to choose.
- **Several at once** is normal: one line each, they are built side by side.

## 2. Build it

Every new effect has `style/own/<ID>/BRIEF.md`. Read it, look at `parents.jpg` and, for another channel, at theirs as it moves. Then:

1. **Two drafts**: two settled stills out of the real page, two ways to show it, not two colours of one idea. Beside `parents.jpg`: would you believe they come from the same video?
   The fault that gives a new effect away most often: too full. Count the things to read at once in the parents (often one, with air around it) and do not go above that.
   Other usual faults: too empty, a font or a colour the kit does not have, everything centred on a plain ground, something invented (a document, a number, a logo).
2. Show them: `run.py idea --dir KIT --show D46 a.png b.png --raw`. `--raw` lays the kit's vignette, fringes and grade on stills that come straight out of a page: without
   them they look foreign beside the kit. Send the pictures it wrote, ask which one and what should change.
3. Their answer, in their own words: `run.py idea --dir KIT --said D46 "b, but the coins slower"`. Do it, then make it move.
4. Prove it like any effect (`compare.py prove style --only D46`). The upper row of its sheet is a parent, or the other channel's idea: look at ground, light and type, not at
   size and timing, these are its own. Then show the clip, take their words again, with `--yes` when it is what they meant. "Good but ..." is not a yes: change it and show it again.

Things that go wrong here:

- Stills are not enough: a country filled with the colour of the sea for one single frame, a picture that pops in at the edge, both showed only in the film. Look at the
  strip of the clip and at `measured.json`, then show it.
- Something that changes (a countdown, a counter) needs a second small still from the middle of the run beside the settled one, or nobody can judge the draft.
- A thing that flies along a line (a bird, a plane) stays within about 30 degrees of level: beyond that it looks as if it lies on its back.
- True facts first: write the dates, numbers and names of the subject and their source into the brief before the drafts. What is only an example is said to the person.
- The kit was copied or moved and its files do not find the skill: run them with `python "$S"/kit_py.py style/pack/devices/demo_d46.py`.
- A parent's colour is not made for every ground: a lime line of a black scene is gone on a pale map. Take another strong colour of the kit for it.
- On a map, a country's name that a line, a label or a coast cuts in half is left out.
- Names on the pages in `KIT/other/` are the other channel's: its D33 is not this kit's D33.
- An older kit goes by its own `common.py`, not by what `1-pack.md` says of the newest one: read the file, do not change it.

**From another channel, only the idea comes over**: what is told in which order, how many things there are and how they stand to each other, where the eye is led, how long
each step takes. The ground, light, fonts, colours, markers, frames, camera and sounds are this kit's. Before you draw, write in `parts/<ID>.json` what each thing of
theirs becomes: `"becomes": [["their amber dotted line", "the black marker of D01"], ...]`. No footage, logo, map, drawing or sentence of that channel.

They want something the kit does not have on purpose ("yes, in pink")? Their kit, their choice: write it into the part, `"outside": "their words"`, and the check lets it through.

## 3. Into the kit

`run.py review` gives somebody who built nothing two things: sheets where the new effect stands among real ones of the kit (which one does not belong?) and, on another page, whether
it does what was asked. A rare effect of the channel looks foreign beside five others as well, so the channel's own model of each new effect is on a sheet too: being picked out counts
only when theirs was not. Picked out for a reason they can name: change it, once more. Then `pack reel` and `run.py finish`. The finished effects of the kit are not touched, a copy
of the kit as it was lies in `style/kept/`, and `run.py more --undo` brings it back. They do not want one after all: `run.py idea --dir KIT --drop D47 "why"`.

The new effect is in the kit like all others from then on: the next film uses it when a line asks for it, and `STYLE.md` says where it comes from.

Tell the person at the end: what joined, where the idea came from, one clip with them all.
