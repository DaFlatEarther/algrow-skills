/* light-rig.js - rebuild a measured lighting (look_grade.py "lighting.build") in a HyperFrames page.
 *
 * Include it in the page:   <script src="assets/light-rig.js"></script>
 *
 * 2D (graphics, photos, cut-outs): soft-light overlays laid over a shot's picture layer.
 *   LightRig.overlay(document.querySelector("#s02"), build.css, { strength: 1 });
 *   - key:  a linear gradient, bright on the key side, dark on the fill side (mix-blend-mode soft-light)
 *   - pool: a radial light pool (a spotlight on a backdrop, a bright centre on a white tile room)
 *   Footage gets its levels, temperature and bloom through the media-treatment path instead
 *   (data-color-grading on the <video>/<img>, payload in build.media_treatment), never raw CSS filters.
 *
 * 3D (three.js): key / fill / rim directional lights (and a spot for the pool) from the same block.
 *   const lights = LightRig.three(THREE, scene, build.three, { distance: 10, target: new THREE.Vector3() });
 *   key.dir / fill.dir / rim.dir are directions in camera space (x right, y up, z toward the camera);
 *   intensities are relative (fill = 1 / key-to-fill ratio); color_k is a colour temperature in kelvin;
 *   shadow_radius softens the key's shadow map (PCFSoftShadowMap; bigger = softer).
 *
 * Deterministic: no timers, no randomness; the overlays are static layers (animate their opacity on the timeline
 * if the light changes).
 */
(function (root) {
  "use strict";

  // kelvin -> [r, g, b] 0..1 (Tanner Helland's fit, good from 1500 K to 15000 K)
  function kelvin(k) {
    var t = (k || 6500) / 100, r, g, b;
    if (t <= 66) { r = 255; g = 99.47 * Math.log(t) - 161.12; b = t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04; }
    else { r = 329.7 * Math.pow(t - 60, -0.1332); g = 288.12 * Math.pow(t - 60, -0.0755); b = 255; }
    var c = function (v) { return Math.min(255, Math.max(0, v)) / 255; };
    return [c(r), c(g), c(b)];
  }

  function overlay(el, css, o) {
    o = o || {};
    if (!el || !css) return [];
    var made = [], k = o.strength == null ? 1 : o.strength;
    function layer(bg, blend, name) {
      var d = document.createElement("div");
      d.className = "light-rig-" + name;
      d.style.cssText = "position:absolute;inset:0;pointer-events:none;background:" + bg + ";mix-blend-mode:" +
        (blend || "soft-light") + ";opacity:" + k + ";";
      el.appendChild(d);
      made.push(d);
    }
    if (getComputedStyle(el).position === "static") el.style.position = "relative";
    if (css.key) layer(css.key, css.key_blend, "key");
    if (css.pool) layer(css.pool, css.pool_blend, "pool");
    return made;
  }

  function three(THREE, scene, spec, o) {
    o = o || {};
    if (!THREE || !scene || !spec) return {};
    var dist = o.distance || 10, target = o.target || new THREE.Vector3(0, 0, 0), out = {};
    function dirLight(s, name, shadow) {
      if (!s) return null;
      var c = kelvin(s.color_k), L = new THREE.DirectionalLight(new THREE.Color(c[0], c[1], c[2]), s.intensity == null ? 1 : s.intensity);
      var d = new THREE.Vector3(s.dir[0], s.dir[1], s.dir[2]).normalize().multiplyScalar(dist);
      L.position.copy(target).add(d);
      L.target.position.copy(target);
      if (shadow) {
        L.castShadow = true;
        L.shadow.mapSize.set(2048, 2048);
        L.shadow.radius = s.shadow_radius || 4;
        L.shadow.bias = -0.0005;
      }
      L.name = "light-rig-" + name;
      scene.add(L); scene.add(L.target);
      return L;
    }
    out.key = dirLight(spec.key, "key", true);
    out.fill = dirLight(spec.fill, "fill", false);
    out.rim = dirLight(spec.rim, "rim", false);
    if (spec.pool) {
      var sp = new THREE.SpotLight(0xffffff, 1.2, 0, Math.min(1.2, Math.max(0.15, spec.pool.angle_share * 2)), spec.pool.penumbra || 0.5);
      sp.position.set(target.x, target.y + dist, target.z + dist * 0.3);
      sp.target.position.set(target.x + (spec.pool.spot_at[0] - 0.5) * dist, target.y - (spec.pool.spot_at[1] - 0.5) * dist, target.z - dist * 0.5);
      sp.name = "light-rig-pool";
      scene.add(sp); scene.add(sp.target);
      out.pool = sp;
    }
    return out;
  }

  var api = { overlay: overlay, three: three, kelvin: kelvin, version: "1.0.0" };
  root.LightRig = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
