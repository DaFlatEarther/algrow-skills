// world.js - a built set, ready for the camera: helpers for the builders (G), still pieces joined by material, the sky.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { mat, fig, skin, flat, patch, lin, tex, file } from './mats.js';
import { U } from './light.js';
const rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const h3 = (x, y, z) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(z, 1440662683) | 0; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; }, sm = f => f * f * (3 - 2 * f), mx = (a, b, k) => a + (b - a) * k;
const noise = (x, y = 0, z = 0) => { const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), u = sm(x - i), v = sm(y - j), w = sm(z - k), q = c => mx(mx(h3(i, j, c), h3(i + 1, j, c), u), mx(h3(i, j + 1, c), h3(i + 1, j + 1, c), u), v); return mx(q(k), q(k + 1), w) * 2 - 1; };
const fbm = (x, y = 0, z = 0, n = 4) => { let s = 0, a = .5; for (let i = 0; i < n; i++) { s += noise(x, y, z) * a; x = x * 2.03 + 7.1; y = y * 2.03 + 3.7; z = z * 2.03 + 1.3; a *= .5; } return s; };
export const G = {
  THREE, rnd, noise, fbm, U, mat, fig, skin, flat, lin, tex, file, patch, merge: mergeGeometries, weld: mergeVertices,
  mesh: (geo, m, p, r) => { const q = new THREE.Mesh(geo, m); if (p) q.position.set(...p); if (r) q.rotation.set(...r); return q; },
  // r = rounded edge (always give one: edges that catch light make it look real). Stands on y
  box: (w, h, d, r, m, [x, y, z] = [0, 0, 0], ry = 0) => { const q = new THREE.Mesh(r ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)) : new THREE.BoxGeometry(w, h, d), m); q.position.set(x, y + h / 2, z); q.rotation.y = ry; return q; },
  cyl: (r0, r1, h, m, [x, y, z] = [0, 0, 0], seg = 32) => { const q = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, h, seg), m); q.position.set(x, y + h / 2, z); return q; },
  plane: (w, h, m, p, r) => G.mesh(new THREE.PlaneGeometry(w, h), m, p, r),
  lathe: (pts, m, p, seg = 40) => G.mesh(new THREE.LatheGeometry(pts.map(q => new THREE.Vector2(...q)), seg), m, p),
  tube: (pts, r, m, { seg = 0, around = 10, closed = false } = {}) => G.mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(...p)), closed), seg || pts.length * 8, r, around, closed), m),
  // many of the same: list of { p, r, s, c }  (place, turn, size, colour)
  many: (geo, m, list) => { const q = new THREE.InstancedMesh(geo, m, list.length), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler(), C = new THREE.Color(); list.forEach((o, i) => { E.set(...(o.r || [0, 0, 0])); Q.setFromEuler(E); const s = o.s ?? 1; M.compose(new THREE.Vector3(...o.p), Q, Array.isArray(s) ? new THREE.Vector3(...s) : new THREE.Vector3(s, s, s)); q.setMatrixAt(i, M); if (o.c) q.setColorAt(i, C.setRGB(...lin(o.c))); }); q.instanceMatrix.needsUpdate = true; q.computeBoundingSphere(); return q; },
  paint: (w, h, fn, { repeat, aniso = 8, data = false } = {}) => { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d', { willReadFrequently: false }), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = data ? THREE.NoColorSpace : THREE.SRGBColorSpace; t.anisotropy = aniso; if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); } return t; },
  // a height picture (canvas, white = high) -> a normal map
  bumps: (src, k = 2) => { const c = src.isTexture ? src.image : src, w = c.width, h = c.height, x = c.getContext('2d').getImageData(0, 0, w, h).data, o = document.createElement('canvas'); o.width = w; o.height = h; const q = o.getContext('2d'), I = q.createImageData(w, h), at = (i, j) => x[(((j + h) % h) * w + (i + w) % w) * 4] / 255; for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const dx = (at(i - 1, j) - at(i + 1, j)) * k, dy = (at(i, j + 1) - at(i, j - 1)) * k, L = Math.hypot(dx, dy, 1), n = (j * w + i) * 4; I.data[n] = (dx / L * .5 + .5) * 255; I.data[n + 1] = (dy / L * .5 + .5) * 255; I.data[n + 2] = (1 / L * .5 + .5) * 255; I.data[n + 3] = 255; } q.putImageData(I, 0, 0); const t = new THREE.CanvasTexture(o); t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; if (src.isTexture) { t.wrapS = src.wrapS; t.wrapT = src.wrapT; t.repeat.copy(src.repeat); t.offset.copy(src.offset); } return t; },
};

