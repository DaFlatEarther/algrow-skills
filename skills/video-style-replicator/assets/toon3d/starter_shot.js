// one figure walks through the test room and stops. Times: seconds since the shot began, places: metres, figures: cm
(() => {
  const who = 'hero', go = TOON.act(who, [{ t: .1, do: 'walk', to: 170 }, { t: 2.9, ex: 'smug', look: [200, -150] }], { ex: 'neutral', dir: 1, x: 0, twos: false });
  SHOTS.push({ id: 's01', set: 'room', time: 'morning', dur: 4, cam: CAM.push('wide', { to: .94 }),
    draw(S, t) { const st = go(t); S.actor(who, S.walk([-1.3, 0, -.3], [1, 0, 0], st.x), st); S.actor('partner', [-1.45, 0, -1.55], { t, pose: 'stand', dir: 1 }); } });
})();
