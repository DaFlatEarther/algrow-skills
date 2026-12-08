// Core of the "dirB" look: renderer + post chain + designed-tone shading + puppet compositing.
// Everything is a pure function of time t so frames render deterministically (Remotion / headless).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { OBB } from 'three/addons/math/OBB.js';
export { THREE, mergeGeometries };

export const Q = new URLSearchParams(location.search);
export const V3 = (x, y, z) => new THREE.Vector3(x, y, z);

// ---------------------------------------------------------------- randomness / noise (deterministic)
export function rng(seed) { let s = (seed * 2654435761) >>> 0 || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
const hash = (i, s) => { const x = Math.sin(i * 127.1 + s * 311.7) * 43758.5453; return x - Math.floor(x); };
export function noise1(x, seed = 0) { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return hash(i, seed) * (1 - u) + hash(i + 1, seed) * u; }
export function flicker(t, seed = 0, speed = 9) { return 0.55 * noise1(t * speed, seed) + 0.3 * noise1(t * speed * 2.3, seed + 7) + 0.15 * noise1(t * speed * 5.1, seed + 13); }

// ---------------------------------------------------------------- shader patches
// 1) Lambert "designed tone" ramp: N.L goes through a soft step, so a surface is either lit or in shade with a
//    soft terminator (two tones + transition), instead of the round CG falloff. Distance falloff still makes pools.
// 2) Soft shadows: 5-tap PCF becomes N-tap Vogel PCF (clean, wide penumbra without grain).
export function patchShaders({ rampLo = -0.2, rampHi = 0.55, pcf = 24, ramp = true, fogMax = 0 } = {}) {
  const C = THREE.ShaderChunk, f = (v) => v.toFixed(3);
  const a = 'float dotNL = saturate( dot( geometryNormal, directLight.direction ) );';
  if (!C.lights_lambert_pars_fragment.includes(a)) console.warn('lambert patch failed');
  if (ramp) C.lights_lambert_pars_fragment = C.lights_lambert_pars_fragment.replace(a, `float dotNL = smoothstep( ${f(rampLo)}, ${f(rampHi)}, dot( geometryNormal, directLight.direction ) );`);
  // 3) optional aerial-perspective fog for THREE.Fog(color, start, scale): max * (1 - exp(-(d - start) / scale))
  if (fogMax > 0) C.fog_fragment = C.fog_fragment.replace('float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );', `float fogFactor = ${f(fogMax)} * ( 1.0 - exp( - max( vFogDepth - fogNear, 0.0 ) / fogFar ) );`);
  let s = C.shadowmap_pars_fragment, n0 = s.length;
  s = s.replace(/shadow = \(\s*texture\( shadowMap, vec3\( shadowCoord\.xy \+ vogelDiskSample\( 0, 5, phi \)[\s\S]*?\) \* 0\.2;/,
    `shadow = 0.0; for ( int i = 0; i < ${pcf}; i ++ ) { shadow += texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( i, ${pcf}, phi ) * radius, shadowCoord.z ) ); } shadow /= float( ${pcf} );`);
  s = s.replace(/for \( int i = 0; i < 5; i \+\+ \) \{(\s*)vec2 offset = vogelDiskSample\( i, 5, phi \);/, `for ( int i = 0; i < ${pcf}; i ++ ) {$1vec2 offset = vogelDiskSample( i, ${pcf}, phi );`);
  s = s.replace(/shadow \*= 0\.2;/, `shadow /= float( ${pcf} );`);
  if (s.length === n0 || s.includes('vogelDiskSample( 0, 5')) console.warn('shadow patch incomplete');
  C.shadowmap_pars_fragment = s;
}

// ---------------------------------------------------------------- materials
const MC = new Map();
export function mat(color, o = {}) {
  const key = color + '|' + JSON.stringify(o, (k, v) => (v && v.isTexture ? v.uuid : v));
  if (MC.has(key)) return MC.get(key);
  const m = new THREE.MeshLambertMaterial({ color: new THREE.Color(color), flatShading: !!o.flat, vertexColors: !!o.vc, side: o.side ?? THREE.FrontSide,
    map: o.map || null, transparent: !!o.transparent, opacity: o.opacity ?? 1, emissive: new THREE.Color(o.emissive || '#000'), emissiveIntensity: o.ei ?? 1, emissiveMap: o.emap || null });
  if (o.alphaTest) m.alphaTest = o.alphaTest;
  MC.set(key, m); return m;
}
// Unlit (emissive) material. k > 1 pushes it into HDR so it blooms.
export function glowMat(color, k = 1, o = {}) {
  const c = new THREE.Color(color).multiplyScalar(k);
  return new THREE.MeshBasicMaterial({ color: c, transparent: !!o.transparent, opacity: o.opacity ?? 1, side: o.side ?? THREE.FrontSide, map: o.map || null,
    blending: o.add ? THREE.AdditiveBlending : THREE.NormalBlending, depthWrite: o.depthWrite ?? !o.add, fog: o.fog ?? true, vertexColors: !!o.vc });
}

// ---------------------------------------------------------------- geometry helpers
const GC = new Map();
const cached = (k, f) => { if (!GC.has(k)) GC.set(k, f()); return GC.get(k); };
export const rbox = (w, h, d, r = 0.02, seg = 2) => cached(`rb${w},${h},${d},${r},${seg}`, () => new RoundedBoxGeometry(w, h, d, seg, Math.min(r, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4)));
export const cyl = (rt, rb, h, seg = 24, open = false) => cached(`cy${rt},${rb},${h},${seg},${open}`, () => new THREE.CylinderGeometry(rt, rb, h, seg, 1, open));
export const sph = (r, ws = 24, hs = 16) => cached(`sp${r},${ws},${hs}`, () => new THREE.SphereGeometry(r, ws, hs));
export const lathe = (pts, seg = 32) => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(Math.max(r, 0), y)), seg);
export const tube = (pts, r, seg = 24, rs = 8) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p))), seg, r, rs, false);
export function extrudeShape(drawFn, depth, bevel = 0.01, curveSeg = 16) {
  const sh = new THREE.Shape(); drawFn(sh);
  const g = new THREE.ExtrudeGeometry(sh, { depth, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2, curveSegments: curveSeg });
  g.translate(0, 0, -depth / 2); return g;
}
// smooth rounded "lathe" profile from a few control points (CatmullRom in 2D)
export function smoothProfile(pts, n = 40) { const c = new THREE.SplineCurve(pts.map(([r, y]) => new THREE.Vector2(r, y))); return c.getPoints(n).map((v) => [v.x, v.y]); }

// Add a mesh: add(parent, geo, mat, pos, rot, scale, {cast, recv})
export function add(parent, geo, m, p = [0, 0, 0], r = [0, 0, 0], s = 1, o = {}) {
  const me = new THREE.Mesh(geo, m); me.position.set(...p); me.rotation.set(...r);
  if (Array.isArray(s)) me.scale.set(...s); else me.scale.setScalar(s);
  me.castShadow = o.cast ?? true; me.receiveShadow = o.recv ?? true; parent.add(me); return me;
}
export function group(parent, p = [0, 0, 0], ry = 0, s = 1) { const g = new THREE.Group(); g.position.set(...p); g.rotation.y = ry; g.scale.setScalar(s); if (parent) parent.add(g); return g; }

// Instanced mesh from a list of {p, r, s, c}
export function instances(parent, geo, m, list, o = {}) {
  const im = new THREE.InstancedMesh(geo, m, list.length), M4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), sc = new THREE.Vector3();
  list.forEach((it, i) => {
    e.set(...(it.r || [0, 0, 0])); q.setFromEuler(e); const s = it.s ?? 1; Array.isArray(s) ? sc.set(...s) : sc.setScalar(s);
    M4.compose(new THREE.Vector3(...it.p), q, sc); im.setMatrixAt(i, M4); if (it.c) im.setColorAt(i, new THREE.Color(it.c));
  });
  im.castShadow = o.cast ?? true; im.receiveShadow = o.recv ?? true; parent.add(im); return im;
}

