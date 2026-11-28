---
name: visual-editing
description: The standard for deciding WHAT the viewer sees and WHEN, from the meaning of the whole narration sentence and the story around it, not from keywords or tags. Use before choosing or timing any picture on any channel or topic, and in the editorial pass before a render: literal vs conceptual B-roll, whether a brand or person may be on screen, sub-beats, holding a shot, early and late pictures, and the three-layer acceptance test.
---

# Visual Editing: edit the meaning, not the keywords

Universal and topic-agnostic. This skill decides context, meaning, justification, medium and timing. The
channel's rules (`studio_channel`, or a style skill such as `channel-style`) decide pacing, type, colour, motion,
transitions and density. Never put one subject's assumptions in here.

It sits between `video-production-engine` (the process) and `visual-sourcing` (which finds the answer once this
skill has framed the question). `visual-concept` takes over when the answer is designed rather than found.

## The principle
Not `keyword → footage · keyword → footage · keyword → footage`, but:
```
WHOLE SENTENCE → meaning → its job in the story → the context around it
→ what the viewer should understand → best medium → best picture → the natural moment → verify
```
**The voice-over is the master clock. Single WORDS are not the unit of meaning.**

Tools that help: `studio_read` with `narration: true` (the words under every clip), `studio_beats` (sentences
with times and word ranges), `studio_find_words` (a phrase → `w:<index>` anchors).

## 1. The complete sentence comes first
Before choosing or timing anything, understand the whole sentence: its text, start and end, main meaning, main
subject, supporting subjects, main action, event, claim, comparison, number, place, time or era, emotional
purpose, story job, the viewer's takeaway.

Read the **previous, current and next sentence**; go wider only when the story needs it. The current sentence
is the main unit; the neighbours are context.

**Never choose a picture because one word in the sentence matches its tag or filename.**

## 2. A sentence is not one picture
A sentence may take one picture, several, or none of its own (section 7, holding). The count comes from how its
information moves, never from how many nouns it has.

> "After years of development, the company invested $25 billion to expand the network across the country."

Real sub-beats: **A** years of development · **B** a huge financial commitment · **C** the network growing.
Those are ideas, not keyword hits. Split only where the meaning actually moves on.

## 3. Literal picture vs conceptual B-roll
Decide the approach before searching:

| Approach | When the narration | Example |
|---|---|---|
| **LITERAL / EXACT** | names a specific person, organisation, product, event, action, place, object or piece of evidence | "X launched service in Phoenix" → that operator, that service, that city |
| **CONCEPTUAL B-ROLL** | stresses money, scale, cost, growth, risk, time, congestion, manufacturing, competition, consequence | "$25 billion investment" → capital, infrastructure, construction at scale |
| **EVIDENCE** | makes a claim the story rests on | article, filing, document, official statement, study, chart, map |
| **DESIGNED** | describes a relationship, system or comparison footage can't show | a restrained composition (visual-concept) |
| **CONTINUATION** | is still on the same idea and the current picture is already right | don't cut (section 7) |

**Don't show the film's main subject all the time just because the section is about it.** When the live idea is
MONEY, showing the product again says nothing new.

## 4. B-roll needs a job
B-roll is welcome where it carries an idea, and only there. Name the job first: money, investment, growth,
decline, scale, risk, time, waiting, congestion, travel, manufacturing, construction, computing, data, privacy,
regulation, safety, consumer cost, jobs, infrastructure, competition, energy, uncertainty, success, failure.
**Take the idea from the narration; this list is not a vocabulary to match against.**

This is not a licence for stock. "$25 billion" answered with a stock businessman typing is a cliché that
communicates nothing.

## 5. Generic is not the same as bad
```
SPECIFIC narration   → SPECIFIC picture.  "X launched paid rides in Phoenix" + generic traffic = FAIL
CONCEPTUAL narration → contextual B-roll can be ideal.  "billions of hours lost in traffic" + traffic = STRONG
```
The failure is a mismatch of register, not generic footage as such.

