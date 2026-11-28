---
name: yt-shorts
description: Find the Shorts hiding inside a long video, write a new first line and on-screen text for each, and (when asked) cut them as vertical Shorts in Video Studio. Use for "cut this into shorts", "clip this", "repurpose this video", "what should I clip".
---

# Shorts From a Long Video

A Short cut out of a long video is not a clip of the best moment. It is a moment that **survives without the
video around it**, which is a much smaller set.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round when they gave the video. Default: find five, make none until they pick (unless they said
  "make them").

## Getting the transcript with times
- Their video file or a Video Studio project: `studio_transcribe_voice`, then `studio_beats` (sentences with
  times) and `studio_find_words`.
- A YouTube link: `download_video` (Algrow, deferred: ToolSearch) with `format: "subtitles"` gives the captions
  with times; `get_video_transcript` gives the words alone.

## Picking
Read the transcript and find spans of **20-55 seconds** where all three are true:
1. It opens on a complete thought. If the first sentence needs the previous minute, it is not a Short.
2. There is a turn in it: a claim, then something that complicates or proves it.
3. It ends on a line, not a trail-off.

Rank the candidates and show the user the top five with their timecodes and first line, so they can reject one
without reading the whole transcript.

## Writing each one
- **A NEW first line.** The long video's line assumes context this viewer doesn't have. Write the replacement
  and score it with the hook score in the yt-script skill (studio_skill `algrow:yt-script`, doc `hookscore.md`).
  They can record it, or it goes on screen over the existing opening.
- **On-screen text for the first two seconds**, different words from the spoken line.
- **A loop point**: what the last line sets up so the first line answers it.
- **Vertical framing note**: what gets cropped out of a 16:9 frame and whether that matters (a screen share or
  a second person usually does).

## Making them (when asked)
One project per Short: `studio_new` (vertical) with the source video, then:
- a talking head: `studio_talking_head` on the source, then keep only the chosen span (studio_edit: trim the
  camera clips to its source range, delete the rest); an already-tight video: `studio_add_media` and set the
  clip's `in` and end to the span;
- `studio_format` vertical with `fill: "crop"` (the zoom centres on the face) or `"blur"` when the whole frame
  matters (a screen, two people);
- `studio_captions`, then the first-two-seconds text with `studio_add_text` (kept clear of the captions and the
  face);
- `studio_look` at 0, 1, 2 s, the turn and the last second; `studio_render`.

## The gate
Nothing here publishes: this skill writes and cuts, the user publishes. Every answer ends in a block they can
copy, and the last line of every run is the question: **ship it, or change it?**
