// (round 9, helper A) FACADE VARIETY KIT: every street building its own design (Rover's towns never repeat a front).
// Built on western.building() (same frame, same extras), plus wall materials with a readable texture, roof types, door and
// window styles, oriels, iron balconies, awnings, ivy, handbills, gutters and chimneys, and a seeded row generator.
//
// API (stable from round 9; helper C builds sets/banktown.js on it, do not change signatures):
//
//   facadeHouse(seed, spec) -> [mb, mats, extras]
//     Frame of western.building(): facade in the plane y = 0 facing -y, body behind (y > 0), x centred on the facade,
//     z up from the street (Blender coordinates). spec (everything optional, seeded defaults):
//       W 5.2 width, D 9 depth, storeys 2 (1-3; a mansard adds one in the roof), storeyH 3.1, FL 0.3 (ground floor sill;
//         0.06 shop on a sidewalk, 0.56 with a stoop), sh0 (ground storey height; default storeyH + 0.2, 4.0 with shop/sign)
//       material 'brick'|'stone'|'brownstone'|'stucco'|'halftimber'|'clap'|'batten'
//       roof     'false' (western false front)|'parapet'|'gable' (front gable)|'sidegable'|'hip'|'mansard'|'shed'
//       colors   { wall, side, trim, shutter, door, roof, stone, curtain, accent, timber, chimney, ... } (western keys)
//       door     { style 'single'|'double'|'glazed'|'plank'|'arched', x, w, transom }
//       win      { style 'sash'|'multi'|'arched'|'shuttered'|'casement', w, shutters }, cols (window columns)
//       shop     { text, door (x), bg, fg, line, fs }  ground-floor shop front (glazed door, display window, sign board)
//       sign     { text, bg, fg, line, fs } a sign board (in the false front, or above the ground floor)
//       awning   false | { stripe true, cols [a, b], d, drop }  (over a shop's display window)
//       bay true (oriel on brackets, first upper floor), balcony true (iron balcony on brackets, first upper floor)
//       porch    western porch spec ({ P, kind 'shed'|'balcony', h, posts, steps, roof }) for boardwalk towns
//       ivy false|'L'|'R', posters 0-3 (handbills), patches 0-3 (stucco fallen off), chimneys 0-2, gutter, dormers
//       rise (roof rise), falseH (false front height over the eave), base { raw western.building spec overrides }
//     extras: what western.building() returns (signs, shades, lamps, cols, awning...) plus deco [mb, mats] (surface
//       detail without collision), decals (wall texture quads), chimneys [[x, y, z] local smoke points], H (eave), top.
//   placeFacade(W, parent, name, house, pos, rotDeg = 0, o = {}) -> extras
//     World.add(house) as `name` (objR 0; o adds restsOn / group / ...), its deco (clip: false), and into `parent` its signs,
//     shade decals and wall texture decals (western.addSigns frame). pos = Blender [x, y, z] of the facade centre.
//   variedRow(seed, slots, opts = {}) -> specs (one per slot, slot fields kept: x, W, door, shop, FL ...)
//     Neighbours differ in material, roof and height (|height| >= 0.8 m) whenever the slot does not fix them.
//     opts: { style 'east'|'west', materials [...], roofs [...], storeys [min, max], FL, extras true (ivy, handbills,
//     chimneys, oriels, balconies by chance) }. Use: variedRow(...).forEach((sp) => placeFacade(W, S, ..., facadeHouse(sp.seed, sp), [sp.x, Y, Z])).
//   dressBuilding(seed, bspec, house, dress) -> house
//     The same dressing on a house built with western.building(bspec): dress { material (texture decal), ivy, posters,
//     patches, chimneys, pipes (tin stovepipes behind a false front), roof 'hip'|'sidegable' (only over a flat front whose
//     top is the eave), dormers, arches [opening index] }.
//   wallTex(kind, calm = false) -> THREE.Texture  crisp tileable 'brick' | 'stone' | 'brownstone' wall texture (transparent overlay).
//   (round 10, add-only) calm: spec.calm (facadeHouse), dress.calm (dressBuilding), opts.calm (variedRow): quieter handbills
//     (a muted band, two soft lines) and a quieter wall texture (half-strength brick flecks, paler mortar); the random draws
//     are the same, so a house keeps its design. Default off: sets that do not ask are unchanged.
import { THREE, rng, canvasTex } from './core.js';
import { MB, M, V, rx, ry } from './lowpoly.js';
import { building, addSigns, sidingInto, extrude, boxMinMax as bx, SLOT } from './western.js';
import { shopAwning } from './city.js';

const lerp = (a, b, t) => a + (b - a) * t;
const pickR = (R, a) => a[Math.floor(R() * a.length) % a.length];
const shade = (hex, k) => { const c = new THREE.Color(hex); c.multiplyScalar(k); return '#' + c.getHexString(); };

// ------------------------------------------------------------------ palettes (Rover: pastel walls, red / blue / green shutters)
export const PALETTES = {
  brick: { wall: ['#9b4c3c', '#a35644', '#8f4436', '#a8604a', '#94493a', '#b0624c', '#87473a', '#9a5a46'], trim: ['#ebe4d2', '#f2ede2', '#e0d8c6'], stone: '#e0d8c6' },
  brownstone: { wall: ['#7a5a4c', '#6e5245', '#86604e'], trim: ['#d9cfbe', '#cdbfa8'], stone: '#a88a76' },
  stone: { wall: ['#cfc6b4', '#bdb6a8', '#c9b49a', '#d6cdb8', '#b9ac98'], trim: ['#ece6d8', '#e2dccd'], stone: '#e6dfcf' },
  stucco: { wall: ['#e8dcc0', '#e6c79a', '#dcb9a6', '#c9d2bc', '#b9c6cf', '#efe8da', '#d9c39c', '#e2cfa0', '#d7b7b0'], trim: ['#f4efe4', '#efe6d2', '#8a6a4a'], stone: '#d9cfb8' },
  halftimber: { wall: ['#efe6d2', '#ece0c6', '#e9d9b8', '#f1e9da', '#e6dcc8'], trim: ['#f4efe4', '#efe6d2'], stone: '#cfc6b4', timber: ['#5a3a2a', '#4a3328', '#62402c', '#553c2e'] },
  clap: { wall: ['#e9e4d6', '#b9cbd6', '#e3cf8a', '#a9bfa0', '#9aa3a8', '#c98f6a', '#d6c2a0', '#c4b4cc', '#9fb6a8'], trim: ['#f4efe4', '#efe6d2', '#3f5a49', '#7a3a30', '#e9dec4'], stone: '#cdbb98' },
  batten: { wall: ['#a3845f', '#8f7354', '#9a8a6e', '#7f6a52', '#b09470', '#8c7a62'], trim: ['#e9dec4', '#d8c8a8', '#6a5038'], stone: '#cdbb98' },
};
const SHUTTERS = ['#a83a32', '#3a5a8a', '#3f6a4a', '#2c3a34', '#6a4630', '#7a2e2a', '#4a6a7a', '#5a7a3a'];
const DOORS = ['#3e2a22', '#5a2e26', '#2f4a3a', '#2f3a4c', '#6a4630', '#7a2e2a', '#4a3a5a', '#7a5a2a'];
const ROOFC = { slate: ['#4d4f5a', '#5a5f68', '#545058', '#4a4e52'], tile: ['#a5553e', '#94503c', '#9a5a42'], shingle: ['#6d5f55', '#7a6450', '#5f5248', '#6a5a4a'], tin: ['#8a9096', '#7d858c'] };
const CURTAINS = ['#e2d3aa', '#e9e2d2', '#c9a24f', '#d9b8a8', '#b8c9b0'];
const roofCols = (roof, mat) => roof === 'mansard' ? ROOFC.slate : mat === 'halftimber' ? ROOFC.tile.concat(ROOFC.shingle) : mat === 'clap' || mat === 'batten' ? ROOFC.shingle.concat(ROOFC.tin) : ROOFC.slate.concat(ROOFC.shingle, ROOFC.tile);

