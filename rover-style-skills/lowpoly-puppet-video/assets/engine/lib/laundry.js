// (round 10, helper A) laundry on a line: real clothes in the flat low-poly look, readable at 960 wide.
//
//   laundryLine(parent, at, pieces, T3, { margin, gap, sway }) -> { group, update(t), spans }
//     at(t)   -> Blender point on the line, t 0..1 (lib/shack.js washLine's third return value: { at })
//     pieces  -> list of kinds or { kind, t?, s?, col?: [c0, c1, c2], ph? }:
//                'shirt'     a work shirt hung by the shoulders: sleeves hanging free, a collar, a button placket
//                'longjohns' long johns (drawers) hung by the waistband: two legs, cuffs, a button flap
//                'sheet'     a sheet folded over the line, sagging between three pegs, a turned hem
//                'blanket'   a grey wool blanket with two dark stripes near the ends
//                'trousers'  trousers hung by the cuffs (upside down): two legs, the seat and the waistband below
//                'towel'     a small towel with two stripes
//              s scales the piece's width; col overrides its colours; t places its centre (else they are packed in
//              order, `gap` apart, centred on the line between `margin`s; a piece that does not fit is dropped, with a
//              console warning). spans: [{ kind, t0, t1 }] (what was hung where).
//     update(t): a gentle sway about the line on twos (each piece its own phase).
//
// Each piece is a pivot on the line (turned along it) holding flat panels sliced into vertical strips: alternate strips
// step a centimetre toward / away from the camera, so the flat-shaded cloth reads as soft folds. The pieces' top edge
// follows the line's sag (pinned to at(t)) and dips a little between its pegs (the hem follows); small wooden pegs sit on
// the line at each peg point. Shadows on (cast and received). Nothing is registered with the World (like the old flat
// cloths): the pieces hang well above the cast.
import { THREE } from './core.js';

const COLS = {
  shirt: ['#71889f', '#e4dccb', '#5d7189'],
  longjohns: ['#a35c4d', '#86483c', '#e6dcc6'],
  sheet: ['#e2d8c1', '#ebe3d0', '#cbbfa3'],
  blanket: ['#8b9096', '#7c3a33', '#727780'],
  trousers: ['#6b6352', '#534c41', '#7a715e'],
  towel: ['#e9e1ce', '#a5493f', '#d6ccb6'],
};

