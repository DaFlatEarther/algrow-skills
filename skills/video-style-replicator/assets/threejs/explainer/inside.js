// inside.js - the ways to look into a thing: filled cut, shell off, exploded view, glass shell. All are functions of a value 0..1 or of a plane: same time, same picture.
import { THREE, clamp, ease } from '../engine.js';
const V3 = a => a.isVector3 ? a.clone() : new THREE.Vector3(...a);
// a) CLEAN CUT. A plane goes through closed solids; each cut face is filled in its own colour with a thin coloured rim.
//    new Cut(G, { n: [0,1,0], at: 1, frame }): everything on the side the normal points to is taken away. frame = an object the plane is fixed to (else the world).
//    .add(mesh, { color, metal, rough }) in the order outside -> inside (a later part wins where two overlap). .set(at) moves the plane.
let ORDER = 10;
export class Cut {
  constructor(G, { n = [0, 1, 0], at = 0, size = 40, frame = null, rim = 0xff6a1f, rimW = .02, rimK = 2.6 } = {}) { this.G = G; this.n = V3(n).normalize(); this.at = at; this.size = size; this.frame = frame; this.rim = rim; this.rimW = rimW; this.rimK = rimK; this.plane = new THREE.Plane(); this.caps = []; this.off = false; this.u = { uOff: { value: new THREE.Vector3() } }; this.q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), this.n); this.update(); }
  add(mesh, { color = 0xd9d6cf, metal = .35, rough = .42, hatch = 0, mats = null } = {}) {
    const G = this.G, clip = m => { m.clippingPlanes = [this.plane]; m.clipShadows = true; return m; }; mesh.material = Array.isArray(mesh.material) ? mesh.material.map(m => clip(m.clone())) : clip(mesh.material.clone());   // its own copies: other parts with the same paint stay whole
    const g = mesh.geometry;
    const count = (side, op, w) => { const m = clip(new THREE.MeshBasicMaterial({ side, depthWrite: false, depthTest: false, colorWrite: false, stencilWrite: true, stencilFunc: THREE.AlwaysStencilFunc, stencilFail: op, stencilZFail: op, stencilZPass: op })); if (w) { m.onBeforeCompile = s => { s.uniforms.uOff = this.u.uOff; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform vec3 uOff;').replace('#include <project_vertex>', 'vec4 mvPosition = viewMatrix * (modelMatrix * vec4(transformed, 1.) + vec4(uOff, 0.)); gl_Position = projectionMatrix * mvPosition;'); }; m.customProgramCacheKey = () => 'rim'; } return m; };
    const cap = (mat, w, order) => { for (const [side, op] of [[THREE.BackSide, THREE.IncrementWrapStencilOp], [THREE.FrontSide, THREE.DecrementWrapStencilOp]]) { const s = new THREE.Mesh(g, count(side, op, w)); s.renderOrder = order; s.frustumCulled = false; mesh.add(s); this.caps.push({ s }); }
      Object.assign(mat, { stencilWrite: true, stencilRef: 0, stencilFunc: THREE.NotEqualStencilFunc, stencilFail: THREE.ReplaceStencilOp, stencilZFail: THREE.ReplaceStencilOp, stencilZPass: THREE.ReplaceStencilOp }); const c = new THREE.Mesh(new THREE.PlaneGeometry(this.size, this.size), mat); c.renderOrder = order + .5; c.receiveShadow = true; c.frustumCulled = false; c.onAfterRender = r => r.clearStencil(); G.scene.add(c); this.caps.push({ c, mesh }); return c; };
    const o = ORDER; ORDER += 2; const face = G.mat(color, metal, rough, { side: THREE.DoubleSide, env: .75 });
    if (hatch) { face.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vH;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvH = position.xy;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vH; float hh(float x){ return fract(sin(x*127.1)*43758.5); }').replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n{ float u = (vH.x + vH.y) * ${(1 / hatch).toFixed(2)}, i = floor(u), f = fract(u), w = clamp(fwidth(u), 0., 1.); float l = mix(mix(hh(i), hh(i+1.), f), .5, w) - .5; diffuseColor.rgb *= 1. + l*.05; roughnessFactor += l*.12; }`); }; face.customProgramCacheKey = () => 'hatch' + hatch; }
    if (this.rim !== null) cap(G.glow(this.rim, this.rimK), this.rimW, o); cap(face, 0, o + 1); this.update(); return this;
  }
  update() { const n = this.n.clone(), p = n.clone().multiplyScalar(this.at); if (this.frame) { this.frame.updateWorldMatrix(true, false); p.applyMatrix4(this.frame.matrixWorld); n.transformDirection(this.frame.matrixWorld); } this.plane.setFromNormalAndCoplanarPoint(n.clone().negate(), p); this.p = p; this.q.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n); const a = (this.G.E.sub || 0) * 2.39996; this.u.uOff.value.set(Math.cos(a), Math.sin(a), 0).applyQuaternion(this.q).multiplyScalar(this.rimW * (this.rimOn ?? 1));   // each sub-frame shifts the outline by one step round the circle: together a clean line, on any closed solid
    for (const { c, s, mesh } of this.caps) { if (c) { c.position.copy(p); c.quaternion.copy(this.q); c.visible = !this.off && mesh.visible && seen(mesh); } else s.visible = !this.off; } }
  // rimOn 0..1 = how much of the coloured line shows (0 when the halves have met again)
  // off = true while the plane does not touch the object: saves the extra passes
  set(at, off = false) { this.at = at; this.off = off; this.update(); }
}
const seen = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; };

// b) SHELL OFF. off(obj, { move, turn, hinge }) -> k => ...  0 = in place (exactly), 1 = away. Lifts first, then goes aside.
export function shellOff(o, { move = [0, 1, 0], aside = [0, 0, 0], turn = [0, 0, 0], lift = .55 } = {}) { const p = o.position.clone(), r = o.rotation.clone(); return k => { k = clamp(k); const a = ease(k / lift), b = ease((k - lift * .55) / (1 - lift * .55)); o.position.set(p.x + move[0] * a + aside[0] * b, p.y + move[1] * a + aside[1] * b, p.z + move[2] * a + aside[2] * b); o.rotation.set(r.x + turn[0] * b, r.y + turn[1] * b, r.z + turn[2] * b); if (k === 0) { o.position.copy(p); o.rotation.copy(r); } }; }

// c) EXPLODED VIEW. parts = [{ o, to: [x, y, z], from: 0, len: 1 }], to = the way out along the part's own axis, from/len = its share of 0..1 (order of leaving).
//    The way back is the way out; at 0 every part is exactly home. live: true = the pose function sets every position first, the view only adds to it.
export function explode(parts, { live = false } = {}) { const L = parts.map(p => ({ from: 0, len: 1, ...p, home: p.o.position.clone() })); const f = k => L.forEach(p => { const u = ease(clamp((k - p.from) / p.len)), h = live ? p.o.position : p.home; if (u === 0) { if (!live) p.o.position.copy(p.home); } else p.o.position.set(h.x + p.to[0] * u, h.y + p.to[1] * u, h.z + p.to[2] * u); }); f.parts = L; return f; }

// d) GLASS SHELL. One layer only: the shell first writes its depth, then only its nearest face is painted, brighter where it turns away. What is inside stays solid. k = 0 gone, 1 = full glass.
export function glass(mesh, { color = 0xbfe6ff, body = .07, rim = .8, pow = 2.4, order = 900 } = {}) {
  const g = new THREE.Group(), pre = new THREE.Mesh(mesh.geometry, new THREE.MeshBasicMaterial({ colorWrite: false, transparent: true })), u = { k: { value: 1 }, c: { value: new THREE.Color(color) } };
  const m = new THREE.Mesh(mesh.geometry, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthFunc: THREE.LessEqualDepth, uniforms: u, vertexShader: 'varying vec3 n, p; void main(){ vec4 q = modelViewMatrix * vec4(position, 1.); n = normalMatrix * normal; p = -q.xyz; gl_Position = projectionMatrix * q; }', fragmentShader: `varying vec3 n, p; uniform float k; uniform vec3 c; void main(){ float f = pow(1. - abs(dot(normalize(n), normalize(p))), ${pow.toFixed(2)}); gl_FragColor = vec4(c * (.75 + .9 * f), k * mix(${body.toFixed(3)}, ${rim.toFixed(3)}, f)); }` }));
  pre.renderOrder = order; m.renderOrder = order + 1; pre.castShadow = m.castShadow = false; g.add(pre, m); mesh.matrixAutoUpdate && (g.position.copy(mesh.position), g.quaternion.copy(mesh.quaternion), g.scale.copy(mesh.scale)); g.set = k => { u.k.value = k; g.visible = k > .002; }; return g;
}
// shown in a share k of the sub-frames: a clean dissolve between solid and glass, no sorting, no mud. G.E.sub is the running sub-frame
export const dissolve = (G, k) => k >= 1 || (k > 0 && ((G.E.sub || 0) * .61803398875 + .5) % 1 < k);
