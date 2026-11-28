# Brain rule 21: format-gap cartography (map the niche before you bend)

**The Nick Invests rule.** Before generating bends, map the niche as a **wrapper x occupancy grid** and read where
demand is proven but a wrapper seat is empty. The strongest bend is usually not a new topic: it is the **missing
wrapper injected onto already-proven demand**. The canonical worked example is `ref-case-study-nick-invests.md`.
This protocol runs inside scamper-fuse (its cartography step), built once per session from atlas-grade data;
scamper-generate uses the resulting grid for its competition reads. The wrapper dimension is axis 1 of the full
14-axis grid (`brain-22-bend-axis-grid.md`).

## The protocol: 5 moves
1. **Classify the AUTHORITY LAYER.** The biggest real creators in the niche. Their scale is the demand proof (no
   guesswork); their credentials (ex-banker, licensed advisor, practitioner) show what the audience accepts as
   authority, which is itself a bendable axis.
2. **Census every WRAPPER present.** Use the taxonomy below. For each wrapper cell: who occupies it, at what
   scale, how recently they entered. Never infer occupancy by eye from titles: look at each channel's
   thumbnails and frames (`view_thumbnails`, `get_video_frames`) before calling a cell full or empty (the atlas
   lesson: title inference was wrong in ~6 of 7 packaging families).
   - **Persona-skin channels hide from title searches.** Avatar / persona channels often brand their character
     ONLY in the avatar and channel name while their titles clone the niche's standard titles word for word, so
     no character-framing search finds them. (A real miss: an "Amish AI-avatar x brands-to-avoid" cell was
     called ~90% empty; it held a 284K-sub persona franchise whose titles matched the main niche verbatim.)
     Never call an avatar / persona cell empty from title searches alone. Do a visual pass at channel level:
     scan the generic niche feeds for character-face thumbnails, open suspect channels and read the avatar and
     thumbnail style, and look for sibling channels in the same network (same persona, same style).
   - **Find clones by the content they'd produce, not by describing the format.** Searching "animated health
     channels" returns noise; searching the titles the bent channel would actually use ("Why Everything Changes
     After You Lose 30 Pounds") finds it (the miss that taught this: a 34.3K-sub animated health channel with a
     626K top video was invisible to the descriptive search). Lock the format, write the bent titles, search
     them (`search_viral_videos`, `search_channels`, `youtube_search`), then confirm the packaging by looking.
     A topic match is not a format match.
3. **Read the GAP.** The "needs a new face" condition: a wrapper cell that is empty or weak while the authority
   layer proves demand at scale. Gap notes can also be demographic ("biggest gap = Gen Z") or tonal; those are
   cells too.
4. **INJECT the missing wrapper onto the proven content.** The seat-creating bend: same curriculum, new wrapper
   (Nick = authority-layer content x 2D-persona wrapper).
5. **MULTIPLY along persona axes once the seat proves**: gender, ethnicity, age, culture, tone / bias (the Bob ->
   Alicia wave). Expect verbatim cloning within weeks (often days: `brain-13-lifecycle-awareness.md`);
   first-in-cell is the moat window. Re-read the map each cycle: after one cell fills, new empty cells open
   (2D persona -> AI avatar -> behavioural authority ...).

## Wrapper taxonomy: the census checklist
Classify EVERY significant channel in the niche into one of these (add a class when reality demands one; the
atlas `vocab.creator_type` is the coarse version of this list):

| Wrapper class | Example (finance case study) |
|---|---|
| Real-face authority (credentialed / experiential) | Humphrey Yang, Nischa, ClearValue Tax |
| Talking-head casual / lo-fi vlog | Casual Finance |
| 2D animated persona (named character "face") | Nick / Bob / Alicia Invests |
| 2D motion-graphic explainer (no persona) | How Money Works, Investor Center |
| Premium 2D (Kurzgesagt tier) | (empty cell in finance) |
| Faceless stock + VO compile | (none) |
| AI avatar (HeyGen class; judge realism) | Markus Graves |
| High-realism AI b-roll doc | (none; the Elias Yoder rung, `brain-20-perennial-concentration.md`) |
| Lo-fi drawn / sketch | Explains 101 |
| Text / book-recap explainer | Becoming More, 20 Minute University |
| Podcast-like / audio-first | (a viewer-behaviour signal, not yet a seat) |
| 3D / 3D-dominant | census only, NEVER a bend target (A1 in `brain-15-scope-and-routing.md`) |

Getting the wrapper wrong flips the gap map. A dubbed real presenter is not an AI avatar: see A1 in
`brain-15-scope-and-routing.md` for the physical-tell and provenance method.

**Cross-cut every cell with four overlays** (they turn one grid into the full map):
- **Bias**: positive / aspirational vs negative / warning-exposé
- **Prescriptive polarity**: "do this" vs "don't do this"
- **Stake**: identity vs curiosity (`brain-09-demand-validation.md`); weight identity cells up
- **Demographic of the persona / audience**: gender, ethnicity, age / generation, culture

## Where the data comes from (in order)
1. **The SCAMPER atlas** (built by scamper-atlas, in the workspace under `scamper/_atlas/<som-slug>/`):
   `vocab.creator_type`, `niches[].layers` (census / packaging / formats / leaderboard),
   `whitespace_matrix.cells`. A verified atlas is a pre-built cartography: use it first.
2. **Session context**: the scamper-analyze fingerprint + clone map already in the conversation.
3. **Bounded fetch**: only to fill named gaps, never an open-ended sweep. Every fetched channel passes the
   **ID gate**:
   - resolve it to a real channel id and pull at least one real video before asserting a format match
     (`search_channels` with the @handle, `get_channel_uploads`); a real video id is the proof of visit, a
     placeholder or missing id disqualifies the row;
   - generic single-word handles are collision red flags: confirm the channel's name, size and topic (the
     handle trap in tools.md);
   - no back-filled specifics: a channel you didn't load can't carry claimed details (sub counts, outliers,
     "covers X");
   - Shorts-first channels are excluded (A3 in `brain-15-scope-and-routing.md`).
   (Why: in one clone map, ~44% of the clone rows were misresolved or invented: a sad-song music channel, a dead
   2007 personal channel, a Shorts channel and an empty channel, all presented as format matches.)
   Packaging claims are confirmed by looking (`view_thumbnails`) before they enter the grid.

## Relationship to other rules
- `brain-20-perennial-concentration.md`: the injection IS the format upgrade into a proven well; this rule
  supplies the map that says *which* upgrade.
- `brain-16-adjacency-and-viability.md`: grade adjacency on BOTH axes. The forward play (Serhant, the real-estate
  sales authority -> a 2D sales persona) is first-order on the market axis but seat-creating on the wrapper axis; that
  combination makes it durable rather than perishable.
- `brain-13-lifecycle-awareness.md`: count the clones already in the target cell; that count is the cell's
  lifecycle position (empty = Validation, Bob / Alicia = Momentum, verbatim copies = Peak / flood).
- `brain-09-demand-validation.md`: the authority layer is the demand proof; the stake overlay decides which cells
  build channels, not just views.
- `brain-07-thumbnail-test.md`: a wrapper injection must produce a visibly different thumbnail language from the
  incumbents in adjacent cells; if it doesn't, it's not a new seat.
