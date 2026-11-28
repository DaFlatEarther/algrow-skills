# Forbidden patterns

## Title quality
- Hype words ("amazing," "incredible," "mind-blowing")
- Motivational language ("this will change your life")
- Vague titles without WHO/WHAT/WHERE
- Parenthetical explanations in titles
- **Copying or near-copying validation video titles**: validation proves market demand, not title format (see `ref-title-rules.md`)

## Generation discipline
- Bends with no validation reference (unless explicitly flagged as high-risk)
- Forcing variations from a bend axis that clearly doesn't fit: skip it with an explicit reason (the 14-axis sweep allows skip-with-reason, never silent omission)
- Mechanical 350-concept dumps: quality and judgment over volume
- Generating concepts where the emotional engine died in the transfer
- Bending toward a market with zero existing videos as proof of demand

## Validation discipline
- **Presenting bends without checking supply-side saturation.** Demand alone is not enough. A bend into a market where 3+ channels above 100K subs are dedicated to it is NOT an opportunity, no matter how strong the demand signal (unless the well is perennial and there is a real upgrade path: `brain-20-perennial-concentration.md`).
- **Treating demand validation as the finish line.** Demand validation comes first; supply gap analysis must follow before any bend is presented to the user.
- **Format-description supply searches instead of bent-title content searches** (`brain-10-supply-gap.md`). Do NOT search for "animated", "cartoon", "3D", "Kurzgesagt-style", "[creator name] style" as keywords. Supply searches must use title-template translations of the source channel's top video titles. Real format clones don't title videos "animated finance"; they use the source's title templates. Then confirm the format by looking at the thumbnails (`view_thumbnails`).

## Production tier
- **Descending the production ladder** (Premium 2D → 2D → Stock footage → Real person) destroys the differentiator. The Quality Ladder bend only climbs; descending forfeits the production advantage and rarely wins.
- **Proposing bends that climb to 3D animation.** 3D is OUT OF SCOPE for budget reasons. 3D-animated channels remain valid as DEMAND VALIDATION sources but are NEVER bend targets. (The axis-1 ladder in `brain-22-bend-axis-grid.md` tops out at AI-avatar / high-realism AI b-roll; 3D is census-only.)

## Gender bends
- **Gender-swap Variant 1 into a gender-coded topic.** If the source topic is male-coded or female-coded and the target gender doesn't consume it, a character swap alone will fail. Use Variant 2 (market-to-gender swap) instead, or skip the gender bend entirely.

## Language bends (executed by scamper-translate, not scamper-generate or scamper-validate)
- **Executing language bends inside scamper-generate.** scamper-generate only FLAGS + RANKS axis-4 (Language) benchmarks; execution belongs to scamper-translate. Do NOT expand or validate a language-bend candidate beyond the flagged benchmark. Close the output with a pointer to scamper-translate instead.
- **Language bends to non-approved languages.** LATAM Spanish, Portuguese-BR, Arabic, Hindi, Turkish, Indonesian, Vietnamese, and all other non-approved languages are forbidden as language-bend targets regardless of audience size. They break the economic logic that makes a language bend worthwhile. Only the tiered list in scamper-translate (DE, JA, KO, IT, FR, EL, PL, CS, RO, HU) is valid for foreign-language bends.
- **Language bends to non-US/UK/AU/CA English variants.** Indian English, Irish English, South African English, Nigerian English, Filipino English, and all other regional English variants are dropped from consideration. The only valid English variants are US (source), UK, Australia, and Canada.
- **Running language bends without the cultural familiarity check** (`brain-14-cultural-familiarity.md`). For foreign-language bends, the cultural familiarity check is MANDATORY. An empty supply lane in a target culture is NOT automatically an opportunity: it may mean the audience isn't primed to accept the visual idiom. Skipping this check invalidates the verdict.
- **Running demand/supply validation in English for a language bend.** A language bend MUST have its validation and supply gap analysis run in the target language: `youtube_search` and `search_viral_videos` with the target language's own words, and `search_channels` with the language filter. Validating in English proves nothing about the target linguistic market. (Browsing YouTube as another country is not in the app; see `tools.md`.)
- **Trusting a static RPM tier table without per-session evidence.** RPM tier tables are aspirational. A German finance tier claimed $7–9; measured revenue on established German finance channels was $3.6–5.7 (2026-04-15). Every language bend needs real RPM evidence for the target market before committing; when none can be found, mark the RPM as unverified. Do NOT trust the static table.
