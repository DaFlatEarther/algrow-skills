/* cast.js - the people of the film. After puppet.js. Colours by hand, shapes our own. */
(function (g) {
  const T = g.TOON, PU = T.puppet, { mix, alpha, add, sub, nor, rotp, lerp, clamp, D, curve3, sm } = PU.fns, tb = PU.table, INK = PU.INK, tones = PU.tones;

  /* ---------- clothes: small painters that lie on the body (m.S(degrees round, cm below the neck)) */
  const wings = (P, R, m, col, o = {}) => {                                                                                  // two points of a shirt collar
    const { sk, v } = R, by = sk.by / D, w = o.w || 8.4, l = o.l || 8.6, c = tones(col); if (Math.cos(sk.by) < -.2) { P.shape([sk.U(-6.4, sk.top + 1.5), sk.U(0, sk.top + 3.4), sk.U(6.4, sk.top + 1.5), sk.U(5.6, sk.top - 4.6), sk.U(-5.6, sk.top - 4.6)], c.base, { inside: () => P.glow(...sk.U(0, sk.top + 3), 9, 4, c.dark, .5) }); return; }
    const cx = Math.sin(sk.by) * 5.4, sq = lerp(1, .62, Math.abs(Math.sin(sk.by)));
    for (const q of (sk.by >= 0 ? [1, -1] : [-1, 1])) { const k = q * sq * (q * Math.sin(sk.by) > 0 ? .8 : 1.12), a = sk.U(cx, sk.top + 2.6), b = sk.U(cx + k * 6.2, sk.top - 4.4), e = sk.U(cx + k * (w + .6), sk.top + 1.2), f = sk.U(cx + k * w * .74, sk.top + l); P.shape([a, b, e, f], c.base, { sharp: 1, inside: () => P.glow(f[0], f[1], 7, 6, c.dark, .55) }); }
  };
  const tie = (P, R, m, C, o = {}) => {                                                                                      // knot and blade; the blade swings a little late
    const { sk, st } = R, x = Math.sin(sk.by) * 5.4, sw = (st.swing || 0) * 5, l = o.l || 27, wd = lerp(1, .7, Math.abs(Math.sin(sk.by))), Q = (a, y) => sk.U(x * (1 - y / 60) + Math.sin(sk.by) * y * .16 + a * wd + sw * (y / l) * (y / l), sk.top + 2 + y); if (Math.cos(sk.by) < .05) return;
    P.shape([[...Q(-1.7, 4), 1], [...Q(1.7, 4), 1], [...Q(3.9, l - 5), 1], [...Q(0, l), 1], [...Q(-3.9, l - 5), 1]], C.base, { sharp: 1, inside: () => { P.glow(...Q(P.ls * -4, l * .6), 4, l * .6, C.dark, .8); for (const y of o.stripes || []) P.line([Q(-5, y + 2.4), Q(5, y - 2.4)], { cm: 1.7, colour: C.light, sharp: 1 }); } });
    P.shape([Q(-2.9, 0), Q(2.9, 0), Q(1.8, 4.8), Q(-1.8, 4.8)], C.base, { sharp: 1 });
  };
  const jacketFront = (P, R, m, hem, o) => {                                                                                 // shirt between two lapels
    const by = R.sk.by / D, S = (a, y) => m.S(a, y); if (Math.cos(R.sk.by) < -.05) return; const C = R.s.top, op = o.open || 13, y1 = o.y1 || 24;
    P.shape([S(-26, -4), S(26, -4), S(op, y1 * .55), S(o.closed ? 1 : op * .55, y1), S(o.closed ? 1 : op, hem + 3), S(o.closed ? -1 : -op, hem + 3), S(o.closed ? -1 : -op * .55, y1), S(-op, y1 * .55)], o.shirt, { sharp: 1, inside: () => { P.glow(...S(0, 2), 12, 9, mix(o.shirt, '#5b3f9e', .45), .8); if (o.draw) o.draw(S); } });
    if (o.closed) P.line([S(0, y1), S(1.5, hem + 3)], { w: .8 });
    if (o.tie && R.st.tie !== false) tie(P, R, m, o.tie, { l: Math.min(27, y1 + 4), stripes: o.stripes });
    for (const q of [-1, 1]) { P.shape([S(q * 22, -4), S(q * 40, 1), S(q * (op + 21), y1 * .42), S(q * (op + 14), y1 * .5), S(q * (op + 17), y1 * .58), S(q * (o.closed ? 2 : op * .7), y1)], o.lapel || mix(C.base, C.light, .16), { sharp: 1, w: .8 }); }
    for (const y of o.buttons || []) { const p = S(o.closed ? 5 : op + 6, y); P.dot(p[0], p[1], 1.05, 1.05, INK); }
    if (o.pocket) P.line([S(34, 17), S(56, 16)], { w: .7 });
  };
  const badge = (P, R, m, col, o = {}) => { const { sk, st } = R; if (Math.cos(sk.by) < .1) return; const a = m.S(-30, -2), b = m.S(30, -2), sw = (st.swing || 0) * 3.4, x = Math.sin(sk.by) * 7, e = sk.U(x + sw, sk.top + (o.y || 21)); P.line([a, [lerp(a[0], e[0], .7), lerp(a[1], e[1], .6)], e], { cm: 1.5, colour: col }); P.line([b, [lerp(b[0], e[0], .7), lerp(b[1], e[1], .6)], e], { cm: 1.5, colour: col }); const Q = (u, w) => add(e, rotp([u, w], R.v.lean * D + sw * .05)); P.shape([Q(-4, 0), Q(4, 0), Q(4, 10), Q(-4, 10)], '#fdf8ee', { sharp: 1, w: .85, inside: () => { P.dot(...Q(0, 3.7), 2, 2, o.face || '#b87650'); P.dot(...Q(0, 7.4), 2.8, 1.6, o.body || '#2f9e6b'); } }); };

  /* ---------- the hero */
  PU.add('hero', {
    hero: true, skin: { base: '#ffe5cc', dark: '#d0b4ea', light: '#fff4e4' }, blush: '#ff9d86', dim: { hw: 24.5, hh: 29, egg: .085, sq: .94 }, ear: 4.6, earY: -10, eyeLat: -5, mouthLat: -40,
    hairC: { base: '#d9632a', dark: '#97351f', light: '#ffa45c' }, browC: '#5c1f36', hairM: 18,
    hair: {
      cap: { f: tb([[0, 50], [30, 47], [52, 34], [70, 16], [84, -4], [96, 4], [112, -14], [140, -34], [180, -38]]), r: 1.05, comb: [-150, -120, 120, 150, 180], twist: 0, top: 78 },
      strands: [{ p: [[-15, 17, 11, 7.5], [-13, 24, 9.5, 9.5], [-6, 32, 9, 10.5], [4, 38, 12, 9.8], [14, 39.4, 16.5, 7.8], [21.4, 35.4, 20.5, 5.4], [23, 29.4, 22, 3.2], [19.8, 26, 21, 1.7], [17.2, 27.4, 20, .7]], z0: -7, soft: 1, lines: [[-.12, .16, .72], [.48, .3, .8]] }],
    },
    top: { base: '#ffc21a', dark: '#d97f0a', light: '#ffe884' }, rib: true, cuffC: { base: '#ffb60d', dark: '#cf780a', light: '#ffe07a' }, pants: { base: '#2f3157', dark: '#181538', light: '#5b63a0' }, shoe: { base: '#f4f0ff', dark: '#b7a4e0', light: '#7d95e8' },
    sockL: tones('#e8553d', '#a82c3a', '#ffd9b8'), sockR: tones('#3aa79b', '#1e6a7d', '#d8f7dc'),
    collar(P, R, m) { wings(P, R, m, '#ffffff', { w: 9, l: 8.4 }); },
    over(P, R, m) {                                                                                                        // state.bag: a bag on a strap, hangs at the hip of our side and swings a little late
      if (!R.st.bag) return; const { sk, st } = R, sn = Math.sin(sk.by), co = Math.cos(sk.by), sw = (st.swing || 0) * 3, C = tones('#8a5a3c', '#54304a', '#c08a5e'), o = sk.U(lerp(-13, -4, Math.abs(sn)) * (sn < 0 ? -1 : 1) + sw, sk.top + 42), a = m.S(co > 0 ? 24 : 156, 0); P.line([a, m.S(co > 0 ? -28 : 200, 22), [o[0], o[1] - 9]], { cm: 3.1, colour: INK }); P.line([a, m.S(co > 0 ? -28 : 200, 22), [o[0], o[1] - 9]], { cm: 2, colour: C.base });
      const Q = (x, y) => add(o, rotp([x, y], sw * .02)); P.shape([[...Q(-11, -8), 1], [...Q(11, -8), 1], [...Q(11.6, 9), 1], [...Q(-11.6, 9), 1]], C.base, { inside: () => { P.glow(...Q(9, 8), 14, 12, C.dark, .8); } }); P.shape([[...Q(-11.4, -9), 1], [...Q(11.4, -9), 1], [...Q(11, 1), 1], [...Q(0, 3.4)], [...Q(-11, 1), 1]], mix(C.base, C.light, .3), { w: .8 }); P.dot(...Q(0, .6), 1.4, 1.2, '#f0c060');
    },
  });

  /* ---------- PARTNER: a cloud of dark curls, green jacket, badge, always a mug */
  const curls = []; { const row = (la, a, b, n, d, r) => { for (let i = 0; i < n; i++) curls.push([n > 1 ? a + (b - a) * i / (n - 1) : a, la + (i % 2 ? 3 : -2), d, r + (i % 3) * .8 - .8]); }; row(82, 0, 0, 1, 1.12, 11); row(60, -160, 160, 8, 1.13, 10.6); row(54, -54, 54, 5, 1.04, 7.8); row(30, 64, 296, 8, 1.2, 11.4); row(4, 80, 280, 7, 1.27, 11.8); row(-22, 88, 272, 7, 1.24, 11); row(-44, 122, 238, 4, 1.12, 9.6); }
  PU.add('partner', {
    skin: { base: '#bb7a52', dark: '#7d4458', light: '#dba077' }, blush: '#e0564f', sclera: '#fff4e6', iris: '#5a2f86', lash: 1, eye: 1.02, eyeLat: -4, mouthLat: -39, browC: '#2c123f', browT: .92, browUp: .6, ear: 4.2, earY: -12, hairM: 22,
    dim: { hw: 24, hh: 26, egg: .04, sq: .86, leg: 47, tor: 40, sw: 14.6, ws: 13.4, wh: 15.6, ar: 6.2, aw: 5.4, lr: 7.8, lw: 6.4, hip: 8, hand: .94 }, hairC: { base: '#3b2142', dark: '#211036', light: '#85507e' }, hair: { blobs: curls, cap: { f: tb([[0, 47], [40, 43], [62, 22], [78, 0], [100, -22], [130, -40], [180, -46]]), r: 1.05 } },
    top: { base: '#2f9e6b', dark: '#17624f', light: '#7ddba4' }, pants: { base: '#4a3a63', dark: '#2b1b4a', light: '#7d6a9c' }, shoe: { base: '#ffffff', dark: '#b9a9df', light: '#e46a5e' }, cuffL: 4.6, ribs: false, long: 5, flare: .8,
    dress(P, R, m, hem) { jacketFront(P, R, m, hem, { shirt: '#f3e6d3', open: 11, y1: 30, buttons: [], lapel: '#3fb37d' }); P.line([m.S(26, 34), m.S(48, 33)], { w: .8 }); P.line([m.S(-26, 34), m.S(-48, 33)], { w: .8 }); },
    over(P, R, m) { badge(P, R, m, '#e46a5e', { y: 22 }); },
    wearHead(P, H) { for (const q of [-1, 1]) { const e = H.M(q * 90, -24, 1.06); e[0] = H.keep(e[0], 2.4); if (e[3] > -.15) { P.shape(() => P.c.ellipse(e[0], e[1] + 1, 2.2, 2.2, 0, 0, 7), '#ffe9c9', { w: .7 }); } } },
  });

  /* ---------- colleagues */
  PU.add('omar', {
    skin: { base: '#d99c6c', dark: '#a0605c', light: '#f0c092' }, blush: '#e8624e', eyeLat: 2, mouthLat: -33, browC: '#1f1030', browT: 1.25, ear: 4.8, hairC: { base: '#2b2038', dark: '#160c28', light: '#6a5b86' }, beardC: '#2b2038', hairM: 8,
    dim: { hw: 22.5, hh: 29.5, egg: -.03, sq: .82, leg: 55, tor: 43, sw: 17.5, ws: 16, wh: 17, ar: 7, arm: 20.5, fore: 19.6 }, hair: { cap: { f: tb([[0, 47], [35, 49], [58, 38], [72, 22], [84, 4], [100, -10], [130, -32], [180, -38]]), r: 1.075, comb: [-140, -110, -40, 0, 40, 110, 140, 180], twist: 3, top: 70 } }, beard: { f: tb([[0, -20], [16, -19], [30, -25], [48, -22], [66, -8], [82, 4], [95, 0], [180, -30]]) },
    top: { base: '#2c8291', dark: '#1a4d72', light: '#7cc9cf' }, pants: { base: '#7a6a5e', dark: '#4a3850', light: '#a89a88' }, shoe: { base: '#6b3f38', dark: '#3d1f38', light: '#a87262' }, sole: '#e8dccb', cuffL: 4.4,
    dress(P, R, m, hem) { jacketFront(P, R, m, hem, { shirt: '#ffffff', open: 9, y1: 22, closed: 1, lapel: '#3f97a4' }); for (const y of [27, 34]) { const p = m.S(6, y); if (p.z > .2) P.dot(p[0], p[1], 1.2, 1.2, '#ffe9c9'); } }, over(P, R, m) { badge(P, R, m, '#3b6fd1', { y: 20, face: '#d99c6c', body: '#2c8291' }); },
  });
  PU.add('lise', {
    skin: { base: '#ffe0cc', dark: '#cfaee4', light: '#fff4ea' }, lash: 1, eyeLat: -4, mouthLat: -38, ear: 4, earY: -10, browC: '#7a4a55', browT: .85, hairC: { base: '#ecd3a2', dark: '#b58a7a', light: '#fff3d4' }, hairM: 34,
    dim: { hw: 22.5, hh: 26.5, egg: .06, leg: 46, tor: 38, sw: 13.6, ws: 12.6, wh: 14, ar: 5.8, aw: 5, lr: 6, lw: 5.4, hip: 6.8, hand: .9, neckR: 4.2 }, hair: { cap: { f: tb([[-180, -36], [-130, -34], [-100, -12], [-84, 6], [-64, 26], [-30, 38], [0, 50], [22, 52], [52, 30], [74, 10], [92, -8], [130, -34], [180, -36]]), r: 1.07, comb: [-120, -60, -30, 30, 60, 110, 160], twist: 0, top: 80 }, strands: [{ p: [[-3, 24, -7, 8], [0, 33, -8, 12.5], [2, 41, -8, 12], [4, 47, -7, 8]], z0: -1, whole: 1, soft: .5, lines: [[-.5, .2, .8], [.1, .15, .8], [.55, .2, .7]] }] },
    top: { base: '#b79be8', dark: '#7a56bd', light: '#e4d4ff' }, skirt: { base: '#3b4a7d', dark: '#222656', light: '#6d7fb5' }, skirtL: 25, legs: 1, pants: '#3b4a7d', shoe: { base: '#c94f6d', dark: '#7d2358', light: '#f39bb0' }, sole: '#8f2c55', ribs: false, cuffL: 3.6, long: 1,
    collar(P, R, m) { wings(P, R, m, '#ffffff', { w: 7.6, l: 6.4 }); }, over(P, R, m) { badge(P, R, m, '#c94f6d', { y: 20, face: '#ffe0cc', body: '#b79be8' }); },
  });
  PU.add('hugo', {
    skin: { base: '#ffd2b8', dark: '#cf94c8', light: '#ffe9da' }, blush: '#ff6f66', eyeLat: 2, mouthLat: -42, ear: 5.4, browC: '#5e3b4a', browT: 1.15, belly: 7.5, hairC: { base: '#8a5a4a', dark: '#573250', light: '#b98a72' }, noHairShade: 1, hairM: 6,
    dim: { hw: 26, hh: 25.5, egg: .1, sq: .84, leg: 40, tor: 41, sw: 18.4, ws: 18, wh: 21, ar: 7.4, aw: 6.6, lr: 9.4, lw: 8, hip: 10 }, hair: { ring: 1, tufts: [[80, 12, 3.6], [90, 6, 5], [96, -6, 5.2], [92, -17, 4.4]] }, stache(P) { P.c.save(); P.c.translate(0, -4.6); P.shape([[0, -1.8], [4.5, -2.8], [9.6, .4], [11.4, 3.6, 1], [6, 3.9], [0, 2], [-6, 3.9], [-11.4, 3.6, 1], [-9.6, .4], [-4.5, -2.8]], '#8a5a4a', { w: .7 }); P.c.restore(); },
    top: { base: '#8fc3ea', dark: '#5478c4', light: '#d8f0ff' }, short: 1, pants: { base: '#5d6277', dark: '#383560', light: '#8f95ad' }, shoe: { base: '#4a3140', dark: '#26143a', light: '#86647a' }, sole: '#d8c6b8', ribs: false, cuffL: 4,
    collar(P, R, m) { if (R.st.tie !== false) tie(P, R, m, tones('#4a5fb8', '#2d3483', '#8fa4ee'), { l: 30, stripes: [8, 15, 22] }); wings(P, R, m, '#d8f0ff', { w: 9.4, l: 7.4 }); },
  });
  PU.add('mei', {
    skin: { base: '#ffe3c4', dark: '#d3ade0', light: '#fff5e6' }, lash: 1, eyeLat: -7, mouthLat: -41, ear: 0, browC: '#1d1238', browT: .8, hairC: { base: '#2a2350', dark: '#130d33', light: '#6f69b8' }, hairM: 10,
    dim: { hw: 24.5, hh: 25, egg: .08, sq: .82, leg: 42, tor: 37, sw: 13.2, ws: 12.4, wh: 14.4, ar: 6, aw: 5.4, lr: 6, lw: 5.2, hip: 6.6, hand: .9, neckR: 4.2 }, hair: { bob: 1, cap: { f: tb([[0, 24], [30, 23], [44, 20], [52, 4], [58, -30], [70, -44], [110, -52], [180, -54]]), r: 1.12, comb: [-150, -110, -75, -22, 0, 22, 75, 110, 150], top: 84 } }, glasses: { colour: '#e0566a', w: 8.4, h: 8, noArms: 1 },
    top: { base: '#ef7a72', dark: '#b2406e', light: '#ffc0ae' }, rib: true, pants: { base: '#59638f', dark: '#333061', light: '#8d98c4' }, shoe: { base: '#f6f0ff', dark: '#b7a4e0', light: '#ef7a72' }, over(P, R, m) { badge(P, R, m, '#3aa79b', { y: 20, face: '#ffe3c4', body: '#ef7a72' }); },
  });
  PU.add('bruno', {
    skin: { base: '#93603f', dark: '#5c3050', light: '#b98560' }, sclera: '#fff4e6', iris: '#5a2f86', blush: '#c04a48', eyeLat: 0, mouthLat: -36, browC: '#22102e', browT: 1.3, ear: 4.6, hairC: { base: '#2f1b33', dark: '#190c26', light: '#5d4263' }, hairM: 6,
    dim: { hw: 23.5, hh: 26.5, egg: -.02, sq: .68, leg: 53, tor: 46, sw: 21.5, ws: 20.5, wh: 18.5, ar: 8.6, aw: 6.8, arm: 21, fore: 19.5, lr: 9, lw: 7.6, hip: 9.6, hand: 1.1, neckR: 6.6 }, hair: { cap: { f: tb([[0, 44], [36, 44], [54, 36], [60, 18], [78, 12], [92, 0], [130, -26], [180, -30]]), r: 1.03 } },
    top: { base: '#36508f', dark: '#1f2a66', light: '#7793d8' }, rib: true, pants: { base: '#a08f7d', dark: '#6b5468', light: '#cbbca6' }, shoe: { base: '#e9e3f5', dark: '#a896cf', light: '#36508f' }, neckC: null, over(P, R, m) { badge(P, R, m, '#e46a5e', { y: 24, face: '#93603f', body: '#36508f' }); },
    collar(P, R, m) { const { sk } = R; P.shape([sk.U(-7.6, sk.top - 1.6), sk.U(0, sk.top + 2), sk.U(7.6, sk.top - 1.6), sk.U(8, sk.top + 1.6), sk.U(0, sk.top + 5), sk.U(-8, sk.top + 1.6)], '#2a3f78', { w: .8 }); },
  });
  PU.add('vera', {
    skin: { base: '#ffe2d6', dark: '#c9acdf', light: '#fff5f0' }, lash: 1, eyeLat: -3, mouthLat: -39, ear: 4.2, browC: '#6d5b86', browT: .9, hairC: { base: '#dcdcec', dark: '#9189bd', light: '#ffffff' }, hairM: 14,
    dim: { hw: 21, hh: 28.5, egg: .02, sq: .9, leg: 52, tor: 42, sw: 13.4, ws: 12.2, wh: 13, ar: 5.6, aw: 4.9, lr: 5.8, lw: 5, hip: 6.6, hand: .94, neckR: 4.6 }, hair: { cap: { f: tb([[-180, -30], [-120, -22], [-92, 0], [-70, 24], [-40, 44], [0, 40], [30, 30], [50, 14], [66, 2], [90, -6], [130, -26], [180, -30]]), r: 1.09, comb: [-130, -90, 100, 140, 180], top: 80 }, strands: [{ p: [[-16, 20, 9, 5.5], [-9, 27, 14, 8], [2, 28, 18, 8.5], [12, 22, 19, 7], [19, 12, 16, 4.4], [21, 4, 13, 1.6]], z0: -6, soft: .4, lines: [[-.2, .15, .8], [.4, .2, .7]] }] },
    glasses: { colour: '#7a3b8f', w: 9, h: 7.4, square: 1 }, top: { base: '#7d3f7d', dark: '#4b1f5e', light: '#b981c4' }, neckC: '#7d3f7d', skirt: { base: '#5b5f78', dark: '#35335c', light: '#8d92ab' }, skirtL: 34, legs: 1, pants: '#5b5f78', shoe: { base: '#2f2748', dark: '#170f33', light: '#6d6394' }, sole: '#170f33', ribs: false, cuffL: 4,
    over(P, R, m) { if (Math.cos(R.sk.by) > .1) { for (let i = -5; i <= 5; i++) { const p = m.S(i * 7, 8.5 - i * i * .24); P.dot(p[0], p[1], 1.5, 1.5, INK); P.dot(p[0], p[1], 1.0, 1.0, '#fff4e6'); } } },
  });

  /* ---------- shareholders: grey suits */
  const suit = (o) => ({ dress(P, R, m, hem) { jacketFront(P, R, m, hem, { shirt: '#ffffff', open: 10, y1: 25, closed: 1, pocket: 1, ...o }); for (const y of [30, 37]) { const p = m.S(6, y); if (p.z > .2) P.dot(p[0], p[1], 1.15, 1.15, INK); } } });
  PU.add('sh1', {
    skin: { base: '#ffd6c4', dark: '#cd97cc', light: '#ffeee4' }, blush: '#ff7268', eyeLat: 1, mouthLat: -42, ear: 5.2, browC: '#8d88a8', browT: 1.4, belly: 9, noHairShade: 1, hairC: { base: '#e6e4f0', dark: '#a49cc9', light: '#ffffff' }, hairM: 6,
    dim: { hw: 27, hh: 25, egg: .13, sq: .8, leg: 41, tor: 43, sw: 20, ws: 19.5, wh: 23, ar: 7.8, aw: 6.6, lr: 9.8, lw: 8.2, hip: 11 }, stache(P) { P.c.save(); P.c.translate(0, -4.8); P.shape([[0, -2.6], [4.6, -4.2], [10.4, -1.6], [13.4, 5.6, 1], [8.4, 5], [3.6, 3.4], [0, 2.4], [-3.6, 3.4], [-8.4, 5], [-13.4, 5.6, 1], [-10.4, -1.6], [-4.6, -4.2]], '#c3bdd8', { w: .8, inside: () => { for (const q of [-1, 1]) for (const x of [2.6, 5.6, 8.4]) P.line([[q * x, -2.6 + x * .2], [q * (x + 1.4), 3 + x * .12]], { cm: .6, colour: '#8c82b4', alpha: .8 }); } }); P.c.restore(); },
    top: { base: '#7c8096', dark: '#4b4970', light: '#b3b8cb' }, pants: { base: '#6b6f86', dark: '#403d63', light: '#9da2b8' }, shoe: { base: '#332a49', dark: '#170f33', light: '#746a96' }, sole: '#170f33', cuffC: tones('#ffffff', '#b7a4e0'), cuffL: 3.4, ribs: false, ...suit({ tie: tones('#2f6f6a', '#184450', '#6fb8ac'), stripes: [7, 14, 21] }),
  });
  PU.add('sh2', {
    skin: { base: '#f2c9a8', dark: '#bb86b4', light: '#ffe6cf' }, lash: 1, eyeLat: -4, mouthLat: -39, ear: 0, browC: '#3a3f63', browT: .95, hairC: { base: '#54607f', dark: '#2e3058', light: '#95a3c4' }, hairM: 12,
    dim: { hw: 21.5, hh: 28, egg: .03, leg: 51, tor: 42, sw: 14.6, ws: 13.4, wh: 14.4, ar: 6, aw: 5.2, lr: 6, lw: 5.2, hip: 6.8, hand: .94, neckR: 4.4 }, hair: { cap: { f: tb([[-180, -52], [-110, -50], [-80, -42], [-66, -16], [-56, 14], [-36, 36], [-10, 50], [16, 40], [40, 22], [56, 2], [66, -20], [80, -42], [110, -50], [180, -52]]), r: 1.13, comb: [-150, -115, -80, -45, 34, 62, 90, 125, 160], top: 80 } },
    top: { base: '#6d7288', dark: '#3f3d66', light: '#a5abc2' }, skirt: { base: '#6d7288', dark: '#3f3d66', light: '#a5abc2' }, skirtL: 27, legs: 1, pants: '#6d7288', shoe: { base: '#332a49', dark: '#170f33', light: '#746a96' }, sole: '#170f33', cuffC: tones('#ffffff', '#b7a4e0'), cuffL: 3, ribs: false, ...suit({ shirt: '#f6e9f0', y1: 24 }),
    over(P, R, m) { if (Math.cos(R.sk.by) > .1) for (let i = -4; i <= 4; i++) { const p = m.S(i * 7, 7 - i * i * .3); P.dot(p[0], p[1], 1.7, 1.7, INK); P.dot(p[0], p[1], 1.15, 1.15, '#fff4e6'); } }, wearHead(P, H) { for (const q of [-1, 1]) { const e = H.M(q * 90, -22, 1.07); e[0] = H.keep(e[0], 2.4); if (e[3] > -.15) P.shape(() => P.c.ellipse(e[0], e[1], 1.9, 1.9, 0, 0, 7), '#fff4e6', { w: .7 }); } },
  });
  PU.add('sh3', {
    skin: { base: '#ffe0d2', dark: '#c6a2d8', light: '#fff3ec' }, eyeLat: -2, mouthLat: -40, ear: 6, browC: '#b9b5cf', browT: 1.5, noHairShade: 1, hairC: { base: '#f1effa', dark: '#aaa2cf', light: '#ffffff' }, hairM: 14,
    dim: { hw: 21, hh: 29.5, egg: -.06, sq: .9, leg: 47, tor: 39, sw: 13.6, ws: 12.4, wh: 13.4, ar: 5.8, aw: 5.2, lr: 6.8, lw: 6, hip: 7, neckR: 3.8 }, hair: { ring: 1, tufts: 1 }, glasses: { colour: '#6d5b86', w: 8, h: 8 },
    top: { base: '#8c8fa0', dark: '#56547a', light: '#bfc3d2' }, pants: { base: '#5d6078', dark: '#38365c', light: '#8f94ab' }, shoe: { base: '#4a3140', dark: '#26143a', light: '#86647a' }, sole: '#26143a', cuffC: tones('#ffffff', '#b7a4e0'), cuffL: 3.2, ribs: false, ...suit({}),
    over(P, R, m) { if (Math.cos(R.sk.by) < .1) return; const o = R.sk.U(Math.sin(R.sk.by) * 5.4, R.sk.top + 4.4); for (const q of [-1, 1]) P.shape([[o[0], o[1]], [o[0] + q * 6.4, o[1] - 3.4], [o[0] + q * 6.8, o[1] + 3.2]], '#7a4fa8', { sharp: 1, w: .8 }); P.shape(() => P.c.ellipse(o[0], o[1], 1.7, 2, 0, 0, 7), '#8d63bb', { w: .8 }); },
  });
  /* ---------- things for the hand: hold:{R: PU.gear.mug()}, hold:{both: PU.gear.report()}. Origin = the palm; 1 = 1 cm */
  const G = PU.gear = {}, item = (fn, o) => Object.assign(K => { const P = PU.pen(K, {}); fn(P, P.c); }, o), rect = (P, x, y, w, h, col, o) => P.shape([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], col, { sharp: 1, ...o });
  G.mug = (o = {}) => item((P, c) => { const C = tones(o.colour || '#e46a5e'), s = o.side || -1, x = o.mid ? 0 : 5.4 * s; c.save(); c.translate(x * 1.45, .6); c.scale(1.18, 1.24); if (o.handle) { P.L; c.beginPath(); c.ellipse(s * 7, 1, 4, 4.4, 0, 0, 7); c.lineWidth = 2.4 + 2 * P.L; c.strokeStyle = INK; c.stroke(); c.lineWidth = 2.4; c.strokeStyle = C.base; c.stroke(); } P.shape([[-6, -7, 1], [6, -7, 1], [5.6, 6, 1], [4.4, 7.4], [-4.4, 7.4], [-5.6, 6, 1]], C.base, { inside: () => { P.glow(5, 2, 6, 10, C.dark, .8); c.fillStyle = alpha('#fff4e6', .9); c.fillRect(-8, 1.6, 16, 1.7); P.line([[-3.6, -4], [-3.6, .2]], { cm: 1.2, colour: C.light, alpha: .9 }); } }); P.shape(() => c.ellipse(0, -7, 6, 1.7, 0, 0, 7), '#5a2f3a', { w: .9 }); c.restore(); }, { hand: 'grip', wide: o.mid ? 22.5 : 0 });
  const sheet = (P, w, h, o) => { const c = P.c; rect(P, -w / 2, -h / 2, w, h, '#fffaf0', { inside: () => { P.glow(w / 2, h / 2, w * .8, h * .7, '#cbb7ea', .6); if (o.back) return; const L = (y, a, b, col, cm) => P.line([[a, y], [b, y]], { cm: cm || .9, colour: col || '#6b6394', sharp: 1 }); L(-h / 2 + 4, -w / 2 + 3.4, w / 2 - 9, INK, 1.5); for (let i = 0; i < 3; i++) L(-h / 2 + 8 + i * 2.8, -w / 2 + 3.4, w / 2 - (i === 2 ? 9 : 3.4)); c.strokeStyle = '#8f86bb'; P.line([[-w / 2 + 4, h * .02], [-w / 2 + 4, h / 2 - 3.4], [w / 2 - 3.4, h / 2 - 3.4]], { cm: .8, colour: INK, sharp: 1 }); P.line((o.up ? [[-.36, .36], [-.1, .3], [.1, .2], [.24, .04], [.36, -.04]] : [[-.36, .1], [-.16, .16], [0, .13], [.18, .22], [.36, .24]]).map(p => [p[0] * w, p[1] * h + 2]), { cm: 1.3, colour: '#e0566a' }); } }); };
  G.report = (o = {}) => item((P, c) => { c.save(); c.translate(o.x || 0, o.y == null ? -9 : o.y); c.rotate((o.rot || 0) * D); if (o.thick !== 0) { rect(P, -11.4, -14.4, 24, 31, '#e6dcf5'); } sheet(P, 24, 31, o); c.restore(); }, { hand: 'clip' });
  G.paper = (o = {}) => item((P, c) => { c.save(); c.translate(o.x || 0, o.y == null ? -8 : o.y); c.rotate((o.rot || 0) * D); sheet(P, o.w || 22, o.h || 29, o); c.restore(); }, { hand: 'clip' });
  G.folder = (o = {}) => item((P, c) => { const C = tones(o.colour || '#5b8fd6'); c.save(); c.translate(o.x == null ? -4 : o.x, o.y == null ? -5 : o.y); c.rotate((o.rot == null ? -12 : o.rot) * D); rect(P, -10.6, -14.6, 22, 30, '#fffaf0'); rect(P, -12, -14, 23, 30, C.base, { inside: () => { P.glow(10, 14, 20, 20, C.dark, .8); P.line([[-9.6, -13], [-9.6, 15]], { cm: .8, colour: C.dark }); P.line([[-6.6, -11], [-6.6, 6]], { cm: 1.2, colour: C.light, alpha: .8 }); } }); rect(P, -5, -8, 12, 7, '#fffaf0', { w: .7 }); P.line([[-3, -5.6], [5, -5.6]], { cm: .8, colour: '#6b6394' }); P.line([[-3, -3.4], [2.6, -3.4]], { cm: .8, colour: '#6b6394' }); c.restore(); });
  G.laser = (o = {}) => ({ rot: 'hand', hand: 'grip', draw: item((P, c) => { c.save(); c.translate(-1.6, -5); rect(P, -1.7, -14, 3.4, 20, '#3c3a66', { inside: () => P.line([[-.6, -13], [-.6, 4]], { cm: .8, colour: '#8d86c4' }) }); rect(P, -1.3, -16.4, 2.6, 2.4, '#e8e2f6', { w: .8 }); if (o.on !== false) P.glow(0, -17.4, 4, 4, '#ff3b4e', .8); P.dot(0, -16.8, 1.1, .8, '#ff3b4e'); P.dot(.1, -9.6, .8, .8, '#ff5a6a'); c.restore(); }) });
  G.phone = (o = {}) => item((P, c) => { c.save(); c.translate(o.x == null ? -4 : o.x, -3); c.rotate(8 * D); P.shape(() => c.roundRect(-4.4, -9, 8.8, 18, 1.8), '#2c2950', { inside: () => P.line([[-2.4, -6], [-2.4, 2]], { cm: 1, colour: '#6d66a8' }) }); c.restore(); }, { hand: 'grip' });
  PU.team = ['omar', 'lise', 'hugo', 'mei', 'bruno', 'vera']; PU.shareholders = ['sh1', 'sh2', 'sh3'];
})(typeof window === 'undefined' ? globalThis : window);
