# Match check - When Canada Got Colder Than Mars (v1 -> v2), master = "Is Canada About To Face Another Winter Like 1998?"

## What I did wrong
1. Sound effects on every graphic (click / swoosh / paper) - the master's graphics pop silently (8 of 10 measured pops
   below the median high-frequency attack; report: "graphics with a sound" 8/34) -> FIX: style.json sfx.auto = false.
2. Maps were flat grey still pictures (motion 0.0-0.1 for 6 s at 25-31 s) - the master's maps are a dark satellite base
   whose region outline draws on and whose coloured fill grows in (MASTER 12-18 s) -> FIX: tools/sv maps --sat
   --outline; overlays path (Manitoba, Yukon) + glow (prairies, Snag); slow push on the last map centred on Snag.
3. Question lines revealed on a timer, red word same size, no flash - the master reveals words as they are spoken
   ("So" 53.2, "So is" 53.6, "So is Canada" 53.8), its red "1998?" is ~1.3x bigger and a soft white flash leads in
   (MASTER 53.0, trans_1.jpg) -> FIX: text sync: true, accentScale 1.3, trans flash into the last question.
4. Era tag "DECEMBER 31, 2013" over the opening Mars shots, which are not from that day - the master starts its era
   tag only with footage from that time (MASTER 6.7 s) -> FIX: era tag starts with the AIRS globe (real Dec-2013 data).
5. Text cards on near-frozen blurred backgrounds (motion 0.0-0.3) - the master's question sits on blurred moving
   footage (motion 2-3) -> FIX: moving blurred NASA footage + push.

## Checklist
- Pictures: FIX (partly) - master ~90 % moving archive / drone footage; ours ~50 % stills (see Can't fix).
- Graphics: MATCH - era tag, header, labels, value boxes, document card, stat card, serif line (sizes measured round 1).
- Maps / charts: FIX -> done (#2).
- Text lines / questions: FIX -> done (#3).
- Tags / labels: FIX -> done (#4); names only on what the photo shows (round 1).
- Transitions: FIX -> done (flash into the question); otherwise hard cuts like the master.
- Sound: FIX -> done (#1); music bed level matches (-16 under voice, master ~-21 bed / -4.7 pauses).
- Colour / grade / logo / margins: MATCH (brightness 0.31 vs 0.32; saturation 0.30 vs 0.25 - fine).
- Hook structure: MATCH up to the question (cold fact -> event -> map -> record -> question); the master then runs its
  branded "This is <channel>" card - see Can't fix.
- Anything we do that the master never does: the sound effects (removed).

## Can't fix (and why)
- Moving archive TV / drone footage: copyrighted or needs a stock key -> NASA clips + photos with moves.
- The branded "This is <channel>" card on a pattern of the channel name: needs the user's channel name.
- Hook pace: 10 cuts in the first 30 s vs the master's 14 - no more free footage that fits the words without repeats.
