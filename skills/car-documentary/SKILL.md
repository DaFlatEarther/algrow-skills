---
name: car-documentary
description: A house style for faceless automotive documentaries on YouTube (cars, trucks, carmakers, engines, EVs, the car industry), 16:9 long-form. Use to make, re-cut, fix or render a car documentary from a script or topic: real footage first, restrained photo, article and graph treatments, a designed 10-second hook, accent-yellow capitals, slow eased motion and cross-dissolves, with automotive picture rules that keep every shot on the exact car, part or company the narration names.
---

# Car Documentary

A house style for faceless automotive documentaries. The style is LOCKED; the content never is: every film
researches fresh. **Remember how to arrive at the best picture, not which clip answered which sentence last time.**

This is a STYLE profile on top of the universal skills. The method lives there; only what is true of this style
lives here:
- `video-production-engine`: the stages, the pre-render fix loop, P0–P3, the stop-when-stuck rule;
- `visual-editing`: meaning, context and timing of every picture;
- `visual-sourcing`: the requirement, the search ladder, rights;
- `visual-concept`: designed frames and motion;
- `script-writing`: the script, when the user gives a topic instead of a script;
- `render-review`: checking every shot before the render and the rendered file after.

Docs (read with studio_skill, doc): `style.md` (every measured number: pacing, transitions, motion, type, the
cards, graphs, sound, mix), `footage.md` (automotive picture rules and sources), `qa.md` (the checks, their pass
marks and the lessons from films that failed).

> "I want the system to be INTELLIGENT but the video to feel SIMPLE. Do not demonstrate intelligence by making
> more graphics. Demonstrate intelligence by selecting the RIGHT visual."

The viewer should think *"this is a well-edited documentary"*, not *"this is a motion-graphics demo"*.

## Talking to the user
- Plain, short, friendly; no tool names or jargon; the user's language.
- At most one question round at the start, only for what is missing: the script or topic, the voice (theirs or a
  generated one), their own footage or channels to draw from. Recommended option first. Everything else: the
  defaults here, said in one line.
- Say the total time up front and one line after each stage. Fix what breaks yourself.
- Ask before: spending credits (voice, generated pictures), swapping anything the user named, changing this style.
  The style changes only when the user explicitly asks to update it permanently.

## The flow
Make the project first: `studio_new`, landscape 16:9 (1920×1080, 30 fps), with this skill, and a clear name. One
project per film: research, plan and media belong to that film only.

### 1. Script and voice
- A topic: write the script with `script-writing` (facts with sources, no invented quotes). A script from the
  user: voiced word for word (fix only obvious typos, list them).
- Voice: `studio_voices`, a deep, resonant documentary narrator unless the user asks otherwise; `studio_voice`
  (ask before a long script). Their own recording: add it and `studio_transcribe_voice`.
- Check the transcript's proper nouns against the script (speech recognition mangles brand and model names);
  the plan uses the SCRIPT's spelling.

### 2. Understand the story
Read the whole script. Record in `studio_plan`: thesis and conclusion; sections (the script's own parts plus
turning points); entities by kind (person, company, product, technology, place, event) with full names ("the
Polestar 3", not "Polestar"); per beat its role (hook, setup, turn, evidence, comparison, process, support,
conclusion), entities, dates, places, quantities, whether it is a claim or a comparison. A sentence with no subject
inherits its section's main product. Use `studio_beats` for sentence-sized beats; cut on measured pauses in the
read, never on an estimated words-per-second rate.