export function prepare(root) {
  root.traverse(m => { if (!(m.isMesh || m.isPoints || m.isLine || m.isSprite) || m.userData.ready) return; m.userData.ready = true; const M = m.material; if (Array.isArray(M)) throw new Error('one material per mesh, please'); if (!M.userData.blox) { if (M.isMeshStandardMaterial || M.isMeshLambertMaterial || M.isMeshPhongMaterial) console.log(`blox: ${M.type} is a material of raw three.js, use G.mat (${m.name || root.name || 'a mesh'})`); patch(M); } m.userData.cast = !(M.userData.noShadow || m.userData.noShadow); if (m.isSkinnedMesh || m.isPoints) m.frustumCulled = false; }); return root;
}
// ---------- everything that never moves becomes one mesh per material; plain colours are baked into the points, so 60 colours are one mesh too
const baked = new Map();
function bake(m) { const o = m.userData.o; if (!o || o.map || o.vertexColors || o.uni || o.fresh || o.see || (o.alpha ?? 1) < 1 || o.glow || o.sheen) return null; const { color, ...r } = o, k = JSON.stringify(r, (a, v) => v && v.isTexture ? v.uuid : v); if (!baked.has(k)) baked.set(k, mat({ ...r, color: '#ffffff', vertexColors: true })); return baked.get(k); }
function join(group, keep) {
  group.updateMatrixWorld(true); const inv = group.matrixWorld.clone().invert(), B = new Map(), gone = [];
  const walk = o => {
    if (keep.has(o) || o.userData.move) return;
    if (o.isMesh && !o.isInstancedMesh && !o.isSkinnedMesh && o.visible && !Array.isArray(o.material) && !o.material.transparent && !o.renderOrder && !Object.keys(o.geometry.morphAttributes).length) {
      const bk = bake(o.material), mt = bk || o.material, u = o.userData, mo = mt.userData.o; let g = o.geometry.clone(); if (!g.index) g.setIndex([...Array(g.attributes.position.count).keys()]); g.userData = {}; g.morphAttributes = {}; g.clearGroups();
      const uv = !!(mt.map || mt.normalMap || mt.emissiveMap || !mo || mo.frag || mo.vert || mo.vertW), n = g.attributes.position.count; if (!g.attributes.normal) g.computeVertexNormals(); if (!uv) g.deleteAttribute('uv'); else if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * 2), 2)); for (const k of ['uv1', 'uv2', 'tangent']) if (g.attributes[k]) g.deleteAttribute(k);
      if (bk) { const c = lin(o.material.userData.o.color ?? '#fff'), C = new Float32Array(n * 3); for (let i = 0; i < n; i++) { C[i * 3] = c[0]; C[i * 3 + 1] = c[1]; C[i * 3 + 2] = c[2]; } g.setAttribute('color', new THREE.BufferAttribute(C, 3)); } else if (!mt.vertexColors) g.deleteAttribute('color'); else if (!g.attributes.color) g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(1), 3));
      const m = inv.clone().multiply(o.matrixWorld); g.applyMatrix4(m); if (m.determinant() < 0) { const I = g.index.array; for (let i = 0; i < I.length; i += 3) { const a = I[i]; I[i] = I[i + 1]; I[i + 1] = a; } }
      const cell = mt.userData.noShadow || !u.cell ? '' : u.cell, id = [mt.uuid, !!u.noShadow, cell, Object.keys(g.attributes).sort().map(k => k + g.attributes[k].itemSize + g.attributes[k].array.constructor.name + g.attributes[k].normalized).join()].join('|'); if (!B.has(id)) B.set(id, { mt, u: { ...u }, geos: [] }); B.get(id).geos.push(g); gone.push(o);
    }
    [...o.children].forEach(walk);
  };
  walk(group); gone.forEach(o => { if (o.children.length) { const e = new THREE.Group(); e.position.copy(o.position); e.quaternion.copy(o.quaternion); e.scale.copy(o.scale); [...o.children].forEach(c => e.add(c)); o.parent.add(e); } o.parent.remove(o); });
  for (const b of B.values()) { const g = b.geos.length > 1 ? mergeGeometries(b.geos) : b.geos[0]; if (!g) { console.log('blox: could not join', b.mt.name); continue; } const m = new THREE.Mesh(g, b.mt); m.userData = { ...b.u, joined: true }; group.add(m); } return B.size;
}

