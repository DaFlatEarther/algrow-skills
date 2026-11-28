# The Seven SCAMPER Lenses: methodology center

The primary generation structure is the **14-axis bend grid** (`brain-22-bend-axis-grid.md`), swept by the
scamper-generate skill into ranked benchmarks (`brain-23-benchmark-contract.md`). The seven letters below live
on as **creative heuristics inside scamper-generate's EXPANSION pass**: prompts for finding non-grid moves
(stacks, second-order leaps, volatile probes). This file is the methodology reference for that pass and for the
system's name.

Every bend the system produces is still, at bottom, one lens move (or a stack of them). Every brain rule exists
to evaluate the output of these moves. The operational steps live in the scamper-generate skill (the expansion
pass); this file says what the lenses **are** and which brain rules govern each.

> **Core principle (every lens):** *"Which audience or content would this format be PERFECT for, where the
> audience would love it, demand is proven, and supply is low?"*
>
> Look for overlap between the format's **emotional engine** (`brain-02-emotional-engine.md`) and the target
> market, NOT between source market and target market. Distant markets can be perfect matches if the engine
> travels.
>
> Most combos will be garbage. You're hunting for the one that clicks.

---

## S: SUBSTITUTE
Replace one element while keeping the format intact. The collision map is `ref-markets.md`; this is what makes
that file load-bearing.

**Sub-axes:**
- **Market/subject**: keep the format, swap what it's about.
- **Demographic**: keep format AND market, swap who the character represents (gender, ethnicity, age). Two
  gender-swap variants: character swap (cross-gender topic, underserved side) vs market-to-gender swap
  (gender-coded topic, new topic the target gender actually watches). See `ref-examples.md` Examples 10, 12, 14.
- **Authority/villain**: keep the drama, change who's involved.
- **Geography/culture**: keep the story, change where (same-language geography bend).
- **Time period**: keep the format, shift the era.
- **Scale**: keep the frame, change the magnitude.

**Language bends are NOT a Substitute axis.** They go to the scamper-translate skill, gated by
`brain-14-cultural-familiarity.md`, per-session RPM verification, and in-language validation.

**Governs:** `brain-01-format-market.md` (format ≠ market is what makes substitution coherent),
`brain-05-format-portability.md` (does the format port?), `brain-04-thematic-naturalness.md` (does the swap
have an underlying logical fit?).

---

## C: COMBINE
Merge the outlier's format with something from a different world.

**Collision types:**
- **Format × Market**: proven format applied to a completely different market (the primary niche bend).
- **Format × Format**: merge two viral formats into a hybrid.
- **Old Topic × New Format**: temporal arbitrage; the old video validates demand, the new format provides the
  wrapper. Arbitrage windows close fast (`ref-examples.md` Example 14: a William Explains Money clone arrived
  in 2-3 weeks).
- **Topic × Current event**: connect to something happening now.
- **Niche × Outside-niche**: force-pair with trending content from an unrelated space.

**In-niche remix (the standard workflow inside one niche):** (1) understand the audience: who watches, what
outcome they actually want. (2) Research two inputs: an **Interest topic** (a subject the audience already
shows high interest in, found in the channel's own outliers) AND a proven **Format** (a structure with
demonstrated view-pulling power). (3) Remix: keep the Format's structure, swap in the Interest topic. Both inputs
must already have proven demand inside the niche. Example: "2 Walking Hacks that got me to 7.8% Body Fat"
(format) + visceral fat (interest) = "2 Walking Hacks that Kill Visceral Fat FAST" (822K, 6.7x, Dr Mike
Diamonds).

**The "wait, what?" test:** does the combination create genuine curiosity, or does it feel random? Random ≠
surprising.

**Governs:** `brain-04-thematic-naturalness.md` (the combo must feel meant to be), `brain-11-breakout-signal.md`
(the inputs to a combine usually come from breakout outliers), `brain-12-hype-injection.md` (Topic × Current
event is a hype modifier on top of a Combine).

---

## A: ADAPT
Narrow or adjust for a more specific audience. **This is the sub-niching lens.**

- Narrow by demographic, geography, profession, knowledge level, or use case.
- Sub-niching to high-RPM markets is explicitly encouraged (`brain-08-sub-niching.md`).
- The narrower audience must still be large enough to sustain a channel: SOM check
  (`brain-09-demand-validation.md`).

**Governs:** `brain-08-sub-niching.md` (sub-niching is valid), `brain-09-demand-validation.md` (still has to
validate), `brain-03-specificity.md` (adaptation is specificity in action).

---

## M: MODIFY
Change the wrapper: scale, tone, authority, production tier.

**Sub-axes:**
- **Scale up**: bigger, more dramatic, higher stakes.
- **Scale down**: intimate, personal, accessible.
- **Authority reframe**: who tells the story (expert, insider, outsider, AI).
- **Visual style swap**: same topic, completely different visual execution. A full bend on its own.
- **Quality Ladder climb (first-class bend)**: climb exactly one rung up the production ladder. Ladder:
  real person → faceless stock + narration → faceless 2D → Premium 2D (Kurzgesagt tier). Premium 2D is the
  ceiling. **Never descend.** 3D is out of scope (budget): valid only as a demand-validation source, never as
  a bend target.
- **Contrarian authority**: flip who has the power or knowledge.

