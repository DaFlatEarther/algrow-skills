// (round 7b) roverArt's own 2D horse, unchanged in design (horse() in shared/roverArt.js: the same shapes, colours and
// layering: far legs, tail, body + neck + head + tack, near legs, the seated rider and his near leg), with a smooth gait.
// roverArt's horse switches between 4 leg poses (12 a second, the far pair one pose ahead), its body bob and pitch step with
// them and the tail flips between two shapes, so the gallop pops; and its hooves slide because nothing ties the planted
// hoof to the ground speed. Here, kit-side (roverArt.js is untouched; both functions are injected into its closure by
// lib/rover.js like KIT_RIDE):
//   - a continuous stride phase (t * f, on ones for a tracked rider, else on twos) drives every part;
//   - each hoof has its own touchdown phase (gallop: far hind, near hind, far fore, near fore, then a suspension with the
//     legs gathered under the body; walk: the four-beat lateral sequence). While a hoof is down it is solved by two-bone IK
//     to a point that moves backward at exactly the ground speed (no slide), the hoof standing flat; in the air the leg
//     follows a spline through roverArt's own gallop key poses (folded back after push-off, reaching forward before
//     touchdown) between the lift-off and touchdown poses, and the hoof turns with the cannon again;
//   - body rise and pitch are periodic splines (lowest in each support, highest in the suspension; nose up on the hinds,
//     nose down on the fores); the neck turns against the pitch a little late (counter-move), the tail and mane are drawn
//     from the body's pose a fraction of a stride earlier (follow-through), the rider is carried by the saddle point and
//     leans with half the pitch, the reins run from the bit (with the head) to his hands;
//   - standing: roverArt's stand pose with a slow head dip, an ear flick and a small tail swish, on twos.
// HORSE_MATH has no drawing in it, so the kit uses the same numbers for the 3D shadow caster and for the dust puffs that
// start under each hoof on its touchdown.

