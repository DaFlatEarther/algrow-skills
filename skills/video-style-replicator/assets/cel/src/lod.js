// lod.js - speed: figures far away get fewer triangles, what is out of the picture is not drawn, what is hidden is not calculated
import * as THREE from 'three';
const DIR = (x, y, z) => { const a = Math.abs(x), b = Math.abs(y), c = Math.abs(z); return a >= b && a >= c ? (x > 0 ? 0 : 1) : b >= c ? (y > 0 ? 2 : 3) : (z > 0 ? 4 : 5); };
// points in one small box that look the same way and have the same colour and piece number become one point (one of them, with its own weights and normal). The surface stays closed
function reduce(g, cell) {
  const P = g.attributes.position, N = g.attributes.normal, C = g.attributes.color, I = g.attributes.gid, n = P.count, rep = new Uint32Array(n), M = new Map(), gd = new Map();
  for (let i = 0; i < n; i++) {
    let k = ((Math.floor(P.getX(i) / cell) + 1024) * 2048 + Math.floor(P.getY(i) / cell) + 1024) * 2048 + Math.floor(P.getZ(i) / cell) + 1024; k = k * 6 + DIR(N.getX(i), N.getY(i), N.getZ(i));
    let c = 0; if (C) c = (Math.round(C.getX(i) * 7) * 64 + Math.round(C.getY(i) * 7) * 8 + Math.round(C.getZ(i) * 7)); if (I) { const q = I.getX(i); let j = gd.get(q); if (j === undefined) gd.set(q, j = gd.size); c = (c * 31 + j) % 1021; } k = k * 1024 + c;
    const r = M.get(k); if (r === undefined) { M.set(k, i); rep[i] = i; } else rep[i] = r;
  }
  const ix = g.index, m = ix ? ix.count : n, out = []; for (let i = 0; i < m; i += 3) { const a = rep[ix ? ix.getX(i) : i], b = rep[ix ? ix.getX(i + 1) : i + 1], c = rep[ix ? ix.getX(i + 2) : i + 2]; if (a !== b && b !== c && a !== c) out.push(a, b, c); }
  const q = new THREE.BufferGeometry(); for (const k in g.attributes) q.setAttribute(k, g.attributes[k]); for (const k in g.morphAttributes) q.morphAttributes[k] = g.morphAttributes[k]; q.morphTargetsRelative = g.morphTargetsRelative; q.setIndex(new THREE.BufferAttribute(n < 65536 ? new Uint16Array(out) : new Uint32Array(out), 1)); q.boundingSphere = g.boundingSphere; q.boundingBox = g.boundingBox; q.userData = g.userData; return q;
}
const tris = g => (g.index ? g.index.count : g.attributes.position.count) / 3, LV = new WeakMap();
const level = (g, cell) => { let L = LV.get(g); if (!L) LV.set(g, L = {}); return L[cell] || (L[cell] = tris(g) > 1500 ? reduce(g, cell) : g); };
const FIG = [], c = new THREE.Vector3(), m4 = new THREE.Matrix4();
// called once for every mesh of a figure or thing when it is made; h = its outline, few = may get fewer triangles (the crowd)
export function enlist(m, h, few) {
  if (m.isSkinnedMesh) { const b = m.skeleton.bones, hip = b.find(x => x.name === 'hips') || b[0], s = m.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1.55); m.frustumCulled = true; if (h) { h.boundingSphere = s; h.frustumCulled = true; } FIG.push({ m, h, hip, s, few, g: m.geometry }); }
  else if (m.isInstancedMesh && m.userData.move && !m.geometry.attributes.color && tris(m.geometry) > 4000 && !m.userData.fine) { if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere(); const g = level(m.geometry, m.geometry.boundingSphere.radius * .07); m.geometry = g; if (h) h.geometry = g; }
}
const shown = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
// once per picture: which figure is how large
export function levels(eye, fpx) {
  for (const q of FIG) { if (!shown(q.m)) continue; const w = q.m.matrixWorld; c.setFromMatrixPosition(q.hip.matrixWorld); const s = fpx / Math.max(.05, c.distanceTo(eye) - .4); q.s.center.copy(c).applyMatrix4(m4.copy(w).invert()); const g = window.FINE || !q.few || s > 260 ? q.g : level(q.g, s > 110 ? .013 : .026); if (q.m.geometry !== g) { q.m.geometry = g; if (q.h) q.h.geometry = g; } }
}
// the places of everything that can be seen (three.js calculates the hidden ones too)
export function sweep(o) {
  if (!o.visible && !o.isLight) return; if (o.matrixAutoUpdate) o.updateMatrix(); if (o.parent) o.matrixWorld.multiplyMatrices(o.parent.matrixWorld, o.matrix); else o.matrixWorld.copy(o.matrix); o.matrixWorldNeedsUpdate = false;
  if (o.isSkinnedMesh) o.bindMode === 'detached' ? o.bindMatrixInverse.copy(o.bindMatrix).invert() : o.bindMatrixInverse.copy(o.matrixWorld).invert(); if (o.isCamera) o.matrixWorldInverse.copy(o.matrixWorld).invert(); const k = o.children; for (let i = 0; i < k.length; i++) sweep(k[i]);
}
