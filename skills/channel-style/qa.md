# Checking the video

Three passes, in this order: the self check, the match check, the second opinion. Then the final render.

## 1. Self check (after the edit, before any render)
- The editor's checks: read every fail and warning (`studio_review` lists them). Fix each one, or knowingly
  accept it and write why in `notes.md`.
- `studio_look` at the hook (1, 2, 3, 5, 7, 9, 12, 15, 18, 22, 26, 30 s) and every 30–60 s through the body.
  Look for:
  - text in the picture that isn't ours: a watermark or channel logo in a corner, burned-in subtitles at the
    bottom centre. Crop it out (style box / objectPosition) or swap the shot. This is a fail, not a warning;
  - black or frozen frames (a clip that ran out), the same shot twice, low-resolution stills;
  - text cut off, overlapping the captions or a face, a card on a frozen background;
  - a picture that doesn't match the words spoken over it.
- Pace: shots under 0.4 s or far longer than the master's longest; the hook slower than the master's hook;
  stills share far from the master's.
- Length within about 15% of the target.

## 2. Match check (never skip; up to 2 rounds)
`studio_render`, then `studio_match_check`. It measures our render exactly like the master and returns what is
off, plus the reference's contact sheet over ours.

Pass marks it uses (same as the editor's style replication):
- rhythm: typical shot within 10%, short and long shots within 15%, the hook's typical shot within 15%, cuts per
  minute within 10%, the mix of shot lengths within 0.15, loudness within 1 LU;
- look: colour per channel within 8 levels of 255, saturation 0.04, contrast 0.05, warmth 0.025, picture shape
  3%, text cards per minute within 1.5 (or 35%), text size within 3% of the picture height, its place within
  12%, music bed within 3 dB, cuts on the beat within 15% (only when the master cuts on its beat).

How to move a look number when the picture is graphics you made (a grade only helps footage):
- contrast too low: true black (#000) backgrounds instead of dark grey, brighter text and highlights, harder
  shadows; too high: soften blacks, fewer pure-white areas;
- saturation too low: stronger accent colours (the master's palette from studio_match_style), colour pictures
  and logos instead of grey screens; too high: mute the accents;
- warmth: shift the accent colours and backgrounds warmer (orange, cream) or cooler (blue, teal);
- text place / size: move and size the cards toward the measured place, unless the trap about screenshot text
  in the guide applies.

Numbers miss things. Look at the image and answer each line MATCH or FIX, then write "What I did wrong"
(numbered: what, the evidence, the fix) in `notes.md`:
- Pictures: the same kind of source, the same share of stills?
- Graphics: same place, size, colours, the same way in? Sizes measured, not guessed?
- Maps and charts move?
- Text lines in time with the voice, the key word bigger, a flash or dip into them when the master does that?
- Tags and labels only where the master uses them, and true for the picture?
- Transitions the master's?
- Sound: effects only if the master has them, bed level, silences?
- Colour, grade, vignette, safe margins?
- The hook's beats and timing?
- Anything in ours the master never does? Remove it.

Also: the share of near-still time within about 0.10 of the master's, and the master's flashes and dips copied.
Fix, render, check again. What can't be fixed goes in the note with the reason.

## 3. Second opinion (up to 3 rounds; after the match check)
A reviewer that has never seen the project: start a sub-agent (the Agent / Task tool) with ONLY this prompt,
the channel rules (`studio_channel` read, pasted as text) and the paths of the match check's images, which it
opens itself with Read (a sub-agent gets text only, so give it full paths, never "the images above"):
- `<project>/out/match/side-by-side.jpg`: the reference's frames over ours, across the whole video;
- `<project>/out/match/sheet.jpg`: ours alone, bigger;
- optionally a few close-ups from `studio_look` (saved in `<project>/.studio/snapshots/`).
It must not see the conversation. Start it after the match check (so the images are of the current render).

Prompt (fill in the channel and the brief; end it with "Read these images first:" and the paths):
> You are a senior video editor who signs off videos before they go to a client. The client can't give feedback,
> so anything you miss ships. This video should look like it was edited by the channel described in the style
> rules. Judge only from the frames; don't invent problems you can't see. The editor can change: shots and
> their order, crops and moves, transitions, colour, text and captions, music level. It cannot re-shoot, hand
> animate, make 3D or add a presenter.
> Check: 1. Does it look like the channel at a glance? 2. Is the hook as fast and dense? 3. Broken things:
> cut-off or overlapping text, captions over faces or titles, black or frozen frames, watermarks, wrong or
> off-topic pictures, the same clip twice, low-resolution stills, pictures that don't match the words.
> 4. Anything embarrassing.
> Answer exactly:
> VERDICT: SHIP or FIX
> STYLE MATCH: n/10
> BIG PROBLEMS (the client would reject): [time] what - why - FIX: the exact change
> SMALL PROBLEMS
> FIX PROMPT: numbered, concrete instructions quoting times, no vague advice ("add 2 cuts between 0:04 and 0:09")

Then: fix every BIG problem, or answer it with evidence (the reviewer sees frames only, so it may say an ending
or a call to action is "missing": check the script first, and check its advice against the master). Fix the
cheap SMALL ones. Stop at VERDICT: SHIP with no BIG problems, or after 3 rounds; anything BIG left goes at the
top of the delivery note. Never argue with the reviewer to reach SHIP; argue only with evidence.

## 4. Final render and delivery
- `studio_render`; `studio_look` with `source: "export"` at 6 moments (start, hook, middle, two body moments,
  the end): no black, frozen or broken frames; the length and shape are right; loudness is the reference's
  (the render levels it).
- A new version never overwrites a delivered one the user has: keep the old render and say which is new.
- The delivery note (`notes.md` in the project): imperfections at the top; copied vs approximated and why;
  credits (music, pictures with licence and author, fact sources); 3 title ideas; anything at risk of a
  copyright claim; the match summary (fixed / still different).
