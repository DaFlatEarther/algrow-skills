// The check page (lpv-check.html): one frame per shot. Frame i builds shot i, runs the engine's checks on it (props and
// figures that intersect or float, the measured framing, the same clipping tests on every frame of the shot) and prints
// the result on the console as "LPV ..." lines, which `hyperframes render` echoes; the picture of the frame is the
// shot at 60 % of its length, so the rendered PNG sequence is also a review strip of the whole film.
// Variables (--variables '{"only":"a,b","sweep":false}'): only = scene names to check; sweep = false skips the
// per-frame pass. Run it through `node scripts/lpv.mjs check`, which also sorts the report.
import { FPS, loadProject, openShot, onSeek, vars } from './core.js';

const stage = document.getElementById('lpv-stage');
const seq = await loadProject(), V = vars();
const only = V.only ? new Set(String(V.only).split(',').map((s) => s.trim()).filter(Boolean)) : null;
const list = seq.shots.filter((s) => !only || only.has(s.scene));
const done = new Set();
const fig = (r) => `${r.who} ${(r.hFrac * 100).toFixed(0)}% x${(r.x * 100).toFixed(0)}` + (r.faceHidden > 0.02 ? ` HID${(r.faceHidden * 100).toFixed(0)}%(${r.hiddenBy})` : '') + (r.faceCut ? ` CUT-${r.faceCut}` : '') + (r.stack ? ` STACK(${r.stack})` : '') + (r.back ? ' [back]' : '');
let cur = null;
onSeek(async (T) => {
  const i = Math.max(0, Math.round(T * FPS)), entry = list[Math.min(i, list.length - 1)];
  if (!entry) return;
  const dur = entry.end - entry.start, n = Math.max(1, Math.round(dur * FPS)), mid = Math.min(n - 1, Math.round(n * 0.6)) / FPS;
  if (entry !== cur) { await openShot(entry, seq, stage, 960, 540); cur = entry; }
  if (!done.has(entry.scene)) {
    done.add(entry.scene);
    const stat = window.clipReport || [], style = window.shotReport || [], sweep = V.sweep === false ? null : window.clipSweep(FPS, n);
    const bad = stat.length + style.length + (sweep ? sweep.length : 0);
    console.log(`LPV SHOT ${entry.scene} ${bad ? 'WARN' : 'ok'} static:${stat.length} style:${style.length} sweep:${sweep ? sweep.length : 'skipped'} frames:${n} index:${i}`);
    for (const l of stat) console.log(`LPV   ${entry.scene} CLIP ${l}`);
    for (const l of style) console.log(`LPV   ${entry.scene} STYLE ${l}`);
    for (const l of sweep || []) console.log(`LPV   ${entry.scene} SWEEP ${l}`);
    for (const t of [0, Math.round(n / 2) / FPS, (n - 1) / FPS]) console.log(`LPV   ${entry.scene} LAYOUT t=${t.toFixed(2)}: ` + window.layoutReport(t).map(fig).join('  '));
  }
  await window.renderFrame(mid);
}, 'lpv-check');
