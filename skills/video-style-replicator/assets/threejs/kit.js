// kit.js - clay materials, a merging builder (bevelled boxes, profiles), labels anchored in 3D
import { THREE, hash, clamp } from './engine.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export const col = h => new THREE.Color(h);
// clay: matt grey-blue with a plaster grain in world space; kind 'brick' = real brick courses, 'wood' = planks, 'silk' = damask wall
export function clay(hex, { rough = .86, metal = 0, grain = 1, kind = '', emissive = null, ei = 1, vc = true, side = THREE.FrontSide, map = null, bump = 0 } = {}) {
  const m = new THREE.MeshStandardMaterial({ color: hex, roughness: rough, metalness: metal, vertexColors: vc, side, map }); if (emissive !== null) { m.emissive = col(emissive); m.emissiveIntensity = ei; }
  if (grain || kind) {
    m.onBeforeCompile = s => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;').replace('#include <project_vertex>', '#include <project_vertex>\nvec4 wp_ = vec4(transformed, 1.);\n#ifdef USE_INSTANCING\nwp_ = instanceMatrix * wp_;\n#endif\nvWP = (modelMatrix * wp_).xyz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vWP; float h3(vec3 p){ p = fract(p*.1031); p += dot(p, p.zyx + 31.32); return fract((p.x+p.y)*p.z); }
        float n3(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
        { vec3 gn = normalize(cross(dFdx(vWP), dFdy(vWP))); vec3 ag = abs(gn); float far = clamp(length(fwidth(vWP)) * 30., 0., 1.);
          float g = (n3(vWP*38.)-.5)*.16*(1.-far) + (n3(vWP*9.)-.5)*.12 + (n3(vWP*1.3)-.5)*.14; diffuseColor.rgb *= 1. + g*${(+grain).toFixed(2)};
          ${kind === 'brick' ? `if(ag.y < .5){ float u = ag.x > ag.z ? vWP.z : vWP.x; float v = vWP.y; float row = floor(v/.085); u += mod(row, 2.)*.125; vec2 id = vec2(floor(u/.25), row); vec2 q = vec2(fract(u/.25)*.25, fract(v/.085)*.085);
            float e = min(min(q.x, .25-q.x), min(q.y, .085-q.y)); float w = fwidth(v)*1.2 + .001; float mo = 1. - smoothstep(.006-w*.3, .008+w, e); float k = 1. - clamp((w-.004)/.05, 0., 1.); float t = h3(vec3(id, 3.7));
            diffuseColor.rgb *= mix(1., (.80 + t*.36) * mix(1., .62, mo), .35 + .65*k); }` : ''}
          ${kind === 'wood' ? `{ float u = vWP.x/.16; float id = floor(u); float e = min(fract(u), 1.-fract(u))*.16; diffuseColor.rgb *= (.86 + .26*h3(vec3(id, floor(vWP.z/1.7 + h3(vec3(id,1.,2.))*3.), 5.))) * mix(.5, 1., smoothstep(.002, .006 + fwidth(vWP.x), e)); }` : ''}
          ${kind === 'silk' ? `if(ag.y < .5){ float u = ag.x > ag.z ? vWP.z : vWP.x; float s = abs(fract(u/.22)-.5)*2.; float aw = fwidth(u)/.22*2.; float st = smoothstep(.5-aw, .5+aw, s); vec2 q = vec2(u, vWP.y)/vec2(.44,.5); q.y += mod(floor(q.x),2.)*.5; vec2 f = (fract(q)-.5)*vec2(.44,.5); float r = length(f), an = atan(f.y, f.x); float aa = fwidth(u)*1.3 + .002; float pr = .058*(.62 + .38*cos(an*4.)); float o = smoothstep(aa, -aa, r - pr) - .7*smoothstep(aa, -aa, r - pr*.55) + smoothstep(aa, -aa, abs(r - .082) - .0035)*.7; o = clamp(o, 0., 1.) * clamp(1.3 - aa*22., 0., 1.); diffuseColor.rgb *= (1. + .17*o) * (.95 + .07*st*clamp(1.4 - aw*2., 0., 1.)); }` : ''} }`);
    }; m.customProgramCacheKey = () => 'clay' + kind + grain;
  }
  return m;
}
export const bbox = o => new THREE.Box3().setFromObject(o);
export class Builder {
  constructor(scene) { this.scene = scene; this.b = new Map(); this.group = new THREE.Group(); scene.add(this.group); }
  add(geo, mat, tone = 1, m = null) { geo = geo.index ? geo.toNonIndexed() : geo; if (m) geo.applyMatrix4(m); ['uv', 'uv1', 'uv2', 'tangent'].forEach(k => geo.deleteAttribute(k)); if (!geo.attributes.normal) geo.computeVertexNormals();
    const n = geo.attributes.position.count, c = new Float32Array(n * 3).fill(tone); if (Array.isArray(tone)) for (let i = 0; i < n; i++) { c[i * 3] = tone[0]; c[i * 3 + 1] = tone[1]; c[i * 3 + 2] = tone[2]; } geo.setAttribute('color', new THREE.BufferAttribute(c, 3)); if (!this.b.has(mat)) this.b.set(mat, []); this.b.get(mat).push(geo); return this; }
  // box by its centre-bottom: x, y (bottom), z, width, height, depth
  box(x, y, z, w, h, d, mat, { ry = 0, rx = 0, rz = 0, tone = 1, bev = .012 } = {}) { const r = Math.min(bev, w * .3, h * .3, d * .3); const g = r > .002 ? new RoundedBoxGeometry(w, h, d, 1, r) : new THREE.BoxGeometry(w, h, d);
    const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y + h / 2, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ')), new THREE.Vector3(1, 1, 1)); return this.add(g, mat, tone, m); }
  cyl(x, y, z, r0, r1, h, mat, { seg = 20, tone = 1, rx = 0, ry = 0, rz = 0 } = {}) { const g = new THREE.CylinderGeometry(r1, r0, h, seg); return this.add(g, mat, tone, new THREE.Matrix4().compose(new THREE.Vector3(x, y + h / 2, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(1, 1, 1))); }
  rod(a, b, r, mat, { seg = 10, tone = 1, r1 = r } = {}) { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), L = d.length(); const g = new THREE.CylinderGeometry(r1, r, L, seg); return this.add(g, mat, tone, new THREE.Matrix4().compose(A.add(B).multiplyScalar(.5), new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()), new THREE.Vector3(1, 1, 1))); }
  lathe(x, y, z, pts, mat, { seg = 28, tone = 1, s = 1 } = {}) { const g = new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0] * s, p[1] * s)), seg); return this.add(g, mat, tone, new THREE.Matrix4().makeTranslation(x, y, z)); }
  poly(pts, h, mat, m, { tone = 1, bev = 0, holes = [] } = {}) { const s = new THREE.Shape(pts.map(p => new THREE.Vector2(...p))); holes.forEach(q => s.holes.push(new THREE.Path(q.map(p => new THREE.Vector2(...p))))); const g = new THREE.ExtrudeGeometry(s, { depth: h, bevelEnabled: bev > 0, bevelSize: bev, bevelThickness: bev, bevelSegments: 2, curveSegments: 18 }); return this.add(g, mat, tone, m); }
  done(parent = this.group) { const out = []; this.b.forEach((gs, mat) => { const g = mergeGeometries(gs, false), m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true; parent.add(m); out.push(m); }); this.b.clear(); return out; }
}
const loader = new GLTFLoader(), cache = {};
export const glb = url => cache[url] || (cache[url] = loader.loadAsync(url));
// a downloaded model as clay: one material (or by a rule on the material name), scaled to a real size, standing on y = 0, centred
export async function model(url, { size, axis = 'y', mat, rule, ry = 0, rx = 0, rz = 0, keep = null } = {}) {
  const g = await glb(url), o = g.scene.clone(true), root = new THREE.Group(), inner = new THREE.Group(); inner.add(o); inner.rotation.set(rx, ry, rz); root.add(inner); root.updateMatrixWorld(true);
  const kill = []; o.traverse(m => { if (m.isMesh) { const u = rule ? rule(m.material.name, m.name, m) : mat; if (u === false || (keep && !keep(m.material.name, m.name))) { kill.push(m); return; } m.material = u || mat; m.castShadow = m.receiveShadow = true; if (!m.geometry.attributes.normal) m.geometry.computeVertexNormals(); if (m.material.vertexColors) { const n = m.geometry.attributes.position.count; m.geometry = m.geometry.clone(); m.geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(1), 3)); } } }); kill.forEach(m => m.parent.remove(m));
  let b = bbox(root); const s = size / (axis === 'x' ? b.max.x - b.min.x : axis === 'z' ? b.max.z - b.min.z : b.max.y - b.min.y); inner.scale.setScalar(s); root.updateMatrixWorld(true); b = bbox(root); inner.position.set(-(b.min.x + b.max.x) / 2, -b.min.y, -(b.min.z + b.max.z) / 2); root.updateMatrixWorld(true); root.userData.box = bbox(root); return root;
}
const texLoader = new THREE.TextureLoader();
export const tex = async url => { const t = await texLoader.loadAsync(url); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t; };
