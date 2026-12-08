// Designed flat 2D mountain ranges for set backdrops (the "far layer" of the hybrid look).
//
// A range is first DESIGNED as plain data (designRange): peaks with asymmetric flanks built from shoulders, cliff
// steps and sub-summits; ridge lines falling from every summit and spur, gully lines from every notch; the faces
// between them face left or right (so one side is lit and the other shaded, split by an irregular ridge); a snow
// cap whose lower edge is jagged, runs down the ridges and gullies in tongues, with a few rock ribs showing through.
// It is then PAINTED flat with Canvas2D (paintRange: one clean tone per face, no gradients except the haze band at
// the base), so the same design can go on any 2D canvas, and finally MAPPED on a cylinder segment round the set
// (mountainRing) or on a flat plane (mountainCard). Ranges on rings of different radii slide past each other under
// a camera move, like the kit's flat pine lines. Units are metres: s along the range, v above the range base.
//
//   import { mountainRing, rangePalette, hazeBand } from './lib/mountains.js';
//   const pal = rangePalette({ rock: '#8d97b3', shadow: '#66739a', sky: '#dde3ea', depth: 0.2 });
//   mountainRing(bg, { seed: 3, radius: 700, a0: 15, a1: 165, baseY: -25, height: [95, 175], count: 7,
//                      snowLine: 0.5, sun: -1, palette: pal, order: 2 });
//
// Angles follow the kit's rings (lowpoly.js Ring): degrees in the ground plane, 90 = straight ahead of a camera
// looking down three's -z, smaller angles to the right. `centre` is [x, z] in three.js coordinates.
import { THREE, rng, canvasTex } from './core.js';

