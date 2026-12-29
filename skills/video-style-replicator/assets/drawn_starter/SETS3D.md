```js
// a shot in a 3D set: places in metres (y up, floor 0), drawings in centimetres (origin between the feet, up is negative). NAME, PLACE and wide are yours; `room` is the grey test room
(() => {
  const go = TOON.act('NAME', [{ t: 0, do: 'walk', to: 150 }, { t: 2.1, do: 'explain', ex: 'smug' }, { t: 3, ex: 'shocked' }], { x: 0, dir: 1 });   // the score of the actor, made once, outside of draw
  SHOTS.push({ id: 's03', set: 'room', time: 'morning', dur: 4, cam: CAM.push('wide', { to: .94 }),        // set, light of the day, a camera of the set with a slow push. In a film the seconds come from times.json: no `dur`
    draw(S, t, u) {
      const st = go(t);
      S.actor('NAME', S.walk([-1.1, 0, -.3], [1, 0, 0], st.x), st);                                        // the walk is added by you: start, direction in the room, cm walked
      S.card('note', [-1.5, .74, -1.2], K => K.rect(-7, -10, 14, 10, { fill: '#e8e8e8' }), { w: 14, h: 12 });       // a small drawn thing on the table
    } });
})();
// a thing of the set that moves: S.part('chair').rotation.y = .4 * S.ease(t, 1.6, .5)
// a big close-up of hands over the blurred set of the shot: draw(S, t) { S.insert(K => TOON.hands.finger(K, { press: S.ease(t, .6, .2) }), { blur: 1, unit: 10 }); }
```
