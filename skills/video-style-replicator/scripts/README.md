# scripts/

Open this to find which script does something. The step files give the exact commands; `python scripts/<name>.py -h` gives
every option. The modules in `lib/` are called by these.

A film needs few of them by hand: `run.py look`, `film`, `review` and `release` call the checks marked *(look)* and *(review)* by themselves, side by side, and only for what changed (`lib/gatekeeper.py`).
The rules they hold a film against stand in `RULES.md`, read by `lib/rulebook.py`: `run.py status` hands out those of the open step, `run.py rules R39` prints one in full.

| Entry point | What it does | Step of a film, or `pack` |
|---|---|---|
| `run.py` | the job: `start` (keeps the computer awake), `status` (the open step, its rules, the minutes), `look`, `film`, `review`, `release`, `finish`; `rules`, `check NAME`, `waive`, `music`, `mode`; `more` and `idea` add effects to a finished kit | all |
| `onboard.py` | the first use on a computer: at most four questions and one link for the user, asked once; `save` keeps the answers in their home folder and changes one later, `ask` shows the questions again (`--json` for an app with its own form) | before the first job |
| `voice.py` | the voice-over from a script and a voice ID (`make`, `--try` for the first sentences), voices to listen to (`find`); with the Algrow key of the user | 2 |
| `doctor.py` | which tools are installed | setup |
| `analyze.py` | measures videos, takes a channel apart, creates the pack (below) | pack, 2 |
| `look.py` | looks without starting a browser each time: `stills`, `clip`, `strips` (theirs over ours, several pictures a second), `pairs` (side by side video); stills have a browser of their own; `stills PROJECT --changed IDS` takes only what changed, at the moments that matter | pack, 4 |
| `compare.py` | `prove STYLE --only IDS`: films effects of the kit and lays each beside its original, all in one call; `device`, `diff`, `stats` for one clip against another | pack, 7 |
| `build_timeline.py` | plan + word timings -> timed shots; `--say WORDS.json` prints the transcript as sentences with seconds, for the anchors | 2 |
| `mix_audio.py` | `music` finds the tracks that fit the channel and carry a voice, `voice` levels the narration, `mix` makes the soundtrack, `check` fails when music or effects cover the voice or the hits rattle and names the seconds, `runs` says the rattle of a cue list without mixing (`lib/sound_runs.py`), `report` measures a file. `--music stop@SECONDS` cuts the music dead; the last lines hold it against the kit (`lib/sound_dna.py`) | 2, 4 |
| `source.py` | finds and checks material (below) | pack, 3 |
| `source_queue.py` | one paced queue per machine for Commons, Openverse, archive.org, Wayback and page captures; cuts windows | pack, 3 |
| `material.py` | the material of a film in whole batches: `pages`, `crops`, `videos`, `fetch`, `photos`, `still`, `straight`, `posts`, `free`; who does what: `assets/film_starter/MATERIAL.md` | 3 |
| `clip_index.py` | a picture of every clip and every take of every download, with its seconds, made by itself: `start .` once, then `look`; the list is `mat/clips_index.md`. Clips are cut in one call with `source_queue.py cut` (also square or upright video on its own blurred picture: `blur`); it says which scenes a video serves already and what else is on disk | 3 |
| `bin/` | `. "$S/bin/env.sh"` as the first line of every shell: ffmpeg jobs of all agents wait for a place, so small commands answer at once; the graphics card (NVIDIA) reads the video of long jobs, and beside a film camera fewer of them run (Windows; elsewhere the plain ffmpeg runs). Clips and looks are made on the processor: at most two other programs beside the camera on the card | all |
| `lib/film_server.py` | one browser per film for stills, late texts and events; starts by itself with the first `film.py go` or `look.py stills`, ends after 15 idle minutes; if it fails, the old way answers | 4 |
| `lib/desk.py` | one small server for `cut`, `look` and `crops` of all writers; starts and ends by itself; `VSR_DESK=off` goes round it | 3, 4 |
| `lib/proof_desk.py` | one camera per kit for `compare.py prove`: takes the orders of all builders in turn, waits under the memory floor; starts by itself, ends after 10 idle minutes; off unless `VSR_PROOF_DESK=on`: still being measured | pack |
| `normalize_clips.py` | makes clips safe to render: frame rate, HDR, bars, size, keyframes. Also runs alone on a render host | 3 |
| `reframe.py` | recentres boxed or portrait clips; checks that pushes end on their subject | 3 |
| `shotbook.py` | the shot book: `plan` checks the plan before anything is built (black cards, repeats, real pictures, how often the place changes), `Book.shot` writes a shot, `book` assembles and checks the film; `plan --cuts` puts the cuts into the voice's pauses, `late` lists texts that are complete too late, `cues` ties sounds to scenes | pack, 2, 4, 5 *(look)* |
| `stills_check.py` | `times`, `check`: text, fit and pair sheets from stills or from the finished film; `empty`: how much of the film is empty white, paper or one colour, against the channel, before the render (`lib/empty_share.py`); `rules`, `pack`: the finish rules on shots or devices; `byeye`: the by-eye sheet | pack, 5 *(look)* |
| `scenekit.py` | writes a scene that lasts: one 3D world, things added on the words, one camera | 4 |
| `drawn.py` | channels made in code: `study` and `beside` measure theirs and lay ours beside it, `init`, `demo` for the kit, `plan`, `start`, `check`, `join`, `motion` for the film (`references/code-made-channels.md`) | pack, 1 to 7 |
| `toon.py`, `toon3d.py`, `cel.py`, `blox.py` | the tools that film such pictures: flat drawing, drawn people in 3D places, 3D with a hard shadow and a line, 3D with soft light. All: `new still strip render check`. No look of their own; `lib/engines.py` is the table, `assets/own/` the frame for a tool of your own | pack, 4 |
| `creator.py` | a person's own take in the style of the kit: `init` and `measure` write `style/creator.json`, then `plan`, `build`, `still`, `check` (`references/creator.md`); its parts are `lib/creator_*.py` | pack, 2, 4 |
| `scene3d.py` | three.js scenes, only when the channel itself is 3D (`references/3d-documentary.md`; `--explainer` for things cut open and running, `references/3d.md`) | 4 |
| `lib/transitions.py` | the changes of picture of a shot book film, both sides moving: `--look DIR` shows each one frame by frame | 4 |
| `origin_check.py` | rule R20: blocks placeholder text, pictures without a source and drawings of real things; `sheet` shows every scene to the reviewer who looks for made-up pictures | 2, 3, 5 *(look)* |
| `asset_check.py` | rule R30: cut-outs with a straight crop, a halo, crumbs or a side that fades out; pictures too small, blown up or full of jpeg squares | 3, 5 *(look)* |
| `sounds.py` | the film's own recorded sounds: `names` writes the list for the cues, `want`, `find` (CC0 only, a sheet to look at) and `make` cut the missing ones | 3 |
| `hear.py` | ears for whoever cannot listen (`lib/ears.py`): `choose` ranks recordings for what happens in the picture, `fits`, `what`, `film` lays every sound of a film beside three pictures (`run.py film` does it by itself, it never stops one), `notes` finds the cue notes nobody could hear, `install` | 3, 4, 5 |
| `sfx_vary.py` | rule R31: gives every whoosh, hit, paper and pen cue its own real recording from `assets/sfx` (53, 3 of them pen strokes), counts what comes back too often, lists the sounds of breaking things | 4 |
| `kit_check.py` | rule R29: `brief` opens the devices a new effect is remixed from, `check` finds every scene, font and colour outside the kit and makes the blind sheets, `judge` reads the answers | 4, 5 *(look)* |
| `fast_render.py` | the film on this machine, several browsers side by side; the same command again goes on where it stopped; `--watch` films scenes while they are written, `--final --send` joins the film with look, sound and the copy to send | 4, 6 |
| `local_render.py` | the fallback for scenes that need HyperFrames' own player, slower | 6 |
| `fingerprint.py` | the film as a whole against the channel: `measure`, `gate`, `sheet`, `blind`; `empty` adds the share of empty pictures to an older kit | pack, 7 *(review)* |
| `materials_check.py` | the scene list against the channel's shares of footage, pages, people and 3D, and one flat thing again and again (`lib/real_pictures.py`, the same judgement as `shotbook.py plan`); `--built` names videos that serve too many scenes | 2, 5 *(look)* |
| `lib/camera_pace.py` | our camera against theirs in five numbers, on a test clip or a film: speed, first and last picture, size change, near against far, shots that hardly move; a sentence with the number to type for each one that is off, strips of the three shots of theirs that differ most | pack, 4, 7 |
| `edge_check.py` | every line of text and every marked phrase against the frame edges through the whole camera move, before any render | 5 *(look)* |
| `motion_check.py` | arrivals, boxes, tilted bars, camera stops, things gone for a few frames, whole pictures that only flash up (`lib/flash_pictures.py`), fine lines that flicker under a slow camera (`lib/shimmer.py`; the repair is `lib/calm.py`), scene ends and grounds, frame by frame | 7 *(review)* |
| `picture_check.py` | pictures that go dark at once, an older layer in a fade, a picture shown twice | 7 *(review)* |
| `pod_pipeline.py` | clips, stills and render on a rented GPU host | 4, 6 |
| `finish_film.py` | the look, the fade and the sound on the rendered film | 6 |
| `credits.py` | `CREDITS.md` from what the film really shows and plays, with the names of the files that have no address | 3, 6 |
| `copies.py` | the 1080p copy of the finished film and a small file for a chat, checked: all of it in 720 lines up to 3 minutes, else an excerpt of 30 seconds | 8 |
| `qa_gate.py` | every automatic check of the finished film (below) | 7 *(review)* |
| `hf_build.py` | the automatic builder of route B | other routes |
| `render_edl.py` | the ffmpeg assembler of route A; `captions` writes burnt-in captions | other routes |

