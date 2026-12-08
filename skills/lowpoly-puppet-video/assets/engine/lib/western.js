// Western frontier town kit, in the same faceted low-poly language as lowpoly.js (MB builder, Blender coordinates:
// x right, y away from the camera, z up; one flat tone per face). Everything here is new for the town set and can be
// merged into the shared kit as is: buildings (false fronts, porches, balconies, windows, doors, signs), street props,
// and flat 2D backdrop pieces (mesas, hills, clouds) that live on rings around the set.
//
// Building local frame: facade in the plane y = 0 facing -y, the building body behind it (y > 0), x along the facade,
// z up from the street. Place a left-hand row with rotZ = 90 deg (facade faces +x), a right-hand row with rotZ = -90.
import { THREE, rng, canvasTex } from './core.js';
import { MB, M, EM, FLAT, V, RAD, rz, rx, ry, ap, mul } from './lowpoly.js';

const lerp = (a, b, t) => a + (b - a) * t;

// ------------------------------------------------------------------ geometry helpers
// extrude a 2D outline along one axis. axis 'y': pts are (x, z); 'x': pts are (y, z); 'z': pts are (x, y)
export function extrude(b, pts, axis, a0, a1, mi, o = {}) {
  const P = (u, w, a) => { const v = axis === 'y' ? V(u, a, w) : axis === 'x' ? V(a, u, w) : V(u, w, a); if (o.M) v.applyMatrix3(o.M); return o.c ? v.add(o.c) : v; };
  const F = pts.map(([u, w]) => P(u, w, a0)), B = pts.map(([u, w]) => P(u, w, a1)), va = o.va ?? b.u(-1, 1);
  b.poly(F, mi, va); b.poly(B.slice().reverse(), mi, va);
  for (let i = 0; i < pts.length; i++) { const j = (i + 1) % pts.length; b.poly([F[i], F[j], B[j], B[i]], o.sideMi ?? mi, va + (o.sideVa ?? 0)); }
}
// axis-aligned box from min/max corners
const bx = (b, x0, x1, y0, y1, z0, z1, mi, o = {}) => b.box(V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), [Math.abs(x1 - x0), Math.abs(y1 - y0), Math.abs(z1 - z0)], Object.assign({ mi }, o));
export { bx as boxMinMax };

// cut [xa, xb] by holes overlapping the z band [za, zb]
function intervals(xa, xb, za, zb, holes) {
  let iv = [[xa, xb]];
  for (const h of holes) if (h.z0 < zb - 1e-4 && h.z1 > za + 1e-4) iv = iv.flatMap(([p, q]) => { const out = []; if (h.x0 > p) out.push([p, Math.min(q, h.x0)]); if (h.x1 < q) out.push([Math.max(p, h.x1), q]); return out.filter(([p2, q2]) => q2 - p2 > 2e-3); });
  return iv;
}
// lap siding (clapboards) or flat wall on the plane y = y0, boards of height bh from z0 to z1, around holes.
// xr(z) -> [xmin, xmax] limits (for gables). tilt = how far each board's top tucks in (0 = flat wall, no lips).
export function sidingInto(b, xa, xb, z0, z1, holes, mi, o = {}) {
  const bh = o.bh ?? 0.24, tilt = o.tilt ?? 0.024, y0 = o.y ?? 0, xr = o.xr || null, vaB = o.va ?? b.u(-0.3, 0.3), vj = o.jit ?? 0.35;
  const n = Math.max(1, Math.round((z1 - z0) / bh)), h = (z1 - z0) / n;
  for (let r = 0; r < n; r++) {
    const za = z0 + r * h, zb = za + h, va = vaB + b.u(-vj, vj), Y = (z) => y0 + (tilt * (z - za)) / h;
    const cuts = [za, zb]; for (const ho of holes) for (const zz of [ho.z0, ho.z1]) if (zz > za + 0.01 && zz < zb - 0.01) cuts.push(zz);
    cuts.sort((p, q) => p - q);
    for (let k = 0; k < cuts.length - 1; k++) {
      const sa = cuts[k], sb = cuts[k + 1];
      for (const [p, q] of intervals(xa, xb, sa, sb, holes)) {
        const lim = (z) => (xr ? xr(z) : [-1e9, 1e9]), La = Math.max(p, lim(sa)[0]), Ra = Math.min(q, lim(sa)[1]), Lb = Math.max(p, lim(sb)[0]), Rb = Math.min(q, lim(sb)[1]);
        if (Ra - La < 1e-3 && Rb - Lb < 1e-3) continue;
        if (Rb - Lb < 1e-3) b.poly([V(La, Y(sa), sa), V(Ra, Y(sa), sa), V((La + Ra) / 2, Y(sb), sb)], mi, va);
        else b.poly([V(La, Y(sa), sa), V(Ra, Y(sa), sa), V(Rb, Y(sb), sb), V(Lb, Y(sb), sb)], mi, va);
        if (k === 0 && tilt > 0) b.poly([V(La, Y(za), za), V(La, Y(zb), za), V(Ra, Y(zb), za), V(Ra, Y(za), za)], mi, va - 1.2);
      }
    }
  }
}

// ------------------------------------------------------------------ openings (all on a facade plane y ~ 0)
// material slots used by the building (indices into its mats array)
export const SLOT = { wall: 0, trim: 1, dark: 2, glass: 3, curtain: 4, door: 5, plank: 6, post: 7, roof: 8, interior: 9, refl: 10, metal: 11, stone: 12, accent: 13, joist: 14, side: 15, shutter: 16, glow: 17, sky: 18 };
const CY0 = -0.05, CY1 = 0.12, GY = 0.085;   // casing front / back, glass plane

