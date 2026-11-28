---
name: visual-sourcing
description: Decides what the viewer must SEE for one documentary sentence and finds it, refusing generic B-roll when the narration names a person, company, product, event, action, relationship, place or claim. Use for every documentary beat on any channel or topic before the final picture is chosen: the requirement, the search ladder, YouTube discovery, fetching only the needed range, checking real frames, rights, and the image, evidence and designed fallbacks.
---

# Visual Sourcing: the answer to the sentence, not footage near the topic

Universal and topic-agnostic. It carries no film's entities and no film's answers, only the method. Automotive,
technology, business, finance, history, science, wildlife, geography, engineering, investigations, biography,
culture, sport: the reasoning is the same; only the entities and the source universe change. The active channel
profile (`studio_channel`, or a style skill) supplies the source universe, the rights posture and the style.

Called by `video-production-engine` at the sourcing stage, after `visual-editing` has framed the question (what
the sentence MEANS, literal or conceptual, and whether a recognisable entity is justified at all). This skill
finds the strongest legitimate answer once the question is set. Record each beat's requirement and result in
`studio_plan`.

## The question
Never: *what footage is generally related to this topic?*
Always: **what should the viewer SEE to understand THIS sentence?**

The picture carries the words. Footage of the film's general area (a street for a transport film, a lab bench
for a science film, a trading floor for a finance film, a savannah for a wildlife film) is not acceptable just
because the film is about that area. **Being on-topic is exactly why it carries no information**: every shot in
the film is on-topic. Information is what makes this beat different from the one before.

## 1. The exact requirement (before looking at anything you have)
Write down, in this order:
```
NARRATION PHRASE · WHAT IT MUST COMMUNICATE · THE VIEWER'S TAKEAWAY
WHO · ORGANISATION · PRODUCT · OBJECT · SPECIES · ACTION · EVENT · RELATIONSHIP · PLACE · DATE · CLAIM · COMPARISON
→ REQUIRED SUBJECTS · REQUIRED ACTION · REQUIRED EVENT · REQUIRED RELATIONSHIP
→ MUST SHOW · MUST NOT SHOW
→ IDEAL VISUAL: what would I show with access to every picture in the world?
```
Write the ideal visual in searchable words, not adjectives ("the vehicle carrying passengers on a public road in
Austin, September 2026"). Do this BEFORE looking in the project's media: availability that arrives before the
requirement rewrites the requirement.

**The sentence's entity outranks the film's subject.** A section's main product may fill a sentence that names
nothing. It may never be blended into, prefixed to or swapped for an entity the sentence actually names.
`<section product> + <named company>` is a hybrid no real picture satisfies; every on-topic asset then scores the
same middle grade and the tie is broken by something irrelevant (freshness, convenience).

Requirement traps that have blocked correct pictures:
- A date or month in the sentence is not a visual requirement: no photo can prove "June".
- A negated entity is not the subject ("not a Chinese company" must not demand China).
- A verb is not always an action requirement: "Toyota already builds an electric pickup" is about the pickup,
  not a factory; "GM builds it at Factory Zero" really is about manufacturing.
- Keep the full name: "the Polestar 3" is not "Polestar"; a trim name or model year is not a different subject.

## 2. The specific-entity rule
When the narration names an organisation, person, product, object, species, technology, event or place, show
THAT ENTITY wherever it can be seen.
```
named organisation   → its own products, operations or premises
named object/product → that object
named person         → that person, their announcement, their event
named event          → footage or photographs of that event
named place          → that place (whenever the place matters to the line)
named part           → that part, or the process that makes it
named species        → that species doing that behaviour
named process        → an accurate picture of that process
historical event     → authentic archive footage, photograph or document
```
Generic stock becomes less acceptable exactly as fast as the narration becomes more specific. Never trade a named
entity for category footage because the category footage looks better. The one principled exception is an entity
with no picture of itself (a marketplace or platform whose only images are an app screen and other people's
products): carry that sentence with the film's subject, and write the decision down instead of assuming it.

## 3. Relationships need both sides
*A partnered with B · competes with · acquired · supplies · replaced · copied · overtook.* Both sides go on
screen. One entity plus context is half the sentence; neither is none of it.
```
ENTITY A → ENTITY B → the relationship or its evidence
```
When the relationship itself can't be filmed, carry it with evidence (the announcement, the filing, the
reporting) or a restrained designed frame holding both entities (`visual-concept`). Never with traffic. When a
line names several subjects (a person, a product and a robot), cover each across shots; never silently drop one
because its neighbour was easier to find.

