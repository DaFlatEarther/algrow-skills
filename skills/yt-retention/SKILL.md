---
name: yt-retention
description: Read a video's YouTube Studio audience-retention export (or a screenshot of the chart), find where viewers really leave, and say the one thing to change. Use for "why do people stop watching", "my retention is bad", a pasted retention chart or CSV, or "fix my pacing".
---

# Retention Read

The retention graph is the only honest feedback YouTube gives you. Almost nobody exports it.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- If they have no export, tell them how to get it, in one line: YouTube Studio -> the video -> Analytics ->
  Engagement -> the audience-retention chart -> the download icon -> "Audience retention". A screenshot of the
  chart also works (read the curve off it, less exactly). Ask for the video link too.

## Reading the file
Two columns: a position (a percent of the video, or seconds) and the percentage still watching. Use the rows with
two numbers; you need at least 8 points. If the position runs only to 100, it is a percent of the video: turn it
into seconds with the video's length (`get_youtube_video_data`).

## Three different problems
- **HOOK LEAK**: what is lost in the first 30 seconds = the start value minus the lowest value at or before
  0:30 (with no length known on a percent axis: the first 10%). **Under 25 points is healthy, 25-40 is leaking,
  40+ is severe.** This is always the first thing to fix and it is always the first fifteen seconds of script,
  never the edit (the yt-script skill rewrites it).
- **CLIFFS**: single steep drops. For each step between two points, the drop per unit of position; the five
  steepest that lose more than 0.8 points are the cliffs. A cliff is a moment: a topic change with no signpost,
  a sponsor read, a long setup. Name what was being said there: `get_video_transcript` for the words and
  `download_video` with `format: "subtitles"` (Algrow, deferred: ToolSearch) for the times; read the lines
  within 4 s either side of the cliff. `get_video_frames` at that time shows what was on screen. That is what
  makes the report actionable instead of interesting. No cliff steeper than 0.8: the loss is all slide.
- **SLIDE**: the steady bleed across the middle = the average drop per unit after the hook. A flat slide is
  pacing. The fix is cutting, not rewriting (the yt-edit skill tightens their recording; in a Video Studio
  project, `studio_talking_head` with `tightness: "tight"`).

## What to hand back
Name the single biggest leak and one change for it. Not a list of five. Then, only if asked, the rest:
```
HOOK LEAK   31% lost in the opening   [leaking]
CLIFFS      -4.2% at 2:10  "okay so before we get into it, this video is sponsored by..."
SLIDE       0.35% per 1% of the video across the middle
```
If the hook leak is healthy and the slide is flat, say the video is fine and the problem is packaging: send them
to the yt-package skill.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- Reading retention straight from the user's YouTube Studio: they export the file or send a screenshot.
