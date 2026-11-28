---
name: channel-style
description: Make a new video in a YouTube channel's editing style. Give a channel (link, @handle or one of its videos) and what the video is about (a topic, your own script or your own voice-over); the agent studies the channel's pace, captions, text, colour and sound, makes the video on the timeline, checks it against the channel second by second and fixes what is off.
---

# Channel Style Video

One request in, a finished video out, edited the way a chosen YouTube channel edits. We copy the channel's
STYLE (rhythm, captions, text cards, colour, sound, hook and structure) onto a NEW video of our own. Never its
content: not its footage, voice, music, logo, name, branded intro or lines.

The user may not be technical. Small imperfections are fine; big fumbles are not: wrong pictures, cut-off or
overlapping text, watermarks, a look that doesn't read as the channel, bad audio, a video that stops.

Docs (read with studio_skill, doc): `study.md` (how to study the channel and decide what can be copied),
`qa.md` (the checks, the second opinion and the match check, with their pass marks).

## Talking to the user
- Plain, short, friendly. No tool names, file paths or jargon. Same language the user writes in.
- **At most one question round, at the start**, only when something is missing: the channel, or what the video
  is about. Multiple choice, recommended option first. Everything else: pick the sensible default and say it in
  one line.
- Later stops, only these: the channel's core look can't be copied (study.md, "Can it be copied?"); you need
  something only the user can give (footage for a footage-led channel, Algrow credits, approval to spend credits
  on generated pictures).
- Say the total time up front, then one line after each stage with what's next and roughly how long
  ("Done studying the channel. Next: the script, about 10 minutes.").
- When something breaks, fix it yourself (retry, another source, a fallback). Don't report errors the user
  can't act on.

## What the user's message means
| They write | It means |
|---|---|
| a channel link, `@handle`, or any video link | the channel (a video link means that video's channel) |
| only a niche, "find a channel about X" | find one: `search_channels` (deferred: ToolSearch), pick a big long-form one, say which in one line |
| ~80+ words, or a text / document file | **their script**: voiced word for word (fix only obvious typos, list them) |
| an audio or video file of them speaking | **their voice-over**: used as is, never re-voiced |
| a short phrase, a title, "about X" | **a topic**: we research and write the script |
| "5 min", "short" (3 min), "long" (12 min) | the length; otherwise a topic is 8 min and a script or voice-over keeps its own length |
| "darker", "no captions", "female voice", "faster" | wishes on top of the channel's style: they win over the channel |
| "change X" on a finished video | change it on the same project, check, render again (keep the old render) |
| "compare it with the channel", "what's missing" | the match check (qa.md) on the latest render, then fix |

## The flow
Make the project first: `studio_new` with `skill: "algrow:channel-style"`, the channel's shape (16:9 for long-form;
vertical only when the channel posts Shorts only) and a clear name.

### 1. Study the channel (study.md has the detail)
1. `get_youtube_video_data` / `get_channel_uploads` (ToolSearch) to list its long-form uploads (3 min+, no lives,
   trailers, Shorts or re-uploads). Check the channel's NAME matches what the user meant (a handle can belong to
   someone else).
2. Pick 4: the 2 most viewed and the 2 newest that are at least 3 days old. A hit over ~3 years old that looks
   different is swapped for a recent hit (old style is not current style).
3. Look before measuring: `get_video_frames` on the opening of one or two of them. If the look is a presenter on
   camera, hand-drawn or 3D animation, or gameplay, go straight to "Can it be copied?".
4. **Choose ONE master**: the newest normal upload (not a one-off format or a collab; then the next newest). The
   other three only confirm what is constant. Everything we copy must be something the master does. A thing
   seen only in an older video is left out, even if it looks good. Mixing looks from several videos is the
   number one reason a result gets rejected.
5. `studio_match_style` with the master's link, `sheet: true`. That measures the cut rhythm, hook pace, grade,
   frame shape, on-screen text, loudness, music bed and tempo, and becomes the project's reference.
6. `get_video_transcript` of the master: words per minute (words / spoken minutes), how it opens (first 5, 15,
   30 s), how it is structured, how it talks.
7. `studio_channel` create with `from_reference: true`, then add the rules you saw that the numbers can't hold
   (study.md lists what to write). The project follows it, and every later edit is checked against it. A second
   video for the same channel reuses that channel (studio_channel link) if it was made in the last 60 days.
8. **Can it be copied?** (study.md). Stop and offer the closest doable version when the core look is a no.

### 2. The ingredients
- **Script** (topic): research on the web. Every number, date, name and quote has one solid source; no invented
  quotes. Length = minutes × the master's words per minute (about 150 if unknown). Follow the channel's structure
  and tone, never its lines or its angle. The first two sentences make leaving feel like missing something; keep
  open loops through the body. Write for the ear. Keep the sources for the delivery note.