// panels: [{ pts: [[x, y], ...] convex, mi, dz }], local x along the line, y up (0 = the line, the cloth hangs below);
// pegs: x of the pegs; fold: [amplitude, wavelength]
function shape(kind, s) {
  const P = [], X = (pts) => pts.map(([x, y]) => [x * s, y]);
  const mirror = (pts) => pts.map(([x, y]) => [-x, y]);
  if (kind === 'shirt') {
    const hw = 0.18;
    P.push({ pts: X([[-hw, 0], [hw, 0], [hw, -0.58], [0, -0.62], [-hw, -0.58]]), mi: 0 });                       // the body, a shirt-tail hem
    const sl = [[0.18, 0], [0.27, 0], [0.36, -0.4], [0.24, -0.42], [0.18, -0.14]];                                // a sleeve, hanging and splaying a little
    const cf = [[0.247, -0.385], [0.353, -0.37], [0.36, -0.4], [0.24, -0.42]];                                   // its cuff
    for (const m of [(p) => p, mirror]) { P.push({ pts: X(m(sl)), mi: 0 }); P.push({ pts: X(m(cf)), mi: 2, dz: 0.004 }); }
    P.push({ pts: X([[-0.007, -0.035], [0.007, -0.035], [0.007, -0.6], [-0.007, -0.6]]), mi: 2, dz: 0.004 });   // the placket
    for (const y of [-0.15, -0.27, -0.39, -0.51]) P.push({ pts: X([[-0.011, y + 0.011], [0.011, y + 0.011], [0.011, y - 0.011], [-0.011, y - 0.011]]), mi: 1, dz: 0.008 });
    P.push({ pts: X([[-0.095, 0.004], [0.095, 0.004], [0.006, -0.036], [-0.006, -0.036]]), mi: 1, dz: 0.006 });  // the collar band
    for (const m of [(p) => p, mirror]) P.push({ pts: X(m([[-0.095, 0.004], [-0.004, -0.036], [-0.026, -0.115]])), mi: 1, dz: 0.007 });   // its points
    return { P, pegs: [-0.245 * s, 0.245 * s], fold: [0.011, 0.16] };
  }
  if (kind === 'longjohns') {
    P.push({ pts: X([[-0.21, 0], [0.21, 0], [0.215, -0.23], [0, -0.23], [-0.215, -0.23]]), mi: 0 });               // the seat, to the crotch
    const leg = [[-0.215, -0.23], [-0.004, -0.23], [-0.05, -0.84], [-0.225, -0.84]], cuff = [[-0.049, -0.79], [-0.05, -0.84], [-0.225, -0.84], [-0.224, -0.79]];
    for (const m of [(p) => p, mirror]) { P.push({ pts: X(m(leg)), mi: 0 }); P.push({ pts: X(m(cuff)), mi: 1, dz: 0.004 }); }
    P.push({ pts: X([[-0.21, 0.004], [0.21, 0.004], [0.21, -0.05], [-0.21, -0.05]]), mi: 1, dz: 0.004 });        // the waistband
    P.push({ pts: X([[-0.03, -0.05], [0.03, -0.05], [0.03, -0.2], [-0.03, -0.2]]), mi: 1, dz: 0.004 });          // the button flap
    for (const y of [-0.085, -0.135, -0.18]) P.push({ pts: X([[-0.011, y + 0.011], [0.011, y + 0.011], [0.011, y - 0.011], [-0.011, y - 0.011]]), mi: 2, dz: 0.008 });
    return { P, pegs: [-0.18 * s, 0.18 * s], fold: [0.012, 0.15] };
  }
  if (kind === 'sheet' || kind === 'blanket') {
    const hw = 0.42, H = 0.64;
    P.push({ pts: X([[-hw, 0], [hw, 0], [hw, -H + 0.02], [0, -H], [-hw, -H + 0.02]]), mi: 0 });
    if (kind === 'sheet') {
      P.push({ pts: X([[-hw, 0.004], [hw, 0.004], [hw, -0.085], [-hw, -0.085]]), mi: 1, dz: 0.004 });             // the part folded over the line
      P.push({ pts: X([[-hw, -H + 0.055], [hw, -H + 0.055], [hw, -H + 0.02], [0, -H], [-hw, -H + 0.02]]), mi: 2, dz: 0.004 });   // the turned hem
    } else {
      for (const x0 of [-0.33, 0.25]) P.push({ pts: X([[x0, 0.004], [x0 + 0.08, 0.004], [x0 + 0.08, -H + 0.01], [x0, -H + 0.005]]), mi: 1, dz: 0.004 });   // stripes
      for (const sx of [-1, 1]) P.push({ pts: X([[sx * hw, 0.004], [sx * (hw - 0.03), 0.004], [sx * (hw - 0.03), -H + 0.02], [sx * hw, -H + 0.02]]), mi: 2, dz: 0.004 });   // bound edges
    }
    return { P, pegs: [-0.395 * s, 0, 0.395 * s], fold: [0.016, 0.2] };
  }
  if (kind === 'trousers') {
    const leg = [[-0.215, 0], [-0.075, 0], [-0.004, -0.56], [-0.225, -0.56]], cuff = [[-0.215, 0.004], [-0.075, 0.004], [-0.071, -0.04], [-0.216, -0.04]];
    for (const m of [(p) => p, mirror]) { P.push({ pts: X(m(leg)), mi: 0 }); P.push({ pts: X(m(cuff)), mi: 2, dz: 0.004 }); }
    P.push({ pts: X([[-0.225, -0.56], [0, -0.56], [0.225, -0.56], [0.215, -0.8], [-0.215, -0.8]]), mi: 0 });     // the seat
    P.push({ pts: X([[-0.215, -0.8], [0.215, -0.8], [0.212, -0.85], [-0.212, -0.85]]), mi: 1, dz: 0.004 });     // the waistband (below)
    for (const sx of [-1, 1]) P.push({ pts: X([[sx * 0.14, -0.8], [sx * 0.165, -0.8], [sx * 0.165, -0.855], [sx * 0.14, -0.855]]), mi: 1, dz: 0.008 });   // belt loops
    return { P, pegs: [-0.145 * s, 0.145 * s], fold: [0.01, 0.13] };
  }
  // towel
  const hw = 0.18, H = 0.46;
  P.push({ pts: X([[-hw, 0], [hw, 0], [hw, -H], [-hw, -H]]), mi: 0 });
  for (const [a, b] of [[-0.33, -0.36], [-0.385, -0.405]]) P.push({ pts: X([[-hw, a], [hw, a], [hw, b], [-hw, b]]), mi: 1, dz: 0.004 });
  P.push({ pts: X([[-hw, 0.004], [hw, 0.004], [hw, -0.03], [-hw, -0.03]]), mi: 2, dz: 0.004 });
  return { P, pegs: [-0.155 * s, 0.155 * s], fold: [0.009, 0.12] };
}

