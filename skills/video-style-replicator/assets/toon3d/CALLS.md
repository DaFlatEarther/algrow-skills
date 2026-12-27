# The calls of toon3d.py: drawn people in 3D sets
Read section 9 of `references/drawn-animation.md` first. A folder = `film.json`, `look.json`, `sets/`, `cast/`, `shots/`, `times.json`. The people, the cat and the rooms named here are ready examples: a film draws its own.

## Units
1 three.js unit = 1 m, y up, floor y = 0, the camera looks roughly along -z. Drawings: cm, y down (up = negative), origin = floor between the feet. The stage converts.

## A set (`sets/NAME.js`) - ES module, `import * as THREE from 'three'`; materials from `./mats.js`
```js
export const name = 'flat';
export function build(G, opts) {            // runs once per opts; G = helpers below
  const group = new THREE.Group();
  // ... meshes. Everything that never moves is joined by material by the stage (fast): build with as many small meshes as you like,
  //     but SHARE the materials (30 to 60 per set, not one per mesh).
  return {
    group,
    shell: [ceiling, wallN, roof],          // meshes that block the SUN but not the soft light of the sky (ceiling, outer walls). Or mesh.userData.shell = true
    parts: { chair, door, lampShade },      // things a shot may move: Object3D, never joined. A shot does S.part('chair').rotation.y = 1; next picture they are back in place
    places: { bed:[x,y,z], doorIn:[x,0,z] },// named points for shots: where feet stand, table tops, seats
    cams: { wide:{p:[x,y,z], l:[x,y,z], fov:32}, bed:{...} },   // good cameras, tried out
    bounds: { c:[0,1.2,0], r:7 },           // ball that holds what the sun and the shadows must cover (small = sharp shadows). A look may have its own
    looks: {                                // the light by time of day. Data, no three.js lights of your own.
                                            // ALL i: 1 = a surface that faces this light shows exactly its own colour (the stage multiplies by pi). Sum in the sun about 1.6, in the shade .6
      morning: {
        sun:  { dir:[.6,.55,.35], color:'#ffe0ac', i:1.1, r:.02 },     // dir = TOWARDS the sun; r = softness of the edge
        sky:  { color:'#cfe0ff', i:.4 },                               // soft light from everywhere above, darkens corners by itself
        fill: { up:'#fff3e2', down:'#d9b48c', i:.45 },                  // light without shadow: up = on things that look up, down = bounce of the floor
        lamps:[ { name:'bed', pos:[x,y,z], at:[x,y,z], color:'#ffcf8a', i:1.5, angle:1.1, pen:.8, r:.05, shadow:true } ],   // spots, i = brightness at 1 m; S.lamp('bed', 0..1) in a shot
        figure:{ tint:'#ffffff', dark:'#6a5bb0', shade:.22, side:-1, rim:'#fff2d8', rimK:.25 },   // light on the drawn figures: tint multiplies, side = -1 light from the left, 1 from the right
        soft:[ { dir:[1,.3,.2], color:'#eaf3ff', i:.15 } ],            // light WITHOUT shadow from one side (the glow of a window wall): gives walls and furniture a bright and a dark side
        haze:{ color:'#f3e2c8', from:6, to:16, max:.5 }, fog:{ color:'#f3e2c8', from:8, to:40 },   // air: haze on the figures, fog on the set (optional)
        bg:'#bfe3f5', expo:1, bloom:.25, sat:1.05, contrast:.04, warm:.03,
      }, night:{...}, lamp:{...}, evening:{...}, afternoon:{...}
    },
    update(t, { time, mix, S, look, T }) {},              // moves things of the set as a function of t only (curtain, clock hand). time = name of the look now (between two looks: the stronger one, mix = [a, b, k]), T = seconds of the film. Optional
  };
}
```
- three.js materials: `MeshStandardMaterial`, `MeshPhysicalMaterial`, `MeshLambertMaterial`, `MeshBasicMaterial` (light tubes, sky, windows: colour above 1 glows, `color.setRGB(2.4,2.2,1.8)`). A material colour in full light on screen = nearly the colour you wrote. Textures: `CanvasTexture`, `colorSpace = THREE.SRGBColorSpace`, no pictures from outside.
- `G.mirror(material, {k:.35, blur:.012})` = shiny floor (one plane, y = 0; `y:` for another height): reflects set AND figures. `G.glass(color, k)` = window pane that lets the sun through. `G.box(w,h,d,r,mat,[x,y,z])` rounded box standing on y, `G.cyl(r0,r1,h,mat,[x,y,z])`, `G.plane(w,h,mat,[x,y,z],[rx,ry,rz])`, `G.lathe([[r,y],..],mat,[x,y,z])`, `G.paint(w,h,(ctx,w,h)=>{},{repeat:[2,2]})` -> texture, `G.rnd(seed)`.
- Meshes cast and receive shadows by themselves; `mesh.userData.noCast = true` or `material.transparent` = no shadow. `userData.move = true` = not joined.
- Things made of 3D and figures sort by depth: a figure behind a desk is hidden by it.

