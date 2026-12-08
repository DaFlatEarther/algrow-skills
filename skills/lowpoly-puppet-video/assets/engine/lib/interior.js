// Low-poly faceted interior props (saloon, offices, cabins) for the lowpoly World kit.
// Same conventions as lib/lowpoly.js: Blender coordinates (x right, y away from the camera, z up), metres, every
// face one flat tone (material colour + per-face jitter). Each function returns [MB, materials, extra?].
// Local frames: wall-mounted pieces have the wall plane at y = 0 and stick out toward -y (into the room);
// free-standing pieces stand on z = 0 with their front toward -y.
import { THREE, canvasTex } from './core.js';
import { V, RAD, MB, M, EM, FLAT, rz, rx, ry, mul, ap } from './lowpoly.js';

const basis = (u, n, w) => new THREE.Matrix3().set(u.x, n.x, w.x, u.y, n.y, w.y, u.z, n.z, w.z);

// ------------------------------------------------------------------ walls
// A wall plane covered in vertical wallpaper stripes, with rectangular holes (doors, windows) cut out.
// o: origin (V), u: unit vector along the wall, the wall spans s0..s1 along u and z0..z1 in height.
// holes: [[s0, s1, z0, z1]]; widths: stripe widths cycled; mis: material index per stripe kind.
export function stripeWall(b, { o, u, s0, s1, z0, z1, holes = [], widths = [0.27, 0.08], mis = [0, 1], jit = 0.12 }) {
  const P = widths.reduce((a, c) => a + c, 0), brk = new Set([s0, s1]);
  for (let s = s0; s < s1; ) for (const w of widths) { s += w; if (s < s1) brk.add(+s.toFixed(5)); }
  for (const h of holes) for (const e of [h[0], h[1]]) if (e > s0 && e < s1) brk.add(e);
  const xs = [...brk].sort((a, c) => a - c), Q = (s, z) => o.clone().addScaledVector(u, s).add(V(0, 0, z));
  for (let i = 0; i < xs.length - 1; i++) {
    const a = xs[i], c = xs[i + 1]; if (c - a < 1e-4) continue;
    const r = (((a + c) / 2 - s0) % P + P) % P; let idx = 0, acc = 0; for (let j = 0; j < widths.length; j++) { acc += widths[j]; if (r < acc) { idx = j; break; } }
    let segs = [[z0, z1]];
    for (const [ha, hc, hz0, hz1] of holes) if (ha <= a + 1e-6 && hc >= c - 1e-6) segs = segs.flatMap(([q0, q1]) => [[q0, Math.min(q1, hz0)], [Math.max(q0, hz1), q1]].filter(([x0, x1]) => x1 - x0 > 1e-4));
    const va = (idx ? 0.25 : -0.1) + b.u(-jit, jit);
    for (const [q0, q1] of segs) b.poly([Q(a, q0), Q(c, q0), Q(c, q1), Q(a, q1)], mis[idx % mis.length], va);
  }
}
// Vertical beadboard (wainscot) boards standing on the floor against a wall; n points into the room.
export function boardRow(b, { o, u, n, s0, s1, z0 = 0, z1 = 1.0, w = 0.13, t = 0.025, skip = [], mi = 0 }) {
  const Mb = basis(u, n, V(0, 0, 1));
  for (let s = s0 + w / 2; s < s1 - w / 2 + 1e-6; s += w) {
    if (skip.some(([a, c]) => s + w / 2 > a && s - w / 2 < c)) continue;
    b.box(o.clone().addScaledVector(u, s).addScaledVector(n, t / 2).add(V(0, 0, (z0 + z1) / 2)), [w - 0.01, t, z1 - z0], { M: Mb, bevel: 0.004, mi });
  }
}
// A horizontal moulding (chair rail, baseboard, crown) along a wall, split around gaps.
export function moulding(b, { o, u, n, s0, s1, z, h, t, gaps = [], mi = 0 }) {
  const Mb = basis(u, n, V(0, 0, 1)); let runs = [[s0, s1]];
  for (const [a, c] of gaps) runs = runs.flatMap(([x0, x1]) => [[x0, Math.min(x1, a)], [Math.max(x0, c), x1]].filter(([p, q]) => q - p > 0.02));
  for (const [a, c] of runs) b.box(o.clone().addScaledVector(u, (a + c) / 2).addScaledVector(n, t / 2).add(V(0, 0, z)), [c - a, t, h], { M: Mb, bevel: Math.min(0.012, t * 0.3), mi });
}
// Plank floor: boards along y, staggered joints, dark seams (the gaps show the dark sub-floor).
export function plankFloor(seed, { x0, x1, y0, y1, w = 0.2, gap = 0.012, len = [1.2, 3.0] }) {
  const b = new MB(seed);
  b.poly([V(x0, y0, -0.004), V(x1, y0, -0.004), V(x1, y1, -0.004), V(x0, y1, -0.004)], 1, 0);
  for (let x = x0; x < x1 - 1e-6; x += w) {
    let y = y0 - b.u(0, len[1]);
    while (y < y1) { const L = b.u(len[0], len[1]), ya = Math.max(y, y0), yb = Math.min(y + L - gap, y1); if (yb - ya > 0.05)
      b.poly([V(x + gap / 2, ya, 0), V(Math.min(x + w, x1) - gap / 2, ya, 0), V(Math.min(x + w, x1) - gap / 2, yb, 0), V(x + gap / 2, yb, 0)], 0, b.u(-1, 1));
      y += L; }
  }
  return b;
}