// ---------------------------------------------------------------- canvas textures
export function canvasTex(w, h, draw, o = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = o.linear ? THREE.NoColorSpace : THREE.SRGBColorSpace; t.anisotropy = 8;
  if (o.repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...o.repeat); }
  return t;
}
export const radialTex = cached('radial', () => canvasTex(256, 256, (g, w) => {
  const gr = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
  for (let i = 0; i <= 16; i++) { const x = i / 16, a = Math.pow(Math.max(0, 1 - x), 2.2) * (0.5 + 0.5 * Math.cos(Math.PI * x)); gr.addColorStop(x, `rgba(255,255,255,${a.toFixed(4)})`); }
  g.fillStyle = gr; g.fillRect(0, 0, w, w);
}, { linear: true }));
export const softDiscTex = cached('disc', () => canvasTex(256, 256, (g, w) => {
  const gr = g.createRadialGradient(w / 2, w / 2, 0, w / 2, w / 2, w / 2);
  for (let i = 0; i <= 16; i++) { const x = i / 16, a = 1 - THREE.MathUtils.smoothstep(x, 0.35, 1.0); gr.addColorStop(x, `rgba(255,255,255,${a.toFixed(4)})`); }
  g.fillStyle = gr; g.fillRect(0, 0, w, w);
}, { linear: true }));