## 4. The search ladder
What you already hold and have verified comes first (`studio_media`; search saved observations before anything
else). When nothing there is strong, **SEARCH**; don't fall to stock at the first gap.

Build queries from fields, never by pasting the sentence:
```
ENTITY + ACTION + EVENT + PRODUCT + PLACE + DATE, in several natural variants
event   → PERSON + PRODUCT + EVENT + DATE · PRODUCT + REVEAL + EVENT · COMPANY + EVENT + PLACE · EVENT + OFFICIAL FOOTAGE
action  → SUBJECT + ACTION · PRODUCT + ACTION · COMPANY + PRODUCT + ACTION
```
Not "brand, product, car, founder", but "product reveal stage October 2024", "product cabin no steering wheel",
"product road testing Austin", "product production factory".

**Search the whole context, not only the product.** A section's strongest picture is often an event recording, an
interview, a keynote, a factory or news coverage: search `SUBJECT + EVENT`, `PERSON + SUBJECT`,
`PERSON + INTERVIEW`, `ORGANISATION + ANNOUNCEMENT`, `PRODUCT + LAUNCH`, `LEADER + ORGANISATION`, press
conference, operations, archive, place. A relevant person speaking is documentary footage, not a defect
(`visual-editing` 5b).

## 5. YouTube is for finding, not proof
`youtube_search` (Algrow tool, via ToolSearch) with the contextual queries. Prefer official company channels,
official event recordings, manufacturer material, reputable news, interviews, documentary reporting, the user's
own channels, and other sources the channel legitimately uses. Read the title, description, date, publisher and
transcript (`get_video_transcript`) to find the video and the rough moment.

**Titles, descriptions, transcripts and captions are discovery. They are never visual verification, and a video
seen only through them is never reported as inspected.** `get_video_frames` at the moment shows real stills and
is a good first look, but a source still has to pass section 7 before it is placed.

## 6. Fetch the moment, not the video
A transcript hit at ~08:32 means look at roughly 08:15–08:50. Fetch that window and nothing else:
`download_video` with `start` / `end` (only for a source the rights posture allows, section 8), then
`studio_add_media` into the project. Never pull a 30-minute source for four seconds of it.

