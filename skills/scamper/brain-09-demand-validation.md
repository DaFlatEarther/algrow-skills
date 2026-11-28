# Brain Rule #9: DEMAND VALIDATION IS MANDATORY

Before proposing ANY bend, find **proof of demand**: at least one existing video (ideally several) with strong
views in that target market/angle. This is the SOM (Serviceable Obtainable Market) check.

- **Recent video with high views** = strongest signal (validated + currently in demand).
- **Old video with insane views** = still valid (proven demand, possibly underserved now).
- **No existing video anywhere** = DO NOT BEND THERE. No proof of audience.

A bend without a validation reference is a guess, not a strategy.

## How to find validation videos (tools.md jobs 7, 8, 9, 13)

- `search_viral_videos` with the bend's own words as `search` (plus `niche`, `uploaded_within_days`,
  `min_outlier_score`, `max_subs` as needed): the main demand probe.
- `youtube_search` (Algrow MCP, load with ToolSearch) with `sort_by: view_count` and a `published_within_days`
  window: live YouTube, a different index from Algrow's.
- `find_similar_title_formats` with the bent title: the same title shape in other markets.
- `search_channels` with `q` = the topic, to see which channels carry it.
- Web search for anything outside YouTube's numbers (news, edge cases).

Search with the titles the bent channel would actually publish (the source's title templates applied to the new
market), not with a description of the format. See `brain-10-supply-gap.md` for why.

**Read "recent" on today's clock.** A topic can now be validated, flooded, peaked and drained in days to about
two weeks; copycats appear within 3-5 days of an outlier. "Recent demand" means the last days-to-weeks (start
with `uploaded_within_days: 30`), not the last year. A big video from months ago proves the audience exists, not
that the lane is still open.

**Language bend validation override:** for language bends, all demand validation runs IN THE TARGET LANGUAGE,
not English. Keyword searches (`search_viral_videos`, `search_channels` with the `languages` filter,
`youtube_search`) use target-language terms. An empty demand signal in English does NOT mean the target language
is empty. See `brain-10-supply-gap.md` for the matching supply-side override.

## Assume it exists, and validate in thematic order

**Assume the content HAS been done.** Never call a lane empty from a shallow look. Hunt across geography, the
NATIVE language, and ALTERNATE title formats (the same format renames itself: "brands to avoid" / "I
investigated" / "worst to best" / "never buy") for 2-3 layers before calling it empty. Proven on a food-exposé
niche: Australia, Germany and France all read "empty" on a shallow US-only pull but were actually CROWDED with
native-language catalogues (including a 1M-view French hit); only Canada was genuinely open. Operators already
dub the SAME format across languages, so incumbents are actively colonizing the language axis.

**Order candidates by thematic proximity to the seed and validate CLOSEST FIRST.**
- **Language / location ladder (fixed, every time):** US (source) → **Tier 1**, the obvious English 1:1 markets:
  UK, Canada, Australia (+ Ireland, New Zealand) → **Tier 2**, high-RPM Europe ranked by RPM: Germany, France,
  then other Western/Northern European markets → **Tier 3**, everything else (flag it, don't default to it;
  respect the forbidden list in `brain-14-cultural-familiarity.md`).
- **Community / culture / religion / lifestyle (dynamic, seed-driven):** rank each candidate by thematic
  proximity = trigger/engine resonance × does that group already consume this niche × size/RPM. "Closeness" means
  thematic FIT to the engine, not raw demographic size.

**The caveat (load-bearing):** proximity ranks the QUEUE, not the verdict. The most obvious rung is usually the
MOST crowded (everyone found it first); the open gap is often ONE rung out. Keep validating down the ladder; don't
stop at the first crowded rung, and don't assume the closest lane wins. A great bend = HIGH proximity AND OPEN
occupancy, never proximity alone. (In the food-exposé case, Australia was the obvious rung and was saturated;
Canada, one rung out, was the opening.)

## Stake type: not all demand is equal (calibrated on shipped channels, 2026-06-04)

A validation video's view count tells you a topic gets **views**. It does NOT tell you whether that topic builds a
**channel**. Two shipped channels proved the gap is large enough to decide whether a channel lives or dies. *Both
passed demand and supply validation cleanly and still bent toward the wrong market:*

- **A DNA-reveal documentary channel:** the SCAMPER-selected market, *royal/aristocrat DNA*, had massive
  validated demand (Habsburg 3.2M, Richard III 1.7M) and an empty supply lane. Both gates passed. Shipped, the
  royal videos drew **827-5.7K** (the locked Habsburg pilot: 827). The *same channel, same format, same
  production*, aimed at *Black-American ancestry DNA*, drew **46K-81K**, about 97% of all channel views. Identity
  beat curiosity by **14-98×**.
- **A shipwreck documentary channel:** its two channel-carrying hits were the **highest identity-stake** topics
  (SS Richard Montgomery, a live UK threat: 320K; IJN Akagi / Pearl Harbor: 140K = 83% of all channel views).
  Low-identity wrecks with comparable topic demand (Bismarck, USS Saratoga) drew 200-2.4K.

**The rule:** at validation time, classify the *stake* a topic taps, not just its views:

- **Identity stake**: "this is MINE". My ancestry, my country's Navy, my coast, my war dead, my faith, my
  people's erased history. Viewers subscribe and finish 30-minute docs because the subject *is them*.
  **Sustains a channel.**
- **Curiosity stake**: "this is interesting". A fascinating but *external* subject. Produces one-off viral
  videos; weak subscription and retention. Usually **video-viable but channel-risky** (Part C of
  `brain-16-adjacency-and-viability.md`).

Two topics with identical validation-video views are **not** equal demand if one is identity and one is
curiosity. **Weight identity-stake topics up; flag curiosity-only topics as channel-risky even when a big proof
video exists.** The strongest channels are built on the subject the audience experiences as *theirs*.

This is the demand-side companion to `brain-17-angle-isolation.md` (which isolates the divergent *angle* after
the fact), but it fires earlier, at the validation gate, on the *topic's stake type*. Rule #17 was
reverse-engineered from the DNA channel's pivot; this promotes the same lesson into the standing
demand-validation test, now that it has generalized across two unrelated niches.

## See also
- `brain-00-the-seven-lenses.md`: every lens output enters the validation pipeline; demand is the first hard gate
- `brain-10-supply-gap.md`: demand alone is insufficient; demand × empty supply = brilliance
- `brain-11-breakout-signal.md`: the strongest demand signal is a multi-channel breakout, not a single viral
  video
- `brain-13-lifecycle-awareness.md`: demand validation should ideally point to Breakout/Momentum stages, not
  Decline
