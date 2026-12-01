# Making the video: script, voice, footage, music, plan

All commands run from the project folder: `cd "<project>"` once, then `tools/sv ...`.

## 1. Script (content mode decides)
- **The user gave a script**: it is final. Save it to `script/script.md` unchanged. Only fix obvious typos / doubled words
  and list each fix in the delivery note. Do not "improve" it, shorten it or add a hook - the length follows their words.
- **The user gave a voice file** (+ maybe its script): copy it to `vo/part1.<ext>`, transcribe with tools/sv words (if they
  gave the text, save it as `vo/part1.txt` first so captions are spelled right). No voicing step. If the audio is noisy
  or has long silences, tell them in the note; never re-voice their voice.
- **The user gave a topic** (write it):
  1. Research with web search. Every number, date, name and quote must be on at least one solid source (official,
     major outlet, encyclopedia); keep the links in `script/sources.md`. No invented quotes. Attribute claims
     ("according to...", "police say").
  2. Length: words ≈ minutes x the channel's wpm (style.json voice.wpm, else ~150). Default 8 minutes.
  3. Structure = the channel's (STYLE_SPEC: hook formula, sections, CTA, outro). Tone = the channel's (person, sentence
     length, jokes or not, questions to the viewer, open loops). Never copy the channel's own lines or topic angle.
  4. Hook: the first 2 sentences must make leaving feel like missing something (the channel's hook formula, applied to
     this topic). Open loops through the body, payoffs saved for later sections.
  5. Write it for the ear: short sentences, numbers as they are spoken ("fifteen hundred" is fine; digits are fine too).
  6. Save `script/script.md` (with [SECTION] markers and notes for visuals), then the voice texts `vo/part1.txt`,
     `vo/part2.txt`... split at paragraph ends, ~1,000-2,000 characters each (a bad take costs less to redo).
  7. Self-check before voicing: hook strong? every section earns the next? facts sourced? length right? reads aloud
     without tongue-twisters? no topic the user would be embarrassed by?

## 2. Voice (topic or script modes)
- Credits first: `tools/sv credits` (Stealth 2.0 uses 2 characters per character of script; purchased characters still
  count after a plan runs out). Not enough -> tell the user how many are needed before voicing.
- Choose: `tools/sv voices american male` (or british / female / deep / calm ... - words from the spec's voice
  description) lists matching Algrow Stealth voices. Voice the same ~300-character paragraph with 3-5 candidates into
  `vo/candidates/<Name>.mp3` (+ `vo/candidates/text.txt`; each `tools/sv tts submit --text-file vo/candidates/text.txt
  --voice <Name> --model 2.0 --temp 1.1 --rate 1.0 --out vo/candidates/<Name>.mp3`), then
  `tools/sv voice research/ref/pop1.mp4 vo/candidates vo/candidates/text.txt` -> lowest score + right gender / accent
  wins; set the rate from its suggestion (0.85-1.15). The user named a voice -> use it, skip this.
- Voice each part (never overwrite a take; a retake gets a new name):
  `tools/sv tts submit --text-file vo/part1.txt --voice <VoiceName> --model 2.0 --temp 1.1 --rate <rate>
  --out vo/part1.mp3` (several parts can run in parallel).
  A DNS / network error while polling: `tools/sv tts poll --job <id> --out vo/part1.mp3`.
- `WORDS_PROMPT="names, places" tools/sv words vo/part1.mp3 vo/part2.mp3 ...` -> word timings + a diff
  against the text. SKIPPED or CHANGED words = the voice dropped / garbled them: re-voice that part (or the paragraph
  as its own part). Script match should be >= 95 %.
- Save the voice choice in style.json `voice` (so the next video for this channel sounds the same) and manifest.json.

## 3. Pictures (match the channel's mix from STYLE_SPEC "Pictures")
Plan the pictures per sentence first: `script/shots.md` = for each line, what the viewer should SEE (a concrete
noun / action from that line). Then source:
- **Real footage** (events, people, places): `tools/sv yt search "<what> footage" 10`, then download only the part
  you need: `tools/sv yt get <url> sources/yt/<name>.mp4 1:20-1:55` (start sections at 0:00 if you will use clip times
  from the whole video). Prefer official / government / press-release / public-domain uploads and the people's own
  channels. Avoid movies, TV series, music videos, sports broadcasts and big-network news packages (Content ID claims)
  unless the channel itself lives on them - then keep clips short and list them in the note.
- **Photos / archive / maps**: `tools/sv commons img "<query>"` -> `tools/sv commons get "File:..." sources/img/<name>.jpg`
  (public domain / CC; credits are written for you). 1600 px+ wide for full screen. Commons video: `commons.py vid`
  (large originals are often rate-limited - have a photo as plan B).
- **Brand logos**: Commons often has none (trademarks). Cut a clean logo out of the brand's own ad / trailer frame where it
  sits on a plain dark or light area (luminance key with PIL -> transparent PNG) and use it as a `cutout` shot or an
  `image` overlay on matching footage.
- **Headline / article cards**: the headline text, author and date must be the REAL ones, word for word - open the
  article (web fetch) and copy them. Never paraphrase a headline under a real publication's name.
- **Stock video**: `tools/sv commons stock "<query>"` (needs the user's free Pexels / Pixabay key; without one, use YouTube
  footage or Commons).
- **AI images** (only if the channel uses AI art): Algrow `generate_image` with one fixed style prompt for the whole
  video (copy the channel's art style in words), 16:9; costs the user's Algrow credits - count them first.
- **Screenshots of articles / posts**: use the `headline` overlay (clean, no copyright, readable) instead of a real
  screenshot, unless the channel's look depends on real screenshots.
- Check EVERY source before using it: `tools/sv contact <file> 2 qa/src_<name> [start end]` and Read the
  sheet. Reject: watermarks / channel logos / burned-in subtitles you can't crop, wrong subject, blurry / tiny, black
  bars (crop with `crop`), letterboxed TV logos, anything graphic or embarrassing. Note the good in-points.
- Enough material: at the channel's pace a 10-min video needs ~150-250 shots. Don't loop the same clip; vary sources.

## 4. Music + sound
- Moods per section from the spec. `tools/sv music search --feel "<Feel,Feel>" --min 120` -> `get "<Title>"`.
  `profile` shows where a track is quiet / builds (use `start` to skip a slow intro). Kevin MacLeod / incompetech only
  (CC BY: the credit lines in script/music_credits.txt go into the video description). Never use copyrighted songs.
  If the channel's music can't be matched (trending songs, phonk, lo-fi beats, film scores) pick the closest mood and say so.
- Sound effects come from style.json `sfx` automatically (on transitions, punch-ins, text pops, titles...). Add story
  sounds with `sfx.extra` (an impact on a reveal, a riser into a title). Channel uses none -> `"auto": false`.

## 5. Plan + build
- Write `edit/plan.json` (engine.md). Work section by section: backbone timeline, shots on the words they illustrate,
  overlays where the channel would put them, music cues per section.
- Pace: hit style.json `pace` (the build compares). In the hook use the channel's hook formula second by second.
- Captions follow the theme automatically; turn them off where the channel does (`captions.skip`).
- Build: `tools/sv build` -> fix every ERROR, read every WARN and fix or consciously accept it (note why).
- A channel signature the engine can't do (rare): add a small component in `studio/src/custom/`, register it in
  `parts/Overlays.tsx` (`OverlayView` switch) as a new overlay type, run `tools/sv check`, and
  check it with `tools/sv stills qa/custom <frames>`. Keep it simple; no new npm packages.
