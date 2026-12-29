/* EXAMPLES of techniques, three shots in grey. DELETE THEM: this is not your style. They show how a line, a body and a light are made; how they should look, the reference says.
   1 a line that varies: its weight, its swelling, hatching, a shape with and without a line   2 a body that walks, stops and shows something   3 a place with light: a room in perspective, a window, one lamp */
const walk = TOON.act('plain', [{ t: 0, do: 'walk', to: 190 }, { t: 2.4, do: 'point' }]);      // the score of the actor, made once; walk(t) = how the body stands at that second
TOON.film({ look: TOON.look, shots: [
  { id: 'line', t0: 0, t1: 3, draw(S, t, u) {
    S.camera({ x: 0, y: 150, z: -600, look: [0, 150, 0], fov: 40 }); S.sky({ top: '#d0d0d0', bottom: '#e8e8e8', horizon: 540 });
    S.card('lines', [0, 60, 0], K => {
      [.4, .8, 1.2, 1.8].forEach((w, i) => K.stroke([[-250, -190 + i * 34], [-190, -200 + i * 34], [-120, -182 + i * 34], [-40, -192 + i * 34]], { w, seed: i, smooth: true }));      // w = weight: 1 is the outline of the look
      K.shape([[30, -80], [70, -190], [160, -200], [200, -110], [130, -60]], { smooth: true, fill: '#b8b8b8', shade: { side: 'r', share: .3 }, hatch: { side: 'r', gap: 6, share: .3, always: true }, seed: 9 });
      K.shape([[230, -80], [250, -180], [320, -190], [330, -90]], { smooth: true, fill: '#8c8c8c', line: false, seed: 11 });                                                            // the same thing without a line
    }, { bounds: [-270, -230, 620, 260] });
  } },
  { id: 'walk', t0: 3, t1: 7, draw(S, t, u) {
    S.camera({ x: TOON.lerp(-20, 20, u), y: 120, z: -420, look: [0, 95, 200], fov: 40 }); S.sky({ top: '#c4c4c4', bottom: '#e4e4e4', horizon: 520 }); S.floor({ fill: '#b0b0b0', marks: 'tiles', name: 'ground' });
    S.actor('plain', [-150, 150], walk(t));                                                    // the shadow on the ground comes with the actor
  } },
  { id: 'light', t0: 7, t1: 10, draw(S, t, u) {
    S.camera({ x: TOON.lerp(-40, 40, u), y: 150, z: -420, look: [0, 130, 300], fov: 44 });
    S.face([[-300, 300, 500], [300, 300, 500], [300, 0, 500], [-300, 0, 500]], { name: 'back', fill: '#a8a8a8' });
    S.face([[-300, 300, -300], [-300, 300, 500], [-300, 0, 500], [-300, 0, -300]], { name: 'left', fill: '#8e8e8e' });
    S.face([[300, 300, 500], [300, 300, -300], [300, 0, -300], [300, 0, 500]], { name: 'right', fill: '#9a9a9a' }); S.face([[-300, 300, -300], [300, 300, -300], [300, 300, 500], [-300, 300, 500]], { name: 'ceiling', fill: '#b8b8b8' });
    S.floor({ fill: '#989898', marks: 'boards', board: 40, x0: -300, x1: 300, z0: -300, z1: 500, name: 'boards' });
    S.card('window', [120, 110, 498], K => K.rect(-60, -130, 120, 130, { fill: '#f0f0f0' })); S.box([-120, 0, 260], [160, 74, 70], { all: { fill: '#7c7c7c', auto: true } });
    S.beam([[60, 240, 498], [180, 240, 498], [90, 0, 120], [-90, 0, 120]], '#ffffff', .25); S.night('#202020', .35, [[[120, 175, 498], 260]]); S.actor('plain', [40, 330], { t, dir: -1 });
  } },
] });
