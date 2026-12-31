# Calls of the flat tool (scripts/toon.py)
Method first: references/code-made-channels.md, then references/drawn-animation.md, 6. This page is the list of words. The tool brings no style: `look.json` is grey and even until you write what you measured, and a person is a list of measures that you fill in. All words below are possibilities, not advice.

A film folder: `look.json`, `cast/*.js` (people), `sets/*.js` (places), `shots/*.js`, `film.js`. Read `assets/toon/examples/` once (a line, a walk, a light, in grey), then start from empty files: `toon.py new DIR --empty`.

## A person, `TOON.cast.add('name', { ... })`, in cm
| word | says | values |
|---|---|---|
| `style` | how the body is bounded | `'ink'` a line round every part · `'flat'` colour without a line |
| `h`, `child` | height; proportions of a child | 175; `true` = larger head |
| `build` | against 1 | `w` shoulders, `belly`, `hip`, `torso`, `legs` (length), `limb` (thickness), `neck` (length), `neckW` (width in cm, 5), `slope`, `stoop` |
| `head` | outline and size against 1 | `shape`: block, egg, round, long, pear, wedge, heart, lantern, `w`, `h`. How many heads high: `head.h` |
| `eyes`, `brow`, `nose` | against 1 | `eyes` size, gap, y (up or down, -.2 to .2) · `brow` w, l, colour, bush · `nose` type long, button, hook, potato, sharp; size; colour |
| `mouthY`, `mouthX`, `cheek`, `wrinkle`, `freckles`, `mole`, `glasses: '#..'` | small things in the face | |
| `skin`, `line`, `lw`, `rim`, `shadeTo` | skin; this person's own line colour and width; edge of light (`false` = none); colour the darker tones go to | |
| `hair` | `type` bald, short, long, bob, bun, braids, curls, mop, tonsure; `colour`, `size`, `back` | |
| `beard`, `hat` | `beard.type` stubble, goatee, point, long, tache · `hat.type` cap, straw, bucket, crown, hood, scarf, veil, coif, skull, baker, kettle, mail; `colour` | |
| `wear` | `top` {type hoodie or none, colour, hem (cm below the hip, 60+ = a dress or coat), front buttons, open or lace, belt, bands, stripes, patch, badge, flare} · `sleeve` {w} · `legs` {colour, w} · `shoes` {type trainer or bare, colour} · `apron`, `cloak`, `collar`, `hood`, `back: (K, q) => {}` | |
| `headExtra: (K, q) => {}` | anything of your own drawn on the head | q = hw, hh, turn t, ink ... |

A body this maker cannot build (blob, animal of your own, letter with legs): draw it yourself with `S.card` and `K.shape`, moving parts as functions of `t`; the acting curves are free to use (`TOON.ease`, `TOON.key`). For a whole cast of such bodies put your own maker before the tool's, then `S.actor` works with your names: `const was = TOON.actor; TOON.actor = (name, st) => MINE[name] ? { draw: K => {}, bounds: [x0, y0, x1, y1], points: { head: [x, y] } } : was(name, st)`. Ready animals: `TOON.cast.add('x', { beast: 'dog'|'horse'|'hen'|'rat'|'goose', colour, spot, size })`.

## Acting, `const go = TOON.act('name', [ ... ], { twos })`, then `S.actor('name', [x0 + st.x, z], st = go(t))`
A score, sorted by time; one line may hold several words:
- `do: 'POSE'` with `o: {}`, `dur`: stand front back hip hips sit stool lean leanover bow kneel crouch lie cross present offer point count think shrug beg cheer salute scratch facepalm drink wave stomp carry push pull stocks scythe fall land tpose
- `do: 'walk' | 'run' | 'sneak', to: x` (cm, `speed`, `then: 'pose'`, `back: true`) · `do: 'jump', h, to` · `do: 'thrown', to, h, spin`
- `ex:` a face: names in `TOON.faces` (neutral pleased smug doubtful shocked scared angry tired sad thinking laughing disgusted proud embarrassed bored grin sly asleep determined pain)
- `turn: -1..1`, `look: [x, y]` or `null`, `arms: { L|R: { to: [x, y], hand } | null }`, `hold: { L|R|both: { draw: K => {} } | null }`, `say: seconds`, `blink: true`, `lean`, `tilt`
- hands: names in `TOON.hands` (open wave flat rest point fist thumb thin thick hold hip pinch)
- by itself: pull back, a little too far, settling, head before body, blinks, breath. `twos`: 12 = a new pose twelve times a second (default), `false` = on every picture. **Measure which one theirs is.**
- L and R are sides of the SCREEN. The points of a drawn person: `TOON.actor(name, st).points` (head, handL, handR, feet, mouth, eyes).

