// lens.js - the camera. One picture = N quick renders of the scene, each with a moved lens, sun, sky direction and pixel offset, added up:
// smooth edges, real lens blur, soft shadows and dark corners come out of the same sum. Then glow, grade, big 2D layers, cuts.
import * as THREE from 'three';
export const W = 1920, H = 1080;
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const SETS = {};
function samples(N) {
  if (SETS[N]) return SETS[N]; const S = [];
  for (let i = 0; i < N; i++) {
    const r = Math.sqrt((i + .5) / N), a = i * 2.39996323, sky = j => { const q = i * 3 + j, z = .10 + .90 * (q + .5) / N / 3, s = Math.sqrt(1 - z * z), ph = q * 2.39996323; return [s * Math.cos(ph), z, s * Math.sin(ph)]; };
    S.push({ jx: halton(i + 1, 2) - .5, jy: halton(i + 1, 3) - .5, lx: r * Math.cos(a), ly: r * Math.sin(a), dome: [sky(0), sky(1), sky(2)], k: [halton(i + 1, 5) * 2 - 1, halton(i + 1, 7) * 2 - 1, halton(i + 1, 11) * 2 - 1], tj: (i + .5) / N - .5 });
  }
  return SETS[N] = S;
}

// The tone curve. Straight up to .72 (a painted colour stays that colour), then a soft shoulder. Figures go through the inverse, so they arrive as drawn.
export const CURVE = `const float KN = .72;
  vec3 curve(vec3 c){ vec3 h = KN + (1.-KN)*(1.-exp(-(c-KN)/(1.-KN))); return mix(c, h, step(KN, c)); }
  vec3 uncurve(vec3 y){ y = min(y, .965); vec3 h = KN - (1.-KN)*log(1.-(y-KN)/(1.-KN)); return mix(y, h, step(KN, y)); }
  vec3 toS(vec3 c){ return mix(c*12.92, 1.055*pow(max(c, 0.), vec3(1./2.4)) - .055, step(.0031308, c)); }
  vec3 toL(vec3 c){ return mix(c/12.92, pow((c + .055)/1.055, vec3(2.4)), step(.04045, c)); }`;
const GRADE = `uniform float sat, con, warm; uniform vec3 lift;
  vec3 grade(vec3 c){ float l = dot(c, vec3(.3,.59,.11)); c = mix(vec3(l), c, sat); c = mix(c, c*c*(3.-2.*c), con); c += vec3(1.,.35,-.9)*warm*l*(1.-l)*2.; return c + lift*(1.-l)*(1.-l); }`;

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const qs = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); quad.frustumCulled = false; qs.add(quad);
const pass = (fs, u, extra = {}) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms: Object.fromEntries(Object.entries(u).map(([k, v]) => [k, { value: v }])), depthTest: false, depthWrite: false, toneMapped: false, ...extra });
const ONE = { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor };
const ADD = { ...ONE, blendDst: THREE.OneFactor, blendDstAlpha: THREE.OneFactor }; export const OVER = { ...ONE, blendDst: THREE.OneMinusSrcAlphaFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor };

