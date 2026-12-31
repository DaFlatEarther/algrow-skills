// bolt.js - lightning drawn like ink: a white hot core with a cream and a gold edge, kinks, side branches; the hand of light; small sparks on a body.
//   S.actor('bolt', [0,0,0], { a:[x,y,z] from, b:[x,y,z] to, k:1 (0..1 grown from a), seed, r:.05 (m), px:5 (never thinner than that many px), kink:1, bend:[x,y,z] (whole path bows), branch:6, via:[[x,y,z],..], fade:0, colors:[core,mid,edge] })
//   S.actor('lighthand', [x,y,z] = middle of the palm, { open:1, seed, r:1, glow, reach:0..1 (fingers stretched), wrist:[x,y,z] (offset of the arm's end), k }, { ry, rot, scale })   looks towards +z, .2 m high at scale 1, fingers up, thumb at +x
//   S.actor('sparks', [x,y,z], { seed, n:8, r:.4 (m round the point), len:.16, k:1 }, {id})
import * as THREE from 'three';
const V = (x, y, z) => new THREE.Vector3(x, y, z), rnd = s => { let a = (Math.imul(Math.floor(s * 1000) + 17, 2654435761)) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const PUSH = [0, .35, .8], COL = ['#fffef6', '#fff0a6', '#ffc62e'], SEG = 6;
// a bundle of tubes in three coats: core in front, the two edges pushed away from the camera along the line of sight, so any number of tubes melts into one shape
export class Tubes {
  constructor(G, max = 9000, o = {}) {
    this.max = max; this.group = new THREE.Group(); this.P = [0, 1, 2].map(() => new Float32Array(max * 3)); this.I = new Uint32Array(max * 6); this.m = []; this.uP = { value: 1 };
    for (let i = 0; i < 3; i++) { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(this.P[i], 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(max * 3), 3)); g.setIndex(new THREE.BufferAttribute(this.I, 1)); const col = (o.colors || COL)[i], M = G.flat(col, { fresh: true, side: 'double', glow: i ? (i === 1 ? 1.12 : 1) : 1.9, noHaze: true, dimK: 0, uni: { uPush: { value: PUSH[i] }, uPS: this.uP }, pars: '#ifdef IN_VERT\nuniform float uPush, uPS;\n#endif', vertW: 'w += normalize(w - uCamP)*uPush*uPS;', noShadow: true }); const m = new THREE.Mesh(g, M); m.frustumCulled = false; m.userData.noLine = true; m.userData.noShadow = true; this.group.add(m); this.m.push(m); }
    this.begin();
  }
  begin(e1 = .03, e2 = .07) { this.n = 0; this.i = 0; this.e = [0, e1, e2]; }
  // pts: [Vector3], rad(s) in m for s = 0..1 along
  tube(pts, rad, cap = true) {
    const n = pts.length; if (n < 2 || this.n + n * SEG + 2 > this.max) return; const base = this.n; let L = [0]; for (let i = 1; i < n; i++) L.push(L[i - 1] + pts[i].distanceTo(pts[i - 1])); const T = L[n - 1] || 1; let u = null;
    for (let i = 0; i < n; i++) { const t = V(0, 0, 0).subVectors(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)]).normalize(); if (!u) { u = Math.abs(t.y) > .9 ? V(1, 0, 0) : V(0, 1, 0); } u = u.clone().addScaledVector(t, -u.dot(t)); if (u.lengthSq() < 1e-8) u = V(t.y, t.z, t.x).cross(t); u.normalize(); const w = V(0, 0, 0).crossVectors(t, u), r = rad(L[i] / T); for (let j = 0; j < SEG; j++) { const a = j / SEG * 6.28318, cx = Math.cos(a), cy = Math.sin(a); for (let c = 0; c < 3; c++) { const q = r + this.e[c] * (r > 1e-5 ? 1 : 0), o = (this.n + j) * 3, P = this.P[c]; P[o] = pts[i].x + (u.x * cx + w.x * cy) * q; P[o + 1] = pts[i].y + (u.y * cx + w.y * cy) * q; P[o + 2] = pts[i].z + (u.z * cx + w.z * cy) * q; } } this.n += SEG; }
    const I = this.I; for (let i = 0; i < n - 1; i++) for (let j = 0; j < SEG; j++) { const a = base + i * SEG + j, b = base + i * SEG + (j + 1) % SEG, c = a + SEG, d = b + SEG; I[this.i++] = a; I[this.i++] = b; I[this.i++] = c; I[this.i++] = b; I[this.i++] = d; I[this.i++] = c; }
    if (cap) for (const [e, s, q] of [[0, 1, -1], [n - 1, n - 2, 1]]) { const d = V(0, 0, 0).subVectors(pts[e], pts[s]).normalize(), r = rad(e ? 1 : 0); for (let c = 0; c < 3; c++) { const o = this.n * 3, P = this.P[c], h = r * 1.4 + this.e[c] * 1.25; P[o] = pts[e].x + d.x * h; P[o + 1] = pts[e].y + d.y * h; P[o + 2] = pts[e].z + d.z * h; } for (let j = 0; j < SEG; j++) { I[this.i++] = base + e * SEG + j; I[this.i++] = base + e * SEG + (j + 1) % SEG; I[this.i++] = this.n; } this.n++; }
  }
  end(push = 1) { this.uP.value = push; for (const m of this.m) { m.geometry.attributes.position.needsUpdate = true; m.geometry.index.needsUpdate = true; m.geometry.setDrawRange(0, this.i); } }
}
// a jagged way from a to b: big kinks first, small ones on top
export function way(a, b, R, { n = 8, kink = 1, bend = null, via = null } = {}) {
  const base = via ? [a, ...via.map(p => V(...p)), b] : [a, b], out = []; for (let s = 0; s < base.length - 1; s++) { const A = base[s], B = base[s + 1], d = V(0, 0, 0).subVectors(B, A), L = d.length() || 1, m = Math.max(2, Math.round(n / (base.length - 1))), t = d.clone().normalize(), u = (Math.abs(t.y) > .9 ? V(1, 0, 0) : V(0, 1, 0)).cross(t).normalize(), w = V(0, 0, 0).crossVectors(t, u); let sg = R() < .5 ? 1 : -1;
    for (let i = 0; i < m; i++) { const s0 = i / m, e = i || s ? 1 : 0, k = (i ? 1 : .3) * e * L / m * (R() < .35 ? .75 : .28) * kink; if (R() < .72) sg = -sg; const p = A.clone().addScaledVector(d, i ? s0 + (R() - .5) * .6 / m : 0).addScaledVector(u, sg * k * (.5 + R() * .8)).addScaledVector(w, (R() - .5) * k * 1.2); if (bend) p.addScaledVector(V(...bend), Math.sin(Math.PI * s0)); out.push(p); } } out.push(b.clone());
  const fine = [out[0]]; for (let i = 1; i < out.length; i++) { const A = out[i - 1], B = out[i], L = A.distanceTo(B); fine.push(A.clone().lerp(B, .42 + R() * .16).add(V(R() - .5, R() - .5, R() - .5).multiplyScalar(L * .13 * kink))); fine.push(B); } return fine;
}
const cutAt = (p, k) => { if (k >= 1) return p; let L = 0; const D = [0]; for (let i = 1; i < p.length; i++) { L += p[i].distanceTo(p[i - 1]); D.push(L); } const q = L * k, o = [p[0]]; for (let i = 1; i < p.length; i++) { if (D[i] < q) o.push(p[i]); else { o.push(p[i - 1].clone().lerp(p[i], (q - D[i - 1]) / (D[i] - D[i - 1] || 1))); break; } } return o; };
function bolt(G, o = {}) {
  const T = new Tubes(G, 14000, o); return { group: T.group,
    pose(st, S) {
      const e0 = (st.r ?? .05) * (1 - (st.fade || 0)); T.begin(e0 * (st.e1 ?? .5), e0 * (st.e2 ?? 1.05)); const a = V(...(st.a || [0, 8, 0])), b = V(...(st.b || [0, 0, 0])), k = st.k ?? 1, R = rnd(st.seed || 1); if (k <= 0) { T.end(); return; } const eye = S && S.c3 ? S.c3.position : V(0, 1, 6), f = S ? S.f : 1600, thin = p => (st.px ?? 5) * Math.max(.05, p.distanceTo(eye)) / f / 2, P = way(a, b, R, st), Q = cutAt(P, k), r0 = (st.r ?? .05) * (1 - (st.fade || 0));
      const rad = pts => s => { const i = Math.min(pts.length - 1, Math.round(s * (pts.length - 1))); return Math.max(r0 * (1.05 - .3 * s), thin(pts[i]) * (1 - (st.fade || 0))); }; T.tube(Q, rad(Q));
      const L = a.distanceTo(b), nb = st.branch ?? 6; for (let i = 0; i < nb; i++) { const s = .12 + (i + R() * .8) / nb * .78, j = Math.min(P.length - 2, Math.floor(s * P.length)), p = P[j], d = V(0, 0, 0).subVectors(P[j + 1], p).normalize().multiplyScalar(.85).add(V((R() < .5 ? -1 : 1) * (.45 + R() * .5), (R() - .5) * .7, (R() - .5) * .5)).normalize(), l = L * (.10 + R() * .17) * (st.branchLen || 1), born = clamp((k - s) / .14); if (born <= 0) { R(); continue; } const e = p.clone().addScaledVector(d, l), W = cutAt(way(p, e, R, { n: 4, kink: 1.1 }), born), q0 = .36 + R() * .2; T.tube(W, x => Math.max(r0 * q0 * (1 - .8 * x), thin(p) * (.62 - .3 * x)) * (1 - (st.fade || 0)));
        if (R() < .6 && W.length > 3) { const m = W[Math.floor(W.length / 2)], e2 = m.clone().addScaledVector(d, l * .5).add(V(R() - .5, R() - .5, R() - .5).multiplyScalar(l * .5)); T.tube(way(m, e2, R, { n: 3 }), x => Math.max(r0 * .22 * (1 - .8 * x), thin(p) * .3)); } }
      T.end(Math.max(.02, r0 * 4 + thin(b) * 6));
    }, points: () => ({}) };
}
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
// fingers of the hand of light: base in the palm, direction, length (m at scale 1)
const FING = [[[.034, -.030], [.93, .52], .068], [[.034, .036], [.27, 1], .082], [[.011, .044], [.05, 1], .093], [[-.013, .040], [-.13, 1], .086], [[-.035, .028], [-.36, 1], .068]];
function lighthand(G, o = {}) {
  const T = new Tubes(G, 9000, o); return { group: T.group,
    pose(st) {
      T.begin(.0042 * (st.r ?? 1), .0090 * (st.r ?? 1)); const R = rnd(st.seed || 1), op = st.open ?? 1, q = st.r ?? 1, jag = (st.jag ?? 1), k = st.k ?? 1, r = .0072 * q, c = V(0, 0, 0), wob = a => V((R() - .5) * a, (R() - .5) * a, (R() - .5) * a * .5), wr = st.wrist ? V(...st.wrist) : V(0, -.16, -.01);
      const heel = V(0, -.055, 0), arm = way(wr, heel, R, { n: 5, kink: .5 * jag }); T.tube(arm, s => r * (1.7 + .3 * s));
      for (let i = 0; i < 5; i++) { const [[x, y], [dx, dy], l] = FING[i], root = V(x, y, 0).add(wob(.004 * jag)), d = V(dx * (i ? op : 1) + (i ? 0 : (1 - op) * -.4), dy, st.reach ? .1 * st.reach : 0).normalize(), pts = [heel.clone().add(V(x * .45, 0, 0)), V(x * .9, y * .3 - .012, .003).add(wob(.010 * jag)), root]; const sd = R() < .5 ? 1 : -1; for (let j = 1; j <= 5; j++) { const s = j / 5, side = V(-d.y, d.x, 0).multiplyScalar((j % 2 ? 1 : -1) * sd * .0052 * jag * (1 - s * .6)); pts.push(root.clone().addScaledVector(d, l * s).add(side).add(V(0, 0, -.016 * s * s * (st.curl || 0)))); } const P2 = cutAt(pts, k); T.tube(P2, s => r * (1.55 - 1.0 * s)); }
      for (let i = 0; i < 4; i++) { const a = V(...[...FING[i][0], 0]), b = V(...[...FING[i + 1][0], 0]); T.tube([a, a.clone().lerp(b, .5).add(wob(.006)).add(V(0, -.008, 0)), b], () => r * 1.6); } T.tube([V(-.02, -.02, 0), V(.004, .006, .002).add(wob(.01)), V(.024, -.012, 0)], () => r * 2.2); T.tube([V(-.026, .012, 0), V(.02, .018, 0)], () => r * 2.0); T.tube([V(-.012, -.05, 0), V(-.004, .02, 0)], () => r * 2.6); T.tube([V(.014, -.05, 0), V(.016, .02, 0)], () => r * 2.4);
      T.end(.05);
    }, points: () => ({ palm: [0, 0, .01], wrist: [0, -.16, 0] }) };
}
function sparks(G, o = {}) {
  const T = new Tubes(G, 4000, o); return { group: T.group, pose(st, S) { T.begin((st.th ?? .006) * .6, (st.th ?? .006) * 1.3); const R = rnd(st.seed || 1), n = st.n ?? 8, q = st.r ?? .4, k = st.k ?? 1, l = st.len ?? .16; for (let i = 0; i < n * k; i++) { const a = R() * 6.283, h = (R() * 2 - 1), rr = Math.sqrt(1 - h * h), p = V(Math.cos(a) * rr * q, h * q * (st.tall || 1), Math.sin(a) * rr * q), d = V(R() - .5, R() - .5, R() - .5).normalize(), e = p.clone().addScaledVector(d, l * (.6 + R())); T.tube(way(p, e, R, { n: 3, kink: 1.3 }), s => (st.th ?? .006) * (1 - .7 * s)); } T.end(.03); }, points: () => ({}) };
}
export const things = { bolt, lighthand, sparks };
