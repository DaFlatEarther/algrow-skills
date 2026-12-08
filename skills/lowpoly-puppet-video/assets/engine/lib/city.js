// (minute 2) City pieces for an eastern 19th-century city (a bank district): a classical bank / court
// house with a stepped base, columns, an entablature carrying its carved name and a pediment; brick row houses (from
// western.js building(), stucco courses in brick tones, marble stoops); an iron railing with spear tips (a factory yard
// gate, laid out so faces fall between its bars); a stone sidewalk with its curb; a gas lamp; a steam pipe outlet.
// Blender coordinates (x right, y away from the camera, z up); each returns [mb, mats(, extras)] for World.add.
import { THREE } from './core.js';
import { V, MB, M, EM, ry, RAD } from './lowpoly.js';
import { boxMinMax as bx, building } from './western.js';

// ---------------------------------------------------------------- classical front (bank, court house)
// local frame: the front of the lowest step at y = 0, the building going back to y = D, centred on x = 0.
// extras.signs: the carved name on the frieze (clear letters for western.addSigns), extras.top: height of the cornice
export function classicalFront(seed, { W = 8.4, D = 10, colH = 3.0, cols = 6, steps = 3, text = 'BANK', colors = {} } = {}) {
  const b = new MB(seed), C = Object.assign({ stone: '#d9cfb8', shade: '#c4b89e', col: '#e4dbc6', dark: '#3e2e26', glass: '#2f3a4c', refl: '#53647c', roof: '#5d5a5e', brass: '#c9a252', letter: '#4a4038' }, colors);
  const mats = [M(C.stone, { var: 0.025 }), M(C.shade, { var: 0.03 }), M(C.col, { var: 0.02 }), M(C.dark, { var: 0.05 }), M(C.glass, { var: 0 }), M(C.refl, { var: 0 }), M(C.roof, { var: 0.05 }), M(C.brass, { var: 0.03 })];
  const hw = W / 2, rise = 0.17, tread = 0.36, z0 = steps * rise, yC = steps * tread + 0.42, yW = yC + 1.25;
  // steps (each a slab running back under the building) and the stylobate
  for (let k = 0; k < steps; k++) bx(b, -hw - 0.35 + k * 0.08, hw + 0.35 - k * 0.08, k * tread, D, k * rise - (k ? 0.0 : 0.06), (k + 1) * rise, k % 2 ? 1 : 0, { bevel: 0.012 });
  // the cella wall behind the columns, with its door and tall windows (dark recesses, casings proud of the wall)
  bx(b, -hw + 0.1, hw - 0.1, yW, D, z0, z0 + colH, 0);
  const dw = 1.55, dh = 2.55;
  bx(b, -dw / 2 - 0.16, dw / 2 + 0.16, yW - 0.06, yW + 0.02, z0, z0 + dh + 0.18, 1, { bevel: 0.01 });   // door casing
  bx(b, -dw / 2, dw / 2, yW - 0.1, yW - 0.04, z0, z0 + dh, 3, { bevel: 0.008 });                          // the doors (dark wood)
  bx(b, -0.012, 0.012, yW - 0.12, yW - 0.1, z0 + 0.05, z0 + dh - 0.05, 1);                               // their meeting stile
  for (const sx of [-1, 1]) for (const zz of [0.35, 1.45]) bx(b, sx * dw / 4 - 0.26, sx * dw / 4 + 0.26, yW - 0.125, yW - 0.1, z0 + zz, z0 + zz + 0.85, 3, { bevel: 0.006, va: 0.6 });
  bx(b, -0.2, -0.14, yW - 0.15, yW - 0.12, z0 + 1.2, z0 + 1.32, 7); bx(b, 0.14, 0.2, yW - 0.15, yW - 0.12, z0 + 1.2, z0 + 1.32, 7);   // brass handles
  for (const sx of [-1, 1]) for (const xw of [hw * 0.48, hw * 0.8]) {
    const x = sx * xw, ww = 0.7, wz = z0 + 0.55, wh = 1.95;
    bx(b, x - ww / 2 - 0.12, x + ww / 2 + 0.12, yW - 0.06, yW + 0.02, wz - 0.12, wz + wh + 0.14, 1, { bevel: 0.01 });
    b.poly([V(x - ww / 2, yW - 0.07, wz), V(x + ww / 2, yW - 0.07, wz), V(x + ww / 2, yW - 0.07, wz + wh), V(x - ww / 2, yW - 0.07, wz + wh)], 4, 0);
    b.poly([V(x - ww / 2 + 0.12, yW - 0.075, wz), V(x - ww / 2 + 0.28, yW - 0.075, wz), V(x + ww / 2 - 0.05, yW - 0.075, wz + wh * 0.7), V(x + ww / 2 - 0.2, yW - 0.075, wz + wh * 0.7)], 5, 0);
    bx(b, x - 0.02, x + 0.02, yW - 0.1, yW - 0.07, wz, wz + wh, 1); bx(b, x - ww / 2, x + ww / 2, yW - 0.1, yW - 0.07, wz + wh * 0.5 - 0.02, wz + wh * 0.5 + 0.02, 1);
  }
  // columns: base, slightly tapered smooth shaft, a flared capital and its abacus
  const xs = Array.from({ length: cols }, (_, i) => -hw + 0.55 + ((W - 1.1) * i) / (cols - 1));
  for (const x of xs) {
    bx(b, x - 0.34, x + 0.34, yC - 0.34, yC + 0.34, z0, z0 + 0.16, 1, { bevel: 0.015 });
    b.lathe([[0.3, z0 + 0.16], [0.28, z0 + 0.24]], { seg: 14, loc: V(x, yC, 0), mi: 2, smooth: true, cap_bot: false });
    b.cyl(V(x, yC, z0 + 0.24), V(x, yC, z0 + colH - 0.3), 0.26, 0.22, { seg: 14, mi: 2, smooth: true });
    b.lathe([[0.22, z0 + colH - 0.3], [0.25, z0 + colH - 0.22], [0.33, z0 + colH - 0.14]], { seg: 14, loc: V(x, yC, 0), mi: 2, smooth: true, cap_bot: false });
    bx(b, x - 0.38, x + 0.38, yC - 0.38, yC + 0.38, z0 + colH - 0.14, z0 + colH, 0, { bevel: 0.012 });
  }
  // entablature: architrave, frieze (the name), cornice with dentils
  const zA = z0 + colH, y0e = yC - 0.4;
  bx(b, -hw - 0.05, hw + 0.05, y0e, D, zA, zA + 0.34, 1, { bevel: 0.01 });
  bx(b, -hw - 0.05, hw + 0.05, y0e + 0.03, D, zA + 0.34, zA + 0.86, 0, { bevel: 0.008 });
  for (let x = -hw; x <= hw + 1e-6; x += 0.24) bx(b, x - 0.05, x + 0.05, y0e - 0.07, y0e + 0.03, zA + 0.86, zA + 0.96, 1);
  bx(b, -hw - 0.3, hw + 0.3, y0e - 0.2, D + 0.2, zA + 0.96, zA + 1.16, 0, { bevel: 0.02 });
  // pediment: a shallow triangle over the cornice, its raking cornices, a low roof behind
  const zP = zA + 1.16, pr = 1.25, pw = hw + 0.15;
  const tri = [V(-pw, y0e + 0.08, zP), V(pw, y0e + 0.08, zP), V(0, y0e + 0.08, zP + pr)];
  b.poly(tri, 1, -0.2); b.poly(tri.map((p) => p.clone().add(V(0, 1.2, 0))).reverse(), 1, 0);
  for (let i = 0; i < 3; i++) { const a = tri[i], c = tri[(i + 1) % 3]; b.poly([a, a.clone().add(V(0, 1.2, 0)), c.clone().add(V(0, 1.2, 0)), c], 1, 0); }
  const L = Math.hypot(pw + 0.3, pr + 0.15), ang = Math.atan2(pr, pw);
  for (const sd of [-1, 1]) b.box(V(sd * (pw + 0.3) / 2, y0e - 0.05, zP + pr / 2 + 0.04), [L, 0.32, 0.18], { M: ry(sd * ang), mi: 0, bevel: 0.015 });
  for (const sd of [-1, 1]) b.box(V(sd * (hw + 0.2) / 2, (y0e + 1.2 + D) / 2, zP + pr * 0.42), [Math.hypot(hw + 0.2, pr * 0.85), D - y0e - 1.2, 0.12], { M: ry(sd * Math.atan2(pr * 0.85, hw + 0.2)), mi: 6, bevel: 0.02 });
  const signs = [{ text, x: 0, z: zA + 0.6, w: Math.min(W - 1.2, 0.42 * text.length + 0.6), h: 0.4, clear: true, fg: C.letter, shadowCol: 'rgba(255,255,255,0.35)', fs: 0.86, spacing: 0.34, p: [0, y0e + 0.03 - 0.006, zA + 0.6] }];
  return [b, mats, { signs, top: zP + pr, front: y0e - 0.2, colY: yC, colXs: xs, z0, zA }];
}

