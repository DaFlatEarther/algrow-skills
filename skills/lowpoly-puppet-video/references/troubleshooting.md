# Troubleshooting

| symptom | cause and fix |
|---|---|
| `three.js is not installed in ...` | run `npm i` in the project (`lpv.mjs new` does it; it needs Node.js 18+ and a network connection) |
| `... has no engine (lib/)` | run `node <skill>/scripts/lpv.mjs engine` in the project |
| `FFmpeg not found` | HyperFrames renders with the system ffmpeg: install it and make sure `ffmpeg -version` runs in the same shell |
| `No composition found` | the command ran outside the project: run it in the folder that has `index.html` |
| the film is cut short, runs past its last shot, or has no sound | `index.html` is out of step with `shots.json`: run `lpv.mjs sync` (it also tells you when the narration file named in `shots.json` is missing) |
| `hyperframes render failed` (the last lines of its output are printed) or a `MISSING` shot in the report | the page did not get to that shot: read the `LPV ERROR` line. If there is none, another render may hold the GPU: close it and run again |
| `LPV ERROR ...` at build | the set module threw: the message names the file and line. Common: a typo in an import name (check `references/kit-api.md` section 13 for the right module), a missing `return` in `build()` |
| `no shot named X` / `no shot matches --only` | `--only` or the `NAME@t` uses a `scene` that is not in `shots.json` (names are case-sensitive) |
| `looks.js: look 'x' fails to build` | a look spec has a bad value (a colour that is not a hex string, an svg string with a quote error). The warning above it names the unknown key |
| `look: unknown hat kind / outfit / hairStyle` | spelling; the warning lists the known names |
| `holds: unknown item 'x'` (warning) | the item is not in the rig, the kit or the project `ITEMS`; add it to `looks.js` |
| `table pose: no table top in front of WHO` | the `table` pose found no prop 0.4 m+ wide, 1.5-3.1 u high, within 0.9 m in front of the figure. Move the figure or the table |
| `prop/prop a x b` | two props intersect. Move one, or declare the contact (`restsOn`, same `group`) if it is real |
| `footprint who x prop intrudes N m` | the figure (or its outstretched arm) stands in a prop. Move the figure, or `touch: ['prop']` when the contact is intended (a hand on a table) |
| `depth who x prop ...` | a prop inside the figure's screen rectangle is at the figure's depth: it would look like it passes through the body. Move the prop at least 0.3 m in front or 0.15 m behind, or make small wall dressing `kind: 'decor'` |
| `float prop hangs N m above the ground` | give it `restsOn` (what it stands on) or put it on the ground; for a hanging object (a lamp) build it with `W.mesh` (no collision) or give it `restsOn: ['ceiling']` |
| `SCALE FAIL` | figures under 33 % of frame height: narrow the camera `width` or use lens 50 |
| `BACK FIGURE TOO BIG` | a figure from behind is over 1.3x the largest facing figure: move it back or to the side |
| `BACKDROP EDGE: name side end x=..` | a far layer's end is visible: extend its bearing range (`a0`, `a1`), `feather` a haze band, or hide the end behind a near object |
| `LABEL '...' ...` | the label breaks a rule (uppercase, digits, more than two lines, `who` missing or not in the cast, second introduction). Fix the label, or remove it |
| `label outside the frame` | move `xEdge` / `y`; the box must be inside 1920x1080 |
| feet slide when walking | the `path` speed does not match the gait: walk 0.272 m/s at h 1.45 (scale with h), stride 2.1 * amp * h / 5.6 m/s |
| ears jump from side to side | the head `turn` crosses 0 in the shot; keep its sign |
| eye whites look salmon or orange | the figure's `light()` near tint is too warm; keep red under about 1.2 |
| shot looks frozen | no camera `move`, no living thing in frame, or no acting keys; add all three |
| night shot is murk | hemisphere too weak or the fire not near the faces; lighten the horizon band; see sets-and-props.md 4b |
| render is slow | every frame is a 1920x1080 WebGL frame. Review with stills and `check`, render a part with `--start S --end E`, and render the whole film once. Without a reachable GPU HyperFrames falls back to software rendering (`--browser-gpu` forces the GPU and errors if there is none) |
| the render stops early with `HF_DE_COMPOSITION_ROOT_MISSING` or a `drawElementImage` error | an old project copy of `lpv/` removed HyperFrames' own capture canvas at a shot change: run `node <skill>/scripts/lpv.mjs engine` to refresh it (or render with `--no-experimental-fast-capture`) |
| a `check`, `still` or `sheet` sits silent for minutes | another HyperFrames render on this computer holds the render lock: wait for it, or set the environment variable `HYPERFRAMES_RENDER_LOCK=off` for your command |
| a render with several workers is slow or runs out of memory | every worker draws the 3D set on the same graphics card: `--workers 1` for the full render; several workers only with the fast render (`--variables '{"fast":true}' --workers 3`) |
| the computer lags while rendering | HyperFrames' default is `--workers auto` (several Chrome processes): pass `--workers 1`, and never run two renders or checks at once |
| `THREE.BufferGeometry.toNonIndexed(): ... already non-indexed` | harmless three.js warning from the dust helper; ignore it |
| a long check dies part-way (`Failed to fetch dynamically imported module`, lost page) | the machine was busy or slept. Run the check in batches of about 6 shots with `--only a,b,...`, retry a failed batch, and never run a second render or check at the same time |
| a long render dies part-way | render it in parts with `--start S --end E` and join the parts in an editor, or run it again when the machine is free |
| lights seem to switch off and on | a practical light takes a random intensity per drawing. Use a slow sine breath of a few percent instead (sets-and-props.md, living things) |
| a figure on a porch, a step or a deck fails the clipping test | a raised floor is a prop: list its name in the figure's `touch` |
| cannot find the still | `lpv.mjs still` writes `qa/stills/at-<film seconds>s.png`: named by the time in the film, not by the shot |
| a kit change in the skill does not show in the film | the project has its own engine copy: `lpv.mjs engine` refreshes `lib/` and `vendor/` |
| glasses look wrong | lenses drawn inside the eye whites; draw frames around the eyes (characters.md, `glasses`) |
| far buildings flicker (windows come and go from frame to frame) | fixed in the engine: each shot pushes the camera's near plane out to half the depth of the nearest thing in the picture, which keeps thin relief on far buildings stable. If a shot sets `near` itself, remove it. If something right against the lens is cut, give that shot `"near": 0.1` |
| the last letter of a sign or tag is cut | fixed in `textOnFace`: it fits the drawn width (slant and outline included). Always write text with `textOnFace`, never with a hand-made texture |
| every sign has the same plain lettering | give `style` to `textOnFace` (road, shop, stencil, western...) and use `text3D` for shop names and landmarks (sets-and-props.md) |
