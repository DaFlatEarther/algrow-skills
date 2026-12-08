// Loads the puppet library (vendor/roverArt.js, never edited on disk) and patches it in memory, before it is evaluated:
//   - the kit's extra arm poses, hand shapes, the seated figure, the 2D horse and hen, the long stride, a deeper breath;
//   - the project's own looks (project looks.js: LOOKS), held items (ITEMS) and torso props (PROPS);
//   - more hats (crown, helmet, tricorn, bandana, headband, beret, turban, conical) and outfits (tunic, labcoat).
// The code is inserted just ahead of roverArt's `g.ROVER = {` export, inside its closure, so it can use roverArt's own
// drawing helpers (mkLook, hero, path, poly, mul...). window.ROVER_EXTRA exposes ITEMS, MASK and the kit's extras.
import { KIT_HORSE } from './horse2d.js';   // roverArt's own 2D horse with a smooth gait, injected like KIT_RIDE
import { KITC_ITEMS } from './kitC_items.js';   // the tin cup, shared
import { KIT_CLASP } from './contact.js';   // the handshake clasp hand shapes ('clasp:<partner>', 'none')
// Looks registered from code strings (evaluated inside roverArt's closure). The engine registers none of its own: a
// project adds its characters in looks.js (see references/characters.md). assets/template/looks.js shows the form.
export const EXTRA_CAST = {};

