---
name: celebrity-doc
description: Make a story-first celebrity documentary video (secrets, spoilers, confessions, behind-the-scenes, "X trying not to...", "the truth about...") about a star, a cast or a franchise. Give the idea or title, a reference YouTube video and a length; the agent studies the reference to beat it, finds the real interview and talk-show soundbites, writes a hook with open loops, voices it and edits it with section cards, framed clips, camera-flash and film-burn transitions, mood-by-mood music and a full sound pass.
---

# Celebrity documentary

Built from an approved "Iron Man: Trying Not To Spoil" preview (2:27) and its 10:37 full version, in the style of
SpideyParker's "Avengers Cast Trying Not To Spoil Doomsday" (youtu.be/B_QPWB89T2c), with music flow learned from
Talkin' Bout (youtu.be/Q2EVFo4uzW4).

Docs (read with studio_skill, doc): `story.md` (studying the reference, the hook and script formula, the worked Iron
Man hook), `style.md` (every layout, the transitions, the high-energy intro and the revision rules), `sound.md`
(sound design, music moods, levels).

## The standing rules (every run)
- **Story first.** "Don't try to impress me with effects. Impress me with storytelling... I want viewers to feel that
  they NEED to know what happens next." Priority: STORYTELLING > CURIOSITY > VISUALS > EFFECTS. The reference is a
  benchmark to beat, not a template to copy.
- **Music follows the story**; the viewer feels the suspense before the revelation. Licensed music only.
- **Sound on every meaningful visual action**, varied, frame-exact, the voice always on top, never noisy.
- **No cyan glitch transition** (called "trash"). Camera flash or film burn, on story beats only.
- **Say it, show it**: when the narration names something, the picture shows THAT thing, from the video's own world.
- Facts: only what the clips say or solid public record; attribute claims ("admits", "says", "was told"); never
  present a joke, rumour or allegation as fact; keep each clip's original meaning.

## Talking to the user
- Inputs: the idea / title (+ the star or cast), a reference link, and minutes. If minutes are missing, ask once (a
  "preview" is ~2 min). If the channel name for the corner logo is unknown, use a placeholder and ask at delivery.
- Say the ETA up front: about 15-25 min for a 2-min preview, longer per extra minute (sourcing + voicing).
- **Say once, at the start**: this format is commentary built on short clips from interviews, talk shows and
  trailers. They are attributed and transformed, but a platform can still claim them; the user decides where to post.
  Record anything at risk in `notes.md`.

## The flow
`studio_new` with `skill: "algrow:celebrity-doc"`, landscape 16:9 (vertical only if asked). Keep the brief, the story
order, the soundbites and every beat in `studio_plan`.

1. **Reference**: `get_video_transcript` (words per minute, narration vs soundbite share, structure),
   `get_video_frames` at 2 s steps over the first minutes and 0.25 s steps over the hook, and `studio_match_style`
   with its link (cut rhythm, grade, loudness, music bed). Write its strengths and weaknesses in `notes.md`
   (story.md part 1). Never reproduce a weakness because "the reference did it".
2. **Sources**: `youtube_search` for "<person> <show> interview", talk shows, junkets, press tours, podcasts, award
   shows; trailers for B-roll. `download_video` the ones you need. Find each soundbite's exact words with
   `get_video_transcript`, but only to FIND the moment (YouTube caption times were 3-5 s off on some uploads); set the
   cut points from `studio_analyze_media` silences and by looking and listening, so a soundbite starts and ends in a
   pause and keeps its meaning. `studio_inspect_media` every source you cut
   from and choose in-points by looking; `studio_analyze_media` finds the camera cuts inside it. Save what you saw with
   `studio_note_media`.
3. **Script** (story.md): opener (iconic hero moment + narrated date line -> the star's close-up), the hook (cold open
   line -> black-frame turn -> open loops -> stakes -> hand-off), stories with section cards, soundbites and bridges,
   escalating to the biggest reveal, ending on an unresolved tease. Run its self-check.
4. **Voice**: `studio_voices` "Nate" (Stealth 2.0; temperature 1.1, rate 1.0 when the settings exist): the closest of
   28 voices to the SpideyParker narrator (~205 wpm). Check credits first (Stealth bills about 2× characters). Voice
   the hook and the body as separate takes, so the hook can be rewritten without re-voicing the body. Each narration
   block ≥ 200 characters (merge short ones, never pad).
