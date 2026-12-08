// (round 10, helper B) BACKDROP EDGE: a static check for far layers whose end or top lands inside the frame.
// A review found a hard-edged dark band on the right of a close-up: a haze strip (an arc of a ring) ended at the subject's
// depth, so the frame showed haze on one side of a vertical line and none on the other. Every flat layer meant to read as
// an endless backdrop is tagged where it is built:
//   mesh.userData.backdrop = 'name' (or true)
//   mesh.userData.backdropEdges = [{ side: 'left' | 'right' | 'top', name?, pts: [[x, y, z], ...] (mesh-local three.js
//     coords), a?: [alpha per point] }]   explicit ends, for vertex-coloured / merged layers (World.bake carries them)
//   otherwise the edges are found on the geometry: boundary edges classified by uv (u = 0 left end, u = 1 right end,
//   v = 1 top; the foot, v = 0, is not checked). mesh.userData.backdropSides limits the sides (ring tiles: inner seams).
// At the first and last frame of the shot each edge is sampled; a sample counts when it is inside the frame (2 px in),
// in front of the camera, opaque enough to read (texture alpha x opacity x vertex alpha >= 0.05: a soft, feathered end
// or a haze top that fades to nothing passes) and not hidden by nearer geometry (a ray from the camera: the first opaque
// hit that is drawn over the layer: depth-writing, or drawn later in the pass order bg -> scene -> fx). An edge whose
// visible samples span 2 % of the frame height or more is reported:
//   BACKDROP EDGE: <name> <side> end x=<px of 960> (y <px>-<px> of 540, <pass>, first|last|first+last frame)
// Characters (2D puppets) are not counted as occluders.
import { THREE } from './core.js';

const RW = 960, RH = 540, MARGIN = 2, MIN_LEN = 0.02 * RH, MIN_ALPHA = 0.05;
const pix = new WeakMap();
function texPixels(tex) {
  if (pix.has(tex)) return pix.get(tex);
  let out = null;
  try {
    const im = tex.image, w = im && (im.width || im.videoWidth), h = im && (im.height || im.videoHeight);
    if (w && h) {
      let g = im.getContext ? im.getContext('2d') : null;
      if (!g) { const c = document.createElement('canvas'); c.width = w; c.height = h; g = c.getContext('2d'); g.drawImage(im, 0, 0); }
      out = { w, h, d: g.getImageData(0, 0, w, h).data };
    }
  } catch (e) { out = null; }
  pix.set(tex, out); return out;
}
// alpha of a material at a uv (1 when it cannot be read)
function matAlpha(m, uv) {
  if (!m || m.visible === false) return 0;
  if (m.isShaderMaterial && m.transparent && !m.depthWrite) return 0.3;   // soft shader glows (glowBand): never an occluder
  let a = m.transparent ? m.opacity ?? 1 : 1;
  const tex = m.map;
  if (tex && uv && (m.transparent || m.alphaTest > 0)) {
    const P = texPixels(tex);
    if (P) { if (tex.matrixAutoUpdate) tex.updateMatrix(); const q = uv.clone(); tex.transformUv(q); const x = Math.min(P.w - 1, Math.max(0, Math.floor(q.x * P.w))), y = Math.min(P.h - 1, Math.max(0, Math.floor(q.y * P.h))); a *= P.d[(y * P.w + x) * 4 + 3] / 255; }
  }
  return a;
}
// vertex alpha (colour attribute with 4 components) at a ray hit: the range / mist strips fade by vertex
const tri = new THREE.Triangle(), bc = new THREE.Vector3();
function hitVertexAlpha(h) {
  const g = h.object.geometry, c = g && g.attributes.color; if (!c || c.itemSize !== 4 || !h.face) return 1;
  const p = g.attributes.position, P = (i) => new THREE.Vector3(p.getX(i), p.getY(i), p.getZ(i)), q = h.object.worldToLocal(h.point.clone());
  tri.set(P(h.face.a), P(h.face.b), P(h.face.c)); tri.getBarycoord(q, bc);
  return c.getW(h.face.a) * bc.x + c.getW(h.face.b) * bc.y + c.getW(h.face.c) * bc.z;
}
const visibleChain = (o) => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };
const matOf = (me, fi) => (Array.isArray(me.material) ? me.material[(me.geometry.groups.find((g) => fi * 3 >= g.start && fi * 3 < g.start + g.count) || { materialIndex: 0 }).materialIndex] : me.material);

