// world.js - a built set, ready for the camera: helpers for the builders (G), pieces joined by material, outlines, the sun and its two shadow pictures.
import { enlist } from './lod.js';
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { cel, fig, flat, hullOf, depthOf, patch, rgb, U } from './mats.js';
import { brushSky, useSky } from './sky.js';
const rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const h3 = (x, y, z) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(z, 1440662683) | 0; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; }, sm = f => f * f * (3 - 2 * f), mx = (a, b, k) => a + (b - a) * k;
const noise = (x, y = 0, z = 0) => { const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), u = sm(x - i), v = sm(y - j), w = sm(z - k), q = c => mx(mx(h3(i, j, c), h3(i + 1, j, c), u), mx(h3(i, j + 1, c), h3(i + 1, j + 1, c), u), v); return mx(q(k), q(k + 1), w) * 2 - 1; };
export const G = {
  THREE, rnd, noise, U, cel, fig, flat, rgb, ink: fig, brushSky,
  mesh: (geo, mat, p, r) => { const m = new THREE.Mesh(geo, mat); if (p) m.position.set(...p); if (r) m.rotation.set(...r); return m; },
  box: (w, h, d, r, mat, [x, y, z] = [0, 0, 0]) => { const m = new THREE.Mesh(r ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)) : new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y + h / 2, z); return m; },
  cyl: (r0, r1, h, mat, [x, y, z] = [0, 0, 0], seg = 32) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, h, seg), mat); m.position.set(x, y + h / 2, z); return m; },      // r0 below, r1 above
  plane: (w, h, mat, p, r) => G.mesh(new THREE.PlaneGeometry(w, h), mat, p, r),
  lathe: (pts, mat, p, seg = 40) => G.mesh(new THREE.LatheGeometry(pts.map(q => new THREE.Vector2(...q)), seg), mat, p),
  paint: (w, h, fn, { repeat, aniso = 8 } = {}) => { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso; if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); } return t; },
};

