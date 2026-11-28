---
name: stickman-history
description: Make a stick-figure history explainer ("What did ancient humans do for pleasure?", "How did humans survive toothache?") - an original second-person script built on real archaeological finds, voiced deadpan, with a hand-drawn doodle scene in a full environment for every line, a recurring caveman cast, red keywords, location pins and a soft music bed. Give an idea title, a reference video and a length in minutes.
---

# Stick-figure history video

Modelled on Lore Explained's "What Did Ancient Humans Do For Pleasure?" (4M views, 7:19). Built from an approved
toothache test: v1 was approved as a format; v2 (full environments everywhere) is the locked look.

Docs (read with studio_skill, doc): `script.md` (shape, word counts, sentence rules, the approved hook),
`scenes.md` (the locked drawing style text, scene and motion writing, the cast, the overlays with their exact look,
the approved shot list).

## Talking to the user
- Input: **idea title**, **reference video link**, **length in minutes** (10, 15, 20 ...). The user decides the
  length every time: never pick it yourself. If it's missing, ask that one question and nothing else. Topic angle,
  finds and shots are yours.
- **Start with the estimate**: pictures needed (about one per line: 10 min ≈ 180, 15 ≈ 270, 20 ≈ 360, plus ~10 %
  redraws), what they cost in credits (check `get_account` first; if the balance is below the estimate, say so before
  generating), and the time.
- One status line per stage.

## Locked look (and why)
| Rule | Why |
|---|---|
| **Art**: hand-drawn doodle stick figures: big round white heads, dot eyes, expressive brows, thin wobbly ink lines, flat muted fills, no shading. A recurring cast (caveman hero, bearded friend, plain narrator, archaeologist), each drawn from their sheet. | The reference look; a recurring hero makes the channel recognisable. |
| **Every shot is a full environment**, edge to edge: no plain or cream backgrounds, even behind the opening card. Recurring places get a location plate first. Modern beats get real rooms. | On v1: "most clips the bg is empty and plain, add more environment to make it more eye catching." |
| **One shot per line or clause, cut on its first word.** First minute 2.3-3 s per shot, then 2.8-3.8 s, never over 5 s. Hard cuts, static camera. | The reference averages 2.9 s per shot. |
| **Every shot moves**: one character action + ambient motion (3 s or 5 s clips, 1080p, sound off). | The reference moves in every shot; 720p clips looked soft. |
| **No words inside pictures.** Text is overlay scenes: red Kalam keywords, Gochi Hand black-caps "quote" labels, a red location pin, a drawn red X, the opening year card on a paper strip. Cream outline on all text. One soft pop / swoosh / thud per overlay. | AI text is gibberish; the reference draws its keywords in red and black. |
| **No subtitles** unless the user asks. | The reference has none. |
| **Voice**: Stealth "Clive" (Stealth 2.0, temperature 1.1, speed 0.9), 2 takes per block, the better one kept. | The chosen voice preset; ~168 wpm. |
| **Music**: a soft curious bed at 0.13 under the voice, looped (the test used Kevin MacLeod "Investigations", CC BY 4.0); the whole mix ≈ -15.7 LUFS. The credit line goes in the description. | The reference runs a soft curious bed. |
| **Script**: original, second person, deadpan, real finds with place + date (script.md). Facts are checked. | History channel: the finds carry it. |

## The flow
`studio_new` with `skill: "algrow:stickman-history"`, landscape 16:9. Keep the shot plan in `studio_plan`.

1. **Reference** (in parallel): `get_youtube_video_data`, `get_video_transcript`, `get_video_frames` (2-3 sets) and
   `studio_match_style` with its link (cut rate, music bed). Note in `notes.md`: length, chapter structure, hook, what
   to keep and what to do differently.
2. **Facts**: web-search the finds for the title (place, date, what was found, how it worked), 1-2 per chapter, each
   with its source in `notes.md`.