export class Lens {
  constructor(canvas) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    r.setPixelRatio(1); r.setSize(W, H, false); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.toneMapping = THREE.NoToneMapping; r.outputColorSpace = THREE.LinearSRGBColorSpace;
    const f = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false }, RT = (w, h, o = f) => new THREE.WebGLRenderTarget(w, h, o);
    this.rt = RT(W, H, { type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(W, H, THREE.UnsignedIntType) });
    this.acc = RT(W, H, { ...f, type: THREE.FloatType }); this.clean = RT(W, H); this.glow = RT(W >> 1, H >> 1); this.fin = RT(W, H, { ...f, type: THREE.UnsignedByteType });
    this.mir = RT(W >> 1, H >> 1, { type: THREE.HalfFloatType, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, samples: 4 });
    const chain = (w, h, n) => Array.from({ length: n }, (_, i) => [RT(Math.max(2, w >> i), Math.max(2, h >> i)), RT(Math.max(2, w >> i), Math.max(2, h >> i))]); this.pyr = chain(W >> 2, H >> 2, 6); this.fog = chain(W >> 1, H >> 1, 6);
    this.mAdd = pass(`varying vec2 vUv; uniform sampler2D a, d; uniform float w, n, f, expo; ${CURVE}
      void main(){ vec3 c = clamp(texture2D(a, vUv).rgb, 0., 40.); if(!(c.r+c.g+c.b >= 0.)) c = vec3(0.); float z = texture2D(d, vUv).x*2.-1.; gl_FragColor = vec4(toS(curve(c*expo)), min(2.*n*f/(f+n-z*(f-n)), 400.))*w; }`, { a: null, d: null, w: 1, n: .1, f: 100, expo: 1 }, ADD);
    this.mGlow = pass(`varying vec2 vUv; uniform sampler2D a; uniform float w, expo, th; void main(){ vec3 c = min(texture2D(a, vUv).rgb*expo, 6.); float m = max(c.r, max(c.g, c.b)); gl_FragColor = vec4(c*smoothstep(th, th*1.9, m)*w, 1.); }`, { a: null, w: 1, expo: 1, th: 1.35 }, ADD);
    // closes the gaps between the ghost copies of a strong lens blur
    this.mClean = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; uniform float k, focus, share; float coc(float d){ return min(k*abs(d-focus)/max(d, .05), 60.); }
      void main(){ vec4 c = texture2D(a, vUv); float r = coc(c.a)*share; vec3 s = c.rgb; float w = 1.; if(r > .6) for(int i = 1; i <= 24; i++){ float q = sqrt(float(i)/24.)*r, g = float(i)*2.39996; vec4 t = texture2D(a, vUv + vec2(cos(g), sin(g))*q*px); float o = smoothstep(q-1., q+1., coc(t.a)*share + .5); s += t.rgb*o; w += o; } gl_FragColor = vec4(s/w, c.a); }`, { a: null, px: new THREE.Vector2(1 / W, 1 / H), k: 0, focus: 5, share: .36 });
    this.mDown = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; vec3 g(float x, float y){ return texture2D(a, vUv + vec2(x, y)*px).rgb; }
      void main(){ gl_FragColor = vec4((g(0.,0.)*4. + g(-1.,-1.) + g(1.,-1.) + g(-1.,1.) + g(1.,1.) + g(-2.,0.) + g(2.,0.) + g(0.,-2.) + g(0.,2.))/12., 1.); }`, { a: null, px: new THREE.Vector2() });
    this.mUp = pass(`varying vec2 vUv; uniform sampler2D a, b; uniform vec2 px; uniform float ka, kb; vec3 g(float x, float y){ return texture2D(a, vUv + vec2(x, y)*px).rgb; }
      void main(){ vec3 s = g(0.,0.)*4. + (g(-1.,0.)+g(1.,0.)+g(0.,-1.)+g(0.,1.))*2. + g(-1.,-1.)+g(1.,-1.)+g(-1.,1.)+g(1.,1.); gl_FragColor = vec4(texture2D(b, vUv).rgb*kb + s/16.*ka, 1.); }`, { a: null, b: null, px: new THREE.Vector2(), ka: 1, kb: 1 });
    this.mOut = pass(`varying vec2 vUv; uniform sampler2D a, b, soft; uniform float bloom, haze, vig, blur, dim; uniform vec3 dimTo; ${CURVE} ${GRADE}
      void main(){ vec3 c = mix(texture2D(a, vUv).rgb, texture2D(soft, vUv).rgb, blur); vec3 g = toS(clamp(texture2D(b, vUv).rgb*bloom, 0., 1.)); c = 1. - (1.-c)*(1.-g); c = grade(c); c = mix(c, dimTo, dim); vec2 d = vUv-.5; c *= 1. - vig*smoothstep(.18, .62, dot(d*vec2(1.,.82), d*vec2(1.,.82))*1.9); gl_FragColor = vec4(c, 1.); }`,
      { a: null, b: null, soft: null, bloom: .2, haze: 0, vig: .12, blur: 0, dim: 0, dimTo: new THREE.Vector3(), sat: 1, con: 0, warm: 0, lift: new THREE.Vector3() });
    // a full picture drawn in 2D over the set: soft light side, soft dark side, the tint of the place
    this.mLay = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec3 tint, dark, rim; uniform float shade, rimK, lod, alpha; uniform vec2 L; ${CURVE} ${GRADE}
      void main(){ vec4 c = texture2D(a, vUv); if(c.a < .002) discard; vec3 s = c.rgb/c.a; float n = 0., f = 0.; for(int i = 1; i <= 5; i++){ float q = float(i)/5.; n += textureLod(a, vUv + L*q, lod).a; f += textureLod(a, vUv - L*q, lod).a; } float d = (n-f)/5.;
        s = toS(toL(s)*tint); s = mix(s, s*dark, shade*smoothstep(0., .8, d)); s = 1. - (1.-s)*(1. - rim*rimK*smoothstep(0., .8, -d)*smoothstep(.05, .5, dot(s, vec3(.33)))); gl_FragColor = vec4(s, 1.)*c.a*alpha; }`,
      { a: null, tint: new THREE.Vector3(1, 1, 1), dark: new THREE.Vector3(.5, .45, .8), rim: new THREE.Vector3(1, .95, .8), shade: .2, rimK: .2, lod: 5, alpha: 1, L: new THREE.Vector2(), sat: 1, con: 0, warm: 0, lift: new THREE.Vector3() }, OVER);
    this.mFin = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 smear, at; uniform float zoom, fade; float h(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx + 33.33); return fract((q.x+q.y)*q.z); }
      void main(){ vec2 u = at + (vUv - at)/zoom; vec3 c = texture2D(a, u).rgb; if(abs(smear.x)+abs(smear.y) > .002){ c = vec3(0.); float o = h(gl_FragCoord.xy)-.5; for(int i = 0; i < 40; i++){ vec2 p = u + smear*((float(i)+.5+o)/40.-.5); p = 1.-abs(1.-abs(p)); c += texture2D(a, p).rgb; } c /= 40.; } gl_FragColor = vec4(c*fade + (h(gl_FragCoord.xy + 7.)-.5)/255., 1.); }`, { a: null, smear: new THREE.Vector2(), at: new THREE.Vector2(.5, .5), zoom: 1, fade: 1 });
    this.X = new THREE.Vector3(); this.Y = new THREE.Vector3(); this.Z = new THREE.Vector3(); this.vc = new THREE.PerspectiveCamera(); this.mirM = new THREE.Matrix4();
  }
  blit(mat, target, clear = true) { quad.material = mat; const r = this.r; r.setRenderTarget(target); const s = r.shadowMap.autoUpdate; r.shadowMap.autoUpdate = false; r.autoClear = clear; r.render(qs, qc); r.autoClear = true; r.shadowMap.autoUpdate = s; }
  set(mat, o) { for (const k in o) { const u = mat.uniforms[k], v = o[k]; if (Array.isArray(v)) u.value.set(...v); else u.value = v; } return mat; }
  grade(mat, look) { return this.set(mat, { sat: (look.sat ?? 1.04) + .05, con: (look.contrast ?? .05) + .08, warm: look.warm ?? 0, lift: look.lift || [0, 0, 0] }); }

  // the shiny floor: the scene once from below the floor, everything under it cut away
  mirror(world, cam, y) {
    const r = this.r, v = this.vc, p = this.X.setFromMatrixPosition(cam.matrixWorld), d = this.Y.set(0, 0, -1).transformDirection(cam.matrixWorld), u = this.Z.set(0, 1, 0).transformDirection(cam.matrixWorld);
    v.position.set(p.x, 2 * y - p.y, p.z); v.up.set(u.x, -u.y, u.z); v.lookAt(p.x + d.x, 2 * y - p.y - d.y, p.z + d.z); v.near = cam.near; v.far = cam.far; v.updateMatrixWorld(true); v.projectionMatrix.copy(cam.projectionMatrix);
    const pl = new THREE.Plane(new THREE.Vector3(0, 1, 0), -(y - .004)).applyMatrix4(v.matrixWorldInverse), c = new THREE.Vector4(pl.normal.x, pl.normal.y, pl.normal.z, pl.constant), P = v.projectionMatrix, e = P.elements;
    this.mirM.set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1).multiply(P).multiply(v.matrixWorldInverse);
    const q = new THREE.Vector4((Math.sign(c.x) + e[8]) / e[0], (Math.sign(c.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]); c.multiplyScalar(2 / c.dot(q)); e[2] = c.x; e[6] = c.y; e[10] = c.z + 1; e[14] = c.w; v.projectionMatrixInverse.copy(P).invert();
    const s = r.shadowMap.autoUpdate; r.shadowMap.autoUpdate = false; world.mirrorOff(true); r.setRenderTarget(this.mir); r.setClearColor(world.scene.background || 0, 1); r.clear(); r.render(world.scene, v); world.mirrorOff(false); r.shadowMap.autoUpdate = s;
  }

  // world: { scene, light(sample, bounds) , mirrors, mirrorOff } ; camAt(dt) -> { cam, focus, ap } ; look: the numbers of the light and grade
  shoot(world, camAt, look, { N = 16, blur = 0, shutter = 0, dim = 0, dimTo = [0, 0, 0] } = {}) {
    const r = this.r, S = samples(N), expo = look.expo ?? 1; r.setClearColor(0, 0); r.setRenderTarget(this.acc); r.clear(); r.setRenderTarget(this.glow); r.clear(); let g; const ng = Math.min(4, N), step = Math.floor(N / ng);
    for (let i = 0; i < N; i++) {
      const s = S[i]; g = camAt(s.tj * shutter); const cam = g.cam; cam.updateMatrixWorld(true); cam.updateProjectionMatrix(); world.light(s);
      if (!i && world.mirrors.length) { r.setRenderTarget(this.rt); r.clear(); r.render(world.scene, cam); this.mirror(world, cam, world.mirrorY || 0); }       // the first render only fills the shadow maps
      cam.matrixWorld.extractBasis(this.X, this.Y, this.Z); const ap = g.ap || 0, dx = s.lx * ap, dy = s.ly * ap, P = cam.projectionMatrix.elements;
      cam.position.addScaledVector(this.X, dx).addScaledVector(this.Y, dy); P[8] += -P[0] * dx / g.focus + s.jx * 2 / W; P[9] += -P[5] * dy / g.focus + s.jy * 2 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); cam.updateMatrixWorld(true);
      world.jitter(s); r.setRenderTarget(this.rt); r.setClearColor(world.scene.background || 0, 1); r.clear(); r.render(world.scene, cam);
      this.blit(this.set(this.mAdd, { a: this.rt.texture, d: this.rt.depthTexture, w: 1 / N, n: cam.near, f: cam.far, expo }), this.acc, false); if (i % step === 0 && i / step < ng) this.blit(this.set(this.mGlow, { a: this.rt.texture, w: 1 / ng, expo, th: look.glowFrom ?? 1.35 }), this.glow, false);
    }
    let pic = this.acc; const k = (g.ap || 0) / g.focus * (W / 2) / Math.tan(g.cam.fov * Math.PI / 360) / g.cam.aspect; if (k > 0) { this.blit(this.set(this.mClean, { a: pic.texture, k: k * 2, focus: g.focus, share: Math.min(.36, 1.6 / Math.sqrt(N)) }), this.clean); pic = this.clean; }
    this.pyramid(this.pyr, this.glow, 1, .95); let soft = null; if (blur > 0) soft = this.soften(pic, blur);
    this.grade(this.set(this.mOut, { a: pic.texture, b: this.pyr[0][1].texture, soft: soft ? soft.texture : pic.texture, blur: soft ? 1 : 0, bloom: (look.bloom ?? .25), vig: look.vig ?? .1, dim, dimTo }), look); this.blit(this.mOut, this.fin); return g;
  }
  px(m, t) { m.uniforms.px.value.set(1 / t.width, 1 / t.height); return m; }
  pyramid(P, src, kb, ka, n = P.length) {
    let s = src; for (let i = 0; i < n; i++) { this.blit(this.set(this.px(this.mDown, s), { a: s.texture }), P[i][0]); s = P[i][0]; }
    for (let i = n - 2; i >= 0; i--) { const a = i === n - 2 ? P[i + 1][0] : P[i + 1][1]; this.blit(this.set(this.px(this.mUp, a), { a: a.texture, b: P[i][0].texture, ka, kb }), P[i][1]); } return n > 1 ? P[0][1] : P[0][0];
  }
  soften(src, k) { const n = Math.max(2, Math.min(6, Math.round(2.2 + k * 2.2))); return this.pyramid(this.fog, src, 0, 1, n); }                                   // strong even blur for the ground of an insert
  layer(tex, look, o = {}) { const f = look.figure || {}; this.blit(this.grade(this.set(this.mLay, { a: tex, alpha: o.alpha ?? 1, tint: o.flat ? [1, 1, 1] : o.tint, dark: o.dark || [.5, .45, .8], rim: o.rim || [1, .95, .8], shade: o.flat ? 0 : o.shade ?? f.shade ?? .2, rimK: o.flat ? 0 : o.rimK ?? f.rimK ?? .2, L: o.L || [0, 0], lod: 5 }), look), this.fin, false); }
  empty(c) { const r = this.r; r.setRenderTarget(this.fin); r.setClearColor(new THREE.Color().setRGB(...c), 1); r.clear(); }
  finish({ smear = [0, 0], at = [.5, .5], zoom = 1, fade = 1 } = {}) { this.blit(this.set(this.mFin, { a: this.fin.texture, smear, at, zoom, fade }), null); }
}
