/* c_head.js (cast) - a head from a few numbers (F) and a face that is DRAWN on it as clean shapes: eyes (white, iris, pupil, light, lids), brows, mouth with teeth and tongue, blush, soot.
   Units: head heights. y 0 = chin, 1 = crown, x + = the person's own left, z + = front. All face numbers of a person: DEF below; expressions: EX. */
import * as THREE from 'three';
import { D, PI, clamp, lerp, sm, bump, add, sub, mul, dot, len, nor, cross, mixv, curve, grid, stack, tube, ball, ribbon, line, mix, shadeOf, inkOf, rnd } from './c_geo.js';
const { sin, cos, abs, max, min, sqrt, pow, hypot, round } = Math;

export const DEF = {
  w: 1, jaw: 1, chin: 1, cheek: 0, long: 0, deep: 1, skull: 1,                       // width of all, of the jaw, of the chin; cheek 0..1 fuller; long = chin further down; skull = width above the ears
  eye: { x: .156, y: .480, w: .088, up: .078, low: .040, tilt: .10, r: .052, iris: '#7a4a26', white: '#fffaf0', lash: 0, lid: 0, peak: .05, line: .017 },
  brow: { x: .165, y: .622, w: .185, h: .034, arch: .020, tilt: 0 },
  nose: { y: .325, top: .52, w: .062, h: .090, base: .284, round: 0, wing: .4, bridge: .022 },
  mouth: { y: .182, w: .118, lips: null, h: .16, gap: 0 },
  ear: { y: .425, s: 1, out: 1 }, blush: .5, age: 0, freckles: 0,
  skin: '#f2bd94', shade: null, hair: '#3a2430',
};
const deep = (a, b) => { const r = { ...a }; for (const k in b) r[k] = b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) && a[k] && typeof a[k] === 'object' ? deep(a[k], b[k]) : b[k]; return r; };
export const faceOf = f => deep(DEF, f || {});

