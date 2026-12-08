// Text on a prop (a sign, a board, a plate, a banner): the lettering is fitted INSIDE the face it is written on.
// Give the prop's own placement and the face's own size; the text is shrunk (never stretched) until it fits inside the
// margins, so it cannot hang over the edge of the board, whatever its length. Use this for every piece of text in a set.
import { THREE, canvasTex } from './core.js';
import { rz, ap, V } from './lowpoly.js';
import { Font } from 'three/addons/loaders/FontLoader.js';

// Lettering styles: pick the one that fits what the text is written ON, never the same face for everything.
//   style        use it for
export const TEXT_STYLES = {
  plain:      { family: 'Arial, "Helvetica Neue", Helvetica, sans-serif', weight: 'bold' },   // neutral fallback
  road:       { file: 'BebasNeue-Regular', family: 'Bebas Neue', solid: true },               // highway, street and town signs, official boards
  shop:       { file: 'Anton-Regular', family: 'Anton', solid: true },                        // shop fronts, posters, billboards
  block:      { file: 'ArchivoBlack-Regular', family: 'Archivo Black', solid: true },         // modern stores, warnings, hospital / station boards
  stencil:    { file: 'StardosStencil-Bold', family: 'Stardos Stencil', solid: true },        // army, crates, containers, checkpoints
  marker:     { file: 'PermanentMarker-Regular', family: 'Permanent Marker' },                // graffiti, hand-painted warnings, cardboard signs
  typewriter: { file: 'SpecialElite-Regular', family: 'Special Elite' },                      // files, letters, labels, evidence tags
  western:    { file: 'Rye-Regular', family: 'Rye', solid: true },                            // saloon, general store, wanted posters
  classic:    { file: 'AbrilFatface-Regular', family: 'Abril Fatface', solid: true },         // hotel, theatre, bank, newspaper heads
  carved:     { file: 'OldStandard-Bold', family: 'Old Standard TT', solid: true },           // gravestones, plaques, monuments, courthouses
  script:     { file: 'Pacifico-Regular', family: 'Pacifico', solid: true },                  // diner, cafe, neon, bakery
  screen:     { file: 'VT323-Regular', family: 'VT323' },                                     // monitors, terminals, tickers
  hand:       { file: 'PatrickHand-Regular', family: 'Patrick Hand' },                        // notes, a child's writing, chalk boards
};
const FONT3D = {};
let loading = null;
// loads the lettering fonts once per page (the shot runner awaits this before a set is built)
export function loadSignFonts() {
  if (!loading) loading = Promise.all(Object.values(TEXT_STYLES).filter((st) => st.file).map(async (st) => {
    const base = new URL(`./fonts/${st.file}`, import.meta.url).href;
    const face = new FontFace(st.family, await (await fetch(base + '.ttf')).arrayBuffer()); await face.load(); document.fonts.add(face);
    if (st.solid) FONT3D[st.family] = new Font(await (await fetch(base + '.json')).json());
  }));
  return loading;
}
const styleOf = (name) => { const st = TEXT_STYLES[name]; if (!st) throw new Error(`text style "${name}" does not exist: ${Object.keys(TEXT_STYLES).join(', ')}`); return st; };
const hash = (str) => { let h = 2166136261; for (const c of str) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };

// pos, rotDeg : the prop's placement (the same values given to World.add / put)
// face        : local centre [x, y, z] of the face the text sits on (a face looking toward local -y, like a sign front)
// w, h        : the size of that FACE in metres (not of the text)
// margin      : [side, top/bottom] as shares of the face (default 12 % each side, 20 % top and bottom)
// lines       : text may be a string or an array of lines
// style       : a name of TEXT_STYLES (default 'plain'); `font` (a CSS font string) overrides it
// worn        : 0..1, paint flaked off (old signs, ruins)
export function textOnFace(S, text, { pos = [0, 0, 0], rotDeg = 0, face = [0, 0, 0], w, h, margin = [0.12, 0.2], color = '#1c1c22',
  style = 'plain', font = null, lit = true, stroke = null, lift = 0.003, worn = 0 } = {}) {
  if (!font) { const st = styleOf(style); font = `${st.weight || ''} 100px ${st.file ? `"${st.family}"` : st.family}`.trim(); }
  const lines = Array.isArray(text) ? text : [text], tw = w * (1 - 2 * margin[0]), th = h * (1 - 2 * margin[1]);
  const PX = 1024, PY = Math.max(32, Math.round((PX * th) / tw));
  const tex = canvasTex(PX, PY, (g, W, H) => {
    g.clearRect(0, 0, W, H); g.textAlign = 'center'; g.textBaseline = 'middle';
    let size = (H / lines.length) * 0.86; const setFont = () => { g.font = font.replace(/\d+px/, Math.max(4, Math.floor(size)) + 'px'); };
    // the real inked width: slanted or heavy fonts draw past their advance width, and an outline adds half its width on
    // each side. Measuring only the advance cuts the last letter off at the edge of the texture
    const inked = () => Math.max(...lines.map((l) => { const m = g.measureText(l); return 2 * Math.max(m.actualBoundingBoxLeft || 0, m.actualBoundingBoxRight || 0, m.width / 2); })) + (stroke ? size * 0.14 : 0);
    setFont(); const widest = inked();
    if (widest > W * 0.96) { size *= (W * 0.96) / widest; setFont(); }                  // shrink to the width, same in both directions
    if (stroke) size = Math.min(size, (H / lines.length) / 1.2);                         // room for the outline above and below
    setFont();
    const lh = H / lines.length;
    lines.forEach((l, i) => { const y = lh * (i + 0.5) + size * 0.04;
      if (stroke) { g.lineJoin = 'round'; g.strokeStyle = stroke; g.lineWidth = size * 0.14; g.strokeText(l, W / 2, y); }
      g.fillStyle = color; g.fillText(l, W / 2, y); });
    if (worn > 0) { let r = hash(lines.join('|')) || 1; const R = () => ((r = (Math.imul(r ^ (r >>> 15), 2246822507) + 0x9e3779b9) >>> 0) / 4294967296);
      g.globalCompositeOperation = 'destination-out';
      for (let i = 0; i < worn * 900; i++) { const x = R() * W, y = R() * H, e = (0.004 + R() * R() * 0.03) * H; g.beginPath(); g.ellipse(x, y, e * (1 + R() * 3), e, R() * 3.14, 0, 6.2832); g.fill(); }
      g.globalCompositeOperation = 'source-over'; }
  });
  const a = THREE.MathUtils.degToRad(rotDeg), p = ap(rz(a), V(face[0], face[1] - lift, face[2])).add(V(...pos));
  const mat = lit ? new THREE.MeshLambertMaterial({ map: tex, transparent: true, alphaTest: 0.25 }) : new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.25, fog: false });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(tw, th), mat);
  m.position.set(p.x, p.z, -p.y); m.rotation.y = a; S.add(m);
  return m;
}

// Raised 3D lettering: real letters standing out of a wall or a fascia (shop names, a hotel sign, neon, a monument).
// Same placement as textOnFace (pos, rotDeg, face, w, h = the FACE it sits on); the letters are fitted inside the margins.
// style : one of the solid styles (road, shop, block, stencil, western, classic, carved, script)
// depth : how far the letters stand out (m);  glow : 0 = painted letters lit by the scene, > 0 = self-lit (neon, lit signs)
export function text3D(S, text, { pos = [0, 0, 0], rotDeg = 0, face = [0, 0, 0], w, h, margin = [0.06, 0.14], color = '#e8dcc0', style = 'shop', depth = 0.06, glow = 0, side = null } = {}) {
  const st = styleOf(style), f3 = FONT3D[st.family];
  if (!f3) throw new Error(`text3D: style "${style}" has no 3D letters; use one of ${Object.keys(TEXT_STYLES).filter((k) => TEXT_STYLES[k].solid).join(', ')}`);
  const lines = Array.isArray(text) ? text : [text], tw = w * (1 - 2 * margin[0]), th = h * (1 - 2 * margin[1]), lh = th / lines.length;
  const geos = lines.map((l) => { const g = new THREE.ExtrudeGeometry(f3.generateShapes(l, 1), { depth: 1, bevelEnabled: false, curveSegments: 4 }); g.computeBoundingBox(); return g; });
  const k = Math.min(...geos.map((g) => Math.min(tw / (g.boundingBox.max.x - g.boundingBox.min.x), (lh * 0.84) / (g.boundingBox.max.y - g.boundingBox.min.y))));   // one size for every line
  const col = new THREE.Color(color), front = glow > 0 ? new THREE.MeshBasicMaterial({ color: col.clone().multiplyScalar(1 + glow), fog: false }) : new THREE.MeshLambertMaterial({ color: col, flatShading: true });
  const sideMat = glow > 0 ? new THREE.MeshBasicMaterial({ color: col.clone().multiplyScalar(0.55), fog: false }) : new THREE.MeshLambertMaterial({ color: side ? new THREE.Color(side) : col.clone().multiplyScalar(0.6), flatShading: true });
  const a = THREE.MathUtils.degToRad(rotDeg), p = ap(rz(a), V(face[0], face[1], face[2])).add(V(...pos)), grp = new THREE.Group();
  geos.forEach((g, i) => { const b = g.boundingBox; g.translate(-(b.min.x + b.max.x) / 2, -(b.min.y + b.max.y) / 2, 0); g.scale(k, k, depth);
    const m = new THREE.Mesh(g, [front, sideMat]); m.position.y = th / 2 - lh * (i + 0.5); m.castShadow = glow <= 0; if (glow > 0) m.layers.enable(2); grp.add(m); });
  grp.position.set(p.x, p.z, -p.y); grp.rotation.y = a; S.add(grp);
  return grp;
}
