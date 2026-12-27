// EXAMPLES, four shots in grey. Delete them. Everything is a function of t; places in metres; a person looks to +z, ry turns it.
(() => {
  // a body that walks: the score is made once, the feet do not slide because the walk itself says where the body is
  const go = CAST.act([{ t: 0, do: 'walk', to: 2.4, speed: 1.1 }, { t: 2.6, pose: 'wave', o: { size: .6 }, ex: 'smile' }], { who: 'long' });
  SHOTS.push({ id: 's01', set: 'grey_room', time: 'morning', cam: CAM.push('wide', { to: .95 }), draw(S, t) { S.actor('long', [-1.6, 0, -.4], go(t), { ry: Math.PI / 2 }); S.actor('short', [1.6, 0, -1.6], { t: t + 1.4, pose: 'stand', ex: 'calm' }, { ry: -.4 }); } });
  // a place with light: the same room and the same people, another hour
  SHOTS.push({ id: 's02', set: 'grey_room', time: 'evening', cam: CAM.push('low', { to: .95 }), draw(S, t) { S.actor('long', [.4, 0, -.8], { t, pose: 'stand', ex: 'calm' }, { ry: .5 }); S.actor('short', [-.6, 0, -1], { t: t + 1.4, pose: 'stand' }, { ry: .2 }); } });
  // a line that varies: the same ball with no line, the line of the look, twice the line
  SHOTS.push({ id: 's03', set: 'meadow', time: 'day', cam: CAM.push('wide', { to: .9 }), draw(S, t) { [0, 1, 2].forEach(k => { const b = S.mesh('ball' + k, (T, G) => G.mesh(new T.SphereGeometry(.4, 48, 32), G.fig('#b0b0b0', { line: k, shade: '#707070' }))); b.position.set(k * 1.1 - 1.1, .4, 0); }); } });
  SHOTS.push({ id: 's04', set: 'grey_room', time: 'morning', cam: CAM.push('near', { to: .95 }), draw(S, t) { S.actor('long', [0, 0, -.6], { t, pose: 'stand', ex: t > 1.4 ? 'surprised' : 'calm', look: [t > 1.4 ? .6 : 0, 0] }, { ry: .2 }); } });
})();
