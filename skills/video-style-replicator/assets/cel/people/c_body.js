/* c_body.js (cast) - lengths and bones of a person, weights of a point to the bones.
   Rest: arms hang out at 42 degrees below the horizontal, palms down, thumbs to +z; no bone is turned at rest */
import { add, sub, dot, len, mixv, clamp, D } from './c_geo.js';
// ---------- SKELETON of a human being. All lengths in metres
export const DIM = { H: 1.70, head: .46, headW: .40, neck: .055, neckR: .042, shoulder: .150, armR: .034, elbowR: .029, foreR: .031, wristR: .023, arm: .235, fore: .215, hand: .185, chestR: .108, chestD: .74, waistR: .094, hipR: .098, hip: .072, legR: .054, kneeR: .041, calfR: .043, ankleR: .029, crotch: 0, foot: .235, torso: 0, slope: 42, belly: 0, stoop: 0 };
export function human(dims) {
  const d = { ...DIM, ...dims }, B = {}, L = [], chin = d.H - d.head, nb = chin - d.neck, sh = nb - (d.shDrop ?? .050 * d.H / 1.7), hipY = d.torso ? nb - d.torso : nb * .625, sl = d.slope * D, k = d.H / 1.7;
  const bone = (n, p) => { B[n] = p; }, link = (a, b, ra, rb, stops, s, tag) => L.push({ a, b, ra, rb, stops, s, tag });
  const hips = [0, hipY + .02 * k, 0], chest = [0, sh - .085 * k, 0], neck = [0, nb - .01 * k, -.004 * k], head = [0, chin + .012 * k, 0], spine = mixv(hips, chest, .5);
  bone('hips', hips); bone('spine', spine); bone('chest', chest); bone('neck', neck); bone('head', head);
  link([-d.hip, hipY, 0], [d.hip, hipY, 0], d.hipR, d.hipR, [[0, 'hips']], .022, 'torso'); link(hips, chest, d.waistR, d.chestR, [[0, 'hips'], [.5, 'spine'], [1, 'chest']], .02, 'torso'); link(chest, [0, sh, 0], d.chestR, d.chestR * .7, [[0, 'chest']], .02, 'torso');
  link(neck, head, d.neckR, d.neckR, [[0, 'chest'], [.45, 'neck'], [1, 'head']], .012, 'neck');
  for (const [s, q] of [['L', 1], ['R', -1]]) {
    const dir = [Math.cos(sl) * q, -Math.sin(sl), 0], S0 = [d.shoulder * q, sh, 0], E0 = add(S0, dir, d.arm), W0 = add(E0, dir, d.fore), up = [Math.sin(sl) * q, Math.cos(sl), 0], h = d.hand;
    bone('clav' + s, [.03 * q * k, sh, .0]); bone('shoulder' + s, S0); bone('arm' + s, S0); bone('elbow' + s, E0); bone('fore' + s, E0); bone('twist' + s, mixv(E0, W0, .6)); bone('wrist' + s, W0); bone('hand' + s, W0);
    link([.02 * q * k, sh - .01, 0], S0, d.armR * 1.1, d.armR, [[0, 'chest'], [.55, 'clav' + s], [1, 'shoulder' + s]], .014, 'shoulder'); link(S0, E0, d.armR, d.elbowR, [[0, 'shoulder' + s], [.3, 'arm' + s], [.72, 'arm' + s], [1, 'elbow' + s]], .012, 'arm');
    link(E0, W0, d.foreR, d.wristR, [[0, 'elbow' + s], [.28, 'fore' + s], [.62, 'twist' + s], [.8, 'twist' + s], [1, 'wrist' + s]], .012, 'arm');
    // hand: at(x along the fingers, y out of the back of the hand, z to the thumb), in hand lengths
    const at = (x, y, z) => [W0[0] + (dir[0] * x + up[0] * y) * h, W0[1] + (dir[1] * x + up[1] * y) * h, W0[2] + z * h]; d['hand' + s] = at;
    link(at(.02, 0, 0), at(.44, 0, .07), .09 * h, .09 * h, [[0, 'wrist' + s], [.3, 'hand' + s]], .004, 'hand'); link(at(.02, 0, 0), at(.42, 0, -.08), .09 * h, .09 * h, [[0, 'wrist' + s], [.3, 'hand' + s]], .004, 'hand');
    for (const [n, F] of Object.entries(FINGERS)) {
      const J = finger(F), R = F.r; for (let i = 0; i < 3; i++) { const p = at(...J[i]); bone(n + (i + 1) + 'h' + s, p); bone(n + (i + 1) + s, p); }
      if (n === 'thumb') { link(at(...J[0]), at(...J[1]), R[0] * h, R[1] * h, [[0, 'thumb1h' + s], [.4, 'thumb1' + s], [.75, 'thumb1' + s], [1, 'thumb2h' + s]], .0022, 'hand'); }
      else { link(at(J[0][0] - .16, J[0][1], J[0][2] * .86), at(...J[0]), R[0] * h, R[0] * h, [[0, 'hand' + s], [.55, 'hand' + s], [1, n + '1h' + s]], .0016, 'hand'); link(at(...J[0]), at(...J[1]), R[0] * h, R[1] * h, [[0, n + '1h' + s], [.4, n + '1' + s], [.7, n + '1' + s], [1, n + '2h' + s]], .0011, 'hand'); }
      link(at(...J[1]), at(...J[2]), R[1] * h, R[2] * h, [[0, n + '2h' + s], [.4, n + '2' + s], [.65, n + '2' + s], [1, n + '3h' + s]], .001, 'hand'); link(at(...J[2]), at(...J[3]), R[2] * h, R[3] * h, [[0, n + '3h' + s], [.45, n + '3' + s]], .001, 'hand');
    }
    const T0 = [d.hip * q, hipY, 0], A0 = [d.hip * q * 1.02, .062 * k + d.ankleR * .3, -.012 * k], K0 = add(mixv(T0, A0, .49), [0, 0, .006 * k]), f = d.foot, ball = [A0[0] + .006 * q * k, .016 * k, A0[2] + f * .50];
    bone('hip' + s, T0); bone('leg' + s, T0); bone('knee' + s, K0); bone('shin' + s, K0); bone('ankle' + s, A0); bone('foot' + s, A0); bone('toe' + s, ball);
    link(T0, K0, d.legR, d.kneeR, [[0, 'hip' + s], [.3, 'leg' + s], [.72, 'leg' + s], [1, 'knee' + s]], .016, 'leg'); link(K0, A0, d.kneeR, d.ankleR, [[0, 'knee' + s], [.25, 'shin' + s], [.82, 'shin' + s], [1, 'ankle' + s]], .012, 'leg');
    link([A0[0], .03 * k, A0[2] - f * .12], [ball[0], .02 * k, ball[2] - f * .06], d.ankleR, .03 * k, [[0, 'foot' + s]], .008, 'foot'); link([ball[0], .016 * k, ball[2] - f * .06], [ball[0], .012 * k, ball[2] + f * .28], .034 * k, .03 * k, [[0, 'foot' + s], [.32, 'toe' + s]], .008, 'foot');
  }
  return { d, B, L, names: Object.keys(B), y: { chin, neck: nb, shoulder: sh, hip: hipY, knee: B.kneeL[1], ankle: B.ankleL[1] } };
}
export const FINGERS = {                                                                                                    // in hand lengths: base, length, angle to the thumb side, radii at the joints. Rest: spread a little so that the mesh never glues two fingers
  thumb: { pts: [[.10, -.045, .095], [.285, -.075, .235], [.43, -.085, .335], [.565, -.085, .405]], r: [.075, .060, .054, .046] },
  idx: { b: [.490, .012, .148], l: .455, a: 9.5, r: [.0500, .0465, .0425, .0360] }, mid: { b: [.520, .022, .047], l: .510, a: 2.0, r: [.0505, .0475, .0435, .0370] }, rng: { b: [.497, .014, -.055], l: .470, a: -6.0, r: [.0490, .0455, .0415, .0355] }, lit: { b: [.440, -.008, -.146], l: .375, a: -15, r: [.0440, .0405, .0370, .0320] },
};
export function finger(F) { if (F.pts) return F.pts; const c = Math.cos(F.a * D), s = Math.sin(F.a * D), P = [F.b]; let x = 0; for (const q of [.47, .29, .24]) { x += q * F.l; P.push([F.b[0] + c * x, F.b[1] - .10 * x * x / F.l, F.b[2] + s * x]); } return P; }

