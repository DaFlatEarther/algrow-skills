// meadow.js - the test ground of the engine, grey on purpose: a box, a ball, a wall far behind. Every film folder has it (set "meadow").
import * as THREE from 'three';
export const name = 'meadow';
export function build(G) {
  const group = new THREE.Group(), add = m => (group.add(m), m), R = G.rnd(5);
  const ground = add(G.plane(120, 120, G.cel('#a2a2a2', { shade: '#757575', mottle: .09, mottleSize: 1.4, inner: 0 }), [0, 0, 0], [-Math.PI / 2, 0, 0])); ground.userData.noShadow = true;
  add(G.box(14, 3, .5, 0, G.cel('#dadada', { mottle: .05, foot: { h: .8, k: .3 } }), [-2, 0, -9])); for (let i = 0; i < 9; i++) for (let j = 0; j < 3; j++) add(G.box(1.52, .96, .08, .02, G.cel(['#dadada', '#d0d0d0', '#e2e2e2'][(i * 7 + j * 3) % 3], { mottle: .05 }), [-8.2 + i * 1.55, j * 1 + .02, -8.72]));
  add(G.box(.9, .9, .9, .03, G.cel('#969696', { mottle: .07 }), [-1.9, 0, -1.6])).rotation.y = .4; add(G.box(1.2, .1, 1.2, .02, G.cel('#7e7e7e'), [-1.9, .9, -1.6])).rotation.y = .4; add(G.cyl(.32, .3, .9, G.cel('#717171', { mottle: .1 }), [2.6, 0, -3])); add(G.mesh(new THREE.SphereGeometry(.9, 40, 30), G.cel('#8b8b8b', { shade: '#616161', wobble: .12, mottle: .08 }), [2.6, 1.7, -3]));
  for (let i = 0; i < 40; i++) { const h = .12 + R() * .2, m = add(G.mesh(new THREE.ConeGeometry(.02, h, 4), G.cel(R() < .5 ? '#b4b4b4' : '#919191', { inner: 0 }), [(R() - .5) * 6, h / 2, (R() - .2) * 3])); m.rotation.z = (R() - .5) * .6; m.userData.noShadow = true; }
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1500, 32, 20), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, vertexShader: 'varying vec3 p; void main(){ p = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.); }', fragmentShader: 'varying vec3 p; void main(){ float k = pow(clamp(normalize(p).y, 0., 1.), .55); gl_FragColor = vec4(mix(vec3(.86), vec3(.62), k), 1.); }' })); sky.renderOrder = -1; add(sky);
  return { group, places: { middle: [0, 0, 0] }, bounds: { c: [0, 1, -3], r: 14 }, cams: { wide: { p: [.4, 1.25, 5.2], l: [0, 1, 0], fov: 32, ap: .012 }, close: { p: [.35, 1.55, 1.7], l: [0, 1.4, 0], fov: 28, ap: .04 }, low: { p: [-.9, .16, 2.6], l: [0, .8, 0], fov: 40, ap: .02 } },
    looks: { day: { sun: { dir: [-.55, .8, .5] }, haze: { color: '#e1e1e1', from: 12, to: 120, max: .4 } }, evening: { sun: { dir: [.8, .35, -.45], color: '#d8d8d8' }, shade: '#949494', rim: '#d7d7d7', bg: '#b3b3b3', haze: { color: '#c3c3c3', from: 8, to: 100, max: .6 } } } };
}
