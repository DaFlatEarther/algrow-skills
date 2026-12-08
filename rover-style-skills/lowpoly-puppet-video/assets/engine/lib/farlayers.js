// (opening v2) flat 2D far layers with more drawing in them than western.js's flatMesas / flatClouds:
//   mesaRange: buttes and mesas with a lit cap rock, a shaded cliff face (one strata line, a gully or two), a lit flank on
//     the sun side and a talus apron in its own tone; called once per depth layer with tones already mixed toward the haze.
//   puffClouds: grouped rounded puffs on a flat base, three flat tones (light top, body, slightly darker underside), no
//     inset band and no outline.
// All shapes are unlit flat polygons on a ring around the set (Blender coords: angle 90 deg = straight ahead, angles grow
// to the left), drawn in the backdrop pass like the other flat layers. Layers are stacked by moving them toward the
// centre by a few metres: at 400-800 m the depth buffer resolves about 0.1-0.4 m, so steps stay 8x above that (smaller
// steps z-fight and show as hatching).
import { THREE, rng } from './core.js';
import { MB, FLAT, V, RAD } from './lowpoly.js';

class Ring { constructor(c, r) { this.c = V(c[0], c[1], 0); this.r = r; } P(a, z, dr = 0) { return this.c.clone().add(V(Math.cos(a) * (this.r - dr), Math.sin(a) * (this.r - dr), z)); } }
// tone helper: mix a colour toward another (haze) by k
export const mixHex = (a, b, k) => '#' + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
// clip a 2D polygon [[x, y]] to y <= h (below = true) or y >= h (below = false)
function clipY(pts, h, below) {
  const inside = (p) => (below ? p[1] <= h : p[1] >= h), out = [];
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i], b = pts[(i + 1) % pts.length], ia = inside(a), ib = inside(b);
    if (ia) out.push(a);
    if (ia !== ib) { const t = (h - a[1]) / (b[1] - a[1]); out.push([a[0] + (b[0] - a[0]) * t, h]); }
  }
  return out;
}

