---
name: streamer-moments
description: Make a ~15-minute narrated streamer compilation ("15 Times Streamers Called 911 Live" style) from real Kick, Twitch and YouTube stream footage. Give a "Times Streamers..." title (and optionally a reference video); the agent picks 12-14 viral moments, finds the original streams, writes a cheeky narrated script with joke bridges between stories, and edits it full-screen with streamer credits, captions and bleeps.
---

# Streamer Moments

A ~15-minute compilation of viral stream moments, modelled on Nocty's "15 Times Streamers Called 911 Live":
full-screen stream clips, a cheeky narrator, and one joke bridge handing each story to the next.

Doc (read with studio_skill, doc): `details.md` (sourcing and titles that lie, crops and credits, the script shape,
facts and safety, profanity, clip captions, QA, the description file).

## Rights (read first)
This format is built from other people's streams, so it is an exception to "never recut other people's videos",
under these rules:
- Source **the streamer's own upload or VOD first**, then clean full-VOD re-uploads; never another compilation or
  commentary channel's edit (their narration, music and cuts are on the audio).
- **Short clips**: 5-15 s each, narration on top; never a full segment.
- **Credit** on every shot ("<Streamer> / <Platform>") and every source in the description.
- Footage comes from files the user provides or Algrow `download_video` (deferred: ToolSearch).
- Claims are the streamer's account ("he says"); never accuse an identifiable non-streamer.

## Talking to the user
- Plain, short, friendly. No tool names or paths.
- Input: a **title** ("15 Times Streamers Got Robbed Live..."), optionally a **reference link**. **Length is always
  ~15 min** (land 13:30-16:30) unless the user names another. No title: pick a fresh "Times Streamers..." topic with at
  least 12 sourceable moments and say it in one line. Don't ask anything else.
- Say the time up front (~2-2.5 h, mostly sourcing 13 stories) and one line per stage.

## Locked look
- Stream footage **full screen**, **hard cuts**, short audio fades only.
- **Keep the streamer's own overlay** (KICK.COM/N3ON, @JACKDOHERTY tags); crop other channels' logos, pop-ups, end
  cards. The reference keeps stream tags; foreign branding fails QA.
- **Credit** bottom-right on every shot: `<Streamer> / <Platform>` (Montserrat 800, 22 px, white caps, shadow).
- **Captions on**: white uppercase Montserrat 800, 44 px, black stroke, 1-4 words, lifted to 98 px from the bottom so
  they clear bottom-centre stream tags. Clip captions = verified words only (`details.md`).
- **Bleep** profanity in clips; the first 30 s clean; cut around slurs entirely.
- **Narration over the same stream**: the picture under a narration block is that story's stream, from moments
  outside every clip window, muted, with a slow push (zoom 1.0 > 1.06). Viewers keep seeing the people involved.
- **Voice**: `studio_voices`, search "Clive" (dry British male); if absent, the closest dry, quick male voice.
  Streamer names it misreads get respelled in the voiced script only (N3on > "Neon"); captions keep the real spelling.
- **No number cards.** A teaser, then every story hands to the next with one narrated joke bridge.
- **Deliver the project, not a final file.** Render for the checks; hand over the final file when the user asks.

## Story count and balance
12-14 stories at 55-75 s; ~45-50 % narration (about 3.0 words/s > ~1,100-1,300 narration words), clips ~7-8 min.
Strongest story first, second-strongest last, the same streamer never twice in a row.

## The flow
Make the project: `studio_new` with `skill: "algrow:streamer-moments"`, landscape 16:9, a clear name.
1. **Credits**: `get_account`; voicing needs about 4x the narration characters (two takes). Short: tell the user
   before voicing.
2. **Reference** (if given): `get_youtube_video_data` + `get_video_transcript`; its chapters list moments. Note theme,
   tone and moments in the plan (`studio_plan`). Reference moments are allowed (source the original); at least half
   fresh.
3. **Pick and verify moments**: per moment find the original (`details.md` §1), confirm it in the transcript, because
   titles lie, and note who, where, when and what they say in the plan.
4. **Download** right after picking (`download_video`, 1080p; a long VOD with `start` 0:00 and an `end` just past the
   last moment you need, so clip times stay in the video's own time). Write while they run. One download per output
   file at a time; at most 3 in parallel. Save each into the project's `sources/` folder and `studio_add_media`; check
   video and audio lengths match.
5. **Inspect**: `studio_inspect_media` every ~30 s across each source and around each moment (`studio_note_media`).
   Decide crops (only for foreign logos) and credits. Look before writing setup lines (a script said "car" until a frame
   showed a party van).
6. **Script** (`details.md` §4). Plan the clip windows and the narration B-roll ranges (same stream, outside every clip
   window) in `studio_plan`.
7. **Voice** (`studio_voice`; requests at least 200 characters, so blocks at least ~120 characters and never two tiny
   blocks side by side). Check every block for missing words.
8. **Captions and edges** (`details.md` §6-7): clip edges in pauses, bleep ranges, verified clip words.
9. **Assemble** with `studio_edit`: narration blocks with their B-roll anchored on phrases (avoid numbers in anchor
   phrases), clips, captions (`studio_captions` for narration), credits. Trim or extend clips to land 13:30-16:30.
10. **Check** (`details.md` §8): `studio_review`, `studio_look` at every story's start, every bleep and a frame where a
    caption sits over a stream tag; read every clip's captions (last words present, nothing guessed). Render, review,
    fix.
11. **Deliver**: `studio_show` the project, write the description (`details.md` §9), reply with the length, the stories
    in order, bleeps, uncaptioned stretches and anything sourced from a re-upload.

## Not in the app yet
- A bleep tone (1 kHz at speech level over the muted word): mute the word range (split the clip, volume 0 for that
  part) and, if the user gives a beep sound file, lay it on the audio track there.
- Word timings for clip dialogue (Whisper on clip windows, boosted re-transcription with name prompts): use the source's
  YouTube transcript times, compare, caption only the sure words and check them on frames.
- Checking the Algrow voice balance by character count: `get_account` shows credits; ask the user if unsure.
