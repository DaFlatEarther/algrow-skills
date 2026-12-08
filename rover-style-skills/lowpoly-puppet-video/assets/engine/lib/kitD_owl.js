// (round 8, fork D) A small owl for the night road: it perches on a post cap, its head swivels on twos (now to the
// camera, now after the passer-by) and it blinks once. A living thing that reads at night: pale face disc, amber eyes.
// (round 9) Living things are 2D: owl2D() draws it in roverArt's language (flat shapes, one shade band, eyes with white,
// iris, pupil, glint and a lid line) on its own card (an aux puppet item added from the set's afterCast). The round-8 3D
// owl (owl()) is kept for reference only; no set uses it.
// Blender coordinates (x right, y away from the camera, z up); three = (x, z, -y). Not a collider (it sits on the cap).
import { THREE } from './core.js';
import { V, MB, M, EM } from './lowpoly.js';

const T3 = (x, y, z = 0) => [x, z, -y];
const r2 = (v) => Math.round(v * 1000) / 1000;

// the owl in puppet units: feet (talons on the perch) at the origin, y up is negative, about 4 u tall and 2.4 u wide.
// yaw: head turn in degrees (0 = to the camera, + = to picture right); blink: 0 open, 1 half, 2 shut.
export function owlArt({ yaw = 0, blink = 0, body = '#8a7866', shade = '#6a5a4c', wing = '#5c4e42', face = '#e2d6be', faceRim = '#5a4c40', breast = '#d6c9ae', mark = '#a6957c', beak = '#c9a24a', iris = '#f0b838' } = {}) {
  const k = Math.max(-1, Math.min(1, yaw / 75)), fx = k * 0.42, sq = 1 - 0.32 * Math.abs(k);
  const E = (cx, cy, rx, ry, fill, ex = '') => `<ellipse cx="${r2(cx)}" cy="${r2(cy)}" rx="${r2(rx)}" ry="${r2(ry)}" fill="${fill}" ${ex}/>`;
  const C = (cx, cy, r, fill) => `<circle cx="${r2(cx)}" cy="${r2(cy)}" r="${r2(r)}" fill="${fill}"/>`;
  const P = (d, fill, ex = '') => `<path d="${d}" fill="${fill}" ${ex}/>`;
  let s = '';
  // talons gripping the perch (drawn first: the body sits over their tops)
  for (const sd of [-1, 1]) for (const dx of [-0.16, 0, 0.16]) s += P(`M ${r2(sd * 0.34 + dx - 0.05)},-0.18 L ${r2(sd * 0.34 + dx + 0.05)},-0.18 L ${r2(sd * 0.34 + dx + 0.03)},0.02 Q ${r2(sd * 0.34 + dx)},0.1 ${r2(sd * 0.34 + dx - 0.03)},0.02 Z`, beak);
  // tail tip under the body
  s += P('M -0.32,-0.3 L 0.32,-0.3 L 0.12,0.12 L -0.12,0.12 Z', wing);
  // body: the shade colour, the lit side over it (one shade band on the right, away from the moon-left key of the film's nights)
  s += E(0, -1.38, 1.12, 1.36, shade) + E(-0.13, -1.43, 0.97, 1.27, body);
  // pale breast with a few chevron marks
  s += E(-0.02, -1.12, 0.66, 0.9, breast);
  for (const [x, y] of [[-0.3, -1.45], [0.08, -1.6], [0.32, -1.25], [-0.18, -1.0], [0.16, -0.82], [-0.38, -0.72], [0.36, -0.62]]) s += P(`M ${r2(x - 0.1)},${r2(y)} L ${r2(x)},${r2(y + 0.08)} L ${r2(x + 0.1)},${r2(y)}`, 'none', `stroke="${mark}" stroke-width="0.05" stroke-linecap="round" stroke-linejoin="round"`);
  // folded wings at the sides, scalloped lower edges
  for (const sd of [-1, 1]) s += P(`M ${sd * 0.82},-2.25 Q ${sd * 1.2},-1.5 ${sd * 1.02},-0.62 Q ${sd * 0.94},-0.42 ${sd * 0.86},-0.6 Q ${sd * 0.8},-0.4 ${sd * 0.7},-0.58 Q ${sd * 0.66},-1.4 ${sd * 0.82},-2.25 Z`, wing);
  // head: shade crescent and lit disc; ear tufts follow the turn a little
  const hx = k * 0.12;
  for (const sd of [-1, 1]) s += P(`M ${r2(hx + sd * 0.48)},-3.55 L ${r2(hx + sd * 0.86 + k * 0.08)},-4.12 L ${r2(hx + sd * 0.86)},-3.42 Z`, shade);
  s += E(hx, -3.0, 1.02, 0.86, shade) + E(hx - 0.1, -3.04, 0.9, 0.79, body);
  // the facial disc (two lobes and a rim) slides toward the turn and narrows: a three-quarter head
  const L = [-1, 1].map((sd) => fx + sd * 0.4 * sq);
  s += `<g>` + C(L[0], -2.98, 0.5 * (k > 0 ? sq : 1) + 0.03, faceRim) + C(L[1], -2.98, 0.5 * (k < 0 ? sq : 1) + 0.03, faceRim) + C(L[0], -2.98, 0.5 * (k > 0 ? sq : 1), face) + C(L[1], -2.98, 0.5 * (k < 0 ? sq : 1), face) + `</g>`;
  // eyes: white, amber iris, pupil, glint, a lid line over each; shut = a lid of the disc's rim colour with a closed line
  L.forEach((ex, i) => { const far = (i === 0 && k > 0) || (i === 1 && k < 0), rx = 0.33 * (far ? sq : 1), ry = 0.33, gx = ex + k * 0.06;
    if (blink === 2) { s += E(ex, -2.98, rx, ry * 0.5, face) + P(`M ${r2(ex - rx)},-2.98 Q ${r2(ex)},-2.86 ${r2(ex + rx)},-2.98`, 'none', `stroke="${faceRim}" stroke-width="0.07" stroke-linecap="round"`); return; }
    s += E(ex, -2.98, rx, ry, '#f7f2ed') + E(gx, -2.97, rx * 0.72, 0.24, iris) + E(gx, -2.97, rx * 0.4, 0.13, '#141216') + C(gx - 0.07, -3.05, 0.05, '#ffffff');
    if (blink === 1) s += E(ex, -3.12, rx * 1.04, ry * 0.62, body);   // the half-shut drawing: the upper lid down over the eye
    s += P(`M ${r2(ex - rx * 1.02)},${r2(-2.98 - (blink === 1 ? 0.0 : 0.18))} Q ${r2(ex)},${r2(-2.98 - (blink === 1 ? 0.2 : 0.42))} ${r2(ex + rx * 1.02)},${r2(-2.98 - (blink === 1 ? 0.0 : 0.18))}`, 'none', `stroke="${faceRim}" stroke-width="0.07" stroke-linecap="round"`); });
  // beak between the eyes
  s += P(`M ${r2(fx - 0.11)},-2.78 L ${r2(fx + 0.11)},-2.78 L ${r2(fx + k * 0.03)},-2.5 Z`, beak) + P(`M ${r2(fx - 0.11)},-2.78 L ${r2(fx)},-2.78 L ${r2(fx + k * 0.03)},-2.5 Z`, '#a8822e');
  return s;
}

