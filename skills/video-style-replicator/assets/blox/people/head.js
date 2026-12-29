/* head.js - makeHead(G, { skin, face, skull, hair, cap, glasses, seed, low }) -> { group, set(face), top, high, skin, points }. The bottom of the head is at 0,0,0, it looks to +z, .30 wide, .295 high.
   face: numbers over FACE (below). skull: { R radius .15, h height .295, rt rb = round edges top, bottom, n: 2 = round .. 2.3 .. 6 = nearly a cube, w d = wider, deeper, jaw: -.05 .. .08 }
   hair: { style, color | tones, seed, .. } or a list (hair + beard); styles: hair.js. cap: { kind: 'peaked' | 'knitted', .. } and glasses: { color, r }: caps.js. ear: { k size, a, lean } or 0
   face also: freckles, wrinkles, bags, stubble, scar, blush, lips 0..1, lipC, cheek jowl chin ridge (relief in m), brow, browC, paint(ctx, relief, tools) = your own drawing on the skin
   set({ mood:'calm|bored|smug|shock|angry|happy|sad|scared|focus', to:'shock', k:.4, look:[x,y] (-1..1, + = its left, up), lid:0..1, blink:0..1|false, brow:[inner,outer] (-1..1), browL, browR, mouth:'neutral|smile|grin|flat|o|open|talk|gulp|teeth|sad|smirk|whistle', mouthTo, talk:0..1, say:'A E I O U M F L S', sway:[x,y,z], wind:0..1, t }) everything may be missing */
import * as THREE from 'three';
import { faceMat, makeBrows, solve, applyFace } from './face.js';
import { makeHair } from './hair.js';
import { peaked, knitted, glasses } from './caps.js';
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k, sm = (a, b, x) => { x = cl((x - a) / (b - a)); return x * x * (3 - 2 * x); }, gs = (x, w) => Math.exp(-x * x / (w * w));

