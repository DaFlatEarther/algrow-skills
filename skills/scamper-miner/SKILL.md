---
name: scamper-miner
description: The discovery engine at the front of the SCAMPER workshop. It mines YouTube for opportunities you haven't found yet (dead channels whose demand is still live, small channels with a fresh uncloned breakout, upgrade openings in a proven evergreen niche, and forgotten multi-million-view videos nobody remade), ranks them by outlier-to-size ratio, stress-tests the best and hands a short list to scamper-analyze. Use it when you have no target channel yet, are tired of niche research by hand, or want new ground explored.
---

# SCAMPER Miner (Turn 0)

Every other SCAMPER skill assumes you already have a target. scamper-analyze needs a channel in hand. The
miner is the missing front of the funnel: it does the niche research and produces the targets that
scamper-analyze then takes apart. It hunts; scamper-analyze autopsies what it finds.

Docs next to this file:
- `waves.md`: the two sub-agent briefs (Wave 1 surface and filter, Wave 2 adversarial assessment), word for word.
- `modes.md`: PERENNIAL mode, RELIC mode and the LIBRARY source (mine what you already saved).
- `map.md`: the persistent map (seen-channel ledger, territory tiles, depth dial, explore/exploit split,
  cooldowns, exhaustion), the Inspiration Archive, the dashboards and the run-folder naming.

Tools: the scamper skill's `tools.md` (jobs 1, 2, 3, 6, 7, 12, 15, 16, 18, 19). Brain rules it loads live in
the scamper skill (`brain-09-demand-validation.md`, `brain-10-supply-gap.md`, `brain-11-breakout-signal.md`,
`brain-13-lifecycle-awareness.md`, `brain-15-scope-and-routing.md`, `brain-16-adjacency-and-viability.md`,
`brain-17-angle-isolation.md`, `brain-18-topic-runway.md`, `brain-19-bend-lineage.md`,
`brain-20-perennial-concentration.md`, `brain-22-bend-axis-grid.md`, `brain-23-benchmark-contract.md`,
`brain-24-three-altitude-readability.md`, plus `ref-markets.md`).

## The modes
- **DORMANT**: revive and leverage. Channels that used to pull big views but stopped uploading 12–24+ months
  ago. The dead channel is a **treasure map, not the treasure**: it proves demand existed then; the job is to
  confirm demand is live now and repackage the proven angle with modern production.
- **LIVE-GEM**: fresh niche research. Small channels with a recent breakout outlier that nobody has cloned yet.
- **PERENNIAL** (`modes.md`): given a proven evergreen well, find the format or packaging upgrade opening and
  the incumbents to out-package. Not a hidden-gem hunt.
- **RELIC** (`modes.md`): temporal arbitrage. Forgotten outlier VIDEOS: years old, millions of views, zero
  remakes. The remake slate.

Default: DORMANT + LIVE-GEM together.

## Principle 1: never rank by raw views
Raw views track channel size, and size tracks "obvious, everyone already sees it". Rank by **outlier-to-size
ratio**.

> A 30K-sub channel with a 2M-view video is a ~60× signal: the FORMAT is carrying it, not the brand. That is
> cloneable, and almost nobody has noticed.
> A 5M-sub channel with a 2M-view video is a ~0.4× signal: a big brand being big. Same views, opposite value.

The ratio is enforced as a **hard pre-filter** (the Hidden Gem Band, Step 1) applied BEFORE ranking, so huge
obvious channels are out by construction, not by vibe.

## Principle 2: perennial concentration, don't chase scraps (`brain-20-perennial-concentration.md`)
A high ratio on a tiny channel in a low-TAM, viral-right-now niche is often a **scrap**: finite idea well, low
ceiling, easily copied. The bigger opportunity is a **perennial high-TAM well** (the audience is always there
and keeps being revived) entered with a new FORMAT / PACKAGING / QUALITY / SUSTAINABILITY upgrade.
1. **In a perennial well, saturation flips from red to green.** Prior milking is proof of perpetual demand.
   `saturated` / `ai-occupied-lane` / `stale-format` stop being automatic archive tags when the well is
   perennial AND a clear upgrade path exists. The supply question becomes "is there a beatable incumbent + an
   upgrade I can execute?", not "is the lane empty?". (Eli Yoder repackaged a milked Amish niche and banked;
   Elias Yoder beat it a week later with a realistic AI-avatar format that also solved the footage problem.)
