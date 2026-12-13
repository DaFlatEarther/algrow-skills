# scripts/

There are thirteen entry points: run them as `python scripts/<entry>.py ...`.

**`run.py` drives every job.** It holds the checklist of a `pack` job (a style pack) or a `film` job and checks the
files each step must leave behind. `run.py start`, then `run.py status` after every step. The job is finished only when
`run.py finish` prints FINISHED. Its docstring (`run.py -h`) lists the evidence files it reads: inventory/LABELS.md,
inventory/CATEGORIES.md, style/camera.json, style/sfx_map.json, style.json type_roles, BREAKDOWN.md, COMPARE.md,
review/DISMISSED.md and review/BYEYE.md.

Pack job steps: setup, reference, **sweep**, measure, **inventory** (every group labelled), pack-init (every labelled
device has a composition), look (every device in BREAKDOWN.md), **categories** (every catalogue category answered;
camera presets, font roles, SFX map), spec, rebuild, reel, compare, done-gate. The film job runs sweep, inventory and
categories right after its analysis.

**Priority.** Each entry point lowers its own CPU priority and that of every program it starts: below normal, with
Windows efficiency-mode throttling off. Set `VSR_PRIORITY=idle|below|normal` to change it.

**Doors.** Five entry points are doors that group sub-commands: `analyze.py`, `source.py`, `compare.py`, `reframe.py`
and `qa_gate.py`.
- With no argument, a door lists its sub-commands.
- `<door> <sub> -h` prints the full usage of that sub-command.

**Helpers.** The helpers live in `lib/`. Never call them directly, except `lib/frame_scan.py` and `lib/priority.py`
(see the end of this file).

The step numbers are those of the SKILL.md pipeline:

| Step | Stage |
|---|---|
| 0 | setup |
| 2 | analyse |
| 4 | script / voice-over / plan |
| 5 | sourcing |
| 6 | build |
| 7 | pre-render checks |
| 8 | render |
| 9 | post-render checks |
| 10 | by-eye review |

## Entry points

| Entry point | What it does | Step |
|---|---|---|
| `doctor.py` | checks that ffmpeg, the Python packages and the optional tools are installed | 0 |
| `analyze.py` | measures a video: cuts, shots, pace, motion, colour, loudness, words (sub-commands below) | 2, 4 |
| `build_timeline.py` | the timeline from the plan's anchors and the voice-over's word timings | 4 |
| `mix_audio.py` | `voice`: levels the voice-over chunks; `mix`: voice, music, SFX, fades and master; `report` | 4, 8 |
| `source.py` | b-roll and asset sourcing (sub-commands below) | 5 |
| `normalize_clips.py` | conforms every clip: fps (mpdecimate + interpolation), HDR, bars, cover scale, closed GOP; `--in-place` on the render host. It also runs alone, without the rest of the skill (Python + numpy + ffmpeg) | 6 |
| `reframe.py` | portrait / boxed / screen clips (`check`, `fix`, `screen`, `selection`) and the subject check of pushes (`clips`, `plan`, `render`) | 6, 7 |
| `hf_build.py` | route B builder: timeline → HyperFrames parts, with the gate's builder rules (windows, repeats, automatic dissolves, read time, cards, camera) | 6 |
| `render_edl.py` | route A ffmpeg assembler (EDL → film); `captions` writes a burnt-in caption file (.ass) in the reference's style | 6 |
| `compare.py` | scores the build against the reference style (sub-commands below) | 7 |
| `finish_film.py` | cuts the pre-rolls, joins the parts in one encode, applies the look, fades out, muxes the mix | 8 |
| `qa_gate.py` | the post-render gate: one command over the whole film (sub-commands below) | 7, 9, 10 |

### `analyze.py` sub-commands (step 2)

| Sub-command | What it does |
|---|---|
| `channel` | a channel link → picked videos, fetched windows, analysis, devices, `CHANNEL_STYLE.md` (`pick`, `fetch`, `analyze`, `devices`, `style`, `all`, `local`); the exhaustive pass: `sweep` (10 whole videos at 360p: 3 most watched + picks + bench), `inventory` (every shot and event, grouped → `LABELS.md`, `CATEGORIES.md`), `clip` (a 720p+ clip of any moment) |
| `sheets` `seq` `zoom` `clips` `reel` `pair` `done` | study and finish tools for a style rebuild; `done` checks that no placeholder or reference media is left |
| `pack` | the measured style → a HyperFrames style pack (`style.json`, `STYLE.md`, templates, `camera.json`, `sfx_map.json`); `sync` adds devices labelled later |
| `merge` | several `analysis.json` → one profile (mean and spread per metric) |
| `events` | where things happen: cuts, pops, steps and holds as boxed regions, `timeline.png` |
| `frames` | a dense frame strip around one moment |
| `plate` | the background plate of a shot, without what moves over it |
| `motion` | tracks one element (x, y, scale, opacity) and names its easing |
| `easing` | fits a progress curve to named easings (GSAP, cubic-bezier, spring) |
| `text` | on-screen text: caption cards, font match, text boxes, type-on speed |
| `character` | flat 2D characters: outline, proportions, eyes, palette |
| `camera` | camera move records per shot; `summary`, `plan`, `compare` |
| `path` | frame-by-frame zoom / pan / roll curves |
| `look` | lighting and grade: haze, tints, vignette, key light |
| `sound` | sound design: SFX per minute, share on cuts, music bed |
| `changes` | the shot-change detector the other tools share |

