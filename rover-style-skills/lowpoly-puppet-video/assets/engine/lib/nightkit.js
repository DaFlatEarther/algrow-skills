// (round 9, helper B) The night recipe: one clear blue-violet value range for every night exterior (a camp, the road
// camp, the night road, a forest clearing; helper C's night street can use it too). Measured against the Rover nights
// (work/value_stats.py --ref night): faces and ground fully readable, the darks blue-violet (hue 220-260) not black, a
// distinct horizon (the sky low down clearly lighter than the land and the tree silhouettes), real highlights (sky glow,
// moon, lit canvas, practicals), and warm practicals (fire, lanterns, windows) as accents, not the only light.
//
// API (Blender coordinates in: x right, y away from the camera, z up; three = (x, z, -y)):
//
//   nightPipe({ grade, ao, bloom })       -> a set's pipeOpt: NIGHT_GRADE / NIGHT_AO / NIGHT_BLOOM with your overrides merged.
//                                            The grade lifts the blacks to blue-violet (lift + shadowTint), keeps highlights
//                                            (tm 1 neutral tone map, exposure ~1.4) and desaturates a little.
//   nightSky({ zenith, mid, low, horizon, band, glowDir, glowCol, glowK, moonDir, haloK })
//                                         -> a sky dome (BackSide sphere; keep it at the camera: sky.position.copy(cam.position)).
//                                            Elevation gradient zenith -> mid -> low -> horizon, plus a pale band just above the
//                                            horizon (`band`, the distinct horizon line the land reads against), an optional
//                                            warm glow on one bearing (a town, the last light) and a soft halo round the moon.
//   nightLights(scene, { moonDir, target, key, keyCol, extent, mapSize, radius, hemiSky, hemiGround, hemiK, fill, fillCol, fillFrom })
//                                         -> { hemi, moon, fill }: a strong blue-violet hemisphere (the readable ambient),
//                                            the moon as a soft shadow-casting key, a weak cool front fill (no shadow) that
//                                            keeps the faces of props toward the camera off black.
//   nightLight({ fires: [{ at: [x, y], z, reach, k }], lamps: [{ at, r, k, color }], moonDir, base, cool, warm, rim })
//                                         -> light(x, y, cam, h) for world.light: the puppets lit near-neutral cool (faces fully
//                                            readable, tint ~0.86-0.95), the side toward a fire or lantern warmer, a warm rim on
//                                            the fire side when close, a thin cool moon rim otherwise; a fire behind the figure
//                                            (seen from this camera) gives both sides cool and a stronger warm rim.
//   nightFlames(layers, k = [0.3, 0.34, 0.5])
//                                         -> scales lowpoly flameLayers' three meshes (outer, middle, core) under the night
//                                            exposure: an emissive orange pushed past 1.0 is desaturated by the tone map to
//                                            salmon pink; scaled, the flames stay orange with a yellow core (bloom unchanged).
//   NIGHT_PAL                             -> albedos that read at night under this light: dirt, path, trampled earth, grass
//                                            (two greens and a dry tone), stones, scorch. Light-ish and desaturated: the
//                                            hemisphere gives them the blue.
//   T3(x, y, z)                           -> Blender -> three.
//
// Typical set:
//   export const pipeOpt = nightPipe({ grade: { exposure: 1.4 } });
//   const sky = nightSky({ glowDir: [cos(a), 0, -sin(a)] }); bg.add(sky);
//   nightLights(S, { moonDir: V(-0.4, 1, 0.3), target: [0, 0, 0] });
//   return { light: nightLight({ fires: [{ at: [0, 0] }], moonDir }), ... }
import { THREE } from './core.js';

export const T3 = (x, y, z = 0) => [x, z, -y];
const sm = (v) => { const k = Math.min(1, Math.max(0, v)); return k * k * (3 - 2 * k); };
const arr = (v) => (Array.isArray(v) ? v : [v.x, v.y, v.z]);

export const NIGHT_GRADE = { tm: 1, toe: 0, exposure: 1.28, sat: 0.92, contrast: 1.1, lift: [0.018, 0.024, 0.055], gain: [0.98, 1.0, 1.05],
  shadowTint: [-0.006, 0.0, 0.022], highTint: [0.0, 0.0, 0.0], vig: 0.2, vigCol: [0.3, 0.32, 0.5] };
export const NIGHT_AO = { radius: 0.8, blend: 0.5, tint: '#2a3060' };
export const NIGHT_BLOOM = { selective: true, strength: 0.85, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] };
export function nightPipe({ grade = {}, ao = {}, bloom = {} } = {}) {
  return { ao: Object.assign({}, NIGHT_AO, ao), bloom: Object.assign({}, NIGHT_BLOOM, bloom), grade: Object.assign({}, NIGHT_GRADE, grade) };
}