// ---------- normals averaged over all points that share a place: the outline has no gaps at hard corners
export function smooth(g) {
  if (g.attributes.nS || g.userData.smooth) return g; if (!g.attributes.normal) g.computeVertexNormals(); const P = g.attributes.position, N = g.attributes.normal, I = g.index, n = P.count, M = new Map(), id = new Int32Array(n); g.computeBoundingBox(); const e = Math.max(1e-6, g.boundingBox.min.distanceTo(g.boundingBox.max) * 1e-5);
  let c = 0; for (let i = 0; i < n; i++) { const k = `${Math.round(P.getX(i) / e)},${Math.round(P.getY(i) / e)},${Math.round(P.getZ(i) / e)}`; let j = M.get(k); if (j === undefined) M.set(k, j = c++); id[i] = j; }
  if (c === n) { g.userData.smooth = true; return g; }                                         // every point is shared already: its own normal is the smooth one
  const S = new Float32Array(c * 3), a = new THREE.Vector3(), b = new THREE.Vector3(), d = new THREE.Vector3(), x = new THREE.Vector3(), y = new THREE.Vector3(), f = new THREE.Vector3(), m = I ? I.count : n, at = i => I ? I.getX(i) : i;
  for (let i = 0; i < m; i += 3) { const q = [at(i), at(i + 1), at(i + 2)], p = [a, b, d]; q.forEach((v, j) => p[j].fromBufferAttribute(P, v)); f.crossVectors(x.subVectors(b, a), y.subVectors(d, a)); if (f.lengthSq() < 1e-20) continue; f.normalize(); for (let j = 0; j < 3; j++) { x.subVectors(p[(j + 1) % 3], p[j]).normalize(); y.subVectors(p[(j + 2) % 3], p[j]).normalize(); const w = Math.acos(Math.min(1, Math.max(-1, x.dot(y)))), t = id[q[j]] * 3; S[t] += f.x * w; S[t + 1] += f.y * w; S[t + 2] += f.z * w; } }
  const O = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const t = id[i] * 3, L = Math.hypot(S[t], S[t + 1], S[t + 2]); if (L > 1e-4) { O[i * 3] = S[t] / L; O[i * 3 + 1] = S[t + 1] / L; O[i * 3 + 2] = S[t + 2] / L; } else { O[i * 3] = N.getX(i); O[i * 3 + 1] = N.getY(i); O[i * 3 + 2] = N.getZ(i); } }
  g.setAttribute('nS', new THREE.BufferAttribute(O, 3)); return g;
}
let piece = 1;
const number = (g, n = piece++) => { if (!g.attributes.gid) g.setAttribute('gid', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(n), 1)); return g; };
// every mesh of a set or a thing: numbers for the thin lines, outline, shadow, second output for foreign materials
export function prepare(root, head = 1) {               // head: width of this figure's head beside the hero's (.415 m): the ink line goes with it
  const all = []; root.traverse(m => { if ((m.isMesh || m.isPoints || m.isLine || m.isSprite) && !m.userData.hull && !m.userData.ready) all.push(m); });
  for (const m of all) {
    m.userData.ready = true; const M = m.material; if (Array.isArray(M)) throw new Error('one material per mesh, please (a list of materials was given)'); const u = m.userData; if (!M.userData.cel) { if (M.isMeshStandardMaterial || M.isMeshLambertMaterial || M.isMeshPhongMaterial || M.isMeshToonMaterial) console.log(`cel: ${M.type} is a material of raw three.js, use G.cel or G.fig (${m.name || root.name || 'a mesh'})`); patch(M); }
    const q = M.userData, plain = !q.kind || q.kind === 'flat'; if (m.isMesh) { m.castShadow = !(u.noShadow || u.noCast || (q.kind ? q.noShadow : true)) || !!u.cast; m.receiveShadow = !(u.noReceive || q.noReceive); if (m.isSkinnedMesh) m.frustumCulled = false; }
    if (!m.isMesh || plain) continue; if (!m.geometry.attributes.normal) m.geometry.computeVertexNormals(); u.gid != null ? number(m.geometry, u.gid) : number(m.geometry); const dm = depthOf(M); if (dm) m.customDepthMaterial = dm;
    if (u.noLine) { m.material = M.userData.quiet || (M.userData.quiet = quiet(M)); } const line = u.noLine || u.noOutline ? 0 : (u.line ?? 1) * (q.line || 0); if (line > 0) addHull(m, line, head); enlist(m, m.userData.hullMesh, !!root.userData.few);
  } return root;
}
const quiet = m => { const c = (m.userData.kind === 'fig' ? fig : cel)({ ...m.userData.o, inner: 0, line: 0, rim: 0, quiet: true, fresh: !!m.userData.o.uni }); return c; };
export const BIG = [];                                  // a camera inside a big thing looks out through its front faces; its hull would shut the view, so it goes away then
const bc = new THREE.Vector3(); export const peek = eye => { for (const o of BIG) { const q = o.geometry.boundingSphere, e = o.matrixWorld.elements; bc.copy(q.center).applyMatrix4(o.matrixWorld); o.visible = bc.distanceTo(eye) > q.radius * .93 * Math.hypot(e[0], e[1], e[2]); } };
function addHull(m, line, head = 1) {
  smooth(m.geometry); let rad = 1e4; if (!m.isSkinnedMesh && !m.userData.joined && !m.material.userData.o?.vertW) { if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere(); const x = m.geometry.boundingSphere.radius; if (x > 0 && x < 1e3) rad = +Math.pow(2, Math.round(Math.log2(x) * 3) / 3).toPrecision(3); }
  const h = hullOf(m.material, line, !!m.geometry.attributes.lineK, rad, head); let o; if (m.isSkinnedMesh) { o = new THREE.SkinnedMesh(m.geometry, h); o.bindMode = m.bindMode; o.bind(m.skeleton, m.bindMatrix); } else if (m.isInstancedMesh) { o = new THREE.InstancedMesh(m.geometry, h, 1); o.instanceMatrix = m.instanceMatrix; Object.defineProperty(o, 'count', { get: () => m.count, set: () => { } }); o.frustumCulled = false; } else { o = new THREE.Mesh(m.geometry, h); o.frustumCulled = m.frustumCulled; }
  if (m.morphTargetInfluences) { o.morphTargetInfluences = m.morphTargetInfluences; o.morphTargetDictionary = m.morphTargetDictionary; } o.userData = { hull: true, ready: true }; o.castShadow = o.receiveShadow = false; o.raycast = () => { }; if (m.isSkinnedMesh) o.frustumCulled = false; m.userData.hullMesh = o; m.add(o); if (rad < 1e4 && rad > .4) BIG.push(o);
}

