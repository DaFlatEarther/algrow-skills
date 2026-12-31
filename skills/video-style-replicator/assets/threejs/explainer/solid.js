// solid.js - closed solids with real holes (three-bvh-csg, MIT). Only closed solids can be cut clean (inside.js).
import { THREE } from '../engine.js'; import { Brush, Evaluator, SUBTRACTION, INTERSECTION, ADDITION } from 'three-bvh-csg';
const ev = new Evaluator(); ev.useGroups = true; ev.attributes = ['position', 'normal'];
const V3 = a => new THREE.Vector3(...a);
const prep = g => { g = g.index ? g : g; ['uv', 'uv1', 'color', 'tangent'].forEach(k => g.deleteAttribute(k)); if (!g.attributes.normal) g.computeVertexNormals(); return g; };
export const brush = (g, mat, m4) => { const b = new Brush(prep(g), mat); if (m4) b.applyMatrix4(m4); b.updateMatrixWorld(true); return b; };
// a round bar from a to b
export function bar(a, b, r, mat, seg = 48, r1 = r) { const A = V3(a), B = V3(b), d = B.clone().sub(A), L = d.length(); return brush(new THREE.CylinderGeometry(r1, r, L, seg), mat, new THREE.Matrix4().compose(A.add(B).multiplyScalar(.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), new THREE.Vector3(1, 1, 1))); }
export const block = (x, y, z, w, h, d, mat) => brush(new THREE.BoxGeometry(w, h, d), mat, new THREE.Matrix4().makeTranslation(x, y, z));
export const ball = (x, y, z, r, mat, seg = 40) => brush(new THREE.SphereGeometry(r, seg, seg * .7 | 0), mat, new THREE.Matrix4().makeTranslation(x, y, z));
// an outline [[u, v], ...] pushed along the third axis; plane 'xy' | 'xz' | 'zy', from a to b on that axis
export function prism(pts, a, b, mat, plane = 'xy', holes = []) { const s = new THREE.Shape(pts.map(p => new THREE.Vector2(...p))); holes.forEach(h => s.holes.push(new THREE.Path(h.map(p => new THREE.Vector2(...p))))); const g = new THREE.ExtrudeGeometry(s, { depth: b - a, bevelEnabled: false, curveSegments: 40 }), m = new THREE.Matrix4();
  if (plane === 'xy') m.makeTranslation(0, 0, a); else if (plane === 'xz') m.set(1, 0, 0, 0, 0, 0, -1, b, 0, 1, 0, 0, 0, 0, 0, 1); else m.set(0, 0, 1, a, 0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 0, 1); return brush(g, mat, m); }
const run = (a, list, op) => list.reduce((x, y) => { const r = ev.evaluate(x, y, op); r.updateMatrixWorld(true); return r; }, a);
export const minus = (a, ...l) => run(a, l.flat(), SUBTRACTION), plus = (a, ...l) => run(a, l.flat(), ADDITION), common = (a, ...l) => run(a, l.flat(), INTERSECTION);
// the finished part as a plain mesh, one material per source solid. Its place is worked into the shape: position and rotation are 0, so it can be moved and turned freely
export function part(b, name = '') { const m = new THREE.Mesh(b.geometry.clone().applyMatrix4(b.matrixWorld), b.material); m.name = name; m.castShadow = m.receiveShadow = true; return m; }
