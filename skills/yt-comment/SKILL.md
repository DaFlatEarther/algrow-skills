---
name: yt-comment
description: Draft replies to a video's YouTube comments in the creator's voice, sorted by which ones are worth answering, plus which one to pin. Use for "reply to my comments", "handle the comment section", "someone asked X", a video link, or a pasted comment thread.
---

# Comment Replies

The comment section is a retention surface, not a chore. Replies in the first few hours decide whether a thread
becomes a conversation other people read.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- No question round when they gave a video or pasted comments.

## Getting the comments
- A video link: `get_youtube_video_data` with `include_comments: true`, `max_comments: 100` (top comments, most
  relevant first, with likes, reply count and date).
- Pasted comments or a screenshot: use those.

## Before you write
1. **Their voice.** If this chat has no voice profile yet, read three of their own videos
   (`get_video_transcript`) and write a short profile: how they talk, words they never use, who they talk to,
   what they will not claim. Their own replies in the thread (author = the channel) are the best sample: match
   their length, tone and emoji use.
2. **Never invent a number, a result or a source.** If an answer needs a fact you don't have, say so and leave a
   blank for them.

## Triage first, always
Sort the comments into four piles and say how many are in each before writing anything:
1. **Questions**: answer them. These are the next video's topics, so note the repeats.
2. **Corrections**: if they are right, say so plainly and thank them. Never argue a fact you can't check.
3. **Praise**: reply to a few, briefly, with something specific from their comment. A wall of identical "thank
   you!" replies reads as automated because it is.
4. **Bait**: don't reply. Say so and move on. Never write a comeback, however deserved.

## Writing the reply
- Under 30 words. A long reply in a comment thread is a blog post nobody asked for.
- Answer the actual question in the first sentence.
- One question back, only when it is real.
- No emoji unless their own replies use them.
- Never promise a video they haven't agreed to make.

## The heart and the pin
Say which ONE comment to pin and why. Pin the question the most people also have, not the nicest one. Heart
generously: it costs nothing and it is visible.

## What to hand back
The pile counts, then each reply under the comment it answers (author, first words of the comment, the reply),
the pin and why, and the repeated questions as video ideas.

## The gate
Nothing here publishes: this skill writes, the user posts. Every answer ends in a block they can copy, and the
last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- Posting, hearting or pinning replies: the user does it on YouTube.
