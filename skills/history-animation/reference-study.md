# Reference study: write `plan/PLAYBOOK.md`

playbook.md is the template: its method, structure and rules came from studying five OverSimplified-style
references for a film on the Ottoman Empire. Redo that study on THIS project's references, for THIS script's
beats. Keep the rules that hold; update the numbers and examples. Budget about 1-2 hours and a moderate token
spend: sample sparsely, and pull dense or detailed frames only for moments you will compare against later.

## 1. Inventory the beats the script needs
Tag each sentence of the script with a beat type (playbook.md part B): death; succession or new ruler; battle;
siege; treaty, alliance or betrayal; reform or system; economy; revolt; time skip; territory change;
foreign-power intro; religion; tragedy; list; number; chapter open or close. Count each type. That decides which
reference excerpts to study.

## 2. Measure pacing per reference
- `studio_match_style` with each reference link measures its cut rhythm (typical, short and long shots, cuts per
  minute), grade, text and loudness. It saves the LAST one measured as the project's reference: measure the
  top-ranked reference last.
- For a shot-length table you need its cut times: `download_video` (Algrow, ToolSearch) the reference, bring it
  into the project (`studio_add_media`; remove the clip from the timeline afterwards, the source stays in
  `studio_media`), and `studio_analyze_media` lists where it cuts (source seconds). The detector is about ±15 %
  (flash frames add cuts, soft pops are missed). Never use reference footage in the film.
- Per reference: shot count; mean, median, p25-p75; % of shots under 2 s and over 8 s; the longest shot and what
  holds it. Write the table (playbook.md A1). Note how pace follows tone: comedy, battle, sombre.

**Rule over the references.** Whatever they measure, our floor is a mean shot of at least 4.5 s per chapter and
no shot under 2 s except at most 2 single-word punches. The references cut faster than a first-time viewer of
OUR video can follow, because our narration is denser.

## 3. Pull excerpts for each needed beat type
For each beat type, find 1-3 examples in the references (the overview stills and transcripts from kickoff).
- `get_video_frames` with `from_seconds`/`to_seconds` over a 30-60 s excerpt and about 2 stills per second of
  the part that matters (fewer for long holds). Use `get_video_transcript` for the words over it.
- For the best 2-3 excerpts write a sentence-to-screen table (playbook.md A5 format): the narrator's phrase with
  its absolute time (mm:ss), then what is on screen.
- Write times as absolute video mm:ss. Name each excerpt `KEY mm:ss beat` so roadmaps can point at it.

## 4. Classify screen time (playbook.md A2)
Tally from the stills at about 0.5 s resolution: map; character scene; gag cutaway; diagram / set piece /
number; title. The Ottoman study pooled about 19 % map, 50 % character, 13 % gag, 16 % diagram, 2 % title.
Our targets: map at most 25 %, characters at least 45 %.

## 5. Motion and look (playbook.md D, C4)
- Pick 3 short segments: a map move, a character acting, a sombre hold. Pull stills every 0.1-0.2 s over 3-4 s
  (`get_video_frames` times) and read how long moves take, how long the ease-out tails run, and how long holds
  stay dead still. Write a strip like playbook.md part D (`#` fast motion, `+` easing tail, `.` dead hold).
- Note the palette per set type, line weight, character build, and how many elements are on screen.

## 6. Write `plan/PLAYBOOK.md`
Follow playbook.md's structure, about 300-500 lines:
- **A. Pacing numbers:** your tables, plus the floor above.
- **B. Beat to staging:** for each beat type the script needs: how the references stage it (with timestamps),
  the ⇒ pattern to borrow, and the concrete beats in OUR script it applies to, with chapter ids.
- **C. Recurring devices:** name tags; 2-3 running devices with where each is planted and paid off; the metaphor
  catalogue; about 8-10 reusable sets with their colour keys; transitions; map grammar; accents.
- **D. Smoothness:** the measured motion patterns, plus quality.md.
- **E. Top rules for this video:** start from playbook.md part E, edit the topic-specific ones, keep every rule
  marked as an override.

## Filters (apply while writing)
Our rules beat anything the references do. When a reference technique breaks them, note it and replace it with
acting, props or staging:
- speech bubbles, gag captions, title cards over groups, "ANNEXED" stamps, typed dialogue: break the text budget;
- 1-second montage shots, flash-forward cold opens of 1-2 s shots: break the 2 s floor. Merge into one held shot
  with events inside it (items pop in and accumulate);
- long single map takes (15-25 s): break the 8 s cap and one idea per map. Intercut with character scenes;
- looping flag ripples, idle sways, 10-frame weapon loops: break no-loops. Use one-shot authored motion and
  smooth noise of at most 1 px;
- a narrator doll beside a painting on a grey card: weak; never copy it;
- comedy music beds: break the one-score rule.

## Done when
`plan/PLAYBOOK.md` exists and every beat type in the script maps to a ⇒ pattern with a reference timestamp to
compare against. `notes.md` updated. Next: roadmap.md.
