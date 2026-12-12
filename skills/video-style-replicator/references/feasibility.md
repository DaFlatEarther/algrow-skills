# Feasibility: which tool reproduces which device

Give each device of STYLE.md a tier, then tell the user the honest result **before** building.

## T1: ffmpeg (`render_edl.py`, `render_edl.py captions`), always available
- Cuts, crossfades, dips to black, white flashes
- Ken Burns, punch-ins, pans, slow motion, loops
- Cover / contain framing with a blurred fill
- Grade (saturation, contrast, gamma, warmth, vignette), grain
- Burnt-in captions: word highlight, karaoke fill, pop-in words, boxes, outlines
- Voice + music with ducking, sound effects at given times
- Overlays rendered elsewhere with alpha (webm VP9 / mov ProRes 4444)

## T2: code motion graphics (HyperFrames, Remotion, Motion Canvas, or plain HTML/CSS/GSAP rendered to video)
- Kinetic typography, titles, lower thirds, labels, callouts, arrows that draw on
- Counters, stat cards, charts, timelines, lists, comparisons
- Maps (route lines, pins, highlights; real tiles where the licence allows)
- Footage placed inside frames, phones, TVs, polaroids; 2.5D parallax with cut-outs
- Document / tweet / headline cards, website screenshots with scroll and zoom
- Whip-pan, zoom, glitch and mask transitions
- Simple 3D (three.js): rotating objects, globes, low-poly scenes
If a HyperFrames skill is installed, search its registry first: many devices exist as ready blocks (captions, lower thirds, transitions, charts, maps).

## T3: specialist tools (say so plainly)
- Sourcing 3D models is solved (`source.py models`, CC licences, SKILL.md step 5b); animating, lighting and rendering them at the reference's quality is still T3 (Blender), or a simpler T2 look in three.js
- Photoreal or detailed 3D animation (Blender / Cinema 4D), character animation, hand-drawn animation
- After Effects plug-in looks (Element 3D, Particular, Saber) at full quality
- A live presenter, a studio set, drone shots, anything that needs a camera
- AI-generated video (needs a paid model; disclose it)

## How to report it
Write one line per element:
- **Matches**: "Captions: 3 words per card, yellow active word, pop-in: T1, will match."
- **Close substitute**: "3D globe intro: T3 in the reference, rebuilt as a three.js globe (T2): same move and timing, simpler surface."
- **Not possible with the current tools**: "The presenter on camera: needs the user's own footage."

Then propose the nearest look for every T3 element and let the user choose before you build.

## What usually decides how close it gets
1. **B-roll coverage** for the topic (see broll-sourcing.md): niche or very recent topics get fewer real shots, so more graphics.
2. Whether the style depends on a person on camera.
3. Whether the style is built on custom illustration or 3D.
4. Fonts: a paid brand font becomes its closest free font.