// ------------------------------------------------------------------ wall textures (crisp canvas, transparent overlay on the wall tone)
const TILE = { brick: [2.0, 1.2], stone: [2.4, 1.2], brownstone: [2.4, 1.2] };
const TEX = new Map();
// (round 10) calm: a quieter version for big walls seen close (the per-brick light / dark flecks at about half their
// strength, the mortar lines paler and thinner in effect): the wall reads as one painted surface with a fine pattern
export function wallTex(kind, calm = false) {
  const key = calm ? kind + ':calm' : kind, cK = calm ? 0.45 : 1;
  if (TEX.has(key)) return TEX.get(key);
  const [tw, th] = TILE[kind], ppm = 512, w = Math.round(tw * ppm), h = Math.round(th * ppm), R = rng(kind.length * 977 + 13);
  const t = canvasTex(w, h, (g) => {
    g.clearRect(0, 0, w, h);
    const brick = kind === 'brick', rows = brick ? 16 : 4, cols = brick ? 10 : 4, bh = h / rows, bw = w / cols, mo = brick ? 5 : 6;
    for (let r = 0; r < rows; r++) for (let k = -1; k <= cols; k++) {
      const x0 = (k + (r % 2 ? 0.5 : 0)) * bw, y0 = r * bh, v = R();
      // the face of each brick / block: a few darker, a few lighter, the rest the wall's own tone
      const dark = cK * (brick ? (v < 0.12 ? 0.26 : v < 0.5 ? 0.11 * R() : 0) : (v < 0.3 ? 0.12 * R() + 0.04 : 0)), lite = cK * (brick ? (v > 0.86 ? 0.13 : 0) : (v > 0.7 ? 0.1 * R() + 0.04 : 0));
      if (dark) { g.fillStyle = `rgba(40,18,14,${dark.toFixed(3)})`; g.fillRect(x0, y0, bw, bh); }
      if (lite) { g.fillStyle = `rgba(255,240,222,${lite.toFixed(3)})`; g.fillRect(x0, y0, bw, bh); }
      if (!brick) {   // chiselled edges: a light line under the top joint, a shadow line over the bottom one
        g.fillStyle = `rgba(255,250,240,${0.16 * cK})`; g.fillRect(x0, y0 + mo / 2, bw, 4);
        g.fillStyle = `rgba(30,20,16,${0.14 * cK})`; g.fillRect(x0, y0 + bh - mo / 2 - 4, bw, 4);
      }
    }
    g.fillStyle = brick ? `rgba(236,226,210,${calm ? 0.34 : 0.62})` : kind === 'stone' ? `rgba(246,240,228,${calm ? 0.42 : 0.72})` : `rgba(214,196,176,${calm ? 0.36 : 0.6})`;
    for (let r = 0; r <= rows; r++) {
      g.fillRect(0, r * bh - mo / 2, w, mo);
      if (r < rows) for (let k = -1; k <= cols; k++) { const x = (k + (r % 2 ? 0.5 : 0)) * bw; g.fillRect(x - mo / 2, r * bh, mo, bh); }
    }
  });
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; TEX.set(key, t); return t;
}
// cut [xa, xb] by holes overlapping the z band [za, zb] (same rule as western.js)
function intervals(xa, xb, za, zb, holes) {
  let iv = [[xa, xb]];
  for (const h of holes) if (h.z0 < zb - 1e-4 && h.z1 > za + 1e-4) iv = iv.flatMap(([p, q]) => { const out = []; if (h.x0 > p) out.push([p, Math.min(q, h.x0)]); if (h.x1 < q) out.push([Math.max(p, h.x1), q]); return out.filter(([p2, q2]) => q2 - p2 > 2e-3); });
  return iv;
}
// wall texture quads (local three.js frame of the addSigns group: x, z up, toward the camera +) around the openings
function decalMesh(dc) {
  const [tw, th] = TILE[dc.kind], y = dc.y ?? 0.0045, P = [], U = [], N = [];
  const pt = (x, z) => { P.push(x, z, y); U.push(x / tw, z / th); N.push(0, 0, 1); };
  for (const [xa, xb, za, zb] of dc.rects || []) {
    const cuts = [za, zb]; for (const h of dc.holes || []) for (const zz of [h.z0, h.z1]) if (zz > za + 1e-3 && zz < zb - 1e-3) cuts.push(zz);
    cuts.sort((p, q) => p - q);
    for (let k = 0; k < cuts.length - 1; k++) { const s0 = cuts[k], s1 = cuts[k + 1];
      for (const [p, q] of intervals(xa, xb, s0, s1, dc.holes || [])) { pt(p, s0); pt(q, s0); pt(q, s1); pt(p, s0); pt(q, s1); pt(p, s1); } }
  }
  for (const tri of dc.tris || []) for (const [x, z] of tri) pt(x, z);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ map: wallTex(dc.kind, !!dc.calm), transparent: true, depthWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
  m.renderOrder = 1; m.receiveShadow = true; m.castShadow = false; return m;
}
// append one MB (and its materials) to another, moved by `off` (no rotation)
function mergeMB(dst, dstMats, src, srcMats, off) {
  const o = dst.v.length, mo = dstMats.length;
  for (const p of src.v) dst.v.push(p.clone().add(off));
  src.f.forEach((f, i) => { dst.f.push(f.map((k) => k + o)); dst.mi.push(src.mi[i] + mo); dst.sm.push(src.sm[i]); dst.va.push(src.va[i]); });
  for (const p of src.prims) dst.prims.push({ c: p.c.clone().add(off), axes: p.axes, round: p.round, half: p.half.clone() });
  dstMats.push(...srcMats);
}
function holesOf(ops, FL) {
  return ops.map((op) => { const z = FL + (op.z ?? 0), x0 = op.x - op.w / 2, x1 = op.x + op.w / 2, sw = op.shutters ? op.w * 0.5 + 0.11 : 0;
    const r = op.k === 'win' ? { x0: x0 - 0.11, x1: x1 + 0.11, z0: z - 0.06, z1: z + op.h + 0.15 } : op.k === 'door' ? { x0: x0 - 0.11, x1: x1 + 0.11, z0: z, z1: z + op.h + (op.transom ? 0.42 : 0) + 0.15 }
      : op.k === 'swing' ? { x0: x0 - 0.13, x1: x1 + 0.13, z0: z, z1: z + op.h + 0.15 } : { x0: x0 - 0.11, x1: x1 + 0.11, z0: z - 0.8, z1: z + op.h + 0.15 };
    r.bx0 = r.x0 - sw; r.bx1 = r.x1 + sw; r.bz0 = r.z0 - (op.k === 'win' ? 0.35 : 0); r.bz1 = r.z1 + (op._arch ? op.w / 2 + 0.25 : 0.06); return r; });
}
function segsOf(fr, hf, H) {
  if (fr.kind === 'step') return [[-hf, -fr.mid / 2, fr.top - fr.step], [-fr.mid / 2, fr.mid / 2, fr.top], [fr.mid / 2, hf, fr.top - fr.step]];
  if (fr.kind === 'step3') return [[-hf, -fr.mid / 2 - fr.mid2, fr.top - 2 * fr.step], [-fr.mid / 2 - fr.mid2, -fr.mid / 2, fr.top - fr.step], [-fr.mid / 2, fr.mid / 2, fr.top], [fr.mid / 2, fr.mid / 2 + fr.mid2, fr.top - fr.step], [fr.mid / 2 + fr.mid2, hf, fr.top - 2 * fr.step]];
  return [[-hf, hf, fr.kind === 'gable' ? H : fr.top]];
}
function dims(s) {
  const n = s.storeys ?? 2, sh = s.storeyH ?? 3.1, FL = s.FL ?? 0.3, sh0 = s.sh0 ?? ((s.shop || s.sign) && s.roof !== 'false' ? 4.0 : sh + 0.2);
  return { n, sh, FL, sh0, H: FL + sh0 + (n - 1) * sh };
}

// ------------------------------------------------------------------ the dressing context
function context(seed, bspec, house, C) {
  const [b, mats, ex] = house, W = bspec.W, hw = W / 2, H = bspec.H, FL = bspec.FL ?? 0.3, fr = bspec.front || { kind: 'flat', top: H + 1 };
  const d = new MB(seed * 7 + 3), dmats = [], dcache = new Map(), mcache = new Map();
  const c = { b, mats, ex, d, dmats, W, hw, hf: hw + 0.06, D: bspec.D ?? 9, H, FL, fr, R: rng(seed * 101 + 9), C: C || bspec.colors || {}, ops: bspec.openings || [] };
  c.dmi = (col, v = 0.05) => { const k = col + '|' + v; if (!dcache.has(k)) { dcache.set(k, dmats.length); dmats.push(M(col, { var: v })); } return dcache.get(k); };
  c.mmi = (col, v = 0.05) => { const k = col + '|' + v; if (!mcache.has(k)) { mcache.set(k, mats.length); mats.push(M(col, { var: v })); } return mcache.get(k); };
  c.holes = holesOf(c.ops, FL); c.segs = segsOf(fr, c.hf, H);
  c.wallTop = fr.kind === 'gable' ? H : Math.min(...c.segs.map((s) => s[2]));
  c.signs = (bspec.signs || []).map((sg) => ({ x0: sg.x - sg.w / 2 - 0.15, x1: sg.x + sg.w / 2 + 0.15, z0: sg.z - sg.h / 2 - 0.15, z1: sg.z + sg.h / 2 + 0.15 }));
  c.busy = (x0, x1, z0, z1, pad = 0.08) => c.holes.some((h) => x1 > h.bx0 - pad && x0 < h.bx1 + pad && z1 > h.bz0 - pad && z0 < h.bz1 + pad) || c.signs.some((h) => x1 > h.x0 && x0 < h.x1 && z1 > h.z0 && z0 < h.z1) || (c.extraBusy || []).some((h) => x1 > h[0] && x0 < h[1] && z1 > h[2] && z0 < h[3]);
  ex.chimneys = ex.chimneys || []; ex.decals = ex.decals || []; ex.H = H; ex.top = Math.max(...c.segs.map((s) => s[2])) + (fr.kind === 'gable' ? fr.rise : 0);
  return c;
}
function finish(c) {
  if (c.d.f.length) c.ex.deco = [c.d, c.dmats];
  return [c.b, c.mats, c.ex];
}

