// Snowy mountain ledge kit (1911 cliff scene), built on the dirB low-poly kit (lowpoly.js World/MB, core.js pipeline).
// Everything new lives here so it can be merged into the kit later:
//   snowShelf()    faceted snow surface cut by a "void" polygon, with an exact height lookup on the facets
//   cliffEdge()    cornice (rounded snow lip) + faceted rock walls dropping 150 m along the edge line
//   snowPine(), snowRock(), deadTree(), footprints()
//   snowRange(), valleyLayer(), skyDome()  flat 2D backdrop (unlit, painter's order)
//   SnowFx         falling flakes, ground spindrift, snow puffs (crisp point discs, depth-written so puppets are occluded)
//   upgradePuppets()  time-offset clock, moving / rotating character overlays (the kit's Puppets.update, extended)
//   obbHits(), bodyObbs()  extra clipping tests (props vs cornice, falling body vs rock)
// Authoring coordinates are Blender's (X right, Y away from the camera, Z up); three = (X, Z, -Y).
import { THREE, rng, OBB, FACE_ZONES } from './core.js';
import { V, MB, M } from './lowpoly.js';

export const T3 = (x, y, z = 0) => [x, z, -y];
const smooth = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hash2 = (i, j, s = 0) => { const x = Math.sin(i * 127.1 + j * 311.7 + s * 74.7) * 43758.5453; return x - Math.floor(x); };

// ------------------------------------------------------------------ 2D helpers (blender X, Y)
export function pointInPoly(x, y, P) {
  let c = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [xi, yi] = P[i], [xj, yj] = P[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c; }
  return c;
}
export function closestOnLine(x, y, L) {
  let best = { d: 1e9 };
  for (let i = 0; i < L.length - 1; i++) {
    const [ax, ay] = L[i], [bx, by] = L[i + 1], abx = bx - ax, aby = by - ay, t = Math.max(0, Math.min(1, ((x - ax) * abx + (y - ay) * aby) / (abx * abx + aby * aby)));
    const px = ax + abx * t, py = ay + aby * t, d = Math.hypot(x - px, y - py); if (d < best.d) best = { d, x: px, y: py, i, t };
  }
  return best;
}
// resample a polyline: original corners kept, each segment cut into pieces of about sp(x, y) metres
export function resample(L, sp) {
  const out = [L[0]];
  for (let i = 0; i < L.length - 1; i++) {
    const [ax, ay] = L[i], [bx, by] = L[i + 1], len = Math.hypot(bx - ax, by - ay), n = Math.max(1, Math.round(len / sp((ax + bx) / 2, (ay + by) / 2)));
    for (let k = 1; k <= n; k++) out.push([ax + ((bx - ax) * k) / n, ay + ((by - ay) * k) / n]);
  }
  return out;
}
// grid axis whose spacing grows away from the stage
export function axis(a, b, f) { const out = [a]; let v = a; while (v < b - 1e-6) { v = Math.min(b, v + f(v)); out.push(v); } return out; }

// ------------------------------------------------------------------ snow surface
// A jittered grid of triangles over the domain; vertices outside the shelf that touch it are pulled onto the edge
// line, so the snow ends exactly on the edge. Each triangle is one flat face with its own small tone shift.
export function snowShelf({ voidPoly, edgeLine, h, xs, ys, seed = 5, color = '#e1e7ef', tone = 0.028 }) {
  const R = rng(seed), nx = xs.length, ny = ys.length, P = new Array(nx * ny), id = (i, j) => j * nx + i;
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    let x = xs[i], y = ys[j];
    if (i > 0 && i < nx - 1) x += (R() - 0.5) * 0.5 * Math.min(xs[i + 1] - xs[i], xs[i] - xs[i - 1]);
    if (j > 0 && j < ny - 1) y += (R() - 0.5) * 0.5 * Math.min(ys[j + 1] - ys[j], ys[j] - ys[j - 1]);
    P[id(i, j)] = { x, y, in: !pointInPoly(x, y, voidPoly) };
  }
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const p = P[id(i, j)]; if (p.in) continue; let touch = false;
    for (let dj = -1; dj <= 1 && !touch; dj++) for (let di = -1; di <= 1; di++) { const q = P[id(Math.min(nx - 1, Math.max(0, i + di)), Math.min(ny - 1, Math.max(0, j + dj)))]; if (q.in) { touch = true; break; } }
    if (touch) { const c = closestOnLine(p.x, p.y, edgeLine); p.x = c.x; p.y = c.y; p.edge = true; }
  }
  const b = new MB(seed), tris = [];
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = P[id(i, j)], b1 = P[id(i + 1, j)], c = P[id(i + 1, j + 1)], d = P[id(i, j + 1)];
    for (const tri of (i + j) % 2 ? [[a, b1, c], [a, c, d]] : [[a, b1, d], [b1, c, d]]) {
      if (!tri.every((p) => p.in || p.edge)) continue;
      const cx = (tri[0].x + tri[1].x + tri[2].x) / 3, cy = (tri[0].y + tri[1].y + tri[2].y) / 3; if (pointInPoly(cx, cy, voidPoly)) continue;
      const area = (tri[1].x - tri[0].x) * (tri[2].y - tri[0].y) - (tri[2].x - tri[0].x) * (tri[1].y - tri[0].y); if (Math.abs(area) < 1e-4) continue;
      const vs = tri.map((p) => V(p.x, p.y, h(p.x, p.y))); if (area < 0) vs.reverse();
      b.poly(vs, 0, R() * 2 - 1); tris.push(vs);
    }
  }
  // exact height on the facets (spatial hash, 1 m cells)
  const cell = new Map(), key = (i, j) => i * 100003 + j;
  tris.forEach((t, k) => { const x0 = Math.floor(Math.min(t[0].x, t[1].x, t[2].x)), x1 = Math.floor(Math.max(t[0].x, t[1].x, t[2].x)), y0 = Math.floor(Math.min(t[0].y, t[1].y, t[2].y)), y1 = Math.floor(Math.max(t[0].y, t[1].y, t[2].y));
    for (let i = x0; i <= x1; i++) for (let j = y0; j <= y1; j++) { const kk = key(i, j); if (!cell.has(kk)) cell.set(kk, []); cell.get(kk).push(k); } });
  const heightAt = (x, y) => {
    const l = cell.get(key(Math.floor(x), Math.floor(y))); if (!l) return null;
    for (const k of l) { const [A, B, C] = tris[k], d = (B.y - C.y) * (A.x - C.x) + (C.x - B.x) * (A.y - C.y), u = ((B.y - C.y) * (x - C.x) + (C.x - B.x) * (y - C.y)) / d, v = ((C.y - A.y) * (x - C.x) + (A.x - C.x) * (y - C.y)) / d, w = 1 - u - v;
      if (u >= -1e-6 && v >= -1e-6 && w >= -1e-6) return u * A.z + v * B.z + w * C.z; }
    return null;
  };
  return { mb: b, mats: [M(color, { var: tone })], heightAt, tris };
}