// Soft blob shadow on the ground (fake contact shadow / AO pad)
export function blob(parent, x, z, w, d, op = 0.5, color = '#140d14', y = 0.004, ry = 0) {
  const m = new THREE.MeshBasicMaterial({ color: new THREE.Color(color), map: softDiscTex, transparent: true, opacity: op, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const me = new THREE.Mesh(cached('blobplane', () => new THREE.PlaneGeometry(1, 1)), m); me.rotation.set(-Math.PI / 2, 0, ry); me.position.set(x, y, z); me.scale.set(w, d, 1);
  me.renderOrder = 1; parent.add(me); return me;
}
// Additive glow sprite (lives in the fx scene)
export function glow(parent, p, size, color, k = 1, tex = radialTex) {
  const m = new THREE.SpriteMaterial({ map: tex, color: new THREE.Color(color).multiplyScalar(k), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
  const s = new THREE.Sprite(m); s.position.set(...p); s.scale.set(size, size, 1); parent.add(s); return s;
}

// Flat 2D painted card (the "far layer" of the hybrid look): unlit, flat colours, haze painted in. Lives in the
// backdrop scene, which is drawn first and writes depth, so 3D geometry behind a card is hidden and AO never sees it.
let cardOrder = 0;
export function card(parent, w, h, pxPerM, draw, pos, ry = 0, o = {}) {
  const tex = canvasTex(Math.min(4096, Math.round(w * pxPerM)), Math.min(4096, Math.round(h * pxPerM)), draw);
  const m = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: true, fog: false, color: new THREE.Color(o.tint || '#ffffff') });
  const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.position.set(...pos); me.rotation.y = ry; me.renderOrder = o.order ?? cardOrder++;
  parent.add(me); return me;
}

// ---------------------------------------------------------------- the post chain
const VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const GRADE_FRAG = `
uniform sampler2D tIn, tBloom; uniform float bloomK; uniform float exposure, sat, vig, contrast, toe, tm; uniform vec3 lift, gain, vigCol, hazeCol, shadowTint, highTint; uniform vec2 res;
varying vec2 vUv;
vec3 neutral(vec3 color){ const float S = 0.76; const float D = 0.15; float x = min(color.r, min(color.g, color.b));
  float off = x < 0.08 ? x - 6.25 * x * x : 0.04; color -= off * toe; float peak = max(color.r, max(color.g, color.b)); if (peak < S) return color;
  float d = 1. - S; float np = 1. - d * d / (peak + d - S); color *= np / peak; float g = 1. - 1. / (D * (peak - np) + 1.); return mix(color, vec3(np), g); }
vec3 toSRGB(vec3 c){ c = max(c, 0.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0/2.4)) - 0.055, step(0.0031308, c)); }
void main(){
  vec3 c = (texture2D(tIn, vUv).rgb + texture2D(tBloom, vUv).rgb * bloomK) * exposure;
  c = mix(c, neutral(c), tm);
  c = toSRGB(c);
  float l = dot(c, vec3(0.299, 0.587, 0.114));
  c = mix(vec3(l), c, sat);
  c = (c - 0.5) * contrast + 0.5;
  c = c * gain + lift * (1.0 - c);
  float l2 = dot(c, vec3(0.299, 0.587, 0.114));
  c += shadowTint * (1.0 - smoothstep(0.0, 0.45, l2)) + highTint * smoothstep(0.45, 1.0, l2);
  vec2 q = vUv - 0.5; q.x *= res.x / res.y; float v = smoothstep(0.35, 1.05, length(q));
  c = mix(c, c * vigCol, v * vig);
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}`;
// Puppet composite. (opening kit) No limit on the number of characters: the pipeline composites them in batches of
// MAXP layers per pass (far to near), ping-ponging between two targets, so 10+ characters work. Overlays (name labels,
// any 2D card that must sit on top of everything) go through the same pass with dist < 0 (never occluded, no tint).
const MAXP = 8;
const COMP_FRAG = `
#include <packing>
uniform sampler2D tIn, tDepth; uniform float cNear, cFar;
${Array.from({ length: MAXP }, (_, i) => `uniform sampler2D tP${i};`).join(' ')}
uniform vec4 rect[${MAXP}]; uniform float dist[${MAXP}]; uniform vec3 tintA[${MAXP}]; uniform vec3 tintB[${MAXP}]; uniform vec4 tg[${MAXP}];
uniform vec3 rimCol[${MAXP}]; uniform vec2 rimDir[${MAXP}]; uniform vec2 pxSize[${MAXP}]; uniform float rimW[${MAXP}]; uniform float alpha[${MAXP}]; uniform int count;
varying vec2 vUv;
float sceneDist(){ float d = texture2D(tDepth, vUv).x; return -perspectiveDepthToViewZ(d, cNear, cFar); }
vec3 layer(vec3 c, sampler2D t, int i, float sd){
  vec2 p = (vUv - rect[i].xy) / rect[i].zw;
  if (p.x < 0.0 || p.y < 0.0 || p.x > 1.0 || p.y > 1.0) return c;
  vec4 s = texture2D(t, p);
  if (s.a < 0.002) return c;
  float vis = dist[i] < 0.0 ? 1.0 : smoothstep(-0.04, 0.04, sd - (dist[i] - 0.22));
  // (round 10) the tint runs from tintA to tintB along a line in the card (tg = its two ends in card uv): by default across
  // the card (the old left-to-right 0.25 -> 0.75), or toward a fire / lamp, so the warm side falls off across the figure
  vec2 gd = tg[i].zw - tg[i].xy; vec3 tint = mix(tintA[i], tintB[i], smoothstep(0.0, 1.0, dot(p - tg[i].xy, gd) / max(dot(gd, gd), 1e-6)));
  // (round 4) eye whites and teeth stay near white under any tint: drawing colours that are near white and unsaturated
  // (roverArt eye white #f7f2ed, teeth #f4efe6, glints #fff; shirts and sleeves are #e2dcce or darker, so they keep the
  // tint) take only the tint's brightness, capped at 1, as a slightly warm off-white
  float mn = min(s.r, min(s.g, s.b)), mx = max(s.r, max(s.g, s.b));
  float wk = smoothstep(0.86, 0.9, mn) * (1.0 - smoothstep(0.05, 0.09, mx - mn));
  tint = mix(tint, min(1.0, dot(tint, vec3(0.299, 0.587, 0.114))) * vec3(1.0, 0.975, 0.94), wk);
  vec3 col = s.rgb * tint;
  vec2 o = rimDir[i] * pxSize[i] * rimW[i];
  float a2 = texture2D(t, p + o).a, a3 = texture2D(t, p + o * 0.5).a;
  float rim = s.a * (1.0 - 0.6 * a2 - 0.4 * a3);
  col += rimCol[i] * rim;
  return mix(c, col, s.a * vis * alpha[i]);
}
void main(){
  vec3 c = texture2D(tIn, vUv).rgb; float sd = sceneDist();
${Array.from({ length: MAXP }, (_, i) => `  if (count > ${i}) c = layer(c, tP${i}, ${i}, sd);`).join('\n')}
  gl_FragColor = vec4(c, 1.0);
}`;
// separable Gaussian (background softening for close-ups; the characters are composited after it, so they stay crisp)
const BLUR_TAPS = 16;
const BLUR_FRAG = `
uniform sampler2D tIn; uniform vec2 dir; uniform float w[${BLUR_TAPS + 1}]; varying vec2 vUv;
void main(){ vec3 c = texture2D(tIn, vUv).rgb * w[0];
  for (int i = 1; i <= ${BLUR_TAPS}; i++) { vec2 o = dir * float(i); c += (texture2D(tIn, vUv + o).rgb + texture2D(tIn, vUv - o).rgb) * w[i]; }
  gl_FragColor = vec4(c, 1.0); }`;
// (minute 2) depth-limited softening: the blurred set is used only beyond `from` metres (ramp over `ramp` metres), so an
// insert on a set object (a certificate on a board) stays sharp while the street behind it goes soft
const DMIX_FRAG = `
#include <packing>
uniform sampler2D tSharp, tBlur, tDepth; uniform float cNear, cFar, from, ramp; varying vec2 vUv;
void main(){ float d = -perspectiveDepthToViewZ(texture2D(tDepth, vUv).x, cNear, cFar); float k = smoothstep(from, from + ramp, d);
  gl_FragColor = vec4(mix(texture2D(tSharp, vUv).rgb, texture2D(tBlur, vUv).rgb, k), 1.0); }`;
const DOWN_FRAG = `
uniform sampler2D tIn; uniform vec2 srcPx; varying vec2 vUv;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main(){
  vec2 o = srcPx * 0.5;  // exact 2x2 box resolve of the supersampled image (no extra blur)
  vec3 c = texture2D(tIn, vUv + vec2(-o.x, -o.y)).rgb + texture2D(tIn, vUv + vec2(o.x, -o.y)).rgb + texture2D(tIn, vUv + vec2(-o.x, o.y)).rgb + texture2D(tIn, vUv + vec2(o.x, o.y)).rgb;
  c *= 0.25; c += (h(gl_FragCoord.xy) - 0.5) / 255.0;
  gl_FragColor = vec4(c, 1.0);
}`;

// shared uniform: 1 while the selective-bloom glow layer is drawn (glow materials then output colour x their bloom gain)
export const GLOWPASS = { value: 0 };
// (opening kit) head zones of the characters on stage: [{ c: [x, y, z] three.js head centre, r: radius m }]. Falling-snow
// particles that write depth (cliff.js SnowPoints) drop any flake nearer than a head and inside its circle on screen,
// so no flake ever crosses a face (a flake in front of a face reads as a tear). Filled by shot.js after the cast is placed.
export const FACE_ZONES = [];

export class Pipeline {
  constructor({ W = 1920, H = 1080, SS = 2, ao = {}, bloom = {}, grade = {}, shadowType = 'PCF' } = {}) {
    this.W = W; this.H = H; this.SS = SS; const IW = W * SS, IH = H * SS; this.IW = IW; this.IH = IH;
    const r = (this.renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }));
    r.setPixelRatio(1); r.setSize(W, H); r.shadowMap.enabled = true; r.shadowMap.type = THREE[shadowType + 'ShadowMap']; r.toneMapping = THREE.NoToneMapping;
    document.body.appendChild(r.domElement);
    const hf = { type: THREE.HalfFloatType };
    this.rtMain = new THREE.WebGLRenderTarget(IW, IH, { ...hf, samples: 4 });
    this.rtA = new THREE.WebGLRenderTarget(IW, IH, hf); this.rtB = new THREE.WebGLRenderTarget(IW, IH, hf); this.rtC = new THREE.WebGLRenderTarget(IW, IH, hf);
    this.rtD = new THREE.WebGLRenderTarget(IW, IH, Object.assign({ depthBuffer: false }, hf));   // ping-pong partner of rtC (rtA carries the scene depth texture: never draw a quad into it)
    this.bgBlur = 0;        // px of Gaussian sigma at 1920 width applied to the set before the characters go on (close-ups)
    this.overlays = [];     // [{ tex, rect: [x, y, w, h] (uv, y up), alpha }] drawn over everything (name labels)
    this.aoOpt = Object.assign({ on: true, radius: 0.6, distanceExponent: 1.4, thickness: 1.5, scale: 1.0, samples: 16, blend: 0.85 }, ao);
    this.bloomOpt = Object.assign({ strength: 0.55, radius: 0.55, threshold: 1.0 }, bloom);
    this.grade = Object.assign({ exposure: 1, sat: 1.05, contrast: 1.0, lift: [0, 0, 0], gain: [1, 1, 1], vig: 0.35, vigCol: [0.55, 0.5, 0.62] }, grade);
    this.gradeQ = new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: GRADE_FRAG, uniforms: {
      tIn: { value: null }, tBloom: { value: null }, bloomK: { value: 0 }, exposure: { value: 1 }, toe: { value: 0.3 }, tm: { value: 1 }, sat: { value: 1 }, contrast: { value: 1 }, vig: { value: 0 }, lift: { value: new THREE.Vector3() }, gain: { value: new THREE.Vector3(1, 1, 1) },
      vigCol: { value: new THREE.Vector3() }, hazeCol: { value: new THREE.Vector3() }, shadowTint: { value: new THREE.Vector3() }, highTint: { value: new THREE.Vector3() }, res: { value: new THREE.Vector2(W, H) } }, depthTest: false, depthWrite: false }));
    const U = { tIn: { value: null }, tDepth: { value: null }, cNear: { value: 0.1 }, cFar: { value: 100 }, count: { value: 0 },
      rect: { value: Array.from({ length: MAXP }, () => new THREE.Vector4()) }, dist: { value: new Array(MAXP).fill(0) },
      tintA: { value: Array.from({ length: MAXP }, () => new THREE.Vector3(1, 1, 1)) }, tintB: { value: Array.from({ length: MAXP }, () => new THREE.Vector3(1, 1, 1)) },
      tg: { value: Array.from({ length: MAXP }, () => new THREE.Vector4(0.25, 0.5, 0.75, 0.5)) },
      rimCol: { value: Array.from({ length: MAXP }, () => new THREE.Vector3()) }, rimDir: { value: Array.from({ length: MAXP }, () => new THREE.Vector2(1, 0)) },
      pxSize: { value: Array.from({ length: MAXP }, () => new THREE.Vector2()) }, rimW: { value: new Array(MAXP).fill(4) }, alpha: { value: new Array(MAXP).fill(1) } };
    for (let i = 0; i < MAXP; i++) U['tP' + i] = { value: null };
    this.compQ = new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: COMP_FRAG, uniforms: U, depthTest: false, depthWrite: false }));
    this.blurQ = new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: BLUR_FRAG, uniforms: { tIn: { value: null }, dir: { value: new THREE.Vector2() }, w: { value: new Array(BLUR_TAPS + 1).fill(0) } }, depthTest: false, depthWrite: false }));
    this.blurFrom = 0;      // (minute 2) > 0: the background softening only applies beyond this distance (m)
    this.dmixQ = new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: DMIX_FRAG, uniforms: { tSharp: { value: null }, tBlur: { value: null }, tDepth: { value: null }, cNear: { value: 0.1 }, cFar: { value: 100 }, from: { value: 3 }, ramp: { value: 1 } }, depthTest: false, depthWrite: false }));
    this.downQ = new FullScreenQuad(new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: DOWN_FRAG, uniforms: { tIn: { value: null }, srcPx: { value: new THREE.Vector2(1 / IW, 1 / IH) } }, depthTest: false, depthWrite: false }));
    this.empty = new THREE.DataTexture(new Uint8Array(4), 1, 1); this.empty.needsUpdate = true;
    // selective bloom (three.js 'unreal bloom selective' idea): only objects on layer 2 (emissive parts) feed the bloom,
    // rendered at half resolution over a black, depth-only copy of the set so occluders still hide them
    this.selective = !!this.bloomOpt.selective;
    if (this.selective) { this.glowRT = new THREE.WebGLRenderTarget(IW >> 1, IH >> 1, { ...hf, samples: 0 }); this.black = new THREE.MeshBasicMaterial({ color: 0x000000, fog: false }); }
  }
  init(scene, camera) {
    this.gtao = new GTAOPass(scene, camera, this.IW, this.IH); this.gtao.normalMaterial.side = THREE.DoubleSide;
    // rtA shares the scene depth written by the AO normal pass, so the fx layer (flames, glows, sparks) can be drawn after
    // the AO with correct occlusion and is never darkened by the AO of whatever stands behind it
    this.rtA.depthTexture = this.gtao.depthTexture;
    // allocate both framebuffers now: three (re)uploads a shared depth texture the first time a target using it is bound,
    // which would wipe the AO pass depth on the very first frame
    const r0 = this.renderer; r0.setRenderTarget(this.rtA); r0.setRenderTarget(this.gtao.normalRenderTarget); r0.setRenderTarget(null);
    const a = this.aoOpt; this.gtao.updateGtaoMaterial({ radius: a.radius, distanceExponent: a.distanceExponent, thickness: a.thickness, scale: a.scale, samples: a.samples, distanceFallOff: 1.0 });
    this.gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16 });
    this.gtao.blendIntensity = a.blend;
    if (a.tint) {   // stylised AO like the Blender SURF group: occlusion pulls toward a cool shade colour instead of grey
      const bm = this.gtao.blendMaterial; bm.uniforms.aoTint = { value: new THREE.Color(a.tint) };
      bm.fragmentShader = 'uniform float intensity; uniform sampler2D tDiffuse; uniform vec3 aoTint; varying vec2 vUv;\nvoid main(){ vec4 t = texture2D(tDiffuse, vUv); gl_FragColor = vec4(mix(vec3(1.0), aoTint, intensity * (1.0 - t.r)), t.a); }';
      bm.needsUpdate = true; }
    const b = this.bloomOpt; this.bloom = this.selective ? new UnrealBloomPass(new THREE.Vector2(this.IW >> 1, this.IH >> 1), b.strength, b.radius, 0) : new UnrealBloomPass(new THREE.Vector2(this.IW, this.IH), b.strength, b.radius, b.threshold);
    if (b.factors) this.bloom.compositeMaterial.uniforms.bloomFactors.value = b.factors;   // per-mip weights (tight + medium + wide glow, like the Blender comp)
  }
  render(scene, fx, camera, puppets, bg) {
    const r = this.renderer; if (!this.gtao) this.init(scene, camera);
    r.shadowMap.autoUpdate = true; r.setRenderTarget(this.rtMain); r.autoClear = false; r.setClearColor(scene.userData.clear || '#000', 1); r.clear();
    if (bg) r.render(bg, camera); r.render(scene, camera); r.shadowMap.autoUpdate = false;   // shadow maps once per frame, not again for the AO / glow passes
    r.autoClear = true;
    // ambient occlusion (multiplies the lit image)  rtMain -> rtA
    this.gtao.render(r, this.rtA, this.rtMain);
    if (fx) { r.setRenderTarget(this.rtA); r.autoClear = false; r.render(fx, camera); r.autoClear = true; }
    // bloom: either everything above a threshold (adds onto rtA in place) or only the glow layer
    const gu0 = this.gradeQ.material.uniforms;
    if (this.selective) {
      const mask = camera.layers.mask; r.setRenderTarget(this.glowRT); r.setClearColor('#000', 1); r.clear(); r.autoClear = false;
      for (const s of [bg, scene]) if (s) { s.overrideMaterial = this.black; r.render(s, camera); s.overrideMaterial = null; }
      camera.layers.set(2); GLOWPASS.value = 1; for (const s of [bg, scene, fx]) if (s) r.render(s, camera); GLOWPASS.value = 0; r.autoClear = true; camera.layers.mask = mask;
      this.bloom.render(r, null, this.glowRT, 0, false); gu0.tBloom.value = this.bloom.renderTargetsHorizontal[0].texture; gu0.bloomK.value = 1;
    } else { this.bloom.render(r, null, this.rtA, 0, false); gu0.tBloom.value = this.empty; gu0.bloomK.value = 0; }
    // tone map + grade  rtA -> rtB
    const g = this.grade, gu = this.gradeQ.material.uniforms; gu.tIn.value = this.rtA.texture; gu.exposure.value = g.exposure; gu.sat.value = g.sat; gu.contrast.value = g.contrast;
    gu.vig.value = g.vig; gu.lift.value.set(...g.lift); gu.gain.value.set(...g.gain); gu.vigCol.value.set(...g.vigCol); gu.shadowTint.value.set(...(g.shadowTint || [0, 0, 0])); gu.toe.value = g.toe ?? 0.3; gu.tm.value = g.tm ?? 1; gu.highTint.value.set(...(g.highTint || [0, 0, 0]));
    r.setRenderTarget(this.rtB); this.gradeQ.render(r);
    // optional background softening (close-ups): Gaussian on the graded set, before the characters  rtB -> rtD -> rtB
    if (this.bgBlur > 0) {
      const sig = Math.max(0.3, this.bgBlur * (this.IW / 1920)), step = Math.max(1, (3 * sig) / BLUR_TAPS), bu = this.blurQ.material.uniforms; let sum = 0;
      for (let i = 0; i <= BLUR_TAPS; i++) { const v = Math.exp(-((i * step) ** 2) / (2 * sig * sig)); bu.w.value[i] = v; sum += i ? 2 * v : v; }
      for (let i = 0; i <= BLUR_TAPS; i++) bu.w.value[i] /= sum;
      bu.tIn.value = this.rtB.texture; bu.dir.value.set(step / this.IW, 0); r.setRenderTarget(this.rtD); this.blurQ.render(r);
      if (this.blurFrom > 0) {   // keep the sharp image in rtB, blur into rtC, mix by depth into rtD (the composite starts from rtD)
        bu.tIn.value = this.rtD.texture; bu.dir.value.set(0, step / this.IH); r.setRenderTarget(this.rtC); this.blurQ.render(r);
        const mu = this.dmixQ.material.uniforms; mu.tSharp.value = this.rtB.texture; mu.tBlur.value = this.rtC.texture; mu.tDepth.value = this.gtao.depthTexture;
        mu.cNear.value = camera.near; mu.cFar.value = camera.far; mu.from.value = this.blurFrom; mu.ramp.value = Math.max(0.2, this.blurFrom * 0.3);
        r.setRenderTarget(this.rtD); this.dmixQ.render(r);
      } else { bu.tIn.value = this.rtD.texture; bu.dir.value.set(0, step / this.IH); r.setRenderTarget(this.rtB); this.blurQ.render(r); }
    }
    // puppets composited with depth occlusion, far to near, MAXP per pass; then the overlays  rtB -> rtC <-> rtD
    const cu = this.compQ.material.uniforms; cu.tDepth.value = this.gtao.depthTexture; cu.cNear.value = camera.near; cu.cFar.value = camera.far;
    const ov = (this.overlays || []).map((o) => ({ tex: o.tex, rect: o.rect, dist: -1, tintA: [1, 1, 1], tintB: [1, 1, 1], rimCol: [0, 0, 0], rimDir: [1, 0], bw: 1, bh: 1, rimW: 0, alpha: o.alpha ?? 1 }));
    const list = [...(puppets ? puppets.active : []), ...ov], passes = Math.max(1, Math.ceil(list.length / MAXP));
    let src = this.bgBlur > 0 && this.blurFrom > 0 ? this.rtD : this.rtB, dst = this.rtC;
    for (let k = 0; k < passes; k++) {
      const part = list.slice(k * MAXP, (k + 1) * MAXP); cu.tIn.value = src.texture; cu.count.value = part.length;
      for (let i = 0; i < MAXP; i++) {
        const p = part[i]; cu['tP' + i].value = p ? p.tex : this.empty; if (!p) continue;
        cu.rect.value[i].set(...p.rect); cu.dist.value[i] = p.dist; cu.tintA.value[i].set(...p.tintA); cu.tintB.value[i].set(...p.tintB); cu.alpha.value[i] = p.alpha ?? 1; cu.tg.value[i].set(...(p.tg || [0.25, 0.5, 0.75, 0.5]));
        cu.rimCol.value[i].set(...p.rimCol); cu.rimDir.value[i].set(...p.rimDir); cu.pxSize.value[i].set(1 / p.bw, 1 / p.bh); cu.rimW.value[i] = p.rimW;
      }
      r.setRenderTarget(dst); this.compQ.render(r); src = dst; dst = dst === this.rtC ? this.rtD : this.rtC;
    }
    // downsample to the canvas
    this.downQ.material.uniforms.tIn.value = src.texture; r.setRenderTarget(null); this.downQ.render(r);
  }
}

