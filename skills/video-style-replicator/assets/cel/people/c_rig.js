/* c_rig.js (cast) - bones of a person and the solver that puts them in place (arms and legs by targets, fingers).
   const R = makeRig(sk, ['jaw','h0',..]) (sk = human(dims) of c_body.js) -> { group, root, bones, skel, solve(P), points(), at(bone, local) } */
import * as THREE from 'three';
const V3 = THREE.Vector3, Q4 = THREE.Quaternion, D = Math.PI / 180, clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k;
const v = a => new V3(a[0], a[1], a[2]), X = new V3(1, 0, 0), Y = new V3(0, 1, 0), Z = new V3(0, 0, 1);
export const euler = (yaw = 0, pitch = 0, roll = 0) => new Q4().setFromEuler(new THREE.Euler(pitch * D, yaw * D, roll * D, 'YXZ'));   // yaw = to the person's left (+x), pitch = forward / down, roll = towards its right shoulder
const frame = (x, y) => { const a = x.clone().normalize(), b = y.clone().addScaledVector(a, -y.dot(a)); if (b.lengthSq() < 1e-9) b.set(a.y, a.z, a.x).addScaledVector(a, -(a.y * a.x + a.z * a.y + a.x * a.z)); b.normalize(); return new THREE.Matrix4().makeBasis(a, b, new V3().crossVectors(a, b)); };
const fq = (x, y) => new Q4().setFromRotationMatrix(frame(x, y));
const between = (x0, y0, x1, y1) => fq(x1, y1).multiply(fq(x0, y0).invert());                                              // the turn that brings the frame (x0,y0) to (x1,y1)
const half = (a, b, k = .5) => a.clone().slerp(b, k);

export function makeRig(sk, extra = []) {
  const names = [...sk.names, ...extra.map(e => e.n)], rest = {}, bones = {}, group = new THREE.Group(), root = new THREE.Group(); group.add(root); const at = { ...sk.B }; extra.forEach(e => at[e.n] = e.p);
  for (const n of names) { rest[n] = v(at[n]); const B = bones[n] = new THREE.Bone(); B.name = n; } for (const n of sk.names) { bones[n].position.copy(rest[n]); root.add(bones[n]); }
  for (const e of extra) { const o = e.on || 'head'; bones[e.n].position.copy(rest[e.n]).sub(rest[o]); bones[o].add(bones[e.n]); }          // riders: move with their bone, turned by hand
  const inv = names.map(n => new THREE.Matrix4().makeTranslation(-rest[n].x, -rest[n].y, -rest[n].z)), skel = new THREE.Skeleton(names.map(n => bones[n]), inv);
  const r = { group, root, bones, names, dims: sk.d, y: sk.y, rest, skel }; solver(r); return r;
}

/* ================= the solver. P (all lengths in units of the body, so one pose fits child and adult):
   root {x,z (m), y, yaw}   hips {x,y,z (in hip heights, y 0 = standing), yaw,pitch,roll}   spine {yaw,pitch,roll} (chest against hips)   head {yaw,pitch,roll} (against the figure, not the chest) shrug
   L, R (arms, its own left and right) = [{w, p:[x,y,z] (wrist from the shoulder, in arm lengths, x = OUTWARDS, y up, z forward), in:'chest'|'fig', abs:[x,y,z] (metres in the figure), el:[x,y,z] (where the elbow points, x outwards), f:[..] fingers point there, n:[..] palm looks there (null = follows the forearm: bend, dev, twist), hand:{shape numbers}}]
   fL, fR {x (outwards from the hip line), z, y (metres x body), yaw (outwards), pitch (heel up +), roll, toe, knee (outwards)} */
