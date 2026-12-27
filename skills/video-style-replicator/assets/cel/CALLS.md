# Calls of the cel engine (scripts/cel.py)
Method first: references/code-made-channels.md, then references/cel-animation.md. This page is only the list of calls. The tool brings no style: its colours are grey until you write `look.json` from what you measured, and its one body is grey until you describe your people.
`cel.py new DIR` makes a film folder that runs; what lies in it are examples of techniques, to be deleted. Contents: units, look.json, materials, places, things, shots, good to know, hands, sky and print, people, effects.

## look.json, what the measurements go into
`ink` colour of the outline · `line.k` its width beside the tool's own rule (1; measure theirs in % of the picture height, look at a still, change) · `day` = the light every place starts from: `{ shade: what a colour is multiplied with in the shadow, rim, rimW, rimK (0 = no light band), bg, haze, bloom, vig, sun }` · `fonts`, `fontFiles` · `measured: true` once it is yours (the check stops a film whose look is still the neutral one). A place lays its own `looks` over it.

## Units, axes
1 unit = 1 m, y up, floor y = 0, the camera looks roughly along -z. **Everybody (people, animals, things) is built looking towards +z, standing on y = 0 at x = z = 0; his LEFT hand is at +x.** `ry` turns: 0 = looks at a camera that stands at +z, PI/2 = looks to +x (screen right), PI = back to us. 30 pictures a second. Everything is a function of t: no clocks, no `Math.random` (use `G.rnd(seed)`), nothing kept from one picture to the next (`draw` is called several times per picture, at times a little before and after t, that makes the motion blur).

## Colours and materials: one factory for sets, people and fx (`G`, handed to every build)
Colours on screen are exactly the ones you write (no tone curve, no lights of three.js, no PBR). Never `MeshStandardMaterial` and the like; never add a light.
```js
G.cel('#c99a63', {...})      // SETS: two flat tones, thin inner lines in a darker tone of its own colour, no thick outline
G.fig('#dd4a2c', {...})      // PEOPLE, HELD THINGS: the same, plus the thick dark outline (hull) and the light band (`rim`) on the sun side
G.flat('#4aa3e8', {...})     // no light at all: sky, painted clouds, chalk, glints. glow: 2 = blooms. alpha: .5 = see-through. map: texture
```
Options of cel / fig (all optional; same colour + same options = same material by itself, so call it freely):
- `shade:'#8a4a6b'` own shadow colour (default: colour x `shade` of the look; measure and set it for skins, dark cloth, stone)
- `map: texture` (`G.paint(w,h,(ctx,w,h)=>{},{repeat:[2,2]})`), `mapShade: texture` own picture for the shadow side, `alphaTest:.5` (cut out by the alpha of the map), `vertexColors:true` (geometry attribute `color`, multiplies), instanced colours work
- `edge: .1` where the light side ends: -1..1 = dot of normal and sun (higher = more shadow). `wobble: .1` makes that edge brushy
- `third:{ at:.55, color:'#fff6df' }` third tone where the light falls straight (hair shine, metal) or `at:-.5` a deeper core of the shadow
- `mottle: .06` soft brush patches in the colour (sets: .04 to .1, `mottleSize: .6` m), `foot:{h:.6, k:.25, color}` darker towards the floor y = 0
- `line: 1` width of the thick outline as a factor of the rule below (0 = none), `lineColor:'#1b1030'`, `inner: 1` strength of the thin inner lines 0..1, `rim: 1` strength of the light band 0..1
- `side:'double'`, `alpha`, `noShadow:true` (throws none), `noReceive:true` (no thrown shadow on it, e.g. a face), `noHaze:true`, `dimK: 1` (0 = stays bright when the scene is dimmed for the chalk)
- hooks in GLSL: `vert:'transformed.x += ...'` (object space, after skinning, before instancing), `vertW:'w.x += ...'` (`vec3 w` = position in the ROOM after instancing: wind, shock ring; you have `vec3 w0` = place of the instance, `transformed`, `uv`), `frag:'base = ...'` (you may change `vec3 base, dark; float lit` = 0 or 1; you have `vec3 vW` room, `vec3 vO` object, `vec3 N`, `vec2 vUv`), `pars:'varying float vX;'`, `uni:{ uRing:{value:0} }` (your own uniforms, change `.value` in pose / update), always there: `uT` (seconds of the film). vert and vertW also bend the thrown shadow, the depth, the outline and the lines.
- on the mesh: `mesh.userData.noLine = true` (no thin line, no outline: sky, clouds, grass, rain), `mesh.userData.line = 2` (outline factor for this mesh), `userData.noShadow`, `userData.move` (never joined)
**Own `THREE.ShaderMaterial`** (unlit sky, clouds, hills, rain): allowed. Write `gl_FragColor` = the sRGB numbers of the hex as written, nothing else; the engine adds dimming, ink picture and its second output by itself, no lines on them, depth counts for the focus blur, transparent ones come last. `THREE.MeshBasicMaterial` works too.
**The outline** is made by the engine for every mesh with `G.fig`: width in pixels of the final picture = `line.k` x `5.2 * (s/470)^.78` (below 470: ^.6), at least 1.6, s = pixels per metre there (whole figure 5, close face 12). Big things need more: `line` about size in m / 1.7, else their line looks thin beside a man's. Needs CLOSED meshes (a leaf, a cloth = a thin solid, not one plane); hard corners are fine; indexed geometry with shared points is best. **Thin inner lines** come by themselves where two meshes meet, at a hard edge (> 35 degrees), at a depth step. Folds, collar bones, knuckles: thin dark geometry or painted in the `map`.
Helpers: `G.mesh(geo,mat,[x,y,z],[rx,ry,rz])`, `G.box(w,h,d,r,mat,[x,y,z])` rounded box standing on y, `G.cyl(r0 below,r1 above,h,mat,[x,y,z])`, `G.plane`, `G.lathe([[r,y],..],mat,p)`, `G.paint(w,h,fn,{repeat})` texture, `G.rnd(seed)`, `G.noise(x,y,z)` smooth -1..1, `G.THREE`.

