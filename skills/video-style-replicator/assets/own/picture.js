// EXAMPLE of a manner, grey, to be replaced: this file says how a ground, a line and a body are made in YOUR channel, with the numbers you measured. Then shots/*.js use it.
// Write the ground first, then ONE line, then ONE body, and lay each still beside theirs before you go on.
const HAND = {
  ground(ctx, E) { ctx.fillStyle = '#c8c8c8'; ctx.fillRect(0, 0, E.W, E.H); const R = E.rnd(3); ctx.fillStyle = 'rgba(0,0,0,.05)'; for (let i = 0; i < 1400; i++) ctx.fillRect(R() * E.W, R() * E.H, 2, 2); },
  // a line that swells and thins: many short pieces, the width is a function of the place on the line, never of the time
  line(ctx, p, w, seed = 1) { ctx.lineCap = 'round'; ctx.strokeStyle = '#202020'; for (let i = 1; i < p.length; i++) { ctx.lineWidth = w * (1 + .45 * Math.sin(i * .7 + seed * 2.1)); ctx.beginPath(); ctx.moveTo(...p[i - 1]); ctx.lineTo(...p[i]); ctx.stroke(); } },
  // a body that walks: two bones a leg, the foot stands still on the ground while the hips go on
  walker(ctx, x0, y, T, k = 1) {
    const step = 150 * k, n = T * 1.6, x = x0 + n * step; ctx.save();
    for (const s of [0, 1]) { const m = (n + s) / 2, j = Math.floor(m), f = m - j, on = f < .5, fx = x0 + (2 * j - s + .5 + (on ? 0 : 2 * ((f - .5) * 2) ** 1.2)) * step, fy = y - (on ? 0 : Math.sin((f - .5) * 2 * Math.PI) * 40 * k), hx = x, hy = y - 200 * k, d = Math.hypot(fx - hx, fy - hy), b = Math.sqrt(Math.max(0, (108 * k) ** 2 - d * d / 4)), kx = (fx + hx) / 2 + b * (hy - fy) / d * -1, ky = (fy + hy) / 2 + b * (fx - hx) / d * .2; HAND.line(ctx, [[hx, hy], [kx, ky], [fx, fy], [fx + 34 * k, fy]], 12 * k, s); }
    HAND.line(ctx, [[x, y - 200 * k], [x + 4, y - 270 * k], [x + 6, y - 340 * k]], 14 * k, 3); ctx.fillStyle = '#8a8a8a'; ctx.beginPath(); ctx.arc(x + 8 * k, y - 395 * k, 52 * k, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore();
  },
};
window.picture = (ctx, t, E) => { HAND.ground(ctx, E); const s = SHOTS.find(q => q.id === E.shot); if (s) s.draw(ctx, E); };