// the top / bottom of a convex polygon at x
function span(pts, x) {
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[(i + 1) % pts.length];
    if (Math.abs(x1 - x0) < 1e-9) { if (Math.abs(x - x0) < 1e-7) { lo = Math.min(lo, y0, y1); hi = Math.max(hi, y0, y1); } continue; }
    if ((x - x0) * (x - x1) <= 1e-12) { const y = y0 + ((y1 - y0) * (x - x0)) / (x1 - x0); lo = Math.min(lo, y); hi = Math.max(hi, y); }
  }
  return [lo, hi];
}

function pieceGeometry(P, off, fold, step = 0.06) {
  const nm = Math.max(...P.map((p) => p.mi)) + 1, buf = Array.from({ length: nm }, () => []);
  for (const { pts, mi, dz = 0 } of P) {
    const xs0 = pts.map((p) => p[0]), x0 = Math.min(...xs0), x1 = Math.max(...xs0), xs = new Set(xs0);
    for (let x = Math.ceil(x0 / step) * step; x < x1; x += step) xs.add(+x.toFixed(6));
    const xsS = [...xs].filter((x) => x >= x0 - 1e-9 && x <= x1 + 1e-9).sort((a, b) => a - b);
    const vtx = (x, y) => [x, y + off(x), dz + fold(x)];
    for (let i = 0; i + 1 < xsS.length; i++) {
      const xa = xsS[i], xb = xsS[i + 1]; if (xb - xa < 1e-6) continue;
      const [la, ha] = span(pts, xa + 1e-7), [lb, hb] = span(pts, xb - 1e-7); if (!isFinite(la) || !isFinite(lb)) continue;
      const A = vtx(xa, ha), B = vtx(xa, la), C = vtx(xb, lb), D = vtx(xb, hb);
      buf[mi].push(...A, ...B, ...C, ...A, ...C, ...D);
    }
  }
  const g = new THREE.BufferGeometry(), all = []; let start = 0;
  buf.forEach((arr, mi) => { all.push(...arr); const n = arr.length / 3; if (n) g.addGroup(start, n, mi); start += n; });
  g.setAttribute('position', new THREE.Float32BufferAttribute(all, 3)); g.computeVertexNormals();
  return g;
}

const WIDTH = { shirt: 0.72, longjohns: 0.45, sheet: 0.84, blanket: 0.84, trousers: 0.45, towel: 0.36 };

