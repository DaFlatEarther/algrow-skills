---
name: visual-concept
description: Works out the CONCEPT of a designed or animated shot before anything is built: competing ideas, the assets it needs, the frozen-frame test, then the motion, all in the active channel's style. Use whenever a beat is answered by an original graphic, a motion graphic, an evidence card, a data visual or an animation instead of found footage, on any channel or topic.
---

# Visual Concept: what the designed frame IS, before it moves

Universal. No subject, no channel look and no component names live here. The active channel profile
(`studio_channel` rules, or a style skill such as `channel-style` or `car-documentary`) supplies type, colour,
motion language and the approved reference; this skill decides what the frame must communicate and whether it
earns motion at all. `video-production-engine` calls it at the design stage, after `visual-sourcing` has shown
that no found picture answers the beat better.

## 0. Conceptual B-roll is a design decision too
When `visual-editing` rules a sentence CONCEPTUAL rather than literal (money, scale, risk, time, congestion,
consequence), the brainstorm below applies to the B-ROLL choice as much as to a designed frame. "$25 billion"
answered with a stock businessman typing is a cliché that says nothing. Name the idea's job before choosing the
shot.

## 1. Don't build first
A designed shot exists because footage, stills and evidence can't carry the sentence: never because a noun, a
number, an organisation or a person appeared. Check the sourcing ladder was really walked, then brainstorm.

**For any important scene, write 3–5 competing concepts** and judge them on: how clearly they communicate ·
relevance to the story · visual hierarchy · composition · fit with the channel's style · whether the assets
exist · whether motion is justified · how it joins what comes before and after.

Choose the strongest and write in the plan (`studio_plan`) why it beat the others. One idea is not a choice.

Prefer the lowest level of motion that communicates the idea:
```
0 REALITY                   footage or a photograph, plainly
1 DOCUMENTARY ENHANCEMENT   crop, slow push, highlight, a caption, a simple logo or line of text
2 SUBJECT PRESENTATION      one isolated subject on a stage, a smooth entrance, simple labels
3 EXPLANATORY GRAPHIC       chart, timeline, map, comparison, process
4 COMPLEX SEQUENCE          a multi-stage explanation, only when the narration truly needs it
```
Level 3 is not an upgrade on level 1; it is a different job. Weak reasons to go up a level: there is a person,
a company, a date, a number, or an asset happens to exist.

## 2. Plan the assets before searching for them
Specify what the concept needs, then find it, not the other way round: subject · pose · orientation · crop ·
perspective · empty space · foreground or background role · resolution · whether it can be cut out · lighting ·
its role in the composition.

Never accept a picture that fights the layout because it showed up first. It costs more than the search that
would have replaced it. A cut-out subject needs clean edges: reject jagged masks, halos, tiny or heavily
compressed subjects, and AI recreations presented as real evidence. Record each cut-out as DECORATIVE or
EVIDENCE-BEARING; an evidence-bearing one keeps its source and licence in `notes.md`.

## 3. The frozen-frame test
Before any motion, hold the composition still and read it: hierarchy · spacing · scale · balance · cropping ·
contrast · where the subject sits · where the text sits · empty space · how much information.

In the app: write the scene, place it, then `studio_look` (with `graphics: true` where the project needs it) at
the moment the scene has SETTLED. Read it cold for 1–2 seconds: if you have to reverse-engineer it, it has
failed, however accurate it is. If the settled frame can't be described in one clear sentence, the composition
is weak. **Fix the composition; motion never rescues a bad layout.**

One primary focal point at a time: never big text + big image + big chart + labels + footage all competing. The
channel's accent colour marks ONE thing (a phrase, a number, an object, a point on a line); don't make
everything the accent.

## 4. Motion engineering
Only then design the movement:
```
ENTRY → SETTLE → DEVELOPMENT → REVEAL → HOLD → EXIT → TRANSITION
```
Every phase carries information: what the viewer understands at settle, what changes in development, what the
reveal delivers, how long the hold gives them to read it, and what the exit hands to the next shot. **Movement for
its own sake is not quality.** If nothing changes in meaning across the shot, it is a still, and it should be one.

Timing rules that came from real failures:
- **Reading time is not speaking time.** A graphic that inherits the length of the sentence it sits on is often
  too short: a chart that needed ~6.5 s got 3.2 s; a two-date timeline that needed ~3.6 s got 1.3 s. Estimate
  what the viewer must read (orient, then each element, then compare, then hold). If the beat can't afford it,
  let the graphic span the next beat too or use a simpler treatment. **Never shorten the hold to make it fit.**
- The conclusion is the reason the graphic exists: its exit doesn't start until it has been held. The audience
  includes older viewers.
- Each element has a lifecycle (enter, active, hold, exit). The next picture doesn't start while the previous one
  still competes.
- Hand off on a shared anchor (the same subject, the same position, a matched scale), never graphic → unrelated
  clip → graphic.
- Evidence used AS evidence stays recognisable: a photograph blurred behind type is texture, not proof.
- Don't stack designed frames: after the opening, never more than 2 in a row; the edit breathes between REALITY
  and EXPLANATION. (An opening whose first 30 s were 89% graphics read as a slideshow, not a documentary.)
- Charts: real data only, never invented in-between points to make it look richer; if the data is thin, use a
  simpler truthful treatment.

### Building it as a Video Studio scene
A designed frame is an HTML scene file in the project (`scenes/<name>.html`) placed as a clip with `studio_edit`.
Write it like the built-in scenes (`title.html`, `card.html`): a `<template>` with the root sized to the frame,
`data-composition-variables` for the text, colours and timings, values read from
`window.__hyperframes.getVariables()`, and every movement on a paused GSAP timeline registered in
`window.__timelines` so the editor can seek any frame (no free-running animation, no timers). Size and place
everything as shares of the frame so it re-flows to vertical. Take fonts, colours, easing and sizes from the
channel's rules; don't invent a new look. Write the brief before the code:
narration phrase · what it must communicate · the viewer's takeaway · primary subject · secondary subject ·
information order · why motion beats footage here · entry, settle, development, hold · exit target · transition.

## 5. The channel's style is the authority
Every designed frame is checked against the channel's approved style before it is accepted. No second visual
identity mid-film, and no permanent change to the approved style without the user's explicit OK. The film should
feel like **one editor, one project, one visual system.**

## 6. Checking it (PASS D in the engine)
Concept quality · relevance to the narration · asset choice · composition · hierarchy · type · motion · timing ·
transitions · consistency with the channel. Check the settled frame and the exit on the RENDERED file
(`studio_review` lists graphic entrances, settled frames and exits): a draft frame can pass while the export is
broken.

**Weak animation is re-engineered, not accepted because it renders.** A designed shot that survives only because
it compiled is a defect with a clean build log. The test: **if I remove this animation, is the story harder to
understand?** If not, it probably shouldn't exist.