2. **"It only has to work once", aimed at high TAM.** A win in a perennial well milks and scales for months;
   the same win in a scrap does not. Weight TAM and scale ceiling explicitly; don't punish a candidate for
   being obvious when the well is perpetual and an upgrade is open.

The two principles work together: the Gem Band still excludes "huge brand being big", and perennial
concentration rescues the proven-but-crowded wells a pure hidden-gem lens would wrongly archive.

## Principle 3: pursue or archive, never kill
A channel that fails a check is **archived for inspiration with an opportunity tag**, never discarded. The
failure reason is usually the lead: AI-slop owns the lane = whitespace for a real-production entrant;
copyright trap = demand is proven, find clean footage; saturated = hunt the open sub-angle; single video =
a content idea for an existing channel. The archive compounds across runs into a niche/channel database you
mine instead of researching cold (`map.md`).

## Principle 4: the miner remembers (`map.md`)
Every channel ever surfaced is in a seen-ledger and never re-dug; territory tiles track what was swept, how
deep and when; seed choice pushes into new fog. Swept ground regenerates (new dormancies, new breakouts), so
tiles cool down for 30 days and become eligible again.

## Talking to the user
- Plain, short, same language as the user. No tool names or file paths in chat.
- **One question round only: the plan gate (Step 2).** Show the seeds (veins), mode and gates; the user says
  yes or edits. Nothing is spent on sub-agents before that.
- Say the expected time with the plan (two waves of sub-agents; give your own estimate from the seed count),
  then one line per stage ("Wave 1 done: 14 survivors from 6 seeds. Next: stress-testing the top 7.").
- Results follow THE READ format (Step 7): one screen, everything else in the files and dashboards.
- Fix tool failures yourself (`tools.md`, "When a tool fails"); report only what the user can act on.

## What the user's message means
| They write | It means |
|---|---|
| nothing / "find me something" | autonomous: DORMANT + LIVE-GEM, seeds derived from the map |
| a direction ("cold-war engineering", "folk medicine", "abandoned places") | a seed: both modes, focused there. A seed is a direction, not a keyword or a channel |
| "dormant" / "dead channels" (+ seed) | DORMANT only |
| "live" / "small channels blowing up" (+ seed) | LIVE-GEM only |
| "perennial <well>", "upgrade opening in true crime" | PERENNIAL (`modes.md`); needs the well, ask if missing |
| "relic", "old viral videos nobody remade" (+ seed) | RELIC (`modes.md`) |
| "from my saved channels", "mine my library" (+ lane) | LIBRARY source (`modes.md`): the leftover words are a lane filter |
| "explorer" / "balanced" / "prospector" | force the explore/exploit split (`map.md`) |
| "deep" / "shallow" | force first-visit depth |
| "show the map" | render the coverage map only, no mining (`map.md`) |
| "show the archive" (+ search) | render the Inspiration Archive, optionally filtered, no mining |

Order and case don't matter.

## The flow

### Step 1. Parse, load the map, pick the split, derive seeds, set the Gem Band (main session)
1. Parse source (open search by default, or LIBRARY), mode, split, depth, map/archive requests, seed.
   - PERENNIAL: load the ledger (item 2), then follow `modes.md`; the Gem Band is suspended.
   - RELIC: seeds derive normally (items 3–4); item 5 is replaced by the Relic Band (`modes.md`).
   - LIBRARY: skip items 3–4 and follow `modes.md`; items 2 and 5 still apply.
   - Map or archive only: render it (`map.md`), show it, stop.
2. **Load the map state** (`map.md`): `scamper/_mining/_map/territory-map.json` and `seen-channels.json` in the
   workspace. Missing: bootstrap (never abort over a missing map). Compute coverage %, apply the 30-day
   cooldown (90 for exhausted tiles).
3. **Pick the split** (`map.md`): forced, or adaptive by coverage: <25% Explorer 70/20/10, 25–60% Balanced
   50/35/15, >60% Prospector 30/60/10 (new-ground / re-sweep / wildcard).
