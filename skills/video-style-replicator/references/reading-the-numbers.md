# Reading analysis.json

Each number is a measurement, not a verdict. Read it with the contact sheets open.

## Pacing
| key | what it is | how to use it |
|---|---|---|
| `shots`, `cuts_per_min` | hard cuts found | 10-15 = calm documentary, 20-30 = YouTube explainer, 40+ = shorts / hype edit |
| `shot_len.median`, `p10`, `p90` | shot length spread | plan beats from this **distribution**, not from the mean. A p90 of 6 s with a median of 1.8 s means a few long holds (usually talking head or a graphic) among quick b-roll |
| `shot_len_histogram_s` | counts per bucket | copy its shape: the share of shots under 1 s says whether the edit uses rapid-fire montages |
| `pacing_curve_cuts_per_min_30s` | cuts per minute in each 30 s block | almost every channel cuts faster in the hook. Copy the first block, then the body level, then any end change |
| `first_30s_cuts_per_min` | the hook's pace | the hook target for the new edit |

Cuts come from two detectors joined: PySceneDetect (big content changes) and a local-neighbour detector (a one-frame jump at least 3x the change of the frames around it). The second one catches cuts between two shots of the same set: same page, same room, same background colour, which a global threshold misses (on a 3D explainer it found 6 cuts out of 17 that PySceneDetect missed). Cuts that are only camera motion are then removed, except **reframes**: a one-frame jump to a new framing of the same set (punch-in, a new angle on the same page) stays a cut. If a shot on the sheet still looks like two shots, or two shots look identical, check with `analyze.py frames`.

## Energy (motion inside the shots)
`energy`: the mean picture change per second with the cut frames left out, so it measures how much moves **inside** the shots, not how often the edit cuts.
| key | reading |
|---|---|
| `per_second` | the curve itself: plot or read it next to the transcript. Peaks = the action sections |
| `median` | under 0.3 = a calm, posed style (still images, slow moves), 1+ = constant action |
| `calm_share`, `longest_calm_s` | share of near-still seconds and the longest still run. A long calm run with few cuts is a held graphic, a slow 3D turntable or a talking head: check which on the sheet |
| `peak_at_pct` | where in the video the energy peaks (0 = start, 1 = end) |
| `first_2s_vs_median` | the hook's energy against a usual 2 s: above 1 = the video opens on movement, under 0.5 = a still open |
| `first_moving_second` | first second with real movement |

Cuts per minute and energy are two different paces: an edit can cut slowly over busy footage, or cut fast between still pictures. Copy both.

## Cadence and returns
`cadence` (per shot: `cadence`, `new_frame_share`, `hold_share`): how often the picture really changes.
- `ones` = a new picture every frame (3D renders, live footage, smooth motion graphics). `twos` / `threes` = a new picture every 2 or 3 frames: hand-drawn or cut-out animation, or a stylised low frame rate. Copy it: a cut-out style rebuilt on ones looks too smooth, and the eye notices.
- `still` = a held picture (a graphic, a photo without a move). `hold_share` = share of the shot spent in long holds inside an otherwise moving shot (the character stops, the graphic lands and waits).
- Shots under 0.5 s are left out (too few frames to tell).

`returns_to` on a shot (and `returns.share` overall): the shot comes back to the camera setup of an earlier shot, at least two shots back. The edit cuts away (an insert, a reaction, a map) and returns. A high share = an edit built on a few fixed setups (interview, desk, one 3D set filmed from 2-3 angles); near 0 = every shot is a new picture (stock and archive montages). Rebuild it with the same number of setups, not with new ones each time.

## Camera / motion
`camera_moves`: share of shots by detected motion between their first and last frame. `static`, `zoom_in`, `zoom_out`, `pan_left/right`, `tilt_up/down`, `handheld` (small random motion), `fast` (too much motion to classify).
- `zoom_in` high on stills = Ken Burns on photos (look at the sheet: are those shots photos?).
- `static` very high with many cuts = punch-in editing on a talking head or cut-on-cut stock.
- Note the **speed** of the moves from a frame strip: a 5 % zoom over 3 s and a 20 % zoom over 0.4 s are different devices.
- `camera_path` (summary): the WHOLE shot measured first frame against last (ORB + RANSAC, ECC fallback). `push_share` / `pull_share` / `pan_share` / `hold_share` of the shots of 0.8 s or more, and `push_pct_s` {median, p10, p90} = zoom % a second. A push of 2 %/s reads "static" between two frames 0.2 s apart; this does not. Per shot: `zoom_total_pct`, `push_pct_s`, `path`; `move_sample` keeps the old 0.2 s label, and `move` becomes `zoom_in` / `zoom_out` when the whole shot pushes or pulls. Copy the push speed into the build: it is a large part of a documentary's feel.