export function HORSE_MATH() {
  const RAD = Math.PI / 180, TAU = Math.PI * 2, wrap = (p) => ((p % 1) + 1) % 1, UP = 0.95, LO = 0.95, HOOF = 0.2, CONTACT = 0.04;
  // cubic Hermite through keys [[time, [values]]] with Catmull-Rom tangents (uneven spacing); one key either side of p
  const herm = (K, p) => {
    let i = 1; while (i < K.length - 3 && K[i + 1][0] <= p) i++;
    const [t0, a] = K[i - 1], [t1, b] = K[i], [t2, c] = K[i + 1], [t3, d] = K[i + 2], h = t2 - t1, s = Math.max(0, Math.min(1, (p - t1) / h)), s2 = s * s, s3 = s2 * s;
    return b.map((_, j) => { const m1 = ((c[j] - a[j]) / (t2 - t0)) * h, m2 = ((d[j] - b[j]) / (t3 - t1)) * h;
      return (2 * s3 - 3 * s2 + 1) * b[j] + (s3 - 2 * s2 + s) * m1 + (-2 * s3 + 3 * s2) * c[j] + (s3 - s2) * m2; });
  };
  const loop = (keys) => { const n = keys.length; return [...keys.slice(n - 2).map(([t, v]) => [t - 1, v]), ...keys, ...keys.slice(0, 2).map(([t, v]) => [t + 1, v])]; };
  const at = (K, p) => herm(K, wrap(p))[0];
  // legs as roverArt draws them: hips 2.05 up, the near fore / hind at x 1.5 / -1.62, the far pair at 1.62 / -1.5
  const LEGS = { ff: { hx: 1.62, fore: true }, fh: { hx: -1.5, fore: false }, nf: { hx: 1.5, fore: true }, nh: { hx: -1.62, fore: false } };
  const STAND = { f: [2, 0], h: [-3, 3] };
  // swing keys [fraction of the swing, [upper, lower] degrees from straight down, + = forward] (or { x, y }: the fetlock
  // that far ahead of the hip and that high above its planted height, solved like a planted hoof): roverArt's gallop poses
  // (fore folded back [-22, -80], reaching [58, 48]; hind pushed back [-52, -58], folded [6, -44], under the belly [36, 8])
  const GAIT = {
    gallop: { f: 2.3, duty: 0.27, on: { fh: 0.0, nh: 0.1, ff: 0.36, nf: 0.46 }, mid: { f: 0.1, h: -0.16 },
      swing: { f: [[0.15, [-22, -74]], [0.38, [8, -100]], [0.6, [42, -30]], [0.8, [56, 40]]], h: [[0.14, [-44, -62]], [0.36, [-12, -84]], [0.6, [26, -44]], [0.8, [38, 4]]] },
      bob: loop([[0, [0.13]], [0.17, [0.21]], [0.36, [0.15]], [0.54, [0.22]], [0.74, [0.08]], [0.88, [0.0]]]),
      pitch: loop([[0, [-2]], [0.15, [-3.2]], [0.36, [0]], [0.55, [3.2]], [0.72, [1.6]], [0.88, [-1]]]),
      neck: { k: -0.8, lag: 0.06 }, lean: 4, tailLag: [0.07, 0.15], mane: 1 },
    walk: { duty: 0.62, stepS: 1.05, fMin: 0.7, fMax: 1.5, on: { nh: 0.0, nf: 0.25, fh: 0.5, ff: 0.75 }, mid: { f: 0.06, h: -0.06 },
      swing: { f: [[0.3, { x: -0.3, y: 0.34 }], [0.6, { x: 0.18, y: 0.36 }], [0.85, { x: 0.52, y: 0.14 }]], h: [[0.3, { x: -0.42, y: 0.3 }], [0.6, { x: 0.0, y: 0.32 }], [0.85, { x: 0.4, y: 0.12 }]] },
      bob: loop([[0, [0.15]], [0.125, [0.18]], [0.25, [0.15]], [0.375, [0.12]], [0.5, [0.15]], [0.625, [0.18]], [0.75, [0.15]], [0.875, [0.12]]]),
      pitch: loop([[0, [0.5]], [0.25, [-0.5]], [0.5, [0.5]], [0.75, [-0.5]]]),
      nod: loop([[0.1, [-1.5]], [0.35, [3]], [0.6, [-1.5]], [0.85, [3]]]), neck: { k: -0.5, lag: 0.04 }, lean: 0, tailLag: [0.06, 0.12], mane: 0.4 },
  };
  // the body's pose: roverArt's `rotate(pitch 0 -2.7) translate(0, bob)` applied to a point of the body drawing
  const bodyPt = (bob, pitch, [x, y]) => { const a = pitch * RAD, px = x, py = y + bob + 2.7; return [px * Math.cos(a) - py * Math.sin(a), px * Math.sin(a) + py * Math.cos(a) - 2.7]; };
  const ik = (H, F) => {   // two bones from the hip H to the fetlock F, the knee bent forward (as roverArt's folded poses)
    const dx = F[0] - H[0], dy = F[1] - H[1], d0 = Math.hypot(dx, dy), d = Math.min(UP + LO - 1e-4, Math.max(0.3, d0)), th = Math.atan2(dx, dy);
    const al = Math.acos(Math.max(-1, Math.min(1, (UP * UP + d * d - LO * LO) / (2 * UP * d)))), U = th + al, kx = H[0] + Math.sin(U) * UP, ky = H[1] + Math.cos(U) * UP;
    return { ang: [U / RAD, Math.atan2(F[0] - kx, F[1] - ky) / RAD], short: d0 - (UP + LO) };
  };
  function gaitOf(H) {
    const G = GAIT[H.gait], v = Math.abs(H.v || 0); if (!G || !(v > 0)) return null;
    const f = H.f || (G.stepS ? Math.max(G.fMin, Math.min(G.fMax, (v * G.duty) / G.stepS)) : G.f);
    return { G, f, S: (v * G.duty) / f };   // S: how far a planted hoof travels back under the body (horse units)
  }
  const body = (G, p) => ({ bob: at(G.bob, p), pitch: at(G.pitch, p) });
  function legPose(gs, key, ph) {
    const { G, S } = gs, L = LEGS[key], D = G.duty, sig = wrap(ph - G.on[key]), mid = L.fore ? G.mid.f : G.mid.h;
    const stanceAt = (p, s) => { const B = body(G, p), Hp = bodyPt(B.bob, B.pitch, [L.hx, -2.05]), X = L.hx + mid + S / 2 - S * (s / D); return Object.assign(ik(Hp, [X, CONTACT - HOOF]), { x: X }); };
    if (sig < D) { const r = stanceAt(ph, sig); return { ang: r.ang, hoof: 0, down: true, short: r.short, x: r.x }; }
    const sw = (sig - D) / (1 - D), e = 0.08, P = (s) => ph - sig + D + s * (1 - D);
    const lift = (p, v) => { const B = body(G, p); return ik(bodyPt(B.bob, B.pitch, [L.hx, -2.05]), [L.hx + v.x, CONTACT - HOOF - v.y]).ang; };
    const K = [[-e, stanceAt(P(-e), D - e * (1 - D)).ang], [0, stanceAt(P(0), D).ang], ...G.swing[L.fore ? 'f' : 'h'].map(([s, v]) => [s, Array.isArray(v) ? v : lift(P(s), v)]), [1, stanceAt(P(1), 0).ang], [1 + e, stanceAt(P(1 + e), e * (1 - D)).ang]];
    const ang = herm(K, sw), sm = (x) => x * x * (3 - 2 * x), k = sw < 0.14 ? sm(sw / 0.14) : sw > 0.86 ? sm((1 - sw) / 0.14) : 1;
    return { ang, hoof: ang[1] * k, down: false, short: 0 };
  }
  // standing idle on twos: a slow head dip, an ear flick, a small tail swish (seeded so two horses never move together)
  function idle(H, t) {
    const tt = Math.floor(t * 12 + 1e-6) / 12, sd = H.seed || 0, P = 4.6 + (sd % 3) * 0.5, w = wrap((tt + sd * 1.37) / P) * P;
    const neck = w > 1.4 && w < 3.0 ? 6 * Math.sin((Math.PI * (w - 1.4)) / 1.6) ** 2 : 0;
    const E = 3.3 + (sd % 2) * 0.6, we = wrap((tt + sd * 0.71) / E) * E, ear = we > 0.5 && we < 0.75 ? -22 : we >= 0.75 && we < 0.84 ? -8 : 0;
    return { neck, ear, tail: 0.26 * Math.sin(tt * 2.1 + sd) };
  }
  function pose(H, t) {
    const gs = gaitOf(H);
    if (!gs) { const I = idle(H, t), F = { ang: STAND.f, hoof: STAND.f[1], down: true }, Hh = { ang: STAND.h, hoof: STAND.h[1], down: true };
      return { stand: true, bob: 0, pitch: 0, neck: I.neck, ear: I.ear, tail: I.tail, legs: { ff: F, nf: F, fh: Hh, nh: Hh }, lagBody: () => ({ bob: 0, pitch: 0 }) }; }
    const tq = H.ones ? t : Math.floor(t * 12 + 1e-6) / 12, ph = tq * gs.f + (H.phase || 0), G = gs.G, B = body(G, ph), legs = {};
    for (const k of Object.keys(LEGS)) legs[k] = legPose(gs, k, ph);
    const neck = G.neck.k * at(G.pitch, ph - G.neck.lag) + (G.nod ? at(G.nod, ph) : 0);
    return { stand: false, gs, G, ph, bob: B.bob, pitch: B.pitch, neck, ear: 0, legs, lagBody: (lag) => body(G, ph - lag) };
  }
  // touchdowns in (ta, tb]: [{ key, hind, t, x }] x = the hoof's ground point in horse units from the horse's origin at t
  function strikes(H, ta, tb) {
    const gs = gaitOf(H), out = []; if (!gs) return out;
    for (const key of Object.keys(LEGS)) { const L = LEGS[key], on = gs.G.on[key], k = Math.floor(tb * gs.f + (H.phase || 0) - on), t = (k + on - (H.phase || 0)) / gs.f;
      if (t > ta && t <= tb) out.push({ key, hind: !L.fore, t, x: L.hx + (L.fore ? gs.G.mid.f : gs.G.mid.h) + gs.S / 2 }); }
    return out;
  }
  // the halter / bit point (horse units) for a lead rope: the head turns about the neck's base
  const NECK = [1.75, -3.1], neckPt = (deg, [x, y]) => { const a = deg * RAD, dx = x - NECK[0], dy = y - NECK[1]; return [NECK[0] + dx * Math.cos(a) - dy * Math.sin(a), NECK[1] + dx * Math.sin(a) + dy * Math.cos(a)]; };
  const halter = (H, t) => { const Q = pose(H, t), p = neckPt(Q.neck, [3.86, -3.98]); return Q.stand ? p : bodyPt(Q.bob, Q.pitch, p); };
  return { GAIT, LEGS, STAND, UP, LO, HOOF, CONTACT, RAD, TAU, at, bodyPt, ik, gaitOf, pose, strikes, idle, NECK, neckPt, halter };
}

