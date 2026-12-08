// (round 8, fork A) set dressing for the cliff, the graves and the desert, in the kit's low-poly language. Blender
// coordinates (x right, y away from the camera, z up); every builder returns [mb, mats] for World.add, one flat tone a face.
//   shovel        a spade stuck in the ground (origin where the blade enters; lean / pitch in degrees)
//   freshMound    a new grave of dark turned earth with clods and a first dusting of snow
//   headboard     an old wooden grave board, weathered, with snow on its top
//   snowLog       a fallen log lying in the snow, snow along its top
//   cowSkull      a bleached steer skull lying on the sand, horns out
//   deadBush      a dry desert shrub of bare twigs
//   telegraph     a line of telegraph poles with cross-arms and glass insulators; the sagging wires come back separately
//   ravens        perched black birds (on a cross, a post): keyed head turns and one wing ruffle, nothing periodic
import { THREE } from './core.js';
import { V, MB, M, World } from './lowpoly.js';
import { snowStrip, snowify } from './snowprops.js';
import { T3 } from './fxkit.js';

const rotX = (deg) => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(1, 0, 0, 0, c, -s, 0, s, c); };
const rotY = (deg) => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(c, 0, s, 0, 1, 0, -s, 0, c); };

export function shovel(seed, { lean = 12, pitch = -8, wood = '#8a6440', iron = '#4b4d55' } = {}) {
  const b = new MB(seed), L = rotY(lean).multiply(rotX(pitch)), P = (x, y, z) => V(x, y, z).applyMatrix3(L);
  // blade: a shallow pointed spade, its lower third in the ground
  const bw = 0.11, bt = 0.012, z0 = -0.12, z1 = 0.2;
  const front = [P(-bw, -bt, z1), P(bw, -bt, z1), P(bw * 0.92, -bt, z0 + 0.06), P(0, -bt, z0 - 0.02), P(-bw * 0.92, -bt, z0 + 0.06)];
  const back = front.map((p) => p.clone().add(V(0, 2 * bt, 0).applyMatrix3(L)));
  b.poly(front, 1, 0.2); b.poly(back.slice().reverse(), 1, -0.2);
  for (let i = 0; i < front.length; i++) { const j = (i + 1) % front.length; b.poly([front[j], front[i], back[i], back[j]], 1, 0); }
  b.cyl(P(0, 0, z1 - 0.02), P(0, 0, z1 + 0.1), 0.03, 0.022, { seg: 6, mi: 1, smooth: false });   // socket
  b.cyl(P(0, 0, z1 + 0.08), P(0, 0, z1 + 0.86), 0.021, 0.019, { seg: 6, mi: 0, smooth: false });   // handle
  // D-grip
  b.cyl(P(-0.06, 0, z1 + 0.86), P(-0.07, 0, z1 + 1.0), 0.013, 0.013, { seg: 5, mi: 0, smooth: false });
  b.cyl(P(0.06, 0, z1 + 0.86), P(0.07, 0, z1 + 1.0), 0.013, 0.013, { seg: 5, mi: 0, smooth: false });
  b.cyl(P(-0.085, 0, z1 + 1.0), P(0.085, 0, z1 + 1.0), 0.018, 0.018, { seg: 6, mi: 0, smooth: false });
  b.box(P(0, 0, z1 + 0.86), [0.15, 0.03, 0.03], { M: L, mi: 0 });
  return [b, [M(wood, { var: 0.08 }), M(iron, { var: 0.05 })]];
}