## 7. Check real frames
Before a candidate is a candidate, look at its pixels (`studio_inspect_media`, several frames across the part you
will use, then `studio_note_media` with what you actually saw) and answer:
does it show the required entity · the required product · the required action · the required event? Is a
different entity dominating the frame? Is it only a talking head? Creator text, subtitles, a watermark, another
channel's graphics? Is the composition usable? Does it hold for the whole window (a clip that opens on the right
thing and drifts to something else is a four-second shot of something else)? Does it contain a cut
(`studio_analyze_media` shows the source's own cuts)?

**Cheap signals may REJECT. Only pixels may ACCEPT.** Filenames lie: a downloaded file is named after the query
that fetched it, not its content (files named "fuel injector spray" and "engine block" turned out to be a rocket
launch and a laptop on a recalls website). Look at frames large enough to read; a grid of tiny thumbnails is not
looking. A subtitle that appears only now and then is missed by sampling a few frames: look around the in-point
and the out-point too.

## 8. Rights are a separate question
Finding is not permission. Public availability is not a licence. Keep three questions apart for every asset:
fetched? inspected? cleared? Prefer owned → officially usable (press and media kits, official channels that
allow editorial use) → licensed → public domain or a free licence (keep the licence and author for the credits;
flag share-alike for the user).

Other creators' videos, films, TV and news broadcasts are DISCOVERY ONLY: never download and recut them, unless
the channel's rights posture says otherwise for a specific source or the user supplies the material with its
rights. An unusable source is still intelligence: it tells you WHAT picture exists, WHAT event to search, WHEN it
happened, WHO published it and WHAT scene you need. Go and find a usable version of that scene. Relevance never
buys a rights exception.

## 9. Image fallback
No accurate footage does not mean stock. Look for the exact still: the event photograph, the person or product
photograph, the official image, the place, the evidence photograph, a licensed editorial image (Wikimedia Commons
and public-domain government or agency archives first, 1600 px wide or more).

**EXACT STILL > WRONG VIDEO.** A precise photograph is better documentary editing than moving footage of
something else. A still from the wrong era (an 1880s street under a modern line) is wrong, however well it
matches "city street".

## 10. Article and document fallback
Partnership · announcement · investigation · acquisition · contract · regulation · financial event · company
decision · historical claim: often carried best by the record itself. Find real evidence (real publisher, real
date, real headline, read before use) and present it in the channel's evidence style: source, headline, the exact
phrase highlighted, subject imagery where useful, clean hierarchy, restrained emphasis, controlled motion. Never a
raw webpage screenshot dumped full frame; never our words under a real masthead.

## 11. Designed fallback
When footage fails, a still isn't enough and a document doesn't carry it, a designed frame in the channel's style
may hold `ENTITY A + ENTITY B + a simple visual relationship` (`visual-concept`). Editorial and restrained. Not a
diagram because a noun appeared.

## 12. Motion fallback
Only when MOTION really helps understanding, and only with a complete brief (`visual-concept`, "Building it as a
Video Studio scene"). It follows the channel's style and introduces no second visual identity.

## 13. The ladder
```
EXACT VERIFIED VIDEO
  ↓ EXACT VERIFIED VIDEO FROM ANOTHER SOURCE
  ↓ EXACT EVENT / PERSON / PRODUCT IMAGE
  ↓ VERIFIED ARTICLE / DOCUMENT / EVIDENCE
  ↓ A DESIGNED FRAME IN THE CHANNEL'S STYLE
  ↓ ANIMATION, WHEN MOTION IS JUSTIFIED
```
Generic stock is **not** the bottom of this ladder: it is off the ladder. Contextual stock is legitimate only
where the narration is itself broad enough that the stock really says the sentence. Every non-video step carries
a reason (`NO_ACCURATE_VIDEO_FOUND`, `IMAGE_IS_PRIMARY_EVIDENCE`, `HISTORICAL_PHOTO_STRONGER`,
`ARTICLE_REQUIRED_FOR_CLAIM`, `DESIGNED_EXPLANATION_STRONGER`, `DESIGNED_HOOK`), written in the plan. "Nothing was
left", "it was easier", "it was already here" and "the first result failed" are never reasons. A fallback is an
editorial decision, never what happens when you run out.

A fallback with only one output becomes the film: a no-footage film once ended up 77% the same text-over-blur card
while every check said pass. Vary the deliberate alternatives (photo, article, photo card, text over a real
picture, graph), and when many beats in a row have no picture, go and find more cleared material instead of
filling with cards.

## 14. The generic stock test
> If I swapped this shot for a random shot from the same subject area, would the meaning change?

If NO while the narration names a specific entity, action or event: it is filler. Reject it. It works on any
topic: swap this animal for another animal, this building for another, this chart for another; if the sentence
still "works", the shot never answered it.

## 15. The muted video test
> With the narration muted, what would a viewer think this section is about?

"A partnered with B", muted picture reads "night-time city" → **FAIL**. Muted picture reads "A → B → their
relationship" → **PASS**.

## 16. Don't import the source's editing style
Other channels (the user's own included) are VISUAL SOURCES, not design references. Reject ordinary B-roll
carrying creator typography, rankings, stat overlays, subtitles, lower thirds, infographics, split screens,
channel animations, highlight boxes or baked graphic backgrounds: `CROSS_CHANNEL_STYLE_CONTAMINATION`. Native and
environmental text (signs, dashboards, badges, labels) is fine; a real article used as evidence is fine. Don't
"fix" a contaminated clip by covering it with another graphic. In order: a clean sub-range → another timestamp →
another source → an exact still → a designed treatment in THIS channel's language.

## 17. Progressive effort (not a research project per sentence)
```
L1 the verified exact asset already held
L2 fast contextual search
L3 inspect the strongest 3–5 candidates
L4 targeted external search + fetching only the range
L5 exact image / evidence fallback
```
Stop at the first level that really answers the sentence. Don't inspect 40 obvious mismatches: cheap signals
reject them. Spend the careful looking on beats whose narration is specific and whose current answer is not. The
first result is not automatically the best: compare candidates whenever practical.

## 18. Final selection order
```
1 exact meaning of the narration   2 required subject / action / event covered
3 rights                           4 clean picture, no other channel's editing
5 picture quality                  6 editorial value
7 novelty                          8 source variety          9 fit in the sequence
```
**Local availability never outranks accuracy.** "It was already in the project" is not a reason and never appears
in a note. A highly relevant clip used a second time beats an unrelated clip chosen for variety; compare repeats
by the footage itself, not the file name (the same footage fetched under different searches is still a repeat).

## 19. Failure is a state, not a shrug
When no accurate legitimate picture exists, write `NO_ACCURATE_VIDEO_FOUND` in the plan with: beat, narration,
requirement, queries tried, sources checked, why each candidate failed, the recommended fallback. Then choose on
purpose: IMAGE · ARTICLE · DOCUMENT · DESIGNED · ANIMATION. Never dissolve a failure into generic B-roll; that hides
it from the next pass. "Not found in what was searched" is not "doesn't exist": unchecked candidates must be
checked before a beat is called exhausted.

## 20. Where this sits
```
NARRATION → STORY AND BEATS → VISUAL SOURCING → EXACT REQUIREMENT
→ media already held → contextual search / YouTube discovery → fetch the range
→ real-frame check → rights → selection → image / evidence / designed fallback
→ scenes → render → review
```

## 21. The failure class this skill owns
**`SPECIFIC_NARRATION_GENERIC_VISUAL`**: the narration names a specific person, company, product, event, action,
relationship or place, and the picture only shows a broad category.
```
partnership named         → generic city / traffic             FAIL
named organisation        → another organisation's product     FAIL  (WRONG_ENTITY)
named event               → generic product footage            usually FAIL
named action              → the product standing still         FAIL
named place               → anywhere                           FAIL when the place matters
relationship (A and B)    → one entity only                    HALF, flagged
```
Its mirror, an entity IN the picture that the narration never asked for, is `UNJUSTIFIED_ENTITY_VISUAL`, owned by
`visual-editing`. A film can pass one and fail the other; check both in the same pass. The test is whether the
picture COMMUNICATES the sentence, not keyword overlap.

THE NARRATION DEFINES THE VISUAL QUESTION. SEARCH FOR THE ANSWER. EXACT IMAGE > IRRELEVANT VIDEO. EVIDENCE >
GENERIC B-ROLL. When the story is specific, the picture is specific.

## Not in the app yet
- Stock-footage search (Pexels, Pixabay): search their websites with the web tools and bring in licensed files the
  user can use; their search matches words, not pictures, so inspect every download like any other source.
- A searchable index of scenes across a whole channel library: find moments through transcripts
  (`get_video_transcript`) and `get_video_frames` instead.
