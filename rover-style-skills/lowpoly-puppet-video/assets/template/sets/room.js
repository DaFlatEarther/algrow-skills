// TEMPLATE SET - a small lamp-lit room at dusk: board floor, a plastered back wall with a window onto the dusk sky, a
// table with a teapot and cups behind the cast, a shelf unit, a potted plant. Copy it to start a new set; keep the shape:
//   pipeOpt (the grade), build() -> { groundAt, light, blob, update }.
// Coordinates: Blender axes in metres (x right, y away from the camera, z up); T3() converts to three.js.
// Light: the hanging lamp over the table is the KEY (a shadowed point light); a dim warm hemisphere and a front fill keep
// the shadows readable; the window adds a cool dusk rim. Living things: the lamp sways and its light breathes slowly, dust motes
// drift in its light, steam rises from the teapot.
import { THREE, patchShaders, rng, canvasTex } from '../lib/core.js';
import { V, RAD, MB, M, EM, FLAT, World, table } from '../lib/lowpoly.js';
import { hangingLamp } from '../lib/interior.js';
import { shelfUnit } from '../lib/dressing.js';
import { boardFloor } from '../lib/floors.js';
import { glowPoints, faceMask, dustTrail, castSpots, nearSpotFn, T3 } from '../lib/fxkit.js';
import { lampSide } from '../lib/roomlight.js';

patchShaders({ ramp: false, pcf: 32, fogMax: 0.2 });

// the lamp-lit interior grade (contrast comes from the lights, not from the grade)
export const pipeOpt = {
  ao: { radius: 0.7, blend: 0.55, tint: '#2e1a14' },
  bloom: { selective: true, strength: 0.8, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] },
  grade: { tm: 1, toe: 0, exposure: 1.0, sat: 1.0, contrast: 1.0, lift: [0, 0, 0], gain: [1, 1, 1], vig: 0.22, vigCol: [0.1, 0.05, 0.04] } };

const WALL = 2.6, WALL_H = 4.2, TABLE = [0.2, 1.75], LAMP_DROP = 1.55, CEIL = 3.9;

// a teapot (lathe body, spout, handle, lid knob) and two cups, all one prop standing on the table top (z = 0 local)
function teaSet(seed) {
  const b = new MB(seed);
  b.lathe([[0.0, 0], [0.08, 0], [0.12, 0.05], [0.125, 0.1], [0.1, 0.15], [0.05, 0.17]], { seg: 12, mi: 0, smooth: false });
  b.cyl(V(0, 0, 0.17), V(0, 0, 0.2), 0.02, 0.012, { seg: 8, mi: 1 });
  b.cyl(V(0.1, 0, 0.07), V(0.2, 0, 0.15), 0.025, 0.012, { seg: 6, mi: 0 });
  b.tube([V(-0.11, 0, 0.13), V(-0.18, 0, 0.12), V(-0.18, 0, 0.06), V(-0.11, 0, 0.05)], 0.012, { mi: 0 });
  for (const [x, y] of [[0.34, -0.1], [-0.36, 0.05]]) b.lathe([[0, 0], [0.035, 0], [0.045, 0.07], [0.042, 0.072]], { seg: 10, loc: V(x, y, 0), mi: 2, cap_top: false });
  return [b, [M('#3f6a7a', { var: 0.04 }), M('#d6b46a', { var: 0.03 }), M('#e6dfd0', { var: 0.03 })], V(0.21, 0, 0.16)];
}
// a clay pot with a faceted bush in it
function pottedPlant(seed) {
  const b = new MB(seed);
  b.lathe([[0.12, 0], [0.16, 0.02], [0.19, 0.3], [0.21, 0.32]], { seg: 10, mi: 0, smooth: false });
  for (let i = 0; i < 6; i++) { const a = i * 1.05; b.ico(V(Math.cos(a) * 0.13, Math.sin(a) * 0.1, 0.48 + (i % 3) * 0.08), 0.15, { jit: 0.2, mi: 1 + (i % 2) }); }
  b.ico(V(0, 0, 0.7), 0.17, { jit: 0.2, mi: 1 });
  return [b, [M('#a8573a', { var: 0.06 }), M('#3f6a3a', { var: 0.08 }), M('#4f7a42', { var: 0.08 })]];
}

