# The gate's rows: what they mean and when they are wrong

Open this when `review` stops on a row of the finished film. `S="<skill_dir>/scripts"`. Rows from before the render and the rows in motion: [findings](finish-review.md).

- A row is a place to look, not a verdict: open the picture it names at full size.
- Fix a fault where it starts. When one is there, others share its cause.
- `python "$S"/qa_gate.py doctor out/qa_gate --timeline project/timeline.json` gives the cause of each black or frozen hit (a join, a clip that ran out, a black source, lost frames) and the pieces to film again.
- The timeline tells designed cards from footage. Without it a held card reads as a freeze.
- A source's own frame rate (24 or 25 fps in a film of 30) is no fault, and never stops anything.
- Rows that never stop: `cut_sheets`, `filter-to-check`, `flat_to_look_at`, and all that the table marks *look*.

| # | Rows | What a viewer sees | Usual cause and repair | Usually none when |
|---|---|---|---|---|
| 1 | `flash`, `black_frame` | one black frame at a cut | a clip shorter than its window, a start off the frame grid: [clean cuts](finish-review.md#clean-cuts) | the dark is a designed card |
| 2 | `unplanned_cut`, `stray_frame`, `micro_shot`; *look:* `cut_in_shot`, `cut_timing`, `cut_in_card`, `short_shot` | a splinter of another scene | the source window lies on a cut of the source: `source.py window` starts 3 frames after one and ends 3 before the next | the source's own edit inside a longer take; a cut inside a device that belongs to it |
| 3 | `loop`, `freeze`, `short_freeze`, `freezedetect`, `source_window` | a clip stands still before the cut, or starts again | the window is shorter than the time on screen: a longer window, a split shot, 0.8 of the speed at least | an eased settle, a counter that is the only thing moving, a held card |
| 4 | `shape`, `flat_slab`, `gpu-filter` | a flat ellipse, band or box over the picture | a CSS filter on this graphics card: [GPU render trap](finish-review.md#gpu-render-trap). Green frames: an HDR clip, `normalize_clips.py` | a plain shape of the design |
| 5 | *look:* `box_candidate` | a box round a logo | a shadow that draws its bounding box, or a PNG with its own ground: alpha 0 on its outer pixels | a card, a screen |
| 6 | `grade_pop` | vignette, grade or grain pops in after a cut | a look on single clips: it belongs over the finished film | seldom: hits that looked false were real |
| 7 | (route B: letters cut) | the foot of g, j, p, q, y is missing | the clipping box is as tall as the line: 0.25 em of padding | |
| 8 | `read_time`, `title_readability`, `title_ocr_only`, `title_passing` | a text gone before it is read | count the time it is whole on screen: longer, or fewer words | lettering inside the footage; a stylised title that reads well (below) |
| 9 | `card_build` | a list cut before its last item | a card needs its items, then their reading time: more time, or fewer and larger items | |
| 10 | *look:* `reframe` | the subject at the edge, or blur in the middle | the crop follows the frame, not the subject: the centre `reframe.py` suggests | an aerial, a crowd, a skyline: nothing is the subject |
| 11 | `move_judder`, `frozen_end`; *look:* `move_judder_card`, `move_hitch_minor`, `speed_step` | a zoom in steps, footage that stutters | a move held on twos: a new value every frame, below a pixel; a source with doubled frames: `normalize_clips.py`; a clip that runs out under a move | the source's own frame rate |
| 12 | `edge_band`; *look:* `edge_band_static`, `edge_band_unconfirmed` | a grey or black band at an edge | the move leaves the picture: clamp it, crop the bars of the source | a dark margin that belongs to the source and is there from the first frame |
| 13 | (the reviewer) | footage that only shares a word with the line | `source.py vision`, `source.py verdicts`: nothing rejected is left | |
| 14 | *look:* `lead_in` | the shot opens on a title or an empty moment of its source | start where the thing is already on screen | a logo's own opening, on purpose |
| 15 | `source_repeat`, `source_window` | the same clip again | another video (rule R24) | a return on purpose with another moment: `"again"` in the plan |
| 16 | `linger` | the picture stays after its idea is over | the picture changes with the phrase, within 0.5 s | the next line is about the same thing |
| 17 | (route B: `squash`) | a logo or a card pressed flat | set one dimension only, never `object-fit: fill`, scaleX = scaleY | |
| 18 | `arrow-*` of `look` | the shaft pokes out of its head, or stops short | the shaft ends at the head's base, the tip within 6 px of the target | |
| 19 | `device_repeat`, `device_often` | the same effect with the same look again | another device; or another ground, angle and content, 90 s apart | the channel itself does it at that rate |
| 20 | `halo`, `halo_own_colour` | a coloured fringe when a cut-out appears | key colour in the edge: despill, choke the matte, nothing coloured behind an inserted screen | a card fading in on a coloured ground |
| 21 | `entrance_variety` | every label arrives in the same way | [varied entrances](finish-review.md#varied-entrances) | |
| 22 | `filler` of `look` | a key word over a blurred clip | a real thing, or one of the kit's devices | |
| 23 | `voice_level` | the voice jumps between two parts | level the parts before joining: `mix_audio.py voice` does it | a passage that is quiet on purpose |
| 24 | `music_level`, `sfx_level`; *look:* `music_drift`, `music_quiet`, `sfx_near_voice`, `music_level_est` | music or an effect over the voice | less of it, and mix again: 18 to 22 dB under the voice. Drones: another track | one word at the edge of a transition |

`NOT MEASURED` in the rows of sound: the stems of the mix are missing (`build/stems`).

## Reading titles at phone size (row 8)

Titles, headlines and closing copy are declared in the shot's `texts` with their exact words and the film seconds in which they stand still: `{"text": "CHAPTER 11", "kind": "title", "start": 27.1, "end": 29.64}`, one entry a line. Other text that must be read gets `"essential": true`, a closing title
`"device": "closing title"` on its shot. A title or an end card without a declaration stops.

`title_readability` reads each of them at three moments in the final file, at 360 px wide: the words in order, at least 12 px high, 2 % inside the picture, a contrast of 3 to 1, 3.5 words a second at most. Capitals, accents and punctuation are not compared: check them by eye. Open its images in
`title_readability/` at 100 %. A stylised title that reads well is dismissed with that image; one that is really hard to read is simplified, enlarged, shortened or held longer.

## Four things worth knowing

- **Screens stay centred and still.** A game, an app or a screenshot shows its content whole, within 2 % of the centre, with a push of 1.03 at most, unless the channel's own device moves it.
- **Two nearly identical shots in a row** look like a jump: make them one, or give the cut a designed transition.
- **The source's own titles and subtitles** never sit under ours.
- **The end**: how long the last picture holds and how long the fade takes stand in the plan (rule R14); the book, the mix and the film need the same two numbers (`--fade`, `--black`).
