// (minute 2) Living-set helpers shared by the exterior sets (city, night road, jail, desert ride). Everything
// is a pure function of the shot time t (any frame can be rendered alone), most of it on twos like the puppets.
// Blender coordinates in (x right, y away from the camera, z up); three = (x, z, -y).
import { THREE, rng, softDiscTex, radialTex, FACE_ZONES } from './core.js';
import { V, MB, M } from './lowpoly.js';
import { walkOf } from './cast.js';

export const T3 = (x, y, z = 0) => [x, z, -y];

// Every ground point a character of any shot of this set occupies: its spot and, for a moving character (cast.path), its
// whole path sampled every 0.4 m. [x, y, extra radius]: a rider adds 1.4 m (the horse's length).
export function castSpots(all) {
  const out = [];
  for (const e of all) for (const c of e.cast || []) { const r = c.ride ? 1.4 : 0; for (const [x, y] of castTrack(e, c, 0.4)) out.push([x, y, r]); }
  return out;
}
// (round 8) every ground point one cast entry takes over its shot: the spot, the walk (cast.path) sampled every `step`
// metres and the body steps (cast.body { step: [dx, dy] }, cumulative) - the scatter of any set keeps the whole track clear
export function castTrack(e, c0, step = 0.25) {
  // (round 9) a walk in / out (cast enter / exit) is a path from its start point
  const WK = (c0.enter || c0.exit) && !c0.path ? walkOf(c0) : null, c = WK ? Object.assign({}, c0, { at: WK.at, path: WK.path }) : c0;
  const out = [[c.at[0], c.at[1]]], dur = (e.end - e.start) || 0;
  if (c.path && dur) { const t0 = c.path.t0 ?? 0, t1 = Math.min(c.path.t1 ?? dur, dur), [vx, vy] = c.path.v, L = Math.hypot(vx, vy) * Math.max(0, t1 - t0), n = Math.ceil(L / step);
    for (let i = 1; i <= n; i++) { const s = ((t1 - t0) * i) / n; out.push([c.at[0] + vx * s, c.at[1] + vy * s]); } }
  let bx = c.at[0], by = c.at[1];
  for (const k of (c.body || []).filter((k) => k.step).sort((a, b) => a.t - b.t)) {
    const [dx, dy] = k.step, n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / step));
    for (let i = 1; i <= n; i++) out.push([bx + (dx * i) / n, by + (dy * i) / n]);
    bx += dx; by += dy;
  }
  return out;
}
export const nearSpotFn = (spots, margin) => (x, y, r = 0) => spots.some(([sx, sy, sr]) => Math.hypot(x - sx, y - sy) < margin + sr + r);

// Glowing points (fireflies, motes, sparks): a sharp core and a soft halo, additive, on the bloom layer.
// set(i, [x, y, z] three, brightness); commit() after the frame's sets.
export function glowPoints(fx, pipe, n, size, color, { core = 2.2, halo = 0.5, additive = true } = {}) {
  const g = new THREE.BufferGeometry(), a = new Float32Array(n * 3), c = new Float32Array(n * 3);
  g.setAttribute('position', new THREE.BufferAttribute(a, 3)); g.setAttribute('color', new THREE.BufferAttribute(c, 3));
  const kS = pipe.SS * (1080 / pipe.H) * 0.5;
  const mk = (s, tex, k) => new THREE.Points(g, new THREE.PointsMaterial({ size: s * kS, map: tex, vertexColors: true, color: new THREE.Color(color).multiplyScalar(k), transparent: true, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending, depthWrite: false }));
  const p1 = mk(size, softDiscTex, core), p2 = halo ? mk(size * 4, radialTex, halo) : null; p1.layers.enable(2); fx.add(p1); if (p2) { p2.layers.enable(2); fx.add(p2); }
  p1.frustumCulled = false; if (p2) p2.frustumCulled = false;
  return { set(i, p, b) { a.set(p, i * 3); c.set([b, b, b], i * 3); }, commit() { g.attributes.position.needsUpdate = g.attributes.color.needsUpdate = true; } };
}

