// Snow-set props for the low-poly kit: log cabins, snow-laden pines, snow sheets / caps, firewood, sled, mine portal,
// rails, mine cart, split-rail fences, a covered wagon under snow, chimney smoke and falling snow.
// Same conventions as lowpoly.js: geometry is built with MB in Blender coordinates (x right, y away, z up) and
// returned as [mb, mats, info?] for World.add; every face gets one flat tone. `info` carries anchor points in the
// prop's local space (windows, chimney flues, lantern, door, footprint) so the set can hang lights and smoke on them.
import { THREE, rng, softDiscTex } from './core.js';
import { V, RAD, MB, M, EM, FLAT, rz, rx, ap, lanternInto, lanternMats, crate, barrel, rock } from './lowpoly.js';

export const SNOW = '#dfe5ee';
export const snowM = (c = SNOW) => M(c, { var: 0.02 });
const lerpV = (a, b, t) => a.clone().lerp(b, t);
function nrm(pts) { const n = V(); for (let i = 0; i < pts.length; i++) { const a = pts[i], b = pts[(i + 1) % pts.length]; n.x += (a.y - b.y) * (a.z + b.z); n.y += (a.z - b.z) * (a.x + b.x); n.z += (a.x - b.x) * (a.y + b.y); } return n.lengthSq() > 1e-20 ? n.normalize() : V(0, 0, 1); }
// rotation whose x axis follows d (z kept as close to up as possible)
function alongM(d) { const x = d.clone().normalize(), up = Math.abs(x.z) > 0.95 ? V(1, 0, 0) : V(0, 0, 1), y = up.clone().cross(x).normalize(), z = x.clone().cross(y).normalize(); return new THREE.Matrix3().set(x.x, y.x, z.x, x.y, y.y, z.y, x.z, y.z, z.z); }
export function bboxOf(b) { const lo = V(1e9, 1e9, 1e9), hi = V(-1e9, -1e9, -1e9); for (const p of b.v) { lo.min(p); hi.max(p); } return [lo, hi]; }

// Turn every face of `b` (from face index `from`) whose normal points up into snow (material index mi).
export function snowify(b, mi, thr = 0.5, o = {}) {
  const R = rng(o.seed ?? 5), jit = o.jit ?? 0.08;
  for (let f = o.from ?? 0; f < b.f.length; f++) { if (o.only != null && b.mi[f] !== o.only) continue; const n = nrm(b.f[f].map((i) => b.v[i])); if (n.z > thr + (R() - 0.5) * 2 * jit) { b.mi[f] = mi; b.sm[f] = false; } }
}

// A sheet of snow lying on a flat surface patch [0,lu] x [0,lw] of the frame (O origin, U and W in-plane unit axes,
// N the surface normal). Height rounds off toward the free edges; it overhangs by ou / ow0 / ow1, and the edge at
// w = 0 can droop (lip) like a cornice on an eave. full: edges kept at full thickness ('u0','u1','w0','w1').
export function snowSheet(b, O, U, W, N, lu, lw, thick, o = {}) {
  const mi = o.mi ?? 0, cell = o.cell ?? 0.3, ou = o.ou ?? 0.03, ow0 = o.ow0 ?? 0.03, ow1 = o.ow1 ?? 0.03, lip = o.lip ?? 0, full = o.full || [];
  const u0 = -ou, u1 = lu + ou, w0 = -ow0, w1 = lw + ow1, nu = Math.max(2, Math.round((u1 - u0) / cell)), nw = Math.max(2, Math.round((w1 - w0) / cell));
  const round = o.round ?? thick * 1.8, R = b.R, base = o.base ?? -0.012;
  const P = (u, w, n) => O.clone().addScaledVector(U, u).addScaledVector(W, w).addScaledVector(N, n);
  const G = [];
  for (let i = 0; i <= nu; i++) { const row = []; for (let j = 0; j <= nw; j++) {
    let u = u0 + ((u1 - u0) * i) / nu, w = w0 + ((w1 - w0) * j) / nw;
    if (i > 0 && i < nu) u += (R() - 0.5) * 0.4 * ((u1 - u0) / nu); if (j > 0 && j < nw) w += (R() - 0.5) * 0.4 * ((w1 - w0) / nw);
    const du = Math.min(full.includes('u0') ? 9 : u - u0, full.includes('u1') ? 9 : u1 - u), dw = Math.min(full.includes('w0') ? 9 : w - w0, full.includes('w1') ? 9 : w1 - w);
    const edge = i === 0 || i === nu || j === 0 || j === nw, k = Math.sqrt(Math.min(1, Math.min(du, dw) / round));
    let n = edge && !((full.includes('u0') && i === 0) || (full.includes('u1') && i === nu) || (full.includes('w1') && j === nw)) ? thick * 0.1 : thick * (0.15 + 0.85 * k) * (1 + (R() - 0.5) * 0.22);
    if (w < 0 && lip) n -= lip * Math.pow(-w / ow0, 1.6);
    row.push(P(u, w, n)); } G.push(row); }
  const va = () => R() * 0.6 - 0.3;
  for (let i = 0; i < nu; i++) for (let j = 0; j < nw; j++) { const a = G[i][j], c = G[i + 1][j], d = G[i + 1][j + 1], e = G[i][j + 1];
    if ((i + j) % 2) { b.poly([a, c, d], mi, va()); b.poly([a, d, e], mi, va()); } else { b.poly([a, c, e], mi, va()); b.poly([c, d, e], mi, va()); } }
  // skirt down to a flat underside: closes the shell (the overhang is seen from below)
  const ring = []; for (let i = 0; i <= nu; i++) ring.push([i, 0]); for (let j = 1; j <= nw; j++) ring.push([nu, j]); for (let i = nu - 1; i >= 0; i--) ring.push([i, nw]); for (let j = nw - 1; j >= 1; j--) ring.push([0, j]);
  const low = (p) => { const q = p.clone().sub(O), u = q.dot(U), w = q.dot(W); return P(u, w, Math.min(base, q.dot(N) - 0.02)); };
  for (let k = 0; k < ring.length; k++) { const A = G[ring[k][0]][ring[k][1]], B = G[ring[(k + 1) % ring.length][0]][ring[(k + 1) % ring.length][1]]; b.poly([B, A, low(A), low(B)], mi, 0.1); }
  b.poly(ring.map(([i, j]) => low(G[i][j])).reverse(), mi, 0.2);
}
// snow pillow on a horizontal rectangle (crate tops, sills, posts): centre c of the top surface, size sx * sy
export function snowCap(b, c, sx, sy, thick, mi, o = {}) {
  snowSheet(b, c.clone().add(V(-sx / 2, -sy / 2, 0)), V(1, 0, 0), V(0, 1, 0), V(0, 0, 1), sx, sy, thick, Object.assign({ mi, cell: Math.min(sx, sy) / 2.5, ou: 0.015, ow0: 0.015, ow1: 0.015, round: thick * 1.4 }, o));
}
// snow ridge lying along a rail / beam from p0 to p1 (r = rail radius)
export function snowStrip(b, p0, p1, r, mi, o = {}) {
  const d = p1.clone().sub(p0), L = d.length(), Mr = alongM(d), k = o.k ?? b.u(0.75, 0.95), c = lerpV(p0, p1, 0.5 + b.u(-0.05, 0.05) * (1 - k));
  b.box(c.add(ap(Mr, V(0, 0, r * 0.75))), [L * k, r * (o.w ?? 1.9), r * (o.h ?? 1.25)], { M: Mr, bevel: r * 0.55, mi });
}
export function icicles(b, p0, p1, n, maxL, mi) {
  for (let i = 0; i < n; i++) { const p = lerpV(p0, p1, (i + b.u(0.1, 0.9)) / n), L = maxL * b.u(0.25, 1); if (b.R() < 0.3) continue; b.cyl(p, p.clone().add(V(0, 0, -L)), 0.022 * b.u(0.7, 1.2), 0, { seg: 4, mi, smooth: false }); }
}

