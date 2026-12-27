TOON.film({ shots: [
  { id: 'street', t0: 0, t1: 8, draw(S, t, u) { const k = TOON.ease.io(TOON.clamp((t - .8) / 6)), z = TOON.lerp(-660, 260, k), y = TOON.lerp(165, 470, k); S.camera({ x: TOON.lerp(-30, 10, k), y, z, look: [TOON.lerp(10, 0, k), TOON.lerp(210, 170, k), z + 900], fov: 44 }); TOON.sets.street(S); } },
  { id: 'tavern', t0: 8, t1: 12, cut: { type: 'iris', at: [1385, 570], to: [1015, 480] }, draw(S, t, u) { S.camera({ x: TOON.lerp(-14, 14, u), y: 158, z: TOON.lerp(-330, -290, u), look: [6, 142, 500], fov: 38 }); TOON.sets.tavern(S); } },
  { id: 'tavern2', t0: 12, t1: 16, cut: 'push', end: { type: 'iris', at: [1705, 540], small: 150 }, draw(S, t, u) { S.camera({ x: 70, y: 168, z: TOON.lerp(-60, -30, u), look: [70, 160, 500], fov: 40 }); TOON.sets.tavern(S, { night: 1, slate: ['TODAY', 'STILL STEW'] }); } },
] });
