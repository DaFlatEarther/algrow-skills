# Feasibility: which tool reproduces which device

Open this in the pack job, or before you promise a film, to fill the Feasibility section of `STYLE.md`. Give each device a tier, then tell the user the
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
- "How it works" films in 3D: machines and everyday objects cut open with filled faces, taken apart, running by their own rules, with names and sizes, on a furnished desk or in a hall ([3D, first section](3d.md#how-it-works-look-inside-a-thing)). The object is modelled in code or is a free model
- Drawn animation in code: ink lines on flat colour, people of our own who walk, show things, react and pull faces, sets in perspective, jokes in the picture ([drawn animation](drawn-animation.md)). What stays simpler than an animator's work: hand poses, lip sync, fights and dances, cloth
- **Any channel whose pictures are made, not filmed**: the technique is chosen from what one sees, the look is measured, the first still lies beside one of theirs ([code-made channels](code-made-channels.md)). The next lines are the tools that are ready; for paper, chalk, sand or pixels a small one is written
- Drawn people in 3D sets: the same flat people inside rooms and streets built in three.js, with sun, shadows and a blurred background ([drawn animation, 9](drawn-animation.md#9-drawn-people-in-3d-sets)). Simpler: a camera that circles round a person, a view from the ceiling, crowds who all act
- 3D people with a hard shadow and an ink line, who act, talk and are filmed from every side ([3D with ink](cel-animation.md)). Simpler: animals and vehicles are built one by one, eight near people in a picture at most
- 3D people with real light: bodies of blocks or soft shapes who walk, sit, hold things, talk and pull faces, in lit rooms and outside, soft shadows, bounced light, lens blur ([3D with real light](block-animation.md)). Simpler: fingers, animals, cloth that falls by itself, crowds near the camera, upright formats
If a HyperFrames skill is installed, look in its registry: many devices exist as ready blocks to start from.

## T3: specialist tools (say so plainly)
- 3D models are easy to get ([3D](3d.md)); for hard things (machines, tools, vehicles) light, shadow, lens blur and motion blur come close in Three.js (T2); photoreal dirt, cloth, skin, animals and organs stay T3. Clay-style documentary scenes with simple figures are T2 and ready to use ([3D documentary](3d-documentary.md))
- Photoreal living things and nature in 3D, simulations (cloth, splashing water, breaking), PHOTOREAL 3D characters who act and talk (stylized ones, inked, block or soft bodies, are T2, see above)
- Animation drawn picture by picture (full body acting, brush or pencil texture that changes in every frame). The flat cartoon with ink lines is T2, see above
- After Effects plug-in looks (Element 3D, Particular, Saber) at full quality
- A live presenter, a studio set, drone shots, anything that needs a camera
- AI-generated video (needs a paid model; disclose it)

## How to report it
Write one line per element:
- **Matches**: "Captions: 3 words per card, yellow active word, pop-in: T1, will match."
- **Close substitute**: "3D globe intro: T3 in the reference, rebuilt as a three.js globe (T2): same move and timing, simpler surface."
- **Not possible with the current tools**: "The presenter on camera, when there is no take of them. With their own raw take: [creator mode](creator.md)."

Then propose the nearest look for every T3 element and let the user choose before you build.

## What usually decides how close it gets
1. **B-roll coverage** for the topic ([broll sourcing](broll-sourcing.md)): niche or very recent topics get fewer real shots, so more graphics.
2. Whether the style depends on a person on camera.
3. What the custom pictures are: flat drawings with lines come close in code, with people and places of our own; 3D objects and machines come close too, 3D people as stylized figures (inked, blocks, soft shapes), never photoreal; painted illustration only roughly.
4. Fonts: a paid brand font becomes its closest free font.