## A set of your own - ES module, `import * as THREE from 'three'`
```js
export const name = 'terrace';
export function build(G, opts) {
  const group = new THREE.Group();         // as many small meshes as you like: what never moves is joined by the engine; every small mesh keeps its own thin line
  return { group,
    parts:  { door, cart },                // things a shot may move: S.part('door').rotation.y = 1 (back in place for the next picture). Never joined
    places: { push:[x,y,z], porch:[..] },  // S.place('push')
    cams:   { wide:{p:[x,y,z], l:[x,y,z], fov:32} },
    bounds: { c:[0,2,0], r:14 },           // ball that holds what throws and gets shadows; outside of it: simply lit. Also per look or per shot: look.bounds. Near the focus the shadow is sharp by itself (second, small shadow picture)
    looks:  { morning: {...}, sunset:{...} },
    update(t, { S, look, time, mix, T }) {} };   // every picture before the shadows; look = the mixed numbers, T = seconds of the film; optional, function of T only
}
```
The camera sees from .05 m to 4000 m.
**A look** (data; every shot can lay changes over it: `look:{...}` or `look:(t,u)=>({...})`; own blocks like `town:{...}` that your set reads are kept and mixed like the rest: numbers, '#hex', lists of numbers; between two looks: `time: t => ['rain','snow', k]`):
```js
{ sun:{ dir:[.6,.7,.4], color:'#fffdf2' },      // dir = TOWARDS the sun. colour multiplies the light tone
  shade:'#a0a0a0',                              // what the light colour is multiplied with in the shadow. Grey is only the start: measure the reference, a shadow nearly always has a colour
  rim:'#fff1c9', rimK:1, bg:'#3d92e0',
  haze:{ color:'#cfe6fb', from:20, to:900, max:.6 },   // far things go towards this colour (metres from the camera)
  dapple:{ k:0, size:9, speed:.6 },             // shadows of clouds that travel over everything
  rays:{ k:.0, at:[1500,-200], color:'#fff6d8', n:7 },  // light shafts from that point of the picture (px, may be outside)
  bloom:.2, sat:1, contrast:0, warm:0, vig:.08, expo:1,
  ink:{ k:0, at:[960,540], rays:1, seed:1 },    // k 1 = the two-colour picture of a hit
  dim:{ k:0, color:'#2a1830', people:.35 } }    // k 0..1 = scene goes dark for the chalk; people = how much of it the figures get
```

## A person or thing of your own - ES module
```js
export const things = {
  hero(G, opts) {                          // made once per name + id + opts
    const group = new THREE.Group();       // SkinnedMesh with its Skeleton inside the group is fine: outline, rim, shadow follow the bones
    return { group,
      pose(st, S, o) { },                  // sets bones, morphs, positions, visible from st ONLY (called for every sub-picture; must set everything it ever changes)
      points() { return { head:[x,y,z], handR:[..] }; },   // in the space of the group; A = S.actor(...) gives A.at('head') in the room
      bones: { handR, head } };            // Object3D other things can be hung on
  },
  loaf(G, opts) { ... },
};
window.HERO = { act(score) {...} };        // what shots need besides (scores, poses): put it on window under your name
```
`import body from './body.json'` and `import bin from './body.bin'` (gives a Uint8Array) work.

