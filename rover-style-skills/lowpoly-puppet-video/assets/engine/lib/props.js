// Reusable designed props, all modelled in code (lathe profiles, bevelled boxes, tubes, extrusions).
import { THREE, mat, glowMat, rbox, cyl, sph, lathe, tube, add, group, blob, glow, canvasTex, smoothProfile, instances, rng, extrudeShape } from './core.js';

export const shiny = (color, shin = 40, spec = '#ffffff', o = {}) => new THREE.MeshPhongMaterial({ color: new THREE.Color(color), shininess: shin, specular: new THREE.Color(spec).multiplyScalar(o.k ?? 0.35),
  transparent: !!o.transparent, opacity: o.opacity ?? 1, emissive: new THREE.Color(o.emissive || '#000'), flatShading: !!o.flat });

// ---------------------------------------------------------------- tables & chairs
export function roundTable(P, x, z, o = {}) {
  const g = group(P, [x, 0, z], o.ry || 0), h = o.h ?? 0.62, R = o.r ?? 0.55, wood = mat(o.wood || '#7a4a2c'), dark = mat(o.dark || '#55311f');
  add(g, lathe([[0, h - 0.045], [R - 0.02, h - 0.045], [R, h - 0.03], [R + 0.004, h - 0.012], [R - 0.01, h], [0, h]], 48), wood);
  add(g, cyl(R - 0.07, R - 0.07, 0.08, 40, true), dark, [0, h - 0.085, 0]);
  const legG = lathe(smoothProfile([[0.03, 0], [0.026, 0.06], [0.034, 0.16], [0.024, 0.3], [0.03, h - 0.2], [0.036, h - 0.12], [0.036, h - 0.045]], 24), 12);
  for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + Math.PI / 4; add(g, legG, dark, [Math.cos(a) * (R - 0.12), 0, Math.sin(a) * (R - 0.12)]); }
  blob(g, 0, 0, R * 2.7, R * 2.7, 0.5);
  return g;
}
export function chair(P, x, z, ry, o = {}) {
  const g = group(P, [x, 0, z], ry), wood = mat(o.wood || '#6f4128'), dark = mat(o.dark || '#4e2d1b'), sh = 0.42;
  add(g, rbox(0.42, 0.05, 0.4, 0.02), wood, [0, sh - 0.025, 0]);
  const legG = lathe(smoothProfile([[0.024, 0], [0.02, 0.08], [0.027, 0.18], [0.021, 0.28], [0.025, sh - 0.05]], 16), 10);
  for (const [a, b] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) add(g, legG, dark, [a * 0.17, 0, b * 0.16], [b * 0.05, 0, -a * 0.05]);
  for (const b of [-1, 1]) add(g, rbox(0.34, 0.03, 0.03, 0.012), dark, [0, 0.14, b * 0.165]);
  for (const a of [-1, 1]) add(g, rbox(0.03, 0.03, 0.3, 0.012), dark, [a * 0.175, 0.22, 0]);
  const back = group(g, [0, sh, -0.18]); back.rotation.x = -0.12;
  for (const a of [-1, 1]) add(back, rbox(0.045, 0.56, 0.045, 0.018), dark, [a * 0.18, 0.27, 0]);
  add(back, rbox(0.44, 0.11, 0.04, 0.025), wood, [0, 0.5, 0]);
  add(back, rbox(0.36, 0.06, 0.03, 0.015), wood, [0, 0.3, 0]);
  add(back, rbox(0.36, 0.04, 0.03, 0.012), dark, [0, 0.14, 0]);
  blob(g, 0, -0.02, 0.7, 0.7, 0.4);
  return g;
}
// ---------------------------------------------------------------- glassware
const PROF = {
  whiskey: [[0, 0], [0.042, 0], [0.045, 0.006], [0.045, 0.16], [0.04, 0.185], [0.018, 0.215], [0.014, 0.23], [0.014, 0.275], [0.017, 0.28], [0.017, 0.295], [0, 0.295]],
  wine: [[0, 0], [0.036, 0], [0.038, 0.006], [0.038, 0.18], [0.03, 0.215], [0.014, 0.245], [0.012, 0.3], [0.015, 0.305], [0.015, 0.315], [0, 0.315]],
  squat: [[0, 0], [0.05, 0], [0.054, 0.008], [0.054, 0.11], [0.03, 0.15], [0.016, 0.165], [0.016, 0.2], [0.019, 0.205], [0, 0.205]],
  tall: [[0, 0], [0.032, 0], [0.034, 0.006], [0.034, 0.22], [0.016, 0.25], [0.012, 0.32], [0.015, 0.325], [0, 0.325]],
};
export const GLASS = { amber: '#b8681f', green: '#3f7a46', clear: '#b9cfc8', brown: '#6e3a1c', blue: '#3c5f86', red: '#8a2d2a' };
export function bottle(P, p, color = GLASS.amber, kind = 'whiskey', s = 1, label = true) {
  const g = group(P, p, 0, s);
  add(g, lathe(PROF[kind], 20), shiny(color, 70, '#fff8e8', { k: 0.9 }));
  if (label) { const pr = PROF[kind], r = pr[2][0] + 0.002; add(g, cyl(r, r, 0.07, 20, true), mat('#e6d6b0', { side: THREE.DoubleSide }), [0, pr[3][1] * 0.5, 0]); }
  return g;
}
export function tumbler(P, p, fill = 0.5) {
  const g = group(P, p);
  add(g, lathe([[0, 0], [0.032, 0], [0.036, 0.09], [0.033, 0.09], [0.029, 0.012], [0, 0.012]], 20), shiny('#d8e6e2', 90, '#ffffff', { k: 1, transparent: true, opacity: 0.55 }), [0, 0, 0], [0, 0, 0], 1, { cast: false });
  if (fill > 0) add(g, cyl(0.029, 0.027, 0.08 * fill, 18), shiny('#b5651d', 60, '#ffd9a0', { k: 0.6 }), [0, 0.012 + 0.04 * fill, 0], [0, 0, 0], 1, { cast: false });
  return g;
}

