# Sound design + music

Golden rules:
- "Think like a professional sound designer, not just a video editor. If something moves, hits, appears, disappears,
  zooms, or transitions, consider whether a matching SFX would improve the experience. Make the video feel alive,
  immersive, and professionally produced, but never noisy or overedited."
- "Music should follow the story, not the other way around. The viewer should feel the suspense before hearing the
  revelation."

Effects and music go on their own tracks with `studio_add_media` / `studio_edit` (volume, fadeIn / fadeOut); the bed
can be laid with `studio_music` (it ducks under every spoken phrase). Only files the user has the rights to.

## Sound design checklist
- Every meaningful visual action gets a matching sound: transitions, punch-ins (not inside a soundbite), frames
  sliding in, slammed words and counters, reveals, the ending. Not random sounds for loudness. **~1 sound per visual
  idea** (the intro went from 27 sounds to 19, the whole preview from 51 to 35). Name pops are silent.
- **Cinematic palette only**: cinematic boom / sub / low thud / bass hit, camera flash + shutters, paper pages for
  frames sliding in, marker / highlighter for drawn arrows, reverse impacts and swells into reveals, risers, metallic
  hits, ticking, a light digital accent for HUD / grid moments. **NO whooshes or swooshes, no game-style sounds**
  (metal clangs, pops, tings, glitch zaps, anime shine). Exception the user asked for: a real "count up" ticking sound
  under number counters (a swell in its place was called "trash").
- **Place sounds by their hit, not their file start**: impacts by their onset, risers and reverse swells by their
  PEAK at the end (never by the 60 % attack, or they peak 0.25 s after the cut). Slammed text and slide-in panels ease
  out, so the hit sits 2-3 frames after they start (panels +3 frames), not on their first frame. Check every hit
  against its frame with `studio_look`: all within one frame.
- Variety: never the same sound back to back. Rotate takes (3 shutters, 3 burns, a punch-in set of soft hit / shutter
  / soft thud), a different impact for each big moment.
- Anticipation before reveals: a reverse swell or riser into the moment, the impact exactly on it.
- Don't stack: transitions ≥ ~1.5 s apart; move small sounds off a transition (ticks went 0.4 s later).
- Atmosphere only if it matches the footage (no invented crowds); a ticking texture is fine when the line is about time.
- Effects always under the voice (the ending sting was louder than the voice until it went from 0.5 to 0.28).

## Levels
Voice ~-16 to -18 LUFS and always on top; each hit 1-4 dB above its 3 s context (the single biggest reveal may go a
little higher); no clipping (peak ≤ -1 dBFS). Music -24 to -28 LUFS under narration, -31 to -34 under clips. In the
intro: music around -24.5 LUFS under the narration with the voice at -17.5.

## Music: moods
Read the narration first, mark the moods, give each mood its own cue: mysterious opening -> investigation pulse ->
build before the reveal -> impact + controlled drop (a beat of silence) -> low / mysterious or emotional ->
unresolved ending. Never one track for the whole video, never upbeat corporate / motivational, no horror unless the
subject is.
- Cold opens can stay dry (just the real audio): silence makes the first music entrance land.
- Level each cue, then duck: about ×0.26 under narration and ×0.12 under soundbites (still audible; ×0.035 made the
  bed vanish and pump back at every line), 0.4 s eases, ducking by RUNS (gaps under 0.7 s merged). Build cues can ramp
  their gain up (0.85 -> 1.35) into the reveal.

## Music flow (learned from Talkin' Bout after ours was called "choppy")
ONE track per section (20-90 s), changed only at a section / topic change with a ~1 s crossfade, or a hard cut ON a
visual hit (a title card); it stops only for a 1-2 s dramatic beat; a steady low bed under the narrator (no bouncing
between words); it keeps playing low under clips; no silent gaps between cues. Iron Man: intro + hook on one track
(the only stop is the black "It wasn't a wedding." beat; the track resumes on the grid boom in musical time), a story
track, a build ending ON the funeral hit, a funeral track starting on it, the tease; 1 s crossfades at the section cards.

## Track types that worked (licensed)
| Mood | Kind of track (examples used) |
|---|---|
| Mysterious opening | sparse, eerie, quiet start (Kevin MacLeod "Nerves" 0-30 s, "The Escalation" first 20 s, "Black Vortex") |
| Investigation | steady restrained pulse (MacLeod "Constance", 83 bpm; dark low "hunting and searching" stock cues) |
| Build before a reveal | rising (dark tense trailer cues that rise over 15-50 s) |
| Dark secrets / heavy | dark marching, cinematic suspense |
| Action | avoid under narration |
There was no soft emotional piano in the library; if a story needs one, find a licensed track and say so.
Kevin MacLeod tracks are CC BY 4.0: the credit line goes in the description.