// ---------------------------------------------------------------- 2D puppets from roverArt.js, projected from world spots
// (opening kit) merged with three-cliff-1911's upgradePuppets and three-town's skips:
//   no limit on the number of characters (the pipeline composites them in batches);
//   it.clock(t) -> the time the puppet animates at (default t);
//   it.state(T) -> { pos, rot (deg, clockwise on screen), pivot: [du, dv] (puppet units from the feet), hidden } for
//     moving / tipping characters; characters that are hidden, behind the camera or wholly outside the frame are skipped.
//   it.svg(list, T, size) -> svg string (default window.ROVER.puppets), so a set can draw a figure roverArt does not know.
export class Puppets {
  constructor(pipe) { this.pipe = pipe; this.items = []; this.active = []; }
  // spot: {who, pos:[x,y,z], h (world height of figure, m), o (puppet options or o(T)), light(T) -> {tintA, tintB, rimCol, rimToward:[x,y,z] world point}}
  add(spot) {
    const c = document.createElement('canvas'); const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.NoColorSpace; tex.generateMipmaps = false;
    tex.minFilter = THREE.LinearFilter; tex.magFilter = THREE.LinearFilter; tex.premultiplyAlpha = false;
    const it = Object.assign({ h: 1.5, o: {}, canvas: c, ctx: c.getContext('2d'), tex, img: new Image() }, spot); this.items.push(it); return it;
  }
  clear() { for (const it of this.items) it.tex.dispose(); this.items = []; this.active = []; }
  async update(t, cam) {
    const IW = this.pipe.IW, IH = this.pipe.IH, tanF = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
    cam.updateMatrixWorld(); const out = [];
    for (const it of this.items) {
      const T = it.clock ? it.clock(t) : t; if (it.state) Object.assign(it, it.state(T)); if (it.hidden) continue;
      const P = new THREE.Vector3(...it.pos), vz = P.clone().applyMatrix4(cam.matrixWorldInverse).z, dist = -vz; if (dist <= 0.1) continue;
      const n = P.clone().project(cam), sx = (n.x + 1) / 2 * IW, sy = (1 - n.y) / 2 * IH;
      const pxPerM = IH / (2 * tanF * dist), u = pxPerM * it.h / 5.6;
      // (minute 2) it.box = { w, h, foot } in puppet units overrides the drawing rectangle (a rider on a horse is wider and taller)
      const bxU = it.box || { w: 10, h: 9, foot: 0.7 }, rot = it.rot || 0, big = rot ? 1.6 : 1, bw = Math.ceil(bxU.w * u * big), bh = Math.ceil(bxU.h * u * big), footY = rot ? Math.ceil(bh * 0.6) : bh - Math.ceil(bxU.foot * u);
      const ox = Math.floor(sx - bw / 2), oy = Math.floor(sy - footY);
      if (ox > IW || oy > IH || ox + bw < 0 || oy + bh < 0) continue;   // wholly outside the frame
      const o = Object.assign({ noShadow: true }, typeof it.o === 'function' ? it.o(T) : it.o);
      const list = [{ who: it.who, x: sx - ox, y: sy - oy, u, o }], size = { w: bw, h: bh };
      let svg = it.svg ? it.svg(list, T, size) : window.ROVER.puppets(list, T, size);
      // (minute 1, part 2) close framings (a hand, a pocket): rasterise only the part of the figure inside the frame, so
      // a figure many frames tall costs no more than one frame of pixels
      let cx = 0, cy = 0, cw = bw, ch = bh;
      if (!rot) { const x0 = Math.max(0, -ox), y0 = Math.max(0, -oy), x1 = Math.min(bw, IW - ox), y1 = Math.min(bh, IH - oy);
        if ((x1 - x0) * (y1 - y0) < 0.8 * bw * bh) { cx = x0; cy = y0; cw = x1 - x0; ch = y1 - y0;
          svg = svg.replace(/viewBox="0 0 [\d.]+ [\d.]+" width="[\d.]+" height="[\d.]+"/, `viewBox="${cx} ${cy} ${cw} ${ch}" width="${cw}" height="${ch}"`); } }
      if (cw <= 0 || ch <= 0) continue;   // (round 9) a figure just touching the frame edge (a walker before it enters): nothing to draw
      if (it.canvas.width !== cw || it.canvas.height !== ch) { it.canvas.width = cw; it.canvas.height = ch; it.tex.dispose(); it.tex.image = it.canvas; }
      // a figure whose drawing is the same as on the last frame (a held pose under a still camera) keeps its texture
      const key = svg + '|' + cw + '|' + ch + '|' + rot + '|' + (it.soft || 0) + '|' + (it.pivot || '');
      const same = key === it.drawn; it.drawn = key;
      if (!same) { it.img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); await it.img.decode(); }
      const c = it.ctx; if (!same) c.clearRect(0, 0, cw, ch);
      if (same) { /* nothing to redraw */ }
      else if (rot) { const pv = it.pivot || [0, 0], px = sx - ox + pv[0] * u, py = sy - oy + pv[1] * u; c.save(); c.translate(px, py); c.rotate((rot * Math.PI) / 180); c.translate(-px, -py); c.drawImage(it.img, 0, 0, bw, bh); c.restore(); }
      else { if (it.soft) c.filter = `blur(${((it.soft * IH) / 1080).toFixed(2)}px)`; c.drawImage(it.img, 0, 0, cw, ch); c.filter = 'none'; }   // (round 6) it.soft: a background extra, blurred like the set behind it
      if (!same) it.tex.needsUpdate = true;
      const L = it.light ? Object.assign({}, it.light(T)) : {}; if (Q.get('rimdbg')) L.rimCol = [1.5, 0, 0];
      // (round 10) the tint line, in drawing pixels then in the drawn rectangle's uv (a crop keeps the whole figure's line):
      // across the card's middle half by default; L.tintDir = [dx, dy] (screen, y down: from the tintA side toward the tintB
      // side, e.g. toward a fire) with L.tintSpan (u, half length, 2.2) centred on the chest (L.tintAtU u above the feet)
      let g0 = [0.25 * bw, (sy - oy) - 2.6 * u], g1 = [0.75 * bw, g0[1]];
      if (L.tintDir && !rot) { const m = Math.hypot(L.tintDir[0], L.tintDir[1]) || 1, dx = L.tintDir[0] / m, dy = L.tintDir[1] / m, sp = (L.tintSpan ?? 2.2) * u, C = [sx - ox, (sy - oy) - (L.tintAtU ?? 2.6) * u];
        g0 = [C[0] - dx * sp, C[1] - dy * sp]; g1 = [C[0] + dx * sp, C[1] + dy * sp]; }
      const tUV = (q) => [(q[0] - cx) / cw, (cy + ch - q[1]) / ch], tg = [...tUV(g0), ...tUV(g1)];
      let rimDir = [1, 0];
      if (L.rimToward) { const q = new THREE.Vector3(...L.rimToward).project(cam); const dx = (q.x + 1) / 2 * IW - sx, dy = (1 - q.y) / 2 * IH - (sy - u * 3); const m = Math.hypot(dx, dy) || 1; rimDir = [dx / m, -dy / m]; }
      // (round 7) it.zBias (m): the card is depth-tested as if that much nearer the lens (a rider's torso card sits on the
      // horse's centre plane: the bias keeps the neck behind the hands while the 3D near thigh still covers the seat)
      out.push({ tex: it.tex, dist: dist - (it.zBias || 0), bw: cw, bh: ch, rect: [(ox + cx) / IW, 1 - (oy + cy + ch) / IH, cw / IW, ch / IH], tintA: L.tintA || [1, 1, 1], tintB: L.tintB || [1, 1, 1], tg,
        rimCol: L.rimCol || [0, 0, 0], rimDir, rimW: L.rimW ?? Math.max(2, u * 0.09 * (L.rimK ?? 1)), u, sx, sy, who: it.who });
    }
    out.sort((a, b) => b.dist - a.dist); this.active = out; return out;
  }
}