// ------------------------------------------------------------------ furniture
export function roundTable(seed, r = 0.55, h = 0.62, wood = '#7a4a2c', dark = '#55311f') {
  const b = new MB(seed);
  b.cyl(V(0, 0, h - 0.045), V(0, 0, h), r, r, { seg: 14, mi: 0, smooth: false });
  b.cyl(V(0, 0, h - 0.13), V(0, 0, h - 0.045), r - 0.08, r - 0.08, { seg: 14, mi: 1, smooth: false });
  b.lathe([[0.075, 0.07], [0.05, 0.16], [0.07, 0.24], [0.04, 0.32], [0.04, h - 0.24], [0.065, h - 0.18], [0.1, h - 0.13]], { seg: 8, mi: 1, smooth: false });
  for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 2 + Math.PI / 4; b.box(V(Math.cos(a) * 0.2, Math.sin(a) * 0.2, 0.04), [0.4, 0.07, 0.08], { M: rz(a), bevel: 0.012, mi: 1 }); }
  return [b, [M(wood, { var: 0.08 }), M(dark, { var: 0.08 })]];
}
// chair: seat centred on the origin, front toward -y, back at +y
export function chair(seed, wood = '#6a3f26', dark = '#4e2d1b') {
  const b = new MB(seed), sh = 0.42, sw = 0.42, sd = 0.4;
  b.box(V(0, 0, sh - 0.02), [sw, sd, 0.04], { bevel: 0.008, mi: 0 });
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) b.box(V(sx * (sw / 2 - 0.03), sy * (sd / 2 - 0.03), (sh - 0.04) / 2), [0.035, 0.035, sh - 0.04], { bevel: 0.006, mi: 1 });
  for (const sx of [-1, 1]) b.box(V(sx * (sw / 2 - 0.03), sd / 2 - 0.03, sh + 0.24), [0.038, 0.038, 0.48], { bevel: 0.006, mi: 1 });
  b.box(V(0, sd / 2 - 0.03, sh + 0.44), [sw - 0.02, 0.035, 0.09], { bevel: 0.008, mi: 0 });
  for (const x of [-0.1, 0, 0.1]) b.box(V(x, sd / 2 - 0.03, sh + 0.2), [0.03, 0.02, 0.36], { bevel: 0.005, mi: 1 });
  for (const sy of [-1, 1]) b.box(V(0, sy * (sd / 2 - 0.03), 0.14), [sw - 0.08, 0.022, 0.025], { mi: 1 });
  return [b, [M(wood, { var: 0.08 }), M(dark, { var: 0.08 })]];
}
export function stool(seed, h = 0.5, wood = '#5a3522') {
  const b = new MB(seed);
  b.cyl(V(0, 0, h - 0.05), V(0, 0, h), 0.17, 0.17, { seg: 10, mi: 0, smooth: false });
  for (let i = 0; i < 3; i++) { const a = (2 * Math.PI * i) / 3 + 0.3; b.cyl(V(Math.cos(a) * 0.17, Math.sin(a) * 0.17, 0), V(Math.cos(a) * 0.09, Math.sin(a) * 0.09, h - 0.05), 0.02, null, { seg: 5, mi: 0 }); }
  return [b, [M(wood, { var: 0.08 })]];
}
// bar counter: length L along x, front face toward -y, brass foot rail in front
export function barCounter(seed, L = 4.6, D = 0.65, H = 0.95) {
  const b = new MB(seed), fy = -D / 2 + 0.03;
  b.box(V(0, 0, H / 2 - 0.03), [L - 0.04, D - 0.06, H - 0.06], { mi: 0 });
  b.box(V(0, -0.01, H - 0.03), [L + 0.1, D + 0.08, 0.06], { bevel: 0.02, mi: 2 });
  b.box(V(0, fy - 0.03, 0.07), [L - 0.02, 0.06, 0.14], { bevel: 0.01, mi: 2 });
  b.box(V(0, fy - 0.025, H - 0.1), [L - 0.02, 0.05, 0.08], { bevel: 0.01, mi: 1 });
  const n = Math.max(2, Math.round(L / 0.62)), pw = L / n;
  for (let i = 0; i < n; i++) { const x = -L / 2 + pw * (i + 0.5); b.box(V(x, fy - 0.02, 0.5), [pw - 0.17, 0.04, 0.5], { bevel: 0.015, mi: 1 }); }
  for (let i = 0; i <= n; i++) b.box(V(-L / 2 + pw * i, fy - 0.025, 0.5), [0.08, 0.05, 0.72], { bevel: 0.01, mi: 0 });
  const ry_ = fy - 0.2;
  b.cyl(V(-L / 2 + 0.05, ry_, 0.17), V(L / 2 - 0.05, ry_, 0.17), 0.026, null, { seg: 8, mi: 3, smooth: false });
  for (let x = -L / 2 + 0.35; x < L / 2; x += 1.2) b.box(V(x, (ry_ + fy) / 2, 0.17), [0.035, fy - ry_, 0.035], { mi: 3 });
  return [b, [M('#6a2e22', { var: 0.06 }), M('#5a261c', { var: 0.07 }), M('#3c1c14', { var: 0.05 }), M('#c99a45', { var: 0.05 })]];
}
// back bar against a wall (wall at y = 0): cabinet, counter, mirror bays with shelves between columns, crown
export function backBar(seed, L = 4.6, top = 2.55) {
  const b = new MB(seed), D = 0.5, H0 = 0.95, nb = 3, bw = L / nb, shelves = [];
  b.box(V(0, -D / 2, H0 / 2), [L, D, H0], { mi: 0 });
  b.box(V(0, -D / 2 - 0.02, H0 + 0.02), [L + 0.06, D + 0.08, 0.04], { bevel: 0.012, mi: 2 });
  for (let i = 0; i < nb * 2; i++) { const x = -L / 2 + (bw / 2) * (i + 0.5); b.box(V(x, -D - 0.015, H0 / 2 + 0.02), [bw / 2 - 0.12, 0.03, H0 - 0.3], { bevel: 0.012, mi: 1 }); }
  for (let i = 0; i <= nb; i++) b.box(V(-L / 2 + bw * i, -0.13, (H0 + 0.04 + top) / 2), [0.14, 0.26, top - H0 - 0.04], { bevel: 0.02, mi: 0 });
  for (let i = 0; i < nb; i++) {
    const xc = -L / 2 + bw * (i + 0.5), xa = xc - bw / 2 + 0.07, xb = xc + bw / 2 - 0.07, za = H0 + 0.08, zb = top - 0.1;
    b.poly([V(xa, -0.012, za), V(xb, -0.012, za), V(xb, -0.012, zb), V(xa, -0.012, zb)], 4, 0);
    for (const [s, w] of [[0.18, 0.16], [0.42, 0.06]]) { const x0 = xa + (xb - xa) * s; b.poly([V(x0, -0.014, za), V(x0 + w, -0.014, za), V(x0 + w + 0.35, -0.014, zb), V(x0 + 0.35, -0.014, zb)], 5, 0); }
    for (const z of [1.45, 1.92]) { b.box(V(xc, -0.11, z), [bw - 0.14, 0.2, 0.025], { mi: 2 }); shelves.push([xc, bw - 0.24, z + 0.0125]); }
  }
  b.box(V(0, -0.16, top + 0.05), [L + 0.2, 0.32, 0.1], { bevel: 0.02, mi: 2 });
  b.box(V(0, -0.18, top - 0.02), [L + 0.06, 0.28, 0.05], { bevel: 0.01, mi: 1 });
  return [b, [M('#4a2a1d', { var: 0.06 }), M('#5a3424', { var: 0.07 }), M('#3c1c14', { var: 0.05 }), M('#c99a45', { var: 0.05 }), M('#6f8a96', { var: 0.02 }), M('#93aab3', { var: 0.02 })], { counterZ: H0 + 0.04, shelves, depth: D }];
}
// bottle standing at p (base centre); kind 0 whiskey (long neck), 1 squat; mi glass, labelMi optional
export function bottleInto(b, p, { h = 0.3, r = 0.04, kind = 0, mi = 0, labelMi = null } = {}) {
  const prof = kind === 1 ? [[r, 0], [r, h * 0.55], [r * 0.95, h * 0.62], [r * 0.38, h * 0.72], [r * 0.3, h * 0.94], [r * 0.36, h]] : [[r, 0], [r, h * 0.6], [r * 0.55, h * 0.71], [r * 0.3, h * 0.78], [r * 0.3, h * 0.96], [r * 0.36, h]];
  b.lathe(prof, { seg: 8, loc: p, mi, smooth: false });
  if (labelMi != null) b.lathe([[r * 1.04, h * 0.18], [r * 1.04, h * 0.44]], { seg: 8, loc: p, mi: labelMi, cap_top: false, cap_bot: false, smooth: false });
}
export function tumblerInto(b, p, { mi = 0, fillMi = null, fill = 0.5 } = {}) {
  b.lathe([[0.03, 0], [0.034, 0.005], [0.037, 0.085]], { seg: 8, loc: p, mi, cap_top: false, smooth: false });
  if (fillMi != null) b.lathe([[0.031, 0.006], [0.033, 0.006 + 0.07 * fill]], { seg: 8, loc: p, mi: fillMi, smooth: false });
}
export function piano(seed) {
  const b = new MB(seed), W = 1.5;
  b.box(V(0, -0.21, 0.06), [W, 0.42, 0.12], { bevel: 0.01, mi: 1 });
  b.box(V(0, -0.2, 0.68), [W - 0.04, 0.4, 1.12], { bevel: 0.02, mi: 0 });
  b.box(V(0, -0.21, 1.27), [W + 0.06, 0.46, 0.06], { bevel: 0.015, mi: 1 });
  b.box(V(0, -0.465, 0.72), [W - 0.04, 0.13, 0.06], { mi: 0 });
  b.box(V(0, -0.47, 0.765), [W - 0.16, 0.11, 0.03], { mi: 2 });
  for (let k = 0; k < 36; k++) { if ([2, 6].includes(k % 7)) continue; b.box(V(-0.645 + k * 0.0368 + 0.018, -0.445, 0.79), [0.018, 0.065, 0.022], { mi: 3, va: 0 }); }
  b.box(V(0, -0.41, 1.0), [W - 0.2, 0.02, 0.3], { bevel: 0.01, mi: 1 });
  for (const sx of [-1, 1]) { b.box(V(sx * (W / 2 - 0.08), -0.48, 0.345), [0.08, 0.08, 0.69], { bevel: 0.015, mi: 1 }); b.box(V(sx * (W / 2 - 0.06), -0.3, 0.72), [0.05, 0.36, 0.1], { bevel: 0.01, mi: 1 }); }
  for (const x of [-0.08, 0.08]) b.box(V(x, -0.44, 0.13), [0.05, 0.06, 0.012], { mi: 4 });
  for (const x of [-0.45, 0.45]) b.box(V(x, -0.405, 1.0), [0.18, 0.012, 0.05], { mi: 4 });
  return [b, [M('#3a241b', { var: 0.05 }), M('#4f3125', { var: 0.05 }), M('#efe6d0', { var: 0.02 }), M('#1c1513', { var: 0.02 }), M('#c99a45', { var: 0.04 })]];
}

