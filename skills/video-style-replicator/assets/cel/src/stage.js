// stage.js - one shot at one moment: S.actor / S.part / S.mesh / S.over, shots, cuts, window.draw(t).
import * as THREE from 'three';
import { Lens, W, H } from './lens.js';
import { G, World, DAY, deep, prepare } from './world.js';
import { U } from './mats.js';
import { CAM, soft } from './cam.js';
const T = window.TOON, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, FPS = (T.look && T.look.fps) || 30, FARZ = 4000;
export const SETS = {}, THINGS = {};
// a module may bring a set (name + build), things ({name: fn}) or people (name|names + make)
export function add(m) { if (m.build && m.name) SETS[m.name] = m; if (m.things) for (const k in m.things) THINGS[k] = m.things[k]; if (m.make) for (const n of [].concat(m.names || m.name)) THINGS[n] = (g, o) => m.make(g, { name: n, ...o }); }

// ---------- people and things: made once per name + id + opts, posed for every sub-picture
const CAST = new Map(), dummy = () => { const group = new THREE.Group(), c = G.fig('#c9c2d8'), d = G.flat('#1b1030'); group.add(G.mesh(new THREE.CapsuleGeometry(.2, .75, 8, 20), c, [0, .6, 0]), G.mesh(new THREE.SphereGeometry(.23, 24, 18), c, [0, 1.42, 0]), G.mesh(new THREE.SphereGeometry(.035, 10, 8), d, [.08, 1.45, .215]), G.mesh(new THREE.SphereGeometry(.035, 10, 8), d, [-.08, 1.45, .215])); return { group, points: () => ({ head: [0, 1.42, 0] }) }; };
const HEADS = { ma: .68, ba: .82, villager: .72, crowd: .72, goat: .72 };            // a thing may bring its own number: return { group, lineScale }
class Thing {
  constructor(name, opts) { const f = THINGS[name]; this.missing = !f; if (!f) { T.notes = T.notes || []; const x = `"${name}" is not there yet (a grey dummy stands for it)`; if (!T.notes.includes(x)) T.notes.push(x); } const A = this.A = (f || dummy)(G, opts || {}), root = this.root = A.group || A.root; if (!root) throw new Error(`thing "${name}": build must return { group }`); this.name = name; this.node = new THREE.Group(); this.node.add(root); this.bones = A.bones || {}; this.node.userData.few = /^(crowd|villager)$/.test(name); prepare(this.node, A.lineScale ?? HEADS[name] ?? 1); }
  points() { return this.A.points ? this.A.points() : {}; }
  // a point of the figure in the room: at('head') or at([x,y,z]) in figure space
  at(p) { const q = typeof p === 'string' ? this.points()[p] : p; if (!q) throw new Error(`${this.name} has no point "${p}" (${Object.keys(this.points()).join(' ')})`); this.root.updateWorldMatrix(true, false); const v = Array.isArray(q) ? new THREE.Vector3(...q) : q.clone(); return this.root.localToWorld(v).toArray(); }
}
class Stage {
  constructor(world, shot, look) { this.world = world; this.shot = shot; this.look = look; this.cams = world.cams; this.tops = []; this.seen = []; }
  aim(k) { this.cam = k; const c = this.c3 || (this.c3 = new THREE.PerspectiveCamera(k.fov, W / H, .05, FARZ)); place(c, k); this.right = new THREE.Vector3(); this.up = new THREE.Vector3(); this.back = new THREE.Vector3(); c.matrixWorld.extractBasis(this.right, this.up, this.back); this.f = H / 2 / Math.tan(k.fov * Math.PI / 360); return this; }
  at(p) { if (p && p.isVector3) p = p.toArray(); const v = new THREE.Vector3(...p), d = v.sub(this.c3.position), z = -d.dot(this.back); return { X: W / 2 + d.dot(this.right) / z * this.f, Y: H / 2 - d.dot(this.up) / z * this.f, d: z, px: this.f / z }; }
  place(n) { const p = this.world.places[n]; if (!p) throw new Error(`place "${n}" is not in the set (${Object.keys(this.world.places).join(' ')})`); return [...p]; }
  part(n) { const p = this.world.parts[n]; if (!p) throw new Error(`part "${n}" is not in the set (${Object.keys(this.world.parts).join(' ')})`); return p; }
  mesh(n, make) { const w = this.world; let m = w.extra.get(n); if (!m) { m = make(THREE, G); prepare(m); w.extra.set(n, m); w.scene.add(m); } m.visible = true; return m; }
  ease(t, a, d) { return soft((t - a) / d); }
  actor(name, p, state = {}, o = {}) {
    const key = `${name}|${o.id || ''}|${JSON.stringify(o.opts || {})}`; let a = CAST.get(key); if (!a) CAST.set(key, a = new Thing(name, o.opts)); a.turn = turn; if (typeof p === 'string') p = this.place(p); p = p || [0, 0, 0];
    const n = a.node, to = o.on || this.world.scene; if (n.parent !== to) to.add(n); n.visible = true; n.position.set(...p); const r = o.rot || [0, 0, 0]; n.rotation.set(r[0], (o.ry ?? (o.turn != null ? o.turn * Math.PI / 180 : 0)) + r[1], r[2], 'YXZ'); const s = o.scale ?? 1; Array.isArray(s) ? n.scale.set(...s) : n.scale.setScalar(s);
    if (a.A.pose && !(name === 'crowd' && T.step % 4 && a.posed === T.shotNo)) { a.A.pose(state, this, o); a.posed = T.shotNo; }          // many people far away: four moments are enough for their blur
    this.seen.push({ name, id: o.id || name, a, o, state, p }); return a;
  }
  over(draw, o = {}) { this.tops.push({ draw, o }); return this; }
}
function pen(c) { const K = T.ink ? T.ink(c, T.look || {}) : { ctx: c }; if (K.reset) K.reset(1, 1); K.over = 1; K.heavy = 1; return K; }
function place(c, k) { c.fov = k.fov; c.aspect = W / H; c.near = k.near || .05; c.far = FARZ; c.position.set(...k.p); const r = k.roll || 0; c.up.set(Math.sin(r), Math.cos(r), 0); c.lookAt(...k.l); c.updateProjectionMatrix(); c.updateMatrixWorld(true); return c; }
const FLAT = []; let flats = 0;
function paint2(l) { let a = FLAT[flats]; if (!a) { const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const tex = new THREE.CanvasTexture(cv); tex.premultiplyAlpha = true; tex.generateMipmaps = false; tex.minFilter = THREE.LinearFilter; tex.colorSpace = THREE.NoColorSpace; a = FLAT[flats] = { cv, ctx: cv.getContext('2d'), tex }; } flats++; const c = a.ctx; c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, W, H); c.save(); l.draw(pen(c), c); c.restore(); a.tex.needsUpdate = true; return a.tex; }

