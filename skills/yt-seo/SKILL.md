---
name: yt-seo
description: Write the description, tags and search-facing text for a YouTube video, aimed at the words a real person types into search. Use for "write my description", "tags", "SEO", "help this video get found", "nobody is finding this".
---

# Description and Search

Search is a smaller lever than packaging and a bigger one than people think for evergreen videos. For a video
aimed at the subscriber feed (news, a vlog, a reaction), say so and spend the effort on the yt-package skill
instead.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round when they gave the video or its script. Ask only for a link or resource they want in it if
  the video mentions one.

## Before you write
1. **Their voice.** If this chat has no voice profile yet, read three of their own videos
   (`get_video_transcript`) and write a short profile: how they talk, words they never use, who they talk to,
   what they will not claim.
2. **Never invent a number, a result or a source.**
3. **What the video says**: `get_video_transcript` (or their script, or `studio_transcribe_voice` on a Video
   Studio project), and `get_youtube_video_data` for the title and length.

## The description
- **The first two lines are the only ones anyone reads.** They show above "...more" and they are the search
  snippet. Say what the video gives them, in the words they would have typed.
- Then the link or the resource, if there is one, so it is above the fold.
- Then chapters (the yt-chapters skill writes them, checked against YouTube's rules).
- Then the long version: what is covered, who it is for, what it assumes.

## Tags, honestly
Tags are a weak signal and YouTube has said so. Use them for disambiguation (spellings, tool names, the
abbreviations people actually type) and stop. Fifteen is plenty. A wall of tags is not a strategy, and stuffing
unrelated ones is against YouTube's terms.

## The query test
Before handing anything over, write the three search queries this video should win, and check the title and the
first two description lines contain the words in those queries. If they don't, the problem is the title, not the
description: say so. `youtube_search` (Algrow, deferred: ToolSearch) on each query shows what ranks there now
and how they word it.

## What to hand back
The description in one copyable block (chapters in place), the tags as one comma-separated line, and the three
queries with a tick or cross for each.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**
