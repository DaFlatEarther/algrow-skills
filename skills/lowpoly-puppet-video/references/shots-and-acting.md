# Shots and acting

## Contents

1. From narration to shots
2. Framing numbers
3. Camera moves
4. Staging
5. Acting: arms, expressions, gaze, body
6. Timing on twos
7. Blinks, talk, heads and ears
8. Labels
9. Continuity across cuts
10. A worked shot

## 1. From narration to shots

1. Transcribe the final narration with word timings. Mark the stressed word of every phrase.
2. One beat = one picture. Cut between phrases or on a stressed word that starts a new idea. 2-3 s is the norm;
   hold 3.5-4.5 s only for an establishing two-shot or a big reveal; 1.5 s for a reaction.
3. For each beat write `"beat": "..."`: who, doing what, feeling what. If a beat needs a caption to be understood,
   it needs a prop (a letter, a map, a sign) or a reaction instead.
4. Pattern that works: a two-shot that establishes who is where -> close-ups that carry the emotion -> back to the
   two-shot for the consequence. Introduce a character with a close-up and a label the first time they matter.
5. Shots tile the timeline: each `start` equals the previous `end`.

## 2. Framing numbers

| shot | lens | camera width | eye | main figures' height in frame |
|---|---|---|---|---|
| group / two-shot | 35 | 4.5-7 m | 1.2-1.4 | 35-50 % |
| medium (waist up) | 35-50 | 2.8-3.6 m | 1.2-1.35 | 55-75 % |
| close-up (head and shoulders) | 50 | 2.0-2.8 m | 1.15-1.3 | head fills 35-55 % of height |
| insert (an object) | 50 | 0.8-1.6 m | at the object | - |

- Never under 33 %: no wide shots. The style check fails a shot when every facing figure is under 33 % at mid-shot,
  or when the second figure of a group is under 25 % while the first is much bigger.
- The camera stands at `center.y - width * lens / 36`. Figure height in frame ≈ h / ((y_fig - y_cam) * 36 / lens * 9/16).
- `"blur": 1.4`-`2.5` on close-ups and inserts: the set softens, the puppets stay sharp.
- Leave head room: the top of the head 6-12 % below the frame top in group shots; in close-ups the crown may touch
  or just leave the top edge, the chin never cut.
- Faces never cut by the frame side (the `LAYOUT` lines of `qa/report.txt` show `CUT`), never hidden by another head (`HID`), heads never
  stacked (`STACK`).

## 3. Camera moves

Every shot moves, slowly and constantly, from frame 0 to the end (no ease, no stop):

- **truck**: `{ "type": "truck", "pxPerSec": 12-25, "dir": 1 | -1 }`; slow for close-ups (8-12), faster for group
  shots (15-25). Alternate directions between consecutive shots of a scene, or keep one direction for a journey.
- **push**: `{ "type": "push", "rate": 0.0125, "dir": 1 }` - into a face for emotion, into an object for a reveal;
  `dir: -1` pulls out (a consequence, loneliness).
- Never orbit, pan, tilt or cut during a move. Track a walker with a truck at the walker's speed
  (`pxPerSec = speed * 960 / width`, a little lower so the figure drifts forward).

## 4. Staging

- **Depth, not a line-up.** Stagger figures 0.2-0.6 m in depth; the important one slightly nearer or more central.
- **Facing.** Figures in conversation turn toward each other (`turn` ±0.3-0.5); a figure addressing the viewer turns
  0-0.15. A figure turned toward screen right uses its R hand for gestures toward the partner on the right.
- **Spacing.** Two adults talking stand 1.4-2 m apart (centre to centre); closer only for contact (handshake 4.0 u).
- **Foreground listener.** A figure from behind (`back: true`) at the frame edge, cut by the bottom, about the
  speaker's size: gives depth to a two-shot. Never a big dark shape over the speaker's face.
- **Seated scenes.** Seats from `lib/seats.js`, tables at seat + 1.0 u (0.5 m for adults). A table between figures
  and camera: `sit.noLap` and a seat high enough that the table edge meets the chest.