// ---------------------------------------------------------------- barrels, crates, sacks
export function barrel(P, x, z, o = {}) {
  const g = group(P, [x, o.y || 0, z], o.ry || 0, o.s || 1), h = 0.82, R = 0.27;
  const prof = []; for (let i = 0; i <= 12; i++) { const y = (i / 12) * h; prof.push([R + 0.045 * Math.sin(Math.PI * i / 12), y]); }
  add(g, lathe([[0, 0], ...prof, [0, h]], 16), mat(o.wood || '#8a5a34', { flat: true }));
  add(g, cyl(R - 0.02, R - 0.02, 0.01, 16), mat(o.top || '#6b4226'), [0, h + 0.002, 0]);
  for (const y of [0.1, 0.3, 0.52, 0.72]) { const r = R + 0.045 * Math.sin(Math.PI * y / h) + 0.006; add(g, new THREE.TorusGeometry(r, 0.012, 6, 32), mat('#3b3433'), [0, y, 0], [Math.PI / 2, 0, 0]); }
  if (!o.noBlob) blob(P, x, z, 0.9 * (o.s || 1), 0.9 * (o.s || 1), 0.45);
  return g;
}
export function crate(P, x, z, o = {}) {
  const w = o.w ?? 0.6, h = o.h ?? 0.5, d = o.d ?? 0.5, g = group(P, [x, o.y || 0, z], o.ry || 0), wood = mat(o.wood || '#a0703f'), dk = mat(o.dark || '#7b5130');
  add(g, rbox(w - 0.02, h - 0.02, d - 0.02, 0.02), wood, [0, h / 2, 0]);
  const e = 0.045;
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) add(g, rbox(e, h, e, 0.012), dk, [sx * (w / 2 - e / 2), h / 2, sz * (d / 2 - e / 2)]);
  for (const sy of [-1, 1]) { add(g, rbox(w, e, e, 0.012), dk, [0, h / 2 + sy * (h / 2 - e / 2), d / 2 - e / 2]); add(g, rbox(w, e, e, 0.012), dk, [0, h / 2 + sy * (h / 2 - e / 2), -d / 2 + e / 2]);
    add(g, rbox(e, e, d, 0.012), dk, [w / 2 - e / 2, h / 2 + sy * (h / 2 - e / 2), 0]); add(g, rbox(e, e, d, 0.012), dk, [-w / 2 + e / 2, h / 2 + sy * (h / 2 - e / 2), 0]); }
  const diag = Math.hypot(w - 2 * e, h - 2 * e), ang = Math.atan2(h - 2 * e, w - 2 * e);
  add(g, rbox(diag, e * 0.9, 0.02, 0.008), dk, [0, h / 2, d / 2 - 0.005], [0, 0, ang]);
  if (!o.noBlob) blob(P, x, z, w * 1.6, d * 1.6, 0.4, '#140d14', 0.004 + (o.y || 0));
  return g;
}
export function sack(P, x, z, o = {}) {
  const g = group(P, [x, 0, z], o.ry || 0, o.s || 1);
  const pr = smoothProfile([[0.001, 0], [0.2, 0.02], [0.24, 0.16], [0.2, 0.36], [0.07, 0.45], [0.05, 0.5], [0.07, 0.54], [0.001, 0.55]], 30);
  add(g, lathe(pr, 14), mat(o.c || '#bfa57a', { flat: true }), [0, 0, 0], [0, 0, 0], [1, 1, 0.8]);
  add(g, new THREE.TorusGeometry(0.055, 0.014, 6, 16), mat('#7a6040'), [0, 0.47, 0], [Math.PI / 2, 0, 0]);
  blob(P, x, z, 0.7, 0.6, 0.4); return g;
}