// A particle that is nearer than a head and inside its screen circle is not drawn (FACE_ZONES is filled by runShot after
// the cast is added). Same rule as the road camp's embers: nothing ever crosses a face.
export function faceMask(camera) {
  camera.updateMatrixWorld(); const m = camera.matrixWorldInverse.elements;
  const view = (x, y, z) => [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], -(m[2] * x + m[6] * y + m[10] * z + m[14])];
  const heads = FACE_ZONES.map((f) => { const [vx, vy, d] = view(...f.c); return d > 0.2 ? [vx / d, vy / d, (f.r * 1.15) / d, d] : null; }).filter(Boolean);
  return (p, rad = 0.05) => { const [vx, vy, d] = view(...p); if (d <= 0.05) return false; const X = vx / d, Y = vy / d, rr = rad / d;
    for (const [hx, hy, hr, hd] of heads) if (d < hd + 0.3 && (X - hx) ** 2 + (Y - hy) ** 2 < (hr + rr) ** 2) return true; return false; };
}

// Dust kicked up by moving feet / hooves: faceted puffs (like the chimney smoke) spawned on twos at the emitter's ground
// point, each one rising a little, drifting back, growing and fading. emit(ts) -> Blender [x, y, z] of the kick point at
// time ts (it is called for spawn times before 0 too, so the trail already exists on the first frame).
export function dustTrail(fx, emit, o = {}) {
  const n = o.n ?? 16, every = o.every ?? 1 / 12, life = o.life ?? 1.0, s0 = o.s0 ?? 0.1, s1 = o.s1 ?? 0.5, rise = o.rise ?? 0.3, A = o.alpha ?? 0.6, drift = o.drift || [-0.4, 0, 0];
  const sun = (o.sun || new THREE.Vector3(-0.7, 0.5, 0.4)).clone().normalize(), lit = new THREE.Color(o.lit || '#e6c39a'), sh = new THREE.Color(o.shade || '#a8805e');
  const geo = new THREE.IcosahedronGeometry(1, 1).toNonIndexed(), p = geo.attributes.position, cols = [];
  for (let i = 0; i < p.count; i += 3) { const a = new THREE.Vector3().fromBufferAttribute(p, i), b = new THREE.Vector3().fromBufferAttribute(p, i + 1), c = new THREE.Vector3().fromBufferAttribute(p, i + 2), nn = b.clone().sub(a).cross(c.clone().sub(a)).normalize();
    const k = Math.max(0, nn.dot(sun)) * 0.85 + 0.15 + 0.08 * nn.y, col = sh.clone().lerp(lit, Math.min(1, k)); for (let j = 0; j < 3; j++) cols.push(col.r, col.g, col.b); }
  geo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  const puffs = Array.from({ length: n }, () => { const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, fog: true })); m.renderOrder = 3; fx.add(m); return m; });
  return { puffs, update(t, hide) {
    const tt = Math.floor(t * 12 + 1e-6) / 12, k0 = Math.floor(tt / every + 1e-6);
    puffs.forEach((m, i) => { const k = k0 - i, ts = k * every, age = tt - ts, u = age / life;
      if (u < 0 || u > 1) { m.visible = false; return; }
      const e = emit(ts); if (!e) { m.visible = false; return; }   // (round 6) emit may return null: no puff from that drawing
      const R = rng(1000 + ((k * 7919) >>> 0) % 100000), jx = (R() - 0.5) * 0.25, jy = (R() - 0.5) * 0.3;
      const pos = T3(e[0] + jx + drift[0] * age, e[1] + jy + drift[1] * age, e[2] + 0.06 + rise * Math.pow(u, 0.7) + drift[2] * age);
      const s = (s0 + (s1 - s0) * Math.pow(u, 0.6)) * (0.8 + 0.4 * R()), op = A * Math.min(1, u / 0.1) * Math.pow(1 - u, 1.3);
      m.visible = !(hide && hide(pos, s)); m.position.set(...pos); m.scale.set(s, s * 0.75, s); m.rotation.set(R() * 6, R() * 6, u * 0.8); m.material.opacity = op; });
  } };
}

