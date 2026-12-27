// E: small helpers for my shots (loaded before E_s*.js)
(function () {
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, soft = x => { x = cl(x); return x * x * x * (x * (x * 6 - 15) + 10); }, io = (t, a, d) => soft((t - a) / d), mix3 = (a, b, k) => a.map((x, i) => lerp(x, b[i], k)), INK = '#26106b';
  // a point of the room -> cm in the plane of a figure that stands at pos (x right, up negative): so a drawn hand meets a 3D thing
  const cm = (S, pos, q) => { const a = S.at(pos), b = S.at(q); return [(b.X - a.X) / a.px, (b.Y - a.Y) / a.px]; };
  // along the screen plane of a figure: cm right, cm up -> point of the room
  const off = (S, pos, x, up, toward = 0) => [pos[0] + S.right.x * x / 100 + S.back.x * toward, pos[1] + up / 100, pos[2] + S.right.z * x / 100 + S.back.z * toward];
  const blob = (c, x, y, r, col, a) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, col); g.addColorStop(1, 'rgba(0,0,0,0)'); c.save(); c.globalAlpha *= a; c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); c.restore(); };
  // the red dot of the laser on a wall
  const dot = (S, p, r = 1.5) => S.card('dot', p, (K, c) => { const g = c.createRadialGradient(0, 0, 0, 0, 0, r * 3.6); g.addColorStop(0, 'rgba(255,40,64,.95)'); g.addColorStop(.3, 'rgba(255,40,64,.75)'); g.addColorStop(.42, 'rgba(255,60,80,.32)'); g.addColorStop(1, 'rgba(255,60,80,0)'); c.fillStyle = g; c.beginPath(); c.arc(0, 0, r * 3.6, 0, 7); c.fill(); c.fillStyle = '#ffd9dc'; c.beginPath(); c.arc(-r * .15, -r * .15, r * .42, 0, 7); c.fill(); }, { bounds: [-8, -8, 8, 8], shadow: 0, contact: 0, shade: 0, rimK: 0 });
  // a strip of torn paper that sinks: a, b in cm, tw = turn 0..1
  const strip = (c, l, w, tw, seed = 0) => { const f = Math.cos(tw * 6.28), W = w * (.5 + .5 * Math.abs(f)), n = 9, A = [], B = []; for (let i = 0; i <= n; i++) { const u = i / n, x = (u - .5) * l, y = Math.sin(u * 3.4 + tw * 5 + seed) * w * .55, j = .1 * w * Math.sin(i * 4.3 + seed); A.push([x, y - W / 2 + j]); B.unshift([x, y + W / 2 + j]); } c.beginPath(); [...A, ...B].forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); c.fillStyle = f > 0 ? '#fffaf2' : '#ddd0ea'; c.fill(); c.strokeStyle = INK; c.lineWidth = .55; c.lineJoin = 'round'; c.stroke(); };
  window.OFFICE_TORN = 30.96;      // from here on (second of the film) the board in the office is torn, in every shot; before it is the sad curve
  // state.grow = [left, top, right, bottom] in cm: a bigger box round a figure that holds or wears something wide (bun, cable in the mouth)
  if (!TOON.grows) { const a0 = TOON.actor; TOON.grows = 1; TOON.actor = function (n, st) { const A = a0.apply(this, arguments); if (A && st && st.grow) { const g = st.grow; A.bounds = [A.bounds[0] - g[0], A.bounds[1] - g[1], A.bounds[2] + g[2], A.bounds[3] + g[3]]; } return A; }; }
  const mixHex = (a, b, k) => '#' + [1, 3, 5].map(i => Math.round(lerp(parseInt(a.slice(i, i + 2), 16), parseInt(b.slice(i, i + 2), 16), k)).toString(16).padStart(2, '0')).join('');
  window.EH = { mixHex, cl, lerp, soft, io, mix3, cm, off, dot, strip, blob, INK, N: { ex: 'neutral' }, PU: TOON.puppet };
})();