**Governs:** `brain-07-thumbnail-test.md` (visual modifications must pass the thumbnail test),
`brain-05-format-portability.md` (some formats lock to specific production tiers).

---

## P: PUT TO ANOTHER USE
Same content, completely different framing or audience.

- New audience entirely (who else would care?).
- New promise (health angle → money angle, education → entertainment).
- Influencer → Faceless conversion.
- Edgy reframe (the version that makes people argue in comments).

**Governs:** `brain-02-emotional-engine.md` (a new framing requires the engine to survive or be deliberately
swapped, not lost), `brain-06-decoder-fantasy.md` (the decoder fantasy often enables a P-lens reframe).

---

## E: ELIMINATE
Strip away complexity. Viewers are tired of 45-minute ultimate guides.

- Single-point focus: the ONE most compelling element.
- Time compression: remove the journey, keep the result.
- Simplification: remove jargon, keep the human angle.

Eliminating scope signals confidence. One sharp idea beats a buffet of mediocre ones.

**Common skip:** E often doesn't fit short narrative formats (nothing to eliminate). Skip it explicitly with a
reason; don't force it.

**Governs:** `brain-03-specificity.md` (elimination is specificity by subtraction),
`brain-04-thematic-naturalness.md` (the kept element must still feel natural standalone).

---

## R: REVERSE
Flip the angle. Contrarian positions spark curiosity.

- **Negation**: do to don't, should to shouldn't.
- **Villain/hero flip**: "Why [the villain] was actually RIGHT".
- **Outcome flip**: success to failure, benefit to harm.
- **Perspective flip**: tell it from the other side.

**The contrarian position MUST be defensible.** Reversals that can't be backed up destroy retention.

**Governs:** `brain-02-emotional-engine.md` (most reversals run on Curiosity or Outrage: name which),
`brain-06-decoder-fantasy.md` (perspective flips often unlock the decoder fantasy from a new vantage).

---

## Cross-lens stacking

Lenses compose. The strongest bends are usually a stack:

- **S + M**: substitute market AND climb the production ladder.
- **S + R**: substitute audience AND flip the angle.
- **C + M**: combine two formats AND modify scale.
- **A + S**: adapt to a sub-niche AND substitute the demographic.

When the expansion pass stacks lenses, call the cross-lens combos out explicitly in the output.

## Calibration bends (proven, with the lens)

| Source format | Target | Result | Lens |
|---|---|---|---|
| Cartoon explainer (Bananas) | Fitness | "Abs Explained By Ape" (609K) | S |
| "What If You Fed Dog RAW Meat" | Human body | "What If You Ate Raw Garlic" (6.7M) | S |
| "Raised by Gorillas" | Pets | "Dog RAISED By Wolves" (3.1M) | S |
| "Your Life as Every Rank in Mafia" | Intelligence | "CIA Black Ops Rank" (1.2M) | S |
| Sketch animation style | Finance | Sketchinance channel (31.8K subs) | S / M |
| "Why It Sucks To Be Halo Spartan" | Nature | "Greenland Shark" (1.8M) | S |
| Engineering explainer | Military | "A-10 Warthog GAU-8 Works" (10M) | S |
| AI philosophy + Tesla/auto | Combine | "AI Cars Moral Test" (12M) | C |
| History of debt | Scale up | "Why Every Country Is in Debt?" (2.1M) | M |

---

## Lens validation pipeline

Generation → Validation. After the lenses produce candidates, every candidate runs through:

1. **Engine survival check**: `brain-02-emotional-engine.md`. Did the emotional engine survive? If not, kill.
2. **Specificity check**: `brain-03-specificity.md`. Did specificity survive or increase? Vague bends die.
3. **Thematic naturalness**: `brain-04-thematic-naturalness.md`. Does it feel meant to be?
4. **Portability check**: `brain-05-format-portability.md`. Does the format actually port to this market?
5. **Thumbnail test**: `brain-07-thumbnail-test.md`. Can you draw the new thumbnail in your head?
6. **Demand validation**: `brain-09-demand-validation.md`. Search the new market: is there a proof-of-concept
   video?
7. **Supply gap analysis**: `brain-10-supply-gap.md`. Is the lane open or saturated?
8. **Lifecycle stage**: `brain-13-lifecycle-awareness.md`. Where is this format in its lifecycle? (Breakout /
   Momentum favoured, Peak / Decline avoided.)

The operational pipeline lives in the scamper-validate skill and the scamper-translate skill (language-bend
variant). The brain rules are the *standards* the validators apply.

**Flag, don't drop.** A candidate that fails a hard gate above is killed (and listed under Killed Directions
with the reason). A candidate that is merely *risky* (taboo-adjacent, unconventional, breaks a convention) is
shown with a `[risky]` tag and the reason, not silently filtered out: the user decides. Hidden options
occasionally turn out to be unchallenged conventions worth breaking.

---

## What this file is NOT

- **Not the operational skill**: modes, output templates, error handling and iteration live in the
  scamper-generate skill.
- **Not a replacement for the brain rules**: each rule has its own file with the full nuance and examples. This
  file is the index that wires them together.
- **Not exhaustive**: scamper-generate and the bend grid (`brain-22-bend-axis-grid.md`) carry more sub-axes per
  lens. This file covers the canonical operations every agent needs to make the rest of the brain files make
  sense.