// Small birds (pigeons, swallows) in 3D: a faceted body and two wings that flap about the body axis. path(t) -> Blender
// [x, y, z] and heading (rad, 0 = +x). Returns the group and update(t).
function birdMB(seed, s = 1) {
  const body = new MB(seed); body.box(V(0, 0, 0), [0.26 * s, 0.075 * s, 0.065 * s], { mi: 0, bevel: 0.015 * s }); body.box(V(0.15 * s, 0, 0.018 * s), [0.075 * s, 0.055 * s, 0.055 * s], { mi: 0, bevel: 0.012 * s });
  body.poly([V(-0.12 * s, 0, 0), V(-0.24 * s, -0.06 * s, 0), V(-0.24 * s, 0.06 * s, 0)], 0, 0);
  const wing = (sd) => { const w = new MB(seed + (sd > 0 ? 1 : 2)); w.poly([V(0.07 * s, 0, 0), V(-0.02 * s, sd * 0.3 * s, 0), V(-0.1 * s, sd * 0.24 * s, 0), V(-0.06 * s, 0, 0)], 0, 0); return w; };
  return [body, wing(1), wing(-1)];
}
export function birds3D(scene, W, list, { color = '#4a4650', s = 1 } = {}) {
  const mats = [M(color, { var: 0.05 })], items = list.map((path, i) => {
    const [b, wl, wr] = birdMB(150 + i * 3, s), g = new THREE.Group(), gb = W.mesh(b, mats), gl = W.mesh(wl, mats), gr = W.mesh(wr, mats);
    g.add(gb, gl, gr); g.traverse((m) => { if (m.isMesh) m.castShadow = true; }); scene.add(g); return { g, gl, gr, path, ph: i * 1.7 }; });
  return { update(t) { for (const it of items) { const [x, y, z, hd, flap = 1] = it.path(t); it.g.position.set(...T3(x, y, z)); it.g.rotation.set(0, hd, 0.12 * Math.sin(t * 2.1 + it.ph));
    const f = flap * 0.85 * Math.sin(t * 2 * Math.PI * 3.1 + it.ph); it.gl.rotation.x = f; it.gr.rotation.x = -f; } } };
}

// (round 9) living things stay 2D: birds2D is a drop-in for birds3D (same arguments, same path(t) -> [x, y, z, heading,
// flap]) that draws each bird as roverArt's flying 'M' (birds(): two curved wing strokes meeting at the body) on a flat
// card facing the camera, flapping on twos through five drawings (wings up, half, level, half, down). heading only picks
// the side the bird faces; flap 0 glides (wings level). s scales the wingspan (0.62 m at s = 1); no cast shadow (birds fly
// high). opt.alpha fades a far flock.
let BIRD_TEX = null;
function birdTextures() {
  if (BIRD_TEX) return BIRD_TEX;
  BIRD_TEX = [-1, -0.5, 0, 0.5, 1].map((f) => {
    const c = document.createElement('canvas'); c.width = 128; c.height = 64; const g = c.getContext('2d');
    // roverArt birds(): M (px-12k, py-fl) Q (px-5k, py-6k) (px, py) Q (px+5k, py-6k) (px+12k, py-fl), stroke 2.6k; here k = 5
    const k = 5, px = 64, py = 34, fl = f * 5.5 * k;
    g.strokeStyle = '#fff'; g.lineWidth = 2.6 * k; g.lineCap = 'round'; g.lineJoin = 'round';
    g.beginPath(); g.moveTo(px - 12 * k, py - fl); g.quadraticCurveTo(px - 5 * k, py - 6 * k, px, py); g.quadraticCurveTo(px + 5 * k, py - 6 * k, px + 12 * k, py - fl); g.stroke();
    // a small body under the join (the drawing reads as a bird, not a tick, at 960 wide)
    g.fillStyle = '#fff'; g.beginPath(); g.ellipse(px, py + 1.5, 2.2 * k * 0.55, 1.5 * k * 0.55, 0, 0, Math.PI * 2); g.fill();
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
  });
  return BIRD_TEX;
}
export function birds2D(scene, W, list, { color = '#4a4650', s = 1, alpha = 1 } = {}) {
  const tex = birdTextures(), geo = new THREE.PlaneGeometry(0.62 * s, 0.31 * s);
  const mats = tex.map((map) => new THREE.MeshBasicMaterial({ map, color: new THREE.Color(color), transparent: true, opacity: alpha, alphaTest: 0.05, depthWrite: false, side: THREE.DoubleSide, fog: true }));
  const items = list.map((path, i) => { const m = new THREE.Mesh(geo, mats[2]); m.renderOrder = 2; m.frustumCulled = false; scene.add(m); return { m, path, ph: i * 1.7 }; });
  return { update(t, camera) {
    const tt = Math.floor(t * 12 + 1e-6) / 12;
    for (const it of items) { const [x, y, z, hd = 0, flap = 1] = it.path(tt); it.m.position.set(...T3(x, y, z));
      if (camera) it.m.quaternion.copy(camera.quaternion); else it.m.rotation.set(0, 0, 0);
      it.m.scale.x = Math.cos(hd) < 0 ? -1 : 1;
      const f = flap * Math.sin(tt * 2 * Math.PI * 3.1 + it.ph), idx = Math.max(0, Math.min(4, Math.round((f + 1) * 2)));
      it.m.material = mats[idx]; }
  } };
}

