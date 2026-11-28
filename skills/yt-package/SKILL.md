---
name: yt-package
description: Write and check the title and thumbnail text for a YouTube video as one pairing: truncation, repeated words, vagueness and shouting, before it goes out. Use for "title ideas", "what should I call this", "thumbnail text", "my CTR is bad", or renaming and repackaging a video.
---

# Title and Thumbnail

The title and the thumbnail are ONE unit. Writing them separately is why most packaging fails: the thumbnail
repeats the title, and half the click surface says the same thing twice.

## Talking to the user
- Plain, short, friendly. No tool names. Same language the user writes in.
- One question round at most, at the start: what the video is (a link, a script or a sentence), and three of
  their videos if there is no voice profile yet.

## Before you write
1. **Their voice.** If this chat has no voice profile yet, ask for three of their own videos, read them
   (`get_video_transcript`) and write a short profile: how they talk, words they never use, who they talk to,
   what they will not claim. Use it for the rest of the chat.
2. **Never invent a number, a result or a source.** If a figure would help and you don't have one, ask for it or
   write the title without it.
3. **What already works** (quick): `find_similar_title_formats` with the video or the working title shows which
   title shapes are winning on other subjects (bands same 85+, close 78-84, loose); `search_viral_videos` on the
   subject shows the outliers. Borrow a shape, never a title. `view_thumbnails` on the top few shows what their
   thumbnails do.

## The checks (run on every title)
- **Length: 60 characters** is where desktop search cuts, **40** is a mobile home feed, **100** is YouTube's hard
  limit. Report both 60 and 40, because they fail differently: a desktop cut loses the tail, a mobile cut can
  lose the subject. Over 40, write out what a mobile feed shows (the first 40 characters, cut back to a whole
  word, then "...") and check the subject survives.
- **The thumbnail must not repeat the title.** Any shared word (other than the, a, an, of, for, to, in, on, and,
  or, is, are, with, your, you, my, I, this, that, it, how, what, why) is a repeat. Different words, same promise.
- **Three words maximum on the thumbnail.** At feed size a fourth word is a grey smear (four or more is a fail).
- **A number, a name or a date** beats every adjective. No number, date or name is the most reliable single fix.
- **Vague words** to swap for one: amazing, incredible, insane, crazy, huge, massive, ultimate, best, powerful,
  secret, revolutionary, mindblowing, epic, perfect, complete, everything.
- **Two all-caps words is the ceiling** (words over 2 letters) before a title reads as spam.
- **Front-load:** if the first three words are all filler (the list above), move the subject forward.
- An open question ("?" at the end) counts in its favour.

**Score** = 100 − 14 per issue + 4 per thing done right (inside 60 characters, one or two caps words for
emphasis, a concrete figure, an open question, thumbnail words different from the title), kept between 0 and 100.

## Write ten, keep two
Write ten titles, check and score them all, and show the user the top three with their score and the specific
issue on each (`"Title"  52 chars  score 82  x mobile: shows "I Let AI Run My Channel for 30..."`).
For the winner, write the thumbnail brief: the expression, the framing, the three words, and what the background
has to do to hold contrast at feed size.

If they want the thumbnail made: `prefill_thumbnail` with the title, the brief and reference thumbnails from
`find_thumbnail_references` (costs nothing; they press Generate). Use `generate_thumbnails` only when they ask
(it spends credits; they approve first). Judge the result at feed size, about a phone feed tile: if the three
words don't read there, the background is fighting them.

## The gate
Nothing here publishes: this skill writes, the user publishes. Every answer ends in a block they can copy, and
the last line of every run is the question: **ship it, or change it?**

## Not in the app yet
- An automatic title checker: run the checks above by hand.