## Shots (`shots/A_name.js`, plain script, as many shots in a file as you like)
```js
(() => { const go = HERO.act([...]);       // made once, outside of draw
SHOTS.push({ id:'s05', set:'terrace', opts:{}, time:'morning', cut:'cut' | {type:'match', at:[X,Y], to:[X,Y], dur:.4} | {type:'whip', dir:'l', dur:.4},
  cam: CAM.push({ p:[0,1.2,3], l:[0,1,0], fov:30, focus:'l', ap:.012 }, { to:.94 }),     // or any function (t,u,S) => ({p, l, fov, focus, ap, roll})
  shutter: .5,                             // 0 = no motion blur, .5 = normal, 1 = strong
  look: (t,u) => ({ ink:{ k: t < .1 ? 1 : 0, at:[900,500] } }),
  draw(S, t, u) {                          // t = seconds since the shot began, u = 0..1, S.time = seconds of the film
    const H = S.actor('hero', [x,0,z], go(t), { ry:.4, scale:1, id:'', opts:{age:8} });
    S.actor('loaf', [0,.1,0], {}, { on:H.bones.handR });              // hung on a bone: place and rot are local
    S.part('door').rotation.y = 1;  const p = H.at('head');           // [x,y,z] in the room
  }, words(S,t) { S.over((K, ctx) => { }); } });                      // 1920x1080 pixels over everything
})();
```
- `S.actor(name, [x,y,z] | 'place', state, { ry, rot:[x,y,z], scale: 1 | [x,y,z], id, opts, on })` = every thing of the film. Not called in a picture = not there.
- `S.mesh('name', (THREE,G) => new Object3D)` made once, set its position each time. `S.part`, `S.place`, `S.at([x,y,z]) -> {X,Y,d,px}` (screen point, distance, pixels per m), `S.ease(t, from, dur)` 0..1 soft, `S.time`, `S.over`.
- Cameras: `CAM.still(k)`, `CAM.push(k,{to:.94, slide})`, `CAM.move(k0,k1,{at,dur})`, `CAM.path([[t,k],...])`, `CAM.follow(k,t=>[x,y,z],{lag})`, `CAM.whip(k0,k1,{at,dur})`, `CAM.shake(cam,{at,amp,dur})`, `CAM.with(cam,{..})`; `k` = the name of a camera of the set or `{p,l,fov,focus,ap,roll}`. `focus:'l'` = sharp at the point looked at, a number = metres, `[x,y,z]` = sharp there; `ap` = lens opening in m (0 all sharp, .02 soft background, .06 strong, close faces and hands .03 to .08).
- Times come from `times.json`; a shot has no `dur` then. A missing or broken shot is a grey card with its name and message: it never stops the others.

## Good to know
- A thing that does not exist stands there as a grey dummy, a broken shot is a grey card with its message, a broken module is named and left out: nothing stops the others.
- A folder in film.json loads every `*.js` in it that exports `build`, `things` or `make`; helper files come by import. `"@people/cast.js"` = next to the engine (assets/cel), any other path = from the film folder.
- `pars` goes into the vertex AND the fragment shader (`#ifdef IN_VERT`, `#ifdef IN_FRAG`). `vno(vec3)` (smooth noise 0..1) and `h31(vec3)` (hash) are there in both. GLSL ES 3: `cast sample filter input output` are reserved words.
- `mesh.userData.gid = 7` on several meshes = no thin line between them (a shirt and its sleeves). `gid` as a float attribute = the same for merged pieces. `shade` attribute + `shadeColors:true` = shadow colour per point. `lineK` attribute 0..1 = outline width per point.
- Close faces: put the camera's `l` on the FRONT of the face, not into the middle of the head, else eyes and nose are out of focus. `ap` .02 to .03 is a lot at 1.5 m.
- Outline width goes with the width of the HEAD on screen (3.2 %). A person of your own with an unusual head returns `lineScale`.
- A fast camera is filled between its sub-pictures; very fast THINGS may ask for more: `samples: 2` on the shot. `CAM.shake` is sharp in every picture (small shutter); a camera function may return its own `shutter`.
- A material that changes while the film runs (`m.set({color, alpha, glow})`) is made with `fresh:true`. Lines where a thing touches the ground come only from figures with `line` >= .95 (`contact:true|false` decides it by hand).
- Memory: the last 2 sets and the people of the last 5 shots stay loaded (`window.KEEP_SETS`, `window.KEEP_SHOTS`), the rest is made again when it comes back.
- Two-colour picture for one moment (only if the reference has such a thing): `look.ink:{k:1, dark:true|false, at:[X,Y] middle of the rays, seed, rays}`; a hero with the material option `ink:'light'` is pale with a dark line, everybody else dark with a pale line.

