// Low-poly faceted modelling kit (a JS port of the dirA-blender mesh builder + prop library, same shapes and numbers).
// Geometry is authored in Blender coordinates (Z up, Y away from camera) so the prop code reads 1:1 with the Python;
// World converts to three.js (Y up) when it bakes. Every face gets one flat tone: the material colour shifted by a
// per-face "var" value (value +-, tiny hue shift), which is what gives the clean faceted, hand-painted look.
import { THREE, rng, GLOWPASS, OBB, registerProp, cylinderIntrusion } from './core.js';

export const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
export const RAD = (d) => (d * Math.PI) / 180;
const m3 = (a, b, c, d, e, f, g, h, i) => new THREE.Matrix3().set(a, b, c, d, e, f, g, h, i);
export const rz = (a) => m3(Math.cos(a), -Math.sin(a), 0, Math.sin(a), Math.cos(a), 0, 0, 0, 1);
export const rx = (a) => m3(1, 0, 0, 0, Math.cos(a), -Math.sin(a), 0, Math.sin(a), Math.cos(a));
export const ry = (a) => m3(Math.cos(a), 0, Math.sin(a), 0, 1, 0, -Math.sin(a), 0, Math.cos(a));
export const diag = (x, y, z) => m3(x, 0, 0, 0, y, 0, 0, 0, z);
export const mul = (A, B) => A.clone().multiply(B);
export const ap = (M, v) => v.clone().applyMatrix3(M);
const cols = (u, n, w) => m3(u.x, n.x, w.x, u.y, n.y, w.y, u.z, n.z, w.z);
const lerp = (a, b, t) => a.clone().lerp(b, t);

function frame(axis) {
  axis = axis.clone().normalize(); const t = Math.abs(axis.z) < 0.9 ? V(0, 0, 1) : V(1, 0, 0);
  const u = axis.clone().cross(t).normalize(), w = axis.clone().cross(u).normalize(); return [u, w, axis];
}
// icosahedron (Blender ico subdivisions=1): 12 verts, 20 faces
const T_ = (1 + Math.sqrt(5)) / 2;
const ICO_V = [[-1, T_, 0], [1, T_, 0], [-1, -T_, 0], [1, -T_, 0], [0, -1, T_], [0, 1, T_], [0, -1, -T_], [0, 1, -T_], [T_, 0, -1], [T_, 0, 1], [-T_, 0, -1], [-T_, 0, 1]].map((p) => V(...p).normalize());
const ICO_F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];

function ortho(M) {   // orthonormal frame from a (possibly scaled) 3x3 matrix's columns
  if (!M) return [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)];
  const e = M.elements, a = V(e[0], e[1], e[2]).normalize(), b = V(e[3], e[4], e[5]); b.addScaledVector(a, -b.dot(a)).normalize(); return [a, b, a.clone().cross(b)];
}
function polyFrame(pts) {
  const n = V(); for (let i = 0; i < pts.length; i++) { const a = pts[i], b = pts[(i + 1) % pts.length]; n.x += (a.y - b.y) * (a.z + b.z); n.y += (a.z - b.z) * (a.x + b.x); n.z += (a.x - b.x) * (a.y + b.y); }
  if (n.lengthSq() < 1e-16) return null; n.normalize();
  let e = null; for (let i = 1; i < pts.length && !e; i++) { const d = pts[i].clone().sub(pts[0]); d.addScaledVector(n, -d.dot(n)); if (d.lengthSq() > 1e-12) e = d.normalize(); }
  return e ? [e, n.clone().cross(e), n] : null;
}

// ------------------------------------------------------------------ mesh builder
export class MB {
  constructor(seed = 0) { this.v = []; this.f = []; this.mi = []; this.sm = []; this.va = []; this.prims = []; this.R = rng(seed * 7919 + 17); }
  u(a, b) { return a + (b - a) * this.R(); }
  // collision proxy: an oriented box fitted to a primitive's vertices in a given orthonormal frame (blender coords)
  _prim(verts, axes, round = false) {
    if (!axes) axes = [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)];
    const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (const p of verts) for (let k = 0; k < 3; k++) { const d = p.dot(axes[k]); lo[k] = Math.min(lo[k], d); hi[k] = Math.max(hi[k], d); }
    const c = V(); for (let k = 0; k < 3; k++) c.addScaledVector(axes[k], (lo[k] + hi[k]) / 2);
    this.prims.push({ c, axes, round, half: V((hi[0] - lo[0]) / 2, (hi[1] - lo[1]) / 2, (hi[2] - lo[2]) / 2) });
  }
  _add(verts, faces, mi, smooth, va) {
    const o = this.v.length; for (const p of verts) this.v.push(p.clone());
    if (va == null) va = this.u(-1, 1);
    for (const fc of faces) { this.f.push(fc.map((i) => o + i)); this.mi.push(mi); this.sm.push(!!smooth); this.va.push(va); }
  }
  poly(pts, mi = 0, va = null, smooth = false) { this._add(pts, [pts.map((_, i) => i)], mi, smooth, va); this._prim(pts, polyFrame(pts)); }
  box(c, size, o = {}) {
    const M = o.M || null, mi = o.mi ?? 0, va = o.va ?? null, hx = size[0] / 2, hy = size[1] / 2, hz = size[2] / 2;
    const b = Math.min(o.bevel || 0, hx * 0.45, hy * 0.45, hz * 0.45);
    const P = (x, y, z) => { const v = V(x, y, z); if (M) v.applyMatrix3(M); return v.add(c); };
    const S = [-1, 1];
    if (b <= 1e-6) {
      const vs = []; for (const sx of S) for (const sy of S) for (const sz of S) vs.push(P(sx * hx, sy * hy, sz * hz));
      const idx = (sx, sy, sz) => (sx > 0) * 4 + (sy > 0) * 2 + (sz > 0); const F = [];
      for (let ax = 0; ax < 3; ax++) for (const sg of S) { const q = []; for (const [a, bb] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const k = [0, 0, 0]; k[ax] = sg; const oo = [0, 1, 2].filter((i) => i !== ax); k[oo[0]] = a; k[oo[1]] = bb; q.push(idx(...k)); } F.push(q); }
      this._add(vs, F, mi, false, va); this._prim(vs, ortho(M)); return;
    }
    const vs = [], key = new Map(), K = (a, b2, c2, d) => `${a},${b2},${c2},${d}`;
    for (const sx of S) for (const sy of S) for (const sz of S) {
      key.set(K(sx, sy, sz, 0), vs.length); vs.push(P(sx * hx, sy * (hy - b), sz * (hz - b)));
      key.set(K(sx, sy, sz, 1), vs.length); vs.push(P(sx * (hx - b), sy * hy, sz * (hz - b)));
      key.set(K(sx, sy, sz, 2), vs.length); vs.push(P(sx * (hx - b), sy * (hy - b), sz * hz));
    }
    const F = [];
    for (let ax = 0; ax < 3; ax++) { const oo = [0, 1, 2].filter((i) => i !== ax); for (const sg of S) { const q = []; for (const [a, bb] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const k = [0, 0, 0]; k[ax] = sg; k[oo[0]] = a; k[oo[1]] = bb; q.push(key.get(K(k[0], k[1], k[2], ax))); } F.push(q); } }
    for (let a = 0; a < 3; a++) for (let bb = a + 1; bb < 3; bb++) { const c3 = 3 - a - bb; for (const sa of S) for (const sb of S) {
      const kk = (sc, axis) => { const k = [0, 0, 0]; k[a] = sa; k[bb] = sb; k[c3] = sc; return key.get(K(k[0], k[1], k[2], axis)); };
      F.push([kk(-1, a), kk(-1, bb), kk(1, bb), kk(1, a)]); } }
    for (const sx of S) for (const sy of S) for (const sz of S) F.push([key.get(K(sx, sy, sz, 0)), key.get(K(sx, sy, sz, 1)), key.get(K(sx, sy, sz, 2))]);
    this._add(vs, F, mi, false, va); this._prim(vs, ortho(M));
  }
  cyl(p0, p1, r0, r1 = null, o = {}) {
    r1 = r1 ?? r0; const seg = o.seg ?? 8, mi = o.mi ?? 0, rot = o.rot ?? 0; let va = o.va ?? null;
    const [u, w, ax] = frame(p1.clone().sub(p0));
    const ring = (p, r) => Array.from({ length: seg }, (_, i) => { const a = rot + (2 * Math.PI * i) / seg; return p.clone().addScaledVector(u, Math.cos(a) * r).addScaledVector(w, Math.sin(a) * r); });
    const a = ring(p0, r0), b = ring(p1, r1);
    if (va == null) va = this.u(-1, 1);
    this._add([...a, ...b], Array.from({ length: seg }, (_, i) => [i, (i + 1) % seg, seg + ((i + 1) % seg), seg + i]), mi, o.smooth ?? true, va); this._prim([...a, ...b], [u, w, ax], seg >= 6);
    if (o.cap ?? true) { const cm = o.cap_mi ?? mi; const idx = Array.from({ length: seg }, (_, i) => i);
      if (r0 > 0) this._add(a, [idx.slice().reverse()], cm, false, va); if (r1 > 0) this._add(b, [idx], cm, false, va); }
  }
  lathe(prof, o = {}) {
    const seg = o.seg ?? 12, loc = o.loc || V(), M = o.M || null, mi = o.mi ?? 0; let va = o.va ?? null;
    const T = (v) => (M ? v.applyMatrix3(M) : v).add(loc);
    const rings = prof.map(([r, z]) => Array.from({ length: seg }, (_, i) => T(V(r * Math.cos((2 * Math.PI * i) / seg), r * Math.sin((2 * Math.PI * i) / seg), z))));
    if (va == null) va = this.u(-1, 1);
    for (let k = 0; k < prof.length - 1; k++) this._add([...rings[k], ...rings[k + 1]], Array.from({ length: seg }, (_, i) => [i, (i + 1) % seg, seg + ((i + 1) % seg), seg + i]), o.mis ? o.mis[k] : mi, o.smooth ?? true, va);
    const cm = o.cap_mi ?? mi, idx = Array.from({ length: seg }, (_, i) => i);
    if ((o.cap_bot ?? true) && prof[0][0] > 0) this._add(rings[0], [idx.slice().reverse()], cm, false, va);
    if ((o.cap_top ?? true) && prof[prof.length - 1][0] > 0) this._add(rings[rings.length - 1], [idx], cm, false, va);
    this._prim(rings.flat(), ortho(M), seg >= 6);
  }
  ico(c, r, o = {}) {
    const sc = o.scale || [1, 1, 1], jit = o.jit ?? 0;
    const vs = ICO_V.map((v0) => { const p = v0.clone().multiplyScalar(1 + this.u(-jit, jit)); p.set(p.x * sc[0] * r, p.y * sc[1] * r, p.z * sc[2] * r);
      if (o.flat_bottom != null && p.z < o.flat_bottom * r * sc[2]) p.z = o.flat_bottom * r * sc[2]; if (o.M) p.applyMatrix3(o.M); return p.add(c); });
    this._add(vs, ICO_F, o.mi ?? 0, o.smooth ?? false, o.va ?? null); this._prim(vs, ortho(o.M));
  }
  tube(pts, r, o = {}) { for (let i = 0; i < pts.length - 1; i++) this.cyl(pts[i], pts[i + 1], r, r, { seg: o.seg ?? 5, mi: o.mi ?? 0, cap: false, va: o.va }); }
}

