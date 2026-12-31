// stage.js - the place of an explainer: look, light and set. One engine (../engine.js), one clock.
// desk(E) = a furnished desk (1 unit = 2.5 cm, desk top at y = 0); hall(E) = a big bright hall with a mirror floor (1 unit = 1 m) for vehicles.
import { THREE, Lights, camera, hash, W, H } from '../engine.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
export const S = Math.sin, C = Math.cos, PI = Math.PI, TAU = 2 * PI, V = (...a) => new THREE.Vector3(...a);
export const rng = s => () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296;

// soft boxes for the metal: warm room, cool window, long lamps. Made once, given to every material with its own strength
function softbox(r, { warm = 0xffe2bd, cool = 0xcfe6ff, wall = 0x6f665c, floor = 0x7a4a2c } = {}) {
  const s = new THREE.Scene(), add = (c, k, x, y, z, w, h, d) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); s.add(m); return m; };
  add(wall, .8, 0, 0, 0, 40, 26, 40); add(floor, .55, 0, -9, 0, 39, .2, 39);
  add(cool, 5.5, 3, 5, -19, 17, 12, .2); add(cool, 1.2, 3, 5, -18.8, .7, 12, .2); add(warm, 9, -7, 12.4, 5, 10, .2, 3.2); add(warm, 5, 9, 12.4, 6, 5, .2, 10); add(0xffffff, 2.2, -19.5, 3, 4, .2, 11, 7); add(0x111418, 1, 19.5, 2, 3, .2, 18, 12); add(0x14181c, 1, 0, 3, 19.5, 14, 13, .2);
  const p = new THREE.PMREMGenerator(r), t = p.fromScene(s, .012).texture; p.dispose(); return t;
}
export class Stage {
  constructor(E, { fov = 32, near = .05, far = 160, back = 0x273446, grain = .012 } = {}) {
    this.E = E; this.scene = new THREE.Scene(); this.scene.background = new THREE.Color(back); this.cam = camera(fov, near, far); this.env = softbox(E.r); E.r.localClippingEnabled = true;
    const u = E.mOut.uniforms; u.grain.value = grain; u.ca.value = .006; u.lift.value.set(0, 0, 0);
  }
  mat(color, metal = 0, rough = .52, o = {}) { const { env = metal > .4 ? 1.05 : .3, ...x } = o; return new THREE.MeshPhysicalMaterial({ color, metalness: metal, roughness: rough, envMap: this.env, envMapIntensity: env, ...x }); }
  glow(color, k = 1) { return new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k) }); }
  mesh(p, g, m, x = 0, y = 0, z = 0) { const a = new THREE.Mesh(g, m.isMaterial || Array.isArray(m) ? m : this.mat(m)); a.position.set(x, y, z); a.castShadow = a.receiveShadow = true; p.add(a); return a; }
  group(p = this.scene, x = 0, y = 0, z = 0) { const g = new THREE.Group(); g.position.set(x, y, z); p.add(g); return g; }
  box(p, m, x, y, z, w, h, d, r = 0) { return this.mesh(p, r ? new RoundedBoxGeometry(w, h, d, 4, r) : new THREE.BoxGeometry(w, h, d), m, x, y, z); }
  disc(p, m, x, y, z, r, h, rt = r) { return this.mesh(p, new THREE.CylinderGeometry(rt, r, h, 96), m, x, y, z); }
  ring(p, m, x, y, z, r, d) { const a = this.mesh(p, new THREE.TorusGeometry(r, d, 14, 128), m, x, y, z); a.rotation.x = -PI / 2; return a; }
  tube(p, m, pts, r, n = 64) { return this.mesh(p, new THREE.TubeGeometry(pts.isCurve ? pts : new THREE.CatmullRomCurve3(pts.map(q => V(...q))), n, r, 12), m); }
  canvas(w, h, fn, srgb = true) { const a = document.createElement('canvas'); a.width = w; a.height = h; fn(a.getContext('2d'), w, h); const t = new THREE.CanvasTexture(a); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; }
  // the light: a sky that gives soft contact everywhere, a warm main light, small lamps. k = size of a small detail in units (sets the shadow bias)
  light({ sky = [.86, .93, 1], skyI = 1.5, fill = .1, sun = [1, .84, .64], sunI = 2.7, dir = [-.62, 1, .42], soft = .09, lamps = [], glows = 0, map = 2048, k = .01 } = {}) {
    const L = this.lights = new Lights(this.scene, { sky, skyI, fill, moon: { color: sun, i: sunI, dir, r: soft }, lamps, glows, map }); for (const l of [L.dome, L.moon]) { l.shadow.normalBias = k; l.shadow.bias = -.00025; } this.world = { scene: this.scene, lights: L }; return L;
  }
  // camera by angles: a = round the object, e = height angle, d = distance, at = the point looked at
  shot(a, e, d, at = [0, 0, 0], { ap = .05, fov = 32, focus = d, r = 9, c = [0, 1, 0], expo = 1.22, roll = 0, near = .05 } = {}) {
    const k = this.cam; k.position.set(at[0] + d * S(a) * C(e), at[1] + d * S(e), at[2] + d * C(a) * C(e)); k.up.set(S(roll), C(roll), 0); k.fov = fov; k.near = near; k.lookAt(...at); return { cam: k, focus, ap, expo, bounds: { c, r }, bloom: .07, vig: .5, sat: 1.05, bth: 1.1 };
  }
}
// ---- the measured camera: never at rest at a cut. orbit(t, t0, t1, deg/s peak) gives an angle, push(t, t0, t1, %/s) a distance factor
export const wide = (t, t0, t1, lead = .5) => { const u = Math.min(1, Math.max(0, (t - t0 + lead) / (t1 - t0 + 2 * lead))); return (1 - Math.cos(PI * u)) / 2; };
export const orbit = (t, t0, t1, degs = 2.6, lead = .5) => { const T = t1 - t0 + 2 * lead, D = degs * 2 * T / PI; return D * PI / 180 * (wide(t, t0, t1, lead) - .5); };
export const push = (t, t0, t1, pct = 2, lead = .5) => Math.exp(-pct / 100 * (t1 - t0 + 2 * lead) * (wide(t, t0, t1, lead) - .5));

