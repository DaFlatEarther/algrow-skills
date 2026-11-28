---
name: arsenal-comparison
description: Make a calm, fact-led military hardware comparison video ("USA vs India: The Full Arsenal", "Tanks of the World", "NATO fighter jets") in a bright grey 3D-studio look - one clean turning model per shot, flag and unit labels, numbered fact chips, big stat cards, chapter cards, scorecards and a closing table. Give weapon names or an "X vs Y" idea and a length in minutes.
---

# Arsenal comparison video

Learned from HIKKA's "USA vs INDIA: The Full Arsenal" (youtu.be/jcFLPYIZgLo, 25:38, 3.5 M views in two weeks; same
channel: "USA vs RUSSIA / IRAN / CHINA / VIETNAM: The Full Arsenal", "Gear Compared: USA vs X Soldier"). Proven on an
approved 2-minute test, "Tanks of the World" (its script and plan are in `script.md` and `style.md`).

Docs (read with studio_skill, doc): `style.md` (the measured look: every scene with sizes, colours, fonts, motion,
and the sound map), `script.md` (the script formula and the approved example), `models.md` (photo -> clean 3D-style
render, footage sources, credits), `packaging.md` (title formula and the "Lineup" thumbnail).

## Talking to the user
- Plain, short, friendly. No tool names or jargon.
- Input is **weapon names or a topic** (maybe a reference link) and **the length in minutes**. The user decides the
  length: if it's missing, ask that one question and nothing else. Order, facts, chips and shots are yours.
  "USA vs X" -> the reference's category chapters. A weapon class ("tanks of the world") -> chapters by bloc / region.
- **Start with the estimate**: renders needed (about one per distinct weapon; a 20-min USA vs X needs ~80-110), the
  credits they cost (`get_account` / `get_credit_balance` first), voice characters (~900 per minute of video), and the
  time (2 min ≈ 45 min; 10 min ≈ 2-3 h; 20 min ≈ 4-6 h, mostly renders). If the credits can't cover the renders, say so
  and ask before starting.
- One status line per stage with what's next.

