// (round 9, helper C) WALL TREATMENTS for the interiors: each room gets its own designed wall instead of plain planks,
// bricks or stripes. Two languages, mixed per room:
//  - crisp flat canvas textures (wallpaper patterns, tiled in metres; flat colours, no gradients except the soft stains)
//    on a wall plane with its openings cut out (texWall);
//  - faceted MB geometry for everything with relief: wainscot (raised panels, stiles, dado rail, skirting), beadboard,
//    picture rails, exposed brick patches in plaster with a broken lip.
// Coordinates: Blender (x right, y away from the camera, z up). A wall is given by `side`: 'back' (the plane y = at,
// running along x, facing -y), 'left' (x = at, running along y, facing +x) or 'right' (x = at, facing -x); s0..s1 is the
// run along the wall (x for the back wall, y for the side walls), z0..z1 the height.
//
//   wallpaperTex(kind, { base, ink, accent, px })      kind 'stripe' | 'damask' | 'diamond' | 'floral' | 'fleur' | 'canvas' |
//                                                      'plaster'; one tileable tile (RepeatWrapping): pass its size in metres
//                                                      to texWall as `tile`
//   texWall(parent, { side, at, s0, s1, z0, z1, holes: [[s0, s1, z0, z1]], tex, tile: [w, h], color, off: [s, z], shadow })
//                                                      -> mesh: a flat wall plane (MeshLambert, receives shadows) with holes
//   wainscot(b, { side, at, s0, s1, z1, panel, gaps, style, mis, t, rows })
//                                                      style 'raised' (stiles + raised panels, a dado rail cap, a skirting),
//                                                      'bead' (vertical beaded boards + cap + skirting), 'plank' (wide boards)
//                                                      mis = [frame, panel, cap, skirting]
//   rail(b, { side, at, s0, s1, z, h, t, gaps, mi })   a horizontal moulding (picture rail, chair rail, crown, skirting)
//   brickPatch(b, { side, at, s, z, w, h, seed, mis: [mortar, brickA, brickB, lip] })
//                                                      plaster fallen off: an irregular hole showing brick (or stone with
//                                                      stone: true), the bricks whole inside it, a lighter broken lip round it
//   stains(parent, { side, at, list: [[s, z, w, h, a]], color })
//                                                      soft water stains and soot marks (transparent decals on the wall)
//   wallMats(o)                                        the default wainscot material set (dark stained wood)
import { THREE, rng, canvasTex } from './core.js';
import { V, M } from './lowpoly.js';

const basisM = (u, n, w) => new THREE.Matrix3().set(u.x, n.x, w.x, u.y, n.y, w.y, u.z, n.z, w.z);
// a wall frame: origin, along-wall unit u, into-room normal n, for a side
function frame(side, at) {
  if (side === 'left') return { o: V(at, 0, 0), u: V(0, 1, 0), n: V(1, 0, 0) };
  if (side === 'right') return { o: V(at, 0, 0), u: V(0, 1, 0), n: V(-1, 0, 0) };
  return { o: V(0, at, 0), u: V(1, 0, 0), n: V(0, -1, 0) };
}
const P = (F, s, z, d = 0) => F.o.clone().addScaledVector(F.u, s).addScaledVector(F.n, d).add(V(0, 0, z));

