// actor.js - the CC0 mannequin (Quaternius Universal Animation Library): walks a path with feet that never slide, blends poses, wears a cap
import { THREE, clamp, lerp, ease, seg, hash } from './engine.js';
import { glb, clay, col } from './kit.js';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
let G = null, STRIDE = {};
export const KEY = 0xff1712;
export async function loadActors(url) { G = await glb(url); G.scene.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; } });
  // stride length of the walks: how far a planted foot travels back in one loop
  for (const name of ['Walk_Loop', 'Walk_Formal_Loop', 'Jog_Fwd_Loop', 'Crouch_Fwd_Loop']) { const a = new Actor({}), clip = G.animations.find(c => c.name === name), v = new THREE.Vector3(), n = 60; let d = 0; const P = { L: [], R: [] };
    for (let i = 0; i <= n; i++) { a.pose({ [name]: [1, clip.duration * i / n] }); a.root.updateMatrixWorld(true); for (const s of 'LR') { a.bone('DEF-toe.' + s).getWorldPosition(v); P[s].push([v.y, v.z]); } }
    for (let i = 1; i <= n; i++) { const s = P.L[i][0] < P.R[i][0] ? 'L' : 'R'; d += Math.abs(P[s][i][1] - P[s][i - 1][1]); } STRIDE[name] = d; }
  return STRIDE; }