//            y     W     front  back   nf   nb
const ROWS = [[-.012, .012, .335, .300, 2, 2], [.004, .100, .404, .225, 2, 2], [.045, .172, .434, .115, 2.05, 2], [.110, .238, .440, -.010, 2.1, 2], [.190, .292, .434, -.150, 2.15, 2], [.290, .330, .428, -.285, 2.2, 2.1], [.400, .349, .426, -.385, 2.2, 2.2], [.520, .355, .426, -.450, 2.2, 2.2], [.640, .350, .416, -.472, 2.2, 2.2], [.750, .328, .380, -.460, 2.15, 2.2], [.850, .282, .308, -.412, 2.1, 2.1], [.930, .210, .208, -.318, 2, 2], [.980, .122, .092, -.200, 2, 2], [1.0, .012, -.03, -.06, 2, 2]];
/** the form of a head. all in metres, chin at `at` = [0, y, z], hd = height of the head */
export function headForm(F, hd, at) {
  const rows = ROWS.map(([y, W, a, b, nf, nb]) => { const j = lerp(F.chin, F.jaw, sm(.02, .22, y)), k = lerp(j, 1, sm(.18, .42, y)); let w = W * F.w * k * lerp(1, F.skull, sm(.5, .75, y)) * (1 + .13 * F.cheek * bump(y, .26, .20)); const Y = y < .3 ? y - F.long * (1 - sm(0, .3, y)) : y; return [at[1] + Y * hd, w * hd, at[2] + (a + .02 * F.cheek * bump(y, .27, .16)) * hd * lerp(1, F.deep, .5), at[2] + b * F.deep * hd, nf, nb]; });
  const S = stack(rows), c = [0, at[1] + .47 * hd, at[2] - .02 * hd], R = [.36 * F.w, .60, .47], base = S.nrm;
  // light goes over the head as over an egg: ONE clean border between light and shadow
  S.soft = (p, n) => nor(add(mul(n, .42), nor([(p[0] - c[0]) / R[0] ** 2, (p[1] - c[1]) / R[1] ** 2, (p[2] - c[2]) / R[2] ** 2]), .58));
  S.hd = hd; S.c = at; S.F = F; const X0 = .40, nx = 60, ny = 90, Y0 = -.12, Y1 = 1.0, tab = []; for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { const q = S.on((i / nx * 2 - 1) * X0 * hd, at[1] + lerp(Y0, Y1, j / ny) * hd); tab.push([...q.p.slice(2), ...S.soft(q.p, q.n), ...q.n]); }
  // point of the face under (x, y) in head heights, quick (table)
  S.face = (x, y) => { const a = clamp((x / X0 + 1) / 2, 0, .9999) * nx, b = clamp((y - Y0) / (Y1 - Y0), 0, .9999) * ny, i = a | 0, j = b | 0, p = a - i, q = b - j, A = tab[j * (nx + 1) + i], B = tab[j * (nx + 1) + i + 1], C = tab[(j + 1) * (nx + 1) + i], E = tab[(j + 1) * (nx + 1) + i + 1], r = Array(7); for (let k = 0; k < 7; k++) r[k] = (A[k] * (1 - p) + B[k] * p) * (1 - q) + (C[k] * (1 - p) + E[k] * p) * q; return { p: [x * hd, at[1] + y * hd, r[0]], s: [r[1], r[2], r[3]], n: [r[4], r[5], r[6]] }; };
  S.jaw = p => { const y = (p[1] - at[1]) / hd, z = (p[2] - at[2]) / hd; return sm(.30, .10, y) * sm(-.12, .14, z); };
  S.width = y => S.f(S.v(at[1] + y * hd))[1];
  return S;
}
/** nose: a clean wedge or a button. returns {g, on(x,y)} (surface of the face with the nose, for pen lines) */
export function noseForm(S) {
  const F = S.F, n = F.nose, hd = S.hd, r = n.round, prof = curve([[n.top, -.004, n.bridge * .8], [lerp(n.top, n.y, .45), n.h * .30, n.bridge], [lerp(n.top, n.y, .82), n.h * .82, lerp(n.bridge, n.w, .5)], [n.y, n.h, n.w * .92], [lerp(n.y, n.base, .62), n.h * .74, n.w], [n.base, n.h * .10, n.w * .86], [n.base - .006, -.006, n.w * .7]], { m: 2 }), q = lerp(1.55, 2.3, r);
  const at = (u, v) => { const [y, h, w] = prof(v), x = (u * 2 - 1) * w, k = abs(u * 2 - 1), f = S.face(x, y), e = max(0, 1 - pow(k, q)) * h - .006 * pow(k, 6); return add(f.p, f.n, e * hd); };
  const nn = (u, v) => { const e = .008, a = cross(sub(at(min(1, u + e), v), at(max(0, u - e), v)), sub(at(u, min(1, v + e)), at(u, max(0, v - e)))), N = nor(a), f = S.face((u * 2 - 1) * prof(v)[2], prof(v)[0]), k = sm(.02, .30, (1 - pow(abs(u * 2 - 1), q)) * prof(v)[1] / n.h); const M = dot(N, f.n) < 0 ? mul(N, -1) : N; return nor(mixv(f.s, M, k)); };
  const g = grid(at, 22, 30, { nrm: nn }); const t = g.T[300]; if (dot(cross(sub(g.P[t[1]], g.P[t[0]]), sub(g.P[t[2]], g.P[t[0]])), g.N[t[0]]) < 0) g.T = g.T.map(([a, b, c]) => [a, c, b]);
  const wings = n.wing > .1 ? [1, -1].map(s => { const f = S.face(s * n.w * .84, n.base + .026); return ball(add(f.p, f.n, .012 * hd), [n.w * .30 * hd, .026 * n.wing * 1.6 * hd, .030 * hd], { seg: 12, rings: 8 }); }) : [];
  return { g, wings, at, lk: (p, uv) => sm(.45, .8, uv[1]) * .75 };
}