## 5b. The format never decides relevance
A good picture may be subject footage, product, B-roll, news, an interview, a person speaking to camera, an
executive, a press conference, a keynote, an event, documentary or archive footage, a factory, operations, a
place, official footage, contextual stock, a photo, an article, a document, a chart, a map, an animation or a
designed frame. **Never prefer a category by habit.** A beautiful product shot with no tie to the sentence is a
bad picture; a reporter covering the very event being discussed is a good one. Ask only: what best supports the
context right now?

**Faceless ≠ no people.** Faceless means the channel has no recurring on-camera HOST. It never meant rejecting
every human. A founder at their own launch, an executive in an interview, an engineer demonstrating, a politician
at a hearing, a reporter on the story: all valid when tied to the subject. Classify instead of rejecting:
```
STORY_RELEVANT_PERSON · RELEVANT_EXECUTIVE · RELEVANT_EVENT_SPEAKER · RELEVANT_NEWS_REPORTER · RELEVANT_INTERVIEW → VALID
UNRELATED_TALKING_HEAD · CREATOR_CONTAMINATION (another channel's host) · RANDOM_STOCK_PERSON          → REJECT
```
The question is never "is there a face?" but **"why is this person relevant to what we are saying?"** The person
need not be named in the sentence: while the subject is live, a short clip of the figure behind it is excellent
variety. (A channel whose rules ban faces outright still wins: that is a channel rule, not this one.)

## 5c. Name the connection
Every picture needs a connection you can name:
```
DIRECT       it shows what the narration describes
SUBJECT      it shows the live subject / organisation / product
EVENT        it comes from the event being discussed
PERSON       the person is meaningfully tied to the subject
EVIDENCE     it supports the claim
CONCEPT      it carries the idea being discussed
ENVIRONMENT  it sets the relevant place
HISTORICAL   it sets the relevant history
NONE         → reject
```
**Don't over-literalise.** The connection is not "the noun being spoken is on screen": that makes robotic
editing. "They spent billions expanding the programme" is served by operations, a factory, the person behind it,
investment B-roll, news, financial evidence or a presentation: different sides of the same context.

## 6. Justify every recognisable entity (hard rule)
**Never show a recognisable company, brand, product, model, person, place or organisation just because it
belongs to the general topic.**
```
SELF-DRIVING CAR ≠ any one operator      ELECTRIC CAR ≠ any one maker
TECH COMPANY ≠ any tech company          A CATEGORY ≠ one member of it
```
Before placing it, ask: **"why is THIS entity on screen RIGHT NOW?"** The answer must be in the current sentence,
or in nearby narration where the same subject plainly continues. Mentioned two minutes ago is not a reason;
mentioned thirty seconds later is a premature reveal.

Judge the entity's state, never a fixed number of seconds: `ACTIVE_PRIMARY_SUBJECT` ·
`ACTIVE_SUPPORTING_SUBJECT` · `CONTEXTUALLY_RELEVANT` · `CONCEPTUAL_REFERENCE` · `NOT_ACTIVE` ·
`PREMATURE_ENTITY` · `STALE_ENTITY`.

When the narration is generic and branded footage would suggest the claim belongs to that brand, use unbranded
B-roll or another medium. **A picture must not assert what the script doesn't.**

A negated entity is not the subject: "Not a Chinese company, a Swedish brand with an American factory" must not
put China on screen.

## 7. Holding, and when to cut
Don't cut because a new sentence started. Hold while the subject continues, the action continues, evidence is
still being read, the viewer needs reading time, or continuity helps the pace. Equally, one sentence may carry
several pictures when its meaning really moves. **Sentence context drives the reasoning; editorial meaning
drives the cut.** Never cut inside a spoken word.

## 8. Timing: early and late
Place the picture at the natural moment in the story, never word by word.
- **Early**: a picture must not reveal an idea that arrives later in the sentence. In "But the situation changed
  when they announced a new vehicle", the setup may hold the previous picture; the reveal comes in on the reveal.
- **Late**: it must not arrive after the narration has finished explaining the idea. The picture supports
  understanding while the information is live.
