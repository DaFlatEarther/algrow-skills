// (round 9, helper A) GROUND AS DESIGN: cobbled setts in rows (crisp texture over a tonal base), a granite gutter band,
// horse-car rails, wheel ruts and worn paths on dirt, worn lighter patches where people stand, puddles. Faceted, flat-toned,
// cheap; nothing here collides (decals and flat strips just above the ground).
//
// API (Blender coordinates: x right, y away from the camera, z up):
//   groundDecal(parent, heightAt, x0, x1, y0, y1, { kind 'setts'|'slabs', cell 0.6, lift 0.012, tint }) -> THREE.Mesh
//     a grid conforming to heightAt(x, y) + lift, textured with a tileable crisp texture (world-scale UVs), added to parent.
//   settsTex(kind) -> THREE.Texture  'setts' (rectangular stones in staggered rows along x), 'slabs' (big flagstones)
//   ruts(seed, heightAt, { x0, x1, y, gauge 1.45, w 0.2, wob 0.08, col, lift 0.01 }) -> [mb, mats]  two wheel ruts along x
//   path(seed, heightAt, pts [[x, y, halfWidth]...], { col, lift }) -> [mb, mats]   a worn path (lighter) along a polyline
//   wornPatch(seed, heightAt, cx, cy, rx, ry, { col, lift, n }) -> [mb, mats]   an irregular lighter patch (feet wear)
//   rails(seed, heightAt, { x0, x1, y, gauge 1.5 }) -> [mb, mats]   a horse-car track flush with the stones
//   gutterBand(seed, heightAt, { x0, x1, y0, y1 }) -> [mb, mats]   long granite gutter stones along a curb
//   hoofPrints(seed, heightAt, { x0, x1, y0, y1, n, col }) -> [mb, mats]   small dark crescents scattered on dirt
//   track(seed, heightAt, pts [[x, y]...], { gauge 1.45, w 0.2, col, lift }) -> [mb, mats]   a pair of wheel ruts along any
//     polyline (a wagon track turning in from the near side and running on along the street)
//   plankCrossing(seed, heightAt, x, y0, y1, { w 0.9, bw 0.22, gap 0.05, cols }) -> [mb, mats]   loose boards laid crosswise
//     on the dirt (a crossing from the street to the boardwalk ends), 3.5 cm thick
// add the MB ones with World.add(..., { clip: false, cast: false, name }).
import { THREE, rng, canvasTex } from './core.js';
import { MB, M, V } from './lowpoly.js';