// ---------- expressions. eye: open 1 = normal, 0 = shut; low = lower lid up (smile); arc = how a shut eye bends (-1 lashes down .. 1 laughing). brow: up, inn (inner end up +, down -), one (only his left goes up). mouth: open, wide, round, smile, side, press, teeth
const E = (e = {}, b = {}, m = {}) => ({ open: 1, low: 0, arc: -.6, big: 0, up: 0, inn: 0, one: 0, bl: 0, mo: 0, wide: 0, round: 0, smile: 0, side: 0, press: 0, teeth: .7, puff: 0, ...e, ...b, ...m });
export const EX = {
  neutral: E({}, {}, { smile: .12 }),
  dry: E({ open: .66 }, { up: -.10, one: .55 }, { smile: 0, side: .30, press: .5 }),
  half: E({ open: .50 }, { up: -.12 }, { smile: .02, press: .3 }),
  smile: E({ open: .96, low: .28 }, { up: .18 }, { smile: .75, wide: .25 }),
  big: E({ open: .90, low: .46 }, { up: .45 }, { smile: 1, wide: .55, mo: .42, teeth: 1 }),
  laugh: E({ open: 0, arc: 1, low: .4 }, { up: .55 }, { smile: 1, wide: .6, mo: .85, teeth: .8 }),
  surprised: E({ open: 1.22, big: .10 }, { up: .95, inn: .15 }, { mo: .42, round: .75, teeth: 0 }),
  shocked: E({ open: 1.42, big: .35 }, { up: 1.25, inn: .35 }, { mo: .95, round: .25, wide: .1, teeth: .8 }),
  worried: E({ open: 1.02 }, { up: .35, inn: .85 }, { smile: -.55, wide: -.1 }),
  proud: E({ open: .34, low: .1 }, { up: .60 }, { smile: .75, press: .5, side: .12, wide: .1 }),
  sad: E({ open: .74 }, { up: .05, inn: 1.05 }, { smile: -.75, wide: -.2 }),
  shut: E({ open: 0, arc: -.75 }, {}, { smile: .15 }),
  calm: E({ open: .94 }, { up: .05 }, { smile: .32 }),
  angry: E({ open: .72, low: .12 }, { up: -.35, inn: -.9 }, { smile: -.45, press: .5 }),
  sip: E({ open: .55 }, { up: .2 }, { round: .8, wide: -.4, press: .2 }),
  strain: E({ open: .10, arc: -.2, low: .4 }, { up: -.3, inn: -.6 }, { mo: .22, wide: .7, teeth: 1.6 }),
  dazed: E({ open: .84, big: -.2 }, { up: .5, inn: .35, one: .3 }, { mo: .16, wide: -.25, teeth: 0 }),
};
EX.shock = EX.shocked; EX.surprise = EX.surprised; EX.brow = EX.dry; EX.stand = EX.neutral;
export const mixEx = (a, b, k) => { const r = {}; for (const q in a) r[q] = lerp(a[q], b[q] ?? 0, k); return r; };
export const exOf = e => { if (!e) return EX.neutral; if (typeof e === 'string') { if (!EX[e]) throw new Error(`no expression "${e}": ${Object.keys(EX).join(' ')}`); return EX[e]; } if (Array.isArray(e)) return mixEx(exOf(e[0]), exOf(e[1]), clamp(e[2] ?? .5)); return { ...exOf(e.base), ...e, base: 0 }; };