export function freshMound(seed, { w = 0.86, d = 1.7, ht = 0.24, earth = '#5e4535', dark = '#4a372c', dust = '#c4cbdd' } = {}) {
  // a long low ridge of turned earth: a stretched lathe dome with a flattened crest, a few small clods
  const b = new MB(seed), Md = new THREE.Matrix3().set(w / 2, 0, 0, 0, d / 2, 0, 0, 0, ht);
  b.lathe([[1.0, -0.2], [0.98, 0.2], [0.86, 0.58], [0.62, 0.86], [0.3, 0.98], [0, 1.0]], { seg: 12, M: Md, mi: 0, smooth: false, cap_bot: true });
  for (let i = 0; i < 7; i++) {   // clods on the surface
    const a = b.u(0, 6.28), rr = b.u(0.2, 0.8), x = Math.cos(a) * rr * w * 0.45, y = Math.sin(a) * rr * d * 0.45, z = ht * Math.sqrt(Math.max(0, 1 - rr * rr)) * 0.95;
    b.ico(V(x, y, z), b.u(0.035, 0.06), { scale: [1, 0.9, 0.6], jit: 0.2, mi: 1 });
  }
  snowify(b, 2, 0.9, { seed, jit: 0.12 });
  return [b, [M(earth, { var: 0.08 }), M(dark, { var: 0.08 }), M(dust, { var: 0.04 })]];
}

export function headboard(seed, { w = 0.38, h = 0.62, lean = 0, wood = '#7d7063', snow = '#e6ecf5' } = {}) {
  const b = new MB(seed), L = rotY(lean), P = (x, y, z) => V(x, y, z).applyMatrix3(L), t = 0.05;
  const shape = [[-w / 2, -0.2], [w / 2, -0.2], [w / 2, h - 0.08], [w * 0.3, h - 0.01], [0, h + 0.02], [-w * 0.3, h - 0.01], [-w / 2, h - 0.08]];
  const fr = shape.map(([x, z]) => P(x, -t / 2, z)), bk = shape.map(([x, z]) => P(x, t / 2, z));
  b.poly(fr, 0, 0.1); b.poly(bk.slice().reverse(), 0, -0.2);
  for (let i = 0; i < fr.length; i++) { const j = (i + 1) % fr.length; b.poly([fr[j], fr[i], bk[i], bk[j]], 1, 0); }
  b.box(P(0, 0, h + 0.02), [w * 0.7, t + 0.03, 0.04], { M: L, bevel: 0.015, mi: 2 });   // snow on the crown of the board
  return [b, [M(wood, { var: 0.08 }), M('#9a8a78', { var: 0.05 }), M(snow, { var: 0.02 })]];
}

export function snowLog(seed, { L = 2.2, r = 0.17, bark = '#5b4838', grain = '#a8865f' } = {}) {
  const b = new MB(seed), p0 = V(-L / 2, 0, r * 0.8), p1 = V(L / 2, 0, r * 0.75);
  b.cyl(p0, p1, r, r * 0.85, { seg: 7, mi: 0, smooth: false, cap: true, cap_mi: 1 });
  b.cyl(V(L * 0.12, 0, r * 1.4), V(L * 0.2, -0.1, r * 2.6), 0.04, 0.02, { seg: 5, mi: 0, smooth: false });   // a broken branch stub
  snowStrip(b, p0.clone().add(V(0.05, 0, 0)), p1.clone().add(V(-0.05, 0, 0)), r, 2, { k: 0.9, w: 1.6, h: 0.9 });
  return [b, [M(bark, { var: 0.1 }), M(grain, { var: 0.06 }), M('#e2e8f1', { var: 0.02 })]];
}