// ---------------------------------------------------------------- brick row house (western.building in brick tones)
const BRICK = { wall: '#9b4c3c', side: '#8a4436', trim: '#ebe4d2', stone: '#e0d8c6', dark: '#3a2c28', accent: '#2c2a2e', shutter: '#2c3a34', door: '#3e2a22', curtain: '#e2d3aa', roof: '#4d4549', plank: '#8f8478', joist: '#4f4540', post: '#ebe4d2' };
export function rowHouse(seed, { W = 5.2, H = 10.5, door = -1.35, shop = null, colors = {}, sign = null } = {}) {
  const FL = 0.56, openings = [];
  // a shop front: glazed door + display window, the painted sign board above them (z 3.08-3.76), belts and the upper
  // storeys lifted clear of it
  if (shop) openings.push({ k: 'door', x: shop.door ?? -1.6, z: 0, w: 1.1, h: 2.35, glass: true, transom: true }, { k: 'display', x: shop.win ?? 0.85, z: 0.85, w: 2.6, h: 1.6, nx: 4 });
  else openings.push({ k: 'door', x: door, z: 0, w: 1.05, h: 2.4, transom: true }, { k: 'win', x: door + 1.75, z: 0.55, w: 0.95, h: 1.85, shutters: true }, { k: 'win', x: door + 3.15, z: 0.55, w: 0.95, h: 1.85, shutters: true });
  for (const zz of shop ? [4.35, 7.15] : [3.75, 6.75]) for (const x of [-1.6, 0, 1.6]) openings.push({ k: 'win', x: x * W / 5.2, z: zz, w: 0.92, h: 1.75, shutters: true });
  const signs = sign ? [Object.assign({ x: 0, z: 3.42, w: W - 1.0, h: 0.5, bg: '#2c3a34', fg: '#efdca8', line: '#c9a85a' }, sign)] : [];
  return building(seed, { W, D: 9, H, FL: shop ? 0.06 : FL, front: { kind: 'flat', top: H + 0.5 }, siding: 'stucco', belt: shop ? [3.95, 6.95] : [3.55, 6.55], quoins: false, capDark: true, colors: Object.assign({}, BRICK, colors), porch: { P: 0, kind: 'none' }, openings, signs });
}
// marble stoop: steps from the sidewalk up to a door sill at height FL, toward -y; local origin = the facade at the door centre
export function stoop(seed, { w = 1.35, FL = 0.56, n = 3, rails = true } = {}) {
  const b = new MB(seed), rise = FL / n, tread = 0.3;
  for (let k = 0; k < n; k++) bx(b, -w / 2, w / 2, -(n - k) * tread, 0.02, 0, (k + 1) * rise, k % 2, { bevel: 0.01 });
  if (rails) for (const sd of [-1, 1]) { const x = sd * (w / 2 - 0.05);
    b.cyl(V(x, -n * tread + 0.06, 0), V(x, -n * tread + 0.06, 0.95), 0.025, null, { seg: 6, mi: 2, smooth: false });
    b.cyl(V(x, -n * tread + 0.06, 0.95), V(x, -0.04, FL + 0.9), 0.022, null, { seg: 6, mi: 2, smooth: false });
    b.cyl(V(x, -0.08, FL), V(x, -0.08, FL + 0.9), 0.022, null, { seg: 6, mi: 2, smooth: false });
    b.ico(V(x, -n * tread + 0.06, 0.98), 0.04, { mi: 2 }); }
  return [b, [M('#e6e1d6', { var: 0.02 }), M('#d6d0c4', { var: 0.02 }), M('#26262c', { var: 0.03 })]];
}