## `analyze.py`

| Sub-command | What it does |
|---|---|
| (a video file) | cuts, pace, movement, colour, loudness, words -> `analysis.json` |
| `channel`; `start`, `look`, `candidates`, `moments`, `missed`: from the link to the list of effects with its clips in minutes | `pick`, `fetch`, `sweep`, `analyze`, `devices`, `style`, `inventory`, `clip`, `words`, `local`, `all` |
| `pack`; `material` the ready demo pictures, `merge` makes the pages of the kit from `parts/` | `init` makes the pack from the measurements, `sync` adds devices labelled later, `waves` marks the devices to build first, `groups` puts 12 inventory groups on a page, `sheet` shows six moments of each device under the reference's, `reel` joins the proof clips |
| `done` | the pack's last check: no placeholder, no reference media, no channel name |
| `reel`, `seq`, `zoom`, `sheets`, `clips`, `pair` | sheets and strips for looking |
| `events`, `frames`, `changes` | where things happen, one moment frame by frame, the shot-change detector |
| `motion`, `easing`, `path`, `camera` | the movement of an element, its ease, the framing of each shot, full camera records (`camera summary`, `plan`, `compare`) |
| `text` | `cards`, `font` (several lines at once), `patch` (one detail of an open font, in a renamed copy), `boxes`, `typeon` |
| `look`, `sound`, `soundtrack`, `character`, `plate` | light and grade, sound design (`--stems` says which way it takes, `--stems-wait MIN` allows the slow one), music and silence of whole videos in numbers, drawn characters, a clean background |
| `common` | what 6 to 12 videos of the channel share in editing, sound and in what they show for their words, as spreads for `DNA.md`; our film beside them (remarks only). |
| `merge` | several analyses -> what is stable |