// boundary edges of an indexed or soup geometry with uv, classified by uv
function autoEdges(me) {
  const g = me.geometry, pos = g.attributes.position, uv = g.attributes.uv; if (!pos || !uv) return [];
  const n = g.index ? g.index.count : pos.count, I = (k) => (g.index ? g.index.getX(k) : k);
  const key = (i) => `${pos.getX(i).toFixed(3)},${pos.getY(i).toFixed(3)},${pos.getZ(i).toFixed(3)}`;
  const cnt = new Map();
  for (let k = 0; k + 2 < n; k += 3) for (const [a, b] of [[I(k), I(k + 1)], [I(k + 1), I(k + 2)], [I(k + 2), I(k)]]) {
    const ka = key(a), kb = key(b), e = ka < kb ? ka + '|' + kb : kb + '|' + ka;
    const c = cnt.get(e); if (c) c.n++; else cnt.set(e, { n: 1, a, b });
  }
  const sides = me.userData.backdropSides || ['left', 'right', 'top'], eps = 1e-3, out = [];
  for (const { n: c, a, b } of cnt.values()) {
    if (c !== 1) continue;
    const ua = uv.getX(a), ub = uv.getX(b), va = uv.getY(a), vb = uv.getY(b);
    const side = ua < eps && ub < eps ? 'left' : ua > 1 - eps && ub > 1 - eps ? 'right' : va > 1 - eps && vb > 1 - eps ? 'top' : null;
    if (!side || !sides.includes(side)) continue;
    out.push({ side, pts: [[pos.getX(a), pos.getY(a), pos.getZ(a)], [pos.getX(b), pos.getY(b), pos.getZ(b)]], uv: [[ua, va], [ub, vb]] });
  }
  return out;
}

// draw-order rank: bg (0) < scene (1) < fx (2); inside a pass opaque before transparent, then renderOrder
const rank = (pass, me) => [pass, me.material && me.material.transparent ? 1 : 0, me.renderOrder || 0];
const later = (A, B) => { for (let i = 0; i < 3; i++) if (A[i] !== B[i]) return A[i] > B[i]; return false; };

