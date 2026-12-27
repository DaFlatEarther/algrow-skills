// room.js - a small test room with one big window, sun, a shiny floor and a desk. Shows what a set module exports.
import * as THREE from 'three';
export const name = 'room';
export function build(G) {
  const group = new THREE.Group(), M = (color, roughness = .9, o = {}) => new THREE.MeshStandardMaterial({ color, roughness, ...o }), add = (...m) => { group.add(...m); return m[0]; };
  const tiles = G.paint(512, 512, (c, w) => { for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { c.fillStyle = (i + j) % 2 ? '#f3e6c8' : '#eddcb8'; c.fillRect(i * w / 4, j * w / 4, w / 4, w / 4); } c.strokeStyle = '#b98f63'; c.lineWidth = 3; for (let i = 0; i <= 4; i++) { c.beginPath(); c.moveTo(i * w / 4, 0); c.lineTo(i * w / 4, w); c.moveTo(0, i * w / 4); c.lineTo(w, i * w / 4); c.stroke(); } }, { repeat: [2.5, 2.5] });
  const floor = G.mirror(M(0xffffff, .6, { map: tiles }), { k: .55, blur: .008 }), wall = M(0xeedfc6), green = M(0x79a992), wood = M(0xb9773f), white = M(0xf8f3e8), dark = M(0x4a2a5a), pink = M(0xe89a86);
  add(G.plane(7, 7, floor, [0, 0, 0], [-Math.PI / 2, 0, 0])); const shell = [];
  const wallTo = m => { shell.push(m); add(m); }; wallTo(G.box(7, 3, .2, 0, wall, [0, 0, -3.1])); wallTo(G.box(.2, 3, 7, 0, wall, [-3.6, 0, 0])); wallTo(G.box(7.4, .15, 7, 0, white, [0, 3, 0]));
  // right wall with two big windows
  for (const [z, w] of [[-3.05, .5], [-.55, .35], [2.45, 1.6]]) wallTo(G.box(.2, 3, w, 0, wall, [3.6, 0, z])); wallTo(G.box(.2, .7, 7, 0, wall, [3.6, 0, 0])); wallTo(G.box(.2, .35, 7, 0, wall, [3.6, 2.65, 0]));
  for (const z of [-1.77, .62]) { for (const y of [.7, 2.6]) add(G.box(.12, .06, 2.1, .01, white, [3.5, y, z])); for (const dz of [-1, 0, 1]) add(G.box(.08, 1.95, .05, .01, white, [3.52, .7, z + dz * 1.02])); }
  add(G.box(7, .95, .04, 0, green, [0, 0, -2.98])); add(G.box(.04, .95, 6.2, 0, green, [-3.48, 0, 0])); add(G.box(7, .05, .07, .015, white, [0, .95, -2.97])); add(G.box(.07, .05, 6.2, .015, white, [-3.47, .95, 0])); add(G.box(7, .1, .06, .01, dark, [0, 0, -2.95])); add(G.box(.06, .1, 6.2, .01, dark, [-3.45, 0, 0]));
  for (const z of [-2, -.6, .8]) add(G.box(6.9, .16, .14, .02, wood, [0, 2.8, z]));
  add(G.box(1.5, .05, .7, .02, wood, [-1.4, .69, -1])); for (const [x, z] of [[-.7, -.7], [-.7, .7], [.7, -.7], [.7, .7]]) add(G.box(.06, .69, .06, .01, white, [-1.4 + x * .96, 0, -1 + z * .4])); add(G.box(.55, .5, .55, .05, pink, [2.4, 0, -2.4])); add(G.cyl(.12, .16, .3, white, [2.4, .5, -2.4]));
  for (let i = 0; i < 9; i++) { const l = add(G.mesh(new THREE.SphereGeometry(.2, 16, 12), M(0x5fa75a), [2.4 + Math.cos(i * 2.4) * .2, 1 + (i % 4) * .13, -2.4 + Math.sin(i * 2.4) * .2])); l.scale.set(.8, 1, .8); }
  const pic = G.paint(300, 200, (c, w, h) => { c.fillStyle = '#f7c873'; c.fillRect(0, 0, w, h); c.fillStyle = '#e4694c'; c.beginPath(); c.arc(w * .65, h * .5, 40, 0, 7); c.fill(); c.fillStyle = '#3f6f8f'; c.beginPath(); c.moveTo(0, h); c.lineTo(110, 80); c.lineTo(230, h); c.fill(); }); add(G.box(1.1, .75, .04, .01, wood, [-.6, 1.4, -2.95])); add(G.plane(1, .65, M(0xffffff, .9, { map: pic }), [-.6, 1.775, -2.925]));
  add(G.mesh(new THREE.PlaneGeometry(14, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color().setRGB(1.5, 1.9, 2.1) }), [9, 2, 0], [0, -Math.PI / 2, 0]));
  return { group, shell, parts: {}, places: { middle: [0, 0, -.4], desk: [-1.4, .74, -1] }, bounds: { c: [0, 1.2, -.4], r: 4.8 },
    cams: { wide: { p: [-.5, 1.25, 3.1], l: [.1, 1.0, -1], fov: 40 }, near: { p: [0, 1.25, 1.6], l: [0, 1.1, -.4], fov: 32, ap: .012 } },
    looks: { morning: { sun: { dir: [1, .6, -.34], color: '#ffe0ac', i: 1.6, r: .014 }, sky: { color: '#dfeaff', i: .3 }, fill: { up: '#efeaf6', down: '#ffe9cf', i: .62 }, soft: [{ dir: [1, .3, .2], color: '#eaf3ff', i: .14 }, { dir: [.1, -1, .1], color: '#ffe9cc', i: .2 }], figure: { side: 1 }, bg: '#cfeaf5', bloom: .35 },
      evening: { sun: { dir: [1, .3, .5], color: '#ff9d5a', i: 1.2, r: .02 }, sky: { color: '#8d8ad0', i: .3 }, fill: { up: '#ffcfa6', down: '#a9654f', i: .4 }, figure: { side: 1, tint: '#ffe6d2', shade: .3 }, bg: '#f7b98a' },
      night: { sun: { dir: [1, .8, .2], color: '#8aa4ff', i: .35, r: .02 }, sky: { color: '#5a6bd0', i: .16 }, fill: { up: '#5a68b8', down: '#3d3a78', i: .22 }, figure: { side: 1, tint: '#8c98e0', shade: .4 }, bg: '#1c2350', bloom: .2 } } };
}
