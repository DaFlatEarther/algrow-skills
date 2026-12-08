// One shot of a sequence, described as data (shots.json), rendered by a set module. This is the page side of the
// production renderer: the driver (render.py) opens page.html?scene=NAME and calls window.renderFrame(t).
//
// Shot list entry:
//   { scene, set, start, end,                         seconds in the film (the shot lasts end - start)
//     camera: { center: [x, y], z?, width, eye, lens?, tilt?, facing? (deg), move: { type: 'truck' | 'push', pxPerSec | rate, dir } },
//     cast:   [{ who, at: [x, y], h?, o: { roverArt puppet options; holds: { R: 'coin' }, mask: true } }],
//     blur?:  background softening in px at 1920 (close-ups), label?: { lines, xEdge, y, size, at }, set options... }
// Set module: export const pipeOpt; export async function build(ctx) -> world
//   ctx = { scene, fx, bg, cam, pipe, puppets, entry, all (every entry of this set: reserve their spots), W, H }
//   world = { groundAt(x, y), light(x, y, cam, h), blob, proxy, update(t, cam), clipAt?(t, cam) -> [lines], staticClip?() -> [lines] }
import { THREE, Q, Pipeline, Puppets, frontalShot, placeCamera, checkClipping, checkShotStyle, floatCheck, FACE_ZONES } from './core.js';
import { addCast } from './cast.js';
import { labelOverlay, labelProblem } from './label.js';
import { loadSignFonts } from './signtext.js';

// (minute 2) truck speeds are measured on a fixed 960-px-wide frame: m/s = pxPerSec * width / 960, whatever size is rendered.
// Before this the speed scaled with the render width, so every shot rendered so far (all at 960x540) moved at
// px * width / 960; the fixed reference keeps those identical and makes 1920 stills of a moving shot match the 960 film.
export const TRUCK_REF_W = 960;
export function cameraFor(entry, W, H, groundAt) {
  const c = entry.camera, [x, y] = c.center, z = c.z ?? (groundAt ? groundAt(x, y) : 0);
  const shot = frontalShot({ center: [x, z, -y], width: c.width, eye: c.eye ?? 1.4, lens: c.lens ?? 35, tilt: c.tilt ?? 0, facing: ((c.facing || 0) * Math.PI) / 180, move: c.move || null, dur: entry.end - entry.start, W: TRUCK_REF_W, H: (TRUCK_REF_W * H) / W });
  if (c.shiftY) shot.shiftY = c.shiftY;
  return shot;
}

