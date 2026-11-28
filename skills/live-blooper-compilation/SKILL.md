---
name: live-blooper-compilation
description: Make a funny "caught live" compilation ("Live News Bloopers That Took A Hilarious Turn!" style): news bloopers, live TV fails, weather chaos, animals or kids crashing the broadcast, streamers or reporters caught off guard. Give a title or topic (and optionally a reference video and a length); the agent finds the original clips, writes a narrated cold open and one punchy setup line per clip, and edits it with comic word pops, yellow dialogue subtitles, red pointers, stamps, emoji, sound effects, bleeps and a watch-next end card.
---

# Live Blooper Compilation

Viral live moments, one narrator quip each, then the moment plays. Modelled on "Live News Bloopers That Took A
Hilarious Turn!" (youtu.be/zOHaIve5DWw: ~25 bloopers in 10:44, comic word-pop intro, yellow dialogue subs, red
arrows, bleeps, a watch-next end screen). The approved build is a 2-minute "Live TV Moments That Went Hilariously
Wrong".

Doc (read with studio_skill, doc): `details.md` (clip hunting and vetting, cuts, the script, graphics and their
placement, sound and music levels, the description, traps).

## Rights (read first)
This format is built from other people's broadcasts, so it is an exception to "never recut other people's videos",
under these rules:
- Original uploads first: the station, network or the person's own channel > big official outlets on YouTube > clean
  re-uploads (say so on delivery). Never another compilation's edit.
- **Short clips**: at most ~20 s of clip per block, narration on top, never a full segment. Network TV clips risk
  Content ID claims.
- **Credit** every block on screen ("<Station> / <Uploader>") and in the description.
- Footage comes from files the user provides or Algrow `download_video` (deferred: ToolSearch).
- Keep the station's own bug; crop other channels' logos, uploader tags and burned-in captions.

## Input and defaults (don't ask; say the defaults in one line)
| Input | Default |
|---|---|
| title / topic (any "caught live" theme) | a "Live TV Moments That Went Hilariously Wrong"-style title on a fresh theme |
| reference link | none; if given, study it and beat it with fresher clips (at most a third of our clips overlap with it) |
| length | **10 min** (the reference format); "2 min" = a preview |
| voice | `studio_voices`, search "Carter" (sarcastic, punchy male); if absent, the closest |

Say the time up front (2 min ~ 1-1.5 h, 10 min ~ 3-4 h, mostly clip hunting) and one line per stage.

## Locked look
| Rule | Why |
|---|---|
| **Cold open ~8-9 s**: flash cuts (~1.2 s each, white flash + whoosh) of the best moments under the narrated title; every spoken word pops on screen in Komika, key words red/yellow and bigger; an impact on frame 0, a boom on the punch word; funky music. | Hook in the first seconds. |
| **One block per clip**: dip cut + transition whoosh > a narrator setup line (8-16 words, 5 s or less) over the clip's opening with the clip ducked to 0.12 > the clip with its own audio. Never explain the joke; the line ends before the gag. | The reference's rhythm: quip, then let it play. |
| **Yellow dialogue subs** (Montserrat 800, #ffe11a, dark outline, no box) for clip speech only, never for the narrator. | Reference look; no solid subtitle boxes. |
| **Red graphics on the gag**: a quoted nickname on a spinning triangle that follows the target ("THE REAL BOSS"), a curved arrow ("INCOMING!", "WATCH HER"), a grunge stamp + shake ("STOLEN!", "OUCH!"), one emoji pop near a block's end, punch-in + boom on the hit. 1-3 per clip, last word red. | What makes it feel edited. |
| **Every graphic and cut has its own sound**, peak-aligned; one file at most twice in any 180 s; no back-to-back repeats. Music only under the narrator lines (bed 0.16). | "Repeated audio effects" was a client note; the voice sits at least 15 dB over the music. |
| **Credit** bottom-left "<Station> / <Uploader>", unless the station bug already sits there (then none). | Credits the source; foreign branding fails QA. |
| **Bleep** profanity in clips; the first 30 s clean. | Ad suitability. |
| **End card** "WATCH THIS NEXT!" over a blurred muted clip, two end-screen slots + a subscribe ring, the narrator's CTA line. | Reference ending. |

## Pacing
Blocks run 16-21 s (voice 3-5 s + the clip's best 12-18 s, at most 2-3 jump cuts per clip, each with a white flash and a
click). About 3 clips a minute: 2 min > 6 clips, 10 min > 26-30. Strongest clip first, second-strongest last ("And
finally..."). Mix the types (kids, animals, glitches, falls, pranks, anchors breaking) and never two of one type in a row.

## The flow
Make the project: `studio_new` with `skill: "algrow:live-blooper-compilation"`, landscape 16:9, a clear name.
1. **Credits**: `get_account`; voicing needs about 3x the script's characters. Short: tell the user first.
2. **Reference** (if given): `get_youtube_video_data` + `get_video_transcript`; list its clips in the plan (`studio_plan`).
3. **Hunt clips** (`details.md` §1): `youtube_search` from several angles, official uploads first, 720p or better. Note
   each pick in the plan: id, station, what happens, gag time.
4. **Download** (`download_video`, into `sources/`, `studio_add_media`), then `studio_inspect_media` sheets and the
   transcript. The gag must be on screen.
5. **Cuts** (`details.md` §3): per block the setup part (under the narrator) and the payoff, any jump cuts, crops,
   bleeps, plus one 1.4 s flash cut of each peak for the cold open (6-8; for 10 min the 7-8 strongest), the peak frame
   inside it so the zoom-out lands on it.
6. **Script** (`details.md` §4): line 0 = the narrated title hook, one line per block, the last = the end-card CTA.
   Voice it in one take (`studio_voice`); check every line's words came out.
7. **Graphics** (`details.md` §5-6): positions from a frame of each cut; moving targets with keys every ~0.5 s.
8. **Assemble** with `studio_edit`; land within 10 s of the target length by trimming or adding clips.
9. **Check**: every graphic's point on its frame (tip on target, nothing on a face) with `studio_look`; the mix (peak
   at or under -1 dBFS, the voice at least 15 dB over music and over the ducked clip); every subtitle line read. Render,
   `studio_review` inspect, fix.
10. **Deliver**: `studio_show` the project, the description (`details.md` §8), and a reply: the length, the clips in
    order, defaults chosen, bleeps and anything from a re-upload. If something visual is unverified, say so in one line.
    Hand over the final file when the user asks.

## Not in the app yet
- A sound-effects and music library (whooshes, pops, stamps, booms, crickets, "awkward", record scratches; Kevin
  MacLeod beds): ask the user for files they have the rights to; without them, no SFX or beds, and say so.
- A bleep tone: mute the word range (split, volume 0) and lay a user-supplied beep there if there is one.
- Object tracking: keys every ~0.5 s by hand from frames.
- Word timings for clip speech: the source's YouTube transcript times, then each subtitle checked on frames.
- A mix analyser (peak, voice-over-music margin): read the loudness from `studio_render` and listen-check by measuring
  sections with `studio_analyze_media` on the render.
