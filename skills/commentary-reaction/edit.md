# Building the edit

All numbers are at 1920×1080, 30 fps. Times in the editor are seconds; one frame is 0.033 s.

## Tracks (bottom to top)
`backdrop` (blurred copies of clips) · `picture` (framed clips and full-screen B-roll, one track so nothing overlaps)
· `fx` (film burns, fades) · `captions` · audio: `narration` (voice blocks), `music` (only when a bed is asked for).
Set the order once with `{op:"meta", set:{layers:["backdrop","picture","fx","captions"]}}`.

## Timeline maths
Segments sit back to back. A clip lasts `end − start` of its source range. A narration block lasts its voice
(first word to last word) plus a **0.35 s tail**. Keep a table in the plan: segment, kind, timeline start, timeline
end, and for narration the offset Δ = timeline start − the block's start inside the voice file. Any voice time t in
that block lands on the timeline at t + Δ.

## Voice
1. Join the spoken copies of all blocks into one script (a blank line between blocks) and voice it once with
   `studio_voice` (voice "Clive", Stealth). For a long script (over ~1,500 words) ask once before spending credits.
2. Compare its words with the script. A block that drops, repeats or garbles a word is voiced again later on its own
   and swapped in (copy the file first, below).
3. `studio_beats` gives each sentence's time and word range: from it note each block's first-word start and last-word
   end in the voice file.
4. `studio_captions` (while the voice-over is still attached), then `studio_read` the captions track: every phrase
   with its voice time. Note them in the plan, then remove those caption items (they get rebuilt below in timeline time).
5. Copy the voice file with `studio_add_media` (media/voiceover.mp3 onto the `narration` track) so a later
   `studio_voice` can't overwrite it. Turn the project voice-over off (`{op:"meta", set:{voiceover:null}}`) and check
   with `studio_read` that nothing plays from 0 any more.
6. Place each block as an audio clip on `narration`: `src` the copied file, `in` = the block's start in the file minus
   0.05 s, `start` / `end` = its slot. Before a clip (narration → clip) give it `fadeOut: 0.33` (the voice eases out
   into the fade through black). On the very last block, if the video ends on narration, `fadeOut: 1.0`.

A block under 200 characters is fine here (it is voiced as part of the whole script).

## Sources
- **Wide 16:9**: clips use the wide frame. A channel logo in a corner: first look for another upload without it. If
  none, crop the content with `objectViewBox: "inset(12% 12% 0 0)"` (top-right logo; adjust the sides) in the clip's
  style and check a frame with `studio_look`; if the editor ignores it, leave it and note it.
- **Boxed vertical phone video** (a re-upload with a blurred or coloured border, a logo and a subscribe button):
  vertical layout. Find the real video's left and right edges on a `studio_inspect_media` frame (the sharp vertical
  edges between border and picture; top and bottom are usually inside the border by about 12–14 px). Show only that
  part with a 9:16 box, `fit: "cover"` and `objectPosition` pointing at it.
- **Two-shot** (interview B-roll from a vertical source): a 16:9 window across the video's full width, its height
  chosen so both heads are in frame; full-screen box, `fit: "cover"`, `objectPosition` "50% <y>%". Check it on a frame.
- **A low-quality link (144p–240p)**: look for another upload of the same broadcast (other titles, "1/2" and "2/2"
  parts) and map the script's times onto it by matching the transcript lines (the time difference per line; a jump in
  the difference means an edit in one copy). If part of a clip has no sharper copy, split the clip at a camera cut.
- Interview B-roll comes from moments **outside** every clip range, so the viewer never sees the same moment twice.
  Check those ranges for camera jumps.

## A clip (two items with the same `src` and `in`)
- `backdrop`: full frame, `volume: 0`, `fit: "cover"`,
  `style: {left:0, top:0, width:1920, height:1080, filter:"blur(28px) brightness(0.84) saturate(0.85)"}`.
- `picture`: the clip with its sound, a 3 px white border:
  - wide: `style: {left:97, top:12, width:1726, height:974, border:"3px solid #fff"}` (picture 1720 px wide, ends at
    y = 986, so the captions sit in the blurred band below);
  - vertical: `style: {left:692, top:24, width:535, height:946, border:"3px solid #fff"}`, `fit:"cover"`,
    `objectPosition` on the phone video.
- Sound: set `volume` so the clip and the voice land at the same loudness (target about −15 LUFS each: measure the
  source and the voice with `studio_analyze_media`; volume = 10^((−15 − measured) / 20), at most 1; if a clip is
  quieter than the voice, lower the voice instead). After narration: `fadeIn: 0.23`. Before narration: `fadeOut: 0.17`.
  Two clips back to back: no fades between them (they continue the same speech).
- Last segment of the video a clip: `fadeOut: 0.6` on its sound and a fade out on `fx` (below).

