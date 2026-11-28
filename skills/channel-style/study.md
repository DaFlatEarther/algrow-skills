# Studying a channel

The aim is a short, true description of how the MASTER video is edited, backed by what you saw and measured,
plus a clear answer to "can we make this?".

## Picking the videos
- Long-form uploads only: 3 min or more. No lives, premieres, trailers, podcasts, Shorts or re-uploads.
- The 2 most viewed + the 2 newest at least 3 days old (a brand-new upload may still change).
- A popular video over ~3 years old that looks different from the recent ones is replaced by the 3rd most
  viewed from the last 2 years.
- Only Shorts on the channel: make a vertical video and say so.
- The master: the newest normal upload. A one-off (a special format, a collab, an announcement) is skipped for
  the next newest. Name the master in the channel rules.

## What to look at (frames and the transcript)
Use `get_video_frames` on the master's opening (0–30 s), the 30–90 s stretch and a few body moments, and the
opening of the other three to see what stays the same. `studio_match_style` with `sheet: true` gives 20 frames
across the master.

Write down, with timestamps as evidence:
- **Pictures**: what kind (stock video, archive, photos, screen recordings, maps, AI pictures, the channel's own
  filmed footage), roughly what share each, how framed (full frame, picture in picture, split, letterboxed).
- **Motion**: zooms and pans on stills, punch-ins, shakes; how much of the time the picture is near-still.
- **Transitions**: hard cuts, crossfades, dips to black or white, flashes (look every 0.2 s around titles and key
  questions: white flashes are easy to miss).
- **Captions**: none / phrase captions / word by word; where, size, font weight, colour, highlight colour.
- **Text and graphics**: titles, lower thirds, number counters, headline or document cards, lists, maps, arrows,
  circles; where they sit, their size and colours, how they come in.
- **Colour**: warm or cool, saturated or muted, contrast, black and white parts, vignette, grain, bars.
- **Hook**: what happens in the first 5, 15 and 30 s, and how fast it cuts there compared with the body.
- **Structure**: chapters, recaps, cliffhangers before chapters, how it ends.
- **Narration**: words per minute (transcript words / spoken minutes), tone, person (I / you / they), pauses.
- **Sound**: music bed or not and how loud under the voice, music swells in pauses, sound effects (which moments
  get one: cuts, text pops, numbers, titles).

The measured numbers (`studio_match_style`) are facts; trust them over your impression for pace, colour, text
size and loudness. Your eyes cover what they can't: what the pictures ARE, graphics, captions style, motion.

## Writing the channel rules (`studio_channel`)
`from_reference: true` writes the measured lines. Add, one short line each, what you saw and will copy, ending
with 3–6 **signature moves**: the things a viewer would name ("a red word-by-word caption at the bottom",
"every chapter opens on a black title card with a typing sound", "maps that draw their outline"). Mark with
`(must)` only what would make the video read as a different channel if missing. Add a last line listing what
can't be copied and how it is approximated.

## Can it be copied?
Classify each signature move:
- **engine**: the editor does it directly (cuts, grade, captions, text cards, music bed, crossfades, dips, frame
  shape, pictures in a box);
- **approx**: close enough with what we have (a scene you write in HTML, a still with a slow move instead of a
  video, a similar font);
- **custom**: needs a graphic written for it (an HTML scene: a counter, a map that draws itself, a headline card);
- **no**: we can't make it.

**Stop and ask** (offering the closest doable version, one line each) when the core look is a **no**:
- a presenter on camera, or the channel's own filmed footage;
- hand-drawn, stick-figure or 3D animation;
- gameplay the user would have to record;
- a cloned voice of a real person.

**Also ask, in the same message**, when the channel is mostly footage (30% or more of the time) and the user gave
none: their footage, or a stills-led version (archive photos, maps, cards, generated pictures with their OK).

Channels built on AI "reconstructions" are an approx: steer to free real material (public archives, agencies).

Partial gaps are approximated and listed in the delivery note. Never silently drop a signature move.

## Sound effects: measure, don't assume
Sound effects are only added for a kind of moment where the master clearly has them (a whoosh on every chapter
card, a typing sound under typed text). If you can't tell, leave them out: a missing effect is a small
imperfection, an effect on every graphic is a big one, and it is the most common way a copy sounds wrong. Many
channels' text pops are silent. Only use effects the user has the rights to.
