# The hour of the kit: who does what at which minute

For the lead of a kit; [the pack](../steps/1-pack.md) says how. How work is handed out, for kit and film: [the timetable](../steps/0-timetable.md).

## The table

40 effects with 8 builders on a laptop: 67 minutes from the link to FINISHED (list after 6, all filmed after 40). Twice as long when one agent builds everything, or when builders search pictures, cut clips and write descriptions.
So everything is arranged for the builders to start early, all together, with nothing to look for.

| Minute | The lead | In the background | Agents |
|---|---|---|---|
| 0-3 | `run.py start`, `pack material get --bg`, `channel start` | downloads, small and sharp copies together; the demo material | |
| 3-13 | reads the candidate pages and two videos as time sheets and as `said/` pages (picture and words together: what is each picture for, what carries the film?); gives two agents one video each to read phrase by phrase ([common ground](common-ground.md), 2: 10 minutes, beside everything else); counts the materials (`materials_check.py sheet`, `count`); writes `reap/effects.md` and `DNA.md` | `fingerprint.py measure` | **sound**: the channel's sounds and music bed, recordings for them |
| 10-15 | `channel moments`, checks every still and box; `channel missed` once | sharp clips, strips | |
| 13-18 | `pack init`; fonts, colours, marker, ground, camera into `kit.json`; the shelf function beside each effect | | **material**: only what the ready set does not have (it is all Apollo and the Moon: for a channel whose effects need other things the agent goes out as soon as the list stands) |
| 18-45 | looks at each batch of strips as it comes and sends one line per weak effect, before any review; corrects what is shared | `compare.py prove`, several effects in a call | **builders**: 6 to 8, 5 to 7 effects each, all started in one go |
| 35-50 | one list of what is "different" | `pack reel` | **fresh reviewers**, batch by batch (`run.py review --only IDS`) from the first filmed effects on; builders repair their own, a free agent finds missing material |
| 50-60 | watches the reel; `run.py finish` | | |

- **The list of moments is checked before anybody builds.** For each device one still of the reference at the second you wrote down. A wrong second costs a builder ten minutes and comes back in the review.
- **A brief is one page** (`BUILDER.md`, which `pack init` brings): the ids, for each the moment `VIDEO@m:ss.s` and its length, the shared file of fonts and colours, what may be written, the commands to look and to film.
- **The most used first.** 15 to 20 effects carry the channel. Each builder starts with those of its own list, and the film leans on them.
- **Film in batches, in the background**, and work on the next device meanwhile: at most two or three `prove` calls at a time, each with several effects: every waiting call holds 300 to 450 MB. (With `VSR_PROOF_DESK=on` one camera serves all builders in the order of their calls and a waiting call costs nothing; `python "$S"/lib/proof_desk.py status style` shows the line. Still being measured, so it is off by itself.) Findings go into `style/parts/<ID>.json` and `NOTES.md`.

## How to look

A device is right when its **entrance and its exit** are right, and stills do not show those. Put theirs over ours, 10 pictures a
second, starting a full second **before** the effect begins:

```bash
python "$S"/look.py strips --pair ref/1080/VIDEO.mp4@14:44.5 style/proof/D07/ours/clip.mp4@0 --seconds 4 --fps 10 --out look/D07.jpg
```

Compare in this order: what comes first and what follows, how long each part takes, how big it is, what shows through what, how it leaves.
Several pairs fit on one sheet. A slow entrance looked at from its middle is taken for a cut; that mistake has cost a whole clip.

## What cost the most time, and what to do instead

| What happened | Do this |
|---|---|
| a new browser and a copy of the pack for each look | `look.py`: one browser stays open, 21 stills in 20 seconds |
| `ffmpeg` started by a script stood still for minutes | always `-nostdin`, and close the input of your own scripts (`</dev/null`; never together with a heredoc: in Git Bash that waits for ever) |
| hour-long videos in the inventory | it reads 10 minutes of each long video by itself; do not raise its limits, and run it before `channel devices` |
| a download that was cut short, seen an hour later | `source.py yt --check FILE...` right after the downloads; videos over 40 minutes in the ranges of `--ranges`, then `--join` |
| one page of an archive that did not answer held all captures | 45 seconds a page, then the next |
| events timed on guessed words | the real voice first; nothing is timed on an estimate |
| builders looked for demo pictures (65 minutes together) and cut their own reference clips (63) | `pack material` and `channel moments` have them ready before the first builder starts |
| every effect was described in five places | one part per effect, `pack merge` writes the pages |
| the film waited for the last device | both halves start together |
| two helpers made a picture with the same name, the later one won | every helper writes under its own letters (`p_`, `q_`), and what builders need to begin (cut-outs, plates) is fetched before they are started |
| the film's render and the kit's fix pass filled the memory together | during the full render at most 2 clips at a time for the kit |
| eight waiting `prove` calls held 3 GB, the browser had none left, 20 of 40 effects were filmed at minute 45 | few `prove` calls with many effects each, or one camera for the kit (`VSR_PROOF_DESK=on`): nothing new under 6 GB of free memory (8 with the light switch). Close what holds memory when it says it waits |
| maps as large `<img>` under a 3D transform lost pieces in single pictures of the film | one canvas or WebGL from the start; `prove` names the seconds as `FAULT lost-pieces` |
| three builders built map views at the same time: 100 s and 1.2 GB each | views early, one at a time |
| the renderer took 24 seconds for one second of film | `fast_render.py`, several browsers side by side |
