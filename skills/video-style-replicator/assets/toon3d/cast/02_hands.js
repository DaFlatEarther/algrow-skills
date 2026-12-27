/* hands.js - big drawings of hands for close-ups: a finger that presses, an open palm, both hands with a sheet, a fist with a pointer, a hand at a switch.
   Unit of an insert: 1 = 10 pixels of 1080p, origin = middle of the picture (x -96..96, y -54..54). A tool: skin and sleeve are grey until you say whose hands they are:
   TOON.hands.who('NAME', { skin, light, shade, deep, blush, line, nail, nailL, cloth, clothL, clothD, clothX }), then { who: 'NAME' } in each call. */
(function (g) {
  const T = g.TOON, { clamp, lerp } = T, PI = Math.PI, D = PI / 180, Z = () => T.soft, sm = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); }, io = x => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
  const WHO = { plain: { skin: '#dcdcdc', light: '#ececec', shade: '#b8b8b8', deep: '#8c8c8c', blush: '#cfcfcf', line: '#8a8a8a', nail: '#e6e6e6', nailL: '#f4f4f4', cloth: '#8f8f8f', clothL: '#a8a8a8', clothD: '#6e6e6e', clothX: '#4f4f4f' } };
  const H = T.hands = { WHO, who: (name, c) => { WHO[name] = { ...WHO.plain, ...c }; } }, pal = o => WHO[(o && o.who) || Object.keys(WHO).pop()];      // nobody named = the last one that was added
  // sets the line of a close-up: 8.5 px at 1080p whatever the scale of a part of it
  const near = (K, px, fn) => { const old = K.softPx; K.softPx = px * K.ds / 10 * .1 * 10 / 10; K.softPx = px / 10 * K.ds; fn(); K.softPx = old; };
  const P2 = (x, y, a, l) => [x + Math.cos(a * D) * l, y + Math.sin(a * D) * l];
  const LX = -.45, LY = -.89;                                             // the light comes from the upper left

  /* ---------- parts */
  // light on the edges that look at the lamp, lilac shade on the others. Call inside a clip
  const lit = (K, tube, r, c, o = {}) => { const s = Z(); for (const side of ['L', 'R']) { const E = tube.edge(side, o.u0 || 0, o.u1 == null ? 1 : o.u1, .3), F = tube.edge(side, o.u0 || 0, o.u1 == null ? 1 : o.u1, .02), l = [], d = []; E.forEach((p, i) => { const nx = F[i][0] - p[0], ny = F[i][1] - p[1], q = Math.hypot(nx, ny) || 1, k = (nx * LX + ny * LY) / q; if (k > .25) l.push(p); if (k < .05) d.push(F[i]); }); if (d.length > 3) s.strip(K, d, r * (o.dw || 1.25), c.deep ? T.mix(c.shade, c.deep, .3) : c.shade, o.dark == null ? .85 : o.dark, { fade: o.fade == null ? .16 : o.fade }); if (l.length > 3) s.strip(K, l, r * .7, c.light, o.light == null ? .95 : o.light, { fade: .3 }); } };
  // one finger. base, direction (degrees), three bones, three bends (degrees, + = clockwise), radii at the four points
  const finger = (x, y, a, len, bend, rad) => { const J = [[x, y, rad[0]]]; let q = a, p = [x, y]; const dir = []; for (let i = 0; i < 3; i++) { q += bend[i]; p = P2(p[0], p[1], q, len[i]); J.push([p[0], p[1], rad[i + 1]]); dir.push(q); } const t = Z().tube(J, { fine: 9 }); return { J, dir, t, tip: J[3] }; };
  const crease = (K, f, u, c, side, o = {}) => { const s = Z(), e = f.t.at(u), a = f.t.dir(u), n = [Math.sin(a) * side, -Math.cos(a) * side], r = e[2], tx = Math.cos(a), ty = Math.sin(a); for (const [k, l] of o.list || [[-.16, .62], [.02, .8], [.2, .58]]) { const at = (v, b) => [e[0] + tx * r * (k + b) + n[0] * r * v, e[1] + ty * r * (k + b) + n[1] * r * v]; s.pen(K, [at(.93, 0), at(.93 - l * .55, .1), at(.93 - l, .04)], { w: o.w || .34, colour: c.line, taper: 'both', end: .5 }); } };
  // nail on the back of the last bone. off = where it sits across the finger: 0 in the middle, 1 on the edge
  const nail = (K, f, c, side, off = 0, o = {}) => { const s = Z(), a = f.dir[2] * D, r = f.J[3][2], n = [Math.sin(a) * side, -Math.cos(a) * side], tx = Math.cos(a), ty = Math.sin(a), e = f.J[3], w = r * .66 * (1 - off * .45), l = r * 1.02, cx = e[0] - tx * r * .02 + n[0] * r * off * .56, cy = e[1] - ty * r * .02 + n[1] * r * off * .56, at = (u, v) => [cx + tx * l * u + n[0] * w * v, cy + ty * l * u + n[1] * w * v];
    const pt = [at(-.92, -.2), at(-.92, .35), at(-.66, .88), at(0, 1), at(.55, .9), at(.86, .45), at(.92, 0), at(.84, -.5), at(.5, -.9), at(0, -1), at(-.66, -.8)], NP = s.path(pt); s.fill(K, NP, s.lin(K, ...at(-1, 0), ...at(1, 0), [[0, c.nail], [.7, c.nail], [.82, c.nailL], [1, c.nailL]])); s.clip(K, NP, () => { s.strip(K, [at(-.6, .45), at(.5, .5)], w * .5, c.nailL, .9); s.strip(K, [at(-.9, -.8), at(.6, -.95)], w * .5, c.blush, .7 + .3 * (o.press || 0)); }); s.pen(K, [...pt, pt[0]], { w: .42, colour: c.deep, taper: 'none' }); };
  // sleeve with a knitted cuff: from far away (P0) to the wrist (P1), r = half widths [far, before the cuff, cuff]
  const sleeve = (K, P0, P1, r, c, o = {}) => {
    const s = Z(), dx = P1[0] - P0[0], dy = P1[1] - P0[1], L = Math.hypot(dx, dy), tx = dx / L, ty = dy / L, nx = -ty, ny = tx, at = (d, v) => [P1[0] - tx * d + nx * v, P1[1] - ty * d + ny * v], cl = r[2] * .95, b = o.bulge || 1.05;
    const cuffP = s.path([at(0, -r[2] * .93), at(cl * .5, -r[2] * 1.03), [...at(cl * 1.15, -r[2]), 1], [...at(cl * 1.15, r[2]), 1], at(cl * .5, r[2] * 1.03), at(0, r[2] * .93), at(-r[2] * .13, 0)]);
    s.form(K, cuffP, { fill: s.lin(K, ...at(0, -r[2]), ...at(0, r[2]), [[0, c.clothL], [.3, c.cloth], [.75, c.cloth], [1, c.clothD]]), inside: () => { for (let i = -5; i <= 5; i++) { const v = Math.sin(i / 5.6 * PI / 2) * r[2]; s.pen(K, [at(cl * .16, v * .96), at(cl * .55, v * 1.03), at(cl * .98, v * 1.0)], { w: .55, colour: c.clothD, taper: 'both', end: .22 }); s.strip(K, [at(cl * .16, v * .96 + r[2] * .09), at(cl * .98, v + r[2] * .09)], r[2] * .1, c.clothL, .6); } s.strip(K, [at(cl * 1.02, -r[2]), at(cl * 1.02, 0), at(cl * 1.02, r[2])], cl * .4, c.clothX, .55, { fade: .05 }); s.strip(K, [at(cl * .1, r[2] * .95), at(cl, r[2] * .98)], r[2] * .5, c.clothD, .7, { fade: .05 }); } });
    const e = cl * .92, body = s.path([[...at(L, -r[0]), 1], at(e + r[1] * 1.1, -r[1] * b), at(e + r[1] * .16, -r[1] * 1.0), at(e - r[1] * .06, -r[1] * .8), at(e - r[1] * .02, 0), at(e - r[1] * .06, r[1] * .82), at(e + r[1] * .18, r[1] * 1.01), at(e + r[1] * 1.1, r[1] * b), [...at(L, r[0]), 1]]);
    s.form(K, body, { fill: s.lin(K, ...at(0, -r[1]), ...at(0, r[1]), [[0, c.cloth], [.22, c.cloth], [.7, c.cloth], [1, c.clothD]]), inside: () => {
      const up = nx * LX + ny * LY < 0 ? -1 : 1; s.strip(K, [at(L, r[0] * .62 * up), at(e + r[1] * 1.2, r[1] * .7 * up), at(e + r[1] * .3, r[1] * .55 * up)], r[1] * .26, c.clothL, .95, { fade: .2 }); s.strip(K, [at(L, -r[0] * .95 * up), at(e + r[1], -r[1] * 1.0 * up), at(e, -r[1] * .85 * up)], r[1] * .75, c.clothD, .85, { fade: .05 }); s.strip(K, [at(e + r[1] * .02, -r[1] * .8), at(e + r[1] * .08, 0), at(e + r[1] * .02, r[1] * .8)], r[1] * .28, c.clothD, .55, { fade: .2 });
      const f = (d0, v0, d1, v1, d2, v2, w) => { s.strip(K, [at(d0 + 1, v0), at(d1 + 1, v1), at(d2 + 1, v2)], r[1] * .2, c.clothD, .5); s.pen(K, [at(d0, v0), at(d1, v1), at(d2, v2)], { w: w || .5, colour: c.clothX, taper: 'both', end: .6 }); }; const q = r[1]; f(e + q * .35, -q * .78 * -up, e + q * .55, -q * .35 * -up, e + q * .4, -q * .02 * -up); f(e + q * .5, q * .92 * -up, e + q * .85, q * .6 * -up, e + q * 1.5, q * .42 * -up); f(e + q * 1.35, q * 1.0 * up, e + q * 1.55, q * .6 * up, e + q * 2.1, q * .35 * up, .4);
    } });
  };
  // several shapes of skin as one body, outline that dies away where a part grows out of another
  // (only from u0 on: under the soft root there must be no ink)
  const grow = (K, tube, u0, u1, w = 1) => { const s = Z(), l = s.lw(K, w), n = tube.S.length - 1; s.fill(K, s.tube(tube.S.map((p, i) => [p[0], p[1], p[2] - .35 + (l + .35) * sm(u0, u1, i / n)]).slice(Math.round(u0 * n)), { dense: true }), s.INK); };

  // colour of a part whose root runs into the hand: thin layers, each begins a little further out
  const root = (K, t, u0, u1, colour) => { const c = K.ctx, n = 9; c.save(); c.globalAlpha *= .32; for (let i = 0; i < n; i++) Z().fill(K, t.part(lerp(u0, u1, i / n), 1), colour); c.restore(); Z().fill(K, t.part(u1, 1), colour); };

  /* ---------- the hand that pushes with one finger. x, y = tip of the finger; it comes from the left. press 0..1 = how hard, curl = bend of the finger, hover = the finger still in the air */
  H.finger = (K, o = {}) => near(K, o.px || 8.5, () => {
    const s = Z(), c = pal(o), pr = clamp(o.press || 0), cu = o.curl == null ? 0 : o.curl, br = Math.sin((o.t || 0) * 2) * .12;
    // bones from the knuckle; the tip is put on x, y
    const bend = [2 + cu * 26 + pr * 3, 9 + cu * 44 - pr * 3, 12 + cu * 32 - pr * 26], a0 = -9 - cu * 30 + pr * 4, len = [21, 13.5, 10.5], rad = [7.4, 6.5, 6, 5.3 + pr * .25]; let f = finger(0, 0, a0, len, bend, rad); const ox = (o.x || 0) - f.tip[0] - rad[3] * .92, oy = (o.y || 0) - f.tip[1] + br; f = finger(ox, oy, a0, len, bend, rad);
    const W = [ox - 45, oy + 13 + pr * .6], q = (x, y) => [ox + x, oy + y];
    const fold = [[-3, 9.6, 13, 7.1, 14, 5], [-5, 18.4, 11.6, 6.8, 17, 5], [-8.5, 26, 9.4, 6, 20, 4]].map(([x, y, l, r, a]) => { const p = q(x, y), e = P2(p[0], p[1], a, l); return s.tube([[p[0] - 9, p[1] - 1.4, r], [p[0], p[1], r * 1.02], [e[0], e[1], r * .97]]); });
    const back = s.path([[...q(-47, 1.5), 1], q(-36, -3.4), q(-22, -8), q(-8, -9.2), q(3, -7.4), q(6, 1), q(4, 12), q(1, 21), q(-4, 30), q(-14, 32.6), q(-28, 29), q(-38, 25), [...q(-47, 24.5), 1]]);
    // thumb: only its root and tip show under the hand
    const th = s.tube([[...q(-24, 25), 8], [...q(-8, 33), 6.6], [...q(4, 35), 5.6]]); s.form(K, th, { fill: c.shade, inside: () => { s.strip(K, th.edge('L', .3, .95, .5), 5, c.skin, .7); } });
    s.ink(K, [back, ...fold]); grow(K, f.t, .0, .02);
    for (let i = 2; i >= 0; i--) { const F = fold[i]; s.ink(K, F); s.fill(K, F, s.lin(K, ...q(-6, -4), ...q(6, 36), [[0, c.skin], [.55, c.skin], [1, c.shade]])); s.clip(K, F, () => { const e = F.at(1); lit(K, F, 6.4, c, { dark: .95, dw: 1.3, u0: .3 }); s.spot(K, e[0] + 1, e[1] + 3, 7, c.shade, .5); s.spot(K, e[0] - 2.4, e[1] - 2.6, 4.4, c.light, .9); s.spot(K, e[0] - 1, e[1] - .6, 4.5, c.blush, .34); }); const e = F.at(1), a = F.dir(.9); for (const k of [-.15, .22]) s.pen(K, [P2(e[0], e[1], a / D - 62, 6 - i * .5).map((v, j) => v + (j ? 0 : k * 3)), P2(e[0], e[1], a / D - 20, 4.2).map((v, j) => v + (j ? 0 : k * 3)), P2(e[0], e[1], a / D + 26, 4.4).map((v, j) => v + (j ? 0 : k * 3))], { w: .3, colour: c.line, taper: 'both', end: .5 }); }
    const SK = s.lin(K, ...q(-26, -10), ...q(-14, 34), [[0, c.light], [.25, c.skin], [.6, c.skin], [1, c.shade]]);
    s.fill(K, back, SK); s.clip(K, back, () => {
      s.strip(K, [q(-50, 26), q(-30, 28), q(-12, 33), q(0, 26)], 15, c.shade, .9, { fade: .06 }); s.strip(K, [q(-44, 1), q(-26, -4.4), q(-6, -5.6)], 7, c.light, 1); s.strip(K, [q(-50, 2), q(-49, 14), q(-50, 26)], 12, c.shade, .55, { fade: .05 });
      for (const [x, y] of [[3, 2.4], [1, 11], [-2, 19.6], [-6.4, 27]]) { s.spot(K, x + ox - 4, y + oy, 6.6, c.blush, .3); s.spot(K, x + ox - 5, y + oy - 2, 4.6, c.light, .8); }
      for (const [x0, y0, x1, y1] of [[-6, 4.6, -31, 5], [-8.4, 13, -32, 10.6], [-11, 21.4, -31, 16]]) { s.strip(K, [q(x0, y0 + 1.4), q((x0 + x1) / 2, (y0 + y1) / 2 + 1), q(x1, y1 + 1)], 3, c.shade, .75); s.pen(K, [q(x0 - 3, y0 + .3), q((x0 + x1) / 2, (y0 + y1) / 2 - .4), q(x1, y1)], { w: .3, colour: c.line, taper: 'both', end: .8 }); }
    });
    // finger, its root runs into the hand
    grow(K, f.t, .19, .4); root(K, f.t, .02, .18, c.skin); s.clip(K, f.t, () => {
      lit(K, f.t, 6, c, { u0: .28, dark: .95, dw: 1.35, fade: .16 }); const k = f.J[1], m = f.J[2], e = f.J[3]; s.spot(K, k[0], k[1] - 1, 6, c.blush, .36); s.spot(K, k[0] - 1, k[1] - 3.4, 4, c.light, .7); s.spot(K, m[0], m[1] - 1, 4.8, c.blush, .26); s.spot(K, e[0] + 1.4, e[1] + 1, 5.4, c.blush, .34 + .5 * pr);
      s.strip(K, [q(-2, -1.6), q(-1, 4), q(-3, 8)], 8, c.skin, 1, { fade: .1 });
    });
    crease(K, f, .47, c, 1); crease(K, f, .765, c, 1, { list: [[-.1, .55], [.12, .5]] }); nail(K, f, c, 1, .52, { press: pr });
    s.pen(K, [f.t.edge('R', .14, .15)[0], q(1.5, 7.6), q(-3.6, 8.4)], { w: .7, taper: 'end', end: .8 });
    s.pen(K, [q(-4, -8.4), q(1.6, -5.6), q(3, -1.4)], { w: .3, colour: c.line });
    sleeve(K, [ox - 150, oy + 34], [W[0] + 1, W[1]], [23, 21.5, 14.6], c);
  });

  /* ---------- both hands hold a sheet. The sheet stands w x h in the middle (its lower edge may leave the picture); draw(K) paints its face, origin in its middle.
     y moves everything, tilt degrees, give 0..1 = the thumbs give way (the sheet is handed over) */
  H.sheet = (K, o = {}) => near(K, 8.5, () => {
    const s = Z(), c = pal(o), w = o.w || 78, h = o.h || 104, hy = o.hands == null ? 4 : o.hands, t = o.t || 0, br = Math.sin(t * 1.6) * .35, tip = Math.sin(t * 2.3 + 1) * .5; K.group({ y: (o.y || 0) + br, x: o.x || 0, rot: (o.tilt || 0) * D }, K => {
      const side = m => { const q = (x, y) => [m * (w / 2 + x), hy + y]; return { q }; };
      for (const m of [-1, 1]) {                                          // behind the sheet: four fingers and the ball of the hand
        const { q } = side(m), sl = o.slip ? o.slip * 5 : 0; const fs = [[2, -10.5, 6], [3.4, -.4, 6.4], [3.2, 9.6, 6.2], [1.8, 18.8, 5.5]].map(([x, y, r], i) => s.tube([[...q(-12, y + 1.4), r * .94], [...q(x - 1 + sl, y + (i === 0 ? tip * .3 : 0)), r], [...q(x + 7 + sl, y + 5), r * 1.02], [...q(x + 13, y + 12), r]]));
        const palm = s.path([[...q(-6, 4), 1], q(6, -4), q(16, -3.4), q(23, 5), q(28, 18), q(34, 33), [...q(37, 42), 1], [...q(21, 53), 1], q(12, 42), q(5, 32), [...q(-6, 27), 1]]);
        s.ink(K, [palm, ...fs]); for (let i = 3; i >= 0; i--) { s.ink(K, fs[i]); s.fill(K, fs[i], c.skin); s.clip(K, fs[i], () => { lit(K, fs[i], 6, c, { dark: .9 }); const e = fs[i].at(.45); s.spot(K, e[0], e[1] - 1, 5, c.blush, .3); }); }
        s.fill(K, palm, s.lin(K, ...q(4, -4), ...q(24, 48), [[0, c.skin], [.5, c.skin], [1, c.shade]])); s.clip(K, palm, () => { s.strip(K, [q(-3, 2), q(-2, 14), q(1, 30)], 12, c.shade, .95, { fade: .05 }); s.strip(K, [q(9, -1), q(20, 8), q(28, 28)], 6, m < 0 ? c.light : c.skin, .95); s.strip(K, [q(8, 40), q(22, 52), q(36, 44)], 13, c.shade, .8, { fade: .05 }); s.pen(K, [q(5, 11), q(12, 16), q(15, 25)], { w: .36, colour: c.line }); s.pen(K, [q(14, 29), q(19, 35), q(21, 42)], { w: .32, colour: c.line }); });
        sleeve(K, m < 0 ? [-w / 2 - 92, hy + 104] : [w / 2 + 92, hy + 104], q(28.6, 45), [21, 19.5, 13.4], c);
      }
      // the sheet
      const b = o.bend || 0, x0 = -w / 2, y0 = -h / 2, sh = s.path([[x0, y0, 1], [0, y0 - b * 3], [-x0, y0, 1], [-x0 + b, 0], [-x0, -y0, 1], [0, -y0 - b * 3], [x0, -y0, 1], [x0 - b, 0]]);
      s.soft(K, 1.6, '#222222', .3, cx => { cx.translate(1.8, 2.2); cx.fill(sh); }); s.form(K, sh, { fill: '#fffdf6', inside: K => { if (o.draw) K.group({}, o.draw); const G = s.lin(K, x0, y0, -x0, -y0, [[0, '#ffffff00'], [.6, '#ebebeb00'], [1, '#c5c5c555']]); s.fill(K, sh, G); for (const m of [-1, 1]) { const { q } = side(m); s.soft(K, 1.5, '#333333', .32, cx => { const p = q(-7, 5); cx.beginPath(); cx.ellipse(p[0], p[1], 8.4, 5.4, m * -.2, 0, 2 * PI); cx.fill(); }); } } });
      for (const m of [-1, 1]) {                                          // thumbs in front
        const { q } = side(m), gv = o.give || 0, a = m < 0 ? -8 + gv * -26 : 188 + gv * 26, p = q(13, 9), f = finger(p[0], p[1], a, [9.5, 8.5, 6.6], m < 0 ? [0, 4, 6] : [0, -4, -6], [8.8, 7.4, 6.9, 5.9]); grow(K, f.t, .23, .5); root(K, f.t, .02, .22, c.skin); s.clip(K, f.t, () => { lit(K, f.t, 6.8, c, { dark: .95, u0: .3 }); const e = f.J[3], k = f.J[1]; s.spot(K, e[0], e[1] + 1, 5.6, c.blush, .4); s.spot(K, k[0], k[1], 5, c.blush, .22); }); crease(K, f, .56, c, m < 0 ? 1 : -1, { list: [[-.12, .6], [.1, .7]] }); nail(K, f, c, m < 0 ? 1 : -1, .16);
      }
    });
  });

  /* ---------- a hand with a laser pointer: fist from the right, thumb on the button. aim = degrees (180 = to the left), x, y = nose of the pointer */
  H.laser = (K, o = {}) => near(K, 8.5, () => {
    const s = Z(), c = pal(o), pr = clamp(o.press || 0), a = (o.aim == null ? 188 : o.aim) - 180; K.group({ x: o.x || 0, y: (o.y || 0) + Math.sin((o.t || 0) * 5) * .16, rot: a * D }, K => {
      const q = (x, y) => [x, y];                                         // pointer lies along +x from its nose at 0,0
      // beam
      if (pr > .5) { s.strip(K, [[-1, 0], [-60, 0], [-190, 0]], 2.4, '#ff3b4e', .5, { fade: 0 }); s.strip(K, [[-1, 0], [-60, 0], [-190, 0]], .7, '#ffd9dc', .95, { fade: 0, soft: .5 }); s.spot(K, -.6, 0, 6, '#ff5564', .8); }
      const back = s.path([q(26, 6), q(31, -8), q(40, -14.6), q(56, -13.4), [...q(72, -9.6), 1], [...q(72, 15), 1], q(56, 20), q(38, 24), q(24, 19)]);
      const fs = [[27, 7.4, 6.4], [36, 9.4, 6.7], [44.6, 9.8, 6.3], [52.4, 9, 5.6]].map(([x, y, r]) => s.tube([[x + 5, y - 9, r], [x, y - 1, r], [x + .8, y + 8, r * .98], [x + 6, y + 12.6, r * .9]]));
      s.ink(K, [back]); s.fill(K, back, s.lin(K, 0, -14, 0, 24, [[0, c.light], [.4, c.skin], [1, c.shade]]));
      // pointer
      const pen = s.rrect(0, -3.5, 46, 7, 1.6), nose = s.rrect(-2.4, -2.5, 4, 5, 1); s.form(K, nose, { fill: s.lin(K, 0, -2.5, 0, 2.5, ['#ffe9a8', '#d99a2f', '#8a5316']) }); s.form(K, pen, { fill: s.lin(K, 0, -3.5, 0, 3.5, [[0, '#7d7d7d'], [.28, '#cacaca'], [.45, '#5c5c5c'], [1, '#2d2d2d']]), inside: () => { s.strip(K, [[3, -1.7], [44, -1.7]], .9, '#ffffff', .8); for (const x of [6, 8]) s.pen(K, [[x, -3.4], [x, 3.4]], { w: .5, taper: 'none' }); } });
      s.form(K, s.rrect(15.6, -5.4 + pr * 1, 8, 2.8, 1.2), { fill: '#e2475a' });
      for (let i = 3; i >= 0; i--) { const f = fs[i]; s.ink(K, f); s.fill(K, f, s.lin(K, f.S[0][0] - 6, 0, f.S[0][0] + 7, 6, [[0, c.light], [.45, c.skin], [1, c.shade]])); s.clip(K, f, () => { const e = f.at(.62); s.spot(K, e[0], e[1] + 6, 8, c.shade, .85); s.spot(K, f.at(.35)[0] - 1, f.at(.35)[1], 5, c.blush, .32); s.strip(K, f.edge('R', .15, .8, .35), 3.4, c.light, .9); }); const e = f.at(.42); for (const d of [-.8, .9]) s.pen(K, [[e[0] - 4.4, e[1] + d], [e[0] - 1.4, e[1] + d + .9], [e[0] + 2.2, e[1] + d + .4]], { w: .3, colour: c.line }); }
      // the ball of the thumb and the thumb on the button
      const th = finger(58, -4, 200, [15.5, 13, 7.4], [0, -4 - pr * 1.5, -30 + pr * 6], [9.4, 7.6, 7, 5.8]); grow(K, th.t, .23, .5); root(K, th.t, .02, .22, c.skin); s.clip(K, th.t, () => { lit(K, th.t, 6.8, c, { dark: .85, u0: .3 }); s.spot(K, th.J[3][0], th.J[3][1] + 2, 5.4, c.blush, .4 + .4 * pr); s.spot(K, th.J[1][0], th.J[1][1], 5, c.blush, .26); }); crease(K, th, .55, c, -1, { list: [[-.12, .6], [.1, .7]] }); s.pen(K, th.t.edge('R', .02, .5, -.07), { w: 1, taper: 'none' }); nail(K, th, c, -1, .42, { press: pr });
      s.clip(K, back, () => { s.strip(K, [[70, 16], [56, 20], [42, 23]], 10, c.shade, .7, { fade: .05 }); });
      sleeve(K, [170, 20], [71.5, 2.8], [23, 20.5, 14], c);
    });
  });

  /* ---------- an open palm from below that receives something. x, y = middle of the palm; open 0..1; give(K) = what lies in it (origin on the palm) */
  H.palm = (K, o = {}) => near(K, 8.5, () => {
    const s = Z(), c = pal(o), op = o.open == null ? 1 : clamp(o.open), dip = o.dip || 0; K.group({ x: o.x || 0, y: (o.y || 0) + dip * 2 + Math.sin((o.t || 0) * 1.7) * .3 }, K => {
      const cu = 1 - op, fs = [[-8, -2, -172, [15, 11, 8.6], 7], [-9, 4.6, 181, [17.4, 12.4, 9], 7.2], [-8, 11.4, 175, [16, 11.6, 8.6], 7], [-4, 17.6, 167, [12.6, 9.2, 7.4], 6.1]].map(([x, y, a, l, r]) => finger(x, y, a, l, [8 + cu * 26, 13 + cu * 42, 10 + cu * 30], [r * 1.05, r, r * .95, r * .84]));
      const palm = s.path([q0(-10, -6), q0(4, -8.4), q0(22, -7), [38, -3, 1], [38, 24, 1], q0(24, 26.6), q0(6, 25.4), q0(-7, 21)]);
      s.ink(K, [palm, ...fs.map(f => f.t)]); for (const f of [fs[0], fs[1], fs[2], fs[3]]) { s.ink(K, f.t); s.fill(K, f.t, c.skin); s.clip(K, f.t, () => { lit(K, f.t, 6.6, c, { dark: .85 }); for (const j of [1, 2]) { const p = f.J[j]; s.spot(K, p[0], p[1], 5, c.shade, .32); } s.spot(K, f.J[3][0], f.J[3][1] - 1, 5.2, c.blush, .55); }); for (const u of [.42, .72]) { const e = f.t.at(u), a = f.t.dir(u), n = [Math.sin(a), -Math.cos(a)]; s.pen(K, [[e[0] + n[0] * e[2] * .8, e[1] + n[1] * e[2] * .8], [e[0] + Math.cos(a) * .9, e[1] + Math.sin(a) * .9], [e[0] - n[0] * e[2] * .8, e[1] - n[1] * e[2] * .8]], { w: .32, colour: c.line }); } }
      s.fill(K, palm, s.lin(K, -4, -8, 8, 28, [[0, c.light], [.4, c.skin], [1, c.shade]])); s.clip(K, palm, () => { s.strip(K, [[-12, 22], [10, 28], [40, 27]], 12, c.shade, .9, { fade: .05 }); s.spot(K, 12, 8, 14, c.shade, .5, { flat: .55 }); s.spot(K, 22, 1, 9, c.blush, .3, { flat: .6 }); for (const f of fs) s.spot(K, f.J[0][0] + 3, f.J[0][1], 6, c.blush, .28); s.pen(K, [[-6, 2], [6, 6], [14, 15], [16, 24]], { w: .42, colour: c.line }); s.pen(K, [[-7, 9], [4, 12], [10, 20]], { w: .34, colour: c.line }); s.pen(K, [[26, -4], [20, 3], [18, 10]], { w: .32, colour: c.line }); });
      if (o.give) { s.soft(K, 1.8, '#333333', .3, cx => { cx.beginPath(); cx.ellipse(1, 7, 17, 4.6, 0, 0, 2 * PI); cx.fill(); }); K.group({ x: 0, y: 5 }, o.give); }
      const th = finger(25, 0, 214 - cu * 6, [13, 10.6, 7.4], [6, 10 - cu * -14, 4], [9.6, 7.6, 7, 5.8]); grow(K, th.t, .23, .5); root(K, th.t, .02, .22, c.skin); s.clip(K, th.t, () => { lit(K, th.t, 6.8, c, { dark: .8, u0: .32 }); s.spot(K, th.J[3][0], th.J[3][1], 5.4, c.blush, .45); }); crease(K, th, .56, c, -1, { list: [[-.1, .6], [.12, .6]] }); s.pen(K, th.t.edge('R', .04, .5, -.07), { w: 1, taper: 'start', end: .2 });
      sleeve(K, [140, 26], [36, 10.2], [23, 20.5, 14.4], c);
    });
  });
  const q0 = (x, y) => [x, y];

  /* ---------- the hand that switches a lamp on: from the lower right, first finger on a round button. x, y = the button, press 0..1 */
  H.lamp = (K, o = {}) => near(K, 8.5, () => {
    const c = pal(o), pr = clamp(o.press || 0), near2 = o.near == null ? 1 : o.near; K.group({ x: (o.x || 0) + (1 - near2) * 30 + (1 - pr) * 2.4, y: (o.y || 0) + (1 - near2) * 24 + (1 - pr) * 1.6, sx: -1, sy: 1 }, K => K.group({ rot: -27 * D }, K => { const s0 = K.softPx; H.finger(K, { ...o, x: 0, y: 0, press: pr, curl: .16 + .1 * (1 - near2) }); K.softPx = s0; void c; }));
  });
})(typeof window === 'undefined' ? globalThis : window);