// ---------- the moving drawing: one mesh whose points are written new when the face changes
const lin = h => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; };
export class Drawing {
  /** S = headForm, bone = index of the head bone, q = fineness (1 near, .5 crowd) */
  constructor(S, { max: n = 5200, bone = 0, jaw = 0, gid = 1 } = {}) {
    this.S = S; this.n = n; const g = this.geometry = new THREE.BufferGeometry(), A = (k, s) => { const a = new THREE.BufferAttribute(new Float32Array(n * s), s); a.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, a); return a.array; }; this.P = A('position', 3); this.N = A('normal', 3); this.C = A('color', 3); this.H = A('shade', 3); A('gid', 1).fill(gid); const wi = new Uint16Array(n * 4), ww = new Float32Array(n * 4); for (let i = 0; i < n; i++) { wi[i * 4] = bone; ww[i * 4] = 1; } g.setAttribute('skinIndex', new THREE.BufferAttribute(wi, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(ww, 4)); this.I = new Uint16Array(n * 6); const ix = new THREE.BufferAttribute(this.I, 1); ix.setUsage(THREE.DynamicDrawUsage); g.setIndex(ix); this.col = new Map(); this.drop = 0;
  }
  begin() { this.v = 0; this.i = 0; this.z = 0; }
  end() { const a = this.geometry.attributes; for (const k of ['position', 'normal', 'color', 'shade']) a[k].needsUpdate = true; this.geometry.index.needsUpdate = true; this.geometry.setDrawRange(0, this.i); }
  put(x, y, c, s, e) { const S = this.S, dy = this.drop * sm(.30, .10, y + this.drop * .6), f = S.face(x, y + dy), i = this.v * 3, h = e * S.hd; this.P[i] = f.p[0] + f.n[0] * h; this.P[i + 1] = f.p[1] - dy * S.hd + f.n[1] * h; this.P[i + 2] = f.p[2] + f.n[2] * h; this.N[i] = f.s[0]; this.N[i + 1] = f.s[1]; this.N[i + 2] = f.s[2]; this.C[i] = c[0]; this.C[i + 1] = c[1]; this.C[i + 2] = c[2]; this.H[i] = s[0]; this.H[i + 1] = s[1]; this.H[i + 2] = s[2]; return this.v++; }
  pair(c) { if (!this.col.has(c)) { const [a, b] = Array.isArray(c) ? c : [c, shadeOf(c)]; this.col.set(c, [lin(a), lin(b)]); } return this.col.get(c); }
  /** area between two lines of points; k = rows in between (for tall areas) ; every new area lies a little above the last */
  strip(A, B, c, k = 1, lift) { const [a, b] = this.pair(c), e = lift ?? (.0035 + (this.z++) * .00042), m = A.length; if (this.v + m * (k + 1) > this.n) return; const v0 = this.v; for (let r = 0; r <= k; r++) for (let i = 0; i < m; i++) this.put(lerp(A[i][0], B[i][0], r / k), lerp(A[i][1], B[i][1], r / k), a, b, e); for (let r = 0; r < k; r++) for (let i = 0; i < m - 1; i++) { const p = v0 + r * m + i, q = p + m; this.I[this.i++] = p; this.I[this.i++] = p + 1; this.I[this.i++] = q; this.I[this.i++] = p + 1; this.I[this.i++] = q + 1; this.I[this.i++] = q; } }
  /** pen line through points, w = width, prof(u) = own thickness, else thin at the ends */
  pen(pts, w, c, { n = 16, t0 = .4, t1 = .4, prof, raw } = {}) { const f = raw ? null : pts.length > 2 ? curve(pts, { m: 2 }) : u => mixv(pts[0], pts[1], u), Q = raw ? pts : Array.from({ length: n + 1 }, (_, i) => f(i / n)), m = Q.length, A = [], B = []; for (let i = 0; i < m; i++) { const a = Q[max(0, i - 1)], b = Q[min(m - 1, i + 1)], x = b[0] - a[0], y = b[1] - a[1], l = hypot(x, y) || 1, u = i / (m - 1), k = prof ? prof(u) : min(1, t0 ? .1 + .9 * sin(min(1, u / t0) * PI / 2) : 1, t1 ? .1 + .9 * sin(min(1, (1 - u) / t1) * PI / 2) : 1), r = w * k / 2; A.push([Q[i][0] - y / l * r, Q[i][1] + x / l * r]); B.push([Q[i][0] + y / l * r, Q[i][1] - x / l * r]); } this.strip(A, B, c); }
  oval(x, y, rx, ry, c, { rot = 0, clip, n = 18, k = 3 } = {}) { const A = [], B = [], cr = cos(rot), sr = sin(rot); for (let i = 0; i <= n; i++) { const a = -cos(i / n * PI), h = sqrt(max(0, 1 - a * a)); let X = x + a * rx, y1 = y + h * ry, y0 = y - h * ry, x1 = X, x0 = X; if (rot) { x1 = x + a * rx * cr - h * ry * sr; y1 = y + a * rx * sr + h * ry * cr; x0 = x + a * rx * cr + h * ry * sr; y0 = y + a * rx * sr - h * ry * cr; } if (clip) { const [lo, hi] = clip(X); y1 = clamp(y1, lo, hi); y0 = clamp(y0, lo, hi); } A.push([x1, y1]); B.push([x0, y0]); } this.strip(A, B, c, k); }
}

