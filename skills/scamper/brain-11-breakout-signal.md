# Brain Rule #11: BREAKOUT SIGNAL DETECTION

A **breakout signal** is when multiple small channels (under 20K subs) independently produce outlier content (3x+
their normal performance) on the same specific topic. This is the strongest possible indicator that demand massively
exceeds supply.

**How to detect (tools.md jobs 3, 12):**
- `search_viral_videos` with the bend's target topic as `search`, `uploaded_within_days: 30`, `max_subs: 20000`
  (and `max_channel_age_days` for new channels), sorted by outlier score. It returns outlier-scored results
  directly, so you don't have to compute the ratios by hand.
- `search_channels` with `q` = the topic, `faceless: yes` and `max_subs`, sorted by `recent_outlier`.
- `search_trending` for rising subjects and formats; `channel_trends` (Algrow MCP) for growth-first browsing; on
  accounts with Ideas, an Ideas run's `breakouts`, `movers` and `small_hits` tables.
- Where a tool gives no outlier score, compute it: the video's views / the channel's median views of recent
  long-form uploads.
- Look for: 2+ channels under 20K subs getting 3x+ outlier scores on the same type of content.
- If found: this topic is in **Breakout** or early **Momentum** stage. Prioritize it heavily.

**Example:** TartariaCentral (7.3K subs) getting 74K views on "The REAL Purpose of Tartaria's Bells" (9.9x outlier)
+ Ageden Pro (19.6K subs) getting 79K on "The Bells They Took" (3.2x outlier) + Reality Shift (17.2K subs) getting
87K on "Tartarian Bell Alchemy" (13.6x outlier) = three independent channels all hitting outlier performance on
bells/frequency content = **breakout signal confirmed.**

**A breakout signal on a topic with no dominant channel is the highest-conviction bend possible.**

**Breakouts move fast.** Copycats appear within 3-5 days of an outlier, and validation → breakout → peak often takes
about two weeks, a month at most. Treat a breakout as a raid (move in days, expect to rotate) unless it is proven to
be a durable evergreen well. Before acting, check who else is arriving (supply velocity in `brain-10-supply-gap.md`):
in practice many live breakouts turn out to be AI template farms, copyright traps (rights-managed footage), or one
lottery video on a mislabeled channel. Verify each breakout channel visually (`view_thumbnails`) and through the
per-clone ID gate in `brain-10-supply-gap.md`.

## See also
- `brain-00-the-seven-lenses.md`: breakout signals are the strongest input to the Combine lens (especially Topic ×
  Current event)
- `brain-12-hype-injection.md`: the paired rule; hype is the multiplier you ride on top of a breakout signal
- `brain-13-lifecycle-awareness.md`: breakout IS a lifecycle stage; this rule defines how to detect entry into it
- `brain-09-demand-validation.md`: a breakout signal is the strongest demand-signal class
- `brain-10-supply-gap.md`: breakout + empty format lane = highest-conviction bend
