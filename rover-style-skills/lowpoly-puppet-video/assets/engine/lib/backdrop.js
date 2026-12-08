// Flat 2D far backdrop: illustrated mountain ranges on cylinders around the set.
// Drawn like a painted card: each range is one silhouette (the upper envelope of many asymmetric peaks with shoulders,
// twin summits and notches), every visible peak gets a lit face split from its shaded face by an irregular ridge line,
// the tall ones get snow that follows the summit ridges and runs down in tongues and gullies. A soft haze band sits at
// the base of each range. Unlit flat colours, painter's order (far range first), so it stays perfectly clean.
// Units while designing: x = angle around the centre in degrees (90 = straight ahead from camp), z = elevation degrees.
import { THREE, rng } from './core.js';

const D2R = Math.PI / 180;

function makePeak(U, R, x, H, wl, wr) {
  const L = [[-wl * U(1.0, 1.15), 0], [-wl * U(0.64, 0.76), H * U(0.2, 0.3)]];
  if (R() < 0.6) { const sx = U(0.4, 0.5), sz = U(0.5, 0.6); L.push([-wl * (sx + 0.08), H * (sz - 0.05)], [-wl * sx, H * sz], [-wl * (sx - 0.07), H * (sz - 0.02)]); }
  else L.push([-wl * U(0.42, 0.5), H * U(0.45, 0.56)]);
  L.push([-wl * U(0.17, 0.25), H * U(0.77, 0.86)], [0, H]);
  const Rt = [];
  if (R() < 0.5) Rt.push([wr * U(0.12, 0.19), H * U(0.83, 0.89)], [wr * U(0.25, 0.33), H * U(0.9, 0.96)]);
  Rt.push([wr * U(0.43, 0.52), H * U(0.55, 0.68)]);
  if (R() < 0.6) { const sx = U(0.62, 0.7), sz = U(0.36, 0.45); Rt.push([wr * (sx - 0.06), H * (sz + 0.04)], [wr * sx, H * sz], [wr * (sx + 0.07), H * (sz - 0.05)]); }
  Rt.push([wr * U(0.82, 0.9), H * U(0.14, 0.24)], [wr * U(1.0, 1.15), 0]);
  // a little rock irregularity on the long flanks: split each segment once, nudged off the line
  const raw = [...L, ...Rt], pts = [raw[0]];
  for (let i = 1; i < raw.length; i++) {
    const [ax, az] = raw[i - 1], [bx, bz] = raw[i], len = Math.hypot(bx - ax, bz - az);
    if (len > H * 0.25) { const t = U(0.4, 0.6), n = U(-0.035, 0.035) * len; pts.push([ax + (bx - ax) * t - (bz - az) / len * n, az + (bz - az) * t + (bx - ax) / len * n]); }
    pts.push(raw[i]);
  }
  return { x, H, wl, wr, pts: pts.map(([dx, z]) => [x + dx, z]) };
}
function profAt(p, x) {
  const P = p.pts; if (x <= P[0][0] || x >= P[P.length - 1][0]) return -1;
  for (let i = 1; i < P.length; i++) if (x <= P[i][0]) { const t = (x - P[i - 1][0]) / (P[i][0] - P[i - 1][0] || 1); return P[i - 1][1] + (P[i][1] - P[i - 1][1]) * t; }
  return -1;
}

