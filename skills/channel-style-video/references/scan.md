# Scanning a channel -> STYLE_SPEC.md + style.json

Goal: someone who has never seen the channel could rebuild its look from the spec. Measure first, then LOOK, then write.
Everything lives in `~/Desktop/Channel Style Videos/_styles/<handle>/` (the project's `research/` links there).

## 1. Pick the 4 videos
1. `tools/sv channel <link or @handle>` -> prints the CHANNEL name first: make sure it is the channel the user meant (a wrong
   @handle wastes the whole scan; a video link from the channel is the safest input). Then the newest and the most-viewed
   long videos (free, no Algrow needed). With the Algrow connector you may also use `get_channel_videos(sort="popular",
   limit=6)` for the all-time top. "has NO long videos, only Shorts" -> make a vertical video (size [1080, 1920]).
2. Keep long-form uploads 3 min+ that are normal edited videos: skip live streams, premieres of old footage, trailers,
   community/podcast episodes, "#shorts" and re-uploads. Recent picks: newest uploads at least 3 days old.
3. pop1, pop2 = the 2 most viewed; new1, new2 = the 2 most recent. If a popular one is more than ~3 years old AND looks
   different from the recent ones, prefer the 3rd most popular from the last 2 years for pop2 (old style ≠ current style).
4. Download 720p (enough to read the edit): `tools/sv yt get <url> research/ref/pop1.mp4 - 720`, subtitles:
   `tools/sv yt subs <url> research/ref/pop1`. If yt-dlp says "confirm you're not a bot" / 403: Algrow
   `download_video(video_url, quality="720p")` (and `format="subtitles"`), then `curl -L -o research/ref/pop1.mp4 "<link>"`.
   Starter Algrow plans allow 5 downloads/hour, 1 at a time.
5. Save the 4 picks (title, url, views, date, length) in `research/picks.json`.

## 2. Measure
```
tools/sv scan research/ref/pop1.mp4 research/scan/pop1 --detail full  --subs research/ref/pop1.en.vtt
tools/sv scan research/ref/new1.mp4 research/scan/new1 --detail full  --subs research/ref/new1.en.vtt
tools/sv scan research/ref/pop2.mp4 research/scan/pop2 --detail light --subs ...
tools/sv scan research/ref/new2.mp4 research/scan/new2 --detail light --subs ...
tools/sv compare research/scan/pop1 research/scan/pop2 research/scan/new1 research/scan/new2
```
(The vtt name may be `.en-orig.vtt` / `.en.vtt` - use what exists; without subs scan.py transcribes the first 3 minutes.)
Run the 4 scans one after another, or in parallel if you can run background jobs (each takes ~2-8 min).
Optional second opinion (costs Algrow credits: ~1 credit per 4 min at low resolution): `start_video_analysis(pop1 url,
prompt="Editing breakdown with timestamps: shot types, cut pace, zooms, transitions, text/caption style (font, colour,
position, animation), graphics (lower thirds, maps, arrows, counters), colour grade, overlays/grain, music style and
where it changes, sound effects, hook structure (first 30 s), how sections are introduced, outro/CTA.")`, collect with
`get_video_analysis_result`. It can be wrong about details - trust your own sheets over it.

## 3. Look (this is where the style is found)
Open with Read, in this order: `scan/*/sheet_hook_*.jpg` for all 4 (the first 30 s, every 0.5-1 s), `sheet_hook_30_90_*`,
`sheet_body_*` for pop1 + new1, `stills/text_*.jpg` (caption / title close-ups), `transcript.txt` of pop1 + new1.
Write down, with timestamps as evidence:
- **Picture sources**: real footage (news, interviews, events), stock video, photos / archive stills, AI images, screen
  recordings / screenshots (articles, tweets, maps, Google Earth), gameplay, animation (2D / stick figures / 3D), a
  presenter on camera, memes / reaction clips. Rough % of each.
- **Framing**: full screen vs framed / split / picture-in-picture, blurred backgrounds behind vertical clips, letterbox.
- **Motion**: Ken Burns on stills (speed), punch-in zooms on words (how often), shakes, speed ramps, freeze frames.
- **Transitions**: hard cuts vs fades / whips / flashes / glitches, and where they are used (sections only? every cut?).
- **Captions**: on or off; font look (heavy sans / condensed / serif / handwritten), size, colour, active-word colour,
  outline / shadow / box, position, words per caption, upper / lower case, animation. Map the font to a Google font
  (engine.md list). Captions on only in the hook = say so (use `captions.skip` after the hook).
- **Graphics**: titles / chapter cards (look + how often), lower thirds, counters, arrows / circles, maps, headlines,
  lists, stickers / emojis, progress bar, channel logo bug, subscribe animation. Colours used (hex from the stills).
- **Colour look**: normal / desaturated / warm / cool / high contrast / B&W / film grain / VHS / vignette.
- **Hook**: what happens in the first 5, 15, 30 s (cold open? question? montage? title card?), cuts per second there.
- **Structure** (transcript + body sheets): intro length, how sections start (card / spoken / title), section length,
  CTA moments ("subscribe" at ~X min), outro, end screen.
- **Narration**: person (I / we / you), tone (dry / dramatic / jokey / urgent), sentence length, questions to viewer,
  open loops ("but that's not even the worst part"), wpm, voice gender / age / accent / energy.
- **Sound**: music genre and mood changes, how loud under the voice (scan `bed_vs_voice_db`), sound effects (whooshes on
  transitions? pops on text? risers into reveals? none?), silence used for impact.
**ONE master video - never mix styles.** The 4 videos are for checking consistency only. Pick ONE of them as the
style master: the newest normal upload (the channel's current look), unless it is a one-off (a special format, a
collab); then the next newest. Every element in our video - grade, fonts, card look, transitions, captions or not,
source tags or not, hook layout - must be something the MASTER video does. An element seen only in an older video is
left out even if it looks good. Name the master in STYLE_SPEC.md and in style.json (`"master"`), and run the side-by-side
review against it (name its file `research/ref/pop1.mp4` or set it first).

## 4. Write the spec
`research/STYLE_SPEC.md` (keep it under ~150 lines, numbers + evidence, no fluff):
```
# <Channel> - editing style (scanned <date> from pop1, pop2, new1, new2)
## In one paragraph
## Pace          avg shot, hook avg shot, cuts/min, longest normal shot, where pace changes
## Pictures      source mix %, framing, motion, how stills are treated
## Transitions   types + where
## Captions      exact look -> theme.captions values
## Graphics      each element: look, when used, how often -> overlay types + theme values
## Colour look   -> theme.look values
## Hook formula  second by second for the first 30 s (generalised, not the channel's topic)
## Structure     sections, CTA, outro
## Narration     tone, person, sentence style, wpm, voice description -> voice choice
## Sound         music moods per section, level, sound effects per action -> style.json music / sfx
## Signature moves  3-6 things that make this channel recognisable (copy these first)
## Can't copy / approximations   (see §5)
```
Then `research/style.json` (schema in engine.md) with the measured numbers: `pace` from compare.md (avg_shot,
hook_avg_shot, hook_len 30, max_shot = ~1.6 x the p90 shot), captions from the scan (`font_px_at_1080` ≈ `size`,
`y_center` ≈ `y`, words median ≈ `maxWords`, uppercase share > 0.7 = `upper: true`), look from the scan numbers
(saturation < 0.18 -> `saturate(0.7-0.8)`; contrast > 0.26 -> `contrast(1.1-1.2)`; corner/centre < 0.7 -> vignette
0.35-0.5; B&W share > 0.6 -> bw; letterbox 0.12 -> letterbox 130), sound from the bed level and what you heard in the
sheets / analysis. Keep the spec and the json consistent.

## 5. Feasibility gate (decide before making anything)
For each signature move: **engine** (an existing layout / overlay / transition / look does it), **approx** (close but
not identical - say how), **custom** (needs a small new component: allowed only if simple, see SKILL.md), **no**.
- STOP and tell the user (one message, then wait) when the channel's core look is a **no**: a presenter on camera, hand-drawn /
  stick-figure / 3D animation, gameplay they must record, the channel's own filmed footage, a cloned celebrity voice.
  Offer the closest doable version in one line each.
- **Stock video check**: if the channel's pictures are 30 %+ generic stock video (people, objects, cities, close-ups) and
  `~/.config/stylevid/pexels.key` / `pixabay.key` don't exist, tell the user in the same message: "this style needs stock
  video - a free Pexels key (pexels.com/api, 2 minutes, no cost) makes it look right; without it I'll use photos and
  archive clips, which reads as a different channel." Wait for their answer only here. (Wikimedia Commons video is thin and
  rate-limits large downloads - it is not a replacement.)
