# Three.js that does not look like Three.js

Goal: a viewer cannot tell it from a Blender render.

## What already works (keep)
- Real high-poly PBR models (Objaverse, 100k+ triangles, baked textures), never primitives or low-poly packs.
- HDR sky as background AND lighting (`scene.environment`), AgX tone mapping, one sun with 4096 shadows, distance fog, bloom only on the very bright parts.
- Result: the metal, the cables and the sky read as a render.

## What still gives it away (fix before showing, in this order)
1. **Contact shadows / ambient occlusion.** Nothing grounds the object: add SSAO or GTAO (`GTAOPass`) plus a soft dark blob under tracks, wheels and feet.
2. **Ground cut-out edges.** Alpha-tested grass or plants clip the model with a hard fringe. Clear a bare, dirty patch around vehicles and fade grass out near them. Use alpha-to-coverage with MSAA.
3. **Flat ground.** A tiled texture reads as a texture. Break it with a large low-frequency colour/roughness variation, wheel ruts, scattered rocks and clumps, slight height variation (displacement or vertex noise).
4. **Smoke and dust.** Flat sprites facing the camera give it away. Use many soft sprites with a lit normal-map or a raymarched volume, vary size and speed, and let them take light from the sun.
5. **Edges and lens.** No jagged edges (MSAA 4x or TAA), slight depth of field on close shots, subtle chromatic aberration, film grain, vignette. Blender-like renders have these; raw WebGL does not.
6. **Far objects.** Tiny distant models and blob trees look cheap: use a real tree model (Objaverse) at 3 LODs, fog to hide the far plane, and an atmospheric haze colour.
7. **Wear.** Dirt, dust on the lower hull, scratches: a roughness/colour overlay driven by height and by occlusion.
8. **Motion.** Eased cameras with a little handheld noise, never linear moves. Suspension and recoil on springs.

## Check
Render 6 frames, look at them at 100% (not a contact sheet), and tick every point above before moving on. Compare side by side with the reference frame.

## Camera and motion (measured recipe)
Measured on 20 shots of two reference 3D vehicle explainers (frame strips + `scripts/analyze.py path` + `scripts/analyze.py motion`).

**Edit rhythm.** Shots last 3.4-4.4 s median (p10 about 2 s, p90 about 7.7 s); fire shots 1.8-2 s, reaction / hit shots 2.3-5.3 s. More than half the shots are already moving on their first frame: start every ease window 0.3-0.6 s before the cut and end it after the next cut, so no shot starts or ends at rest.

**Camera moves (never linear, never jittery).**
- Hangar orbit: 2-3.5 deg/s peak, sine.inOut. A sine.inOut move of angle D over T seconds peaks at D * pi / (2T): pick D from that, not by eye.
- Push-in: 1.4-3 %/s of image scale in the hangar; drone push about 7 %/s with an ease-in; reaction push into a hit 2-4 %/s, power2.in (it accelerates into the action).
- Ground tracking: the camera travels with the vehicle and lets it overtake (lead eased from +7 m to -2 m).
- Handheld: none in the hangar (the reference residual is at the tracker floor, 0.02-0.04 % of width). In the field 0.04-0.15 % of width: Perlin at 0.35 Hz plus 0.35x at 0.8 Hz, about 0.001 rad at a 30 deg lens. Nothing above 1 Hz: that reads as jitter, not as an operator.
- Shake: hit 0.25-0.48 % of width at 9-12 Hz, exponential decay tau about 0.45 s (gone in 1.4 s); fire 0.06-0.15 %.

**Callouts.** Name tag: dot, leader line grows 0.22 s (power2.out), text opacity in 0.12 s (linear), red underline 0.25 s. Dimension line: grows from its middle over 0.45 s (ease-out), end ticks ride on the ends, metric big / imperial small. Colour highlight: each part ramps in 0.13 s, parts staggered 0.23 s.

**Vehicle springs (deterministic and seekable).** Integrate `x'' = -k x - c x' + F(t)` once at build at 600 Hz into a table and sample it per frame (k = (2 pi f)^2, c = 2 zeta 2 pi f). Pitch 1.2 Hz zeta 0.3 driven by 0.17 * acceleration + terrain noise (about 1 deg nose dip on braking, one rebound); heave 1.5 Hz zeta 0.35 (about 1 cm); target hit roll 1.4 Hz zeta 0.22 from a velocity kick, pivoting on the edge that goes down so it never sinks into the ground. Recoil: critically damped `A (u/T1) e^(1 - u/T1)`, A 0.28 m, T1 55 ms. Turret traverse power2.inOut, about 34 deg/s peak.

**Wheels and tracks locked (no slip, by construction).** Split the wheel mesh into connected parts, keep the discs (square in profile), rotate each by `-D / r` with its own radius. Build the belt path as the convex hull of the wheel circles grown by the track thickness, resample it by arc length, project every track vertex once to (s, d) on it, and each frame place it at `s - D`. The same D drives both, so they cannot drift apart.

**Mixing documentary graphics with the 3D.** Draw them on a 2D canvas over the WebGL canvas inside the same frame function (one clock, no drift); give them the same grain and vignette as the 3D grade. Map beat: a satellite plate (NASA GIBS, no account) with a slow eased zoom that is already moving at the cut, region fill as a `color` blend so the terrain shows through, a route that draws on with a badge riding its head, then a zoom-through on the destination that dissolves (0.5 s) into the 3D shot already running underneath. Split screen: translate the WebGL canvas with CSS and wipe a paper panel in on the other side (0.6 s power2.inOut), the archive print slides in 0.3 s later. Labels fade out before they reach the frame edge instead of being cut.

