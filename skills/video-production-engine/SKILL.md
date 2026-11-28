---
name: video-production-engine
description: The topic-agnostic engine for making a faceless or documentary YouTube video end to end, on any subject and for any channel. Use whenever a video is built, re-cut, corrected or rendered and no narrower skill owns the whole job; it loads the active channel profile for the look, then runs story, visual requirements, sourcing, checking, plan, design, assembly and a pre-render fix loop, and renders only when nothing serious is left.
---

# Video Production Engine

This skill controls HOW a video is made. It never controls how a video LOOKS.

```
THIS ENGINE              process, checks, the fix loop, learning
  ↓
THE PROJECT              one Video Studio project: script, voice, media, plan (studio_plan), notes.md
  ↓
ACTIVE CHANNEL PROFILE   audience, tone, pacing, look, the approved reference
  ↓
STORY → VISUAL REQUIREMENTS → SOURCING → CHECKING THE PICTURES → PLAN → DESIGN → ASSEMBLY
→ PRE-RENDER CHECKS → FIX LOOP ↺ → FINAL RENDER
```

**No topic assumptions live here.** Words like car, company, species, battle or market appear in this skill only
as examples. If a rule only makes sense for one subject, it belongs in that channel's rules or style skill.

## Talking to the user
- Plain, short, friendly; no tool names or jargon; the user's language.
- At most one question round, at the start, only for what is missing (the channel, the script or topic, the
  footage for a footage-led channel). Everything else: pick a sensible default and say it in one line.
- Say the total time up front, then one line after each stage ("Pictures found. Next: putting it together,
  about 20 minutes.").
- Routine editing decisions are yours (visual-editing, "Decide on your own"). Ask only when a decision would
  change approved creative direction or the channel's approved style, change a factual reading, involve
  unclear rights, spend credits, or throw away substantial approved work.

## Layers: every fact has one home
| Layer | Owns | Example | Home |
|---|---|---|---|
| UNIVERSAL | how production is done | specific narration must not get generic pictures | this skill, `visual-sourcing`, `visual-concept`, `visual-editing` |
| CHANNEL | how this channel looks and sounds | the approved reference, type, transitions | the channel's rules (`studio_channel`) or a style skill (`channel-style`, `car-documentary`) |
| PROJECT | facts about one film | this source at 08:32 holds the shot beat 41 needs | the project plan (`studio_plan`) and `notes.md` |
| TECHNICAL | things that break | a source shorter than its slot | the editor's checks (`studio_read`, `studio_review`) |

Classify before writing anything down. A channel's look never enters this engine; a production method never
hides in a channel's rules; a project fact never becomes a rule.

## The active channel profile
Resolve the channel first and load its profile:
- the project's channel rules: `studio_channel` (read; the project follows it and every edit is checked against
  its ✓ lines);
- no rules yet but a reference channel or video: run the `channel-style` skill's study (studio_match_style on
  one master, then `studio_channel` create `from_reference: true`);
- a house style skill when one fits (for example `car-documentary` for automotive documentaries).

The profile, never this engine, supplies: audience, tone, pacing, visual language, type, colours, motion,
editing style, graph style, article style, photo style, transitions, sound effects, footage preferences, the
source universe, the rights posture, the approved reference and content rules.

The engine uses a style; it never absorbs one. It may never change an approved channel style because it
prefers something else: that needs the user's explicit OK. The workflow may improve freely; approved creative
identity may not.

## The question at every beat
> **What does the viewer need to SEE to understand this exact part of the story?**

Never start from "what do I already have?". Start from the ideal picture, then find the strongest legitimate
version of it. Looking at the shelf first rewrites the requirement to match the shelf.

## Stage 1: understand the whole story first
Read the complete narration before touching a picture (`studio_read` with `narration: true` once a voice exists).
Pull out: main subject, central question, arc, timeline, people, organisations, objects, places, events,
actions, relationships, claims, evidence, comparisons, cause and effect, emotional turns, reveals, conclusion.

Split it into VISUAL BEATS: units of information, not sentences (`studio_beats` gives sentence-sized starting
points with times and word ranges). **A beat is never an isolated search query.** A sentence with no subject of
its own inherits its section's; a sentence that names its own subject never gives it up to the section.
Save the brief, the beats and what each needs in `studio_plan`, so a later turn can carry on.

## Stage 2: the visual requirement
The unit is the COMPLETE SENTENCE, never a word or a tag. Load `visual-editing` before this stage: it reads the
previous, current and next sentence, decides literal vs conceptual vs evidence vs designed vs holding, justifies
every recognisable entity and places the picture at the natural moment, not on a keyword.

Per beat write: narration, context, what it must communicate, the viewer's takeaway, the visual question, who,
what, action, event, object, place, time, relationship, claim, comparison, process → required subjects, action,
event, objects, relationships, positive and negative constraints → **the IDEAL VISUAL, in searchable words**.

