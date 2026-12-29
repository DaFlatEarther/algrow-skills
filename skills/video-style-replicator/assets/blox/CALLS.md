# Every call of the engine with real light (`scripts/blox.py`), one line each
1 unit = 1 m, y up, floor y = 0, 30 pictures a second, 1920 x 1080. Everybody and everything is built looking to +z, standing on y = 0; the LEFT hand is at +x. `ry`: 0 = looks to +z, PI/2 = to +x.
**Everything is a function of t**: no clocks, no Math.random (`G.rnd(seed)`), nothing kept from one picture to the next. `draw` runs for every sub-picture, a little before and after t: that is the motion blur.

## The folder of a film
`shots/*.js` plain scripts, read in the order of their names, one common space: wrap a shot's own constants in `{ }` | `people/*.js`, `sets/*.js` ES modules, they may `import .. from '@blox/people/person.js'`; the engine's own person, effects and two example places are always there | `film.json` { people: [more files or folders], sets: [..] }, "@name" = next to this file | `tex/NAME/color.jpg` (+ `tex/index.json` { "NAME": { "color": "color.jpg", "size": 1.5 } }) your own textures | `times.json` { "s01": [begin, end] } in seconds of the film | `sound/words.json` [{ w, t0, t1 }]

## A shot
`SHOTS.push({ id, set, opts, time, look, cam, draw(S, t, u), samples, cut, fade, words, shutter })`   t = seconds since its begin, u = 0..1
- `set` name of the place, `opts` its numbers | `time` a look of the place ('day') | `look` { changes over it } or `(t, u) => ({..})` | `dur` seconds, only without times.json
- `cut: { type: 'whip' | 'match' }` how it goes into the next one (default hard) | `fade: t => 0..1` | `samples` 1.5 = half as many sub-pictures more, for this shot alone | `shutter` .5 = half a picture of motion blur | `words(S, t, u)` drawn last
- In draw: `S.actor(name, [x,y,z] | 'place', state, { ry, rot, scale, id, opts, on: node })` -> the actor; `.at('hips' | [x,y,z])` = that point in the room. The same name twice needs `id`
- `S.place('seat')` a place of the set | `S.at([x,y,z])` -> { X, Y, d } pixels | `S.part('door')` a moving part of the set | `S.mesh('name', (THREE, G) => mesh)` something made once | `S.ease(t, start, dur)` 0..1 soft | `S.over((K, ctx) => {})` a flat layer 1920 x 1080 | `S.look` | `S.time` seconds of the film
- `TOON.over = S => {..}` once for the whole film

## Camera: `cam: { p, l, fov, ap, focus, roll }` or the name of a camera of the set
p place, l what it looks at, fov 28 (long lens) .. 60 (wide), ap opening in m (.003 all sharp .. .02 soft background), focus a point or a distance (default: l)
`CAM.push(k, { to: .9, slide: [x,y,z] })` nearer over the shot | `CAM.move(a, b, { at, dur, drift })` | `CAM.path([[t, k], ..])` | `CAM.follow(k, t => [x,y,z], { lag })` travels with somebody | `CAM.whip(a, b, { at, dur })` | `CAM.shake(cam, { at, amp, dur })` | `CAM.still(k)`

## Light: a look = changes over DAY (src/world.js). Never add a light of three.js
- `sun: { dir, color, power, size }` size in degrees: .5 hard edge, 3 soft edge; dir = towards the sun
- `sky: { top, mid, low, ground, power, light, glow, glowK, disc, stars, moon, clouds: { k, cover, size, color, shade, speed } }` | `fill: { up, down, k }` weak light from everywhere: how dark a shadow is
- `lamps: [..]` at most 8 with shadow, 2 to 4 good ones are better. `{ p, color, power, size }` all round | `{ p, dir, angle, soft }` a cone | `{ p, dir, area: [w,h] }` a window or a soft box | `{ .., shadow: false, range }` a small cheap helper. power 1 at 1 m = a white wall is just white
- `kick: { dir, color, power }` rim light on people, seen from the camera (x right, y up, z to the camera) | `gi: { r, k, bounce, window: { c, r } }` light from lit things to others; window = the hole through which the sun enters a room
- `air: { density, color, height, base, sun, lamps, shaft, max }` haze and light shafts (sun .1 = just visible) | `expo` | `tone` | `bloom, bloomFrom` | `sat, contrast, warm, tint, lift` (colour of black) | `vig, grain` | `wet` 0..1
- What glows is a mesh of its own near the lamp: `G.flat('#ffcf8a', { glow: 8 })`, `mesh.userData.noShadow = true`