const TEXS = new Map(), TT = { setts: [2.4, 1.6], slabs: [4.8, 3.3] };
export function settsTex(kind = 'setts') {
  if (TEXS.has(kind)) return TEXS.get(kind);
  const [tw, th] = TT[kind], ppm = kind === 'setts' ? 320 : 160, w = Math.round(tw * ppm), h = Math.round(th * ppm), R = rng(kind.length * 131 + 5);
  const t = canvasTex(w, h, (g) => {
    g.clearRect(0, 0, w, h);
    const rows = kind === 'setts' ? 10 : 3, cols = kind === 'setts' ? 10 : 4, rh = h / rows, cw = w / cols, j = kind === 'setts' ? 7 : 5;
    g.fillStyle = kind === 'setts' ? 'rgba(46,40,38,0.55)' : 'rgba(60,54,50,0.5)'; g.fillRect(0, 0, w, h);   // the joints (everything not covered by a stone)
    for (let r = 0; r < rows; r++) {
      const off = (kind === 'setts' ? R() : (r % 2) * 0.5) * cw;
      for (let k = -1; k <= cols; k++) {
        const x0 = off + k * cw + j / 2, y0 = r * rh + j / 2, sw = cw - j, sh = rh - j, v = R();
        g.clearRect(x0, y0, sw, sh);   // the stone shows the ground tone under it
        const dark = v < 0.25 ? 0.08 + 0.12 * R() : 0, lite = v > 0.7 ? 0.06 + 0.12 * R() : 0;
        if (dark) { g.fillStyle = `rgba(30,26,26,${dark.toFixed(3)})`; g.fillRect(x0, y0, sw, sh); }
        if (lite) { g.fillStyle = `rgba(255,250,240,${lite.toFixed(3)})`; g.fillRect(x0, y0, sw, sh); }
        // a little relief: the far (upper) edge catches light, the near one is shaded
        g.fillStyle = 'rgba(255,250,240,0.14)'; g.fillRect(x0, y0, sw, Math.max(2, sh * 0.14));
        g.fillStyle = 'rgba(20,16,16,0.12)'; g.fillRect(x0, y0 + sh * 0.84, sw, sh * 0.16);
      }
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; TEXS.set(kind, t); return t;
}
export function groundDecal(parent, heightAt, x0, x1, y0, y1, o = {}) {
  const kind = o.kind || 'setts', [tw, th] = TT[kind], cell = o.cell ?? 0.6, lift = o.lift ?? 0.012;
  const nx = Math.max(1, Math.ceil((x1 - x0) / cell)), ny = Math.max(1, Math.ceil((y1 - y0) / cell)), P = [], U = [], I = [];
  for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { const x = x0 + ((x1 - x0) * i) / nx, y = y0 + ((y1 - y0) * j) / ny; P.push(x, heightAt(x, y) + lift, -y); U.push(x / tw, y / th); }
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1; I.push(a, b, d, a, d, c); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(I); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ map: settsTex(kind), color: new THREE.Color(o.tint || '#ffffff'), transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  m.renderOrder = 1; m.receiveShadow = true; m.castShadow = false; parent.add(m); return m;
}
// a strip along a polyline [[x, y, halfWidth]...] as quads following the ground (segments ~0.5 m)
function stripInto(b, heightAt, pts, mi, lift, R, jag = 0.03) {
  const out = [];
  for (let k = 0; k < pts.length - 1; k++) { const [xa, ya, wa] = pts[k], [xb, yb, wb] = pts[k + 1], n = Math.max(1, Math.ceil(Math.hypot(xb - xa, yb - ya) / 0.5));
    for (let i = 0; i < n; i++) out.push([xa + ((xb - xa) * i) / n, ya + ((yb - ya) * i) / n, wa + ((wb - wa) * i) / n]); }
  out.push(pts[pts.length - 1]);
  for (let i = 0; i < out.length - 1; i++) {
    const [xa, ya, wa] = out[i], [xb, yb, wb] = out[i + 1], L = Math.hypot(xb - xa, yb - ya) || 1, nx = -(yb - ya) / L, ny = (xb - xa) / L;
    const ja = (R() - 0.5) * jag, jb = (R() - 0.5) * jag, Q = (x, y) => V(x, y, heightAt(x, y) + lift);
    b.poly([Q(xa - nx * (wa + ja), ya - ny * (wa + ja)), Q(xb - nx * (wb + jb), yb - ny * (wb + jb)), Q(xb + nx * (wb - jb), yb + ny * (wb - jb)), Q(xa + nx * (wa - ja), ya + ny * (wa - ja))], mi, b.u(-0.6, 0.6));
  }
}
export function ruts(seed, heightAt, { x0, x1, y, gauge = 1.45, w = 0.2, wob = 0.08, col = '#6a5a45', lift = 0.01 } = {}) {
  const b = new MB(seed), R = rng(seed * 3 + 1), ph = R() * 6;
  for (const [k, dy] of [[0, 0], [1, gauge]]) { const pts = []; for (let x = x0; x <= x1 + 1e-6; x += 1.0) pts.push([x, y + dy + wob * Math.sin(x * 0.16 + ph + k * 0.4), w * (0.8 + 0.35 * Math.abs(Math.sin(x * 0.31 + k)))]); stripInto(b, heightAt, pts, 0, lift, R); }
  return [b, [M(col, { var: 0.06 })]];
}
export function path(seed, heightAt, pts, { col = '#a99470', lift = 0.008 } = {}) {
  const b = new MB(seed), R = rng(seed * 5 + 2); stripInto(b, heightAt, pts, 0, lift, R, 0.12); return [b, [M(col, { var: 0.05 })]];
}
export function wornPatch(seed, heightAt, cx, cy, rx, ry, { col = '#a99470', lift = 0.009, n = 12 } = {}) {
  const b = new MB(seed), R = rng(seed * 7 + 3), ring = [];
  for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2, k = 0.75 + 0.3 * R(); ring.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]); }
  // two rings (inner one at half size) so the patch follows a gently uneven ground
  const Q = ([x, y]) => V(x, y, heightAt(x, y) + lift), inner = ring.map(([x, y]) => [cx + (x - cx) * 0.5, cy + (y - cy) * 0.5]);
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; b.poly([Q(ring[i]), Q(ring[j]), Q(inner[j]), Q(inner[i])], 0, b.u(-0.5, 0.5)); b.poly([Q(inner[i]), Q(inner[j]), Q([cx, cy])], 0, b.u(-0.5, 0.5)); }
  return [b, [M(col, { var: 0.04 })]];
}
export function rails(seed, heightAt, { x0, x1, y, gauge = 1.5 } = {}) {
  const b = new MB(seed), R = rng(seed);
  for (const dy of [0, gauge]) { stripInto(b, heightAt, [[x0, y + dy - 0.06, 0.05], [x1, y + dy - 0.06, 0.05]], 0, 0.014, R, 0); stripInto(b, heightAt, [[x0, y + dy + 0.01, 0.025], [x1, y + dy + 0.01, 0.025]], 1, 0.016, R, 0); }
  return [b, [M('#3e3a3c', { var: 0.03 }), M('#a8a6a4', { var: 0.02 })]];
}
export function gutterBand(seed, heightAt, { x0, x1, y0, y1 } = {}) {
  const b = new MB(seed), R = rng(seed * 11 + 1);
  for (let x = x0; x < x1; ) { const L = 0.7 + R() * 0.5, xe = Math.min(x1, x + L), Q = (xx, yy) => V(xx, yy, heightAt(xx, yy) + 0.013);
    b.poly([Q(x + 0.02, y0), Q(xe - 0.02, y0), Q(xe - 0.02, y1), Q(x + 0.02, y1)], R() < 0.5 ? 0 : 1, b.u(-0.8, 0.8)); x = xe; }
  return [b, [M('#8a8580', { var: 0.05 }), M('#9a948c', { var: 0.05 })]];
}
export function hoofPrints(seed, heightAt, { x0, x1, y0, y1, n = 60, col = '#5e4f3c', skip = null } = {}) {
  const b = new MB(seed), R = rng(seed * 13 + 7);
  for (let k = 0; k < n; k++) { const x = x0 + R() * (x1 - x0), y = y0 + R() * (y1 - y0); if (skip && skip(x, y)) continue; const a = R() * 6.28, r = 0.05 + R() * 0.02, z = heightAt(x, y) + 0.011, pts = [];
    for (let i = 0; i <= 6; i++) { const t = a - 1.2 + (2.4 * i) / 6; pts.push(V(x + Math.cos(t) * r, y + Math.sin(t) * r * 0.8, z)); }
    for (let i = 6; i >= 0; i--) { const t = a - 1.0 + (2.0 * i) / 6; pts.push(V(x + Math.cos(t) * r * 0.55, y + Math.sin(t) * r * 0.45, z)); }
    b.poly(pts, 0, b.u(-0.5, 0.5)); }
  return [b, [M(col, { var: 0.05 })]];
}
export function track(seed, heightAt, pts, { gauge = 1.45, w = 0.2, col = '#76603f', lift = 0.01 } = {}) {
  const b = new MB(seed), R = rng(seed * 17 + 3), fine = [];
  for (let k = 0; k < pts.length - 1; k++) { const [xa, ya] = pts[k], [xb, yb] = pts[k + 1], n = Math.max(1, Math.ceil(Math.hypot(xb - xa, yb - ya) / 0.6));
    for (let i = 0; i < n; i++) fine.push([xa + ((xb - xa) * i) / n, ya + ((yb - ya) * i) / n]); }
  fine.push(pts[pts.length - 1]);
  // smooth the corners a little (three passes of neighbour averaging, ends fixed)
  for (let p = 0; p < 3; p++) for (let i = 1; i < fine.length - 1; i++) fine[i] = [(fine[i - 1][0] + 2 * fine[i][0] + fine[i + 1][0]) / 4, (fine[i - 1][1] + 2 * fine[i][1] + fine[i + 1][1]) / 4];
  for (const sd of [-1, 1]) {
    const line = fine.map(([x, y], i) => { const [xa, ya] = fine[Math.max(0, i - 1)], [xb, yb] = fine[Math.min(fine.length - 1, i + 1)], L = Math.hypot(xb - xa, yb - ya) || 1, nx = -(yb - ya) / L, ny = (xb - xa) / L;
      return [x + nx * sd * gauge / 2, y + ny * sd * gauge / 2, w * (0.8 + 0.35 * Math.abs(Math.sin(i * 0.37 + sd)))]; });
    stripInto(b, heightAt, line, 0, lift, R);
  }
  return [b, [M(col, { var: 0.06 })]];
}
export function plankCrossing(seed, heightAt, x, y0, y1, { w = 0.9, bw = 0.22, gap = 0.05, cols = ['#9a7a56', '#8a6c4a', '#a88a62'] } = {}) {
  const b = new MB(seed), R = rng(seed * 19 + 5), th = 0.035;
  for (let y = y0 + bw / 2, k = 0; y < y1 - bw / 2 + 1e-6; y += bw + gap * (0.6 + 0.8 * R()), k++) {
    const a = (R() - 0.5) * 0.12, c = Math.cos(a), s = Math.sin(a), dx = (R() - 0.5) * 0.12, L = w * (0.88 + 0.2 * R());
    b.box(V(x + dx, y, heightAt(x + dx, y) + th / 2 - 0.004), [L, bw, th], { mi: k % cols.length, bevel: 0.008, M: new THREE.Matrix3().set(c, -s, 0, s, c, 0, 0, 0, 1) });
  }
  return [b, cols.map((cc) => M(cc, { var: 0.05 }))];
}


