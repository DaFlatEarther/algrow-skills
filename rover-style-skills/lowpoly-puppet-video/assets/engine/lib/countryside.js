// (minute 1, part 2) props for open country at night: a lone broadleaf tree, a split-rail fence line, the road sign
// (arrow board on a post, its painted word on a separate decal so it stays crisp in an insert), an open bedroll and a
// pair of saddlebags. Blender coordinates (x right, y away from the camera, z up), built with lowpoly.js's MB.
import { THREE, canvasTex } from './core.js';
import { MB, M, V, RAD } from './lowpoly.js';

// a lone oak: a short trunk that forks into five limbs, a broad crown (wider than tall) of rounded faceted clusters:
// the outer, upper clusters in the lighter greens, the inner low ones a shade darker (the shade under the crown)
export function oakTree(seed, h = 7.5, { leaf = ['#4a6a50', '#5b7d5c', '#344c3e'], bark = '#4f4034', trunk = 1 } = {}) {   // trunk: lifts the crown (x the fork height)
  const b = new MB(seed), U = (a, c) => b.u(a, c), k = h / 7.5;
  const base = V(0, 0, -0.3), fork = V(U(-0.15, 0.15) * k, U(-0.1, 0.1) * k, 2.3 * k * trunk);
  b.cyl(base, fork, 0.4 * k, 0.28 * k, { seg: 8, mi: 0, smooth: false });
  for (const [dx, dy] of [[-0.55, 0.12], [0.5, 0.1], [0.42, -0.08], [-0.3, -0.05]]) b.cyl(V(dx * 0.6 * k, dy * k, -0.05), V(dx * 1.4 * k, dy * 1.6 * k, 0.12), 0.12 * k, 0.05 * k, { seg: 5, mi: 0, smooth: false });   // root flare
  const ends = [];
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2 + U(-0.25, 0.25) + 0.3, r = U(1.6, 2.4) * k, e = V(fork.x + Math.cos(a) * r, fork.y + Math.sin(a) * r * 0.55, fork.z + U(1.3, 2.3) * k);
    const mid = fork.clone().lerp(e, 0.5).add(V(0, 0, 0.25 * k)); b.cyl(fork, mid, 0.18 * k, 0.12 * k, { seg: 6, mi: 0, smooth: false }); b.cyl(mid, e, 0.12 * k, 0.06 * k, { seg: 6, mi: 0, smooth: false }); ends.push(e);
  }
  // crown: an ellipsoid of small clusters (3.3 m half width, 1.6 m half height) over the fork; the top ones lighter
  const clusters = [], cz = fork.z + 2.6 * k;
  for (const e of ends) clusters.push([e.x, e.y, e.z + 0.3 * k, U(0.85, 1.1) * k]);
  for (let i = 0; i < 22; i++) { const a = U(0, 6.28), d = Math.sqrt(U(0.05, 1)), x = fork.x + Math.cos(a) * d * 3.1 * k, y = fork.y + Math.sin(a) * d * 1.9 * k, z = cz + U(-0.6, 1.0) * k * (1 - 0.55 * d * d);
    clusters.push([x, y, z, U(0.7, 1.0) * k]); }
  for (const [x, y, z, r] of clusters) { const t = (z - cz) / (1.4 * k);
    b.ico(V(x, y, z), r, { scale: [1.12, 1.0, 0.86], jit: 0.14, mi: t < -0.25 ? 3 : t > 0.25 ? 2 : 1, flat_bottom: -0.5 }); }
  return [b, [M(bark, { var: 0.08 }), M(leaf[0], { var: 0.06 }), M(leaf[1], { var: 0.06 }), M(leaf[2], { var: 0.05 })]];
}

