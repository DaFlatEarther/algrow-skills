// plants.js - grass, leaves and trees: curved strips with real normals, trees = branches + thousands of leaves. A helper for sets: mats(G), pieces(G), tree(G, seed, numbers), inst(G, geo, mat, [{ m, c }]), put(..), along(..), Geo = your own plants from strips and rods
import * as THREE from 'three';
const V = (x, y, z) => new THREE.Vector3(x, y, z), M4 = THREE.Matrix4, TAU = Math.PI * 2;
export const PROF = { grass: u => 1 - u * u, leaf: u => Math.sin(Math.PI * Math.pow(u * .97 + .03, .75)), petal: u => .28 + .72 * Math.sin(Math.PI * Math.pow(u, 1.25) * .82), round: u => .35 + .75 * Math.sin(Math.PI * (.08 + u * .74)), drop: u => Math.sin(Math.PI * Math.pow(u * .9 + .06, 1.4)) };
// collects curved strips and small solids into one geometry with colours in the points
export class Geo {
  constructor(G) { this.G = G; this.P = []; this.C = []; this.I = []; this.N = null; }
  col(c) { return Array.isArray(c) ? c : this.G.lin(c); }
  // a leaf / petal / blade: grows along +y, looks to +z, bends towards +z. L length, W width, n pieces, bend (rad over its length), fold (0 flat .. .6 like a V), cup (edges come up at the end)
  strip({ L = .1, W = .03, n = 3, prof = 'leaf', bend = 0, fold = 0, cup = 0, lean = 0, c0 = '#4a7a2c', c1 = null, mid = null, wave = 0 }, m = null) {
    const f = PROF[prof], a0 = this.col(c0), a1 = this.col(c1 || c0), am = mid ? this.col(mid) : null, b = this.P.length / 3, two = !fold && !cup && !wave && !mid, K = two ? [-1, 1] : cup ? [-1, -.55, 0, .55, 1] : [-1, 0, 1], kc = K.length; let y = 0, z = 0;
    for (let i = 0; i <= n; i++) { const u = i / n, a = lean + bend * u, w = W / 2 * Math.max(0, f(u)); if (i) { const h = lean + bend * (i - .5) / n; y += Math.cos(h) * L / n; z += Math.sin(h) * L / n; }
      const ny = -Math.sin(a), nz = Math.cos(a), k = w * fold, wv = wave ? Math.sin(u * 9) * wave * w : 0; for (const s of K) { const o = cup ? s * s * w * cup : s ? k + wv * s : 0, p = V(s * w, y + ny * o, z + nz * o); if (m) p.applyMatrix4(m); this.P.push(p.x, p.y, p.z); for (let q = 0; q < 3; q++) { let c = a0[q] + (a1[q] - a0[q]) * u; if (am && !s) c = c * .45 + am[q] * .55; this.C.push(c); } } }
    if (two) { for (let i = 0; i < n; i++) { const p = b + i * 2; if (i === n - 1 && f(1) < .02) this.I.push(p, p + 1, p + 2); else this.I.push(p, p + 1, p + 3, p, p + 3, p + 2); } return this; }
    for (let i = 0; i < n; i++) for (let s = 0; s < kc - 1; s++) { const p = b + i * kc + s; if (i === n - 1 && f(1) < .02 && kc === 3) this.I.push(p, p + 1, b + (i + 1) * 3 + 1); else this.I.push(p, p + 1, p + kc + 1, p, p + kc + 1, p + kc); }
    return this;
  }
  add(geo, c, m = null, c2 = null) { const g = geo.index ? geo : geo, p = g.attributes.position, b = this.P.length / 3, a = this.col(c), a2 = c2 ? this.col(c2) : a; g.computeBoundingBox(); const y0 = g.boundingBox.min.y, y1 = g.boundingBox.max.y; for (let i = 0; i < p.count; i++) { const v = V(p.getX(i), p.getY(i), p.getZ(i)), u = (v.y - y0) / Math.max(1e-6, y1 - y0); if (m) v.applyMatrix4(m); this.P.push(v.x, v.y, v.z); for (let q = 0; q < 3; q++) this.C.push(a[q] + (a2[q] - a[q]) * u); } if (g.index) for (const i of g.index.array) this.I.push(b + i); else for (let i = 0; i < p.count; i++) this.I.push(b + i); return this; }
  // a tube that gets thinner, through points
  rod(pts, r0, r1, c, c1 = null, around = 5) { const a = this.col(c), a1 = this.col(c1 || c), n = pts.length, b = this.P.length / 3, up = V(0, 0, 1); let x = V(1, 0, 0); for (let i = 0; i < n; i++) { const t = V(...pts[Math.min(n - 1, i + 1)]).sub(V(...pts[Math.max(0, i - 1)])).normalize(); x.addScaledVector(t, -x.dot(t)); if (x.lengthSq() < 1e-4) x = V(0, 0, 1).addScaledVector(t, -t.z); x.normalize(); const y = V(0, 0, 0).crossVectors(t, x), u = i / (n - 1), r = r0 + (r1 - r0) * u; for (let k = 0; k < around; k++) { const q = k / around * TAU, c = Math.cos(q) * r, s = Math.sin(q) * r; this.P.push(pts[i][0] + x.x * c + y.x * s, pts[i][1] + x.y * c + y.y * s, pts[i][2] + x.z * c + y.z * s); for (let j = 0; j < 3; j++) this.C.push(a[j] + (a1[j] - a[j]) * u); } } for (let i = 0; i < n - 1; i++) for (let k = 0; k < around; k++) { const p = b + i * around + k, q = b + i * around + (k + 1) % around; this.I.push(p, q, q + around, p, q + around, p + around); } return this; }
  done() { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(this.P, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(this.C, 3)); g.setIndex(this.I); g.computeVertexNormals(); return g; }
}
const E = new THREE.Euler(), Q = new THREE.Quaternion(), ONE = V(1, 1, 1);
// place + turn (YXZ) + size -> matrix
export const put = (x, y, z, ry = 0, rx = 0, rz = 0, s = 1) => { E.set(rx, ry, rz, 'YXZ'); Q.setFromEuler(E); return new M4().compose(V(x, y, z), Q, V(s, s, s)); };
// +y of the piece goes along d, turned round itself by a
export const along = (p, d, a = 0, s = 1) => { const y = V(...d).normalize(), h = Math.abs(y.y) > .99 ? V(0, 0, 1) : V(0, 1, 0), x = V(0, 0, 0).crossVectors(h, y).normalize(), z = V(0, 0, 0).crossVectors(x, y); const m = new M4().makeBasis(x, y, z); Q.setFromRotationMatrix(m); Q.multiply(new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), a)); return new M4().compose(V(...p), Q, V(s, s, s)); };
// a list of { m, c } -> instances
export function inst(G, geo, mat, list, shadow = true, tile = 3.4) { if (tile && list.length > 900) { const T = new Map(); for (const o of list) { const e = o.m.elements, k = Math.floor(e[12] / tile) + ',' + Math.floor(e[14] / tile); let t = T.get(k); if (!t) T.set(k, t = []); t.push(o); } if (T.size > 1) { const g = new THREE.Group(); for (const l of T.values()) g.add(inst(G, geo, mat, l, shadow, 0)); return g; } } const q = new THREE.InstancedMesh(geo, mat, list.length), C = new THREE.Color(); list.forEach((o, i) => { q.setMatrixAt(i, o.m); const c = o.c ? G.lin(o.c) : [1, 1, 1]; q.setColorAt(i, C.setRGB(c[0], c[1], c[2])); }); q.instanceMatrix.needsUpdate = true; q.computeBoundingSphere(); q.boundingSphere.radius += .4; if (!shadow) q.userData.noShadow = true; return q; }

