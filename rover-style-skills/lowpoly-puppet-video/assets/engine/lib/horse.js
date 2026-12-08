// (minute 1, part 2) a clean low-poly horse for background life, in the same flat faceted style as the props.
// Built in Blender coordinates facing +x (y = its left side, z up), feet on z = 0, about 1.55 m at the withers.
// The body is one lofted tube (8-sided rings from the dock of the tail to the chest), the neck and head a second tube
// that starts inside the withers; legs are tapered three-part cylinders with hooves; mane and tail are dark ribbons.
// horse(seed, coat) -> { body: [mb, mats], head: [mb, mats], tail: [mb, mats], neckPivot, tailPivot, halter }:
// the head and tail are separate so the set can move them (head bob, tail swish) about the pivots (local coords).
import { MB, M, V } from './lowpoly.js';

// a ring of n points around centre c, in the plane across the path direction tng (lateral axis = y, "up" = normal in x-z)
function ring(c, tng, wy, hz, n = 8, rot = 0) {
  const t = tng.clone().normalize(), nrm = V(-t.z, 0, t.x).normalize(); if (nrm.z < 0) nrm.multiplyScalar(-1);
  return Array.from({ length: n }, (_, k) => { const a = rot + (2 * Math.PI * k) / n; return c.clone().addScaledVector(V(0, 1, 0), Math.cos(a) * wy).addScaledVector(nrm, Math.sin(a) * hz); });
}
// loft through [x, z, wy, hz] stations (path in the x-z plane), capped at both ends
function loft(b, st, mi, n = 8, { capA = true, capB = true, va = null } = {}) {
  const C = st.map(([x, z]) => V(x, 0, z)), rings = st.map(([, , wy, hz], i) => { const a = C[Math.max(0, i - 1)], c = C[Math.min(C.length - 1, i + 1)]; return ring(C[i], c.clone().sub(a), wy, hz, n); });
  const vv = va ?? b.u(-0.4, 0.4);
  for (let i = 0; i + 1 < rings.length; i++) { const A = rings[i], B = rings[i + 1];
    b._add([...A, ...B], Array.from({ length: n }, (_, k) => [k, (k + 1) % n, n + ((k + 1) % n), n + k]), mi, false, vv + b.u(-0.15, 0.15)); b._prim([...A, ...B]); }
  const idx = Array.from({ length: n }, (_, k) => k);
  if (capA) b._add(rings[0], [idx.slice().reverse()], mi, false, vv);
  if (capB) b._add(rings[rings.length - 1], [idx], mi, false, vv);
  return rings;
}
// a leg: joints [[x, y, z, r]] top to fetlock, then a hoof
function leg(b, J, coatMi, darkMi, hoofMi, sockFrom = 1) {
  for (let i = 0; i + 1 < J.length; i++) { const [x0, y0, z0, r0] = J[i], [x1, y1, z1, r1] = J[i + 1];
    b.cyl(V(x0, y0, z0), V(x1, y1, z1), r0, r1, { seg: 6, mi: i >= sockFrom ? darkMi : coatMi, smooth: false, cap: true }); }
  const [x, y, z, r] = J[J.length - 1];
  b.cyl(V(x, y, z), V(x + 0.035, y, 0.09), r, r * 1.05, { seg: 6, mi: darkMi, smooth: false });
  b.cyl(V(x + 0.035, y, 0.095), V(x + 0.05, y, 0.0), r * 1.1, r * 1.45, { seg: 6, mi: hoofMi, smooth: false });
}

export const COATS = {
  bay: { coat: '#7b4b31', shade: '#6a3f29', dark: '#2a201e', hoof: '#3b3431', blaze: '#e6dccb', muzzle: '#4f3628' },
  grey: { coat: '#a9a5a2', shade: '#96928f', dark: '#4a4547', hoof: '#3b3431', blaze: '#d8d3cc', muzzle: '#6a6466' },
  chestnut: { coat: '#9a5a32', shade: '#87502c', dark: '#6a3a22', hoof: '#3b3431', blaze: '#ece2cf', muzzle: '#5a3a28' },
};