## HANDS for everybody, `@people/hands.js`
```js
import { makeHand, hangHands, HANDS } from '@cel/people/hands.js';
const h = makeHand(G, { side:'L'|'R', size:.17 (metres wrist to tip of the middle finger), skin:'#c98b62', shade:'#8d5067', nail:'#e8b49a' | false, lines:true | false, fat:0 (-.5 bony .. 1 chubby), gid, mat:{} });
h.group                       // Object3D. ORIGIN = THE WRIST, fingers point to +y, the PALM looks to +z, the thumb of a left hand to -x, of a right hand to +x. Hang it on any bone, turn it as you like
h.pose('wave')  h.pose({ ...HANDS.fist, tIn:20 })  h.pose([['rest',.4],['fist',.6]])      // name, numbers, or a mix. Call it in every pose()
h.palm  h.grip  h.tips.thumb|idx|mid|rng|lit      // Object3Ds to hang things on: palm = middle of the palm (its +z = where the palm looks), grip = middle of a closed fist (its x = along a pole that is held)
// a body of your own: make it WITHOUT hands (the forearm ends at the wrist with radius .14 x size, bones handL and handR), then
const H = hangHands(G, R, { size, skin, shade, nail, lines, fat });   // both hands on the bones handL, handR; R.solve(P) poses them from the pose numbers (hand:'fist' in arm(), or numbers)
```
Hands: `rest open flat wave five (palm to the camera, high five) spread fist thumb (thumb up) point grip (round a pole, 3 cm) cable (thin things) hold (cup, bowl) pinch fork pocket stop print (child's five fingers)`. Numbers (degrees): `idx1..3 mid1..3 rng1..3 lit1..3` bend of the three joints, `spread`, `cup` (hollow palm), `tOut` thumb away in the plane of the palm, `tIn` thumb in front of the palm, `t1..t3` bend of the thumb.

## Painted sky, wet ground, rim, print
- **Painted sky**: a look with `sky:{...}` gets a dome of brush strokes by itself (or put `G.brushSky()` into the set). `sky:{ tones:[ground, darker, light, lightest], low:'#horizon', lowH:.22, dir:[x,y,z] (centre of the strokes), radial:1 (rays out of dir) | 0 (wind, level strokes), swirl:0..3 (whirl round dir), len, fine, amount, seed, flow (moves, .02 = slow), dry, sun:{dir,r:.09,color,glow}, stars:0..1, top, topK, flash:0..1, flashColor }`. A set brings no own sky then.
- **Wet ground**: material option `wet:0..1` on level ground (`G.cel('#7d8fae', {wet:.7})`): 1 = one mirror, .7 = big puddles and damp stone between, .3 = damp with few puddles. Mirrors what is in the picture, drawn out into streaks. `look.wet` 0..1 multiplies all (0 = dry day), `look.wetColor` = where nothing can be mirrored.
- **Rim**: `look.rimW` = width of the light band inside the outline (1 = as before, 2 to 3 for a hot or gold scene), `look.rim` its colour.
- **Print**: `look.print:{k:1, a:'#1c2347', b:'#ef5a3c', paper:'#f3e4c6', cell:12, angle:.5, frame:60, off:[4,-3], seed}` = two-ink woodcut of the whole picture; warm red things take ink b.
Hands: 25 000 triangles at the default level, `level:'lo'` = 6 000 (hands smaller than about 200 px). The skin of a hand never receives thrown shadows (clean two tones); `mat:{ noReceive:false, line:.8 }` changes that. The fore-arm of your body ends at the wrist with radius about .134 x size, a little flatter from palm to back (.8), and gets the same `gid` as the hand (`mesh.userData.gid = h.gid`): then there is no line at the wrist. `HANDS.xxx` can be mixed: `[['open',.5],['fist',.5]]`.

