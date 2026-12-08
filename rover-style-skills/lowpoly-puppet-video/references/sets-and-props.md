# Sets and props

A set is a stage: a shallow, dense playing area 2-6 m deep in front of a back wall or a few far layers, seen from
the front. The camera never looks around, so build only what the shots of this set see (open `all` in `build()`:
every shot of the set, with its camera and cast) and make that dense, lit and alive.

Start from `assets/template/sets/room.js` (a lamp-lit interior). For an exterior, keep its structure (layout,
`build()`, `light()`, `pipeOpt`) and swap the walls for ground, far layers and sky with the recipes below.

## Contents

1. Layout of a set
2. The prop language
3. Building props for a new culture or period
4. Lighting recipes: lamp-lit interior, night with fire or lantern as key, day exterior
5. Backdrops and far layers
6. Ground, floors, walls and facades
7. Living things
8. Checklist for a new set

## 1. Layout of a set

- Ground plan in metres, Blender axes: x across the stage, y away from the camera, z up. The cast usually stands at
  y 0.5-1.5; furniture behind them at y 1.5-2.5; the back wall at y 2.5-4; far layers 20-300 m away.
- Read `all` and keep every cast spot and walk clear: `const nearSpot = nearSpotFn(castSpots(all), 0.6);` then
  skip scatter (plants, crates, rocks) where `nearSpot(x, y, r)` is true.
- Put the eye-catching objects where the camera centres of the shots look: behind and between the figures, not
  behind a face. A strong shape (a lamp, a window, a kiln mouth) directly behind a head competes with the face.
- Fill the frame edges with dark, simple masses (a post, a curtain, a shelf side): they frame the action and hide
  the ends of walls.

## 2. The prop language

Everything is faceted and flat-shaded, built from a few primitives with 2-6 flat colours per object:

- `lathe` for anything turned: pots, jars, bowls, bottles, lamp shades, columns, kilns, barrels.
- `box` with a small `bevel` for anything built: tables, shelves, crates, beams, doors, books.
- `cyl` for legs, posts, poles, rods, pipes, handles; `tube` for a bent rope or handle.
- `ico` with `jit` for organic masses: rocks, bushes, foliage clumps, bread, clouds, piles of clay.
- `poly` for flat panels: paper, cloth, signs, decals, flames.

Rules of the language:

- Low segment counts (lathe `seg` 8-12, cylinders 5-8) and `smooth: false`: facets are the style.
- Each material has a small `var` (0.03-0.09): faces of one material vary a little in tone. Never textures for
  surfaces; textures only for text and pictures (signs, labels, posters, a map on a wall).
- One darker colour for undersides and insides (the inside of a pot, the shadow side of a beam) and one lighter for
  rims and edges catches the eye better than detail.
- Real proportions in metres. A figure is 1.6 m tall, a table 0.74 m high (0.5 m in front of a seated cartoon), a
  door 2.1 m, a shelf board 0.3 m deep.
- Emissive parts (`EM`) only where light comes from: lamp glass, a kiln mouth, embers, a screen, a glowing flask.

A prop function returns `[mb, mats]` (or `[mb, mats, info]` with useful points: where the flame is, where smoke
starts, the seat top) so a set places it with `put()`:

```js
// a wood-fired kiln: brick dome on a plinth, an arched mouth glowing, a chimney; info = mouth centre and chimney top
function kiln(seed) {
  const b = new MB(seed);
  b.box(V(0, 0, 0.2), [1.6, 1.3, 0.4], { mi: 0, bevel: 0.03 });                                   // plinth
  b.lathe([[0.72, 0.4], [0.74, 0.8], [0.64, 1.15], [0.42, 1.38], [0.12, 1.48]], { seg: 10, mi: 1, smooth: false });   // dome
  b.cyl(V(0.35, 0.25, 1.2), V(0.35, 0.25, 2.3), 0.13, 0.11, { seg: 6, mi: 0, smooth: false });       // chimney
  b.poly([V(-0.28, -0.73, 0.42), V(0.28, -0.73, 0.42), V(0.28, -0.73, 0.72), V(0, -0.73, 0.86), V(-0.28, -0.73, 0.72)], 2, 0);  // mouth
  return [b, [M('#6a4436', { var: 0.08 }), M('#8a5a44', { var: 0.07 }), EM('#ff8a3a', 1.6, { gk: 1.2 })],
          { mouth: V(0, -0.8, 0.6), smoke: V(0.35, 0.25, 2.35) }];
}
const [kb, km, kInfo] = kiln(70); put([kb, km], [2.2, 2.0, 0], 0, { name: 'kiln' });
```

