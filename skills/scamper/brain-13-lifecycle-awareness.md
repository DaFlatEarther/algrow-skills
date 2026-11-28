# Brain rule 13: format lifecycle awareness

Formats have lifecycles. The stage changes the strategy.

| Stage | Classic duration | What's happening | Strategy |
|---|---|---|---|
| **Validation** | ~2 weeks | 1-2 channels experimenting, it works | Very early, high risk / reward |
| **Breakout** | ~2 weeks | The algorithm gives views to EVERYONE because of a supply/demand gap | **Best time to enter** |
| **Momentum** | ~2 months | Competition increases, quality rises, audience still growing | Good entry, needs quality |
| **Peak Stability** | 3-18 months | Supply meets demand; you must outperform on quality or volume | Needs differentiation |
| **Decline** | 1-3 months | Demand drops, supply keeps growing, oversaturation | Avoid or exit |

Tag the lifecycle stage of every format you analyze. Breakout and Momentum formats get priority. Decline
formats get a warning flag.

## The clock is faster than the table (fast-flood doctrine, 2026-06-15)
The durations above are the classic ones and are now too slow for faceless / classic-YTA formats. With AI
production tools:
- Copycats appear within **3-5 days** of any outlier; the fastest are same-day.
- Validation -> Breakout -> Peak Stability is often **~2 weeks, a month at most**.
- Measured clone latency (median days from a video to the first same-theme video on a different channel,
  mid-2026): maritime mystery 12.2 d, engineering history 13.0 d, Amish 3.5 d.
- Only genuinely evergreen, high-TAM, quality-nourished niches hold for months or more.

How to use this:
1. **Never reason as if the user (or a channel) has time.** No "watch it for a week", "within 90 days of weekly
   posting" framings. Default windows are days to weeks; velocity windows are 48 h / 7 d; supply checks count
   "clones in the last 14 days", not total saturation.
2. **Raid by default.** Every opportunity is a RAID (move in days, expect to rotate, speed to publish is the
   edge) until it is proven a HOMESTEAD (a rare durable evergreen). Don't recommend a slow build in a
   fast-flood lane.
3. **The well is evergreen; the angle floods.** A channel's longevity comes from ROTATING angles inside a
   durable well (`brain-20-perennial-concentration.md`), not from one angle lasting.
4. **Measure the flood clock, don't assume it.** Take the lane's recent outliers (`search_viral_videos` with a
   short `uploaded_within_days`, `youtube_search` sorted by date), group same-theme titles, sort by publish
   date and note how many days until a different channel posted the same theme. Report the clock per well as a
   number. Predictions should name a short horizon ("flooded within N days", about 14-30 days, never 90).

## Lifecycle -> axis weighting (a generation prior, not a gate)
The source's lifecycle stage biases which bend moves are most fertile, so it tells the scamper-generate skill
where to spend extra generation budget:

| Source stage | Emphasize | Why |
|---|---|---|
| **Validation / Breakout / Momentum** | **Single-axis substitution moves** (Subject / Location / audience axes; the internal S/A heuristics) | The base format is alive and the window is open. Capture adjacent territory fast (swap the market, narrow the audience) before competitors claim it. |
| **Peak Stability / Decline** | **Cross-axis stacks + contrarian flips** (the expansion pass; internal C/R heuristics, e.g. axis 14 polarity) | The base format is tired; a straight substitution lands in a crowded lane. It needs a **structural mutation** (a cross-axis stack) or a **contrarian flip** (a polarity / Reverse-style move) to re-shock the algorithm. This rhymes with `brain-17-angle-isolation.md`, which also fires hardest on Peak / Decline: isolating a divergent angle is itself a C/R-flavoured move. |

**A soft default emphasis, NOT a hard gate.** A great single-axis substitution on a declining format is still
a great bend; a contrarian flip on a breakout format can still win. The weighting decides where to generate
MORE candidates, never what to forbid. When the scamper-analyze lifecycle verdict is in context,
scamper-generate reads it and shifts its per-axis depth.

## See also
- `brain-22-bend-axis-grid.md`: lifecycle stage weights which axis moves are worth pursuing (Breakout =
  aggressive; Decline = avoid).
- `brain-11-breakout-signal.md`: how the Breakout stage is detected.
- `brain-12-hype-injection.md`: hype topics have their own lifecycle, separate from the format's.
- `brain-09-demand-validation.md`: demand validation should target Breakout / Momentum, not Decline.
- `brain-10-supply-gap.md`: reading a supply gap depends on the stage (empty in Validation is not empty in
  Decline).
- `brain-16-adjacency-and-viability.md`: the obvious / creative axis is orthogonal to lifecycle; a Breakout
  format with an `[obvious]` open bend = act this week, with a `[creative]` open bend = durable.
- `brain-17-angle-isolation.md`: fires hardest on Peak Stability / Decline channels, whose deep modal
  catalogue everyone clones.
- `brain-21-format-gap-cartography.md`: the number of clones in a wrapper cell is that cell's lifecycle
  position.
