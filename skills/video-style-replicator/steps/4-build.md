# Step 4: build the shots

**Goal.** Every shot of the plan exists as its own composition, made by calling the pack's devices with the film's
content, and the whole film is booked into one project without a blocker.

**You need** `build/timeline.json`, the files in `project/assets/` (with `gsap.min.js` and the pack's own assets), and
the pack. Run the commands from the film's job folder. `S=<skill_dir>/scripts`, `STYLE=../<slug>-pack/style`.

**You leave behind** `project/index.html`, `project/timeline.json`, `project/shots.json`,
`project/build_report.json`, and `audio/cues.json`. `run.py` checks: `build`.

## Actions

**1. Start the render host now** if you use a rented one (`pod_pipeline.py up`, see
[render hosts](../references/render-hosts.md)). It takes a few minutes and is needed at the end of this step.

**2. Turn the timeline into frames.** For each shot, `start_f = round(start * 30)`, and its end is the next shot's
start. Shots touch exactly: no gap, no overlap. With several builders, fix this list first and give each builder one
chapter, one file (`shots/c1.py`, `shots/c2.py`...). Nobody writes in another's file.

**3. Write the shots.** One file per chapter; each call writes `project/compositions/<id>.html` and
`project/build/shots/<id>.json`:

```python
# shots/c1.py
import sys; sys.path[:0] = ["<skill_dir>/scripts", "../<slug>-pack/style/pack/devices"]
from shotbook import *
from d07 import tv_frame
sb = Book("project", fps=30)
REF = "../<slug>-pack/reap/hd/VIDEO_251-259.mp4"

# a device from the pack
tv_frame(sb, "s014", 1245, 1347, "s014", clip_in=0.3, ref=(REF, 4.0, "412,180,1096,720"),
         line="In March the company announced it on stage.", type="graphics", role="footage",
         subject="the presenter on stage", texts=[{"text": "March 2019", "kind": "title", "start": 41.9, "end": 44.7}])

# plain footage with the reference's slow push
sb.shot("s015", 1347, 1428, ref=REF, at=31.0, box="0,0,1920,1080", device="",
        look="full-frame street footage", moves="push 2 % per second, linear", why="holds while the line is said",
        meta=dict(line="People queued for hours.", type="broll", role="footage", subject="a long queue outside a shop",
                  windows=[{"src": "assets/s015.mp4", "in": 0.3, "out": 3.0, "at": 0.0}]),
        body=layer("cam", "cam", vid("s015", "v", 0, 2.7, 0.3)),
        code="function draw(t){source(t); move(get('cam'),0,0,1+0.02*t);}")
```

- `draw(t)` is called for every frame with `t` in seconds since the shot started. Everything on screen is computed from
  `t`: no timers, no randomness, no CSS animation. Helpers (`out`, `ein`, `mid`, `move`, `hl`, `reveal`, `vblur`) are
  listed at the top of `$S/shotbook.py`.
- `ref`, `at` and `box` name the one reference moment the shot is compared with. Plain footage has one too: a footage
  shot of the reference with the same role.
- `windows` lists every piece of footage (seconds in the source). The book scans them for hidden cuts.
- `texts` lists every title with its exact words and the film seconds during which it is settled and readable. The
  stills check and the gate read them from the picture.
- An element that marks words on a page carries `data-mark="the words"`, so that the checks can follow it.
- `cards`, `insets` and `boxes` are declared by the devices that place text in a card, footage in a frame or a box round
  a target.
- Something that breaks a finish rule on purpose says so in at least 3 words: `designed="..."` on a very short shot,
  `labels=[{"text": "...", "leaves": "..."}]` on a text that goes before the cut.

**Scenes that last.** When `SCENES.md` holds one world for many seconds, write the scene as one composition with `$S/scenekit.py` (its header is the manual): a fixed ground, one
camera path, and elements that enter on words (`words.json`), so nothing restarts at a line change. One camera move is one curve: through an opening, take the
recipe of [camera moves](../references/camera-moves.md) (R17). A line that leads the eye is `guide()` (R32), a lit tag on a page is `page(pills=)` (R26). Whatever
flies keeps out of a clear zone round every text (R33). What leaves during a fast camera move fades out: thrown out at speed as well, it leaves streaks. Many
copies of one picture go on one canvas, drawn from one loaded file. Blur filters written in SVG
need `color-interpolation-filters="sRGB"` (R16). The strip behind a text takes its width from the measured text, not from a number (R15). Before a chapter
card, let the scene run about 2.5 s under the card while it recedes and dims (R18).

**Before each shot, say in one sentence** what the viewer looks at, what moves, and why it moves at that instant. That
is `look`, `moves` and `why`. When you cannot answer the third, the movement is decoration: remove it.

**4. Join the shots.** Most cuts are the plain cut the reference uses. For each cut, check three things on paper:

- The first frame of a shot is already the picture, not an empty background waiting for something to arrive.
- A device finishes: it enters, can be read, and leaves or is cut after its hold. It is not cut mid-movement.
- A zoom arrives somewhere: it settles on its subject and holds for a moment, or it carries into the next shot. A zoom cut
  while it is still fast looks like a mistake.
- Consecutive shots about one thing follow each other directly.

Before the first scene, read [transitions](../references/transitions.md): both pictures move, and `$S/transitions_pairs.py` shows every change before the render.
In the shot book the change is one word in the meta of the scene that arrives: `arrive="slide u"` (`whip l`, `push`, `dissolve`; a hard cut is the default), at
the reference's rate. Film length, cues and words stay as they are. `python $S/lib/transitions.py project --look look/changes` shows all of them frame by frame. Cut the clip of an
arriving scene with half a second in front (`cutclip(..., before=.5)`); a sentence that types itself arrives by a cut.
`cut` is the default. An entrance style that returns in more than a quarter of the shots becomes visible: vary it with
the pack's other entrances.

Motion blur for scenekit scenes is made between the local render of step 5 and `finish_film.py`, which then takes `--renders project/renders_blur` (the rented host
adds the look by itself, so this join is not for its films):

```bash
python $S/motion_blur.py . && python $S/motion_blur_check.py project/renders      # look at every line with <<<
python $S/motion_blur.py join project/renders project/renders_blur
```

Stopped half way: `python $S/motion_blur.py . --resume` keeps the finished pictures.

**5. Write the sound cues** as you build: `audio/cues.json`, a list of `["file-stem", film_second, duration, volume]`.
Follow `style/sfx_map.json` (which event gets which sound) and use recorded files only. A sound lands on the frame
where the thing happens. Write moves, hits, paper and pen strokes with their plain names (`whoosh`, `hit`, `paper`, `pen`), a volume that says how big the thing is (0.2 a
small label, 0.6 the whole picture; a level measured on the channel, in dB under the voice, is `0.5 * 10^((18 - dB) / 10)`) and, for a whoosh, how long the move lasts. Then every one gets its own recording. A sound says
what the eye sees: `pen` for crossing out, never glass or a crack where nothing breaks (R31):

```bash
python $S/sfx_vary.py audio/cues.json --out audio/sfx --sources build/audio-sources.json     # OK: varied; answer every `look` line
```

**6. Book the film.**

```bash
python shots/c1.py && python shots/c2.py                 # every shot file
python $S/shotbook.py book project --words build/words.json --total TOTAL --theme $STYLE/pack/theme.css \
  --style $STYLE/style.json --fade 3.5 --black 1.0       # TOTAL, fade and black as in step 2
```

It writes the project and prints `BLOCK` lines for gaps, a missing reference moment, a source cut inside a window, a
length that does not match, effects that break in the renderer, and the same device twice in a row. Fix each one in
the shot or the plan. For the device mix, choose another device from the usage entries or give the shot plain footage.
It ends with `look` lines: words that are cut off by the next scene, empty dark starts, a picture that comes back, devices that return early. Go through them
**before** the render, by eye; they never stop you. Give `--voice voice.wav` when it does not lie beside `words.json`.

Settings the book reads from `style.json`, when the defaults do not suit the channel: `"variety":
{"no_repeat_within": 4, "min_distinct_per_min": 5}`, and `"blocked_devices": {"D12": "reason"}` for a device you decided
not to use.

Then let the builders check their own shots, without any still:

```bash
python $S/stills_check.py rules project --only s014,s015      # the finish rules, measured in the shot's page
```

It needs one booking first. After that it reads the newest version of each shot.

A film built as several projects passes `--prior PART1/project/timeline.json`, so the device mix is checked across them.

If the clips are cut on a rented host, their files are not here: book with `--no-cut-scan` and let
`pod_pipeline.py scan project` do that check.

## Rules the renderer imposes

- Every `<video>` needs an id and a window; use `vid()`, which sets both.
- No `backdrop-filter`, and no vignette, grain or grade in the page: they are added to the finished film, where they
  stay constant.
- Fonts are local files loaded in the pack's `theme.css`, never a system font that the render machine may not have.
- Above about 70 clips in one composition, extracting frames can fail. Split the render, not the film (step 5).

More traps, for a composition that renders wrongly: [other routes](../references/other-routes.md#hyperframes-traps).
Camera moves with measured numbers: [camera moves](../references/camera-moves.md).

## What good looks like

Shot files are short: mostly calls to pack devices with the film's content. When you find yourself rewriting a device
inside a shot, the pack's version needs an argument; add it there, so the next film has it.

## Common mistakes

- **A device's own icons or fonts missing from `project/assets/`.** They render as nothing, without an error.
- **Longer words than the device was proven with.** Respect the text length in `needs`, or shorten the copy.
- **Coordinates guessed for a highlight or a box.** Take them from the capture (`source.py capture pdf --find` gives
  them) or from text recognition on the image.
- **Rendering shot after shot to look at them.** The next step shows all of them at once, much faster.

## Done when

`project/build_report.json` has an empty `blocking` list and `run.py check build --dir .` passes. Next:
[5-check-and-render.md](5-check-and-render.md).