// ------------------------------------------------------------------ lights (glass parts are emissive: k = display level, gk = bloom gain)
// oil lamp hanging from a ceiling point (origin), chain `drop` m long; returns the light position (inside the chimney)
export function hangingLamp(seed, drop = 2.6, shade = '#3f5a48') {
  const b = new MB(seed), z = -drop;
  b.cyl(V(0, 0, -0.03), V(0, 0, 0), 0.09, 0.09, { seg: 8, mi: 1, smooth: false });
  b.cyl(V(0, 0, -0.03), V(0, 0, z + 0.62), 0.009, null, { seg: 4, mi: 1, cap: false });
  for (let k = 0; k < 3; k++) { const a = (2 * Math.PI * k) / 3; b.cyl(V(0, 0, z + 0.62), V(Math.cos(a) * 0.2, Math.sin(a) * 0.2, z + 0.42), 0.005, null, { seg: 3, mi: 1, cap: false }); }
  b.lathe([[0.1, z + 0.48], [0.2, z + 0.42], [0.34, z + 0.3], [0.36, z + 0.27]], { seg: 12, mi: 0, smooth: false, cap_top: false, cap_bot: false });
  b.lathe([[0.355, z + 0.275], [0.33, z + 0.3], [0.19, z + 0.415], [0.095, z + 0.47]], { seg: 12, mi: 4, smooth: false, cap_top: false, cap_bot: false });
  b.cyl(V(0, 0, z + 0.47), V(0, 0, z + 0.5), 0.1, 0.1, { seg: 12, mi: 0, smooth: false });
  b.lathe([[0.0, z + 0.02], [0.07, z + 0.03], [0.1, z + 0.09], [0.075, z + 0.15], [0.035, z + 0.18]], { seg: 10, mi: 1, smooth: false });
  b.lathe([[0.035, z + 0.18], [0.055, z + 0.22], [0.058, z + 0.27], [0.04, z + 0.33], [0.03, z + 0.4]], { seg: 10, mis: [2, 2, 3, 3], mi: 2, smooth: false });
  return [b, [M(shade, { var: 0.04 }), M('#b8893c', { var: 0.04 }), EM('#ffe7b8', 1, { gk: 0.9 }), EM('#f5c98a', 0.92, { gk: 0.6 }), EM('#e8b878', 0.78, { gk: 0.25 })], V(0, 0, z + 0.24)];
}
// wall sconce, wall plane at y = 0; returns the light position
export function sconce(seed) {
  const b = new MB(seed);
  b.box(V(0, -0.015, 0), [0.11, 0.03, 0.22], { bevel: 0.01, mi: 0 });
  b.cyl(V(0, -0.03, -0.05), V(0, -0.17, -0.05), 0.012, null, { seg: 6, mi: 0 });
  b.lathe([[0.02, -0.09], [0.05, -0.07], [0.04, -0.04]], { seg: 8, loc: V(0, -0.18, 0), mi: 0, smooth: false });
  b.lathe([[0.03, -0.04], [0.045, 0.0], [0.042, 0.08], [0.028, 0.12]], { seg: 8, loc: V(0, -0.18, 0), mi: 1, smooth: false });
  return [b, [M('#c99a45', { var: 0.04 }), EM('#ffe2ae', 1, { gk: 0.8 })], V(0, -0.18, 0.03)];
}

