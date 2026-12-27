// world.js - a built set, ready for the camera: small helpers for the builder (G), meshes joined by material, the lights from the numbers of a look.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
const PI = Math.PI, rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };

// what the shiny floors read: one picture of the room from below the floor (made by lens.js), shared by all of them
export const MIR = { tMir: { value: null }, mirM: { value: new THREE.Matrix4() }, mirJ: { value: new THREE.Vector2() } };
const mirror = (m, { k = .35, blur = .012, y = 0, edge = .35 } = {}) => {
  m.userData.mirror = { k, y }; const u = { mirK: { value: k }, mirB: { value: blur }, mirE: { value: edge } }; m.userData.mirU = u; m.customProgramCacheKey = () => 'mirror';
  m.onBeforeCompile = s => { Object.assign(s.uniforms, MIR, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vMw;').replace('#include <project_vertex>', '#include <project_vertex>\nvMw = (modelMatrix * vec4(transformed, 1.)).xyz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vMw; uniform sampler2D tMir; uniform mat4 mirM; uniform vec2 mirJ; uniform float mirK, mirB, mirE;')
      .replace('#include <opaque_fragment>', `{ vec4 q = mirM * vec4(vMw, 1.); vec2 u = q.xy / q.w; vec3 w = normalize(cameraPosition - vMw); float f = mirE + (1.-mirE) * pow(1. - clamp(w.y, 0., 1.), 3.);
        vec3 r = vec3(0.); for(int i = 0; i < 4; i++){ float a = float(i)*1.5708 + mirJ.x*6.283; r += textureLod(tMir, u + vec2(cos(a), sin(a)*1.7)*mirB*(.35 + .65*mirJ.y), log2(1. + mirB*320.)).rgb; } r = min(r*.25, 3.);
        outgoingLight = outgoingLight * (1. - mirK*f*.55) + r * mirK * f; }\n#include <opaque_fragment>`); };
  return m;
};

export const G = {
  THREE, rnd, mirror,
  mesh: (geo, mat, p, r) => { const m = new THREE.Mesh(geo, mat); if (p) m.position.set(...p); if (r) m.rotation.set(...r); return m; },
  box: (w, h, d, r, mat, [x, y, z] = [0, 0, 0]) => { const m = new THREE.Mesh(r ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)) : new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y + h / 2, z); return m; },
  cyl: (r0, r1, h, mat, [x, y, z] = [0, 0, 0], seg = 32) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, h, seg), mat); m.position.set(x, y + h / 2, z); return m; },      // r0 below, r1 above
  plane: (w, h, mat, p, r) => G.mesh(new THREE.PlaneGeometry(w, h), mat, p, r),
  lathe: (pts, mat, p, seg = 40) => G.mesh(new THREE.LatheGeometry(pts.map(q => new THREE.Vector2(...q)), seg), mat, p),
  paint: (w, h, fn, { repeat, aniso = 8 } = {}) => { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso; if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); } return t; },
  glass: (color = '#dff1ff', k = .12) => { const m = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: k, depthWrite: false }); return m; },
  glow: (color, k = 2) => { const m = new THREE.MeshBasicMaterial({ color }); m.color.multiplyScalar(k); return m; },                                         // light tubes, a bright sky: above 1 it blooms
};

