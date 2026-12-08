// (round 10) Contact acting, kit-side, in roverArt's drawing language (flat fills, puppet units, the same skin and sleeve
// colours as the figure; roverArt is untouched):
//
//  - chalkHandSvg: a hand that CHALKS (a tally on a wall). A card whose drawing origin is the chalk's tip; the forearm comes in
//    from the bottom right of the frame, the fist round the stick, the thumb over it. The set gives the tip on every
//    drawing (world.pen(t) -> { pos: [x, y, z] Blender, down }); the stroke grows under the chalk (sets/tent.js tally
//    with stroke mode). Cast entry: { who: 'ada', pen: true, h: 1.4 }.
//  - CLASP hands for the handshake, registered as roverArt hand shapes by lib/rover.js (KIT_CLASP): the nearer figure's
//    hand is 'clasp:<partner>': its own hand and the partner's (in the partner's skin, mirrored about the clasp's middle so
//    the two forearms rise to it in a V) overlapping as one shape, the fingers curled round, both thumbs crossing on top;
//    the partner's hand is 'none' (hidden). Both pump on the same keys (shakeUp / present / shakeDn) and stand 4.0 u apart
//    (wrist to wrist at 'present'), so the clasp moves as one shape on both arms.
const r = (v) => Math.round(v * 1000) / 1000;

export function chalkHandSvg(list, t, size) {
  const X = window.ROVER_EXTRA.lib; X.reset(t);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size.w} ${size.h}" width="${size.w}" height="${size.h}" style="display:block">` + list.map((c) => {
    const L = X.SHEET_CAST[c.who] ? X.SHEET_CAST[c.who]() : { hand: '#e0ae8a', sleeve: '#e2dcce' }, skin = L.hand, slv = L.sleeve || L.top;
    const o = c.o || {}, tt = X.twos(t), wob = o.down === false ? 0 : Math.sin(tt * 9.0) * 3;   // the wrist turns a little with the stroke
    const a = ((o.ang ?? 48) + wob) * Math.PI / 180, d = [Math.cos(a), Math.sin(a)], n = [-d[1], d[0]];   // forearm axis (to the lower right) and its normal
    const P = (k, m = 0) => [d[0] * k + n[0] * m, d[1] * k + n[1] * m], pt = (q) => `${r(q[0])},${r(q[1])}`;
    let g = '';
    // sleeve: from the wrist out of the frame, a cuff band at the wrist
    const W = P(1.0), F = P(7.5);
    g += `<path d="M ${pt(W)} L ${pt(F)}" stroke="${slv}" stroke-width="0.6" stroke-linecap="round" fill="none"/>`;
    g += `<path d="M ${pt(P(1.12, -0.3))} L ${pt(P(1.12, 0.3))}" stroke="${X.mul(slv, 0.8)}" stroke-width="0.12" stroke-linecap="round" fill="none"/>`;
    // the chalk: a short white stick from the tip into the fist, its worn end flat on the slate
    g += `<path d="M ${pt(P(0.02))} L ${pt(P(0.62))}" stroke="#f1efe6" stroke-width="0.13" stroke-linecap="butt" fill="none"/>`;
    g += `<path d="M ${pt(P(0.02, -0.065))} L ${pt(P(0.02, 0.065))}" stroke="#d8d4c8" stroke-width="0.04" fill="none"/>`;
    // the fist round the stick: a rounded block along the forearm, knuckle creases on the far side, the wrist joining the cuff
    const C = P(0.74), rot = r(a * 180 / Math.PI);
    g += `<g transform="translate(${pt(C)}) rotate(${rot})"><path d="M -0.3,-0.22 Q -0.36,0 -0.3,0.24 Q -0.05,0.34 0.22,0.3 Q 0.38,0.1 0.34,-0.12 Q 0.3,-0.28 0.05,-0.3 Q -0.2,-0.3 -0.3,-0.22 Z" fill="${skin}"/>` +
      [-0.14, -0.02, 0.1].map((y) => `<path d="M -0.29,${y} Q -0.2,${r(y + 0.03)} -0.12,${y}" stroke="${X.mul(skin, 0.74)}" stroke-width="0.028" fill="none" stroke-linecap="round"/>`).join('') +
      // the thumb lies over the stick on the near side, its tip toward the chalk's point
      `<path d="M 0.12,-0.2 Q -0.08,-0.34 -0.3,-0.28 Q -0.38,-0.22 -0.3,-0.16 Q -0.1,-0.14 0.1,-0.08 Z" fill="${X.mul(skin, 1.03)}"/>` +
      `<path d="M -0.2,-0.2 Q -0.1,-0.17 0.04,-0.14" stroke="${X.mul(skin, 0.78)}" stroke-width="0.024" fill="none" stroke-linecap="round"/></g>`;
    return `<g transform="translate(${r(c.x)},${r(c.y)}) scale(${c.u})">${g}</g>`;
  }).join('') + `</svg>`;
}

