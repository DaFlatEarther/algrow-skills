/* 01_soft.js - the clean pen for big drawings and things: even outline in the ink of the look, soft gradients, long soft light strips, thin fold lines.
   Needs ink.js. Works on K (the pen of ink.js) but paints with the canvas itself. Units = the units of K. Pure functions. */
(function (g) {
  const T = g.TOON = g.TOON || {}, { clamp, lerp } = T, PI = Math.PI;
  const S = T.soft = {};
  S.INK = (T.look || {}).ink || '#202020'; S.LINE = (T.look || {}).line2 || S.INK;
  const sm = S.sm = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
  // width of the outline in units. fixed in a close-up: K.softPx (pixels); else the measured rule of the team: 1.9 * s^.7 pixels
  S.lw = (K, w = 1) => { if (K.softPx) return K.softPx / K.ds * w; const over = K.over || 1, s = K.ds / over; return Math.max(1.1, 1.9 * Math.pow(s, .7)) * w * over / K.ds; };
  const col = (K, c) => K.c(c);

  /* ---------- outlines */
  // smooth closed or open curve through points -> dense points. A point [x,y,1] stays a corner
  S.curve = (pts, closed = true, N = 10) => {
    const n = pts.length, at = i => closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)], out = [];
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const p1 = at(i), p2 = at(i + 1), p0 = p1[2] === 1 ? p1 : at(i - 1), p3 = p2[2] === 1 ? p2 : at(i + 2);
      // centripetal: no loops where points lie close together
      const d1 = Math.sqrt(Math.hypot(p1[0] - p0[0], p1[1] - p0[1])) || 1e-3, d2 = Math.sqrt(Math.hypot(p2[0] - p1[0], p2[1] - p1[1])) || 1e-3, d3 = Math.sqrt(Math.hypot(p3[0] - p2[0], p3[1] - p2[1])) || 1e-3;
      const t = [0, 1].map(j => { let m1 = (p2[j] - p0[j]) / (d1 + d2) - (p1[j] - p0[j]) / d1, m2 = (p3[j] - p1[j]) / (d2 + d3); m1 = ((p1[j] - p0[j]) / d1 - (p2[j] - p0[j]) / (d1 + d2) + (p2[j] - p1[j]) / d2) * d2; m2 = ((p2[j] - p1[j]) / d2 - (p3[j] - p1[j]) / (d2 + d3) + (p3[j] - p2[j]) / d3) * d2; if (d1 <= 1e-3) m1 = (p2[j] - p1[j]); if (d3 <= 1e-3) m2 = (p2[j] - p1[j]); return [m1, m2]; });
      for (let k = 0; k < N; k++) { const u = k / N, u2 = u * u, u3 = u2 * u; out.push([0, 1].map(j => (2 * u3 - 3 * u2 + 1) * p1[j] + (u3 - 2 * u2 + u) * t[j][0] + (-2 * u3 + 3 * u2) * p2[j] + (u3 - u2) * t[j][1])); }
    }
    if (!closed) out.push([pts[n - 1][0], pts[n - 1][1]]); return out;
  };
  const poly = (P, pts, close = true) => { P.moveTo(pts[0][0], pts[0][1]); for (let i = 1; i < pts.length; i++) P.lineTo(pts[i][0], pts[i][1]); if (close) P.closePath(); };
  // anything -> Path2D: a Path2D, an svg string, points (smooth:true by default), or a list of tubes / paths (their union)
  S.path = (d, o = {}) => {
    if (d instanceof Path2D) return d; if (typeof d === 'string') return new Path2D(d); const P = new Path2D();
    if (d.tube) return d.path; if (Array.isArray(d) && d[0] && (d[0] instanceof Path2D || d[0].tube)) { for (const x of d) P.addPath(S.path(x)); return P; }
    poly(P, o.smooth === false ? d : S.curve(d, o.closed !== false), o.closed !== false); return P;
  };
  // area with one direction of turning, so that several of them add up (nonzero = union)
  const area = pts => { let a = 0; for (let i = 0, n = pts.length; i < n; i++) { const p = pts[i], q = pts[(i + 1) % n]; a += p[0] * q[1] - q[0] * p[1]; } return a; };
  S.cw = pts => area(pts) < 0 ? pts.slice().reverse() : pts;
  S.hull = ps => { ps = ps.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const h = [], half = l => { const s = h.length; for (const p of l) { while (h.length >= s + 2) { const a = h[h.length - 2], b = h[h.length - 1]; if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) <= 0) h.pop(); else break; } h.push(p); } h.pop(); }; half(ps); half(ps.reverse()); return h; };

  /* ---------- a tube: a soft limb through circles [x,y,r]. Its edge is the envelope of the circles.
     -> {tube, path, S:[[x,y,r],..] dense, L, R: edges (L = left of the direction), at(u), nor(u)} */
  S.tube = (cs, o = {}) => {
    const n = cs.length, N = o.fine || 7, D = [];
    if (o.dense) D.push(...cs); else if (n === 1) D.push(cs[0]); else {
      const c = S.curve(cs.map(q => [q[0], q[1]]), false, N); for (let i = 0; i < c.length; i++) { const f = i / N, a = Math.min(n - 2, Math.floor(f)), u = f - a, p = i => cs[clamp(i, 0, n - 1)][2], r0 = p(a - 1), r1 = p(a), r2 = p(a + 1), r3 = p(a + 2); let r = .5 * (2 * r1 + (r2 - r0) * u + (2 * r0 - 5 * r1 + 4 * r2 - r3) * u * u + (3 * r1 - r0 - 3 * r2 + r3) * u * u * u); r = clamp(r, Math.min(r1, r2) * .94, Math.max(r1, r2) * 1.06); D.push([c[i][0], c[i][1], Math.max(.01, r)]); }
    }
    const P = new Path2D(), L = [], R = [], m = D.length;
    for (let i = 0; i < m; i++) {
      const [x, y, r] = D[i], a = D[Math.max(0, i - 1)], b = D[Math.min(m - 1, i + 1)]; P.moveTo(x + r, y); P.arc(x, y, r, 0, 2 * PI);
      const dx = b[0] - a[0], dy = b[1] - a[1], q = Math.hypot(dx, dy) || 1, k = clamp((b[2] - a[2]) / q, -.95, .95), w = Math.sqrt(1 - k * k), tx = dx / q, ty = dy / q;   // the tangent point leans when the radius changes
      L.push([x + (ty * w - tx * k) * r, y + (-tx * w - ty * k) * r]); R.push([x + (-ty * w - tx * k) * r, y + (tx * w - ty * k) * r]);
    }
    for (let i = 1; i < m; i++) poly(P, S.cw([L[i - 1], L[i], R[i], R[i - 1]]));
    const t = { tube: true, path: P, S: D, L, R }; t.at = u => { const f = clamp(u) * (m - 1), i = Math.min(m - 2, Math.floor(f)), k = f - i; return m < 2 ? D[0] : [0, 1, 2].map(j => lerp(D[i][j], D[i + 1][j], k)); };
    t.dir = u => { const a = t.at(Math.max(0, u - .02)), b = t.at(Math.min(1, u + .02)); return Math.atan2(b[1] - a[1], b[0] - a[0]); };
    // piece of an edge as points: side 'L'|'R', from u0 to u1, inset = share of the radius towards the middle
    t.edge = (side, u0, u1, inset = 0) => { const E = side === 'L' ? L : R, q = [], M = 26; for (let i = 0; i <= M; i++) { const f = clamp(lerp(u0, u1, i / M)) * (m - 1), a = Math.min(m - 2, Math.floor(f)), k = f - a; const e = [lerp(E[a][0], E[a + 1][0], k), lerp(E[a][1], E[a + 1][1], k)], c = [lerp(D[a][0], D[a + 1][0], k), lerp(D[a][1], D[a + 1][1], k)]; q.push([lerp(e[0], c[0], inset), lerp(e[1], c[1], inset)]); } return q; };
    // the part of the tube from u0 to u1 as a path of its own
    t.part = (u0, u1) => { const a = Math.round(clamp(u0) * (m - 1)), b = Math.round(clamp(u1) * (m - 1)); return S.tube(D.slice(a, Math.max(a + 1, b + 1)), { dense: true }); };
    return t;
  };

  /* ---------- painting */
  // several shapes as ONE body: first all of them a little fatter in ink, then all of them in colour. No seam, no gap
  S.ink = (K, shapes, w = 1, colour) => { const c = K.ctx, l = S.lw(K, w) * 2; c.save(); c.strokeStyle = c.fillStyle = col(K, colour || S.INK); c.lineWidth = l; c.lineJoin = 'round'; c.lineCap = 'round'; for (const s of [].concat(shapes)) { const P = S.path(s); c.stroke(P); c.fill(P); } c.restore(); };
  S.fill = (K, shapes, colour) => { const c = K.ctx; c.fillStyle = typeof colour === 'string' ? col(K, colour) : colour; for (const s of [].concat(shapes)) c.fill(S.path(s)); };
  S.clip = (K, shape, fn) => { const c = K.ctx; c.save(); c.clip(S.path(shape)); fn(K); c.restore(); };
  // the whole thing: outline outside the form, colour, soft tones inside. o: {fill, w, line, inside(K)}
  S.form = (K, shapes, o = {}) => { shapes = [].concat(shapes); if (o.line !== false) S.ink(K, shapes, o.w || 1, o.line); if (o.fill) S.fill(K, shapes, o.fill); if (o.inside) S.clip(K, shapes, o.inside); };
  // soft spot
  S.spot = (K, x, y, r, colour, a = 1, o = {}) => { const c = K.ctx; c.save(); c.translate(x, y); if (o.rot) c.rotate(o.rot); c.scale(1, o.flat || 1); const G = c.createRadialGradient(0, 0, 0, 0, 0, r), C = col(K, colour); const st = o.hard || 0; G.addColorStop(0, T.alpha(C, a)); if (st) G.addColorStop(st, T.alpha(C, a)); for (const [p, q] of [[.25, .86], [.5, .5], [.75, .14], [1, 0]]) G.addColorStop(st + (1 - st) * p, T.alpha(C, a * q)); c.fillStyle = G; c.fillRect(-r, -r, 2 * r, 2 * r); c.restore(); };
  // paints only the blurred image of what fn draws (the thing itself lies far outside): one soft layer without bands. blur in units
  S.soft = (K, blur, colour, a, fn) => { const c = K.ctx, m = c.getTransform(), F = 30000; c.save(); c.shadowColor = T.alpha(col(K, colour), a); c.shadowBlur = Math.max(0, blur * K.ds * 2); c.shadowOffsetX = F; c.shadowOffsetY = 0; c.setTransform(m.a, m.b, m.c, m.d, m.e - F, m.f); c.fillStyle = c.strokeStyle = '#000'; fn(c); c.restore(); };
  // a long soft strip of light or shade along points, thinner towards its ends. soft 0 = hard edge .. 1. fade = share of the length in which it thins out
  S.strip = (K, pts, w, colour, a = .5, o = {}) => {
    const soft = o.soft == null ? 1 : o.soft, P = o.dense ? pts : S.curve(pts, false, 8), n = P.length, fade = o.fade == null ? .25 : o.fade, L = [0]; for (let i = 1; i < n; i++) L.push(L[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1])); const len = L[n - 1]; if (len < 1e-6) return;
    const A = [], B = []; for (let i = 0; i < n; i++) { const p = P[Math.max(0, i - 1)], q = P[Math.min(n - 1, i + 1)], dx = q[0] - p[0], dy = q[1] - p[1], m = Math.hypot(dx, dy) || 1, u = Math.min(L[i], len - L[i]) / len, e = fade ? Math.sin(Math.min(1, u / fade) * PI / 2) : 1, h = w * (1 - .42 * soft) / 2 * e; A.push([P[i][0] - dy / m * h, P[i][1] + dx / m * h]); B.push([P[i][0] + dy / m * h, P[i][1] - dx / m * h]); }
    const Q = new Path2D(); poly(Q, [...A, ...B.reverse()]); if (soft < .02) { const c = K.ctx; c.fillStyle = T.alpha(col(K, colour), a); c.fill(Q); return; } S.soft(K, w * .17 * soft, colour, a, c => c.fill(Q));
  };
  // tone at one edge that dies away inwards: fill the form with `shade` first, then the form again and again a step further, in `base`: the shade stays at one edge
  S.ramp = (K, shapes, base, shade, dx, dy, o = {}) => {
    const c = K.ctx, P = shapes instanceof Path2D ? shapes : S.path([].concat(shapes)), d = Math.hypot(dx, dy), n = o.n || Math.max(4, Math.min(20, Math.ceil(d * K.ds / 2.5))), one = 1 - Math.pow(.02, 1 / n);
    c.save(); c.clip(P); c.fillStyle = col(K, shade); c.fill(P); c.fillStyle = T.alpha(col(K, base), one); for (let i = 0; i < n; i++) { const k = (i + .3) / n; c.save(); c.translate(dx * k, dy * k); c.fill(P); c.restore(); } c.restore();
  };
  // a thin line that swells and dies away (folds, toes, creases). w = weight against the outline
  S.pen = (K, pts, o = {}) => {
    const c = K.ctx, P = o.dense ? pts : S.curve(pts, false, 10), n = P.length, h = (o.cm || S.lw(K, o.w == null ? .5 : o.w)) / 2, L = []; if (h * K.ds < .05) return; let len = 0; for (let i = 0; i < n; i++) { if (i) len += Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); L.push(len); } if (len < 1e-6) return;
    const tp = o.taper === undefined ? 'both' : o.taper, a = [], b = []; for (let i = 0; i < n; i++) { const p = P[Math.max(0, i - 1)], q = P[Math.min(n - 1, i + 1)], dx = q[0] - p[0], dy = q[1] - p[1], m = Math.hypot(dx, dy) || 1, u = L[i] / len; let w = h; const e = o.end || .35; if (tp === 'both') w *= Math.min(1, .12 + Math.sin(Math.min(1, Math.min(u, 1 - u) / e) * PI / 2)); else if (tp === 'end') w *= Math.min(1, .08 + Math.sin(Math.min(1, (1 - u) / e) * PI / 2)); else if (tp === 'start') w *= Math.min(1, .08 + Math.sin(Math.min(1, u / e) * PI / 2)); a.push([P[i][0] - dy / m * w, P[i][1] + dx / m * w]); b.push([P[i][0] + dy / m * w, P[i][1] - dx / m * w]); }
    c.save(); if (o.alpha != null) c.globalAlpha *= o.alpha; c.fillStyle = col(K, o.colour || S.INK); c.beginPath(); c.moveTo(a[0][0], a[0][1]); for (const p of a) c.lineTo(p[0], p[1]); const r1 = Math.hypot(a[n - 1][0] - b[n - 1][0], a[n - 1][1] - b[n - 1][1]) / 2, r0 = Math.hypot(a[0][0] - b[0][0], a[0][1] - b[0][1]) / 2; c.arc(P[n - 1][0], P[n - 1][1], r1, Math.atan2(a[n - 1][1] - P[n - 1][1], a[n - 1][0] - P[n - 1][0]), Math.atan2(b[n - 1][1] - P[n - 1][1], b[n - 1][0] - P[n - 1][0]), true); for (let i = n - 1; i >= 0; i--) c.lineTo(b[i][0], b[i][1]); c.arc(P[0][0], P[0][1], r0, Math.atan2(b[0][1] - P[0][1], b[0][0] - P[0][0]), Math.atan2(a[0][1] - P[0][1], a[0][0] - P[0][0]), true); c.closePath(); c.fill(); c.restore();
  };
  S.lin = (K, x0, y0, x1, y1, stops) => { const G = K.ctx.createLinearGradient(x0, y0, x1, y1); stops.forEach((s, i) => Array.isArray(s) ? G.addColorStop(s[0], col(K, s[1])) : G.addColorStop(i / (stops.length - 1), col(K, s))); return G; };
  S.rrect = (x, y, w, h, r) => { const P = new Path2D(), q = Math.min(r, w / 2, h / 2); P.roundRect(x, y, w, h, q); return P; };
  S.ell = (x, y, a, b = a, rot = 0) => { const P = new Path2D(); P.ellipse(x, y, a, b, rot, 0, 2 * PI); return P; };
  // clean letters: one line, straight, fitted. size = height of the capitals
  S.text = (K, str, x, y, o = {}) => {
    const c = K.ctx, base = 100; c.save(); c.font = `${o.weight || 800} ${base}px ${o.font || "'Segoe UI','Nunito','Trebuchet MS',sans-serif"}`; const cap = c.measureText('H').actualBoundingBoxAscent || 70; if (o.track) c.letterSpacing = o.track * base + 'px'; const w = c.measureText(str).width - (o.track ? o.track * base : 0); let k = (o.size || 2) / cap; if (o.fit && w * k > o.fit) k = o.fit / w;
    const X = o.align === 'left' ? x : o.align === 'right' ? x - w * k : x - w * k / 2; c.translate(X, y); c.scale(k, k); c.textBaseline = 'alphabetic'; c.fillStyle = typeof o.colour === 'object' ? o.colour : col(K, o.colour || S.INK); c.fillText(str, 0, 0); if (o.bold) { c.lineWidth = o.bold; c.lineJoin = 'round'; c.strokeStyle = c.fillStyle; c.strokeText(str, 0, 0); } c.restore(); return w * k;
  };
})(typeof window === 'undefined' ? globalThis : window);
