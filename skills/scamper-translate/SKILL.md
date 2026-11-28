---
name: scamper-translate
description: Explore language bends for the current SCAMPER source ("keep the format, change the language"). With no language it proposes a shortlist of candidate target languages with reasons; with one language it runs a full check - cultural familiarity of the visual style, in-language demand and supply, breakout signals and monetization - and returns KEEP, KEEP-WITH-ADAPTATION or KILL. One language at a time. Use after scamper-fuse, or on a language benchmark from scamper-generate.
---

# SCAMPER Translate: language bends (optional)

Language bends need different tooling from every other bend:
1. a **cultural familiarity check** (the `scamper` skill's `brain-14-cultural-familiarity.md`): not just "is there
   demand?" but "does the target culture consume this visual idiom at scale?";
2. **in-language searches**: English searches prove nothing about German, Japanese or Korean markets;
3. **per-language monetization checks**: assumed RPM tiers are hypotheses (a German check once found $3.6-5.7
   against an assumed $7-9).

So they live here, not in `scamper-generate` (which flags and ranks language benchmarks but never develops
them). A language benchmark from `scamper-generate` is a valid seed: its competition read and rank say which
language to run first.

Rules it reads (the `scamper` skill's docs, read with studio_skill): `brain-14-cultural-familiarity.md` (the core rule),
`brain-05-format-portability.md`, and for the full check `brain-09-demand-validation.md`, `brain-10-supply-gap.md`,
`brain-11-breakout-signal.md`, `ref-markets.md`.

## Talking to the user
- Plain, short, friendly; no tool names.
- One language per deep run. Several at once: "Let's do one at a time: which first?"

## What the user's message means
| They write | Mode |
|---|---|
| nothing | **Scout**: a shortlist, no tool calls |
| one language or ISO code (`german`, `de`, `ja`, `korean`) | **Deep**, route B |
| `uk`, `australia`, `canada` (or au / ca) | **Deep**, route A (light cosmetic) |
| any other language | rejected (route C), with the approved list |

## Needs
The FUSE artifact from `scamper-fuse` in the chat (Format != Market decomposition + trigger ledger); a legacy
decomposition is accepted with lower confidence. Missing: "This needs the format fingerprint: run
scamper-analyze then scamper-fuse first, or paste an existing FUSE artifact." No `scamper-generate` output is
needed.

## Approved targets
**Route A: English variants** (cosmetic adaptation, no deep familiarity check; they share enough media culture):
- **US** (the source, not a target)
- **UK**: British accent, £, ISA / SIPP / NHS / HMRC / Council Tax, "uni"
- **Australia**: Australian accent, AU$, superannuation / ATO / Centrelink / Medicare, "uni"
- **Canada**: subtle Canadian voice, CA$, RRSP / TFSA / CRA / CPP / EI, "university"

**Route B: foreign languages** (FULL familiarity check):
- Premium: **Japanese** (assumed $8-11 RPM, high ad spend), **German** (assumed $7-9, but measured at
  $3.6-5.7 once: always re-check), **Korean** (assumed $6-8, low automation competition).
- Mid: **Italian** (assumed $4-6), **French** (assumed $3-5; France + Quebec, note African dilution).
- "Hidden gems": **Greek, Polish, Czech, Romanian, Hungarian** (assumed $3-4).

**Route C: rejected** (breaks the RPM logic regardless of demand): LATAM Spanish, Brazilian Portuguese, Arabic,
Hindi, Turkish, Indonesian, Vietnamese; Indian, Irish, South African, Nigerian, Filipino English; anything not
listed above. Answer straight away with the approved list; no research.

## Scout mode (no language given)
No tool calls, no sub-agent: reasoning from the familiarity rule, the tier list and the fingerprint. 3-6
candidates, ranked by conviction:
```
## {Language} ({code}) - Conviction: High / Medium / Low
- Route: A (cosmetic) / B (full check)
- RPM tier (assumed): $X-Y - to verify in a deep run
- Cultural familiarity (hypothesis, not checked): is the source's visual style likely to land, from known
  media norms?
- Format travel: do the title templates, engine and structure translate cleanly? Any friction?
- Red flags: style may not fit, tier may be wrong, known saturation...
```
Close: "These are hypotheses. To check one, name it. Route A is quick (~5-10 lookups); route B is a deeper run
(~30-50 lookups, a few minutes). One language at a time."

## Deep mode, route A (UK / Australia / Canada)
One sub-agent, a light check:
1. **Supply sanity**: is anyone already doing this exact format for {variant}? Write 5 bent titles (the source
   channel's templates), search them with `search_channels` / `search_longform_channels` and `youtube_search`
   (ToolSearch), 5+ keyword variations. An established direct clone aimed at the same variant = SATURATED.
2. **Monetization sanity**: `get_channel_monetization` (ToolSearch) on a comparable channel aimed at that
   country.
3. **Cosmetic plan** per the familiarity rule. CHANGES: character cosmetics (hair, clothes, mannerisms), voice
   accent, currency and institutions (the swaps listed above), cultural touchstones. STAYS: character identity,
   format structure (title templates, milestone ladder, pacing), emotional engine (engines travel), content
   logic.
Return under 300 words:
```
## Translate to {target}: cosmetic adaptation
Supply: {clean / direct clone at [channel] ([subs])}
Monetization: {confirmed / not confirmed}
Plan: character / voice / currency + institutions / cultural references
Verdict: KEEP / KILL - {one paragraph}
```

## Deep mode, route B (foreign languages)
One sub-agent. **Rules that void the verdict if broken:**
- All demand and supply searches use **target-language keywords**. English is forbidden in A and B.
- Supply searches use **bent-title translations** (content), never format descriptions. "2D animated German
  finance" is FORBIDDEN; "Warum sich alles ändert, nachdem du 10.000€ gespart hast" (the translation of "Why
  Everything Changes After You Save $10,000") is REQUIRED. Any search containing "animated", "cartoon", "3D",
  "style", "tier" or "[creator] style": stop and rewrite it as a title.
- The cultural familiarity check (E) is mandatory.

**A. In-language demand.** 5-8 target-language keyword variations around the source topic; search with
`youtube_search` (sort by views, recent windows), `search_channels` with `languages` set, and
`search_shorts_channels` / `search_viral_videos` with `languages` for Shorts. Record: `[target-language title]
by [channel] - [views, date]`. Nothing after 8+ variations: `DEMAND UNVALIDATED / HIGH-RISK` (flag, don't kill
silently).

**B. In-language supply gap.** First write 3-5 bent titles: translations of the source channel's top title
templates. Use them as seeds plus 10+ more variations with the same template and other subjects, in
`search_channels` (with `languages`), `youtube_search` and `search_shorts_channels`. For each promising
channel: `get_channel_uploads` and `view_thumbnails` on its top videos to compare packaging with the source
fingerprint. Read it per the supply rule:
- established channels (100K+ views per video, consistently) using the source templates = a format clone
  exists -> KILL;
- mediocre channels (under 10K subs, under 15K views per video) experimenting = noise, the lane is open;
- different title structures entirely (talking head, another engine) = topic match, not format match: open.
Classify WIDE OPEN / OPEN / NARROW / SATURATED.

**C. Breakout signal.** 2+ small channels (under 20K subs) hitting 3x+ outliers on related content in the target
culture = a breakout signal (`search_channels` with `languages` and a recent-outlier filter, `channel_trends`
for Shorts with `languages`).

**D. Monetization.** `get_channel_monetization` (ToolSearch) on an established target-language channel in the
niche or next to it. RPM itself can't be measured here: mark it **UNVERIFIED** and say that assumed tiers have
been wrong before. A verdict that depends on RPM says so.

**E. Cultural familiarity (mandatory).** Name the source's visual sub-layer from the fingerprint (e.g. a
Family-Guy-parody 2D character, white background, block-caps yellow / red text, red arrows, as on the Nick
Invests channel). Search for that visual style in the target culture **in ANY niche** (cooking, history,
science, gaming: you are testing whether the idiom is consumed at scale anywhere) with target-language
cross-niche phrases ("animated character explains" or the local equivalent) in `youtube_search` /
`search_channels`, then `view_thumbnails` / `get_video_frames` to confirm the look.
- **Validated**: 1+ channel whose videos consistently pass 100K views with a comparable style in any niche
  (per-video views are the signal, not subscribers), or several smaller channels at 20K+ per video with real
  engagement.
- **Not validated**: only dead channels, tiny channels with bad views, or the style doesn't exist at scale.
- **Adjacent**: the exact style isn't there but a DIFFERENT animated-character style is validated at scale:
  propose an adaptation.
Classify FAMILIAR / ADJACENT / NOT FAMILIAR.

**Verdict:**
- **KEEP**: demand strong + supply open + monetization confirmed + FAMILIAR.
- **KEEP-WITH-ADAPTATION**: the same, with ADJACENT (a specific visual adaptation plan that keeps the content
  layer).
- **KILL (supply)**: an established clone already exists in the target culture.
- **KILL (cultural)**: NOT FAMILIAR, whatever the demand: no topic demand rescues a format the audience can't
  culturally receive.
- **KILL (demand)**: no proof video after 8+ target-language variations.
- **KILL (RPM)**: only when real revenue evidence shows the economics fail.

Return under 600 words:
```
## Translate to {language}: T-{CODE}
A. Demand: proof video {title by channel, views, date}; strength Strong / Weak / High-risk / None
B. Supply: bent titles searched {3-5}; biggest competitor {channel, views per video};
   WIDE OPEN / OPEN / NARROW / SATURATED; what matches, what differs
C. Breakout: detected ({channels}) / not detected
D. Monetization: {confirmed / not}; RPM UNVERIFIED (assumed tier $Y-Z)
E. Cultural familiarity: source style {..}; FAMILIAR / ADJACENT ({..}) / NOT FAMILIAR; evidence {channels,
   any niche, views per video}
Verdict: KEEP / KEEP-WITH-ADAPTATION / KILL - {one paragraph}
Adaptation plan (if needed): {visual / cultural changes; content layer kept}
```
A route B sub-agent that searched in English: reject its verdict and rerun with the language rule restated.
Incomplete data: retry once, then show it marked UNVERIFIED.

## After a verdict
```
This verdict is for {language} only. Name another language to check it.
Next: validate other benchmarks (scamper-validate), a trending overlay (scamper-hype), or the session
document (scamper-export).
```

## What this skill does not do
- Rejected languages, several languages at once, non-language bends (`scamper-validate`), benchmark
  generation (`scamper-generate`).
- Skip the familiarity check on route B, or search in English for a foreign market.
- Propose a production climb to 3D animation (out of scope on cost; 3D channels still count as demand proof).

## Not in the app yet
- Measured RPM and revenue by country for a channel or video: only YouTube monetization on/off can be checked.
- Browsing YouTube as a viewer in another country and language (a localised home feed and search): searches use
  target-language keywords instead.
- Algrow's viral-video outlier search for long-form videos in languages other than English (Shorts only).