function casingInto(b, x0, x1, z0, z1, mi, o = {}) {
  const cw = o.cw ?? 0.11, S = SLOT;
  bx(b, x0 - cw, x0, CY0, CY1, z0 - (o.sill ? 0 : 0), z1, mi, { bevel: 0.01 });
  bx(b, x1, x1 + cw, CY0, CY1, z0, z1, mi, { bevel: 0.01 });
  bx(b, x0 - cw - 0.02, x1 + cw + 0.02, CY0, CY1, z1, z1 + 0.15, mi, { bevel: 0.01 });
  bx(b, x0 - cw - 0.08, x1 + cw + 0.08, CY0 - 0.06, CY1 - 0.04, z1 + 0.15, z1 + 0.21, o.capMi ?? mi, { bevel: 0.012 });   // drip cap: shadow line above
  if (o.sill) {
    bx(b, x0 - cw - 0.07, x1 + cw + 0.07, CY0 - 0.1, CY1 - 0.03, z0 - 0.06, z0, mi, { bevel: 0.012 });                 // sill: shadow below
    bx(b, x0 - cw + 0.02, x1 + cw - 0.02, CY0 + 0.01, CY1, z0 - 0.2, z0 - 0.06, mi, { bevel: 0.008 });                // apron
  }
  // jamb backs (reveal floor/ceiling so the recess reads as depth)
  bx(b, x0, x1, CY0 + 0.03, GY + 0.01, z1 - 0.02, z1, mi);
}
function glassInto(b, x0, x1, z0, z1, o = {}) {
  const S = SLOT, w = x1 - x0, h = z1 - z0, gy = o.y ?? GY;
  b.poly([V(x0, gy, z0), V(x1, gy, z0), V(x1, gy, z1), V(x0, gy, z1)], o.dark ? S.interior : S.glass, 0);
  if (o.refl !== false) {   // one clean diagonal reflection band (clipped to the pane)
    const a = 0.12 + 0.3 * b.R(), k = 0.2 * w, sl = 0.42 * h;
    const pts = [[x0 + w * a, z0], [x0 + w * a + k, z0], [x0 + w * a + k + sl, z1], [x0 + w * a + sl, z1]];
    const clip = (p, q) => { const out = []; for (let i = 0; i < p.length; i++) { const A = p[i], B = p[(i + 1) % p.length], ia = q(A), ib = q(B); if (ia) out.push(A); if (ia !== ib) { const t = (ia ? 1 : 0); const f = (xx) => xx; const fa = q.d(A), fb = q.d(B), u = fa / (fa - fb); out.push([A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u]); } } return out; };
    const half = (fn) => { const q = (p) => fn(p) >= 0; q.d = fn; return q; };
    let poly = clip(pts, half((p) => x1 - p[0])); poly = clip(poly, half((p) => p[0] - x0));
    if (poly.length >= 3) b.poly(poly.map(([x, z]) => V(x, gy - 0.007, z)), S.refl, 0);
  }
}
function curtainsInto(b, x0, x1, z0, z1, mi) {
  const w = x1 - x0, h = z1 - z0, y = GY - 0.013, tb = z0 + 0.42 * h;
  for (const sd of [-1, 1]) {
    const e = sd < 0 ? x0 : x1, X = (d) => e - sd * d;
    b.poly([V(X(0), y, z1), V(X(0.34 * w), y, z1), V(X(0.11 * w), y, tb), V(X(0), y, tb)], mi, 0.1);
    b.poly([V(X(0), y, tb), V(X(0.11 * w), y, tb), V(X(0.19 * w), y, z0 + 0.02), V(X(0), y, z0 + 0.02)], mi, -0.15);
  }
  b.poly([V(x0, y - 0.002, z1), V(x1, y - 0.002, z1), V(x1, y - 0.002, z1 - 0.13 * h), V(x0, y - 0.002, z1 - 0.13 * h)], mi, -0.3);
}
function muntinsInto(b, x0, x1, z0, z1, nx, nz, mi, t = 0.04) {
  for (let i = 1; i < nx; i++) { const x = lerp(x0, x1, i / nx); bx(b, x - t / 2, x + t / 2, CY0 + 0.07, GY - 0.02, z0, z1, mi); }
  for (let j = 1; j < nz; j++) { const z = lerp(z0, z1, j / nz); bx(b, x0, x1, CY0 + 0.07, GY - 0.02, z - t / 2, z + t / 2, mi); }
}
export function windowInto(b, x, z, w, h, o = {}) {
  const S = SLOT, x0 = x - w / 2, x1 = x + w / 2, z1 = z + h, trim = o.trimMi ?? S.trim;
  casingInto(b, x0, x1, z, z1, trim, { sill: true, cw: o.cw });
  glassInto(b, x0, x1, z, z1);
  if (o.curtain !== false) curtainsInto(b, x0, x1, z, z1, o.curtainMi ?? S.curtain);
  // two sashes: heavier meeting rail, panes 2 x 2 (or 3 x 2 for wide windows)
  muntinsInto(b, x0, x1, z, z1, o.nx ?? (w > 1.4 ? 3 : 2), o.nz ?? 2, trim, 0.045);
  bx(b, x0, x1, CY0 + 0.05, GY - 0.02, z + h / 2 - 0.035, z + h / 2 + 0.035, trim);
  if (o.shutters) for (const sd of [-1, 1]) {
    const sx0 = sd < 0 ? x0 - 0.11 - w * 0.5 : x1 + 0.11, sx1 = sx0 + w * 0.5;
    bx(b, sx0, sx1, -0.085, -0.04, z, z1, S.shutter, { bevel: 0.01 });
    for (let k = 1; k < 7; k++) { const zz = lerp(z, z1, k / 7); bx(b, sx0 + 0.05, sx1 - 0.05, -0.1, -0.08, zz - 0.012, zz + 0.012, S.shutter, { bevel: 0.004, va: -0.8 }); }
  }
  return { x0: x0 - 0.11, x1: x1 + 0.11, z0: z - 0.06, z1: z1 + 0.15 };
}
export function doorInto(b, x, z, w, h, o = {}) {
  const S = SLOT, x0 = x - w / 2, x1 = x + w / 2, trim = o.trimMi ?? S.trim, tz = o.transom ? 0.42 : 0, z1 = z + h;
  casingInto(b, x0, x1, z, z1 + tz, trim);
  if (tz) { bx(b, x0, x1, CY0 + 0.02, CY1, z1, z1 + 0.06, trim); glassInto(b, x0, x1, z1 + 0.06, z1 + tz); if (!o.text) muntinsInto(b, x0, x1, z1 + 0.06, z1 + tz, 3, 1, trim, 0.035); }
  if (o.open) {   // leaves are separate animated meshes (doorLeaf); here only a dark vestibule behind the opening
    const dp = o.deep ?? 1.3;
    b.poly([V(x0, dp, z), V(x1, dp, z), V(x1, dp, z1), V(x0, dp, z1)], S.interior, 0);
    for (const sd of [-1, 1]) { const e = sd < 0 ? x0 : x1; b.poly([V(e, CY1, z), V(e, dp, z), V(e, dp, z1), V(e, CY1, z1)], S.interior, 0); }
    b.poly([V(x0, CY1, z1), V(x1, CY1, z1), V(x1, dp, z1), V(x0, dp, z1)], S.interior, 0);
    b.poly([V(x0, 0.12, z + 0.002), V(x1, 0.12, z + 0.002), V(x1, dp, z + 0.002), V(x0, dp, z + 0.002)], S.joist, 0);   // vestibule floor
    bx(b, x0 - 0.12, x1 + 0.12, -0.08, 0.12, z - 0.01, z + 0.04, S.dark, { bevel: 0.01 });   // threshold
    return { x0: x0 - 0.11, x1: x1 + 0.11, z0: z, z1: z1 + tz + 0.15 };
  }
  const leaves = o.double ? [[x0, x], [x, x1]] : [[x0, x1]];
  for (const [a0, a1] of leaves) {
    bx(b, a0 + 0.005, a1 - 0.005, 0.05, 0.1, z, z1, S.door, { bevel: 0.01 });
    const lw = a1 - a0, pw = (lw - 0.24) / 2, glassTop = o.glass;
    for (let i = 0; i < 2; i++) {
      const px = a0 + 0.08 + i * (pw + 0.08);
      if (glassTop) glassInto(b, px, px + pw, z + h * 0.52, z1 - 0.12, { y: 0.042 });
      else bx(b, px, px + pw, 0.028, 0.05, z + h * 0.52, z1 - 0.12, S.door, { bevel: 0.008, va: 0.6 });
      bx(b, px, px + pw, 0.028, 0.05, z + 0.12, z + h * 0.45, S.door, { bevel: 0.008, va: 0.6 });
    }
  }
  const kx = o.double ? x : x1 - 0.12; bx(b, kx - 0.035 + (o.double ? 0.06 : 0), kx + 0.035 + (o.double ? 0.06 : 0), 0.01, 0.05, z + h * 0.46, z + h * 0.5, S.metal);
  if (o.double) bx(b, kx - 0.095, kx - 0.025, 0.01, 0.05, z + h * 0.46, z + h * 0.5, S.metal);
  bx(b, x0 - 0.12, x1 + 0.12, -0.08, 0.12, z - 0.01, z + 0.04, S.dark, { bevel: 0.01 });   // threshold
  return { x0: x0 - 0.11, x1: x1 + 0.11, z0: z, z1: z1 + tz + 0.15 };
}
// saloon batwing doors in a tall dark doorway (interior unlit, warm)
export function swingDoorsInto(b, x, z, w, h) {
  const S = SLOT, x0 = x - w / 2, x1 = x + w / 2, z1 = z + h;
  casingInto(b, x0, x1, z, z1, S.trim, { cw: 0.13 });
  b.poly([V(x0, 0.6, z), V(x1, 0.6, z), V(x1, 0.6, z1), V(x0, 0.6, z1)], S.interior, 0);
  for (const sd of [-1, 1]) {   // reveal walls into the dark
    const e = sd < 0 ? x0 : x1; b.poly([V(e, CY1, z), V(e, 0.6, z), V(e, 0.6, z1), V(e, CY1, z1)], S.interior, 0);
  }
  b.poly([V(x0, CY1, z1), V(x1, CY1, z1), V(x1, 0.6, z1), V(x0, 0.6, z1)], S.interior, 0);
  // a warm lamp glow deep inside, and the bar counter edge catching it
  b.poly([V(x - w * 0.32, 0.58, z + 1.0), V(x + w * 0.38, 0.58, z + 1.0), V(x + w * 0.38, 0.58, z + 1.16), V(x - w * 0.32, 0.58, z + 1.16)], S.glow, 0);
  const lw = w / 2 - 0.03, zb = z + 0.5, zt = z + 1.62;
  for (const sd of [-1, 1]) {
    const hinge = sd < 0 ? x0 + 0.01 : x1 - 0.01, X = (d) => hinge - sd * d, open = sd < 0 ? 0.0 : 0.0;
    const top = Array.from({ length: 9 }, (_, i) => { const t = i / 8; return [X(t * lw), zt + 0.16 - 0.24 * Math.sin(t * Math.PI * 0.5) + 0.07 * Math.sin(t * Math.PI)]; });
    const outline = [[X(0), zb], [X(lw), zb], ...top.slice().reverse()];
    extrude(b, sd < 0 ? outline : outline.slice().reverse(), 'y', -0.0, 0.04, S.door, { va: 0.2 });
    for (let k = 0; k < 5; k++) { const zz = zb + 0.16 + k * 0.17; bx(b, Math.min(X(0.1), X(lw - 0.1)), Math.max(X(0.1), X(lw - 0.1)), -0.025, 0.0, zz - 0.028, zz + 0.028, S.door, { bevel: 0.006, va: -0.7 }); }
    bx(b, Math.min(X(0), X(0.07)), Math.max(X(0), X(0.07)), -0.03, 0.0, zb, zt + 0.12, S.door, { va: 0.6 });
  }
  bx(b, x0 - 0.14, x1 + 0.14, -0.08, 0.12, z - 0.01, z + 0.04, S.dark, { bevel: 0.01 });
  return { x0: x0 - 0.13, x1: x1 + 0.13, z0: z, z1: z1 + 0.15 };
}
export function displayWindowInto(b, x, z, w, h, o = {}) {
  const S = SLOT, x0 = x - w / 2, x1 = x + w / 2, z1 = z + h, trim = o.trimMi ?? S.trim;
  casingInto(b, x0, x1, z, z1, trim, { sill: true });
  glassInto(b, x0, x1, z, z1);
  if (o.curtain) curtainsInto(b, x0, x1, z, z1, S.curtain);
  muntinsInto(b, x0, x1, z, z1, o.nx ?? 3, 2, trim, 0.05);
  // goods on a shelf behind the glass: a few simple flat silhouettes (jars / bolts of cloth)
  const R = rng(Math.round(x * 100 + 7));
  for (let i = 0; i < 7; i++) { const cx = lerp(x0 + 0.15, x1 - 0.15, (i + 0.5) / 7), hh = 0.18 + 0.2 * R(), ww = 0.1 + 0.08 * R(); b.poly([V(cx - ww, GY - 0.011, z + 0.06), V(cx + ww, GY - 0.011, z + 0.06), V(cx + ww, GY - 0.011, z + 0.06 + hh), V(cx - ww, GY - 0.011, z + 0.06 + hh)], [S.curtain, S.accent, S.stone][i % 3], 0); }
  // panelled bulkhead under the window
  bx(b, x0 - 0.11, x1 + 0.11, -0.04, 0.12, z - 0.78, z - 0.2, trim, { bevel: 0.01 });
  const np = Math.max(2, Math.round(w / 0.8)); for (let i = 0; i < np; i++) { const a = lerp(x0, x1, i / np) + 0.06, c = lerp(x0, x1, (i + 1) / np) - 0.06; bx(b, a, c, -0.07, -0.03, z - 0.68, z - 0.3, o.panelMi ?? S.accent, { bevel: 0.008 }); }
  return { x0: x0 - 0.11, x1: x1 + 0.11, z0: z - 0.8, z1: z1 + 0.15 };
}