// ------------------------------------------------------------------ colour helpers (sRGB hex, mixed in sRGB)
const hx = (c) => { const n = parseInt(c.replace('#', ''), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const hex = (a) => '#' + a.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
export const mix = (a, b, t) => { const A = hx(a), B = hx(b); return hex(A.map((v, i) => v + (B[i] - v) * t)); };
export const scaleHex = (a, k) => hex(hx(a).map((v) => v * k));
const rgba = (c, a) => { const [r, g, b] = hx(c); return `rgba(${r},${g},${b},${a.toFixed(3)})`; };

// Palette for one range. depth 0 = nearest range (full contrast), toward 1 = melted into the sky colour.
export function rangePalette({ rock = '#8a95b2', shadow = '#647197', snow = '#eef1f6', snowShadow = '#c3cee2', sky = '#dfe4ea', haze = null, depth = 0 } = {}) {
  const f = (c) => mix(c, sky, depth);
  return { lit: f(rock), shade: f(shadow), snow: f(snow), snowShade: f(snowShadow), haze: haze || sky };
}

// ------------------------------------------------------------------ design
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
// one flank of a peak, from the summit outward: list of [dx (fraction of the flank width), dv (fraction of h)]
function flankSegs(R) {
  const U = (a, b) => a + (b - a) * R(), segs = [];
  if (R() < 0.3) segs.push([U(0.03, 0.08), U(0.01, 0.05)]);                                   // short summit crest
  segs.push([U(0.08, 0.15), U(0.16, 0.3)]);                                                    // summit pyramid
  const nf = 1 + Math.floor(R() * 2.4);
  for (let i = 0; i < nf; i++) {
    const r = R();
    if (r < 0.42) { segs.push([U(0.05, 0.1), U(0.07, 0.15)]); segs.push([U(0.04, 0.08), -U(0.025, 0.07)]); }  // notch + sub-summit
    else if (r < 0.72) segs.push([U(0.08, 0.16), U(0.01, 0.05)]);                              // shoulder
    else segs.push([U(0.04, 0.09), U(0.1, 0.18)]);                                              // cliff step
  }
  let sx = segs.reduce((s, q) => s + q[0], 0), sv = segs.reduce((s, q) => s + q[1], 0);
  if (sx > 0.62) { segs.forEach((q) => (q[0] *= 0.62 / sx)); sx = 0.62; }
  if (sv > 0.7) { segs.forEach((q) => (q[1] *= 0.7 / sv)); sv = 0.7; }
  const rx = 1 - sx, rv = 1 - sv, k = U(0.3, 0.5), d1 = rv * U(0.45, 0.7);
  segs.push([rx * k, d1]); segs.push([rx * (1 - k), rv - d1 + 0.1]);                           // foot, to just below the base
  return segs;
}
function designPeak(R, cx, h, o) {
  const U = (a, b) => a + (b - a) * R(), sp = o.spacing;
  let wl = o.wl ?? sp * U(o.wMin, o.wMax), wr = o.wr ?? sp * U(o.wMin, o.wMax);
  if (Math.abs(wl - wr) < 0.25 * (wl + wr) / 2) { if (R() < 0.5) wl *= 1.45; else wr *= 1.45; }   // never symmetric
  wl = clamp(wl, h / 1.25, h / 0.42); wr = clamp(wr, h / 1.25, h / 0.42);
  const side = (w) => { let x = 0, v = h; return flankSegs(R).map(([a, b]) => { x += a * w; v -= b * h; return [x, v]; }); };
  const L = side(wl), Rt = side(wr);
  const sky = [...L.reverse().map(([d, v]) => [cx - d, v]), [cx, h], ...Rt.map(([d, v]) => [cx + d, v])];
  return { cx, h, wl, wr, sky, si: L.length };
}
const xAt = (pts, v) => { for (let k = 0; k < pts.length - 1; k++) { const [x0, v0] = pts[k], [x1, v1] = pts[k + 1]; if (v <= v0 && v >= v1) return x0 + (x1 - x0) * ((v - v0) / ((v1 - v0) || 1e-6)); } return v > pts[0][1] ? pts[0][0] : pts[pts.length - 1][0]; };
// sky-line height at x (upper envelope of one peak's polyline)
const skyAt = (sky, x) => { for (let k = 0; k < sky.length - 1; k++) { const [x0, v0] = sky[k], [x1, v1] = sky[k + 1]; if (x >= x0 && x <= x1) return v0 + (v1 - v0) * ((x - x0) / ((x1 - x0) || 1e-6)); } return -1e9; };

function structure(P, R, snowV, sun) {
  const U = (a, b) => a + (b - a) * R(), sky = P.sky, h = P.h, vb = sky[0][1], xL = sky[0][0], xR = sky[sky.length - 1][0];
  // lines: ridges from summits / sub-summits / convex corners (spurs), gullies from notches
  // Few, big faces (the reference mountains are two or three facets each): a gully only from a real notch, a spur only now
  // and then; ridges from sub-summits and spurs run down and OUT like the flank itself, so faces are broad triangles,
  // not tall slivers.
  const tops = [];
  for (let i = 1; i < sky.length - 1; i++) {
    const [x0, v0] = sky[i - 1], [x1, v1] = sky[i], [x2, v2] = sky[i + 1];
    if (v1 > v0 && v1 > v2) tops.push({ i, ridge: true });
    else if (v1 < v0 && v1 < v2) { if (Math.min(v0, v2) - v1 > 0.045 * h) tops.push({ i, ridge: false }); }
    else if ((v2 - v1) / (x2 - x1) < (v1 - v0) / (x1 - x0) - 0.35 && v1 - vb > 0.45 * h && R() < 0.3) tops.push({ i, ridge: true, spur: true });
  }
  for (const t of tops) {
    const [x, v] = sky[t.i], hg = v - vb, out = Math.sign(x - P.cx || 1);
    const dx = t.i === P.si ? U(-0.2, 0.2) * hg : t.ridge ? out * U(0.3, 0.6) * hg : out * U(0.02, 0.2) * hg;
    t.xb = clamp(x + dx, xL + 0.03 * h, xR - 0.03 * h);
  }
  for (let k = 1; k < tops.length; k++) tops[k].xb = Math.max(tops[k].xb, tops[k - 1].xb + 0.05 * h);
  for (const t of tops) {
    const [x, v] = sky[t.i], n = 3 + Math.floor(R() * 3), pts = [[x, v]];
    for (let k = 1; k < n; k++) { const f = (k + U(-0.3, 0.3)) / n; pts.push([x + (t.xb - x) * f + U(-1, 1) * 0.035 * (v - vb), v + (vb - v) * f]); }
    pts.push([t.xb, vb]); t.pts = pts;
  }
  for (let pass = 0; pass < 2; pass++) for (let k = 1; k < tops.length; k++) {      // keep neighbouring lines from crossing
    const A = tops[k - 1], B = tops[k], gap = 0.02 * h;
    for (let j = 1; j < B.pts.length; j++) { const p = B.pts[j]; if (p[1] <= A.pts[0][1]) p[0] = Math.max(p[0], xAt(A.pts, p[1]) + gap); }
    for (let j = 1; j < A.pts.length; j++) { const p = A.pts[j]; if (p[1] <= B.pts[0][1]) p[0] = Math.min(p[0], xAt(B.pts, p[1]) - gap); }
  }
  // faces between consecutive lines; orientation from the rise of their sky-line edge
  const faces = [], mk = (poly, i0, i1) => {
    let rise = 0, run = 0; for (let k = i0; k < i1; k++) { rise += sky[k + 1][1] - sky[k][1]; run += sky[k + 1][0] - sky[k][0]; }
    const dir = rise > 0 ? -1 : 1, steep = clamp(Math.abs(rise) / Math.max(run, 1e-3) / 1.1, 0, 1), F = { poly, dir, steep, va: U(-1, 1) };
    // a cliff band splitting big faces into an upper and a lower facet (two close tones)
    const xs = poly.map((p) => p[0]), w = Math.max(...xs) - Math.min(...xs);
    if (w > 0.22 * h && R() < 0.75) { const vy = vb + (sky[i0][1] - vb) * U(0.3, 0.55), tilt = U(-0.25, 0.25) * h, x0 = Math.min(...xs) - h, x1 = Math.max(...xs) + h;
      F.band = { poly: [[x0, vy - tilt], [x1, vy + tilt], [x1, vb - h], [x0, vb - h]], k: R() < 0.6 ? U(0.9, 0.95) : U(1.04, 1.08) }; }
    faces.push(F);
  };
  if (!tops.length) mk(sky.slice(), 0, sky.length - 1);
  else {
    mk([...sky.slice(0, tops[0].i + 1), ...tops[0].pts.slice(1)], 0, tops[0].i);
    for (let k = 0; k < tops.length - 1; k++) { const A = tops[k], B = tops[k + 1]; mk([...sky.slice(A.i, B.i + 1), ...B.pts.slice(1), ...A.pts.slice(1).reverse()], A.i, B.i); }
    const T = tops[tops.length - 1]; mk([...sky.slice(T.i), ...T.pts.slice(1).reverse()], T.i, sky.length - 1);
  }
  P.tops = tops; P.faces = faces;
  // snow: jagged cap + tongues down ridges and gullies + a few rock ribs showing through
  let sv = snowV + U(-0.05, 0.05) * h;
  if (h < sv + 0.12 * h) sv = h > 0.72 * snowV ? h - U(0.12, 0.2) * h : null;
  P.snow = []; P.ribs = [];
  if (sv == null) return;
  const main = tops.find((t) => t.i === P.si), mainX = main ? xAt(main.pts, sv) : P.cx;
  const n = Math.max(8, Math.round((xR - xL) / (0.06 * h))), cap = [];
  for (let k = 0; k <= n; k++) { const x = xL + ((xR - xL) * k) / n, litSide = Math.sign(x - mainX) === -sun;
    cap.push([x, sv + U(-0.035, 0.035) * h + (litSide ? 0.035 : -0.03) * h]); }
  P.snow.push([...cap, [xR, h * 3], [xL, h * 3]]);
  const tongue = (xf, v0, v1, w0) => {
    const m = 7, a = U(-0.25, 0.25), Lp = [], Rp = [];
    for (let k = 0; k <= m; k++) { const t = k / m, v = v0 + (v1 - v0) * t, xc = xf(v), hw = k === m ? 0 : w0 * Math.pow(1 - t, 0.8) * U(0.7, 1.3);
      Lp.push([xc - hw * (1 + a), v]); Rp.push([xc + hw * (1 - a), v]); }
    return [...Lp, ...Rp.reverse()];
  };
  for (const t of tops) {
    if (t.pts[0][1] < sv - 0.02 * h) continue;
    const L = (t.ridge ? U(0.08, 0.24) : U(0.16, 0.36)) * h, w0 = (t.ridge ? U(0.022, 0.045) : U(0.035, 0.07)) * h;
    P.snow.push(tongue((v) => xAt(t.pts, v), Math.min(t.pts[0][1], sv + 0.06 * h), sv - L, w0));
  }
  for (let k = 0; k < tops.length - 1; k++) {                                       // shorter streaks down the faces
    const A = tops[k], B = tops[k + 1]; if (R() > 0.4) continue;
    const f = U(0.3, 0.7), top = Math.min(A.pts[0][1], B.pts[0][1], sv + 0.03 * h);
    P.snow.push(tongue((v) => xAt(A.pts, v) * (1 - f) + xAt(B.pts, v) * f, top, sv - U(0.06, 0.18) * h, U(0.015, 0.035) * h));
  }
  for (const t of tops) {                                                            // rock ribs inside the cap
    if (!t.ridge || t.pts[0][1] < sv + 0.18 * h || R() < 0.6) continue;
    // a thin tapering rock rib beside the ridge (a sliver, never a slot)
    const off = U(0.015, 0.04) * h * (R() < 0.5 ? -1 : 1), v0 = t.pts[0][1] - U(0.06, 0.12) * h, len = U(0.08, 0.16) * h, w = U(0.006, 0.011) * h;
    const x0 = xAt(t.pts, v0) + off, x1 = xAt(t.pts, v0 - len) + off * 1.5;
    P.ribs.push([[x0 - w, v0], [x0 + w, v0 - len * 0.12], [x1 + w * 0.3, v0 - len]]);
  }
}

// Design a whole range. o: { seed, length (m), height: [hMin, hMax], count | peaks: [{s, h, wl?, wr?}],
//   foothills (number of low front peaks), snowLine (fraction of hMax), sun (-1 = light from the left, 1 = right),
//   wMin/wMax (flank width as a fraction of the peak spacing) }
export function designRange(o) {
  const R = rng((o.seed ?? 1) * 977 + 13), U = (a, b) => a + (b - a) * R(), S = o.length, [hMin, hMax] = o.height, sun = o.sun ?? -1;
  let list = o.peaks;
  if (!list) {
    const n = o.count ?? 6, sp = S / n; list = [];
    for (let i = 0; i < n; i++) { const tall = (i + (o.phase ?? 0)) % 2 === 0; list.push({ s: (i + 0.5 + U(-0.3, 0.3)) * sp, h: tall ? U(hMin + (hMax - hMin) * 0.55, hMax) : U(hMin, hMin + (hMax - hMin) * 0.6) }); }
  }
  const spacing = S / list.length, peaks = [];
  for (const pk of list) peaks.push(designPeak(R, pk.s, pk.h, { wl: pk.wl, wr: pk.wr, spacing, wMin: o.wMin ?? 0.55, wMax: o.wMax ?? 1.05 }));
  const nf = o.foothills ?? Math.round(list.length * 0.8);
  for (let i = 0; i < nf; i++) peaks.push(designPeak(R, ((i + U(0.1, 0.9)) / nf) * S, U(0.3, 0.52) * hMax, { spacing: spacing * 0.75, wMin: 0.6, wMax: 1.1 }));
  peaks.sort((a, b) => b.h - a.h);                                                   // taller peaks sit behind
  const snowV = (o.snowLine ?? 0.5) * hMax;
  for (const P of peaks) structure(P, R, snowV, sun);
  return { peaks, sun, length: S, top: Math.max(...peaks.map((p) => p.h)) };
}

// ------------------------------------------------------------------ paint (any Canvas2D context in world units)
const pathOf = (g, pts) => { g.beginPath(); g.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]); g.closePath(); };
// o: { px: one device pixel in world units (for seam-free face edges), haze: {top (m), alpha} | false, x0, x1, vBot }
export function paintRange(g, D, pal, o = {}) {
  const sun = D.sun, px = o.px ?? 0.05, mid = mix(pal.lit, pal.shade, 0.5);
  for (const P of D.peaks) {
    g.save(); pathOf(g, P.sky); g.clip();
    g.fillStyle = mid; pathOf(g, P.sky); g.fill();
    for (const F of P.faces) {                                                        // flat face tones (stroked a hair to hide AA seams)
      const lit = F.dir === sun, rock = scaleHex(lit ? mix(pal.lit, mid, (1 - F.steep) * 0.4) : mix(pal.shade, mid, (1 - F.steep) * 0.28), 1 + 0.025 * F.va);
      F.rock = rock; F.lit = lit;
      g.fillStyle = g.strokeStyle = rock; g.lineWidth = px * 1.2; pathOf(g, F.poly); g.fill(); g.stroke();
    }
    for (const F of P.faces) {                                                        // cliff bands, snow, rock ribs, clipped to each face
      g.save(); pathOf(g, F.poly); g.clip();
      if (F.band) { g.fillStyle = scaleHex(F.rock, F.band.k); pathOf(g, F.band.poly); g.fill(); }
      if (P.snow.length) { g.fillStyle = scaleHex(F.lit ? pal.snow : pal.snowShade, 1 + 0.012 * F.va); for (const s of P.snow) { pathOf(g, s); g.fill(); } }
      if (P.ribs.length) { g.fillStyle = F.rock; for (const s of P.ribs) { pathOf(g, s); g.fill(); } }
      g.restore();
    }
    g.restore();
  }
  if (o.haze !== false) {                                                             // haze band at the base, only over the mountains
    const hz = o.haze || {}, top = hz.top ?? D.top * 0.38, a = hz.alpha ?? 0.85, vb = o.vBot ?? -0.1 * D.top;
    g.save(); g.globalCompositeOperation = 'source-atop';
    const gr = g.createLinearGradient(0, vb, 0, top);
    for (const [t, k] of [[0, 1], [0.2, 0.82], [0.45, 0.45], [0.7, 0.16], [1, 0]]) gr.addColorStop(t, rgba(pal.haze, a * k));
    g.fillStyle = gr; g.fillRect((o.x0 ?? 0) - 10, vb, (o.x1 ?? D.length) - (o.x0 ?? 0) + 20, top - vb); g.restore();
  }
}