// ------------------------------------------------------------------ inserted into roverArt's closure (never run here)
// Its source text is placed inside roverArt, where mkLook, hero, cape, specs, HAIR, OUTFIT, SHEET_CAST, path, line,
// poly, rect, circ, mul and the hat builders are in scope.
/* eslint-disable no-undef */
function IN_CLOSURE() {
  const q3 = (v) => Math.round(v * 1000) / 1000;
  const CI = (x, y, r, f, ex = '') => `<circle cx="${q3(x)}" cy="${q3(y)}" r="${q3(r)}" fill="${f}" ${ex}/>`;
  // HATS: head units (the skull is 2.7 wide, its top at y -1.5); every hat is drawn at translate(0, -0.2), so a hat's
  // y -0.95 is the forehead line. Each takes one colour object; the right side is drawn a shade darker, like roverArt's.
  const HATS = {
    gambler: (c) => hatGambler({ crown: c.crown || '#3a3230', brim: c.brim || c.crown || '#463c38', band: c.band || '#1f1a1a' }),
    top: (c) => hatTop({ crown: c.crown || '#1c1a20', brim: c.brim || '#26232a', band: c.band || '#6a5a8a' }),
    bowler: (c) => hatBowler({ crown: c.crown || '#2a2628', brim: c.brim || '#2a2628', band: c.band || '#1a1618' }),
    cap: (c) => hatCap({ crown: c.crown || '#4a4a5a', brim: c.brim || c.crown || '#4a4a5a' }),
    kepi: (c) => hatKepi({ crown: c.crown || '#3a4a6a', brim: c.brim || '#1f1a1d', band: c.band || '#2a2a36' }),
    crown: (c) => { const g0 = c.gold || c.crown || '#d6a93a', gd = mul(g0, 0.8), gl = mul(g0, 1.2), vel = c.velvet || null;
      let s = '';
      if (vel) s += path('M -1.12,-1.36 C -1.16,-1.95 -0.6,-2.14 0,-2.14 C 0.6,-2.14 1.16,-1.95 1.12,-1.36 Z', vel) + path('M 0.3,-2.1 C 0.8,-2.02 1.16,-1.8 1.12,-1.36 L 0.5,-1.36 Z', mul(vel, 0.82));
      s += path('M -1.24,-1.34 L -1.32,-1.98 L -0.98,-1.62 L -0.66,-2.12 L -0.33,-1.62 L 0,-2.3 L 0.33,-1.62 L 0.66,-2.12 L 0.98,-1.62 L 1.32,-1.98 L 1.24,-1.34 Z', g0);
      s += path('M 0.5,-1.34 L 0.5,-1.878 L 0.66,-2.12 L 0.98,-1.62 L 1.32,-1.98 L 1.24,-1.34 Z', gd);
      s += path('M -1.26,-1.36 Q 0,-1.26 1.26,-1.36 L 1.22,-0.94 Q 0,-0.82 -1.22,-0.94 Z', g0) + path('M 0.55,-1.32 Q 0.95,-1.33 1.26,-1.36 L 1.22,-0.94 Q 0.95,-0.9 0.55,-0.87 Z', gd);
      s += line('M -1.2,-1.29 Q 0,-1.19 1.2,-1.29', gl, 0.05);
      for (const [x, y, r] of [[-1.32, -2.03, 0.09], [-0.66, -2.17, 0.1], [0, -2.36, 0.11], [0.66, -2.17, 0.1], [1.32, -2.03, 0.09]]) s += CI(x, y, r, gl);
      s += CI(0, -1.1, 0.15, c.jewel || '#a8262a') + CI(-0.72, -1.13, 0.1, c.jewel2 || '#2f5f9a') + CI(0.72, -1.13, 0.1, c.jewel3 || '#3f7a4a') + CI(-0.04, -1.15, 0.045, '#ffffff', 'opacity="0.8"');
      return s; },
    helmet: (c) => { const m = c.metal || c.crown || '#9a9ca6', md = mul(m, 0.8), ml = mul(m, 1.22);
      let s = '';
      if (c.plume) s += path('M 0.05,-2.16 C 0.25,-2.95 1.25,-3.15 1.8,-2.62 C 1.25,-2.78 0.72,-2.62 0.45,-2.08 Z', c.plume) + path('M 0.45,-2.08 C 0.72,-2.62 1.25,-2.78 1.8,-2.62 C 1.3,-2.6 0.9,-2.42 0.7,-2.04 Z', mul(c.plume, 0.8));
      s += path('M -1.32,-0.96 C -1.4,-1.78 -0.82,-2.22 0,-2.22 C 0.82,-2.22 1.4,-1.78 1.32,-0.96 Z', m);
      s += path('M 0.42,-2.18 C 1.0,-2.04 1.4,-1.66 1.32,-0.96 L 0.62,-0.96 C 0.7,-1.5 0.62,-1.9 0.42,-2.18 Z', md);
      s += line('M -0.86,-1.72 Q -0.62,-2.02 -0.18,-2.1', ml, 0.09) + line('M 0,-2.2 L 0,-1.12', mul(m, 0.9), 0.06);
      s += path('M -1.36,-1.16 Q 0,-1.06 1.36,-1.16 L 1.34,-0.92 Q 0,-0.82 -1.34,-0.92 Z', md);
      for (const x of [-1.0, -0.5, 0, 0.5, 1.0]) s += CI(x, -0.99 - 0.04 * x * x, 0.05, ml);
      if (c.brim !== false) s += path('M -1.95,-0.98 Q -1.85,-0.74 0,-0.72 Q 1.85,-0.74 1.95,-0.98 Q 1.4,-1.1 0,-1.08 Q -1.4,-1.1 -1.95,-0.98 Z', m) + path('M -1.95,-0.98 Q -1.85,-0.74 0,-0.72 Q 1.85,-0.74 1.95,-0.98 Q 1.7,-0.86 0,-0.84 Q -1.7,-0.86 -1.95,-0.98 Z', md);
      return s; },
    tricorn: (c) => { const k = c.crown || '#1f1b22', b = c.brim || mul(k, 1.12), t = c.trim || '#d6a93a';
      const top = 'M -2.08,-1.86 Q -1.62,-1.24 -0.86,-1.2 Q -0.28,-1.14 0,-0.74 Q 0.28,-1.14 0.86,-1.2 Q 1.62,-1.24 2.08,-1.86';
      let s = path('M -1.1,-1.1 C -1.16,-1.72 -0.66,-2.02 0,-2.02 C 0.66,-2.02 1.16,-1.72 1.1,-1.1 Z', k) + path('M 0.35,-1.98 C 0.8,-1.9 1.16,-1.62 1.1,-1.1 L 0.6,-1.1 Z', mul(k, 0.82));
      if (c.emblem === 'skull') s += CI(0, -1.56, 0.17, '#efe9dc') + path('M -0.1,-1.44 L 0.1,-1.44 L 0.08,-1.33 L -0.08,-1.33 Z', '#efe9dc') + CI(-0.065, -1.58, 0.045, k) + CI(0.065, -1.58, 0.045, k) + line('M -0.3,-1.8 L 0.3,-1.3 M 0.3,-1.8 L -0.3,-1.3', '#efe9dc', 0.05);
      s += path(top + ' Q 2.06,-1.02 1.24,-0.9 Q 0.52,-0.86 0,-0.62 Q -0.52,-0.86 -1.24,-0.9 Q -2.06,-1.02 -2.08,-1.86 Z', b);
      s += path('M 0.86,-1.2 Q 1.62,-1.24 2.08,-1.86 Q 2.06,-1.02 1.24,-0.9 Q 0.9,-0.88 0.62,-0.84 Q 0.76,-1.0 0.86,-1.2 Z', mul(b, 0.84));
      return s + line(top, t, 0.07); },
    bandana: (c) => { const k = c.cloth || c.crown || '#9c2b2b', d = mul(k, 0.78);
      let s = path('M -1.42,-0.84 C -1.5,-1.28 -1.02,-1.46 0,-1.46 C 1.02,-1.46 1.5,-1.28 1.42,-0.84 Q 0,-1.06 -1.42,-0.84 Z', k);
      s += path('M 0.5,-1.42 C 1.1,-1.38 1.5,-1.2 1.42,-0.84 Q 1.0,-0.95 0.6,-1.0 Z', d);
      if (c.dots) for (const [x, y] of [[-0.8, -1.2], [-0.3, -1.33], [0.25, -1.3], [0.78, -1.18], [-1.1, -1.0], [1.08, -1.0], [0, -1.14], [-0.55, -1.05], [0.5, -1.07]]) s += CI(x, y, 0.06, c.dots);
      s += line('M -1.42,-0.84 Q 0,-1.06 1.42,-0.84', d, 0.08);
      s += path('M 1.44,-0.88 Q 1.78,-0.62 1.74,-0.12 L 1.54,-0.18 Q 1.56,-0.56 1.32,-0.8 Z', d) + path('M 1.5,-0.94 Q 2.0,-0.86 2.06,-0.42 L 1.86,-0.44 Q 1.8,-0.74 1.42,-0.84 Z', k);
      return s + CI(1.42, -0.96, 0.2, k) + CI(1.44, -0.96, 0.1, d); },
    headband: (c) => { const k = c.band || c.cloth || '#e8e2d6', d = mul(k, 0.8);
      let s = path('M 1.34,-0.92 Q 1.72,-0.8 1.86,-0.46 L 1.68,-0.42 Q 1.56,-0.68 1.3,-0.8 Z', d) + path('M 1.36,-0.96 Q 1.86,-0.98 2.02,-0.7 L 1.86,-0.62 Q 1.72,-0.84 1.32,-0.84 Z', k);
      s += path('M -1.38,-1.02 Q 0,-1.26 1.38,-1.02 L 1.36,-0.78 Q 0,-1.02 -1.36,-0.78 Z', k) + line('M -1.36,-0.8 Q 0,-1.04 1.36,-0.8', d, 0.04);
      if (c.mark) s += CI(0, -0.98, 0.1, c.mark);
      return s; },
    beret: (c) => { const k = c.crown || '#2a2a3a', d = mul(k, 0.8);
      return path('M -1.42,-1.02 C -1.72,-1.5 -1.0,-1.98 0.15,-1.96 C 1.3,-1.94 1.82,-1.5 1.5,-1.06 Q 0,-0.9 -1.42,-1.02 Z', k) + path('M 0.55,-1.94 C 1.35,-1.86 1.8,-1.5 1.5,-1.06 Q 1.05,-1.02 0.75,-1.0 C 1.0,-1.3 0.95,-1.7 0.55,-1.94 Z', d) +
        line('M -1.36,-1.0 Q 0,-0.88 1.44,-1.04', d, 0.12) + line('M 0.1,-1.96 L 0.16,-2.12', d, 0.08); },
    turban: (c) => { const k = c.cloth || c.crown || '#e8dcc0', d = mul(k, 0.82);
      let s = path('M -1.36,-0.92 C -1.56,-1.8 -0.86,-2.24 0,-2.22 C 0.86,-2.24 1.56,-1.8 1.36,-0.92 Q 0,-1.12 -1.36,-0.92 Z', k);
      s += path('M 0.45,-2.2 C 1.1,-2.1 1.56,-1.7 1.36,-0.92 Q 1.0,-0.98 0.7,-1.02 C 0.9,-1.5 0.8,-1.9 0.45,-2.2 Z', d);
      s += line('M -1.34,-1.1 Q -0.2,-1.44 1.3,-1.32', d, 0.07) + line('M -1.36,-1.44 Q 0,-1.72 1.12,-1.88', d, 0.07) + line('M -1.08,-1.82 Q -0.2,-2.02 0.6,-2.16', d, 0.06);
      if (c.jewel) s += CI(0, -1.2, 0.13, c.jewel) + CI(-0.03, -1.23, 0.04, '#ffffff', 'opacity="0.8"');
      if (c.plume) s += path('M 0,-1.3 C -0.1,-1.8 0.05,-2.3 0.3,-2.6 C 0.25,-2.2 0.2,-1.8 0.12,-1.3 Z', c.plume);
      return s; },
    conical: (c) => { const k = c.straw || c.crown || '#d8b870', d = mul(k, 0.8);
      return path('M -2.3,-0.98 L 0,-2.2 L 2.3,-0.98 Q 0,-0.74 -2.3,-0.98 Z', k) + path('M 0,-2.2 L 2.3,-0.98 Q 1.3,-0.84 0.5,-0.8 Z', d) +
        line('M -1.55,-1.38 Q 0,-1.18 1.55,-1.38', d, 0.04) + line('M -0.8,-1.78 Q 0,-1.66 0.8,-1.78', d, 0.04) + path('M -2.3,-0.98 Q 0,-0.74 2.3,-0.98 Q 0,-0.86 -2.3,-0.98 Z', mul(k, 0.68)); },
  };
  const NO_BRIM = ['crown', 'bandana', 'headband', 'turban', 'beret'];   // hats with no brim: no shadow band on the forehead
  // OUTFITS (torso overlays, clipped to the torso: y -3.25 shoulders .. -1.1 hips, x +-1.05)
  Object.assign(OUTFIT, {
    // a tunic or robe: no shirt, a V neck with a trim, a belt (buckle: false for a sash); add skirt: '<colour>' for a long robe
    tunic: (o) => path('M -0.36,-3.3 L 0.36,-3.3 L 0,-2.78 Z', o.skin) + line('M -0.4,-3.28 L 0,-2.74 L 0.4,-3.28', o.trim || mul(o.top, 0.72), 0.09) + line('M 0,-2.7 L 0,-2.2', mul(o.top, 0.82), 0.05) +
      path('M -1.1,-1.62 L 1.1,-1.62 L 1.1,-1.34 L -1.1,-1.34 Z', o.belt || '#4a3020') + (o.buckle === false ? '' : path('M -0.17,-1.66 L 0.17,-1.66 L 0.17,-1.3 L -0.17,-1.3 Z', o.buckle || '#c9a45a')) + (o.hem ? path('M -1.1,-1.3 L 1.1,-1.3 L 1.1,-1.18 L -1.1,-1.18 Z', o.hem) : '') + (o.emblem || ''),
    // a lab or work coat: shirt (and tie) at the neck, wide lapels, a breast pocket with two pens, side pockets, no belt
    labcoat: (o) => { const cd = mul(o.top, 0.84);
      return path('M -0.5,-3.3 L 0.5,-3.3 L 0.3,-2.2 L -0.3,-2.2 Z', o.shirt || '#8fa8c8') + path('M -0.2,-3.3 L 0.2,-3.3 L 0,-2.98 Z', o.skin) + (o.tie ? path('M -0.12,-3.0 L 0.12,-3.0 L 0.18,-2.5 L 0,-2.32 L -0.18,-2.5 Z', o.tie) : '') +
        path('M -0.62,-3.3 L -0.32,-3.3 L -0.05,-2.2 L -0.5,-2.0 Z', mul(o.top, 1.05)) + path('M 0.62,-3.3 L 0.32,-3.3 L 0.05,-2.2 L 0.5,-2.0 Z', mul(o.top, 0.97)) + line('M 0,-2.2 L 0,-1.1', cd, 0.05) +
        CI(0.1, -1.95, 0.05, cd) + CI(0.1, -1.55, 0.05, cd) + line('M -0.74,-2.56 L -0.74,-2.82', o.pen || '#2f4f8a', 0.06) + line('M -0.62,-2.56 L -0.62,-2.78', o.pen2 || '#a8262a', 0.06) +
        path('M -0.88,-2.6 L -0.46,-2.6 L -0.46,-2.52 L -0.88,-2.52 Z', cd) + path('M -0.92,-1.62 L -0.42,-1.62 L -0.42,-1.55 L -0.92,-1.55 Z', cd) + path('M 0.42,-1.62 L 0.92,-1.62 L 0.92,-1.55 L 0.42,-1.55 Z', cd); },
  });
  // an apron over any outfit (o.apron: colour), from the chest to above the knees, with its strings
  const APRON = (c) => path('M -0.62,-2.55 L 0.62,-2.55 L 0.8,-0.62 L -0.8,-0.62 Z', c) + path('M 0.2,-2.55 L 0.62,-2.55 L 0.8,-0.62 L 0.3,-0.62 Z', mul(c, 0.9)) +
    line('M -0.58,-2.55 L -0.62,-3.2 M 0.58,-2.55 L 0.62,-3.2', mul(c, 0.85), 0.08) + line('M -1.05,-1.62 L -0.7,-1.62 M 0.7,-1.62 L 1.05,-1.62', mul(c, 0.85), 0.07);
  // A project look from a plain spec (references/characters.md). It is mkLook's spec plus:
  //   hat: { kind, ...colours } (HATS above; without kind: roverArt's gambler hat), glasses: true, cape: '#colour',
  //   apron: '#colour', custom (svg replacing the outfit overlay), overTorso (svg over it), hand, noEars, brimShadow: false
  const build = (spec) => {
    const o = Object.assign({}, spec); let noBrim = false;
    if (o.hat && o.hat.kind) { const f = HATS[o.hat.kind]; if (!f) console.warn(`look: unknown hat kind '${o.hat.kind}' (known: ${Object.keys(HATS).join(', ')})`); else { o.hatSvg = f(o.hat); noBrim = NO_BRIM.includes(o.hat.kind); } delete o.hat; }
    if (o.outfit && !OUTFIT[o.outfit]) { console.warn(`look: unknown outfit '${o.outfit}' (known: ${Object.keys(OUTFIT).join(', ')})`); o.outfit = 'shirt'; }
    if (o.hairStyle && !HAIR[o.hairStyle]) console.warn(`look: unknown hairStyle '${o.hairStyle}' (known: ${Object.keys(HAIR).join(', ')})`);
    if (o.moust && !MOUST[o.moust]) { console.warn(`look: unknown moust '${o.moust}' (known: ${Object.keys(MOUST).join(', ')})`); delete o.moust; }
    if (o.glasses === true) o.glasses = specs();
    if (typeof o.cape === 'string' && o.cape[0] === '#') o.cape = cape(o.cape);
    if (o.apron && o.outfit !== 'dress') o.overTorso = (o.overTorso || '') + APRON(o.apron);
    const L = hero(o);
    if (o.glasses) L.head.glasses = o.glasses;
    if (noBrim || o.brimShadow === false) L.head.brimShadow = false;
    return L;
  };
  Object.assign(g.ROVER_EXTRA, { HATS, buildLook: build, hairStyles: Object.keys(HAIR), outfits: Object.keys(OUTFIT), moustaches: Object.keys(MOUST), expressions: Object.keys(EXPR), armPoses: () => Object.keys(ARMP) });
  for (const [k, spec] of Object.entries(g.__PROJECT_LOOKS || {})) SHEET_CAST[k] = () => build(spec);
}
/* eslint-enable no-undef */
// (round 9) living things stay 2D: roverArt's own hen (henArt) on a card, pecking on twos like roverArt's hen() helper.
// list item: { x, y (feet, px), u (px per puppet unit; the card's h is the hen's height), o: { hen: { dir, col, rate, off, calm, legs } } }
const KIT_HEN = "g.ROVER_EXTRA.hen2 = (list, t, size) => { NOW = t || 0; const W = size.w, H = size.h, tt = twos(t || 0);" +
  " return `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 ${W} ${H}\" width=\"${W}\" height=\"${H}\" style=\"display:block\">` + list.map((c) => { const o = (c.o || {}).hen || {}, k = c.u * 5.6 / 122;" +
  " const ph = (tt * (o.rate || 0.5) + (o.off || 0)) % 1, pk = o.calm ? 0 : (ph < 0.16 ? Math.sin((Math.floor(ph / 0.16 * 4) / 4) * Math.PI) : 0);" +
  " return `<g transform=\"translate(${r1(c.x)},${r1(c.y)}) scale(${r1((o.dir || 1) * k * 1000) / 1000},${r1(k * 1000) / 1000})\">` + henArt({ col: o.col, peck: pk, legs: o.legs }) + `</g>`; }).join('') + `</svg>`; };";
