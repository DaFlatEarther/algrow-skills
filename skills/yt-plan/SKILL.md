---
name: yt-plan
description: Plan a week or a month of YouTube uploads (what to post, when, in what order) sized to the hours the creator really has. Use for "plan my week", "content calendar", "what should I post", "I have no idea what to make next".
---

# Upload Plan

A plan that doesn't fit the week is a list of regrets. Ask two questions before writing anything: **how many
hours do you actually have**, and **what is already half-made**.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- One question round, at the start: the two questions above, plus their channel if you don't have it, and the
  best day to post from their own YouTube Studio analytics (ask; don't assume Tuesday).

## Before you write
1. **Their voice.** If this chat has no voice profile yet, read three of their own videos
   (`get_video_transcript`) and write a short profile: how they talk, words they never use, who they talk to,
   what they will not claim. Working titles are in their words.
2. **Never invent a number, a result or a source.**
3. **What exists and what works** (quick): their recent uploads (`get_youtube_video_data` with the channel URL),
   their top comments for repeated questions (`include_comments: true` on the latest video), and what is rising
   in their niche (`search_trending`, `search_viral_videos`). The ideas for the anchor and the cheap one come
   from these, not from nowhere.

## The shape of a week
- **One anchor.** The video the week is for. It gets the most time and it goes out on the day the channel's own
  analytics say is best.
- **One cheap one.** Built from something that exists: a clip, a reaction, a follow-up to the comment that got
  the most replies last week.
- **Shorts from the anchor.** Three, cut from the long video, not written separately: the yt-shorts skill finds
  them.

Three uploads in a seven-day week, not seven. A plan that posts daily is not a plan anyone keeps, and the empty
days are what make the filled ones survive a bad week. A month is four of these weeks, with the anchors in an
order where each one sets up the next.

## What to hand back
A table: day, format, working title, the one sentence it promises, and what already exists for it. Then the
honest line at the bottom: how many hours this costs, and what to drop first if the week goes wrong.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- The channel's own YouTube Studio analytics (best day and hour to post): ask the user.