## `source.py`

| Sub-command | What it does |
|---|---|
| `clips` | `check`, `find`, `take`: the exact clip of every footage shot of the plan, one sheet per 9 shots |
| `library`, `cut`, `verdicts` | subject footage: a few searches for the whole film, cut on this machine, your choices |
| `real`, `posts`, `capture` | logos and official media, real posts as cards, real screens (`yt`, `page`, `pdf`) |
| `stock` | generic footage and archives |
| `cutout`, `place` | a photo cut out of its ground (`--batch LIST`: one model for the whole film); the channel's recurring place composed from the subject's footage, with the position of its screen |
| `vision`, `pick` | strips to look at, then one clip per line with credits |
| `window`, `lead-in`, `clean`, `subject`; `filler` anonymous stock on a line about the subject | checks on a clip: hidden cuts, flat opening, burnt-in text, wrong subject |
| `yt` | paced YouTube access and its request log; `--whole ID ... --small-first` takes the 360p copies before the sharp ones, `--list` prints what to ask the Algrow downloader for |
| `sheet` | a contact sheet of all candidates |
| `models` | free 3D models |

## Transitions

| Script | What it does |
|---|---|
| `transitions_find.py CLIPS OUT` | every change of picture of the reference (or of our film), 14 frames each, on sheets |
| `transitions_pairs.py PROJECT OUT.jpg S02 S07:7.1-7.9` | nine moments of each change, both sides together, before the render; with a film file instead of PROJECT, after it |
| `motion_blur.py JOB` | true motion blur for the fast moments: 6 to 36 sub-frames averaged per frame |
| `motion_blur.py join RENDERS OUT` | puts those frames over the rendered parts, or over one film file: same length, sound copied |
| `motion_blur_check.py RENDERS` | the blurred frames against the normal render: finds a picture, a ground or a font that was missing in a transition |

