/* c_geo.js (cast) - drawing tools for solid people: smooth lofts made from a few rows of numbers, tubes, cloth pieces laid on a surface, pen lines on a surface.
   Everything is a piece {P,N,T,uv}; a Bag joins pieces (own colour, shadow colour, line number, bones) into ONE skinned mesh.
   stack(rows) = body, coat, head from rows [y, half width, front z, back z]   tube(path) = sleeve, leg, lock of hair, wire   patch / ribbon = lapel, pocket / seam, fold */
import * as THREE from 'three';
export const PI = Math.PI, D = PI / 180, clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k, sm = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); }, soft = x => sm(0, 1, x), bump = (x, c, r) => { x = Math.abs(x - c) / r; return x >= 1 ? 0 : (1 - x * x) * (1 - x * x); };
export const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = a => Math.hypot(a[0], a[1], a[2]), nor = a => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], mixv = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
export const rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };

/** smooth curve through rows of numbers (natural cubic spline over the way walked, first `m` numbers count for the way). -> f(0..1) = row; f.at = where each row lies */
export function curve(rows, { m = 3, even = 0 } = {}) {
  const n = rows.length, w = rows[0].length, X = [0]; for (let i = 1; i < n; i++) { let s = 0; for (let j = 0; j < Math.min(m, w); j++) s += (rows[i][j] - rows[i - 1][j]) ** 2; X.push(X[i - 1] + (even ? 1 : Math.pow(Math.max(s, 1e-12), .5 * .75))); } const L = X[n - 1]; X.forEach((x, i) => X[i] = x / L);
  if (n === 2) { const g = u => rows[0].map((a, j) => lerp(a, rows[1][j], clamp(u))); g.at = X; return g; }
  const M = Array.from({ length: w }, (_, j) => { const y = rows.map(r => r[j]), a = Array(n).fill(0), b = Array(n).fill(1), c = Array(n).fill(0), d = Array(n).fill(0); for (let i = 1; i < n - 1; i++) { const h0 = X[i] - X[i - 1], h1 = X[i + 1] - X[i]; a[i] = h0; b[i] = 2 * (h0 + h1); c[i] = h1; d[i] = 6 * ((y[i + 1] - y[i]) / h1 - (y[i] - y[i - 1]) / h0); } for (let i = 1; i < n; i++) { const q = a[i] / b[i - 1]; b[i] -= q * c[i - 1]; d[i] -= q * d[i - 1]; } const r = Array(n).fill(0); for (let i = n - 1; i >= 0; i--) r[i] = (d[i] - (i < n - 1 ? c[i] * r[i + 1] : 0)) / b[i]; return r; });
  const f = u => { u = clamp(u); let i = 0; while (i < n - 2 && u > X[i + 1]) i++; const h = X[i + 1] - X[i], A = (X[i + 1] - u) / h, B = 1 - A, q = h * h / 6, r = Array(w); for (let j = 0; j < w; j++) r[j] = A * rows[i][j] + B * rows[i + 1][j] + ((A * A * A - A) * M[j][i] + (B * B * B - B) * M[j][i + 1]) * q; return r; }; f.at = X; return f;
}
/** any surface at(u, v) -> [x,y,z], u and v 0..1. closed = u goes round */
export function grid(at, nu, nv, { closed = false, flip = false, nrm } = {}) {
  const P = [], N = [], T = [], uv = [], w = closed ? nu : nu + 1, e = 1e-3, g = flip ? -1 : 1; for (let j = 0; j <= nv; j++) for (let i = 0; i < w; i++) { const u = i / nu, v = j / nv, p = at(u, v); P.push(p); uv.push([u, v]);
    let n = nrm && nrm(u, v); if (!n) { for (const q of [e, .006, .03]) { const vv = clamp(v, q, 1 - q), a = closed ? u - e : Math.max(0, u - e), b = closed ? u + e : Math.min(1, u + e); n = cross(sub(at(b, vv), at(a, vv)), sub(at(u, Math.min(1, vv + e)), at(u, Math.max(0, vv - e)))); if (len(n) > 1e-12) break; } n = mul(nor(n), g); } N.push(n); }
  for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const i1 = closed ? (i + 1) % nu : i + 1, a = j * w + i, b = j * w + i1, c = (j + 1) * w + i, d = (j + 1) * w + i1; flip ? T.push([a, c, b], [b, c, d]) : T.push([a, b, c], [b, d, c]); }
  return { P, N, T, uv };
}
const se = (c, n) => Math.sign(c) * Math.pow(Math.abs(c), 2 / n);
/** upright body from rows [y, W, zf, zb, nf=2, nb=2]: half width, front z, back z, squareness in front and at the back. Rows go from top to bottom or the other way.
    .at(a, v): a = angle (0 = front, + = towards +x) · .on(x, y) front point under x · .back(x, y) · .piece({seg, rings, hem}) */
