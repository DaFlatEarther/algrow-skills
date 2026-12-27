// room.js - ANY room, from numbers: { set: 'room', opts: { w, d, h, wall: { low, high, line, at, wear }, floor: {..}, window: {..}, table, seat, shelf, lamp } }. The front (towards +z) has a wall that is not seen but keeps the light out (front: false = really open).
// This is an example of how a place is built, in plain greys. Measure yours (size, colours, how worn, how full) and give the numbers, or copy this file to sets/ of your film (its own name!) and build on.
import * as THREE from 'three';
import { bx, wallPaint, plate, rect, pipe, cageLamp, glaze, dust, lots, unseen } from './kit.js';
import { deep } from '../src/world.js';
export const name = 'room';
export const DEF = {
  w: 4.6, d: 4.6, h: 2.7, wall: { low: '#a3a49e', high: '#cbc8bf', old: '#8f918c', bare: '#86847f', line: '#83847e', at: .95, wear: .42 }, ceil: '#c4c1b8', skirt: '#77756f',
  floor: { color: '#8d7a64', tex: 'wood_floor', tint: 'grey', rough: .5, size: 1.7 }, wood: { color: '#8a7156', tex: 'wood_fine', tint: 'grey', rough: .45, clear: .15 },
  // furniture follows the BODY: feet stand on the floor when seat = legH - knee - legD/2 (knee = .46 legH), thighs fit under the table when table >= seat + legD + .13. A higher seat: the feet hang and swing
  window: { z: .85, y: 1.0, w: 1.5, h: 1.3, deep: .24, frame: '#d2cfc7', bars: [1, 1] },          // in the left wall (x = -w/2); z = its middle, y = its lower edge
  table: { p: [0, 0, .12], w: 1.2, d: .66, h: .66 }, seat: { p: [0, 0, -.55], h: .25, w: .42 }, shelf: { p: [.75, 1.45], w: 1.1, n: 9, colors: ['#8c4f43', '#4f6272', '#a08a5a', '#66705c', '#b9b3a6'] }, pipe: '#8b8a85', rug: '#76706a', lamp: { p: [.55, 2.0, -.1], color: '#ffd2a0', power: .9, night: 2.6 }, clutter: 1, front: true,
};
export function build(G, opts = {}) {
  const O = deep(DEF, opts), g = new THREE.Group(), X = O.w / 2, Z = O.d / 2, add = (...m) => { g.add(...m.filter(Boolean)); return m[0]; }, wood = G.mat(O.wood.color, O.wood), skirt = G.mat(O.skirt, { rough: .5 }), wall = wallPaint(G, { tier: 0, ...O.wall }), W = O.window;
  add(G.box(O.w + .6, .2, O.d + .6, 0, G.mat(O.floor.color, O.floor), [0, -.2, 0]), G.box(O.w + .6, .2, O.d + .6, 0, G.mat(O.ceil, { tex: 'plaster', tint: 'grey', rough: .95 }), [0, O.h, 0]), G.box(O.w + .6, O.h, .3, 0, wall, [0, 0, -Z - .15]), G.box(.3, O.h, O.d, 0, wall, [X + .15, 0, 0]));
  if (O.front) add(unseen(G, O.w + .6, O.h, .1, [0, 0, Z + .05]));
  // the wall with the window: a plate with a real hole and a real depth, so the light comes round its edge
  if (W) {
    const p = plate(rect(-Z, 0, Z, O.h), [rect(-W.z - W.w / 2, W.y, -W.z + W.w / 2, W.y + W.h)], W.deep, wall, { bevel: .012 }); p.rotation.y = Math.PI / 2; p.position.set(-X - W.deep, 0, 0); add(p); const f = G.mat(W.frame, { rough: .4, clear: .2 }), x = -X - W.deep * .62, t = .055;
    add(G.box(t, t, W.w, .008, f, [x, W.y, W.z]), G.box(t, t, W.w, .008, f, [x, W.y + W.h - t, W.z]), G.box(t, W.h, t, .008, f, [x, W.y, W.z - W.w / 2 + t / 2]), G.box(t, W.h, t, .008, f, [x, W.y, W.z + W.w / 2 - t / 2])); for (let i = 1; i <= W.bars[0]; i++) add(G.box(t * .7, W.h, t * .7, .006, f, [x, W.y, W.z - W.w / 2 + W.w * i / (W.bars[0] + 1)])); for (let i = 1; i <= W.bars[1]; i++) add(G.box(t * .7, t * .7, W.w, .006, f, [x, W.y + W.h * i / (W.bars[1] + 1), W.z]));
    add(G.box(W.deep + .10, .035, W.w + .14, .012, wood, [-X - W.deep / 2 + .05, W.y - .035, W.z]));
  } else add(G.box(.3, O.h, O.d, 0, wall, [-X - .15, 0, 0]));
  for (const [w, d, x, z] of [[O.w, .02, 0, -Z + .01], [.02, O.d, X - .01, 0], [.02, O.d, -X + .01, 0]]) add(G.box(w, .10, d, .006, skirt, [x, 0, z]));
  // table and stool: tops with round edges, legs a little inside, a drawer
  const T = O.table, S = O.seat; if (T) { const [x, , z] = T.p; add(G.box(T.w, .04, T.d, .012, wood, [x, T.h - .04, z]), G.box(T.w - .14, .07, T.d - .12, .006, wood, [x, T.h - .11, z])); for (const a of [-1, 1]) for (const b of [-1, 1]) add(G.box(.055, T.h - .04, .055, .008, wood, [x + a * (T.w / 2 - .07), 0, z + b * (T.d / 2 - .06)])); }
  if (S) { const [x, , z] = S.p; add(G.box(S.w, .04, S.w * .9, .014, wood, [x, S.h - .04, z])); for (const a of [-1, 1]) for (const b of [-1, 1]) add(G.box(.045, S.h - .04, .045, .008, wood, [x + a * (S.w / 2 - .05), 0, z + b * (S.w * .45 - .05)])); }
  // small things: they make a room believable. All from a seed, so they stay where they are
  if (O.clutter) {
    const r = G.rnd(5), H = O.shelf; if (H) { add(G.box(H.w, .03, .2, .008, wood, [H.p[0], H.p[1], -Z + .1])); for (const a of [-1, 1]) add(G.box(.03, .12, .14, .006, skirt, [H.p[0] + a * (H.w / 2 - .12), H.p[1] - .12, -Z + .07])); const L = []; let x = H.p[0] - H.w / 2 + .10; for (let i = 0; i < H.n; i++) { const w = .025 + r() * .03, h = .17 + r() * .08; L.push({ p: [x + w / 2, H.p[1] + .03 + h / 2, -Z + .10], s: [w, h, .13 + r() * .03], r: [0, 0, i === H.n - 1 ? -.16 : 0], c: H.colors[i % H.colors.length] }); x += w + .003; } add(lots(G, bx(1, 1, 1, .06, null).geometry, G.mat('#ffffff', { rough: .75, tex: 'fabric_canvas', tint: 'grey', size: .3 }), L)); add(G.lathe([[0, 0], [.05, 0], [.062, .02], [.06, .10], [.045, .125], [.047, .14]], glaze(G, H.colors[1]), [H.p[0] + H.w / 2 - .2, H.p[1] + .03, -Z + .1])); }
    if (O.pipe) add(pipe(G, [[-X + .5, 0, -Z + .07], [-X + .5, O.h - .3, -Z + .07], [X, O.h - .3, -Z + .07]], .022, G.mat(O.pipe, { rough: .45 })));
    if (O.rug) add(G.box(1.9, .012, 1.5, .005, G.mat(O.rug, { tex: 'fabric_wool', tint: 'grey', size: .5, rough: 1, sheen: .4, bump: 1.4 }), [.1, 0, .1], .06));
    add(G.box(.08, .12, .012, .004, G.mat('#d6d3ca', { rough: .35 }), [X - .55, 1.05, -Z + .006]), G.box(.018, .034, .014, .004, G.mat('#d6d3ca', { rough: .35 }), [X - .55, 1.093, -Z + .014]));
  }
  const L = O.lamp, on = L && L.power > 0; if (L) { const m = G.mat('#6e6c67', { rough: .4, metal: .5 }), c = cageLamp(G, m, on ? G.flat(L.color, { glow: 7 }) : G.mat('#e8e4d8', { rough: .3 })); c.position.set(L.p[0], L.p[1] + .15, L.p[2]); add(c, G.cyl(.004, .004, O.h - L.p[1] - .15, m, [L.p[0], L.p[1] + .15, L.p[2]], 8)); }
  const d = W && dust(G, [-X, .4, -Z + .3, O.w, O.h - .6, O.d - .6], 90, { size: .0022, k: .25 }); if (d) add(d);
  // light: ONE clear direction. By day the sun and the sky come through the window (a soft lamp of the window's size stands in the hole), the rest of the room lives from what they hit
  const sun = [-.80, .27, .50], hole = W && { c: [-X, W.y + W.h / 2, W.z], r: Math.max(W.w * .85, W.h) / 2 }, pane = W && { p: [-X - W.deep - .05, W.y + W.h / 2, W.z], dir: [1, -.10, -.35], area: [W.w, W.h], color: '#cddaea', power: 3.4, range: 20 }, warm = on ? [{ p: L.p, color: L.color, power: L.power, size: .06 }] : [];
  const day = { sun: { dir: sun, color: '#ffe9cc', power: 3.6, size: 1 }, sky: { power: 1.3 }, fill: { up: '#b4bdc9', down: '#a3988a', k: .36 }, gi: { r: 3, k: 1, bounce: 1, window: hole }, lamps: [pane, ...warm].filter(Boolean), kick: { dir: [.6, .35, -.7], color: '#dfe6f0', power: .35 }, air: { density: .004, color: '#9aa2aa', sun: .02, height: 1000, max: 8, shaft: 8 }, expo: 1.05, bloom: .07, contrast: .08 };
  const night = { ...day, sun: { dir: [-.80, .45, .40], color: '#a8bfe8', power: .5, size: .6 }, sky: { top: '#0a0f1c', mid: '#131d33', low: '#24304a', ground: '#0b0d14', disc: 0, stars: 1 }, fill: { up: '#3a4356', down: '#3b342c', k: .4 }, lamps: [{ p: L ? L.p : [0, 2, 0], color: L ? L.color : '#ffd2a0', power: L ? L.night : 2.6, size: .06 }], expo: 1.3 };
  return { group: g, inside: true, looks: { day, night }, bounds: { c: [0, O.h / 2, 0], r: Math.hypot(X, Z, O.h / 2) + .6 },
    places: { seat: S ? [S.p[0], S.h, S.p[2]] : [0, 0, 0], floor: [0, 0, 0], table: T ? [T.p[0], T.h, T.p[2]] : [0, 0, 0], window: W ? [-X, W.y + W.h / 2, W.z] : [0, 0, 0], shelf: O.shelf ? [O.shelf.p[0], O.shelf.p[1] + .03, -Z + .1] : [0, 0, 0] },
    cams: { wide: { p: [1.45, 1.32, 3.25], l: [-.15, .86, -.45], fov: 40, ap: .003 }, table: { p: [.62, 1.13, 1.25], l: [-.05, .88, -.42], fov: 38, ap: .007, focus: [0, 1.12, -.4] }, face: { p: [.14, 1.20, .76], l: [0, 1.15, -.45], fov: 31, ap: .014, focus: [0, 1.21, -.34] } } };
}