## A place, `S` (cm, x right, y up, z away, floor 0)
`S.camera({ x, y, z, look: [x,y,z], fov, roll })` · `S.sky({ top, bottom, mid, horizon, streak, drift })` · `S.floor({ fill, marks: 'dashes'|'cobbles'|'boards'|'tiles'|K => {}, x0, x1, z0, z1, name })` · `S.face([[x,y,z] x 4], { fill, tex: (K, w, h) => {}, shade, light, name })` a wall (corners as the camera sees them: top left, top right, bottom right, bottom left; seen from behind it is not drawn, `both: true` draws it anyway) · `S.box([x,y,z], [w,h,d], { all, front, top, left, right })` · `S.card(name, [x,y,z], (K, t) => {}, { bounds, still })` a drawing that stands there · `S.decal(name, [x,z], K => {})` lies on the ground · `S.wire([[..],[..]], { sag })` · `S.shadow([x,z], w)` · `S.actor(name, [x,z] | [x,y,z], st, { scale, shadow })` · `S.over(K => {})` screen pixels · `S.at(x,y,z)` → `{X, Y, s, d}`
Light, only if theirs has it: `S.light(place, radius, colour, share)` · `S.beam(points, colour, share)` · `S.night(colour, share, lamps, { glow })` (glow = the colour of the lamps, else `glow` of the look) · `S.air(z, colour, share)`.
Give everything a `name`; what depends on `t` needs `still: false`.

What lies in front: things are painted from far to near by their place on the ground (x, z), `decal` and `floor` before everything, `over` after everything; at the same place the later call is in front; `lift: 5` brings a card 5 cm nearer without moving it, `sort` sets the order by hand.
What a still card keeps: its picture is made once, so nothing in it may depend on `t`. Its size is measured from its ink; larger than 24 m (a map, a far mountain): give `bounds: [x0, y0, x1, y1]` in cm, or it is cut off.
**A real map**: never draw a coast by heart. `python "$S"/../assets/pack_starter/shelf/sh_map.py mercator,-10,60,40 hero=ISL,GBR land= --js sets/coast.js` writes the true outlines (public domain) as paths: `K.shape(TOON.map.coast.hero, { fill: '..' })`, zero = the point you gave. Good up to about 60 px a degree.

## Ink, `K` (y down)
`K.shape(points | 'svg path', { fill, line: false | '#..', w, smooth, shade, light, hatch, rim, inside: K => {}, seed })` · `K.stroke(points, { w | cm, colour, taper, smooth, seed })` · `K.rect(x, y, w, h, o)` · `K.ellipse(x, y, rx, ry, o)` · `K.group({ x, y, rot, sx, sy }, K => {})` · `K.clip(points, K => {})` · `K.text('..', x, y, { size, font: 'sign'|'hand'|'old', colour, align, fit: width })` · `K.marks`. `w` is a weight: 1 = the outline of the look, .5 = a detail. A line is as thick on the screen near and far, whatever the scale (`cm: 3` gives a true width instead). Moving shapes need a `seed`, or their line jumps. `hatch` is off while `look.hatch` is false.
Times: `TOON.shot({ id, dur, cut, draw(S, t, u) })`, `TOON.word('s03', 'word')`, `TOON.ease.in|out|io|back|antic|settle`, `TOON.key(t, [[t0, v0], [t1, v1, 'io']])`, `TOON.lerp`, `TOON.rnd(seed)`.
