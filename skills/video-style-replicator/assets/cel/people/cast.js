/* cast.js (cast) - people as actors. S.actor('NAME', [x,0,z], { t, ex:'dry', pose:'stand', o:{}, look:[x,y], head:{yaw,pitch,roll}, say:{words,t} }, { ry, opts:{} })
   A film adds its own people:   import { person } from '@cel/people/cast.js';   export const things = { NAME: person('NAME', { size:{}, face:{}, hair:{}, wear:{}, extra:{}, hand:{}, hold:{} }) };
   opts: any part of the person can be changed for a shot: {size:{}, face:{}, hair:{}, wear:{}, extra:{}, hold:{R:'phone', L:['cup',{col}]}, q:1 | .5} */
import * as THREE from 'three';
import { makePerson, faceState, deep } from './c_person.js';
import { CAST } from './c_cast.js';
import { EX } from './c_head.js';
import { act, POSES, SIZE, poseOf, base, arm, F0, mixP, pole } from './c_pose.js';
import { makeProp } from './c_props.js';
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
for (const n in CAST) SIZE[n] = CAST[n].size.H;
const PART = ['size', 'face', 'hair', 'wear', 'extra', 'hand', 'hold'];
export function specOf(name, o = {}) { const s = typeof name === 'object' ? name : CAST[name]; if (!s) throw new Error('nobody called ' + name + ': ' + Object.keys(CAST).join(' ')); const c = {}; for (const k of PART) if (o[k]) c[k] = o[k]; return deep(s, c); }
let SEED = 0;
function somebody(G, name, o = {}) {
  const spec = specOf(name, o), { hold, ...look } = spec, A = makePerson(G, look, { q: o.q || 1 }), seed = o.seed ?? ++SEED; if (hold) A.hold(hold);
  return { group: A.group, bones: A.bones, person: A, lineScale: clamp(A.X0 || A.hd * .74 / .30, .5, 1.1), points: () => A.points(),
    pose(st) {
      const t = st.t ?? 0; let P = st.P || poseOf(st.pose, st.o, t); const h = st.head, add = h ? (Array.isArray(h) ? { yaw: h[0], pitch: h[1], roll: h[2] || 0 } : { yaw: 0, pitch: 0, roll: 0, ...h }) : null;
      if (add || st.arm || st.lean || st.root) { P = { ...P, head: { ...P.head }, spine: { ...P.spine }, root: { ...P.root } }; if (add) P.head = { yaw: P.head.yaw + add.yaw, pitch: P.head.pitch + add.pitch, roll: P.head.roll + add.roll }; if (st.arm) for (const s in st.arm) if (st.arm[s]) P[s] = [arm(st.arm[s].p || [0, 0, 1], st.arm[s])]; if (st.lean) for (const n in st.lean) P.spine[n] += st.lean[n]; if (st.root) Object.assign(P.root, st.root); }
      if (st.hands) for (const s in st.hands) P = { ...P, [s]: P[s].map(a => ({ ...a, hand: st.hands[s] })) };
      for (const s of ['L', 'R']) if (P[s].some(a => a.on === 'hip')) { const d = A.d, w = (d.B.hip[0] * .5 + d.B.waist[0] * .5 - d.shoulder) / (d.arm + d.fore); P = { ...P, [s]: P[s].map(a => a.on === 'hip' ? { ...a, p: [w, a.p[1], a.p[2]] } : a) }; }
      A.set({ P, ...faceState(st, seed) }); A.things({ ...st, P });
    } };
}
const who = n => (G, o) => somebody(G, n, o);
/** a person of the film: its description becomes an actor, and its height is known to act() */
export const person = (name, spec) => { CAST[name] = spec; SIZE[name] = (spec.size || {}).H || 1.7; return who(name); };
export const things = {
  ...Object.fromEntries(Object.keys(CAST).map(n => [n, who(n)])),
  /** anybody: opts.who = a name of c_cast.js, or opts.spec = a whole description */
  cast: (G, o = {}) => somebody(G, o.spec || o.who || 'plain', o),
  /** a thing by itself: opts.kind fork toast phone cable case umbrella scissors cup pack wire; state = its numbers (toast, bite, lit, open, a, b, sag) */
  prop: (G, o = {}) => { const p = makeProp(G, o.kind || 'fork', o); return { group: p.group, pose(st) { p.set(st); }, points: () => ({}) }; },
};
if (typeof window !== 'undefined') window.CAST = { act, POSES, EX, base, arm, F0, mixP, pole, poseOf, SIZE, get names() { return Object.keys(CAST); }, spec: specOf };