// ------------------------------------------------------------------ cornice + rock walls along the edge (void on the right of the line)
// Returns two builders: the cornice (snow lip: part of the walking surface) and the walls (rock, snow on ledges).
// cornice profile (outward offset from the edge line, height above the snow at the edge): flush with the snow, a sharp
// overhanging lip, a shaded underside, then the rock starts
export const CORNICE = [[-0.26, -0.03], [-0.08, 0.012], [0.09, 0.004], [0.2, -0.02], [0.2, -0.17], [0.09, -0.27], [-0.03, -0.36]];
export function cliffEdge(edgeLine, h, { seed = 31, sp = () => 0.55, rock = '#686d7d', rock2 = '#5a5f70', frost = '#8c93a6', snow = '#dfe5ee', depths = null } = {}) {
  const pts = resample(edgeLine, sp), n = pts.length;
  const D = depths || [0.45, 1.1, 2.0, 3.2, 4.8, 7, 10, 14, 20, 28, 40, 56, 78, 110, 150];
  const nrm = pts.map((p, k) => { const a = pts[Math.max(0, k - 1)], b = pts[Math.min(n - 1, k + 1)], tx = b[0] - a[0], ty = b[1] - a[1], l = Math.hypot(tx, ty) || 1; return [ty / l, -tx / l]; });
  const top = pts.map(([x, y]) => h(x, y));
  // vertex rows: cornice profile, then the wall going down (outward jitter grows with depth; the top rows stay under the lip)
  const rows = [];
  CORNICE.forEach(([off, dz], r) => rows.push(pts.map(([x, y], k) => { const j = (hash2(k, r, seed) - 0.5) * 0.05, o = off + (r > 0 && r < CORNICE.length - 1 ? j : 0); return V(x + nrm[k][0] * o, y + nrm[k][1] * o, top[k] + dz + (r === 2 ? j * 0.6 : 0)); })));
  D.forEach((dd, r) => rows.push(pts.map(([x, y], k) => {
    // relief: strong inward (behind the lip) buttresses and gullies, outward kept under 0.1 m for the top 10 m so a fall clears the rock
    const amp = 0.12 + 0.07 * Math.pow(dd, 0.75), col = Math.sin(k * 0.9 + seed) * 0.5 + Math.sin(k * 0.37 + r * 0.2) * 0.5;
    let o = -0.06 + amp * ((hash2(k, r + 20, seed) - 0.5) * 1.5 + col * 0.8 - 0.3); if (dd < 10) o = Math.min(o, 0.1);
    const dzj = dd < 1 ? 0 : (hash2(k, r + 40, seed) - 0.5) * 0.5 * Math.min(1.5, dd * 0.35);
    return V(x + nrm[k][0] * o, y + nrm[k][1] * o, top[k] + CORNICE[CORNICE.length - 1][1] - dd + dzj);
  })));
  const cor = new MB(seed), wall = new MB(seed + 1), nC = CORNICE.length;
  const R = rng(seed);
  for (let r = 0; r < rows.length - 1; r++) for (let k = 0; k < n - 1; k++) {
    const A = rows[r][k], B = rows[r][k + 1], C = rows[r + 1][k + 1], Dd = rows[r + 1][k], isC = r < nC - 1, va = R() * 2 - 1;
    for (const tri of [[A, C, B], [A, Dd, C]]) {
      const e1 = tri[1].clone().sub(tri[0]), e2 = tri[2].clone().sub(tri[0]), nn = e1.cross(e2); if (nn.lengthSq() < 1e-10) continue; nn.normalize();
      if (isC) cor.poly(tri, 0, va * 0.6); else wall.poly(tri, nn.z > 0.5 ? 2 : nn.z > 0.22 ? 1 : hash2(k, r + 60, seed) < 0.3 ? 3 : 0, va);
    }
  }
  return { cornice: [cor, [M(snow, { var: 0.03 })]], walls: [wall, [M(rock, { var: 0.13 }), M(frost, { var: 0.08 }), M(snow, { var: 0.03 }), M(rock2, { var: 0.12 })]], pts, nrm, top };
}