export function cowSkull(seed, { bone = '#ebe2cf', horn = '#cdbd9c', socket = '#3e2c26' } = {}) {
  const b = new MB(seed);
  b.ico(V(0, 0.02, 0.08), 0.11, { scale: [1, 0.85, 0.7], jit: 0.08, mi: 0, flat_bottom: -0.6 });
  b.cyl(V(0, -0.04, 0.07), V(0, -0.3, 0.045), 0.07, 0.042, { seg: 6, mi: 0, smooth: false });   // snout toward the camera
  for (const s of [-1, 1]) {
    b.ico(V(s * 0.062, -0.07, 0.1), 0.026, { mi: 2 });   // eye sockets
    b.cyl(V(s * 0.08, 0.03, 0.12), V(s * 0.2, 0.06, 0.13), 0.03, 0.024, { seg: 5, mi: 1, smooth: false });
    b.cyl(V(s * 0.2, 0.06, 0.13), V(s * 0.3, 0.02, 0.21), 0.024, 0.014, { seg: 5, mi: 1, smooth: false });
    b.cyl(V(s * 0.3, 0.02, 0.21), V(s * 0.33, -0.04, 0.27), 0.014, 0.004, { seg: 5, mi: 1, smooth: false });
  }
  return [b, [M(bone, { var: 0.04 }), M(horn, { var: 0.05 }), M(socket, { var: 0.03 })]];
}

export function deadBush(seed, { h = 0.55, n = 7, wood = '#8a7258' } = {}) {
  const b = new MB(seed);
  for (let i = 0; i < n; i++) {
    const a = b.u(0, 6.28), out = b.u(0.15, 0.45) * h, top = V(Math.cos(a) * out, Math.sin(a) * out * 0.8, h * b.u(0.6, 1.05)), mid = top.clone().multiplyScalar(0.5).add(V(0, 0, h * 0.05));
    b.cyl(V(0, 0, -0.03), mid, 0.018, 0.012, { seg: 4, mi: 0, smooth: false });
    b.cyl(mid, top, 0.012, 0.004, { seg: 4, mi: 0, smooth: false });
    const a2 = a + b.u(-1, 1), tw = mid.clone().add(V(Math.cos(a2) * h * 0.25, Math.sin(a2) * h * 0.2, h * b.u(0.15, 0.35)));
    b.cyl(mid, tw, 0.008, 0.003, { seg: 3, mi: 1, smooth: false });
  }
  return [b, [M(wood, { var: 0.08 }), M('#a08a6c', { var: 0.06 })]];
}

// poles: [[x, y, groundZ], ...]; h: pole height above the ground. Returns { poles: [mb, mats], wires: [mb, mats] }.
export function telegraph(seed, poles, { h = 5.0, arm = 1.3, wood = '#5e4636', glass = '#7fa894', wire = '#2c2428' } = {}) {
  const b = new MB(seed), w = new MB(seed + 1), tops = [];
  poles.forEach(([x, y, z], i) => {
    const lx = b.u(-0.025, 0.025), ly = b.u(-0.02, 0.02), top = V(x + lx * h, y + ly * h, z + h);
    b.cyl(V(x, y, z - 0.4), top, 0.11, 0.085, { seg: 6, mi: 0, smooth: false, rot: b.u(0, 6) });
    const za = h - 0.35, ca = V(x + lx * za, y + ly * za, z + za);
    b.box(ca, [arm, 0.1, 0.1], { mi: 0, bevel: 0.01 });
    const ins = [-0.55, -0.22, 0.22, 0.55].map((dx) => { const p = ca.clone().add(V(dx, 0, 0.05)); b.cyl(p, p.clone().add(V(0, 0, 0.1)), 0.025, 0.02, { seg: 5, mi: 1, smooth: false }); return p.clone().add(V(0, 0, 0.1)); });
    tops.push(ins); void i;
  });
  for (let i = 0; i < tops.length - 1; i++) for (let k = 0; k < 4; k++) {
    const a = tops[i][k], c = tops[i + 1][k], pts = [];
    for (let s = 0; s <= 8; s++) { const u = s / 8, p = a.clone().lerp(c, u); p.z -= 0.55 * 4 * u * (1 - u); pts.push(p); }
    w.tube(pts, 0.011, { seg: 3, mi: 0 });
  }
  return { poles: [b, [M(wood, { var: 0.1 }), M(glass, { var: 0.05, emit: glass, ek: 0.1 })]], wires: [w, [M(wire, { var: 0.02 })]] };
}

