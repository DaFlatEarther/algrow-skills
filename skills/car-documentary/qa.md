# Checking a car documentary

Run these before every render (they replace an automatic gate suite that doesn't exist in the app: you run them by
reading the timeline with `studio_read`, `narration: true`, and looking with `studio_look`), then `render-review`.
**A WARN is a finding, not a pass.** Accuracy, rights, rejected treatments, sync and technical problems block the
render; composition shares and streaks are reported and argued with evidence, never silently accepted.

## 1. Before the render
- **Specific narration, generic picture = 0** and **unjustified entity = 0** (`visual-editing`, `visual-sourcing`):
  every named car, model, generation, company, person and place is in its picture; nothing recognisable is on screen
  without a reason in the line or its section.
- **Rejected treatments = 0** (style.md, "Built and rejected").
- **Rights**: every placed asset has a provenance line in `notes.md`; nothing uninspected is placed.
- **Nothing from another project** in the timeline (except shared music, fonts, logos, textures).
- **Framing = 0 problems**: no over-zoomed still, bad crop, cut-off subject, lost context or needless push-in
  (style.md, "Stills").
- **Monotony**: no 3 of 5 shots from one family, source or look without a reason; no 4+ stills in a row when a clip
  existed; no source over 40% of a 12-shot window; no run of text cards; no statement card on black.
- **Screen time per section** (opening, early body, middle, late, ending; and the body without the hook): footage
  under 35% while photo + text over 55%, or text over 25%, fails the section. Full-screen text ≤10% of the body.
- **Style bands** (style.md): shot lengths by kind, the dense-to-footage hold ratio, moving share and travel,
  transitions by boundary, text size, place and hold, the designed 10-second hook, never more than 2 designed frames
  in a row after it.
- **Timing**: no text before its spoken words (≤0.25 s lead), none after its idea, no text whose words are never
  spoken, enough reading time; every shot's subject word is spoken inside that shot (a misaligned shot is fixed by
  MOVING it, never by relabelling it).
- **Micro-cuts = 0**: no placed clip contains a cut from its source (`studio_analyze_media`), no unintended shot under
  ~0.4 s.
- **Premium budget** in the first minute: ≤1 cut-out, ≤1 logo cluster, ≤1 article, ≤2 graphs.
- Every non-footage shot has its reason in the plan; every `NO_ACCURATE_VIDEO_FOUND` lists what was searched.

## 2. The ten questions for every shot
Which exact phrase does it support? What exactly is on screen? Is it the actual subject, action, event or component?
What new information does it add? Did I look at the pixels? Was it chosen for convenience? Is there a more specific
picture? Did the viewer just see something similar? Was it used in the last two films? Does it follow the house
style? Is it at the right moment in the narration? Weak answers → search again.

## 3. After the render
Review the rendered file (`render-review`): frames at every cut and graphic, about one per second through the hook,
and every flagged shot at its real time, large enough to read. Confirm: the picture supports the exact phrase spoken
under it; the subject, action and entity are the real ones; each shot adds new information; no repeated angle within
5 shots; text lands on its words and reads; transitions don't break alignment; each evidence card shows its own
article. Only then VERIFIED. Say what was checked: sampled frames are not full playback.

## Lessons from films that failed (each is a check above)
- **The 81% text ending.** An 18-minute cut was 35% footage / 41% photos / 23% full-screen text overall, and the last
  four minutes were 81% text: 45 of the last 52 beats were the same statement card, while every one of those beats had
  dozens of candidate clips. A reuse rule existed on paper and was never applied, so the library ran out in timeline
  order. Measure screen time PER SECTION, not only overall.
- **The 69% statement-card film.** A no-footage film rendered with every check reported as passing: statement cards
  69.4% of the time, moving footage 5.4%, 292 s without moving footage, 21 statement cards in a row, 9 of 9 article
  cards with no subject. Causes: limits on text were softened to warnings together with the share targets; beats were
  called exhausted while hundreds of candidate pairings had never been looked at; the statement card was an
  unlimited fallback that approved itself. Lesson: softening a quota keeps its counterweight; unchecked is not
  exhausted; a fallback with one output becomes the film.
- **The wrong article everywhere.** Every check passed and the render showed one headline on all ten evidence cards
  (a copied scene always showed the first article), plus cards cut mid-word from a character slice of a sentence.
  Check every evidence card at its own time in the render; card text comes from the script sentence on word
  boundaries.
- **Black-background text.** 45 statement cards rendered as yellow type on black because the card ignored its
  background, and their line was the plan's internal reasoning ("FOOTAGE OF THIS SCORES 5/5…"). A statement card always
  has a contextual bed and the viewer's takeaway as its line.
- **Graphics too fast.** 6 of 12 graphics were on screen for less time than their content needed (a share-price chart
  had 3.2 s and needed ~6.5 s). Reading time is not speaking time.
- **Too many graphics up front.** The first 30 s were 89% graphics with six full-screen graphics in a row: a slideshow,
  not a documentary. The edit breathes between reality and explanation.
- **Cropped subjects.** Captions stripped by cropping made 2.28:1 clips that were then cropped ~30% off each side to
  fill 16:9; display caps overflowed the frame. Fit wide clips to width on a blurred bed; size caps at ~0.70 em per
  letter inside 86% of the width.
- **Old research on a new film.** Research made for one film was applied to another by beat number. Research and
  picks belong to one project.
- **Requirement mistakes**: a date ("June") demanded from a photograph; "not a Chinese company" demanding China; "builds"
  demanding a factory on a product line; "the Polestar 3" recorded as just "Polestar"; a trim name read as a year. Fix
  the requirement in the plan, not the check.
- **The workflow changed under a running film.** Lesson: don't change the rules mid-production; finish the film on the
  rules it started with and note what should change next time.

When a new failure is found: name it, find the rule that produced it, sweep the whole timeline for the same pattern,
fix every instance, add the check here (or to the channel's rules with the user's OK), render and check again.
