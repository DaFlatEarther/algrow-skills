// DELETE, NOT YOUR STYLE. A walk with whole steps: ACT.go gives the place, the direction and the state; legH must be that of the body, or the feet slide
SHOTS.push({ id: 's01', set: 'outside', time: 'day', cam: CAM.push('wide', { to: .90, slide: [-.5, 0, 0] }), draw(S, t) {
  const w = ACT.go(t, [1.9, 0, .1], [-1.1, 0, .1], { t0: -.3, speed: .95, legH: LEG }); S.actor('figure', w.p, { ...w.st, headTurn: [14, 0, 0], face: { mood: 'calm' } }, { ry: w.ry }); } });
// the camera travels with the body and keeps its distance; the look goes from the way to the tree
{ const go = t => ACT.go(t, [1.2, 0, .1], [-1.8, 0, .1], { t0: -.6, speed: .95, legH: LEG });
SHOTS.push({ id: 's02', set: 'outside', time: 'day', cam: CAM.follow({ p: [-1.15, 1.42, 2.15], l: [.60, 1.18, .1], fov: 33, ap: .012 }, t => go(t).p), draw(S, t) {
  const w = go(t), k = S.ease(t, .9, .6); S.actor('figure', w.p, { ...w.st, headTurn: [mixN(4, 38, k), -3 * k, 0], face: { mood: 'calm', to: 'happy', k } }, { ry: w.ry }); } }); }
// same place, other light: only `time` changes. Sitting: place = the floor under the hips, seat = the height of the wall
SHOTS.push({ id: 's06', set: 'outside', time: 'evening', cam: CAM.push('seat', { to: .93 }), draw(S, t) { const p = S.place('seat');
  S.actor('figure', [p[0], 0, p[2] + .10], ACT.keys(t, [[0, { act: 'sit', seat: p[1], slump: 8, arms: 'knee', headTurn: [-30, 0, 0], face: { mood: 'calm' } }], [.9, { act: 'sit', seat: p[1], slump: 2, arms: 'knee', headTurn: [-6, -6, 4], face: { mood: 'happy', lid: .5 } }, { dur: .6 }]])); } });