// ---------------------------------------------------------------- lamps (return {group, light, flame, update(t)})
export function hangingLamp(P, FX, p, o = {}) {
  const g = group(P, p), brass = shiny('#c99a45', 50, '#fff0c0', { k: 0.8 }), dark = mat('#2e2622');
  const len = o.chain ?? 0.9;
  const pivot = new THREE.Group(); g.add(pivot);
  add(pivot, cyl(0.008, 0.008, len, 6), dark, [0, -len / 2, 0], [0, 0, 0], 1, { cast: false });
  const body = new THREE.Group(); body.position.y = -len; pivot.add(body);
  // shade (green enamel dish) + brass font + glass chimney
  add(body, lathe(smoothProfile([[0.02, 0.02], [0.08, 0.0], [0.2, -0.07], [0.27, -0.12], [0.275, -0.13]], 20), 40), new THREE.MeshPhongMaterial({ color: new THREE.Color(o.shade || '#3d6b55'), shininess: 30, specular: new THREE.Color('#556'), side: THREE.DoubleSide }), [0, -0.05, 0]);
  add(body, lathe([[0, -0.22], [0.07, -0.22], [0.1, -0.27], [0.09, -0.31], [0.05, -0.33], [0, -0.33]], 24), brass);
  const chim = add(body, lathe(smoothProfile([[0.035, -0.2], [0.06, -0.16], [0.07, -0.12], [0.04, -0.07], [0.03, -0.02]], 16), 20), glowMat('#ffd9a0', 1.15, { side: THREE.DoubleSide }), [0, 0, 0], [0, 0, 0], 1, { cast: false });
  add(body, lathe([[0.03, -0.02], [0.04, -0.01], [0.04, 0.03], [0, 0.04]], 16), brass);
  const flame = add(body, sph(0.022, 10, 8), glowMat('#ffb050', 8), [0, -0.15, 0], [0, 0, 0], [1, 1.8, 1], { cast: false });
  const light = new THREE.PointLight(o.color || '#ffdcb4', o.intensity ?? 9, o.distance ?? 10, o.decay ?? 1.7);
  light.position.set(0, -0.2, 0); body.add(light);
  if (o.shadow && !o.pool) { light.castShadow = true; light.shadow.mapSize.set(1024, 1024); light.shadow.radius = o.shadowRadius ?? 7; light.shadow.bias = -0.004; light.shadow.normalBias = 0.02; light.shadow.camera.near = 0.15; }
  let spot = null;
  if (o.pool) { // a downward pool of light under the shade
    spot = new THREE.SpotLight(o.poolColor || '#ffe4c4', o.pool, 0, o.poolAngle ?? 0.8, 1.0, 1.6); spot.position.set(0, -0.18, 0); body.add(spot);
    const tg = new THREE.Object3D(); tg.position.set(0, -3, 0); body.add(tg); spot.target = tg;
    if (o.shadow) { spot.castShadow = true; spot.shadow.mapSize.set(2048, 2048); spot.shadow.radius = o.shadowRadius ?? 6; spot.shadow.bias = -0.0008; spot.shadow.normalBias = 0.015; spot.shadow.camera.near = 0.2; spot.shadow.camera.far = 12; }
  }
  const gl = glow(FX, [0, 0, 0], o.glow ?? 0.55, '#ffbe78', o.glowK ?? 0.14); const gl2 = glow(FX, [0, 0, 0], 0.16, '#ffe6bc', 0.55);
  const base = light.intensity, sbase = spot ? spot.intensity : 0, seed = o.seed || 1, wp = new THREE.Vector3();
  return { g, light, flame, update(t) {
    const sway = o.sway ?? 0.035; pivot.rotation.z = Math.sin(t * 1.3 + seed) * sway; pivot.rotation.x = Math.sin(t * 0.9 + seed * 2) * sway * 0.6;
    const f = 0.88 + 0.12 * (Math.sin(t * 11 + seed) * 0.5 + 0.5) * (0.6 + 0.4 * Math.sin(t * 3.7 + seed * 3)); light.intensity = base * f; if (spot) spot.intensity = sbase * f;
    flame.scale.set(1, 1.7 + 0.25 * Math.sin(t * 13 + seed), 1);
    body.updateWorldMatrix(true, false); wp.set(0, -0.15, 0).applyMatrix4(body.matrixWorld); gl.position.copy(wp); gl2.position.copy(wp);
    gl.material.opacity = 0.85 + 0.15 * f; } };
}
export function lantern(P, FX, p, o = {}) {
  const g = group(P, p, o.ry || 0, o.s || 1), metal = shiny(o.metal || '#3c3936', 30, '#aaa', { k: 0.4 }), brass = shiny('#b98a3e', 50, '#fff0c0', { k: 0.7 });
  add(g, cyl(0.075, 0.085, 0.04, 16), metal, [0, 0.02, 0]);
  add(g, cyl(0.06, 0.06, 0.16, 16, true), glowMat('#ffcf8a', 1.8, { side: THREE.DoubleSide }), [0, 0.12, 0], [0, 0, 0], 1, { cast: false });
  for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2 + Math.PI / 4; add(g, cyl(0.006, 0.006, 0.17), metal, [Math.cos(a) * 0.07, 0.12, Math.sin(a) * 0.07]); }
  add(g, cyl(0.03, 0.085, 0.07, 16), metal, [0, 0.235, 0]); add(g, cyl(0.025, 0.025, 0.03, 12), brass, [0, 0.28, 0]);
  add(g, new THREE.TorusGeometry(0.06, 0.006, 6, 20, Math.PI), metal, [0, 0.29, 0]);
  const flame = add(g, sph(0.018, 10, 8), glowMat('#ffb050', 9), [0, 0.11, 0], [0, 0, 0], [1, 1.8, 1], { cast: false });
  const light = new THREE.PointLight(o.color || '#ffb060', o.intensity ?? 5, o.distance ?? 6, o.decay ?? 1.8); light.position.set(0, 0.13, 0); g.add(light);
  if (o.shadow) { light.castShadow = true; light.shadow.mapSize.set(1024, 1024); light.shadow.radius = 6; light.shadow.bias = -0.004; light.shadow.normalBias = 0.02; }
  g.updateWorldMatrix(true, true); const wp = new THREE.Vector3(0, 0.12, 0).applyMatrix4(g.matrixWorld);
  const gl = glow(FX, wp.toArray(), o.glow ?? 0.7, '#ffb868', o.glowK ?? 0.3); glow(FX, wp.toArray(), 0.18 * (o.s || 1), '#ffe2b0', 0.7);
  const base = light.intensity, seed = o.seed || 3;
  return { g, light, update(t) { const f = 0.85 + 0.15 * (0.5 + 0.5 * Math.sin(t * 9.3 + seed)) * (0.7 + 0.3 * Math.sin(t * 2.9 + seed)); light.intensity = base * f; gl.material.opacity = 0.8 + 0.2 * f; flame.scale.y = 1.6 + 0.3 * Math.sin(t * 12 + seed); } };
}