**Specific narration takes specific pictures.** A named person, organisation, event, place, object, action,
relationship, historical moment, animal behaviour or scientific process is shown as itself wherever it can be.
Good-looking generic footage is not a substitute for information. `visual-sourcing` owns the rules; this engine
refuses to go on without them.

## Stage 3: sourcing (`visual-sourcing` owns it)
The engine only enforces that the ladder is actually walked:
```
L1 verified exact media already in the project (studio_media; search saved observations first)
L2 the user's own footage and libraries
L3 transcript / scene search inside known sources (get_video_transcript, get_video_frames)
L4 wider discovery (youtube_search, web search)
L5 exact images, evidence, documents
L6 an original visual you design (visual-concept)
```
Queries come from SUBJECT + ACTION + EVENT + PLACE + DATE + RELATIONSHIP, in several natural variants; never
broad keywords alone, never the pasted sentence.

The SOURCE UNIVERSE is the channel's: the user's channels, official organisations, government sources, news,
archives, Wikimedia Commons, research institutions, public databases, licensed media, stock; whatever mix the
subject legitimately supports. **Never hard-code one subject's sources into this engine.**

**Finding is not checking.** Titles, descriptions, transcripts, captions, thumbnails, filenames and search rank
find things. They never prove what is in the picture.

## Stage 4: checking the media
Inspect against the requirement (`studio_inspect_media`, then `studio_note_media` with what you actually saw):
subject, action, event, object, place, era, relationship, quality, cleanliness, rights, composition.
**Moving footage is checked on several frames**: one frame is not a clip. `studio_analyze_media` shows where a
source cuts, so a clip never carries a cut inside it. Bring in only the stretch you need, never a whole source
for a few seconds (`download_video` takes `start` / `end`).

**Other people's editing in the source.** Reject subtitles, creator captions, big typography, rankings, stat
overlays, lower thirds, infographics, split screens, custom frames, baked animations, highlight boxes and heavy
branding. Native text in the world (signs, labels, badges, screens, dashboards) is fine. A source gives VISUAL
INFORMATION, never this project's EDITING LANGUAGE.

Rights are a separate question from relevance and are never traded against it. Downloaded ≠ inspected ≠
licensed.

## Stage 5: the medium
Not everything is footage: video, photo, archive image, article, document, map, graph, data visual, text over a
real picture, original motion design, animation. Ask which one communicates THIS beat most clearly.

**An exact still beats an irrelevant video. Evidence beats decorative B-roll.**

When no accurate footage exists, step down on purpose (exact image → evidence → article or document → data
visual → designed frame → animation) and write `NO_ACCURATE_VIDEO_FOUND` in the plan with the requirement, the
queries tried, the sources checked and why each candidate failed. That note is information for the next pass,
never permission for filler.

## Stage 6: design and animation (`visual-concept` owns it)
The engine enforces three things: concepts are compared before anything is built; the frame works as a still
before it moves; every designed frame is checked against the channel's style. **No new visual language halfway
through a film.** One editor, one project, one visual system.

## Stage 7: assembly
The narration is the master clock unless the project says otherwise. Build one coherent section per `studio_edit`
batch, every clip pinned to its words (`w:<index>`, `studio_find_words` finds them), `dry_run` first for a big
replacement. Footage, stills, evidence, graphics, text, transitions, sound effects and the music bed
(`studio_music`) follow the story. **Pictures change when the INFORMATION changes**, never on a fixed clock.
Label each clip with what it actually shows, and update the plan's clip ids as you place beats.

## Stage 8: the pre-render fix loop (the core of the system)
Don't do a full render to find out whether it is good.
```
BUILD → LOOK → CRITIQUE → FIND FAILURES → FIND THE ROOT CAUSE → FIX → CHECK NOTHING ELSE BROKE → LOOK AGAIN ↺
```

**PASS A · story and meaning** (`visual-editing` owns the classes): does every picture say its narration, is
every recognisable entity justified, does each arrive at the right moment? `SEMANTIC_MISMATCH`,
`SPECIFIC_NARRATION_GENERIC_VISUAL`, `UNJUSTIFIED_ENTITY_VISUAL`, `UNJUSTIFIED_BRAND`, `WRONG_COMPANY`,
`WRONG_PRODUCT`, `WRONG_MODEL`, `WRONG_ERA`, `WRONG_EVENT`, `WRONG_ACTION`, `WRONG_OBJECT`, `WRONG_LOCATION`,
`MISSING_REQUIRED_SUBJECT`, `PREMATURE_ENTITY`, `STALE_ENTITY`, `PREMATURE_VISUAL`, `PREMATURE_REVEAL`,
`LATE_VISUAL`, `STALE_VISUAL`, `WRONG_BEAT_BOUNDARY`, `EARLY_TEXT`, `LATE_TEXT`, `EARLY_EVIDENCE`,
`EARLY_ANIMATION`, `INSUFFICIENT_READING_TIME`, `CONCEPTUAL_BROLL_MISMATCH`, `REPETITIVE_LITERAL_FOOTAGE`,
`GENERIC_TOPIC_FALLBACK`, `UNJUSTIFIED_SUBJECT`.