- **Animals** at medium distance only; never big right behind a face.

## 5. Acting: arms, expressions, gaze, body

### Arm poses (`act` / `arms`, L and R)

Neutral: `rest`, `hip`, `chest`, `clasp`, `cross`, `lap`, `armrest`.
Gesture: `present`, `show` (hold an item out), `offer`, `point`, `pointUp`, `fingerUp`, `wave`, `up`, `fistUp`,
`fistLow`, `out`, `wide`, `shrug`, `shrugBig`, `chin`, `head`, `cover`, `scratch`.
Hands and items: `hold`, `carry`, `inspect` (item held up to look at), `sip`, `write`, `table`, `tableCup`, `reach`,
`reachLo`, `pull`, `pullLo`, `pat`, `bars`, `reins`, `aim`, `aimUp`, `aimLow`, `shakeUp`, `shakeDn`.
Gaits: `runF`, `runB`, `swingF`, `swingB` (set by gaits; do not key them).
Inline: `[[ex, ey], [wx, wy], hand]` - elbow and wrist in puppet units (screen-right arm; mirrored for L), hand
shape `mitt`, `fist`, `open`, `flat`, `point`.

Hand shapes per key: `hL`, `hR` (`open`, `fist`, `mitt`, `point`, `hold`, `flat`; `clasp:<who>` / `none` for a
handshake drawn as one shape - see `lib/contact.js`).

### Expressions (`expr`)

`neutral`, `happy`, `grin`, `excited`, `proud`, `smug`, `sly`, `wink`, `laugh`, `talk`, `think`, `worried`, `sad`,
`tired`, `scared`, `shock`, `angry`, `determined`, `disgust`, `tUp`, `tLow`, `dead`.

### Near arm and far arm

A figure turned toward screen right (`turn` > 0) shows its **left** side to the camera: **L is the near arm**
(drawn in front of the body), **R the far arm** (drawn behind the torso and head), and R is on the picture right.
Mirror this for a figure turned left. Consequences:

- An item in the far hand disappears behind the head in poses that stay close to the body (`inspect`, `sip`,
  `chest`). Use `show`, `offer`, `point`, `present` for the far hand - they reach out past the silhouette - or put
  the item in the near hand.
