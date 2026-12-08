// Characters from a shot list entry -> 2D puppets standing in the 3D set (shared by every set).
// cast entry: { who, at: [x, y] (Blender ground coords, metres), h: figure height in m (1.6 adult), o: roverArt options }
// The set (world) supplies: groundAt(x, y) -> z of the feet, light(x, y, cam) -> { tintA, tintB, rimCol, rimToward },
// blob: { color, op, w, d } (soft contact shadow) and proxy: true (invisible body + head that cast the key light's shadow).
import { THREE, blob } from './core.js';
import { resolveOpts } from './rover.js';
import { runParams, runJoints, runnerSvg, runnerProxy } from './runner.js';
import { backSvg } from './backview.js';
import { chalkHandSvg } from './contact.js';

export const T3 = (x, y, z = 0) => [x, z, -y];

// (round 8) world.lamps: [{ at: [x, y], r (m, reach), color: [r, g, b] (the tint a figure takes right at the lamp),
// k (0..1, strength) }] - a practical light (a lantern, a lamp on a desk) warms the figures near it on the side toward
// it, on top of whatever the set's light() gives. The near side of the drawing (tintA = picture left, tintB = picture
// right) mixes toward the lamp colour by k * (1 - d / r)^2, the far side by 45 % of that. Sets that already do this in
// their own light() (camp, roadcamp, nightroad) keep theirs; new sets just list their lamps.
export function lampLift(L0, lamps, x, y) {
  const L = Object.assign({}, L0); let A = (L.tintA || [1, 1, 1]).slice(), B = (L.tintB || [1, 1, 1]).slice(), any = false;
  for (const lp of lamps) {
    const d = Math.hypot(x - lp.at[0], y - lp.at[1]), r = lp.r ?? 3; if (d >= r) continue;
    const w = (lp.k ?? 0.35) * (1 - d / r) ** 2, col = lp.color || [1.08, 0.86, 0.6], left = lp.at[0] < x;
    const mixTo = (T, k) => T.map((v, i) => v + (col[i] - v) * k);
    if (left) { A = mixTo(A, w); B = mixTo(B, w * 0.45); } else { B = mixTo(B, w); A = mixTo(A, w * 0.45); }
    any = true;
  }
  if (any) { L.tintA = A; L.tintB = B; }
  return L;
}
const proxyM = new THREE.MeshBasicMaterial();
const BODY = new THREE.LatheGeometry([[0, 0], [0.24, 0.02], [0.3, 0.3], [0.3, 0.8], [0.22, 0.98], [0, 1.0]].map(([r, y]) => new THREE.Vector2(r, y)), 10), HEAD = new THREE.IcosahedronGeometry(0.39, 2);