## B-roll shots (narration)
- One full-screen item per shot on `picture`, cut on the first word of the phrase it illustrates (voice time + Δ). A
  shot runs until the next shot starts; the last one runs to the end of the block (tail included).
- Hook block: a new shot every 2–4 s. Later blocks: 3–5 s.
- Fixed zoom per shot (no animated push on footage yet): `style.transform: "scale(1.04)"` with `transformOrigin` aimed
  at the subject ("30% 50%" pushes toward a person on the left). Vary it between 1.0 and 1.08 shot to shot. A punch-in
  on one speaker followed by the same take wider works well. Stills: put them in a scene that scales 1.0 → 1.06
  linearly over the shot.
- A shot shorter than its slot: `rate` = range length / slot length, never below 0.5. Shorter than that: a longer
  range or another shot.
- Crops: a stock watermark or corner tag is cropped the same way as a logo (above), or the range is skipped.

## Captions (`scenes/caption.html`, one item per group on `captions`)
- Groups of 1–4 words, breaking after punctuation (. , ! ? ; : …) or a pause over 0.35 s.
- Narration: the script's exact words (never the transcription's spelling: it writes "Sanford" for "Stanford" and
  digits for numbers), timed from the noted phrase times + Δ; split a phrase's time across its groups by their
  number of characters.
- Clips: from the source transcript lines in clip time (line start − clip in + clip timeline start). Leave out any line
  that looks wrong, garbled, or contains profanity the captions may have invented. List uncaptioned stretches in the
  delivery message.
- The scene: Montserrat 800 (load it with a Google Fonts `@import`; check on a frame that it loaded), 44 px, uppercase,
  letter-spacing 1 px, line-height 1.15, white, centred, max-width 1500 px, bottom 30 px from the frame,
  `-webkit-text-stroke: 6px rgba(0,0,0,0.85)` with `paint-order: stroke fill`, `text-shadow: 0 3px 10px rgba(0,0,0,0.8)`.
  No animation: on at its start, off at its end.

## Transitions (scenes on `fx`, placed over the cut; they change no timing)
Write each scene like the built-in ones (read `scenes/card.html` in the project after any `studio_add_text`, or the
editor's built-in scenes): a `<template>` with a root div carrying `data-composition-id`, `data-width="1920"`,
`data-height="1080"` and `data-composition-variables`; a script that reads `window.__hyperframes.getVariables()`,
builds a paused GSAP timeline and registers it as `window.__timelines["<id>"]`. Same frame in, same picture out: no
`Math.random()` (use a seeded random from a variable).

- **Film burn** (`scenes/film-burn.html`, var `seed`), clip → narration. Starts 0.30 s before the cut, lasts 0.73 s.
  - Envelope: 0 → 1 by 0.27 s, holds to 0.37 s, back to 0 at 0.73 s. Flicker per frame: × 0.82–1.0.
  - Flare 1: a radial gradient from a frame edge (origins by seed, in %: (0,55) (100,30) (15,100) (85,0) (0,10)
    (100,85)): rgba(255,246,220,1) at 0, rgba(255,184,77,0.95) at 22 %, rgba(255,92,24,0.85) at 50 %,
    rgba(170,30,0,0.55) at 80 %, transparent at 100 % of a radius that grows from 35 % to 190 % of the frame over the
    burn; opacity envelope × flicker.
  - Flare 2: an ellipse from the origin 3 places further in the list, drifting 60 % of the way toward the centre:
    rgba(255,210,120,0.95) at 0, rgba(235,70,10,0.8) at 45 %, transparent at 100 % of a radius 20 % → 120 %;
    opacity 0.85 × envelope × (1.8 − flicker).
  - An orange wash rgb(255,120,40) at 0.35 × envelope.
  - The flash that hides the cut: rgb(255,249,235), opacity 0 at 0.23 s, 0.9 at 0.30 s (the cut), 0 at 0.40 s.
  - Use `mix-blend-mode: screen` on the flare layers if it shows on a `studio_look` frame; if the scene can't blend
    with the footage under it, the same layers at about 70 % of those opacities still read as a burn.
  - Rotate the seed so back-to-back burns differ.
- **Fade through black** (`scenes/black-fade.html`, var `mode`), narration → clip: black, opacity 0 → 1 over the
  0.33 s before the cut, held one frame, 1 → 0 over 0.40 s after it.
- **Fade in** at 0: the same scene, black 1 → 0 over 0.6 s.
- **Fade out** at the end: black 0 → 1 over the last 1.0 s (the last clip's sound fades with it).

## Music
None by default (the cold open's own sound is the point). A bed only when asked, and only a track the user has the
rights to: `studio_music` if it ducks under these narration clips, otherwise placed on `music` at a low volume (about
0.2) with fades.