- Gestures toward the partner are made with the far hand (it is on the partner's side), so they must reach out.
- `head` and `cover` bring the near hand over the face: in a close-up that covers an eye. Prefer `fistUp`,
  `shrugBig`, `chin` or a lean for surprise and delight.

### How to act a beat

- **Pose to pose.** Write the poses that tell the beat (2-4 keys in a 3 s shot), timed to the words. The kit adds
  the anticipation drawing, an arc in-between, an overshoot and a settle to every arm change.
- **One idea per gesture.** A point on "there", a show on "this", a shrug on "nothing". Hold the pose until the next idea.
- **Expression changes lead the gesture** by a drawing or two (the face reacts first).
- **Gaze** toward the partner, the object, or the viewer; a change of gaze is the cheapest acting there is.
- **Reactions**: `shock` with a small `hop` (0.03) or a `lean` back (-2..-4); `sad` with `gaze` down and
  `lean` 1-2 forward; `laugh` with `shake`; `angry` with `fistLow` and lean in.
- **Body**: `lean` toward a partner (2-3 degrees) when engaged, back when surprised; `step` toward or away; a
  follow-through lean is added automatically when an arm goes out to one side.
- **Listening figures** are not frozen: one gaze change or a small nod (back view: `nod: true`), a breath (automatic).

## 6. Timing on twos

- 24 fps film, 12 drawings a second. Keys land on the first drawing at or after their time: 0.58 -> 0.583, 1.42 ->
  1.5. Write times as multiples of 1/12 (0.083) when the exact drawing matters.
- A gesture needs about 4 drawings (0.33 s) of runway: do not key an arm change in the first 0.25 s (it would cut
  the anticipation) unless it is the opening pose at t = 0.
- Keys at t = 0 set the opening pose (no change drawn on frame 0).
- Keep the last 0.3 s calm: no new key, no blink. Cuts land on holds.

## 7. Blinks, talk, heads and ears

- **Blink**: every figure with a visible face gets `noBlink: true` and exactly one `blinkAt` in [0.3, dur - 0.3];
  stagger blinks in a group (not on the same drawing); never during `laugh` or `wink`.
- **Talk**: `talk: [[t0, t1]]` matching the speaker's words. Silent figures have no `talk`. Always give a talker an
  `act`, otherwise the rig adds automatic gestures that ignore the words.
- **Heads**: movement is rare. Keep `tilt` at 0 or one value per shot; change `turn` at most once in a shot and do
  not cross 0 (the ears swap sides: "ear popping"). The rig already adds a tiny breathing bob.
- **Back of head**: a figure seen from behind shows hair over the whole back of the skull (automatic with `back`).

## 8. Labels

The only on-screen text. Lowercase name, one or two lines (first name / family name), a hooked arrow toward the face,
when the character is introduced - once in the film.

```json
"label": { "who": "taro", "lines": ["taro"], "xEdge": 700, "y": 420, "size": 112, "at": 0.4 }
```

- Put it in the close-up that introduces the character, beside the face on the open side; text right-aligned to
  `xEdge` (arrow hooks right toward a face on the right), or `flip: true` (text starts at `xEdge`, arrow hooks left).
- `at` 0.3-1.3 s, after the cut has settled; it pops in over 0.22 s and stays.
- No dates, places, titles or captions. A year goes on a calendar, a place on a sign, a title on a book cover.

## 9. Continuity across cuts

- Same `at` for each figure across the shots of one scene (unless they move on screen); a close-up uses the same
  ground position as the two-shot and moves the camera, not the figure.
- Same held items and torso props; if an item changes hands, show it (a `timed` swap on screen).
- Same side of the frame for each figure (the 180-degree rule comes free with a frontal camera: do not mirror).
- Same light: one set per place; close-ups use the same set with a longer lens and `blur`.
- Expression flows: a shot starts in the expression the previous shot of that figure ended in, unless the cut is the
  change.

## 10. A worked shot

Narration (0.0-3.5 s): "Hana had fired the kiln for three days. Taro could not believe what came out."

```json
{ "scene": "kilnTwo", "set": "workshop", "start": 0.0, "end": 3.5,
  "beat": "By the glowing kiln, Hana shows Taro the first bowl; he leans in, amazed.",
  "camera": { "center": [0.3, 1.0], "width": 5.4, "eye": 1.25, "lens": 35, "move": { "type": "truck", "pxPerSec": 14, "dir": 1 } },
  "cast": [
    { "who": "hana", "at": [-0.6, 1.0], "h": 1.5,
      "o": { "turn": 0.4, "seed": 1, "noBlink": true, "blinkAt": 2.6, "holds": { "R": "teaBowl" }, "talk": [[0.2, 1.6]],
             "act": [ { "t": 0, "expr": "proud", "gaze": [0.7, 0], "L": "rest", "R": "hold" },
                      { "t": 0.75, "R": "show", "expr": "happy" } ] },
      "body": [ { "t": 0.75, "lean": 1.5 } ] },
    { "who": "taro", "at": [0.9, 0.8], "h": 1.6,
      "o": { "turn": -0.4, "seed": 2, "noBlink": true, "blinkAt": 0.9,
             "act": [ { "t": 0, "expr": "think", "gaze": [-0.7, 0.1], "L": "rest", "R": "rest" },
                      { "t": 1.75, "expr": "shock", "gaze": [-0.8, 0.15] }, { "t": 2.25, "L": "fistUp", "expr": "excited" } ] },
      "body": [ { "t": 1.75, "lean": -2 }, { "t": 2.25, "lean": 1.5 } ] } ] }
```