// ---- (round 9) continuous acting, kit-side (roverArt untouched) -------------------------------------------------------
// The draw a pose change gets on screen. roverArt alone: the old pose, one anticipation drawing pulled back 10 %, the new
// pose 13 % overshot, a 4 % settle, the hold: the hand jumps the whole way in one drawing. Now every arm change of an
// acted figure (o.act) is drawn as
//   n-2  anticipation: the hand dips back away from where it is going (14 % of the move; not from 'rest' / 'chest',
//        whose thumb is drawn on the other side, nor when the previous change on that arm is under 4 drawings back)
//   n-1  the in-between, on an ARC: halfway, bowed out away from the shoulder by 22 % of the hand's travel (max 0.45 u),
//        the elbow by half that; the hand shape of the move ('fist' toward a fist or a gun, 'open' between open hands,
//        else 'mitt'); skipped when the hand moves under 0.35 u or the arm changed under 3 drawings back
//   n    the new pose, overshot (roverArt), n+1 settle (roverArt), then the hold.
// The written key time stays the time the new pose lands. The extra drawings are added as act keys (merged into an
// existing key on the same drawing when it leaves that arm free) and their poses registered in roverArt's ARMP / HANDP
// under '_a_from_to' / '_m_from_to'. No keys are added around a hop, 'shock' or 'wink' key (5 drawings), after o.dieAt,
// in a gait, or with o.noArc. A figure with no o.act that roverArt would give its own fidgets (autoAct) gets them as
// keys here, with arcs, and WITHOUT the fidget head tips (review: head tips rare); talk gestures keep theirs.
// (round 10) an arm pose written inline in o.arms / o.act: L or R = [[ex, ey], [wx, wy], hand] (puppet units, like roverArt's
// ARMP: elbow and wrist of the screen-right arm, mirrored for L; hand = a HANDP shape, default 'mitt') is registered in
// ARMP / HANDP as '_p<n>'. For contact acting placed for one shot (a hand that must land in a pocket, on a shoulder).
let PN = 0;
function inlinePoses(o) {
  const lib = window.ROVER_EXTRA && window.ROVER_EXTRA.lib; if (!lib) return;
  const reg = (v) => { if (!Array.isArray(v)) return v; const nm = '_p' + (PN++); lib.ARMP[nm] = [v[0], v[1]]; lib.HANDP[nm] = v[2] || 'mitt'; return nm; };
  if (o.arms) { o.arms = Object.assign({}, o.arms); for (const sd of ['L', 'R']) if (o.arms[sd]) o.arms[sd] = reg(o.arms[sd]); }
  if (Array.isArray(o.act)) o.act = o.act.map((k) => { const q = Object.assign({}, k); for (const sd of ['L', 'R']) if (q[sd]) q[sd] = reg(q[sd]); return q; });
}
const D12 = (t) => Math.ceil((t - 1e-6) * 12);
function arcActs(o) {
  const lib = window.ROVER_EXTRA && window.ROVER_EXTRA.lib; if (!lib || o.gait || o.noArc) return;
  if (!Array.isArray(o.act) && !o.dieAt && !o.noAuto && !o.still && lib.autoAct) {
    const silent = (tt) => !(o.talk || []).some((w) => tt >= w[0] - 0.25 && tt < w[1] + 0.35);
    o.act = lib.autoAct(o).map((k) => (silent(k.t) && !k.L && !k.R ? null : Object.assign({}, k, silent(k.t) ? { tilt: o.tilt || 0 } : {}))).filter(Boolean);
  }
  if (!Array.isArray(o.act) || !o.act.length) return;
  const A = lib.ARMP, HP = lib.HANDP, keys = o.act.map((k) => Object.assign({}, k)), cur = { L: (o.arms || {}).L || 'rest', R: (o.arms || {}).R || 'rest' }, lastN = { L: -99, R: -99 }, add = [];
  let quiet = -99;
  const P2 = (p) => (A[p] || A.rest);
  for (const k of keys) {
    const n = D12(k.t);
    for (const s of ['L', 'R']) {
      if (!k[s]) continue; if (k[s] === cur[s]) { lastN[s] = n; continue; }
      const P = cur[s], T = k[s], gap = n - lastN[s]; cur[s] = T; lastN[s] = n;
      if (k.t <= 1e-6 || n - 1 <= Math.max(0, quiet) || gap < 3 || (o.dieAt && k.t >= o.dieAt.t - 1e-6)) continue;
      const [pe, pw] = P2(P), [te, tw] = P2(T), cx = tw[0] - pw[0], cy = tw[1] - pw[1], ch = Math.hypot(cx, cy); if (ch < 0.35) continue;
      let nx = -cy / ch, ny = cx / ch; const mx = (pw[0] + tw[0]) / 2, my = (pw[1] + tw[1]) / 2; if (nx * (mx - 1.0) + ny * (my + 2.95) < 0) { nx = -nx; ny = -ny; }
      const bow = Math.min(0.45, 0.22 * ch), r3 = (v) => Math.round(v * 1000) / 1000;
      const mid = '_m_' + P + '_' + T, hp = HP[P] || 'fist', ht = HP[T] || 'fist';
      if (!A[mid]) { A[mid] = [[r3((pe[0] + te[0]) / 2 + nx * bow * 0.5), r3((pe[1] + te[1]) / 2 + ny * bow * 0.5)], [r3(mx + nx * bow), r3(my + ny * bow)]];
        HP[mid] = ht === 'gun' || ht === 'fist' || hp === 'gun' ? 'fist' : ht === 'open' && hp === 'open' ? 'open' : ht === 'flat' && hp === 'flat' ? 'flat' : 'mitt'; }
      add.push({ n: n - 1, s, pose: mid });
      if (gap >= 4 && n - 2 > Math.max(0, quiet) && ch >= 0.6 && P !== 'rest' && P !== 'chest') {
        const an = '_a_' + P + '_' + T; if (!A[an]) { A[an] = [[r3(pe[0] - 0.1 * (te[0] - pe[0])), r3(pe[1] - 0.1 * (te[1] - pe[1]))], [r3(pw[0] - 0.14 * cx), r3(pw[1] - 0.14 * cy)]]; HP[an] = hp; }
        add.push({ n: n - 2, s, pose: an });
      }
    }
    if (k.hop || k.expr === 'shock' || k.expr === 'wink') quiet = n + 5;
  }
  if (!add.length) return;
  for (const a of add) {
    const ex = keys.find((k) => D12(k.t) === a.n);
    if (ex) { if (!ex[a.s]) ex[a.s] = a.pose; continue; }
    keys.push({ t: a.n / 12, [a.s]: a.pose });
  }
  o.act = keys.map((k, i) => [k, i]).sort((a, b) => a[0].t - b[0].t || a[1] - b[1]).map(([k]) => k);
}
// Follow-through (weight): a standing figure whose arm goes out to one side (point, present, offer, show, aim...) leans
// 1.2 degrees that way with the gesture, and back upright when the arms come back in, through addBody's anticipation /
// overshoot / settle. Only for figures with no lean of their own in c.body; c.autoLean: false turns it off.
const REACH = { point: 1, present: 1, offer: 1, wide: 1, show: 1, aim: 1, aimLow: 1, reach: 1, reachLo: 1, wave: 1, out: 1, fistUp: 1, pointUp: 1, shrug: 1, up: 1, inspect: 1 };
function autoLeans(c, o) {
  if (c.autoLean === false || c.path || c.sit || c.ride || c.horse || c.deer || c.hen || o.gait || o.dieAt || o.seated || !Array.isArray(o.act)) return null;
  if ((c.body || []).some((k) => k.lean != null)) return null;
  const cur = { L: (o.arms || {}).L || 'rest', R: (o.arms || {}).R || 'rest' }, out = []; let last = 0;
  for (const k of o.act) { if (k.t <= 1e-6) continue; let ch = false;
    for (const s of ['L', 'R']) if (k[s] && !String(k[s]).startsWith('_') && k[s] !== cur[s]) { cur[s] = k[s]; ch = true; }
    if (!ch) continue; const lean = ((REACH[cur.R] ? 1 : 0) - (REACH[cur.L] ? 1 : 0)) * 1.2;
    if (lean !== last) { out.push({ t: k.t, lean }); last = lean; } }
  return out.length ? out : null;
}
// Walking in and out of frame: c.enter = { t1, dir, amp } walks in on the stride gait and stops on the figure's mark (at)
// at t1 (or from: x, the start, instead of t1); c.exit = { t0, dir, amp } stands on its mark, then walks off from t0. The
// speed is the gait's own (2.1 * amp * h / 5.6 m/s, amp 1 by default) so the feet do not slide; the walk draws the arm
// swing and turns the head the way it goes (o.act, o.turn, o.gaze hold again once it stands). A stop leans into the
// momentum and settles; a start leans back for an anticipation drawing first. Plain standing figures only.
export function walkOf(c) {
  const W = c.enter || c.exit; if (!W) return null;
  const h = c.h ?? 1.6, amp = W.amp ?? 1.0, v = (2.1 * amp * h) / 5.6;
  if (c.enter) { const dir = W.dir ?? (W.from != null ? Math.sign(c.at[0] - W.from) || 1 : 1), t1 = W.t1 ?? Math.abs(c.at[0] - W.from) / v, x0 = c.at[0] - dir * v * t1;
    return { enter: true, dir, amp, v, t0: 0, t1, at: [x0, c.at[1]], path: { v: [dir * v, 0], t0: 0, t1 } }; }
  const dir = W.dir ?? 1, t0 = W.t0 ?? 0;
  return { enter: false, dir, amp, v, t0, t1: 1e9, at: c.at.slice(), path: { v: [dir * v, 0], t0, t1: 1e9 } };
}