// ---------------------------------------------------------------- the sidewalk: stone slab with its curb (top at h)
// (round 9) slabs: true also returns extras.slabs = [mb, mats]: every slab its own flat tone, to add with clip: false
export function sidewalk(seed, x0, x1, y0, y1, { h = 0.15, slab = '#9c8f82', joint = '#857a70', curb = '#b7b0a6', slabs = false } = {}) {
  const b = new MB(seed), sb = slabs ? new MB(seed + 1) : null;
  bx(b, x0, x1, y0 + 0.22, y1, -0.12, h, 0);
  if (slabs) for (let x = Math.floor(x0 / 1.2) * 1.2; x < x1; x += 1.2) for (let y = y0 + 0.24; y < y1 - 0.05; y += 1.1) { const xa = Math.max(x0, x), xb = Math.min(x1, x + 1.2), yb = Math.min(y1, y + 1.1);
    sb.poly([V(xa, y, h + 0.001), V(xb, y, h + 0.001), V(xb, yb, h + 0.001), V(xa, yb, h + 0.001)], 0, sb.u(-1, 1)); }
  bx(b, x0, x1, y0, y0 + 0.24, -0.12, h + 0.006, 2, { bevel: 0.02 });
  for (let x = Math.ceil(x0 / 1.2) * 1.2; x < x1; x += 1.2) b.poly([V(x - 0.02, y0 + 0.24, h + 0.002), V(x + 0.02, y0 + 0.24, h + 0.002), V(x + 0.02, y1, h + 0.002), V(x - 0.02, y1, h + 0.002)], 1, 0);
  for (let y = y0 + 1.3; y < y1 - 0.2; y += 1.1) b.poly([V(x0, y - 0.02, h + 0.002), V(x1, y - 0.02, h + 0.002), V(x1, y + 0.02, h + 0.002), V(x0, y + 0.02, h + 0.002)], 1, 0);
  return [b, [M(slab, { var: 0.03 }), M(joint, { var: 0.0 }), M(curb, { var: 0.03 })], slabs ? { slabs: [sb, [M(slab, { var: 0.09 })]] } : {}];
}