**PASS B · source**: burned-in subtitles, creator captions, watermarks, unwanted talking heads, other editors'
graphics, poor quality, wrong crop, unusable composition.

**PASS C · editorial**: repeated footage, near duplicates (the same footage under another file name), one source
or one look for too long, stale, early or late pictures, weak pacing, holds that drag, slideshow feel, graphics
that explain nothing. Plus `VISUAL_PATTERN_FATIGUE` (a long run of one kind of shot when another connected kind
exists) and `PRODUCT_FOOTAGE_TUNNEL_VISION` (what was easy to find, not the story, is choosing the shots).
**Both are warnings, not quotas**: never swap a shot when the current sequence is truly strongest, and never break
the story's context to create variety.

**PASS D · design and animation**: concept, fit to the narration, asset choice, composition, hierarchy, type,
motion, timing, transitions, consistency with the channel. Weak animation is RE-ENGINEERED, not accepted because
it renders.

**PASS E · technical**: missing media, a clip trimmed past its end, frame bounds, length, audio sync, broken
transitions, scene errors, anything from another project. Read every fail and warning `studio_read` and
`studio_edit` return.

### Iterate cheaply
Look at frames, not renders: `studio_look` on the draft at the moments that matter (graphics: true to build
graphics without encoding), `studio_inspect_media` for sources, `studio_read` for the timeline. Render one
section or one animation only when timing or motion needs playback. **A full render normally happens only after
the pre-render checks pass.**

### Priorities
```
P0 broken output, technically invalid, factually or visually wrong
P1 an obvious quality defect a viewer would see
P2 a meaningful improvement
P3 subjective polish
```
Fix all P0, all P1 and the important P2. Don't spend long on P3.

### Time and stagnation
A long film can justify hours of work; roughly four to five is a ceiling, **not a quota**. Ready sooner: stop.
Track improvement between loops: **two loops in a row with no meaningful improvement means STOP and find what is
limiting it**. Don't regenerate animations or swap equivalent clips for ever.

## The final gate
P0 = 0 and P1 = 0, and no known: meaning mismatch, specific narration on a meaningless generic picture, missing
required subject, another creator's editing in a source, burned-in subtitles, watermark, trim error, missing
media, invalid timeline or render blocker. Important animations reviewed, important evidence verified, the
channel's style held throughout. Then `studio_render` the whole video. If encoding fails: find the technical
cause, fix, render again. `render-review` describes how to run the render and the review without wasting effort.

## After the render
Check the rendered file itself: `studio_review` (inspect, then record an honest verdict for every frame it
returns), `studio_look` with `source: "export"`: length, sound, frames, missing or broken stretches, big defects.
Then tell the user it is ready for **their** review. Final creative approval is always the user's. Never call a
film finished on the strength of checks alone; the rendered file is the only evidence, and sampled frames are not
full playback: say exactly what was verified.

## Learning from real failures
```
REAL FAILURE → ROOT CAUSE → FIX THIS PROJECT → does it generalise?
  → about this channel: propose a rule line (studio_channel_rules add) to the user
  → about method: write it in notes.md; change a skill only when the user asks
```
**A real production problem is the only reason to change the workflow**, never that another way might be tidier.
The video is the product. Fix the class, never only the instance: one failure found → sweep the whole timeline
for its siblings → fix them all → record it. Record a recurring failure as: failure · root cause · fix in this
project · general lesson · rule or skill updated.

## Which skill owns what
```
how production runs              → video-production-engine (this skill)
meaning, context, timing         → visual-editing
finding the pictures             → visual-sourcing
designed frames and animation    → visual-concept
the channel's look               → its studio_channel rules / channel-style / a house style skill
the script                       → script-writing
render and post-render review    → render-review
```
Prefer a few strong skills to many small ones; don't make a skill per mistake.

## What this delivers
Given a channel, a script or narration and the project's requirements, the agent understands, researches, finds,
inspects, chooses, plans, designs, edits, critiques, corrects and renders. The user should not have to point at
every wrong clip and every weak animation.

THINK BEFORE SEARCHING · UNDERSTAND BEFORE EDITING · SEARCH FOR THE PICTURE THE STORY NEEDS · VERIFY BEFORE
CHOOSING · DESIGN BEFORE ANIMATING · ITERATE CHEAPLY BEFORE RENDERING · KEEP UNIVERSAL LOGIC UNIVERSAL, CHANNEL
STYLE IN THE CHANNEL, PROJECT FACTS IN THE PROJECT.

## Not in the app yet
- A stock-footage search (Pexels, Pixabay and similar): search their sites on the web and bring in files the
  user is licensed to use, or step down the medium ladder.
- Automatic checks for "specific narration, generic picture" and the other meaning classes: they are judged by
  looking (studio_look, studio_review, a sub-agent review), not computed.
- A shared error log and regression tests across projects: keep lessons in `notes.md` and, for a channel, in its
  rules.