// (round 9) hands ON the table: the arm poses 'table' (forearms flat on the top, hands palm down) and 'tableCup' (a cup
// standing on it in the hand) are fitted per figure to the real surface in front of it: the highest registered prop
// (scene.userData.clip; not the room shell, not the figure's own seat, at least 0.4 m wide) under the hands (x +-0.15 m)
// and within 0.9 m in front of the body, whose top lies between 1.5 and 3.1 puppet units above the drawing's feet (a
// seated figure's card stands lower: seat - 1.1 u). The forearm is drawn lying on that top (its centre 0.2 u above
// it), registered as 'table_NNN' / 'tableCup_NNN'; with no such surface the generic poses stay.
// The drawing stands at the figure's depth, BEHIND the table's far edge: drawn at the top's true height the forearms
// float above the table whenever the camera looks down on it. So the height used is the one that lands, on screen, on
// the table top 8 cm in from its far edge (the camera is always level, so a vertical line at one depth projects affinely
// and this is exact at the shot's first frame).
function surfaceU(scene, world, c, x, y, z, h, cam) {
  const u = h / 5.6; let foot = z, yb = y, own = null;
  if (c.sit) { const S = Object.assign({}, (c.sit.on && world.seats && world.seats[c.sit.on]) || {}, c.sit); foot = z + (S.seat ?? 0.78 * u) - 1.1 * u; yb = y + (S.back ?? 0.05); own = S.on || null; }
  const zf = -yb; let best = null;
  for (const it of scene.userData.clip || []) {
    if (it.kind === 'shell' || it.name === own) continue;
    const b = it.box; if (b.max.x < x - 0.15 || b.min.x > x + 0.15 || b.max.x - b.min.x < 0.4) continue;
    if (b.max.z < zf + 0.04 || b.min.z > zf + 0.9) continue;
    const tp = (b.max.y - foot) / u; if (tp < 1.5 || tp > 3.1) continue;
    if (!best || b.max.y > best.top) best = { top: b.max.y, zEdge: Math.min(b.max.z, Math.max(b.min.z, zf)) + 0.08, name: it.name, b };
  }
  if (!best) return null;
  if (!cam) return (best.top - foot) / u;
  cam.updateMatrixWorld(); const ndc = (H, zz) => new THREE.Vector3(x, H, zz).project(cam).y;
  const yN = ndc(best.top, best.zEdge), y0 = ndc(foot, zf), y1 = ndc(foot + 3 * u, zf);
  return Math.abs(y1 - y0) < 1e-6 ? (best.top - foot) / u : ((yN - y0) / (y1 - y0)) * 3;
}
function fitTable(o, yy) {
  const lib = window.ROVER_EXTRA && window.ROVER_EXTRA.lib; if (!lib || yy == null) return;
  const s = Math.max(1.6, Math.min(2.75, yy)), n = Math.round(s * 100), A = lib.ARMP, HP = lib.HANDP, r3 = (v) => Math.round(v * 1000) / 1000;
  if (!A['table_' + n]) { A['table_' + n] = [[1.62, r3(-(s + 0.22))], [0.98, r3(-(s + 0.2))]]; HP['table_' + n] = 'flat';
    A['tableCup_' + n] = [[1.52, r3(-(s + 0.22))], [1.08, r3(-(s + 0.36))]]; HP['tableCup_' + n] = 'mitt'; }
  const sub = (v) => (v === 'table' || v === 'tableCup' ? v + '_' + n : v);
  if (o.arms) for (const k of ['L', 'R']) if (o.arms[k]) o.arms[k] = sub(o.arms[k]);
  for (const k of o.act || []) for (const sd of ['L', 'R']) if (k[sd]) k[sd] = sub(k[sd]);
}
const usesTable = (o) => JSON.stringify([o.arms || {}, (o.act || []).map((k) => [k.L, k.R])]).includes('"table');