// (minute 2) a rider on roverArt's own 2D horse (the reference style's ride shot), drawn like ROVER.puppets(): same svg frame,
// so the core's cropping and tinting work unchanged. horse() draws a soft 2D shadow ellipse under the horse; it is removed
// here because the 3D set gives the horse a contact blob of its own.
const KIT_RIDE = "g.ROVER_EXTRA.ride = (list, t, size) => { uidN = 0; CAMO = null; CUR = ''; NOW = t || 0; const W = size.w, H = size.h;" +
  " return `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 ${W} ${H}\" width=\"${W}\" height=\"${H}\" style=\"display:block\">${DEFS}` +" +
  " list.map((c) => horse(Object.assign({ x: c.x, y: c.y, u: c.u, t: t || 0, dir: 1, gait: 'gallop' }, (c.o || {}).horse || {}, { rider: Object.assign({ look: SHEET_CAST[c.who](), t: t || 0, seed: 7 }, c.o || {}, { horse: undefined }) })))" +
  ".join('').replace(/<ellipse[^>]*filter=\"url\\(#soft\\)\"[^>]*\\/>/, '') + `</svg>`; }; g.ROVER_EXTRA.WALK_SPEED_U = WALK_SPEED_U; g.ROVER_EXTRA.RUN_SPEED_U = RUN_SPEED_U;";
