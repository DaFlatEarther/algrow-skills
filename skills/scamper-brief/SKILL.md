---
name: scamper-brief
description: Write paste-ready YouTube descriptions, hashtags and tags for approved SCAMPER videos (or any given title), grounded in the description and tag patterns of the source channel and 3+ similar channels. Use after scamper-validate, or on a list of titles, when the videos need their metadata.
---

# SCAMPER Brief: description, hashtags, tags

For each agreed video, paste-ready YouTube metadata:
1. **Description**: the full text, shaped like the source channel's and its clones' (hook line, context
   paragraph, link / call-to-action block, hashtag trailer, chapters if they use them).
2. **Hashtags**: 3-5, chosen from what winners in the same space actually use.
3. **Tags**: 15-30, from tag overlap across competitors plus market-specific neighbours.

Everything is grounded in **descriptions and tags pulled from real channels in this niche**. Nothing is
brainstormed from thin air. **One channel is not a pattern**: the corpus needs the source channel plus at least
3 others running the same format.

Rules it reads (the `scamper` skill's docs, read with studio_skill): `brain-02-emotional-engine.md`, `brain-03-specificity.md`,
`ref-forbidden-patterns.md`. The short versions are below so the brief also works on its own.

## Talking to the user
- Plain, short, friendly; no tool names.
- One confirmation (the video list), then a short "description DNA" read-back they can correct.

## What the user's message means
| They write | It means |
|---|---|
| nothing / "all" | every video the user approved in this chat (bends, pilot slate) |
| a bend ID, or several | those bends |
| "Exact Video Title" | an ad-hoc title; warn if it's outside the validated bends (the pattern may fit less well) |
| "fix video 2" + a correction | regenerate that video's block only |

## Needs
- The source channel and its clone map (from `scamper-analyze`), and the Format != Market decomposition (from
  `scamper-fuse`) for each video's engine.
- At least one approved video: a validated bend, a pilot slate, or a title passed in.

Clone map missing or fewer than 3 channels: stop and ask: run `scamper-analyze` first, or paste 3-5 reference
channel handles. (Or offer to find them: `search_channels` / `search_longform_channels` with the source
channel's @handle as the query; the user confirms the list.) Never proceed on the source channel alone.

## The flow

### 1. Confirm the video list
```
I'll write metadata for:
  1. "{working title}" - bend {id}, {format} -> {market}, engine: {engine}
  2. ...
Say "go", or name the ones to skip.
```

### 2. Pull the corpus (a sub-agent, so raw data stays out of the chat)
Budget: the source channel's top 5-10 outliers + the top 3 videos of each clone. **Cap at ~30 descriptions.**
- First confirm each channel is the right one (`get_channel_about`, ToolSearch): a handle can land on the wrong
  channel after a rename or transfer. Check the name and subscriber count match.
- `get_channel_videos` (ToolSearch) with `sort: "popular"`: it returns each video's `description` and `tags[]`.
  Prefer recent winners over all-time hits (`sort: "recent"` too, then pick the strongest of the last year).
- To find the source's outliers: `search_viral_videos` with the channel raw as `search`, or the outlier scores
  already in the session.
- A stubborn video: `get_youtube_video_data` on its URL.

Return a compact structure, not raw dumps:
```json
{"channels":[{"handle":"@source","role":"source","descriptions":[
  {"title":"...","views":0,"body":"...","hashtags":["#a"],"tags":["..."]}]},
  {"handle":"@clone1","role":"clone","descriptions":[...]}]}
```
If 30%+ of the corpus fails to load: report the gap, ask whether to go on with what loaded or retry.

### 3. Read the description DNA
- **Skeleton**: opens with a hook sentence, a question, a one-paragraph summary? Chapters present? Where is the
  link stack (Patreon, merch, socials)?
- **Length**: median and range of word counts. Long-description niche (800+ words, SEO-stuffed) or short
  (<150 words, pure flavour)?
- **Hook line**: does the top outlier open with a dramatic sentence mirroring the title, a rhetorical question,
  a cold fact?
- **Call to action**: where do subscribe / join / Patreon sit; one line, a block, or absent?
- **Hashtags**: count per video, top or bottom, which recur across the corpus, which are channel-specific.
- **Keywords**: nouns and phrases in 3+ descriptions across *different* channels: the tag seeds. Plus the real
  `tags[]` overlap between channels.
Show a "Description DNA" summary (20 lines at most) and let the user correct a misread before writing.

### 4. Write the brief, per video
```markdown
## {working title}
**YouTube title (for reference):** {title}

**Description:**
{hook line, matching the DNA}

{context paragraph, 2-4 sentences: NAME the specific person / case / object; keep the bend's engine}

{chapters, only if the clones use them}

{call-to-action block, placed and sized like the DNA}

{hashtag trailer, 3-5}

**Hashtags:** #tag1 #tag2 #tag3
**Tags (paste into YouTube Studio):** tag one, tag two, tag three, ...
```
Hard rules:
- **Length** within ±30% of the DNA median. Never 600 words where winners write 100.
- **Specificity**: every description names the specific person, place, object or event. "The story of a
  forgotten king" is banned; "The story of Charles II of Spain" is required. (Vague loses: "Why It Sucks to Be
  a Shark" -> "Why It Sucks To Be Born As a Greenland Shark".)
- **Emotional engine**: the description carries the video's engine (morbid curiosity, empathy, fascination,
  outrage, aspiration, fear, vindication). A vindication video's description must not read curiosity-only. If
  the engine dies in the metadata, the metadata is dead.
- **Hashtags: 3-5, never more**: past 5, YouTube ignores all of them.
- **Tags: 15-30**: corpus-overlapping keywords first, then market neighbours. Every tag traces to the corpus
  or a genuine neighbour. No trademarked terms unless the video is about that trademark.
- **No invented links**: use `{{PATREON_LINK}}`, `{{MERCH_LINK}}` placeholders.
- **Forbidden**: hype words (amazing, incredible, mind-blowing); motivational filler; vague phrasing with no
  WHO / WHAT / WHERE; clickbait the video doesn't pay off or fake urgency; copying a competitor's description
  near-verbatim (match the pattern, never the words).

### 5. Save and show
Write the full brief to `scamper/<Niche>/exports/{slug}/brief.md` in the workspace (same slug as `scamper-export`:
channel name + date). If a brief exists there, add a dated section instead of overwriting. Show the first
video's block inline so the user doesn't need to open the file.

```
Brief saved. Next: give me another title and I'll write it with the same DNA, paste a correction and I'll redo
just that video, or hand this to the script writer with the session export.
```

## What this skill does not do
- Write scripts, research new niches beyond the given source + clones, make thumbnails, or publish. The user
  pastes the metadata.
