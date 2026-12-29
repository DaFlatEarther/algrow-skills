// drawn_probe.js - what the drawing says about its people, 24 times a second, without painting the scenes (drawn.py check).
// Feet: a foot on the floor stays where it is (not judged for somebody who walks towards us or away, or so far off that nobody sees it). Arms: never longer than they are. Eyes (looked at 8 times a second on people near enough): the pupil inside its white. The hero: large enough to be found.
(hero => {
  const T = TOON, FPS = 24, out = [], say = (check, shot, t, what) => out.push(`${check} ${shot} ${t.toFixed(2)} s: ${what}`), dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const c = document.createElement('canvas'); c.width = 1920; c.height = 1080; const ctx = c.getContext('2d'), arms = {}, stage = T.stage, actor = T.actor;
  let seen = [], last = null;
  const ec = document.createElement('canvas'); ec.width = ec.height = 16; const E = T.ink(ec.getContext('2d'), T.look), had = window.TOON_SEEN, eye = {};
  if (!actor || !T.shots) return ['error film 0 s: no actor or no shots to look at'];
  T.actor = (n, s) => (last = actor(n, s));
  for (const s of T.shots) {
    const was = {}, slide = {}, small = { from: null };
    for (let f = 0; f < (s.t1 - s.t0) * FPS - .5; f++) {
      const t = f / FPS, S = stage(ctx, s.look ? { ...T.look, ...s.look } : T.look, t), draw = S.actor; seen = [];
      S.time = s.t0 + t; S.shot = s;
      S.actor = (n, pos, st = {}, o = {}) => { last = null; const r = draw(n, pos, st, o); if (last && last.points) { const q = pos.length === 3 ? pos : [pos[0], 0, pos[1]]; seen.push({ n, q, o, A: last, p: S.at(...q) }); } return r; };
      try { s.draw(S, t, t / (s.t1 - s.t0)); } catch (e) { say('error', s.id, s.t0 + t, String(e.message || e)); break; }
      const nth = {}; let H = null;
      for (const { n, q, o, A, p } of seen) {
        const key = n + (nth[n] = (nth[n] || 0) + 1), P = A.points, k = (o.scale || 1), sx = (o.sx || 1), J = A.joints, on = p.X > -100 && p.X < 2020 && p.s > 0;
        if (P.feet && !o.rot && q[1] < 1 && on) P.feet.forEach((ft, i) => {
          const id = key + i, at = [q[0] + ft[0] * k * sx, q[2]], b = was[id]; was[id] = ft[2] ? at : null; if (!ft[2] || !b || Math.abs(at[1] - b[1]) > .05) { slide[id] = 0; return; }
          const d = dist(at, b); slide[id] = d > .6 ? (slide[id] || 0) + d : 0;
          if (slide[id] > 9 && slide[id] * p.s > 16 && slide[id] < 1e8) { say('foot-slide', s.id, s.t0 + t, `${n}: a foot on the floor moves ${Math.round(slide[id])} cm`); slide[id] = 1e9; }
        });
        if (J && J.arms) for (const side of ['L', 'R']) { const a = J.arms[side]; if (a && a.s && a.e && a.w) { const l = (dist(a.s, a.e) + dist(a.e, a.w)); (arms[n + side] = arms[n + side] || []).push([l, s.id, s.t0 + t]); } }
        if (f % 3 === 0 && on && p.s > .6 && A.draw && !eye[s.id + n]) {
          window.TOON_SEEN = []; try { E.reset(1, 1); A.draw(E); } catch (e) { /* said by the pictures */ }
          for (const w of window.TOON_SEEN) for (const e of w.eyes || []) if (e[5] > 0 && Math.hypot(e[3] - e[0], e[4] - e[1]) + e[5] > e[2] * 1.15 && !eye[s.id + n]) { eye[s.id + n] = 1; say('eye-out', s.id, s.t0 + t, `${n}: a pupil outside the white of its eye`); }
        }
        if (n === hero && A.bounds) H = { h: (A.bounds[3] - A.bounds[1]) * p.s * k, on };
      }
      const lost = H && H.on && H.h < 86; if (lost && small.from == null) small.from = t; if (!lost) small.from = null; if (small.from != null && t - small.from >= 1.5 && !small.said) { small.said = true; say('hero-lost', s.id, s.t0 + small.from, `the hero is ${Math.round(H.h)} px high for more than 1.5 s, 86 at least`); }
    }
  }
  for (const [k, v] of Object.entries(arms)) { const l = v.map(x => x[0]).sort((a, b) => a - b), full = l[Math.floor(l.length * .9)], x = v.find(x => x[0] > full * 1.1); if (x) say('arm-stretch', x[1], x[2], `${k.slice(0, -1)}: an arm ${Math.round((x[0] / full - 1) * 100)} % longer than elsewhere`); }
  T.actor = actor; window.TOON_SEEN = had; return out;
})
