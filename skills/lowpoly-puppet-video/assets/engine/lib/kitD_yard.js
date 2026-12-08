// (round 8, fork D) Yard pieces for the poor town: hens that peck about the mud (a living thing, animated on twos), a
// two-wheeled handcart, a split-log woodpile with a chopping block, a rain barrel under a downspout-less eave.
// Blender coordinates (x right, y away from the camera, z up); props return [mb, mats] for World.add.
import { THREE, rng } from './core.js';
import { V, MB, M } from './lowpoly.js';

const T3 = (x, y, z = 0) => [x, z, -y];

// ---------------------------------------------------------------- hens
// A hen: faceted body, a fan tail, the head on a neck pivot (it pecks: the pivot tips the head down to the ground and back
// on twos), two thin legs. list: [{ at: [x, y], dir: +1 | -1 (facing +x / -x), col: 'white' | 'brown', ph, walk: [vx, vy] }]
// groundAt(x, y) -> z. Returns { update(t) }; every pose is a pure function of t.
function henParts(seed, col) {
  const C = col === 'brown' ? { body: '#9a5a32', wing: '#7e4526', tail: '#4a2e22' } : col === 'black' ? { body: '#3a3640', wing: '#2c2a32', tail: '#24222a' } : { body: '#ece6d8', wing: '#d8d0bf', tail: '#cfc6b2' };
  const mats = [M(C.body, { var: 0.04 }), M(C.wing, { var: 0.04 }), M(C.tail, { var: 0.05 }), M('#c8382c', { var: 0.03 }), M('#e2a63a', { var: 0.03 }), M('#1c1a1e', { var: 0 })];
  const b = new MB(seed);
  b.ico(V(0, 0, 0.17), 0.13, { scale: [1.35, 0.85, 0.95], mi: 0 });
  for (const sd of [-1, 1]) b.ico(V(-0.02, sd * 0.09, 0.18), 0.08, { scale: [1.3, 0.35, 0.75], mi: 1 });
  b.poly([V(-0.14, 0, 0.17), V(-0.27, 0, 0.36), V(-0.3, 0, 0.27), V(-0.22, 0, 0.14)], 2, 0);
  b.poly([V(-0.15, 0.03, 0.18), V(-0.26, 0.05, 0.33), V(-0.29, 0.05, 0.24)], 2, 0);
  for (const sd of [-1, 1]) b.cyl(V(0.0, sd * 0.04, 0.08), V(0.01, sd * 0.045, 0.0), 0.009, null, { seg: 4, mi: 4 });
  const h = new MB(seed + 1);   // head in the neck's frame: pivot at the origin (the base of the neck)
  h.cyl(V(0, 0, 0), V(0.05, 0, 0.11), 0.045, 0.038, { seg: 6, mi: 0 });
  h.ico(V(0.07, 0, 0.14), 0.052, { mi: 0 });
  h.poly([V(0.11, -0.012, 0.15), V(0.155, 0, 0.135), V(0.11, 0.012, 0.15), V(0.11, 0, 0.125)], 4, 0);   // beak
  h.box(V(0.065, 0, 0.198), [0.06, 0.012, 0.035], { mi: 3 });                                          // comb
  h.box(V(0.1, 0, 0.11), [0.018, 0.01, 0.03], { mi: 3 });                                              // wattle
  for (const sd of [-1, 1]) h.box(V(0.085, sd * 0.035, 0.152), [0.012, 0.006, 0.012], { mi: 5 });     // eyes
  return { b, h, mats };
}
export function hens(scene, W, groundAt, list) {
  const items = list.map((c, i) => {
    const P = henParts(400 + i * 5, c.col), g = new THREE.Group(), body = W.mesh(P.b, P.mats), head = W.mesh(P.h, P.mats), neck = new THREE.Group();
    neck.position.set(0.11, 0.24, 0); neck.add(head); g.add(body, neck); g.scale.setScalar(c.s ?? 1);
    g.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); scene.add(g);
    return { c, g, neck, R: rng(900 + i) };
  });
  return { update(t) {
    const tt = Math.floor(t * 12 + 1e-6) / 12;   // on twos
    for (const { c, g, neck } of items) {
      const ph = c.ph ?? 0, cyc = 1.6, u = ((tt + ph) % cyc) / cyc;   // a peck cycle: look, dip, peck, peck, up
      const dip = u < 0.35 ? 0 : u < 0.45 ? 0.6 : u < 0.55 ? 1.0 : u < 0.6 ? 0.82 : u < 0.68 ? 1.0 : u < 0.8 ? 0.5 : 0;
      const [vx, vy] = c.walk || [0, 0], step = u < 0.3 ? Math.floor(u / 0.1) * 0.1 : 0.3, k = Math.floor((tt + ph) / cyc) * 0.3 + step;
      const x = c.at[0] + vx * k, y = c.at[1] + vy * k, dir = c.dir ?? 1;
      g.position.set(...T3(x, y, groundAt(x, y)));
      g.rotation.y = dir > 0 ? 0 : Math.PI;
      g.rotation.z = 0;
      neck.rotation.z = -1.15 * dip;                     // tip the head forward and down (about the neck base)
      neck.position.y = 0.24 - 0.04 * dip; neck.position.x = 0.11 + 0.03 * dip;
      g.children[0].rotation.z = -0.12 * dip;            // the body leans into the peck
    }
  } };
}

