// (round 9, helper C) FLOORS AS DESIGN: floorboards whose seams run toward the camera (deliberate perspective lines that
// lead into the room), tile floors with a border band, and rugs as crisp flat textures (border bands, a medallion, corner
// pieces, small motifs, fringes) placed to lead the eye to the characters.
// Coordinates: Blender (x right, y away from the camera, z up).
//
//   boardFloor(seed, { x0, x1, y0, y1, w, tones, seam, len, nails, edge })  -> [mb, mats]
//       boards along y, w wide; each board takes one of `tones` in a fixed rhythm (not noise: 3-4 tones repeat with a
//       skip, so the lines read as planks), staggered butt joints with two nail dots, a dark seam between boards
//   tileFloor(seed, { x0, x1, y0, y1, s, a, b, border: { from, w, color, line }, ox, oy })  -> [mb, mats]
//       a checkerboard of s-metre tiles in two tones; `border` lays a band of the third colour (plus a thin line) along the
//       back wall from y = from, like a lobby floor's frame
//   rugTex(kind, colors)  kind 'persian' | 'runner' | 'oval' | 'navajo' | 'plain'
//   rugMesh(parent, { at: [x, y], w, d, rot, kind, colors, z })  -> mesh lying on the floor (MeshLambert, receives shadows,
//       alpha-tested fringe); colors = { field, border, band, motif, light, fringe }
import { THREE, rng, canvasTex } from './core.js';
import { MB, M, V } from './lowpoly.js';

export function boardFloor(seed, { x0, x1, y0, y1, w = 0.2, tones = ['#8a6446', '#7e5a3e', '#946c4c', '#83603f'], seam = '#3a2818', len = [1.4, 3.2], nails = true, rhythm = null } = {}) {
  const b = new MB(seed), R = rng(seed * 7 + 1), gap = 0.014, nT = tones.length, rh = rhythm || [0, 1, 2, 1, 3, 0, 2, 3];
  b.poly([V(x0, y0, -0.004), V(x1, y0, -0.004), V(x1, y1, -0.004), V(x0, y1, -0.004)], nT, 0);   // the dark sub-floor seen in the seams
  let col = 0;
  for (let x = x0; x < x1 - 1e-6; x += w, col++) {
    let y = y0 - R() * len[1], k = 0;
    while (y < y1) { const L = len[0] + (len[1] - len[0]) * R(), ya = Math.max(y, y0), yb = Math.min(y + L - gap, y1);
      const ti = rh[(col + k * 3) % rh.length] % nT, xa = x + gap / 2, xb = Math.min(x + w, x1) - gap / 2;
      if (yb - ya > 0.05) { b.poly([V(xa, ya, 0), V(xb, ya, 0), V(xb, yb, 0), V(xa, yb, 0)], ti, (R() - 0.5) * 0.4);
        if (nails && yb - ya > 0.3) for (const yy of [ya + 0.05, yb - 0.05]) for (const xx of [xa + 0.04, xb - 0.04]) b.poly([V(xx - 0.008, yy - 0.008, 0.001), V(xx + 0.008, yy - 0.008, 0.001), V(xx + 0.008, yy + 0.008, 0.001), V(xx - 0.008, yy + 0.008, 0.001)], nT + 1, 0); }
      y += L; k++; }
  }
  return [b, [...tones.map((c) => M(c, { var: 0.03 })), M(seam, { var: 0 }), M('#3a2c22', { var: 0 })]];
}

export function tileFloor(seed, { x0, x1, y0, y1, s = 0.5, a = '#e2d6bc', b: bc = '#a8a088', border = null, ox = 0, oy = 0 } = {}) {
  const b = new MB(seed), R = rng(seed * 5 + 3), yB = border ? border.from : y1;
  b.poly([V(x0, y0, -0.003), V(x1, y0, -0.003), V(x1, y1, -0.003), V(x0, y1, -0.003)], 3, 0);   // grout
  const g = 0.008;
  for (let x = x0 - ((x0 - ox) % s + s) % s; x < x1 - 1e-6; x += s) for (let y = y0 - ((y0 - oy) % s + s) % s; y < yB - 1e-6; y += s) {
    const xa = Math.max(x, x0) + g / 2, xb = Math.min(x + s, x1) - g / 2, ya = Math.max(y, y0) + g / 2, yb = Math.min(y + s, yB) - g / 2; if (xb - xa < 0.01 || yb - ya < 0.01) continue;
    const k = (Math.round((x - ox) / s) + Math.round((y - oy) / s)) & 1;
    b.poly([V(xa, ya, 0), V(xb, ya, 0), V(xb, yb, 0), V(xa, yb, 0)], k, (R() - 0.5) * 0.3);
  }
  if (border) { const bw = border.w ?? 0.4; b.poly([V(x0, yB + g, 0), V(x1, yB + g, 0), V(x1, y1, 0), V(x0, y1, 0)], 2, 0);
    if (border.line) b.poly([V(x0, yB + 0.06, 0.001), V(x1, yB + 0.06, 0.001), V(x1, yB + 0.06 + 0.03, 0.001), V(x0, yB + 0.06 + 0.03, 0.001)], 4, 0); }
  return [b, [M(a, { var: 0.03 }), M(bc, { var: 0.03 }), M(border ? border.color : '#6a3a2a', { var: 0.02 }), M('#6a6050', { var: 0 }), M(border && border.line ? border.line : '#c99a45', { var: 0 })]];
}

