/* film.js - shots, the way from one to the next, the screen layer and the paper.
   TOON.film({ look, shots:[{id, t0, t1, draw(S, t, u), cut:'cut'|{type:'iris'|'wipe'|'match'|'push', dur, at:[x,y], dir:'l'|'r'|'u'|'d'}}], over(S, t) })  ->  window.draw(t)
   t in draw = seconds since the shot began, u = 0..1 of the shot, S.time = seconds of the film. `cut` says how the shot BEGINS; both shots keep moving during it.
   iris: {type:'iris', at (closes round this point), to (opens from this one), small (radius it waits at), dur 1.9}; {type:'iris', through:true, at} = the next shot opens inside the last. match: {at, to, zoom} (zoom:1 = a straight cut).
   end:{type:'iris', at, dur:1} on the last shot or on the film = how the film closes. */
(function (g) {
  const T = g.TOON, W = 1920, H = 1080, mk = (w = W, h = H) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  // ---------- paper: grain that changes a few times a second, a mottled sheet that does not, a vignette, dust
  let tiles = null, sheet = null, vig = null;
  function paper(look) {
    if (tiles) return; const G = Object.assign({ amount: .085, speck: .5, fps: 8 }, look.grain), N = 512; tiles = [];
    for (let k = 0; k < 3; k++) { const c = mk(N, N), x = c.getContext('2d'), d = x.createImageData(N, N), r = T.rnd(900 + k); for (let i = 0; i < N * N; i++) { const v = (r() + r() + r() - 1.5) / 1.5, a = Math.abs(v) * 255 * G.amount * 2.1; d.data[i * 4] = d.data[i * 4 + 1] = d.data[i * 4 + 2] = v > 0 ? 255 : 0; d.data[i * 4 + 3] = a; } x.putImageData(d, 0, 0); tiles.push(c); }
    { const w = 480, h = 270, c = mk(w, h), x = c.getContext('2d'), d = x.createImageData(w, h), n = (X, Y, s) => { const u = Math.floor(Y); const f = Y - u, k = f * f * (3 - 2 * f); return T.noise(X, s + u * 7) * (1 - k) + T.noise(X, s + u * 7 + 7) * k; }; for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const v = n(i / 90, j / 60, 3) * .5 + n(i / 26, j / 15, 9) * .3 + n(i / 60, j / 2.2, 21) * .28, p = (j * w + i) * 4; d.data[p] = d.data[p + 1] = d.data[p + 2] = v > 0 ? 255 : 40; d.data[p + 3] = Math.abs(v) * 46; } x.putImageData(d, 0, 0); sheet = mk(); const q = sheet.getContext('2d'); q.imageSmoothingQuality = 'high'; q.drawImage(c, 0, 0, W, H); }
    { const V = Object.assign({ colour: '#2a1530', amount: .34, inner: .52 }, look.vignette); vig = mk(); const x = vig.getContext('2d'); x.translate(W / 2, H / 2); x.scale(1, H / W * 1.12); const q = x.createRadialGradient(0, 0, W * V.inner * .72, 0, 0, W * .66); q.addColorStop(0, T.alpha(V.colour, 0)); q.addColorStop(.55, T.alpha(V.colour, V.amount * .3)); q.addColorStop(1, T.alpha(V.colour, V.amount)); x.fillStyle = q; x.fillRect(-W, -W, 2 * W, 2 * W); }
  }
  T.paper = (ctx, look, t, o = {}) => {
    paper(look); const G = Object.assign({ fps: 8, speck: .5 }, look.grain), k = Math.floor(t * G.fps + 1e-6), r = T.rnd(k + 11), A = look.wash;
    if (A && A.amount) { ctx.save(); ctx.globalCompositeOperation = 'soft-light'; ctx.fillStyle = T.alpha(A.colour, A.amount * 3); ctx.fillRect(0, 0, W, H); ctx.restore(); }
    ctx.save(); ctx.globalCompositeOperation = 'soft-light'; ctx.globalAlpha = look.sheet == null ? .45 : look.sheet; ctx.drawImage(sheet, 0, 0); ctx.restore(); if (o.vignette !== 0) { ctx.save(); ctx.globalAlpha = o.vignette == null ? 1 : o.vignette; ctx.globalCompositeOperation = 'multiply'; ctx.drawImage(vig, 0, 0); ctx.restore(); }
    ctx.save(); const ox = -Math.floor(r() * 512), oy = -Math.floor(r() * 512), tile = tiles[k % 3]; for (let y = oy; y < H; y += 512) for (let x = ox; x < W; x += 512) ctx.drawImage(tile, x, y); ctx.restore();
    if (G.speck) { ctx.fillStyle = `rgba(255,246,222,${.55 * G.speck})`; for (let i = 0; i < 9; i++) { const x = r() * W, y = r() * H, q = .8 + r() * 1.7; if (r() < .6) { ctx.beginPath(); ctx.ellipse(x, y, q, q * (.5 + r() * .5), r() * 3, 0, 7); ctx.fill(); } } }
  };
  // shots may be written in many files: TOON.shot({id, draw, cut}) and window.TIMES[id] = [t0, t1]; TOON.film({over}) then takes them all
  T.shot = s => { (T.shots = T.shots || []).push(s); return s; };
  T.film = function (F) {
    const TM = g.TIMES || {}; F = { ...F, shots: (F.shots || T.shots || []).map(s => TM[s.id] ? { ...s, t0: TM[s.id][0], t1: TM[s.id][1] } : s) };
    const cv = F.canvas || document.getElementById('c'), look = F.look || T.look || {}, ctx = cv.getContext('2d', { willReadFrequently: false }), shots = [...F.shots].sort((a, b) => a.t0 - b.t0), A = mk(), B = mk(), Q = mk(W + 320, H + 320); T.duration = F.duration || Math.max(...shots.map(s => s.t1)); T.shots = shots; T.look = look;
    const DUR = { cut: 0, iris: 1.9, wipe: .5, match: .4, push: .55 }, cutOf = s => { const c = typeof s.cut === 'object' && s.cut ? s.cut : { type: s.cut || 'cut' }; return { dur: c.through ? .8 : DUR[c.type] || 0, ...c }; };
    // the look of a shot may differ (a dream, bad years): shot.look = {vignette:{...}, light:{...}} is laid over the common one
    const one = (x, s, time) => { const t = time - s.t0, lk = s.look ? { ...look, ...s.look } : look; x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.fillStyle = (s.ground || '#cdbb95'); x.fillRect(0, 0, W, H); const S = T.stage(x, lk, t); S.time = time; S.shot = s; T.now = `${s.id} ${time.toFixed(1)} s`; s.draw(S, t, T.clamp(t / (s.t1 - s.t0))); S.flush(); S.top(); };
    const E = T.ease, INK = look.ink || '#17163a', far = (x, y) => Math.hypot(Math.max(x, W - x), Math.max(y, H - y));
    const ring = (x, X, Y, r) => { x.beginPath(); for (let j = 0; j <= 120; j++) { const a = j / 120 * 6.283185, w = Math.max(0, r) * (1 + .009 * Math.sin(3 * a + 1) + .005 * Math.sin(5 * a + 2.4)); x[j ? 'lineTo' : 'moveTo'](X + Math.cos(a) * w, Y + Math.sin(a) * w); } x.closePath(); };
    const iris = (x, X, Y, r, C) => { x.save(); ring(x, X, Y, r); x.rect(W, 0, -W, H); x.fillStyle = C; x.fill('evenodd'); if (r > 3) { ring(x, X, Y, r); x.lineWidth = Math.min(5, r * .2); x.strokeStyle = look.irisRing || '#efe2c4'; x.stroke(); } x.restore(); };
    // the closing half. p = seconds since it began, h = its length: 0.4 s to the small circle, the wait, 0.1 s to shut, 0.04 s black
    const shut = (x, X, Y, p, h, c) => { const R = far(X, Y) * 1.12, sm = c.small || 130, C = c.colour || INK, wait = h - .54; iris(x, X, Y, h < .7 ? R * (1 - E.io(T.clamp(p / h))) : p < .4 ? T.lerp(R, sm, E.io(p / .4)) : p < .4 + wait ? sm : sm * (1 - T.clamp((p - .4 - wait) / .1)), C); };
    function draw(time) {
      T.now = `${time.toFixed(1)} s`; if (g.TOON_SEEN) g.TOON_SEEN.length = 0;
      time = T.clamp(time, 0, T.duration - 1e-4); let i = 0; while (i < shots.length - 1 && time >= shots[i + 1].t0) i++; let a = shots[i], b = null, c = null;
      const nx = shots[i + 1], cn = nx && cutOf(nx), ca = cutOf(a); if (nx && cn.type !== 'cut' && time > nx.t0 - cn.dur / 2) { b = nx; c = cn; } else if (i && ca.type !== 'cut' && time < a.t0 + ca.dur / 2) { b = a; a = shots[i - 1]; c = ca; }
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.filter = 'none';
      if (!b) one(ctx, a, time); else {
        const k = T.clamp((time - b.t0) / c.dur + .5), K = T.ink(ctx, look); K.reset(1, 9); const [cx, cy] = c.at || [W / 2, H / 2], [dx, dy] = { l: [-1, 0], r: [1, 0], u: [0, -1], d: [0, 1] }[c.dir || 'l'], C = c.colour || look.ink || '#17163a';
        if (c.type === 'iris' && c.through) {                                // a porthole: the next shot opens inside the picture of the last one
          const [ex, ey] = c.at || [W / 2, H / 2], rr = far(ex, ey) * 1.12 * E.io(k); one(ctx, a, time); one(B.getContext('2d'), b, time); ctx.save(); ring(ctx, ex, ey, rr); ctx.clip(); ctx.drawImage(B, 0, 0); ctx.restore(); if (rr > 4) { ring(ctx, ex, ey, rr); ctx.lineWidth = 17; ctx.strokeStyle = C; ctx.stroke(); ctx.lineWidth = 9; ctx.strokeStyle = c.rim || '#e0b04a'; ctx.stroke(); }
        } else if (c.type === 'iris') {                                      // closes to a small circle round one thing, waits, shuts, black, opens on a point of the next shot
          const h = c.dur / 2, x = time - b.t0; if (x < 0) { one(ctx, a, time); shut(ctx, cx, cy, h + x, h, c); } else { const [ex, ey] = c.to || [cx, cy]; one(ctx, b, time); const o = h < .7 ? h : .6, z = h < .7 ? 0 : .02; iris(ctx, ex, ey, far(ex, ey) * 1.12 * E.io(T.clamp((x - z) / o)), C); }
        } else if (c.type === 'wipe') {                                       // an inked edge passes and leaves the next shot behind it
          one(ctx, a, time); one(B.getContext('2d'), b, time); const q = E.io(k), L = Math.abs(dx) ? W : H, sl = 120, p = -sl + (L + 2 * sl) * q, P = []; for (let j = 0; j <= 8; j++) { const v = j / 8, off = (v - .5) * 2 * sl * .8 + T.noise(j * .9, 6) * 14; P.push(Math.abs(dx) ? [dx > 0 ? p + off : W - p + off, v * H] : [v * W, dy > 0 ? p + off : H - p + off]); }
          ctx.save(); ctx.beginPath(); P.forEach((z, j) => ctx[j ? 'lineTo' : 'moveTo'](z[0], z[1])); if (dx) { const e = dx > 0 ? -300 : W + 300; ctx.lineTo(e, H + 5); ctx.lineTo(e, -5); } else { const e = dy > 0 ? -300 : H + 300; ctx.lineTo(W + 5, e); ctx.lineTo(-5, e); } ctx.closePath(); ctx.clip(); ctx.drawImage(B, 0, 0); ctx.restore(); if (k > 0 && k < 1) { K.stroke(P, { cm: 16, colour: C, smooth: true }); }
        } else if (c.type === 'push') {                                       // both pictures travel together, as if the camera swung over; smeared along the way
          one(A.getContext('2d'), a, time); one(B.getContext('2d'), b, time); const q = E.io(k), v = Math.max(0, 1 - Math.abs(k - .5) * 2.4), X = dx * W, Y = dy * H, n = v > .03 ? 8 : 1, st = .13 * v / 8, qx = Q.getContext('2d');
          // the smear in two passes: 8 fine steps, then 8 coarse ones = 64 places, so no comb can be seen
          qx.globalAlpha = 1; qx.clearRect(0, 0, Q.width, Q.height); for (let j = 0; j < n; j++) { const e = q + (n > 1 ? (j / 8 - .4375) * st : 0); qx.globalAlpha = 1 / (j + 1); qx.drawImage(A, 160 + X * e, 160 + Y * e); qx.drawImage(B, 160 + X * (e - 1), 160 + Y * (e - 1)); }
          for (let j = 0; j < n; j++) { const e = n > 1 ? (j - 3.5) * st : 0; ctx.globalAlpha = 1 / (j + 1); ctx.drawImage(Q, X * e - 160, Y * e - 160); } ctx.globalAlpha = 1;
        } else {                                                              // match: the camera goes in on a shape (at), a straight cut, the shape that lies there in the next shot (to) and out again. Never two pictures at once
          const s = k < .5 ? a : b, z = k < .5 ? Math.pow(k * 2, 2.2) : Math.pow(2 - k * 2, 2.2), [ex, ey] = c.to || [cx, cy], [px, py] = k < .5 ? [cx, cy] : [ex, ey], mx = T.lerp(px, (cx + ex) / 2, z), my = T.lerp(py, (cy + ey) / 2, z), Z = 1 + ((c.zoom || 1.35) - 1) * z;
          one(B.getContext('2d'), s, time); ctx.imageSmoothingQuality = 'high'; ctx.drawImage(B, T.clamp(mx - px * Z, W - W * Z, 0), T.clamp(my - py * Z, H - H * Z, 0), W * Z, H * Z);
        }
      }
      { const last = shots[shots.length - 1], e = F.end || last.end; if (e && !b && a === last) { const h = e.dur || 1, p = time - (T.duration - h); if (p > 0) shut(ctx, ...(e.at || [W / 2, H / 2]), p, h, e); } }
      if (F.over) { const S = T.stage(ctx, look, time); S.time = time; F.over(S, time); S.flush(); S.top(); }
      T.paper(ctx, look, time, { vignette: (b && T.clamp((time - b.t0) / c.dur + .5) > .5 ? b : a).vignette });
    }
    g.draw = draw; return draw;
  };
  // two-line helper: the shot and its local time at a second of the film (for sounds and checks)
  T.shotAt = time => { let i = 0; while (i < T.shots.length - 1 && time >= T.shots[i + 1].t0) i++; return T.shots[i]; };
})(window);
