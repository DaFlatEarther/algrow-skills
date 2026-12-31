# The timetable: one hour for the kit, one hour for the film

Read this first when you have a tool that starts subagents. It says who does what at which minute; the other step files say how.

**The one idea.** The machine never waits for an agent, and no agent waits for the machine. The work itself fits in the hour; in every measured run more than half of the clock was waiting.

**What was measured**, on a laptop with a graphics card: a kit of 40 effects 67 minutes; films of 10 minutes 64 to 77 minutes with a finished kit. This holds for channels edited from footage, pages and cards. People and places drawn or built in code take longer (filming
74 s of round 3D people alone took 21 minutes), and no full hour has been timed for that kind: say so. Give the user the real time.

## Before the clock

```bash
python "$S"/doctor.py
python "$S"/run.py start --dir work/<slug> --job both --ref CHANNEL_URL --content voice.mp3 --output 16:9,4min    # pack/ and film/, minutes counted apart
python "$S"/lib/priority.py power             # how much of the computer the user allowed. `power full` only when they said so or have left, `power light` when it is slow for them
```

Every script reads the power switch, also while it runs. `run.py start` keeps the computer awake (`--no-awake`: not) and the job's programs off the slow cores of Windows 11, where a program with a low priority takes three times as long; for work in a folder without
`RUN.json`: `python "$S"/lib/priority.py watch --dir FOLDER`, in the background.

**The hour of the kit** (40 effects, 6 to 8 builders) has [its own page](../references/kit-hour.md). A finished kit serves every later film.

## The hour of the film

For 10 minutes of film with a finished kit. **A shorter film**: one writer for every 10 to 12 scenes, one reviewer for every 30, never fewer than one of each; the material and the plan take nearly as long as here, filming and the checks shrink with the length. 90 seconds: 2 writers, 1 reviewer, about 35 minutes; 3 minutes: 5 writers, 2 reviewers, about 45.

| Minute | The lead | In the background | Agents |
|---|---|---|---|
| 0-3 | times the words ([step 2](2-plan.md)); reads `DNA.md` and the kit's table | `material.py pages input/FACTS.md`; `clip_index.py start .`; `source.py cutout --batch` waits for photos | **material** from minute 0 (`assets/film_starter/MATERIAL.md`): search, pages, photos and posts, sounds from the kit. The clips of the first half first. 80 % is there by 16, all of it by 25 |
| 3-8 | the plan, first half first (5): scenes, marks of the pages, devices, `arrive`; the plan check with `--cuts`; then the second half (8) | `python shots/film.py tables 6 a e` for the parts that are final, `tables 6 f j 7` for the rest: tables, drafts, in seconds | **one fresh reader of the plan** as soon as `status` writes `review/ASK_PLAN.md` (3 minutes; nothing waits for them, their rows go to the writers with the next `go`); the first **6 writers** at 6, as soon as their tables are there |
| 7-34 | looks at each sheet once; no waiting | `fast_render.py --watch` from 13: it films what writers have handed over (`go wN --done`) or left alone, with two browsers however much the writers order | **12 writers**, all out at 7, about 10 scenes each (`WRITER.md`); they cut their own clips. All scenes accepted by 34. On a small computer 8 writers |
| 13-40 | `python shots/film.py review` now and then: blocks, open MUST lines | cues and mix, from the scenes that are there | **2 or 3 standing reviewers** (`REVIEWER.md`), out at 13: 4 to 6 accepted scenes at a time, without the camera. First block at 19, last at 34; the writers get the lines with their next `go` |
| 40-45 | `run.py look` and its repairs; the last cues and the mix | the camera films what is left: 1 minute of film in 75 to 120 seconds, a whole film from nothing in 12 minutes | **one fresh reviewer** for the page that the first clean `look` writes; the standing reviewers look once at the motion (`film.py review A B`), 60 s at a time, each as soon as it is filmed |
| 45-60 | `run.py film`, `run.py review`: the sheets of motion, the film once at normal speed, the one fix pass; `release`, `finish` | only the changed scenes are filmed again | the same fresh reviewer for the short page that `review` writes |

Before the camera has all of its scenes the first `look` may run on those that are there: only what changed is measured again.

**What the reviews find** (24 to 52 MUST lines a film, one round is enough): clips with another take or a logo, cut by the frame, empty, the page's parts and markers, too short, not what the line says. `go` names most of them; the rest needs eyes. The lead's part of it: the last card
says what the last line says; a return to a person is marked `"again": "why"`; two writers never get the same seconds of a video.

Scenes are written while the devices are still being polished: they call them by their arguments, and one command builds everything again at the end. Only the last join needs both to be finished.

**A channel made in code** has no material, no clips and no shared camera: kit and film follow the tables in [drawn animation](../references/drawn-animation.md), 3 and 4. One picture of the hero in one place lies beside one of theirs ([code-made channels](../references/code-made-channels.md), 6) and is
seen by the user before anybody else starts; 4 builders, then 2 or 3 writers, one place each.

## How to hand out work

- **A brief is one page** with blanks to fill (`WRITER.md`, `REVIEWER.md`, `MATERIAL.md` in `assets/film_starter/`, `BUILDER.md` in `assets/pack_starter/`): what may be written, the commands to look and to film. The rules come from the programs, not from you: a writer's table and a reviewer's page end with them.
- **Never film one scene and watch the clock**: film in the background, work on the next one meanwhile. No `sleep`, no second start of a command that still runs.
- **Findings go into files**, a message is three lines: which ids are finished, what blocks. **Nobody writes to "main"**: such a message lands in the user's chat, not with the lead.
- **Nobody checks twice.** One look by who made it, one by a reviewer. The lead looks at sheets, not at every file.
- Always `ffmpeg -nostdin`, and close the input of your own scripts (`</dev/null`; never together with a heredoc: in Git Bash that waits for ever).

## When the clock runs out

Quality comes before the clock. Do not drop a device, a check or a correction a viewer would notice. Stop adding: finish what is open, write what was left out into `TIMES.md` and the report, and give the user the real minutes of both halves
(`run.py status --dir work/<slug>`), waiting apart. Look at a slow step while it happens.
