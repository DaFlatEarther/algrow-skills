// (round 8, group E) Props and effects for the tent, the saloon and the woods, in the kit's faceted MB language (Blender
// coordinates: x right, y away from the camera, z up; front toward -y; standing on z = 0). Each prop returns [mb, mats]
// for World.add / put(); the effects add plain three.js meshes to the fx scene.
//   clothTable  a round table under a cloth that falls to the floor: a seated figure behind it (cast sit.noLap) has no
//               legs drawn, and the cloth hides where the torso card ends, from any eye height
//   fieldDesk   a closed-front writing desk (an army field desk: drawers, brass pulls), for the same reason
//   candleInto  a candle in a brass stick, the flame on the glow layer; returns the flame point
//   lightShafts slanted sun shafts through the trees (additive gradient planes in the fx scene, breathing slowly)
import { THREE, canvasTex } from './core.js';
import { V, MB, M, EM } from './lowpoly.js';

// a round table top on a cloth that hangs to 3 cm above the floor in a few soft folds, with a hem band. The cloth flares a
// little toward the floor; 14 facets read as folds in the flat-shaded style.
export function clothTable(seed, r = 0.7, h = 0.55, { cloth = '#e0d6c0', shade = null, trim = '#8a2d2a', wood = '#5a3522', seg = 16 } = {}) {
  const b = new MB(seed), sh = shade || cloth;
  b.cyl(V(0, 0, h - 0.035), V(0, 0, h), r + 0.02, r + 0.02, { seg: 20, mi: 0, smooth: false });                                // the cloth over the top (the clipping proxy)
  // the skirt in folds: alternate facets a tone darker, the hem scalloped (fold crests out, troughs in)
  const ring = (rr, z, k) => Array.from({ length: seg }, (_, i) => { const a = (2 * Math.PI * i) / seg + 0.1, q = rr + (i % 2 ? -k : k); return V(Math.cos(a) * q, Math.sin(a) * q, z); });
  const A = ring(r + 0.022, h - 0.035, 0.0), Bm = ring(r + 0.05, h * 0.5, 0.012), C = ring(r + 0.075, 0.03, 0.022);
  for (let i = 0; i < seg; i++) { const j = (i + 1) % seg, mi = i % 2 ? 3 : 0;
    b.poly([A[i], A[j], Bm[j], Bm[i]], mi, 0); b.poly([Bm[i], Bm[j], C[j], C[i]], mi, 0); }
  const D = ring(r + 0.08, 0.1, 0.022);
  for (let i = 0; i < seg; i++) { const j = (i + 1) % seg; b.poly([D[i], D[j], C[j].clone().add(V(0, 0, -0.004)), C[i].clone().add(V(0, 0, -0.004))], 1, 0); }   // the hem band
  b.lathe([[r + 0.026, h - 0.07], [r + 0.03, h - 0.045]], { seg: 20, mi: 1, smooth: false, cap_top: false, cap_bot: false });   // a band at the top edge
  return [b, [M(cloth, { var: 0.03 }), M(trim, { var: 0.04 }), M(wood, { var: 0.05 }), M(sh, { var: 0.03 })]];
}

// a long table under a cloth that falls to the floor on all four sides, in folds (w along x, d along y, top at h)
export function clothTableRect(seed, w = 2.4, d = 0.8, h = 0.6, { cloth = '#e0d6c0', shade = null, trim = '#8a2d2a', fold = 0.16 } = {}) {
  const b = new MB(seed), sh = shade || cloth, o = 0.03;
  b.box(V(0, 0, h - 0.018), [w + 2 * o, d + 2 * o, 0.036], { mi: 0, bevel: 0.01 });                                              // the top
  // the four sides in vertical folds: alternate strips stand 1.2 cm proud and take the shade
  const side = (len, at, axis) => { const n = Math.max(3, Math.round(len / fold)), ws = Array.from({ length: n }, () => b.u(0.6, 1.4)), sum = ws.reduce((a, c) => a + c, 0);
    let s0 = -len / 2;
    for (let i = 0; i < n; i++) { const fw = (ws[i] / sum) * len, s = s0 + fw / 2, out = i % 2 ? 0 : 0.012, mi = i % 2 ? 3 : 0; s0 += fw;
      const c = axis === 'x' ? V(s, at.y + Math.sign(at.y) * out, (h - 0.03) / 2 + 0.02) : V(at.x + Math.sign(at.x) * out, s, (h - 0.03) / 2 + 0.02);
      b.box(c, axis === 'x' ? [fw + 0.002, 0.014, h - 0.07] : [0.014, fw + 0.002, h - 0.07], { mi });
      const hc = c.clone(); hc.z = 0.06; b.box(hc.add(axis === 'x' ? V(0, Math.sign(at.y) * 0.004, 0) : V(Math.sign(at.x) * 0.004, 0, 0)), axis === 'x' ? [fw + 0.002, 0.016, 0.06] : [0.016, fw + 0.002, 0.06], { mi: 1 }); } };
  side(w + 2 * o, V(0, -(d / 2 + o), 0), 'x'); side(w + 2 * o, V(0, d / 2 + o, 0), 'x');
  side(d + 2 * o, V(-(w / 2 + o), 0, 0), 'y'); side(d + 2 * o, V(w / 2 + o, 0, 0), 'y');
  b.box(V(0, -(d / 2 + o + 0.008), h - 0.05), [w + 2 * o + 0.02, 0.012, 0.03], { mi: 1 });                                       // the trim under the front edge
  return [b, [M(cloth, { var: 0.03 }), M(trim, { var: 0.04 }), M('#5a3522', { var: 0.05 }), M(sh, { var: 0.03 })]];
}

