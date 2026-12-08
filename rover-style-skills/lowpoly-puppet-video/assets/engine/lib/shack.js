// Shanty props for the kit (new in the opening kit): a plank shack with a shed roof and a stovepipe, a washing line
// on two poles, a mud puddle. Blender coordinates (x right, y away from the camera, z up), [mb, mats, info] for World.add.
import { THREE, rng } from './core.js';
import { V, MB, M, EM } from './lowpoly.js';

const rx = (a) => { const c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(1, 0, 0, 0, c, -s, 0, s, c); };
const rzM = (a) => { const c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(c, -s, 0, s, c, 0, 0, 0, 1); };

// Shack: front wall in the plane y = 0 facing -y, body behind it, origin on the ground at the middle of the front.
// Front of loose vertical planks (gaps show the dark wall behind, a few boards weathered or patched), a plank door,
// a small window with a board nailed across, a shed roof sloping to the back with a stovepipe.
// o: { W, D, H (front eave), rise (front higher than back by), door: x, win: x | null, pipe: x, colors,
//      (round 8) detail: false (far rows), shutter: 'L'|'R'|'both'|false, curtain: false, lantern, patch, sign: { text, x, z, w, h, bg, fg },
//      awning: true | { x0, x1, d },
//      (round 9, all opt-in; the defaults draw the round-8 shack) roof: 'shed' (default) | 'gable' (a front gable, ridge
//      running back, o.pitch = rise of the ridge over the eave, default 0.33 W) | 'flat' (a near-level tar-paper roof behind a
//      front parapet board); win2: x (a small upper window in a taller front, H >= 3.2); deck: true | { x0, x1, d } (a plank
//      stoop in front of the door, 0.15 m high) }
// info also gives top (highest point, local z) and roof.
// shackStilts(seed, { W, D, h, door }) -> [mb, mats]: posts and braces under the front of a shack standing on a slope
//   (placed at the shack's own pos: the posts run from z = -h to 0) and a step ladder up to the door
// info: { pipe: top of the stovepipe (local), door: [x0, x1], signs, shades (for western.addSigns), awning }
// Slots: 0 plank, 1 plank light, 2 plank dark, 3 body/side, 4 roof, 5 roof strip, 6 door, 7 glass, 8 iron, 9 frame,
//        10 shutter paint, 11 curtain cloth, 12 lantern glass, 13 tin
export function shack(seed, o = {}) {
  const b = new MB(seed), R = b.R, U = (a, c) => a + (c - a) * R();
  const W = o.W ?? 3.6, D = o.D ?? 3.2, H = o.H ?? 2.6, rise = o.rise ?? 0.35, hw = W / 2;
  const C = Object.assign({ plank: '#7a6450', light: '#8d7559', dark: '#64503f', side: '#6c5846', roof: '#4a3c33', strip: '#3a2f29', door: '#3f3129', glass: '#34455a', iron: '#2e2c30', frame: '#5a4838' }, o.colors || {});
  const dx = o.door ?? -0.6, dw = 0.82, dh = 1.85, wx = o.win === undefined ? 0.85 : o.win, ww = 0.6, wz0 = 1.05, wz1 = 1.55;
  // body (dark wall seen through the plank gaps), sides and back
  b.box(V(0, D / 2 + 0.03, H / 2), [W - 0.04, D - 0.06, H], { mi: 3 });
  // front planks, split around the door and window
  const holes = [[dx - dw / 2, dx + dw / 2, 0, dh]]; if (wx != null) holes.push([wx - ww / 2, wx + ww / 2, wz0, wz1]);
  const pw = 0.21;
  for (let x = -hw; x < hw - 0.02; x += pw + 0.022) {
    const x1 = Math.min(hw, x + pw), xc = (x + x1) / 2, top = H + U(-0.04, 0.03), mi = R() < 0.16 ? 1 : R() < 0.2 ? 2 : 0, va = U(-0.6, 0.6);
    let iv = [[0.02, top]];
    for (const [h0, h1, z0, z1] of holes) if (x1 > h0 - 0.04 && x < h1 + 0.04) iv = iv.flatMap(([p, q]) => { const out = []; if (z0 > p) out.push([p, Math.min(q, z0 - 0.06)]); if (z1 < q) out.push([Math.max(p, z1 + 0.06), q]); return out.filter(([a, c]) => c - a > 0.05); });
    for (const [p, q] of iv) b.box(V(xc, -0.02, (p + q) / 2), [x1 - x, 0.035, q - p], { mi, va });
  }
  // door: planks with a Z brace, frame boards
  b.box(V(dx, -0.005, dh / 2), [dw, 0.03, dh], { mi: 6 });
  for (let i = 0; i < 4; i++) b.box(V(dx - dw / 2 + (i + 0.5) * (dw / 4), -0.025, dh / 2), [dw / 4 - 0.015, 0.012, dh - 0.04], { mi: 6, va: U(-0.5, 0.5) });
  for (const z of [0.35, dh - 0.35]) b.box(V(dx, -0.042, z), [dw - 0.06, 0.02, 0.1], { mi: 9 });
  b.box(V(dx, -0.042, dh / 2), [0.08, 0.02, Math.hypot(dw - 0.1, dh - 0.7)], { M: rotY(Math.atan2(dw - 0.1, dh - 0.7)), mi: 9 });
  b.box(V(dx - dw / 2 - 0.05, -0.04, dh / 2 + 0.05), [0.08, 0.04, dh + 0.1], { mi: 9 }); b.box(V(dx + dw / 2 + 0.05, -0.04, dh / 2 + 0.05), [0.08, 0.04, dh + 0.1], { mi: 9 }); b.box(V(dx, -0.04, dh + 0.06), [dw + 0.18, 0.04, 0.08], { mi: 9 });
  // window: dark glass, frame, a board nailed across
  if (wx != null) {
    b.box(V(wx, 0.0, (wz0 + wz1) / 2), [ww, 0.02, wz1 - wz0], { mi: 7 });
    for (const [cx, cz, sx, sz] of [[wx, wz0 - 0.03, ww + 0.14, 0.06], [wx, wz1 + 0.03, ww + 0.14, 0.06], [wx - ww / 2 - 0.035, (wz0 + wz1) / 2, 0.07, wz1 - wz0], [wx + ww / 2 + 0.035, (wz0 + wz1) / 2, 0.07, wz1 - wz0], [wx, (wz0 + wz1) / 2, 0.035, wz1 - wz0]]) b.box(V(cx, -0.035, cz), [sx, 0.03, sz], { mi: 9 });
    if (o.board !== false) b.box(V(wx, -0.058, (wz0 + wz1) / 2), [Math.hypot(ww + 0.1, wz1 - wz0) * 0.98, 0.022, 0.09], { M: rotY(-Math.atan2(wz1 - wz0, ww + 0.1)), mi: 1 });
  }
  // (round 9) o.win2: a small upper window (a loft) in a taller front
  if (o.win2 != null) { const x2 = o.win2, z0 = H - 1.05, z1 = H - 0.6, w2 = 0.5;
    b.box(V(x2, -0.04, (z0 + z1) / 2), [w2, 0.02, z1 - z0], { mi: 7 });
    for (const [cx, cz, sx, sz] of [[x2, z0 - 0.03, w2 + 0.12, 0.06], [x2, z1 + 0.03, w2 + 0.12, 0.06], [x2 - w2 / 2 - 0.03, (z0 + z1) / 2, 0.06, z1 - z0], [x2 + w2 / 2 + 0.03, (z0 + z1) / 2, 0.06, z1 - z0], [x2, (z0 + z1) / 2, 0.03, z1 - z0]]) b.box(V(cx, -0.06, cz), [sx, 0.03, sz], { mi: 9 }); }
  // (round 9) o.deck: a plank stoop in front of the door (boards across two bearers)
  if (o.deck) { const Dk = Object.assign({ x0: dx - dw / 2 - 0.5, x1: dx + dw / 2 + 0.5, d: 0.95 }, o.deck === true ? {} : o.deck);
    for (const yy of [-0.15, -Dk.d + 0.12]) b.box(V((Dk.x0 + Dk.x1) / 2, yy, 0.05), [Dk.x1 - Dk.x0 - 0.1, 0.1, 0.1], { mi: 2 });
    for (let x = Dk.x0; x < Dk.x1 - 0.05; x += 0.2) b.box(V(x + 0.09, -Dk.d / 2, 0.13), [0.17, Dk.d, 0.04], { mi: R() < 0.2 ? 1 : 0, va: U(-0.5, 0.5) }); }
  const roofK = o.roof || 'shed', px = o.pipe ?? hw - 0.7, py = D * 0.55;
  let zr, roofTop = H + rise;
  if (roofK === 'gable') {
    // (round 9) a front gable: two slabs from the side eaves up to a ridge running back, the gable ends closed in planks
    const gr = o.pitch ?? W * 0.33, eo = hw + 0.26, ga = Math.atan2(gr, eo), GL = Math.hypot(eo, gr) + 0.06, yF = -0.3, yB = D + 0.25;
    for (const sd of [-1, 1]) {
      b.box(V(sd * eo / 2, (yF + yB) / 2, H - 0.04 + gr / 2 + 0.05), [GL, yB - yF, 0.09], { M: rotY(sd * ga), mi: 4 });
      for (let k = 0.3; k < eo; k += 0.58) b.box(V(sd * (eo - k), (yF + yB) / 2, H - 0.04 + gr * (k / eo) + 0.105), [0.05, (yB - yF) * 0.98, 0.02], { M: rotY(sd * ga), mi: 5 });
    }
    b.box(V(0, (yF + yB) / 2, H + gr + 0.1), [0.12, yB - yF + 0.02, 0.08], { mi: 5 });   // ridge board
    b.poly([V(-hw, -0.02, H - 0.02), V(hw, -0.02, H - 0.02), V(0, -0.02, H + gr - 0.02)], 0, b.u(-0.4, 0.4));
    b.poly([V(hw, D + 0.02, H - 0.02), V(-hw, D + 0.02, H - 0.02), V(0, D + 0.02, H + gr - 0.02)], 3, 0);
    for (let x = -hw + 0.24; x < hw - 0.1; x += 0.233) { const zt = H + gr * (1 - Math.abs(x) / hw) - 0.06; if (zt > H + 0.12) b.box(V(x, -0.035, (H + zt) / 2), [0.012, 0.012, zt - H], { mi: 2 }); }   // plank joints
    b.box(V(0, -0.04, H - 0.02), [W + 0.04, 0.04, 0.07], { mi: 9 });   // the eave board across the front
    if (o.vent !== false && gr > 0.75) { const vz = H + gr * 0.42; b.box(V(0, -0.03, vz), [0.34, 0.02, 0.26], { mi: 7 }); b.box(V(0, -0.045, vz), [0.42, 0.02, 0.05], { mi: 9 }); }
    zr = H + gr * (1 - Math.min(1, Math.abs(px) / eo)); roofTop = H + gr;
  } else {
    // shed roof: overhangs front and sides, slopes to the back; a few tar-paper strips and a lighter patch ('flat': almost
    // level, behind a parapet board standing up along the front)
    const rs = roofK === 'flat' ? 0.1 : rise, ov = 0.32, yF = -ov, yB = D + 0.25, zF = H + rs, zB = H - 0.05, ang = Math.atan2(zF - zB, yB - yF), L = Math.hypot(yB - yF, zF - zB);
    b.box(V(0, (yF + yB) / 2, (zF + zB) / 2 + 0.06), [W + 0.5, L, 0.09], { M: rx(-ang), mi: 4 });
    for (let x = -hw - 0.2; x < hw + 0.2; x += 0.62) b.box(V(x + 0.05, (yF + yB) / 2, (zF + zB) / 2 + 0.115), [0.06, L * 0.98, 0.02], { M: rx(-ang), mi: 5 });
    b.box(V(U(-0.6, 0.6), (yF + yB) / 2 - 0.3, (zF + zB) / 2 + 0.12 + 0.03 * Math.sin(ang)), [0.8, 0.9, 0.015], { M: rx(-ang), mi: 1 });
    // the front gable gap between the eave and the sloping roof closed by a header board
    b.box(V(0, -0.02, H + rs / 2), [W, 0.035, rs + 0.04], { mi: 2 });
    if (roofK === 'flat') { b.box(V(0, -0.36, H + 0.3), [W + 0.56, 0.06, 0.42], { mi: 0, va: U(-0.4, 0.4) }); b.box(V(0, -0.4, H + 0.52), [W + 0.62, 0.1, 0.05], { mi: 9 }); roofTop = H + 0.55; }
    zr = zF + ((zB - zF) * (py - yF)) / (yB - yF);
  }
  // stovepipe through the roof, with a cap
  const top = zr + 0.95;
  b.cyl(V(px, py, zr - 0.3), V(px, py, top), 0.075, null, { seg: 8, mi: 8, smooth: false });
  b.lathe([[0.13, top + 0.04], [0.02, top + 0.16]], { seg: 8, loc: V(px, py, 0), mi: 8, smooth: false, cap_bot: true });
  b.cyl(V(px, py, top + 0.02), V(px, py, top + 0.06), 0.03, null, { seg: 5, mi: 8 });
  // a step stone at the door
  b.box(V(dx, -0.32, 0.06), [dw + 0.1, 0.4, 0.14], { bevel: 0.02, mi: 2 });
  // ---- (round 8) facade detail in Rover's language (o.detail !== false): a plank sill under the window, a board shutter
  // hung open beside it (one hinge gone: tipped a few degrees), a rag curtain across half the glass, a lantern on a nail
  // by the door, a tin patch over a rotten board, an optional painted sign board (info.signs) and lean-to awning over the
  // door on two posts (o.awning), and the dark shade bands under the eave and the awning (info.shades). Signs and shades
  // are laid on the wall by western.addSigns(parent, info, pos, rotDeg) with the shack's own placement.
  const DR = rng(seed * 7 + 3), du = (a, c) => a + (c - a) * DR(), info = { pipe: V(px, py, top + 0.16), door: [dx - dw / 2, dx + dw / 2], H, rise, top: Math.max(roofTop, top + 0.16), roof: roofK, signs: [], shades: [] };
  const free = (x0, x1, z0, z1) => !(x1 > dx - dw / 2 - 0.12 && x0 < dx + dw / 2 + 0.12 && z0 < dh + 0.1) && (wx == null || !(x1 > wx - ww / 2 - 0.1 && x0 < wx + ww / 2 + 0.1 && z1 > wz0 - 0.15 && z0 < wz1 + 0.12)) && x0 > -hw + 0.06 && x1 < hw - 0.06 && (o.win2 == null || !(x1 > o.win2 - 0.4 && x0 < o.win2 + 0.4 && z1 > H - 1.2));
  if (o.detail !== false) {
    const SH = 10, CL = 11, LG = 12, TIN = 13;
    // the eave's shade: the wall darkest just under the roof's edge, fading down over most of a metre
    info.shades.push({ x0: -hw - 0.02, x1: hw + 0.02, z: roofK === 'gable' ? H - 0.02 : H + (roofK === 'flat' ? 0.1 : rise), h: 0.95, op: 0.46, y: -0.09 });
    if (wx != null) {
      b.box(V(wx, -0.075, wz0 - 0.085), [ww + 0.3, 0.12, 0.045], { mi: 9, bevel: 0.008 });   // sill
      info.shades.push({ x0: wx - ww / 2 - 0.1, x1: wx + ww / 2 + 0.1, z: wz0 - 0.11, h: 0.16, op: 0.3, y: -0.09 });
      // curtain: a cloth drawn across one side of the glass (in front of the pane, behind the frame boards)
      if (o.curtain !== false) { const cs = DR() < 0.5 ? -1 : 1, cw = ww * du(0.38, 0.5);
        b.poly([V(wx + cs * (ww / 2 - 0.01), -0.014, wz1 - 0.01), V(wx + cs * (ww / 2 - cw), -0.014, wz1 - 0.01), V(wx + cs * (ww / 2 - cw * 0.55), -0.014, wz0 + 0.02), V(wx + cs * (ww / 2 - 0.01), -0.014, wz0 + 0.02)][cs > 0 ? 'slice' : 'reverse'](), CL, 0); }
      // shutter(s): o.shutter 'L' | 'R' | 'both' | false; by default one side, where it fits
      const sides = o.shutter === false ? [] : o.shutter === 'both' ? [-1, 1] : o.shutter === 'L' ? [-1] : o.shutter === 'R' ? [1] : DR() < 0.8 ? [DR() < 0.5 ? -1 : 1] : [];
      for (const sd of sides) {
        const sw = ww / 2 + 0.05, cx = wx + sd * (ww / 2 + 0.1 + sw / 2), zc = (wz0 + wz1) / 2, hh = wz1 - wz0 + 0.14;
        if (!free(cx - sw / 2, cx + sw / 2, zc - hh / 2, zc + hh / 2)) continue;
        // the whole shutter turns about its centre in the wall plane: each board's centre is carried round with it
        const a = RADs(sd * du(2, 7)), tip = rotY(a), ca = Math.cos(a), sa = Math.sin(a), at = (ox, oz) => [cx + ca * ox + sa * oz, zc - sa * ox + ca * oz];
        for (let i = 0; i < 3; i++) { const [x, z] = at(-sw / 2 + (i + 0.5) * (sw / 3), 0); b.box(V(x, -0.058, z), [sw / 3 - 0.012, 0.02, hh], { M: tip, mi: SH, va: du(-0.6, 0.6) }); }
        for (const zz of [-hh / 2 + 0.09, hh / 2 - 0.09]) { const [x, z] = at(0, zz); b.box(V(x, -0.073, z), [sw - 0.03, 0.014, 0.07], { M: tip, mi: SH, va: -0.5 }); }
      }
    }
    // lantern on a nail beside the door, on the side away from the window
    if (o.lantern ?? DR() < 0.55) for (const sd of wx != null && wx > dx ? [-1, 1] : [1, -1]) {
      const lx = dx + sd * (dw / 2 + 0.24), lz = 1.72;
      if (!free(lx - 0.1, lx + 0.1, lz - 0.3, lz + 0.15)) continue;
      b.box(V(lx, -0.06, lz + 0.12), [0.03, 0.05, 0.03], { mi: 8 });                                          // nail
      b.cyl(V(lx, -0.12, lz + 0.12), V(lx, -0.12, lz + 0.02), 0.006, null, { seg: 4, mi: 8 });               // bail
      b.box(V(lx, -0.12, lz - 0.1), [0.11, 0.11, 0.16], { mi: LG });                                         // glass
      for (const [ex, ey] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) b.box(V(lx + ex * 0.055, -0.12 + ey * 0.055, lz - 0.1), [0.016, 0.016, 0.18], { mi: 8 });
      b.lathe([[0.085, lz - 0.01], [0.02, lz + 0.05], [0.0, lz + 0.055]], { seg: 4, rot: Math.PI / 4, loc: V(lx, -0.12, 0), mi: 8, smooth: false });
      b.box(V(lx, -0.12, lz - 0.2), [0.13, 0.13, 0.03], { mi: 8 });
      break;
    }
    // tin patch nailed over a rotten board (a rusty sheet, slightly askew)
    if (o.patch ?? DR() < 0.6) for (let k = 0; k < 6; k++) {
      const pwid = du(0.35, 0.55), ph = du(0.4, 0.7), cx = du(-hw + 0.3, hw - 0.3), cz = du(0.35, H - 0.6);
      if (!free(cx - pwid / 2, cx + pwid / 2, cz - ph / 2, cz + ph / 2)) continue;
      b.box(V(cx, -0.046, cz), [pwid, 0.012, ph], { M: rotY(RADs(du(-6, 6))), mi: TIN, va: du(-0.4, 0.6) }); break;
    }
    // painted sign board: o.sign = { text, x, z, w, h, bg, fg, line }
    if (o.sign) { const sg = Object.assign({ x: 0, z: H - 0.42, w: Math.min(W - 0.6, 2.2), h: 0.42, bg: '#e2d8bc', fg: '#3a2c24', line: '#6a5040', fs: 0.62, spacing: 0.1 }, o.sign);
      b.box(V(sg.x, -0.07, sg.z), [sg.w + 0.1, 0.03, sg.h + 0.1], { mi: 9, bevel: 0.01 });
      info.signs.push(Object.assign({}, sg, { p: [sg.x, -0.087, sg.z] }));
      info.shades.push({ x0: sg.x - sg.w / 2 - 0.05, x1: sg.x + sg.w / 2 + 0.05, z: sg.z - sg.h / 2 - 0.05, h: 0.22, op: 0.3, y: -0.09 }); }
    // lean-to awning over the door: o.awning = { x0, x1, d } (a plank roof on two posts, sloping from the wall to the posts)
    if (o.awning) { const A = Object.assign({ x0: dx - dw / 2 - 0.45, x1: dx + dw / 2 + 0.45, d: 1.05 }, o.awning === true ? {} : o.awning);
      const z0 = Math.min(H - 0.08, 2.35), z1 = z0 - 0.32, yF = -A.d - 0.12, ang = Math.atan2(z0 - z1, -0.04 - yF), L = Math.hypot(-0.04 - yF, z0 - z1);
      b.box(V((A.x0 + A.x1) / 2, (yF - 0.04) / 2, (z0 + z1) / 2 + 0.03), [A.x1 - A.x0 + 0.24, L, 0.05], { M: rx(ang), mi: 4 });
      for (let x = A.x0 - 0.05; x < A.x1 + 0.12; x += 0.36) b.box(V(x, (yF - 0.04) / 2, (z0 + z1) / 2 + 0.065), [0.05, L * 0.98, 0.02], { M: rx(ang), mi: 5 });
      for (const x of [A.x0, A.x1]) b.box(V(x, -A.d, (z1 - 0.06) / 2), [0.09, 0.09, z1 - 0.02], { mi: 9, va: du(-0.5, 0.5) });
      b.box(V((A.x0 + A.x1) / 2, -A.d, z1 - 0.06), [A.x1 - A.x0 + 0.14, 0.08, 0.1], { mi: 9 });
      info.shades.push({ x0: A.x0 - 0.1, x1: A.x1 + 0.1, z: z0 + 0.02, h: 1.0, op: 0.5, y: -0.09 });
      info.awning = A; }
  }
  const mats = [M(C.plank, { var: 0.09 }), M(C.light, { var: 0.08 }), M(C.dark, { var: 0.08 }), M(C.side, { var: 0.05 }), M(C.roof, { var: 0.06 }), M(C.strip, { var: 0.04 }), M(C.door, { var: 0.08 }), M(C.glass, { var: 0.0 }), M(C.iron, { var: 0.03 }), M(C.frame, { var: 0.06 }),
    M(C.paint ?? ['#5d7486', '#7f4a3c', '#5f7356', '#8a7a52'][seed % 4], { var: 0.07 }), M(C.cloth ?? ['#d9c9a2', '#b8584a', '#9fb0b4', '#e2d7c0'][(seed >> 1) % 4], { var: 0.04 }), M(C.lantern ?? '#e9d79c', { var: 0.02 }), M(C.tin ?? '#8a7d72', { var: 0.08 })];
  return [b, mats, info];
}
const RADs = (d) => (d * Math.PI) / 180;
function rotY(a) { const c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(c, 0, s, 0, 1, 0, -s, 0, c); }