// (round 10, helper A) toneDrift(root, { k, freq, seed, grime, grimeH, groundAt, minSize }): calmer, more painterly big
// surfaces without touching the light: a LOW-frequency drift of the albedo (the baked vertex colours of World meshes) over
// walls, roads and ground (k: +-amplitude, ~0.05; freq: cycles per metre, ~0.1, so one patch spans several metres) and a
// soft grime toward the foot of upright faces (grime: how much darker at the ground, grimeH: over how many metres it fades).
// Zero-mean drift (no brightening); only top-level lit meshes with a colour attribute and vertexColors are touched (the
// World.bake output), so every mesh sharing a vertex-colour material keeps its colour attribute; decals, puppets, glow and
// the far layers (bg) are left alone. Call after the last W.bake of the scene and before the cast is added.
export function toneDrift(root, { k = 0.05, freq = 0.1, seed = 7, grime = 0.05, grimeH = 0.8, groundAt = null, minSize = 1.5 } = {}) {
  const R = rng(seed * 131 + 9), waves = Array.from({ length: 4 }, (_, i) => { const a = R() * 6.28, b = R() * 6.28; return [Math.cos(a) * Math.cos(b), Math.sin(b) * 0.7, Math.sin(a) * Math.cos(b), freq * (0.7 + 0.6 * R()) * Math.pow(1.6, i), R() * 6.28, Math.pow(0.55, i)]; });
  const norm = waves.reduce((s, w) => s + w[5], 0);
  const drift = (x, y, z) => { let v = 0; for (const [a, b, c, f, ph, amp] of waves) v += amp * Math.sin((x * a + y * b + z * c) * 6.2832 * f + ph); return v / norm; };
  const p = new THREE.Vector3(); let n = 0;
  for (const m of root.children) {
    if (!m.isMesh || !m.geometry || !m.material || !m.material.vertexColors || !m.material.isMeshLambertMaterial) continue;
    const pos = m.geometry.attributes.position, col = m.geometry.attributes.color, nor = m.geometry.attributes.normal; if (!pos || !col) continue;
    if (!m.geometry.boundingBox) m.geometry.computeBoundingBox(); const bb = m.geometry.boundingBox;
    if (Math.max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z) < minSize) continue;
    m.updateMatrixWorld(true);
    for (let i = 0; i < pos.count; i++) {
      p.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
      let f = 1 + k * drift(p.x, p.y, p.z);
      // grime only on upright faces (walls, posts): the ground and floors keep their mean tone
      if (grime && groundAt && (!nor || Math.abs(nor.getY(i)) < 0.5)) { const hz = p.y - groundAt(p.x, p.z); if (hz < grimeH) f *= 1 - grime * Math.max(0, 1 - Math.max(0, hz) / grimeH); }
      col.setXYZ(i, col.getX(i) * f, col.getY(i) * f, col.getZ(i) * f);
    }
    col.needsUpdate = true; n++;
  }
  return n;
}