// ------------------------------------------------------------------ doors, windows, wall dressing
// one batwing leaf: hinge at the origin, the leaf extends along +x*flip, bottom at z0
export function batwingLeaf(seed, w = 0.78, flip = 1, z0 = 0.45, hgt = 1.2) {
  const b = new MB(seed), X = (t) => flip * t, top = z0 + hgt;
  for (const t of [0.035, w - 0.035]) b.box(V(X(t), 0, z0 + hgt / 2 - (t > w / 2 ? 0.1 : 0)), [0.07, 0.04, hgt - (t > w / 2 ? 0.2 : 0)], { bevel: 0.008, mi: 0 });
  for (const z of [z0 + 0.04, z0 + 0.62]) b.box(V(X(w / 2), 0, z), [w - 0.1, 0.035, 0.08], { bevel: 0.006, mi: 0 });
  for (let z = z0 + 0.13; z < z0 + 0.56; z += 0.075) b.box(V(X(w / 2), 0, z), [w - 0.1, 0.012, 0.06], { M: rx(RAD(35)), mi: 1 });
  const pts = []; for (let i = 0; i <= 8; i++) { const t = i / 8; pts.push(V(X(0.035 + (w - 0.07) * t), 0, top - 0.2 * t * t - 0.04 * Math.sin(Math.PI * t))); }
  b.poly([V(X(0.035), 0, z0 + 0.66), V(X(w - 0.035), 0, z0 + 0.66), ...pts.slice().reverse()], 1, 0.1);
  return [b, [M('#7c5434', { var: 0.06 }), M('#5d3c25', { var: 0.06 })]];
}
// casing around an opening in a wall plane (u along wall, n into the room); s0..s1, z0..z1
export function casing(b, { o, u, n, s0, s1, z0, z1, w = 0.12, t = 0.04, sill = false, mi = 0, head = true }) {
  const Mb = basis(u, n, V(0, 0, 1)), P = (s, z, d = t / 2) => o.clone().addScaledVector(u, s).addScaledVector(n, d).add(V(0, 0, z));
  for (const s of [s0 - w / 2, s1 + w / 2]) b.box(P(s, (z0 + z1 + (head ? w : 0)) / 2), [w, t, z1 - z0 + (head ? w : 0)], { M: Mb, bevel: 0.008, mi });
  if (head) b.box(P((s0 + s1) / 2, z1 + w / 2 + 0.03), [s1 - s0 + 2 * w + 0.08, t + 0.02, w + 0.06], { M: Mb, bevel: 0.01, mi });
  if (sill) b.box(P((s0 + s1) / 2, z0 - 0.03, t / 2 + 0.03), [s1 - s0 + 2 * w + 0.06, t + 0.08, 0.06], { M: Mb, bevel: 0.01, mi });
}
// a closed panel door on a wall (wall plane at y = 0), bottom at z = 0, numbered plate optional
export function panelDoor(seed, w = 0.9, h = 2.05, wood = '#6b4329') {
  const b = new MB(seed);
  b.box(V(0, -0.02, h / 2), [w, 0.04, h], { mi: 0 });
  for (const [z, hh] of [[h * 0.27, h * 0.36], [h * 0.72, h * 0.4]]) for (const sx of [-1, 1]) b.box(V(sx * w * 0.22, -0.045, z), [w * 0.32, 0.015, hh], { bevel: 0.01, mi: 1 });
  b.box(V(w / 2 - 0.1, -0.06, h * 0.48), [0.03, 0.03, 0.03], { mi: 2 });
  b.box(V(0, -0.045, h * 0.52), [0.16, 0.012, 0.09], { mi: 2 });
  for (const s of [-1, 1]) b.box(V(s * (w / 2 + 0.05), -0.02, (h + 0.08) / 2), [0.1, 0.04, h + 0.08], { bevel: 0.008, mi: 3 });
  b.box(V(0, -0.02, h + 0.08), [w + 0.26, 0.05, 0.12], { bevel: 0.01, mi: 3 });
  return [b, [M(wood, { var: 0.06 }), M('#7d5233', { var: 0.06 }), M('#c99a45', { var: 0.04 }), M('#3f2419', { var: 0.05 })]];
}
// tall-case clock (wall at y = 0); the pendulum is a separate animated piece: clockPendulum()
export function tallClock(seed) {
  const b = new MB(seed);
  b.box(V(0, -0.16, 0.16), [0.52, 0.32, 0.32], { bevel: 0.015, mi: 0 });
  b.box(V(0, -0.14, 0.86), [0.4, 0.26, 1.08], { bevel: 0.012, mi: 0 });
  b.poly([V(-0.11, -0.271, 0.5), V(0.11, -0.271, 0.5), V(0.11, -0.271, 1.24), V(-0.11, -0.271, 1.24)], 3, 0);
  b.box(V(0, -0.16, 1.68), [0.52, 0.32, 0.56], { bevel: 0.015, mi: 0 });
  b.box(V(0, -0.17, 2.0), [0.6, 0.34, 0.08], { bevel: 0.015, mi: 1 });
  b.cyl(V(0, -0.32, 1.68), V(0, -0.33, 1.68), 0.18, null, { seg: 16, mi: 2, smooth: false });
  for (let i = 0; i < 12; i++) { const a = (i * Math.PI) / 6; b.box(V(Math.sin(a) * 0.145, -0.335, 1.68 + Math.cos(a) * 0.145), [0.012, 0.006, i % 3 ? 0.025 : 0.04], { M: ry(-a), mi: 3 }); }
  for (const [a, L] of [[RAD(-60), 0.08], [RAD(70), 0.12]]) b.box(V(Math.sin(a) * L / 2, -0.338, 1.68 + Math.cos(a) * L / 2), [0.012, 0.006, L], { M: ry(-a), mi: 3 });
  return [b, [M('#5b3624', { var: 0.06 }), M('#3f2419', { var: 0.05 }), M('#eadfc4', { var: 0.02 }), M('#1e1612', { var: 0.02 })]];
}
export function clockPendulum(seed) {
  const b = new MB(seed);
  b.cyl(V(0, 0, 0), V(0, 0, -0.55), 0.006, null, { seg: 4, mi: 0 });
  b.cyl(V(0, 0.004, -0.55), V(0, -0.006, -0.55), 0.06, null, { seg: 12, mi: 0, smooth: false });
  return [b, [M('#c99a45', { var: 0.03 })]];
}
// staircase rising along +y against a wall at x0 (open side at x1): steps, nosings, stringer, balusters, handrail
export function stairs(seed, { x0, x1, y0, y1, H, n = 16 }) {
  const b = new MB(seed), run = (y1 - y0) / n, rise = H / n, xm = (x0 + x1) / 2;
  for (let i = 0; i < n; i++) {
    const ya = y0 + i * run, zt = rise * (i + 1);
    b.box(V(xm, ya + run / 2, zt / 2 - 0.015), [x1 - x0, run, zt - 0.03], { mi: 0 });
    b.box(V(xm + 0.015, ya + run / 2 - 0.015, zt - 0.015), [x1 - x0 + 0.03, run + 0.03, 0.03], { bevel: 0.006, mi: 1 });
  }
  const L = Math.hypot(y1 - y0, H), ang = Math.atan2(H, y1 - y0);
  b.box(V(x1 + 0.03, (y0 + y1) / 2 + 0.02, H / 2 - 0.02), [0.05, L, 0.28], { M: rx(ang), mi: 2 });
  for (let i = 0; i < n; i += 1) { const ya = y0 + (i + 0.5) * run, zt = rise * (i + 1); b.cyl(V(x1 - 0.06, ya, zt), V(x1 - 0.06, ya, zt + 0.82), 0.016, null, { seg: 5, mi: 2 }); }
  b.box(V(x1 - 0.06, y0 + 0.13, 0.55), [0.1, 0.1, 1.1], { bevel: 0.015, mi: 2 });
  b.cyl(V(x1 - 0.06, y0 + 0.13, 1.1), V(x1 - 0.06, y1, H + 0.86), 0.03, null, { seg: 6, mi: 2, smooth: false });
  return [b, [M('#5e3a26', { var: 0.08 }), M('#7a4c30', { var: 0.08 }), M('#4a2c1d', { var: 0.06 })]];
}
// gallery / balcony along a back wall: slab, fascia, joists, railing (posts down to the floor are added separately)
export function balcony(seed, { x0, x1, yF, yB, z, railFrom = null }) {
  const b = new MB(seed), xm = (x0 + x1) / 2;
  b.box(V(xm, (yF + yB) / 2, z - 0.07), [x1 - x0, yB - yF, 0.14], { mi: 0 });
  b.box(V(xm, yF + 0.05, z - 0.2), [x1 - x0, 0.1, 0.4], { bevel: 0.015, mi: 1 });
  b.box(V(xm, yF - 0.015, z - 0.42), [x1 - x0, 0.14, 0.06], { bevel: 0.012, mi: 2 });
  for (let x = x0 + 0.35; x < x1 - 0.2; x += 0.7) b.box(V(x, (yF + 0.1 + yB) / 2, z - 0.21), [0.09, yB - yF - 0.1, 0.14], { mi: 2 });
  const r0 = railFrom ?? x0;
  b.box(V((r0 + x1) / 2, yF + 0.06, z + 0.07), [x1 - r0, 0.1, 0.06], { bevel: 0.01, mi: 1 });
  b.box(V((r0 + x1) / 2, yF + 0.06, z + 0.96), [x1 - r0 + 0.04, 0.12, 0.07], { bevel: 0.015, mi: 1 });
  for (let x = r0 + 0.12; x < x1 - 0.05; x += 0.17) b.cyl(V(x, yF + 0.06, z + 0.1), V(x, yF + 0.06, z + 0.925), 0.017, null, { seg: 5, mi: 2 });
  for (let x = r0 + 0.05; x <= x1 + 1e-6; x += (x1 - r0 - 0.1) / Math.max(1, Math.round((x1 - r0) / 2.4))) b.box(V(Math.min(x, x1 - 0.05), yF + 0.06, z + 0.55), [0.09, 0.11, 1.1], { bevel: 0.015, mi: 1 });
  return [b, [M('#5a3826', { var: 0.06 }), M('#6d4630', { var: 0.07 }), M('#4a2c1d', { var: 0.06 })]];
}
export function spittoon(seed) {
  const b = new MB(seed);
  b.lathe([[0.0, 0], [0.12, 0.005], [0.15, 0.08], [0.1, 0.16], [0.08, 0.18], [0.13, 0.22], [0.11, 0.225]], { seg: 10, mi: 0, smooth: false, cap_top: false });
  return [b, [M('#b8893c', { var: 0.05 })]];
}
export function antlers(seed) {   // wall at y = 0
  const b = new MB(seed);
  b.box(V(0, -0.03, 0), [0.24, 0.06, 0.3], { bevel: 0.02, mi: 1 });
  for (const sd of [-1, 1]) {
    const P = (x, z) => V(sd * x, -0.09, z);
    b.tube([P(0.05, 0.02), P(0.22, 0.12), P(0.38, 0.3), P(0.46, 0.52)], 0.022, { mi: 0 });
    b.tube([P(0.22, 0.12), P(0.2, 0.32)], 0.016, { mi: 0 }); b.tube([P(0.38, 0.3), P(0.32, 0.48)], 0.014, { mi: 0 }); b.tube([P(0.38, 0.3), P(0.55, 0.36)], 0.014, { mi: 0 });
  }
  return [b, [M('#e6dcc4', { var: 0.04 }), M('#4a2c1d', { var: 0.05 })]];
}
// framed picture whose canvas is a few flat painted polygons (no texture): night landscape
export function framedPainting(seed, w = 0.9, h = 0.6) {
  const b = new MB(seed);
  b.box(V(0, -0.025, 0), [w + 0.12, 0.05, h + 0.12], { bevel: 0.015, mi: 0 });
  const Q = (x, z, d = -0.052) => V(x, d, z), X = (t) => -w / 2 + w * t, Z = (t) => -h / 2 + h * t;
  b.poly([Q(X(0), Z(0)), Q(X(1), Z(0)), Q(X(1), Z(1)), Q(X(0), Z(1))], 1, 0);
  b.poly([Q(X(0), Z(0.3), -0.054), Q(X(0.3), Z(0.62), -0.054), Q(X(0.48), Z(0.48), -0.054), Q(X(0.7), Z(0.78), -0.054), Q(X(1), Z(0.42), -0.054), Q(X(1), Z(0), -0.054), Q(X(0), Z(0), -0.054)], 2, 0);
  b.poly([Q(X(0), Z(0), -0.056), Q(X(1), Z(0), -0.056), Q(X(1), Z(0.22), -0.056), Q(X(0.5), Z(0.3), -0.056), Q(X(0), Z(0.2), -0.056)], 3, 0);
  return [b, [M('#a07a3a', { var: 0.05 }), M('#c98a5a', { var: 0 }), M('#7a5a6a', { var: 0 }), M('#5a4a3a', { var: 0 })]];
}
// rug: border, band and field as flat polygons lying on the floor
export function rug(seed, w = 4.0, d = 2.6) {
  const b = new MB(seed), R = (x0, y0, x1, y1, z, mi) => b.poly([V(x0, y0, z), V(x1, y0, z), V(x1, y1, z), V(x0, y1, z)], mi, 0);
  R(-w / 2, -d / 2, w / 2, d / 2, 0.004, 0); R(-w / 2 + 0.12, -d / 2 + 0.12, w / 2 - 0.12, d / 2 - 0.12, 0.006, 1); R(-w / 2 + 0.18, -d / 2 + 0.18, w / 2 - 0.18, d / 2 - 0.18, 0.008, 2);
  const D = (cx, cy, rx_, ry_, z, mi) => b.poly([V(cx - rx_, cy, z), V(cx, cy - ry_, z), V(cx + rx_, cy, z), V(cx, cy + ry_, z)], mi, 0);
  D(0, 0, 0.9, 0.6, 0.01, 0); D(0, 0, 0.6, 0.4, 0.012, 1); D(0, 0, 0.25, 0.17, 0.014, 3);
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) D(sx * (w / 2 - 0.55), sy * (d / 2 - 0.45), 0.16, 0.11, 0.01, 1);
  for (let i = 0; i < 14; i++) { const x = -w / 2 + 0.3 + (i * (w - 0.6)) / 13; for (const sy of [-1, 1]) D(x, sy * (d / 2 - 0.06), 0.035, 0.035, 0.008, 1); }
  return [b, [M('#4d1c1e', { var: 0.02 }), M('#c99a48', { var: 0.02 }), M('#8a2e2c', { var: 0.02 }), M('#2f4f5a', { var: 0.02 })]];
}