// a writing desk with a closed front: a top with a lip, two pedestals of drawers, a recessed kneehole panel between them,
// brass pulls; w x d x h in metres
export function fieldDesk(seed, { w = 1.5, d = 0.62, h = 0.5, wood = '#6e4a30', dark = '#4e321f', brass = '#c99a45' } = {}) {
  const b = new MB(seed), fy = -d / 2;
  b.box(V(0, 0, h - 0.02), [w + 0.06, d + 0.05, 0.04], { mi: 0, bevel: 0.012 });                                              // the top
  b.box(V(0, 0, (h - 0.04) / 2), [w, d, h - 0.04], { mi: 1 });                                                                 // the carcass
  b.box(V(0, fy - 0.004, 0.025), [w + 0.02, 0.02, 0.05], { mi: 1, bevel: 0.006 });                                            // plinth
  const pw = w * 0.3, rows = 3, top = h - 0.07, bot = 0.07, rh = (top - bot) / rows;
  for (const sx of [-1, 1]) { const cx = sx * (w / 2 - pw / 2 - 0.03);
    for (let i = 0; i < rows; i++) { const z = bot + rh * (i + 0.5);
      b.box(V(cx, fy - 0.008, z), [pw - 0.03, 0.016, rh - 0.025], { mi: 0, bevel: 0.006 });                                     // drawer front
      b.box(V(cx, fy - 0.02, z + rh * 0.12), [0.09, 0.016, 0.022], { mi: 2, bevel: 0.004 }); } }                                // pull
  b.box(V(0, fy - 0.006, (top + bot) / 2 + rh * 0.5), [w - 2 * pw - 0.08, 0.012, top - bot - rh], { mi: 0, bevel: 0.006 });      // the middle panel
  b.box(V(0, fy - 0.008, top - rh * 0.5), [w - 2 * pw - 0.08, 0.016, rh - 0.03], { mi: 0, bevel: 0.006 });                      // the middle drawer
  b.box(V(0, fy - 0.02, top - rh * 0.4), [0.12, 0.016, 0.022], { mi: 2, bevel: 0.004 });
  return [b, [M(wood, { var: 0.06 }), M(dark, { var: 0.05 }), M(brass, { var: 0.03 })]];
}

// the saloon's front bar at the cartoon's scale (lib/interior.js barCounter's design with every part measured from H, so
// a 0.72 m counter meets a standing figure's belly as the reference style's counters do): body, top with an overhang, a
// kick rail, raised panels between pilasters, the brass foot rail on posts
export function barCounterE(seed, L = 3.5, D = 0.62, H = 0.72) {
  const b = new MB(seed), fy = -D / 2 + 0.03;
  b.box(V(0, 0, H / 2 - 0.03), [L - 0.04, D - 0.06, H - 0.06], { mi: 0 });
  b.box(V(0, -0.015, H - 0.03), [L + 0.1, D + 0.09, 0.06], { bevel: 0.02, mi: 2 });
  b.box(V(0, fy - 0.03, 0.06), [L - 0.02, 0.06, 0.12], { bevel: 0.01, mi: 2 });
  b.box(V(0, fy - 0.025, H - 0.1), [L - 0.02, 0.05, 0.07], { bevel: 0.01, mi: 1 });
  const n = Math.max(2, Math.round(L / 0.58)), pw = L / n, p0 = 0.17, p1 = H - 0.16;
  for (let i = 0; i < n; i++) { const x = -L / 2 + pw * (i + 0.5); b.box(V(x, fy - 0.02, (p0 + p1) / 2), [pw - 0.17, 0.04, p1 - p0], { bevel: 0.015, mi: 1 }); }
  for (let i = 0; i <= n; i++) b.box(V(-L / 2 + pw * i, fy - 0.025, (0.12 + H - 0.06) / 2), [0.08, 0.05, H - 0.18], { bevel: 0.01, mi: 0 });
  const ry_ = fy - 0.18;
  b.cyl(V(-L / 2 + 0.05, ry_, 0.13), V(L / 2 - 0.05, ry_, 0.13), 0.024, null, { seg: 8, mi: 3, smooth: false });
  for (let x = -L / 2 + 0.35; x < L / 2; x += 1.1) b.box(V(x, (ry_ + fy) / 2, 0.13), [0.035, fy - ry_, 0.035], { mi: 3 });
  return [b, [M('#6a2e22', { var: 0.06 }), M('#5a261c', { var: 0.07 }), M('#3c1c14', { var: 0.05 }), M('#c99a45', { var: 0.05 })]];
}