## A place, from an empty file
The engine brings no places but `meadow` (a grey test ground). `starter/sets/room.js` shows the smallest useful one. How full it must be is said by the reference: count the things in one of their wide pictures and make as many.
- `@cel/sets/kit.js` helps with big places: `import { Kit, mats, canvasTex, dab, mtx, grid, rng, hash, noise } from '@cel/sets/kit.js'`. `mats(make)` = a table of painted, tiling textures (plaster, wood, roof, cobble, ashlar, brick, mottle) in neutral tones that your colour multiplies; `Kit` joins hundreds of small pieces into few meshes; `canvasTex(w, h, draw)` = your own painted texture; `dab` = one stroke of a flat brush.
- Draw order of the work: ground, the two or three big masses, the light, one wide still beside theirs, and only then the small things.
- Give it cameras with names (`cams`) at several distances and heights: a film uses at least far, whole, half, face, thing.

## The people, `@people/cast.js`
```js
S.actor('NAME', [x,0,z], { t, ex:'dry', pose:'stand', look:[x,y] }, { ry, id, opts:{} })            // simple: a pose by name
const GO = CAST.act([ {t:0, pose:'wave', ex:'smile'}, {t:1.2, pose:'hips', ex:'dry', dur:.5}, {t:2, nod:1} ], { who:'NAME', say:{words, t0} });   // a score, made once outside draw
S.actor('NAME', [x,0,z], GO(t), { ry })                                                             // window.CAST = {act, POSES, EX, base, arm, pole, mixP, names, ...}
```
**Names**: only `plain`, one grey body. **Your people are descriptions you write**, one file per film, `people/NAME.js`:
```js
import { person } from '@cel/people/cast.js';
export const things = { NAME: person('NAME', { size:{ H:1.7, heads:6, fat:0, broad:0, belly:0, hips:0, child:0, long:0 },   // metres, how many heads high, 0..1
  face:{ skin, shade, hair, browCol, eye:{..}, nose:{..}, mouth:{..}, age, blush }, hair:{ style, col, shade, beard, hat }, wear:{ top:{ kind, col, shade }, bottom:{..}, shoes:{..}, tie, scarf, bib }, extra:{ glasses, earrings, backpack }, hold:{ R:'phone' } }) };
```
All words and their numbers stand in the first lines of `people/c_head.js` (DEF), `c_hair.js`, `c_wear.js`, `c_props.js`. A body the maker cannot build (animal, ball with legs, square person) is a thing of your own, see above. `prop` opts `{kind:'fork|toast|phone|cable|case|umbrella|scissors|cup|pack'}` = a thing by itself.
**State** (all may be left out): `t` · `ex` neutral calm dry half smile big laugh surprised shocked worried proud sad shut angry sip strain dazed (or `CAST.mixEx`) · `look:[x,y]` eyes -1..1 (x + = its own left) · `head:{yaw,pitch,roll}` degrees on top of the pose · `pose` + `o:{}` · `arm:{L|R:{p,f,n,el,hand}}` · `lean:{pitch,yaw,roll}` · `hands:{L:'thumb'}` finger shapes · `say:{words,t}` · `blink` true/false/0..1, `blinks:[seconds]` · `static` 0..1 (hair stands off) · `soot` 0..1 · `toast` 0..1 (0 white, .45 golden, .7 brown, 1 black) · `bite` 0..3 · `lit` 0..1 (phone) · `open` 0..1 (scissors) · `hide:true` or `{R:true}` = nothing in the hand · `cableTo:[x,y,z]` (in the space of the person) draws the wire from the cable end.
**Poses** `pose` {o}: `stand` {v:0 arms down |1 hand on the hip |2 hands folded |3 straight} · `sky` {v:0..2,k} · `fork` {up,tip:[x out,y,z]} · `forkrest` · `judge` · `sit` {seat} · `drive` {seat,wy,wz,r,lean,turn,side} · `ribbon` {open,y,z} · `arms` · `clap` {rate,high,seed} · `wave` {size:0 shy..1 big, side, hold:true with a phone or fork} · `cheer` {jump,rate,fist,seed} · `point` {at,side} · `hands` {gap = metres between two people, y, up:0..1, free:'L'|'R'} · `offer` {at,side} (hold: cable) · `hit` {k} · `stunned` · `whisper` {down,side} · `tug` {at:[x,y,z] sleeve, side, yaw} · `phone` · `up` · `cup` {k to the mouth} · `carry` · `hips` · `crossed` · `laugh` · `shrug`.
**Score events** `{t, ...}`: `pose,o,dur,ease` · `do:'walk'|'run', to:metres, speed, keep:true` (goes along its first direction, feet do not slide) · `do:'side', to:metres (+ own left), n:3, beat:.5` (three steps in time) · `do:'turn', to:degrees` · `look:[x,y,z] metres | {yaw,pitch} | null`, `eyes:[x,y]` · `ex` · `blink:true` · `nod:1` · `shake:1` · `hit:1` (jolt) · `static soot toast bite lit open` run to the new number in `dur`.
**Opts of everybody**: `hold:{R:'phone', L:['cup',{col}]}` (null = empty) · `size:{H,heads,fat,broad,belly}` · `face:{skin,shade,hair,eye,brow,nose,mouth,age}` · `hair:{style,col,shade}` · `wear:{top:{kind,col,..}, bottom, shoes, bib, tie}` · `extra` · `seed` (blinking). Everything given is laid over the person.
**Points**: `head eyes mouth face chest hips handL handR heldL heldR bread footL footR`.

