// ink.js - the drawing of the hit picture: torn rays from the point of contact, wide pale wedges, splashes, a star on the point. One canvas, three separate masks:
//   red = rays (behind people and rock)   green = wide wedges, a second tone of the ground (behind everything)   blue = the star and the ring round it (over everything)
const rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
export function paintInk(ctx, W, H, [cx, cy], seed = 1, rays = 1) {
  const R = rnd(seed * 97 + 13), far = Math.hypot(Math.max(cx, W - cx), Math.max(cy, H - cy)) * 1.05, u = H / 1080; ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
  const P = (a, r, o = 0) => [cx + Math.cos(a) * r - Math.sin(a) * o, cy + Math.sin(a) * r + Math.cos(a) * o];
  // wide wedges
  ctx.fillStyle = '#0f0'; for (let i = 0; i < 7; i++) { const a = (i + R() * .7) / 7 * Math.PI * 2, w = .06 + R() * .14; ctx.beginPath(); ctx.moveTo(...P(a, 40 * u)); ctx.lineTo(...P(a - w, far)); for (let k = 1; k < 5; k++) ctx.lineTo(...P(a - w + 2 * w * k / 5 + (R() - .5) * .03, far * (.8 + R() * .3))); ctx.lineTo(...P(a + w, far)); ctx.fill(); }
  // torn rays: thin at the point, broad and split outside, a few with a broken edge like a dry brush
  ctx.fillStyle = '#f00'; const n = Math.round(64 * rays); for (let i = 0; i < n; i++) {
    const a = (i + (R() - .5) * 1.3) / n * Math.PI * 2, big = R() < .3, r0 = (50 + R() * R() * 330) * u, r1 = far * (big ? .75 + R() * .5 : .28 + R() * .6), w = (big ? 15 + R() * 22 : 3 + R() * 8) * u, pk = .45 + R() * .35, m = big ? 8 : 5, A = [], B = [];
    for (let k = 0; k <= m; k++) { const s = k / m, r = r0 + (r1 - r0) * s, h = w * (s < pk ? Math.pow(s / pk, 1.15) : Math.pow((1 - s) / (1 - pk), .8)); const j = big ? (R() - .5) * w * .55 * (k && k < m ? 1 : 0) : 0; A.push(P(a, r, h + j)); if (big && k && k < m) { const q = P(a, r + (r1 - r0) / m * .28 * R(), h + j - w * .5 * R()); A.push(q); } B.push(P(a, r, -h + j * .4)); }
    ctx.beginPath(); [...A, ...B.reverse()].forEach((p, k) => k ? ctx.lineTo(...p) : ctx.moveTo(...p)); ctx.fill();
    if (big) for (let k = 0; k < 2; k++) { const o = (R() < .5 ? -1 : 1) * w * (1.2 + R() * .8), q = .35 + R() * .3, e = q + .15 + R() * .25; ctx.beginPath(); ctx.moveTo(...P(a, r0 + (r1 - r0) * q, o)); ctx.lineTo(...P(a, r0 + (r1 - r0) * (q + e) / 2, o + w * .16)); ctx.lineTo(...P(a, r0 + (r1 - r0) * e, o)); ctx.lineTo(...P(a, r0 + (r1 - r0) * (q + e) / 2, o - w * .12)); ctx.fill(); }
  }
  for (let i = 0; i < 46; i++) { const a = R() * Math.PI * 2, r = (170 + R() * 700) * u, s = (2 + R() * R() * 12) * u, p = P(a, r); ctx.beginPath(); ctx.ellipse(p[0], p[1], s * (1 + R() * 1.8), s * .6, a, 0, 7); ctx.fill(); }
  // the star
  ctx.fillStyle = '#00f'; ctx.beginPath(); const k = 9; for (let i = 0; i < k * 2; i++) { const a = i / (k * 2) * Math.PI * 2 + .2 + (R() - .5) * .12, r = (i % 2 ? 20 + R() * 9 : 74 + R() * 64) * u, p = P(a, r); i ? ctx.lineTo(...p) : ctx.moveTo(...p); } ctx.fill();
  ctx.globalCompositeOperation = 'source-over'; return ctx.canvas;
}