## Materials
`G.mat(colour, {..})` sets, things | `G.fig` people and what they hold (adds the kick) | `G.skin(colour)` | `G.flat(colour, { glow })` no light on it
- `tex: 'NAME'` (list: tex/index.json) laid on in metres, no UVs | `tint: 'grey'` only its pattern, the mean colour is yours | `size` metres a tile | `bump` | `texK` strength of its colour pattern | `turn: true` | `shift: [x,y]`
- `rough` 0..1, `metal`, `clear` varnish + `clearRough`, `sheen` cloth, `aniso` hair, `sss` + `sssColor` skin, wax, `thin` leaves, paper
- `map: G.paint(w, h, (ctx, w, h) => {})`, `normalMap: G.bumps(canvas, 2)`, `roughMap`, `glowMap`, `alphaTest`, `alpha`, `side: 'double'`, `vertexColors`, `flat: true`, `mirror: true` (the set returns `mirror: y`)
- GLSL: `frag: 'base *= ..; rough = ..;'` (P room, O3 object, normal, vno, fbm, uT), `vert`, `vertW`, `pars`, `uni`

## Shapes
`G.box(w,h,d,r,mat,[x,y,z],ry)` stands on y, r = round edge (never 0 near the camera) | `G.cyl(r0,r1,h,mat,p)` | `G.lathe([[r,y],..],mat,p)` | `G.tube(pts,r,mat)` | `G.plane(w,h,mat,p,r)` | `G.mesh(geometry,mat,p,r)` | `G.many(geometry,mat,[{ p, r, s, c }])` thousands of one thing | `G.noise`, `G.fbm`, `G.rnd(seed)`, `G.merge`, `G.weld`, `G.lin`, `G.THREE`
`sets/kit.js`: `wallPaint(G, { low, high, line, at, wear })` two-colour wall, worn where people touch it | `plate(outline, [holes], depth, mat)` a wall with real holes | `unseen(G, w, h, d, p)` the missing front of a room: keeps light out, is not in the picture | `pipe`, `steel`, `glaze`, `iron`, `fabric`, `cloth`, `sheet` hanging or lying cloth, `sign`, `cageLamp`, `dust`, `lots`, `fuse`
`sets/plants.js`: `tree(G, seed, { trunk, r, limbs, crown, size, twigs, per, leaf, c })`, `pieces(G)` blade tuft leaf, `mats(G)`, `inst(G, piece, material, [{ m: put(x,y,z,ry,rx,rz,s), c }])`

## A place (sets/NAME.js)
`export const name; export function build(G, opts) { return { group, inside: true (rooms), parts: { door }, places: { seat: [x,y,z] }, cams: { wide: {..} }, bounds: { c, r }, looks: { day: {..}, night: {..} }, mirror, update(t, { S, look }) {} }; }`
Ready as examples, all from numbers: `room` { w, d, h, wall, ceil, floor, wood, window, table, seat, shelf, lamp, pipe, rug, clutter, front } and `outside` { ground, grass, path, wall, trees, leaves, hills, stones } (DEF at the top of each file)
What never moves is joined by itself; what moves goes into `parts` or gets `userData.move = true`. At most 1.5 million triangles and 60 materials a place.