// ---------------------------------------------------------------- iron railing / yard gate (spear tips, three rails)
// xs: the bar positions (local x), from the caller (laid out so faces fall between bars); stone piers at both ends
export function ironRailing(seed, xs, { h = 2.15, mid = 0.78, r = 0.019, pier = true } = {}) {
  const b = new MB(seed), x0 = Math.min(...xs) - 0.12, x1 = Math.max(...xs) + 0.12;
  for (const x of xs) {
    b.cyl(V(x, 0, -0.05), V(x, 0, h), r, null, { seg: 6, mi: 0, smooth: true });
    b.lathe([[r * 2.2, h], [r * 1.2, h + 0.05], [0, h + 0.17]], { seg: 4, loc: V(x, 0, 0), mi: 0, smooth: false, rot: Math.PI / 4 });
    b.ico(V(x, 0, mid + 0.07), r * 1.9, { mi: 0 });
  }
  for (const [zz, th] of [[0.16, 0.05], [mid, 0.045], [h - 0.12, 0.05]]) bx(b, x0, x1, -0.03, 0.03, zz - th / 2, zz + th / 2, 0, { bevel: 0.006 });
  if (pier) for (const x of [x0 - 0.3, x1 + 0.3]) { bx(b, x - 0.3, x + 0.3, -0.3, 0.3, -0.05, h + 0.25, 1, { bevel: 0.02 }); bx(b, x - 0.36, x + 0.36, -0.36, 0.36, h + 0.25, h + 0.37, 2, { bevel: 0.02 }); b.ico(V(x, 0, h + 0.5), 0.17, { mi: 2 }); }
  return [b, [M('#222129', { var: 0.03 }), M('#8b5244', { var: 0.04 }), M('#cfc6b4', { var: 0.03 })]];
}

