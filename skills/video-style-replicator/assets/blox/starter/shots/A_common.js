// DELETE, NOT YOUR STYLE. What several shots share: numbers of the person, helpers. Files are read in the order of their names, all in one space: wrap a shot's own constants in { }
const LEG = .70, mixN = (a, b, k) => a + (b - a) * k, mix3 = (a, b, k) => a.map((x, i) => mixN(x, b[i], k)), sm01 = x => { x = Math.min(1, Math.max(0, x)); return x * x * (3 - 2 * x); };
// Find such numbers without a picture: `testing/test_blox_mode.py dry DIR "S.seen[0].a.at('mouth')"` prints the mouth of this body in every shot, `S.seen[1].a.at('top')` the edge of the cup
// one body for the three shots at the table. hand = where the right hand is (room); the cup stands free until the hand has it, then it goes with the hand and stays upright (a cup hung on the hand node would turn with the arm)
const SEAT = [0, 0, -.55], CUP0 = [-.05, .66, -.10], GRIP = [-.165, .115, 0], UP = [-.165, .03, 0], BIG = 1.4;          // middle of the hand, seen from the cup's foot: on the table (the fist is .22 high and stands on it) and at the mouth (lower, so that both eyes stay free)
const plus = (a, b) => a.map((x, i) => x + b[i]);
function drink(S, t, { reach = 9, lift = 9, down = 99, state = {}, face = {} } = {}) {
  const k1 = S.ease(t, reach, .55), k2 = S.ease(t, lift, .75) - .5 * S.ease(t, down, .6), rest = [-.33, .775, -.12], on = plus(CUP0, GRIP), g = mix3(GRIP, UP, k2), mouth = [-.01, .965, -.165], foot = mix3(CUP0, mouth, k2), hand = k2 > 0 ? plus(foot, g) : mix3(rest, on, k1);
  hand[1] += .05 * Math.sin(Math.PI * k1) * (k2 > 0 ? 0 : 1); const p = S.actor('figure', SEAT, { act: 'sit', seat: S.place('seat')[1], lean: mixN(4, 13, k1) - 5 * k2, armR: { reach: hand, elbow: mix3([.7, -.7, -.2], [1, -.35, 0], k2) }, armL: { reach: [.30, .775, -.10], elbow: [.7, -.7, -.2] }, ...state, face: { mood: 'calm', ...face } });
  S.actor('cup', foot, {}, { ry: Math.PI, scale: BIG, rot: [.42 * (S.ease(t, lift + .55, .4) - S.ease(t, down - .1, .4)), 0, 0], opts: { color: '#c9c6bd' } }); if (k2 < .02) S.actor('steam', [CUP0[0], CUP0[1] + .1, CUP0[2]], { t: S.time + 3, height: .22, width: .05, alpha: .12 }); return p;
}
