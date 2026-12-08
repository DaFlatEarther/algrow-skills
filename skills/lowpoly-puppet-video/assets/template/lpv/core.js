// Shared by the film page (film.js), the check page (check.js) and the sheet page (sheet.js): load the project, build
// one shot of the shot list with the engine (lib/shot.js), draw a frame.
import { Q } from '../lib/core.js';
import { loadRover } from '../lib/rover.js';
import { runShot } from '../lib/shot.js';

export const FPS = 24;
export const U = (p) => new URL(p, document.baseURI).href;   // project-relative
export const f0 = (s) => Math.round(s.start * FPS), f1 = (s) => Math.round(s.end * FPS);
export const vars = () => { try { return (window.__hyperframes && window.__hyperframes.getVariables && window.__hyperframes.getVariables()) || {}; } catch (e) { return {}; } };

export async function loadProject() {
  const seq = await (await fetch(U('shots.json'), { cache: 'no-store' })).json();
  const looks = (await fetch(U('looks.js'), { method: 'HEAD' })).ok ? await import(U('looks.js')) : {};
  await loadRover(U('vendor/roverArt.js'), looks);
  return seq;
}

// the WebGL canvases of the shot that is open. With `out` (a 2D canvas that stays in the page) they are kept out of the
// document: the page then shows only the 2D copy of each frame, which HyperFrames can capture on its fast path
let glCanvases = [];
const ours = (c) => !c.id.startsWith('__hf') && !c.firstElementChild;   // never HyperFrames' own capture canvas (it wraps the page)
function dropCanvases(keep) {
  for (const c of [...document.querySelectorAll('canvas'), ...glCanvases]) {
    if (c === keep || !ours(c)) continue;
    try { const gl = c.getContext('webgl2') || c.getContext('webgl'); const ext = gl && gl.getExtension('WEBGL_lose_context'); if (ext) ext.loseContext(); } catch (e) { /* a 2D canvas */ }
    c.remove();
  }
  glCanvases = [];
  // HyperFrames keeps a list of every canvas that ever opened a context. Over a long film that is every character
  // drawing and every set texture of every shot: the memory fills and the render slows down shot after shot. Drop the
  // ones that are no longer on the page, so the previous shot can be freed.
  for (const k of ['__hf_accel_canvases', '__hf_canvas_2d']) if (Array.isArray(window[k])) window[k] = window[k].filter((c) => c.isConnected);
}

// builds `entry` (replacing the shot that was open) at w x h and puts its canvas in `stage`; with `out`, the shot's
// canvas stays off the page and present() copies each finished frame into `out`
export async function openShot(entry, seq, stage, w = 1920, h = 1080, out = null) {
  dropCanvases(out);
  Q.set('w', w); Q.set('h', h);
  if (vars().fast || vars().draft) Q.set('ss', 1);   // --variables '{"fast":true}': no supersampling (about a third of the 3D cost; the picture is very close)
  const set = await import(U(`sets/${entry.set}.js`));
  await runShot({ set, entry, seq });
  for (const c of document.querySelectorAll('canvas')) if (c.parentElement === document.body && ours(c)) { if (out) { c.remove(); glCanvases.push(c); } else stage.appendChild(c); }
}
export function present(out) { const g = out.getContext('2d'); for (const c of glCanvases) g.drawImage(c, 0, 0, out.width, out.height); }

// one job at a time, in the order HyperFrames asks; every seek waits for its own frame
export function onSeek(draw, key) {
  let chain = Promise.resolve();
  const queue = (T) => (chain = chain.then(() => draw(T)).catch((e) => { console.error('LPV ERROR ' + String((e && e.stack) || e)); }));
  window.addEventListener('hf-seek', (e) => { const p = queue(e.detail.time); if (e.detail.waitUntil) e.detail.waitUntil(p); });
  window.__hf = window.__hf || {}; window.__hf.buildReady = window.__hf.buildReady || {};
  window.__hf.buildReady[key] = queue(0);
}