// (round 4) extra arm poses for the handshake pump, added to roverArt's ARMP / HANDP tables in memory (same patch, the file
// is untouched): the clasped hand up and down by about 0.28 u around 'present' (wrist 2.0, -2.48), so the shake is an arc
// through up, mid, down, mid on consecutive drawings instead of a swap between two unrelated poses
// (round 6) 'reach': the pickpocket's reach, wrist 2.2 u out at the waistcoat line (the open hand's middle lands ~0.7 u
// further out); 'bars': the fist up at cheek height,
// elbow out and low (a prisoner gripping the cell bar beside his face: a jail set lays its bars out +-1.18 u from each
// prisoner's feet point, where the drawn fist of this pose lands); 'pat': the hand laid on the arm of a child
// standing beside (1.9 u out, 1.85 u up); 'pull': the reach lifted 0.4 u, pinching the top of a wallet coming out of a
// pocket (the in-between drawing of a lift: the wallet shows under the hand)
const KIT_ARMS = "Object.assign(ARMP, { shakeUp: [[1.41, -2.31], [2.0, -2.76]], shakeDn: [[1.36, -2.1], [1.97, -2.2]], reach: [[1.7, -2.7], [2.2, -2.6]], bars: [[1.72, -2.55], [1.34, -3.4]], pat: [[1.5, -2.35], [1.9, -1.85]], pull: [[1.75, -2.75], [2.15, -2.85]], lap: [[1.34, -2.16], [0.86, -1.86]], reachLo: [[1.66, -2.45], [2.24, -2.02]], pullLo: [[1.7, -2.55], [2.2, -2.24]], armrest: [[1.42, -2.36], [1.5, -2.06]] });" +
  " Object.assign(HANDP, { shakeUp: 'mitt', shakeDn: 'mitt', reach: 'open', bars: 'fist', pat: 'mitt', pull: 'mitt', lap: 'mitt', armrest: 'mitt', reachLo: 'open', pullLo: 'mitt' });" +
  // (round 8) whole-body acting: hands to the head (shock, despair), a hand over the mouth, scratching the back of the head,
  // a big shrug (elbows in, open hands high and wide), arms crossed over the chest, a finger raised (a rule, a point made),
  // hands resting on a table edge in front of a seated figure, a fist shaken low, hands clasped in the lap (seated, frontal),
  // an open hand held out low to the side (a welcome, an offer), the arm thrown wide (a gesture over the place)
  " Object.assign(ARMP, { head: [[1.78, -3.5], [1.32, -4.3]], cover: [[1.32, -2.32], [0.36, -3.62]], scratch: [[1.72, -3.62], [0.95, -4.95]], shrugBig: [[1.5, -2.22], [2.28, -2.98]]," +
  " cross: [[1.28, -2.24], [-0.18, -2.5]], fingerUp: [[1.58, -2.62], [1.72, -3.42]], table: [[1.38, -2.26], [0.95, -2.5]], fistLow: [[1.5, -2.3], [1.62, -2.86]], clasp: [[1.32, -2.28], [0.3, -2.22]]," +
  " offer: [[1.42, -2.25], [2.12, -2.2]], wide: [[1.7, -2.75], [2.55, -3.05]], pointUp: [[1.62, -2.85], [2.05, -3.5]], write: [[1.3, -2.15], [0.6, -2.06]] });" +
  " Object.assign(HANDP, { head: 'open', cover: 'mitt', scratch: 'mitt', shrugBig: 'open', cross: 'mitt', fingerUp: 'point', table: 'mitt', fistLow: 'fist', clasp: 'mitt', offer: 'open', wide: 'open', pointUp: 'point', write: 'fist' });" +
  // (round 9) hands on tables: 'table' is now the forearms lying on the table top, elbows out, the hands flat (palm down,
  // the new 'flat' hand: a long low mitten with the finger ends at its tip and the thumb on the far side) meeting in the
  // middle; 'tableCup' holds a cup standing on the table (holds: { R: 'cup' }); 'sip' lifts it to the mouth (the cup is
  // drawn in front of the chin); 'inspect' holds an item up in front of the chest to look at it (gaze toward the hand)
  " Object.assign(ARMP, { table: [[1.62, -2.1], [0.98, -2.2]], tableCup: [[1.52, -2.12], [1.08, -2.36]], sip: [[1.5, -2.42], [0.64, -3.26]], inspect: [[1.46, -2.28], [1.12, -2.86]] });" +
  " Object.assign(HANDP, { table: 'flat', tableCup: 'mitt', sip: 'fist', inspect: 'fist' });" +
  " const _hand = hand; hand = function (shape, x, y, ang, sd, skin, flip, fx) { if (shape !== 'flat') return _hand(shape, x, y, ang, sd, skin, flip, fx);" +
  " const cr = mul(skin, 0.78), far = sd, hw = 0.19, len = 0.64;" +
  " let s = `<g transform=\"translate(${r1(x * 100) / 100},${r1(y * 100) / 100}) rotate(${r1(ang)})\">`;" +
  " s += line(`M 0.1,${far * 0.13} L 0.36,${far * 0.21}`, skin, 0.13);" +
  " s += path(`M -0.04,${-hw * 0.9} C ${len * 0.4},${-hw * 1.2} ${len * 0.96},${-hw * 1.08} ${len},0 C ${len * 0.96},${hw * 1.08} ${len * 0.4},${hw * 1.2} -0.04,${hw * 0.9} C -0.1,${hw * 0.4} -0.1,${-hw * 0.4} -0.04,${-hw * 0.9} Z`, skin);" +
  " for (const yy of [0.075, -0.005, -0.085]) s += line(`M ${len - 0.17},${yy} L ${len - 0.05},${yy * 0.9}`, cr, 0.026);" +
  " return s + `</g>`; };";