// ---------------------------------------------------------------- paper & pictures (canvas textures)
export function wantedTex(seed = 1, o = {}) {
  const R = rng(seed);
  return canvasTex(512, 704, (g, w, h) => {
    g.fillStyle = o.paper || '#e6d7b2'; g.fillRect(0, 0, w, h);
    const grd = g.createRadialGradient(w / 2, h / 2, h * 0.2, w / 2, h / 2, h * 0.75); grd.addColorStop(0, 'rgba(0,0,0,0)'); grd.addColorStop(1, 'rgba(110,70,30,0.35)'); g.fillStyle = grd; g.fillRect(0, 0, w, h);
    g.fillStyle = '#3a2618'; g.textAlign = 'center';
    g.font = 'bold 112px Georgia, "Times New Roman", serif'; g.fillText('WANTED', w / 2, 128);
    g.fillRect(40, 150, w - 80, 6);
    // portrait: silhouette with hat in a box
    g.fillStyle = '#cdb98e'; g.fillRect(126, 180, 260, 250); g.strokeStyle = '#3a2618'; g.lineWidth = 6; g.strokeRect(126, 180, 260, 250);
    g.fillStyle = '#4a3322'; g.beginPath(); g.ellipse(256, 330, 62, 74, 0, 0, Math.PI * 2); g.fill();
    g.beginPath(); g.ellipse(256, 270, 120, 22, 0, 0, Math.PI * 2); g.fill(); g.fillRect(200, 210, 112, 62);
    g.beginPath(); g.moveTo(150, 430); g.quadraticCurveTo(256, 360, 362, 430); g.fill();
    g.fillStyle = '#3a2618'; g.font = 'bold 54px Georgia, serif'; g.fillText(o.name || ['DEAD OR ALIVE', 'OUTLAW', 'BANK ROBBER'][seed % 3], w / 2, 500);
    g.font = 'bold 76px Georgia, serif'; g.fillText('$' + (o.reward || [500, 1000, 250, 5000][Math.floor(R() * 4)]), w / 2, 590);
    g.font = 'italic 30px Georgia, serif'; g.fillText('REWARD', w / 2, 640);
  });
}
export function paperPin(P, tex, p, ry, w = 0.36, h = 0.5, rz = 0) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex, side: THREE.FrontSide }));
  m.position.set(...p); m.rotation.set(0, ry, rz); m.receiveShadow = true; P.add(m);
  return m;
}
export function landscapeTex(o = {}) {
  return canvasTex(640, 420, (g, w, h) => {
    const sky = g.createLinearGradient(0, 0, 0, h * 0.7); sky.addColorStop(0, o.sky0 || '#5d7fa6'); sky.addColorStop(1, o.sky1 || '#e9c58f'); g.fillStyle = sky; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(255,240,210,0.9)'; g.beginPath(); g.arc(w * 0.72, h * 0.32, 34, 0, Math.PI * 2); g.fill();
    const ridge = (y0, amp, col, seed) => { const R = rng(seed); g.fillStyle = col; g.beginPath(); g.moveTo(0, h); let y = y0; for (let x = 0; x <= w; x += 40) { y = y0 - amp * R(); g.lineTo(x, y); } g.lineTo(w, h); g.fill(); };
    ridge(h * 0.55, h * 0.22, '#8a6f8f', 3); ridge(h * 0.66, h * 0.16, '#6d5a6e', 5); ridge(h * 0.78, h * 0.08, '#4e6a48', 9);
    g.fillStyle = '#3c5538'; g.fillRect(0, h * 0.85, w, h);
    g.fillStyle = '#7fa4b8'; g.beginPath(); g.moveTo(w * 0.35, h); g.quadraticCurveTo(w * 0.5, h * 0.82, w * 0.62, h * 0.8); g.lineTo(w * 0.66, h * 0.8); g.quadraticCurveTo(w * 0.58, h * 0.9, w * 0.6, h); g.fill();
  });
}
export function frame(P, tex, p, ry, w, h, o = {}) {
  const g = group(P, p, ry), gold = shiny(o.frame || '#b8893e', 40, '#ffe8b0', { k: 0.6 }), b = o.border ?? 0.07;
  add(g, rbox(w + 2 * b, b, 0.05, 0.02), gold, [0, h / 2 + b / 2, 0]); add(g, rbox(w + 2 * b, b, 0.05, 0.02), gold, [0, -h / 2 - b / 2, 0]);
  add(g, rbox(b, h, 0.05, 0.02), gold, [w / 2 + b / 2, 0, 0]); add(g, rbox(b, h, 0.05, 0.02), gold, [-w / 2 - b / 2, 0, 0]);
  const pic = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex })); pic.position.z = 0.005; pic.receiveShadow = true; g.add(pic);
  return g;
}

