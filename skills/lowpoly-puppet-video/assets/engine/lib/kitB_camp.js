// (round 8, camp) Camp pieces for sets/camp.js: a camp table with a cloth hanging to the ground on the front and sides (so
// figures seated behind it with c.sit.noLap read as sitting at a table, nothing seen under it), an open book, a washing line's
// clothes that sway on their pegs, a water barrel with a dipper, a hanging pan rack, a rifle leaning, a picket line.
// Blender coordinates (x right, y away from the camera, z up), front toward -y, standing on z = 0; returns [MB, mats].
import { THREE, rng } from './core.js';
import { V, MB, M } from './lowpoly.js';

// table top L x W at height H; a cloth over it falls to `drop` above the ground on the front and both ends, in soft folds
export function clothTable(seed, { L = 1.5, W = 0.72, H = 0.66, drop = 0.06, cloth = '#8a3434', hem = '#e6d8b8', wood = '#7b5a3b' } = {}) {
  const b = new MB(seed), R = rng(seed * 7 + 3), hl = L / 2, hw = W / 2, z0 = drop;
  b.box(V(0, 0, H - 0.02), [L + 0.04, W + 0.04, 0.04], { mi: 0, bevel: 0.008 });                 // the cloth over the top
  for (const sx of [-1, 1]) b.box(V(sx * (hl - 0.08), hw - 0.08, H / 2), [0.06, 0.06, H - 0.04], { mi: 3 });   // back legs (seen between the sitters)
  // the hanging cloth: folds as a zig-zag strip on the front, plain on the ends; a pale hem band at the bottom
  const n = Math.max(6, Math.round(L / 0.16)), yF = -hw - 0.025;
  for (let i = 0; i < n; i++) { const xa = -hl - 0.02 + ((L + 0.04) * i) / n, xc = -hl - 0.02 + ((L + 0.04) * (i + 1)) / n, da = i % 2 ? -0.025 : 0, dc = i % 2 ? 0 : -0.025, za = z0 + R() * 0.03, zc = z0 + R() * 0.03;
    b.poly([V(xa, yF + da, za + 0.07), V(xc, yF + dc, zc + 0.07), V(xc, yF, H - 0.03), V(xa, yF, H - 0.03)], 0, i % 2 ? -0.3 : 0.15);
    b.poly([V(xa, yF + da - 0.002, za), V(xc, yF + dc - 0.002, zc), V(xc, yF + dc - 0.002, zc + 0.07), V(xa, yF + da - 0.002, za + 0.07)], 1, 0); }
  for (const sx of [-1, 1]) { const x = sx * (hl + 0.025);
    b.poly(sx < 0 ? [V(x, hw, z0 + 0.07), V(x, yF, z0 + 0.07), V(x, yF, H - 0.03), V(x, hw, H - 0.03)] : [V(x, yF, z0 + 0.07), V(x, hw, z0 + 0.07), V(x, hw, H - 0.03), V(x, yF, H - 0.03)], 0, -0.5);
    b.poly(sx < 0 ? [V(x - 0.002, hw, z0), V(x - 0.002, yF, z0), V(x - 0.002, yF, z0 + 0.07), V(x - 0.002, hw, z0 + 0.07)] : [V(x + 0.002, yF, z0), V(x + 0.002, hw, z0), V(x + 0.002, hw, z0 + 0.07), V(x + 0.002, yF, z0 + 0.07)], 1, -0.3); }
  return [b, [M(cloth, { var: 0.04 }), M(hem, { var: 0.02 }), M('#e6dcc4', { var: 0.02 }), M(wood, { var: 0.06 })]];
}
// an open book lying on a table (local: its spine on the origin, the table top at z = 0)
export function openBook(seed, w = 0.36, d = 0.24, { cover = '#5a2a24', page = '#efe6d0', ink = '#7a6a58' } = {}) {
  const b = new MB(seed);
  for (const sx of [-1, 1]) {
    b.box(V(sx * w / 4, 0, 0.006), [w / 2, d, 0.012], { mi: 0 });
    b.poly([V(sx * 0.008, -d / 2 + 0.012, 0.02), V(sx * (w / 2 - 0.012), -d / 2 + 0.012, 0.016), V(sx * (w / 2 - 0.012), d / 2 - 0.012, 0.016), V(sx * 0.008, d / 2 - 0.012, 0.02)].map((p, i, a) => (sx < 0 ? a[a.length - 1 - i] : p)), 1, 0);
    for (let k = 0; k < 5; k++) { const y = -d / 2 + 0.04 + k * (d - 0.08) / 4, x0 = sx * 0.03, x1 = sx * (w / 2 - 0.04);
      b.poly([V(Math.min(x0, x1), y, 0.019), V(Math.max(x0, x1), y, 0.019), V(Math.max(x0, x1), y + 0.008, 0.019), V(Math.min(x0, x1), y + 0.008, 0.019)], 2, 0); }
  }
  return [b, [M(cover, { var: 0.03 }), M(page, { var: 0.0 }), M(ink, { var: 0 })]];
}
// clothes pegged on a line: returns { group (three), update(t) }. at(t) -> point on the line (Blender), from washLine()
// each item [t along the line, width, height, colour, phase]; a pivot per item turned along the line, the cloth swinging
// about its pegged top edge (toward / away from the camera) in a slow breeze, on twos like the drawings
export function lineClothes(parent, at, items, T3) {
  const g = new THREE.Group(); parent.add(g); const parts = [];
  for (const [t, w, h, col, ph] of items) {
    const p = at(t), a = at(Math.min(1, t + 0.01)), piv = new THREE.Group(); piv.position.set(...T3(p.x, p.y, p.z - 0.01)); piv.rotation.y = Math.atan2(a.y - p.y, a.x - p.x); g.add(piv);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h).translate(0, -h / 2, 0), new THREE.MeshLambertMaterial({ color: new THREE.Color(col), side: THREE.DoubleSide }));
    m.castShadow = true; m.receiveShadow = true; piv.add(m); parts.push([m, ph]); }
  return { group: g, update(t) { const tt = Math.floor(t * 12 + 1e-6) / 12; for (const [m, ph] of parts) m.rotation.x = 0.1 * Math.sin(tt * 1.5 + ph) + 0.04 * Math.sin(tt * 2.9 + ph * 2); } };
}
// a water barrel with a dipper hanging on its rim
export function waterBarrel(seed, r = 0.32, h = 0.9) {
  const b = new MB(seed), prof = [[r * 0.9, 0], [r, h * 0.25], [r * 1.04, h * 0.5], [r, h * 0.75], [r * 0.9, h]];
  b.lathe(prof, { seg: 12, mi: 0, smooth: false, cap_top: false });
  b.lathe([[r * 0.86, h - 0.06], [r * 0.86, h - 0.05]], { seg: 12, mi: 2, smooth: false, cap_top: true, cap_bot: false });   // the water
  for (const z of [0.12, h * 0.5, h - 0.1]) b.lathe([[r * (z === h * 0.5 ? 1.05 : 0.97), z - 0.025], [r * (z === h * 0.5 ? 1.06 : 0.98), z + 0.025]], { seg: 12, mi: 1, smooth: false, cap_top: false, cap_bot: false });
  b.cyl(V(r * 0.7, 0, h + 0.02), V(r * 1.05, 0, h - 0.08), 0.012, null, { seg: 4, mi: 1 }); b.lathe([[0.05, 0], [0.055, 0.05]], { seg: 8, loc: V(r * 1.12, 0, h - 0.16), mi: 1, smooth: false });
  return [b, [M('#7a5232', { var: 0.08 }), M('#3a383e', { var: 0.03 }), M('#2e3a55', { var: 0 })]];
}
// pans and a skillet hanging from a rail between two forked sticks (local: rail along x at height h)
export function panRack(seed, L = 1.3, h = 1.35) {
  const b = new MB(seed);
  for (const sx of [-1, 1]) { b.cyl(V(sx * L / 2, 0, -0.15), V(sx * L / 2, 0, h + 0.08), 0.03, 0.025, { seg: 5, mi: 0 }); b.cyl(V(sx * L / 2, 0, h - 0.05), V(sx * (L / 2 + 0.08), 0, h + 0.12), 0.02, null, { seg: 4, mi: 0 }); }
  b.cyl(V(-L / 2 - 0.05, 0, h), V(L / 2 + 0.05, 0, h), 0.022, null, { seg: 5, mi: 0 });
  for (const [x, r, kind] of [[-0.38, 0.13, 'pan'], [-0.05, 0.09, 'pot'], [0.3, 0.15, 'pan']]) {
    b.cyl(V(x, 0, h - 0.01), V(x, 0, h - 0.14), 0.006, null, { seg: 4, mi: 1 });
    if (kind === 'pan') { b.cyl(V(x, -0.01, h - 0.14 - r), V(x, 0.02, h - 0.14 - r), r, null, { seg: 10, mi: 1 }); b.box(V(x, 0, h - 0.15), [0.03, 0.02, 0.06], { mi: 1 }); }
    else b.lathe([[r, h - 0.4], [r * 1.05, h - 0.2], [r, h - 0.16]], { seg: 10, loc: V(x, 0, 0), mi: 1, smooth: false, cap_top: false });
  }
  return [b, [M('#6d4b33', { var: 0.1 }), M('#3a383e', { var: 0.04 })]];
}
// a plank bench behind a table (local: along x, its top at `top`); a folded blanket can raise one sitter (blanket())
export function plankBench(seed, L = 1.3, D = 0.3, top = 0.4) {
  const b = new MB(seed);
  b.box(V(0, 0, top - 0.025), [L, D, 0.05], { mi: 0, bevel: 0.01 });
  for (const sx of [-1, 1]) b.box(V(sx * (L / 2 - 0.12), 0, (top - 0.05) / 2), [0.06, D - 0.06, top - 0.05], { mi: 1, bevel: 0.008 });
  return [b, [M('#8a6440', { var: 0.07 }), M('#6a4a30', { var: 0.06 })]];
}
export function blanket(seed, w = 0.44, d = 0.28, t = 0.045, col = '#7a3434', stripe = '#d8c89a') {
  const b = new MB(seed);
  b.box(V(0, 0, t / 2), [w, d, t], { mi: 0, bevel: 0.012 }); b.box(V(w * 0.22, -0.002, t / 2), [0.04, d + 0.004, t + 0.004], { mi: 1 });
  return [b, [M(col, { var: 0.04 }), M(stripe, { var: 0.02 })]];
}
// a picket line for the horses: two posts and a sagging rope at height h (world points a0, a1)
export function picketLine(seed, a0, a1, h = 1.2) {
  const b = new MB(seed);
  for (const [x, y] of [a0, a1]) { b.cyl(V(x, y, -0.2), V(x, y, h + 0.15), 0.05, 0.045, { seg: 6, mi: 0 }); }
  const at = (t) => V(a0[0] + (a1[0] - a0[0]) * t, a0[1] + (a1[1] - a0[1]) * t, h - 0.1 * 4 * t * (1 - t));
  for (let i = 0; i < 10; i++) b.cyl(at(i / 10), at((i + 1) / 10), 0.012, null, { seg: 4, mi: 1, cap: false });
  return [b, [M('#6d4b33', { var: 0.1 }), M('#b8a27a', { var: 0.03 })]];
}
// a wooden bucket with an iron hoop and a rope handle
export function bucket(seed, r = 0.16, h = 0.3) {
  const b = new MB(seed);
  b.lathe([[r * 0.82, 0], [r, h]], { seg: 10, mi: 0, smooth: false, cap_top: false });
  b.lathe([[r * 0.78, h - 0.04], [r * 0.78, h - 0.03]], { seg: 10, mi: 2, smooth: false, cap_bot: false });
  for (const z of [0.05, h - 0.05]) b.lathe([[r * (0.85 + 0.15 * z / h) + 0.006, z - 0.015], [r * (0.85 + 0.15 * z / h) + 0.008, z + 0.015]], { seg: 10, mi: 1, smooth: false, cap_top: false, cap_bot: false });
  const P = (a) => V(Math.cos(a) * r * 0.95, 0, h + Math.sin(a) * r * 0.9); for (let i = 0; i < 6; i++) b.cyl(P(Math.PI * i / 6), P(Math.PI * (i + 1) / 6), 0.007, null, { seg: 4, mi: 1, cap: false });
  return [b, [M('#8a6440', { var: 0.08 }), M('#3a383e', { var: 0.03 }), M('#2e3a55', { var: 0 })]];
}
// a shovel leaning back toward +y by `lean` radians (local: blade on the origin)
export function shovel(seed, L = 1.25, lean = 0.3) {
  const b = new MB(seed), s = Math.sin(lean), c = Math.cos(lean), P = (t) => V(0, t * s, t * c);
  b.box(P(0.13), [0.2, 0.025, 0.26], { mi: 1, M: new THREE.Matrix3().set(1, 0, 0, 0, c, s, 0, -s, c), bevel: 0.008 });
  b.cyl(P(0.26), P(L - 0.12), 0.018, null, { seg: 5, mi: 0 }); b.box(P(L - 0.08), [0.14, 0.03, 0.05], { mi: 0, M: new THREE.Matrix3().set(1, 0, 0, 0, c, s, 0, -s, c) });
  return [b, [M('#8a6440', { var: 0.07 }), M('#6a6e78', { var: 0.04 })]];
}
// a rifle leaning against something (local: butt on the origin, leaning toward +y by `lean` radians)
export function rifle(seed, L = 1.15, lean = 0.22) {
  const b = new MB(seed), s = Math.sin(lean), c = Math.cos(lean), P = (t, dx = 0) => V(dx, t * s, t * c);
  b.cyl(P(0.0), P(0.38), 0.035, 0.022, { seg: 5, mi: 0 }); b.cyl(P(0.38), P(L), 0.012, null, { seg: 5, mi: 1 }); b.cyl(P(0.4, 0.01), P(0.75, 0.01), 0.018, null, { seg: 5, mi: 0 });
  return [b, [M('#6a3f22', { var: 0.06 }), M('#2a2830', { var: 0.03 })]];
}