export const deep = (a, b) => { if (!b) return a; const r = { ...a }; for (const k in b) { const v = b[k], w = r[k]; r[k] = v && typeof v === 'object' && !Array.isArray(v) && w && typeof w === 'object' && !Array.isArray(w) ? deep(w, v) : v; } return r; };
// a look: all numbers of light, air and grade. Light power: 1 = a white thing in full light is just white (before expo)
export const DAY = {
  sun: { dir: [.55, .75, .45], color: '#fff1dc', power: 2.3, size: 1.2 },          // size: degrees; bigger = softer shadows
  sky: { top: '#2f6fd0', mid: '#7fb2ec', low: '#dcebf7', ground: '#8f8a80', power: 1, light: 1, glow: '#fff0d0', glowK: .5, disc: 1, stars: 0, moon: 0, clouds: { k: 0, cover: .5, size: 1, color: '#ffffff', shade: '#9fb0cc', speed: .01 } },
  fill: { up: '#000000', down: '#6b6459', k: .35 }, lamps: [], kick: { dir: null, color: '#ffffff', power: 0 }, gi: { r: 2.5, k: 1, bounce: 1 },          // window: { c, r } in a room: only the sun that comes through this hole is sent round
  air: { density: 0, color: '#b9d2ea', height: 60, base: 0, glow: 0, sun: 0, lamps: 0, max: 400 }, mirror: 1, spec: 1, env: null, wet: 0,
  expo: 1, tone: 'film', bloom: .06, bloomFrom: 1, sat: 1.06, contrast: .06, warm: 0, tint: '#ffffff', lift: '#000000', vig: .16, grain: .012, bounds: null, near: null,
};

// ---------- the sky: one shader for the picture, the same colours in numbers for the light
const SKY_F = `varying vec3 vD; uniform vec3 uTop, uMid, uLow, uGro, uGlo, uCol, uSha, uDir; uniform float uPow, uGK, uDisc, uStar, uMoon, uCK, uCov, uCS, uSp, uT;
float h2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7)))*43758.5453); } float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h2(i), h2(i+vec2(1,0)), f.x), mix(h2(i+vec2(0,1)), h2(i+vec2(1,1)), f.x), f.y); } float fb(vec2 p){ float s = 0., a = .5; for(int i = 0; i < 6; i++){ s += n2(p)*a; p = p*2.03 + 17.3; a *= .5; } return s; }
void main(){ vec3 d = normalize(vD); float y = d.y; vec3 c = y > 0. ? mix(mix(uLow, uMid, smoothstep(0., .22, y)), uTop, smoothstep(.12, .75, y)) : mix(uLow, uGro, smoothstep(0., .08, -y)); float q = max(dot(d, uDir), 0.); c += uGlo*uGK*(pow(q, 6.)*.18 + pow(q, 40.)*.35 + pow(q, 400.)*.8)*smoothstep(-.12, .05, y);
  if(uStar > 0. && y > 0.){ vec3 a = abs(d); vec2 p = (a.x > a.y && a.x > a.z ? d.yz/a.x : a.y > a.z ? d.xz/a.y : d.xy/a.z)*150.; vec2 i = floor(p), f = fract(p) - .5; float h = h2(i + (a.x > a.y && a.x > a.z ? 0. : a.y > a.z ? 71. : 137.)); vec2 o = vec2(h2(i + 3.) - .5, h2(i + 9.) - .5)*.6; float r = length(f - o); float s = step(.90, h)*smoothstep(.09 + .05*fract(h*91.), .0, r)*(.4 + 1.6*fract(h*57.)*fract(h*57.)); c += vec3(.85, .92, 1.)*s*uStar*smoothstep(.02, .3, y)*(.75 + .25*sin(uT*2.5 + h*90.)); }
  float disc = smoothstep(cos(uMoon > 0. ? .024 : .02), cos(uMoon > 0. ? .021 : .012), dot(d, uDir)); float cl = 0.;
  if(uCK > 0. && y > .004){ vec2 p = d.xz/(y + .12)*uCS + uT*uSp; float n = fb(p*1.4 + fb(p*.7)*.8), m = fb((d.xz/(y + .12) + uDir.xz*.12)*uCS*1.4 + uT*uSp*1.4 + fb(p*.7)*.8); cl = smoothstep(1. - uCov, 1. - uCov + .22, n)*uCK*smoothstep(.004, .10, y); float li = clamp(.62 + (n - m)*3.2, 0., 1.); vec3 cc = mix(uSha, uCol, li) + uGlo*uGK*pow(q, 10.)*.7*(1. - cl*.5); c = mix(c, cc, cl); }
  if(uMoon > 0.) c += disc*(1. - cl*.85)*uMoon*vec3(.95, .97, 1.)*(.72 + .28*n2(d.xy*90.)); else c += disc*(1. - cl)*uGlo*uDisc*14.;
  gl_FragColor = vec4(c*uPow, 1.); }`;
