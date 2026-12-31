// cam.js - cameras as functions of t. A camera key k = {p:[x,y,z], l:[x,y,z] (looked at), fov, focus:'l'|metres, ap:lens opening in m, roll}, or the name of a camera of the set.
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k, v3 = (a, b, k) => a.map((x, i) => mix(x, b[i], k));
export const soft = x => { x = cl(x); return x * x * x * (x * (x * 6 - 15) + 10); };
const DEF = { fov: 32, focus: 'l', ap: 0, roll: 0 }, dist = k => Math.hypot(...k.p.map((x, i) => x - k.l[i]));
const full = (k, S) => { if (typeof k === 'string') { const c = S.cams[k]; if (!c) throw new Error(`camera "${k}" is not in the set (${Object.keys(S.cams).join(' ')})`); k = c; } k = { ...DEF, ...k }; if (k.focus === 'l' || k.focus == null) k.focus = dist(k); else if (Array.isArray(k.focus)) k.focus = Math.hypot(...k.p.map((x, i) => x - k.focus[i])); return k; };
const between = (a, b, k) => ({ p: v3(a.p, b.p, k), l: v3(a.l, b.l, k), fov: mix(a.fov, b.fov, k), focus: mix(a.focus, b.focus, k), ap: mix(a.ap, b.ap, k), roll: mix(a.roll, b.roll, k), shutter: a.shutter });
const dolly = (k, z) => ({ ...k, p: v3(k.l, k.p, z), focus: k.focus * z });                              // z < 1 = nearer to the point looked at
export const CAM = {
  soft,
  still: k => (t, u, S) => full(k, S),
  // slow push over the whole shot, straight in time, so it never stops before the cut. to: .94 = 6 % nearer, 1.05 = back. slide:[x,y,z] = travels sideways as well
  push: (k, { to = .95, slide } = {}) => (t, u, S) => { const c = dolly(full(k, S), mix(1, to, u)); if (slide) { const d = slide.map(x => x * (u - .5)); c.p = c.p.map((x, i) => x + d[i]); } return c; },
  // one soft quick move at `at` s; before and after it the camera drifts a little
  move: (k0, k1, { at = .8, dur = .7, drift = .985 } = {}) => (t, u, S) => { const a = full(k0, S), b = full(k1, S), k = soft((t - at) / dur); return dolly(between(a, b, k), mix(1, drift, u)); },
  // any number of keys [[t, k], ...]: smooth through all, no stop at a key
  path: ks => (t, u, S) => { const K = ks.map(([x, k]) => [x, full(k, S)]); if (t <= K[0][0]) return K[0][1]; const n = K.length; if (t >= K[n - 1][0]) return K[n - 1][1]; let i = 0; while (t > K[i + 1][0]) i++; const [t0, a] = K[i], [t1, b] = K[i + 1], x = (t - t0) / (t1 - t0);
    const tan = (j, f) => { const p = K[Math.max(0, j - 1)], q = K[Math.min(n - 1, j + 1)]; return (j === 0 || j === n - 1) ? 0 : (f(q[1]) - f(p[1])) / (q[0] - p[0]) * (t1 - t0); }, h = f => { const A = f(a), B = f(b), x2 = x * x, x3 = x2 * x; return (2 * x3 - 3 * x2 + 1) * A + (x3 - 2 * x2 + x) * tan(i, f) + (3 * x2 - 2 * x3) * B + (x3 - x2) * tan(i + 1, f); };
    return { p: [0, 1, 2].map(j => h(k => k.p[j])), l: [0, 1, 2].map(j => h(k => k.l[j])), fov: h(k => k.fov), focus: h(k => k.focus), ap: h(k => k.ap), roll: h(k => k.roll) }; },
  // travels with somebody: at(t) -> [x,y,z] of the figure; the camera keeps its distance and comes a little late. The exposure is shut, so the figure stays clean
  follow: (k, at, { lag = .12, y = false } = {}) => (t, u, S) => { const c = full(k, S), a = at(0), b = [0, 1, 2, 3].map(i => at(Math.max(0, t - lag * i / 1.5))), m = [0, 1, 2].map(j => b.reduce((s, x) => s + x[j], 0) / 4 - a[j]); if (!y) m[1] = 0; return { ...c, p: c.p.map((x, i) => x + m[i]), l: c.l.map((x, i) => x + m[i]), shutter: 0 }; },
  // a swing so fast that it smears
  whip: (k0, k1, { at = .5, dur = .28 } = {}) => (t, u, S) => { const k = soft((t - at) / dur); return { ...between(full(k0, S), full(k1, S), k), smear: true }; },
  // shakes any camera once: a fall, a crash
  shake: (cam, { at = 0, amp = .012, dur = .35 } = {}) => (t, u, S) => { const c = (typeof cam === 'function' ? cam : CAM.still(cam))(t, u, S), x = t - at; if (x < 0 || x > dur) return c; const e = amp * Math.pow(1 - x / dur, 2) * dist(c), a = [Math.sin(x * 60) * .5, Math.cos(x * 74), 0].map(v => v * e); return { ...c, shutter: .16, p: c.p.map((v, i) => v + a[i]), l: c.l.map((v, i) => v + a[i]) }; },          // a drawn shake is sharp in every picture
  // any camera with changes laid over it
  with: (cam, o) => (t, u, S) => ({ ...(typeof cam === 'function' ? cam : CAM.still(cam))(t, u, S), ...(typeof o === 'function' ? o(t, u, S) : o) }),
};
export { full };
