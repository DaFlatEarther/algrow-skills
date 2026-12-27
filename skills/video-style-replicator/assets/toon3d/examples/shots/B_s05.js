// s05 (2.00 s): close on the plate with one paw print; the hero's finger points at it, takes one hair off
(() => {
  const P = [.99, 1.3, -3.36], HAIR = [.905, 1.262, -3.355];
  SHOTS.push({ id: 's05', set: 'office', time: 'morning', cam: CAM.push({ p: [1.0, 1.37, -2.42], l: [.995, 1.36, -3.4], fov: 30 }, { to: .92 }),
    draw(S, t) {
      // the sun runs over the brass once
      const k = (t - .12) / .8; if (k > 0 && k < 1) S.card('b shine', [P[0], P[1], P[2] + .012], (K, c) => { c.save(); c.beginPath(); c.rect(-14.8, -7.8, 29.6, 15.6); c.clip(); const x = -30 + 60 * BB.soft(k), g = c.createLinearGradient(x - 8, 0, x + 8, 5); g.addColorStop(0, 'rgba(255,250,220,0)'); g.addColorStop(.5, 'rgba(255,250,220,.85)'); g.addColorStop(1, 'rgba(255,250,220,0)'); c.fillStyle = g; c.fillRect(-15, -8, 30, 16); c.restore(); }, { bounds: [-15, -8, 15, 8], face: 'fixed', shadow: 0, contact: 0, pad: 0, shade: 0, rimK: 0 });
      const inn = BB.soft((t - .98) / .42), take = BB.soft((t - 1.6) / .16), out = BB.soft((t - 1.76) / .3), q = S.at(HAIR), hx = (q.X - 960) / 10, hy = (q.Y - 540) / 10;
      const X = hx - 1.6 - (1 - inn) * 62 - (1 - take) * 7 - out * 5, Y = hy + (1 - inn) * 16 + (1 - take) * 1.2 + out * 3.4;
      const hair = (K, x, y, r) => { const c = K.ctx; c.save(); c.translate(x, y); c.rotate(r); c.lineCap = 'round'; c.beginPath(); c.moveTo(-3.4, 1); c.bezierCurveTo(-1.6, -1.8, 1.4, 1.6, 3.6, -1.2); c.lineWidth = .34; c.strokeStyle = '#3a3452'; c.stroke(); c.restore(); };
      if (t < 1.76) S.insert(K => hair(K, hx, hy, .3), { unit: 10, blur: 0, dim: 0, shade: 0, rimK: 0 });
      if (t > .96) S.insert(K => { TOON.hands.finger(K, { x: X, y: Y, press: take * .5 * (1 - out), curl: .1 + .16 * take, t, who: 'hero' }); if (t >= 1.76) hair(K, X + .6, Y + .4 + out, .3 + out * .5); }, { unit: 10, blur: 0, dim: 0 });
    } });
})();