// ---------- everything that never moves becomes one mesh per material; plain colours are baked into the points, so 60 colours are one mesh too
const baked = new Map();
function bake(m) { const q = m.userData; if (!q.kind || q.kind === 'flat') return null; const o = q.o; if (o.map || o.mapShade || o.vertexColors || o.shadeColors || o.uni || o.fresh || o.vert || o.vertW || o.frag || o.pars || o.transparent || (o.alpha ?? 1) < 1) return null; const { color, shade, ...r } = o, k = q.kind + JSON.stringify(r); if (!baked.has(k)) baked.set(k, (q.kind === 'fig' ? fig : cel)({ ...r, color: '#ffffff', vertexColors: true, shadeColors: true })); return baked.get(k); }
function join(group, keep) {
  group.updateMatrixWorld(true); const inv = group.matrixWorld.clone().invert(), B = new Map(), gone = [];
  const walk = o => {
    if (keep.has(o) || o.userData.move) return;
    if (o.isMesh && !o.isInstancedMesh && !o.isSkinnedMesh && o.visible && !Array.isArray(o.material) && !o.material.transparent && !o.renderOrder && !o.customDepthMaterial && !Object.keys(o.geometry.morphAttributes).length) {
      const bk = bake(o.material), mat = bk || o.material, u = o.userData, mo = mat.userData.o; let g = o.geometry.index ? o.geometry.clone() : (() => { const q = o.geometry.clone(); q.setIndex([...Array(q.attributes.position.count).keys()]); return q; })(); g.userData = {}; g.morphAttributes = {}; g.clearGroups();
      const tex = !!(mat.map || (mat.isShaderMaterial && !mat.userData.kind) || (mo && (mo.map || mo.frag || mo.vert || mo.vertW))), n = g.attributes.position.count; if (!g.attributes.normal) g.computeVertexNormals(); if (!tex) g.deleteAttribute('uv'); else if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * 2), 2)); for (const k of ['uv1', 'uv2', 'tangent']) if (g.attributes[k]) g.deleteAttribute(k);
      if (!mat.vertexColors && mat.userData.kind) g.deleteAttribute('color'); if (bk) { const c = new THREE.Color(o.material.userData.o.color ?? '#fff'), s = o.material.userData.o.shade, d = s ? new THREE.Color(s) : null, C = new Float32Array(n * 3), D = new Float32Array(n * 3); for (let i = 0; i < n; i++) { C[i * 3] = c.r; C[i * 3 + 1] = c.g; C[i * 3 + 2] = c.b; D[i * 3] = d ? d.r : -1; D[i * 3 + 1] = d ? d.g : -1; D[i * 3 + 2] = d ? d.b : -1; } g.setAttribute('color', new THREE.BufferAttribute(C, 3)); g.setAttribute('shade', new THREE.BufferAttribute(D, 3)); }
      else if (mat.vertexColors && !g.attributes.color) g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(1), 3));
      if (mat.userData.kind) u.gid != null ? number(g, u.gid) : number(g); if (mat.userData.line > 0 && !u.noLine) { smooth(g); if (!g.attributes.nS) g.setAttribute('nS', g.attributes.normal.clone()); g.userData = { smooth: true }; }
      const m = inv.clone().multiply(o.matrixWorld), nm = new THREE.Matrix3().getNormalMatrix(m); g.applyMatrix4(m); if (g.attributes.nS) g.attributes.nS.applyNormalMatrix(nm); if (m.determinant() < 0) { const I = g.index.array; for (let i = 0; i < I.length; i += 3) { const a = I[i]; I[i] = I[i + 1]; I[i + 1] = a; } }
      const id = [mat.uuid, !!(u.noShadow || u.noCast), !!u.noReceive, !!u.noLine, u.line ?? 1, Object.keys(g.attributes).sort().map(k => k + g.attributes[k].itemSize + g.attributes[k].array.constructor.name + g.attributes[k].normalized).join()].join('|'); if (!B.has(id)) B.set(id, { mat, u: { ...u }, geos: [] }); B.get(id).geos.push(g); gone.push(o);
    }
    [...o.children].forEach(walk);
  };
  walk(group); gone.forEach(o => { if (o.children.length) { const e = new THREE.Group(); e.position.copy(o.position); e.quaternion.copy(o.quaternion); e.scale.copy(o.scale); [...o.children].forEach(c => e.add(c)); o.parent.add(e); } o.parent.remove(o); });
  for (const b of B.values()) { const g = b.geos.length > 1 ? mergeGeometries(b.geos) : b.geos[0]; if (!g) { console.log('cel: could not join', b.mat.name || b.mat.type); continue; } if (g.attributes.nS) g.userData.smooth = true; const m = new THREE.Mesh(g, b.mat); m.userData = b.u; m.userData.joined = true; group.add(m); } return B.size;
}