3. **Script** per `script.md` (words = minutes × 168, numbers as words, chapter notes). Count the words: within ±5 %
   of the target before voicing. Write 3 title ideas.
4. **Voice**: `studio_voices` "Clive", then `studio_voice` per paragraph block (2 takes per block when the length
   allows; keep the cleaner one; never overwrite a kept take). Check the take: every line is there, names read right.
5. **Shot plan** while the voice runs: one shot per line or clause: its first words, cast, location, scene, motion,
   overlays (`scenes.md`). Long videos: write it chapter by chapter.
6. **Cast and plates**: generate a character sheet per cast member and an empty wide plate per place used 3+ times
   (scenes.md). Look at each one.
7. **Stills**: one picture per shot (Algrow `generate_image`, ToolSearch, 16:9, with the cast sheet / plate as the
   reference image; style text from scenes.md). Ask before spending credits. Look at every still
   (`studio_inspect_media`), zoom on character shots, redraw failures.
8. **Build once after voicing**: `studio_beats` gives sentence beats; place every shot on the first word of its line
   (`studio_find_words` -> `w:<index>`), each running until the next. Fix any shot over 5 s by splitting the line
   into two shots.
9. **Motion** (Not in the app yet, see below): animate each still into a 3 s clip (shot ≤ 2.9 s) or a 5 s clip.
   Until then: the still with a slow push (scale 1.00 -> 1.04 over the shot); keep the motion line in the plan for later.
10. **Overlays and sound**: write the overlay scenes (scenes.md), place each on its trigger word; one quiet effect per
    overlay (none on plain cuts); `studio_music` for the bed at the measured level.
11. **QA** (below), `studio_render`, `studio_review`, fix, render again.
12. **Deliver**: the render, its length, credits used, weak spots honestly (redrawn shots, any soft or odd clip, facts
    softened). In `notes.md`: a 2-3 sentence hook description, chapter timestamps, the sources of the finds and the
    music credit line.

## QA (look at everything)
- **Stills**: a character with two heads or cloned characters, a duplicated location (two identical shelters), a
  wrong character design, a plain or blank background, gibberish text, an overlay corner that isn't empty. Redraw
  with "EXACTLY ONE character ..." / "only ONE <place> ...".
- **Clips**: extra people appearing, a character morphing off-model, style drift (3D or photo look), a frozen clip.
- **Overlays** (`studio_look` on each overlay frame): text touching a face, a lightbulb or a lens -> move it (it
  happened with "Genius" and the magnifying glass); the X lands over the object.
- **Sound**: loudness about -15.7 LUFS integrated (`studio_render` reports it), music under the voice, no effect on
  plain cuts (only on overlays).
- **Length**: the asked minutes ±5 %. If it's off by more, add or cut a paragraph and re-voice only that block.

## Traps
- The picture model sometimes clones the hero (two heads) or the place (two shelters) when the location reference
  already contains it. Say the count in the prompt and zoom-check every character shot.
- Don't use cream-background pictures (the cast sheets) as the style reference for scenes: they pull the picture back
  to a blank page. Use an environment-rich still or the location plate.
- Transcription splits "14,000" into "14" ",000": another reason to write numbers as words.
- Never use a music generator for the bed; use a licensed track.

## Not in the app yet
- **Agent-run image-to-video** (animating each still): the app can only fill in AI Studio's video form
  (`prefill_video`, the user presses Generate). For a full video that is hundreds of presses: offer it for the hook and
  key shots, and use stills with a slow push (scale 1.00 -> 1.04 over the shot, no pan) elsewhere, and say so.
- A saved cast with reference images across projects: keep the cast sheets' files in the project and attach them as
  references each time.
- A music and sound-effects library: the user's own licensed bed (or a CC BY Kevin MacLeod track with its credit) and
  CC0 pop / plop / swoosh / light thud effects, added with `studio_add_media`.
