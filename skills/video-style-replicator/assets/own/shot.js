// EXAMPLE, to be deleted: a body that walks over a line. T = seconds inside the shot
SHOTS.push({ id: 's01', dur: 4, draw(ctx, E) { HAND.line(ctx, Array.from({ length: 60 }, (_, i) => [i * 33, 800 + 6 * Math.sin(i * .4)]), 7); HAND.walker(ctx, 300, 800, E.T); } });
