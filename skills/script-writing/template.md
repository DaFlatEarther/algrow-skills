# TEMPLATE — the table format

Owns: how a finished script is laid out for delivery.

## Why a table, not prose

A prose script becomes an endless stream of text with comments plastered everywhere and no
way to see the underlying structure at a glance. That is not just unpleasant — it hides
defects.

The format earns its place three ways:

1. **Structure stays visible.** You can see where segment one ends and segment two begins,
   and whether a segment is carrying too much.
2. **Editor notes attach to the exact line.** Instead of convoluted comments pointing at a
   paragraph, the b-roll suggestion sits in the same row as the line it applies to. This is
   what makes the script hand off cleanly to the video pipeline — every row is a beat with its
   own visual requirement.
3. **It catches structural mistakes on the next scroll-through.** The mid-roll CTA that
   landed after a payoff instead of a setup was caught this way, days before shoot day. In
   prose it would have shipped.

It also makes the script writable out of order — when a segment will not crack, the gaps are
visible and you can go and work on another one.

## Layout

| Segment | Role | Line | B-roll / editor note |
|---|---|---|---|
| HOOK | callout | *Have you ever written a hook and thought the hard part was over?* | text on screen |
| HOOK | knife | *Well, think again, because there's a major mistake…* | retention graph, drops off cliff |
| HOOK | credibility | *After writing and reviewing hundreds of scripts…* | b-roll of scripts |
| HOOK | promise + stakes | *So today I'll break down exactly what this mistake is… so you don't lose 50% of viewers in the first minute.* | title card |
| 1 | setup | | |
| 1 | tension — wrong way | | |
| 1 | tension — why it fails | | |
| 1 | tension — what instead | | |
| 1 | **payoff** | | |
| 2 | setup | | |
| 2 | **← MID-ROLL CTA HERE** | | *directly after the setup, never after a payoff* |
| 2 | tension… | | |
| 2 | **payoff** | | |
| … | | | |
| END | link | *We've talked about X…* | |
| END | curiosity | *…but there's something bigger going on with Y.* | |
| END | promise | *So watch this video next where I'll show you Z, so [transformation].* | end card |

One row per spoken line. Breaking it line by line rather than paragraph by paragraph is what
makes the editor notes precise.

## Filling order

Fill the **Role** column top to bottom first — that is the structure phase, and it is
finished before a single line of dialogue is written. Then fill payoffs, then setups, then
tension, then the hook, per the Prime Law in `SKILL.md`.

At any moment the empty cells are the remaining work, visible at a glance. That sense of
momentum, of an underlying system carrying you, is most of what makes a blank page stop
being frightening.

## Handoff

A finished table converts directly into the pipeline's input: the **Line** column is the
narration, the **B-roll** column seeds each beat's visual requirement. Do not source or
choose footage in here — hand the table to `video-production-engine` (or the channel's style skill) and
let the visual directors own that decision.