export async function build({ scene, fx, bg, pipe, entry, all }) {
  const S = scene, W = new World(21), R = rng(23), U = (a, b) => a + (b - a) * R();
  scene.userData.clear = '#140c0c';
  scene.userData.groundAt = () => 0;
  const put = (mbm, pos, rotDeg = 0, o = {}) => W.add(mbm[0], mbm[1], Object.assign({ pos, rotZ: RAD(rotDeg) }, o));
  const nearSpot = nearSpotFn(castSpots(all), 0.6);   // keep every cast spot and walk of every shot of this set clear

  // ------------------------------------------------------------ floor and the back wall (with a window opening)
  put(boardFloor(31, { x0: -7, x1: 7, y0: -3, y1: WALL }), [0, 0, 0], 0, { clip: false, name: 'floor' });
  { const b = new MB(32), WX = [-2.9, -1.7], WZ = [1.1, 2.5];   // the window: x -2.9..-1.7, z 1.1..2.5
    b.box(V((-7 + WX[0]) / 2, WALL + 0.05, WALL_H / 2), [WX[0] + 7, 0.1, WALL_H], { mi: 0 });
    b.box(V((WX[1] + 7) / 2, WALL + 0.05, WALL_H / 2), [7 - WX[1], 0.1, WALL_H], { mi: 0 });
    b.box(V((WX[0] + WX[1]) / 2, WALL + 0.05, WZ[0] / 2), [WX[1] - WX[0], 0.1, WZ[0]], { mi: 0 });
    b.box(V((WX[0] + WX[1]) / 2, WALL + 0.05, (WZ[1] + WALL_H) / 2), [WX[1] - WX[0], 0.1, WALL_H - WZ[1]], { mi: 0 });
    b.box(V(0, WALL - 0.02, 0.09), [14, 0.04, 0.18], { mi: 1 });                                     // skirting board
    for (const x of WX) b.box(V(x, WALL - 0.03, (WZ[0] + WZ[1]) / 2), [0.08, 0.08, WZ[1] - WZ[0] + 0.08], { mi: 1, bevel: 0.01 });   // window frame
    for (const z of WZ) b.box(V((WX[0] + WX[1]) / 2, WALL - 0.03, z), [WX[1] - WX[0] + 0.08, 0.08, 0.08], { mi: 1, bevel: 0.01 });
    b.box(V((WX[0] + WX[1]) / 2, WALL + 0.05, (WZ[0] + WZ[1]) / 2), [0.04, 0.05, WZ[1] - WZ[0]], { mi: 1 });   // mullion
    b.box(V((WX[0] + WX[1]) / 2, WALL - 0.08, WZ[0] - 0.02), [WX[1] - WX[0] + 0.2, 0.16, 0.05], { mi: 1, bevel: 0.01 });   // sill
    put([b, [M('#b89a7c', { var: 0.03 }), M('#5a3a26', { var: 0.05 })]], [0, 0, 0], 0, { name: 'wall', kind: 'shell' });
    // the dusk sky behind the window: a flat gradient card (its edges are hidden by the wall, so it is not a backdrop)
    const sky = canvasTex(64, 256, (g, w, h) => { const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#2a2f5a'); gr.addColorStop(0.6, '#6a5a8a'); gr.addColorStop(1, '#e09a7a'); g.fillStyle = gr; g.fillRect(0, 0, w, h); });
    const card = new THREE.Mesh(new THREE.PlaneGeometry(3, 3), new THREE.MeshBasicMaterial({ map: sky, fog: false }));
    card.position.set(...T3((WX[0] + WX[1]) / 2, WALL + 1.0, (WZ[0] + WZ[1]) / 2)); S.add(card); }

  // ------------------------------------------------------------ the furniture: table + tea set, shelf unit, plant
  put(table(41, 1.5, 0.7, 0.74), [TABLE[0], TABLE[1], 0], 0, { name: 'table' });
  const [tb, tm, spout] = teaSet(42); put([tb, tm], [TABLE[0] - 0.1, TABLE[1], 0.76], 0, { name: 'teaSet', restsOn: ['table'] });
  put(shelfUnit(43, { w: 1.3, h: 1.9, d: 0.34, rows: 4 }), [2.3, WALL, 0], 0, { name: 'shelf', restsOn: ['wall'] });
  for (const [x, y, s, i] of [[-3.6, WALL - 0.4, 1.0, 0], [3.6, WALL - 0.5, 0.85, 1]]) if (!nearSpot(x, y, 0.3)) put(pottedPlant(50 + i), [x, y, 0], U(0, 360), { scale: s, name: 'plant' + i });
  W.bake({ scene: S, bg, fx });

  // ------------------------------------------------------------ the lights: the hanging lamp is the key
  const [lb, lm, lp] = hangingLamp(60, LAMP_DROP, '#3f5a48'), lampG = W.mesh(lb, lm), pivot = new THREE.Group();
  pivot.position.set(...T3(TABLE[0], TABLE[1], CEIL)); pivot.add(lampG); lampG.traverse((m) => { if (m.isMesh) m.castShadow = false; }); S.add(pivot);
  const KEY = 13, key = new THREE.PointLight('#ffb866', KEY, 0, 2);
  key.castShadow = true; key.shadow.mapSize.set(512, 512); key.shadow.radius = 9; key.shadow.bias = -0.003; key.shadow.normalBias = 0.04; key.shadow.camera.near = 0.1; key.shadow.camera.far = 20;
  key.shadow.camera.layers.enable(1);   // layer 1 = the puppets' shadow proxies: the figures cast shadows from the lamp
  S.add(key);
  S.add(new THREE.HemisphereLight('#7a5a50', '#3a2420', 0.95));
  const fill = new THREE.PointLight('#ffa860', 7, 0, 2); fill.position.set(...T3(0.3, -3.4, 2.4)); S.add(fill);
  const dusk = new THREE.DirectionalLight('#9a90d8', 0.5); dusk.position.set(...T3(-2.3, WALL + 8, 2.0)); dusk.target.position.set(...T3(0, 0, 0)); S.add(dusk, dusk.target);
  const lampAt = [TABLE[0], TABLE[1], CEIL - LAMP_DROP + 0.24];

  // ------------------------------------------------------------ living things: steam, dust motes (never over a face)
  const sp = V(TABLE[0] - 0.1 + spout.x, TABLE[1] + spout.y, 0.76 + spout.z);
  const steam = dustTrail(fx, () => [sp.x, sp.y, sp.z], { n: 10, every: 1 / 6, life: 1.8, s0: 0.02, s1: 0.09, rise: 0.6, alpha: 0.22, drift: [0.05, 0, 0.12], lit: '#f0e8e0', shade: '#b8b0b0' });
  const MR = rng(97), MU = (a, b) => a + (b - a) * MR(), motes = Array.from({ length: 30 }, () => [V(MU(-2.6, 3.0), MU(0.2, 2.4), MU(0.8, 2.8)), MU(0, 6.28), MU(0.15, 0.4)]);
  const MO = glowPoints(fx, pipe, motes.length, 0.022, '#ffe6b8', { core: 0.8, halo: 0.25 });

  return {
    groundAt: () => 0,
    // the figures' light: warm on the side toward the lamp, cooler away from it, a warm rim (lib/roomlight.js lampSide)
    light: lampSide({ lamp: lampAt, near: [1.0, 0.87, 0.7], far: [0.74, 0.68, 0.72], rim: [0.42, 0.26, 0.12], rimK: 0.85 }),
    blob: { color: '#1e1210', op: 0.6, w: 0.85, d: 0.42, back: 0.2 }, proxyShift: 0.1,
    update(t, camera) {
      const n2 = Math.floor(t * 12), tt = n2 / 12;   // the sway on twos, like the puppets
      const a = 0.03 * Math.sin(tt * 1.9); pivot.rotation.x = a; pivot.rotation.z = 0.6 * a;
      key.position.copy(new THREE.Vector3(lp.x, lp.z, -lp.y).applyEuler(pivot.rotation).add(pivot.position)); key.intensity = KEY * (1 + 0.05 * Math.sin(t * 1.7) + 0.025 * Math.sin(t * 2.9 + 1.3));   // a slow breath, never a random flicker
      const hide = faceMask(camera); steam.update(t, hide);
      motes.forEach(([p0, ph, s], i) => { const p = T3(p0.x + Math.sin(t * s + ph) * 0.2, p0.y + Math.cos(t * s * 0.7 + ph) * 0.15, p0.z + Math.sin(t * s * 0.9 + ph) * 0.2); MO.set(i, p, hide(p, 0.05) ? 0 : 0.25 + 0.2 * Math.sin(t * 1.3 + ph * 3)); }); MO.commit();
    },
  };
}