// list: [aDeg, widthDeg, height, opts?]; tones: { top, face, flank, talus, strata }; sunAz: degrees (lit flank faces it)
export function mesaRange(seed, centre, radius, list, baseZ, tones, { sunAz = 100 } = {}) {
  const R = rng(seed * 31 + 7), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed);
  const mi = { face: 0, top: 1, flank: 2, talus: 3, strata: 4 };
  list.forEach(([ad, wd, h, o = {}], k) => {
    const a = RAD(ad), w = RAD(wd) * radius, dr = k * 10, sd = ad > sunAz ? 1 : -1;   // sd: +1 = lit flank on the right (mesa left of the sun)
    const top = baseZ + h, sh = baseZ + h * (o.shoulder ?? U(0.36, 0.48)), bat = w * 0.035, tal = w * U(0.24, 0.36), cap = h * (o.cap ?? U(0.07, 0.1));
    const P = (u, z, d = 0) => ring.P(a - u / radius, z, dr + d);
    const L = -w / 2, Rt = w / 2, z35 = baseZ + (sh - baseZ) * 0.32;
    // silhouette (face tone): talus feet, shoulders, a slightly battered cliff, flat top with rounded lips
    const sil = [[L - bat - tal, baseZ - 40], [L - bat - tal, baseZ], [L - bat - tal * 0.45, z35], [L - bat, sh], [L - bat * 0.3, top - cap * 0.6], [L + bat * 0.6, top],
      [Rt - bat * 0.6, top], [Rt + bat * 0.3, top - cap * 0.6], [Rt + bat, sh], [Rt + bat + tal * 0.45, z35], [Rt + bat + tal, baseZ], [Rt + bat + tal, baseZ - 40]];
    b.poly(sil.map(([u, z]) => P(u, z)), mi.face, 0);
    (b.backdrop ||= { name: `mesas r${radius}`, edges: [] }).edges.push(...[['left', L - bat - tal], ['right', Rt + bat + tal]].map(([side, u]) => ({ side, pts: [P(u, baseZ - 40), P(u, baseZ)].map((q) => [q.x, q.y, q.z]) })));   // (round 10) BACKDROP EDGE check: the cut below the foot
    // talus apron: everything below a scalloped line at the shoulder (scree fans under the gullies)
    const n = 9, edge = [];
    for (let i = 0; i <= n; i++) { const t = i / n, u = L - bat + (Rt - L + 2 * bat) * t; edge.push([u, sh + (i % 2 ? -1 : 1) * h * 0.035 + (i === 0 || i === n ? 0 : h * U(-0.02, 0.02))]); }
    b.poly([[L - bat - tal, baseZ - 40], [L - bat - tal, baseZ], [L - bat - tal * 0.45, z35], ...edge, [Rt + bat + tal * 0.45, z35], [Rt + bat + tal, baseZ], [Rt + bat + tal, baseZ - 40]].map(([u, z]) => P(u, z, 2)), mi.talus, 0);
    // lit flank: a slanted strip of the cliff on the sun side, and the sunny side of the talus
    const fl = w * U(0.14, 0.22), e0 = sd > 0 ? Rt : L, s = sd;
    const flank = [[e0 + s * bat * 0.3, top - cap * 0.6], [e0 + s * bat, sh], [e0 - s * fl * 0.7, sh - h * 0.02], [e0 - s * fl, top - cap]];
    b.poly((s > 0 ? flank : flank.reverse()).map(([u, z]) => P(u, z, 4)), mi.flank, 0);
    const tl = [[e0 + s * bat, sh], [e0 + s * (bat + tal * 0.45), z35], [e0 + s * (bat + tal), baseZ], [e0 - s * fl * 0.4, baseZ], [e0 - s * fl * 0.2, sh - h * 0.04]];
    b.poly((s > 0 ? tl : tl.reverse()).map(([u, z]) => P(u, z, 4)), mi.flank, 0);
    // cap rock: the lit top band
    b.poly([[L - bat * 0.3, top - cap * 0.6], [L + bat * 0.6, top], [Rt - bat * 0.6, top], [Rt + bat * 0.3, top - cap * 0.6], [Rt + bat * 0.15, top - cap], [L - bat * 0.15, top - cap]].map(([u, z]) => P(u, z, 7)), mi.top, 0);
    // one strata line and one or two gullies (thin wedges) in the shaded face
    const zs = baseZ + h * U(0.62, 0.72), th = h * 0.025;
    b.poly([[L - bat * 0.6, zs], [Rt + bat * 0.6, zs], [Rt + bat * 0.6, zs + th], [L - bat * 0.6, zs + th]].map(([u, z]) => P(u, z, 5.5)), mi.strata, 0);
    for (let g = 0; g < (w > 60 ? 2 : 1); g++) { const gu = L + w * U(0.25, 0.75), gw = w * U(0.015, 0.03);
      b.poly([[gu - gw, top - cap * 1.2], [gu + gw, top - cap * 1.2], [gu + gw * 0.3, sh + h * 0.02], [gu - gw * 0.3, sh + h * 0.02]].map(([u, z]) => P(u, z, 5.5)), mi.strata, 0); }
  });
  return [b, [FLAT(tones.face), FLAT(tones.top), FLAT(tones.flank), FLAT(tones.talus), FLAT(tones.strata)]];
}

