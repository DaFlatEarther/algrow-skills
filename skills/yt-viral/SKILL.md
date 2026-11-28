---
name: yt-viral
description: Find what is really working in a YouTube niche right now, ranked by how far each video beat its own channel's usual views, and name the title formula each one used. Use for "what's working right now", "find viral videos in my niche", "why did this blow up", competitor research, or a swipe file.
---

# What's Working

Raw view counts rank channel size, not ideas. This ranks by **the multiple over each channel's own median**,
which is the only version of the question that is about the video. A 400k video on a 2M-subscriber channel is a
normal Tuesday; a 400k video on a channel whose median is 30k is the thing worth studying.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round when they gave a niche or channels. If neither: ask for their niche or channel.

## Collecting
- **A niche**: `search_viral_videos` (long-form or Shorts, recent upload window) already ranks by outlier score,
  Algrow's multiple over the channel's usual views. `search_trending` shows the subjects and title formats rising
  now.
- **Named competitor channels**: `get_channel_uploads` (needs the UC id: `search_channels` for a handle) or
  `get_youtube_video_data` with the channel URL (`max_videos: 30`). Compute each video's views ÷ the median views
  of that channel's videos you collected. You need at least **four videos per channel** or a median means
  nothing: skip that channel and say you did ("a median off one or two videos is not a median"). Compare like
  with like: long-form with long-form, Shorts with Shorts, and leave out videos under a few days old.
- Keep videos at **1.5x their channel's median or better** (2x when there are plenty).
- **Read, don't scrape.** Public listings only, never a logged-in session or the user's account.

## Naming the formula
For each outlier, name the title's formula from the 21 in the yt-script skill (studio_skill `algrow:yt-script`,
doc `hooks.md`, "Sounds like" marks; no hits = unclassified). `find_similar_title_formats` on the top ones shows
whether the format wins across subjects (it does when the "same" band has several outliers). `view_thumbnails`
on the top five shows what the packaging does. The formula is a judgement about the TITLE, not a claim about why
the video worked: say so when you present it.

## What to hand back
The top five: multiple (e.g. `6.4x  412,000 vs 64,000 median`), channel, title, formula. Then how many outliers
each formula has, and the ONE structural thing they share. Then the harder line: which of those the user could
actually make this week, in their voice, with what they have. If nothing cleared the bar, say so (collect more
per channel or lower the bar).

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**
