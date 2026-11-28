---
name: history-animation
description: Make an OverSimplified-style 2D animated history video from a voice-over (or a script we voice), using a few reference videos for the style. The agent studies the references, plans every chapter shot by shot, animates each chapter as HTML/SVG scenes on the timeline, scores the sound, grades every shot against the references until it scores 8/10 or better, and renders the film. Use it for "make an animated history video", "OverSimplified style", "explain this war/empire as a cartoon".
---

# History Animation (OverSimplified style)

A voice-over plus a few reference videos in; a finished 2D animated history film out: characters acting on sets,
parchment maps that colour only what the narrator names, a date badge, name tags, one coherent score. The bar is
to BEAT the references, every shot perfected, not merely produced.

This is long work. About 1 minute of film is one chapter, and one chapter is 1-3 hours of agent work (planned,
built, checked against the references, fixed until it grades 8/10 on every axis). Setup and study take 1-2 hours.
A 20-minute film is a multi-day job: say so up front and offer a shorter film or a single chapter first.

Docs (read with studio_skill, doc), one per stage, in order:
`kickoff.md` (inputs, the voice-over, chapters, the project's working files), `reference-study.md` (study the
references, write the topic playbook), `playbook.md` (the template and rulebook for that study: measured numbers,
beat-to-staging patterns, recurring devices, smoothness, top rules), `roadmap.md` (the video outline and the
shot-by-shot plan per chapter, with a worked example), `build-chapter.md` (animate one chapter as scenes),
`quality.md` (motion, timing, detail and house look rules), `qa-review.md` (the perfection loop and grade table),
`audio-score.md` (music, sound effects, levels), `final-render.md` (the full render, checks, optional proof pack).

## Talking to the user
- Plain, short, friendly. No tool names, file paths or jargon. Same language the user writes in.
- **At most one question round, at the start**, only for what is missing: the voice-over or script (or a topic,
  if we write it), and the references (default: OverSimplified-style long videos, see kickoff.md). Multiple
  choice, recommended option first. Everything else: decide, log the decision in the project's `notes.md`, say it
  in one line, carry on. No approval stops between stages.
- Ask only before spending credits (a generated voice for a long script, generated pictures) or when you need
  something only the user can give (their voice-over file, a music or sound-effect file).