// ---------- the skull: a can with soft edges and a soft face. at(a, s, off), nor(a, s), face(u, y, off): u = way round in metres (0 = middle, + = its left), y = height
const SKULLS = new Map();
export class Skull {
  constructor(P) {
    const S = { R: .15, h: .295, rt: .072, rb: .056, n: 2.3, w: 1, d: 1, jaw: 0, ...(P.skull || {}) }; this.S = S; this.P = P; const p = this.prof = [], add = (r, y) => { const q = p[p.length - 1], l = q ? q.l + Math.hypot(r - q.r, y - q.y) : 0; p.push({ r, y, l }); };
    add(0, 0); add(S.R - S.rb, 0); for (let i = 1; i <= 12; i++) { const a = i / 12 * Math.PI / 2; add(S.R - S.rb + Math.sin(a) * S.rb, S.rb - Math.cos(a) * S.rb); } add(S.R, S.h - S.rt); for (let i = 1; i <= 14; i++) { const a = i / 14 * Math.PI / 2; add(S.R - S.rt + Math.cos(a) * S.rt, S.h - S.rt + Math.sin(a) * S.rt + .004 * Math.sin(a)); } add(0, S.h + .010); this.L = p[p.length - 1].l;
  }
  ry(s) { const l = cl(s) * this.L, p = this.prof; let i = 1; while (i < p.length - 1 && p[i].l < l) i++; const a = p[i - 1], b = p[i], k = (l - a.l) / (b.l - a.l || 1); return [mix(a.r, b.r, k), mix(a.y, b.y, k)]; }
  sOf(y) { const p = this.prof; let i = 2; while (i < p.length - 1 && p[i].y < y) i++; const a = p[i - 1], b = p[i]; return mix(a.l, b.l, cl((y - a.y) / (b.y - a.y || 1))) / this.L; }
  relief(u, y) {                                              // the soft forms of the face, in metres
    const P = this.P, N = P.nose || {}, ny = N.y ?? .108, nw = N.w ?? .011, k = N.k ?? .007, x = Math.abs(u); if (x > .17) return 0; const E = P.eye || {}, ex = E.x ?? .052, ey = E.y ?? .148;
    let d = k * Math.exp(-Math.pow(x / (nw * 1.05), 2.4) - Math.pow(Math.abs(y - ny) / (nw * (y > ny ? 1.25 : .85)), 2.4)) + k * .5 * (N.bridge ?? .5) * gs(x, nw * .75) * sm(ny - .002, ny + .012, y) * (1 - sm(ey - .004, ey + .030, y)); if (N.hump) d += N.hump * gs(x, nw * .8) * gs(y - (ny + .022), .012);
    d += (P.cheek ?? .0035) * gs(x - .078, .030) * gs(y - .092, .026) + (P.chin ?? .0035) * gs(x, .032) * gs(y - .030, .018) - .0022 * gs(x - ex, .030) * gs(y - ey, .026) + (P.ridge ?? .001) * gs(x - .045, .045) * gs(y - .188, .012); if (P.jowl) d += P.jowl * gs(x - .085, .036) * gs(y - .055, .026); return d;
  }
  at(a, s, off = 0) { const S = this.S, [r0, y] = this.ry(s), sq = Math.pow(Math.pow(Math.abs(Math.sin(a)), S.n) + Math.pow(Math.abs(Math.cos(a)), S.n), -1 / S.n), t = 1 + S.jaw * (1 - y / S.h), r = r0 * sq * t; const p = new THREE.Vector3(Math.sin(a) * r * S.w, y, Math.cos(a) * r * S.d); if (off) p.addScaledVector(this.nor(a, s), off); return p; }
  nor(a, s) { const e = .004, d = .01, s0 = cl(s, .001, .999), A = this.at(a + d, s0).sub(this.at(a - d, s0)), B = this.at(a, Math.min(1, s0 + e)).sub(this.at(a, Math.max(0, s0 - e))), n = A.cross(B); return n.lengthSq() > 1e-16 ? n.normalize() : new THREE.Vector3(0, s > .5 ? 1 : -1, 0); }
  // the nearest place of the skull's skin, `off` above it
  snap(p, off = 0) { const a = Math.atan2(p.x / this.S.w, p.z / this.S.d), c = this.at(a, .5), k = Math.hypot(c.x, c.z) / this.S.R, r = Math.hypot(p.x, p.z) / k; let b = 1e9, s = 0; for (const q of this.prof) { const d = (q.r - r) ** 2 + (q.y - p.y) ** 2; if (d < b) { b = d; s = q.l / this.L; } } return this.at(a, s, off); }
  face(u, y, off = 0) { const a = u / .15, s = this.sOf(y), p = this.at(a, s), n = this.nor(a, s); return p.addScaledVector(n, off + this.relief(u, y)); }
  mesh(m, low, G, key) {
    const id = key + !!low, had = SKULLS.get(id); if (had) { const q = new THREE.Mesh(had, m); q.userData.move = true; return q; }
    const A = low ? 64 : 176, B = low ? 40 : 104, P = [], U = [], I = [], an = i => { const x = i / A * 2 - 1; return Math.PI * (x * .52 + .48 * x * Math.abs(x) * Math.abs(x)); };          // finer in front
    for (let i = 0; i <= A; i++) { const a = an(i); for (let j = 0; j <= B; j++) { const s = j / B, p = this.at(a, s), y = p.y, u = a * .15, rl = this.relief(u, y) * sm(.27, .34, s) * (1 - sm(.66, .74, s)); const lm = this.P.lumps ? this.P.lumps * (G.noise(p.x * 24, p.y * 24, p.z * 24) + .45 * G.noise(p.x * 61 + 9, p.y * 61, p.z * 61)) : 0; if (rl || lm) p.addScaledVector(this.nor(a, s), rl + lm); P.push(p.x, p.y, p.z); U.push(u, y); } }
    for (let i = 0; i < A; i++) for (let j = 0; j < B; j++) { const a = i * (B + 1) + j, b = a + B + 1; I.push(a, b, a + 1, b, b + 1, a + 1); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(I); g.computeVertexNormals(); const n = g.attributes.normal; for (let j = 0; j <= B; j++) { const a = j, b = A * (B + 1) + j, x = n.getX(a) + n.getX(b), y = n.getY(a) + n.getY(b), z = n.getZ(a) + n.getZ(b), l = Math.hypot(x, y, z) || 1; n.setXYZ(a, x / l, y / l, z / l); n.setXYZ(b, x / l, y / l, z / l); } for (let i = 0; i <= A; i++) { n.setXYZ(i * (B + 1), 0, -1, 0); n.setXYZ(i * (B + 1) + B, 0, 1, 0); } SKULLS.set(id, g); const q = new THREE.Mesh(g, m); q.userData.move = true; return q;
  }
}

const COPPER = [['#6e1f08', '#d4501a', '#ff9a3a'], ['#5e1a08', '#b83c12', '#f07c26'], ['#7a2a0a', '#e4661f', '#ffb552']];
const GREY = [['#5d6066', '#9a9ea6', '#c9ccd2'], ['#4e5157', '#83878f', '#b4b8bf'], ['#6a6d73', '#aab0b8', '#dadde2']], SILVER = [['#8d9098', '#ccd0d8', '#f4f5f8'], ['#7f828b', '#b9bec8', '#e6e9ef'], ['#989ba3', '#d9dce3', '#ffffff']], DARK = [['#0f0b0a', '#2a1e19', '#4a372d'], ['#0c0908', '#211713', '#3c2c24'], ['#140e0c', '#33251e', '#584236']], BLACK = [['#070709', '#15151b', '#2c2d38'], ['#060608', '#101016', '#23242e'], ['#09090c', '#1b1b23', '#373946']], BROWN = [['#2a160b', '#5f3820', '#93613a'], ['#23120a', '#4e2c18', '#7d4f2e'], ['#311a0d', '#6e4326', '#a87446']], SAND = [['#6b4a22', '#bb8d4c', '#ecc985'], ['#5d3f1c', '#a3773c', '#d9b06a'], ['#76532a', '#cfa05c', '#f7dc9e']], RUST = [['#451a0c', '#8a3d1e', '#bd6a3a'], ['#3b150a', '#743018', '#a4552c'], ['#4e2010', '#9c4a26', '#cf7e4a']];
const H = { sss: .12, sssColor: '#c98a5a' };
// colours of hair by name; `tones` may also be one colour ('#6b4630': three shades are made from it) or a list of [root, middle, tip]
export const TONES = { copper: COPPER, grey: GREY, silver: SILVER, dark: DARK, black: BLACK, brown: BROWN, sand: SAND, rust: RUST };
const shade = (c, k, w = 0) => '#' + new THREE.Color(c).multiplyScalar(k).lerp(new THREE.Color('#ffffff'), w).getHexString();
const tonesOf = c => Array.isArray(c) ? c : TONES[c] || [[.30, .92, 1.5], [.24, .78, 1.3], [.36, 1.05, 1.7]].map(q => q.map((k, i) => shade(c || '#5a4a3e', k, i === 2 ? .06 : 0)));
// the face nobody has: measure yours and change these numbers (metres on a head .30 wide; opts.size.head scales the whole head)
export const FACE = { seed: 1, skin: '#c9a48c', mood: 'calm', lid: .30, iris: '#5c6660', line: '#2a1b15', blush: .3, blushC: '#c8685a', bags: .2, skull: {}, eye: { x: .052, y: .148, w: .0325, h: .030, iris: .0178, pupil: .46, lash: 3, low: .9 }, nose: { w: .0135, y: .109, k: .0125, bridge: .6, line: .9, holes: .35 }, mouth: { y: .066, line: 1.5 }, brow: { u0: .017, u1: .083, y: .1945, arch: .007, h: .0074 }, browC: '#3b2c24' };
const over = (a, b) => { const r = { ...a }; for (const k in b || {}) r[k] = b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) && r[k] && typeof r[k] === 'object' && !Array.isArray(r[k]) ? over(r[k], b[k]) : b[k]; return r; };
const hairOf = l => (l ? [].concat(l) : []).map(h => { const tones = tonesOf(h.tones || h.color); return { mat: H, seed: 7, ...h, tones, root: h.root || shade(tones[0][1], .55) }; });

