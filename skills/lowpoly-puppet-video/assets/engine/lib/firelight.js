// (round 10, helper B) Firelight helpers for the night sets that went back to their round-8 light (camp, road camp, night
// road, clearing). Used only by those sets.
//
//   falloff(L, { P, src, c3, k })   -> adds tintDir / tintSpan / tintAtU (lib/core.js, round 10) to a round-8 world.light()
//                                     result whose tintA is the cool far side and tintB the warm near side: a soft
//                                     warm-to-cool falloff ACROSS the figure toward the fire or lantern instead of one flat
//                                     tint per half. P = the figure's chest point (three), src = the light (three), k = how
//                                     much the light reaches the figure (0..1). The line runs mostly across (the face keeps
//                                     the side-to-side mix it always had), tipped down toward a low flame by a third at most.
//   shapedFlames(W, fx, { seed, at, scale, n })
//                                  -> a campfire drawn as a cartoon fire: a hot pale core, a yellow middle and an orange
//                                     outer flame made of a few shaped tongues (pointed, leaning together, now and then a
//                                     lick torn off the top), n different drawings changed on twos (12 a second, never the
//                                     same drawing twice running). at = the flame base (three coordinates). Returns
//                                     { group, update(t, camera, k) } (k scales the whole flame, the per-shot fire strength).
import { THREE, rng } from './core.js';
import { V, MB, EM } from './lowpoly.js';

export function falloff(L, { P, src, c3, k = 1 }) {
  if (!src || k < 0.04) return L;
  const pn = P.clone().project(c3), qn = src.clone().project(c3);
  let dx = (qn.x - pn.x) * (c3.aspect || 16 / 9), dy = -(qn.y - pn.y);
  if (Math.abs(dx) < 0.02) dx = dx < 0 ? -0.05 : 0.05;
  const m = Math.hypot(dx, dy) || 1; dx /= m; dy = Math.max(-0.35, Math.min(0.35, dy / m));
  return Object.assign(L, { tintDir: [dx, dy], tintSpan: 2.3 - 0.4 * Math.min(1, k), tintAtU: 2.3 });
}

// one flame layer: a row of tongues over a rounded base, sheared so the tips lean; returns nothing (adds polys to b)
function tongueLayer(b, tongues, W, y, lean, base = 0.12, n = 36) {
  const xs = Array.from({ length: n + 1 }, (_, i) => -W + (2 * W * i) / n);
  const top = (x) => { let v = 0; for (const [c, h, w, p] of tongues) { const t = Math.abs(x - c) / w; if (t < 1) v = Math.max(v, h * (1 - t) ** p); } return v; };
  const bot = (x) => { const t = Math.min(1, Math.abs(x) / W); return -base * Math.sqrt(Math.max(0, 1 - t * t)); };
  const sh = (x, z) => x + lean * Math.max(0, z) ** 1.6;
  for (let i = 0; i < n; i++) { const a = xs[i], c = xs[i + 1], ta = top(a), tc = top(c), ba = bot(a), bc = bot(c); if (ta <= ba + 1e-4 && tc <= bc + 1e-4) continue;
    const za = Math.max(ta, ba), zc = Math.max(tc, bc);
    b.poly([V(sh(a, ba), y, ba), V(sh(c, bc), y, bc), V(sh(c, zc), y, zc), V(sh(a, za), y, za)], 0, 0); }
}
// a torn-off lick: a small teardrop above the flame
function lick(b, x, z, h, w, y, lean) {
  const pts = [[0, 0], [0.5, 0.22], [0.42, 0.55], [0.12, 0.85], [0, 1], [-0.16, 0.7], [-0.45, 0.4], [-0.38, 0.16]].map(([u, v]) => V(x + u * w + lean * (z + v * h) ** 1.6 * 0.6, y, z + v * h));
  b.poly(pts, 0, 0);
}

export function shapedFlames(W, fx, { seed = 1, at = [0, 0.12, 0], scale = 1, n = 8 } = {}) {
  const group = new THREE.Group(); group.position.set(...at); fx.add(group);
  const drawings = [];
  for (let d = 0; d < n; d++) {
    const R = rng(seed * 131 + d * 17 + 3), U = (a, c) => a + (c - a) * R();
    const lean = U(-0.22, 0.22), g = new THREE.Group();
    // the outer flame: a tall middle tongue, two medium ones, two short outer ones (positions and heights per drawing)
    const outer = [[U(-0.06, 0.06), U(0.95, 1.18), U(0.2, 0.26), U(1.5, 1.9)], [U(-0.26, -0.16), U(0.58, 0.82), U(0.17, 0.22), U(1.4, 1.8)], [U(0.15, 0.26), U(0.55, 0.8), U(0.17, 0.22), U(1.4, 1.8)],
      [U(-0.4, -0.32), U(0.28, 0.45), U(0.12, 0.16), 1.3], [U(0.32, 0.4), U(0.3, 0.46), U(0.12, 0.16), 1.3]];
    if (R() < 0.5) outer.push([U(-0.1, 0.12), U(0.7, 0.9), 0.12, 1.7]);
    const mid = [[outer[0][0] * 0.8 + U(-0.03, 0.03), outer[0][1] * U(0.62, 0.72), 0.17, 1.5], [outer[1][0] * 0.7, outer[1][1] * U(0.6, 0.72), 0.14, 1.5], [outer[2][0] * 0.7, outer[2][1] * U(0.6, 0.72), 0.14, 1.5]];
    const core = [[U(-0.04, 0.04), U(0.3, 0.4), 0.11, 1.4], [U(-0.12, -0.07), U(0.16, 0.24), 0.07, 1.2], [U(0.07, 0.12), U(0.16, 0.25), 0.07, 1.2]];
    const layer = (tg, Wd, y, col, gk, k, extra) => { const b = new MB(seed + d); tongueLayer(b, tg, Wd, y, lean); if (extra) extra(b); const m = W.mesh(b, [EM(col, k, { gk })]); g.add(m); };
    layer(outer, 0.46, 0, '#ff6a28', 0.85, 1, (b) => { if (R() < 0.7) lick(b, U(-0.12, 0.14), U(1.08, 1.25), U(0.16, 0.24), U(0.07, 0.1), 0, lean); if (R() < 0.35) lick(b, U(-0.3, 0.3), U(0.85, 1.0), 0.13, 0.06, 0, lean); });
    layer(mid, 0.36, -0.04, '#ffa036', 0.75, 0.95);
    layer(core, 0.2, -0.08, '#ffe4a0', 0.7, 0.9);
    g.visible = false; group.add(g); drawings.push(g);
  }
  const seq = (m) => { let i = 0; for (let k = 0; k <= m; k++) i = (i + 1 + Math.floor(rng(seed * 977 + k * 31)() * (n - 1))) % n; return i; };
  let cur = -1;
  return {
    group,
    update(t, camera, k = 1) {
      const n2 = Math.max(0, Math.floor(t * 12 + 1e-6)), i = seq(n2), fr = rng(n2 * 7 + 3 + seed);
      if (i !== cur) { drawings.forEach((g, j) => { g.visible = j === i; }); cur = i; }
      const s = scale * k * (0.94 + 0.12 * fr());
      group.scale.set(s, s * (0.95 + 0.1 * fr()), s);
      group.rotation.y = Math.atan2(camera.position.x - group.position.x, camera.position.z - group.position.z);
    },
  };
}