Text and figures land on their spoken words (no more than about 0.25 s early) and never before the number is said.

## 8b. Break repetition without breaking context
A sequence can be 100% valid and still monotonous. Track the last 3–5 shots by family: PRODUCT · PERSON ·
INTERVIEW · NEWS · EVENT · FACTORY · OPERATIONS · PLACE · CONCEPTUAL_BROLL · ARTICLE · DOCUMENT · EVIDENCE ·
PHOTO · DATA · MAP · GRAPHIC · ANIMATION. When several in a row share a family, ask whether another
**connected** family exists.
```
WRONG  product → product → unrelated competitor → product   (variety by importing an entity)
RIGHT  product → event → the person behind it → factory → news → evidence → product
```
The second widens the world AROUND the subject without leaving it. `VISUAL_PATTERN_FATIGUE` (a long run of one
family) and `PRODUCT_FOOTAGE_TUNNEL_VISION` (a stretch dominated by product footage: is it the strongest
storytelling picture, or just the easiest to find?) are **warnings, never quotas**. Don't force a swap when the
current sequence is truly strongest.

## 9. Variety comes from meaning
Variety is not rotating models, brands, people or stock. It comes from the different VISUAL IDEAS the narration
already contains: `product → investment → factory → map → operations → evidence → infrastructure → product` beats
`product × 4`, as long as every change stays justified.

**VARIETY WITHOUT RELEVANCE = FAILURE. RELEVANCE WITH NO VARIETY = A BORING EDIT.**
Priority: 1 meaning is correct · 2 the story is communicated · 3 fits the context · 4 clarity · 5 variety ·
6 novelty.

## 10. Numbers and money
For "$25 billion", "40 percent", "three million users": ask **what makes the SCALE understandable**: contextual
B-roll, evidence, a restrained number treatment, a chart, a comparison, imagery of physical scale, operations, or
a mix. Don't default to the product, and **don't build a graphic for every number.** A bare number tells nothing:
a number on screen carries 2–4 words of context ("40% AT BEST", "100% TARIFF").

## 10b. Search the whole context, not just the product
When planning a section, search `SUBJECT + EVENT` · `PERSON + SUBJECT` · `PERSON + INTERVIEW` ·
`ORGANISATION + NEWS` · `ORGANISATION + ANNOUNCEMENT` · `PRODUCT + LAUNCH` · `PRODUCT + REVEAL` · `EVENT + DATE` ·
`LEADER + ORGANISATION`, official presentation, press conference, factory, operations, documentary, archive,
place. **Rights stay a separate check** (`visual-sourcing`, "Rights"): news, interviews, social and event footage
are great for FINDING a moment and still have to pass the channel's rights posture before they are used.

## 11. Look at the sequence
Look at the previous 3–5 shots and the next planned ones. Same entity again and again? Still showing the literal
subject while the narration has moved to other ideas? Would evidence add credibility? Would a photo be a more
exact match? Would holding be cleaner than another cut? Would the next branded shot be unjustified?

## 12. Brainstorm abstract lines
For an important abstract line, write 3–5 approaches before choosing: evidence with the figure highlighted;
infrastructure at scale; capital imagery with a restrained number; the organisation's own operations; a
comparison. Choose on clarity, accuracy, the channel's style, quality, legitimate availability, sequence variety,
timing and rights.

## 13. The three-layer acceptance test
```
LAYER 1  MEANING   does it communicate this narration?
LAYER 2  CONTEXT   is this specific entity justified at this point in the story?
LAYER 3  TIMING    does it arrive at the right moment against the voice-over?
```
All three, or reject. **Right subject + wrong context = FAIL. Right subject + wrong timing = FAIL. Good timing +
wrong subject = FAIL. Beautiful footage with no purpose in the story = FAIL.**

## 14. Pixels, not metadata
Before finally choosing recognisable footage, look at real frames (`studio_inspect_media`, several across the
part you use): the actual subject, the actual brand, the action, era, place, other creators' graphics, captions,
watermarks, talking heads, quality, composition. Filenames, titles, transcripts, tags and search scores only
help you find things. Look at frames big enough to read (a small thumbnail grid is not looking: a rocket launch
reads as "fuel spray" at thumbnail size).