**How to measure a reference.** `analyze.py path VIDEO --analysis analysis.json --out DIR` gives per-shot pan / zoom / roll curves and the fitted ease; it measures the image, not the 3D camera, so read orbit deg/s from the vehicle yaw on frame strips. `analyze.py motion VIDEO --from a --to b --box x,y,w,h` gives a label's opacity / scale curve and its ease. Handheld amplitude and frequency = the camera curve minus its smooth move. Then check ours the same way: frame strips (every second frame) across each cut and each action, looking for a speed step at the cut, jitter, or a pop.

## Ocean and ships (measured recipe)
- **Sea surface:**
  - Geometry: a polar grid around the shot's camera, with rings growing geometrically from 0.4 m to about 16 km. Fix the centre per shot so vertices never swim.
  - Waves: 8-10 Gerstner swells in the vertex shader (ω = √(gk), crest sharpness D·k ≈ 0.06-0.11), each faded beyond about 15-40 wavelengths. Add 10-15 smaller waves in the fragment shader only.
  - Normals: build them from the analytic Jacobian, not from a normal map alone. Use J < 0.4-0.8 to mask the crest foam.
- **Sea shading:**
  - Reflect a sharp sky band (an 8k crop of the HDRI's lower 45°) with Fresnel F0 = 0.02. Fade toward the blurred environment with distance.
  - Overcast North Atlantic: a deep grey-green body, scattering only in crests facing the light, haze in the view direction to the horizon colour.
- **Ship waves:**
  - Compute them in ship coordinates (along, across): a bow crest of about 1 m at 25 kn, a trough amidships, and Kelvin arms at 19.47°.
  - The wake is foam aged by distance / speed (exp(−age/55 s)), widening 0.07 m per metre.
  - Blast rings expand at about 330 m/s with a flattened calm disc under the guns. Splash foam discs sit under the water columns.
- **Floating:**
  - Sample the same waves on the CPU under the hull (6 × 3 points, invert the horizontal displacement in 3 iterations). Fit heave, pitch and roll.
  - Filter through springs: heave about 0.11 Hz, pitch about 0.13 Hz, roll about 1/14 Hz with low damping (ζ ≈ 0.07). This gives a slow, heavy roll that lags the sea.
  - Tabulate the springs at build. Cameras at water level ride their own buoy spring.
- **Water columns and spray:**
  - Use sprites cut from real CC0 splash photos (alpha from luminance, soft cell borders) with closed-form ballistic particles. A 15-in column rises about 60-70 m, then falls back and fades in 3-5 s, then turns to mist.
  - Spawn bow spray a few metres off the hull, or the hull clips the sprites into hard vertical edges.
  - Too many columns standing at once turn the frame into a white wall. Fade them before the next shot.
- **Gun smoke:** For big guns, push cordite smoke 10-110 m along the barrel with drag (1 − e^(−k·t)), then let it drift with the wind. Frame the gun shot so the plumes go across the frame, not toward the camera, or they read as round balls.
- **Bloom:** Bloom spreads any NaN or Inf pixel into large black rectangles. Put a sanitise pass (NaN to 0, clamp) before UnrealBloom. Use a threshold of about 2 under an overcast sky, or the whole sky glows.

## Aircraft, clouds and sky (measured recipe)
- Fly the aircraft from a point-mass model (bank, load factor, speed) so the turn rate always equals n g sin(bank) / v; the body attitude follows the velocity plus angle of attack. Never key position and rotation separately.
- Chase cameras hang off a lagged copy of the aircraft frame (orientation lag 0.35-0.45 s, roll follows half the bank) and add only low buffeting (0.6 + 1.3 Hz). Gun vibration (9-10 Hz) only while firing, and only on cameras fixed to the airframe.
- Air-to-air distance is about 65 m (bandit 0.55 s ahead on the same path), so the bandit spans about 170-210 px at 38-46 deg FOV. At the 150+ m of real gun range it reads as a speck.
- A ground-level HDRI shows land at its horizon, which looks wrong from 3 km. Replace the sky below about +5 deg with haze (exp(-elev * 25-30)) and hide everything below the horizon with optical depth ~ 1/|sin(elev)|. Without this, a brown band sits on the horizon.
- Raymarched cloud deck: cap the march length (20-30 km) and space the steps as u^1.6. Uniform steps over 60 km leave radial streaks that converge on the vanishing point. Fade distant cloud into the same haze colour.
- Keep bloom low over sunlit cloud (0.12-0.15) or it lays a milk veil over the whole frame. Never put the camera below the aircraft with the sun ahead: the result is a flat grey silhouette.
- Line particles (tracers, sparks) are camera-facing quads whose winding flips with direction. Render them double-sided or half of them vanish. Tracers 4-5 cm wide and 12 m long; muzzle flashes 0.15-0.35 m.
- Puffs the chaser flies through need a near fade scaled by puff size, or one puff fills the lens. Debris must vanish before the chaser reaches it, about 0.5 s at 65 m.
- Check model paint against the period. Repainting in a shader (grey texels to splinter camouflage by normal direction, markings kept) is cheaper than finding another model.
