# Brief of a builder of a drawn kit
<!-- the lead fills the {{...}} once, and gives each builder this page with its own ids. One page: do not let it grow -->
The channel is made in code: {{two sentences: what a viewer sees, how it feels}}. Your entries: **{{ids}}**. Your letter: {{X}}.
`export S=@SCRIPTS@` . Work from `@PACK@` (all paths here start there). The channel's clips and sheets: `@REAP@` . Other agents work beside you: write only the files named here.

**Read, in this order:** `DNA.md`, `match/beside.jpg` (how near we are, and what was decided), your ids in `parts/`, `@SCRIPTS@/../references/drawn-animation.md` (sections 3 and 6), `toon/look.json`, `toon/cast/`, `toon/sets/`. One finished demo of another builder, when there is one. The engine is `@SCRIPTS@/../assets/toon/`; its examples in `examples/` show how a thing is done, never how it should look.
**First proof within 8 minutes**, with one entry that is not perfect yet.

## Work
1. **Look** at `@REAP@/hd/<ID>.mp4` as pictures, large ones for the line (`ffmpeg -ss T -i FILE -frames:v 1`). Write down for yourself: how thick the line is at 1080p, on whom, on what not; how a shadow is made (nothing, a flat shape, hatching, a gradient); how many colours; how many things stand in front and behind;
   what the body does before, during and after the action, in pictures counted.
2. **Decide what is ours.** The manner is theirs. The person, the place, the words on the signs and the joke are our own, on another subject. Write it into `ours` of the part before you draw. When a viewer of the channel would say "that is him", it is a copy.
3. **Draw** `toon/shots/<name>.js`, one shot: `TOON.shot({ id: '<name>', dur: 5, draw(S, t, u) { ... } })`. New people go into `toon/cast/<name>.js`, places and things into `toon/sets/<name>.js`, so that a film can use them; the demo only calls them. Everything is computed from `t`.
   Look at stills first (`python "$S"/toon.py still toon 1,3 --out {{X}}`), then at every action (`toon.py strip toon 1-3 --out {{X}}`).
4. **Prove**: `python "$S"/drawn.py demo . <ID>,<ID>` films the demo, then `python "$S"/compare.py prove . --only <ID>,<ID>`. Look at every `proof/<ID>/strip.jpg`: is ours as rich, as alive, as quick? Repair the largest difference first. Two rounds, then go on.

## What a demo of each kind has to show
- **L look**: one full picture of a place with two people, then the same in the other state (night, bad years, a memory).
- **C cast**: the person from the front, the side and behind, a walk of four steps, three faces, one gesture. A maker of passers-by: eight of them in a row, all different.
- **S set**: the camera moves through the place, so that near, middle and far part from each other. Something lives in the background.
- **P prop**: things side by side, one of them used by a hand.
- **A move**: one action with its beginning and its end: pull back, do it a little too far, settle, somebody reacts.
- **J joke**: the words first (a line of text at the bottom is allowed here), then the picture that goes one step further, then the pause.
- **T transition**, **K camera**: between or in two of our places, both alive while it happens.
- **N sign**: it comes in, changes twice, and sits where it sits in every film.

## Faults that go before anybody sees them
No shine, glow or gradient that theirs has not: on a drawing it reads as plastic. Bodies obey: hips on the seat, feet on the floor, fingers round the thing.
Eyes whole and inside the head, both irises looking at the same thing. A foot on the floor stays where it is; a shadow under it. Arms keep their length, the hand touches what it holds. Lettering inside its board, never mirrored. Nothing lies over a face by accident. No figure that only stands.
No large empty wall or floor. No picture that stands still for 1.5 s. No full white flash, no flat green ground over the whole picture, no black shapes instead of people.

## Hand back
`parts/<ID>.json`: `trigger` (which kind of sentence calls it), `needs` {"who", "place", "words", "min_s"}, `not_when`, `call` (what a film writes to use it), `look` (10 to 80 words: line, colour, how it moves), `box` or `full_frame`, `ours` for C, J and N, `differs`. `assets` stays `[]`. Then three lines: what is weak, what you would do next.
