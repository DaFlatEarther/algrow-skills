// (round 10, helper A) Pieces for sets/wagontown.js, a day camp of covered wagons on the open prairie (minute 5):
// the chuck box on the tail of the cook's wagon (its lid let down as the work table on a leg, pigeonholes of tins, jars
// and sacks), the cook fire's iron crane with the stew pot hanging over the flames, a long trestle table with a cloth
// that falls to the ground on the near side (so the sitters behind it, c.sit.noLap, read as seated at a table), plank
// benches, tableware, clothes pegged on a line swaying on their pegs, a hitching stake, and the camp dog: a 2D drawing on
// a camera-facing card in roverArt's flat language (big white eyes with tall pupils and a glint, flat tones, no lines),
// sitting with its head turned to us, the tail wagging on twos, one blink.
// Blender coordinates (x right, y away from the camera, z up), front toward -y, standing on z = 0; builders return
// [MB, materials] like lib/lowpoly.js. Used only by sets/wagontown.js.
import { THREE, rng, canvasTex } from './core.js';
import { V, MB, M } from './lowpoly.js';

// the chuck box: a cabinet hung on the wagon's tail (local origin: the middle of its front face at the BED's height
// `bed` above the ground; the cabinet reaches back +y into the wagon). The lid is let down toward the camera as a table
// (its top at the bed's height) on one leg to the ground; shelves of tins, jars, a coffee mill, sacks and a plate stack.
export function chuckBox(seed, { w = 1.3, d = 0.62, h = 1.0, bed = 0.78, lid = 0.72, wood = '#8a6440', dark = '#5a3e28', inside = '#3a2a20' } = {}) {
  const b = new MB(seed), hw = w / 2;
  for (const sx of [-1, 1]) b.box(V(sx * (hw - 0.02), d / 2, h / 2), [0.04, d, h], { mi: 0, bevel: 0.008 });       // the sides
  b.box(V(0, d / 2, h - 0.02), [w, d, 0.04], { mi: 0, bevel: 0.008 });                                               // the top
  b.box(V(0, d / 2, 0.02), [w, d, 0.04], { mi: 0, bevel: 0.006 });                                                   // the bottom
  b.box(V(0, d - 0.04, h / 2), [w - 0.06, 0.03, h - 0.06], { mi: 2 });                                              // the dark back inside
  for (const z of [0.36, 0.66]) b.box(V(0, d / 2, z), [w - 0.06, d - 0.06, 0.03], { mi: 0 });                       // two shelves
  for (const [x, z0, z1] of [[-0.18, 0.04, 0.36], [0.22, 0.04, 0.36], [0.05, 0.36, 0.66], [-0.3, 0.66, h - 0.04], [0.28, 0.66, h - 0.04]]) b.box(V(x, d / 2, (z0 + z1) / 2), [0.03, d - 0.06, z1 - z0], { mi: 0 });
  b.box(V(0, -0.015, h - 0.05), [w + 0.02, 0.03, 0.1], { mi: 1, bevel: 0.006 });                                   // the front rail
  // the drawers in the bottom row: three fronts with knobs
  for (const [x0, x1] of [[-hw + 0.04, -0.2], [-0.16, 0.2], [0.24, hw - 0.04]]) { const xc = (x0 + x1) / 2;
    b.box(V(xc, 0.01, 0.2), [x1 - x0 - 0.02, 0.03, 0.3], { mi: 0, bevel: 0.006 }); b.ico(V(xc, -0.01, 0.22), 0.022, { mi: 1 }); }
  // tins, jars, a coffee mill and sacks on the shelves (pulled 8 cm in from the front edge)
  const tin = (x, z, r, hh, mi) => b.lathe([[r, 0], [r, hh]], { seg: 8, loc: V(x, 0.18, z), mi, smooth: false });
  for (const [x, r, hh, mi] of [[-0.5, 0.06, 0.16, 4], [-0.36, 0.05, 0.12, 5], [-0.22, 0.055, 0.18, 4]]) tin(x, 0.375, r, hh, mi);
  for (const [x, r, hh, mi] of [[0.14, 0.05, 0.14, 6], [0.27, 0.06, 0.18, 5], [0.42, 0.05, 0.15, 4], [0.53, 0.045, 0.12, 6]]) tin(x, 0.375, r, hh, mi);
  b.box(V(-0.15, 0.2, 0.42), [0.12, 0.12, 0.1], { mi: 0, bevel: 0.01 }); b.cyl(V(-0.15, 0.2, 0.47), V(-0.15, 0.2, 0.52), 0.035, null, { seg: 6, mi: 1 });   // the coffee mill
  for (const [x, s] of [[-0.48, 1], [0.42, 0.9]]) b.ico(V(x, 0.22, 0.685 + 0.11 * s), 0.13 * s, { scale: [1.05, 0.9, 0.95], jit: 0.12, mi: 3, flat_bottom: -0.8 });   // flour and bean sacks
  for (let k = 0; k < 6; k++) b.cyl(V(0.0, 0.2, 0.685 + k * 0.016), V(0.0, 0.2, 0.685 + (k + 1) * 0.016 - 0.004), 0.12, null, { seg: 10, mi: 5 });   // a stack of tin plates
  // the lid let down as the work table, its front edge on a leg; a dish pan and a cutting board with a loaf on it
  b.box(V(0, -lid / 2 - 0.01, -0.02), [w, lid, 0.04], { mi: 0, bevel: 0.008 });
  b.box(V(0, -lid + 0.06, -bed / 2 - 0.02), [0.06, 0.06, bed - 0.04], { mi: 1 });                                  // the leg
  b.lathe([[0.15, 0], [0.19, 0.09], [0.2, 0.1]], { seg: 12, loc: V(-0.34, -0.34, 0.0), mi: 5, smooth: false, cap_top: false });   // the dish pan
  b.box(V(0.26, -0.36, 0.015), [0.42, 0.26, 0.03], { mi: 0, bevel: 0.006 }); b.ico(V(0.22, -0.36, 0.075), 0.08, { scale: [1.5, 0.95, 0.75], jit: 0.05, mi: 7, flat_bottom: -0.6 });
  return [b, [M(wood, { var: 0.06 }), M(dark, { var: 0.06 }), M(inside, { var: 0.03 }), M('#d8cba6', { var: 0.05 }), M('#a04a3a', { var: 0.05 }), M('#5a6e8a', { var: 0.05 }), M('#c8a04a', { var: 0.05 }), M('#b8824a', { var: 0.04 })]];
}