// ------------------------------------------------------------------ materials (specs) and the baker
// kind: 'lit' (Lambert, flat per-face tone), 'glow' (unlit emissive, k pushes into HDR for bloom), 'flat' (unlit 2D backdrop)
// gk = bloom gain (Blender's glow_k): how strongly an emissive part feeds the bloom, independent of how it displays
export const M = (color, o = {}) => ({ color: new THREE.Color(color), var: o.var ?? 0.05, kind: o.kind || 'lit', emit: o.emit || null, ek: o.ek ?? 0, k: o.k ?? 1, gk: o.gk ?? 1, alpha: o.alpha ?? null });
export const EM = (color, k = 1, o = {}) => M(color, Object.assign({ kind: 'glow', k, var: 0 }, o));
export const FLAT = (color) => M(color, { kind: 'flat', var: 0 });

const toThree = (v) => [v.x, v.z, -v.y];
function polyNormal(pts) { const n = V(); for (let i = 0; i < pts.length; i++) { const a = pts[i], b = pts[(i + 1) % pts.length]; n.x += (a.y - b.y) * (a.z + b.z); n.y += (a.z - b.z) * (a.x + b.x); n.z += (a.x - b.x) * (a.y + b.y); } return n.lengthSq() > 1e-20 ? n.normalize() : V(0, 0, 1); }
function triangulate(pts, n) {
  if (pts.length === 3) return [[0, 1, 2]]; if (pts.length === 4) return [[0, 1, 2], [0, 2, 3]];
  const ax = Math.abs(n.x), ay = Math.abs(n.y), az = Math.abs(n.z);
  const p2 = pts.map((p) => (az >= ax && az >= ay ? new THREE.Vector2(p.x, p.y) : ax >= ay ? new THREE.Vector2(p.y, p.z) : new THREE.Vector2(p.x, p.z)));
  const tris = THREE.ShapeUtils.triangulateShape(p2, []); return tris.length ? tris : pts.slice(2).map((_, i) => [0, i + 1, i + 2]);
}
function tone(spec, va, objR) {
  const c = spec.color.clone(); if (!spec.var) return c;
  const vamt = (va * 0.5 + objR) * spec.var; const hsl = {}; c.getHSL(hsl); c.setHSL((hsl.h + vamt * 0.12 + 1) % 1, hsl.s, hsl.l); return c.multiplyScalar(1 + vamt);
}