4. **Derive 6–8 seed territories.**
   - **A seed was given:** it anchors the run. Expand it into 4–6 sub-seed phrasings + 2 second-order adjacency
     leaps (the squirrel rule, `brain-16-adjacency-and-viability.md`), tag the tile(s) it touches. No budget
     split: the user is steering by hand. Honour `deep`; otherwise first visit = shallow.
   - **Cold start:** allocate by the split (`map.md`): frontier tiles next to explored ground (+ one adjacency
     leap each), cooled tiles oldest first (fertile shallow tiles escalate to deep), one far wildcard.
   - **Seeds are narrow VEINS, not category wells.** A broad markets-grid cell ("Personal Finance",
     "Productivity", "Van Life") drains to the same saturated incumbents every miner already hit: same wells,
     same bottoms, same channels. Generate specific sub-niche veins, often off-grid crosses the grid doesn't
     even contain: "corporate-death autopsies of obscure bankruptcies", "industrial/process-safety disasters",
     "wilderness vanishings", "cults decoded", "cartographic mysteries / phantom islands", "forensic
     toxicology", "forgotten-inventor / stolen-patent vindication". Tag off-grid veins in `discovered_tiles`.
     Assume the real gem is a really sub-niche thing.
   - Phrase every seed as a semantic direction, never a head keyword (head terms surface obvious giants: the
     discovery-cost trap).
   - Tag each seed with its tile id and role (`new-ground` / `re-sweep` / `wildcard` / `user-seed`).
5. **Set the Hidden Gem Band** (defaults, tunable; honour any size preference the user named):

| Gate | DORMANT | LIVE-GEM | Why |
|---|---|---|---|
| Outlier ratio floor (peak views ÷ subs, or peak ÷ channel median) | ≥ 8× | ≥ 10× | the format is carrying it, not the brand |
| Subscriber ceiling | ≤ ~1M, sweet spot 5K–500K | ≤ ~500K, sweet spot 2K–200K | above = obvious to everyone |
| Subscriber floor | ≥ ~3K (had real traction) | ≥ ~1K | below = never proved it worked |
| Recency | newest upload before the ~18–24 month cutoff | breakout video within the last ~120 days | defines the play |
| Discovery cost | not on page 1 of the seed's head-term search | same | page 1 = obvious by definition |

### Step 2. The plan gate (cost gate, main session)
Show this and wait for "yes" or edits. Spawn nothing before approval.

```
Mining plan
- Mode: {both / dormant / live / perennial / relic}
- Source: {open search / your saved library: lane {lane | everything}, {P} candidates pre-selected}
- Map coverage: {C}% unlocked ({U} of {T} tiles) → split {Explorer/Balanced/Prospector (a/b/c)} {adaptive | forced}
- First-visit depth: {shallow-first | deep} · re-sweep cooldown 30 days
- Seed veins ({N}), each with a one-line gem thesis:
  1. {vein} · tile {market/sub-niche or off-grid} · role {new-ground / re-sweep (cooled Nd) / wildcard / user-seed} · depth {shallow/deep}
     why gems could hide here: {one line}
- Hidden Gem Band: ratio ≥ {X}×, subs {floor}–{ceiling}, {recency}, discovery-cost filtered
- Already seen (skipped, no re-digging): {K} channels
- Cost: Wave 1 ~{N} sub-agents (5 at a time), Wave 2 ~6–8; ~{40–60 × N} research calls, almost all included
  in the plan; anything that spends credits (video analysis) is asked separately. Library source: surfacing is
  free (no searching), calls only for verification.
- Time: about {estimate}
Proceed? (yes, or edit the veins / split / thresholds)
```

### Step 3. Brain rules (read at the point of use, not before Wave 1)
They drive Step 5 scoring and Step 7 aggregation, which happen after Wave 1 returns; carrying them through
the wait is dead weight. Reuse anything already read this session. Load all of them when scoring (a deferral,
not a cut): `brain-11-breakout-signal.md`, `brain-13-lifecycle-awareness.md`, `brain-15-scope-and-routing.md`
(Shorts exclusion A3, recency weighting A4), `brain-16-adjacency-and-viability.md` (squirrel rule,
obvious/creative axis, channel depth), `brain-17-angle-isolation.md` (the ANGLE + latent belief, not the back
catalogue), `brain-18-topic-runway.md` (footage gate, AI b-roll exit, milk-forever depth),
`brain-20-perennial-concentration.md` (drives Step 5 and Check 0), the scamper skill's `tools.md`.

### Step 4. Wave 1: surface and filter
One sub-agent (Agent tool) per seed, up to 5 in parallel, with the Wave 1 brief from `waves.md` filled in
(seed, tile, role, depth, mode, Gem Band, portfolio exclusions, the seen-ids for that tile). Each returns up to
10 survivors with raw data and a COVERAGE line.