// everything that never moves becomes one mesh per material: a room of 2000 pieces costs 40 draws
function join(group, keep) {
  group.updateMatrixWorld(true); const inv = group.matrixWorld.clone().invert(), B = new Map(), gone = [];
  const walk = o => {
    if (keep.has(o) || o.userData.move) return;
    if (o.isMesh && !o.isInstancedMesh && !o.isSkinnedMesh && o.visible && !Array.isArray(o.material) && !o.material.transparent && !o.renderOrder && !Object.keys(o.geometry.morphAttributes).length) {
      const tex = ['map', 'normalMap', 'bumpMap', 'roughnessMap', 'alphaMap', 'emissiveMap', 'aoMap'].some(k => o.material[k]) || !!o.material.onBeforeCompile && /uv/i.test(String(o.material.onBeforeCompile)), id = [o.material.uuid, !!o.userData.shell, !!o.userData.noCast, o.receiveShadow].join();
      let g = o.geometry.index ? o.geometry.clone() : (() => { const q = o.geometry.clone(); q.setIndex([...Array(q.attributes.position.count).keys()]); return q; })();
      for (const k of Object.keys(g.attributes)) if (!(k === 'position' || k === 'normal' || (k === 'uv' && tex) || (k === 'color' && o.material.vertexColors))) g.deleteAttribute(k);
      if (!g.attributes.normal) g.computeVertexNormals(); if (tex && !g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
      if (o.material.vertexColors && !g.attributes.color) g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(1), 3));
      const m = inv.clone().multiply(o.matrixWorld); g.applyMatrix4(m); if (m.determinant() < 0) { const I = g.index.array; for (let i = 0; i < I.length; i += 3) { const a = I[i]; I[i] = I[i + 1]; I[i + 1] = a; } } g.morphAttributes = {}; g.clearGroups();
      if (!B.has(id)) B.set(id, { mat: o.material, u: { ...o.userData }, geos: [], recv: o.receiveShadow }); B.get(id).geos.push(g); gone.push(o);
    }
    [...o.children].forEach(walk);
  };
  walk(group);
  // a joined piece may have children that stay (a lamp part under a table): empty the piece, keep the branch
  gone.forEach(o => { if (o.children.length) { const e = new THREE.Group(); e.position.copy(o.position); e.quaternion.copy(o.quaternion); e.scale.copy(o.scale); [...o.children].forEach(c => e.add(c)); o.parent.add(e); } o.parent.remove(o); });
  for (const b of B.values()) { const g = b.geos.length > 1 ? mergeGeometries(b.geos) : b.geos[0]; if (!g) { console.error('t3: could not join', b.mat.name || b.mat.type); continue; } const m = new THREE.Mesh(g, b.mat); m.userData = b.u; m.receiveShadow = b.recv; group.add(m); }
  return B.size;
}

const col = c => Array.isArray(c) ? new THREE.Color().setRGB(...c) : new THREE.Color(c);
export const deep = (a, b) => { if (!b) return a; const r = { ...a }; for (const k in b) { const v = b[k], w = r[k]; if (k === 'lamps' && Array.isArray(v) && Array.isArray(w)) r[k] = w.map(l => { const x = v.find(q => q.name === l.name); return x ? { ...l, ...x } : l; }).concat(v.filter(q => !w.some(l => l.name === q.name))); else r[k] = v && typeof v === 'object' && !Array.isArray(v) && w && typeof w === 'object' && !Array.isArray(w) ? deep(w, v) : v; } return r; };
export const DAY = { sun: { dir: [.6, .55, .35], color: '#ffe0ac', i: 0, r: .02 }, sky: { color: '#dfe8ff', i: .4 }, fill: { up: '#fff3e2', down: '#d9b48c', i: .45 }, lamps: [], soft: [], figure: { tint: '#ffffff', dark: '#8a78c8', shade: .2, side: -1, rim: '#fff2d8', rimK: .08 }, bg: '#bfe3f5', expo: 1, bloom: .25, sat: 1.04, contrast: .05, warm: 0, vig: .1 };

