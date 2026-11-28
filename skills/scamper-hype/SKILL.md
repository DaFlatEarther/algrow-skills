---
name: scamper-hype
description: Optional SCAMPER overlay - find topics trending on YouTube right now that pour cleanly into a validated bend's format, to launch with momentum, each with a timing window (rising, peak, declining). Use after scamper-validate and before scamper-export when the user wants a launch-video recommendation.
---

# SCAMPER Hype: hype-injection scan (optional)

Hype injection is a **multiplier on top of any validated bend**, not a SCAMPER bend axis: same format, same
market, but launch with a topic that has algorithmic momentum right now. Proven effect: **5-100x on launch
videos** when the topic fits the format (the `scamper` skill's `brain-12-hype-injection.md`: one small channel's
evergreen videos drew 3-8K while its hype-injected ones in the same format drew 219K-457K; a bigger channel's
average of 60-156K jumped to 459K-1.4M on a hyped subject).

Optional. Pure evergreen is a valid strategy. Hype is an accelerant, never the foundation: a channel built only
on hype dies when the hype moves on.

Rules it reads (the `scamper` skill's docs, read with studio_skill): `brain-12-hype-injection.md`, `brain-13-lifecycle-awareness.md`,
`brain-02-emotional-engine.md`.

## Talking to the user
- Plain, short, friendly; no tool names. "Nothing fits right now" is a valid, useful answer.

## What the user's message means
| They write | It means |
|---|---|
| nothing | scan every validated bend in this chat |
| bend IDs (BM-2.1, BM-2.3) | only those |

No validated bends in the chat: "This needs validated bends: run scamper-generate, then scamper-validate, then
come back."

## The flow

### 1. Scan (one sub-agent for all bends)
Brief a sub-agent (Agent / Task tool) with the bend list:

> For each bend:
> 1. Take its format template and target market. A hype topic must fit BOTH.
> 2. Find what is trending now, in this order:
>    - `search_trending` for subjects (and title formats) in the bend's niche, rising first; or
>      `trending_subjects` (ToolSearch) with `niche` / `q`, `sort: "rising"`, and with `channel` set to the
>      source channel for "trending for this kind of channel".
>    - `search_viral_videos` (long-form) with the bend's precedent video as `video_url`, or a topic, with
>      `uploaded_within_days: 30`, sorted by outlier score or `gained_48h`.
>    - `trend_videos` (ToolSearch) on a promising subject: every video behind it and the views it gains each
>      day.
>    - Web search for current news stories, cultural moments and viral subjects not yet on YouTube.
> 3. For each candidate, judge:
>    - **Format fit**: write the working title with the topic poured into the bend's template. If it feels
>      forced, kill it.
>    - **Engine**: does the bend's emotional engine survive with this topic?
>    - **Timing window**: Rising / Peak / Declining, from the subject's day-by-day views and % change. Arriving
>      after the crest means competing with everyone who already covered it.
>    - **Differentiation**: many creators already covering it in this same format = the hype is claimed: kill.
> 4. Return 1-3 candidates per bend, or "NO HYPE FIT". One strong overlay beats five weak ones.
> Return under 500 words in the format below. If every trending source fails, say BLOCKED and return what you
> have.

```
## HYPE OVERLAYS
### Bend {id}: {working title}
**Candidate 1:** {topic}
- Title with the hype: "{title}"
- Timing: Rising / Peak / Declining (evidence: {views a day, % change})
- Format fit: ...
- Engine kept: yes/no + why
- How this take differs from others covering it: ...
## TIMING WARNINGS
- {bend + topic}: declining, ship now or skip
- {bend + topic}: peak, launch within 5 days
## NO-FIT BENDS
- {id}: no current topic fits the template cleanly
```

### 2. Show it
Present the overlays cleanly. Offer to save a promising subject (`save_subject`) so the user can watch it on
the Saved page. Close with:
```
These are optional launch-video picks. Choose the ones to include, or skip hype entirely.
Next: the session document (scamper-export), with or without these.
```

## What this skill does not do
- Check supply saturation the way `scamper-validate` does (hype is time-limited; it only checks that the topic
  isn't already claimed in this format).
- Guarantee a fit for every bend: some formats are too evergreen.
- Chase evergreen topics (that's `scamper-generate`) or replace the evergreen strategy.
