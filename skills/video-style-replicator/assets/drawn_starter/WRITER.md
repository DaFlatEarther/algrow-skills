# Brief of a writer of shots (drawn film)
<!-- the lead fills the {{...}}; one page for all writers, each gets its own shots -->
The film: {{title, one sentence}}. Your shots: **{{s03, s04, s05}}**, one place: {{place}}. Your file: `{{project}}/shots/{{NN_name}}.js`, and nothing else. `export S=@SCRIPTS@`

**Work in a copy** of the project folder (`build/w_A/`, your letter), so that a half written file of another writer never stops your pictures; bring your one file into `{{project}}/shots/` when it runs. Things of your own go into a table of your own (`TOON.propsA`), special people into `cast/`: ask the lead.

**Read:** your shots in `build/plan.json` (who, action, joke, camera, beats, what comes back), the kit's `DNA.md`, `project/cast/`, the set you use, the entries of the kit named in `kit`. The engine: `references/drawn-animation.md`, 6. The voice: `project/shots/00_times.js` has every word; `TOON.word('s03', 'plague')` is the second it is said.

One shot:
```js
TOON.shot({ id: 's03', cut: 'cut', draw(S, t, u) {
  S.camera({ x: 0, y: 150, z: -520, look: [0, 130, 400], fov: 40 });
  TOON.sets.gate(S, { t });
  const w = TOON.word('s03', 'army');
  const hero = TOON.act('hero', [{ t: 0, do: 'walk', to: 180 }, { t: w, do: 'present', ex: 'smug' }, { t: w + .9, turn: -.6, ex: 'shocked' }])(t);
  S.actor('hero', [-200 + hero.x, 0], hero);
} });
```
1. **Read the sentence aloud and act it.** The action lands on its word, at most 3 pictures late. After a joke the picture gets its half second.
2. **Three things in every shot**: somebody does something, somebody else reacts, something in the background lives.
3. **Every action**: a pull back (3 to 5 pictures), the action (4 to 8), a little too far, settling. The head leads, the hand follows. Large gestures read, small ones do not.
4. **The hero is found at once**: free around the head, nobody else in his colour, larger than 86 px of height in the widest picture.
5. **The picture is full but clear**: something near and cut by the frame, the action in the middle ground, the place behind it, paler with distance. The words on signs are short, correct and funny.
6. **Not the distance of the shot before** (`size` in the plan: far, whole, half, face, thing; never three alike in a row). Your place needs at least one very wide picture and one close-up of a hand or a thing.
7. **Bodies have weight**: who sits or lies sinks into the thing (hips lower than its surface, back bent, knee up), and something of it lies in front of the legs.
8. Everything comes from `t`. No random, no clock, nothing remembered from the picture before.
9. Look: `python "$S"/toon.py still {{project}} T1,T2` first, then `toon.py strip {{project}} T1-T2` for **every** action. Repair, look again. A shot nobody looked at in motion is not finished.

Hand back: the shot ids, what you looked at, the weakest moment with its second.