// a frame that lies at a cut must not mix two shots: cuts([0, 4.2, 9]) -> hold(t of the frame) then hold.at(t of a sub-frame) stays inside that shot
export function cuts(list) { let a = -1e9, b = 1e9; const f = t => { a = -1e9; b = 1e9; for (const c of list) { if (c <= t + 1e-6) a = c; else { b = c; break; } } }; f.at = t => Math.min(b - 1e-4, Math.max(a, t)); return f; }

// ---- the furnished desk (from our wireless charging film): wood, mug, books, plant, notes, pencil, window with blinds, shelves
export function desk(G, { mug = [-5, -2.85], books = [4.9, -4.7], plant = [-.3, -7.6], notes = [-6.1, 3.2], pencil = [5.3, 1.6] } = {}) {
  const R = rng(8971), s = G.scene, m = { navy: G.mat(0x172b3b, .3, .3), gold: G.mat(0xe4a45e, .85, .26), black: G.mat(0x10151b, .2, .36), paper: G.mat(0xffecca, 0, .7), ivory: G.mat(0xf4eee1, .04, .34), metal: G.mat(0xb4bcc4, .95, .25), teal: G.mat(0x197682, .05, .24, { clearcoat: .6, clearcoatRoughness: .18, env: .5 }) };
  const W2 = 2048, wood = G.canvas(W2, W2, (c, w, h) => { const a = c.createImageData(w, h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const q = y + 4 * S(x * .009 + y * .04) + 9 * C(.004 * x + .01 * y) + 2 * S(x * .016 + .013 * y), k = 5 * S(q * .6) + 2 * C(q * 2.7) + 4 * S(q * .12) + 2 * C(q * 1.72) + 3 * S(q * .04) + 7 * S(q * .015) + R() * 13 - 7, i = 4 * (y * w + x); a.data[i] = 163 + k; a.data[i + 1] = 99 + k * .84; a.data[i + 2] = 58 + k * .65; a.data[i + 3] = 255; } c.putImageData(a, 0, 0); for (let i = 0; i < 20000; i++) { c.fillStyle = R() < .4 ? '#ffe9b619' : '#3e190916'; c.fillRect(R() * w, R() * h, R() * 48, .8); } });
  const top = G.box(s, G.mat(0xfff0e2, 0, .46, { map: wood, bumpMap: wood, bumpScale: .35, env: .3 }), 0, -.3, 0, 34, .6, 21, .12); m.wood = top.material;
  // wall, window with blinds, shelves with books
  G.box(s, G.mat(0x64767d, 0, .9), 0, 6, -14, 54, 32, .3); for (let i = 0; i < 3; i++) { const x = i * 6 - 5; G.box(s, m.navy, x, 6, -13.6, 5.9, 11, .23); G.box(s, G.glow(0xcfe9ff, 1.15), x, 6, -13.45, 5.45, 10.5, .1).castShadow = false; for (let j = 0; j < 9; j++) G.box(s, m.ivory, x, 10.8 - j * .82, -13.1, 5.6, .06, .62).rotation.x = .5; }
  G.box(s, G.mat(0x33454f, 0, .9), -19, 4, 0, .4, 32, 55); for (let z = -15; z < 16; z += 6) { G.box(s, m.navy, -16.5, 3, z, 3, 23, .22); for (let y = -6; y <= 6; y += 6) { G.box(s, G.mat(0x946241, 0, .6), -16.5, y, z + 3, 3, .32, 6); for (let i = 0; i < 7; i++) { const h = 2 + R() * 2.9; G.box(s, G.mat([0x1d4152, 0xa2644a, 0x5f8f96, 0xc7b58d, 0x2c3856][Math.floor(R() * 5)], 0, .7), -16.5, y + h / 2 + .17, z + .55 + i * .72, 2, h, .61, .05); G.box(s, m.gold, -15.49, y + .78, z + .55 + i * .72, .025, .1, .5); } } }
  s.traverse(o => { if (o.isMesh && o !== top) o.castShadow = false; });   // the far room gives no shadow: the edge of the shadow map never shows on the desk
  if (mug) { const g = G.group(s, mug[0], 0, mug[1]); G.disc(g, G.mat(0xb9784a, 0, .85), 0, .07, 0, 1.98, .14); const p = [[0, .16], [1.12, .16], [1.23, .26], [1.4, 2.4], [1.5, 3.1], [1.47, 3.17], [1.4, 3.1], [1.3, 2.4], [1.13, .4], [0, .36]].map(q => new THREE.Vector2(...q)); G.mesh(g, new THREE.LatheGeometry(p, 96), m.teal); G.disc(g, G.mat(0x2a1005, 0, .06, { env: .8 }), 0, 2.72, 0, 1.33, .02); G.tube(g, m.teal, [[-1.34, 2.62, 0], [-2.1, 2.62, 0], [-2.36, 1.9, 0], [-2.0, 1.1, 0], [-1.24, .86, 0]], .17); }
  if (books) { const g = G.group(s, books[0], 0, books[1]); g.rotation.y = -.28; for (let i = 0; i < 2; i++) { const b = G.group(g, 0, .32 + i * .62, 0), c = i ? G.mat(0xd75c2b, 0, .5) : m.navy; b.rotation.y = .18 * i; G.box(b, m.paper, 0, 0, 0, 4.45, .5, 5.44, .04); for (const y of [-.27, .27]) G.box(b, c, 0, y, 0, 4.6, .077, 5.6, .037); G.box(b, c, -2.21, 0, 0, .22, .61, 5.6, .1); } }
  if (plant) { const g = G.group(s, plant[0], 0, plant[1]); G.disc(g, m.ivory, 0, 1.28, 0, 1.39, 2.56, 1.63); G.disc(g, G.mat(0x38271d, 0, 1), 0, 2.565, 0, 1.56, .04); const leafG = new THREE.SphereGeometry(1, 24, 16); for (let i = 0; i < 26; i++) { const a = G.group(g, 0, 2.5, 0), b = G.group(a); a.rotation.y = 2.4 * i; b.rotation.z = .12 + i * .046; const l = G.mesh(b, leafG, G.mat([0x3a7a4b, 0x65903b, 0x5b9850, 0x226a45][i % 4], 0, .5, { env: .35 }), 0, 1.68, 0); l.scale.set(.44, 1.7 + R(), .1); } }
  if (notes) { const g = G.group(s, notes[0], .12, notes[1]); g.rotation.y = -.27; G.box(g, m.navy, 0, 0, 0, 4.4, .24, 5.36, .1); G.box(g, m.paper, 0, .17, 0, 4.26, .14, 5.2, .04); for (let j = -9; j <= 10; j++) G.box(g, 0xaba9a4, 0, .241, j * .222, 3.94, .003, .012); for (let i = 0; i < 14; i++) G.ring(g, m.gold, -2, .2, i * .34 - 2.2, .19, .027).rotation.x = 0; }
  if (pencil) { const g = G.group(s, pencil[0], .119, pencil[1]); g.rotation.y = -.41; for (const [z, r, h, c, r2] of [[0, .119, 5, G.mat(0xf09a22, 0, .4)], [2.73, .119, .46, m.paper, .023], [2.98, .026, .13, m.black, .002], [-2.52, .122, .27, m.metal], [-2.78, .119, .25, G.mat(0xd66c52, 0, .8)]]) { const o = G.disc(g, c, 0, 0, z, r, h, r2); o.rotation.x = PI / 2; } }
  return m;
}
