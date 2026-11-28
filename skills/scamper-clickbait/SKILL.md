---
name: scamper-clickbait
description: Repackage working titles or topics into 3-5 curiosity-engineered title variants each, calibrated to the niche (restrained for faceless documentaries, extreme for entertainment), grounded in the niche's own winning title formulas, each with a paired thumbnail concept, a gap and honesty audit, and one flagged untested moonshot. Use after working titles exist (post scamper-validate or scamper-export), or on any pasted list of titles.
---

# SCAMPER Clickbait (optional)

Working titles from `scamper-validate` / `scamper-export` are tuned for **format clarity** (WHO / WHAT / WHERE,
the source channel's voice). That's right for the format question, not for the **packaging** question: title x
thumbnail x first 15 seconds engineered as one curiosity gap. This skill rewrites titles through the clickbait
methodology without breaking the format, the emotional engine or the bait-deliver contract.

Optional: a clean working title is shippable. Use it to A/B variants alongside the working title, or when a
video underperforms and needs new packaging.

Docs (the `scamper` skill's docs, read with studio_skill): **`ref-clickbait-methodology.md`** (the foundation §0, formulas §2, search vs browse
§3.1, niche calibration §4, bait-deliver §5, the 7-point audit §6, the niche Title-DNA engine §11, A/B and the
feedback loop §12). Also: `brain-02-emotional-engine.md`,
`brain-03-specificity.md`, `brain-07-thumbnail-test.md`, `ref-title-rules.md`.

## Talking to the user
- Plain, short, friendly; no tool names.
- One confirmation: the tone (Step 1). Everything else has a default.
- Rejected variants are shown with the reason, never hidden.

## What the user's message means
| They write | It means |
|---|---|
| nothing, with a SCAMPER session in the chat | the launch-slate titles |
| a list of titles, "paste" | those titles (ask them to paste if they haven't) |
| one title | a one-shot rewrite |
| `tone:restrained` / `balanced` / `narrative-leak` / `extreme` | force that tone (combinable with the input) |
| "make the risky one" | use a `[risky - niche avoids this]` moonshot, keeping the tag |

No titles anywhere: "Paste the titles you want repackaged, one per line, or give me one title."

## The flow

### 1. Resolve input and tone
Tone, unless forced, from the chat (show the inferred tone and confirm before generating):
- faceless documentary / cinematic reference channels -> **restrained**;
- DNA ancestry / "they hid this" / lost civilisation / conspiracy history / suppressed archive ->
  **narrative-leak** (methodology §10);
- entertainment / prank / gaming / reaction -> **extreme**;
- educational / tutorial / general -> **balanced**. Genuinely unclear (a mixed channel): default balanced and
  say so.

### 2. Load the methodology
Always read §0 first. Then:
- **Full generation** (a slate, niche-calibrated, or an extraction in Step 3): the FULL set, §2, §3.1, §4, §5,
  §6, §11, §12. Never shrink it for real title work.
- **Pure one-shot** (one pasted title, no niche research wanted): §0 + §2 + §6 only.
Plus, always, the engine, specificity, thumbnail-test and title rules.

### 3. Load or extract the niche Title-DNA
1. **Consume**: a niche Title-DNA block in the chat, or `scamper/<Niche>/_niche/title-dna.md` in the workspace:
   load it and skip extraction. Check its `Refresh-by` date; past it, offer a re-pull.
2. **Extract**: no card: a sub-agent runs methodology §11.2 (outlier titles, verbatim, ranked by outlier
   multiple, recency-weighted, Shorts excluded) with `search_viral_videos`, `get_channel_title_formats`,
   `find_similar_title_formats` and `trending_title_formats`, and builds the §11.3 card.
3. **Save**: write the card to `scamper/<Niche>/_niche/title-dna.md` (the user approves the write) so it
   compounds.
4. **One-shot**: no niche context and no research wanted: generate from the foundation and the formula table,
   and tell the user the variants are foundation-grounded, not niche-calibrated.
The card's dominant formulas, emotion cocktail, primary surface, power vocabulary and taboos drive Step 4.

### 4. Generate 3-5 variants per title
Each variant:
1. **Uses a named formula** (§2). With a card loaded, follow its **GENERATION MIX**: a saturating dominant
   formula means lean whitespace. No card: most from the strongest formula + at least one whitespace probe.
   Pair each dominant-formula variant with the thumbnail half the card records for it.
2. **Picks its surface** (§3.1): search-leaning front-loads the real keyword; browse-leaning front-loads the gap.
   Match the card's primary surface unless deliberately testing the other.
3. **Holds or raises specificity** vs the input. Never less WHO / WHAT / WHERE.
4. **Keeps the emotional engine**; stack a second emotion where the card supports it (curiosity + fear,
   curiosity + desire).
5. **Has a paired thumbnail concept**: the two halves of one gap, never the same half twice; it names something
   the title doesn't.
6. **Honours the bait-deliver tier** for the register (§5 is the single source of truth: strict / spirit /
   category-strict; reckless fails everywhere).
7. **Has no dead words** (§6 #7).
8. **Matches the tone**: restrained stays editorial (Integrity Reversal and specificity are its workhorses);
   narrative-leak uses news-leak framing (§4.1); extreme may use spectacle words.
Spread the 3-5 variants over at least 2-3 different formulas.

**Exactly one `[MOONSHOT - untested]` variant** per title, from the card's foundation-predicted whitespace (a
formula no competitor in the niche uses that the foundation predicts could win), flagged plainly as the
experimental 3rd Test & Compare slot (§12.5). No candidates on the card: derive one from the §2 table, gated by
the niche's taboos. One-shot mode: skip it.

### 5. Audit every variant (§6)
Gap pair, specificity, engine, format identity, bait-deliver (register-conditional), tone fit, no dead words +
front-load. A failing variant is rewritten, or shown as **[DO NOT USE]** with the reason.

### 6. Output
```
## Original: {input title}
Tone: {..}   Niche Title-DNA: {card + dominant formulas + surface, or "none - foundation only"}
Engine to keep: {..}

### Variant 1 - {formula} · {search / browse}
Title: {..}
Thumbnail concept: {composition + the visual gap element; adds a word or idea the title doesn't have}
Curiosity gap: known = {..}, unknown = {..}
Audit: specificity {↑/=/↓}, engine {preserved/broken}, format {intact/drifted},
       deliver {strict-honest/strict-risk/spirit-honest/spirit-risk/reckless}, tone {fit/off},
       words {tight/has-dead-word}
{[DO NOT USE] - reason, if it failed}

### Variant 2 - {different formula} ...

### Variant M - [MOONSHOT - untested] {formula}
Title / Why this is the bend / Thumbnail concept / Curiosity gap / Audit {add [risky - niche avoids this] if it
touches a taboo}
Status: untested; 3rd Test & Compare slot; if it wins, it joins the card's dominant formulas.
```
After the last title, a **packaging summary**: the best variant per title; which formulas carried the strong
variants (fold this back into the niche card); any title where nothing survived the audit (keep the original).

Close with:
```
A/B these in YouTube Test & Compare (up to 3; the winner is WATCH-TIME SHARE, not CTR): test very different
formulas, keep the thumbnail the same, only use variants that passed. Old evergreen videos that underperform
are good candidates for a swap too.
Next: send a variant back to refine it, compile finals with scamper-export, or tell me the A/B winners so the
niche card learns.
```
When the user reports an A/B winner, record its formula + surface + emotion stack in the card's log (§12.3).

## When things go wrong
- The source title is already at the packaging ceiling (MrBeast-style): say "no upside variants found" instead
  of forcing weak ones.
- The format breaks under every formula (very technical, sensitive memorial topics): say so honestly; keep the
  original.

## What this skill does not do
- Trend research (`scamper-hype`), demand validation (`scamper-validate`), translation (`scamper-translate`).
  It does extract a niche's *title* patterns, which is title mining, not trend research.
- Final thumbnail art: concepts only (`scamper-thumbnails` makes the prompts).
- Replace working titles in the export by itself: the user chooses.
- Bait that betrays the script: it ships flagged `[DO NOT USE]`, never silently.
- Extreme bait on documentary / faceless niches.

## Not in the app yet
- Reading a video's Test & Compare result automatically: the user reports the winner.
