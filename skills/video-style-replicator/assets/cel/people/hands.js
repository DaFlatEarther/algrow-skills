/* hands.js - one well made hand for everybody.   const h = makeHand(G, { side:'L', size:.17, skin:'#c98b62', shade:'#8d5067', nail:'#e8b49a'|false, lines:true, fat:0 }); h.group, h.pose('wave')
   Space of a hand: origin = the wrist, fingers +y, palm +z, thumb of a left hand -x, of a right hand +x. hangHands(G, R, o) puts both on a body made with c_rig.js. Poses: HANDS (degrees). The shape is sculpted once: you_handshape.mjs -> you_hand.js */
import * as THREE from 'three';
import B from './hand_data.js';
const D = Math.PI / 180, V = (x, y, z) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k;
export const FINGERS = ['idx', 'mid', 'rng', 'lit'];
const hs = (a, o = {}) => { const r = {}; FINGERS.forEach((n, i) => a[i].forEach((x, j) => { r[n + (j + 1)] = x; })); return { ...r, spread: 0, cup: 0, tOut: 0, tIn: 0, t1: 0, t2: 0, t3: 0, ...o }; };
/* finger1..3 bend of the joints towards the palm, spread (0 = the fan of the open hand, -11 = parallel), cup = hollow palm, tOut thumb away in the plane of the palm, tIn thumb turned in front of the palm, t1..t3 bend of the thumb */
export const HANDS = {
  rest: hs([[16, 22, 12], [21, 27, 14], [26, 31, 16], [30, 32, 18]], { spread: -9, cup: 8, tOut: -5, tIn: 18, t1: -4, t2: 8, t3: 12 }),
  open: hs([[-2, 5, 3], [-1, 4, 3], [-1, 5, 3], [-3, 6, 4]], { spread: -2, tOut: 2, tIn: 4, t2: 2 }),
  flat: hs([[0, 2, 2], [0, 2, 2], [0, 2, 2], [0, 3, 2]], { spread: -10, tOut: -30, tIn: 41, t1: -28, t2: 14, t3: 15 }),
  wave: hs([[-5, 6, 4], [-3, 5, 4], [-2, 7, 4], [-6, 8, 5]], { spread: 3, tOut: 10, tIn: 2, t3: -6 }),
  five: hs([[-7, 3, 2], [-6, 2, 2], [-6, 3, 2], [-9, 4, 3]], { spread: 5, tOut: 14, tIn: -2, t3: -10 }),
  spread: hs([[-9, 2, 1], [-7, 2, 1], [-7, 2, 1], [-11, 3, 2]], { spread: 10, tOut: 20, tIn: -4, t3: -14 }),
  print: hs([[0, 1, 1], [0, 1, 1], [0, 1, 1], [0, 1, 1]], { spread: 8, tOut: 14, tIn: -4, t3: -6 }),
  stop: hs([[-9, 7, 4], [-8, 6, 4], [-8, 7, 4], [-11, 8, 5]], { spread: -4, tOut: 4, tIn: 0, t2: 4 }),
  fist: hs([[78, 100, 52], [82, 102, 52], [86, 102, 52], [90, 100, 52]], { spread: -11, cup: 14, tOut: 12, tIn: 30, t1: 16, t2: 34, t3: 61 }),
  thumb: hs([[80, 102, 52], [84, 103, 52], [88, 102, 52], [92, 100, 52]], { spread: -11, cup: 14, tOut: -12, tIn: 50, t1: -28, t2: -34, t3: -4 }),
  point: hs([[4, 5, 3], [80, 100, 52], [86, 101, 52], [90, 99, 52]], { spread: -11, cup: 12, tOut: 12, tIn: 30, t1: 16, t2: 34, t3: 61 }),
  grip: hs([[52, 66, 38], [55, 68, 38], [58, 68, 38], [61, 66, 36]], { spread: -10, cup: 10, tOut: 3, tIn: 7, t1: 27, t2: 45, t3: 17 }),
  cable: hs([[70, 88, 46], [74, 90, 46], [78, 90, 46], [82, 88, 46]], { spread: -11, cup: 12, tOut: 15, tIn: 20, t1: 26, t2: 31, t3: 55 }),
  hold: hs([[30, 42, 22], [33, 44, 22], [36, 45, 24], [39, 43, 24]], { spread: -7, cup: 8, tOut: 4, tIn: 6, t1: 30, t2: 48, t3: 6 }),
  pinch: hs([[40, 62, 28], [32, 36, 18], [26, 32, 16], [22, 28, 16]], { spread: -5, cup: 8, tOut: 3, tIn: -1, t1: 25, t2: 31, t3: 33 }),
  fork: hs([[60, 70, 30], [64, 76, 40], [70, 80, 42], [74, 78, 42]], { spread: -11, cup: 12, tOut: 6, tIn: 26, t1: 9, t2: 25, t3: 39 }),
  pocket: hs([[10, 12, 8], [12, 14, 8], [14, 16, 10], [16, 18, 10]], { spread: -11, cup: 6, tOut: 0, tIn: 10, t2: 6 }),
};
const mixOf = p => { if (typeof p === 'string') { if (!HANDS[p]) throw new Error(`hands: no pose "${p}" (${Object.keys(HANDS).join(' ')})`); return HANDS[p]; } if (!Array.isArray(p)) return p; const r = {}, W = p.reduce((a, q) => a + q[1], 0) || 1; for (const [n, w] of p) { const h = mixOf(n); for (const k in HANDS.rest) r[k] = (r[k] || 0) + (h[k] || 0) * w / W; } return r; };

