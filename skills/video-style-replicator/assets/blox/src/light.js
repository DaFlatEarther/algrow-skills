// light.js - the light of every material. One picture = N sub-pictures; each one takes ONE sample of every kind of light and they are added up:
// sun (a place on its disc) + sky (one direction of the dome, with its own shadow) + two lamps (a place on their surface) + one bounce light (a spot that the sun or a lamp hits)
// + one short ray per pixel through the last sub-picture (light from things close by, dark corners). Sum = soft shadows, open shade, bounced colour, like a path tracer, without grain.
import * as THREE from 'three';
const v3 = (x = 0, y = 0, z = 0) => ({ value: new THREE.Vector3(x, y, z) }), n1 = x => ({ value: x }), m4 = () => ({ value: new THREE.Matrix4() }), arr = (n, f) => ({ value: Array.from({ length: n }, f) });
export const LAMPS = 3, FILLS = 10;            // lamp slots 0, 1 = lamps, 2 = bounce
export const U = {
  uMode: n1(0), uT: n1(0), uCam: v3(), uPx: { value: new THREE.Vector2(1 / 1920, 1 / 1080) }, uRnd: { value: new THREE.Vector4() },
  tS0: n1(null), tS1: n1(null), tS2: n1(null), tS3: n1(null), tS4: n1(null), tS5: n1(null), uM0: m4(), uM1: m4(), uM2: m4(), uM3: m4(), uM4: m4(), uM5: m4(), uTx: v3(.01, .05, .05), uNearB: { value: new THREE.Vector4(0, 0, 0, 1) }, uSkyB: { value: new THREE.Vector4(0, 0, 0, 1) },
  uSunW: v3(0, 1, 0), uSunC: v3(), uSkyW: v3(0, 1, 0), uSkyC: v3(), uLP: arr(LAMPS, () => new THREE.Vector3()), uLD: arr(LAMPS, () => new THREE.Vector3(0, -1, 0)), uLC: arr(LAMPS, () => new THREE.Vector3()), uLK: arr(LAMPS, () => new THREE.Vector4(0, 0, .01, 0)), uLT: v3(.01, .01, .01),
  uFP: arr(FILLS, () => new THREE.Vector4()), uFC: arr(FILLS, () => new THREE.Vector3()), uFN: n1(0), uKickW: v3(0, 0, -1), uKickC: v3(), uUp: v3(), uDown: v3(), uGI: { value: new THREE.Vector4(1.6, 1, 0, 1) }, tPrev: n1(null), tPrevD: n1(null), uPrevVP: m4(), uNF: { value: new THREE.Vector2(.05, 4000) },
  tMir: n1(null), uMirVP: m4(), uMirK: n1(0), uSpec: n1(1), uWet: n1(0), uWind: { value: new THREE.Vector3(1, .3, .25) },
};
export const LIGHT_PARS = `
uniform int uMode, uFN; uniform float uT, uMirK, uSpec, uWet; uniform vec2 uPx, uNF; uniform vec4 uRnd, uNearB, uSkyB, uGI; uniform vec3 uCam, uTx, uSunW, uSunC, uSkyW, uSkyC, uKickW, uKickC, uUp, uDown, uLT, uWind;
uniform highp sampler2DShadow tS0, tS1, tS2, tS3, tS4, tS5; uniform mat4 uM0, uM1, uM2, uM3, uM4, uM5, uPrevVP, uMirVP; uniform vec3 uLP[${LAMPS}], uLD[${LAMPS}], uLC[${LAMPS}]; uniform vec4 uLK[${LAMPS}], uFP[${FILLS}]; uniform vec3 uFC[${FILLS}];
uniform sampler2D tPrev, tPrevD, tMir;
vec3 h33(vec2 p){ uvec3 v = uvec3(uvec2(p + 64.), 7u)*1664525u + 1013904223u; v.x += v.y*v.z; v.y += v.z*v.x; v.z += v.x*v.y; v ^= v >> 16u; v.x += v.y*v.z; v.y += v.z*v.x; v.z += v.x*v.y; return vec3(v & 65535u)/65536.; }
// noise without big patches: neighbours are always different, so what is left of the grain is too fine to be seen
vec3 blue(vec2 p){ return fract(h33(p) - .25*(h33(p + vec2(1., 0.)) + h33(p - vec2(1., 0.)) + h33(p + vec2(0., 1.)) + h33(p - vec2(0., 1.))) + .5); }
float ign(vec2 p){ return fract(52.9829189*fract(dot(p, vec2(.06711056, .00583715)))); }
float sOrtho(highp sampler2DShadow m, mat4 M, vec3 p, float r, float b){ vec3 c = (M*vec4(p, 1.)).xyz; if(any(lessThan(c, vec3(.003))) || any(greaterThan(c, vec3(.997)))) return 1.; c.z -= b; if(r <= 0.) return texture(m, c); float s = 0.; for(int i = 0; i < 4; i++){ vec2 o = vec2(float(i & 1)*2. - 1., float(i >> 1)*2. - 1.)*r; s += texture(m, c + vec3(o, 0.)); } return s*.25; }
float sunShadow(vec3 p, vec3 n){ float k = 1.; if(distance(p, uNearB.xyz) < uNearB.w) k = sOrtho(tS0, uM0, p + n*uTx.x*1.6, 0., .0001); else k = sOrtho(tS1, uM1, p + n*uTx.y*1.6, 0., .0001); return k; }
float skyShadow(vec3 p, vec3 n){ return sOrtho(tS2, uM2, p + n*uTx.z*2., .0016, .0002); }
// a lamp in all directions keeps six pictures side by side (3 x 2)
float sLamp(highp sampler2DShadow m, mat4 M, int i, vec3 p, vec3 n){
  vec3 q = p + n*uLT[i]*distance(p, uLP[i])*1.6; if(uLK[i].w > 1.5 && uLK[i].w < 2.5){ vec3 d = q - uLP[i], a = abs(d); float z, f; vec2 u; if(a.x >= a.y && a.x >= a.z){ z = a.x; u = d.x > 0. ? vec2(-d.z, d.y) : vec2(d.z, d.y); f = d.x > 0. ? 0. : 1.; } else if(a.y >= a.z){ z = a.y; u = d.y > 0. ? vec2(d.x, -d.z) : vec2(d.x, d.z); f = d.y > 0. ? 2. : 3.; } else { z = a.z; u = d.z > 0. ? vec2(d.x, d.y) : vec2(-d.x, d.y); f = d.z > 0. ? 4. : 5.; }
    u = clamp(u/z*.5 + .5, .002, .998); u = (u + vec2(mod(f, 3.), floor(f/3.)))/vec2(3., 2.); float nr = M[0][0], fr = M[1][1]; float zz = (fr + nr - 2.*fr*nr/z)/(fr - nr)*.5 + .5; return texture(m, vec3(u, zz - .00002)); }
  vec4 c = M*vec4(q, 1.); if(c.w <= 0.) return 0.; c.xyz /= c.w; if(any(lessThan(c.xy, vec2(.001))) || any(greaterThan(c.xy, vec2(.999)))) return 1.; return texture(m, vec3(c.xy, c.z - .00002)); }
// what a lamp gives at a point, without its shadow. k = cos of the outer angle, cos of the inner angle, smallest distance^2, kind (0 off, 1 cone, 2 all round, 3 window, 4 bounce)
vec3 lampAt(int i, vec3 p, out vec3 l){ vec3 d = uLP[i] - p; float q = dot(d, d); l = d/sqrt(max(q, 1e-8)); float k = uLK[i].w; if(k < .5) return vec3(0.); float c = dot(-l, uLD[i]), a = 1.; if(k < 1.5) a = smoothstep(uLK[i].x, uLK[i].y, c); else if(k > 2.5) a = max(c, 0.)*smoothstep(uLK[i].x, uLK[i].x + .12, c); return uLC[i]*a/max(q, uLK[i].z); }
float lampShadow(int i, vec3 p, vec3 n){ return i == 0 ? sLamp(tS3, uM3, 0, p, n) : i == 1 ? sLamp(tS4, uM4, 1, p, n) : sLamp(tS5, uM5, 2, p, n); }
`;
// replaces three's light loop. Needs vWP (place in the room). Everything of three's physical material (rough, metal, sheen, clearcoat ..) stays.
export const LIGHT_MAIN = `
vec3 geometryPosition = -vViewPosition, geometryNormal = normal, geometryViewDir = normalize(vViewPosition), geometryClearcoatNormal = vec3(0.);
#ifdef USE_CLEARCOAT
geometryClearcoatNormal = clearcoatNormal;
#endif
IncidentLight directLight; directLight.visible = true;
vec3 zN = normalize(cross(dFdx(vWP), dFdy(vWP))); if(!(dot(zN, zN) > .5)) zN = vec3(0., 1., 0.); if(dot(zN, uCam - vWP) < 0.) zN = -zN; vec3 wN = inverseTransformDirection(normal, viewMatrix); vec3 sN = zN;
mat3 toV = mat3(viewMatrix); float zS;
#define LIT(dirW, colr) { directLight.direction = normalize(toV*(dirW)); directLight.color = (colr); RE_Direct(directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight); }
#ifdef SSS
#define SOFT(dirW, colr) { float q = dot(wN, dirW), w = max((q + .45)/1.45, 0.); reflectedLight.directDiffuse += (colr)*max(w*w - max(q, 0.), 0.)*uSss*BRDF_Lambert(material.diffuseColor); }
#else
#define SOFT(dirW, colr)
#endif
if(dot(uSunC, uSunC) > 0.){ float nl = dot(zN, uSunW); 
#ifdef SSS
  zS = nl > -.5 ? sunShadow(vWP + zN*.02, sN) : 0.;
#else
  zS = nl > -.02 ? sunShadow(vWP, sN) : 0.;
  #ifdef THIN
  if(nl <= -.02) zS = sunShadow(vWP, -sN);
  #endif
#endif
  if(zS > 0.){ vec3 c = uSunC*zS; LIT(uSunW, c) SOFT(uSunW, c)
  #ifdef THIN
  reflectedLight.directDiffuse += c*max(-dot(wN, uSunW), 0.)*uThin*BRDF_Lambert(material.diffuseColor);
  #endif
  } }
if(dot(uSkyC, uSkyC) > 0.){ zS = skyShadow(vWP, sN); if(zS > 0.){ vec3 c = uSkyC*zS; directLight.color = c; directLight.direction = normalize(toV*uSkyW); float q = saturate(dot(geometryNormal, directLight.direction)); reflectedLight.directDiffuse += q*c*BRDF_Lambert(material.diffuseColor);
  #ifdef THIN
  reflectedLight.directDiffuse += c*max(-dot(wN, uSkyW), 0.)*uThin*BRDF_Lambert(material.diffuseColor);
  #endif
  } }
for(int i = 0; i < ${LAMPS}; i++){ vec3 l; vec3 c = lampAt(i, vWP, l); if(dot(c, c) > 1e-10 && dot(zN, l) > -.35){ c *= lampShadow(i, vWP, sN); if(i < 2) { LIT(l, c) SOFT(l, c) } else reflectedLight.directDiffuse += c*max(dot(wN, l), 0.)*BRDF_Lambert(material.diffuseColor); } }
for(int i = 0; i < uFN; i++){ vec3 d = uFP[i].xyz - vWP; float q = dot(d, d), w = saturate(1. - q/(uFP[i].w*uFP[i].w)); if(w > 0.){ vec3 l = d/sqrt(q), c = uFC[i]*w*w/max(q, .02); LIT(l, c) } }
if(uKick > 0.){ vec3 c = uKickC*uKick; LIT(uKickW, c) }
// one ray through the last sub-picture
vec3 gi = vec3(0.); float open = 0.; { vec3 hq = blue(gl_FragCoord.xy); vec3 t = normalize(abs(wN.y) < .9 ? cross(wN, vec3(0., 1., 0.)) : cross(wN, vec3(1., 0., 0.))), b = cross(wN, t);
  for(int j = 0; j < 2; j++){ float r1 = fract(hq.x + uRnd.y + .5*float(j)), r2 = fract(hq.y + uRnd.z + .5*float(j)), r3 = fract(hq.z + uRnd.x + .5*float(j)); float ph = 6.2831853*r1, cr = sqrt(r2), op = 1.; vec3 dr = normalize(t*cos(ph)*cr + b*sin(ph)*cr + wN*sqrt(max(1. - r2, 0.)));
  vec3 g1 = mix(uDown, uUp, smoothstep(-.4, .5, dr.y)); if(uGI.y > 0. && uMode == 0){ vec3 o = vWP + zN*(.004 + .0015*vViewPosition.z); float R = uGI.x; for(int k = 0; k < 8; k++){ float s = (float(k) + r3)/8.; s = s*s*R + .012; vec4 c = uPrevVP*vec4(o + dr*s, 1.); if(c.w <= uNF.x) break; vec2 u = c.xy/c.w*.5 + .5; if(any(lessThan(u, vec2(0.))) || any(greaterThan(u, vec2(1.)))) break; float zb = texture2D(tPrevD, u).x*2. - 1.; zb = 2.*uNF.x*uNF.y/(uNF.y + uNF.x - zb*(uNF.y - uNF.x)); float dz = c.w - zb; if(dz > .003*c.w && dz < .08 + s*.6){ g1 = textureLod(tPrev, u, 0.).rgb; if(any(isnan(g1)) || any(isinf(g1))) g1 = vec3(0.); g1 = clamp(g1, 0., 60.); float m = max(1e-4, max(g1.r, max(g1.g, g1.b))); g1 *= uGI.y*(m > uGI.w*.5 ? (uGI.w*.5 + uGI.w*.5*(1. - exp(-(m - uGI.w*.5)/(uGI.w*.5))))/m : 1.); op = 0.; break; } } } gi += .5*g1; open += .5*op; } }
vec3 irradiance = gi*PI*mix(1., uBoost, uGI.z), iblIrradiance = vec3(0.), radiance = vec3(0.), clearcoatRadiance = vec3(0.);
#if defined(USE_ENVMAP) && defined(STANDARD) && defined(ENVMAP_TYPE_CUBE_UV)
{ float so = mix(.35, 1., open); radiance = getIBLRadiance(geometryViewDir, geometryNormal, material.roughness)*so*uSpec;
#ifdef USE_CLEARCOAT
clearcoatRadiance = getIBLRadiance(geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness)*so*uSpec;
#endif
}
#endif
#ifdef MIRROR
if(uMirK > 0.){ vec4 c = uMirVP*vec4(vWP, 1.); vec2 u = c.xy/c.w; float r4 = fract(ign(gl_FragCoord.xy + 91.1) + uRnd.w), r5 = fract(ign(gl_FragCoord.yx + 23.9) + uRnd.y); vec2 j = vec2(cos(6.2832*r4), sin(6.2832*r4))*sqrt(r5)*material.roughness*material.roughness*.5; vec3 nn = wN; u += vec2(dot(nn, vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0])), (nn.y - 1.) + dot(nn.xz, normalize(vec2(viewMatrix[0][2], viewMatrix[2][2])))*-1.)*uMirW + j*vec2(.6, 1.); radiance = mix(radiance, textureLod(tMir, clamp(u, .002, .998), 0.).rgb, uMirA); }
#endif
RE_IndirectDiffuse(irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
RE_IndirectSpecular(radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight);
`;
