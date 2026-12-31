// engine.js - offline accumulation renderer on three.js.
// Every output frame = N sub-renders with a jittered camera (anti-aliasing + real lens blur), jittered lamps (soft shadows),
// one sky direction each (true ambient occlusion from the sky) and a jittered time (motion blur). Deterministic: a pure function of t.
import * as THREE from 'three';
export { THREE };
export const W = 1920, H = 1080;
export const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, k) => a + (b - a) * k;
export const ease = k => { k = clamp(k); return k * k * k * (k * (k * 6 - 15) + 10); };      // smootherstep: no kick at either end
export const seg = (t, a, d) => clamp((t - a) / d);
export const es = (t, a, d) => ease(seg(t, a, d));

const samples = {};
function sampleSet(N) {
  if (samples[N]) return samples[N];
  const S = [];
  for (let i = 0; i < N; i++) {
    const p = (i * 0.61803398875) % 1, r = Math.sqrt((i + .5) / N), a = i * 2.39996323;
    const u = halton(i + 1, 2), v = (i + .5) / N, z = .06 + .94 * u, s = Math.sqrt(1 - z * z), ph = v * Math.PI * 2;
    S.push({ jx: halton(i + 1, 2) - .5, jy: halton(i + 1, 3) - .5, lx: r * Math.cos(a), ly: r * Math.sin(a),
      dome: [s * Math.cos(ph), z, s * Math.sin(ph)], k1: halton(i + 1, 5) * 2 - 1, k2: halton(i + 1, 7) * 2 - 1, k3: halton(i + 1, 11) * 2 - 1, tj: p });
  }
  return samples[N] = S;
}

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const quadScene = new THREE.Scene(), quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); quad.frustumCulled = false; quadScene.add(quad);
const pass = (fs, uniforms, extra = {}) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms, depthTest: false, depthWrite: false, toneMapped: false, ...extra });

