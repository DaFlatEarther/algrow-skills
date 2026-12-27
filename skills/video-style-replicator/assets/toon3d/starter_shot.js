// EXAMPLE, delete it: this is not your style. One grey figure walks through the test room and stops; the light comes through the window. Times: seconds since the shot began, places: metres, figures: cm
(() => {
  TOON.puppet.add('plain', { hero: true, skin: '#d8d8d8', hairC: '#505050', top: '#9a9a9a', pants: '#5c5c5c', shoe: '#303030' });      // all measures of a body: DIM in cast/00_puppet.js. Take them from the reference
  const go = TOON.act('plain', [{ t: .1, do: 'walk', to: 170 }, { t: 2.9, ex: 'browup', look: [200, -150] }], { ex: 'neutral', dir: 1, x: 0, twos: false });
  SHOTS.push({ id: 's01', set: 'room', time: 'morning', dur: 4, cam: CAM.push('wide', { to: .94 }),
    draw(S, t) { const st = go(t); S.actor('plain', S.walk([-1.3, 0, -.3], [1, 0, 0], st.x), st); } });
})();
