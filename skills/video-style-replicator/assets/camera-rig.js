/* camera-rig.js - deterministic camera moves for HyperFrames builds (GSAP 3), and the same moves for a Three.js camera.
 *
 * Include it after GSAP:   <script src="assets/camera-rig.js"></script>
 *
 * One call per shot, with that shot's camera record (the `move` field of the plan, or a record measured by
 * camera_moves.py):
 *
 *   CameraRig.add(tl, {
 *     start: 3.70, dur: 3.85,                       // the shot on the timeline (s)
 *     move: { main: {...}, overlays: [...], events: [...] },
 *     layers: [ { el: "#s02cam", parts: ["main", "shake"] },      // the picture: moves and shakes
 *               { el: "#s02txt", parts: ["shake"] } ],           // text over it: shakes with the lens, no push
 *     seed: 2, fps: 60,                             // samples per second (use the render fps)
 *     cover: true,                                  // scale a moved layer up just enough to never show its edge
 *     safe: [{ x: 600, y: 420, w: 720, h: 180 }],   // boxes (frame px, layer at rest) that must stay title-safe
 *     margin: 0.05,                                 // title-safe margin, share of the frame
 *     media: "#s02v",                               // the real <video>/<img>: whip blur + focus pulls go through
 *                                                   //   its media treatment (--hf-color-grading-blur), not CSS filters
 *   });
 *
 * Record fields (all optional, units of camera_moves.py: % of the frame width, px of a 1920-wide frame, s):
 *   main.type      static | push_in | pull_out | zoom_out_reveal | pan | tilt | roll | parallax_2_5d |
 *                  orbit_3d | dolly_3d | truck_3d | crane_3d
 *   main.rate      {zoom_pct_s, x_pct_s, y_pct_s, roll_deg_s}  (or main.rate_main + main.dir for one axis)
 *   main.active_frac [a, b]  share of the shot where the move runs (default [0, 1])
 *   main.easing    {mode: constant | ease_in_out | ease_out | ease_in | snap_settle | overshoot, pts: [t10, t50, t90]}
 *                  pts (times, 0..1 of the active span, where the move reaches 10 / 50 / 90 %) win over the mode
 *   overlays       [{type: handheld | constant_shake, amp_px, freq_hz}]
 *   events         [{type, t (s from the shot start, or `at` = timeline time), ...}]
 *                  impact_shake {amp_px, freq_hz, decay_s}      punch_in / punch_out {total_pct, dur_s, kind: zoom|cut}
 *                  whip {dir: left|right|up|down, dur_s, role: in|out, dist (frame widths, default 0.6), blur (0..1)}
 *                    dist: use the reference's measured whip.dist (camera_moves.py); a whip that travels a tenth of
 *                    the frame reads as a nudge, not a whip. blur: peak treatment blur on the fastest frame (default
 *                    from the speed). Pair every whip with a whoosh: the plan's whip events carry an `sfx` slot (a
 *                    real recorded whoosh placed `lead_s` before the whip), the rig itself makes no sound.
 *                    (whip frames are blurred: the cover scale is raised on those frames only, and the safe check skips them)
 *                  focus_pull {dir: to_sharp|to_blur, depth 0..1, dur_s}   (needs `media`)
 *   layers[].depth parallax: a layer at depth 0.5 moves half as much as depth 1 (2.5D cut-outs)
 *
 * The HyperFrames contract holds: no timers, no Math.random (a seeded PRNG), every value is a function of
 * timeline time; tweens are a chain of fromTo samples with ease "none". The rig reads each layer's size once at
 * build time. Notes (safe-area clamps, cover scale) go to CameraRig.report and window.__cameraRig.
 *
 * Three.js: const cam3 = CameraRig.three(move, { dur, seed, fov: camera.fov, aspect });
 *           in the hf-seek render(t): set the base pose, then cam3.apply(camera, tLocal, target);
 */
