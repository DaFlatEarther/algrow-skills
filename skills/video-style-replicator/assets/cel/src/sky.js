// sky.js - the painted sky: long dry brush strokes in four tones of one family, radial (towards the action), with the wind or as a whirl. Data of the look: look.sky:{...}
//   G.brushSky()  = the dome (one per set, or by itself as soon as a look has `sky`).   look.sky = {
//     tones:['#ground tone','#second (darker)','#light strokes','#lightest strokes'], low:'#at the horizon', lowH:.25 (how high it reaches), dir:[x,y,z] = where the strokes come from, radial:1 (0 = wind, sideways),
//     swirl:0 (whirl round dir, 1 to 3), len:1 (longer strokes), fine:1 (more, thinner strokes), amount:1, seed:1, flow:0 (moves, per second), dry:1 (torn edges), sun:{dir,r,color,glow}, stars:0..1, top:'#', topK:0 (darker or lighter towards the zenith) }
import * as THREE from 'three';
import { rgb } from './mats.js';
const v = () => ({ value: new THREE.Vector3() }), n = x => ({ value: x });
export const SKY = { sA: v(), sB: v(), sC: v(), sD: v(), sL: v(), sLowH: n(.25), sDir: { value: new THREE.Vector3(0, .1, -1) }, sRad: n(1), sSw: n(0), sLen: n(1), sFine: n(1), sAm: n(1), sSeed: n(1), sFlow: n(0), sDry: n(1), sSunD: { value: new THREE.Vector3(0, .1, -1) }, sSunC: v(), sSun: { value: new THREE.Vector2(0, 0) }, sStar: n(0), sTop: v(), sTopK: n(0), sT: n(0), sFlash: n(0), sFlC: v() };
export const SKYDEF = { tones: ['#8fb7d6', '#7aa3c8', '#b7d3e6', '#dcebf3'], low: '#dcebf3', lowH: .22, dir: [0, .06, -1], radial: 1, swirl: 0, len: 1, fine: 1, amount: 1, seed: 1, flow: 0, dry: 1, sun: { dir: [0, .1, -1], r: 0, color: '#e8261c', glow: 0 }, stars: 0, top: '#000000', topK: 0, flash: 0, flashColor: '#fff6d8' };
export function useSky(s, T) {
  const S = SKY, q = { ...SKYDEF, ...s, sun: { ...SKYDEF.sun, ...(s.sun || {}) } }, c = (u, x) => u.value.set(...rgb(x)); q.tones.forEach((t, i) => c([S.sA, S.sB, S.sC, S.sD][i], t)); c(S.sL, q.low); S.sLowH.value = q.lowH; S.sDir.value.set(...q.dir).normalize(); S.sRad.value = q.radial; S.sSw.value = q.swirl; S.sLen.value = q.len; S.sFine.value = q.fine; S.sAm.value = q.amount; S.sSeed.value = q.seed; S.sFlow.value = q.flow; S.sDry.value = q.dry;
  S.sSunD.value.set(...q.sun.dir).normalize(); c(S.sSunC, q.sun.color); S.sSun.value.set(q.sun.r, q.sun.glow); S.sStar.value = q.stars; c(S.sTop, q.top); S.sTopK.value = q.topK; S.sT.value = T; S.sFlash.value = q.flash; c(S.sFlC, q.flashColor);
}
let mat = null;
export function brushSky(r = 1900) {
  mat = mat || new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, uniforms: SKY, vertexShader: 'varying vec3 p; void main(){ p = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.); }', fragmentShader: `varying vec3 p; uniform vec3 sA, sB, sC, sD, sL, sDir, sSunD, sSunC, sTop, sFlC; uniform float sLowH, sRad, sSw, sLen, sFine, sAm, sSeed, sFlow, sDry, sStar, sTopK, sT, sFlash; uniform vec2 sSun;
    float h(vec3 q){ q = fract(q*.1031); q += dot(q, q.zyx + 31.32); return fract((q.x+q.y)*q.z); }
    float no(vec3 q){ vec3 i = floor(q), f = fract(q); f = f*f*(3.-2.*f); return mix(mix(mix(h(i), h(i+vec3(1,0,0)), f.x), mix(h(i+vec3(0,1,0)), h(i+vec3(1,1,0)), f.x), f.y), mix(mix(h(i+vec3(0,0,1)), h(i+vec3(1,0,1)), f.x), mix(h(i+vec3(0,1,1)), h(i+vec3(1,1,1)), f.x), f.y), f.z); }
    // one coat of strokes: c = place ACROSS (on a circle, so there is no seam), a = place ALONG; w = share of the sky it covers
    float coat(vec2 c, float a, float f, float l, float w, float sd){ vec3 q = vec3(c*f, a*l) + sd; float body = no(q) + .30*(no(q*vec3(2.7, 2.7, 1.6) + 9.) - .5), taper = (no(vec3(c*f*.55, a*l*.8) + sd*1.7 + 40.) - .5)*.55, fib = (no(vec3(c*f*13., a*l*1.4) + sd) - .5)*.30*sDry*(.35 + no(vec3(c*f*2., a*l*3.) + 5.)); float x = body + taper + fib; float e = fwidth(x)*.75 + .004, th = 1.03 - w; return smoothstep(th - e, th + e, x); }
    void main(){ vec3 d = normalize(p), f = sDir, X = normalize(cross(vec3(0., 1., 0.), f) + vec3(1e-5, 0., 0.)), Y = cross(f, X); float ca = clamp(dot(d, f), -1., 1.), rho = acos(ca); vec2 t = vec2(dot(d, X), dot(d, Y)); float th = atan(t.y, t.x) + sSw*log(rho + .12) - sT*sFlow*.12*step(.01, abs(sSw));
      vec2 cr = vec2(cos(th), sin(th))*2.6; float ar = log(rho + .16)*2.1 - sT*sFlow*(sSw == 0. ? .5 : .12);
      float az = atan(d.x, -d.z), el = asin(clamp(d.y, -1., 1.)); vec2 cw = vec2(el*9. + .5*sin(az*2.) + .35*sin(az*3. + 1.), 3.); float aw = 0.; vec3 wv = vec3(cos(az), sin(az), 0.)*1.7;      // the wind: strokes lie almost level
      float s1, s2, s3; if(sRad > .5){ s1 = coat(cr, ar, 1.5*sFine, .75/sLen, .42*sAm, sSeed*7.1); s2 = coat(cr, ar, 2.1*sFine, .9/sLen, .38*sAm, sSeed*3.3 + 21.); s3 = coat(cr, ar, 3.1*sFine, 1.1/sLen, .27*sAm, sSeed*5.7 + 55.); }
      else { vec2 c0 = vec2(cw.x, 0.); float a0 = az*3. - sT*sFlow; s1 = coat(c0, a0, .55*sFine, .55/sLen, .42*sAm, sSeed*7.1); s2 = coat(c0 + 7., a0, .8*sFine, .65/sLen, .38*sAm, sSeed*3.3 + 21.); s3 = coat(c0 + 3., a0, 1.25*sFine, .8/sLen, .27*sAm, sSeed*5.7 + 55.); }
      vec3 base = mix(sA, sTop, sTopK*smoothstep(.05, 1.1, el)); float lo = (1. - smoothstep(0., max(sLowH, .001), el + (no(vec3(az*2., el*8., sSeed)) - .5)*sLowH*.5)); vec3 c = mix(base, sL, lo*.85);
      c = mix(c, sB, s1*(1. - lo*.6)); c = mix(c, sC, s2*(1. - lo*.3)); c = mix(c, sD, s3);
      if(sStar > 0.){ vec3 g = d*190., i = floor(g); float r = h(i + sSeed), dd = length(fract(g) - .5 - (vec3(h(i+1.), h(i+2.), h(i+3.)) - .5)*.5); float big = step(.9988, r); c = mix(c, vec3(1., .97, .88), sStar*step(.9925, r)*(1. - smoothstep(.10 + big*.12, .15 + big*.14, dd))*smoothstep(.02, .22, el)); }
      if(sSun.x > 0.){ float a = acos(clamp(dot(d, sSunD), -1., 1.)), e = fwidth(a); c = mix(c, 1. - (1. - c)*(1. - sSunC*.55), sSun.y*exp(-max(a - sSun.x, 0.)*5.)); c = mix(c, sSunC, 1. - smoothstep(sSun.x - e, sSun.x + e, a)); }
      if(sFlash > 0.){ float fk = sFlash*(1. - smoothstep(.1, 2.1, rho)*.6); c = mix(c, sFlC*vec3(.98, .80, .38), min(1., fk*1.6)*s2); c = mix(c, sFlC, fk*max(s3, 1. - smoothstep(.02, .42, rho))); }
      gl_FragColor = vec4(c, 1.); }` });
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 48, 32), mat); m.renderOrder = -20; m.frustumCulled = false; m.userData.noLine = true; m.userData.move = true; return m;
}