/** draws a face. st: {e: numbers of the expression, look:[x,y] (x + = to the PERSON'S left), blink 0..1 (1 = shut), talk:{open,wide,round,press,on}, soot, flash} */
export function drawFace(G, F, st, q = 1) {
  const e = st.e, tk = st.talk, skin = F.skin, dark = F.shade || shadeOf(skin), ink = '#1d1024', ln = inkOf(skin), sl = mix(skin, inkOf(skin), .55), N = q < .7 ? 10 : 20; G.begin();
  let mo = e.mo, wide = e.wide, rd = e.round, press = e.press; if (tk && tk.on > 0) { mo = lerp(mo * .35, tk.open, tk.on); wide = lerp(wide, wide * .5 + tk.wide * .7, tk.on); rd = lerp(rd, tk.round, tk.on); press = lerp(press, tk.press, tk.on); }
  G.drop = mo * .062; const L = F.eye;
  // ---- soot under everything
  const so = st.soot || 0; if (so > .01) { const c = [mix(skin, '#33283c', .80), mix(dark, '#1d1630', .85)]; for (const [x, y, w, h, s] of [[.20, .30, .13, .085, 1], [-.235, .345, .085, .060, 2], [.06, .735, .17, .060, 3], [-.06, .055, .10, .045, 4]]) { const k = clamp(so * 1.5 - s * .1), R = rnd(s * 7), n = 26, A = [], B = []; if (k <= 0) continue; for (let i = 0; i <= n; i++) { const a = -cos(i / n * PI), v = sqrt(max(0, 1 - a * a)), z = i % 4 === 2 ? 1.28 : i % 4 === 0 ? .86 : 1; A.push([x + a * w * k, y + v * h * k * (z * .85 + .3 * R())]); B.push([x + a * w * k, y - v * h * k * (.8 + .25 * R())]); } G.strip(A, B, c, 3); } }
  // ---- blush
  if (F.blush > 0 && q > .4) { const c = [mix(skin, '#ee5f58', .34 * F.blush), mix(dark, '#c04a68', .30 * F.blush)]; for (const s of [1, -1]) { G.oval(s * (L.x + .055), .335 + .02 * e.smile, .062, .034, c, { rot: s * .12 }); } }
  if (F.freckles) { const R = rnd(5), c = [mix(skin, '#8a3a1a', .42), mix(dark, '#6a2a3a', .4)]; for (const s of [1, -1]) for (let i = 0; i < 5; i++) G.oval(s * (.095 + .035 * i - .012 * (i % 2)), .365 - .026 * (i % 3) + .01 * R(), .0085, .0075, c, { n: 8, k: 1 }); }
  // ---- eyes
  const look = st.look || [0, 0], lid = clamp(1 - (st.blink || 0)), tip = [];
  for (const s of [1, -1]) {
    const cx = s * L.x, w = L.w * (1 + .06 * max(0, e.open - 1)), op = max(0, e.open) * lid, o1 = min(op, 1.45), low = e.low, tl = L.tilt * w, U = x => { const a = clamp(abs(x)), t = x; return pow(max(0, 1 - pow(a, 2.3)), .60) * (1 + L.peak * t); }, V = x => pow(max(0, 1 - pow(abs(x), 2.4)), .78);
    const arc = lerp(e.arc, max(e.arc, -.55), 0), shut = x => L.y - L.low * .35 + tl * x + arc * (1 - x * x) * .045, up = x => L.y + tl * x + (o1 <= 1 ? L.up * o1 : L.up * (1 + (o1 - 1) * .62)) * U(x), dn = x => L.y + tl * x - L.low * V(x) * (1 - 1.15 * low) - (o1 > 1 ? (o1 - 1) * .022 * V(x) : 0), kk = sm(0, .22, op), T = x => lerp(shut(x), max(up(x), dn(x) + .004), kk), B = x => lerp(shut(x) - .001, min(dn(x), T(x)), kk), X = x => cx + s * x * w, xs = Array.from({ length: N + 1 }, (_, i) => -cos(i / N * PI)), inv = X0 => clamp((X0 - cx) * s / w, -1, 1);
    const lidc = [mix(skin, dark, .42 + .2 * L.lid), mix(dark, ln, .18)];
    if (q > .4 && (op < .9 || L.lid) && op > .02) { const full = x => L.y + tl * x + L.up * U(x) * 1.12 + .012; G.strip(xs.map(x => [X(x * 1.03), max(full(x), T(x))]), xs.map(x => [X(x * 1.03), T(x)]), lidc, 2); }                      // the lid itself
    if (op > .06) {
      G.strip(xs.map(x => [X(x), T(x)]), xs.map(x => [X(x), B(x)]), [L.white, mix(L.white, '#8f7fc0', .30)], 3);
      const r = L.r * (1 - .28 * e.big), ix = cx + clamp(look[0], -1, 1) * w * .46, iy = L.y + .012 + clamp(look[1], -1, 1) * L.up * .42 + (o1 < 1 ? -(1 - o1) * .016 : 0), clip = X0 => { const x = inv(X0); return abs((X0 - cx) / w) > .985 ? [T(x), T(x)] : [B(x) + .001, T(x) - .001]; }, H = { clip, n: N, k: 2 };
      G.oval(ix, iy, r, r * 1.06, [mix(L.iris, ink, .72), mix(L.iris, ink, .8)], H); G.oval(ix, iy, r * .84, r * .90, [L.iris, mix(L.iris, '#241540', .38)], H); if (q > .7) G.oval(ix, iy - r * .42, r * .58, r * .36, [mix(L.iris, '#ffd9a0', .45), mix(L.iris, '#8a70c0', .25)], H); G.oval(ix, iy, r * .47, r * .50, [ink, ink], H);
      if (q > .7) G.strip(xs.map(x => [X(x), T(x)]), xs.map(x => [X(x), max(B(x), T(x) - .020 * U(x) * min(1, op))]), [mix(L.white, '#8f7fc0', .42), mix(L.white, '#8f7fc0', .55)], 1);
      G.oval(ix - r * .36, iy + r * .42, r * .27, r * .29, ['#ffffff', '#ffffff'], { ...H, n: 10 }); if (q > .7) G.oval(ix + r * .34, iy - r * .44, r * .13, r * .13, ['#ffffff', '#fff'], { ...H, n: 8 });
    }
    // upper lid: a brush line, heavier outwards, with a wing
    const th = L.line * (1 + .5 * L.lash), pr = x => th * (.34 + .66 * sm(-1, .55, x)) * (kk < 1 ? lerp(.8, 1, kk) : 1), wing = L.lash ? .16 : .055, Q = xs.map(x => [X(x), T(x) - .003, pr(x)]), last = Q[N], ww = w * wing, wy = (L.lash ? .030 : .006) * (kk > .5 ? 1 : -.35 * (e.arc > 0 ? 1 : -1) * -1), a = [...Q.map(p => [p[0], p[1] + p[2]]), [last[0] + s * ww * .6, last[1] + last[2] * .85 + wy * .6], [last[0] + s * ww, last[1] + wy + .004]], b = [...Q.map(p => [p[0], p[1]]), [last[0] + s * ww * .55, last[1] + wy * .35], [last[0] + s * ww, last[1] + wy + .002]]; G.strip(a, b, ink);
    if (L.lash > .5 && q > .6) for (const [x, l] of [[.78, .040], [.45, .030]]) { const p = [X(x), T(x) + pr(x) * .5], dir = kk > .4 ? 1 : e.arc > 0 ? 1 : -1, n = [s * .62, .80 * dir]; G.strip([[p[0] - .010, p[1]], [p[0] + n[0] * l, p[1] + n[1] * l]], [[p[0] + .010 * s, p[1] - .004], [p[0] + n[0] * l + .001, p[1] + n[1] * l]], ink); }
    if (op > .06) G.pen(xs.filter(x => x > -.35).map(x => [X(x), B(x) - .003]), .0075, ln, { raw: 1, t0: .6, t1: .1 });                             // lower lid
    if (q > .6) { const cr = x => max(L.y + tl * x + L.up * U(x) * 1.16 + .020, T(x) + th + .010); if (kk > .5 && !L.lid) G.pen(xs.filter(x => x > -.72 && x < .90).map(x => [X(x), cr(x) + .004 * max(0, op - 1)]), .0062, sl, { raw: 1, t0: .5, t1: .35 }); if (L.lid) G.pen(xs.filter(x => abs(x) < .98).map(x => [X(x * 1.05), L.y + tl * x + L.up * U(x) * 1.12 + .013]), .0085, ln, { raw: 1, t0: .3, t1: .2 }); }
    if (F.age > .2 && q > .6) { G.pen([[X(-.5), L.y - L.low - .020], [X(.15), L.y - L.low - .036], [X(.78), L.y - L.low - .014]], .0062 * (.5 + .5 * F.age), sl); if (F.age > .6 && (low > .2 || e.arc > .5)) for (const d of [.012, -.022]) G.pen([[X(1.28), L.y + d], [X(1.62), L.y + d * 2.2]], .006, sl, { n: 4 }); }
    // brow: one solid shape
    const W = F.brow, bx = s * W.x, by = W.y + .055 * e.up + (s > 0 ? .055 * e.one : -.012 * e.one), yb = x => by + W.arch * (1 - (x - .25) * (x - .25)) + W.tilt * x * .05 + e.inn * .040 * (e.inn > 0 ? (1 - x) * .5 : (1 - x) * .55) - (e.inn > 0 ? .012 * e.inn * (1 + x) * .5 : 0), hb = x => W.h * (x < -.8 ? lerp(.62, 1, (x + 1) / .2) : 1) * (1 - .72 * sm(-.1, 1, x)), xb = Array.from({ length: 13 }, (_, i) => i / 6 - 1), bc = F.browCol || F.hair; G.strip(xb.map(x => [bx + s * x * W.w / 2, yb(x) + hb(x) / 2]), xb.map(x => [bx + s * x * W.w / 2 + (x < -.8 ? s * .006 : 0), yb(x) - hb(x) / 2]), [bc, shadeOf(bc)], 1);
  }
  // ---- nose: a short line under it, the nostrils
  // (drawn with the head, it never changes)
  // ---- mouth
  const M = F.mouth, smile = e.smile, W = M.w * (1 + .30 * wide - .52 * rd + .14 * max(0, smile) - .10 * max(0, -smile)), Hh = mo * M.h * (1 + .15 * rd), y0 = M.y + .012 * smile, cor = u => (smile * .060 + e.side * u * .040) * pow(abs(u), 1.7) - smile * .020 * (1 - u * u), top = u => y0 + cor(u) + Hh * (.17 + .22 * rd - .10 * max(0, smile)) * sqrt(max(0, 1 - u * u)), bot = u => y0 + cor(u) - Hh * (.83 - .1 * rd) * pow(max(0, 1 - pow(abs(u), 2.3)), .62), us = Array.from({ length: N + 1 }, (_, i) => -cos(i / N * PI)), uX = u => u * W, iU = x => clamp(x / W, -1, 1);
  const lip = M.lips, lc = lip && [lip, mix(lip, '#3a1a50', .42)], lt = lip ? .020 * (1 - .5 * press) : 0;
  if (lip) { G.strip(us.map(u => [uX(u) * 1.03, top(u) + lt * (1 - u * u) * (1.08 - .35 * bump(u, 0, .32))]), us.map(u => [uX(u) * 1.03, top(u) - (mo > .04 ? 0 : .002)]), lc, 1); G.strip(us.map(u => [uX(u), bot(u)]), us.map(u => [uX(u), bot(u) - lt * 1.5 * pow(max(0, 1 - u * u), .8)]), lc, 1); }
  if (mo > .035) {
    G.strip(us.map(u => [uX(u), top(u)]), us.map(u => [uX(u), bot(u)]), ['#4a1426', '#2e0d24'], 4); const clip = x => [bot(iU(x)), top(iU(x))];
    if (Hh > .035) G.oval(0, bot(0) - Hh * .02, W * .68, Hh * .40, ['#d9606a', '#9c3f62'], { clip, n: N, k: 2 });
    if (e.teeth > .05 || (tk && tk.on)) { const te = tk && tk.on ? lerp(e.teeth, .7, tk.on) : e.teeth, tH = .036 * te * min(1, .3 + mo * 2.2), lo = u => max(bot(u), top(u) - tH * (1 - .35 * u * u)); if (M.gap) { for (const [a, b] of [[-1, -.17], [.03, 1]]) { const P = Array.from({ length: 9 }, (_, i) => lerp(a, b, i / 8)); G.strip(P.map(u => [uX(u), top(u)]), P.map(u => [uX(u), lo(u)]), ['#fffdf4', '#cfc6e2'], 1); } } else G.strip(us.map(u => [uX(u), top(u)]), us.map(u => [uX(u), lo(u)]), ['#fffdf4', '#cfc6e2'], 1); if (e.teeth > 1.2 || (M.big && mo > .3)) { const hi = u => min(top(u), bot(u) + tH * .8 * (1 - .3 * u * u)); G.strip(us.map(u => [uX(u) * .96, hi(u)]), us.map(u => [uX(u) * .96, bot(u)]), ['#fffdf4', '#cfc6e2'], 1); } if (M.big && q > .6) for (let i = -3; i <= 3; i++) { const u = (i + (i % 2 ? 0 : 0)) / 3.9; G.pen([[uX(u), top(u)], [uX(u), lo(u)]], .0042, '#a99cc0', { n: 2, t0: 0, t1: 0 }); } }
    const lw = .0125; G.strip(us.map(u => [uX(u) * 1.012, top(u) + lw * (.35 + .65 * (1 - u * u))]), us.map(u => [uX(u), top(u) - .002]), ink, 1); G.strip(us.map(u => [uX(u), bot(u) + .002]), us.map(u => [uX(u) * 1.012, bot(u) - lw * .72 * (.35 + .65 * (1 - u * u))]), lip ? mix(lip, ink, .65) : ink, 1);
  } else { const lw = .0135 * (1 - .2 * press); G.pen(us.map(u => [uX(u), (top(u) + bot(u)) / 2]), lw, ink, { raw: 1, prof: u => .30 + .70 * pow(sin(PI * clamp(u * .94 + .03)), .55) }); }
  // corners and the small line under the lip
  if (q > .5) { if (abs(smile) > .25 || abs(e.side) > .15) for (const s of [1, -1]) { const k = clamp(abs(smile) * .9 + e.side * s * 1.2), x = s * W * 1.02, y = y0 + cor(s) - .002; if (k > .15) G.pen([[x - s * .004, y + .016 * k], [x + s * .014 * k, y + .001], [x + s * .006, y - .018 * k]], .0095 * k, ln, { n: 7 }); } G.pen([[-W * .30, bot(0) - .052 - lt], [0, bot(0) - .060 - lt], [W * .30, bot(0) - .052 - lt]], .0068, sl, { n: 8 });
    const f = F.age * .85; if (f > .1) for (const s of [1, -1]) { const nx = F.nose.w + .018, ny = F.nose.base + .030; G.pen([[s * nx, ny], [s * (max(nx + .022, W * .86) + .012), lerp(ny, y0, .5) + .008], [s * (W * 1.0 + .036), y0 + .012 + .02 * smile]], .0080 * f, F.age > .3 ? ln : sl, { t0: .25, t1: .6, n: 10 }); } }
  G.end(); return G;
}