// (round 9) perched ravens in 2D, a drop-in for kitA_props ravens(): the same list ({ at: Blender [x, y, z] of the feet,
// face (deg, the 3D yaw: the bird looks screen-left when cos(face) < 0), s, turns: [[t, yaw]], ruffle: t }) and
// update(t, camera). Drawn in roverArt's language on a camera-facing card: flat black body with one lighter band, a wedge
// tail, the folded wing, a round head, a grey beak, a white eye with pupil and glint, thin legs gripping the post. On twos:
// a turn of 20 degrees or more turns the head to look back; the ruffle opens the wing over six drawings.
const RAVEN_TEX = {};
function ravenTextures(col, beak) {
  const key = col + beak; if (RAVEN_TEX[key]) return RAVEN_TEX[key];
  const draw = (look, wing) => {
    const c = document.createElement('canvas'); c.width = 256; c.height = 256; const g = c.getContext('2d');
    const P = (pts, fill) => { g.fillStyle = fill; g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill(); };
    const E = (x, y, rx, ry, a, fill) => { g.fillStyle = fill; g.beginPath(); g.ellipse(x, y, rx, ry, a, 0, Math.PI * 2); g.fill(); };
    const light = '#3a3744', dark = col;
    g.strokeStyle = '#3a3438'; g.lineWidth = 6; g.lineCap = 'round';
    for (const [x0, x1] of [[118, 112], [140, 146]]) { g.beginPath(); g.moveTo(x0, 196); g.lineTo(x1, 236); g.stroke(); g.beginPath(); g.moveTo(x1 - 12, 240); g.lineTo(x1 + 12, 240); g.stroke(); }
    P([[78, 170], [18, 214], [34, 222], [96, 188]], dark);                       // tail
    E(128, 160, 66, 42, -0.32, dark); E(136, 146, 50, 22, -0.32, light);         // body and its lit band
    if (wing) { P([[104, 150], [60, 64 + (1 - wing) * 60], [96, 86 + (1 - wing) * 40], [150, 140]], light); P([[110, 152], [74, 92 + (1 - wing) * 50], [140, 146]], dark); }
    else P([[90, 176], [176, 128], [150, 172]], '#17151c');                         // the folded wing's edge
    const hx = 182, hy = 100, d = look ? -1 : 1;
    E(hx, hy, 32, 29, 0, dark); E(hx + 4 * d, hy - 10, 20, 9, 0, light);
    P([[hx + 26 * d, hy - 6], [hx + 66 * d, hy + 4], [hx + 26 * d, hy + 12]], beak);
    E(hx + 12 * d, hy - 4, 8, 8, 0, '#f2efe8'); E(hx + 14 * d, hy - 3, 4.5, 4.5, 0, '#111'); E(hx + 15.5 * d, hy - 5, 1.6, 1.6, 0, '#fff');
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
  };
  RAVEN_TEX[key] = { fwd: draw(false, 0), back: draw(true, 0), half: draw(false, 0.55), open: draw(false, 1) };
  return RAVEN_TEX[key];
}
export function ravens2D(scene, list, { color = '#1f1d25', beak = '#5a5660' } = {}) {
  const tx = ravenTextures(color, beak), mat = (map) => new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.05, depthWrite: true, side: THREE.DoubleSide, fog: true });
  const M4 = { fwd: mat(tx.fwd), back: mat(tx.back), half: mat(tx.half), open: mat(tx.open) };
  const items = list.map((r) => { const s = r.s ?? 1.6, w = 0.25 * s, geo = new THREE.PlaneGeometry(w, w); geo.translate(0, w * 0.5 - w * 0.06, 0);
    const m = new THREE.Mesh(geo, M4.fwd); m.position.set(...T3(...r.at)); scene.add(m); return { r, m, dir: Math.cos(((r.face ?? 180) * Math.PI) / 180) < 0 ? -1 : 1 }; });
  return { update(t, camera) {
    const n = Math.floor(t * 12 + 1e-6);
    for (const { r, m, dir } of items) {
      let yaw = 0; for (const [tk, d] of r.turns || []) if (n >= Math.floor(tk * 12 + 1e-6)) yaw = d;
      const a = r.ruffle != null ? n - Math.floor(r.ruffle * 12 + 1e-6) : -1, open = a >= 0 && a < 6 ? [0.5, 1.0, 0.8, 1.0, 0.5, 0.15][a] : 0;
      m.material = open > 0.7 ? M4.open : open > 0.3 ? M4.half : Math.abs(yaw) >= 20 ? M4.back : M4.fwd;
      if (camera) m.quaternion.copy(camera.quaternion); m.scale.x = dir;
    } } };
}

