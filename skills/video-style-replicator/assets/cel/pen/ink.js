/* ink.js - drawing in hand-inked shapes on a 2D canvas. Units: 1 = 1 cm, y down. Pure functions: no Math.random, no timers.
   K = TOON.ink(ctx, look)          K.s = pixels per unit now, K.ds the same for the canvas (K.group keeps both right; no ctx.scale of your own)
   Line width is a WEIGHT (w: 1 = the outline of the look, .5 = inner detail), almost constant on screen; `cm` gives a stroke a real width. */
(function (g) {
  const T = g.TOON = g.TOON || {};
  // ---------- numbers that never change between two runs
  T.rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  T.hash = s => { s = String(s); let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return (h >>> 0) % 1000003; };
  const TAB = new Float32Array(4096); { const r = T.rnd(77); for (let i = 0; i < 4096; i++) TAB[i] = r() * 2 - 1; }
  const noise = T.noise = (u, seed = 0) => { const i = Math.floor(u), f = u - i, k = f * f * (3 - 2 * f), a = TAB[(i + seed * 139) & 4095], b = TAB[(i + 1 + seed * 139) & 4095]; return a + (b - a) * k; };
  const clamp = T.clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = T.lerp = (a, b, k) => a + (b - a) * k;
  T.ease = {
    lin: x => clamp(x), in: x => { x = clamp(x); return x * x * x; }, out: x => { x = 1 - clamp(x); return 1 - x * x * x; },
    io: x => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2; },
    back: x => { x = clamp(x) - 1; return 1 + 2.7 * x * x * x + 1.7 * x * x; },                                   // goes past the end, comes back
    antic: x => { x = clamp(x); return x * x * (2.7 * x - 1.7); },                                                 // pulls back first
    settle: x => { x = clamp(x); return x >= 1 ? 1 : 1 - Math.exp(-6.2 * x) * Math.cos(x * 13); },                 // a spring that comes to rest
    hold: x => x >= 1 ? 1 : 0,
  };
  // [[t0,v0],[t1,v1,ease],...] -> value at t. Values: numbers, arrays of numbers, '#colours', or anything else (steps)
  T.key = (t, ks) => {
    if (t <= ks[0][0]) return ks[0][1];
    for (let i = 1; i < ks.length; i++) if (t < ks[i][0]) {
      const [t0, a] = ks[i - 1], [t1, b, e] = ks[i], f = typeof e === 'function' ? e : T.ease[e || 'io'], k = f((t - t0) / (t1 - t0));
      if (typeof b === 'number') return a + (b - a) * k; if (Array.isArray(b)) return b.map((v, j) => typeof v === 'number' ? a[j] + (v - a[j]) * k : k < 1 ? a[j] : v);
      if (typeof b === 'string' && b[0] === '#' && a[0] === '#') return T.mix(a, b, k); return k < 1 ? a : b;
    }
    return ks[ks.length - 1][1];
  };
  // ---------- colours
  const PC = new Map(), rgb = T.rgb = c => {
    let v = PC.get(c); if (v) return v; const P = (T.look && T.look.pal) || {}; if (P[c]) return rgb(P[c]);                 // names of the palette work everywhere
    if (c[0] === '#') { const h = c.length < 6 ? c.slice(1).split('').map(x => x + x).join('') : c.slice(1); v = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); v.push(h.length > 6 ? parseInt(h.slice(6, 8), 16) / 255 : 1); }
    else { v = (c.match(/[\d.]+/g) || [0, 0, 0]).map(Number); if (v.length < 4) v.push(1); }
    PC.set(c, v); return v;
  };
  const css = v => v[3] >= 1 ? '#' + ((1 << 24) + (Math.round(v[0]) << 16) + (Math.round(v[1]) << 8) + Math.round(v[2])).toString(16).slice(1) : `rgba(${v[0] | 0},${v[1] | 0},${v[2] | 0},${+v[3].toFixed(3)})`;
  const MC = new Map();
  T.mix = (a, b, k) => { const id = a + b + (k * 200 | 0); let r = MC.get(id); if (r) return r; const x = rgb(a), y = rgb(b); r = css(x.map((v, i) => v + (y[i] - v) * k)); if (MC.size > 40000) MC.clear(); MC.set(id, r); return r; };
  T.dark = (c, k = .22, to = '#1b1440') => T.mix(c, to, k);                // a shade goes to a cool dark, never to black
  T.pale = (c, k = .22, to = '#fff1cf') => T.mix(c, to, k);                // a light goes to a warm cream
  T.alpha = (c, a) => { const v = rgb(c); return css([v[0], v[1], v[2], v[3] * a]); };
  // ---------- paths -> dense points. A path = {p:[x,y,x,y,...], corner:Uint8Array, closed}
  const DC = new Map();
  function parse(d) {
    let r = DC.get(d); if (r) return r;
    const tk = d.match(/[a-zA-Z]|-?(?:\d*\.\d+|\d+\.?)(?:e-?\d+)?/g) || [], subs = []; let i = 0, x = 0, y = 0, sx = 0, sy = 0, cmd = '', lx = 0, ly = 0, cur = null; const n = () => +tk[i++];
    const start = () => { cur = { p: [x, y], closed: false }; subs.push(cur); }, line = (a, b) => { cur.p.push(a, b); x = a; y = b; };
    const cub = (x1, y1, x2, y2, x3, y3) => { const L = Math.hypot(x1 - x, y1 - y) + Math.hypot(x2 - x1, y2 - y1) + Math.hypot(x3 - x2, y3 - y2), N = clamp(Math.ceil(Math.sqrt(L) * 2.2), 6, 30); for (let k = 1; k <= N; k++) { const t = k / N, u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, e = t * t * t; cur.p.push(a * x + b * x1 + c * x2 + e * x3, a * y + b * y1 + c * y2 + e * y3); } lx = x2; ly = y2; x = x3; y = y3; };
    const arc = (rx, ry, phi, la, sw, x2, y2) => {
      if (!rx || !ry) return line(x2, y2); phi *= Math.PI / 180; const c = Math.cos(phi), s = Math.sin(phi), dx = (x - x2) / 2, dy = (y - y2) / 2, a = c * dx + s * dy, b = -s * dx + c * dy; let l = a * a / rx / rx + b * b / ry / ry; if (l > 1) { l = Math.sqrt(l); rx *= l; ry *= l; }
      const q = Math.sqrt(Math.max(0, (rx * rx * ry * ry - rx * rx * b * b - ry * ry * a * a) / (rx * rx * b * b + ry * ry * a * a))) * (la === sw ? -1 : 1), cx = q * rx * b / ry, cy = -q * ry * a / rx, X = c * cx - s * cy + (x + x2) / 2, Y = s * cx + c * cy + (y + y2) / 2;
      const t0 = Math.atan2((b - cy) / ry, (a - cx) / rx); let dt = Math.atan2((-b - cy) / ry, (-a - cx) / rx) - t0; if (sw && dt < 0) dt += 2 * Math.PI; if (!sw && dt > 0) dt -= 2 * Math.PI; const N = Math.max(4, Math.ceil(Math.abs(dt) * 7));
      for (let k = 1; k <= N; k++) { const t = t0 + dt * k / N, u = rx * Math.cos(t), v = ry * Math.sin(t); cur.p.push(X + c * u - s * v, Y + s * u + c * v); } x = x2; y = y2;
    };
    while (i < tk.length) {
      if (/[a-zA-Z]/.test(tk[i])) cmd = tk[i++]; const C = cmd.toUpperCase(), R = cmd !== C, ox = R ? x : 0, oy = R ? y : 0;
      if (C === 'M') { x = n() + ox; y = n() + oy; sx = x; sy = y; start(); cmd = R ? 'l' : 'L'; lx = x; ly = y; }
      else if (C === 'Z') { cur.closed = true; x = sx; y = sy; if (i < tk.length && !/[mM]/.test(tk[i])) start(); }
      else if (C === 'L') line(n() + ox, n() + oy); else if (C === 'H') line(n() + ox, y); else if (C === 'V') line(x, n() + oy);
      else if (C === 'C') { const a = n() + ox, b = n() + oy, c = n() + ox, e = n() + oy; cub(a, b, c, e, n() + ox, n() + oy); }
      else if (C === 'S') { const a = 2 * x - lx, b = 2 * y - ly, c = n() + ox, e = n() + oy; cub(a, b, c, e, n() + ox, n() + oy); }
      else if (C === 'Q' || C === 'T') { const a = C === 'Q' ? n() + ox : 2 * x - lx, b = C === 'Q' ? n() + oy : 2 * y - ly, X = n() + ox, Y = n() + oy; cub(x + (a - x) * 2 / 3, y + (b - y) * 2 / 3, X + (a - X) * 2 / 3, Y + (b - Y) * 2 / 3, X, Y); lx = a; ly = b; }
      else if (C === 'A') { const rx = n(), ry = n(), ph = n(), la = n(), sw = n(); arc(rx, ry, ph, la, sw, n() + ox, n() + oy); } else i++;
      if (!'CSQT'.includes(C)) { lx = x; ly = y; }
    }
    r = subs.filter(s => s.p.length > 2).map(s => flag(s)); if (DC.size > 6000) DC.clear(); DC.set(d, r); return r;
  }
  function flag(s) {                                                      // where the line turns sharply: there the hand lifts and starts again
    let p = s.p, n = p.length / 2; if (s.closed && n > 2 && Math.hypot(p[0] - p[2 * n - 2], p[1] - p[2 * n - 1]) < 1e-3) { p = p.slice(0, -2); n--; }
    const c = new Uint8Array(n); for (let i = 0; i < n; i++) { if (!s.closed && (i === 0 || i === n - 1)) continue; const a = (i + n - 1) % n, b = (i + 1) % n, ux = p[2 * i] - p[2 * a], uy = p[2 * i + 1] - p[2 * a + 1], vx = p[2 * b] - p[2 * i], vy = p[2 * b + 1] - p[2 * i + 1], q = ux * vx + uy * vy; if (q <= 0 || q * q < .662 * (ux * ux + uy * uy) * (vx * vx + vy * vy)) c[i] = 1; }
    return { p, corner: c, closed: s.closed };
  }
  T.path = (pts, o = {}) => {                                              // points | 'svg path' -> list of dense paths
    if (typeof pts === 'string') return parse(pts); const closed = o.closed !== false; const n = pts.length;
    if (!o.smooth || n < 3) { const p = []; for (const q of pts) p.push(q[0], q[1]); return [{ p, closed }]; }
    const p = [], at = i => closed ? pts[(i + n) % n] : pts[clamp(i, 0, n - 1)], N = o.fine || 8;                 // Catmull-Rom; a point [x,y,1] stays a corner
    for (let i = 0; i < (closed ? n : n - 1); i++) { const p1 = at(i), p2 = at(i + 1), p0 = p1[2] ? p1 : at(i - 1), p3 = p2[2] ? p2 : at(i + 2); for (let k = 0; k < N; k++) { const t = k / N, t2 = t * t, t3 = t2 * t; p.push(...[0, 1].map(j => .5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t3))); } }
    if (!closed) p.push(pts[n - 1][0], pts[n - 1][1]); return [{ p, closed }];
  };
  const box = subs => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const s of subs) for (let i = 0; i < s.p.length; i += 2) { const x = s.p[i], y = s.p[i + 1]; if (x < a) a = x; if (x > c) c = x; if (y < b) b = y; if (y > d) d = y; } return [a, b, c, d]; };
  // ---------- one stroke of the pen: a ribbon whose middle wanders and whose width breathes
  function pen(ctx, p, i0, n, total, hw, s, seed, o) {                      // p flat points, from i0, n points (wrapping), hw half width in units
    const L = [0]; for (let k = 1; k < n; k++) { const a = 2 * ((i0 + k - 1) % total), b = 2 * ((i0 + k) % total); L.push(L[k - 1] + Math.hypot(p[b] - p[a], p[b + 1] - p[a + 1])); }
    const len = L[n - 1]; if (len < 1e-6) return; const px = len * s, m = clamp(Math.ceil(px / o.step), 2, 420), ov = (o.over || 0) / s, wl = o.wave / s, amp = Math.min(o.amp / s, len * .06), lx = [], ly = [], rx = [], ry = [], tp = o.taper || 0; let k = 1;
    const X = [], Y = [];
    for (let j = 0; j <= m; j++) { const d = len * j / m; while (k < n - 1 && L[k] < d) k++; const f = (d - L[k - 1]) / (L[k] - L[k - 1] || 1), a = 2 * ((i0 + k - 1) % total), b = 2 * ((i0 + k) % total); X.push(p[a] + (p[b] - p[a]) * f); Y.push(p[a + 1] + (p[b + 1] - p[a + 1]) * f); }
    for (let j = 0; j <= m; j++) {
      const a = Math.max(0, j - 1), b = Math.min(m, j + 1); let tx = X[b] - X[a], ty = Y[b] - Y[a]; const q = Math.hypot(tx, ty) || 1; tx /= q; ty /= q; const d = len * j / m, u = j / m, e = Math.min(1, Math.min(u, 1 - u) * 6), w = (noise(d / wl, seed) + .55 * noise(d / wl * 2.7 + 40, seed + 9)) * amp * (o.loop ? 1 : .35 + .65 * e);
      let x = X[j] - ty * w, y = Y[j] + tx * w; if (j === 0 && ov) { x -= tx * ov * (.6 + .6 * TAB[(seed * 7) & 4095]); y -= ty * ov * (.6 + .6 * TAB[(seed * 7) & 4095]); } if (j === m && ov) { x += tx * ov * (.6 + .6 * TAB[(seed * 11 + 5) & 4095]); y += ty * ov * (.6 + .6 * TAB[(seed * 11 + 5) & 4095]); }
      let h = hw * (1 + o.breathe * (noise(d / wl * .8 + 9.3, seed + 3) + .6 * noise(d / wl * 2.2 + 70, seed + 4))); if (tp === true || tp === 'both') h *= Math.pow(Math.sin(Math.PI * clamp(u, .02, .98)), .6); else if (tp === 'end') h *= Math.pow(1 - u, .75) + .04; else if (tp === 'start') h *= Math.pow(u, .75) + .04; else if (!o.loop) h *= .82 + .18 * e;
      lx.push(x - ty * h); ly.push(y + tx * h); rx.push(x + ty * h); ry.push(y - tx * h);
    }
    ctx.moveTo(lx[0], ly[0]); for (let j = 1; j <= m; j++) ctx.lineTo(lx[j], ly[j]);
    const cap = (ax, ay, bx, by) => { const cx = (ax + bx) / 2, cy = (ay + by) / 2, r = Math.hypot(ax - bx, ay - by) / 2, t = Math.atan2(ay - cy, ax - cx); if (r * s > .4) ctx.arc(cx, cy, r, t, t + Math.PI, true); else ctx.lineTo(bx, by); };
    cap(lx[m], ly[m], rx[m], ry[m]); for (let j = m; j >= 0; j--) ctx.lineTo(rx[j], ry[j]); cap(rx[0], ry[0], lx[0], ly[0]);
  }
  const SIDE = { r: [1, 0], l: [-1, 0], b: [0, 1], t: [0, -1] };

  T.ink = function (ctx, look) {
    const LN = Object.assign({ px: 4.6, ref: 3, pow: .45, min: 1.2, max: 9, amp: .8, wave: 60, breathe: .2, over: 1.6, step: 7 }, look && look.line);
    const K = { ctx, retarget: c => { ctx = K.ctx = c; }, look: look || {}, s: 1, ds: 1, map: null, M: null, seed: 0, n: 0, grey: 0, haze: 0, hazeTo: '#efe3c8', soft: 0, boil: 0, heavy: 1, words: 0 };
    { const m = ctx.getTransform ? ctx.getTransform() : null; if (m) K.s = K.ds = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c)) || 1; }
    K.reset = (s, seed = 0) => { K.s = K.ds = s; K.map = K.M = null; K.seed = seed; K.n = 0; return K; };
    const seedOf = o => (o.seed != null ? T.hash(o.seed) : K.seed * 977 + K.n++) + K.boil * 5003;
    // the colour that reaches the paper: palette names, the grey of bad years, the haze of distance
    const cc = new Map(); K.c = c => { if (!c || typeof c !== 'string') return c; const id = c + '|' + K.grey + '|' + K.haze; let r = cc.get(id); if (r) return r; r = (K.look.pal && K.look.pal[c]) || c; if (r[0] !== '#' && r[0] !== 'r') return r; if (K.grey) { const v = rgb(r), y = (v[0] * .3 + v[1] * .55 + v[2] * .15), G = K.look.greys || ['#23262e', '#e9e8e2'], a = rgb(G[0]), b = rgb(G[1]), q = clamp((y - 20) / 215); r = css(v.map((x, i) => i < 3 ? x + (a[i] + (b[i] - a[i]) * q - x) * K.grey : x)); } if (K.haze) { const al = rgb(r)[3]; r = T.mix(al < 1 ? css([...rgb(r).slice(0, 3), 1]) : r, K.hazeTo, K.haze); if (al < 1) r = T.alpha(r, al); } if (cc.size > 5000) cc.clear(); cc.set(id, r); return r; };
    K.px = (w = 1) => clamp(LN.px * Math.pow(K.s / LN.ref, LN.pow) * (1 - .45 * K.soft), LN.min, LN.max) * w * K.heavy;                 // pixels of a line of weight w here
    // on a plane in space (wall, floor) K.map(u, v) -> [X, Y, px per cm] or null behind the camera: every point goes through it, so the perspective is true and the line keeps its weight
    const at = K.at = (x, y) => { const m = K.M; return m ? K.map(m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]) : K.map(x, y); };
    const m0 = 12; function space(subs) {
      const out = []; let sm = 0, n = 0, x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const s of subs) {
        const N = s.p.length / 2, P = []; let lost = false; for (let i = 0; i < N; i++) { const q = at(s.p[2 * i], s.p[2 * i + 1]); if (q) { sm += q[2]; n++; if (q[0] < x0) x0 = q[0]; if (q[0] > x1) x1 = q[0]; if (q[1] < y0) y0 = q[1]; if (q[1] > y1) y1 = q[1]; } else { lost = true; x0 = y0 = -1e9; x1 = y1 = 1e9; } P.push(q); }
        if (!lost) { out.push({ p: P.flatMap(q => [q[0], q[1]]), corner: s.corner, closed: s.closed }); continue; }
        const p = [], L = s.closed ? N : N - 1; for (let i = 0; i < L; i++) { const j = (i + 1) % N, a = P[i], b = P[j]; if (a) p.push(a[0], a[1]); if (!a !== !b) { let lo = a ? 0 : 1, hi = a ? 1 : 0, q = a || b; for (let k = 0; k < 14; k++) { const m = (lo + hi) / 2, z = at(s.p[2 * i] + (s.p[2 * j] - s.p[2 * i]) * m, s.p[2 * i + 1] + (s.p[2 * j + 1] - s.p[2 * i + 1]) * m); if (z) { lo = m; q = z; } else hi = m; } p.push(q[0], q[1]); } } if (!s.closed && P[N - 1]) p.push(P[N - 1][0], P[N - 1][1]);
        if (p.length > 3) out.push({ p, closed: s.closed });
      }
      if (n) K.s = sm / n; if (x1 < -m0 || x0 > 1920 + m0 || y1 < -m0 || y0 > 1080 + m0 || (x1 - x0 < .5 && y1 - y0 < 3) || (y1 - y0 < .4 && x1 - x0 < 3)) return []; return out;            // off the picture, or too small to see
    }
    const trace = subs => { ctx.beginPath(); for (const s of subs) { const p = s.p; ctx.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]); } };
    function outline(subs, colour, w, seed, o) {
      ctx.beginPath(); const q = { ...LN, over: o.taper ? 0 : LN.over * Math.min(1, w) }, hw = (o.cm ? o.cm * K.s / K.ds : K.px(w) / K.ds) / 2; q.amp *= K.heavy; q.taper = o.taper; if (o.cm) q.amp = Math.min(q.amp, 2); if (o.wobble != null) q.amp *= o.wobble;
      for (const s of subs) {
        if (!s.corner) { const f = flag(s); s.corner = f.corner; s.p = f.p; } const N = s.p.length / 2, cs = []; for (let i = 0; i < N; i++) if (s.corner[i]) cs.push(i); seed++;
        if (N === 2 && !o.taper && Math.hypot(s.p[2] - s.p[0], s.p[3] - s.p[1]) * K.ds < 60) { const p = s.p, L = Math.hypot(p[2] - p[0], p[3] - p[1]) || 1, nx = -(p[3] - p[1]) / L * hw, ny = (p[2] - p[0]) / L * hw; ctx.moveTo(p[0] + nx, p[1] + ny); ctx.lineTo(p[2] + nx * .85, p[3] + ny * .85); ctx.lineTo(p[2] - nx, p[3] - ny); ctx.lineTo(p[0] - nx * .9, p[1] - ny * .9); continue; }
        if (!s.closed) { let a = 0; for (const c of [...cs, N - 1]) { pen(ctx, s.p, a, c - a + 1, N, hw, K.ds, seed++, { ...q, over: 0 }); a = c; } }
        else if (!cs.length) { const st = Math.floor((TAB[(seed * 3) & 4095] + 1) / 2 * N) % N; pen(ctx, s.p, st, N + 1 + Math.min(2, N >> 4), N, hw, K.ds, seed, { ...q, over: 0, loop: 1 }); }
        else for (let j = 0; j < cs.length; j++) { const a = cs[j], b = cs[(j + 1) % cs.length]; pen(ctx, s.p, a, ((b - a + N) % N || N) + 1, N, hw, K.ds, seed++, q); }
      }
      ctx.fillStyle = K.c(colour); ctx.fill();
    }
    // shade lines that start on the edge and run out inside, as a pen does
    function hatch(subs, h, seed, base) {
      if (h === true) h = {}; const [ax, ay] = SIDE[h.side || (K.look.light && { l: 'r', r: 'l', t: 'b' }[K.look.light.side]) || 'r'], th = (h.angle == null ? -8 : h.angle) * Math.PI / 180, c = Math.cos(th), n = Math.sin(th), dx = ax * c - ay * n, dy = ax * n + ay * c, ex = -dy, ey = dx;       // d = outward, e = across
      const gap = Math.max((h.gap || 5) * K.s / K.ds, 3.2 / K.ds), w = K.px(h.w || .55) / K.ds / 2; let lo = 1e9, hi = -1e9, a0 = 1e9, a1 = -1e9; const E = [];
      for (const s of subs) { const p = s.p, N = p.length / 2; for (let i = 0; i < N; i++) { const j = (i + 1) % N, u0 = p[2 * i] * dx + p[2 * i + 1] * dy, v0 = p[2 * i] * ex + p[2 * i + 1] * ey, u1 = p[2 * j] * dx + p[2 * j + 1] * dy, v1 = p[2 * j] * ex + p[2 * j + 1] * ey; E.push([u0, v0, u1, v1]); if (v0 < lo) lo = v0; if (v0 > hi) hi = v0; if (u0 < a0) a0 = u0; if (u0 > a1) a1 = u0; } }
      const span = (a1 - a0) * (h.share || .35), r = T.rnd(seed + 17), from = lo + (hi - lo) * (h.from || 0), to = lo + (hi - lo) * (h.to == null ? 1 : h.to); ctx.beginPath(); let k = 0;
      for (let v = from + gap * (.3 + .5 * r()); v < to; v += gap * (.82 + .36 * r())) {
        const hit = []; for (const [u0, v0, u1, v1] of E) if ((v0 <= v) !== (v1 <= v)) hit.push(u0 + (u1 - u0) * (v - v0) / (v1 - v0)); const rr = .62 + .5 * r() - (++k % 4 === 0 ? .18 : 0), sl = (r() - .5) * gap * .5; if (hit.length < 2) continue; hit.sort((x, y) => y - x);
        const u0 = hit[0], min = hit[1], u1 = Math.max(min, u0 - span * rr * (h.follow ? (u0 - min) / (a1 - a0) : 1)), mu = (u0 * .55 + u1 * .45), P = (u, vv) => [u * dx + vv * ex, u * dy + vv * ey], W = w * (.8 + .4 * r());
        const A = P(u0, v - W), B = P(mu, v - W * .8 + sl * .4), C = P(u1, v + sl), D = P(mu, v + W * .8 + sl * .4), F = P(u0, v + W); ctx.moveTo(...A); ctx.lineTo(...B); ctx.lineTo(...C); ctx.lineTo(...D); ctx.lineTo(...F);
      }
      ctx.fillStyle = K.c(h.colour || base); ctx.fill(); if (h.cross) hatch(subs, { ...h, cross: 0, angle: (h.angle == null ? -8 : h.angle) + (h.cross === true ? 58 : h.cross), share: (h.share || .35) * .62 }, seed + 5, base);
    }
    // a second tone that follows the form: what is left of the shape when it is pushed to the other side
    function tone(subs, side, share, colour, bb) {
      const [ax, ay] = SIDE[side] || side, dx = -ax * (bb[2] - bb[0]) * share, dy = -ay * (bb[3] - bb[1]) * share, m = 4; ctx.save(); trace(subs); ctx.clip(); ctx.beginPath(); ctx.rect(bb[0] - m, bb[1] - m, bb[2] - bb[0] + 2 * m, bb[3] - bb[1] + 2 * m);
      for (const s of subs) { const p = s.p; ctx.moveTo(p[0] + dx, p[1] + dy); for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i] + dx, p[i + 1] + dy); } ctx.fillStyle = K.c(colour); ctx.fill('evenodd'); ctx.restore();
    }
    const lineOf = (o, d) => { const l = o.line === undefined ? d : o.line; if (!l) return null; if (l === true) return K.soft && o.fill && typeof o.fill === 'string' ? T.mix(K.look.ink || '#1a1838', (K.look.pal && K.look.pal[o.fill]) || o.fill, K.soft * .8) : (K.look.ink || '#1a1838'); return l; };
    K.shape = (pts, o = {}) => {
      let subs = Array.isArray(pts) && pts[0] && pts[0].p ? pts : T.path(pts, o); const s00 = K.s; if (K.map) { subs = space(subs); if (!subs.length) { K.s = s00; K.n++; return subs; } } const sd = seedOf(o); let bb; if (o.alpha != null) { ctx.save(); ctx.globalAlpha *= o.alpha; }
      if (o.rim) { const h = typeof o.rim === 'object' ? o.rim : { colour: o.rim === true ? '#fff3dc' : o.rim }, LS = (K.look.light && K.look.light.side) || 'l'; ctx.save(); const [ax, ay] = SIDE[h.side || LS], r = K.px(h.w || 1) / K.ds; ctx.translate(ax * r, ay * r - r * .4); trace(subs); ctx.fillStyle = K.c(h.colour || '#fff3dc'); ctx.fill(); ctx.restore(); }
      if (o.fill) { trace(subs); if (Array.isArray(o.fill)) { bb = box(subs); const G = o.fill, q = o.fillDir === 'x' ? ctx.createLinearGradient(bb[0], 0, bb[2], 0) : ctx.createLinearGradient(0, bb[1], 0, bb[3]); G.forEach((c, i) => q.addColorStop(i / (G.length - 1), K.c(c))); ctx.fillStyle = q; } else ctx.fillStyle = K.c(o.fill); ctx.fill(o.rule || 'nonzero'); }
      const f0 = Array.isArray(o.fill) ? o.fill[0] : (K.look.pal && K.look.pal[o.fill]) || o.fill || '#888888', LS = (K.look.light && K.look.light.side) || 'l', OPP = { l: 'r', r: 'l', t: 'b', b: 't' };
      if (o.shade) { const h = o.shade === true ? {} : typeof o.shade === 'string' ? { side: o.shade } : o.shade; tone(subs, h.side || OPP[LS], h.share || .28, h.colour || T.dark(f0, h.k || .22), bb = bb || box(subs)); }
      if (o.light) { const h = o.light === true ? {} : typeof o.light === 'string' ? { side: o.light } : o.light; tone(subs, h.side || LS, h.share || .14, h.colour || T.pale(f0, h.k || .3), bb = bb || box(subs)); }
      if (o.inside) { ctx.save(); trace(subs); ctx.clip(); o.inside(K); ctx.restore(); }                        // draw inside the shape only (pattern, stripes, face)
      const lc = lineOf(o, o.fill !== undefined); if (o.hatch) hatch(subs, o.hatch, sd, (typeof o.hatch === 'object' && o.hatch.colour) || lc || (K.look.ink || '#1a1838'));
      if (lc) outline(subs, lc, o.w || 1, sd, o); if (o.alpha != null) ctx.restore(); K.s = s00; return subs;
    };
    K.stroke = (pts, o = {}) => { let subs = T.path(pts, { ...o, closed: o.closed || false }); const s00 = K.s; if (K.map) { subs = space(subs); if (!subs.length) { K.s = s00; K.n++; return; } } if (o.alpha != null) { ctx.save(); ctx.globalAlpha *= o.alpha; } const sd = seedOf(o); if (o.cm && o.edge) outline(subs, o.edge === true ? lineOf({ line: true, fill: o.colour }) : o.edge, 1, sd, { ...o, cm: o.cm + 2 * K.px(o.ew || 1) / K.s }); outline(subs, o.colour || lineOf({ line: true }), o.w || 1, sd, o); if (o.alpha != null) ctx.restore(); K.s = s00; };
    K.rect = (x, y, w, h, o = {}) => { const r = Math.min(o.r || 0, Math.abs(w) / 2, Math.abs(h) / 2); return K.shape(r ? `M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z` : [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], o); };
    K.ellipse = (x, y, rx, ry = rx, o = {}) => { const N = clamp(Math.ceil(Math.sqrt(Math.max(rx, ry) * K.s) * 2.6), 12, 90), p = []; for (let i = 0; i < N; i++) { const a = i / N * 2 * Math.PI; p.push([x + Math.cos(a) * rx, y + Math.sin(a) * ry]); } return K.shape(p, o); };
    K.group = (o, fn) => {
      if (K.map) {                                                              // on a plane: our own matrix, the canvas stays in pixels
        const m0 = K.M, m = (m0 || [1, 0, 0, 1, 0, 0]), c = Math.cos(o.rot || 0), s = Math.sin(o.rot || 0), sx = o.sx == null ? 1 : o.sx, sy = o.sy == null ? (o.sx == null ? 1 : Math.abs(sx)) : o.sy, l = [c * sx, s * sx, -s * sy, c * sy, o.x || 0, o.y || 0]; if (o.skew) { l[2] += l[0] * o.skew; l[3] += l[1] * o.skew; }
        K.M = [m[0] * l[0] + m[2] * l[1], m[1] * l[0] + m[3] * l[1], m[0] * l[2] + m[2] * l[3], m[1] * l[2] + m[3] * l[3], m[0] * l[4] + m[2] * l[5] + m[4], m[1] * l[4] + m[3] * l[5] + m[5]]; const ga = ctx.globalAlpha; if (o.alpha != null) ctx.globalAlpha *= o.alpha; const n0 = K.n, sd = K.seed; if (o.seed != null) { K.seed = T.hash(o.seed); K.n = 0; } fn(K); if (o.seed != null) { K.seed = sd; K.n = n0; } K.M = m0; ctx.globalAlpha = ga; return;
      }
      ctx.save(); const s0 = K.s, d0 = K.ds; if (o.x || o.y) ctx.translate(o.x || 0, o.y || 0); if (o.rot) ctx.rotate(o.rot); const sx = o.sx == null ? 1 : o.sx, sy = o.sy == null ? (o.sx == null ? 1 : Math.abs(sx)) : o.sy; if (sx !== 1 || sy !== 1) { ctx.scale(sx || 1e-4, sy || 1e-4); const q = Math.sqrt(Math.abs(sx * sy)) || 1e-4; K.s *= q; K.ds *= q; } if (o.skew) ctx.transform(1, 0, o.skew, 1, 0, 0); if (o.alpha != null) ctx.globalAlpha *= o.alpha; const n0 = K.n, sd = K.seed; if (o.seed != null) { K.seed = T.hash(o.seed); K.n = 0; } fn(K); if (o.seed != null) { K.seed = sd; K.n = n0; } K.s = s0; K.ds = d0; ctx.restore(); };
    K.clip = (pts, fn, o = {}) => { ctx.save(); const q = K.s; trace(K.map ? space(T.path(pts, o)) : T.path(pts, o)); K.s = q; ctx.clip(); fn(K); ctx.restore(); };
    K.fontOf = f => (K.look.fonts && (K.look.fonts[f || 'sign'] || f)) || 'sans-serif';
    // letters set one by one, each a little off, so that a word looks painted and not typed. size = height of the capitals in units; fit = greatest width
    K.text = (str, x, y, o = {}) => {
      str = String(str); K.words++; if (!o.mirrored) { let bad; if (K.map) { const a = at(x, y), b = at(x + 1, y), c = at(x, y + 1); bad = a && b && c && (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0; } else { const m = ctx.getTransform(); bad = m.a * m.d - m.b * m.c < 0; } if (bad) (T.notes = T.notes || []).push(`text-out ${T.now || ''}: "${str}" is mirrored`); } const lines = str.split('\n'), fam = K.fontOf(o.font), base = 100; ctx.save(); let size = (o.size || 20); ctx.font = `${o.weight || 400} ${base}px ${fam}`; const capH = ctx.measureText('H').actualBoundingBoxAscent || 70, tr = (o.track == null ? .02 : o.track) * base; const wOf = s => [...s].reduce((a, c) => a + ctx.measureText(c).width + tr, -tr);
      const k0 = size / capH, W = Math.max(...lines.map(wOf)); let k = k0; if (o.fit && W * k > o.fit) k = o.fit / W; const bold = o.bold == null ? (K.look.bold && K.look.bold[o.font || 'sign']) || 0 : o.bold, j = o.jitter == null ? 1 : o.jitter, r = T.rnd(T.hash(str + (o.seed || '')));
      ctx.fillStyle = K.c(o.colour || K.look.ink || '#1a1838'); ctx.textBaseline = 'alphabetic'; lines.forEach((ln, li) => {
        const w = wOf(ln) * k; let X = x - (o.align === 'left' ? 0 : o.align === 'right' ? w : w / 2); const Y = y + li * size * (o.lead || 1.4) * (k / k0);
        for (const c of ln) { const cw = ctx.measureText(c).width; if (c !== ' ') { ctx.save(); const px = X + cw * k / 2, py = Y + (r() - .5) * size * .05 * j; if (K.map) { const a = at(px, py), b = at(px + 1, py), d = at(px, py + 1); if (!a || !b || !d) { ctx.restore(); r(); r(); r(); X += (cw + tr) * k; continue; } ctx.transform(b[0] - a[0], b[1] - a[1], d[0] - a[0], d[1] - a[1], a[0], a[1]); } else ctx.translate(px, py); ctx.rotate((r() - .5) * .05 * j); ctx.scale(k * (1 + (r() - .5) * .04 * j), k * (1 + (r() - .5) * .05 * j)); if (o.shadow) { ctx.fillStyle = K.c(o.shadow); ctx.fillText(c, -cw / 2 + 5, 6); ctx.fillStyle = K.c(o.colour || K.look.ink); } if (bold) { ctx.lineJoin = 'round'; ctx.lineWidth = bold; ctx.strokeStyle = ctx.fillStyle; ctx.strokeText(c, -cw / 2, 0); } if (o.line) { ctx.lineJoin = 'round'; ctx.lineWidth = (o.lw || 12); ctx.strokeStyle = K.c(o.line === true ? K.look.ink : o.line); ctx.strokeText(c, -cw / 2, 0); } ctx.fillText(c, -cw / 2, 0); ctx.restore(); } X += (cw + tr) * k; }
      }); ctx.restore(); return W * k;
    };
    // many flat rectangles of one colour in one go (beams, bars, stones, window panes): [[x,y,w,h],...]. Much faster than one by one
    K.rects = (R, o = {}) => { ctx.beginPath(); let any = 0; for (const [x, y, w, h] of R) { let P = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]; if (K.map) { const Q = P.map(p => at(p[0], p[1])); if (Q.some(q => !q)) { const s = space(T.path(P)); if (s.length) { const p = s[0].p; ctx.moveTo(p[0], p[1]); for (let i = 2; i < p.length; i += 2) ctx.lineTo(p[i], p[i + 1]); any = 1; } continue; } const X = Q.map(q => q[0]); if (Math.max(...X) < -9 || Math.min(...X) > 1929) continue; P = Q; } any = 1; ctx.moveTo(P[0][0], P[0][1]); ctx.lineTo(P[1][0], P[1][1]); ctx.lineTo(P[2][0], P[2][1]); ctx.lineTo(P[3][0], P[3][1]); } if (any) { ctx.fillStyle = K.c(o.fill); if (o.alpha != null) ctx.globalAlpha *= o.alpha; ctx.fill(); if (o.alpha != null) ctx.globalAlpha /= o.alpha; } };
    // many small marks at once (one fill): dashes of a floor, grain of wood, chips of plaster. marks = [[x,y,len,angle,weight],...]
    K.marks = (marks, o = {}) => {
      if (K.map) { ctx.beginPath(); const s00 = K.s; for (const [x, y, l, a = 0, q = 1] of marks) { const c = Math.cos(a) * l / 2, s = Math.sin(a) * l / 2, A = at(x - c, y - s), B = at(x + c, y + s); if (!A || !B) continue; K.s = A[2]; const dx = B[0] - A[0], dy = B[1] - A[1], L = Math.hypot(dx, dy); if (L < .8) continue; const w = (o.cm ? o.cm * A[2] : K.px(o.w || .5)) * q / 2, nx = -dy / L * w, ny = dx / L * w; ctx.moveTo(A[0], A[1]); ctx.lineTo(A[0] + dx * .2 + nx, A[1] + dy * .2 + ny); ctx.lineTo(A[0] + dx * .8 + nx, A[1] + dy * .8 + ny); ctx.lineTo(B[0], B[1]); ctx.lineTo(A[0] + dx * .8 - nx, A[1] + dy * .8 - ny); ctx.lineTo(A[0] + dx * .2 - nx, A[1] + dy * .2 - ny); } K.s = s00; ctx.fillStyle = K.c(o.colour || K.look.ink); if (o.alpha != null) ctx.globalAlpha *= o.alpha; ctx.fill(); if (o.alpha != null) ctx.globalAlpha /= o.alpha; return; }
      const w0 = o.cm || K.px(o.w || .5) / K.ds; ctx.beginPath(); for (const [x, y, l, a = 0, q = 1] of marks) { const c = Math.cos(a) * l / 2, s = Math.sin(a) * l / 2, w = w0 * q / 2, nx = -Math.sin(a) * w, ny = Math.cos(a) * w; ctx.moveTo(x - c, y - s); ctx.lineTo(x - c * .5 + nx, y - s * .5 + ny); ctx.lineTo(x + c * .6 + nx, y + s * .6 + ny); ctx.lineTo(x + c, y + s); ctx.lineTo(x + c * .6 - nx, y + s * .6 - ny); ctx.lineTo(x - c * .5 - nx, y - s * .5 - ny); } ctx.fillStyle = K.c(o.colour || K.look.ink || '#1a1838'); if (o.alpha != null) ctx.globalAlpha *= o.alpha; ctx.fill(); if (o.alpha != null) ctx.globalAlpha /= o.alpha; };
    K.box = subs => box(subs); K.trace = (pts, o) => { const q = K.s; trace(K.map ? space(T.path(pts, o || {})) : T.path(pts, o || {})); K.s = q; };
    return K;
  };
})(typeof window === 'undefined' ? globalThis : window);