## Shots (`shots/s05_push.js`, plain script)
```js
SHOTS.push({ id:'s05', set:'office', opts:{}, time:'morning', cut:'cut' | {type:'match', at:[X,Y], to:[X,Y], dur:.4} | {type:'whip', dir:'l', dur:.4},
  cam: CAM.push({ p:[0,1.2,3], l:[0,1,0], fov:30, focus:'l', ap:.012 }, { to:.94 }),        // or any function (t,u) => ({p, l, fov, focus, ap, roll})
  look: { expo:1.1 },                      // laid over the look of the time (deep). Or look(t,u) => ({...})
  draw(S, t, u) {                          // t = seconds since the shot began, u = 0..1, S.time = seconds of the film
    const st = go(t);                      // go = TOON.act(...) made outside of draw
    S.actor('hero', [x + st.x/100, 0, z], st, { });
    S.card('mug', [x,.74,z], K => { ... }, { w:14, h:12 });
    S.part('chair').rotation.y = ...; S.lamp('bed', S.ease(t, .5, .1));
  }, words(S,t){ S.over(K => ...) } });
```
- `S.actor(name, [x,y,z], state, {scale:1, flip:false, turn, shadow:1, contact:1, lit:1, tint, reflect:1, alpha:1, up:0 (cm off the floor), front:0 (m nearer in sorting only), pad:12, blur})`. It asks `TOON.actor(name, state)` -> `{draw(K), bounds:[x0,y0,x1,y1] (cm), points}` (as in assets/toon/actor.js; the cat is an actor named `chat`). **state.x is not added for you.**
- `S.card(name, [x,y,z], draw(K, ctx), {w,h (cm) or bounds:[x0,y0,x1,y1], face:'camera'|'fixed', rot:[rx,ry,rz], lie:true (flat on a table top; up of the drawing = away from the camera), still:true (drawn once, name = key), shadow, contact, lit, scale})`. Origin of the drawing = the point given.
- `S.insert(draw(K, ctx, S), {blur:1 (0..1.5), dim:0..1, tint, zoom, unit:1})`: a BIG drawing over the set of the shot, strongly blurred. Coordinates: pixels of the 1920x1080 picture, **origin in the middle of the picture**, y down; `unit:4` = 1 unit is 4 px. The set, `time` and `cam` of the shot still count for the background. `S.insert` twice = two layers.
- A table top seen in first person is a normal 3D shot: camera above the table, `S.card(..., {lie:true})` for what lies on it, the hands as a standing card or as an insert layer over it.
- `S.over(draw(K, ctx))` = 1920x1080 pixels over everything, origin top left, no light on it. `S.at([x,y,z])` -> `{X,Y,px}` screen point and pixels per cm there (to hang inserts or eyes on). `S.place('bed')` -> point of the set.
- `K` is the pen of assets/toon/ink.js (`K.shape, K.stroke, K.group, K.text, K.clip`), 1 unit = 1 cm, or use the plain `ctx` (already scaled). Lines keep their width in pixels of the final picture: `K.px(w)`; width in cm: `cm:`.
- Camera helpers: `CAM.still(k)`, `CAM.push(k,{to:.94})` (slow, all the shot), `CAM.move(k0,k1,{at:.8,dur:.7})` (soft quick move, still before and after, slow drift on both), `CAM.path([[t,k],...])`, `CAM.follow(k,(t)=>[x,y,z],{lag:.15})` (camera travels with a figure), `CAM.whip(k0,k1,{at,dur:.28})` (smears), `CAM.shake(cam,{at,amp,dur})`, `CAM.from(set.cams name)` = `CAM.push('bed')` takes the name of a camera of the set. `focus:'l'` = sharp at the point looked at; a number = metres; `ap` = lens opening in m (0 = all sharp, .012 = soft background, .04 = strong).
- `S.ease(t, from, dur)` 0..1 soft; `TOON.key`, `TOON.ease`, `TOON.lerp`.
- Everything is a function of t. Draw nothing with `Math.random`, `Date`.
- What a shot must not do: make three.js objects in draw (put them into the set's `parts`, or `S.mesh('name', () => new Object3D)` = made once, back in place each picture).

## Good to know
- Pictures of one shot, in a folder with `times.json`: `toon3d.py still DIR s05` (three of it), `still DIR s05+.4,s05+1.2 --out NAME`, `strip DIR s05 --fps 12` (the whole movement). In a film the begin and the end come from `times.json`: write no `dur`; `S.time` = seconds of the film, for a beat that two shots share.
- **Walking**: `S.actor('hero', S.walk([-1.1, 0, -2.5], [1, 0, 0], st.x), st)` = start, direction in the room, cm walked. The feet hold, also when the camera looks slanting at the way.
- Focus pull: `cam: (t, u, S) => ({ ...CAM.push('bed')(t, u, S), ap: .02, focus: 1 + 2 * S.ease(t, 1.4, .35) })` (metres from the camera, or a point). Black: `S.over(K => { K.ctx.fillStyle = '#000'; K.ctx.fillRect(0, 0, 1920, 1080); })`.
- Without `times.json` the shots follow each other in the order of the files, `dur` seconds each. With it the times count, and shots that are not in it are left out unless they have `dur`.
- An actor that is not in the cast stands there as a grey dummy. An error in one shot file makes a card with its message of that shot; the others go on.
- **Light on figures** is small on purpose: their own colours, a tint never under .85, a thin bright edge and a soft dark one, a warm shadow spot under each foot (`look.figure.contact` 0..1).
- Window shapes on the floor want much sun and little fill: `sun.i 1.75, fill.i .56, sky.i .3`.
- Between two looks: `time: t => ['night','lamp', CAM.soft((t-.6)/.15)]`.
- `check DIR --only s05,s07` looks at these shots only. A drawing that is bigger than its `bounds` is reported as `cut off` (the picture shows a straight cut edge): give a bigger box.
- `check` knows: foot-slide, hero-lost, face-covered, dead (nothing moves for 1.5 s), empty, white, error, and what is in `TOON.notes`.
- A thin bright line in the corner of two walls: the light comes through where they only touch. Put a post (.3 x 3 x .3) outside behind each corner, in `shell`.

## People (`cast/00_puppet.js`, `cast/10_people.js`)
```js
const go = TOON.act('hero', [{t:.2, do:'walk', to:120}, {t:1.6, ex:'browup', look:[200,-120]}, {t:2, do:'explain', say:1.4}], {ex:'neutral', dir:1, x:0});   // once, outside draw. 25 pictures a second, never on twos
const st = go(t);  const A = TOON.actor('hero', st);  A.draw(K);  A.points; A.bounds      // cm, origin = floor between the feet, up = negative. ADD st.x (cm) to the place, else the feet slide
```
- **Names**: `hero partner` · colleagues `omar lise hugo mei bruno vera` · shareholders `sh1 sh2 sh3`. Heights: hero 150, partner 152 (with hair 160).
- **State** (all optional): `t pose o face:{ex, talk:0..1, mouth:'M|A|E|O|F', blink, lids, brow} look:[x,y] (cm from the actor's place, up = negative) dir:1|-1 yaw (body, degrees: 0 front, 90 looks right, 180 back) turn (head, degrees, -180..180, absolute) tilt nod lean arms:{L|R:{to:[x,y], hand, rot, front:true}} hold:{L|R|both: fn(K)} light:{side:-1..1, warm, dark} tie:false shoes:false (socks) blanket no alpha`. L and R = left and right on the SCREEN when the figure faces us (seen from behind they are swapped, like a real body).
- **Poses** (`do:` / `pose:`): stand hips point explain shrug crossed folder paper mug laser clap think facepalm wave reach hang lean sit desk type bed sleep roll push walk tiptoe run back overshoulder crouch offer phone. Written looking right; `dir:-1` mirrors.
- **Faces** (`ex:`): neutral bored browup surprised worried smug happy asleep annoyed thinking laughing shocked sad suspicious proud tired. Deadpan = `neutral`.
- **Hands**: rest open flat point fist grip pinch thumb spread palm tuck. Four fingers and a thumb, palm on a circle.
- **Colours for inserts**: line `#26106b`; HERO skin `#ffeedd` shade `#dcc9ee`, sweater `#ffc21a` dark `#e89a06` light `#ffd95e`, collar `#ffffff`, trousers `#2f3157`, socks `#e8553d` and `#3aa79b`; PARTNER skin `#b87650` shade `#8a4f56`, jacket `#2f9e6b` dark `#1f7657`.
- **Line**: pixels at 1080p = `TOON.puppet.px(s)` = `1.9 * s^0.7` with s = pixels per cm on the SCREEN (a figure 335 px high 3.3, 690 px 5, close 8.5, very close 10). Into a bigger texture: `K.over = texture pixels per screen pixel` before `draw`.
## Cat, hands, things (`cast/01_soft.js 20_cat.js 30_hands.js 40_props.js`)
```js
TOON.actor('cat', { t, pose:'sit', view:30, look:[-20,5] })   // also 'chat'. -> {draw(K), bounds, points:{head,headR,eyeL,eyeR,mouth,pawL,pawR,rump,feet}} cm, origin = floor under the middle of the cat
const go = TOON.cat.act([{t:0, pose:'sit', view:0}, {t:1.2, look:[40,0], dur:.8}, {t:2, pose:'stand', view:90, dur:.9}, {t:2.9, do:'walk', to:160}, {t:4, slow:1}]);  const st = go(t);   // st.x (cm) = how far it walked: add it to the place
```
- **State** (all optional, everything blends): `pose` or `mix:{sit:.4, stand:.6}` · `view` = way the BODY faces in degrees: 0 us, 90 screen right, 180 back, -90 left (turn it slowly = the chair) · `look:[yaw,pitch]` head on top of the body (yaw + = to its screen right, pitch + = up) or `aim:[yaw,pitch]` = head in degrees of the SCREEN, whatever the body does (`aim:[0,0]` = always looks at us) · `eyes:[-1..1,-1..1]` pupils · `lid` 0 open..1 shut (rest .46) · `slow:0..1` slow blink · `pupil` 0 slit..1 huge black (rest .22) · `ears` 1 up, 0 aside, -1 flat back; or `ears:[l,r]`, `earTurn:[l,r]` degrees · `tail:{flick:0..1, curl, swing}` · `tie:true` · `carry:fn(K)` in the mouth · `claws:0..1` · `breath`.
- **Poses**: `sit` (62 high) `chair` (sits on a seat, `seat:45` = height of it, origin stays on the floor; paws on the arm of nothing, hidden by the desk) `loaf` `sleep` (`roll:0..1` = from one side over the back to the other) `stand` (back 33, head 45) `walk` (`walk:{dist}`) `trot` (`walk:{dist}`) `crouch` (`wiggle:0..1`) `leap` (`k:0..1`, `rot` follows the flight; you move x and lift) `hang` (`climb:{dist}` cm, back to us, claws out) `reach` (`reach:{to:[x,y], k}` one front paw goes there) `lick` (`k:0..1` one lick).
- **Colours**: fur `#575268` light `#7d7893` shade `#35304a`, white `#fbf9ff` shade `#cdc2ec`, eye `#f4a62a`, tie `#8c1f45`, nose and ears `#d9899f`.
- **Inserts**, unit = 10 px of 1080p (use `S.insert(fn, {unit:10})`), origin in the middle of the picture, picture = x -96..96, y -54..54:
  `TOON.push(S.time, 'report'|'bowl')` (seconds of the FILM; beats in `TOON.push.report`, `TOON.push.bowl`) -> `{come, hover, press, spread, claw, slide 0..1, nudge, rock, tip, fall, over, gone}` ONE timing for both pushes · `TOON.insert.push(K, {what:'report'|'bowl', by:'paw'|'finger', p:TOON.push(S.time, what), t, table:'desk'|'kitchen', cat:{...state}, under:fn(K), over:fn(K)})` the whole insert, unit 10 (cat at `insert.CAT`, table edge at `insert.EDGE`) · alone: `insert.table`, `insert.report`, `insert.bowl`, `insert.at(X, depth 0..1, height)` -> [x, y]; paw and finger alone = `hands.paw`, `hands.finger`.
  `TOON.hands.sheet(K,{y, bend, draw(K)})` both hands hold a sheet · `.lamp(K,{press})` · `.laser(K,{x,y,press,aim})` · `.finger(K,{x,y,press,curl})` · `.palm(K,{x,y,open,give:fn})` · `.paw(K,{x,y,press,claws,curl})`; option `who:'hero'|'partner'`.
- **Props** `TOON.prop.*(K,o)`, flat, in cm, origin in the middle of what they stand on: `report({w:21})` `clock({time:'5:00', glow:0..1})` `switch({on})` `plate({w:26, old:true})` `bowl({w:24, fill:0..1, shake})` `mouse({cable:[[x,y],...]})` `laser({on})` `mug({colour})` `laptop({open, screen:fn})` `tie({swing})` `badge({name})` `phone({screen:fn})`.
## Materials and small builders (`sets/mats.js`)
```js
import * as T from './mats.js';
export function build(G) { const group = new THREE.Group(), M = T.mats(), K = new T.Kit(group, M, 7 /*seed*/);
  K.box('wood', 0xd9a066, x, y, z, w, h, d, { r:.012, ry, rx, rz });   // x, z = centre, y = BOTTOM, colour per call, all 'wood' things = ONE mesh
  K.in([x,y,z], ry, () => { ... });      // own frame: build furniture round 0,0,0 and put it down
  K.noShadow(() => {...});  K.done(); }  // done() makes the meshes (one per material). A thing that moves = its own Kit; a wall kit alone -> its meshes are the `shell`
```
- **Materials** (names for the first argument; colour is free): `wall paint satin gloss wood floor fabric knit carpet paper leaf metal steel brass rubber dark glass`; `M.glow(hex, k)`, `M.wallpaper('drops'|'dots'|'stripes'|'waves', {motif, a, size})`, `M.picture(w, h, draw(c,w,h), {glow})`. Texture size comes from the metres by itself, grain of the wood follows the long side.
- **Shapes**: `box cyl(mat,col,x,y,z,r,h,{rt}) rod(mat,col,[a],[b],r) tube(mat,col,pts,r) lathe(mat,col,x,y,z,[[r,y]..],{smooth}) poly(mat,col,outline,thick,x,y,z,{ry,rx,rz,bev,smooth}) ball pillow(mat,col,x,y,z,w,h,d,{k:2 cushion..8 mattress, pipe:colour}) plane(material,x,y,z,w,h)`.
- **Room** (wall frame: x along the wall, y up, room on +z; turn it with `K.in`): `T.wall(K,{w,h,holes:[[x0,y0,x1,y1]],color,dado,dadoH,dadoKind:'boards'|'panels'|'none',skirt,crown})`, `T.windowIn(K,hole,{leaves,bars})`, `T.doorIn(K,hole,{open,leaf,glass})`, `T.floorBoards(K,x0,z0,x1,z1,{color,bw,len,along})`, `T.tiles(K,x0,y0,x1,y1,{size,color|checker,lie,bond})`, `T.frame`, `T.curtain(K,{x,top,z,w,h,folds,color,stripe,tie}) -> {set(t, wind)}`, `T.curtainRod`, `T.radiator`, `T.socket`, `T.lightSwitch`, `T.cable(K,pts)`.
- **View out of a window**: `v = T.view(K, {x, y, w, h, kinds:['morning','afternoon','evening','night']}); v.show('evening')` three layers at real distances (sky, far roofs, houses with shutters and trees).
- **Things**: `T.plant(K,'big'|'snake'|'cactus'|'trail'|'fern',x,y,z,size,{potColor,seed})`, `T.pot`, `T.books(K,x,y,z,w)`, `T.bookPile`, `T.jar mug plate bowl bottle`, `T.lamp(K,'table'|'floor'|'pendant',x,y,z,{shade,base}) -> {bulb, set(k)}` (shade glows; the light itself is a lamp of the look), `T.hang(K,'fish'|'cat'|'hills'|'shapes'|'paw'|'leaf'|'moon'|draw,x,y,w,h)` framed picture, `T.sheet(K,draw,x,y,w,h)` paper on a wall, `T.ART`, `T.tint(hex,k)`, `T.rng(seed)`, `T.drape(K,mat,col,x,y,z,w,[[z,y]..side view],{folds})` cloth over a chair back, `T.fluff` cat hair.
