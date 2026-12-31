# Transitions: measure the channel's, then rebuild them with two moving sides

Read this before the first scene is built. A film can have the right pictures and still look amateur because of its changes of picture.

## 1. Measure the reference
`python "$S"/transitions_find.py REFERENCE_CLIPS_DIR OUT_DIR` finds every change of picture and lays each one out over 14 frames. Look at every sheet and write in
`DNA.md`, under `Transitions`: each kind, how often, its length in frames, what the picture that leaves does, what the picture that arrives does, what drives it
(a lens, a shape, an object that passes, the same thing in both pictures), and the share of plain hard cuts.

## 2. What makes one look professional
- **Both sides move, with the same camera move.** The old picture is already flying when the new one takes over. Only the new one moving over a still picture looks cheap.
- **Never two pictures readable at once.** The old one is gone (out of frame, dark, or hidden by the thing that passes) before the new one can be read. A plain dissolve only where the channel uses it.
- **It comes from something in the picture**: into the lens, through the hole of a figure, into the red of a label that becomes the next red scene, a person who walks past, the same object at the same place and size.
- **True motion blur** (`"$S"/motion_blur.py`): each fast frame is the average of 6 to 36 moments while the shutter is open. A CSS blur on the finished frame does not replace it. These frames are filmed apart from the normal render: `"$S"/motion_blur_check.py` finds a picture or a font that did not load there (the subject would vanish for half a second in the middle of the transition), then `motion_blur.py join` puts them in, before the look. Commands: [shots by hand](shots-by-hand.md#motion-blur).
- **Vary**: the same visible device (a torn hole, a burn) once or twice in a film, never two neighbours of the same kind.
- About 16 frames, slow start, fast middle, long soft landing. A glitch: 5 frames, sharp.

**In the shot book** (`shotbook.py`): `arrive="slide u"`, `whip l`, `push` or `dissolve` in the meta of the scene that arrives; both sides move from one table (`"$S"/lib/transitions.py`). The last
sentence of a scene is over before the next one starts to arrive, 9 to 12 frames before the cut.

**In a scenekit scene** the first word of a row is what you write in the 4th column of `build/scenes.txt`; `"$S"/scenekit.py` then moves both cameras (its header has the options and an example each).

| Kind | Leaves | Arrives |
|---|---|---|
| match | the object stays | the next scene opens with the same object, same place, size and angle, then its camera moves off |
| pull | shrinks to about a third, turns a few degrees | from an extreme close-up (x4), lands in 12 frames |
| dive | camera flies into a point (x5 to x9) | the next picture grows from x0.4 |
| lens | dives into something dark, or one flat colour (`lens #7a0907`), that fills the frame | comes out of the same dark or colour |
| whip | the whole frame leaves as one strip, in one of 4 directions | follows on the same strip |
| pass | a dark figure or thing crosses the frame, close to the lens | is uncovered behind it |
| burn | film fire grows over it | the fire goes; full for one or two frames |
| glitch | slips sideways for 3 frames | the same for 3 frames |

The same moves serve **inside** a scene when the place changes (`through()` in the scene kit): the old things leave with the camera, not with a fade over the new ones.

**Traps**
- Never dive into a white area: the frame flashes. Aim at something dark or at one flat colour.
- From a light ground to a dark one, or back, the light must not jump in one frame: `lens`, or a colour after the kind (`dive #2a0302`).
- Two eased moves in a row into an opening: the camera stops in front of it and the eye sees a stutter. One curve ([camera moves](camera-moves.md)).
- A huge letter or picture close to the lens gets jagged and loses pieces in Chrome: fade it out just before it is wider than the frame.
- No cut in the middle of a camera move: the move lands and holds first, or it is itself the transition.
- Do not switch the lights off to say that something is negative: the words, the picture and the sound say it.

## 3. Chapter cards
From black, the camera comes back out of the lit mark; the mark dims to about 15 % **before** the words; the words stand there dark, a light runs over them. At the end the
ground goes first, the words last, a short black, and the next scene opens from a close-up. Mark and title are never both bright on top of each other.

## 4. Highlights and labels
- A highlight on a page is **one block, exactly over the page's own words**: same letters, size and line breaks, white on the colour (`lift()` in the scene kit). Never the sentence typed again beside or over them.
- A label's box and words are uncovered together. An empty box waiting for its words looks broken.
- A name label sits on or under its person, never on the other side of the frame.

## 5. Check
Before rendering: `python "$S"/transitions_pairs.py PROJECT OUT.jpg S02 S03 S07:7.1-7.9` shows nine moments of each change, both sides together, and of each change of place inside a scene.
Look at all of them. After rendering, the same command with the film instead of PROJECT shows them as they came out, and `transitions_find.py` on the film gives the same sheets as for the reference: put them side by side.
