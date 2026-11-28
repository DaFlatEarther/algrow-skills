---
name: scamper-feedback
description: The SCAMPER learning loop for a channel that has already shipped videos - pulls its real performance, rebuilds what SCAMPER predicted for it, scores prediction against reality (format, angle, stake type, title formula, runway, lifecycle), and routes each lesson to the channel's notes or, once seen in 2+ unrelated niches, to a proposed rule change. Use after a channel has launched, on any cadence (e.g. monthly or every ~5 uploads).
---

# SCAMPER Feedback: the post-launch learning loop

Every other SCAMPER turn **predicts**. This one **learns**: it measures what a launched channel really did,
holds it against what SCAMPER claimed, and feeds the difference back: into the channel's own notes, and, when a
lesson generalises, into the rules.

Its first run produced the **stake-type rule** (the `scamper` skill's `brain-09-demand-validation.md`): two channels
that both passed demand and supply validation cleanly (a DNA-reveal documentary channel and a shipwreck
documentary channel) both drew their views from identity-stake topics, not the validated curiosity topics. That
is the template: ground truth -> scored difference -> routed lesson.

> **Core stance.** One channel's result is an *observation*, not a *law*. Update that channel's notes freely
> from one data point; promote a lesson into a rule only when it shows up in **2 or more unrelated
> channels / niches**. This anti-overfitting gate is not negotiable: it is the difference between learning and
> fitting a curve to one creator's luck.

Rules it reads first (the `scamper` skill's docs, read with studio_skill): `brain-09-demand-validation.md` (stake type, the main
lens), `brain-16-adjacency-and-viability.md` (video-viable vs channel-viable, Part C), `brain-17-angle-isolation.md` (model
the angle, not the modal content), `brain-18-topic-runway.md`, `brain-13-lifecycle-awareness.md`,
`brain-15-scope-and-routing.md` (recency weighting A4, Shorts exclusion A3), `ref-title-rules.md`.

## Talking to the user
- Plain, short, friendly; numbers over adjectives. No tool names.
- Show proposed rule or notes changes before making them. Never write them silently.

## What the user's message means
| They write | It means |
|---|---|
| one @handle / channel link | score that channel against its SCAMPER prediction |
| several handles | score each; patterns shared across them become promotion candidates |
| nothing | every channel with SCAMPER notes in the workspace (`scamper/<Niche>/<Channel>/notes.md`) that is live |

## Needs
1. A **launched channel** with real uploads. Not live yet: stop, nothing to learn; point back to the launch
   turns.
2. A **paper trail** to grade against: the channel's notes `scamper/<Niche>/<Channel>/notes.md`, a session
   export in `scamper/<Niche>/exports/`, the channel's Ideas notebook (`ideas_open_notebook`), a shared memory file
   (`read_claude_memory`), or a decomposition / validation in this chat.
   Channel live but no paper trail: **blind mode**. Report performance, infer the likely intended angle, and
   say plainly that prediction-vs-reality scoring is not possible (grading without an answer key).

## What is compared
| PREDICTION (what SCAMPER said) | REALITY (what shipped) |
|---|---|
| target market / angle | which videos drew views, and what they are about |
| emotional engine + stake type | the engine and stake of the winners vs the losers |
| lifecycle stage + supply verdict | whether the lane behaved as classified (open / saturated / flooded) |
| title / thumbnail formula | which formulas the outliers actually used |
| runway depth ("milk forever") | whether the well keeps producing distinct winners or repeats |
| production tier / footage gate | whether videos got made without voice/visual mismatch |

## The flow

### 1. Pull live performance
**Public data (always):**
- `get_channel_about` (ToolSearch): subscribers, total views, video count, joined date, description.
- `get_channel_videos` (ToolSearch) with `sort: "popular"` AND `sort: "recent"`, `limit` up to the whole
  catalogue (or `get_channel_uploads`): the per-video view distribution, titles, lengths, dates. This is the
  load-bearing pull: the view distribution is most of the signal.
- `get_channel_growth` (or `get_channel_daily_analytics`) for the growth curve, when Algrow tracks the channel.
Long-form only as evidence; Shorts are a demand signal at most.

This alone answers: market / angle fit, stake type, title formula vs views, view concentration, runway
realised, how recent the winners are.

**Private analytics** (retention curves, CTR, subscriber conversion, traffic sources, demographics) are not
available here (see the last section). When a finding hangs on them ("did the format change hurt
retention?"), mark it `needs-analytics` and do **not** guess retention or CTR from views.

### 2. Rebuild the prediction
From the paper trail, write down explicitly, before scoring: the chosen market / angle, the claimed engine,
the lifecycle / supply verdict, the locked title / thumbnail formula, the runway verdict, the production tier.
State the answer key before you see the score.

### 3. Score prediction vs reality
The highest-signal moves:
- **View concentration**: what share of all views comes from the top 1-2 videos? Over 70% means the channel
  rides a couple of topics, not the format; read what those topics share (usually stake).
- **Winners vs losers by angle**: group videos by sub-angle and compare. The cleanest signal is *same channel,
  same format, same window, different angle*: any gap is the angle's doing (the DNA-reveal case: royal vs
  Black-American ancestry topics, 14-98x).
- **Formula attribution**: did the outliers use the locked title formula, or did the winners deviate? A
  deviation that wins is a finding.
- **Stake audit**: tag each winner identity-stake or curiosity-stake. Winners on identity and losers on
  curiosity = the rule firing.

### 4. Classify each finding, with confounds and confidence
- **CONFIRMED**: reality matched a rule's prediction (cite it as live evidence).
- **VIOLATED**: SCAMPER predicted X, reality did not-X. The valuable case.
- **NEW**: a pattern no current rule covers.

Every finding carries:
- **Confounds**: recency (older videos had more time), topic size (a huge topic can carry a weak format),
  sample size, execution quality, season. Name them.
- **Confidence**: HIGH (controlled comparison, large gap, clean) / MEDIUM (real but confounded) / LOW
  (suggestive). The DNA-reveal angle gap was HIGH (controlled); the wreck channel's format-change finding was
  MEDIUM (recency + topic size) and so was *flagged, not encoded*.

### 5. Route each lesson (the generalisation gate)
| Scope | Where it goes |
|---|---|
| true of this one channel (execution, a topic, this audience's quirk) | the channel's notes only |
| seen in **2+ unrelated channels / niches**, HIGH confidence | a **proposed rule promotion** (a new rule or a section on an existing one), citing both channels with real numbers |
| real but MEDIUM / LOW, or seen in 1 channel so far | **flagged**: channel notes + the watch list. Not encoded. Re-check when the next channel ships |

One channel never rewrites the rules; it takes a second, independent confirmation.

### 6. Output, then apply with the user's OK
Show the scorecard (template below), the routed lessons, and **concrete channel actions** the data implies now
(rebrand, drop a sub-angle, shift the calendar, fix a trust risk). With the user's go-ahead (Write tool, the
user approves each write):
- channel lessons -> `scamper/<Niche>/<Channel>/notes.md`;
- flagged candidates and approved promotions -> `scamper/_lessons.md` (the watch list and the promoted rules,
  each with its evidence and date). Other SCAMPER turns should read it when it exists.

Suggest a cadence: monthly, or after every ~5 new uploads, so flagged candidates get their second-niche test.

## Output template
```
## SCAMPER FEEDBACK - {channel} ({date})
Live: {subs} subs · {total views} · {N} videos · joined {date}

### Prediction (SCAMPER said)
{market/angle · engine · stake · lifecycle/supply · formula · runway · tier}

### Reality (top videos)
{ranked view distribution; each winner's angle + stake}
View concentration: top 2 = {X}% of all views.

### Scorecard
| Axis | Predicted | Actual | Verdict | Confidence | Confounds |
| Format | ... | ... | CONFIRMED/VIOLATED/NEW | ... | ... |
| Market / angle | | | | | |
| Stake type | | | | | |
| Title formula | | | | | |
| Runway / depth | | | | | |

### Lessons routed
- CHANNEL-SPECIFIC -> {notes update}
- PROMOTION CANDIDATE (2+ niches, HIGH) -> {proposed rule edit}
- FLAGGED (1 channel / MEDIUM-LOW) -> {watch list, not encoded}

### Channel actions (now)
1. ...

### Needs private analytics to settle
- ...
```

## When things go wrong
- A data tool fails or is rate-limited: try the other (Algrow channel videos <-> live uploads tab <->
  `get_youtube_video_data`); view counts are obtainable somewhere. Say which source you used.
- No paper trail: blind mode, flagged. Never invent the prediction you are grading.
- One channel, a tempting big conclusion: resist. Route to FLAGGED until a second niche confirms, and say you
  are holding it.

## Not in the app yet
- The channel owner's private YouTube analytics (retention curves, CTR, subscriber conversion, traffic
  sources, demographics). Findings that need them are marked `needs-analytics`.
- Editing the built-in `scamper` rules from a lesson: promoted rules live in the workspace's
  `scamper/_lessons.md` until someone folds them into the skill.