// ------------------------------------------------------------------ the building
// spec: { W, D, H (side-wall/eave height), FL (floor = boardwalk height), front: {kind:'flat'|'step'|'gable'|'parapet', top, mid, step, rise},
//   siding: 'clap'|'batten'|'stucco', colours {wall, trim, dark, accent, curtain, door, roof, stone, shutter, plank},
//   belt: [z...] (storey trim lines), porch: {P, kind:'shed'|'balcony'|'none', h, posts, rail}, openings: [...], signs: [...], quoins }
export function building(seed, s) {
  const b = new MB(seed), S = SLOT, W = s.W, D = s.D ?? 9, H = s.H, FL = s.FL ?? 0.3, hw = W / 2, hf = hw + 0.06, fr = s.front || { kind: 'flat', top: H + 1 };
  const extras = { signs: [], hangs: [], lamps: [] };
  const C = Object.assign({ trim: '#e9dec4', dark: '#4a3a30', accent: '#3f5a49', curtain: '#c9a24f', door: '#6a4630', roof: '#6d5f55', stone: '#cdbb98', shutter: '#3f5a49', plank: '#a3845f', joist: '#4f3d2e', glass: '#2e3b4f', refl: '#4d607a', interior: '#24191a', glow: '#ffb35c' }, s.colors || {});
  const mats = [M(C.wall, { var: 0.035 }), M(C.trim, { var: 0.025 }), M(C.dark, { var: 0.05 }), M(C.glass, { var: 0.0 }), M(C.curtain, { var: 0.05 }), M(C.door, { var: 0.06 }),
    M(C.plank, { var: 0.13 }), M(C.post || C.trim, { var: 0.04 }), M(C.roof, { var: 0.06 }), EM(C.interior, 1), M(C.refl, { var: 0 }), M('#34323a', { var: 0.03 }), M(C.stone, { var: 0.04 }), M(C.accent, { var: 0.04 }),
    M(C.joist, { var: 0.05 }), M(C.side || C.wall, { var: 0.03 }), M(C.shutter, { var: 0.05 }), EM(C.glow, 1.15), M('#9db8cf', { var: 0 }),
    // (round 8) detail pass: flower box wood, leaves, three flower colours, lamp glass (unlit by day, lit at night), drainpipe
    M(C.box || '#6e4a30', { var: 0.06 }), M('#4f7a3a', { var: 0.08 }), M('#c84a3a', { var: 0.04 }), M('#e8c34a', { var: 0.04 }), M('#e9e2d2', { var: 0.03 }),
    s.lampsLit ? EM('#ffd58a', 1.2, { gk: 2.0 }) : M('#efe2b4', { var: 0.02 }), M(C.pipe || '#4c4a50', { var: 0.04 })];
  const SX = { box: 19, leaf: 20, fl: [21, 22, 23], lamp: 24, pipe: 25 };

  // ---- (round 8) detail pass (s.detail !== false): shutters on every window they fit beside (unless the opening says
  // shutters: false), flower boxes under some sills, a drainpipe down one corner, a bracket lamp beside the main door, and
  // the dark shade bands under every overhang (cornice, porch roof, balcony, window heads, sills, sign boards), which
  // addSigns() lays on the wall as soft gradient decals (extras.shades, local coords)
  const DET = s.detail !== false, DR = rng(seed * 13 + 5), ops = (s.openings || []).map((op) => Object.assign({}, op));
  extras.shades = [];
  const zOv = (a, b) => (a.z ?? 0) < (b.z ?? 0) + b.h && (b.z ?? 0) < (a.z ?? 0) + a.h;
  if (DET && s.shutters !== false) for (const op of ops) if (op.k === 'win' && op.shutters === undefined) {
    const sw = op.w * 0.5 + 0.11, a = op.x - op.w / 2 - sw - 0.03, c = op.x + op.w / 2 + sw + 0.03;
    op.shutters = a > -hw + 0.14 && c < hw - 0.14 && !ops.some((o2) => o2 !== op && zOv(op, o2) && o2.x + o2.w / 2 + 0.13 > a && o2.x - o2.w / 2 - 0.13 < c);
  }

  // ---- openings -> holes in the siding
  const holes = [];
  for (const op of ops) {
    const z = FL + (op.z ?? 0);
    if (op.k === 'win') holes.push(windowInto(b, op.x, z, op.w, op.h, op));
    else if (op.k === 'door') { holes.push(doorInto(b, op.x, z, op.w, op.h, op)); if (op.text && op.transom) extras.signs.push({ text: op.text, x: op.x, z: z + op.h + 0.24, w: op.w - 0.08, h: 0.3, clear: true, fg: op.textCol || '#e9c46f', fs: 0.8, spacing: 0.25, p: [op.x, GY - 0.012, z + op.h + 0.24] }); if (op.open) (extras.doors = extras.doors || []).push({ x: op.x, z, w: op.w, h: op.h, double: !!op.double, deep: op.deep ?? 1.3, tz: op.transom ? 0.42 : 0, color: C.door }); }
    else if (op.k === 'swing') holes.push(swingDoorsInto(b, op.x, z, op.w, op.h));
    else if (op.k === 'display') holes.push(displayWindowInto(b, op.x, z, op.w, op.h, op));
    if (!DET) continue;
    // shade under the window head (the drip cap) and under the sill; a flower box under some sills (upper floors mostly)
    if (op.k === 'win' || op.k === 'display') { const x0 = op.x - op.w / 2 - 0.12, x1 = op.x + op.w / 2 + 0.12;
      extras.shades.push({ x0, x1, z: z + op.h + 0.15, h: 0.24, op: 0.34 }, { x0: x0 + 0.02, x1: x1 - 0.02, z: z - 0.07, h: 0.2, op: 0.26 }); }
    if (op.k === 'win' && (op.flowers ?? (!s.noFlowers && DR() < ((op.z ?? 0) > 1.8 ? 0.75 : 0.4)))) {
      const bw = op.w + 0.12, zt = z - 0.05, yb = -0.33, n = Math.max(4, Math.round(bw / 0.11));
      b.box(V(op.x, yb + 0.1, zt - 0.11), [bw, 0.2, 0.2], { mi: SX.box, bevel: 0.012 });
      b.box(V(op.x, yb + 0.1, zt - 0.2), [bw - 0.06, 0.18, 0.02], { mi: SX.box, va: -0.8 });
      for (const sx of [-1, 1]) b.box(V(op.x + sx * (bw / 2 - 0.1), -0.08, zt - 0.27), [0.04, 0.14, 0.12], { mi: S.dark });   // brackets
      for (let i = 0; i < n; i++) { const fx = op.x - bw / 2 + 0.07 + (i * (bw - 0.14)) / (n - 1), fz = zt + 0.02 + DR() * 0.05;
        b.ico(V(fx, yb + 0.1 + (DR() - 0.5) * 0.06, fz), 0.07 + DR() * 0.025, { mi: SX.leaf, scale: [1, 0.8, 0.8] });
        if (i % 2 === 0 || DR() < 0.4) b.ico(V(fx + (DR() - 0.5) * 0.05, yb + 0.04, fz + 0.08 + DR() * 0.06), 0.045 + DR() * 0.02, { mi: SX.fl[(i + seed) % 3] }); }
      extras.shades.push({ x0: op.x - bw / 2, x1: op.x + bw / 2, z: zt - 0.3, h: 0.22, op: 0.3 });
    }
  }
  // a bracket lamp beside the main ground-floor door (when a wall span is free there)
  { const door = ops.filter((op) => (op.k === 'door' || op.k === 'swing') && (op.z ?? 0) < 0.01).sort((p, q) => Math.abs(p.x) - Math.abs(q.x))[0];
    if (DET && door && s.lamp !== false && DR() < (s.lamp ? 2 : 0.65)) for (const sd of DR() < 0.5 ? [1, -1] : [-1, 1]) {
      const lx = door.x + sd * (door.w / 2 + 0.36), lz = FL + Math.min(2.45, door.h + 0.2);
      if (Math.abs(lx) > hw - 0.25 || ops.some((o2) => o2 !== door && Math.abs(o2.x - lx) < o2.w / 2 + (o2.shutters ? o2.w * 0.5 + 0.2 : 0.2) && FL + (o2.z ?? 0) < lz + 0.35 && FL + (o2.z ?? 0) + o2.h > lz - 0.5)) continue;
      b.box(V(lx, -0.03, lz + 0.02), [0.12, 0.06, 0.2], { mi: S.dark, bevel: 0.01 }); b.box(V(lx, -0.17, lz + 0.1), [0.035, 0.28, 0.035], { mi: S.dark });
      b.box(V(lx, -0.3, lz - 0.08), [0.17, 0.17, 0.03], { mi: S.dark }); b.box(V(lx, -0.3, lz - 0.2), [0.13, 0.13, 0.22], { mi: SX.lamp });
      for (const [dx, dy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) b.box(V(lx + dx * 0.07, -0.3 + dy * 0.07, lz - 0.2), [0.02, 0.02, 0.24], { mi: S.dark });
      b.lathe([[0.12, lz - 0.33], [0.1, lz - 0.31], [0.0, lz - 0.36]], { seg: 4, rot: Math.PI / 4, loc: V(lx, -0.3, 0), mi: S.dark, smooth: false });
      b.lathe([[0.13, lz - 0.08], [0.02, lz + 0.04], [0.0, lz + 0.05]], { seg: 4, rot: Math.PI / 4, loc: V(lx, -0.3, 0), mi: S.dark, smooth: false });
      extras.lamps.push({ p: [lx, -0.3, lz - 0.2] }); break; }
  }
  // doorways that show a room (batwing doors, an open door): the backing and the body behind the siding are carved
  // around them so the dark interior is not hidden behind a solid wall
  const tun = (s.openings || []).filter((op) => op.k === 'swing' || (op.k === 'door' && op.open)).map((op) => {
    const z0 = FL + (op.z ?? 0); return { x0: op.x - op.w / 2 - 0.01, x1: op.x + op.w / 2 + 0.01, z0, z1: z0 + op.h + 0.01, d: (op.k === 'swing' ? 0.6 : op.deep ?? 1.3) + 0.01 }; }).sort((p, q) => p.x0 - q.x0);
  // ---- facade segments (false front outline)
  let segs;
  if (fr.kind === 'step') segs = [[-hf, -fr.mid / 2, fr.top - fr.step], [-fr.mid / 2, fr.mid / 2, fr.top], [fr.mid / 2, hf, fr.top - fr.step]];
  else if (fr.kind === 'step3') segs = [[-hf, -fr.mid / 2 - fr.mid2, fr.top - 2 * fr.step], [-fr.mid / 2 - fr.mid2, -fr.mid / 2, fr.top - fr.step], [-fr.mid / 2, fr.mid / 2, fr.top], [fr.mid / 2, fr.mid / 2 + fr.mid2, fr.top - fr.step], [fr.mid / 2 + fr.mid2, hf, fr.top - 2 * fr.step]];
  else segs = [[-hf, hf, fr.kind === 'gable' ? H : fr.top]];
  const sid = s.siding || 'clap', sOpt = { tilt: sid === 'clap' ? 0.024 : 0, bh: sid === 'clap' ? 0.24 : 0.6, jit: sid === 'clap' ? 0.35 : 0.08 };
  for (const [x0, x1, top] of segs) {
    sidingInto(b, x0, x1, 0, top, holes, S.wall, sOpt);
    let xc = x0;   // backing (closes the false front from behind), open where a doorway shows a room
    for (const t of tun) { if (t.x1 <= x0 || t.x0 >= x1) continue; const a = Math.max(x0, t.x0), c = Math.min(x1, t.x1);
      if (a > xc) bx(b, xc, a, 0.1, 0.24, 0, top, S.side);
      bx(b, a, c, 0.1, 0.24, t.z1, top, S.side); if (t.z0 > 0.01) bx(b, a, c, 0.1, 0.24, 0, t.z0 - 0.004, S.interior);
      xc = c; }
    if (xc < x1) bx(b, xc, x1, 0.1, 0.24, 0, top, S.side);
  }
  if (fr.kind === 'gable') {   // siding continues up into the gable triangle
    const rise = fr.rise, xr = (z) => { const k = Math.max(0, 1 - (z - H) / rise); return [-hf * k, hf * k]; };
    sidingInto(b, -hf, hf, H, H + rise, holes, S.wall, Object.assign({}, sOpt, { xr }));
    extrude(b, [[-hf, H], [hf, H], [0, H + rise]], 'y', 0.1, 0.24, S.side);
  }
  // batten strips over flat boards
  if (sid === 'batten') for (const [x0, x1, top] of segs) for (let x = x0 + 0.2; x < x1 - 0.1; x += 0.34) {
    const zr = [[0, top]]; let iv = zr;
    for (const h of holes) if (x > h.x0 - 0.03 && x < h.x1 + 0.03) iv = iv.flatMap(([p, q]) => { const o = []; if (h.z0 > p) o.push([p, Math.min(q, h.z0)]); if (h.z1 < q) o.push([Math.max(p, h.z1), q]); return o.filter(([a, c]) => c - a > 0.02); });
    for (const [p, q] of iv) bx(b, x - 0.035, x + 0.035, -0.03, 0.01, p, q, S.wall, { va: 0.5 });
  }
  // corner boards and the cornices (cap + frieze + brackets: the dark shadow band under every overhang)
  const cornice = (x0, x1, T, endL, endR) => {
    bx(b, x0, x1, -0.05, 0.2, T - 0.44, T - 0.13, S.trim, { bevel: 0.01 });
    bx(b, x0 - 0.07, x1 + 0.07, -0.15, 0.24, T - 0.2, T - 0.12, S.trim, { bevel: 0.01 });
    bx(b, x0 - 0.14, x1 + 0.14, -0.25, 0.28, T - 0.12, T, s.capDark ? S.dark : S.trim, { bevel: 0.02 });
    const nb = Math.max(2, Math.round((x1 - x0) / 0.85)); for (let i = 0; i <= nb; i++) { const x = lerp(x0 + 0.08, x1 - 0.08, i / nb); bx(b, x - 0.04, x + 0.04, -0.2, -0.04, T - 0.46, T - 0.2, S.trim, { bevel: 0.01, va: -0.4 }); }
    if (endL) bx(b, x0 - 0.02, x0 + 0.12, -0.05, 0.25, 0, T - 0.12, S.trim, { bevel: 0.01 });
    if (endR) bx(b, x1 - 0.12, x1 + 0.02, -0.05, 0.25, 0, T - 0.12, S.trim, { bevel: 0.01 });
  };
  if (fr.kind !== 'gable') segs.forEach(([x0, x1, top], i) => cornice(x0, x1, top, i === 0 || segs[i - 1][2] < top, i === segs.length - 1 || segs[i + 1][2] < top));
  else {
    for (const sd of [-1, 1]) bx(b, sd < 0 ? -hf - 0.02 : hf - 0.12, sd < 0 ? -hf + 0.12 : hf + 0.02, -0.05, 0.25, 0, H, S.trim, { bevel: 0.01 });
    const L = Math.hypot(hf + 0.25, fr.rise + 0.18), ang = Math.atan2(fr.rise, hf);
    for (const sd of [-1, 1]) b.box(V(sd * (hf + 0.25) / 2, -0.1, H + fr.rise / 2 + 0.06), [L, 0.12, 0.2], { M: ry(sd * ang), mi: S.trim, bevel: 0.015 });
  }
  if (s.quoins) for (const sd of [-1, 1]) for (let z = 0.0, k = 0; z < segs[sd < 0 ? 0 : segs.length - 1][2] - 0.7; z += 0.42, k++) { const wq = k % 2 ? 0.34 : 0.52, e = sd < 0 ? -hf : hf; bx(b, sd < 0 ? e - 0.03 : e - wq, sd < 0 ? e + wq : e + 0.03, -0.06, 0.26, z + 0.02, z + 0.38, S.stone, { bevel: 0.015 }); }
  for (const z of s.belt || []) bx(b, -hf, hf, -0.07, 0.2, FL + z - 0.1, FL + z + 0.06, S.trim, { bevel: 0.01 });
  { const dz = (s.openings || []).filter((op) => (op.k === 'door' || op.k === 'swing') && (op.z ?? 0) < 0.01).map((op) => ({ x0: op.x - op.w / 2 - 0.11, x1: op.x + op.w / 2 + 0.11, z0: -1, z1: 9 }));
    for (const [p, q] of intervals(-hf, hf, 0, FL + 0.18, dz)) bx(b, p, q, -0.06, 0.2, 0, FL + 0.18, S.dark, { bevel: 0.01 }); }   // base board, stopped at the doors

  // ---- body and roof behind the front
  // body behind the siding; doorways that show a room (batwing doors, an open door) are carved out of it so their dark
  // interior is not hidden behind the body's front face
  { let xc = -hw;
    for (const t of tun) {
      if (t.x0 > xc) bx(b, xc, t.x0, 0.24, D, 0, H, S.side);
      bx(b, t.x0, t.x1, 0.24, D, t.z1, H, S.side); bx(b, t.x0, t.x1, 0.24, D, 0, t.z0 - 0.004, S.interior); bx(b, t.x0, t.x1, t.d, D, t.z0 - 0.004, t.z1, S.side);
      xc = t.x1;
    }
    if (xc < hw) bx(b, xc, hw, 0.24, D, 0, H, S.side); }
  if (fr.kind === 'gable' || s.roof === 'gable') {
    const rise = fr.rise ?? s.rise ?? 2.2, ov = 0.3, y0 = fr.kind === 'gable' ? -0.35 : 0.2, L = Math.hypot(hw + ov, rise * (hw + ov) / hw), ang = Math.atan2(rise, hw);
    for (const sd of [-1, 1]) b.box(V(sd * (hw + ov) / 2, (y0 + D + ov) / 2, H + rise * (1 - (hw + ov) / 2 / hw) + 0.06), [L, D + ov - y0, 0.12], { M: ry(sd * ang), mi: S.roof, bevel: 0.02 });
    extrude(b, [[-hw, H], [hw, H], [0, H + rise]], 'y', D - 0.24, D, S.side);
  } else {   // shed roof hidden behind the false front, sloping down to the back wall
    const front = Math.max(H, Math.min(H + 0.5, segs.reduce((m, sg) => Math.min(m, sg[2]), 99) - 0.45));
    if (front > H + 0.01) extrude(b, [[0.24, H], [D, H], [0.24, front]], 'x', -hw, hw, S.side);
    extrude(b, [[0.2, front], [D + 0.3, H - 0.04], [D + 0.3, H + 0.08], [0.2, front + 0.12]], 'x', -hw - 0.15, hw + 0.15, S.roof);
  }

  // ---- boardwalk + porch
  const pr = s.porch || { P: 2.2, kind: 'shed', h: 3.2, posts: 4 }, P = pr.P, np = Math.round((W + 0.08) / 0.2);
  if (P > 0) {
    bx(b, -hw - 0.04, hw + 0.04, -P + 0.04, 0.0, 0, FL - 0.05, S.joist);
    for (let i = 0; i < np; i++) { const x = -hw - 0.04 + (i + 0.5) * ((W + 0.08) / np); bx(b, x - 0.092, x + 0.092, -P - 0.02, 0.0, FL - 0.055, FL, S.plank, { bevel: 0.008, va: b.u(-1, 1) }); }
    bx(b, -hw - 0.04, hw + 0.04, -P - 0.05, -P + 0.0, FL - 0.24, FL - 0.06, S.dark, { bevel: 0.008 });
    if (pr.steps) for (const sx of pr.steps) { bx(b, sx - 0.6, sx + 0.6, -P - 0.36, -P - 0.02, 0, FL * 0.5, S.plank, { bevel: 0.01 }); }
  }
  if (P > 0 && pr.kind !== 'none') {
    const yP = -P + 0.16, n = pr.posts, xs = Array.from({ length: n }, (_, i) => -hw + 0.14 + ((W - 0.28) * i) / (n - 1)), top = pr.h;
    const postTop = pr.kind === 'balcony' ? top + 1.02 : top - 0.2;
    for (const x of xs) bx(b, x - 0.075, x + 0.075, yP - 0.075, yP + 0.075, FL - 0.02, postTop, S.post, { bevel: 0.015 });
    for (const x of xs) for (const sd of [-1, 1]) { if ((x === xs[0] && sd < 0) || (x === xs[n - 1] && sd > 0)) continue; b.box(V(x + sd * 0.24, yP, top - 0.42), [0.62, 0.07, 0.07], { M: ry(sd * RAD(-42)), mi: S.post, bevel: 0.01 }); }
    if (pr.kind === 'shed') {
      bx(b, -hw - 0.05, hw + 0.05, yP - 0.09, yP + 0.09, top - 0.22, top, S.post, { bevel: 0.012 });
      const rise = pr.rise ?? 0.42, yF = -P - 0.14, yB = 0.0, z = (y) => top + ((y - yP) * rise) / (yB - yP), t = 0.08;
      extrude(b, [[yF, z(yF)], [yB, z(yB)], [yB, z(yB) + t], [yF, z(yF) + t]], 'x', -hw - 0.12, hw + 0.12, S.roof, { va: 0 });
      for (let x = -hw - 0.05; x < hw + 0.1; x += 0.5) extrude(b, [[yF, z(yF) + t], [yB, z(yB) + t], [yB, z(yB) + t + 0.03], [yF, z(yF) + t + 0.03]], 'x', x, x + 0.05, S.roof, { va: -0.6 });
      bx(b, -hw - 0.15, hw + 0.15, yF - 0.045, yF, z(yF) - 0.14, z(yF) + t + 0.03, S.trim, { bevel: 0.01 });   // fascia
      bx(b, -hw - 0.12, hw + 0.12, -0.08, 0.05, z(yB) - 0.06, z(yB) + t + 0.04, S.trim);                          // flashing at the wall
      extras.awning = { y: yF, z: z(yF), top, yP };
    } else if (pr.kind === 'balcony') {
      const zb = top;
      bx(b, -hw - 0.06, hw + 0.06, -P - 0.06, 0.0, zb - 0.2, zb, S.joist);
      for (let i = 0; i < np; i++) { const x = -hw - 0.04 + (i + 0.5) * ((W + 0.08) / np); bx(b, x - 0.092, x + 0.092, -P - 0.04, 0.0, zb - 0.02, zb + 0.03, S.plank, { bevel: 0.008, va: b.u(-1, 1) }); }
      bx(b, -hw - 0.1, hw + 0.1, -P - 0.1, -P - 0.04, zb - 0.32, zb + 0.02, S.trim, { bevel: 0.01 });   // fascia
      bx(b, -hw - 0.1, hw + 0.1, -P - 0.06, 0.0, zb - 0.22, zb - 0.18, S.dark, { va: -0.6 });
      // railing: front + both ends
      const rails = [[[-hw, yP], [hw, yP]], [[-hw + 0.0, yP], [-hw + 0.0, -0.06]], [[hw, yP], [hw, -0.06]]];
      for (const [[ax, ay], [cx, cy]] of rails) {
        const Lr = Math.hypot(cx - ax, cy - ay), along = ax !== cx;
        for (const [zz, th] of [[zb + 0.96, 0.07], [zb + 0.16, 0.05]]) bx(b, Math.min(ax, cx) - (along ? 0.05 : 0.05), Math.max(ax, cx) + 0.05, Math.min(ay, cy) - 0.05, Math.max(ay, cy) + 0.05, zz - th / 2, zz + th / 2, S.post, { bevel: 0.01 });
        const nb = Math.round(Lr / 0.17);
        for (let i = 1; i < nb; i++) { const t = i / nb, x = lerp(ax, cx, t), y = lerp(ay, cy, t); bx(b, x - 0.022, x + 0.022, y - 0.022, y + 0.022, zb + 0.19, zb + 0.93, S.post); }
      }
      if (pr.roof) {   // roof over the balcony on taller posts
        const rt = pr.roof; for (const x of xs) bx(b, x - 0.06, x + 0.06, yP - 0.06, yP + 0.06, zb + 1.0, rt - 0.2, S.post, { bevel: 0.012 });
        bx(b, -hw - 0.05, hw + 0.05, yP - 0.08, yP + 0.08, rt - 0.22, rt, S.post, { bevel: 0.012 });
        const rise = 0.4, yF = -P - 0.14, yB = 0.0, z = (y) => rt + ((y - yP) * rise) / (yB - yP), t = 0.08;
        extrude(b, [[yF, z(yF)], [yB, z(yB)], [yB, z(yB) + t], [yF, z(yF) + t]], 'x', -hw - 0.12, hw + 0.12, S.roof, { va: 0 });
        bx(b, -hw - 0.15, hw + 0.15, yF - 0.045, yF, z(yF) - 0.14, z(yF) + t + 0.03, S.trim, { bevel: 0.01 });
      }
    }
  }
  // (round 8) shade bands under the cornices, the porch roof and the balcony, and a drainpipe down one corner
  if (DET) {
    if (fr.kind !== 'gable') for (const [x0, x1, top] of segs) extras.shades.push({ x0, x1, z: top - 0.44, h: 0.62, op: 0.42 });
    else extras.shades.push({ x0: -hf, x1: hf, z: H + 0.1, h: 0.5, op: 0.3 });
    if (P > 0 && pr.kind === 'shed') { const zt = pr.h + (pr.rise ?? 0.42); extras.shades.push({ x0: -hw, x1: hw, z: zt - 0.06, h: Math.min(1.25, (zt - FL) * 0.5), op: 0.4 }); }
    if (P > 0 && pr.kind === 'balcony') extras.shades.push({ x0: -hw, x1: hw, z: pr.h - 0.32, h: 0.8, op: 0.36 });
    for (const sg of s.signs || []) if (!sg.noBoard) extras.shades.push({ x0: sg.x - sg.w / 2 - 0.05, x1: sg.x + sg.w / 2 + 0.05, z: sg.z - sg.h / 2 - 0.09, h: 0.26, op: 0.3 });
    if (s.pipe !== false) for (const sd of DR() < 0.5 ? [1, -1] : [-1, 1]) {
      const px = sd * (hw - 0.22), seg = segs.find(([a, c]) => px >= a && px <= c) || segs[0], ztop = (fr.kind === 'gable' ? H : seg[2]) - 0.5;
      if (ops.some((o2) => Math.abs(o2.x - px) < o2.w / 2 + (o2.shutters ? o2.w * 0.5 + 0.2 : 0.18))) continue;
      if ((s.signs || []).some((sg) => Math.abs(sg.x - px) < sg.w / 2 + 0.2 && sg.z - sg.h / 2 < ztop)) continue;
      const z0 = (P > 0 ? FL : 0) + 0.2;
      b.cyl(V(px, -0.1, z0), V(px, -0.1, ztop - 0.1), 0.045, null, { seg: 6, mi: SX.pipe, smooth: true });
      b.box(V(px, -0.12, ztop), [0.2, 0.16, 0.2], { mi: SX.pipe, bevel: 0.015 });                                   // hopper head
      b.cyl(V(px, -0.1, z0 + 0.04), V(px, -0.28, z0 - 0.12), 0.045, null, { seg: 6, mi: SX.pipe, smooth: true });   // shoe
      for (let zz = z0 + 0.7; zz < ztop - 0.3; zz += 1.3) b.box(V(px, -0.06, zz), [0.12, 0.08, 0.03], { mi: S.dark });   // straps
      break;
    }
  }
  // collision boxes (local) for the clipping check
  const maxTop = Math.max(...segs.map((sg) => sg[2])) + (fr.kind === 'gable' ? fr.rise + 0.2 : 0);
  extras.cols = [[-hf - 0.15, hf + 0.15, -0.13, D, 0, maxTop, 'front']];
  if (extras.doors) {   // an open doorway is a real gap in the front: wall left / right of it, lintel, floor, and the room behind the vestibule
    const od = extras.doors[0], a = od.x - od.w / 2 - 0.12, c = od.x + od.w / 2 + 0.12;
    extras.cols = [[-hf - 0.15, a, -0.13, D, 0, maxTop, 'front'], [c, hf + 0.15, -0.13, D, 0, maxTop, 'frontR'], [a, c, -0.13, D, od.z + od.h + od.tz + 0.15, maxTop, 'lintel'],
      [a, c, -0.13, D, 0, od.z, 'floor', { floor: true }], [a, c, od.deep, D, 0, maxTop, 'inside']];
  }
  if (P > 0) { extras.cols.push([-hw - 0.04, hw + 0.04, -P - 0.05, 0, 0, FL, 'walk', { floor: true }]); for (const sx of pr.steps || []) extras.cols.push([sx - 0.6, sx + 0.6, -P - 0.36, -P - 0.02, 0, FL * 0.5, 'step', { floor: true }]); }
  if (P > 0 && pr.kind !== 'none') {
    const yP = -P + 0.16, n = pr.posts, top = pr.h, postTop = pr.kind === 'balcony' ? (pr.roof ? pr.roof : top + 1.02) : top - 0.2;
    for (let i = 0; i < n; i++) { const x = -hw + 0.14 + ((W - 0.28) * i) / (n - 1); extras.cols.push([x - 0.075, x + 0.075, yP - 0.075, yP + 0.075, FL, postTop, 'post' + i], [i === 0 ? x : x - 0.5, i === n - 1 ? x : x + 0.5, yP - 0.04, yP + 0.04, top - 0.66, top - 0.18, 'brace' + i]); }
    if (pr.kind === 'shed') extras.cols.push([-hw - 0.15, hw + 0.15, -P - 0.19, 0, top - 0.22, top + (pr.rise ?? 0.42) + 0.12, 'awning']);
    else { extras.cols.push([-hw - 0.1, hw + 0.1, -P - 0.1, 0, top - 0.32, top + 1.0, 'balcony']); if (pr.roof) extras.cols.push([-hw - 0.15, hw + 0.15, -P - 0.19, 0, pr.roof - 0.22, pr.roof + 0.55, 'broof']); }
  }
  for (const sg of s.signs || []) {
    const y = sg.y ?? -0.12, d = sg.depth ?? 0.07;
    if (!sg.noBoard) bx(b, sg.x - sg.w / 2 - 0.09, sg.x + sg.w / 2 + 0.09, y, y + d, sg.z - sg.h / 2 - 0.09, sg.z + sg.h / 2 + 0.09, sg.frameMi ?? S.trim, { bevel: 0.015 });
    extras.signs.push(Object.assign({}, sg, { p: [sg.x, y - 0.006, sg.z] }));
  }
  return [b, mats, extras];
}

// ------------------------------------------------------------------ lettering (canvas texture on a plane)
export const FONT = '"Rockwell Extra Bold", "Rockwell", Georgia, serif';
export function signTex(sg) {
  const ppm = sg.ppm ?? 260, w = Math.min(4096, Math.round(sg.w * ppm)), h = Math.min(2048, Math.round(sg.h * ppm));
  return canvasTex(w, h, (g) => {
    const bd = Math.round(h * 0.07);
    if (!sg.clear) { g.fillStyle = sg.bg || '#3f5a49'; g.fillRect(0, 0, w, h); g.strokeStyle = sg.line || sg.fg || '#efd9a0'; g.lineWidth = Math.max(2, Math.round(h * 0.035)); g.strokeRect(bd, bd, w - 2 * bd, h - 2 * bd); }   // clear: gilt letters on glass
    const lines = String(sg.text).split('\n'), fs = Math.round((h * (sg.fs ?? 0.62)) / lines.length);
    g.font = `${sg.weight || ''} ${fs}px ${sg.font || FONT}`; g.textAlign = 'center'; g.textBaseline = 'middle';
    const spacing = sg.spacing ?? 0.08;
    lines.forEach((ln, i) => {
      const cy = h / 2 + (i - (lines.length - 1) / 2) * fs * 1.08 + fs * 0.04;
      const chars = [...ln], cw = chars.map((c) => g.measureText(c).width), tot = cw.reduce((a, c) => a + c, 0) + spacing * fs * (chars.length - 1);
      const sc = Math.min(1, (w - 4 * bd) / tot); let x = w / 2 - (tot * sc) / 2;
      g.save(); g.translate(0, cy); g.scale(1, 1);
      chars.forEach((c, k) => {
        const cx = x + (cw[k] * sc) / 2;
        if (sg.shadow !== false) { g.fillStyle = sg.shadowCol || 'rgba(0,0,0,0.28)'; g.save(); g.translate(cx + fs * 0.045, fs * 0.05); g.scale(sc, 1); g.fillText(c, 0, 0); g.restore(); }
        g.fillStyle = sg.fg || '#efd9a0'; g.save(); g.translate(cx, 0); g.scale(sc, 1); g.fillText(c, 0, 0); g.restore();
        x += (cw[k] + spacing * fs) * sc;
      });
      g.restore();
    });
    if (sg.stars) { g.fillStyle = sg.fg; for (const sx of [bd * 3.2, w - bd * 3.2]) { g.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + (i * Math.PI) / 5, r = i % 2 ? h * 0.09 : h * 0.22; g.lineTo(sx + Math.cos(a) * r, h / 2 + Math.sin(a) * r); } g.fill(); } }
  });
}
// place the sign planes of a building (extras.signs) into a three.js parent, using the same placement as World.add
export function addSigns(parent, extras, pos, rotDeg) {
  const g = new THREE.Group(); g.position.set(pos[0], pos[2] || 0, -pos[1]); g.rotation.y = RAD(rotDeg); parent.add(g);
  for (const sg of extras.signs) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(sg.w, sg.h), new THREE.MeshLambertMaterial({ map: signTex(sg), alphaTest: sg.clear ? 0.5 : 0 }));
    m.position.set(sg.p[0], sg.p[2], -sg.p[1]); m.receiveShadow = true; m.castShadow = false; g.add(m);
  }
  shadeDecals(g, extras.shades || []);
  return g;
}
// (round 8) the dark band under an overhang, as Rover draws it: the wall about 40 % darker just under the eave, fading out
// downward. A plane 8 mm in front of the wall with a vertical alpha gradient (dark cool tone, no lighting), so it reads by
// day and by night alike. shades: [{ x0, x1, z (top), h, op, y? }] in the building's local frame (wall plane y = 0).
let SHADE_TEX = null;
export function shadeTex() {
  return SHADE_TEX ||= canvasTex(8, 128, (c, w, h) => { const gr = c.createLinearGradient(0, 0, 0, h);
    for (let i = 0; i <= 8; i++) { const f = i / 8; gr.addColorStop(f, `rgba(255,255,255,${(Math.pow(1 - f, 1.8)).toFixed(3)})`); }
    c.fillStyle = gr; c.fillRect(0, 0, w, h); });
}
export function shadeDecals(parent, shades, color = '#160f1c') {
  for (const sh of shades) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(sh.x1 - sh.x0, sh.h), new THREE.MeshBasicMaterial({ map: shadeTex(), color: new THREE.Color(sh.color || color), transparent: true, opacity: sh.op, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
    m.position.set((sh.x0 + sh.x1) / 2, sh.z - sh.h / 2, -(sh.y ?? -0.009)); m.renderOrder = 2; m.castShadow = false; m.receiveShadow = false; parent.add(m);
  }
}

// ------------------------------------------------------------------ street props
export function hitchRail(seed, L = 2.6) {
  const b = new MB(seed);
  for (const sx of [-1, 1]) { bx(b, sx * L / 2 - 0.07, sx * L / 2 + 0.07, -0.07, 0.07, -0.05, 1.0, 0, { bevel: 0.015 }); b.box(V(sx * L / 2, 0, 1.03), [0.17, 0.17, 0.06], { mi: 0, bevel: 0.015 }); }
  b.cyl(V(-L / 2 - 0.1, 0, 0.93), V(L / 2 + 0.1, 0, 0.93), 0.055, null, { seg: 7, mi: 1, smooth: false, rot: 0.3 });
  for (const sx of [-0.5, 0.4]) b.cyl(V(sx, 0, 0.93), V(sx + 0.03, 0.02, 0.55), 0.012, null, { seg: 4, mi: 2 });   // hanging rope ends
  return [b, [M('#8a6a4a', { var: 0.08 }), M('#9b7a55', { var: 0.06 }), M('#c9b48a', { var: 0.03 })]];
}
export function waterTrough(seed, L = 1.9, Wd = 0.62, H = 0.55) {
  const b = new MB(seed), t = 0.06;
  for (const sy of [-1, 1]) for (let k = 0; k < 2; k++) bx(b, -L / 2, L / 2, sy * Wd / 2 - t / 2, sy * Wd / 2 + t / 2, 0.06 + k * (H - 0.06) / 2, 0.06 + (k + 1) * (H - 0.06) / 2 - 0.008, 0, { bevel: 0.012, va: b.u(-1, 1) });
  for (const sx of [-1, 1]) bx(b, sx * L / 2 - t / 2 + sx * 0.0, sx * L / 2 + t / 2, -Wd / 2 - 0.03, Wd / 2 + 0.03, 0.04, H + 0.01, 0, { bevel: 0.012 });
  bx(b, -L / 2, L / 2, -Wd / 2, Wd / 2, 0.04, 0.1, 0);
  b.poly([V(-L / 2 + 0.03, -Wd / 2 + 0.03, H - 0.1), V(L / 2 - 0.03, -Wd / 2 + 0.03, H - 0.1), V(L / 2 - 0.03, Wd / 2 - 0.03, H - 0.1), V(-L / 2 + 0.03, Wd / 2 - 0.03, H - 0.1)], 1, 0);
  for (const sx of [-0.55, 0.55]) bx(b, sx * L / 2 - 0.03, sx * L / 2 + 0.03, -Wd / 2 - 0.045, Wd / 2 + 0.045, 0.03, H + 0.015, 2, { bevel: 0.006 });
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) bx(b, sx * (L / 2 - 0.12) - 0.05, sx * (L / 2 - 0.12) + 0.05, sy * (Wd / 2 - 0.08) - 0.05, sy * (Wd / 2 - 0.08) + 0.05, -0.02, 0.06, 0);
  return [b, [M('#7d5c40', { var: 0.08 }), M('#7f9aab', { var: 0 }), M('#3a383e', { var: 0.03 })]];
}
export function lampPost(seed, h = 3.1) {
  const b = new MB(seed);
  bx(b, -0.11, 0.11, -0.11, 0.11, -0.02, 0.35, 0, { bevel: 0.02 });
  b.cyl(V(0, 0, 0.3), V(0, 0, h - 0.3), 0.055, 0.045, { seg: 8, mi: 0, smooth: false });
  b.lathe([[0.07, h - 0.36], [0.09, h - 0.3], [0.06, h - 0.26]], { seg: 8, mi: 0, smooth: false });
  // lantern: 4 glass sides, cap
  const z0 = h - 0.27, z1 = h + 0.08; bx(b, -0.13, 0.13, -0.13, 0.13, z0 - 0.03, z0, 0, { bevel: 0.01 });
  bx(b, -0.115, 0.115, -0.115, 0.115, z0, z1, 1);
  for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) bx(b, sx * 0.12 - 0.015, sx * 0.12 + 0.015, sy * 0.12 - 0.015, sy * 0.12 + 0.015, z0, z1, 0);
  b.lathe([[0.17, z1], [0.17, z1 + 0.025], [0.04, z1 + 0.15], [0.03, z1 + 0.2], [0.045, z1 + 0.22], [0, z1 + 0.25]], { seg: 4, rot: Math.PI / 4, mi: 0, smooth: false });
  return [b, [M('#2f2e35', { var: 0.04 }), M('#e9dcae', { var: 0.02 })]];
}
// telegraph pole; returns insulator tops (local) for wiring
export function telegraphPole(seed, h = 7.2, arm = 1.7) {
  const b = new MB(seed), tops = [];
  b.cyl(V(0, 0, -0.1), V(0, 0, h), 0.12, 0.09, { seg: 7, mi: 0, smooth: false, rot: b.u(0, 1) });
  for (const [zz, a] of [[h - 0.35, arm], [h - 0.95, arm * 0.8]]) {
    bx(b, -a / 2, a / 2, -0.06, 0.06, zz - 0.06, zz + 0.06, 0, { bevel: 0.01 });
    for (const sx of [-0.42, -0.2, 0.2, 0.42]) { const x = (sx * a) / 0.9; if (Math.abs(x) > a / 2 - 0.05) continue; b.cyl(V(x, 0, zz + 0.06), V(x, 0, zz + 0.2), 0.035, 0.03, { seg: 6, mi: 1, smooth: false }); tops.push(V(x, 0, zz + 0.17)); }
    for (const sd of [-1, 1]) b.box(V(sd * 0.22, 0, zz - 0.22), [0.5, 0.04, 0.04], { M: ry(sd * RAD(-48)), mi: 0 });
  }
  const cols = [[-0.12, 0.12, -0.12, 0.12, -0.1, h, 'shaft'], [-arm / 2, arm / 2, -0.07, 0.07, h - 1.25, h - 0.1, 'arms', { prop: false }]];
  return [b, [M('#6e5a48', { var: 0.08 }), M('#5f9a87', { var: 0.03 })], tops, cols];
}
// a sagging wire between two world points (Blender coords)
export function wireInto(b, a, c, sag = 0.45, mi = 0, r = 0.014) {
  const n = 14, pts = Array.from({ length: n + 1 }, (_, i) => { const t = i / n; return a.clone().lerp(c, t).sub(V(0, 0, sag * 4 * t * (1 - t))); });
  b.tube(pts, r, { seg: 4, mi });
}
export function waterTower(seed) {
  const b = new MB(seed), Hl = 6.0, R = 1.75, Ht = 2.7;
  const legs = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sy]) => [V(sx * 1.55, sy * 1.55, 0), V(sx * 1.2, sy * 1.2, Hl)]);
  for (const [p0, p1] of legs) b.cyl(p0, p1, 0.12, 0.1, { seg: 4, mi: 0, smooth: false, rot: Math.PI / 4 });
  for (let i = 0; i < 4; i++) { const [a0, a1] = legs[i], [c0, c1] = legs[(i + 1) % 4];
    for (const [t0, t1] of [[0.08, 0.5], [0.5, 0.92]]) { b.cyl(a0.clone().lerp(a1, t0), c0.clone().lerp(c1, t1), 0.035, null, { seg: 4, mi: 0, smooth: false }); b.cyl(c0.clone().lerp(c1, t0), a0.clone().lerp(a1, t1), 0.035, null, { seg: 4, mi: 0, smooth: false }); }
    b.cyl(a0.clone().lerp(a1, 0.5), c0.clone().lerp(c1, 0.5), 0.05, null, { seg: 4, mi: 0, smooth: false }); }
  bx(b, -1.75, 1.75, -1.75, 1.75, Hl - 0.05, Hl + 0.12, 0, { bevel: 0.02 });
  const prof = Array.from({ length: 5 }, (_, i) => [R * (1 - 0.03 * Math.sin((Math.PI * i) / 4)), Hl + 0.12 + (Ht * i) / 4]);
  b.lathe(prof, { seg: 18, mi: 1, smooth: false, cap_top: false });
  for (const zz of [0.3, 1.1, 1.9, 2.5]) b.lathe([[R + 0.02, Hl + 0.12 + zz - 0.03], [R + 0.04, Hl + 0.12 + zz], [R + 0.02, Hl + 0.12 + zz + 0.03]], { seg: 18, mi: 2, smooth: false, cap_top: false, cap_bot: false });
  b.lathe([[R + 0.22, Hl + Ht + 0.1], [R + 0.22, Hl + Ht + 0.2], [0.12, Hl + Ht + 1.25], [0.0, Hl + Ht + 1.32]], { seg: 18, mi: 3, smooth: false });
  b.cyl(V(R * 0.7, -R * 0.7, Hl + 0.6), V(R * 0.95 + 0.45, -R * 0.95 - 0.45, Hl - 0.3), 0.09, 0.07, { seg: 6, mi: 2, smooth: false });
  // ladder
  for (const sx of [-0.22, 0.22]) b.cyl(V(sx, -1.75, 0), V(sx, -1.42, Hl + 0.1), 0.025, null, { seg: 4, mi: 0, smooth: false });
  for (let k = 1; k < 18; k++) { const t = k / 18; b.cyl(V(-0.22, -1.75 + 0.33 * t, Hl * t), V(0.22, -1.75 + 0.33 * t, Hl * t), 0.015, null, { seg: 4, mi: 0, smooth: false }); }
  return [b, [M('#7a5f47', { var: 0.08 }), M('#9a7652', { var: 0.06 }), M('#3a383e', { var: 0.03 }), M('#6f5d52', { var: 0.05 })]];
}
export function bench(seed, L = 1.7) {
  const b = new MB(seed);
  for (let k = 0; k < 2; k++) bx(b, -L / 2, L / 2, -0.2 + k * 0.2, -0.02 + k * 0.2, 0.43, 0.48, 0, { bevel: 0.01, va: b.u(-1, 1) });
  for (const sx of [-1, 1]) { bx(b, sx * (L / 2 - 0.12) - 0.04, sx * (L / 2 - 0.12) + 0.04, -0.18, -0.1, 0, 0.43, 1, { bevel: 0.01 }); bx(b, sx * (L / 2 - 0.12) - 0.04, sx * (L / 2 - 0.12) + 0.04, 0.1, 0.18, 0, 0.9, 1, { bevel: 0.01 }); }
  for (const zz of [0.62, 0.82]) bx(b, -L / 2, L / 2, 0.16, 0.2, zz - 0.05, zz + 0.05, 0, { bevel: 0.01 });
  return [b, [M('#9c7a52', { var: 0.08 }), M('#6e5038', { var: 0.06 })]];
}
// covered wagon whose canvas sits INSIDE the bed (bows socketed in the side boards, canvas edge tucked behind them)
export function coveredWagonT(seed, o = {}) {
  const b = new MB(seed), Wd = 1.2, Ln = 3.1, z0 = 0.78, sideH = 0.5, P = (x, y, z) => V(x, y, z);
  bx(b, -Wd / 2, Wd / 2, -Ln / 2, Ln / 2, z0 - 0.06, z0 + 0.02, 0, { bevel: 0.01 });
  for (const sd of [-1, 1]) {
    for (let k = 0; k < 2; k++) bx(b, sd * Wd / 2 - 0.035, sd * Wd / 2 + 0.035, -Ln / 2, Ln / 2, z0 + k * sideH / 2, z0 + (k + 1) * sideH / 2 - 0.01, k ? 4 : 0, { bevel: 0.012, va: b.u(-1, 1) });
    for (const yy of [-1.3, -0.45, 0.45, 1.3]) bx(b, sd * (Wd / 2 + 0.035), sd * (Wd / 2 + 0.075), yy - 0.035, yy + 0.035, z0 - 0.02, z0 + sideH + 0.02, 1, { bevel: 0.008 });
  }
  for (const end of [-1, 1]) for (let k = 0; k < 2; k++) bx(b, -Wd / 2 - 0.035, Wd / 2 + 0.035, end * Ln / 2 - 0.035, end * Ln / 2 + 0.035, z0 + k * sideH / 2, z0 + (k + 1) * sideH / 2 - 0.01, k ? 4 : 0, { bevel: 0.012 });
  bx(b, -0.07, 0.07, -Ln / 2 - 0.2, Ln / 2 + 0.2, z0 - 0.2, z0 - 0.07, 1, { bevel: 0.01 });
  const wheel = (c, R) => {
    const n = 14, axis = V(1, 0, 0);
    b.lathe([[R - 0.06, -0.04], [R, -0.04], [R + 0.012, -0.03], [R + 0.012, 0.03], [R, 0.04], [R - 0.06, 0.04], [R - 0.06, -0.04]], { seg: 22, M: ry(Math.PI / 2), loc: c, mi: 1, cap_top: false, cap_bot: false, smooth: false, mis: [1, 2, 2, 2, 1, 1] });
    b.lathe([[0, -0.09], [0.09, -0.09], [0.1, -0.04], [0.1, 0.06], [0.07, 0.11], [0, 0.11]], { seg: 10, M: ry(Math.PI / 2), loc: c, mi: 2, smooth: false });
    for (let i = 0; i < n; i++) { const a = (2 * Math.PI * i) / n, d = V(0, Math.cos(a), Math.sin(a)); b.cyl(c.clone().addScaledVector(d, 0.09), c.clone().addScaledVector(d, R - 0.05), 0.02, 0.015, { seg: 4, mi: 1, cap: false, smooth: false }); }
  };
  for (const [yy, RR] of [[-1.0, 0.48], [1.05, 0.62]]) { bx(b, -Wd / 2 - 0.28, Wd / 2 + 0.28, yy - 0.06, yy + 0.06, z0 - 0.2, z0 - 0.08, 1, { bevel: 0.01 }); for (const sd of [-1, 1]) wheel(P(sd * (Wd / 2 + 0.2), yy, RR), RR); }
  // tongue resting on the ground, a step, a seat box
  const tg0 = P(0, -Ln / 2 - 0.1, z0 - 0.15), tg1 = P(0, -Ln / 2 - 2.3, 0.06);
  b.cyl(tg0, tg1, 0.05, 0.045, { seg: 5, mi: 1, smooth: false }); b.box(tg1.clone().add(V(0, 0.15, 0.02)), [0.7, 0.07, 0.07], { mi: 1, bevel: 0.01 });
  bx(b, -Wd / 2 + 0.06, Wd / 2 - 0.06, -Ln / 2 + 0.05, -Ln / 2 + 0.45, z0 + 0.02, z0 + 0.42, 0, { bevel: 0.015 });
  // bows: inverted U from inside the side boards (socketed 0.25 m deep), canvas on top of them
  const nb = 5, top = z0 + sideH, Hb = 1.05, m = 12, rows = [];
  for (let i = 0; i < nb; i++) { const y = lerp(-Ln / 2 + 0.25, Ln / 2 - 0.2, i / (nb - 1)); const ring = []; for (let j = 0; j <= m; j++) { const th = (Math.PI * j) / m; ring.push(P(Math.cos(th) * (Wd / 2 - 0.06), y, top - 0.25 + 0.25 * Math.min(1, Math.sin(th) * 4) + Math.sin(th) * Hb)); } b.tube(ring, 0.022, { seg: 4, mi: 1 }); rows.push(y); }
  const cover = []; const ny = 2 * (nb - 1);
  for (let i = 0; i <= ny; i++) { const t = i / ny, y = lerp(-Ln / 2 + 0.18, Ln / 2 - 0.12, t), sagk = i % 2 ? 0.965 : 1.0, ring = [];
    for (let j = 0; j <= m; j++) { const th = (Math.PI * j) / m, rr = (Wd / 2 - 0.03) * sagk, zz = top - 0.08 + (Math.sin(th) * Hb + 0.2 * Math.min(1, Math.sin(th) * 4)) * (sagk + (1 - sagk) * 0.5); ring.push(P(Math.cos(th) * rr, y, Math.max(top - 0.08, zz))); }
    cover.push(ring); }
  for (let i = 0; i < ny; i++) for (let j = 0; j < m; j++) b.poly([cover[i][j], cover[i + 1][j], cover[i + 1][j + 1], cover[i][j + 1]], 3, i % 2 ? 0.12 : -0.12);
  // ends: drawn-in puckered opening, dark inside
  for (const [i, sg] of [[0, -1], [ny, 1]]) { const ring = cover[i], cen = ring.reduce((s, p) => s.add(p), V()).multiplyScalar(1 / ring.length); cen.z = top + 0.3;
    const inner = ring.map((p) => p.clone().lerp(cen, 0.3).add(V(0, sg * 0.1, 0)));
    for (let j = 0; j < m; j++) b.poly([ring[j], ring[j + 1], inner[j + 1], inner[j]], 3, 0.3); b.poly(inner, 5, 0); }
  return [b, [M('#8a6142', { var: 0.08 }), M('#5a3e2b', { var: 0.08 }), M('#2f2d33', { var: 0.04 }), M(o.canvas || '#e8dcc0', { var: 0.03 }), M(o.paint || '#4f6f8a', { var: 0.05 }), EM('#2a2023', 1)]];
}
// wheel leaning with its top toward +x (rotate 180 for a wall on the other side); the rim touches z = 0
export function wagonWheelLeaning(seed, R = 0.55, lean = 12) {
  const b = new MB(seed), c = V(0, 0, R * Math.cos(RAD(lean)) + 0.012), M_ = ry(Math.PI / 2 + RAD(lean));
  b.lathe([[R - 0.06, -0.04], [R, -0.04], [R + 0.01, 0], [R, 0.04], [R - 0.06, 0.04], [R - 0.06, -0.04]], { seg: 20, M: M_, loc: c, mi: 0, cap_top: false, cap_bot: false, smooth: false });
  b.lathe([[0, -0.08], [0.08, -0.08], [0.09, 0.08], [0, 0.08]], { seg: 10, M: M_, loc: c, mi: 1, smooth: false });
  for (let i = 0; i < 12; i++) { const a = (2 * Math.PI * i) / 12, d = ap(M_, V(Math.cos(a), Math.sin(a), 0)); b.cyl(c.clone().addScaledVector(d, 0.08), c.clone().addScaledVector(d, R - 0.05), 0.018, 0.013, { seg: 4, mi: 0, cap: false, smooth: false }); }
  return [b, [M('#7d5a3c', { var: 0.08 }), M('#35333a', { var: 0.03 })]];
}
export function well(seed) {
  const b = new MB(seed), R = 0.75;
  for (let k = 0; k < 4; k++) for (let i = 0; i < 9; i++) { const a = ((i + (k % 2) * 0.5) / 9) * Math.PI * 2; b.box(V(Math.cos(a) * R, Math.sin(a) * R, 0.11 + k * 0.2), [0.24, 0.52, 0.19], { M: rz(a), mi: 0, bevel: 0.025, va: b.u(-1, 1) }); }
  b.poly(Array.from({ length: 18 }, (_, i) => V(Math.cos((i / 18) * 6.283) * (R - 0.1), Math.sin((i / 18) * 6.283) * (R - 0.1), 0.6)), 4, 0);
  for (const sd of [-1, 1]) bx(b, sd * 0.95 - 0.06, sd * 0.95 + 0.06, -0.06, 0.06, 0, 2.05, 1, { bevel: 0.012 });
  b.cyl(V(-1.0, 0, 1.55), V(1.0, 0, 1.55), 0.06, null, { seg: 7, mi: 1, smooth: false });
  for (const sd of [-1, 1]) b.box(V(0, sd * 0.42, 2.25), [2.3, 1.0, 0.07], { M: rx(sd * RAD(32)), mi: 2, bevel: 0.015 });
  b.cyl(V(0.1, 0, 1.55), V(0.1, 0, 1.05), 0.008, null, { seg: 4, mi: 3 });
  b.lathe([[0.1, 0.8], [0.13, 1.05], [0.12, 1.06]], { seg: 9, mi: 3, smooth: false, cap_top: false });
  return [b, [M('#9a8f82', { var: 0.12 }), M('#7a5c42', { var: 0.08 }), M('#7a4a38', { var: 0.06 }), M('#5a4a3a', { var: 0.05 }), M('#33424e', { var: 0 })]];
}
export function broom(seed, lean = 0.12) {
  const b = new MB(seed); b.cyl(V(0, 0, 0.25), V(lean, 0, 1.4), 0.018, null, { seg: 5, mi: 0, smooth: false });
  b.lathe([[0.03, 0.25], [0.11, 0.0], [0.13, -0.0], [0.0, 0.0]], { seg: 7, mi: 1, smooth: false, M: rx(0.0) });
  return [b, [M('#a2835a', { var: 0.05 }), M('#cfb36a', { var: 0.06 })]];
}
export function washTub(seed) {
  const b = new MB(seed); b.lathe([[0.0, 0.02], [0.3, 0.02], [0.36, 0.3], [0.34, 0.3], [0.28, 0.06]], { seg: 14, mi: 0, smooth: false, cap_top: false });
  return [b, [M('#8f949c', { var: 0.04 })]];
}
// dry grass tuft with blades leaning out (colours bleached)
export function dryTuft(seed, n = 8, h = 0.3) {
  const b = new MB(seed);
  for (let i = 0; i < n; i++) { const a = b.u(0, 6.28), lean = b.u(0.25, 0.6), hh = h * b.u(0.5, 1.1), w = b.u(0.018, 0.03), d = V(Math.cos(a), Math.sin(a), 0), side = V(-Math.sin(a), Math.cos(a), 0).multiplyScalar(w), base = d.clone().multiplyScalar(b.u(0, 0.05)).add(V(0, 0, -0.02));
    const mid = base.clone().addScaledVector(d, lean * hh * 0.35).add(V(0, 0, hh * 0.55)), tip = base.clone().addScaledVector(d, lean * hh).add(V(0, 0, hh * 0.9));
    b.poly([base.clone().sub(side), base.clone().add(side), mid.clone().addScaledVector(side, 0.6), tip, mid.clone().addScaledVector(side, -0.6)], i % 2, b.u(-1, 1)); }
  return [b, [M('#b49a5e', { var: 0.1 }), M('#93814f', { var: 0.1 })]];
}
// prickly pear / barrel cactus in a half-barrel planter
export function cactusPot(seed) {
  const b = new MB(seed);
  b.lathe([[0.28, 0.0], [0.31, 0.2], [0.3, 0.38], [0.27, 0.38]], { seg: 12, mi: 0, smooth: false, cap_top: false });
  b.poly(Array.from({ length: 12 }, (_, i) => V(Math.cos((i / 12) * 6.283) * 0.28, Math.sin((i / 12) * 6.283) * 0.28, 0.33)), 2, 0);
  for (const zz of [0.08, 0.3]) b.lathe([[0.3, zz - 0.02], [0.31, zz], [0.3, zz + 0.02]], { seg: 12, mi: 1, smooth: false, cap_top: false, cap_bot: false });
  b.lathe([[0.0, 0.33], [0.13, 0.36], [0.16, 0.55], [0.13, 0.8], [0.05, 0.9], [0.0, 0.91]], { seg: 9, mi: 3, smooth: false });
  b.lathe([[0.0, 0.5], [0.07, 0.52], [0.08, 0.66], [0.05, 0.76], [0.0, 0.77]], { seg: 7, mi: 3, smooth: false, loc: V(0.17, 0.02, 0.0) });
  return [b, [M('#7d5a3c', { var: 0.07 }), M('#3a383e', { var: 0.03 }), M('#6b5440', { var: 0.04 }), M('#6f8a4f', { var: 0.05 })]];
}