/* simple ears: a rounded shell with a rim and a hollow, open to the front, that leans back. One geometry for each person and side */
const EARS = new Map(), EAR = [[0, .0062], [.26, .0060], [.46, .0072], [.62, .0128], [.78, .0162], [.92, .0142], [1, .0085], [.98, .0015], [.88, -.0050], [.80, -.0150]];
function ears(G, K, P, low, key) {
  const E = { y: .118, a: 95, k: 1, lean: .16, ...P.ear }, g = new THREE.Group(), M = low ? 18 : 40, N = low ? 12 : 30, m = G.skin(P.skin, { rough: P.rough ?? .5, sss: P.sss ?? .5, sssColor: P.sssColor ?? '#ff7a4c', thin: .25, vertexColors: true, name: 'ear' });
  const cv = new THREE.CatmullRomCurve3(EAR.map(([r, o]) => new THREE.Vector3(r, o, 0)), false, 'centripetal'), rows = Array.from({ length: N + 1 }, (_, i) => cv.getPoint(i / N));
  for (const q of [1, -1]) { const id = key + q + !!low; let geo = EARS.get(id); if (!geo) { const k = E.k, a0 = q * E.a * Math.PI / 180, s0 = K.sOf(E.y), c = K.at(a0, s0), n = K.nor(a0, s0), up = new THREE.Vector3(0, 1, 0), bk = K.at(a0 + q * .05, s0).sub(K.at(a0 - q * .05, s0)).normalize(), ca = Math.cos(E.lean), sa = Math.sin(E.lean), pos = [], col = [], I = [];
      for (const [i, r] of rows.entries()) for (let j = 0; j < M; j++) { const t = j / M * Math.PI * 2, cx = Math.cos(t), sy = Math.sin(t), fr = Math.max(0, -cx), rho = r.x, wd = .0205 * (sy < 0 ? 1 - .24 * sy * sy : 1 + .04 * sy), x0 = Math.sign(cx) * Math.pow(Math.abs(cx), .92) * wd * rho * k, y0 = sy * .0305 * rho * k, x = x0 * ca + y0 * sa, y = y0 * ca - x0 * sa, rim = i > N * .3 && i < N * .72 ? 1 - .55 * fr * fr : 1; let o = r.y * k; if (o > 0) o = o * rim + Math.max(0, x0) * .42 + (.0024 * Math.exp(-((rho - .36) ** 2) / .012) * Math.max(0, cx)); if (P.lumps) o += P.lumps * .5 * G.noise(x * 60 + q * 5, y * 60, 3); const p = c.clone().addScaledVector(bk, x + .004).addScaledVector(up, y).addScaledVector(n, o); pos.push(p.x, p.y, p.z); const h = i < N * .5 ? 1 - Math.min(1, Math.max(0, (rho - .30) / .34)) : 0, w = 1; col.push(1 - .20 * h * w, 1 - .40 * h * w - .06 * w, 1 - .46 * h * w - .08 * w); }
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) { const a = i * M + j, b = i * M + (j + 1) % M, d = a + M, e = b + M; q > 0 ? I.push(a, d, b, b, d, e) : I.push(a, b, d, b, e, d); }
      geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); geo.setIndex(I); geo.computeVertexNormals(); const nn = geo.attributes.normal; for (let j = 0; j < M; j++) nn.setXYZ(j, n.x, n.y, n.z); geo.userData.lobe = c.clone().addScaledVector(up, -.0285 * k).addScaledVector(n, .0125 * k).addScaledVector(bk, -.004); EARS.set(id, geo); }
    const e = new THREE.Mesh(geo, m); e.userData.move = true; g.add(e); if (E.pearl) { const b = G.mesh(new THREE.SphereGeometry(.0062, 20, 14), G.fig('#efe9dd', { rough: .16, clear: .8, sss: .3, sssColor: '#ffe2c8' }), geo.userData.lobe.toArray()); b.userData.move = true; b.position.y -= .003; g.add(b); } }
  return g;
}

