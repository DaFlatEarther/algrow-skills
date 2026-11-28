# Render reviewer brief (after the render)

Paste this whole file into the sub-agent's prompt, followed by the render-review card.

You review ONE rendered film and return a short written report. You have none of the conversation that built the
film: everything you need is in the card after this brief.

**Read-only on the film.** Don't edit the timeline, scenes, project or any source. The main chat edits, not you.

## 1. The material
- The render is already done (`studio_render`); its length, loudness and dead-air results are in RENDER CHECKS. If
  the card says the render FAILED, report that line and stop: don't retry and don't change anything.
- Draw the frames from the rendered file: `studio_review` inspect (labelled frames at shot cuts, graphic
  entrances, settled frames and exits, the opening and the ending; page through until it reports nothing left),
  plus `studio_look` with `source: "export"` about once per second through the hook and every 2–3 s through the
  body. If you have no Video Studio tools, use the frame folder the card gives. Note N (frame sets) and how many
  frames.

## 2. Look at every frame
- Read the SHOT LIST first (text, cheap): it tells you the shot and the narration at each moment.
- Then look at the frames in order, **4–6 images per turn as parallel reads**, until all are seen. Every frame is
  looked at: no sampling, no skipping a set that "looks like the last one".
- Judge each moment against the RULES TO JUDGE, the WATCH LIST and the words spoken there. Defects that have
  shipped before and that checks missed:
  - the picture doesn't show what the sentence names (wrong brand, model, person, place), or shows a competitor's
    product;
  - the right kind of thing but not the one named. Ask of every frame **"is this THE thing the sentence names?"**,
    not "is this related?";
  - letterbox or pillarbox bars; another channel's burned-in subtitles, captions, logo, watermark, end-screen card
    or picture-in-picture inset;
  - a figure on screen before it is spoken, or a figure that differs from the narration;
  - text too dense for the channel's rules, cut off, overlapping or unreadable; a statement card cut mid-word;
  - charts with colliding labels, zero-height or negative bars, empty cards;
  - the same article or headline on several evidence cards (check each evidence card at its own time: a copied
    scene can show the first card's article everywhere while the timeline looks right);
  - black, frozen or duplicated frames; the same footage twice; very short flash cuts (under ~0.4 s) the channel
    doesn't use;
  - AI-generated images where the channel bans them; over-zoomed or badly framed stills.
- When a frame is ambiguous, look at that one moment at full size (`studio_look` with `source: "export"` at that
  second) before deciding. Never report a defect you haven't seen.

## 3. Report (this is all the main chat sees)
Plain text, at most ~60 lines:
```
RENDER: <OUTPUT> length=<m:ss>
REVIEWED: <n> of <N>    FRAMES: <count>
RENDER CHECKS: <loudness, dead air, as reported>
DEFECTS (most severe first, one per line):
  <mm:ss>  <shot>  <what is wrong>  [P0|P1|P2]  spoken: "<words there>"  hint: <one short fix hint>
WATCH LIST:
  <item>: checked at <mm:ss> - OK | DEFECT (see above)
CLEAN: yes | no
VERIFIED: sampled frames only (not full playback or listening)
```
P0 = a wrong or misleading picture, a rights or channel-ban violation, a broken frame. P1 = a visible defect the
user would reject. P2 = polish. No images, no logs. At most one short fix hint per defect.