// list: [aDeg, z (base height), width]; tones: { top, body, under }
export function puffClouds(seed, centre, radius, list, tones) {
  const R = rng(seed * 7 + 1), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed);
  list.forEach(([ad, z, w], k) => {
    const d0 = k * 14, a = RAD(ad), nC = 4 + Math.floor(R() * 3), puffs = [];
    for (let i = 0; i < nC; i++) { const t = (i + 0.5) / nC, r = w * (0.11 + 0.15 * Math.sin(Math.PI * t)) * U(0.85, 1.15); puffs.push([(t - 0.5) * w * 0.8 + U(-0.03, 0.03) * w, r * U(0.45, 0.65), r]); }
    // silhouette: union of the puffs (rays from the base centre), flat base
    const outline = [], N = 96;
    for (let i = 0; i < N; i++) {
      const th = (i / N) * Math.PI * 2, d = [Math.cos(th), Math.sin(th)]; let best = 0;
      for (const [cx, cy, r] of puffs) { const ox = -cx, oy = -cy, bq = ox * d[0] + oy * d[1], cq = ox * ox + oy * oy - r * r, disc = bq * bq - cq; if (disc >= 0) best = Math.max(best, -bq + Math.sqrt(disc)); }
      outline.push([d[0] * best, Math.max(0, d[1] * best)]);
    }
    const clean = outline.filter((p, i) => { const q = outline[(i + 1) % N]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-3; });
    const Hm = Math.max(...clean.map((p) => p[1])), P = ([x, y], dr) => ring.P(a - x / radius, z + y, d0 + dr);
    b.poly(clean.map((p) => P(p, 0)), 0, 0);
    // underside: the silhouette below a line a quarter of the way up
    const under = clipY(clean, Hm * 0.26, true); if (under.length > 2) b.poly(under.map((p) => P(p, 4)), 2, 0);
    // light tops: each puff's upper cap (a slightly smaller circle nudged up and left, so it stays inside the silhouette)
    for (const [cx, cy, r] of puffs) {
      const c = [cx - 0.05 * r, cy + 0.12 * r], rr = r * 0.86, circ = Array.from({ length: 28 }, (_, j) => { const an = (j / 28) * Math.PI * 2; return [c[0] + Math.cos(an) * rr, c[1] + Math.sin(an) * rr]; });
      const capP = clipY(circ, Math.max(Hm * 0.52, c[1] - rr * 0.2), false); if (capP.length > 2) b.poly(capP.map((p) => P(p, 8)), 1, 0);
    }
  });
  return [b, [FLAT(tones.body), FLAT(tones.top), FLAT(tones.under)]];
}

