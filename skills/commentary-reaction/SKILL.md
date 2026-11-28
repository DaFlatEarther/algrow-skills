---
name: commentary-reaction
description: Edit a clickbait commentary / reaction video from a finished script that mixes a YouTube link and time ranges ("4:20-4:37", "(0:00–0:58)") with narration paragraphs. Source clips play with their own sound in a white frame over a blurred copy of themselves; the narration plays over fast full-screen B-roll (about a third of it the interview itself), with white uppercase captions throughout, a film burn into narration and a fade through black into clips. Use it when someone pastes such a script, or asks to "take the video at that timestamp and put footage over the narration". Writing the script is commentary-script; script plus edit in one go is commentary-video.
---

# Commentary reaction video

A pasted script in, a finished commentary edit out. The script alternates **source clips** (a YouTube link plus time
ranges) and **narration blocks**. The look below is fixed (it was approved on the first video made this way); change
it only when the user asks. The content is never fixed: every video finds its own clips and B-roll.

Docs (read with studio_skill, doc): `edit.md` (exact frame layouts, captions, transitions, sound levels and how to
place everything with studio_edit), `pitfalls.md` (problems met on real videos and the QA defect list).

## Talking to the user
- Plain, short, friendly. No tool names or file paths. The user wants the result fast and sees progress through short
  status lines, not silence: say the total time up front (a 3–4 minute video takes about 30–40 minutes), then one
  line per stage.
- Don't ask what the look already answers. If the pasted script looks cut off, say so in one line and carry on with
  what is there. If they send a partial script "to see how it looks", build exactly that.
- **Keep the script's words exactly.** No fact-check, no paraphrase, no trimming, no "fixing" claims: these are
  clickbait commentary videos and the script is the user's.

## The locked look (and why)

| Rule | Why |
|---|---|
| **Clips** play with their **own sound** inside a thin (3 px) white frame over a blurred, darkened copy of themselves. Wide source: frame **1720 px wide** (about 90 %), top at y = 12, so the clip fills the middle and the captions sit in the blur band below it. Vertical phone video: frame **940 px tall**, top at y = 24. | Copied from the style reference (Clear Horizon, "Islamist Starts CRYING…"): the frame says "this is the real footage". Enlarged from 1500 px after the clips looked small. |
| **Narration** plays over full-screen B-roll with a slow push (scale 1.0 → 1.06). Hook block: a new shot every **2–4 s**. Later blocks: **3–5 s**. Hard cuts. | Fast clickbait pacing, not calm documentary long takes. |
| **About 35–40 % of narration time shows the interview itself** (same people, same room), taken from moments OUTSIDE the clip ranges. The rest is literal matches: the named institution, place, object. | Viewers should keep seeing the people being discussed. |
| **Captions** everywhere: white uppercase Montserrat 800, 44 px, black stroke, bottom centre, 1–4 words per group, breaking after punctuation or a pause. On narration they show the script's exact words. On clips they come from the source's own words, and a group you aren't sure of is left uncaptioned. | The reference captions everything. A wrong caption is worse than a missing one. |
| **Voice**: Stealth voice **Clive** (Stealth 2.0, temperature 1.1, speed 0.9) unless the user picks another. | The format's standard narrator. |
| **No other channel's branding**: crop away re-upload frames, logos, subscribe pop-ups and stock watermarks. | Re-uploads often box the real video inside their own frame. |
| **Transitions** (only where the picture changes kind): clip → narration = **film burn** (warm flares and a flash over the cut); narration → clip = **fade through black** (the voice eases out, the clip fades in with its sound); a **fade in from black** at the start; a **1 s fade out** at the end. Two clips in a row join seamlessly. Transitions sit on top of the cut: no timing shifts. | Makes the hand-overs feel finished. |
| **Render only when asked.** Deliver by opening the project for the user (studio_show). | They review in the editor first. |

## The flow

`studio_new` (16:9, a clear name: the video title; with a video number, put it first: "188 Title").

1. **Read the script.** Split it into segments in order: every link + range or bare range is a clip (a bare range
   belongs to the last link above it); every other paragraph is a narration block. Save the list with `studio_plan`
   (segments, the exact narration words per block, the clip ranges). For the voice only, make a spoken copy of each
   block: years spelled out ("2019" → "twenty nineteen"), SHOUTED words lowercased. The captions keep the script's words.