// the cook fire's crane: two iron uprights either side of the fire, a bar across at `h`, a pot-hook chain and the stew
// pot hanging over the fire (pot top at `potTop`); local origin: the fire's middle on the ground
// a fire grate: an iron grill on four short legs over the fire (its top at `h`), the stew pot standing on it with its
// bail laid back; nothing tall to cross the cook standing behind it
export function fireGrate(seed, { w = 0.72, d = 0.5, h = 0.3, potR = 0.19, potH = 0.27 } = {}) {
  const b = new MB(seed), hw = w / 2, hd = d / 2;
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) b.cyl(V(sx * hw, sy * hd, -0.05), V(sx * hw, sy * hd, h), 0.013, null, { seg: 4, mi: 0 });
  for (const sy of [-1, 1]) b.box(V(0, sy * hd, h), [w + 0.03, 0.025, 0.02], { mi: 0 });
  for (const sx of [-1, 1]) b.box(V(sx * hw, 0, h), [0.025, d + 0.03, 0.02], { mi: 0 });
  for (let k = 1; k < 6; k++) b.box(V(-hw + (w * k) / 6, 0, h), [0.012, d, 0.014], { mi: 0 });
  const z0 = h + 0.01;
  b.lathe([[0, z0], [potR * 0.62, z0], [potR * 0.95, z0 + 0.06], [potR * 1.04, z0 + potH * 0.55], [potR, z0 + potH * 0.9], [potR * 1.06, z0 + potH]], { seg: 14, mi: 1, cap_top: false });
  b.lathe([[potR * 0.98, z0 + potH * 0.85], [0, z0 + potH * 0.85]], { seg: 14, mi: 2, cap_top: false, cap_bot: false });   // the stew
  b.tube(Array.from({ length: 9 }, (_, i) => { const t = (Math.PI * i) / 8; return V(Math.cos(t) * potR * 1.04, 0.02 + Math.sin(t) * 0.16, z0 + potH - 0.01); }), 0.006, { seg: 4, mi: 0 });   // the bail, laid back
  return [b, [M('#2f2d33', { var: 0.05 }), M('#34323a', { var: 0.04 }), M('#8a5a30', { var: 0.03 })]];
}
export function fireCrane(seed, { span = 1.25, h = 1.0, potTop = 0.72, potR = 0.2 } = {}) {
  const b = new MB(seed), hs = span / 2;
  for (const sx of [-1, 1]) { b.cyl(V(sx * hs, 0, -0.15), V(sx * hs, 0, h + 0.06), 0.018, null, { seg: 5, mi: 0 });
    b.cyl(V(sx * hs, 0, h - 0.02), V(sx * (hs + 0.06), 0, h + 0.12), 0.014, null, { seg: 4, mi: 0 }); }               // the hooked tops
  b.cyl(V(-hs - 0.04, 0, h), V(hs + 0.04, 0, h), 0.015, null, { seg: 5, mi: 0 });
  b.cyl(V(0, 0, h), V(0, 0, potTop + 0.17), 0.006, null, { seg: 4, mi: 0, cap: false });
  b.tube(Array.from({ length: 9 }, (_, i) => { const t = (Math.PI * i) / 8; return V(Math.cos(t) * potR * 1.02, 0, potTop - 0.02 + Math.sin(t) * 0.17); }), 0.006, { seg: 4, mi: 0 });   // the bail
  const z0 = potTop - 0.3;
  b.lathe([[0, z0], [potR * 0.62, z0], [potR * 0.95, z0 + 0.06], [potR * 1.04, z0 + 0.16], [potR, z0 + 0.27], [potR * 1.06, z0 + 0.3]], { seg: 14, mi: 1, cap_top: false });
  b.lathe([[potR * 0.98, z0 + 0.25], [0, z0 + 0.25]], { seg: 14, mi: 2, cap_top: false, cap_bot: false });           // the stew
  return [b, [M('#2f2d33', { var: 0.05 }), M('#34323a', { var: 0.04 }), M('#8a5a30', { var: 0.03 })]];
}

