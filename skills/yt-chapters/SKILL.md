---
name: yt-chapters
description: Write YouTube chapters (timestamps) for a video from its transcript, checked against YouTube's own rules so they actually show up. Use for "add chapters", "timestamps", "break this video into sections", or when writing a description that needs them.
---

# YouTube Chapters

A chapter list that breaks YouTube's rules silently doesn't become chapters at all: the block just sits in the
description doing nothing. This one is checked before it is handed over.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round unless there is no video. Default: about 7 chapters (8 for a video over 15 minutes, fewer
  for a short one); say it in one line.

## Getting a transcript WITH times
Boundaries need real times. Never guess them from word counts.
- **A video file, or a Video Studio project** (best): open it in a project (`studio_new`, `studio_add_media`) and
  `studio_transcribe_voice` (local, no credits). Then `studio_beats` with `max_seconds: 12` gives every sentence
  with its start time and words, and the pauses between them; `studio_find_words` finds a phrase's exact time.
  A project that was already cut (yt-edit) has its words re-timed to the cut: use those, they match the export.
- **A published YouTube video**: `get_video_transcript` gives the words but not times. For times,
  `download_video` (Algrow, deferred: ToolSearch) with `format: "subtitles"` returns the captions as an SRT with
  a time on every line (human captions first, then auto-generated). Auto captions run in short fragments: treat
  a gap between lines as the pause. If they paste a caption file (.srt / .vtt), read its times directly.
- `get_youtube_video_data` gives the exact length (the last chapter runs to the end).

## Finding the boundaries
A chapter starts at a pause where the subject changes. For every pause between two sentences:
- **score = pause length (s) × 1.6 + vocabulary shift × 3.2**
- vocabulary shift = 1 − (content words shared by the ~12 phrases before and the ~12 after ÷ all content words in
  either). Content words: 4+ letters, not common words (the, and, with, this, that, about, really, just, going,
  make, have, would, ...).
Take the highest-scoring pauses, one by one, keeping each at least 10 s from every chapter already picked and at
least 10 s before the end, until you have the target count. The first chapter is always 0:00.

## The rules, which are not optional
- The first entry must be **0:00**.
- There must be **at least three**.
- Each must be **at least 10 seconds** long.
Check all three on the final list. If one fails, fix it (merge, move or drop a boundary) and say so. Never hand
over an invalid list. Format each line `m:ss Title` (`h:mm:ss` past an hour), one per line.

## Retitle every line
The boundaries are found well; first-draft titles are just the section's most frequent topic words ("Thumbnails
Titles Packaging") and are placeholders. Rewrite each one as the promise of that section, in the user's voice,
three to five words.

Chapters are also a retention check: if a section can't be named in five words, it is two sections or it is
filler. Say so when you see it.

## What to hand back
The chapter block, ready to paste under the description, then one line: "N chapters, all valid" (or what you
fixed). If the yt-seo skill is writing the description, the block goes in after the link.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**