(function (root) {
  "use strict";
  var REF_W = 1920, HALF_DIAG = 0.5 * Math.hypot(1920, 1080);
  var report = [];

  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function hashStr(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  var clamp = function (x, a, b) { return Math.min(b, Math.max(a, x)); };

  // ------------------------------------------------------------------ easing
  var EASES = {
    none: function (p) { return p; },
    constant: function (p) { return p; },
    ease_in_out: function (p) { return -(Math.cos(Math.PI * p) - 1) / 2; },          // sine.inOut
    ease_out: function (p) { return 1 - (1 - p) * (1 - p); },                       // power2.out
    ease_in: function (p) { return p * p; },                                        // power2.in
    snap_settle: function (p) { return p >= 1 ? 1 : 1 - Math.pow(2, -10 * p); },    // expo.out
    overshoot: function (p) { var s = 1.7, q = p - 1; return 1 + (s + 1) * q * q * q + s * q * q; } // back.out(1.7)
  };
  // monotone cubic (Fritsch-Carlson) through (0,0) (t10,.1) (t50,.5) (t90,.9) (1,1): the measured curve itself
  function easeFromPts(pts) {
    var xs = [0, pts[0], pts[1], pts[2], 1], ys = [0, 0.1, 0.5, 0.9, 1];
    for (var i = 1; i < 5; i++) if (!(xs[i] > xs[i - 1])) xs[i] = xs[i - 1] + 1e-3;
    var n = 5, d = [], m = [];
    for (i = 0; i < n - 1; i++) d.push((ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]));
    m[0] = d[0]; m[n - 1] = d[n - 2];
    for (i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
    for (i = 0; i < n - 1; i++) {
      if (d[i] === 0) { m[i] = m[i + 1] = 0; continue; }
      var a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
      if (s > 9) { var tau = 3 / Math.sqrt(s); m[i] = tau * a * d[i]; m[i + 1] = tau * b * d[i]; }
    }
    return function (p) {
      p = clamp(p, 0, 1);
      var k = 0; while (k < n - 2 && p > xs[k + 1]) k++;
      var h = xs[k + 1] - xs[k], t = (p - xs[k]) / h, t2 = t * t, t3 = t2 * t;
      return (2 * t3 - 3 * t2 + 1) * ys[k] + (t3 - 2 * t2 + t) * h * m[k] + (-2 * t3 + 3 * t2) * ys[k + 1] + (t3 - t2) * h * m[k + 1];
    };
  }
  function easeFn(spec) {
    if (typeof spec === "function") return spec;
    if (!spec) return EASES.none;
    if (spec.pts && spec.pts.length === 3 && spec.mode !== "constant" && spec.mode !== "overshoot") return easeFromPts(spec.pts);
    var mode = typeof spec === "string" ? spec : spec.mode;
    var alias = { "sine.inOut": "ease_in_out", "power2.out": "ease_out", "power2.in": "ease_in", "expo.out": "snap_settle", "back.out(1.7)": "overshoot", linear: "none" };
    return EASES[alias[mode] || mode] || EASES.none;
  }

  // ------------------------------------------------------------------ seeded smooth noise (sum of sines, fixed phases)
  function noise(seed, freq, bands) {
    var r = mulberry32(seed), parts = [];
    bands = bands || [[0.6, 0.5], [1.0, 0.35], [1.55, 0.15]];
    for (var i = 0; i < bands.length; i++) parts.push({ f: freq * bands[i][0] * (0.9 + 0.2 * r()), w: bands[i][1], ph: r() * Math.PI * 2 });
    // peak of the sum over a long span, so amp means "largest offset"
    var peak = 0;
    for (var t = 0; t < 20; t += 0.01) { var v = 0; for (var j = 0; j < parts.length; j++) v += parts[j].w * Math.sin(2 * Math.PI * parts[j].f * t + parts[j].ph); peak = Math.max(peak, Math.abs(v)); }
    return function (t) { var v = 0; for (var j = 0; j < parts.length; j++) v += parts[j].w * Math.sin(2 * Math.PI * parts[j].f * t + parts[j].ph); return v / (peak || 1); };
  }

  // ------------------------------------------------------------------ one record -> camera state at time t (s from the shot start)
  function rates(main) {
    var r = main.rate || {}, out = { z: r.zoom_pct_s || 0, x: r.x_pct_s || 0, y: r.y_pct_s || 0, rot: r.roll_deg_s || 0 };
    var has = out.z || out.x || out.y || out.rot;
    if (!has && main.rate_main != null) {
      var v = Math.abs(main.rate_main), t = main.type, base = (main.parallax && main.parallax.base_type) || t;
      if (base === "push_in" || base === "dolly_3d") out.z = v;
      else if (base === "pull_out" || base === "zoom_out_reveal") out.z = -v;
      else if (base === "pan" || base === "orbit_3d" || base === "truck_3d") out.x = main.dir === "left" ? -v : v;
      else if (base === "tilt" || base === "crane_3d") out.y = main.dir === "up" ? -v : v;
      else if (base === "roll") out.rot = main.dir === "ccw" ? -v : v;
      else if (base === "parallax_2_5d") out.x = main.dir === "left" ? -v : v;
    }
    return out;
  }

  function compile(move, dur, seed) {
    move = move || {};
    var main = move.main || { type: "static" }, R = rates(main);
    var af = main.active_frac || [0, 1], a = af[0] * dur, b = Math.max(a + 1e-3, af[1] * dur);
    var ease = easeFn(main.easing);
    var ov = (move.overlays || []).map(function (o, i) {
      var f = o.freq_hz || (o.type === "handheld" ? 0.5 : 8), s0 = (seed + hashStr(o.type) + i * 101) >>> 0;
      var bands = o.type === "handheld" ? [[0.6, 0.5], [1.0, 0.35], [1.55, 0.15]] : [[0.8, 0.3], [1.0, 0.5], [1.3, 0.2]];
      return { type: o.type, amp: o.amp_px || 0, nx: noise(s0, f, bands), ny: noise(s0 + 7, f * 1.07, bands), nr: noise(s0 + 13, f * 0.9, bands) };
    });
    var ev = (move.events || []).map(function (e, i) {
      var o = Object.assign({}, e);
      o.t0 = e.at != null && move._start != null ? e.at - move._start : (e.t || 0);
      var s0 = (seed + hashStr(e.type) + i * 977) >>> 0, r = mulberry32(s0);
      o.ph = r() * Math.PI * 2; o.ph2 = r() * Math.PI * 2;
      if (e.type === "impact_shake") {      // amp_px = the largest offset, as camera_moves.py measures it
        var tau = e.decay_s || 0.25, f = e.freq_hz || 9, pk = 0;
        for (var u = 0; u < 4 * tau + 0.05; u += 0.001) {
          var env = (1 - Math.exp(-u / 0.012)) * Math.exp(-u / tau);
          pk = Math.max(pk, Math.hypot(0.85 * env * Math.sin(2 * Math.PI * f * u + o.ph), 0.55 * env * Math.sin(2 * Math.PI * f * 1.13 * u + o.ph2)));
        }
        o.norm = pk > 0 ? 1 / pk : 1;
      }
      return o;
    });
    return function (t) {
      // main move: progress along the active span
      var p = ease(clamp((t - a) / (b - a), 0, 1)), span = b - a;
      var st = { lz: R.z / 100 * span * p, vx: R.x / 100 * span * p, vy: R.y / 100 * span * p, r: R.rot * span * p,
                 dx: 0, dy: 0, dr: 0, blur: 0, focus: null };
      // overlays (px of a 1920 frame)
      for (var i = 0; i < ov.length; i++) {
        st.dx += ov[i].amp * 0.8 * ov[i].nx(t); st.dy += ov[i].amp * 0.6 * ov[i].ny(t);
        st.dr += ov[i].amp / HALF_DIAG * 57.3 * 0.25 * ov[i].nr(t);
      }
      // events
      for (var k = 0; k < ev.length; k++) {
        var e = ev[k], u = t - e.t0;
        if (u < 0) continue;
        if (e.type === "impact_shake") {
          var tau = e.decay_s || 0.25, f = e.freq_hz || 9, A = (e.amp_px || 10) * (e.norm || 1);
          if (u > 6 * tau + 0.05) continue;
          var env = (1 - Math.exp(-u / 0.012)) * Math.exp(-u / tau);
          st.dx += A * 0.85 * env * Math.sin(2 * Math.PI * f * u + e.ph);
          st.dy += A * 0.55 * env * Math.sin(2 * Math.PI * f * 1.13 * u + e.ph2);
          st.dr += A / HALF_DIAG * 57.3 * 0.2 * env * Math.sin(2 * Math.PI * f * 0.8 * u + e.ph2);
        } else if (e.type === "punch_in" || e.type === "punch_out") {
          var tot = (e.total_pct != null ? e.total_pct : (e.type === "punch_in" ? 12 : -12)) / 100;
          var d = e.kind === "cut" ? 0 : (e.dur_s || 0.12);
          var q = d <= 0 ? 1 : easeFn(e.easing || "snap_settle")(clamp(u / d, 0, 1));
          if (e.hold != null && u > d + e.hold) q *= Math.max(0, 1 - (u - d - e.hold) / Math.max(d, 0.1));
          st.lz += Math.log(1 + tot) * q;
        } else if (e.type === "whip") {
          var wd = e.dur_s || 0.2, dist = e.dist != null ? e.dist : 0.6;
          var sx = e.dir === "left" ? -1 : e.dir === "right" ? 1 : 0, sy = e.dir === "up" ? -1 : e.dir === "down" ? 1 : 0;
          var role = e.role || "out", g, vel;
          if (role === "out") { if (u > wd) u = wd; var x = u / wd; g = x * x * x; vel = 3 * x * x / wd; }
          else { if (u > wd) continue; var x2 = u / wd; g = -(1 - x2) * (1 - x2) * (1 - x2); vel = 3 * (1 - x2) * (1 - x2) / wd; }
          st.vx += sx * dist * g; st.vy += sy * dist * g; st.transient = true;   // blurred frames: cover per frame
          var bpk = e.blur != null ? e.blur : null;                          // measured / planned peak blur, else from the speed
          st.blur = Math.max(st.blur, bpk != null ? clamp(bpk * vel * wd / 3, 0, 1) : clamp(vel * dist * 0.2, 0, 1));
        } else if (e.type === "focus_pull") {
          var fd = e.dur_s || 0.6, dep = e.depth != null ? e.depth : 0.6, fq = easeFn(e.easing || "ease_in_out")(clamp(u / fd, 0, 1));
          st.focus = e.dir === "to_blur" ? dep * fq : dep * (1 - fq);
        }
      }
      return st;
    };
  }

  // camera state -> layer transform (GSAP x, y, scale, rotation; transform origin at the layer centre)
  function layerXf(st, L, k, amt) {
    var depth = L.depth == null ? 1 : L.depth, main = L.parts.indexOf("main") >= 0, shake = L.parts.indexOf("shake") >= 0;
    var z = main ? Math.exp(st.lz * depth * amt) : 1, rot = (main ? st.r * amt : 0) + (shake ? st.dr * amt : 0);
    var s = k * z, W = L.w, rad = rot * Math.PI / 180, c = Math.cos(rad), sn = Math.sin(rad);
    var px = main ? st.vx * W * depth * amt : 0, py = main ? st.vy * W * depth * amt : 0;
    var unit = W / REF_W;
    // the pan travel follows the camera zoom z only: the cover factor k enlarges the layer in place (if the travel
    // grew with k too, the cover computed at k = 1 would fall short and the layer edge would show at the end of a move)
    var x = -z * (c * px - sn * py) + (shake ? st.dx * unit * amt * (L.shakeDepth == null ? 1 : L.shakeDepth) : 0);
    var y = -z * (sn * px + c * py) + (shake ? st.dy * unit * amt * (L.shakeDepth == null ? 1 : L.shakeDepth) : 0);
    return { x: x, y: y, scale: s, rotation: rot };
  }
  // smallest uniform factor so the transformed layer still covers its own box (no edge shows)
  function coverNeed(xf, W, H) {
    var rad = xf.rotation * Math.PI / 180, c = Math.cos(rad), s = Math.sin(rad), need = 1;
    var corners = [[-W / 2, -H / 2], [W / 2, -H / 2], [W / 2, H / 2], [-W / 2, H / 2]];
    for (var i = 0; i < 4; i++) {
      var qx = corners[i][0] - xf.x, qy = corners[i][1] - xf.y;          // viewport corner, in the moved layer's frame
      var ux = (c * qx + s * qy) / xf.scale, uy = (-s * qx + c * qy) / xf.scale;
      need = Math.max(need, Math.abs(ux) / (W / 2), Math.abs(uy) / (H / 2));
    }
    return need;
  }
  function safeOk(xf, boxes, W, H, m) {
    var rad = xf.rotation * Math.PI / 180, c = Math.cos(rad), s = Math.sin(rad);
    for (var i = 0; i < boxes.length; i++) {
      var B = boxes[i], pts = [[B.x, B.y], [B.x + B.w, B.y], [B.x + B.w, B.y + B.h], [B.x, B.y + B.h]];
      for (var j = 0; j < 4; j++) {
        var px = pts[j][0] - W / 2, py = pts[j][1] - H / 2;
        var X = xf.x + xf.scale * (c * px - s * py) + W / 2, Y = xf.y + xf.scale * (s * px + c * py) + H / 2;
        if (X < m * W || X > (1 - m) * W || Y < m * H || Y > (1 - m) * H) return false;
      }
    }
    return true;
  }

  function el$(x) { return typeof x === "string" ? document.querySelector(x) : x; }

  function add(tl, o) {
    var dur = o.dur, fps = o.fps || 60, seed = (o.seed == null ? 1 : o.seed) >>> 0;
    var move = Object.assign({ _start: o.start }, o.move || {});
    var ev = compile(move, dur, seed), n = Math.max(1, Math.round(dur * fps)), dt = dur / n;
    var samples = [];
    for (var i = 0; i <= n; i++) samples.push(ev(i * dt));
    var margin = o.margin == null ? 0.05 : o.margin, notes = [];
    (o.layers || []).forEach(function (L0, li) {
      var node = el$(L0.el);
      if (!node) { notes.push("layer not found: " + L0.el); return; }
      var L = Object.assign({ parts: ["main", "shake"] }, L0);
      L.w = L.w || node.offsetWidth || 1920; L.h = L.h || node.offsetHeight || 1080;
      var boxes = L.safe || (li === 0 ? (o.safe || []) : []);
      // amplitude: scale the whole move down until every safe box stays inside the title-safe area
      var amt = 1, k = 1;
      function fits(a) {
        var kk = 1, i2, xf;
        var cov = L.cover != null ? L.cover : (o.cover !== false && L.parts.indexOf("main") >= 0);
        if (cov) {
          for (i2 = 0; i2 <= n; i2 += 1) { if (samples[i2].transient) continue; xf = layerXf(samples[i2], L, 1, a); kk = Math.max(kk, coverNeed(xf, L.w, L.h)); }
        }
        if (boxes.length) for (i2 = 0; i2 <= n; i2 += 1) { if (samples[i2].transient) continue; if (!safeOk(layerXf(samples[i2], L, kk, a), boxes, L.w, L.h, margin)) return [false, kk]; }
        return [true, kk];
      }
      var r = fits(1);
      if (!r[0]) {
        var lo = 0, hi = 1;
        for (var it = 0; it < 12; it++) { var mid = (lo + hi) / 2; if (fits(mid)[0]) lo = mid; else hi = mid; }
        amt = lo; r = fits(amt);
        notes.push(L0.el + ": move scaled to " + Math.round(amt * 100) + " % to keep the safe boxes inside the title-safe area");
      }
      k = r[1];
      if (k > 1.0005) notes.push(L0.el + ": cover scale " + k.toFixed(3));
      var prev = null;
      for (var j = 0; j <= n; j++) {
        var xf = layerXf(samples[j], L, k, amt);
        if (samples[j].transient && (L.cover != null ? L.cover : (o.cover !== false && L.parts.indexOf("main") >= 0))) {
          var kj = coverNeed(layerXf(samples[j], L, 1, amt), L.w, L.h);   // a whip frame: zoom just enough, only there
          if (kj > k) xf = layerXf(samples[j], L, kj, amt);
        }
        var st = { x: +xf.x.toFixed(2), y: +xf.y.toFixed(2), scale: +xf.scale.toFixed(5), rotation: +xf.rotation.toFixed(4) };
        if (prev) tl.fromTo(node, prev, Object.assign({ duration: dt, ease: "none", immediateRender: false }, st), o.start + (j - 1) * dt);
        else tl.fromTo(node, Object.assign({ transformOrigin: "50% 50%" }, st), Object.assign({ duration: 0.001, ease: "none" }, st), o.start);
        prev = st;
      }
    });
    // whip blur and focus pulls: on the real media element, through its media treatment (seek-safe CSS property)
    var media = o.media ? [].concat(o.media).map(el$).filter(Boolean) : [];
    if (media.length) {
      var prop = "--hf-color-grading-blur", any = samples.some(function (s) { return s.blur > 0 || s.focus != null; });
      if (any) {
        var last = null;
        for (var q = 0; q <= n; q++) {
          var v = +Math.max(samples[q].blur, samples[q].focus || 0).toFixed(4);
          var vo = {}; vo[prop] = v;
          media.forEach(function (m) {
            if (last == null) { var s0 = {}; s0[prop] = v; tl.fromTo(m, s0, Object.assign({ duration: 0.001, ease: "none" }, vo), o.start); }
            else { var a0 = {}; a0[prop] = last; tl.fromTo(m, a0, Object.assign({ duration: dt, ease: "none", immediateRender: false }, vo), o.start + (q - 1) * dt); }
          });
          last = v;
        }
      }
    }
    notes.forEach(function (x) { report.push("[" + o.start.toFixed(2) + " s] " + x); });
    return { notes: notes, samples: samples.length };
  }

  // ------------------------------------------------------------------ Three.js: the same vocabulary on a perspective camera
  function three(move, o) {
    o = o || {};
    var ev = compile(move, o.dur, (o.seed == null ? 1 : o.seed) >>> 0);
    var main = (move && move.main) || {};
    return {
      state: ev,
      apply: function (cam, t, target) {
        var st = ev(t), fov = (o.fov || cam.fov || 40) * Math.PI / 180, aspect = o.aspect || cam.aspect || 16 / 9;
        var hfovTan = Math.tan(fov / 2) * aspect;                     // tan of half the horizontal field of view
        var tx = target ? target.x : 0, ty = target ? target.y : 0, tz = target ? target.z : 0;
        var px = cam.position.x - tx, py = cam.position.y - ty, pz = cam.position.z - tz;
        var type = main.type || "static", z = Math.exp(st.lz);
        if (type === "orbit_3d") {
          // the pan rate becomes a turn around the target (the target-plane content moves at the measured %/s)
          var ang = -st.vx * 2 * Math.atan(hfovTan), c = Math.cos(ang), s = Math.sin(ang);
          var nx = c * px + s * pz, nz = -s * px + c * pz; px = nx; pz = nz; st.vx = 0;
        } else if (type === "crane_3d") {
          py += st.vy * 2 * hfovTan * Math.hypot(px, py, pz); st.vy = 0;
        } else if (type === "truck_3d") {
          // the camera slides sideways with its target (no turn): near things pass faster than far ones
          var sh = st.vx * 2 * hfovTan * Math.hypot(px, py, pz); tx += sh; st.vx = 0;
        }
        if (o.zoomBy === "fov") { cam.fov = (o.fov || cam.fov) / z; cam.updateProjectionMatrix && cam.updateProjectionMatrix(); }
        else { px /= z; py /= z; pz /= z; }                                     // dolly toward the target
        cam.position.set(tx + px, ty + py, tz + pz);
        if (target && cam.lookAt) cam.lookAt(tx, ty, tz);
        // pan / tilt / roll and the shakes turn the camera on itself
        var yaw = Math.atan((st.vx + st.dx / REF_W) * 2 * hfovTan), pitch = Math.atan((st.vy + st.dy / REF_W) * 2 * hfovTan);
        if (cam.rotateY) { cam.rotateY(-yaw); cam.rotateX(-pitch); cam.rotateZ(-(st.r + st.dr) * Math.PI / 180); }
        if (cam.updateMatrixWorld) cam.updateMatrixWorld();
        return st;
      }
    };
  }

  var api = { add: add, three: three, compile: compile, ease: easeFn, report: report, version: "1.1.0" };
  root.CameraRig = api;
  root.__cameraRig = report;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