5. **Build the scenes** (style.md): section card, framed clip, grid, date line, kinetic words, arrow + name,
   camera flash, film burn, corner overlay, logo, black beat.
6. **Assemble** with `studio_edit`: narration and soundbites in story order, every graphic anchored to its word
   (`studio_find_words`), soundbites with their own audio. The first ~13 s are the high-energy intro (style.md).
   Then the music cues per mood and the story sounds (sound.md): swells and risers ending ON each reveal, an impact on
   it, an ending sting.
7. **Check** (below), `studio_render`, `studio_review`, fix, render again.
8. **Deliver**: the render first, then a short message: the hook in one line, the structure, the music, anything
   unverified, and what to ask the user (channel name, full length). Music credits and fact sources in `notes.md`.

## Before you deliver
- [ ] Is the first frame a question? Is the hook stronger than the reference's? Does every visual serve the line it
      sits on?
- [ ] Picture changes after the intro: never 3 different pictures inside 6 s, nothing shorter than 0.6 s, unless it
      is a deliberate list or reveal. Count the camera cuts INSIDE source clips too (`studio_analyze_media` on each
      source range): trailers hide 0.2-0.5 s cuts inside one "shot". Talk-show camera cuts inside one soundbite are OK.
- [ ] Transitions ≥ ~1.5 s apart, never on a cut inside a continuous soundbite, never the same one twice in a row.
- [ ] No sound repeated back to back or stacked; hits within one frame of their picture.
- [ ] Levels (`studio_render` measures loudness; sound.md): peak ≤ -1 dBFS; voice about -16 to -18 LUFS; music -24 to
      -28 under narration, -31 to -34 under clips; hits 1-4 dB over their context.
- [ ] `studio_look` on every effect frame: arrow tips on the face, text not cut at the frame edge, logos readable.
- [ ] Every open loop paid off (or deliberately carried into the next part); no claim stronger than the footage.

## Worked example numbers (Iron Man)
Preview 2:27: high-energy intro 0-12.3 s (eyes slam IRON / MAN -> walk + typed date + year counter landing with the
explosion -> Marvel logo + KEEPING SECRETS -> cast split screen -> Holland cold open + outline freeze) -> black turn
-> hook 20 s -> 3 stories (Bettany / RDJ / Holland) -> tease. Full 10:37: the same first 2:20 + Gwyneth / Holland /
Ruffalo / the scripts / the pros / RDJ -> Doom ending; 87 shots, 28 transitions, 13 music cues (one per section),
voice -16..-18 LUFS, music -24..-26 under narration and -31..-36 under clips, peak -1.3 dBFS.

## Preview -> full video
Copy the approved preview project, keep its intro / hook / stories untouched, voice the new part as extra takes (one
per ~3 sections, ~1,000 characters each) and add them after. Cut length with whole soundbites, never by rushing
pictures. Anchor phrases must be unique inside a take ("five years later" appeared twice).

## Traps
- Trailer shots are ~1 s long: look for the few ≥ 2.5 s shots and slow them (speed 0.4-0.9) rather than stacking
  several. Logo animations and entertainment-show flash transitions show up as short cuts.
- Logos: start on the settled frame (the Marvel logo is still flying in at 41.85 s, whole at 42.5 s).
- Movie events: find the first frame of the event in the source (the explosion starts at 134.76, not 134.80).
- Letterbox bars baked into a source: crop them (style box / objectPosition), then frame it as `letterbox`.
- Phone footage of a panel screen: crop in on the screen, then the dark frame.
- Transcription writes numbers as digits ("11"): anchors must match its spelling.

## Not in the app yet
- A licensed music library mapped by mood, and a sound-effects library (shutters, film-burn sounds, booms, risers,
  marker, counter ticks): use tracks and effects the user has the rights to, added with `studio_add_media`.
- Scanned film-burn clips: approximate with a scene (style.md), or use burn clips the user supplies.
- Person cut-outs (for the outline freeze and the white subject flash): approximate (style.md) or skip.
- Beat detection on a music cue (for cuts on the beat): use a constant tempo the user or the track's page gives, or
  place by ear with `studio_look`.
- A per-section loudness report (voice / music / effects separately): `studio_render` gives the whole mix; check the
  sections by listening and by `studio_analyze_media` on the render.