// ------------------------------------------------------------------ roofs over a flat front whose top is the eave (z = H)
function roofSide(c, dormers = 0) {
  const { b, W, D, H } = c, ov = 0.42, yR = D / 2, run = yR + ov, rise = c.rise, ang = Math.atan2(rise, run), L = Math.hypot(run, rise), RM = SLOT.roof, w = W + 0.5;
  b.box(V(0, -ov + run / 2, H + rise / 2 + 0.06), [w, L + 0.05, 0.12], { M: rx(ang), mi: RM, bevel: 0.015 });
  b.box(V(0, yR + run / 2, H + rise / 2 + 0.06), [w, L + 0.05, 0.12], { M: rx(-ang), mi: RM, bevel: 0.015 });
  for (const x0 of [-c.hw, c.hw - 0.22]) extrude(b, [[0.0, H], [D, H], [yR, H + rise]], 'x', x0, x0 + 0.22, SLOT.side);   // gable ends
  b.box(V(0, yR, H + rise + 0.11), [w + 0.06, 0.28, 0.1], { mi: RM, va: -0.6 });                                          // ridge
  b.box(V(0, -ov - 0.01, H + 0.03), [w + 0.04, 0.07, 0.2], { mi: SLOT.trim, bevel: 0.01 });                               // fascia
  for (const sx of [-1, 1]) b.box(V(sx * (w / 2 + 0.02), -ov + run / 2, H + rise / 2 + 0.1), [0.07, L + 0.05, 0.22], { M: rx(ang), mi: SLOT.trim });   // barge boards
  for (const t of [0.2, 0.38, 0.56, 0.74, 0.9]) b.box(V(0, -ov + t * run, H + t * rise + 0.135), [w - 0.04, 0.05, 0.025], { M: rx(ang), mi: RM, va: -0.8 });   // shingle courses
  const zs = (y) => H + ((y + ov) * rise) / run + 0.12;
  for (let i = 0; i < dormers; i++) {   // gabled dormers with a window
    const x = dormers === 1 ? 0 : lerp(-c.hw + 1.3, c.hw - 1.3, i / (dormers - 1)), yd = 0.75, z0 = zs(yd) - 0.25, z1 = zs(yd) + 1.15, dep = 1.6;
    b.box(V(x, yd + dep / 2, (z0 + z1) / 2), [1.2, dep, z1 - z0], { mi: SLOT.trim, bevel: 0.01 });
    b.poly([V(x - 0.3, yd - 0.006, z1 - 1.0), V(x + 0.3, yd - 0.006, z1 - 1.0), V(x + 0.3, yd - 0.006, z1 - 0.2), V(x - 0.3, yd - 0.006, z1 - 0.2)], SLOT.glass, 0);
    bx(b, x - 0.02, x + 0.02, yd - 0.03, yd, z1 - 1.0, z1 - 0.2, SLOT.trim); bx(b, x - 0.3, x + 0.3, yd - 0.03, yd, z1 - 0.62, z1 - 0.58, SLOT.trim);
    const a = Math.atan2(0.5, 0.7), Lr = Math.hypot(0.75, 0.52);
    for (const sd of [-1, 1]) b.box(V(x + sd * 0.36, yd + dep / 2 - 0.05, z1 + 0.27), [Lr, dep + 0.2, 0.08], { M: ry(sd * a), mi: RM, bevel: 0.01 });
    extrude(b, [[x - 0.6, z1], [x + 0.6, z1], [x, z1 + 0.5]], 'y', yd, yd + 0.1, SLOT.trim);
  }
  c.ex.top = H + rise + 0.16;
  return { chim: [[c.hw - 0.75, yR, H + rise - 0.7, H + rise + 0.85], [-c.hw + 0.75, yR, H + rise - 0.7, H + rise + 0.85]] };
}
function roofHip(c) {
  const { b, W, D, H, hw } = c, ov = 0.42, yR = Math.min(D / 2, hw + 0.1), run = yR + ov, rise = c.rise, rxR = Math.max(0.15, hw + ov - run), RM = SLOT.roof, ang = Math.atan2(rise, run);
  const A = V(-hw - ov, -ov, H + 0.05), B = V(hw + ov, -ov, H + 0.05), Cc = V(hw + ov, D + ov, H + 0.05), Dd = V(-hw - ov, D + ov, H + 0.05), Rl = V(-rxR, yR, H + rise), Rr = V(rxR, yR, H + rise);
  b.poly([A, B, Rr, Rl], RM, 0.2); b.poly([A, Rl, Dd], RM, -0.5); b.poly([B, Cc, Rr], RM, -0.3); b.poly([Rl, Rr, Cc, Dd], RM, -0.1);
  b.box(V(0, -ov - 0.01, H + 0.03), [W + 2 * ov + 0.04, 0.07, 0.2], { mi: SLOT.trim, bevel: 0.01 });
  for (const sx of [-1, 1]) b.box(V(sx * (hw + ov + 0.01), D / 2, H + 0.03), [0.07, D + 2 * ov, 0.2], { mi: SLOT.trim });
  b.box(V(0, yR, H + rise + 0.05), [2 * rxR + 0.2, 0.2, 0.1], { mi: RM, va: -0.6 });
  for (const [p, q] of [[A, Rl], [B, Rr]]) b.cyl(p, q, 0.06, null, { seg: 4, mi: RM, smooth: false, va: -0.6 });
  for (const t of [0.22, 0.42, 0.62, 0.8]) { const wq = lerp(W + 2 * ov, 2 * rxR, t) - 0.25; if (wq > 0.3) b.box(V(0, -ov + t * run, H + 0.05 + t * rise + 0.02), [wq, 0.05, 0.025], { M: rx(ang), mi: RM, va: -0.8 }); }
  c.ex.top = H + rise + 0.1;
  return { chim: [[Math.max(0.6, rxR * 0.5), yR + 0.9, H + rise - 1.2, H + rise + 0.7], [-Math.max(0.6, rxR * 0.5), yR + 0.9, H + rise - 1.2, H + rise + 0.7]] };
}
function roofMansard(c) {
  const { b, W, D, H, hw } = c, hR = 2.5, fi = 0.95, si = 0.5, y0 = -0.22, zt = H + hR, RM = SLOT.roof, ang = Math.atan2(hR, fi);
  const xa = hw + 0.12, y1 = y0 + fi, yb0 = D + 0.22, yb1 = yb0 - fi;
  const P = (x, y, z) => V(x, y, z), b0 = [P(-xa, y0, H), P(xa, y0, H), P(xa, yb0, H), P(-xa, yb0, H)], t0 = [P(-xa + si, y1, zt), P(xa - si, y1, zt), P(xa - si, yb1, zt), P(-xa + si, yb1, zt)];
  b.poly([b0[0], b0[1], t0[1], t0[0]], RM, 0.3); b.poly([b0[1], b0[2], t0[2], t0[1]], RM, -0.4); b.poly([b0[2], b0[3], t0[3], t0[2]], RM, -0.2); b.poly([b0[3], b0[0], t0[0], t0[3]], RM, -0.5);
  const apex = [P(-xa + si + 0.6, D / 2, zt + 0.35), P(xa - si - 0.6, D / 2, zt + 0.35)];
  b.poly([t0[0], t0[1], apex[1], apex[0]], RM, 0.6); b.poly([t0[2], t0[3], apex[0], apex[1]], RM, 0.4); b.poly([t0[1], t0[2], apex[1]], RM, 0.5); b.poly([t0[3], t0[0], apex[0]], RM, 0.5);
  b.box(V(0, y1, zt), [2 * (xa - si) + 0.2, 0.2, 0.16], { mi: SLOT.trim, bevel: 0.01 });                                    // the curb
  for (let k = 1; k <= 7; k++) { const z = H + (k * hR) / 8, f = (z - H) / hR, xh = xa - f * si; b.box(V(0, y0 + f * fi - 0.012, z), [2 * xh - 0.06, 0.04, 0.03], { M: rx(ang), mi: RM, va: k % 2 ? -0.9 : 0.5 }); }
  // dormers in the steep face, each with a window and a small pediment
  const nd = Math.max(1, Math.min(4, Math.floor((W - 0.8) / 1.9))), sp = (W - 0.9) / nd, yd = y0 - 0.13;
  for (let i = 0; i < nd; i++) {
    const x = -hw + 0.45 + (i + 0.5) * sp, z0 = H + 0.28, z1 = H + 1.85, dep = 0.95;
    b.box(V(x, yd + dep / 2, (z0 + z1) / 2), [1.1, dep, z1 - z0], { mi: SLOT.trim, bevel: 0.012 });
    b.poly([V(x - 0.34, yd - 0.006, z0 + 0.2), V(x + 0.34, yd - 0.006, z0 + 0.2), V(x + 0.34, yd - 0.006, z1 - 0.22), V(x - 0.34, yd - 0.006, z1 - 0.22)], SLOT.glass, 0);
    b.poly([V(x - 0.2, yd - 0.01, z0 + 0.2), V(x - 0.08, yd - 0.01, z0 + 0.2), V(x + 0.3, yd - 0.01, z1 - 0.5), V(x + 0.18, yd - 0.01, z1 - 0.5)], SLOT.refl, 0);
    bx(b, x - 0.02, x + 0.02, yd - 0.035, yd, z0 + 0.2, z1 - 0.22, SLOT.trim); bx(b, x - 0.34, x + 0.34, yd - 0.035, yd, (z0 + z1) / 2 - 0.02, (z0 + z1) / 2 + 0.02, SLOT.trim);
    bx(b, x - 0.48, x + 0.48, yd - 0.09, yd + 0.02, z0 + 0.08, z0 + 0.18, SLOT.trim, { bevel: 0.01 });
    bx(b, x - 0.66, x + 0.66, yd - 0.12, yd + dep, z1, z1 + 0.1, SLOT.trim, { bevel: 0.01 });
    extrude(b, [[x - 0.64, z1 + 0.1], [x + 0.64, z1 + 0.1], [x, z1 + 0.42]], 'y', yd - 0.1, yd + dep, SLOT.roof);
    c.ex.shades.push({ x0: x - 0.55, x1: x + 0.55, z: z1 - 0.02, h: 0.35, op: 0.3, y: yd - 0.009 });
  }
  c.ex.top = zt + 0.4;
  return { chim: [[xa - si - 0.45, D / 2 + 0.6, zt - 0.3, zt + 1.0], [-xa + si + 0.45, D / 2 + 0.6, zt - 0.3, zt + 1.0]] };
}
function roofShed(c, sOpt) {
  const { b, D, H, hf } = c, rise = c.rise, hiL = c.R() < 0.5, RM = SLOT.roof;
  const xr = (z) => { const k = (2 * hf * (z - H)) / rise; return hiL ? [-hf, hf - k] : [-hf + k, hf]; };
  sidingInto(b, -hf, hf, H, H + rise, [], SLOT.wall, Object.assign({}, sOpt, { xr }));
  const tri = hiL ? [[-hf, H], [hf, H], [-hf, H + rise]] : [[-hf, H], [hf, H], [hf, H + rise]];
  extrude(b, tri, 'y', 0.1, D, SLOT.side);
  const ang = Math.atan2(rise, 2 * hf), L = (2 * hf + 0.8) / Math.cos(ang);
  b.box(V(0, D / 2 - 0.1, H + rise / 2 + 0.1), [L, D + 0.8, 0.12], { M: ry(hiL ? ang : -ang), mi: RM, bevel: 0.015 });
  b.box(V(0, -0.1, H + rise / 2 + 0.02), [L - 0.5, 0.12, 0.2], { M: ry(hiL ? ang : -ang), mi: SLOT.trim, bevel: 0.01 });   // rake board on the front
  bx(b, hiL ? -hf - 0.02 : hf - 0.12, hiL ? -hf + 0.12 : hf + 0.02, -0.05, 0.25, H - 0.1, H + rise, SLOT.trim, { bevel: 0.01 });
  if (c.ex.decalKind) c.ex.decals.push({ kind: c.ex.decalKind, tris: [tri.map(([x, z]) => [x, z])], rects: [] });
  c.ex.top = H + rise + 0.15;
  const xc = hiL ? -c.hw + 0.65 : c.hw - 0.65;
  return { chim: [[xc, D * 0.55, H, H + rise * 0.85 + 0.9]] };
}
function chimneyInto(c, x, y, z0, z1) {
  const { b } = c, mi = c.mmi(c.C.chimney || '#8f4a3a', 0.05), cap = c.mmi('#4a4448', 0.04), pot = c.mmi('#a8644a', 0.05);
  b.box(V(x, y, (z0 + z1) / 2), [0.58, 0.58, z1 - z0], { mi, bevel: 0.02 });
  b.box(V(x, y, z1 - 0.3), [0.66, 0.66, 0.08], { mi: cap, bevel: 0.01 });
  b.box(V(x, y, z1 + 0.05), [0.72, 0.72, 0.1], { mi: cap, bevel: 0.015 });
  for (const dx of [-0.13, 0.13]) b.cyl(V(x + dx, y, z1 + 0.1), V(x + dx, y, z1 + 0.36), 0.075, 0.06, { seg: 6, mi: pot, smooth: false });
  c.ex.chimneys.push([x, y, z1 + 0.4]); c.ex.top = Math.max(c.ex.top, z1 + 0.36);
}