// ---------------------------------------------------------------- camera move at constant speed
// shot: {pos, look, fov, vel:[...] m/s, lookVel, orbit:{center, w (rad/s)}}
// ---------------------------------------------------------------- shots: FRONTAL by default (owner rule)
// The channel's camera is a stage camera: parallel to the picture plane, at eye height, little or no tilt, a moderate lens,
// characters facing us. Hero and clip shots should come from frontalShot(); its only moves are a sideways truck or a gentle
// push-in. A high diagonal view is allowed for an alt shot only and must be marked { diagonal: true }.
//   frontalShot({ center: [x, y, z],   // three.js point on the ground at the middle of the action (where the cast stands)
//                 width: 7,            // metres of stage across the frame at that depth
//                 eye: 1.45, lens: 35, // camera height above center.y (m); focal length on a 36 mm sensor (28-40 mm)
//                 tilt: 2,             // degrees down; keep within 0-5
//                 facing: 0,           // yaw of the stage's front (radians); 0 = camera looks along -z
//                 move: { type: 'truck' | 'push', pxPerSec: 23, dir: 1 }, dur: 4, W: 1920, H: 1080 })
export function frontalShot({ center, width = 7, eye = 1.45, lens = 35, tilt = 2, facing = 0, move = null, dur = 4, W = 1920, H = 1080 }) {
  const th = Math.atan(18 / lens), d = (width / 2) / Math.tan(th), vfov = (2 * Math.atan(Math.tan(th) * (H / W)) * 180) / Math.PI;
  const c = new THREE.Vector3(...center), n = new THREE.Vector3(Math.sin(facing), 0, Math.cos(facing)), r = new THREE.Vector3(Math.cos(facing), 0, -Math.sin(facing));
  const pos = c.clone().addScaledVector(n, d); pos.y += eye;
  const look = c.clone(); look.y += eye - d * Math.tan((tilt * Math.PI) / 180);
  const shot = { pos: pos.toArray(), look: look.toArray(), fov: vfov, dur, frontal: true, facing };
  if (move) {
    const px = move.pxPerSec ?? 23, s = move.dir ?? 1;
    // push: frame edge moves ~px/s, or (opening kit) move.rate = fraction of the camera distance per second (0.0125 = 1.25 %/s); dir -1 = pull out
    if (move.type === 'push') { const v = n.clone().multiplyScalar(move.rate != null ? -s * move.rate * d : (-s * px * 2 * d) / W); shot.vel = v.toArray(); }
    else { const v = r.clone().multiplyScalar((s * px * width) / W); shot.vel = v.toArray(); shot.lookVel = v.toArray(); }   // stage plane moves px/s
  }
  return shot;
}
// warns when a shot not marked { diagonal: true } breaks the frontal rule (pitch > 6 deg, or > 12 deg off the stage normal)
export function checkShotStyle(name, shot) {
  if (shot.diagonal) return [];
  const p = new THREE.Vector3(...shot.pos), l = new THREE.Vector3(...shot.look), dir = l.sub(p).normalize(), out = [];
  const pitch = (Math.asin(dir.y) * 180) / Math.PI, f = shot.facing || 0;
  const yawN = ((((Math.atan2(-dir.x, -dir.z) - f) * 180) / Math.PI + 540) % 360) - 180;
  if (Math.abs(pitch) > 6) out.push(`shot ${name} is not frontal: pitch ${pitch.toFixed(1)} deg (keep within 6; mark alt views { diagonal: true })`);
  if (Math.abs(yawN) > 12) out.push(`shot ${name} is not frontal: ${yawN.toFixed(1)} deg off the stage normal (keep within 12)`);
  if (shot.fov && (shot.fov < 22 || shot.fov > 45)) out.push(`shot ${name}: vertical fov ${shot.fov.toFixed(1)} deg is outside the moderate-lens range 22-45`);
  return out;
}

