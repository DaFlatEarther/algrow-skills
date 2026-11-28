---
name: scamper-algrow-ideation
description: A fast batch of validated YouTube video ideas for a channel, on Algrow's data alone - profiles the audience from real comments, mines the channel's top videos, the niche's outliers and competitors' formats, remixes them (escalate, invert, substitute, combine), checks each candidate six ways and returns the top 10 ranked by score over production effort. Use when the user wants pre-validated ideas backed by outlier data, not a full SCAMPER format-bend session.
---

# SCAMPER Algrow Ideation: the "1 of 10" idea generator

Profile the audience -> mine the material -> remix -> validate -> rank. A one-shot automated run, separate from
the conversational SCAMPER workshop.

## Talking to the user
- Plain, short, friendly; no tool names.
- Ask once, only for what's missing: the **channel** (@handle or link) and the **format** (long-form or
  Shorts); optionally how many ideas (default 10). Work out the niche yourself from the channel; don't ask for
  it. Never invent values.
- One short line between phases, with a number ("Audience done: 1,847 comments read. Next: the niche's
  outliers.").
- Keep it tight: the user wants ideas, not a lecture.
- A different channel mid-run: restart from Phase 1A (the audience profile is channel-specific).

## Tools
Algrow's own data only: the app's research tools (`search_viral_videos`, `search_channels`,
`search_shorts_channels`, `get_channel_uploads`, `get_youtube_video_data`, `search_trending`) and the Algrow
tools via ToolSearch (`get_channel_about`, `get_channel_videos`, `get_channel_shorts`, `search_longform_channels`,
`youtube_search`, `channel_trends`, `search_by_thumbnail`, `get_youtube_video_data`). Don't use other YouTube
data sources. **Never invent data**: a failed call is reported, never filled with plausible numbers.

## Phase 1A: audience profile
1. `get_channel_about` (with the channel id; `resolve_handle` first if you only have a handle) for
   `video_count`.
2. `get_channel_videos` (or `get_channel_shorts` for Shorts) with `limit = min(video_count, 100)`. It returns
   newest first: sort by views yourself and take the top 10.
3. For each of those 10, in parallel: `get_youtube_video_data` with the video URL, `include_comments: true`,
   `max_comments: 100` (100 is the cap).
4. One extraction pass over all the comments, into exactly this:
```json
{"audience_profile":{
  "psychographics":{"primary_goal":"","pain_points":[],"aspirations":[],"evidence_quotes":[]},
  "demographics":{"age_band":"","region":"","experience":"beginner | intermediate | advanced","income_tier":""},
  "viewing_behavior":{"device":"mobile-dominant | TV-dominant | mixed","mode":"active | passive | mixed","session_pattern":""},
  "vocabulary":[],"emotional_triggers":[]}}
```
Comments fail or fewer than 100 in total: infer the profile from the About page and the top titles, and say it
is lower confidence.

## Phase 1B: content pools (in parallel)
1. **The channel's top performers** (from 1A.2): `my_topics[]` (recurring nouns) and `my_formats[]` (recurring
   title patterns).
2. **Niche outliers**: `search_viral_videos` with `video_url` = the channel's TOP video, `min_outlier_score: 2`,
   `per_page: 50`, sorted by similarity. **Always a real precedent video, not a keyword** (vector similarity on a
   real video finds far more on-niche outliers). **Never pass `languages`**: it can empty the results in many
   niches; filter language afterwards.
3. **Competitor formats**: `search_longform_channels` (or `search_shorts_channels`) with `q` = the channel's
   **@handle, raw**. Don't resolve it first and don't swap in a keyword: the search resolves handles itself and
   ranks true look-alikes. Take the 10 closest; their `recent_videos` already have titles and views (fetch more
   only if one is empty).

**Sanity check**: do `my_topics` obviously serve the profile's `primary_goal`? If not, tell the user before going
on and let them decide whether to continue or adjust.

Big results: when a response is saved to a file instead of shown, read it and pull only name / title,
subscribers, average views, and `recent_videos[].{title, view_count}`.

## Phase 2: decompose
For every niche outlier and competitor video, label:
- **Format**: the structural template ("I built X");
- **Topic**: what the click is for ("katana");
- **Vector**: the novelty hook ("transparent").
Output a `decomposed[]` table.

## Phase 3: remix (~30 candidates)
- **Escalate**: push the magnitude (7 days -> 1 year).
- **Invert**: flip the premise (easy mode -> stop playing on hard mode).
- **Substitute**: swap one component, keep the other two.
- **Combine**: format from row A + topic from row B + vector from row C.
Each candidate stores `title`, `operator`, `format`, `topic`, `vector`, `source_rows`.

## Phase 4: validate (all candidates in parallel; most of the run)
| # | Check | How | Pass | Score 0-1 |
|---|---|---|---|---|
| 4a | Positive data | `search_viral_videos` + `youtube_search` on the candidate's keywords | 3+ results with views >= the view floor and outlier >= 1.5 | `min(matches/5, 1) x avg_outlier/5` |
| 4b | Uniqueness | `youtube_search` for near-duplicates in the last 90 days | fewer than 10 | `1 - saturation_ratio` |
| 4c | Market size | `youtube_search` top 50 for the topic + `channel_trends` | niche views >= 100M in the last 12 months | `log10(total_views) / 9`, clamped 0-1 |
| 4d | Feasibility + packaging | judgement | title of 10 words or fewer, makeable | average of two 1-5 scores |
| 4e | Channel fit + season | judgement (`my_topics`, today's date) | matches an existing topic / format AND fits the season | average |
| 4f | **Audience fit** | judgement on the Phase 1A profile | goal alignment, demographic match, viewing-behaviour fit (each 1-5) | average / 5 |

**Drop** any candidate failing 2+ checks OR scoring under 0.4 on audience fit.

## Phase 5: rank
```
score = ( TAM x 0.25 + positive_data x 0.25 + audience_fit x 0.20
        + uniqueness x 0.15 + channel_fit x 0.10 + packaging x 0.05 ) / production_lift
```
`production_lift` is a 1-10 judgement (build-a-thing = 9, react-to-a-clip = 1). Sort descending; return the top
N.

## Output
| # | Title | Score | TAM | Data | Audience fit | Lift | Backed by |
|---|---|---|---|---|---|---|---|
| 1 | "I Restored a Transparent Mustang in 24 Hours" | 0.78 | 0.9 | 0.8 | 0.85 | 7/10 | 3 outliers (avg 12M views) |

Below the table:
- **Audience summary**: 3 sentences on who this channel really serves.
- **Top 3 deep dives**: the source outliers (title + views + outlier score, linked), why it scored well, a
  one-sentence thumbnail concept.
- **Misalignment warnings** from the Phase 1B sanity check, if any.
- **Next action**: usually "Pick #1, mock the thumbnail, test the title with your subscribers in a community
  post."
A visual ranking with `show_visual` is fine when it helps.

## Phase 6: save (only if the user says yes)
Ask: "Save these to an Algrow folder and turn on alerts for new outliers from the channels behind them?" If yes:
- `create_folder` named "Idea Pipeline - {month} {year}";
- `save_channel` for the reference channels behind the top 10, and `save_video` for their source outliers;
- an outlier alert at **2x** on that folder: `create_alert` (ToolSearch) with `target_type: "folder"`, the
  folder's id, `metric: "video_outlier"`, `threshold: 2` (or `turn_on_outlier_alert` on the saved channels,
  which uses 3x).
