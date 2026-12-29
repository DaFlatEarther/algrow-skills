// main.js - what the page gets as window.T3; the sets of the film are added by toon3d.py (it writes a small entry file that imports them)
import { start, audit, SETS, CAM, G, THREE } from './stage.js';
window.CAM = CAM; export { start, audit, SETS, CAM, G, THREE };
// a score for somebody who is not drawn yet: the grey dummy walks where the figure will walk (toon3d.py check names it)
const act = TOON.act; if (act) TOON.act = Object.assign((name, score, o = {}) => { try { return act(name, score, o); } catch (e) { if (!/nobody called/.test(e.message)) throw e; return t => { let x = o.x || 0, from = x; for (const s of score) if (s.do === 'walk' && t > s.t) { x = from + Math.sign(s.to - from) * Math.min(Math.abs(s.to - from), (t - s.t) * (s.speed || 90)); from = s.to; } return { t, x }; }; } }, act);
export const add = m => { SETS[m.name] = m; };
