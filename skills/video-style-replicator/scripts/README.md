# scripts/

Open this to find which script does something. The step files give the exact commands; `python scripts/<name>.py -h` gives
every option. Twenty-two entry points; the modules in `lib/` are called by them.

| Entry point | What it does | Step |
|---|---|---|
| `run.py` | the job checklist: `start`, `status`, `check`, `review`, `confirm`, `waive`, `finish` | all |
| `doctor.py` | which tools are installed | setup |
| `analyze.py` | measures videos, takes a channel apart, creates the pack (below) | 1, 2 |
| `compare.py` | scores a device or a film against the reference: `prove`, `device`, `diff`, `stats` | 1, 5 |
| `build_timeline.py` | plan + word timings -> timed shots | 2 |
| `mix_audio.py` | `voice` levels the narration, `mix` makes the soundtrack, `report` measures it | 2, 5 |
| `source.py` | finds and checks material (below) | 1, 3 |
| `source_queue.py` | one paced queue per machine for Commons, Openverse, archive.org, Wayback and page captures; cuts windows | 1, 3 |
| `normalize_clips.py` | makes clips safe to render: frame rate, HDR, bars, size, keyframes. Also runs alone on a render host | 3 |
| `reframe.py` | recentres boxed or portrait clips; checks that pushes end on their subject | 3 |
| `shotbook.py` | the shot book: `Book.shot` writes a shot, `book` assembles and checks the film | 1, 4 |
| `stills_check.py` | `times`, `check`: text, fit and pair sheets from stills or from the finished film; `rules`, `pack`: the finish rules on shots or devices; `byeye`: the by-eye sheet | 1, 4, 5 |
| `scenekit.py` | writes a scene that lasts: one 3D world, things added on the words, one camera | 4 |
| `origin_check.py` | rule R20: blocks placeholder text copied over the frame, hints for the rest | 2, 5 |
| `local_render.py` | the film on this machine, in parts side by side | 5 |
| `fingerprint.py` | the film as a whole against the channel: `measure`, `gate`, `sheet`, `blind` | 1, 5 |
| `materials_check.py` | the scene list against the channel's shares of footage, pages, people and 3D | 2 |
| `edge_check.py` | every line of text against the frame edges through the whole camera move, before any render | 5 |
| `motion_check.py` | arrivals, boxes, scene ends and grounds, frame by frame | 5 |
| `picture_check.py` | pictures that go dark at once, an older layer in a fade, a picture shown twice | 5 |
| `pod_pipeline.py` | clips, stills and render on a rented GPU host | 4, 5 |
| `finish_film.py` | the look, the fade and the sound on the rendered film | 5 |
| `qa_gate.py` | every automatic check of the finished film (below) | 5 |
| `hf_build.py` | the automatic builder of route B | other routes |
| `render_edl.py` | the ffmpeg assembler of route A; `captions` writes burnt-in captions | other routes |

## `analyze.py`

| Sub-command | What it does |
|---|---|
| (a video file) | cuts, pace, movement, colour, loudness, words -> `analysis.json` |
| `channel` | `pick`, `fetch`, `sweep`, `analyze`, `devices`, `style`, `inventory`, `clip`, `words`, `local`, `all` |
| `pack` | `init` makes the pack from the measurements, `sync` adds devices labelled later, `sheet` pairs stills with references |
| `done` | the pack's last check: no placeholder, no reference media, no channel name |
| `reel`, `seq`, `zoom`, `sheets`, `clips`, `pair` | sheets and strips for looking |
| `events`, `frames`, `changes` | where things happen, one moment frame by frame, the shot-change detector |
| `motion`, `easing`, `path`, `camera` | the movement of an element, its ease, the framing of each shot, full camera records (`camera summary`, `plan`, `compare`) |
| `text` | `cards`, `font`, `boxes`, `typeon` |
| `look`, `sound`, `character`, `plate` | light and grade, sound design, drawn characters, a clean background |
| `merge` | several analyses -> what is stable |

## `source.py`

| Sub-command | What it does |
|---|---|
| `library`, `cut`, `verdicts` | subject footage: a few searches for the whole film, cut on this machine, your choices |
| `real`, `posts`, `capture` | logos and official media, real posts as cards, real screens (`yt`, `page`, `pdf`) |
| `stock` | generic footage and archives |
| `vision`, `pick` | strips to look at, then one clip per line with credits |
| `window`, `lead-in`, `clean`, `subject` | checks on a clip: hidden cuts, flat opening, burnt-in text, wrong subject |
| `yt` | paced YouTube access and its request log |
| `sheet` | a contact sheet of all candidates |
| `models` | free 3D models |

## `qa_gate.py`

| Sub-command | What it does |
|---|---|
| (a film) | the whole gate -> `qa_gate.json`, exit 1 on a blocker |
| `review`, `cut-strips`, `relevance` | sheets for eyes: entrances and frames, every cut, each shot next to its words |
| `doctor` | the cause of black and frozen hits |
| `audit` | the browser audit of a route B project |
| `render-scan`, `loop-scan`, `frame-scan`, `motion-scan`, `halo-scan` | the single scanners |

## Worth knowing in `lib/`

- `priority.py CMD ...` runs any command below normal priority.
- `recorded_audio.py` adds a credited soundtrack to a picture and verifies it.
- `document_shot.py` makes a scrolling article with a highlight.
- `frame_scan.py` needs only Python and ffmpeg: copy it alone to a bare render host.
