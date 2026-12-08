// (round 8, fork C) held items for the road camp, in roverArt's drawing language (flat shapes, puppet units, the fist at
// the origin): a tin cup of coffee held by its body ('cup'). Registered into window.ROVER_EXTRA.ITEMS by the set's build
// (the set is built before the cast is added, so a cast entry can say holds: { L: 'cup' }). Nothing in roverArt changes.
const r2 = (v) => Math.round(v * 1000) / 1000;
const R_ = (x, y, w, h, fill, ex = '') => `<rect x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}" fill="${fill}" ${ex}/>`;
const E_ = (cx, cy, rx, ry, fill) => `<ellipse cx="${r2(cx)}" cy="${r2(cy)}" rx="${r2(rx)}" ry="${r2(ry)}" fill="${fill}"/>`;
export const KITC_ITEMS = {
  // a tin cup (about 9 cm on an adult): a grey body slightly wider at the rim, a darker band, the coffee seen over the rim,
  // a handle loop on the outer side
  cup: () => ({ mode: 'grip', svg: `<path d="M -0.3,-0.46 L 0.3,-0.46 L 0.26,0.26 Q 0,0.31 -0.26,0.26 Z" fill="#9aa2ac"/>` + R_(-0.29, -0.3, 0.58, 0.07, '#7f8791') +
    E_(0, -0.46, 0.3, 0.07, '#c8ced6') + E_(0, -0.45, 0.24, 0.05, '#3a2418') +
    `<path d="M 0.28,-0.36 Q 0.5,-0.34 0.48,-0.12 Q 0.46,0.04 0.27,0.04" fill="none" stroke="#7f8791" stroke-width="0.06"/>` }),
};
export function registerKitC() {
  const X = (window.ROVER_EXTRA ||= { ITEMS: {}, MASK: '#26252d' });
  X.ITEMS ||= {}; for (const [k, f] of Object.entries(KITC_ITEMS)) if (!X.ITEMS[k]) X.ITEMS[k] = f;
}
