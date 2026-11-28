---
name: fx-presets
description: Saved transitions, looks and sound rules for documentary-style edits - a realistic camera-flash shutter transition, a film burn transition, a halftone dot-screen intro, a subtle sparkle overlay for celebrity documentaries, plus standing sound-design and dark cinematic music rules and a high-energy intro brief. Use it when someone asks for a camera flash, shutter or flash transition, a film burn, a halftone / dot screen / newspaper-print intro, a sparkle or documentary overlay, a sound-design or SFX pass, or documentary background music, and load it for any celebrity, secrets, scandal or investigative edit.
---

# FX presets

Each preset is an HTML scene (`scenes/<name>.html`) placed over a hard cut or a stretch with `studio_edit`. They
leave the timeline length alone: they sit on top of cuts, never move a clip. Write the scenes like the editor's
built-in ones (look at one in the project's `scenes/` after a `studio_add_text`): a `<template>` with a root div
carrying `data-composition-id`, `data-width="1920"`, `data-height="1080"` and `data-composition-variables`; a script
that reads `window.__hyperframes.getVariables()`, builds a **paused** GSAP timeline and registers it as
`window.__timelines["<id>"]`. Deterministic: same frame, same picture (seed any randomness from a var). Put them on
an `fx` track above the footage and under titles and captions.

Docs (read with studio_skill, doc): `sound-and-music.md` (the sound-design and music rules, levels and a mood map
for tracks), `high-energy-intro.md` (the brief for a very fast first 13 s, with the later corrections that override
it).

## Hard rules
- **Story first.** "Don't try to impress me with effects. Impress me with storytelling." Effects only where they
  serve a beat: a transition marks a real change (a section, a source, a reveal), not every cut. Keep transitions
  **at least ~1.5 s apart**.
- **Never a cyan glitch transition** (rejected as "trash"). Use the camera flash or the film burn instead. No glitch
  visuals, no ghost-copy zoom blur or echo layers (rejected as looking "AI").
- **Render only when asked.** Check frames with `studio_look`; deliver by opening the project (`studio_show`).
- The sound-design and music rules apply to every edit unless the user says otherwise.

## CAMERA_FLASH_SHUTTER_TRANSITION (`camera-flash.html`, var `intensity` 1)
A realistic DSLR flash on a hard cut: clip A blows out, the cut happens under the pure-white peak, clip B comes back
from overexposure. 300 ms around the cut (t = ms from the cut, the cut = the peak):
- −110 … −40 **ignition** (70 ms): A's exposure shoots up, highlights first;
- −40 … +40 **flash** (80 ms): near-total white, pure #FFFFFF at the cut;
- +40 … +190 **recovery** (150 ms): B falls back to normal, fast then settling.

Energy e(t), 0..1: 0 outside −110…190; ignition 0.55 × ((t + 110) / 70)²; rise 1 − 0.45 × (−t / 40)^2.5 for t ≤ 0;
1 − 0.15 × (t / 40) for 0 < t ≤ 40; then 0.85 × e^(−(t − 40) / 55), eased to 0 over the last 60 ms. The look at
energy e: exposure gain `backdrop-filter: brightness(1 + 4.5e) contrast(1 + 0.25e) saturate(1 − 0.6e)` over the
footage, plus a white veil of opacity e^2.6, brightest in the middle (radial ellipse 80 % × 90 % at 50 % 46 %, edges
at 0.8 + 0.2e of the centre), so it reads as an overexposed photo, not a white fade. No zoom, rotation, blur or
freeze: the footage keeps playing through. Place the scene from 0.11 s before the cut to 0.20 s after.
Sound: a crisp mechanical DSLR shutter click + a short, high-passed electronic flash pop (~1.8 kHz high-pass, 45 ms),
the click exactly on the white frame (0 to +10 ms after it). No cartoon sounds, no whoosh, no long reverb. Rotate
three different shutter takes so repeated flashes never sound copy-pasted.

## FILM BURN (`film-burn.html`, var `seed`)
The original uses real scanned orange film-leader burns screen-blended over the cut, with each burn's fully
covered frame on the cut so the switch happens inside it, and a warm exposure lift under it that follows the
burn's brightness (`brightness(1 + 0.9e) sepia(0.35e) saturate(1 + 0.4e)`, e = the burn's brightness 0..1). The
three scans' brightness per frame at 30 fps, peak frame first: (peak 2) 7, 222, 241, 230, 230, 184, 116, 94, 28, 28,
3, 0 · (peak 5) 0, 0, 0, 7, 215, 234, 234, 223, 179, 113 · (peak 3) 0, 75, 204, 204, 222, 205, 116, 103, 103, 85.
With a scanned burn the user gives you, place it as a video on `fx` with that curve. Without one, draw it: the
drawn film burn in the commentary-reaction skill's `edit.md` (warm flares from a frame edge, an orange wash and a
cream flash on the cut, 0.30 s before to 0.43 s after), driving the exposure lift with the same envelope.
Sound: a reversed impact swelling into the cut + a film flick on the cut + a soft tail (a low hit, a paper page or a
metal tick), the hit 200 ms into the file, **no whoosh**; three different takes, rotated.