// ---------- shots, light, cuts
const WORLDS = new Map(), lens = new Lens(document.getElementById('c')); G.renderer = lens.r; const cam = new THREE.PerspectiveCamera(30, W / H, .05, FARZ);
function world(shot) { const id = shot.set + JSON.stringify(shot.opts || {}); if (!WORLDS.has(id)) { const m = SETS[shot.set]; if (!m) throw new Error(`shot ${shot.id}: no set "${shot.set}" (${Object.keys(SETS).join(' ')})`); const w = new World(m, shot.opts || {}); w.extra = new Map(); w.id = id; WORLDS.set(id, w); }
  const w = WORLDS.get(id); if (w !== NOW) { NOW = w; WORLDS.delete(id); WORLDS.set(id, w); tidy(); } return w; }
// memory: the last two sets stay (window.KEEP_SETS), people and things that no shot has used for a while (window.KEEP_SHOTS = 5 changes of shot) go; whoever comes back is made again
let NOW = null, NOWSHOT = null, turn = 0; const free = root => root.traverse(q => { if (q.geometry) q.geometry.dispose(); if (q.shadow && q.shadow.map) { q.shadow.map.dispose(); q.shadow.map = null; } if (q.isInstancedMesh) q.dispose(); });
function tidy() { const max = window.KEEP_SETS || 2; for (const [id, w] of WORLDS) { if (WORLDS.size <= max) break; if (w === NOW) continue; CAST.forEach(a => a.node.removeFromParent()); free(w.scene); w.near.shadow.dispose(); w.far.shadow.dispose(); w.scene.clear(); w.extra.clear(); WORLDS.delete(id); } }
function tidyCast() { const old = turn - (window.KEEP_SHOTS || 5); CAST.forEach((a, k) => { if ((a.turn || 0) < old) { a.node.removeFromParent(); free(a.node); CAST.delete(k); } }); }
const lookOf = (w, s, t, u) => { const L = w.set.looks || {}, first = Object.keys(L)[0], n = typeof s.time === 'function' ? s.time(t, u) : s.time, has = q => { if (q && !L[q]) throw new Error(`shot ${s.id}: no look "${q}" (${Object.keys(L).join(' ')})`); return L[q || first]; }; let r; if (Array.isArray(n)) r = blend(deep(DAY, has(n[0])), deep(DAY, has(n[1])), n[2]); else r = deep(DAY, has(n)); return deep(r, typeof s.look === 'function' ? s.look(t, u) : s.look); };
function blend(a, b, k) { if (typeof a === 'number' && typeof b === 'number') return lerp(a, b, k); if (typeof a === 'string' && a[0] === '#' && typeof b === 'string') { const x = G.rgb(a), y = G.rgb(b); return '#' + x.map((v, i) => Math.round(lerp(v, y[i], k) * 255).toString(16).padStart(2, '0')).join(''); } if (Array.isArray(a) && Array.isArray(b)) return typeof a[0] === 'number' || !a.length ? a.map((x, i) => lerp(x, b[i] ?? x, k)) : k < .5 ? a : b; if (a && b && typeof a === 'object' && typeof b === 'object') { const r = { ...a }; for (const q in b) r[q] = q in a ? blend(a[q], b[q], k) : b[q]; return r; } return k < .5 ? a ?? b : b ?? a; }

