---
name: scamper-channel-name
description: Find a free, standout name for a YouTube channel. From a niche, a reference channel or video, or one of the user's channels, it maps what the niche's channels are called, finds the overused naming pattern, bends the reference's name with SCAMPER, checks every candidate's @handle and display name live, and returns 5-7 ranked names that are free, fit the content and stand out. Use when the user asks for a channel name or what to call a new channel.
---

# SCAMPER Channel Name

**Simple first.** Direct tool calls, no sub-agents for the usual case, a one-screen answer, about 10 minutes.
(For a full brand pack around a validated bend, `scamper-wrapper` is the bigger skill.) No credits are spent.

## Talking to the user
- Plain, short, friendly; no tool names.
- Nothing given: ask which channel or niche (offer channels already discussed in this chat + "new / other").
  If the channel has notes (`scamper/<Niche>/<Channel>/notes.md` in the workspace) read them first: format,
  title style, editing style, any placeholder name already used.

## Two laws
1. **Assume the name is taken until checked.** Every shortlisted name needs BOTH checks: the @handle (live) and
   a YouTube channel search for the display name. Never call a name free on a hunch.
2. **Stand out from the niche pattern; don't clone the reference.** If 20+ channels share one shape
   ("Bodycam ___", "___ Patrol"), a name in that shape gets lost. A name one word off the reference ("Most
   Reckless" vs "Most Dangerous") is allowed but must be flagged as copycat risk: cloned packaging has hurt
   channels before.

## The flow

### 1. Niche name census (2-3 calls, in parallel)
- `search_channels` with the niche in plain words (and `search_shorts_channels` if it's a Shorts niche): names,
  subscribers, average views. Sort by outlier strength / average views.
- `search_longform_channels` (ToolSearch) with the reference video or channel URL raw as `q`: row 0 is the
  reference; the rest are look-alikes with `avg_views_per_video`.
- `youtube_search` (ToolSearch) with the core keyword, `type: "channel"`, `limit: 60`: how crowded the obvious
  word is.

### 2. Naming DNA (5 lines in the answer)
Group the names into patterns, count each, and note which pattern the TOP performers (by average views /
outlier score) use. Usually the biggest channels are NOT in the crowded keyword pattern: that's the opening.

### 3. SCAMPER bends (~40 raw candidates)
Bend the reference name and the niche's own language:
- **S**ubstitute: swap the key word of the reference brand (Most Dangerous -> Most Reckless).
- **C**ombine: niche symbol + emotion (police lights -> "Red & Blue").
- **A**dapt: borrow a format word from TV or other niches (Files, Hour, Season, Case).
- **M**odify: exaggerate (Wildest, Unhinged, Zero Chill).
- **P**ut to other use: an iconic phrase from the content itself ("Step Out The Car", radio codes like 10-80).
- **E**liminate: drop the niche keyword entirely; short brandable words.
- **R**everse: the other side's point of view, or the outcome ("Shouldn't Have Run").
Filters: about 18 characters at most (it must work as a watermark and on title cards), easy to say,
advertiser-safe (no slurs, no gore words), not a real organisation, TV show or trademark.

### 4. Live checks
- **Handles**: WebFetch `https://www.youtube.com/@{Name}` for each (no spaces). A not-found / 404 answer =
  FREE; a channel page = taken; anything else = unknown (say so). Try the bare name first; a `TV` suffix is a
  fallback, not a goal. It's a snapshot: YouTube can still refuse a handle that was reserved or belonged to a
  deleted channel.
- **Display names**: for the 10-12 best free-handle names, `youtube_search` with `type: "channel"`, `limit: 8`,
  in parallel. Kill a name if a same-niche channel already uses it or a near twin (e.g. "Code Red Cam" vs Code
  Blue Cam at 3.46M).
- Optional: search the phrase as videos (`sort_by: "view_count"`) to prove the audience already knows it.

### 5. Rank and answer
Score each survivor: free (handle + name) · stands out from the niche pattern · fits ALL the channel's planned
content (not one video type) · short and memorable · says the niche without the crowded keyword · not a
copycat.

Answer (one screen):
1. One line: the pick.
2. A table of 5-7 names: name · @handle status · why it works · the catch.
3. A "Rejected" line: names taken or crowded, with the reason in a few words.
4. The caveat: handles are a live snapshot, so grab the pick soon.

Then, with the user's OK, save the shortlist to `scamper/<Niche>/<Channel>/notes.md` (Write tool).

## Worked example (a bodycam compilation channel)
Census: 60+ "Bodycam ___" channels; the top earners (Most Dangerous ~968K average views, Blue Watch ~1.25M,
Dr. Pursuit, Behind The Badge) don't use "bodycam" at all. Taken or crowded: Code Red Cam, Ten Eighty, Code
Three, Lights & Sirens, Full Pursuit, Pursuit Files, Siren Files, Cuffed TV, anything "___ Patrol" /
"___ Cuffs". The free names that ranked were phrases from the content and outcome reversals, not keyword
names.

## Not in the app yet
- A dedicated handle checker: the handle check is a web fetch, which YouTube sometimes answers ambiguously;
  those names are marked unknown, never free.
