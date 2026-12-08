// (round 10: review rejected this recipe, "the lighting of round 8 was better"; the sets went back to round 8's lights,
// see lampSide() below. glowPool is still used by the barn and banktown.)
// (round 9, helper C) The INTERIOR LIGHT RECIPE: a bright, clean, Rover-like room with the lamp as an accent, not the only
// light. Rover's rooms (mag_093 / mag_094 / doom_041) are lit almost flat: an even warm-neutral fill, a soft key that
// still casts shadows, the practical lamps as warm pools and glows on top, low saturation, very little murk. Ours (round 8)
// were lit by one warm point light with physical fall-off over a 0.9 hemisphere (0.29 of the albedo in the shade): murky
// corners (murk 28-50 %) and orange everything (sat 0.7+).
//
// API (Blender coordinates for positions: x right, y away from the camera, z up):
//
//   interiorPipe({ sat, exposure, contrast, lift, vig, vigCol, ao, aoTint, bloom })  -> pipeOpt for a set module
//       defaults: sat 0.86, exposure 1.0, contrast 0.97, lift [0.025, 0.02, 0.015] (raises p05), vig 0.14, ao blend 0.32
//       (the ambient occlusion stays: the contact darkening in corners and under shelves, just lighter)
//
//   roomLight(S, fx, {
//     fill:   { sky, ground, k }                         the even room fill (a HemisphereLight). k 2.0-2.6: the shade side of
//                                                        every surface sits at 0.65-0.8 of its albedo. This is what removes murk.
//     key:    { from: [x,y,z], to: [x,y,z], color, k,    a soft directional key (window light, or the lamp's overall throw);
//               shadow: { size, radius, box, bias } }    it gives the cast shadows (puppet proxies, props). k 0.6-1.6
//     bounce: [{ at: [x,y,z], color, k, r }]            point fills without shadows (light off the front wall, a bright floor)
//     lamps:  [{ at: [x,y,z], color, k, r, decay,       the practical lamps: a warm point light each (k in candela-ish units,
//               shadow: { size, radius },                r = range, 0 = infinite), flickering on twos (flicker = amplitude);
//               flicker, seed,                           pools: soft additive glow decals [{ on: 'back'|'floor'|'left'|'right',
//               pools: [{ on, at, r, a, color }],        at: [x,y,z] centre, r radius (m), a opacity }] (the warm pool on the wall
//               puppet: { r, k, color } }]               behind / the floor under the lamp: an accent, it does not need the
//                                                        light itself to be strong); puppet: the figures near it warm up
//                                                        (world.lamps format, see cast.js lampLift)
//   })  ->  { update(t), lamps (world.lamps list), lights: { fill, key, bounce: [], lamps: [] }, pool(i) }
//
//   puppetLight({ warm, cool, rim, rimK, toward })  ->  a world.light() function: the puppets' left/right tints. Flat and
//       nearly neutral, like Rover's figures: tintA (picture left) 1.0 / 0.97 / 0.92, tintB 0.9 / 0.89 / 0.9 by default;
//       warm in 0..1 pushes tintA toward the lamp colour, rim is the rim colour toward `toward` (Blender point)
//
//   glowPool(fx, { on, at, r, a, color })  ->  mesh: one soft additive radial decal (on the back wall plane y = at[1], the
//       floor z = at[2], or a side wall x = at[0]); depth-tested, so props in front of the wall hide it
//
// Typical use in a set module:
//   export const pipeOpt = interiorPipe({ sat: 0.85 });
//   const RL = roomLight(S, fx, { fill: { sky: '#fff2e0', ground: '#b09070', k: 2.3 }, key: { from: [-3, -4, 5], to: [0, 2, 0], k: 1.1 },
//                                lamps: [{ at: [lx, ly, lz], k: 4, pools: [{ on: 'back', at: [lx, WALL, lz + 0.3], r: 1.4, a: 0.3 }], puppet: { r: 2.5, k: 0.25 } }] });
//   return { lamps: RL.lamps, light: puppetLight({ warm: 0.2 }), update(t, cam) { RL.update(t); ... } };
import { THREE, rng, canvasTex } from './core.js';

const T3 = (x, y, z = 0) => [x, z, -y];
const col = (c) => (Array.isArray(c) ? new THREE.Color(...c) : new THREE.Color(c));

export function interiorPipe({ sat = 0.86, exposure = 1.0, contrast = 0.97, lift = [0.025, 0.02, 0.015], gain = [1, 1, 1], vig = 0.14, vigCol = [0.16, 0.12, 0.1],
  ao = 0.32, aoRadius = 0.6, aoTint = '#3a2c24', bloom = 0.6, shadowTint = [0, 0, 0], highTint = [0, 0, 0] } = {}) {
  return {
    ao: { radius: aoRadius, blend: ao, tint: aoTint },
    bloom: { selective: true, strength: bloom, radius: 0, factors: [0.4, 0.35, 0.18, 0.05, 0.0] },
    grade: { tm: 1, toe: 0, exposure, sat, contrast, lift, gain, vig, vigCol, shadowTint, highTint },
  };
}

