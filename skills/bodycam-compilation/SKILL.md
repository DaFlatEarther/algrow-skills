---
name: bodycam-compilation
description: Make a police bodycam compilation ("15 Craziest Police Bodycam Moments" style) from real, publicly released bodycam, dashcam and CCTV footage. Give a title, a reference video and a length; the agent picks the incidents, scores every strong moment, opens on a 3-4 minute no-narration montage of the best of them, gets that intro approved, then pays off each teased incident in full with minimal dry narration.
---

# Bodycam Compilation

A compilation of real police incidents: pursuits, crashes, arrests, arguments, standoffs, traffic stops that
turn. Modelled on "Most Dangerous" ("15 Craziest Police Bodycam Moments") with the Right Turn look on top
(`look.md`). The run has two stages: **stage 1** builds only the intro and stops for the user's approval;
**stage 2**, the full edit, starts only when they say "go ahead", with exactly the intro they approved.

Docs (read with studio_skill, doc): `footage.md` (sourcing, the moment log and scores, the montage and payoff
map, crops, credits, clip captions), `look.md` (the Right Turn kit as scenes: hook, title cards, labels, COMING
UP, evidence boards), `qa.md` (defects by priority, the description file).

## Rights (read first)
This format is built from other people's footage, so it is the one exception to "never recut other people's
videos", under these rules:
- Only **public-record footage released by the agency** (the department's own upload first), or a local
  station's / Law&Crime-style full raw upload of that release. Never another compilation channel's edit (Most
  Dangerous, BodyCamBust, PoliceActivity cuts with music): their cuts, narration and music are theirs.
- Every shot carries the **releasing agency's credit**; the description lists every source with its link.
- Footage is transformed: selected, reordered, narrated and labelled. No full raw uploads re-posted.
- Footage comes from files the user provides or Algrow `download_video` (deferred: ToolSearch).
- The description ends with the disclaimer in `qa.md`.

## Talking to the user
- Plain, short, friendly. No tool names, paths or jargon.
- Input: **title**, **reference link**, **length** (minutes). Length missing: 10 min, say so in one line. Don't ask
  anything else; pick the incidents yourself. The only stop is the intro review.
- Say the time up front for both stops: the intro review (all sources downloaded and scanned, intro built: the
  longest wait) and the finished video after the go-ahead. One line per stage after that.

## Structure: cold open + delayed payoff (every video)
Show the action before explaining it. Rank footage: strongest visual action > immediate attention > conflict and
tension > surprise and curiosity > emotional intensity > clear storytelling > minimal narration.

| Phase | What plays | Narration |
|---|---|---|
| 0 Hook | 6-12 s of ~2 s flash cuts of the strongest moments of different incidents, each matching its words; red word captions; card row on "There are N ..." | the hook block only (look.md); no greeting or channel intro |
| 1 High-intensity opening | **at least 180 s (target 3-4 min)** montage of the strongest excerpts from anywhere in the sources, incidents mixed, hard cuts, source audio; "COMING UP..." on its first excerpt | **none** |
| 2 Incident reconstruction | back to a teased incident: lead-up and enough original footage to show what is happening | minimal: when, where, why police came |
| 3 Escalation and context | dialogue, pursuit, confrontation, turning points, in source order | only where needed to follow it |
| 4 Full payoff | the teased moment again, in full and in context, then the outcome the footage has | concise, factual |
| 5 Remaining incidents | incidents not teased, ordered for variety (not three pursuits in a row), strongest last | minimal |

Phases 2-4 run once per teased incident, one at a time. Biggest payoff late.

**Opening rules**
- Pick from the moment log across the WHOLE of every source: take the strongest moment even 40 minutes in.
- Mix incidents. Start each excerpt close to the action with just enough context to read it. Keep natural audio:
  commands, arguments, sirens, impacts, reactions.
- Excerpt length fits the action: typical 5-15 s, major action 10-25 s, context or escalation 5-20 s.
- Never the same moment twice in the montage. Never give away every outcome: cut before the result.
- Reach 180 s with genuinely strong footage. **Never pad.** If strong material runs out the opening is shorter:
  say why in the plan and the delivery note. Under ~9 min total, use about 35 % of the runtime (180 s would eat
  the payoffs).
- Every excerpt carries an incident ID (`I1`) and verified source in/out times; every teased moment comes back in
  full later (the payoff check in `footage.md`).
- **Animate the intro.** Plain clips are too flat ("the intro is too flat, need something like the reference with
  animations to hook audience"). Study the reference's first minute (`get_video_frames`) and copy its moves:
  a 911 / call audio card (photo windows, a red waveform, typed words), a "PAUSE" freeze with target brackets
  then a photo and a red name, red arrow labels on people ("TEXAS RANGERS", "HER LAWYERS"), glitch `[ TAG ]`s, a
  slammed stamp, hand-drawn circles, a typed dateline, red quote labels on key lines, white flash cuts, a slow
  punch-in on every excerpt, and a music bed. Labels never on faces; a quote never hangs into the next excerpt.
  The montage carries no white captions (red hook words only).
- **Set the video apart**: a research sub-agent finds verified facts the top ~10 videos on the topic don't have,
  plus an attributed under-told angle; use them in the hook, boards and narration.

**Payoff rules**
- Every teased incident returns with lead-up, escalation, turning points and the available resolution, in source
  order. Don't hold back context that changes what a moment means.
- Don't promise a resolution the footage doesn't contain. If it ends early, say so, or give the outcome from
  police or court records.
- Never present separate incidents as one event: each keeps its own credit, with a narrated bridge between them.

**Narration**
- Minimal: about **10-20 % of the runtime**, 0 % in the opening, 25 % at most.
- Allowed: essential context (when, where, who, why), short bridges, clarifying a confusing development, a factual
  outcome the footage can't show, the 3-minute checkpoints.
- Never: long intros, play-by-play of what's on screen, repeating dialogue the viewer can hear, constant
  interruptions, speculation about motive or guilt, sensational commentary, cliffhangers the footage can't back.
- **Checkpoint every ~3 minutes** after the opening: a quick recap (who, what has happened, what's at stake) ending on
  a true retention hook ("Stay with this, because the box-in is about to go very wrong"). It must happen in the next
  minutes of the video.
- **Each block 40 s at most** (checkpoints usually 10-20 s).
- **Narration rides on the clip that is playing.** No B-roll, no cutaway, no stock: split the clip where the voice
  starts, the same source keeps running at 1.0x with no push, its volume down to a low bed (about 0.22, i.e.
  13 dB under), and the next clip starts exactly where the voice ends.
- **Never over a peak.** A crash, hit, fight, chase climax, key line or reveal plays with its own sound. Put each
  block in the nearest calm stretch (radio chatter, waiting, procedural talk) and shorten the line to fit. If a
  stretch is peak after peak, skip that checkpoint.

**No calm footage (anywhere)**: every second shows action, tension or the people involved. Never vlog-like
footage (the subject's own vlogs, scenery, empty roads, slow drives, establishing shots, calm talk). Introduce a
person over the clip of them in action; a quote from their social media becomes one narrated sentence over that
footage. ("Calm clips right after the hook look like a vlog, not the chaos": viewers leave.)

**Accuracy**
- Never fabricate footage, dialogue, reactions, outcomes or timecodes. Never rearrange an incident so it reads
  falsely; a montage excerpt must not suggest what the full footage contradicts (who started it, who got hurt,
  whether the person complied).
- Allegations stay allegations ("according to police"). Mark verified vs interpretation.
- Avoid private information: readable IDs, addresses, plates, phone numbers, close-ups of bystanders, minors.

## Locked look
- Bodycam fills the 16:9 frame (cropped, no border), **hard cuts** everywhere, short audio fades only. Clips at
  1.0x; reframing, zooms and speed changes only to make something clearer.
- **Agency credit** bottom-right on every clip: Montserrat 800, 22 px, white caps, shadow.
- **Captions on**, white uppercase Montserrat 800, 44 px, black stroke, 1-4 words, lifted to 78 px from the bottom
  to clear the credit. Narration: `studio_captions` (exact script words). Clip dialogue: verified words only
  (`footage.md`, "Clip captions"). A wrong caption is worse than none.
- **Voice**: `studio_voices`, search "Clive" (a dry, deadpan British male storyteller); if absent, the closest
  calm dry male voice. Slightly slow delivery.
- **Right Turn look** (`look.md`): VHS footage look, narrated hook with red words and a card row, an incident title
  card, red name and quote labels, COMING UP flash-forwards, evidence boards for what footage can't show, censoring,
  a closing board and next-video CTA.
- **Boards never replace a playing clip**: only for context footage can't show (what brought police, records,
  charges, court outcome, sentence, lawsuit, what happened after, bridges). Checkpoints still ride on the clip.
- **Audio**: original dialogue and ambient sound stay, every clip levelled to the same loudness. No music except
  the intro bed (or where the user asks), sparingly. Never a sound effect that changes what happened.
- **No other channel's branding**: crop away re-upload logos, their "Coming up" tags, subscribe pop-ups, intro
  animations, mugshot or end cards; skip blurred-document stretches. The bodycam's own timestamp may stay.
- **Watermark**: the user's channel name, faint, mid-frame, once they give one; none until then.

## Story count and balance
| Length | Opening | Incidents (teased) | Per incident after the opening |
|---|---|---|---|
| up to 8 min | ~35 % of runtime (say why) | 3 (all 3) | ~1.5 min |
| 8-15 min | 180-210 s | 4-6 (3-5) | ~2 min |
| 15-30 min | 180-240 s | 6-9 (4-6) | ~2.5 min |
| 30-60+ min | 210-240 s | 10-15 (5-8) | ~3.5 min |

Narration words ~ 0.15 x (runtime s - opening s) x 2.4. The voice often reads faster than 2.4 words/s, so plan the
footage first and size the narration after it. Land within 10 % of the asked length; say the final length.

## The flow
Make the project: `studio_new` with `skill: "algrow:bodycam-compilation"`, landscape 16:9, a clear name.

### Stage 1: the intro (ends at the user's review)
1. **Reference**: `get_youtube_video_data` + `get_video_transcript`; `get_video_frames` on ~10 moments to confirm the
   look, how its first minutes open and how stories hand over. Note theme, tone and story list in the plan
   (`studio_plan`).
2. **Shortlist incidents** that fit the title: viral ones with a payoff (clearly funny or crazy, or high-intensity).
   Reference incidents are allowed but always from the original release, never the reference's edit; at least
   half fresh. Search per incident (`youtube_search`, `footage.md`). Shortlist a few more than needed: final picks
   come from what the footage shows, not titles.
3. **Facts** per incident: department, city/state, date, outcome, from the release description and news. Into the
   plan, with sources. "According to police"; never invent charges.
4. **Download** each source (`download_video`, 1080p, `start`/`end` for long releases; save the returned file into
   the project's `sources/` folder, then `studio_add_media`). **One download per output file at a time**: two at
   once on one name truncated a video at 6:40. Check the video and audio lengths match (`studio_analyze_media`).
5. **Inspect every source end to end** (`footage.md`): `studio_inspect_media` sheets across the whole length,
   `studio_analyze_media` (loud stretches, cuts, silence), the full transcript. Find logos, overlays, blurred
   patches, intro/end cards; decide each source's crop and credit. Save what you saw with `studio_note_media`.
6. **Moment log** (`footage.md`): every significant moment, confirmed on 1 s frames, with incident ID, source,
   verified in/out, type and action, seven 1-10 scores. Pick the incidents, the opening and the payoff map from it.
   The intro is locked before the body is written, so check now that every teased moment has a fuller stretch
   around it (lead-up, outcome) for its payoff.
7. **Build the intro**: the hook block (one narration block, 30-38 words, at least 200 characters; the only line
   voiced in stage 1, `studio_voice`), the incident cards, the hook's flash cuts, the card row, the first COMING UP,
   then the montage clips with `studio_edit` (in/out from the log, edges in pauses, never mid-word). Check: the
   payoff check (intro mode), the self check in `qa.md`, every excerpt read on frames as a sequence (no outcome
   given away, every excerpt reads without narration, no two incidents look like one), every caption against the
   source transcript. Then `studio_show` the project.
8. **Stop: the user reviews the intro.** Send a short list: total length (and the reason if under 180 s), each
   excerpt in order (number, incident, what it shows, source in/out), what is held back for the payoffs. Then wait.
   No narration, voice or body edits until they say "go ahead".
   - Changes ("swap 3 and 5", "cut the crash shorter", "use the fight from incident 2", "make it longer"): edit just
     those clips (a new source gets downloaded and inspected first), re-run the payoff check, check the changed
     excerpts and their captions, tell the user in a line or two, wait again. Keep the plan's opening table in step.
9. **"Go ahead" = lock the intro**: record in the plan each excerpt (clip id, source, url, in/out, incident) and the
   approval time. From now on the montage stays exactly as approved; a later change only on the user's request, shown
   and re-approved. Then run stage 2 to the end without stopping.

### Stage 2: the full edit
10. **Script the body** (narration and incident clips only, starting with the first incident's setup; the intro is not
    repeated). Writing rules in `footage.md`; Right Turn moves (doom foreshadowing, tease + COMING UP at each
    incident's end, boards for records and outcomes, the closing board and CTA) in `look.md`. Run the payoff check on
    the script: no FAIL before voicing. If a teased moment can't be paid off, tell the user and propose a fix. Never
    change the approved intro yourself.
11. **Voice** the blocks (`studio_voice`; each request at least 200 characters, so keep blocks at least ~120 characters
    and never two tiny blocks side by side: fold an incident's context into one block). Check every block: under 40 s,
    no missing words.
12. **Cut points**: edges in the printed pauses; keep "wanted person" type openers, end after a full line, extend a clip
    to include a payoff action (the suspect bolting).
13. **Assemble** the body with `studio_edit`, overlays per `look.md` (a title per incident, names, quotes, COMING UPs,
    stickers, boards). Run the payoff check (full mode) until no FAIL.
14. **Check** (`qa.md`), render, review, fix. Re-run the payoff check after any cut change.
15. **Deliver**: the render, the description file, and a report: length, opening length (and why if under 180 s), the
    montage in order with each excerpt's incident, the payoff map, incidents in order, narration share, sources,
    moved cuts, uncaptioned stretches, anything heavily cropped (soft), missing outcomes or other limits.

## Optional extras (only when the user asks)
- **Hook narration inside the cold open** (~20 s after the first clip): one more block riding on the first teaser's clip
  (bed 0.22), a bit quieter (about -3 dB) and faster (1.1x) than body narration. It is part of the approved intro.
  Tease, never give away a payoff.
- **Subscribe call** (exactly one per video, after the second arrest): a narrated line plus a scene: a red SUBSCRIBE
  button, a cursor click, grey SUBSCRIBED and a ringing bell, 5 s, from 0.5 s before the phrase, above the captions.

## Not in the app yet
- Per-clip loudness levelling (EBU R128 per clip to -15 LUFS): set each clip's volume from `studio_analyze_media`
  loudness instead; the final render levels the whole mix.
- Word timings for clip dialogue (Whisper on source windows): use the source's YouTube transcript times and check
  each caption on frames.
- A loudness-peak finder over a whole source: use `studio_analyze_media` plus the transcript and frames.
- Pixel mosaic over a moving area and freeze frames from an exact frame: approximate (crop away, a blurred box scene
  held over the area, or a slowed clip) and say so in the note.
- The RGB split on footage (red ~4 px left, blue ~4 px right): use the grade, halftone and vignette overlay only,
  and say so in the note.
- A built-in music or sound-effects library: ask the user for files (Kevin MacLeod, incompetech.com, CC BY 4.0, fits
  arrests: "Hitman"), or go without.
