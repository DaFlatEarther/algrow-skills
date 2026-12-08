// The project's characters. Each look is a plain spec: roverArt's mkLook options plus the kit's hats, outfits and extras
// (references/characters.md has every option and the colour rules). Check a new look with:
//   node <skill>/scripts/lpv.mjs sheet ada,ben                      -> qa/sheet_ada.png, qa/sheet_ben.png
export const LOOKS = {
  // a young woman: dark bob, green dress with a cream collar
  ada: { skin: '#e8bc9e', hair: '#3a2420', hairStyle: 'bob', lashes: true, iris: '#5a7f5a',
    outfit: 'dress', top: '#5d7a6a', collar: '#e8dcc0', skirt: '#4a6256', pants: '#4a6256', boots: '#2a2028' },
  // a man in his forties: close-cropped hair, short beard, round glasses, a rust waistcoat over a white shirt
  ben: { skin: '#9a6a4a', hair: '#1a1416', hairStyle: 'buzz', beard: '#1a1416', beardK: 0.55, glasses: true,
    outfit: 'vest', top: '#8a4a2a', shirt: '#e2dcce', sleeve: '#e2dcce', tie: '#2f3a4a', pants: '#3a3a48', boots: '#2a2028' },
};
// Held items of this project (o.holds: { R: 'name' }) in puppet units, y up is negative: { mode: 'palm' | 'grip', svg }.
// The engine already has: book, coins, coin, sack, wallet, bottle, lantern (roverArt) and paper, keys, pitchfork, torch,
// cup, sword, flask, flaskGlow, scroll, map, bowl, walletB, walletS (lib/rover.js KIT_ITEMS).
// This film's own held items, drawn from its script (the letter the story is about). Empty hands are the default;
// the stock items listed above are placeholders: draw your film's objects here.
export const ITEMS = {
  // a folded letter held by its lower edge: cream paper, blue ink lines, a broken red wax seal (0.7 x 0.95 u)
  letter: { mode: 'grip', svg: '<g transform="rotate(-6)"><rect x="-0.35" y="-1.0" width="0.7" height="0.95" rx="0.03" fill="#efe6d0"/>' +
    '<path d="M -0.35,-0.52 L 0.35,-0.52" stroke="#d8ccb0" stroke-width="0.03" fill="none"/>' +
    '<path d="M -0.24,-0.86 L 0.24,-0.86 M -0.24,-0.74 L 0.2,-0.74 M -0.24,-0.62 L 0.1,-0.62 M -0.24,-0.4 L 0.22,-0.4 M -0.24,-0.28 L 0.05,-0.28" stroke="#4a5f8a" stroke-width="0.035" fill="none"/>' +
    '<circle cx="0.2" cy="-0.16" r="0.09" fill="#a8322c"/><circle cx="0.18" cy="-0.18" r="0.04" fill="#c8524a"/></g>' },
};
// Torso props (o.prop: 'name'): svg drawn over the torso, puppet units, origin at the feet.
export const PROPS = {};