export class World {
  constructor(seed = 1) { this.B = new Map(); this.R = rng(seed); this.items = []; this.n = 0; }
  // add a built MB with its materials; o: {pos:[x,y,z] (blender), rotZ, scale, cast, recv, target:'scene'|'bg'|'fx', objR}
  add(mb, mats, o = {}) {
    const objR = o.objR ?? this.R() * 2 - 1, s = o.scale ?? 1, Mz = rz(o.rotZ || 0), pos = o.pos ? V(...o.pos) : V();
    const X = (v) => ap(Mz, v.clone().multiplyScalar(s)).add(pos);
    const verts = mb.v.map(X);
    // collision proxies (three.js coords): o.clip false skips; o.name / o.kind / o.restsOn / o.group feed checkClipping()
    if ((o.target || 'scene') === 'scene' && o.clip !== false && mb.prims.length) {
      const obbs = mb.prims.map((p) => { const ax = p.axes.map((a) => { const r = ap(Mz, a); return new THREE.Vector3(r.x, r.z, -r.y); }), c = X(p.c);
        const ob = new OBB(new THREE.Vector3(c.x, c.z, -c.y), p.half.clone().multiplyScalar(s), new THREE.Matrix3().set(ax[0].x, ax[1].x, ax[2].x, ax[0].y, ax[1].y, ax[2].y, ax[0].z, ax[1].z, ax[2].z)); ob.round = p.round; return ob; });
      const box = new THREE.Box3(); for (const ob of obbs) for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) box.expandByPoint(new THREE.Vector3(sx * ob.halfSize.x, sy * ob.halfSize.y, sz * ob.halfSize.z).applyMatrix3(ob.rotation).add(ob.center));
      this.items.push({ name: o.name || `prop${++this.n}`, obbs, box, opt: { restsOn: o.restsOn, group: o.group, kind: o.kind } });
    }
    // smooth normals per vertex (only from smooth faces)
    const vn = new Map();
    mb.f.forEach((f, fi) => { if (!mb.sm[fi]) return; const n = polyNormal(f.map((i) => verts[i])); for (const i of f) { if (!vn.has(i)) vn.set(i, V()); vn.get(i).add(n); } });
    mb.f.forEach((f, fi) => {
      const spec = mats[mb.mi[fi]] || mats[0], pts = f.map((i) => verts[i]), n = polyNormal(pts);
      const key = `${o.target || 'scene'}|${spec.kind}|${spec.emit}|${spec.ek}|${spec.gk}|${spec.alpha}|${o.cast ?? true}|${o.recv ?? true}`;
      if (!this.B.has(key)) this.B.set(key, { spec, o, p: [], n: [], c: [] });
      const bk = this.B.get(key), col = spec.kind === 'lit' ? tone(spec, mb.va[fi], objR) : spec.color.clone().multiplyScalar(spec.k);
      for (const [a, b, c] of triangulate(pts, n)) for (const i of [a, b, c]) {
        bk.p.push(...toThree(pts[i])); const nn = mb.sm[fi] && vn.has(f[i]) ? vn.get(f[i]).clone().normalize() : n; bk.n.push(...toThree(nn)); bk.c.push(col.r, col.g, col.b);
      }
    });
    // (round 10) a far layer's ends (mb.backdrop = { name, edges: [{ side, pts: blender [x, y, z] }] }, set by the ring builders) ride
    // along to the baked mesh as userData.backdropEdges, for the BACKDROP EDGE check (lib/edgecheck.js)
    if (mb.backdrop && mb.f.length) { const sp = mats[mb.mi[0]] || mats[0], bk = this.B.get(`${o.target || 'scene'}|${sp.kind}|${sp.emit}|${sp.ek}|${sp.gk}|${sp.alpha}|${o.cast ?? true}|${o.recv ?? true}`);
      if (bk) bk.edges = (bk.edges || []).concat(mb.backdrop.edges.map((e) => ({ side: e.side, name: mb.backdrop.name, pts: e.pts.map((q) => toThree(X(V(...q)))) }))); }
  }
  // is a vertical cylinder (blender x, y; radius r; height h) free of every prop added so far?
  // (foliage is ignored unless withFoliage: grass may grow beside grass)
  free(x, y, r, h = 0.6, { tol = 0.005, withFoliage = false } = {}) {
    const z3 = -y, q = new THREE.Box3(new THREE.Vector3(x - r, 0, z3 - r), new THREE.Vector3(x + r, h, z3 + r));
    for (const it of this.items) { if ((!withFoliage && it.opt.kind === 'foliage') || !it.box.intersectsBox(q)) continue; if (cylinderIntrusion(it.obbs, x, z3, r, 0.02, h) > tol) return false; }
    return true;
  }
  bake(targets) {
    const out = [];
    if (targets.scene) for (const it of this.items) registerProp(targets.scene, it.name, it.obbs, it.opt);
    this.items = [];
    for (const { spec, o, p, n, c, edges } of this.B.values()) {
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(n, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
      let m;
      if (spec.kind === 'lit') m = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, emissive: new THREE.Color(spec.emit || '#000'), emissiveIntensity: spec.ek });
      else { m = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, fog: false, transparent: spec.alpha != null, opacity: spec.alpha ?? 1, depthWrite: spec.alpha == null });
        if (spec.kind === 'glow') { const gk = spec.gk; m.onBeforeCompile = (sh) => { sh.uniforms.uGlowPass = GLOWPASS; sh.uniforms.glowGain = { value: gk };
          sh.fragmentShader = 'uniform float uGlowPass; uniform float glowGain;\n' + sh.fragmentShader.replace('#include <dithering_fragment>', '#include <dithering_fragment>\n  gl_FragColor.rgb *= mix(1.0, glowGain, uGlowPass);'); }; m.customProgramCacheKey = () => 'glowk'; } }
      const me = new THREE.Mesh(g, m); me.castShadow = spec.kind === 'lit' && (o.cast ?? true); me.receiveShadow = spec.kind === 'lit' && (o.recv ?? true);
      if (spec.alpha != null) me.renderOrder = 5;
      if (spec.kind === 'glow') me.layers.enable(2);   // feeds the selective bloom
      targets[o.target || 'scene'].add(me); out.push(me);
      if (edges) Object.assign(me.userData, { backdrop: true, backdropEdges: edges });   // (round 10) BACKDROP EDGE check
    }
    this.B.clear(); return out;
  }
  // a standalone mesh (for animated pieces): baked in its own local space
  mesh(mb, mats, o = {}) { const w = new World(7); w.add(mb, mats, Object.assign({}, o, { target: 'g' })); const g = new THREE.Group(); w.bake({ g }); return g; }
}

// ------------------------------------------------------------------ nature
export function smoothNoiseParams(seed) { const R = rng(seed * 101 + 7); return Array.from({ length: 5 }, (_, k) => { const a = R() * 6.28; return [Math.cos(a), Math.sin(a), (0.6 + R() * 0.8) * Math.pow(1.7, k), R() * 6.28]; }); }
const SNP = new Map();
export function sn(x, y, seed, scale = 1) { if (!SNP.has(seed)) SNP.set(seed, smoothNoiseParams(seed)); let v = 0; SNP.get(seed).forEach(([c, s, f, ph], k) => { v += Math.sin((x * c + y * s) * f * scale + ph) / Math.pow(1.6, k); }); return v / 2.2; }

export function pine(seed, h = 8, r = 2, tiers = 5, needles = '#2f4a46', trunk = '#4a3426') {
  const b = new MB(seed), U = (a, c) => b.u(a, c), k = h / 8;
  b.cyl(V(0, 0, -0.2), V(0, 0, h * 0.42), 0.2 * k, 0.12 * k, { seg: 6, mi: 0, smooth: false });
  for (let i = 0; i < tiers; i++) {
    const t = i / Math.max(1, tiers - 1), z0 = h * (0.16 + 0.6 * t) + U(-0.03, 0.03) * h, th = h * (0.34 - 0.13 * t), rr = r * (1 - 0.7 * t) * U(0.92, 1.06);
    const n = i < tiers - 1 ? [9, 10, 11][Math.floor(b.R() * 3)] : 8, a0 = U(0, 6.28), rim = [];
    for (let j = 0; j < n * 2; j++) { const ang = a0 + (Math.PI * j) / n + U(-0.08, 0.08), tip = j % 2 === 0, rad = rr * (tip ? U(0.95, 1.08) : U(0.6, 0.72)), z = z0 - (tip ? 0.1 * th * U(0.6, 1.2) : -0.06 * th); rim.push(V(Math.cos(ang) * rad, Math.sin(ang) * rad, z)); }
    const apex = V(U(-0.04, 0.04) * rr, U(-0.04, 0.04) * rr, z0 + th), under = V(0, 0, z0 + th * 0.22), va = U(-0.6, 0.6);
    for (let j = 0; j < rim.length; j++) { const a = rim[j], c = rim[(j + 1) % rim.length]; b.poly([a, c, apex], 1, va); b.poly([c, a, under], 1, va - 0.5); }
  }
  return [b, [M(trunk, { var: 0.08 }), M(needles, { var: 0.05 })]];
}
export function bush(seed, r = 0.8, n = 6, color = '#3d5a3a', flat = 0.35, spread = 1) {
  const b = new MB(seed);
  for (let i = 0; i < n; i++) { const a = b.u(0, 6.28), d = b.u(0, 0.75) * r * spread, rr = r * b.u(0.45, 0.75) * (1.15 - (d / (r * spread + 1e-6)) * 0.35);
    b.ico(V(Math.cos(a) * d, Math.sin(a) * d * 0.7, rr * 0.55 + b.u(0, 0.25) * r), rr, { scale: [1, 0.9, 0.85], jit: 0.12, mi: 0, va: b.u(-1, 1), flat_bottom: -flat }); }
  return [b, [M(color, { var: 0.09 })]];
}
export function rock(seed, r = 0.3, color = '#85808c') {
  const b = new MB(seed); b.ico(V(), r, { scale: [1, b.u(0.7, 1), b.u(0.45, 0.7)], jit: 0.22, flat_bottom: -0.2 }); return [b, [M(color, { var: 0.12 })]];
}
export function grassMesh(seed, n = 7, h = 0.32, colors = ['#55693f', '#6a7d48'], spread = 0.12) {
  const b = new MB(seed);
  for (let i = 0; i < n; i++) {
    const a = b.u(0, 6.28), d = b.u(0, spread), base = V(Math.cos(a) * d, Math.sin(a) * d, -0.02), lean = V(Math.cos(a) * b.u(0.05, 0.16), Math.sin(a) * b.u(0.05, 0.16), 0);
    const hh = h * b.u(0.55, 1.15), w = b.u(0.025, 0.04), side = V(-Math.sin(a), Math.cos(a), 0).multiplyScalar(w), tip = base.clone().add(lean).add(V(0, 0, hh)), mid = base.clone().addScaledVector(lean, 0.45).add(V(0, 0, hh * 0.5));
    b.poly([base.clone().sub(side), base.clone().add(side), mid.clone().addScaledVector(side, 0.6), tip, mid.clone().addScaledVector(side, -0.6)], i % 2, b.u(-1, 1));
  }
  return [b, [M(colors[0], { var: 0.1 }), M(colors[1], { var: 0.1 })]];
}
export function flowersMesh(seed, n = 5) {
  const b = new MB(seed);
  for (let i = 0; i < n; i++) { const p = V(b.u(-0.15, 0.15), b.u(-0.15, 0.15), 0), h = b.u(0.12, 0.25); b.cyl(p, p.clone().add(V(0, 0, h)), 0.006, null, { seg: 3, mi: 0, cap: false }); b.ico(p.clone().add(V(0, 0, h)), 0.025, { mi: 1 }); }
  return b;
}

