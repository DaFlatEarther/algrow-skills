// EXAMPLE: how a person is written. Two grey bodies made of the same numbers, so that you see what a number does. Not your style: delete it, write yours from the reference
// (how many heads high, how wide, how large the eyes, which clothes; every colour with its shadow colour). All words: assets/cel/people/c_cast.js, c_head.js, c_hair.js, c_wear.js
import { person } from '@cel/people/cast.js';
const body = (H, heads, more = {}) => ({ size: { H, heads, ...more }, face: { skin: '#d8d8d8', shade: '#9a9a9a', hair: '#505050', browCol: '#404040', blush: 0 }, hair: { style: 'crop', col: '#505050', shade: '#303030' },
  wear: { top: { kind: 'tee', col: '#a0a0a0', shade: '#6c6c6c' }, bottom: { kind: 'trousers', col: '#6a6a6a', shade: '#444444' }, shoes: { kind: 'shoe', col: '#383838' } } });
export const things = { long: person('long', body(1.85, 7)), short: person('short', body(1.3, 4.2, { fat: .6, belly: .4 })) };