// albedos for night ground and props (sRGB hex); the light and the grade make them blue-violet
export const NIGHT_PAL = {
  grass: ['#5c6b55', '#66765c', '#707e60'], dry: '#80806a', dirt: '#9a8f7c', dirtLight: '#ab9f88', rut: '#6f6658', crown: '#7d7f62',
  trampled: '#8f8472', bare: '#a29580', scorch: '#3c3536', stone: '#8e8c96', stoneDark: '#6c6a76', verge: '#7f7a66',
};

// sky dome: an elevation gradient with a pale band at the horizon, a warm glow on one bearing and a halo round the moon
export function nightSky({ zenith = '#121838', mid = '#1f2a5c', low = '#34427e', horizon = '#56639e', band = '#7480b4', bandW = 0.05,
  glowDir = null, glowCol = '#c0928a', glowK = 0.0, glowW = 3.0, moonDir = null, haloCol = '#8c9ad0', haloK = 0.35, haloW = 0.12 } = {}) {
  const C = (c) => new THREE.Color(c);
  const md = moonDir ? new THREE.Vector3(...T3(...arr(moonDir))).normalize() : new THREE.Vector3(0, 1, 0);
  const gd = glowDir ? new THREE.Vector3(...glowDir).normalize() : new THREE.Vector3(0, 0, -1);
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { cZ: { value: C(zenith) }, cM: { value: C(mid) }, cL: { value: C(low) }, cH: { value: C(horizon) }, cB: { value: C(band) }, bW: { value: bandW },
      gC: { value: C(glowCol) }, gD: { value: gd }, gK: { value: glowK }, gW: { value: glowW }, mD: { value: md }, hC: { value: C(haloCol) }, hK: { value: moonDir ? haloK : 0 }, hW: { value: haloW } },
    vertexShader: 'varying vec3 vD; void main(){ vD = normalize((modelMatrix * vec4(position, 1.0)).xyz - cameraPosition); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `uniform vec3 cZ, cM, cL, cH, cB, gC, gD, mD, hC; uniform float bW, gK, gW, hK, hW; varying vec3 vD;
void main(){ vec3 d = normalize(vD); float z = d.y;
  vec3 c = mix(cH, cL, smoothstep(0.0, 0.12, z)); c = mix(c, cM, smoothstep(0.1, 0.32, z)); c = mix(c, cZ, smoothstep(0.3, 0.85, z));
  c = mix(c, cB, (1.0 - smoothstep(0.0, bW, abs(z - 0.006))) * 0.85);
  float g = pow(max(dot(normalize(vec3(d.x, 0.0, d.z)), normalize(vec3(gD.x, 0.0, gD.z))), 0.0), gW) * (1.0 - smoothstep(0.0, 0.3, z));
  c = mix(c, gC, clamp(g * gK, 0.0, 1.0));
  float h = max(dot(d, mD), 0.0); c += hC * hK * (pow(h, 1.0 / max(hW, 1e-3) * 4.0) * 0.6 + pow(h, 40.0) * 0.4);
  gl_FragColor = vec4(c, 1.0); }` });
  const me = new THREE.Mesh(new THREE.SphereGeometry(2800, 48, 24), m); me.renderOrder = -10; return me;
}

// lights: hemisphere (the readable ambient), the moon key with soft shadows, a weak cool front fill
export function nightLights(S, { moonDir = [-0.4, 1.0, 0.35], target = [0, 0, 0], key = 1.1, keyCol = '#b4c2ff', extent = 18, mapSize = 2048, radius = 10, far = 140,
  hemiSky = '#8a98e0', hemiGround = '#4c5078', hemiK = 2.4, fill = 0.55, fillCol = '#9aa4e0', fillFrom = [-0.35, -1.0, 0.45], shadow = true } = {}) {
  const hemi = new THREE.HemisphereLight(hemiSky, hemiGround, hemiK); S.add(hemi);
  const md = new THREE.Vector3(...arr(moonDir)).normalize(), tg = new THREE.Vector3(...T3(...target));
  const moon = new THREE.DirectionalLight(keyCol, key); moon.position.copy(tg).add(new THREE.Vector3(...T3(md.x * 70, md.y * 70, md.z * 70))); moon.target.position.copy(tg); S.add(moon, moon.target);
  if (shadow) { moon.castShadow = true; moon.shadow.mapSize.set(mapSize, mapSize); Object.assign(moon.shadow.camera, { left: -extent, right: extent, top: extent, bottom: -extent, near: 10, far });
    moon.shadow.radius = radius; moon.shadow.bias = -0.0006; moon.shadow.normalBias = 0.03; moon.shadow.camera.layers.enable(1); }
  let fl = null;
  if (fill > 0) { const fd = new THREE.Vector3(...arr(fillFrom)).normalize(); fl = new THREE.DirectionalLight(fillCol, fill); fl.position.copy(tg).add(new THREE.Vector3(...T3(fd.x * 60, fd.y * 60, fd.z * 60))); fl.target.position.copy(tg); S.add(fl, fl.target); }
  return { hemi, moon, fill: fl };
}

// the puppets' light at night. fires: [{ at: [x, y], z (flame height, 0.6), reach (m, 3.2: full warmth inside, none past
// 2.4 x reach), k (strength 1) }]; lamps: [{ at, r (m), k, color }] (lanterns: a gentler warm side); base: the cool night tint
// both sides take away from any fire (near-neutral: faces read); rim: the cool moon rim colour.
// (round 9) flames kept orange under the night exposure (see the API above)
export function nightFlames(layers, k = [0.3, 0.34, 0.5]) {
  layers.forEach((g, i) => g.traverse((o) => { if (o.material && o.material.color) o.material.color.multiplyScalar(k[i] ?? k[k.length - 1]); }));
  return layers;
}

export function nightLight({ fires = [], lamps = [], moonDir = [-0.4, 1, 0.35], base = [0.88, 0.91, 1.0], dark = [0.84, 0.87, 0.97], warm = [1.07, 0.95, 0.82], cool = [0.8, 0.86, 1.02],
  rim = [0.22, 0.26, 0.4], rimK = 0.6, fireRim = [0.95, 0.55, 0.24] } = {}) {
  const md = new THREE.Vector3(...arr(moonDir)).normalize();
  return (x, y, c3) => {
    c3.updateMatrixWorld(); const inv = c3.matrixWorldInverse, P = new THREE.Vector3(...T3(x, y, 1.0)), dP = -P.clone().applyMatrix4(inv).z, sxP = P.clone().project(c3).x;
    // the strongest fire: its warmth on the near side (k), the side it is on (screen), whether it is behind the figure
    let best = null;
    for (const f of fires) { const d = Math.hypot(x - f.at[0], y - f.at[1]), reach = f.reach ?? 3.2, k = (f.k ?? 1) * (1 - sm((d - reach * 0.45) / (reach * 1.9)));
      if (!best || k > best.k) { const FP = new THREE.Vector3(...T3(f.at[0], f.at[1], f.z ?? 0.6)), dF = -FP.clone().applyMatrix4(inv).z; best = { k, right: FP.clone().project(c3).x > sxP, behind: sm((dF - dP - 0.2) / 0.8), d, FP }; } }
    // lanterns: a gentler warm lift on the side toward them
    let lk = 0, lright = false, LP = null;
    for (const l of lamps) { const d = Math.hypot(x - l.at[0], y - l.at[1]), r = l.r ?? 3, w = (l.k ?? 0.6) * (1 - Math.min(1, d / r)) ** 2;
      if (w > lk) { lk = w; LP = new THREE.Vector3(...T3(l.at[0], l.at[1], l.z ?? 1.2)); lright = LP.clone().project(c3).x > sxP; } }
    const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
    const fk = best ? best.k * (1 - 0.65 * best.behind) : 0;
    // away from every fire the drawing settles a little darker and cooler (dark); near one both sides lift to base
    const amb = mix(dark, base, Math.max(fk, lk * 0.8));
    let near = mix(amb, warm, fk), far = mix(amb, warm, fk * 0.18);
    const right = best && best.k >= lk ? best.right : lright;
    if (lk > fk) { near = mix(amb, warm, lk * 0.75); far = mix(amb, warm, lk * 0.12); }
    const rimOf = () => { const rk = best ? Math.min(1, best.k * 1.4) * (1 + 0.6 * best.behind) : 0;
      return rk > 0.15 ? { rimCol: fireRim.map((v) => v * rk), rimToward: best.FP.toArray(), rimK: 0.7 } : { rimCol: rim, rimToward: T3(md.x * 60 + x, md.y * 60 + y, md.z * 60), rimK }; };
    // (round 10) a soft warm-to-cool falloff ACROSS the figure toward the light (not one flat tint per side): the far side
    // a touch cooler than the ambient, the tint line pointing at the fire (low: the lower body and the near hand warm
    // first) over about 2 u each way from the chest (core.js tintDir / tintSpan)
    const src = lk > fk ? LP : best && fk > 0.04 ? best.FP : null;
    if (src) {
      const k = Math.max(fk, lk * 0.75), pn = P.clone().project(c3), qn = src.clone().project(c3); let dx = (qn.x - pn.x) * c3.aspect, dy = -(qn.y - pn.y);
      if (Math.abs(dx) < 0.02) dx = right ? 0.05 : -0.05;
      // mostly across (the face keeps the side-to-side mix it always had), tipped down toward a low flame by a third
      const m = Math.hypot(dx, dy) || 1; dx /= m; dy = Math.max(-0.35, Math.min(0.35, dy / m)) ; 
      const farC = mix(far, cool, 0.28 * k);
      return Object.assign({ tintA: farC, tintB: near, tintDir: [dx, dy], tintSpan: 2.3 - 0.4 * k, tintAtU: 2.3 }, rimOf());
    }
    const out = { tintA: right ? far : near, tintB: right ? near : far };
    return Object.assign(out, rimOf());
  };
}
