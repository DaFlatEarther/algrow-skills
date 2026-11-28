---
name: scamper-script
description: The SCAMPER scriptwriting brain in one run - from a YouTube channel (and optionally the user's own target channel), analyse the channel's and its niche's outlier scripts through a 16-lens pass, build the DNA map and gap, then write an upgraded formula plus 3-5 structure variants with sample hooks, and save it all as files including a reusable scriptwriting skill for that channel. Long-form only. Use when the user wants a channel's scriptwriting playbook in one go.
---

# SCAMPER Script: channel and niche scriptwriting DNA

Given a channel, produce a scriptwriting map: what the channel does, what the niche's biggest outliers do, the
gap between them, and an upgraded playbook (plus variants to A/B) the user can bring into their own channel.

This is the one-shot version of a 3-step pipeline. The steps, each usable on its own and each holding the full
output formats this skill uses:
1. `scamper-script-extract`: lens cards + the DNA map + gaps.
2. `scamper-script-formula`: the upgraded formula + 3-5 variants.
3. `scamper-script-write`: a finished script for one topic.
Follow their formats exactly (read the `scamper-script-extract` / `scamper-script-formula` skills with studio_skill
if they aren't already in front of you).

Long-form only. The niche is assumed validated upstream (SCAMPER lenses): don't re-validate it.

## Talking to the user
- Plain, short, friendly; no tool names.
- Nothing given: "Send the channel link or @handle. Should I tailor it to one of your channels, or just
  extract?"
- One confirmation before pulling transcripts: `Target channel: [name] ([handle])`.
- A Shorts-first channel: stop; this is long-form only.
- One line between stages ("Channel scripts done. Next: the niche, about 5 minutes.").

## The flow
1. **Channel ingestion**: the top 15 long-form outliers (5 min+), ranked by outlier score: `get_channel_videos`
   (ToolSearch, `sort: "popular"` and `"recent"`) or `search_viral_videos` with the channel's id in
   `channel_ids`. Per video: id, title, views, length, date, outlier score, thumbnail URL.
2. **Channel transcripts**: `fetch_transcript` (ToolSearch, up to 20 ids per call) or `get_video_transcript`.
   Log failures, don't stop.
3. **Niche mapping**: `search_longform_channels` with the channel's @handle as `q` and `search_viral_videos`
   with the channel raw as `search`. Pick 5-8 niche outlier channels that **out-perform the target**; drop the
   rest.
4. **Niche transcripts**: top 5 long-form each, ~25-40 in total.
   Minimum viable sample: **10 channel + 20 niche scripts**. Below that, warn the user.
5. **Lens cards**: one per script, in parallel sub-agent batches of 5 (the card format is in
   `scamper-script-extract`: hook, structure, retention, visual, outro, title, authenticity, voice, engine).
   Every claim cites which lens fired and what it found.
6. **DNA map**: the two-column table (this channel vs niche outliers), gaps and strengths, every line citing
   its cards.
7. **Upgraded formula**: hook -> structure -> retention -> visual -> outro -> title, with exact numerical
   targets (WPM, word count, rehook cadence, act ratios) from the niche-outlier column, filtered through the
   channel's voice and engine. If the user named their own target channel, tailor it to that channel's voice.
8. **Variants (3-5)**: structures **represented in the niche outliers but missing from this channel** (Cold-Open
   Mystery · In-Medias-Res · Investigative Doc · Confessional · List-Escalation · Mystery-Box · Flashback-Frame ·
   Countdown · Two-Track Parallel). Each: name + when to use, act split, hook archetype + a sample, retention
   scaffold, outro type, and a full sample hook (first 30 s) in the channel's voice.
9. **Save** (Write tool; the user approves) to `scamper/<Niche>/<Channel>/scripts/` in the workspace:
   - `dna-map.md`: the map and gap analysis;
   - `lens-cards.md`: every card;
   - `upgraded-formula.md`: the import-ready playbook;
   - `variants.md`: the variants with sample hooks;
   - `<channel-slug>-scriptwriting.md`: a skill the user can keep for this channel:
     ```markdown
     ---
     name: <channel-slug>-scriptwriting
     description: Scriptwriting brain from [Channel] + its niche outliers. Use when writing long-form scripts for this channel or niche.
     ---
     [the upgraded formula]
     [the variants]
     [a hook swipe bank for this niche, from the outlier transcripts]
     [a title formula bank for this niche]
     ```
     Offer to install it in the app's skill library (`studio_create_skill` with that name, when to use it, and
     the Markdown) so later chats can use it.
10. **Summary to the user**: where the files are; the headline gap (one sentence); the variant to test first and
    why; how to use the channel skill next time (or `scamper-script-write` with a topic now).

## Rules
- **Evidence-locked**: every claim in the map cites specific videos and cards.
- Niche outliers must out-perform the target, otherwise they're noise.
- **Keep the channel's emotional engine.** No voice flip unless the slop score is 7+ or the engine itself is
  broken.
- No moralising, slop or filler in the variant hooks: each passes the authenticity check before it's shown.
- Transcript failures: log, skip, continue.

## Not in the app yet
- The FacelessOS lens library the original loaded per lens (hook swipe files, structure, retention, visual,
  outro, title, authenticity, voice and variety guides): the lens card carries each lens's categories, without
  the library's swipe examples.