export function stack(rows, { warp } = {}) {
  const R = rows.map(r => [r[0], r[1], r[2], r[3], r[4] ?? 2, r[5] ?? 2]), f = curve(R, { m: 3 }), up = R[0][0] < R[R.length - 1][0], S = {}, W = warp || (p => p);
  S.rows = R; S.f = f; const ring = r => { const cz = (r[2] + r[3]) / 2, dz = (r[2] - r[3]) / 2; return [Math.max(r[1], 0), cz, dz]; };
  S.at = (a, v) => { const r = f(v), [w, cz, dz] = ring(r), s = Math.sin(a), c = Math.cos(a), n = c > 0 ? r[4] : r[5]; return W([w * se(s, n), r[0], cz + dz * se(c, n)]); };
  const Y = []; for (let i = 0; i <= 400; i++) Y.push(f(i / 400)[0]); S.v = y => { let a = 0, b = 400; while (b - a > 1) { const m = (a + b) >> 1; (up ? Y[m] < y : Y[m] > y) ? a = m : b = m; } return clamp((a + clamp((y - Y[a]) / ((Y[b] - Y[a]) || 1e-9))) / 400); };
  const ang = (r, x) => { const q = clamp(Math.abs(x) / (r[1] || 1e-9), 0, 1), n = r[4]; return Math.sign(x) * Math.asin(Math.pow(q, n / 2)); };
  const nrm = (a, v) => { const e = 2e-3, v1 = clamp(v, .002, .998); let n = cross(sub(S.at(a + e, v1), S.at(a - e, v1)), sub(S.at(a, v1 + e), S.at(a, v1 - e))); if (len(n) < 1e-13) n = [0, up ? (v < .5 ? -1 : 1) : (v < .5 ? 1 : -1), 0]; return mul(nor(n), up ? 1 : -1); }; S.nrm = nrm;
  S.pt = (a, y) => { const v = S.v(y); return { p: S.at(a, v), n: nrm(a, v) }; };
  S.on = (x, y) => { const v = S.v(y), a = ang(f(v), x); return { p: S.at(a, v), n: nrm(a, v), a, v }; }; S.back = (x, y) => { const v = S.v(y), r = f(v), a = PI - Math.sign(x || 1) * Math.asin(Math.pow(clamp(Math.abs(x) / (r[1] || 1e-9)), r[5] / 2)); return { p: S.at(a, v), n: nrm(a, v), a, v }; };
  // hem = thickness: the cloth turns in at the last row and closes inside
  S.piece = ({ seg = 48, rings = 40, hem = 0, inn = .03 } = {}) => { const g = grid((u, v) => S.at(u * 2 * PI, v), seg, rings, { closed: true, flip: !up, nrm: (u, v) => nrm(u * 2 * PI, v) }); if (hem) { const a = (u, q) => { const p = S.at(u * 2 * PI, 1), c = [0, p[1], (R[R.length - 1][2] + R[R.length - 1][3]) / 2], d = nor(sub(p, c)); return q < .34 ? p : q < .67 ? add(p, d, -hem) : add(add(p, d, -hem * 1.6), [0, up ? -inn : inn, 0]); }; const o = grid((u, q) => { const p = a(u, q); return q > .99 ? [p[0] * .1, p[1], lerp(p[2], (R[R.length - 1][2] + R[R.length - 1][3]) / 2, .9)] : p; }, seg, 3, { closed: true, flip: !up }); g.inner = o; } return g; };
  return S;
}
/** sweep along points [x,y,z, rx, ry=rx]: round ends. up = direction of ry; n = squareness; under = height of the lower half (flat locks); cap0/cap1 = length of the end cap in radii (0 = flat, open for hem) */
export function tube(pts, { seg = 14, rings = 16, up = [0, 1, 0], n = 2, under = 1, cap0 = 1, cap1 = 1, hem = 0, twist = 0 } = {}) {
  const f = curve(pts.map(p => [p[0], p[1], p[2], p[3], p[4] ?? p[3]])), U = typeof up === 'function' ? up : () => up, fr = s => { const e = 1e-3, t = nor(sub(f(Math.min(1, s + e)), f(Math.max(0, s - e)))); let u = U(s); u = nor(add(u, t, -dot(u, t))); const b = cross(u, t); return { t, u, b }; };
  const pf = s => Math.sqrt(Math.max(0, 1 - s * s)), at = (a, s, q, e) => { const r = f(s), F = fr(s), c = Math.cos(a), i = Math.sin(a), x = se(c, n) * r[3] * q, y = se(i, n) * r[4] * q * (i < 0 ? under : 1); return [0, 1, 2].map(j => r[j] + F.b[j] * x + F.u[j] * y + F.t[j] * e); };
  const nc = Math.max(3, Math.round(seg / 3.4)), V = []; for (let i = 0; i < nc && cap0; i++) { const h = i / nc; V.push([0, Math.sin(h * PI / 2), -Math.cos(h * PI / 2) * cap0 * f(0)[4]]); } for (let i = 0; i <= rings; i++) V.push([i / rings, 1, 0]); for (let i = nc - 1; i >= 0 && cap1; i--) { const h = i / nc; V.push([1, Math.sin(h * PI / 2), Math.cos(h * PI / 2) * cap1 * f(1)[4]]); }
  if (hem) { const r = f(1), k = 1 - hem / r[3]; V.push([1, 1, 0], [1, k, 0], [1, k, 0], [.94, k * .96, 0], [.94, .02, 0]); }
  const m = V.length - 1, X = V.map(q => q), g = grid((u, v) => { const j = clamp(v * m, 0, m), i = Math.min(m - 1, Math.floor(j)), k = j - i, A = X[i], B = X[i + 1]; return at(u * 2 * PI, lerp(A[0], B[0], k), lerp(A[1], B[1], k), lerp(A[2], B[2], k)); }, seg, m, { closed: true, flip: false });
  // the sense of the surface follows from the frame b x u = -t: test one point and turn round if needed
  const c = f(.5), i = Math.floor((V.findIndex(q => q[0] >= .5)) * seg), o = sub(g.P[i], c); if (dot(o, g.N[i]) < 0) { g.N = g.N.map(q => mul(q, -1)); g.T = g.T.map(([a, b, d]) => [a, d, b]); } g.V = g.uv.map(([u, v]) => X[Math.round(v * m)][0]); g.f = f; g.frame = fr;
  g.on = (a, s) => { const p = at(a, s, 1, 0), e = 1e-3, x = sub(at(a + e, s, 1, 0), at(a - e, s, 1, 0)), y = sub(at(a, Math.min(1, s + e), 1, 0), at(a, Math.max(0, s - e), 1, 0)); let q = nor(cross(x, y)); if (dot(q, sub(p, f(s))) < 0) q = mul(q, -1); return { p, n: q }; }; return g;
}
/** ball / egg */
export const ball = (c, r, { seg = 18, rings = 12, rot, n = 2 } = {}) => { const [a, b, d] = Array.isArray(r) ? r : [r, r, r], m = rot && new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rot[0] * D, rot[1] * D, rot[2] * D)).elements, tr = p => m ? [m[0] * p[0] + m[4] * p[1] + m[8] * p[2], m[1] * p[0] + m[5] * p[1] + m[9] * p[2], m[2] * p[0] + m[6] * p[1] + m[10] * p[2]] : p; return grid((u, v) => { const A = u * 2 * PI, B = (v - .5) * PI, q = Math.cos(B); return add(c, tr([a * se(Math.sin(A) * q, n), b * se(Math.sin(B), n), d * se(Math.cos(A) * q, n)])); }, seg, rings, { closed: true, nrm: (u, v) => { const A = u * 2 * PI, B = (v - .5) * PI, q = Math.cos(B); return nor(tr([Math.sin(A) * q / a, Math.sin(B) / b, Math.cos(A) * q / d])); } }); };
/** box with bevelled edges, axes given by rot (degrees) */
export const box = (c, h, r = .004, { rot } = {}) => { const e = 5.5, g = ball(c, h, { seg: 24, rings: 14, rot, n: e }); return g; };
/** lathe round an axis: rows [r, t] */
export const lathe = (c, axis, rows, { seg = 24, front = [0, 0, 1] } = {}) => { const t = nor(axis); let x = cross(t, front); if (len(x) < 1e-6) x = cross(t, [1, 0, 0]); x = nor(x); const y = cross(t, x), m = rows.length - 1, g = grid((u, v) => { const j = v * m, i = Math.min(m - 1, Math.floor(j + 1e-9)), k = j - i, r = lerp(rows[i][0], rows[i + 1][0], k), h = lerp(rows[i][1], rows[i + 1][1], k), a = u * 2 * PI; return [0, 1, 2].map(q => c[q] + t[q] * h + (x[q] * Math.cos(a) + y[q] * Math.sin(a)) * r); }, seg, m, { closed: true, flip: true }); let s = 0; g.P.forEach((p, i) => { s += dot(g.N[i], sub(p, add(c, t, dot(sub(p, c), t)))); }); if (s < 0) { g.N = g.N.map(q => mul(q, -1)); g.T = g.T.map(([a, b, d]) => [a, d, b]); } return split(g, 40); };
/** hard edges: points are doubled where two faces meet at more than `deg` */
export function split(g, deg = 40) {
  const F = g.T.map(([a, b, c]) => nor(cross(sub(g.P[b], g.P[a]), sub(g.P[c], g.P[a])))), by = g.P.map(() => []), P = [], N = [], uv = [], T = g.T.map(t => [...t]), co = Math.cos(deg * D); g.T.forEach((t, i) => { if (len(cross(sub(g.P[t[1]], g.P[t[0]]), sub(g.P[t[2]], g.P[t[0]]))) > 1e-14) t.forEach((v, j) => by[v].push([i, j])); else t.forEach((v, j) => by[v].push([i, j, 1])); });
  by.forEach((L, v) => { const G = []; for (const [i, j, z] of L) { let q = !z && G.find(q => dot(q.n, F[i]) > co); if (!q) { if (z && G.length) q = G[0]; else G.push(q = { n: F[i], s: [0, 0, 0], L: [] }); } if (!z) q.s = add(q.s, F[i]); q.L.push([i, j]); } for (const q of G) { const k = P.length; P.push(g.P[v]); N.push(len(q.s) > 1e-9 ? nor(q.s) : g.N[v]); uv.push(g.uv[v]); for (const [i, j] of q.L) T[i][j] = k; } }); return { P, N, T, uv };
}
/** a piece of cloth laid on a surface: between two edges A(t), B(t) (t 0..1, 2D points) -> on([x,y]) = {p,n}. h = how far it stands off, thick border closed towards the body */
export function patch(on, A, B, { nu = 6, nv = 12, h = .004, deep = .004, puff = 0 } = {}) {
  const pt = (u, v, e) => { const a = A(v), b = B(v), q = on([lerp(a[0], b[0], u), lerp(a[1], b[1], u)]); return add(q.p, q.n, e + puff * Math.sin(PI * u)); }, nn = (u, v) => { const a = A(v), b = B(v); return on([lerp(a[0], b[0], u), lerp(a[1], b[1], u)]).n; };
  const g = grid((u, v) => pt(u, v, h), nu, nv, { nrm: nn }), base = g.P.length, w = nu + 1, B0 = []; for (let i = 0; i <= nu; i++) B0.push([i, 0]); for (let j = 1; j <= nv; j++) B0.push([nu, j]); for (let i = nu - 1; i >= 0; i--) B0.push([i, nv]); for (let j = nv - 1; j > 0; j--) B0.push([0, j]);
  // which way round do the triangles have to go?
  const mid = Math.floor(nv / 2) * w + Math.floor(nu / 2), t = g.T.find(q => q[0] === mid) || g.T[0], turn = dot(cross(sub(g.P[t[1]], g.P[t[0]]), sub(g.P[t[2]], g.P[t[0]])), g.N[mid]) < 0; if (turn) g.T = g.T.map(([a, b, c]) => [a, c, b]);
  const m = B0.length; B0.forEach(([i, j]) => { g.P.push(pt(i / nu, j / nv, -deep)); g.N.push(g.N[j * w + i]); g.uv.push([i / nu, j / nv]); }); for (let q = 0; q < m; q++) { const r = (q + 1) % m, a = B0[q][1] * w + B0[q][0], b = B0[r][1] * w + B0[r][0], c = base + q, d = base + r; turn ? g.T.push([a, b, c], [b, d, c]) : g.T.push([a, c, b], [b, c, d]); } g.edge = B0.map(([i, j]) => j * w + i); return g;
}
/** pen line on a surface: list of {p, n}, width in metres, thin at the ends (t0, t1 = share of the length that tapers) */
export function ribbon(L, w, { t0 = .35, t1 = .35, lift = .0012, prof } = {}) {
  const n = L.length, P = [], N = [], T = [], uv = []; for (let i = 0; i < n; i++) { const a = L[Math.max(0, i - 1)].p, b = L[Math.min(n - 1, i + 1)].p, d = nor(sub(b, a)), s = nor(cross(L[i].n, d)), u = i / (n - 1), k = prof ? prof(u) : Math.min(1, t0 ? .12 + .88 * Math.sin(Math.min(1, u / t0) * PI / 2) : 1, t1 ? .12 + .88 * Math.sin(Math.min(1, (1 - u) / t1) * PI / 2) : 1), r = w * k / 2, c = add(L[i].p, L[i].n, lift); P.push(add(c, s, r), add(c, s, -r)); N.push(L[i].n, L[i].n); uv.push([0, u], [1, u]); if (i) { const q = i * 2; T.push([q - 2, q, q - 1], [q - 1, q, q + 1]); } }
  return { P, N, T, uv };
}
/** a line through 2D points on a surface: line(on, [[x,y],..], w) */
export const line = (on, pts, w, o = {}) => { const m = o.n || Math.max(6, pts.length * 5), f = pts.length > 2 ? curve(pts.map(p => [p[0], p[1]]), { m: 2 }) : (u => mixv(pts[0], pts[1], u)); return ribbon(Array.from({ length: m + 1 }, (_, i) => on(f(i / m))), w, o); };
export const mirror = g => ({ P: g.P.map(p => [-p[0], p[1], p[2]]), N: g.N.map(p => [-p[0], p[1], p[2]]), T: g.T.map(([a, b, c]) => [a, c, b]), uv: g.uv, V: g.V });

