/* act.js - a little score becomes acting. TOON.act(name, [{t, ...}], opts) -> state(t); state.x = where the actor is (cm from its place): S.actor(name, [x0 + st.x, z], st)
   One line of the score may hold several of these:
   do:'pose' [o:{..} dur:.42]   do:'walk'|'run'|'sneak' to:x [speed, then:'stand']   do:'thrown' to:x [h, spin, dur, from]   do:'jump' h [to]
   ex:'smug'   turn:-1..1   look:[x,y] | null   arms:{L|R:{to:[x,y], hand, ...}|null}   hold:{L|R|both: fn|null}   say:seconds   blink:true   lean, tilt
   By themselves: a pull back before a move, a little too far, settling; the head leads, the arms follow; steps to a new stand; blinks, breath, small shifts of weight. */
(function (g) {
  const T = g.TOON, { clamp, lerp } = T, cosi = x => .5 - .5 * Math.cos(Math.PI * clamp(x)), KEYS = [[0, 0], [.24, -.13], [.62, 1.1], [.82, .975], [1, 1]], SOFT = [[0, 0], [.14, -.03], [.72, 1.03], [1, 1]];
  const curve = (ks, u) => { if (u <= 0) return 0; if (u >= 1) return 1; for (let i = 1; i < ks.length; i++) if (u <= ks[i][0]) return lerp(ks[i - 1][1], ks[i][1], cosi((u - ks[i - 1][0]) / (ks[i][0] - ks[i - 1][0]))); return 1; };
  const GO = { walk: 108, run: 290, sneak: 62 };
  T.act = function (name, score, opts) {
    opts = opts || {}; const s = T.cast.get(name); if (!s) throw new Error('TOON.act: nobody called "' + name + '"'); const k = s.dim ? s.dim.k : 1, A = T._a, FX = T._f, ev = score.slice().sort((a, b) => a.t - b.t), seed = s.seed + (opts.seed || 0) * 31, ph = (seed % 97) / 97;
    const poses = [{ t: -9, name: opts.pose || 'stand', o: { dir: opts.dir || 1 }, dur: .01, x: opts.x || 0, plain: 1 }], moves = [], faces = [{ t: -9, ex: opts.ex || 'neutral' }], turns = [], looks = [], holds = [], talks = [], arms = { L: [], R: [] }, hits = []; let x = opts.x || 0, dir = opts.dir || 1;
    for (const e of ev) {
      const o = { ...(e.o || {}) }; if (e.dir) dir = e.dir;
      if (GO[e.do]) {
        const dx = e.to - x, L = Math.abs(dx); if (L > 1) dir = Math.sign(dx); if (e.back) dir = -dir; const v = (e.speed || GO[e.do] * Math.sqrt(k)), a = Math.min(.24, L / v), step0 = (e.step || (e.do === 'run' ? 118 : e.do === 'sneak' ? 44 : 60)) * k, n = Math.max(1, Math.round(L / step0)), step = L / n, dur = L / v + a, m = { t: e.t, dur, x0: x, x1: e.to, L, v, a };
        moves.push(m); poses.push({ t: e.t, name: e.do, o: { ...o, dir, step: step / k, ph: e.do === 'run' ? .15 : .3 }, dur: .26, plain: 1, move: m, sg: e.back ? -1 : 1 }); x = e.to; if (e.then !== false) poses.push({ t: e.t + dur - .08, name: e.then || 'stand', o: { ...(e.thenO || {}), dir }, dur: .36, soft: 1 });
      } else if (e.do === 'thrown') {
        const to = e.to == null ? x + 150 * dir : e.to, sd = Math.sign(to - x) || dir, dur = e.dur || .8, m = { t: e.t, dur, x0: x, x1: to, air: 1, h: e.h == null ? 95 : e.h, from: e.from || 0, spin: (e.spin == null ? 1 : e.spin) * sd }; moves.push(m); x = to; dir = e.face || dir; poses.push({ t: e.t, name: 'fall', o: { ...o, dir }, dur: .14, plain: 1 }, { t: e.t + dur - .02, name: e.then || 'land', o: { dir }, dur: .1, plain: 1, land: 1 }); hits.push({ t: e.t + dur, k: .2 }); if (!e.ex) faces.push({ t: e.t, ex: 'scared' }, { t: e.t + dur + .05, ex: 'shocked' });
      } else if (e.do === 'jump') {
        const to = e.to == null ? x : e.to, dur = e.dur || .55; poses.push({ t: e.t, name: 'crouch', o: { ...o, dir }, dur: .2, plain: 1 }, { t: e.t + .2, name: e.pose || 'cheer', o: { ...o, dir }, dur: .16, plain: 1 }, { t: e.t + .2 + dur - .04, name: e.then || 'stand', o: { dir }, dur: .3, soft: 1 }); moves.push({ t: e.t + .2, dur, x0: x, x1: to, air: 1, h: e.h || 34, from: 0, spin: 0 }); hits.push({ t: e.t + .2 + dur, k: .09 }); x = to;
      } else if (e.do) { if (!T.poses[e.do]) throw new Error('TOON.act(' + name + '): no pose "' + e.do + '"'); poses.push({ t: e.t, name: e.do, o: { ...o, dir }, dur: e.dur || .5, soft: e.soft }); }
      if (e.x != null) { moves.push({ t: e.t, dur: 1e-3, x0: e.x, x1: e.x, L: 0 }); x = e.x; }
      if (e.ex) faces.push({ t: e.t, ex: e.ex, dur: e.exDur }); if (e.turn != null) turns.push({ t: e.t, v: e.turn }); if (e.look !== undefined) looks.push({ t: e.t, p: e.look, follow: e.turn == null && e.follow !== false }); if (e.hold !== undefined) holds.push({ t: e.t, h: e.hold }); if (e.say) talks.push({ t: e.t, d: e.say }); if (e.blink) hits.push({ t: e.t, b: 1 });
      if (e.arms) for (const q of ['L', 'R']) if (q in e.arms) arms[q].push({ t: e.t, a: e.arms[q], dur: e.dur || .34 });
    }
    poses.sort((a, b) => a.t - b.t); faces.sort((a, b) => a.t - b.t);
    const blinks = []; { const r = T.rnd(seed + 5); let q = .6 + 2.6 * r(); while (q < (opts.until || 600)) { blinks.push(q); if (r() < .16) blinks.push(q + .24); q += 1.9 + 3.3 * r(); } for (const h of hits) if (h.b) blinks.push(h.t); for (const f of faces) if (f.t > 0) blinks.push(f.t + .05); blinks.sort((a, b) => a - b); }
    const distOf = (m, t) => { const u = clamp(t - m.t, 0, m.dur), { v, a, L, dur } = m; if (!L) return 0; return u < a ? v * u * u / (2 * a) : u < dur - a ? v * (u - a / 2) : L - v * (dur - u) * (dur - u) / (2 * a); };
    const at = t => { let x = opts.x || 0, lift = 0, rot = 0; for (const m of moves) { if (t < m.t) break; const u = clamp((t - m.t) / m.dur); if (m.air) { x = lerp(m.x0, m.x1, u); lift = u >= 1 ? 0 : m.from * (1 - u) * (1 - u * .4) + m.h * 4 * u * (1 - u); rot = u >= 1 ? 0 : m.spin * 360 * (u * .82 + .18 * u * u); if (t > m.t + m.dur && m.spin && t < m.t + m.dur + .2) lift = 7 * Math.sin(Math.PI * (t - m.t - m.dur) / .2); } else x = m.L ? m.x0 + Math.sign(m.x1 - m.x0) * distOf(m, t) : m.x1; } return { x, lift, rot }; };
    const fps2 = opts.twos === false ? 0 : opts.twos || 12;
    const f = function (time) {
      const t = fps2 ? Math.floor(time * fps2 + 1e-4) / fps2 : time, pos = at(t); let v = null, still = 1;
      for (const p of poses) {
        if (t < p.t) break; const u = (t - p.t) / p.dur; let o = p.o; if (p.move) o = { ...o, dist: distOf(p.move, t) * p.sg }; const w = u < 1 || p === poses[poses.length - 1] || true ? A.resolve(s, A.vec(s, p.name, o, Math.max(0, t - p.t))) : null; if (!v || u >= 1) { v = w; still = p.move && t < p.move.t + p.move.dur ? 0 : 1; continue; } if (u > .5) still = p.move ? 0 : 1;
        const C = p.plain ? null : p.soft ? SOFT : KEYS, E = q => C ? curve(C, q) : cosi(q); v = A.mixVec(v, w, E(u), E(u - (p.plain ? 0 : .055 / p.dur)), E(u + (p.plain ? 0 : .05 / p.dur))); if (!p.plain) { const dip = Math.sin(Math.PI * clamp(u / .42)) * (p.soft ? 1.4 : 4) * k; v.h += dip; }
      }
      for (const q of ['L', 'R']) if (arms[q].length) { let cur = v[q]; const base = v[q]; for (const e of arms[q]) { if (t < e.t) break; let tg = base; if (e.a) { let a = typeof e.a === 'string' ? { at: e.a } : { ...e.a }; if (typeof a.to === 'string') { a.at = a.to; delete a.to; } if (Array.isArray(a.to)) a.to = [a.to[0] - pos.x, a.to[1]]; tg = A.resolve(s, { ...v, [q]: a })[q]; } const u = (t - e.t) / e.dur; cur = u >= 1 ? tg : A.mixVec({ ...v, [q]: cur }, { ...v, [q]: tg }, curve(KEYS, u))[q]; } v = { ...v, [q]: cur }; }
      // the head: where it looks it turns, a little later than the eyes
      let look = null, turn = v.turn; for (const l of looks) { if (t < l.t) break; const kk = cosi((t - l.t) / .1), p = l.p ? [l.p[0] - pos.x, l.p[1]] : null; look = p && look ? [lerp(look[0], p[0], kk), lerp(look[1], p[1], kk)] : p; if (l.follow) { const kh = curve(SOFT, (t - l.t - .06) / .32), tt = p ? clamp(p[0] / 75, -.85, .85) : v.turn; turn = lerp(turn, Math.abs(tt) < .15 ? .15 * Math.sign(tt || 1) : tt, kh); } }
      for (const e of turns) { if (t < e.t) break; turn = lerp(turn, e.v, curve(SOFT, (t - e.t) / .3)); }
      let fv = null; for (const e of faces) { if (t < e.t) break; const w = FX.full(FX.EX[e.ex] || FX.EX.neutral), u = (t - e.t) / (e.dur || .2); fv = !fv || u >= 1 ? w : FX.mixv(fv, w, curve(SOFT, u)); }
      let blink = 0; for (const b of blinks) { const q = Math.abs(t - b); if (q < .045) blink = 1; else if (q < .1) blink = Math.max(blink, .55); if (b > t + 1) break; }
      let talk = 0; for (const e of talks) if (t >= e.t && t < e.t + e.d) { const q = t - e.t, env = Math.min(1, q * 9, (e.d - q) * 9), sy = Math.abs(T.noise(q * 6.3 + ph * 40, seed)), gap = T.noise(q * 1.1 + 7, seed + 2) > .72 ? 0 : 1; talk = clamp((.12 + 1.15 * sy) * env * gap); } if (opts.talk) talk = clamp(opts.talk(time));
      const hold = {}; for (const h of holds) { if (t < h.t) break; if (!h.h) { for (const q of Object.keys(hold)) delete hold[q]; } else for (const q of Object.keys(h.h)) { if (h.h[q]) hold[q] = h.h[q]; else delete hold[q]; } }
      let squash = 0; for (const h of hits) if (h.k && t >= h.t - .01 && t < h.t + .34) { const q = (t - h.t) / .34; squash = h.k * Math.cos(q * 9) * Math.pow(1 - q, 2); }
      const n = (r, i) => T.noise(t * r + ph * 50 + i * 9.1, seed % 300 + i), br = Math.sin((t / 3.3 + ph) * 2 * Math.PI) * still;
      const x1 = at(t - .1).x, x2 = at(t - .3).x, sw = clamp((x2 - x1) / 40, -1, 1) + (Math.abs(x1 - at(t).x) < .5 && Math.abs(at(t - .6).x - x1) > 4 ? .5 * Math.sin(t * 14) : 0) + n(.5, 5) * .15; return { vec: v, t, swing: sw, dir: v.f, x: pos.x, lift: pos.lift, rot: pos.rot, turn: clamp(turn + n(.3, 1) * .04 * still, -1, 1), look, hold, squash, face: { v: fv, talk, blink }, bend: .7 * br + talk * 1.6 * Math.sign(v.f), shrug: .55 * (br + 1) * .6, tilt: n(.34, 2) * 1.7 * still + (talk ? T.noise(t * 2.6, seed + 4) * 4.5 : 0), px: n(.21, 3) * 1.5 * still, moving: !still };
    };
    f.end = Math.max(...moves.map(m => m.t + m.dur), ...poses.map(p => p.t + p.dur), 0); f.at = at; return f;
  };
})(typeof window === 'undefined' ? globalThis : window);