// (round 9) a breath in the shoulders: roverArt's idle bob moves the head 0.06 u and the torso 40 % of that; a standing
// figure's torso now rises and falls 75 % of it (0.045 u, still well inside the 0.2 u the torso overlaps the legs, so no
// gap opens at the hips); a seated one keeps roverArt's amount (its hip line meets the seat and the lap card).
const BREATH = ['const bodyDy = G ? bob : bob * 0.4;', 'const bodyDy = G ? bob : bob * (o.seated ? 0.4 : 0.75);'];
// (round 6) seated figures and the long stride, added inside roverArt's closure (in memory, the file is not edited):
//   ROVER_EXTRA.look(who) -> the look object (pants, boots... colours for the kit's 3D thighs);
//   ROVER_EXTRA.legs(list, t, size) draws only a figure's two legs (roverArt's own legSvg: trousers and boots), standing on
//   its feet line; c.o.kick = [[t0, t1]] makes them kick on twos (a tied man struggling). The kit draws the torso with
//   roverArt's `seated` option (no legs) and these legs on a second card just in front of the seat.
//   gait 'stride': the walk cycle with a larger swing (amp, default 1.0; roverArt's walk is 0.5). The planted foot moves
//   0.3 * amp u per drawing at 7 drawings a second, so the body must travel 2.1 * amp u/s for the feet not to slide.
const KIT_SIT = "g.ROVER_EXTRA.look = (who) => SHEET_CAST[who]();" +
  " g.ROVER_EXTRA.legs = (list, t, size) => { NOW = t || 0; const W = size.w, H = size.h, tt = twos(t || 0);" +
  " return `<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 ${W} ${H}\" width=\"${W}\" height=\"${H}\" style=\"display:block\">` + list.map((c) => { const L = SHEET_CAST[c.who](), o = c.o || {};" +
  " let a = { lift: 0, dx: 0 }, b = { lift: 0, dx: 0 }; const k = (o.kick || []).find((w) => tt >= w[0] && tt < w[1]);" +
  " if (k) { const n = Math.floor((tt - k[0]) * 12 + 1e-6) % 4; if (n === 0) a = { lift: 0.55, dx: -0.08 }; else if (n === 2) b = { lift: 0.55, dx: 0.08 }; else if (n === 1) a = { lift: 0.2, dx: -0.03 }; else b = { lift: 0.2, dx: 0.03 }; }" +
  " return `<g transform=\"translate(${r1(c.x)},${r1(c.y)}) scale(${c.u})\">` + legSvg(-1, a, L) + legSvg(1, b, L) + `</g>`; }).join('') + `</svg>`; };" +
  " const _gaitState = gaitState; gaitState = function (g, tt) { if (g.type !== 'stride') return _gaitState(g, tt);" +
  " const d = g.dir || 1, a = g.amp || 1.0, ph = Math.floor(tt * 7 + 0.001 + (g.offset || 0)) % 4;" +
  " const down = { lift: 0, dx: d * 0.3 * a }, up = { lift: 0.62 * a, dx: -d * 0.34 * a }, passA = { lift: 0.3 * a, dx: 0 }, passB = { lift: 0.04, dx: 0 };" +
  " const legs = [{ L: up, R: down }, { L: passA, R: passB }, { L: down, R: up }, { L: passB, R: passA }][ph];" +
  " const arms = [{ L: 'swingF', R: 'swingB' }, { L: 'rest', R: 'rest' }, { L: 'swingB', R: 'swingF' }, { L: 'rest', R: 'rest' }][ph];" +
  " return { legs, bob: [-0.07, 0.11, -0.07, 0.11][ph] * Math.min(a, 0.8), arms, lean: d * 4 + (ph % 2 ? 0 : d), turn: d * 0.8 }; };";
