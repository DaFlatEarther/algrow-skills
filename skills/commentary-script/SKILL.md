---
name: commentary-script
description: Write the script for a dramatic debate / interview commentary video. Give a video idea (usually the exact title) and a reference YouTube video; the agent finds the original debate or interview, matches the people named to faces, picks the strongest exchanges with exact timestamps and writes punchy narration in which the featured commentator takes the other side's arguments apart. Delivered in a compact "N) TITLE / link range / narration / range" format ready for the commentary-reaction edit.
---

# Commentary script

**What the user sends**: a video idea (usually the exact title) and a reference video, often a fan re-upload with its
own commentary. Sometimes notes: who to focus on (described by how they look, "the girl in the pink hijab"), what may
fill the runtime ("if it's not 18–20 min, add the commentator arguing with the host"), the video number. Write the
script and deliver it. Don't build the video until they ask (then use commentary-reaction, without the title line);
commentary-video does both in one go.

Docs (read with studio_skill, doc): `sop.md` (the full writing procedure: read it in full before every script),
`style-notes.md` (what the reference scripts teach, and a worked example). The SOP wins over the notes, except where
the rules below override it.

## Rules that override the SOP
- **No fact-check pass** by default: skip SOP §3 step 6, §8 research, the §13 F notes and the FACTUAL INTEGRITY
  block of §14. Write from the footage and what you already know. Still never invent numbers, quotes or events; if
  you aren't sure of a figure, write the line without it. If the user asks for a checked script, run those steps.
- **Dramatic first.** Every script is a confrontation building to a payoff: a hook that hits in the first line, high
  stakes stated early, cliffhanger transitions into each clip ("And that's when it falls apart."), confident
  verdicts after the key exchanges, sarcasm where it lands, clickbait titles in the channel's style ("Islamist
  Starts CRYING…"). Vary the punch words so they don't go stale. The SOP's craft rules still apply: explain why an
  exchange matters; don't just describe what is on screen.
- **Angle**: the featured commentator wins. The speakers the user names get the screen time; a host only fills
  runtime or carries one of their questions. Each section sets up their argument and takes it apart, and ends on a
  verdict for the commentator. No "fair enough" concessions to the other side. Always aim at the argument, never at
  religion, ethnicity or identity (one line may condemn something ugly, like a slur, without conceding the
  argument), and never claim a win the footage doesn't show.
- **Delivery format**: only `N) TITLE` (N = their video number, `___` if unknown), the `link range` line, then
  narration and bare ranges (en dash) alternating. No SOP §13 headings, labels, dialogue, positions or notes.
  ```
  ___) Commentator SHUTS DOWN Student In A Heated Immigration Debate
  https://www.youtube.com/watch?v=XXXXXXXXXXX 59:53-1:00:03
  1:02:40–1:02:50
  A student takes the microphone and tells the room … And by the end of the night, he asks one question nobody in
  that room will answer. It all begins with a single sentence.
  19:57–20:18
  This is the first episode of …
  ```
- **Sources the user has excluded** (a channel, an event) are never used, for clips or interview B-roll. If the only
  original of an exchange is excluded, pick another event or interview with the same people.
- **What stays from the SOP**: real timestamps and exact quotes (the edit and the captions depend on them); no
  reactions that aren't in the footage (the viewer sees the clip right after); criticise the argument, not the
  person's religion or identity.

## The run
1. **Find the original** (SOP §3). `get_youtube_video_data` for the reference (title, channel, date, length). If it is
   a re-upload, a reaction or a clip channel (fan uploads add their own commentary), find the full original with
   `youtube_search` (the event, the people, "full debate") and use that. Timestamps must be the original's.
   `get_video_transcript` gives `[m:ss] phrase` lines.
2. **Read the whole transcript**, every source, not a skim. List candidate exchanges (question → answer → rebuttal →
   follow-up → reaction) with source ranges and what each proves. Check the context either side so no cut changes
   the meaning.
3. **See the people.** Match the names to faces with `get_video_frames` at the candidate times. Check every reaction
   or gesture the narration will mention (a laugh, a walkout, a point at someone) and every off-camera voice.
   Unconfirmed = not written.
4. **Pick and order** (SOP §4–5, §10, §12): two intro clips (the strongest moments from anywhere, **30 s or less
   together**, not giving away the ending), then Act 1 (the conflict and what the speaker claims), Act 2 (each
   section a new development), Act 3 (the decisive exchange, held back), Act 4 (the takeaway).
   **Length**: about 18–20 minutes unless asked otherwise: roughly 14 min of clips plus **850–1,050 narration words**.
   The narrator (Clive) reads about **163 words a minute**.
5. **Time and quote the clips** from the transcript lines: quote from them and cut on line starts. The edit snaps
   every edge to a pause again, so ±1 s is fine. Clips that touch share one cut point.
6. **No fact-check pass** (above). Only look something up if the user asks.
7. **Write.** Keep a working copy for yourself in the SOP §13 shape (dialogue, positions, why each clip) and build the
   delivery format from it. Estimate the runtime: clip seconds + narration words / 163 × 60; footage share = clip
   time / total (SOP §10: about 55–70 %). Then run the SOP §14 checklist minus FACTUAL INTEGRITY, plus: does every
   section end on a pull into the next clip? Is every sentence about a person something the footage or frames show?
   Fix and recount.
8. **Deliver**: paste the delivery format as it is, plus two or three lines at most: the runtime, anything the user
   must decide (such as a slur on the audio). If a video project is open, also save the script in its plan
   (`studio_plan`). When it later goes to the edit, the `N) TITLE` line is the title, not narration: drop it.

## Not in the app yet
- **Word-level transcription of exact clip ranges** (to quote precisely from auto-captions): quote from the caption
  lines and let the edit snap the edges.
- **A Word / Google Docs export**: the script is delivered in the chat (and the project plan).