// ------------------------------------------------------------------ nature
// Pine with snow lying on the upper part of every branch tier (more along the branch tips, less in the valleys).
export function snowPine(seed, h = 8, r = 2, tiers = 5, needles = '#2c4743', trunk = '#4a3426', o = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c), k = h / 8, cover = o.cover ?? 0.55;
  b.cyl(V(0, 0, -0.3), V(0, 0, h * 0.42), 0.2 * k, 0.12 * k, { seg: 6, mi: 0, smooth: false });
  for (let i = 0; i < tiers; i++) {
    const t = i / Math.max(1, tiers - 1), z0 = h * (0.16 + 0.6 * t) + U(-0.03, 0.03) * h, th = h * (0.34 - 0.13 * t), rr = r * (1 - 0.7 * t) * U(0.92, 1.06);
    const n = i < tiers - 1 ? [9, 10, 11][Math.floor(b.R() * 3)] : 8, a0 = U(0, 6.28), rim = [];
    for (let j = 0; j < n * 2; j++) { const ang = a0 + (Math.PI * j) / n + U(-0.08, 0.08), tip = j % 2 === 0, rad = rr * (tip ? U(0.95, 1.08) : U(0.6, 0.72)), z = z0 - (tip ? 0.1 * th * U(0.6, 1.2) : -0.06 * th); rim.push(V(Math.cos(ang) * rad, Math.sin(ang) * rad, z)); }
    const apex = V(U(-0.04, 0.04) * rr, U(-0.04, 0.04) * rr, z0 + th), under = V(0, 0, z0 + th * 0.22), va = U(-0.6, 0.6);
    const f = rim.map((_, j) => (j % 2 === 0 ? U(cover + 0.08, cover + 0.34) : U(cover - 0.22, cover + 0.02)));
    for (let j = 0; j < rim.length; j++) {
      const j2 = (j + 1) % rim.length, a = rim[j], c = rim[j2], pa = lerpV(apex, a, f[j]), pc = lerpV(apex, c, f[j2]);
      b.poly([pa, pc, apex], 2, va * 0.3); b.poly([a, c, pc, pa], 1, va); b.poly([c, a, under], 1, va - 0.5);
    }
  }
  return [b, [M(trunk, { var: 0.08 }), M(needles, { var: 0.06 }), snowM()]];
}
export function snowRock(seed, r = 0.3, color = '#7f7b86', thr = 0.42) {
  const [b, mats] = rock(seed, r, color); snowify(b, 1, thr, { seed, jit: 0.12 }); return [b, [mats[0], snowM()]];
}
// boulder heap for cliff faces: several rocks fused into one mass (declared as one prop)
export function rockMass(seed, list, color = '#77737e', thr = 0.45) {
  const b = new MB(seed);
  for (const [x, y, z, r, sx, sy, sz] of list) b.ico(V(x, y, z), r, { scale: [sx ?? 1, sy ?? 0.85, sz ?? 0.7], jit: 0.2, mi: 0 });
  snowify(b, 1, thr, { seed, jit: 0.1 }); return [b, [M(color, { var: 0.13 }), snowM()]];
}

// ------------------------------------------------------------------ small props with snow
export function crateSnow(seed, size = [0.7, 0.55, 0.5], thick = 0.07) {
  const [b, mats] = crate(seed, size); snowCap(b, V(0, 0, size[2] + 0.016), size[0] - 0.01, size[1] - 0.01, thick, mats.length); return [b, [...mats, snowM()]];
}
export function barrelSnow(seed, r = 0.3, h = 0.85, thick = 0.1) {
  const [b, mats] = barrel(seed, r, h), mi = mats.length;
  b.lathe([[r * 0.88, h - 0.035], [r * 0.9, h + thick * 0.35], [r * 0.74, h + thick * 0.8], [r * 0.4, h + thick * 1.05], [0, h + thick * 1.1]], { seg: 14, mi, smooth: false, cap_bot: false });
  return [b, [...mats, snowM()]];
}
// stacked split firewood between two stakes, snow on top
export function firewood(seed, L = 1.8, H = 1.0, D = 0.45) {
  const b = new MB(seed), r = 0.075, rows = Math.max(2, Math.round((H - r) / (r * 1.62)) + 1), n = Math.floor(L / (r * 2.08));
  for (let k = 0; k < rows; k++) for (let i = 0; i < n - (k % 2); i++) {
    const x = -L / 2 + r * 1.04 + (k % 2) * r * 1.04 + i * r * 2.08, z = r + k * r * 1.62, seg = [3, 4, 5, 7][Math.floor(b.R() * 4)];
    b.cyl(V(x, -D / 2 + b.u(-0.03, 0.02), z), V(x, D / 2 + b.u(-0.02, 0.03), z), r * b.u(0.92, 1.04), null, { seg, mi: 0, cap: true, cap_mi: 1, smooth: false, rot: b.u(0, 6) });
  }
  const top = r + (rows - 1) * r * 1.62 + r;
  for (const sx of [-1, 1]) b.box(V(sx * (L / 2 + 0.035), 0, (top + 0.12) / 2 - 0.05), [0.06, 0.07, top + 0.22], { bevel: 0.01, mi: 2 });
  snowSheet(b, V(-L / 2 - 0.02, -D / 2 - 0.02, top - 0.035), V(1, 0, 0), V(0, 1, 0), V(0, 0, 1), L + 0.04, D + 0.04, 0.13, { mi: 3, cell: 0.2, ou: 0.02, ow0: 0.03, ow1: 0.02 });
  return [b, [M('#6a4a33', { var: 0.12 }), M('#c9a477', { var: 0.07 }), M('#55402f', { var: 0.06 }), snowM()], { top, L, D }];
}
export function sled(seed, o = {}) {
  const b = new MB(seed), L = 1.5, Wd = 0.62, hz = 0.27;
  for (const sx of [-1, 1]) {
    const x = (sx * Wd) / 2;
    b.tube([V(x, -L / 2, 0.035), V(x, L / 2 - 0.3, 0.035), V(x, L / 2 - 0.08, 0.07), V(x, L / 2 + 0.06, 0.18), V(x, L / 2 + 0.05, 0.31), V(x, L / 2 - 0.05, 0.36)], 0.026, { seg: 5, mi: 1 });
    for (const y of [-L / 2 + 0.14, -0.05, L / 2 - 0.32]) b.box(V(x, y, (hz + 0.035) / 2 + 0.02), [0.05, 0.05, hz - 0.02], { bevel: 0.008, mi: 0 });
    b.box(V(x, -0.09, hz + 0.02), [0.06, L - 0.32, 0.05], { bevel: 0.01, mi: 0 });
  }
  for (let k = 0; k < 9; k++) b.box(V(0, -L / 2 + 0.08 + k * 0.136, hz + 0.06), [Wd + 0.1, 0.11, 0.03], { bevel: 0.006, mi: k % 3 ? 0 : 2 });
  const top = hz + 0.075;
  if (o.load !== false) {   // a sack and a small crate lashed on, snow-dusted
    const c = 2; b.box(V(0.02, 0.12, top + 0.17), [0.42, 0.36, 0.34], { bevel: 0.02, mi: 4 });
    for (const y of [0.0, 0.24]) b.box(V(0.02, y, top + 0.17), [0.44, 0.03, 0.35], { bevel: 0.008, mi: 5 });
    snowCap(b, V(0.02, 0.12, top + 0.34), 0.42, 0.36, 0.06, 6);
    b.lathe([[0, 0], [0.16, 0.01], [0.2, 0.08], [0.2, 0.2], [0.14, 0.3], [0.05, 0.34], [0.07, 0.4], [0, 0.41]], { seg: 9, loc: V(-0.03, -0.47, top + 0.17), M: rx(RAD(-88)), mi: 3, smooth: true });
    b.tube([V(-Wd / 2 - 0.02, 0.2, top), V(-0.2, 0.2, top + 0.36), V(0.24, 0.2, top + 0.36), V(Wd / 2 + 0.02, 0.2, top)], 0.012, { seg: 4, mi: 5 });
    void c;
  }
  snowSheet(b, V(-Wd / 2 - 0.03, -L / 2 + 0.02, top - 0.01), V(1, 0, 0), V(0, 1, 0), V(0, 0, 1), Wd + 0.06, 0.24, 0.045, { mi: 6, cell: 0.15 });
  return [b, [M('#8a5e3a', { var: 0.1 }), M('#3d3a40', { var: 0.05 }), M('#a07448', { var: 0.08 }), M('#b9a27a', { var: 0.06 }), M('#9a7446', { var: 0.08 }), M('#5b4530', { var: 0.05 }), snowM()]];
}

