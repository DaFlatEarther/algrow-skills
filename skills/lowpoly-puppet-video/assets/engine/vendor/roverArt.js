/* Cut-out storybook puppets, all SVG from code. ROVER.puppets(list, t, size) -> transparent <svg> string;
   ROVER.sheet(who) -> a character reference panel. The engine (lib/rover.js) loads this file and patches it in
   memory (extra poses, hats, outfits, the project's looks); a project never edits it on disk. */
(function (g) {
  let uidN = 0;
  const uid = (p) => p + uidN++;
  const r1 = (n) => Math.round(n * 10) / 10;
  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const toHex = (c) => '#' + c.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
  const mul = (h, k) => toHex(hex(h).map((v) => v * k));
  const mix = (a, b, t) => { const A = hex(a), B = hex(b); return toHex(A.map((v, i) => v + (B[i] - v) * t)); };
  const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const pts = (a) => a.map((p) => r1(p[0]) + ',' + r1(p[1])).join(' ');
  const poly = (a, fill, extra) => `<polygon points="${pts(a)}" fill="${fill}" ${extra || ''}/>`;
  const rect = (x, y, w, h, fill, extra) => `<rect x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" fill="${fill}" ${extra || ''}/>`;
  const circ = (x, y, r, fill, extra) => `<circle cx="${r1(x)}" cy="${r1(y)}" r="${r1(r)}" fill="${fill}" ${extra || ''}/>`;
  const ell = (x, y, rx, ry, fill, extra) => `<ellipse cx="${r1(x)}" cy="${r1(y)}" rx="${r1(rx)}" ry="${r1(ry)}" fill="${fill}" ${extra || ''}/>`;
  const path = (d, fill, extra) => `<path d="${d}" fill="${fill}" ${extra || ''}/>`;
  const line = (d, stroke, w, extra) => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${extra || ''}/>`;
  const twos = (t) => Math.floor(t * 12) / 12; // characters and living things move on twos
  let NOW = 0; // world clock in seconds (timeline time), set by scene()

  /* ---------------- puppet ---------------- */
  // browY / browRot can be [left, right] for asymmetric brows. eyes: 'arc' = closed laughing eyes.
  const EXPR = {
    neutral: { lid: 0.12, slant: 0, browY: -0.78, browRot: 0, mouth: 'flat' },
    tired: { lid: 0.42, slant: 0, browY: -0.66, browRot: -4, mouth: 'frown' },
    smug: { lid: 0.45, slant: 0, browY: -0.7, browRot: 6, mouth: 'smirk' },
    angry: { lid: 0.34, slant: 16, browY: -0.6, browRot: 18, mouth: 'frown' },
    sad: { lid: 0.3, slant: -13, browY: -0.76, browRot: -14, mouth: 'frown' },
    happy: { lid: 0.08, slant: 0, browY: -0.86, browRot: -3, mouth: 'smile' },
    shock: { lid: 0, slant: 0, browY: -0.98, browRot: -8, mouth: 'gasp' },
    scared: { lid: 0, slant: -12, browY: -1.0, browRot: -22, mouth: 'scream' },
    talk: { lid: 0.1, slant: 0, browY: -0.84, browRot: -2, mouth: 'open' },
    laugh: { eyes: 'arc', browY: -0.92, browRot: -8, mouth: 'big' },
    think: { lid: 0.22, slant: 0, browY: [-0.98, -0.64], browRot: [-12, 8], mouth: 'skew' },
    worried: { lid: 0.1, slant: -9, browY: -0.9, browRot: -18, mouth: 'wavy' },
    determined: { lid: 0.3, slant: 10, browY: -0.62, browRot: 12, mouth: 'flat' },
    wink: { lid: 0.1, slant: 0, wink: true, browY: [-0.88, -0.66], browRot: [-6, 8], mouth: 'smirk' },
    tUp: { lid: 0.1, slant: 0, browY: -0.84, browRot: -2, mouth: 'teethUp' },
    tLow: { lid: 0.1, slant: 0, browY: -0.84, browRot: -2, mouth: 'teethLow' },
    grin: { lid: 0.24, slant: -3, browY: -0.94, browRot: -8, mouth: 'grinM' },
    sly: { lid: 0.5, slant: 4, browY: [-0.62, -0.96], browRot: [8, -10], mouth: 'smirk' },
    proud: { lid: 0.3, slant: 0, browY: -0.92, browRot: -6, mouth: 'smile' },
    excited: { lid: 0, slant: 0, browY: -1.0, browRot: -10, mouth: 'big' },
    dead: { eyes: 'x', browY: -0.9, browRot: -10, mouth: 'flat' },
    disgust: { lid: 0.4, slant: 6, browY: [-0.6, -0.82], browRot: [14, -4], mouth: 'wavy' },
  };
  const TALK = ['teethUp', 'mm', 'o', 'teethLow', 'open', 'flat', 'big', 'mm']; // swapped every drawing while a quote is spoken

  function mouthSvg(kind, mc, my) {
    const L = {
      flat: `M -0.3,${my} L 0.3,${my}`, mm: `M -0.2,${my} L 0.2,${my}`,
      frown: `M -0.34,${my + 0.08} Q 0,${my - 0.16} 0.34,${my + 0.08}`,
      smirk: `M -0.3,${my} Q 0.08,${my + 0.12} 0.4,${my - 0.1}`,
      smile: `M -0.36,${my - 0.08} Q 0,${my + 0.2} 0.36,${my - 0.08}`,
      skew: `M -0.26,${my + 0.05} L 0.3,${my - 0.07}`,
      wavy: `M -0.34,${my} Q -0.17,${my - 0.13} 0,${my} Q 0.17,${my + 0.13} 0.34,${my}`,
    };
    if (L[kind]) return line(L[kind], mc, 0.11);
    if (kind === 'o') return ell(0, my + 0.04, 0.14, 0.17, mc);
    if (kind === 'gasp') return ell(0, my + 0.07, 0.17, 0.23, mc) + ell(0, my + 0.2, 0.1, 0.06, '#b8574d');
    if (kind === 'scream') return path(`M -0.2,${my - 0.1} Q 0,${my - 0.2} 0.2,${my - 0.1} Q 0.36,${my + 0.38} 0,${my + 0.4} Q -0.36,${my + 0.38} -0.2,${my - 0.1} Z`, mc) + path(`M -0.17,${my - 0.08} Q 0,${my - 0.15} 0.17,${my - 0.08} L 0.19,${my - 0.01} Q 0,${my - 0.07} -0.19,${my - 0.01} Z`, '#f4efe6') + ell(0, my + 0.28, 0.15, 0.07, '#b8574d');
    if (kind === 'ee') return `<rect x="-0.33" y="${my - 0.11}" width="0.66" height="0.26" rx="0.11" fill="${mc}"/><rect x="-0.275" y="${my - 0.07}" width="0.55" height="0.18" rx="0.07" fill="#f4efe6"/>`;
    if (kind === 'grinM') return path(`M -0.43,${my - 0.13} Q 0,${my - 0.05} 0.43,${my - 0.13} Q 0.41,${my + 0.24} 0,${my + 0.27} Q -0.41,${my + 0.24} -0.43,${my - 0.13} Z`, mc) + path(`M -0.37,${my - 0.085} Q 0,${my - 0.01} 0.37,${my - 0.085} Q 0.35,${my + 0.195} 0,${my + 0.22} Q -0.35,${my + 0.195} -0.37,${my - 0.085} Z`, '#f4efe6') + line(`M -0.345,${my + 0.045} Q 0,${my + 0.115} 0.345,${my + 0.045}`, '#cfc6b8', 0.02);
    const OPEN = `M -0.3,${my - 0.1} Q 0,${my - 0.16} 0.3,${my - 0.1} Q 0.26,${my + 0.24} 0,${my + 0.26} Q -0.26,${my + 0.24} -0.3,${my - 0.1} Z`;
    if (kind === 'teethUp') return path(OPEN, mc) + path(`M -0.262,${my - 0.1} Q 0,${my - 0.15} 0.262,${my - 0.1} L 0.248,${my - 0.005} Q 0,${my - 0.045} -0.248,${my - 0.005} Z`, '#f4efe6') + ell(0, my + 0.17, 0.13, 0.06, '#b8574d');
    if (kind === 'teethLow') { const id = 'mt' + (uidN++); return `<clipPath id="${id}"><path d="${OPEN}"/></clipPath>` + path(OPEN, mc) + `<g clip-path="url(#${id})">` + path(`M -0.4,${my + 0.125} Q 0,${my + 0.16} 0.4,${my + 0.125} L 0.4,${my + 0.4} L -0.4,${my + 0.4} Z`, '#f4efe6') + `</g>` + path(OPEN, 'none', `stroke="${mc}" stroke-width="0.035"`); }
    if (kind === 'big') return path(`M -0.44,${my - 0.14} L 0.44,${my - 0.14} Q 0.42,${my + 0.36} 0,${my + 0.38} Q -0.42,${my + 0.36} -0.44,${my - 0.14} Z`, mc) + path(`M -0.38,${my - 0.14} L 0.38,${my - 0.14} L 0.35,${my - 0.02} L -0.35,${my - 0.02} Z`, '#f4efe6') + ell(0, my + 0.25, 0.2, 0.09, '#b8574d');
    return path(`M -0.3,${my - 0.1} Q 0,${my - 0.16} 0.3,${my - 0.1} Q 0.26,${my + 0.24} 0,${my + 0.26} Q -0.26,${my + 0.24} -0.3,${my - 0.1} Z`, mc) + ell(0, my + 0.16, 0.14, 0.07, '#b8574d');
  }

  function head(o) {
    const e = Object.assign({}, typeof o.expr === 'object' ? o.expr : EXPR[o.expr || 'neutral'], o.face || {});
    const skin = o.skin, a = 1.35, dark = mul(skin, 0.62);
    const skull = `M ${-a},-0.2 C ${-a},-1.0 ${-0.8 * a},-1.5 0,-1.5 C ${0.8 * a},-1.5 ${a},-1.0 ${a},-0.2 C ${a},0.75 ${0.7 * a},1.25 0,1.25 C ${-0.7 * a},1.25 ${-a},0.75 ${-a},-0.2 Z`;
    const cs = uid('sk');
    let s = `<clipPath id="${cs}"><path d="${skull}"/></clipPath>`;
    if (o.hairBack) s += path(o.hairBack, o.hair);
    const trn = o.turn || 0, tx = trn * 0.16;
    for (const sd of [-1, 1]) {
      if (o.noEars) continue;
      const et = o.earTurn != null ? o.earTurn : trn; if (Math.abs(et) > 0.3 && sd === Math.sign(et)) continue; // the ear on the side we turn to goes behind the face
      s += ell(sd * 1.38, 0.05, 0.22, 0.32, mul(skin, 0.97));
      s += line(`M ${sd * 1.46},-0.1 Q ${sd * 1.32},0.05 ${sd * 1.46},0.2`, mul(skin, 0.72), 0.07);
    }
    const sg = uid('sg');
    s += `<radialGradient id="${sg}" cx="0.25" cy="0.3" r="0.85"><stop offset="0.6" stop-color="${skin}"/><stop offset="1" stop-color="${mul(skin, 0.93)}"/></radialGradient>`;
    s += path(skull, `url(#${sg})`);
    let on = '';
    if (o.stubble) on += path('M -1.5,0.1 C -1.15,0.3 -0.95,0.66 -0.5,0.58 Q 0,0.5 0.5,0.58 C 0.95,0.66 1.15,0.3 1.5,0.1 L 1.5,1.4 L -1.5,1.4 Z', o.stubble);
    if (o.brimShadow) on += path('M -1.5,-1.6 L 1.5,-1.6 L 1.5,-0.8 Q 0,-0.56 -1.5,-0.8 Z', mul(skin, 0.84));
    if (o.marks) on += o.marks;
    s += `<g clip-path="url(#${cs})">${on}</g>`;
    // eyes: the white is cut just below the lid line, the line covers the cut, so no white ever shows above it
    const gz = o.gaze || [0, 0], rx = 0.6, ry = 0.56, cy = -0.1;
    if (o.faceOverride) { s += `<g transform="translate(${tx},0)">${o.faceOverride}</g>`; if (o.hairFront) s += o.hairFront; if (o.hat) s += `<g transform="translate(0,-0.2)">${o.hat}</g>`; return s; }
    s += `<g transform="translate(${tx},0)">`;
    for (const sd of [-1, 1]) {
      const cx = sd * 0.5;
      if (o.blink || (e.wink && sd === 1)) { s += line(`M ${cx - 0.42},${cy + 0.08} Q ${cx},${cy + 0.32} ${cx + 0.42},${cy + 0.08}`, dark, 0.09); continue; }
      if (e.eyes === 'x') { s += line(`M ${cx - 0.3},${cy - 0.28} L ${cx + 0.3},${cy + 0.28} M ${cx + 0.3},${cy - 0.28} L ${cx - 0.3},${cy + 0.28}`, dark, 0.13); continue; }
      if (e.eyes === 'arc') { s += line(`M ${cx - 0.42},${cy + 0.16} Q ${cx},${cy - 0.3} ${cx + 0.42},${cy + 0.16}`, dark, 0.1); continue; }
      const ce = uid('ey'), cl = uid('ld');
      const tan = Math.tan((e.slant * Math.PI) / 180) * -sd;
      const yc = cy - ry + 2 * ry * e.lid + 0.03;
      const yl = yc - (rx + 0.1) * tan, yr = yc + (rx + 0.1) * tan;
      s += `<clipPath id="${ce}"><ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}"/></clipPath>`;
      s += `<clipPath id="${cl}"><polygon points="${pts([[cx - rx - 0.1, yl], [cx + rx + 0.1, yr], [cx + rx + 0.1, cy + ry + 0.2], [cx - rx - 0.1, cy + ry + 0.2]])}"/></clipPath>`;
      const ix = cx + gz[0] * 0.22, iy = cy + 0.06 + gz[1] * 0.16, ir = e.lid === 0 ? 0.17 : 0.2;
      s += `<g clip-path="url(#${cl})"><g clip-path="url(#${ce})">` + rect(cx - 1, cy - 1, 2, 2, '#f7f2ed') +
        circ(ix, iy, ir, o.iris || '#6b3f25') + circ(ix, iy, ir * 0.52, '#1b1613') + circ(ix - 0.07, iy - 0.08, 0.045, '#ffffff') + `</g></g>`;
      if (e.lid > 0.02) s += `<g clip-path="url(#${ce})">` + line(`M ${cx - rx - 0.1},${yl} L ${cx + rx + 0.1},${yr}`, dark, 0.11) + `</g>`;
      if (o.lashes) s += line(`M ${cx + sd * 0.5},${cy - 0.3} L ${cx + sd * 0.72},${cy - 0.46} M ${cx + sd * 0.56},${cy - 0.14} L ${cx + sd * 0.8},${cy - 0.22}`, '#2a1b16', 0.06);
    }
    const mc = o.mouthC || '#2a1b16';
    if (o.glasses) s += o.glasses;
    if (o.moustache) s += o.moustache;
    s += mouthSvg(o.talkShape || e.mouth, mc, 0.84);
    s += `</g>`;
    if (o.mask) s += `<g clip-path="url(#${cs})">` + path('M -1.5,0.4 Q 0,0.66 1.5,0.4 L 1.5,1.4 L -1.5,1.4 Z', o.mask) + line('M -0.9,0.75 Q -0.3,0.95 0.1,0.8 M 0.3,1.0 Q 0.7,0.95 1.0,0.7', mul(o.mask, 1.5), 0.05) + `</g>` + poly([[-0.95, 1.02], [0.95, 1.02], [0.1, 1.85]], mul(o.mask, 0.85));
    const pick = (v, i) => (Array.isArray(v) ? v[i] : v);
    if (o.hairFront) s += o.hairFront;
    [-1, 1].forEach((sd, i) => { s += `<g transform="translate(${sd * 0.52 + tx},${pick(e.browY, i) - (o.browPop || 0)}) rotate(${sd * pick(e.browRot, i)})">` + line('M -0.36,0.02 Q 0,-0.08 0.36,0.02', o.brow || mul(o.hair, 0.6), 0.15) + `</g>`; });
    if (o.hat) s += `<g transform="translate(0,-0.2)">${o.hat}</g>`;
    return s;
  }

  function hatGambler(c) {
    const crown = 'M -1.22,-0.95 C -1.3,-1.5 -1.12,-1.98 -0.76,-2.04 Q -0.36,-2.09 0,-1.86 Q 0.36,-2.09 0.76,-2.04 C 1.12,-1.98 1.3,-1.5 1.22,-0.95 Z';
    const cc = uid('hc');
    let s = `<clipPath id="${cc}"><path d="${crown}"/></clipPath>` + path(crown, c.crown);
    s += `<g clip-path="url(#${cc})">` + path('M 0.25,-2.4 L 1.5,-2.4 L 1.5,-0.9 L 0.55,-0.9 Z', mul(c.crown, 0.84)) + path('M -0.14,-1.96 Q 0,-1.66 -0.05,-1.42', 'none', `stroke="${mul(c.crown, 0.8)}" stroke-width="0.07" stroke-linecap="round"`) +
      rect(-1.4, -1.36, 2.8, 0.2, c.band) + rect(-1.4, -1.36, 2.8, 0.06, mul(c.band, 1.15)) + `</g>`;
    s += path('M -2.12,-1.12 Q -2.02,-0.8 0,-0.74 Q 2.02,-0.8 2.12,-1.12 Q 1.6,-1.27 0,-1.24 Q -1.6,-1.27 -2.12,-1.12 Z', c.brim);
    s += path('M -2.12,-1.12 Q -2.02,-0.8 0,-0.74 Q 2.02,-0.8 2.12,-1.12 Q 1.9,-0.92 0,-0.88 Q -1.9,-0.92 -2.12,-1.12 Z', mul(c.brim, 0.8));
    return s;
  }

  // arm poses: [elbow, wrist] for the right arm (mirrored for the left), in body units
  const ARMP = {
    rest: [[1.24, -2.25], [1.27, -1.62]], hip: [[1.5, -2.2], [0.95, -1.62]], up: [[1.55, -2.5], [1.75, -3.25]],
    point: [[1.6, -2.75], [2.25, -2.95]], present: [[1.38, -2.2], [2.0, -2.48]], chin: [[1.34, -2.12], [0.62, -2.98]],
    wave: [[1.5, -2.55], [1.8, -3.4]], shrug: [[1.5, -2.28], [2.02, -2.8]], chest: [[1.42, -2.12], [0.45, -2.35]],
    fistUp: [[1.5, -2.45], [1.52, -3.3]], out: [[1.45, -2.3], [1.85, -1.8]],
    runF: [[1.42, -2.3], [1.22, -2.92]], runB: [[1.38, -2.4], [1.66, -1.9]], swingF: [[1.22, -2.25], [1.42, -1.68]], swingB: [[1.27, -2.25], [1.12, -1.64]],
    reins: [[1.3, -2.2], [0.5, -1.74]],
    hold: [[1.36, -2.2], [1.86, -2.4]], show: [[1.7, -2.4], [2.25, -3.0]], carry: [[1.3, -2.25], [1.5, -1.75]],
    aim: [[1.75, -2.9], [2.5, -2.96]], aimUp: [[1.62, -2.5], [1.95, -3.25]], aimLow: [[1.42, -2.25], [2.05, -2.12]],
  };
  const HANDP = { rest: 'mitt', hip: 'fist', up: 'open', point: 'point', present: 'open', chin: 'fist', wave: 'open', shrug: 'open', chest: 'mitt', fistUp: 'fist', out: 'open', runF: 'fist', runB: 'fist', swingF: 'mitt', swingB: 'mitt', reins: 'fist', aim: 'gun', aimUp: 'gun', aimLow: 'gun' };
  const armPts = (pose, sd) => { const p = ARMP[pose] || ARMP.rest; return [[sd * 1.0, -2.95], [sd * p[0][0], p[0][1]], [sd * p[1][0], p[1][1]]]; };
  const lerpPts = (A, B, f) => A.map((p, i) => [p[0] + (B[i][0] - p[0]) * f, p[1] + (B[i][1] - p[1]) * f]);

  // Hands are swapped drawings, like Rover's: one soft mitten silhouette, stubby fingers that touch each other,
  // the thumb always on the "up" side so a pointing hand reads as index + thumb (never a lone middle finger).
  // Local frame: x runs along the forearm, origin at the wrist. up = the thumb side.
  function hand(shape, x, y, ang, sd, skin, flip, fx) {
    const cr = mul(skin, 0.78), u = flip ? sd : -sd;
    let s = `<g transform="translate(${r1(x * 100) / 100},${r1(y * 100) / 100}) rotate(${r1(ang)})">`;
    const blob = (len, hw) => path(`M -0.04,${-hw * 0.9} C ${len * 0.4},${-hw * 1.22} ${len * 0.96},${-hw * 1.1} ${len},0 C ${len * 0.96},${hw * 1.1} ${len * 0.4},${hw * 1.22} -0.04,${hw * 0.9} C -0.1,${hw * 0.4} -0.1,${-hw * 0.4} -0.04,${-hw * 0.9} Z`, skin);
    const thumb = (x0, y0, x1, y1) => line(`M ${x0},${u * y0} L ${x1},${u * y1}`, skin, 0.155);
    if (shape === 'open') {
      // four short fingers, side by side, middle one longest
      [[0.195, 0.66, 0.215], [0.066, 0.73, 0.072], [-0.066, 0.7, -0.072], [-0.195, 0.61, -0.215]].forEach(([y0, tip, y1]) => { s += line(`M 0.34,${u * y0} L ${tip},${u * y1}`, skin, 0.158); });
      s += thumb(0.14, 0.2, 0.3, 0.4) + blob(0.5, 0.27);
      for (const yy of [0.065, -0.065]) s += line(`M 0.47,${u * yy} L 0.58,${u * yy * 1.08}`, cr, 0.028);
      s += line(`M 0.1,${-u * 0.1} Q 0.24,${-u * 0.02} 0.3,${u * 0.14}`, cr, 0.035);
    } else if (shape === 'point') {
      s += line(`M 0.3,${u * 0.13} L 0.69,${u * 0.13}`, skin, 0.16) + thumb(0.12, 0.2, 0.27, 0.38) + blob(0.52, 0.27);
      s += line(`M 0.36,${u * 0.02} L 0.47,${u * 0.02}`, cr, 0.032) + line(`M 0.37,${-u * 0.1} L 0.47,${-u * 0.1}`, cr, 0.032);
    } else if (shape === 'mitt') {
      s += thumb(0.18, 0.18, 0.36, 0.33) + blob(0.72, 0.25) + line(`M 0.5,${u * 0.07} L 0.62,${u * 0.075}`, cr, 0.03) + line(`M 0.5,${-u * 0.06} L 0.62,${-u * 0.065}`, cr, 0.03);
    } else if (shape === 'hold' && fx && fx.item) {
      // HOLDING LAW: an object is never pasted next to a hand. It is layered inside the hand and it stays upright
      // whatever the arm does. 'palm' items (book, coins, plate) rest on the palm: fingers behind, thumb on top.
      // 'grip' items (sack, bottle, handle) pass through the fist: object first, fist over it, thumb last.
      const it = fx.item, at = `<g transform="translate(0.3,${r1(u * 0.04 * 100) / 100}) rotate(${r1(-ang)})">${it.svg}</g>`;
      if (it.mode === 'grip') {
        s += at + blob(0.54, 0.27);
        for (const yy of [0.065, -0.065]) s += line(`M 0.38,${u * yy} L 0.48,${u * yy * 1.1}`, cr, 0.032);
        s += line(`M 0.14,${u * 0.25} L 0.32,${u * 0.28}`, skin, 0.15);
      } else {
        [[0.19, 0.6], [0.065, 0.66], [-0.065, 0.64], [-0.19, 0.56]].forEach(([y0, tip]) => { s += line(`M 0.3,${u * y0} L ${tip},${u * y0 * 1.05}`, skin, 0.155); });
        s += blob(0.5, 0.26) + at + line(`M 0.1,${u * 0.2} L 0.36,${u * 0.24}`, skin, 0.16) + line(`M 0.2,${u * 0.12} L 0.4,${u * 0.15}`, cr, 0.03);
      }
    } else if (shape === 'gun') {
      // A revolver held properly: the grip sits inside the fist, the frame rests on top of the knuckles, the barrel
      // continues the forearm line, the index lies along the trigger guard and the thumb wraps behind the hammer.
      const Y = (v) => r1(u * v * 100) / 100, m = '#33323a', m2 = '#56555e', wood = '#6d4a2f';
      const P = (a, col) => poly(a.map((q) => [q[0], u * q[1]]).map((q) => [q[0] * 100, q[1] * 100]), col, 'transform="scale(0.01)"');
      s += `<g transform="translate(0.3,${Y(0.2)}) scale(0.92) translate(-0.3,${-Y(0.2)})">`;
      s += line(`M 0.46,${Y(0.22)} L 0.14,${Y(-0.2)}`, wood, 0.25) + line(`M 0.4,${Y(0.2)} L 0.12,${Y(-0.17)}`, mul(wood, 1.25), 0.07);
      s += P([[0.8, 0.5], [1.6, 0.5], [1.6, 0.37], [0.8, 0.37]], m) + P([[0.8, 0.35], [1.32, 0.35], [1.32, 0.28], [0.8, 0.28]], m2) + P([[1.48, 0.5], [1.58, 0.5], [1.57, 0.58]], m);
      s += P([[0.34, 0.56], [0.86, 0.56], [0.86, 0.2], [0.52, 0.2], [0.34, 0.38]], m) + P([[0.5, 0.54], [0.8, 0.54], [0.8, 0.24], [0.5, 0.24]], m2) + P([[0.5, 0.45], [0.8, 0.45], [0.8, 0.42], [0.5, 0.42]], m) + P([[0.5, 0.35], [0.8, 0.35], [0.8, 0.32], [0.5, 0.32]], m);
      s += P([[0.28, 0.56], [0.4, 0.56], [0.33, 0.72], [0.22, 0.67]], m) + line(`M 0.52,${Y(0.2)} Q 0.63,${Y(0.0)} 0.79,${Y(0.2)}`, m, 0.05);
      const gunFx = () => {
      if (fx && fx.flash) {
        const R = fx.flash === 1 ? 0.62 : 0.34, star = (r, col) => { const a = []; for (let i = 0; i < 16; i++) { const rr = i % 2 ? r * 0.45 : r * (i % 4 ? 0.8 : 1), an = (i / 16) * Math.PI * 2; a.push([(1.75 + Math.cos(an) * rr * 1.25) * 100, (u * 0.43 + Math.sin(an) * rr) * 100]); } return poly(a, col, 'transform="scale(0.01)"'); };
        s += star(R, '#f59a2f') + star(R * 0.68, '#fbd75a') + star(R * 0.36, '#fff4c9');
      }
      if (fx && fx.smoke != null) for (let i = 0; i < 3; i++) s += circ(1.7 + fx.smoke * 0.05 + i * 0.12, u * (0.5 + fx.smoke * 0.16 + i * 0.14), 0.12 + fx.smoke * 0.035 + i * 0.03, '#d9d4dc', `opacity="${r1(Math.max(0, 0.7 - fx.smoke * 0.11))}"`);
      }; gunFx(); s += `</g>`;
      s += blob(0.52, 0.27) + line(`M 0.36,${Y(0.17)} L 0.6,${Y(0.2)}`, skin, 0.135) + line(`M 0.08,${Y(0.2)} L 0.36,${Y(0.43)}`, skin, 0.15);
      for (const yy of [-0.02, -0.13]) s += line(`M 0.38,${Y(yy)} L 0.47,${Y(yy * 1.05)}`, cr, 0.03);
    } else {
      // fist: knuckle creases on the front, thumb folded across
      s += blob(0.54, 0.28);
      for (const yy of [0.065, -0.065]) s += line(`M 0.38,${u * yy} L 0.48,${u * yy * 1.1}`, cr, 0.032);
      s = s.replace(/$/, '') ; s += line(`M 0.14,${u * 0.25} L 0.3,${u * 0.3}`, skin, 0.15) + line(`M 0.1,${u * 0.12} Q 0.26,${u * 0.2} 0.4,${u * 0.16}`, cr, 0.03);
    }
    return s + `</g>`;
  }
  function armSvg(p, sd, c, shape, flip, fx) {
    const d = `M ${p[0][0]},${p[0][1]} L ${p[1][0]},${p[1][1]} L ${p[2][0]},${p[2][1]}`;
    const dx = p[2][0] - p[1][0], dy = p[2][1] - p[1][1], L = Math.hypot(dx, dy) || 1, ang = (Math.atan2(dy, dx) * 180) / Math.PI;
    const slv = (sd < 0 ? c.sleeveL : c.sleeveR) || c.sleeve, hnd = (sd < 0 ? c.handL : c.handR) || c.hand;
    return hand(shape, p[2][0] + (dx / L) * 0.1, p[2][1] + (dy / L) * 0.1, ang, sd, hnd, flip, fx) + line(d, slv, 0.54) +
      line(`M ${p[2][0] - (dy / L) * 0.21},${p[2][1] + (dx / L) * 0.21} L ${p[2][0] + (dy / L) * 0.21},${p[2][1] - (dx / L) * 0.21}`, mul(slv, 0.8), 0.1);
  }

  // Acting: a list of keys { t, L, R, hL, hR, expr, gaze, tilt }. Values carry forward. Pose to pose on twos:
  // one anticipation drawing before a change, the new pose overshoots for one drawing, settles on the next, then holds.
  function resolveAct(o, tt) {
    const base = { L: (o.arms || {}).L || 'rest', R: (o.arms || {}).R || 'rest', expr: o.expr || 'neutral', gaze: o.gaze || [0, 0], tilt: o.tilt || 0 };
    let st = base, prev = base, last = -9, next = null, key = null;
    const keys = o.act || (!o.gait && !o.dieAt && !o.noAuto && !o.still ? (o._auto || (o._auto = autoAct(o))) : []);
    for (const k of keys) { if (k.t <= tt + 1e-6) { prev = st; st = Object.assign({}, st, k); last = k.t; key = k; } else { next = Object.assign({}, st, k); next.t = k.t; break; } }
    return { st, prev, key, age: Math.round((tt - last) * 12), next, toNext: next ? Math.round((next.t - tt) * 12) : 99 };
  }
  function idleGlance(seed, tt) { const R = rng(950 + (seed || 0) * 17); let b = 0.9 + R() * 1.4, d = R() > 0.5 ? 1 : -1; while (b < tt - 0.55) { b += 3.0 + R() * 3.2; d = R() > 0.5 ? 1 : -1; } return tt >= b && tt < b + 0.55 ? d * 0.3 : 0; }
  // a talker with no written acting gets gestures of its own: a new pose every 0.7 to 1.3 s while the mouth moves, back to the base pose after
  const TALKG = ['present', 'shrug', 'chest', 'present', 'chin'];
  function autoAct(o) {
    const b = { L: (o.arms || {}).L || 'rest', R: (o.arms || {}).R || 'rest' }, ok = (k) => !(o.holds && o.holds[k]) && ['rest', 'hip', 'present', 'shrug', 'chest'].includes(b[k]);
    const R = rng(700 + (o.seed || 0) * 7), keys = []; let gi = Math.floor(R() * 5);
    // fidgets while silent: the head tips another way, a hand goes to the hip or the chin and comes back
    const calm = (k) => !(o.holds && o.holds[k]) && (b[k] === 'rest' || b[k] === 'hip'), inTalk = (x) => (o.talk || []).some((w) => x >= w[0] - 0.25 && x < w[1] + 0.35);
    for (let tt = 0.9 + R() * 1.6; tt < 9; tt += 2.6 + R() * 2.4) { const r1_ = R(), r2_ = R(), r3_ = R(); if (inTalk(tt)) continue; const key = { t: Math.round(tt * 12) / 12, tilt: (o.tilt || 0) + Math.round((r1_ - 0.5) * 6) };
      if (r2_ < 0.5) { const k = r3_ > 0.5 ? 'R' : 'L'; if (calm(k)) key[k] = keys.length && keys[keys.length - 1][k] && keys[keys.length - 1][k] !== b[k] ? b[k] : (b[k] === 'rest' ? (r3_ * 7 % 1 > 0.8 ? 'chin' : 'hip') : 'rest'); }
      keys.push(key); }
    for (const w of o.talk || []) { let tt = w[0] + 0.08;
      while (tt < w[1] - 0.3) { const first = R() > 0.5 ? 'R' : 'L', k = ok(first) ? first : ok(first === 'R' ? 'L' : 'R') ? (first === 'R' ? 'L' : 'R') : null, key = { t: Math.round(tt * 12) / 12, tilt: (o.tilt || 0) + Math.round((R() - 0.5) * 8) };
        if (k) { let g = TALKG[gi++ % 5]; if (g === b[k]) g = TALKG[gi++ % 5]; key[k] = g; const ot = k === 'R' ? 'L' : 'R'; if (ok(ot)) key[ot] = b[ot]; }
        keys.push(key); tt += 0.7 + R() * 0.6; }
      keys.push({ t: Math.round(w[1] * 12) / 12, L: b.L, R: b.R, tilt: o.tilt || 0 }); }
    return keys.sort((a, c) => a.t - c.t);
  }
  const mixExpr = (a, b) => { const o = Object.assign({}, b); for (const k of Object.keys(b)) if (typeof b[k] === 'number' && typeof a[k] === 'number') o[k] = (a[k] + b[k]) / 2; return o; };
  function autoBlink(seed, tt) { const R = rng(900 + (seed || 0) * 13); let b = 0.6 + R() * 1.6; while (b < tt - 0.17) b += 2.4 + R() * 1.8; return tt >= b && tt < b + 0.17; }

  // dieAt: { t, dir } - dir is the way the body falls (+1 = toward screen right), normally away from the shooter
  function deathState(d, tt) {
    const age = Math.round((tt - d.t) * 12); if (age < 0) return null;
    const dir = d.dir || 1, a = Math.min(age, 7), R = [9, 24, 48, 76, 95, 88, 90, 90][a], dy = [-0.22, -0.34, -0.2, -0.05, 0, 0.05, 0, 0][a];
    return { age, dir, rot: dir * R, dy, expr: age < 2 ? 'shock' : 'dead', arm: age < 4 ? 'up' : 'rest', down: age >= 4 };   // once down the arms lie along the body (stretched out they stood straight up and through the floor)
  }
  function puppet(o) {
    const c = o.look, t = o.t || 0, tt = twos(t), A = resolveAct(o, tt), st = Object.assign({}, A.st);
    if (st.expr === 'wink' && A.key && !(A.age >= 1 && A.age <= 3)) st.expr = A.age < 1 ? 'smug' : 'proud';
    const D = o.dieAt ? deathState(o.dieAt, tt) : null;
    if (D) { st.expr = D.expr; st.L = D.arm; st.R = D.arm; st.hL = 'open'; st.hR = 'open'; st.tilt = 0; st.gaze = [0, D.age < 2 ? -0.3 : 0]; }
    const G = o.gait && !D ? gaitState(o.gait, tt) : null;
    if (G) { if (!o.act && !(o.arms && o.arms.L)) st.L = G.arms.L; if (!o.act && !(o.arms && o.arms.R)) st.R = G.arms.R; }
    const talking = !D && (o.talk || []).some((w) => tt >= w[0] && tt < w[1]);
    const tk = Math.floor(tt * 12 + 0.001), talkShape = talking ? TALK[(tk * 5 + (tk >> 2) + (o.seed || 0)) % TALK.length] : null;
    const bob = G ? -G.bob : Math.sin(tt * 2.1 + (o.seed || 0)) * 0.06 - (talking && talkShape !== 'mm' && talkShape !== 'flat' ? 0.03 : 0);
    // girth (look option, 1 = everyone's build): a heavy character gets a wider torso with a belly curve, slightly wider legs, and arms set further out
    const GI = c.girth || 1, gx = GI !== 1 ? (GI - 1) * 1.05 : 0;
    const torso = GI > 1.1 ? 'M -0.98,-1.1 C -1.14,-1.5 -1.12,-2.3 -1.0,-2.75 Q -0.98,-3.25 -0.55,-3.25 L 0.55,-3.25 Q 0.98,-3.25 1.0,-2.75 C 1.12,-2.3 1.14,-1.5 0.98,-1.1 Z' : 'M -1.05,-1.1 L -1.05,-2.75 Q -1.05,-3.25 -0.55,-3.25 L 0.55,-3.25 Q 1.05,-3.25 1.05,-2.75 L 1.05,-1.1 Z';
    const ct = uid('to');
    // arms
    const arms = { back: '', front: '' };
    for (const [key, sd] of [['L', -1], ['R', 1]]) {
      let p = armPts(st[key], sd);
      if (!G && !D && st[key] !== A.prev[key] && A.age < 2) p = lerpPts(armPts(A.prev[key], sd), p, A.age === 0 ? 1.13 : 1.04);
      if (A.next && A.toNext === 1 && A.next[key] !== st[key]) p = lerpPts(p, armPts(A.next[key], sd), -0.1);
      if (st[key] === 'wave') { const w = Math.sin(tt * Math.PI * 2 * 3) * 0.22; p[2][0] += w; p[1][0] += w * 0.25; }
      if (talking && (st[key] === 'present' || st[key] === 'point' || st[key] === 'up')) { const w = Math.sin(tt * 11 + sd) * 0.05; p[2][1] += w; }
      let shape = st['h' + key] || (o.hands || {})[key] || HANDP[st[key]] || 'fist';
      let fx = null;
      if (o.holds && o.holds[key] && !D) { shape = 'hold'; fx = { item: o.holds[key] }; }
      // drawing a gun: two speed arcs follow the hand on the drawing where the weapon comes out
      let swoosh = '';
      if (shape === 'gun' && !D && st[key] !== A.prev[key] && A.age === 0 && HANDP[A.prev[key]] !== 'gun') { const q = armPts(A.prev[key], sd)[2]; swoosh = line(`M ${q[0]},${q[1]} Q ${(q[0] + p[2][0]) / 2 + sd * 0.5},${(q[1] + p[2][1]) / 2 + 0.3} ${p[2][0]},${p[2][1] + 0.25}`, '#f6efe2', 0.09, 'opacity="0.8"') + line(`M ${q[0] + sd * 0.2},${q[1] - 0.2} Q ${(q[0] + p[2][0]) / 2 + sd * 0.75},${(q[1] + p[2][1]) / 2} ${p[2][0] + sd * 0.1},${p[2][1] - 0.05}`, '#f6efe2', 0.05, 'opacity="0.6"'); }
      if (shape === 'gun' && o.fireAt) { // a shot: flash + kick on the first drawing, smaller on the second, then smoke
        const ages = o.fireAt.map((ft) => Math.round((tt - ft) * 12)).filter((a) => a >= 0 && a < 8), fa = ages.length ? Math.min.apply(null, ages) : -1;
        if (fa === 0) { fx = { flash: 1 }; p[2][1] -= 0.2; p[1][1] -= 0.06; } else if (fa === 1) { fx = { flash: 2 }; p[2][1] -= 0.1; } else if (fa > 1) fx = { smoke: fa - 2 };
      }
      arms[p[2][1] < -2.9 || st[key] === 'chest' ? 'front' : 'back'] += (gx ? `<g transform="translate(${sd * gx},0)">` : '') + swoosh + armSvg(p, sd, c, shape, st[key] === 'rest' || st[key] === 'chest', fx) + (gx ? '</g>' : '');
    }
    let s = `<g transform="translate(${r1(o.x)},${r1(o.y)}) scale(${o.u})">`;
    // startle hop: a character that turns to 'shock' (or a key with hop: n) leaves the ground for three drawings,
    // lands with a tiny dip, then settles. On twos, like every other move.
    const hk = A.key && (A.key.hop || (A.key.expr === 'shock' && A.prev.expr !== 'shock' ? 1 : 0));
    const hop = hk && A.age < 5 ? [0.3, 0.46, 0.24, -0.05, -0.02][A.age] * (hk === true ? 1 : hk) : 0;
    if (D) {
      const k = Math.min(1, D.age / 4);
      s += ell(0.25 + D.dir * 2.7 * k, 0, 1.9 + 1.7 * k, 0.3 + 0.08 * k, '#000', 'opacity="0.28" filter="url(#soft)"');
      // the body turns about the feet, so lying down its centre line is ON the ground line and its lower half would be
      // under the floor (a 3D floor hides it: "the body goes through the ground"): lift it by half its width as it goes down
      const lieUp = k * 1.3 * (c.girth || 1);
      s += `<g transform="translate(0,${r1(-lieUp * 100) / 100}) rotate(${D.rot}) translate(0,${D.dy})">`;
    } else {
      if (!o.noShadow) s += ell(0.25, 0, 1.9 * (1 - Math.max(0, hop) * 0.7), 0.3 * (1 - Math.max(0, hop) * 0.5), '#000', 'opacity="0.28" filter="url(#soft)"');
      s += `<g transform="translate(0,${-hop})${G || o.seated || o.still ? '' : ` rotate(${Math.round(Math.sin(tt * 0.85 + (o.seed || 0) * 1.7) * 140) / 100})`}">`;
    }
    const LO = G ? `<g transform="rotate(${G.lean} 0 -1.3)">` : '', LC = G ? `</g>` : '';
    let b = '';
    let legs = '';
    if (!o.seated) { const LG = G ? G.legs : { L: { lift: 0, dx: 0 }, R: { lift: 0, dx: 0 } }; legs = (G ? poly([[-0.78, -1.85], [0.78, -1.85], [0.96, -1.28], [-0.96, -1.28]], c.pants) : '') + legSvg(-1, LG.L, c) + legSvg(1, LG.R, c); } // hips: the torso bobs and leans over the legs in a gait, this keeps them joined
    if (GI !== 1) { legs = `<g transform="scale(${1 + (GI - 1) * 0.6},1)">${legs}</g>`; b += `<g transform="scale(${GI},1)">`; }
    if (c.skirt) b += path('M -1.05,-1.45 L 1.05,-1.45 L 1.32,-0.24 L -1.32,-0.24 Z', c.skirt) + path('M 0.3,-1.45 L 1.05,-1.45 L 1.32,-0.24 L 0.5,-0.24 Z', mul(c.skirt, 0.88));
    b += `<clipPath id="${ct}"><path d="${torso}"/></clipPath>` + path(torso, c.top);
    b += `<g clip-path="url(#${ct})">${c.overlay || ''}` + ell(0, -3.24, 0.9, 0.16, '#000', 'opacity="0.1"') + `</g>`;
    if (c.overTorso) b += c.overTorso;
    if (GI !== 1) b += '</g>';
    b += arms.back;
    if (o.prop) b += o.prop;
    const bodyDy = G ? bob : bob * 0.4;
    s += LO + (c.backLayer ? `<g transform="translate(0,${bodyDy * 0.5})">${c.backLayer}</g>` : '') + LC + legs + LO + `<g transform="translate(0,${bodyDy})">${b}</g>`;
    const blink = !D && ((o.blinkAt != null && tt >= o.blinkAt && tt < o.blinkAt + 0.17) || (!o.noBlink && autoBlink(o.seed, tt)));
    let glT = 0;
    if (!D && !o.still && !(A.key && A.age < 6)) { const gl = idleGlance(o.seed, tt); glT = gl; if (gl) st.gaze = [Math.max(-1, Math.min(1, (st.gaze || [0, 0])[0] + gl)), (st.gaze || [0, 0])[1]]; }
    if (D && D.age >= 1) b += circ(0.12, -2.45, 0.2, '#7d1f1f') + circ(0.2, -2.3, 0.09, '#7d1f1f');
    const changed = st.expr !== A.prev.expr && A.age === 0;
    const tilt = st.tilt + (st.tilt !== A.prev.tilt && A.age === 0 ? (st.tilt - A.prev.tilt) * 0.25 : 0) + (D || G || o.still ? 0 : Math.sin(tt * 1.3 + (o.seed || 0) * 2.3) * 2.4 + (talking ? Math.sin(tt * 6.5 + (o.seed || 0)) * 1.6 : 0));
    if (o.noHead) s += ell(0, -3.26, 0.34, 0.12, '#7d1f1f'); else s += `<g transform="translate(0,${-4.45 + bob - (changed ? 0.05 : 0)}) rotate(${tilt})">` + head(Object.assign({}, c.head, D ? { hat: null, brimShadow: false } : {}, { expr: changed && !D && typeof st.expr === 'string' && typeof A.prev.expr === 'string' && EXPR[st.expr] && EXPR[A.prev.expr] ? mixExpr(EXPR[A.prev.expr], EXPR[st.expr]) : st.expr, gaze: st.gaze, blink, face: o.face, mask: o.mask, talkShape, browPop: changed ? 0.09 : 0, turn: Math.max(-1, Math.min(1, (st.turn != null ? st.turn : o.turn != null ? o.turn : G ? G.turn : 0) + glT * 0.2)), earTurn: (st.turn != null ? st.turn : o.turn != null ? o.turn : G ? G.turn : 0) })) + `</g>`;
    s += `<g transform="translate(0,${bodyDy})">${arms.front}</g>`;
    s += LC;
    s += `</g>`;
    if (D) {
      // impact flash on the first drawing, the hat arcs away and lands past the head, dust when the body hits the ground
      if (D.age === 0) { const a = []; for (let i = 0; i < 12; i++) { const rr = i % 2 ? 0.25 : 0.6, an = (i / 12) * Math.PI * 2; a.push([Math.cos(an) * rr * 100, (-2.5 + Math.sin(an) * rr) * 100]); } s += poly(a, '#fff4c9', 'transform="scale(0.01)"'); }
      if (c.head.hat) { const k = Math.min(1, D.age / 6), hx = D.dir * (0.4 + 7.0 * k), hy = -5.5 * (1 - k) - 2.4 * Math.sin(Math.PI * k) - 0.25 - 1.0 * k; s += `<g transform="translate(${r1(hx * 100) / 100},${r1(hy * 100) / 100}) rotate(${r1(D.dir * (k < 1 ? k * 250 : 8))}) translate(0,1.1)">${c.head.hat}</g>`; }
      // (no dust discs on impact: drawn over the lying body they read as pale circles on the character)
    }
    return s + `</g>`;
  }

  function baseMan() {
    const skin = '#e0ae8a', hair = '#1d1719';
    return {
      top: '#8f2a2a', sleeve: '#e2dcce', hand: skin, pants: '#2b2a33', boots: '#17141a',
      overlay:
        poly([[-0.5, -3.3], [0.5, -3.3], [0, -2.5]], '#e2dcce') + poly([[-0.2, -3.3], [0.2, -3.3], [0, -2.95]], skin) +
        poly([[-0.14, -3.02], [0.14, -3.02], [0.2, -2.6], [0, -2.44], [-0.2, -2.6]], '#1f1a1d') +
        line('M 0,-2.45 L 0,-1.3', mul('#8f2a2a', 0.78), 0.06) + [-2.2, -1.9, -1.6].map((y) => circ(0.12, y, 0.05, '#d6a957')).join('') +
        line('M -0.75,-2.0 Q -0.3,-1.7 0.1,-1.95', '#d6a957', 0.05) +
        rect(-1.1, -1.42, 2.2, 0.34, '#2b2a33'),
      overTorso: '',
      head: {
        skin, hair, brow: '#120d0f',
        hairBack: 'M -1.46,-1.2 C -1.6,-0.6 -1.5,-0.1 -1.3,0.05 L -1.1,-0.6 Z M 1.46,-1.2 C 1.6,-0.6 1.5,-0.1 1.3,0.05 L 1.1,-0.6 Z',
        hairFront: path('M -1.36,-1.25 L -1.08,-1.25 Q -1.06,-0.5 -1.22,-0.25 Q -1.4,-0.45 -1.36,-0.95 Z', hair) + path('M 1.36,-1.25 L 1.08,-1.25 Q 1.06,-0.5 1.22,-0.25 Q 1.4,-0.45 1.36,-0.95 Z', hair),
        moustache: path('M -0.62,0.82 Q -0.5,0.52 0,0.6 Q 0.5,0.52 0.62,0.82 Q 0.3,0.7 0,0.74 Q -0.3,0.7 -0.62,0.82 Z', hair) + path('M -0.1,0.98 L 0.1,0.98 L 0,1.14 Z', hair),
        hat: hatGambler({ crown: '#1f1b20', brim: '#2a252b', band: '#7d2424' }),
      },
    };
  }

  function sack(x, y, w, col) {
    return path(`M ${x - w / 2},${y} Q ${x - w * 0.62},${y - w * 0.9} ${x - w * 0.12},${y - w * 1.05} L ${x + w * 0.12},${y - w * 1.05} Q ${x + w * 0.62},${y - w * 0.9} ${x + w / 2},${y} Z`, col) +
      path(`M ${x},${y} L ${x},${y - w * 1.05} L ${x + w * 0.12},${y - w * 1.05} Q ${x + w * 0.62},${y - w * 0.9} ${x + w / 2},${y} Z`, mul(col, 0.84)) + poly([[x - w * 0.16, y - w * 1.02], [x + w * 0.16, y - w * 1.02], [x + w * 0.24, y - w * 1.28], [x - w * 0.24, y - w * 1.28]], mul(col, 1.08)) + rect(x - w * 0.15, y - w * 1.09, w * 0.3, w * 0.07, '#7a5a3a');
  }
  function lamp(x, y, sc, lit) {
    let s = line(`M ${x},${y} L ${x},${y + 10 * sc}`, '#2a2326', 2.5 * sc);
    s += poly([[x - 11 * sc, y + 16 * sc], [x + 11 * sc, y + 16 * sc], [x + 6 * sc, y + 8 * sc], [x - 6 * sc, y + 8 * sc]], '#2a2326');
    s += rect(x - 9 * sc, y + 16 * sc, 18 * sc, 26 * sc, lit ? '#f6c463' : '#59606b', `rx="${3 * sc}"`) + (lit ? rect(x - 4 * sc, y + 22 * sc, 8 * sc, 16 * sc, '#fdeeb5', `rx="${3 * sc}"`) : '');
    s += rect(x - 0.9 * sc, y + 16 * sc, 1.8 * sc, 26 * sc, '#2a2326') + rect(x - 11 * sc, y + 42 * sc, 22 * sc, 6 * sc, '#2a2326', `rx="${2 * sc}"`);
    if (lit) { const tt = twos(NOW), fk = Math.sin(tt * 9 + x) * 4 + Math.sin(tt * 23 + x * 0.7) * 2.5; s += circ(x, y + 29 * sc, r1((70 + fk) * sc), 'url(#glowWarm)', 'style="mix-blend-mode:screen"');
      for (let j = 0; j < 2; j++) { const a = NOW * (2.6 + j * 1.3) + x * 0.1 + j * 2; s += circ(r1(x + Math.cos(a) * (24 + j * 10) * sc), r1(y + 26 * sc + Math.sin(a * 1.7) * 16 * sc), r1(1.9 * sc), '#f6e9c8', 'opacity="0.85"'); } }
    return s;
  }

  const DEFS = `<defs>
    <filter id="soft" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="0.09"/></filter>
    <filter id="softPx" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="10"/></filter>
    <filter id="dof" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="9"/></filter>
    <filter id="dofFg" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="5"/></filter>
    <filter id="lblShadow" x="-20%" y="-40%" width="140%" height="200%"><feDropShadow dx="0" dy="6" stdDeviation="9" flood-color="#000" flood-opacity="0.38"/></filter>
    <radialGradient id="glowWarm"><stop offset="0" stop-color="#ffb347" stop-opacity="0.75"/><stop offset="0.5" stop-color="#ff8a2a" stop-opacity="0.22"/><stop offset="1" stop-color="#ff7a1a" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowSun"><stop offset="0" stop-color="#fff1c2" stop-opacity="0.95"/><stop offset="0.35" stop-color="#ffc56e" stop-opacity="0.45"/><stop offset="1" stop-color="#ff9a55" stop-opacity="0"/></radialGradient>
    <linearGradient id="skyDusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#161b3a"/><stop offset="0.55" stop-color="#2a2f5c"/><stop offset="0.86" stop-color="#5b4a72"/><stop offset="1" stop-color="#a8665f"/></linearGradient>
    <linearGradient id="skyDawn" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2d3566"/><stop offset="0.38" stop-color="#6c5a8c"/><stop offset="0.62" stop-color="#d98a72"/><stop offset="0.8" stop-color="#f6c07a"/><stop offset="1" stop-color="#fbe0a6"/></linearGradient>
    <linearGradient id="skyDay" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7fa6c4"/><stop offset="0.6" stop-color="#b9cfd6"/><stop offset="1" stop-color="#ecdcb6"/></linearGradient>
    <linearGradient id="skySunset" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b3566"/><stop offset="0.45" stop-color="#a25a6c"/><stop offset="0.75" stop-color="#e58a52"/><stop offset="1" stop-color="#f8c873"/></linearGradient>
    <filter id="dof05" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="0.7"/></filter>
    <filter id="dof1" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.3"/></filter>
    <filter id="dof2" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.9"/></filter>
    <filter id="dof3" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.6"/></filter>
    <filter id="dofLite" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="4"/></filter>
    <linearGradient id="gndFar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a3832" stop-opacity="0.7"/><stop offset="1" stop-color="#2a3832" stop-opacity="0"/></linearGradient>
    <linearGradient id="lipG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2c3d35"/><stop offset="0.35" stop-color="#34463a"/><stop offset="1" stop-color="#3b4b3c" stop-opacity="0"/></linearGradient>
    <linearGradient id="skySnow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7f93b0"/><stop offset="0.6" stop-color="#b3c2d6"/><stop offset="1" stop-color="#dfe7f1"/></linearGradient>
    <radialGradient id="glowRed"><stop offset="0" stop-color="#ff3030" stop-opacity="0.8"/><stop offset="1" stop-color="#ff3030" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowNeonC"><stop offset="0" stop-color="#19e3ff" stop-opacity="0.22"/><stop offset="1" stop-color="#19e3ff" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowNeonM"><stop offset="0" stop-color="#ff2bd6" stop-opacity="0.22"/><stop offset="1" stop-color="#ff2bd6" stop-opacity="0"/></radialGradient>
    <radialGradient id="vig" cx="0.5" cy="0.5" r="0.75"><stop offset="0.6" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.34"/></radialGradient>
  </defs>`;

  const skull = (x, y, k) => ell(x, y + 2, 34 * k, 6 * k, '#000', 'opacity="0.22"') + line(`M ${r1(x - 16 * k)},${r1(y - 26 * k)} Q ${r1(x - 44 * k)},${r1(y - 30 * k)} ${r1(x - 46 * k)},${r1(y - 52 * k)} M ${r1(x + 16 * k)},${r1(y - 26 * k)} Q ${r1(x + 44 * k)},${r1(y - 30 * k)} ${r1(x + 46 * k)},${r1(y - 52 * k)}`, '#e8dcc0', 7 * k) + path(`M ${r1(x - 18 * k)},${r1(y - 34 * k)} Q ${r1(x)},${r1(y - 44 * k)} ${r1(x + 18 * k)},${r1(y - 34 * k)} L ${r1(x + 9 * k)},${r1(y)} L ${r1(x - 9 * k)},${r1(y)} Z`, '#efe6d0') + path(`M ${r1(x + 2 * k)},${r1(y - 40 * k)} Q ${r1(x + 12 * k)},${r1(y - 40 * k)} ${r1(x + 18 * k)},${r1(y - 34 * k)} L ${r1(x + 9 * k)},${r1(y)} L ${r1(x + 2 * k)},${r1(y)} Z`, '#d9cfb6') + ell(x - 8 * k, y - 24 * k, 4.4 * k, 6 * k, '#3a2a2c') + ell(x + 8 * k, y - 24 * k, 4.4 * k, 6 * k, '#3a2a2c') + line(`M ${r1(x - 3 * k)},${r1(y - 8 * k)} l 0,${r1(6 * k)} M ${r1(x + 3 * k)},${r1(y - 8 * k)} l 0,${r1(6 * k)}`, '#3a2a2c', 2.2 * k);

  const SERIF = "Georgia, 'Times New Roman', serif";
  const txt = (x, y, str, size, fill, extra) => `<text x="${x}" y="${y}" text-anchor="middle" font-family="${SERIF}" font-weight="700" font-size="${size}" fill="${fill}" ${extra || ''}>${str}</text>`;
  const MASK = '#26252d';
  function extra(c) { // a townsperson built on the same kit
    const d = baseMan();
    d.top = c.top; d.pants = c.pants || '#4a4038'; d.sleeve = c.sleeve || '#d9d2c2';
    d.overlay = poly([[-0.5, -3.3], [0.5, -3.3], [0, -2.5]], '#e2dcce') + poly([[-0.2, -3.3], [0.2, -3.3], [0, -2.95]], c.skin || '#e0ae8a') + line('M 0,-2.45 L 0,-1.3', mul(c.top, 0.78), 0.06) + rect(-1.1, -1.42, 2.2, 0.34, c.pants || '#4a4038');
    d.hand = c.skin || '#e0ae8a';
    d.head = Object.assign({}, d.head, { skin: c.skin || '#e0ae8a', moustache: c.moustache ? d.head.moustache : null, hat: hatGambler(c.hat) });
    return d;
  }

  function dust(x, y, sc, t) { let s = ''; const k = twos(t); for (let i = 0; i < 5; i++) s += circ(x - i * 34 * sc - k * 30, y - (i % 2) * 14 * sc, (26 - i * 3 + k * 8) * sc, '#e6d3ad', `opacity="${r1(0.75 - i * 0.12)}"`); return s; }

  const contact = (x, y, rx, ry, op) => ell(x, y, rx, ry || 12, '#000', `opacity="${op || 0.25}" filter="url(#softPx)"`);

  /* ---------------- camera ---------------- */
  // Rover, measured on 722 shots: under 1 % are static. 67 % drift sideways (median 13 px/s, 27 at the 75th percentile),
  // 39 % sideways + zoom, 28 % sideways only, 27 % zoom only. Always constant speed, already moving on frame 1.
  // vx = px/s the camera trucks to the right (the world slides left). vs = zoom per second (negative = pull-out).
  let CAMO = null;

  /* ---------------- gait: walk and run on twos ---------------- */
  // Front-facing cut-out run (the South Park way): the figure leans into the move, turns its face that way,
  // legs alternate (one planted forward, one kicked up behind), the body drops on contact and rises on the pass,
  // arms pump opposite to the legs. 4 drawings per cycle.
  // RUN: 6 drawings per cycle at 12 a second = contact, push-off, flight for each leg. The planted foot goes from 0.55 u ahead to
  // 0.45 u behind in one drawing, so the body must travel RUN_SPEED_U (12 u per second) for the foot not to slide; in the flight
  // drawing both feet are off the ground. WALK: 4 drawings at 7 a second, WALK_SPEED_U = 1.05 u per second.
  const RUN_SPEED_U = 12, WALK_SPEED_U = 1.05;
  function gaitState(g, tt) {
    const run = g.type === 'run', d = g.dir || 1;
    if (run) {
      const ph = Math.floor(tt * 12 + 0.001 + (g.offset || 0)) % 6, h = ph % 3, lead = ph < 3 ? 'L' : 'R', trail = ph < 3 ? 'R' : 'L';
      const A = [{ lift: 0, dx: d * 0.55 }, { lift: 0.04, dx: -d * 0.45 }, { lift: 0.7, dx: -d * 0.5 }][h], B = [{ lift: 1.1, dx: -d * 0.3 }, { lift: 1.0, dx: d * 0.15 }, { lift: 0.6, dx: d * 0.5 }][h];
      const legs = {}; legs[lead] = A; legs[trail] = B;
      const arms = {}; arms[lead] = 'runB'; arms[trail] = 'runF';
      return { legs, bob: [-0.1, 0.03, 0.18][h], arms, lean: d * (10 + (h === 2 ? 2 : 0)), turn: d };
    }
    const ph = Math.floor(tt * 7 + 0.001 + (g.offset || 0)) % 4, a = 0.5;
    const down = { lift: 0, dx: d * 0.3 * a }, up = { lift: 0.62 * a, dx: -d * 0.34 * a }, passA = { lift: 0.3 * a, dx: 0 }, passB = { lift: 0.04, dx: 0 };
    const legs = [{ L: up, R: down }, { L: passA, R: passB }, { L: down, R: up }, { L: passB, R: passA }][ph];
    const bob = [-0.07, 0.11, -0.07, 0.11][ph] * a;
    const arms = [{ L: 'swingF', R: 'swingB' }, { L: 'rest', R: 'rest' }, { L: 'swingB', R: 'swingF' }, { L: 'rest', R: 'rest' }][ph];
    return { legs, bob, arms, lean: d * 2.5 + (ph % 2 ? 0 : d), turn: d * 0.8 };
  }
  function legSvg(sd, st, c) {
    const x = sd < 0 ? -0.96 : 0.1, lift = st.lift * 0.5, dx = st.dx;
    let s = `<g transform="translate(${r1(dx * 100) / 100},${r1(-lift * 100) / 100})">` + (sd < 0 ? path('M -1.08,0 Q -1.08,-0.52 -0.56,-0.52 Q -0.04,-0.52 -0.04,0 Z', c.boots) : path('M 0.04,0 Q 0.04,-0.52 0.56,-0.52 Q 1.08,-0.52 1.08,0 Z', c.boots)) + `</g>`;
    s += poly([[x, -1.3], [x + 0.86, -1.3], [x + 0.86 + dx, -0.3 - lift], [x + dx, -0.3 - lift]], c.pants);
    if (sd > 0) s += poly([[x, -1.3], [x + 0.3, -1.3], [x + 0.3 + dx, -0.3 - lift], [x + dx, -0.3 - lift]], mul(c.pants, 0.9));
    return s;
  }

  /* ---------------- horse ---------------- */
  // Side view, facing +x (dir flips it). Legs are two segments; angles in degrees from straight down, + = forward.
  const HGAIT = {
    gallop: { n: 12, far: 1, f: [[-22, -80], [32, 6], [58, 48], [8, -14]], h: [[36, 8], [-8, -42], [-52, -58], [6, -44]], bob: [0.05, 0, -0.14, -0.02], pitch: [-3, 0, 3.5, 1] },
    walk: { n: 6, far: 2, f: [[18, 8], [0, 0], [-18, -32], [2, -50]], h: [[-16, -26], [4, -44], [20, 12], [2, 2]], bob: [0, -0.03, 0, -0.03], pitch: [0, 0, 0, 0] },
    stand: { n: 1, far: 0, f: [[2, 0], [2, 0], [2, 0], [2, 0]], h: [[-3, 3], [-3, 3], [-3, 3], [-3, 3]], bob: [0, 0, 0, 0], pitch: [0, 0, 0, 0] },
  };
  const sideEye = (x, y, r, o) => { o = o || {}; return circ(x, y, r, o.white || '#fbf7ee') + (o.slit ? ell(x + r * 0.12, y, r * 0.28, r * 0.78, '#1b1613') : circ(x + r * 0.22, y + r * 0.05, r * 0.55, '#1b1613') + circ(x + r * 0.42, y - r * 0.2, r * 0.18, '#ffffff')) + (o.angry ? line(`M ${r1(x - r * 1.05)},${r1(y - r * 0.9)} Q ${r1(x)},${r1(y - r * 1.35)} ${r1(x + r * 1.1)},${r1(y - r * 0.05)}`, o.lid || '#1b1613', r * 0.3)
      // a calm eye gets an upper lid that sits ON the eye (a dark cap over its top), not an arc floating above it like an eyebrow
      : ((k) => { const w = Math.sqrt(1 - k * k) * 1.02; return `<g transform="rotate(${o.lidRot || 0} ${r1(x)} ${r1(y)})">` + path(`M ${r1(x - r * w)},${r1(y - r * k)} A ${r} ${r} 0 0 1 ${r1(x + r * w)},${r1(y - r * k)} Q ${r1(x)},${r1(y - r * (k + 0.22))} ${r1(x - r * w)},${r1(y - r * k)} Z`, o.lid || '#2a1d17') + `</g>`; })(o.lidK || 0.5)); };
  function horse(o) {
    const c = Object.assign({ coat: '#8a5a3a', dark: '#3a251c', mane: '#2a1c18', blanket: '#8f3b2e', saddle: '#5a3b26' }, o.colors || {});
    const G = HGAIT[o.gait || 'stand'], tt = twos(o.t || 0), ph = Math.floor(tt * G.n + 0.001) % 4, d = o.dir || 1, u = o.u * 1.45; // the horse is drawn bigger than the puppet unit so it does not read as a pony
    const bob = G.bob[ph], pitch = G.pitch[ph];
    const leg = (hx, pose, col, low) => {
      const [U, Lw] = pose, rad = Math.PI / 180, hy = -2.05 + bob;
      const x1 = hx + Math.sin(U * rad) * 0.95, y1 = hy + Math.cos(U * rad) * 0.95, x2 = x1 + Math.sin(Lw * rad) * 0.95, y2 = y1 + Math.cos(Lw * rad) * 0.95;
      const q = (ax, ay, bx, by, wa, wb, col2) => { const dx = bx - ax, dy = by - ay, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, f = (v) => Math.round(v * 100) / 100; return `<path d="M ${f(ax + nx * wa)},${f(ay + ny * wa)} L ${f(bx + nx * wb)},${f(by + ny * wb)} L ${f(bx - nx * wb)},${f(by - ny * wb)} L ${f(ax - nx * wa)},${f(ay - ny * wa)} Z" fill="${col2}"/>`; };
      const f2 = (v) => Math.round(v * 100) / 100, hx2 = x2 + Math.sin(Lw * rad) * 0.2, hy2 = y2 + Math.cos(Lw * rad) * 0.2;
      return q(hx, hy, x1, y1, 0.4, 0.2, col) + `<circle cx="${f2(hx)}" cy="${f2(hy)}" r="0.4" fill="${col}"/><circle cx="${f2(x1)}" cy="${f2(y1)}" r="0.2" fill="${col}"/>` + q(x1, y1, x2, y2, 0.19, 0.15, low) + `<circle cx="${f2(x2)}" cy="${f2(y2)}" r="0.17" fill="${low}"/>` + q(x2, y2, hx2, hy2, 0.17, 0.24, c.mane);
    };
    const farC = mul(c.coat, 0.72), fph = (ph + G.far) % 4;
    let h = '';
    h += leg(1.62, G.f[fph], farC, mul(c.dark, 0.8)) + leg(-1.5, G.h[fph], farC, mul(c.dark, 0.8));
    // tail streams back when moving fast
    h += G.n === 12 ? path(`M -2.1,${-3.35 + bob} Q -3.3,${-3.95 + (ph % 2) * 0.12} -4.2,${-3.3 + (ph % 2) * 0.2} Q -3.3,${-3.15} -2.2,${-2.7 + bob} Z`, c.mane)
      : path(`M -2.15,${-3.3 + bob} Q -3.1,-3.35 -3.15,-2.2 Q -3.15,-1.45 ${Math.round((-2.9 + (G.n === 1 ? Math.sin(tt * 2.6 + o.x) * 0.34 : (ph % 2) * 0.08)) * 100) / 100},-1.05 Q -2.8,-2.0 -2.35,-2.6 Z`, c.mane);
    let up = path('M -2.3,-2.95 Q -2.4,-3.78 -1.5,-3.76 L 1.1,-3.7 Q 2.25,-3.66 2.4,-2.95 Q 2.46,-2.1 1.62,-1.92 Q 0,-1.56 -1.55,-1.92 Q -2.24,-2.12 -2.3,-2.95 Z', c.coat);
    up += path('M -2.22,-2.6 Q -2.1,-2.0 -1.55,-1.92 Q 0,-1.56 1.62,-1.92 Q 2.3,-2.06 2.4,-2.62 Q 1.3,-2.06 0,-2.02 Q -1.3,-2.06 -2.22,-2.6 Z', mul(c.coat, 0.84)) + ell(-1.5, -2.95, 0.62, 0.6, mul(c.coat, 1.08), 'opacity="0.55"') + ell(1.6, -2.9, 0.55, 0.6, mul(c.coat, 1.08), 'opacity="0.55"');
    up += path('M 1.1,-3.45 Q 1.85,-4.25 2.4,-5.0 L 3.3,-4.5 Q 3.0,-3.4 2.38,-2.5 Z', c.coat) + path('M 2.0,-2.9 Q 2.75,-3.6 3.02,-4.4 L 3.3,-4.5 Q 3.0,-3.4 2.38,-2.5 Z', mul(c.coat, 0.84));
    up += poly([[2.46, -5.12], [2.56, -5.86], [2.98, -5.2]], c.coat) + poly([[2.62, -5.22], [2.64, -5.66], [2.88, -5.22]], c.dark);
    up += path('M 2.28,-5.06 Q 2.86,-5.44 3.4,-5.0 L 4.3,-4.16 Q 4.6,-3.84 4.38,-3.56 Q 4.08,-3.3 3.72,-3.52 L 3.3,-3.78 Q 2.9,-3.5 2.6,-3.95 Z', c.coat) + circ(2.98, -4.38, 0.52, c.coat) + path('M 2.62,-4.1 Q 2.9,-3.72 3.34,-3.84 Q 3.0,-3.52 2.6,-3.95 Z', mul(c.coat, 0.84));
    up += path('M 3.9,-4.5 L 4.3,-4.16 Q 4.6,-3.84 4.38,-3.56 Q 4.08,-3.3 3.72,-3.52 L 3.56,-3.62 Q 3.62,-4.1 3.9,-4.5 Z', c.dark) + ell(4.3, -3.9, 0.07, 0.05, '#120d0b') + line('M 3.82,-3.56 Q 4.05,-3.5 4.3,-3.62', '#120d0b', 0.04);
    up += path('M 1.12,-3.5 Q 1.7,-4.5 2.34,-5.22 L 2.86,-5.14 Q 2.3,-4.3 1.84,-3.3 Q 1.5,-3.2 1.12,-3.5 Z', c.mane) + path('M 2.46,-5.2 Q 2.86,-5.46 3.16,-5.12 L 3.1,-4.96 Q 3.02,-5.1 2.94,-5.02 L 2.9,-4.84 Q 2.8,-5.02 2.72,-4.96 L 2.66,-4.8 Q 2.56,-5.0 2.46,-5.2 Z', c.mane) + path('M 2.6,-5.2 Q 2.86,-5.34 3.06,-5.14 Q 2.84,-5.22 2.6,-5.2 Z', mul(c.mane, 1.25));
    up += `<g transform="translate(3.2,-4.74) scale(0.01)">` + sideEye(0, 0, 17, { lidK: 0.64, lidRot: 14 }) + `</g>`; // lid a touch higher, parallel to the cheek strap
    up += line('M 3.74,-4.56 L 3.96,-3.5 M 2.78,-4.5 L 3.8,-4.24', '#3a2a20', 0.07);
    // tack
    up += line('M -0.05,-3.6 L -0.05,-1.84', '#3a2a20', 0.16) + path('M -1.0,-3.78 L 0.8,-3.78 L 0.9,-3.0 Q -0.1,-2.82 -1.1,-3.0 Z', c.blanket) + line('M -1.02,-3.2 Q -0.1,-3.02 0.86,-3.2', mul(c.blanket, 1.35), 0.07);
    up += path('M -0.95,-3.82 Q -0.9,-4.2 -0.6,-4.02 L 0.45,-4.0 Q 0.62,-4.3 0.78,-4.0 L 0.72,-3.66 L -0.9,-3.66 Z', c.saddle);
    let near = leg(1.5, G.f[ph], c.coat, c.dark) + leg(-1.62, G.h[ph], c.coat, c.dark);
    const rot = `rotate(${pitch} 0 -2.7) translate(0,${bob})`;
    let s = `<g transform="translate(${r1(o.x)},${r1(o.y)}) scale(${u})">` + ell(0.2, 0.02, 3.2, 0.3, '#000', 'opacity="0.28" filter="url(#soft)"');
    s += `<g transform="scale(${d},1)">` + h + `<g transform="${rot}">${up}</g>` + near + `</g></g>`;
    if (o.rider) {
      // the rider is the same front puppet, seated: no legs of its own, one leg hangs down the near flank
      const R = o.rider, rc = R.look, ry = o.y + (-3.86 + bob) * u + 1.1 * o.u, rx = o.x + d * -0.12 * u;
      s += puppet(Object.assign({ arms: { L: 'reins', R: 'reins' } }, R, { x: rx, y: ry, u: o.u, seated: true, noShadow: true, turn: d * 0.9, tilt: d * (G.n === 12 ? 5 : 0) + (R.tilt || 0) }));
      s += `<g transform="translate(${r1(o.x)},${r1(o.y)}) scale(${u})"><g transform="scale(${d},1)"><g transform="${rot}">` +
        `<g transform="translate(0.05,-3.72) scale(0.72) translate(-0.05,3.72)">` + line('M 0.05,-3.72 L 0.3,-2.55', rc.pants, 0.78) + line('M 0.3,-2.45 L 0.34,-2.1', '#3a2a20', 0.07) + path('M -0.02,-2.5 L 0.62,-2.5 L 0.66,-2.2 Q 0.95,-2.2 0.98,-1.98 L -0.04,-1.98 Z', rc.boots) + `</g>` +
        line(`M 3.95,-3.72 Q 2.2,-3.4 0.5,-4.28`, '#3a2a20', 0.05) + `</g></g></g>`;
    }
    return s;
  }

  /* ---------------- captions ---------------- */
  const cap = (x, y, str, size) => `<text x="${x}" y="${y}" text-anchor="middle" font-family="Inter, Arial, sans-serif" font-weight="800" font-size="${size || 34}" letter-spacing="-1" fill="#f6efe2">${str}</text>`;
  /* ---------------- cast builder ---------------- */
  const HAIR = {
    // hatless caps (drawn over the skull top), back shapes (drawn behind the head)
    slick: (c) => ({ front: path('M -1.38,-0.42 C -1.46,-1.3 -0.9,-1.72 0,-1.7 C 0.9,-1.72 1.46,-1.3 1.38,-0.42 L 1.2,-0.62 Q 1.08,-1.12 0.35,-1.2 Q -0.2,-1.02 -0.75,-1.14 Q -1.14,-1.0 -1.2,-0.62 Z', c) + line('M -0.5,-1.5 Q 0.1,-1.62 0.7,-1.42', mix(c, '#a89a90', 0.3), 0.06), back: 'M -1.46,-1.0 C -1.6,-0.5 -1.5,-0.05 -1.3,0.1 L -1.1,-0.6 Z M 1.46,-1.0 C 1.6,-0.5 1.5,-0.05 1.3,0.1 L 1.1,-0.6 Z' }),
    balding: (c) => ({ front: path('M -1.39,-0.4 C -1.39,-1.05 -1.1,-1.55 0,-1.55 C 1.1,-1.55 1.39,-1.05 1.39,-0.4 L 1.2,-0.6 Q 1.05,-1.2 0.4,-1.34 Q 0,-1.24 -0.4,-1.34 Q -1.05,-1.2 -1.2,-0.6 Z', c) + line('M -0.6,-1.44 Q 0,-1.52 0.6,-1.44', mix(c, '#8a8580', 0.4), 0.05), back: 'M -1.48,-0.9 C -1.62,-0.4 -1.5,0.1 -1.28,0.22 L -1.1,-0.5 Z M 1.48,-0.9 C 1.62,-0.4 1.5,0.1 1.28,0.22 L 1.1,-0.5 Z' }),
    bun: (c) => ({ front: path('M -1.4,-0.15 C -1.5,-1.3 -0.9,-1.75 0,-1.72 C 0.9,-1.75 1.5,-1.3 1.4,-0.15 L 1.16,-0.5 Q 1.0,-1.12 0,-1.32 Q -1.0,-1.12 -1.16,-0.5 Z', c) + line('M 0,-1.7 L 0,-1.32', mix(c, '#a89a90', 0.3), 0.05), back: 'M -0.5,-1.9 a 0.5,0.5 0 1,0 1,0 a 0.5,0.5 0 1,0 -1,0 Z M -1.48,-0.8 C -1.66,-0.1 -1.56,0.5 -1.3,0.7 L -1.05,-0.2 Z M 1.48,-0.8 C 1.66,-0.1 1.56,0.5 1.3,0.7 L 1.05,-0.2 Z' }),
    kid: (c) => ({ front: path('M -1.4,-0.3 C -1.5,-1.35 -0.9,-1.78 0,-1.75 C 0.9,-1.78 1.5,-1.35 1.4,-0.3 L 1.18,-0.6 Q 1.0,-0.95 0.5,-0.9 Q 0.2,-1.1 -0.3,-0.85 Q -0.9,-0.9 -1.18,-0.55 Z', c), back: 'M -1.46,-1.0 C -1.56,-0.6 -1.5,-0.2 -1.34,-0.05 L -1.1,-0.6 Z M 1.46,-1.0 C 1.56,-0.6 1.5,-0.2 1.34,-0.05 L 1.1,-0.6 Z' }),
    // under a hat
    short: (c) => ({ front: path('M -1.4,-1.25 L -1.16,-1.25 Q -1.14,-0.5 -1.27,-0.22 Q -1.42,-0.45 -1.4,-1.25 Z', c) + path('M 1.4,-1.25 L 1.16,-1.25 Q 1.14,-0.5 1.27,-0.22 Q 1.42,-0.45 1.4,-1.25 Z', c), back: 'M -1.5,-1.0 C -1.66,-0.4 -1.58,0.16 -1.3,0.3 L -1.0,-0.4 Z M 1.5,-1.0 C 1.66,-0.4 1.58,0.16 1.3,0.3 L 1.0,-0.4 Z' }),
    long: (c) => ({ front: path('M -1.4,-1.25 L -1.12,-1.25 Q -1.08,-0.3 -1.24,0.3 Q -1.44,-0.2 -1.4,-1.25 Z', c) + path('M 1.4,-1.25 L 1.12,-1.25 Q 1.08,-0.3 1.24,0.3 Q 1.44,-0.2 1.4,-1.25 Z', c), back: 'M -1.5,-1.1 C -1.82,-0.2 -1.78,0.9 -1.42,1.3 L -0.95,0.3 Z M 1.5,-1.1 C 1.82,-0.2 1.78,0.9 1.42,1.3 L 0.95,0.3 Z' }),
    braid: (c) => { const pts = []; for (let k = 0; k < 7; k++) { const y = -0.02 + k * 0.27, f = Math.min(1, (y + 0.05) / 0.9); pts.push([1.22 + 0.3 * Math.sin(f * Math.PI / 2) - 0.1 * Math.max(0, y - 0.9) + (k % 2 ? 0.06 : -0.06), y, 0.265 - k * 0.014]); }
      const lobe = ([x, y, r]) => `M ${r1(x * 100 - r * 100) / 100},${y} a ${r},${r1(r * 82) / 100} 0 1,0 ${2 * r},0 a ${r},${r1(r * 82) / 100} 0 1,0 ${-2 * r},0 Z`, e = pts[pts.length - 1];
      const tuft = `M ${e[0] - 0.13},${e[1] + 0.12} Q ${e[0] - 0.2},${e[1] + 0.5} ${e[0] + 0.02},${e[1] + 0.66} Q ${e[0] + 0.2},${e[1] + 0.44} ${e[0] + 0.13},${e[1] + 0.12} Z`;
      return { front: path('M -1.4,-1.25 L -1.12,-1.25 Q -1.1,-0.5 -1.26,-0.1 Q -1.44,-0.4 -1.4,-1.25 Z', c) + path('M 1.4,-1.25 L 1.12,-1.25 Q 1.1,-0.5 1.26,-0.1 Q 1.44,-0.4 1.4,-1.25 Z', c)
        + pts.slice(2).map(([x, y, r], k) => line(`M ${r1((x - r * 0.6) * 100) / 100},${r1((y + (k % 2 ? 0.07 : -0.07)) * 100) / 100} L ${r1((x + r * 0.6) * 100) / 100},${r1((y + (k % 2 ? -0.07 : 0.07)) * 100) / 100}`, mul(c, 0.74), 0.04)).join('') + `<rect x="${r1((e[0] - 0.15) * 100) / 100}" y="${r1((e[1] + 0.1) * 100) / 100}" width="0.3" height="0.1" rx="0.04" fill="#7d2424"/>`,
        back: pts.map(lobe).join(' ') + ' ' + tuft + ' M -1.5,-1.0 C -1.62,-0.5 -1.54,-0.1 -1.32,0.05 L -1.05,-0.5 Z' }; },
  };
  const MOUST = {
    full: (c) => path('M -0.62,0.82 Q -0.5,0.52 0,0.6 Q 0.5,0.52 0.62,0.82 Q 0.3,0.7 0,0.74 Q -0.3,0.7 -0.62,0.82 Z', c),
    handlebar: (c) => path('M -0.78,0.6 Q -0.6,0.76 -0.3,0.6 Q 0,0.52 0.3,0.6 Q 0.6,0.76 0.78,0.6 Q 0.62,0.9 0.2,0.76 Q 0,0.7 -0.2,0.76 Q -0.62,0.9 -0.78,0.6 Z', c),
    thin: (c) => path('M -0.46,0.74 Q 0,0.56 0.46,0.74 Q 0,0.66 -0.46,0.74 Z', c) + path('M -0.12,1.0 L 0.12,1.0 L 0,1.18 Z', c),
  };
  // outfits: what is drawn on the torso
  const OUTFIT = {
    shirt: (o) => poly([[-0.42, -3.3], [0.42, -3.3], [0, -2.72]], o.skin) + poly([[-0.62, -3.3], [-0.36, -3.3], [-0.02, -2.74], [-0.3, -2.62]], mul(o.top, 1.14)) + poly([[0.62, -3.3], [0.36, -3.3], [0.02, -2.74], [0.3, -2.62]], mul(o.top, 1.14)) + line('M 0,-2.7 L 0,-1.5', mul(o.top, 0.82), 0.06) +
      (o.susp ? line('M -0.6,-3.3 L -0.56,-1.5', o.susp, 0.17) + line('M 0.6,-3.3 L 0.56,-1.5', o.susp, 0.17) : '') + rect(-1.1, -1.6, 2.2, 0.3, o.belt || '#4a3020') + rect(-0.17, -1.64, 0.34, 0.38, '#c9a45a'),
    vest: (o) => poly([[-0.5, -3.3], [0.5, -3.3], [0, -2.5]], o.shirt || '#e2dcce') + poly([[-0.2, -3.3], [0.2, -3.3], [0, -2.95]], o.skin) + (o.tie ? poly([[-0.14, -3.02], [0.14, -3.02], [0.2, -2.6], [0, -2.44], [-0.2, -2.6]], o.tie) : '') +
      line('M 0,-2.45 L 0,-1.3', mul(o.top, 0.78), 0.06) + [-2.2, -1.9, -1.6].map((y) => circ(0.12, y, 0.05, '#d6a957')).join('') + (o.chain ? line('M -0.75,-2.0 Q -0.3,-1.7 0.1,-1.95', '#d6a957', 0.05) : '') + rect(-1.1, -1.42, 2.2, 0.34, o.pants),
    coat: (o) => poly([[-0.55, -3.3], [0.55, -3.3], [0.4, -1.1], [-0.4, -1.1]], o.shirt || '#e2dcce') + poly([[-0.2, -3.3], [0.2, -3.3], [0, -2.95]], o.skin) + poly([[-0.62, -3.3], [-0.3, -3.3], [-0.12, -2.2], [-0.5, -2.0]], mul(o.top, 1.2)) + poly([[0.62, -3.3], [0.3, -3.3], [0.12, -2.2], [0.5, -2.0]], mul(o.top, 1.2)) +
      line('M 0,-2.9 L 0,-1.2', mul(o.shirt || '#e2dcce', 0.82), 0.05) + rect(-0.42, -1.6, 0.84, 0.26, o.belt || '#4a3020') + rect(-0.13, -1.63, 0.26, 0.32, '#c9a45a'),
    poncho: (o) => poly([[-0.3, -3.3], [0.3, -3.3], [0, -2.9]], o.skin) + poly([[-1.2, -3.3], [1.2, -3.3], [1.2, -2.2], [0, -1.35], [-1.2, -2.2]], o.poncho) + line('M -1.15,-2.5 L 0,-1.68 L 1.15,-2.5', mul(o.poncho, 1.45), 0.1) + line('M -1.15,-2.82 L 0,-2.02 L 1.15,-2.82', '#d6a957', 0.06),
    dress: (o) => poly([[-0.34, -3.3], [0.34, -3.3], [0, -2.9]], o.skin) + poly([[-0.55, -3.3], [-0.3, -3.3], [0, -2.86], [0.3, -3.3], [0.55, -3.3], [0.2, -2.6], [-0.2, -2.6]], o.collar || '#e8dcc0') + line('M 0,-2.6 L 0,-1.5', mul(o.top, 0.8), 0.05) + [-2.35, -2.05, -1.75].map((y) => circ(0, y, 0.045, mul(o.top, 1.4))).join('') + rect(-1.1, -1.56, 2.2, 0.2, mul(o.top, 0.7)) + (o.apron ? poly([[-0.6, -1.4], [0.6, -1.4], [0.7, -1.1], [-0.7, -1.1]], o.apron) : ''),
  };
  function mkLook(o) {
    const h = (HAIR[o.hairStyle] || HAIR.short)(o.hair);
    const L = { top: o.top, sleeve: o.sleeve || o.top, hand: o.skin, pants: o.pants || '#4a4038', boots: o.boots || '#2a2028', overlay: OUTFIT[o.outfit || 'shirt'](o), overTorso: o.overTorso || '', skirt: o.skirt || null, girth: o.girth || 1 };
    L.head = {
      skin: o.skin, hair: o.hair, iris: o.iris, brow: o.brow || mul(o.hair, 0.6), hairBack: h.back, hairFront: h.front, brimShadow: !!(o.hat || o.hatSvg),
      stubble: o.beard ? mix(o.skin, o.beard, o.beardK == null ? 0.42 : o.beardK) : null, moustache: o.moust ? MOUST[o.moust](o.moustC || o.hair) : null,
      hat: o.hatSvg || (o.hat ? hatGambler(o.hat) : null), marks: o.marks || '', lashes: !!o.lashes,
    };
    return L;
  }

  /* ---------------- more haircuts ---------------- */
  Object.assign(HAIR, {
    longOpen: (c) => ({ front: path('M -1.4,-0.1 C -1.52,-1.3 -0.9,-1.76 0,-1.73 C 0.9,-1.76 1.52,-1.3 1.4,-0.1 L 1.14,-0.5 Q 1.0,-1.1 0,-1.3 Q -1.0,-1.1 -1.14,-0.5 Z', c) + line('M 0,-1.7 L 0,-1.3', mix(c, '#a89a90', 0.3), 0.05), back: 'M -1.5,-1.0 C -1.9,-0.1 -1.86,1.0 -1.45,1.5 L -0.9,0.4 Z M 1.5,-1.0 C 1.9,-0.1 1.86,1.0 1.45,1.5 L 0.9,0.4 Z' }),
    bob: (c) => ({ front: path('M -1.42,0.1 C -1.56,-1.3 -0.9,-1.78 0,-1.75 C 0.9,-1.78 1.56,-1.3 1.42,0.1 L 1.12,-0.4 Q 0.9,-1.0 0.2,-1.22 Q -0.7,-1.3 -1.12,-0.5 Z', c), back: 'M -1.5,-0.9 C -1.78,-0.2 -1.7,0.6 -1.3,0.95 L -0.95,0.1 Z M 1.5,-0.9 C 1.78,-0.2 1.7,0.6 1.3,0.95 L 0.95,0.1 Z' }),
    curly: (c) => { let f = path('M -1.36,-0.4 C -1.44,-1.25 -0.9,-1.66 0,-1.64 C 0.9,-1.66 1.44,-1.25 1.36,-0.4 L 1.16,-0.62 Q 1.0,-1.02 0,-1.1 Q -1.0,-1.02 -1.16,-0.62 Z', c); for (let i = 0; i < 9; i++) { const a = Math.PI * (1.08 + (i / 8) * 0.84); f += circ(Math.cos(a) * 1.32, -0.55 + Math.sin(a) * 1.18, 0.3, c); } for (let i = 0; i < 6; i++) f += circ(-0.75 + i * 0.3, -1.2 - (i % 2) * 0.08, 0.2, i % 2 ? c : mul(c, 1.18)); return { front: f, back: 'M -1.46,-1.0 C -1.6,-0.5 -1.5,-0.1 -1.32,0.05 L -1.1,-0.6 Z M 1.46,-1.0 C 1.6,-0.5 1.5,-0.1 1.32,0.05 L 1.1,-0.6 Z' }; },
    buzz: (c) => ({ front: path('M -1.36,-0.55 C -1.4,-1.2 -0.9,-1.58 0,-1.56 C 0.9,-1.58 1.4,-1.2 1.36,-0.55 L 1.2,-0.7 Q 1.05,-1.2 0,-1.26 Q -1.05,-1.2 -1.2,-0.7 Z', c), back: 'M 0,0 Z' }),
    spiky: (c) => ({ front: path('M -1.42,-0.3 L -1.5,-1.2 L -1.15,-1.05 L -1.05,-1.75 L -0.6,-1.35 L -0.3,-1.95 L 0.1,-1.4 L 0.55,-1.9 L 0.8,-1.3 L 1.25,-1.6 L 1.2,-1.0 L 1.52,-1.0 L 1.42,-0.3 L 1.16,-0.62 Q 0.8,-1.0 0.2,-0.92 Q -0.3,-1.1 -0.7,-0.88 Q -1.0,-0.92 -1.16,-0.6 Z', c), back: 'M 0,0 Z' }),
  });
  // HAIR LAW: a hatless haircut always starts with a scalp base that follows the skull, so no bald strip can show
  // under or between the tufts, and every tuft valley stays above the skull outline.
  const skullTopY = (x) => -0.2 - 1.3 * Math.sqrt(Math.max(0, 1 - (x / 1.36) * (x / 1.36)));
  const scalp = (c) => path('M -1.39,-0.5 C -1.39,-1.05 -1.1,-1.55 0,-1.55 C 1.1,-1.55 1.39,-1.05 1.39,-0.5 L 1.18,-0.66 Q 0.6,-1.0 0,-1.0 Q -0.6,-1.0 -1.18,-0.66 Z', c);
  HAIR.spiky = (c) => { const q = [[-1.44, -0.3]], n = 9; for (let i = 0; i <= n; i++) { const x = -1.3 + (2.6 * i) / n; q.push([x, skullTopY(x) - 0.16]); if (i < n) { const xm = x + 1.3 / n + 0.05; q.push([xm, skullTopY(xm) - 0.52 - (i % 3) * 0.1]); } } q.push([1.44, -0.3], [1.16, -0.62], [0.5, -0.86], [0.1, -1.0], [-0.4, -0.84], [-0.8, -0.92], [-1.16, -0.6]); return { front: poly(q.map((v) => [v[0] * 100, v[1] * 100]), c, 'transform="scale(0.01)"'), back: 'M 0,0 Z' }; };
  for (const k of ['slick', 'bun', 'kid', 'longOpen', 'bob', 'curly', 'buzz', 'spiky']) { const f = HAIR[k]; HAIR[k] = (c) => { const h = f(c); return { front: scalp(c) + h.front, back: h.back }; }; }
  // CAPE LAW: the cape is painted behind the legs, and its inside is darker than its outside, so legs always read against it.
  const cape = (c, extra) => path('M -1.0,-3.2 C -1.75,-2.2 -1.8,-0.9 -1.55,-0.08 L 1.55,-0.08 C 1.8,-0.9 1.75,-2.2 1.0,-3.2 Z', c) + path('M 0.5,-3.2 C 1.4,-2.3 1.75,-1.0 1.55,-0.08 L 0.9,-0.08 C 1.1,-1.2 1.0,-2.3 0.5,-3.2 Z', mul(c, 0.84)) + (extra || '') + path('M -1.0,-1.5 L 1.0,-1.5 L 1.16,-0.08 L -1.16,-0.08 Z', mul(c, 0.5), 'opacity="0.92"');
  const star = (x, y, r, col) => { const a = []; for (let i = 0; i < 10; i++) { const rr = i % 2 ? r * 0.42 : r, an = -Math.PI / 2 + (i / 10) * Math.PI * 2; a.push([(x + Math.cos(an) * rr) * 100, (y + Math.sin(an) * rr) * 100]); } return poly(a, col, 'transform="scale(0.01)"'); };
  function hero(o) {
    const L = mkLook(Object.assign({ outfit: 'shirt' }, o));
    if (o.custom) L.overlay = o.custom;
    if (o.cape) L.backLayer = o.cape;
    if (o.hand) L.hand = o.hand;
    Object.assign(L.head, { faceOverride: o.faceOverride || null, noEars: !!o.noEars });
    return L;
  }

  const P100 = (a, col) => poly(a.map((q) => [q[0] * 100, q[1] * 100]), col, 'transform="scale(0.01)"');
  const ITEMS = {
    book: () => ({ mode: 'palm', svg: P100([[-0.7, -0.78], [0, -0.66], [0, 0.06], [-0.7, -0.06]], '#efe6d0') + P100([[0.7, -0.78], [0, -0.66], [0, 0.06], [0.7, -0.06]], '#e2d8be') + line('M -0.56,-0.56 L -0.12,-0.49 M -0.56,-0.4 L -0.12,-0.33 M -0.56,-0.24 L -0.12,-0.17 M 0.12,-0.49 L 0.56,-0.56 M 0.12,-0.33 L 0.56,-0.4 M 0.12,-0.17 L 0.56,-0.24', '#8a7a62', 0.035) + line('M -0.72,-0.04 L 0,0.08 L 0.72,-0.04', '#7d2424', 0.09) + line('M 0,-0.66 L 0,0.06', '#b9ad92', 0.03) }),
    coins: () => ({ mode: 'palm', svg: [0, 1, 2].map((i) => ell(-0.18 + i * 0.2, -0.1 - (i % 2) * 0.06, 0.2, 0.09, '#b8922e') + ell(-0.18 + i * 0.2, -0.16 - (i % 2) * 0.06, 0.2, 0.09, '#e8c35a')).join('') + circ(0.05, -0.48, 0.18, '#e8c35a') + circ(0.05, -0.48, 0.1, '#f6e08a') }),
    coin: () => ({ mode: 'palm', svg: circ(0.16, -0.3, 0.3, '#b8922e') + circ(0.16, -0.33, 0.3, '#e8c35a') + circ(0.16, -0.33, 0.2, '#f1d679') + circ(0.09, -0.4, 0.06, '#fbeeb0') }),
    sack: (col) => ({ mode: 'grip', svg: `<g transform="scale(0.0105)">` + sack(0, 122, 92, col || '#c9b98a') + txt(0, 86, '$', 46, '#3f6b4b') + `</g>` }),
    wallet: () => ({ mode: 'palm', svg: rect(-0.42, -0.74, 0.84, 0.66, '#6d4a2f', 'rx="0.09"') + rect(-0.3, -0.92, 0.5, 0.34, '#6f9a6a', 'rx="0.03"') + rect(-0.2, -0.99, 0.5, 0.34, '#8fb888', 'rx="0.03"') + rect(-0.12, -0.9, 0.34, 0.06, '#6f9a6a') +
      rect(-0.42, -0.58, 0.84, 0.52, '#8a6240', 'rx="0.09"') + rect(-0.42, -0.58, 0.84, 0.12, '#9a7250', 'rx="0.06"') + line('M -0.34,-0.4 L -0.34,-0.13 L 0.34,-0.13 L 0.34,-0.4', '#d9b97a', 0.022, 'stroke-dasharray="0.06 0.05"') + circ(0, -0.3, 0.075, '#d6a957') + circ(-0.02, -0.32, 0.03, '#f1d679') }),
    bottle: () => ({ mode: 'grip', svg: rect(-0.11, -0.2, 0.22, 0.62, '#4c7c58', 'rx="0.06"') + rect(-0.05, -0.5, 0.1, 0.34, '#4c7c58') + rect(-0.07, -0.54, 0.14, 0.07, '#c9a45a') + rect(-0.11, 0.02, 0.22, 0.2, '#e2dcce') }),
    lantern: () => ({ mode: 'grip', svg: `<g transform="scale(0.022)">` + lamp(0, 0, 1, true) + `</g>` }),
  };

  /* ---------------- more hats and held items ---------------- */
  const hatTop = (c) => rect(-0.95, -2.55, 1.9, 1.62, c.crown, 'rx="0.12"') + rect(0.2, -2.55, 0.75, 1.62, mul(c.crown, 0.82), 'rx="0.12"') + rect(-0.95, -1.3, 1.9, 0.26, c.band) + path('M -1.75,-1.04 Q 0,-0.74 1.75,-1.04 Q 0,-1.22 -1.75,-1.04 Z', c.brim);
  const hatKepi = (c) => path('M -1.16,-0.95 L -1.06,-1.78 Q 0,-1.98 1.06,-1.78 L 1.16,-0.95 Z', c.crown) + rect(-1.17, -1.14, 2.34, 0.2, c.band) + path('M -1.2,-0.96 Q 0.2,-0.58 1.55,-0.86 Q 0.6,-1.04 -1.2,-0.96 Z', c.brim) + circ(0, -1.5, 0.14, '#d6a957');

  Object.assign(ITEMS, {
    paper: () => ({ mode: 'palm', svg: rect(-0.42, -0.86, 0.84, 0.86, '#efe6d0') + rect(-0.3, -0.72, 0.6, 0.1, '#7d2424') + line('M -0.3,-0.5 L 0.3,-0.5 M -0.3,-0.36 L 0.3,-0.36 M -0.3,-0.22 L 0.1,-0.22', '#8a7a62', 0.04) }),
    keys: () => ({ mode: 'grip', svg: line('M 0,0.2 a 0.2,0.2 0 1,0 0.01,0', '#c9c9cf', 0.06) + line('M -0.08,0.42 L -0.2,0.86 M 0.06,0.42 L 0.14,0.9 M 0.14,0.9 L 0.26,0.86', '#b9bcc6', 0.07) }),
    pitchfork: () => ({ mode: 'grip', svg: line('M 0,1.4 L 0,-1.5', '#6a4a30', 0.11) + line('M -0.3,-1.5 L 0.3,-1.5 M -0.3,-1.5 L -0.3,-2.2 M 0,-1.5 L 0,-2.25 M 0.3,-1.5 L 0.3,-2.2', '#8a8d98', 0.08) }),
    torch: () => ({ mode: 'grip', svg: line('M 0,0.9 L 0,-0.7', '#5a3b26', 0.12) + path('M -0.24,-0.7 Q -0.34,-1.2 0,-1.6 Q 0.34,-1.2 0.24,-0.7 Z', '#e2572b') + path('M -0.13,-0.72 Q -0.18,-1.05 0,-1.3 Q 0.18,-1.05 0.13,-0.72 Z', '#fbd75a') + circ(0, -1.1, 1.3, 'url(#glowWarm)', 'style="mix-blend-mode:screen" opacity="0.7"') }),
  });

  let CUR = '';
  const PP = (t) => (x, y, look, o) => ({ y, svg: puppet(Object.assign({ x, y, u: 52, look, t }, o)) });

  // ---- a deer (side view) ----
  const deer = (x, y, k, alert) => { const c = '#b9814f', d = '#8c5f3a', bl = '#ecd9b4', hf = '#2e211b', up = alert ? -12 : 0;
    const leg = (lx, top, col, bend) => path(`M ${lx - 12},${top} L ${lx + 12},${top} L ${lx + 7 + bend},-64 L ${lx + 6},-12 L ${lx - 6},-12 L ${lx - 7 + bend},-64 Z`, col) + path(`M ${lx - 7},-14 L ${lx + 7},-14 L ${lx + 8.5},0 L ${lx - 8.5},0 Z`, hf);
    const antler = (ox, col) => line(`M ${124 + ox},${-284 + up} C ${112 + ox},${-318 + up} ${122 + ox},${-350 + up} ${152 + ox},${-366 + up} M ${119 + ox},${-312 + up} L ${98 + ox},${-332 + up} M ${124 + ox},${-338 + up} L ${106 + ox},${-362 + up} M ${138 + ox},${-356 + up} L ${134 + ox},${-384 + up}`, col, 7);
    return `<g transform="translate(${x},${y}) scale(${k})">` + leg(84, -110, d, 0) + leg(-58, -110, d, -7) +
      path('M -104,-158 C -130,-152 -136,-120 -120,-104 C -108,-118 -100,-138 -104,-158 Z', c) + path('M -112,-146 C -128,-138 -128,-118 -120,-106 C -112,-120 -110,-134 -112,-146 Z', '#f6ecd8') +
      path('M -108,-128 C -112,-178 -60,-188 0,-182 C 40,-180 78,-188 98,-162 C 112,-140 102,-104 76,-92 C 30,-76 -40,-74 -84,-88 C -102,-96 -108,-110 -108,-128 Z', c) +
      path('M -94,-100 C -50,-84 30,-82 86,-100 C 60,-72 -50,-70 -94,-100 Z', bl) + path('M -100,-150 C -60,-180 30,-178 80,-170 C 30,-172 -50,-170 -100,-150 Z', d, 'opacity="0.55"') +
      [[-64, -150], [-40, -160], [-14, -150], [10, -160], [-38, -136], [-10, -132]].map(([sx, sy]) => circ(sx, sy, 5, bl, 'opacity="0.8"')).join('') +
      leg(66, -104, c, 0) + leg(-78, -104, c, -7) +
      path(`M 50,-176 C 70,-204 94,${-240 + up} 110,${-262 + up} L 150,${-236 + up} C 132,-200 118,-150 100,-110 C 80,-118 58,-148 50,-176 Z`, c) + path(`M 96,-116 C 108,-156 122,${-196 + up} 136,${-226 + up} L 150,${-236 + up} C 132,-200 118,-150 100,-110 Z`, bl, 'opacity="0.75"') +
      antler(14, '#c9bb96') + path(`M 114,${-282 + up} C 96,${-308 + up} 76,${-302 + up} 74,${-286 + up} C 88,${-274 + up} 104,${-272 + up} 114,${-282 + up} Z`, d) + path(`M 108,${-284 + up} C 98,${-296 + up} 86,${-294 + up} 82,${-287 + up} C 92,${-281 + up} 102,${-280 + up} 108,${-284 + up} Z`, '#e8b9a0') +
      path(`M 102,${-266 + up} C 112,${-296 + up} 154,${-294 + up} 168,${-268 + up} L 198,${-250 + up} C 210,${-242 + up} 206,${-226 + up} 192,${-226 + up} L 152,${-226 + up} C 124,${-226 + up} 104,${-240 + up} 102,${-266 + up} Z`, c) +
      path(`M 124,${-234 + up} C 140,${-226 + up} 168,${-226 + up} 192,${-226 + up} C 168,${-234 + up} 146,${-238 + up} 132,${-246 + up} Z`, bl) + ell(197, -238 + up, 9, 10, '#2a1b16') + line(`M 168,${-228 + up} Q 180,${-222 + up} 190,${-227 + up}`, '#2a1b16', 2.5) +
      sideEye(148, -262 + up, 10) + antler(0, '#e6dab8') + `</g>`; };

  /* ---------------- more hats, glasses and held items ---------------- */
  const hatBowler = (c) => path('M -1.1,-0.98 C -1.14,-1.9 -0.6,-2.12 0,-2.12 C 0.6,-2.12 1.14,-1.9 1.1,-0.98 Z', c.crown) + path('M 0.3,-2.08 C 0.8,-2.0 1.12,-1.7 1.1,-0.98 L 0.5,-0.98 Z', mul(c.crown, 0.82)) + rect(-1.12, -1.16, 2.24, 0.2, c.band) + path('M -1.6,-1.02 Q 0,-0.72 1.6,-1.02 Q 0,-1.16 -1.6,-1.02 Z', c.brim);
  const hatCap = (c) => path('M -1.2,-0.98 C -1.3,-1.6 -0.7,-1.82 0,-1.8 C 0.8,-1.82 1.32,-1.5 1.2,-0.98 Z', c.crown) + path('M -1.25,-0.98 Q 0.3,-0.62 1.7,-0.9 Q 0.6,-1.08 -1.25,-0.98 Z', c.brim);
  const specs = () => circ(-0.5, -0.1, 0.5, 'none', 'stroke="#2a2326" stroke-width="0.07"') + circ(0.5, -0.1, 0.5, 'none', 'stroke="#2a2326" stroke-width="0.07"') + line('M -0.05,-0.14 L 0.05,-0.14', '#2a2326', 0.06);

  Object.assign(ITEMS, {
    chicken: () => ({ mode: 'palm', svg: `<g transform="translate(0.04,-0.16) scale(0.0085)">` + henArt({ legs: 'dangle' }) + `</g>` }),
    ladle: () => ({ mode: 'grip', svg: line('M 0,0.5 L 0,-0.9', '#8a8d98', 0.08) + path('M -0.22,-0.9 Q -0.22,-1.25 0,-1.25 Q 0.22,-1.25 0.22,-0.9 Z', '#8a8d98') }),
    ledger: () => ({ mode: 'palm', svg: rect(-0.4, -0.84, 0.8, 0.84, '#2f4a3a', 'rx="0.05"') + rect(-0.4, -0.84, 0.12, 0.84, '#243a2e') + rect(-0.16, -0.6, 0.44, 0.16, '#d6a957') }),
    bullets: () => ({ mode: 'palm', svg: [-0.2, 0, 0.2].map((x, i) => rect(x - 0.06, -0.5 - (i % 2) * 0.08, 0.12, 0.3, '#c9a45a', 'rx="0.05"') + rect(x - 0.06, -0.3 - (i % 2) * 0.08, 0.12, 0.1, '#8a6a2e')).join('') }),
    rod: () => ({ mode: 'grip', svg: line('M -0.1,0.6 L 0.9,-2.6', '#6a4a30', 0.07) + line('M 0.9,-2.6 L 1.5,-0.2', '#e8e2d6', 0.02) + circ(1.5, -0.14, 0.07, '#c0261e') }),
    shovel: () => ({ mode: 'grip', svg: line('M 0,-1.0 L 0,1.3', '#6a4a30', 0.1) + path('M -0.24,1.3 L 0.24,1.3 L 0.2,1.8 Q 0,2.0 -0.2,1.8 Z', '#8a8d98') }),
  });

  /* ---------------- animals, drawn like the people: flat shapes, one shade band, a real eye ---------------- */
  // side eye with white, pupil, glint and a lid line on top (same recipe as the puppets)
  // hen facing right, feet at 0,0, about 110 wide and 125 tall; legs: 'stand' | 'dangle' | 'none'
  function henArt(o) {
    o = o || {}; const c = o.col || '#f6f1e6', sh = mul(c, 0.9), rd = '#c9332b', bk = '#e8a23a', lg = o.legs || 'stand', pk = o.peck || 0;
    let s = '';
    if (lg !== 'none') for (const lx of [-10, 8]) s += line(`M ${lx},-16 L ${lx},${lg === 'dangle' ? 12 : -2}`, bk, 4.5) + line(`M ${lx - 7},${lg === 'dangle' ? 20 : 0} L ${lx},${lg === 'dangle' ? 12 : -2} L ${lx + 9},${lg === 'dangle' ? 19 : 0} M ${lx},${lg === 'dangle' ? 12 : -2} L ${lx + 1},${lg === 'dangle' ? 23 : 0}`, bk, 3.5);
    s += [[-58, -78, -38], [-64, -62, -14], [-60, -47, 10]].map(([x, y, a], i) => `<g transform="translate(${x},${y}) rotate(${a})">` + ell(0, 0, 21, 9.5, i === 1 ? c : sh) + `</g>`).join('');
    s += path('M -50,-50 Q -48,-84 -8,-80 Q 30,-78 40,-50 Q 44,-16 0,-13 Q -46,-12 -50,-50 Z', c) + path('M -49,-42 Q -40,-13 0,-13 Q 38,-14 41,-42 Q 30,-22 0,-21 Q -34,-21 -49,-42 Z', sh);
    s += path('M -30,-56 Q -12,-70 14,-56 Q 10,-34 -12,-33 Q -28,-36 -30,-56 Z', sh) + line('M -18,-46 Q -8,-40 4,-46 M -12,-39 Q -5,-35 2,-39', mul(c, 0.78), 2.4);
    s += `<g transform="rotate(${r1(pk * 62)},20,-58)">` + path('M 12,-58 Q 16,-92 28,-104 L 52,-98 Q 50,-70 40,-48 Z', c) + circ(40, -103, 4.6 * 1.7, rd) + circ(31, -112, 7, rd) + circ(49, -110, 6, rd) + circ(39, -100, 19, c) + path('M 22,-92 Q 26,-76 40,-74 Q 30,-84 26,-96 Z', sh)
      + ell(51, -80, 5, 9.5, rd) + poly([[55, -106], [77, -98], [55, -93]], bk) + poly([[55, -98], [72, -96], [55, -91]], mul(bk, 0.8)) + sideEye(43, -103, 7.5) + `</g>`;
    return s;
  }
  const hen = (x, y, k, t, o) => { o = o || {}; const ph = (t * (o.rate || 0.5) + (o.off || 0)) % 1, pk = o.calm ? 0 : (ph < 0.16 ? Math.sin((Math.floor(ph / 0.16 * 4) / 4) * Math.PI) : 0); return { y, svg: contact(x, y + 2, 46 * k, 9 * k, 0.28) + `<g transform="translate(${x},${y}) scale(${(o.flip ? -1 : 1) * k},${k})">` + henArt({ col: o.col, peck: pk }) + `</g>` }; };

  const SCENES = {};
  const st = (stage, cam, mk, extra) => (t) => stage(t, Object.assign({ cam, cast: mk(PP(t), t) }, extra || {}));

  function scene(name, t, cam) {
    uidN = 0; CAMO = cam || null; CUR = name; NOW = (t || 0) + ((cam && cam.t0) || 0); t = (t || 0) + ((cam && cam.tOff) || 0);
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080" style="display:block;background:#12152b">${DEFS}${SCENES[name](t || 0)}</svg>`;
  }
  // character reference panel: three full-body poses + two close-ups, one 1920x1080 image per character
  const SHEET_CAST = {};
  function sheet(who) {
    uidN = 0; CAMO = null; CUR = '';
    const mk = SHEET_CAST[who], U = 100, FY = 985;
    let b = rect(0, 0, 1920, 1080, '#e8e0d0') + rect(0, 960, 1200, 120, '#d3c8b2');
    const poses = [{ expr: 'happy', gaze: [0.15, 0], arms: { L: 'rest', R: 'rest' } }, { expr: 'smug', gaze: [0.5, 0.1], arms: { L: 'hip', R: 'hip' } }, { expr: 'laugh', gaze: [0.2, 0], arms: { L: 'wave', R: 'rest' } }];
    poses.forEach((q, i) => { b += puppet(Object.assign({ x: 210 + i * 390, y: FY, u: U, look: mk(), t: 0.4, seed: 900 + i, blinkAt: -1 }, q)); });
    const card = (cy, bg, q) => `<clipPath id="shc${cy}"><rect x="1240" y="${cy}" width="640" height="480" rx="22"/></clipPath><g clip-path="url(#shc${cy})">` + rect(1240, cy, 640, 480, bg) + puppet(Object.assign({ x: 1560, y: cy + 800, u: 128, look: mk(), t: 0.4, seed: 910, blinkAt: -1, noShadow: true }, q)) + `</g>`;
    b += card(40, '#cdd7e6', { expr: 'happy', gaze: [0.2, 0.1], arms: { L: 'rest', R: 'rest' } }) + card(560, '#3a2c3c', { expr: 'angry', gaze: [0, 0], arms: { L: 'rest', R: 'rest' } });
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">${DEFS}${b}</svg>`;
  }
  function mouthTest(exprs) {
    uidN = 0; CAMO = null; CUR = ''; let b = rect(0, 0, 1920, 1080, '#e8e0d0');
    Object.values(SHEET_CAST).slice(0, 2).forEach((mk, r) => exprs.forEach((ex, i) => { const cx = 330 + i * 630, cy = 30 + r * 530; b += `<clipPath id="mt${r}${i}"><rect x="${cx - 290}" y="${cy}" width="580" height="500" rx="20"/></clipPath><g clip-path="url(#mt${r}${i})">` + rect(cx - 290, cy, 580, 500, '#cdd7e6') + puppet({ x: cx, y: cy + 1270, u: 250, look: mk(), expr: ex, gaze: [0.2, 0], t: 0.4, seed: 5, blinkAt: -1, noShadow: true }) + `</g>` + ''; }));
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">${DEFS}${b}</svg>`;
  }
  // Characters alone, for compositing over any background made elsewhere (3D render, painted plate...).
  // puppets([{ who: 'name', x, y, u, o: { expr, gaze, arms, talk, act, turn, seed... } }], t, { w, h }) -> transparent <svg>; x,y = feet in pixels, u = size (52 = normal wide shot, a figure is about 5.6 u tall).
  function puppets(list, t, size) { uidN = 0; CAMO = null; CUR = ''; NOW = t || 0; const P = PP(t || 0), W = (size && size.w) || 1920, H = (size && size.h) || 1080;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" style="display:block">${DEFS}` + list.slice().sort((a, c) => a.y - c.y).map((c) => P(c.x, c.y, SHEET_CAST[c.who](), Object.assign({ u: c.u || 52 }, c.o || {})).svg).join('') + `</svg>`; }
  g.ROVER = { scene, sheet, mouthTest, puppets, RUN_SPEED_U, WALK_SPEED_U, sheetCast: Object.keys(SHEET_CAST), names: Object.keys(SCENES) };
})(typeof globalThis !== 'undefined' ? globalThis : window);