// ------------------------------------------------------------------ flat 2D backdrop (unlit polys on rings around the set)
class Ring { constructor(c, r) { this.c = V(c[0], c[1], 0); this.r = r; } P(a, z, dr = 0) { return this.c.clone().add(V(Math.cos(a) * (this.r - dr), Math.sin(a) * (this.r - dr), z)); } }
// mesas / buttes: flat tops, cliff, talus apron; lit flank on the sun side, a few strata bands.
// list: [aDeg, widthDeg, height, capFrac] ; colors {body, lit, dark, band}
export function flatMesas(seed, centre, radius, list, baseZ, colors, litRight = true) {
  const R = rng(seed * 13 + 3), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed), mi = { body: 0, lit: 1, dark: 2, band: 3 };
  // u = metres to the right of the mesa centre as seen from the ring centre (angles grow to the left)
  list.forEach(([ad, wd, h, cap = 0.25], k) => {
    const a = RAD(ad), w = (RAD(wd) * radius), tal = w * U(0.16, 0.26), cz = baseZ + h * U(0.32, 0.45), top = baseZ + h, st = w * 0.05, dr = k * 4;
    const Pu = (u, z, d = 0) => ring.P(a - u / radius, z, dr + d), sd = litRight ? 1 : -1, L = -w / 2, Rt = w / 2;
    const outline = [[L - tal, baseZ - 40], [L - tal, baseZ], [L, cz], [L + st * 0.4, top - h * 0.12], [L + st, top], [Rt - st, top], [Rt - st * 0.4, top - h * 0.12], [Rt, cz], [Rt + tal, baseZ], [Rt + tal, baseZ - 40]];
    b.poly(outline.map(([u, z]) => Pu(u, z)), mi.body, 0);
    (b.backdrop ||= { name: `mesas r${radius}`, edges: [] }).edges.push(...[['left', L - tal], ['right', Rt + tal]].map(([side, u]) => ({ side, pts: [Pu(u, baseZ - 40), Pu(u, baseZ)].map((q) => [q.x, q.y, q.z]) })));   // (round 10) BACKDROP EDGE check: the cut below the foot
    const mir = (pts) => pts.map(([u, z]) => [u * sd, z]);
    const fl = w * U(0.22, 0.3);   // sunlit flank (cliff + talus) on the sun side
    b.poly(mir([[Rt - fl, baseZ - 40], [Rt + tal, baseZ - 40], [Rt + tal, baseZ], [Rt, cz], [Rt - st * 0.4, top - h * 0.12], [Rt - st, top], [Rt - fl, top]]).map(([u, z]) => Pu(u, z, 2)), mi.lit, 0);
    b.poly(mir([[L - tal, baseZ - 40], [L + w * 0.3, baseZ - 40], [L + w * 0.26, baseZ + 0.12 * h], [L, cz], [L - tal, baseZ]]).map(([u, z]) => Pu(u, z, 2)), mi.dark, 0);   // shaded talus
    b.poly([[L + st * 0.4, top - h * cap * 0.5], [Rt - st * 0.4, top - h * cap * 0.5], [Rt - st * 0.4, top - h * 0.12], [Rt - st, top], [L + st, top], [L + st * 0.4, top - h * 0.12]].map(([u, z]) => Pu(u, z, 3)), mi.band, 0);   // cap rock
    for (const f of [0.66, 0.52]) { const z0 = baseZ + h * f, z1 = z0 + h * 0.04; b.poly([[L + 0.03 * w, z0], [Rt - 0.03 * w, z0], [Rt - 0.03 * w, z1], [L + 0.03 * w, z1]].map(([u, z]) => Pu(u, z, 3)), mi.dark, 0); }
  });
  return [b, [FLAT(colors.body), FLAT(colors.lit), FLAT(colors.dark), FLAT(colors.band)]];
}
// low rolling hills band with flat scrub dots
export function flatHills(seed, centre, radius, a0, a1, baseZ, hMin, hMax, colors, scrub = 0) {
  const R = rng(seed * 17 + 9), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed);
  const n = 90, pts = []; let ph = U(0, 6), ph2 = U(0, 6);
  for (let i = 0; i <= n; i++) { const t = i / n, a = RAD(lerp(a0, a1, t)), h = hMin + (hMax - hMin) * (0.5 + 0.32 * Math.sin(t * 9 + ph) + 0.18 * Math.sin(t * 23 + ph2)); pts.push([a, baseZ + h]); }
  for (let i = 0; i < n; i++) { const [p0, h0] = pts[i], [p1, h1] = pts[i + 1]; b.poly([ring.P(p0, baseZ - 30), ring.P(p1, baseZ - 30), ring.P(p1, h1), ring.P(p0, h0)], 0, 0); }
  b.backdrop = { name: `hills r${radius}`, edges: [['right', pts[0]], ['left', pts[n]]].map(([side, [a, z]]) => ({ side, pts: [ring.P(a, baseZ - 30), ring.P(a, z)].map((q) => [q.x, q.y, q.z]) })) };   // (round 10) BACKDROP EDGE check
  if (colors.lit) for (let i = 0; i < n; i++) { const [p0, h0] = pts[i], [p1, h1] = pts[i + 1]; if (h1 <= h0) continue; const k = (h1 - h0) / ((p1 - p0) * radius); if (k < 0.05) continue; b.poly([ring.P(p0, h0 - (hMax - hMin) * 0.45, 1), ring.P(p1, h1 - (hMax - hMin) * 0.45, 1), ring.P(p1, h1, 1), ring.P(p0, h0, 1)], 1, 0); }
  for (let k = 0; k < scrub; k++) { const t = U(0.01, 0.99), i = Math.floor(t * n), [p0, h0] = pts[i], a = p0, z = h0 - U(0.5, 0.95) * (hMax - hMin) * 0.6 - U(0, 3), r = U(1.2, 2.6) * radius / 300;
    b.poly(Array.from({ length: 7 }, (_, j) => { const an = (j / 7) * Math.PI * 2; return ring.P(a + (Math.cos(an) * r) / radius, z + Math.sin(an) * r * 0.62, 2); }), 2, 0); }
  return [b, [FLAT(colors.body), FLAT(colors.lit || colors.body), FLAT(colors.scrub || colors.body)]];
}
// flat cartoon clouds: union-of-circles outline with a flat bottom, a light body and a soft-shade underside band
export function flatClouds(seed, centre, radius, list, colors) {
  const R = rng(seed * 7 + 1), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed);
  for (const [ad, z, w] of list) {
    const a = RAD(ad), circles = [], nC = 4 + Math.floor(R() * 3);
    for (let i = 0; i < nC; i++) { const t = (i + 0.5) / nC, cx = (t - 0.5) * w * 0.82, r = w * (0.13 + 0.16 * Math.sin(Math.PI * t)) * U(0.85, 1.15); circles.push([cx, r * 0.55 + U(0, 0.08) * w * 0.3, r]); }
    const outline = [], N = 72, cy0 = w * 0.18;
    for (let i = 0; i < N; i++) {
      const th = (i / N) * Math.PI * 2, d = [Math.cos(th), Math.sin(th) * 0.9]; let best = 0;
      for (const [cx, cy, r] of circles) { const ox = -cx, oy = cy0 * 0 - cy, bq = ox * d[0] + oy * d[1], cq = ox * ox + oy * oy - r * r, disc = bq * bq - cq; if (disc >= 0) best = Math.max(best, -bq + Math.sqrt(disc)); }
      let x = d[0] * best, y = d[1] * best; y = Math.max(y, 0); outline.push([x, y]);
    }
    const P = ([x, y], dr) => ring.P(a + x / radius, z + y, dr);
    b.poly(outline.map((p) => P(p, 0)), 0, 0);
    const bandH = w * 0.07;
    const xs = outline.filter(([, y]) => y < 1e-6).map(([x]) => x), xl = Math.min(...xs, 0), xr = Math.max(...xs, 0);
    if (xr - xl > 1) b.poly([[xl + 0.4, 0], [xr - 0.4, 0], [xr - 0.4 - bandH * 0.6, bandH], [xl + 0.4 + bandH * 0.6, bandH]].map((p) => P(p, 0.5)), 1, 0);
  }
  return [b, [FLAT(colors.body), FLAT(colors.shade)]];
}