- Channels built on AI-generated "reconstruction" video (glossy people at work, rooms): that is an **approx**, not a no.
  Pick / steer the topic toward a subject with free REAL footage (NASA, ESA, government, military, public-domain archives)
  and use it; say so in the note. (Algrow `generate_video` costs the user's credits - only when they ask for AI video.)
- Sound effects: never assume. Read 6-10 graphic pop times off the sheets and run `tools/sv sfxcheck research/ref/pop1.mp4
  t1,t2,...` - many explainer channels pop graphics silently (then `"sfx": {"auto": false}`).
- Look at the frames AROUND a key question / title (every 0.2 s): a white flash or dip into it is easy to miss on 1-s sheets.
- "Analog horror" / internet-mystery channels (Nick Crowley, VHS + CRT + Win98 + posterized faces): built in as overlays
  `vhs`, `tear`, `crt`, `page`, `win98`, `posterize` over `black` shots, framed 4:3 photos (`theme.frame.aspect`), VT323 as the VCR font.
  Their archive TV news is copyrighted - pick cases with public-domain police / court photos and documents.
- Weather / explainer channels (dark maps with white borders, labels that pop on, era tags, document cards): all built in
  (`era`, `header`, `label`, stat `card`, headline `doc`, text `accentFont`). Maps: draw them from Natural Earth (public
  domain) with `tools/sv maps` (`--sat` = dark NASA satellite base like most weather channels, `--outline` = region
  outlines to draw on with overlay `path`; animate fills with overlay `glow` - channel maps MOVE, a static map reads as a slide).
- A channel with only ONE long video: it is the master and the only reference - scan it `--detail full`, skip compare.
- Documentary info graphics are built in: viewfinder corner marks (`corners`), stacked fact tags (`tags`), place
  markers with radar (`place`), typed key-line pills (`pill`), name cards (`title` variant `kicker`), counters with a
  unit (`stat` `unit`) - set their look in style.json theme (engine.md).
- Partial gaps (e.g. animated maps, 3D globes, a mascot) -> approximate (Commons maps + highlight overlays, cut-out PNGs)
  and list them in the delivery note. Never silently drop a signature move.