// a window in a back wall (wall plane y = 0, front toward -y; local x along the wall, z up from the sill): casing, sill,
// four panes in muntins. The opening behind it is the set's (a texture card a little behind the wall).
export function windowFrame(seed, w = 0.8, h = 0.95, { wood = '#4a2a1d', sill = '#5a3424' } = {}) {
  const b = new MB(seed), t = 0.06;
  for (const sx of [-1, 1]) b.box(V(sx * (w / 2 + 0.04), -0.025, h / 2), [0.08, 0.05, h + 0.08], { mi: 0, bevel: 0.01 });
  b.box(V(0, -0.025, h + 0.06), [w + 0.24, 0.05, 0.1], { mi: 0, bevel: 0.01 });
  b.box(V(0, -0.05, -0.025), [w + 0.22, 0.1, 0.05], { mi: 1, bevel: 0.012 });
  b.box(V(0, -0.02, h / 2), [0.035, 0.03, h], { mi: 0 }); b.box(V(0, -0.02, h / 2), [w, 0.03, 0.035], { mi: 0 });
  b.box(V(0, -0.02, h - t / 2 + 0.01), [w, 0.03, t * 0.5], { mi: 0 });
  return [b, [M(wood, { var: 0.05 }), M(sill, { var: 0.05 })]];
}

// a candle in a brass stick standing at p (its foot); mis = [brass, wax, flame]; returns the flame's centre (Blender)
export function candleInto(b, p, { mis = [0, 1, 2], h = 0.16 } = {}) {
  b.lathe([[0.05, 0], [0.05, 0.012], [0.018, 0.03], [0.014, 0.07], [0.03, 0.08], [0.03, 0.09]], { seg: 10, loc: p, mi: mis[0], smooth: false });
  b.cyl(p.clone().add(V(0, 0, 0.09)), p.clone().add(V(0, 0, 0.09 + h)), 0.017, 0.016, { seg: 8, mi: mis[1], smooth: false });
  const f = p.clone().add(V(0, 0, 0.09 + h + 0.035));
  b.lathe([[0.0, -0.035], [0.012, -0.022], [0.011, 0.0], [0.0, 0.03]], { seg: 6, loc: f, mi: mis[2], smooth: false });
  return f;
}
export const candleMats = (brass = '#c99a45') => [M(brass, { var: 0.03 }), M('#efe4cc', { var: 0.02 }), EM('#ffd27a', 1.6, { gk: 1.4 })];

// slanted shafts of sun through the canopy: each { x, y, z0, z1, w, lean (deg, > 0 = the top to the left), a (alpha) }.
// Additive planes facing the camera's axis (Blender -y), the gradient strongest near the top and fading to nothing at the
// ground and at the sides; they breathe a little (a slow alpha drift, nothing periodic you could count).
export function lightShafts(fx, list, { color = '#fff1c8' } = {}) {
  const tex = canvasTex(64, 256, (g, w, h) => {
    const gx = g.createLinearGradient(0, 0, w, 0); gx.addColorStop(0, 'rgba(255,255,255,0)'); gx.addColorStop(0.35, 'rgba(255,255,255,1)'); gx.addColorStop(0.65, 'rgba(255,255,255,1)'); gx.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gx; g.fillRect(0, 0, w, h);
    g.globalCompositeOperation = 'destination-in'; const gy = g.createLinearGradient(0, 0, 0, h); gy.addColorStop(0, 'rgba(0,0,0,0)'); gy.addColorStop(0.15, 'rgba(0,0,0,0.9)'); gy.addColorStop(0.55, 'rgba(0,0,0,0.55)'); gy.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gy; g.fillRect(0, 0, w, h);
  });
  const items = list.map((s, i) => {
    const m = new THREE.MeshBasicMaterial({ map: tex, color: new THREE.Color(color), transparent: true, opacity: s.a ?? 0.12, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, side: THREE.DoubleSide });
    const H = s.z1 - s.z0, geo = new THREE.PlaneGeometry(s.w, H); const me = new THREE.Mesh(geo, m);
    me.position.set(s.x, (s.z0 + s.z1) / 2, -s.y); me.rotation.z = (s.lean ?? 25) * Math.PI / 180; me.renderOrder = 6; me.frustumCulled = false; fx.add(me);
    return { me, a: s.a ?? 0.12, ph: i * 2.3 };
  });
  return { update(t) { for (const it of items) it.me.material.opacity = it.a * (0.82 + 0.1 * Math.sin(t * 0.7 + it.ph) + 0.08 * Math.sin(t * 1.13 + it.ph * 1.7)); } };
}
