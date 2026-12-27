// "Look into a padlock" - proof film of the explainer mode. Voice 0.5 s after the start; every move sits on its word.
import { THREE, Engine, es, ease, seg, clamp, lerp, rail, aim } from '../engine.js'; import { Stage, desk, orbit, push, V, PI, wide, cuts } from '../explainer/stage.js'; import { padlock } from './padlock.js'; import { Tags, lit } from '../explainer/tags.js'; import { explode, glass, dissolve } from '../explainer/inside.js'; import { TurnArrow } from '../explainer/works.js';
export const DUR = 25.4;
export async function init(canvas, layer) {
  await Tags.fonts(); const E = new Engine(canvas, { stencil: true }), G = new Stage(E); G.light({ k: .007, glows: 1, map: 4096 }); desk(G); const P = padlock(G), T = new Tags(layer, G), Y = P.HY; window.G = G; window.DBG = null;
  // the line where all splits meet, just over the cut face; the arrow round the key
  const lineM = G.glow(0x4fe3ff, 2.4), line = G.box(P.g, lineM, P.SH, .072, .46, .013, .006, 1.3); line.castShadow = false; const lampIn = G.lights.glows[0]; lampIn.color.set(0xffe0b0); lampIn.distance = 2.2; lampIn.decay = 0;
  const arrow = new TurnArrow(G, P.g, { r: .64, w: .032, a0: .2 }); arrow.group.position.z = 1.72;
  const redK = lit(P.keyPins, 0xff4a12, .75, .3);
  const gl = [glass(P.low, { body: .1, rim: .85 })]; P.lo.add(gl[0]);
  const X = explode([{ o: P.hi, to: [0, 2.75, 0], from: 0, len: .5 }, ...[P.plug, P.shackle, P.key, P.back.o, ...P.balls, ...P.drivers, ...P.springs.map(s => s.o)].map(o => ({ o, to: [0, 1.3, 0], from: .16, len: .5 }))], { live: true });
  const X2 = explode([{ o: P.key, to: [0, 0, 1.5] }, { o: P.cam, to: [0, 0, -.3] }, { o: P.shackle, to: [0, 0, -1.5] }, { o: P.back.o, to: [-.35, 0, .1] }, { o: P.balls[0], to: [-.3, 0, -.3] }, { o: P.balls[1], to: [.3, 0, -.3] }, ...P.keyPins.map((o, i) => ({ o, to: [.38, 0, 0] })), ...P.drivers.map(o => ({ o, to: [.66, 0, 0] })), ...P.springs.map(s => ({ o: s.o, to: [.98, 0, 0] }))].map(p => ({ ...p, from: .42, len: .58 })), { live: true });
  const inR = rail([{ t: -.6, p: [2.9, 6.6, 5.0], l: [.1, .3, -.95], fov: 32 }, { t: .8, p: [1.8, 4.6, 5.2], l: [.05, .42, -.35], fov: 32 }, { t: 1.65, p: [.2, .95, 3.2], l: [0, .54, .9], fov: 38 }, { t: 2.25, p: [-.13, .55, 1.32], l: [-.1, .53, .2], fov: 58 }, { t: 2.9, p: [-.185, .545, 1.03], l: [-.1, .527, .2], fov: 66 }, { t: 4.6, p: [-.19, .545, .97], l: [-.085, .527, .2], fov: 66 }]);
  const v = (a, b, w = .3) => es(t0, a, w) * (1 - es(t0, b - w, w)); let t0 = 0;
  const hold = cuts([4.25, 10.95, 15.45, 16.8, 20.2]);
  const set = tt => { const t = hold.at(tt); t0 = t; const d = window.DBG;
    // ---- the machine
    const kIn = t < 20.2 ? ease(seg(t, 11.15, 2.15)) * .999 + (t > 13.3 ? .001 : 0) : 1, turn = PI / 2 * ease(seg(t, 15.55, 2.0)) * (1 - es(t, 20.6, .9)), pop = seg(t, 18.72, .5), open = (pop <= 0 ? 0 : 1 - Math.exp(-7 * pop) * Math.cos(9 * pop)) * (1 - es(t, 20.5, 1)), out = es(t, 20.25, 1.7) * (1 - es(t, 22.3, 1.55));
    const slice = t < 4.25 ? 9 : t < 20.2 ? lerp(Y + .02, 0, ease(seg(t, 4.3, 1.15))) : 0, play = t > 9.5 && t < 10.95 ? .045 * Math.sin((t - 9.5) * 13) * es(t, 9.5, .2) * (1 - es(t, 10.7, .25)) : 0;
    P.pose(d && d.pose ? d.pose : { k: t < 11 ? 0 : kIn, turn, open, slice, play }); const fin = t >= 20.2; if (fin && !(d && d.pose)) { P.cover(); P.pcut.set(9, true); }
    const xo = d && d.out !== undefined ? d.out : out; if (xo > 0) { X(xo); X2(xo); } P.g.updateMatrixWorld(true); const gk = d && d.glass !== undefined ? d.glass : es(t, 23.95, .6), hard = !dissolve(G, gk); gl[0].set(gk > 0 ? 1 : 0); gl[0].visible = !hard; P.lo.children[0].visible = hard; if (P.hi.visible) P.hi.visible = hard; P.cut.rimOn = P.top.rimOn = t < 20.2 ? 1 : es(xo, .0, .12); [P.cut, P.pcut, P.top].forEach(c => c.update());
    // ---- light on what is named
    const on = t < 11 ? v(8.35, 10.95) : t < 15.45 ? v(13.25, 15.45) : v(21.3, 22.55); line.visible = on > .01; line.position.set(P.SH + (t > 20 ? .53 * es(xo, .6, .4) : 0), t > 20 ? 1.3 + .005 : .072, .46); line.scale.z = Math.max(.01, on);  redK(t < 4.25 ? .35 * es(t, 2.5, .6) : 0); lampIn.position.set(-.17, Y + .03, 1.12); lampIn.intensity = t < 4.25 ? .5 * es(t, 1.9, .6) : 0; arrow.set(turn * 1.5, t > 15.6 && t < 16.85 ? 1 : 0);
    if (d && d.shot) return G.shot(...d.shot, d.o || {});
    // ---- the camera
    if (t < 4.25) { const k = inR(t), q = aim(G.cam, k), D = Math.max(.02, Math.hypot(k.p[0], k.p[1] - Y, k.p[2] - 1.1)); G.cam.near = clamp(D * .06, .004, .05); return { ...q, focus: t < 2.3 ? Math.max(.35, Math.hypot(k.p[0], k.p[1] - Y, k.p[2] - .9)) : .42, ap: lerp(.05, .0035, es(t, .6, 1.6)), expo: 1.22, bounds: { c: [0, 1, 0], r: lerp(9, 2.6, es(t, .8, 1)) }, bloom: .07, vig: .5, sat: 1.05, bth: 1.1 }; }
    if (t < 10.95) { const k = es(t, 4.3, 3.2); return G.shot(.52 - .4 * k + orbit(t, 4.25, 10.95, 2.2), lerp(.62, 1.02, k), lerp(8.2, 4.35, k) * push(t, 7.4, 10.95, 1.8), [lerp(0, .28, k), Y, lerp(-.5, .42, k)], { ap: lerp(.05, .035, k), r: 9 }); }
    if (t < 15.45) { const k = wide(t, 10.95, 15.45); return G.shot(-.62 + .42 * k, lerp(.72, .98, k), lerp(5.4, 3.5, k), [lerp(.1, .3, k), Y, lerp(.75, .5, k)], { ap: .035, r: 9 }); }
    if (t < 16.8) return G.shot(.78 + orbit(t, 15.45, 16.8, 5), .5, 5.6 * push(t, 15.45, 16.8, 4), [.05, Y - .02, .75], { ap: .04, r: 9 });
    if (t < 20.2) { const k = es(t, 17.5, 2.4); return G.shot(-.3 + orbit(t, 16.8, 20.2, 4), lerp(.98, .84, k), lerp(3.7, 8.4, k), [0, Y, lerp(-.62, -.62, k)], { ap: lerp(.035, .05, k), r: 9 }); }
    { const k = es(t, 22.3, 2.2); return G.shot(.72 - .34 * wide(t, 20.2, 25.4), lerp(.46, .74, k), lerp(9.4, 7.0, k), [lerp(.3, .0, k), lerp(1.55, .55, k), lerp(.1, -.35, k)], { ap: .045, r: 9 }); } };
  // ---- the names
  const at = P.at, kp = P.keyPins, dr = P.drivers, sp = P.springs;
  T.tag({ text: 'Key pin', at: [190, 300], pin: () => at(kp[1], [.1, .06, 0]), t0: 5.75, t1: 8.05 }).tag({ text: 'Driver pin', at: [1610, 170], pin: () => at(dr[0 + 4], [.15, .06, 0]), t0: 6.05, t1: 8.05 }).tag({ text: 'Spring', at: [1650, 400], pin: () => at(P.g, [.8, .05, P.PZ[2]]), t0: 7.35, t1: 9.75 }).tag({ text: 'Plug', at: [170, 300], pin: () => at(P.g, [-.24, .01, .3]), t0: 8.5, t1: 10.85 });
  T.tag({ text: 'Shear line', at: [1720, 170], pin: () => at(P.g, [P.SH, .075, -.12]), t0: 13.45, t1: 15.4 }); T.tag({ text: 'Steel balls', at: [1690, 120], pin: () => at(P.balls[1], [0, .13, 0]), t0: 16.95, t1: 19.0 });
  T.tag({ text: 'Cam', at: [230, 210], pin: () => at(P.g, [-.2, .35, -.72]), t0: 17.3, t1: 19.0 });
  T.tag({ text: 'Shackle', at: [1610, 190], pin: () => at(P.shackle, [P.LX * .72, .1, -2.2]), t0: 21.0, t1: 22.6 }).tag({ text: 'Pins and springs', at: [1590, 560], pin: () => at(sp[2].o, [0, .2, 0]), t0: 21.15, t1: 22.6 }).tag({ text: 'Plug', at: [230, 470], pin: () => at(P.plug, [-.2, .1, .85]), t0: 21.3, t1: 22.6 }).tag({ text: 'Key', at: [200, 880], pin: () => at(P.key, [-.3, .05, 1.72]), t0: 21.45, t1: 22.6 });
  return t => { hold(t); E.frame([{ world: G.world, w: 1, set }], t, { N: window.SAMPLES || 40 }); T.draw(t); };
}