// ------------------------------------------------------------------ props
// paint faces of an MB (from face index f0) whose normal points up into material mi
export function paintUp(b, f0, mi, thresh = 0.45) {
  for (let fi = f0; fi < b.f.length; fi++) { const p = b.f[fi].map((i) => b.v[i]), n = V(); for (let i = 0; i < p.length; i++) { const a = p[i], c = p[(i + 1) % p.length]; n.x += (a.y - c.y) * (a.z + c.z); n.y += (a.z - c.z) * (a.x + c.x); n.z += (a.x - c.x) * (a.y + c.y); }
    n.normalize(); if (n.z > thresh) b.mi[fi] = mi; }
}
// icosphere with one extra subdivision (80 faces) for big boulders
const PHI = (1 + Math.sqrt(5)) / 2;
const I0 = [[-1, PHI, 0], [1, PHI, 0], [-1, -PHI, 0], [1, -PHI, 0], [0, -1, PHI], [0, 1, PHI], [0, -1, -PHI], [0, 1, -PHI], [PHI, 0, -1], [PHI, 0, 1], [-PHI, 0, -1], [-PHI, 0, 1]].map((p) => V(...p).normalize());
const F0 = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
function ico80() { const v = I0.map((p) => p.clone()), f = [], mid = new Map(), m = (a, b) => { const k = Math.min(a, b) + '_' + Math.max(a, b); if (!mid.has(k)) { mid.set(k, v.length); v.push(v[a].clone().add(v[b]).normalize()); } return mid.get(k); };
  for (const [a, b, c] of F0) { const ab = m(a, b), bc = m(b, c), ca = m(c, a); f.push([a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]); } return { v, f }; }
const ICO80 = ico80();
export function boulderInto(b, c, r, { scale = [1, 0.85, 0.6], jit = 0.18, flat = -0.35, mi = 0, fine = true } = {}) {
  if (!fine) { b.ico(c, r, { scale, jit, flat_bottom: flat, mi }); return; }
  const vs = ICO80.v.map((v0) => { const p = v0.clone().multiplyScalar(1 + b.u(-jit, jit)); p.set(p.x * scale[0] * r, p.y * scale[1] * r, p.z * scale[2] * r); if (p.z < flat * r * scale[2]) p.z = flat * r * scale[2]; return p.add(c); });
  b._add(vs, ICO80.f, mi, false, null); b._prim(vs, null);
}
export function snowRock(seed, r = 0.5, { scale = [1, 0.85, 0.62], rock = '#757988', snow = '#e0e6ee', thresh = 0.42, fine = true, drift = true } = {}) {
  const b = new MB(seed), f0 = b.f.length;
  boulderInto(b, V(0, 0, 0), r, { scale: [scale[0], scale[1] * b.u(0.85, 1.1), scale[2] * b.u(0.85, 1.15)], fine });
  paintUp(b, f0, 1, thresh);
  if (drift) { const f1 = b.f.length; b.ico(V(b.u(-0.1, 0.1) * r, b.u(-0.1, 0.1) * r, -0.06 * r), r * 1.18, { scale: [scale[0] * 1.05, scale[1] * 1.05, 0.16], jit: 0.12, mi: 1, flat_bottom: -0.2 }); for (let fi = f1; fi < b.f.length; fi++) b.mi[fi] = 1; }   // a low drift round the foot: no hard seam with the snow
  return [b, [M(rock, { var: 0.12 }), M(snow, { var: 0.03 })]];
}
// snow-laden pine: the kit's tiered pine with a snow cap on every tier (jagged snow line, needles showing at the rim)
export function snowPine(seed, h = 6, r = 1.8, tiers = 5, { needles = '#2d4346', snow = '#e0e6ee', trunk = '#4a3a31', snowK = 1 } = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c), k = h / 8;
  b.cyl(V(0, 0, -0.3), V(0, 0, h * 0.42), 0.2 * k, 0.12 * k, { seg: 6, mi: 0, smooth: false });
  for (let i = 0; i < tiers; i++) {
    const t = i / Math.max(1, tiers - 1), z0 = h * (0.16 + 0.6 * t) + U(-0.03, 0.03) * h, th = h * (0.34 - 0.13 * t), rr = r * (1 - 0.7 * t) * U(0.92, 1.06);
    const n = i < tiers - 1 ? [9, 10, 11][Math.floor(b.R() * 3)] : 8, a0 = U(0, 6.28), rim = [], fr = [];
    for (let j = 0; j < n * 2; j++) { const ang = a0 + (Math.PI * j) / n + U(-0.08, 0.08), tip = j % 2 === 0, rad = rr * (tip ? U(0.95, 1.08) : U(0.6, 0.72)), z = z0 - (tip ? 0.1 * th * U(0.6, 1.2) : -0.06 * th);
      rim.push(V(Math.cos(ang) * rad, Math.sin(ang) * rad, z)); fr.push(Math.min(0.92, (tip ? U(0.16, 0.32) : U(0.4, 0.55)) / snowK + 0.05 * t)); }
    const apex = V(U(-0.04, 0.04) * rr, U(-0.04, 0.04) * rr, z0 + th), under = V(0, 0, z0 + th * 0.22), va = U(-0.6, 0.6);
    for (let j = 0; j < rim.length; j++) {
      const a = rim[j], c = rim[(j + 1) % rim.length], a2 = a.clone().lerp(apex, fr[j]), c2 = c.clone().lerp(apex, fr[(j + 1) % rim.length]);
      b.poly([a, c, c2, a2], 1, va); b.poly([a2, c2, apex], 2, va * 0.4); b.poly([c, a, under], 1, va - 0.5);
    }
  }
  b.ico(V(0, 0, -0.08), 0.55 * k * 1.6, { scale: [1, 1, 0.22], jit: 0.15, mi: 2, flat_bottom: -0.2 });   // drift round the trunk
  return [b, [M(trunk, { var: 0.08 }), M(needles, { var: 0.05 }), M(snow, { var: 0.03 })]];
}
// bare dead tree: bent trunk, a broken top, forked branches; thin snow lines on the thick branches, drift at the foot
export function deadTree(seed, h = 3.2, { wood = '#6f655f', snow = '#e0e6ee' } = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c);
  let p = V(0, 0, -0.25), dir = V(0.05, 0.02, 1).normalize(), r = 0.16;
  const segs = 5, branchAt = [];
  for (let i = 0; i < segs; i++) {
    dir = dir.clone().add(V(U(-0.16, 0.16), U(-0.08, 0.08), 0)).normalize(); const L = (h / segs) * (i === 0 ? 1.15 : 1), q = p.clone().addScaledVector(dir, L), r1 = r * 0.78;
    b.cyl(p, q, r, r1, { seg: 7, smooth: false, mi: 0 }); if (i >= 1) branchAt.push([q.clone(), r1, i]); p = q; r = r1;
  }
  b.cyl(p, p.clone().add(V(0.03, 0, 0.12)), r, r * 0.4, { seg: 7, smooth: false, mi: 0 });   // broken top
  const side = [1, -1, 1, -1, 1];
  branchAt.forEach(([q, rr, i], k) => {
    const s = side[k % 5], az = (s > 0 ? 0 : Math.PI) + U(-0.5, 0.5), up = U(0.45, 0.9), d1 = V(Math.cos(az) * Math.cos(up), Math.sin(az) * Math.cos(up) * 0.5, Math.sin(up)).normalize();
    const L1 = U(0.5, 0.9) * (1.2 - i * 0.12), m = q.clone().addScaledVector(d1, L1), rb = rr * 0.55;
    b.cyl(q.clone().addScaledVector(d1, -0.02), m, rb, rb * 0.6, { seg: 5, smooth: false, mi: 0 });
    if (rb > 0.035) b.cyl(q.clone().addScaledVector(d1, 0.03).add(V(0, 0, rb * 0.75)), m.clone().add(V(0, 0, rb * 0.5)), rb * 0.55, rb * 0.3, { seg: 4, smooth: false, mi: 1 });
    for (const f of [-1, 1]) { const d2 = d1.clone().add(V(Math.cos(az + f * 0.9) * 0.5, 0, U(0.1, 0.5))).normalize(), e = m.clone().addScaledVector(d2, L1 * U(0.4, 0.7)); b.cyl(m, e, rb * 0.6, rb * 0.2, { seg: 4, smooth: false, mi: 0 }); }
  });
  b.ico(V(0, 0, -0.06), 0.5, { scale: [1, 0.9, 0.24], jit: 0.15, mi: 1, flat_bottom: -0.2 });
  return [b, [M(wood, { var: 0.1 }), M(snow, { var: 0.03 })]];
}
// boot prints along a path (catmull-rom through pts), two-tone dents slightly above the faceted snow
export function footprints(b, path, heightAt, { stride = 0.72, gauge = 0.13, seed = 1, skipEnd = 0.5, mi = [0, 1] } = {}) {
  const R = rng(seed), c = new THREE.CatmullRomCurve3(path.map(([x, y]) => new THREE.Vector3(x, y, 0))), L = c.getLength(), n = Math.floor((L - skipEnd) / stride);
  for (let i = 0; i < n; i++) {
    const u = (i * stride + R() * 0.06) / L, p = c.getPointAt(u), tg = c.getTangentAt(u), s = i % 2 ? 1 : -1, nx = -tg.y, ny = tg.x;
    const cx = p.x + nx * gauge * s + (R() - 0.5) * 0.04, cy = p.y + ny * gauge * s + (R() - 0.5) * 0.04, ang = Math.atan2(tg.y, tg.x) + (R() - 0.5) * 0.2;
    const ell = (rx, ry, ox, oy, k) => Array.from({ length: 9 }, (_, q) => { const a = (q / 9) * Math.PI * 2, lx = Math.cos(a) * rx + ox, ly = Math.sin(a) * ry * (Math.cos(a) > 0 ? 1 : 0.85) + oy, x = cx + lx * Math.cos(ang) - ly * Math.sin(ang), y = cy + lx * Math.sin(ang) + ly * Math.cos(ang), z = heightAt(x, y); return z == null ? null : V(x, y, z + k); });
    const o = ell(0.15, 0.065, 0, 0, 0.01), inn = ell(0.11, 0.042, 0.01, 0.012, 0.016);
    if (o.includes(null) || inn.includes(null)) continue;
    b.poly(o, mi[0], 0); b.poly(inn, mi[1], 0);
  }
}