// split-rail fence along a polyline path [[x, y], ...]: posts every ~2.3 m (a few leaning), two rails per bay; gap:
// [[x0, x1, rail]] leaves a rail out where a bay lies between x0 and x1. Heights follow the ground (hAt).
export function fenceLine(seed, path, hAt, { wood = '#6b5440', post = '#5a4636', gap = [] } = {}) {
  const b = new MB(seed), U = (a, c) => b.u(a, c), posts = [];
  const seg = []; let L = 0; for (let i = 0; i + 1 < path.length; i++) { const [ax, ay] = path[i], [bx, by] = path[i + 1], l = Math.hypot(bx - ax, by - ay); seg.push([ax, ay, bx, by, L, l]); L += l; }
  const at = (s_) => { for (const [ax, ay, bx, by, l0, l] of seg) if (s_ <= l0 + l + 1e-6) { const t = (s_ - l0) / l; return [ax + (bx - ax) * t, ay + (by - ay) * t]; } const q = seg[seg.length - 1]; return [q[2], q[3]]; };
  for (let s_ = 0; s_ <= L + 1e-6; s_ += U(2.1, 2.5)) { const [x0, y0] = at(Math.min(s_, L)), x = x0, y = y0 + U(-0.05, 0.05), z = hAt(x, y), lean = b.R() < 0.15 ? U(-7, 7) : U(-2, 2), h = U(1.08, 1.22);
    const top = V(x + Math.sin(RAD(lean)) * h, y, z + Math.cos(RAD(lean)) * h); b.cyl(V(x, y, z - 0.2), top, 0.06, 0.05, { seg: 5, mi: 1, smooth: false }); posts.push([x, y, z]); }
  for (let i = 0; i + 1 < posts.length; i++) {
    const [xa, ya, za] = posts[i], [xb, yb, zb] = posts[i + 1], dx = xb - xa, dy = yb - ya, l = Math.hypot(dx, dy), ex = (dx / l) * 0.08, ey = (dy / l) * 0.08, nx = (-dy / l) * 0.04, ny = (dx / l) * 0.04;
    for (const [hz, k] of [[0.48, 0], [0.92, 1]]) {
      if (gap.some(([g0, g1, kk]) => xa >= g0 && xb <= g1 && kk === k)) continue;
      b.cyl(V(xa - ex + nx, ya - ey + ny, za + hz + U(-0.03, 0.03)), V(xb + ex + nx, yb + ey + ny, zb + hz + U(-0.03, 0.03)), 0.045, 0.04, { seg: 5, mi: 0, smooth: false });
    }
  }
  return [b, [M(wood, { var: 0.1 }), M(post, { var: 0.1 })]];
}

// the road sign: a square post and an arrow board pointing right (+x), two planks with a seam, nail heads. The painted
// word is a separate decal mesh (signText) so the insert can read it. info: { board: { x0, x1, z0, z1, y } } local.
export function signpost(seed, { H = 1.85, z0 = 1.34, bh = 0.34, x0 = -0.2, x1 = 1.02, tip = 0.17 } = {}) {
  const b = new MB(seed), y0 = -0.075, y1 = -0.03, zc = z0 + bh / 2;
  b.box(V(0, 0, H / 2 - 0.1), [0.1, 0.1, H + 0.2], { bevel: 0.012, mi: 0 });
  b.box(V(0, 0, H + 0.02), [0.13, 0.13, 0.05], { bevel: 0.01, mi: 0 });   // cap
  const plank = (za, zb, mi) => {   // an arrow-shaped slab between heights za..zb (the tip spans the full board)
    const tipAt = (z) => x1 - tip * Math.abs(z - zc) / (bh / 2);
    const f = [V(x0, y0, za), V(tipAt(za), y0, za), ...(za < zc && zb > zc ? [V(x1, y0, zc)] : []), V(tipAt(zb), y0, zb), V(x0, y0, zb)];
    const bk = f.map((p) => V(p.x, y1, p.z)).reverse();
    b.poly(f, mi); b.poly(bk, mi);
    for (let i = 0; i < f.length; i++) { const a = f[i], c = f[(i + 1) % f.length]; b.poly([a, V(a.x, y1, a.z), V(c.x, y1, c.z), c], mi); }
  };
  plank(z0, zc - 0.004, 1); plank(zc + 0.004, z0 + bh, 2);
  b.box(V((x0 + x1) / 2 - 0.05, (y0 + y1) / 2, zc), [x1 - x0 - 0.2, 0.03, 0.012], { mi: 3 });   // the seam shadow
  for (const [x, z] of [[0, zc - 0.09], [0, zc + 0.09], [x1 - 0.32, zc - 0.09], [x1 - 0.32, zc + 0.09]]) b.box(V(x, y0 - 0.003, z), [0.013, 0.006, 0.013], { mi: 3 });
  return [b, [M('#5b4331', { var: 0.08 }), M('#8a603e', { var: 0.04 }), M('#7c5536', { var: 0.04 }), M('#2c2119', { var: 0.03 })], { board: { x0, x1, z0, z1: z0 + bh, y: y0, zc } }];
}
// the painted word: cream letters with a little wear, on a transparent plane that sits 3 mm in front of the board
export function signText(text, w, h, { color = '#efe0bb', font = 'bold 150px Georgia, "Times New Roman", serif', seed = 5 } = {}) {
  const tex = canvasTex(1024, Math.round(1024 * h / w), (g, W, Hh) => {
    g.clearRect(0, 0, W, Hh); g.fillStyle = color; g.font = font; g.textAlign = 'center'; g.textBaseline = 'middle';
    const m = g.measureText(text), sc = Math.min(1, (W * 0.9) / m.width); g.save(); g.translate(W / 2, Hh / 2 + 6); g.scale(sc, 1); g.fillText(text, 0, 0); g.restore();
    g.globalCompositeOperation = 'destination-out'; let s = seed; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 220; i++) { g.globalAlpha = 0.35 + 0.5 * r(); g.beginPath(); g.ellipse(r() * W, r() * Hh, 1 + r() * 5, 1 + r() * 2.5, r() * 3, 0, 6.28); g.fill(); }
    g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
  }, { srgb: true });
  tex.anisotropy = 8;
  // lit like the board, with a little of its own light so the paint reads at night
  return new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex, transparent: true, alphaTest: 0.25, emissive: new THREE.Color(color), emissiveIntensity: 0.35, emissiveMap: tex }));
}