export function laundryLine(parent, at, pieces, T3, { margin = 0.14, gap = 0.12, sway = 1 } = {}) {
  const g = new THREE.Group(); parent.add(g); const parts = [], spans = [];
  const A0 = at(0), A1 = at(1), L = Math.hypot(A1.x - A0.x, A1.y - A0.y), ang = Math.atan2(A1.y - A0.y, A1.x - A0.x);
  const list = pieces.map((p, i) => (typeof p === 'string' ? { kind: p } : { ...p })).map((p, i) => ({ s: 1, ph: i * 1.7 + 0.4, ...p }));
  // pack the pieces without a t, in order, centred between the margins
  const free = list.filter((p) => p.t === undefined);
  if (free.length) {
    let w = free.reduce((a, p) => a + WIDTH[p.kind] * p.s, 0) + gap * (free.length - 1);
    while (w > L - 2 * margin && free.length) { const d = free.pop(); list.splice(list.indexOf(d), 1); console.warn('laundryLine: no room for', d.kind); w = free.reduce((a, p) => a + WIDTH[p.kind] * p.s, 0) + gap * (free.length - 1); }
    let x = (L - w) / 2;
    for (const p of free) { const pw = WIDTH[p.kind] * p.s; p.t = (x + pw / 2) / L; x += pw + gap; }
  }
  const pegMat = new THREE.MeshLambertMaterial({ color: new THREE.Color('#b08a5c'), flatShading: true });
  for (const p of list) {
    if (!COLS[p.kind]) { console.warn('laundryLine: unknown kind', p.kind); continue; }
    const { P, pegs, fold: [fa, fl] } = shape(p.kind, p.s), cols = p.col || COLS[p.kind], tc = p.t, pc = at(tc);
    const zl = (x) => at(Math.min(1, Math.max(0, tc + x / L))).z - pc.z;                    // the line's sag under the piece
    const pg = [...pegs].sort((a, b) => a - b);
    const dip = (x) => {                                                                     // between pegs: a soft dip; outside: a droop
      if (x < pg[0]) return 0.05 * (pg[0] - x); if (x > pg[pg.length - 1]) return 0.05 * (x - pg[pg.length - 1]);
      for (let i = 0; i + 1 < pg.length; i++) if (x >= pg[i] && x <= pg[i + 1]) { const d = pg[i + 1] - pg[i]; return 0.045 * d * Math.sin((Math.PI * (x - pg[i])) / d); }
      return 0; };
    const ph0 = p.ph * 2.3, fold = (x) => fa * Math.sin((2 * Math.PI * x) / fl + ph0);
    const geo = pieceGeometry(P, (x) => zl(x) - dip(x) + 0.008, fold);
    const mats = cols.map((c) => new THREE.MeshLambertMaterial({ color: new THREE.Color(c), side: THREE.DoubleSide, flatShading: true }));
    const piv = new THREE.Group(); piv.position.set(...T3(pc.x, pc.y, pc.z)); piv.rotation.y = ang; g.add(piv);
    const cloth = new THREE.Group(); piv.add(cloth);
    const m = new THREE.Mesh(geo, mats); m.castShadow = true; m.receiveShadow = true; cloth.add(m);
    for (const x of pegs) {                                                                  // the pegs, on the line (they do not sway)
      const pm = new THREE.Mesh(new THREE.BoxGeometry(0.022, 0.075, 0.036), pegMat); pm.position.set(x, zl(x) - 0.024, fold(x) + 0.004); pm.castShadow = true; piv.add(pm); }
    parts.push([cloth, p.ph]); spans.push({ kind: p.kind, t0: tc - (WIDTH[p.kind] * p.s) / 2 / L, t1: tc + (WIDTH[p.kind] * p.s) / 2 / L });
  }
  return {
    group: g, spans,
    update(t) { const tt = Math.floor(t * 12 + 1e-6) / 12; for (const [c, ph] of parts) c.rotation.x = sway * (0.075 * Math.sin(tt * 1.5 + ph) + 0.03 * Math.sin(tt * 2.9 + ph * 2)); },
  };
}
