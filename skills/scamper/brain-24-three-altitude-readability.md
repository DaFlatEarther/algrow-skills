# Brain rule 24: the three-altitude rule (readability of gathered data)

**The problem (2026-07-14):** the atlas and miner were built for *verifiability* (ID gates, looking at the
pictures, confidence stamps, coverage telemetry), and every gate adds ink. When the census renders at the same
visual altitude as the conclusion, the user has to read 300 rows to find the sentence that matters. Valid and
labeled, but blinding. The user is the generation engine, so the gather skills' READING SURFACE is the most
important interface in the system. **Don't collect less (`brain-22-bend-axis-grid.md` still holds: the machine
needs it all). Present at three altitudes.**

## The three altitudes

| Layer | Size | Content | Where |
|---|---|---|---|
| **L0: THE READ** | 2-4 sentences | Plain language, in the audience's voice, zero taxonomy: what this lane IS, who owns it, what's open, what the moat is | Top of every dashboard + chat |
| **L1: THE BRIEF** | ONE screen, hard cap | The battlefield at a glance: top owners (3-5, with scale), validated triggers (1 quote each), occupancy as a chip row, ★ open cells (<=6, one line each), watch-outs. Every line links into L2 | Below L0 + chat |
| **L2: THE VAULT** | everything | Full census, leaderboards, evidence quotes, telemetry, discard tallies, all gates intact, **collapsed by default** (`<details>` accordions in the HTML dashboard) | Dashboards and workspace files only |

## The rules
1. **Chat gets L0 + L1 only.** No census tables, no per-channel rows, no coverage telemetry in the conversation:
   point to the dashboard (`show_visual`) or the workspace file instead. If the user asks a follow-up, answer it
   and point to the relevant fold; never paste the fold.
2. **One screen per decision.** A presented block longer than one screen is L2 material wearing L1 clothes: fold
   it and summarize the fold in one line.
3. **L0 is AUTHORED, never auto-generated.** The read is a conclusion from gated evidence, written by the session
   that saw the evidence (scamper-atlas and scamper-miner each have a step for it). A missing read renders
   `PENDING`: an honest gap beats an invented summary.
4. **Every fold carries a one-line summary on its handle** ("Census: 23 channels · 4 tiers ▸") so the vault can
   be scanned without opening it.
5. **Flag-don't-drop survives fully.** Nothing is removed from the data; it is shelved with the spine visible.
   Compression is presentation only; the atlas files and ledgers in the workspace stay complete and gated.
6. **Decision-relevant layers stay open by default** (triggers, ★ cells); inventory layers fold (census,
   leaderboards, discards). When in doubt: would the user act on this line, or only verify with it? Act -> open.
   Verify -> fold.

Before showing a dashboard, check it with `preview_visual` (the L0 read visible at the top, folds collapsed, one
summary line on each handle).

## Enforced in
- **scamper-atlas**: authors the niche-wide read and each niche's read; chat shows the READ only; the dashboard
  has a READ panel at the top and one accordion per layer.
- **scamper-miner**: its present step (L0 line + top picks at one line each; telemetry folded to one footer line
  + the dashboard).
- **scamper-read**: the standalone reader: renders L0 + L1 from an existing atlas or ledger, no gathering.
- Any future skill that presents gathered data inherits this rule.

## See also
- `brain-22-bend-axis-grid.md`: collection stays maximal; this rule governs presentation only.
- `brain-23-benchmark-contract.md`: "report the battlefield" assumes the report is readable; rank as reading
  order is this rule applied to benchmarks.
