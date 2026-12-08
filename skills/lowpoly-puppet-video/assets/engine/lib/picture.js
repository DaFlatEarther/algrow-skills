// A picture on a wall with the film's own characters in it: the rig draws them (head and shoulders), the drawing is
// rasterised once into a canvas texture on a ground colour, with a soft glaze and a vignette, and hung as a lit plane.
// Used for painted portraits and family photos, so that pictures show the same people as the film.
import { THREE, canvasTex } from './core.js';
import { T3 } from './fxkit.js';

// at = [x, y, z] centre of the picture surface (Blender coordinates, the plane faces the camera, -y); w, h in metres.
// figs: [{ who, x: 0..1 (centre across the picture), k: size (1 = one head-and-shoulders portrait filling the height),
//          head: 0..1 (height of the head centre from the top), expr, turn, o }]
export async function puppetPicture(S, { at, w, h, figs, ground = ['#7a2a2e', '#2a0e12'], ppm = 700, glaze = 'rgba(150,100,40,0.12)', dark = 0.38 }) {
  const cw = Math.round(w * ppm), ch = Math.round(h * ppm), imgs = [];
  for (const f of figs) {
    const u = (ch / 4.1) * (f.k || 1), feet = (f.head ?? 0.58) * ch + 4.45 * u, size = { w: cw, h: Math.ceil(feet + u) };
    try {
      const svg = window.ROVER.puppets([{ who: f.who, x: cw * (f.x ?? 0.5), y: feet, u, o: Object.assign({ expr: f.expr || 'proud', gaze: [0, 0], turn: f.turn || 0, noBlink: true, noShadow: true }, f.o || {}) }], 0, size);
      const im = new Image(); im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); await im.decode(); imgs.push([im, size]);
    } catch (e) { console.warn('picture: could not draw ' + f.who, e); }
  }
  const tex = canvasTex(cw, ch, (g, W, H) => {
    const gr = g.createRadialGradient(W / 2, H * 0.42, H * 0.08, W / 2, H * 0.5, H * 0.85); gr.addColorStop(0, ground[0]); gr.addColorStop(1, ground[1]);
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
    for (const [im, size] of imgs) g.drawImage(im, 0, 0, size.w, size.h);
    g.fillStyle = glaze; g.fillRect(0, 0, W, H);
    const v = g.createRadialGradient(W / 2, H * 0.45, H * 0.3, W / 2, H * 0.5, H * 0.95); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(0,0,0,${dark})`);
    g.fillStyle = v; g.fillRect(0, 0, W, H);
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshLambertMaterial({ map: tex }));
  mesh.position.set(...T3(at[0], at[1], at[2])); mesh.receiveShadow = true; S.add(mesh);
  return mesh;
}