export function addCast({ scene, puppets, cam }, world, list) {
  const out = [];
  for (const c0 of list || []) {
    // (round 10) pen: true - a hand that chalks (lib/contact.js chalkHandSvg): a card at the chalk tip the set gives on every
    // drawing (world.pen(t) -> { pos: [x, y, z] Blender, down }), lit as the set's figures; no body, no shadow, no blob
    if (c0.pen) { if (!world.pen) { console.warn(`${c0.who}: pen without world.pen in this set`); continue; }
      const hp = c0.h ?? 1.4, p0 = world.pen(0).pos, o0 = resolveOpts(c0.o || {});
      const it = puppets.add({ who: c0.who, pos: T3(...p0), h: hp, o: o0, light: () => (world.light ? world.light(p0[0], p0[1], cam, hp) : {}), svg: (lst, T, size) => chalkHandSvg(lst, T, size) });
      it.box = { w: 18, h: 18, foot: 9 }; it.aux = true; it.noClip = true; it.cast = c0;
      it.state = (T) => { const q = world.pen(T); return { pos: T3(...q.pos), o: Object.assign({}, o0, { down: q.down }) }; };
      out.push(it); continue; }
    const WK =!c0.path && !c0.sit && !c0.ride && !c0.horse ? walkOf(c0) : null;
    const c = WK ? Object.assign({}, c0, { at: WK.at, path: WK.path }) : c0;
    const [x, y] = c.at, h = c.h ?? 1.6, z = world.groundAt ? world.groundAt(x, y) : 0, o = resolveOpts(c.o);
    inlinePoses(o);
    // (round 8) acting keys in time order (roverArt stops at the first later key, so a key written out of order was
    // skipped until the list caught up), and the keys at t = 0 folded into the base pose: the shot opens IN that pose.
    // A t = 0 key that differed from the base drew a change on frame 0: the swish and the gun-draw lines of a pose that
    // was never taken on screen.
    if (Array.isArray(o.act) && o.act.length) {
      o.act = o.act.map((k, i) => [k, i]).sort((a, b) => a[0].t - b[0].t || a[1] - b[1]).map(([k]) => k);
      const arms = Object.assign({}, o.arms || {}); let fold = false;
      for (const k of o.act) { if (k.t > 1e-6) break;
        for (const s of ['L', 'R']) if (k[s]) { arms[s] = k[s]; fold = true; }
        if (k.expr) o.expr = k.expr; if (k.gaze) o.gaze = k.gaze; if (k.tilt != null) o.tilt = k.tilt; }
      if (fold) o.arms = arms;
    }
    // (round 9) arcs, anticipation and fidgets as keys (see arcActs); the follow-through leans join the body keys
    if (c.sit && c.sit.noLap && !o.arms && !o.act) o.arms = { L: 'table', R: 'table' };   // sitDown's default, here so it can be fitted
    // (round 10) a figure from behind hides its forearms: no table fit, no warning
    if (usesTable(o) && !c.back) { const su = surfaceU(scene, world, c, x, y, z, h, cam); fitTable(o, su); if (su == null) console.warn(`table pose: no table top in front of ${c.who}, the generic pose is kept`); }
    arcActs(o);
    const leans = autoLeans(c, o);
    const walk = WK ? { o: Object.assign({}, o, { gait: { type: 'stride', dir: WK.dir, amp: WK.amp }, act: undefined, arms: undefined, turn: undefined, gaze: [WK.dir * 0.8, 0] }) } : null;
    const lit =(x1, y1) => { const L0 = world.light ? world.light(x1, y1, cam, h) : {}; return world.lamps && world.lamps.length ? lampLift(L0, world.lamps, x1, y1) : L0; };
    const it = puppets.add({ who: c.who, pos: T3(x, y, z), h, o, light: () => lit(x, y) });
    it.cast = c0; out.push(it);
    if (walk) { const standO = o; it.o = (T) => ((WK.enter ? T < WK.t1 - 1e-6 : T >= WK.t0 - 1e-6) ? walk.o : standO); it.walk = WK; }
    // (round 6) sit: { seat, front, kick } seats the figure on a seat the SET provides (a chair, a log, a crate), its card at
    // the seat's middle (cast.at); seat = height of the seat top (m), front = distance from there to the seat's front edge
    // toward the camera (m). See sitDown() below.
    // (round 10) back: true | { turn, nape, seam } the figure seen from behind (lib/backview.js): an over-the-shoulder near
    // figure, a foreground listener, a sitter on the near side of a table or fire (seated from behind: no lap card)
    if (c.back) { o.back = typeof c.back === 'object' ? c.back : {}; if (o.bturn == null && o.back.turn != null) o.bturn = o.back.turn;
      it.svg = (lst, T, size) => backSvg(lst, T, size); it.back = true;
      // a near figure from behind is a framing shape: a shade darker than the lit subject (back.dim, 0.9) and a thinner rim
      const dim = o.back.dim ?? 0.9, lit0 = it.light; it.light = () => { const L = Object.assign({}, lit0());
        for (const k of ['tintA', 'tintB']) L[k] = (L[k] || [1, 1, 1]).map((v) => v * dim); L.rimK = (L.rimK ?? 1) * 0.5; return L; }; }
    if (c.sit) sitDown({ scene, puppets, cam }, world, c.back ? Object.assign({}, c, { sit: Object.assign({}, c.sit, { noLap: true }) }) : c, it, o, x, y, z, h);
    // (round 6) soft: px (at 1080) of blur on this figure's drawing: background extras sit in the softened set, not on it
    if (c.soft) it.soft = c.soft;
    // (minute 1, part 2) timed: [{ t, ...options }] options that change at t, on twos like the acting (a wallet changes
    // hands, a pocket empties); each override is merged over the base options from its time on
    if (c.timed) { const keys = c.timed.map((k) => Object.assign(resolveOpts(k), { t: k.t })).sort((a, b) => a.t - b.t);
      // (round 8) holds merge hand by hand: a key that names one hand leaves the other as it was (null empties a hand)
      const oT = it.o;   // (round 9) composes with a walk in / out (it.o already a function of time)
      it.o = (T) => { const tt = Math.floor(T * 12 + 1e-6) / 12, r = Object.assign({}, typeof oT === 'function' ? oT(T) : o); for (const k of keys) if (k.t <= tt + 1e-6) { const { t: _, ...rest } = k;
        if (rest.holds && r.holds) rest.holds = Object.assign({}, r.holds, rest.holds); Object.assign(r, rest); } return r; }; }
    // shake: [[t0, t1, amp]] the whole figure shakes on twos (laughing): it hops up by amp metres on every other drawing
    // and rocks a degree and a half the other way, from the feet
    if (c.shake) { const P0 = it.pos.slice();
      it.state = (T) => { const w = c.shake.find(([a, b]) => T >= a && T < b); if (!w) return { pos: P0, rot: 0 };
        const n = Math.floor((T - w[0]) * 12 + 1e-6), up = n % 2 === 0, k = Math.min(1, (w[1] - T) / 0.25);   // eases out over the last quarter second
        return { pos: [P0[0], P0[1] + (up ? w[2] : w[2] * 0.15) * k, P0[2]], rot: (up ? 1.4 : -1.1) * (w[3] ?? 1) * k, pivot: [0, 0] }; }; }
    // (minute 2) touch: prop names the character is meant to touch (skipped by its own clipping tests); ride: on roverArt's
    // 2D horse (drawn by ROVER_EXTRA.ride, a wider drawing box, a horse-length footprint and blob)
    if (c.touch) it.touch = [...(it.touch || []), ...c.touch];
    // (round 7b) ride: true | { gait, dir, ones, phase, f, colors, seed } on roverArt's own 2D horse with the kit's smooth gait
    // (lib/horse2d.js); gait from the path speed (gallop above 3 m/s, else walk; stand without a path); a rider shorter than
    // an adult sits on an adult-size horse. who: 'horse' with horse: { ... the same options } is a horse alone (tied up,
    // standing): an auxiliary item, not a character, with its idle (head dip, ear flick, tail swish) on twos.
    let HZ = null;
    if (c.ride || c.horse) {
      const R = (typeof c.ride === 'object' && c.ride) || c.horse || {}, v = c.path ? Math.hypot(c.path.v[0], c.path.v[1]) : 0, sc = Math.max(1, 1.6 / h), HU = (h / 5.6) * 1.45 * sc;
      const dir = R.dir ?? (c.path && c.path.v[0] < 0 ? -1 : 1), gait = R.gait || (v > 3 ? 'gallop' : v > 0 ? 'walk' : 'stand');
      HZ = Object.assign({ gait, dir, v: v / HU, scale: sc, ones: R.ones ?? v > 0, phase: R.phase || 0, seed: R.seed ?? 0, HU }, R.f ? { f: R.f } : {}, R.colors ? { colors: R.colors } : {});
      if (typeof it.o === 'function') { const f0 = it.o; it.o = (T) => Object.assign({}, f0(T), { horse: HZ }); } else it.o.horse = HZ;
      it.svg = (lst, T, size) => window.ROVER_EXTRA.ride2(lst, T, size); it.box = { w: 15.5 * sc, h: (c.horse ? 10 : 11.6) * sc, foot: 0.8 * sc }; it.boxH = 2.7 * sc;
      it.discs = (c.horse ? [[-0.7, 0, 0.36], [0.7, 0, 0.36]] : [[-0.75, 0, 0.42], [0.75, 0, 0.42], [-1.2, 0, 0.3], [1.25, 0, 0.3]]).map(([dx, dz, r]) => [dx * dir * sc, dz, r * sc]);   // a standing horse: its legs only
      it.halfW = dir > 0 ? [1.4 * sc, 1.5 * sc] : [1.5 * sc, 1.4 * sc];
      it.horse = HZ; if (c.horse) it.aux = true;
    }
    // (round 7b) deer: { dir, alertAt } roverArt's 2D deer alone (an auxiliary item, like a tied horse): who 'deer'
    if (c.deer) { const dir = c.deer.dir ?? -1; it.o = Object.assign({}, o, { deer: Object.assign({ dir }, c.deer) }); it.svg = (lst, T, size) => window.ROVER_EXTRA.deer2(lst, T, size);
      it.box = { w: 9, h: 9, foot: 0.5 }; it.discs = [[-0.45, 0, 0.17], [0.45, 0, 0.17]]; it.halfW = [0.8, 0.8]; it.aux = true; it.deer = c.deer; }
    // (round 9) hen: { dir, col, rate, off, calm } roverArt's own 2D hen (living things stay 2D; the round-8 3D hens are
    // retired), pecking on twos. who: 'hen', h about 0.4 (m, comb to feet). An auxiliary item with a small footprint.
    if (c.hen) { it.o = Object.assign({}, o, { hen: Object.assign({ dir: 1 }, c.hen) }); it.svg = (lst, T, size) => window.ROVER_EXTRA.hen2(lst, T, size);
      it.box = { w: 7, h: 6.6, foot: 0.4 }; it.footR = 0.14; it.halfW = [0.3, 0.3]; it.aux = true; it.hen = c.hen; }
    // (round 9) a figure shot during the shot (o.dieAt) falls sideways: its drawing box is widened so the body lying on the
    // ground is not cut by the card's edge, and its footprint covers the length of the fallen body
    if (o.dieAt) { const dd = o.dieAt.dir || 1; it.box = { w: 15, h: 9, foot: 0.7 }; it.discs = [...(it.discs || []), [dd * 0.7 * h / 1.6, 0, 0.3 * h / 1.6], [dd * 1.3 * h / 1.6, 0, 0.3 * h / 1.6]]; }
    // (round 6) grounding, for sets whose key light is BEHIND the cast (a lamp at the back wall): blob.back (fraction of
    // its depth) sets the contact blob's centre behind the feet so its darkest part meets the soles instead of a pale strip
    // in front of them; world.proxyShift (m at 1.6) moves the shadow-casting body back so the forward-falling cast shadow
    // starts at the feet line, not a hand's width in front of the boots.
    const b = Object.assign({ color: '#2a2240', op: 0.5, w: 0.85, d: 0.5, back: 0 }, world.blob || {}), k = h / 1.6, bBack = b.back * b.d * k, pShift = (world.proxyShift || 0) * k;
    const horsey = c.ride || c.horse;
    if (b.op > 0) { const m = blob(scene, x, -(y + bBack), b.w * k * (horsey ? 2.9 : c.deer ? 1.7 : 1), b.d * k * (horsey ? 1.1 : c.deer ? 0.8 : 1), b.op, b.color, z + 0.006); it.blob = m; }
    // (run round) gait 'run2': the turned run of lib/runner.js. The figure is drawn by runnerSvg; its shadow caster has
    // posed legs and arms (the cast shadow runs with the drawing); the contact blob shrinks and fades on the flight
    // drawings (both feet off the ground) and is full on the drawings with a foot down.
    const run2 = o.gait && o.gait.type === 'run2';
    if (run2) {
      const P = runParams(o.gait), d = P.dir, carry = ['near', 'far'].find((w) => o.holds && o.holds[(w === 'near' ? -d : d) < 0 ? 'L' : 'R']) || null;
      it.svg = (lst, T, size) => runnerSvg(lst, T, size); it.run = P;
      if (c.path) { const want = (P.v * h) / 5.6, got = Math.hypot(c.path.v[0], c.path.v[1]); if (Math.abs(got - want) > 0.002) console.warn(`${c.who}: path speed ${got.toFixed(4)} m/s, the run2 gait needs ${want.toFixed(4)} m/s (step * 24 / cycle * h / 5.6) or the feet slide`); }
      const bs = it.blob ? it.blob.scale.clone() : null, bo = it.blob ? it.blob.material.opacity : 0;
      let rp = null;
      if (world.proxy !== false) { rp = runnerProxy(THREE, h, P, carry, proxyM); rp.group.position.set(...T3(x, y + pShift, z)); rp.group.traverse((m) => { m.layers.set(1); m.castShadow = true; }); scene.add(rp.group); it.proxy = rp.group; }
      it.pose = (T) => { const J = rp ? rp.pose(T) : runJoints(P, Math.floor(T * 12 + 1e-6) / 12, carry); if (!it.blob) return;
        const f = J.flight ? 1 - 0.38 * Math.min(1, Math.max(0, J.bob) / Math.max(0.05, P.up)) : 1;
        it.blob.scale.set(bs.x * f, bs.y * f, 1); it.blob.material.opacity = bo * (0.45 + 0.55 * f); };
      it.pose(0);
    }
    if (run2) { /* its shadow caster is built above */ } else if (world.proxy !== false && HZ) {
      // (round 6) a rider's shadow caster is a horse: body, neck, head, tail, the rider, and four two-segment legs, posed
      // (round 7b) on every frame from the same gait maths as the drawing, so the cast shadow gallops with it
      const hp = horseProxy(HZ, !c.horse); hp.group.position.set(...T3(x, y, z)); hp.group.traverse((m) => { m.layers.set(1); m.castShadow = true; }); scene.add(hp.group);
      it.proxy = hp.group; it.pose = hp.pose; hp.pose(0);
    } else if (world.proxy !== false && c.deer) {
      // the deer's shadow caster: body, neck and head, four legs (its drawing's proportions, u = h / 5.6, k = u * 1.05 / 52 px)
      const u = h / 5.6, q = u * 1.05 / 52, d = c.deer.dir ?? -1, g = new THREE.Group(), bx = (w, hh, dp, px, py) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w * q, hh * q, dp * q), proxyM); m.position.set(px * q * d, py * q, 0); g.add(m); return m; };
      bx(210, 100, 70, -4, 132); for (const lx of [-78, -58, 66, 84]) bx(16, 110, 16, lx, 55); bx(46, 110, 40, 105, 200).rotation.z = -0.5 * d; bx(80, 40, 36, 150, 245);
      g.position.set(...T3(x, y, z)); g.traverse((m) => { m.layers.set(1); m.castShadow = true; }); scene.add(g); it.proxy = g;
    } else if (world.proxy !== false) {
      const pb = new THREE.Mesh(BODY, proxyM), ph = new THREE.Mesh(HEAD, proxyM); pb.scale.set(1, 1, 0.6); ph.position.y = 1.27; ph.scale.set(1, 1, 0.75);
      const pg = new THREE.Group(); pg.add(pb, ph);
      pg.scale.setScalar(k); pg.position.set(...T3(x, y + pShift, z + (it.sitDz || 0))); pg.traverse((m) => { m.layers.set(1); m.castShadow = true; }); scene.add(pg); it.proxy = pg;
    }
    // (minute 2) path: { v: [vx, vy] m/s (Blender ground axes), t0, t1 } moves the character at a constant speed between
    // t0 and t1 (a walk, a run, a ride), on the drawing grid (12 a second) like the acting; the feet follow the ground, the
    // contact blob and the shadow proxy move with it. Use the gait's own speed (roverArt WALK_SPEED_U / RUN_SPEED_U x u) so
    // the feet do not slide.
    // (round 7b) a horse on ones (HZ.ones, a tracked ride) moves on every frame, so its planted hooves stay put on the ground
    if (c.path) { const [vx, vy] = c.path.v, t0 = c.path.t0 ?? 0, t1 = c.path.t1 ?? 1e9, ones = HZ && HZ.ones;
      if (HZ) { // touchdowns in (ta, tb] as ground points (for the sets' dust puffs): the gait's strike list placed along the path
        it.strikes = (ta, tb) => window.ROVER_EXTRA.horseMath.strikes(HZ, ta, tb).map((q) => { const s = Math.max(0, Math.min(q.t, t1) - t0), px = x + vx * s + HZ.dir * q.x * HZ.HU, py = y + vy * s;
          return { hind: q.hind, key: q.key, t: q.t, x: px, y: py, z: world.groundAt ? world.groundAt(px, py) : 0 }; }); }
      it.state = (T) => { const tt = ones ? T : Math.floor(T * 12 + 1e-6) / 12, s = Math.max(0, Math.min(tt, t1) - t0), px = x + vx * s, py = y + vy * s, pz = world.groundAt ? world.groundAt(px, py) : 0, p = T3(px, py, pz);
        if (it.blob) it.blob.position.set(p[0], pz + 0.006, p[2] - bBack); if (it.proxy) it.proxy.position.set(p[0], p[1], p[2] - (c.ride ? 0 : pShift)); if (it.pose) it.pose(T);
        return { pos: p, rot: 0 }; }; }
    else if (it.pose) { const P0 = it.pos.slice(), st0 = it.state; it.state = (T) => { it.pose(T); return st0 ? st0(T) : { pos: P0, rot: 0 }; }; }
    let body = (c.body || []).slice(); if (leans) body.push(...leans);
    if (WK) body.push(...(WK.enter ? [{ t: WK.t1, lean: WK.dir * 2.0 }, { t: WK.t1 + 2 / 12, lean: 0 }] : [{ t: Math.max(1 / 12, WK.t0 - 2 / 12), lean: -WK.dir * 1.5 }, { t: WK.t0, lean: 0 }]));
    if (body.length) addBody(it, Object.assign({}, c, { body, path: WK ? null : c.path }), world, x, y, z);
    // (round 10) pocketLip: { t: [t0, t1], z } a pickpocket's hand goes INTO this figure's pocket: a twin of its card that
    // shows only the prop's class="lipv" group (the welt and the cloth just under it: lib/rover.js KIT_PROPS '...In'
    // props), drawn z metres (0.5) nearer the lens during [t0, t1), so the thief's fingers pass behind the welt. Same
    // position, size and light as the figure (the same tint line), no rim; not a character (no checks, no blob).
    if (c.pocketLip) { const PL = c.pocketLip, src = it, tw = puppets.add({ who: c.who, pos: it.pos.slice(), h, o: {} });
      tw.aux = true; tw.noClip = true; tw.lip = true; tw.zBias = PL.z ?? 0.5; tw.clock = src.clock;
      tw.o = (T) => (typeof src.o === 'function' ? src.o(T) : src.o);
      tw.svg = (lst, T, size) => (src.svg ? src.svg(lst, T, size) : window.ROVER.puppets(lst, T, size)).replace(/(<svg[^>]*>)/, '$1<style>*{visibility:hidden}.lipv,.lipv *{visibility:visible}</style>');
      tw.light = (T) => Object.assign({}, src.light(T), { rimCol: [0, 0, 0] }, PL.debug ? { tintA: [0, 2, 0], tintB: [0, 2, 0] } : {});   // debug: the twin drawn green
      tw.state = (T) => ({ pos: src.pos, rot: src.rot, pivot: src.pivot, box: src.box, hidden: !!src.hidden || T < PL.t[0] - 1e-6 || T >= PL.t[1] - 1e-6 }); }
  }
  return out;
}

