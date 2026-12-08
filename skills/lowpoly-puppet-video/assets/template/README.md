# Template project: "the letter"

A working 8-second, 3-shot film in a lamp-lit room at dusk: Ada shows Ben a letter (two-shot), a close-up of Ada
with her name label, a close-up of Ben reacting with his name label. It renders as-is; `scripts/lpv.mjs new` copies
it (with the engine) into a new project, which you change into your film.

| file | what to change |
|---|---|
| `shots.json` | the shot list: one entry per beat. Keep `fps` 24; set `audio` to your narration (`audio/voice.mp3`) |
| `looks.js` | the characters (`LOOKS`), new held items (`ITEMS`) and torso props (`PROPS`) |
| `sets/room.js` | the set: floor, wall with a window, table with a tea set, shelf unit, plants; the hanging lamp is the key light; steam, motes and the lamp's sway and slow breath are the living things. Copy it to `sets/<place>.js` for a new place |

The other files are the HyperFrames side and rarely change: `index.html` (the film page; add captions, music or
overlays on other tracks), `lpv-check.html`, `lpv-sheet.html`, `lpv/` (the pages' scripts), `package.json` (three.js).

Run in the project folder (`<skill>` is the skill's folder):

```
node <skill>/scripts/lpv.mjs check                       # style rules + clipping, framing, per-frame sweep -> qa/
node <skill>/scripts/lpv.mjs still tTwoShot@1.5          # -> qa/stills/at-1.5s.png (1920x1080)
node <skill>/scripts/lpv.mjs sheet ada,ben               # -> qa/sheet_ada.png, qa/sheet_ben.png
node <skill>/scripts/lpv.mjs sync                        # after adding / removing shots or adding the narration
npx hyperframes render -o film.mp4 --workers 1           # 1920x1080, 24 fps, narration included
```

See the skill's `SKILL.md` for the whole workflow.