// ---------- the sculpted shape, unpacked once per level and side
const got = {};
function raw() { if (got.raw) return got.raw; const o = {}; for (const lv of ['hi', 'lo']) { const s = atob(B[lv].data), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); o[lv] = u.buffer; } return got.raw = o; }
const F = (u, [o, n], k, flip) => { const a = new Int16Array(u, o, n), r = new Float32Array(n); for (let i = 0; i < n; i++) r[i] = a[i] / 32767 * k * (flip && i % 3 === 0 ? -1 : 1); return r; }, U8 = (u, [o, n]) => new Uint8Array(u, o, n);
function shape(lv, side, fat) {
  const key = lv + side + fat; if (got[key]) return got[key]; const b = B[lv], u = raw()[lv], fl = side === 'R', P = F(u, b.pos, b.size, fl), N = F(u, b.nor, 1, fl), idx = b.big ? new Uint32Array(u, ...b.idx).slice() : new Uint16Array(u, ...b.idx).slice(); if (fl) for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  const thick = y => fat * .020 * clamp((y + .05) / .3), fatten = (P, N) => { if (fat) for (let i = 0; i < P.length; i += 3) { const k = thick(P[i + 1]); P[i] += N[i] * k; P[i + 1] += N[i + 1] * k * .4; P[i + 2] += N[i + 2] * k; } return P; }; fatten(P, N); const lk = U8(u, b.lk), LK = new Float32Array(b.n); for (let i = 0; i < b.n; i++) LK[i] = lk[i] / 255;
  const L = b.lines, LP = fatten(F(u, L.pos, b.size, fl), F(u, L.nor, 1, fl)), LN = F(u, L.nor, 1, fl), lwi = U8(u, L.wi), lww = U8(u, L.ww), rib = {};
  let o = 0; L.n.forEach((n, li) => {                                                                                         // flat ribbons with thin ends
    const R = rib[L.kind[li]] || (rib[L.kind[li]] = { pos: [], nor: [], wi: [], ww: [], idx: [] }), base = R.pos.length / 3, at = (j, A) => V(A[(o + j) * 3], A[(o + j) * 3 + 1], A[(o + j) * 3 + 2]);
    for (let i = 0; i < n; i++) { const p = at(i, LP), m = at(i, LN), t = at(Math.min(n - 1, i + 1), LP).sub(at(Math.max(0, i - 1), LP)).normalize(), s = V(0, 0, 0).crossVectors(m, t).normalize(), q = i / (n - 1), w = L.w[li] * Math.pow(Math.sin(Math.PI * clamp(.03 + q * .94)), .6); for (const e of [-1, 1]) { R.pos.push(p.x + s.x * w * e, p.y + s.y * w * e, p.z + s.z * w * e); R.nor.push(m.x, m.y, m.z); for (let c = 0; c < 4; c++) { R.wi.push(lwi[(o + i) * 4 + c]); R.ww.push(lww[(o + i) * 4 + c]); } } if (i) { const a = base + i * 2 - 2; R.idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); } }
    o += n; });
  return got[key] = { P, N, LK, idx, col: U8(u, b.col), nailId: b.names.indexOf('nail'), wi: U8(u, b.wi), ww: U8(u, b.ww), n: b.n, rib };
}
const hexmix = (a, b, k) => '#' + new THREE.Color(a).convertLinearToSRGB().lerp(new THREE.Color(b).convertLinearToSRGB(), k).toArray().map(x => Math.round(clamp(x) * 255).toString(16).padStart(2, '0')).join('');
let GID = 91000;