## Locked look (and why)
| Rule | Why |
|---|---|
| **Stage**: light grey studio (#EDEDEC radial), a perspective floor grid in the lower half drifting slowly toward the camera. | The reference's whole identity. |
| **Models**: one clean 3D-render of the weapon per shot, centred, soft contact shadow, a soft glow in the side colour behind it, slow drift + push + a few degrees of turn (moves `left` / `right` / `push`). Never a raw photo when a render is possible. | Raw photos (dust, grass, buildings) looked cheap next to renders in the test. |
| **Label** lower-left: flag + coloured unit tag ("US ARMY") + huge Barlow Semi Condensed name + dark sub chip with a coloured left edge. **Chips** top-right: numbered (01, 02) dark slanted chips that slide in on the spoken word, ≤ 30 characters, CAPS. | Reference layout, measured from its frames. |
| **Colours**: side A blue `#2F5DA8`, side B orange `#E07B24`. Regional videos add green `#2E8B57`. Chapter cards always blue-left / orange-right edges. | Reference colours. |
| **Cards**: versus title ("U.S. vs INDIA / THE FULL ARSENAL", flags beside) or a flag-row title; stat cards (big coloured number counting up, flag above, dark caption bar); a "NEXT" card with 3 models of the next chapter; "CHAPTER 0N" card; end-of-chapter **scorecard** (2×2 models + blue/orange table); closing **table** whose groups light up as they are named. | All reference beats. |
| **Footage** ~5-10 % of the runtime, 2-4 s per clip, public-domain military footage (DVIDS) or official ministry uploads only, small flag + name chip, no logos. | The reference is ~90 % models. |
| **Voice**: a calm British documentary narrator at **146 words per minute** (see Voice below). Never a clone of the reference narrator. | The reference's pace and talking style. |
| **Music**: a low tech-suspense bed at about 0.11 volume (the test used Kevin MacLeod "Nerves", CC BY; alternates "Constance", "The Escalation"). Quiet whoosh / thud / click effects on graphics (style.md). | Reference has a low tech-suspense bed. |
| **Script**: calm, neutral, factual; a cold open of 3 mysteries paid off later ("And here is the missile from the start."); a "So, in the air, ..." wrap per chapter; approximate numbers ("around"). | Reference formula; the audience is nationalistic on both sides, so no winner-shouting. |

## The flow
Make the project first: `studio_new` with `skill: "algrow:arsenal-comparison"`, landscape 16:9, a clear name.
`studio_plan` holds the brief, the chapters, every item and its shot list as you go.

1. **Research** (sub-agents in parallel are fine): if a reference link is given, `get_video_transcript` +
   `get_youtube_video_data` and `get_video_frames` on its opening. Web-search every weapon: numbers in service,
   calibre / range / weight, dates, one story fact. Keep each fact with its source (SIPRI for spending and warheads,
   ministries, makers, reputable press) in `notes.md`.
2. **Script** per `script.md` (words ≈ minutes × 146). Also 3 title ideas (packaging.md).
3. **Voice**: `studio_voices` for the narrator (Voice below), then `studio_voice` with the whole script. Then check the
   take against the script (Voice check below).
4. **Models** (start right after the script, alongside the voice): per weapon, a reference photo from Wikimedia
   Commons -> a clean studio render -> check it against the photo (models.md). Bring each finished render into the
   project (`studio_add_media`) and look at it (`studio_inspect_media`).
5. **Footage**: at most one clip per ~30 s of runtime: `download_video` (ToolSearch) of a DVIDS / official upload,
   `studio_analyze_media` for its cuts, `studio_inspect_media` to pick 2-4 s that show the thing doing something.
6. **Build the scenes**: write the HTML scenes from `style.md` (stage, model shot, footage label, stat, title,
   chapter, next, scorecard, table) as scene files with variables, so each shot is one `studio_edit` add with its vars.
7. **Assemble** with `studio_edit`, every shot anchored to its words (`studio_find_words` -> `w:<index>`; the cut lands
   ~0.12 s before the first word). Insert the short silences the plan needs (about 1.0 s before each chapter's first
   line, 0.4-0.5 s after the title line, 1.2 s before the balance) by splitting the voice clip and moving the rest.
   Cadence rules below. `studio_music` for the bed; effects per style.md.
8. **Check** (QA below), `studio_render`, `studio_review` / `studio_look` with `source: "export"`, fix, render again.
9. **Title + thumbnail** per `packaging.md`.
10. **Deliver**: the render, its length, what was used (renders by source, credits spent), weak spots honestly (photo
    cut-outs instead of renders, uncertain facts, odd render details), and for the description the music credit and the
    line "Figures are approximate published values." Keep all of it in `notes.md`.

## Voice
- Reference narrator measured: ~100 Hz, 146 wpm on a test passage (154 overall), phrase-then-pause rhythm (about one
  0.6 s pause per 3.7 s), pitch range 5.5 semitones, British-sounding documentary delivery.
- Best match found: ElevenLabs "Peter - British Narrator" (multilingual v2, stability 0.38, similarity 0.8, style 0.2,
  speed 1.03): 146 wpm exactly (34.6 s vs 34.5 s on the same lines). Runners-up: Vincent Sparks (American, 138 wpm),
  Connor (151 wpm). Stock "Stealth" voices scored lower (Alistair, Nigel, Graham had the right pitch and pace but less
  of the delivery).
- In the app: `studio_voices` with "British narrator documentary male calm"; pick Peter if listed, else the closest.
  If the voices tool doesn't list it, Algrow `generate_tts` (ToolSearch) with provider elevenlabs can make the take;
  add the file with `studio_add_media` and run `studio_transcribe_voice`.
- Measure the take: words / spoken minutes within ~5 % of 146 (change speed or the script, not the pauses).

## Voice check (do it every time)
Compare the transcript (`studio_read` narration, or `studio_find_words`) with the script, block by block:
- a run of 4+ words in the take that isn't in the script (usually a repeated chunk; one take repeated 14 s mid-script)
  -> cut it out of the voice clip with `studio_edit` split + remove;
- a run of 4+ script words missing (one take skipped a whole sentence near the end of a 14-min read) -> voice that
  paragraph alone and splice it in;
- 1-3 word differences are number spelling ("sixty-six" vs "66") and are fine.
Before re-voicing anything, re-check just the flagged 6-8 s: on long takes, most "problems" turned out to be the
transcription, not the voice.

## Cadence (what the reference does)
- One model shot per item, 3-8 s; anything longer -> a second angle (`push`), a stat card on the number being said,
  or a footage clip. **No model shot over 8.5 s; no shot under 0.8 s** except deliberate flashes.
- Alternate the move `left` / `right`; the second shot of the same item is `push`.
- Chips: 1-2 per item, the facts the narrator says, ≤ 30 characters, CAPS, appearing on the word that says them.
- Stat cards for the 1-2 most striking numbers per chapter (about every 40-60 s).
- Footage 5-10 % of runtime; never two clips in a row; never over a name reveal. A clip shorter than its shot goes
  black: check its length before placing.
- Chapter boundary: scorecard on the wrap sentence -> `next` card on the bridge line -> ~1.0 s pause + chapter card ->
  first item.
- Mysteries from the cold open: show the same model and label in the cold open and again at the payoff line.
- The first shot fades in from white.

## QA (before showing the user)
- [ ] Voice check: no repeats or dropped lines left.
- [ ] No model shot over 8.5 s, none under 0.8 s (except flashes).
- [ ] Look at 12-20 frames (`studio_look`): the title, a chip moment, each chapter card, each stat, the scorecard, the
      table, the last second. The name fits on one line; the sub chip is readable; chips don't cover the model's
      important part; barrels / wings / rotors not cropped; glow colour = the item's side; the right flags.
- [ ] Every render matches its real vehicle (variant, turret, road wheels, canards); no invented text visible.
- [ ] Every number in a chip, stat card or table is in `notes.md` with a source.
- [ ] Footage: no logos, burned-in captions or other channels' branding; ≤ 10 % of runtime.
- [ ] `studio_review` after `studio_render`: every fail and warning fixed or knowingly accepted.

## Traps
- **Transcription spells numbers as digits** ("1500 hp", "120mm", "T -90") and can glue two sentences ("NATO. Russia").
  Find anchors with `studio_find_words` and its spelling, not the script's.
- **Variant mix-ups**: the T-90 render came from an Indian T-90S photo, so it had to be labelled for India too
  ("T-90 BHISHMA"). Match the label to the photo you used, or find the right variant.
- **AI text on models** (an Abrams render had "AANRD RUGER" on the barrel): acceptable when small, otherwise redo.
- **Long shots**: a 15-min first plan had 26 model shots over 8.5 s; split with a second angle, a stat card, or a
  flag-row title when countries are listed.
- **Wikimedia rate limits** after a burst of downloads: slow down, a few at a time.
- **Credits ran out mid-test**: plan the renders (and their cost) before writing the shot plan.

## Not in the app yet
- Background removal (cut-outs) for renders: ask for renders on the stage's own grey and blend them in (models.md).
- A music and sound-effects library: use tracks / effects the user has the rights to (Kevin MacLeod CC BY tracks from
  incompetech with the credit line; CC0 effects), added with `studio_add_media`.
- A Wikimedia Commons search tool: use web search / web fetch on commons.wikimedia.org.
- Automatic take-vs-script diff: do the voice check by reading the transcript.
- Thumbnail rendering from scenes: build the Lineup thumbnail as a scene and grab a still with `studio_look`, or
  hand the layout to `prefill_thumbnail`.