// ---------------------------------------------------------------- a two-wheeled handcart (shafts down on the ground)
export function handcart(seed, { L = 1.5, Wd = 0.9 } = {}) {
  const b = new MB(seed), R = 0.42, zb = R + 0.06, tip = 0.22;   // the bed tips forward (shafts to the ground at +x)
  const rot = (a) => { const c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(c, 0, -s, 0, 1, 0, s, 0, c); };
  const Mt = rot(tip), at = (x, y, z) => V(x, y, z - zb).applyMatrix3(Mt).add(V(0, 0, zb));
  b.box(at(0, 0, zb), [L, Wd, 0.05], { M: Mt, mi: 0 });
  for (const sy of [-1, 1]) b.box(at(0, sy * (Wd / 2 - 0.02), zb + 0.16), [L, 0.04, 0.28], { M: Mt, mi: 0, va: b.u(-0.5, 0.5) });
  b.box(at(-L / 2 + 0.02, 0, zb + 0.16), [0.04, Wd, 0.28], { M: Mt, mi: 0 });
  for (const sy of [-1, 1]) b.cyl(at(L / 2 - 0.1, sy * 0.36, zb - 0.04), V(L / 2 + 0.9, sy * 0.3, 0.05), 0.03, null, { seg: 5, mi: 1, smooth: false });
  b.cyl(at(L / 2 + 0.5, -0.33, zb - 0.1).setZ(0.12), V(L / 2 + 0.5, 0.33, 0.12), 0.02, null, { seg: 4, mi: 1 });
  for (const sy of [-1, 1]) {   // wheels: rim, hub, spokes
    const y = sy * (Wd / 2 + 0.08), c = V(-0.1, y, R);
    for (let i = 0; i < 12; i++) { const a0 = (i / 12) * Math.PI * 2, a1 = ((i + 1) / 12) * Math.PI * 2; b.cyl(V(c.x + Math.cos(a0) * R, y, R + Math.sin(a0) * R), V(c.x + Math.cos(a1) * R, y, R + Math.sin(a1) * R), 0.03, null, { seg: 4, mi: 2, smooth: false }); }
    b.cyl(V(c.x, y - 0.06, R), V(c.x, y + 0.06, R), 0.06, null, { seg: 6, mi: 2 });
    for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2 + 0.2; b.cyl(V(c.x, y, R), V(c.x + Math.cos(a) * (R - 0.03), y, R + Math.sin(a) * (R - 0.03)), 0.012, null, { seg: 4, mi: 2 }); }
  }
  b.cyl(V(-0.1, -Wd / 2 - 0.1, R), V(-0.1, Wd / 2 + 0.1, R), 0.025, null, { seg: 5, mi: 1 });   // axle
  // a sack and a crate in the bed
  b.ico(at(-0.2, 0.1, zb + 0.2), 0.22, { scale: [1.2, 0.9, 0.7], jit: 0.1, mi: 3 });
  b.box(at(0.35, -0.15, zb + 0.16), [0.42, 0.36, 0.28], { M: Mt, mi: 0 });
  return [b, [M('#8a6e50', { var: 0.1 }), M('#6e5640', { var: 0.08 }), M('#4e3e32', { var: 0.06 }), M('#c9b48a', { var: 0.05 })]];
}