// The drawing, inside roverArt's closure (path, ell, circ, poly, line, mul, r1, puppet, SHEET_CAST, DEFS, sideEye are its
// own helpers). Every shape below is copied from roverArt's horse(); only the transforms that pose them are new.
export function KIT_HORSE_FN() {
  const M = HORSE_MATH, RAD = Math.PI / 180, f2 = (v) => Math.round(v * 100) / 100, P = (p) => `${f2(p[0])},${f2(p[1])}`;
  const quad = (ax, ay, bx, by, wa, wb, col) => { const dx = bx - ax, dy = by - ay, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
    return `<path d="M ${f2(ax + nx * wa)},${f2(ay + ny * wa)} L ${f2(bx + nx * wb)},${f2(by + ny * wb)} L ${f2(bx - nx * wb)},${f2(by - ny * wb)} L ${f2(ax - nx * wa)},${f2(ay - ny * wa)} Z" fill="${col}"/>`; };
  function horse2(o) {
    const c = Object.assign({ coat: '#8a5a3a', dark: '#3a251c', mane: '#2a1c18', blanket: '#8f3b2e', saddle: '#5a3b26' }, o.colors || {});
    const d = o.dir || 1, u = o.u * 1.45 * (o.scale || 1), Q = M.pose(o, o.t || 0), moving = !Q.stand, G = Q.G;
    const BP = (p, B) => (moving ? M.bodyPt((B || Q).bob, (B || Q).pitch, p) : p), NP = (p) => M.neckPt(Q.neck, p);
    const rot = `rotate(${f2(Q.pitch)} 0 -2.7) translate(0,${f2(Q.bob)})`;
    const leg = (hip, Lg, col, low) => {
      const [U, Lw] = Lg.ang, hx = hip[0], hy = hip[1], Lh = Lg.hoof ?? Lw;
      const x1 = hx + Math.sin(U * RAD) * 0.95, y1 = hy + Math.cos(U * RAD) * 0.95, x2 = x1 + Math.sin(Lw * RAD) * 0.95, y2 = y1 + Math.cos(Lw * RAD) * 0.95;
      const hx2 = x2 + Math.sin(Lh * RAD) * 0.2, hy2 = y2 + Math.cos(Lh * RAD) * 0.2;
      return quad(hx, hy, x1, y1, 0.4, 0.2, col) + `<circle cx="${f2(hx)}" cy="${f2(hy)}" r="0.4" fill="${col}"/><circle cx="${f2(x1)}" cy="${f2(y1)}" r="0.2" fill="${col}"/>` +
        quad(x1, y1, x2, y2, 0.19, 0.15, low) + `<circle cx="${f2(x2)}" cy="${f2(y2)}" r="0.17" fill="${low}"/>` + quad(x2, y2, hx2, hy2, 0.17, 0.24, c.mane);
    };
    const hip = (k) => BP([M.LEGS[k].hx, -2.05]), farC = mul(c.coat, 0.72);
    let h = leg(hip('ff'), Q.legs.ff, farC, mul(c.dark, 0.8)) + leg(hip('fh'), Q.legs.fh, farC, mul(c.dark, 0.8));
    // tail: the root rides with the croup, the middle and the tip are where the body was a moment ago (follow-through)
    if (G === M.GAIT.gallop) {
      const B1 = Q.lagBody(G.tailLag[0]), B2 = Q.lagBody(G.tailLag[1]), w1 = 0.07 * Math.sin(M.TAU * (Q.ph - 0.2)), w2 = 0.13 * Math.sin(M.TAU * (Q.ph - 0.32));
      h += path(`M ${P(BP([-2.1, -3.35]))} Q ${P(BP([-3.3, -3.95 + w1], B1))} ${P(BP([-4.2, -3.3 + w2], B2))} Q ${P(BP([-3.3, -3.15 + w1 * 0.6], B1))} ${P(BP([-2.2, -2.7]))} Z`, c.mane);
    } else {
      const B1 = moving ? Q.lagBody(G.tailLag[0]) : null, B2 = moving ? Q.lagBody(G.tailLag[1]) : null, sw = moving ? 0.08 * Math.sin(M.TAU * Q.ph * 2) : Q.tail;
      h += path(`M ${P(BP([-2.15, -3.3]))} Q ${P(BP([-3.1, -3.35], B1))} ${P(BP([-3.15, -2.2], B1))} Q ${P(BP([-3.15, -1.45], B2))} ${P(BP([-2.9 + sw, -1.05], B2))} Q ${P(BP([-2.8, -2.0], B1))} ${P(BP([-2.35, -2.6]))} Z`, c.mane);
    }
    let up = path('M -2.3,-2.95 Q -2.4,-3.78 -1.5,-3.76 L 1.1,-3.7 Q 2.25,-3.66 2.4,-2.95 Q 2.46,-2.1 1.62,-1.92 Q 0,-1.56 -1.55,-1.92 Q -2.24,-2.12 -2.3,-2.95 Z', c.coat);
    up += path('M -2.22,-2.6 Q -2.1,-2.0 -1.55,-1.92 Q 0,-1.56 1.62,-1.92 Q 2.3,-2.06 2.4,-2.62 Q 1.3,-2.06 0,-2.02 Q -1.3,-2.06 -2.22,-2.6 Z', mul(c.coat, 0.84)) + ell(-1.5, -2.95, 0.62, 0.6, mul(c.coat, 1.08), 'opacity="0.55"') + ell(1.6, -2.9, 0.55, 0.6, mul(c.coat, 1.08), 'opacity="0.55"');
    // neck and head, turned about the neck's base (counter-move at the gallop, the nod at the walk, the dip when standing)
    const ms = moving ? Math.sin(M.TAU * (Q.ph - 0.15)) * G.mane : 0, mx = moving ? -0.05 - 0.08 * ms : 0, my = moving ? -0.06 - 0.1 * ms : 0;
    let nk = path('M 1.1,-3.45 Q 1.85,-4.25 2.4,-5.0 L 3.3,-4.5 Q 3.0,-3.4 2.38,-2.5 Z', c.coat) + path('M 2.0,-2.9 Q 2.75,-3.6 3.02,-4.4 L 3.3,-4.5 Q 3.0,-3.4 2.38,-2.5 Z', mul(c.coat, 0.84));
    const ears = poly([[2.46, -5.12], [2.56, -5.86], [2.98, -5.2]], c.coat) + poly([[2.62, -5.22], [2.64, -5.66], [2.88, -5.22]], c.dark);
    nk += Q.ear ? `<g transform="rotate(${f2(Q.ear)} 2.72 -5.16)">${ears}</g>` : ears;
    nk += path('M 2.28,-5.06 Q 2.86,-5.44 3.4,-5.0 L 4.3,-4.16 Q 4.6,-3.84 4.38,-3.56 Q 4.08,-3.3 3.72,-3.52 L 3.3,-3.78 Q 2.9,-3.5 2.6,-3.95 Z', c.coat) + circ(2.98, -4.38, 0.52, c.coat) + path('M 2.62,-4.1 Q 2.9,-3.72 3.34,-3.84 Q 3.0,-3.52 2.6,-3.95 Z', mul(c.coat, 0.84));
    nk += path('M 3.9,-4.5 L 4.3,-4.16 Q 4.6,-3.84 4.38,-3.56 Q 4.08,-3.3 3.72,-3.52 L 3.56,-3.62 Q 3.62,-4.1 3.9,-4.5 Z', c.dark) + ell(4.3, -3.9, 0.07, 0.05, '#120d0b') + line('M 3.82,-3.56 Q 4.05,-3.5 4.3,-3.62', '#120d0b', 0.04);
    nk += path(`M 1.12,-3.5 Q ${f2(1.7 + mx)},${f2(-4.5 + my)} 2.34,-5.22 L 2.86,-5.14 Q 2.3,-4.3 1.84,-3.3 Q 1.5,-3.2 1.12,-3.5 Z`, c.mane) + `<g transform="translate(${f2(mx * 0.25)},${f2(my * 0.25)})">` + path('M 2.46,-5.2 Q 2.86,-5.46 3.16,-5.12 L 3.1,-4.96 Q 3.02,-5.1 2.94,-5.02 L 2.9,-4.84 Q 2.8,-5.02 2.72,-4.96 L 2.66,-4.8 Q 2.56,-5.0 2.46,-5.2 Z', c.mane) + path('M 2.6,-5.2 Q 2.86,-5.34 3.06,-5.14 Q 2.84,-5.22 2.6,-5.2 Z', mul(c.mane, 1.25)) + `</g>`;   // (round 10b) the forelock: roverArt's new small three-pointed tuft between the ear and the eye (never over the eye), owner's note
    nk += `<g transform="translate(3.2,-4.74) scale(0.01)">` + sideEye(0, 0, 17, { lidK: 0.64, lidRot: 14 }) + `</g>`;   // (round 10b) as roverArt's horse: the lid parallel to the cheek strap
    nk += line('M 3.74,-4.56 L 3.96,-3.5 M 2.78,-4.5 L 3.8,-4.24', '#3a2a20', 0.07);
    up += Q.neck ? `<g transform="rotate(${f2(Q.neck)} ${M.NECK[0]} ${M.NECK[1]})">${nk}</g>` : nk;
    // tack
    up += line('M -0.05,-3.6 L -0.05,-1.84', '#3a2a20', 0.16) + path('M -1.0,-3.78 L 0.8,-3.78 L 0.9,-3.0 Q -0.1,-2.82 -1.1,-3.0 Z', c.blanket) + line('M -1.02,-3.2 Q -0.1,-3.02 0.86,-3.2', mul(c.blanket, 1.35), 0.07);
    up += path('M -0.95,-3.82 Q -0.9,-4.2 -0.6,-4.02 L 0.45,-4.0 Q 0.62,-4.3 0.78,-4.0 L 0.72,-3.66 L -0.9,-3.66 Z', c.saddle);
    const near = leg(hip('nf'), Q.legs.nf, c.coat, c.dark) + leg(hip('nh'), Q.legs.nh, c.coat, c.dark);
    const sh = o.noShadow ? '' : ell(0.2, 0.02, 3.2 * (1 - 0.5 * Math.max(0, 0.13 - Q.bob)), 0.3 * (1 - 0.8 * Math.max(0, 0.13 - Q.bob)), '#000', 'opacity="0.28" filter="url(#soft)"');
    let s = `<g transform="translate(${r1(o.x)},${r1(o.y)}) scale(${u})">` + sh + `<g transform="scale(${d},1)">` + h + `<g transform="${rot}">${up}</g>` + near + `</g></g>`;
    if (o.rider) {
      // roverArt's seated rider, carried by the saddle point, leaning forward at the gallop and with half the pitch a moment late
      const R = o.rider, rc = R.look, seat = BP([-0.12, -3.86]), rA = moving ? (G.lean || 0) + 0.5 * Q.lagBody(0.03).pitch : 0;
      const rx = o.x + d * seat[0] * u, sy = o.y + seat[1] * u, ry = sy + 1.1 * o.u;
      const rider = puppet(Object.assign({ arms: { L: 'reins', R: 'reins' } }, R, { x: rx, y: ry, u: o.u, seated: true, noShadow: true, turn: d * 0.9, tilt: d * (G === M.GAIT.gallop ? 3 : 0) + (R.tilt || 0) }));
      s += Math.abs(rA) > 0.05 ? `<g transform="rotate(${f2(d * rA)} ${f2(rx)} ${f2(sy)})">${rider}</g>` : rider;
      const a = rA * RAD, hd = [0.5 + 0.12, -4.28 + 3.86], hand = BP([-0.12 + hd[0] * Math.cos(a) - hd[1] * Math.sin(a), -3.86 + hd[0] * Math.sin(a) + hd[1] * Math.cos(a)]);
      const bit = BP(NP([3.95, -3.72])), mid = [(bit[0] + hand[0]) / 2, (bit[1] + hand[1]) / 2 + 0.6];
      s += `<g transform="translate(${r1(o.x)},${r1(o.y)}) scale(${u})"><g transform="scale(${d},1)"><g transform="${rot}">` +
        `<g transform="translate(0.05,-3.72) scale(0.72) translate(-0.05,3.72)">` + line('M 0.05,-3.72 L 0.3,-2.55', rc.pants, 0.78) + line('M 0.3,-2.45 L 0.34,-2.1', '#3a2a20', 0.07) + path('M -0.02,-2.5 L 0.62,-2.5 L 0.66,-2.2 Q 0.95,-2.2 0.98,-1.98 L -0.04,-1.98 Z', rc.boots) + `</g></g>` +
        line(`M ${P(bit)} Q ${P(mid)} ${P(hand)}`, '#3a2a20', 0.05) + `</g></g>`;
    }
    return s;
  }
  // a cast list on one card, like ROVER.puppets(): who 'horse' is a horse alone, any other who rides one
  g.ROVER_EXTRA.ride2 = (list, t, size) => { uidN = 0; CAMO = null; CUR = ''; NOW = t || 0; const W = size.w, H = size.h;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" style="display:block">${DEFS}` +
      list.map((c) => horse2(Object.assign({ x: c.x, y: c.y, u: c.u, t: t || 0, dir: 1, gait: 'gallop' }, (c.o || {}).horse || {}, { noShadow: (c.o || {}).noShadow },
        c.who && c.who !== 'horse' ? { rider: Object.assign({ look: SHEET_CAST[c.who](), t: t || 0, seed: 7 }, c.o || {}, { horse: undefined }) } : {}))).join('') + `</svg>`; };
  g.ROVER_EXTRA.horse2 = horse2; g.ROVER_EXTRA.horseMath = M;
  // (round 7b) roverArt's own 2D deer (the 'hunt' beat's buck), drawn alone on a card: o.deer = { dir (-1 faces left),
  // alertAt (s: the head comes up on that drawing) }; sized to the cast like in the hunt beat (k 1.05 next to u 52)
  g.ROVER_EXTRA.deer2 = (list, t, size) => { uidN = 0; CAMO = null; CUR = ''; NOW = t || 0; const W = size.w, H = size.h, tt = Math.floor((t || 0) * 12 + 1e-6) / 12;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" style="display:block">${DEFS}` +
      list.map((c) => { const D = (c.o || {}).deer || {}, al = D.alertAt != null && tt >= D.alertAt - 1e-6;
        return `<g transform="translate(${c.x},${c.y}) scale(${D.dir ?? -1},1)">` + deer(0, 0, (c.u * 1.05) / 52, al) + `</g>`; }).join('') + `</svg>`; };
}

export const KIT_HORSE = `const HORSE_MATH = (${HORSE_MATH.toString()})();\n  (${KIT_HORSE_FN.toString()})();`;
