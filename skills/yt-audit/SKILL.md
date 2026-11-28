---
name: yt-audit
description: Audit a YouTube channel end to end (titles, thumbnails, the first fifteen seconds, upload rhythm, retention) and end with the ONE fix to make first. Use for "audit my channel", "why isn't my channel growing", "review my videos", or a pasted channel link.
---

# Channel Audit

An audit that lists twenty problems is a way of avoiding the one that matters. This ends in ONE fix.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round when they gave a channel. If they didn't: ask for the channel link or @handle.
- Say up front it takes a few minutes, then one line per stage.

## Before you write
1. **Their voice.** The fix you hand back is in their words. Read three of their videos
   (`get_video_transcript`) and keep a short voice profile: how they talk on camera, words they never use, who
   they talk to, what they will not claim. On an audit the videos you read below do this.
2. **Never invent a number, a result or a source.** Every claim in the audit points at a title, a thumbnail, a
   line of transcript or a number from the tools. If you don't have a figure, say so.

## Getting the channel
- `get_youtube_video_data` with the channel URL (`max_videos: 30`, `sort: "recent"`, then `"popular"`) gives
  exact titles, views, lengths and upload dates. `get_channel_uploads` (needs the UC id: `search_channels` /
  `search_shorts_channels` for a handle) reads the Videos or Shorts tab live.
- Check the channel's NAME matches what the user meant (a handle can belong to someone else).
- `get_channel_growth` (channels Algrow tracks) shows subscribers and views per day: whether it is flat,
  growing or falling, and which upload moved it.

## What to look at, in this order
1. **The last ten titles, as a set.** Read them as a list, the way the channel page shows them. Do they promise
   different things? Run each through the title checks in the yt-package skill (studio_skill `algrow:yt-package`).
   A channel where every title is the same shape has a format problem, not a title problem.
   `find_similar_title_formats` on their best and worst shows whether the shape works for anyone else.
2. **The thumbnails, at feed size.** `view_thumbnails` on the last ten. Judge them as a phone feed tile. What
   survives? If three of them are unreadable at that size, that is the fix and nothing else matters yet.
3. **The first fifteen seconds of the three most recent.** `get_video_transcript` (the first ~40 words are the
   first 15 s at 150 wpm) and `get_video_frames` with `to_seconds: 15` for what is on screen. Score each opening
   line with the hook score in the yt-script skill (studio_skill `algrow:yt-script`, doc `hookscore.md`). This is
   where most channels lose.
4. **Upload rhythm.** Not frequency: CONSISTENCY, from the upload dates. Six videos in one week and then nothing
   for a month is worse than one a fortnight forever.
5. **The retention shape**, if they can export it from YouTube Studio: the yt-retention skill reads it.
6. **Their outliers.** Each recent video's views over the channel's median (the yt-viral way): the two best and
   the two worst say more than the average.

## What to hand back
- The single biggest fix, named, with what to do this week.
- Three things already working, so they don't break them. Be specific: "your energy is good" is not an
  observation; "the three videos that open on the result held their views 3x the median" is.
- What NOT to do yet, and why.

Never open an audit with praise you don't mean, and never end one with a list of twenty things.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- The channel's own YouTube Studio analytics (retention, click-through, best day to post): ask the user for the
  export or a screenshot.
