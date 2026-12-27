/* cat.js - THE CAT. A small body of real masses (spine, legs, tail, head as solids in cm), turned and tipped like a puppet, drawn with the clean pen of 00_soft.js.
   TOON.actor('cat', state) -> {draw(K), bounds, points}. Units cm, y down on the picture, origin = floor under the middle of the cat. Pure function of the state. */
(function (g) {
  const T = g.TOON, { clamp, lerp } = T, PI = Math.PI, D = PI / 180, Z = () => T.soft, sm = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
  const C = { base: '#575268', light: '#7d7893', top: '#6b6680', shade: '#35304a', deep: '#292342', white: '#fcfaff', wshade: '#cbbfec', wmid: '#e9e3fa', eye: '#f7ab2c', eyeD: '#d9701f', eyeL: '#ffdc6b', nose: '#d9899f', ear: '#c78aa8', tie: '#96224c', tieD: '#5f1139', tieL: '#c2476f', claw: '#f3ead8' };

  /* ---------- turning things: quaternions [w,x,y,z] */
  const qx = a => [Math.cos(a * D / 2), Math.sin(a * D / 2), 0, 0], qy = a => [Math.cos(a * D / 2), 0, Math.sin(a * D / 2), 0], qz = a => [Math.cos(a * D / 2), 0, 0, Math.sin(a * D / 2)];
  const qm = (a, b) => [a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3], a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2], a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1], a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0]];
  const qr = (q, v) => { const [w, x, y, z] = q, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]); return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx]; };
  const slerp = (a, b, k) => { let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]; if (d < 0) { b = b.map(x => -x); d = -d; } if (d > .9995) { const r = a.map((x, i) => lerp(x, b[i], k)), l = Math.hypot(...r); return r.map(x => x / l); } const t = Math.acos(d), s = Math.sin(t), p = Math.sin((1 - k) * t) / s, q = Math.sin(k * t) / s; return a.map((x, i) => x * p + b[i] * q); };
  const add3 = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], mix3 = (a, b, k) => a.map((x, i) => lerp(x, b[i], k));
  const mixv = (a, b, k) => typeof a === 'number' ? a + (b - a) * k : Array.isArray(a) ? a.map((x, i) => mixv(x, b[i], k)) : Object.fromEntries(Object.keys(a).map(n => [n, mixv(a[n], b[n], k)]));

  /* ---------- poses in the cat's own space: x = its side (+ = screen right when it faces us), y up, z forward. [x,y,z,r]
     sp = spine (rump, pelvis, belly, ribs, chest, neck) · fL fR = front legs {j: shoulder elbow wrist paw, d: [yaw, pitch] of the paw} · hL hR = hind legs {j: hip knee hock paw, d}
     ta = tail (6) · hd = head · hq = head turn [yaw, pitch, roll] on the body · b = body [pitch, roll, lift] · sc = shoulder blades (height, radius) */
  const legs = (F, H, fd = [0, 0], hd = [0, 0]) => ({ fL: { j: F.map(p => [-p[0], p[1], p[2], p[3]]), d: [-fd[0], fd[1]] }, fR: { j: F.map(p => p.slice()), d: fd.slice() }, hL: { j: H.map(p => [-p[0], p[1], p[2], p[3]]), d: [-hd[0], hd[1]] }, hR: { j: H.map(p => p.slice()), d: hd.slice() } });
  const TR = [3.1, 3.0, 2.8, 2.6, 2.35, 1.9], tail = (...p) => p.map((q, i) => [...q, TR[i]]);
  // the two legs of a pair do not stand in one line
  const stagger = (p, [f, h]) => { p.fL.j.slice(1).forEach(q => { q[2] += f; }); p.hL.j.slice(1).forEach(q => { q[2] += h; }); return p; };
  const swing = (d, step, off, st) => { const L = step / st; let q = ((d / L + off) % 1 + 1) % 1; if (q < st) return { z: step / 2 - q * L, up: 0, q: q / st, on: 1 }; const u = (q - st) / (1 - st), e = u * u * (3 - 2 * u); return { z: lerp(-step / 2, step / 2, e), up: Math.sin(PI * Math.pow(u, .85)), q: u, on: 0 }; };
  // knee or elbow between a and c in the plane of the body; s = +1 bends back (elbow), -1 forward (knee)
  const joint = (a, c, l1, l2, s) => { const vy = c[1] - a[1], vz = c[2] - a[2], d = clamp(Math.hypot(vy, vz), Math.abs(l1 - l2) + .3, l1 + l2 - .05), q = Math.hypot(vy, vz) || 1, uy = vy / q, uz = vz / q, k = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - k * k)); return [(a[0] + c[0]) / 2, a[1] + uy * k - uz * h * s, a[2] + uz * k + uy * h * s]; };
  const S1 = x => Math.sin(x * 2 * PI);
  const P = {
    sit: () => ({
      sp: [[0, 8.5, -14, 8], [0, 13, -9.5, 12.6], [0, 17.4, -3, 13.4], [0, 25.6, 3, 11.6], [0, 33, 6, 9.6], [0, 38.6, 6.8, 7.9]], sc: [30, .1], b: [0, 0, 0], hd: [0, 46, 10], hq: [0, 0, 0],
      ...legs([[6.6, 27.5, 9, 5.6], [7, 17, 11, 4.6], [5.4, 7.4, 14, 3.5], [4.8, 2.7, 16, 3]], [[7.5, 13, -8, 9.8], [11.8, 10.6, 0, 7.2], [10.6, 3.2, -8, 3], [12.4, 2.5, 7.6, 2.9]], [3, 0], [14, 0]),
      ta: tail([0, 3.6, -18], [9, 3.2, -22], [18.6, 3, -16.5], [22, 3, -4], [19, 3, 8], [12, 3.2, 15]),
    }),
    loaf: () => ({
      sp: [[0, 11, -17, 9], [0, 13, -11.5, 12], [0, 13.8, -1, 13.6], [0, 14, 9, 12.3], [0, 16, 15, 10], [0, 22, 18, 8]], sc: [22, .1], b: [0, 0, 0], hd: [0, 29.6, 21], hq: [0, 0, 0],
      tuck: 1, ...legs([[6.4, 13, 12, 6.6], [8, 6.6, 14.5, 5.4], [5.4, 4.4, 20, 4.2], [2.6, 4, 21, 3.9]], [[8, 11, -9, 10], [12, 7.6, .5, 6.8], [10, 3, -7, 3], [11.4, 2.4, 3.5, 2.8]], [-40, 0], [10, 0]),
      ta: tail([0, 5.5, -25], [8.5, 3.2, -26], [16, 3, -19], [18.6, 3, -8], [18.4, 3, 2], [15.5, 3.2, 10]),
    }),
    stand: () => stagger({
      sp: [[0, 28, -22, 6.8], [0, 27.2, -16, 9.6], [0, 23.4, -2.5, 12.2], [0, 24.6, 9.5, 11], [0, 27.6, 17, 9], [0, 32.8, 23, 7.3]], sc: [33, 3.6], b: [0, 0, 0], hd: [0, 38.2, 29.6], hq: [0, 0, 0],
      ...legs([[4.8, 26, 14.5, 6.4], [5.2, 16.4, 12, 4.4], [4.6, 7.6, 14.6, 3.2], [4.5, 2.7, 15.6, 2.9]], [[5.2, 24, -15.5, 8.4], [6.2, 15.4, -9.6, 5.8], [5.4, 8.4, -20.4, 3], [5.2, 2.6, -16.6, 2.8]]),
      ta: tail([0, 30, -26], [0, 28.6, -33], [0, 23.4, -39], [0, 18.5, -45], [0, 17.8, -51.5], [0, 21, -56.5]),
    }, [2.4, -3]),
    walk(o) {
      const p = P.stand(), d = o.dist || 0, step = 17, st = .64, L = step / st, u = d / L; p.sp.forEach((s, i) => { s[1] += .55 * S1(u * 2 + i * .07); s[0] += .9 * S1(u + (i > 2 ? .5 : 0)) * (i === 2 ? .3 : 1); });
      p.hd[1] += .45 * S1(u * 2 + .3); p.hd[0] += .3 * S1(u); p.sc = [32, 3.4];
      for (const [n, off, front] of [['hL', 0, 0], ['fL', .25, 1], ['hR', .5, 0], ['fR', .75, 1]]) {
        const s = swing(d, step, off, st), l = p[n], j = l.j; if (front) j[0][1] += .5 * S1(u + off);
        const pz = (front ? 15.6 : -17) + s.z, py = 2.7 + s.up * (front ? 4.6 : 3.6); j[3][1] = py; j[3][2] = pz; const toe = s.on ? sm(.78, 1, s.q) : 0;
        if (front) { const fl = s.on ? -.6 + 2.2 * toe : -1 + 3.4 * Math.sin(PI * Math.min(1, s.q * 1.15)); j[2] = [j[2][0], py + 5 - Math.abs(fl) * .25, pz + fl - .8, j[2][3]]; j[0][2] += s.z * .12; const e = joint(j[0], j[2], 11.2, 10.4, 1); j[1][1] = e[1]; j[1][2] = e[2]; l.d[1] = s.on ? -14 * toe : -48 * Math.sin(PI * Math.min(1, s.q * 1.25)); (p.scY = p.scY || {})[n] = s.on ? 1.6 * Math.sin(PI * s.q) : -.9 * Math.sin(PI * s.q); (p.scZ = p.scZ || {})[n] = s.z * .22; }
        else { const h = toe * 3.4 + (s.on ? 0 : 3 * Math.sin(PI * s.q)); j[2] = [j[2][0], py + 5.9 + h * .3, pz - 3.8 + h * .7, j[2][3]]; j[0][2] += s.z * .06; const e = joint(j[0], j[2], 10.4, 10.8, -1); j[1][1] = e[1]; j[1][2] = e[2]; l.d[1] = s.on ? -18 * toe : -34 * Math.sin(PI * Math.min(1, s.q * 1.3)); }
      }
      return p;
    },
    trot(o) {
      const p = P.stand(), d = o.dist || 0, step = 25, st = .46, L = step / st, u = d / L, up = 1.3 * Math.abs(S1(u + .12)); p.sp.forEach((s, i) => { s[1] += up + .5 * S1(u * 2 + i * .06); }); p.hd[1] += up * .6 + 1.6; p.hd[2] += .8; p.sp[5][1] += 1;
      for (const [n, off, front] of [['hL', 0, 0], ['fR', 0, 1], ['hR', .5, 0], ['fL', .5, 1]]) {
        const s = swing(d, step, off, st), l = p[n], j = l.j; j[0][1] += up; const pz = (front ? 15.8 : -17) + s.z, py = 2.7 + s.up * (front ? 7 : 5.6); j[3][1] = py; j[3][2] = pz; const toe = s.on ? sm(.7, 1, s.q) : 0;
        if (front) { const fl = s.on ? -.6 + 2.6 * toe : 4.2 * Math.sin(PI * Math.min(1, s.q * 1.1)); j[2] = [j[2][0], py + 4.8, pz + fl - .8, j[2][3]]; const e = joint(j[0], j[2], 11.2, 10.4, 1); j[1][1] = e[1]; j[1][2] = e[2]; l.d[1] = s.on ? -16 * toe : -58 * Math.sin(PI * Math.min(1, s.q * 1.25)); (p.scY = p.scY || {})[n] = s.on ? 1.4 * Math.sin(PI * s.q) : -.8 * Math.sin(PI * s.q); (p.scZ = p.scZ || {})[n] = s.z * .18; }
        else { const h = toe * 4 + (s.on ? 0 : 3 * Math.sin(PI * s.q)); j[2] = [j[2][0], py + 5.8 + h * .3, pz - 3.8 + h * .7, j[2][3]]; const e = joint(j[0], j[2], 10.4, 10.8, -1); j[1][1] = e[1]; j[1][2] = e[2]; l.d[1] = s.on ? -24 * toe : -42 * Math.sin(PI * Math.min(1, s.q * 1.3)); }
      }
      p.ta = tail([0, 32 + up, -25.5], [0, 39 + up, -30], [0, 47 + up, -31.5], [.5 * S1(u), 55 + up, -31], [1.2 * S1(u - .1), 61.5 + up, -33], [1.8 * S1(u - .2), 64 + up, -38]); return p;
    },
    crouch(o) {
      const w = (o.wiggle || 0) * S1((o.t || 0) * 2.6), a = (o.wiggle || 0) * S1((o.t || 0) * 2.6 + .25), p = {
        sp: [[2.4 * w, 20, -20, 7], [2.6 * w, 20.4, -14.5, 9.8], [1 * w, 15.6, -2.5, 11], [0, 13.6, 9, 9.8], [0, 13.4, 16.5, 8.2], [0, 15.6, 22, 7]], sc: [21.5, 4], b: [0, 0, 0], hd: [0, 19.4, 28.6], hq: [0, 4, 0],
        ...legs([[6.4, 14, 13, 6], [8.6, 8.4, 5.6, 4.3], [6.4, 3.6, 14.5, 3.1], [5.4, 2.6, 19.5, 2.9]], [[6.8, 17.4, -14, 9], [9, 9.6, -5.6, 6.2], [7.4, 4.6, -18.6, 3], [6.8, 2.6, -13, 2.8]], [4, 0], [8, 0]),
        ta: tail([2 * w, 18, -26], [2.4 * w, 10.6, -32], [1, 5, -38.5], [2, 3, -45.5], [3, 2.8, -52], [4, 3, -58]),
      }; for (const [n, s] of [['hL', 1], ['hR', -1]]) { const up = Math.max(0, s * a) * 1.5; p[n].j[3][1] += up; p[n].j[2][1] += up; p[n].j[1][1] += up * .6; p[n].j[1][0] += w * 1.6; p[n].j[0][0] += w * 2.4; } return p;
    },
    // k 0 push off (hind legs on the floor), .5 in the air, 1 front paws touch down
    leap(o) {
      const k = clamp(o.k == null ? .5 : o.k), fly = {
        sp: [[0, 26, -27, 6.4], [0, 26.6, -21, 8.4], [0, 25.4, -6, 10], [0, 26.6, 8, 9.8], [0, 28, 18, 8.2], [0, 30.6, 25, 6.8]], sc: [31, 3], b: [0, 0, 0], hd: [0, 34, 32.6], hq: [0, -4, 0],
        ...legs([[4.9, 26, 17, 6], [5.2, 20.5, 27, 4.3], [4.8, 21.6, 38, 3.2], [4.6, 22.6, 46, 2.9]], [[5, 25, -22, 7.8], [5.8, 20, -30, 5.2], [5.2, 16.4, -40.5, 2.9], [5, 13.6, -46.5, 2.8]], [0, 16], [0, -120]),
        ta: tail([0, 28, -32], [0, 30, -39], [0, 31, -46], [0, 30, -53], [0, 31, -59.5], [0, 34, -65]),
      }, off = {
        sp: [[0, 20, -20, 6.6], [0, 22.4, -15, 8.9], [0, 27, -2, 10.4], [0, 34, 10, 10], [0, 39.6, 17.6, 8.4], [0, 45, 22.6, 7]], sc: [43, 3], b: [0, 0, 0], hd: [0, 51, 28.6], hq: [0, 14, 0],
        ...legs([[4.9, 36, 17, 6], [5.4, 32, 26, 4.3], [4.8, 37, 32.5, 3.1], [4.6, 41, 35.5, 2.9]], [[5.2, 20, -16, 8.2], [6, 12.6, -17, 5.4], [5.4, 8.6, -27, 2.9], [5.2, 2.8, -26.5, 2.8]], [0, 40], [0, -20]),
        ta: tail([0, 18.6, -26], [0, 13, -32], [0, 10.6, -39], [0, 12, -46], [0, 15, -51.5], [0, 20, -55]),
      }, land = {
        sp: [[0, 35, -20, 6.6], [0, 33, -15, 8.9], [0, 26.6, -3, 10.8], [0, 21.4, 8, 10.2], [0, 20, 15.6, 8.6], [0, 23, 21.6, 7.1]], sc: [28, 4], b: [0, 0, 0], hd: [0, 28, 28.6], hq: [0, 0, 0],
        ...legs([[5, 20, 14.6, 6.2], [6.2, 12.6, 9, 4.4], [5, 6.4, 16, 3.2], [4.8, 2.7, 18.4, 2.9]], [[5.4, 30, -15, 8.4], [6.4, 23.4, -7.4, 5.8], [5.6, 16, -15, 3], [5.4, 10.6, -11, 2.8]], [0, 0], [0, -50]),
        ta: tail([0, 38, -25], [0, 42, -31], [0, 43, -38], [0, 41, -45], [0, 41, -51], [0, 44, -56]),
      }; return k < .45 ? mixv(off, fly, sm(0, .45, k)) : mixv(fly, land, sm(.55, 1, k));
    },
    // up a paper board, back to us (view 180). climb.dist cm; origin at the hind paws
    hang(o) {
      const d = o.dist || 0, L = 30, st = .62, step = L * st, u = d / L, p = {
        sp: [[0, 9, -1, 7.2], [0, 14, -2, 10], [0, 25, -3, 11.2], [0, 36, -2.4, 10.4], [0, 44, -1.4, 8.8], [0, 49.6, -1, 7.4]], sc: [44, .1], b: [0, 0, 0], hd: [0, 56.4, -1], hq: [0, 26, 0],
        open: 1, ...legs([[6.4, 43, 0, 6.2], [14, 47, 2, 4.4], [16.4, 57, 4.6, 3.3], [15.6, 64.5, 5.4, 2.9]], [[7, 14.5, 1, 9], [14.4, 18, 3, 5.8], [13, 9.6, 3, 3], [13.6, 4.6, 5.6, 2.8]], [0, 84], [0, 78]),
        ta: tail([0, 5, -7], [.6, -1.5, -9.6], [1.4, -9, -10.4], [1.2, -17, -10], [-.6, -24, -10.6], [-4, -29, -11]),
      }; if (o.dist == null) return p;
      for (const [n, off, fr] of [['hL', 0, 0], ['fR', .06, 1], ['hR', .5, 0], ['fL', .56, 1]]) { const s = swing(d, step, off, st), l = p[n].j, y = s.z, out = s.on ? 0 : -2.2 * Math.sin(PI * s.q); l[3][1] += y * .9; l[3][2] += out; l[2][1] += y * .78; l[2][2] += out; l[1][1] += y * .4; }
      p.sp.forEach((s, i) => { s[0] += 1.7 * S1(u + .1) * (i < 3 ? -1 : 1); }); p.hd[0] += 1.2 * S1(u + .1); return p;
    },
    // lies in the sun. roll 0 = legs to us, .5 = on its back, 1 = back to us (seen with view 90)
    sleep(o) {
      const k = clamp(o.roll || 0), a = lerp(-96, -264, k), up = Math.sin(PI * k), p = {
        sp: [[0, 1, -20, 7.4], [0, 1, -14.5, 10], [0, -.6, -2.5, 11.8], [0, .6, 9, 10.6], [0, 2, 16.6, 8.8], [0, 2.2, 22, 7.4]], open: .6, sc: [6, .1], b: [0, a, 11.4], hd: [0, 1.4, 29.4], hq: [0, lerp(-46, -30, up), 0],
        ...legs([[5, -2, 15, 6.2], [5.2, -11.4, 18, 4.3], [4.8, -17, 25, 3.1], [4.6, -20, 29, 2.9]], [[5.2, -2.4, -14, 9], [5.8, -11, -5, 5.8], [5.4, -18.6, -13.4, 3], [5.2, -22, -8, 2.8]], [0, -30], [0, -46]),
        ta: tail([0, 0, -26], [0, -3, -32], [0, -9, -37], [0, -15.5, -38.5], [0, -21.5, -36], [0, -26, -31.5]),
      }; const bend = up; for (const n of ['fL', 'fR', 'hL', 'hR']) { const f = n[0] === 'f', s = n[1] === 'L' ? -1 : 1, j = p[n].j, q = s < 0 ? (1 - k) * (1 - k) : -k * k; j[1][0] += q * 2.6; j[2][0] += q * 6; j[3][0] += q * 7.4; j[3][2] += Math.abs(q) * (f ? 2 : 3.4); j[2][2] += Math.abs(q) * (f ? 1.4 : 2.6); if (f) { j[1] = mixv(j[1], [6.6 * s, -9.6, 19.5, 4.3], bend); j[2] = mixv(j[2], [6 * s, -14.6, 14.6, 3.1], bend); j[3] = mixv(j[3], [5.4 * s, -13, 10, 2.9], bend); } else { j[1] = mixv(j[1], [9 * s, -10, -7.4, 5.8], bend); j[2] = mixv(j[2], [8.4 * s, -16.4, -15.6, 3], bend); j[3] = mixv(j[3], [8 * s, -20, -11, 2.8], bend); } } return p;
    },
  };
  P.chair = o => P.sit(o);
  // one front paw goes to a point of the picture; the rest is the sitting cat. o.to = [x, y] cm (up = negative), o.k, o.side
  P.reach = o => P.sit(o); P.lick = o => P.sit(o);

  const poseOf = (name, o) => { const f = P[name]; if (!f) { (T.notes = T.notes || []).push('cat: no pose "' + name + '"'); return P.sit(o); } return f(o); };
  function vecOf(st) {                                                     // state -> joints, several poses mixed
    const o = { t: st.t || 0, k: st.k, roll: st.roll, wiggle: st.wiggle, dist: st.walk == null ? (st.climb == null ? null : (st.climb.dist == null ? st.climb : st.climb.dist)) : (st.walk.dist == null ? st.walk : st.walk.dist) };
    let L = st.mix ? Object.entries(st.mix).filter(e => e[1] > 1e-4) : [[st.pose || 'sit', 1]]; if (!L.length) L = [['sit', 1]]; let v = null, w = 0;
    for (const [n, k] of L) { const p = poseOf(n, { ...o, ...(st.opt && st.opt[n]) }); p.scY = { fL: 0, fR: 0, ...p.scY }; p.scZ = { fL: 0, fR: 0, ...p.scZ }; p.tuck = p.tuck || 0; p.open = p.open || 0; p.fly = n === 'leap' ? 1 : 0; if (n === 'chair') p.b[2] += st.seat == null ? 45 : st.seat; w += k; v = v ? mixv(v, p, k / w) : p; }
    return v;
  }

  /* ---------- the cat */
  T.catVec = vecOf;
  const cat = T.catState = function (st) {
    st = st || {}; const t = st.t || 0, V = vecOf(st), tailV = st.late ? vecOf({ ...st, ...st.late, late: null }) : V, view = st.view || 0, tilt = st.tilt == null ? 7 : st.tilt, br = Math.sin(t * 1.75) * (st.breath == null ? 1 : st.breath);
    V.ta = mixv(V.ta, tailV.ta, .85); V.sp[2] = mixv(V.sp[2], tailV.sp[2], .45);
    const mixOf = n => st.mix ? (st.mix[n] || 0) / Object.values(st.mix).reduce((a, b) => a + b, 0) : +((st.pose || 'sit') === n), asleep = mixOf('sleep'), rk = st.reach ? (st.reach.k == null ? 1 : st.reach.k) : 0, lk = st.lick != null ? st.lick : (st.pose === 'lick' ? (st.k == null ? .5 : st.k) : 0), lickK = lk > 0 && lk < 1 ? sm(0, .28, lk) * (1 - sm(.74, 1, lk)) : 0;
    // breath and small life
    V.sp[2][3] += .28 * br; V.sp[3][3] += .16 * Math.sin(t * 1.75 - .5) * (st.breath == null ? 1 : st.breath); V.hd[1] += .22 * br * (1 - asleep);
    const cam = qx(tilt), Qv = qm(cam, qy(view)), Qb = qm(qx(-(V.b[0] + (st.rot || 0))), qz(V.b[1])), Q = qm(Qv, Qb), piv = [0, st.rot ? 26 : 0, 0], lift = V.b[2];
    const pj = p => { const a = qr(Q, [p[0] - piv[0], p[1] - piv[1], p[2] - piv[2]]), b = qr(Qv, [piv[0], piv[1] + lift, piv[2]]); return [a[0] + b[0], -(a[1] + b[1]), p[3], a[2] + b[2]]; }, dir = v => qr(Q, v), unp = (x, y, z) => { const b = qr(Qv, [0, lift, 0]), v = [x - b[0], -y - b[1], z]; const q = [Q[0], -Q[1], -Q[2], -Q[3]]; return qr(q, v); };
    const J = { sp: V.sp.map(pj) }, bodyD = J.sp.slice(1, 5).reduce((a, p) => a + p[3], 0) / 4;
    // a paw that goes somewhere
    const goPaw = (n, to, k, z, pitch) => { const l = V[n], s = l.j[0]; let P1 = Array.isArray(to) && to.length === 2 ? unp(to[0], to[1], z) : to; const d = [P1[0] - s[0], P1[1] - s[1], P1[2] - s[2]], len = Math.hypot(...d), max = 29; if (len > max) P1 = add3(s, d, max / len); const el = add3(mix3(s.slice(0, 3), P1, .45), [n === 'fL' ? -3.4 : 3.4, -5.4 * clamp(1.25 - len / max, .1, 1), -1.5]), wr = add3(mix3(el, P1, .72), [0, 1.2, 0]); l.j[1] = mixv(l.j[1], [...el, 4.4], k); l.j[2] = mixv(l.j[2], [...wr, 3.4], k); const p = [...P1, 3]; p[1] += Math.sin(PI * k) * (st.reach && st.reach.arc != null ? st.reach.arc : 3); l.j[3] = mixv(l.j[3], p, k); l.d = mixv(l.d, [Math.atan2(d[0], Math.max(6, d[2])) / D * .6, pitch], k); l.raised = k; };
    if (rk > 0) { const r = st.reach; goPaw(r.side === 'L' ? 'fL' : 'fR', r.to || [22, -20], sm(0, 1, rk), r.z == null ? 20 : r.z, r.pitch == null ? -8 : r.pitch); }
    if (lickK > 0) { const q = Math.sin(PI * clamp((lk - .28) / .46)); goPaw('fR', [2.4, V.hd[1] - 8.6 + q * 1.6, V.hd[2] + 12.6], lickK, 0, 62); V.hd[1] += (-2.4 + 2.2 * q) * lickK; V.hd[2] += .8 * lickK; }
    // ---- the head: where it looks
    const L0 = st.look || [0, 0], hq = V.hq, nod = lickK ? [8 * lickK, (-20 + 16 * Math.sin(PI * clamp((lk - .28) / .46))) * lickK] : [0, 0]; let QH = qm(Q, qm(qm(qy(hq[0] + L0[0] + nod[0]), qx(-(hq[1] + L0[1] + nod[1]))), qz(hq[2] + (st.headRoll || 0))));
    if (st.aim) { const a = st.aim; QH = slerp(QH, qm(qm(qy(a[0]), qx(-a[1])), qz(a[2] || 0)), st.aimK == null ? 1 : st.aimK); }
    const hc3 = V.hd, H0 = pj([...hc3, 1]), hp = (x, y, z) => { const v = qr(QH, [x, y, z]); return [H0[0] + v[0], H0[1] - v[1], v[2]]; }, fw = qr(QH, [0, 0, 1]);
    const legList = ['fL', 'fR', 'hL', 'hR'].map(n => { const l = V[n], j = l.j.map(pj); return { n, j, d: l.d, raised: l.raised || 0, front: n[0] === 'f', depth: j[3][3] * .5 + j[1][3] * .5 - bodyD, j3: l.j }; });
    const xs = [], ys = []; for (const p of [...J.sp, ...V.ta.map(pj), ...legList.flatMap(l => l.j)]) { xs.push(p[0] - p[2] - 5, p[0] + p[2] + 5); ys.push(p[1] - p[2] - 5, p[1] + p[2] + 5); } xs.push(H0[0] - 27, H0[0] + 27); ys.push(H0[1] - 24, H0[1] + 20);
    const mouth = hp(0, -5.6, 11.4), pts = { head: [H0[0], H0[1]], headR: 11.5, mouth: [mouth[0], mouth[1]], eyeL: hp(-5.2, .6, 8.4).slice(0, 2), eyeR: hp(5.2, .6, 8.4).slice(0, 2), pawL: legList[0].j[3].slice(0, 2), pawR: legList[1].j[3].slice(0, 2), rump: J.sp[0].slice(0, 2), feet: legList.map(l => [l.j[3][0], l.j[3][1] + 2.7, l.j3[3][1] < 3.4 && !V.b[2]]), chest: J.sp[4].slice(0, 2), tail: pj(V.ta[5]).slice(0, 2) };
    pts.handL = pts.pawL; pts.handR = pts.pawR;
    return { points: pts, bounds: [Math.min(...xs) - 3, Math.min(...ys) - 3, Math.max(...xs) + 3, Math.max(...ys) + 3], draw(K) { paint(K, { st, t, V, J, Q, QH, H0, hp, fw, pj, dir, legList, bodyD, asleep, lickK, lk, bounds: this.bounds, view }); } };
  };

  /* ---------- painting */
  function paint(K, a) {
    const s = Z(), { st, t, V, J, Q, H0, hp, fw, pj, dir, legList, bodyD, asleep } = a, c = K.ctx, lw = s.lw(K), sp = J.sp, y0 = Math.min(...sp.map(p => p[1] - p[2]), H0[1] - 8), y1 = Math.max(...sp.map(p => p[1] + p[2]), ...legList.map(l => l.j[3][1])), x0 = Math.min(...sp.map(p => p[0] - p[2])), x1 = Math.max(...sp.map(p => p[0] + p[2]));
    // one light over the whole body: all furry parts share it, so that no seam shows where they join
    const fur = s.lin(K, x0 * .6 + x1 * .4 - 8, y0, x0 * .4 + x1 * .6 + 8, y1, [[0, C.top], [.38, C.base], [.78, '#4a4560'], [1, '#423d58']]), farFur = s.lin(K, 0, y0, 0, y1, [[0, '#3d3853'], [1, '#312c47']]);
    const tb = (l, o) => s.tube(l.map(p => [p[0], p[1], p[2]]), o), body = tb(sp);
    const fat = (tube, w0, u0, u1) => s.tube(tube.S.map((p, i) => [p[0], p[1], Math.max(.01, p[2] + lw * w0 * (u1 == null ? 1 : sm(u0, u1, i / (tube.S.length - 1))))]), { dense: true });
    const ink = shapes => s.ink(K, shapes, 1);
    // soft light on the upper left edge and shade on the lower right edge of a tube
    const lit = (tube, o = {}) => { const u0 = o.u0 || 0, u1 = o.u1 == null ? 1 : o.u1, M = 30, lx = -.5, ly = -.86; for (const side of ['L', 'R']) { const E = tube.edge(side, u0, u1, o.in || .3), F = tube.edge(side, u0, u1, 0), run = { l: [], d: [] }; for (let i = 0; i < E.length; i++) { const nx = F[i][0] - E[i][0], ny = F[i][1] - E[i][1], q = Math.hypot(nx, ny) || 1, k = (nx * lx + ny * ly) / q; if (k > .3) run.l.push(E[i]); if (k < -.2) run.d.push(F[i]); } void M; const r = tube.at((u0 + u1) / 2)[2]; if (run.l.length > 4 && o.light !== 0) s.strip(K, run.l, r * (o.lw || .62), o.lc || C.light, o.light || .5, { fade: .3 }); if (run.d.length > 4 && o.dark !== 0) s.strip(K, run.d, r * (o.dw || 1.15), o.dc || C.shade, o.dark || .6, { fade: .22 }); } };

    /* paws: a pad and four fat toes */
    const paw = l => {
      const p3 = l.j3[3], q = qm(Q, qm(qy(l.d[0]), qx(-l.d[1]))), k = l.front ? 1.1 : 1.04, o = pj(p3), at = (x, y, z) => { const v = qr(q, [x * k, y * k, z * k]); return [o[0] + v[0], o[1] - v[1], v[2]]; }, toe = [-2.5, -.88, .88, 2.5].map((x, i) => { const m = i === 1 || i === 2, v = at(x, -.75, m ? 2.55 : 1.55); return [v[0], v[1], (m ? 1.72 : 1.6) * k, v[2]]; });
      const pads = [[...at(0, 0, 0).slice(0, 2), 2.75 * k], [...at(-1, -.2, .9).slice(0, 2), 2.3 * k], [...at(1, -.2, .9).slice(0, 2), 2.3 * k], ...toe]; return { at, toe, pads, up: qr(q, [0, .62, .78])[2], under: qr(q, [0, -1, 0])[2], path: s.path(pads.map(p => s.ell(p[0], p[1], p[2]))), fwd: qr(q, [0, 0, 1]) };
    };
    const claws = (l, pw) => { const k = clamp(st.claws || 0); if (k < .03) return; for (let i = 0; i < 4; i++) { const m = i === 1 || i === 2, x = [-2.5, -.88, .88, 2.5][i], a0 = pw.at(x - .36, -.5, (m ? 3.4 : 2.4)), b0 = pw.at(x + .36, -.5, (m ? 3.4 : 2.4)), md = pw.at(x, -.2, (m ? 4.4 : 3.4) + k * .9), e = pw.at(x, -1.5, (m ? 4.6 : 3.6) + 1.9 * k), P2 = new Path2D(); P2.moveTo(a0[0], a0[1]); P2.quadraticCurveTo(md[0], md[1], e[0], e[1]); P2.quadraticCurveTo(md[0] * .6 + e[0] * .1 + b0[0] * .3, md[1] * .6 + e[1] * .1 + b0[1] * .3, b0[0], b0[1]); P2.closePath(); s.ink(K, P2, .5); s.fill(K, P2, C.claw); } };

    /* a leg = its tubes, white from the wrist down. near = grows out of the body without a line at its root */
    const legOf = l => {
      const pw = paw(l), j = l.j, T1 = l.front ? [tb(j)] : [tb([j[0], j[1]]), tb([j[1], j[2]]), tb([j[2], mid(j[2], j[3], .6), [j[3][0], j[3][1], j[3][2]]])]; const T0 = l.front && l.raised < .02 ? [T1[0].part(.2, 1)] : T1; return { l, pw, T1, T0, all: [...T0, ...(l.front && V.tuck > .5 ? [] : [pw.path])] };
    };
    const mid = (p, q, k) => [lerp(p[0], q[0], k), lerp(p[1], q[1], k), lerp(p[2], q[2], k)];
    const drawLeg = (L, near) => {
      const { l, pw, T1, T0 } = L, hide = l.front && V.tuck > .5, dk = near ? 0 : 1 - V.open, col = near || dk < .5 ? fur : farFur; if (!hide) claws(l, pw);
      if (near) { if (l.front) s.fill(K, [l.raised && T0 === T1 ? fat(T1[0], 1, .12, .42) : fat(T1[0].part(.44, 1), 1, 0, .3)], s.INK); else { s.fill(K, [fat(T1[1], 1, .1, .6), fat(T1[2], 1)], s.INK); } if (!hide) s.ink(K, pw.path); } else ink(L.all);
      if (near && l.front && T0 !== T1) { if (bibP) { c.save(); c.clip(bibP); s.fill(K, T0, col); c.restore(); } c.save(); c.globalAlpha *= .3; for (let i = 0; i < 8; i++) s.fill(K, T1[0].part(.2 + i * .028, 1), col); c.restore(); s.fill(K, T1[0].part(.44, 1), col); } else s.fill(K, T0, col);
      if (near && !l.front) {                                             // the big thigh: a long soft arc in front of the body
        const th = T1[0], k0 = l.j[1], r = k0[2], an = Math.atan2(l.j[1][1] - l.j[0][1], l.j[1][0] - l.j[0][0]); s.clip(K, T1, () => { s.spot(K, th.at(.35)[0] - r * .35, th.at(.35)[1] - r * .5, r * 1.5, C.light, .32); }); void an;
      } else if (near) s.clip(K, T0, () => lit(T1[0], { u0: .3, light: .36, dark: .5 }));
      else s.clip(K, T0, () => { for (const x of T1) lit(x, { light: 0, dark: .3 }); });
      if (hide) return;
      // sock
      const sockT = l.front ? T1[0].part(.7, 1) : T1[2].part(.34, 1), w0 = T.mix(C.white, '#8f86b8', .62 * dk), w1 = T.mix(C.wshade, '#6f6799', dk), bb = [l.j[3][0], l.j[3][1]], e = l.front ? T1[0].at(.7) : T1[2].at(.34), gx = bb[0] - e[0], gy = bb[1] - e[1], gl = Math.hypot(gx, gy) || 1;
      const WG = s.lin(K, bb[0] - 4, bb[1] - 6, bb[0] + 3.4, bb[1] + 4, [[0, w0], [.55, w0], [1, w1]]); s.fill(K, [sockT, pw.path], WG);
      s.clip(K, [sockT, pw.path], () => { s.spot(K, e[0] + gx * .1, e[1] + gy * .1, e[2] * 1.3, w1, .55); if (near) s.strip(K, l.front ? T1[0].edge('L', .7, 1, .08) : T1[2].edge('L', .3, 1, .1), 1.5, C.wshade, .4, { fade: .1 }); });
      // toes
      const vis = clamp(pw.up * 1.5 + .12); if (vis > .05) for (const x of [-1.7, 0, 1.7]) { const m = x === 0, p0 = pw.at(x, -1.25, m ? 4.1 : 3.4), p1 = pw.at(x * .98, .35, m ? 3.6 : 3), p2 = pw.at(x * .86, 1.5, m ? 2 : 1.6); s.pen(K, [p0, p1, p2], { w: .62 * Math.min(1, vis + .2), taper: 'end', end: .7, colour: near ? s.INK : '#2d1a63' }); }
      if (pw.under > .25) { const q = sm(.25, .7, pw.under); const pd = pw.at(0, -2.2, .2); s.spot(K, pd[0], pd[1], 2.1, C.nose, q, { flat: .8, hard: .82 }); for (const x of [-2.5, -.88, .88, 2.5]) { const tp = pw.at(x, -1.9, Math.abs(x) < 1 ? 2.9 : 1.9); s.spot(K, tp[0], tp[1], .85, C.nose, q, { hard: .8 }); } }
    };

    /* tail */
    const ta = V.ta.map((p, i) => p.slice()), tl = st.tail || {}, fk = tl.flick == null ? .15 : tl.flick, sw = tl.swing == null ? .5 : tl.swing, live = 1 - .55 * asleep, side = dir([1, 0, 0]), down = V.b[2] === 0 || asleep;
    for (let i = 1; i < 6; i++) { const u = i / 5, w = Math.pow(u, 1.6), fl = fk * Math.max(0, Math.sin(t * 5.2 - u * 1.3)) * Math.pow(Math.max(0, Math.sin(t * .93 + .6)), 3) * live, sl = sw * live * Math.sin(t * 1.15 - u * 1.9); ta[i][0] += (sl * 2 + fl * 3) * w; ta[i][1] += (Math.max(0, sl) * .6 + fl * 9 * Math.pow(u, 3)) * w; if (tl.swing > 1) ta[i][0] += tl.swing * 2.4 * w * Math.sin(t * 2.2 - u * 2.2); } void side; void down;
    const tp = ta.map(pj), tailT = s.tube(tp.map(p => [p[0], p[1], p[2]]), { fine: 9 }), n = tailT.S.length, h1 = tailT.part(0, .52), h2 = tailT.part(.5, 1), dA = (tp[0][3] + tp[1][3] + tp[2][3]) / 3 - bodyD, dB = (tp[3][3] + tp[4][3] + tp[5][3]) / 3 - bodyD; void n;
    const drawTail = (h, first, d) => { s.ink(K, first ? h : fat(h, .0, 0, 1)); if (first) { s.ink(K, h); } else s.fill(K, fat(h, 1, 0, .12), s.INK); s.fill(K, h, d < -8 ? T.mix(C.base, C.shade, .35) : T.mix(C.base, C.shade, .12)); s.clip(K, h, () => { lit(h, { light: .42, dark: .6 }); if (!first) { const e = tailT.at(1), b = tailT.at(.84); s.spot(K, e[0], e[1], e[2] * 2.1, C.white, 0); void b; } }); };

    /* body with its white bib */
    const legsL = legList.map(legOf), near = legsL.filter(L => L.l.depth > -1.2), far = legsL.filter(L => L.l.depth <= -1.2).sort((p, q) => p.l.depth - q.l.depth);
    const blades = ['fL', 'fR'].map(nm => { const sx = nm === 'fL' ? -3.6 : 3.6, b0 = sp3(V, 4), y = V.sc[0] + V.scY[nm], z = b0[2] - 2.6 + V.scZ[nm], r = V.sc[1]; const q = pj([sx + b0[0], y - r * .5, z, r]); return { q, near: q[3] - bodyD > -1 }; });
    const spine = u => { const f = clamp(u) * 5, k = Math.min(4, Math.floor(f)), v = f - k, p = i => V.sp[clamp(i, 0, 5)], A = p(k - 1), B = p(k), E = p(k + 1), F = p(k + 2); return [0, 1, 2, 3].map(m => .5 * (2 * B[m] + (E[m] - A[m]) * v + (2 * A[m] - 5 * B[m] + 4 * E[m] - F[m]) * v * v + (3 * B[m] - A[m] - 3 * E[m] + F[m]) * v * v * v)); };
    const bibOf = () => {                                                  // skin of the spine whose normal lies within an angle of "front / under"
      const P2 = new Path2D(), N = 34; let any = false; const cs = []; for (let i = 0; i <= N; i++) { const u = lerp(.24, 1, i / N), q = spine(u), qa = spine(Math.max(0, u - .03)), qb = spine(Math.min(1, u + .03)), tg = [0, qb[1] - qa[1], qb[2] - qa[2]], tl2 = Math.hypot(tg[1], tg[2]) || 1; cs.push({ q, n: [0, -tg[2] / tl2, tg[1] / tl2], h: lerp(26, 50, sm(.35, .85, u)) }); }
      let last = null; for (const { q, n: w, h } of cs) {               // the ring of the cap; its hidden arc is replaced by the edge of the ball on the side of the cap. Point k of a ring always means the same, so that the rings join to a skin
        const r = q[3], ca = Math.cos(h * D), sa = Math.sin(h * D), u2 = [0, w[2], -w[1]], o = pj(q), M = 24, R = []; for (let i = 0; i < M; i++) { const b = i / M * 2 * PI, v = [Math.cos(b) * sa * r, r * (w[1] * ca + u2[1] * Math.sin(b) * sa), r * (w[2] * ca + u2[2] * Math.sin(b) * sa)], d = dir(v); R.push([d[0], -d[1], d[2]]); }
        const hid = R.filter(p => p[2] < 0).length; if (hid === M || Math.max(...R.map(p => p[2])) < .12 * r) { last = null; continue; } any = true;
        if (hid) {
          let i0 = 0; while (!(R[i0][2] >= 0 && R[(i0 + M - 1) % M][2] < 0)) i0++; const cross = (p, q2) => { const k = p[2] / (p[2] - q2[2]); return Math.atan2(lerp(p[1], q2[1], k), lerp(p[0], q2[0], k)); }, m = M - hid;
          const e0 = cross(R[i0], R[(i0 + M - 1) % M]), e1 = cross(R[(i0 + m - 1) % M], R[(i0 + m) % M]), ax = dir(w), am = Math.atan2(-ax[1], ax[0]), wrap = x => ((x % (2 * PI)) + 3 * PI) % (2 * PI) - PI, d1 = wrap(am - e1), d0 = wrap(e0 - am);
          for (let i = 0; i < hid; i++) { const u = hid > 1 ? i / (hid - 1) : .5, A = u < .5 ? e1 + d1 * u * 2 : am + d0 * (u * 2 - 1); R[(i0 + m + i) % M] = [Math.cos(A) * r, Math.sin(A) * r, 0]; }
        }
        const Y = R.map(p => [o[0] + p[0], o[1] + p[1]]), addP = l => { s.cw(l).forEach((p, i) => i ? P2.lineTo(p[0], p[1]) : P2.moveTo(p[0], p[1])); P2.closePath(); }; addP(Y); if (last) for (let i = 0; i < M; i++) { const j = (i + 1) % M; addP([last[i], last[j], Y[i]]); addP([last[j], Y[j], Y[i]]); } last = Y;
      }
      return any ? P2 : null;
    };
    let bibP = null; const drawBody = () => {
      const nb = blades.filter(b => V.sc[1] > .5), bl = nb.map(b => s.ell(b.q[0], b.q[1], b.q[2])); ink([body, ...bl, ...near.flatMap(L => L.l.raised > .5 ? [] : L.all)]); s.fill(K, [body, ...bl], fur);
      s.clip(K, [body, ...bl], () => {
        bibP = bibOf(); const bib = bibP; if (bib) { c.save(); c.shadowColor = 'transparent'; const top = sp[5], bot = sp[2]; s.fill(K, bib, s.lin(K, top[0] - 6, top[1] - 4, bot[0] + 8, bot[1] + 8, [[0, C.wmid], [.3, C.white], [.6, C.white], [1, C.wshade]])); c.restore(); }
        lit(body, { u0: .04, light: .5, dark: .62, lw: .5, dw: 1.05, in: .26 });
        for (const b of nb) if (b.near) { s.spot(K, b.q[0] - 1.2, b.q[1] + .6, b.q[2] * 1.5, C.light, .42); s.pen(K, arc(b.q[0], b.q[1] + b.q[2] * .2, b.q[2] * 1.05, -20, 62), { w: .5, colour: C.deep, alpha: .7 }); }
      });
    };
    // near thighs lie on the body: their front edge is a fold line
    const thigh = L => {
      const j = L.l.j, k = j[1], h = j[0], r = k[2], an = Math.atan2(k[1] - h[1], k[0] - h[0]) / D, sv = Math.abs(Math.sin(a.view * D)), side = V.b[1] ? 1 : sm(.35, .8, sv), w = sm(0, 3, L.l.depth); const pts = arc(k[0], k[1], r, an - 78, an + 34), up = L.T1[0].edge(Math.cos(an * D) >= 0 ? 'L' : 'R', .25, .95);
      s.pen(K, [...up.filter((_, i) => i % 5 === 0), ...pts.slice(3)], { w: .85 * w * side, taper: 'both', end: .3 });
      if (side < .98 && !V.b[1] && !V.open) { const m = L.l.n === 'hL' ? 1 : -1; s.pen(K, arc(k[0], k[1], r * .96, 0, 1, 1).slice(0, 0).concat(Array.from({ length: 8 }, (_, i) => { const q = lerp(-62, 26, i / 7) * D; return [k[0] + m * Math.cos(q) * r * .98, k[1] + Math.sin(q) * r]; })), { w: .62 * w * (1 - side), taper: 'both', end: .45 }); }
    };

    /* tie and band round the neck */
    const tieK = st.tie === true ? 1 : +st.tie || 0;
    const tieDraw = part => {
      if (!tieK) return; const nk = V.sp[5], ch = V.sp[4], rb = V.sp[3], up = [0, nk[1] - ch[1], nk[2] - ch[2]], ul = Math.hypot(up[1], up[2]) || 1, ax = [0, up[1] / ul, up[2] / ul], fr = [0, -ax[2], ax[1]], cn = mix3(nk, ch, .28), r = lerp(nk[3], ch[3], .28) + .25;
      const ring = i => { const b = i * D, v = [Math.sin(b) * r, ax[1] * -1.6 * Math.cos(b) + fr[1] * Math.cos(b) * r, ax[2] * -1.6 * Math.cos(b) + fr[2] * Math.cos(b) * r]; return pj([cn[0] + v[0], cn[1] + v[1], cn[2] + v[2], 1]); }, oz = pj([...cn, 1])[3];
      if (part === 'band') { let run = []; const runs = []; for (let i = 0; i <= 720; i += 9) { const p = ring(i); if (p[3] >= oz + .14 * r) run.push([p[0], p[1]]); else if (run.length) { runs.push(run); run = []; } } if (run.length) runs.push(run); const best = runs.sort((p, q) => q.length - p.length)[0]; if (!best || best.length < 3) return; const l2 = best.length > 41 ? best.slice(0, 41) : best, P2 = new Path2D(); l2.forEach((p, i) => i ? P2.lineTo(p[0], p[1]) : P2.moveTo(p[0], p[1])); c.save(); c.lineCap = 'butt'; c.lineJoin = 'round'; c.strokeStyle = K.c(s.INK); c.lineWidth = 2.5 + 2 * lw * .8; c.stroke(P2); c.strokeStyle = K.c(C.tie); c.lineWidth = 2.5; c.stroke(P2); c.strokeStyle = K.c(C.tieL); c.lineWidth = .5; c.translate(0, -.5); c.globalAlpha *= .6; const P3 = new Path2D(), cut = Math.round(l2.length * .16); l2.slice(cut, -cut || undefined).forEach((p, i) => i ? P3.lineTo(p[0], p[1]) : P3.moveTo(p[0], p[1])); c.lineCap = 'round'; c.stroke(P3); c.restore(); return; }
      const face = dir(fr)[2]; if (face < -.35) return; const sw2 = (st.tieSwing || 0) + Math.sin(t * 1.3) * .25;                    // blade: five points down the chest, on its skin
      const skin = (q, k, push) => { const f = [0, -((k < 1 ? nk[2] - ch[2] : ch[2] - rb[2])), (k < 1 ? nk[1] - ch[1] : ch[1] - rb[1])], l = Math.hypot(f[1], f[2]) || 1; return [q[0], q[1] + f[1] / l * (q[3] + push), q[2] + f[2] / l * (q[3] + push)]; };
      const base = mixv(nk, ch, .3), P0 = skin(base, 0, .5), P1 = skin(mixv(nk, ch, .95), 0, .9), P3 = skin(mixv(ch, rb, .75), 1, .7), len = 15.5, dirD = v => { const l = Math.hypot(...v); return v.map(x => x / l); }; let way = [P0, P1, P3, add3(P3, dirD([0, P3[1] - P1[1], P3[2] - P1[2]]), 8)], acc = [0]; for (let i = 1; i < way.length; i++) acc.push(acc[i - 1] + Math.hypot(way[i][0] - way[i - 1][0], way[i][1] - way[i - 1][1], way[i][2] - way[i - 1][2]));
      const gv = (() => { const q = qm(qx(-(V.b[0] + (st.rot || 0))), qz(V.b[1])); return qr([q[0], -q[1], -q[2], -q[3]], V.fly > .5 ? [0, -.35, -.94] : [0, -1, 0]); })(), out = skin(mixv(ch, rb, .3), 1, 0), oc = mixv(ch, rb, .3), no = dirD([0, out[1] - oc[1], out[2] - oc[2]]), free = Math.max(V.fly, sm(-.05, .45, gv[1] * no[1] + gv[2] * no[2]));
      const at = d => { let i = 1; while (i < way.length - 1 && acc[i] < d) i++; const on = mix3(way[i - 1], way[i], (d - acc[i - 1]) / (acc[i] - acc[i - 1] || 1)); return mix3(on, add3(add3(P0, no, .4), gd, d), free); }, gd = (() => { const h0 = P0[1] + no[1] * .4 - .9; if (V.b[1] || V.fly > .5 || h0 > len + .3) return gv; const y = clamp(h0 / (len + .3), .12, 1); return [0, -y, -Math.sqrt(1 - y * y)]; })(), wv = dir([1, 0, 0]), W = Math.hypot(wv[0], wv[1]), wx = wv[0], wy = -wv[1], thick = .55 * (1 - W);
      const kn = pj([...at(0), 1]), tp0 = pj([...at(len), 1]), al = Math.atan2(tp0[1] - kn[1], tp0[0] - kn[0]), nx = -Math.sin(al), ny = Math.cos(al), sgn = nx * wx + ny * wy < 0 ? -1 : 1, off = (d, w) => [wx * w * sgn + nx * thick, wy * w * sgn + ny * thick], sway = d => sw2 * Math.pow(d / len, 1.6) * 1.6, ptAt = d => { const q = pj([...at(d), 1]), m = sway(d); return [q[0] + nx * -m, q[1] + ny * -m]; };
      const L2 = [], R2 = [], halfs = [[1.4, 1.05], [5, 1.55], [9, 2.15], [12.4, 2.65]]; for (const [d, w] of halfs) { const q = ptAt(d), o2 = off(d, w); L2.push([q[0] + o2[0], q[1] + o2[1]]); R2.push([q[0] - o2[0], q[1] - o2[1]]); } const tip = ptAt(len), tx = tip[0], blade = [...L2, tip, ...R2.reverse()];
      const BP = new Path2D(); blade.forEach((p, i) => i ? BP.lineTo(p[0], p[1]) : BP.moveTo(p[0], p[1])); BP.closePath(); void tx;
      const sideP = (d, w) => { const q = ptAt(d), o2 = off(d, w); return [q[0] + o2[0], q[1] + o2[1]]; }, lt = nx * -.6 + ny * -.8 > 0 ? 1 : -1;
      s.form(K, BP, { w: .85, fill: s.lin(K, kn[0], kn[1], tip[0], tip[1], [C.tieD, C.tie, C.tie]), inside: () => { s.strip(K, [sideP(.5, .5 * lt), sideP(7, .9 * lt), sideP(13, .9 * lt)], 1.3 * W + .2, C.tieL, .7); s.strip(K, [sideP(1, -1.2 * lt), sideP(7, -1.9 * lt), sideP(13, -2.3 * lt)], 1.7 * W + .2, C.tieD, .7); } });
      const kw = 1.95, kp = (u, v) => [kn[0] + wx * u * kw * sgn + nx * thick * Math.sign(u) - ny * -0 + Math.cos(al) * v, kn[1] + wy * u * kw * sgn + ny * thick * Math.sign(u) + Math.sin(al) * v], KP = s.path([kp(-1, -1.6), kp(0, -1.95), kp(1, -1.6), kp(.62, 1.7), kp(0, 1.95), kp(-.62, 1.7)]); s.form(K, KP, { w: .85, fill: C.tie, inside: () => { s.spot(K, kn[0] - .8, kn[1] - .9, 1.7, C.tieL, .8); s.spot(K, kn[0] + .9, kn[1] + 1.2, 1.7, C.tieD, .7); } });
    };

    /* order: what is behind first */
    const items = [], split = V.b[2] < 3 && Math.sign(dA) !== Math.sign(dB) && Math.abs(dA - dB) > 9, dM = (dA + dB) / 2; if (!split) items.push([dM < 4 && V.open < .3 ? -60 : dM < -4 ? -60 : V.open > .3 || Math.abs(a.view) > 120 ? 30 : 9.5, () => drawTail(tailT, true, dM)]); else { if (dA < 0) items.push([-60, () => drawTail(h1, true, dA)]); if (dB < 0) items.push([-59, () => drawTail(h2, false, dB)]); }
    for (const L of far) if (!(st.noFront && L.l.front)) items.push([-40 + clamp(L.l.depth, -20, 0), () => drawLeg(L, false)]);
    items.push([0, drawBody]); if (split && dA >= 0) items.push([a.V.b[1] || Math.abs(a.view) > 120 ? 30 : .5, () => drawTail(h1, true, dA)]);
    const headD = 14; items.push([headD - 4, () => tieDraw('band')], [V.fly > .5 || (!V.b[1] && !V.tuck && Math.abs(Math.sin(a.view * D)) > .75) ? 1.2 : headD - 3, () => tieDraw('blade')]);
    for (const L of near) if (!(st.noFront && L.l.front)) { const up = L.l.raised > .3; items.push([up ? (st.reach && st.reach.under ? headD - 5 : L.l.j[3][1] < H0[1] + 15 ? headD + 6 : headD - 5) : 2 + clamp(L.l.depth, 0, 20) * .3, () => { drawLeg(L, true); if (!L.l.front) thigh(L); }]); }
    if (split && dB >= 0) items.push([a.V.b[1] || Math.abs(a.view) > 120 ? 31 : 9.5, () => drawTail(h2, false, dB)]);
    items.push([headD, () => {
      const hd = H0; s.clip(K, [body], () => { s.spot(K, hd[0] + 1.5, hd[1] + 9, 11, C.deep, .5 * sm(-.6, .3, fw[2]), { flat: .62 }); }); const bk = sm(-.02, -.45, fw[2]), nape = () => { const p0 = hp(0, .5, -5), nk = sp[5]; return s.tube([[p0[0], p0[1], 7.6 * bk], [lerp(p0[0], nk[0], .6), lerp(p0[1], nk[1], .6), 7.4 * bk], [nk[0], nk[1], 7 * bk]]); }; if (bk > .02) { const q = nape(); s.fill(K, s.tube(q.S.map((p, i) => [p[0], p[1], p[2] + (lw + .2) * (1 - sm(.3, .62, i / (q.S.length - 1))) - .2]), { dense: true }), s.INK); } drawHead(K, a, fur);
      if (bk > .02) { s.fill(K, nape(), fur); if (tieK) tieDraw('band'); }
    }]);
    if (st.only === 'head') return drawHead(K, a, fur);      // laid over an arm that is drawn apart (inserts)
    items.sort((p, q) => p[0] - q[0]); c.save(); for (const it of items) it[1](); c.restore();
    if (st.carry) { const m = hp(0, -5.9, 11.6); K.group({ x: m[0], y: m[1], sx: fw[0] < -.05 ? -1 : 1, sy: 1 }, st.carry); drawHead(K, a, fur, true); }
    if (g.TOON_SEEN && c.getTransform) { const m = c.getTransform(), to = p => [m.a * p[0] + m.c * p[1] + m.e, m.b * p[0] + m.d * p[1] + m.f]; g.TOON_SEEN.push({ kind: 'actor', name: 'cat', head: [...to([H0[0], H0[1]]), 11.5 * m.a], eyes: [], feet: legList.map(l => [...to([l.j[3][0], l.j[3][1] + 2.7]), l.j3[3][1] < 3.4]), arms: [], bounds: [...to(a.bounds.slice(0, 2)), ...to(a.bounds.slice(2))] }); }
  }
  const sp3 = (V, i) => V.sp[i], arc = (x, y, r, a0, a1, n = 9) => { const q = []; for (let i = 0; i <= n; i++) { const a = lerp(a0, a1, i / n) * D; q.push([x + Math.cos(a) * r, y + Math.sin(a) * r]); } return q; };

  /* ---------- the head. Space of the head: x right (screen, when it faces us), y up, z towards us; cm */
  const CR = { c: [0, 1, 0], r: [10.9, 9.7, 9.9] };
  function drawHead(K, a, fur, jawOnly) {
    const s = Z(), c = K.ctx, { st, t, QH, H0, hp, fw, asleep, lickK, lk } = a, lw = s.lw(K), ax = [[1, 0, 0], [0, 1, 0], [0, 0, 1]].map(v => qr(QH, v));
    const blob = (p, r) => { const o = hp(...p), R = typeof r === 'number' ? [r, r, r] : r; let xx = 0, xy = 0, yy = 0; for (let i = 0; i < 3; i++) { const e = ax[i], q = R[i] * R[i]; xx += q * e[0] * e[0]; xy -= q * e[0] * e[1]; yy += q * e[1] * e[1]; } const m = (xx + yy) / 2, d = Math.hypot((xx - yy) / 2, xy), l1 = Math.sqrt(m + d), l2 = Math.sqrt(Math.max(.001, m - d)); return { x: o[0], y: o[1], z: o[2], a: l1, b: l2, rot: .5 * Math.atan2(2 * xy, xx - yy), path: s.ell(o[0], o[1], l1, l2, .5 * Math.atan2(2 * xy, xx - yy)) }; };
    // a point on the skin of the skull: yaw and pitch in degrees
    const onS = (yw, pt) => { const n = [Math.sin(yw * D) * Math.cos(pt * D), Math.sin(pt * D), Math.cos(yw * D) * Math.cos(pt * D)], p = hp(CR.c[0] + CR.r[0] * n[0], CR.c[1] + CR.r[1] * n[1], CR.c[2] + CR.r[2] * n[2]), nn = qr(QH, [n[0] / CR.r[0], n[1] / CR.r[1], n[2] / CR.r[2]]); return [p[0], p[1], nn[2] * 10]; };
    // a patch drawn on the skin; what turns away stops at the horizon
    const patch = l => { const q = l.map(p => [p[0], p[1], ...onS(p[0], p[1])]); let b = q[0]; for (const p of q) if (p[4] > b[4]) b = p; if (b[4] <= .01) return null; return q.map(p => { if (p[4] >= 0) return [p[2], p[3]]; let lo = 0, hi = 1, r = b; for (let i = 0; i < 12; i++) { const m = (lo + hi) / 2, z = onS(lerp(b[0], p[0], m), lerp(b[1], p[1], m)); if (z[2] >= 0) { lo = m; r = [0, 0, z[0], z[1]]; } else hi = m; } return [r[2], r[3]]; }); };
    const poly = l => { const P2 = new Path2D(); l.forEach((p, i) => i ? P2.lineTo(p[0], p[1]) : P2.moveTo(p[0], p[1])); P2.closePath(); return P2; };
    const skull = blob(CR.c, CR.r), chL = blob([-5.4, -3.4, 1.6], [6, 5.4, 6]), chR = blob([5.4, -3.4, 1.6], [6, 5.4, 6]), muzB = blob([0, -4.5, 6.3], [4.5, 3.5, 4.4]), pL = blob([-2.3, -4.5, 9.2], [2.95, 2.35, 2.6]), pR = blob([2.3, -4.5, 9.2], [2.95, 2.35, 2.6]), lick = lickK ? Math.sin(PI * clamp((lk - .28) / .46)) : 0, chin = blob([0, -6.8 - lick * .9, 7.4], [2.9, 2.3, 2.6]), nose3 = blob([0, -2.2, 10.3], [2.2, 1.9, 1.9]), brg = (() => { const q = [[0, 2.6, 7.4, 2.7], [0, .2, 9, 2.4], [0, -2, 10.4, 1.9]].map(p => { const o = hp(...p); return [o[0], o[1], p[3]]; }); return s.tube(q).path; })();
    const muz = [muzB.path, chin.path, pL.path, pR.path, nose3.path, brg], front = fw[2] > -.12;
    if (jawOnly) { const n = [pL.path, pR.path]; void n; return; }
    /* ears: a hollow cone each */
    const E0 = st.ears == null ? [1, 1] : Array.isArray(st.ears) ? st.ears : [st.ears, st.ears], Et = st.earTurn || [0, 0], tw = [0, 1].map(i => { const q = Math.pow(Math.max(0, Math.sin(t * (.71 + i * .13) + i * 2.4 + 1)), 40); return q * 12; });
    const ear = i => {
      const sd = i ? 1 : -1, f = E0[i], fl = 1 - (f + 1) / 2, bs = [6.1 * sd, 7.2 - fl * .9, .2 - fl * 1.4], lean = 15 + fl * 62, back = 4 + fl * 40, ten = lean * D, H = 10.6 - fl * 1.4, axd = [Math.sin(ten) * sd * Math.cos(back * D * .6), Math.cos(ten), -Math.sin(back * D) * .8], al = Math.hypot(...axd), A = axd.map(x => x / al), turn = (18 + fl * 70 + Et[i] + tw[i]) * D, open = [Math.sin(turn) * sd, 0, Math.cos(turn)], dt = open[0] * A[0] + open[1] * A[1] + open[2] * A[2], O = [0, 1, 2].map(k => open[k] - A[k] * dt), ol = Math.hypot(...O), o = O.map(x => x / ol), w = [A[1] * o[2] - A[2] * o[1], A[2] * o[0] - A[0] * o[2], A[0] * o[1] - A[1] * o[0]];
      const at = (u, v, h) => hp(bs[0] + w[0] * u + o[0] * v + A[0] * h, bs[1] + w[1] * u + o[1] * v + A[1] * h, bs[2] + w[2] * u + o[2] * v + A[2] * h), W = 4.5, Dp = 3.1, rows = []; for (let k = 0; k <= 7; k++) { const h = k / 7, r = Math.pow(1 - h, .78); for (let j = 0; j < 14; j++) { const b = j / 14 * 2 * PI; rows.push(at(Math.cos(b) * W * r, Math.sin(b) * Dp * r * (Math.sin(b) > 0 ? .55 : 1) - h * .6, -1.4 + h * H)); } } const hull = s.hull(rows.map(p => [p[0], p[1]]));
      const rim = sgn => { const q = []; for (let k = 0; k <= 8; k++) { const h = k / 8; q.push(at(sgn * W * Math.pow(1 - h, .78) * .96, .1 - h * .6, -1.4 + h * H)); } return q; }, facing = qr(QH, o)[2], z = at(0, 0, 3)[2]; return { hull, path: poly(hull), rimA: rim(-1), rimB: rim(1), facing, z, at, sd };
    };
    const ears = [ear(0), ear(1)], base = C.base;
    const bkK = sm(.3, 0, fw[2]);
    const HG = s.lin(K, skull.x - 7, skull.y - 11, skull.x + 6, skull.y + 12, [[0, '#736e8a'], [.4, base], [.8, '#474260'], [1, '#3d3855']]);
    s.ink(K, [ears[0].path, ears[1].path, skull.path, chL.path, chR.path, ...muz]);
    const earDraw = (e, over) => {
      s.fill(K, e.path, HG); if (bkK > 0) { c.save(); c.globalAlpha *= bkK; s.fill(K, e.path, fur); c.restore(); } const f = sm(-.05, .4, e.facing);
      if (f > .02) { const q = l => l.map(p => [p[0], p[1]]), cen = e.at(0, 0, 3.4), sh = (p, k) => [lerp(cen[0], p[0], k), lerp(cen[1], p[1], k)], A2 = q(e.rimA).map(p => sh(p, .74)), B2 = q(e.rimB).map(p => sh(p, .74)), I = poly([...A2, ...B2.reverse()]); s.clip(K, e.path, () => { c.globalAlpha *= f; const tip = e.at(0, 0, 9), bt = e.at(0, 0, 0); s.fill(K, I, s.lin(K, tip[0], tip[1], bt[0], bt[1], [[0, C.ear], [.4, '#a96a90'], [.75, '#6b5274'], [1, base]])); }); }
      if (over) { const top = e.at(0, -.6, 11); void top; const l = [...e.rimA.map(p => [p[0], p[1]]), ...e.rimB.slice(0, -1).reverse().map(p => [p[0], p[1]])]; void l; }
    };
    for (const e of ears) if (e.z < -1) earDraw(e); // behind the skull
    if (!front) s.fill(K, muz, s.lin(K, muzB.x - 5, muzB.y - 5, muzB.x + 5, muzB.y + 6, [[0, C.white], [.6, C.white], [1, C.wshade]]));
    s.fill(K, [skull.path, chL.path, chR.path], HG); if (front) s.clip(K, brg, () => s.fill(K, brg, HG)); if (bkK > 0) { c.save(); c.globalAlpha *= bkK; s.fill(K, [skull.path, chL.path, chR.path], fur); c.restore(); }
    s.clip(K, [skull.path, chL.path, chR.path], () => { s.strip(K, arc(skull.x, skull.y, 8.4, -162, -60, 12), 3.6, '#8f8aa6', .55 * (1 - .75 * bkK), { fade: .35 }); s.strip(K, arc(skull.x + .5, skull.y + .5, 10.2, -18, 84, 12), 4.4, C.shade, .62 * (1 - .6 * bkK), { fade: .3 }); });
    for (const e of ears) if (e.z >= -1) {                               // in front or on top: the root runs into the skull without a line
      earDraw(e, true); }
    if (fw[2] < -.25) return;
    /* white mask */
    const mask = []; for (const [y, p] of [[0, 30], [2.6, 20], [5, 8], [9, -4], [17, -12], [27, -19], [33, -30], [30, -44], [16, -56], [0, -60]]) mask.push([y, p]); const ring = [...mask, ...mask.slice(1, -1).reverse().map(p => [-p[0], p[1]])], den = s.curve(ring.map(p => [p[0], p[1]]), true, 5), M = patch(den);
    const inHead = [skull.path, chL.path, chR.path, ...muz];
    if (M) s.clip(K, inHead, () => s.fill(K, poly(M), s.lin(K, skull.x - 5, skull.y - 6, skull.x + 5, skull.y + 10, [[0, C.white], [.6, C.white], [1, C.wmid]])));
    /* eyes */
    const gz = st.eyes || [0, 0], bl = blinkOf(st, t), lid0 = asleep ? lerp(st.lid == null ? .46 : st.lid, 1, asleep) : st.lid == null ? .46 : st.lid, pu = st.pupil == null ? .22 : st.pupil;
    const lids = Array.isArray(lid0) ? lid0 : [lid0, lid0];
    for (const sd of [-1, 1]) {
      const lid = clamp(lerp(lids[sd < 0 ? 0 : 1], 1, bl) - (gz[1] > 0 ? gz[1] * .18 : gz[1] * .14 * (1 - bl))), W = 3.75, Hh = 3.1, yc = 29.5 * sd, pc = 5.5, tl = 8 * sd * D, uv = (u, v) => { const x = u * Math.cos(tl) - v * Math.sin(tl), y = u * Math.sin(tl) + v * Math.cos(tl); return [yc + x / 10.4 / D, pc + y / 9.7 / D]; }, uq = (u, v) => [yc + u / 10.4 / D, pc + v / 9.7 / D], shut = sm(.72, 1, lid);
      const top = u => Hh * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(u), 2.3)), .62), bot = u => -Hh * lerp(.86, .52, shut) * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(u), 2.1)), .7), cut = u => lerp(Hh * 1.05, -Hh * lerp(.74, .6, shut), lid) - (u * sd * sd) * W * Math.sin(tl) * sd * 0 - u * W * Math.tan(tl) * 1.15 * (1 - sm(.75, 1, lid)) - (lid > .9 ? 1 : 0) * 0 - sm(.8, 1, lid) * .5 * (1 - u * u), us = []; for (let i = 0; i <= 18; i++) us.push(Math.sin((i / 18 - .5) * PI));
      const up = us.map(u => [u, clamp(cut(u), bot(u), top(u))]), lo = us.map(u => [u, bot(u)]), full = patch([...us.map(u => uv(u * W, top(u))), ...us.slice().reverse().map(u => uv(u * W, bot(u)))]); if (!full) continue; const open = patch([...up.map(p => uv(p[0] * W, p[1])), ...lo.slice().reverse().map(p => uv(p[0] * W, p[1]))]);
      s.clip(K, inHead, () => {
        s.ink(K, poly(full), .42 * (1 - .8 * shut), T.mix('#2b2350', C.base, shut)); s.fill(K, poly(full), s.lin(K, 0, Math.min(...full.map(p => p[1])), 0, Math.max(...full.map(p => p[1])), [T.mix('#4c4763', '#524d66', shut), T.mix('#6e6985', '#5e5974', shut)]));                          // the lid: a bit paler than the fur
        if (open && lid < .985) s.clip(K, poly(open), () => {
          const q0 = onS(...uv(0, 0)), yT = Math.min(...open.map(p => p[1])), yB = Math.max(...open.map(p => p[1])); s.fill(K, poly(full), s.lin(K, 0, q0[1] - 3, 0, q0[1] + 3, [C.eyeD, C.eye, C.eyeL])); void yT; void yB;
          const px = (gz[0] - sd * (st.cross || 0)) * 1.15, py = gz[1] * .7, pw = lerp(.42, 2.75, Math.pow(pu, .8)), ph = lerp(2.55, 2.85, pu), ps = patch(Array.from({ length: 24 }, (_, i) => { const b = i / 24 * 2 * PI, cs = Math.cos(b), sn = Math.sin(b), e = lerp(1.35, 1, pu); return uq(px + Math.sign(cs) * Math.pow(Math.abs(cs), e) * pw, py + sn * ph); })); if (ps) s.fill(K, poly(ps), s.lin(K, 0, q0[1] - 3, 0, q0[1] + 3, ['#140a33', '#2b1660']));
          const sh = patch(up.map(p => uv(p[0] * W, p[1] - .15))); if (sh) s.strip(K, sh, 2, '#7a2f1c', .55, { dense: true, fade: 0 });
          const g1 = patch(Array.from({ length: 12 }, (_, i) => uq(px - 1.05 + Math.cos(i / 6 * PI) * .52, py + .35 + Math.sin(i / 6 * PI) * .6))); if (g1) s.fill(K, poly(g1), '#fffdf2');
        });
        const line = patch(up.map(p => uv(p[0] * W * 1.06, p[1]))); if (line) s.pen(K, line, { w: lerp(1.15, .95, lid), dense: true, taper: 'both', end: .16 });
        const cr = patch(us.slice(3, -3).map(u => uv(u * W * .92, lerp(top(u), cut(u), .42)))); if (cr && lid > .2 && lid < .9) s.pen(K, cr, { w: .3, dense: true, colour: '#3a3352', alpha: .7 });
      });
    }
    /* muzzle, nose, mouth. The two pads and the chin stand out of the face */
    const vis = sm(-.12, .12, fw[2]); if (vis > .01) {
      const mg = s.lin(K, muzB.x - 5, muzB.y - 5, muzB.x + 5, muzB.y + 6, [[0, C.white], [.62, C.white], [1, C.wshade]]); s.fill(K, [chin.path], C.wmid); s.clip(K, chin.path, () => { s.spot(K, chin.x, chin.y - 1.4, 3, C.wshade, .8, { flat: .6 }); s.spot(K, chin.x - .8, chin.y + .6, 1.6, C.white, .9); });
      if (lick > .05) { const tg = hp(0, -6.2 - 1.4 * lick, 11 + 1.3 * lick), tm = hp(0, -5.2, 10.4); s.form(K, s.tube([[tm[0], tm[1], 1.2], [tg[0], tg[1], 1.25]]), { w: .5, fill: '#e58aa0' }); }
      s.fill(K, [muzB.path, nose3.path], mg); s.fill(K, [pL.path, pR.path], mg);
      const nz = blob([0, -1.5, 11.6], [1.75, 1.15, 1]); s.clip(K, inHead, () => { for (const p of [pL, pR]) { s.spot(K, p.x + .6, p.y + 1.6, 2.6, C.wshade, .75, { flat: .55 }); s.spot(K, p.x - .7, p.y - .8, 2, '#ffffff', .8); } });
      // mouth: a short line down, then two flat curves whose ends sink a little: no smile
      const a0 = hp(0, -2.8, 12.4), a1 = hp(0, -4.7, 12.2), ml = [hp(0, -4.7, 12.2), hp(-1.5, -5.75, 11.9), hp(-3.3, -6, 10.8), hp(-4.6, -6.5, 9)], mr = ml.map((p, i) => hp(...[[0, -4.7, 12.2], [1.5, -5.75, 11.9], [3.3, -6, 10.8], [4.6, -6.5, 9]][i])), lineOk = (l, sg) => { const n = qr(QH, [sg * .45, -.2, .87])[2]; return sm(.1, .4, n); };
      if (st.gape > .02) { const q = clamp(st.gape), m = hp(0, -5.7 - .5 * q, 11.9), l = hp(-1.5, -5.6, 11.8), r = hp(1.5, -5.6, 11.8), w = Math.hypot(r[0] - l[0], r[1] - l[1]) / 2; s.form(K, s.ell(m[0], m[1], w * (.5 + .5 * q), 1.15 * q), { w: .55 * Math.min(1, q * 5), fill: '#5a1438' }); }
      s.pen(K, [a0, a1], { w: .6 * sm(-.1, .35, fw[2]), taper: 'none' }); s.pen(K, ml, { w: .66 * lineOk(ml, -1), taper: 'end', end: .5 }); s.pen(K, mr, { w: .66 * lineOk(mr, 1), taper: 'end', end: .5 });
      const np = l => l.map(p => hp(...p)), N3 = np([[-1.8, -1.05, 10.7], [0, -.72, 12.1], [1.8, -1.05, 10.7], [1.25, -2.15, 11.3], [0, -2.95, 12.2], [-1.25, -2.15, 11.3]]); s.form(K, s.path(s.hull(N3.map(p => [p[0], p[1]]))), { w: .6, fill: C.nose, inside: () => { s.spot(K, nz.x - .5, nz.y - .5, 1, '#f4b9c6', .9); s.spot(K, nz.x + .5, nz.y + 1, 1.2, '#a4557c', .7); } });
      for (const sg of [-1, 1]) for (const [x, y] of [[2.4, -3.4], [3.3, -4], [2.7, -4.6]]) { const p = hp(x * sg, y, 11.2 - Math.abs(x) * .3), n = qr(QH, [sg * .5, 0, .85])[2]; if (n > 0) s.spot(K, p[0], p[1], .3, '#a596d0', .9 * sm(0, .3, n), { hard: .6 }); }
      // whiskers
      for (const sg of [-1, 1]) { const n = qr(QH, [sg * .8, 0, .6])[2]; const w = sm(-.35, .1, n); if (w <= 0) continue; for (const [dy, up, l] of [[-3.2, 1.6, 12.5], [-3.9, -.6, 13.4], [-4.6, -3, 11.6]]) { const br2 = Math.sin(t * .9 + dy) * .25; s.pen(K, [hp(3.4 * sg, dy, 10.2), hp((3.4 + l * .5) * sg, dy + up * .75 + .5 + br2 * .4, 8.4), hp((3.4 + l) * sg, dy + up - .9 + br2, 5.4)], { w: .34 * w, taper: 'end', end: .9, colour: '#efeafc' }); } }
    }
  }
  const blinkOf = (st, t) => { const b = clamp(st.blink || 0), sl = st.slow || 0, w = sl <= 0 || sl >= 1 ? 0 : sm(0, .42, sl) * (1 - sm(.6, 1, sl)); if (st.blink != null || st.slow != null) return Math.max(b, w); const q = (t * .23 + .31) % 1; return q < .05 ? Math.sin(q / .05 * PI) : 0; };

  /* ---------- the name for everybody */
  if (T.cast && T.cast.add) for (const n of ['cat', 'chat']) try { T.cast.add(n, { kind: 'cat', h: 62 }); } catch (e) { /* somebody else keeps the book */ }
  const hook = () => { const prev = T.actor; if (prev && prev.withCat) return; T.actor = (n, st) => n === 'cat' || n === 'chat' ? cat(st) : prev(n, st); T.actor.withCat = true; };
  hook(); T.catHook = hook;
  T.cat = cat; T.cat.C = C; T.cat.poses = P;

  /* ---------- a score -> state(t). Everything moves softly, the eyes go first, tail and belly come late */
  const io = x => { x = clamp(x); return x * x * x * (x * (6 * x - 15) + 10); };
  T.cat.act = (score, base = {}) => {
    const keys = score.slice().sort((a, b) => a.t - b.t), DUR = { lid: .3, eyes: .14, pupil: .4, ears: .3, earTurn: .35, claws: .25, look: .75, view: .9, seat: .5, wiggle: .4, roll: 1.4, k: .4, rot: .3, lift: .4, headRoll: .7, tie: .01, tieSwing: .4 };
    const def = { view: 0, look: [0, 0], lid: .46, eyes: [0, 0], pupil: .22, ears: [1, 1], earTurn: [0, 0], claws: 0, seat: 45, wiggle: 0, roll: 0, k: .5, rot: 0, lift: 0, headRoll: 0, tieSwing: 0 }, tr = {}, pair = v => Array.isArray(v) ? v : [v, v];
    for (const n in def) { const v0 = base[n] == null ? def[n] : base[n]; tr[n] = [[-1e9, 0, n === 'ears' ? pair(v0) : v0]]; for (const k of keys) if (k[n] != null && !(k.do === 'leap' && n === 'k')) tr[n].push([k.t, k[n + 'Dur'] || (n === 'look' || n === 'view' || n === 'roll' || n === 'seat' ? k.dur : 0) || DUR[n], n === 'ears' ? pair(k[n]) : k[n]]); }
    const val = (n, t) => { let v = tr[n][0][2]; for (let i = 1; i < tr[n].length; i++) { const [t0, d, b] = tr[n][i]; if (t <= t0) break; const e = io((t - t0) / d); v = typeof b === 'number' ? lerp(v, b, e) : b.map((x, j) => lerp(v[j], x, e)); } return v; };
    const poses = [[-1e9, 1, base.pose || (keys[0] && keys[0].t <= 0 && keys[0].pose) || 'sit']], moves = []; let x = base.x || 0, last = poses[0][2];
    for (const k of keys) {
      if (k.do === 'walk' || k.do === 'trot') { const sp = k.speed || (k.do === 'walk' ? 38 : 92), D0 = Math.abs(k.to - x), ac = Math.min(.35, D0 / sp / 2), dur = k.dur || D0 / sp + ac; moves.push({ kind: k.do, t0: k.t, t1: k.t + dur, x0: x, x1: k.to, ac: Math.min(ac, dur / 2.2) }); poses.push([k.t - .08, .34, k.do]); last = k.then || (k.do === 'walk' ? 'stand' : 'stand'); poses.push([k.t + dur - .22, .42, last]); x = k.to; }
      else if (k.do === 'leap') { const dur = k.dur || .55; moves.push({ kind: 'leap', t0: k.t, t1: k.t + dur, x0: x, x1: k.to == null ? x : k.to, h: k.h == null ? 30 : k.h, up: k.up || 0 }); poses.push([k.t - .1, .16, 'leap']); last = k.then || 'stand'; poses.push([k.t + dur - .06, .3, last]); x = k.to == null ? x : k.to; }
      else if (k.pose && !(k === keys[0] && k.t <= 0 && !base.pose)) { poses.push([k.t, k.dur || .8, k.pose]); last = k.pose; }
    }
    const mixAt = t => { let m = { [poses[0][2]]: 1 }; for (let i = 1; i < poses.length; i++) { const [t0, d, n] = poses[i]; if (t <= t0) continue; const e = io((t - t0) / d), q = {}; for (const a in m) if (m[a] * (1 - e) > 1e-4) q[a] = m[a] * (1 - e); q[n] = (q[n] || 0) + e; m = q; } return m; };
    const aims = keys.filter(k => k.aim !== undefined), rs = keys.filter(k => k.reach !== undefined);
    const go = t => {
      const st = { ...base, t, pose: undefined, mix: mixAt(t), late: { mix: mixAt(t - .15), roll: val('roll', t - .12) } }; for (const n in def) st[n] = val(n, t);
      { const a = val('look', t + .13), b = val('look', t), v0 = val('view', t + .13) - st.view; st.eyes = [clamp(st.eyes[0] + (a[0] - b[0] + v0) / 22, -1, 1), clamp(st.eyes[1] + (a[1] - b[1]) / 22, -1, 1)]; st.tieSwing += clamp(-(val('view', t + .02) - val('view', t - .1)) * .05, -1.4, 1.4); }
      if (base.aim || aims.length) { let v = base.aim || null, k = base.aim ? 1 : 0; for (const a of aims) { if (t <= a.t) break; const e = io((t - a.t) / (a.aimDur || a.dur || .75)); if (a.aim) { v = v && k > .001 ? v.map((q, i) => lerp(q, a.aim[i] || 0, e)) : a.aim; k = lerp(k, 1, e); } else k = lerp(k, 0, e); } st.aim = v || undefined; st.aimK = k; }
      let X = base.x || 0, dist = 0; for (const m of moves) { if (t <= m.t0) break; const T1 = m.t1 - m.t0, q = Math.min(t - m.t0, T1); let f; if (m.kind === 'leap') { f = q / T1; const u = clamp(f), y = k => 4 * m.h * k * (1 - k) + m.up * k; if (t < m.t1) { st.lift = y(u); st.k = u; st.rot = Math.atan2(y(Math.min(1, u + .02)) - y(Math.max(0, u - .02)), Math.max(6, Math.abs(m.x1 - m.x0) * .04)) / D * .42; } } else { const a = m.ac, v = 1 / (T1 - a); f = q < a ? v * q * q / (2 * a) : q > T1 - a ? 1 - v * (T1 - q) * (T1 - q) / (2 * a) : v * (q - a / 2); } X = lerp(m.x0, m.x1, f); if (m.kind !== 'leap') dist += Math.abs(m.x1 - m.x0) * f; if (m.up && t >= m.t1) st.lift += m.up; }
      st.x = X; st.walk = { dist }; if (base.climb == null) st.climb = undefined;
      for (const k of keys) { if (k.slow && t >= k.t) { const d = k.dur || 1.7; if (t < k.t + d) st.slow = (t - k.t) / d; } if (k.blink && t >= k.t && t < k.t + .2) st.blink = Math.sin((t - k.t) / .2 * PI); if (k.lick && t >= k.t) { const d = k.dur || 1.5; if (t < k.t + d) st.lick = (t - k.t) / d; } if (k.tail && t >= k.t) st.tail = { ...(st.tail || {}), ...k.tail }; if (k.carry !== undefined && t >= k.t) st.carry = k.carry || undefined; if (k.tie !== undefined && t >= k.t) st.tie = k.tie; }
      { let r = null; for (const a of rs) { if (t < a.t) break; const e = io((t - a.t) / (a.reachDur || a.dur || .7)); if (a.reach) { const p = r; r = p && p.k > .01 ? { ...a.reach, to: [0, 1].map(i => lerp(p.to[i], a.reach.to[i], e)), k: lerp(p.k, a.reach.k == null ? 1 : a.reach.k, e) } : { ...a.reach, k: e * (a.reach.k == null ? 1 : a.reach.k) }; } else if (r) r = { ...r, k: r.k * (1 - e) }; } if (r && r.k > .001) st.reach = r; }
      if (st.slow == null && st.blink == null) { const q = ((t + (base.seed || 0)) * .21 + .37) % 1; if (q < .045) st.blink = Math.sin(q / .045 * PI); }
      return st;
    }; return go;
  };
})(typeof window === 'undefined' ? globalThis : window);