// an open bedroll: a ground sheet, the blanket folded back at one corner, the rolled pillow end (local +y = head end)
export function openBedroll(seed, { L = 1.85, W = 0.74, sheet = '#6e6450', blanket = '#7d3a33', stripe = '#d8c8a0' } = {}) {
  const b = new MB(seed);
  b.box(V(0, 0, 0.02), [W, L, 0.04], { bevel: 0.015, mi: 0 });
  b.box(V(0.01, -0.12, 0.055), [W - 0.06, L - 0.42, 0.05], { bevel: 0.02, mi: 1 });
  b.box(V(0.01, -0.12, 0.08), [W - 0.05, 0.06, 0.012], { mi: 2 });   // a stripe across the blanket
  b.poly([V(W / 2 - 0.03, 0.4, 0.081), V(W / 2 - 0.03, 0.62, 0.081), V(W / 2 - 0.25, 0.62, 0.081)], 2);   // folded-back corner
  b.cyl(V(-W / 2 + 0.03, L / 2 - 0.16, 0.1), V(W / 2 - 0.03, L / 2 - 0.16, 0.1), 0.11, null, { seg: 9, mi: 1, cap_mi: 2 });   // rolled pillow
  return [b, [M(sheet, { var: 0.04 }), M(blanket, { var: 0.04 }), M(stripe, { var: 0.03 })]];
}

// saddlebags: two leather pouches with flaps and buckles joined by a strap, set down on the ground (local x = along)
export function saddlebags(seed, { leather = '#6a4128', dark = '#4a2c1c', buckle = '#b89a5a' } = {}) {
  const b = new MB(seed);
  for (const [x, rot] of [[-0.24, 0], [0.24, 0]]) {
    b.box(V(x, 0, 0.17), [0.3, 0.13, 0.34], { bevel: 0.03, mi: 0 });
    b.box(V(x, -0.07, 0.27), [0.28, 0.02, 0.16], { bevel: 0.008, mi: 1 });   // flap
    b.box(V(x, -0.085, 0.2), [0.04, 0.008, 0.035], { mi: 2 });               // buckle
  }
  b.box(V(0, 0.0, 0.33), [0.24, 0.16, 0.03], { bevel: 0.008, mi: 1 });      // the strap between them
  return [b, [M(leather, { var: 0.05 }), M(dark, { var: 0.04 }), M(buckle, { var: 0.03 })]];
}
