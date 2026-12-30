# The timetable: one hour for the kit, one hour for the film

Read this first when you have a tool that starts subagents. It says who does what at which minute; the other step files say how.

**The one idea.** The machine never waits for an agent, and no agent waits for the machine. The work itself fits in the hour; in every measured run more than half of the clock was waiting.

## Before the clock

```bash
python "$S"/doctor.py
python "$S"/run.py start --dir work/<slug> --job both --ref CHANNEL_URL --content voice.mp3 --output 16:9,4min    # pack/ and film/, minutes counted apart
python "$S"/lib/priority.py power full          # nobody is at the computer. `normal`: it stays usable. `light`: somebody works on it
```

Every script reads the power switch, also while it runs, so nothing else has to be set. `run.py start` also keeps the job's programs off
the slow cores of Windows 11, where a program with a low priority takes three times as long. For work in a folder without `RUN.json`: `python "$S"/lib/priority.py watch --dir FOLDER`, in the background. Ask once how much of the computer you may take, then do not ask again.

**The hour of the kit** (40 effects, 6 to 8 builders) has [its own page](../references/kit-hour.md). A finished kit serves every later film.

## The hour of the film

For 10 minutes of film with a finished kit. **Last timed film (114 scenes, 12 writers): 64 minutes** (the one before: 74). Plan 7, material and scenes 32, filming, motion review, repairs and mix 19, export and look 6.
**Why not 55:** the hour's downloads were gone at 9, writers waited half of their time for clip cuts and strips, the camera had no browser until 26. The first and the last are repaired; cuts and strips have places of their own now, but on a full machine they still wait. No film has been timed with it yet: the minutes below are the aim.

| Minute | The lead | In the background | Agents |
|---|---|---|---|
| 0-3 | times the words; `python "$S"/build_timeline.py --say WORDS.json` prints them as sentences with seconds: anchors take that spelling. Reads `DNA.md` and the kit's table | `material.py pages input/FACTS.md`; `clip_index.py start .`; `source.py cutout --batch` waits for photos | **material** from minute 0 (`assets/film_starter/MATERIAL.md`): search, pages, photos and posts; sound and music come from the kit. The clips of the first half of the plan first; 30 downloads of the hour stay for wishes. 80 % is there by 16, all of it by 25 |
| 3-8 | the plan, first half first (5): scenes, `mark` of the pages, devices, `arrive`; `materials_check.py`; `shotbook.py plan ... --cuts`; then the second half (8) | `python shots/film.py tables 6 a e` for the parts that are final, `tables 6 f j 7` for the rest: tables, drafts, the first `SCENES.md`, in seconds | the first **6 writers** at 6, as soon as their tables are there. |
| 7-34 | looks at each sheet once; no waiting | `fast_render.py --watch` from 13: it films what writers have handed over (`go wN --done`) or left alone, with two browsers however much the writers order | **12 writers**, all out at 7, about 10 scenes each (`WRITER.md`): they cut their own clips. All scenes accepted by 34 (last film: 39). On a small computer 8 writers |
| 13-40 | `python shots/film.py review` now and then: blocks, open MUST lines | the mix, from the cues of the scenes that are there | **2 or 3 standing reviewers** (`REVIEWER.md`), out at 13: `film.py review next`, 4 to 6 accepted scenes at a time, without the camera. First block at 19, last at 34; the writers get the lines with their next `go` |
| 40-45 | `materials_check.py --built`; books, `cues`, mix | the camera films what is left: 15 pictures a second beside the writers, 20 to 26 alone: **1 minute of film takes 75 to 120 seconds**, a whole film from nothing 12 minutes. A writer hands over at about 29, so what lies before that is filmed when it rests | the same reviewers look once at the motion (`film.py review A B`), 60 s at a time, each as soon as it is filmed, not all at the end |
| 45-55 | the last command (`--final`, `--send`, 1.5 minutes); looks at the film, one picture a second, at every join (6 minutes with the last repair); delivers at 55 | join and copy | |

**Drafts are a start.** They now call the planned device in 45 of 66 cases of the last film (then: 6, and 11 of 12 files could not be read at all). Almost none stays exactly as drafted: the writer looks at every scene.

**What the reviews found** (24 to 52 MUST a film, one round was enough; 6 more in motion): clips with another take or a logo, cut by the frame, empty, the page's parts and markers, too short, not what the line says. `go` names most of them now; the rest needs eyes.
The lead's part of it: the last card says what the last line says; a return to a person is marked `"again": "why"`; one kind of picture (a hand with a phone) not in every tenth scene; two writers never get the same seconds of a video.

Scenes are written while the devices are still being polished: they call the devices by their arguments, and one command builds everything again at the end. Only the last join needs both to be finished.

**A channel made in code** has no material, no clips and no shared camera: kit and film follow the tables in [drawn animation](../references/drawn-animation.md), 3 and 4. One picture of the hero in one place lies beside one of theirs ([code-made channels](../references/code-made-channels.md), 6) and is seen by the user before anybody else starts; 4 builders, then 2 or 3 writers, one place each.

## How to hand out work

- **A brief is one page** with blanks to fill (`BUILDER.md`, `WRITER.md`, `REVIEWER.md`, `MATERIAL.md`): what may be written, the commands to look and to film. No history, no essay.
- **Never film one scene and watch the clock**: film in the background, work on the next one meanwhile. No `sleep`, no second start of a command that still runs.
- **Findings go into files**, a message is three lines: which ids are finished, what blocks. **Nobody writes to "main"**: such a message lands in the user's chat, not with the lead.
- **Nobody checks twice.** One look by who made it, one by a reviewer. The lead looks at sheets, not at every file.
- Always `ffmpeg -nostdin`, and close the input of your own scripts (`</dev/null`; never together with a heredoc: in Git Bash that waits for ever).

## When the clock runs out

Quality comes before the clock. Do not drop a device, a check or a correction a viewer would notice. Finish, and give the user the
real minutes of both halves (`run.py status --dir work/<slug>`), waiting apart.