// ---------- materials. Light goes through; seen against the sun a leaf is yellower and brighter
const THRU = k => `{ vec3 nw = inverseTransformDirection(normal, viewMatrix); float th = smoothstep(.05, -.35, dot(nw, uSunW)); base *= mix(vec3(1.), vec3(1.35, 1.25, .62), th*${k.toFixed(2)}); }`;
export function mats(G) {
  const wind = 'float wA = sin(uT*1.15 + w0.x*.55 + w0.z*.4) + .5*sin(uT*2.3 + w0.x*1.3 - w0.z*.9), wB = sin(uT*3.7 + w0.x*7.1 + w0.z*5.3);';
  const UPN = 'vec3 vy = (viewMatrix*vec4(0., 1., 0., 0.)).xyz; float dy = dot(normal, vy); normal = normalize(normal + vy*(abs(dy) - dy + .25));';
  const plant = `{ ${wind} float h = max(w.y - w0.y, 0.); h = h*h/(h + .25); w.x += (wA*.075 + wB*.022)*h; w.z += (wA*.045 - wB*.018)*h; }`;
  const leaf = `{ ${wind} vec3 dd = w - w0; float hh = max(w0.y, 0.)*.006; w.x += wA*hh; w.z += wA*hh*.6; w.y += wB*length(dd)*.10; w.x += sin(uT*4.6 + w0.y*9. + w0.x*4.)*length(dd)*.06; }`;
  return {
    grass: G.mat('#ffffff', { name: 'grass', vertexColors: true, side: 'double', rough: .55, thin: .85, spec: .35, vertW: `{ ${wind} float h = max(w.y - w0.y, 0.); w.x += (wA*.16 + wB*.07)*h; w.z += (wA*.10 - wB*.05)*h; }`, frag: UPN + THRU(.8) }),
    plant: G.mat('#ffffff', { name: 'plant', vertexColors: true, side: 'double', rough: .5, thin: .6, spec: .4, vertW: plant, frag: THRU(.75) }),
    leaf: G.mat('#ffffff', { name: 'leaf', vertexColors: true, side: 'double', rough: .38, thin: .6, spec: .5, vertW: leaf, frag: THRU(.9) }),
  };
}
// ---------- pieces
export function pieces(G) {
  const rn = G.rnd(77), O = {}, g = () => new Geo(G);
  O.blade = g().strip({ L: 1, W: .12, n: 2, prof: 'grass', bend: .8, c0: '#33541c', c1: '#a3c552' }).done();
  O.tuft = (() => { const q = g(); for (let i = 0; i < 7; i++) q.strip({ L: .6 + rn() * .55, W: .055, n: 3, prof: 'grass', bend: .5 + rn() * .9, c0: '#33561d', c1: '#8fb84a' }, put(rn() * .16 - .08, 0, rn() * .16 - .08, rn() * TAU)); return q.done(); })();
  // tree leaves: with a fold, a light middle
  O.leaf = g().strip({ L: 1, W: .5, n: 3, prof: 'leaf', bend: .55, fold: .22, c0: '#ffffff', c1: '#eaf3c8', mid: '#ffffff' }).done();
  O.leafS = g().strip({ L: 1, W: .55, n: 2, prof: 'leaf', bend: .5, fold: .2, c0: '#ffffff', c1: '#f2f7d8' }).done();
  O.leafB = g().strip({ L: 1, W: .56, n: 2, prof: 'leaf', bend: .7, c0: '#ffffff', c1: '#f2f7d8' }).done();
  return O;
}
// ---------- a tree: tubes for the wood, places for the leaves
export function tree(G, seed, { trunk = [[0, 0, 0], [.05, .5, .02], [0, 1, .05]], r = .12, limbs = 5, crown = [0, 2.4, 0], size = [1.7, 1.2, 1.6], twigs = 460, per = 20, leaf = .1, c = ['#4d7a26', '#8fb53c'], flat = 0 }) {
  const rn = G.rnd(seed), wood = new Geo(G), leaves = [], tips = [], top = trunk[trunk.length - 1]; wood.rod(trunk.map(p => [...p]), r * 1.05, r * .72, '#ffffff', '#ffffff', 12); for (let i = 0; i < 6; i++) { const a = i * 1.05 + rn(); wood.rod([[trunk[0][0] + Math.cos(a) * r * 2.1, trunk[0][1] - .04, trunk[0][2] + Math.sin(a) * r * 2.1], [trunk[0][0] + Math.cos(a) * r * 1.1, trunk[0][1] + .05, trunk[0][2] + Math.sin(a) * r * 1.1], [trunk[0][0] + Math.cos(a) * r * .5, trunk[0][1] + .28, trunk[0][2] + Math.sin(a) * r * .5]], r * .3, r * .55, '#ffffff', '#ffffff', 6); }
  const seg = (a, b, n, wob) => Array.from({ length: n + 1 }, (_, i) => { const u = i / n; return a.map((x, k) => x + (b[k] - x) * u + (i && i < n ? (rn() - .5) * wob : 0) + (k === 1 ? Math.sin(u * Math.PI) * wob * .6 : 0)); }), nodes = [];
  for (let i = 0; i < limbs; i++) { const a = i / limbs * TAU + rn() * .6, e = [crown[0] + Math.cos(a) * size[0] * .52, crown[1] + (rn() - .35) * size[1] * .6, crown[2] + Math.sin(a) * size[2] * .52], s = seg(top, e, 4, .14); wood.rod(s, r * .5, r * .22, '#ffffff', '#ffffff', 8); nodes.push(...s.slice(2)); for (let k = 0; k < 4; k++) { const f = s[1 + k % 4], b = a + (rn() - .5) * 2, q = .55 + rn() * .3, e2 = [crown[0] + Math.cos(b) * size[0] * q, crown[1] + (rn() - .4) * size[1] * 1.1, crown[2] + Math.sin(b) * size[2] * q], s2 = seg(f, e2, 3, .1); wood.rod(s2, r * .2, r * .07, '#ffffff', '#ffffff', 6); nodes.push(...s2.slice(1)); } }
  for (let i = 0; i < twigs; i++) { const y = 1 - (i + .5) / twigs * 1.75, q = Math.sqrt(Math.max(0, 1 - y * y)), a = i * 2.39996, k = (.72 + .36 * G.noise(Math.cos(a) * q * 1.7 + seed, y * 1.7, Math.sin(a) * q * 1.7) + rn() * .12) * (rn() < .3 ? .55 + rn() * .35 : 1), p = [crown[0] + Math.cos(a) * q * size[0] * k, crown[1] + y * size[1] * k, crown[2] + Math.sin(a) * q * size[2] * k]; let bd = 1e9, bn = nodes[0]; for (const n of nodes) { const d = (n[0] - p[0]) ** 2 + (n[1] - p[1]) ** 2 + (n[2] - p[2]) ** 2; if (d < bd) { bd = d; bn = n; } } if (i % 3 === 0) wood.rod(seg(bn, p, 2, .05), r * .06, r * .025, '#ffffff', '#ffffff', 4); const d = p.map((x, j) => x - crown[j]), L = Math.hypot(...d) || 1; d[0] /= L; d[1] = d[1] / L - .15; d[2] /= L; tips.push({ p, d }); const lit = .5 + .5 * Math.max(-1, Math.min(1, y * .8 + k - .8));
    for (let j = 0; j < per; j++) { const s = leaf * (.7 + rn() * .6), o = leaf * 2.6, pp = p.map(x => x + (rn() - .5) * o), dd = [d[0] + (rn() - .5) * 1.7, d[1] + (rn() - .5) * 1.5 - .1, d[2] + (rn() - .5) * 1.7], h = rn(); const A = G.lin(c[0]), B = G.lin(c[1]), w = Math.min(1, lit * .55 + h * .5); leaves.push({ m: along(pp, dd, rn() * TAU, s), c: A.map((x, n) => (x + (B[n] - x) * w) * (.85 + h * .3)) }); } }
  return { wood: wood.done(), leaves, tips };
}
export { V, TAU };