// A cloth flag flying from a vertical pole, toward +x (Blender), redrawn every frame from a travelling wave.
// base: Blender V of the hoist's lower corner. tex: a canvas texture (stars and stripes by default).
export function flagTex() {
  const c = document.createElement('canvas'); c.width = 260; c.height = 156; const g = c.getContext('2d');
  for (let i = 0; i < 13; i++) { g.fillStyle = i % 2 ? '#eee5d0' : '#a5423b'; g.fillRect(0, Math.floor((i * 156) / 13), 260, 13); }
  g.fillStyle = '#2f3d5a'; g.fillRect(0, 0, 108, 84);
  g.fillStyle = '#eee5d0'; for (let r = 0; r < 5; r++) for (let k = 0; k < 6 - (r % 2); k++) { g.beginPath(); g.arc(10 + k * 17.5 + (r % 2) * 8.7, 10 + r * 16, 2.8, 0, 6.3); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
export function clothFlag(scene, base, { L = 1.2, H = 0.7, tex = null, amp = 0.1, speed = 6.8, dir = 1 } = {}) {
  const g = new THREE.PlaneGeometry(1, 1, 12, 6), mat = new THREE.MeshLambertMaterial({ map: tex || flagTex(), side: THREE.DoubleSide, flatShading: true });
  const me = new THREE.Mesh(g, mat); me.castShadow = true; me.receiveShadow = true; me.frustumCulled = false; scene.add(me);
  const uv = g.attributes.uv, pos = g.attributes.position;
  const update = (t) => {
    for (let i = 0; i < pos.count; i++) {
      const u = uv.getX(i), v = uv.getY(i), ph = 5.6 * u - speed * t + 0.9 * v, a = amp * Math.pow(u, 0.85);
      const x = base.x + dir * (0.03 + u * L * (1 - 0.03 * (1 - Math.cos(ph)))), y = base.y + a * Math.sin(ph) + 0.03 * u * Math.sin(1.3 * t);
      const z = base.z + v * H - 0.07 * u * u + 0.02 * u * Math.sin(ph * 0.8 + 2.0 * v);
      pos.setXYZ(i, ...T3(x, y, z));
    }
    pos.needsUpdate = true; g.computeVertexNormals();
  };
  update(0); return { mesh: me, update };
}
