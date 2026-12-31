// chalk.js - a pen that draws white chalk in the air of the 3D scene: thousands of flat specks sit on strokes, come stroke by stroke, drop crumbs and fall to powder.
// A drawing = a list of strokes in cm, x right, y UP: { p:[[x,y],...], w (1 = the width of the pen), hide:[0..1 per point] (a line behind a body), pen (which hand), raw (no rounding) }
import * as THREE from 'three';
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), fr = x => x - Math.floor(x), hash = (a, b = 0) => fr(Math.sin(a * 127.1 + b * 311.7) * 43758.5453);
const rnd = seed => { let a = (seed * 2654435761) >>> 0 || 1; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const n1 = (x, s) => { const i = Math.floor(x), f = x - i, k = f * f * (3 - 2 * f); return (hash(i, s) * (1 - k) + hash(i + 1, s) * k) * 2 - 1; };

// points through which the pen goes -> n points at even steps on a soft curve (Catmull-Rom). raw: straight from point to point
export function curve(p, n = 0, { closed = false, raw = false } = {}) {
  const q = []; const m = p.length, g = i => closed ? p[(i + m) % m] : p[clamp(i, 0, m - 1)];
  if (raw || m < 3) p.forEach(v => q.push(v)), closed && q.push(p[0]);
  else { for (let i = 0; i < (closed ? m : m - 1); i++) { const [a, b, c, d] = [g(i - 1), g(i), g(i + 1), g(i + 2)]; for (let j = 0; j < 10; j++) { const t = j / 10, t2 = t * t, t3 = t2 * t; q.push([0, 1].map(k => .5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t3))); } } q.push(closed ? g(0) : g(m - 1)); }
  return even(q, n || Math.max(4, Math.ceil(len(q) / 1.2)));
}
export const len = q => { let L = 0; for (let i = 1; i < q.length; i++) L += Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]); return L; };
export function even(q, n) { const c = [0]; for (let i = 1; i < q.length; i++) c.push(c[i - 1] + Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1])); const L = c[c.length - 1] || 1e-6, r = []; let j = 1; for (let i = 0; i < n; i++) { const s = L * i / (n - 1); while (j < c.length - 1 && c[j] < s) j++; const k = (s - c[j - 1]) / Math.max(1e-6, c[j] - c[j - 1]); r.push([q[j - 1][0] + (q[j][0] - q[j - 1][0]) * k, q[j - 1][1] + (q[j][1] - q[j - 1][1]) * k]); } return r; }

// begin and length of every stroke: `pens` hands work at the same time, a short lift between two strokes
export function timing(S, t0, dur, pens = 2) {
  const at = [], load = Array(pens).fill(0), who = []; S.forEach((s, i) => { const L = Math.max(4, s.L), h = s.pen !== undefined ? s.pen % pens : load.indexOf(Math.min(...load)); who[i] = h; at[i] = [load[h], L]; load[h] += L + 5; });
  const k = dur / Math.max(...load, 1e-6); return at.map(([a, L]) => [t0 + a * k, L * k]);
}

const VS = `attribute vec4 aP; attribute float aS; uniform mat4 plane; uniform float cm; varying vec2 vQ; varying float vR; void main(){ float a = aP.w; vec2 q = mat2(cos(a), sin(a), -sin(a), cos(a)) * position.xy * vec2(1., .72); vQ = position.xy; vR = a; vec4 w = plane * vec4((aP.xy + q*aS)*cm, aP.z*cm, 1.); gl_Position = projectionMatrix * viewMatrix * w; }`;
const FS = `uniform vec3 col; varying vec2 vQ; varying float vR; void main(){ float a = atan(vQ.y, vQ.x); if(length(vQ) > .40 + .10*sin(a*3. + vR*7.)) discard; gl_FragColor = vec4(col, 1.); }`;