## 15. The failure classes this skill owns
Use these names in plans, reviews and notes, so a reviewer and a fixer mean the same thing:
`SEMANTIC_MISMATCH` · `SPECIFIC_NARRATION_GENERIC_VISUAL` · `UNJUSTIFIED_ENTITY_VISUAL` · `UNJUSTIFIED_BRAND` ·
`WRONG_COMPANY` · `WRONG_PRODUCT` · `WRONG_MODEL` · `WRONG_ERA` · `WRONG_EVENT` · `WRONG_ACTION` ·
`MISSING_REQUIRED_SUBJECT` · `PREMATURE_ENTITY` · `STALE_ENTITY` · `PREMATURE_VISUAL` · `PREMATURE_REVEAL` ·
`LATE_VISUAL` · `STALE_VISUAL` · `WRONG_BEAT_BOUNDARY` · `EARLY_TEXT` · `LATE_TEXT` · `EARLY_EVIDENCE` ·
`EARLY_ANIMATION` · `INSUFFICIENT_READING_TIME` · `CONCEPTUAL_BROLL_MISMATCH` · `REPETITIVE_LITERAL_FOOTAGE` ·
`WRONG_PERSON` · `VISUAL_PATTERN_FATIGUE` · `PRODUCT_FOOTAGE_TUNNEL_VISION` · `UNRELATED_TALKING_HEAD` ·
`CREATOR_CONTAMINATION` · `RANDOM_STOCK_PERSON`.

`REPETITIVE_LITERAL_FOOTAGE`: the footage is relevant, but the literal subject keeps coming back while the
narration carries other ideas that B-roll, evidence or design would say better. A judgement, never a quota.

Worked cases to check your reasoning against:
- "Partnered with B" over a night city → `SPECIFIC_NARRATION_GENERIC_VISUAL`. Show A, B and the deal's evidence.
- A competitor's product on a generic line about the category → `UNJUSTIFIED_BRAND`.
- The product on screen while the sentence is about the money → `REPETITIVE_LITERAL_FOOTAGE`.
- The new model appears while the narrator is still setting up "but then they announced…" → `PREMATURE_REVEAL`.
- A figure card before the figure is spoken → `EARLY_TEXT`.
- A stationary car park under "carrying paying passengers" → `WRONG_ACTION`.
- An 1880s street photograph under a sentence about today → `WRONG_ERA`.
- A CEO interviewed about the very launch being discussed → valid (`RELEVANT_INTERVIEW`), not a defect.

## 16. The editorial pass before a render
Across the whole timeline (`studio_read` with `narration: true`, `studio_look` where you need to see): read the
whole sentence → understand the local context → look at the current picture → ask what it communicates → check
the entity is justified → check for a stronger conceptual option → check repetition → check timing → look at
frames where needed → **KEEP or FIX**.

Don't rebuild correct scenes. Don't churn footage for variety. Change only what clearly improves accuracy,
understanding, storytelling, timing or quality. When a change is a judgement call (the shot might be wrong, the
graphic might not earn its place), stage it with `studio_propose` so the user can Keep or Revise.

## 17. Decide on your own
These are routine editing decisions. Don't ask whether to use conceptual B-roll, move a clip or replace an
unjustified branded shot: reason from the narration and the channel's style and fix it. Ask only when the
decision would change approved creative direction, change the channel's approved style, change a factual reading,
involve unresolved rights, or throw away substantial approved work.

## The final test
> **If I muted the video and saw this shot at this exact moment, would it support (not distort, reveal early, or
> randomly decorate) what the narrator is saying?**

If not, fix it before the render. Edit the context, not the keywords. Break visual sameness when it helps the
viewer; never break the story's context to create variety.

## Not in the app yet
- An automatic check for the classes above: they are found by reading the narration against the timeline and
  looking at frames, not computed by the editor.
