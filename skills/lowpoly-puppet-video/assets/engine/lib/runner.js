// (run round) A turned run for roverArt puppets, drawn kit-side (shared/roverArt.js is not edited: the drawing uses the
// library's own head(), hand / armSvg(), look colours and outfit overlays, exposed in memory by rover.js as ROVER_EXTRA.lib).
//
// Why: roverArt's run is a front-facing cut-out (body square to the camera, straight legs, the same 6 drawings for
// everyone). A man running across a frontal camera reads better turned three-quarters toward the way he runs:
//   - body three-quarters: the torso narrows, the outfit (vest opening, buttons, tie) slides toward the travel side, a
//     soft shade runs down the back edge; the far arm and leg are drawn behind and a shade darker;
//   - head three-quarters: roverArt's head() with its own `turn` (the ear on the turned side goes behind the face) plus
//     the face features squeezed and slid toward the turn, so the far eye stays inside the skull;
//   - two-bone legs with knees (thigh 0.58 u, shin 0.56 u) and side-view boots whose toes point the way he runs; the
//     planted boot is flat on the ground; the lean rotates only the body above the hips (pivot 1.3 u), as in roverArt;
//   - a pants-coloured hip piece under the torso, so the torso's bob and lean never open a gap over the legs;
//   - real arm pump opposite to the legs (bent elbows, fists): back, the elbow out behind and the fist at the hip;
//     forward, the forearm level and the fist out in front of the chest;
//   - a held item (the money sack) hangs plumb from the fist and swings with one drawing of lag: its bottom trails toward
//     where the fist was one drawing earlier.
//
// Gait 'run2' (puppet option gait: { type: 'run2', ... }), on the 12-a-second drawing grid. Per runner:
//   cycle  drawings per full cycle (two steps); 8 = 3 steps a second, 7 = 3.43, 6 = 4
//   step   step length in puppet units (u = h / 5.6): ground speed = step * 24 / cycle u/s. Move the figure at exactly
//          that speed (cast path v = step * 24 / cycle * h / 5.6 m/s): a planted foot then stays on its spot of ground.
//   stance ground travel of a planted foot (u); reach: where it lands, ahead of its hip (u)
//   lift   knee lift / heel kick scale; up: rise of the body at the top of the flight (u); dip: sink at mid-stance (u)
//   lean   degrees, body above the hips; pump: arm swing scale; phase: cycle offset (0.5 = half a cycle)
// The near leg lands at phase 0, the far leg at 0.5. The flight drawings are the highest (bob peaks mid-flight).
export const RUN2_DEF = { dir: 1, cycle: 8, step: 4.0, stance: 1.25, reach: 0.62, lift: 1.0, up: 0.3, dip: 0.06, lean: 11, pump: 1.0, phase: 0, armLag: 0.03 };
const RAD = Math.PI / 180, LT = 0.58, LS = 0.56, ANK = 0.36, LU = 0.72, LF = 0.6;
const HIP = { near: -0.22, far: 0.2 }, SHO = { near: [-0.62, -2.92], far: [0.48, -2.98] };
const frac = (x) => x - Math.floor(x), r = (v) => Math.round(v * 1000) / 1000, clamp = (v, a, b) => Math.max(a, Math.min(b, v));

