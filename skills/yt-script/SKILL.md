---
name: yt-script
description: Write a YouTube video script from a raw idea. Five hook options from 21 proven formulas, each scored, then the full spoken script beat by beat with what is on screen. Use for "write my next video", "a hook", "an opening line", "what should I say", or when someone is about to record without their first fifteen seconds.
---

# YouTube Script

One idea in, a script somebody finishes watching out.

Docs (read with studio_skill, doc): `hooks.md` (the 21 hook formulas: shape, example, when each fails),
`hookscore.md` (how to score a hook: five properties, the verdict, the bands). Score every hook with
hookscore.md. Never eyeball it.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- One question round at most, at the start, only for what is missing: the idea, and (if there is no voice
  profile yet) three of their videos.

## Before you write
1. **Their voice.** If this chat has no voice profile yet, ask for three of their own videos (links or files).
   Read them (`get_video_transcript`; a file: `studio_transcribe_voice` in a project) and write a short
   profile: how they talk on camera, words they never use, who they talk to, what they will not claim. Show it
   in one line and use it for the rest of the chat. A script in the wrong voice is worse than no script,
   because they have to read it out loud.
2. **Never invent a number, a result or a source.** If a figure would make a line stronger and you don't have
   one, ask for it, find it on the web with a source, or write the line without it.
3. Optional, quick: `search_viral_videos` / `find_similar_title_formats` on the idea to see which angle and
   title shape is working now (the yt-viral skill does this properly).

## The shape
**The first 15 seconds are the whole job.** They do three things or the video leaks: confirm the click the
title promised, open a question the viewer can't close, and prove the payoff exists.

1. **Hook.** Write FIVE against the formulas in `hooks.md`, score them all (`hookscore.md`), keep the top two
   and show the user both with their scores. Never hand over one hook.
2. **The turn** (0:15-0:45). Say what the video is going to do, in one sentence, and start doing it. No channel
   intro, no "before we get started", no subscribe pitch: those are the most common cause of the 0:30 cliff.
3. **The body.** One idea per beat. Mark each beat with what is ON SCREEN, not just what is said. A talking
   head with nothing to look at is a podcast.
4. **The payoff.** Deliver what the hook promised, explicitly, and say you are delivering it ("that's the
   prompt, it's in the description").
5. **The close.** One ask. Not three.

Hook rules that apply to every formula: confirm the title in the first sentence (a hook that ignores its own
title is why people leave at 0:08); one idea (a hook carrying two promises keeps neither); specific beats big
("400 to 200,000 in seven months" beats "massive growth"); show the artifact inside 20 seconds if you promised
one; never open with who you are.

## What to hand back
- the two best hooks, each with its scored panel (hookscore.md)
- the script, beat by beat, with `[ON SCREEN: ...]` on every beat
- the runtime at 150 words per minute (or the user's own pace, measured from their videos)
- one line: which formula the winning hook used and why it fits this idea

If they want it made into a video right away: the voice-over (`studio_voices` + `studio_voice`, ask before a
long script) or their own recording (yt-edit), and the `[ON SCREEN]` lines become the edit plan
(`studio_plan`).

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- A voice profile saved across chats: it is rebuilt from three videos in each new chat (or reuse the lines in
  the user's Video Studio channel rules if they keep them there).
- An automatic hook scorer: score by hand with hookscore.md.