// ---------- speech: words [{w,s,e}] (seconds) -> numbers of the mouth. eight shapes: shut, a, e, i, o, u, f, l
const VIS = { a: [.72, .15, 0], e: [.44, .55, 0], i: [.26, .8, 0], o: [.60, -.3, .8], u: [.28, -.5, 1], w: [.18, -.5, 1], y: [.24, .6, 0], m: [0, 0, 0, 1], b: [0, 0, 0, 1], p: [0, 0, 0, 1], f: [.10, .15, 0, .4], v: [.10, .15, 0, .4], l: [.34, .2, 0], r: [.24, -.2, .5], t: [.20, .4, 0], d: [.20, .4, 0], n: [.18, .4, 0], s: [.13, .6, 0], z: [.13, .6, 0], c: [.18, .3, .2], g: [.28, .1, 0], k: [.28, .2, 0], h: [.38, .1, 0], j: [.2, -.1, .5], q: [.2, -.4, .8], x: [.18, .4, 0] }, beats = new WeakMap();
function parse(words) { if (beats.has(words)) return beats.get(words); const L = []; for (const { w, s, e } of words) { const q = w.toLowerCase().replace(/[^a-z]/g, '').replace(/([^aeiouy])e$/, '$1').replace(/ck|gh/g, 'k').replace(/oo|ou|ow/g, 'o').replace(/ee|ea/g, 'i').replace(/(.)\1/g, '$1').replace(/th|sh|ch/g, 's') || 'a', X = [...q].map(c => 'aeiou'.includes(c) ? 1.5 : 1), T = X.reduce((a, b) => a + b, 0); let a = s; [...q].forEach((c, i) => { const d = (e - s) * X[i] / T; L.push([a + d / 2, VIS[c] || [.2, 0, 0]]); a += d; }); L.push([e + .05, [0, 0, 0]]); } L.sort((a, b) => a[0] - b[0]); beats.set(words, L); return L; }
/** say = {words, t (seconds of the film), loud 1} */
export function speak(say, t) { if (!say || !say.words || !say.words.length) return null; const T = say.t ?? t, k0 = say.loud ?? 1; let o = 0, w = 0, r = 0, p = 0, S = 0; for (const [c, v] of parse(say.words)) { const k = Math.exp(-(((T - c) / .042) ** 2)); if (k < .002) continue; S += k; o += v[0] * k; w += v[1] * k; r += v[2] * k; p += (v[3] || 0) * k; } const n = max(S, .35); return { open: clamp(o / n * k0, 0, 1.1), wide: w / n, round: r / n, press: p / n, on: min(1, S * 2) }; }
const lidc = d => d <= 0 || d >= .22 ? 0 : d < .06 ? d / .06 : d < .10 ? 1 : 1 - (d - .10) / .12;
/** 0 open .. 1 shut. list = moments in seconds, else a natural row by itself from the seed */
export function blinkAt(t, seed = 1, list) { let k = 0; if (list) { for (const b of list) k = max(k, lidc(t - b)); return k; } const p = 3.3, i = Math.floor((t + 50) / p), r = rnd(seed * 97 + i)(); k = lidc(t + 50 - i * p - .4 - r * 2.2); if (r > .8) k = max(k, lidc(t + 50 - i * p - .72 - r * 2.2)); return k; }