export function runParams(g) {
  const P = Object.assign({}, RUN2_DEF, g || {});
  P.T = P.cycle / 12; P.cad = 2 / P.T; P.v = P.step * P.cad; P.b = Math.min(0.45, P.stance / P.v / P.T);
  return P;
}
// cubic Hermite through keys (ks ascending in [0, 1]) with finite-difference tangents
function herm(ks, vs, s) {
  let i = 0; while (i < ks.length - 2 && s > ks[i + 1]) i++;
  const s0 = ks[i], s1 = ks[i + 1], h = s1 - s0, t = clamp((s - s0) / h, 0, 1), n = ks.length - 1;
  const m = (j) => (j === 0 ? (vs[1] - vs[0]) / (ks[1] - ks[0]) : j === n ? (vs[n] - vs[n - 1]) / (ks[n] - ks[n - 1]) : (vs[j + 1] - vs[j - 1]) / (ks[j + 1] - ks[j - 1]));
  const t2 = t * t, t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * vs[i] + (t3 - 2 * t2 + t) * h * m(i) + (-2 * t3 + 3 * t2) * vs[i + 1] + (t3 - t2) * h * m(i + 1);
}
// one foot at leg phase psi (0 = strike): x ahead of its hip (u), lift of the ankle above its ground height (u), boot
// angle (deg, + = toe down), planted
function foot(P, psi) {
  if (psi < P.b) return { x: P.reach - P.v * psi * P.T, lift: 0, ang: 0, planted: true, psi };
  const s = (psi - P.b) / (1 - P.b), x0 = P.reach - P.stance, L = P.lift, K = [0, 0.22, 0.5, 0.78, 1];
  return { x: herm(K, [x0, x0 - 0.12, -0.22, P.reach + 0.24, P.reach], s), lift: Math.max(0, herm(K, [0, 0.52 * L, 0.66 * L, 0.32 * L, 0], s)),
    ang: herm(K, [12, 52, 30, -8, 0], s), planted: false, psi };
}
// two-bone knee, bent toward the travel side; a leg asked to reach past its length is drawn straight (stretched)
function knee(H, A, d) {
  const dx = A[0] - H[0], dy = A[1] - H[1], D = Math.hypot(dx, dy);
  if (D >= LT + LS - 1e-4) return [H[0] + (dx * LT) / (LT + LS), H[1] + (dy * LT) / (LT + LS)];
  const a = Math.acos(clamp((LT * LT + D * D - LS * LS) / (2 * LT * D), -1, 1)), b = Math.atan2(dy, dx);
  const k1 = [H[0] + LT * Math.cos(b + a), H[1] + LT * Math.sin(b + a)], k2 = [H[0] + LT * Math.cos(b - a), H[1] + LT * Math.sin(b - a)];
  return d * k1[0] > d * k2[0] ? k1 : k2;
}
// Every joint of the runner at drawing time tt, in puppet units from the feet point (svg axes: y down). carry: 'near' |
// 'far' | null, the arm that holds something swings less and bends less.
export function runJoints(P, tt, carry = null) {
  const d = P.dir, phi = frac(tt / P.T + P.phase), sig = frac(2 * phi), bs = 2 * P.b;
  const bob = sig < bs ? -P.dip * Math.sin((Math.PI * sig) / bs) : P.up * Math.sin((Math.PI * (sig - bs)) / (1 - bs));
  const lean = d * (P.lean + 1.2 * Math.sin(2 * Math.PI * sig - Math.PI / 2 - Math.PI * bs));
  const ca = Math.cos(lean * RAD), sa = Math.sin(lean * RAD);
  const ub = ([x, y]) => { const dy = y + 1.3; return [x * ca - dy * sa, -1.3 + x * sa + dy * ca - bob]; };   // body frame -> final (lean about the hips, then the bob)
  const legs = {}, arms = {};
  for (const [w, off] of [['near', 0], ['far', 0.5]]) {
    const f = foot(P, frac(phi + off)), H = [d * HIP[w], -1.3 - bob], A = [H[0] + d * f.x, -ANK - f.lift];
    legs[w] = Object.assign({ H, A, K: knee(H, A, d) }, f);
    // arms: the near arm is back when the near leg lands
    const c = Math.cos(2 * Math.PI * frac(phi - P.armLag)) * (w === 'near' ? -1 : 1), cr = carry === w, k = (cr ? 0.42 : 1) * P.pump;
    // bent elbows: back, the elbow goes out behind with the fist at the hip (bend 86 deg); forward, the forearm comes level
    // and the fist punches out in front of the chest (bend 58 deg), never up to the chin. The carrying arm holds the fist
    // at the belt (the sack over the thigh, clear of the ground) and swings less.
    const th = (cr ? -4 : 0) + 44 * k * c, fw = (c + 1) / 2, bend = cr ? 62 + 24 * fw : 86 - 28 * fw;
    const S = [d * SHO[w][0], SHO[w][1]], E = [S[0] + d * LU * Math.sin(th * RAD), S[1] + LU * Math.cos(th * RAD)], Wr = [E[0] + d * LF * Math.sin((th + bend) * RAD), E[1] + LF * Math.cos((th + bend) * RAD)];
    arms[w] = { S: ub(S), E: ub(E), W: ub(Wr), th, bend };
  }
  return { d, phi, sig, bob, lean, legs, arms, flight: !legs.near.planted && !legs.far.planted, ub };
}
// foot strikes at drawing tt: the feet that are planted now and were not on the drawing before
export function strikes(P, tt) {
  const a = runJoints(P, tt), b = runJoints(P, tt - 1 / 12);
  return ['near', 'far'].filter((w) => a.legs[w].planted && !b.legs[w].planted).map((w) => ({ w, x: a.legs[w].A[0], first: a.legs[w].psi }));
}