## Transitions
- `hard_cuts`: the default. Most styles are 90 %+ hard cuts. Pop-ins (a label, photo or arrow appearing on a held picture, the rest of the frame unchanged) are NOT cuts: they go to `transitions.pop_ins` (time, box) and `pop_ins_per_min`; `cuts_per_min` counts new scenes only, `changes_per_min` both. `--keep-pops` restores the old count.
- `dark_cards`: dark frames with text or lines on them (a white quote on black, a red title box on charcoal). They are cards, not black transitions, and are left out of `black_transitions` and `black_frames`.
- `black_frames` / `white_flashes`: dips and flashes at these times. A flash on every section change is a device; one flash is an accident.
- `gradual_candidates`: dissolves, whip pans, zoom transitions **or** just fast action. Always look at 2-3 of them with `analyze.py frames` before calling them a device.
- `black_transitions`: every passage through black, typed by the ramps around it: `dip` (fades down then up), `cut_fade_up` (hard cut to black, the next picture fades up: `brighten_frames` long), `fade_down_cut_in`, `cut_cut`, plus `open_from_black` / `fade_to_end`. A type that repeats on the same kind of moment (e.g. every archive photo enters with `cut_fade_up` over 10 frames) is a device: copy its frame counts.
- `seams` / `cut_seams`: what carries each hard cut, so it does not jar:
  - `ground`: the frame edges and overall brightness stay the same (same set, same tone);
  - `anchor`: most of the picture or the horizon line stays in place;
  - `blur`: the cut hides in a blur or a defocus;
  - `motion`: movement runs through the cut at a similar speed;
  - no device = a **bare** cut.
  `bare_share` is part of the style: a calm 3D explainer may carry 60 % of its cuts with the same set, a hype edit is mostly bare cuts on the beat. `reframe_share` = cuts that are a new framing of the same set. When the draft's bare share is far above the reference's, the edit feels choppier than the reference even at the same pace.

## Look
| key | scale | reading |
|---|---|---|
| `brightness` | 0-255 mean luma | < 90 dark / moody, 90-140 neutral, > 140 bright / airy |
| `saturation` | 0-255 mean HSV S | < 60 desaturated / archival, 60-110 natural, > 110 punchy |
| `contrast` | luma std | < 45 flat / faded, > 65 crushed / high contrast |
| `warmth` | R - B mean | > 10 warm (orange grade), < -5 cold / teal |
| `edge_density` | share of edge pixels | high = busy frames (text, UI, crowds), low = clean / minimal |
| `palette` | 6 main colours with share | the brand colours usually show up here: check them against the graphics on the sheet |

Copy the grade with `render_edl.py`'s `grade` block, then re-measure: aim for brightness ±10, saturation ±12, warmth ±4.

## Faces
`shots_with_face`: share of shots with a detected face. > 0.5 = presenter-led. `shots_with_big_face` (face > 3 % of the frame) = close talking head. Low face share + many cuts = b-roll driven narration.

## Audio
| key | reading |
|---|---|
| `integrated_lufs` | YouTube normalises to about -14. -16 to -12 is normal |
| `loudness_range_lu` | < 6 = heavily compressed voice (typical for YouTube narration) |
| `silence_ratio`, `silences_per_min` | how much breathing room: jump-cut editing removes almost every silence (ratio < 0.05) |
| `sfx_spike_on_cuts` | share of cuts with an audio spike: > 0.3 means whooshes / hits on cuts are part of the style |

## Speech (with --transcribe)
`wpm_while_speaking`: 140-160 calm, 170-190 YouTube explainer, 200+ shorts. `avg_sentence_words`: short sentences (< 12) usually go with fast cuts.
`cut_alignment` (when present): share of cuts that land on a word start or a sentence start. High = the editor cuts on the words; plan cuts on sentence starts.

## Several references
`analyze.py merge` gives each metric's `cv` (spread / mean). cv < 0.15 = the channel's style, copy it exactly. cv > 0.4 = it depends on the topic, do not treat it as a rule.