// the clasp, as a roverArt hand-shape body (string spliced into roverArt's hand() by lib/rover.js): local frame = the
// forearm's direction (x toward the partner), origin at the wrist end; -U is the local y side that is UP on the screen
// (the thumbs on top, the partner's fingertips peeking below)
export const KIT_CLASP =
  " const _hand2 = hand; hand = function (shape, x, y, ang, sd, skin, flip, fx) {" +
  "  if (shape === 'none') return '';" +
  "  if (typeof shape !== 'string' || shape.indexOf('clasp') !== 0) return _hand2(shape, x, y, ang, sd, skin, flip, fx);" +
  "  const who = shape.split(':')[1], PL = who && SHEET_CAST[who] ? SHEET_CAST[who]() : null, sk2 = PL ? PL.hand : mul(skin, 0.96);" +
  "  const a = ang * Math.PI / 180, U = Math.cos(a) >= 0 ? 1 : -1, Mx = r1((x + Math.cos(a) * 0.34) * 100) / 100, My = r1((y + Math.sin(a) * 0.34) * 100) / 100;" +
  // a mitt along the forearm (wrist at 0, knuckles at 0.66), its finger ends curled round the other hand, and a thumb on top
  "  const mitt = (c) => path(`M -0.04,${-0.22 * U} C 0.25,${-0.28 * U} 0.55,${-0.25 * U} 0.67,${-0.12 * U} C 0.73,0 0.71,${0.12 * U} 0.6,${0.19 * U} C 0.4,${0.23 * U} 0.15,${0.22 * U} -0.04,${0.2 * U} Z`, c) +" +
  "   [-0.06, 0.03, 0.12].map((yy) => line(`M 0.52,${yy * U} Q 0.62,${(yy + 0.02) * U} 0.68,${(yy + 0.05) * U}`, mul(c, 0.74), 0.024)).join('');" +
  "  const thumb = (c) => path(`M 0.08,${-0.2 * U} Q 0.32,${-0.35 * U} 0.57,${-0.3 * U} Q 0.62,${-0.25 * U} 0.55,${-0.21 * U} Q 0.32,${-0.19 * U} 0.12,${-0.11 * U} Z`, mul(c, 1.03)) + line(`M 0.32,${-0.27 * U} L 0.5,${-0.27 * U}`, mul(c, 0.76), 0.022);" +
  "  const G = (b) => `<g transform=\"translate(${r1(x * 100) / 100},${r1(y * 100) / 100}) rotate(${r1(ang)})\">${b}</g>`;" +
  // the partner's hand is the mirror of ours about the vertical through the clasp's middle: the two forearms rise to it in a V
  "  const Mi = (b) => `<g transform=\"translate(${Mx},${My}) scale(-1,1) translate(${-Mx},${-My})\">${G(b)}</g>`;" +
  "  return Mi(mitt(sk2)) + G(mitt(skin)) + Mi(thumb(sk2)) + G(thumb(skin)); };";