// (run round) the library's drawing pieces, exposed read-only for kit-side figures drawn in roverArt's own language
// (lib/runner.js: the turned run). reset(t) starts a drawing like ROVER.puppets() does (ids, clock).
const KIT_LIB = "g.ROVER_EXTRA.lib = { head, hand, armSvg, legSvg, mul, mix, line, path, poly, ell, circ, rect, r1, uid, twos, EXPR, mixExpr, DEFS, SHEET_CAST, ITEMS, ARMP, HANDP, autoAct," +
  " reset: (t) => { uidN = 0; CAMO = null; CUR = ''; NOW = t || 0; } };";
// project = the project's looks.js module (optional): { LOOKS, ITEMS, PROPS }
//   LOOKS: { name: spec }  spec = a plain object (built by IN_CLOSURE's buildLook), or a code string / function evaluated
//          inside roverArt's closure (advanced: may call mkLook, hero, extra directly)
//   ITEMS: { name: { mode: 'palm' | 'grip', svg } | () => that }   held items (o.holds: { R: 'name' })
//   PROPS: { name: svg | () => svg }                                 torso props (o.prop: 'name')
export async function loadRover(url = './vendor/roverArt.js', project = {}) {
  let src = await (await fetch(url)).text();
  if (src.includes(BREATH[0])) src = src.replace(BREATH[0], BREATH[1]); else console.warn('roverArt: breath anchor not found');
  const looks = project.LOOKS || {}, specs = {}, code = {};
  for (const [k, v] of Object.entries(looks)) {
    if (typeof v === 'string') code[k] = v; else if (typeof v === 'function') code[k] = `(${v.toString()})`; else if (v && typeof v === 'object') specs[k] = v;
    else console.warn(`looks.js: ${k} is not a spec object, a code string or a function`);
  }
  window.__PROJECT_LOOKS = specs;
  const anchor = '  g.ROVER = {', i = src.lastIndexOf(anchor);
  let out = src;
  if (i >= 0) {
    const reg = Object.entries(Object.assign({}, EXTRA_CAST, code)).map(([k, v]) => `${JSON.stringify(k)}: ${v}`).join(', ');
    out = src.slice(0, i) + `  Object.assign(SHEET_CAST, { ${reg} });\n  g.ROVER_EXTRA = { ITEMS, MASK };\n  ${KIT_ARMS}\n  ${KIT_CLASP}\n  ${KIT_RIDE}\n  ${KIT_SIT}\n  ${KIT_HORSE}\n  ${KIT_LIB}\n  ${KIT_HEN}\n  (${IN_CLOSURE.toString()})();\n` + src.slice(i);
  } else throw new Error('roverArt: the `g.ROVER = {` anchor was not found (is vendor/roverArt.js the right file?)');
  const s = document.createElement('script'); s.textContent = out + '\n//# sourceURL=roverArt.patched.js'; document.head.appendChild(s);
  if (!window.ROVER) throw new Error('roverArt did not load (a syntax error in a looks.js code string, or in the patch: run node --check on the patched text)');
  window.ROVER_EXTRA ||= { ITEMS: {}, MASK: '#26252d' };
  window.ROVER_EXTRA.PROJECT_ITEMS = project.ITEMS || {}; window.ROVER_EXTRA.PROJECT_PROPS = project.PROPS || {};
  for (const k of Object.keys(looks)) { try { window.ROVER_EXTRA.look(k); } catch (e) { throw new Error(`looks.js: look '${k}' fails to build: ${e.message}`); } }
  return window.ROVER;
}
// Held items in roverArt's drawing language (flat shapes, puppet units, y up is negative). 'palm' items rest on the
// open hand (fingers behind, thumb on top); 'grip' items pass through the fist. Items stay upright whatever the arm does.
const r2 = (v) => Math.round(v * 1000) / 1000;
const R_ = (x, y, w, h, fill, ex = '') => `<rect x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}" fill="${fill}" ${ex}/>`;
const C_ = (x, y, r, fill, ex = '') => `<circle cx="${r2(x)}" cy="${r2(y)}" r="${r2(r)}" fill="${fill}" ${ex}/>`;
const L_ = (d, stroke, w, ex = '') => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${ex}/>`;
const P_ = (d, fill, ex = '') => `<path d="${d}" fill="${fill}" ${ex}/>`;
export const KIT_ITEMS = {
  // a dark billfold with a strap and a brass snap; walletS is the same in tan leather (roverArt's own 'wallet' is brown)
  walletB: () => ({ mode: 'palm', svg: R_(-0.42, -0.74, 0.84, 0.66, '#2f2a36', 'rx="0.09"') + R_(-0.3, -0.92, 0.5, 0.34, '#6f9a6a', 'rx="0.03"') + R_(-0.2, -0.99, 0.5, 0.34, '#8fb888', 'rx="0.03"') +
    R_(-0.42, -0.58, 0.84, 0.52, '#3e3848', 'rx="0.09"') + R_(-0.42, -0.58, 0.84, 0.12, '#4c4558', 'rx="0.06"') + L_('M -0.34,-0.4 L -0.34,-0.13 L 0.34,-0.13 L 0.34,-0.4', '#8c84a0', 0.022, 'stroke-dasharray="0.06 0.05"') +
    R_(-0.09, -0.6, 0.18, 0.34, '#28232e', 'rx="0.07"') + C_(0, -0.33, 0.065, '#d6a957') + C_(-0.018, -0.348, 0.026, '#f1d679') }),
  // a document held up by its lower edge (0.72 x 0.98 u): cream sheet, red border, three lines, a gold seal
  paper: () => ({ mode: 'grip', svg: `<g transform="rotate(-6)">` + R_(-0.36, -1.02, 0.72, 0.98, '#efe6d0', 'rx="0.03"') + R_(-0.31, -0.97, 0.62, 0.88, 'none', 'stroke="#9c2b2b" stroke-width="0.035"') +
    L_('M -0.22,-0.83 L 0.22,-0.83 M -0.22,-0.68 L 0.22,-0.68 M -0.22,-0.55 L 0.08,-0.55', '#8a7a62', 0.04) + C_(0.15, -0.3, 0.1, '#b8924a') + C_(0.13, -0.32, 0.055, '#d8b46a') + `</g>` }),
  // an iron key ring through the fist, three keys hanging under it
  keys: () => ({ mode: 'grip', svg: `<circle cx="0" cy="0.16" r="0.2" fill="none" stroke="#4a4a52" stroke-width="0.06"/>` +
    [[-0.12, -14], [0.02, 0], [0.15, 13]].map(([x, a]) => `<g transform="rotate(${a} ${x} 0.34)">` + C_(x, 0.4, 0.075, '#7a7a84') + C_(x, 0.4, 0.032, '#3a3a40') + R_(x - 0.025, 0.46, 0.05, 0.42, '#7a7a84') + R_(x, 0.76, 0.1, 0.05, '#7a7a84') + R_(x, 0.84, 0.08, 0.04, '#7a7a84') + `</g>`).join('') }),
  // a pitchfork and a torch, upright through the fist
  pitchfork: () => ({ mode: 'grip', svg: R_(-0.06, -2.5, 0.12, 3.9, '#9a7a52', 'rx="0.05"') + R_(-0.06, -2.5, 0.04, 3.9, '#b8966a') +
    R_(-0.34, -2.62, 0.68, 0.14, '#4a4a52', 'rx="0.05"') + R_(-0.08, -2.7, 0.16, 0.22, '#4a4a52', 'rx="0.04"') +
    [-0.3, 0, 0.3].map((x) => `<path d="M ${x - 0.04},-2.58 L ${x - 0.035},-3.3 Q ${x},-3.42 ${x + 0.035},-3.3 L ${x + 0.04},-2.58 Z" fill="#5a5a64"/>`).join('') }),
  torch: () => ({ mode: 'grip', svg: R_(-0.08, -1.05, 0.16, 1.8, '#7a5a3a', 'rx="0.06"') + R_(-0.13, -1.32, 0.26, 0.34, '#3a2e2a', 'rx="0.08"') + L_('M -0.12,-1.2 L 0.12,-1.14 M -0.12,-1.08 L 0.12,-1.02', '#5a4a40', 0.03) +
    P_('M -0.26,-1.34 Q -0.34,-1.7 -0.12,-1.98 Q -0.08,-1.78 0.0,-2.3 Q 0.1,-1.9 0.2,-2.02 Q 0.36,-1.66 0.26,-1.34 Z', '#e8742a') +
    P_('M -0.15,-1.36 Q -0.18,-1.62 -0.04,-1.78 Q 0.0,-1.66 0.04,-1.92 Q 0.12,-1.7 0.16,-1.6 Q 0.2,-1.46 0.15,-1.36 Z', '#ffd36a') }),
  // a sword held upright: grip, pommel, cross-guard, a blade with a shaded half and a fuller
  sword: () => ({ mode: 'grip', svg: R_(-0.07, -0.22, 0.14, 0.56, '#5a3a24', 'rx="0.04"') + C_(0, 0.38, 0.11, '#b8924a') + R_(-0.44, -0.33, 0.88, 0.11, '#b8924a', 'rx="0.05"') +
    P_('M -0.085,-0.33 L -0.085,-2.75 L 0,-2.96 L 0.085,-2.75 L 0.085,-0.33 Z', '#ccd0da') + P_('M 0,-0.33 L 0,-2.96 L 0.085,-2.75 L 0.085,-0.33 Z', '#a6aab6') + L_('M -0.02,-0.45 L -0.02,-2.4', '#9a9eaa', 0.025) }),
  // a glass flask (conical, liquid in the bottom third) resting on the palm; flaskGlow: the liquid lit from inside
  flask: () => ({ mode: 'palm', svg: P_('M -0.32,-0.02 L 0.32,-0.02 L 0.11,-0.46 L 0.11,-0.76 L -0.11,-0.76 L -0.11,-0.46 Z', '#d8eaee', 'opacity="0.92"') + P_('M -0.29,-0.05 L 0.29,-0.05 L 0.17,-0.3 L -0.17,-0.3 Z', '#5fb86a') +
    R_(-0.14, -0.8, 0.28, 0.06, '#c2d8de', 'rx="0.02"') + L_('M -0.05,-0.7 L -0.05,-0.48 L -0.18,-0.2', '#ffffff', 0.03, 'opacity="0.7"') }),
  flaskGlow: () => ({ mode: 'palm', svg: C_(0, -0.2, 0.42, '#c8ff9a', 'opacity="0.25"') + KIT_ITEMS.flask().svg.replace('#5fb86a', '#b4ff7a') }),
  // a rolled scroll held across the fist, and a map (an open sheet with a coast, a dotted route and a red X)
  scroll: () => ({ mode: 'grip', svg: R_(-0.6, -0.15, 1.2, 0.3, '#e6d8b2', 'rx="0.06"') + R_(-0.6, -0.15, 1.2, 0.09, '#f2e8cc', 'rx="0.04"') + `<ellipse cx="-0.6" cy="0" rx="0.07" ry="0.15" fill="#c8b48a"/><ellipse cx="0.6" cy="0" rx="0.07" ry="0.15" fill="#c8b48a"/>` + R_(0.18, -0.16, 0.06, 0.32, '#8a2a2a') }),
  map: () => ({ mode: 'grip', svg: `<g transform="rotate(-4)">` + R_(-0.55, -0.82, 1.1, 0.78, '#dcc898', 'rx="0.03"') + R_(-0.55, -0.82, 1.1, 0.06, '#c8b07a') +
    P_('M -0.4,-0.7 Q -0.1,-0.78 0.05,-0.6 Q 0.25,-0.45 0.12,-0.28 Q -0.1,-0.16 -0.32,-0.24 Q -0.48,-0.42 -0.4,-0.7 Z', '#a8b87a') + L_('M -0.25,-0.45 Q 0.1,-0.4 0.3,-0.2', '#7a5a3a', 0.025, 'stroke-dasharray="0.05 0.04"') +
    L_('M 0.26,-0.26 L 0.36,-0.14 M 0.36,-0.26 L 0.26,-0.14', '#a8262a', 0.045) + `</g>` }),
  // a ceramic bowl resting on the palm (glaze outside, a lighter rim, a dark inside)
  bowl: () => ({ mode: 'palm', svg: P_('M -0.46,-0.36 Q -0.42,0.02 0,0.03 Q 0.42,0.02 0.46,-0.36 Z', '#4f6f8f') + P_('M 0.1,-0.36 L 0.46,-0.36 Q 0.42,0.02 0.05,0.03 Q 0.3,-0.1 0.1,-0.36 Z', '#3f5a76') + `<ellipse cx="0" cy="-0.36" rx="0.46" ry="0.09" fill="#d8d2c4"/><ellipse cx="0" cy="-0.35" rx="0.4" ry="0.06" fill="#2a2a30"/>` }),
};
KIT_ITEMS.cup = KITC_ITEMS.cup;   // a tin cup (lib/kitC_items.js)
KIT_ITEMS.walletS = () => { const it = KIT_ITEMS.walletB(); it.svg = it.svg.replaceAll('#2f2a36', '#8a6440').replaceAll('#3e3848', '#a87c4e').replaceAll('#4c4558', '#bf9262').replaceAll('#28232e', '#6e4e30').replaceAll('#8c84a0', '#ead2a2'); return it; };
// torso props (o.prop: 'name'): the engine has none of its own; a project adds them in looks.js PROPS
export const KIT_PROPS = {};
// puppet options from the shot list (plain JSON) -> roverArt options: holds: { R: 'name' } -> the item drawing (project
// ITEMS first, then roverArt's ITEMS: book, coins, coin, sack, wallet, bottle, lantern, then KIT_ITEMS), mask: true -> MASK,
// prop: 'name' -> the torso prop svg (project PROPS, then KIT_PROPS)
export function resolveOpts(o) {
  const X = window.ROVER_EXTRA, out = JSON.parse(JSON.stringify(o || {})), PI = X.PROJECT_ITEMS || {}, PP = X.PROJECT_PROPS || {};
  const call = (v) => (typeof v === 'function' ? v() : v);
  if (out.mask === true) out.mask = X.MASK;
  if (out.holds) for (const k of Object.keys(out.holds)) { const v = out.holds[k]; if (typeof v !== 'string') continue;
    const it = PI[v] ? call(PI[v]) : X.ITEMS[v] ? X.ITEMS[v]() : KIT_ITEMS[v] ? KIT_ITEMS[v]() : null;
    if (!it) console.warn(`holds: no item '${v}' (project ITEMS, roverArt ITEMS or KIT_ITEMS)`); out.holds[k] = it; }
  if (typeof out.prop === 'string') { const v = out.prop; out.prop = PP[v] ? call(PP[v]) : KIT_PROPS[v] ? KIT_PROPS[v]() : ''; if (!out.prop) console.warn(`prop: no torso prop '${v}'`); }
  return out;
}