export class Chalk {
  // max = most specks. mesh goes into the scene once; every picture: draw(strokes, {...}) with new or the same strokes
  constructor(o = {}) {
    const max = this.max = o.max || 60000, g = this.geo = new THREE.InstancedBufferGeometry(), q = new THREE.PlaneGeometry(1, 1); g.index = q.index; g.setAttribute('position', q.attributes.position);
    this.P = new Float32Array(max * 4); this.S = new Float32Array(max); this.aP = new THREE.InstancedBufferAttribute(this.P, 4); this.aS = new THREE.InstancedBufferAttribute(this.S, 1); this.aP.setUsage(THREE.DynamicDrawUsage); this.aS.setUsage(THREE.DynamicDrawUsage); g.setAttribute('aP', this.aP); g.setAttribute('aS', this.aS); g.instanceCount = 0;
    this.mat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, uniforms: { plane: { value: new THREE.Matrix4() }, cm: { value: .01 }, col: { value: new THREE.Color(o.color || '#f7f8f2') } }, side: THREE.DoubleSide, toneMapped: false });
    this.mesh = new THREE.Mesh(g, this.mat); this.mesh.frustumCulled = false; this.mesh.userData = { noCast: true, chalk: true, move: true, raw: true }; this.mesh.castShadow = this.mesh.receiveShadow = false; this.sp = null; this.key = '';
  }
  // specks: which stroke, how far along it, how far across, how big
  seed(S, w, seed, fine) {
    const R = rnd(seed), a = []; S.forEach((s, i) => { const W = w * (s.w || 1), n = Math.min(9000, Math.ceil(s.L / W * 58 * fine)); for (let j = 0; j < n; j++) { const f = R(), u = (R() < .2 ? 1.25 : .92) * (R() * 2 - 1); const g = n1(f * s.L / W * .9, i + seed) + n1(f * s.L / W * 3.1, i + 40) * .6 + u * u * .9; if (g > 1.25 && R() < .8) continue; a.push(i, f, u, Math.abs(u) > .8 ? .16 + R() * .2 : .26 + R() * .26, R(), R(), R()); } });
    while (a.length / 7 > this.max * .93) a.splice(Math.floor(R() * a.length / 7) * 7, 7); this.sp = new Float32Array(a); this.n = a.length / 7;
  }
  // at: middle of the drawing's 0,0 in the scene; right, up: directions of the sheet; draw:[begin, seconds], fall:[begin, seconds] or null, floor: height (cm in the drawing) where powder stops
  draw(S, o) {
    const t = o.t, w = o.w || 1, key = o.key || 'a', first0 = this.key !== key; S = S.filter(Boolean); const first = first0 || this.nS !== S.length; this.nS = S.length;          // another number of strokes: count the specks again
    if (first) { S.forEach(s => s.L = Math.max(s.L0 || 0, len(s.p))); this.seed(S, w, o.seed || 3, o.fine || 1); this.tm = timing(S, 0, 1, o.pens || 2); this.key = key; this.Ls = S.map(s => s.L); }
    const M = this.mat.uniforms.plane.value, r = new THREE.Vector3(...(o.right || [1, 0, 0])).normalize(), up = new THREE.Vector3(...(o.up || [0, 1, 0])), z = r.clone().cross(up).normalize(); up.copy(z).cross(r); M.makeBasis(r, up, z).setPosition(...o.at); this.mat.uniforms.cm.value = (o.scale || 1) / 100;
    const [d0, dd] = o.draw || [-9, .01], F = o.fall, P = this.P, Z = this.S, q = this.sp, boil = Math.floor(t * (o.boil ?? 8)), amp = w * (o.wobble ?? .16); let k = 0, lo = 1e9, hi = -1e9; S.forEach(s => { for (const v of s.p) { if (v[1] < lo) lo = v[1]; if (v[1] > hi) hi = v[1]; } }); const H = Math.max(1, hi - lo);
    const off = this.off || (this.off = [0, 0, 0]);
    for (let j = 0; j < this.n; j++) {
      const c = j * 7, i = q[c], f = q[c + 1], s = S[i]; if (!s || s.off) continue; const on = d0 + (this.tm[i][0] + f * this.tm[i][1]) * dd, a = t - on; if (a < 0) continue;
      const p = s.p, m = p.length - 1, x = f * m, i0 = Math.min(m - 1, x | 0), g = x - i0, A = p[i0], B = p[i0 + 1]; if (s.hide && (g < .5 ? s.hide[i0] : s.hide[i0 + 1])) continue;
      let dx = B[0] - A[0], dy = B[1] - A[1], L = Math.hypot(dx, dy) || 1; const W = w * (s.w || 1) * (1 + .16 * n1(f * this.Ls[i] / 6, i + 7)) * (.62 + .38 * clamp(Math.min(f, 1 - f) * this.Ls[i] / w / 1.6)), b = n1(f * this.Ls[i] / 14 + boil * 3.7, i + 11) * amp, u = q[c + 2] * W * .5 + b;
      let X = A[0] + dx * g - dy / L * u, Y = A[1] + dy * g + dx / L * u, zz = 0, sz = q[c + 3] * w * (s.w || 1), r1 = q[c + 4], r2 = q[c + 5], r3 = q[c + 6], ro = r1 * 6.28;
      if (a < .09) { const e = 1 - a / .09; X += (r2 - .5) * w * 3 * e; Y += (r3 - .5) * w * 3 * e; }                                                          // the specks gather under the pen
      if (F) { const tf = F[0] + F[1] * (.5 * clamp((Y - lo) / H) * (F[2] ?? 1) + .3 * r1), d = t - tf; if (d > 0) { const life = F[1] * (.45 + .4 * r2); if (d > life) continue; const v = 1 - Math.exp(-d * 3); X += (r3 - .5) * 26 * v + Math.sin(d * 9 + r1 * 40) * 1.2 * d; Y -= 14 * d + 150 * d * d * (.5 + r2); zz += (r1 - .5) * 20 * v; ro += d * 8 * (r2 - .5); sz *= 1 - Math.pow(d / life, 2.4) * .9; if (o.floor !== undefined && Y < o.floor) Y = o.floor + r1 * .8; } }
      const e = k * 4; P[e] = X; P[e + 1] = Y; P[e + 2] = zz; P[e + 3] = ro; Z[k++] = sz;
    }
    // crumbs drop from the pen while it draws
    const nc = Math.min(900, this.max - k - 1); for (let j = 0; j < nc; j++) { const i = Math.floor(hash(j, 1) * S.length), s = S[i]; if (!s || s.off) continue; const f = hash(j, 2), a = t - (d0 + (this.tm[i][0] + f * this.tm[i][1]) * dd), life = .35 + .5 * hash(j, 3); if (a < 0 || a > life) continue; const m = s.p.length - 1, v = s.p[Math.round(f * m)]; if (s.hide && s.hide[Math.round(f * m)]) continue; const e = k * 4; P[e] = v[0] + (hash(j, 4) - .5) * w * 2 + (hash(j, 5) - .5) * 24 * a; P[e + 1] = v[1] + 8 * a * hash(j, 7) - 190 * a * a; P[e + 2] = (hash(j, 6) - .5) * 8 * a; P[e + 3] = j; Z[k++] = w * (.16 + .3 * hash(j, 8)) * (1 - a / life * .7); }
    this.geo.instanceCount = k; this.aP.needsUpdate = this.aS.needsUpdate = true; this.mesh.visible = k > 0; return this;
  }
}
