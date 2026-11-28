# Sound design and music rules

Two standing specs, applied to every edit unless the user says otherwise: PROFESSIONAL_SFX_SOUND_DESIGN and
DARK_CINEMATIC_DOCUMENTARY_BGM (the second for celebrity docs, secrets, scandals, investigations, mysteries, dark
storytelling). Their golden rules:
- "Think like a professional sound designer, not just a video editor. If something moves, hits, appears,
  disappears, zooms, or transitions, consider whether a matching SFX would improve the experience. Make the video
  feel alive, immersive, and professionally produced, but never noisy or overedited."
- "Music should follow the story, not the other way around. The viewer should feel the suspense before hearing the
  revelation."
- "Don't try to impress me with effects. Impress me with storytelling." (STORYTELLING > CURIOSITY > VISUALS > EFFECTS)

Sounds and music go on their own tracks (`sfx`, `music`) as ordinary audio clips (`studio_add_media`, then
`studio_edit` for exact times and volumes); `studio_music` lays a bed that ducks under the voice.

## Sound design checklist
- Every meaningful visual action gets a matching sound: cuts with transitions, punch-ins (not inside a soundbite),
  frames sliding in, slammed words / counters, reveals, the ending. Not random sounds for loudness. Name pops are
  silent; about 1 sound per visual idea (never stacked).
- **Place sounds by their hit, not their file start.** Measure each file's onset / peak (`studio_analyze_media`):
  impacts by their onset, risers and reverse swells by the PEAK at their end. Start the file that many ms early so the
  hit lands on the frame. Risers END on the moment they build to.
- Variety: never the same sound back to back. Rotate takes (shutter takes, burn takes, the punch-in set: soft hit /
  shutter / soft thud) and use a different impact for each big moment. **No whooshes or swooshes at all**, no
  game-style sounds.
- Anticipation before reveals: a reverse swell or riser into the moment, the impact exactly on it.
- Don't stack: transitions at least ~1.5 s apart; move small sounds off a transition (ticks went 0.4 s later).
- Atmosphere only if it matches the footage (no invented crowds); a ticking texture is fine when the line is about
  time.
- Mix: voice about −16 to −18 LUFS and always on top; each effect 1–4 dB above its 3 s context (the single biggest
  reveal may go a little higher); no clipping (peak ≤ −1 dBFS). Check the render's measured loudness.

## Music checklist
- Read the narration first, mark the moods, give each mood its own cue: mysterious opening → investigation pulse →
  build before the reveal → impact + controlled drop (a beat of silence) → low / mysterious or emotional →
  unresolved ending. Never one track for the whole video, never upbeat corporate / motivational, no horror unless the
  subject is.
- Cold opens can stay dry (just the real audio): the silence makes the first music entrance land.
- Change cues under a transition or under a ducked soundbite, with 0.8–1.5 s crossfades; never an abrupt switch under
  narration.
- Level each cue to about −14 LUFS, then duck: ×0.2 under narration (~−28 LUFS, inside a −24…−32 range); keep it
  playing low under clips (×0.12). A build cue can ramp up (×0.85 → ×1.35) into the reveal.
- Licensed only: tracks the user has a licence for, or Kevin MacLeod tracks (CC BY 4.0: the credit line goes in the
  description).

## BGM flow (after a viewer called a bed "choppy")
One track per section, ~1 s crossfades at section cards or a hard cut on a visual hit; stop only for a 1–2 s dramatic
beat; a steady low bed under narration (ducked by runs, eased over 0.4 s), still playing low under clips (×0.12, not
×0.035); no silent gaps between cues. Learned from Talkin' Bout's video youtube.com/watch?v=Q2EVFo4uzW4.

## Mood map (tracks profiled for energy, tempo and brightness)
Kevin MacLeod (free, CC BY) and Storyblocks titles (only if the user has that licence):
| Mood | Good picks |
|---|---|
| Mysterious opening (sparse, eerie, quiet start) | KM *Nerves* (0–30 s quiet), KM *The Escalation* (first 20 s very quiet), KM *Black Vortex* (rises from silence) |
| Investigation (steady restrained pulse) | SB *distressing-reports*, KM *Constance* (83 bpm, mysterious), SB *hunting-and-searching* (dark, low) |
| Build before a reveal (rising) | SB *dark-tense-trailer* (15–35 s rises), SB *nefarious-intentions* (rises over 50 s), SB *epic-cinematic-teaser* |
| Dark secrets / heavy | SB *a-haunted-criminal*, SB *darkness-marching*, SB *cinematic-suspense-action-tension* |
| Action (avoid under narration) | SB *dangerous-action*, *fuel-engaged*, *epic-action-drums*, *rhythm-of-the-action*, KM *Feral Chase* |
No soft emotional piano is in this list; if a story needs one, find a licensed track and say so.
