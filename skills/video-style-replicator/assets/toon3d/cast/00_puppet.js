/* puppet.js - clean drawn people: even dark outline, soft shades, big head on a small body, tubes for arms and legs, real hands.
   After ink.js. TOON.puppet.add(name, spec) · TOON.actor(name, state) -> {draw(K), points, bounds} · TOON.act(name, score, opts) -> state(t)
   cm, y down (up = negative), origin = floor between the feet. L / R = left / right on the screen when the figure faces us. Pure functions of t. */
(function (g) {
  const T = g.TOON = g.TOON || {}, D = Math.PI / 180, TAU = Math.PI * 2;
  const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k, sm = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
  const V = (x, y) => [x, y], add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k], sub = (a, b) => [a[0] - b[0], a[1] - b[1]], len = a => Math.hypot(a[0], a[1]), dot = (a, b) => a[0] * b[0] + a[1] * b[1];
  const nor = a => { const l = len(a) || 1; return [a[0] / l, a[1] / l]; }, mixp = (a, b, k) => [lerp(a[0], b[0], k), lerp(a[1], b[1], k)], rotp = (p, a) => { const c = Math.cos(a), s = Math.sin(a); return [p[0] * c - p[1] * s, p[0] * s + p[1] * c]; }, u2 = a => [Math.cos(a), Math.sin(a)];
  const near = (a, b) => { while (a - b > 180) a -= 360; while (a - b < -180) a += 360; return a; };                     // the same angle, as close to b as possible
  const LOOK = T.look || {}, INK = LOOK.ink || '#202020', SHADE = (LOOK.shadow || {}).colour || '#303030', CAST = {}, PX = s => 1.9 * Math.pow(Math.max(s, .05), .7);
  const mix = (a, b, k) => T.mix(a, b, clamp(k)), alpha = (c, a) => T.alpha(c, a);
  const PU = T.puppet = { INK, px: PX, cast: CAST };

  /* ================= PEN: every shape = the ink a little bigger, then the colour. So lines never cross inside a form ================= */
  function pen(K, st) {
    const c = K.ctx, s = K.s, ov = K.over || 1, L = PX(s / ov) * ov / s * (st.line || 1), P = { K, c, L, s, det: s / ov };
    const lt = st.light, x0 = st._cx || 0, W = 34;                                                                          // light of the place: a colour becomes a soft run from the lit side to the far side
    const flat = P.flat = (col, x) => { if (!lt || !lt.side) return col; const q = clamp((x - x0) / W * lt.side, -1, 1); return q > 0 ? (lt.warm ? mix(col, lt.warmTo || '#fff0c8', .3 * lt.warm * q) : col) : mix(col, lt.darkTo || SHADE, -q * .42 * (lt.dark == null ? .6 : lt.dark)); };
    P.col = col => { if (!lt || !lt.side || typeof col !== 'string') return col; const G = c.createLinearGradient(x0 - W, 0, x0 + W, 0); for (const q of [-1, -.4, .25, 1]) G.addColorStop((q + 1) / 2, flat(col, x0 + q * W)); return G; };
    P.smooth = (pts, closed = true) => {                                                                                     // soft curve through points; [x,y,1] = a corner
      const n = pts.length, at = i => closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)]; c.moveTo(pts[0][0], pts[0][1]);
      for (let i = 0; i < (closed ? n : n - 1); i++) { const a = at(i), b = at(i + 1), p = a[2] ? a : at(i - 1), q = b[2] ? b : at(i + 2), k = 1 / 6; c.bezierCurveTo(a[0] + (b[0] - p[0]) * k, a[1] + (b[1] - p[1]) * k, b[0] - (q[0] - a[0]) * k, b[1] - (q[1] - a[1]) * k, b[0], b[1]); }
      if (closed) c.closePath();
    };
    P.poly = pts => { c.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) c.lineTo(pts[i][0], pts[i][1]); c.closePath(); };
    P.shape = (path, fill, o = {}) => {                                                                                       // path = () => {...} or points
      const go = typeof path === 'function' ? path : () => (o.sharp ? P.poly(path) : P.smooth(path)); c.lineJoin = c.lineCap = 'round';
      c.beginPath(); go(); if (o.line !== false) { c.lineWidth = 2 * L * (o.w || 1); c.strokeStyle = o.line || INK; c.stroke(); } if (fill) { c.fillStyle = typeof fill === 'string' ? P.col(fill) : fill; c.fill(); }
      if (o.inside) { c.save(); c.beginPath(); go(); c.clip(); o.inside(P); c.restore(); }
    };
    P.line = (pts, o = {}) => { c.beginPath(); if (o.sharp) { c.moveTo(pts[0][0], pts[0][1]); for (const p of pts) c.lineTo(p[0], p[1]); } else P.smooth(pts, false); c.lineCap = c.lineJoin = 'round'; c.lineWidth = o.cm || L * (o.w || .55); c.strokeStyle = o.colour || INK; if (o.alpha != null) c.globalAlpha *= o.alpha; c.stroke(); if (o.alpha != null) c.globalAlpha /= o.alpha; };
    P.dot = (x, y, rx, ry, col, a = 1) => { c.beginPath(); c.ellipse(x, y, Math.max(rx, .01), Math.max(ry == null ? rx : ry, .01), 0, 0, TAU); c.fillStyle = col; if (a !== 1) c.globalAlpha *= a; c.fill(); if (a !== 1) c.globalAlpha /= a; };
    P.glow = (x, y, rx, ry, col, a = 1) => { const G = c.createRadialGradient(0, 0, 0, 0, 0, 1); G.addColorStop(0, alpha(col, a)); G.addColorStop(.55, alpha(col, a * .55)); G.addColorStop(1, alpha(col, 0)); c.save(); c.translate(x, y); c.scale(Math.max(rx, .01), Math.max(ry, .01)); c.beginPath(); c.arc(0, 0, 1, 0, TAU); c.fillStyle = G; c.fill(); c.restore(); };
    // ---------- tubes: a = {p:[[x,y],...], r:[...]} (dense middle line with radii)
    const union = P.union = (a, grow, cap0, cap1) => {
      const p = a.p, r = a.r, n = p.length; c.beginPath();
      for (let i = 0; i < n; i++) {
        const R = r[i] + grow; if ((i || cap0) && (i < n - 1 || cap1)) { c.moveTo(p[i][0] + R, p[i][1]); c.arc(p[i][0], p[i][1], R, 0, TAU); }
        if (i) { let A = p[i - 1], B = p[i]; const d = nor(sub(B, A)), q = r[i - 1] + grow, m = [-d[1], d[0]]; if (i === 1 && !cap0) A = add(A, d, -grow); if (i === n - 1 && !cap1) B = add(B, d, grow); c.moveTo(A[0] - m[0] * q, A[1] - m[1] * q); c.lineTo(B[0] - m[0] * R, B[1] - m[1] * R); c.lineTo(B[0] + m[0] * R, B[1] + m[1] * R); c.lineTo(A[0] + m[0] * q, A[1] + m[1] * q); c.closePath(); }
      }
    };
    P.tube = (a, fill, o = {}) => { const c0 = o.cap0 !== false, c1 = o.cap1 !== false; if (o.line !== false && !o.fillOnly) { union(a, L * (o.w || 1), c0, c1); c.fillStyle = o.line || INK; c.fill(); } if (fill && !o.inkOnly) { union(a, 0, c0, c1); c.fillStyle = typeof fill === 'string' ? P.col(fill) : fill; c.fill(); } };
    // a band along a tube: off -1..1 = where across (number or function of the light), w = share of the width, u0..u1 along
    P.band = (a, off, w, u0, u1, col, al = 1) => {
      const p = a.p, r = a.r, n = p.length, S = [0]; for (let i = 1; i < n; i++) S.push(S[i - 1] + len(sub(p[i], p[i - 1]))); const tot = S[n - 1] || 1, out = []; let R = 0, cnt = 0;
      const pt = d => { let i = 1; while (i < n - 1 && S[i] < d) i++; const k = (d - S[i - 1]) / (S[i] - S[i - 1] || 1), e = nor(sub(p[Math.min(n - 1, i + 1)], p[Math.max(0, i - 2)])), m = [-e[1], e[0]], q = lerp(r[i - 1], r[i], k), o = typeof off === 'function' ? off(m) : off; R += q; cnt++; return add(mixp(p[i - 1], p[i], k), m, o * q); };
      if (typeof off === 'function') { const e = nor(sub(p[n - 1], p[0])), m0 = off([-e[1], e[0]]), f0 = off; off = m => m0 * .6 + f0(m) * .4; } const N = 9; for (let i = 0; i <= N; i++) out.push(pt(tot * lerp(u0, u1, i / N))); c.beginPath(); P.smooth(out, false); c.lineCap = c.lineJoin = 'round'; c.lineWidth = Math.max(.05, w * 2 * R / cnt); c.strokeStyle = col; if (al !== 1) c.globalAlpha *= al; c.stroke(); if (al !== 1) c.globalAlpha /= al;
    };
    let ls = lt && lt.side ? lt.side : -1, up = -.75; if (st._lie) { ls = lerp(ls, st._lie.dir, st._lie.k); up = lerp(up, -.35, st._lie.k); } P.ls = ls; const LV = P.LV = nor([ls, up]); P.lit = k => m => k * dot(m, LV);                     // how far to the lit side
    // cloth or skin on a tube: soft dark side, clear light strip, both follow the light
    P.shadeTube = (a, C, o = {}) => { const u0 = o.u0 == null ? .02 : o.u0, u1 = o.u1 == null ? .98 : o.u1, k = o.k || 1; P.band(a, P.lit(-.62), .34, u0, u1, C.dark, .34 * k); P.band(a, P.lit(-.76), .22, u0, u1, C.dark, .42 * k); if (o.lightK !== 0) { P.band(a, P.lit(.36), .3, u0 + .05, u1 - .12, C.light, .28 * k); P.band(a, P.lit(.5), .11, o.l0 == null ? .12 : o.l0, o.l1 == null ? .62 : o.l1, C.light, .85 * k); } };
    return P;
  }
  const curve3 = (p0, p1, p2, r0, r1, r2, soft = .62, n = 10) => {                                                             // shoulder, elbow, wrist -> one soft bent line
    const l1 = len(sub(p1, p0)), l2 = len(sub(p2, p1)), t = Math.min(l1, l2) * soft, a = l1 > .01 ? add(p1, sub(p0, p1), t / l1) : p1, b = l2 > .01 ? add(p1, sub(p2, p1), t / l2) : p1, p = [p0], r = [r0];
    for (let i = 0; i <= n; i++) { const u = i / n, v = 1 - u; p.push([v * v * a[0] + 2 * u * v * p1[0] + u * u * b[0], v * v * a[1] + 2 * u * v * p1[1] + u * u * b[1]]); r.push(u < .5 ? lerp(lerp(r0, r1, 1 - t / (l1 || 1)), r1, u * 2) : lerp(r1, lerp(r1, r2, t / (l2 || 1)), u * 2 - 1)); } p.push(p2); r.push(r2); return { p, r };
  };
  const cat = (P, n = 6) => {                                                                                                // points with any number of values -> dense soft curve
    const N = P.length, at = i => P[clamp(i, 0, N - 1)], out = []; for (let i = 0; i < N - 1; i++) for (let k = 0; k < n; k++) { const t = k / n, a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2); out.push(b.map((v, j) => .5 * (2 * v + (c[j] - a[j]) * t + (2 * a[j] - 5 * v + 4 * c[j] - d[j]) * t * t + (3 * v - a[j] - 3 * c[j] + d[j]) * t * t * t))); } out.push(P[N - 1].slice()); return out;
  };

  /* ================= FACES. o = how far the lid is open (0 shut, .5 deadpan, 1 wide), s = slope of the lid, c = bend of a shut lid (+ smiling, - sleeping)
     brows: y up, a inner end down (+ = cross), h arch · mouth: w width, o open, c smile, k one side up, x shift, r roundness ================= */
  const F0 = { oL: .5, oR: .5, sL: 0, sR: 0, cL: -.4, cR: -.4, byL: 0, byR: 0, baL: 0, baR: 0, bhL: .5, bhR: .5, mw: 5.4, mo: 0, mc: 0, mk: 0, mx: 0, mr: 0, bag: .6, blush: .5, big: 1, teeth: 0, sweat: 0, low: 0 };
  const both = (o, ...ks) => { const r = {}; for (const k in o) { if (ks.includes(k)) { r[k + 'L'] = o[k]; r[k + 'R'] = o[k]; } else r[k] = o[k]; } return r; }, B2 = o => both(o, 'o', 's', 'c', 'by', 'ba', 'bh');
  const EX = PU.faces = {
    neutral: B2({ o: .5, by: 0, bh: .25, mc: .02 }),
    bored: B2({ o: .34, by: -.8, ba: -3, bh: .1, mc: -.25, mw: 6, bag: 1 }),
    browup: { ...B2({ o: .5, bh: .2, mc: .1 }), oR: .62, byR: 3.4, bhR: 1.7, baR: 2, byL: -.6, baL: 2, mk: .5, mw: 6 },
    surprised: B2({ o: 1, by: 4.4, bh: 1.3, mw: 3.4, mo: 3, mr: 1, bag: 0 }),
    worried: B2({ o: .78, by: 1.6, ba: -13, bh: .3, mc: -.6, mw: 6, bag: .4, sweat: 0 }),
    smug: { ...B2({ o: .42, bh: .3, mc: .7, mw: 8, mk: 1.1, mx: 1.6 }), byR: 2.8, bhR: 1.6, byL: -.8 },
    happy: B2({ o: .7, by: 2, bh: 1, mc: 1.35, mw: 9, blush: 1, bag: .2, low: .35 }),
    asleep: B2({ o: 0, c: -1, by: -.6, ba: -5, bh: .8, mc: .1, mw: 4, bag: .3 }),
    annoyed: B2({ o: .42, s: 7, by: -2.2, ba: 13, bh: .1, mc: -.75, mw: 6.4 }),
    thinking: { ...B2({ o: .6, bh: .4, mc: -.25, mw: 4.6, mx: 2.2, mk: .5 }), byL: 3, bhL: 1.4, byR: -1, baR: 8 },
    laughing: B2({ o: 0, c: 1.2, by: 3, bh: 1.3, mc: 1.5, mw: 11, mo: 7, blush: 1, bag: 0, teeth: 1 }),
    shocked: B2({ o: 1.12, by: 6, ba: -6, bh: 1.5, mw: 6, mo: 8.5, mr: 1, bag: 0, big: .9 }),
    sad: B2({ o: .45, s: -6, by: .6, ba: -15, bh: .2, mc: -.9, mw: 6 }),
    suspicious: { ...B2({ o: .34, by: -1.4, ba: 7, bh: .2, mc: -.2, mw: 5, low: .4 }), byR: 1.6, bhR: 1.2, baR: -2 },
    proud: B2({ o: 0, c: -.8, by: 3.2, bh: 1.2, mc: .9, mw: 7.4, blush: .8, bag: .2 }),
    tired: B2({ o: .24, s: -4, by: -.4, ba: -7, bh: .2, mc: -.35, mw: 5.4, bag: 1.5 }),
  };
  const face = n => { const e = typeof n === 'string' ? EX[n] : n; if (!e) throw new Error('puppet: no face "' + n + '"'); return { ...F0, ...e }; }, mixF = (a, b, k) => { const r = {}; for (const q in F0) r[q] = lerp(a[q], b[q], k); return r; };
  const MOUTH = PU.mouths = { M: { w: 5.2, o: 0, r: 0 }, A: { w: 6.6, o: 6, r: .55 }, E: { w: 8.2, o: 2.8, r: .1 }, O: { w: 3.8, o: 4.8, r: 1 }, F: { w: 5.8, o: 1.1, r: 0 }, U: { w: 2.8, o: 2.6, r: 1 }, S: { w: 6.6, o: 1.1, r: 0 } };

  /* ================= HANDS. Local: x = along the fingers, y = the thumb's side. A finger = [base x, base y, angle, length, bend, in front (1) or behind (-1) of what is held] ================= */
  const HS = {
    rest: { f: [[2.4, 3.1, 8, 7.4, -8, 1], [3, 1, 2, 8.2, -10, 1], [2.8, -1.2, -5, 7.8, -12, 1], [2, -3.2, -13, 6.4, -14, 1]], t: [-.8, 3.4, 30, 5.6, -16, 1], pr: 4.8 },
    open: { f: [[2, 3, 28, 9.4, 0, 1], [3, 1.2, 9, 10.2, 0, 1], [3, -1.2, -10, 9.8, 0, 1], [2, -3, -30, 8.4, 0, 1]], t: [-1, 3, 82, 8.4, -8, 1], pr: 5 },
    palm: { f: [[2, 3.1, 20, 8.6, 4, 1], [3, 1.2, 6, 9.2, 2, 1], [3, -1.2, -8, 8.8, -2, 1], [2, -3.1, -22, 7.4, -4, 1]], t: [-1.2, 3.2, 66, 8.2, -16, 1], pr: 5.1 },
    flat: { f: [[2.4, 3.2, 3, 9, 0, 1], [3, 1.1, 1, 10, 0, 1], [3, -1.1, -1, 9.6, 0, 1], [2.4, -3.2, -4, 8, 0, 1]], t: [-1, 3, 30, 7, -10, 1], pr: 4.8 },
    point: { f: [[2.4, 2.6, 0, 11.6, 0, 1], [3.1, .3, -6, 4, -30, 1], [2.7, -1.9, -14, 3.6, -30, 1], [1.6, -3.7, -24, 3, -30, 1]], t: [-.8, 2.8, 14, 6.4, -34, 1], pr: 4.9 },
    fist: { f: [[2.2, 3, 4, 3.2, -30, 1], [2.9, 1, 0, 3.6, -30, 1], [2.7, -1.1, -6, 3.4, -30, 1], [1.9, -3.1, -14, 2.8, -30, 1]], t: [-.6, 2.7, 6, 6.2, -46, 1], pr: 5 },
    thumb: { f: [[2.2, 3, 4, 3.2, -30, 1], [2.9, 1, 0, 3.6, -30, 1], [2.7, -1.1, -6, 3.4, -30, 1], [1.9, -3.1, -14, 2.8, -30, 1]], t: [-1.2, 3, 94, 9, 8, 1], pr: 5 },
    grip: { f: [[.4, 5.4, 3, 6, 0, 1], [1.2, 1.8, 0, 6.8, 0, 1], [1.2, -1.8, 0, 6.6, 0, 1], [.4, -5.2, -3, 5.4, 0, 1]], t: [1, 5, 40, 7.4, -22, -1], pr: 5.2 },
    pinch: { f: [[2.4, 2.6, 16, 7.6, 30, 1], [3, .5, -4, 7, -34, 1], [2.6, -1.7, -12, 6.2, -40, 1], [1.7, -3.5, -20, 5, -44, 1]], t: [-.6, 3, 44, 8, -26, 1], pr: 4.8 },
    clip: { f: [[2.4, 3, 6, 8, 0, -1], [3, 1, 2, 9, 0, -1], [2.9, -1.1, -3, 8.6, 0, -1], [2.2, -3.1, -9, 7.4, 0, -1]], t: [0, 3, 14, 8.6, -14, 1], pr: 4.9 },           // a sheet: thumb on top, fingers behind
    tuck: { f: [[1.6, 3.2, 4, 6.4, 0, 1], [2, 1, 2, 7, 0, 1], [2, -1.1, -2, 6.8, 0, 1], [1.5, -3.1, -5, 6, 0, 1]], t: [-1, 2.8, 40, 5.4, -20, 1], pr: 4.4 },
    spread: { f: [[1.8, 3.2, 40, 9.8, 0, 1], [3, 1.3, 14, 10.8, 0, 1], [3, -1.3, -13, 10.4, 0, 1], [1.8, -3.2, -40, 9, 0, 1]], t: [-1.4, 3, 98, 9, 4, 1], pr: 5 },
  };
  PU.hands = Object.keys(HS); const hv = PU.handOf = n => { const h = HS[n]; if (!h) throw new Error('puppet: no hand "' + n + '"'); return [h.pr, ...h.t, ...h.f.flat()]; };                  // a hand as a row of numbers: [palm, thumb 6, fingers 4 x 6]
  const FR = 2.3, TR = 2.5;
  function drawHand(P, A, spec, item) {                                                                                      // A = {h (numbers), c (palm centre), a (angle, radians), fy (thumb side -1..1), w (wrist), k}
    const c = P.c, h = A.h, k = A.k, S = spec.skin, col = P.flat(S.base, A.c[0]), C = { base: col, dark: P.flat(S.dark, A.c[0]), light: P.flat(S.light, A.c[0]) };
    c.save(); c.translate(A.c[0], A.c[1]); c.rotate(A.a); c.scale(k, k); const L0 = P.L, LV = rotp(P.LV, -A.a), lit = q => m => q * dot(m, LV); P.L = L0 / k; const fy = A.fy;
    const digit = (i, r) => { const o = 1 + i * 6, b = [h[o], h[o + 1] * fy], a = h[o + 2] * D * fy, l = h[o + 3], bd = h[o + 4] * D * fy, m = add(b, u2(a), l * .5), e = add(m, u2(a + bd), l * .5); return { a: curve3(b, m, e, r, r, r * .96, .7, 4), z: h[o + 5], l }; };
    const dig = [digit(0, TR), digit(1, FR), digit(2, FR), digit(3, FR), digit(4, FR)];
    const paint = d => { P.tube(d.a, col); P.band(d.a, lit(-.56), .42, .1, 1, C.dark, .55); if (d.l > 5) P.band(d.a, lit(.42), .16, .3, .9, C.light, .8); };
    const thumbUnder = Math.abs(fy) < .35;
    for (const i of [4, 3, 2, 1]) if (dig[i].z < 0) paint(dig[i]); if (dig[0].z < 0) paint(dig[0]);
    const palm = () => { P.shape(() => { c.moveTo(h[0], 0); c.arc(0, 0, h[0], 0, TAU); }, col, { inside: () => { P.dot(-LV[0] * h[0] * .34, -LV[1] * h[0] * .34, h[0] * 1.02, h[0] * 1.02, C.dark, .5); P.dot(LV[0] * h[0] * .2, LV[1] * h[0] * .2, h[0] * .98, h[0] * .98, col); } }); };
    if (dig[2].z < 0) palm(); else if (dig[0].z < 0) palm();
    if (item) { P.L = L0; c.restore(); item(); c.save(); c.translate(A.c[0], A.c[1]); c.rotate(A.a); c.scale(k, k); P.L = L0 / k; }
    if (thumbUnder && dig[0].z > 0) paint(dig[0]);
    for (const i of [4, 3, 2, 1]) if (dig[i].z >= 0) paint(dig[i]);
    if (dig[2].z >= 0 && dig[0].z >= 0) { palm(); }
    if (!thumbUnder && dig[0].z >= 0) paint(dig[0]);
    P.L = L0; c.restore();
  }

  /* ================= SPEC ================= */
  const DIM = { leg: 46, tor: 40, hw: 25, hh: 29, egg: .07, sw: 16, ws: 15, wh: 17.5, dep: .74, arm: 18.6, fore: 17.8, ar: 6.8, aw: 5.7, lr: 8.2, lw: 7, hip: 8.6, neck: 5, nk: 6.4, k: 1, hand: 1, head: 1 };
  const tones = (b, dark, light) => ({ base: b, dark: dark || mix(b, SHADE, .34), light: light || mix(b, '#ffffff', .42) });
  PU.add = (name, sp) => {
    const s = { name, ...sp, dim: { ...DIM, ...(sp.dim || {}) } }, t = c => typeof c === 'string' ? tones(c) : { ...tones(c.base), ...c }; for (const k of ['skin', 'hairC', 'top', 'pants', 'shoe', 'shirt', 'tieC', 'cuffC', 'skirt', 'band']) if (s[k]) s[k] = t(s[k]); s.seed = T.hash(name) % 900; s.puppet = true; CAST[name] = s; if (PU.table) PU.table[name] = s; return s;
  };

  /* ================= POSES: written for somebody who looks to the right; x forward. b:[x,y] = from the base of the neck, on the body; to:[x,y] = cm from the floor point ================= */
  const AT = { chin: [3, 3], mouth: [6, -10], cheek: [-15, -6], brow: [2, -30], crown: [-4, -52], heart: [6, 15], belly: [4, 26], hip: [-17, 33], ear: [-22, -16], temple: [-16, -26] };
  const feet = (a, b, o = {}) => ({ fL: { x: -a, y: 0, yaw: o.yL == null ? 10 : o.yL, r: 0 }, fR: { x: b, y: 0, yaw: o.yR == null ? 34 : o.yR, r: 0 } });
  const PO = PU.poses = {
    stand: o => ({ yaw: o.yaw == null ? 30 : o.yaw, lean: o.lean || 0, ...feet(8.5, 8.5, o.yaw > 50 ? { yL: 62, yR: 78 } : {}), L: { b: [-22, 49.4], hand: 'rest' }, R: { b: [21, 49.2], hand: 'rest' } }),
    front: () => ({ yaw: 0, ...feet(8.6, 8.6, { yL: -16, yR: 16 }), L: { b: [-22.5, 49.4], hand: 'rest' }, R: { b: [22.5, 49.4], hand: 'rest' } }),
    hips: () => ({ yaw: 16, ...feet(10, 10, { yL: -14, yR: 34 }), L: { b: [-20.5, 32], hand: 'fist', el: -1, rot: 62 }, R: { b: [19.5, 32], hand: 'fist', el: 1, rot: 118 } }),
    point: o => ({ yaw: 34, ...feet(8, 9), lean: 2, L: { b: [-21, 48], hand: 'rest' }, R: o.at ? { aim: o.at, hand: 'point' } : { b: [46, o.up == null ? 2 : o.up], hand: 'point', fl: -1 } }),
    explain: (o, t) => ({ yaw: 18, ...feet(9, 9), lean: 1, L: { b: [-33, 23 + 1.4 * Math.sin(t * 3.1)], hand: 'palm', rot: -142 + 4 * Math.sin(t * 3.1), fl: -1 }, R: { b: [36, 16 + 2 * Math.sin(t * 3.1 + 1.1)], hand: 'palm', rot: -36 - 5 * Math.sin(t * 3.1 + 1.1), fl: -1 } }),
    shrug: o => ({ yaw: 10, ...feet(9, 9), up: 5 * (o.k == null ? 1 : o.k), nod: -3, tilt: 7, L: { b: [-37, 13], hand: 'palm', rot: -156, fl: -1 }, R: { b: [36.5, 14.5], hand: 'palm', rot: -24, fl: -1 } }),
    crossed: () => ({ yaw: 14, ...feet(9.5, 9.5), lean: -2, L: { b: [13.5, 18.5], hand: 'tuck', rot: -14, el: -1, front: 2.2, fl: 1 }, R: { b: [-11.5, 21.5], hand: 'tuck', rot: -168, el: 1, front: 2.1, fl: 1 } }),
    folder: () => ({ yaw: 24, ...feet(8.5, 8.5), L: { b: [8, 24], hand: 'clip', rot: -26, el: -1, front: 2.2 }, R: { b: [21.5, 49], hand: 'rest' } }),
    paper: () => ({ yaw: 16, ...feet(8.5, 8.5), nod: 9, L: { b: [-12.5, 28], hand: 'clip', rot: -52, front: 2.1, fl: 1 }, R: { b: [14.5, 27], hand: 'clip', rot: -128, front: 2.2, fl: 1 } }),
    mug: () => ({ yaw: 22, ...feet(8.5, 8.5), L: { b: [-22.5, 48.6], hand: 'rest' }, R: { b: [20, 17], hand: 'grip', rot: -168, el: 1, front: 2.2, fl: 1 } }),
    sip: () => ({ yaw: 22, ...feet(8.5, 8.5), nod: -4, L: { b: [-22.5, 48.6], hand: 'rest' }, R: { b: [15, -6], hand: 'grip', rot: -172, el: 1, front: 3, fl: 1 } }),
    laser: o => ({ yaw: 40, ...feet(8, 10), L: { b: [-21, 48], hand: 'rest' }, R: o.at ? { aim: o.at, hand: 'pinch', reach: .8 } : { b: [35, 6], hand: 'pinch', rot: -14, fl: -1 } }),
    clap: (o, t) => { const q = .5 + .5 * Math.sin(t * TAU * (o.rate || 3.4) + (o.ph || 0)), d = 2.5 + 7.5 * q * q; return { yaw: 20, ...feet(8.5, 8.5), L: { b: [4 - d, 16 + q * 2], hand: 'flat', rot: -46 - q * 10, front: 2.1, fl: 1 }, R: { b: [9 + d, 15 + q * 2], hand: 'flat', rot: -128 + q * 10, front: 2.2, fl: 1 } }; },
    think: () => ({ yaw: 24, ...feet(8.5, 8.5), tilt: 4, L: { b: [6, 24], hand: 'tuck', rot: -8, el: -1, front: 2.1 }, R: { b: [19, 6.5], hand: 'point', rot: -118, el: 1, front: 3, fl: 1 } }),
    facepalm: () => ({ yaw: 18, ...feet(8.5, 8.5), nod: 13, lean: 3, L: { b: [-22.5, 48.6], hand: 'rest' }, R: { b: [9, -20], hand: 'flat', rot: -122, el: 1, front: 3, fl: 1 } }),
    wave: (o, t) => ({ yaw: 18, ...feet(8.5, 8.5), L: { b: [-22.5, 48.6], hand: 'rest' }, R: { b: [41 + 2.6 * Math.sin(t * 9), -8], hand: 'open', rot: -80 + 17 * Math.sin(t * 9 + .5), el: 1, fl: -1 } }),
    reach: o => ({ yaw: 56, ...feet(8, 11), lean: 6, L: { b: [-15, 47.5], hand: 'rest' }, R: o.at ? { to: o.at, hand: o.hand || 'open' } : { b: [40, 10], hand: 'open', rot: -6, fl: -1 } }),
    cup: o => ({ yaw: o.yaw == null ? 20 : o.yaw, lean: o.lean || 0, ...(o.lean ? { hx: o.lean * .3, fL: { x: 7, y: 0, yaw: -14, r: 0 }, fR: { x: 14, y: 1.2, yaw: 58, r: 12 } } : feet(8.5, 8.5)), L: { b: [-5.5, 19], hand: 'grip', rot: -16, front: 2.1, fl: 1 }, R: { b: [17, 18], hand: 'grip', rot: -164, front: 2.2, fl: 1 } }),                     // the mug between two hands: hold:{both: gear.mug({mid:1})}
    cupsip: o => ({ yaw: o.yaw == null ? 20 : o.yaw, lean: o.lean || 0, ...(o.lean ? { hx: o.lean * .3, fL: { x: 7, y: 0, yaw: -14, r: 0 }, fR: { x: 14, y: 1.2, yaw: 58, r: 12 } } : feet(8.5, 8.5)), nod: -3, L: { b: [-5.5, 1], hand: 'grip', rot: -10, front: 3, fl: 1 }, R: { b: [18.5, 0], hand: 'grip', rot: -170, front: 3.1, fl: 1 } }),
    against: o => ({ yaw: 30, lean: -8, hx: -2, fL: { x: -3, y: 0, yaw: 36, r: 0 }, fR: { x: 13, y: 1.4, yaw: 64, r: -14 }, L: { b: [-20, 48], hand: 'rest' }, R: { b: [18, 18], hand: 'grip', rot: -166, el: 1, front: 2.2, fl: 1 } }),   // leans with the shoulder on a frame at its left
    give: o => ({ yaw: 44, ...feet(9, 8.5), lean: 3, L: { b: [-20, 48], hand: 'rest' }, R: { b: [33, 21], hand: 'flat', rot: -4, front: 2.2, fl: -1 } }),
    push: o => ({ yaw: 62, ...feet(9, 12), lean: 7, nod: 5, L: { b: [-14, 47.5], hand: 'rest' }, R: o.at ? { to: o.at, hand: 'point', rot: o.rot == null ? 6 : o.rot, fl: -1 } : { b: [39, 24], hand: 'point', rot: 4, fl: -1 } }),
    hang: () => ({ yaw: 20, ...feet(8.5, 8.5), lean: 4, nod: 12, up: -2, L: { b: [-20, 43], hand: 'rest' }, R: { b: [22, 43], hand: 'rest' } }),
    lean: o => ({ yaw: 42, ...feet(12, 6), lean: 20 * (o.k == null ? 1 : o.k), hx: -7, nod: 2, L: { to: [14, o.y == null ? -76 : o.y], hand: 'flat', rot: 12, fl: 1, front: 2.1 }, R: { to: [36, o.y == null ? -76 : o.y], hand: 'flat', rot: 8, fl: -1, front: 2 } }),
    leanover: o => ({ yaw: 60, ...feet(10, 8), lean: 34 * (o.k == null ? 1 : o.k), hx: -9, nod: 8, L: { b: [-6, 37], hand: 'rest', rot: 70 }, R: { b: [14, 38], hand: 'rest', rot: 80 } }),
    sit: o => ({ yaw: o.yaw == null ? 34 : o.yaw, seat: o.seat || 45, fL: { x: 12, y: 0, yaw: 20, r: 0 }, fR: { x: 27, y: 0, yaw: 44, r: 0 }, L: { b: [2, 38], hand: 'rest', rot: 30, front: 2.1 }, R: { b: [22, 37], hand: 'rest', rot: 42, front: 2 } }),
    desk: o => ({ ...PO.sit(o), lean: 5, L: { to: [6, -(o.y || 76)], hand: 'flat', rot: 14, fl: 1, front: 2.2 }, R: { to: [32, -(o.y || 76)], hand: 'flat', rot: -174, fl: 1, front: 2.1 } }),
    type: (o, t) => ({ ...PO.sit(o), lean: 7, nod: 5, L: { to: [12, -(o.y || 76) - 2.4 * Math.abs(Math.sin(t * 13))], hand: 'rest', rot: 16, fl: 1, front: 2.2 }, R: { to: [33, -(o.y || 76) - 2.4 * Math.abs(Math.sin(t * 13 + 1.7))], hand: 'rest', rot: 6, fl: -1, front: 2.1 } }),
    slump: o => ({ ...PO.sit(o), lean: 26, nod: 34, L: { to: [14, -(o.y || 77)], hand: 'rest', rot: 6, fl: 1, front: 2.2 }, R: { to: [38, -(o.y || 77)], hand: 'rest', rot: 0, fl: -1, front: 2.1 } }),
    bed: o => ({ lie: 1, yaw: 58, turn: o.turn == null ? 34 : o.turn, nod: 0, ...feet(3, 4, { yL: 60, yR: 60 }), L: { b: [2, 30], hand: 'rest', rot: 34, front: 2.1 }, R: { b: [8, 25], hand: 'rest', rot: 158, front: 2.2 } }),
    sleep: o => {                                                                                                             // on the side towards us (k 0), on the back (.5), away from us (1)
      const q = clamp(o.k == null ? 0 : o.k), z = Math.sin(q * Math.PI), z2 = z * z, m = (a, b, c) => q < .5 ? lerp(a, b, sm(0, 1, q * 2)) : lerp(b, c, sm(0, 1, q * 2 - 1));
      return { lie: 1, side: 1, yaw: q * 180 + 6 * (1 - q), turn: m(4, 82, 184), tilt: m(-3, 0, 2), nod: m(7, 0, 5), fL: { x: m(-7, -3, 7), y: m(5, 0, 3), yaw: m(-12, 70, 190), r: 0 }, fR: { x: m(5, 4, -6), y: m(1, 2, 0), yaw: m(24, 80, 170), r: 0 },
        L: { b: [m(1, 5, 18), m(5.5, 27, 38)], hand: q > .72 ? 'rest' : 'flat', rot: m(-26, 30, 84), front: q > .6 ? 1 : 2.2 }, R: { b: [m(-1, 9, -8), m(20, 24, 20)], hand: 'rest', rot: m(172, 150, 30), front: q > .6 ? -1 : 2.1 } }; },
    roll: (o, t) => { const u = clamp(t / (o.time || 1.15)), e = u * u * u * (u * (u * 6 - 15) + 10); return PO.sleep({ k: lerp(o.from == null ? 0 : o.from, o.to == null ? 1 : o.to, e) }); },
    crouch: o => ({ yaw: 58, sq: 24 * (o.k == null ? 1 : o.k), lean: 18, hx: -6, ...feet(9, 9), L: { b: [2, 36], hand: 'rest', front: 2.1 }, R: o.at ? { to: o.at, hand: o.hand || 'rest' } : { b: [30, 36], hand: 'rest' } }),
    offer: () => ({ yaw: 36, ...feet(8.5, 9.5), lean: 4, L: { b: [18, 21], hand: 'palm', rot: -8, fl: -1, front: 2.1 }, R: { b: [36, 17], hand: 'palm', rot: -10, fl: -1, front: 2 } }),
    phone: () => ({ yaw: 24, ...feet(8.5, 8.5), tilt: -6, L: { b: [-21, 48], hand: 'rest' }, R: { at: 'mouth', b: [26, -16], hand: 'grip', rot: -150, el: 1, front: 3, fl: 1 } }),
    cheer: (o, t) => ({ yaw: 10, ...feet(9, 9), up: 3, L: { b: [-33, -20 + 2 * Math.sin(t * 9)], hand: 'fist', rot: -100, el: -1 }, R: { b: [33, -20 + 2 * Math.sin(t * 9 + .6)], hand: 'fist', rot: -80, el: 1 } }),
    back: () => ({ yaw: 180, turn: 180, ...feet(-8.6, -8.6, { yL: 165, yR: 195 }), L: { b: [21.5, 47], hand: 'rest', fl: 1 }, R: { b: [-21.5, 47], hand: 'rest', fl: 1 } }),
    overshoulder: () => ({ yaw: 150, turn: 62, ...feet(-7.4, -7.4, { yL: 140, yR: 160 }), L: { b: [19, 47], hand: 'rest' }, R: { b: [-19, 47], hand: 'rest' } }),
  };
  const walkLike = (o, k) => {                                                                                                // k: step, yaw, bob, swing ... ; o.dist = cm walked, o.feet = planned feet
    const st = o.step || k.step, p = (o.dist || 0) / st + .25, n = Math.floor(p), u = p - n, sw = u < k.air ? u / k.air : 1, e = sw * sw * (3 - 2 * sw), front = .5 - u, back = -.5 + e, f = i => { const lead = ((n % 2) + 2) % 2 === i; return lead ? { x: front * st, y: 0, r: u < .16 ? -k.heel * (1 - u / .16) : 0 } : { x: (back - (e < 1 ? 0 : u - 1) * 0 + (.5 - .5)) * st, y: Math.sin(Math.PI * sw) * k.lift, r: sw < .45 ? k.toe * Math.sin(Math.PI * sw / .45) : -k.heel * Math.sin(Math.PI * (sw - .45) / .55) }; };
    return { fA: f(0), fB: f(1), p, u, st };
  };
  const GAIT = PU.gait = {
    walk: { step: 34, yaw: 66, lean: 4, bob: 1.6, lift: 6, heel: 16, toe: 30, swing: 15, speed: 66, hand: 'rest' },
    run: { step: 54, yaw: 74, lean: 13, bob: 4.5, lift: 15, heel: 10, toe: 52, swing: 24, speed: 190, hand: 'fist', bent: 1 },
    tiptoe: { step: 24, yaw: 60, lean: 9, bob: 2.6, lift: 13, heel: -18, toe: 34, swing: 5, speed: 34, hand: 'rest', tip: 1 },
  };
  // the body that goes with two feet that somebody planned. A = near foot's x rel, B = far
  function gaitPose(kind, F, st, ph) {
    const g = GAIT[kind], d = (F.L.x - F.R.x) / st, sp = Math.abs(d), sw = clamp(d, -1.1, 1.1), h = -g.bob * 1.5 * sp * sp + g.bob * .4 + (g.tip ? 2.5 : 0);
    const arm = (s, q) => g.bent ? { b: [6 + 17 * s * q - (s < 0 ? 0 : 0), 24 - 11 * s * q], hand: 'fist', rot: -20 - 50 * s * q, front: 0 } : g.tip ? { b: [s * 9 + 17 + 3 * Math.sin(ph * Math.PI + s), 13 + 3 * Math.cos(ph * Math.PI + s)], hand: 'rest', rot: 62, fl: 1, front: s < 0 ? 2.1 : 0 } : { b: [1 + g.swing * s * q * 1.1, 47.5 - 4.6 * q * q], hand: g.hand, fl: 1 };
    return { yaw: g.yaw + 7 * sw, turn: g.yaw * .8, lean: g.lean, h, nod: g.tip ? 5 : 0, fL: { yaw: 86, ...F.L }, fR: { yaw: 86, ...F.R }, L: arm(-1, sw), R: arm(1, sw), gait: 1 };
  }
  for (const kind of Object.keys(GAIT)) PO[kind] = o => { const w = walkLike(o, { ...GAIT[kind], air: 1 }); return gaitPose(kind, { L: w.fA, R: w.fB }, w.st, w.p); };

  /* ---------- pose -> numbers */
  const mirror = v => { const m = a => ({ ...a, b: a.b && [-a.b[0], a.b[1]], to: a.to && [-a.to[0], a.to[1]], aim: a.aim && [-a.aim[0], a.aim[1]], rot: a.rot == null ? a.rot : 180 - a.rot, el: a.el == null ? a.el : -a.el }), f = a => ({ ...a, x: -a.x, yaw: -(a.yaw || 0), r: -(a.r || 0) }); return { ...v, yaw: -v.yaw, turn: v.turn == null ? null : -v.turn, lean: -(v.lean || 0), tilt: -(v.tilt || 0), hx: -(v.hx || 0), L: m(v.R), R: m(v.L), fL: f(v.fR), fR: f(v.fL) }; };
  const skel = (s, v) => {                                                                                                   // where the body is: hips, base of the neck, shoulders
    const d = s.dim, sit = v.sit, hy = v.lie > .5 ? -d.leg - 2 : lerp(-(d.leg + 2) + v.sq - v.h, -(v.seat + 3), sit), hx = v.hx, a = v.lean * D, by = v.yaw * D, U = (x, y) => add([hx, hy], rotp([x + v.bend * (y / d.tor) * (y / d.tor), y], a)), top = -d.tor;
    const sh = q => { const o = q === 'L' ? -1 : 1; return U(o * d.sw * Math.cos(by) + Math.sin(by) * -1.5, top + 9.2 - v.up - v.br); }, z = q => (q === 'L' ? 1 : -1) * Math.sin(by);
    const chin = U(0, top - d.neck + 3), hc = add(add(chin, [v.lie * (v.dirV || 1) * (d.hw * d.head - lerp(d.sw + d.ar - .6, d.ws * d.dep + 1.6, Math.abs(Math.sin(by)))), 0]), rotp([0, -d.hh * .985], (v.lean * .35 + v.tilt) * D)); hc[0] += Math.sin(v.turn * D) * 2.4 + v.px; hc[1] += Math.abs(v.nod) * .08 + (v.nod > 0 ? v.nod * .12 : 0);
    return { d, hip: [hx, hy], U, top, sh, z, neck: U(0, top), hc, by };
  };
  const pol = (o, p) => { const x = p[0] * o; return { a: ((Math.atan2(x, p[1]) / D + 120 + 720) % 360) - 120, d: len(p) }; }, unpol = (o, a, d) => [Math.sin(a * D) * d * o, Math.cos(a * D) * d];                      // 0 = down, + outwards, 180 = up
  function armOf(s, v, q, sk) {                                                                                              // from the numbers to points: shoulder, elbow, wrist, palm
    const d = sk.d, o = q === 'L' ? -1 : 1, A = v[q], S = sk.sh(q), C = add(S, unpol(o, A.a, A.d)), W = add(C, u2(A.ha * D), -(d.nk * d.hand)); let l1 = d.arm, l2 = d.fore; const w = sub(W, S), D0 = Math.max(len(w), .01), full = (l1 + l2) * .985; if (D0 > full) { const k = D0 / full; l1 *= k; l2 *= k; }
    const u = [w[0] / D0, w[1] / D0], m = clamp((D0 * D0 + l1 * l1 - l2 * l2) / (2 * D0), -l1, l1), h = Math.sqrt(Math.max(0, l1 * l1 - m * m)), n = [-u[1], u[0]], by = sk.by, pref = [o * Math.cos(by) * .8 - Math.sin(by) * .62, .72], lean = v.lie > .5 ? [0, 1] : pref;
    let e = A.el ? A.el * (dot(n, [o * (Math.abs(Math.cos(by)) + .2), .15]) >= 0 ? 1 : -1) * o * 1 : 0; const au = clamp(dot(n, nor(lean)) / .3, -1, 1); const ek = Math.abs(A.el || 0); let sg = lerp(au, Math.sign(dot(n, nor(lean)) || 1), clamp(ek)); e = sg; const E = add(add(S, u, m), n, h * e);
    return { S, E, W, C, ha: A.ha, over: D0 > full * 1.001 ? D0 / full : 1, z: sk.z(q) };
  }
  function resolve(s, raw, o = {}) {                                                                                         // a pose as written -> numbers that can be mixed
    const d = s.dim, r = (o.dir || 1) < 0 ? mirror(raw) : raw, kx = d.sw / DIM.sw, ky = d.tor / DIM.tor, kh = (d.leg + d.tor) / (DIM.leg + DIM.tor);
    const v = { yaw: r.yaw || 0, turn: r.turn == null ? (r.yaw || 0) * 1.1 : r.turn, lean: r.lean || 0, tilt: r.tilt || 0, nod: r.nod || 0, hx: r.hx || 0, h: r.h || 0, sq: r.sq || 0, up: r.up || 0, br: 0, px: 0, bend: r.bend || 0, lie: r.lie || 0, side: r.side || 0, sit: r.seat ? 1 : 0, seat: r.seat || 45, dirV: (o.dir || 1), gait: r.gait || 0 };
    const ft = f => ({ x: f.x * (s.dim.hip / DIM.hip), y: f.y || 0, yaw: f.yaw || 0, r: f.r || 0 }); v.fL = r.gait ? { ...r.fL } : ft(r.fL); v.fR = r.gait ? { ...r.fR } : ft(r.fR);
    v.L = v.R = null; const sk = skel(s, v);
    for (const q of ['L', 'R']) v[q] = armVec(s, v, q, r[q] || { b: [q === 'L' ? -22 : 22, 49], hand: 'rest' }, sk, kx, ky); return v;
  }
  function armVec(s, v, q, A, sk, kx = s.dim.sw / DIM.sw, ky = s.dim.tor / DIM.tor) {
    sk = sk || skel(s, v); const o = q === 'L' ? -1 : 1, S = sk.sh(q); let P; if (typeof A === 'string') A = { at: A }; if (typeof A.to === 'string') A = { ...A, at: A.to, to: null };
    const f = Math.sign(v.yaw || v.dirV || 1);
    if (A.aim) { const dd = nor(sub(A.aim, S)), R = (s.dim.arm + s.dim.fore) * (A.reach || .96) + s.dim.nk; P = add(S, dd, R); if (A.rot == null) A = { ...A, rot: Math.atan2(dd[1], dd[0]) / D, fl: A.fl == null ? -1 : A.fl }; }
    else if (A.to) P = A.to; else if (A.b) P = sk.U(A.b[0] * kx, sk.top + A.b[1] * ky); else if (A.rel) P = add(S, A.rel); else { const a = AT[A.at]; if (!a) throw new Error('puppet: no place "' + A.at + '"'); const own = ['hip', 'ear', 'temple', 'cheek'].includes(A.at) ? -o : f; P = sk.U(a[0] * kx * own, sk.top + a[1] * (a[1] > 0 ? ky : s.dim.hh / DIM.hh)); }
    const p = pol(o, sub(P, S)), hand = A.hand || (A.at ? 'flat' : 'rest'); let ha = A.rot; if (ha == null) { ha = Math.atan2(P[1] - S[1], P[0] - S[0]) / D; for (let i = 0; i < 3; i++) { const j = armOf(s, { ...v, [q]: { ...p, ha, el: A.el || 0 } }, q, sk); ha = Math.atan2(j.W[1] - j.E[1], j.W[0] - j.E[0]) / D + (A.hr || 0); } }
    const auto = Math.cos((p.a) * D) > -.1 ? 1 : -1; return { a: p.a, d: p.d, ha, el: A.el || 0, hand: hv(hand), fl: A.fl == null ? auto : A.fl, front: A.front == null ? 1 : A.front, name: hand };
  }
  const mixA = (a, b, k, kl) => ({ a: lerp(a.a, b.a, k), d: lerp(a.d, b.d, k), ha: lerp(a.ha, near(b.ha, a.ha), kl), el: lerp(a.el, b.el, clamp(k)), hand: a.hand.map((x, i) => i % 6 === 0 && i ? (clamp(k) < .5 ? x : b.hand[i]) : lerp(x, b.hand[i], clamp(kl, -.05, 1.05))), fl: lerp(a.fl, b.fl, clamp(k)), front: clamp(k) < .5 ? a.front : b.front, name: k < .5 ? a.name : b.name });
  // k = body, kh = head (first), ka = arms (last), kf = feet
  function mixV(a, b, k, kh = k, ka = k, kl = ka, foot) {
    const v = {}, yb = near(b.yaw, a.yaw), sh = yb - b.yaw, tb = b.turn + sh; for (const q of ['lean', 'hx', 'h', 'sq', 'up', 'bend', 'px', 'br']) v[q] = lerp(a[q], b[q], k); for (const q of ['lie', 'side', 'sit', 'seat']) v[q] = lerp(a[q], b[q], clamp(k));
    v.yaw = lerp(a.yaw, yb, k); v.turn = lerp(a.turn, tb, kh); v.tilt = lerp(a.tilt, b.tilt, kh); v.nod = lerp(a.nod, b.nod, kh); v.dirV = k < .5 ? a.dirV : b.dirV; v.gait = lerp(a.gait, b.gait, clamp(k));
    v.L = mixA(a.L, b.L, ka, kl); v.R = mixA(a.R, b.R, ka, kl); const F = (x, y, k2) => { const m = Math.hypot(x.x - y.x, x.y - y.y), q = clamp(k2), e = q * q * (3 - 2 * q), l = Math.sin(Math.PI * q) * Math.min(3.2, m * .35); return { x: lerp(x.x, y.x, e), y: lerp(x.y, y.y, e) + l, yaw: lerp(x.yaw, near(y.yaw, x.yaw), e), r: lerp(x.r, y.r, e) + l * 2.4 }; };
    if (foot === 0) { v.fL = a.fL; v.fR = a.fR; } else { v.fL = F(a.fL, b.fL, foot == null ? k : foot * 1.9); v.fR = F(a.fR, b.fR, foot == null ? k : foot * 1.9 - .9); } return v;
  }
  const poseVec = (s, name, o = {}, t = 0) => { const p = PO[name]; if (!p) throw new Error('puppet(' + s.name + '): no pose "' + name + '"'); return resolve(s, p(o, t), o); };

  /* ================= DRAWING A PERSON ================= */
  const effYaw = a => { a = near(a, 0); const s = Math.sign(a), q = Math.abs(a); return s * (q <= 90 ? q * .76 : 68.4 + (q - 90) * (111.6 / 90)); };       // the face turns a little less than the head: a profile keeps its eye
  PU.build = function (s, st) {
    const d = s.dim, t = st.t || 0; let v = st.vec; if (!v) { const o = { ...(st.o || {}), dir: st.dir || 1 }; if (st.walk) o.dist = st.walk.dist; if (st.seat) o.seat = st.seat; v = poseVec(s, st.pose || 'stand', o, t); } else v = { ...v };
    if (st.yaw != null) { const y0 = v.yaw; v.yaw = st.yaw; if (st.turn == null) v.turn = st.yaw; if (!st.vec) for (const q of ['L', 'R']) { const o = q === 'L' ? -1 : 1, c0 = Math.cos(st.yaw * D); v['f' + q] = { ...v['f' + q], x: o * (8.6 * c0 + (Math.abs(c0) < .35 ? 0 : 0)) + Math.sin(st.yaw * D) * (o < 0 ? -2.5 : 2.5), yaw: st.yaw + o * 14 * c0 }; v[q] = armVec(s, v, q, (st.arms && st.arms[q]) || { b: [o * 21.5 * c0 + Math.sin(st.yaw * D) * (o < 0 ? -3 : 5), 47], hand: 'rest' }); } } if (!st.vec) { if (st.turn != null) v.turn = st.turn; v.tilt += st.tilt || 0; v.nod += st.nod || 0; v.lean += st.lean || 0; const n = (r, i) => T.noise(t * r + s.seed + i * 9.1, i); if (!v.gait) { v.br = .45 + .45 * Math.sin(t * 1.9 + s.seed); v.tilt += n(.3, 1) * 1.4; v.px = n(.22, 2) * .8; } }
    if (st.vec == null) for (const q of ['L', 'R']) if (st.arms && st.arms[q]) v[q] = armVec(s, v, q, st.arms[q]);
    // a look: the eyes go there; without a turn of its own the head follows
    const sk0 = skel(s, v); let gx = 0, gy = 0; if (st.look) { const e = sub(st.look, sk0.hc); if (!st.vec && st.turn == null) { v.turn = near(clamp(Math.atan2(e[0], 60) / D * .9, -80, 80), v.turn); v.nod += clamp(e[1] / 14, -12, 14); } const q = len(e) || 1; gx = clamp(e[0] / Math.max(70, q), -1, 1); gy = clamp(e[1] / Math.max(70, q), -1, 1); } if (st.gaze) { gx = st.gaze[0]; gy = st.gaze[1]; }
    if (st.hold) for (const q of ['L', 'R']) { const h = st.hold[q]; if (h && h.hand && ['rest', 'open', 'palm', 'spread'].includes(v[q].name)) v[q] = { ...v[q], hand: hv(h.hand), front: Math.max(v[q].front, 0) }; }   // a hand that carries something closes round it
    if (st.hold && st.hold.both && st.hold.both.wide) { const k0 = skel(s, v), w = st.hold.both.wide * d.hand / .94 / 2, C = q => add(k0.sh(q), unpol(q === 'L' ? -1 : 1, v[q].a, v[q].d)), a = C('L'), b = C('R'), m = mixp(a, b, .5), dy = clamp((b[1] - a[1]) / 2, -1, 1); for (const [q, x] of [['L', -w], ['R', w]]) { const o = q === 'L' ? -1 : 1, p = pol(o, sub([m[0] + x, m[1] + (x > 0 ? dy : -dy)], k0.sh(q))); v[q] = { ...v[q], a: p.a, d: p.d }; } }      // both hands stay on the thing
    const sk = skel(s, v), arms = { L: armOf(s, v, 'L', sk), R: armOf(s, v, 'R', sk) }, by = v.yaw * D;
    const legs = {}; for (const q of ['L', 'R']) { const o = q === 'L' ? -1 : 1, f = v['f' + q], H = add(sk.hip, [o * d.hip * Math.cos(by), 1]), fr = f.r * D, sg = Math.sign(Math.sin(f.yaw * D)) || 1; const A = [f.x, -f.y - 7 - Math.abs(Math.sin(fr)) * 5]; let l = (d.leg - 6) / 2 + .06; const w = sub(A, H), D0 = Math.max(.01, len(w)); if (D0 > 2 * l) l = D0 / 2 + .02; const u = [w[0] / D0, w[1] / D0], h = Math.sqrt(Math.max(0, l * l - D0 * D0 / 4)); let n = [-u[1], u[0]]; const fw = v.lie > .5 ? [v.dirV || 1, 0] : [Math.sin(by) * .9 + o * Math.cos(by) * .35, -.25]; let Kn = add(mixp(H, A, .5), n, h * clamp(dot(n, nor(fw)) / .25, -1, 1)); if (v.sit > 0) { const ks = [lerp(H[0], A[0], .82) + Math.sin(by) * 4, -(v.seat + 1.5)]; Kn = mixp(Kn, ks, v.sit); } legs[q] = { H, K: Kn, A, f, z: (q === 'L' ? 1 : -1) * Math.sin(by) }; }
    // lying: the figure as it stands is laid on its back or side; the lowest point rests on y = 0, the middle of the body on x = 0
    let lie = null; if (v.lie > 0) { const dir = v.dirV || 1, a = -90 * dir * v.lie, mid = (d.leg + d.tor + d.hh * 2) / 2, y = (p, r) => rotp(p, a * D)[1] + r, bh = lerp(d.sw + d.ar + .3, d.ws * d.dep, Math.abs(Math.sin(by))); const low = Math.max(y(sk.hc, d.hw * d.head), y(sk.U(0, sk.top + 10), bh), y(sk.hip, bh), y(sk.sh('L'), d.ar + .2), y(sk.sh('R'), d.ar + .2)); lie = { a, sh: [-dir * mid * v.lie, low], dir }; st._lie = { k: v.lie, dir }; }
    if (lie && v.lie > .5) for (const q of ['L', 'R']) { const A = arms[q], fx = -lie.sh[1] * lie.dir, m = d.ar + .3; if ((A.E[0] - fx) * lie.dir < m) A.E = [fx + m * lie.dir, A.E[1]]; const mc = 6.4 * d.hand; if ((A.C[0] - fx) * lie.dir < mc) { const k = fx + mc * lie.dir - A.C[0]; A.C = [A.C[0] + k, A.C[1]]; A.W = [A.W[0] + k, A.W[1]]; } }
    if (lie) { const gap = lie.sh[1] - (rotp(sk.hc, lie.a * D)[1] + d.hw * d.head + .3); if (gap > 0) sk.hc = [sk.hc[0] - lie.dir * gap * v.lie, sk.hc[1]]; }
    const world = p => { if (!lie) return p; const q = rotp(p, lie.a * D); return [q[0] - lie.sh[0], q[1] - lie.sh[1]]; };
    const R = { s, st, v, sk, arms, legs, gx, gy, lie, world, hc: sk.hc }, hr = d.hh * d.head;
    R.points = { head: world(sk.hc), headR: hr, mouth: world(add(sk.hc, [Math.sin(v.turn * D) * d.hw * .7, d.hh * .5])), crown: world(add(sk.hc, [0, -d.hh])), chest: world(sk.U(0, sk.top + 14)), hips: world(sk.hip), feet: [world([v.fL.x, -v.fL.y]), world([v.fR.x, -v.fR.y])] };
    for (const q of ['L', 'R']) { R.points['hand' + q] = world(arms[q].C); R.points['wrist' + q] = world(arms[q].W); R.points['elbow' + q] = world(arms[q].E); R.points['shoulder' + q] = world(arms[q].S); }
    const X = [], Y = []; const inc = (p, m, n = m) => { X.push(p[0] - m, p[0] + m); Y.push(p[1] - n, p[1] + n); }; inc(R.points.head, hr + (s.hairM || 14), hr + (s.hairM || 14)); for (const q of ['L', 'R']) { inc(R.points['hand' + q], st.hold && (st.hold[q] || st.hold.both) ? 34 : 17); inc(R.points['elbow' + q], 11); inc(world(legs[q].K), 11); inc(world(legs[q].A), 19, 13); } inc(R.points.hips, 24); R.bounds = [Math.min(...X), Math.min(...Y), Math.max(...X), Math.max(...Y)];
    return R;
  };

  // ---------- the head as a ball: a place on it (degrees round and up) -> picture
  function headMap(s, v, st) {
    const d = s.dim, a = d.hw * d.head, b = d.hh * d.head, e = d.egg, th = effYaw(v.turn) * D, ph = clamp(v.nod, -26, 34) * D * .8, cp = Math.cos(ph), sp = Math.sin(ph), W = la => a * (1 - e * Math.sin(la)) * Math.pow(Math.max(0, Math.cos(la)), d.sq || .92);
    const M = (lon, lat, r = 1) => { const la = lat * D, al = lon * D + th, w = W(la) * r, x = w * Math.sin(al), z = w * Math.cos(al), y = -b * Math.sin(la) * r; return [x, y * cp + z * sp, z * cp - y * sp, Math.cos(al)]; };
    const P3 = p => { const x = p[0] * Math.cos(th) + p[2] * Math.sin(th), z = p[2] * Math.cos(th) - p[0] * Math.sin(th), y = -p[1]; return [x, y * cp + z * sp, z * cp - y * sp]; };                 // free points in cm: x right, y up, z towards us
    const rim = (la, sg, r = 1) => [sg * W(la * D) * r, -b * Math.sin(la * D) * r]; const outline = r => { const p = []; for (let i = -90; i < 90; i += 15) p.push(rim(i, 1, r)); for (let i = 90; i > -90; i -= 15) p.push(rim(i, -1, r)); return p; };
    return { M, P3, rim, outline, a, b, th, ph, W, keep(x, r) { const f = this.floor; return f ? f.x + Math.max((x - f.x) * f.dir, r) * f.dir : x; } };
  }
  const tabl = tb => { const n = tb.length; return lon => { lon = near(lon, 0); if (tb[0][0] >= 0) lon = Math.abs(lon); let i = 1; while (i < n - 1 && tb[i][0] < lon) i++; const [x0, y0] = tb[i - 1], [x1, y1] = tb[i], u = clamp((lon - x0) / (x1 - x0)); return lerp(y0, y1, u * u * (3 - 2 * u)); }; };     // [[degrees round, degrees up], ...]; from 0 = the same on both sides
  // the part of the head above (hair) or below (beard) a line that runs round it
  function capPath(H, line, r, step = 7.5) { const f = line, p = [], th = H.th / D; for (let al = -90; al <= 90; al += step) { const lon = al - th, m = H.M(lon, f(lon), 1.004); p.push([m[0], m[1]]); } const l1 = f(90 - th), l0 = f(-90 - th), g2 = (la, l) => 1.004 + (r - 1.004) * sm(0, 34, la - l); for (let la = Math.min(l1 + 9, 88); la < 90; la += 11) p.push(H.rim(la, 1, g2(la, l1))); p.push(H.rim(90, 1, r)); for (let la = 80; la > l0 + 7; la -= 11) p.push(H.rim(la, -1, g2(la, l0))); return p; }

  function strand(H, S, sway) {                                                                                              // {p:[[x,y,z,r],...]} thick lock in space -> tube on the picture
    const q = cat(S.p, S.n || 6), n = q.length; let z = 0; const p = [], r = [], zs = []; q.forEach((m, i) => { const u = i / (n - 1), e = u * u * (S.soft == null ? 1 : S.soft), a = H.P3([m[0], m[1], m[2]]); zs.push(a[2]); p.push([a[0] + sway[0] * e, a[1] + sway[1] * e]); r.push(Math.max(.25, m[3])); z += a[2]; }); let l2 = 0, l3 = 0; for (let i = 1; i < n; i++) { const x = p[i][0] - p[i - 1][0], y = p[i][1] - p[i - 1][1], w = zs[i] - zs[i - 1]; l2 += Math.hypot(x, y); l3 += Math.hypot(x, y, w); } return { p, r, zs, z: z / n, flat: sm(.62, .86, l2 / l3) };
  }
  function drawHair(P, H, s, st, layer, between) {
    const h = s.hair; if (!h) { if (between) between(); return; } const C = s.hairC, sway = st.sway || [0, 0], c = P.c;
    if (h.blobs) {                                                                                                           // curls: balls all round the head
      const list = h.blobs.map((b, i) => { const m = H.M(b[0], b[1], b[2]); return { x: m[0] + sway[0] * .5 * (b[2] - .6), y: m[1] + sway[1] * .35, z: m[2], r: b[3], i }; }).map(b => { const f = H.floor; if (f) { const q = (b.x - f.x) * f.dir; if (q < b.r) b.r = Math.max(b.r * .55, Math.min(b.r, q)); const m = b.r * .96; if (q < m) { b.x = f.x + m * f.dir; b.y += (b.y < 0 ? -1 : 1) * Math.min(5, (m - q) * .35); } } return b; }).filter(b => layer < 0 ? b.z < 3 : b.z >= 3); if (list.length) {
        const all = grow => { c.beginPath(); for (const b of list) { c.moveTo(b.x + b.r + grow, b.y); c.arc(b.x, b.y, b.r + grow, 0, TAU); } }; if (layer > 0 && h.cap) { /* the cap below joins them */ } all(P.L); c.fillStyle = INK; c.fill(); if (layer > 0 && h.cap) { c.save(); c.beginPath(); P.smooth(capPath(H, h.cap.f, h.cap.r || 1.04)); c.fillStyle = P.col(C.base); c.fill(); c.restore(); } all(0); c.fillStyle = P.col(layer < 0 ? mix(C.base, C.dark, .5) : C.base); c.fill();
        for (const b of list) { const q = (b.i * 137) % 360 * D, k = layer < 0 ? .5 : 1; if (b.r > 8.2) { c.beginPath(); c.arc(b.x, b.y, b.r * .62, q, q + 2.6); c.lineWidth = b.r * .16; c.lineCap = 'round'; c.strokeStyle = alpha(C.light, .5 * k); c.stroke(); c.beginPath(); c.arc(b.x + b.r * .08, b.y + b.r * .08, b.r * .3, q + 2.4, q + 5.4); c.lineWidth = b.r * .14; c.strokeStyle = alpha(C.dark, .9); c.stroke(); } }
      }
    }
    const str = (h.strands || []).map(S => { const a = strand(H, S, sway), z0 = S.z0 == null ? -3 : S.z0, zs = a.zs, n = zs.length; let m = 0; while (m < n && zs[m] >= z0) m++; if (S.whole) m = a.z >= z0 ? n : 0; return { S, a, m, n }; }).filter(q => layer < 0 ? q.m < q.n : q.m > 1);
    const lock = q => { const col = q.S.colour ? s[q.S.colour].base : C.base; if (layer > 0 && q.m < q.n) { P.tube({ p: q.a.p.slice(0, q.m), r: q.a.r.slice(0, q.m) }, col); const i = Math.max(0, q.m - 3), j = Math.min(q.n, q.m + 3); P.tube({ p: q.a.p.slice(i, j), r: q.a.r.slice(i, j) }, col, { fillOnly: true }); } else P.tube(q.a, col, { cap0: true }); const K = q.S.colour ? s[q.S.colour] : C; const F = q.a.flat; P.band(q.a, P.lit(-.55), .34, .04, lerp(.5, .8, F), K.dark, .5); P.band(q.a, P.lit(.45), .15, lerp(.12, .22, F), lerp(.42, .68, F), K.light, .85); if (q.a.flat > .02) for (const l of q.S.lines || [[.05, .12, .74]]) P.band(q.a, l[0], .075, l[1], l[2], K.dark, .95 * q.a.flat); };
    if (layer < 0) { str.forEach(lock); return; }
    if (h.ring) {                                                                                                             // bald on top: a belt from ear to ear round the back
      const hi = tabl([[0, -60], [80, -60], [84, 12], [96, 20], [120, 26], [180, 28]]), lo = tabl([[0, -60], [80, -60], [84, -18], [96, -26], [120, -38], [180, -42]]), th = H.th / D, up = [], dn = []; let any = false; for (let al = -90; al <= 90; al += 6) { const lon = al - th, a = hi(lon), b = lo(lon); if (a - b < 1) { if (up.length > 1) { belt(up, dn); } up.length = dn.length = 0; continue; } const rr = 1.06, m = H.M(lon, a, rr), q = H.M(lon, b, rr); up.push([m[0], m[1]]); dn.push([q[0], q[1]]); } function belt(u, w) { P.shape([[...u[0], 1], ...u.slice(1, -1), [...u[u.length - 1], 1], ...w.slice().reverse()].filter(p => p.length), C.base, { inside: () => { P.glow(-P.ls * H.a * .8, H.b * .3, H.a, H.b * .6, C.dark, .7); } }); } if (up.length > 1) belt(up, dn);
      if (h.tufts) for (const q of [-1, 1]) { const B = (h.tufts.length ? h.tufts : [[84, 18, 6.4], [96, 9, 7.4], [104, -4, 6.6], [92, -2, 6]]).map(b => { const m = H.M(q * b[0], b[1], 1.13); return [H.keep(m[0], b[2]), m[1], b[2], H.floor && H.keep(m[0], b[2]) !== m[0] ? -99 : m[2]]; }).filter(b => b[3] > -9); if (B.length) P.shape(() => { for (const b of B) { c.moveTo(b[0] + b[2], b[1]); c.arc(b[0], b[1], b[2], 0, TAU); } }, C.base, { inside: () => { for (const b of B) { P.glow(b[0] - P.ls * b[2] * .5, b[1] + b[2] * .6, b[2], b[2] * .8, C.dark, .5); } const b = B[1] || B[0]; P.line([[b[0] - 3, b[1] - 3], [b[0] + 1.6, b[1] - 2.4], [b[0] + 2.2, b[1] + 1.6]], { cm: .8, colour: C.dark, alpha: .8 }); } }); }
      if (between) between(); str.forEach(lock); return;
    }
    if (h.cap && !h.blobs) {
      const pts = capPath(H, h.cap.f, h.cap.r || 1.045); P.shape(pts, C.base, { inside: () => { const x = P.ls; P.glow(x * H.a * .45, -H.b * .72, H.a * .7, H.b * .42, C.light, .45); P.glow(-x * H.a * .9, -H.b * .1, H.a * .7, H.b * .9, C.dark, .75); for (const lo of h.cap.comb || []) { const q = []; for (let i = 0; i <= 5; i++) { const la = lerp(h.cap.f(lo) + 5, h.cap.top || 82, i / 5), m = H.M(lo + i * (h.cap.twist || 0), la, 1.02); if (m[2] < 1) { q.length = 0; continue; } q.push([m[0], m[1]]); } if (q.length > 2) P.line(q, { colour: C.dark, cm: .85, alpha: .8 }); } } });
    }
    if (between) between(); str.forEach(lock);
  }

  function drawHead(P, R, part) {
    const { s, v, st } = R, H = R.H, c = P.c, S = s.skin, E = R.face, sg = Math.sign(H.th) || 1, d = s.dim;
    if (part === 'back') { drawHair(P, H, s, st, -1); return; }
    // ears
    const ear = q => { const m = H.M(q * 90, s.earY == null ? -6 : s.earY, 1.02), r = (s.ear || 4.6) * d.head, z = m[3]; m[0] = H.keep(m[0], r * .9); const f = sm(.03, .14, z); return { m, r, z, f, q }; }, ears = s.ear === 0 ? [] : [ear(-1), ear(1)];
    const paintEar = e => { const sq = lerp(1, .82, clamp(e.z)); P.shape(() => { c.moveTo(e.m[0] + e.r * sq, e.m[1]); c.ellipse(e.m[0], e.m[1], e.r * sq, e.r * 1.12, 0, 0, TAU); }, S.base, { inside: () => P.glow(e.m[0] - P.ls * e.r * .6, e.m[1] + e.r * .4, e.r * 1.3, e.r * 1.3, S.dark, .7) }); { const x = e.m[0], y = e.m[1], q = e.q, r = e.r; c.beginPath(); c.moveTo(x - q * r * .1, y - r * .55); c.bezierCurveTo(x + q * r * .62, y - r * .5, x + q * r * .5, y + r * .2, x + q * r * .05, y + r * .5); c.lineWidth = P.L * .6; c.lineCap = 'round'; c.strokeStyle = mix(S.dark, INK, .35); c.stroke(); } };
    for (const e of ears) if (e.f < 1 && e.z > -.6) paintEar(e);
    const O = H.outline(1); P.shape(O, S.base, {
      inside: () => {
        const G = c.createRadialGradient(P.ls * H.a * .22, -H.b * .3, H.a * .35, P.ls * H.a * .1, -H.b * .08, H.b * 1.12); G.addColorStop(0, alpha(S.light, .95)); G.addColorStop(.52, alpha(S.base, 0)); G.addColorStop(.8, alpha(S.dark, .28)); G.addColorStop(1, alpha(S.dark, .95)); c.fillStyle = G; c.fillRect(-H.a * 1.3, -H.b * 1.2, H.a * 2.6, H.b * 2.4);
        c.beginPath(); P.smooth(O); const O2 = O.map(p => [p[0] + P.ls * 2.6, p[1] - .6]); c.save(); P.smooth(O2); c.fillStyle = alpha(S.dark, .55); c.fill('evenodd'); c.restore();                // a clear crescent on the far side
        if (st.light && st.light.side) { const q = st.light; P.glow(-q.side * H.a * 1.0, 0, H.a * 1.0, H.b * 1.3, q.darkTo || SHADE, .34 * (q.dark == null ? .6 : q.dark)); if (q.warm) P.glow(q.side * H.a * 1.02, -H.b * .1, H.a * .5, H.b * 1.1, q.warmTo || '#fff0c8', .6 * q.warm); }
        if (s.beard) { const f = s.beard.f, th = H.th / D, p = []; for (let al = -90; al <= 90; al += 9) { const m = H.M(al - th, f(al - th), 1); p.push([m[0], m[1]]); } p.push([H.a * 1.3, H.b * 1.3], [-H.a * 1.3, H.b * 1.3]); P.shape(p, s.beardC || s.hairC.base, { w: .8, inside: () => P.glow(-P.ls * H.a * .7, H.b * .7, H.a, H.b * .8, s.hairC.dark, .7) }); }
        if (s.hair && s.hair.cap && !s.noHairShade && !s.hair.ring) { const p = capPath(H, s.hair.cap.f, 1.05).map(q => [q[0] - P.ls * .8, q[1] + 2.4]); c.beginPath(); P.smooth(p); c.fillStyle = alpha(S.dark, .7); c.fill(); }
        features(P, R, H, E, S);
      }
    });
    const earsOver = () => { for (const e of ears) if (e.f > 0) { if (e.f >= 1) paintEar(e); else { const x = lerp(e.m[0], e.m[0] - e.q * e.r * 1.6 * -1 * -1, e.f); c.save(); c.beginPath(); const big = 60; if (e.q < 0) c.rect(-big, -big, big + lerp(e.m[0], e.m[0] + e.r * 1.4, e.f), 2 * big); else c.rect(lerp(e.m[0], e.m[0] - e.r * 1.4, e.f), -big, big * 2, 2 * big); c.clip(); paintEar(e); c.restore(); } } }; drawHair(P, H, s, st, 1, earsOver); brows(P, R, H, E);
    if (s.glasses) drawGlasses(P, R, H, s.glasses);
    if (s.wearHead) s.wearHead(P, H, R);
  }
  const onFace = (P, H, lon, lat, fn) => { const m = H.M(lon, lat, 1); if (m[2] <= .2) return; const q = clamp(m[3] * 1.12, .04, 1); P.c.save(); P.c.translate(m[0] + (1 - sm(.1, .42, m[3])) * 9 * Math.sign(m[0]), m[1]); P.c.scale(q, 1); const L = P.L; fn(q, m); P.L = L; P.c.restore(); };
  function features(P, R, H, E, S) {
    const c = P.c, s = R.s, d = s.dim, k = d.head * d.hh / 29, line = mix(S.dark, INK, .3), eyeLon = s.eyeLon || 25, eyeLat = s.eyeLat == null ? -3 : s.eyeLat, gz = [R.gx * 2.1, R.gy * 1.6];
    if (E.blush > 0) for (const q of [-1, 1]) onFace(P, H, q * 40, eyeLat - 21, () => P.glow(0, 0, 7.4 * k, 4.6 * k, s.blush || '#ff8f8f', .34 * E.blush));
    for (const q of [-1, 1]) {
      const X = q < 0 ? 'L' : 'R', o = clamp(E['o' + X] * (1 - R.blink), 0, 1.25), sl = E['s' + X] * q * D, ct = E['c' + X];
      onFace(P, H, q * eyeLon, eyeLat, sq => {
        c.scale(k, k); const big = E.big * (s.eye || 1), wide = sm(.62, 1, o), rx = 4.7 * big, ry = lerp(5.7, 7.4, wide) * big, cy = lerp(1.2, .2, wide), lid = lerp(cy + ry * .55, cy - ry - .8, clamp(o / 1.0)), shut = 1 - sm(.02, .2, o), gx = gz[0], gy = gz[1] * (.5 + wide * .5), low = cy + ry - E.low * 3.4, bag = (w, y, h, cm, a) => { c.beginPath(); c.moveTo(-w, y); c.quadraticCurveTo(0, y + h * 2, w, y); c.lineWidth = cm; c.lineCap = 'round'; c.strokeStyle = alpha(line, a); c.stroke(); };
        if (E.bag > 0 && o < .9) { bag(5.4, cy + ry * .8 + .9, 2.2, .6, .5 * E.bag); if (E.bag > .9) bag(3.4, cy + ry + 2.4, 1.6, .5, .5 * (E.bag - .5)); }
        const yAt = x => lid + Math.tan(sl) * x;                                                                             // the lid is a straight, slightly sloping bar; wide open it bows over the eye
        if (o > .03) {
          c.save(); c.beginPath(); c.moveTo(-9, yAt(-9)); c.lineTo(9, yAt(9)); c.lineTo(9, 20); c.lineTo(-9, 20); c.closePath(); c.clip(); if (E.low > .02) { c.beginPath(); c.moveTo(-10, -20); c.lineTo(10, -20); c.lineTo(10, low + 1.4); c.quadraticCurveTo(0, low - 1.4, -10, low + 1.4); c.closePath(); c.clip(); }
          if (s.sclera) { c.beginPath(); c.ellipse(0, cy, 6.1 * big, ry * 1.02, 0, 0, TAU); c.fillStyle = s.sclera; c.fill(); }
          c.beginPath(); c.ellipse(gx, cy + gy, rx, ry, 0, 0, TAU); const G = c.createLinearGradient(0, cy - ry, 0, cy + ry); G.addColorStop(0, INK); G.addColorStop(.55, INK); G.addColorStop(1, s.iris || SHADE); c.fillStyle = G; c.fill(); const hx = gx + P.ls * 1.5 + R.gx * .7, hy = lerp(Math.max(lid + 2.7, cy - 1), cy - ry * .42, wide); P.dot(hx, hy + gy * .4, lerp(1.15, 1.75, wide), lerp(1.15, 1.9, wide), '#fffaf4'); if (o > .4) P.dot(gx - P.ls * 1.7, cy + ry * .44 + gy, .75, .75, '#fffaf4', .9); c.restore();
          if (s.sclera && o > .3) { c.beginPath(); c.ellipse(0, cy, 6.1 * big, ry * 1.02, 0, .25, Math.PI - .25); c.lineWidth = .55; c.strokeStyle = alpha(INK, .55); c.stroke(); }
        }
        const wx = lerp(6.7, 4.9, wide) * lerp(1, .92, shut) * (s.sclera ? 1.06 : 1), dr = lerp(0, 3.6, wide), cv = shut * ct * 3.4, y0 = lerp(lid, cy + 1.6, shut), th = lerp(2.25, 1.5, wide) * lerp(1, .86, shut);
        c.beginPath(); c.moveTo(-wx, y0 + Math.tan(sl) * -wx + dr + cv * .5); c.quadraticCurveTo(0, y0 - dr * .9 - cv * 1.1, wx, y0 + Math.tan(sl) * wx + dr + cv * .5); c.lineWidth = th; c.lineCap = 'round'; c.strokeStyle = INK; c.stroke();
        if (s.lash) { const ex = q * wx, ey = y0 + Math.tan(sl) * ex + dr + cv * .5; P.line([[ex - q * .6, ey], [ex + q * 1.9, ey - 1.9]], { cm: 1.2 }); P.line([[ex - q * 2.2, ey - .4], [ex + q * .1, ey - 3]], { cm: 1 }); }
      });
    }
    const M = R.mouth; onFace(P, H, (s.mouthLon || 0) + M.x * 1.4, s.mouthLat == null ? -36 : s.mouthLat, () => {
      c.scale(k, k); if (s.stache) s.stache(P, R, H); const w = M.w / 2, cu = M.c * 1.7, kk = M.k * 1.3, o = M.o, r = M.r, yl = -cu * .62 + kk * .35, yr = -cu * .62 - kk, ym = cu * .7; const bend = w * lerp(.62, 1, r), top = lerp(ym, ym - o * .42 * r, clamp(o / 2)), bot = ym + o * lerp(1, .62, r);
      const e = r * clamp(o), ya = lerp(yl, (top + bot) / 2, e), yb = lerp(yr, (top + bot) / 2, e), h = .56, tx = w * lerp(.42, h, r), cx = lerp(w * .62, w, r), bx = w * lerp(.52, h, r), dx = w * lerp(.92, 1, r), ty = y => lerp(top + cu * .2, y + (top - y) * h, r), by = y => lerp(bot * .8, y + (bot - y) * h, r);
      const go = () => { c.moveTo(-w, ya); c.bezierCurveTo(-cx, ty(ya), -tx, top, 0, top); c.bezierCurveTo(tx, top, cx, ty(yb), w, yb); c.bezierCurveTo(dx, by(yb), bx, bot, 0, bot); c.bezierCurveTo(-bx, bot, -dx, by(ya), -w, ya); c.closePath(); };
      if (s.beard) { c.beginPath(); if (o < .25) { c.moveTo(-w, yl); c.bezierCurveTo(-w * .55, ym + .2, w * .3, ym + .4, w, yr); } else go(); c.lineWidth = 5; c.lineCap = c.lineJoin = 'round'; c.strokeStyle = mix(S.base, '#c4545c', .35); c.stroke(); }
      if (o < .25) { c.beginPath(); c.moveTo(-w, yl); c.bezierCurveTo(-w * .55, ym + .2, w * .3, ym + .4, w, yr); c.lineWidth = 1.85; c.lineCap = 'round'; c.strokeStyle = INK; c.stroke(); }
      else { c.beginPath(); go(); c.lineWidth = 1.75; c.lineJoin = 'round'; c.strokeStyle = INK; c.stroke(); c.fillStyle = SHADE; c.fill(); if (o > 1.8) { c.save(); c.beginPath(); go(); c.clip(); if (E.teeth > .3 && o > 3) { c.beginPath(); c.ellipse(0, top - .6, w * .95, 1.9 + cu * .3, 0, 0, TAU); c.fillStyle = '#fffaf4'; c.fill(); } c.beginPath(); c.ellipse(.3, bot + o * .1, w * .72, o * .42, 0, 0, TAU); c.fillStyle = '#e4617c'; c.fill(); c.restore(); } }
    });
    if (E.sweat > .05) onFace(P, H, 48, 18, () => { c.scale(k, k); P.shape(() => { c.moveTo(0, -4); c.quadraticCurveTo(3, .6, 0, 2.4); c.quadraticCurveTo(-3, .6, 0, -4); }, '#8fdcf4', { w: .55 }); });
    if (s.freckles) for (const q of [-1, 1]) onFace(P, H, q * 38, eyeLat - 19, () => { for (const [x, y] of [[-2.6, 0], [0, 1.4], [2.4, -.2]]) P.dot(x * k, y * k, .62 * k, .62 * k, mix(S.dark, '#b5533c', .5), .8); });
  }
  function brows(P, R, H, E) {
    const c = P.c, s = R.s, k = s.dim.head * s.dim.hh / 29, eyeLon = s.eyeLon || 25, eyeLat = s.eyeLat == null ? -3 : s.eyeLat; c.save(); c.beginPath(); P.smooth(H.outline(1)); c.clip();
    for (const q of [-1, 1]) { const X = q < 0 ? 'L' : 'R';
      const by = E['by' + X], ba = E['ba' + X] * D, bh = E['bh' + X];
      onFace(P, H, q * (eyeLon - .5), eyeLat + 21 + Math.min(by, 7) * 1.35 * (s.browUp || 1), () => { c.scale(k, k); const w = 7.2 * (s.browW || 1), y = x => -Math.tan(ba) * x * -q * -1, a = [-w, 0], b = [w, 0]; const p = x => [x, Math.tan(ba) * -x * q + (1 - (x / w) * (x / w)) * -bh * 1.7]; c.beginPath(); P.smooth([p(-w), p(-w * .45), p(q * w * .12), p(w * .5), p(w)], false); c.lineWidth = 2.75 * (s.browT || 1); c.lineCap = c.lineJoin = 'round'; c.strokeStyle = s.browC || INK; c.stroke(); }); }
    c.restore();
  }
  function drawGlasses(P, R, H, G) { const c = P.c, s = R.s, k = s.dim.head * s.dim.hh / 29, lon = s.eyeLon || 25, lat = s.eyeLat == null ? -3 : s.eyeLat, m = [-1, 1].map(q => ({ q, m: H.M(q * lon, lat, 1.03) })), col = G.colour || '#5a2c2c', w = (G.w || 8.6) * k, h = (G.h || 8.6) * k; for (const e of m) { if (e.m[2] < 1) continue; const sq = clamp(e.m[3] * 1.12, .12, 1); c.beginPath(); if (G.square) c.roundRect(e.m[0] - w * sq, e.m[1] - h + .6, 2 * w * sq, 2 * h, [3 * k * sq]); else c.ellipse(e.m[0], e.m[1] + .6, w * sq, h, 0, 0, TAU); c.fillStyle = alpha('#ffffff', .16); c.fill(); c.lineWidth = 1.5 * k; c.strokeStyle = col; c.stroke(); } if (m[0].m[2] > 1 && m[1].m[2] > 1) { const a = m[0].m[0] + w * clamp(m[0].m[3] * 1.12, .12, 1), b = m[1].m[0] - w * clamp(m[1].m[3] * 1.12, .12, 1); P.line([[a, m[0].m[1] - .4], [(a + b) / 2, m[0].m[1] - 1.9], [b, m[1].m[1] - .4]], { cm: 1.4 * k, colour: col }); } for (const e of m) { const o = H.M(e.q * 84, lat + 2, 1.02); if (!G.noArms && o[2] > 0 && e.m[2] > 1) P.line([[e.m[0] + e.q * w * clamp(e.m[3] * 1.12, .12, 1), e.m[1] - 1], [o[0], o[1]]], { cm: 1.3 * k, colour: col, sharp: 1 }); } }

  // ---------- legs and shoes
  function drawFoot(P, R, q) {
    const { s, v, st } = R, L = R.legs[q], f = L.f, c = P.c, k = s.dim.k; let y = near(f.yaw, 0); const back = Math.abs(y) > 90, sg = Math.sign(y) || 1, a = Math.abs(Math.sin(y * D)), W = [[-5.4, 0], [5.4, 0], [5.9, -3], [3.6, -7], [0, -8.6], [-3.6, -7], [-5.9, -3]], S = [[-5.2, 0], [12, 0], [13.2, -3.2], [7, -6.8], [2, -9.4], [-4, -9.6], [-6.2, -4.4]], sock = st.shoes === false, C = sock ? (q === 'L' ? s.sockL : s.sockR) || tones('#ffffff') : s.shoe || tones('#ffffff');
    const pts = W.map((w, i) => [lerp(w[0], S[i][0] * 1, a) * (y === 0 ? 1 : 1), lerp(w[1], S[i][1], a) * (sock ? .92 : 1)]);
    c.save(); c.translate(f.x, -f.y); if (sg < 0) c.scale(-1, 1); c.scale(k, k); const r = (sg < 0 ? -f.r : f.r) * D; const pv = r > 0 ? [lerp(0, 9, a), 0] : [lerp(0, -4, a), 0]; c.translate(pv[0], pv[1]); c.rotate(r); c.translate(-pv[0], -pv[1]); const L0 = P.L; P.L = L0 / k; const cc = P.flat(C.base, f.x);
    P.shape(pts, cc, { inside: () => { P.glow(lerp(2, 5, a), 1, 11, 5, C.dark, .8); if (!sock) { c.fillStyle = s.sole || '#fffaf2'; c.fillRect(-20, -2.1, 40, 4); c.fillStyle = alpha(INK, .9); c.fillRect(-20, -2.6, 40, .62); if (!back) P.line([[lerp(-2.4, 2, a), -5.6], [lerp(2.4, 6.4, a), -5]], { cm: 1, colour: C.light, alpha: .9 }); } else { c.fillStyle = alpha(C.light, .9); if (!back) { c.beginPath(); c.ellipse(lerp(0, 11.6, a), -1.5, lerp(5.4, 4.2, a), 4.6, 0, 0, TAU); c.fill(); } c.beginPath(); if (a > .4) { c.ellipse(-5, -2, 3.6, 4, 0, 0, TAU); c.fill(); } for (const yy of [-7, -9.2]) P.line([[-9, yy], [9, yy]], { cm: .9, colour: C.light, alpha: .9 }); } } }); P.L = L0; c.restore();
  }
  function drawLeg(P, R, q) {
    const { s, v } = R, d = s.dim, L = R.legs[q], C = s.legs ? s.skin : s.pants; const seat = v.sit, H = L.H, Kn = L.K, A = [L.A[0], L.A[1] + 1.8]; drawFoot(P, R, q);
    const a = curve3(H, Kn, A, d.lr, d.lr * .95, s.legs ? d.lw * .72 : d.lw, .5, 8); if (s.legs) { P.tube(a, C.base, { cap1: true }); P.shadeTube(a, C, { k: .8 }); return; }
    P.tube(a, C.base, { cap1: false }); P.shadeTube(a, C, { l0: .1, l1: .86 }); const e = a.p.length, end = a.p[e - 1], pr = a.p[e - 2], dir = nor(sub(end, pr)), n = [-dir[1], dir[0]]; P.line([add(add(end, dir, -2.4), n, -d.lw * .9), add(add(end, dir, -2), n, d.lw * .9)], { w: .45, alpha: .5, sharp: 1 });
    if (v.sit < .3 && P.det > 2) { const m = mixp(H, Kn, .9), dd = nor(sub(Kn, H)), nn = [-dd[1], dd[0]]; P.line([add(m, nn, -d.lr * .5), add(add(m, nn, -d.lr * .1), dd, 1.2)], { w: .4, alpha: .45 }); }
  }

  // ---------- body
  function torsoMap(R) {                                                                                                     // S(degrees round, cm below the neck base) -> point on the front of the body
    const { s, v, sk } = R, d = s.dim, by = sk.by, sn = Math.abs(Math.sin(by)), hw = y => { const u = clamp(y / d.tor, 0, 1.1), a = lerp(lerp(d.ws * .8, d.ws, sm(0, .28, u)), d.wh, sm(.25, 1, u)) + (s.belly || 0) * Math.sin(Math.PI * clamp(u * 1.05 - .1)); return a * lerp(1, d.dep, sn); }, sh = y => { const u = clamp(y / d.tor); return Math.sin(by) * ((s.belly || 0) * .45 + 1.6) * Math.sin(Math.PI * u) * 1; };
    return { hw, S: (lon, y, r = 1) => { const a = lon * D + by, p = sk.U(sh(y) + hw(y) * r * Math.sin(a), sk.top + y); p.z = Math.cos(a); return p; }, E: (sg, y, o = 0) => sk.U(sh(y) + sg * (hw(y) + o), sk.top + y) };
  }
  const rnd = (i, k) => (T.hash((k * 7919 + i * 104729) + 'fur') % 9973) / 9973;
  function drawTorso(P, R) {
    const { s, v, sk, st } = R, d = s.dim, c = P.c, m = torsoMap(R), C = s.top, by = sk.by, hem = d.tor + (s.long || 3), front = Math.cos(by), E = m.E, fl = s.flare || 0;
    const hairs = () => { const n = Math.round(26 * (st.hairs === true ? 1 : st.hairs)); for (let i = 0; i < n; i++) { const h = k => rnd(i, k), p = m.S(-78 + h(1) * 156, 8 + h(2) * (hem - 13)); if (p.z < .12) continue; const a = h(3) * TAU, l = 1.5 + h(4) * 1.7, b = (h(5) - .5) * 1.8, ca = Math.cos(a), sa = Math.sin(a); P.line([[p[0] - ca * l, p[1] - sa * l], [p[0] - sa * b, p[1] + ca * b], [p[0] + ca * l, p[1] + sa * l]], { cm: .42, colour: h(6) > .8 ? '#8e8e8e' : '#494949', alpha: .95 }); } };
    // hips below the top
    if (s.skirt) skirt(P, R, m);
    const lift = v.up + v.br, sy = lift * .8, side = sg => [E(sg, -1.2, -d.ws * lerp(1, d.dep, Math.abs(Math.sin(by))) * .8 + 5.6), E(sg, 1.6 - sy, -5.4), E(sg, 6.5 - sy, -.6), E(sg, 15), E(sg, 27), E(sg, hem - 6, fl * .5 + .4), [...E(sg, hem, fl + (s.rib ? -1.2 : .3)), 1]];
    const out = [...side(1), sk.U(m.hw(hem) * 0, sk.top + hem + 1.7), ...side(-1).reverse()];
    P.shape(out, C.base, {
      inside: () => {
        const a = sk.U(0, sk.top), ls = P.ls, x = m.hw(20); P.glow(...sk.U(-ls * x * .95, sk.top + 26), x * .8, 34, C.dark, .8); P.glow(...sk.U(0, sk.top - 1), x * 1.1, 13, C.dark, .75); P.glow(...sk.U(ls * x * .45, sk.top + 22), x * .5, 20, C.light, .5);
        if (s.rib) { const y0 = hem - 5.4, q = [E(-1, y0, 4), E(-1, hem + 5, 4), E(1, hem + 5, 4), E(1, y0, 4)]; q.splice(4, 0, add(m.E(1, y0), [0, 0]), sk.U(0, sk.top + y0 + 1.7)); c.beginPath(); c.moveTo(...E(-1, y0, 4)); c.quadraticCurveTo(...sk.U(0, sk.top + y0 + 3), ...E(1, y0, 4)); c.lineTo(...E(1, hem + 6, 4)); c.lineTo(...E(-1, hem + 6, 4)); c.closePath(); c.fillStyle = alpha(C.dark, .5); c.fill(); c.beginPath(); c.moveTo(...E(-1, y0, 4)); c.quadraticCurveTo(...sk.U(0, sk.top + y0 + 3), ...E(1, y0, 4)); c.lineWidth = P.L * .75; c.strokeStyle = INK; c.stroke(); if (P.det > 2.2) for (let i = -80; i <= 80; i += 16) { const p = m.S(i - by / D, y0 + 2.6), q2 = m.S(i - by / D, hem - .6); if (Math.abs(i) < 78) P.line([p, q2], { cm: .6, colour: C.dark, alpha: .75, sharp: 1 }); } }
        if (s.dress) s.dress(P, R, m, hem);
        if (P.det > 1.6 && !s.plain) { const sg = -P.ls >= 0 ? 1 : -1, q = { w: .5, colour: mix(C.dark, INK, .4), alpha: .7 }; P.line([E(sg, 21, -1), E(sg, 24, -3.4), E(sg, 25.6, -7)], q); P.line([E(sg, 25.6, -1), E(sg, 27.4, -3.6)], q); P.line([E(-sg, hem - 9, -1), E(-sg, hem - 10.4, -4.8)], q); }
        if (st.light && st.light.side) { const q = st.light; P.glow(...sk.U(-q.side * x, sk.top + 22), x * 1.1, 40, q.darkTo || SHADE, .3 * (q.dark == null ? .6 : q.dark)); }
      }
    });
    if (st.hairs) hairs();
    if (s.over) s.over(P, R, m, hem);
  }
  function skirt(P, R, m) { const { s, v, sk } = R, d = s.dim, S = s.skirt, l = s.skirtL || 26, sw = (R.st.sway || [0, 0])[0], a = R.legs.L.K, b = R.legs.R.K, lo = Math.min(a[0], b[0]) - 9.5, hi = Math.max(a[0], b[0]) + 9.5, y = Math.max(a[1], b[1]) + (l - 21); if (v.sit > .5) { const q = [m.E(-1, d.tor - 4, -1), m.E(1, d.tor - 4, -1), [Math.max(hi, m.E(1, d.tor)[0]), y - 13], [hi + 1, y + 6, 1], [lo + 2, y + 6, 1], [lo - 1, y - 8]]; P.shape(q, S.base, { inside: () => P.glow(hi, y, 16, 20, S.dark, .8) }); return; } const cy = sk.hip[1] + l, w = d.wh + 5.5 * Math.cos(sk.by) * 1; P.shape([m.E(-1, d.tor - 5, -1), m.E(1, d.tor - 5, -1), [Math.max(sk.hip[0] + w * .96, hi) + sw * .6, cy, 1], [(lo + hi) / 2 + sw * .5, cy + 1.8], [Math.min(sk.hip[0] - w * .96, lo) + sw * .6, cy, 1]], S.base, { inside: () => { P.glow(sk.hip[0] - P.ls * w, cy - 8, w, 24, S.dark, .85); for (const x of [-.45, .1, .55]) P.line([[sk.hip[0] + x * w * .7, cy - l * .55], [sk.hip[0] + x * w + sw * .4, cy + 2]], { w: .5, alpha: .5, colour: mix(S.dark, INK, .4) }); } }); }

  // ---------- arms
  function sleeve(P, R, q) { const { s, v } = R, d = s.dim, A = R.arms[q], short = s.short, st = A.over, a = curve3(A.S, A.E, A.W, d.ar, d.ar * .98, d.aw, .6, 10); if (st > 1.02) a.r = a.r.map(x => x / Math.sqrt(st)); return a; }
  function drawArm(P, R, q, item) {
    const { s, v, st } = R, d = s.dim, A = R.arms[q], c = P.c, C = s.sleeveC || s.top, a = sleeve(P, R, q), ha = v[q], k = d.hand, S = s.skin, w = A.W, dirA = nor(sub(w, a.p[a.p.length - 2])), hd = u2(ha.ha * D);
    const skinTube = curve3(add(w, dirA, -3), add(w, dirA, 1), A.C, 4 * k, 3.7 * k, 3.6 * k, .5, 4); P.tube(skinTube, S.base, {}); P.band(skinTube, P.lit(-.5), .45, 0, 1, S.dark, .55);
    P.tube(a, C.base, { cap1: false }); P.shadeTube(a, C, { l0: .1, l1: .4 });
    if (P.det > 1.8) { const bend = 1 - clamp(dot(nor(sub(A.E, A.S)), nor(sub(A.W, A.E)))), n0 = nor(sub(add(A.S, A.W), [A.E[0] * 2, A.E[1] * 2])), kk = sm(.12, .6, bend); if (kk > .05) { const e = a.p[6], t1 = nor(sub(a.p[8], a.p[4])); P.line([add(add(e, n0, d.ar * .86), t1, -1.6), add(add(e, n0, d.ar * .3), t1, -.6)], { w: .5, colour: mix(C.dark, INK, .5), alpha: .85 * kk }); P.line([add(add(e, n0, d.ar * .8), t1, 1.6), add(add(e, n0, d.ar * .15), t1, 2.8)], { w: .5, colour: mix(C.dark, INK, .5), alpha: .85 * kk }); } }
    if (s.band) { const i = 3; const e = a.p[i], dd = nor(sub(a.p[i + 1], a.p[i])); }
    if (st.hairs) { const n = Math.round(7 * (st.hairs === true ? 1 : st.hairs)); for (let i = 0; i < n; i++) { const h = j => rnd(i + (q === 'L' ? 50 : 90), j), j = 1 + Math.floor(h(1) * (a.p.length - 4)), e = a.p[j], t1 = nor(sub(a.p[j + 1], a.p[j - 1])), y = (h(2) - .5) * 1.5 * a.r[j], g0 = [e[0] - t1[1] * y, e[1] + t1[0] * y], an = h(3) * TAU, l = 1.4 + h(4) * 1.5; P.line([add(g0, u2(an), -l), add(g0, u2(an + 1.57), (h(5) - .5) * 1.8), add(g0, u2(an), l)], { cm: .42, colour: '#494949', alpha: .95 }); } }
    if (s.cuff !== false) { const cc = s.cuffC || C, cw = d.aw + .7, l = s.cuffL || 5.2, n = [-dirA[1], dirA[0]], p0 = add(w, dirA, -l * .62), p1 = add(w, dirA, l * .38), Q = (o, y) => add(o, n, y); P.shape(() => { const e = 1.3; c.moveTo(...Q(p0, -cw)); c.quadraticCurveTo(...add(Q(p0, -cw - .9), dirA, l * .5), ...Q(p1, -cw + .3)); c.quadraticCurveTo(...add(p1, dirA, e), ...Q(p1, cw - .3)); c.quadraticCurveTo(...add(Q(p0, cw + .9), dirA, l * .5), ...Q(p0, cw)); c.quadraticCurveTo(...add(p0, dirA, e), ...Q(p0, -cw)); }, cc.base, { inside: () => { const g1 = add(add(p0, dirA, l * .5), n, dot(n, [P.ls, -.7]) > 0 ? -cw * .8 : cw * .8); P.glow(g1[0], g1[1], cw, cw, cc.dark, .75); if (P.det > 2.2 && s.ribs !== false) for (const y of [-.66, -.33, 0, .33, .66]) P.line([add(Q(p0, cw * y), dirA, .9), add(Q(p1, cw * y), dirA, .2)], { cm: .55, colour: cc.dark, alpha: .85, sharp: 1 }); } }); }
    if (ha.name === 'none') return; const H = st.hold && st.hold[q], top = item && H && H.over; drawHand(P, { h: ha.hand, c: A.C, a: ha.ha * D, fy: ha.fl * (q === 'L' ? -1 : 1), k }, s, top ? null : item); if (top) item();
  }
  function heldItem(P, R, q) { const st = R.st, h = st.hold && st.hold[q]; if (!h) return null; const fn = typeof h === 'function' ? h : h.draw, A = R.arms[q], o = h.rot, a = o === 'hand' ? R.v[q].ha * D + Math.PI / 2 : typeof o === 'number' ? o * D : 0; return () => P.K.group({ x: A.C[0] + (h.x || 0), y: A.C[1] + (h.y || 0), rot: a }, K => fn(K)); }

  PU.draw = function (R, K) {
    const { s, st, v, sk } = R, c = K.ctx, d = s.dim; c.save(); if (st.alpha != null) c.globalAlpha *= st.alpha; if (R.lie) { c.translate(-R.lie.sh[0], -R.lie.sh[1]); c.rotate(R.lie.a * D); }
    st._cx = sk.hc[0]; const P = pen(K, st); R.H = headMap(s, v, st); if (R.lie && v.lie > .9) R.H.floor = { x: -R.lie.sh[1] * R.lie.dir - sk.hc[0], dir: R.lie.dir }; const by = Math.cos(sk.by), backHead = Math.abs(near(v.turn, 0)) > 104;
    const f = st.face || {}; R.face = f.v ? f.v : face(f.ex || 'neutral'); if (f.lids != null) R.face = { ...R.face, oL: f.lids, oR: f.lids }; if (f.brow != null) R.face = { ...R.face, byR: f.brow, bhR: 1.4 }; R.blink = clamp(f.blink || 0); if (!f.v && f.blink == null && st.t != null) { const q = (st.t + s.seed * .37) % 3.7; R.blink = q < .16 ? Math.sin(q / .16 * Math.PI) : 0; }
    { const E = R.face, tk = clamp(f.talk || 0), m = { w: E.mw, o: E.mo, c: E.mc, k: E.mk, x: E.mx, r: E.mr }; let S = f.mouth ? (typeof f.mouth === 'string' ? MOUTH[f.mouth] : f.mouth) : null; if (!S && tk > 0) S = talkShape(st.t || 0, s.seed); if (S) { const on = f.mouth && f.talk == null ? 1 : sm(0, .22, tk), op = f.mouth && f.talk == null ? 1 : .25 + .75 * tk; m.w = lerp(m.w, S.w + Math.max(0, m.c) * 1.2, on * .85); m.o = lerp(m.o, S.o * op, on); m.r = lerp(m.r, S.r, on); m.c = lerp(m.c, clamp(m.c * .8 + .12, -.5, 1.2), on); m.x *= 1 - on * .5; m.k *= 1 - on * .4; } R.mouth = m; }
    const headFrame = fn => { c.save(); c.translate(R.hc[0], R.hc[1]); c.rotate((v.lean * .35 + v.tilt) * D); fn(); c.restore(); };
    const layer = q => { const a = v[q]; if (a.front < 0) return -2; if (a.front >= 3) return 4; if (a.front >= 2 && by > -.2) return 2 + (a.front - 2); if (by < -.3) return a.front >= 2 ? -2 : 1 + (q === 'L' ? .01 : 0); return R.arms[q].z < (a.front === 1 ? -.52 : -.3) ? -1 : 1; }, La = layer('L'), Lb = layer('R'), both = st.hold && st.hold.both;
    const arm = q => drawArm(P, R, q, heldItem(P, R, q)), order = [['L', La], ['R', Lb]].sort((a, b) => a[1] - b[1]);
    if (!backHead) headFrame(() => drawHead(P, R, 'back'));
    for (const [q, l] of order) if (l < 0) arm(q);
    const legsFirst = true, lg = () => { if (!s.legs) { const { E } = torsoMap(R), t = d.tor; P.shape([E(-1, t - 5, -2.5), E(1, t - 5, -2.5), E(1, t + 3, -2.2), E(1, t + 7, -6), E(-1, t + 7, -6), E(-1, t + 3, -2.2)], s.pants.base); } const o = R.legs.L.z > R.legs.R.z ? ['R', 'L'] : ['L', 'R']; for (const q of o) drawLeg(P, R, q); }; if (legsFirst) lg();
    // neck
    const nb = sk.U(0, sk.top + 3), nt = mixp(R.hc, sk.U(0, sk.top), .6), nk = { p: [nb, nt], r: [d.neckR || 5, d.neckR || 5] }, neck = () => { P.tube(nk, s.neckC || s.skin.base); P.band(nk, 0, .9, 0, 1, s.neckC ? mix(s.neckC, INK, .2) : s.skin.dark, .75); }; if (!s.polo) neck();
    drawTorso(P, R); if (!legsFirst) lg(); if (s.collar) s.collar(P, R, torsoMap(R));
    const mid = order.filter(q => q[1] > 0 && q[1] < 4); if (both) { const A = R.arms.L.C, B = R.arms.R.C, a = both.rot === 'hands' ? Math.atan2(B[1] - A[1], B[0] - A[0]) : (both.rot || 0) * D, fn = typeof both === 'function' ? both : both.draw; const it = () => K.group({ x: (A[0] + B[0]) / 2, y: (A[1] + B[1]) / 2, rot: a }, fn); for (const [q] of mid) drawArm(P, R, q, null); it(); for (const [q] of mid) handFront(P, R, q); } else for (const [q] of mid) arm(q);
    if (backHead) headFrame(() => drawHead(P, R, 'back')); headFrame(() => drawHead(P, R)); for (const [q, l] of order) if (l === 4) arm(q);
    c.restore();
    if (g.TOON_SEEN && c.getTransform) { const m = c.getTransform(), to = p => [m.a * p[0] + m.c * p[1] + m.e, m.b * p[0] + m.d * p[1] + m.f], sc = Math.hypot(m.a, m.b), w = R.world, b = R.bounds; g.TOON_SEEN.push({ kind: 'actor', name: s.name, hero: !!s.hero, head: [...to(R.points.head), d.hh * sc], eyes: [], feet: ['L', 'R'].map(q => [...to(w([v['f' + q].x, -v['f' + q].y])), v['f' + q].y < .8 && !R.lie]), arms: ['L', 'R'].map(q => R.arms[q].over), bounds: [...to([b[0], b[1]]), ...to([b[2], b[3]])] }); }
  };
  function handFront(P, R, q) { const s = R.s, ha = R.v[q], A = R.arms[q], h = ha.hand, c = P.c, k = s.dim.hand, fy = ha.fl * (q === 'L' ? -1 : 1), a = ha.ha * D; c.save(); c.translate(A.C[0], A.C[1]); c.rotate(a); c.scale(k, k); const L0 = P.L; P.L = L0 / k; for (let i = 0; i < 5; i++) { const o = 1 + i * 6; if (h[o + 5] < 0) continue; const b = [h[o], h[o + 1] * fy], an = h[o + 2] * D * fy, l = h[o + 3], bd = h[o + 4] * D * fy, m = add(b, u2(an), l * .5), e = add(m, u2(an + bd), l * .5), r = i ? FR : TR, t = curve3(b, m, e, r, r, r * .96, .7, 4), LV = rotp(P.LV, -a); P.tube(t, P.flat(s.skin.base, A.C[0])); P.band(t, n => -.56 * dot(n, LV), .42, .1, 1, P.flat(s.skin.dark, A.C[0]), .55); if (l > 5) P.band(t, n => .42 * dot(n, LV), .16, .3, .9, P.flat(s.skin.light, A.C[0]), .8); } P.L = L0; c.restore(); }
  function talkShape(t, seed) { const r = 6.4, i = Math.floor(t * r + seed), u = t * r + seed - i, pick = n => MOUTH['AEOAEUEAOE'[T.hash('m' + n + seed) % 10]], a = pick(i), b = pick(i + 1), k = sm(.55, 1, u); return { w: lerp(a.w, b.w, k), o: lerp(a.o, b.o, k), r: lerp(a.r, b.r, k) }; }

  const oldActor = T.actor; T.actor = function (name, st) { const s = CAST[name]; if (!s) { if (T.actor.next) return T.actor.next(name, st); throw new Error('TOON.actor: nobody called "' + name + '"'); } const R = PU.build(s, { ...(st || {}) }); return { draw: K => PU.draw(R, K), points: R.points, bounds: R.bounds, build: R }; }; T.actor.next = oldActor;

  /* ================= THE SCORE: a few lines become acting ================= */
  // soft curves through points (value and time), no corners in the speed
  const herm = ks => { const n = ks.length, m = ks.map((k, i) => i === 0 || i === n - 1 ? 0 : (() => { const a = (ks[i][1] - ks[i - 1][1]) / (ks[i][0] - ks[i - 1][0]), b = (ks[i + 1][1] - ks[i][1]) / (ks[i + 1][0] - ks[i][0]); return a * b <= 0 ? 0 : 2 * a * b / (a + b); })()); return u => { if (u <= 0) return ks[0][1]; if (u >= 1) return ks[n - 1][1]; let i = 1; while (ks[i][0] < u) i++; const h = ks[i][0] - ks[i - 1][0], x = (u - ks[i - 1][0]) / h, x2 = x * x, x3 = x2 * x; return (2 * x3 - 3 * x2 + 1) * ks[i - 1][1] + (x3 - 2 * x2 + x) * h * m[i - 1] + (-2 * x3 + 3 * x2) * ks[i][1] + (x3 - x2) * h * m[i]; }; };
  const GO = herm([[0, 0], [.16, -.045], [.62, 1.055], [.82, .99], [1, 1]]), SOFT = herm([[0, 0], [.7, 1.015], [1, 1]]), EASE = u => { u = clamp(u); return u * u * (3 - 2 * u); }; PU.ease = { go: GO, soft: SOFT };
  const oldAct = T.act;
  T.act = function (name, score, opts = {}) {
    const s = CAST[name]; if (!s) { if (oldAct) return oldAct(name, score, opts); throw new Error('TOON.act: nobody called "' + name + '"'); } const ev = score.slice().sort((a, b) => a.t - b.t), seed = s.seed + (opts.seed || 0) * 31, kH = (s.dim.leg / 46); let x = opts.x || 0, dir = opts.dir || 1;
    const poses = [{ t: -9, name: opts.pose || 'stand', o: { ...(opts.o || {}), dir }, dur: .01, x }], moves = [], faces = [{ t: -9, ex: opts.ex || 'neutral' }], turns = [], looks = [], holds = opts.hold ? [{ t: -9, h: opts.hold }] : [], talks = [], arms = { L: [], R: [] }, blinksX = [], tilts = [];
    for (const e0 of ev) {
      const e = e0.t <= 0 && !GAIT[e0.do === 'sneak' ? 'tiptoe' : e0.do] ? { ...e0, t: -5, t0: e0.t } : e0;                  // what stands at 0 is already so when the shot begins
      const o = { ...(e.o || {}) }; if (e.dir) dir = e.dir; let nm = e.do === 'sneak' ? 'tiptoe' : e.do;
      if (GAIT[nm]) {
        const G = GAIT[nm], dx = e.to - x, L = Math.abs(dx); if (L > 1) dir = Math.sign(dx); if (e.back) dir = -dir; const sp = (e.speed || G.speed * Math.sqrt(kH)), st0 = (e.step || G.step) * kH, n = Math.max(1, Math.round(L / st0)), step = L / n, sT = step / sp, dur = (n + 1) * sT, m = { t: e.t, dur, x0: x, x1: e.to, n, step, sT, G, sg: Math.sign(dx) || 1, dir, kind: nm };
        moves.push(m); poses.push({ t: e.t, name: nm, o: { ...o, dir }, dur: Math.min(.3, dur * .4), move: m }); x = e.to; m.pose = poses[poses.length - 1]; if (e.then !== false) { const p = { t: e.t + dur - Math.min(.16, sT * .6), name: e.then || 'stand', o: { ...(e.thenO || {}), dir }, dur: .4, soft: 1, after: m }; poses.push(p); }
      } else if (e.do) { if (!PO[nm]) throw new Error('TOON.act(' + name + '): no pose "' + nm + '"'); poses.push({ t: e.t, t0: e.t0, name: nm, o: { ...o, dir }, dur: e.dur || .52, soft: e.soft, free: !e.dur }); }
      if (e.x != null) { moves.push({ t: e.t, dur: 1e-3, x0: e.x, x1: e.x, jump: 1 }); x = e.x; }
      if (e.ex) faces.push({ t: e.t, ex: e.ex, dur: e.exDur, nb: e.blink === false }); if (e.turn !== undefined) turns.push({ t: e.t, v: e.turn, dur: e.turnDur }); if (e.look !== undefined) looks.push({ t: e.t, nb: e.blink === false, p: e.look, follow: e.turn === undefined && e.follow !== false, dur: e.lookDur }); if (e.hold !== undefined) holds.push({ t: e.t, h: e.hold }); if (e.say) talks.push({ t: e0.t, d: e.say }); if (e.blink) blinksX.push(e.t); if (e.nod != null || e.tilt != null) tilts.push({ t: e.t, nod: e.nod || 0, tilt: e.tilt || 0 });
      if (e.arms) for (const q of ['L', 'R']) if (q in e.arms) arms[q].push({ t: e.t, a: e.arms[q], dur: e.armDur || .46 });
    }
    poses.sort((a, b) => a.t - b.t); for (let i = 1; i < poses.length; i++) { const p = poses[i], q = poses[i - 1]; if (p.free && !p.move && !q.move && !p.o.lie) { const y = Math.abs(near(poseVec(s, p.name, p.o, 0).yaw, poseVec(s, q.name, q.o, 0).yaw) - poseVec(s, q.name, q.o, 0).yaw); if (y > 70) p.dur += Math.min(.26, (y - 70) / 110 * .26); } }
    const speak = opts.words ? PU.speech(opts.words, opts.t0 || 0, seed) : null; const blinks = []; { const r = T.rnd(seed + 5); let q = .8 + 2.4 * r(); while (q < (opts.until || 400)) { blinks.push(q); if (r() < .14) blinks.push(q + .26); q += 2 + 3.2 * r(); } blinks.push(...blinksX); for (const f of faces) if (f.t > 0 && !f.nb) blinks.push(f.t + .04); for (const l of looks) if (l.t > 0 && !l.nb) blinks.push(l.t + .06); blinks.sort((a, b) => a - b); }
    // planned feet: every foot stays on its spot in the world until it is its turn
    const bodyX = (m, t) => { const u = clamp((t - m.t) / m.dur), a = Math.min(.3, .32 / m.dur + .06), area = 1 - a; return lerp(m.x0, m.x1, u < a ? u * u / (2 * a) / area : u > 1 - a ? 1 - (1 - u) * (1 - u) / (2 * a) / area : (u - a / 2) / area); };
    const at = t => { let q = opts.x || 0; for (const m of moves) { if (t < m.t) break; q = m.jump ? m.x1 : bodyX(m, t); } return q; };
    for (const m of moves) if (m.G) {
      let before = poses[0], after = null; for (const p of poses) { if (p === m.pose) break; before = p; } after = poses.find(p => p.after === m); const a = before.move ? null : poseVec(s, before.name, before.o, 1), b = after ? poseVec(s, after.name, after.o, 1) : null; const prev = moves[moves.indexOf(m) - 1], F0 = prev && prev.end && !after0(prev, m) ? prev.end : { L: m.x0 + (a ? a.fL.x : -8), R: m.x0 + (a ? a.fR.x : 8) }, F1 = { L: m.x1 + (b ? b.fL.x : -8), R: m.x1 + (b ? b.fR.x : 8) }; m.y0 = { L: a ? a.fL.yaw : 80, R: a ? a.fR.yaw : 80 }; m.y1 = { L: b ? b.fL.yaw : 80 * m.dir, R: b ? b.fR.yaw : 80 * m.dir }; m.end = F1;
      const first = m.sg > 0 ? (F0.L < F0.R ? 'L' : 'R') : (F0.L > F0.R ? 'L' : 'R'), cur = { ...F0 }; m.steps = []; for (let i = 0; i <= m.n; i++) { const q = i % 2 ? (first === 'L' ? 'R' : 'L') : first, land = m.t + (i + 1) * m.sT, last = i >= m.n - 1, lead = bodyX(m, land) + m.sg * m.step * .5, fin = F1[q], to = last ? fin : m.sg > 0 ? Math.min(lead, Math.max(fin, F0[q])) : Math.max(lead, Math.min(fin, F0[q])); m.steps.push({ q, t0: land - m.sT * (m.kind === 'run' ? 1.25 : 1), t1: land, from: cur[q], to, last }); cur[q] = to; }
    }
    function after0() { return false; }
    const feetAt = (m, t) => { const r = {}, px = at(t), G = m.G; for (const q of ['L', 'R']) { const list = m.steps.filter(z => z.q === q); let X = list.length ? list[0].from : 0, y = 0, rot = 0, yaw = lerp(m.y0[q], 86 * m.dir, EASE((t - m.t) / .2)); for (const z of list) { if (t >= z.t1) { X = z.to; const u = (t - z.t1) / .1; rot = z.last ? 0 : -G.heel * m.dir * (1 - clamp(u)) * .8; if (G.tip && !z.last) { rot = 0; } continue; } if (t > z.t0) { const u = (t - z.t0) / (z.t1 - z.t0), e = u * u * (3 - 2 * u); X = lerp(z.from, z.to, e); y = Math.sin(Math.PI * Math.pow(u, .85)) * G.lift * Math.min(1, .35 + Math.abs(z.to - z.from) / m.step * .6); rot = m.dir * (u < .4 ? G.toe * Math.sin(Math.PI * u / .8) : lerp(G.toe, z.last ? 0 : -G.heel, EASE((u - .4) / .6))) * Math.min(1, Math.abs(z.to - z.from) / m.step + .15); if (z.last) yaw = lerp(86 * m.dir, m.y1[q], EASE(u)); } break; } if (list.length && t >= list[list.length - 1].t1) { yaw = m.y1[q]; rot = 0; } r[q] = { x: X - px, y, r: rot, yaw }; } return r; };
    const base = t => {                                                                                                       // where the body is, without the small things
      const pos = at(t); let v = null; const mv = moves.filter(m => m.G && t >= m.t && t < m.t + m.dur).pop();
      for (const p of poses) {
        if (t < p.t) break; let w; if (p.move) { const m = p.move, F = feetAt(m, Math.min(t, m.t + m.dur)); const raw = gaitPose(m.kind, { L: { ...F.L, x: F.L.x * m.dir, r: F.L.r * m.dir }, R: { ...F.R, x: F.R.x * m.dir, r: F.R.r * m.dir } }, m.step, (at(t) - m.x0) / m.step); if (m.dir < 0) { const a = raw.fL; raw.fL = raw.fR; raw.fR = a; const sw = (raw.fL.x - raw.fR.x) / m.step; const g2 = gaitPose(m.kind, { L: raw.fL, R: raw.fR }, m.step, (at(t) - m.x0) / m.step); Object.assign(raw, g2); } w = resolve(s, raw, { dir: m.dir }); w.fL = F.L; w.fR = F.R; } else w = poseVec(s, p.name, p.o, Math.max(0, t - (p.t0 == null ? p.t : p.t0)));
        const u = (t - p.t) / p.dur; if (!v || u >= 1.25) { v = w; continue; } const C = p.move ? EASE : p.soft ? SOFT : GO, lag = .06 / p.dur, stepU = (p.move || p.after) ? null : EASE(u); const nv = mixV(v, w, C(clamp(u)), C(clamp(u * 1.18)), C(clamp((u - lag) / 1.06)), C(clamp((u - lag * 2) / 1.12)), stepU == null ? undefined : u);
        if (p.move) { nv.fL = w.fL; nv.fR = w.fR; } if (p.after && mv === p.after) { const F = feetAt(mv, t); nv.fL = F.L; nv.fR = F.R; } else if (p.after) { nv.fL = w.fL; nv.fR = w.fR; } if (!p.move && !p.soft && !p.after) nv.sq += Math.sin(Math.PI * clamp(u / .5)) * 1.6; v = nv;
      }
      const sk = arms.L.length || arms.R.length ? skel(s, v) : null; for (const q of ['L', 'R']) if (arms[q].length) { let cur = v[q]; const own = v[q]; for (const e of arms[q]) { if (t < e.t) break; let tg = own; if (e.a) { let a = typeof e.a === 'string' ? { at: e.a } : { ...e.a }; if (Array.isArray(a.to)) a.to = [a.to[0] - pos, a.to[1]]; if (a.aim) a.aim = [a.aim[0] - pos, a.aim[1]]; tg = armVec(s, v, q, a, sk); } const u = (t - e.t) / e.dur; cur = u >= 1.2 ? tg : mixA(cur, tg, GO(clamp(u)), GO(clamp((u - .1) / 1.1))); } v[q] = cur; }
      let look = null, lk = 0, turn = v.turn, nod = 0; for (const l of looks) { if (t < l.t) break; const kk = EASE((t - l.t) / .14), p = l.p ? [l.p[0] - pos, l.p[1]] : null; look = p && look ? mixp(look, p, kk) : p || (kk < 1 ? look : null); if (l.follow) { const kh = SOFT(clamp((t - l.t - .05) / (l.dur || .42))), hc = [0, -(s.dim.leg + s.dim.tor + s.dim.hh)]; const tt = p ? near(clamp(Math.atan2(p[0] - hc[0], 62) / D * .92, -84, 84), v.yaw) : v.turn, nn = p ? clamp((p[1] - hc[1]) / 13, -12, 16) : 0; turn = lerp(turn, tt, kh); nod = lerp(nod, nn, kh); } }
      for (const e of turns) { if (t < e.t) break; const vv = e.v == null ? v.turn : Math.abs(e.v) <= 1 && e.v !== 0 ? e.v * 80 : e.v; turn = lerp(turn, near(vv, turn), SOFT(clamp((t - e.t) / (e.dur || .42)))); } const mid = Math.abs(near(turn, 0) - near(v.turn, 0)); v.turn = turn; v.nod += nod; let tl = 0, nd = 0; for (const e of tilts) { if (t < e.t) break; const q = SOFT(clamp((t - e.t) / .4)); tl = lerp(tl, e.tilt, q); nd = lerp(nd, e.nod, q); } v.tilt += tl; v.nod += nd; return { v, pos, look };
    };
    // hair, tie, skirt: a small spring that hangs on the head; it is worked out on a fixed grid, so the same t gives the same picture
    const HC = new Map(), DT = 1 / 40, headAt = i => { let r = HC.get(i); if (r) return r; const b = base(i * DT), h = skel(s, b.v).hc; r = [h[0] + b.pos + Math.sin(b.v.turn * D) * 9, h[1] + b.v.nod * .3]; if (HC.size > 4000) HC.clear(); HC.set(i, r); return r; };
    const spring = (t, w, z) => { const i1 = Math.floor(t / DT), i0 = i1 - 34; let px = 0, py = 0, vx = 0, vy = 0, a = headAt(i0 - 2), b = headAt(i0 - 1); for (let i = i0; i <= i1 + 1; i++) { const c = headAt(i), ax = (c[0] - 2 * b[0] + a[0]) / DT / DT, ay = (c[1] - 2 * b[1] + a[1]) / DT / DT; if (i === i1 + 1) { const f = t / DT - i1; const ox = px, oy = py; vx += (-ax - w * w * px - 2 * z * w * vx) * DT; vy += (-ay - w * w * py - 2 * z * w * vy) * DT; px += vx * DT; py += vy * DT; return [lerp(ox, px, f), lerp(oy, py, f)]; } vx += (-ax - w * w * px - 2 * z * w * vx) * DT; vy += (-ay - w * w * py - 2 * z * w * vy) * DT; px += vx * DT; py += vy * DT; a = b; b = c; } return [px, py]; };
    const f = function (time) {
      const t = opts.twos ? Math.floor(time * (opts.twos === true ? 12 : opts.twos) + 1e-4) / (opts.twos === true ? 12 : opts.twos) : time, b = base(t), v = b.v, n = (r, i) => T.noise(t * r + (seed % 97) * .5 + i * 9.1, (seed % 300) + i), moving = moves.some(m => m.G && t >= m.t && t < m.t + m.dur) ? 1 : 0;
      let fv = null; for (const e of faces) { if (t < e.t) break; const w = face(e.ex), u = (t - e.t) / (e.dur || .26); fv = !fv || u >= 1 ? w : mixF(fv, w, SOFT(u)); }
      let blink = 0; for (const q of blinks) { if (q > t + 1) break; const e = t - q; if (e > -.06 && e < .13) blink = Math.max(blink, e < 0 ? EASE((e + .06) / .06) : e < .03 ? 1 : 1 - EASE((e - .03) / .1)); }
      let talk = 0; for (const e of talks) if (t >= e.t && t < e.t + e.d) { const q = t - e.t, env = Math.min(1, q * 9, (e.d - q) * 9), sy = Math.abs(T.noise(q * 6.1 + seed % 40, seed % 200)), gap = T.noise(q * 1.1 + 7, seed % 200 + 2) > .76 ? .1 : 1; talk = clamp((.2 + 1.1 * sy) * env * gap); } if (opts.talk) talk = clamp(opts.talk(time)); let mouth = null; if (speak) { const q = speak(time); talk = q.talk; mouth = q.mouth; }
      const hold = {}; for (const h of holds) { if (t < h.t) break; if (!h.h) for (const q of Object.keys(hold)) delete hold[q]; else for (const q of Object.keys(h.h)) { if (h.h[q]) hold[q] = h.h[q]; else delete hold[q]; } }
      v.br = .5 + .5 * Math.sin((t / 3.1 + seed % 7) * TAU) * (1 - moving); v.tilt += n(.31, 2) * 1.5 * (1 - moving * .5) + (talk ? T.noise(t * 2.2, seed % 99 + 4) * 3.4 : 0); v.px += n(.2, 3) * 1.1 * (1 - moving); v.nod += talk ? T.noise(t * 2.7 + 5, seed % 99) * 3 : 0; if (!moving) { v.L = { ...v.L, a: v.L.a + n(.27, 5) * 1.3 + (v.br - .5) * .8 }; v.R = { ...v.R, a: v.R.a + n(.24, 6) * 1.3 + (v.br - .5) * .8 }; }
      const h = spring(t, 17, .3), k = clamp(1); return { vec: v, t, x: b.pos, dir: v.dirV, look: b.look, hold, face: { v: fv, talk, blink, mouth }, sway: [clamp(h[0] * .9, -6, 6), clamp(h[1] * .6, -4, 4)], swing: clamp(h[0] / 4, -1, 1), moving: !!moving, ...(opts.state || {}) };
    };
    f.at = at; f.base = base; f.end = Math.max(...moves.map(m => m.t + m.dur), ...poses.map(p => p.t + p.dur), 0); f.moves = moves; return f;
  };
  // speech from the words of the voice: [{w, s, e}] in seconds, off = where the shot begins in the same clock. Every sound of a word gets its mouth
  PU.speech = function (words, off = 0, seed = 0) {
    const K = []; for (const w of words) { const a = w.s - off, b = w.e - off, x = String(w.w).toLowerCase().normalize('NFD').replace(/[^a-z]/g, ''), L = []; for (let i = 0; i < x.length;) { const t3 = x.slice(i, i + 3), t2 = x.slice(i, i + 2); if (t3 === 'eau') { L.push('O'); i += 3; } else if (t2 === 'ou' || t2 === 'eu') { L.push('U'); i += 2; } else if (t2 === 'au' || t2 === 'on' || t2 === 'om') { L.push('O'); i += 2; } else if (t2 === 'oi') { L.push('U', 'A'); i += 2; } else if (/^(an|am|en|em|ai|ei|es|et|ez|er)$/.test(t2)) { L.push(t2[0] === 'a' && t2[1] !== 'i' || t2 === 'en' || t2 === 'em' ? 'A' : 'E'); i += 2; } else { const c = x[i]; if (c === 'a') L.push('A'); else if (c === 'i' || c === 'y') L.push('E'); else if (c === 'e') { if (i < x.length - 1 || x.length < 3) L.push('E'); } else if (c === 'o') L.push('O'); else if (c === 'u') L.push('U'); else if (/[mbp]/.test(c) && i < x.length - 1) L.push('M'); else if (/[fv]/.test(c)) L.push('F'); i++; } }
      let q = L.filter((c, i) => c !== L[i - 1]); if (!q.length) q = ['E']; if (/^[^aeiouymbpfvh]/.test(x) && K.length) K.push({ t: a - .01, c: 'S' }); const max = Math.max(1, Math.round((b - a) * 9)); while (q.length > max) q.splice(q.length > 2 ? 1 : 0, 1); q.forEach((c, i) => K.push({ t: a + (b - a) * (i + .35) / q.length, c, d: (b - a) / q.length })); K.push({ t: b, c: 'rest', end: 1 }); if (!K.start) K.start = a; }
    const N = K.filter((k, i) => !(k.end && K[i + 1] && K[i + 1].t - k.t < .17)), shut = { w: 6, o: 0, r: 0 }, shape = k => k.c === 'rest' || k.c === 'M' ? shut : MOUTH[k.c]; const P = [{ t: (N[0] ? N[0].t : 0) - .09, c: 'rest' }, ...N];
    return t => { let i = 0; while (i < P.length - 1 && P[i + 1].t <= t) i++; const a = P[i], b = P[i + 1] || { t: a.t + 1, c: 'rest' }; const near1 = b.t - a.t > .2, k = t < a.t ? 0 : sm(near1 ? b.t - .11 : a.t + (b.t - a.t) * .3, b.t, t), A = shape(a), B = shape(b), v = q => lerp(A[q] || 0, B[q] || 0, k), rest = (a.c === 'rest' ? 1 - k : 0) + (b.c === 'rest' ? k : 0); return { talk: t < P[0].t ? 0 : clamp(1 - rest), mouth: { w: v('w'), o: v('o'), r: v('r') } }; };
  };
  T.cast = T.cast || { get: n => CAST[n], add: PU.add }; const g0 = T.cast.get; T.cast.get = n => CAST[n] || (g0 && g0(n)); PU.tones = tones; PU.table = tabl; PU.capPath = capPath; PU.fns = { near, mix, alpha, add, sub, nor, rotp, u2, mixp, sm, lerp, clamp, D, TAU, curve3, len }; PU.poseVec = poseVec; PU.pen = (K, st) => pen(K, st || {});
})(typeof window === 'undefined' ? globalThis : window);