### `source.py` sub-commands (step 5)

| Sub-command | What it does |
|---|---|
| `library` | library-first sourcing: topic searches, one lookup per chosen video, 8 MB range downloads, indexing as each video lands, stock in the meantime |
| `cut` | turns the library index into clean windows per shot, cut locally, plus review sheets (manifest with `source_id`) |
| `verdicts` | turns a reviewer's letters for library candidates into `picks.json` (`--final` fails on an empty line) |
| `real` | real subject material before stock: logos, official media, store screens, wikis, Commons, archives |
| `posts` | real public posts and comments as cards in the channel's look |
| `stock` | licensed stock and archive b-roll per line (Mixkit, Coverr, Commons, Openverse, NASA, Archive, LoC, NARA) |
| `vision`, `pick` | `vision` makes strips for the eye check; `pick` chooses one clip per line, with reasons, sheets and `CREDITS.md` |
| `sheet` | a quick contact sheet of every downloaded candidate |
| `yt` | paced, budgeted YouTube access without cookies (search, lookup, byte ranges, request log) |
| `subject` | checks the clip shows the subject (SigLIP); flags talking heads, games, slides |
| `clean` | rejects burnt-in logos, captions, slides, animation, and dark / blurry / low-res clips |
| `window` | one continuous take per window: a full-frame-rate scan for cuts, dissolves, black frames |
| `lead-in` | finds a video's body (past its intro, before its outro) and checks for a flat opening |
| `models` | free Creative Commons 3D models (Objaverse): index, search, download with credits |

### `compare.py` (step 7)

| Command | What it does |
|---|---|
| `compare.py` | style scores of a build against the reference analysis |
| `diff` | compares a rebuilt moment with the reference (timing, ink, SSIM, colour) |
| `device` | a short device clip from a HyperFrames project, side by side with the reference |
| `stats` | the style distributions of two sets of frames or videos, for builds whose content differs |

### `qa_gate.py` sub-commands (steps 7, 9, 10)

`qa_gate.py FINAL.mp4 --project DIR --timeline T.json` runs every scan below, plus the timeline, audio and look
checks.
- It writes `qa_gate.json` and exits 1 on a blocker.
- Each row it checks is described in `references/editing-qa.md`.

| Sub-command | What it does | Step |
|---|---|---|
| `audit` | code audit of a HyperFrames build in headless Chrome (tilt, pop-ins, arrows, text, read time) | 7 |
| `review` | dense review sheets for a fresh vision reviewer (from an audit, or from `--video`) | 7, 10 |
| `relevance` | every footage shot as built, its frames next to its words, plus `source_mix.json` | 7 |
| `doctor` | the cause of every black / frozen hit (part join, clip ran out, black source) and the parts to re-render | 9 |
| `render-scan` | one-frame flashes, GPU-filter shapes, the project source check, frozen stretches | 9 |
| `loop-scan` | loops / replays and short freezes inside a shot | 9 |
| `frame-scan` | flashes, flat slabs, freezes, grade pops, micro-shots, edge bands | 9 |
| `motion-scan` | the smoothness of moves per shot: judder, on twos, steps, hitches | 9 |
| `halo-scan` | coloured glow or key-colour fringe round an insert on its entrance | 9 |
| `cut-strips` | sheets of frames -2..+3 around every cut, for the by-eye review | 9, 10 |

A source's own frame rate (24/25 fps footage in a 30 fps film) is never a defect: it is kept in the JSON only.

## `lib/`

**Helper modules behind the doors.** Each is named after the script it used to be: `reap_channel`, `reap_tools`,
`style_pack`, `library_cut`, `frame_scan` and so on.

**Shared modules:**

| Module | Role |
|---|---|
| `frontdoor.py` | the sub-command tables |
| `priority.py` | the shared CPU priority; `python scripts/lib/priority.py CMD ...` runs any command at it |
| `sources.py` | the original-source key used by every repeat rule: `yt:<id>`, the page, or the file name without derived suffixes |
| `channel_style.py`, `style_devices.py` | run by `analyze.py channel style` / `devices` |
| `inventory.py` | run by `analyze.py channel inventory`: items, groups, sheets, LABELS.md, CATEGORIES.md |
| `inventory_labels.py` | the category checklist and the label / answer grammar, shared by `inventory.py` and `run.py` |
| `fastscan.py` | cached moment search in long videos |
| `finish_probe.mjs` / `.js` | the browser side of `qa_gate.py audit` |

**Bare render host.** `lib/frame_scan.py` needs only Python's standard library and ffmpeg, so it can be copied alone to
a bare render host: `python frame_scan.py FINAL.mp4`.
