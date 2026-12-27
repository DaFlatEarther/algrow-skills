/* stage.js - a set in space, filmed by a camera, painted far to near with flat ink drawings.
   World in cm: x right, y up, z away from the camera, floor y = 0. A camera with true perspective; cards face it, faces and floors lie in space.
   S = TOON.stage(ctx, look, t); S.camera(...); S.sky/floor/face/box/card/actor/light/over...; S.flush() paints (film.js calls it). */
(function (g) {
  const T = g.TOON, sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], norm = a => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const canvas = (w, h) => { const c = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(w, h) : Object.assign(document.createElement('canvas'), { width: w, height: h }); return c; };
  // ---------- drawings that stand still are kept: one picture per drawing, size step, haze step and grey step
  const KEEP = new Map(), BOUND = new Map(), WORDS = new Map(); let bytes = 0, tick = 0; const LIMIT = 700e6;
  function keep(id, w, h, make) {
    let e = KEEP.get(id); if (!e) { const c = canvas(w, h); make(c.getContext('2d')); e = { c, b: w * h * 4 }; KEEP.set(id, e); bytes += e.b; if (bytes > LIMIT) for (const [k, v] of [...KEEP].sort((a, b) => a[1].t - b[1].t)) { if (bytes < LIMIT * .7 || k === id) break; KEEP.delete(k); bytes -= v.b; } } e.t = ++tick; return e.c;
  }
  let probe = null;
  function bounds(name, fn, look, t) {                                     // where a drawing puts ink: drawn once, small, and measured
    let b = BOUND.get(name); if (b) return b; const N = 1200, s = .5; if (!probe) { probe = canvas(N, N).getContext('2d', { willReadFrequently: true }); } probe.setTransform(1, 0, 0, 1, 0, 0); probe.clearRect(0, 0, N, N); probe.setTransform(s, 0, 0, s, N / 2, N * .75); const K = T.ink(probe, look); K.reset(s, 0); fn(K, t); const d = probe.getImageData(0, 0, N, N).data; let x0 = N, y0 = N, x1 = 0, y1 = 0; for (let y = 0; y < N; y += 1) for (let x = 0; x < N; x += 1) if (d[(y * N + x) * 4 + 3] > 8) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 < x0) b = [0, 0, 1, 1]; else { if (x0 < 2 || x1 > N - 3 || y0 < 2 || y1 > N - 3) (T.notes = T.notes || []).push(`card ${name}: larger than 24 m, give bounds`); b = [(x0 - 2 - N / 2) / s, (y0 - 2 - N * .75) / s, (x1 + 3 - N / 2) / s, (y1 + 3 - N * .75) / s]; } BOUND.set(name, b); return b;
  }
  T.forget = () => { KEEP.clear(); BOUND.clear(); bytes = 0; LAYER.clear(); };
  const LAYER = new Map(); let seen = new Map();

  T.stage = function (ctx, look, t = 0) {
    const W = 1920, H = 1080, L = look || {}, K = T.ink(ctx, L), S = { K, ctx, t, look: L, W, H, items: [], overs: [], grey: 0, n: 0, still: true }, HZ = Object.assign({ colour: '#efe2c4', from: 800, to: 5000, max: .75 }, L.haze); let C = null;
    // who stands in front of whom: measured along the ground, so a camera that looks down never puts a high wall before the sign that hangs on it
    const ord = S.ord = (x, z) => view(x, C.p[1], z)[2];
    const f12 = x => Math.round(x * 16) / 16;
    S.camera = o => {
      const p = [o.x || 0, o.y == null ? 150 : o.y, o.z == null ? -600 : o.z], l = o.look || [p[0], p[1], p[2] + 100], fw = norm(sub(l, p)), r0 = norm(cross([0, 1, 0], fw)), u0 = cross(fw, r0), ro = (o.roll || 0) * Math.PI / 180, c = Math.cos(ro), s = Math.sin(ro);
      C = S.cam = { p, fw, r: r0.map((v, i) => v * c + u0[i] * s), u: u0.map((v, i) => v * c - r0[i] * s), f: H / 2 / Math.tan((o.fov || 40) * Math.PI / 360), id: '' }; C.id = [...p, ...fw, C.f, ro].map(v => v.toFixed(4)).join(); C.horizon = H / 2 + C.f * fw[1] / (Math.hypot(fw[0], fw[2]) || 1e-6); return S;
    };
    S.camera({});
    const NEAR = 12; const view = (x, y, z) => { const d = [x - C.p[0], y - C.p[1], z - C.p[2]]; return [dot(d, C.r), dot(d, C.u), dot(d, C.fw)]; };
    S.at = (x, y, z) => { const v = view(x, y, z), d = Math.max(v[2], 1e-3); return { X: W / 2 + C.f * v[0] / d, Y: H / 2 - C.f * v[1] / d, s: C.f / d, d: v[2] }; };
    const px = q => { const v = view(q[0], q[1], q[2]); return v[2] < NEAR ? null : [W / 2 + C.f * v[0] / v[2], H / 2 - C.f * v[1] / v[2], C.f / v[2]]; };
    const hazeOf = (d, o) => o && o.haze != null && o.haze !== true ? o.haze : f12(T.clamp((d - HZ.from) / (HZ.to - HZ.from)) ** .8 * HZ.max);
    const put = (d, still, id, draw, o = {}) => { S.items.push({ d: (o.sort != null ? o.sort : d) - (o.lift || 0), still: still && !o.live, id: id + '|' + S.grey + (o.live ? '' : ''), n: S.n++, draw }); };
    const tone = (haze, o = {}) => { K.haze = haze; K.hazeTo = o.hazeTo || HZ.colour; K.grey = o.grey != null ? o.grey : S.grey; K.soft = o.soft || 0; K.boil = 0; K.heavy = o.heavy || 1; };
    const things = o => o.heavy != null ? o.heavy : o.soft ? 1 : (L.line && L.line.things) || 1.3;                 // things that can be touched have a thicker and rougher line than people
    // ---- a plane in space: origin, the direction of its u and of its v (cm each). fn draws on it in cm, v down for walls
    S.plane = (o, U, V) => (u, v) => px([o[0] + U[0] * u + V[0] * v, o[1] + U[1] * u + V[1] * v, o[2] + U[2] * u + V[2] * v]);
    const onPlane = (map, seed, fn) => { K.reset(1, T.hash(seed)); K.map = map; const m = map(0, 0); K.s = m ? m[2] : 1; ctx.save(); fn(K); ctx.restore(); K.map = K.M = null; };
    // a flat surface: points [x,y,z] in order top-left, top-right, bottom-right, bottom-left as seen (any polygon works); tex: fn(K, w, h) draws on it from the top-left corner in cm
    S.face = (P, o = {}) => {
      const cs = P.map(q => view(...q)), far = Math.max(...cs.map(v => v[2])), near = Math.min(...cs.map(v => v[2])); if (far < NEAR) return S;
      const Up = sub(P[1], P[0]), last = P[P.length - 1], Vp = sub(last, P[0]), n = cross(Up, Vp); if (!o.both && dot(n, sub(C.p, P[0])) <= 0) return S;                         // seen from behind
      let a = 1e9, b = -1e9; if (near > NEAR) { for (const q of P) { const s = px(q); if (s) { a = Math.min(a, s[0]); b = Math.max(b, s[0]); } } if (b < -20 || a > W + 20) return S; }
      const w = Math.hypot(...Up), h = Math.hypot(...Vp), U = norm(Up), V = norm(Vp), map = S.plane(P[0], U, V), hz = hazeOf(Math.min((Math.max(near, NEAR) + far) / 2, Math.max(near, NEAR) * 1.6), o), name = o.name || 'face' + S.n;
      const pts = P.map(q => { const d = sub(q, P[0]); return P.length === 4 && q === P[1] ? [w, 0] : [dot(d, U), dot(d, V)]; });
      const g = P.map(q => ord(q[0], q[2])), g0 = Math.min(...g), g1 = Math.max(...g); put(o.sort === 'near' ? g0 : o.sort === 'mid' ? (g0 + g1) / 2 : g1, true, name + P.flat().map(v => v | 0) + hz + (o.key || '') + (typeof o.fill === 'string' ? o.fill : ''), () => { tone(hz, o); onPlane(map, name, K => { K.shape(pts, { fill: o.fill, line: false, shade: o.shade, light: o.light, inside: o.clip ? () => o.tex(K, w, h) : null, hatch: o.hatch, seed: name }); if (o.tex && !o.clip) o.tex(K, w, h); if (o.line) K.shape(pts, { line: o.line, w: o.w || 1, seed: name + 'l' }); }); }, { ...o, sort: typeof o.sort === 'number' ? o.sort : null }); return S;
    };
    // a box: [x,y,z] = left, bottom, front corner; faces: {all, front, back, left, right, top, bottom} each like S.face (a colour is enough). Sides get their own tone by themselves
    S.box = ([x, y, z], [w, h, d], F = {}) => {
      const X = x + w, Y = y + h, Z = z + d, A = { front: [[x, Y, z], [X, Y, z], [X, y, z], [x, y, z]], back: [[X, Y, Z], [x, Y, Z], [x, y, Z], [X, y, Z]], left: [[x, Y, Z], [x, Y, z], [x, y, z], [x, y, Z]], right: [[X, Y, z], [X, Y, Z], [X, y, Z], [X, y, z]], top: [[x, Y, Z], [X, Y, Z], [X, Y, z], [x, Y, z]], bottom: [[x, y, z], [X, y, z], [X, y, Z], [x, y, Z]] }, side = (L.light && L.light.side) || 'l';
      const D = ord(x + w / 2, z); for (const k in A) { let o = F[k] === undefined ? F.all : F[k]; if (!o) continue; if (typeof o === 'string') o = { fill: o }; o = { ...F.all, ...o }; if (typeof o.fill === 'string' && F[k] === undefined || o.auto) { const base = (L.pal && L.pal[o.fill]) || o.fill; o.fill = k === 'top' ? T.pale(base, .22) : k === (side === 'l' ? 'right' : 'left') ? T.dark(base, .3) : k === (side === 'l' ? 'left' : 'right') ? T.dark(base, .1) : base; } S.face(A[k], { sort: F.sort === 'far' ? null : F.sort != null ? F.sort : Math.max(D, NEAR) + (k === 'front' ? 0 : .5), ...o, name: (F.name || o.name || 'box' + (x | 0) + '_' + (y | 0) + '_' + (z | 0)) + k }); } return S;
    };
    // the ground. marks: 'dashes' | 'cobbles' | 'boards' | 'tiles' | fn(K). It is painted before everything that stands on it
    S.floor = (o = {}) => {
      const x0 = o.x0 == null ? -4000 : o.x0, x1 = o.x1 == null ? 4000 : o.x1, z0 = Math.max(o.z0 == null ? -1e4 : o.z0, C.p[2] + 1 * C.fw[2]), z1 = o.z1 == null ? 9000 : o.z1, y = o.y || 0, map = S.plane([0, y, 0], [1, 0, 0], [0, 0, 1]), base = K.c(o.fill || '#e2cb9b'), name = o.name || 'floor' + S.n, ord = o.order || 0;
      put(1e7 - ord, true, name + [x0, x1, o.z0, z1], () => {
        tone(0, o); onPlane(map, name, K => {
          const far = px([0, y, z1]), G = far ? far[1] : C.horizon; const pts = [[x0, z1], [x1, z1], [x1, z0], [x0, z0]]; K.ctx.save(); K.trace(pts); const q = ctx.createLinearGradient(0, G, 0, H); const hz = o.haze == null ? HZ.max * .8 : o.haze; q.addColorStop(0, T.mix(K.c(base), HZ.colour, hz)); q.addColorStop(.35, T.mix(K.c(base), HZ.colour, hz * .22)); q.addColorStop(1, K.c(T.dark(base, .1))); ctx.fillStyle = q; ctx.fill(); ctx.clip(); (T.ground[o.marks] || (typeof o.marks === 'function' ? o.marks : () => {}))(K, { ...o, x0, x1, z0, z1, base, cam: C, at: px }); K.ctx.restore();
        });
      }, o); return S;
    };
    // flat things on the ground (shadows, puddles, straw, a carpet): fn(K) draws in cm, x right, y = AWAY from the camera, origin at [x,z]
    S.decal = (name, [x, z], fn, o = {}) => { const map = S.plane([x, (o.y || 0) + .1, z], [1, 0, 0], [0, 0, 1]), d = view(x, 0, z)[2]; if (d < -400) return S; put(1e6 + d, true, name + (x | 0) + '_' + (z | 0), () => { tone(hazeOf(d, o), o); onPlane(map, name, fn); }, o); return S; };
    S.shadow = ([x, z], w, d = w * .3, o = {}) => { const sh = L.shadow || {}; return S.decal('sh' + w, [x, z], K => K.ellipse(w * (o.dx == null ? .16 : o.dx), 0, w / 2, d / 2, { fill: T.alpha(sh.colour || '#3a2350', o.alpha == null ? sh.amount || .3 : o.alpha), line: false }), { ...o, live: o.live !== false }); };
    // a flat drawing that faces the camera. Origin = [x,y,z], y down. Kept as a picture unless still:false. o: haze, blur (px on screen), sx (-1 = turned round), scale, rot, shadow:true|{w,d}, soft, bounds, alpha, lift (cm nearer in the order)
    S.card = (name, [x, y, z], fn, o = {}) => {
      { const src = fn.toString(); name += '~' + T.hash(src.length + src.slice(0, 60) + src.slice(-60)); }                      // two sets may use the same name for different drawings
      const p = S.at(x, y, z); if (p.d < (o.near || 40)) return S; const k = p.s * (o.scale || 1), kx = o.sx || 1; if (o.shadow && y < 400) S.shadow([x, z], (o.shadow.w || (bounds(name, fn, L, t)[2] - bounds(name, fn, L, t)[0]) * .95) * (o.scale || 1), o.shadow.d, o.shadow === true ? {} : o.shadow);
      const live = o.still === false, b = o.bounds || (live ? null : bounds(name, fn, L, t)); if (b) { const X0 = p.X + Math.min(b[0] * kx, b[2] * kx) * k, X1 = p.X + Math.max(b[0] * kx, b[2] * kx) * k; if (!o.rot && (X1 < -30 || X0 > W + 30 || p.Y + b[3] * k < -30 || p.Y + b[1] * k > H + 30)) { S.n++; return S; } }
      const big = !b || (b[3] - b[1]) * k > 300, hz = o.haze != null && o.haze !== true ? o.haze : big ? hazeOf(p.d, o) : Math.round(hazeOf(p.d, o) * 9) / 9;                                   // small things change their kept picture in larger steps
      put(ord(x, z), !live, name + [p.X.toFixed(2), p.Y.toFixed(2), k.toFixed(4), hz, kx, o.rot || 0, o.alpha == null ? 1 : o.alpha], () => {
        ctx.save(); ctx.translate(p.X, p.Y); if (o.rot) ctx.rotate(o.rot); if (o.alpha != null) ctx.globalAlpha = o.alpha;
        const N = big ? 6 : 3, step = Math.pow(2, Math.ceil(Math.log2(k) * N - 1e-6) / N), w = b ? (b[2] - b[0]) * step + 6 : 1e9, h = b ? (b[3] - b[1]) * step + 6 : 1e9;
        if (live || w * h > 9e6 || w > 5000 || h > 5000) { ctx.scale(k * kx, k); if (o.blur) ctx.filter = `blur(${o.blur}px)`; tone(hz, { ...o, heavy: things(o) }); K.reset(k, T.hash(name)); fn(K, t); }
        else { const pad = 3 + Math.ceil((o.blur || 0) * 2.5), G = o.grey != null ? o.grey : f12(S.grey); const c = keep([name, step.toFixed(4), hz, G, o.blur || 0, o.soft || 0].join('|'), Math.ceil(w + 2 * pad), Math.ceil(h + 2 * pad), c2 => { if (o.blur) c2.filter = `blur(${o.blur}px)`; c2.setTransform(step, 0, 0, step, pad - b[0] * step, pad - b[1] * step); const Q = T.ink(c2, L); Q.haze = hz; Q.hazeTo = o.hazeTo || HZ.colour; Q.grey = G; Q.soft = o.soft || 0; Q.heavy = things(o); Q.reset(step, T.hash(name)); fn(Q, t); WORDS.set(name, Q.words); }); if (kx < 0 && WORDS.get(name) && !o.mirrored) (T.notes = T.notes || []).push(`text-out ${T.now || ''}: the words of the card ${name.split('~')[0]} are mirrored (sx: -1)`); const q = k / step; ctx.scale(q * kx, q); ctx.imageSmoothingQuality = 'high'; ctx.drawImage(c, b[0] * step - pad, b[1] * step - pad); }
        ctx.restore();
      }, { ...o, live }); return S;
    };
    // a rope, a wire, a pole in space: points [x,y,z]; sag = cm the middle hangs down
    S.wire = (P, o = {}) => { let Q = P; if (o.sag) { const [a, b] = P; Q = []; for (let i = 0; i <= 14; i++) { const k = i / 14; Q.push([a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k - o.sag * 4 * k * (1 - k), a[2] + (b[2] - a[2]) * k]); } } const q = Q.map(px); if (q.some(v => !v)) return S; const d = Math.min(...Q.map(v => view(...v)[2])), s = q[q.length >> 1][2]; put(d, !o.live, (o.name || 'wire') + q.flat().map(v => v.toFixed(1)), () => { tone(hazeOf(d, o), o); K.reset(1, T.hash(o.name || S.n)); K.s = s; ctx.save(); K.stroke(q.map(v => [v[0], v[1]]), { colour: o.colour, w: o.w || .6, cm: o.cm, smooth: !!o.sag, wobble: .4 }); ctx.restore(); }, o); return S; };
    // an actor of actor.js (or any fn): [x,z] or [x,y,z]. Its shadow stays on the floor when it jumps
    S.actor = (name, pos, state = {}, o = {}) => {
      const [x, y, z] = pos.length === 3 ? pos : [pos[0], 0, pos[1]], A = T.actor ? T.actor(name, state) : null; if (!A) return S; const p = S.at(x, y, z), sc = o.scale || 1; if (p.d < 40) return S; const b = A.bounds; if (b) { const X = [p.X + b[0] * p.s * sc, p.X + b[2] * p.s * sc]; if (Math.max(...X) < -60 || Math.min(...X) > W + 60) return S; }
      if (o.shadow !== false) { const q = o.shadow || {}; S.shadow([x + (q.x || 0), z], (q.w || 62) * sc, q.d || 22 * sc, { alpha: (q.alpha == null ? (L.shadow || {}).amount || .3 : q.alpha) * T.clamp(1 - y / 260, .3, 1), y: q.y || 0 }); }
      const hz = hazeOf(p.d, o); put(ord(x, z), false, name, () => { ctx.save(); ctx.translate(p.X, p.Y); if (o.rot) ctx.rotate(o.rot); ctx.scale(p.s * sc * (o.sx || 1), p.s * sc); if (o.alpha != null) ctx.globalAlpha = o.alpha; if (o.blur) ctx.filter = `blur(${o.blur}px)`; tone(hz, o); K.boil = L.line && L.line.boil ? Math.floor(t * L.line.boil) % 3 : 0; K.reset(p.s * sc, T.hash(name) % 997); A.draw(K); ctx.restore(); }, { ...o, live: true }); return S;
    };
    // ---- air and light (painted at their depth: z in o, default over everything)
    const air = (draw, id, o = {}) => put(o.z == null ? -1 : ord(0, o.z), o.live !== true, id, () => { ctx.save(); draw(ctx); ctx.restore(); }, o), spot = q => q.length === 3 ? (p => [p.X, p.Y, p.s])(S.at(...q)) : [q[0], q[1], 1];
    const lightTone = c => { if (!S.grey) return c; const p = T.rgb(L.pal && L.pal[c] || c), m = p[0] * .3 + p[1] * .59 + p[2] * .11, v = p.slice(0, 3).map(x => Math.round(x + (m - x) * S.grey)); return '#' + v.map(x => x.toString(16).padStart(2, '0')).join(''); };   // light loses its colour with the rest
    S.light = (q, r, colour = '#ffd88a', share = .5, o = {}) => { colour = lightTone(colour); const [X, Y, s] = spot(q), R = r * s, ry = o.flat || 1; air(c => { c.translate(X, Y); c.scale(1, ry); c.globalCompositeOperation = o.mode || 'soft-light'; const G = c.createRadialGradient(0, 0, 0, 0, 0, R); G.addColorStop(0, T.alpha(colour, share)); G.addColorStop(.45, T.alpha(colour, share * .6)); G.addColorStop(1, T.alpha(colour, 0)); c.fillStyle = G; c.fillRect(-R, -R, 2 * R, 2 * R); }, 'light' + [X, Y, R, colour, share], o); return S; };
    // a beam with drawn edges (window light, a lamp's cone): points on screen or in space
    S.beam = (pts, colour = '#fff0c0', share = .22, o = {}) => { colour = lightTone(colour); const P = pts.map(spot); air(c => { c.globalCompositeOperation = o.mode || 'soft-light'; c.beginPath(); P.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](p[0], p[1])); c.closePath(); const ys = P.map(p => p[1]), G = c.createLinearGradient(0, Math.min(...ys), 0, Math.max(...ys)); G.addColorStop(0, T.alpha(colour, share)); G.addColorStop(1, T.alpha(colour, share * (o.fade == null ? .35 : o.fade))); c.fillStyle = G; c.fill(); }, 'beam' + P.flat() + colour + share, o); return S; };
    // dark over the whole picture with holes of light: lamps = [[x,y,z]|[X,Y], radius, strength]
    S.night = (colour = '#2a2050', share = .6, lamps = [], o = {}) => { const Q = lamps.map(([p, r, k = 1]) => [...spot(p), r, k]); air(c => { const m = keep('night' + colour + share + (o.glow || L.glow || '') + JSON.stringify(Q), W / 4, H / 4, x => { x.fillStyle = T.mix('#ffffff', colour, share); x.fillRect(0, 0, W, H); x.scale(.25, .25); x.globalCompositeOperation = 'lighter'; for (const [X, Y, s, r, k] of Q) { const R = r * s, G = x.createRadialGradient(X, Y, 0, X, Y, R); const gl = o.glow || L.glow; G.addColorStop(0, T.alpha(gl || '#ffe2a8', k)); G.addColorStop(.35, T.alpha(gl || '#ffcf88', k * .55)); G.addColorStop(1, T.alpha(gl || '#ffbe6e', 0)); x.fillStyle = G; x.fillRect(X - R, Y - R, 2 * R, 2 * R); } }); c.globalCompositeOperation = 'multiply'; c.imageSmoothingQuality = 'high'; c.drawImage(m, 0, 0, W, H); }, 'night' + JSON.stringify(Q) + share, o); return S; };
    // a veil of air at a depth: what stands behind it goes pale
    S.air = (z, colour, share, o = {}) => { air(c => { c.fillStyle = T.alpha(K.c(colour || HZ.colour), share); c.fillRect(0, 0, W, H); }, 'air' + z + share, { ...o, z }); return S; };
    S.over = fn => { S.overs.push(fn); return S; };
    // sky: bands of paint, long dry brush strokes, sun, clouds. It turns with the camera
    S.sky = (o = {}) => {
      const c0 = o.top || '#8fc3cf', c1 = o.bottom || '#f3e6c6', hor = o.horizon == null ? C.horizon : o.horizon, st = o.streak == null ? (L.sky || {}).streak || .35 : o.streak, yaw = Math.atan2(C.fw[0], C.fw[2]) * C.f, sx = X => X - yaw, dr = (o.drift || 0) * t;
      put(1e8, !o.drift && !o.live, 'sky' + c0 + c1 + (hor | 0), () => {
        tone(0, o); const G = ctx.createLinearGradient(0, hor - (o.height || 900), 0, hor); G.addColorStop(0, K.c(c0)); G.addColorStop(1, K.c(c1)); if (o.mid) G.addColorStop(.55, K.c(o.mid)); ctx.fillStyle = G; ctx.fillRect(0, 0, W, H); K.reset(1, T.hash(o.seed || 'sky')); const r = T.rnd(T.hash(o.seed || 'sky')), M = [], N = [];
        for (let i = 0; i < 70; i++) { const y = hor - 30 - r() * (o.height || 900) * 1.15, x = r() * 2300 - 190, l = 200 + r() * 1100; (i % 3 ? M : N).push([x, y, l, 0, .5 + r()]); } if (st) { K.marks(M, { colour: T.pale(c1, .4), cm: 4, alpha: st }); K.marks(N, { colour: T.dark(c0, .12), cm: 5, alpha: st * .45 }); }
        if (o.stars) { for (let i = 0; i < 90; i++) K.ellipse(r() * W, r() * hor, .8 + r() * 1.6, undefined, { fill: '#fff3d0', line: false, alpha: .4 + r() * .5 }); }
        if (o.sun) { const [x, y, q, col = '#fff2c4'] = o.sun; K.ellipse(sx(x), y, q * 1.9, undefined, { fill: T.alpha(col, .22), line: false }); K.ellipse(sx(x), y, q * 1.4, undefined, { fill: T.alpha(col, .3), line: false }); K.ellipse(sx(x), y, q, undefined, { fill: col, line: false }); }
        for (const [x, y, q, col] of o.clouds || []) { K.group({ x: sx(x) + dr, y, sx: q }, K => T.cloud(K, col || T.pale(c1, .5), x)); }
        for (const [x, y, q] of o.birds || []) { const f = Math.sin(t * 7 + x) * 4; K.stroke([[sx(x) - 14 * q, y - 5 - f], [sx(x) - 5 * q, y - 6 * q + f * .3], [sx(x), y], [sx(x) + 6 * q, y - 6 * q + f * .3], [sx(x) + 15 * q, y - 4 - f]], { smooth: true, w: .55, taper: true }); }
      }, { live: !!(o.birds || o.drift || o.live) }); return S;
    };
    // paint: far to near. What stands still together, under the same camera as a moment ago, is kept as one layer
    S.flush = () => {
      const I = S.items.sort((a, b) => b.d - a.d || a.n - b.n); let i = 0, tag = 0; const now = new Map();
      while (i < I.length) {
        let j = i; while (j < I.length && I[j].still) j++;
        if (j - i > 3) {
          const id = C.id + '#' + tag++, sig = T.hash(I.slice(i, j).map(x => x.id).join(';')) + '_' + (j - i); now.set(id, sig); let e = LAYER.get(id); const plain = I.slice(i, j).every(x => !/^(light|beam|night|air)/.test(x.id));
          if (plain && seen.get(id) === sig) { if (!e || e.sig !== sig) { const c = e ? e.c : canvas(W, H), x = c.getContext('2d'); x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, W, H); S.swap(x, () => { for (let k = i; k < j; k++) I[k].draw(); }); e = { c, sig, t: ++tick }; LAYER.set(id, e); if (LAYER.size > 24) LAYER.delete([...LAYER].sort((a, b) => a[1].t - b[1].t)[0][0]); } e.t = ++tick; ctx.drawImage(e.c, 0, 0); i = j; continue; }
        }
        for (; i < j; i++) I[i].draw(); if (i < I.length) I[i++].draw();
      }
      for (const [k, v] of now) seen.set(k, v); if (seen.size > 400) seen = new Map(now); S.items = [];
    };
    const real = ctx; S.swap = (x, fn) => { const a = ctx; ctx = K.ctx = S.ctx = x; K.retarget(x); fn(); ctx = K.ctx = S.ctx = a; K.retarget(a); };
    S.top = () => { for (const fn of S.overs) { ctx.save(); tone(0, { grey: 0 }); K.reset(1, 5); fn(K); ctx.restore(); } S.overs = []; };
    return S;
  };
  // ---------- grounds
  T.ground = {
    dashes(K, o) { const r = T.rnd(T.hash(o.seed || 'dash')), M = [], N = [], dz = o.gap || 26; for (let z = o.z0 + 5, i = 0; z < Math.min(o.z1, o.cam.p[2] + 3800); z += dz * (1 + Math.max(0, z - o.cam.p[2]) / 900)) { const w = 420 + (z - o.cam.p[2]) * 1.4; for (let x = -w; x < w; x += 45 + r() * 150) if (x > o.x0 && x < o.x1) (i++ % 4 ? M : N).push([x + o.cam.p[0] * 0, z + r() * dz * .6, 18 + r() * 60, 0, .6 + r() * .7]); } K.marks(M, { colour: T.dark(o.base, .2), cm: 1.5, alpha: .75 }); K.marks(N, { colour: T.pale(o.base, .55), cm: 2, alpha: .8 }); },
    // rows of stones; near ones have a drawn edge, far ones melt into dashes. The rows belong to the world, so they stay where they are when the camera moves
    cobbles(K, o) {
      const D = 34, zc = o.cam.p[2], dark = T.dark(o.base, .26), pale = T.pale(o.base, .35), i0 = Math.floor(Math.max(o.z0, zc) / D), M = [], N = []; const fa = o.reach || 900;
      for (let i = i0; i * D < Math.min(o.z1, zc + 4200); i++) {
        const z = i * D, dist = z - zc, far = dist > fa, half = 260 + dist * 1.25, r = T.rnd(i * 31 + 7), W0 = 58; if (far && i % Math.max(1, Math.round(dist / 1100))) continue; const c0 = Math.floor((o.cam.p[0] - half) / W0), c1 = Math.ceil((o.cam.p[0] + half) / W0);
        for (let c = Math.max(c0, Math.ceil(o.x0 / W0)); c * W0 < Math.min(c1 * W0, o.x1); c++) {
          const q = T.rnd(i * 7919 + c * 104729 + 13), x = c * W0 + (i % 2) * 29 + (q() - .5) * 8, w = W0 - 5 - q() * 9, d = D - 5 - q() * 4, k = q();
          if (far) { if (k < .5) M.push([x + w / 2, z, w * .8, 0, .6 + q()]); continue; }
          if (k < .2) K.shape([[x + 5, z], [x + w - 5, z], [x + w, z + d * .5], [x + w - 6, z + d], [x + 6, z + d], [x, z + d * .5]], { fill: k < .1 ? T.pale(o.base, .22) : T.dark(o.base, .09), line: false });
          if (k > .16) M.push([x + w / 2 + (q() - .5) * 8, z - 1, w * (.7 + q() * .25), (q() - .5) * .06, .7 + q() * .7]); if (k > .8) M.push([x + w * .3, z + d * .45, w * .4, 0, .7]); if (k > .86) N.push([x + w / 2, z + d * .8, w * .5, 0, .6]);
        }
      }
      K.marks(M, { colour: dark, cm: 2.6, alpha: .72 }); K.marks(N, { colour: pale, cm: 2.8, alpha: .9 });
    },
    boards(K, o) { const B = o.board || 24, r = T.rnd(5), zc = o.cam.p[2], M = []; for (let i = Math.ceil(o.x0 / B); i * B < o.x1; i++) { const x = i * B, q = T.rnd(i * 77 + 3), k = q(); if (k < .4) K.shape([[x, o.z0], [x + B, o.z0], [x + B, o.z1], [x, o.z1]], { fill: k < .2 ? T.dark(o.base, .1) : T.pale(o.base, .1), line: false }); K.stroke([[x, o.z0], [x, o.z1]], { colour: T.dark(o.base, .45), w: .55, wobble: .5 }); for (let z = o.z0 + q() * 200; z < o.z1; z += 160 + q() * 200) { M.push([x + B / 2, z, B * .96, 0, 1.1]); for (let j = 0; j < 3; j++) M.push([x + 5 + q() * (B - 10), z + 30 + q() * 90, 30 + q() * 60, Math.PI / 2, .5]); } } K.marks(M, { colour: T.dark(o.base, .38), cm: 1, alpha: .6 }); },
    tiles(K, o) { const B = o.tile || 50; for (let i = Math.floor(o.x0 / B); i * B < o.x1; i++) for (let j = Math.floor(Math.max(o.z0, -2000) / B); j * B < Math.min(o.z1, 3000); j++) if ((i + j) & 1) K.shape([[i * B, j * B], [i * B + B, j * B], [i * B + B, j * B + B], [i * B, j * B + B]], { fill: o.second || T.dark(o.base, .3), line: false }); },
  };
  T.cloud = (K, col, seed = 1) => { const r = T.rnd(T.hash(seed)), top = [], n = 5; for (let i = 0; i <= n; i++) top.push([-120 + i * 48 + (r() - .5) * 14, -14 - Math.sin(i / n * Math.PI) * (34 + r() * 22)]); K.shape([[-150, 8, 1], ...top, [150, 8, 1]], { fill: col, line: false, smooth: true, shade: { side: 'b', share: .22, colour: T.dark(col, .1) } }); K.marks([[-190, 6, 130, 0, 1], [180, 0, 160, 0, 1], [20, 16, 240, 0, 1]], { colour: col, cm: 5 }); };
})(typeof window === 'undefined' ? globalThis : window);
