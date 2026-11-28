# Brain rule 19: bend lineage (the self-feeding case-study layer)

## The principle
Every time SCAMPER analyzes a channel and validates bends, it **sees real bends already happening in the wild**.
Validation finds clones and look-alike channels, uses them as a throwaway demand / saturation signal, and
forgets them. That wastes the most valuable data the system produces.

**Rule: a clone or look-alike found during analysis or validation is not just a signal. It is a dated,
real-world example of the SCAMPER method happening in nature. Capture it as a case study, tie it back to the
source, and feed it back into generation.**

That is what makes SCAMPER feed on itself: discovery (scamper-miner) finds channels -> analysis decomposes them
-> validation catches bends in the wild -> **this layer records the lineage** -> scamper-generate recalls those
records as precedent. The method becomes self-documenting.

## Two relation types (they prove different things)
When you find a look-alike of the source channel, classify it:
1. **CLONE**: same subject / niche as the source, copied it. Proves *the format is replicable*. The valuable
   datum is **which axis was copied** (below). Example: Cat Psychology -> another Cat Psychology channel.
2. **BEND**: different subject, but the **emotional engine transferred**. Proves *the engine is portable across
   subjects*. These are the gold: real examples of a bend. Example: Cat Psychology -> Dog Psychology -> Bird
   Psychology -> Horse Psychology.

Clones show the format copies; bends show the engine travels. Both become records; they teach different
lessons, so `relation_type` is mandatory.

## The copy / bend axes (record what moved)
Don't just say "it's a clone". Record **along which axis** the copy or bend happened:
- `format`: the structural format (segment shape, pacing, runtime)
- `emotional_engine`: the underlying engine (what must survive any real bend, `brain-02-emotional-engine.md`)
- `thumbnail_style`: packaging-only copy (palette, composition, archetype)
- `title_format`: the title formula / template
- `subject`: the topic was swapped (the defining axis of a BEND)

A channel that copied only the thumbnail style is a different case study from one that copied the whole format.
`copy_axis` is multi-valued (comma-separated).

For BENDs also record `bend_axis`: `subject-swap` (cat -> dog), `market-swap` (hobby -> professional),
`tone-swap` (somber -> playful), `format-swap`, etc. (The full axis list is `brain-22-bend-axis-grid.md`; use
its axis names when they fit.)

## The lineage test: recency is the proof
"Is this a *real* descendant of the source, or coincidence?" is answered mainly by the **timeline**:
> **observed channel is NEWER than the source + shares the same emotional engine + sits an adjacent subject-hop
> away -> probable descendant (a real bend).**

Confidence tiers (`lineage_confidence`):
- **HIGH**: newer than the source **AND** same engine **AND** adjacent subject. All three.
- **MEDIUM**: two of the three (e.g. newer + same engine, but a distant subject jump).
- **LOW**: only one holds, or the dates are fuzzy / proxied (channel creation date or first-seen video's
  publish date used instead of the format's start date). Records built from a dashboard's video publish dates
  cap at MEDIUM for the same reason.
- **UNKNOWN**: recency can't be established (no reliable dates).

Validation **already collects the recency data**: the velocity check in `brain-10-supply-gap.md` captures each
clone's format start date for TRAP detection. Reuse it; it's free. Channel age comes from `search_channels`
(`q` = the @handle) or `get_channel_about`; the format start date from the first matching upload in
`get_channel_uploads`.

**Never blind-resolve a bare channel name to fill a date.** A name or generic handle can resolve to a
namesake; a wrong date poisons the record. Only use dates from a channel you confirmed (name, size, topic; the
handle trap in tools.md).

**Honest caveat (mandatory):** convergent evolution is real: two channels can land on the same engine with no
lineage. So lineage is *inferred with a confidence level, never asserted as fact*. Always store the tier and a
one-line `confidence_reason`. A HIGH is a strong bet, not a proof. Never fabricate certainty (flag, don't drop).

## The record
Each case study is one record in the workspace lineage file `scamper/_lineage/bend-studies.md` (one block per
record, shared across niches so recall can cross niches). Fields:

```
source_channel / source_channel_id / source_niche / source_launch / source_engine
observed_channel / observed_channel_id / observed_niche / observed_launch
relation_type      clone | bend
copy_axis          comma list: format,emotional_engine,thumbnail_style,title_format,subject
bend_axis          subject-swap | market-swap | tone-swap | format-swap | ... (bends only)
preserved          the engine / element that traveled (one line)
changed            what changed (one line)
lineage_chain      e.g. "Cat Psychology → Dog → Bird → Horse" (when a chain is visible)
recency_newer      observed launched after source? (true / false / unknown)
lineage_confidence HIGH | MEDIUM | LOW | UNKNOWN
confidence_reason  one line: why that tier
evidence           proof video id / views / dates
source_run         the scamper-analyze or scamper-validate run it came from
notes              anything else
```

Real channel ids only (the ID gate: a channel you didn't open can't be a record). Before adding a record, check
the file for the same source / observed pair and update it instead of duplicating; set `recency_newer` from the
two launch dates. The observed channels may also be saved to the niche's Saved-library folder
(`save_channel`, folder "SCAMPER: <Niche>") so they persist outside the workspace.

Note that a look-alike can be an ANCESTOR: when the source is itself a bend of an older lane, its closest
look-alikes are older (`recency_newer: false`). Record them too; they show where the source came from.

## Where it is produced and consumed
- **Produced** by scamper-validate (its capture step): after aggregation, every surviving *and* killed
  look-alike with usable lineage data becomes a record. Killed-by-saturation bends make excellent case studies:
  a saturated lane is a *documented successful bend that many people copied*. Don't skip them.
- **Consumed** by scamper-generate (its recall step, which fills the benchmark Precedent field,
  `brain-23-benchmark-contract.md`): before generating, read the lineage file and pull the records closest to
  the new move (same engine, same axis, same or neighbouring subject). If the file is empty, skip silently.
  **Never cite a precedent the records (or the written case studies) don't contain.** A bend backed by a dated
  real-world lineage ("this engine already transferred cat -> dog -> bird -> horse, each post-dating its
  source") is precedent-backed, not speculative.

## Why this matters
It turns SCAMPER's output from *the model's imagination* into *observed, dated reality*. The generator stops
guessing that "frog psychology" might work and cites that the engine has already traveled along the
animal-subject axis. Every analysis deposits evidence; every future bend stands on the bends already seen.
That is the flywheel.
