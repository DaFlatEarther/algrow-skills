// Name label in the reference style (roverArt's old label()): lowercase bold sans, warm white #f6efe2,
// right-aligned lines ending at xEdge, a short curved arrow under them pointing at the character, a soft drop shadow.
// Drawn on a 2D canvas at the pipeline's internal resolution and composited over the frame (never occluded, never
// tinted, not blurred with the background). New here: it pops in quickly a few frames after the cut.
//   labelOverlay(pipe, { who: 'mara', lines: ['mara', 'okafor'], xEdge: 860, y: 430, size: 112, at: 0.17, flip: false })
//   xEdge / y / size are in 1920x1080 frame pixels (y = baseline of the last line), like the film.
import { THREE } from './core.js';

// The style rule: the lowercase label + hooked arrow only INTRODUCES A CHARACTER by name, the first time that character is
// on screen with a label. No floating years, places or business names: a date or a place name goes on a prop in the set
// (a calendar page, a sign, a plaque, a newspaper). labelProblem() is part of every build: the label must name its
// character (label.who, a cast member of the shot), be one or two short lowercase lines with no digits, and be that
// character's first label in the shot list (by start time).
export function labelProblem(entry, seq) {
  const label = entry.label; if (!label) return null;
  const lines = label.lines || [], txt = lines.join(' / '), out = [];
  if (!lines.length || lines.length > 2) out.push(`has ${lines.length} lines (one or two: a first name, a family name)`);
  if (lines.some((l) => l !== l.toLowerCase())) out.push('is not lowercase');
  if (lines.some((l) => /\d/.test(l))) out.push('has digits (a date belongs on a prop: a calendar, a sign)');
  if (lines.some((l) => l.length > 16)) out.push('has a line over 16 letters (a name, not a caption)');
  if (!label.who) out.push('has no "who" (the cast member it introduces)');
  else if (!(entry.cast || []).some((c) => c.who === label.who)) out.push(`names who "${label.who}", who is not in this shot's cast`);
  else { const earlier = (seq && seq.shots || []).filter((s) => s !== entry && s.label && s.label.who === label.who && s.start < entry.start);
    if (earlier.length) out.push(`introduces ${label.who} again (already labelled in ${earlier.map((s) => s.scene).join(', ')})`); }
  return out.length ? `LABEL '${txt}' ` + out.join('; ') : null;
}
export const LABEL_FONT = `Inter, "Segoe UI", "Helvetica Neue", Arial, sans-serif`;
const easeOutBack = (x) => { const c1 = 1.9, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };

export function labelOverlay(pipe, o) {
  const L = Object.assign({ xEdge: 860, y: 430, size: 112, at: 4 / 24, pop: 0.22, flip: false, color: '#f6efe2' }, o);
  const IW = pipe.IW, IH = pipe.IH, k = IW / 1920, c = document.createElement('canvas'); c.width = IW; c.height = IH;
  const g = c.getContext('2d'), tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.NoColorSpace; tex.generateMipmaps = false; tex.minFilter = tex.magFilter = THREE.LinearFilter;
  const ov = { tex, rect: [0, 0, 1, 1], alpha: 0 }; pipe.overlays.push(ov);
  const lh = L.size * 0.98, y0 = L.y - (L.lines.length - 1) * lh, s = L.flip ? -1 : 1, ax = L.xEdge - s * 190, ay = L.y + 30;
  // layout box (frame px at 1920) for the inside-the-frame check and the pop pivot
  g.font = `800 ${L.size * k}px ${LABEL_FONT}`; g.letterSpacing = `${-L.size * 0.045 * k}px`;
  const wMax = Math.max(...L.lines.map((ln) => g.measureText(ln).width)) / k;
  const box = L.flip ? [L.xEdge, y0 - L.size * 0.78, L.xEdge + wMax, ay + 84 + 26] : [L.xEdge - wMax, y0 - L.size * 0.78, L.xEdge, ay + 84 + 26];
  const pivot = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2];
  let last = null;
  const draw = (sc) => {
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, IW, IH);
    g.setTransform(k * sc, 0, 0, k * sc, k * pivot[0] * (1 - sc), k * pivot[1] * (1 - sc));
    g.shadowColor = 'rgba(0,0,0,0.38)'; g.shadowBlur = 18 * k * sc; g.shadowOffsetX = 0; g.shadowOffsetY = 6 * k * sc;
    g.fillStyle = L.color; g.strokeStyle = L.color; g.font = `800 ${L.size}px ${LABEL_FONT}`; g.letterSpacing = `${-L.size * 0.045}px`; g.textAlign = L.flip ? 'left' : 'right'; g.textBaseline = 'alphabetic';
    L.lines.forEach((ln, i) => g.fillText(ln, L.xEdge, y0 + i * lh));
    g.lineWidth = 10; g.lineCap = 'round'; g.beginPath(); g.moveTo(ax, ay); g.quadraticCurveTo(ax - 6 * s, ay + 78, ax + 118 * s, ay + 84); g.stroke();
    g.save(); g.translate(ax + 118 * s, ay + 84); g.rotate(((L.flip ? 172 : 8) * Math.PI) / 180); g.beginPath(); g.moveTo(40, 0); g.lineTo(-12, -24); g.lineTo(-12, 24); g.closePath(); g.fill(); g.restore();
    tex.needsUpdate = true;
  };
  return {
    box, ov,
    // pop: nothing until `at`, then scale 0.72 -> overshoot -> 1 and fade in over `pop` seconds
    update(t) {
      const u = Math.max(0, Math.min(1, (t - L.at) / L.pop)); ov.alpha = Math.min(1, u * 2.2);
      const sc = u >= 1 ? 1 : 0.72 + 0.28 * easeOutBack(u), key = u <= 0 ? -1 : Math.round(sc * 1000);
      if (key !== last) { if (u > 0) draw(sc); last = key; }
    },
    inside(W = 1920, H = 1080, margin = 24) { return box[0] >= margin && box[1] >= margin && box[2] <= W - margin && box[3] <= H - margin; },
  };
}