// ------------------------------------------------------------------ acting keys: { t, expr, gaze, look: 'fwd' | 'back', tilt }
// on the drawing grid (a key lands on the first drawing at or after its time); a head turn passes through one frontal
// in-between drawing, an expression change through one mixed drawing (as roverArt's own acting does)
function actAt(o, tt) {
  let st = { expr: o.expr || 'happy', gaze: o.gaze || [0.9, 0], look: 'fwd', tilt: 0 }, prev = st, kt = -9;
  for (const k of (o.act || []).slice().sort((a, b) => a.t - b.t)) { const kk = Math.ceil(k.t * 12 - 1e-6) / 12; if (kk <= tt + 1e-6) { prev = st; st = Object.assign({}, st, k); kt = kk; } }
  return { st, prev, age: Math.round((tt - kt) * 12) };
}
// roverArt's head turned three-quarters: head() with turn = 2.1 h (the features slide 0.34 u, the ear on that side hides),
// the face group and the brows squeezed by 14 % about the face centre so the far eye stays inside the skull
function turnedHead(X, ho, h) {
  const trn = h * 2.1, tx = trn * 0.16, s = 1 - 0.14 * Math.abs(h);
  let svg = X.head(Object.assign({}, ho, { turn: trn }));
  if (Math.abs(h) < 0.01) return svg;
  svg = svg.replace(`<g transform="translate(${tx},0)">`, `<g transform="translate(${tx},0) scale(${s},1)">`);
  for (const sd of [-1, 1]) svg = svg.replace(`<g transform="translate(${sd * 0.52 + tx},`, `<g transform="translate(${r(sd * 0.52 * s + tx)},`);
  return svg;
}
function boot(col) {   // side view, origin at the ankle centre, toe toward +x, sole at y = ANK
  return `<circle cx="0" cy="0" r="${ANK}" fill="${col}"/><path d="M -0.36,0 L -0.36,0.36 L 0.6,0.36 Q 0.8,0.36 0.78,0.19 Q 0.74,0.02 0.3,-0.07 L 0,-0.12 Z" fill="${col}"/>`;
}