export const strideOf = n => STRIDE[n];
export class Actor {
  constructor({ tone = 0xb9bdca, h = 1.78, key = false, cap = false, seed = 1 } = {}) {
    this.root = new THREE.Group(); this.fig = clone(G.scene); this.root.add(this.fig); this.seed = seed; this.h = h; this.k = h / 1.83; this.fig.scale.setScalar(this.k);
    this.mat = new THREE.MeshStandardMaterial({ color: tone, roughness: .62 }); this.tone = col(tone); this.key = 0; this.bones = {}; this.fig.traverse(o => { if (o.isBone) this.bones[o.name] = o; if (o.isMesh) { o.material = this.mat; o.castShadow = o.receiveShadow = true; o.frustumCulled = false; } });
    this.mixer = new THREE.AnimationMixer(this.fig); this.act = {}; this.setKey(key ? 1 : 0); if (cap) this.addCap(); }
  bone(n) { return this.bones[n] || this.bones[n.replace(/[.]/g, '')]; }
  setKey(k) { this.key = k; this.mat.color.copy(this.tone).lerp(col(0xff2a18), k); this.mat.emissive.copy(col(KEY)); this.mat.emissiveIntensity = .4 * k; this.mat.roughness = lerp(.62, .8, k); if (this.trim) { this.trim.color.copy(this.mat.color).multiplyScalar(k > .5 ? .3 : .42); this.trim.emissive.copy(col(KEY)); this.trim.emissiveIntensity = .1 * k; } }
  addCap() { const g = new THREE.Group(), m = this.mat, tr = this.trim = new THREE.MeshStandardMaterial({ roughness: .45 }); this.setKey(this.key); const crown = new THREE.LatheGeometry([[0, .115], [.06, .118], [.118, .108], [.137, .085], [.132, .068], [.106, .05], [.103, .0], [.098, -.004]].map(p => new THREE.Vector2(...p)).reverse(), 36); crown.computeVertexNormals(); const a = new THREE.Mesh(crown, m);
    const vs = new THREE.Shape(); vs.absarc(0, 0, .104, Math.PI * .14, Math.PI * .86, false); vs.absellipse(0, .022, .112, .148, Math.PI * .88, Math.PI * .12, true); const v = new THREE.Mesh(new THREE.ExtrudeGeometry(vs, { depth: .007, bevelEnabled: true, bevelSize: .002, bevelThickness: .002, bevelSegments: 1, curveSegments: 20 }), tr); const bd = new THREE.Mesh(new THREE.CylinderGeometry(.1075, .1055, .042, 40, 1, true), tr); bd.position.y = .026; bd.castShadow = bd.receiveShadow = true; g.add(bd); v.rotation.x = Math.PI / 2 + .34; v.position.set(0, .008, .0);
    const badge = new THREE.Mesh(new THREE.SphereGeometry(.018, 12, 8), m); badge.scale.set(1, 1.25, .4); badge.position.set(0, .066, .128); [a, v, badge].forEach(x => { x.castShadow = x.receiveShadow = true; g.add(x); }); g.rotation.x = -.06; this.cap = g; this.attach('DEF-head', g, [0, .165, .012]); }
  // put an object on a bone, given in the bone's rest frame turned to the body's axes (x right, y up, z front), metres
  attach(bone, obj, pos = [0, 0, 0], rot = [0, 0, 0]) { const b = this.bone(bone); this.pose({ A_TPose: [1, 0] }); this.root.updateMatrixWorld(true); const q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(); b.matrixWorld.decompose(p, q, s); const h = new THREE.Group(); h.quaternion.copy(q).invert(); h.scale.setScalar(1 / s.x); const inner = new THREE.Group(); inner.position.set(...pos); inner.rotation.set(...rot); inner.add(obj); h.add(inner); b.add(h); return inner; }
  pose(mix) { // { clip: [weight, time] }
    for (const n in this.act) if (!mix[n]) this.act[n].setEffectiveWeight(0);
    for (const n in mix) { let a = this.act[n]; const [w, t, once] = mix[n]; if (!a) { const c = G.animations.find(c => c.name === n); if (!c) throw new Error('no clip ' + n); a = this.act[n] = this.mixer.clipAction(c); a.play(); } a.enabled = true; a.setEffectiveWeight(Math.max(w, 1e-5)); const d = a.getClip().duration; a.time = once ? clamp(t, 0, d - .001) : ((t % d) + d) % d; }
    this.mixer.update(0); return this; }
  at(x, y, z, yaw) { this.root.position.set(x, y, z); this.root.rotation.y = yaw; return this; }
  turn(bone, x = 0, y = 0, z = 0) { const b = this.bone(bone); b.rotateX(x); b.rotateY(y); b.rotateZ(z); return this; }
  // walk along pts [[x,z] or [x,y,z]] from time t0 at v m/s, easing in and out over ~0.6 s; idle before and after
  walk(t, path, { t0 = 0, v = 1.25, clip = 'Walk_Loop', idle = 'Idle_Loop', end = null, ramp = .7, lead = 0 } = {}) {
    const C = path.curve || (path.curve = mkCurve(path)), L = C.L, T = L / v + ramp, u = clamp(t - t0, 0, T); // trapezoid speed profile
    const s = u < ramp ? v * u * u / (2 * ramp) : u > T - ramp ? L - v * (T - u) * (T - u) / (2 * ramp) : v * (u - ramp / 2), sp = u <= 0 || u >= T ? 0 : Math.min(1, u / ramp, (T - u) / ramp);
    const q = C.at(s), f = C.at(Math.min(L, s + .12)), b = C.at(Math.max(0, s - .12)); let yaw = Math.atan2(f[0] - b[0], f[2] - b[2]); if (end !== null) { const k = ease(seg(t, t0 + T - .9, .9)); yaw += Math.atan2(Math.sin(end - yaw), Math.cos(end - yaw)) * k; }
    const w = ease(clamp(sp * 1.6)), st = STRIDE[clip] * this.k, dur = this.dur(clip), ph = (s / st + this.seed * .37 + lead) * dur; this.pose({ [clip]: [w, ph], [idle]: [1 - w, t + this.seed * 1.7] }); this.at(q[0], q[1], q[2], yaw); this.done = t > t0 + T; this.T = T; return this; }
  // the arm that does nothing hangs along the body, as in the idle clip: call it after pose() or walk(), before reach() of the other arm; k < 1 keeps some of the swing
  hang(side, k = 1) { const N = ['shoulder', 'upper_arm', 'forearm', 'hand'].map(n => this.bone(`DEF-${n}.${side}`)); if (!this.rest) this.rest = {}; if (!this.rest[side]) { const keep = N.map(b => b.quaternion.clone()), w = {}; for (const n in this.act) w[n] = [this.act[n].getEffectiveWeight(), this.act[n].time]; this.pose({ Idle_Loop: [1, .5] }); this.rest[side] = N.map(b => b.quaternion.clone()); for (const n in w) if (w[n][0] <= 1e-5) delete w[n]; this.pose(w); N.forEach((b, i) => b.quaternion.copy(keep[i])); } N.forEach((b, i) => b.quaternion.slerp(this.rest[side][i], k)); this.root.updateMatrixWorld(true); return this; }
  // both-bone reach (CCD): the hand goes to a world point; w blends from the clip's own hand position
  reach(side, target, w = 1) { if (w <= 0) return this; const S = side === 'R' ? 'R' : 'L', up = this.bone('DEF-upper_arm.' + S), fo = this.bone('DEF-forearm.' + S), ha = this.bone('DEF-hand.' + S), v = this._v || (this._v = [0, 1, 2, 3].map(() => new THREE.Vector3())), q = this._q || (this._q = [0, 1, 2].map(() => new THREE.Quaternion())); this.root.updateMatrixWorld(true); const T = v[3].set(...target); ha.getWorldPosition(v[0]); T.lerpVectors(v[0], T.clone(), w);
    for (let i = 0; i < 10; i++) for (const b of [fo, up]) { b.getWorldPosition(v[0]); ha.getWorldPosition(v[1]); v[1].sub(v[0]).normalize(); v[2].copy(T).sub(v[0]).normalize(); q[0].setFromUnitVectors(v[1], v[2]); b.getWorldQuaternion(q[1]); q[0].multiply(q[1]); b.parent.getWorldQuaternion(q[2]).invert(); b.quaternion.copy(q[2].multiply(q[0])); b.updateMatrixWorld(true); } return this; }
  palm(side, d = .085) { const b = this.bone('DEF-hand.' + (side === 'R' ? 'R' : 'L')); b.updateWorldMatrix(true, false); const p = new THREE.Vector3(0, d, 0).applyMatrix4(b.matrixWorld); return [p.x, p.y, p.z]; }
  local(x, y, z) { this.root.updateMatrixWorld(true); const p = new THREE.Vector3(x, y, z).applyMatrix4(this.root.matrixWorld); return [p.x, p.y, p.z]; }
  hand(side, d = 0) { const p = new THREE.Vector3(); this.bone('DEF-hand.' + side).updateWorldMatrix(true, false); p.setFromMatrixPosition(this.bone('DEF-hand.' + side).matrixWorld); return [p.x, p.y, p.z]; }
  dur(n) { return G.animations.find(c => c.name === n).duration; }
}
function mkCurve(p) { const P = p.map(q => q.length === 2 ? [q[0], 0, q[1]] : q), c = new THREE.CatmullRomCurve3(P.map(q => new THREE.Vector3(...q)), false, 'centripetal'); c.arcLengthDivisions = 400; const L = c.getLength(), v = new THREE.Vector3(); return { L, at: s => { c.getPointAt(clamp(s / L), v); return [v.x, v.y, v.z]; } }; }
export const arrival = (path, v, ramp = .7) => mkCurve(path).L / v + ramp;