// (minute 1, part 2) farmland on rolling hills, flat: a hill silhouette whose face is a patchwork of fields in a few
// night tones, dark hedgerows along the field edges (bumps of trees here and there), and farm silhouettes on the crest:
// [aDeg, kind ('house' | 'barn' | 'mill'), scale]. tones: { hill, fields: [...], hedge, roof, wall, window }.
// step: depth spacing of the stacked pieces in metres (fields 1, hedges 2, farms 3, sails 4 steps toward the centre): keep it
// 8x above the depth resolution at that radius (about 1 at 330 m, 3 at 700 m, 10 at 1500 m)
export function farmHills(seed, centre, radius, a0, a1, baseZ, hMin, hMax, tones, { farms = [], rows = 3, cell = [3, 7], step = 1, dips = [] } = {}) {
  const R = rng(seed * 13 + 5), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed), ph = U(0, 6.28), ph2 = U(0, 6.28);
  // dips: [[aDeg, halfWidthDeg, k]] pull the crest down toward a low line (by k at the centre): a valley the far layers show through
  const top0 = (ad) => baseZ + hMin + (hMax - hMin) * (0.5 + 0.32 * Math.sin(ad * 0.085 + ph) + 0.18 * Math.sin(ad * 0.21 + ph2));
  const top = (ad) => { let z = top0(ad); for (const [ac, w, k] of dips) { const f = k * Math.exp(-(((ad - ac) / w) ** 2)); z = z * (1 - f) + (baseZ + hMin * 0.35) * f; } return z; };
  const P = (ad, z, dr = 0) => ring.P(RAD(ad), z, dr * step), N = Math.ceil((a1 - a0) * 2);
  // the hill face as narrow upright quads (a single polygon over a long arc of the ring is not planar and triangulates badly)
  for (let i = 0; i < N; i++) { const a = a1 - ((a1 - a0) * i) / N, c = a1 - ((a1 - a0) * (i + 1)) / N; b.poly([P(a, baseZ - 40), P(a, top(a)), P(c, top(c)), P(c, baseZ - 40)], 0, 0); }
  // fields: columns of cells between hedgerow lines; each row is a band of the hill face
  const fr = (ad, k) => baseZ + (top(ad) - baseZ) * (k / rows) * (0.92 + 0.08 * Math.sin(ad * 0.4 + k));
  for (let ad = a1; ad > a0;) {
    const w = U(cell[0], cell[1]), aR = Math.max(a0, ad - w);
    for (let k = 0; k < rows; k++) {
      if (R() < 0.25) continue;   // some cells keep the hill tone
      const q = [], n = Math.max(2, Math.ceil((ad - aR) * 2));
      for (let i = 0; i <= n; i++) { const a = ad - ((ad - aR) * i) / n; q.push(P(a, fr(a, k + 1) - (k === rows - 1 ? 0.15 : 0.08), 1)); }
      for (let i = n; i >= 0; i--) { const a = ad - ((ad - aR) * i) / n; q.push(P(a, fr(a, k) + 0.08, 1)); }
      b.poly(q, 1 + Math.floor(R() * tones.fields.length), 0);
    }
    // hedgerow on the cell's right edge, from the base to the crest, with a few tree bumps
    // (sizes in metres scaled with the radius so every row reads the same: a hedge ~0.1 deg wide, trees ~0.4-0.8 deg)
    const dpm = 180 / (Math.PI * radius), hw = (0.5 + R() * 0.4) * 0.0009 * radius * dpm, lift = 0.0012 * radius;
    b.poly([P(aR + hw, baseZ - 2, 2), P(aR + hw, top(aR) + lift, 2), P(aR - hw, top(aR) + lift, 2), P(aR - hw, baseZ - 2, 2)], 1 + tones.fields.length, 0);
    if (R() < 0.6) { const c = top(aR), r = U(0.0035, 0.007) * radius; b.poly(Array.from({ length: 12 }, (_, j) => { const t = (Math.PI * j) / 11; return P(aR + Math.cos(t) * r * dpm, c + Math.sin(t) * r * 0.9, 2); }), 1 + tones.fields.length, 0); }
    ad = aR;
  }
  for (let k = 1; k < rows; k++) for (let i = 0; i < N; i++) { const a = a1 - ((a1 - a0) * i) / N, c = a1 - ((a1 - a0) * (i + 1)) / N;   // hedgerows along the field rows
    const hh = 0.0009 * radius; b.poly([P(a, fr(a, k) + hh, 2), P(c, fr(c, k) + hh, 2), P(c, fr(c, k) - hh, 2), P(a, fr(a, k) - hh, 2)], 1 + tones.fields.length, 0); }
  // farm silhouettes on the crest
  const mH = 2 + tones.fields.length, mR = mH + 1, mW = mH + 2;
  for (const [ad, kind, s = 1] of farms) {
    const z = top(ad) - 0.6, u = (du) => ad - (du / (radius * Math.PI / 180));   // du metres to the right
    const quad = (x0, x1, z0, z1, mi, d = 3) => b.poly([P(u(x0), z0, d), P(u(x1), z0, d), P(u(x1), z1, d), P(u(x0), z1, d)], mi, 0);
    if (kind === 'house') { quad(-4 * s, 4 * s, z, z + 4.5 * s, mH); b.poly([P(u(-4.6 * s), z + 4.4 * s, 3), P(u(4.6 * s), z + 4.4 * s, 3), P(u(0), z + 7.4 * s, 3)], mR, 0); quad(1.6 * s, 2.6 * s, z + 1.6 * s, z + 2.9 * s, mW, 4); quad(4.8 * s, 6.2 * s, z, z + 2.8 * s, mH); }
    if (kind === 'barn') { quad(-5.5 * s, 5.5 * s, z, z + 5 * s, mH); b.poly([P(u(-6 * s), z + 5 * s, 3), P(u(6 * s), z + 5 * s, 3), P(u(4 * s), z + 8 * s, 3), P(u(0), z + 9.4 * s, 3), P(u(-4 * s), z + 8 * s, 3)], mR, 0); }
    if (kind === 'mill') { b.poly([P(u(-1.3 * s), z, 3), P(u(1.3 * s), z, 3), P(u(0.35 * s), z + 11 * s, 3), P(u(-0.35 * s), z + 11 * s, 3)], mH, 0);
      for (let j = 0; j < 12; j++) { const t = (j / 12) * Math.PI * 2, c = [0, z + 11.3 * s], r0 = 0.5 * s, r1 = 3.4 * s, dw = 0.09;
        b.poly([P(u(c[0] + Math.cos(t - dw) * r0), c[1] + Math.sin(t - dw) * r0, 4), P(u(c[0] + Math.cos(t - dw * 0.4) * r1), c[1] + Math.sin(t - dw * 0.4) * r1, 4), P(u(c[0] + Math.cos(t + dw * 0.4) * r1), c[1] + Math.sin(t + dw * 0.4) * r1, 4), P(u(c[0] + Math.cos(t + dw) * r0), c[1] + Math.sin(t + dw) * r0, 4)], mR, 0); } }
  }
  b.backdrop = { name: `hills r${radius}`, edges: [['right', a0], ['left', a1]].map(([side, ad]) => ({ side, pts: [P(ad, baseZ - 40), P(ad, top(ad))].map((q) => [q.x, q.y, q.z]) })) };   // (round 10) BACKDROP EDGE check
  return [b, [FLAT(tones.hill), ...tones.fields.map((c) => FLAT(c)), FLAT(tones.hedge), FLAT(tones.wall), FLAT(tones.roof), FLAT(tones.window)]];
}