// (round 8) whole-body acting, kit-side, on the drawing grid (12 a second) like roverArt's arms:
//   c.body = [{ t, lean }]          the whole figure leans from the feet to `lean` degrees (> 0 = toward screen right; in
//                                   toward a partner, back in surprise); values carry forward. One anticipation drawing
//                                   the other way before the key, an in-between, a 15 % overshoot, then the hold.
//            [{ t, step: [dx, dy], n, amp }]  a step of dx, dy metres (ground axes) over n drawings (default 3), eased, with
//                                   roverArt's stride legs for those drawings so the feet move; the blob and shadow follow.
//            [{ t, hop }]           a small hop (metres) over four drawings (a startle, a laugh, a cheer).
// Nothing periodic: every move is a key the narration motivates.
function addBody(it, c, world, x, y, z) {
  const keys = c.body.slice().sort((a, b) => a.t - b.t), D = (T) => Math.floor(T * 12 + 1e-6), st0 = it.state, P0 = it.pos.slice();
  const bp = it.blob ? it.blob.position.clone() : null, pp = it.proxy ? it.proxy.position.clone() : null, moving = !!c.path;
  const leans = keys.filter((k) => k.lean != null), steps = keys.filter((k) => k.step), hops = keys.filter((k) => k.hop);
  const leanAt = (n) => {
    let cur = 0, prev = 0, kn = -99, next = null;
    for (const k of leans) { if (D(k.t) <= n) { prev = cur; cur = k.lean; kn = D(k.t); } else { next = k; break; } }
    const age = n - kn;
    if (age === 0) return prev + (cur - prev) * 0.6;
    if (age === 1) return cur + (cur - prev) * 0.15;
    if (next && D(next.t) - n === 1) return cur - (next.lean - cur) * 0.12;
    return cur;
  };
  const ease = (f) => f * f * (3 - 2 * f);
  const stepOff = (n) => { let ox = 0, oy = 0; for (const k of steps) { const k0 = D(k.t), nn = k.n || 3; if (n < k0) continue; const f = ease(Math.min(1, (n - k0 + 1) / nn)); ox += k.step[0] * f; oy += k.step[1] * f; } return [ox, oy]; };
  const hopAt = (n) => { let h = 0; for (const k of hops) { const a = n - D(k.t); if (a >= 0 && a < 4) h += k.hop * [0.6, 1, 0.5, -0.08][a]; } return h; };
  if (steps.length) { const o0 = it.o; it.o = (T) => { const base = typeof o0 === 'function' ? o0(T) : o0, n = D(T), k = steps.find((s) => n >= D(s.t) && n < D(s.t) + (s.n || 3));
    return k ? Object.assign({}, base, { gait: { type: 'stride', dir: Math.sign(k.step[0]) || 1, amp: k.amp ?? 0.7 } }) : base; }; }
  it.state = (T) => {
    const s = st0 ? st0(T) : { pos: P0, rot: 0 }, n = D(T), [ox, oy] = stepOff(n), lift = hopAt(n), lean = leanAt(n);
    const dz = (ox || oy) && world.groundAt ? world.groundAt(x + ox, y + oy) - z : 0;
    if (!moving && (ox || oy)) { if (bp) it.blob.position.set(bp.x + ox, bp.y + dz, bp.z - oy); if (pp) it.proxy.position.set(pp.x + ox, pp.y + dz, pp.z - oy); }
    if (bp && hops.length && !moving) { const k = Math.max(0.55, 1 - lift * 2.2); it.blob.material.opacity = (it.blobOp ??= it.blob.material.opacity) * k; }
    // (skill test patch) a body lean far past acting range (a fall written as { lean: +-88 }) turns the card about the feet,
    // which left half of the lying body below the feet line, hidden by the floor: lift the card by half a body width
    // (1.3 u), eased in with sin^2 so acting leans of a few degrees are unchanged (under 1 mm at 3 degrees)
    const lie = Math.sin((lean * Math.PI) / 180) ** 2 * 1.3 * ((c.h ?? 1.6) / 5.6);
    return { pos: [s.pos[0] + ox, s.pos[1] + lift + dz + lie, s.pos[2] - oy], rot: (s.rot || 0) + lean, pivot: s.pivot || [0, 0], hidden: s.hidden };
  };
}