// ------------------------------------------------------------------ camp props
export const CANVAS = '#ddd0b0';
export function lanternMats() { return [M('#2f2d33', { var: 0.05 }), EM('#ffd58a', 1, { gk: 2.2 }), M('#b8893c', { var: 0.05 })]; }
export function lanternInto(b, p, Mr = null, s = 1, off = 0) {
  const o = { seg: 10, M: Mr, loc: p };
  b.lathe([[0.07 * s, 0], [0.075 * s, 0.02 * s], [0.07 * s, 0.05 * s], [0.05 * s, 0.06 * s]], Object.assign({}, o, { mi: off }));
  b.lathe([[0.04 * s, 0.06 * s], [0.055 * s, 0.1 * s], [0.058 * s, 0.15 * s], [0.045 * s, 0.2 * s], [0.03 * s, 0.215 * s]], Object.assign({}, o, { mi: off + 1 }));
  b.lathe([[0.065 * s, 0.215 * s], [0.06 * s, 0.235 * s], [0.02 * s, 0.27 * s], [0.012 * s, 0.29 * s]], Object.assign({}, o, { mi: off }));
  const MM = Mr || new THREE.Matrix3();
  for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 2 + Math.PI / 4, q = V(Math.cos(a) * 0.062 * s, Math.sin(a) * 0.062 * s, 0); b.cyl(p.clone().add(ap(MM, q.clone().add(V(0, 0, 0.05 * s)))), p.clone().add(ap(MM, q.clone().add(V(0, 0, 0.22 * s)))), 0.005 * s, null, { seg: 4, mi: off, cap: false }); }
  b.tube(Array.from({ length: 7 }, (_, i) => { const t = (Math.PI * i) / 6; return p.clone().add(ap(MM, V(Math.cos(t) * 0.07 * s, 0, 0.29 * s + Math.sin(t) * 0.07 * s))); }), 0.005 * s, { seg: 4, mi: off + 2 });
}
export function wallTent(seed, w = 2.8, L = 3.6, wh = 1.0, h = 2.5, lit = true, canvas = CANVAS) {
  const b = new MB(seed), nl = 6, nr = 3, hw = w / 2, P = (x, y, z) => V(x, y, z);
  for (const side of [-1, 1]) {
    const prof = [[hw, 0], [hw, wh * 0.5], [hw * 0.98, wh]]; for (let j = 1; j <= nr; j++) prof.push([hw * (1 - j / nr) * 0.98, wh + ((h - wh) * j) / nr]);
    const rows = [];
    for (let i = 0; i <= nl; i++) { const t = i / nl, y = -L / 2 + L * t, s = 0.05 * Math.sin(Math.PI * t * 2) ** 2;
      rows.push(prof.map(([x, z]) => { const inward = s * (z < wh ? 0.4 : 1) * (1 - (z / h) ** 3); return P(side * (x - inward * 0.6), y, z - (z > wh ? inward * 0.5 : 0)); })); }
    const va = b.u(-0.3, 0.3);
    for (let i = 0; i < nl; i++) for (let j = 0; j < prof.length - 1; j++) b.poly([rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]], 0, va + (j >= 2 ? 0.25 : 0));
  }
  for (const end of [-1, 1]) {
    const y = (end * L) / 2;
    if (end === -1) {
      const dw = 0.55, dt = 1.75;
      b.poly([P(-hw, y, 0), P(-dw, y, 0), P(-0.12, y, dt), P(-0.1, y, h * 0.86), P(0, y, h), P(-hw * 0.98, y, wh)], 0, 0.1);
      b.poly([P(dw, y, 0), P(hw, y, 0), P(hw * 0.98, y, wh), P(0, y, h), P(0.1, y, h * 0.86), P(0.12, y, dt)], 0, 0.1);
      b.poly([P(-0.12, y, dt), P(0.12, y, dt), P(0.1, y, h * 0.86), P(-0.1, y, h * 0.86)], 0, 0.1);
      for (const sd of [-1, 1]) { b.cyl(P(sd * (dw + 0.04), y - 0.03, 0.05), P(sd * 0.16, y - 0.03, dt - 0.05), 0.06, 0.045, { seg: 7, mi: 1 }); b.box(P(sd * dw * 0.62, y - 0.05, 0.95), [0.05, 0.05, 0.16], { bevel: 0.01, mi: 2 }); }
      b.box(P(0, 0, 0.012), [w * 0.9, L * 0.92, 0.02], { mi: 1 });
      b.cyl(P(-hw * 0.45, L * 0.1, 0.13), P(-hw * 0.45, L * 0.42, 0.13), 0.12, null, { seg: 8, mi: 3, cap_mi: 1 });
      b.box(P(hw * 0.5, L * 0.3, 0.22), [0.45, 0.4, 0.44], { bevel: 0.02, mi: 4 });
    } else b.poly([P(-hw, y, 0), P(hw, y, 0), P(hw * 0.98, y, wh), P(0, y, h), P(-hw * 0.98, y, wh)], 0, 0.15);
  }
  for (const end of [-1, 1]) b.cyl(P(0, end * (L / 2 - 0.02), 0), P(0, end * (L / 2 - 0.02), h + 0.12), 0.035, null, { seg: 6, mi: 2 });
  b.cyl(P(0, -L / 2 - 0.18, h + 0.02), P(0, L / 2 + 0.18, h + 0.02), 0.04, null, { seg: 6, mi: 2 });
  for (const end of [-1, 1]) { const top = P(0, end * (L / 2 + 0.16), h + 0.02), st = P(0, end * (L / 2 + 0.9), 0.02); b.tube([top, st], 0.008, { seg: 4, mi: 5 }); b.box(st.clone().add(V(0, 0, 0.05)), [0.05, 0.05, 0.14], { bevel: 0.008, mi: 2 }); }
  for (const end of [-1, 1]) for (const side of [-1, 1]) { const a = P(side * hw * 0.98, end * L * 0.32, wh), st = P(side * (hw + 0.9), end * L * 0.36, 0.02); b.tube([a, st], 0.007, { seg: 4, mi: 5 }); b.box(st.clone().add(V(0, 0, 0.04)), [0.04, 0.04, 0.12], { bevel: 0.006, mi: 2 }); }
  const mats = [M(canvas, { var: 0.035, emit: lit ? '#ffb460' : null, ek: lit ? 0.05 : 0 }), M('#b9a581', { var: 0.04 }), M('#6d4b33', { var: 0.1 }), M('#8a3b32', { var: 0.05 }), M('#b08654', { var: 0.08 }), M('#c9b994', { var: 0.02 })];
  if (lit) { lanternInto(b, P(0.25, L * 0.15, 0), null, 1, 6); mats.push(...lanternMats()); }
  return [b, mats, lit ? { lamp: [0.15, L * 0.15, 1.2], W: 95 } : null];
}
export function aTent(seed, w = 2.4, L = 3.0, h = 1.9, lit = true, canvas = CANVAS) {
  const b = new MB(seed), nl = 6, nr = 4, hw = w / 2, P = (x, y, z) => V(x, y, z);
  for (const side of [-1, 1]) {
    const rows = [];
    for (let i = 0; i <= nl; i++) { const t = i / nl, y = -L / 2 + L * t, s = 0.07 * Math.sin(Math.PI * t * 2) ** 2; const row = [];
      for (let j = 0; j <= nr; j++) { const v = j / nr, x = hw * (1 - v), z = h * v, inward = s * Math.sin(Math.PI * v); row.push(P(side * (x - inward * 0.8), y, z - inward * 0.6)); } rows.push(row); }
    for (let i = 0; i < nl; i++) for (let j = 0; j < nr; j++) b.poly([rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]], 0, 0.1 * side);
  }
  const y = -L / 2;
  b.poly([P(-hw, y, 0), P(-0.42, y, 0), P(-0.05, y, h * 0.9), P(0, y, h)], 0, 0.25);
  b.poly([P(0.42, y, 0), P(hw, y, 0), P(0, y, h), P(0.05, y, h * 0.9)], 0, 0.25);
  b.poly([P(-hw, L / 2, 0), P(hw, L / 2, 0), P(0, L / 2, h)], 0, 0.25);
  for (const sd of [-1, 1]) b.cyl(P(sd * 0.47, y - 0.03, 0.04), P(sd * 0.07, y - 0.03, h * 0.82), 0.05, 0.035, { seg: 7, mi: 1 });
  for (const end of [-1, 1]) {
    b.cyl(P(0, end * (L / 2 - 0.02), 0), P(0, end * (L / 2 - 0.02), h + 0.22), 0.03, null, { seg: 6, mi: 2 });
    const top = P(0, end * (L / 2 + 0.02), h);
    b.cyl(top.clone().sub(V(0.16, 0, 0.12)), top.clone().add(V(0.16, 0, 0.14)), 0.022, null, { seg: 5, mi: 2 });
    b.cyl(top.clone().sub(V(-0.16, 0, 0.12)), top.clone().add(V(-0.16, 0, 0.14)), 0.022, null, { seg: 5, mi: 2 });
    const st = P(0, end * (L / 2 + 1.3), 0.02); b.tube([P(0, end * (L / 2 + 0.02), h + 0.05), st], 0.007, { seg: 4, mi: 5 }); b.box(st.clone().add(V(0, 0, 0.05)), [0.05, 0.05, 0.14], { bevel: 0.008, mi: 2 });
  }
  b.box(P(0, 0, 0.012), [w * 0.85, L * 0.9, 0.02], { mi: 1 });
  b.cyl(P(0.25, 0, 0.11), P(0.25, L * 0.4, 0.11), 0.1, null, { seg: 8, mi: 3, cap_mi: 1 });
  const mats = [M(canvas, { var: 0.035, emit: lit ? '#ffb460' : null, ek: lit ? 0.05 : 0 }), M('#b9a581', { var: 0.04 }), M('#6d4b33', { var: 0.1 }), M('#3f5f7a', { var: 0.05 }), M('#b08654', { var: 0.08 }), M('#c9b994', { var: 0.02 })];
  return [b, mats, lit ? { lamp: [-0.1, L * 0.1, 0.9], W: 70 } : null];
}
export function lanternPost(seed, h = 1.7, arm = 0.35, rot = 0) {
  const b = new MB(seed), Mr = rz(rot), p = V();
  b.cyl(p, V(0, 0, h), 0.045, 0.04, { seg: 6, mi: 3, smooth: false });
  b.box(ap(Mr, V(arm / 2, 0, h - 0.04)), [arm + 0.08, 0.05, 0.05], { M: Mr, bevel: 0.01, mi: 3 });
  const hook = ap(Mr, V(arm, 0, h - 0.07)); b.cyl(hook, hook.clone().sub(V(0, 0, 0.06)), 0.006, null, { seg: 4, mi: 0, cap: false });
  const lp = hook.clone().sub(V(0, 0, 0.36)); lanternInto(b, lp, Mr);
  return [b, [...lanternMats(), M('#6d4b33', { var: 0.1 })], lp.clone().add(V(0, 0, 0.14))];
}
export function crate(seed, size = [0.7, 0.55, 0.5], wood = '#b58b58', slat = '#8f6842') {
  const b = new MB(seed), [sx, sy, sz] = size, t = 0.035, d = 0.018, O = V();
  b.box(V(0, 0, sz / 2), size, { bevel: 0.012, mi: 0 });
  for (const [ax, A, B] of [[0, sx, sy], [1, sy, sx]]) for (const sg of [-1, 1]) {
    const n = ax === 0 ? V(sg, 0, 0) : V(0, sg, 0), u = ax === 0 ? V(0, 1, 0) : V(1, 0, 0), Mf = cols(u, n, V(0, 0, 1));
    const face = O.clone().addScaledVector(n, A / 2 + d / 2).add(V(0, 0, sz / 2));
    for (const zz of [-1, 1]) b.box(face.clone().add(V(0, 0, zz * (sz / 2 - t / 2))), [B, d, t], { M: Mf, bevel: 0.005, mi: 1 });
    for (const uu of [-1, 1]) b.box(face.clone().addScaledVector(u, uu * (B / 2 - t / 2)), [t, d, sz - 2 * t], { M: Mf, bevel: 0.005, mi: 1 });
    const L_ = Math.hypot(B - 2 * t, sz - 2 * t), ang = Math.atan2(sz - 2 * t, B - 2 * t) * (sg > 0 ? 1 : -1);
    b.box(face, [L_ * 0.98, d * 0.9, t * 0.9], { M: mul(Mf, ry(-ang)), bevel: 0.004, mi: 1 });
  }
  for (let i = 0; i < 3; i++) b.box(V(0, ((i - 1) * sy) / 3, sz + 0.008), [sx - 0.01, sy / 3 - 0.012, 0.016], { bevel: 0.004, mi: i === 1 ? 1 : 0 });
  return [b, [M(wood, { var: 0.08 }), M(slat, { var: 0.1 })]];
}
export function barrel(seed, r = 0.3, h = 0.85, wood = '#8c5c3a', hoop = '#3a373c') {
  const b = new MB(seed), n = 8, prof = Array.from({ length: n + 1 }, (_, i) => [r * (0.86 + 0.14 * Math.sin((Math.PI * i) / n)), (h * i) / n]);
  b.lathe(prof, { seg: 16, mi: 0, cap_top: false, cap_bot: false, smooth: false });
  b.lathe([[r * 0.86, h - 0.03], [r * 0.82, h - 0.03]], { seg: 16, mi: 0, cap_top: true, cap_bot: false, cap_mi: 2 });
  for (const zz of [0.1, 0.3, 0.7, 0.9]) { const rr = r * (0.86 + 0.14 * Math.sin(Math.PI * zz)) + 0.008; b.lathe([[rr, h * zz - 0.025], [rr + 0.006, h * zz], [rr, h * zz + 0.025]], { seg: 16, mi: 1, cap_top: false, cap_bot: false }); }
  return [b, [M(wood, { var: 0.09 }), M(hoop, { var: 0.05 }), M('#6f4a2f', { var: 0.05 })]];
}
export function sack(seed, rot = 0, s = 1, color = '#c4a77a') {
  const b = new MB(seed), prof = [[0, 0], [0.2 * s, 0.01], [0.27 * s, 0.1 * s], [0.27 * s, 0.32 * s], [0.2 * s, 0.46 * s], [0.08 * s, 0.53 * s], [0.05 * s, 0.56 * s], [0.09 * s, 0.63 * s], [0, 0.64 * s]];
  b.lathe(prof, { seg: 9, M: mul(rz(rot), diag(1, 0.8, 1)), mi: 0, smooth: true });
  b.lathe([[0.065 * s, 0.53 * s], [0.065 * s, 0.57 * s]], { seg: 8, mi: 1, cap_top: false, cap_bot: false });
  return [b, [M(color, { var: 0.06 }), M('#c9b994', { var: 0.02 })]];
}
export function logSeat(seed, L = 1.6, r = 0.2) {
  const b = new MB(seed), a = V(-L / 2, 0, r * 0.92), c = V(L / 2, 0, r * 0.92);
  b.cyl(a, c, r, r * 0.95, { seg: 10, mi: 0, cap: true, cap_mi: 1, smooth: false });
  const ax = c.clone().sub(a).normalize(), u = V(0, 1, 0), w = ax.clone().cross(u).normalize();
  for (const [end, rr, sg] of [[a, r, -1], [c, r * 0.95, 1]]) { const ring = Array.from({ length: 10 }, (_, i) => end.clone().addScaledVector(ax, sg * 0.003).addScaledVector(u, Math.cos((2 * Math.PI * i) / 10) * rr * 0.6).addScaledVector(w, Math.sin((2 * Math.PI * i) / 10) * rr * 0.6)); b.poly(ring, 2, 0); }
  b.cyl(V(L * 0.1, 0, r * 1.2), V(L * 0.18, 0, r * 1.7), 0.045, 0.03, { seg: 5, mi: 0 });
  return [b, [M('#6e4c36', { var: 0.1 }), M('#c9a273', { var: 0.05 }), M('#a57d53', { var: 0.03 })]];
}
export function woodpile(seed) {
  const b = new MB(seed), r = 0.075;
  [4, 3, 2].forEach((n, k) => { for (let i = 0; i < n; i++) { const x = (i - (n - 1) / 2) * r * 2.05 + b.u(-0.01, 0.01), z = r + k * r * 1.75; b.cyl(V(x, -0.4 + b.u(-0.03, 0.03), z), V(x, 0.4 + b.u(-0.03, 0.03), z), r * b.u(0.9, 1.05), null, { seg: 7, mi: 0, cap: true, cap_mi: 1, smooth: false }); } });
  return [b, [M('#6e4c36', { var: 0.1 }), M('#c9a273', { var: 0.05 })]];
}
export function stumpAxe(seed) {
  const b = new MB(seed);
  b.cyl(V(), V(0, 0, 0.45), 0.26, 0.23, { seg: 10, mi: 0, cap: true, cap_mi: 1, smooth: false });
  for (let i = 0; i < 5; i++) { const a = i * 1.25; b.cyl(V(Math.cos(a) * 0.2, Math.sin(a) * 0.2, 0.08), V(Math.cos(a) * 0.36, Math.sin(a) * 0.36, -0.02), 0.07, 0.03, { seg: 5, mi: 0 }); }
  const hp = V(0.02, 0, 0.45), tilt = ry(RAD(-28));
  b.cyl(hp.clone().add(ap(tilt, V(0, 0, 0.02))), hp.clone().add(ap(tilt, V(0, 0, 0.72))), 0.022, 0.026, { seg: 6, mi: 2 });
  b.box(hp.clone().add(ap(tilt, V(0.05, 0, 0))), [0.17, 0.035, 0.11], { M: tilt, bevel: 0.008, mi: 3 });
  return [b, [M('#5e4231', { var: 0.1 }), M('#c9a273', { var: 0.05 }), M('#a07a4c', { var: 0.04 }), M('#8d929a', { var: 0.03 })]];
}
export function flamePoly(b, tongues, W, mi, y = 0, n = 40, base = 0.14) {
  const xs = Array.from({ length: n + 1 }, (_, i) => -W + (2 * W * i) / n);
  const top = (x) => { let v = 0; for (const [c, hgt, wid] of tongues) { const t = Math.abs(x - c) / wid; if (t < 1) v = Math.max(v, hgt * (1 - t) ** 1.35); } return v; };
  const bot = (x) => { const t = Math.min(1, Math.abs(x) / W); return -base * Math.sqrt(Math.max(0, 1 - t * t)); };
  for (let i = 0; i < n; i++) { const a = xs[i], c = xs[i + 1], ta = top(a), tc = top(c), ba = bot(a), bc = bot(c); if (ta <= ba + 1e-4 && tc <= bc + 1e-4) continue;
    b.poly([V(a, y, ba), V(c, y, bc), V(c, y, Math.max(tc, bc)), V(a, y, Math.max(ta, ba))], mi, 0); }
}
export function campfireRing(seed) {
  const b = new MB(seed);
  for (let i = 0; i < 13; i++) { const a = (2 * Math.PI * i) / 13 + b.u(-0.1, 0.1), rr = 0.62 + b.u(-0.03, 0.04); b.ico(V(Math.cos(a) * rr, Math.sin(a) * rr, 0.05), b.u(0.11, 0.15), { scale: [1.1, 0.9, 0.62], jit: 0.2, mi: 0, flat_bottom: -0.3 }); }
  for (let i = 0; i < 5; i++) { const a = (2 * Math.PI * i) / 5 + 0.3, outer = V(Math.cos(a) * 0.55, Math.sin(a) * 0.55, 0.04), inner = V(Math.cos(a) * 0.08, Math.sin(a) * 0.08, 0.36), mid = lerp(outer, inner, 0.62);
    b.cyl(outer, mid, 0.06, 0.055, { seg: 7, mi: 1, cap: true, cap_mi: 3, smooth: false }); b.cyl(mid, inner, 0.055, 0.045, { seg: 7, mi: 2, cap: true, cap_mi: 2, smooth: false }); }
  b.lathe([[0, 0.015], [0.45, 0.015], [0.4, 0.04], [0, 0.06]], { seg: 12, mi: 4, cap_top: false, cap_bot: false });
  return [b, [M('#5f5a66', { var: 0.14 }), M('#5e4231', { var: 0.1 }), M('#2b2224', { var: 0.05 }), M('#c9a273', { var: 0.05 }), EM('#ff6a2a', 1, { gk: 1.5 })]];
}
export function flameLayers(seed) {
  const R = rng(seed + 5), U = (a, c) => a + (c - a) * R();
  return [['#ff6f2c', 1.0, 0.0, 1.3], ['#ffa53a', 0.74, -0.04, 1.1], ['#ffe08a', 0.46, -0.08, 1.15]].map(([col, sc, yy, gk]) => {
    const b = new MB(seed); const tg = [[-0.22, 0.62, 0.24], [0, 1.05, 0.3], [0.2, 0.72, 0.24], [-0.36, 0.38, 0.16], [0.36, 0.42, 0.16], [0.08, 0.86, 0.18]].map(([c, hh, w]) => [c * sc, hh * sc * U(0.9, 1.1), w * sc]);
    flamePoly(b, tg, 0.46 * sc, 0, yy); return [b, [EM(col, 1, { gk })]];
  });
}
export function tripodPot(seed, h = 1.75) {
  const b = new MB(seed), apex = V(0, 0, h);
  for (let i = 0; i < 3; i++) { const a = (2 * Math.PI * i) / 3 + 0.5, foot = V(Math.cos(a) * 0.8, Math.sin(a) * 0.8, 0); b.cyl(foot, apex.clone().addScaledVector(apex.clone().sub(foot).normalize(), 0.14), 0.03, 0.025, { seg: 6, mi: 0 }); }
  const potz = V(0, 0, 0.62);
  b.cyl(apex, potz.clone().add(V(0, 0, 0.42)), 0.008, null, { seg: 4, mi: 1, cap: false });
  b.tube(Array.from({ length: 9 }, (_, i) => { const t = (Math.PI * i) / 8; return potz.clone().add(V(Math.cos(t) * 0.2, 0, 0.3 + Math.sin(t) * 0.14)); }), 0.008, { seg: 4, mi: 1 });
  b.lathe([[0, 0], [0.12, 0], [0.19, 0.06], [0.21, 0.16], [0.2, 0.26], [0.21, 0.29], [0.19, 0.3]], { seg: 14, loc: potz, mi: 1, cap_top: false });
  b.lathe([[0.185, 0.27], [0, 0.27]], { seg: 14, loc: potz, mi: 2, cap_top: false, cap_bot: false });
  return [b, [M('#6d4b33', { var: 0.1 }), M('#2f2d33', { var: 0.05 }), M('#7a4a2a', { var: 0.02 })]];
}
export function coffeePot(seed, color = '#4f6f8f') {
  const b = new MB(seed), O = V();
  b.lathe([[0, 0], [0.09, 0], [0.1, 0.02], [0.085, 0.16], [0.06, 0.2], [0.065, 0.21]], { seg: 12, loc: O, mi: 0 });
  b.lathe([[0.03, 0.21], [0, 0.24]], { seg: 8, loc: O, mi: 1 });
  b.cyl(V(0.08, 0, 0.06), V(0.17, 0, 0.17), 0.018, 0.01, { seg: 6, mi: 0 });
  b.tube(Array.from({ length: 7 }, (_, i) => { const t = (Math.PI * i) / 6; return V(-0.08 - Math.sin(t) * 0.06, 0, 0.1 + Math.cos(t) * 0.06); }), 0.008, { seg: 4, mi: 1 });
  return [b, [M(color, { var: 0.03 }), M('#2f2d33', { var: 0.05 })]];
}
export function bunting(seed, pts, nPer = 9, sag = 0.35, colors = ['#b9503c', '#3f679a', '#d9a744', '#5b8a55', '#e6dcc2']) {
  const b = new MB(seed); let k = 0;
  for (let s = 0; s < pts.length - 1; s++) {
    const a = V(...pts[s]), c = V(...pts[s + 1]), m = 16;
    b.tube(Array.from({ length: m + 1 }, (_, i) => lerp(a, c, i / m).sub(V(0, 0, sag * 4 * (i / m) * (1 - i / m)))), 0.006, { seg: 4, mi: colors.length });
    const d = c.clone().sub(a); d.z = 0; d.normalize(); const nrm = d.clone().cross(V(0, 0, 1));
    for (let i = 0; i < nPer; i++) { const t = (i + 0.5) / nPer, p = lerp(a, c, t).sub(V(0, 0, sag * 4 * t * (1 - t))), w = 0.12, tw = b.u(-0.25, 0.25), dd = d.clone().multiplyScalar(Math.cos(tw)).addScaledVector(nrm, Math.sin(tw));
      b.poly([p.clone().addScaledVector(dd, -w), p.clone().addScaledVector(dd, w), p.clone().add(V(0, 0, -0.26)).addScaledVector(nrm, b.u(-0.03, 0.03))], k % colors.length, 0); k++; }
  }
  return [b, [...colors.map((c) => M(c, { var: 0.04 })), M('#c9b994', { var: 0.02 })]];
}
export function wheelInto(b, c, axis, R_ = 0.6, spokes = 12, miWood = 0, miIron = 1, w = 0.07) {   // (opening kit) exported for the stagecoach
  axis = axis.clone().normalize(); const q = new THREE.Quaternion().setFromUnitVectors(V(0, 0, 1), axis), Mw = new THREE.Matrix3().setFromMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(q));
  const prof = [[R_ - 0.06, -w / 2], [R_, -w / 2], [R_ + 0.012, -w / 2 + 0.01], [R_ + 0.012, w / 2 - 0.01], [R_, w / 2], [R_ - 0.06, w / 2], [R_ - 0.06, -w / 2]];
  b.lathe(prof, { seg: 24, M: Mw, loc: c, mi: miWood, cap_top: false, cap_bot: false, smooth: false, mis: [miWood, miIron, miIron, miIron, miWood, miWood] });
  b.lathe([[0, -w * 0.9], [0.09, -w * 0.9], [0.1, -w * 0.4], [0.1, w * 0.6], [0.07, w * 1.1], [0, w * 1.1]], { seg: 10, M: Mw, loc: c, mi: miIron, smooth: false });
  for (let i = 0; i < spokes; i++) { const a = (2 * Math.PI * i) / spokes, d = ap(Mw, V(Math.cos(a), Math.sin(a), 0)); b.cyl(c.clone().addScaledVector(d, 0.08), c.clone().addScaledVector(d, R_ - 0.05), 0.022, 0.016, { seg: 5, mi: miWood, cap: false }); }
}
export function coveredWagon(seed) {
  const b = new MB(seed), Wd = 1.25, Ln = 3.3, z0 = 0.72, P = (x, y, z) => V(x, y, z);
  b.box(P(0, 0, z0), [Wd, Ln, 0.08], { bevel: 0.01, mi: 0 });
  for (const side of [-1, 1]) { for (let k = 0; k < 3; k++) b.box(P(side * (Wd / 2 + 0.02 + k * 0.012), 0, z0 + 0.1 + k * 0.17), [0.04, Ln + 0.04 * k, 0.16], { bevel: 0.01, mi: k !== 1 ? 0 : 4 });
    for (const yy of [-1.2, -0.4, 0.4, 1.2]) b.box(P(side * (Wd / 2 + 0.06), yy, z0 + 0.25), [0.05, 0.07, 0.56], { bevel: 0.008, mi: 1 }); }
  for (const end of [-1, 1]) for (let k = 0; k < 3; k++) b.box(P(0, end * (Ln / 2 + 0.01), z0 + 0.1 + k * 0.17), [Wd + 0.06, 0.04, 0.16], { bevel: 0.01, mi: k !== 1 ? 0 : 4 });
  b.box(P(0, 0, z0 - 0.14), [0.14, Ln + 0.4, 0.12], { bevel: 0.01, mi: 1 });
  for (const [yy, RR] of [[-1.05, 0.5], [1.15, 0.64]]) { b.box(P(0, yy, z0 - 0.1), [Wd + 0.55, 0.12, 0.12], { bevel: 0.01, mi: 1 }); for (const side of [-1, 1]) wheelInto(b, P(side * (Wd / 2 + 0.24), yy, RR), V(1, 0, 0), RR, 12, 1, 2); }
  b.box(P(0, -Ln / 2 - 1.0, z0 - 0.3), [0.1, 2.0, 0.09], { M: rx(RAD(-9)), bevel: 0.01, mi: 1 });
  b.box(P(0, -Ln / 2 - 1.9, 0.38), [0.8, 0.08, 0.08], { bevel: 0.01, mi: 1 });
  // bonnet seated on the box: its lower edge hangs 8 cm down over the outside of the top side board (no gap from any
  // angle), the sag between hoops fades to zero at that edge, and the hoops run down inside the boards
  const nh = 5, ni = 2 * (nh - 1), m = 12, top = z0 + 0.44, Hb = 1.12, rows = [], skirt = Wd / 2 + 0.085;
  for (let i = 0; i <= ni; i++) { const t = i / ni, y = -Ln / 2 + 0.05 + (Ln - 0.1) * t, flare = 0.22 * Math.abs(2 * t - 1) ** 3, row = [];
    for (let j = 0; j <= m; j++) { const th = (Math.PI * j) / m, s = Math.sin(th), sagk = i % 2 ? 1 - 0.05 * s : 1.0,
      x = Math.cos(th) * skirt * sagk * (1 + flare * 0.25 * s), z = top + s * Hb * sagk * (1 + flare * 0.5) + flare * 0.25 * s, yy = y + flare * 0.8 * (t > 0.5 ? 1 : -1) * s; row.push(P(x, yy, z)); }
    rows.push(row); }
  for (let i = 0; i < ni; i++) for (let j = 0; j < m; j++) b.poly([rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]], 3, i % 2 ? 0.1 : -0.1, true);
  for (let i = 0; i <= ni; i += 2) { const r0 = rows[i], w = Wd / 2 - 0.03;
    b.tube([P(w, r0[0].y, z0 + 0.12), P(w, r0[0].y, top + 0.04), ...r0.slice(1, m), P(-w, r0[m].y, top + 0.04), P(-w, r0[m].y, z0 + 0.12)], 0.016, { seg: 5, mi: 1 }); }
  for (const [end, i] of [[-1, 0], [1, ni]]) { const ring = rows[i], cen = ring.reduce((s, p) => s.add(p), V()).multiplyScalar(1 / ring.length); cen.z -= 0.2;
    const inner = ring.map((p) => lerp(p, cen, 0.18).sub(V(0, end * 0.08, 0)));
    for (let j = 0; j < m; j++) b.poly([ring[j], ring[j + 1], inner[j + 1], inner[j]], 3, 0.25); b.poly(inner, 5, 0); }
  return [b, [M('#7d5537', { var: 0.08 }), M('#55392a', { var: 0.08 }), M('#2f2d33', { var: 0.05 }), M('#e3d8bc', { var: 0.03 }), M('#7a3b30', { var: 0.05 }), EM('#2a1f22', 1, { gk: 0 })]];
}
export function bedroll(seed, color = '#7d3a33') {
  const b = new MB(seed); b.cyl(V(-0.4, 0, 0.13), V(0.4, 0, 0.13), 0.13, null, { seg: 10, mi: 0, cap_mi: 1 });
  for (const x of [-0.22, 0.22]) b.cyl(V(x - 0.02, 0, 0.13), V(x + 0.02, 0, 0.13), 0.137, null, { seg: 10, mi: 2 });
  return [b, [M(color, { var: 0.04 }), M('#d8c8a0', { var: 0.03 }), M('#4a3326', { var: 0.03 })]];
}
export function saddle(seed) {
  const b = new MB(seed);
  b.lathe([[0, -0.18], [0.13, -0.17], [0.2, -0.1], [0.22, 0.05], [0.18, 0.16], [0.12, 0.2], [0, 0.21]], { seg: 10, M: mul(rx(RAD(90)), diag(1, 1, 1.3)), mi: 0 });
  b.cyl(V(0, -0.2, 0.18), V(0, -0.24, 0.3), 0.035, 0.05, { seg: 8, mi: 0 });
  b.box(V(0, 0, -0.03), [0.6, 0.55, 0.05], { bevel: 0.015, mi: 1 });
  return [b, [M('#7a4a2c', { var: 0.04 }), M('#3e5d77', { var: 0.04 })]];
}
export function table(seed, L = 1.4, W = 0.7, H = 0.74) {
  const b = new MB(seed);
  for (let k = 0; k < 4; k++) b.box(V(0, ((k - 1.5) * W) / 4, H), [L, W / 4 - 0.01, 0.04], { bevel: 0.006, mi: 0 });
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) b.box(V(sx * (L / 2 - 0.08), sy * (W / 2 - 0.06), H / 2), [0.06, 0.06, H], { bevel: 0.008, mi: 1 });
  b.box(V(0, 0, 0.18), [L - 0.2, 0.04, 0.05], { bevel: 0.006, mi: 1 });
  return [b, [M('#a27c52', { var: 0.09 }), M('#7b5a3b', { var: 0.06 })]];
}
export function tinCup(b, p, mi = 0) { b.lathe([[0, 0], [0.04, 0], [0.045, 0.09], [0.04, 0.09]], { seg: 10, loc: p, mi, cap_top: false }); }

