// captions.js - the spoken words, 1 to 3 at a time. Once, in any shots file: TOON.over = S => S.over((K, c) => captions(S, K, c));
// blox.py puts DIR/sound/words.json (or DIR/words.json) into the page: [{ w, t0, t1, who }] in seconds of the film. Look: Object.assign(captions.config, { size, y, max, color, edge, weight }).
// A shot may say capY: 900 (height of the line), capX: 960, or caps: false. The line goes down by itself when a face is behind it.
export const things = {};
const CFG = { size: 60, y: 938, max: 3, chars: 17, gap: .28, hold: .22, lead: .03, color: '#ffffff', edge: 'rgba(10,10,12,.92)', weight: 750 }; let WORDS = (typeof window !== 'undefined' && window.WORDS) || [], G0 = null, FROM = null;
document.fonts.add(new FontFace('Figtree', 'url(/lib/fonts/Figtree.ttf)', { weight: '300 900' }));
const cl = x => Math.min(1, Math.max(0, x)), END = /[.!?…]["'”’)]*$/, PAUSE = /[,;:]["'”’)]*$|^[–—-]$/;
// words that must not stand at the end of a group: they belong to what follows
const LOOSE = new Set("a an the my your his her our their its of to in on at by for with from into and or but as if so no not is are was were i i'm it's he she we they you this that these those very too".split(' '));
export function groups(words) {
  const L = [].concat(words.words || words).map(x => ({ w: String(x.w ?? x.word ?? x.text ?? '').trim(), t0: +(x.t0 ?? x.start ?? 0), t1: +(x.t1 ?? x.end ?? 0), who: x.who })).filter(x => x.w), S = []; let cur = []; const flush = () => { if (cur.length) S.push(cur); cur = []; };
  L.forEach((x, i) => { cur.push(x); const n = L[i + 1]; if (!n || END.test(x.w) || PAUSE.test(x.w) || n.who !== x.who || n.t0 - x.t1 > CFG.gap) flush(); });
  // a phrase is cut into groups of 1 to 3 words: the cheapest way (even length, no loose word at the end, not too short on screen)
  const out = []; for (const p of S) { const n = p.length, best = Array(n + 1).fill(1e9), at = Array(n + 1).fill(0); best[0] = 0; for (let i = 0; i < n; i++) for (let k = 1; k <= CFG.max && i + k <= n; k++) { const g = p.slice(i, i + k), s = g.map(x => x.w).join(' '), last = i + k === n, d = g[k - 1].t1 - g[0].t0; let c = 1; if (s.length > CFG.chars && k > 1) c += 20; if (!last && LOOSE.has(g[k - 1].w.toLowerCase().replace(/[^a-z']/g, ''))) c += 1.6; if (k === 1 && n > 1) c += g[0].w.length > 7 ? .2 : .9; if (d < .28) c += 1.2; if (d > 1.3) c += .6; if (best[i] + c < best[i + k]) { best[i + k] = best[i] + c; at[i + k] = i; } } const cuts = []; for (let i = n; i > 0; i = at[i]) cuts.unshift([at[i], i]); for (const [a, b] of cuts) { const g = p.slice(a, b); out.push({ words: g, text: g.map(x => x.w).join(' '), t0: g[0].t0, t1: g[g.length - 1].t1, who: g[0].who }); } }
  out.forEach((g, i) => { const n = out[i + 1]; g.a = g.t0 - CFG.lead; g.b = n ? Math.min(n.t0 - CFG.lead, g.t1 + (n.t0 - g.t1 < .45 ? .45 : CFG.hold)) : g.t1 + CFG.hold; }); return out;
}
export function captions(S, K, c, o = {}) {
  const src = o.words || WORDS; if (!G0 || FROM !== src) { FROM = src; G0 = groups(src); } const T = S.time, sh = S.shot || {}; if (sh.caps === false) return; let g = null; for (const x of G0) { if (x.a <= T + 1e-6) g = x; else break; } if (!g || T >= g.b || (S.t != null && g.t1 <= T - S.t)) return;   // held for reading, but never over a cut
  const A = T - g.a, e = cl(A / .1), pop = 1 + .09 * Math.pow(1 - cl(A / .13), 2) - .0 , size = o.size || CFG.size, x = o.x || sh.capX || 960; let y = o.y || sh.capY || CFG.y;
  c.save(); c.font = `${CFG.weight} ${size}px Figtree, Arial`; c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.letterSpacing = '-0.3px'; c.fontKerning = 'normal'; const w = c.measureText(g.text).width;
  // a face behind the words: they go down, softly, just under the chin
  if (!sh.capY && !o.y) for (const s of S.seen || []) { let p; try { p = s.a.points().head && S.at(s.a.at('head')); } catch (_) { p = null; } if (!p || p.d < .1) continue; const r = .17 * p.px * (s.o.scale > 0 ? s.o.scale : 1), chin = p.Y + r, over = cl((Math.min(p.X + r, x + w / 2) - Math.max(p.X - r, x - w / 2)) / 60) * cl((y - size * .9 - (p.Y - r)) / 40 + 1); if (chin > y - size * .95 && p.Y - r < y) y += over * (Math.min(1024, chin + size * 1.0) - y); }
  c.translate(x, y - size * .33); c.scale(pop, pop); c.translate(0, size * .33); c.globalAlpha = .25 + .75 * e; c.lineJoin = 'round';
  c.shadowColor = 'rgba(0,0,0,.62)'; c.shadowBlur = size * .30; c.shadowOffsetY = size * .05; c.strokeStyle = CFG.edge; c.lineWidth = size * .155; c.strokeText(g.text, 0, 0); c.shadowBlur = size * .12; c.lineWidth = size * .12; c.strokeText(g.text, 0, 0); c.shadowColor = 'transparent'; c.shadowBlur = 0; c.shadowOffsetY = 0; c.fillStyle = CFG.color; c.fillText(g.text, 0, 0); c.restore();
}
// the mouth of one person on the words: face: { mood: 'bored', ...say(S, 'ANNA') }, last in the face. Shut between the words. No words of that person: `blox.py check` says so
let BY = null, OF = null;
export function say(S, who, k = 1) {
  if (OF !== WORDS) { OF = WORDS; BY = [].concat(WORDS.words || WORDS).map(x => ({ w: String(x.w ?? x.word ?? x.text ?? '').trim(), t0: +(x.t0 ?? x.start ?? 0), t1: +(x.t1 ?? x.end ?? 0), who: x.who })); }
  if (!BY.some(x => x.who === who)) { const N = window.TOON.notes = window.TOON.notes || [], x = `say: no words of "${who}" in sound/words.json, that mouth stays shut`; if (!N.includes(x)) N.push(x); return { talk: 0 }; }
  const w = BY.find(x => x.who === who && x.t0 <= S.time && S.time < x.t1 + .03); if (!w) return { talk: 0 };
  return { mouth: 'talk', talk: k * (.25 + .65 * Math.abs(Math.sin((S.time - w.t0) / Math.max(.05, w.t1 - w.t0) * Math.PI * Math.max(1, Math.round(w.w.length / 3))))) };
}
captions.groups = groups; captions.config = CFG; window.captions = captions; window.say = say;