- **Script** (theirs): unchanged apart from obvious typos (listed).
- **Voice**: `studio_voices` with words describing the channel's narrator (gender, age, energy, accent); pick the
  closest. For a long script ask before spending credits. `studio_voice` voices it (Stealth voices come with word
  timings). Their own voice-over: add it and `studio_transcribe_voice`. Never clone a real person's voice.
- **Pictures**: first write, for each line, what the viewer should SEE (a concrete noun or action from that line).
  Then source, in this order:
  1. the user's own footage and pictures (ask in the opening question when the channel is footage-led and none
     was given);
  2. free licensed stills: Wikimedia Commons, public-domain government and agency archives (keep the licence
     and author for the credits; 1600 px wide or more);
  3. `generate_image` for what can't be found (costs credits: ask first);
  4. text cards, maps and simple HTML scenes you write yourself (`studio_add_text`, a scene file).
  Never download and recut other people's videos (movies, TV, other creators, news). Look at every source before
  using it (`studio_inspect_media`): reject watermarks, logos, burned-in subtitles, black bars, blurry or tiny
  frames, the wrong subject. Budget roughly 15–25 shots per minute and don't loop clips.
- **Music**: only a track the user has the rights to (or one they give). `studio_music` ducks it under the voice.
  If the master has no music bed, use none.

### 3. Put it together
- With footage: `studio_replicate` cuts it to the master's measured rhythm, picks shots, fits the grade, the frame
  shape and the text cards in one call. Then fix by hand what it can't know (which picture goes with which line).
- Without footage, or for the details: `studio_edit` with every clip pinned to the words it illustrates (w:<index>
  from the transcript), never cutting inside a spoken word. Hit the master's numbers: shot median, the hook's
  faster pace, cuts per minute.
- Text and captions as the master does them, nothing it doesn't: `studio_captions` only if the master has
  captions; text cards where it puts them, at its size and colour (the measured numbers say where); a card never
  covers the captions.
- Sound: voice first, music bed under it at the master's level, sound effects only if the master uses them on
  that kind of moment (study.md).
- Read every warning from the checks and fix it or knowingly accept it.

### 4. Check, then deliver (qa.md has the pass marks)
1. **Self check**: `studio_look` at the hook seconds and through the body; fix what is obviously wrong.
2. **Match check (never skip)**: `studio_render`, then `studio_match_check`. Look at the reference-over-ours
   image, write "What I did wrong" (numbered, with the evidence and the fix) and the checklist in qa.md, fix,
   render and check again. Up to 2 rounds.
3. **Second opinion**: a fresh sub-agent (the Agent / Task tool) that sees only the match check's images and the
   channel rules, answering in a fixed format (qa.md). It opens the images itself from their file paths. Fix each
   BIG problem or answer it with evidence, then render and match-check again. Up to 3 rounds.
4. **Deliver**: the final render, then a short message: how long it is and 2–3 things copied from the channel.
   Keep a delivery note in the project (`notes.md`): imperfections at the top, what was copied and what was
   approximated (and why), credits (music, pictures, fact sources), 3 title ideas, anything at risk of a
   copyright claim, and the match summary (fixed / still different).

## Before you deliver (every line, no exceptions)
- [ ] One master named; channel rules written (`studio_channel` create, project follows it).
- [ ] Narration within ~10% of the master's words per minute (shorten the script or pick a faster voice).
- [ ] Second opinion run (a sub-agent, qa.md) and every BIG problem fixed or answered.
- [ ] `studio_match_check` run after the last change. Every "off" line is either fixed (move TOWARD the
      master's number: never change something away from it because it looks nicer) or written in the note
      with the reason it can't be fixed. A look that drifted from the master is the failure this skill exists
      to prevent: if the master is dark and high-contrast, ours is too.
- [ ] `notes.md` written; the user told how long it is and 2–3 things copied.

## Traps
- A tool that seems broken (a scene drawn at the wrong size, a render that fails twice): try once to rule out
  your own mistake, then tell the user it's an app problem and carry on with what works. Don't spend the run
  debugging the editor.
- The measured text size and text cards per minute count EVERY line of text on screen, including documents,
  web pages and tweets shown as pictures. When the master mixes big punch text with screenshots full of small
  text, size your punch text from what you SEE in its frames, and say so in the note instead of shrinking it.
- Never install or run software on the user's computer to make content (benchmarks, demos): facts come from
  sources you cite.
- A signature move you can't do is approximated and listed in the note. Never drop one silently.
- Captions use the script's spelling: transcription writes numbers as digits.
- Stock or agency clips often carry their own cuts, corner text or burned-in captions: look around the in-point.
- A date or era tag over an obviously modern picture reads as fake. Never put a name label on a photo of
  someone else.
- Sound effects are a style choice: measure them, don't assume (many channels' text pops are silent).
- A still map reads as a slide: draw its outline on, or move over it.
- Text cards need a moving background; a card on a frozen frame looks broken.
- Labels go in the margin, never on the detail they point at.
- Draw maps from open map data; never screenshot a map service.