// ---------------------------------------------------------------- split logs stacked against a wall, a chopping block
export function woodpile(seed, { L = 1.4, H = 0.75, D = 0.5 } = {}) {
  const b = new MB(seed), rows = Math.round(H / 0.15);
  for (let r = 0; r < rows; r++) { const n = Math.round(L / 0.16) - (r % 2); for (let i = 0; i < n; i++) {
    const x = -L / 2 + 0.08 + (r % 2) * 0.08 + i * 0.16 + b.u(-0.01, 0.01), z = 0.075 + r * 0.14;
    b.cyl(V(x, -D / 2 + b.u(-0.04, 0.04), z), V(x, D / 2, z), 0.072, null, { seg: 5, mi: i % 3 === 0 ? 1 : 0, smooth: false, rot: b.u(0, 1), cap_mi: 2 }); } }
  return [b, [M('#6e5644', { var: 0.08 }), M('#5e4a3c', { var: 0.08 }), M('#c9a77a', { var: 0.06 })]];
}
export function choppingBlock(seed) {
  const b = new MB(seed);
  b.cyl(V(0, 0, 0), V(0, 0, 0.46), 0.22, 0.2, { seg: 8, mi: 0, smooth: false, cap_mi: 1 });
  b.box(V(0.03, 0, 0.62), [0.05, 0.03, 0.34], { M: new THREE.Matrix3().set(Math.cos(0.4), 0, Math.sin(0.4), 0, 1, 0, -Math.sin(0.4), 0, Math.cos(0.4)), mi: 2 });   // axe handle
  b.box(V(-0.04, 0, 0.47), [0.13, 0.025, 0.07], { mi: 3 });                                                                                                   // axe head in the block
  return [b, [M('#6e5644', { var: 0.06 }), M('#c9a77a', { var: 0.05 }), M('#9a7a52', { var: 0.05 }), M('#4a4850', { var: 0.03 })]];
}
// a rain barrel on two bricks
export function rainBarrel(seed, r = 0.3, h = 0.8) {
  const b = new MB(seed);
  for (const sx of [-1, 1]) b.box(V(sx * r * 0.5, 0, 0.05), [0.2, r * 1.6, 0.1], { mi: 2 });
  b.lathe([[r * 0.9, 0.1], [r, 0.1 + h * 0.5], [r * 0.9, 0.1 + h]], { seg: 10, mi: 0, smooth: false, cap_top: false });
  b.lathe([[r * 0.86, 0.1 + h - 0.06], [r * 0.86, 0.1 + h - 0.05]], { seg: 10, mi: 3, smooth: false, cap_bot: false });   // dark water
  for (const z of [0.18, 0.1 + h * 0.5, 0.1 + h - 0.08]) b.lathe([[r * (z === 0.18 || z > h ? 0.93 : 1.01), z - 0.025], [r * (z === 0.18 || z > h ? 0.93 : 1.01), z + 0.025]], { seg: 10, mi: 1, smooth: false, cap_bot: false, cap_top: false });
  return [b, [M('#7a5a3e', { var: 0.08 }), M('#3a383e', { var: 0.03 }), M('#8a5a48', { var: 0.06 }), M('#2a3038', { var: 0 })]];
}
