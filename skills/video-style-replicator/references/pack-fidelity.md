# Reproducing a finished shot

## Before building the pack

Find the strongest previously approved output for the same project if available. Use it as a production-quality baseline and the source clips as the style target. Check both at normal playback speed. Do not copy reference frames into the deliverable.

Choose a difficult recurring shot with a transition into the next shot. Record source timecodes, the dominant subject, readable text, layers, texture, font weight, camera displacement, easing, cut length and sound cue offsets in BREAKDOWN.md. Find or create cleared replacement material with comparable detail, action and framing before coding. Reuse approved project assets and working components when available. Keep sources and rights in CREDITS.md. Use the skill's film sourcing workflow for footage even on a pack job.

Build that short sequence first with final assets and audio. Compare it at playback size, then inspect entry, hold and exit side by side. If the effect disappears when paused, check adjacent frames. If the scene reads like a wireframe, fix the content before adding polish or multiplying the template. If suitable material is missing, report the specific gap and keep the result marked as a prototype.

## Device proof (run.py step `proof`)

At most 10 core devices per round (style.json); the rest wait in style/BACKLOG.md. For each core device, before the
reel: render it alone (`compare.py device PACK --scene compositions/<id>.html --fps <the reference's fps> --out style/proof/<ID>/ours`; a 30 fps clip against a 60 fps reference repeats every frame and blurs the timing), score it
against its reference moment (`compare.py diff REF --ref-from S --ref-to S style/proof/<ID>/ours/clip.mp4 --mode device
--box x,y,w,h --out style/proof/<ID>`; `--curves-only` when the words differ), watch side_by_side.mp4 and worst.jpg,
fix, score again. A bar that cannot apply (another text, another picture) is explained in PROOF.md as
`off-ok: <bar>: <why, 6+ words>`; everything else OFF is fixed. One line per device in style/proof/PROOF.md:
`- ID: match|close | what matches (content, layout, motion) | what still differs`.

## What to preserve

- A video grid needs distinct, relevant thumbnails, plausible titles, metadata and the observed focus change. A document needs readable copy and real line wrapping under its highlight. A character needs the appropriate silhouette, lighting and motion. Match the reference's actual degree of abstraction.
- Keep the measured rhythm and visual hierarchy. Make the short demo a connected sequence on one subject. Show fewer effects when the time limit would force an unrelated parade of examples.
- If necessary, keep the short user demo outside pack/renders and render a separate complete proof reel there for the checklist. The newest MP4 in pack/renders is the proof. Mark every device against that file. Keep renders, sheets and review in that order.
- Where sound is mapped, source and mix the actual cues. Listen for sync, clipping and silence. An audio stream alone proves none of these. Only for a user-requested silent demo, quote that instruction in style/SILENT.md.
- Use the reference footage for comparison only. Fill the device with the SUBJECT's real material (a real thumbnail, a real page screenshot, a real document page: `source.py capture`). Draw an interface only when nothing real exists, and say so in ASSETS.md.

## Timed proof

For each measured device use the contiguous reference extraction procedure in [film fidelity](film-fidelity.md). In style/reel_marks.json record the exact time range in seconds for every device in the latest proof under style/pack/renders. For example:

```json
{"D01":{"start":0,"end":3.2},"D02":{"start":3.2,"end":4.5}}
```

A legacy number marks a center frame and yields only an approximate window. Replace it with actual boundaries for a new render. Include both sides of each transition and update intervals after edits. Run `python <skill_dir>/scripts/run.py check fidelity --dir JOB`. Review the paired sequences and comparison.json in review/fidelity. Fix missing content or movement in the builder. Keep the existing individual stills and two review rounds.

## Review

Watch at normal speed and inspect the paired sheets for every device. Compare the demo with the prior approved work too. Note the largest regression and fix its cause before the next render. Write style/COMPARE.md as follows, using actual IDs, observations and seconds from the proof. Each round covers all IDs exactly once. Keep the same line format for later rounds.

## Round 1
- grid: different - blank tiles hide the subject and the zoom starts too early

Replaced the tiles with original stills and delayed the camera push by six frames.

## Round 2
- grid: close | 4.23 | twelve distinct city shots with readable titles like the source | focus moves to row two over eight frames versus nine | one frame faster

Use match only when no material difference remains. Use close for a specific minor deviation. Missing subjects, static substitutes for motion, missing cues or wrong pacing are different and block delivery. Record them honestly, fix them and add another round. For match use none in the last field. Report residual differences to the user. The parser verifies structure and some observable defects. It cannot certify aesthetic similarity.