## 3. Building props for a new culture or period

The library is strongest on the 19th-century American West. For any other topic (a medieval hall, a Japanese
workshop, a ship's deck, a laboratory, an Egyptian tomb, a West African market) build the props new:

1. **List the 6-12 objects** a viewer would expect in that place, and pick 3-5 that are unmistakable (a throne and
   banners; a potter's wheel and a kiln; a ship's wheel and coiled rope; glassware and a chalkboard). Those carry
   the place; the rest is dressing.
2. **Reduce each to primitives.** A potter's wheel is a lathe disc on a cylinder on a box; a banner is a `poly`
   with a notched end on a `cyl` pole; a ship's wheel is a ring of `cyl` spokes and a lathe hub; a test-tube rack
   is a box with `cyl` tubes and one emissive liquid.
3. **Palette from the place**: 3-4 dominant tones (earth, wood, stone, metal of the period) plus one accent that
   belongs to the story (a red banner, an indigo cloth, a brass instrument).
4. **Physical contact is explicit**: `restsOn` for what stands on what (a pot on a shelf, a bowl on a table), a
   `group` for multi-part objects. The checks treat any other contact as a clip.
5. **Size against a 1.6 m figure** in a still before dressing the whole set.
6. **Dressing with `kind: 'decor'`** for small pieces against a wall (tools on hooks, cups on a shelf), so they are
   not tested against the figures' depth.

Text belongs on props: a date on a calendar, a name on a sign, a year carved on a stone. **Write every piece of text
with `textOnFace` (`lib/signtext.js`)**: you give it the prop's placement and the size of the face the text sits on,
and it shrinks the lettering (never stretches it) until it fits inside the margins. Text sized by hand ends up longer
than its board and hangs over the edge.

```js
import { textOnFace } from '../lib/signtext.js';
put(sawhorse(926), [2.35, 4.0, 0], -10, { name: 'sawhorse' });                 // its top board is 1.7 x 0.2 m, front face at local y -0.06, z 0.86
textOnFace(S, 'POLICE LINE DO NOT CROSS', { pos: [2.35, 4.0, 0], rotDeg: -10, face: [0, -0.06, 0.86], w: 1.7, h: 0.2, color: '#23408a' });
```

**Choose the lettering by what the text is written on.** One plain face for every sign makes a set look generated.
Give `style` to `textOnFace`, and `worn: 0..1` for paint that has flaked off (old signs, ruins):

| `style` | use it for | 3D letters |
|---|---|---|
| `road` | highway, street and town signs, official boards | yes |
| `shop` | shop fronts, posters, billboards | yes |
| `block` | modern stores, warnings, hospital and station boards | yes |
| `stencil` | army, crates, containers, checkpoints | yes |
| `western` | saloon, general store, wanted posters | yes |
| `classic` | hotel, theatre, bank, newspaper heads | yes |
| `carved` | gravestones, plaques, monuments, courthouses | yes |
| `script` | diner, cafe, bakery, neon | yes |
| `marker` | graffiti, hand-painted warnings, cardboard signs | no |
| `typewriter` | files, letters, labels, evidence tags | no |
| `screen` | monitors, terminals, tickers | no |
| `hand` | notes, a child's writing, chalk boards | no |
| `plain` | the neutral fallback (default) | no |

**Raised letters with `text3D`.** For the name of a shop, a hotel, a bar, a monument or a neon sign, use real 3D
letters instead of paint: same placement arguments as `textOnFace`, fitted inside the face the same way.

```js
import { textOnFace, text3D } from '../lib/signtext.js';
text3D(S, 'GENERAL STORE', { pos: [x, y, 0], face: [0, -0.17, 2.6], w: 5.8, h: 0.7, style: 'western', color: '#f2e2b8', depth: 0.08 });
text3D(S, 'Diner', { pos, face, w, h, style: 'script', color: '#ff5a6a', glow: 1.5 });      // glow > 0: self-lit letters (neon)
textOnFace(S, 'QUARANTINE ZONE', { pos, face, w, h, style: 'stencil', worn: 0.2 });
```

In a film, mix them: most shop names and landmarks in 3D letters, boards and road signs painted in their own style,
graffiti in `marker`. Do not pass a CSS `font` of your own: only these fonts are shipped with the project, any other
name falls back to a default face on another machine.

`text` may be an array of lines; `margin: [side, topBottom]` (default 12 % and 20 % of the face); `lit: false` for a
lit sign or a screen.

**Pictures on walls show the film's own characters.** A portrait, a family photo, a wanted poster: draw the people
with the rig, not with a few polygons. `puppetPicture` (`lib/picture.js`) rasterises head-and-shoulders drawings of
any looks onto a ground colour and hangs the result inside your frame:

```js
import { puppetPicture } from '../lib/picture.js';
await puppetPicture(S, { at: [x, wallY - 0.03, z], w: 1.1, h: 1.5, figs: [{ who: 'boss', expr: 'proud', k: 0.58, head: 0.5 }], ground: ['#8a2a2e', '#2a0c10'] });
// a family photo: several figs, smaller: figs: ['mother', 'son'].map((who, i) => ({ who, x: (i + 0.5) / 2, k: 0.52, head: 0.55, expr: 'happy' }))
```

`k` is the size (about 0.58 for one bust filling a tall frame, 0.4-0.5 for groups); look at a still and adjust.

**Every prop has a reason and reads as standing on something.** Ask of each object: what is it, why is it in this
room, what does it stand on? A dark plinth against a dark wall disappears and the thing on it floats: give supports
a tone that separates from what is behind them, or leave the object out. Do not add ornaments (busts, trophies,
statues) that the story does not need.

## 4. Lighting recipes

Contrast comes from real lights with shadows and falloff, not from the grade. Keep `exposure: 1.0` and `lift` near
0. The source of the key must be visible in at least the establishing shot (the lamp, the fire, the window).
A shadow-casting light needs `light.shadow.camera.layers.enable(1)` so the figures' proxies cast shadows.

### 4a. Lamp-lit interior (template `sets/room.js`: a saloon, a bank, a jail, a study)

```js
export const pipeOpt = {
  ao: { radius: 0.7, blend: 0.55, tint: '#2e1a14' },
  bloom: { selective: true, strength: 0.85, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] },
  grade: { tm: 1, toe: 0, exposure: 1.0, sat: 1.0, contrast: 1.0, lift: [0, 0, 0], gain: [1, 1, 1], vig: 0.22, vigCol: [0.1, 0.05, 0.04] } };
scene.userData.clear = '#140c0c';
const key = new THREE.PointLight('#ffb866', 13, 0, 2);            // the hanging lamp: the KEY
key.castShadow = true; key.shadow.mapSize.set(512, 512); key.shadow.radius = 9; key.shadow.bias = -0.003;
key.shadow.normalBias = 0.04; key.shadow.camera.near = 0.1; key.shadow.camera.far = 20; key.shadow.camera.layers.enable(1);
S.add(new THREE.HemisphereLight('#7a5a50', '#3a2420', 0.95));     // dim warm ambient
const fill = new THREE.PointLight('#ffa860', 7, 0, 2);            // a weak front fill so shadows keep detail
// optional: sconces '#ffc070' range 3.2, a candle '#ffb060' 1.1 range 2.6, a cool window DirectionalLight '#9a90d8' 0.4-0.5
// figures: light: lampSide({ lamp: [x, y, z] (or a list), near: [1.0, 0.87, 0.7], far: [0.74, 0.66, 0.68], rim: [0.42, 0.26, 0.12], rimK: 0.85 })
// blob: { color: '#1e1210', op: 0.6, w: 0.85, d: 0.42, back: 0.2 }, proxyShift: 0.1
// update: key.intensity = 13 * (1 + 0.05 * Math.sin(t * 1.7) + 0.025 * Math.sin(t * 2.9 + 1.3));   // a slow breath, never random per drawing
```

A daylight interior (a lab, a workshop by day): hemisphere `#c8c0d8` at 1.5, a key DirectionalLight `#ffe8cc` at 2.8
through the window with a 2048-4096 shadow map, a grade like the day recipe.

### 4b. Night with a fire or a lantern as key (a forest clearing, a camp, a roadside camp)

```js
export const pipeOpt = { ao: { radius: 0.85, blend: 0.55, tint: '#2c2f5a' },
  bloom: { selective: true, strength: 0.9, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] },
  grade: { tm: 0, exposure: 1.0, sat: 1.02, contrast: 1.02, lift: [0, 0, 0.012], gain: [1, 1, 1], vig: 0.26, vigCol: [0.02, 0.02, 0.06] } };
patchShaders({ ramp: false, pcf: 32, fogMax: 0.75 });
scene.userData.clear = '#121530'; scene.fog = new THREE.Fog('#2a3156', 20, 150);
S.add(new THREE.HemisphereLight('#6f7cc4', '#4a4c70', 0.85 * Math.PI));      // strong blue-violet ambient: nothing goes black
const moon = new THREE.DirectionalLight('#a9b8ff', 0.85);                     // soft moon key, 4096 shadow map, radius 12
const fire = new THREE.PointLight('#ff8f42', 1700 / (4 * Math.PI) * 0.5, 0, 2);   // the KEY, 1024 shadow map, radius 9
const lantern = new THREE.PointLight('#ffbf6a', 3.0, 4.5, 2);                 // a second warm source
const flameFill = new THREE.PointLight('#ffa24a', 2.4, 2.4, 2);
const flames = shapedFlames(W, fx, { seed: 41, at: T3(fx_, fy_, fz_ + 0.12) });   // update(t, cam, 1)
```

A fire inside an object (a kiln, a hearth, a stove, a forge): the glowing opening is an `EM` of a deep orange at
k 0.6-0.9, the flame tongues in front of it `EM` at 0.9-1.2 with a yellow core, and the shadowed point light 0.8-1 m
in front of the opening, not at it. A brighter glow or a light right at the opening blows the surround out to
salmon-pink under the filmic tone map (`tm: 1`).

The figures' light at night: cool and a little darker away from the fire (`far` about [0.86, 0.85, 0.95]), warmer
on the side toward it (`near` = far + [0.24, 0.11, -0.11] * k, k = how much fire reaches the figure), a warm rim
when close, then `falloff(L, { P, src, c3, k })` so the warm-to-cool runs across the figure toward the fire. The
template's `sets/room.js` `light()` shows the same pattern with a lamp as the source.

Readability targets for night (the first half second must read): a pale band of sky just above the horizon (the
land reads against it), lifted blue-violet blacks, faces lit by the practical, fires and windows as accents not the
only light.

### 4c. Day exterior (example homestead)

```js
export const pipeOpt = { ao: { radius: 0.8, blend: 0.5, tint: '#4a3a4a' }, bloom: { selective: true, strength: 0.6, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] },
  grade: { tm: 1, toe: 0, exposure: 1.0, sat: 1.0, contrast: 1.0, lift: [0, 0, 0], gain: [1, 1, 1], vig: 0.2, vigCol: [0.3, 0.2, 0.24] } };
S.add(new THREE.HemisphereLight('#b8a8d8', '#8a7058', 1.6));
const key = new THREE.DirectionalLight('#ffd0a0', 3.0);   // a low warm sun from one side, 4096 shadow map, radius 10
// figures: light: () => ({ tintA: [1.0, 0.9, 0.8], tintB: [0.78, 0.76, 0.9], rimCol: [0.3, 0.18, 0.1], rimToward: sunDir * 50, rimK: 0.85 })
```

Low sun (morning or late afternoon), never noon: long shadows give the depth.

## 5. Backdrops and far layers

Far layers are flat or nearly flat cards, drawn in `bg` (behind everything) or added with `target: 'bg'`:

- sky: `skyDome(stops, { glow, glowDir, glowK })` (`lib/cliff.js`) or a gradient `canvasTex` card behind a window;
  `starField(n, radius, minEl, { seed, color })`; `moonMesh(r)`; `puffClouds(...)`.
- land: `flatMountains`, `mountainRange`, `mesaRange`, `farmHills`, `flatPineLine`, `townSkyline` - rings of a
  given radius around a centre, between two bearings.
- air: `hazeBand(parent, { centre, radius, a0, a1, y0, y1, color, alpha, feather })` between layers, so each
  farther layer is paler and bluer; `glowBand` for a horizon glow.

Rules: (1) Every far layer must extend past the frame on both sides for every camera of the set, or end behind
something; the engine reports `BACKDROP EDGE` when an end shows. `feather` (degrees) fades a haze band's ends.
(2) Two or three layers with haze between read as depth; one layer reads as a painted wall. (3) The join between
the ground and the first far layer is soft (a haze band or a low line of bushes), never a hard line.

## 6. Ground, floors, walls and facades

- Exterior ground: `facetGround({ xs, ys, h, mat, mats, seed, jit })` with `gradedAxis()` (fine cells near the stage,
  large far away); its `heightAt()` is the `groundAt` the feet and props use. Gentle relief only; set
  `scene.userData.groundAt` so the float check knows the ground.
- Paths and wear: `streetground.js` (`path`, `ruts`, `track`, `wornPatch`, `groundDecal` setts / slabs). No collision
  (`clip: false`).
- Floors: `boardFloor`, `tileFloor`, `rugMesh` (`lib/floors.js`). Rugs lead the eye to the figures.
- Walls: a `box` wall as `kind: 'shell'`, or `texWall` with `wallpaperTex('plaster' | 'stripe' | 'damask' | ...)`;
  `wainscot`, `rail`, `brickPatch`, `stains` for age. Windows are holes with a frame and a sky card behind.
- Facades (town streets): `facadeHouse(seed, spec)`, `variedRow(...)`, `placeFacade(...)` in `lib/facades.js`
  (brick, stone, stucco, half-timber, clapboard; many roof kinds). They work for most European / American towns
  1700-1920.

## 7. Living things

Every set has 2-3 things that move all the time, quietly, on twos:

- flame (`shapedFlames`), a slow breath of the lamp's light (smooth sine, a few percent - never a random flicker)
  and a slow sway of a hanging lamp, candle glow;
- smoke, steam, dust (`dustTrail`) - from a chimney, a kettle, a kiln, a horse's hooves;
- motes, embers, fireflies, sparks (`glowPoints`), always masked with `faceMask(camera)`;
- birds (`birds2D`, `ravens2D`), a hen, a cat or a dog as a 2D card;
- cloth: flags (`clothFlag`), laundry (`laundryLine`), curtains;
- water: a slow ripple decal, a dripping tap (a glowPoint falling).

Animals are always 2D (the rig's horse, deer, hen; `birds2D`). Never a 3D animal; never a big animal right behind a
face in a close-up.

## 8. Checklist for a new set

- [ ] `build()` returns `groundAt`, `light`, `blob`, `update`; `patchShaders` and `pipeOpt` at the top.
- [ ] Every prop named; contacts declared with `restsOn` / `group`; walls and floors `shell` or `clip: false`.
- [ ] The key light is a visible practical (or the sun), casts shadows, has layer 1 enabled on its shadow camera.
- [ ] The figures' `light()` is warm toward the key and cooler away, with a rim.
- [ ] 2-3 living things, all on twos, particles masked from faces.
- [ ] No backdrop end in any shot's frame; ground-to-backdrop join soft.
- [ ] All text written with `textOnFace` or `text3D` (fits its board), each with a `style` that fits its support; pictures on walls drawn with `puppetPicture`.
- [ ] Every object identifiable and visibly supported (no dark plinth on a dark wall, no unexplained ornament).
- [ ] `lpv.mjs check` clean for every shot of the set (static and sweep); a still of each shot reviewed.