// ------------------------------------------------------------------ fences and rails (built in world coordinates)
// posts: [[x, y, groundZ], ...]; rails: heights above the ground; snow ridges on every rail and post top.
export function railFence(seed, posts, o = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c), H = o.h ?? 1.1, rails = o.rails ?? [0.42, 0.85], pr = o.postR ?? 0.07, rr = o.railR ?? 0.05;
  const tops = posts.map(([x, y, z], i) => { const lean = V(U(-0.04, 0.04), U(-0.04, 0.04), 1).normalize(), hh = H * U(0.94, 1.04) + (o.tall && (i === 0 || i === posts.length - 1) ? 0.1 : 0), p0 = V(x, y, z - 0.45), p1 = V(x, y, z).addScaledVector(lean, hh);
    b.cyl(p0, p1, pr, pr * 0.9, { seg: 5, mi: 0, smooth: false, rot: U(0, 6), cap_mi: 1 });
    b.lathe([[pr * 1.1, -0.01], [pr * 1.05, 0.03], [pr * 0.6, 0.07], [0, 0.085]], { seg: 6, loc: p1.clone(), mi: 2, smooth: false });
    return { p1, base: V(x, y, z), lean, hh }; });
  for (let i = 0; i < posts.length - 1; i++) {
    const A = tops[i], B = tops[i + 1], skip = o.broken === i;
    for (const [k, hr] of rails.entries()) {
      if (skip && k === rails.length - 1) continue;
      const pa = A.base.clone().addScaledVector(A.lean, hr * U(0.97, 1.03)), pb = B.base.clone().addScaledVector(B.lean, hr * U(0.97, 1.03)), d = pb.clone().sub(pa).normalize();
      const q0 = pa.clone().addScaledVector(d, -0.08), q1 = pb.clone().addScaledVector(d, 0.08);
      b.cyl(q0, q1, rr * U(0.9, 1.1), null, { seg: 4, mi: 0, smooth: false, rot: U(0, 6), cap_mi: 1 });
      snowStrip(b, q0, q1, rr, 2);
    }
    if (skip) { const pa = A.base.clone().addScaledVector(A.lean, rails[rails.length - 1]), end = B.base.clone().add(V(0, 0, 0.06)).addScaledVector(pa.clone().sub(B.base).normalize(), 0.25);
      b.cyl(pa, end, rr, null, { seg: 4, mi: 0, smooth: false, cap_mi: 1 }); }
  }
  return [b, [M(o.wood || '#6f5e4f', { var: 0.12 }), M('#a58c6c', { var: 0.05 }), snowM()]];
}
// mine rails over the snow: pts = [[x, y, groundZ], ...] (centre line); ties poke through the snow here and there
export function railTrack(seed, pts, gauge = 0.6) {
  const b = new MB(seed), cen = pts.map(([x, y, z]) => V(x, y, z)), lens = [0];
  for (let i = 1; i < cen.length; i++) lens.push(lens[i - 1] + cen[i].distanceTo(cen[i - 1]));
  const at = (s) => { let i = 1; while (i < cen.length - 1 && lens[i] < s) i++; const t = (s - lens[i - 1]) / (lens[i] - lens[i - 1]); return [lerpV(cen[i - 1], cen[i], t), cen[i].clone().sub(cen[i - 1]).normalize()]; };
  const total = lens[lens.length - 1], L = [], Rr = [];
  for (let s = 0; s <= total + 1e-6; s += 0.3) { const [p, d] = at(Math.min(s, total)), n = V(-d.y, d.x, 0); L.push(p.clone().addScaledVector(n, gauge / 2).add(V(0, 0, 0.055))); Rr.push(p.clone().addScaledVector(n, -gauge / 2).add(V(0, 0, 0.055))); }
  b.tube(L, 0.028, { seg: 4, mi: 1 }); b.tube(Rr, 0.028, { seg: 4, mi: 1 });
  for (let s = 0.2; s < total; s += 0.62) { const [p, d] = at(s); if (b.R() < 0.45) continue; b.box(p.clone().add(V(0, 0, -0.012)), [0.16, gauge + 0.42, 0.06], { M: rz(Math.atan2(d.y, d.x)), bevel: 0.01, mi: 0 }); }
  return [b, [M('#5a4535', { var: 0.12 }), M('#3b383f', { var: 0.04 })], { at, total }];
}
export function mineCart(seed) {
  const b = new MB(seed), z0 = 0.3, z1 = 0.9, P = (x, y, z) => V(x, y, z);
  const lo = [P(-0.42, -0.3, z0), P(0.42, -0.3, z0), P(0.42, 0.3, z0), P(-0.42, 0.3, z0)], hi = [P(-0.52, -0.38, z1), P(0.52, -0.38, z1), P(0.52, 0.38, z1), P(-0.52, 0.38, z1)];
  for (let i = 0; i < 4; i++) b.poly([lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]], 0, b.u(-0.5, 0.5));
  b.poly(lo.slice().reverse(), 0); b.poly(hi.map((p) => p.clone().add(V(0, 0, -0.06))), 2);
  for (let i = 0; i < 4; i++) { const a = hi[i], c = hi[(i + 1) % 4]; b.cyl(a, c, 0.025, null, { seg: 5, mi: 1 }); }
  for (const t of [0.22, 0.78]) for (const sy of [-1, 1]) { const a = lerpV(lo[sy < 0 ? 0 : 3], lo[sy < 0 ? 1 : 2], t).add(V(0, sy * 0.012, 0)), c = lerpV(hi[sy < 0 ? 0 : 3], hi[sy < 0 ? 1 : 2], t).add(V(0, sy * 0.012, 0)); b.cyl(a, c, 0.018, null, { seg: 4, mi: 1 }); }
  for (const sx of [-1, 1]) { b.cyl(P(sx * 0.3, -0.36, 0.15), P(sx * 0.3, 0.36, 0.15), 0.025, null, { seg: 6, mi: 1 });
    for (const sy of [-1, 1]) b.lathe([[0, -0.03], [0.15, -0.03], [0.15, 0.03], [0, 0.03]], { seg: 12, loc: P(sx * 0.3, sy * 0.3, 0.15), M: rx(RAD(90)), mi: 1, smooth: false }); }
  b.box(P(0, 0, 0.29), [0.7, 0.5, 0.05], { mi: 1 });
  const f0 = b.f.length;
  for (const [x, y, r] of [[-0.25, -0.1, 0.17], [0.05, 0.12, 0.19], [0.28, -0.12, 0.15], [-0.05, -0.18, 0.14], [0.3, 0.17, 0.13], [-0.3, 0.18, 0.14]]) b.ico(P(x, y, z1 - 0.06 + r * 0.25), r, { scale: [1, 0.9, 0.62], jit: 0.2, mi: 2 });
  snowify(b, 3, 0.55, { from: f0, seed: seed + 3 });
  return [b, [M('#6a5446', { var: 0.08 }), M('#35323a', { var: 0.05 }), M('#5b5661', { var: 0.12 }), snowM()]];
}
// timber portal of a mine adit, with a dark recess behind it; front at y = 0, facing -y
export function minePortal(seed, o = {}) {
  const b = new MB(seed), ow = o.w ?? 1.8, oh = o.h ?? 2.3, t = 0.24, dep = o.depth ?? 1.3, P = (x, y, z) => V(x, y, z);
  // recess: floor, side walls, ceiling, back wall (dark), with an inner timber set for depth
  b.box(P(0, dep / 2, -0.04), [ow + 0.3, dep, 0.1], { mi: 5 });
  for (const sx of [-1, 1]) b.box(P(sx * (ow / 2 + 0.1), dep / 2, oh / 2), [0.2, dep, oh + 0.2], { mi: 5 });
  b.box(P(0, dep / 2, oh + 0.09), [ow + 0.4, dep, 0.18], { mi: 5 }); b.box(P(0, dep + 0.05, oh / 2), [ow + 0.4, 0.1, oh + 0.2], { mi: 6 });
  for (const sx of [-1, 1]) b.box(P(sx * (ow / 2 - 0.08), dep * 0.55, (oh - 0.05) / 2), [0.16, 0.16, oh - 0.05], { bevel: 0.015, mi: 4 });
  b.box(P(0, dep * 0.55, oh - 0.12), [ow, 0.18, 0.16], { bevel: 0.015, mi: 4 });
  // front set: posts, cap, knee braces, lagging boards above, sign
  for (const sx of [-1, 1]) {
    b.box(P(sx * (ow / 2 + t / 2), 0, (oh + t) / 2), [t, t, oh + t], { bevel: 0.02, mi: 0 });
    const a = P(sx * (ow / 2 + 0.02), -0.02, oh - 0.45), c = P(sx * (ow / 2 - 0.4), -0.02, oh - 0.02); b.cyl(a, c, 0.06, null, { seg: 4, mi: 0, smooth: false, rot: 0.78 });
  }
  b.box(P(0, 0, oh + t / 2), [ow + 2 * t + 0.4, t + 0.04, t], { bevel: 0.02, mi: 0 });
  for (let k = 0; k < 3; k++) b.box(P(b.u(-0.03, 0.03), 0.06, oh + t + 0.11 + k * 0.215), [ow + 0.9 - k * 0.12, 0.08, 0.2], { bevel: 0.012, mi: k === 1 ? 1 : 0 });
  b.box(P(0.05, -0.04, oh + t + 0.33), [0.95, 0.04, 0.3], { M: rz(RAD(0)), bevel: 0.01, mi: 2 });
  for (const [x, w] of [[-0.25, 0.08], [-0.08, 0.08], [0.1, 0.08], [0.28, 0.08]]) b.box(P(x + 0.05, -0.065, oh + t + 0.33), [w, 0.012, 0.16], { mi: 3 });
  // snow on the cap beam and the lagging
  snowCap(b, P(0, -0.02, oh + t + 0.002), ow + 2 * t + 0.38, t + 0.04, 0.09, 7);
  snowCap(b, P(0, 0.06, oh + t + 0.11 + 2 * 0.215 + 0.1), ow + 0.6, 0.08, 0.08, 7, { ou: 0.01, ow0: 0.02, ow1: 0.02 });
  // lantern on a bracket on the right post
  const hook = P(ow / 2 + t + 0.32, -0.1, oh - 0.15); b.box(P(ow / 2 + t + 0.17, -0.1, oh - 0.12), [0.34, 0.04, 0.04], { mi: 3 });
  const lp = hook.clone().add(V(0, 0, -0.33)); lanternInto(b, lp, null, 1.1, 8);
  return [b, [M('#6e5340', { var: 0.1 }), M('#7d6047', { var: 0.08 }), M('#8b7354', { var: 0.04 }), M('#2c2420', { var: 0.02 }), M('#3a2d24', { var: 0.06 }), M('#1c1716', { var: 0.03 }), M('#0f0c0c', { var: 0 }), snowM(), ...lanternMats()], { lantern: lp.clone().add(V(0, 0, 0.16)), dep, ow, oh }];
}
// the kit's covered wagon, with the cover seated inside the side boards (it floated 3 cm above them) and snow on top
export function snowWagon(seed) {
  const b = new MB(seed), Wd = 1.25, Ln = 3.3, z0 = 0.72, P = (x, y, z) => V(x, y, z);
  const wheel = (c, R_, spokes = 12, w = 0.07) => {
    const Mw = new THREE.Matrix3().setFromMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(new THREE.Quaternion().setFromUnitVectors(V(0, 0, 1), V(1, 0, 0))));
    b.lathe([[R_ - 0.06, -w / 2], [R_, -w / 2], [R_ + 0.012, -w / 2 + 0.01], [R_ + 0.012, w / 2 - 0.01], [R_, w / 2], [R_ - 0.06, w / 2], [R_ - 0.06, -w / 2]], { seg: 24, M: Mw, loc: c, mi: 0, cap_top: false, cap_bot: false, smooth: false, mis: [0, 2, 2, 2, 0, 0] });
    b.lathe([[0, -w * 0.9], [0.09, -w * 0.9], [0.1, -w * 0.4], [0.1, w * 0.6], [0.07, w * 1.1], [0, w * 1.1]], { seg: 10, M: Mw, loc: c, mi: 2, smooth: false });
    for (let i = 0; i < spokes; i++) { const a = (2 * Math.PI * i) / spokes, d = ap(Mw, V(Math.cos(a), Math.sin(a), 0)); b.cyl(c.clone().addScaledVector(d, 0.08), c.clone().addScaledVector(d, R_ - 0.05), 0.022, 0.016, { seg: 5, mi: 1, cap: false }); }
  };
  b.box(P(0, 0, z0), [Wd, Ln, 0.08], { bevel: 0.01, mi: 0 });
  for (const side of [-1, 1]) { for (let k = 0; k < 3; k++) b.box(P(side * (Wd / 2 + 0.02 + k * 0.012), 0, z0 + 0.1 + k * 0.17), [0.04, Ln + 0.04 * k, 0.16], { bevel: 0.01, mi: k !== 1 ? 0 : 4 });
    for (const yy of [-1.2, -0.4, 0.4, 1.2]) b.box(P(side * (Wd / 2 + 0.06), yy, z0 + 0.25), [0.05, 0.07, 0.56], { bevel: 0.008, mi: 1 }); }
  for (const end of [-1, 1]) for (let k = 0; k < 3; k++) b.box(P(0, end * (Ln / 2 + 0.01), z0 + 0.1 + k * 0.17), [Wd + 0.06, 0.04, 0.16], { bevel: 0.01, mi: k !== 1 ? 0 : 4 });
  b.box(P(0, 0, z0 - 0.14), [0.14, Ln + 0.4, 0.12], { bevel: 0.01, mi: 1 });
  for (const [yy, RR] of [[-1.05, 0.5], [1.15, 0.64]]) { b.box(P(0, yy, z0 - 0.1), [Wd + 0.55, 0.12, 0.12], { bevel: 0.01, mi: 1 }); for (const side of [-1, 1]) wheel(P(side * (Wd / 2 + 0.24), yy, RR), RR); }
  // tongue resting on the snow, yoke bar on the ground
  const tg0 = P(0, -Ln / 2 - 0.05, z0 - 0.14), tg1 = P(0, -Ln / 2 - 2.0, 0.06); b.cyl(tg0, tg1, 0.05, 0.045, { seg: 6, mi: 1, smooth: false });
  b.box(P(0, -Ln / 2 - 1.85, 0.07), [0.8, 0.08, 0.08], { bevel: 0.01, mi: 1 });
  const nh = 5, ni = 2 * (nh - 1), m = 12, top = z0 + 0.42, Hb = 1.0, rows = [], f0 = b.f.length;
  for (let i = 0; i <= ni; i++) { const t = i / ni, y = -Ln / 2 + 0.05 + (Ln - 0.1) * t, flare = 0.2 * Math.abs(2 * t - 1) ** 3, sagk = i % 2 ? 0.95 : 1.0, row = [];
    for (let j = 0; j <= m; j++) { const th = (Math.PI * j) / m, x = Math.cos(th) * (Wd / 2 - 0.012) * (j === 0 || j === m ? 1 : sagk), z = top + Math.sin(th) * Hb * sagk * (1 + flare * 0.5) + flare * 0.25 * Math.sin(th), yy = y + flare * 0.8 * (t > 0.5 ? 1 : -1) * Math.sin(th); row.push(P(x, yy, z)); }
    rows.push(row); }
  for (let i = 0; i < ni; i++) for (let j = 0; j < m; j++) b.poly([rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]], 3, i % 2 ? 0.1 : -0.1, true);
  snowify(b, 6, 0.6, { from: f0, only: 3, seed, jit: 0.06 });
  for (let i = 0; i <= ni; i += 2) b.tube(rows[i], 0.014, { seg: 4, mi: 1 });
  for (const [end, i] of [[-1, 0], [1, ni]]) { const ring = rows[i], cen = ring.reduce((s, p) => s.add(p), V()).multiplyScalar(1 / ring.length); cen.z -= 0.2;
    const inner = ring.map((p) => lerpV(p, cen, 0.18).sub(V(0, end * 0.08, 0)));
    for (let j = 0; j < m; j++) b.poly([ring[j], ring[j + 1], inner[j + 1], inner[j]], 3, 0.25); b.poly(inner, 5, 0); }
  // snow along the top boards
  for (const side of [-1, 1]) snowStrip(b, P(side * (Wd / 2 + 0.045), -Ln / 2 + 0.1, z0 + 0.52), P(side * (Wd / 2 + 0.045), Ln / 2 - 0.1, z0 + 0.52), 0.035, 6, { k: 0.9, w: 1.6, h: 1.6 });
  return [b, [M('#7d5537', { var: 0.08 }), M('#55392a', { var: 0.08 }), M('#2f2d33', { var: 0.05 }), M('#cbbd9c', { var: 0.03 }), M('#7a3b30', { var: 0.05 }), EM('#2a1f22', 1), snowM()]];
}

