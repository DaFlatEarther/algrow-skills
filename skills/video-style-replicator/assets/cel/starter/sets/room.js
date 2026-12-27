// EXAMPLE: a place and its light. A grey room, a window, a table. Not your style: delete it. What to look at: the sun is a direction, every tone has one hard shadow, `looks` are the same room at another hour.
import * as THREE from 'three';
export const name = 'grey_room';
export function build(G) {
  const group = new THREE.Group(), add = m => (group.add(m), m), wall = G.cel('#b4b4b4'), dark = G.cel('#808080'), floor = G.cel('#9a9a9a', { inner: 0 });
  add(G.plane(7, 6, floor, [0, 0, 0], [-Math.PI / 2, 0, 0]));
  add(G.box(7, 3, .2, 0, wall, [0, 0, -3.1]));                                                             // back wall
  for (const [z, w] of [[-2.2, 1.6], [2, 2]]) add(G.box(.2, 3, w, 0, wall, [3.6, 0, z]));                 // right wall, open between z -1.4 and 1: the window the sun comes through
  add(G.box(.2, .8, 2.4, 0, wall, [3.6, 0, -.2])); add(G.box(.2, .5, 2.4, 0, wall, [3.6, 2.5, -.2])); add(G.box(.2, 3, 6, 0, wall, [-3.6, 0, 0]));
  add(G.box(1.5, .08, .8, .02, dark, [-1.6, .72, -1.6])); for (const x of [-2.2, -1]) for (const z of [-1.9, -1.3]) add(G.box(.08, .72, .08, 0, dark, [x, 0, z]));
  return { group, places: { middle: [0, 0, -.6], table: [-1.6, .8, -1.6] }, bounds: { c: [0, 1.4, 0], r: 6 },
    cams: { wide: { p: [-1.6, 1.4, 4.4], l: [.2, 1.1, -1], fov: 40 }, near: { p: [.2, 1.5, 1.7], l: [0, 1.4, -.6], fov: 30, ap: .02, focus: 'l' }, low: { p: [-1, .25, 2], l: [.2, 1, -.8], fov: 44 } },
    looks: { morning: { sun: { dir: [.8, .55, .2] } }, evening: { sun: { dir: [.9, .22, -.1] }, shade: '#7c7c7c', bg: '#8c8c8c' } } };
}