// Ravens perched on things: list = [{ at: [x, y, z] (feet, Blender), face (deg, 0 = toward +x, 90 = away), s, turns: [[t, deg], ...]
// (head yaw keys, held), ruffle: t (one wing ruffle of six drawings) }]. Drawn on twos. Not registered for clipping (tiny,
// they sit on a prop's top). Returns { update(t) }.
function ravenParts(seed, s) {
  const body = new MB(seed), head = new MB(seed + 1), wing = (sd) => { const w = new MB(seed + 2 + (sd > 0 ? 0 : 1));
    w.poly([V(0.07 * s, 0, 0), V(-0.02 * s, sd * 0.2 * s, 0.01 * s), V(-0.2 * s, sd * 0.1 * s, -0.02 * s), V(-0.12 * s, 0, 0)], 0, 0); return w; };
  body.ico(V(0, 0, 0.09 * s), 0.075 * s, { scale: [1.5, 0.8, 0.85], jit: 0.05, mi: 0 });
  body.poly([V(-0.08 * s, -0.035 * s, 0.07 * s), V(-0.24 * s, -0.05 * s, 0.01 * s), V(-0.24 * s, 0.05 * s, 0.01 * s), V(-0.08 * s, 0.035 * s, 0.07 * s)], 0, -0.3);   // tail
  for (const sd of [-1, 1]) body.cyl(V(0.01 * s, sd * 0.025 * s, 0.035 * s), V(0.015 * s, sd * 0.025 * s, -0.005 * s), 0.008 * s, 0.006 * s, { seg: 3, mi: 2, smooth: false });
  head.ico(V(0, 0, 0), 0.045 * s, { scale: [1.1, 0.9, 0.95], jit: 0.04, mi: 0 });
  head.cyl(V(0.035 * s, 0, -0.005 * s), V(0.1 * s, 0, -0.015 * s), 0.016 * s, 0.002 * s, { seg: 4, mi: 1, smooth: false });   // beak
  return { body, head, wl: wing(1), wr: wing(-1) };
}
export function ravens(scene, list, { color = '#1f1d25', beak = '#2e2b30', legs = '#2a2626' } = {}) {
  const mats = [M(color, { var: 0.06 }), M(beak, { var: 0.03 }), M(legs, { var: 0.02 })], W = new World(5);
  const items = list.map((r, i) => {
    const s = r.s ?? 1.6, P = ravenParts(300 + i * 7, s), g = new THREE.Group(), gb = W.mesh(P.body, mats), gh = W.mesh(P.head, mats), gl = W.mesh(P.wl, mats), gr = W.mesh(P.wr, mats);
    gh.position.set(0.085 * s, 0.17 * s, 0); gl.position.set(0.02 * s, 0.12 * s, -0.04 * s); gr.position.set(0.02 * s, 0.12 * s, 0.04 * s);
    g.add(gb, gh, gl, gr); g.traverse((m) => { if (m.isMesh) m.castShadow = true; }); g.position.set(...T3(...r.at)); g.rotation.y = ((r.face ?? 180) * Math.PI) / 180; scene.add(g);
    return { r, gh, gl, gr };
  });
  return { update(t) {
    const n = Math.floor(t * 12 + 1e-6);
    for (const { r, gh, gl, gr } of items) {
      let yaw = 0; for (const [tk, d] of r.turns || []) if (n >= Math.floor(tk * 12 + 1e-6)) yaw = d;
      gh.rotation.y = (yaw * Math.PI) / 180;
      const a = r.ruffle != null ? n - Math.floor(r.ruffle * 12 + 1e-6) : -1, open = a >= 0 && a < 6 ? [0.5, 1.0, 0.8, 1.0, 0.5, 0.15][a] : 0;
      gl.rotation.x = -1.25 + 1.05 * open; gr.rotation.x = 1.25 - 1.05 * open;   // folded down along the body unless ruffling
      gh.position.y = 0.17 * (r.s ?? 1.6) * (1 + 0.04 * open);
    } } };
}