export const deep = (a, b) => { if (!b) return a; const r = { ...a }; for (const k in b) { const v = b[k], w = r[k]; r[k] = v && typeof v === 'object' && !Array.isArray(v) && w && typeof w === 'object' && !Array.isArray(w) ? deep(w, v) : v; } return r; };
// the light every place starts from: grey, one hard shadow. The channel's light is written into look.json, `day: { shade, rim, rimW, bg, haze, .. }`, and laid over this; a set's own `looks` come on top
export const DAY = deep({ sun: { dir: [.55, .75, .45], color: '#ffffff' }, shade: '#a0a0a0', rim: '#f4f4f4', rimK: 1, rimW: 1, wet: 1, wetColor: '#a0a0a0', bg: '#c0c0c0', haze: { color: '#d8d8d8', from: 20, to: 900, max: 0 }, dapple: { k: 0, size: 9, speed: .6 }, rays: { k: 0, at: [1500, -200], color: '#fff6d8', n: 7 }, bloom: .2, sat: 1, contrast: 0, warm: 0, vig: .08, expo: 1, lines: 1, ink: { k: 0, dark: true, at: [960, 540], rays: 1, seed: 1, star: 1 }, dim: { k: 0, color: '#2a1830', people: .35 }, print: { k: 0, a: '#1c2347', b: '#ef5a3c', paper: '#f3e4c6', cell: 12, angle: .5, off: [4, -3], frame: 0, seed: 1 } }, ((globalThis.TOON || {}).look || {}).day);
// the two-colour picture of a hit: ground, wedges, rays, people, cream
export const INK = { true: ['#1c1f2e', '#2a2f48', '#f2e4c8', '#0b0f16', '#f2e4c8'], false: ['#d5c7af', '#dfd4bd', '#2a2e45', '#2a2e45', '#f0e7cf'] };