2. **In parallel**, then one status line:
   - **Voice** (edit.md, "Voice"): all narration in one `studio_voice` call, then cut into blocks.
   - **Sources**: the linked video (or videos) with Algrow `download_video` (1080p if offered, else 720p), added to the
     project with `studio_add_media`. For a long podcast fetch from 0:00 to just past the last clip so the script's
     times stay the video's own times. **Never cut a section out with start/end**: the clip times must stay the original's.
   - **Transcripts**: `get_video_transcript` of each source, for cut points and clip captions.
3. **Inspect each source** with `studio_inspect_media` (one frame early, then a sheet across the clip ranges). Decide
   its layout (wide or vertical phone video), the crop that removes borders, logos and pop-ups (edit.md, "Sources"),
   and for a vertical video the 16:9 window that keeps both heads in frame (the "two-shot" for interview B-roll).
4. **Clip cut points.** `studio_analyze_media` on the source gives its silences and picture cuts; the transcript gives
   the sentences. Move every clip edge to a sentence end within about **3 s** (a pause of at least **0.25 s**): never
   cut a speaker mid-sentence. When two clips touch (0:58 / 0:59), end one and start the next in the same pause, so
   nothing is lost or repeated. Tell the user which edges moved.
5. **B-roll.** For each narration sentence write what the viewer must literally SEE (edit.md, "B-roll"). Then source:
   interview moments from the source outside every clip range (35–40 % of narration time); the user's own footage;
   free licensed stills and clips (Wikimedia Commons, public-domain archives); `generate_image` for what can't be found
   (costs credits: ask first). Look at every candidate range with `studio_inspect_media` for internal cuts, burned-in
   text, lower thirds, time tags, watermarks and "subscribe" overlays; `studio_analyze_media` lists a source's hard
   cuts so you can pick clean ranges without looking at every frame. Only clean ranges go in.
6. **Place everything** with `studio_edit` (edit.md has the exact items): clips with their frame and blurred backdrop,
   narration audio per block, B-roll shots cut on the first word of the phrase each one illustrates (a shot shorter than
   its slot is slowed with `rate`, never below **0.5×**; otherwise pick a longer range), captions, transitions, the fade
   in and fade out. One section per batch, `dry_run` first for a big batch.
7. **Check** (pitfalls.md has the defect list): `studio_review` and `studio_look` at every clip (start, middle, end),
   every B-roll shot's middle, one film burn and one fade through black, and the last second. Look for logos or
   watermarks, black or wrong shots, faces cut out of the two-shot, captions over the clip frame, and a missing fade at
   the end. Fix and look again.
8. **Deliver**: `studio_show` the project, then a few short lines: the length, the clip order, the voice, any cut
   points you moved, any uncaptioned stretches. Say nothing was rendered. When they ask for a file: `studio_render`
   (1080p), then `studio_look` with `source: "export"` at a few moments.

## Before you deliver
- [ ] Every narration word is in its voice block (compare the voice's words with the script; re-voice a block that
      drops or garbles one).
- [ ] No clip starts or ends mid-sentence; touching clips share one cut.
- [ ] Interview share of narration time 35–40 %; no interview moment shown twice; none taken from inside a clip range.
- [ ] No logo, watermark or other channel's frame anywhere.
- [ ] Captions: script words on narration, nothing guessed on clips, never over the clip frame.
- [ ] Film burn on every clip → narration cut, fade through black on every narration → clip cut, fade in at 0, fade out at the end.

## Not in the app yet
- **Voice settings**: `studio_voice` doesn't take the Stealth model, temperature or speed. Use the Clive voice with its
  defaults and say so; Algrow's own voice generator (`generate_tts`, provider stealth, stealth_model 2.0,
  temperature 1.1, speaking_rate 0.9) makes the exact voice, but its file has to be added to the project by the user.
- **Narration between clips**: the project voice-over is one track that plays from 0, so the narration is placed as
  ordinary audio clips cut from it (edit.md, "Voice").
- **Saving a YouTube download straight into the project**: `download_video` returns a link. If the file can't be
  added, ask the user to save it and drop it in.
- **Stock-video search** (Pexels / Pixabay / free stock channels): use the source's own interview footage, the
  user's footage, licensed stills and generated pictures.
- **Word-level transcription of the source with confidence scores**: clip captions come from the YouTube caption
  lines, so leave out any line that looks wrong rather than guessing.
- **Animated push-in on footage**: clips take a fixed zoom. Give each B-roll shot a slightly different fixed zoom
  (1.0–1.06) and aim it (edit.md); a still can push inside an HTML scene.
