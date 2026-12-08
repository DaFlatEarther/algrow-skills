# Kit API

The engine in `assets/engine/` is a library of ES modules (`lib/`) plus the puppet rig (`vendor/`); every project
carries a copy. A project is a HyperFrames project: you write `shots.json`, `looks.js` and `sets/*.js`; the pages
(`index.html`, `lpv/`) and the engine come from the skill. Units: metres and seconds;
ground coordinates in Blender axes (x right, y away from the camera, z up); `T3(x, y, z) = [x, z, -y]` gives three.js.

## Contents

1. [Project layout and how files are found](#1-project-layout-and-how-files-are-found)
2. [shots.json: the shot entry](#2-shotsjson-the-shot-entry)
3. [The camera](#3-the-camera)
4. [The cast entry](#4-the-cast-entry)
5. [Puppet options `o`](#5-puppet-options-o)
6. [Body acting, walking, sitting, back views](#6-body-acting-walking-sitting-back-views)
7. [The label](#7-the-label)
8. [The set module contract](#8-the-set-module-contract)
9. [The prop language: MB, materials, World](#9-the-prop-language-mb-materials-world)
10. [Clipping and float checks](#10-clipping-and-float-checks)
11. [Lights and the figures' light](#11-lights-and-the-figures-light)
12. [Living things (fxkit)](#12-living-things-fxkit)
13. [Ready-made props and builders in lib/](#13-ready-made-props-and-builders-in-lib)
14. [The pages and the page API](#14-the-pages-and-the-page-api)
15. [Commands and options](#15-commands-and-options)

## 1. Project layout and how files are found

```
PROJECT/
  shots.json        the shot list (section 2)
  looks.js          LOOKS (characters), ITEMS (held items), PROPS (torso props) - see characters.md
  sets/NAME.js      one module per set (section 8)
  audio/            the narration
  index.html        the film page: the HyperFrames root composition (1920x1080, 24 fps)
  lpv-check.html    the check page; lpv-sheet.html: the character-sheet page
  lpv/              the pages' scripts (core.js, film.js, check.js, sheet.js)
  lib/, vendor/     the engine, copied from the skill (`lpv.mjs engine` refreshes it)
  package.json, node_modules/    three.js
  qa/               check output: report.txt, NNN_scene.png, stills/, sheet_WHO.png
  renders/          HyperFrames' render output (when no -o is given)
```

Everything is found by relative path inside the project: `sets/room.js` imports `../lib/lowpoly.js`, which is the
project's engine copy, and the pages' import map points `three` at `./node_modules/three`. Do not edit `lib/` or
`vendor/` in a project: `lpv.mjs engine` replaces both folders (and `lpv/`, `lpv-check.html`, `lpv-sheet.html`).

In `index.html` the elements marked `data-lpv` (the root, the stage clip) and the narration `<audio>` clip between
the `lpv:audio` comments are what `lpv.mjs sync` rewrites from `shots.json`. Other HyperFrames clips (captions,
music, overlays) go on other tracks, as in any HyperFrames project.

## 2. shots.json: the shot entry

```json
{ "title": "...", "name": "file-name-of-the-mp4", "fps": 24, "audio": "audio/voice.mp3",
  "shots": [ { "scene": "kilnTwo", "set": "workshop", "start": 0.0, "end": 3.5, "beat": "...",
               "camera": { ... }, "cast": [ ... ], "label": { ... }, "blur": 1.6 } ] }
```

| field | meaning |
|---|---|
| `scene` | unique shot name (letters and digits); checks and stills are addressed by it |
| `set` | module name in `sets/` (without `.js`) |
| `start`, `end` | seconds in the film. Frames `round(start*fps)` .. `round(end*fps)-1`. Shots must tile the timeline with no gaps |
| `beat` | free text: what the shot must say. Not rendered; used in review |
| `camera` | section 3 |
| `cast` | list of cast entries (section 4) |
| `label` | optional name label (section 7) |
| `blur` | background softening in px at 1920 (close-ups 1.4-2.5). Puppets stay sharp; figures 1.2 m+ behind the subject get matching softness |
| `blurFrom` | metres from the camera where the blur starts (keeps a near prop sharp in an insert) |
| `grade`, `ao`, `bloom` | per-shot overrides merged into the set's `pipeOpt` |
| `near` | camera near plane (default 0.1) |
| anything else | passed to the set's `build()` as `entry` (sets may read their own options, e.g. `extraLamps`) |

## 3. The camera

```json
"camera": { "center": [x, y], "width": 5.2, "eye": 1.3, "lens": 35, "tilt": 0, "facing": 0,
            "move": { "type": "truck", "pxPerSec": 15, "dir": 1 } }
```

- `center`: the ground point framed in the middle (Blender x, y). `z` overrides the ground height there.
- `width`: frame width in metres at the center's distance. The camera stands at `y - width * lens / 36` and looks
  along +y.
- `eye`: camera height above the ground (1.1-1.45 for standing adults; lower for seated scenes and children).
- `lens`: 35 for two-shots and groups, 50 for close-ups and inserts (vertical FOV must stay 22-45 degrees).
- `tilt`: degrees, positive looks down. Keep 0 (a few degrees at most).
- `facing`: degrees of yaw. Keep 0; the check allows 12 but the style is frontal.
- `move`: `truck` (sideways, `pxPerSec` measured on a 960-px-wide frame, so m/s = pxPerSec * width / 960; `dir` 1 =
  right, -1 = left) or `push` (`rate` = share of the camera distance per second, 0.0125 is the house speed; `dir` 1
  = in, -1 = out). Every shot moves.
- `shiftY`: vertical lens shift (rarely needed).

`checkShotStyle` reports pitch over 6 degrees, yaw over 12 degrees, or a vertical FOV outside 22-45 degrees.

## 4. The cast entry

```json
{ "who": "hana", "at": [-0.7, 1.0], "h": 1.55,
  "o": { "turn": 0.4, "seed": 3, "noBlink": true, "blinkAt": 1.6, "holds": { "R": "teaBowl" },
         "talk": [[0.2, 1.4]], "act": [ { "t": 0, "expr": "happy", "L": "rest", "R": "hold" }, { "t": 0.75, "R": "show" } ] },
  "body": [ { "t": 0.75, "lean": 2 } ] }
```

| field | meaning |
|---|---|
| `who` | a look name: from the project's `looks.js` `LOOKS`, or the rig's own sheet cast |
| `at` | ground position of the feet [x, y] |
| `h` | height in metres (adult 1.5-1.75, child 1.0-1.3). u = h/5.6 |
| `o` | puppet options (section 5) |
| `body` | body acting keys (section 6) |
| `timed` | `[{ t, ...o }]`: change any `o` field at t (on the 12 fps grid), e.g. `{ t: 1.2, holds: { L: null, R: 'scroll' } }` (hands merge one by one; null empties a hand), `{ t, prop: 'name' }`, `{ t, hands: { R: 'clasp:ben' } }` |
| `shake` | `[[t0, t1, lift, rotK]]`: shaking on twos (a laugh, a sob) |
| `path` | `{ v: [vx, vy], t0, t1 }`: constant ground speed (m/s); use the gait's own speed (section 6) |
| `enter` / `exit` | walk in to the mark / walk off (section 6) |
| `sit` | `{ on: 'seatName', kick: [[t0, t1]], noLap }` (section 6) |
| `back` | `true` or `{ turn, dim, nape }`: seen from behind (section 6) |
| `ride` | `true` or `{ gait, dir, seed }`: on the rig's 2D horse |
| `touch` | prop names this figure is meant to touch (skipped by its clipping tests) |
| `soft` | px blur on this figure's drawing (background extras); `0` keeps it sharp |
| `stackOk` | true when a head overlapping a nearer head is intended |
| `autoLean` | false switches off the automatic follow-through lean |
| `pocketLip` | `{ t: [t0, t1], z }`: draw the pocket welt in front of another figure's hand |
| `who: 'hen'` | `{ who: 'hen', at, h: 0.4, hen: { dir, col } }`: a pecking hen (2D) |
| `who: 'horse'` | `{ who: 'horse', at, h, horse: { gait: 'stand', dir, seed } }`: a standing 2D horse |

## 5. Puppet options `o`

| option | meaning |
|---|---|
| `turn` | head/body turn, -1..1 (> 0 faces screen right). Keep within about ±0.6; avoid crossing 0 in a shot (ears swap) |
| `seed` | per-figure randomness (breathing phase, glances). Give every figure its own |
| `expr` | base expression (list in shots-and-acting.md) |
| `gaze` | `[x, y]` eye direction, -1..1 (y > 0 looks down) |
| `tilt` | head tilt in degrees (use sparingly) |
| `arms` | `{ L, R }` base arm poses (list in shots-and-acting.md); inline `[[ex, ey], [wx, wy], hand]` also works |
| `act` | timed keys `{ t, L, R, hL, hR, expr, gaze, tilt, turn }`; values carry forward. A key at t = 0 sets the opening pose |
| `talk` | `[[t0, t1], ...]`: mouth shapes while speaking. A talker with no `act` gets automatic gestures - write `act` instead |
| `noBlink` + `blinkAt` | always `noBlink: true` and one `blinkAt` (seconds) per shot, not in the last 0.3 s |
| `holds` | `{ L, R }` held items (characters.md has the list) |
| `prop` | a torso prop drawn over the body (characters.md) |
| `gait` | `'walk'`, `'run'`, `{ type: 'stride', dir, amp }`, `{ type: 'run2', ... }` |
| `still` | no idle sway or glances (a figure frozen in shock) |
| `mask` | a bandana mask (`true` or a colour) |
| `dieAt` | `{ t, dir }`: a fall |
| `noArc` | no automatic anticipation/arc drawings |
| `dustCol`, `dustA` | colour and alpha of fall dust (night) |

## 6. Body acting, walking, sitting, back views

**`body` keys** (12 fps grid; nothing periodic, every key is a beat):
- `{ t, lean }` - lean from the feet in degrees (> 0 toward screen right); carries forward; one in-between, 15 %
  overshoot, settle; the drawing before anticipates 12 % the other way.
- `{ t, step: [dx, dy], n, amp }` - a step of dx, dy metres over n drawings (default 3).
- `{ t, hop }` - a small hop (metres, 0.03-0.08) over four drawings.

**Walking**: `enter: { t1, dir, amp }` (or `from: x`) walks in and stops on `at` at t1; `exit: { t0, dir, amp }`
walks off from t0. Speed is the gait's own (2.1 * amp * h / 5.6 m/s). For a long walk use `o.gait` + `path` at the
gait's speed: walk 0.272 m/s at h 1.45 (scale with h), stride 2.1 * amp * u m/s, run 3.43 m/s at h 1.6. A wrong
speed makes the feet slide; cast.js warns.

**Sitting**: the set builds a seat with `seats.js` (`sitChair(seed, h, { arms, width })`, `sitLog(seed, h, L)`,
`sitCrate(seed, h)`; each returns `[mb, mats, info]`), adds it, and lists `seats: { name: info }` in its world.
The cast entry says `sit: { on: 'name' }` and `touch: ['name']`. `noLap: true` for a sitter behind a table (raise
the seat so the table edge meets the chest). Arm poses `lap`, `clasp`, `table` (fitted to the table top in front),
`tableCup`, `armrest`.

**Back views**: `back: true | { turn: -0.5..0.5, dim: 0.9, nape }` - for a near listener or an over-the-shoulder
two-shot. The hair covers the whole back of the skull. Arms `fwd`, `table`, `hold`, `cup`, `clasp`, `lap` reach
forward. Act keys may carry `bturn` (a head turn) and `nod: true`. Not counted for scale or blinks.

## 7. The label

```json
"label": { "who": "hana", "lines": ["hana"], "xEdge": 1180, "y": 420, "size": 112, "at": 0.4, "flip": true }
```

One or two lowercase lines (first name, family name), no digits, at most 16 letters a line; `who` must be in the
shot's cast and must not have been labelled in an earlier shot. `xEdge` / `y` are 1920x1080 pixels: the text's
inner edge and baseline (`flip: true` puts the text right of `xEdge` with the arrow hooking left). `at` is when it
pops in (0.22 s pop). Must lie inside the frame. Violations print `LABEL ...` in the style report.

## 8. The set module contract

```js
import { THREE, patchShaders, rng } from '../lib/core.js';
import { V, RAD, MB, M, EM, World } from '../lib/lowpoly.js';
patchShaders({ ramp: false, pcf: 32, fogMax: 0.2 });          // once per module
export const pipeOpt = { ao: {...}, bloom: {...}, grade: {...} };
export async function build({ scene, fx, bg, cam, pipe, puppets, entry, all, W, H }) {
  ...
  return { groundAt, light, blob, proxyShift, update, seats, extraCast, lamps, afterCast, staticClip, clipAt, pen };
}
```

Context: `scene` (lit 3D set, shadows, clipping registry), `fx` (particles, flames, unlit additive things),
`bg` (far layers drawn behind), `pipe` (the render pipeline: `pipe.SS`, `pipe.H`), `puppets`, `entry` (this shot),
`all` (every shot of this set - reserve their spots from scatter), `W`/`H`.

Return value:

| key | meaning |
|---|---|
| `groundAt(x, y)` | ground height (Blender z). Also set `scene.userData.groundAt = (x3, z3) => ...` (three coords) for the float check when the ground is not flat |
| `light(x, y, cam, h)` | the figures' light at a ground point: `{ tintA, tintB, rimCol, rimToward, rimK, tintDir, tintSpan, tintAtU }` (section 11) |
| `blob` | contact shadow `{ color, op, w, d, back }` |
| `proxyShift` | metres the shadow-casting body proxy moves back (0.1-0.17 when the key is behind the cast) |
| `update(t, cam)` | animate living things; must be a pure function of t (any frame can render alone) |
| `seats` | `{ name: { seat, front, knee } }` for sitters |
| `extraCast` | cast entries the set adds itself (a hen, a tied horse) |
| `lamps` | `[{ at: [x, y], r, color: [r, g, b], k }]`: practicals that warm nearby figures on the near side |
| `afterCast(puppets)` | hook after the cast is placed |
| `staticClip()`, `clipAt(t, cam)` | extra check lines of the set's own |
| `pen(t)` | for a writing hand: `{ pos: [x, y, z], down }` |

`scene.userData.clear` sets the clear colour (what shows where nothing is drawn).

`pipeOpt`:
- `ao: { radius, blend, tint }` - ambient occlusion (0.7 / 0.55 and a dark tint of the set's shadow colour).
- `bloom: { selective: true, strength, radius: 0, factors: [5 numbers] }` - only glow materials (`EM`) and points bloom.
- `grade: { tm, toe, exposure, sat, contrast, lift: [r,g,b], gain: [r,g,b], vig, vigCol }` - `tm: 1` filmic tone map
  (interiors, day), `tm: 0` none (night recipe). Keep `exposure` 1.0 and `lift` near 0: contrast comes from lights.

## 9. The prop language: MB, materials, World

`new MB(seed)` collects faceted geometry in Blender coordinates (metres, z up). `b.u(a, b)` is its seeded random.

| method | shape |
|---|---|
| `box(c, [sx, sy, sz], { mi, bevel, M, va })` | box centred at `c` (a `V(x, y, z)`), optional bevel, `M` a THREE.Matrix3 rotation |
| `cyl(p0, p1, r0, r1, { seg, mi, smooth, cap, cap_mi, rot })` | tapered cylinder between two points; `seg` 5-12 |
| `lathe([[r, z], ...], { seg, loc, M, mi, mis, cap_top, cap_bot, smooth })` | profile turned around z; `mis` gives a material per band |
| `ico(c, r, { scale: [sx, sy, sz], jit, flat_bottom, M, mi })` | jittered icosahedron: rocks, foliage clumps, bread, clouds |
| `poly([V, V, V, ...], mi, va)` | one flat polygon (planar!) |
| `tube([V, ...], r, { seg, mi })` | a chain of cylinders (rope, handle, pipe) |

Pass `smooth: false` to `cyl` and `lathe` for the faceted look (their default is smooth shading). `va` (-1..1) is a
per-face tone variation; leave it null for random.

Materials (a list, indexed by `mi`):
- `M(color, { var, emit, ek, alpha })` - lit, flat per-face tone; `var` 0.03-0.09 jitters the tone per face/object.
- `EM(color, k, { gk })` - glowing, unlit (lamp glass, embers, kiln mouth); `k` > 1 pushes into bloom; `gk` bloom gain.
- `FLAT(color)` - unlit flat colour (far backdrops).

`World`:
- `const W = new World(seed)`; `W.add(mb, mats, { pos: [x, y, z], rotZ, scale, name, restsOn, group, kind, clip, cast, recv, target })`
  - `name`: used in check messages and `restsOn`. Name every prop that matters.
  - `restsOn: ['table']`: contact with these is intended (both ways).
  - `group: 'kiln'`: pieces of one object never report each other.
  - `kind`: `'solid'` (default), `'shell'` (walls, floor, ceiling: never depth-tested against figures, shells never
    test each other), `'decor'` (small dressing: no depth test, no float test), `'foliage'` (grass: ignored by `free`).
  - `clip: false`: no collision proxy at all (floors, decals, far layers).
  - `target`: `'scene'` (default), `'bg'` (far backdrop pass), `'fx'`.
- `W.free(x, y, r, h)`: is this cylinder free of props added so far (for scatter).
- `W.bake({ scene, bg, fx })`: builds the meshes and registers every prop for the checks. Call once after adding.
- `W.mesh(mb, mats)`: a standalone THREE.Group for an animated piece (a swinging lamp, a wheel that turns); it is
  not registered for clipping - add a static stand-in or keep it away from the cast.

The usual helper: `const put = (mbm, pos, rotDeg = 0, o = {}) => W.add(mbm[0], mbm[1], Object.assign({ pos, rotZ: RAD(rotDeg) }, o));`
Library props return `[mb, mats]` or `[mb, mats, info]` so they drop straight into `put`.

## 10. Clipping and float checks

Run on every build (static, t = 0) and on every frame of the shot (the sweep):

- **prop/prop**: oriented boxes of two props intersect (skipped when `restsOn`, same `group`, both non-solid, or both
  `shell`). Message: `prop/prop  a x b  near (x, y, z)`.
- **footprint**: a disc of radius 0.45 * max(0.7, h/1.6) m at the feet (plus discs where outstretched arms reach)
  intrudes into a prop up to the figure's height. Message: `footprint  who x prop  intrudes 0.12 m`.
- **depth**: a prop inside the figure's screen rectangle reaches the figure's depth band (0.3 m in front to 0.15 m
  behind): it would read as passing through the body. Skips `decor`, `shell` and `touch`.
- **float**: a prop with no `restsOn` / `group` whose bottom is more than 4 cm above the ground.
- **BACKDROP EDGE**: the end of a far layer visible in the frame (first and last frame).
- **label outside the frame**.

Fixes: move the figure or the prop, declare a real contact with `restsOn` / `touch`, or make small dressing `decor`.
Do not silence a real intersection with `clip: false`.

## 11. Lights and the figures' light

The 3D set is lit by three.js lights. The puppets are flat drawings: they take a colour multiply from `light()`:

- `tintA` / `tintB`: [r, g, b] multipliers for the two sides of the figure (1 = unchanged).
- `tintDir: [dx, dy]`: screen direction from the A side toward the B side (e.g. toward the fire); keep |dy| <= 0.35.
  Without it A is picture-left, B picture-right. `tintSpan` (u, 2.2-2.4), `tintAtU` (u, 2.3-2.6).
- `rimCol`, `rimToward` (three.js point), `rimK` (rim width factor 0.5-0.85): the lit edge toward the source.

Helpers:
- `lampSide({ lamp: [x, y, z] | [[x, y, z], ...], near, far, rim, rimK })` (`lib/roomlight.js`): warm side toward
  the nearest lamp, cool away. Interiors.
- `falloff(L, { P, src, c3, k })` (`lib/firelight.js`): adds a warm-to-cool falloff toward a fire to a night `light()`.
- `puppetLight({ warm, a, b, lampCol, rim, toward })`: near-neutral day light.
- `world.lamps`: extra practicals that warm figures within r metres.

Shadows: a shadow-casting light must enable layer 1 on its shadow camera (`light.shadow.camera.layers.enable(1)`),
which is where the figures' invisible body proxies live, so the figures cast shadows.

## 12. Living things (fxkit)

All are pure functions of the shot time and most change on twos.

- `glowPoints(fx, pipe, n, size, color, { core, halo })` -> `{ set(i, [x, y, z] three, brightness), commit() }`:
  motes, embers, fireflies, sparks.
- `faceMask(camera)` -> `hide(p, r)`: true when a particle would cross a face. Use it for every particle.
- `dustTrail(fx, emit, { n, every, life, s0, s1, rise, alpha, drift, lit, shade })` -> `{ update(t, hide) }`:
  smoke, steam, dust. `emit(ts)` returns the Blender point (or null).
- `shapedFlames(W, fx, { seed, at: three point, scale, n })` -> `{ update(t, cam, k) }` (`lib/firelight.js`): a fire.
- `birds2D(scene, W, list, { color, s })`, `ravens2D(scene, list, ...)`: 2D birds flying / perched.
- `clothFlag(...)`, `laundryLine(...)` (`lib/laundry.js`): cloth on twos.
- `castSpots(all)`, `castTrack(entry, cast, step)`, `nearSpotFn(spots, margin)`: keep scatter off every spot and
  path any shot of this set uses.
- `T3(x, y, z)`: Blender to three.js.

Practical lights breathe, they do not flicker: `light.intensity = K * (1 + 0.05 * Math.sin(t * 1.7) + 0.025 * Math.sin(t * 2.9 + 1.3));` - a slow smooth sine of a few
percent. Never a random value per drawing: on screen it reads as the light switching off and on across the whole set.
Alternating lights (a police lightbar, a neon chase) cross-fade smoothly over 2-3 s.

## 13. Ready-made props and builders in lib/

Generic and reusable for any topic (all `[mb, mats(, info)]` unless noted):

- `signtext.js`: `text3D(S, text, { pos, rotDeg, face, w, h, style, color, depth, glow })` - raised 3D letters fitted inside a face; `TEXT_STYLES` lists the 13 lettering styles (sets-and-props.md)
- `signtext.js`: `textOnFace(S, text, { pos, rotDeg, face, w, h, margin, color, lit, style, worn })` - text fitted inside the face of
  a prop (use it for every sign, plate and banner); `picture.js`: `await puppetPicture(S, { at, w, h, figs, ground })` -
  a wall picture with the film's characters drawn by the rig (sets-and-props.md has both examples).

- `lowpoly.js`: `table`, `crate`, `barrel`, `sack`, `logSeat`, `woodpile`, `bush`, `rock`, `pine`, `grassMesh`,
  `flowersMesh`, `campfireRing`, `tripodPot`, `coffeePot`, `tinCup`, `bunting`, `bedroll`, `wallTent`, `aTent`,
  `lanternPost`, `flatMountains`, `flatPineLine`, `moonMesh`.
- `interior.js`: `plankFloor`, `roundTable`, `chair`, `stool`, `hangingLamp(seed, drop, shade)` (returns the light
  point), `sconce`, `casing`, `panelDoor`, `stairs`, `balcony`, `framedPainting`, `rug`, `tallClock`, `texCard`,
  `signTex`, `posterTex`.
- `dressing.js`: `shelfUnit`, `wallShelf`, `wallClock`, `picture`, `curtains`, `pegRail`, `wallDressing` (all against
  a wall plane at y = 0, front toward -y).
- `floors.js`: `boardFloor`, `tileFloor`, `rugMesh`. `walls.js`: `wallpaperTex`, `texWall`, `wainscot`, `rail`,
  `brickPatch`, `stains`.
- `seats.js`: `sitChair`, `sitLog`, `sitCrate`. `countryside.js`: `oakTree`, `fenceLine`, `signpost`, `signText`.
- `ground.js`: `facetGround`, `gradedAxis`. `farlayers.js`: `mesaRange`, `puffClouds`, `farmHills`, `townSkyline`,
  `glowBand`. `backdrop.js`: `mountainRange`. `sky.js`: `starField`. `nightkit.js`: `nightSky`, `nightLights`.
- `roomlight.js`: `interiorPipe`, `roomLight`, `glowPool`, `lampSide`, `puppetLight`. `firelight.js`: `falloff`,
  `shapedFlames`.
- Period-specific (Western): `western.js`, `facades.js`, `city.js`, `shack.js`, `desertprops.js`, `cemetery.js`,
  `kit*_*.js`. Fine for any 19th-century town; build new props for other cultures (sets-and-props.md).

## 14. The pages and the page API

HyperFrames seeks a page frame by frame (the `hf-seek` event); the page's script answers each seek with a drawn frame.

- `index.html` + `lpv/film.js`: the film. For each time it finds the shot of `shots.json` that holds the frame, builds
  it once, and draws the frame. Frame times come from frame numbers at 24 fps, so a shot starts on its own first drawing.
- `lpv-check.html` + `lpv/check.js`: one frame per shot at 960x540. Frame i builds shot i, runs the checks, prints
  them as `LPV ...` console lines and shows the shot at 60 % of its length. Variables: `only` (scene names),
  `sweep: false`.
- `lpv-sheet.html` + `lpv/sheet.js`: frame i is the rig's character sheet of the i-th look in the variable `who`.

Once a shot is built (`openShot` in `lpv/core.js`) the engine exposes: `window.shotInfo` (`{ dur, characters, ... }`),
`window.clipReport` (static lines), `window.shotReport` (style lines), `window.clipSweep(fps, frames)` (per-frame
lines), `window.layoutReport(t)` (per figure: `who, hFrac, x, feet, faceHidden, hiddenBy, faceCut, stack, back`),
`window.renderFrame(t)` (`t` in seconds from the start of the shot).

## 15. Commands and options

```
node <skill>/scripts/lpv.mjs new DIR [--title "My film"]      a project from the template (copies the engine, runs npm i)
node <skill>/scripts/lpv.mjs sync   [DIR]                     durations and the narration clip of index.html from shots.json
node <skill>/scripts/lpv.mjs style  [DIR]                     the static style rules (instant, no browser)
node <skill>/scripts/lpv.mjs check  [DIR] [--only a,b] [--no-sweep] [--workers N]
node <skill>/scripts/lpv.mjs still  NAME@t[,t2,...] [DIR]     -> qa/stills/at-<film seconds>s.png (1920x1080)
node <skill>/scripts/lpv.mjs sheet  who1,who2 [DIR]           -> qa/sheet_WHO.png
node <skill>/scripts/lpv.mjs engine [DIR]                     refresh the project's engine copy after a skill update

npx hyperframes render -o film.mp4 --workers 1 [--start S --end E]     in the project: 1920x1080, 24 fps, with the narration
npx hyperframes snapshot --at <film seconds>                              a still at a film time
```

`DIR` defaults to the current folder. `new` refuses a folder that is not empty unless `--force` is given.

`check` runs `sync`, then the style rules (`FAIL` lines stop it there; `WARN` lines do not), then renders
`lpv-check.html` with one worker by default. It prints the shots with warnings (`CLIP` static, `STYLE`, `SWEEP`
per-frame lines), writes `qa/report.txt` (the same plus three `LAYOUT` lines per shot: start, middle, end; per figure
its height in % of the frame, its x in % of the width, `HID` face hidden, `CUT` face cut by the frame, `STACK` heads
stacked, `[back]`) and `qa/NNN_scene.png`, one still per shot. It exits non-zero when any shot has a warning.

`still` takes shot-local times (default: the middle of the shot) and calls `npx hyperframes snapshot`; the file is
named by the film time. `style` exits non-zero on any `FAIL`.
