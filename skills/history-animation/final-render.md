# Final render (and the optional proof pack)

## Preconditions (all true, or don't start)
- Every chapter is built; no placeholder scene is left on the timeline.
- Every `plan/chNN-QA.md` has all axes at 8+.
- The music covers the first frame to the last; every sound-effect file is in the project.
- `studio_read` shows no failing checks.

## Render
`studio_render` (it checks the structure and measures loudness and dead air). A long film takes a while: tell the
user roughly how long and keep doing useful work meanwhile (the proof pack if asked, the final summary). If it
fails: read the error, fix the cause in that chapter, render again. If it fails twice the same way for no reason
you can find, tell the user it's an app problem.

A new version never overwrites one the user already has: keep the old render and say which is new.

## Verify
1. **Length and shape:** the length is the voice plus its tail; 1920x1080; sound present.
2. **Loudness:** about -14 LUFS integrated (±0.5), true peak at most -1.5 dBTP where measured.
3. **Pictures:** `studio_review` `inspect` across the whole film; every flagged moment is a cut, an impact or an
   intended move. The motion checks of qa-review.md step 1 at 5 random 10 s stretches.
4. **Seams:** `studio_look` with `source: "export"` at the last moment of each chapter and the first of the next:
   badge continuity, no black or broken frames.
5. **The tail:** the music is still audible (decaying) in the final second, with no silence gap before the end.

## Finish
1. Delete unused scene files and placeholder media from the project.
2. Write the final summary at the top of `notes.md`: what was made and its length; loudness; the QA summary;
   known weaknesses (honest, at the top); credits (music and sound effects with their licence; fact sources); 3
   title ideas.
3. Tell the user where the film is, how long it is, and 2-3 things worth watching for. Offer `studio_show`.

## Proof pack (optional; only when the user asks, for example for a platform originality review)
**The honesty rule (absolute).** The pack documents what really happened, nothing else.
- **Disclose.** The animation, characters, maps and sound mix were written as code (HTML/SVG scenes in the
  Algrow desktop app's Video Studio) by an AI assistant, directed by the user. Say so plainly in the pack's
  README.
- **State only what you can verify** from the project: who wrote the script and recorded the voice (ask; if
  unknown, "supplied by the user"); where the music and sound effects came from (their licences); whether any
  generative image or video model was used (for code-drawn art, none: say so only if it is true for this build).
- **Never fabricate:** "work-in-progress" sketches, hand-drawn drafts or storyboards that didn't exist;
  timestamps or file dates (backdating); fake project files from other software; invented team members or hours;
  claims of hand animation. If asked for any of these, refuse that part, explain why, and offer the honest
  alternative.
- Everything in the pack must be reproducible from the project.

Contents (a `proof/` folder in the project):
1. **README.md:** what the film is; how it was made (the stages of this skill, the AI-assistance disclosure, the
   human contributions); the dates from `notes.md`; the asset licences.
2. **Cast sheet:** one scene showing every character used, neutral plus 2-3 expressions, captured with
   `studio_look` (place it briefly at the end of the timeline, look, then remove it).
3. **Vector sources:** the characters' SVG masters from `plan/cast/` (the drawing is code).
4. **Layer breakdowns:** for 3-5 representative shots, the same frame with the layers built up (background, set,
   characters, props, badge and labels): give the shot's scene a `layers` var that draws only the first N
   layers, look at each step (hide the badge track with `studio_edit` `meta` `trackInfo`), then restore.
5. **Planning record:** copies of `plan/PLAYBOOK.md`, `plan/OUTLINE.md`, 2-3 roadmaps and 2-3 QA grade tables.
   Reference frames appear only as small comparison crops, credited to their channel.
6. **Code excerpt:** one short annotated character scene, showing that the drawing is code.

List the folder in `notes.md` and give the user one line on what the pack does and doesn't claim.
