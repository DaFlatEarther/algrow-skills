// (round 10) Figures seen FROM BEHIND, kit-side (roverArt has no back view; nothing in it changes). Used for the depth
// staging the reference does all the time: the over-the-shoulder two-shot (a near figure from behind, big, cut by the
// frame's bottom edge, the speaker facing us beyond), a listener in the foreground of a group, the sitters on the near side
// of a table or a campfire. The camera stays frontal: the near figure turns its back, the camera never orbits.
//
// Drawn in roverArt's own language (the same torso, legs, arms and hand shapes from ROVER_EXTRA.lib, the same flat fills),
// with the back of the head in the hair colour, a nape of skin under the hairline, both ears seen from behind, the hat
// from behind, the shirt collar, a back seam, the belt band, suspenders crossing (when the look has them) and the
// accessories (holster, satchel) mirrored to the other hip.
//
// Cast entry:   { who, at, back: true | { turn, nape, seam }, o: { arms: { L, R }, act: [{ t, L, R, bturn, nod }], seed } }
//   back.turn (or o.bturn): -1..1, the head turned a little to one side (> 0: toward the right of the picture); a cheek
//              and jaw edge show on that side, the ear there slides in. Keep it under 0.5 (a back view, not a profile).
//   act keys:  L / R arm poses as usual (ARMP names: rest, hip, up, point, present, chest, ...; 'fwd' / 'table' / 'hold'
//              reach FORWARD, away from us: the forearm is hidden behind the back, only the elbow shows); bturn: a head
//              turn (drawn with one in-between); nod: true, a small listening nod (2 drawings down, 1 back).
//   sit:       { on: seat } as usual: the sitter is drawn from behind on the seat (no lap card: the legs go away from us).
//   L is the left of the PICTURE, as on a front figure.
// No blink, no mouth: nothing to animate on the face. Life comes from the idle sway, the breathing, a nod or a head turn.
const r = (v) => Math.round(v * 1000) / 1000;
const FWD = new Set(['fwd', 'table', 'hold', 'carry', 'reachLo', 'pullLo', 'clasp', 'lap', 'chin', 'chest', 'cup']);
const ARM_BACK = { fwd: [[1.3, -2.2], [0.75, -2.05]], table: [[1.32, -2.15], [0.7, -2.0]], hold: [[1.3, -2.2], [0.72, -2.15]], cup: [[1.3, -2.2], [0.72, -2.25]], clasp: [[1.25, -2.2], [0.5, -1.85]], lap: [[1.25, -2.15], [0.8, -1.7]] };

function actState(o, tt) {
  // the base pose, then each act key in order up to tt; the previous state (for the in-between drawing of a change)
  const st = { L: (o.arms && o.arms.L) || 'rest', R: (o.arms && o.arms.R) || 'rest', bturn: o.bturn ?? 0 }; let prev = Object.assign({}, st), age = 99, nodAge = 99;
  for (const k of o.act || []) { if (k.t > tt + 1e-6) break;
    const n = Math.round((tt - k.t) * 12);
    if (k.L || k.R || k.bturn != null) { prev = Object.assign({}, st); age = n; }
    if (k.L) st.L = k.L; if (k.R) st.R = k.R; if (k.bturn != null) st.bturn = k.bturn; if (k.nod) nodAge = n; }
  return { st, prev, age, nodAge };
}
function armBackPts(X, pose, sd) {
  const P = ARM_BACK[pose] || (X.ARMP[pose]) || X.ARMP.rest;
  return [[sd * 1.0, -2.95], [sd * P[0][0], P[0][1]], [sd * P[1][0], P[1][1]]];
}
function strokeOf(svg, d) {   // the stroke colour of a roverArt line() with this path in a look's overlay, if any
  const i = svg ? svg.indexOf(`d="${d}"`) : -1; if (i < 0) return null;
  const m = /stroke="(#[0-9a-fA-F]{3,8})"/.exec(svg.slice(i, i + 160)); return m ? m[1] : null;
}
function hairLen(d) {   // the lowest point of a hairBack path (head units): long hair reaches past the jaw
  const ys = String(d || '').match(/-?\d*\.?\d+,(-?\d*\.?\d+)/g) || []; let m = -9;
  for (const p of ys) { const y = +p.split(',')[1]; if (y > m) m = y; } return m;
}

