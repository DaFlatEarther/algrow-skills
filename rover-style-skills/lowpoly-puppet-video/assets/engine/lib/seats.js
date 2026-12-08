// (round 7b) Seats sized for the cartoon sitters. roverArt's figures have short legs (1.3 u from hip to sole, u = h / 5.6,
// the torso's lower edge 1.1 u up), so a real 0.42 m chair puts a sitter's hips ABOVE a standing neighbour's and nothing
// reads as sitting. These seats are built in the sitter's own units: the seat top is about a shin's height (0.6-0.8 u), so
// the shins hang straight down to boots flat on the floor and the hips sit 0.3-0.5 u lower than a standing figure's; the
// seat is wider than the cartoon torso (2.1 u) so its edge, and a chair's back posts, show on both sides of the body.
// Each returns [MB, materials, { seat, front, knee }]: seat = seat-top height (m), front = from the seat's middle line (where
// the sitter's card stands) to its front edge (m), knee = knee height (m; above the seat on a low log): the set lists these
// in world.seats so a cast entry only says sit: { on: name }.
// Same conventions as lib/lowpoly.js: Blender coordinates, front toward -y, standing on z = 0.
import { V, RAD, MB, M } from './lowpoly.js';

const U = (h) => h / 5.6;

// a wooden chair (optionally with arms) in the sets' faceted prop language, scaled to the sitter: seat as wide as the hips
// plus a margin, chunky posts, the backrest rising behind the head (its posts and finials show either side of it)
export function sitChair(seed, h = 1.6, { arms = false, wood = '#6a472d', dark = '#4e321f', width = 3.6, depth = 1.6, seatU = 0.76, backU = 3.9 } = {}) {
  const u = U(h), b = new MB(seed), sh = seatU * u, sw = width * u, sd = depth * u, top = sh + backU * u, P = 0.085, py = sd / 2 - P / 2;
  b.box(V(0, 0, sh - 0.035), [sw, sd, 0.07], { mi: 0, bevel: 0.016 });                                             // the seat
  b.box(V(0, -sd / 2 + 0.02, sh - 0.09), [sw - 0.06, 0.04, 0.06], { mi: 1, bevel: 0.01 });                         // its front apron
  for (const sx of [-1, 1]) {
    const x = sx * (sw / 2 - P / 2);
    b.box(V(x, -(sd / 2 - P / 2), (sh - 0.07) / 2), [P * 0.9, P * 0.9, sh - 0.07], { mi: 1, bevel: 0.012 });      // front leg
    b.box(V(x, py, top / 2), [P, P, top], { mi: 1, bevel: 0.014 });                                                 // back leg = back post
    b.ico(V(x, py, top + 0.045), 0.06, { mi: 0, scale: [1, 1, 0.8] });                                            // turned finial
    b.box(V(x, 0, 0.08), [0.045, sd - 0.08, 0.045], { mi: 1, bevel: 0.008 });                                     // side stretcher
    if (arms) { b.box(V(x + sx * 0.012, -0.03, sh + 1.0 * u), [0.12, sd + 0.06, 0.07], { mi: 0, bevel: 0.018 });   // armrest
      b.box(V(x, -(sd / 2 - P / 2), sh + 0.5 * u), [P * 0.85, P * 0.85, 1.0 * u], { mi: 1, bevel: 0.012 }); }       // its front post
  }
  b.box(V(0, py, top - 0.08), [sw + 0.05, 0.08, 0.16], { mi: 0, bevel: 0.02 });                                   // top rail
  b.box(V(0, py, sh + 1.35 * u), [sw - 0.1, 0.06, 0.1], { mi: 0, bevel: 0.014 });                                 // middle rail
  const s0 = sh + 1.35 * u + 0.05, s1 = top - 0.16;
  b.box(V(0, py + 0.005, (s0 + s1) / 2), [sw * 0.36, 0.04, s1 - s0], { mi: 1, bevel: 0.012 });                   // the back splat
  b.box(V(0, -(sd / 2 - P / 2), 0.13), [sw - 0.12, 0.04, 0.04], { mi: 1, bevel: 0.008 });                          // front stretcher (a rung)
  return [b, [M(wood, { var: 0.07 }), M(dark, { var: 0.07 })], { seat: sh, front: sd / 2, knee: sh }];
}

// a log lying across the picture as a bench (a camp seat): low, so the knees come up a little above the hips
export function sitLog(seed, h = 1.6, L = 1.7, { bark = '#5a4030', cut = '#b8925e', seatU = 0.6 } = {}) {
  const u = U(h), b = new MB(seed), sh = seatU * u, r = 0.85 * sh, zc = sh - r;
  b.cyl(V(-L / 2, 0, zc), V(L / 2, 0, zc), r, r * 0.95, { seg: 9, mi: 0 });
  for (const sx of [-1, 1]) b.cyl(V(sx * (L / 2 - 0.005), 0, zc), V(sx * (L / 2 + 0.012), 0, zc), r * 0.93, r * 0.9, { seg: 9, mi: 1 });   // the sawn ends
  b.cyl(V(-L * 0.32, 0.02, zc + r * 0.55), V(-L * 0.34, -0.1, zc + r + 0.08), 0.03, 0.016, { seg: 5, mi: 0 });   // a broken branch stub
  return [b, [M(bark, { var: 0.08 }), M(cut, { var: 0.05 })], { seat: sh, front: r * 0.85, knee: sh + 0.12 * u }];
}

// a packing crate as a seat
export function sitCrate(seed, h = 1.6, { wood = '#a4825a', slat = '#7d5f40', width = 2.7, depth = 1.6, seatU = 0.68 } = {}) {
  const u = U(h), b = new MB(seed), sh = seatU * u, w = width * u, d = depth * u;
  b.box(V(0, 0, sh / 2), [w, d, sh], { mi: 0, bevel: 0.01 });
  for (const sx of [-1, 1]) b.box(V(sx * (w / 2 - 0.025), -d / 2 - 0.006, sh / 2), [0.05, 0.014, sh - 0.012], { mi: 1 });   // corner battens
  for (const z of [0.035, sh - 0.035]) b.box(V(0, -d / 2 - 0.006, z), [w - 0.02, 0.014, 0.045], { mi: 1 });                 // top and bottom battens
  b.box(V(0, -d / 2 - 0.009, sh / 2), [w * 0.98, 0.012, 0.035], { mi: 1 });                                               // a middle slat
  return [b, [M(wood, { var: 0.06 }), M(slat, { var: 0.06 })], { seat: sh, front: d / 2, knee: sh }];
}