/** weights: how much each bone holds a point. tags: only these links count ('torso neck shoulder arm hand leg foot') */
export function weigher(sk, tags, soft = 1) {
  const L = sk.L.filter(l => !tags || tags.includes(l.tag)), ix = Object.fromEntries(sk.names.map((n, i) => [n, i]));
  const yCut = sk.y.hip - .13 * sk.d.H / 1.7, pre = L.map(l => ({ ...l, sd: ['leg', 'foot', 'arm', 'hand', 'shoulder'].includes(l.tag) ? Math.sign(l.b[0]) : 0, ab: sub(l.b, l.a), i2: 1 / (dot(sub(l.b, l.a), sub(l.b, l.a)) || 1e-9) }));
  return p => {
    const W = new Map(); let best = 1e9; const ds = pre.map(l => { const t = clamp(dot(sub(p, l.a), l.ab) * l.i2), c = add(l.a, l.ab, t), d = len(sub(p, c)) - (l.ra + (l.rb - l.ra) * t); const far = l.sd && l.sd * p[0] < 0 ? (p[1] < yCut || l.tag !== 'leg' ? 9 : -l.sd * p[0] * .6) : 0; if (d + far < best) best = d + far; return [d + far, t]; });
    pre.forEach((l, i) => { const [d, t] = ds[i], w = Math.exp(-(d - best) / (l.s * soft)); if (w < .004) return; const s = l.stops; let j = 0; while (j < s.length - 1 && t > s[j + 1][0]) j++;
      const put = (n, q) => { const k = ix[n]; W.set(k, (W.get(k) || 0) + q); }; if (j >= s.length - 1) put(s[j][1], w); else { let q = clamp((t - s[j][0]) / (s[j + 1][0] - s[j][0])); q = q * q * (3 - 2 * q); put(s[j][1], w * (1 - q)); put(s[j + 1][1], w * q); } });
    const a = [...W].sort((x, y) => y[1] - x[1]).slice(0, 4), sum = a.reduce((x, y) => x + y[1], 0) || 1; while (a.length < 4) a.push([0, 0]); return a.map(([i, w]) => [i, w / sum]);
  };
}

