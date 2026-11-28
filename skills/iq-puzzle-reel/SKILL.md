---
name: iq-puzzle-reel
description: Make a 9:16 IQ / brain-teaser puzzle reel of the kind puzzle apps run as ads - a hand solves 4-5 trick puzzles on a notebook page (one wrong try with a red X, then the trick and a green check), then a "Try it yourself / Play now" end card. Everything is drawn as an HTML scene. Use it for an IQ reel, a brain test or tricky puzzle ad, or "videos like the IQ apps run".
---

# IQ puzzle reel

The format: a notebook page on a wooden desk. A level number and a short question on top ("Make both sides equal.").
A hand comes in, tries the obvious move, gets a red X and a buzzer, then does the trick (drags a word, flips a
number, taps the UI) and gets a green check. 4-5 levels of 4-6 seconds each, hard cuts between them, then an end card
with the app icon, "TRY IT YOURSELF" and a "PLAY NOW" button the hand taps. About 30 s.

Why it works: every level is a tiny curiosity loop. The viewer guesses the obvious answer, sees it fail, then sees
the trick. That is the whole hook, every 5 seconds.

Docs (read with studio_skill, doc): `scene.md` (the page, the hand, the marks, the end card, the helper moves and
the approved 30.6 s timeline, all measured), `puzzles.md` (the puzzle bank and the rules for new ones).

## Talking to the user
- **Ask for the app** (one question round): its name, its icon (a picture, or a description you draw in SVG), and the
  end card line. Default: "TRY IT YOURSELF" + "PLAY NOW".
- **Pick 5 puzzles** from `puzzles.md`, or write new ones with the same shape: a question, an obvious wrong move, and
  a trick that breaks a rule of the page. Show the user the 5 (question, wrong try, trick) and wait for a yes.
- Use original puzzles and the user's own app look. Don't copy another game's levels, characters or logo.

## The flow
1. `studio_new` with `skill: "algrow:iq-puzzle-reel"`, vertical 9:16 (1080×1920), a clear name.
2. **Write the reel as one HTML scene** (`scenes/reel.html`, 1080×1920, one paused GSAP timeline, ~30.6 s) per
   `scene.md`: the desk, the page, the header, one `.lv` layer per level with its question and inline SVG drawing,
   the marks, the hand, the end card. The level number, the app name, the icon and the end card lines are scene
   variables. Deterministic: everything is driven by the timeline, no timers, no random.
3. **While writing the timeline, keep a cue list** (time, sound name, volume) for every tap, wrong, right, level cut
   and effect (scene.md has the approved list).
4. Place the scene with `studio_edit` (one clip, 0 -> the reel's length).
5. **Check stills before anything else**: `studio_look` at 1, 3.5, 7, 10 ... (every level's wrong try, trick and
   check, and the end card). Check: the fingertip sits on the thing it taps; nothing is cut off; the question fits on
   one line; the check and X land on the subject; nothing from the last level shows in the next one.
6. **Sound**: a quirky music bed and the effects (Sounds below), added with `studio_add_media` onto their own tracks
   and placed at the cue times with `studio_edit` (volumes from the cue list). Music at 0.42 with a 1.2 s fade-out at
   the end; the whole mix levelled to -14 LUFS (`studio_render` levels and reports it).
7. `studio_render`, then `studio_review` / `studio_look` with `source: "export"` across the reel (about 1.5 frames
   a second); fix and render again.
8. Deliver the render and its length.

## Timing that works
- Level 1 starts with the hand already moving at 0.3 s. No intro, no title.
- The wrong try at about 1 s into a level, the X at about 1.7 s, the trick at about 3 s, the check at about 4.3 s,
  the cut at 5-6 s.
- After the check the hand slides off to the bottom right, so the solved scene reads clean.
- End card at about 27.5 s: the page flies up, the icon pops, then the text, then the button, which pulses until the
  hand taps it.

## Sounds
Names used by the approved reel: tick (tap), toggle, plop, pop2, softpop (level cut), flip (page), spin, success
(check), wrong (buzzer), snore, rain, lvup1. Free sources: Mixkit free sound effects (free licence, no account), or
other CC0 effects the user has. What they should sound like: "short cartoon mobile game wrong answer buzzer, two quick
low descending honks" (1 s), "light rain falling and water pouring into a glass, cartoon style" (3 s). Music: a quirky
instrumental bed, e.g. "quirky playful casual mobile puzzle game music, bouncy pizzicato strings, marimba, light
ukulele, steady upbeat 120 bpm, no drops", about 34 s. Every cue needs its sound before the render.

## Rules
- One idea per level. If the trick needs explaining, cut the level.
- The trick must be visible: the viewer has to see what the hand did (a word moving, a number flipping, a switch
  going off).
- Every level gets one wrong try first. That's where people comment "I would have done that too".
- No narration, no captions. The question on the page is the only text.
- No real game's name, levels, characters or logo, and no fake download numbers on screen.

## Not in the app yet
- Sound-effect and music generation or a library: use free effects (Mixkit / CC0) and a licensed bed the user
  provides, added with `studio_add_media`.
- A realistic hand picture with its background removed: make one with `generate_image` ("a photo of a woman's hand
  with red nails pointing up-left, forearm extending to the bottom right, on pure white") and ask the user for a
  cut-out PNG, or draw a clean cartoon hand in SVG in the scene (scene.md gives the fingertip rules either way).
- Sounds placed from the scene's own timeline: place each cue by hand from your cue list.