// one leaf of a panelled door, hinge at the origin, the leaf running along +y (side = 1) or -y (side = -1); Blender coords
export function doorLeaf(seed, lw, h, color, side = 1) {
  const b = new MB(seed), Y = (y) => side * y;
  bx(b, -0.025, 0.025, Math.min(Y(0.005), Y(lw - 0.005)), Math.max(Y(0.005), Y(lw - 0.005)), 0, h, 0, { bevel: 0.01 });
  const pw = (lw - 0.24) / 2;
  for (const fx of [-1, 1]) for (let i = 0; i < 2; i++) {
    const y0 = 0.08 + i * (pw + 0.08), y1 = y0 + pw;
    for (const [z0, z1] of [[0.12 * h / 2.35, h * 0.45], [h * 0.52, h - 0.12]]) bx(b, fx < 0 ? -0.047 : 0.025, fx < 0 ? -0.025 : 0.047, Math.min(Y(y0), Y(y1)), Math.max(Y(y0), Y(y1)), z0, z1, 0, { bevel: 0.008, va: 0.6 });
  }
  for (const fx of [-1, 1]) bx(b, fx < 0 ? -0.06 : 0.025, fx < 0 ? -0.025 : 0.06, Math.min(Y(lw - 0.13), Y(lw - 0.07)), Math.max(Y(lw - 0.13), Y(lw - 0.07)), h * 0.46, h * 0.5, 1);
  return [b, [M(color, { var: 0.06 }), M('#34323a', { var: 0.03 })]];
}