### Step 5. Merge, dedupe, score, select (main session)
1. **Merge** all Wave 1 returns.
2. **Dedupe** by channel id across seeds, against the seen-ledger and against the portfolio (existing
   `scamper/<Niche>/` working folders and `SCAMPER:` folders in the Saved library). A channel can surface
   from another seed's tile, so check again. Net-new only.
3. **Exhaustion per tile** ("is the hole dry?"): overlap = already_seen ÷ raw_unique from the COVERAGE line.
   Overlap > 0.70 and ≈0 new survivors → `exhausted` (benched 90 days). Overlap < 0.40 with healthy survivors →
   still fertile. Record `overlap_last` either way.
4. **Conviction score** (0–100, show the sub-scores in the shortlist file):

| Factor | Weight | Scores high when |
|---|---|---|
| Outlier ratio | 22 | higher ratio = the format is carrying it = more cloneable |
| Perennial TAM & well depth | 20 | perpetually revivable audience + replenishing idea well (`brain-18`, `brain-20`); high ceiling. Low-TAM viral-now scraps score LOW even at a high ratio |
| Live demand now | 17 | red-hot today, not faded |
| Packaging / format opening | 15 | an empty lane, OR (in a perennial well) a beatable incumbent + an executable upgrade: better packaging, new format, higher quality, a sustainability fix (AI b-roll solving footage). Saturation alone does not zero this when an upgrade path exists (`brain-10`, `brain-20`) |
| Trigger evidence | 10 | a named audience-side trigger with a verbatim quote (Wave 2 check 7) = evidence-hot and transferable; hypothesis only = mid; UNVERIFIED = low. Before Wave 2, score from comment signal already visible; refine after |
| Precedent | 6 | the candidate's bend class has documented dated lineage (`brain-19-bend-lineage.md`). No hit = 0, never faked |
| Footage runway | 6 | enough archival / B-roll / clips for 20–40 min docs, or a high-realism AI b-roll tier that passes the gate (`brain-18`); rough read |
| Non-obviousness | 4 | smaller subs + never page 1 + recent breakout or quiet death. Demoted on purpose: a perennial well need not be obscure to win |

5. **Precedent recall, one batch** (main session): for the top candidates, look up each distinct
   engine/trigger + subject space (one lookup per space, not per candidate) in the scamper skill's
   `brain-19-bend-lineage.md` and `ref-examples.md`, and in the ledger's own past `trig` / `gaps` entries
   (`map.md`). Matches feed the Precedent factor and the Wave 2 brief's PRECEDENT slot. No hit: factor 0, slot
   "none supplied". Never invent a lineage.
6. **Select the top ~6–8** for Wave 2. Everything below the cut is long-tail: archived (Step 7), never dropped.

### Step 6. Wave 2: adversarial assessment, PURSUE or ARCHIVE
**Early exit:** zero net-new survivors above the cut → skip Wave 2, go to Step 7, persist the swept tiles and
any long-tail, report 0 survivors. Never run the kill pass on an empty set.

Otherwise one sub-agent per top survivor, up to 5 in parallel, with the Wave 2 brief from `waves.md`. Default
skeptical: the first dormant run had **2 of 4 top picks fail on closer inspection** (a wildlife "caught on
camera" listicle channel was a copyright trap of reused clips; a tragic-hacker bio channel's demand had
migrated to villain / manhunt / corporate-breach stories), so every survivor is stress-tested before it earns
a PURSUE. Check 0 (perennial well) runs first and can turn `saturated` / `ai-occupied-lane` / `stale-format`
into PURSUE with the upgrade as the launch angle. Archive only if no upgrade path is visible, if the lane is
both crowded AND already excellently produced, or if flooding velocity (`brain-10-supply-gap.md`) means you'd
lose the race.

### Step 7. Persist, build the dashboards, present, hand off (main session)
1. **Apply verdicts.** PURSUE → ranked shortlist (re-rank with the refined inputs). ARCHIVE + long-tail → the
   Inspiration Archive with opportunity tag + inspiration hook.
2. **Update the map** (`map.md`): every surfaced channel into `seen-channels.json` (pursued, long-tail and
   archived, so none is re-dug); swept tiles in `territory-map.json` (open-search runs only); save PURSUE
   channels to the Saved folder "SCAMPER: Miner shortlist" and archived ones to "SCAMPER: Miner archive"
   (`save_channel`, `create_folder` if missing).