export const FN = ['idx', 'mid', 'rng', 'lit'];
function solver(r) {
  const { rest: B, bones, dims: d } = r, k = d.H / 1.7, hipH = r.y.hip, set = (n, p, q, s) => { const b = bones[n]; if (!b) return; b.position.copy(p); b.quaternion.copy(q); if (s) b.scale.set(s, s, s); };
  const armL = d.arm + d.fore, side = { L: 1, R: -1 }, off = (a, b) => B[b].clone().sub(B[a]), rot = (w, q) => w.clone().applyQuaternion(q);
  const legA = B.legL.distanceTo(B.shinL), legB = B.shinL.distanceTo(B.footL), fingers = {};
  for (const s of ['L', 'R']) { const dir = B['hand' + s].clone().sub(B['arm' + s]).normalize(), up = new V3(-dir.y * side[s], Math.abs(dir.x), 0); fingers[s] = { dir, up, th: Z.clone(), F: {} };
    for (const n of [...FN, 'thumb']) { const p = [1, 2, 3].map(i => B[n + i + s]), t = p[2].clone().sub(p[1]).normalize(); fingers[s].F[n] = p.map((q, i) => ({ dir: i < 2 ? p[i + 1].clone().sub(q).normalize() : t.clone() })); } }
  // hands that should touch something they cannot reach: the hips go towards it and the back bends (P.stiff = true: no)
  r.solve = P => { solve1(P); if (P.stiff) return; let z = 0, y = 0, a = 0, m0 = 1e9; const touch = s => { const L = [].concat(P[s] || []), w = L.reduce((q, A) => q + (A.w ?? 1), 0) || 1; return L.reduce((q, A) => q + (A.abs || A.abk ? A.w ?? 1 : 0), 0) / w; }; for (let i = 0; i < 9; i++) { const mL = r.arms.L.miss * touch('L') / k, mR = r.arms.R.miss * touch('R') / k, m = Math.max(mL, mR), dv = r.arms[mL > mR ? 'L' : 'R'].dv; if (m < .003 || m > m0 + .02) break; m0 = m; const deep = P.hips.y < -.3 ? 1 : 0; z = clamp(z + dv.z / k * (deep ? .1 : .9), -.1, deep ? .03 : .30); if (!deep) y = clamp(y + dv.y / k * .7, -.12, .16); a = Math.min(deep ? 12 : 46, a + m * (deep ? 60 : 12)); solve1({ ...P, hips: { ...P.hips, z: (P.hips.z || 0) + z, y: (P.hips.y || 0) + y - z * .10, pitch: (P.hips.pitch || 0) + a * .35 }, spine: { ...P.spine, pitch: ((P.spine || {}).pitch || 0) + a * .65 }, head: { ...P.head, pitch: ((P.head || {}).pitch || 0) - a * .25 } }); } };
  const solve1 = P => {
    const R = P.root || {}; r.root.position.set(R.x || 0, R.y || 0, R.z || 0); r.root.rotation.set(0, (R.yaw || 0) * D, 0);
    const h = P.seat != null ? { ...P.hips, y: (P.seat + d.hipR * .72 - B.hips.y) / hipH } : P.hips, hp = B.hips.clone().add(new V3(h.x * hipH, h.y * hipH, h.z * hipH)), qh = euler(h.yaw, h.pitch, h.roll), sp = P.spine, qc = qh.clone().multiply(euler(sp.yaw, sp.pitch, sp.roll)), qs = half(qh, qc, .5), qH = euler(P.head.yaw, P.head.pitch, P.head.roll);
    // feet first: they may pull the hips down
    const FT = {}; for (const s of ['L', 'R']) {
      const f = P['f' + s], g = side[s], q = euler(f.yaw * g, 0, 0), pit = f.pitch || 0, ball = B['toe' + s], an = B['foot' + s], heel = new V3(an.x, 0, an.z - d.foot * .2), piv = new V3(pit > 0 ? ball.x : heel.x, 0, pit > 0 ? ball.z : heel.z), qf = q.clone().multiply(euler(0, pit, (f.roll || 0) * g));
      const base = new V3(an.x + f.x * k * g, f.y * k, f.z * k + an.z), c0 = new V3(an.x, 0, an.z), pv = piv.clone().sub(c0), a = rot(pv, q).add(base), p = rot(an.clone().sub(piv), qf).add(a); FT[s] = { p, q: qf, flat: q, pit, toe: f.toe || 0, yaw: f.yaw * g, f };
    }
    for (let it = 0; it < 3; it++) for (const s of ['L', 'R']) { const j = rot(off('hips', 'leg' + s), qh).add(hp), to = FT[s].p.clone().sub(j), L = to.length(), m = (legA + legB) * .9985; if (L > m) { const dy = Math.sqrt(Math.max(m * m - to.x * to.x - to.z * to.z, 1e-4)); hp.y = FT[s].p.y + dy - (j.y - hp.y); } }
    set('hips', hp, qh); const sPos = rot(off('hips', 'spine'), qh).add(hp), cPos = rot(off('spine', 'chest'), qs).add(sPos), nPos = rot(off('chest', 'neck'), qc).add(cPos), qn = half(qc, qH, .5), Hp = rot(off('neck', 'head'), qn).add(nPos); set('spine', sPos, qs); set('chest', cPos, qc); set('neck', nPos, qn); set('head', Hp, qH);
    for (const s of ['L', 'R']) {
      const T = FT[s], g = side[s], j = rot(off('hips', 'leg' + s), qh).add(hp), f = T.f, fw = new V3(Math.sin((T.yaw * .6 + h.yaw * .4) * D) + (f.knee || 0) * g, 0, Math.cos((T.yaw * .6 + h.yaw * .4) * D)).applyQuaternion(euler(0, h.pitch * .3, 0)), I = two(j, T.p, legA, legB, fw), d0a = off('leg' + s, 'shin' + s), d0b = off('shin' + s, 'foot' + s), hinge = I.hinge;
      const q1 = between(d0a, X, I.m.clone().sub(j), hinge), q2 = between(d0b, X, T.p.clone().sub(I.m), hinge); set('hip' + s, j, half(qh, q1, .55)); set('leg' + s, j, q1); const kb = clamp(I.bend / 110), kh = half(q1, q2, .5); set('knee' + s, I.m.clone().add(rot(Z, kh).multiplyScalar(d.kneeR * .16 * kb)), kh, 1 + .10 * kb); set('shin' + s, I.m, q2); set('ankle' + s, T.p, half(q2, T.q, .5)); set('foot' + s, T.p, T.q);
      const bend = T.pit > 0 ? Math.min(T.pit, 62) : 0, qt = T.q.clone().multiply(euler(0, -bend + (T.toe || 0), 0)); set('toe' + s, rot(off('foot' + s, 'toe' + s), T.q).add(T.p), qt);
    }
    const spot = (A, s, g, q) => { const p = A.abs ? v(A.abs) : new V3(A.abk[0] * k * g, A.abk[1] * r.y.shoulder, A.abk[2] * k); if (!A.palm && !A.grip) return p; const f = new V3(A.f[0] * g, A.f[1], A.f[2]).normalize(), n = new V3(A.n[0] * g, A.n[1], A.n[2]).normalize(); if (A.grip) return p.addScaledVector(f, -d.hand * (r.gripAt || [.42, .115])[0]).addScaledVector(n, -d.hand * (r.gripAt || [.42, .115])[1]); return p.addScaledVector(f, -d.hand * .34).addScaledVector(n, -d.hand * (A.gap == null ? .118 : A.gap)); };
    const aimAt = (A, S0) => { const f = v(A.aim).sub(S0).normalize(); A.f = null; A._f = f; return f.clone().multiplyScalar(armL * (A.reach || .93)).add(S0); };
    r.arms = {}; for (const s of ['L', 'R']) {
      const g = side[s], list = P[s], F = fingers[s], c0 = B['clav' + s], cj = rot(off('chest', 'clav' + s), qc).add(cPos), S0 = rot(off('clav' + s, 'arm' + s), qc).add(cj), mir = a => new V3(a[0] * g, a[1], a[2]); const tw = list.reduce((a, q) => a + q.w, 0) || 1;
      const goal = new V3(), el = new V3(), hand = {}; for (const A of list) { const w = A.w / tw, q = A.in === 'fig' ? new Q4() : qc; goal.addScaledVector(A.abs || A.abk ? spot(A, s, g, q) : A.aim ? aimAt(A, S0) : mir(A.p).multiplyScalar(armL).applyQuaternion(q).add(S0), w); el.addScaledVector(mir(A.el || [.45, -.75, -.5]).applyQuaternion(q), w); for (const n in A.hand) hand[n] = (hand[n] || 0) + A.hand[n] * w; }
      // a hand never goes into the body: a goal inside the clothes is moved out to their surface
      if (r.trunk && !list.some(A => A.w && (A.abs || A.abk || A.aim))) { const loc = rot(goal.clone().sub(cPos), qc.clone().invert()).add(B.chest), hip = list.reduce((a, A) => a + (A.on === 'hip' ? A.w / tw : 0), 0), c = r.clear * (1 - .25 * hip), T = r.trunk, y1 = T.rows[T.rows.length - 1][0], w = clamp((loc.y - y1 + .06 * k) / (.06 * k)) * clamp((r.y.shoulder - loc.y) / (.10 * k)); if (w > 0) { const q = T.f(T.v(loc.y)), cz = (q[2] + q[3]) / 2, dz = (q[2] - q[3]) / 2 + c, z = loc.z - cz, e = Math.pow(Math.pow(Math.abs(loc.x) / (q[1] + c), 2.2) + Math.pow(Math.abs(z) / dz, 2.2), 1 / 2.2); if (e < 1 && e > 1e-3) { const f = lerp1(1, 1 / e, w); goal.copy(rot(new V3(loc.x * f, loc.y, cz + z * f).sub(B.chest), qc).add(cPos)); } } }
      // the shoulder goes along: up with a raised arm, forward with a reaching one
      const dir = goal.clone().sub(S0).divideScalar(armL), loc = rot(dir, qc.clone().invert()), up = clamp(loc.y + .15, 0, 1.1) * 24 + (P.shrug || 0) * 22 + clamp(loc.length() - .92, 0, .2) * 40 * Math.max(0, loc.y), fw = clamp(loc.z, -.4, 1) * 14; const qk = qc.clone().multiply(new Q4().setFromEuler(new THREE.Euler(0, -fw * D * g, up * D * g, 'YXZ'))), S = rot(off('clav' + s, 'arm' + s), qk).add(cj);
      const I = two(S, goal, d.arm, d.fore, el), W = I.e, d1 = I.m.clone().sub(S), d2 = W.clone().sub(I.m), rd = F.dir, hin = I.hinge;                                       // rest: the elbow bends forward (+z)
      const b1 = new V3().crossVectors(hin, d1).normalize(), b2 = new V3().crossVectors(hin, d2).normalize(), sg = 1; const q1 = between(rd, Z, d1, b1.multiplyScalar(sg)), q2 = between(rd, Z, d2, b2.multiplyScalar(sg));
      // hand: weighted turn of all wishes
      let qa = null, wa = 0; for (const A of list) { const w = A.w / tw; if (w < 1e-4) continue; let q; if (A._f) q = between(rd, F.up, A._f, new V3(g * .5, .85, 0)); else if (A.f) { const base = A.in === 'fig' || A.abs || A.abk ? new Q4() : qc, f = mir(A.f).applyQuaternion(base), n = mir(A.n || [0, -1, 0]).applyQuaternion(base); q = between(rd, F.up, f, n.negate()); } else { const loc = new Q4().setFromAxisAngle(rd, (A.twist || 0) * D * -g).multiply(new Q4().setFromAxisAngle(new V3().crossVectors(rd, F.up).normalize(), -(A.bend || 0) * D)).multiply(new Q4().setFromAxisAngle(F.up, (A.dev || 0) * D * -g)); q = q2.clone().multiply(loc); } if (!qa) { qa = q; wa = w; } else { wa += w; qa.slerp(q, clamp(w / wa)); } }
      const rel = q2.clone().invert().multiply(qa); let ta = 2 * Math.atan2(rel.x * rd.x + rel.y * rd.y + rel.z * rd.z, rel.w); while (ta > Math.PI) ta -= 2 * Math.PI; while (ta < -Math.PI) ta += 2 * Math.PI;
      const tq = a => q2.clone().multiply(new Q4().setFromAxisAngle(rd, a)); set('clav' + s, cj, qk); const el0 = clamp(I.bend / 130); set('shoulder' + s, S, half(qk, q1, .5)); set('arm' + s, S, q1); const eh = half(q1, q2, .5); set('elbow' + s, I.m.clone().add(rot(Z, eh).multiplyScalar(-d.elbowR * .12 * el0)), eh, 1 + .08 * el0); set('fore' + s, I.m, q2);
      set('twist' + s, rot(off('fore' + s, 'twist' + s), q2).add(I.m), tq(ta * .55)); set('wrist' + s, W, half(tq(ta), qa, .5)); set('hand' + s, W, qa); r.arms[s] = { S, E: I.m, W, q: qa, twist: ta / D, miss: goal.distanceTo(W), dv: goal.clone().sub(W) };
      if (r.noFingers) continue;
      // fingers
      const H = { ...HANDS.rest, ...hand }; for (const n of [...FN, 'thumb']) {
        let q = qa, p = rot(off('hand' + s, n + '1' + s), qa).add(W); for (let i = 1; i <= 3; i++) {
          const t = F.F[n][i - 1].dir; let j; if (n === 'thumb') { j = new Q4(); if (i === 1) j.multiply(new Q4().setFromAxisAngle(F.up, (H.tOut || 0) * D * -g)).multiply(new Q4().setFromAxisAngle(rd, (H.tIn || 0) * D * g)); const ax = new V3().crossVectors(t, F.up).normalize(), bx = ax.clone().multiplyScalar(-.5).addScaledVector(F.up, g * .86).normalize(); j.multiply(new Q4().setFromAxisAngle(bx, (H['t' + i] || 0) * D)); }
          else { const ax = new V3().crossVectors(F.up, t).normalize(); j = new Q4().setFromAxisAngle(ax, (H[n + i] || 0) * D); if (i === 1) j.premultiply(new Q4().setFromAxisAngle(F.up, (H.spread || 0) * D * -g * { idx: 1, mid: .22, rng: -.5, lit: -1.25 }[n])); }
          const q0 = q; q = q.clone().multiply(j); set(n + i + 'h' + s, p, half(q0, q, .5)); set(n + i + s, p, q); if (i < 3) p = rot(off(n + i + s, n + (i + 1) + s), q).add(p); } }
    }
    if (bones.tail) { const w = P.sway || [0, 0], p = rot(off('hips', 'tail'), half(qh, qs, .35)).add(hp), up = half(qh, euler(h.yaw, Math.min(0, h.pitch * .4), 0), .75), q1 = up.clone().multiply(new Q4().setFromEuler(new THREE.Euler(-w[1] * .6 - .04, 0, w[0] * .6))), q2 = up.clone().multiply(new Q4().setFromEuler(new THREE.Euler(-w[1] * 1.3, 0, w[0] * 1.3))); set('tail', p, q1); set('tail2', rot(off('tail', 'tail2'), q1).add(p), q2); }
    r.skel.bones.forEach(b => b.updateMatrix());
  };
  r.at = (bone, local = [0, 0, 0]) => { const b = bones[bone]; return rot(v(local), b.quaternion).add(b.position).applyEuler(r.root.rotation).add(r.root.position).toArray(); };
  r.points = () => ({ head: r.at('head', [0, d.head * .5, 0]), top: r.at('head', [0, d.head, 0]), eyes: r.at('head', [0, d.head * .45, d.headW * .48]), chest: r.at('chest'), hips: r.at('hips'), handL: r.at('handL', palm('L')), handR: r.at('handR', palm('R')), wristL: r.at('handL'), wristR: r.at('handR'), footL: r.at('footL'), footR: r.at('footR'), toeL: r.at('toeL'), toeR: r.at('toeR'), elbowL: r.at('foreL'), elbowR: r.at('foreR') });
  const palm = s => { const F = fingers[s]; return F.dir.clone().multiplyScalar(d.hand * .34).addScaledVector(F.up, -d.hand * .07).toArray(); };
}
/* shoulder a, goal b, lengths l1 l2, pole = where the middle joint points -> {m middle joint, e real end, hinge, bend (degrees)} */
const lerp1 = (a, b, t) => a + (b - a) * t;
function two(a, b, l1, l2, pole) {
  const to = b.clone().sub(a); let L = to.length(); const max = (l1 + l2) * .9992, min = Math.abs(l1 - l2) + (l1 + l2) * .12, dir = L > 1e-6 ? to.divideScalar(L) : new V3(0, -1, 0); L = clamp(L, min, max); const p = pole.clone().addScaledVector(dir, -pole.dot(dir)); if (p.lengthSq() < 1e-8) p.set(0, 0, 1).addScaledVector(dir, -dir.z); p.normalize();
  const c = (l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), s = Math.sqrt(Math.max(0, 1 - c * c)); return { m: a.clone().addScaledVector(dir, l1 * c).addScaledVector(p, l1 * s), e: a.clone().addScaledVector(dir, L), hinge: new V3().crossVectors(p, dir).normalize(), bend: 180 - Math.acos(clamp((l1 * l1 + l2 * l2 - L * L) / (2 * l1 * l2), -1, 1)) / D };
}