export function runnerSvg(list, t, size) {
  const X = window.ROVER_EXTRA.lib; X.reset(t);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size.w} ${size.h}" width="${size.w}" height="${size.h}" style="display:block">${X.DEFS}` + list.map((c) => drawRunner(X, c, t)).join('') + `</svg>`;
}
function drawRunner(X, c, t) {
  const L = X.SHEET_CAST[c.who](), o = c.o || {}, P = runParams(o.gait), d = P.dir, tt = X.twos(t);
  const holdK = (w) => ((w === 'near' ? -d : d) < 0 ? 'L' : 'R'), carry = ['near', 'far'].find((w) => o.holds && o.holds[holdK(w)]) || null;
  const J = runJoints(P, tt, carry), Jp = runJoints(P, tt - 1 / 12, carry);
  const A = actAt(o, tt), st = A.st, turning = st.look !== A.prev.look && A.age === 0;
  // (round 7b) the look back twists the shoulders toward the camera as well: the torso opens (less turned), the near
  // shoulder swings back and the far one forward, half way on the in-between drawing
  const tw = st.look === 'back' ? (turning ? 0.5 : 1) : turning && A.prev.look === 'back' ? 0.5 : 0;
  const hT = turning ? 0 : st.look === 'back' ? -d : d, bT = d * (1 - 0.55 * tw);
  const pts = (p) => p.map((q) => [r(q[0]), r(q[1])]);
  // arms (final coordinates); the far one behind everything, a shade darker
  const arm = (w) => {
    const a = J.arms[w], sd = w === 'near' ? -d : d, key = holdK(w), it = o.holds && o.holds[key];
    const look = w === 'far' ? Object.assign({}, L, { sleeve: X.mul(L.sleeve, 0.84), hand: X.mul(L.hand, 0.9), sleeveL: null, sleeveR: null, handL: null, handR: null }) : L;
    let shape = 'fist', fx = null;
    if (it) {   // hangs plumb from the fist, its bottom trailing toward where the fist was one drawing ago
      const dx = a.W[0] - Jp.arms[w].W[0], sw = clamp(Math.atan2(dx * 0.9, 1.15) / RAD, -38, 38);
      shape = 'hold'; fx = { item: { mode: it.mode, svg: `<g transform="rotate(${r(sw)})">${it.svg}</g>` } };
    }
    const sh = tw * (w === 'near' ? -0.12 : 0.09) * d, mv = (q) => [q[0] + sh, q[1]];
    return X.armSvg(pts([mv(a.S), mv(a.E), mv(a.W)]), sd, look, shape, w === 'near', fx);
  };
  const leg = (w) => {
    const g = J.legs[w], far = w === 'far', pc = far ? X.mul(L.pants, 0.82) : L.pants, bc = far ? X.mul(L.boots, 0.8) : L.boots;
    const sx = g.A[0] - g.K[0], sy = g.A[1] - g.K[1], sl = Math.hypot(sx, sy) || 1, Ae = [g.A[0] - (sx / sl) * 0.08, g.A[1] - (sy / sl) * 0.08];   // the trouser ends just above the ankle, over the boot
    return `<g transform="translate(${r(g.A[0])},${r(g.A[1])}) rotate(${r(d * g.ang)}) scale(${d},1)">${boot(bc)}</g>` +
      `<path d="M ${r(g.H[0])},${r(g.H[1])} L ${r(g.K[0])},${r(g.K[1])} L ${r(Ae[0])},${r(Ae[1])}" fill="none" stroke="${pc}" stroke-width="0.7" stroke-linecap="round" stroke-linejoin="round"/>`;
  };
  // the hip piece: trousers from under the torso down round the tops of both thighs (final coordinates, moves with the bob)
  const hy = -1.3 - J.bob, hw = 0.9;
  const hips = `<path d="M ${-hw},${r(hy - 0.5)} L ${hw},${r(hy - 0.5)} L ${hw},${r(hy - 0.02)} Q ${hw},${r(hy + 0.26)} 0.5,${r(hy + 0.28)} L -0.5,${r(hy + 0.28)} Q ${-hw},${r(hy + 0.26)} ${-hw},${r(hy - 0.02)} Z" fill="${L.pants}"/>`;
  // torso (body frame, inside the lean group): narrowed, the outfit slid toward the turn, a shade down the back edge
  const ab = Math.abs(bT), w = 1.05 - 0.13 * ab, ox = 0.3 * bT, sx = 1 - 0.16 * ab, ct = X.uid('rt');
  const torso = `M ${r(-w)},-1.1 L ${r(-w)},-2.75 Q ${r(-w)},-3.25 ${r(-w + 0.5)},-3.25 L ${r(w - 0.5)},-3.25 Q ${r(w)},-3.25 ${r(w)},-2.75 L ${r(w)},-1.1 Z`;
  let body = `<clipPath id="${ct}"><path d="${torso}"/></clipPath><path d="${torso}" fill="${L.top}"/><g clip-path="url(#${ct})">` +
    `<rect x="-1.3" y="-1.45" width="2.6" height="0.5" fill="${L.pants}"/><g transform="translate(${r(ox)},0) scale(${r(sx)},1)">${L.overlay || ''}</g>` +
    `<ellipse cx="${r(ox * 0.6)}" cy="-3.24" rx="${r(0.9 * sx)}" ry="0.16" fill="#000" opacity="0.1"/>` +
    `<rect x="${r(bT > 0 ? -w : w - 0.24 * ab)}" y="-3.4" width="${r(0.24 * ab)}" height="2.4" fill="#000" opacity="0.12"/></g>`;
  if (L.overTorso) body += `<g transform="translate(${r(ox)},0) scale(${r(sx)},1)">${L.overTorso}</g>`;
  // head
  const changed = st.expr !== A.prev.expr && A.age === 0;
  const expr = changed && typeof st.expr === 'string' && typeof A.prev.expr === 'string' && X.EXPR[st.expr] && X.EXPR[A.prev.expr] ? X.mixExpr(X.EXPR[A.prev.expr], X.EXPR[st.expr]) : st.expr;
  const blink = o.blinkAt != null && tt >= o.blinkAt - 1e-6 && tt < o.blinkAt + 0.15;   // two drawings shut (0.167 s)
  const gaze = turning ? [0, (st.gaze || [0, 0])[1]] : st.gaze;
  const ho = Object.assign({}, L.head, { expr, gaze, blink, mask: o.mask || null, browPop: changed ? 0.09 : 0 });
  const tilt = -J.lean * 0.45 + (st.tilt || 0);
  const headSvg = `<g transform="translate(${r(d * 0.08)},${r(-4.45 - (changed ? 0.05 : 0))}) rotate(${r(tilt)})">` + turnedHead(X, ho, hT) + `</g>`;
  const UB = `<g transform="translate(0,${r(-J.bob)}) rotate(${r(J.lean)} 0 -1.3)">`;
  return `<g transform="translate(${r(c.x)},${r(c.y)}) scale(${c.u})">` + arm('far') + leg('far') + hips + leg('near') + UB + body + headSvg + `</g>` + arm('near') + `</g>`;
}

