// lens.js - the camera. One picture = N quick renders, each a little moved in time, on the lens and in the pixel, added up: smooth lines, real focus blur and motion blur come out of the same sum.
// Every sub-picture gets its thin lines and the rim light first (from normal, id, depth), so they blur with their object. Then glow, light shafts, grade, 2D layers, cuts.
import * as THREE from 'three';
import { U, rgb, LINEW } from './mats.js';
import { INK, peek } from './world.js';
import { levels, sweep } from './lod.js';
import { paintInk } from '../fx/ink.js';
export const W = 1920, H = 1080;
const halton = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const SETS = {}, gcd = (a, b) => b ? gcd(b, a % b) : a;
// in the order of time; the place on the lens is mixed so that time and lens have nothing to do with each other
export function samples(N) { if (SETS[N]) return SETS[N]; let k = Math.max(1, Math.round(N * .618)); while (gcd(k, N) > 1) k++; return SETS[N] = Array.from({ length: N }, (_, i) => { const j = (i * k) % N, r = Math.sqrt((j + .5) / N), a = j * 2.39996323; return { jx: halton(i + 1, 2) - .5, jy: halton(i + 1, 3) - .5, lx: r * Math.cos(a), ly: r * Math.sin(a), tj: (i + .5) / N - .5 }; }); }

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
const qs = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); quad.frustumCulled = false; qs.add(quad);
const pass = (fs, u, extra = {}) => new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: fs, uniforms: Object.fromEntries(Object.entries(u).map(([k, v]) => [k, { value: v }])), depthTest: false, depthWrite: false, toneMapped: false, ...extra });
const ONE = { transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor }, ADD = { ...ONE, blendDst: THREE.OneFactor, blendDstAlpha: THREE.OneFactor }, OVER = { ...ONE, blendDst: THREE.OneMinusSrcAlphaFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor };
const V = (...a) => a.length === 2 ? new THREE.Vector2(...a) : a.length === 3 ? new THREE.Vector3(...a) : new THREE.Vector4(...a);