function stovepipeInto(c, x, y, z0, z1) {   // a tin stovepipe with a conical rain cap (western roofs)
  const { b } = c, mi = c.mmi('#5a585e', 0.04);
  b.cyl(V(x, y, z0), V(x, y, z1), 0.09, null, { seg: 8, mi, smooth: true });
  b.cyl(V(x, y, z1 - 0.5), V(x, y, z1 - 0.44), 0.11, null, { seg: 8, mi, smooth: true });
  b.lathe([[0.2, z1 + 0.12], [0.0, z1 + 0.3]], { seg: 8, loc: V(x, y, 0), mi, smooth: false });
  for (const a of [0, 2.1, 4.2]) b.cyl(V(x + Math.cos(a) * 0.09, y + Math.sin(a) * 0.09, z1), V(x + Math.cos(a) * 0.16, y + Math.sin(a) * 0.16, z1 + 0.13), 0.012, null, { seg: 4, mi });
  c.ex.chimneys.push([x, y, z1 + 0.2]); c.ex.top = Math.max(c.ex.top, z1 + 0.3);
}

// ------------------------------------------------------------------ surface dressing (deco: no collision)
function archHood(c, x, zc, r, th, o = {}) {   // a semicircular hood (voussoir ring, keystone) over an opening; fan = glazed fanlight
  const { d } = c, ring = c.dmi(o.ring || c.C.stone || c.C.trim, 0.06), fill = o.fan ? c.dmi('#2e3b4f', 0) : c.dmi(o.fill || c.C.accent || '#3f5a49', 0.04), N = 9, y = -0.075;
  const p = (a, rr, yy = y) => V(x + Math.cos(a) * rr, yy, zc + Math.sin(a) * rr);
  const fan = [p(0, r - th, y + 0.03)]; for (let i = 1; i < N; i++) fan.push(p((Math.PI * i) / N, r - th, y + 0.03)); fan.push(p(Math.PI, r - th, y + 0.03));
  if (o.fan) d.poly(fan, fill, 0);
  for (let i = 0; i < N; i++) { const a0 = (Math.PI * i) / N, a1 = (Math.PI * (i + 1)) / N, va = d.u(-0.5, 0.5);
    d.poly([p(a0, r), p(a1, r), p(a1, r - th), p(a0, r - th)], ring, va);
    d.poly([p(a0, r), p(a0, r, 0), p(a1, r, 0), p(a1, r)], ring, va - 0.6); }
  d.box(V(x, y - 0.01, zc + r - th / 2 + 0.02), [0.17, 0.1, th + 0.12], { mi: ring, va: 0.6 });   // keystone
  if (o.fan) for (const a of [Math.PI / 4, Math.PI / 2, (3 * Math.PI) / 4]) { const q = p(a, (r - th) / 2, y + 0.02); d.box(q, [r - th, 0.02, 0.03], { M: ry(-a), mi: c.dmi(c.C.trim, 0.02) }); }
}
function plankDoor(c, op) {
  const { d, FL } = c, z = FL + (op.z ?? 0), x0 = op.x - op.w / 2, x1 = op.x + op.w / 2, n = Math.max(4, Math.round(op.w / 0.14)), pw = (x1 - x0) / n, mi = c.dmi(c.C.door || '#6a4630', 0.12), iron = c.dmi('#2e2c30', 0.03);
  for (let i = 0; i < n; i++) bx(d, x0 + i * pw + 0.006, x0 + (i + 1) * pw - 0.006, -0.002, 0.026, z + 0.01, z + op.h - 0.01, mi, { va: d.u(-1, 1), bevel: 0.005 });
  for (const zz of [z + 0.4, z + op.h - 0.45]) { bx(d, x0 + 0.04, x1 - 0.04, -0.03, -0.002, zz - 0.07, zz + 0.07, mi, { va: -0.7 }); bx(d, x0 + 0.02, x0 + 0.42, -0.04, -0.03, zz - 0.025, zz + 0.025, iron); }
  bx(d, x1 - 0.17, x1 - 0.1, -0.06, -0.02, z + op.h * 0.48, z + op.h * 0.53, iron);
}
function timbers(c, o) {
  const { d, hw, hf, FL } = c, mi = c.dmi(c.C.timber || '#5a3a2a', 0.07), y0 = -0.045, y1 = -0.002, zA = FL + o.sh0 - 0.12, zT = c.wallTop;
  const T = (x0, x1, z0, z1) => bx(d, x0, x1, y0, y1, z0, z1, mi, { bevel: 0.006, va: d.u(-0.6, 0.6) });
  const brace = (xa, za, xb, zb) => { const L = Math.hypot(xb - xa, zb - za); d.box(V((xa + xb) / 2, (y0 + y1) / 2, (za + zb) / 2), [L, y1 - y0, 0.15], { M: ry(-Math.atan2(zb - za, xb - xa)), mi, va: d.u(-0.6, 0.6) }); };
  T(-hf, -hf + 0.2, zA, zT); T(hf - 0.2, hf, zA, zT);
  for (let k = 1; k < o.n; k++) T(-hf, hf, FL + o.sh0 + (k - 1) * o.sh - 0.12, FL + o.sh0 + (k - 1) * o.sh + 0.1);
  if (c.fr.kind !== 'gable') T(-hf, hf, zT - 0.62, zT - 0.42); else T(-hf, hf, zT - 0.2, zT);
  for (let i = 1; i < o.nS; i++) { const x = -hw + i * o.slotW; T(x - 0.09, x + 0.09, zA, zT - 0.2); }
  // braces beside the windows (where a panel has room), one sill rail per upper floor
  for (let k = 1; k < o.n; k++) {
    const zf = FL + o.sh0 + (k - 1) * o.sh + 0.1, zh = Math.min(zf + o.sh - 0.25, k === o.n - 1 && c.fr.kind !== 'gable' ? zT - 0.62 : zf + o.sh - 0.22);
    T(-hf, hf, zf + 0.22, zf + 0.33);
    for (let i = 0; i < o.nS; i++) {
      const xa = -hw + i * o.slotW + (i ? 0.09 : 0.2), xb = -hw + (i + 1) * o.slotW - (i < o.nS - 1 ? 0.09 : 0.2);
      const free = (xx0, xx1) => !c.busy(xx0, xx1, zf + 0.33, zh, 0.02);
      if (free(xa, xa + 0.5)) brace(xa + 0.06, zf + 0.33, xa + 0.5, zh - 0.05);
      if (free(xb - 0.5, xb)) brace(xb - 0.06, zf + 0.33, xb - 0.5, zh - 0.05);
    }
  }
  if (c.fr.kind === 'gable') {   // king post, collar and two struts in the gable
    const r = c.fr.rise, H = c.H; T(-0.08, 0.08, H, H + r - 0.25);
    const zc = H + r * 0.45, xc = hf * (1 - 0.45) - 0.15; T(-xc, xc, zc - 0.07, zc + 0.07);
    brace(-hf * 0.75, H + 0.05, -0.1, H + r * 0.42); brace(hf * 0.75, H + 0.05, 0.1, H + r * 0.42);
  }
}
function ivyInto(c, side) {
  const { d, hf, R } = c, sx = side === 'R' ? 1 : -1, e = sx * (hf - 0.04), hI = Math.min(c.wallTop - 0.6, 2.6 + R() * 3.2), dk = c.dmi('#3f6a35', 0.09), lt = c.dmi('#5f8a45', 0.08), st = c.dmi('#4a3a28', 0.05);
  let placed = 0;
  for (let i = 0; i < 220 && placed < 150; i++) {
    const z = 0.1 + Math.pow(R(), 0.8) * hI, wz = 1.05 * (1 - 0.55 * Math.pow(z / hI, 2)) + 0.12, x = e - sx * R() * wz;
    if (c.busy(x - 0.08, x + 0.08, z - 0.08, z + 0.08, 0.06)) continue;
    d.ico(V(x, -0.07 - R() * 0.07, z), 0.075 + R() * 0.055, { mi: R() < 0.55 ? dk : lt, scale: [1, 0.5, 0.85], jit: 0.18 }); placed++;
  }
  for (let k = 0; k < 2; k++) { const pts = []; let x = e - sx * (0.15 + 0.3 * k); for (let z = 0.0; z < hI * (0.7 + 0.2 * k); z += 0.45) { pts.push(V(x, -0.04, z)); x -= sx * (R() - 0.35) * 0.25; if (c.busy(x - 0.05, x + 0.05, z, z + 0.45, 0.02)) break; } if (pts.length > 1) d.tube(pts, 0.018, { seg: 4, mi: st }); }
}
function postersInto(c, n) {
  const { d, R, FL } = c, paper = ['#efe6cf', '#e6d9b8', '#f2ead8', '#d9c9a0'], ink = c.dmi('#3a302a', 0.03), red = c.dmi('#9c3a2e', 0.04);
  for (let k = 0, tries = 0; k < n && tries < 40; tries++) {
    const w = 0.38 + R() * 0.12, h = w * (1.3 + R() * 0.15), x = lerp(-c.hw + 0.35, c.hw - 0.35, R()), z = FL + 1.15 + R() * 0.7, a = (R() - 0.5) * 0.12;
    if (c.busy(x - w / 2, x + w / 2, z - h / 2, z + h / 2, 0.06)) continue;
    c.extraBusy = (c.extraBusy || []).concat([[x - w / 2 - 0.05, x + w / 2 + 0.05, z - h / 2 - 0.05, z + h / 2 + 0.05]]);
    const P = (u, v, y) => V(x + u * Math.cos(a) - v * Math.sin(a), y, z + u * Math.sin(a) + v * Math.cos(a)), torn = R() < 0.5;
    d.poly(torn ? [P(-w / 2, -h / 2, -0.012), P(w / 2 - 0.12, -h / 2, -0.012), P(w / 2, -h / 2 + 0.1, -0.012), P(w / 2, h / 2, -0.012), P(-w / 2, h / 2, -0.012)] : [P(-w / 2, -h / 2, -0.012), P(w / 2, -h / 2, -0.012), P(w / 2, h / 2, -0.012), P(-w / 2, h / 2, -0.012)], c.dmi(pickR(R, paper), 0.03), d.u(-0.4, 0.4));
    const band = R() < 0.5 ? red : ink;
    // (round 10) c.calm: a quieter bill (the same random draws, so nothing else on the house moves): a muted band and two
    // soft broad lines in a pale ink instead of a dark band and four crisp lines
    const cb = c.calm ? c.dmi(band === red ? '#b88a7a' : '#8a8078', 0.02) : band, ci = c.calm ? c.dmi('#a89c8c', 0.02) : ink;
    d.poly([P(-w / 2 + 0.04, h / 2 - 0.16, -0.015), P(w / 2 - 0.04, h / 2 - 0.16, -0.015), P(w / 2 - 0.04, h / 2 - 0.05, -0.015), P(-w / 2 + 0.04, h / 2 - 0.05, -0.015)], cb, 0);
    for (let j = 0; j < 4; j++) { const v = h / 2 - 0.26 - j * 0.09, lw = (w - 0.12) * (j === 3 ? 0.55 : 0.85 + 0.15 * R()); if (c.calm && (j === 1 || j === 3)) continue;
      const th = c.calm ? 0.03 : 0.015; d.poly([P(-lw / 2, v - th, -0.015), P(lw / 2, v - th, -0.015), P(lw / 2, v + th, -0.015), P(-lw / 2, v + th, -0.015)], ci, 0); }
    k++;
  }
}
function patchesInto(c, n) {   // stucco fallen off: the brick under it
  const { d, R } = c, br = c.dmi('#a0604a', 0.06), br2 = c.dmi('#8a4c3c', 0.05), mo = c.dmi('#d8cbb6', 0.03);
  for (let k = 0, tries = 0; k < n && tries < 40; tries++) {
    const rr = 0.3 + R() * 0.3, x = lerp(-c.hw + 0.5, c.hw - 0.5, R()), z = lerp(0.5, c.wallTop - 0.9, R());
    if (c.busy(x - rr, x + rr, z - rr * 0.7, z + rr * 0.7, 0.05)) continue;
    const pts = []; for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2, q = rr * (0.7 + 0.35 * R()); pts.push(V(x + Math.cos(a) * q, -0.006, z + Math.sin(a) * q * 0.62)); }
    d.poly(pts, mo, 0);
    for (let r = 0; r < 4; r++) for (let j = 0; j < 3; j++) { const bx0 = x - rr * 0.6 + j * 0.24 + (r % 2) * 0.12, bz = z - rr * 0.35 + r * 0.095; if (Math.hypot((bx0 + 0.1 - x) / rr, (bz - z) / (rr * 0.6)) > 0.75) continue; d.poly([V(bx0, -0.009, bz), V(bx0 + 0.2, -0.009, bz), V(bx0 + 0.2, -0.009, bz + 0.075), V(bx0, -0.009, bz + 0.075)], R() < 0.5 ? br : br2, d.u(-0.6, 0.6)); }
    k++;
  }
}