// ------------------------------------------------------------------ the 3D side (lib/cast.js): shadow caster and contact blob
// A shadow-casting stand-in posed from the same joints on every drawing: torso, head, both two-bone legs and both arms,
// near limbs 7 cm in front of the card plane and far limbs 7 cm behind it, so the cast shadow runs with the drawing.
export function runnerProxy(THREE, h, P, carry, mat) {
  const u = h / 5.6, g = new THREE.Group(), segs = [];
  const seg = (w, dz) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w * u, 1, w * u * 0.8), mat); g.add(m); segs.push([m, dz]); return m; };
  const torso = new THREE.Mesh(new THREE.BoxGeometry(1.75 * u, 2.15 * u, 1.0 * u), mat), head = new THREE.Mesh(new THREE.IcosahedronGeometry(1.3 * u, 1), mat); g.add(torso, head);
  const L = { thighN: seg(0.66, 0.07), shinN: seg(0.6, 0.07), thighF: seg(0.66, -0.07), shinF: seg(0.6, -0.07), uaN: seg(0.5, 0.1), faN: seg(0.45, 0.1), uaF: seg(0.5, -0.1), faF: seg(0.45, -0.1) };
  const W = (p) => [p[0] * u, -p[1] * u];
  const put = (m, a, b, dz) => { const A = W(a), B = W(b), dx = B[0] - A[0], dy = B[1] - A[1], len = Math.hypot(dx, dy) || 1e-3; m.position.set((A[0] + B[0]) / 2, (A[1] + B[1]) / 2, dz); m.scale.y = len; m.rotation.set(0, 0, Math.atan2(dy, dx) - Math.PI / 2); };
  const pose = (T) => {
    const tt = Math.floor(T * 12 + 1e-6) / 12, J = runJoints(P, tt, carry), l = J.legs, a = J.arms;
    put(L.thighN, l.near.H, l.near.K, 0.07); put(L.shinN, l.near.K, l.near.A, 0.07); put(L.thighF, l.far.H, l.far.K, -0.07); put(L.shinF, l.far.K, l.far.A, -0.07);
    put(L.uaN, a.near.S, a.near.E, 0.1); put(L.faN, a.near.E, a.near.W, 0.1); put(L.uaF, a.far.S, a.far.E, -0.1); put(L.faF, a.far.E, a.far.W, -0.1);
    const tc = W(J.ub([0, -2.18])), hc = W(J.ub([P.dir * 0.08, -4.45])); torso.position.set(tc[0], tc[1], 0); torso.rotation.set(0, 0, -J.lean * RAD); head.position.set(hc[0], hc[1], 0);
    return J;
  };
  return { group: g, pose };
}
