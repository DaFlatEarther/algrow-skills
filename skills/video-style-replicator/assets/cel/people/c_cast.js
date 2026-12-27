/* c_cast.js (cast) - what a person is made of, as words and numbers. One grey body stands here so that something moves on the first picture: an EXAMPLE, not your style and nobody's hero.
   People of a film are written in the film's own folder (people/NAME.js, see assets/cel/starter/people/plain.js), from the measures of the reference.
   size: H metres, heads (body = so many heads), fat, broad, belly, hips, bust, child 0..1, long 0..1 (legs) · face: c_head.js DEF · hair: c_hair.js (style, col, beard, hat) · wear: c_wear.js (top, bottom, shoes, tie, sash, chain, scarf, bib, badge)
   extra: glasses, earrings, backpack · hold: things in the hands (c_props.js). Every colour has its shadow colour beside it (`shade`): measure both, a shadow is seldom the same colour made darker */
export const CAST = {
  plain: { size: { H: 1.7, heads: 6 }, face: { skin: '#d8d8d8', shade: '#9a9a9a', hair: '#505050', browCol: '#404040', eye: { iris: '#505050' }, mouth: { lips: '#8a8a8a' }, blush: 0 }, hair: { style: 'crop', col: '#505050', shade: '#303030' },
    wear: { top: { kind: 'tee', col: '#a0a0a0', shade: '#6c6c6c' }, bottom: { kind: 'trousers', col: '#6a6a6a', shade: '#444444' }, shoes: { kind: 'shoe', col: '#383838' } } },
};