## A body: `S.actor('person', place, state, { ry, id, opts })`, or a file people/NAME.js for everybody seen twice (people/person.js, top)
- `size` in m: legH legW legD footH footL | torW torH torD | armW armD armL | head (scale; 1 = .30 wide, .295 high) | belly | `tall` scales all | `round` edge of the blocks in m: .01 hard .. .03 soft .. .12 a pill
- `skin`, `face` { iris, lid, eye: { x, y, w, h, iris, pupil }, mouth: { y, k }, brow, freckles, wrinkles, bags, blush, lips, nose, ear }, `skull` { R, h, n (2 round .. 6 cube), rt, rb, w, d, jaw } (all: people/head.js)
- `hair` { style: sides slick part flat curls long bun beard locks, color | tones, seed } or a list (hair + beard); `locks` = your own strands from numbers (people/hair.js) | `cap` { kind: 'peaked' | 'knitted' } | `glasses` { color, r }
- `wear` { top: { color, cloth, sleeve, hem, collar, inner, buttons, pockets, thread, open: { shirt, tie }, text }, legs: { color, cloth, long, stripe }, shoes: { color, sole, lace, boots }, belt, gloves, more(B, { W, C, skin }) }, cloth: cotton wool denim canvas leather knit
- state: `act` stand walk run sit crouch kneel lie crawl climb swim tread press fall | `seat` height | `lean`, `turn`, `headTurn: [yaw left +, pitch down +, roll]`, `lookAt: [x,y,z]`, `slump`, `shrug`, `low`, `up`, `shake`, `talking`, `life`
- `armL`, `armR`, `arms`: a name (down stiff loose forward point pointUp up surrender wave hip behind cross chest chin hold carry offer show shrug hug salute fist torch clipboard back fly scared run knee) | `{ up, out, roll, bend }` degrees | `{ reach: [x,y,z], elbow: [out,up,front] }` the hand goes there | `{ on: node, p }` | 'knee' while sitting: the hands lie on the thighs of this body
- `face` { mood: calm bored smug shock angry happy sad scared focus, to, k, look: [x,y], lid, blink, brow, mouth, mouthTo, talk 0..1, say: 'A E I O U M F L S' }. **On the words**: `face: { mood: 'bored', ...say(S, 'ANNA') }`, last in the face; it reads `sound/words.json` (`who`), whispering = `say(S, 'ANNA', .5)`. Look at one `strip` of every shot in which somebody speaks
- `ACT.keys(t, [[0, stateA], [.8, stateB, { dur: .4, ease: 'act|snap|pop|soft|linear' }]], base)` goes from pose to pose with a small run-up and settling | `ACT.go(t, from, to, { t0, speed, legH, run })` -> { p, ry, st } a walk with whole steps, feet stay where they stand
- points for `.at()`: handL handR head eyes mouth top chest back hips shoulderL elbowL kneeL footL .. | a thing in the hand: `{ on: k.A.hands.R }`

## Things and small effects (fx/props.js)
`cup` { color, drink, edge } points top grip handle | `torch` { on } points lens grip + the lamp `PROPS.torchLamp(p, dir, { to, power, angle })` for `look` | from t (seconds since it began): `crumbs` { t, rate, until, drop }, `dust` { t, rate, burst, size, alpha }, `steam` { t, height, width, alpha }, `breath` { t, every }, `splash` { t, power }, `rings` { t, n, every }
Your own thing: `export const things = { name(G, opts) { return { group, pose(state) {}, points() { return { grip: [x,y,z] }; } }; } }`. pose sets everything it ever changes.

## Lines and words that stand in the room (fx/marks.js), for a film that explains
`const q = MARKS(S, { k, at, r, dim })` the picture steps back round a bright spot | `q.line(pts, { draw, arrow, dash, flow, hidden })` `q.outline(actor, { draw, fill })` `q.dot` `q.circle(c, r, n)` `q.fill(pts)` `q.label(p, 'text', { k, off, sub })` `q.text` `q.measure(a, b, { k, off, unit })` `q.angle(p, a, b)` `q.force(p, dir, length)` `q.wave(a, b)` `q.clock(p, { h })` `q.timer(p, { f })` | colours: `Object.assign(MARKS.INK, { main, force, text })`
Captions: `TOON.over = S => S.over((K, c) => captions(S, K, c))`, look: `Object.assign(captions.config, { size, y, max, color, edge, weight })`, a shot may say `capY`, `capX`, `caps: false`