/* hands: degrees. finger1..3 = bend of the three joints (towards the palm), spread, tOut = thumb away from the palm in its plane, tIn = thumb turned in front of the palm, t1..t3 = bend of the thumb */
const hs = (a, o = {}) => { const r = {}; FN.forEach((n, i) => a[i].forEach((x, j) => r[n + (j + 1)] = x)); return { ...r, spread: 0, tOut: 0, tIn: 0, t1: 0, t2: 0, t3: 0, ...o }; };
export const HANDS = {
  rest: hs([[14, 22, 12], [20, 26, 14], [25, 30, 16], [30, 32, 18]], { spread: -5, tOut: -12, tIn: 14, t2: 8, t3: 8 }),
  open: hs([[-4, 4, 3], [-3, 3, 2], [-3, 4, 3], [-5, 5, 4]], { spread: 7, tOut: 12, tIn: -4 }),
  stop: hs([[-6, 5, 4], [-5, 5, 4], [-5, 6, 4], [-8, 7, 5]], { spread: 5, tOut: 10, tIn: -2, t2: 4 }),
  flat: hs([[0, 3, 2], [0, 3, 2], [0, 3, 2], [0, 4, 2]], { spread: -6, tOut: -8, t2: 6 }),
  push: hs([[-22, 10, 8], [-20, 10, 8], [-20, 11, 8], [-24, 12, 8]], { spread: 6, tOut: 8, tIn: -4, t2: 6 }),
  fist: hs([[72, 98, 58], [78, 100, 58], [82, 100, 58], [86, 98, 58]], { spread: -9, tOut: -34, tIn: 46, t1: 12, t2: 34, t3: 42 }),
  grip: hs([[48, 62, 34], [50, 64, 34], [52, 64, 34], [54, 62, 32]], { spread: -5, tOut: -14, tIn: 52, t2: 18, t3: 24 }),
  hold: hs([[34, 44, 22], [36, 46, 22], [38, 46, 24], [40, 44, 24]], { spread: -3, tOut: 0, tIn: 40, t2: 12, t3: 16 }),
  point: hs([[2, 4, 3], [72, 96, 50], [78, 98, 50], [82, 96, 50]], { spread: -5, tOut: -30, tIn: 44, t1: 10, t2: 30, t3: 36 }),
  thumb: hs([[72, 98, 58], [78, 100, 58], [82, 100, 58], [86, 98, 58]], { spread: -9, tOut: 34, tIn: -10 }),
  pinch: hs([[46, 44, 18], [30, 34, 16], [26, 32, 16], [24, 30, 16]], { spread: 0, tOut: -6, tIn: 48, t2: 14, t3: 12 }),
  stone: hs([[-1, 3, 2], [-1, 3, 2], [-1, 3, 2], [-2, 4, 2]], { spread: -1.5, tOut: 6, tIn: -8, t2: 2 }),
  spread: hs([[-8, 2, 2], [-6, 2, 2], [-6, 2, 2], [-10, 3, 2]], { spread: 14, tOut: 18, tIn: -6 }),
};
