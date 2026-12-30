# 3D documentary scenes (three.js + faceless documentary)

**Only for a channel that is itself made in 3D** (`3d` above zero in the `Materials` of its `DNA.md`, rule R21). For every other channel, close this page.

Use this when the channel tells real events with small 3D scenes: clay-like streets and rooms at night, simple figures, buildings
opened like a doll's house, labels, and real photos in between (LEMMiNO, Fern and similar). For vehicles, ships and aircraft read
[3d](3d.md). Everything is built in code, so the same engine serves any topic. Nothing needs an account.

The files are in `assets/threejs/`:

| file | what it gives |
|---|---|
| `engine.js` | `Engine(canvas).frame(views, t, {N})`: each video frame is the average of N small renders with a shifted camera, lamp and time. That gives soft shadows, real depth of field, clean edges, ambient shading and motion blur. `Lights`, `rail` (camera path), `aim`, easing helpers. |
| `kit.js` | `clay` (matt material; brick, wood and silk kinds), `Builder` (boxes, lathes, rods, cut-out walls, merged by material), `model` (loads a .glb and dresses it in clay), `tex` |
| `actor.js` | `Actor`: a CC0 mannequin with 46 clips. `walk` locks the feet to the ground, `pose`, `at`, `setKey` (fades a figure to the channel's key colour), an optional cap |
| `overlay.js` | the flat layer: `label` (boxed, types itself in, can be pinned to a 3D point), `photo` (a print that opens from a line), `text` |
| `examples/` | `starter.js`: two short shots to begin with. `street.js`, `cut.js` (a building opened in section and from above), `sets.js` (a gallery, a wall of pictures), `film-gardner.js` (a whole 105 s film timed on its voice): copy patterns from them |
| `film.html.in` | the HyperFrames page |

```bash
python "$S"/scene3d.py new film3d                              # folder, engine, three, font and a starter scene
python "$S"/scene3d.py prints film3d museum.jpg --width 1300   # real photos as prints with a torn border
python "$S"/scene3d.py build film3d                            # after every change in src/
python "$S"/scene3d.py still film3d 3,8,14                     # look at every shot, about 1 s each
python "$S"/scene3d.py render film3d --dur 105.6 --parts 6 --samples 6   # quick pass: look at the motion of the whole film
python "$S"/scene3d.py render film3d --dur 105.6               # the film
```

Objects that are long to model (a car, a statue) come from `source.py models` ([3d](3d.md)); put the .glb in `project/assets/m/`
and load it with `model(url, {size, mat})` so that it takes the same clay finish. The examples expect such files; the starter needs none.

## Rules for the scenes
1. **Figures move little.** They walk, stand, sit still, or hold a torch. No reaching, pulling, cutting, carrying or kneeling close to
   the camera: in code these poses look broken, and the channels that use this look avoid them too. When the story needs hands, tell it
   with something else:
   - an object moves alone: the picture frame drops flat on the floor;
   - a line draws the action: a red line runs around the canvas, then the canvas is gone;
   - a figure walks past the lens, and what was behind it has disappeared;
   - a light goes on, a door opens, a label appears, a clock rolls on.
   An arm with nothing to do hangs along the body: `actor.hang('L')` before `reach('R', ...)` for the arm that holds the torch, hand at
   chest height and close. `reach` is only for that one hand: pulling the free arm somewhere bends its elbow the wrong way.
2. **One key colour for the people who matter**, taken from the channel. The others stay grey. The moment the figures change colour is
   a story beat: put it on the word that says who they are.
3. **Every set has a real source**: a photo of the room, a plan, a map. Copy its layout, then its objects. Show that real photo in the
   film too. Never present a rebuilt object as a photo.
4. **Night light with real lamps.** Dark blue surroundings, two or three visible sources (street lamp, window, torch, hanging bulb).
   A picture without a clear bright area reads as unfinished.
5. **The camera is one slow move per shot**, 1 to 3 m over 4 to 8 s, already moving at the cut. Frame figures from the knees or the
   full body, never tiny in a wide shot. Plans seen from above are the exception.
6. **Opened buildings.** Take the front wall or the roof away and let the camera travel between floors. It explains a place faster
   than a map. Label the rooms; draw routes on the floor.
7. **Alternate.** About two thirds 3D and one third real pictures, big numbers and dates. The real pictures carry the proof.

## Before rendering, look at a still of every shot for
elbows and knees that bend the wrong way (crop each figure and look at both arms); heads through roofs or walls; feet under a step; an object floating away from the hand or shelf that holds it; labels cut by the
frame or lying on the subject; a lamp so near a surface that it burns white; walls with nothing on them near the camera; a set seen
from behind. Then run the quick pass and `motion_check.py`.

## Time and limits
Measured on an RTX 4060 laptop: 0.7 s for a still at N = 40, about 0.35 s of machine time per film frame with three parts at once.
Close faces, speech, fights and hands at work are out of reach: use a real photo or footage for them.
