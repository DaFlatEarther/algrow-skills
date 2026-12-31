// explainer starter: a small gearbox on a desk, opened in every way the kit knows. Copy it, put your own object in place of the gearbox.
// 0 closed | 1.2 cut open | 2.6 the gears turn, names | 6.4 closed | 7.2 taken apart | 10 back together | 11.4 glass
import { THREE, Engine, es, ease, seg, clamp } from '../engine.js'; import { Stage, desk, orbit, push, wide, cuts, PI } from '../explainer/stage.js';
import { block, bar, prism, minus, plus, part } from '../explainer/solid.js'; import { Cut, explode, glass, dissolve } from '../explainer/inside.js';
import { meshed, gearOutline, TurnArrow } from '../explainer/works.js'; import { Tags } from '../explainer/tags.js';
export const DUR = 14;
export async function init(canvas, layer) {
  await Tags.fonts(); const E = new Engine(canvas, { stencil: true }), G = new Stage(E); G.light({ k: .008, map: 4096 }); desk(G); const T = new Tags(layer, G);
  // ---- the object: closed solids only. Two gears with 12 and 20 teeth, size of a tooth .11, so their axes stand .11 * 32 / 2 = 1.76 apart
  const M = { paint: G.mat(0x1f6f78, .1, .34, { clearcoat: .5, clearcoatRoughness: .3 }), raw: G.mat(0x8e989f, .35, .62), brass: G.mat(0xe0b060, .85, .3), steel: G.mat(0x9fb2c4, .9, .28), bolt: G.mat(0x20272e, .5, .4) }, g = G.group(), m = .11, x1 = -1.0, x2 = .76, y = 1.45;
  const gear = (z, mat) => { const r = z * m / 2, spokes = z > 14 ? [0, 1, 2, 3, 4].map(i => bar([.68 * r * Math.cos(i * 1.2566), .68 * r * Math.sin(i * 1.2566), -1], [.68 * r * Math.cos(i * 1.2566), .68 * r * Math.sin(i * 1.2566), 1], r * .19, mat)) : []; return part(minus(prism(gearOutline(z, m), -.17, .17, mat), bar([0, 0, -1], [0, 0, 1], .13, mat), ...spokes)); };
  const holes = [x1, x2].map(x => bar([x, y, -2], [x, y, 2], .135, M.raw)), house = part(minus(block(0, 1.45, -.1, 4.3, 2.9, 1.0, M.paint), block(0, 1.45, .1, 3.96, 2.56, 1.06, M.raw), ...holes)), lid = part(minus(block(0, 1.45, .48, 4.3, 2.9, .16, M.paint), ...holes)); g.add(house, lid);
  const A = gear(12, M.brass), B = gear(20, M.steel), sa = part(bar([0, 0, -.72], [0, 0, .95], .125, M.steel)), sb = part(bar([0, 0, -.72], [0, 0, .72], .125, M.steel)); A.position.set(x1, y, .08); B.position.set(x2, y, .08); sa.position.set(x1, y, 0); sb.position.set(x2, y, 0); g.add(A, B, sa, sb);
  const bolts = [[-1.98, .17], [1.98, .17], [-1.98, 2.73], [1.98, 2.73]].map(([x, h]) => { const b = part(prism(Array.from({ length: 6 }, (_, i) => [.1 * Math.cos(i * PI / 3), .1 * Math.sin(i * PI / 3)]), 0, .1, M.bolt)); b.position.set(x, h, .56); g.add(b); return b; });
  // ---- the ways inside
  const cut = new Cut(G, { n: [0, 0, 1], at: 9, frame: g }).add(house, { color: 0xd8dde1, metal: .55, hatch: .014 }).add(lid, { color: 0xd8dde1, metal: .55, hatch: .014 }).add(sa, { color: 0xb9c8d6, metal: .7 }).add(sb, { color: 0xb9c8d6, metal: .7 }); bolts.forEach(b => cut.add(b, { color: 0x4a555f }));
  const X = explode([...bolts.map(o => ({ o, to: [0, 0, 4.1], from: 0, len: .5 })), { o: lid, to: [0, 0, 3.2], from: .15, len: .55 }, { o: A, to: [0, 0, 1.75], from: .35, len: .6 }, { o: B, to: [0, 0, 1.45], from: .4, len: .6 }, { o: sa, to: [0, 0, 2.3], from: .35, len: .6 }]);
  const shell = glass(house); g.add(shell); const ar = [[x1, .5, 0xffc83d], [x2, .8, 0xffc83d]].map(([x, r, c]) => { const a = new TurnArrow(G, g, { r, w: .028, color: c, a0: .9 }); a.group.position.set(x, y, .34); return a; });
  T.tag({ text: '12 teeth', at: [330, 250], pin: () => g.localToWorld(new THREE.Vector3(x1 - .3, y + .3, .26)), t0: 2.9, t1: 6.2 }).tag({ text: '20 teeth', at: [1610, 250], pin: () => g.localToWorld(new THREE.Vector3(x2 + .55, y + .6, .26)), t0: 3.3, t1: 6.2 }).tag({ text: 'Cover', at: [250, 860], pin: () => lid.localToWorld(new THREE.Vector3(-1.9, .5, .56)), t0: 8.5, t1: 10 });
  window.BOX = { G, g, A, B, cut, X, house, lid, all: [house, lid, A, B, sa, sb, ...bolts], m, z: [12, 20], d: x2 - x1, turn: 0 };
  // ---- one clock: everything is worked out from t
  const hold = cuts([6.6]), set = tt => { const t = hold.at(tt), a = 2.4 * PI * ease(seg(t, 2.4, 11)) , b = meshed(a, 12, 20), s = 9 - 8.45 * (t >= 1.2 && t < 6.6 ? 1 : 0), open = es(t, 1.2, 1.2) * (1 - es(t, 5.6, 1)); A.rotation.z = sa.rotation.z = a; B.rotation.z = sb.rotation.z = b; X(es(t, 7.2, 1.7) * (1 - es(t, 10, 1.4)));
    cut.set(t >= 1.2 && t < 6.6 ? .6 - .34 * open : s, !(t >= 1.2 && t < 6.6)); const k = es(t, 11.6, .8), hard = !dissolve(G, k); shell.set(k > 0 ? 1 : 0); shell.visible = !hard; house.visible = lid.visible = hard; bolts.forEach(o => { o.visible = hard; });
    ar[0].set(1.6 * es(t, 2.8, 1.2), t > 2.8 && t < 5.6 ? 1 : 0); ar[1].set(-1.3 * es(t, 2.8, 1.2), t > 2.8 && t < 5.6 ? 1 : 0); g.updateMatrixWorld(true); cut.update();
    if (t < 6.6) return G.shot(-.32 + orbit(t, 0, 6.6, 3), .2, 8.6 * push(t, 0, 6.6, 2), [0, 1.35, .2], { ap: .04 }); const u = es(t, 7.0, 2) * (1 - es(t, 10, 2)); return G.shot(.62 + .5 * u + orbit(t, 6.6, 14, 3), .28 + .06 * u, 9.2 + 1.9 * u, [.1 * u, 1.35, .3 + 1.2 * u], { ap: .045 }); };
  return t => { hold(t); E.frame([{ world: G.world, set, w: 1 }], t, { N: window.SAMPLES || 32 }); T.draw(t); };
}
