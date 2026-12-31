// starter.js - two shots to begin with: a figure under a street lamp turns to the key colour, then a door opens on a lit room.
// Replace the set with the real place of your story. Everything is a function of t.
import { THREE, Engine, Lights, camera, aim, rail, es } from '../engine.js';
import { clay, Builder } from '../kit.js';
import { loadActors, Actor } from '../actor.js';
import { overlay } from '../overlay.js';
export async function init(canvas, layer) {
  const E = new Engine(canvas), cam = camera(), O = overlay(layer), scene = new THREE.Scene(), B = new Builder(scene); scene.background = new THREE.Color(.002, .003, .007); scene.fog = new THREE.FogExp2(0x070a14, .02);
  await loadActors('assets/AnimationLibrary_Godot_Standard.gltf'); await document.fonts.load('800 34px Manrope');
  const brick = clay(0x5d6680, { kind: 'brick' }), stone = clay(0x8b90a2), road = clay(0x2b2f3b), wood = clay(0x2d2a35, { kind: 'wood', rough: .5 }), iron = clay(0x1d2029, { rough: .5 }), lit = clay(0xffe6b8, { emissive: 0xffdca8, ei: 3 });
  B.poly([[-9, 0], [9, 0], [9, 7], [-9, 7]], .4, brick, new THREE.Matrix4().makeTranslation(0, 0, -.4), { holes: [[[-.6, 0], [.6, 0], [.6, 2.4], [-.6, 2.4]], ...[-4.4, 4.4].map(x => [[x - .65, 1.4], [x + .65, 1.4], [x + .65, 3.4], [x - .65, 3.4]])] }); for (const x of [-.8, .8]) B.box(x, 0, .05, .34, 2.6, .3, stone); B.box(0, 2.6, .1, 2.2, .35, .45, stone); B.box(0, 0, .5, 2.2, .14, .9, stone);
  for (const x of [-4.4, 4.4]) { B.box(x, 1.35, -.3, 1.4, 2.1, .05, x > 0 ? lit : iron); for (const k of [-1, 0, 1]) B.box(x + k * .43, 1.4, 0, .05, 2, .06, stone); for (const k of [0, 1, 2, 3]) B.box(x, 1.4 + k * .65, 0, 1.35, .05, .06, stone); B.box(x, 1.25, .08, 1.7, .14, .34, stone); }
  B.box(0, -.2, 2, 40, .2, 4.2, stone, { tone: .7 }); B.box(0, -.32, 9, 40, .2, 10, road); B.box(-.9, 0, -2, .1, 3, 3.4, stone); B.box(.9, 0, -2, .1, 3, 3.4, stone); B.box(0, 0, -3.6, 2, 3, .1, stone); B.rod([-3, 0, 3.4], [-3, 4, 3.4], .05, iron); B.add(new THREE.SphereGeometry(.17, 20, 14), lit, 1, new THREE.Matrix4().makeTranslation(-3, 4.1, 3.4)); B.done();
  const door = new THREE.Group(), DB = new Builder(door); door.position.set(.58, 0, -.2); scene.add(door); DB.box(-.58, 0, 0, 1.16, 2.38, .07, wood); DB.done(door);
  const lights = new Lights(scene, { sky: [.45, .6, 1], skyI: .5, fill: .1, moon: { color: [.5, .66, 1], i: .8, dir: [.5, .8, .6], r: .04 }, glows: 1, lamps: [{ pos: [-3, 3.9, 3.4], color: [1, .84, .6], i: 60, angle: 1.35, pen: .5, r: .15 }, { pos: [0, 2.8, -2.2], at: [0, .3, 1.4], color: [1, .9, .74], i: 0, angle: 1.4, pen: .4, r: .2 }] });
  const man = new Actor({ key: true, cap: false, seed: 1 }); scene.add(man.root); const world = { scene, lights };
  O.label({ text: 'THE SIDE DOOR', t0: 1, t1: 4.6, at: [104, 806] }); O.label({ text: '1:24 AM', t0: 1.6, t1: 4.6, at: [104, 880], inv: true });
  const A = rail([{ t: -.5, p: [-6.5, 2.2, 9.5], l: [-1, 1.5, 1], fov: 34, focus: 9, ap: .02 }, { t: 5.2, p: [-4.6, 1.8, 8], l: [-.4, 1.4, .6], fov: 34, focus: 7.6, ap: .02 }]), C = rail([{ t: 4.6, p: [-1.7, 1.4, 5.8], l: [.2, 1.4, 0], fov: 33, focus: 5.6, ap: .018 }, { t: 9.4, p: [-.9, 1.4, 4.6], l: [.1, 1.4, 0], fov: 33, focus: 4.6, ap: .018 }]);
  const view = { world, w: 1, set(t) { const k = es(t, 2.6, .6), open = es(t, 5.6, 1); man.setKey(k); if (t < 5) man.walk(t, [[-7, 2.4], [-2, 2.2], [.2, 1.7]], { t0: -1.5, v: 1.25, end: Math.PI }); else man.walk(t, [[.2, 1.7], [0, .4], [0, -2.8]], { t0: 6.2, v: 1.15 }); man.root.position.y = man.root.position.z < 1 ? .14 : 0; lights.glows[0].position.set(man.root.position.x, 1, man.root.position.z + .35); lights.glows[0].intensity = 1.5 * k; door.rotation.y = -1.5 * open; lights.lamps[1].intensity = 30 * open; return { ...aim(cam, (t < 5 ? A : C)(t)), bounds: { c: [0, 1.5, 1], r: 9 }, expo: 1.6, bloom: .12 }; } };
  return t => { E.frame([view], t, { N: window.SAMPLES || 40 }); O.draw(t, cam, 0); };
}
