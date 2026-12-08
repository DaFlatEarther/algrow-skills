// Faceted ground for the kit (new in the opening kit): a jittered grid of flat triangles over a height function, one
// flat tone per face (material slot chosen per face by the set: road, patch, snow drift...), and an exact heightAt()
// on the triangles themselves, so feet, blobs and props sit on the facet they are on (not on the smooth function).
//   const g = facetGround({ xs: axis(...), ys: axis(...), h: (x, y) => z, mat: (x, y, z) => slot, mats: [M(...), ...], seed })
//   W.add(g.mb, g.mats, { clip: false, name: 'ground' }); scene.userData.groundAt = (x3, z3) => g.heightAt(x3, -z3)
// Blender coordinates (x right, y away from the camera, z up), like lowpoly.js.
import { rng } from './core.js';
import { V, MB } from './lowpoly.js';

// graded axis: fine steps (cell) inside [a, b], growing by `grow` per metre outside it, between lo and hi
export function gradedAxis(lo, hi, a, b, cell, grow = 0.18, maxCell = 6) {
  const out = []; let x = lo;
  while (x < hi) { out.push(x); const d = x < a ? a - x : x > b ? x - b : 0; x += Math.min(maxCell, cell + d * grow); }
  out.push(hi); return out;
}

export function facetGround({ xs, ys, h, mat = () => 0, mats, seed = 1, jit = 0.32, vjit = 0 }) {
  const R = rng(seed * 31 + 7), nx = xs.length, ny = ys.length, P = new Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const inner = i > 0 && i < nx - 1 && j > 0 && j < ny - 1;
    const cx = inner ? Math.min(xs[i] - xs[i - 1], xs[i + 1] - xs[i]) : 0, cy = inner ? Math.min(ys[j] - ys[j - 1], ys[j + 1] - ys[j]) : 0;
    const x = xs[i] + (R() - 0.5) * 2 * jit * cx, y = ys[j] + (R() - 0.5) * 2 * jit * cy;
    P[j * nx + i] = V(x, y, h(x, y) + (vjit ? (R() - 0.5) * 2 * vjit : 0));
  }
  const b = new MB(seed), cells = new Map();
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = P[j * nx + i], c1 = P[j * nx + i + 1], c = P[(j + 1) * nx + i + 1], d = P[(j + 1) * nx + i];
    const tris = (i + j) % 2 ? [[a, c1, c], [a, c, d]] : [[a, c1, d], [c1, c, d]];
    for (const t of tris) { const cx = (t[0].x + t[1].x + t[2].x) / 3, cy = (t[0].y + t[1].y + t[2].y) / 3, cz = (t[0].z + t[1].z + t[2].z) / 3; b.poly(t, mat(cx, cy, cz), R() * 2 - 1); }
    cells.set(j * nx + i, tris);
  }
  const find = (arr, v) => { let lo = 0, hi = arr.length - 1; if (v <= arr[0]) return 0; if (v >= arr[hi]) return hi - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (arr[m] <= v) lo = m; else hi = m; } return lo; };
  const bary = (t, x, y) => { const [p, q, r] = t, d = (q.y - r.y) * (p.x - r.x) + (r.x - q.x) * (p.y - r.y); if (Math.abs(d) < 1e-12) return null;
    const l1 = ((q.y - r.y) * (x - r.x) + (r.x - q.x) * (y - r.y)) / d, l2 = ((r.y - p.y) * (x - r.x) + (p.x - r.x) * (y - r.y)) / d, l3 = 1 - l1 - l2;
    return l1 >= -1e-6 && l2 >= -1e-6 && l3 >= -1e-6 ? l1 * p.z + l2 * q.z + l3 * r.z : null; };
  const heightAt = (x, y) => {
    const i = find(xs, x), j = find(ys, y);
    for (let dj = 0; dj <= 1; dj = dj > 0 ? -1 : dj === 0 ? 1 : 2) { if (dj === 2) break;
      for (const di of [0, 1, -1]) { const ii = i + di, jj = j + dj; if (ii < 0 || jj < 0 || ii >= nx - 1 || jj >= ny - 1) continue;
        for (const t of cells.get(jj * nx + ii)) { const z = bary(t, x, y); if (z != null) return z; } } }
    return h(x, y);
  };
  return { mb: b, mats, heightAt };
}