// ------------------------------------------------------------------ log cabin
// o: { w, d (wall centre lines), wallH, rise, logR, door: {x, w, h}, windows: [{wall, x, w, h, z0, lit, shutters}],
//      chimney: 'left'|'right'|null, porch: {depth, h (clearance under the beam)}|null, roofSnow, eaveF, eaveB, gable }
export function logCabin(seed, o = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c);
  const w = o.w ?? 5, d = o.d ?? 4, lr = o.logR ?? 0.13, wallH = o.wallH ?? 2.6, rise = o.rise ?? 1.45, ext = 0.2, step = 2 * lr * 0.9;
  const MI = { log: 0, end: 1, roof: 2, trim: 3, door: 4, glass: 5, stone: 6, snow: 7, dark: 8, iron: 9, shutter: 10, off: 11, ice: 12, lan: 13 };
  const dz0 = o.porch ? 0.25 : 0, door = o.door === null ? null : Object.assign({ x: 0, w: 1.0, h: 2.1 }, o.door || {}), wins = (o.windows || []).map((wi) => Object.assign({ w: 0.85, h: 0.85, z0: 1.05, lit: true }, wi));
  const info = { windows: [], smoke: [], lantern: null, door: null };
  const holes = { front: [], back: [], left: [], right: [] };
  if (door) holes.front.push([door.x - door.w / 2 - 0.02, door.x + door.w / 2 + 0.02, -1, dz0 + door.h + 0.02]);
  for (const wi of wins) holes[wi.wall].push([wi.x - wi.w / 2 - 0.02, wi.x + wi.w / 2 + 0.02, wi.z0 - 0.02, wi.z0 + wi.h + 0.02]);
  // wall frame helpers: s along the wall (+x for front/back, +y for left/right), off = outward offset from the centre line
  const WF = { front: { P: (s, z, f = 0) => V(s, -d / 2 - f, z), n: V(0, -1, 0), al: true }, back: { P: (s, z, f = 0) => V(s, d / 2 + f, z), n: V(0, 1, 0), al: true },
    left: { P: (s, z, f = 0) => V(-w / 2 - f, s, z), n: V(-1, 0, 0), al: false }, right: { P: (s, z, f = 0) => V(w / 2 + f, s, z), n: V(1, 0, 0), al: false } };
  const wbox = (wall, s, z, f, along, thick, hgt, mi, bev = 0.012) => b.box(WF[wall].P(s, z, f), WF[wall].al ? [along, thick, hgt] : [thick, along, hgt], { bevel: bev, mi });
  const logRun = (wall, z, half) => {
    let segs = [[-half, half]];
    for (const [a0, a1, z0, z1] of holes[wall]) if (z + lr * 0.5 > z0 && z - lr * 0.5 < z1) segs = segs.flatMap(([s0, s1]) => { const out = []; if (a0 > s0) out.push([s0, Math.min(s1, a0)]); if (a1 < s1) out.push([Math.max(s0, a1), s1]); return out; });
    const r = lr * U(0.93, 1.03), va = U(-1, 1);
    for (const [s0, s1] of segs) if (s1 - s0 > 0.06) b.cyl(WF[wall].P(s0, z), WF[wall].P(s1, z), r, r * U(0.95, 1.0), { seg: 7, mi: MI.log, cap_mi: MI.end, smooth: false, rot: 0.2, va });
  };
  const wallTop = lr + Math.floor((wallH - lr * 1.5) / step) * step + lr;
  for (let k = 0; ; k++) { const z = lr + k * step; if (z > wallH - lr * 0.5) break; logRun('front', z, w / 2 + ext); logRun('back', z, w / 2 + ext); }
  for (let k = 0; ; k++) { const z = lr + step / 2 + k * step; if (z > wallTop + rise - 0.3) break;
    const half = Math.min(d / 2 + ext, ((d / 2) * (wallTop + rise - z - lr * 0.7)) / rise); if (half < 0.15) break;
    for (const wall of ['left', 'right']) logRun(wall, z, half); }
  // roof: plank slabs from the ridge past the eaves, barge boards, snow sheets with a drooping lip and icicles
  const ridgeZ = wallTop + rise + 0.02, k = rise / (d / 2), th = Math.atan(k), slab = 0.09, og = o.gable ?? 0.38;
  const ogL = o.chimney === 'left' ? -0.04 : og, ogR = o.chimney === 'right' ? -0.04 : og, x0 = -w / 2 - lr - ogL, x1 = w / 2 + lr + ogR;
  for (const sd of [-1, 1]) {
    const eave = sd < 0 ? o.eaveF ?? 0.42 : o.eaveB ?? 0.42, yE = sd * (d / 2 + lr + eave), zE = ridgeZ - k * Math.abs(yE), up = V(0, -sd * Math.cos(th), Math.sin(th)), nn = V(0, sd * Math.sin(th), Math.cos(th));
    const Lsl = Math.hypot(yE, ridgeZ - zE), np = Math.round((x1 - x0) / 0.3), Mr = new THREE.Matrix3().set(1, 0, 0, 0, up.y, nn.y, 0, up.z, nn.z);
    for (let i = 0; i < np; i++) { const xc = x0 + ((i + 0.5) * (x1 - x0)) / np; b.box(V(xc, yE, zE).addScaledVector(up, Lsl / 2).addScaledVector(nn, slab / 2 - 0.02), [(x1 - x0) / np - 0.008, Lsl + 0.04, slab * U(0.85, 1.1)], { M: Mr, bevel: 0.008, mi: MI.roof }); }
    for (const xb of [x0 - 0.02, x1 + 0.02]) b.box(V(xb, yE, zE).addScaledVector(up, Lsl / 2).addScaledVector(nn, slab / 2 - 0.04), [0.05, Lsl + 0.06, slab + 0.12], { M: Mr, bevel: 0.01, mi: MI.trim });
    b.box(V((x0 + x1) / 2, yE, zE).addScaledVector(nn, -0.03).addScaledVector(up, 0.02), [x1 - x0 + 0.06, 0.05, 0.16], { M: Mr, bevel: 0.01, mi: MI.trim });
    const O = V(x0 - 0.04, yE, zE).addScaledVector(nn, slab - 0.02), Ux = V(1, 0, 0);
    snowSheet(b, O, Ux, up, nn, x1 - x0 + 0.08, Lsl + 0.02, o.roofSnow ?? 0.3, { mi: MI.snow, cell: 0.34, ou: 0.04, ow0: 0.1, ow1: 0.0, lip: 0.1, full: ['w1'] });
    if (!(sd < 0 && o.porch)) icicles(b, V(x0 + 0.2, yE - sd * 0.06, zE - 0.06), V(x1 - 0.2, yE - sd * 0.06, zE - 0.06), Math.round((x1 - x0) / 0.32), 0.32, MI.ice);
  }
  // door: jambs, header, planks, ledges and brace, latch
  if (door) {
    const X = door.x, dw = door.w, dh = door.h, z0 = dz0;
    for (const sx of [-1, 1]) wbox('front', X + sx * (dw / 2 + 0.06), z0 + dh / 2, 0, 0.12, 2 * lr + 0.08, dh, MI.trim);
    wbox('front', X, z0 + dh + 0.07, 0, dw + 0.36, 2 * lr + 0.08, 0.14, MI.trim); wbox('front', X, z0 + 0.03, 0.02, dw + 0.1, 2 * lr + 0.1, 0.06, MI.trim);
    if (z0 > 0) b.box(V(X, -d / 2, z0 / 2), [dw + 0.1, 2 * lr, z0], { mi: MI.trim });
    const np = 5; for (let i = 0; i < np; i++) wbox('front', X - dw / 2 + (i + 0.5) * (dw / np), z0 + dh / 2, -0.02, dw / np - 0.012, 0.06, dh - 0.03, MI.door, 0.006);
    for (const zz of [0.38, dh - 0.38]) wbox('front', X, z0 + zz, 0.035, dw - 0.06, 0.04, 0.12, MI.door, 0.008);
    const a = WF.front.P(X - dw / 2 + 0.12, z0 + 0.42, 0.036), c = WF.front.P(X + dw / 2 - 0.12, z0 + dh - 0.45, 0.036); b.box(lerpV(a, c, 0.5), [a.distanceTo(c), 0.035, 0.1], { M: new THREE.Matrix3().set(Math.cos(Math.atan2(c.z - a.z, c.x - a.x)), 0, -Math.sin(Math.atan2(c.z - a.z, c.x - a.x)), 0, 1, 0, Math.sin(Math.atan2(c.z - a.z, c.x - a.x)), 0, Math.cos(Math.atan2(c.z - a.z, c.x - a.x))), bevel: 0.006, mi: MI.door });
    wbox('front', X + dw / 2 - 0.13, z0 + 1.0, 0.07, 0.05, 0.04, 0.14, MI.iron, 0.006);
    info.door = WF.front.P(X, 0, lr + 0.1);
  }
  // windows: frame, sill with snow, panes (lit = emissive), muntins, optional shutters
  for (const wi of wins) {
    const F = WF[wi.wall], X = wi.x, zc = wi.z0 + wi.h / 2, wt = 2 * lr + 0.08;
    for (const sx of [-1, 1]) wbox(wi.wall, X + sx * (wi.w / 2 + 0.05), zc, 0, 0.1, wt, wi.h + 0.2, MI.trim);
    wbox(wi.wall, X, wi.z0 + wi.h + 0.06, 0, wi.w + 0.2, wt, 0.12, MI.trim);
    wbox(wi.wall, X, wi.z0 - 0.04, 0.05, wi.w + 0.3, wt + 0.1, 0.07, MI.trim);
    const sillTop = F.P(X, wi.z0 - 0.005, 0.05);
    snowSheet(b, sillTop.clone().add(F.al ? V(-(wi.w + 0.26) / 2, 0, 0) : V(0, -(wi.w + 0.26) / 2, 0)).add(F.n.clone().multiplyScalar(-(wt + 0.06) / 2)), F.al ? V(1, 0, 0) : V(0, 1, 0), F.n.clone(), V(0, 0, 1), wi.w + 0.26, wt + 0.06, 0.07, { mi: MI.snow, cell: 0.12, ou: 0.01, ow0: 0.0, ow1: 0.02 });
    const c = F.P(X, zc, -0.0), hw = wi.w / 2, hh = wi.h / 2, t = F.al ? V(1, 0, 0) : V(0, 1, 0), pane = [V(), V(), V(), V()].map((_, i) => c.clone().addScaledVector(t, (i === 0 || i === 3 ? -1 : 1) * hw).add(V(0, 0, (i < 2 ? -1 : 1) * hh)));
    b.poly(F.n.x + F.n.y < 0 ? pane : pane.slice().reverse(), wi.lit ? MI.glass : MI.off, 0);
    wbox(wi.wall, X, zc, 0.03, 0.04, 0.03, wi.h, MI.trim, 0.005); wbox(wi.wall, X, zc, 0.03, wi.w, 0.03, 0.04, MI.trim, 0.005);
    if (wi.shutters) for (const sx of [-1, 1]) { for (let i = 0; i < 3; i++) wbox(wi.wall, X + sx * (wi.w / 2 + 0.12 + (i + 0.5) * (wi.w / 2 / 3)), zc, lr + 0.02, wi.w / 6 - 0.012, 0.04, wi.h + 0.1, MI.shutter, 0.005);
      snowStrip(b, F.P(X + sx * (wi.w / 2 + 0.13), zc + hh + 0.06, lr + 0.02), F.P(X + sx * (wi.w + 0.1), zc + hh + 0.06, lr + 0.02), 0.025, MI.snow, { k: 0.95 }); }
    info.windows.push({ p: F.P(X, zc, 0), n: F.n.clone(), lit: wi.lit, wall: wi.wall });
  }
  // stone chimney on a gable, outside the wall, through a short roof overhang
  if (o.chimney) {
    const sd = o.chimney === 'left' ? -1 : 1, cy = o.chimY ?? 0, cxw = sd * (w / 2 + lr + 0.3), topZ = ridgeZ + (o.chimTop ?? 0.75);
    let z = 0, i = 0;
    while (z < topZ - 0.05) { const hgt = U(0.2, 0.26), f = Math.min(1, z / (wallTop * 0.85)), sx = 0.95 - 0.33 * f * f + U(-0.03, 0.03), sy = 1.1 - 0.42 * f * f + U(-0.03, 0.03);
      b.box(V(cxw + U(-0.012, 0.012), cy + U(-0.015, 0.015), z + hgt / 2), [sx, sy, hgt + 0.01], { M: rz(RAD(U(-2.5, 2.5))), bevel: 0.03, mi: MI.stone });
      if (b.R() < 0.5) b.box(V(cxw + sd * sx * 0.47, cy + U(-0.3, 0.3) * sy, z + hgt / 2), [0.08, U(0.15, 0.3), hgt * 0.8], { bevel: 0.025, mi: MI.stone });
      z += hgt; i++; }
    b.box(V(cxw, cy, z + 0.04), [0.74, 0.8, 0.08], { bevel: 0.015, mi: MI.stone });
    snowCap(b, V(cxw, cy, z + 0.08), 0.72, 0.78, 0.1, MI.snow);
    b.box(V(cxw, cy, z + 0.2), [0.3, 0.3, 0.24], { bevel: 0.02, mi: MI.stone }); b.box(V(cxw, cy, z + 0.32), [0.2, 0.2, 0.01], { mi: MI.dark });
    info.smoke.push(V(cxw, cy, z + 0.38)); info.chimney = { x: cxw, y: cy, sx: 0.95, sy: 1.1 };
  }
  // porch: deck, posts, beam, shed roof with snow, steps, rail, lantern
  if (o.porch) {
    const pd = o.porch.depth ?? 1.9, dz = 0.25, ph = o.porch.h ?? 2.2, y0 = -d / 2 - lr - 0.02, y1 = y0 - pd, px0 = -w / 2 - 0.15, px1 = w / 2 + 0.15;
    b.box(V(0, (y0 + y1) / 2, dz / 2 - 0.02), [px1 - px0, pd, dz - 0.04], { mi: MI.trim });
    const nb = Math.round(pd / 0.19); for (let i = 0; i < nb; i++) b.box(V(0, y0 - (i + 0.5) * (pd / nb), dz - 0.02), [px1 - px0 + U(-0.04, 0.04), pd / nb - 0.012, 0.04], { bevel: 0.006, mi: MI.roof });
    const posts = o.porch.posts ?? [px0 + 0.08, px1 - 0.08];
    const beamZ = dz + ph, beamY = y1 + 0.1;
    for (const x of posts) b.box(V(x, beamY, (dz + beamZ) / 2), [0.15, 0.15, beamZ - dz], { bevel: 0.015, mi: MI.trim });
    b.box(V(0, beamY, beamZ + 0.09), [px1 - px0 + 0.2, 0.17, 0.18], { bevel: 0.015, mi: MI.trim });
    const zW = wallTop + 0.02 - k * (lr + (o.eaveF ?? 0.42)) - 0.3, zB = beamZ + 0.2, ry0 = y0 + 0.02, ry1 = y1 - 0.3, Lp = Math.hypot(ry0 - ry1, zW - zB), tp = Math.atan2(zW - zB, ry0 - ry1);
    if (zW - zB < 0.15) console.warn('porch roof too flat: raise wallH', (zW - zB).toFixed(2));
    const up = V(0, Math.cos(tp), Math.sin(tp)), nn = V(0, -Math.sin(tp), Math.cos(tp)), Mr = new THREE.Matrix3().set(1, 0, 0, 0, up.y, nn.y, 0, up.z, nn.z), xa = px0 - 0.25, xb = px1 + 0.25;
    const npk = Math.round((xb - xa) / 0.3);
    for (let i = 0; i < npk; i++) { const xc = xa + ((i + 0.5) * (xb - xa)) / npk; b.box(V(xc, ry1, zB).addScaledVector(up, Lp / 2).addScaledVector(nn, 0.035), [(xb - xa) / npk - 0.008, Lp, 0.07], { M: Mr, bevel: 0.006, mi: MI.roof }); }
    b.box(V(0, ry1, zB).addScaledVector(nn, -0.02), [xb - xa + 0.04, 0.05, 0.14], { M: Mr, bevel: 0.01, mi: MI.trim });
    snowSheet(b, V(xa - 0.03, ry1, zB).addScaledVector(nn, 0.07), V(1, 0, 0), up, nn, xb - xa + 0.06, Lp - 0.05, 0.24, { mi: MI.snow, cell: 0.32, ou: 0.04, ow0: 0.09, ow1: 0.0, lip: 0.09, full: ['w1'] });
    icicles(b, V(xa + 0.2, ry1 - 0.06, zB - 0.05), V(xb - 0.2, ry1 - 0.06, zB - 0.05), Math.round((xb - xa) / 0.3), 0.3, MI.ice);
    if (door) { const sx = door.x; b.box(V(sx, y1 - 0.2, dz * 0.5 - 0.06), [1.25, 0.4, dz * 0.5 + 0.06], { bevel: 0.01, mi: MI.trim }); info.door = V(sx, y1 - 0.55, 0); }
    if (o.porch.rail) { const [ra, rb] = o.porch.rail; for (const x of [ra, rb]) if (!posts.includes(x)) b.box(V(x, beamY, dz + 0.47), [0.1, 0.1, 0.94], { bevel: 0.012, mi: MI.trim });
      const p0 = V(ra, beamY, dz + 0.9), p1 = V(rb, beamY, dz + 0.9); b.box(lerpV(p0, p1, 0.5), [Math.abs(rb - ra), 0.08, 0.07], { bevel: 0.01, mi: MI.trim }); snowStrip(b, p0, p1, 0.045, MI.snow); }
    const lx = o.porch.lantern ?? px1 - 0.55, hook = V(lx, beamY, beamZ); b.cyl(hook, hook.clone().add(V(0, 0, -0.07)), 0.006, null, { seg: 4, mi: MI.iron, cap: false });
    const lp = hook.clone().add(V(0, 0, -0.37)); lanternInto(b, lp, null, 1.2, MI.lan); info.lantern = lp.clone().add(V(0, 0, 0.17));
    info.porch = { y0, y1: y1 - 0.3, x0: px0, x1: px1, dz };
  }
  info.footprint = { hx: w / 2 + lr + ext, hy: d / 2 + lr + ext, wallTop, ridgeZ };
  const mats = [M(o.log || '#7a5338', { var: 0.13 }), M('#b98f62', { var: 0.06 }), M('#5e4a3c', { var: 0.1 }), M('#634632', { var: 0.08 }), M('#6e4a30', { var: 0.1 }), EM('#ffbf72', o.glassK ?? 2.0),
    M(o.stone || '#8c8890', { var: 0.16 }), snowM(), M('#1d1a1c', { var: 0 }), M('#2f2d33', { var: 0.04 }), M(o.shutter || '#5d6f80', { var: 0.07 }), M('#2b3140', { var: 0.03 }), M('#cddbea', { var: 0.03 }), ...lanternMats()];
  return [b, mats, info];
}

