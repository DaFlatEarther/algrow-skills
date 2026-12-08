// Desert / road props for the kit (new in the opening kit): the stagecoach, saguaro cactus, round barrel cactus.
// Blender coordinates (x right, y away from the camera, z up), returned as [mb, mats, info?] for World.add.
import { THREE } from './core.js';
import { V, MB, M, wheelInto } from './lowpoly.js';

// Stagecoach, side on: the front (driver's box, pole) toward -x, the painted side with door and windows toward -y.
// Origin on the ground under the middle of the body. info.roof = height of the roof deck (luggage goes there,
// inside x +-0.9, y +-0.45), info.wheels = [x, r] of the wheels (they touch z = 0).
// Slots: 0 body, 1 body shade, 2 dark wood, 3 door, 4 window glass (warm, faintly self-lit), 5 gold trim, 6 wheel wood, 7 iron, 8 leather.
export function stagecoach(seed, { body = '#9c2b2b', shade = '#7d2424', door = '#b8433a', glass = '#f2c36b', trim = '#d6a957' } = {}) {
  const b = new MB(seed), wf = [-0.92, 0.5], wb = [0.88, 0.62], roof = 1.99;
  // body: lower belly step, main box, roof deck with a rail and corner posts
  b.box(V(0, 0, 0.76), [2.0, 1.12, 0.2], { bevel: 0.03, mi: 1 });
  b.box(V(0, 0, 1.37), [2.3, 1.25, 1.06], { bevel: 0.05, mi: 0 });
  b.box(V(0, 0, 1.94), [2.44, 1.38, 0.09], { bevel: 0.02, mi: 2 });
  for (const x of [-1.13, 0, 1.13]) for (const y of [-0.64, 0.64]) b.box(V(x, y, 2.06), [0.04, 0.04, 0.16], { mi: 2 });
  for (const y of [-0.64, 0.64]) b.box(V(0, y, 2.15), [2.3, 0.035, 0.035], { mi: 2 });
  for (const x of [-1.13, 1.13]) b.box(V(x, 0, 2.15), [0.035, 1.3, 0.035], { mi: 2 });
  // the painted side: door with its window, two windows, gold stripe; the far side gets the same (shadows, other views)
  for (const s of [-1, 1]) {
    const y = s * 0.625;
    b.box(V(0, y + s * 0.012, 1.0), [2.22, 0.024, 0.05], { mi: 5 });
    b.box(V(0, y + s * 0.02, 1.3), [0.62, 0.04, 0.92], { bevel: 0.01, mi: 3 });
    b.box(V(0, y + s * 0.042, 1.52), [0.36, 0.012, 0.3], { mi: 4 });
    b.box(V(0.16, y + s * 0.044, 1.24), [0.04, 0.02, 0.06], { mi: 5 });   // handle
    for (const x of [-0.74, 0.74]) { b.box(V(x, y + s * 0.012, 1.52), [0.46, 0.024, 0.36], { mi: 2 }); b.box(V(x, y + s * 0.02, 1.52), [0.4, 0.02, 0.3], { mi: 4 }); }
  }
  // driver's box at the front, luggage boot at the back
  b.box(V(-1.33, 0, 1.56), [0.36, 1.16, 0.46], { bevel: 0.03, mi: 1 });
  b.box(V(-1.2, 0, 1.86), [0.08, 1.16, 0.2], { bevel: 0.01, mi: 2 });
  b.box(V(-1.62, 0, 1.12), [0.3, 1.0, 0.04], { mi: 2 });
  for (const y of [-0.44, 0.44]) b.cyl(V(-1.7, y, 1.1), V(-1.25, y, 0.62), 0.025, null, { seg: 5, mi: 7 });
  b.box(V(1.33, 0, 1.22), [0.36, 1.08, 0.62], { bevel: 0.05, mi: 8 });
  // undercarriage: perch, axles, leaf springs; wheels; the pole resting on the ground ahead
  b.box(V(0, 0, 0.6), [2.6, 0.12, 0.1], { mi: 2 });
  for (const [x, r] of [wf, wb]) {
    b.box(V(x, 0, r), [0.08, 1.72, 0.08], { mi: 7 });
    for (const y of [-0.42, 0.42]) b.box(V(x, y, (r + 0.66) / 2), [0.46, 0.07, Math.max(0.05, 0.66 - r)], { bevel: 0.01, mi: 7 });
    for (const y of [-0.82, 0.82]) wheelInto(b, V(x, y, r), V(0, 1, 0), r - 0.012, x < 0 ? 12 : 14, 6, 7, 0.075);
  }
  b.cyl(V(-0.98, 0, 0.5), V(-3.25, 0, 0.045), 0.045, 0.035, { seg: 6, mi: 2 });
  const mats = [M(body, { var: 0.04 }), M(shade, { var: 0.04 }), M('#3a2a20', { var: 0.06 }), M(door, { var: 0.03 }), M(glass, { var: 0.02, emit: glass, ek: 0.35 }), M(trim, { var: 0.03 }), M('#6b4a30', { var: 0.08 }), M('#2c2a2e', { var: 0.04 }), M('#4a3426', { var: 0.06 })];
  return [b, mats, { roof, wheels: [wf, wb] }];
}

// Saguaro: ribbed (7-sided) trunk with a domed top and up to two bent arms. Slot 0 skin, 1 lighter rib faces.
export function saguaro(seed, h = 2.6, { r = 0.17, arms = 2, skin = '#56744f', rib = '#628259' } = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c), seg = 7;
  const stem = (p0, p1, rr) => { b.cyl(p0, p1, rr, rr * 0.96, { seg, mi: 0, smooth: false, cap: false }); b.lathe([[rr * 0.96, 0], [rr * 0.82, rr * 0.5], [rr * 0.45, rr * 0.85], [0, rr * 0.95]], { loc: p1, seg, mi: 1, smooth: false, cap_bot: false }); };
  stem(V(0, 0, -0.2), V(0, 0, h - r), r);
  const sides = arms === 2 ? [-1, 1] : arms === 1 ? [b.R() < 0.5 ? -1 : 1] : [];
  sides.forEach((s, k) => {
    const za = h * U(0.38, 0.55) + k * 0.12, out = U(0.26, 0.36), up = h * U(0.22, 0.32), ra = r * 0.66, ang = U(-0.5, 0.5);
    const d = V(Math.cos(ang) * s, Math.sin(ang) * s * 0.5, 0).normalize(), elbow = V(0, 0, za).addScaledVector(d, r * 0.6 + out);
    b.cyl(V(0, 0, za - ra * 0.3).addScaledVector(d, r * 0.4), elbow, ra, ra, { seg, mi: 0, smooth: false, cap: false });
    b.ico(elbow, ra * 1.02, { scale: [1, 1, 1], jit: 0, mi: 0 });
    stem(elbow, elbow.clone().add(V(0, 0, up)), ra);
  });
  return [b, [M(skin, { var: 0.06 }), M(rib, { var: 0.05 })]];
}
// small round barrel cactus
export function barrelCactus(seed, r = 0.22, { skin = '#5b7a50', flower = '#e0a14a' } = {}) {
  const b = new MB(seed); b.lathe([[r * 0.85, -0.05], [r, r * 0.5], [r * 0.85, r * 1.05], [r * 0.45, r * 1.35], [0, r * 1.4]], { seg: 9, mi: 0, smooth: false });
  b.ico(V(0, 0, r * 1.42), r * 0.18, { scale: [1, 1, 0.6], mi: 1 });
  return [b, [M(skin, { var: 0.06 }), M(flower, { var: 0.04 })]];
}