// (round 10b, owner note "the hair on the back of the skull looks weird, like some hair is missing") A head seen from
// behind is hair almost everywhere: the hair mass covers the whole back of the skull down to the nape and round to behind
// the ears, in the hair colour with ONE soft darker shade shape; a clean rounded hairline low on the neck leaves only a
// narrow crescent of neck skin above the collar; the ears peek out at the sides with hair above and behind them. The style
// follows the front view (read from roverArt's own hair shapes, nothing there changes):
//   short / slick / kid  the full mass (slick: the front view's sheen line; kid: a cowlick at the crown)
//   under a hat          the same mass under the brim, plus the front view's side locks below the brim all the way round
//   bun                  the mass, the bun on the back of the crown, two gathered strands running up into it
//   long / longOpen      the mass, and the hair falling over the collar onto the back (no neck skin)
//   balding              a bald crown in skin (a soft sheen) with a fringe of hair round the back from ear to ear
const subpaths = (d) => String(d || '').split(/(?=M\s)/).map((p) => p.trim()).filter(Boolean);
const isArc = (p) => /a\s*[\d.]+,/.test(p);
export function hairKind(H) {
  const front = String(H.hairFront || ''), back = String(H.hairBack || '');
  if (hairLen(back) > 0.9) return 'long';
  if (subpaths(back).some(isArc)) return 'bun';
  if (/M -1\.39,-0\.4 C -1\.39,-1\.05/.test(front)) return 'balding';
  if (/M -1\.38,-0\.42 C -1\.46,-1\.3/.test(front)) return 'slick';
  if (/M -1\.4,-0\.3 C -1\.5,-1\.35/.test(front)) return 'kid';
  return 'short';
}
export function backHead(X, H, turn, opt = {}) {
  const a = 1.35, skin = H.skin, hair = H.hair || '#3a2c2a', tk = Math.max(-1, Math.min(1, turn || 0)), sd = Math.sign(tk) || 1, at = Math.abs(tk);
  const skull = `M ${-a},-0.2 C ${-a},-1.0 ${-0.8 * a},-1.5 0,-1.5 C ${0.8 * a},-1.5 ${a},-1.0 ${a},-0.2 C ${a},0.75 ${0.7 * a},1.25 0,1.25 C ${-0.7 * a},1.25 ${-a},0.75 ${-a},-0.2 Z`;
  const kind = opt.hair || hairKind(H), long = kind === 'long', cs = X.uid('bk'), ox = -sd * 0.12 * at;
  const shade = X.mul(hair, 0.8), subs = subpaths(H.hairBack);
  let s = '';
  // the front view's side locks, behind the head: under a hat they show below the brim at the sides; with long hair they
  // are the hair hanging past the ears. A bare head (short, slick, bun) keeps the plain round (the points would read as horns).
  const sides = subs.filter((p) => !isArc(p));
  if (sides.length && (H.hat || long)) s += X.path(sides.join(' '), hair);
  // the cheek and jaw edge on the side the head turns to (drawn first: the skull covers its inner half)
  // (owner, twice: 'from behind we see a bit of skull without hair') the cheek sliver read as a bald patch beside the hair: off.
  // A turned back head now only slides its ears and shifts the nape; opt.cheek === true brings it back.
  if (opt.cheek === true && at > 0.08) s += X.path(`M ${r(sd * 0.9)},-0.5 Q ${r(sd * (a + 0.1 + 0.16 * at))},-0.1 ${r(sd * (a + 0.02 + 0.1 * at))},0.45 Q ${r(sd * 1.15)},1.12 ${r(sd * 0.5)},1.2 Z`, X.mul(skin, 0.96));
  // ears from behind: the back of the ear, a darker crease where it meets the head; the one on the turned side slides in
  for (const e of [-1, 1]) { const ex = e * (1.36 - (e === sd ? 0.12 * at : -0.04 * at)), ey = 0.1;
    s += X.ell(ex, ey, 0.2, 0.3, X.mul(skin, 0.94)) + X.line(`M ${r(ex - e * 0.12)},${r(ey - 0.19)} Q ${r(ex - e * 0.19)},${ey} ${r(ex - e * 0.12)},${r(ey + 0.21)}`, X.mul(skin, 0.74), 0.06); }
  s += `<clipPath id="${cs}"><path d="${skull}"/></clipPath>`;
  if (kind === 'balding') {
    // a bald crown in skin with a soft sheen, the fringe of hair round the back of the head from ear to ear
    s += X.path(skull, X.mul(skin, 0.97)) + `<g clip-path="url(#${cs})">` + X.ell(-0.4, -1.0, 0.42, 0.22, X.mix(skin, '#ffffff', 0.08));
    s += X.path('M -1.5,-0.7 Q 0,0.2 1.5,-0.7 L 1.5,1.6 L -1.5,1.6 Z', hair) + X.line('M -1.2,-0.5 Q 0,0.12 1.2,-0.5', X.mix(hair, skin, 0.35), 0.05);
    s += X.path('M 0.55,0.0 Q 1.15,-0.18 1.4,-0.5 L 1.4,0.6 Q 1.05,1.0 0.5,1.06 Q 1.0,0.5 0.55,0.0 Z', shade);
  } else {
    // the hair mass over the whole skull, one soft darker shade down the far side
    s += X.path(skull, hair) + `<g clip-path="url(#${cs})">`;
    s += X.path('M 0.3,-1.45 Q 1.25,-1.1 1.32,-0.15 Q 1.3,0.72 0.62,1.08 Q 1.02,0.3 0.86,-0.45 Q 0.72,-1.08 0.3,-1.45 Z', shade);
    if (kind === 'slick') s += X.line('M -0.7,-1.18 Q -0.1,-1.4 0.5,-1.3', X.mix(hair, '#ffffff', 0.18), 0.06);
    if (kind === 'bun') s += X.line('M -0.85,0.75 Q -0.7,-0.35 -0.28,-1.15 M 0.85,0.75 Q 0.7,-0.35 0.28,-1.15', X.mul(hair, 0.88), 0.045);
  }
  // the nape: a narrow crescent of neck skin between a clean rounded hairline and the collar (none under long hair)
  if (!long && opt.nape !== false) { const hy = typeof opt.nape === 'number' ? opt.nape : 0.96, ry = 1.25 - hy;
    s += X.path(`M ${r(ox - 0.74)},1.3 Q ${r(ox - 0.72)},${r(hy + ry * 0.18)} ${r(ox - 0.4)},${r(hy + ry * 0.03)} Q ${r(ox)},${r(hy - 0.02)} ${r(ox + 0.4)},${r(hy + ry * 0.03)} Q ${r(ox + 0.72)},${r(hy + ry * 0.18)} ${r(ox + 0.74)},1.3 Z`, X.mul(skin, 0.93));
    s += X.line(`M ${r(ox - 0.6)},${r(hy + ry * 0.12)} Q ${r(ox)},${r(hy + 0.01)} ${r(ox + 0.6)},${r(hy + ry * 0.12)}`, X.mul(skin, 0.8), 0.035); }
  s += `</g>`;
  // the bun on the back of the crown (the same place as the front view's), a darker underside and a tie
  if (kind === 'bun') { const bun = subs.find(isArc), m = /M\s*(-?[\d.]+),(-?[\d.]+)\s*a\s*([\d.]+)/.exec(bun || ''), br = m ? +m[3] : 0.45, by = m ? Math.max(-1.75, +m[2] + 0.25) : -1.6;
    s += X.ell(0, r(by), r(br * 1.02), r(br * 0.92), hair) + X.path(`M ${r(-br)},${r(by + 0.05)} Q 0,${r(by + br * 1.15)} ${r(br)},${r(by + 0.05)} Q 0,${r(by + br * 0.55)} ${r(-br)},${r(by + 0.05)} Z`, shade)
      + X.line(`M ${r(-br * 0.5)},${r(by - br * 0.4)} Q 0,${r(by - br * 0.1)} ${r(br * 0.5)},${r(by - br * 0.4)}`, X.mul(hair, 0.86), 0.04) + X.rect(-0.2, r(by + br * 0.72), 0.4, 0.1, X.mul(hair, 0.6), 'rx="0.04"'); }
  // a kid's cowlick at the crown
  if (kind === 'kid' && !H.hat) s += X.path('M -0.12,-1.42 Q -0.05,-1.78 0.3,-1.82 Q 0.08,-1.66 0.14,-1.44 Z', hair);
  // long hair falls over the collar onto the back (in front of the shoulders' top), the same shade on the far side
  if (long) s += X.path(`M ${-a},-0.3 C -1.42,0.5 -1.26,1.25 -0.98,1.55 Q 0,1.72 0.98,1.55 C 1.26,1.25 1.42,0.5 ${a},-0.3 Z`, hair) + X.path('M 0.75,0.1 Q 1.3,0.4 1.12,1.3 Q 1.0,1.52 0.62,1.6 Q 1.0,1.0 0.75,0.1 Z', shade)
    + X.line('M -0.45,0.6 Q -0.4,1.1 -0.5,1.5 M 0.35,0.5 Q 0.42,1.1 0.32,1.52', X.mix(hair, '#ffffff', 0.12), 0.05);
  if (H.hat) s += `<g transform="translate(0,-0.2)">${H.hat}</g>`;
  return s;
}

