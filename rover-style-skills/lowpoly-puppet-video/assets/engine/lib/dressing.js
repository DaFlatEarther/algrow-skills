// (round 8) Interior dressing: the clutter that makes Rover's rooms dense. Every piece is faceted low-poly in the MB
// language (Blender coords: x along the wall, y away from the camera, z up), built against a wall plane at y = 0 with its
// front toward -y, and returns [mb, mats] for World.add / put(). Objects on shelves are part of the same MB (one prop for
// the clipping check). wallDressing() lays a run of these along the free spans of a back wall in one call.
import { rng, canvasTex, THREE } from './core.js';
import { MB, M, EM, V } from './lowpoly.js';

const BOOK = ['#7a2f2a', '#2f4a5c', '#4f6a3a', '#8a6a2a', '#5a3a5a', '#3a3a42', '#9a5a32', '#2f5a52'];
const GLASS = ['#3f7a46', '#6e3a1c', '#b8681f', '#3c5f86', '#8a2d2a', '#c9b98a'];
// objects on one shelf board (top at z, from x0 to x1, depth d): books, bottles, jars, tins, plates, folded cloth
function shelfGoods(b, R, x0, x1, z, d, fill, mi0) {
  let x = x0 + 0.03;
  while (x < x1 - 0.06) {
    const kind = fill === 'mixed' ? ['books', 'books', 'bottles', 'jars', 'tins', 'plates', 'cloth'][Math.floor(R() * 7)] : fill;
    if (kind === 'books') { const n = 3 + Math.floor(R() * 6);
      for (let i = 0; i < n && x < x1 - 0.05; i++) { const w = 0.035 + R() * 0.035, h = 0.17 + R() * 0.1, lean = i === n - 1 && R() < 0.4 ? 0.25 : 0;
        b.box(V(x + w / 2 + lean * h * 0.5, d * 0.45, z + h / 2 - lean * 0.01), [w, d * 0.72, h], { mi: mi0 + Math.floor(R() * BOOK.length), M: lean ? new THREE.Matrix3().set(Math.cos(lean), 0, Math.sin(lean), 0, 1, 0, -Math.sin(lean), 0, Math.cos(lean)) : null }); x += w + 0.004; }
      x += 0.05 + R() * 0.06; }
    else if (kind === 'bottles') { const n = 2 + Math.floor(R() * 4);
      for (let i = 0; i < n && x < x1 - 0.06; i++) { const r = 0.028 + R() * 0.014, h = 0.2 + R() * 0.1, cx = x + r + 0.005, mi = mi0 + BOOK.length + Math.floor(R() * GLASS.length);
        b.lathe([[r, z], [r, z + h * 0.62], [r * 0.4, z + h * 0.8], [r * 0.32, z + h]], { seg: 8, loc: V(cx, d * 0.45, 0), mi, smooth: false }); x += 2 * r + 0.012; }
      x += 0.05 + R() * 0.05; }
    else if (kind === 'jars') { const n = 2 + Math.floor(R() * 3);
      for (let i = 0; i < n && x < x1 - 0.07; i++) { const r = 0.04 + R() * 0.02, h = 0.1 + R() * 0.08, cx = x + r + 0.005;
        b.lathe([[r * 0.85, z], [r, z + 0.02], [r, z + h], [r * 0.75, z + h + 0.015]], { seg: 8, loc: V(cx, d * 0.45, 0), mi: mi0 + BOOK.length + GLASS.length, smooth: false });
        b.cyl(V(cx, d * 0.45, z + h + 0.012), V(cx, d * 0.45, z + h + 0.035), r * 0.8, null, { seg: 8, mi: mi0 + BOOK.length + GLASS.length + 1 }); x += 2 * r + 0.012; }
      x += 0.05; }
    else if (kind === 'tins') { const n = 2 + Math.floor(R() * 3);
      for (let i = 0; i < n && x < x1 - 0.07; i++) { const r = 0.035 + R() * 0.015, h = 0.08 + R() * 0.06, cx = x + r + 0.004;
        b.cyl(V(cx, d * 0.45, z), V(cx, d * 0.45, z + h), r, null, { seg: 8, mi: mi0 + (i % 2 ? 0 : 3) }); x += 2 * r + 0.01; }
      x += 0.05; }
    else if (kind === 'plates') { const n = 2 + Math.floor(R() * 2);
      for (let i = 0; i < n && x < x1 - 0.2; i++) { const r = 0.09 + R() * 0.02, cx = x + r;
        b.cyl(V(cx, d * 0.75, z + r + 0.005), V(cx, d * 0.75 - 0.02, z + r + 0.005), r, null, { seg: 10, mi: mi0 + BOOK.length + GLASS.length + 2 }); x += 2 * r + 0.01; }
      x += 0.05; }
    else { const w = 0.16 + R() * 0.1, h = 0.05 + R() * 0.04; for (let k = 0; k < 2; k++) b.box(V(x + w / 2, d * 0.45, z + h * (k + 0.5)), [w, d * 0.6, h * 0.96], { mi: mi0 + [2, 6, 4][Math.floor(R() * 3)], bevel: 0.01 }); x += w + 0.06; }
  }
}
// the shelves are modelled from y = 0 (front) to y = d (back); this moves them so the back is on the wall plane y = 0 and
// they stand out toward the camera (-y), like every other wall piece here
function backToWall(b, d) { for (const v of b.v) v.y -= d; for (const p of b.prims) p.c.y -= d; return b; }
function goodsMats(wood, dark) {
  return [M(wood, { var: 0.07 }), M(dark, { var: 0.06 }), ...BOOK.map((c) => M(c, { var: 0.05 })), ...GLASS.map((c) => M(c, { var: 0.03 })), M('#d8d0bc', { var: 0.03 }), M('#7a6a5a', { var: 0.04 }), M('#e6e0d2', { var: 0.02 })];
}
// a standing shelf unit (floor to h), open front, `rows` shelves filled with goods
export function shelfUnit(seed, { w = 1.3, h = 1.9, d = 0.34, rows = 4, fill = 'mixed', wood = '#6a4a30', dark = '#4a3020', back = null } = {}) {
  const b = new MB(seed), R = rng(seed * 31 + 7);
  for (const sx of [-1, 1]) b.box(V(sx * (w / 2 - 0.025), d / 2, h / 2), [0.05, d, h], { mi: 0, bevel: 0.008 });
  b.box(V(0, d / 2, h - 0.02), [w + 0.06, d + 0.03, 0.05], { mi: 0, bevel: 0.01 });
  b.box(V(0, d - 0.01, h / 2), [w - 0.05, 0.02, h - 0.04], { mi: back == null ? 1 : 2 });
  b.box(V(0, 0.03, 0.05), [w - 0.05, 0.04, 0.1], { mi: 0 });
  for (let r = 0; r < rows; r++) { const z = 0.1 + ((h - 0.16) * r) / rows; b.box(V(0, d / 2, z), [w - 0.05, d - 0.02, 0.03], { mi: 0 }); shelfGoods(b, R, -w / 2 + 0.05, w / 2 - 0.05, z + 0.015, d, fill, 2); }
  return [backToWall(b, d), goodsMats(wood, dark)];
}
// a single wall shelf on two brackets (its board top at z = 0 local; place it at the height wanted), goods on it
export function wallShelf(seed, { w = 1.1, d = 0.24, fill = 'mixed', wood = '#6a4a30', dark = '#4a3020', pegs = 0 } = {}) {
  const b = new MB(seed), R = rng(seed * 17 + 3);
  b.box(V(0, d / 2, -0.015), [w, d, 0.03], { mi: 0, bevel: 0.006 });
  for (const sx of [-1, 1]) { b.box(V(sx * (w / 2 - 0.12), d - 0.03, -0.12), [0.03, 0.06, 0.2], { mi: 1 }); b.box(V(sx * (w / 2 - 0.12), d * 0.55, -0.06), [0.03, d * 0.8, 0.04], { mi: 1 }); }
  shelfGoods(b, R, -w / 2 + 0.04, w / 2 - 0.04, 0, d, fill, 2);
  for (let i = 0; i < pegs; i++) { const x = -w / 2 + 0.15 + (i * (w - 0.3)) / Math.max(1, pegs - 1); b.cyl(V(x, 0.02, -0.08), V(x, 0.12, -0.1), 0.012, null, { seg: 5, mi: 1 });
    b.lathe([[0.04, -0.2], [0.05, -0.13], [0.035, -0.1]], { seg: 8, loc: V(x, 0.1, 0), mi: 2 + BOOK.length + GLASS.length + 2, smooth: false }); }   // hanging mugs
  return [backToWall(b, d), goodsMats(wood, dark)];
}
// a round wall clock: wooden case, a cream face with twelve ticks, two hands (static: the set may animate a separate hand)
export function wallClock(seed, r = 0.2, { wood = '#5a3a24', face = '#efe6d0' } = {}) {
  const b = new MB(seed), n = 20;
  const ring = (rr, y) => Array.from({ length: n }, (_, i) => V(Math.cos((i / n) * 6.283) * rr, y, Math.sin((i / n) * 6.283) * rr));
  b.cyl(V(0, 0.0, 0), V(0, -0.06, 0), r + 0.035, null, { seg: n, mi: 0, smooth: false });
  b.poly(ring(r, -0.062).reverse(), 1, 0);
  for (let k = 0; k < 12; k++) { const a = (k / 12) * 6.283, L = k % 3 ? 0.03 : 0.055; b.box(V(Math.cos(a) * (r - L / 2 - 0.02), -0.064, Math.sin(a) * (r - L / 2 - 0.02)), [k % 3 ? 0.012 : 0.02, 0.004, L], { mi: 2, M: new THREE.Matrix3().set(Math.cos(a - Math.PI / 2), 0, -Math.sin(a - Math.PI / 2), 0, 1, 0, Math.sin(a - Math.PI / 2), 0, Math.cos(a - Math.PI / 2)) }); }
  b.box(V(0.0, -0.068, r * 0.28), [0.018, 0.004, r * 0.58], { mi: 2 }); b.box(V(r * 0.2, -0.07, 0), [r * 0.42, 0.004, 0.02], { mi: 2 });
  b.ico(V(0, -0.072, 0), 0.018, { mi: 3 });
  return [b, [M(wood, { var: 0.05 }), M(face, { var: 0.0 }), M('#2a2326', { var: 0 }), M('#b8893c', { var: 0.03 })]];
}
// a framed picture painted in a few flat polygons: 'landscape' (hills under a sky), 'portrait' (a head and shoulders),
// 'ship' (a sailing ship), 'horse' (a horse in a field)
export function picture(seed, w = 0.6, h = 0.45, motif = 'landscape', { frame = '#a07a3a', sky = '#c9d4d0', ground = '#6a7a4a' } = {}) {
  const b = new MB(seed), X = (t) => -w / 2 + w * t, Z = (t) => -h / 2 + h * t, Q = (x, z, d = -0.032) => V(X(x), d, Z(z));
  b.box(V(0, -0.015, 0), [w + 0.1, 0.03, h + 0.1], { mi: 0, bevel: 0.012 });
  b.poly([Q(0, 0), Q(1, 0), Q(1, 1), Q(0, 1)], 1, 0);
  if (motif === 'portrait') { b.poly([Q(0.2, 0, -0.034), Q(0.8, 0, -0.034), Q(0.72, 0.32, -0.034), Q(0.28, 0.32, -0.034)], 3, 0);
    b.poly(Array.from({ length: 12 }, (_, i) => Q(0.5 + 0.17 * Math.cos((i / 12) * 6.283), 0.56 + 0.22 * Math.sin((i / 12) * 6.283), -0.036)), 4, 0);
    b.poly([Q(0.3, 0.62, -0.038), Q(0.7, 0.62, -0.038), Q(0.66, 0.8, -0.038), Q(0.34, 0.8, -0.038)], 3, 0); }
  else if (motif === 'ship') { b.poly([Q(0, 0, -0.034), Q(1, 0, -0.034), Q(1, 0.3, -0.034), Q(0, 0.3, -0.034)], 5, 0);
    b.poly([Q(0.25, 0.3, -0.036), Q(0.75, 0.3, -0.036), Q(0.68, 0.4, -0.036), Q(0.32, 0.4, -0.036)], 3, 0);
    b.poly([Q(0.5, 0.42, -0.037), Q(0.72, 0.42, -0.037), Q(0.5, 0.9, -0.037)], 6, 0); b.poly([Q(0.47, 0.45, -0.037), Q(0.3, 0.45, -0.037), Q(0.47, 0.82, -0.037)], 6, 0); }
  else { b.poly([Q(0, 0.32, -0.034), Q(0.22, 0.62, -0.034), Q(0.42, 0.5, -0.034), Q(0.66, 0.78, -0.034), Q(1, 0.44, -0.034), Q(1, 0, -0.034), Q(0, 0, -0.034)], 2, 0);
    b.poly([Q(0, 0, -0.036), Q(1, 0, -0.036), Q(1, 0.24, -0.036), Q(0.5, 0.32, -0.036), Q(0, 0.22, -0.036)], 5, 0);
    if (motif === 'horse') { b.poly([Q(0.36, 0.2, -0.038), Q(0.62, 0.2, -0.038), Q(0.64, 0.32, -0.038), Q(0.72, 0.42, -0.038), Q(0.66, 0.44, -0.038), Q(0.58, 0.34, -0.038), Q(0.36, 0.34, -0.038)], 3, 0);
      for (const t of [0.38, 0.44, 0.56, 0.6]) b.poly([Q(t, 0.1, -0.038), Q(t + 0.025, 0.1, -0.038), Q(t + 0.025, 0.22, -0.038), Q(t, 0.22, -0.038)], 3, 0); } }
  return [b, [M(frame, { var: 0.05 }), M(sky, { var: 0 }), M('#8a8aa0', { var: 0 }), M('#4a3a30', { var: 0 }), M('#d8a888', { var: 0 }), M(ground, { var: 0 }), M('#efe6d0', { var: 0 })]];
}
// a pair of drapes and a valance for a window (local: centred on the window, top of the valance at z = 0, drapes down to -h)
export function curtains(seed, w = 1.2, h = 1.6, { cloth = '#8a3b34', dark = null } = {}) {
  const b = new MB(seed), dk = dark || cloth;
  for (const sd of [-1, 1]) { const x0 = sd * (w / 2 + 0.12), x1 = sd * (w / 2 - 0.2);
    for (let k = 0; k < 3; k++) { const a = x0 + ((x1 - x0) * k) / 3, c = x0 + ((x1 - x0) * (k + 1)) / 3; b.poly([V(a, -0.06 - (k % 2) * 0.03, -0.12), V(c, -0.06 - ((k + 1) % 2) * 0.03, -0.12), V(c + sd * 0.04 * (k - 1), -0.06 - ((k + 1) % 2) * 0.03, -h), V(a + sd * 0.04 * (k - 2), -0.06 - (k % 2) * 0.03, -h)].map((p) => p), k % 2 ? 1 : 0, 0); }
    b.box(V(x0 - sd * 0.02 + (x1 - x0) * 0.55, -0.1, -h * 0.55), [Math.abs(x1 - x0) * 0.9, 0.04, 0.05], { mi: 2 });   // tie-back
  }
  b.box(V(0, -0.07, -0.08), [w + 0.36, 0.06, 0.18], { mi: 0, bevel: 0.01 });
  b.cyl(V(-w / 2 - 0.3, -0.05, -0.02), V(w / 2 + 0.3, -0.05, -0.02), 0.018, null, { seg: 6, mi: 2 });
  return [b, [M(cloth, { var: 0.04 }), M(dk, { var: 0.04, }), M('#b8893c', { var: 0.03 })]];
}
// a peg rail with hats and a coat (local: rail at z = 0)
export function pegRail(seed, w = 1.2, { wood = '#5a3a24', items = ['hat', 'coat', 'hat'] } = {}) {
  const b = new MB(seed), n = items.length;
  b.box(V(0, -0.02, 0), [w, 0.04, 0.1], { mi: 0, bevel: 0.008 });
  items.forEach((it, i) => { const x = -w / 2 + ((i + 0.5) * w) / n; b.cyl(V(x, -0.03, 0), V(x, -0.14, 0.02), 0.014, null, { seg: 5, mi: 0 });
    if (it === 'hat') { b.cyl(V(x, -0.12, -0.03), V(x, -0.12, 0.0), 0.17, 0.17, { seg: 10, mi: 1 }); b.cyl(V(x, -0.12, -0.0), V(x, -0.12, 0.12), 0.1, 0.085, { seg: 10, mi: 1 }); b.cyl(V(x, -0.12, 0.0), V(x, -0.12, 0.03), 0.102, null, { seg: 10, mi: 2 }); }
    else { b.box(V(x, -0.09, -0.4), [0.34, 0.07, 0.72], { mi: 3, bevel: 0.03 }); b.box(V(x, -0.12, -0.2), [0.12, 0.03, 0.3], { mi: 4 }); } });
  return [b, [M(wood, { var: 0.05 }), M('#4a3628', { var: 0.05 }), M('#2a2020', { var: 0.03 }), M('#5a4a3a', { var: 0.05 }), M('#3a3030', { var: 0.04 })]];
}
// lay a run of wall pieces along the free spans of a back wall (plane y = wallY, front toward -y). spans: [[x0, x1]] in
// world x; z0 / z1 the band of wall they may use; kinds cycles through 'shelf', 'picture', 'clock', 'pegs', 'pictures2'.
// put(mbm, [x, y, z], rotDeg, o) is the set's World.add wrapper; every piece is registered restsOn the wall.
export function wallDressing(put, seed, { wallY, spans, z0 = 1.0, z1 = 2.6, wall = 'wall', kinds = ['picture', 'shelf', 'clock', 'pictures2', 'pegs'], wood = '#5a3a24', name = 'dress' } = {}) {
  const R = rng(seed * 11 + 1); let k = Math.floor(R() * kinds.length), n = 0;
  for (const [a, c] of spans) {
    let x = a + 0.15;
    while (x < c - 0.5) {
      const kind = kinds[k++ % kinds.length], room = c - 0.1 - x; let wdt = 0;
      if (kind === 'shelf' && room >= 1.0) { wdt = Math.min(1.3, room); put(wallShelf(seed + n * 7, { w: wdt, wood, pegs: R() < 0.5 ? 3 : 0 }), [x + wdt / 2, wallY, Math.min(z1 - 0.3, z0 + 0.9)], 0, { name: `${name}Shelf${n}`, restsOn: wall }); }
      else if (kind === 'picture' && room >= 0.7) { wdt = 0.62; put(picture(seed + n * 5, 0.52, 0.4, ['landscape', 'horse', 'ship', 'portrait'][Math.floor(R() * 4)]), [x + wdt / 2, wallY, (z0 + z1) / 2 + 0.15], 0, { name: `${name}Pic${n}`, restsOn: wall }); }
      else if (kind === 'pictures2' && room >= 0.9) { wdt = 0.85; put(picture(seed + n * 5 + 1, 0.3, 0.38, 'portrait', { frame: '#3a2a20' }), [x + 0.2, wallY, (z0 + z1) / 2 + 0.25], 0, { name: `${name}PicA${n}`, restsOn: wall }); put(picture(seed + n * 5 + 2, 0.34, 0.26, 'landscape', { frame: '#6a4a2a' }), [x + 0.62, wallY, (z0 + z1) / 2 - 0.05], 0, { name: `${name}PicB${n}`, restsOn: wall }); }
      else if (kind === 'clock' && room >= 0.55) { wdt = 0.45; put(wallClock(seed + n), [x + wdt / 2, wallY, z1 - 0.35], 0, { name: `${name}Clock${n}`, restsOn: wall }); }
      else if (kind === 'pegs' && room >= 0.9) { wdt = 0.9; put(pegRail(seed + n, 0.9, { items: R() < 0.5 ? ['hat', 'coat'] : ['coat', 'hat', 'hat'] }), [x + wdt / 2, wallY, z0 + 0.85], 0, { name: `${name}Pegs${n}`, restsOn: wall }); }
      else { x += 0.3; continue; }
      x += wdt + 0.25 + R() * 0.35; n++;
    }
  }
  return n;
}