// o: { seed, centre:[x,y] (blender), R (m), eye (m), a0, a1, h:[min,max] elevation deg, slope:[min,max] width/height,
//      fixed:[{x,h,wl,wr}], cols:{shade, lit, snowShade, snowLit}, snowMin (deg), haze:{color, alpha, top (deg), hold (deg)}, order }
export function mountainRange(o) {
  const R0 = rng(o.seed * 977 + 13), U = (a, b) => a + (b - a) * R0(), a0 = o.a0 ?? 5, a1 = o.a1 ?? 195, eye = o.eye ?? 1.4;
  const peaks = (o.fixed || []).map((f) => makePeak(U, R0, f.x, f.h, f.wl, f.wr));
  for (let x = a0 - 6; x < a1 + 6;) {
    const h = U(o.h[0], o.h[1]), wl = h * U(o.slope[0], o.slope[1]), wr = h * U(o.slope[0], o.slope[1]);
    if (!(o.fixed || []).some((f) => Math.abs(f.x - x) < (f.wl + f.wr) * 0.35)) peaks.push(makePeak(U, R0, x, h, wl, wr));
    x += (wl + wr) * U(0.32, 0.55);
  }
  // upper envelope on a fine grid plus every breakpoint (summits stay sharp)
  const xsSet = new Set(); for (let x = a0; x <= a1 + 1e-9; x += 0.05) xsSet.add(+x.toFixed(4));
  for (const p of peaks) for (const [x] of p.pts) if (x > a0 && x < a1) xsSet.add(+x.toFixed(4));
  const xs = [...xsSet].sort((a, b) => a - b), env = [], own = [];
  const floor = (x) => 0.35 + 0.25 * Math.sin(x * 0.21 + o.seed) + 0.15 * Math.sin(x * 0.53 + 2 * o.seed);
  xs.forEach((x, i) => { let best = floor(x), w = -1; peaks.forEach((p, k) => { const z = profAt(p, x); if (z > best) { best = z; w = k; } }); env[i] = best; own[i] = w; });
  const envAt = (x) => { let lo = 0, hi = xs.length - 1; if (x <= xs[0]) return env[0]; if (x >= xs[hi]) return env[hi]; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m; } const t = (x - xs[lo]) / (xs[hi] - xs[lo]); return env[lo] + (env[hi] - env[lo]) * t; };

  const pos = [], col = [], c = (h) => new THREE.Color(h), C = { shade: c(o.cols.shade), lit: c(o.cols.lit), sS: c(o.cols.snowShade || o.cols.lit), sL: c(o.cols.snowLit || o.cols.lit) };
  const cx = o.centre[0], cy = o.centre[1], R = o.R;
  const P3 = (x, el) => { const a = x * D2R, z = eye + R * Math.tan(el * D2R); return [cx + Math.cos(a) * R, z, -(cy + Math.sin(a) * R)]; };   // blender (x,y,z) -> three
  const tri = (A, B, Cc, color) => { for (const q of [A, B, Cc]) { pos.push(...P3(q[0], q[1])); col.push(color.r, color.g, color.b); } };
  const poly = (pts, color) => {
    const clean = pts.filter((q, i) => i === 0 || Math.hypot(q[0] - pts[i - 1][0], q[1] - pts[i - 1][1]) > 1e-5);
    if (clean.length < 3) return;
    const tris = THREE.ShapeUtils.triangulateShape(clean.map(([x, z]) => new THREE.Vector2(x, z)), []);
    for (const [i, j, k] of tris) tri(clean[i], clean[j], clean[k], color);
  };
  // 1) body: vertical strips under the envelope (thin, so the cylinder stays round)
  const bottom = -5;
  for (let i = 0; i < xs.length - 1; i++) { const A = [xs[i], bottom], B = [xs[i + 1], bottom], Cc = [xs[i + 1], env[i + 1]], Dd = [xs[i], env[i]]; tri(A, B, Cc, C.shade); tri(A, Cc, Dd, C.shade); }
  // 2) per visible peak: lit face, then snow (shaded part, then lit part)
  peaks.forEach((p, k) => {
    const is = xs.findIndex((x) => Math.abs(x - p.x) < 1e-3); if (is < 0 || Math.abs(env[is] - p.H) > 1e-3) return;
    const S = [p.x, p.H], H = p.H;
    // ridge line from the summit down to the lower right of the face (irregular zig-zag, always inside the silhouette)
    const B = [p.x + p.wr * U(0.2, 0.42), 0]; B[1] = Math.min(H * U(0.05, 0.15), envAt(B[0]) - 0.05 * H);
    const n = 6, ridge = [S], ex = U(0.8, 1.15);
    for (let j = 1; j < n; j++) { const t = j / n; let x = p.x + (B[0] - p.x) * Math.pow(t, ex) + (j % 2 ? 1 : -1) * p.wr * U(0.015, 0.05); x = Math.max(x, p.x + 0.01 * p.wr);
      ridge.push([x, Math.min(H + (B[1] - H) * t, envAt(x) - 0.025 * H)]); }
    ridge.push(B);
    // lit face: summit -> down the left flank (while it is this peak's silhouette) -> across the foot -> up the ridge
    const left = []; for (let j = is - 1; j >= 0 && own[j] === k && env[j] > 0.1 * H; j--) left.push([xs[j], env[j]]);
    if (!left.length) return;
    const Le = left[left.length - 1], m1 = [Le[0] + (B[0] - Le[0]) * 0.35, 0], m2 = [Le[0] + (B[0] - Le[0]) * 0.7, 0];
    m1[1] = Math.min(Le[1] + (B[1] - Le[1]) * 0.35 - H * U(0, 0.06), envAt(m1[0]) - 0.02 * H); m2[1] = Math.min(Le[1] + (B[1] - Le[1]) * 0.7 + H * U(-0.03, 0.05), envAt(m2[0]) - 0.02 * H);
    poly([S, ...left, m1, m2, ...ridge.slice(1).reverse()], C.lit);
    if (!(H >= (o.snowMin ?? 1e9))) return;
    // snow: cap down to a snow line, its lower edge drawn as tongues and gullies, with a long tongue down the ridge
    const zs = H * (1 - U(0.26, 0.38)), zt = zs - H * U(0.1, 0.2);
    const walk = (dir) => { const out = []; for (let j = is + dir; j >= 0 && j < xs.length && own[j] === k; j += dir) {
      if (env[j] <= zs) { const jp = j - dir, t = (env[jp] - zs) / (env[jp] - env[j] || 1); out.push([xs[jp] + (xs[j] - xs[jp]) * t, zs]); return out; } out.push([xs[j], env[j]]); } return out; };
    const sl = walk(-1), sr = walk(1); if (!sl.length || !sr.length) return;
    let ri = ridge.findIndex((q) => q[1] <= zt); if (ri < 1) ri = ridge.length - 1;
    const qa = ridge[ri - 1], qb = ridge[ri], tt = (qa[1] - zt) / (qa[1] - qb[1] || 1), Rt = [qa[0] + (qb[0] - qa[0]) * tt, Math.max(zt, qb[1])];
    const ridgeTop = ridge.slice(1, ri);
    const edge = (from, to, m, side) => { const out = []; for (let j = 1; j < m; j++) { const t = j / m, x = from[0] + (to[0] - from[0]) * t, base = from[1] + (to[1] - from[1]) * t;
      const tongue = j % 2 === (side > 0 ? 1 : 0), z = tongue ? base - H * U(0.06, 0.15) : base + H * U(0.01, 0.05);
      out.push([x, Math.min(z, envAt(x) - 0.02 * H)]); } return out; };
    const SL = sl[sl.length - 1], SR = sr[sr.length - 1];
    const mid = [p.x - (p.x - SL[0]) * 0.08, zs + H * 0.02];
    const leftEdge = [...edge(SL, mid, 4 + Math.floor(R0() * 2), -1), mid];
    const rightEdge = edge(Rt, SR, 3 + Math.floor(R0() * 2), 1);
    poly([S, ...ridgeTop, Rt, ...rightEdge, SR, ...sr.slice(0, -1).reverse()], C.sS);
    poly([S, ...sl, ...leftEdge, Rt, ...ridgeTop.slice().reverse()], C.sL);
  });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const mat = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, fog: false, transparent: true, depthWrite: false });
  const mesh = new THREE.Mesh(g, mat); mesh.renderOrder = o.order ?? -3; mesh.frustumCulled = false;
  // (round 10) BACKDROP EDGE check (lib/edgecheck.js): the range's two ends, from its foot to the ridge there
  mesh.userData.backdrop = `range R${R}`; mesh.userData.backdropEdges = [['right', xs[0], env[0]], ['left', xs[xs.length - 1], env[env.length - 1]]].map(([side, x, top]) => ({ side, pts: [P3(x, bottom), P3(x, top)] }));
  const out = new THREE.Group(); out.add(mesh);
  // 3) haze band at the foot of the range (vertex alpha fades upward)
  if (o.haze) {
    const hp = [], hc = [], hz = c(o.haze.color), seg = 96, rows = [[-5, o.haze.alpha], [o.haze.hold ?? 0.5, o.haze.alpha], [o.haze.top, 0]];
    for (let i = 0; i < seg; i++) { const xa = a0 + (a1 - a0) * i / seg, xb = a0 + (a1 - a0) * (i + 1) / seg;
      for (let r = 0; r < rows.length - 1; r++) { const [e0, al0] = rows[r], [e1, al1] = rows[r + 1];
        const v = [[xa, e0, al0], [xb, e0, al0], [xb, e1, al1], [xa, e0, al0], [xb, e1, al1], [xa, e1, al1]];
        for (const [x, e, al] of v) { hp.push(...P3(x, e)); hc.push(hz.r, hz.g, hz.b, al); } } }
    const hg = new THREE.BufferGeometry(); hg.setAttribute('position', new THREE.Float32BufferAttribute(hp, 3)); hg.setAttribute('color', new THREE.Float32BufferAttribute(hc, 4));
    const hm = new THREE.Mesh(hg, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, fog: false, transparent: true, depthWrite: false }));
    hm.renderOrder = (o.order ?? -3) + 0.5; hm.frustumCulled = false; out.add(hm);
    hm.userData.backdrop = `range haze R${R}`; hm.userData.backdropEdges = [['right', a0], ['left', a1]].map(([side, x]) => ({ side, pts: rows.map(([e]) => P3(x, e)), a: rows.map(([, al]) => al) }));   // (round 10)
  }
  return out;
}
