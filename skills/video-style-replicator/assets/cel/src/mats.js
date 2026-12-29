// mats.js - the ink-and-paint material. One shader for sets (cel), people and things (fig) and unlit paint (flat); its twin draws the thick outline (hull).
// All colours are sRGB numbers as written ("paint space"): what a writer types is what the screen shows. Second output gLine = normal, id, strengths -> lens.js draws thin lines and the rim from it.
import * as THREE from 'three';
const v3 = (x = 0, y = 0, z = 0) => ({ value: new THREE.Vector3(x, y, z) }), n1 = x => ({ value: x });
// width of the ink line in pixels of a 1080p picture, s = pixels per metre: 3.2 % of the width of a grown head, as measured (STYLE.md); a face larger than the picture gets less again
// width of the outline on the screen, s = pixels per metre there. look.json `line: { k: 1 }` makes all of it thinner or thicker
const WIDE = Math.max(0, ((((globalThis.TOON || {}).look || {}).line || {}).k) ?? 1).toFixed(3);
export const LINEW = 'float lineW(float s){ return ' + WIDE + '*max(s < 300. ? 4.*pow(s/300., .6) : min(.0133*s, 19.5)*mix(1., .57, smoothstep(2200., 3800., s)), 1.6); }';
export const rgb = c => { if (Array.isArray(c)) return c; const k = new THREE.Color(c).convertLinearToSRGB(); return [k.r, k.g, k.b]; };
// numbers of the picture, shared by every material
export const U = { uT: n1(0), uSun: v3(.5, .7, .5), uSunC: v3(1, 1, 1), uLav: v3(.72, .64, .88), uLavT: v3(1, 1, 1), uHaze: v3(1, 1, 1), uHz: { value: new THREE.Vector3(20, 900, 0) }, uDim: v3(), uDimK: { value: new THREE.Vector2(0, .35) }, uDap: { value: new THREE.Vector4(0, 9, .6, 0) }, uInk: n1(0), uInkA: v3(1, .95, .84), uInkB: v3(.08, .07, .2),
  uCamP: v3(), uNear: { value: new THREE.Vector4(0, 0, 0, 1) }, uFar: { value: new THREE.Vector4(0, 0, 0, 1) }, uTex: { value: new THREE.Vector2(.003, .02) }, uPx: { value: new THREE.Vector2(1920, 1080) }, uLW: n1(1), uWetK: n1(1) };
const HEAD = `uniform float uT, uInk, uLW; uniform vec3 uSun, uSunC, uLav, uLavT, uHaze, uHz, uDim, uInkA, uInkB, uCamP; uniform vec2 uDimK, uTex, uPx; uniform vec4 uDap, uNear, uFar;`;
const NOISE = `float h31(vec3 p){ p = fract(p*.1031); p += dot(p, p.zyx + 31.32); return fract((p.x+p.y)*p.z); }
float vno(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(mix(h31(i), h31(i+vec3(1,0,0)), f.x), mix(h31(i+vec3(0,1,0)), h31(i+vec3(1,1,0)), f.x), f.y), mix(mix(h31(i+vec3(0,0,1)), h31(i+vec3(1,0,1)), f.x), mix(h31(i+vec3(0,1,1)), h31(i+vec3(1,1,1)), f.x), f.y), f.z); }
vec3 toS(vec3 c){ return mix(c*12.92, 1.055*pow(max(c, 0.), vec3(1./2.4)) - .055, step(.0031308, c)); }`;
// air, dimming, ink: what happens to every colour at the end, also to the writers' own shaders
const AIR = `vec3 airy(vec3 c, float d, float hz, float dk){ float k = pow(clamp((d-uHz.x)/(uHz.y-uHz.x), 0., 1.), .7)*uHz.z*hz; c = mix(c, uHaze, k); float l = dot(c, vec3(.3,.59,.11)); return mix(c, uDim*(.45 + 1.5*l) + c*.10, uDimK.x*dk); }`;