// washing line between two poles at a0 and a1 ([x, y]), the line at height h; returns [mb, mats, { at(t) -> point on the line }]
export function washLine(seed, a0, a1, h = 2.15, { sag = 0.12 } = {}) {
  const b = new MB(seed);
  for (const [x, y] of [a0, a1]) b.cyl(V(x, y, -0.3), V(x, y, h + 0.12), 0.045, 0.04, { seg: 6, mi: 0, smooth: false });
  const at = (t) => V(a0[0] + (a1[0] - a0[0]) * t, a0[1] + (a1[1] - a0[1]) * t, h - sag * 4 * t * (1 - t));
  for (let i = 0; i < 12; i++) b.cyl(at(i / 12), at((i + 1) / 12), 0.008, null, { seg: 4, mi: 1, cap: false });
  return [b, [M('#6a5240', { var: 0.08 }), M('#d8d0bc', { var: 0.02 })], { at }];
}

// mud puddle: a flat irregular pool a hair above the ground, reflecting the pale sky (heightAt keeps it on the facets)
export function puddle(seed, cx, cy, r, heightAt, { color = '#8e9aa3', rim = '#5e5040' } = {}) {
  const b = new MB(seed), R = rng(seed * 13 + 5), n = 14, pts = [], rimP = [];
  for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2, k = r * (0.75 + 0.4 * R()) * (i % 2 ? 1 : 0.9), sx = 1.5; pts.push([cx + Math.cos(a) * k * sx, cy + Math.sin(a) * k * 0.6]); rimP.push([cx + Math.cos(a) * (k * sx + 0.08), cy + Math.sin(a) * (k * 0.6 + 0.06)]); }
  const z = Math.max(...pts.map(([x, y]) => heightAt(x, y))) + 0.004;
  const zr = (x, y) => Math.max(heightAt(x, y) + 0.003, z - 0.004);
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; b.poly([V(...rimP[i], zr(...rimP[i])), V(...rimP[j], zr(...rimP[j])), V(...pts[j], z), V(...pts[i], z)], 1, 0); }
  b.poly(pts.map(([x, y]) => V(x, y, z + 0.001)), 0, 0);
  return [b, [M(color, { var: 0, emit: color, ek: 0.35 }), M(rim, { var: 0.03 })]];
}