export class Engine {
  constructor(canvas, { stencil = false } = {}) {   // stencil: needed by filled cuts (explainer/inside.js)
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1); r.setSize(W, H, false); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap;
    r.toneMapping = THREE.NoToneMapping; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.info.autoReset = false;
    const f = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
    this.rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, depthBuffer: true, stencilBuffer: stencil, depthTexture: stencil ? new THREE.DepthTexture(W, H, THREE.UnsignedInt248Type, undefined, undefined, undefined, undefined, undefined, undefined, THREE.DepthStencilFormat) : new THREE.DepthTexture(W, H, THREE.FloatType) });
    this.acc = new THREE.WebGLRenderTarget(W, H, { ...f, type: THREE.FloatType });
    this.clean = new THREE.WebGLRenderTarget(W, H, f);
    this.pyr = []; for (let i = 0, w = W >> 1, h = H >> 1; i < 7; i++, w >>= 1, h >>= 1) this.pyr.push([new THREE.WebGLRenderTarget(w, h, f), new THREE.WebGLRenderTarget(w, h, f)]);
    this.mAdd = pass(`varying vec2 vUv; uniform sampler2D a, d; uniform float w, n, f;
      void main(){ vec3 c = clamp(texture2D(a, vUv).rgb, 0., 14.); if(!(c.r+c.g+c.b >= 0.)) c = vec3(0.);
        float z = texture2D(d, vUv).x * 2. - 1.; float lin = 2.*n*f / (f + n - z*(f - n)); gl_FragColor = vec4(c, min(lin, 400.)) * w; }`,
      { a: { value: null }, d: { value: null }, w: { value: 1 }, n: { value: .1 }, f: { value: 100 } },
      { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor, blendEquation: THREE.AddEquation });
    this.mClean = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; uniform float k, focus;   // hides the ghost copies of a strong lens blur
      float coc(float d){ return min(k * abs(d - focus) / max(d, .05), 46.); }
      void main(){ vec4 c = texture2D(a, vUv); float r = coc(c.a) * .34; vec3 s = c.rgb; float w = 1.;
        for(int i = 1; i <= 20; i++){ float q = sqrt(float(i)/20.) * r, g = float(i)*2.39996; vec4 t = texture2D(a, vUv + vec2(cos(g), sin(g)) * q * px);
          float ok = smoothstep(q - 1., q + 1., coc(t.a)*.4 + .5); s += t.rgb * ok; w += ok; } gl_FragColor = vec4(s / w, c.a); }`,
      { a: { value: null }, px: { value: new THREE.Vector2(1 / W, 1 / H) }, k: { value: 0 }, focus: { value: 5 } });
    this.mDown = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; uniform float th;
      vec3 g(vec2 o){ vec3 c = min(texture2D(a, vUv + o*px).rgb, 10.); if(th > 0.){ float m = max(c.r, max(c.g, c.b)); c *= smoothstep(th*.5, th*1.6, m); } return c; }
      void main(){ vec3 s = g(vec2(0.))*4.; s += g(vec2(-1.,-1.)) + g(vec2(1.,-1.)) + g(vec2(-1.,1.)) + g(vec2(1.,1.));
        s += (g(vec2(-2.,0.)) + g(vec2(2.,0.)) + g(vec2(0.,-2.)) + g(vec2(0.,2.))); gl_FragColor = vec4(s/12., 1.); }`, { a: { value: null }, px: { value: new THREE.Vector2() }, th: { value: 0 } });
    this.mUp = pass(`varying vec2 vUv; uniform sampler2D a, b; uniform vec2 px; uniform float k;
      vec3 g(vec2 o){ return texture2D(a, vUv + o*px).rgb; }
      void main(){ vec3 s = g(vec2(0.))*4. + (g(vec2(-1.,0.))+g(vec2(1.,0.))+g(vec2(0.,-1.))+g(vec2(0.,1.)))*2. + g(vec2(-1.,-1.))+g(vec2(1.,-1.))+g(vec2(-1.,1.))+g(vec2(1.,1.));
        gl_FragColor = vec4(texture2D(b, vUv).rgb + s/16.*k, 1.); }`, { a: { value: null }, b: { value: null }, px: { value: new THREE.Vector2() }, k: { value: 1 } });
    this.mOut = pass(`varying vec2 vUv; uniform sampler2D a, b; uniform float expo, bloom, vig, ca, grain, fr, fade, sat; uniform vec3 lift;
      float h(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
      float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h(i), h(i+vec2(1.,0.)), f.x), mix(h(i+vec2(0.,1.)), h(i+vec2(1.,1.)), f.x), f.y); }
      vec3 tm(vec3 c){ c *= expo; float l = dot(c, vec3(.2126,.7152,.0722)); vec3 p = 1. - exp(-c*1.12); vec3 q = c * ((1. - exp(-l*1.12)) / max(l, 1e-4)); c = mix(p, clamp(q, 0., 1.), .22);
        c = c*c*(3.-2.*c)*.34 + c*.66; return c; }
      vec3 srgb(vec3 c){ return mix(c*12.92, 1.055*pow(max(c, 0.), vec3(1./2.4)) - .055, step(.0031308, c)); }
      void main(){ vec2 d = vUv - .5; float r2 = dot(d*vec2(1.,.8), d*vec2(1.,.8)); vec2 o = d * r2 * ca;
        vec3 c = vec3(texture2D(a, vUv - o).r, texture2D(a, vUv).g, texture2D(a, vUv + o).b);
        c += vec3(texture2D(b, vUv - o).r, texture2D(b, vUv).g, texture2D(b, vUv + o).b) * bloom;
        c *= mix(1., smoothstep(.62, .06, r2), vig); c = tm(c); float l = dot(c, vec3(.3,.6,.1)); c = mix(vec3(l), c, sat); c += lift * (1. - l) * (1. - l);
        c = srgb(c * fade);
        vec2 p = vUv * vec2(${W}., ${H}.); float s = floor(fr); float g = (h(p + s*17.3) - .5) + (vn(p*.55 + s*9.1) - .5) * .9; float paper = (vn(p*.42) + vn(p*.21 + 40.)*.7 - .85);
        float m = .35 + 1.1 * sqrt(clamp(l, 0., 1.)) * (1. - .45*l); c += (g * grain + paper * grain * .55) * m * fade; gl_FragColor = vec4(c + (h(p*1.7 + 3.) - .5)/255., 1.); }`,
      { a: { value: null }, b: { value: null }, expo: { value: 1 }, bloom: { value: .1 }, vig: { value: .85 }, ca: { value: .02 }, grain: { value: .055 }, fr: { value: 0 }, fade: { value: 1 }, sat: { value: 1 }, lift: { value: new THREE.Vector3(.0022, .0032, .0068) } });
    this.jit = new THREE.Vector3(); this.up = new THREE.Vector3(); this.right = new THREE.Vector3(); this.back = new THREE.Vector3();
  }
  blit(mat, target, clear = true) { quad.material = mat; const r = this.r; r.setRenderTarget(target); const ac = r.autoClear; r.autoClear = clear; r.render(quadScene, quadCam); r.autoClear = ac; }
  // views: [{ world, set(t) -> { cam, focus, ap, expo, ... }, w }]; the sub-samples are shared between them (a true cross-dissolve)
  frame(views, t, { N = 32, fps = 30, shutter = .45, fade = 1 } = {}) {
    const r = this.r; r.setClearColor(0x000000, 1); r.setRenderTarget(this.acc); r.setClearColor(0, 0); r.clear(); let G = {};
    const tot = views.reduce((s, v) => s + v.w, 0) || 1;
    views.forEach(v => {
      const n = Math.max(8, Math.round(N * v.w / tot)), S = sampleSet(n);
      for (let i = 0; i < n; i++) {
        this.sub = i; const s = S[i], g = v.set(t + (s.tj - .5) * shutter / fps), cam = g.cam, L = v.world.lights; G[v.w] = g; G.last = g.weight === undefined ? g : g;
        cam.updateMatrixWorld(true); cam.matrixWorld.extractBasis(this.right, this.up, this.back);
        const ap = g.ap || 0, dx = s.lx * ap, dy = s.ly * ap;
        cam.position.addScaledVector(this.right, dx).addScaledVector(this.up, dy); cam.updateProjectionMatrix();
        const P = cam.projectionMatrix.elements; P[8] += -P[0] * dx / g.focus + s.jx * 2 / W; P[9] += -P[5] * dy / g.focus + s.jy * 2 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); cam.updateMatrixWorld(true);
        L.sample(s, g);
        r.setRenderTarget(this.rt); r.setClearColor(v.world.scene.background || 0x000000, 1); r.clear(); r.render(v.world.scene, cam);
        const u = this.mAdd.uniforms; u.a.value = this.rt.texture; u.d.value = this.rt.depthTexture; u.w.value = v.w / tot / n; u.n.value = cam.near; u.f.value = cam.far; this.blit(this.mAdd, this.acc, false);
        cam.position.addScaledVector(this.right, -dx).addScaledVector(this.up, -dy);
      }
    });
    const g = views.length ? views.reduce((a, b) => b.w > a.w ? b : a).set(t) : { cam: null };
    if (!views.length) return;
    const c = this.mClean.uniforms; c.a.value = this.acc.texture; c.focus.value = g.focus; c.k.value = (g.ap || 0) / g.focus * (W / 2) / Math.tan(g.cam.fov * Math.PI / 360) / g.cam.aspect; this.blit(this.mClean, this.clean);
    let src = this.clean; this.pyr.forEach((p, i) => { const u = this.mDown.uniforms; u.a.value = src.texture; u.px.value.set(1 / src.width, 1 / src.height); u.th.value = i ? 0 : (g.bth ?? .9); this.blit(this.mDown, p[0]); src = p[0]; });
    for (let i = this.pyr.length - 2; i >= 0; i--) { const u = this.mUp.uniforms, a = i === this.pyr.length - 2 ? this.pyr[i + 1][0] : this.pyr[i + 1][1]; u.a.value = a.texture; u.b.value = this.pyr[i][0].texture; u.px.value.set(1 / a.width, 1 / a.height); u.k.value = .92; this.blit(this.mUp, this.pyr[i][1]); }
    const u = this.mOut.uniforms; u.a.value = this.clean.texture; u.b.value = this.pyr[0][1].texture; u.fr.value = Math.round(t * fps) % 997; u.fade.value = fade; u.expo.value = g.expo ?? 1; u.bloom.value = g.bloom ?? .1; u.vig.value = g.vig ?? .85; u.sat.value = g.sat ?? 1;
    this.blit(this.mOut, null);
  }
}