3. **Write `shortlist.md` always**, in the run folder `scamper/_mining/{YYYY-MM-DD}__{source-theme}__{outcome}/`
   (naming rules in `map.md`): ranked picks, sub-scores, per-pick demand / supply / footage / death lines,
   coverage numbers, discards with reasons, the archived list. **Only when there are survivors**, write
   `mining-dashboard.html` there and show it with `show_visual` (check with `preview_visual`). A 0-survivor run
   gets no dashboard; `shortlist.md` saying 0 survivors is the artifact.
4. **Re-render** `coverage-map.html` and `archive.html` under `_map/` (`map.md`).
5. **Present THE READ only** (`brain-24-three-altitude-readability.md`, hard cap one screen). No coverage
   walls, sub-score tables, discard tallies or archive listings in chat; all of that is written to the files.

```
## THE READ — {mode} run, {date}
{1–3 plain sentences: what this run found and the single most interesting thing in it. e.g. "Swept 6
frontier tiles in machine-history fog. One genuine find: a dead 40K channel whose engineering-disaster angle
still pulls fresh demand with nobody serving it. Rest was flood traps."}

### WORTH YOUR EYES ({N})
1. **{Channel}** ({subs} · {ratio}×) — {angle in one phrase} · open because {one phrase} · {raid: move within
   ~N days / homestead} → next: scamper-analyze {handle}
2. ... (3–5 max, one line each; a caveat is ONE clause on its line)

Dashboard · map {C_after}% · archive {total} banked (+{n} this run, best lead: {one-phrase hook})
Full numbers and discards: shortlist.md
```
   If the user asks about a pick, answer from the data and point to the file; don't dump it.

**Boundary:** the miner STOPS at the ranked shortlist + the handoff. It never runs scamper-analyze by itself;
the user picks what goes forward, one survivor at a time. PERENNIAL mode hands off to scamper-fuse or
scamper-generate instead; RELIC to scamper-check or scamper-analyze (`modes.md`).

## Lessons from past runs (method, keep in mind while scoring)
- **An "open lane" found by outlier search is usually a lag artifact.** Three cold-start runs in mid-2026
  swept 24 tiles → 24 assessed top picks → exactly 1 PURSUE (an extinct-vehicle autopsy channel: real
  archival footage, no incumbent). By the time a lane is discoverable, one of these is usually true: an
  incumbent colonised it while the dormant gem slept; an AI-pipeline land rush is arriving in real time (8+
  clones; AI-fabricated "reveal" photos confirmed by video analysis; sub-1K swarms posting daily); the footage
  is rights-managed (extreme-sports disaster clips, scraped wildlife docs, litigious theme-park IP); or it was
  mislabeled (a "studio collapse doc" channel was a face-cam essayist; many "channels" are one viral lottery
  video).
