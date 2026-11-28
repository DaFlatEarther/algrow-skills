# Brain rule 15: scope, routing and pipeline contracts

This file is the single source for the policies that cut across skills, plus the legacy bend-candidate
contract. Skills point here instead of restating the rules. If an inline copy in a skill contradicts this
file, **this file wins**.

---

## Part A: cross-cutting policies

### A1. Out-of-scope production tiers
**Out of scope as BEND TARGETS** (budget constraint):
- **3D animation**
- **Hybrid where 3D is the dominant element**

The ceiling for the classic Modify / quality-ladder climb is **Premium 2D** (Kurzgesagt tier). Never propose
climbing into 3D.

These tiers stay **valid as demand-validation sources**: a 3D channel proves an audience exists for high-tier
content. They are never TARGETS. When the source format itself sits in one of them, record the tier and append
`(validation-source only, not a bend target)`.

**AI-generated: in scope since 2026-06-06 (`brain-20-perennial-concentration.md`).** AI-generated production
is no longer out of scope as a category. The line is now *quality*, not *tier*:
- **High-realism AI (HeyGen-class avatar + realistic AI b-roll)** is **IN SCOPE as a bend target**, as the
  **sustainability upgrade** of brain rule 20: it removes the footage constraint (the footage gate in
  `brain-18-topic-runway.md`) and is a legitimate format upgrade into a perennial well (the Elias Yoder model:
  a realistic AI avatar beat the human-produced Amish incumbent). It is a valid rung on the production ladder
  *above* stock-compile, parallel to the 2D rungs.
- **Low-quality / uncanny AI slop** stays a non-target, but as the thing you *out-package* (the whitespace
  signal, brain rules 20 and 10), not a tier you build in. Judge the actual realism of the output, not the
  "AI" label.