// ------------------------------------------------------------------ crisp canvas textures (flat colours, no gradients)
export function posterTex(seed = 1, o = {}) {
  return canvasTex(512, 704, (g, w, h) => {
    g.fillStyle = o.paper || '#e2d2aa'; g.fillRect(0, 0, w, h); g.strokeStyle = '#3a2618'; g.lineWidth = 8; g.strokeRect(22, 22, w - 44, h - 44);
    g.fillStyle = '#3a2618'; g.textAlign = 'center'; g.font = 'bold 104px Georgia, "Times New Roman", serif'; g.fillText(o.title || 'WANTED', w / 2, 140);
    g.fillRect(56, 162, w - 112, 6); g.fillStyle = '#cdb98e'; g.fillRect(136, 196, 240, 232); g.strokeRect(136, 196, 240, 232);
    g.fillStyle = '#4a3322'; g.beginPath(); g.ellipse(256, 336, 58, 70, 0, 0, Math.PI * 2); g.fill(); g.beginPath(); g.ellipse(256, 280, 112, 20, 0, 0, Math.PI * 2); g.fill(); g.fillRect(204, 222, 104, 60);
    g.beginPath(); g.moveTo(150, 428); g.quadraticCurveTo(256, 366, 362, 428); g.fill();
    g.fillStyle = '#3a2618'; g.font = 'bold 50px Georgia, serif'; g.fillText(o.name || ['DEAD OR ALIVE', 'OUTLAW', 'BANK ROBBER'][seed % 3], w / 2, 506);
    g.font = 'bold 76px Georgia, serif'; g.fillText('$' + (o.reward || [500, 1000, 250, 5000][seed % 4]), w / 2, 600); g.font = 'italic 30px Georgia, serif'; g.fillText('REWARD', w / 2, 648);
  });
}
export function signTex(text, o = {}) {
  return canvasTex(1024, 256, (g, w, h) => {
    g.fillStyle = o.bg || '#2a1710'; g.fillRect(0, 0, w, h); g.strokeStyle = o.fg || '#d6a957'; g.lineWidth = 10; g.strokeRect(20, 20, w - 40, h - 40);
    g.fillStyle = o.fg || '#d6a957'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `bold ${o.size || 136}px Georgia, serif`; g.fillText(text, w / 2, h / 2 + 8);
  });
}
// a textured flat card (poster, sign face) as a mesh in three.js coordinates; normal along +z before rotation
export function texCard(parent, tex, w, h, pos, ryRad = 0, o = {}) {
  tex.anisotropy = 16;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex, transparent: !!o.transparent }));
  m.position.set(...pos); m.rotation.set(0, ryRad, o.rz || 0); m.receiveShadow = true; m.castShadow = false; parent.add(m); return m;
}