/** one hand. o: side size skin shade nail lines fat level 'hi'|'lo' gid (the same number as the fore-arm = no line between them) mat {options of G.fig} creases knuckles (default: on) */
export function makeHand(G, o = {}) {
  const side = o.side === 'R' ? 'R' : 'L', g = side === 'L' ? 1 : -1, size = o.size || .17, skin = o.skin || '#ffe9d6', shade = o.shade || hexmix(skin, '#5a3f8f', .38), S = shape(o.level === 'lo' ? 'lo' : 'hi', side, o.fat || 0), group = new THREE.Group(), body = new THREE.Group(); body.scale.setScalar(size); group.add(body);
  const bones = {}, list = B.bones.map(n => { const b = bones[n] = new THREE.Bone(); b.name = n; body.add(b); return b; }), skel = new THREE.Skeleton(list, list.map(() => new THREE.Matrix4())), gid = o.gid ?? GID++;
  const skinned = (geo, mat, id = gid) => { const m = new THREE.SkinnedMesh(geo, mat); m.bind(skel, new THREE.Matrix4()); m.frustumCulled = false; m.userData.move = m.userData.person = true; m.userData.gid = id; body.add(m); return m; };
  const meshes = {}, build = (S, tag) => {
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(S.P, 3)); geo.setAttribute('normal', new THREE.BufferAttribute(S.N, 3)); geo.setAttribute('lineK', new THREE.BufferAttribute(S.LK, 1)); geo.setAttribute('skinIndex', new THREE.BufferAttribute(S.wi, 4)); geo.setAttribute('skinWeight', new THREE.BufferAttribute(S.ww, 4, true)); geo.setIndex(new THREE.BufferAttribute(S.idx, 1)); geo.userData.smooth = true;
  let mat; const base = { noReceive: true, line: .8, ...o.mat }; if (o.nail === false) mat = G.fig(skin, { shade, ...base }); else { const c = new Float32Array(S.n * 3), s = new Float32Array(S.n * 3), n1 = o.nail || hexmix(skin, '#f2a9a0', .30), T = [[skin, shade], [n1, o.nailShade || hexmix(hexmix(shade, n1, .25), '#5a3f8f', .06)]].map(q => q.map(x => new THREE.Color(x))); for (let i = 0; i < S.n; i++) { const t = T[S.col[i] === S.nailId ? 1 : 0]; t[0].toArray(c, i * 3); t[1].toArray(s, i * 3); } geo.setAttribute('color', new THREE.BufferAttribute(c, 3)); geo.setAttribute('shade', new THREE.BufferAttribute(s, 3)); mat = G.fig('#ffffff', { vertexColors: true, shadeColors: true, ...base }); }
  const mesh = skinned(geo, mat); mesh.name = 'hand' + side + tag; const ink = o.lineColor || hexmix(shade, '#2a1140', .45), soft = hexmix(shade, '#4a2a68', .22); meshes['hand' + tag] = mesh; const all = [mesh];
  if (o.lines !== false) for (const [k, col] of [['palm', ink], ['crease', soft], ['knuckle', soft], ['tendon', soft], ['nail', soft]]) { const R = S.rib[k]; if (!R || (k === 'nail' && o.nail === false) || o[k] === false) continue; const q = new THREE.BufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute(R.pos, 3)); q.setAttribute('normal', new THREE.Float32BufferAttribute(R.nor, 3)); q.setAttribute('skinIndex', new THREE.Uint8BufferAttribute(R.wi, 4)); q.setAttribute('skinWeight', new THREE.BufferAttribute(new Uint8Array(R.ww), 4, true)); q.setIndex(R.idx); q.setAttribute('gid', new THREE.BufferAttribute(new Float32Array(R.pos.length / 3).fill(gid), 1)); const m = meshes[k + tag] = skinned(q, G.fig(col, { unlit: true, line: 0, side: 'double', over: 2 })); m.userData.noLine = m.userData.noShadow = true; all.push(m); }
  return { mat, all }; }, near = build(S, ''), far = o.level === 'auto' ? build(shape('lo', side, o.fat || 0), 'Lo') : null, mat = near.mat;
  /** level:'auto' only: px = height of the hand in the picture; small hands get the light mesh */
  const detail = px => { if (!far) return; const n = !(px < 210); near.all.forEach(m => { m.visible = n; }); far.all.forEach(m => { m.visible = !n; }); }; detail(1e9);
  // ---------- the joints
  const mir = a => V(a[0] * g, a[1], a[2]), CH = {}, Y = V(0, 1, 0), ZZ = V(0, 0, 1); for (const n of [...FINGERS, 'thumb']) { const P = B.chains[n].map(mir), T = [0, 1, 2].map(i => P[i + 1].clone().sub(P[i])), L = T.map(t => t.length()); T.forEach(t => t.normalize()); CH[n] = { P, T, L, d: B.deltas[n] }; }
  const ta = V(B.thumbAx[0], B.thumbAx[1] * g, B.thumbAx[2] * g), thumbAx = CH.thumb.T.map(t => ta.clone().addScaledVector(t, -ta.dot(t)).normalize());                                                                                                        // bends away from the nail
  const inv = (n, p) => { skel.boneInverses[B.bones.indexOf(n)].makeTranslation(-p.x, -p.y, -p.z); }, rest = {}; for (const n of ['palm', 'cup1', 'cup2']) { rest[n] = V(0, 0, 0); inv(n, rest[n]); }
  for (const n in CH) { const c = CH[n]; for (let j = 0; j < 3; j++) { const d = c.d[j], p = c.P[j]; const before = j ? c.T[j - 1] : c.T[0]; rest[n + (j + 1) + 'a'] = p.clone().addScaledVector(before, -d / 3); rest[n + (j + 1) + 'b'] = p.clone().addScaledVector(c.T[j], d / 3); rest[n + (j + 1) + 'c'] = p.clone().addScaledVector(c.T[j], d); for (const q of ['a', 'b', 'c']) inv(n + (j + 1) + q, rest[n + (j + 1) + q]); } }
  const obj = (n, b) => { const x = new THREE.Object3D(); x.name = n; (b || body).add(x); return x; }, palm = obj('palm'), grip = obj('grip'), tips = {}; for (const n in CH) tips[n] = obj('tip_' + n); const one = 1 / size; for (const x of [palm, grip, ...Object.values(tips)]) x.scale.setScalar(one);                 // what hangs there is in metres again
  const put = (n, p, q) => { bones[n].position.copy(p); bones[n].quaternion.copy(q); }, q0 = Q(), J = {};
  const aa = (ax, a) => Q().setFromAxisAngle(ax, a * D);
  const pose = (what, turn) => {
    const H = { ...HANDS.rest, ...mixOf(what || 'rest') }; const cu = H.cup || 0, c1 = aa(Y, -cu * .5 * g), c2 = aa(Y, -cu * g); put('palm', V(0, 0, 0), q0); put('cup1', V(0, 0, 0), c1); put('cup2', V(0, 0, 0), c2);
    for (const n in CH) {
      const c = CH[n], par = n === 'lit' ? c2 : n === 'rng' ? c1 : q0; let q = par.clone(), p = c.P[0].clone().addScaledVector(c.T[0], -c.d[0]).applyQuaternion(par); J[n] = [];
      for (let j = 0; j < 3; j++) {
        const t0 = j ? c.T[j - 1] : c.T[0], t1 = c.T[j], d = c.d[j]; let turnQ;
        if (n === 'thumb') { turnQ = aa(thumbAx[j], H['t' + (j + 1)] || 0); if (!j) turnQ = aa(Y, (H.tIn || 0) * g).multiply(aa(ZZ, (H.tOut || 0) * g)).multiply(turnQ); }
        else { const ax = V(0, 0, 0).crossVectors(t1, ZZ).normalize(); turnQ = aa(ax, H[n + (j + 1)] || 0); if (!j) turnQ = aa(ZZ, ((H.spread || 0) * { idx: 1, mid: .28, rng: -.5, lit: -1.25 }[n] + (H[n + 0] || 0)) * g).multiply(turnQ); }
        const f = k => q.clone().multiply(q0.clone().slerp(turnQ, k)), step = (k, len, t) => p.add(t.clone().applyQuaternion(f(k)).multiplyScalar(len)); J[n].push(p.clone().addScaledVector(t0.clone().applyQuaternion(q), d));
        step(1 / 6, d * 2 / 3, t0); put(n + (j + 1) + 'a', p, f(1 / 3)); step(.5, d / 3, t0); step(.5, d / 3, t1); put(n + (j + 1) + 'b', p, f(2 / 3)); step(5 / 6, d * 2 / 3, t1); q = f(1); put(n + (j + 1) + 'c', p, q);
        const rest1 = c.L[j] - d - (j < 2 ? c.d[j + 1] : 0); p.add(t1.clone().applyQuaternion(q).multiplyScalar(rest1)); }
      tips[n].position.copy(p); tips[n].quaternion.copy(q); J[n].push(p.clone());
    }
    palm.position.set(.0, .30, .075); grip.position.copy(J.mid[1]).lerp(J.rng[1], .5).multiplyScalar(.5).add(V(.0, .42, .0).multiplyScalar(.5)).setZ(.115); if (turn) body.quaternion.copy(turn); return H;
  };
  pose('rest'); return { group, body, bones, meshes, skel, mat, size, side, pose, palm, grip, tips, joints: J, chains: CH, gid, detail };
}