export function horse(seed = 1, coatName = 'bay', { headDown = 0 } = {}) {
  const C = COATS[coatName] || COATS.bay;
  const mats = () => [M(C.coat, { var: 0.05 }), M(C.shade, { var: 0.05 }), M(C.dark, { var: 0.04 }), M(C.hoof, { var: 0.03 }), M(C.blaze, { var: 0.02 }), M(C.muzzle, { var: 0.03 }), M('#2a2422', { var: 0.02 })];
  // ---------------------------------------------------------------- body: dock -> rump -> barrel -> chest
  const b = new MB(seed);
  loft(b, [[-0.93, 1.42, 0.08, 0.08], [-0.86, 1.38, 0.2, 0.2], [-0.7, 1.31, 0.27, 0.31], [-0.42, 1.25, 0.3, 0.35], [-0.08, 1.21, 0.31, 0.37],
    [0.26, 1.24, 0.3, 0.38], [0.5, 1.3, 0.26, 0.38], [0.68, 1.32, 0.21, 0.32], [0.8, 1.33, 0.12, 0.2]], 0, 10);
  // hindquarter and shoulder masses (a shade darker: they read as the turn of the form), forearms and gaskins
  for (const s of [-1, 1]) {
    b.ico(V(-0.58, s * 0.13, 1.15), 0.24, { scale: [1.15, 0.62, 1.15], jit: 0.04, mi: 1 });
    b.ico(V(0.5, s * 0.12, 1.12), 0.2, { scale: [0.85, 0.6, 1.25], jit: 0.04, mi: 1 });
    // front leg: forearm, knee, cannon (dark sock from the knee), fetlock; hind: gaskin, hock, cannon
    leg(b, [[0.5, s * 0.13, 1.0, 0.1], [0.53, s * 0.13, 0.56, 0.068], [0.53, s * 0.13, 0.2, 0.052]], 0, 2, 3, 1);
    leg(b, [[-0.6, s * 0.14, 1.04, 0.125], [-0.73, s * 0.14, 0.6, 0.072], [-0.67, s * 0.14, 0.2, 0.052]], 0, 2, 3, 1);
  }
  b.cyl(V(-0.6, 0.14, 1.02), V(-0.52, 0.14, 1.22), 0.12, 0.13, { seg: 6, mi: 0, smooth: false });   // stifle into the body
  b.cyl(V(-0.6, -0.14, 1.02), V(-0.52, -0.14, 1.22), 0.12, 0.13, { seg: 6, mi: 0, smooth: false });
  // ---------------------------------------------------------------- neck + head (moves): from the withers up and forward, head angled down
  const h = new MB(seed + 1), neckPivot = V(0.66, 0, 1.45), dn = headDown;
  const rot = (x, z) => { const dx = x - neckPivot.x, dz = z - neckPivot.z, c = Math.cos(-dn), s_ = Math.sin(-dn); return [neckPivot.x + dx * c - dz * s_, neckPivot.z + dx * s_ + dz * c]; };
  const st = [[0.58, 1.4, 0.19, 0.34], [0.76, 1.62, 0.17, 0.3], [0.9, 1.82, 0.14, 0.21], [1.02, 1.98, 0.115, 0.15], [1.09, 2.05, 0.11, 0.13],
    [1.19, 1.97, 0.115, 0.165], [1.3, 1.84, 0.1, 0.13], [1.4, 1.72, 0.09, 0.105], [1.46, 1.65, 0.075, 0.08]].map(([x, z, wy, hz]) => [...rot(x, z), wy, hz]);
  const R = loft(h, st, 0, 8);
  // muzzle (darker), the blaze down the face, eyes, ears, forelock, mane ribbon, halter straps
  const P = (x, z) => V(...((q) => [q[0], 0, q[1]])(rot(x, z)));
  for (const s of [-1, 1]) {
    const e = P(1.19, 1.99); h.box(V(e.x, s * 0.115, e.z), [0.05, 0.012, 0.034], { mi: 6 });   // eye
  }
  // (round 4) ears are separate meshes with a pivot at the base, so the set can flick them (each ear on its own)
  const ears = [-1, 1].map((s) => { const e = new MB(seed + 5 + s), ea = P(1.06, 2.11), et = P(1.02, 2.28);
    e.cyl(V(ea.x, s * 0.055, ea.z), V(et.x, s * 0.075, et.z), 0.04, 0.004, { seg: 4, mi: 0, smooth: false }); return { mb: [e, mats()], pivot: V(ea.x, s * 0.055, ea.z) }; });
  const m0 = P(1.37, 1.75), m1 = P(1.47, 1.63); h.cyl(m0, m1, 0.095, 0.078, { seg: 8, mi: 5, smooth: false });
  const b0 = P(1.17, 2.02), b1 = P(1.38, 1.74); for (const s of [-1, 1]) h.poly([V(b0.x - 0.02, 0, b0.z + 0.02), V(b1.x, 0, b1.z), V(b1.x + 0.01, s * 0.03, b1.z - 0.01), V(b0.x + 0.01, s * 0.04, b0.z)], 4);
  for (const s of [-1, 1]) {   // halter: noseband and cheek strap
    const n0 = P(1.33, 1.86), n1 = P(1.4, 1.74); h.poly([V(n0.x, s * 0.092, n0.z), V(n1.x, s * 0.085, n1.z), V(n1.x - 0.035, s * 0.085, n1.z - 0.02), V(n0.x - 0.035, s * 0.092, n0.z - 0.02)], 6);
    const c0 = P(1.11, 2.04), c1 = P(1.25, 1.84); h.poly([V(c0.x, s * 0.1, c0.z), V(c1.x, s * 0.095, c1.z), V(c1.x + 0.03, s * 0.095, c1.z + 0.01), V(c0.x + 0.03, s * 0.1, c0.z + 0.01)], 6);
  }
  // mane: a zig-zag ribbon along the crest from the poll to the withers, standing a little proud of both sides
  const crest = [[1.04, 2.13], [0.96, 2.02], [0.88, 1.92], [0.8, 1.82], [0.72, 1.72], [0.64, 1.63], [0.56, 1.56]];
  for (let i = 0; i + 1 < crest.length; i++) { const a = P(...crest[i]), c = P(...crest[i + 1]), mid = a.clone().lerp(c, 0.5);
    for (const s of [-1, 1]) h.poly([V(a.x, s * 0.03, a.z + 0.03), V(c.x, s * 0.03, c.z + 0.03), V(mid.x - 0.07, s * 0.075, mid.z - 0.09)], 2); h.poly([V(a.x, -0.03, a.z + 0.03), V(c.x, -0.03, c.z + 0.03), V(c.x, 0.03, c.z + 0.03), V(a.x, 0.03, a.z + 0.03)], 2); }
  const fl = P(1.09, 2.1), fl2 = P(1.17, 2.0); h.poly([V(fl.x, -0.05, fl.z), V(fl.x, 0.05, fl.z), V(fl2.x, 0, fl2.z)], 2);   // forelock
  const halter = P(1.38, 1.74);
  // ---------------------------------------------------------------- tail (moves): a dark tapered tube that falls in an S, plus two strands
  const tl = new MB(seed + 2), tailPivot = V(-0.9, 0, 1.4);
  loft(tl, [[-0.9, 1.42, 0.06, 0.07], [-1.0, 1.33, 0.08, 0.09], [-1.06, 1.12, 0.1, 0.09], [-1.07, 0.9, 0.095, 0.08], [-1.03, 0.68, 0.07, 0.06], [-1.0, 0.55, 0.02, 0.02]], 2, 6);
  for (const s of [-1, 1]) tl.poly([V(-1.06, s * 0.05, 1.05), V(-1.1, s * 0.07, 0.75), V(-1.08, s * 0.03, 0.6), V(-1.05, s * 0.03, 0.9)], 2);
  return { body: [b, mats()], head: [h, mats()], tail: [tl, mats()], ears, neckPivot, tailPivot, halter };
}