- People breathe in step unless each gets its own time: `t: t + i * 1.37`.
- Sitting: `pose:'sit', o:{seat: height of the seat in metres}`; look at it from the side once, the back of the knees must touch the edge. Two people hand in hand: `gap` metres apart, `pose:'hands', o:{gap}`, the first `free:'R'`, the last `free:'L'`.
- Weak poses, look twice: `clap` reads as folded hands, `shrug` is small; `cheer`, `wave`, `laugh`, `hips` are safe. A pose you miss: write the numbers yourself (`CAST.base`, `CAST.arm`), see `c_pose.js`.

## Effects: `@fx` (bolt, cloud, water, fx)
```js
S.actor('bolt', [0,0,0], { a:[from], b:[to], k:1 (grown 0..1), seed (another number every 2 pictures), r:.05 m, px:5, kink:1, n:12, branch:6, via:[[..]], fade:0, colors:[core,mid,edge] })
S.actor('lighthand', palm, { open:1, seed, r:1, reach:0..1, wrist:[x,y,z], k }, { ry, rot, scale })      // a hand of light
S.actor('sparks', p, { seed, n:8, r:.4, len:.16, k:1 }, { id })                                          // small zigzags round a point
S.actor('cloud', p, { t, charge:0..1, dark:0..1, lean:[side,fwd], squash, puff, wag }, { scale, opts:{ kind:0..2 } })   // acts without a face; 2.6 m wide
S.actor('rain', [cx,0,cz], { t:S.time, k:1, wind:[.12,0] }, { opts:{ n:900, box:[14,8,14] } })           S.actor('rings', [cx,0,cz], { t:S.time, k }, { opts:{ n:70, r:[8,8] } })
S.actor('hangdrops', [cx,0,cz], { t }, { opts:{ n:160, box:[8,4,8] } })                                  // time stands still
S.actor('drops', p, { t, emit:(i,R)=>({ p, v, s:.03, b:0 }), g:9.8 }, { opts:{ n:60, color } })
S.actor('debris', p, { t, emit:(i,R)=>({ p:[0,1,0], v:[R.pm(1)*3,4,0], s:.05+.1*R(2), b:0, w:8 }) }, { opts:{ n:60, kind:'stone'|'sod' } })     // real curves, bounce, lie still
S.actor('dust', p, { t, emit:(i,R)=>({ p:[0,.2,0], v:[4,.5,0], s:.3, b:0, life:1.4 }) }, { opts:{ n:24, line:.55 } })                             // cartoon puffs, also smoke and steam
S.actor('strips', p, { path: FX.ring([0,0,0], r, { w:.12 }), n:26, alpha }, { opts:{ n:26, lie:true, color } })      FX.cracks([0,0,0], k, { r:3, w:.12 })      // ring of light, cracks in the ground
S.actor('glint', p, { k: FX.tw(t, 1.2, .3), s:.3 })      S.actor('burst', p, { k: FX.tw(t, 0, .35), r:3 })      S.actor('birds', [0,0,0], { t, emit:(i,R)=>({ p, v, s:1, f:5, b:0 }) }, { opts:{ n:13 } })
FX.slow(t, { k:.16, from:.1, to:1.2 })      // seconds since the hit -> slowed seconds, for everything that flies
```
`emit(i, R)`: numbers of piece i, `R(k)` its own fixed random 0..1, `R.pm(k)` -1..1; b = born at. Metres, seconds, places relative to the actor. Two clouds or swarms in one shot: each its own `id`.