// the lights of one world: a sky dome (one direction per sample), a moon, lamps (area lights), and small glows without shadow
export class Lights {
  constructor(scene, { sky = [.55, .66, 1], skyI = .5, fill = .1, moon = null, lamps = [], glows = 0, map = 2048, lampMap = 1024 } = {}) {
    this.skyI = skyI; this.dome = new THREE.DirectionalLight(new THREE.Color(...sky), skyI); this.dome.castShadow = true; this.dome.shadow.mapSize.set(map, map); this.dome.shadow.bias = -.0006; this.dome.shadow.normalBias = .035; scene.add(this.dome, this.dome.target);
    this.fill = new THREE.HemisphereLight(new THREE.Color(...sky), new THREE.Color(.42, .44, .55), fill); scene.add(this.fill);
    if (moon) { const m = this.moon = new THREE.DirectionalLight(new THREE.Color(...moon.color), moon.i); m.castShadow = true; m.shadow.mapSize.set(map, map); m.shadow.bias = -.0005; m.shadow.normalBias = .03; m.userData = { dir: new THREE.Vector3(...moon.dir).normalize(), r: moon.r ?? .03 }; scene.add(m, m.target); }
    this.lamps = lamps.map(o => { const l = new THREE.SpotLight(new THREE.Color(...(o.color || [1, 1, 1])), o.i, o.dist ?? 0, o.angle ?? 1.1, o.pen ?? .7, 2); l.position.set(...o.pos); l.target.position.set(...(o.at || [o.pos[0], 0, o.pos[2]])); l.castShadow = o.shadow !== false; l.shadow.mapSize.set(o.map || lampMap, o.map || lampMap); l.shadow.bias = -.0008; l.shadow.normalBias = .025; l.shadow.camera.near = o.near ?? .15; l.shadow.camera.far = o.far ?? 40; l.userData = { p: new THREE.Vector3(...o.pos), r: o.r ?? .12, i: o.i }; scene.add(l, l.target); return l; });
    this.glows = Array.from({ length: glows }, () => { const p = new THREE.PointLight(0xff2a1c, 0, 5, 2); scene.add(p); return p; });
  }
  sample(s, g) {
    const b = g.bounds || { c: [0, 1, 0], r: 14 }, R = b.r, set = (l, d) => { l.target.position.set(...b.c); l.position.set(b.c[0] + d.x * R * 2, b.c[1] + d.y * R * 2, b.c[2] + d.z * R * 2); const c = l.shadow.camera; if (c.right !== R) { c.left = -R; c.right = R; c.top = R; c.bottom = -R; c.near = .1; c.far = R * 4.2; c.updateProjectionMatrix(); } };
    const q = this._v || (this._v = new THREE.Vector3()); set(this.dome, q.set(...s.dome));
    if (this.moon) { const m = this.moon.userData; q.copy(m.dir); q.x += s.k1 * m.r; q.y += s.k2 * m.r; q.z += s.k3 * m.r; set(this.moon, q.normalize()); }
    this.lamps.forEach(l => { const u = l.userData; l.position.set(u.p.x + s.k1 * u.r, u.p.y + s.k2 * u.r, u.p.z + s.k3 * u.r); });
  }
}