// ------------------------------------------------------------------ oriel and iron balcony (with the house: they collide)
function orielInto(c, x, z0, z1) {
  const { b } = c, w = 1.75, p = 0.55, x0 = x - w / 2, x1 = x + w / 2, T = SLOT.trim, A = SLOT.accent;
  bx(b, x0, x1, -p, 0.0, z0, z0 + 0.12, T, { bevel: 0.01 });                     // floor
  bx(b, x0 - 0.06, x1 + 0.06, -p - 0.06, 0.0, z1, z1 + 0.14, T, { bevel: 0.012 }); // cap
  bx(b, x0 - 0.1, x1 + 0.1, -p - 0.1, 0.0, z1 + 0.14, z1 + 0.22, SLOT.roof, { bevel: 0.012 });
  bx(b, x0, x1, -p, -p + 0.04, z0 + 0.12, z0 + 0.62, A, { bevel: 0.008 });          // panel under the windows
  for (const xx of [x0, x1]) bx(b, xx - (xx === x0 ? 0 : 0.08), xx + (xx === x0 ? 0.08 : 0), -p, 0, z0 + 0.12, z1, T);
  bx(b, x0, x1, -p, -p + 0.08, z0 + 0.62, z0 + 0.7, T);
  const gz0 = z0 + 0.7, gz1 = z1 - 0.06;
  b.poly([V(x0 + 0.08, -p + 0.03, gz0), V(x1 - 0.08, -p + 0.03, gz0), V(x1 - 0.08, -p + 0.03, gz1), V(x0 + 0.08, -p + 0.03, gz1)], SLOT.glass, 0);
  b.poly([V(x0 + 0.3, -p + 0.025, gz0), V(x0 + 0.48, -p + 0.025, gz0), V(x0 + 0.95, -p + 0.025, gz1), V(x0 + 0.77, -p + 0.025, gz1)], SLOT.refl, 0);
  for (const xx of [x - w / 6, x + w / 6]) bx(b, xx - 0.04, xx + 0.04, -p - 0.01, -p + 0.03, gz0, gz1, T);
  bx(b, x0 + 0.08, x1 - 0.08, -p - 0.01, -p + 0.03, (gz0 + gz1) / 2 + 0.15, (gz0 + gz1) / 2 + 0.2, T);
  for (const xx of [x0, x1]) b.poly([V(xx, -p + 0.08, gz0), V(xx, -0.05, gz0), V(xx, -0.05, gz1), V(xx, -p + 0.08, gz1)], SLOT.glass, 0);
  for (const xx of [x0 + 0.18, x1 - 0.18]) { b.box(V(xx, -p / 2 + 0.02, z0 - 0.28), [0.14, p - 0.06, 0.12], { mi: T, bevel: 0.01 }); b.box(V(xx, -0.1, z0 - 0.5), [0.14, 0.2, 0.36], { mi: T, bevel: 0.01 }); }
  c.ex.shades.push({ x0: x0 - 0.06, x1: x1 + 0.06, z: z0 - 0.02, h: 0.7, op: 0.36 });
}
function balconyInto(c, x0, x1, zf) {
  const { b } = c, p = 0.85, iron = c.mmi('#26262c', 0.03);
  bx(b, x0, x1, -p, 0.0, zf - 0.14, zf, SLOT.stone, { bevel: 0.015 });
  for (const [zz, th] of [[zf + 0.96, 0.05], [zf + 0.14, 0.04]]) { bx(b, x0 + 0.03, x1 - 0.03, -p + 0.02, -p + 0.06, zz - th / 2, zz + th / 2, iron); for (const xx of [x0 + 0.03, x1 - 0.07]) bx(b, xx, xx + 0.04, -p + 0.02, -0.02, zz - th / 2, zz + th / 2, iron); }
  const n = Math.round((x1 - x0) / 0.13); for (let i = 0; i <= n; i++) { const xx = lerp(x0 + 0.05, x1 - 0.05, i / n); bx(b, xx - 0.012, xx + 0.012, -p + 0.03, -p + 0.055, zf, zf + 0.96, iron); }
  for (const xx of [x0 + 0.05, x1 - 0.05]) for (let i = 1; i < 5; i++) { const yy = -p + (i * p) / 5; bx(b, xx - 0.012, xx + 0.012, yy - 0.012, yy + 0.012, zf, zf + 0.96, iron); }
  const nb = Math.max(2, Math.round((x1 - x0) / 1.3)), L = Math.hypot(0.68, 0.5), a = Math.atan2(0.5, 0.68);
  for (let i = 0; i < nb; i++) { const xx = lerp(x0 + 0.2, x1 - 0.2, i / (nb - 1)); b.box(V(xx, -0.36, zf - 0.39), [0.07, L, 0.07], { M: rx(-a), mi: iron }); bx(b, xx - 0.04, xx + 0.04, -0.06, 0.0, zf - 0.7, zf - 0.56, iron); }
  c.ex.shades.push({ x0, x1, z: zf - 0.15, h: 0.75, op: 0.34 });
}