// ---------------------------------------------------------------- gas street lamp (lamp glass glows a little)
export function gasLamp(seed, h = 3.0) {
  const b = new MB(seed);
  bx(b, -0.13, 0.13, -0.13, 0.13, 0, 0.42, 0, { bevel: 0.02 });
  b.lathe([[0.1, 0.42], [0.07, 0.6], [0.05, 0.7]], { seg: 8, mi: 0, smooth: false });
  b.cyl(V(0, 0, 0.7), V(0, 0, h - 0.4), 0.045, 0.04, { seg: 8, mi: 0, smooth: false });
  bx(b, -0.24, 0.24, -0.02, 0.02, h - 0.62, h - 0.58, 0);   // ladder bar
  const z0 = h - 0.4, z1 = h + 0.05;
  b.lathe([[0.06, z0 - 0.04], [0.14, z0], [0.17, z1]], { seg: 4, mi: 1, smooth: false, rot: Math.PI / 4, cap_bot: false, cap_top: false });
  for (let i = 0; i < 4; i++) { const a = Math.PI / 4 + (i * Math.PI) / 2; b.cyl(V(Math.cos(a) * 0.1, Math.sin(a) * 0.1, z0), V(Math.cos(a) * 0.12, Math.sin(a) * 0.12, z1), 0.012, null, { seg: 4, mi: 0 }); }
  b.lathe([[0.22, z1], [0.2, z1 + 0.04], [0.05, z1 + 0.2], [0.04, z1 + 0.27], [0, z1 + 0.3]], { seg: 4, mi: 0, smooth: false, rot: Math.PI / 4 });
  return [b, [M('#2a2a31', { var: 0.04 }), EM('#f3e2b0', 0.9, { gk: 0.3 })]];
}

