---
name: scamper-analyze
description: The first step of a SCAMPER session. Researches a YouTube source (a channel, one of its videos, or a format described in words) and produces the format fingerprint, outliers and why they worked, the angle inventory, the audience trigger dissection (A/B/C protocol), the seed's 14-axis bend vector, a verified clone map and a lifecycle verdict, plus a research dashboard. Use it to start any SCAMPER workshop; it hands off to scamper-fuse.
---

# SCAMPER Analyze (Turn 1)

Given a source, produce the research every later SCAMPER step depends on:

1. The top 5–10 outliers, each with "why it worked".
2. An audience profile from the comments on the strongest outliers.
3. A **format fingerprint**: packaging, title templates, production tier, character demographic, source
   language, emotional engine.
4. An **angle inventory**: the outlier angles that diverge from the channel's usual content and ride a
   latent belief (the scamper skill's `brain-17-angle-isolation.md`).
5. A **trigger dissection** (the A/B/C protocol, `brain-22-bend-axis-grid.md`): the audience-side reason
   viewers came, backed by verbatim comments.
6. The seed's **14-axis bend vector** (`brain-22-bend-axis-grid.md` labels, each evidence-stamped).
7. A **clone map** of channels doing the same format in the home market, every row verified.
8. A **lifecycle verdict**: Validation / Breakout / Momentum / Peak Stability / Decline.

Hands off to scamper-fuse (Turn 2). **Atlas-aware:** if a scamper-atlas map covers this niche, it is read
as context first and the new seed data is written back into it at the end (Step 5).

Docs: `research-brief.md` (next to this file) is the research sub-agent's brief: every action, the
gates and the return format. The rules it applies live in the scamper skill: `brain-02-emotional-engine.md`,
`brain-05-format-portability.md`, `brain-13-lifecycle-awareness.md`, `brain-15-scope-and-routing.md`,
`brain-17-angle-isolation.md`, `brain-22-bend-axis-grid.md`, and `tools.md` (which tool does which job,
and what to do when one fails).

## Talking to the user
- Plain, short, friendly; no tool names. Same language the user writes in.
- **One question round, at the start** (Step 1): "is this the channel you meant?" plus where it gets filed.
  Nothing else is asked unless a credit-spending call is needed (Step 2) or the target can't be reached.
- Say the time up front: about 10–15 minutes (an Ideas run adds about 2). Then one line per stage
  ("Found the outliers. Next: who the clones are, about 5 minutes.").
- When a tool fails, follow `tools.md` "When a tool fails" yourself; tell the user only what they can act on.

## What the user's message means
| They write | It means |
|---|---|
| `@handle` or a channel link | full research on that channel |
| a video link | that video's format AND its channel's baseline (the channel comes from the video's channel id: no handle risk) |
| a format in words ("faceless WW2 submarine docs") | find example channels first (`search_channels` + `youtube_search` `type: channel`, tools.md job 6), then research the best one |
| a raw channel id (UC…) or a `/channel/UC…` link | that channel, no collision risk |
| "again on another channel / video" | a second source layered into the same session |

## The flow

### Step 1 — Resolve, sanity-check and confirm (main chat)
1. **Input check.** A handle or link must look like a real YouTube reference; a description must be specific
   enough to search. Private channel, deleted video, malformed input: say so and stop.
2. **Resolve the channel and check it is the right one (critical).** Handles get transferred, renamed and
   collide, and the tools then return plausible data for a DIFFERENT channel without any error. A real case:
   `@NickInvests` resolved to an unrelated advice channel; the 167K finance channel the user meant is
   `@nickinvestsUS`. Without this check the whole session analyses the wrong channel with full confidence.
   Use `search_channels` with `q` = the handle and `get_channel_uploads` (a small first page), or
   `get_youtube_video_data` with the channel link (tools.md jobs 1–2). Get: channel name, channel id, subs,
   most recent video (title, date, views), video count.
3. **Assign the filing.** Channel = the resolved channel title (Title Case, no date). Niche = a 2–3 word Title
   Case label, no numbers or dates. FIRST list the existing niche folders in the workspace's `scamper/` folder
   (and Saved folders named "SCAMPER: …", `list_folders`) and REUSE an exact existing name if the source fits
   one. Never create near-duplicates ("DNA Ancestry" next to "Ancestry DNA").
4. **Atlas lookup.** Look under `scamper/_atlas/` for an atlas whose niches plausibly cover this one. If found,
   load the covering niche's section (census, triggers layer, whitespace cells touching it) and keep it for the
   sub-agent as ATLAS CONTEXT: the research EXTENDS that picture, it doesn't redo it. Remember the atlas for
   Step 5.
5. **Ask once**, in this shape:
   ```
   I found:
   - Channel: {name} ({subs} subscribers, {count} videos)
   - Latest video: "{title}" ({date}, {views} views)
   Filing it under {Niche} → {Channel}. {Atlas: covered by <atlas> | Atlas: none}
   Is this the channel you meant? If not, send me its full link. You can also name a different niche.
   ```
   Wait for the answer. A wrong channel → resolve again from the link or channel id they give (a channel id
   is authoritative).
   Skip the question only for a `/channel/UC…` link, a raw channel id, or a video link (all unambiguous): then
   just say in one line what you found and where it is filed. For `@handle`, `youtube.com/@handle` and
   format descriptions the check is mandatory.

### Step 2 — Research in a sub-agent
Spawn ONE sub-agent (the Agent / Task tool) with the brief in `research-brief.md`, filled in: target, niche,
channel, working folder, ATLAS CONTEXT (or "none"), and whether an Ideas run is available. It makes 30–60
tool calls and returns a structured summary under 800 words, so the main chat stays free of raw results and
pictures.

**Optional fast path: an Ideas run.** On an account with Ideas, `ideation_start` with the channel id (about 2
minutes; `scope: room` for a wide 150-channel room) gives a large part of this research in one call, already
resolved to real channel ids: `us` and `uploads` (the channel's videos with multiples), `room` (similar
channels: clone CANDIDATES), `comments` (trigger evidence with video ids), `room_formats` (title shapes across
the room), `breakouts`, `small_hits` and `movers` (recent entrants for the recency pass). Read tables with
`ideation_table` to the end of each. It replaces searching, not verifying: a room channel is a similar
AUDIENCE, not proof of the same FORMAT, so the pixel check and the Shorts exclusion still apply to every
clone. Start it in the main chat (or tell the sub-agent the run id) so it isn't run twice.

**Credits.** `analyze_video` / `start_video_analysis` cost credits (1 per 4 minutes of video). The default
production check uses free `get_video_frames`; ask the user once before any paid watch (see research-brief.md
Action 5b).

### Step 3 — Show the summary (main chat)
Show the sub-agent's structured summary in full, section by section. Don't paraphrase or shorten it: every
later step reads these sections. If a section is missing or a required field is empty, send the sub-agent a
follow-up to fill it; never present incomplete analysis.

### Step 4 — Dashboard, files and library (main chat)
1. **Dashboard.** The sub-agent wrote `scamper/<Niche>/<Channel>/research/analyze-dashboard.html` (date-stamp
   it `analyze-dashboard-YYYY-MM-DD.html` if one exists from an earlier run). Check it with `preview_visual`,
   then `show_visual`. If the sub-agent reported FAILED, build it yourself from the OUTLIER TABLE and CLONE
   MAP (layout in research-brief.md Action 10). Never end Turn 1 without it.
2. **Session file.** Save the full summary as `scamper/<Niche>/<Channel>/research/analyze.md`.
3. **Channel record** `scamper/<Niche>/<Channel>/_channel.md`: handle, channel id, niche, lifecycle verdict,
   a one-line format read, the angle inventory (modal content + each flagged divergent angle with its latent
   belief), the artifacts list (dashboard, analyze.md) and open questions. If it exists, update the lifecycle
   line and append the new artifacts.
4. **Index** `scamper/_index.md`: add or update this channel's row: niche, channel, handle, lifecycle, last
   (YYYY-MM-DD), status "Analyze", folder, dashboard.
5. **Saved library** (tools.md job 19): `create_folder` "SCAMPER: <Niche>" if missing, then `save_channel` the
   seed and every ✅ clone (channel ids), and `save_video` the top outliers.

### Step 5 — Atlas write-back (main chat; only if Step 1 found a covering atlas)
Feed the seed data back so the atlas compounds (collected once, bent forever: `brain-22-bend-axis-grid.md`
cost containment). Follow scamper-atlas's file layout:
1. In the covering niche's file, find or add the seed's census record: set or refresh its axis vector (from
   SEED AXIS VECTOR, confidence stamps kept) and its proof videos. A new record needs a real channel id (the
   ID gate, as always).
2. Merge the TRIGGER DISSECTION rows into that niche's triggers layer, quotes and video ids intact. Dedupe by
   trigger slug; on a collision extend its fired-in list and evidence.
3. Refresh the atlas summary/page the same way scamper-atlas builds it. Malformed data: fix it, don't force it.
4. One line to the user: "Updated the {atlas} map with this channel (axes + N triggers)."
No covering atlas: skip silently (the fingerprint lives in analyze.md and `_channel.md`).

Close with, in plain words:
```
Your research dashboard is above (saved in the {Niche} / {Channel} folder).
Next: scamper-fuse pulls this into one picture (format vs market, the audience triggers, who occupies
which format lane, what each bend axis looks like), then scamper-generate ranks the bends.
You can also run this again on another channel or video to add it to the same session, or build the
whole niche map with scamper-atlas.
```

## When things go wrong
| Situation | What to do |
|---|---|
| Channel private / terminated | "I can't open {target}: {reason}." Stop. |
| Fewer than 10 videos | Warn: "This channel has only {N} videos, so the analysis will be thin." Go on. |
| Every channel-reading tool fails | Name each tool tried and how it failed; suggest checking credits or another target (tools.md "When a tool fails"). |
| Sub-agent returns missing fields | Ask it to fill them; never show incomplete analysis. |
| Thumbnails / frames can't be seen | Mark visual verification SKIPPED in the fingerprint; lifecycle confidence drops to LOW. Ask whether to go on or wait. |

## What this step does NOT do
- No FORMAT ≠ MARKET synthesis, trigger ledger or cartography: that's scamper-fuse.
- No bends or benchmarks: scamper-generate. No demand/supply validation: scamper-validate.
- No invented trigger or axis labels: evidence-stamped, or UNVERIFIED / empty.
- Doesn't build a whole niche atlas (scamper-atlas); it only extends a covering one.
- Doesn't carry state between sessions beyond its files, the Saved folder and the atlas write-back; re-run
  it on the same source to start a new session.

## Not in the app yet
- Per-video comments outside an Ideas run: without Ideas, trigger evidence is limited and triggers are
  usually reported UNVERIFIED (research-brief.md Action 4).
- Sorting comments by newest (where AI-backlash and format-fatigue signals live): the Ideas run's comments
  are taken as they come.
- The original atlas builder script: the atlas files are kept consistent by hand, per scamper-atlas.
