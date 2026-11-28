---
name: scamper-parasite
description: Precision cloning for a niche the user has already chosen - from 1-3 winning channels, extract the exact title formulas, thumbnail formula, topic clusters, emotional engine and audience signal from their outlier videos, then produce a 10-15 video slate that uses those formulas directly. No bending, no validation. Use when the user wants an execution-ready playbook from channels that are already winning; hands off to scamper-script-write.
---

# SCAMPER Parasite: precision cloning

The user already knows the niche. No benchmarks, no lifecycle analysis, no creative bends: the exact title
formulas, thumbnail patterns and topic angles that are producing outlier views, taken straight from channels
already winning, so the user can produce immediately.

It is a **parallel path**, not a workshop step. Use it when the niche is decided and the user wants
replication. Use the workshop (`scamper-analyze` -> `scamper-fuse` -> `scamper-generate`) to explore bends into
adjacent markets, lifecycle and positioning, or ideation before committing.

Output: one **Parasite Card** per channel + a **10-15 video content slate** + a **fast-start pick**.

## Talking to the user
- Plain, short, friendly; no tool names.
- One confirmation: the resolved channels (Step 1). It prevents silently researching the wrong channel.

## What the user's message means
- 1-3 targets: @handle, channel URL, UC id, or a video URL (its channel is used). More than 3: do 3, offer
  another run for the rest.

## The flow

### 1. Resolve and confirm every target (mandatory)
For each input, in parallel: `get_channel_about` (ToolSearch; resolve a handle with `resolve_handle` first) or
`get_youtube_video_data` on the URL: channel name, id, subscribers, latest video title. Show them all at once:
```
1. `{input}` -> **{name}** ({subs} subs) - latest: "{title}"
2. ...
Are these the channels you meant? Say "yes", or correct one (its UC id or link).
```
Wait for the yes. Skip this only when the input is already a UC id or a /channel/UC... URL.

### 2. One research sub-agent builds the Parasite Cards
Give ONE sub-agent (Agent / Task tool) the confirmed channels and this brief (it keeps raw data out of the
chat):

> For EACH channel, in order:
> 1. **Catalogue.** `get_channel_videos` (ToolSearch) with `sort: "popular"` (top performers) AND
>    `sort: "recent"` (recent breakouts), long-form only. Record title, video_id, views, upload date.
> 2. **Baseline and outliers.** Baseline = median views across all videos, excluding the top 2 and bottom 2.
>    Outlier = 3x the baseline or more. Rank by views; keep the top 8. (Algrow's outlier scores from
>    `search_viral_videos` with `channel_ids`, or `get_channel_title_formats`, can confirm.)
> 3. **Title formulas.** Turn each outlier title into a template with `[X]` slots; group titles sharing a
>    template. Per formula: the template (e.g. `[NUMBER] VANISHED [Topic] From the [Decade] That [Benefit]`),
>    which outliers use it, and the fill pattern (what goes in each slot across the outliers).
>    `get_channel_title_formats` (ToolSearch, `sort: "outlier_score"`) gives the channel's formats with their
>    outlier scores: use it to check your grouping.
> 4. **Topic clusters.** Group outliers by angle, name each cluster, rank by (a) number of outliers, (b) average
>    outlier multiple. The top cluster is the primary attack angle.
> 5. **Thumbnail formula (mandatory).** `view_thumbnails` on the outliers (and a few normal videos for
>    contrast). Look at: layout (text position, image type, colour treatment); text style (weight, caps or
>    title case, colour); face, archival images, illustration or graphics; any element that repeats across the
>    OUTLIER thumbnails specifically. Write it as one actionable sentence ("Dark-tinted archival photo, bold
>    white caps title in the top third, one yellow accent word on the shock hook").
> 6. **Emotional engine** from the outlier titles and thumbnails: morbid curiosity / empathy / fascination /
>    outrage / aspiration / fear / vindication / nostalgia. Primary + secondary if present.
> 7. **Comments on the #1 outlier.** `get_youtube_video_data` with the video URL, `include_comments: true`
>    (100 max): what people felt ("I had no idea", "my grandmother did this", "they lied to us"), what they ask
>    for more of, demographic hints (age, gender, location).
> Skip any step that fails (no credits, 404, unavailable), say which and why, don't retry.
> Return one card per channel, untruncated:
> ```
> ## PARASITE CARD - {channel} ({subs})
> ### Baseline
> - Median views: {N}   - Outliers (3x+): {N}
> ### Title formulas (by outlier count)
> **Formula A:** `{template}` - {N} videos, avg {X}x - fill: {slot: values ...}
> **Formula B:** ...
> ### Thumbnail formula
> {one actionable sentence}
> ### Topic clusters (ranked)
> 1. **{name}** - {N} outliers, avg {X}x - {the angle in one line}
> ### Emotional engine
> Primary: {..}  Secondary: {.. or N/A}
> ### Audience signal (top comments on #1 outlier)
> - Who: {..}  - What they felt: {..}  - What they want more of: {..}
> ```

An incomplete card: send the sub-agent back (SendMessage) to fill the missing fields before the slate.

### 3. The content slate (main chat)
10-15 ideas, each mapped to a proven formula:
- every title uses one extracted formula with NEW topic material in its slots;
- most ideas from the top cluster; at least 2 from the #2 cluster;
- with several channels, formulas that appear in BOTH get priority (cross-channel validation is a stronger
  signal);
- each idea: title, formula, which channel validated it, a one-line production note.
```
## CONTENT SLATE - ready to produce
Based on: {channels}   Primary formula: {A}   Primary cluster: {1}
| # | Title | Formula | Validated by | Production note |
| 1 | VANISHED Cleaning Tricks From the 1950s That Still Work Today | A | {channel} | direct topic swap: cleaning carries the same vindication engine as beauty |
**Fast-start pick:** #{N} - highest confidence, closest to the proven formula, lowest production risk.
```

### 4. Show and hand off
Show the cards and the slate. Offer to save the channels and their formats in the Saved library (`save_channel`,
`save_title_format` into a folder named after the niche) so the user can track them. Close with:
```
Next: pick a video from the slate and I'll write the script (scamper-script-write), or give me more channels
to widen the slate.
```

## When things go wrong
| Situation | Do |
|---|---|
| a channel is private / terminated | say so, skip it, carry on with the others |
| fewer than 10 videos | warn that the card will be thin; carry on |
| only one channel | carry on; formula confidence is single-source (no cross-channel check) |