## `qa_gate.py`

| Sub-command | What it does |
|---|---|
| (a film) | the whole gate -> `qa_gate.json`, exit 1 on a blocker. Rows marked `look` are for the eye and never block |
| `review`, `cut-strips`, `relevance` | sheets for eyes: entrances and frames, every cut, each shot next to its words |
| `doctor` | the cause of black and frozen hits |
| `audit` | the browser audit of a route B project |
| `render-scan`, `loop-scan`, `frame-scan`, `motion-scan`, `halo-scan` | the single scanners |

## Worth knowing in `lib/`

- `gatekeeper.py` (the four commands, what is open, what a dismissal needs, the lock of the render scripts), `rulebook.py` (`card STEP`, `questions`, `row NAME`: which rule a finding belongs to).
- `assets/film_starter/film.py` (beside the skill's scripts): the helpers of a film's scene files and the page of every writer; `go.py` is the loop of a writer in one call (one helper a film); `drafts.py` writes a draft of every scene for it; `WRITER.md` there is their brief, `assets/pack_starter/BUILDER.md` the kit builders'.
- `hd_clips.py` is `analyze.py channel clip`: the sharp clips of all moments in one call (`--list FILE`), cut from files on disk
  first (`--from FILE_OR_DIR`), else one YouTube lookup per video. Exact starts, checked against the sweep, listed in `hd/clips.json`.
- `host.py`: the program this skill runs inside, when there is one. On its own it does nothing; a program that ships the skill (the Algrow app) replaces this one file and changes no other.
  `one_browser.py`: which browser a script opens, and no second try when one was named.
- `awake.py start|status|stop --dir JOB` keeps the computer from sleeping: one process per job, 6 hours at most. `run.py` calls it.
- `priority.py CMD ...` runs any command below normal priority; `priority.py power light|normal|full` says how much of the computer every script may take (`browsers()` and `heavy()` in it are the common budget), `priority.py watch --dir JOB` keeps the programs of a job off the slow cores (Windows).
- The first use: `first_use.py` (the questions and the words the user sees), `profile_file.py` (the saved answers, who reads them), `voice_over.py` (script to voice, and what `run.py` says while a film has none), `computer.py` (what is installed, card, memory, disk; the lists of `doctor.py`).
- `common_ground.py`, `edit_numbers.py`: the study behind `analyze.py common`: spreads, one reading of a video. `film_rate.py`: the pictures a second a film was planned at; whoever turns `start_f` into seconds asks it.
- `recorded_audio.py` adds a credited soundtrack to a picture and verifies it.
- The kit: `first_files.py` (which videos, all downloads together), `first_look.py` (candidate pages), `said_seen.py` (`channel said`: every picture with the words spoken over it, `reap/said/`), `channel_feel.py` (pace, word and picture, running object: asked of `DNA.md`, the plan and the film), `effect_moments.py` (one clip, still and strip per effect), `material_set.py` (demo pictures, list in
  `assets/material_set.json`), `pack_parts.py` (list and parts to all pages of the kit), `prove.py` (`compare.py prove`), `pack_gates.py` (the pack's own steps), `pack_verdicts.py` (the reviewer's sheets and verdicts),
  `more_effects.py` (`run.py more`: the films of a kit, the question after the second one, the update that leaves finished effects alone),
  `own_effects.py` (`run.py idea`: effects the channel never made, from words, another channel or a picture; what the user was shown and said).
  `music_answer.py` (`run.py music`: does the user want music; the text of `out/DESCRIPTION.txt`; the tracks that `finish` refuses).
- The film: `shot_clips.py` (`source.py clips`), `scene_clock.py` (pauses, when a scene must be complete), `clip_facts.py` (reads the strips: hardly moves, corner logo, same shot), `film_look.py` (vignette, grain, grade per piece; `measure STYLE` reads them off the channel), `tabs.py` and `cdp_direct.py` (pictures straight from the browser).
- `clock.py`: minutes per kind of work, from CLOCK.jsonl. `whisper_card.py`: lets the word timing use the graphics card.
- `document_shot.py` makes a scrolling article with a highlight.
- `frame_scan.py` needs only Python and ffmpeg: copy it alone to a bare render host.