function drawBack(X, c, t) {
  const L = X.SHEET_CAST[c.who](), o = c.o || {}, bk = typeof o.back === 'object' ? o.back : {}, tt = X.twos(t), seed = o.seed || 0;
  const A = actState(o, tt), st = A.st;
  // a change of head turn: one in-between drawing; a nod: down two drawings, back on the third
  const turn = A.age === 0 && A.prev.bturn !== st.bturn ? (A.prev.bturn + st.bturn) / 2 : st.bturn ?? bk.turn ?? 0;
  const nod = A.nodAge < 2 ? 0.1 : A.nodAge === 2 ? 0.04 : 0;
  const still = o.seated || o.still, sway = still ? 0 : Math.round(Math.sin(tt * 0.85 + seed * 1.7) * 120) / 100;
  const bodyDy = Math.sin(tt * 2.1 + seed) * 0.024, tilt = Math.sin(tt * 1.3 + seed * 2.3) * 1.1;
  const torso = 'M -1.05,-1.1 L -1.05,-2.75 Q -1.05,-3.25 -0.55,-3.25 L 0.55,-3.25 Q 1.05,-3.25 1.05,-2.75 L 1.05,-1.1 Z', ct = X.uid('bt');
  // arms: a forward reach (and any pose whose hand ends inside the back's outline) goes behind the torso
  let armsBehind = '', armsFront = '';
  for (const [key, sd] of [['L', -1], ['R', 1]]) {
    let p = armBackPts(X, st[key], sd);
    if (A.age === 0 && A.prev[key] !== st[key]) { const q = armBackPts(X, A.prev[key], sd); p = p.map((v, i) => [(v[0] + q[i][0]) / 2, (v[1] + q[i][1]) / 2]); }
    const hidden = FWD.has(st[key]) || (Math.abs(p[2][0]) < 1.0 && p[2][1] > -3.1);
    // (owner: 'his hand sort of clips through his pants') a hidden hand sat at x 0.75 and its fist poked out past the torso's
    // edge as a sliver of skin: pull it well inside the back's outline, only the sleeve and elbow show.
    if (hidden) p = p.map((q, i) => i === p.length - 1 ? [Math.sign(q[0] || sd) * Math.min(Math.abs(q[0]), 0.42), q[1]] : q);
    const shape = hidden ? 'fist' : ((X.HANDP[st[key]] === 'point' || X.HANDP[st[key]] === 'open') ? 'mitt' : X.HANDP[st[key]] || 'mitt');
    const svg = X.armSvg(p.map((q) => [r(q[0]), r(q[1])]), sd, L, shape, st[key] === 'rest', null);
    if (hidden) armsBehind += svg; else armsFront += svg;
  }
  let b = armsBehind;
  if (L.skirt) b += X.path('M -1.05,-1.45 L 1.05,-1.45 L 1.32,-0.24 L -1.32,-0.24 Z', L.skirt) + X.path('M -1.05,-1.45 L -0.3,-1.45 L -0.5,-0.24 L -1.32,-0.24 Z', X.mul(L.skirt, 0.88));
  b += `<clipPath id="${ct}"><path d="${torso}"/></clipPath>` + X.path(torso, L.top) + `<g clip-path="url(#${ct})">`;
  // collar (the shirt's, over a vest or coat), back seam, a soft shade down one side, the belt band
  const shirt = L.sleeve && L.sleeve !== L.top ? L.sleeve : X.mul(L.top, 1.12);
  b += X.path('M -0.62,-3.3 L 0.62,-3.3 L 0.5,-3.02 Q 0,-2.92 -0.5,-3.02 Z', shirt) + X.line('M -0.5,-3.02 Q 0,-2.92 0.5,-3.02', X.mul(shirt, 0.8), 0.04);
  if (bk.seam !== false) b += X.line('M 0,-2.9 L 0,-1.5', X.mul(L.top, 0.86), 0.05);
  const susp = strokeOf(L.overlay, 'M -0.6,-3.3 L -0.56,-1.5');
  if (susp) b += X.line('M -0.6,-3.3 L 0,-2.35 L 0.6,-3.3 M 0,-2.35 L 0,-1.5', susp, 0.17) + X.rect(-0.14, -2.47, 0.28, 0.24, X.mul(susp, 1.25), 'rx="0.05"');
  const strap = strokeOf(L.overlay, 'M 0.95,-3.25 L -1.1,-1.75');
  if (strap) b += X.line('M -0.95,-3.25 L 1.1,-1.75', strap, 0.2);
  b += X.rect(0.62, -3.4, 0.43, 2.4, '#000', 'opacity="0.09"') + X.ell(0, -3.24, 0.9, 0.16, '#000', 'opacity="0.1"');
  b += X.rect(-1.1, -1.48, 2.2, 0.36, L.skirt ? X.mul(L.top, 0.72) : X.mul(L.pants, 0.92)) + `</g>`;
  if (L.overTorso) b += `<g transform="scale(-1,1)">${L.overTorso}</g>`;   // holster, satchel: the other hip seen from behind
  b += armsFront;
  // legs: standing, roverArt's own (the boots are heels from here, the same shape); seated, the seat of the trousers
  let legs = '';
  if (o.seated) b = X.path('M -1.14,-1.55 L 1.14,-1.55 L 1.14,-1.15 Q 1.14,-0.92 0.84,-0.92 L -0.84,-0.92 Q -1.14,-0.92 -1.14,-1.15 Z', L.pants) + X.line('M 0,-1.5 L 0,-0.98', X.mul(L.pants, 0.82), 0.05) + b;
  else legs = X.legSvg(-1, { lift: 0, dx: 0 }, L) + X.legSvg(1, { lift: 0, dx: 0 }, L);
  const head = `<g transform="translate(0,${r(-4.45 + bodyDy + nod)}) rotate(${r(tilt + nod * 18 * 0)})">` + backHead(X, L.head || {}, turn, bk) + `</g>`;
  let s = `<g transform="translate(${r(c.x)},${r(c.y)}) scale(${c.u})"><g transform="rotate(${sway})">`;
  s += legs + `<g transform="translate(0,${r(bodyDy)})">${b}</g>` + head + `</g></g>`;
  return s;
}
export function backSvg(list, t, size) {
  const X = window.ROVER_EXTRA.lib; X.reset(t);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size.w} ${size.h}" width="${size.w}" height="${size.h}" style="display:block">${X.DEFS}` + list.map((c) => drawBack(X, c, t)).join('') + `</svg>`;
}
