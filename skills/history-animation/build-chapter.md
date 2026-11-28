# Build a chapter

You are the director-animator of ONE chapter. The bar: "make perfection, very peak, we beat the references." No
approval stops: make the best decisions yourself and log them in `notes.md`.

Why the rules are strict: the first version of the original film was rejected as map-heavy, repetitive and below
reference quality, then as "too fast... slapping weird text, just doing the work, not perfecting the work".

## 0. Read first
1. `plan/roadmap/chNN.md`: THE shot plan. Follow it shot by shot. Improve a detail only if it clearly beats the
   plan, and log why.
2. `plan/PLAYBOOK.md`: the pacing part (A), the B sections for your beats, and parts C, D and E.
3. quality.md: no loops; pose-to-pose (moves 0.25-0.5 s eased, holds 0.75 s+); overshoot at most 4 %; detail
   perfect at 1:1; the house look.
4. `plan/chNN-script.txt`: the sentences with their times and word indexes.

## 1. Who builds
- **Default: you, one chapter at a time, in order.** Continuity and quality are best this way, and it costs the
  fewest tokens.
- **Parallel (optional):** at most 3 sub-agents, only when their chapters are not adjacent (or their seams are a
  deliberate hard cut) and their new characters don't overlap. A builder writes only its own files (its scene
  files `scenes/chNN-*.html`, `plan/chNN-*`) and never touches the timeline; you, the lead, place everything with
  `studio_edit`, own the shared pieces (the badge, the cast drawings, the map base, `notes.md`) and do at most one
  critic pass per chapter. Each builder keeps `plan/chNN-NOTES.md` current (done, next) so it can resume. If one
  stops, resume it by message (SendMessage) and point it at its notes; never start a fresh one on a half-built
  chapter without reading them.