export function backdropEdgeCheck({ scenes, cam, update, times }) {
  const passes = [['bg', scenes.bg], ['scene', scenes.scene], ['fx', scenes.fx]].filter(([, s]) => s), passIx = { bg: 0, scene: 1, fx: 2 };
  const tagged = [], occluders = [];
  for (const [pn, s] of passes) s.traverse((o) => {
    if (!o.isMesh) return;
    if (o.userData.backdrop) tagged.push({ me: o, pass: pn });
    if (pn !== 'fx' || (o.material && o.material.depthWrite)) occluders.push(o);
  });
  if (!tagged.length) return [];
  const edges = [];
  for (const { me, pass } of tagged) {
    const nm = typeof me.userData.backdrop === 'string' ? me.userData.backdrop : me.name || 'backdrop';
    const list = me.userData.backdropEdges ? me.userData.backdropEdges.map((e) => ({ side: e.side, name: e.name || nm, pts: e.pts, a: e.a })) : autoEdges(me).map((e) => Object.assign(e, { name: nm }));
    for (const e of list) edges.push(Object.assign(e, { me, pass }));
  }
  const ray = new THREE.Raycaster(), hits = new Map(), v = new THREE.Vector3(), w = new THREE.Vector3(), dir = new THREE.Vector3(), uvv = new THREE.Vector2();
  times.forEach((t, ti) => {
    update(t); cam.updateMatrixWorld(true); for (const [, s] of passes) s.updateMatrixWorld(true);
    const camPos = cam.getWorldPosition(new THREE.Vector3()); ray.layers.mask = cam.layers.mask;
    for (const e of edges) {
      const { me } = e; if (!visibleChain(me) || !me.layers.test(cam.layers)) continue;
      const R0 = rank(passIx[e.pass], me), seg = [];
      // samples along the polyline, about every 6 px on the screen
      for (let i = 0; i + 1 < e.pts.length; i++) {
        const A = new THREE.Vector3(...e.pts[i]).applyMatrix4(me.matrixWorld), B = new THREE.Vector3(...e.pts[i + 1]).applyMatrix4(me.matrixWorld);
        const pa = A.clone().project(cam), pb = B.clone().project(cam), len = Math.hypot((pa.x - pb.x) * RW, (pa.y - pb.y) * RH) / 2;
        const k = Math.max(2, Math.min(96, Math.ceil((Number.isFinite(len) ? len : 96) / 6)));
        for (let j = 0; j <= k; j++) {
          const f = j / k; v.lerpVectors(A, B, f); w.copy(v).applyMatrix4(cam.matrixWorldInverse); if (w.z > -cam.near) { seg.push(null); continue; }
          const p = v.clone().project(cam), x = ((p.x + 1) / 2) * RW, y = ((1 - p.y) / 2) * RH;
          if (x < MARGIN || x > RW - MARGIN || y < MARGIN || y > RH - MARGIN) { seg.push(null); continue; }
          let al = e.a ? e.a[i] + (e.a[i + 1] - e.a[i]) * f : 1;
          if (e.uv) { uvv.set(e.uv[0][0] + (e.uv[1][0] - e.uv[0][0]) * f, e.uv[0][1] + (e.uv[1][1] - e.uv[0][1]) * f); al *= matAlpha(me.material, uvv); } else al *= matAlpha(me.material, null);
          if (al < MIN_ALPHA) { seg.push(null); continue; }
          seg.push({ P: v.clone(), x, y });
        }
        seg.push(null);
      }
      // occlusion: rays only for the candidates (at most 48 per edge, spread evenly; a skipped one takes its neighbour's verdict)
      const cand = seg.filter(Boolean), stride = Math.max(1, Math.ceil(cand.length / 48));
      let last = true;
      cand.forEach((s, i) => {
        if (i % stride) { s.vis = last; return; }
        const d = s.P.distanceTo(camPos); dir.copy(s.P).sub(camPos).normalize(); ray.set(camPos, dir); ray.near = cam.near; ray.far = d * 0.995 - 0.05;
        let hidden = false;
        for (const h of ray.intersectObjects(occluders, false)) {
          const o = h.object; if (o === me && !me.userData.backdropEdges) continue;
          if (!visibleChain(o) || !o.layers.test(cam.layers)) continue;
          const m = matOf(o, h.faceIndex ?? 0); if (!m || m.visible === false || m.colorWrite === false) continue;
          if (matAlpha(m, h.uv || null) * hitVertexAlpha(h) < 0.5) continue;
          const R1 = rank(passIx[o.parent && scenes.fx && isIn(o, scenes.fx) ? 'fx' : isIn(o, scenes.bg) ? 'bg' : 'scene'], o);
          if ((m.depthWrite && me.material.depthTest !== false) || later(R1, R0) || o === me) { hidden = true; break; }
        }
        s.vis = !hidden; last = s.vis;
      });
      // visible runs: screen length of consecutive visible samples
      let lenV = 0, xs = [], ys = [], prev = null;
      for (const s of seg) {
        if (!s || !s.vis) { prev = null; continue; }
        if (prev) lenV += Math.hypot(s.x - prev.x, s.y - prev.y);
        xs.push(s.x); ys.push(s.y); prev = s;
      }
      if (lenV < MIN_LEN) continue;
      const k = `${e.name}|${e.side}|${e.pass}`, r = hits.get(k) || { e, x: [], y: [], f: [] };
      r.x.push(xs.reduce((a, b) => a + b, 0) / xs.length, Math.min(...xs), Math.max(...xs)); r.y.push(Math.min(...ys), Math.max(...ys)); r.f.push(ti); hits.set(k, r);
    }
  });
  const out = [];
  for (const { e, x, y, f } of hits.values()) {
    const xmin = Math.min(...x.filter((_, i) => i % 3 === 1)), xmax = Math.max(...x.filter((_, i) => i % 3 === 2)), xm = x.filter((_, i) => i % 3 === 0);
    const xs = e.side === 'top' ? `x=${xmin.toFixed(0)}-${xmax.toFixed(0)}` : `x=${xm.map((q) => q.toFixed(0)).join('->')}`;
    const fr = [...new Set(f)].map((i) => (i === 0 ? 'first' : 'last')).join('+');
    out.push(`BACKDROP EDGE: ${e.name} ${e.side} ${e.side === 'top' ? 'edge' : 'end'} ${xs} of ${RW} (y ${Math.min(...y).toFixed(0)}-${Math.max(...y).toFixed(0)} of ${RH}, ${e.pass}, ${fr} frame)`);
  }
  return out;
}
function isIn(o, s) { for (let p = o; p; p = p.parent) if (p === s) return true; return false; }