// (round 7b) A seated figure, kit-side (roverArt is not edited). Round 6's sitters did not read as sitting: the
// seat was a real 0.4 m chair, higher than the cartoon's hip (its legs are 1.3 u, u = h / 5.6), so a sitter's hips were
// ABOVE a standing neighbour's, and the thighs were thin slabs with no knee. Now:
//  - the seat is sized for the cartoon (lib/seats.js: seat top 0.6-0.8 u, about a shin's height), so the hips sit 0.3-0.5 u
//    lower than a standing figure's and the seat, its front edge and the chair's back posts show on both sides of the body;
//  - the torso card is roverArt's own `seated` figure (no legs), its hip line (the torso's lower edge, 1.1 u up) on the seat
//    top, a little back toward the chair's back; arms 'lap' (kit pose) lay the hands on the thighs at the hip crease;
//  - a lap card in front of the seat's front edge draws the lower body in roverArt's language: two knees seen end-on (the
//    thighs coming at the camera: a front face, rounded, and a lighter top face running back to the hip crease), the shins
//    hanging straight down from them, boots flat on the floor (roverArt's boot shape). The top face is measured from the
//    camera on every frame (the hip crease at the torso's depth vs the knee at the lap card's), so it always meets the torso
//    with no gap whatever the eye height; c.sit.kick = [[t0, t1]] swings the shins on twos (a tied man struggling);
//  - contact shadows: a soft dark patch on the seat round the hips, one on the floor under the boots (the chair casts its own).
// c.sit = { on: name of a seat the set lists in world.seats, or seat / front / knee (m) directly; kick; back; th (u) }.
const hexMul = (hex, k) => { const n = parseInt(String(hex).replace('#', ''), 16), f = (v) => Math.max(0, Math.min(255, Math.round(v * k)));
  return '#' + ((1 << 24) | (f((n >> 16) & 255) << 16) | (f((n >> 8) & 255) << 8) | f(n & 255)).toString(16).slice(1); };