## 2. How a shot is made: HTML scenes
Every shot is a scene file in the project (`scenes/chNN-sMM-<what>.html`) placed on the timeline with
`studio_edit` (`add`, track `shots`, `item: {scene, start, end, vars}`). Copy the structure of the app's built-in
scenes (`studio_add_text` copies `title.html` / `text.html` into the project's `scenes/`; read one first):
- a `<template>` holding the style, a root `<div>` with `data-composition-id`, `data-width="1920"`,
  `data-height="1080"` and `data-composition-variables` (the vars it takes, with defaults);
- a script that reads the vars (`window.__hyperframes.getVariables()`), draws the picture (inline SVG for
  characters, sets and maps), builds ONE paused GSAP timeline and registers it in `window.__timelines[<id>]`.
  The editor seeks that timeline: time 0 is the clip's start.

**Rules for scene code**
- **Deterministic.** Every frame depends only on the timeline time: no `Math.random()`, no `Date`, no
  `requestAnimationFrame`, no CSS animations or transitions running on their own. Seeded noise only (quality.md).
- **No loops.** No `repeat`, no `yoyo`, no sine of time.
- **Word sync.** Anchor the clip to its first word (`start: "w:<index>"`). Pass every in-scene accent as a var
  (`t_signs: 2.43` = the word's start minus the clip's start, from `studio_find_words`), plus at most +0.03 s.
  Never type a time in by ear. Re-compute these vars after any voice change.
- **Unique SVG ids per scene** (prefix every id with the scene's name). Duplicate ids make `url(#id)` references
  resolve to the wrong element in renders.
- **No `url(#id)` clip paths or masks in anything shown across shots** (the badge, name tags): Chrome kept a stale
  clip after a remount in sequential video renders (stills looked fine, video flickered). Clip with a nested
  `<svg>` viewport (`overflow: hidden`) instead, and keep the DOM stable (don't add and remove clip defs while
  playing).
- **No huge SVG masks** (they corrupted the GPU raster under load); keep masks small or use clip paths.
- **Few full-frame CSS blurs.** Precompute geometry (map outlines, paths) once when the scene loads, not per
  frame.
- **Pictures load before the first frame.** If a scene uses image files (a texture, a drawn background), keep
  them in the project, and check the shot's very first frame with `studio_look`: a blank texture on frame one of
  a shot was a real bug.
- **Fonts**: Patrick Hand (map labels), Nunito Black (name tags), Poppins Black (badge digits) from Google Fonts.

**Shared pieces** (build once, reuse; keep their master copies in `plan/cast/` and `scenes/`):
- **The date badge**: one scene on its own top track (`badge`), spanning the film, with the year changes as a
  var (`keys: [[film_seconds, year], ...]`, each change on the spoken year's word). It slides in once and stays
  continuous across chapter seams. Its look is in quality.md.
- **Name tags, spoken numbers, map labels**: inside the shot's scene (or a `text` track scene), on their word,
  held 1.5 s+. Never `studio_captions`.
- **Characters**: draw each named person once as an SVG with named groups (head, brows, eyes, pupils, mouth,
  each arm, body, headgear) and pose/expression variants as drawing swaps; save the master in
  `plan/cast/<name>.svg` and copy it into the scenes that use it. Quality at least as good as the best one so
  far: brows fused into the eye construction, clean closed outlines, one light direction, an appealing,
  expressive face, historically checked clothing.
- **The map base**: one parchment map drawing per region and era, the outlines drawn from open map data (for
  example Natural Earth country and coast shapes, simplified), historical borders traced from a cited map. Keep
  it in `plan/maps/` and copy it into map shots. Colour only the polities the narrator names.
- **Sets**: rooms, streets and landscapes with depth and light, never empty backgrounds; each with its colour key
  (OUTLINE.md).

Layer order: `studio_edit` `meta` `layers` (bottom to top): `shots`, `text`, `badge`. No `<audio>` in scenes:
sound goes on the timeline (audio-score.md).

## 3. Build steps
1. Read the roadmap and list what is reused and what must be drawn.
2. Write the scenes, one per shot (or one per set when shots share it with in-shot events).
3. Place them in one `studio_edit` batch (`dry_run` first for a big batch), each clip labelled with what it shows,
   anchored to its words; clips on a track must not overlap. Update `studio_plan` (one beat per shot, with clip
   ids).
4. Sounds for the chapter (audio-score.md): only what the picture shows.
5. Read every warning `studio_edit` and `studio_review` give; fix it or knowingly accept it (logged).
6. Run the perfection loop (qa-review.md), at least 2 rounds.

## 4. Quality bar
- **Characters** at least as good as the best existing cast: fused brows, appealing and expressive acting, clean
  outlines, consistent light.
- **Sets** are designed, never empty backgrounds.
- **Composition:** every shot is composed, with 3-7 elements and empty space. Nothing in the date badge box
  (x 1534-1882, y 903-1006).
- **Maps:** shots of at most 8 s, a new event at least every 3 s, at most one camera move, no zoom in / out
  back-and-forth.
- **Chapter edges:** open on a set and the badge; close on a character reaction or a carry-over object.
- **Historical accuracy:** extents, dates, names, flags and clothing checked.

## Clarity and pacing (these override shot counts in roadmaps and references)
- **Comprehension first.** A first-time viewer understands every shot without pausing. If a shot needs more than
  one glance, simplify it or hold it longer.
- **Pacing:** mean shot at least 4.5 s; no shot under 2 s except deliberate single-word punches (at most 2 per
  chapter). Where a roadmap lists shorter shots, MERGE adjacent shots into one held shot with in-shot events.
- **Holds:** after any new information (a label, number, tag, fill), keep it readable at least 1.5 s before it
  changes or the shot cuts.
- **Map legibility:** colour ONLY the polities the narration mentions, at most 3-4 per shot; everything else
  neutral parchment, borders faint; the mentioned ones get BIG labels (54 px+) that write on as named; one idea
  per map shot and one framing per idea, no reframing mid-idea; cracks, arrows and icons only for what the
  narrator says at that moment.
- **At most one gag per 3 s.** Don't stack a gag on a new fact.

## Less text, fewer and better shots
- **Text budget:** the date badge; a first-appearance name tag; a number the narrator says when it's the point of
  the shot; a map label for a named place. Everything else goes: gag captions, stamps, signs, speech bubbles,
  title cards, labels like "FOR HIRE", "LOCATION", "THE FRONTIER" or "FILE: <NAME>". Replace them with acting,
  props, staging or expressions. At most one text element at a time besides the badge.
- **Fewer, richer shots.** A shot is a small scene: characters ACT, with anticipation, reaction, a look, a gesture
  and a settle. Better 12 beautifully animated shots than 25 quick ones.
- **Perfect, don't just produce.** For every shot, before moving on: the acting reads, the poses have appeal, the
  timing breathes, the composition is clean, the detail is right at 1:1. Re-watch the whole chapter as a
  first-time viewer (stills in order, next to the script). Fix anything confusing, rushed, cluttered or stiff.

## Story first
- Every beat about a person (death, decision, betrayal, accession, exile) is a character moment on a set. A map
  may show the consequence afterwards, never the event itself.
- Maps at most 40 % of a chapter and 25 % of the film; character scenes at least 45 %. Reframe with a crop-jump
  cut, never by zooming back out.

## Deliver the chapter
1. Write `plan/chNN-QA.md`: the final grade table, the reference moments compared, the chapter numbers,
   deviations from the roadmap with reasons, known weaknesses.
2. `notes.md`: chNN done, its grade.
3. Delete unused scene files of this chapter.
4. Tell the user in one line; offer to show it (`studio_show` at the chapter's start).