/* gear.js - small things for the hand. hold:{R:{draw:TOON.gear.cup()}} ; both hands: hold:{both:{rot:'hands',draw:TOON.gear.scythe()}}
   Drawn in cm around the grip. Every one: (o) -> K => ... */
(function (g) {
  const T = g.TOON, G = T.gear = {}, wood = '#8a6a3a', iron = '#98a0ac', ink = K => (K.look && K.look.ink) || '#17163a', pole = (K, a, b, cm, c) => K.stroke([a, b], { cm: cm || 3, colour: c || wood, edge: true, seed: 'pole' });
  G.scythe = o => K => { pole(K, [-48, 0], [86, 0]); pole(K, [-22, 0], [-22, -9], 2.4); pole(K, [18, 0], [18, -9], 2.4); K.shape([[82, -3], [89, 2], [82, 11], [66, 19], [44, 23], [24, 22], [44, 17], [64, 11], [76, 4]], { fill: iron, smooth: true, seed: 'blade', hatch: { side: 'b', gap: 4, share: .3, w: .5 } }); };
  G.staff = (o = {}) => K => pole(K, [0, -(o.up || 90)], [0, o.down || 95], o.cm || 3.4);
  G.halberd = (o = {}) => K => { const u = -(o.up || 104); pole(K, [0, u + 6], [0, o.down || 92], 3.2); K.shape([[-1.6, u + 4], [0, u - 27], [1.6, u + 4]], { fill: iron, seed: 'spike' }); K.shape([[1, u + 4], [10, u - 1], [17, u - 5], [18, u + 10], [15, u + 24], [9, u + 18], [1, u + 17]], { fill: iron, seed: 'axe', hatch: { side: 'b', gap: 2.6, share: .35, w: .5 } }); K.shape([[-1, u + 5], [-12, u + 9], [-1, u + 14]], { fill: iron, seed: 'hook' }); };
  G.cup = (o = {}) => K => { K.shape([[-4.4, -5.4, 1], [4.4, -5.4, 1], [3.8, 5.6, 1], [-3.8, 5.6, 1]], { fill: o.colour || '#a4703a', seed: 'cup', hatch: { side: 'r', gap: 2, share: .4, w: .5 } }); K.stroke([[-4.2, -2.6], [4.2, -2.6]], { w: .6 }); };
  G.coin = (o = {}) => K => { K.ellipse(0, -1, (o.r || 3), (o.r || 3), { fill: '#d9dce0', w: .8 }); K.stroke([[0, -2.6], [0, .6]], { w: .5 }); K.stroke([[-1.6, -1], [1.6, -1]], { w: .5 }); };
  G.spoon = o => K => { pole(K, [0, 14], [0, -30], 2); K.ellipse(0, -36, 5, 7.4, { fill: '#a07a46', seed: 'spoon', hatch: { side: 'r', gap: 2.2, share: .5, w: .5 } }); };
  G.quill = o => K => { K.shape([[0, 9], [-2.4, -4], [2, -20], [9, -30], [8, -14], [3, -2]], { fill: '#fbf1dc', smooth: true, seed: 'quill' }); K.stroke([[0, 9], [3, -8], [8, -27]], { w: .6 }); for (const y of [-8, -13, -18]) K.stroke([[4 - y * -.02, y], [7, y - 3]], { w: .45 }); };
  G.tally = o => K => { K.shape([[-19, -2.2], [19, -1.8], [19, 2.2], [-19, 2]], { fill: '#c9a46a', seed: 'tally' }); for (let i = 0; i < 9; i++) K.stroke([[-15 + i * 3.4, -1.8], [-14.6 + i * 3.4, .6]], { w: .7 }); };
  G.rake = o => K => { pole(K, [0, -86], [0, 60], 2.8); pole(K, [-17, -86], [17, -86], 3.2); for (let i = 0; i < 7; i++) K.stroke([[-15 + i * 5, -86], [-15 + i * 5, -95]], { cm: 1.6, colour: wood, edge: true }); };
  G.paper = (o = {}) => K => { K.shape([[-9, -22], [10, -24], [11, 8], [-8, 10]], { fill: '#f6ecd2', seed: 'paper' }); for (let i = 0; i < 6; i++) K.stroke([[-6, -17 + i * 4], [(i % 3 ? 7 : 3), -18 + i * 4]], { w: .5 }); };
})(typeof window === 'undefined' ? globalThis : window);
