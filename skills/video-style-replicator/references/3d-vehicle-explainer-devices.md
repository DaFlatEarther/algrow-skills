# A 3D vehicle-explainer channel: what it does and how to build each device in Three.js

Worked example, studied from two full videos of one 3D military-vehicle explainer channel (frames every 6 s, 80 frames viewed, key frames at full size). Not exhaustive: 2 of 8 videos, 4 of 12 sheets.
Difficulty: E easy (an afternoon), M medium (a day), H hard (days, or a fallback).

## The two worlds
- **Hangar** (the explainer room): white polished reflective concrete floor, arched steel hangar, the channel name in giant letters on the wall, a cork pinboard on wheels (photos, typed document, red string over a map). Everything is explained here: the vehicle sits alone, neutral light, soldiers as scale figures. Floor = real reflections (planar reflection or SSR) + roughness variation; hangar = a modelled shell with an HDR of an interior. E/M.
- **Field** (the story): real terrain, dirt roads, trees, buildings, dust, smoke, soldiers who walk, load, kneel. Warm sky HDR, long shadows. M (terrain and trees: see `threejs-quality.md`).

## Devices (name, what it is, how to build it)
1. **X-ray cutaway** (E/M): hull cut open from above, white inside, crew seated, ammo racks, glass parts. Build: clip the hull with a clipping plane, or split the model into "shell" and "interior" parts, make the shell transparent (`MeshPhysicalMaterial`, transmission or low opacity, fresnel rim) and fade it in or out with a timeline. Needs a model with an interior: check this first when picking a model.
2. **Teal ghost** (E): a vehicle or part drawn as flat cyan translucent glass, used for comparisons, production runs (rows of ghost tanks) and to show a part inside another. Build: one shared material (cyan, opacity 0.35, fresnel edge, depthWrite false), swapped onto a clone of the model.
3. **Glass barrel with the shell inside** (E): same material on a part only, the object inside stays solid.
4. **Colour highlight on a part** (E): the part turns magenta or pink for a second while it is named. Emissive tint on that mesh, eased in and out.
5. **Macro zoom** (M): the camera goes to a rivet, a hatch, a hand pushing a shell into the breech; paint chips, rust, dust visible. Needs 4K textures and normal maps on the model, depth of field (BokehPass or a custom blur), camera near plane tuned, and a slow push-in. The detail quality is the model's: pick high-poly textured models.
6. **Dimension callout** (E): a line with end ticks drawn in the scene, with a label "3.84 m / 12 ft 7 in" (metric large, imperial small). A soldier figure beside the vehicle for scale. A ground pad (dark rectangle with yellow outline) under the vehicle when weight is shown ("8.6 t / 9.5 short tons"). Build as 3D lines plus HTML or sprite text locked to world points.
7. **Name tag with leader line** (E): bold condensed text ("M50A1") at the end of a thin line from the part. Red accent underline under key numbers. Font: a bold condensed sans (Barlow Condensed or similar).
8. **Floating narration word** (E): one word or phrase in 3D space beside the object ("M50 Rifle,") timed to the voice-over, using the word timings.
9. **Ground ring and timer** (E): a red circle drawn on the ground with "2 min" in it, for a duration or a radius.
10. **Ammunition lineup** (E): shells laid in rows with a counter ("18") or two shells beside a soldier for size ("106 mm", "4 x 7.1 t = 28.4 t"). Instancing.
11. **Pinboard and documents** (M): a cork board with typed text, underlined in red, tape, pins, a red string over a map, then the camera pushes into one document. Build the board as a textured plane (HTML or canvas texture of the document), animate the underline draw and the string.
12. **Archive footage frame** (E): real black-and-white or faded colour footage, letterboxed in black with a tiny credit line below. Only footage the user has the right to use; otherwise skip the device or use a still with a grain.
13. **Gunsight view** (E): a circular scope with crosshair and dark vignette over a field shot, with a small camera shake. Post pass.
14. **Map shot** (M): a stylised relief map, dated label ("May 1940"), small vehicle icons moving along the route, a red radius circle with a distance ("47 km / 29 mi"). Build as a heightmap plane with a flat map texture, icons on a spline.
15. **Particles** (M): orange debris and sparks for muzzle blast or an in-barrel view, dust puffs and smoke for field shots. Instanced spheres for the sparks; volumetric smoke is the hard part (see `threejs-quality.md`, point 4).
16. **People** (M/H): soldiers walk, kneel, load, sit in the vehicle. Rigged characters with animation clips (Mixamo-style walk, kneel, reach), reused with colour variants. Faces are rarely shown: back views and mid shots hide the weak spots.
17. **Cameras** (M): long continuous moves: orbit around the vehicle, low push-in, top-down over the open hull, high drone arc over the field, ground-level tracking. Eased, with a little handheld noise. Cuts every 3 to 8 seconds between shots of the same model from a new angle.
18. **Reveal order** (E): a typical explainer beat = wide field shot -> cut to hangar -> ghost or cutaway -> macro on the detail -> callout with a number -> back to the field. The order carries the story as much as any single device.

## Cutaway without a "model with an interior" (tested 9 Dec)
Five ways, from best to fallback. Try them in this order.
1. **Interior published as its own model.** Search Objaverse for "<vehicle> interior". Sellpet has Tiger 1, Pz 4, T-34-85, KV-1, Sherman, Pak 40 (CC-BY, credit the author). Exterior and interior share one scale: stack them and fade the shell. Checked: the Tiger 1 interior has a real turret interior (breech, optics, seats, equipment; 134k triangles, 394 parts), the T-34-85 one is almost empty (turret ring and two hatches), so check each one before choosing.
2. **Kitbash from parts.** Hull and turret shells are transparent; place separate models inside: engine, gearbox, seats, shells, a crouching figure. Search the parts one by one (a tank diesel is rare; a plain V12 or a radial engine from Objaverse works, nobody checks it against the real one). Cheaper to author than to find a complete model.
3. **Primitive interior in the channel's own style.** The reference draws its interior flat and white, so boxes, cylinders and tubes with the shared ghost material are enough: engine block, fuel tanks, ammo racks (instanced shells), seats, gunner and driver as simple figures. Fast, never off-style, fully ours.
4. **Clipping plane with a filled cap.** Cut the existing hull with `renderer.clippingPlanes` and fill the section with a stencil cap in flat white. It shows armour thickness and a solid cut, no interior needed. Good for the first second of the reveal, before the interior fades in.
5. **Generated or traced.** Image-to-3D from a cutaway drawing of the vehicle, or a cutaway picture projected on planes placed inside the hull for a camera move of under 2 seconds. Lowest quality, use only for background parts.

Rule of thumb: the single ghost material (flat colour, fresnel rim, slight emissive) hides the difference in quality between parts, which is why the reference can mix everything. Build the interior with methods 1 to 3 and the section reveal with method 4.

## Priorities for a first Three.js version of this channel
1. Hangar set (floor, hangar shell, wall letters (your own name, never theirs), pinboard) + hero vehicle with the full device kit (1 to 4, 6 to 10).
2. Field set with terrain, trees, dust (quality pass in `threejs-quality.md`).
3. Macro zoom with depth of field.
4. Cutaway: see "Cutaway without a model with an interior" above.
5. People with animation, then maps.

## Check before claiming a match
Put a frame of ours next to a frame of the reference at the same device, at 100%. Judge: floor reflections, texture detail at macro range, label typography, how the ghost material reads, and whether the shot would pass for the reference at a glance.
