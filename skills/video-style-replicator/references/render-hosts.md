# Render hosts: this machine or a rented GPU

Open this when you prepare a rented host, when a render fails, or when a local render makes the machine unusable.
`S="<skill_dir>/scripts"`. Normally `run.py film` does all of it ([step 6](../steps/5-check-and-render.md#6-film)). Every command here that joins a whole film
refuses while the film's `look` is open (`NOT JOINED`): that is the next step, not a fault of the render.

## On this machine

**Keeping it usable.** Every script of the skill runs below normal priority. When the user says that the computer is slow,
run `python "$S"/lib/priority.py power light` at once: it moves the running programs too, and it wins over every level set
in a shell. Then have at most two heavy programs at work and keep 6 GB of memory free. `power normal` or `power full`
when the user has left. `VSR_PRIORITY=idle|below|normal` sets the level of one shell; never write `normal` into the brief
of a helper, and prefer `below`, because on Windows the idle class can leave a process almost unscheduled. For the HyperFrames
command, use the wrapper:

```bash
python "$S"/lib/priority.py npx hyperframes@0.8.162 render project ...        # macOS, Linux
python "$S"/lib/priority.py npx.cmd hyperframes@0.8.162 render project ...    # Windows: npx.cmd, not npx
```

`--workers` sets how many Chrome windows render at once: 2 or 3 on a laptop. If the machine slows down for its user,
lower the workers, not the quality.

**Someone is using the PC.** Never more than 14 Chrome windows in all. When its user says it lags, do not stop the render: give its processes the
lowest priority, keep four fast threads for the user's own programs (`psutil.Process.nice`, `cpu_affinity`), and render the next parts one at a time.
If it has to be stopped, the same command with `--resume` keeps the finished parts (`local_render.py`) and pictures (`motion_blur.py`).
Nothing heavy runs next to a render: no picture finish, no second encode. Checks on finished parts are fine.

**The encode must be on the graphics card.** `local_render.py` prints it for each part. HyperFrames falls back to the processor in silence when its
two-second test of the card is late; `lib/gpu_probe.mjs` gives the test more time.

**Speed.** `--gpu` encodes with the graphics card. `--browser-gpu` draws with it: a still then takes about 10 s, against
several minutes when Chrome draws in software.

**A scene that needs HyperFrames' own player** (`run.py film` ends with 3 and names it), and every scene when the fast camera does not work here:

```bash
python "$S"/local_render.py project --out project/renders --parts 12 --at-once 3 --workers 3      # --only 4,7 makes parts again, --resume keeps finished ones
python "$S"/finish_film.py project --renders project/renders --audio build/mix.wav --vignette 0.35 --grain 2 --fade 3.5 --black 1.0 \
  --out out/final.mp4 --prelook out/final_prelook.mp4
```

`--vignette`, `--look-png`, `--grain` and `--grade` take the values of `style/look.json`; leave out what the channel does not have. They belong here and not into the pages, so that they never jump at a cut. A part of the film for a look: `fast_render.py project --range 1:02.5 1:07.5 --out DIR`, a folder of its own.

**When it fails**

| Symptom | Do |
|---|---|
| "Navigation timeout of 10000 ms exceeded" | `PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS=240000`, a local `gsap.min.js`, fewer programs running |
| a failed frame extraction with many clips | run it again: a 110-clip film failed once and passed the second time; if it persists, make the clips again with closed GOPs (`normalize_clips.py project/assets --in-place`) |
| a render some frames short | render it again; `finish_film.py project --renders project/renders --out out/final.mp4 --check` only counts frames |
| a clip shows its first frame only | its `<video>` has no id, or its file has sparse keyframes: normalise it |

HyperFrames 0.8.162 always renders the whole timeline, so a fix render costs a full render. Take that into account when
you decide what is worth fixing.

**Finish.** `finish_film.py` makes one encode of the whole film with the look, the fade and the sound. `--encoder gpu` is
about 3.5 times faster than x264 on four threads and gives a larger file.

## On a rented GPU host (`pod_pipeline.py`)

Only for the shot book. It cuts the clips, renders the film in parallel parts, applies the look, adds the sound and
downloads only the finished film. It needs a RunPod account with credit, an SSH key, and `pod-dev.mjs`, a small tool that
creates and removes the machine; point `CODE_VIDEO_STUDIO` at the folder that holds `tools/pod-dev.mjs`. If you do not have
it, render on this machine. Renting costs the user money: ask first, and check the balance, because the provider deletes
machines when it reaches zero.

**During the film**

```bash
python "$S"/pod_pipeline.py up --state <slug> --hours 3                 # when the scenes are begun; it deletes itself after --hours
python "$S"/pod_pipeline.py sync project --state <slug>                 # after each chapter: uploads what is new, cuts clips in the background
python "$S"/pod_pipeline.py scan project --state <slug>                 # hidden cuts in the footage windows (instead of the book's scan)
python "$S"/pod_pipeline.py snap project --state <slug> --at 1,2.5 --out project/stills
python "$S"/pod_pipeline.py status project --state <slug>
python "$S"/pod_pipeline.py down --state <slug>                         # at delivery
```

**After the download** the film is held against stills of its own scenes (`FILM = SCENES`, a minute): a browser under load can lose the transparency of a cut-out for some pictures, and no program reports it. `BROKEN PICTURE`:
the command it prints films those scenes again here and puts them in their place (`python "$S"/lib/film_true.py PROJECT FILM.mp4 --repair OUT.mp4`, good for any render, also a local one). Then add the sound.

**Clips are described, not encoded here.** In a shot file:

```python
from pod_pipeline import Cuts
C = Cuts("project", "c3")
C.cut("s041", "library/VIDEO.mp4", ss=83.2, dur=4.0, vf="crop=568:320:70:40", url="<public source, if any>")
C.check("s041", strip="review/look/s041.jpg")       # hidden cuts + a strip, read from the source
```

The shot then uses `s041` as if `project/assets/s041.mp4` existed. Book with `--no-cut-scan` and run `scan`, because the
book cannot scan files that are not here and skips them silently.

**Measured** on a film of 9 min 38 s with 110 clips, on an RTX 4090 with 31 processors: cuts 52 s in all, render 205 to 253
s in 5 parts, finish 80 to 130 s, download 12 to 25 s. From booked project to final file: 6.1 to 7.1 minutes. The same
film took about 52 minutes when clips and finish were made on the laptop.

**Good to know**

- Parts are cut at shot boundaries, so no pre-roll is needed. A failed or short part is rendered again (`--retries 2`).
- `--preset faster` is the default here: 1.6 times faster than `medium`, no visible difference.
- `--prelook` leaves the version without the look on the host. The gate then reads the edges from the final film.
- Cuts can start one frame earlier with an older ffmpeg than with ffmpeg 8; `up` installs ffmpeg 8 for that reason. A few
  shots may still be one footage frame off, which nobody sees.
- Datacentre addresses are refused by YouTube: download sources at home and let `sync` send them.

## Filming on the rented host

After a clean `run.py look`:

```bash
python "$S"/pod_pipeline.py sync project --state <slug>
python "$S"/pod_pipeline.py render project --state <slug> --audio build/mix.wav --look-png LOOK.png --grain 2 \
  --fade 3.5 --black 1.0 --out out/final.mp4
python "$S"/pod_pipeline.py down --state <slug>            # when the film is delivered
```

Then `python "$S"/run.py review --dir .` as always. About $0.90 for the hour of rental.

