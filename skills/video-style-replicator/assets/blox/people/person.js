// person.js - ONE body made from numbers. Nothing in here is a character: measure the people of your film and give the numbers.
//   S.actor('person', place, state, { ry, id, opts: { size, tall, round, skin, face, skull, hair, cap, glasses, wear, wet, low } })
// Better, for everybody who is seen twice: a file people/mara.js in your film folder, so that a shot only says S.actor('mara', ...):
//   import { person } from '@blox/people/person.js';
//   export const things = { mara: (G, o) => person(G, { ...o, size: { torW: .5 }, skin: '#..', hair: { style: 'part', color: '#..' }, wear: { top: { color: '#..' } } }) };
import * as THREE from 'three';
import { Body, block, stitches } from './rig.js';
import * as W from './wear.js';
import * as C from './coat.js';
import * as Poses from './poses.js';
if (typeof window !== 'undefined') window.ACT = { keys: Poses.keys, go: Poses.go, soft: Poses.soft, ARMS: Poses.ARMS };          // for the shots: state notes at the end of poses.js
const { min, max, abs } = Math;
// metres; head = its scale (1 = .30 wide, .295 high). A body in blocks: head : trunk : legs is what a style lives from, so measure these first
export const SIZE = { legH: .70, legW: .27, legD: .25, footH: .09, footL: .34, torW: .56, torH: .64, torD: .30, armW: .22, armD: .235, armL: .66, head: 1.2 };
const LEN = new Set(['legH', 'legW', 'legD', 'footH', 'footL', 'torW', 'torH', 'torD', 'armW', 'armD', 'armL', 'head', 'knee', 'elbow', 'neck', 'neckZ', 'skirt']);
const CLOTH = { cotton: W.cotton, wool: W.wool, denim: W.denim, canvas: W.canvas, leather: W.leather, knit: C.knit, plain: o => ({ rough: .8, ...o }) };
// 'wool' | { kind: 'wool', size, bump, rough, sheen, worn: 0..1 }
const cloth = (c = 'cotton') => { const { kind = 'cotton', worn = .5, ...o } = typeof c === 'string' ? { kind: c } : c, f = CLOTH[kind]; if (!f) throw new Error(`no cloth "${kind}" (${Object.keys(CLOTH).join(' ')})`); const q = f(o); return worn && !q.frag ? W.worn(q, worn * 2) : q; };
// a belly (y = its height 0..1 of the trunk, w = how wide it spreads): moves the trunk and everything sewn on it
export const belly = (S, k, y = .3, w = .38) => p => { const f = Math.exp(-(((p.y / S.torH - y) / w) ** 2)) * k, e = 1 + f; p.z *= p.z > 0 ? e : 1 + f * .35; p.x *= 1 + f * .22; };

