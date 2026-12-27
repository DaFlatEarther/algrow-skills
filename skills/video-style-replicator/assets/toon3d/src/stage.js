// stage.js - drawn figures in a built set: S.actor / S.card / S.insert / S.over, shots, cuts, window.draw(t).
import * as THREE from 'three';
import { Lens, CURVE, OVER, W, H } from './lens.js';
import { G, World, DAY, deep, MIR } from './world.js';
import { CAM, soft } from './cam.js';
const T = window.TOON, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, rgbL = c => { const k = new THREE.Color(c); return [k.r, k.g, k.b]; }, rgbS = c => { const k = new THREE.Color(c); k.convertLinearToSRGB(); return [k.r, k.g, k.b]; };
const Q = 1.3, MAXPX = 2560, LOOK = () => T.look || {};

// ---------- one drawing = a canvas, its texture, a card in the scene, a card that only throws the shadow, soft dark spots under the feet
const VS = `varying vec2 vUv; varying vec3 vP; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
// The card stands parallel to the picture (nothing is drawn out of shape), but its DEPTH is that of an upright board through the feet: a desk edge hides exactly the right part.
const FS = `varying vec2 vUv; varying vec3 vP; uniform sampler2D map; uniform vec3 tint, dark, rim, foot, nrm, haze; uniform float shade, rimK, expo, alpha, lod, up, hz; uniform vec2 L; uniform vec3 fog; uniform mat4 PV; ${CURVE}
  void main(){ vec4 c = textureLod(map, vUv, fog.z); if(fog.x > 0.){ c *= .25; for(int i = 0; i < 6; i++){ float a = float(i)*1.0472; c += .125*textureLod(map, vUv + fog.xy*vec2(cos(a), sin(a)), fog.z); } }      /* fog: out of focus = the drawing itself softened by the gap between two lens samples, else its outlines show up as many thin copies */
    if(c.a*alpha < .01) discard; vec3 s = c.rgb/c.a; float n = 0., f = 0.; for(int i = 1; i <= 5; i++){ float q = float(i)/5.; n += textureLod(map, vUv + L*q, lod).a; f += textureLod(map, vUv - L*q, lod).a; } float d = (n-f)/5.;
    vec3 y = toL(s)*tint; y = mix(y, y*dark, shade*smoothstep(0., .8, d)); y += (1.-y)*rim*rimK*smoothstep(0., .8, -d)*smoothstep(.01, .3, dot(y, vec3(.33))); y = mix(y, haze, hz);
    gl_FragColor = vec4(uncurve(clamp(y, 0., 1.))/expo, 1.)*c.a*alpha;
    if(up > .5){ vec3 r = vP - cameraPosition; float k = dot(nrm, foot - cameraPosition)/dot(nrm, r), g = (foot.y + .003 - cameraPosition.y)/r.y; if(r.y < 0. && g > 0. && g < k) k = g;       /* soles drawn below the floor line lie on the floor, not under it */
      if(k > 0.){ vec4 p = PV*vec4(cameraPosition + r*k, 1.); gl_FragDepth = clamp(p.z/p.w*.5+.5, 0., 1.); } else gl_FragDepth = gl_FragCoord.z; } else gl_FragDepth = gl_FragCoord.z; }`;
const unit = new THREE.PlaneGeometry(1, 1), blob = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); [[0, 1], [.35, .8], [.7, .25], [1, 0]].forEach(([p, a]) => g.addColorStop(p, `rgba(255,255,255,${a})`)); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
class Paint {
  constructor() {
    this.cv = document.createElement('canvas'); this.cv.width = this.cv.height = 64; this.ctx = this.cv.getContext('2d'); const t = this.tex = new THREE.CanvasTexture(this.cv); t.premultiplyAlpha = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.colorSpace = THREE.NoColorSpace; this.key = '';
    const v = (x = 0, y = 0, z = 0) => ({ value: new THREE.Vector3(x, y, z) }), n = x => ({ value: x }); this.u = { map: { value: t }, tint: v(1, 1, 1), dark: v(), rim: v(), foot: v(), nrm: v(0, 0, 1), haze: v(), hz: n(0), shade: n(.2), rimK: n(.2), expo: n(1), alpha: n(1), lod: n(4), up: n(1), L: { value: new THREE.Vector2() }, fog: v(), PV: { value: new THREE.Matrix4() } };
    this.mat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: this.u, side: THREE.DoubleSide, depthWrite: true, toneMapped: false, ...OVER }); this.geo = unit.clone(); this.mesh = new THREE.Mesh(this.geo, this.mat); this.mesh.frustumCulled = false; this.mesh.matrixAutoUpdate = false; this.mesh.onBeforeRender = (r, s, c) => this.u.PV.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
    // throws the shadow: an upright board that turns towards each light, cut out by the drawing
    const none = new THREE.MeshBasicMaterial({ map: t, alphaTest: .5, colorWrite: false, depthWrite: false, side: THREE.DoubleSide }); this.cast = new THREE.Mesh(this.geo, none); this.cast.frustumCulled = false; this.cast.matrixAutoUpdate = false; this.cast.castShadow = true;
    this.cast.onBeforeShadow = (r, o, c, sc) => { if (this.fixed) return; const e = sc.matrixWorld.elements, h = Math.hypot(e[8], e[10]) || 1, nx = e[8] / h, nz = e[10] / h; this.board(o.matrixWorld, nx, nz); o.modelViewMatrix.multiplyMatrices(sc.matrixWorldInverse, o.matrixWorld); };
    this.spots = [0, 1].map(() => { const m = new THREE.Mesh(unit, new THREE.MeshBasicMaterial({ map: blob, color: 0x24123a, transparent: true, opacity: .4, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 })); m.rotation.x = -Math.PI / 2; m.renderOrder = -1; return m; });
  }
  // the drawing's box [x0,y0,x1,y1] in cm on a board through P that faces (nx,nz); the drawing is turned if that board is seen from its back
  board(M, nx, nz) { const [x0, y0, x1, y1] = this.box, k = this.k / 100, w = (x1 - x0) * k, h = (y1 - y0) * k, cx = (x0 + x1) / 2 * k, cy = -(y0 + y1) / 2 * k, P = this.P; let rx = nz, rz = -nx; if (rx * this.right.x + rz * this.right.z < 0) { rx = -rx; rz = -rz; } M.set(rx * w, 0, nx, P.x + rx * cx, 0, h, 0, P.y + cy, rz * w, 0, nz, P.z + rz * cx, 0, 0, 0, 1); }
  size(w, h) { w = Math.max(64, Math.ceil(w / 64) * 64); h = Math.max(64, Math.ceil(h / 64) * 64); if (this.cv.width !== w || this.cv.height !== h) { this.cv.width = w; this.cv.height = h; this.tex.dispose(); return; } this.ctx.setTransform(1, 0, 0, 1, 0, 0); this.ctx.clearRect(0, 0, w, h); }
}

// toon3d.py check: ink on the edge of the canvas = the drawing is bigger than the box (bounds) it gave
function cutOff(c, w, h, own, name) { const m = 3, R = [[0, 0, m, h], [0, 0, w, m], [w - m, 0, m, h], [0, h - m, w, m]].map(q => q.map(Math.round)); R.forEach((q, i) => { if (!own[i] || q[2] < 1 || q[3] < 1) return; const d = c.getImageData(...q).data; let n = 0; for (let j = 3; j < d.length; j += 4) if (d[j] > 200) n++; if (n > 12) { const x = `cut off ${T.now.split(' ')[0]}: ${name} is bigger than its bounds (${['left', 'top', 'right', 'bottom'][i]})`; T.notes = T.notes || []; if (!T.notes.includes(x)) T.notes.push(x); } }); }
// a figure that is not drawn yet stands there as a grey dummy, so that a shot can be built before its people
function who(name, st) { try { return T.actor(name, st); } catch (e) { if (!/nobody called|not in the cast/i.test(e.message)) throw e; (T.notes = T.notes || []).push(`actor "${name}" is not in the cast`); return { bounds: [-26, -152, 26, 0], points: {}, draw() {}, dummy: true }; } }

// ---------- the stage of one shot at one moment
const POOL = []; let used = 0; const FLAT = []; let flats = 0;
class Stage {
  constructor(world, shot, look) { this.world = world; this.shot = shot; this.look = look; this.cams = world.cams; this.items = []; this.lays = []; this.tops = []; this.seen = []; this.dims = {}; }
  aim(k) {                                                                          // the camera of this moment, for sizes and screen points
    this.cam = k; const c = this.c3 || (this.c3 = new THREE.PerspectiveCamera(k.fov, W / H, .04, 260)); place(c, k); this.right = new THREE.Vector3(); this.up = new THREE.Vector3(); this.back = new THREE.Vector3(); c.matrixWorld.extractBasis(this.right, this.up, this.back);
    this.f = H / 2 / Math.tan(k.fov * Math.PI / 360); return this;
  }
  at(p) { const v = new THREE.Vector3(...p), d = v.clone().sub(this.c3.position), z = -d.dot(this.back); return { X: W / 2 + d.dot(this.right) / z * this.f, Y: H / 2 - d.dot(this.up) / z * this.f, d: z, px: this.f / z / 100 }; }
  place(n) { const p = this.world.places[n]; if (!p) throw new Error(`place "${n}" is not in the set (${Object.keys(this.world.places).join(' ')})`); return [...p]; }
  part(n) { const p = this.world.parts[n]; if (!p) throw new Error(`part "${n}" is not in the set (${Object.keys(this.world.parts).join(' ')})`); return p; }
  mesh(n, make) { const w = this.world; w.extra = w.extra || new Map(); let m = w.extra.get(n); if (!m) { m = make(THREE, G); m.traverse(q => { if (q.isMesh) { q.castShadow = !q.material.transparent; q.receiveShadow = true; } }); w.extra.set(n, m); w.scene.add(m); } m.visible = true; w.shown.add(m); return m; }
  lamp(n, k) { this.dims[n] = k; }
  // where somebody is who has walked `cm` (st.x) from p towards dir: slanting to the picture the way is longer, so that no foot slides
  walk(p, dir, cm) { if (typeof p === 'string') p = this.place(p); const L = Math.hypot(...dir), d = dir.map(v => v / L), c = d[0] * this.right.x + d[2] * this.right.z, k = cm / 100 / Math.max(.35, Math.abs(c)); return p.map((v, i) => v + d[i] * k); }
  ease(t, a, d) { return soft((t - a) / d); }
  actor(name, p, state, o = {}) {
    if (typeof p === 'string') p = this.place(p); const A = who(name, state || {}); if (!A) return this; const s = this.at([p[0], p[1] + (o.up || 0) / 100, p[2]]), it = this.item('actor ' + name, p, A.draw, A.bounds, { ...o, live: true, dummy: A.dummy }); if (it) { it.points = A.points; this.seen.push({ name, id: o.id || name, p, A, s, o, state }); } return this;
  }
  card(name, p, draw, o = {}) { if (typeof p === 'string') p = this.place(p); const b = o.bounds || [-(o.w || 40) / 2, o.lie ? -(o.h || 40) / 2 : -(o.h || 40), (o.w || 40) / 2, o.lie ? (o.h || 40) / 2 : 0]; this.item(name, p, draw, b, { shade: .12, ...o, live: !o.still }); return this; }
  item(name, p, draw, b, o) {
    const k = o.scale || 1, P = new THREE.Vector3(p[0], p[1] + (o.up || 0) / 100, p[2]), s = this.at([P.x, P.y, P.z]); if (s.d < .12) return null; if (this.dry) return {}; const pad = o.pad ?? 8; let box = [b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad]; const fx = o.flip ? -1 : 1; if (o.flip) box = [-box[2], box[1], -box[0], box[3]];
    const full = box; let q = s.px * k * Q, fixed = o.lie || o.face === 'fixed'; const m = 60 / (s.px * k);                                                   // canvas pixels per cm
    if (!fixed) { const v = [(0 - s.X) / (s.px * k) - m, (0 - s.Y) / (s.px * k) - m, (W - s.X) / (s.px * k) + m, (H - s.Y) / (s.px * k) + m]; const vis = box[0] < v[2] && box[2] > v[0] && box[1] < v[3] && box[3] > v[1]; if (!vis && o.keep !== true) { if (Math.abs(s.X - W / 2) > W * 1.2) return null; q *= .35; } else if ((box[2] - box[0]) * q > MAXPX || (box[3] - box[1]) * q > MAXPX) box = [Math.max(box[0], v[0]), Math.max(box[1], v[1]), Math.min(box[2], v[2]), Math.min(box[3], v[3])]; }
    q = Math.min(q, MAXPX / (box[2] - box[0]), MAXPX / (box[3] - box[1])); const w = (box[2] - box[0]) * q, h = (box[3] - box[1]) * q; if (!(w > 1 && h > 1)) return null;
    const key = o.live ? '' : `${name}|${Math.round(q * 20)}|${box.map(x => x.toFixed(1))}`; let a = key && POOL.find((x, i) => i >= used && x.key === key); if (a) { POOL.splice(POOL.indexOf(a), 1); POOL.splice(used, 0, a); } else { a = POOL[used]; if (!a || a.key) { a = new Paint(); POOL.splice(used, 0, a); } } used++; if (POOL.length > Math.max(24, used)) POOL.pop().tex.dispose();
    if (!key || a.key !== key) { a.size(w, h); const c = a.ctx; c.save(); c.globalAlpha = 1; c.setTransform(q * fx, 0, 0, q, -box[0] * q, -box[1] * q); const K = pen(c, q, Q); if (o.dummy) { c.fillStyle = '#b9b2c8'; c.strokeStyle = '#26106b'; c.lineWidth = 3; c.beginPath(); c.roundRect(-20, -90, 40, 90, 12); c.fill(); c.stroke(); c.beginPath(); c.arc(0, -120, 29, 0, 7); c.fill(); c.stroke(); } else draw(K, c); c.restore(); if (window.CHECKING) cutOff(c, w, h, box.map((x, i) => { const v = i % 2 ? s.Y + x * s.px * k : s.X + x * s.px * k; return x === full[i] && v > 0 && v < (i % 2 ? H : W); }), name); a.tex.needsUpdate = true; a.key = key; }
    const uw = w / a.cv.width, uh = h / a.cv.height, uv = a.geo.attributes.uv; uv.setXY(0, 0, 1); uv.setXY(1, uw, 1); uv.setXY(2, 0, 1 - uh); uv.setXY(3, uw, 1 - uh); uv.needsUpdate = true;
    a.box = box; a.k = k; a.P = P; a.right = this.right; a.fixed = fixed; const sc = k / 100, BW = (box[2] - box[0]) * sc, BH = (box[3] - box[1]) * sc, cx = (box[0] + box[2]) / 2 * sc, cy = -(box[1] + box[3]) / 2 * sc, M = a.mesh.matrix;
    if (fixed) { const r = o.rot || [0, 0, 0]; M.makeRotationFromEuler(new THREE.Euler(...r, 'YXZ')); if (o.lie) M.multiply(new THREE.Matrix4().makeRotationX(-Math.PI / 2)); M.setPosition(P); M.multiply(new THREE.Matrix4().makeTranslation(cx, cy, o.lie ? .003 : 0)).multiply(new THREE.Matrix4().makeScale(BW, BH, 1)); a.cast.matrixWorld.copy(M); }
    else { const R = this.right, r = new THREE.Vector3(R.x, 0, R.z).normalize(), U = new THREE.Vector3().crossVectors(this.back, r).normalize(), a0 = (o.rot || 0), rr = r.clone().multiplyScalar(Math.cos(a0)).addScaledVector(U, -Math.sin(a0)), uu = U.clone().multiplyScalar(Math.cos(a0)).addScaledVector(r, Math.sin(a0)), z = this.back; const O = P.clone().addScaledVector(rr, cx).addScaledVector(uu, cy); M.makeBasis(rr.multiplyScalar(BW), uu.multiplyScalar(BH), z).setPosition(O); }
    a.mesh.matrixWorld.copy(M); a.mesh.matrixWorldNeedsUpdate = false; const u = a.u, F = { ...this.look.figure, ...(o.light || {}) }, nh = new THREE.Vector3(this.back.x, 0, this.back.z).normalize(); u.up.value = fixed ? 0 : 1; u.nrm.value.copy(nh); u.foot.value.copy(P).addScaledVector(nh, o.front || 0); u.expo.value = this.look.expo ?? 1; u.alpha.value = o.alpha ?? 1;
    const lit = o.lit ?? 1, ti = rgbL(o.tint || F.tint || '#fff').map(x => (o.tint ? x : Math.max(x, .6)) * lit); u.tint.value.set(...ti); u.dark.value.set(...rgbL(F.dark)); u.rim.value.set(...rgbL(F.rim)); u.shade.value = o.shade ?? F.shade; u.rimK.value = Math.min(.14, o.rimK ?? F.rimK); u.shade.value = Math.min(.3, u.shade.value); const cm = Math.min(6, (box[3] - box[1]) * .045), ly = F.high ?? .35; u.L.value.set((F.side ?? -1) * fx * fx * cm * q / a.cv.width, ly * cm * q / a.cv.height); u.lod.value = clamp(Math.log2(cm * q / 3), 0, 7);
    const gap = (this.cam.ap || 0) * this.f * Math.abs(1 / this.cam.focus - 1 / s.d) * Math.sqrt(Math.PI / N) * q / (s.px * k); u.fog.value.set(gap > 1 ? gap * .8 / a.cv.width : 0, gap * .8 / a.cv.height, gap > 1 ? Math.log2(gap) : 0);                     // canvas pixels between two lens samples
    u.hz.value = 0; if (this.look.haze) { const Z = this.look.haze; u.haze.value.set(...rgbL(Z.color)); u.hz.value = clamp((s.d - Z.from) / (Z.to - Z.from)) * (Z.max ?? .5); }
    a.cast.visible = (o.shadow ?? 1) > .01; const it = { a, name, P, o, spots: [] };
    const cc = o.contact ?? (o.live || o.shadow ? 1 : 0); if (cc > 0 && !fixed) it.ground = () => { const lift = clamp(1 - (o.up || 0) / 40), F = it.points && it.points.feet, W0 = b[2] - b[0], L = Array.isArray(F) && F.length && Array.isArray(F[0]) ? F.slice(0, 2).map(f => [f[0] * fx, 15, clamp(1 + (f[1] || 0) / 14)]) : [[(o.footX || 0), o.foot ?? clamp(W0 * .42, 3, 46), 1]];
      L.forEach(([x, r, k], i) => { const m = a.spots[i], w = r * (1 + (1 - lift) * .6) * sc; m.material.opacity = (this.look.figure.contact ?? .72) * cc * lift * k; m.scale.set(w * 2.9, w * 1.35, 1); m.position.set(P.x + this.right.x * x * sc, p[1] + .004 + i * .001, P.z + this.right.z * x * sc); if (m.material.opacity > .02) it.spots.push(m); }); };
    this.items.push(it); return it;
  }
  // a big drawing over the blurred set. Origin = middle of the picture, 1 unit = `unit` pixels
  insert(draw, o = {}) { this.lays.push({ draw, o }); return this; }
  over(draw) { this.tops.push({ draw, o: { flat: true, over: true } }); return this; }
}
function pen(c, q, over) { const K = T.ink ? T.ink(c, LOOK()) : { ctx: c }; if (K.reset) K.reset(q, 1); K.over = over; K.heavy = Math.pow(over, .58); return K; }       // K.over = canvas pixels per pixel of the final picture
function place(c, k) { c.fov = k.fov; c.aspect = W / H; c.position.set(...k.p); const r = k.roll || 0; c.up.set(Math.sin(r), Math.cos(r), 0); c.lookAt(...k.l); c.updateProjectionMatrix(); c.updateMatrixWorld(true); return c; }
function paint2(l, look) { const a = FLAT[flats] || (FLAT[flats] = new Paint()); flats++; if (a.cv.width !== W) { a.cv.width = W; a.cv.height = H; a.tex.dispose(); } const c = a.ctx, u = l.o.unit || 1, z = l.o.zoom || 1; c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); c.save(); if (!l.o.over) c.setTransform(u * z, 0, 0, u * z, W / 2 + (l.o.x || 0), H / 2 + (l.o.y || 0)); const K = pen(c, l.o.over ? 1 : u * z, 1); l.draw(K, c); c.restore(); a.tex.needsUpdate = true; return a.tex; }

// ---------- shots, light, cuts
const WORLDS = new Map(), lens = new Lens(document.getElementById('c')); G.renderer = lens.r; MIR.tMir.value = lens.mir.texture; MIR.mirM.value = lens.mirM; const cam = new THREE.PerspectiveCamera(30, W / H, .04, 260);
export const SETS = window.SETS3 = window.SETS3 || {};
function world(shot) { const id = shot.set + JSON.stringify(shot.opts || {}); if (!WORLDS.has(id)) { const m = SETS[shot.set]; if (!m) throw new Error(`shot ${shot.id}: no set "${shot.set}" (${Object.keys(SETS).join(' ')})`); const w = new World(m, shot.opts || {}); w.shown = new Set(); w.id = id; WORLDS.set(id, w); } return WORLDS.get(id); }
const lookOf = (w, s, t, u) => { const L = w.set.looks || {}, n = typeof s.time === 'function' ? s.time(t, u) : s.time, a = Array.isArray(n) ? deep(DAY, L[n[0]]) : deep(DAY, L[n || Object.keys(L)[0]]); let r = a; if (n && !Array.isArray(n) && !L[n]) throw new Error(`shot ${s.id}: no look "${n}" (${Object.keys(L).join(' ')})`); if (Array.isArray(n)) r = blend(a, deep(DAY, L[n[1]]), n[2]); const o = typeof s.look === 'function' ? s.look(t, u) : s.look; return deep(r, o); };
// between two looks: time: t => ['night', 'lamp', S.ease(t, .5, .2)]
function blend(a, b, k) { if (typeof a === 'number' && typeof b === 'number') return lerp(a, b, k); if (typeof a === 'string' && a[0] === '#' && typeof b === 'string') return '#' + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString(); if (Array.isArray(a) && Array.isArray(b)) { if (a.length && b.length && typeof a[0] === 'number') return a.map((x, i) => lerp(x, b[i], k)); const n = new Map(); a.forEach(l => n.set(l.name, { ...l, i: l.i * (1 - k) })); b.forEach(l => { const q = a.find(x => x.name === l.name); n.set(l.name, q ? blend(q, l, k) : { ...l, i: l.i * k }); }); return [...n.values()]; } if (a && b && typeof a === 'object' && typeof b === 'object') { const r = { ...a }; for (const q in b) r[q] = q in a ? blend(a[q], b[q], k) : b[q]; return r; } return k < .5 ? a ?? b : b ?? a; }

let shots = [], N = 16;
function setUp(s, time, shift, dry) {
  const t = time - s.t0, u = clamp(t / (s.t1 - s.t0)), w = world(s); used = 0; flats = 0; w.reset(); w.shown.clear(); T.now = `${s.id} ${time.toFixed(2)} s`; const look = lookOf(w, s, t, u), S = new Stage(w, s, look); S.time = time; S.t = t; S.u = u; S.dry = dry;
  const camF = typeof s.cam === 'function' ? s.cam : CAM.push(s.cam || Object.keys(w.cams)[0]), C = x => { let k = { fov: 32, ap: 0, ...camF(x, clamp(x / (s.t1 - s.t0)), S) }; k.focus = Array.isArray(k.focus) ? Math.hypot(...k.p.map((v, i) => v - k.focus[i])) : typeof k.focus === 'number' ? k.focus : Math.hypot(...k.p.map((v, i) => v - k.l[i])); return shift ? swing(k, shift(x)) : k; };
  const k0 = C(t); S.aim(k0); { const n = typeof s.time === 'function' ? s.time(t, u) : s.time || Object.keys(w.set.looks || {})[0], m = Array.isArray(n); if (w.set.update) w.set.update(t, { time: m ? n[n[2] < .5 ? 0 : 1] : n, mix: m ? n : null, S, T: time, look }); } s.draw(S, t, u); return { t, u, w, look, S, C, k0 };
}
function one(s, time, shift = null) {
  const { t, u, w, look, S, C, k0 } = setUp(s, time, shift); w.dim = S.dims; w.use(look); w.extra && w.extra.forEach(m => { if (!w.shown.has(m)) m.visible = false; });
  // figures: far ones first; the cards enter the scene only for this picture
  const add = []; S.items.forEach(i => { if (i.ground) i.ground(); add.push(i.a.mesh); if (i.a.cast.visible) add.push(i.a.cast); add.push(...i.spots); i.a.mesh.renderOrder = 0; }); add.forEach(m => w.scene.add(m));
  const eps = 1 / 25, fast = k0.smear || shift, mv = () => { const a = C(t - eps * .25), b = C(t + eps * .25), pt = q => { const c = place(new THREE.PerspectiveCamera(), q); return new THREE.Vector3(...k0.l).project(c); }, A = pt(a), B = pt(b); return [(A.x - B.x) / 2, (A.y - B.y) / 2]; }; let smear = [0, 0]; if (fast) { smear = mv(); const m = Math.hypot(...smear); if (m > .5) smear = smear.map(x => x * .5 / m); if (m < .004) smear = [0, 0]; }
  const ins = S.lays.length, bl = ins ? Math.max(...S.lays.map(l => l.o.blur ?? 1)) : 0, dim = ins ? Math.max(...S.lays.map(l => l.o.dim ?? 0)) : 0;
  const n = ins && bl > .3 ? Math.min(N, 8) : N; lens.shoot(w, dt => { const k = dt ? C(t + dt) : k0; place(cam, k); return { cam, focus: k.focus, ap: ins && bl > .3 ? 0 : k.ap || 0 }; }, look, { N: n, blur: bl, shutter: fast ? 0 : (k0.shutter ?? .35) / 25, dim, dimTo: rgbS(look.figure.dark) }); add.forEach(m => w.scene.remove(m));
  const F = look.figure; for (const l of S.lays) lens.layer(paint2(l, look), look, { alpha: l.o.alpha, tint: rgbL(l.o.tint || F.tint), dark: rgbS(l.o.dark || F.dark), rim: rgbS(F.rim), shade: l.o.shade, rimK: l.o.rimK, L: [(F.side ?? -1) * 70 / W, 45 / H] });
  if (s.words) s.words(S, t, u); if (T.over) T.over(S, time); for (const l of S.tops) lens.layer(paint2(l, look), look, { flat: true, alpha: l.o.alpha, tint: [1, 1, 1] }); window.STAGE = S; return { smear };
}
// a shot that is not written yet, or whose file is broken: a grey card with its name, the seconds and the message
function slate(s, time) { flats = 0; lens.empty([.42, .4, .47]); lens.layer(paint2({ o: { over: true }, draw(K, c) { c.fillStyle = '#fff'; c.textAlign = 'center'; c.font = '700 200px sans-serif'; c.fillText(s.id, W / 2, 560); c.font = '40px sans-serif'; c.fillText(`${(time - s.t0).toFixed(2)} of ${(s.t1 - s.t0).toFixed(2)} s`, W / 2, 660); c.fillText(String(s.missing).slice(0, 90), W / 2, 740); } }, {}), {}, { flat: true }); lens.finish(); }
const swing = (k, [x, y]) => { const d = k.l.map((v, i) => v - k.p[i]), c = Math.cos(x), s = Math.sin(x), L = Math.hypot(d[0], d[2]); return { ...k, l: [k.p[0] + d[0] * c - d[2] * s, k.l[1] + L * y, k.p[2] + d[0] * s + d[2] * c] }; };
const DIR = { l: [-1, 0], r: [1, 0], u: [0, 1], d: [0, -1] }, cutOf = s => { const c = typeof s.cut === 'object' && s.cut ? s.cut : { type: s.cut || 'cut' }; return { dur: { whip: .36, match: .4 }[c.type] || 0, ...c }; };
export function draw(time) {
  time = clamp(time, 0, window.DURATION - 1e-4); let i = 0; while (i < shots.length - 1 && time >= shots[i + 1].t0 - 1e-6) i++; const s = shots[i], c = cutOf(s), nx = shots[i + 1], cn = nx ? cutOf(nx) : {}; let shift = null, zoom = 1, at = [.5, .5];
  // a whip: the end of the last shot swings away, the next one swings in from the other side, both smeared. A match: in on `at`, straight cut, out from `to`
  if (cn.dur && time > nx.t0 - cn.dur / 2) { const h = cn.dur / 2, x = (time - nx.t0 + h) / h; if (cn.type === 'whip') { const d = DIR[cn.dir || 'l']; shift = q => { const e = clamp((q + s.t0 - nx.t0 + h) / h); return [-d[0] * .9 * e * e * e, d[1] * .7 * e * e * e]; }; } else { zoom = 1 + ((cn.zoom || 1.35) - 1) * Math.pow(x, 2.2); at = [(cn.at || [960, 540])[0] / W, 1 - (cn.at || [960, 540])[1] / H]; } }
  else if (c.dur && i && time < s.t0 + c.dur / 2) { const h = c.dur / 2, x = 1 - (time - s.t0) / h; if (c.type === 'whip') { const d = DIR[c.dir || 'l']; shift = q => { const e = 1 - clamp(q / h); return [d[0] * .9 * e * e * e, -d[1] * .7 * e * e * e]; }; } else { zoom = 1 + ((c.zoom || 1.35) - 1) * Math.pow(x, 2.2); const p = c.to || c.at || [960, 540]; at = [p[0] / W, 1 - p[1] / H]; } }
  if (s.missing) { slate(s, time); return s; }
  const r = one(s, time, shift); lens.finish({ smear: r.smear, zoom, at, fade: s.fade ? s.fade(time - s.t0) : 1 }); return s;
}
export function start(o = {}) {
  N = o.samples || 16; const TM = window.TIMES || {}; let end = 0; shots = (window.SHOTS || []).map(s => ({ ...s })).filter(s => !Object.keys(TM).length || TM[s.id] || s.dur); if (!shots.length && !Object.keys(TM).length) throw new Error('no shots: shots/*.js must do SHOTS.push({...})');
  for (const id in TM) if (!shots.some(s => s.id === id)) shots.push({ id, missing: (window.BROKEN || []).find(b => new RegExp(`(^|_)${id}[_.]`).test(b)) || 'not there yet' });
  shots.forEach(s => { if (TM[s.id]) [s.t0, s.t1] = TM[s.id]; else { s.t0 = s.t0 ?? end; s.t1 = s.t1 ?? s.t0 + (s.dur || 3); } end = Math.max(end, s.t1); }); shots.sort((a, b) => a.t0 - b.t0); window.DURATION = T.duration = end; window.SHOTLIST = shots.map(s => ({ id: s.id, t0: s.t0, t1: s.t1, hero: s.hero, still: s.still, missing: !!s.missing })); window.draw = draw; window.SAMPLES = n => { N = n; }; window.LENS = lens;
}
// ---------- what a machine can see: feet that slide while they stand, a hero outside the picture, too small or hidden behind a thing
export function audit(only = []) {
  const bad = [], add = (k, s, t, x) => { const m = `${k} ${s.id} ${t.toFixed(2)} s: ${x}`; if (!bad.some(b => b.startsWith(`${k} ${s.id}`) && b.endsWith(x))) bad.push(m); }, ray = new THREE.Raycaster();
  for (const s of shots) if (!s.missing && (!only.length || only.includes(s.id))) try {
    let last = new Map(), slide = new Map(), lost = 0, seenHero = false; const n = Math.round((s.t1 - s.t0) * 25);
    for (let f = 0; f < n; f++) {
      const time = s.t0 + f / 25, { S, w, k0 } = setUp(s, time, null, true), now = new Map();
      for (const a of S.seen) {
        const P = a.A.points || {}, k = (a.o.scale || 1) / 100, fx = a.o.flip ? -1 : 1, pt = q => new THREE.Vector3(a.p[0] + S.right.x * q[0] * k * fx, a.p[1] + (a.o.up || 0) / 100 - q[1] * k, a.p[2] + S.right.z * q[0] * k * fx), feet = Array.isArray(P.feet) && Array.isArray(P.feet[0]) ? P.feet.map(q => ({ v: pt(q), up: -q[1] })) : [], id = a.id; feet.y = a.p[1] + (a.o.up || 0) / 100; now.set(id, feet); const was = last.get(id);
        if (was && Math.abs(was.y - feet.y) < .003) was.forEach((q, i) => { const r = feet[i]; if (!r) return; const d = Math.abs(r.v.clone().sub(q.v).dot(S.right)), key = id + i; if (q.up < .6 && r.up < .6 && d > .012) { slide.set(key, (slide.get(key) || 0) + d); if (slide.get(key) > .08) add('foot-slide', s, time, `${a.name}: a foot that stands on the floor moves`); } else slide.set(key, 0); });
        const T0 = TOON.puppet && TOON.puppet.table && TOON.puppet.table[a.name], hero = s.hero ? s.hero === a.name : T0 && T0.hero; if (!hero || !P.head) continue; seenHero = true; const h = S.at(pt(P.head).toArray()), r = (P.headR || 28) * h.px * (a.o.scale || 1);
        if (h.X < -r * .2 || h.X > W + r * .2 || h.Y < -r * .2 || h.Y > H + r * .2) lost++; else if (r * 2 < H * .05) add('hero-lost', s, time, `${a.name} is very small (head ${Math.round(r * 2)} px)`);
        if (f === (n >> 1)) { const c = new THREE.Vector3(...k0.p), g = pt(P.head), dir = g.clone().sub(c), L = dir.length(); ray.set(c, dir.normalize()); ray.far = L - .05; w.scene.updateMatrixWorld(true); const hit = ray.intersectObjects(w.set.group.children, true).find(x => x.object.visible && !x.object.material.transparent); if (hit) add('face-covered', s, time, `${a.name}: something of the set stands before the head`); }
      }
      last = now;
    }
    if (seenHero && lost > n * .6) add('hero-lost', s, s.t0, 'the head of the hero is outside the picture most of the time');
  } catch (e) { bad.push(`error ${T.now}: ${e.message}`); }
  return bad;
}
export { CAM, G, THREE };