// ------------------------------------------------------------------ living elements (fx scene, no lights there)
// Chimney smoke: faceted puffs rising, growing, drifting with the wind and fading; shading baked toward the sun.
export function smokeColumn(parent, origin, o = {}) {
  const n = o.n ?? 12, T = o.period ?? 6.5, sun = (o.sun || new THREE.Vector3(-0.8, 0.4, 0.3)).clone().normalize(), lit = new THREE.Color(o.lit || '#e3e5ea'), sh = new THREE.Color(o.shade || '#9aa6bd');
  const geo = new THREE.IcosahedronGeometry(1, 1).toNonIndexed(), p = geo.attributes.position, cols = [];
  for (let i = 0; i < p.count; i += 3) { const a = new THREE.Vector3().fromBufferAttribute(p, i), b = new THREE.Vector3().fromBufferAttribute(p, i + 1), c = new THREE.Vector3().fromBufferAttribute(p, i + 2), nn = b.clone().sub(a).cross(c.clone().sub(a)).normalize();
    const k = Math.max(0, nn.dot(sun)) * 0.85 + 0.15 + 0.08 * nn.y, col = sh.clone().lerp(lit, Math.min(1, k)); for (let j = 0; j < 3; j++) cols.push(col.r, col.g, col.b); }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const R = rng(o.seed ?? 3), puffs = [];
  for (let i = 0; i < n; i++) { const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, fog: true })); m.userData = { ph: i / n + R() * 0.03, rx: R() * 6, ry: R() * 6, w: R() * 6.28, sq: 0.8 + R() * 0.3 }; parent.add(m); puffs.push(m); }
  const wind = o.wind || [0.9, 0, -0.2], rise = o.rise ?? 3.4, s0 = o.s0 ?? 0.16, s1 = o.s1 ?? 0.85, A = o.alpha ?? 0.85;
  return { puffs, update(t) { for (const m of puffs) { const d = m.userData, u = (((t / T + d.ph) % 1) + 1) % 1, dr = Math.pow(u, 1.35);
    m.position.set(origin.x + wind[0] * dr * 2.2 + Math.sin(t * 0.9 + d.w) * 0.08 * u, origin.y + rise * u, origin.z + wind[2] * dr * 2.2 + Math.cos(t * 0.7 + d.w) * 0.06 * u);
    const s = s0 + (s1 - s0) * Math.pow(u, 0.65); m.scale.set(s, s * d.sq, s); m.rotation.set(d.rx + u * 0.6, d.ry + u * 0.8, 0);
    m.material.opacity = A * Math.min(1, u / 0.08) * Math.pow(1 - u, 1.4); } } };
}
// Falling snow: points animated in the vertex shader (pure function of t). box: [[x0, y0, z0], [x1, y1, z1]] (three).
export function snowfall(parent, o = {}) {
  const n = o.n ?? 2000, R = rng(o.seed ?? 21), [lo, hi] = o.box, a = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) a.set([R(), R(), R(), R()], i * 4);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('sd', new THREE.Float32BufferAttribute(a, 4));
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e4);
  const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: o.depthTest ?? true,
    uniforms: { t: { value: 0 }, lo: { value: new THREE.Vector3(...lo) }, hi: { value: new THREE.Vector3(...hi) }, speed: { value: o.speed ?? 0.9 }, size: { value: o.size ?? 0.035 }, pxs: { value: 1000 }, col: { value: new THREE.Color(o.color || '#f2f5fa') }, alpha: { value: o.alpha ?? 0.9 }, wind: { value: o.wind ?? 0.25 }, minD: { value: o.minD ?? 0 }, maxD: { value: o.maxD ?? 1e4 } },
    vertexShader: `attribute vec4 sd; uniform float t, speed, size, pxs, wind, minD, maxD; uniform vec3 lo, hi; varying float vA;
      void main(){ vec3 e = hi - lo; float sp = speed * (0.65 + 0.7 * sd.w);
        vec3 p = vec3(lo.x + sd.x * e.x + wind * t + sin(t * (0.6 + sd.w) + sd.y * 40.0) * 0.22, lo.y + mod(sd.y * e.y - t * sp, e.y), lo.z + sd.z * e.z + cos(t * 0.7 + sd.x * 30.0) * 0.18);
        vec4 mv = modelViewMatrix * vec4(p, 1.0); float dd = -mv.z; gl_Position = projectionMatrix * mv;
        float s = size * (0.55 + 0.9 * fract(sd.w * 7.13)); gl_PointSize = max(1.5, s * pxs / max(dd, 0.1));
        vA = (dd > minD && dd < maxD ? 1.0 : 0.0) * smoothstep(minD, minD + 1.0, dd) * (1.0 - smoothstep(maxD - 1.0, maxD, dd)); }`,
    fragmentShader: `uniform vec3 col; uniform float alpha; varying float vA; void main(){ float r = length(gl_PointCoord - 0.5) * 2.0; float a = (1.0 - smoothstep(0.55, 1.0, r)) * alpha * vA; if (a < 0.01) discard; gl_FragColor = vec4(col, a); }` });
  const pts = new THREE.Points(g, mat); pts.frustumCulled = false; parent.add(pts);
  return { pts, update(t, cam, IH) { mat.uniforms.t.value = t; mat.uniforms.pxs.value = IH / (2 * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2))); } };
}
// ------------------------------------------------------------------ far layer: flat snowy pine line on a ring
// Like lowpoly.js flatPineLine, with a snow shape on the upper part of every tier (longer on the sun side) and a
// separate colour for the snowy ground band under the trees. Tiers are stepped toward the camera so upper tiers
// cover the snow of the tier below. colors: {body, snow, band}
export function flatSnowPines(seed, centre, radius, a0, a1, baseZ, hRange, colors, density = 1, band = null, gaps = [], o = {}) {
  const R = rng(seed * 37 + 5), U = (a, c) => a + (c - a) * R(), b = new MB(seed), c = V(centre[0], centre[1], 0), e = (o.step ?? 0.0012) * radius, sun = o.sun ?? -1;
  const P = (a, z, dr = 0) => c.clone().add(V(Math.cos(a) * (radius - dr), Math.sin(a) * (radius - dr), z));
  let a = RAD(a0);
  while (a < RAD(a1)) {
    let h = U(...hRange); for (const [g0, g1, k] of gaps) if (RAD(g0) < a && a < RAD(g1)) h *= k;
    const w = (h * U(0.34, 0.44)) / radius, tiers = h > 4 ? 4 : 3;
    b.poly([P(a - w * 0.1, baseZ - 2), P(a + w * 0.1, baseZ - 2), P(a + w * 0.1, baseZ + h * 0.3), P(a - w * 0.1, baseZ + h * 0.3)], 0, 0);
    for (let t = 0; t < tiers; t++) {
      const tz = baseZ + h * (0.16 + (0.62 * t) / tiers), th = h * (0.44 - 0.07 * t), tw = w * (1 - (0.66 * t) / tiers) * U(0.94, 1.06), az = Math.min(baseZ + h, tz + th), ax = a + U(-0.04, 0.04) * w;
      const lft = a - sun * tw, rgt = a + sun * tw;     // sun side first (angle grows to the left)
      b.poly([P(a - tw, tz, 2 * t * e), P(a + tw, tz, 2 * t * e), P(ax, az, 2 * t * e)], 0, 0);
      const f1 = U(0.55, 0.8), f2 = U(0.25, 0.5), L = [ax + (lft - ax) * f1, az + (tz - az) * f1], Rr = [ax + (rgt - ax) * f2, az + (tz - az) * f2];
      const m1 = [L[0] + (Rr[0] - L[0]) * 0.35, L[1] + (Rr[1] - L[1]) * 0.35 + U(0.04, 0.12) * th], m2 = [L[0] + (Rr[0] - L[0]) * 0.68, L[1] + (Rr[1] - L[1]) * 0.68 - U(0.0, 0.08) * th];
      const poly = [P(ax, az, (2 * t + 1) * e), P(L[0], L[1], (2 * t + 1) * e), P(m1[0], m1[1], (2 * t + 1) * e), P(m2[0], m2[1], (2 * t + 1) * e), P(Rr[0], Rr[1], (2 * t + 1) * e)];
      b.poly(poly, 1, 0);
    }
    a += (w * U(0.9, 1.45)) / density;
  }
  if (band != null) for (let i = 0; i < 64; i++) { const q0 = RAD(a0) + ((RAD(a1) - RAD(a0)) * i) / 64, q1 = RAD(a0) + ((RAD(a1) - RAD(a0)) * (i + 1)) / 64; b.poly([P(q0, baseZ - 8, -e), P(q1, baseZ - 8, -e), P(q1, baseZ + band, -e), P(q0, baseZ + band, -e)], 2, 0); }
  return [b, [FLAT(colors.body), FLAT(colors.snow), FLAT(colors.band || colors.snow)]];
}
export { FLAT, softDiscTex };