// ------------------------------------------------------------------ far layers (flat 2D cards on cylinders round the set)
class Ring { constructor(c, r) { this.c = V(c[0], c[1], 0); this.r = r; } P(a, z, dr = 0) { return this.c.clone().add(V(Math.cos(a) * (this.r - dr), Math.sin(a) * (this.r - dr), z)); } }
function strip(b, ring, pts, z0, mi, dr = 0) { for (let i = 0; i < pts.length - 1; i++) { const [a0, h0] = pts[i], [a1, h1] = pts[i + 1]; b.poly([ring.P(a0, z0, dr), ring.P(a1, z0, dr), ring.P(a1, h1, dr), ring.P(a0, h0, dr)], mi, 0); } }
export function flatMountains(seed, centre, radius, a0, a1, peaks, baseZ, colors, snow = true) {
  const R = rng(seed * 31 + 1), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed), pk = peaks.slice().sort((p, q) => p[0] - q[0]);
  const pts = [[RAD(a0), baseZ + 0.25 * pk[0][1]]];
  for (const [a, h, w] of pk) { pts.push([RAD(a - w), baseZ + h * U(0.22, 0.38)]); pts.push([RAD(a), baseZ + h]); pts.push([RAD(a + w), baseZ + h * U(0.22, 0.38)]); }
  pts.push([RAD(a1), baseZ + 0.25 * pk[pk.length - 1][1]]); pts.sort((p, q) => p[0] - q[0]);
  strip(b, ring, pts, baseZ - 60, 0);
  b.backdrop = { name: `mountains r${radius}`, edges: [['right', pts[0]], ['left', pts[pts.length - 1]]].map(([side, [a, z]]) => ({ side, pts: [ring.P(a, baseZ - 60), ring.P(a, z)].map((q) => [q.x, q.y, q.z]) })) };   // (round 10) BACKDROP EDGE check
  for (const [a, h, w] of pk) {
    const top = [RAD(a), baseZ + h], l1 = [RAD(a - w * 0.95), baseZ + h * 0.3], inner = [RAD(a - w * U(0.05, 0.25)), baseZ + h * 0.08];
    b.poly([ring.P(...top, 0.4), ring.P(...l1, 0.4), ring.P(...inner, 0.4)], 1, 0);
    if (snow && h > 0) { const sl = U(0.26, 0.34);
      const zz = [[RAD(a - w * sl * 0.98), baseZ + h * (1 - sl)], [RAD(a - w * sl * 0.55), baseZ + h * (1 - sl * 0.7)], [RAD(a - w * sl * 0.25), baseZ + h * (1 - sl * 1.05)], [RAD(a + w * sl * 0.1), baseZ + h * (1 - sl * 0.65)], [RAD(a + w * sl * 0.5), baseZ + h * (1 - sl * 0.95)], [RAD(a + w * sl * 0.98), baseZ + h * (1 - sl)]];
      b.poly([ring.P(...top, 0.8), ...zz.slice().reverse().map((p) => ring.P(...p, 0.8))], 2, 0); }
  }
  return [b, [FLAT(colors.body), FLAT(colors.lit), FLAT(colors.snow || colors.lit)]];
}
export function flatPineLine(seed, centre, radius, a0, a1, baseZ, hRange, color, density = 1, band = null, gaps = []) {
  const R = rng(seed * 37 + 5), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed);
  let a = RAD(a0);
  while (a < RAD(a1)) {
    let h = U(...hRange); for (const [g0, g1, k] of gaps) if (RAD(g0) < a && a < RAD(g1)) h *= k;
    const w = (h * U(0.36, 0.46)) / radius, tiers = h > 4 ? 4 : 3;
    for (let t = 0; t < tiers; t++) { const tz = baseZ + h * (0.18 + (0.62 * t) / tiers), th = h * (0.42 - 0.07 * t), tw = w * (1 - (0.68 * t) / tiers) * U(0.94, 1.06), apex = Math.min(baseZ + h, tz + th);
      b.poly([ring.P(a - tw, tz), ring.P(a + tw, tz), ring.P(a + U(-0.04, 0.04) * w, apex)], 0, 0); }
    b.poly([ring.P(a - w * 0.12, baseZ - 2), ring.P(a + w * 0.12, baseZ - 2), ring.P(a + w * 0.12, baseZ + h * 0.3), ring.P(a - w * 0.12, baseZ + h * 0.3)], 0, 0);
    a += (w * U(0.9, 1.5)) / density;
  }
  if (band != null) strip(b, ring, Array.from({ length: 65 }, (_, i) => [RAD(a0) + ((RAD(a1) - RAD(a0)) * i) / 64, baseZ + band]), baseZ - 6, 0);
  // (round 10) BACKDROP EDGE check: the line's two ends, from below its foot to the solid lower tiers (or the band's top)
  b.backdrop = { name: `pines r${radius}`, edges: [['right', RAD(a0)], ['left', RAD(a1)]].map(([side, e]) => ({ side, pts: [ring.P(e, baseZ - (band != null ? 6 : 2)), ring.P(e, baseZ + Math.max(band ?? 0, hRange[0] * 0.45))].map((q) => [q.x, q.y, q.z]) })) };
  return [b, [FLAT(color)]];
}
export function moonMesh(r = 14) {
  const b = new MB(1), seg = 40;
  b.poly(Array.from({ length: seg }, (_, i) => V(Math.cos((2 * Math.PI * i) / seg) * r, 0, Math.sin((2 * Math.PI * i) / seg) * r)), 0, 0);
  for (const [cx, cz, cr] of [[-0.35, 0.2, 0.22], [0.3, -0.25, 0.16], [0.1, 0.42, 0.1], [-0.15, -0.45, 0.12], [0.45, 0.25, 0.08]]) b.poly(Array.from({ length: 16 }, (_, i) => V(cx * r + Math.cos((2 * Math.PI * i) / 16) * cr * r, -0.05 * r, cz * r + Math.sin((2 * Math.PI * i) / 16) * cr * r)), 1, 0);
  const h = new MB(2);
  [[2.0], [3.2]].forEach(([rad], k) => h.poly(Array.from({ length: 48 }, (_, i) => V(Math.cos((2 * Math.PI * i) / 48) * r * rad, 0.5 + k * 0.2, Math.sin((2 * Math.PI * i) / 48) * r * rad)), k, 0));
  return [b, [EM('#f2ead6', 1, { gk: 0.4 }), EM('#dcd2b8', 1, { gk: 0.3 })], h, [EM('#9aa0d8', 1, { alpha: 0.1, gk: 0 }), EM('#9aa0d8', 1, { alpha: 0.06, gk: 0 })]];
}