export function camera(fov = 30, near = .1, far = 260) { const c = new THREE.PerspectiveCamera(fov, W / H, near, far); return c; }
// smooth path through keys [{t, p:[x,y,z], l:[x,y,z], fov, focus, ap}] - Catmull-Rom on time, eased once over the whole shot, so there is no stop at a key
export function rail(keys) {
  const n = keys.length, get = (i, k, j) => { const v = keys[clamp(i, 0, n - 1)][k]; return j === undefined ? v : v[j]; };
  const cr = (i, u, k, j) => { const t0 = keys[i].t, t1 = keys[i + 1].t, d = t1 - t0, a = get(i, k, j), b = get(i + 1, k, j);
    const ma = i > 0 ? (b - get(i - 1, k, j)) / (t1 - keys[i - 1].t) * d : (b - a) * (keys[i].hold ? 0 : 1), mb = i + 2 < n ? (get(i + 2, k, j) - a) / (keys[i + 2].t - t0) * d : (b - a) * (keys[i + 1].hold ? 0 : 1);
    const u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * ma + (-2 * u3 + 3 * u2) * b + (u3 - u2) * mb; };
  return t => { let i = 0; while (i < n - 2 && t > keys[i + 1].t) i++; const u = n < 2 ? 0 : clamp((t - keys[i].t) / (keys[i + 1].t - keys[i].t)); const f = (k, j) => n < 2 ? get(0, k, j) : cr(i, u, k, j);
    return { p: [0, 1, 2].map(j => f('p', j)), l: [0, 1, 2].map(j => f('l', j)), fov: f('fov'), focus: keys[0].focus === undefined ? null : f('focus'), ap: keys[0].ap === undefined ? 0 : f('ap') }; };
}
export function aim(cam, k, roll = 0) { cam.position.set(...k.p); cam.up.set(Math.sin(roll), Math.cos(roll), 0); cam.lookAt(...k.l); cam.fov = k.fov; const f = k.focus ?? Math.hypot(k.p[0] - k.l[0], k.p[1] - k.l[1], k.p[2] - k.l[2]); return { cam, focus: f, ap: k.ap || 0 }; }