let poolTexC = null;
function poolTex() {
  if (poolTexC) return poolTexC;
  poolTexC = canvasTex(256, 256, (g, w, h) => {
    const gr = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,0.62)'); gr.addColorStop(0.55, 'rgba(255,255,255,0.22)'); gr.addColorStop(0.8, 'rgba(255,255,255,0.06)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
  }, { linear: true });
  return poolTexC;
}
export function glowPool(fx, { on = 'back', at, r = 1.2, a = 0.3, color = '#ffc884', sx = 1, sy = 1 }) {
  const m = new THREE.MeshBasicMaterial({ map: poolTex(), color: col(color), transparent: true, opacity: a, blending: THREE.AdditiveBlending, depthWrite: false, fog: false });
  const me = new THREE.Mesh(new THREE.PlaneGeometry(2 * r * sx, 2 * r * sy), m);
  const [x, y, z] = at;
  if (on === 'back') { me.position.set(...T3(x, y - 0.012, z)); }
  else if (on === 'floor') { me.position.set(...T3(x, y, z + 0.012)); me.rotation.x = -Math.PI / 2; }
  else if (on === 'left') { me.position.set(...T3(x + 0.012, y, z)); me.rotation.y = Math.PI / 2; }
  else if (on === 'right') { me.position.set(...T3(x - 0.012, y, z)); me.rotation.y = -Math.PI / 2; }
  me.renderOrder = 4; me.frustumCulled = false; fx.add(me); return me;
}

export function roomLight(S, fx, { fill = {}, key = null, bounce = [], lamps = [] } = {}) {
  const out = { fill: null, key: null, bounce: [], lamps: [] };
  const F = Object.assign({ sky: '#fff1de', ground: '#a8886c', k: 2.3 }, fill);
  out.fill = new THREE.HemisphereLight(col(F.sky), col(F.ground), F.k); S.add(out.fill);
  if (key) {
    const K = Object.assign({ color: '#fff0dc', k: 1.1, from: [-3, -5, 6], to: [0, 1.5, 0] }, key), sh = Object.assign({ size: 2048, radius: 5, box: 8, bias: -0.0008, near: 0.5, far: 40 }, key.shadow || {});
    const L = new THREE.DirectionalLight(col(K.color), K.k); L.position.set(...T3(...K.from)); L.target.position.set(...T3(...K.to)); S.add(L, L.target);
    if (key.shadow !== false) { L.castShadow = true; L.shadow.mapSize.set(sh.size, sh.size); Object.assign(L.shadow.camera, { left: -sh.box, right: sh.box, top: sh.box, bottom: -sh.box, near: sh.near, far: sh.far });
      L.shadow.radius = sh.radius; L.shadow.bias = sh.bias; L.shadow.normalBias = 0.03; L.shadow.camera.layers.enable(1); }
    out.key = L;
  }
  for (const b of bounce) { const L = new THREE.PointLight(col(b.color || '#ffe8cc'), b.k ?? 4, b.r ?? 0, b.decay ?? 2); L.position.set(...T3(...b.at)); S.add(L); out.bounce.push(L); }
  const items = lamps.map((lp, i) => {
    const L = new THREE.PointLight(col(lp.color || '#ffcf90'), lp.k ?? 4, lp.r ?? 0, lp.decay ?? 2); L.position.set(...T3(...lp.at)); S.add(L);
    if (lp.shadow) { const sh = Object.assign({ size: 512, radius: 8 }, lp.shadow); L.castShadow = true; L.shadow.mapSize.set(sh.size, sh.size); L.shadow.radius = sh.radius; L.shadow.bias = -0.003; L.shadow.normalBias = 0.04; L.shadow.camera.near = 0.1; L.shadow.camera.far = 20; L.shadow.camera.layers.enable(1); }
    const pools = (lp.pools || []).map((p) => { const me = glowPool(fx, Object.assign({ color: lp.poolColor || '#ffc884' }, p)); return { me, a: p.a ?? 0.3 }; });
    out.lamps.push(L);
    return { L, k: L.intensity, flick: lp.flicker ?? 0.12, seed: lp.seed ?? i * 13 + 5, pools, follow: lp.follow || null };
  });
  const worldLamps = lamps.filter((lp) => lp.puppet).map((lp) => ({ at: [lp.at[0], lp.at[1]], r: lp.puppet.r ?? 2.6, k: lp.puppet.k ?? 0.25, color: lp.puppet.color || [1.06, 0.93, 0.76] }));
  return {
    lights: out, lamps: worldLamps,
    // flicker on twos (a drawing grid of 12 a second); pools breathe with their lamp. follow(t) -> three.js position, for
    // a swinging lantern
    update(t) {
      const n2 = Math.floor(t * 12 + 1e-6);
      for (const it of items) { const r = 0.5 + 0.2 * Math.sin(t * 2.1 + it.seed) + 0.1 * Math.sin(t * 4.7 + it.seed * 2.3),   // (owner: light popping on things) a slow breath, not a random value per drawing
        f = 1 - it.flick * 0.5 + it.flick * r; it.L.intensity = it.k * f; for (const p of it.pools) p.me.material.opacity = p.a * (0.88 + 0.24 * (f - (1 - it.flick * 0.5)) / Math.max(1e-3, it.flick));
        if (it.follow) it.L.position.copy(it.follow(t)); }
    },
    pool(i) { return items[i]; },
  };
}

