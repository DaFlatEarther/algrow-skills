// s18  monter aussi vite.   three shareholders, one after the other, 1.28 s
(function () {
  const { io, lerp, strip } = EH;
  const mk = (n, a, ph, rate, dir, more) => TOON.act(n, [{ t: 0, do: 'sit', o: { yaw: 12 * dir } }, { t: a, do: 'clap', o: { ph, rate }, dur: .42, dir }, { t: a + .5, ex: 'proud' }, ...more], { pose: 'sit', o: { yaw: 12 * dir }, ex: 'shocked', dir });
  const A = { sh1: mk('sh1', .02, 0, 3.1, -1, []), sh2: mk('sh2', .17, 1.6, 3.5, 1, []), sh3: mk('sh3', .32, 3.1, 2.8, 1, [{ t: .66, arms: { R: { b: [12, -15], hand: 'point', rot: -118, el: 1, fl: 1, front: 3 } }, armDur: .3, ex: 'sad' }]) };
  SHOTS.push({ id: 's18', set: 'office', time: 'morning', cam: CAM.push({ p: [-2.2, 1.3, -6.62], l: [-2.34, 1.16, -4.2], fov: 44, focus: 'l', ap: .006 }, { to: .96 }),
    draw(S, t) {
      for (const [n, i] of [['sh1', 1], ['sh2', 2], ['sh3', 3]]) S.actor(n, 'share' + i, A[n](t), { up: 17 * EH.soft((t - [.02, .17, .32][i - 1]) / .36) - 2.5 * Math.sin(EH.cl((t - [.02, .17, .32][i - 1] - .3) / .3) * Math.PI) });
      [[-2.02, 1.78, -5.05, 13, 2.6, 0], [-2.47, 2.0, -5.2, 10, 2.1, 2.2], [-1.44, 2.1, -4.9, 9, 2, 4]].forEach(([x, y, z, l, w, s], i) => S.card('strip' + i, [x + .05 * Math.sin(t * 3.4 + s), y - .62 * t - .03 * Math.sin(t * 6.8 + s), z], (K, c) => { c.rotate(.5 * Math.sin(t * 3.4 + s + 1.2) + s); strip(c, l, w, t * .55 + s, s); }, { bounds: [-10, -10, 10, 10], contact: 0 }));
    } });
})();
