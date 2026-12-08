// The character sheet page (lpv-sheet.html): frame i shows the rig's sheet of the i-th look named in the variable
// `who` (--variables '{"who":"ada,ben"}'): the poses, the expressions and two close-ups. Run it through
// `node scripts/lpv.mjs sheet ada,ben`.
import { FPS, loadProject, onSeek, vars } from './core.js';

const stage = document.getElementById('lpv-stage');
await loadProject();
const who = String(vars().who || '').split(',').map((s) => s.trim()).filter(Boolean);
let cur = null;
onSeek(async (T) => {
  const name = who[Math.min(who.length - 1, Math.max(0, Math.round(T * FPS)))];
  if (!name || name === cur) return;
  stage.innerHTML = window.ROVER.sheet(name); cur = name;
}, 'lpv-sheet');
