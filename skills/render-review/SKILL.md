---
name: render-review
description: How to check every shot before a render, run the render, and review the rendered file afterwards without wasting effort, on any channel. Use whenever a timeline is ready for its first render or a re-render, a final or preview render is about to start or has just finished and must be checked, or the user asks whether the video is done; the video is unchanged, only where the looking happens moves.
---

# Render and review: spend effort on decisions, not on looking twice

A render costs nothing to think about; looking at pictures does. Every image read in the main chat is carried
through every later turn, and the review comes at the end of a session, when the chat is largest. In one
workspace, over 26 rendering sessions: turns after a render started carried ~530–590k tokens of context (editing
turns ~380k); 511 turns were only "is it done yet?" checks (~303M tokens); 3,520 frame images were read in the main
chat; 264 render launches, about 10 per film.

Nothing here changes the video: the checks, the render and the review standard stay the same. Only where the
looking happens moves.

Docs (read with studio_skill, doc): `shot-review.md` (the brief for the reviewer who checks every shot before the
render) and `render-reviewer.md` (the brief for the reviewer of the rendered file).

## The protocol
1. **The editor's checks first, in the main chat, unchanged.** Every fail and warning from `studio_read` /
   `studio_edit` fixed or knowingly accepted (written in `notes.md`). One render at a time. A render that fails
   review costs a second render, so the cheapest render is the one that happens once.
2. **Shot review BEFORE the render: every shot looked at once, fixed in one batch.** Films went to version 5–9
   because the pictures were first looked at after a render, a few defects per round. Look at 1–3 frames of every
   shot as the render will show them (start, middle, end), judge each one, and fix everything in one batch.
   - Hand it to ONE sub-agent (the Agent / Task tool, same model, never a smaller one), with the whole of
     `shot-review.md` plus the job card below. It returns the FIX list; the main chat never reads the sheets.
   - Fix EVERY FIX in one batch, then send the same card again with only the changed shots and the open FIXes
     (a verdict belongs to a shot's current content: its picture, its card, the words under it). The second pass
     is short.
   - A FIX is P0, P1 or P2. P0 and P1 block the render; a P2 is a note and does not.
   - Long films (over ~20 sheets of frames): TWO reviewers in ONE message so they run in parallel, each with the
     brief, the card and `PART k of 2` (half the shots each). Merge their lists.
   - Repeat until no P0 or P1 is open.
3. **Render**: `studio_render`. It answers with the file and its loudness and dead-air checks. Don't poll or keep
   looking while it runs.
4. **Review the rendered file with ONE sub-agent**: the whole of `render-reviewer.md` plus the job card. It looks
   at every sheet and returns a short report. A sub-agent starts from a small context, so its image reads cost a
   fraction of the same work in the main chat.
5. **Act on the report.** It lists every defect with time, shot and what is wrong. To confirm one, look at that
   single moment (`studio_look` with `source: "export"` at that second): one frame, never the whole set.
6. **Fix, then repeat 3–5.** Each round costs the main chat one sub-agent call and one short report. After the
   first render, fold the render review's findings (and any second opinion the channel's skill asks for) into one
   batch, re-check the changed shots, and make render 2 the delivery.

## Getting frames to a sub-agent
A sub-agent sees only text. Give it full file paths, never "the images above".
- If the sub-agent has the Video Studio tools, it draws the frames itself (`studio_look` on the draft for the shot
  review, `studio_review` inspect and `studio_look` with `source: "export"` for the render review) and records the
  verdicts with `studio_review` record.
- If it doesn't, the main chat draws the frames in batches (`studio_look` at each shot's start, middle and end;
  they are saved in `<project>/.studio/snapshots/`) and passes the folder and the shot list. That costs the main
  chat the images once; it still saves the second and third look.
- Always give it the shot list as text: `studio_read` with `narration: true` (one line per clip: time, what it is,
  the words under it).

## Shot-review card (fill every line; the reviewer has none of this chat)
```
PROJECT        : <project name and folder>
FRAMES         : <folder of the drawn frames, or "draw them yourself with studio_look">
SHOT LIST      : <the studio_read narration:true text, pasted>
RULES TO JUDGE : <the channel's rules (studio_channel read, pasted) and the style skill's key rules>
WATCH LIST     : <this film's known risks and the user's corrections so far; "none" only if truly none>
ACCEPTED       : <shots the user accepted despite a FIX, with their words; "none">
PART           : <"PART k of 2" for a split review; otherwise "all">
```

## Render-review card
```
OUTPUT         : <full path of the rendered mp4 (out/video.mp4)>
SHOT LIST      : <the studio_read narration:true text, pasted>
RULES TO JUDGE : <the channel's rules, pasted>
WATCH LIST     : <this film's known risks and the user's corrections: shots, brands, figures, text, times;
                  "none" only if truly none>
RENDER CHECKS  : <what studio_render reported: length, loudness, dead air>
```

## What never changes
- No film render without a passed shot review. A test clip or a still is not a film; a FIX is never skipped to get
  a render out, and a reviewer never waives one.
- Every sheet and every frame is looked at: the reviewer proves it with `REVIEWED n of N`. A report where n < N
  is not a review; send it back.
- A second opinion or blind critic the channel's skill asks for (for example `channel-style`'s match check and
  second opinion) is a separate stage; this review never replaces it.
- The user's final approval.
- Say exactly what was verified: sampled frames and measured loudness are not full playback or listening.

## Not in the app yet
- Black-frame and frozen-frame detection over the whole rendered file, and a full decode check: rely on
  `studio_render`'s checks, `studio_review` and frames at every cut; say in the delivery note that the film was
  checked on sampled frames.
- Drawing every shot's frames without loading them into the main chat (a sheet tool the sub-agent can run on its
  own), when the sub-agent has no Video Studio tools.
- A record that ties each verdict to the shot's exact content so unchanged shots are skipped automatically: keep
  the verdict list in `notes.md` and send back only changed shots.
