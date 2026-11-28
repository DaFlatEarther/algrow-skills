# HIGH_ENERGY_INTRO

A brief for the first ~13 s of a documentary: a cut or graphic on nearly every spoken word. The reference for its
rhythm and energy: youtube.com/watch?v=s1vpYv76Dvk, 0:00–0:13 (study with `studio_match_style` and
`get_video_frames`; copy techniques, never its footage, script or graphics).

## Later corrections (these OVERRIDE the brief below)
- No whooshes and no glitch sounds; no cyan glitch transition and no glitch visuals.
- No bursts of unrelated images: every shot says something about the line it is under.
- No ghost-copy zoom blur or clone / echo layers (rejected as looking "AI"): use real directional blur, exposure pops,
  cut-outs.
- Cuts on the music's beat grid, reveals on the spoken word.

## The brief
- **Pacing**: extremely fast, dynamic, unpredictable. Constant visual change: no static shots or pauses. Frequent hard
  cuts, jump cuts, speed ramps, quick punch-ins, angle changes.
- **Techniques**: rapid zooms in and out, punch-in entries, whip pans with directional blur, subtle handheld movement,
  speed ramps, freeze frames with a white subject flash or a glowing cut-out outline, motion blur on fast moves, white
  flash frames, camera shake on impacts, animated circles and arrows on important details, name labels, split
  screens that open into the next clip, masking and reveal animations.
- **Text**: large bold keywords in sync with the narration, word pop-ups, highlighted phrases, quick slides and
  impact animations, occasional oversized type, counters that land on a beat.
- **Sound**: deep impacts, bass drops, risers into the hand-off, camera shutters, subtle ticking and suspense,
  layered impacts in sync with the picture (no whooshes, no glitches: above).
- **Timeline**:
  - 0:00–0:03 the strongest moment first: instant impact, an aggressive zoom, a sharp sound, animated text;
  - 0:03–0:06 build curiosity: rapid cuts, different angles, quick highlights, graphics with synced sounds;
  - 0:06–0:10 escalate: speed ramps, punch-ins, freeze frames, kinetic text, fast transitions; every shot
    contributes something;
  - 0:10–0:13 one more strong moment, a riser and an impact, then a natural hand-off into the main story.
- **Music**: cinematic, suspenseful, dramatic, matching the subject, starting on a phrase downbeat on frame 0 and
  stopping hard into the hand-off. Cuts, animations and transitions on its beats; the voice always clearest.
- **Rules**: don't copy the reference's footage, script or graphics; preserve the authenticity of events; no random
  transitions; every animation, sound and move complements the narration or the picture; use several angles when the
  footage allows; highlight important people, objects, actions; avoid repetitive patterns; never sacrifice clarity for
  speed; no misleading footage.

## In the app
Cuts, speed (`rate`), fixed punch-in zooms (`style.transform` scale), crossfades and dips are editor features; flashes
are the camera-flash scene; arrows, circles, labels, kinetic words, counters and split screens are HTML scenes you
write. Animated zoom-slams, whip pans with directional blur, speed ramps inside a shot, freeze frames and subject
cut-outs are not in the app yet: approximate with cuts between fixed zoom levels, a flash, and a still (a
`studio_look` snapshot) held with a scene's outline drawn around the subject; say what was approximated.