- **Don't misjudge the tier.** Calling a wrapper "AI avatar" when it's a real person flips the whole gap map.
  On a dubbed channel, lips not matching the audio is the dub, not synthesis: never use lip-sync as avatar
  evidence there. Prefer physical tells (a real clip-on mic, hands handling real objects, lighting and
  reflections that hold over a long take, natural breaths and stumbles) and provenance (original-language
  early uploads, a named creator, other platforms). Ask analysis tools neutral questions ("describe the
  presenter; filmed or synthetic, evidence both ways"), never leading ones: they bend toward the hypothesis in
  the prompt and invent supporting detail. Default for a dubbed channel = real human until a physical tell
  says otherwise; an AI-avatar verdict needs that corroboration, never one clip.

So: propose high-realism-AI bend targets freely when the well is perennial and footage is the constraint; never
propose 3D; treat AI-slop incumbents as the opportunity to beat.

*Enforced in:* scamper-analyze (production-tier classification), scamper-fuse (format analysis tier field +
the perennial upgrade-opening field), scamper-generate (axis-1 wrapper ladder: high-realism-AI rung in scope, 3D
out, 2D compressed to one rung per `brain-22-bend-axis-grid.md`), scamper-runway (footage gate AI-b-roll exit).

### A2. Language-bend routing
Language bends (a format translated into another language, **and** the US -> UK / AU / CA variants) are
**NEVER developed or validated in scamper-generate or scamper-validate.** scamper-generate FLAGS and RANKS the
language axis (axis 4 of `brain-22-bend-axis-grid.md`) as a benchmark with a competition read only;
**execution** goes only to scamper-translate, which owns the cultural-familiarity check and in-language
validation.
- Rationale, approved / forbidden languages and the UK / AU / CA case: `brain-14-cultural-familiarity.md`.
- "Validating in English is forbidden": `ref-forbidden-patterns.md`.

If a language bend needs development in scamper-generate or scamper-validate, **redirect**: "run
scamper-translate for {language}". Don't process it.

*Enforced in:* scamper-generate (axis-4 flag + rank + closing pointer), scamper-validate (Action B redirect).

### A3. Shorts exclusion
**YouTube Shorts channels NEVER count as long-form validation or failure evidence.**
- They may **NOT** serve as demand proof of concept (validation Action A): a Short proving "people watch this
  topic" doesn't prove a **long-form** audience.
- They may **NOT** serve as supply / saturation evidence (validation Action B): a Shorts channel in the lane
  doesn't saturate a long-form format.
- They may **NOT** serve as "tried and failed" evidence. (A real mistake: two tiny Shorts channels were cited as
  proof that a faceless long-form Japanese-parenting channel had failed. Shorts and long-form are different
  products with different algorithms, retention math, monetization and audiences.)
- Shorts are admissible as **demand SIGNAL only** (the topic has cultural pull).
- A Shorts-native outlier is not a long-form outlier.

When you weigh a channel or video as evidence, first confirm it is **long-form**: check its upload mix. If it
is mostly Shorts, leave it out of the "dedicated long-form channels" table and out of KEEP / KILL reasoning, and
label it `demand-signal only`. Before any claim like "nobody has succeeded at X as a pure play", check that
every citation is a long-form-first channel.

**Check the catalogue before an absence claim.** A channel-videos tool returns a PAGE, not a catalogue, and can
return the Shorts tab instead of the Videos tab. Before saying a channel has "no long-form", "only Shorts" or
"its biggest video is X", page through `get_channel_uploads` with `order: popular` and reconcile against the
channel's video count (`search_channels` / `get_channel_about`). A gap means a tab you haven't seen. A tool's
own coverage note ("single page", "default order") is a STOP for any superlative or absence claim built on it.

*Enforced in:* scamper-analyze (outlier selection + clone map), scamper-validate (Action A demand, Action B
supply).

### A4. Recency weighting
**Recent signal outweighs all-time signal, for BOTH outliers and clones.**
- **Outlier selection:** a recent video breaking past the *current* baseline beats an old all-time viral.
- **Clone / supply reading:** for **SATURATED** or **BREAKOUT** formats, do NOT average across all clones.
  Isolate the **new entrants**, then decompose what they changed. A format that looks saturated in aggregate
  can have an open lane only the new entrants have found.

The new-entrant pass, concretely:
1. Channels that started the format in the last **3-6 months**.
2. Pulling **consistent** views (not one-hit wonders: median or recent uploads above about **20-50K**).
   These are distinct from the sub-scale experiments `brain-10-supply-gap.md` classifies as noise.
3. Isolate the variables they changed against the saturated pack: packaging tweak, topic angle,
   country / region focus, narrator quality, runtime, hook structure.

Old channels carrying volume tell you the format USED to work. New channels outperforming now tell you WHAT TO
COPY NOW. For a clone or parasite entry, the new-entrant read is the real handoff to scamper-fuse, not the
aggregate analysis. Count supply as "clones in the last 14 days", not total saturation
(`brain-13-lifecycle-awareness.md`, fast-flood clock).

*Enforced in:* scamper-analyze (outlier selection, clone map), scamper-validate (Action B supply reading).

---

## Part B: bend-candidate contract (LEGACY, superseded by the benchmark)
Since 2026-07-10 the producer is scamper-generate and the handoff object is the BENCHMARK
(`brain-23-benchmark-contract.md`). It carries everything below and more (axis + move replaces
`lens_category`; trigger transfer, competition read, RPM, stake, perishability and rank are new). Downstream
skills read the benchmark's fields directly. The 8-field tag below stays documented so old candidate lists
still parse; the field MEANINGS (`language_bend` -> A2 routing; `sub_niching` -> RPM verification) are
unchanged.

Every bend handed to scamper-validate (and on to scamper-script, scamper-brief) MUST carry this information,
via a benchmark (preferred) or the legacy tag.
- The generating skill is the **producer**: it emits the complete object in every mode.
- scamper-validate is the **consumer**: it checks completeness before starting sub-agents. Any field it must
  infer is filled **visibly** (stated in output), never silently.

| Field | Meaning |
|---|---|
| `bend_id` | `{lens_letter}.{n}`, e.g. `S.1`, `M.3` |
| `working_title` | the bent title, using the SOURCE channel's title templates (`ref-title-rules.md`) |
| `source_format` | the format being bent (from the format fingerprint) |
| `target_market` | the market / topic / audience the bend points at |
| `emotional_engine` | the engine that must survive the bend (`brain-02-emotional-engine.md`) |
| `lens_category` | which lens produced it: `S` / `C` / `A` / `M` / `P` / `E` / `R` |
| `language_bend` | `yes` / `no`; if `yes`, route to scamper-translate (A2), never validate here |
| `sub_niching` | `yes` / `no`; if `yes`, RPM verification is REQUIRED in validation (Action D) |

**Compact form** (full-pass mode), extra fields as a trailing tag:
```
**S.1** — "{working_title}" → {target_market}
  - Rationale: {one line — what was swapped, why the engine survives}
  - [engine: {emotional_engine} | lens: S | lang: no | subniche: no]
```

**Why it's enforced:** a thin candidate without `sub_niching` makes scamper-validate silently skip RPM
verification (Action D); one without `language_bend` relies on a downstream catch. Completeness at the handoff
removes both silent-error paths.

---

## See also
- `brain-02-emotional-engine.md`: defines the `emotional_engine` field.
- `brain-08-sub-niching.md`: the `sub_niching` flag gates RPM verification.
- `brain-10-supply-gap.md`: A4 refines its size-based reading rules; A3 governs what counts as supply.
- `brain-13-lifecycle-awareness.md`: recency weighting matters most at Breakout and Decline.
- `brain-14-cultural-familiarity.md`: the rationale and language list behind A2.