// (round 10) BACK TO ROUND 8: review preferred round 8's lamp-lit rooms, so jail / tent / saloon / bank light their rooms
// with round 8's own lights again (in each set: hemisphere, the lamp as a shadowed point key, its bounce fill, the moon /
// the sun) and no longer use roomLight / puppetLight / interiorPipe (kept above for reference). What is new is the figures'
// FALLOFF toward the lamp: round 8 gave every figure one fixed warm-left / cool-right pair; lampSide() keeps round 8's two
// tints (near = round 8's tintA, far = its tintB) but runs the warm-to-cool gradient across each figure toward the lamp on
// screen (core.js tintDir), so a figure right of the lamp is warm on its left, a figure left of it warm on its right, and
// one under it warm from the top. Positions in Blender coordinates.
//   lampSide({ lamp: [x, y, z], near, far, rim, rimK, span, atU, minX })  ->  world.light(x, y, cam)
//     span (u): half length of the gradient (2.4); atU: its centre above the feet (2.6); minX: the least sideways share of
//     the direction (0.45: the face keeps a side-to-side mix even with the lamp straight above)
//     lamp may also be a list of lamps [[x, y, z], ...]: each figure takes the nearest one (ground distance)
export function lampSide({ lamp, near = [1.0, 0.86, 0.7], far = [0.66, 0.66, 0.84], rim = [0.42, 0.26, 0.12], rimK = 0.85, span = 2.4, atU = 2.6, minX = 0.45, byX = null } = {}) {
  const list = Array.isArray(lamp[0]) ? lamp : [lamp];
  return (x, y, c3) => {
    let lp = list[0]; for (const q of list) if (Math.hypot(q[0] - x, q[1] - y) < Math.hypot(lp[0] - x, lp[1] - y)) lp = q;
    const Q = new THREE.Vector3(...T3(...lp)), rt = T3(...lp);
    const o = { tintA: far.slice(), tintB: near.slice(), rimCol: rim.slice(), rimToward: rt, rimK, tintSpan: span, tintAtU: atU };
    if (c3 && c3.isCamera) {
      c3.updateMatrixWorld(); const pn = new THREE.Vector3(...T3(x, y, 1.0)).project(c3), qn = Q.clone().project(c3);
      let dx = (qn.x - pn.x) * (c3.aspect || 1.78), dy = -(qn.y - pn.y); const m = Math.hypot(dx, dy) || 1; dx /= m; dy /= m;
      if (Math.abs(dx) < minX) { dx = (dx < 0 ? -1 : 1) * minX; dy = Math.sign(dy) * Math.sqrt(1 - minX * minX); }
      o.tintDir = [dx, dy];
    } else { o.tintA = near.slice(); o.tintB = far.slice(); }   // no camera: round 8's warm-left pair
    if (byX) Object.assign(o, byX(x, y, o) || {});
    return o;
  };
}

// the figures' light: flat and nearly neutral (Rover's figures read as their own colours); warm toward the lamp side
export function puppetLight({ warm = 0.15, a = [1.0, 0.97, 0.92], b = [0.9, 0.89, 0.91], lampCol = [1.06, 0.9, 0.7], rim = [0.16, 0.11, 0.06], rimK = 0.6, toward = [0, 3, 2.5], byX = null } = {}) {
  const A = a.map((v, i) => v + (lampCol[i] - v) * warm), rt = T3(...toward);
  return (x, y) => { const o = { tintA: A.slice(), tintB: b.slice(), rimCol: rim.slice(), rimToward: rt, rimK };
    if (byX) Object.assign(o, byX(x, y, o) || {}); return o; };
}