const VERT = `#define IN_VERT
${HEAD}
#include <common>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
attribute vec3 nS; attribute float gid;
#ifdef LINEK
attribute float lineK;
#endif
#ifdef SHADES
attribute vec3 shade; varying vec3 vSh;
#endif
varying vec3 vW, vO, vN; varying vec2 vUv; flat varying float vId;
#if defined(USE_COLOR) || defined(USE_COLOR_ALPHA) || defined(USE_INSTANCING_COLOR)
#define TINT
varying vec3 vC;
#endif
uniform float uLine, uBack, uRad, uHead;
${LINEW}
${NOISE}
/*PARS*/
void main(){
  vUv = uv; vec3 objectNormal = normal;
  #ifdef HULL
  if(dot(nS, nS) > .01) objectNormal = nS;
  #endif
  #include <morphnormal_vertex>
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  vec3 transformed = position;
  #include <morphtarget_vertex>
  #include <skinning_vertex>
  /*VERT*/
  mat4 mW = modelMatrix;
  #ifdef USE_INSTANCING
  mW = modelMatrix*instanceMatrix;
  #endif
  #ifdef TINT
  vC = vec3(1.);
  #if defined(USE_COLOR) || defined(USE_COLOR_ALPHA)
  vC *= color.rgb;
  #endif
  #ifdef USE_INSTANCING_COLOR
  vC *= instanceColor.rgb;
  #endif
  #endif
  #ifdef SHADES
  vSh = shade;
  #endif
  vec3 w = (mW*vec4(transformed, 1.)).xyz, w0 = mW[3].xyz; vO = position;
  /*VERTW*/
  mat3 m3 = mat3(mW); vec3 q = vec3(dot(m3[0], m3[0]), dot(m3[1], m3[1]), dot(m3[2], m3[2])); vN = m3*(objectNormal/max(q, vec3(1e-9))); vW = w;
  vId = fract(sin(mod(gid, 6283.)*12.9898 + dot(w0, vec3(.713, .371, .539)))*43758.5453);
  mat4 PV = projectionMatrix*viewMatrix; gl_Position = PV*vec4(w, 1.);
  #ifdef HULL
  #ifdef LINEK
  #define LK lineK
  #else
  #define LK 1.
  #endif
  { vec3 nn = normalize(vN); float cw = max(gl_Position.w, .02), s = projectionMatrix[1][1]*uPx.y*.5/cw; float l0 = lineW(s), px = min(uLine*uLW*max(l0*uHead, min(l0, 3.2)), 24.)*LK; px = min(px, max(1.1, uRad*sqrt(max(q.x, max(q.y, q.z)))*2.*s*.085));                  // a pebble does not get the line of a man
    
    vec4 c2 = PV*vec4(w + nn*.002*cw, 1.); vec2 dd = (c2.xy/max(c2.w, .02) - gl_Position.xy/cw)*uPx; float L = length(dd); dd = L > 1e-6 ? dd/L : vec2(0.);
    gl_Position.xy += dd*px*2./uPx*cw; float b = (.0012*cw + uBack*px/s), z2 = cw + b; gl_Position.z = (projectionMatrix[2][2]*(-z2) + projectionMatrix[3][2])/z2*cw; }
  #endif
}`;
const FRAG = `#define IN_FRAG
${HEAD}
#include <packing>
layout(location = 1) out highp vec4 gLine;
varying vec3 vW, vO, vN; varying vec2 vUv; flat varying float vId;
uniform vec3 uC, uS, uThC, uFtC, uLineC; uniform float uEdge, uWob, uThA, uMot, uMotS, uFtH, uFtK, uInner, uRimS, uA, uHzK, uDk, uFig, uGlow, uKeep, uInkL, uQuiet, uCon, uWet, uWetK; uniform mat3 uMapM;
#if defined(USE_COLOR) || defined(USE_COLOR_ALPHA) || defined(USE_INSTANCING_COLOR)
#define TINT
varying vec3 vC;
#endif
#ifdef SHADES
varying vec3 vSh;
#endif
#ifdef MAP
uniform sampler2D map;
#endif
#ifdef MAPS
uniform sampler2D mapShade;
#endif
${NOISE}
${AIR}
#if defined(LIT) && NUM_DIR_LIGHT_SHADOWS > 1
uniform sampler2D directionalShadowMap[NUM_DIR_LIGHT_SHADOWS]; uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS]; uniform bool receiveShadow;
float sh1(sampler2D m, mat4 M, vec3 p, float b){ vec4 c = M*vec4(p, 1.); c.xyz /= c.w; if(any(lessThan(c.xyz, vec3(.002))) || any(greaterThan(c.xyz, vec3(.998)))) return 1.; vec2 z = vec2(textureSize(m, 0)), q = c.xy*z - .5, f = fract(q); ivec2 i = ivec2(floor(q)); float d = c.z - b; vec4 o = vec4(step(d, unpackRGBAToDepth(texelFetch(m, i, 0))), step(d, unpackRGBAToDepth(texelFetch(m, i + ivec2(1, 0), 0))), step(d, unpackRGBAToDepth(texelFetch(m, i + ivec2(0, 1), 0))), step(d, unpackRGBAToDepth(texelFetch(m, i + ivec2(1, 1), 0)))); float k = mix(mix(o.x, o.y, f.x), mix(o.z, o.w, f.x), f.y); return smoothstep(.15, .85, k); }
// a coarse facet that already turns away while the smooth normal is still in the light would throw a jagged shadow on itself: such points ask a little outside the surface
float thrown(vec3 N){ if(!receiveShadow) return 1.; vec3 Ng = cross(dFdx(vW), dFdy(vW)); float gl = length(Ng); Ng = gl > 1e-12 ? Ng/gl : N; if(dot(Ng, N) < 0.) Ng = -Ng; float ga = dot(Ng, uSun), lift = ga < .16 ? clamp(dot(N, uSun) - ga, 0., 1.)*.35 : 0.;
  if(distance(vW, uNear.xyz) < uNear.w) return sh1(directionalShadowMap[0], directionalShadowMatrix[0], vW + N*(uTex.x*1.2 + lift), .00012); if(distance(vW, uFar.xyz) < uFar.w) return sh1(directionalShadowMap[1], directionalShadowMatrix[1], vW + N*(uTex.y*1.2 + lift), .0002); return 1.; }
#else
float thrown(vec3 N){ return 1.; }
#endif
/*PARS*/
void main(){
  #ifdef HULL
    float dH = distance(vW, uCamP); gl_FragColor = vec4(mix(airy(uLineC, dH, uHzK*.85, uDk*uDimK.y), uInkL > .5 ? uInkB : uInkA, uInk), 0.); gLine = vec4(.5, .5, 1., 0.);
  #else
  float alpha = uA; vec3 mp = vec3(1.);
  #ifdef MAP
    vec4 tx = texture2D(map, (uMapM*vec3(vUv, 1.)).xy); mp = toS(tx.rgb);
    #ifdef CUT
      if(tx.a < CUT) discard;
    #else
      #ifdef SEE
      alpha *= tx.a; if(alpha < .004) discard;
      #endif
    #endif
  #endif
  #ifdef TINT
    vec3 vc = toS(vC);
  #else
    vec3 vc = vec3(1.);
  #endif
  vec3 base = uC*vc*mp, N = normalize(vN); if(!gl_FrontFacing) N = -N; float d = distance(vW, uCamP), lit = 1., nl = 1.;
  #ifdef MOTT
    vec3 mp3 = vO/uMotS; float w1 = vno(mp3*2.3 + 4.), m1 = vno(mp3*vec3(.8, 1.15, .8) + (w1 - .5)*.9), m2 = vno(mp3*vec3(1.1, 5.5, 1.1)*1.4 + w1*1.5 + 17.); float mo = .62*smoothstep(.50, .57, m1) + .38*smoothstep(.56, .66, m2)*smoothstep(.3, .6, m1); base *= 1. + (mo - .4)*uMot*1.5; base += vec3(.6, .1, -.7)*(m1 - .5)*uMot*.35;
  #endif
  vec3 dark = base*uLav;
  #ifdef OWN
    dark = uS*vc*mp*uLavT;
  #endif
  #ifdef SHADES
    if(vSh.x >= 0.) dark = toS(vSh)*mp*uLavT;
  #endif
  #ifdef MAPS
    dark = toS(texture2D(mapShade, (uMapM*vec3(vUv, 1.)).xy).rgb)*uLavT;
  #endif
  #ifdef FOOT
    { float q = (1. - smoothstep(0., uFtH, vW.y + (vno(vW*3.)-.5)*.35*uFtH))*uFtK; base = mix(base, base*uFtC, q); dark = mix(dark, dark*uFtC, q); }
  #endif
  float rm = uRimS, thr = 1.;
  #ifdef LIT
    nl = dot(N, uSun);
    #ifdef WOB
      nl += (vno(vO*6./uMotS) - .5)*uWob*2.;
    #endif
    thr = thrown(N); if(uDap.x > 0.){ vec2 p = vW.xz - uSun.xz/max(uSun.y, .2)*vW.y + vec2(uT*uDap.z, uT*uDap.z*.3); float q = (vno(vec3(p/uDap.y, 3.)) + .35*vno(vec3(p/uDap.y*2.7, 7.)))/1.35; thr *= 1. - step(1. - .62*uDap.x, q); }
    lit = step(uEdge, nl)*thr; if(nl > uEdge) rm *= .15 + .85*thr;
  #endif
  /*FRAG*/
  vec3 c = mix(dark, base*uSunC, lit);
  #ifdef THIRD
    if(uThA > 0. ? (nl > uThA && lit > .5) : nl < uThA) c = uThA > 0. ? uThC*uSunC : uThC*uLavT;
  #endif
  #ifdef FLAT
    c = base*uGlow;
  #endif
  float hzk = clamp((d-uHz.x)/(uHz.y-uHz.x), 0., 1.)*uHz.z*uHzK; c = airy(c, d, uHzK, uDk*mix(1., uDimK.y, uFig));
  if(uInk > 0.){ float l = dot(base, vec3(.3,.59,.11)), q = uFig > .5 ? uInkL : step(.55, l);
    #ifdef FLAT
    q = step(.5, l);
    #endif
    c = mix(c, mix(uInkB, uInkA, q), uInk*uKeep); }
  #ifdef SEE
    gl_FragColor = vec4(c, alpha); gLine = vec4(0.);
  #else
    gl_FragColor = vec4(c, 0.); vec3 nv = normalize((viewMatrix*vec4(N, 0.)).xyz); float id = floor(vId*120.)/255. + (uFig > .5 ? .5 : 0.);
    float con = uFig < .5 ? 1. - uQuiet : uCon; rm = uFig < .5 ? 0. : rm;
    #ifdef WET
      { float w1 = vno(vec3(vW.xz*.55, 2.)) + .4*(vno(vec3(vW.xz*1.7, 5.)) - .5), pud = smoothstep(.93 - uWet*.75, .97 - uWet*.75, w1); rm = max(pud, uWet*.45)*uWetK*smoothstep(.6, .95, N.y)*(1. - .6*(1. - lit)*0.); }          // puddles are whole mirrors, the damp stone between them a weak one
    #endif
    gLine = vec4(nv.xy*.5 + .5, id, (floor(uInner*(1. - hzk*.75)*15. + .5)*16. + floor(clamp(rm, 0., 1.)*7. + .5)*2. + con)/255.);       // lowest bit: a line may be drawn where the thing touches the floor
  #endif
  #endif
}`;
const made = new Map(), texKey = t => t && t.isTexture ? 'T' + t.uuid : t, LIGHTS = THREE.UniformsLib.lights;
function build(kind, o) {
  const see = !!o.transparent || (o.alpha ?? o.opacity ?? 1) < 1, D = {};
  const u = { ...U, uC: v3(...rgb(o.color ?? '#fff')), uS: v3(...rgb(o.shade ?? '#fff')), uEdge: n1(o.edge ?? .12), uWob: n1(o.wobble || 0), uThC: v3(...rgb(o.third?.color ?? '#fff')), uThA: n1(o.third?.at ?? 0), uMot: n1(o.mottle || 0), uMotS: n1(o.mottleSize || .6), uFtH: n1(o.foot?.h || 1), uFtK: n1(o.foot?.k || 0), uFtC: v3(...rgb(o.foot?.color ?? '#7a5f9a')),
    uInner: n1(o.inner ?? (kind === 'flat' ? 0 : kind === 'fig' ? .85 : 1)), uRimS: n1(o.rim ?? (kind === 'fig' ? 1 : 0)), uA: n1(o.alpha ?? o.opacity ?? 1), uHzK: n1(o.noHaze ? 0 : 1), uDk: n1(o.dimK ?? 1), uFig: n1(kind === 'fig' || o.unlit ? 1 : 0), uInkL: n1(o.ink === 'light' ? 1 : 0), uQuiet: n1(o.quiet || (kind === 'fig' && o.line === 0) || kind === 'flat' ? 1 : 0), uWet: n1(o.wet || 0), uCon: n1(kind === 'fig' && !o.quiet && (o.contact ?? (o.line ?? 1) >= .95) ? 1 : 0), uGlow: n1(o.glow ?? 1), uMapM: { value: new THREE.Matrix3() }, uKeep: n1(o.inkK ?? 1),
    uLine: n1(0), uBack: n1(0), uRad: n1(1e4), uHead: n1(1), uLineC: v3(), map: n1(o.map || null), mapShade: n1(o.mapShade || null), ...(o.uni || {}) };
  if (o.map) { o.map.updateMatrix(); u.uMapM.value = o.map.matrix; } if (kind !== 'flat') for (const k in LIGHTS) if (!(k in u)) u[k] = { value: Array.isArray(LIGHTS[k].value) ? [] : LIGHTS[k].value };
  if (kind === 'flat') D.FLAT = 1; else D.LIT = 1; if (see) D.SEE = 1; if (o.shade) D.OWN = 1; if (o.shadeColors) D.SHADES = 1; if (o.map) D.MAP = 1; if (o.mapShade) D.MAPS = 1; if (o.alphaTest) D.CUT = o.alphaTest.toFixed(3); if (o.mottle) D.MOTT = 1; if (o.wobble) D.WOB = 1; if (o.third) D.THIRD = 1; if (o.wet) D.WET = 1; if (o.foot) D.FOOT = 1;
  const hook = s => s.replace('/*PARS*/', o.pars || '').replace('/*VERT*/', o.vert || '').replace('/*VERTW*/', o.vertW || '').replace('/*FRAG*/', o.frag || '');
  const m = new THREE.ShaderMaterial({ name: kind, vertexShader: hook(VERT), fragmentShader: hook(FRAG), uniforms: u, defines: D, lights: kind !== 'flat', vertexColors: !!o.vertexColors, side: o.side === 'double' || o.side === 2 ? THREE.DoubleSide : o.side === 'back' || o.side === 1 ? THREE.BackSide : THREE.FrontSide, transparent: see, depthWrite: o.depthWrite ?? !see, depthTest: o.depthTest ?? true, toneMapped: false, ...(o.blending ? { blending: o.blending } : {}) });
  const ov = o.over ?? (o.unlit ? 1 : 0); if (ov) { m.polygonOffset = true; m.polygonOffsetFactor = -ov; m.polygonOffsetUnits = -4 * ov; }
  m.set = q => { for (const k in q) { if (k === 'color') u.uC.value.set(...rgb(q[k])); else if (k === 'shade') u.uS.value.set(...rgb(q[k])); else if (k === 'alpha') u.uA.value = q[k]; else if (k === 'glow') u.uGlow.value = q[k]; else if (k === 'rim') u.uRimS.value = q[k]; } return m; };          // only for a material made with fresh:true (else everybody who shares it changes too)
  m.userData = { cel: true, kind, o, noShadow: !!o.noShadow || see || kind === 'flat', noReceive: !!o.noReceive, line: o.line ?? (kind === 'fig' ? 1 : 0), lineColor: o.lineColor || ((globalThis.TOON || {}).look || {}).ink || '#202020' }; return m;
}
const arg = (c, o) => c && typeof c === 'object' && !Array.isArray(c) && !c.isColor ? c : { ...o, color: c && c.isColor ? '#' + c.getHexString() : c };
const get = (kind, o) => { const key = o.uni || o.fresh ? null : kind + JSON.stringify(o, (k, v) => texKey(v)); if (key && made.has(key)) return made.get(key); const m = build(kind, o); if (key) made.set(key, m); return m; };
export const cel = (c, o) => { const a = arg(c, o); return get(a.unlit ? 'flat' : 'cel', a); }, flat = (c, o) => get('flat', arg(c, o)), fig = (c, o) => { const a = arg(c, o); return get(a.unlit ? 'flat' : 'fig', a); };
// the outline of a material: back faces pushed out by smooth normals, width in pixels of the final picture
const hulls = new Map();
export function hullOf(m, line, lineK, rad = 1e4, head = 1) {
  const o = m.userData.o || {}, key = `${o.vert || o.vertW || o.pars || o.uni ? m.uuid : ''}|${line}|${lineK ? 1 : 0}|${m.userData.lineColor}|${o.back ?? ''}|${o.noHaze ? 1 : 0}|${o.dimK ?? 1}|${o.ink}|${rad}|${head}`; if (hulls.has(key)) return hulls.get(key);
  const u = { ...m.uniforms, uLine: n1(line), uBack: n1(o.back ?? .9), uRad: n1(rad), uHead: n1(head), uLineC: v3(...rgb(m.userData.lineColor)) }, h = new THREE.ShaderMaterial({ name: 'hull', vertexShader: m.vertexShader, fragmentShader: m.fragmentShader, uniforms: u, defines: lineK ? { HULL: 1, LINEK: 1 } : { HULL: 1 }, side: THREE.BackSide, toneMapped: false }); h.userData = { cel: true, hull: true, noShadow: true }; hulls.set(key, h); return h;
}
// thrown shadow of a material that bends or is cut out
const depths = new Map();
export function depthOf(m) {
  const o = m.userData.o || {}; if (!o.vert && !o.vertW && !o.alphaTest) return null; if (depths.has(m)) return depths.get(m);
  const d = new THREE.ShaderMaterial({ name: 'shadow', vertexShader: m.vertexShader, fragmentShader: `#include <packing>\nvarying vec2 vUv; uniform sampler2D map; uniform mat3 uMapM; void main(){ ${o.alphaTest && o.map ? `if(texture2D(map, (uMapM*vec3(vUv,1.)).xy).a < ${o.alphaTest.toFixed(3)}) discard;` : ''} gl_FragColor = packDepthToRGBA(gl_FragCoord.z); }`, uniforms: m.uniforms, side: m.side === THREE.DoubleSide ? THREE.DoubleSide : THREE.BackSide }); depths.set(m, d); return d;
}
// materials the engine did not make (sky shaders, MeshBasicMaterial): second output, dimming, ink picture
export function patch(m) {
  if (m.userData.cel) return m; if (m.isRawShaderMaterial) throw new Error('RawShaderMaterial is not supported: use ShaderMaterial'); m.userData.cel = true; m.toneMapped = false;
  const was = m.onBeforeCompile, own = m.isShaderMaterial, see = m.transparent, dk = (m.userData.dimK ?? 1).toFixed(3), ink = (m.userData.inkK ?? 1).toFixed(3), ck = m.customProgramCacheKey();
  m.onBeforeCompile = function (s, r) {
    if (was) was.call(this, s, r); for (const [a, b] of [['zInk', 'uInk'], ['zInkA', 'uInkA'], ['zInkB', 'uInkB'], ['zDim', 'uDim'], ['zDimK', 'uDimK']]) s.uniforms[a] = U[b];
    s.fragmentShader = 'layout(location = 1) out highp vec4 gLine;\nuniform float zInk; uniform vec3 zInkA, zInkB, zDim; uniform vec2 zDimK;\n' + s.fragmentShader.replace(/void\s+main\s*\(\s*(void)?\s*\)/, 'void mainOwn()') + `
      void main(){ mainOwn(); vec4 c = gl_FragColor; ${own ? '' : 'c.rgb = mix(c.rgb*12.92, 1.055*pow(max(c.rgb, 0.), vec3(1./2.4)) - .055, step(.0031308, c.rgb));'} float l = dot(c.rgb, vec3(.3,.59,.11)); c.rgb = mix(c.rgb, zDim*(.45 + 1.5*l) + c.rgb*.10, zDimK.x*${dk}); c.rgb = mix(c.rgb, mix(zInkB, zInkA, step(.5, l)), zInk*${ink}); gl_FragColor = vec4(c.rgb, ${see ? 'c.a' : '0.'}); gLine = vec4(0.); }`; };
  m.customProgramCacheKey = () => ['cel', dk, ink, see, own ? '' : m.type, ck].join('|'); m.needsUpdate = true; return m;
}