- Say the total time up front, then one line per stage or chapter ("Chapter 3 done, it grades 8+ everywhere.
  Next: chapter 4, about 2 hours.").
- Fix what breaks yourself. Don't report errors the user can't act on.

## What the user's message means
| They write | It means |
|---|---|
| an audio or video file of narration | **their voice-over**: used as is, never re-voiced |
| ~80+ words, or a text file | **their script**: voiced word for word with `studio_voice` (ask first: credits) |
| a short phrase, "the history of X" | **a topic**: research and write the script (every date, name and number from a solid source), then voice it |
| YouTube links | the references (2-5). A channel link: pick its long history videos |
| "chapters: ..." or a list of titles | the chapter breaks (otherwise we pick them at topic turns) |
| "proof of how it was made" | the optional proof pack (final-render.md) |
| "change X" on a finished film | change it in the same project, re-check that chapter, render again (keep the old render) |

## The flow
Make the project first: `studio_new` with `skill: "algrow:history-animation"`, landscape 16:9 (1920x1080), a clear
name, and the voice-over if there is one.

1. **Kickoff** (kickoff.md): read the inputs, get the voice-over and its word timings, set the chapters, glance at
   the references, write `plan/PLAN.md` and `notes.md`, state the plan in 5-8 lines, go on without waiting.
2. **Reference study** (reference-study.md): write `plan/PLAYBOOK.md` for THIS topic from the references, using
   playbook.md as the template.
3. **Outline + roadmaps** (roadmap.md): the video outline (`plan/OUTLINE.md`: cast, sets, running devices,
   colours, music plan) once, then `plan/roadmap/chNN.md` per chapter, BEFORE animating that chapter.
4. **Build chapters** (build-chapter.md, then qa-review.md): per chapter: roadmap, build, look, compare with the
   references, grade, fix, repeated until every shot scores 8 or more on every axis. One chapter at a time, in
   order.
5. **Audio score** (audio-score.md): plan it after the study; finalise it after all chapters pass.
6. **Final render** (final-render.md): render, verify, deliver.
7. **Proof pack** (final-render.md, optional, only when asked): an honest authorship pack.

Keep state in files so any session can resume: `notes.md` is the ledger (current stage, per-chapter status:
roadmap / built / grade / passed, decisions, open issues). Update it after every step. On a new session read it
and continue where it stops; never redo finished work. Also keep `studio_plan` current (the brief and one beat
per shot with its clip ids), so the editor shows the plan.

## Hard rules (details in playbook.md and quality.md)
**Story**
- Story first. A beat about a person (a death, a decision, a betrayal) is a CHARACTER MOMENT on a set, never a map.
- Maps are one tool among many: at most 25 % of the film (40 % in any chapter), character scenes at least 45 %.
  No "map zoom in / zoom out" filler.

**Pacing**
- Mean shot length at least 4.5 s per chapter (sombre stretches 6-12 s).
- No shot under 2 s, except at most 2 single-word punches per chapter.
- New information is held readable at least 1.5 s.
- At most one gag per 3 s. A first-time viewer must understand every shot in one viewing.

**Text budget.** On-screen text is allowed ONLY for: the date badge; a name tag on a major person's first
appearance; a number the narrator says; map labels for places the narrator names. Nothing else: no captions
(never `studio_captions`), gag captions, stamps, signs, speech bubbles or title cards. At most one text element
besides the badge at a time (one map's labels count as one).

**Maps.** Colour ONLY the polities the narration names (at most 3-4); everything else stays neutral parchment.
Labels at least 54 px, written on as they are named. One idea per map shot, one framing, at most one camera move,
at most 8 s, a new event at least every 3 s.

**Motion**
- No repeating or looping animation, ever (no sine of time, no `repeat: -1` / `yoyo` tweens, no idle bobs).
- Pose-to-pose: eased moves of 0.25-0.5 s, holds of at least 0.75 s. Overshoot at most 4 %, one overshoot only.
- Nothing starts or stops dead.

**Detail.** Perfect at 1:1: brows, closed outlines, positions; nothing collides with the date badge box
(x 1534-1882, y 903-1006 in a 1920x1080 frame).

**Sync.** Every visual accent and sound effect lands 0 to +33 ms after its word starts (0 to +1 frame at the
app's 30 fps). Use word times (`studio_find_words`, `w:<index>` anchors), never typed-in times.

**Audio**
- One coherent score, never a jarring comedy track; choose the OPENING cue on purpose.
- Sound effects only for what the picture shows: real recordings, peaks -20 to -25 dB, 5 dB lower while the
  narrator speaks.
- Final loudness -14 LUFS, true peak at most -1.5 dBTP.

**Perfect, don't produce.** Every chapter goes through the perfection loop (qa-review.md): side by side with
reference frames, a 1-10 grade on clarity, acting, composition, detail and pacing, fixes until all are 8+.

**Honesty.** Never fabricate proof of how the video was made. AI assistance is always disclosed.

## Definition of done
- [ ] Every chapter built, with a final grade table (all axes 8+) in `plan/chNN-QA.md`.
- [ ] Per chapter: mean shot 4.5 s+, at most 2 shots under 2 s, text budget kept, map share at most 40 % (25 %
      for the film).
- [ ] No loops, no dead starts or stops, no one-frame pops except intended cuts or impacts (qa-review.md).
- [ ] Every chapter seam checked (last frame vs the next first frame); the date badge continuous.
- [ ] Music covers the first to the last frame; the opening cue chosen on purpose and the reason logged.
- [ ] `studio_render` passes; loudness about -14 LUFS; the length is the voice-over plus its tail.
- [ ] `notes.md` has a final summary: what was made, its length, known weaknesses, credits (music, sounds,
      fact sources).

## Traps (lessons from a finished 22.5-minute, 20-chapter film)
- The first version was rejected as map-heavy, repetitive and below reference quality: mostly map zooms with faces
  on territories ("the sultan dies" was a map with a dozing face). Cause: many parallel builders from a quick
  storyboard. Fix: study the references first, a roadmap per chapter, story-first staging, maps at most 25 %, one
  chapter at a time.
- The second version was "too fast, I don't understand what's going on... slapping weird text, just doing the work,
  not perfecting the work". Fix: the 4.5 s mean, the 2 s floor, 1.5 s holds, one gag per 3 s, the text budget,
  merging short shots into held shots with events inside them, the graded side-by-sides.
- Maps were unreadable with too many polities coloured, small labels, several ideas and reframes per shot.
- Repeating animations annoyed viewers (weapon swings every 0.2 s, breathing sines, bobbing soldiers).
- "Make the motions smoother and the bounce subtler": overshoot 4 % max, one overshoot, moves 1.3-1.5x longer.
- The roadmaps themselves broke later rules (gag signs, stamps, 3.3 s mean shots). The rules beat the roadmap:
  check every roadmap against them before building.
- "The starting music was bad", and comedy beds were jarring. One score, the opening cue chosen on purpose.
- Sound effects were too loud under the narration: peaks -20 to -25 dB and 5 dB lower under speech.
- Word times from plain transcription run 0.1-0.2 s early: check them against the waveform (kickoff.md) and
  re-check every accent after any voice change (words moved 0.08-0.25 s).
- The music ran out before the end of the film: the last cue must cover the tail.
- Chapter boundaries landed mid-sentence after the voice changed: cut at pause midpoints, re-cut after any change.
- Historical extents were wrong in places (a neighbour's extent before a war): check every map extent, date,
  flag and costume; note the sources.
- Builders edited each other's files and redundant QA loops wasted tokens: one builder per chapter, QA once per
  iteration, at most one independent critic pass per chapter.
- A tool that seems broken (a scene drawn at the wrong size, a render that fails twice): try once to rule out
  your own mistake, then tell the user it's an app problem and carry on with what works.

## Not in the app yet
- 60 fps output: the app renders at 30 fps; all timings in these docs are in seconds (frame counts from the
  original 60 fps production are converted).
- A ready-made cast of characters, props, era map data (states by year) and a painterly brush/texture kit: the
  agent draws characters, sets and maps itself as SVG inside HTML scenes (build-chapter.md says how). Map
  outlines come from open map data the agent draws from (for example Natural Earth), never a map-service
  screenshot.
- Tightening long pauses inside a supplied voice-over: measure them (kickoff.md) and ask the user to trim them in
  their audio editor, or accept them.
- Frame-exact forced alignment of words to the voice (the app's transcription is used and spot-checked).
- Machine motion checks (loop detection by autocorrelation, abrupt starts/stops, hold jitter, one-frame jumps,
  per-frame difference strings): done by eye on dense stills instead (qa-review.md).
- A music and sound-effect library: the user supplies the files (audio-score.md lists a free licensed palette
  that worked).
- An audio master to a chosen loudness and true peak: check what `studio_render` measures.
- Rendering one chapter on its own: render the whole timeline and inspect that chapter's range.