// ------------------------------------------------------------------ wallpaper tiles (crisp canvas, tileable)
const TC = new Map();
export function wallpaperTex(kind, { base = '#c8b48c', ink = '#a8946c', accent = '#8a3a30', px = 512, aspect = 1 } = {}) {
  const key = [kind, base, ink, accent, px, aspect].join('|'); if (TC.has(key)) return TC.get(key);
  const W = px, H = Math.round(px * aspect);
  const t = canvasTex(W, H, (g, w, h) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h); g.fillStyle = ink; g.strokeStyle = ink;
    if (kind === 'stripe') {   // a broad band, a narrow band and two pinlines (a regency stripe)
      g.fillRect(w * 0.5, 0, w * 0.32, h); g.fillStyle = accent; g.fillRect(w * 0.43, 0, w * 0.025, h); g.fillRect(w * 0.885, 0, w * 0.025, h);
    } else if (kind === 'damask') {   // a medallion with curled leaves, half-drop (one full and four quarter motifs per tile)
      const motif = (cx, cy, s) => { g.save(); g.translate(cx, cy); g.scale(s, s);
        g.beginPath(); g.moveTo(0, -0.46); g.bezierCurveTo(0.2, -0.3, 0.28, -0.08, 0.12, 0.08); g.bezierCurveTo(0.3, 0.12, 0.3, 0.34, 0, 0.46); g.bezierCurveTo(-0.3, 0.34, -0.3, 0.12, -0.12, 0.08); g.bezierCurveTo(-0.28, -0.08, -0.2, -0.3, 0, -0.46); g.fill();
        g.fillStyle = base; g.beginPath(); g.ellipse(0, 0.2, 0.07, 0.12, 0, 0, 6.29); g.fill(); g.beginPath(); g.moveTo(0, -0.3); g.lineTo(0.05, -0.14); g.lineTo(0, -0.04); g.lineTo(-0.05, -0.14); g.closePath(); g.fill(); g.fillStyle = ink;
        for (const sd of [-1, 1]) { g.beginPath(); g.moveTo(sd * 0.14, -0.02); g.bezierCurveTo(sd * 0.36, -0.12, sd * 0.46, 0.02, sd * 0.36, 0.16); g.bezierCurveTo(sd * 0.32, 0.06, sd * 0.24, 0.04, sd * 0.16, 0.06); g.fill();
          g.beginPath(); g.arc(sd * 0.4, 0.2, 0.035, 0, 6.29); g.fill(); }
        g.restore(); };
      motif(w / 2, h / 2, w * 0.92); for (const [x, y] of [[0, 0], [w, 0], [0, h], [w, h]]) motif(x, y, w * 0.92);
      g.fillStyle = accent; for (const [x, y] of [[w / 2, 0], [w / 2, h], [0, h / 2], [w, h / 2]]) { g.beginPath(); g.arc(x, y, w * 0.03, 0, 6.29); g.fill(); }
    } else if (kind === 'diamond') {   // a trellis of thin double lines with a rosette at every crossing
      g.lineWidth = w * 0.014; for (const o of [-0.035, 0.035]) { g.beginPath(); g.moveTo(0, h * (0.5 + o)); g.lineTo(w * 0.5, h * o); g.moveTo(w * 0.5, h * (1 + o)); g.lineTo(w, h * (0.5 + o)); g.moveTo(0, h * (0.5 + o)); g.lineTo(w * 0.5, h * (1 + o)); g.moveTo(w * 0.5, h * o); g.lineTo(w, h * (0.5 + o)); g.stroke(); }
      const ros = (x, y) => { g.fillStyle = accent; for (let k = 0; k < 4; k++) { const a = (k * Math.PI) / 2; g.beginPath(); g.ellipse(x + Math.cos(a) * w * 0.045, y + Math.sin(a) * w * 0.045, w * 0.04, w * 0.022, a, 0, 6.29); g.fill(); } g.fillStyle = ink; g.beginPath(); g.arc(x, y, w * 0.025, 0, 6.29); g.fill(); };
      for (const [x, y] of [[0, h / 2], [w, h / 2], [w / 2, 0], [w / 2, h]]) ros(x, y);
      g.fillStyle = ink; g.beginPath(); g.arc(w / 2, h / 2, w * 0.03, 0, 6.29); g.fill(); g.beginPath(); g.arc(0, 0, w * 0.03, 0, 6.29); g.arc(w, 0, w * 0.03, 0, 6.29); g.fill(); g.beginPath(); g.arc(0, h, w * 0.03, 0, 6.29); g.arc(w, h, w * 0.03, 0, 6.29); g.fill();
    } else if (kind === 'floral') {   // small sprigs on an offset grid: a five-petal flower, two leaves, a stem
      const sprig = (cx, cy, rot) => { g.save(); g.translate(cx, cy); g.rotate(rot); const s = w * 0.1;
        g.fillStyle = ink; g.beginPath(); g.ellipse(-s * 0.55, s * 0.55, s * 0.42, s * 0.18, -0.7, 0, 6.29); g.fill(); g.beginPath(); g.ellipse(s * 0.5, s * 0.75, s * 0.4, s * 0.16, 0.6, 0, 6.29); g.fill();
        g.fillRect(-s * 0.04, 0, s * 0.08, s * 1.1); g.fillStyle = accent; for (let k = 0; k < 5; k++) { const a = (k * 2 * Math.PI) / 5; g.beginPath(); g.arc(Math.cos(a) * s * 0.28, Math.sin(a) * s * 0.28 - s * 0.1, s * 0.22, 0, 6.29); g.fill(); }
        g.fillStyle = base; g.beginPath(); g.arc(0, -s * 0.1, s * 0.12, 0, 6.29); g.fill(); g.restore(); };
      sprig(w * 0.25, h * 0.22, 0.3); sprig(w * 0.75, h * 0.72, -0.4); g.fillStyle = ink; for (const [x, y] of [[w * 0.75, h * 0.2], [w * 0.25, h * 0.72]]) { g.beginPath(); g.arc(x, y, w * 0.018, 0, 6.29); g.fill(); }
    } else if (kind === 'fleur') {   // a fleur-de-lis in a lozenge, offset rows
      const fl = (cx, cy, s) => { g.save(); g.translate(cx, cy); g.scale(s, s); g.beginPath(); g.moveTo(0, -0.5); g.bezierCurveTo(0.12, -0.3, 0.12, -0.1, 0, 0.05); g.bezierCurveTo(-0.12, -0.1, -0.12, -0.3, 0, -0.5); g.fill();
        for (const sd of [-1, 1]) { g.beginPath(); g.moveTo(sd * 0.04, 0.02); g.bezierCurveTo(sd * 0.4, -0.2, sd * 0.42, 0.12, sd * 0.24, 0.16); g.bezierCurveTo(sd * 0.22, 0.06, sd * 0.14, 0.04, sd * 0.04, 0.1); g.fill(); }
        g.fillRect(-0.2, 0.1, 0.4, 0.06); g.beginPath(); g.moveTo(-0.06, 0.16); g.lineTo(0.06, 0.16); g.lineTo(0, 0.36); g.closePath(); g.fill(); g.restore(); };
      fl(w / 2, h / 2, w * 0.36); for (const [x, y] of [[0, 0], [w, 0], [0, h], [w, h]]) fl(x, y, w * 0.36);
    } else if (kind === 'canvas') {   // tent canvas: a faint weave and nothing else (the seams and patches are geometry)
      const R = rng(7); g.globalAlpha = 0.18; for (let i = 0; i < 260; i++) { g.fillRect(R() * w, R() * h, w * 0.05 * R() + 2, 1.5); g.fillRect(R() * w, R() * h, 1.5, h * 0.05 * R() + 2); } g.globalAlpha = 1;
    } else if (kind === 'plaster') {   // whitewash over rough plaster: soft trowel blotches in two near tones
      const R = rng(11); for (let i = 0; i < 70; i++) { g.globalAlpha = 0.14 + 0.16 * R(); g.fillStyle = R() < 0.5 ? ink : accent; g.beginPath(); const x = R() * w, y = R() * h, r = w * (0.03 + 0.08 * R());
        for (let k = 0; k < 7; k++) { const a = (k / 7) * 6.283, q = r * (0.7 + 0.5 * R()); (k ? g.lineTo : g.moveTo).call(g, x + Math.cos(a) * q, y + Math.sin(a) * q * 0.6); } g.closePath(); g.fill();
        for (const [dx, dy] of [[-w, 0], [w, 0], [0, -h], [0, h]]) { g.save(); g.translate(dx, dy); g.fill(); g.restore(); } }   // wrap
      g.globalAlpha = 1;
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 16; TC.set(key, t); return t;
}

// ------------------------------------------------------------------ a textured wall plane with openings
export function texWall(parent, { side = 'back', at, s0, s1, z0 = 0, z1, holes = [], tex = null, tile = [1, 1], color = '#ffffff', off = [0, 0], shadow = true, d = 0, name = null }) {
  const sh = new THREE.Shape(); sh.moveTo(s0, z0); sh.lineTo(s1, z0); sh.lineTo(s1, z1); sh.lineTo(s0, z1); sh.closePath();
  for (const [a, c, h0, h1] of holes) { const A = Math.max(a, s0), C = Math.min(c, s1), H0 = Math.max(h0, z0), H1 = Math.min(h1, z1); if (C - A < 1e-3 || H1 - H0 < 1e-3) continue;
    // a hole touching the wall's bottom edge (a door) is cut by notching the outline instead (ShapeGeometry wants holes inside)
    const p = new THREE.Path(); p.moveTo(A, H0 + (H0 <= z0 + 1e-4 ? 1e-3 : 0)); p.lineTo(A, H1); p.lineTo(C, H1); p.lineTo(C, H0 + (H0 <= z0 + 1e-4 ? 1e-3 : 0)); p.closePath(); sh.holes.push(p); }
  const geo = new THREE.ShapeGeometry(sh), pos = geo.attributes.position, uv = geo.attributes.uv, F = frame(side, at);
  for (let i = 0; i < pos.count; i++) { const s = pos.getX(i), z = pos.getY(i), w = P(F, s, z, d); uv.setXY(i, (s + off[0]) / tile[0], (z + off[1]) / tile[1]); pos.setXYZ(i, w.x, w.z, -w.y); }
  geo.computeVertexNormals();
  const m = new THREE.MeshLambertMaterial({ map: tex, color: new THREE.Color(color), side: THREE.DoubleSide });
  const me = new THREE.Mesh(geo, m); me.receiveShadow = shadow; me.castShadow = false; if (name) me.name = name; parent.add(me); return me;
}

// ------------------------------------------------------------------ mouldings and wainscot (faceted MB geometry)
export function rail(b, { side = 'back', at, s0, s1, z, h = 0.06, t = 0.04, gaps = [], mi = 0, bevel = null }) {
  const F = frame(side, at), Mb = basisM(F.u, F.n, V(0, 0, 1)); let runs = [[s0, s1]];
  for (const [a, c] of gaps) runs = runs.flatMap(([x0, x1]) => [[x0, Math.min(x1, a)], [Math.max(x0, c), x1]].filter(([p, q]) => q - p > 0.02));
  for (const [a, c] of runs) b.box(P(F, (a + c) / 2, z, t / 2), [c - a, t, h], { M: Mb, bevel: bevel ?? Math.min(0.012, t * 0.3, h * 0.3), mi });
}
export function wainscot(b, { side = 'back', at, s0, s1, z1 = 1.0, panel = 0.62, gaps = [], style = 'raised', mis = [0, 1, 2, 3], t = 0.025, rows = 1, skirt = 0.16, cap = true }) {
  const F = frame(side, at), Mb = basisM(F.u, F.n, V(0, 0, 1)); let runs = [[s0, s1]];
  for (const [a, c] of gaps) runs = runs.flatMap(([x0, x1]) => [[x0, Math.min(x1, a)], [Math.max(x0, c), x1]].filter(([p, q]) => q - p > 0.05));
  const [mF, mP, mC, mS] = mis;
  for (const [a, c] of runs) {
    const L = c - a, sm = (a + c) / 2;
    b.box(P(F, sm, (skirt + z1) / 2, t / 2), [L, t, z1 - skirt], { M: Mb, mi: mF });                                     // the backing board (stiles and rails show as it)
    if (style === 'raised') {
      const n = Math.max(1, Math.round(L / panel)), pw = L / n, st = Math.min(0.09, pw * 0.16), rl = 0.08, H = (z1 - skirt - (rows + 1) * rl) / rows;
      for (let i = 0; i < n; i++) for (let r = 0; r < rows; r++) { const s = a + pw * (i + 0.5), z = skirt + rl + H / 2 + r * (H + rl), pw2 = pw - 2 * st;
        b.box(P(F, s, z, t + 0.004), [pw2, 0.008, H], { M: Mb, mi: mF });                                                    // the panel's sunk field round it
        b.box(P(F, s, z, t + 0.012), [pw2 - 0.05, 0.016, H - 0.05], { M: Mb, bevel: 0.012, mi: mP }); }                      // the raised panel (bevelled edge)
    } else if (style === 'bead') {
      const w = 0.11; for (let s = a; s < c - 0.02; s += w) { const s2 = Math.min(c, s + w); b.box(P(F, (s + s2) / 2, (skirt + z1) / 2, t + 0.006), [s2 - s - 0.012, 0.012, z1 - skirt], { M: Mb, bevel: 0.004, mi: (Math.round(s / w) % 2) ? mF : mP }); }
    } else if (style === 'plank') {
      const w = 0.24; for (let s = a; s < c - 0.02; s += w) { const s2 = Math.min(c, s + w); b.box(P(F, (s + s2) / 2, (skirt + z1) / 2, t + 0.006), [s2 - s - 0.014, 0.012, z1 - skirt], { M: Mb, bevel: 0.004, mi: (Math.round(s / w) % 3) ? mF : mP }); }
    }
    if (cap) b.box(P(F, sm, z1 + 0.025, t / 2 + 0.014), [L + 0.02, t + 0.028, 0.06], { M: Mb, bevel: 0.012, mi: mC });         // the dado rail
    b.box(P(F, sm, skirt / 2, t / 2 + 0.008), [L, t + 0.016, skirt], { M: Mb, bevel: 0.008, mi: mS });                        // the skirting
    b.box(P(F, sm, skirt + 0.012, t / 2 + 0.016), [L, t + 0.012, 0.024], { M: Mb, bevel: 0.005, mi: mC });                    // its top bead
  }
}

// ------------------------------------------------------------------ exposed brick / stone in plaster
export function brickPatch(b, { side = 'back', at, s, z, w = 0.9, h = 0.6, seed = 1, mis = [0, 1, 2, 3], stone = false, bw = 0.23, bh = 0.075, d = 0.004 }) {
  const F = frame(side, at), R = rng(seed * 13 + 5), n = 11;
  // an irregular outline (a blob with a few sharp notches: plaster breaks in flakes)
  const out = Array.from({ length: n }, (_, i) => { const a = (i / n) * 6.283 + R() * 0.3, q = 0.72 + 0.36 * R() - (R() < 0.25 ? 0.18 : 0); return [Math.cos(a) * w * 0.5 * q, Math.sin(a) * h * 0.5 * q]; });
  const inside = (x, y) => { let c = false; for (let i = 0, j = n - 1; i < n; j = i++) { const [xi, yi] = out[i], [xj, yj] = out[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c; } return c; };
  b.poly(out.map(([x, y]) => P(F, s + x * 1.1, z + y * 1.14, d)).reverse(), mis[3], 0);              // the broken lip (lighter plaster edge)
  b.poly(out.map(([x, y]) => P(F, s + x, z + y, d + 0.002)).reverse(), mis[0], 0);                   // mortar
  const BW = stone ? bw * 1.5 : bw, BH = stone ? bh * 2.4 : bh, g = 0.012;
  for (let r = -Math.ceil(h / BH); r <= Math.ceil(h / BH); r++) { const y0 = r * BH, sh = (r & 1) * BW * 0.5 + (stone ? R() * BW * 0.4 : 0);
    for (let k = -Math.ceil(w / BW) - 1; k <= Math.ceil(w / BW) + 1; k++) { const x0 = k * BW + sh - BW * 0.25, x1 = x0 + BW * (stone ? 0.75 + 0.4 * R() : 1) - g, y1 = y0 + BH - g;
      const pts = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]; if (!pts.every(([x, y]) => inside(x, y))) continue;
      b.poly(pts.map(([x, y]) => P(F, s + x, z + y, d + 0.005)).reverse(), R() < 0.5 ? mis[1] : mis[2], (R() - 0.5) * 1.2); } }
}

// ------------------------------------------------------------------ stains (soft decals)
let stainT = null;
function stainTex() {
  if (stainT) return stainT;
  stainT = canvasTex(256, 256, (g, w, h) => { const R = rng(3);
    for (let i = 0; i < 9; i++) { const x = w * (0.3 + 0.4 * R()), y = h * (0.25 + 0.4 * R()), r = w * (0.12 + 0.18 * R()), gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, 'rgba(255,255,255,0.5)'); gr.addColorStop(0.7, 'rgba(255,255,255,0.22)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, w, h); }
    g.fillStyle = 'rgba(255,255,255,0.35)'; for (let i = 0; i < 5; i++) { const x = w * (0.3 + 0.4 * R()); g.fillRect(x, h * 0.55, w * 0.012, h * (0.2 + 0.25 * R())); }   // drips
  }, { linear: true });
  return stainT;
}
export function stains(parent, { side = 'back', at, list = [], color = '#5a4430', d = 0.006 }) {
  const F = frame(side, at), out = [];
  for (const [s, z, w, h, a] of list) {
    const m = new THREE.MeshLambertMaterial({ map: stainTex(), color: new THREE.Color(color), transparent: true, opacity: a ?? 0.35, depthWrite: false });
    const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m), c = P(F, s, z, d); me.position.set(c.x, c.z, -c.y);
    me.rotation.y = side === 'left' ? Math.PI / 2 : side === 'right' ? -Math.PI / 2 : 0; me.receiveShadow = true; me.renderOrder = 2; parent.add(me); out.push(me);
  }
  return out;
}

export const wallMats = ({ frame = '#6a4a32', panel = '#7a5638', cap = '#4e3222', skirt = '#3e2818' } = {}) => [M(frame, { var: 0.04 }), M(panel, { var: 0.05 }), M(cap, { var: 0.04 }), M(skirt, { var: 0.04 })];