const SV = 'varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix*mat4(mat3(viewMatrix))*vec4(position, 1.); gl_Position = p.xyww; }';
const L3 = c => new THREE.Vector3(...lin(c));
export class Sky {
  constructor() { const u = this.u = {}; for (const k of ['uTop', 'uMid', 'uLow', 'uGro', 'uGlo', 'uCol', 'uSha', 'uDir']) u[k] = { value: new THREE.Vector3() }; for (const k of ['uPow', 'uGK', 'uDisc', 'uStar', 'uMoon', 'uCK', 'uCov', 'uCS', 'uSp']) u[k] = { value: 0 }; u.uT = U.uT; this.mesh = new THREE.Mesh(new THREE.SphereGeometry(10, 48, 32), patch(new THREE.ShaderMaterial({ vertexShader: SV, fragmentShader: SKY_F, uniforms: u, side: THREE.BackSide, depthWrite: false }))); this.mesh.frustumCulled = false; this.mesh.renderOrder = -10; this.mesh.userData.ready = true; }
  use(L) { const s = L.sky, u = this.u, c = s.clouds; u.uTop.value.copy(L3(s.top)); u.uMid.value.copy(L3(s.mid)); u.uLow.value.copy(L3(s.low)); u.uGro.value.copy(L3(s.ground)); u.uGlo.value.copy(L3(s.glow)); u.uCol.value.copy(L3(c.color)); u.uSha.value.copy(L3(c.shade)); u.uDir.value.set(...(s.dir || L.sun.dir)).normalize(); u.uPow.value = s.power; u.uGK.value = s.glowK; u.uDisc.value = s.disc; u.uStar.value = s.stars; u.uMoon.value = s.moon; u.uCK.value = c.k; u.uCov.value = c.cover; u.uCS.value = c.size; u.uSp.value = c.speed; this.c = [s.low, s.mid, s.top].map(lin); this.p = s.power * s.light; const cl = lin(c.color); this.cl = cl.map((x, i) => (x + lin(c.shade)[i]) / 2); this.ck = c.k * c.cover; }
  at(y) { const st = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); }, [l, m, t] = this.c, a = st(0, .22, y), b = st(.12, .75, y); return l.map((x, i) => mx(mx(mx(x, m[i], a), t[i], b), this.cl[i], this.ck * .8) * this.p); }
}

export class World {
  constructor(mod, opts = {}) {
    const S = this.set = mod.build(G, opts); this.scene = new THREE.Scene(); this.scene.matrixWorldAutoUpdate = false; this.scene.add(S.group); const parts = this.parts = S.parts || {}, keep = new Set(Object.values(parts)); this.rest = new Map();
    S.group.traverse(q => { if (keep.has(q) || q.userData.move) this.rest.set(q, { p: q.position.clone(), q: q.quaternion.clone(), s: q.scale.clone(), v: q.visible }); }); this.draws = opts.raw ? 0 : join(S.group, keep); prepare(S.group); this.cams = S.cams || {}; this.places = S.places || {}; this.bounds = S.bounds || { c: [0, 2, 0], r: 20 }; this.sky = new Sky(); if (S.sky !== false) this.scene.add(this.sky.mesh);
  }
  reset() { this.rest.forEach((r, o) => { o.position.copy(r.p); o.quaternion.copy(r.q); o.scale.copy(r.s); o.visible = r.v; }); }
  use(L) { this.look = L; this.sky.use(L); }
}
// the places of everything that can be seen
export function sweep(o) {
  if (!o.visible) return; if (o.matrixAutoUpdate) o.updateMatrix(); if (o.parent) o.matrixWorld.multiplyMatrices(o.parent.matrixWorld, o.matrix); else o.matrixWorld.copy(o.matrix); o.matrixWorldNeedsUpdate = false;
  if (o.isSkinnedMesh) o.bindMode === 'detached' ? o.bindMatrixInverse.copy(o.bindMatrix).invert() : o.bindMatrixInverse.copy(o.matrixWorld).invert(); const k = o.children; for (let i = 0; i < k.length; i++) sweep(k[i]);
}
