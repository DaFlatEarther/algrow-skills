---
name: scamper-package
description: Turn a validated SCAMPER bend (or a specific niche) into a ready-to-ship content package - a bank of 15-20 researched topics with real sources, each topic in the session's proven title patterns, thumbnail banners, text-free thumbnail prompts and a 6-video launch order. Use after scamper-validate, before scamper-wrapper or scamper-export.
---

# SCAMPER Package (Turn 5)

One run turns a validated bend into a content plan someone can start producing today:

1. **Topic bank**: 15-20 topics, each with a real cited study or finding and an engine-strength rating.
2. **Title matrix**: every topic written in the 3 proven title patterns (Pattern 1 / 2 / 3) taken from the
   session's outlier analysis.
3. **Banner library**: a primary and an A/B banner per topic, 2-4 words, matching the niche's winning pattern.
4. **Thumbnail prompts**: a text-free base-image prompt template plus fill-ins for the top 6, and an overlay spec
   (banner, sticker, arrow) the user adds afterwards.
5. **Launch order**: a 6-video opening slate with a reason for each.
6. **Hype flags** (only if `scamper-hype` ran): which topics are rising or at peak right now.

Hands off to `scamper-wrapper` (channel branding) or `scamper-export` (the session document).

Rules it reads (the `scamper` skill's docs, read with studio_skill): `brain-03-specificity.md`, `brain-04-thematic-naturalness.md`,
`brain-07-thumbnail-test.md`, `brain-08-sub-niching.md`, `brain-13-lifecycle-awareness.md`, `ref-title-rules.md`,
`ref-forbidden-patterns.md`.

## Talking to the user
- Plain, short, friendly; no tool names. Same language the user writes in.
- One confirmation at the start (Step 1). Packaging is a big run: the wrong bend wastes all of it.
- After it is shown, wait for the user's direction. Don't move on to the next turn by yourself.

## What the user's message means
| They write | It means |
|---|---|
| nothing / "package it" | the most recently validated bend in this chat |
| a bend ID (M.1, A.4, M.7+S.3) | that validated bend |
| a niche in words ("royal-DNA faceless docs") | a free-form niche, specific enough to research |
| "drop topic 4", "redo titles for 3-6", "use pattern 2" | adjust that part only, keep the rest |

If it's unclear, ask once: use bend {ID} from validation, use the niche we last talked about, or describe a
niche in one sentence?

## The flow

### 1. Confirm the target
```
Packaging for: [bend ID or niche]
Format: [faceless / face / mixed, from the bend]
Engine: [e.g. Vindication + Morbid Curiosity]
Audience: [from the validated bend]
Topic bank size: 15-20 (change?)
Hype flags: [yes if scamper-hype ran / no]
Go ahead?
```
Wait for a yes.

### 2. Gather what the session already knows
Read the rules above, then pull from the chat:
- the **outlier title analysis** from `scamper-analyze` (Patterns 1/2/3 with their multipliers, high-conviction
  keywords, anti-pattern words);
- the **thumbnail pattern analysis** (winning layout, banner rules, text overlay);
- the **competitive map** from `scamper-validate` (who owns which topics: never cannibalise silently);
- any **hype candidates** from `scamper-hype`.

No outlier or thumbnail patterns in the chat: say confidence is lower and offer two ways on: re-run
`scamper-analyze` first, or extract the patterns now (`get_channel_title_formats` on the source channel and 2-3
competitors, `search_viral_videos` with the source channel raw as `search`, `view_thumbnails` on the top
outliers). Never use generic patterns silently.

### 3. Build the package (a sub-agent does the heavy part)
Give ONE sub-agent (Agent / Task tool) the brief below with the placeholders filled. It keeps research out of
the main chat.

> You are building a content package for a validated faceless YouTube bend. The job is mechanical: research
> the topic bank, apply the proven title patterns, write banners and text-free thumbnail prompts.
> Read first (the `scamper` skill's docs, read with studio_skill): the rules listed in this skill, especially
> `ref-title-rules.md` and `ref-forbidden-patterns.md`.
> Input: bend {BEND}; format fingerprint {FORMAT}; engine {ENGINE}; audience {AUDIENCE}; Pattern 1 {P1} (proven
> {X}x); Pattern 2 {P2} (proven {Y}x, highest); Pattern 3 {P3} (proven {Z}x); winning thumbnail recipe
> {THUMB_RECIPE}; competitor-owned topics {COMPETITORS}; hype list {HYPE}.
>
> 1. **Topic bank (15-20).** Per topic: a specific named subject (person / artifact / event, per the
>    specificity rule); a real study or finding (paper, lead researcher, year, journal if published: find it on
>    the web, open the source); a one-sentence "official story vs what the evidence shows" framing; engine
>    strength (🔥 / 🔥🔥 / 🔥🔥🔥); a saturation warning if a competitor already owns it. **Never invent a
>    study.** No real study: replace it with a genuine historical or archaeological reveal that fits, or reframe
>    as "what testing would reveal" and flag it as a weaker forensic-mystery angle, or skip it. Prefer topics
>    with real research, open in the competitive map, matching the engine (vindication beats dry fact in this
>    kind of niche), and with a recognisable visual.
> 2. **All 3 patterns per topic**, using the session's real patterns, plus which pattern fits that topic best
>    (the hook that removes the most ambiguity wins: e.g. "solved mystery" topics -> Pattern 1, identity-upset
>    reveals -> Pattern 2, named figure + shocking truth -> Pattern 3). Title originality: never copy or
>    near-copy a validation video's title; pour the new topic into the source channel's formula.
>    Anti-patterns: no hype words (amazing, incredible, mind-blowing), no motivational language, no vague titles
>    (WHO/WHAT/WHERE required), no parenthetical explanations, numbers and years real, not suspicious rounds.
> 3. **Banners (2-4 words, uppercase).** Primary (~3 words, tied to the topic's most clickable anomaly) + an A/B
>    variant. Readable at 48 px; ad-safe ("murder confirmed" over "throat cut"); pairs with the anomaly instead
>    of restating the title.
> 4. **Thumbnail prompt template.** Use the session's winning recipe. If there is none and the niche is a
>    forensic / DNA-reveal documentary, use the worked example below. Always: a clean base image with NO text,
>    banner, arrow or sticker; dark atmospheric background with a vivid hero subject; "no watermarks, no
>    rendered text". Give one master template with `[SUBJECT DESCRIPTION]` and filled versions for the top 6.
> 5. **Overlay spec per topic** (added after generation): bottom banner text and font (Impact / Anton / Bebas
>    Neue); top-left sticker (dynasty / category name); arrow from which element to which, thickness; optional
>    accents (red X stamps, highlight circles).
> 6. **Launch order**: the strongest 6 with one line each (hype peak / defensive moat / engine strength /
>    viewer acquisition).
> Return under 2,500 words in the format in "What to show". If the session's patterns are missing, extract
> them from the niche's outliers and say confidence is lower.

**Worked example: the "popping colourful" forensic-reveal thumbnail** (proven on a royal-DNA documentary
channel; use when the niche matches and the session has no recipe of its own):
- left 55%: painterly oil-portrait (or artifact) with the physical feature amplified;
- right 45%: the discovery element (sarcophagus, artifact, chamber) with a small cold blue-white CT-scan inset
  in its upper-right corner (~18% of the right half);
- lower foreground: ONE loose forensic report sheet with a vibrant colourful graph (chromatogram / gel bands /
  karyotype / isotope bar chart) and a red verdict stamp;
- mid-ground at 40% opacity: a glowing coloured DNA double helix, thread-of-light effect;
- keep the bottom 18% darker (banner zone), the top-left clear (sticker zone), the centre gap open (arrow zone);
- overlays in post: yellow bottom banner, gold top-left sticker, red arrow.

### 4. Show the package
Show everything the sub-agent returned. **Never shorten the title matrix or the banner library**: the user
works from them while producing.

Offer the thumbnails in the app (costs nothing until the user presses Generate): for any of the top 6,
`prefill_thumbnail` with the title, the base prompt as instructions and 2-4 reference thumbnails from the niche
(`find_thumbnail_references` on the topic, or the outliers already in the session). Only `generate_thumbnails`
when the user asks to generate (it spends credits; the approval card asks).

Close with:
```
Package done: {N} topics, {3N} titles, {2N} banners, a launch slate.
Next: the channel name and branding (scamper-wrapper), the session document (scamper-export), a full
script for one topic (scamper-script-write), or tell me what to change.
```

## What to show
```
## TOPIC BANK ({N})
| # | Subject | Study / finding (year) | Engine | Saturation |
## TITLE MATRIX
### Pattern 1 - "{template}" (proven {X}x)   | Topic | Title |
### Pattern 2 - "{template}" (proven {Y}x, HIGHEST)
### Pattern 3 - "{template}" (proven {Z}x)
## BANNER LIBRARY   | Topic | Primary | A/B |
## THUMBNAIL PROMPT - MASTER TEMPLATE
## PER-TOPIC FILL-INS (top 6) - prompt + overlay spec
## LAUNCH ORDER (1-6, one reason each)
## HYPE FLAGS (if any) - RISING / PEAK, ship within {N} days; declining = secondary
## NOTES - competitive risks; topics to hold back for later in the series
```

## When things go wrong
| Situation | Do |
|---|---|
| No validated bend | ask for `scamper-validate` first, or a one-sentence niche |
| No outlier / thumbnail patterns | say confidence is lower; offer `scamper-analyze` or a live extraction (Step 2) |
| No real study for a subject | forensic-mystery angle (flagged) or skip |
| A competitor owns several topics | flag them, add differentiation notes |
| Fewer than 10 topics come back | retry once with a tighter scope; then show what there is and ask the user to add topics |
| Hype data out of date | re-run `scamper-hype` with today's date |

## What this skill does not do
- Invent studies. Every topic has a real, citable finding or is flagged as a forensic-mystery angle.
- Channel branding (`scamper-wrapper`), full scripts (`scamper-script-write`), handle checks, re-validation.
- Text baked into thumbnail images: base images are text-free; banner, sticker and arrow go on afterwards.
- Hide saturation: competitor-owned topics are visible in the output.

## Not in the app yet
- Putting the banner, sticker and arrow onto a generated thumbnail exactly (a text overlay step): the user adds
  them in their own editor from the overlay spec.