export async function runShot({ set, entry, seq }) {
  const W = +(Q.get('w') || 1920), H = +(Q.get('h') || 1080), SS = +(Q.get('ss') || 2), dur = entry.end - entry.start;
  const pipeOpt = JSON.parse(JSON.stringify(set.pipeOpt || {}));
  for (const k of ['grade', 'ao', 'bloom']) if (entry[k]) pipeOpt[k] = Object.assign(pipeOpt[k] || {}, entry[k]);
  const pipe = new Pipeline(Object.assign({ W, H, SS }, pipeOpt));
  const scene = new THREE.Scene(), fx = new THREE.Scene(), bg = new THREE.Scene(), cam = new THREE.PerspectiveCamera(34, W / H, entry.near ?? 0.1, set.far ?? 3200);
  const puppets = new Puppets(pipe), all = seq.shots.filter((s) => s.set === entry.set);
  const tb = performance.now();
  await loadSignFonts();   // the lettering fonts, before any text is drawn
  const world = await set.build({ scene, fx, bg, cam, pipe, puppets, entry, all, W, H });
  const shot = cameraFor(entry, W, H, world.groundAt);
  placeCamera(cam, shot, 0); applyShift(cam, shot);
  // (round 7b) world.extraCast: figures the set itself stands in the scene (a tied horse), added like the shot's own cast
  // (round 8) in a shot with a softened background (entry.blur) a figure standing more than 1.2 m behind the framed
  // subject plane (and past blurFrom, when the entry sets one) takes a matching softness on its drawing, unless its cast
  // entry sets its own: background figures recede with the set instead of staying pin-sharp in front of a blurred wall
  let castList = [...(entry.cast || []), ...(world.extraCast || [])];
  if (entry.blur > 0 && entry.camera && entry.camera.center) {
    const cy = entry.camera.center[1], camY = cy - (entry.camera.width || 6) * ((entry.camera.lens || 35) / 36);
    castList = castList.map((c) => (c.soft == null && c.at && c.at[1] - cy > 1.2 && (!(entry.blurFrom > 0) || c.at[1] - camY >= entry.blurFrom) ? Object.assign({}, c, { soft: +(entry.blur * 2.2).toFixed(2) }) : c));
  }
  addCast({ scene, puppets, cam }, world, castList);
  if (world.afterCast) world.afterCast(puppets);
  // head zones (hat to chin, with a margin) that falling snow must not cross in front of: puppet head centre at 4.45 of 5.6 units
  FACE_ZONES.length = 0; for (const it of puppets.items) if (!it.aux) FACE_ZONES.push({ c: [it.pos[0], it.pos[1] + it.h * 0.79, it.pos[2]], r: it.h * 0.27 });
  pipe.bgBlur = entry.blur || 0; pipe.blurFrom = entry.blurFrom || 0;
  const label = entry.label ? labelOverlay(pipe, entry.label) : null;
  // (run round) the head zones follow characters that move (paths, riders): motes, dust and snow are masked where the
  // faces are on this frame, not where they stood at t = 0
  const faceItems = puppets.items.filter((it) => !it.aux), refreshFaces = (t) => faceItems.forEach((it, i) => { if (!it.state || !FACE_ZONES[i]) return;
    const p = it.state(it.clock ? it.clock(t) : t).pos; FACE_ZONES[i].c = [p[0], p[1] + it.h * 0.79, p[2]]; });
  const update = (t) => { placeCamera(cam, shot, t); applyShift(cam, shot); refreshFaces(t); if (world.update) world.update(t, cam); if (label) label.update(t); };
  // depth precision: with the near plane at 0.1 m the depth buffer cannot tell a window from the wall 1 cm behind it on a
  // building 200 m away, and far buildings flicker from frame to frame. The near plane is pushed out to half the depth of
  // the nearest thing really in the picture over the whole shot (at most 4 m): the far steps get up to 40 times finer.
  // entry.near overrides it.
  if (entry.near == null) { cam.near = safeNear(scene, puppets, cam, update, dur); cam.updateProjectionMatrix(); }
  update(0); window.shotNear = cam.near;
  window.renderFrame = async (t) => {
    const t0 = performance.now(); update(t);
    await puppets.update(t, cam);
    const t1 = performance.now(); pipe.render(scene, fx, cam, puppets, bg);
    const gl = pipe.renderer.getContext(), px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    window.lastTiming = { puppets: t1 - t0, gl: performance.now() - t1 }; return window.lastTiming;
  };
  // checks at t = 0 (static): props, floating props, shot style, label inside the frame
  const rep = [...checkClipping(scene, puppets, { camera: cam, quiet: true, t: 0 }), ...floatCheck(scene), ...(world.staticClip ? world.staticClip() : [])];
  if (label && !label.inside()) rep.push(`label      outside the frame: box ${label.box.map((v) => v.toFixed(0)).join(',')}`);
  window.clipReport = rep; window.shotReport = checkShotStyle(entry.scene, shot);
  { const lp = labelProblem(entry, seq); if (lp) { window.shotReport.push(lp); console.warn('shot style: ' + lp); } }   // a label only introduces a character by name, once
  // per-frame sweep: the same checks with the moving camera and moving characters on every frame of the shot
  window.clipSweep = (fps, frames) => {
    const seen = new Map(), add = (line, i) => { const k = line.replace(/spans [\d.-]+\.\.[\d.-]+ m vs character at [\d.]+ m/, 'spans').replace(/intrudes [\d.]+/, 'intrudes'); if (!seen.has(k)) seen.set(k, [line, i, i]); else seen.get(k)[2] = i; };
    for (const l of rep) add(l, 0);
    for (let i = 0; i < frames; i++) {
      const t = i / fps; update(t);
      for (const it of puppets.items) if (it.state) Object.assign(it, it.state(it.clock ? it.clock(t) : t));
      checkClipping(scene, puppets, { camera: cam, quiet: true, t }).forEach((l) => { if (!l.startsWith('prop/prop')) add(l, i); });
      if (world.clipAt) world.clipAt(t, cam).forEach((l) => add(l, i));
    }
    update(0);
    return [...seen.values()].map(([l, a, b]) => `${l}  [frames ${a}-${b}]`);
  };
  // staging report (no drawing): per character, its height in the frame, feet / head position and how much of its face
  // is hidden by a nearer character (approximate silhouettes in puppet units u: head + hat, then torso)
  window.layoutReport = (t) => {
    update(t); cam.updateMatrixWorld(); const tanF = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)), A = W / H, out = [];
    for (const it of puppets.items) if (it.state) Object.assign(it, it.state(it.clock ? it.clock(t) : t));   // walkers and riders where they are at t
    for (const it of puppets.items) {
      if (it.aux) continue;   // (round 6) a seated figure's legs card is part of its sitter, not a character
      const P = new THREE.Vector3(...it.pos), dist = -P.clone().applyMatrix4(cam.matrixWorldInverse).z, n = P.clone().project(cam);
      const u = it.h / 5.6 / (2 * tanF * dist);   // one puppet unit in frame heights
      out.push({ who: it.who, x: (n.x + 1) / 2, feet: (1 - n.y) / 2, u, ux: u / A, dist, hFrac: 5.6 * u, back: !!it.back, stackOk: !!(it.cast && it.cast.stackOk) });
    }
    const rect = (c, x0, x1, y0, y1) => [c.x + x0 * c.ux, c.x + x1 * c.ux, c.feet + y0 * c.u, c.feet + y1 * c.u];
    const inter = (a, b) => Math.max(0, Math.min(a[1], b[1]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[2], b[2]));
    for (const b of out) {
      const face = rect(b, -1.0, 1.0, -5.0, -3.5), fa = inter(face, face); let hid = 0, by = '';
      for (const a of out) if (a !== b && a.dist < b.dist) { const h = (inter(face, rect(a, -1.35, 1.35, -5.6, -3.2)) + inter(face, rect(a, -1.15, 1.15, -3.2, 0))) / fa; if (h > hid) { hid = h; by = a.who; } }
      b.faceHidden = b.back ? 0 : Math.min(1, hid); b.hiddenBy = b.back ? '' : by;   // (round 10) a figure from behind has no face to hide
      b.faceCut = b.back ? '' : Math.max(0, -face[0]) + Math.max(0, face[1] - 1) > 0 ? 'edge' : (face[2] < 0 ? 'top' : '');
      // (round 10) stacked heads: this figure's head (with a hat's height) overlapping a nearer figure's head or hat on the
      // screen, by more than 12 % of the smaller head box (two bystanders' heads piled up). cast.stackOk: true when meant.
      const hb = rect(b, -1.45, 1.45, -6.05, -3.15), ha = inter(hb, hb); b.stack = '';
      for (const a of out) if (a !== b && a.dist <= b.dist && !(a.stackOk || b.stackOk)) { const hr = rect(a, -1.45, 1.45, -6.05, -3.15), k = inter(hb, hr) / Math.min(ha, inter(hr, hr));
        if (k > 0.12 && (a.dist < b.dist || a.who < b.who)) b.stack = (b.stack ? b.stack + ',' : '') + a.who + ':' + Math.round(k * 100); }
    }
    return out;
  };
  // (round 10, review: "we don't want wide shots") the shot fails when its main characters (facing figures in the
  // frame, not figures from behind, not animals / legs cards) are all under 33 % of the frame height at mid-shot
  // (round 10, after helper B) a wide that passes only because ONE figure stands near the lens (e.g. one figure at
  // 45 %, the rest of an 11 m wide frame under 20 %) also fails: with two or more facing figures, the second largest
  // must reach 25 %. A figure from behind more than 1.3 x the largest facing figure is flagged (a blob, not a framing shape).
  { const all = window.layoutReport(dur / 2).filter((c) => c.x > -0.05 && c.x < 1.05), r = all.filter((c) => !c.back), hs = r.map((c) => c.hFrac).sort((a, b) => b - a), m = hs[0] || 0;
    const warn = (l) => { window.shotReport.push(l); console.warn('shot style: ' + l); };
    if (r.length && m < 0.33) warn(`SCALE FAIL: main characters at ${(m * 100).toFixed(0)} % of the frame height mid-shot (minimum 33 %: no wide shots)`);
    else if (hs.length >= 2 && hs[1] < 0.25 && m / Math.max(hs[1], 1e-3) > 1.5) warn(`SCALE FAIL: only one figure is large (${(m * 100).toFixed(0)} %), the next is at ${(hs[1] * 100).toFixed(0)} % (a wide behind a near figure; the second largest must reach 25 %)`);
    for (const b of all.filter((c) => c.back)) if (m > 0 && b.hFrac > 1.3 * m) warn(`BACK FIGURE TOO BIG: ${b.who} from behind at ${(b.hFrac * 100).toFixed(0)} %, ${(b.hFrac / m).toFixed(2)} x the largest facing figure (max 1.3 x)`);
    // (round 10, helper B) a far layer (haze strip, range or pine-line card, sky card) whose end or top lands inside the
    // frame, unhidden, at the first or last frame: "BACKDROP EDGE: <name> <side> end x=..". Tags and rules: lib/edgecheck.js
    try { const { backdropEdgeCheck } = await import('./edgecheck.js'); for (const l of backdropEdgeCheck({ scenes: { bg, scene, fx }, cam, update, times: [0, Math.max(0, dur - 1 / 24)] })) warn(l); }
    catch (e) { warn(`BACKDROP EDGE check failed: ${e.message}`); }
    window.layoutReport(0); }
  window.FACE_ZONES = FACE_ZONES;   // read by the driver's snow-over-face count
  window.shotInfo = { name: entry.scene, set: entry.set, W, H, SS, dur, build: performance.now() - tb, characters: puppets.items.length };
  window.ready = true;
}
// optional vertical lens shift (keeps the camera level while framing lower), as in the town kit
// The largest safe near plane for a shot: half the view depth of the nearest surface that is inside the picture (set
// pieces, clipped exactly against the view; characters), looked at 5 instants of the shot; between 0.1 and 4 m.
// Particles are left out (dust or rain closer than that to the lens is not drawn).
function safeNear(scene, puppets, cam, update, dur) {
  const box = new THREE.Box3(), mv = new THREE.Matrix4(), v = new THREE.Vector3(); let min = Infinity;
  const C = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]];   // box faces, corner index = x + 2y + 4z
  // nearest view depth of a polygon (view-space points [x, y, z], camera looks along -z) once cut to the picture; Infinity if outside
  const depthIn = (poly, planes) => { for (const pl of planes) { const out = [];
    for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length], da = pl(a), db = pl(b);
      if (da >= 0) out.push(a); if ((da >= 0) !== (db >= 0)) { const k = da / (da - db); out.push([a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k]); } }
    poly = out; if (poly.length < 3) return Infinity; }
    let d = Infinity; for (const q of poly) d = Math.min(d, -q[2]); return d; };
  for (const k of [0, 0.25, 0.5, 0.75, 1]) {
    const t = k * dur; update(t); scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
    const P = cam.projectionMatrix.elements, ty = 1.06 / P[5], tx = 1.06 / P[0], ox = P[8] / P[0], oy = P[9] / P[5];   // half-widths at depth 1, 6 % margin; lens shift
    const planes = [(q) => -q[2] - 0.02, (q) => q[0] - (ox - tx) * -q[2], (q) => (ox + tx) * -q[2] - q[0], (q) => q[1] - (oy - ty) * -q[2], (q) => (oy + ty) * -q[2] - q[1]];
    const todo = [];
    scene.traverseVisible((o) => { const g = o.geometry; if (!g || !o.isMesh || !g.attributes.position) return;
      if (o.isInstancedMesh) { if (!o.boundingBox) o.computeBoundingBox(); box.copy(o.boundingBox); } else { if (!g.boundingBox) g.computeBoundingBox(); box.copy(g.boundingBox); }
      if (box.isEmpty()) return;
      mv.multiplyMatrices(cam.matrixWorldInverse, o.matrixWorld);
      const cs = []; for (let i = 0; i < 8; i++) { v.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).applyMatrix4(mv); cs.push([v.x, v.y, v.z]); }
      let d = Infinity; for (const f of C) d = Math.min(d, depthIn(f.map((i) => cs[i]), planes));
      const inside = cs.some((q) => -q[2] < 0.02) && cs.some((q) => -q[2] > 0.02);   // the box reaches behind the lens: its faces say nothing about what is in front
      if (inside) d = 0;
      if (d < Infinity) todo.push({ o, d, mv: mv.clone() }); });
    todo.sort((a, b) => a.d - b.d);
    for (const { o, d, mv: m } of todo) {
      if (d >= min) break;                                             // its box is already farther than something real
      if (o.isInstancedMesh) { min = Math.min(min, d); continue; }
      const pos = o.geometry.attributes.position, idx = o.geometry.index, n = idx ? idx.count : pos.count, pt = (i) => { v.fromBufferAttribute(pos, idx ? idx.getX(i) : i).applyMatrix4(m); return [v.x, v.y, v.z]; };
      if (n > 600000) { min = Math.min(min, d); continue; }            // too heavy to walk: trust its box
      for (let i = 0; i + 2 < n; i += 3) { const a = pt(i), b = pt(i + 1), c = pt(i + 2); if (Math.min(-a[2], -b[2], -c[2]) >= min) continue; min = Math.min(min, depthIn([a, b, c], planes)); }
    }
    for (const it of puppets.items) { const q = it.state ? it.state(it.clock ? it.clock(t) : t).pos : it.pos; if (!q) continue;
      v.set(q[0], q[1] + (it.h || 1.6) / 2, q[2]).applyMatrix4(cam.matrixWorldInverse); if (-v.z > 0) min = Math.min(min, -v.z - 0.6); }
  }
  return Math.min(4, Math.max(0.1, (Number.isFinite(min) ? min : 0.2) * 0.5));
}
function applyShift(cam, shot) {
  if (!shot.shiftY) return;
  const W = 1000, H = 1000 / cam.aspect; cam.setViewOffset(W, H, 0, -shot.shiftY * H, W, H); cam.updateProjectionMatrix();
}