const BOOT = (sd) => (sd < 0 ? 'M -1.08,0 Q -1.08,-0.52 -0.56,-0.52 Q -0.04,-0.52 -0.04,0 Z' : 'M 0.04,0 Q 0.04,-0.52 0.56,-0.52 Q 1.08,-0.52 1.08,0 Z');   // roverArt legSvg's boots
function lapSvg(list, t, size, L, P) {
  const tt = Math.floor((t || 0) * 12 + 1e-6) / 12, f = (v) => Math.round(v * 1000) / 1000;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size.w} ${size.h}" width="${size.w}" height="${size.h}" style="display:block">` +
    `<defs><filter id="lapSoft" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="0.06"/></filter></defs>` + list.map((c) => {
    const o = c.o || {}, kw = (o.kick || []).find((w) => tt >= w[0] && tt < w[1]); let lift = [0, 0];
    if (kw) { const n = Math.floor((tt - kw[0]) * 12 + 1e-6) % 4; lift = [[0.3, 0], [0.12, 0], [0, 0.3], [0, 0.12]][n]; }
    // the top face is drawn at least 0.34 u deep (a cartoon's foreshortening: the measured depth alone is a sliver at eye level)
    const K = P.K, th = P.th, band = Math.max(0.34, Math.min(0.7, (P.band ? P.band() : 0.24) + 0.06)), pants = L.pants || '#3a3438', boots = L.boots || '#2a2028';
    const y0 = -(K + th), y1 = y0 - band;
    // a small soft contact shadow on the belly just above the thighs (they hide its lower edge)
    let g = `<ellipse cx="0" cy="${f(y1 + 0.02)}" rx="1.05" ry="0.11" fill="#000" opacity="0.22" filter="url(#lapSoft)"/>`;
    for (const sd of [-1, 1]) {
      const cx = sd * 0.57, lf = lift[sd < 0 ? 0 : 1], by = -lf * 0.5, bs = 1 + lf * 0.16;
      // shin: a clear length hanging straight down from under the knee to the boot, in the trouser colour; a kick swings it
      // at the camera (shorter, the boot higher and nearer). The boot is roverArt's, seen toe-on (lower).
      g += `<rect x="${f(cx - 0.33)}" y="${f(-K + 0.04)}" width="0.66" height="${f(K - 0.3 + by)}" fill="${pants}"/>`;
      g += `<g transform="translate(${f(cx)},${f(by)}) scale(${f(bs)},${f(bs * 0.66)}) translate(${f(-cx)},0)"><path d="${BOOT(sd)}" fill="${boots}"/></g>`;
      // the thigh, one clean rounded shape in the trouser colour: its end (the knee) toward the camera and, one flat tone
      // lighter, its top running back to the hip
      g += `<path d="M ${f(cx - 0.49)},${f(-K + 0.02)} L ${f(cx - 0.49)},${f(y1 + 0.16)} Q ${f(cx - 0.49)},${f(y1)} ${f(cx - 0.3)},${f(y1)} L ${f(cx + 0.3)},${f(y1)} Q ${f(cx + 0.49)},${f(y1)} ${f(cx + 0.49)},${f(y1 + 0.16)} L ${f(cx + 0.49)},${f(-K + 0.02)} Q ${f(cx + 0.49)},${f(-K + 0.12)} ${f(cx + 0.36)},${f(-K + 0.12)} L ${f(cx - 0.36)},${f(-K + 0.12)} Q ${f(cx - 0.49)},${f(-K + 0.12)} ${f(cx - 0.49)},${f(-K + 0.02)} Z" fill="${pants}"/>`;
      g += `<path d="M ${f(cx - 0.49)},${f(y0 + 0.04)} L ${f(cx - 0.49)},${f(y1 + 0.16)} Q ${f(cx - 0.49)},${f(y1)} ${f(cx - 0.3)},${f(y1)} L ${f(cx + 0.3)},${f(y1)} Q ${f(cx + 0.49)},${f(y1)} ${f(cx + 0.49)},${f(y1 + 0.16)} L ${f(cx + 0.49)},${f(y0 + 0.04)} Q ${f(cx)},${f(y0 - 0.04)} ${f(cx - 0.49)},${f(y0 + 0.04)} Z" fill="${hexMul(pants, 1.12)}"/>`;
      // a hand resting on the knee (arms 'lap'): roverArt's flat mitt, skin colour
      if (P.hands(tt)[sd > 0 ? 'L' : 'R']) { const hx = sd * 0.64, hy = y0 - band * 0.3, hc = L.hand || '#e0ae8a';
        g += `<path d="M ${f(hx - 0.27)},${f(hy + 0.04)} Q ${f(hx - 0.28)},${f(hy - 0.19)} ${f(hx)},${f(hy - 0.2)} Q ${f(hx + 0.28)},${f(hy - 0.19)} ${f(hx + 0.27)},${f(hy + 0.04)} Q ${f(hx)},${f(hy + 0.14)} ${f(hx - 0.27)},${f(hy + 0.04)} Z" fill="${hc}"/>`;
        g += `<ellipse cx="${f(hx - sd * 0.25)}" cy="${f(hy - 0.03)}" rx="0.08" ry="0.13" fill="${hc}"/>`; }
    }
    return `<g transform="translate(${f(c.x)},${f(c.y)}) scale(${f(c.u)})">${g}</g>`;
  }).join('') + `</svg>`;
}
function sitDown({ scene, puppets, cam }, world, c, it, o, x, y, z, h) {
  const u = h / 5.6, S = Object.assign({}, (c.sit.on && world.seats && world.seats[c.sit.on]) || {}, c.sit);
  const seat = S.seat ?? 0.78 * u, front = S.front ?? 0.22, knee = S.knee ?? seat, th = (S.th ?? 0.32) * u, back = S.back ?? 0.05;
  const dz = seat - 1.1 * u; o.seated = true; it.pos = T3(x, y + back, z + dz); it.sitDz = dz; if (S.on) it.touch = [S.on];
  // (round 8) noLap: the sitter is behind a table, desk or counter whose edge hides the lower body: no lap card, no boots,
  // the hands rest on the table top (arms 'table') unless the shot acts them
  if (S.noLap) { if (!o.arms && !o.act) o.arms = { L: 'table', R: 'table' };
    const b = Object.assign({ color: '#2a2240', op: 0.5 }, world.blob || {}); if (b.op > 0) it.seatBlob = blob(scene, x, -(y + back * 0.5), 2.5 * u, 1.1 * u, Math.min(0.75, b.op * 1.25), b.color, z + seat + 0.004);
    return; }
  // (round 8) the default seated hands are clasped on the belly ('clasp'), not laid on the knees ('lap' still exists): the
  // owner found the hands-on-knees pose squat and hard to read
  if (!o.arms && !o.act) o.arms = { L: 'clasp', R: 'clasp' };
  const L = (window.ROVER_EXTRA.look && window.ROVER_EXTRA.look(c.who)) || { pants: '#3a3438', boots: '#2a2028' };
  const ly = y - front - 0.03, IH = puppets.pipe.IH;
  // the top face's height on screen: from the knee's top at the lap card to the hip crease (the thigh's top at the torso's
  // depth), in puppet units at the lap card
  const hipP = new THREE.Vector3(...T3(x, y + back, z + seat + th)), kneeP = new THREE.Vector3(...T3(x, ly, z + knee + th)), footP = new THREE.Vector3(...T3(x, ly, z));
  const band = () => { const a = hipP.clone().project(cam), b = kneeP.clone().project(cam), f = footP.clone().project(cam), H = (b.y - f.y) * IH / 2;
    return H > 0 ? ((a.y - b.y) / (b.y - f.y)) * ((knee + th) / u) : 0.24; };
  // which hands rest on the knees at time t (the character's L is on the right of the picture): the arms the torso is
  // drawn with, its act keys applied in order
  const armsLap = (t) => { const o0 = typeof it.o === 'function' ? it.o(t) : it.o, A = Object.assign({}, o0.arms || {});
    for (const k of o0.act || []) if (k.t <= t + 1e-6) { if (k.L) A.L = k.L; if (k.R) A.R = k.R; }
    return { L: A.L === 'lap', R: A.R === 'lap' }; };
  const P = { K: knee / u, th: th / u, band, hands: armsLap };
  // the lap card is lit exactly like the torso (the same tint), but takes no rim: its edges lie inside the figure's
  // silhouette (knees over the belly, shins between the boots), where a rim would read as a pale outline
  // the side-to-side tint runs across a card's width: the lap card (3 u) takes the torso card's (10 u) tints at its own
  // quarter points, so the legs get exactly the torso's colour at the same place in the picture
  const lapLight = () => { const W0 = world.light ? world.light(x, y, cam, h) : {}, A = W0.tintA, B = W0.tintB, out = Object.assign({}, W0, { rimCol: [0, 0, 0], rimW: 0 });
    if (A && B && !W0.tintDir) { const mixT = (k) => A.map((v, i) => v + (B[i] - v) * k); out.tintA = mixT(0.282); out.tintB = mixT(0.718); }
    if (W0.tintDir) out.tintAtU = 3.0;   // (round 10) the lap card stands on the floor: the sitter's chest is about 3 u above it
    return out; };
  const lg = puppets.add({ who: c.who, pos: T3(x, ly, z), h, o: { kick: S.kick || [] }, light: () => lapLight(), svg: (lst, T, size) => lapSvg(lst, T, size, L, P) });
  lg.aux = true; lg.noClip = true; lg.box = { w: 3.0, h: 3.0, foot: 0.4 };
  // contact shadows: on the seat round the hips, and on the floor under the boots
  const b = Object.assign({ color: '#2a2240', op: 0.5 }, world.blob || {});
  if (b.op > 0) { it.seatBlob = blob(scene, x, -(y + back * 0.5), 2.5 * u, 1.1 * u, Math.min(0.75, b.op * 1.25), b.color, z + seat + 0.004);
    it.footBlob = blob(scene, x, -(ly + 0.02), 2.6 * u, 0.7 * u, Math.min(0.7, b.op * 1.15), b.color, z + 0.005); }
}

