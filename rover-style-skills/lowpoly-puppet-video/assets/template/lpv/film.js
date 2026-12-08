// The film page. HyperFrames seeks the page frame by frame ("hf-seek"); for each time this finds the shot of
// shots.json that holds the frame, builds it once, and draws the frame. Frame times come from frame numbers at 24 fps,
// so a shot always starts on its own first drawing.
import { FPS, f0, f1, loadProject, openShot, onSeek, present } from './core.js';

const stage = document.getElementById('lpv-stage');
const out = document.createElement('canvas'); out.width = 1920; out.height = 1080; stage.appendChild(out);
const seq = await loadProject();
const BASE = f0(seq.shots[0]);
let cur = null;
onSeek(async (T) => {
  const n = BASE + Math.max(0, Math.round(T * FPS));
  const entry = seq.shots.find((s) => n >= f0(s) && n < f1(s)) || seq.shots[seq.shots.length - 1];
  if (entry !== cur) { await openShot(entry, seq, stage, 1920, 1080, out); cur = entry; }
  await window.renderFrame(Math.max(0, Math.min(n, f1(entry) - 1) - f0(entry)) / FPS);
  present(out);
}, 'lpv-film');
