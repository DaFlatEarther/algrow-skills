---
name: commentary-video
description: One request in, a finished debate / interview commentary video out. Give a video idea (the title) and a reference YouTube video; the agent writes the script with commentary-script, then edits it with commentary-reaction without stopping in between, adding a subscribe call-to-action card after the intro (and, when the request says "hook", a music-and-hits sound bed under the cold open). Use it when someone sends an idea plus a reference video and wants the video made, not only the script.
---

# Commentary video: idea + reference → finished edit

This skill chains two others and adds two things (the subscribe card, the opt-in hook sound):
- **commentary-script** (`algrow:commentary-script`) writes the script. All of its rules apply: dramatic, no
  fact-check pass, the commentator wins, the `N) TITLE` delivery format.
- **commentary-reaction** (`algrow:commentary-reaction`) edits the video. Its locked look applies.

Before starting, read both skills (studio_skill) and their docs: commentary-script's `sop.md` and `style-notes.md`,
commentary-reaction's `edit.md` and `pitfalls.md`. This file wins on the hand-off between the two; they win on
everything else. This skill's own doc: `cta-and-hook.md` (the subscribe card scene and the hook sound, exact specs).

If they want only a script, use commentary-script. If they hand over a finished script, use commentary-reaction.

## The hand-off
- **No stop between script and edit.** The request is the ask: start the edit as soon as the script passes its
  checklist.
- **The edit gets the script without its title line** (the `N) TITLE` line would otherwise be voiced): the link on
  the first clip line, one range per line, and the narration.
- **The project name** is the video title without the number, with the number in front when there is one
  ("188 Title"). No number in the request: name it without one and say so in one line. Never invent a number.
- **Head start.** As soon as the original is found (script step 1), make the project (`studio_new`, 16:9) and start
  downloading the source (Algrow `download_video`, the whole video with sound, no section range) while you read the
  transcript and write.
- **Reuse what the script phase learned**: the frames show who is who; the transcript shows moments outside the clip
  ranges with the same people, which supply the 35–40 % interview share of the narration B-roll. The clip timing is
  already checked (the edit snaps the edges again anyway).

## Subscribe CTA after the intro (every video)
- **Script**: the intro is the two intro clips plus the hook narration. End that narration's body with this line,
  word for word, in every video:
  > If you support this, or you like this kind of content and want more, subscribe to the channel.

  Keep the transition after it as the pull into Act 1 (body "… she is about to ask it to do an enormous amount of
  work. If you support this, or you like this kind of content and want more, subscribe to the channel." then
  transition "It starts in his opening statement, with a front page."). The line is 18 words, about 6.5 s in Clive's
  voice, so it fits the 7 s card. It names nobody (the channel covers many people). Only one CTA per video: no likes,
  no comments, nothing at the end (end on a verdict). Its words count toward the narration total. Add to the script
  checklist: does the intro body end with the subscribe line, word for word?
- **Edit**: the shot under that sentence is the subscribe card (`cta-and-hook.md`): from the first word of the
  subscribe sentence to the first word of the transition sentence, so it plays for exactly the CTA. No zoom on it.
  Captions run over it as usual (the button sits mid-frame, above the caption band). QA: the card's frame shows the
  button and no readable logo behind it.

## Hook sound under the cold open (ONLY when the request says "hook")
Opt-in: add it only when the word **hook** is in the first message of the request (the one with the title and the
reference). Without it the cold open keeps only the clips' own sound. Don't add it on your own initiative and don't
ask about it. Why it exists: openings that are only talking (speech 84 %, music 0 %) reached about 15 % fewer
viewers at 7 days than openings with music or sound design. Spec and levels in `cta-and-hook.md`. In the delivery
note say "hook sound added (bed + hits)".

## The run
The inputs are the idea or title, the reference link and any notes (who to focus on, the video number, the length).
Don't ask anything the two skills already answer. Start.
1. **Status and ETA up front**, in one or two lines: the script comes first, then the edit.
2. **Script**: commentary-script steps 1–7, with the subscribe line at the end of the intro body. Right after step 1:
   the project and the source download (above).
3. **Show the script**: one line in chat (the runtime and anything the user has to decide, then carry on with the
   safe default) and save it in the project plan (`studio_plan`). Paste the whole script only if the user asks. Don't
   wait for a reply.
4. **Edit**: commentary-reaction from step 1 (the source is already downloading). Voice as soon as the script is
   parsed. Put the subscribe card under the subscribe sentence. Only if the first message said "hook": after the clips
   and narration are placed, add the hook sound under the cold open, before checking and before any render.
5. **Deliver**: commentary-reaction step 8 (open the project for the user, a few short lines). Render only when the
   user asked for renders, in this request or earlier in the same batch: then render right after QA and don't ask.

## Not in the app yet
- **Licensed music and sound-effect library** for the hook sound: it needs a dark, restrained bed and four effects
  (a cinematic boom, a reverse riser, a bass hit, a suspense sting). Use files the user gives (with the rights to
  use them); without them, say the hook sound needs them and deliver without it.
- **Automatic peak-safe duck and offline mix check** for the hook bed: set the levels by hand (`cta-and-hook.md`)
  and check the render's measured loudness; the user listens once from 0:00.
- **Word / Google Docs export of the script**: it is shown in chat and kept in the project plan.