// ------------------------------------------------------------------ the house
export function facadeHouse(seed, spec = {}) {
  const R = rng(seed * 31 + 7), s = Object.assign({}, spec);
  const material = s.material || pickR(R, ['brick', 'stucco', 'clap', 'stone']), roof = s.roof || 'parapet';
  const { n, sh, FL, sh0, H } = dims(Object.assign({}, s, { roof }));
  const W = s.W ?? 5.2, D = s.D ?? 9, hw = W / 2, hf = hw + 0.06, Pal = PALETTES[material] || PALETTES.clap, wall = pickR(R, Pal.wall);
  const C = Object.assign({ wall, side: shade(wall, 0.84), trim: pickR(R, Pal.trim), stone: Pal.stone, shutter: pickR(R, SHUTTERS), door: pickR(R, DOORS), roof: pickR(R, roofCols(roof, material)),
    curtain: pickR(R, CURTAINS), dark: material === 'brick' || material === 'brownstone' ? '#3a2c28' : '#4a3a30', accent: pickR(R, ['#3f5a49', '#2c2a2e', '#5a3a2a', '#3a4a5a']), plank: '#8f8478', joist: '#4f4540',
    timber: pickR(R, PALETTES.halftimber.timber), chimney: pickR(R, ['#8f4a3a', '#9a5a46', '#7a4a3e', '#a89a88']) }, s.colors || {});
  if (!C.post) C.post = C.trim;
  // windows: style, shutters, columns
  const ws = Object.assign({ style: material === 'halftimber' ? 'casement' : pickR(R, ['sash', 'sash', 'multi', 'arched', 'shuttered']) }, s.win || {}), style = ws.style;
  const ww = ws.w ?? (style === 'multi' ? 1.0 : style === 'casement' ? 0.8 : style === 'arched' ? 0.86 : 0.92);
  let shut = ws.shutters ?? (style === 'shuttered' || style === 'casement' || (style === 'sash' && R() < 0.45));
  const per = material === 'halftimber' ? 2.4 : shut ? 2 * ww + 0.5 : ww + 0.78;
  const nS = Math.max(1, Math.min(5, s.cols ?? Math.floor((W - 0.3) / per))), slotW = W / nS, xs = Array.from({ length: nS }, (_, i) => -hw + (i + 0.5) * slotW);
  if (shut && slotW < (material === 'halftimber' ? 3.2 : 2 * ww + 0.42)) shut = false;
  const arched = style === 'arched', nx = style === 'multi' ? 3 : 2, nz = style === 'multi' || style === 'casement' ? 3 : 2;
  const winH0 = Math.min(arched ? 1.7 : 1.85, sh0 - (arched ? 1.55 : 1.2)), winH = Math.min(1.8, sh - (arched ? 1.55 : 1.25));
  // roof -> the front outline western.building() draws
  let front, rise = s.rise ?? 0;
  if (roof === 'false') { const t = H + (s.falseH ?? 1.45 + R() * 0.6), k = W >= 6.5 && R() < 0.5 ? 'step3' : R() < 0.55 ? 'step' : 'flat';
    front = k === 'step3' ? { kind: 'step3', top: t + 0.7, mid: W * 0.34, mid2: W * 0.15, step: 0.35 } : k === 'step' ? { kind: 'step', top: t + 0.45, mid: W * 0.5, step: 0.45 } : { kind: 'flat', top: t }; }
  else if (roof === 'parapet') front = { kind: 'flat', top: H + (s.parapet ?? 0.45 + R() * 0.3) };
  else if (roof === 'gable') { rise = s.rise ?? W * (0.32 + R() * 0.14); front = { kind: 'gable', rise }; }
  else { front = { kind: 'flat', top: H }; if (!rise) rise = roof === 'shed' ? Math.min(2.2, W * (0.18 + R() * 0.1)) : roof === 'hip' ? 1.6 + R() * 1.0 : 2.4 + R() * 1.0; }
  const topIsEave = front.kind === 'flat' && front.top === H;
  // openings
  const ops = [], deco = { arches: [], planks: [] };
  const ds = Object.assign({ style: material === 'halftimber' ? pickR(R, ['plank', 'arched', 'single']) : pickR(R, ['single', 'single', 'double', 'glazed', 'arched', 'plank']) }, s.door || {});
  let shopX = null, disp = null;
  if (s.shop) {
    const sd = s.shop.door ?? (R() < 0.5 ? -hw + 0.95 : hw - 0.95), a = sd < 0 ? sd + 1.0 : -hw + 0.42, cc = sd < 0 ? hw - 0.42 : sd - 1.0, dwid = cc - a - 0.22;
    ops.push({ k: 'door', x: sd, z: 0, w: 1.1, h: 2.35, glass: true, transom: true });
    disp = { k: 'display', x: (a + cc) / 2, z: 0.85, w: dwid, h: 1.6, nx: Math.max(2, Math.round(dwid / 0.75)), curtain: false }; ops.push(disp); shopX = sd;
  } else {
    const dw = ds.w ?? (ds.style === 'double' ? 1.5 : ds.style === 'plank' ? 1.1 : 1.05), dh = ds.style === 'arched' ? 2.2 : ds.style === 'double' ? 2.5 : 2.4;
    const dx = ds.x ?? (nS === 1 ? 0 : nS % 2 === 1 && R() < 0.4 ? xs[(nS - 1) / 2] : R() < 0.5 ? xs[0] : xs[nS - 1]);
    const dop = { k: 'door', x: dx, z: 0, w: dw, h: dh, double: ds.style === 'double', glass: ds.style === 'glazed', transom: ds.transom ?? (ds.style !== 'arched' && ds.style !== 'plank' && R() < 0.7) };
    ops.push(dop); if (ds.style === 'arched') { dop._arch = true; deco.arches.push(dop); } if (ds.style === 'plank') deco.planks.push(dop);
    for (const x of xs) { const sw = shut ? ww * 0.5 + 0.11 : 0; if (Math.abs(x - dx) < dw / 2 + ww / 2 + sw + 0.35) continue;
      const op = { k: 'win', x, z: 0.55, w: ww, h: winH0, nx, nz, shutters: shut }; if (arched) { op._arch = true; deco.arches.push(op); } ops.push(op); }
  }
  // upper floors (the first one may carry an oriel or an iron balcony)
  const bayI = s.bay && n > 1 ? Math.floor((nS - 1) / 2) : -1, balI = s.balcony && n > 1 && bayI < 0 ? (nS % 2 ? (nS - 1) / 2 : -1) : -2;
  for (let k = 1; k < n; k++) for (let i = 0; i < nS; i++) {
    const zf = sh0 + (k - 1) * sh, x = xs[i];
    if (k === 1 && i === bayI) continue;
    if (k === 1 && (balI === -1 || i === balI) && s.balcony) { ops.push({ k: 'door', x, z: zf + 0.06, w: Math.min(ww + 0.12, slotW - 0.4), h: Math.min(2.3, sh - 0.5), glass: true, flowers: false }); continue; }
    const op = { k: 'win', x, z: zf + 0.5, w: ww, h: winH, nx, nz, shutters: shut };
    if (arched && !(k === n - 1 && topIsEave)) { op._arch = true; deco.arches.push(op); }
    ops.push(op);
  }
  if (roof === 'gable' && material !== 'halftimber' && W >= 4.4) ops.push({ k: 'win', x: 0, z: H - FL + rise * 0.2, w: 0.7, h: 0.72, nx: 2, nz: 1, curtain: false, shutters: false, flowers: false });
  // signs: in the false front, or a board over the ground floor
  const signs = (s.signs || []).slice(), sg = s.shop || s.sign;
  if (sg && sg.text) {
    if (roof === 'false') { const low = segsOf(front, hf, H).reduce((m, q) => Math.min(m, q[2]), 99), h = Math.min(0.8, low - 0.5 - H - 0.28); signs.push(Object.assign({ x: 0, z: H + 0.19 + h / 2, w: W - 0.8, h, bg: '#2c3a34', fg: '#efdca8', line: '#c9a85a' }, sg, { text: sg.text })); }
    else signs.push(Object.assign({ x: 0, z: FL + 3.38, w: W - 0.9, h: 0.55, bg: '#2c3a34', fg: '#efdca8', line: '#c9a85a' }, sg, { text: sg.text }));
  }
  const siding = material === 'clap' ? 'clap' : material === 'batten' ? 'batten' : 'stucco';
  const belt = material === 'halftimber' ? [] : Array.from({ length: n - 1 }, (_, k) => sh0 + k * sh).filter(() => R() < 0.75).concat(roof === 'false' ? [H - FL] : []);
  const bspec = Object.assign({ W, D, H, FL, front, siding, belt, quoins: (material === 'stone' || material === 'brick' || material === 'stucco') && R() < 0.35, capDark: R() < 0.4, colors: C,
    porch: s.porch || { P: 0, kind: 'none' }, openings: ops, signs, noFlowers: s.flowers === 'none', lamp: s.lamp, pipe: s.pipe, detail: s.detail }, s.base || {});
  const house = building(seed, bspec), c = context(seed, bspec, house, C);
  c.rise = rise; c.calm = !!s.calm;   // (round 10) spec.calm: quieter handbills and wall texture (opt-in, nothing else changes)
  const decalKind = material === 'brick' ? 'brick' : material === 'stone' ? 'stone' : material === 'brownstone' ? 'brownstone' : null;
  c.ex.decalKind = decalKind;
  // roofs the front does not draw, chimneys on them
  let chim = null;
  if (roof === 'sidegable') chim = roofSide(c, s.dormers ?? (R() < 0.4 ? Math.max(1, Math.min(2, Math.floor(W / 3))) : 0)).chim;
  else if (roof === 'hip') chim = roofHip(c).chim;
  else if (roof === 'mansard') chim = roofMansard(c).chim;
  else if (roof === 'shed') chim = roofShed(c, { tilt: siding === 'clap' ? 0.024 : 0, bh: siding === 'clap' ? 0.24 : 0.6, jit: siding === 'clap' ? 0.35 : 0.08 }).chim;
  else if (roof === 'gable') chim = [[0, D * 0.62, H + rise * 0.55, H + rise + 0.85]];
  else { const t = Math.max(...c.segs.map((q) => q[2])); chim = [[hw - 0.65, 1.7, H - 0.3, t + 0.75], [-hw + 0.65, 1.7, H - 0.3, t + 0.75]]; }
  const nCh = s.chimneys ?? (roof === 'false' ? 0 : R() < 0.7 ? 1 : 0);
  const c0 = Math.floor(R() * chim.length); for (let i = 0; i < Math.min(nCh, chim.length); i++) { const [x, y, z0, z1] = chim[(c0 + i) % chim.length]; chimneyInto(c, x, y, z0, z1); }
  // the wall texture (around the openings), the ground floor in stone under a half-timbered house
  if (decalKind) c.ex.decals.push({ kind: decalKind, rects: c.segs.map(([x0, x1, top]) => [x0, x1, 0, top]), tris: front.kind === 'gable' ? [[[-hf, H], [hf, H], [0, H + rise]]] : [], holes: c.holes, calm: c.calm });
  if (material === 'halftimber') { c.ex.decals.push({ kind: 'stone', rects: [[-hf, hf, 0, FL + sh0 - 0.12]], holes: c.holes, calm: c.calm }); timbers(c, { n, sh, sh0, nS, slotW }); }
  // oriel / balcony
  if (bayI >= 0) orielInto(c, xs[bayI], FL + sh0 + 0.25, FL + sh0 + sh - 0.45);
  if (s.balcony && n > 1) { const x0 = balI === -1 ? -hw + 0.25 : xs[balI] - Math.min(1.1, slotW / 2), x1 = balI === -1 ? hw - 0.25 : xs[balI] + Math.min(1.1, slotW / 2); balconyInto(c, x0, x1, FL + sh0 + 0.06); }
  // the shop's awning over its display window
  if (disp && s.awning !== false && (s.awning || R() < 0.6)) {
    const ao = Object.assign({ stripe: R() < 0.7, cols: [pickR(R, ['#b8423a', '#3f6a4a', '#3a5a8a', '#8a5a3a', '#6a4a7a']), '#efe6d0'] }, s.awning || {});
    const aw = shopAwning(seed + 5, { w: disp.w + 0.3, d: ao.d ?? 1.1, drop: ao.drop ?? 0.5, cols: ao.stripe ? ao.cols : [ao.cols[0], shade(ao.cols[0], 0.88)] }), off = V(disp.x, -0.02, FL + disp.z + disp.h + 0.45);
    mergeMB(c.b, c.mats, aw[0], aw[1], off);
    for (const shd of aw[2].shades) c.ex.shades.push(Object.assign({}, shd, { x0: shd.x0 + off.x, x1: shd.x1 + off.x, z: shd.z + off.z }));
  }
  // surface detail
  for (const op of deco.arches) { const z1 = FL + op.z + op.h + (op.k === 'door' ? 0.15 : 0.15) + 0.06, r = op.w / 2 + 0.2; archHood(c, op.x, z1, r, 0.13, { fan: op.k === 'door', ring: decalKind || material === 'stucco' ? C.stone : C.trim }); }
  for (const op of deco.planks) plankDoor(c, op);
  if (roof === 'sidegable' || roof === 'hip') { const g = c.dmi('#4c4a50', 0.04); c.d.cyl(V(-hw - 0.42, -0.4, H - 0.02), V(hw + 0.42, -0.4, H - 0.02), 0.055, null, { seg: 6, mi: g, smooth: true }); }
  if (s.posters ?? (R() < 0.35 ? 1 + Math.floor(R() * 2) : 0)) postersInto(c, s.posters ?? 1 + Math.floor(R() * 2));
  if (material === 'stucco') patchesInto(c, s.patches ?? Math.floor(R() * 3));
  const ivy = s.ivy ?? (R() < 0.25 ? (R() < 0.5 ? 'L' : 'R') : false); if (ivy) ivyInto(c, ivy);
  c.ex.spec = { material, roof, n, sh, sh0, FL, H, W };
  return finish(c);
}

