---
name: scamper-script-extract
description: Step 1 of 3 of the SCAMPER script pipeline - take a YouTube channel and its niche, pull long-form transcripts of the channel's top videos and of the niche's stronger outliers, run every script through a 16-lens analysis (hook, structure, retention, visuals, outro, title, authenticity, voice, engine), and print a DNA map with the gap between the channel and the niche. Everything stays in the chat. Next step is scamper-script-formula.
---

# SCAMPER Script Extract (step 1 of 3)

Ingest a channel, pull transcripts, run the lens analysis, print the **DNA map + gap analysis** in the chat.
**No files are written** unless the user asks. Long-form only (5 min+). The niche is assumed greenlit upstream:
don't re-validate it.

Pipeline: **extract** (this) -> `scamper-script-formula` (the upgraded formula + variants) ->
`scamper-script-write` (the script). `scamper-script` runs all of it in one go and saves files.

## Talking to the user
- Plain, short, friendly; no tool names.
- One confirmation before pulling transcripts: `Target channel: [name] ([handle])`. Transcripts count against a
  daily allowance.
- Nothing given: "Send the channel link or @handle."
- A Shorts-first channel: stop; this pipeline is long-form only.

## The flow

### 1. Channel: top 15 long-form videos
- `get_channel_videos` (ToolSearch) with `sort: "popular"` and `limit` 60+, plus `sort: "recent"` for recent
  breakouts; or `search_viral_videos` with the channel raw as `search` / its id in `channel_ids` for outlier
  scores. Keep 5 min+ only. Rank by outlier score (views vs the channel's usual), take the top 15.
- Per video: id, title, views, length, upload date, outlier score.

### 2. Channel transcripts
`get_video_transcript` per video, or `fetch_transcript` (ToolSearch) with up to 20 comma-separated ids in one
call. Note failures inline; don't stop for them. **Minimum: 10 channel transcripts**; below that, warn and ask
whether to go on.

### 3. The niche
- `search_longform_channels` (ToolSearch) with the channel's @handle raw as `q`: similar channels, similarity
  ranked.
- `search_viral_videos` with the channel raw as `search`: niche outliers across channels.
- Pick **5-8 niche outlier channels that out-perform the target** (higher average views or stronger recent
  outliers). Drop any that don't: an under-performer is noise.

### 4. Niche transcripts
Top 5 long-form videos per niche channel (~25-40 in total), transcripts as in step 2. **Minimum: 20 niche
transcripts**; below that, warn and ask.

### 5. One lens card per transcript
Sub-agents in parallel batches of 5 (Agent / Task tool) keep the chat light. WPM = words / spoken minutes.
Visual density is estimated from transcript cues; for a few videos `get_video_frames` on the opening confirms
the b-roll style.

```
VIDEO: [title] - [views] - [channel]
DURATION: [m:ss] | WPM: [N] | WORDS: [N]

HOOK: archetype (Stakes-Declaration / Curiosity-Gap / In-Medias-Res / ...) / length in words and seconds /
      niche-specific variant or "custom"
STRUCTURE: master structure (Doc-Narration / Hero's Journey / Investigative / List-Escalation / Confessional /
      Mystery-Box / Cold-Open-Flashback) / act split % / beat count
RETENTION: rehook every [N] s (which beats) / open loops planted + where resolved / pattern interrupts (type,
      count) / loss-aversion pulls (y/n, where)
VISUAL: density (cuts per minute, estimated) / b-roll style (archival / AI image / stock / whiteboard / screen)
OUTRO: ending type (Payoff / Callback / Cliffhanger / Moral / Question-Hook / Next-Video-Tease) / CTA placement
TITLE: formula ("The [X] that [Y]" / Number-Reveal / Question / Contradiction / ...) / curiosity trigger (gap /
      stakes / identity / number)
AUTHENTICITY: slop score 0-10 / moralising y/n / specificity spikes (named sources, events, figures: count)
VOICE: archetype (Narrator-Authority / Investigator / Storyteller / Confidant / Teacher) / register (formal /
      casual / urgent / intimate)
EMOTIONAL ENGINE: core driver (Awe / Vindication / Fear-Relief / Curiosity-Payoff / Schadenfreude /
      Identity-Affirmation)
```
Print all cards, grouped **[Channel cards]** then **[Niche cards]**. Every claim later in the map cites the
card(s) and video it came from.

### 6. DNA map
```
═══════════════════════════════════════════════════════
SCRIPTWRITING DNA MAP - [Channel]
═══════════════════════════════════════════════════════
                         │ THIS CHANNEL      │ NICHE OUTLIERS
─────────────────────────┼───────────────────┼──────────────────
Dominant hook archetype  │ [X] (N/15)        │ [Y] (N/40)
Avg hook length (words)  │                   │
Master structure         │                   │
Act 1 %                  │                   │
Beat count (avg)         │                   │
WPM                      │                   │
Rehook cadence           │ every [N] s       │ every [N] s
Open loops per script    │                   │
Dominant outro type      │                   │
Title formula top-2      │                   │
Voice archetype          │                   │
Emotional engine top-2   │                   │
Avg specificity spikes   │                   │
Slop score (avg)         │                   │

GAPS - what the outliers do that this channel doesn't:
  1. [mechanic] (cards: ...)
  2.
  3.
STRENGTHS - what this channel does that the outliers don't:
  1. [mechanic] -> keep in the next step
```

### 7. Hand-off
```
── EXTRACT DONE ──
Channel: [name]
Scripts analysed: [N channel] + [N niche]
Transcript failures: [N] (listed above)
Next: the upgraded formula (scamper-script-formula). In a new chat, paste the DNA map above.
```

## Not in the app yet
- The FacelessOS lens library the original pipeline loaded on demand (hook swipe files, niche-specific hooks,
  structure, retention, visual, outro, title, authenticity, voice and variety guides). The card above carries
  each lens's categories; the agent judges them without the library's swipe examples.