// ------------------------------------------------------------------ map onto the set
function ringStrip(R, aL, aR, y0, y1, cx, cz, n) {   // aL (left end, larger angle) -> u = 0
  const pos = [], uv = [], idx = [];
  for (let i = 0; i <= n; i++) { const a = aL + (aR - aL) * (i / n), x = cx + Math.cos(a) * R, z = cz - Math.sin(a) * R; pos.push(x, y0, z, x, y1, z); uv.push(i / n, 0, i / n, 1); }
  for (let i = 0; i < n; i++) { const k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); return g;
}
const cardMat = (tex) => new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: true, fog: false, side: THREE.DoubleSide });

// Range on a cylinder segment round the set. Extra options: centre [x, z], radius, a0, a1 (deg), baseY (three y of
// the range base), pxPerDeg (texture density; 64 is about one texel per pixel of a 1080p frame rendered at 2x),
// order (renderOrder: draw far ranges first), haze, peaks: [[angleDeg, h, wl?, wr?]] to place peaks by hand.
export function mountainRing(parent, o) {
  const R = o.radius, cx = o.centre?.[0] ?? 0, cz = o.centre?.[1] ?? 0, A0 = (o.a0 * Math.PI) / 180, A1 = (o.a1 * Math.PI) / 180, S = R * (A1 - A0);
  const peaks = o.peaks && o.peaks.map(([a, h, wl, wr]) => ({ s: R * (A1 - (a * Math.PI) / 180), h, wl, wr }));
  const D = o.design || designRange(Object.assign({}, o, { length: S, peaks }));
  const vTop = D.top * 1.03, vBot = o.below ?? -0.12 * D.top;
  let pxPerM = (o.pxPerDeg ?? 64) / ((R * Math.PI) / 180); if ((vTop - vBot) * pxPerM > 4096) pxPerM = 4096 / (vTop - vBot);
  const Hpx = Math.ceil((vTop - vBot) * pxPerM), tiles = Math.ceil((S * pxPerM) / (o.maxTile ?? 4096)), grp = new THREE.Group();
  for (let k = 0; k < tiles; k++) {
    const s0 = (S * k) / tiles, s1 = (S * (k + 1)) / tiles, Wpx = Math.ceil((s1 - s0) * pxPerM);
    const tex = canvasTex(Wpx, Hpx, (g) => { g.setTransform(pxPerM, 0, 0, -pxPerM, -s0 * pxPerM, vTop * pxPerM); paintRange(g, D, o.palette, { px: 1 / pxPerM, haze: o.haze, x0: s0, x1: s1, vBot }); });
    const n = Math.max(4, Math.ceil(((s1 - s0) / R) * (180 / Math.PI) / 1.5));
    const me = new THREE.Mesh(ringStrip(R, A1 - s0 / R, A1 - s1 / R, (o.baseY ?? 0) + vBot, (o.baseY ?? 0) + vTop, cx, cz, n), cardMat(tex));
    me.renderOrder = o.order ?? 0; grp.add(me);
    me.userData.backdrop = `range r${R}`; me.userData.backdropSides = [...(k === 0 ? ['left'] : []), ...(k === tiles - 1 ? ['right'] : []), 'top'];   // (round 10) BACKDROP EDGE check: only the ring's two ends, not the tile seams
  }
  grp.userData.design = D; parent.add(grp); return grp;
}
// Same range on a flat plane card (for sets that use planar backdrops). o: width, pos [x,y,z] (bottom centre), ry.
export function mountainCard(parent, o) {
  const S = o.width, D = o.design || designRange(Object.assign({}, o, { length: S })), vTop = D.top * 1.03, vBot = o.below ?? -0.12 * D.top;
  const pxPerM = Math.min(4096 / S, 4096 / (vTop - vBot), o.pxPerM ?? 1e9);
  const tex = canvasTex(Math.ceil(S * pxPerM), Math.ceil((vTop - vBot) * pxPerM), (g) => { g.setTransform(pxPerM, 0, 0, -pxPerM, 0, vTop * pxPerM); paintRange(g, D, o.palette, { px: 1 / pxPerM, haze: o.haze, x0: 0, x1: S, vBot }); });
  const me = new THREE.Mesh(new THREE.PlaneGeometry(S, vTop - vBot), cardMat(tex));
  me.position.set(o.pos[0], o.pos[1] + (vTop + vBot) / 2, o.pos[2]); me.rotation.y = o.ry ?? 0; me.renderOrder = o.order ?? 0;
  me.userData.design = D; me.userData.backdrop = 'range card'; parent.add(me); return me;   // (round 10) BACKDROP EDGE check
}
// Soft haze strip on a ring (colour fading upward), to melt the foot of the ranges into the tree line.
// (round 10) feather: degrees over which the strip fades out at both ends (0 = hard ends, as before). A hard end inside the
// frame reads as a vertical band (a close-up); the BACKDROP EDGE check reads the texture alpha at the ends.
export function hazeBand(parent, { centre = [0, 0], radius, a0, a1, y0, y1, color = '#dfe4ea', alpha = 0.85, order = 0, feather = 0 }) {
  const tex = canvasTex(feather > 0 ? 256 : 4, 256, (g, w, h) => { const gr = g.createLinearGradient(0, h, 0, 0); for (const [t, k] of [[0, 1], [0.3, 0.75], [0.6, 0.32], [0.85, 0.08], [1, 0]]) gr.addColorStop(t, rgba(color, alpha * k)); g.fillStyle = gr; g.fillRect(0, 0, w, h);
    if (feather > 0) { const f = Math.min(0.5, feather / (a1 - a0)), hg = g.createLinearGradient(0, 0, w, 0); for (const [t, k] of [[0, 0], [f, 1], [1 - f, 1], [1, 0]]) hg.addColorStop(t, `rgba(0,0,0,${k})`);
      g.globalCompositeOperation = 'destination-in'; g.fillStyle = hg; g.fillRect(0, 0, w, h); g.globalCompositeOperation = 'source-over'; } });
  const A0 = (a0 * Math.PI) / 180, A1 = (a1 * Math.PI) / 180;
  const me = new THREE.Mesh(ringStrip(radius, A1, A0, y0, y1, centre[0], centre[1], Math.ceil((a1 - a0) / 2)), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide }));
  me.renderOrder = order; me.userData.backdrop = `haze r${radius}`; parent.add(me); return me;   // (round 10) BACKDROP EDGE check: ends u = 0 / 1 and top
}