const NEAR = 2048, FAR = 4096;
export class World {
  constructor(mod, opts = {}) {
    const S = this.set = mod.build(G, opts); this.scene = new THREE.Scene(); this.scene.add(S.group); const parts = this.parts = S.parts || {}, keep = new Set(Object.values(parts)); this.rest = new Map();
    S.group.traverse(q => { if (keep.has(q) || q.userData.move) this.rest.set(q, { p: q.position.clone(), q: q.quaternion.clone(), s: q.scale.clone(), v: q.visible }); }); this.draws = opts.raw ? 0 : join(S.group, keep); prepare(S.group); this.cams = S.cams || {}; this.places = S.places || {}; this.bounds = S.bounds || { c: [0, 2, 0], r: 20 };
    this.near = new THREE.DirectionalLight(0xffffff, 1); this.far = new THREE.DirectionalLight(0xffffff, 1); for (const [l, n] of [[this.near, NEAR], [this.far, FAR]]) { l.castShadow = true; l.shadow.mapSize.set(n, n); l.shadow.bias = 0; l.shadow.normalBias = 0; l.shadow.autoUpdate = false; this.scene.add(l, l.target); }
  }
  reset() { this.rest.forEach((r, o) => { o.position.copy(r.p); o.quaternion.copy(r.q); o.scale.copy(r.s); o.visible = r.v; }); }
  // the numbers of a look -> the shared uniforms
  use(L) {
    this.look = L; const set = (u, c) => u.value.set(...rgb(c)); this.scene.background = null; this.bg = rgb(L.bg); this.dir = new THREE.Vector3(...L.sun.dir).normalize(); U.uSun.value.copy(this.dir); set(U.uSunC, L.sun.color); const lav = rgb(L.shade), ref = rgb(DAY.shade); U.uLav.value.set(...lav); U.uLavT.value.set(...lav.map((x, i) => x / ref[i])); set(U.uHaze, L.haze.color); U.uWetK.value = L.wet; if (L.sky) { if (!this.sky) { let has = null; this.scene.traverse(q => { if (q.renderOrder === -20 && q.isMesh) has = q; }); if (!has) { has = brushSky(); prepare(has); this.scene.add(has); } this.sky = has; } useSky(L.sky, U.uT.value); } U.uHz.value.set(L.haze.from, L.haze.to, L.haze.max);
    const I = INK[L.ink.dark !== false]; U.uDap.value.set(L.dapple.k, L.dapple.size, L.dapple.speed, 0); U.uInk.value = L.ink.k; set(U.uInkA, I[4]); set(U.uInkB, I[3]); set(U.uDim, L.dim.color); U.uDimK.value.set(L.dim.k, L.dim.people); U.uLW.value = L.lines;
  }
  // two shadow pictures: a small sharp one round the focus, a big one for the set. Moved by a part of a point for every sub-picture, so their edges come out smooth
  sun(cam, focus, s, i) {
    const b = this.look.bounds || this.bounds, D = this.dir, e = cam.matrixWorld.elements, f = Math.min(focus, 60), h = Math.tan(cam.fov * Math.PI / 360) * f, r1 = Math.max(.35, Math.min(b.r, h * 2.3)), c1 = [0, 1, 2].map(j => e[12 + j] - e[8 + j] * f), x = new THREE.Vector3(0, 1, 0).cross(D); if (x.lengthSq() < 1e-4) x.set(1, 0, 0); x.normalize(); const y = new THREE.Vector3().crossVectors(D, x);
    const put = (l, c, r, n, back) => { const t = 2 * r / n, C = l.shadow.camera, jx = s.jx * t, jy = s.jy * t; l.target.position.set(...c).addScaledVector(x, jx).addScaledVector(y, jy); l.position.copy(l.target.position).addScaledVector(D, back); if (C.right !== r || C.far !== back * 2) { C.left = C.bottom = -r; C.right = C.top = r; C.near = .01; C.far = back * 2; C.updateProjectionMatrix(); } l.shadow.needsUpdate = true; l.updateMatrixWorld(); l.target.updateMatrixWorld(); return t; };
    U.uTex.value.x = put(this.near, c1, r1, NEAR, Math.max(b.r * 2, r1 * 2)); U.uNear.value.set(...c1, r1 * .97); if (i % 4 === 0) { U.uTex.value.y = put(this.far, b.c, b.r, FAR, b.r * 2.2); U.uFar.value.set(...b.c, b.r * .985); }
  }
}
