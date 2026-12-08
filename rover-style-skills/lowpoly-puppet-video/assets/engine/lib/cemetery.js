// Grave props for the kit (new in the opening kit): wooden grave cross with snow on its top and arm, the snow mound of
// the grave behind it, and a low-poly cowboy hat (to hang on a cross, or for any prop use).
// Blender coordinates (x right, y away from the camera, z up), returned as [mb, mats] for World.add, one flat tone per face.
import { THREE } from './core.js';
import { V, MB, M } from './lowpoly.js';

const rotY = (deg) => { const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a); return new THREE.Matrix3().set(c, 0, s, 0, 1, 0, -s, 0, c); };

// Cross standing at the origin, the arm facing the camera (-y). h: height above the ground; sunk 0.25 m into it.
// cap: snow pillow on the post top (leave it off when a hat hangs there). Material slots: 0 wood, 1 end grain, 2 snow.
export function graveCross(seed, { h = 1.2, arm = 0.62, post = [0.11, 0.09], bar = [0.085, 0.08], armAt = 0.68, wood = '#6a4a30', snow = '#eef3fa', cap = true, lean = 0 } = {}) {
  const b = new MB(seed), L = lean ? rotY(lean) : null, P = (x, y, z) => { const v = V(x, y, z); return L ? v.applyMatrix3(L) : v; };
  const zb = h * armAt;
  b.box(P(0, 0, (h - 0.25) / 2), [post[0], post[1], h + 0.25], { M: L, bevel: 0.008, mi: 0 });
  b.box(P(0, -(post[1] / 2 + bar[1] / 2 - 0.012), zb), [arm, bar[1], bar[0]], { M: L, bevel: 0.008, mi: 0, va: 0.3 });
  // snow: a soft pillow along the arm top and on the post top
  b.box(P(0, -(post[1] / 2 + bar[1] / 2 - 0.012), zb + bar[0] / 2 + 0.014), [arm + 0.02, bar[1] + 0.025, 0.036], { M: L, bevel: 0.014, mi: 2 });
  if (cap) b.box(P(0, 0, h + 0.018), [post[0] + 0.022, post[1] + 0.025, 0.044], { M: L, bevel: 0.016, mi: 2 });
  return [b, [M(wood, { var: 0.09 }), M('#8a6a4c', { var: 0.05 }), M(snow, { var: 0.02 })]];
}
// Snow mound of a grave: a low faceted hump, w across, d deep, ht high; centred at the origin (sits on the ground).
export function graveMound(seed, { w = 0.62, d = 1.25, ht = 0.17, snow = '#e2e9f3' } = {}) {
  // a soft faceted dome (lathe), not a rock: three rings, ten sides
  const b = new MB(seed), Md = new THREE.Matrix3().set(w / 2, 0, 0, 0, d / 2, 0, 0, 0, ht);
  b.lathe([[1.0, -0.25], [0.97, 0.3], [0.78, 0.68], [0.44, 0.93], [0, 1.0]], { seg: 10, M: Md, mi: 0, smooth: false, cap_bot: true });
  return [b, [M(snow, { var: 0.025 })]];
}
// (minute 2) a Union kepi (the father's cap hung on his grave cross): a short crown that slants forward to a flat top,
// a band, a dark leather visor toward -y and a brass button; rim centre at the origin. tilt (deg) rolls it in the
// picture plane. Slots: 0 crown, 1 band, 2 visor, 3 brass.
export function kepi(seed, { crown = '#2f4f8a', band = '#1d2f55', visor = '#17181f', brass = '#d6a957', tilt = 0, s = 1 } = {}) {
  const b = new MB(seed), R = tilt ? rotY(tilt) : new THREE.Matrix3(), oval = new THREE.Matrix3().set(1, 0, 0, 0, 1.12, 0, 0, 0, 1);
  const shear = new THREE.Matrix3().set(1, 0, 0, 0, 1, -0.3, 0, 0, 1), Mc = R.clone().multiply(shear).multiply(oval);   // the crown leans forward (toward -y) as it rises
  b.lathe([[0.104 * s, 0], [0.106 * s, 0.03 * s], [0.098 * s, 0.1 * s], [0.088 * s, 0.13 * s], [0, 0.13 * s]], { seg: 12, M: Mc, mi: 0, smooth: false, cap_bot: true });
  b.lathe([[0.108 * s, 0.002 * s], [0.109 * s, 0.034 * s]], { seg: 12, M: R.clone().multiply(oval), mi: 1, smooth: false, cap_bot: false, cap_top: false });
  const vp = []; for (let i = 0; i <= 8; i++) { const a = Math.PI * (1 + i / 8); vp.push(V(Math.cos(a) * 0.105 * s, Math.sin(a) * 0.118 * s - (Math.sin(Math.PI * i / 8)) * 0.055 * s, 0.006 * s - Math.sin(Math.PI * i / 8) * 0.02 * s).applyMatrix3(R)); }
  b.poly(vp, 2, 0); b.poly(vp.slice().reverse().map((p) => p.clone().add(V(0, 0, -0.008 * s))), 2, 0);
  b.box(V(0, -0.118 * s, 0.02 * s).applyMatrix3(R), [0.028 * s, 0.01 * s, 0.028 * s], { M: R, mi: 3, bevel: 0.004 * s });
  return [b, [M(crown, { var: 0.05 }), M(band, { var: 0.04 }), M(visor, { var: 0.04 }), M(brass, { var: 0.03 })]];
}
// Cowboy hat, brim centre at the origin; tilt (deg) rolls it in the picture plane (about y). Slots: 0 crown, 1 brim, 2 band.
export function cowboyHat(seed, { crown = '#4a3628', brim = '#5a4332', band = '#b79460', tilt = 0, s = 1, snow = null } = {}) {
  const b = new MB(seed), Mr = tilt ? rotY(tilt) : null, oval = new THREE.Matrix3().set(1, 0, 0, 0, 0.88, 0, 0, 0, 1), Mo = Mr ? Mr.clone().multiply(oval) : oval;
  b.lathe([[0, -0.006 * s], [0.2 * s, -0.012 * s], [0.245 * s, 0.006 * s], [0.25 * s, 0.022 * s], [0.232 * s, 0.018 * s], [0.12 * s, 0.006 * s], [0, 0.006 * s]], { seg: 16, M: Mo, mi: 1, smooth: false, cap_bot: false, cap_top: false });
  b.lathe([[0.108 * s, 0], [0.112 * s, 0.07 * s], [0.1 * s, 0.118 * s], [0.07 * s, 0.138 * s], [0.03 * s, 0.128 * s], [0, 0.12 * s]], { seg: 12, M: Mo, mi: 0, smooth: false, cap_top: false });
  b.lathe([[0.1135 * s, 0.006 * s], [0.115 * s, 0.034 * s]], { seg: 12, M: Mo, mi: 2, smooth: false, cap_bot: false, cap_top: false });
  const mats = [M(crown, { var: 0.06 }), M(brim, { var: 0.06 }), M(band, { var: 0.04 })];
  if (snow) {   // a pillow of snow filling the pinched crown (its lower rim stays inside the crown wall)
    b.lathe([[0.088 * s, 0.11 * s], [0.084 * s, 0.137 * s], [0.058 * s, 0.153 * s], [0, 0.158 * s]], { seg: 10, M: Mo, mi: 3, smooth: false, cap_bot: false });
    mats.push(M(snow, { var: 0.03 }));
  }
  return [b, mats];
}