## HALFTONE_DOT_SCREEN_INTRO (`halftone.html`)
A vintage newspaper / comic print look over the intro: a dense, evenly spaced dark dot screen edge to edge, contrast
×1.08, saturation ×0.85, subtle moving grain (fractal noise at ~7 %, overlay blend, moved every frame). The dot grid
stays locked to the frame while the footage moves under it; no flicker. Only on the intro's clips that play their
own sound (the cold open), never on shots under narration: one item per such shot. If one runs into the main
story, fade it out across the transition peak (2 frames before to 1 after the cut). Titles and logos go ABOVE it so
they stay crisp.
The original is a live screen (dots big in the shadows, small in the highlights: the footage drawn a second time as
grey, blurred 1.2 px, multiplied with a 7 px dot cone `radial-gradient(closest-side, #5A5A5A, #FFF)`, thresholded
with `contrast(12)`, multiplied over the footage at 0.45). In the app: a fixed 7 px dot grid
(`radial-gradient(circle, rgba(0,0,0,0.45) 0 2px, transparent 3px)`, multiply blend) plus the grade on the clips
(`style.filter: "contrast(1.08) saturate(0.85)"`) and the grain. Look at a frame: faces must stay clear.

## SUBTLE_CELEBRITY_DOCUMENTARY_OVERLAY (`doc-overlay.html`)
Minimal, low-opacity, slow: 9 four-point sparkles (radius 7–15 px, opacity 0.22 ± 0.18 breathing, slowly turning),
5 thin circle outlines (radius 26–70 px, 1.6 px stroke, opacity 0.14), 4 soft filled dots (radius 14–34 px, opacity
0.06), 8 tiny stars (2–4 px, mostly at 0.1, an occasional twinkle to 0.65 and 2.6× size). Colours white #FFFFFF,
cream #FFF6E6, light grey #E6E6E6. Each drifts up 6–16 px a second with a ±14 px sway and wraps around. Placed only
around the corners and edges: no point inside the central ellipse (centre 50 % / 46 %, radii 36 % / 40 % of the
frame), plus a mask `radial-gradient(ellipse 46% 50% at 50% 46%, transparent 62%, #000 100%)` so faces stay clear.
Film grain at 0.05 on top. No text, no logos. Leave it off on black frames.

## Sound design and music (details: sound-and-music.md)
Every meaningful visual action gets a fitting, varied sound placed by its hit point; risers END on the reveal; music
cues change with the story's mood (tension before every revelation, a beat of silence where it lands harder),
ducked under the voice; licensed music only.

## Not in the app yet
- **Exposure effects over footage** (`backdrop-filter` from a scene onto the clip under it): check one flash on a
  `studio_look` frame. If the footage doesn't brighten, the flash becomes the white veil only (it reads more like a
  white fade: say so), and the film burn and halftone keep their colour layers without the lift.
- **Scanned film-burn clips and the transition sounds** (shutter takes, burn takes): use files the user has the
  rights to; otherwise the drawn burn and no sound (say so).
- **A live halftone screen** that follows the footage's light and dark: a fixed dot grid stands in.
- **Frame-exact audio sync check** (the click 0 to +10 ms after the white frame in the render): place the sound on the
  cut frame and check the render's frames with `studio_look`; listening is up to the user.
- **A licensed music and sound-effect library**: the user's own files only.
