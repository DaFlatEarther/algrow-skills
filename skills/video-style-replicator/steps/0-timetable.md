# The timetable: one hour for the pack, one hour for the film

Read this first when you have a tool that starts subagents. It says who does what at which minute; the other step files say how.

**The one idea.** The machine never waits for an agent, and no agent waits for the machine. In a measured run on a laptop
(35 devices, a film of 4 minutes), more than half of the clock was waiting: jobs one after the other, a new browser for every look, builders
who stood still while their clip was filming, a film that waited for the whole pack. The work itself fits in the hour.

## Before the clock

```bash
python $S/doctor.py
python $S/run.py start --dir work/<slug> --job both --ref CHANNEL_URL --content voice.mp3 --output 16:9,4min    # pack/ and film/, minutes counted apart
python $S/lib/priority.py power full          # nobody is at the computer. `normal`: it stays usable. `light`: somebody works on it
```

Every script reads the power switch, also while it runs, so nothing else has to be set. `run.py start` also keeps the job's programs off
the slow cores of Windows 11, where a program with a low priority takes three times as long. For work in a folder without
`RUN.json`: `python $S/lib/priority.py watch --dir FOLDER`, in the background. Ask once how much of the computer you may take, then do not ask again.

## The first hour: the pack

| Minute | The lead | In the background | Agents |
|---|---|---|---|
| 0-3 | picks the videos; asks for **all** downloads together (small and sharp copies) | downloads | |
| 3-12 | reads two whole videos as sheets, start to end: era, worlds, materials; writes the list of devices by eye, with the exact moment of each | sweep, then the inventory | **pictures** and **captures**: one agent each, from the subject and the script (they need no device list) |
| 8-15 | settles what everything shares: fonts (compared on three lines), colours, textures, the channel's place; `pack sync --data-only`, `pack waves` | | **voice and plan**: times the words, writes `SCENES.md` and `plan.json` on the device list |
| 12-40 | answers, looks at strips, says close or not | clips filming, several at a time | **builders**: 6 to 8, at most 5 devices each, the main wave first |
| 25-45 | hands out the second wave as builders come free | | **sound**: effects, music, cues from the plan; **scenes**: two agents write the film's shots on the devices' arguments |
| 40-55 | one look at everything on sheets, one correction round | `pack reel` from the proof clips, once every device has its verdict | fresh reviewers, one for each line `run.py review` prints |
| 55-60 | `run.py finish` for the pack | | |

## The second hour: the film

| Minute | The lead | In the background | Agents |
|---|---|---|---|
| 0-15 | `shotbook.py plan` (its line about changes of place first), then the first scene sheets | stills of all scenes in one call | **scenes**: write, look, correct, half of the film each |
| 15-25 | reads the whole film as one sheet per minute; one list of faults | the mix | the corrections, all at once |
| 25-35 | the `look` lines of `book`, edge check | **the render** (`fast_render.py --browsers 5`: about 10 minutes for 4 minutes of film) | |
| 35-50 | looks at the film, one picture a second, and at every join | loudness, voice on top | a fresh reviewer |
| 50-60 | delivers | only the changed scenes again | the one fix pass |

Scenes are written while the devices are still being polished: they call the devices by their arguments, and one command builds
everything again at the end. Only the render needs both to be finished.

## How to hand out work

- **The list of moments is checked before anybody builds.** For each device one still of the reference at the second you wrote down. A wrong
  second costs a builder ten minutes and comes back in the review.
- **A brief is one page** (`BUILDER.md`, which `pack init` brings, with blanks to fill): the ids, for each the moment `VIDEO@m:ss.s` and its length, the shared file of fonts and colours, what may be
  written, the commands to look and to film. No history, no essay.
- **Two waves.** 15 to 20 devices carry the channel (most used, most of the screen time). They are built first and the film leans on them.
- **Film in batches, in the background**, and work on the next device meanwhile. Never film one clip and watch the clock.
- **Findings go into files** (`style/parts/<ID>.md`, `NOTES.md`), a message is three lines: which ids are finished, what blocks.
- **Nobody checks twice.** A device is compared once by its builder, once by a reviewer. The lead looks at sheets, not at every file.

## How to look

A device is right when its **entrance and its exit** are right, and stills do not show those. Put theirs over ours, 10 pictures a
second, starting a full second **before** the effect begins:

```bash
python $S/look.py strips --pair reap/full/VIDEO.mp4@14:44.5 style/proof/D07/ours/clip.mp4@0 --seconds 4 --fps 10 --out look/D07.jpg
```

Compare in this order: what comes first and what follows, how long each part takes, how big it is, what shows through what, how it leaves.
Several pairs fit on one sheet. A slow entrance looked at from its middle is taken for a cut; that mistake has cost a whole clip.

## What cost the most time, and what to do instead

| What happened | Do this |
|---|---|
| a new browser and a copy of the pack for each look | `look.py`: one browser stays open, 21 stills in 20 seconds |
| `ffmpeg` started by a script stood still for minutes | always `-nostdin`, and close the input of your own scripts (`</dev/null`) |
| hour-long videos in the inventory | it reads 10 minutes of each long video by itself; do not raise its limits, and run it before `channel devices` |
| a download that was cut short, seen an hour later | `source.py yt --check FILE...` right after the downloads; videos over 40 minutes in the ranges of `--ranges`, then `--join` |
| one page of an archive that did not answer held all captures | 45 seconds a page, then the next |
| events timed on guessed words | the real voice first; nothing is timed on an estimate |
| the film waited for the last device | both halves start together |
| the film's render and the kit's fix pass filled the memory together | during the full render at most 2 clips at a time for the kit |
| the renderer took 24 seconds for one second of film | `fast_render.py`, several browsers side by side |

## When the clock runs out

Quality comes before the clock. Do not drop a device, a check or a correction a viewer would notice. Finish, and give the user the
real minutes of both halves (`run.py status --dir work/<slug>`), waiting apart.