export function placeCamera(cam, shot, t) {
  const p = new THREE.Vector3(...shot.pos), l = new THREE.Vector3(...shot.look);
  if (shot.vel) p.addScaledVector(new THREE.Vector3(...shot.vel), t);
  if (shot.lookVel) l.addScaledVector(new THREE.Vector3(...shot.lookVel), t);
  if (shot.orbit) { const c = new THREE.Vector3(...shot.orbit.center), a = shot.orbit.w * t, d = p.clone().sub(c); d.applyAxisAngle(new THREE.Vector3(0, 1, 0), a); p.copy(c).add(d); }
  cam.fov = shot.fov || 34; cam.position.copy(p); cam.lookAt(l); if (shot.roll) cam.rotateZ(shot.roll); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
}

// ---------------------------------------------------------------- page contract
export function boot({ build, shots, W, H, SS, pipeOpt, far = 400 }) {
  const shotName = Q.get('shot') || 'hero';
  W = +(Q.get('w') || W || 1920); H = +(Q.get('h') || H || 1080); SS = +(Q.get('ss') || SS || 2);
  const pipe = new Pipeline(Object.assign({ W, H, SS }, pipeOpt || {}));
  const scene = new THREE.Scene(), fx = new THREE.Scene(), bg = new THREE.Scene(), cam = new THREE.PerspectiveCamera(34, W / H, 0.1, far);
  const puppets = new Puppets(pipe);
  const world = build({ scene, fx, bg, cam, pipe, puppets, shotName });
  const shot = shots[shotName];
  window.renderFrame = async (t) => {
    const t0 = performance.now();
    placeCamera(cam, shot, t); if (world.update) world.update(t, cam, shot);
    await puppets.update(t, cam);
    const t1 = performance.now(); pipe.render(scene, fx, cam, puppets, bg);
    const gl = pipe.renderer.getContext(); const px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    window.lastTiming = { puppets: t1 - t0, gl: performance.now() - t1 }; return window.lastTiming;
  };
  window.shotInfo = { name: shotName, W, H, SS, dur: shot.dur || 4, diagonal: !!shot.diagonal };
  // a moving shot is checked at 5 instants over its duration (start, quarters, end): the screen-space test depends on the camera
  const moving = !!(shot.vel || shot.lookVel || shot.orbit), ts = moving ? [0, 0.25, 0.5, 0.75, 1].map((k) => k * (shot.dur || 4)) : [0], seen = new Set(), rep = [];
  for (const t of ts) { placeCamera(cam, shot, t); for (const s of checkClipping(scene, puppets, { camera: cam, quiet: true })) if (!seen.has(s)) { seen.add(s); rep.push(moving ? `t=${t.toFixed(1)}s ${s}` : s); } }
  if (rep.length) console.warn('clipping:\n' + rep.join('\n'));
  placeCamera(cam, shot, 0); window.clipReport = rep;
  window.shotReport = checkShotStyle(shotName, shot); window.shotReport.forEach((s) => console.warn('shot style: ' + s));
  window.ready = true;
}