// owl2D(puppets, { at: [x, y, z] Blender (the perch top), h: world height of the drawing (m), turns: [[t, yawDeg]] (held,
// one in-between drawing at 60 %, then the new angle: owls snap their heads), blinkAt (s: half, shut, half on twos),
// light(T) -> the tints of the card, flip }) -> the puppet item (aux, noClip)
export function owl2D(puppets, { at, h = 0.38, turns = [[0, 0]], blinkAt = null, light = null, flip = false }) {
  const yawAt = (t) => { let y = turns[0][1];
    for (let i = 1; i < turns.length; i++) { const [tk, v] = turns[i], prev = turns[i - 1][1]; if (t >= tk + 2 / 12) y = v; else if (t >= tk) y = prev + (v - prev) * 0.6; }
    return y; };
  const H = h * 5.6 / 4.1;   // the card's figure height: the owl is 4.1 u from the talons to the ear tufts
  return puppets.add({ who: 'owl', pos: T3(at[0], at[1], at[2]), h: H, o: {}, aux: true, noClip: true, box: { w: 3.4, h: 5.0, foot: 0.4 },
    light: light || (() => ({ tintA: [0.9, 0.92, 1.0], tintB: [0.8, 0.84, 0.96], rimCol: [0.2, 0.24, 0.36], rimK: 0.5 })),
    svg: (list, T, size) => { const c = list[0], tt = Math.floor(T * 12 + 1e-6) / 12, b = blinkAt == null ? 0 : tt >= blinkAt && tt < blinkAt + 1 / 12 ? 1 : tt >= blinkAt + 1 / 12 && tt < blinkAt + 2 / 12 ? 2 : tt >= blinkAt + 2 / 12 && tt < blinkAt + 3 / 12 ? 1 : 0;
      const W = size.w, Hh = size.h;
      return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}" style="display:block"><g transform="translate(${r2(c.x)},${r2(c.y)}) scale(${r2((flip ? -1 : 1) * c.u)},${r2(c.u)})">${owlArt({ yaw: (flip ? -1 : 1) * yawAt(tt), blink: b })}</g></svg>`; } });
}

// at: [x, y, z] of the perch top. turns: [[t, yawDeg], ...] head yaw keys (0 = to the camera, + = to picture right),
// each held then snapped on twos with one in-between. blinkAt: one blink (0.12 s). s: scale (1 = 0.34 m tall).
export function owl(scene, W, { at, turns = [[0, 0]], blinkAt = null, s = 1, bodyYaw = 0 }) {
  const mats = [M('#7e6e5e', { var: 0.05 }), M('#5e5044', { var: 0.05 }), M('#d9cdb4', { var: 0.03 }), EM('#f0b838', 0.55, { gk: 1.4 }), M('#141216', { var: 0 }), M('#3e3630', { var: 0.03 }), M('#c9a24a', { var: 0.03 })];
  const b = new MB(510);
  b.ico(V(0, 0, 0.13), 0.1, { scale: [0.95, 0.85, 1.3], mi: 0 });                           // body
  b.ico(V(0, -0.045, 0.12), 0.075, { scale: [0.8, 0.5, 1.15], mi: 2 });                     // pale breast
  for (const sd of [-1, 1]) b.ico(V(sd * 0.075, 0.01, 0.13), 0.06, { scale: [0.45, 0.8, 1.35], mi: 1 });   // folded wings
  b.poly([V(-0.04, 0.06, 0.04), V(0.04, 0.06, 0.04), V(0, 0.1, -0.02)], 1, 0);              // tail tip
  for (const sd of [-1, 1]) for (const k of [-1, 0, 1]) b.cyl(V(sd * 0.035 + k * 0.012, -0.03, 0.015), V(sd * 0.035 + k * 0.016, -0.055, 0.0), 0.006, null, { seg: 4, mi: 6 });   // talons
  const h = new MB(511);   // the head about its own pivot (the neck top)
  h.ico(V(0, 0, 0.065), 0.085, { scale: [1.1, 0.95, 0.9], mi: 0 });
  h.ico(V(0, -0.052, 0.06), 0.07, { scale: [1.15, 0.35, 0.95], mi: 2 });                    // facial disc
  for (const sd of [-1, 1]) {
    h.poly([V(sd * 0.05, -0.01, 0.12), V(sd * 0.085, -0.005, 0.2), V(sd * 0.075, 0.0, 0.12)], 1, 0);   // ear tufts
    h.ico(V(sd * 0.032, -0.075, 0.072), 0.022, { mi: 3 });                                  // eyes
    h.ico(V(sd * 0.032, -0.092, 0.072), 0.009, { mi: 4 });                                  // pupils
  }
  h.poly([V(-0.01, -0.085, 0.05), V(0.01, -0.085, 0.05), V(0, -0.1, 0.03)], 5, 0);          // beak
  const lids = new MB(512); for (const sd of [-1, 1]) lids.ico(V(sd * 0.032, -0.078, 0.072), 0.028, { scale: [1, 0.9, 1], mi: 0 });
  const g = new THREE.Group(), body = W.mesh(b, mats), neck = new THREE.Group(), head = W.mesh(h, mats), lid = W.mesh(lids, mats);
  neck.position.set(0, 0.25, 0); neck.add(head, lid); lid.visible = false; g.add(body, neck);
  g.position.set(...T3(at[0], at[1], at[2])); g.rotation.y = (bodyYaw * Math.PI) / 180; g.scale.setScalar(s);
  g.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); scene.add(g);
  const yawAt = (t) => {   // hold each key; one in-between drawing on twos, then the snap (owl heads swivel fast)
    let y = turns[0][1];
    for (let i = 1; i < turns.length; i++) { const [tk, v] = turns[i], prev = turns[i - 1][1];
      if (t >= tk + 2 / 12) y = v; else if (t >= tk) y = prev + (v - prev) * 0.6; }
    return y;
  };
  return { update(t) {
    const tt = Math.floor(t * 12 + 1e-6) / 12;
    neck.rotation.y = (yawAt(tt) * Math.PI) / 180 - g.rotation.y;   // + turns the face (-y, to the camera) to picture right
    lid.visible = blinkAt != null && tt >= blinkAt && tt < blinkAt + 0.12;
  } };
}
