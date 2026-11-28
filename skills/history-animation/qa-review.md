# QA review: the perfection loop

Run it inside every round of a chapter build (at least 2 rounds), after the final render, and whenever something
looks wrong. One pass per round: don't re-check a render that hasn't changed. Results go in `plan/chNN-QA.md`.

## 0. Render
- `studio_render` renders the whole timeline (there is no single-chapter render). If its checks refuse because
  later chapters are still empty, put one plain parchment placeholder scene over the unbuilt stretch (labelled
  "placeholder") and remove it when that chapter is built.
- Then `studio_review` `inspect` on the chapter's range: labelled frames at every cut and at each graphic's
  entrance, settled frame and exit. Assess each one honestly (`record`), page until all are assessed.
- Between renders, `studio_look` (preview, up to 4 moments per call) is the cheap way to look at a shot.

## 1. Motion checks (by eye; the app has no automatic motion checker)
- **Code first:** search the chapter's scene files for `sin(`, `repeat`, `yoyo`, `Math.random`, `% ` on a time
  value, and `ease: "none"` on position, scale or rotation. Each hit is a fix unless it is an opacity fade of
  0.13 s or less.
- **Loops:** in every hold longer than 2 s, look at two moments 1 s apart: they must be the same picture (or
  differ by at most the 1 px of ambient noise). Anything that is visibly back where it was is a loop.
- **Dead starts and stops:** around the end of each main move, look at 3 moments 0.03-0.07 s apart: the steps must
  shrink (deceleration). Equal steps then a sudden stop is a dead stop. Same at the start of a move.
- **Pops:** an element that is absent on one moment and fully there 0.03 s later, outside a cut or a deliberate
  drawing swap.
- **First frames:** the very first moment of every shot: every texture and drawing present.
- Typical bugs: a picture missing on a shot's first frame; an element appearing for a single frame; a clip
  flickering from duplicate SVG ids or a `url(#id)` clip in the badge or a tag.

## 2. Watch as a first-time viewer
Look at the chapter in order next to `plan/chNN-script.txt`: `studio_look` at about 2 moments per second of each
shot (4 per second for fast action and for checking holds), or the render's frames from `studio_review`. For
each shot ask:
- Would a first-time viewer get it in one glance?
- Is new info held at least 1.5 s?
- Is there one focal motion at a time?
- Is anything rushed, cluttered or stiff?
- Is there any text outside the budget?
- Does any map colour an unnamed polity, or have a label under 54 px?

## 3. Key poses and 1:1 detail
One look per shot at its key pose (`studio_look` with `source: "export"` on the render, at full size), looking
closely at faces, hands, tags and labels. Check: brows fused correctly, eyes and pupils aligned; outlines closed, no fill/outline gaps;
consistent stroke weight; z-order right; nothing clipped at the frame edge; nothing in the badge box
(x 1534-1882, y 903-1006); label kerning; one shadow direction.

## 4. Side by side with the references
For each shot type, use the roadmap's "Reference compares" (PLAYBOOK timestamps): `get_video_frames` with `times`
at 3-4 moments of the reference excerpt, and `studio_look` at the matching moments of ours. Look at each pair and
compare: staging clarity; acting appeal; composition (rule of thirds, empty space, 3-7 elements); line and colour
polish; the motion pattern (the reference's motion strip in the PLAYBOOK vs ours).

For the colour and loudness numbers, `studio_match_check` on the render compares it with the matched reference
(the top-ranked one): grade, saturation, contrast, warmth and loudness should come close. Its rhythm lines will
say we cut slower: that is by design (the 4.5 s floor), not a fix.

## 5. Sync and pacing
- **Word sync.** List every accent and sound effect with its word, the word's start (`studio_find_words`) and the
  time it shows or peaks. The difference must be 0 to +33 ms, never before the word.
- **Pacing table.** From `studio_read` (the shots track): mean shot length (4.5 s+); shots under 2 s (at most 2,
  single-word punches only); map share (at most 40 %); the text elements (all in the budget).
- **Seams.** The previous chapter's last frame against this chapter's first (and this one's last against the
  next one's first): badge year, continuity, or a deliberate hard cut.

## 6. Grade table → `plan/chNN-QA.md`
```
| Shot | Time (s) | Clarity | Acting | Composition | Detail | Pacing | Ref compared | Notes / fix |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.0–4.4 | 9 | 8 | 9 | 8 | 9 | CHINA 11:45 | — |
| 2 | 4.4–9.0 | 7 | 8 | 8 | 7 | 8 | ROME 14:29 | tag overlaps beard; hold 0.6 s too short |
```
- Grade honestly against the reference frame, not against our previous version.
- Any score under 8 means fix and look again. Also fix: any confusion, rush, clutter or stiffness from step 2; any
  text-budget break; any map colouring an unnamed polity; any accent off its word.
- At the bottom: the chapter numbers (mean shot, short shots, map share), the motion findings, the round number.

The loop ends when every shot scores 8+ on every axis and the chapter checks pass: mean 4.5 s+; at most 2 shots
under 2 s; map at most 40 %; text budget met; it opens on a set plus the badge; it closes on a reaction or a
carry-over object; the seams match.

## 7. One critic pass (optional, at most one per chapter)
A fresh sub-agent (Agent / Task tool) that has never seen the project, given ONLY: the chapter's roadmap text, the
rules from SKILL.md "Hard rules" pasted as text, and full paths to the stills (`studio_look` saves them in
`<project>/.studio/snapshots/`; it opens them itself with Read), plus the reference stills' timestamps. It answers:
VERDICT (SHIP or FIX), the shots it would grade under 8 with the axis and why, and a numbered fix list quoting
times. Fix what it finds or answer it with evidence; never argue just to reach SHIP.

## Final-render checks (from final-render.md)
On the final render: the motion checks of step 1 at every chapter seam and at 5 random 10 s stretches; loudness
from `studio_render`; a look at every seam.