// (round 6) the rider's shadow caster, in horse units (roverArt draws the horse 1.45 x the rider's puppet unit) laid out as
// roverArt's horse(): x along the body (+x = head), z up; legs from the hips at x 1.62 (front) and -1.5 (hind), 2.05 units up,
// upper and lower segment 0.95 each plus the hoof. (round 7b) Posed from lib/horse2d.js's HORSE_MATH (the drawing's own
// leg angles, body rise and pitch, neck turn) on the drawing's clock; mirrored for a horse facing left; no rider boxes for a
// horse alone.
function horseProxy(HZ, rider) {
  const U = HZ.HU, R = Math.PI / 180, g = new THREE.Group(), body = new THREE.Group(), neck = new THREE.Group(); g.add(body); g.scale.x = HZ.dir;
  const box = (cx, cz, sx, sy, sz, rotDeg, parent) => { const m = new THREE.Mesh(new THREE.BoxGeometry(sx * U, sz * U, sy * U), proxyM); m.position.set(cx * U, cz * U, 0); m.rotation.z = rotDeg * R; parent.add(m); return m; };
  body.position.set(0, 2.7 * U, 0); neck.position.set(1.75 * U, (3.1 - 2.7) * U, 0); body.add(neck);   // pivots as the drawing's: the body about (0, 2.7), the neck about its base
  const B = (cx, cz, sx, sy, sz, r = 0) => box(cx, cz - 2.7, sx, sy, sz, r, body), N = (cx, cz, sx, sy, sz, r = 0) => box(cx - 1.75, cz - 3.1, sx, sy, sz, r, neck);
  B(0.05, 2.85, 4.6, 1.35, 1.8);                 // barrel
  N(1.85, 4.15, 0.95, 0.75, 1.9, -38);           // neck
  N(3.35, 4.45, 2.0, 0.6, 0.85, -32);            // head
  B(-3.1, 3.4, 2.0, 0.25, 0.4, 6);               // tail, streaming back
  if (rider) { B(-0.1, 4.6, 1.45, 0.75, 1.48); B(-0.1, 6.25, 1.35, 0.9, 1.55); }   // the rider's body and head + hat
  const legs = [];
  for (const [key, near] of [['nf', 1], ['nh', 1], ['ff', 0], ['fh', 0]]) {
    const hip = new THREE.Group(); g.add(hip);
    const up = new THREE.Mesh(new THREE.BoxGeometry(0.42 * U, 0.95 * U, 0.3 * U), proxyM); up.position.y = -0.475 * U; hip.add(up);
    const knee = new THREE.Group(); knee.position.y = -0.95 * U; hip.add(knee);
    const lo = new THREE.Mesh(new THREE.BoxGeometry(0.26 * U, 1.15 * U, 0.22 * U), proxyM); lo.position.y = -0.575 * U; knee.add(lo);
    legs.push({ hip, knee, key, near });
  }
  const pose = (T) => {
    const HM = window.ROVER_EXTRA.horseMath, Q = HM.pose(HZ, T);
    body.rotation.z = -Q.pitch * R; body.position.y = (2.7 - Q.bob) * U; neck.rotation.z = -Q.neck * R;
    for (const l of legs) { const hp = Q.stand ? [HM.LEGS[l.key].hx, -2.05] : HM.bodyPt(Q.bob, Q.pitch, [HM.LEGS[l.key].hx, -2.05]), [a, b] = Q.legs[l.key].ang;
      l.hip.position.set(hp[0] * U, -hp[1] * U, (l.near ? 0.38 : -0.38) * U); l.hip.rotation.z = a * R; l.knee.rotation.z = (b - a) * R; }
  };
  return { group: g, pose };
}
