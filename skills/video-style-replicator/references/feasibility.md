# Feasibility: which tool reproduces which device

Open this in step 1 to fill the Feasibility section of `STYLE.md`. Give each device a tier, then tell the user the
result before building.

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
If a HyperFrames skill is installed, look in its registry: many devices exist as ready blocks to start from.

## T3: specialist tools (say so plainly)
- 3D models are easy to get ([3D](3d.md)); animating, lighting and rendering them at the reference's quality is T3 (Blender), or a simpler T2 look in Three.js. Clay-style documentary scenes with simple figures are T2 and ready to use ([3D documentary](3d-documentary.md))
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
1. **B-roll coverage** for the topic ([broll sourcing](broll-sourcing.md)): niche or very recent topics get fewer real shots, so more graphics.
2. Whether the style depends on a person on camera.
3. Whether the style is built on custom illustration or 3D.
4. Fonts: a paid brand font becomes its closest free font.