// ---------- colours
export const hex = c => { const n = parseInt(c.slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; }, toHex = a => '#' + a.map(x => Math.round(255 * clamp(x)).toString(16).padStart(2, '0')).join(''), mix = (a, b, k) => toHex(hex(a).map((x, i) => lerp(x, hex(b)[i], k)));
/** the shadow colour that belongs to a colour: darker, a step towards violet, never grey */
export const shadeOf = c => { const [r, g, b] = hex(c), l = .3 * r + .59 * g + .11 * b, k = l > .8 ? .80 : lerp(.60, .68, l); return toHex([r * k * (l > .8 ? .98 : 1) + .012, g * k * .90, b * lerp(k, .84, .55) + .035]); };
export const inkOf = c => { const [r, g, b] = hex(c), l = .3 * r + .59 * g + .11 * b; return l < .16 ? toHex([r * .35, g * .3, b * .45]) : toHex([r * .36 + .02, g * .24 + .01, b * .38 + .05]); };

// ---------- one mesh out of many pieces
const lin = h => new THREE.Color(h);
export class Bag {
  constructor(names) { this.ix = Object.fromEntries(names.map((n, i) => [n, i])); this.p = []; this.n = []; this.c = []; this.s = []; this.g = []; this.k = []; this.wi = []; this.ww = []; this.i = []; this.uv = []; }
  /** o: col, shade, gid, lk (0..1 or fn(p, uv, i)), w = bone name | fn(p, uv, i) -> [[index, weight] x4] ; colf(p, uv, i) -> [col, shade] */
  add(g, o) {
    if (!g) return this; if (Array.isArray(g)) { g.forEach(q => this.add(q, o)); return this; } const b = this.p.length / 3, C = o.col ? lin(o.col) : null, S = o.col ? lin(o.shade || shadeOf(o.col)) : null, w = typeof o.w === 'string' ? (() => { const q = [[this.ix[o.w], 1], [0, 0], [0, 0], [0, 0]]; if (this.ix[o.w] == null) throw new Error('no bone ' + o.w); return () => q; })() : o.w;
    g.P.forEach((p, i) => { const N = g.N[i], uv = g.uv ? g.uv[i] : [0, 0]; this.p.push(...p); this.n.push(...N); let c = C, s = S; if (o.colf) { const q = o.colf(p, uv, i); c = lin(q[0]); s = lin(q[1] || shadeOf(q[0])); } this.c.push(c.r, c.g, c.b); this.s.push(s.r, s.g, s.b); this.g.push(o.gid); this.k.push(typeof o.lk === 'function' ? o.lk(p, uv, i) : o.lk ?? 1); const q = w(p, g.V ? [uv[0], g.V[i]] : uv, i); for (let j = 0; j < 4; j++) { this.wi.push(q[j] ? q[j][0] : 0); this.ww.push(q[j] ? q[j][1] : 0); } });
    // the front of every triangle looks where its normals look
    let s0 = 0; for (let i = 0; i < g.T.length; i += Math.max(1, (g.T.length >> 7) | 1)) { const [x, y, z] = g.T[i], m = cross(sub(g.P[y], g.P[x]), sub(g.P[z], g.P[x])); s0 += dot(m, add(add(g.N[x], g.N[y]), g.N[z])); } const F = s0 < 0;
    g.T.forEach(t => F ? this.i.push(b + t[0], b + t[2], b + t[1]) : this.i.push(b + t[0], b + t[1], b + t[2])); if (g.inner) this.add(g.inner, { ...o, col: o.in || inkOf(o.col), shade: undefined, lk: 0 }); return this;
  }
  get tris() { return this.i.length / 3; }
  geometry() {
    const g = new THREE.BufferGeometry(), A = (n, a, k, T = Float32Array) => g.setAttribute(n, new THREE.BufferAttribute(new T(a), k)); A('position', this.p, 3); A('normal', this.n, 3); A('color', this.c, 3); A('shade', this.s, 3); A('gid', this.g, 1); A('lineK', this.k, 1); A('skinIndex', this.wi, 4, Uint16Array); A('skinWeight', this.ww, 4); g.setIndex(new THREE.BufferAttribute(new (this.p.length / 3 > 65535 ? Uint32Array : Uint16Array)(this.i), 1)); return g;
  }
}
