# Kickoff and voice-over prep

Goal: in under an hour, know what you have, have exact word timings, set the chapters, glance at the references
and write the plan. Then go straight on to the reference study. Don't wait for approval.

## 1. Resume check
If the project already has `notes.md`, read it and continue at the stage it names. Skip the rest of this doc.

## 2. The inputs
- **Voice-over** (their file): attach it with `studio_new` (voiceover) or add it, then `studio_transcribe_voice`
  for word timings. One file for the whole video; long silences are fine.
- **Script** (text): it is the narration exactly as read. With their voice-over, use it to fix the transcript's
  names and numbers (transcription writes numbers as digits and mangles names: fix them from the script and your
  history knowledge). Without a voice-over, voice it with `studio_voice` (ask before spending credits on a long
  script; pick a calm, warm, slightly wry narrator with `studio_voices`). Never clone a real person's voice.
- **Topic only**: research and write the script. Every date, name, number and quote has one solid source (keep
  them for the delivery note); disputed numbers are said as a range. Write for the ear; a dense, conversational,
  lightly ironic narration in the OverSimplified register. About 150 words per minute.
- **References**: 2-5 YouTube links in the style to match or beat. None given: use OverSimplified-style long
  history videos (character-driven, varied staging teaches the most). Check each with `get_youtube_video_data`
  (title, length, channel).
- **Chapters** (optional): lines of "first words of the chapter | Chapter title". Otherwise you pick them (step 5).
- **Wishes**: title, emphasis, tone, a proof pack. They beat the defaults unless they break the honesty rule.

## 3. Check the word timings (every accent keys off them)
- Spot-check 10 words spread across the voice: `studio_find_words` gives their times; `studio_analyze_media` on
  the voice file shows where it goes silent. Each word start must sit on the rise of the voice, within about
  ±33 ms. Plain transcription often runs 0.1-0.2 s early: if it does, note the offset in `notes.md` and add it to
  every accent (or anchor with `w:<index>+0.1`-style offsets).
- **Pauses**: list the silences from `studio_analyze_media`. The original production capped them before any
  animation: mid-sentence 0.25 s, comma 0.35 s, sentence end 0.55 s, topic break 0.85 s (removing only true
  silence, with 8 ms crossfades). Long pauses make the pacing drag. A generated voice is already tight. For the
  user's own voice with many longer pauses, tell them in one line and offer: trim them in their audio editor, or
  go on as is (log the choice).
- If the voice-over ever changes after chapters are built, redo this step and re-check every chapter's sync.

## 4. Glance at the references (cheap, low detail)
For each reference, give it a short KEY (ROME, NAP, ...):
- `get_video_frames` with about 40 stills spread over the whole video: the staging vocabulary at a glance
  (character scenes, maps, gags, diagrams, number shots; how deaths, battles and treaties are staged; colour, line
  and set design).
- `get_video_transcript`: to find where each kind of beat is.
- Pick 4-8 excerpts of 30-60 s that cover the beat types your script needs; the reference study samples them
  densely. Don't pull dense or full-size frames yet: they cost tokens and are pulled per shot later for the
  side-by-sides.

## 5. Chapters
- About one chapter per 45-120 s of voice, breaking at topic turns. Each boundary sits at the MIDDLE of a pause of
  at least 0.5 s before a sentence starts; check that the voice is silent for 0.25 s either side of it.
- Write them with `studio_edit` op `chapters` ([{title, start}]). The film's length is the last word's end plus a
  music tail of about 4 s.
- Write a per-chapter script into `plan/chNN-script.txt`: one line per sentence with its start time inside the
  chapter (global time minus the chapter start) and its word index range. The roadmaps are written against these.
- Print a table in `notes.md`: chapter, start, end, length, first words, last words. Fix any boundary that cuts a
  word.

## 6. Write `plan/PLAN.md` (at most one page) and `notes.md`
`PLAN.md`:
- topic, voice length, chapter count;
- the references and their rank (which are the models, which are weak);
- the beat types the script needs (playbook.md part B);
- the cast to draw (every named person on screen);
- the sets to build;
- running devices (2-3 callbacks);
- the tone and music direction, with the OPENING cue still to choose on purpose;
- risks (a beat type no reference covers, a period with tricky map borders, missing music files).

`notes.md`: the stage list with checkboxes, the chapter table, and the headings "Decisions", "Blocked",
"Open issues". If something is impossible (no music file yet), write it under "Blocked" and carry on with
everything that doesn't depend on it.

## 7. State the plan and go
Tell the user the plan in 5-8 plain lines (length, chapters, references, the time it will take), then start the
reference study.