// ---------------------------------------------------------------- clipping guard
// Props are registered as lists of oriented boxes (three.js OBB, one per part). checkClipping() then reports
//   1. prop vs prop interpenetration deeper than tol, unless the pair is declared: a.restsOn includes b (or the
//      reverse), both share a group, or both are foliage (bush under a pine);
//   2. any registered prop inside a character's reserved footprint: a disc of r = 0.45 m around the feet, plus a
//      second disc pushed toward the side of an extended arm;
//   3. with a camera: props that overlap a character on screen while their depth range crosses the character's depth
//      band (they would read as the body passing through them).
// registerProp(scene, name, objectOrObbList, { restsOn, group, kind: 'solid' | 'foliage' | 'decor' | 'shell' })
//   'shell' = room architecture (walls, ceiling, gallery): shell pieces may meet each other and are skipped by the depth test,
//   but props against them still need restsOn and characters' footprints must stay clear of them.
//   objectOrObbList: any Object3D (one OBB per mesh from its geometry bounding box and world matrix) or an array of OBB.
export { OBB };
// (opening kit) aim / aimLow / hold / carry added: a gun arm reaches ~0.45 m sideways
const ARM_EXT = { present: 0.25, point: 0.3, wave: 0.2, out: 0.3, reach: 0.3, hip: 0.12, up: 0.1, aim: 0.45, aimLow: 0.35, aimUp: 0.15, hold: 0.15, carry: 0.1, shakeUp: 0.25, shakeDn: 0.25,
  shrugBig: 0.3, offer: 0.3, wide: 0.42, head: 0.15, scratch: 0.1, fingerUp: 0.15, show: 0.3, shrug: 0.2, pointUp: 0.3 };   // (round 8) the new acting poses
// widest arm pose a character takes over the whole shot: o.arms plus every act keyframe (L / R keys)
function armsOf(o) { const a = Object.assign({}, o.arms || {}), ext = (k) => ARM_EXT[a[k]] || 0;
  for (const kf of o.act || []) for (const k of ['L', 'R']) if (kf[k] && (ARM_EXT[kf[k]] || 0) > ext(k)) a[k] = kf[k];
  return a; }