- **Expect to mine angles, not acquire channels.** The real yield is the divergent identity-stake sub-angle
  inside each archived find, routed to scamper-fuse / scamper-generate as a bend cluster (examples that held:
  "human cost of the lone-genius hacker", "forbidden invention / vanished scientist", "MY country's looted
  masterpieces", "the mastery-is-the-trap engine ported off copyright-blocked climbing footage onto aviation /
  trades / diving", "honest real-photo forensic decode vs AI-fabricated reveal", "dead indie studio autopsy").
- **A genuine PURSUE needs the rare trifecta:** real-footage-legal AND no incumbent AND no active clone
  velocity. When Wave 1 surfaces a lone occupant of an open lane, distrust it and check clone velocity.
- **Perennial-good, format-bad.** A library-source run found 8 tiny recent breakouts in perpetual markets
  (boats, royals, sleep, BBQ, lawn care, regional mysteries) with live demand, and archived all 8 on the same
  gate: within ~60 days each breakout packaging had become a flood lane owned by automated pipelines (e.g. a
  "7 Levels of X" title shape owned by a 266K channel). Leads banked: herbal-sleep with an identity-stake
  angle; non-European dark royalty (Romanov, Habsburg, Ottoman, Thai, Saudi), far less clone-occupied.
- **Fast flood: never reason as if there is time.** The faceless cycle validates → floods → peaks → drains in
  days to ~2 weeks; copycats appear within 3–5 days of an outlier; only genuinely evergreen, high-TAM,
  quality-nourished niches last months. Measured clone latency (median days until a different channel posts
  the same theme, mid-2026): maritime mystery 12.2, engineering history 13.0, Amish 3.5; the fastest are
  same-day. So: windows are days to weeks; supply is read recency-weighted ("clones in the last 14 days", not
  total saturation); every PURSUE is a RAID (move in days, expect to rotate, speed to publish is the edge)
  unless proven a HOMESTEAD (a rare durable evergreen). The WELL is evergreen; the ANGLE inside it floods fast;
  a channel lasts by rotating angles inside a durable well. Give each PURSUE a "floods by ~N days" estimate.
- **Vein seeds beat category seeds.** Narrow veins surfaced 24 net-new channels and a clean PURSUE (a
  single-place archival map documentary) where category wells were dry; the veins that overlapped earlier runs
  returned only already-seen channels. The richest lead was again an angle (black-erased invention
  vindication), not a channel.
- **The Porsalin rule.** A channel surfaced as "ancient history" was really an internet-drama documentary
  channel (its peak was a comedian documentary). Dormancy + one peak video don't tell you what a channel is
  about; read its catalogue before attaching a topic.
- Open search is expensive in daily lookups (one early run burned a full daily lookup allowance surfacing ~78
  channels). Once you have a library worth mining, the LIBRARY source surfaces hundreds for free.
- Thresholds here are tunable defaults, not laws.

## When things go wrong
| Situation | Do |
|---|---|
| Seed too vague to derive sub-queries | ask for one rough direction (in the plan gate), or fall back to a pure cold start |
| Wave 1 returns 0 survivors for a seed | report it; offer to loosen the ratio floor or raise the sub ceiling for that seed only |
| A handle resolves to the wrong or an ambiguous channel | use channel ids (UC...); check name, size and topic (`tools.md`, Traps); Wave 2 check 1 verifies the catalogue before any topic is trusted |
| Thumbnails / frames can't be viewed in Wave 2 | catalogue and supply checks drop to LOW confidence; flag every survivor `visual-unverified`; offer to re-run the kill pass later |
| Lookups or credits run out mid-wave | `tools.md` failover; present partial results labeled partial; still persist the map and ledger for the tiles that finished |
| Candidate already in the portfolio or ledger | drop silently in dedupe |
| `_map/` files missing or broken | rebuild (`map.md`); if the Saved folders "SCAMPER: Miner shortlist / archive" exist, re-seed the ledger from them. Never abort |
| Map fully explored / no eligible tiles | say so; re-sweep the oldest cooled tiles (Prospector) and suggest a manual vein to open new fog |

## What the miner does NOT do
- Rank by raw views: only outlier-to-size ratio.
- Surface obvious giants (the Gem Band), but it doesn't punish "obvious" in a perennial well with an open
  upgrade path.
- Trust a surfaced video's topic: it verifies the catalogue (Porsalin rule).
- Count Shorts as proof or saturation: demand signal only (`brain-15-scope-and-routing.md` A3).
- Keep a dormant pick on demand that existed then: it reconciles demand NOW.
- Auto-run scamper-analyze.
- Kill or discard channels: non-fits are archived with an opportunity tag.
- Auto-archive saturation in a perennial well with an executable upgrade path (Check 0 → PURSUE).
- Re-dig seen channels, wander back into swept fog, or treat a swept tile as done forever (30-day cooldown;
  fertile tiles escalate to a deep re-sweep).
- Guess axis labels or triggers: Wave 1's mini vector uses only evidence in hand (omitted = PENDING); Wave 2's
  trigger needs a verbatim quote or says UNVERIFIED; precedent only from real recall.
- Verify the gaps it flags: gap flags are proto-benchmarks (`brain-23-benchmark-contract.md`); verification is
  scamper-check, scamper-validate or fuse → generate. The assume-it-EXISTS law applies before any gap is
  called empty.
- Apply the Gem Band in RELIC mode.

## Not in the app yet
- Comments on any chosen video (Wave 2 check 7, relic trigger). Only an Ideas run's `comments` table
  (`ideation_start` on the candidate's channel, accounts with Ideas) has them; otherwise the trigger is
  UNVERIFIED unless the transcript or description shows it.
- A search for old videos only ("uploaded more than N days ago"): `search_viral_videos` only limits the newest
  date, so old outliers are found by sorting by views over any time and filtering the upload dates yourself.
- Algrow's viral database holds long-form videos of 8+ minutes only, so short dated relics (2–5 min) come only
  from `youtube_search`.
- A local candidate database with a measured clone-latency ("flood clock") per niche refreshed on a timer;
  estimate clone latency by hand from same-theme upload dates (`waves.md`, check 4).
