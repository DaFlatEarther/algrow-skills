// DELETE, NOT YOUR STYLE. One person of the film = one file with numbers. Where each number comes from: references/block-animation.md
import { person } from '@blox/people/person.js';
export const things = { figure: (G, o) => person(G, { ...o,
  size: { legH: .70, legW: .27, legD: .25, torW: .56, torH: .64, torD: .30, armW: .22, armD: .235, armL: .66, head: 1.2 }, round: .04,          // metres; round = how soft the edges of the blocks are
  skin: '#c79f86', face: { iris: '#4f5f63', lid: .28 }, hair: { style: 'part', color: '#5b4738', seed: 4 },
  wear: { top: { color: '#7d8894', cloth: 'cotton', collar: 'round' }, legs: { color: '#55565c', cloth: 'denim' }, shoes: { color: '#6a5f55' } } }) };
