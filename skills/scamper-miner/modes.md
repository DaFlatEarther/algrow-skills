# Miner modes: PERENNIAL, RELIC and the LIBRARY source

## PERENNIAL mode: find the UPGRADE opening, not a hidden gem (`brain-20-perennial-concentration.md`)
This mode inverts the engine. It takes a proven perennial well the user already believes in ("Amish
self-sufficiency", "true crime", "ancient mystery", "royal history") and answers: given the audience is always
there, what is the FORMAT / PACKAGING upgrade opening, and who do we out-package to take it? Saturation is the
premise, not a disqualifier. Needs the well; if missing, ask (in the plan gate). Never cold-start it.

Still applies: ledger load (SKILL.md Step 1.2), the plan gate, the brain reads, Step 7 persistence and
dashboards. Replaced: split, seed derivation, Gem Band, Waves 1–2 as below.

1. **Confirm the well is perennial** (`brain-20` + `brain-18-topic-runway.md`): a perpetually revivable
   audience? a replenishing, effectively infinite idea well? milked and revived before? If it is really a fad or
   a low-TAM scrap, say so and stop: don't spend a full wave on a well that fails this.
2. **Wave 1, incumbent census** (one sub-agent per sub-lane of the well, 5 at a time). Instead of hunting gems,
   each maps who occupies the well now: the top dedicated channels of ANY size (giants included; no sub
   ceiling), with production tier, packaging quality and footage approach, sorted into `best-in-class`
   (out-package targets) vs `mediocre / AI slop / footage-starved` (displace targets). Also: the well's live
   demand freshness and the current title and thumbnail conventions. Tools: `search_channels` (`q` = sub-lane,
   `sort: views_desc` and `recent_outlier_desc`), `youtube_search` `type: channel`, `search_viral_videos`
   (recent window), `view_thumbnails` for packaging, `get_video_frames` for production tier. Dedup against the
   ledger still applies, but giants are in scope as reference, not skipped.
3. **Name the upgrade opening** (main session, the four brain-20 axes). The single most beatable axis:
   **packaging** (titles and thumbnails lazy across the lane), **format** (no one uses a realistic AI avatar or
   a fresher delivery), **quality** (incumbents are low-production) or **sustainability** (footage-starved lane
   → high-realism AI b-roll wins). Usually one is clearly open.
4. **Wave 2, upgrade-thesis stress test** (1–3 sub-agents). For the chosen axis, adversarially: is the opening
   real (are incumbents genuinely beatable on it)? is demand live? can WE execute the upgrade? is there a
   flooding-velocity race (`brain-10-supply-gap.md`)? Output go / no-go on the thesis, not PURSUE / ARCHIVE on
   one channel.
5. **Output a format-upgrade brief:** well → confirmed perennial → upgrade axis → incumbents to out-package →
   launch thesis (format + packaging) → demand / velocity read. Hand off to scamper-fuse (it leads with the
   perennial market) or scamper-generate (it seeds `[perennial-upgrade]` benchmarks), not scamper-analyze.
   Still write the incumbents to the ledger (verdict `perennial-incumbent`, the upgrade note as the hook) so the
   census compounds. Run folder theme `perennial-{well}`; outcome `go` or `nogo`.

Suspended in this mode: the sub ceiling, the ratio floor, the discovery-cost and non-obviousness gates. You
WANT to see the giants: they are the bar. The edge is the upgrade, not the obscurity.

## RELIC mode: temporal arbitrage on forgotten outlier VIDEOS
The other modes hunt channels; RELIC hunts videos, a class the channel modes can't return: an old
multi-million-view video on a huge ACTIVE channel fails both the sub ceiling and the dormancy test, yet its
demand is pre-paid and unserved.

**Canonical case (2026-07): "How to Pick a Sweet Watermelon".** 2:03 long, 16M views, 9 years old. Remade by
the Elias Yoder network at 18:53 with an Amish authority anchor and near-verbatim packaging (the macro shot and
"DO NOT BUY" kept pixel-close) → **4M views in one month.** The formula: era arbitrage (axis 12) × authority
anchor injection (axis 9) × register / length stretch (axis 11), with the validated packaging held constant.
The original's views ARE the demand proof: the highest evidence-density find class the miner produces.

Gem Band suspended (the video is the asset; a 10M-sub channel's forgotten relic is as mineable as a dead
channel's). Map / ledger load, plan gate, brain reads and Step 7 persistence still apply. Seeds derive as in
open-search mode (frontier tiles or the user's seed): relics live in topic territory too.

1. **Relic Band** (replaces the Gem Band): age ≥ 4–5 years · peak views ≥ 1M (tunable, scale to the niche) ·
   dated production (short, ≤ ~5 min; old packaging; low-effort era) · topic still evergreen-plausible (a
   how-to, curiosity or decoder subject, not news).
2. **Wave 1, relic surfacing** (one sub-agent per seed, 4–6 phrasings each):
   - `youtube_search` (Algrow MCP) with the phrasing, `type: video`, `sort_by: view_count` (try `duration:
     short` and `medium` too): the main source, because short dated videos aren't in Algrow's long-form
     database. Keep rows with views ≥ the bar and a published date ≥ 4–5 years ago.
   - `search_viral_videos` with `search` = the phrasing, `uploaded_within_days: 4000`, `sort_by: views`,
     `min_video_views: 1000000`, then keep rows uploaded ≥ ~1600 days ago (long relics only).
   - Per relic: title · video_id · views · published · runtime · channel (+ subs, active or dead, incidental) ·
     topic · the mini axis vector of the ORIGINAL (Wave 1 action G) · why it reads dated (one phrase). Skip
     video_ids already in the ledger.
3. **Rank** (replaces the conviction score): **view mass × age × remake-absence signal × evergreen
   plausibility**, with the trigger and precedent factors applied as in Step 5 once Wave 2 returns. No
   outlier-to-size math, no sub ceiling, no discovery-cost gate.
4. **Wave 2, the remake-gap check** (one sub-agent per top relic; the decisive pass):
   - **Assume it EXISTS (the hard law).** Never call the remake lane empty off one search. Probe 2–3 layers:
     same-title and alternative-title phrasings, geographic variants, native-language equivalents, and the
     topic's modern head terms sorted by recency (`youtube_search` `sort_by: upload_date`,
     `find_similar_title_formats` on the relic). A found remake is not a kill: record its scale, quality and
     recency. A mediocre remake pulling views is itself upgrade evidence (`brain-20`).
   - **Original-status autopsy:** why was it never re-served (creator moved on, channel pivoted or died, format
     aged out, topic looked "done")? Is the original STILL pulling views (`get_youtube_video_data` now vs. its
     age; `get_video_daily_views` (Algrow MCP) when tracked)? A relic that still ranks = live demand.
   - **Trigger hypothesis** (Wave 2 check 7, unchanged): comments on the ORIGINAL; the trigger that pulled 16M
     then is what the remake must keep.
   - **Stretch feasibility:** can 2–5 minutes of material honestly carry 15–20 (the monetizable band)? What
     fills the gap: more examples, story, testing, the anchor's world? The footage gate applies to the REMAKE's
     production tier.
   - **Axis-stack suggestion** (the Yoder formula; flags, not verdicts): which 1–3 moves make the remake
     ownable: anchor injection (9), register / length (11), wrapper upgrade (1), culture / language port (8 /
     4)? Name what to hold constant: the validated packaging elements.
   - **Verdict:** REMAKE-OPEN / REMAKE-CONTESTED (who, how good) / REMAKE-TAKEN + the gap read (check 8). A
     taken relic is archived with the incumbent as the lead.
5. **Output the REMAKE SLATE** (THE READ, one line each): relic · proven views / age · trigger · remake status ·
   suggested stack → next: scamper-check on the relic topic (fast supply confirm), or scamper-analyze on the
   strongest incumbent remake if one exists. Ledger entries carry `mode: "relic"` + `video_id`, `peak_views`,
   `published` (relics are keyed by video; the channel is incidental). Save open relics with `save_video` to the
   Saved folder "SCAMPER: Miner relics".

## LIBRARY source: mine what you already have
Open search pushes into new territory but pays discovery lookups and walks into empty ground (one open run
burned a full daily lookup allowance on ~78 channels). The LIBRARY source makes your own collected channels the
map: surfacing costs no searching, so it surfaces hundreds. Use it once the library is worth mining; use open
search to grow it.

Replaces SKILL.md Step 1 items 3–4 (split and seed derivation). Ledger load and the Gem Band still apply.

1. **Build the candidate pool, no searching:**
   - `list_saved_channels` across folders (or one folder / lane): rows hold subscribers, average views, best
     outlier in 30 and 90 days, 24h/48h gains, latest upload. Compute **gem ratio = avg views ÷ subs** (skip
     rows with no subscriber count) and keep rows inside the Gem Band (ratio ≥ floor, subs between floor and
     ceiling). `latest_upload` pre-sorts DORMANT (old) from LIVE (recent).
   - The ledger's own `long-tail` and `archived:*` entries (`map.md`) whose situation may have changed.
   - A tagged swipe list the user provides (a CSV or table with niche, style, success rating, views): keep
     success in (Legendary, Really Good) and rank by the **build-fit score: engine fit × 3 + buildability × 3 +
     success × 2 + ease**, so buildable, on-engine formats float up.
   - Tiebreaker: real momentum (24h/48h gains, or `get_channel_growth` climb rate) where Algrow tracks it.
2. **Lane filter:** the leftover words of the request ("maritime", "crime", "psychology") filter by folder,
   niche, topics or name. Otherwise the whole library.
3. **Dedup** against the ledger and the portfolio, as in open search. Net-new only.
4. **Rank and cut:** gem ratio (or build-fit for swipe rows; momentum breaks ties) → the top ~30–50 → split
   into ~5–8 lane buckets tagged `lib:<lane>`. Each bucket plays the role of a seed so Wave 1 can run in
   parallel; Wave 1 VERIFIES the supplied candidates instead of searching (`waves.md`).
5. **Map:** the territory tiles don't apply to a library run. Still append every channel to the ledger, and
   report **library coverage** = distinct library channels ever surfaced ÷ library total, so your own map
   visibly fills in. When coverage nears 100% (one run reached 495 of 499), library mining yields almost
   nothing until the library grows: say so and suggest open search.
6. If the Gem Band returns 0 net-new, say so and offer to loosen the sub floor (one run had to drop it to 250
   to find any signal at all; expect micro-channels that mostly fail the flooding gate).