export class World {
  constructor(mod, opts = {}) {
    const S = this.set = mod.build(G, opts); this.scene = new THREE.Scene(); this.scene.add(S.group); const parts = this.parts = S.parts || {}, keep = new Set(Object.values(parts)); (S.shell || []).forEach(m => m.traverse ? m.traverse(q => q.userData.shell = true) : 0);
    this.rest = new Map(); const mark = o => o.traverse(q => { if (keep.has(q) || q.userData.move) this.rest.set(q, { p: q.position.clone(), q: q.quaternion.clone(), s: q.scale.clone(), v: q.visible }); }); mark(S.group);
    S.group.traverse(m => { if (m.isMesh && m.receiveShadow === false && !m.userData.noReceive) m.receiveShadow = true; }); this.draws = opts.raw ? 0 : join(S.group, keep); this.cams = S.cams || {}; this.places = S.places || {}; this.bounds = S.bounds || { c: [0, 1.2, 0], r: 8 };
    this.mirrors = []; this.domes = [0, 1, 2].map(() => new THREE.DirectionalLight(0xffffff, 0)); this.sun = new THREE.DirectionalLight(0xffffff, 0); this.fill = new THREE.HemisphereLight(0xffffff, 0xffffff, 0); const D = this.domes, U = this.sun;
    for (const [l, size, bias, nb, rad] of [...D.map(l => [l, 1024, -.0004, .03, 5]), [U, 2048, -.0003, .012, 1.6]]) { l.castShadow = true; l.shadow.mapSize.set(size, size); l.shadow.bias = bias; l.shadow.normalBias = nb; l.shadow.radius = rad; this.scene.add(l, l.target); } this.scene.add(this.fill); this.lamps = new Map(); this.softs = [];
    S.group.traverse(m => { if (!m.isMesh) return; const M = m.material, basic = M.isMeshBasicMaterial; m.castShadow = !(m.userData.noCast || (M.transparent && !m.userData.cast) || basic); if (M.userData && M.userData.mirror) { this.mirrors.push(m); this.mirrorY = M.userData.mirror.y; }
      if (m.userData.shell) { const G0 = m.geometry; m.onBeforeShadow = (r, o, c, sc, g, dm) => { dm.side = THREE.DoubleSide; if (sc !== U.shadow.camera && sc.isOrthographicCamera) G0.setDrawRange(0, 0); }; m.onAfterShadow = () => G0.setDrawRange(0, Infinity); } });
  }
  mirrorOff(k) { this.mirrors.forEach(m => m.visible = !k); }
  reset() { this.rest.forEach((r, o) => { o.position.copy(r.p); o.quaternion.copy(r.q); o.scale.copy(r.s); o.visible = r.v; }); this.dim = {}; }
  // numbers of a look -> lights. i = 1: a surface facing the light shows its own colour
  use(look) {
    const L = this.look = look, b = L.bounds || this.bounds; this.scene.background = col(L.bg); this.sun.color.copy(col(L.sun.color)); this.sun.intensity = L.sun.i * PI; this.sun.visible = L.sun.i > 0; this.sunDir = new THREE.Vector3(...L.sun.dir).normalize(); this.domes.forEach(l => { l.color.copy(col(L.sky.color)); l.intensity = L.sky.i * PI / .55 / 3; l.visible = L.sky.i > 0; });
    this.fill.color.copy(col(L.fill.up)); this.fill.groundColor.copy(col(L.fill.down)); this.fill.intensity = L.fill.i * PI; this.fog = L.fog; this.scene.fog = L.fog ? new THREE.Fog(col(L.fog.color), L.fog.from, L.fog.to) : null;
    for (const l of [this.sun, ...this.domes]) { const c = l.shadow.camera, R = (l !== this.sun && b.sky) || b.r; if (c.right !== R) { c.left = c.bottom = -R; c.right = c.top = R; c.near = .1; c.far = R * 5; c.updateProjectionMatrix(); } l.target.position.set(...b.c); } this.B = b;
    this.lamps.forEach(l => l.visible = false);
    L.lamps.forEach((o, i) => { const id = o.name || 'lamp' + i; let l = this.lamps.get(id); if (!l) { l = new THREE.SpotLight(0xffffff, 1, 0, 1, .8, 2); l.shadow.mapSize.set(o.map || 1024, o.map || 1024); l.shadow.bias = -.0006; l.shadow.normalBias = .02; l.shadow.radius = 2.5; this.scene.add(l, l.target); this.lamps.set(id, l); }
      const k = (this.dim && this.dim[id]) ?? o.on ?? 1; l.color.copy(col(o.color || '#fff')); l.intensity = o.i * PI * k; l.visible = true; l.shadow.autoUpdate = k > .002;                     // a dark lamp stays in the shader (a changing number of lamps means new shaders, 3 s), only its shadow rests
      l.angle = o.angle ?? 1.1; l.penumbra = o.pen ?? .8; l.distance = o.dist ?? 0; l.decay = o.decay ?? 2; l.castShadow = o.shadow !== false; l.userData = { p: o.pos, r: o.r ?? .05 }; l.position.set(...o.pos); l.target.position.set(...(o.at || [o.pos[0], 0, o.pos[2]])); l.shadow.camera.near = o.near ?? .08; l.shadow.camera.far = o.far ?? 25; });
    (L.soft || []).forEach((o, i) => { let l = this.softs[i]; if (!l) { l = this.softs[i] = new THREE.DirectionalLight(); this.scene.add(l, l.target); } l.color.copy(col(o.color)); l.intensity = o.i * PI; l.target.position.set(0, 0, 0); l.position.set(...o.dir); l.visible = true; }); this.softs.forEach((l, i) => l.visible = i < (L.soft || []).length);
  }
  light(s) {
    const { c, r } = this.B, put = (l, x, y, z) => { const n = Math.hypot(x, y, z); l.position.set(c[0] + x / n * r * 2.4, c[1] + y / n * r * 2.4, c[2] + z / n * r * 2.4); }, q = this.sunDir, j = this.look.sun.r ?? .02; this.domes.forEach((l, i) => put(l, ...s.dome[i])); put(this.sun, q.x + s.k[0] * j, q.y + s.k[1] * j, q.z + s.k[2] * j);
    this.lamps.forEach(l => { if (l.visible) { const u = l.userData; l.position.set(u.p[0] + s.k[0] * u.r, u.p[1] + s.k[1] * u.r, u.p[2] + s.k[2] * u.r); } });
  }
  jitter(s) { this.light(s); MIR.mirJ.value.set(s.tj + .5, Math.abs(s.k[0])); }
}
