// padlock.js - a pin-tumbler padlock with ball locking, every part a closed solid with real holes. Lies on its back: x = width (pins move along x), y = up (the cut is at y = 0 of the lock), z = along the plug (key side +, shackle side -). 1 unit = 2.5 cm.
import { THREE, clamp, ease, lerp } from '../engine.js'; import { V, PI } from '../explainer/stage.js';
import { brush, bar, block, ball, prism, minus, plus, common, part } from '../explainer/solid.js'; import { Cut } from '../explainer/inside.js'; import { Spring, ride, polyline } from '../explainer/works.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'; import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
const HY = .525, SH = .27, PZ = [.86, .66, .46, .26, .06], EDGE = [.085, -.015, .11, .025, .065], PR = .066, REST = -.105, DL = .3, CH = .99;   // half height, shear radius, pin places, key cut heights, pin radius, lowest pin tip, driver length, chamber end
const LX = .78, LR = .18, ZB = -.72, BR = .14, ZT = 1.1;                                                    // shackle legs, ball place and radius, key face
export function padlock(G) {
  const g = G.group(G.scene, 0, HY + .004, 0), M = {
    skin: G.mat(0x1d5668, .25, .36, { clearcoat: .6, clearcoatRoughness: .32, env: .6 }), brass: G.mat(0xd9a552, .85, .34), plug: G.mat(0xe7bd72, .85, .28), way: G.mat(0xe8b45c, .7, .46, { env: .42 }), steel: G.mat(0xc9ced4, .95, .22), key: G.mat(0xd5d9dd, .92, .24), copper: G.mat(0xd9572b, .55, .3, { env: .8 }), driver: G.mat(0x8fb3c7, .75, .26), spring: G.mat(0xe6e9ec, .95, .2), dark: G.mat(0x74828f, .9, .3), grip: G.mat(0xe8692c, 0, .38, { clearcoat: .5, clearcoatRoughness: .2, env: .45 }) };
  // ---- body: a rounded block with the plug bore, five pin chambers, the cam room, two ball channels and two shackle holes
  const solid = m => { const b = brush(mergeVertices(strip(new RoundedBoxGeometry(2.4, 2 * HY, 2.2, 6, .15)), 1e-4), m); return b; };
  const holes = [bar([0, 0, 1.3], [0, 0, -.2], SH + .003, M.brass, 72), bar([0, 0, -.18], [0, 0, -1.02], .412, M.brass, 72), ...PZ.map(z => bar([.2, 0, z], [CH, 0, z], PR + .006, M.brass, 32)), bar([-.62, 0, ZB], [.62, 0, ZB], BR + .006, M.brass, 40), bar([LX, 0, -1.4], [LX, 0, -.5], LR + .012, M.brass, 56), bar([-LX, 0, -1.4], [-LX, 0, .93], LR + .012, M.brass, 56)];
  const face = [bar([0, 0, 1.02], [0, 0, 1.4], SH + .075, M.brass, 72, SH + .1)];                                            // a small dish round the plug
  const shell = minus(solid(M.skin), holes, face); const low = part(shell, 'body'), topM = [].concat(shell.material).map(m => m.clone()), high = part(shell, 'cover'); high.material = topM; high.geometry = low.geometry.clone(); const lo = G.group(g), hi = G.group(g); lo.add(low); hi.add(high);
  // ---- plug with its keyway (one ward) and chambers, and a tongue at the back that turns the cam
  const way = (c, a) => [[-.23 + c, -.056 + c], [-.1 + a, -.056 + c], [-.08 + a, -.012 + c], [-.01 - a, -.012 + c], [.01 - a, -.056 + c], [.19 - c, -.056 + c], [.19 - c, .056 - c], [-.23 + c, .056 - c]];
  const plug = G.group(g), pl = minus(plus(bar([0, 0, -.17], [0, 0, 1.045], SH - .003, M.plug, 96), block(0, 0, -.28, .3, .1, .26, M.plug)), prism(way(0, 0), -.02, 1.3, M.way, 'xy'), ...PZ.map(z => bar([-.09, 0, z], [.4, 0, z], PR + .005, M.way, 32))); const pm = part(pl, 'plug'); plug.add(pm);
  // ---- cam (the part between the balls): two hollows; it holds the balls out until it is turned
  const cam = G.group(plug), cm = part(minus(bar([0, 0, -.365], [0, 0, -1.0], .4, M.dark, 96), block(0, 0, -.36, .33, .125, .13, M.dark), bar([0, .56, ZB + .24], [0, .56, ZB - .24], .27, M.dark, 48), bar([0, -.56, ZB + .24], [0, -.56, ZB - .24], .27, M.dark, 48)), 'cam'); cam.add(cm);
  // ---- shackle: two legs with a notch each and the bow
  const shackle = G.group(g), notch = s => ball(s * .555, 0, ZB, BR + .012, M.steel), leg = (x, z) => { const s = Math.sign(x); return part(minus(plus(bar([x, 0, z - .05], [x, 0, -1.62], LR, M.steel, 64), bar([x, 0, z], [x, 0, z - .0501], LR - .045, M.steel, 64, LR)), notch(s)), 'leg'); }; shackle.add(leg(LX, -.54), leg(-LX, .25)); const bow = G.mesh(shackle, new THREE.TorusGeometry(LX, LR, 48, 120, PI), M.steel, 0, 0, -1.62); bow.rotation.x = -PI / 2;
  const balls = [-1, 1].map(s => { const b = G.mesh(g, new THREE.SphereGeometry(BR, 48, 32), M.steel, s * .555, 0, ZB); b.name = 'ball'; return b; });
  // ---- key: blade with the ward groove, five cuts, a ramp at the tip, a grip
  const key = G.group(g), prof = [[-.1, -.16], [-.035, -.1], [.02, .0]]; PZ.slice().reverse().forEach((z, i) => { const h = EDGE[4 - i]; prof.push([z - .036, h], [z + .036, h]); if (i < 4) { const n = EDGE[3 - i], zn = PZ[3 - i], d = .2 - .072, up = Math.min(.15, (h + n + d * 1.0) / 2), a = up - h, b = up - n; prof.push([z + .036 + a / (a + b) * d, up]); } }); prof.push([.98, .15], [1.3, .15]); const edge = polyline(prof);
  const cuts = prism([[.4, -.2], ...prof.map(([z, x]) => [x, z]), [.4, 1.3]].map(([x, z]) => [x, z]), -.1, .1, M.key, 'xz');
  const blade = part(minus(common(prism(way(.008, .012), -.1, 1.36, M.key, 'xy'), prism([[-.3, .0], [-.14, -.1], [.4, -.1], [.4, 1.4], [-.3, 1.4]], -.2, .2, M.key, 'xz')), cuts), 'blade'); key.add(blade);
  const oval = (a, b, n = 180) => Array.from({ length: n }, (_, i) => { const u = i / n * 2 * PI; return [a * Math.sign(Math.cos(u)) * Math.abs(Math.cos(u)) ** .8, b * Math.sign(Math.sin(u)) * Math.abs(Math.sin(u)) ** .8]; }), sh = new THREE.Shape(oval(.46, .4).map(p => new THREE.Vector2(...p))); sh.holes.push(new THREE.Path(oval(.17, .075).map(p => new THREE.Vector2(p[0], p[1] + .22)))); const bowG = new THREE.ExtrudeGeometry(sh, { depth: .09, bevelEnabled: true, bevelSize: .03, bevelThickness: .03, bevelSegments: 5, curveSegments: 40 }); bowG.translate(0, 0, -.045); bowG.rotateX(PI / 2); G.mesh(key, bowG, M.grip, -.02, 0, 1.72); G.box(key, M.key, -.03, 0, 1.345, .44, .1, .06, .015);
  // ---- pins and springs
  const pinG = L => { const c = .05, p = [[0, 0], [.02, .004], [PR, c], [PR, L - .012], [PR - .012, L], [0, L]].map(q => new THREE.Vector2(...q)); return new THREE.LatheGeometry(p, 40).rotateZ(-PI / 2); }, drv = new THREE.LatheGeometry([[0, 0], [PR - .012, 0], [PR, .012], [PR, DL - .02], [PR - .02, DL], [0, DL]].map(q => new THREE.Vector2(...q)), 40).rotateZ(-PI / 2);
  const keyPins = PZ.map((z, i) => { const m = G.mesh(plug, pinG(SH - EDGE[i]), M.copper, 0, 0, z); m.name = 'key pin'; return m; }), drivers = PZ.map(z => { const m = G.mesh(g, drv, M.driver, 0, 0, z); m.name = 'driver pin'; return m; }), springs = PZ.map(z => { const s = new Spring(G, g, M.spring, { r: PR - .016, wire: .0085, turns: 9 }); s.o.rotation.z = -PI / 2; s.o.position.z = z; return s; });
  const back = new Spring(G, g, M.spring, { r: LR - .035, wire: .02, turns: 9 }); back.o.rotation.x = -PI / 2; back.o.position.set(-LX, 0, .92);
  // ---- the cuts: body with the world plane, plug with a plane that turns with it (as in a real cutaway lock)
  const cut = new Cut(G, { n: [0, 1, 0], at: 2, frame: g }), pcut = new Cut(G, { n: [0, 1, 0], at: 2, frame: plug }), top = new Cut(G, { n: [0, -1, 0], at: -2, frame: hi });
  cut.add(low, { color: 0xe9bd70, metal: .62, rough: .42, hatch: .014 }); pcut.add(pm, { color: 0xffdf9c, metal: .62, rough: .36, hatch: .014 }); top.add(high, { color: 0xe9bd70, metal: .62, rough: .42, hatch: .014 });
  // pose({ key: 0..1 in, turn: radians, open: 0..1, slice: height of the cut over the middle (>= .6 = whole), press: small play })
  const P = { g, M, lo, hi, low, high, plug, cam, key, shackle, balls, keyPins, drivers, springs, back, cut, pcut, top, PZ, EDGE, SH, HY, ZB, LX };
  P.pose = ({ k = 0, turn = 0, open = 0, slice = 9, play = 0, travel = 2.6 } = {}) => {
    const off = (1 - k) * travel; key.position.set(0, 0, off); key.rotation.z = turn; plug.rotation.z = turn + play; key.visible = k > 0;
    PZ.forEach((z, i) => { const L = SH - EDGE[i], s = z - off, tip = Math.max(REST, s < -.11 ? REST : ride(edge, s, PR, .05)); keyPins[i].position.set(tip, 0, z); const d = Math.max(tip + L, turn > .02 ? SH : -9); drivers[i].position.set(d, 0, z); springs[i].o.position.set(d + DL, 0, z); springs[i].set(CH - d - DL); });
    const deg = turn * 180 / PI, inn = ease(clamp((deg - 62) / 24)) * .1; balls.forEach((b, i) => { b.position.set((i ? 1 : -1) * (.555 - inn), 0, ZB); }); shackle.position.set(0, 0, -.62 * open); back.o.position.set(-LX, 0, .92); plug.position.set(0, 0, 0); cam.position.set(0, 0, 0); hi.position.set(0, 0, 0); back.set(.67 + .62 * open);
    const whole = slice >= HY + .02; cut.set(slice, whole); pcut.set(slice, slice >= SH + .01); hi.visible = false; };
  P.cover = lift => { hi.visible = true; top.set(0, false); };
  P.at = (o, q = [0, 0, 0]) => { o.updateWorldMatrix(true, false); return V(...q).applyMatrix4(o.matrixWorld); };
  return P;
}
function strip(g) { ['uv', 'normal'].forEach(k => g.deleteAttribute(k)); const m = mergeVertices(g, 1e-4); m.computeVertexNormals(); return m; }