// ------------------------------------------------------------------ rugs
const RC = new Map();
export function rugTex(kind = 'persian', c = {}) {
  const C = Object.assign({ field: '#8a2e2c', border: '#3a2a3e', band: '#c99a48', motif: '#2f4f5a', light: '#e6d6b0', fringe: '#e8dcc0' }, c);
  const key = kind + JSON.stringify(C); if (RC.has(key)) return RC.get(key);
  const W = kind === 'runner' ? 384 : 768, H = kind === 'runner' ? 1024 : 512;
  const t = canvasTex(W, H, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    const fr = kind === 'oval' ? 0 : 20;   // fringe depth (px) at the two short ends
    const isLong = kind === 'runner';
    const rect = (x, y, ww, hh, col) => { g.fillStyle = col; g.fillRect(x, y, ww, hh); };
    if (kind === 'oval') {
      const ring = (k, col) => { g.fillStyle = col; g.beginPath(); g.ellipse(w / 2, h / 2, w / 2 - k, h / 2 - k * (h / w), 0, 0, 6.29); g.fill(); };
      ring(2, C.border); ring(22, C.band); ring(34, C.field); ring(110, C.border); ring(122, C.field);
      g.fillStyle = C.band; for (let i = 0; i < 28; i++) { const a = (i / 28) * 6.283; g.beginPath(); g.arc(w / 2 + Math.cos(a) * (w / 2 - 70), h / 2 + Math.sin(a) * (h / 2 - 70 * h / w), 7, 0, 6.29); g.fill(); }
      g.fillStyle = C.motif; g.beginPath(); g.moveTo(w / 2, h / 2 - 70); g.lineTo(w / 2 + 120, h / 2); g.lineTo(w / 2, h / 2 + 70); g.lineTo(w / 2 - 120, h / 2); g.closePath(); g.fill();
      g.fillStyle = C.light; g.beginPath(); g.moveTo(w / 2, h / 2 - 30); g.lineTo(w / 2 + 50, h / 2); g.lineTo(w / 2, h / 2 + 30); g.lineTo(w / 2 - 50, h / 2); g.closePath(); g.fill();
      return;
    }
    // fringe: thin cream tassels at the two short ends (left / right for a wide rug, top / bottom for a runner)
    g.fillStyle = C.fringe;
    if (isLong) { for (let x = 6; x < w - 4; x += 9) { g.fillRect(x, 0, 4, fr); g.fillRect(x, h - fr, 4, fr); } }
    else { for (let y = 6; y < h - 4; y += 9) { g.fillRect(0, y, fr, 4); g.fillRect(w - fr, y, fr, 4); } }
    const X0 = isLong ? 0 : fr, Y0 = isLong ? fr : 0, X1 = isLong ? w : w - fr, Y1 = isLong ? h - fr : h, RW = X1 - X0, RH = Y1 - Y0;
    rect(X0, Y0, RW, RH, C.border);
    const inset = (k, col) => rect(X0 + k, Y0 + k, RW - 2 * k, RH - 2 * k, col);
    if (kind === 'navajo') {
      inset(14, C.band); inset(24, C.field);
      // stepped diamonds along the middle and zigzag bands at the ends
      const cy = Y0 + RH / 2, n = 3; for (let i = 0; i < n; i++) { const cx = X0 + RW * (i + 0.5) / n, s = Math.min(RH * 0.32, RW / n * 0.38);
        for (const [k, col] of [[1, C.border], [0.72, C.band], [0.44, C.light], [0.2, C.motif]]) { g.fillStyle = col; g.beginPath(); for (let j = 0; j <= 8; j++) { const a = (j / 8) * 6.283, st = Math.round(Math.cos(a) * 4) / 4, sy = Math.round(Math.sin(a) * 4) / 4; (j ? g.lineTo : g.moveTo).call(g, cx + st * s * k, cy + sy * s * k * 0.9); } g.closePath(); g.fill(); } }
      g.fillStyle = C.light; for (const y of [Y0 + 40, Y1 - 52]) for (let x = X0 + 30; x < X1 - 30; x += 36) { g.beginPath(); g.moveTo(x, y + 12); g.lineTo(x + 18, y); g.lineTo(x + 36, y + 12); g.lineTo(x + 18, y + 6); g.closePath(); g.fill(); }
      return;
    }
    if (kind === 'plain') { inset(16, C.band); inset(26, C.field); return; }
    // persian / runner: an outer guard, the main border with small lozenges, an inner guard, the field with a medallion
    inset(8, C.band); inset(14, C.border);
    const bw = isLong ? 46 : 54;
    g.fillStyle = C.light; const lz = (x, y, s) => { g.beginPath(); g.moveTo(x, y - s); g.lineTo(x + s, y); g.lineTo(x, y + s); g.lineTo(x - s, y); g.closePath(); g.fill(); };
    for (let x = X0 + 40; x < X1 - 30; x += 34) { lz(x, Y0 + 14 + bw / 2, 9); lz(x, Y1 - 14 - bw / 2, 9); }
    for (let y = Y0 + 40; y < Y1 - 30; y += 34) { lz(X0 + 14 + bw / 2, y, 9); lz(X1 - 14 - bw / 2, y, 9); }
    inset(14 + bw, C.band); inset(20 + bw, C.field);
    const fx0 = X0 + 20 + bw, fy0 = Y0 + 20 + bw, fw = RW - 2 * (20 + bw), fh = RH - 2 * (20 + bw);
    // corner pieces
    g.fillStyle = C.motif; for (const [x, y, sx, sy] of [[fx0, fy0, 1, 1], [fx0 + fw, fy0, -1, 1], [fx0, fy0 + fh, 1, -1], [fx0 + fw, fy0 + fh, -1, -1]]) { g.beginPath(); g.moveTo(x, y); g.lineTo(x + sx * fw * 0.18, y); g.lineTo(x, y + sy * fh * 0.3); g.closePath(); g.fill(); }
    const med = (cx, cy, sx, sy) => { for (const [k, col] of [[1, C.motif], [0.78, C.band], [0.58, C.border], [0.34, C.light], [0.14, C.motif]]) { g.fillStyle = col; g.beginPath(); for (let j = 0; j < 16; j++) { const a = (j / 16) * 6.283, q = j % 2 ? 0.8 : 1; (j ? g.lineTo : g.moveTo).call(g, cx + Math.cos(a) * sx * k * q, cy + Math.sin(a) * sy * k * q); } g.closePath(); g.fill(); }
      g.fillStyle = C.motif; g.fillRect(cx - sx * 1.25, cy - 3, sx * 2.5, 6); g.fillRect(cx - 3, cy - sy * 1.25, 6, sy * 2.5); };
    if (isLong) { const n = Math.max(2, Math.round(fh / fw / 1.1)); for (let i = 0; i < n; i++) med(fx0 + fw / 2, fy0 + fh * (i + 0.5) / n, fw * 0.36, fh / n * 0.34); }
    else med(fx0 + fw / 2, fy0 + fh / 2, fw * 0.22, fh * 0.36);
  });
  t.anisotropy = 16; RC.set(key, t); return t;
}
export function rugMesh(parent, { at, w, d, rot = 0, kind = 'persian', colors = {}, z = 0.006 }) {
  const tex = rugTex(kind, colors), m = new THREE.MeshLambertMaterial({ map: tex, transparent: false, alphaTest: 0.5, side: THREE.DoubleSide });
  const long = kind === 'runner';
  const me = new THREE.Mesh(new THREE.PlaneGeometry(long ? w : w, long ? d : d), m);
  // the texture's long axis: a runner's texture is tall (its length runs along the plane's height = Blender y)
  me.rotation.set(-Math.PI / 2, 0, (rot * Math.PI) / 180); me.position.set(at[0], z, -at[1]); me.receiveShadow = true; me.castShadow = false; me.renderOrder = 1; parent.add(me); return me;
}