// a long trestle table with a cloth over it that falls to `drop` above the ground on the near (front) side and both ends
// in soft folds, a darker hem band; the far side is open (the far sitters' laps are hidden by the top and the cloth)
export function longClothTable(seed, { L = 3.8, W = 0.84, H = 0.66, drop = 0.07, cloth = '#ddd2b6', hem = '#9a4a3c', wood = '#7b5a3b' } = {}) {
  const b = new MB(seed), R = rng(seed * 7 + 3), hl = L / 2, hw = W / 2, z0 = drop;
  b.box(V(0, 0, H - 0.02), [L + 0.04, W + 0.04, 0.04], { mi: 0, bevel: 0.008 });                                    // the cloth over the top
  for (const sx of [-1, 1]) { const x = sx * (hl - 0.35);                                                            // trestles seen at the back
    b.box(V(x, hw - 0.1, H / 2), [0.07, 0.07, H - 0.04], { mi: 2 }); b.box(V(x, 0, 0.08), [0.06, W - 0.1, 0.06], { mi: 2 }); }
  const n = Math.max(8, Math.round(L / 0.17)), yF = -hw - 0.025;
  for (let i = 0; i < n; i++) { const xa = -hl - 0.02 + ((L + 0.04) * i) / n, xc = -hl - 0.02 + ((L + 0.04) * (i + 1)) / n, da = i % 2 ? -0.025 : 0, dc = i % 2 ? 0 : -0.025, za = z0 + R() * 0.03, zc = z0 + R() * 0.03;
    b.poly([V(xa, yF + da, za + 0.08), V(xc, yF + dc, zc + 0.08), V(xc, yF, H - 0.03), V(xa, yF, H - 0.03)], 0, i % 2 ? -0.3 : 0.15);
    b.poly([V(xa, yF + da - 0.002, za), V(xc, yF + dc - 0.002, zc), V(xc, yF + dc - 0.002, zc + 0.08), V(xa, yF + da - 0.002, za + 0.08)], 1, 0); }
  for (const sx of [-1, 1]) { const x = sx * (hl + 0.025);
    b.poly(sx < 0 ? [V(x, hw, z0 + 0.08), V(x, yF, z0 + 0.08), V(x, yF, H - 0.03), V(x, hw, H - 0.03)] : [V(x, yF, z0 + 0.08), V(x, hw, z0 + 0.08), V(x, hw, H - 0.03), V(x, yF, H - 0.03)], 0, -0.5);
    b.poly(sx < 0 ? [V(x - 0.002, hw, z0), V(x - 0.002, yF, z0), V(x - 0.002, yF, z0 + 0.08), V(x - 0.002, hw, z0 + 0.08)] : [V(x + 0.002, yF, z0), V(x + 0.002, hw, z0), V(x + 0.002, hw, z0 + 0.08), V(x + 0.002, yF, z0 + 0.08)], 1, -0.3); }
  return [b, [M(cloth, { var: 0.035 }), M(hem, { var: 0.03 }), M(wood, { var: 0.06 })]];
}
// a plank bench along x, its top at `top`
export function plankBench(seed, L = 1.6, D = 0.3, top = 0.4, { wood = '#8a6440', leg = '#6a4a30' } = {}) {
  const b = new MB(seed);
  b.box(V(0, 0, top - 0.025), [L, D, 0.05], { mi: 0, bevel: 0.01 });
  for (const sx of [-1, 1]) b.box(V(sx * (L / 2 - 0.14), 0, (top - 0.05) / 2), [0.06, D - 0.06, top - 0.05], { mi: 1, bevel: 0.008 });
  return [b, [M(wood, { var: 0.07 }), M(leg, { var: 0.06 })]];
}
// tableware on a table top (local z = 0 is the top): places = [[x, y, kind]] kind 'plate' | 'cup' | 'bowl' | 'loaf' | 'pot'
// | 'jug'; one MB, three materials (tin, crust, dark iron)
export function tableware(seed, places) {
  const b = new MB(seed);
  for (const [x, y, kind] of places) {
    if (kind === 'plate') b.lathe([[0, 0], [0.09, 0], [0.12, 0.018], [0.11, 0.02]], { seg: 12, loc: V(x, y, 0.002), mi: 0, smooth: false });
    else if (kind === 'cup') b.lathe([[0, 0], [0.04, 0], [0.045, 0.09], [0.04, 0.09]], { seg: 10, loc: V(x, y, 0.002), mi: 0, cap_top: false });
    else if (kind === 'bowl') b.lathe([[0, 0], [0.05, 0], [0.09, 0.05], [0.085, 0.055]], { seg: 12, loc: V(x, y, 0.002), mi: 0, smooth: false });
    else if (kind === 'loaf') b.ico(V(x, y, 0.06), 0.1, { scale: [1.6, 0.9, 0.7], jit: 0.06, mi: 1, flat_bottom: -0.75 });
    else if (kind === 'pot') { b.lathe([[0, 0], [0.13, 0], [0.15, 0.05], [0.15, 0.17], [0.16, 0.18]], { seg: 12, loc: V(x, y, 0.002), mi: 2, cap_top: false }); b.lathe([[0.145, 0.15], [0, 0.15]], { seg: 12, loc: V(x, y, 0.002), mi: 1, cap_top: false, cap_bot: false }); }
    else if (kind === 'jug') { b.lathe([[0, 0], [0.07, 0], [0.085, 0.08], [0.06, 0.2], [0.035, 0.24], [0.04, 0.26]], { seg: 10, loc: V(x, y, 0.002), mi: 3 }); }
  }
  return [b, [M('#a2a8b0', { var: 0.03 }), M('#b07a44', { var: 0.04 }), M('#33313a', { var: 0.04 }), M('#c8b48a', { var: 0.04 })]];
}