export class Lens {
  constructor(canvas) {
    const r = this.r = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }); r.setPixelRatio(1); r.setSize(W, H, false); r.shadowMap.enabled = true; r.shadowMap.type = THREE.BasicShadowMap; r.toneMapping = THREE.NoToneMapping; r.outputColorSpace = THREE.LinearSRGBColorSpace; r.debug.checkShaderErrors = true; r.sortObjects = true;
    const f = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false }, RT = (w, h, o = f) => new THREE.WebGLRenderTarget(w, h, o);
    this.rt = RT(W, H, { count: 2, type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthTexture: new THREE.DepthTexture(W, H, THREE.FloatType) }); this.rt.textures[1].type = THREE.UnsignedByteType;
    this.acc = RT(W, H, { ...f, type: THREE.FloatType }); this.clean = RT(W, H); this.clean2 = RT(W, H); this.glow = RT(W >> 1, H >> 1); this.fin = RT(W, H, { ...f, type: THREE.UnsignedByteType });
    this.pyr = Array.from({ length: 6 }, (_, i) => [0, 1].map(() => RT(Math.max(2, W >> 2 + i), Math.max(2, H >> 2 + i))));
    this.mAdd = pass(`varying vec2 vUv; uniform sampler2D a, g, d, ink; uniform float w, n, f, P11, lines, rimK, rimW, inkK, kc, fo, tilt; uniform vec4 PP; uniform mat4 cw; uniform vec2 L; uniform vec3 wetC; uniform vec3 rim, i0, i1, i2, i3, i4; const vec2 PX = vec2(1./${W}., 1./${H}.);
      float Z(vec2 u){ float z = texture2D(d, u).x*2.-1.; return 2.*n*f/(f+n-z*(f-n)); }
      ${LINEW}
      bool isH(vec4 q, float z){ return q.b > .998 && z < f*.9; }
      float hh(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx + 33.33); return fract((q.x+q.y)*q.z); }
      float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(hh(i), hh(i+vec2(1,0)), f.x), mix(hh(i+vec2(0,1)), hh(i+vec2(1,1)), f.x), f.y); }
      vec3 nr(vec4 q){ vec2 p = q.xy*2.-1.; return vec3(p, sqrt(max(0., 1.-dot(p, p)))); }
      void main(){
        vec4 c = texture2D(a, vUv), q = texture2D(g, vUv); float z = Z(vUv); int v = int(q.a*255. + .5); vec3 col = c.rgb; float cover = clamp(c.a, 0., 1.); bool hull = isH(q, z), fig = q.b > .49 && !hull && z < f*.9; if(z > f*.9) v = 0;
        float wt = (!fig && !hull && inkK < .5) ? float((v % 16)/2)/7. : 0.;
        if(wt > .02){                                                                                                          // wet ground: the picture itself, mirrored on the floor, drawn out into upright streaks
          vec3 P = vec3((vUv.x*2.-1. + PP.z)*z/PP.x, (vUv.y*2.-1. + PP.w)*z/PP.y, -z), W0 = (cw*vec4(P, 1.)).xyz, vd = normalize(P); mat3 R3 = mat3(cw); vec3 up = vec3(0., 1., 0.)*R3;
          vec2 wo = W0.xz; float rp = (n2(wo*vec2(2.2, 2.2)) - .5)*.022 + (n2(wo*vec2(9., 9.) + 7.) - .5)*.02; vec3 fw = normalize(vec3(vd - up*dot(vd, up))), nn = normalize(up + fw*(tilt*.05 + rp) + cross(fw, up)*rp*.5), r = reflect(vd, nn); r = normalize(r + up*max(0., .02 - dot(r, up)));
          float st = max(.03, z*.012), k = st; vec2 u = vUv, ul = vUv; bool hit = false; for(int i = 0; i < 34; i++){ vec3 p = P + r*k; if(p.z > -n) break; u = vec2(PP.x*p.x/(-p.z) - PP.z, PP.y*p.y/(-p.z) - PP.w)*.5 + .5; if(u.x < 0. || u.x > 1. || u.y > 1. || u.y < 0.) { u = clamp(u, vec2(.002), vec2(.998)); break; } float zb = Z(u), dz = -p.z - zb; if(dz > 0. && dz < st*1.6 + .15){ hit = true; for(int j = 0; j < 4; j++){ st *= .5; k += dz > 0. ? -st : st; p = P + r*k; u = vec2(PP.x*p.x/(-p.z) - PP.z, PP.y*p.y/(-p.z) - PP.w)*.5 + .5; dz = -p.z - Z(u); } break; } ul = u; st *= 1.16; k += st; }
          vec3 m = texture2D(a, u).rgb; float edge = min(1., 14.*min(min(u.x, 1.-u.x), 1.-u.y) + .35), fr = mix(.34, .95, pow(1. - max(0., dot(-vd, up)), 2.2)); m = mix(mix(col*.6, wetC, .55), m, edge); col = mix(col, m*.93, wt*fr); }
        if(!fig && !hull && (v % 2) > 0){                                                                                      // a figure that stands on the floor or leans on a wall: there the hull is inside the set, so the line is drawn here
          float s = P11*540./z, R = lineW(s)*lines, tol = .03 + 7.*R/s, e = 0.; for(int i = 0; i < 12; i++){ float an = float(i)*.5236, rr = (i % 2 == 0) ? R : R*.6; vec2 u = vUv + vec2(cos(an), sin(an))*rr*PX; vec4 B = texture2D(g, u); if(B.b > .49 && B.b < .998 && int(B.a*255. + .5) % 2 > 0){ float zb = Z(u); if(abs(zb - z) < tol) e = 1.; } }
          col = mix(col, inkK > .5 ? i4 : vec3(.09, .043, .141), e*(1. - cover)); }
        if(v > 0 && !hull){
          float inner = float(v/16)/15., rm = float((v % 16)/2)/7., s = P11*${H / 2}./z;                                       // s = pixels per metre here
          if(inner > .03){
            float R = clamp((fig ? 1.05 : .95)*pow(s/300., .42), .55, 3.2)*lines, e = 0.; vec3 n0 = nr(q); float z2 = 0., fade = fig ? smoothstep(20., 70., s) : mix(.35, 1., smoothstep(6., 90., s));
            for(int i = 0; i < 2; i++){ vec2 o = (i == 0 ? vec2(1., 0.) : vec2(0., 1.))*R*PX; vec4 A = texture2D(g, vUv + o), B = texture2D(g, vUv - o); float za = Z(vUv + o), zb = Z(vUv - o);
              bool ha = isH(A, za), hb = isH(B, zb); float tol = .006*z + .004;
              if(!ha && abs(A.b - q.b) > .5/255. && z < za + tol) e = 1.; if(!hb && abs(B.b - q.b) > .5/255. && z < zb + tol) e = 1.;                      // another piece begins: the nearer one carries the line
              if(!ha && !hb){ if(za + zb - 2.*z > (fig ? .05 : .03)*z*.6 + .02) e = 1.; if(abs(A.b - q.b) < .5/255. && abs(B.b - q.b) < .5/255. && A.a > 0. && B.a > 0. && dot(nr(A), nr(B)) < (fig ? .5 : .8)) e = max(e, fig ? .8 : .85); } }
            float l = dot(col, vec3(.3,.59,.11)); vec3 ln = fig ? mix(vec3(.105, .06, .10), col*vec3(.275, .25, .54), smoothstep(.55, .82, l)) : col*vec3(.40, .33, .47); if(inkK > 0.) ln = mix(ln, l < .45 ? i4 : i3, inkK); col = mix(col, ln, e*inner*fade*(fig ? .9 : .8)*(1. - cover));
          }
          if(fig && rm > .1 && rimK > 0. && inkK < .5){                                                                             // the rim: next to the silhouette, on the side of the sun, always the same width
            float lw = lineW(s)*lines, R = max(lw*.76, .9)*rimW, k = 0.; lw += 1.; for(int i = 1; i <= 6; i++){ float q1 = R*float(i)/6.; vec2 u = vUv + L*q1*PX; vec4 B = texture2D(g, u); float zb = Z(u); bool own = abs(B.b - q.b) < .5/255.; if((isH(B, zb) && zb > z - .02*z) || (!own && zb > z + .06*z)) {       // only against something that is really behind: no rim along lines inside a face
              vec2 u2 = vUv + L*(q1 + lw)*PX; vec4 C = texture2D(g, u2); float zc = Z(u2); if(zc > f*.9 || (C.b < .49 && zc > z) || zc > z + .10 + .03*z) k = 1.; break; } }
            col = mix(col, rim, k*rm*rimK*.85*(1. - cover)); }
        }
        if(inkK > 0.){ vec3 m = texture2D(ink, vUv).rgb; vec3 bg = mix(mix(i0, i1, m.g), i2, m.r); vec3 C = (fig || hull) ? col : bg; C = mix(C, i2, m.b); col = mix(col, C, inkK); }
        if(!(col.r + col.g + col.b >= 0.)) col = vec3(0.); gl_FragColor = vec4(min(col, 1.), 1./(1. + kc*abs(z - fo)/max(z, .05)))*w; }`,
      { a: null, g: null, d: null, ink: null, w: 1, n: .1, f: 100, P11: 2, lines: 1, rimK: 1, rimW: 1, tilt: 0, PP: V(1, 1, 0, 0), cw: new THREE.Matrix4(), wetC: V(.5, .6, .7), inkK: 0, kc: 0, fo: 5, L: V(0, 1), rim: V(1, 1, 1), i0: V(0, 0, 0), i1: V(0, 0, 0), i2: V(0, 0, 0), i3: V(0, 0, 0), i4: V(0, 0, 0) }, ADD);
    this.mGlow = pass(`varying vec2 vUv; uniform sampler2D a; uniform float w, th; void main(){ vec3 c = min(texture2D(a, vUv).rgb, 5.); float m = max(c.r, max(c.g, c.b)); gl_FragColor = vec4(c*smoothstep(th, th*1.9, m)*w, 1.); }`, { a: null, w: 1, th: 1.02 }, ADD);
    // closes the gaps between the ghost copies of a strong lens blur
    this.mClean = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; uniform float share, turn; float coc(float w){ return min(1./max(w, .005) - 1., 90.); }
      void main(){ vec4 c = texture2D(a, vUv); float r = coc(c.a)*share; vec3 s = c.rgb; float w = 1.; if(r > .6) for(int i = 1; i <= 32; i++){ float q = sqrt(float(i)/32.)*r, g = float(i)*2.39996 + turn; vec4 t = texture2D(a, vUv + vec2(cos(g), sin(g))*q*px); float o = smoothstep(q-1., q+1., coc(t.a)*share + .5); s += t.rgb*o; w += o; } gl_FragColor = vec4(s/w, c.a); }`, { a: null, px: V(1 / W, 1 / H), share: .36, turn: 0 });
    this.mDown = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 px; vec3 g(float x, float y){ return texture2D(a, vUv + vec2(x, y)*px).rgb; }
      void main(){ gl_FragColor = vec4((g(0.,0.)*4. + g(-1.,-1.) + g(1.,-1.) + g(-1.,1.) + g(1.,1.) + g(-2.,0.) + g(2.,0.) + g(0.,-2.) + g(0.,2.))/12., 1.); }`, { a: null, px: V(0, 0) });
    this.mUp = pass(`varying vec2 vUv; uniform sampler2D a, b; uniform vec2 px; uniform float ka, kb; vec3 g(float x, float y){ return texture2D(a, vUv + vec2(x, y)*px).rgb; }
      void main(){ vec3 s = g(0.,0.)*4. + (g(-1.,0.)+g(1.,0.)+g(0.,-1.)+g(0.,1.))*2. + g(-1.,-1.)+g(1.,-1.)+g(-1.,1.)+g(1.,1.); gl_FragColor = vec4(texture2D(b, vUv).rgb*kb + s/16.*ka, 1.); }`, { a: null, b: null, px: V(0, 0), ka: 1, kb: 1 });
    this.mOut = pass(`varying vec2 vUv; uniform sampler2D a, b, d; uniform float bloom, vig, rayK, rayN, uT, focus, sat, con, warm, expo, nz, fz; uniform vec2 rayAt; uniform vec3 rayC;
      float h1(float x){ return fract(sin(x*91.7)*4375.85); } float n1(float x){ float i = floor(x), f = x - i; f = f*f*(3.-2.*f); return mix(h1(i), h1(i+1.), f); }
      void main(){ vec4 A = texture2D(a, vUv); vec3 c = A.rgb*expo; vec3 g = clamp(texture2D(b, vUv).rgb*bloom, 0., 1.); c = 1. - (1.-min(c, 1.))*(1.-g);
        if(rayK > 0.){ vec2 p = (vUv - rayAt)*vec2(${(W / H).toFixed(4)}, 1.); float an = atan(p.x, -p.y), r = length(p); float s = smoothstep(.42, .62, n1(an*rayN + 7. + uT*.05)) * .7 + smoothstep(.5, .72, n1(an*rayN*2.3 + 31. - uT*.08))*.5; s = s*(1. - smoothstep(.25, 1.75, r)) + .35*(1. - smoothstep(0., 1.3, r)); float z = texture2D(d, vUv).x*2.-1.; z = 2.*nz*fz/(fz+nz-z*(fz-nz)); s *= mix(.35, 1., smoothstep(focus*.5, focus*1.6 + 2., z)); c = 1. - (1.-c)*(1. - rayC*rayK*s); }
        float l = dot(c, vec3(.3,.59,.11)); c = mix(vec3(l), c, sat); c = mix(c, c*c*(3.-2.*c), con); c += vec3(1.,.35,-.9)*warm*l*(1.-l)*2.;
        vec2 d = vUv-.5; c *= 1. - vig*smoothstep(.18, .62, dot(d*vec2(1.,.82), d*vec2(1.,.82))*1.9); gl_FragColor = vec4(c, 1.); }`,
      { a: null, b: null, d: null, nz: .05, fz: 4000, bloom: .2, vig: .1, rayK: 0, rayN: 7, uT: 0, focus: 5, sat: 1, con: 0, warm: 0, expo: 1, rayAt: V(.8, 1.2), rayC: V(1, 1, 1) });
    this.mLay = pass(`varying vec2 vUv; uniform sampler2D a; uniform float alpha; void main(){ gl_FragColor = texture2D(a, vUv)*alpha; }`, { a: null, alpha: 1 }, OVER);
    this.mFin = pass(`varying vec2 vUv; uniform sampler2D a; uniform vec2 smear, at; uniform float zoom, fade; float h(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx + 33.33); return fract((q.x+q.y)*q.z); }
      void main(){ vec2 u = at + (vUv - at)/zoom; vec3 c = texture2D(a, u).rgb; if(abs(smear.x)+abs(smear.y) > .0009){ c = vec3(0.); float o = h(gl_FragCoord.xy)-.5; for(int i = 0; i < 40; i++){ vec2 p = u + smear*((float(i)+.5+o)/40.-.5); p = 1.-abs(1.-abs(p)); c += texture2D(a, p).rgb; } c /= 40.; } gl_FragColor = vec4(c*fade + (h(gl_FragCoord.xy + 7.)-.5)/255., 1.); }`, { a: null, smear: V(0, 0), at: V(.5, .5), zoom: 1, fade: 1 });
    // the print: a picture in two inks on paper (memories, posters). a = dark ink, b = coloured ink (takes the warm things), hatched like a woodcut
    this.mPrint = pass(`varying vec2 vUv; uniform sampler2D a; uniform float k, cell, angle, frame, seed; uniform vec2 off; uniform vec3 ia, ib, paper;
      float h(vec2 p){ vec3 q = fract(vec3(p.xyx)*.1031); q += dot(q, q.yzx + 33.33); return fract((q.x+q.y)*q.z); } float no(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      vec3 g(vec2 px){ return texture2D(a, px/vec2(${W}., ${H}.)).rgb; }
      float hatch(vec2 p, float cov, float an, float c){ float x = p.x*sin(an) + p.y*cos(an) + (no(p*.018 + seed) - .5)*5.; float w = (no(p*vec2(.05, .11) + 3.) - .5)*.28; float d = abs(fract(x/c) - .5)*2.; return smoothstep(-.12, .12, cov + w*step(.02, cov)*step(cov, .98) - d); }
      void main(){ vec2 p = gl_FragCoord.xy, w = (vec2(no(p*.022 + seed), no(p*.022 + 40. + seed)) - .5)*2.2; vec3 c = g(p + w), c2 = g(p + w + off); float l = dot(c, vec3(.3, .59, .11)), re = c2.r - max(c2.g, c2.b), l2 = dot(c2, vec3(.3, .59, .11)), re1 = c.r - max(c.g, c.b), lift = re1 > .16 ? .40 : 0.;
        l += lift; float ta = l < .245 ? 1. : l < .37 ? .56 : l < .47 ? .26 : 0., A = ta > .99 ? 1. : hatch(p, ta, angle, cell);
        float ye = c2.r > .7 && c2.g > .6 && c2.b < .55*c2.r ? 1. : 0., tb = re > .16 ? 1. : ye > .5 ? .4 : 0., B = tb > .99 ? 1. : hatch(p + 31., tb, angle + 1.1, cell*.9);
        float sp = no(p*.55 + seed*9.)*.6 + no(p*.21 + seed)*.4; A *= smoothstep(.17, .22, sp + .02); B *= smoothstep(.20, .27, no(p*.6 + 77. + seed)*.6 + no(p*.17 + 9.)*.4);
        vec3 pp = paper*(1. - .035*no(p*.9) - .05*no(p*.013 + seed)); vec3 o = pp; o = mix(o, ib*(.94 + .06*sp), B); o = mix(o, ia*(.9 + .2*sp), A);
        if(frame > 0.){ vec2 e = min(p, vec2(${W}., ${H}.) - p); float q = min(e.x, e.y) + (no(p*.045 + 5.) - .5)*9. + (no(p*.3) - .5)*3.; o = mix(pp, o, smoothstep(frame - 1., frame + 1., q)); }
        gl_FragColor = vec4(mix(texture2D(a, vUv).rgb, o, k), 1.); }`, { a: null, k: 1, cell: 12, angle: .5, frame: 0, seed: 1, off: V(0, 0), ia: V(0, 0, 0), ib: V(0, 0, 0), paper: V(1, 1, 1) });
    this.mCopy = pass('varying vec2 vUv; uniform sampler2D a; void main(){ gl_FragColor = vec4(texture2D(a, vUv).rgb, 1.); }', { a: null });
    this.X = V(0, 0, 0); this.Y = V(0, 0, 0); this.Z = V(0, 0, 0);
    const ic = this.inkCv = document.createElement('canvas'); ic.width = W; ic.height = H; this.inkT = new THREE.CanvasTexture(ic); this.inkT.colorSpace = THREE.NoColorSpace; this.inkT.generateMipmaps = false; this.inkT.minFilter = THREE.LinearFilter;
  }
  blit(mat, target, clear = true) { quad.material = mat; const r = this.r; r.setRenderTarget(target); r.autoClear = clear; const s = r.shadowMap.enabled; r.shadowMap.enabled = false; r.render(qs, qc); r.shadowMap.enabled = s; r.autoClear = true; }
  set(mat, o) { for (const k in o) { const u = mat.uniforms[k], v = o[k]; if (Array.isArray(v)) u.value.set(...v); else u.value = v; } return mat; }

  // world: World; moment(dt) puts everything in its place for that time and returns { cam, focus, ap }; look: the numbers of the light and grade
  shoot(world, moment, look, { N = 16, shutter = 0 } = {}) {
    const r = this.r, S = samples(N); r.setClearColor(0, 0); r.setRenderTarget(this.acc); r.clear(); r.setRenderTarget(this.glow); r.clear(); let g; const ng = Math.min(4, N), step = Math.floor(N / ng), I = look.ink, K = INK[I.dark !== false].map(rgb);
    if (I.k > 0) { const key = [...I.at, I.seed, I.rays].join(); if (this.inkKey !== key) { this.inkKey = key; paintInk(this.inkCv.getContext('2d'), W, H, I.at, I.seed, I.rays); this.inkT.needsUpdate = true; } }
    for (let i = 0; i < N; i++) {
      const s = S[i]; if (!i || shutter > 0) { g = moment(s.tj * shutter, i); this.view = g.cam.matrixWorld.clone(); sweep(world.scene); if (!i) levels(g.cam.position, H / 2 / Math.tan(g.cam.fov * Math.PI / 360)); peek(g.cam.position); } const cam = g.cam; cam.position.setFromMatrixPosition(this.view); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); world.sun(cam, g.focus, s, i); U.uCamP.value.copy(cam.position);
      cam.matrixWorld.extractBasis(this.X, this.Y, this.Z); const ap = g.ap || 0, dx = s.lx * ap, dy = s.ly * ap, P = cam.projectionMatrix.elements, D = world.dir, lx = D.dot(this.X), ly = D.dot(this.Y), ll = Math.hypot(lx, ly) || 1, P11 = P[5];
      cam.position.addScaledVector(this.X, dx).addScaledVector(this.Y, dy); P[8] += -P[0] * dx / g.focus + s.jx * 2 / W; P[9] += -P[5] * dy / g.focus + s.jy * 2 / H; cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); cam.updateMatrixWorld(true);
      r.setRenderTarget(this.rt); r.setClearColor(new THREE.Color().setRGB(...world.bg), 1); r.clear(); r.autoClear = false; world.scene.matrixWorldAutoUpdate = false; r.render(world.scene, cam); r.autoClear = true;
      this.blit(this.set(this.mAdd, { a: this.rt.textures[0], g: this.rt.textures[1], d: this.rt.depthTexture, ink: this.inkT, w: 1 / N, n: cam.near, f: cam.far, P11, kc: ap / g.focus * (W / 2) / Math.tan(cam.fov * Math.PI / 360) / cam.aspect * 2, fo: g.focus, lines: look.lines, rimK: look.rimK * Math.min(1, ll * 3), rimW: look.rimW, tilt: (((i * 7) % N) + .5) / N * 2 - 1, PP: [P[0], P[5], P[8], P[9]], cw: cam.matrixWorld, wetC: rgb(look.wetColor), rim: rgb(look.rim), L: [lx / ll, ly / ll], inkK: I.k, i0: K[0], i1: K[1], i2: K[2], i3: K[3], i4: K[4] }), this.acc, false); if (i % step === 0 && i / step < ng) this.blit(this.set(this.mGlow, { a: this.rt.textures[0], w: 1 / ng, th: look.glowFrom ?? 1.02 }), this.glow, false);
    }
    let pic = this.acc; if ((g.ap || 0) > 0) { this.blit(this.set(this.mClean, { a: pic.texture, share: Math.min(.36, 1.6 / Math.sqrt(N)), turn: 0 }), this.clean); this.blit(this.set(this.mClean, { a: this.clean.texture, share: .13, turn: 1.1 }), this.clean2); pic = this.clean2; }       // the second, small round takes away the weave of the first
    this.pyramid(this.pyr, this.glow, 1, .95); const R = look.rays; this.blit(this.set(this.mOut, { a: pic.texture, b: this.pyr[0][1].texture, d: this.rt.depthTexture, nz: g.cam.near, fz: g.cam.far, bloom: look.bloom, vig: I.k > .5 ? 0 : look.vig, rayK: R.k * (1 - I.k), rayN: R.n, rayAt: [R.at[0] / W, 1 - R.at[1] / H], rayC: rgb(R.color), uT: U.uT.value, focus: g.focus, sat: look.sat, con: look.contrast, warm: look.warm, expo: look.expo }), this.fin);
    const Q = look.print; if (Q.k > 0) { this.blit(this.set(this.mPrint, { a: this.fin.texture, k: Q.k, cell: Q.cell, angle: Q.angle, frame: Q.frame, seed: Q.seed, off: Q.off, ia: rgb(Q.a), ib: rgb(Q.b), paper: rgb(Q.paper) }), this.clean); this.blit(this.set(this.mCopy, { a: this.clean.texture }), this.fin); } return g;
  }
  px(m, t) { m.uniforms.px.value.set(1 / t.width, 1 / t.height); return m; }
  pyramid(P, src, kb, ka, n = P.length) {
    let s = src; for (let i = 0; i < n; i++) { this.blit(this.set(this.px(this.mDown, s), { a: s.texture }), P[i][0]); s = P[i][0]; }
    for (let i = n - 2; i >= 0; i--) { const a = i === n - 2 ? P[i + 1][0] : P[i + 1][1]; this.blit(this.set(this.px(this.mUp, a), { a: a.texture, b: P[i][0].texture, ka, kb }), P[i][1]); } return P[0][1];
  }
  layer(tex, alpha = 1) { this.blit(this.set(this.mLay, { a: tex, alpha }), this.fin, false); }
  empty(c) { const r = this.r; r.setRenderTarget(this.fin); r.setClearColor(new THREE.Color().setRGB(...c), 1); r.clear(); }
  finish({ smear = [0, 0], at = [.5, .5], zoom = 1, fade = 1 } = {}) { this.blit(this.set(this.mFin, { a: this.fin.texture, smear, at, zoom, fade }), null); }
}