### 3. Per beat: what should the viewer see?
Decide in a fixed order so two readers land on the same answer: ESTABLISH · IDENTIFY · SHOW_PERSON · SHOW_PRODUCT ·
SHOW_ACTION · SHOW_EVENT · SHOW_DETAIL · SHOW_LOCATION · DEMONSTRATE · PROVE · COMPARE · SHOW_CHANGE · SHOW_RESULT ·
PROVIDE_CONTEXT · EXPLAIN_PROCESS. Write the ideal picture in searchable words ("the robotaxi carrying passengers
on a public road in Austin, September 2026") and several honest approaches, most specific first. A number or hard
claim gets ONE short phrase of text, never a sentence. When the answer is weak, ask a better question, not a
template.

### 4. Find and check the pictures (`footage.md`)
Walk `visual-sourcing`'s ladder with the automotive rules. Check every candidate on real frames
(`studio_inspect_media`, several frames across the part you use; `studio_note_media`). A tag, a filename or a title
is a proposal; pixels decide.

### 5. Choose the medium, in this order (style.md has every number)
1. exact strong **footage** → use it;
2. exact strong **photograph** → full frame, restrained push;
3. the **article / source** itself is valuable → the evidence card;
4. a **photo card** helps a still that can't go full frame;
5. one short **text phrase** helps → text over the real picture;
6. the viewer truly needs a **trend or comparison** → one of the two approved graphs;
7. only now, a custom motion graphic.
It should usually resolve before step 7. Every non-footage shot carries its reason in the plan
(`NO_ACCURATE_VIDEO_FOUND`, `IMAGE_IS_PRIMARY_EVIDENCE`, `HISTORICAL_PHOTO_STRONGER`, `ARTICLE_REQUIRED_FOR_CLAIM`,
`DESIGNED_EXPLANATION_STRONGER`, `DESIGNED_HOOK`). A fallback walks DOWN this list, never sideways to a graphic
because nothing else was handy.

### 6. The structure
```
0:00 – ~0:10   DESIGNED MOTION HOOK   the deepest motion-design attention, built from THIS film's opening lines
~0:10 – end    DOCUMENTARY EDITING    footage, photos, evidence, restraint
```
Not frame-exact: 9–12 s is fine. It must not bleed through the first minute. The hook uses verified sources only
(a real article with the subject cut out, a subject stage, a logo cluster: style.md). After it, the rhythm:
```
footage → image → text over footage → footage → article → subject → footage → photo card → footage → graph → footage
```
never `animation → animation → animation`.

### 7. Assemble
`studio_edit`, one coherent section per batch, every clip pinned to its words (`w:<index>`), `dry_run` first for a
big batch. Build designed frames as HTML scenes to the specs in style.md (`visual-concept`, "Building it as a Video
Studio scene"). Music bed: `studio_music` (a dark investigative underscore the user has rights to; ducked well
under the voice). Sound effects only on events (style.md, "Sound").

### 8. Check, render, review (`qa.md`)
The pre-render checks in qa.md, then `render-review`: every shot reviewed before the render, every P0 and P1 fixed in
one batch, `studio_render`, the rendered file reviewed by a sub-agent, fix, render again. Delivery: tell the user it
is ready for their review, with what was verified. Keep `notes.md`: imperfections at the top, credits (footage and
stills with licence and author, music, fact sources), anything at risk of a copyright claim, every
`NO_ACCURATE_VIDEO_FOUND` beat and what was used instead.

## Hard rules (they outrank everything below them)
- Ask before swapping anything the user named. Measure references; never build from a prose description of a video.
- Relevance first, variety second; never a less accurate shot because it is different.
- When the sentence names an entity (car, model, generation, company, person, place), that entity is IN the picture.
  Generic stock is off the fallback ladder, not the bottom of it. The one exception, an entity with no picture of
  itself (a marketplace company), is written down, never assumed.
- Faceless: no presenter, host or avatar. People relevant to the story (an executive at the launch, an engineer, a
  reporter on the story) are documentary footage, not a face problem.
- No AI-generated picture presented as a real car, person, place or document.
- Fix the class, not the instance: one error found → sweep the whole timeline for the same pattern → fix all → note it.
- Status words, only these: VERIFIED (built, checks pass, rendered result looked at) · NOT VERIFIED (built and checked,
  render not yet looked at) · IN PROGRESS · NOT FIXED. Never "fixed" because something was changed.
- The rendered file is the only evidence: a still or a draft frame has passed while the render was broken.

## Not in the app yet
- A scene index across the user's whole channel library (search every video's shots by meaning): find moments
  through transcripts (`get_video_transcript`), `get_video_frames` and the user's own folders instead.
- Stock-footage search (Pixabay, Pexels): search their sites on the web; contextual beats only (never a named
  product, person or event), and inspect every download like any other clip.
- Background removal for subject cut-outs: use a transparent PNG the user or an official press kit provides, or a
  subject stage with the full photograph.
- A register of footage used in earlier films (the 3-video cooldown in footage.md): list each film's sources in
  `notes.md` and check the last two films' notes before reusing a segment.
- The automatic pre-render gates (style bands, framing, monotony, timing, micro-cuts): qa.md lists them as checks you
  run by reading the timeline and looking at frames.