// (round 9) posts under the front of a shack on a slope: posts from below the ground (z = -h - 0.3) up to the floor (z = 0)
// along the front and a third of the way back, two cross braces, a rim joist, and treads up to the door (door: its x)
export function shackStilts(seed, { W = 3.6, D = 3.0, h = 0.6, door = -0.6 } = {}) {
  const b = new MB(seed), R = rng(seed * 5 + 1), hw = W / 2;
  for (const y of [0.1, D * 0.35]) for (const x of [-hw + 0.12, -hw / 3, hw / 3, hw - 0.12]) b.box(V(x + (R() - 0.5) * 0.06, y, -h / 2 - 0.15), [0.12, 0.12, h + 0.3], { mi: 0, bevel: 0.01, va: R() - 0.5 });
  for (const sd of [-1, 1]) { const L = Math.hypot(hw * 0.66, h), a = Math.atan2(h, hw * 0.66) * sd; b.box(V(sd * hw / 2, 0.02, -h / 2), [L, 0.05, 0.1], { mi: 1, M: rotY(a) }); }
  b.box(V(0, 0.03, -0.08), [W, 0.06, 0.14], { mi: 1 });
  const n = Math.max(1, Math.round(h / 0.22));
  for (let i = 0; i < n; i++) { const z = -h + (h * (i + 0.5)) / n, y = -0.28 * (n - i); b.box(V(door, y, z), [0.8, 0.26, 0.05], { mi: 2, va: R() - 0.5 }); }
  for (const sd of [-1, 1]) { const L = Math.hypot(0.28 * n, h); b.box(V(door + sd * 0.42, -0.14 * n, -h / 2), [0.06, L, 0.12], { mi: 1, M: rx(-Math.atan2(h, 0.28 * n)) }); }
  return [b, [M('#5e4c3c', { var: 0.08 }), M('#6a5644', { var: 0.08 }), M('#7a6450', { var: 0.09 })]];
}
