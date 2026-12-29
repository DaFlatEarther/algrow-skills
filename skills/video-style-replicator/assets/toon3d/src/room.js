// room.js - EXAMPLE, grey on purpose: a small test room with one big window, sun, a shiny floor and a desk. Shows what a set module exports.
import * as THREE from 'three';
export const name = 'room';
export function build(G) {
  const group = new THREE.Group(), M = (color, roughness = .9, o = {}) => new THREE.MeshStandardMaterial({ color, roughness, ...o }), add = (...m) => { group.add(...m); return m[0]; };
  const tiles = G.paint(512, 512, (c, w) => { for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { c.fillStyle = (i + j) % 2 ? '#e7e7e7' : '#dddddd'; c.fillRect(i * w / 4, j * w / 4, w / 4, w / 4); } c.strokeStyle = '#979797'; c.lineWidth = 3; for (let i = 0; i <= 4; i++) { c.beginPath(); c.moveTo(i * w / 4, 0); c.lineTo(i * w / 4, w); c.moveTo(0, i * w / 4); c.lineTo(w, i * w / 4); c.stroke(); } }, { repeat: [2.5, 2.5] });
  const floor = G.mirror(M(0xffffff, .6, { map: tiles }), { k: .55, blur: .008 }), wall = M(0xe1e1e1), green = M(0x989898), wood = M(0x858585), white = M(0xf3f3f3), dark = M(0x393939), pink = M(0xafafaf);
  add(G.plane(7, 7, floor, [0, 0, 0], [-Math.PI / 2, 0, 0])); const shell = [];
  const wallTo = m => { shell.push(m); add(m); }; wallTo(G.box(7, 3, .2, 0, wall, [0, 0, -3.1])); wallTo(G.box(.2, 3, 7, 0, wall, [-3.6, 0, 0])); wallTo(G.box(7.4, .15, 7, 0, white, [0, 3, 0]));
  // right wall with two big windows
  for (const [z, w] of [[-3.05, .5], [-.55, .35], [2.45, 1.6]]) wallTo(G.box(.2, 3, w, 0, wall, [3.6, 0, z])); wallTo(G.box(.2, .7, 7, 0, wall, [3.6, 0, 0])); wallTo(G.box(.2, .35, 7, 0, wall, [3.6, 2.65, 0]));
  for (const z of [-1.77, .62]) { for (const y of [.7, 2.6]) add(G.box(.12, .06, 2.1, .01, white, [3.5, y, z])); for (const dz of [-1, 0, 1]) add(G.box(.08, 1.95, .05, .01, white, [3.52, .7, z + dz * 1.02])); }
  add(G.box(7, .95, .04, 0, green, [0, 0, -2.98])); add(G.box(.04, .95, 6.2, 0, green, [-3.48, 0, 0])); add(G.box(7, .05, .07, .015, white, [0, .95, -2.97])); add(G.box(.07, .05, 6.2, .015, white, [-3.47, .95, 0])); add(G.box(7, .1, .06, .01, dark, [0, 0, -2.95])); add(G.box(.06, .1, 6.2, .01, dark, [-3.45, 0, 0]));
  for (const z of [-2, -.6, .8]) add(G.box(6.9, .16, .14, .02, wood, [0, 2.8, z]));
  add(G.box(1.5, .05, .7, .02, wood, [-1.4, .69, -1])); for (const [x, z] of [[-.7, -.7], [-.7, .7], [.7, -.7], [.7, .7]]) add(G.box(.06, .69, .06, .01, white, [-1.4 + x * .96, 0, -1 + z * .4])); add(G.box(.55, .5, .55, .05, pink, [2.4, 0, -2.4])); add(G.cyl(.12, .16, .3, white, [2.4, .5, -2.4]));
  for (let i = 0; i < 9; i++) { const l = add(G.mesh(new THREE.SphereGeometry(.2, 16, 12), M(0x898989), [2.4 + Math.cos(i * 2.4) * .2, 1 + (i % 4) * .13, -2.4 + Math.sin(i * 2.4) * .2])); l.scale.set(.8, 1, .8); }
  const pic = G.paint(300, 200, (c, w, h) => { c.fillStyle = '#cdcdcd'; c.fillRect(0, 0, w, h); c.fillStyle = '#8b8b8b'; c.beginPath(); c.arc(w * .65, h * .5, 40, 0, 7); c.fill(); c.fillStyle = '#646464'; c.beginPath(); c.moveTo(0, h); c.lineTo(110, 80); c.lineTo(230, h); c.fill(); }); add(G.box(1.1, .75, .04, .01, wood, [-.6, 1.4, -2.95])); add(G.plane(1, .65, M(0xffffff, .9, { map: pic }), [-.6, 1.775, -2.925]));
  add(G.mesh(new THREE.PlaneGeometry(14, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(1.5, 1.9, 2.1) }), [9, 2, 0], [0, -Math.PI / 2, 0]));
  return { group, shell, parts: {}, places: { middle: [0, 0, -.4], desk: [-1.4, .74, -1] }, bounds: { c: [0, 1.2, -.4], r: 4.8 },
    cams: { wide: { p: [-.5, 1.25, 3.1], l: [.1, 1.0, -1], fov: 40 }, near: { p: [0, 1.25, 1.6], l: [0, 1.1, -.4], fov: 32, ap: .012 } },
    looks: { morning: { sun: { dir: [1, .6, -.34], color: '#e4e4e4', i: 1.6, r: .014 }, sky: { color: '#e9e9e9', i: .3 }, fill: { up: '#ededed', down: '#ededed', i: .62 }, soft: [{ dir: [1, .3, .2], color: '#f2f2f2', i: .14 }, { dir: [.1, -1, .1], color: '#ececec', i: .2 }], figure: { side: 1 }, bg: '#e3e3e3', bloom: .35 },
      evening: { sun: { dir: [1, .3, .5], color: '#b3b3b3', i: 1.2, r: .02 }, sky: { color: '#939393', i: .3 }, fill: { up: '#d9d9d9', down: '#777777', i: .4 }, figure: { side: 1, tint: '#ebebeb', shade: .3 }, bg: '#c6c6c6' },
      night: { sun: { dir: [1, .8, .2], color: '#a6a6a6', i: .35, r: .02 }, sky: { color: '#717171', i: .16 }, fill: { up: '#6d6d6d', down: '#424242', i: .22 }, figure: { side: 1, tint: '#9c9c9c', shade: .4 }, bg: '#262626', bloom: .2 } } };
}
