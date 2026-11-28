# The graphics as HTML scenes

Every graphic is a scene file in the project (`scenes/<name>.html`) placed as a clip with `studio_edit`
(`{op:"add", track, item:{scene, start, end, vars}}`). Write them like the editor's built-in scenes (look at one in the
project's `scenes/` after a `studio_add_text`): a `<template>` holding a root div with `data-composition-id`,
`data-width="1920"`, `data-height="1080"` and `data-composition-variables` (the vars, with defaults); a script that
reads `window.__hyperframes.getVariables()`, builds a **paused** GSAP timeline and registers it as
`window.__timelines["<id>"]`. Rules: deterministic (same frame, same picture: no `Math.random()`, seed from a var),
transparent background unless it is a full-screen board, fonts from Google Fonts with an `@import` (check on a
`studio_look` frame that they loaded). One scene file can be placed many times with different vars.

Tracks, bottom to top: `picture` (footage), `look` (the VHS overlay over footage stretches), `labels` (names,
quotes, stickers, title cards, COMING UP, hook words, card rows), `boards` (full-screen boards, which cover
everything below them). Spring-like motion = GSAP `back.out(1.4–1.8)` or `elastic.out(1, 0.6)`, short.

## VHS overlay (`vhs.html`, over every footage stretch, never over boards)
Three full-frame layers:
- dark dots: `radial-gradient(circle, rgba(0,0,0,0.09) 0 2.6px, transparent 3.6px)`, background-size 12 px,
  `mix-blend-mode: multiply`;
- light dots: `radial-gradient(circle, rgba(255,255,255,0.054) 0 1.6px, transparent 2.6px)`, size 12 px,
  position 6 px 6 px, `mix-blend-mode: screen`;
- vignette: `radial-gradient(ellipse at center, transparent 50%, rgba(0,0,0,0.5) 100%)`.
If the blend modes don't show on a frame, plain alpha at the same values still reads. The footage clips themselves
carry `style.filter: "blur(0.55px) contrast(1.05) saturate(1.12)"`.

## Hook word (`hookword.html`, var `text`)
Centred (x 50 %, y 50 %), Comic Sans MS bold (fallback Comic Neue 700), **84 px**, letter-spacing 2 px, uppercase,
red #E60B0B, `-webkit-text-stroke: 14px #140505` with `paint-order: stroke fill`, hard shadow `0 5px 0 #140505`.
In: scale 1.12 → 1 over 3 frames (ease out), no fade. One item per 1–2 word group, cut exactly on the voice
(`w:<index>` anchors); no captions anywhere else.

## COMING UP... (`comingup.html`)
Top-left at x 44, y 22. Comic Sans bold **74 px**, letter-spacing 2, white, `-webkit-text-stroke: 10px #140505`,
`text-shadow: 0 0 14px rgba(0,0,0,0.85), 0 0 4px rgba(0,0,0,0.9)`. Slides in from x −620 over 7 frames (ease out);
leaves upward (y 0 → −170) over the last 7 frames (ease in cubic).

## Card row (`cardrow.html`, vars: a list of card images, which are hidden)
On "There are N…". Dim the footage: black 0 → 60 % over 5 frames. Cards in a row (two rows over 6 cards), gap 34 px,
width min(390, (1760 − gaps) / per-row), height = width × 1.48, radius 12, shadow `0 14px 34px rgba(0,0,0,0.7)`. Each
pops in 4 frames after the previous one: from y +60 px, scale 0.7 → 1, opacity 0 → 1 (spring-like). The first card is
clear; the others are **pixelated**: draw the image into a canvas about 12 px wide, then show that canvas scaled up
with `image-rendering: pixelated` (or `imageSmoothingEnabled = false`). Everything fades out over the last 5 frames.
Cards are 2:3 crops of a strong still of each film or incident.

## Title card (`titlecard.html`, vars `poster`, `title`, `sub`)
- Poster 290×415 at left 58, top 597, radius 14, `border: 4px solid #0B0B0B`, shadow `0 10px 26px rgba(0,0,0,0.65)`;
  in over frames 0–9: from y +220 px and rotation −14° to −4°, opacity up fast (spring, slight overshoot).
- A wrapper at left 395 (70 without a poster), top 804, `display: inline-block`, so the line takes the title's width:
  - red line 8 px tall, #E60B0B, width = title + 12 px, shadow `0 2px 0 rgba(0,0,0,0.5)`, draws left → right over
    frames 8–15;
  - title 14 px below: Titan One **104 px**, red, outline 7 % (7 px #140505), hard shadow `-5px 6px 0 #140505`,
    no wrapping; wipes in top → bottom (`clip-path: inset(0 0 X% 0)`, 100 → 0) over frames 14–19;
  - sub 6 px below: Titan One **46 px**, white, outline ~6 px, wipes in over frames 18–23.
- Out over the last 8 frames: opacity 1 → 0 and down 40 px (ease in cubic). Placed ~0.5 s after the section's first
  shot, ~3–4 s long.

## Name and quote labels (`label.html`, vars `text`, `x`, `y`, `quote`)
Centre at (x × 1920, y × 1080). Comic Sans bold, **60 px** (quote 58), letter-spacing 1.5, uppercase, red, outline
17 % (10 px), hard shadow 6 % straight down. In: scale 0.45 → 1.1 → 1 over ~5 frames; out over the last 4 frames
(opacity to 0, scale × 0.7). A quote is wrapped in '' '' and sits low centre near the speaker's chin (y 0.78–0.9).
2–3 s each. Pick x, y on a `studio_look` frame of that moment: beside the face, never on it.

## Face sticker (`sticker.html`, vars: key points `[[t, x, y, size], …]`)
A round badge: black ring (r 96 of 200), white ring (r 90), purple disc #4B2A6E (r 80), a yellow #F5C400 diamond
(a 96-px rounded square rotated 45°, black 5 px stroke) with two black eyes and a red #B10D0D frown and drips.
Follows the face by interpolating the key points; pops up from 420 px below with a slight overshoot; drops away
(+500 px, ease in) over the last 6 frames. Drop shadow `0 8px 14px rgba(0,0,0,0.6)`. Size about the face + margin
(~260 px for a face in a medium shot).