export function makeHead(G, { skin, face, skull: sk, hair: hr, cap, glasses: gl, seed, low = false } = {}) {
  const P = over(over(FACE, face), { ...(skin ? { skin } : {}), ...(sk ? { skull: sk } : {}), ...(seed ? { seed } : {}), ...(low ? { fine: false } : {}) }); P.hair = hairOf(hr ?? P.hair); P.cap = cap ?? P.cap; P.glasses = gl ?? P.glasses; const who = JSON.stringify(P); const K = new Skull(P), group = new THREE.Group(), { m, Q } = faceMat(G, P), skull = K.mesh(m, low, G, who), brows = makeBrows(G, K, P), hair = makeHair(G, K, P.hair, low, who), sway = hair.sway; group.add(skull, brows.group, hair.group); if (P.ear !== 0) group.add(ears(G, K, P, low, who));
  if (P.cap) group.add(P.cap.kind === 'knitted' ? knitted(G, K, { ...P.cap, low }) : peaked(G, K, { ...P.cap, low })); if (P.glasses) group.add(glasses(G, K, P.glasses));
  const at = v => v.toArray(), ey = P.eye?.y ?? .148, ex = P.eye?.x ?? .052, points = { eyes: at(K.face(0, ey, .01)), eyeL: at(K.face(ex, ey, .004)), eyeR: at(K.face(-ex, ey, .004)), mouth: at(K.face(0, P.mouth?.y ?? .07, .004)), nose: at(K.face(0, P.nose?.y ?? .108, .002)), top: [0, K.S.h, 0], back: at(K.at(Math.PI, .5)), chin: at(K.face(0, .02)) };
  const set = (st = {}) => { const s = solve(P, st, P.seed || 0); applyFace(P, Q, s, st); brows.set(s.bL, s.bR); const w = Array.isArray(st.sway) ? st.sway : [st.sway || 0, 0, 0]; for (const u of sway) u.set(w[0], w[1] || 0, w[2] || 0, .018 + .16 * (st.wind || 0)); if (hair.jaw) hair.jaw.set(0, -(s.m.dn || 0) * .012, 0, .01); return s; };
  if (P.crook) { const c = new THREE.Group(); c.rotation.set(...P.crook); while (group.children.length) c.add(group.children[0]); group.add(c); }
  set({}); return { group, set, top: K.S.h, high: P.cap ? K.S.h + .09 : Math.max(K.S.h, hair.top || 0), skin: P.skin, points, P, K, tris: (hair.tris || 0) + skull.geometry.index.count / 3 };
}