let shots = [], N = 16;
// everything in its place for one moment (seconds of the film). Called for every sub-picture
function setUp(s, time, shift) {
  if (s !== NOWSHOT) { NOWSHOT = s; turn++; tidyCast(); } const t = time - s.t0, u = clamp(t / (s.t1 - s.t0)), w = world(s); w.reset(); CAST.forEach(a => { a.node.visible = false; }); w.extra.forEach(m => { m.visible = false; }); T.now = `${s.id} ${time.toFixed(2)} s`; U.uT.value = time;
  const look = lookOf(w, s, t, u), S = new Stage(w, s, look); S.time = time; S.t = t; S.u = u; const camF = typeof s.cam === 'function' ? s.cam : CAM.push(s.cam || Object.keys(w.cams)[0]);
  const C = x => { let k = { fov: 32, ap: 0, roll: 0, ...camF(x, clamp(x / (s.t1 - s.t0)), S) }; k.focus = Array.isArray(k.focus) ? Math.hypot(...k.p.map((v, i) => v - k.focus[i])) : typeof k.focus === 'number' ? k.focus : Math.hypot(...k.p.map((v, i) => v - k.l[i])); return shift ? swing(k, shift(x)) : k; }; const k0 = C(t); S.aim(k0); w.use(look);
  const n = typeof s.time === 'function' ? s.time(t, u) : s.time || Object.keys(w.set.looks || {})[0], m = Array.isArray(n); if (w.set.update) w.set.update(t, { time: m ? n[n[2] < .5 ? 0 : 1] : n, mix: m ? n : null, S, T: time, look, G }); s.draw(S, t, u); return { t, u, w, look, S, C, k0 };
}
const pool = new THREE.PerspectiveCamera();
function one(s, time, shift = null) {
  flats = 0; let mid = setUp(s, time, shift); const { t, u, w, look, C, k0 } = mid, eps = 1 / FPS, fast = k0.smear || shift; let smear = [0, 0];
  if (fast) { const a = C(t - eps * .25), b = C(t + eps * .25), pt = q => { place(pool, q); return new THREE.Vector3(...k0.l).project(pool); }, A = pt(a), B = pt(b); smear = [(A.x - B.x) / 2, (A.y - B.y) / 2]; const m = Math.hypot(...smear); if (m > .5) smear = smear.map(x => x * .5 / m); if (m < .004) smear = [0, 0]; }
  const sh = fast ? 0 : (k0.shutter ?? s.shutter ?? .5) / FPS, n = Math.min(64, Math.round(N * (s.samples || 1)));
  if (sh) { const a = C(t - sh / 2), b = C(t + sh / 2), at = q => { place(pool, q); return new THREE.Vector3(...k0.l).project(pool); }, A = at(a), B = at(b); smear = [(A.x - B.x) / 2 / n, (A.y - B.y) / 2 / n]; }          // a fast camera: the gap between two sub-pictures is filled
  T.shotNo = (T.shotNo || 0) + 1; lens.shoot(w, (dt, i) => { T.step = i; const k = dt ? setUp(s, time + dt, shift).k0 : k0; place(cam, k); return { cam, focus: k.focus, ap: k.ap || 0 }; }, look, { N: n, shutter: sh }); T.step = 0;
  if (sh) mid = setUp(s, time, shift); const S = mid.S; if (s.words) s.words(S, t, u); if (T.over) T.over(S, time); for (const l of S.tops) lens.layer(paint2(l), l.o.alpha ?? 1); window.STAGE = S; return { smear };
}
// a shot that is not written yet, or whose file is broken: a grey card with its name, the seconds and the message
function slate(s, time) { flats = 0; lens.empty([.42, .4, .47]); lens.layer(paint2({ draw(K, c) { c.fillStyle = '#fff'; c.textAlign = 'center'; c.font = '700 200px sans-serif'; c.fillText(s.id, W / 2, 560); c.font = '40px sans-serif'; c.fillText(`${(time - s.t0).toFixed(2)} of ${(s.t1 - s.t0).toFixed(2)} s`, W / 2, 660); c.fillText(String(s.missing).slice(0, 90), W / 2, 740); } })); lens.finish(); }
const swing = (k, [x, y]) => { const d = k.l.map((v, i) => v - k.p[i]), c = Math.cos(x), s = Math.sin(x), L = Math.hypot(d[0], d[2]); return { ...k, l: [k.p[0] + d[0] * c - d[2] * s, k.l[1] + L * y, k.p[2] + d[0] * s + d[2] * c] }; };
const DIR = { l: [-1, 0], r: [1, 0], u: [0, 1], d: [0, -1] }, cutOf = s => { const c = typeof s.cut === 'object' && s.cut ? s.cut : { type: s.cut || 'cut' }; return { dur: { whip: .36, match: .4 }[c.type] || 0, ...c }; };
export function draw(time) {
  time = clamp(time, 0, window.DURATION - 1e-4); let i = 0; while (i < shots.length - 1 && time >= shots[i + 1].t0 - 1e-6) i++; const s = shots[i], c = cutOf(s), nx = shots[i + 1], cn = nx ? cutOf(nx) : {}; let shift = null, zoom = 1, at = [.5, .5];
  // a whip: the end of the last shot swings away, the next one swings in from the other side, both smeared. A match: in on `at`, straight cut, out from `to`
  if (cn.dur && time > nx.t0 - cn.dur / 2) { const h = cn.dur / 2, x = (time - nx.t0 + h) / h; if (cn.type === 'whip') { const d = DIR[cn.dir || 'l']; shift = q => { const e = clamp((q + s.t0 - nx.t0 + h) / h); return [-d[0] * .9 * e * e * e, d[1] * .7 * e * e * e]; }; } else { zoom = 1 + ((cn.zoom || 1.35) - 1) * Math.pow(x, 2.2); at = [(cn.at || [960, 540])[0] / W, 1 - (cn.at || [960, 540])[1] / H]; } }
  else if (c.dur && i && time < s.t0 + c.dur / 2) { const h = c.dur / 2, x = 1 - (time - s.t0) / h; if (c.type === 'whip') { const d = DIR[c.dir || 'l']; shift = q => { const e = 1 - clamp(q / h); return [d[0] * .9 * e * e * e, -d[1] * .7 * e * e * e]; }; } else { zoom = 1 + ((c.zoom || 1.35) - 1) * Math.pow(x, 2.2); const p = c.to || c.at || [960, 540]; at = [p[0] / W, 1 - p[1] / H]; } }
  if (s.missing) { slate(s, time); return s; }
  let r; try { r = one(s, time, shift); } catch (e) { if (!window.TOLERANT) throw e; s.missing = e.message; const m = `${s.id}: ${String(e.stack || e.message).split('\n').slice(0, 3).join(' | ')}`; window.BROKEN.push(m); console.log('BROKEN SHOT ' + m); slate(s, time); return s; }
  lens.finish({ smear: r.smear, zoom, at, fade: s.fade ? s.fade(time - s.t0) : 1 }); return s;
}
export function start(o = {}) {
  N = o.samples || 16; const TM = window.TIMES || {}; let end = 0; shots = (window.SHOTS || []).map(s => ({ ...s })).filter(s => !Object.keys(TM).length || TM[s.id] || s.dur); if (!shots.length && !Object.keys(TM).length) throw new Error('no shots: shots/*.js must do SHOTS.push({...})');
  for (const id in TM) if (!shots.some(s => s.id === id)) shots.push({ id, missing: (window.BROKEN || []).find(b => new RegExp(`(^|_)${id}[_.]`).test(b)) || 'not there yet' });
  shots.forEach(s => { if (TM[s.id]) [s.t0, s.t1] = TM[s.id].map(x => Math.round(x * FPS) / FPS); else { s.t0 = s.t0 ?? end; s.t1 = s.t1 ?? s.t0 + (s.dur || 3); } end = Math.max(end, s.t1); }); shots.sort((a, b) => a.t0 - b.t0); window.DURATION = T.duration = end; window.SHOTLIST = shots.map(s => ({ id: s.id, t0: s.t0, t1: s.t1, missing: !!s.missing })); window.draw = draw; window.SAMPLES = n => { N = n; }; window.LENS = lens; window.WORLDS = WORLDS; window.CAST = CAST;
}
export { CAM, G, THREE, setUp };