// ------------------------------------------------------------------ dressing for a house built with western.building()
export function dressBuilding(seed, bspec, house, dress = {}) {
  const c = context(seed, bspec, house, bspec.colors), R = c.R; c.calm = !!dress.calm;   // (round 10) dress.calm: as spec.calm
  if (dress.material && TILE[dress.material]) c.ex.decals.push({ kind: dress.material, rects: c.segs.map(([x0, x1, top]) => [x0, x1, 0, top]), tris: c.fr.kind === 'gable' ? [[[-c.hf, c.H], [c.hf, c.H], [0, c.H + c.fr.rise]]] : [], holes: c.holes, calm: c.calm });
  if (dress.roof) { c.rise = dress.rise ?? (dress.roof === 'hip' ? 1.8 : 2.6); const r = dress.roof === 'hip' ? roofHip(c) : roofSide(c, dress.dormers || 0); for (let i = 0; i < (dress.chimneys || 0); i++) chimneyInto(c, ...r.chim[i % r.chim.length]); }
  else if (dress.chimneys) { const t = Math.max(...c.segs.map((q) => q[2])); for (let i = 0; i < dress.chimneys; i++) chimneyInto(c, (i ? -1 : 1) * (c.hw - 0.7), 1.8 + i * 2.5, c.H - 0.3, t + 0.6 + 0.3 * R()); }
  for (let i = 0; i < (dress.pipes || 0); i++) { const t = Math.max(...c.segs.map((q) => q[2])), rs = bspec.roof === 'gable' ? (bspec.rise ?? 2.2) : 0; stovepipeInto(c, (i % 2 ? -1 : 1) * (c.hw * 0.45 + 0.3 * R()), 3.2 + i * 2.2, c.H - 0.2, Math.max(t, c.H + rs * 0.6) + 0.9 + 0.3 * R()); }
  for (const i of dress.arches || []) { const op = c.ops[i]; if (op) archHood(c, op.x, c.FL + (op.z ?? 0) + op.h + 0.21, op.w / 2 + 0.2, 0.13, { fan: op.k === 'door', ring: (bspec.colors || {}).stone }); }
  if (dress.posters) postersInto(c, dress.posters);
  if (dress.patches) patchesInto(c, dress.patches);
  if (dress.ivy) ivyInto(c, dress.ivy);
  return finish(c);
}

