# Review checklist

These are the style's rules, collected from corrections over many review rounds. They are non-negotiable: a film
that breaks one is not done, however good the rest looks. Review every still and the check's per-shot stills against them.
Each rule has the reason it exists, so you can judge cases the rule does not spell out.

## How to review

1. Render a 1920x1080 still of each shot at its most important moment (`lpv.mjs still NAME@t` ->
   `qa/stills/`), and three times at once (`NAME@0,1.2,2.4`) for shots with a lot of acting.
2. Look at each image (open it) the way an animator would at dailies: first the whole frame for one second
   (does the beat read?), then faces, then hands and contacts, then edges and background.
3. Write down every problem before fixing anything; fix; check and re-still only the changed shots (`check --only a,b`); look again.
4. `lpv.mjs check` must be clean (style rules, static, sweep), and the `LAYOUT` lines of `qa/report.txt` must show
   no `HID`, `CUT` or `STACK` that is not meant (the off-frame partner of a close-up is `CUT` on purpose).
5. Look at the check's stills `qa/NNN_scene.png` in order for continuity across cuts, then watch the rendered film.

## The rules

### Camera and framing

- [ ] **Frontal, level camera** like a stage. No orbit, no tilt, no Dutch angle; a foreground figure may be seen
      from behind, but the figure turns, never the camera. *Why: the figures are flat drawings; any angle shows the card.*
- [ ] **No wide shots.** Main characters 35-50 % of frame height in group shots; close-ups head and shoulders.
      *Why: the audience follows faces; small figures in a big set read as an empty set.*
- [ ] **Nothing static.** A slow, constant camera move in every shot (truck or push), from first to last frame.
- [ ] **Faces clear**: not cut by the frame edge, not hidden by another head or a prop, heads not stacked.

### Contact and solidity

- [ ] **Nothing clips, on any frame** - props into props, figures into furniture, hands into walls, held items into
      tables. *Why: one clipped frame breaks the illusion that the drawings stand in the room.* The sweep must be clean.
- [ ] **Nothing floats.** Feet on the ground (contact blob under them), props standing on something.
- [ ] **No gap between torso and legs** when walking or running (use the kit's gaits at their own speeds).

### Characters

- [ ] **Characters and animals are always 2D puppets; sets and props are 3D.** *Why: a 3D animal was tried and
      rejected - the two languages do not mix.*
- [ ] **One controlled blink per character per shot, never in the last 0.3 s.** *Why: automatic blinks doubled up
      and fell on cuts, which reads as a glitch.*
- [ ] **Eye whites and teeth near white** under coloured light (not salmon, not orange).
- [ ] **No ear popping**: no head turn across front-on within a shot.
- [ ] **Head movements rare**: a head that bobs reads as nervous; acting is in the arms, the body and the face.
- [ ] **Back views show hair over the whole back of the skull** (never a skin-coloured nape patch that reads bald).
- [ ] **Acting on the beats**, with anticipation and settle: every gesture lands on a word and means something.
- [ ] **Listeners alive**: a gaze change, a breath, a small reaction - never a frozen figure.

### Light

- [ ] **Moody contrast lighting with a real key.** At night and indoors the fire, lantern or lamp is the actual key
      light: shadows, falloff, warm near / cool far on the figures. *Why: a flat, even re-grade was rejected as lifeless.*
- [ ] **Night shots readable in the first half second**: faces lit, a pale horizon band, lifted blue-violet blacks.
- [ ] **Day light from a low sun**, long shadows; no flat noon.
- [ ] **The key's source is visible** somewhere in the scene (at least in the establishing shot).

### Set

- [ ] **No backdrop card edge inside the frame** (`BACKDROP EDGE` in the check). *Why: a visible card end flattens
      the whole world.*
- [ ] **Soft horizon joins**: the ground meets the far layers through haze or a low line of bushes, never a hard seam.
- [ ] **2-3 living things** per set (flame, smoke, motes, birds, cloth), on twos; particles never cross a face.
- [ ] **No large animal right behind a face in a close-up.**
- [ ] **Props belong to the place and period**; generic cowboy props in a non-Western story are a bug.

### Text

- [ ] **On-screen text only as a lowercase name label** with the hooked arrow, once, when a character is introduced.
      *Why: floating text breaks the stage; information belongs to the world.*
- [ ] **No floating dates, places or captions** - those go on props (a calendar, a sign, a letter).

### Continuity

- [ ] **Positions, held items, looks and light continue across cuts** within a scene.
- [ ] **Cuts land on holds**, not mid-gesture; no new key in the last 0.3 s.

### Process

- [ ] **Stills before sequences**: every shot reviewed as a still before the full render.
- [ ] **Heavy jobs leave the computer usable**: `--workers 1` for the full render, `--workers 3` only with the fast render, one
      render or check at a time.

## Common fixes

| problem in the still | fix |
|---|---|
| figure too small | narrower `width` or longer `lens` (35 -> 50), move the camera centre closer to the figures |
| face behind another head | stagger x by 0.3 m or depth by 0.4 m |
| a lamp or window right behind a head | move the camera centre sideways or the prop |
| flat, grey figures | the set's `light()` returns near-neutral tints; warm the near side toward the key |
| salmon eye whites | the tint is too strong (over about 1.25 on red); reduce `near` |
| hand into a table | `table` pose (fitted) or move the figure 0.1-0.2 m back |
| murky night | raise the hemisphere, add a lantern near the faces, lighten the horizon band |
| static-looking shot | check the camera move, add a living thing in frame, add a gaze change |
| held item hidden behind the head | it is in the far hand in a close pose: use `show` / `offer`, or the near hand |
| a hand over an eye | `head` / `cover` on the near arm in a close-up: use `fistUp`, `chin`, a lean |
| character reads bald under a headband | the hair style leaves the crown bare: `spiky`, `buzz`, `curly` |
| glow and bricks around a fire go salmon-pink | lower the `EM` k, move the fire light 0.8-1 m out of the opening |
| the other character's sliver at a close-up's edge | shift the camera centre until they are fully out, or in enough to read (a hand with the story object is fine) |