/** both hands on a body made with c_rig.js (bones handL, handR have no rotation at rest). R.solve(P) poses them too. gives { L, R } */
export function hangHands(G, R, o = {}) {
  const d = R.dims, H = {}; for (const s of ['L', 'R']) {
    const h = H[s] = makeHand(G, { size: d.hand, ...o, ...(o[s] || {}), side: s }), g = s === 'L' ? 1 : -1, u = R.rest['hand' + s].clone().sub(R.rest['arm' + s]).normalize(), up = V(-u.y * g, Math.abs(u.x), 0), x = V(0, 0, -g);                       // fingers along the arm, back of the hand up, thumb to +z
    h.group.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, u, up.negate())); R.bones['hand' + s].add(h.group);
  }
  const was = R.solve; R.solve = P => { was(P); for (const s of ['L', 'R']) H[s].pose(blend(P[s])); }; return H;
}
/** the mixed hand numbers of a list of arms (pose numbers of poses.js: [{w, hand}, ..]) */
export const blend = L => { L = [].concat(L || []); const T = L.reduce((a, q) => a + (q.w ?? 1), 0) || 1, r = {}; for (const A of L) { const h = mixOf(A.hand || 'rest'); for (const k in HANDS.rest) r[k] = (r[k] || 0) + (h[k] || 0) * (A.w ?? 1) / T; } return r; };
export const things = { hand(G, o = {}) { const h = makeHand(G, o); return { group: h.group, pose(st) { h.pose(st.hand || 'rest'); }, bones: { palm: h.palm, grip: h.grip, ...h.tips }, points: () => ({ palm: [0, h.size * .3, h.size * .07] }) }; } };