// a far town on the horizon: low dark roofs and chimneys with a scatter of small warm windows (its glow is a hazeBand)
export function townSkyline(seed, centre, radius, a0, a1, baseZ, tones, { step = 1, scale = 1 } = {}) {
  const R = rng(seed * 17 + 3), U = (a, c) => a + (c - a) * R(), ring = new Ring(centre, radius), b = new MB(seed), P = (ad, z, dr = 0) => ring.P(RAD(ad), z, dr * step), dpm = 180 / (Math.PI * radius);
  let aEnd = a1;   // (round 10) the skyline's right end, for the BACKDROP EDGE check
  for (let ad = a1; ad > a0;) {
    const w = U(8, 22) * dpm * scale, h = U(5, 16) * scale * (1 - 0.6 * Math.abs((ad - (a0 + a1) / 2) / ((a1 - a0) / 2))), aR = ad - w;
    b.poly([P(ad, baseZ - 20), P(ad, baseZ + h), P(aR, baseZ + h), P(aR, baseZ - 20)], 0, 0);
    if (R() < 0.35) { const cx = ad - w * U(0.2, 0.8), ch = U(5, 12) * scale, cw = 0.9 * dpm * scale; b.poly([P(cx + cw, baseZ + h), P(cx + cw, baseZ + h + ch), P(cx - cw, baseZ + h + ch), P(cx - cw, baseZ + h)], 0, 0); }
    for (let i = 0; i < 4; i++) if (R() < 0.6) { const wx = ad - w * U(0.15, 0.85), wz = baseZ + h * U(0.25, 0.8), s = U(0.9, 1.6) * dpm * scale; b.poly([P(wx + s, wz, 2), P(wx + s, wz + 1.6 * scale, 2), P(wx - s, wz + 1.6 * scale, 2), P(wx - s, wz, 2)], 1, 0); }
    aEnd = aR; ad = aR - U(0, 3) * dpm * scale;
  }
  b.backdrop = { name: `skyline r${radius}`, edges: [['left', a1], ['right', aEnd]].map(([side, ad]) => ({ side, pts: [P(ad, baseZ - 20), P(ad, baseZ)].map((q) => [q.x, q.y, q.z]) })) };   // the cut below the street line at both ends
  return [b, [FLAT(tones.body), FLAT(tones.window)]];
}

// a soft glow on the horizon (a town's lights on the sky): a ring strip whose alpha fades up AND to both sides (cosine),
// so it has no hard ends like hazeBand. Blender ring angles in degrees (centre ac, half width w), heights z0..z1 in metres.
export function glowBand(parent, { centre = [0, 0], radius, ac, w, z0, z1, color = '#f0a878', alpha = 0.5, order = 1 }) {
  const c = new THREE.Color(color), n = Math.max(8, Math.ceil(w * 2)), pos = [], uv = [], idx = [];
  for (let i = 0; i <= n; i++) { const a = RAD(ac + w - (2 * w * i) / n), x = centre[0] + Math.cos(a) * radius, y = centre[1] + Math.sin(a) * radius; pos.push(x, z0, -y, x, z1, -y); uv.push(i / n, 0, i / n, 1); }
  for (let i = 0; i < n; i++) { const k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
  const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide, uniforms: { c: { value: c }, a: { value: alpha } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: 'uniform vec3 c; uniform float a; varying vec2 vUv; void main(){ float h = pow(max(0.0, cos((vUv.x - 0.5) * 3.14159)), 1.6); float v = pow(max(0.0, 1.0 - vUv.y), 2.2); gl_FragColor = vec4(c, a * h * v); }' });
  const me = new THREE.Mesh(g, m); me.renderOrder = order; parent.add(me); return me;
}
