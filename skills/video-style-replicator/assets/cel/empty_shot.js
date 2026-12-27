// one figure in the test meadow. Times: seconds since the shot began, places: metres
SHOTS.push({ id: 's01', set: 'meadow', time: 'day', dur: 4, cam: CAM.push('wide', { to: .9 }),
  draw(S, t) { S.actor('test_figure', [0, 0, 0], { t }, { ry: .3 }); S.actor('test_ball', [1.25, 0, .4], { t }); S.actor('test_box', [-.9, 0, .5], {}, { ry: .5 }); } });
SHOTS.push({ id: 's02', set: 'meadow', time: 'day', dur: 2, cam: CAM.push('close', { to: .94 }), draw(S, t) { S.actor('test_figure', [0, 0, 0], { t }, { ry: .3 }); S.actor('test_ball', [1.25, 0, .4], { t }); } });
SHOTS.push({ id: 's03', set: 'meadow', time: 'evening', dur: 2, cam: CAM.push('low', { to: .94 }), draw(S, t) { S.actor('test_figure', [0, 0, 0], { t }, { ry: .3 }); S.actor('test_ball', [1.25, 0, .4], { t }); S.actor('test_box', [-.9, 0, .5], {}, { ry: .5 }); } });
