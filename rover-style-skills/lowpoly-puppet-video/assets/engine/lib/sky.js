// Night-sky pieces for the backdrop pass (opening kit).
// starField: moved here from a camp set (unchanged look: small four-point stars that twinkle with t).
// Blender coordinates in, three.js out; the field is centred on the world origin, so keep the dome at the camera.
import { THREE, rng } from './core.js';
import { V } from './lowpoly.js';

export function starField(n = 420, radius = 1500, minEl = 0.12, { seed = 77, color = '#fff6e0', az = [-2.2, 2.2] } = {}) {
  const R = rng(seed), U = (a, b) => a + (b - a) * R(), pos = [], ph = [], br = [];
  for (let i = 0; i < n; i++) {
    const el = Math.asin(U(Math.sin(minEl), 0.97)), a = U(az[0], az[1]) + Math.PI / 2, d = V(Math.cos(el) * Math.cos(a), Math.cos(el) * Math.sin(a), Math.sin(el)), p = d.clone().multiplyScalar(radius);
    const s = radius * (R() < 0.85 ? 0.0016 : 0.0034) * U(0.7, 1.3), u = d.clone().cross(V(0, 0, 1)).normalize(), w = d.clone().cross(u).normalize(), k = R() < 0.9 ? 0.55 : 0.32, va = U(-0.5, 0.5);
    const q = [p.clone().addScaledVector(u, s * k), p.clone().addScaledVector(w, s), p.clone().addScaledVector(u, -s * k), p.clone().addScaledVector(w, -s)];
    for (const i3 of [0, 1, 2, 0, 2, 3]) { pos.push(q[i3].x, q[i3].z, -q[i3].y); ph.push(va); br.push(0.75 + 0.8 * va); }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('ph', new THREE.Float32BufferAttribute(ph, 1)); g.setAttribute('br', new THREE.Float32BufferAttribute(br, 1));
  const m = new THREE.ShaderMaterial({ side: THREE.DoubleSide, depthWrite: false, uniforms: { t: { value: 0 }, c: { value: new THREE.Color(color) } },
    vertexShader: 'attribute float ph; attribute float br; varying float vB; uniform float t; void main(){ vB = br * (0.75 + 0.35 * sin(t * 2.3 + ph * 97.0)); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: 'uniform vec3 c; varying float vB; void main(){ gl_FragColor = vec4(c * vB, 1.0); }' });
  const me = new THREE.Mesh(g, m); me.renderOrder = -5; me.frustumCulled = false; return me;
}