// ------------------------------------------------------------------ placing (house + deco + signs + shades + texture decals)
export function placeFacade(W, parent, name, house, pos, rotDeg = 0, o = {}) {
  const [b, mats, ex] = house, rz = (rotDeg * Math.PI) / 180;
  W.add(b, mats, Object.assign({ pos, rotZ: rz, objR: 0, name }, o));
  if (ex.deco) W.add(ex.deco[0], ex.deco[1], { pos, rotZ: rz, objR: 0, clip: false, name: name + 'Deco' });
  const g = addSigns(parent, ex, pos, rotDeg);
  for (const dc of ex.decals || []) g.add(decalMesh(dc));
  return ex;
}

// ------------------------------------------------------------------ a varied row
const STYLES = {
  east: { materials: ['brick', 'brick', 'stone', 'brownstone', 'stucco', 'stucco', 'halftimber', 'clap'], roofs: ['parapet', 'parapet', 'sidegable', 'mansard', 'hip', 'gable'], storeys: [2, 3], FL: 0.56 },
  west: { materials: ['clap', 'clap', 'batten', 'brick', 'stucco', 'stone'], roofs: ['false', 'false', 'parapet', 'gable', 'hip', 'shed'], storeys: [1, 2], FL: 0.3 },
};
const OK_ROOF = { halftimber: ['gable', 'sidegable', 'hip'], brownstone: ['parapet', 'mansard', 'hip'], batten: ['false', 'gable', 'shed', 'parapet'], clap: ['false', 'gable', 'sidegable', 'hip', 'shed', 'parapet'] };
const silhouette = (sp) => dims(sp).H + (sp.roof === 'mansard' ? 2.6 : sp.roof === 'false' ? 1.6 : sp.roof === 'parapet' ? 0.6 : sp.roof === 'shed' ? 1.0 : 2.0);
export function variedRow(seed, slots, opts = {}) {
  const st = Object.assign({}, STYLES[opts.style || 'east'], opts), R = rng(seed * 17 + 3), out = [];
  slots.forEach((sl, i) => {
    let best = null, bestScore = -1;
    for (let tr = 0; tr < 80 && bestScore < 3.5; tr++) {
      const material = sl.material ?? pickR(R, st.materials), okR = st.roofs.filter((r) => !OK_ROOF[material] || OK_ROOF[material].includes(r));
      const roof = sl.roof ?? pickR(R, okR.length ? okR : st.roofs);
      const storeys = sl.storeys ?? st.storeys[0] + Math.floor(R() * (st.storeys[1] - st.storeys[0] + 1)), storeyH = sl.storeyH ?? +(2.9 + R() * 0.55).toFixed(2);
      const cand = Object.assign({ FL: st.FL }, sl, { material, roof, storeys, storeyH }), hS = silhouette(cand), p = out[i - 1], q = out[i - 2];
      const score = !p ? 3 : (p.material !== material) + (p.roof !== roof) + (Math.abs(p._h - hS) >= 0.8) + (!q || q.material !== material ? 0.5 : 0);
      if (score > bestScore) { best = cand; best._h = hS; bestScore = score; }
    }
    if (opts.extras !== false) {
      if (best.ivy === undefined && R() < 0.22) best.ivy = R() < 0.5 ? 'L' : 'R';
      if (best.bay === undefined && !best.shop && best.storeys > 1 && R() < 0.22) best.bay = true;
      else if (best.balcony === undefined && best.storeys > 1 && (opts.style || 'east') === 'east' && R() < 0.2) best.balcony = true;
    }
    best.seed = sl.seed ?? Math.floor(seed * 100 + i * 7 + 1);
    if (opts.calm && best.calm === undefined) best.calm = true;   // (round 10) opts.calm: every house of the row calm
    out.push(best);
  });
  return out;
}
