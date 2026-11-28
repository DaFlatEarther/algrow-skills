# B-roll, QA defects and pitfalls

## Choosing B-roll
- For each narration sentence ask what the viewer must literally see: the named organisation (its building, newsroom,
  its name on a sign), the place (town streets, an aerial), the object (a book, a newspaper), or the people (the
  interview). Generic pictures only for abstract lines, and even then something concrete.
- Searches that found good material (use them on Wikimedia Commons, public archives, or the user's library):
  "<organisation> headquarters exterior", "<organisation> newsroom", "<town> town centre", "<person> <town>",
  "<object> close up", "man reading newspaper", "news cameras journalists press scrum".
- Walking tours give clean street footage, newspaper documentaries give aerials, behind-the-scenes material gives
  studios and control rooms: only from sources the user has the rights to.
- Verify every range: a sheet at 4–10 s steps to find candidates, then a close look over the exact range. Sheet times
  can be up to half a step off. Watch for internal cuts, lower thirds, burned-in captions, time tags, watermarks and
  "subscribe" overlays.

## Interview B-roll
- 35–40 % of narration time. Push toward the person being discussed (aim the zoom with transformOrigin).
- A punch-in on one speaker, then the same take wider, reads as two shots.
- From a vertical source, use the two-shot window; check both faces are fully in frame.

## QA defects (fix before delivering)
- **P0**: another channel's logo or watermark on screen; a black frame or missing file; a clip cut mid-sentence; a
  narration word missing from the voice; the wrong source clip.
- **P1**: a face cut out of the two-shot; a caption over the clip frame; a B-roll shot that contradicts its line; the
  same interview moment shown twice; an internal cut inside a B-roll range; no fade at the end.
- **P2**: soft upscales (report them), a too-literal stock choice.

## Pitfalls met on real videos
- Re-uploads box the real video inside their own frame with a logo and a subscribe button: always crop to the real
  video, never show their frame.
- A script's time ranges are approximate: snap to the sentence; ±1 s in the script is normal.
- Clips that touch (0:58 / 0:59) lose or repeat a word unless they share one cut point in one pause.
- Transcription spells names wrong and writes numbers as digits: narration captions always come from the script.
- A caption group with a word you aren't sure of is better left out than guessed.
- A shot slowed below 0.5× looks broken: pick a longer range instead.
- Transitions sit on top of the cut. If you lengthen a burn or a fade, never move the clip or the voice to make room.