// the clothes: what is missing in `wear` gets these neutral greys; false = without
export const WEAR = {
  top: { color: '#8d9096', cloth: 'cotton', sleeve: 1, hem: .04, collar: 'round', inner: '#c9c8c4', buttons: 0, pockets: 0, thread: null, fold: .0045, open: null },
  legs: { color: '#5d6068', cloth: 'denim', long: 1, fold: .005, thread: null, stripe: null }, shoes: { color: '#4a4642', sole: '#232120', lace: '#8f8a80', boots: 0 }, belt: null,
};
export function dress(B, skin, wear = {}, rr = .032) {
  const S = B.S, H = S.torH, w = S.torW, d = S.torD, Z = d / 2, L = B.L.L, T = B.lL.L, R = (a, b) => min(rr, a / 2 - .004, b / 2 - .004), t = wear.top === false ? null : { ...WEAR.top, ...wear.top }, l = wear.legs === false ? null : { ...WEAR.legs, ...wear.legs }, sh = wear.shoes === false ? null : { ...WEAR.shoes, ...wear.shoes }, seed = wear.seed ?? 3, u = min(1.35, w / .5), rt = R(w, d);
  if (t) {
    const m = cloth(t.cloth); W.trunk(B, t.color, m, { hem: t.hem, seed, amp: t.fold, r: rt }); B.put('torso', W.band(w, .022, d, .005, -t.hem - .002, { r: rt }), t.color, m); if (t.thread) W.round(B, 'torso', w + .0075, d + .0075, -t.hem + .024, rt + .005, t.thread, {});
    if (t.open) C.front(B, { color: t.color, cloth: m, hem: t.hem, er: rt, thread: t.thread, ...t.open });                                                                  // open: { shirt, tie, dep, wide, double } = a jacket
    else if (t.collar === 'round') { const g = new THREE.TorusGeometry(S.head * .092, .013, 10, 40); g.rotateX(Math.PI / 2); g.translate(0, .002, 0); B.put('chest', g, t.color, m); }
    else if (t.collar === 'shirt') {
      B.put('torso', W.at(W.slab(C.flip([[-.064 * u, H - .006], [.064 * u, H - .006], [.05 * u, H - .045], [0, H - .11 * u], [-.05 * u, H - .045]], 1), .006, { r: .004 }), 0, 0, Z - .001), t.inner, W.cotton());
      for (const s of [1, -1]) B.put('torso', W.at(W.slab(C.flip([[.01, -.112 * u], [.07 * u, -.002], [.104 * u, .005], [.114 * u, -.05 * u], [.066 * u, -.086 * u]], s), .01, { r: .008, bevel: .0035 }), 0, H + .002, Z + .002), t.color, m);
      B.put('chest', block(.23 * u, .03, .05, .012, { y0: 0, n: [8, 2, 3], at: [0, -.004, -.088 * S.head / 1.2], shape: p => { p.z += p.x * p.x * 3; } }), t.color, m);
    }
    if (t.buttons && !t.open) { const n = H - .1 * u; B.put('torso', W.at(W.slab(W.rect(.038, n + t.hem, (n - t.hem) / 2), .0055, { r: .003 }), 0, 0, Z + .001), t.color, m); W.buttons(B, Array.from({ length: t.buttons }, (_, i) => [0, .012 + i * (n - .045) / max(1, t.buttons - 1)]), Z + .0062, t.button || '#d8d4c8'); }
    for (let i = 0; i < t.pockets; i++) W.pocket(B, (i ? -1 : 1) * w * .27, H * .52, w * .24, H * .2, Z + .0005, t.color, m, t.thread, {});
    if (t.text) W.print(B, t.text, 0, H * (t.textAt ?? .6), w * .56, t.textH || .1, Z + .0075, { back: !!t.textBack, ink: t.textColor || '#efeee9' });
    // sleeve: 0 = none, .4 = short, 1 = to the wrist
    const to = max(.07, L * .95 * t.sleeve), ra = R(S.armW, S.armD); if (t.sleeve > 0) { W.sleeve(B, t.color, m, { to, seed: seed + 4, amp: t.fold, r: ra }); if (t.sleeve > .9) B.both('arm', () => W.band(S.armW - .002, .045, S.armD - .002, .006, -to - .008, { r: ra - .003, ny: 3 }), t.color, m); }
    W.hands(B, skin, { from: t.sleeve > 0 ? to - .05 : -S.armD * .3, r: max(.034, ra), ...(wear.gloves ? { glove: W.leather() } : {}) }) ;
  } else { W.trunk(B, skin, { skin: 1 }, { hem: 0, amp: .001, r: rt }); W.hands(B, skin, { from: -S.armD * .3, r: max(.034, R(S.armW, S.armD)) }); }
  const rl = R(w / 2, S.legD); if (l) { const m = W.dusty(cloth({ worn: 0, ...(typeof l.cloth === 'string' ? { kind: l.cloth } : l.cloth) }), T), to = max(.1, (T - .012) * l.long); W.legs(B, l.color, m, { to, seed: seed + 8, amp: l.fold, r: rl }); B.both('leg', () => W.band(w / 2 - .004, .03, S.legD, .004, -to, { r: rl }), l.color, m); if (l.stripe) C.seams(B, l.color, { stripe: l.stripe, end: to }); }
  if (!l || l.long < .93) W.legs(B, skin, { skin: 1 }, { to: T - .004, amp: .001, grow: -.018, r: rl });
  if (wear.belt) C.belt(B, wear.belt.color || '#3b332c', { y: .02, ...wear.belt, grow: .012, r: rt });
  if (sh) sh.boots ? C.boots(B, sh.color, T * (1 - sh.boots), { sole: sh.sole }) : W.shoes(B, sh.color, sh.sole, { lace: sh.lace }); else W.shoes(B, skin, skin, { lace: null, cloth: { skin: 1 } });
  if (wear.more) wear.more(B, { W, C, skin });          // your own pieces: only from a people/NAME.js of the film (functions do not travel in a shot's opts)
}

export function person(G, o = {}) {
  const S = { ...SIZE, ...(o.size || {}) }, k = o.tall ?? 1; for (const q in S) if (LEN.has(q) && typeof S[q] === 'number') S[q] *= k; if (S.belly) S.fit = belly(S, S.belly, S.bellyY, S.bellyW); if (S.flare === undefined) S.flare = [.09 * k, .045 * k, .017 * k];
  const B = new Body(G, S, o.name || 'person', o.low, o.wet), h = B.addHead(o), skin = h.skin; if (o.id) B.seed = [...String(o.id)].reduce((s, c) => s * 3.1 + c.charCodeAt(0), 7) % 97;
  dress(B, skin, o.wear, (o.round ?? .032) * k); W.neck(B, skin); B.sew();
  return { group: B.group, body: B, pose: (st, stage, a) => B.pose(st, stage, a), points: () => B.points(), hands: { L: B.gripL, R: B.gripR }, head: h, sizes: S };
}
export const things = { person };
export { block, stitches, W, C };