// clothes pegged on a line: returns { group, update(t) }; at(t) -> Blender point on the line (lib/shack.js washLine). Each
// item [t along the line, width, height, colour, phase]: a pivot turned along the line, the cloth swinging about its pegged
// top edge in a slow breeze, on twos like the drawings
export function lineClothes(parent, at, items, T3) {
  const g = new THREE.Group(); parent.add(g); const parts = [];
  for (const [t, w, h, col, ph] of items) {
    const p = at(t), a = at(Math.min(1, t + 0.01)), piv = new THREE.Group(); piv.position.set(...T3(p.x, p.y, p.z - 0.01)); piv.rotation.y = Math.atan2(a.y - p.y, a.x - p.x); g.add(piv);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h).translate(0, -h / 2, 0), new THREE.MeshLambertMaterial({ color: new THREE.Color(col), side: THREE.DoubleSide }));
    m.castShadow = true; m.receiveShadow = true; piv.add(m); parts.push([m, ph]); }
  return { group: g, update(t) { const tt = Math.floor(t * 12 + 1e-6) / 12; for (const [m, ph] of parts) m.rotation.x = 0.12 * Math.sin(tt * 1.6 + ph) + 0.05 * Math.sin(tt * 3.1 + ph * 2); } };
}
// a hitching stake with a coil of rope (the horses' tether point)
export function stake(seed, h = 0.9) {
  const b = new MB(seed);
  b.cyl(V(0, 0, -0.2), V(0, 0, h), 0.05, 0.04, { seg: 6, mi: 0 });
  for (let k = 0; k < 3; k++) b.cyl(V(0, 0, h - 0.18 + k * 0.035), V(0, 0, h - 0.18 + k * 0.035 + 0.03), 0.062, null, { seg: 8, mi: 1 });
  return [b, [M('#6d4b33', { var: 0.08 }), M('#b8a27a', { var: 0.03 })]];
}