function obbCorners(o) { const out = []; for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) out.push(new THREE.Vector3(sx * o.halfSize.x, sy * o.halfSize.y, sz * o.halfSize.z).applyMatrix3(o.rotation).add(o.center)); return out; }
export function registerProp(scene, name, src, opt = {}) {
  const list = (scene.userData.clip ||= []); let obbs;
  if (Array.isArray(src)) obbs = src;
  else { obbs = []; src.updateMatrixWorld(true); src.traverse((m) => { if (!m.isMesh || !m.geometry || m.isInstancedMesh) return; if (!m.geometry.boundingBox) m.geometry.computeBoundingBox(); obbs.push(new OBB().fromBox3(m.geometry.boundingBox).applyMatrix4(m.matrixWorld)); }); }
  if (!obbs.length) return null;
  const box = new THREE.Box3(); for (const o of obbs) for (const p of obbCorners(o)) box.expandByPoint(p);
  const it = { name, obbs, box, restsOn: [].concat(opt.restsOn || []), group: opt.group || null, kind: opt.kind || 'solid' }; list.push(it); return it;
}
// deepest horizontal intrusion of an OBB list into a vertical cylinder (x, z, radius r, from y0 to y1); 0 if none
export function cylinderIntrusion(obbs, x, z, r, y0 = 0.02, y1 = 1.8) {
  let worst = 0; const q = new THREE.Vector3(), c = new THREE.Vector3();
  for (const o of obbs) for (let y = y0; y <= y1 + 1e-6; y += 0.1) {
    q.set(x, y, z); o.clampPoint(q, c); if (c.y < y0 - 0.01 || c.y > y1 + 0.01) continue;
    const d = Math.hypot(c.x - x, c.z - z); if (d < r) worst = Math.max(worst, r - d);
  }
  return worst;
}
export function characterFootprints(puppets, camera = null, t = 0) {
  const side = new THREE.Vector3(1, 0, 0);
  if (camera) { camera.updateMatrixWorld(); side.setFromMatrixColumn(camera.matrixWorld, 0); side.y = 0; side.normalize(); }
  return (puppets ? puppets.items : []).filter((it) => !it.hidden && !it.noClip).map((it) => {
    const T = it.clock ? it.clock(t) : t, o = typeof it.o === 'function' ? it.o(T) : it.o || {}, arms = armsOf(o), [x, y, z] = it.pos, sc = Math.max(0.7, (it.h || 1.6) / 1.6), rr = it.footR ?? 0.45 * sc;   // (round 9) it.footR: a hen's small footprint
    const discs = [[x, z, rr]];
    for (const [k, sg] of [['R', 1], ['L', -1]]) { const e = (ARM_EXT[arms[k]] || 0) * sc; if (e) discs.push([x + side.x * sg * e, z + side.z * sg * e, rr]); }
    // (minute 2) it.discs: extra footprint discs [dx, dz, r] (three.js offsets from the feet), e.g. a horse's length;
    // it.halfW: [left, right] half widths (m) of the body rectangle used by the depth test; it.touch: prop names this
    // character is meant to touch (the sheriff tied to his chair), skipped by its footprint and depth tests
    for (const [dx, dz, r] of it.discs || []) discs.push([x + dx, z + dz, r]);
    const arm = [(ARM_EXT[arms.L] || 0) * sc, (ARM_EXT[arms.R] || 0) * sc]; if (it.halfW) { arm[0] = Math.max(arm[0], it.halfW[0] - 0.3); arm[1] = Math.max(arm[1], it.halfW[1] - 0.3); }
    return { who: it.who, pos: [x, y, z], h: it.boxH || it.h || 1.6, discs, arm, touch: it.touch || [] };
  });
}
// inward planes of the view frustum through a screen quad (camera position C, quad corners in order)
function frustumPlanes(C, q) {
  const cen = q.reduce((a, p) => a.add(p), new THREE.Vector3()).multiplyScalar(1 / q.length);
  return q.map((p, i) => { const n = p.clone().sub(C).cross(q[(i + 1) % q.length].clone().sub(C)).normalize(); if (n.dot(cen.clone().sub(C)) < 0) n.negate(); return { n, C }; });
}
// faces of an OBB (or of an octagonal prism around its third axis when obb.round), as polygons
function obbFaces(o) {
  const R = o.rotation.elements, ax = [0, 1, 2].map((k) => new THREE.Vector3(R[k * 3], R[k * 3 + 1], R[k * 3 + 2])), h = o.halfSize;
  const P = (a, b, c) => o.center.clone().addScaledVector(ax[0], a).addScaledVector(ax[1], b).addScaledVector(ax[2], c);
  if (o.round) {
    const k = 1 / Math.cos(Math.PI / 8), ring = (z) => Array.from({ length: 8 }, (_, i) => { const t = (i + 0.5) * Math.PI / 4; return P(Math.cos(t) * h.x * k, Math.sin(t) * h.y * k, z); });
    const A = ring(-h.z), B = ring(h.z); return [A, B, ...A.map((p, i) => [p, A[(i + 1) % 8], B[(i + 1) % 8], B[i]])];
  }
  const c = (sx, sy, sz) => P(sx * h.x, sy * h.y, sz * h.z), F = [];
  for (const s of [-1, 1]) { F.push([c(s, -1, -1), c(s, 1, -1), c(s, 1, 1), c(s, -1, 1)], [c(-1, s, -1), c(1, s, -1), c(1, s, 1), c(-1, s, 1)], [c(-1, -1, s), c(1, -1, s), c(1, 1, s), c(-1, 1, s)]); }
  return F;
}
// depth range (camera space) of the part of an OBB inside a set of inward planes; null if nothing is inside
function clippedDepth(o, planes, inv) {
  let lo = Infinity, hi = -Infinity;
  for (let poly of obbFaces(o)) {
    for (const { n, C } of planes) {
      const out = [], sd = poly.map((p) => n.dot(p.clone().sub(C)));
      for (let i = 0; i < poly.length; i++) { const j = (i + 1) % poly.length, a = poly[i], b = poly[j], da = sd[i], db = sd[j];
        if (da >= 0) out.push(a); if ((da >= 0) !== (db >= 0)) out.push(a.clone().lerp(b, da / (da - db))); }
      poly = out; if (!poly.length) break;
    }
    for (const p of poly) { const z = -p.clone().applyMatrix4(inv).z; lo = Math.min(lo, z); hi = Math.max(hi, z); }
  }
  return hi > -Infinity ? [lo, hi] : null;
}
export function checkClipping(scene, puppets, { tol = 0.015, camera = null, band = [0.3, 0.15], quiet = false, t = 0 } = {}) {
  const items = scene.userData.clip || [], out = [], shrink = (o) => new OBB(o.center, o.halfSize.clone().subScalar(tol).max(new THREE.Vector3(5e-4, 5e-4, 5e-4)), o.rotation);
  // allowed contact: restsOn either way, same group, two non-solid items (foliage / decor), or two pieces of the room shell (walls, ceiling, gallery)
  const declared = (a, b) => a.restsOn.includes(b.name) || b.restsOn.includes(a.name) || (a.group && a.group === b.group) || (a.kind !== 'solid' && a.kind !== 'shell' && b.kind !== 'solid' && b.kind !== 'shell') || (a.kind === 'shell' && b.kind === 'shell');
  // 1. prop vs prop
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const a = items[i], b = items[j]; if (!a.box.intersectsBox(b.box) || declared(a, b)) continue;
    // parts that lie entirely under the ground surface (scene.userData.groundAt(x, z), default y = 0) cannot be seen: skip them
    const gAt = scene.userData.groundAt || (() => 0), above = (o) => { const cs = obbCorners(o); return cs.some((p) => p.y > gAt(p.x, p.z) + 0.01); };
    let hit = null; const bb = b.obbs.filter(above).map(shrink);
    outer: for (const oa of a.obbs) { if (!above(oa)) continue; const sa = shrink(oa); for (const ob of bb) if (sa.intersectsOBB(ob)) { hit = sa.center; break outer; } }
    if (hit) out.push(`prop/prop  ${a.name} x ${b.name}  near (${hit.x.toFixed(2)}, ${hit.y.toFixed(2)}, ${hit.z.toFixed(2)})`);
  }
  // 2. character footprints
  const feet = characterFootprints(puppets, camera, t);
  for (const f of feet) for (const it of items) {
    if (f.touch.includes(it.name)) continue;
    let worst = 0; for (const [x, z, r] of f.discs) worst = Math.max(worst, cylinderIntrusion(it.obbs, x, z, r, 0.02, f.h));
    if (worst > tol) out.push(`footprint  ${f.who} x ${it.name}  intrudes ${worst.toFixed(2)} m`);
  }
  // 3. depth straddle on screen: the part of each prop that lies inside the character's screen rectangle (exact: the
  //    prop's box, or an octagonal prism for round parts, clipped to the rectangle's view frustum) must not reach the
  //    character's depth band [d - band0, d + band1]; otherwise it reads as the body passing through it
  if (camera) {
    camera.updateMatrixWorld(); const inv = camera.matrixWorldInverse, Cp = camera.position.clone();
    const side = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
    for (const f of feet) {
      const P = new THREE.Vector3(...f.pos), wL = 0.3 + f.arm[0], wR = 0.3 + f.arm[1], d = -P.clone().applyMatrix4(inv).z;
      const bl = P.clone().addScaledVector(side, -wL), br = P.clone().addScaledVector(side, wR), tl = bl.clone().setY(P.y + f.h), tr = br.clone().setY(P.y + f.h);
      // (from three-cliff-1911) a character behind the camera or wholly outside the frame cannot be seen crossing anything
      if (d <= camera.near) continue;
      { const ns = [bl, br, tr, tl].map((p) => p.clone().project(camera)); if (Math.max(...ns.map((n) => n.x)) < -1 || Math.min(...ns.map((n) => n.x)) > 1 || Math.max(...ns.map((n) => n.y)) < -1 || Math.min(...ns.map((n) => n.y)) > 1) continue; }
      const planes = frustumPlanes(Cp, [bl, br, tr, tl]);
      for (const it of items) { if (it.kind === 'decor' || it.kind === 'shell' || f.touch.includes(it.name)) continue;   // walls / ceiling surround everyone: footprints still apply
        let lo = Infinity, hi = -Infinity;
        for (const o of it.obbs) { const r = clippedDepth(o, planes, inv); if (r) { lo = Math.min(lo, r[0]); hi = Math.max(hi, r[1]); } }
        if (hi > -Infinity && lo < d + band[1] && hi > d - band[0]) out.push(`depth      ${f.who} x ${it.name}  part in front of / behind the body spans ${lo.toFixed(2)}..${hi.toFixed(2)} m vs character at ${d.toFixed(2)} m`);
      }
    }
  }
  if (!items.length) out.push('no props registered (registerProp or lowpoly World.bake): nothing was checked');
  if (out.length && !quiet) console.warn('clipping:\n' + out.join('\n'));
  return out;
}
// (opening kit) nothing floating: every registered prop that does not declare a support (restsOn / group) must reach
// down to the ground (scene.userData.groundAt) somewhere under its footprint, within `gap` metres.
export function floatCheck(scene, { gap = 0.04 } = {}) {
  const gAt = scene.userData.groundAt || (() => 0), out = [];
  for (const it of scene.userData.clip || []) {
    if (it.restsOn.length || it.group || it.kind === 'decor' || it.noFloat) continue;
    const b = it.box, pts = [[b.min.x, b.min.z], [b.max.x, b.min.z], [b.min.x, b.max.z], [b.max.x, b.max.z], [(b.min.x + b.max.x) / 2, (b.min.z + b.max.z) / 2]];
    const gMax = Math.max(...pts.map(([x, z]) => gAt(x, z)));
    if (b.min.y > gMax + gap) out.push(`float      ${it.name} hangs ${(b.min.y - gMax).toFixed(2)} m above the ground`);
  }
  return out;
}