// ------------------------------------------------------------------ flat 2D backdrop (degrees: x = azimuth (90 = ahead, +Y), z = elevation)
const D2R = Math.PI / 180;
export function ringPoint(centre, R, eye, xDeg, elDeg) { const a = xDeg * D2R; return [centre[0] + Math.cos(a) * R, eye + R * Math.tan(elDeg * D2R), -(centre[1] + Math.sin(a) * R)]; }
function flatMesh(pos, col, order, alpha = false) {
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, alpha ? 4 : 3));
  const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, fog: false, transparent: true, depthWrite: false }));
  m.renderOrder = order; m.frustumCulled = false; return m;
}
function makePeak(U, R, x, H, wl, wr) {
  const L = [[-wl * U(1.0, 1.15), 0], [-wl * U(0.64, 0.76), H * U(0.2, 0.3)]];
  if (R() < 0.6) { const sx = U(0.4, 0.5), sz = U(0.5, 0.6); L.push([-wl * (sx + 0.08), H * (sz - 0.05)], [-wl * sx, H * sz], [-wl * (sx - 0.07), H * (sz - 0.02)]); } else L.push([-wl * U(0.42, 0.5), H * U(0.45, 0.56)]);
  L.push([-wl * U(0.17, 0.25), H * U(0.77, 0.86)], [0, H]);
  const Rt = []; if (R() < 0.5) Rt.push([wr * U(0.12, 0.19), H * U(0.83, 0.89)], [wr * U(0.25, 0.33), H * U(0.9, 0.96)]);
  Rt.push([wr * U(0.43, 0.52), H * U(0.55, 0.68)]);
  if (R() < 0.6) { const sx = U(0.62, 0.7), sz = U(0.36, 0.45); Rt.push([wr * (sx - 0.06), H * (sz + 0.04)], [wr * sx, H * sz], [wr * (sx + 0.07), H * (sz - 0.05)]); }
  Rt.push([wr * U(0.82, 0.9), H * U(0.14, 0.24)], [wr * U(1.0, 1.15), 0]);
  const raw = [...L, ...Rt], pts = [raw[0]];
  for (let i = 1; i < raw.length; i++) { const [ax, az] = raw[i - 1], [bx, bz] = raw[i], len = Math.hypot(bx - ax, bz - az); if (len > H * 0.25) { const t = U(0.4, 0.6), n = U(-0.035, 0.035) * len; pts.push([ax + (bx - ax) * t - ((bz - az) / len) * n, az + (bz - az) * t + ((bx - ax) / len) * n]); } pts.push(raw[i]); }
  return { x, H, wl, wr, pts: pts.map(([dx, z]) => [x + dx, z]) };
}
function profAt(p, x) { const P = p.pts; if (x <= P[0][0] || x >= P[P.length - 1][0]) return -1; for (let i = 1; i < P.length; i++) if (x <= P[i][0]) { const t = (x - P[i - 1][0]) / (P[i][0] - P[i - 1][0] || 1); return P[i - 1][1] + (P[i][1] - P[i - 1][1]) * t; } return -1; }
// the kit's mountainRange() with a deeper body (o.base: elevation the range stands on, o.bottom: where its body ends) and
// heavier snow (o.snow: [lo, hi] fraction of the height left bare; o.tongue: tongue length). Lit face on the left (key from the left).
export function snowRange(o) {
  const R0 = rng(o.seed * 977 + 13), U = (a, b) => a + (b - a) * R0(), a0 = o.a0 ?? 20, a1 = o.a1 ?? 160, eye = o.eye ?? 1.45, base = o.base ?? 0, bottom = o.bottom ?? base - 6;
  const sn0 = o.snow || [0.26, 0.38], tg = o.tongue || [0.1, 0.2];
  const peaks = (o.fixed || []).map((f) => makePeak(U, R0, f.x, f.h, f.wl, f.wr));
  for (let x = a0 - 6; x < a1 + 6;) { const h = U(o.h[0], o.h[1]), wl = h * U(o.slope[0], o.slope[1]), wr = h * U(o.slope[0], o.slope[1]);
    if (!(o.fixed || []).some((f) => Math.abs(f.x - x) < (f.wl + f.wr) * 0.35)) peaks.push(makePeak(U, R0, x, h, wl, wr)); x += (wl + wr) * U(0.32, 0.55); }
  const xsSet = new Set(); for (let x = a0; x <= a1 + 1e-9; x += 0.05) xsSet.add(+x.toFixed(4));
  for (const p of peaks) for (const [x] of p.pts) if (x > a0 && x < a1) xsSet.add(+x.toFixed(4));
  const xs = [...xsSet].sort((a, b) => a - b), env = [], own = [];
  const floor = (x) => 0.35 + 0.25 * Math.sin(x * 0.21 + o.seed) + 0.15 * Math.sin(x * 0.53 + 2 * o.seed);
  xs.forEach((x, i) => { let best = floor(x), w = -1; peaks.forEach((p, k) => { const z = profAt(p, x); if (z > best) { best = z; w = k; } }); env[i] = best; own[i] = w; });
  const envAt = (x) => { let lo = 0, hi = xs.length - 1; if (x <= xs[0]) return env[0]; if (x >= xs[hi]) return env[hi]; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m; } const t = (x - xs[lo]) / (xs[hi] - xs[lo]); return env[lo] + (env[hi] - env[lo]) * t; };
  const pos = [], col = [], c = (hx) => new THREE.Color(hx), C = { shade: c(o.cols.shade), lit: c(o.cols.lit), sS: c(o.cols.snowShade), sL: c(o.cols.snowLit) };
  const P3 = (x, el) => ringPoint(o.centre, o.R, eye, x, el + base);
  const tri = (A, B, Cc, color) => { for (const q of [A, B, Cc]) { pos.push(...P3(q[0], q[1])); col.push(color.r, color.g, color.b); } };
  const poly = (pts, color) => { const clean = pts.filter((q, i) => i === 0 || Math.hypot(q[0] - pts[i - 1][0], q[1] - pts[i - 1][1]) > 1e-5); if (clean.length < 3) return;
    for (const [i, j, k] of THREE.ShapeUtils.triangulateShape(clean.map(([x, z]) => new THREE.Vector2(x, z)), [])) tri(clean[i], clean[j], clean[k], color); };
  const bot = bottom - base;
  for (let i = 0; i < xs.length - 1; i++) { const A = [xs[i], bot], B = [xs[i + 1], bot], Cc = [xs[i + 1], env[i + 1]], Dd = [xs[i], env[i]]; tri(A, B, Cc, C.shade); tri(A, Cc, Dd, C.shade); }
  peaks.forEach((p, k) => {
    const is = xs.findIndex((x) => Math.abs(x - p.x) < 1e-3); if (is < 0 || Math.abs(env[is] - p.H) > 1e-3) return;
    const S = [p.x, p.H], H = p.H, B = [p.x + p.wr * U(0.2, 0.42), 0]; B[1] = Math.min(H * U(0.05, 0.15), envAt(B[0]) - 0.05 * H);
    const nn = 6, ridge = [S], ex = U(0.8, 1.15);
    for (let j = 1; j < nn; j++) { const t = j / nn; let x = p.x + (B[0] - p.x) * Math.pow(t, ex) + (j % 2 ? 1 : -1) * p.wr * U(0.015, 0.05); x = Math.max(x, p.x + 0.01 * p.wr); ridge.push([x, Math.min(H + (B[1] - H) * t, envAt(x) - 0.025 * H)]); }
    ridge.push(B);
    const left = []; for (let j = is - 1; j >= 0 && own[j] === k && env[j] > 0.1 * H; j--) left.push([xs[j], env[j]]);
    if (!left.length) return;
    const Le = left[left.length - 1], m1 = [Le[0] + (B[0] - Le[0]) * 0.35, 0], m2 = [Le[0] + (B[0] - Le[0]) * 0.7, 0];
    m1[1] = Math.min(Le[1] + (B[1] - Le[1]) * 0.35 - H * U(0, 0.06), envAt(m1[0]) - 0.02 * H); m2[1] = Math.min(Le[1] + (B[1] - Le[1]) * 0.7 + H * U(-0.03, 0.05), envAt(m2[0]) - 0.02 * H);
    poly([S, ...left, m1, m2, ...ridge.slice(1).reverse()], C.lit);
    if (!(H >= (o.snowMin ?? 0))) return;
    const zs = H * (1 - U(sn0[0], sn0[1])), zt = zs - H * U(tg[0], tg[1]);
    const walk = (dir) => { const out = []; for (let j = is + dir; j >= 0 && j < xs.length && own[j] === k; j += dir) { if (env[j] <= zs) { const jp = j - dir, t = (env[jp] - zs) / (env[jp] - env[j] || 1); out.push([xs[jp] + (xs[j] - xs[jp]) * t, zs]); return out; } out.push([xs[j], env[j]]); } return out; };
    const sl = walk(-1), sr = walk(1); if (!sl.length || !sr.length) return;
    let ri = ridge.findIndex((q) => q[1] <= zt); if (ri < 1) ri = ridge.length - 1;
    const qa = ridge[ri - 1], qb = ridge[ri], tt = (qa[1] - zt) / (qa[1] - qb[1] || 1), Rt = [qa[0] + (qb[0] - qa[0]) * tt, Math.max(zt, qb[1])], ridgeTop = ridge.slice(1, ri);
    const edge = (from, to, m, side) => { const out = []; for (let j = 1; j < m; j++) { const t = j / m, x = from[0] + (to[0] - from[0]) * t, bz = from[1] + (to[1] - from[1]) * t, tongue = j % 2 === (side > 0 ? 1 : 0), z = tongue ? bz - H * U(0.06, 0.16) : bz + H * U(0.01, 0.05); out.push([x, Math.min(z, envAt(x) - 0.02 * H)]); } return out; };
    const SL = sl[sl.length - 1], SR = sr[sr.length - 1], mid = [p.x - (p.x - SL[0]) * 0.08, zs + H * 0.02];
    const leftEdge = [...edge(SL, mid, 4 + Math.floor(R0() * 2), -1), mid], rightEdge = edge(Rt, SR, 3 + Math.floor(R0() * 2), 1);
    poly([S, ...ridgeTop, Rt, ...rightEdge, SR, ...sr.slice(0, -1).reverse()], C.sS);
    poly([S, ...sl, ...leftEdge, Rt, ...ridgeTop.slice().reverse()], C.sL);
  });
  const out = new THREE.Group(), body = flatMesh(pos, col, o.order ?? -3); out.add(body);
  // (round 10) BACKDROP EDGE check (lib/edgecheck.js): the range's two ends, from its bottom to the ridge there
  body.userData.backdrop = `snow range R${o.R}`; body.userData.backdropEdges = [['right', xs[0], env[0]], ['left', xs[xs.length - 1], env[env.length - 1]]].map(([side, x, top]) => ({ side, pts: [P3(x, bot), P3(x, top)] }));
  if (o.haze) {   // haze band at the foot (vertex alpha fades upward)
    const hp = [], hc = [], hz = c(o.haze.color), seg = 96, rows = [[bot, o.haze.alpha], [o.haze.hold ?? 0.5, o.haze.alpha], [o.haze.top, 0]];
    for (let i = 0; i < seg; i++) { const xa = a0 + ((a1 - a0) * i) / seg, xb = a0 + ((a1 - a0) * (i + 1)) / seg;
      for (let r = 0; r < rows.length - 1; r++) { const [e0, al0] = rows[r], [e1, al1] = rows[r + 1]; for (const [x, e, al] of [[xa, e0, al0], [xb, e0, al0], [xb, e1, al1], [xa, e0, al0], [xb, e1, al1], [xa, e1, al1]]) { hp.push(...P3(x, e)); hc.push(hz.r, hz.g, hz.b, al); } } }
    const hm = flatMesh(hp, hc, (o.order ?? -3) + 0.5, true); out.add(hm);
    hm.userData.backdrop = `snow range haze R${o.R}`; hm.userData.backdropEdges = [['right', a0], ['left', a1]].map(([side, x]) => ({ side, pts: rows.map(([e]) => P3(x, e)), a: rows.map(([, al]) => al) }));   // (round 10)
  }
  return out;
}
// valley floor seen far below: a line of flat pine silhouettes standing on a filled band, with mist rising above its foot
export function valleyLayer({ seed, centre, R, eye = 1.45, el, a0 = 20, a1 = 160, treeH = [1.2, 2.4], color, mist, order, fillTo = -40, gaps = [] }) {
  const Rr = rng(seed * 53 + 7), U = (a, b) => a + (b - a) * Rr(), pos = [], col = [], C = new THREE.Color(color), P3 = (x, e) => ringPoint(centre, R, eye, x, e);
  const tri = (A, B, Cc) => { for (const q of [A, B, Cc]) { pos.push(...P3(q[0], q[1])); col.push(C.r, C.g, C.b); } };
  const ground = (x) => el + 0.25 * Math.sin(x * 0.11 + seed) + 0.15 * Math.sin(x * 0.29 + seed * 2);
  for (let x = a0; x < a1; x += 0.5) { const g0 = ground(x), g1 = ground(x + 0.5); tri([x, fillTo], [x + 0.5, fillTo], [x + 0.5, g1]); tri([x, fillTo], [x + 0.5, g1], [x, g0]); }
  for (let x = a0; x < a1;) {
    let h = U(treeH[0], treeH[1]); for (const [g0, g1, k] of gaps) if (x > g0 && x < g1) h *= k;
    const w = h * U(0.34, 0.44), g = ground(x) - 0.05;
    for (let t = 0; t < 3; t++) { const z0 = g + h * (0.12 + 0.24 * t), th = h * (0.46 - 0.08 * t), tw = w * (1 - 0.26 * t); tri([x - tw, z0], [x + tw, z0], [x + U(-0.03, 0.03) * w, Math.min(g + h, z0 + th)]); }
    x += w * U(0.7, 1.3);
  }
  const out = new THREE.Group(), body = flatMesh(pos, col, order); out.add(body);
  { const xe = a0 + 0.5 * Math.ceil((a1 - a0) / 0.5);   // (round 10) BACKDROP EDGE check: the filled band's two ends
    body.userData.backdrop = `valley R${R}`; body.userData.backdropEdges = [['right', a0], ['left', xe]].map(([side, x]) => ({ side, pts: [P3(x, fillTo), P3(x, ground(x))] })); }
  if (mist) { const hp = [], hc = [], mc = new THREE.Color(mist.color), seg = 80;
    for (let i = 0; i < seg; i++) { const xa = a0 + ((a1 - a0) * i) / seg, xb = a0 + ((a1 - a0) * (i + 1)) / seg, rows = [[fillTo, mist.alpha], [el + (mist.hold ?? 0.2), mist.alpha], [el + mist.top, 0]];
      for (let r = 0; r < 2; r++) { const [e0, a0_] = rows[r], [e1, a1_] = rows[r + 1]; for (const [x, e, al] of [[xa, e0, a0_], [xb, e0, a0_], [xb, e1, a1_], [xa, e0, a0_], [xb, e1, a1_], [xa, e1, a1_]]) { hp.push(...P3(x, e)); hc.push(mc.r, mc.g, mc.b, al); } } }
    const hm = flatMesh(hp, hc, order + 0.05, true); out.add(hm);
    const rows = [[fillTo, mist.alpha], [el + (mist.hold ?? 0.2), mist.alpha], [el + mist.top, 0]];   // (round 10) BACKDROP EDGE check: the mist's two ends
    hm.userData.backdrop = `valley mist R${R}`; hm.userData.backdropEdges = [['right', a0], ['left', a1]].map(([side, x]) => ({ side, pts: rows.map(([e]) => P3(x, e)), a: rows.map(([, al]) => al) })); }
  return out;
}
// overcast sky dome: elevation gradient, a little brighter toward the low sun on the left
export function skyDome(stops, { glow = '#e9ecef', glowDir = [-0.85, 0.2, -0.3], glowK = 0.35 } = {}) {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { cs: { value: stops.map((s) => new THREE.Color(s[0])) }, ps: { value: stops.map((s) => s[1]) }, gC: { value: new THREE.Color(glow) }, gD: { value: new THREE.Vector3(...glowDir).normalize() }, gK: { value: glowK } },
    vertexShader: 'varying vec3 vD; void main(){ vD = normalize((modelMatrix * vec4(position, 1.0)).xyz - cameraPosition); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `uniform vec3 cs[${stops.length}]; uniform float ps[${stops.length}]; uniform vec3 gC; uniform vec3 gD; uniform float gK; varying vec3 vD;
void main(){ vec3 d = normalize(vD); float z = d.y; vec3 c = cs[0];
  for (int i = 1; i < ${stops.length}; i++) c = mix(c, cs[i], clamp((z - ps[i - 1]) / (ps[i] - ps[i - 1]), 0.0, 1.0));
  float g = pow(max(dot(normalize(vec3(d.x, 0.0, d.z)), normalize(vec3(gD.x, 0.0, gD.z))), 0.0), 3.0) * (1.0 - smoothstep(0.0, 0.5, z));
  gl_FragColor = vec4(mix(c, gC, g * gK), 1.0); }` });
  const me = new THREE.Mesh(new THREE.SphereGeometry(2800, 48, 24), m); me.renderOrder = -10; return me;
}
// flat cloud bands on the sky (crisp-edged, a shade lighter or darker than the sky behind)
export function cloudBands({ centre, R = 2000, eye = 1.45, bands, order = -9.6 }) {
  const pos = [], col = [];
  for (const { x0, x1, el, th, color, seed } of bands) {
    const Rr = rng(seed), C = new THREE.Color(color), n = 28, top = [], bot = [];
    for (let i = 0; i <= n; i++) { const x = x0 + ((x1 - x0) * i) / n, e = Math.sin((Math.PI * i) / n), bumps = 0.35 + 0.65 * Math.abs(Math.sin(i * 0.9 + seed)); top.push([x, el + th * e * bumps * (0.8 + 0.4 * Rr())]); bot.push([x, el - th * 0.18 * e]); }
    const pts = [...bot, ...top.reverse()];
    for (const [i, j, k] of THREE.ShapeUtils.triangulateShape(pts.map(([x, z]) => new THREE.Vector2(x, z)), [])) for (const q of [pts[i], pts[j], pts[k]]) { pos.push(...ringPoint(centre, R, eye, q[0], q[1])); col.push(C.r, C.g, C.b); }
  }
  return flatMesh(pos, col, order);
}

// ------------------------------------------------------------------ height haze on lit materials (the deep cliff fades into the valley mist)
export function heightHaze(mesh, color, y0 = -2, y1 = -45, max = 0.88) {
  const m = mesh.material; if (!m || !m.isMeshLambertMaterial) return;
  m.onBeforeCompile = (sh) => {
    sh.uniforms.hzC = { value: new THREE.Color(color) }; sh.uniforms.hzY = { value: new THREE.Vector3(y0, y1, max) };
    sh.vertexShader = 'varying float vWY;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n  vWY = (modelMatrix * vec4(transformed, 1.0)).y;');
    sh.fragmentShader = 'varying float vWY; uniform vec3 hzC; uniform vec3 hzY;\n' + sh.fragmentShader.replace('#include <fog_fragment>', '#include <fog_fragment>\n  gl_FragColor.rgb = mix(gl_FragColor.rgb, hzC, hzY.z * smoothstep(hzY.x, hzY.y, vWY));');
  };
  m.customProgramCacheKey = () => 'hhaze'; m.needsUpdate = true;
}

// ------------------------------------------------------------------ snow particles (crisp discs; written to depth so a flake in front of a puppet hides it)
const SNOW_VS = `attribute float sz; uniform float kS; uniform vec3 fogP; varying float vF;
void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv; float d = -mv.z;
  gl_PointSize = sz > 0.0 ? max(1.5, sz * kS / d) : 0.0; vF = fogP.z * (1.0 - exp(-max(d - fogP.x, 0.0) / fogP.y)); }`;
const SNOW_FS = `uniform vec3 col; uniform vec3 fogC; varying float vF;
void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; if (dot(q, q) > 1.0) discard; gl_FragColor = vec4(mix(col, fogC, vF), 1.0); }`;
export class SnowPoints {
  constructor(n, { color = '#eef2f8', fog = '#bcc6d4', fogP = [16, 140, 0.75] } = {}) {
    this.n = n; this.pos = new Float32Array(n * 3); this.sz = new Float32Array(n);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3)); g.setAttribute('sz', new THREE.BufferAttribute(this.sz, 1)); this.g = g;
    this.mat = new THREE.ShaderMaterial({ vertexShader: SNOW_VS, fragmentShader: SNOW_FS, uniforms: { kS: { value: 1000 }, col: { value: new THREE.Color(color) }, fogC: { value: new THREE.Color(fog) }, fogP: { value: new THREE.Vector3(...fogP) } }, depthWrite: true, depthTest: true, transparent: false });
    this.obj = new THREE.Points(g, this.mat); this.obj.frustumCulled = false;
  }
  commit(cam, IH) {
    this.mat.uniforms.kS.value = IH / (2 * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)));
    if (FACE_ZONES.length) {   // (opening kit) no flake in front of a face: drop flakes nearer than a head and inside its screen circle
      cam.updateMatrixWorld(); const m = cam.matrixWorldInverse.elements, P = this.pos, S = this.sz;
      const view = (x, y, z) => [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], -(m[2] * x + m[6] * y + m[10] * z + m[14])];
      const heads = FACE_ZONES.map((f) => { const [vx, vy, d] = view(...f.c); return d > 0.2 ? [vx / d, vy / d, f.r / d, d] : null; }).filter(Boolean);
      for (let i = 0; i < this.n; i++) {
        if (!S[i]) continue; const [vx, vy, d] = view(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); if (d <= 0.05) continue;
        const X = vx / d, Y = vy / d, rr = (S[i] * 0.5) / d;
        for (const [hx, hy, hr, hd] of heads) if (d < hd && (X - hx) ** 2 + (Y - hy) ** 2 < (hr + rr) ** 2) { S[i] = 0; FACE_ZONES.masked = (FACE_ZONES.masked || 0) + 1; break; }
      }
    }
    this.g.attributes.position.needsUpdate = true; this.g.attributes.sz.needsUpdate = true;
  }
}

// ------------------------------------------------------------------ puppets: global clock, moving / tipping overlays
// (opening kit) Folded into core.js Puppets.update: it.clock(t), it.state(T) -> { pos, rot, pivot, hidden }, off-frame skip,
// and no limit on the number of characters (the pipeline composites them in batches). Kept as a no-op so the cliff
// prototype's code still runs against the merged kit.
export function upgradePuppets(puppets) { return puppets; }

// ------------------------------------------------------------------ extra clipping tests
const shrinkObb = (o, tol) => new OBB(o.center, o.halfSize.clone().subScalar(tol).max(new THREE.Vector3(5e-4, 5e-4, 5e-4)), o.rotation);
// first intersecting pair between two OBB lists (both shrunk by tol), or null
export function obbHits(A, B, tol = 0.015) {
  const bb = B.map((o) => shrinkObb(o, tol)), box = new THREE.Box3(), corners = (o) => { const out = []; for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) out.push(new THREE.Vector3(sx * o.halfSize.x, sy * o.halfSize.y, sz * o.halfSize.z).applyMatrix3(o.rotation).add(o.center)); return out; };
  const bBoxes = bb.map((o) => new THREE.Box3().setFromPoints(corners(o)));
  for (const oa of A) { const sa = shrinkObb(oa, tol); box.setFromPoints(corners(sa)); for (let i = 0; i < bb.length; i++) if (box.intersectsBox(bBoxes[i]) && sa.intersectsOBB(bb[i])) return sa.center; }
  return null;
}
// a character card as two boxes (legs + torso, head + hat) rotated on screen about its pivot; three.js coords
export function bodyObbs(pos, rotDeg, pivotM = [0, 0], h = 1.6) {
  const a = (-rotDeg * Math.PI) / 180, R3 = new THREE.Matrix3().set(Math.cos(a), -Math.sin(a), 0, Math.sin(a), Math.cos(a), 0, 0, 0, 1), piv = new THREE.Vector3(pos[0] + pivotM[0], pos[1] + pivotM[1], pos[2]);
  const k = h / 1.6, parts = [[0, 0.5 * k, 0.6 * k, 1.0 * k], [0, 1.27 * k, 0.86 * k, 0.6 * k]];
  return parts.map(([cx, cy, w, hh]) => { const c = new THREE.Vector3(pos[0] + cx, pos[1] + cy, pos[2]).sub(piv).applyMatrix3(R3).add(piv); return new OBB(c, new THREE.Vector3(w / 2, hh / 2, 0.15), R3.clone()); });
}