// ---------------------------------------------------------------- (round 8) a striped canvas shop awning
// local frame: the wall plane y = 0 (the awning hangs toward -y), origin at the middle of its top edge on the wall.
// Stripes slope from the wall down to the front edge (d out, drop lower), a scalloped valance hangs from the front, two
// iron arms brace it from the wall. extras.shades: the shade it throws on the wall below (for western.addSigns).
export function shopAwning(seed, { w = 3.0, d = 1.15, drop = 0.55, val = 0.2, cols = ['#b8423a', '#efe6d0'], stripe = 0.25 } = {}) {
  const b = new MB(seed), n = Math.max(2, Math.round(w / stripe)), sw = w / n, P = (x, t) => V(x, -d * t, -drop * t);
  for (let i = 0; i < n; i++) { const x0 = -w / 2 + i * sw, x1 = x0 + sw; b.poly([P(x0, 0), P(x0, 1), P(x1, 1), P(x1, 0)], i % 2, 0); }
  // valance: one tongue per stripe, a rounded lower edge (three points), in the stripe's colour, a hair in front of the edge
  for (let i = 0; i < n; i++) { const x0 = -w / 2 + i * sw, x1 = x0 + sw, y = -d - 0.004, z = -drop;
    b.poly([V(x0, y, z), V(x0, y, z - val * 0.7), V(x0 + sw * 0.25, y, z - val * 0.95), V(x0 + sw * 0.5, y, z - val), V(x0 + sw * 0.75, y, z - val * 0.95), V(x1, y, z - val * 0.7), V(x1, y, z)], i % 2, 0); }
  // side triangles (the cheeks), in the light stripe colour
  for (const sx of [-w / 2, w / 2]) b.poly([V(sx, 0, 0), V(sx, -d, -drop), V(sx, -d, -drop - val * 0.7)], 1, 0);
  // iron arms from the wall to the front corners, a rod along the top edge
  for (const sx of [-w / 2 + 0.06, w / 2 - 0.06]) b.cyl(V(sx, 0.0, -drop - 0.55), V(sx, -d + 0.03, -drop + 0.02), 0.015, null, { seg: 4, mi: 2 });
  b.cyl(V(-w / 2 - 0.05, -0.04, 0.01), V(w / 2 + 0.05, -0.04, 0.01), 0.025, null, { seg: 6, mi: 2 });
  return [b, [M(cols[0], { var: 0.03 }), M(cols[1], { var: 0.02 }), M('#26262c', { var: 0.03 })], { signs: [], shades: [{ x0: -w / 2, x1: w / 2, z: -0.02, h: 1.1, op: 0.5, y: -0.11 }] }];
}

// ---------------------------------------------------------------- (round 8) bunting: a sagging cord with triangular pennants
// a0, a1: Blender [x, y, z] ends of the cord; colours cycle. Static (it is light cloth, but the street has flags that move).
export function bunting(seed, a0, a1, { sag = 0.25, every = 0.32, size = 0.22, cols = ['#b8423a', '#efe6d0', '#3f5a8a'] } = {}) {
  const b = new MB(seed), L = Math.hypot(a1[0] - a0[0], a1[1] - a0[1]), n = Math.max(2, Math.round(L / every));
  const at = (t) => V(a0[0] + (a1[0] - a0[0]) * t, a0[1] + (a1[1] - a0[1]) * t, a0[2] + (a1[2] - a0[2]) * t - sag * 4 * t * (1 - t));
  for (let i = 0; i < 16; i++) b.cyl(at(i / 16), at((i + 1) / 16), 0.006, null, { seg: 4, mi: 3, cap: false });
  for (let i = 0; i < n; i++) { const t0 = (i + 0.15) / n, t1 = (i + 0.85) / n, p0 = at(t0), p1 = at(t1), m = p0.clone().lerp(p1, 0.5);
    b.poly([p0, p1, V(m.x, m.y, m.z - size)], i % cols.length, 0); }
  return [b, [...cols.map((c) => M(c, { var: 0.03 })), M('#3a3438', { var: 0 })]];
}

// ---------------------------------------------------------------- a steam pipe out of a factory wall (elbow down to an outlet)
export function steamPipe(seed, { L = 0.7, z = 1.9 } = {}) {
  const b = new MB(seed);
  b.cyl(V(0, 0.05, z), V(0, -L, z), 0.07, null, { seg: 10, mi: 0, smooth: true });
  b.lathe([[0.1, -0.02], [0.1, 0.05]], { seg: 10, loc: V(0, 0, z), M: new THREE.Matrix3().set(1, 0, 0, 0, 0, 1, 0, -1, 0), mi: 1, smooth: false });
  b.cyl(V(0, -L, z), V(0, -L, z + 0.28), 0.075, 0.09, { seg: 10, mi: 0, smooth: true });
  bx(b, -0.11, 0.11, -L - 0.11, -L + 0.11, z - 0.06, z + 0.04, 1);
  return [b, [M('#4a4448', { var: 0.04 }), M('#6a5f58', { var: 0.04 })]];
}
export { RAD };