// ---------------------------------------------------------------- the camp dog (a 2D drawing on a camera-facing card)
// Sitting in profile toward +x (dir -1 mirrors it), the head turned to the camera: a tan-and-white mutt with a white
// chest, muzzle and paws, floppy brown ears, a black nose, big white eyes with tall pupils and a glint, a pink tongue
// that shows while it pants (on threes). The tail is its own card hinged at the rump, wagging on twos; one blink at
// blinkAt (two drawings); look: [[t, k]] turns the eyes (k -1..1, the pupils slide; on twos).
function dogTextures(col, dark, belly) {
  const body = (blink, pant, look) => canvasTex(256, 256, (g) => {
    const E = (x, y, rx, ry, a, f) => { g.fillStyle = f; g.beginPath(); g.ellipse(x, y, rx, ry, a, 0, Math.PI * 2); g.fill(); };
    const P = (pts, f) => { g.fillStyle = f; g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill(); };
    const L = (pts, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.lineCap = 'round'; g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
    E(92, 206, 50, 44, 0, col); E(64, 240, 30, 11, 0, col);                              // haunch, the hind foot
    E(120, 176, 46, 56, -0.25, col);                                                     // the body, sitting up
    E(150, 178, 26, 46, 0.12, belly);                                                    // the white chest
    g.fillStyle = col; g.fillRect(132, 188, 19, 56); g.fillRect(156, 190, 19, 54);       // front legs
    g.fillStyle = belly; g.fillRect(132, 226, 19, 18); g.fillRect(156, 226, 19, 18);     // white socks
    E(142, 246, 13, 6, 0, belly); E(166, 246, 13, 6, 0, belly);                          // paws
    E(156, 98, 50, 44, 0, col);                                                          // the head
    P([[108, 70], [92, 86], [94, 140], [112, 146], [122, 100]], dark); P([[204, 70], [220, 86], [218, 140], [200, 146], [190, 100]], dark);   // floppy ears
    E(156, 74, 14, 24, 0, belly);                                                        // the blaze
    E(156, 124, 30, 22, 0, belly);                                                       // muzzle
    if (pant) { P([[146, 132], [166, 132], [164, 156], [156, 160], [148, 156]], '#d9786e'); L([[156, 136], [156, 152]], '#b85a52', 2.5); }
    else L([[146, 136], [156, 140], [166, 136]], '#3a2a20', 3.5);
    E(156, 114, 11, 8, 0, '#2a2226'); E(152, 111, 3, 2, 0, '#6a6268');                  // the nose and its shine
    if (blink) { L([[124, 96], [137, 102], [150, 96]], '#3a2a20', 4); L([[162, 96], [175, 102], [188, 96]], '#3a2a20', 4); }
    else { const dx = look * 4; E(137, 94, 14, 16, 0, '#f6f2ea'); E(175, 94, 14, 16, 0, '#f6f2ea'); E(139 + dx, 96, 6.5, 11, 0, '#1c1a1e'); E(177 + dx, 96, 6.5, 11, 0, '#1c1a1e');
      E(136 + dx, 90, 2.8, 2.8, 0, '#ffffff'); E(174 + dx, 90, 2.8, 2.8, 0, '#ffffff'); }
  });
  const tail = canvasTex(128, 128, (g) => {
    g.lineCap = 'round'; g.strokeStyle = col; g.lineWidth = 15; g.beginPath(); g.moveTo(14, 118); g.bezierCurveTo(30, 112, 40, 70, 62, 46); g.stroke();
    g.strokeStyle = belly; g.lineWidth = 15; g.beginPath(); g.moveTo(58, 52); g.lineTo(70, 36); g.stroke();
  });
  const T = {}; for (const bl of [0, 1]) for (const pa of [0, 1]) for (const lk of [-1, 0, 1]) T[`${bl}${pa}${lk}`] = body(!!bl, !!pa, lk);
  return { T, tail };
}
export function dog2D(S, at, T3, { col = '#b07a46', dark = '#7a4e2c', belly = '#f2e8d6', dir = 1, s = 0.62, blinkAt = 1.0, pant = [], look = [[0, 0]], wag = 1 } = {}) {
  const tx = dogTextures(col, dark, belly), mats = {}, mat = (map) => new THREE.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.05, side: THREE.DoubleSide, fog: true });
  for (const k in tx.T) mats[k] = mat(tx.T[k]);
  const card = new THREE.Group(); card.position.set(...T3(...at)); S.add(card);
  const flip = new THREE.Group(); flip.scale.x = dir; card.add(flip);
  const bg = new THREE.PlaneGeometry(s, s); bg.translate(0, s / 2, 0);
  const body = new THREE.Mesh(bg, mats['000']); body.renderOrder = 2; flip.add(body);
  const ts = s * 0.5, tg = new THREE.PlaneGeometry(ts, ts); tg.translate(ts * (0.5 - 14 / 128), ts * (0.5 - 10 / 128), 0);
  const pivot = new THREE.Group(); pivot.position.set(s * (60 / 256 - 0.5), s * (26 / 256), -0.004); flip.add(pivot);
  const tailM = new THREE.Mesh(tg, mat(tx.tail)); tailM.renderOrder = 2; pivot.add(tailM);
  const sh = new THREE.Mesh(new THREE.CircleGeometry(1, 20), new THREE.MeshBasicMaterial({ color: '#2e2620', transparent: true, opacity: 0.3, depthWrite: false }));
  sh.rotation.x = -Math.PI / 2; sh.scale.set(s * 0.45, s * 0.15, 1); sh.position.set(...T3(at[0] - dir * s * 0.08, at[1], at[2] + 0.004)); sh.renderOrder = 1; S.add(sh);
  return { update(t, camera) {
    const n = Math.floor(t * 12 + 1e-6), tt = Math.floor(n / 2) * 2 / 12;   // on twos
    if (camera) card.quaternion.copy(camera.quaternion);
    const b = Math.floor(blinkAt * 12 + 1e-6), bl = n >= b && n < b + 2 ? 1 : 0;
    const pa = pant.some(([a, c]) => tt >= a && tt < c) && Math.floor(n / 3) % 2 === 0 ? 1 : 0;
    let lk = 0; for (const [a, k] of look) if (tt >= a) lk = k;
    body.material = mats[`${bl}${pa}${lk}`];
    pivot.rotation.z = -(0.15 + 0.38 * wag * Math.sin(tt * 2 * Math.PI * 1.5));
  } };
}
