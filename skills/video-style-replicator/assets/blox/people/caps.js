// caps.js - what sits on a head: peaked caps, knitted cap, glasses. K = skull (head.js). Belongs to head.js.
import * as THREE from 'three';
const V = (x, y, z) => new THREE.Vector3(x, y, z), cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, k) => a + (b - a) * k, sm = (a, b, x) => { x = cl((x - a) / (b - a)); return x * x * (3 - 2 * x); };
// rings of points [ring][around] -> a closed smooth surface (uv in metres). hard = rings where the edge stays sharp
export function loft(rings, m, { close = true, flip = false } = {}) {
  const A = rings[0].length, P = [], U = [], I = []; let v = 0; rings.forEach((r, i) => { if (i) v += r[0].distanceTo(rings[i - 1][0]); let u = 0; for (let j = 0; j <= (close ? A : A - 1); j++) { const p = r[j % A]; if (j) u += p.distanceTo(r[j - 1]); P.push(p.x, p.y, p.z); U.push(u, v); } }); const W = close ? A + 1 : A;
  for (let i = 0; i < rings.length - 1; i++) for (let j = 0; j < W - 1; j++) { const a = i * W + j, b = a + 1, c = a + W, d = c + 1; flip ? I.push(a, c, b, b, c, d) : I.push(a, b, c, b, d, c); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(I); g.computeVertexNormals(); if (close) { const n = g.attributes.normal; for (let i = 0; i < rings.length; i++) { const a = i * W, b = a + W - 1, x = n.getX(a) + n.getX(b), y = n.getY(a) + n.getY(b), z = n.getZ(a) + n.getZ(b), l = Math.hypot(x, y, z) || 1; n.setXYZ(a, x / l, y / l, z / l); n.setXYZ(b, x / l, y / l, z / l); } }
  const q = new THREE.Mesh(g, m); q.userData.move = true; return q;
}
const tube = (G, pts, r, m, o) => { const q = G.tube(pts.map(p => p.toArray ? p.toArray() : p), r, m, o); q.userData.move = true; return q; };
const keep = q => { q.userData.move = true; return q; };

/* a peaked cap: band, wide crown that rises in front, a visor of patent leather, a cord with two buttons.
   P: { cloth, band, piping, metal, y (lower edge), flare, rise, tilt, badge: true = a plain shield } */
export function peaked(G, K, P) {
  const g = new THREE.Group(), S = K.S, N = P.low ? 48 : 96, y0 = P.y ?? .226, bh = P.bh ?? .042, fl = P.flare ?? .050, rise = P.rise ?? .030, hgt = P.h ?? .072, cloth = G.fig(P.cloth || '#23252b', { rough: .82, sheen: .45, sheenColor: '#6b7484', tex: 'fabric_wool', tint: 'grey', size: .22, bump: .55, texK: .7 }), bandM = G.fig(P.band || '#121317', { rough: .7, sheen: .5, sheenColor: '#4d5260', tex: 'fabric_canvas', tint: 'grey', size: .12, bump: .5 }), metal = G.fig(P.metal || '#d9ab4e', { metal: 1, rough: .26 }), leather = G.fig('#0d0d10', { rough: .42, spec: .6, clear: .42, clearRough: .20 }), pipe = G.fig(P.piping || '#0d0e12', { rough: .55 });
  const R = (a, off) => { const n = mix(S.n, 2.1, sm(.012, .05, off)), sq = Math.pow(Math.pow(Math.abs(Math.sin(a)), n) + Math.pow(Math.abs(Math.cos(a)), n), -1 / n), r = (S.R + off) * sq * (1 + S.jaw * (1 - y0 / S.h)); return V(Math.sin(a) * r * S.w, 0, Math.cos(a) * r * S.d); }, ring = (off, y, front = 0, back = 0) => Array.from({ length: N }, (_, i) => { const a = i / N * Math.PI * 2, p = R(a, off), f = Math.cos(a); p.y = y + front * Math.max(0, f) * Math.abs(f) + back * Math.max(0, -f); return p; });
  // the band stands on the head with a small step under the crown
  g.add(loft([ring(.001, y0 + .004), ring(.0075, y0), ring(.0095, y0 + .004), ring(.0098, y0 + bh * .5), ring(.0092, y0 + bh - .003), ring(.004, y0 + bh)], bandM));
  const y1 = y0 + bh - .004, crown = [ring(.004, y1), ring(.0105, y1 + .001)]; for (let i = 1; i <= 7; i++) { const u = i / 7; crown.push(ring(.0105 + fl * Math.pow(u, .85), y1 + hgt * .72 * u, rise * u, -.012 * u)); }
  const top = y1 + hgt * .72; crown.push(ring(.0105 + fl + .0045, top + .006, rise, -.012)); for (let i = 1; i <= 8; i++) { const u = i / 8, a = u * Math.PI / 2, off = fl + .015; crown.push(ring(mix(off, -S.R + .0005, Math.pow(u, 1.15)), top + .010 + hgt * .27 * Math.sin(a) * (1 - .35 * u * u) - .010 * sm(.35, 1, u), rise * (1 - u * .8), -.012 * (1 - u))); } g.add(loft(crown, cloth));
  // piping on the widest line
  g.add(tube(G, ring(.0105 + fl + .0048, top + .0035, rise, -.012), .0034, pipe, { seg: 160, around: 8, closed: true }), tube(G, ring(.0112, y0 + bh - .002), .0022, pipe, { seg: 140, around: 8, closed: true }));
  // the visor: a crescent that falls forwards, thick rounded edge
  { const A = 40, wide = 62 * Math.PI / 180, L = P.visor ?? .068, W = 14, up = [], dn = []; for (let i = 0; i <= W; i++) { const u = i / W, a = [], b = []; for (let j = 0; j <= A; j++) { const t = (j / A * 2 - 1) * wide, k = Math.sqrt(Math.max(0, 1 - Math.pow(j / A * 2 - 1, 2) * .985)), p = R(t, .0075), q = R(t * .93, 0), n = V(q.x, 0, q.z).normalize(), out = L * k * u, y = y0 + .010 - out * .50 - out * out * 2.2 - .006 * (1 - k); p.addScaledVector(n, out); p.y = y; const e = .0030 * Math.sqrt(Math.max(0, 1 - Math.pow(Math.max(0, u - .86) / .14, 2))); a.push(p.clone().setY(y + e)); b.push(p.clone().setY(y - e)); } up.push(a); dn.push(b); } g.add(loft([...up, ...dn.reverse()], leather, { close: false, flip: true })); }
  // cord and buttons
  const cord = i => { const a = (i * 2 - 1) * 66 * Math.PI / 180, p = R(a, .0125); p.y = y0 + .015 - .003 * Math.cos(a * 1.3); return p; }; for (const o of [-.0032, .0032]) g.add(tube(G, Array.from({ length: 25 }, (_, i) => { const p = cord(i / 24); p.y += o; return p; }), .0031, metal, { seg: 90, around: 8 }));
  for (const s of [-1, 1]) { const p = R(s * 66 * Math.PI / 180, .011), b = keep(G.mesh(new THREE.SphereGeometry(.0085, 20, 12), metal, [p.x, y0 + .016, p.z])); b.scale.set(1, 1, .6); b.lookAt(p.x * 3, y0 + .016, p.z * 3); g.add(b); }
  // the badge: a shield on the front of the crown
  if (P.badge) { const b = new THREE.Group(), w = P.bw ?? .026, sh = new THREE.Shape(); sh.moveTo(0, -w * 1.25); sh.bezierCurveTo(w * .75, -w * .85, w * 1.02, -w * .3, w * .95, w * .55); sh.quadraticCurveTo(w * .55, w * .58, w * .42, w * .92); sh.quadraticCurveTo(w * .18, w * .78, 0, w * 1.12); sh.quadraticCurveTo(-w * .18, w * .78, -w * .42, w * .92); sh.quadraticCurveTo(-w * .55, w * .58, -w * .95, w * .55); sh.bezierCurveTo(-w * 1.02, -w * .3, -w * .75, -w * .85, 0, -w * 1.25);
    const geo = new THREE.ExtrudeGeometry(sh, { depth: .003, bevelEnabled: true, bevelThickness: .0022, bevelSize: .0022, bevelSegments: 4, curveSegments: 14 }); b.add(keep(G.mesh(geo, metal)));
    const th = Math.atan2(fl, hgt * .72 + rise); b.position.set(0, y1 + (hgt * .72 + rise) * .54, R(0, .0105 + fl * Math.pow(.54, .85)).z + .0055); b.rotation.x = th * .62; g.add(b); }
  g.rotation.x = P.tilt ?? -.03; g.position.y = P.lift ?? 0; if (P.roll) g.rotation.z = P.roll; return g;
}

// a knitted cap: real ribs, a rolled edge, a soft top that leans back
export function knitted(G, K, P = {}) {
  const g = new THREE.Group(), S = K.S, RB = P.ribs ?? 46, N = RB * (P.low ? 4 : 8), y0 = P.y ?? .206, c = P.color || '#7c3038', m = G.fig(c, { rough: .95, sheen: .7, sheenColor: P.sheen || '#d08a86', sheenRough: .6, frag: '{ vec2 q = vec2(atan(O3.x, O3.z)*' + (RB / 6.2831853).toFixed(4) + ', O3.y*165.); float v = abs(fract(q.x*2.) - .5)*2.; float st = fract(q.y + v*.45); base *= .72 + .36*smoothstep(0., .35, st)*smoothstep(1., .7, st) + .10*vno(O3*900.); base *= .88 + .22*vno(O3*22.); }' });
  const rib = (a, k) => .0034 * k * (Math.pow(Math.abs(Math.sin(a * RB / 2)), .7) - .5), ring = (off, y, k, dx = 0, dz = 0, rs = 1) => Array.from({ length: N }, (_, i) => { const a = i / N * Math.PI * 2, e = S.n, sq = Math.pow(Math.pow(Math.abs(Math.sin(a)), e) + Math.pow(Math.abs(Math.cos(a)), e), -1 / e) * (1 + S.jaw * (1 - y0 / S.h)), r = Math.max(.0004, ((S.R + off) * rs + rib(a, k * Math.min(1, rs * 1.6))) * sq); return V(Math.sin(a) * r * S.w + dx, y + .010 * Math.max(0, -Math.cos(a)) * -1 * k, Math.cos(a) * r * S.d + dz); });
  // body
  const body = []; for (let i = 0; i <= 26; i++) { const u = i / 26, y = mix(y0 + .02, S.h + (P.h ?? .062), Math.sin(u * Math.PI / 2 * .98)), rs = Math.pow(Math.max(0, 1 - Math.pow(Math.max(0, (u - .18) / .82), 2.7)), .55), q = sm(.35, 1, u); body.push(ring(.012, y, 1, .012 * q, -.030 * q, rs + .0004)); } g.add(loft(body, m));
  // the rolled edge
  const cuff = [], h = P.cuff ?? .054; for (let i = 0; i <= 22; i++) { const u = i / 22, a = u * Math.PI, bulge = Math.pow(Math.sin(a), .45); cuff.push(ring(.004 + .0165 * bulge, y0 + h * (1 - Math.cos(a)) / 2, 1.25 * bulge)); } g.add(loft(cuff, m)); g.rotation.x = P.tilt ?? -.05; return g;
}

// round glasses: wire rims, lenses, bridge, arms that hug the head
export function glasses(G, K, P = {}) {
  const g = new THREE.Group(), E = K.P.eye || {}, ex = P.x ?? (E.x ?? .052) + .001, ey = P.y ?? (E.y ?? .148) - .002, r = P.r ?? .0405, m = G.fig(P.color || '#b98a46', { metal: 1, rough: .24 }), lens = G.mat('#dfeaf0', { alpha: .10, rough: .03, spec: 1, clear: 1 }), T = [];
  const at = (u, y, off) => K.face(u, y, off); const plane = s => { const c = at(s * ex, ey, .021), n = V(Math.sin(s * .20), .05, Math.cos(s * .20)).normalize(), x = V(0, 1, 0).cross(n).normalize(), y = n.clone().cross(x); return { c, n, x, y }; };
  for (const s of [-1, 1]) { const f = plane(s), ring = Array.from({ length: 40 }, (_, i) => { const a = i / 40 * Math.PI * 2; return f.c.clone().addScaledVector(f.x, Math.cos(a) * r).addScaledVector(f.y, Math.sin(a) * r * .97); }); g.add(tube(G, ring, .0026, m, { seg: 120, around: 10, closed: true })); const L = keep(G.mesh(new THREE.CircleGeometry(r, 40), lens)); L.position.copy(f.c); L.lookAt(f.c.clone().add(f.n)); L.userData.noShadow = true; g.add(L);
    const p0 = f.c.clone().addScaledVector(f.x, s * r).addScaledVector(f.y, .006), arm = [p0, p0.clone().addScaledVector(f.x, s * .008).addScaledVector(f.n, -.004)]; for (const d of [62, 74, 88, 100, 112]) arm.push(K.at(s * d * Math.PI / 180, K.sOf(ey + .008 - (d > 95 ? (d - 95) * .0012 : 0)), .0085)); g.add(tube(G, arm, .0022, m, { seg: 60 })); T.push(f); }
  const a = T[0], b = T[1], pa = a.c.clone().addScaledVector(a.x, r).addScaledVector(a.y, .005), pb = b.c.clone().addScaledVector(b.x, -r).addScaledVector(b.y, .005), md = pa.clone().add(pb).multiplyScalar(.5).add(V(0, .007, .004)); g.add(tube(G, [pa, md, pb], .0026, m, { seg: 24 })); return g;
}
