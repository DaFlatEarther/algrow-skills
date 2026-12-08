# Maintainers

For whoever keeps this skill in step with the production kit it was packaged from. Users of the skill do not need
this file.

## Where things came from

- `assets/engine/lib/` - the production kit's `lib/` (45 modules), copied unchanged except:
  - `rover.js` - generalised: the original film's extra cast and torso props removed (projects bring their own in
    `looks.js`); new hats (crown, helmet, tricorn, bandana, headband, beret, turban,
    conical), outfits (tunic, labcoat), apron / cape / glasses options, project looks from `looks.js`
    (`loadRover(url, project)`), generic held items (sword, flask, flaskGlow, scroll, map, bowl).
  - `label.js` - the film's list of published label shots replaced by a generic rule (`labelProblem(entry, seq)`):
    lowercase, one or two lines, no digits, `who` in the cast, introduced once.
  - `shot.js` - calls the new `labelProblem`.
- `assets/engine/vendor/roverArt.js` - the puppet rig, with the original film's 2D scenes, edit lists, audio list,
  cast and third-party test characters removed, and everything the engine does not reach dropped (2484 -> 686
  lines). The engine draws exactly the same figures as before (checked by hashing thousands of drawings from four
  projects' looks against the original file). `ROVER.scene()` remains but has no scenes: projects use
  `ROVER.puppets()` through the engine.
- `assets/template/` - the project template: a HyperFrames project (`index.html`, `lpv-check.html`,
  `lpv-sheet.html`, `lpv/core.js` + `film.js` + `check.js` + `sheet.js`, `shots.json`, `looks.js`, `sets/room.js`,
  `package.json`, `hyperframes.json`) without the engine copy and without `node_modules`.
- `scripts/lpv.mjs` - the command line: `new`, `sync`, `style`, `check`, `still`, `sheet`, `engine`.

## Layout

```
SKILL.md, REQUIREMENTS.md, MAINTAINERS.md, references/, evals/
scripts/lpv.mjs            the only script
assets/engine/lib          the engine source (the kit's modules)
assets/engine/vendor       the puppet rig
assets/template            the project template (no engine copy, no node_modules)
```

`lpv.mjs new` copies `assets/template` into the project, then `assets/engine/lib` and `vendor` next to it, and runs
`npm i` there. A project therefore carries its own engine copy.

## Updating the engine

Edit `assets/engine/lib` (or `vendor`), never a project's copy. Then, in each project that should get the change,
`node <skill>/scripts/lpv.mjs engine`: it replaces the project's `lib/` and `vendor/` and refreshes `lpv/`,
`lpv-check.html` and `lpv-sheet.html` from the template (not `index.html`, which may hold the project's own clips).
Changes to the pages' scripts go in `assets/template/lpv/`; changes to the style rules go in `style()` of
`scripts/lpv.mjs`.

## Testing before sharing

1. `node scripts/lpv.mjs new SCRATCH` (a new project from the template);
2. in it, `node <skill>/scripts/lpv.mjs check` must end with `CHECK: all 3 shots clean`;
3. a still (`lpv.mjs still tTwoShot@1.5`) and a sheet (`lpv.mjs sheet ada,ben`): look at both;
4. a render (`npx hyperframes render -o film.mp4 --workers 1`): watch it;
5. grep the skill for absolute paths and user names;
6. note the change at the end of this file.

## Sharing

Zip the `lowpoly-puppet-video` folder. It holds no `node_modules`: `lpv.mjs new` installs three.js in each project.

## Changes

- v1: first packaged version.
- v1.1 (2026-11-27): synced backview (hair over whole skull, hidden hand clamp), horse2d, roomlight (steady lamp light), runner and the rig (ear fix, calmer head moves, hip piece) from the kit; cast.js keeps the skill's lying-figure lift.
- v1.2 (2026-11-27): rig `girth` look option (heavy characters); docs and template: practical lights breathe on a slow sine instead of a random flicker per drawing; characters.md documents `custom` for modern clothes, `girth`, glasses frames; troubleshooting: batches with retries for long films, a separate shot list per test, raised floors need `touch`.
- v1.3 (2026-11-27): a HyperFrames export next to the original driver, tested with hyperframes 0.9.102.
- v2.0: HyperFrames-native; the Python driver, the style checker and the scaffolder were replaced by `scripts/lpv.mjs` and `npx hyperframes`.
- v2.1: no Studio preview in the workflow; install steps for macOS, Windows and Linux in REQUIREMENTS.md; held items: empty hands by default and every film draws its own items from its script (characters.md), `lpv.mjs style` warns on stock items; the template has its own `letter` item.
- v2.2: `lib/signtext.js` (`textOnFace`: text fitted inside the face it is written on), `lib/picture.js` (`puppetPicture`: wall pictures drawn with the rig); rig: a fallen figure lies on the ground line (body lifted by half its width, arms along the body, hat resting on the ground) instead of half under the floor; sets-and-props.md: rules for text, pictures and props that read as supported.
- v2.3: rule 18 (variety of places: no place over about a quarter of the film, zones inside big sets) and rule 19 (objects come from the film's script); `lpv.mjs style` prints the share of the film per place and warns above 25 %.
- v2.4: speed. A fast render (`--variables '{"fast":true}' --workers 3`: no supersampling, about 1.5x real time against 3-4x); the film page shows each frame through a 2D canvas and no longer removes HyperFrames' capture canvas at a shot change (the fast capture path now works, and long renders no longer stop with HF_DE_COMPOSITION_ROOT_MISSING); a figure whose drawing did not change keeps its texture; worker rules with the measurements behind them; sub-agents for long films were tested and rejected (slower, seven times the tokens); troubleshooting: the render lock; template `looks.js` header names the right sheet command.

### v2.4, later additions
- Text: 12 open-licence fonts in `assets/engine/lib/fonts` (`.ttf` for painted text, `.json` outlines for 3D letters,
  made from the same files with opentype.js: glyphs 32-126, typeface.json layout). `textOnFace` takes `style` and
  `worn`; `text3D` makes raised letters. `loadSignFonts()` is awaited by `runShot` before a set is built.
- `textOnFace` fits the drawn width (slanted fonts and outlines no longer lose their last letter).
- `runShot` sets the camera's near plane per shot from what is in the picture (`safeNear`): far buildings with thin
  relief no longer flicker.
- Public clean-up: the puppet rig cut down to what the engine uses (no film scenes, cast or third-party
  characters), the western example removed, comments free of the original film's names and shot ids; the obsolete
  fall-dust patch in `rover.js` removed (its anchor no longer existed in the rig, so it only printed a warning).