// ---------------------------------------------------------------- antlers (deer skull mount)
export function antlers(P, p, ry, s = 1, o = {}) {
  const g = group(P, p, ry, s), bone = mat(o.bone || '#e3d6bd'), wood = mat(o.wood || '#4a2a1c');
  add(g, extrudeShape((sh) => { sh.moveTo(0, -0.3); sh.quadraticCurveTo(0.26, -0.26, 0.26, 0); sh.quadraticCurveTo(0.26, 0.26, 0, 0.3); sh.quadraticCurveTo(-0.26, 0.26, -0.26, 0); sh.quadraticCurveTo(-0.26, -0.26, 0, -0.3); }, 0.05, 0.015), wood, [0, 0, 0.025]);
  add(g, lathe(smoothProfile([[0.001, -0.16], [0.05, -0.12], [0.08, 0.0], [0.07, 0.08], [0.001, 0.12]], 20), 16), bone, [0, -0.02, 0.1], [Math.PI / 2 - 0.25, 0, 0], [1, 1, 0.8]);
  for (const sd of [-1, 1]) {
    const main = [[0.05 * sd, 0.07, 0.1], [0.18 * sd, 0.18, 0.13], [0.32 * sd, 0.32, 0.14], [0.4 * sd, 0.5, 0.12], [0.38 * sd, 0.68, 0.1]];
    add(g, tube(main, 0.022, 30, 8), bone);
    add(g, tube([[0.24 * sd, 0.24, 0.14], [0.22 * sd, 0.36, 0.18], [0.2 * sd, 0.46, 0.2]], 0.014, 12, 6), bone);
    add(g, tube([[0.36 * sd, 0.42, 0.13], [0.28 * sd, 0.54, 0.16], [0.24 * sd, 0.64, 0.17]], 0.013, 12, 6), bone);
    add(g, tube([[0.4 * sd, 0.55, 0.12], [0.48 * sd, 0.66, 0.12], [0.5 * sd, 0.78, 0.11]], 0.012, 12, 6), bone);
  }
  return g;
}
