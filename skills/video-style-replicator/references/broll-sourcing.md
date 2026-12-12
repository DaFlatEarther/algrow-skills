# B-roll sourcing (no cookies, no login; proxies optional)

Rule: every shot shows **exactly what the words say**, in 16:9 (or the output's ratio), with a known licence written in `manifest.json`.

**Real subject first.** When a line is about a named game, app, event, person, place, product or date, its picture
comes from real material of THAT subject before any stock: the rights holder's trailers and posts, App Store screens,
press pages, real event footage, wikis, Commons and public archives. That pass is `source.py real` (plus
`source.py posts` for real tweets and comments as cards); the method and the rules are in `references/real-assets.md`.
`source.py stock` (this page) then fills only the lines with nothing real, and generic lines marked `"real": false`.
`source.py vision / pick` ranks everything, picks one per line with its reasons and a fallback chain, and writes the credits.

## Sources used by source.py stock
| provider | what | key | licence |
|---|---|---|---|
| `commons` | Wikimedia Commons: photos and videos of real people, places, events, objects | none | CC / public domain, per file (attribution often required) |
| `openverse` | Flickr CC and other open collections (photos) | none | CC, per file |
| `nasa` | NASA image and video library: space, Earth, aviation, science | none | public domain (NASA media guidelines: no endorsement, no logo misuse) |
| `archive` | Internet Archive films: newsreels, old documentaries, public-domain films | none | CC / public domain filter, check the page |
| `mixkit` | free stock video, 1080p mp4 (people, objects, interiors, cities, nature) | none | Mixkit Stock Video Free License, no attribution required |
| `coverr` | free stock video, 1080p mp4 | none | Coverr License, no attribution required |
| `youtube` | per-shot YouTube search, Creative Commons filter (`--yt-any-license` for all of YouTube). **Off by default**: specific footage comes from the library (one lookup per video); add `youtube` to `--providers` (or `BROLL_PER_SHOT_YT=1`) for the old per-shot pass | none (needs yt-dlp) | CC BY: name the channel in the description (CREDITS.md). Fast path, see below |

Search quality: Commons, Archive and YouTube results must have the query's key words in their **title**
(their search also matches descriptions, which brings game ads and lectures), and titles with words like trailer,
gameplay, promo, interview, lecture, animation are skipped.

**Blocked sources (never used, any URL from them is rejected by `source.py stock`): Dailymotion, Pexels, Pixabay.**
Not used as stock: Instagram, X / Twitter, Facebook, TikTok (vertical, login walls), Getty / Shutterstock / Storyblocks (paid), Google Images (no licence). Official X posts of the subject ARE used, through the public embed endpoint, for real post cards and their media (`source.py posts`, `source.py real`). The skill never uses cookies or accounts and never works around a platform's access controls: a host that answers 403 or shows a bot check is skipped.

### YouTube fast path (`source.py yt`, used by source.py library; by source.py stock only with `--providers ...,youtube`)
The per-shot YouTube pass is off by default: it cost ~19 requests per kept clip and its budget use stalled the library
(11 min of waits in the benchmark). The library pass below does the same job with ~1 API request per covered line.
(How yt-dlp reaches YouTube, what was copied from it and the measured request counts: `youtube-access.md`.)
1. One search request per query, straight to YouTube's search API (title, duration, channel, badges and thumbnail in
   one answer; cached on disk 14 days). Titles are filtered: vlogs, reactions, reviews, news, episodes,
   Shorts, games and simulators (War Thunder, DCS, GTA, Flight Simulator...), renders, CGI, AI recreations, toys and scale
   models are skipped; the query's key words (and a designation like A-10 as a whole) must be in the title. Titles with
   footage / b-roll / drone / 4K / cinematic / stock go first.
2. One lookup per picked video (yt-dlp's lightest path: the watch page + the visionos client, 2 requests; its full
   client order only if that fails) gives the direct URL of its 720-1080p H.264 video-only stream. Cached until the URL
   expires. No cookies are passed.
3. The stream's index says which fragments cover the wanted seconds; only those bytes are downloaded, in requests of
   at most 8 MB, 4 at once (YouTube serves a range of up to ~10 MB at line speed and throttles any larger one to
   ~0.7 MB/s). A 5 s shot costs a few MB, not the whole video.
4. Moments are taken from the video's body: past max(min(12 %, 20 s), min(15 %, 25 s)) and before its last
   max(10 %, 15 s) (3 s / 2 s under 90 s). The raw window is scanned at the full frame rate before any re-encode
   (`source.py window`: hard cuts, dissolves, the source's black frames, slow dissolves): one cut moves the shot to the
   clean take right after it; 2+ cuts mean a montage, and the video is left for that shot. The cut clip is scanned
   again after the re-encode and thrown away when it is not clean.
5. One video gives one shot in a run (variety), and each kept clip goes through both automatic checks below.

**Pacing**: each connection spaces its requests (random 2-6 s for the API, 0.3-1 s for stream bytes) and keeps a budget
of 300 API requests an hour and 1500 a day across runs (`BROLL_YT_PER_HOUR`, `BROLL_YT_PER_DAY`); stream byte ranges
have their own budget (1200 an hour, 6000 a day; `BROLL_YT_SHARED_BUDGET=1` counts them with the API as before). Every
request is logged with its bytes and seconds: `python scripts/source.py yt --log`.
**Without proxies** it works from a home connection. At the first bot check or 429 that connection stops at once and
rests (1 h, doubled for each new block in a day, up to 12 h); YouTube is skipped meanwhile and the other providers keep
going. From a datacenter / cloud IP searches pass but every lookup gets the bot check: use proxies there.
**With proxies** (`BROLL_PROXIES="http://user:pass@host:port,..."`, or a file with one per line in `BROLL_PROXIES_FILE` /
`--proxies`): each proxy is a lane of its own with its own pacing and budget, and a lane that meets the bot check rests
while the others carry on. Static ISP proxies vary a lot: test each one. Cookies are never used.

## Hard rules: mix the sources, never leave a line without a true picture
**Pick a source TYPE per line in the plan, never one source for everything:**
| the line shows | source type | tools |
|---|---|---|
| an official / specific moment (a game, a product, an event, a launch) | the rights holder's YouTube videos (library), official press kits and posts | `source.py library` + `source.py cut`, `source.py real` |
| a generic visual (a clock, money, kids, a phone in a hand, an office, a data centre, a city street) | the free stock libraries: **Mixkit, Coverr** | `source.py stock --providers mixkit,coverr` |
| a place, history, public domain, space | Wikimedia Commons, Internet Archive / Prelinger, NASA | `source.py stock --providers commons,archive,nasa` |
| a post, a comment | the real post | `source.py posts` |
The library step builds ONE library from all of these (YouTube videos, stock clips, archive films), and every line is
matched against the part of it that its source type allows. **YouTube is for specific / official footage only**:
generic stock never comes from YouTube (Creative Commons YouTube stock is thin and mostly city aerials and drives).
For each line try the exact subject, then a broader visual of the same idea, then a related concrete image
("kids" -> any children playing outside). If a line still has nothing, use one of the channel's own graphic devices
that SHOWS the idea (a real screenshot, a document, a post card, a 3D insert).
**The key-word-on-blur fallback is banned as a gap filler.** A run where any line has no true visual after all sources
FAILS LOUDLY and lists the lines (`pick_footage` / the builder stop); it never ships them silently.
Report the final mix as a percentage per source.

## Library first: source per VIDEO, not per shot (`source.py library` + `source.py cut` + `source.py verdicts`)
An editor does not search once per shot: they gather 20-30 source videos for the whole film, then cut every shot from
them. Searching and downloading per shot costs ~19 YouTube requests per kept clip (measured, 2026-12-11: 269 requests
and 47 min for 15 of 161 shots, on track for ~3000 requests, twice the daily budget). The library way:
1. **Topic searches, 10-20 for the whole film** (`build/library_topics.json`): the official reveal / trailers, the stage
   demo, gameplay, the shutdown news, rival games, and one search per stock theme (lockdown streets, servers, phones,
   parks, winter...). Rank on the search answer alone (title, channel, official channel, duration, views, 4K badge) plus a
   SigLIP score of the search thumbnails (image CDN, not the YouTube API). A topic can pin videos by id (`"pick"`) after a
   look at the cached answer: no new request. Videos already on disk go in `"have"`.
2. **One lookup per chosen video** (2 API requests), then only the useful part at 1080p, in 8 MB byte ranges 4 at once
   (~7-8 MB/s on a ~9 MB/s line; the old 48 MB ranges ran at 0.7 MB/s), while the next video is looked up:
   - official videos whole up to `"span"` (600 s): a 3-min trailer is ~8 media requests, ~7 s, and feeds 10+ shots;
   - a longer official video: the hottest 300 s (`"heat_span"`) of YouTube's "most replayed" curve, read from the
     watch page the lookup already opened (no request), in 40 s pieces, as library entries `<id>@<start>`; no curve:
     the first `span`; `"windows": [[a, b], ...]` on a topic pins the seconds by hand;
   - stock videos 120 s (a non-official video serves at most 3 shots).
3. **Cut locally** (`source.py cut`): every library video decoded ONCE (SigLIP frames at 1 fps, stock 0.5 fps, fed to
   the model at 224 px; 8 fps grey frames for the hard cuts and the black-bar test; a frame that barely changed reuses
   the last embedding), cached in `emb/`. `source.py library` starts this indexer itself (`source.py cut --index`, below-
   normal priority) and it indexes each video as soon as it lands. Each footage line is matched against the videos its source tag allows
   (official game footage for game lines, Creative Commons stock for generic lines), inside the video's body (past
   min(25 s, 15 %), before its last max(15 s, 10 %); `"intro_ok": true` on a library entry when its intro is wanted,
   e.g. an official logo reveal); windows that cross hard cuts rank lower. Every picked window is then scanned at the
   full frame rate (`source.py window`) and EXCLUDED on any cut, dissolve, black frame or slow dissolve within 0.05 s
   of the clip; a window with 2+ cuts marks the video a montage for that shot; the cut clip is checked again after its
   re-encode; a flat first 0.6 s (an empty frame, a fade, a title still building) is marked "IN?" on the sheet (`source.py lead-in`). A global greedy pass gives each moment of a video to one shot
   and up to 3 candidates per line, cut with ffmpeg into `broll_lib/<shot>/` + a `manifest.json` in the format
   `source.py vision / pick` reads, and review sheets for the eye check.
4. Generic lines never wait for YouTube: `source.py library` starts `source.py stock --generic-only` on the plan's generic
   lines (`"real": false`) at the same time as the YouTube downloads (Mixkit / Coverr / Commons / Openverse / NASA /
   Archive, below-normal priority, log in `broll/stock_run.log`); they join the same eye check.
5. Eye check: `source.py cut` draws review sheets (6 lines, 4 lettered candidates each); a fresh reviewer writes
   `{"k0s03": "AB", "k1s18": ""}` and `source.py verdicts` turns it into `picks.json`. A second round for the empty lines:
   a few more topic searches, then `LIBCUT_ONLY` + `LIBCUT_AVOID` (moments already picked are not offered again).
   Moments with black bars (portrait phone captures) are dropped automatically; list duplicates and watermarked
   videos in `library/exclude.json`. A line with nothing true gets a graphic device that shows the idea; a bare key word on blur is never used.
Measured (2026-12-11, home Wi-Fi, no proxy, a 10.9 min film with 146 footage lines): 97 API requests and 102 media
requests for 37 source videos (2.4 GB) instead of ~3000 requests projected per shot; 100 lines covered by true clips.
The bottleneck then was the stream speed (~0.75 MB/s), caused by the 48 MB ranges: fixed (see "Speed"). Generic Creative Commons stock is thin
on YouTube (mostly city aerials and drives): plan stock themes as their own topic searches, so generic lines go
to Mixkit / Coverr instead. A bot check came on a lookup after ~495 requests of the day (2.5 h): the run
rests the connection (`lane.rest`) and stops; never retry around it.
Log the API requests (search / watch / player) apart from the media requests: the bot check comes from the API side.
The indexing runs next to the downloads (`source.py library` starts `source.py cut --index`), at below-normal priority; on a pod GPU
it takes seconds (never call YouTube from a pod: upload the library instead).

## Speed (measured 2026-12-12, home line ~8.7 MB/s, no proxy, no cookies)
Small real test: 5 official trailers / presentations and 1 Creative Commons stock video. 15 API requests in all
(3 searches, 6 lookups of 2 requests each), 180 media ranges (1.5 GB), all answered 200: no 403, no 429, no bot check.

| step | before | now (default) | fallback |
|---|---|---|---|
| per-shot YouTube pass | ~19 requests per kept clip; its budget use stalled the library (11 min) | off: library only | `--yt` (real_assets), `--providers ...,youtube` (broll_search), `BROLL_PER_SHOT_YT=1` |
| stream download | 48 MB ranges, 1 at a time: 0.71-0.77 MB/s | 8 MB ranges, 4 at once: 7.0-8.7 MB/s (a 69 MB trailer in 9 s instead of 97 s) | `BROLL_LIB_OLD=1`, `BROLL_YT_STREAMS=1`, `BROLL_LIB_CHUNK_MB` |
| lookup vs download | one after the other | the download runs while the next video is looked up | `BROLL_LIB_OLD=1` |
| stock video span | 240 s (86 MB) | 120 s (44 MB, 7 s) | `"span"` on the topic |
| long official video | its first 600 s (~270 MB for a 20-min presentation, ~6 min) | its hottest 300 s on the "most replayed" curve: 6 parts, 148 MB, 51 s | `"span"` / `"windows"`; no curve = first span |
| indexing | 3 decodes per video + PIL resize; separate command | 1 decode, 224 px tensors, near-duplicate frames reuse their embedding; started by source.py library, each video as it lands: 87 s vs 125 s (trailer, 185 frames), 73 s vs 84 s (stock) | `LIBCUT_FAST_INDEX=0`, `--no-index` |
| generic lines | stock search after the library | `source.py stock --generic-only` started by source.py library, at the same time | `--no-stock` |
| API requests | 1 per topic search + 2 per video | unchanged | |

Index quality: the new index gives the same best window as the old one for 8 of 8 test queries (5 of 5 top windows
shared); scores run slightly higher (0.08 vs 0.06), so a `LIBCUT_MIN` tuned on the old index can be raised a little.
Tried and rejected: int8 quantization of SigLIP (1.7x faster, but the best window changed for 3 of 4 queries) and
official videos at 0.5 fps (the same best window for only 19 of 24 line x trailer pairs). Near-duplicate reuse saves
little on trailers and cut-heavy time-lapses (178 of 185 and 122 of 124 frames still embedded); it helps on slow aerials.
SigLIP on the CPU (~0.4 s a frame on a busy 13th-gen laptop) is now the slowest step, with the stock checks
(SigLIP + OCR per candidate: 3 generic lines took 17 min, one of them rejecting 10 candidates). Background work runs at
below-normal priority: a process created in the Idle class sat almost unscheduled for 10 min on a busy Windows 11 laptop.

`source.py cut` end to end on that library (9 plan lines: 6 official, 3 stock): 374 s for the match, the clean-window
scans and the cuts; 11 candidates for 6 lines, all 11 clean on an independent `source.py window check`; 19 windows
excluded as montages and 9 for a cut (fast-cut trailers); the eye check kept 4 lines, and `source.py verdicts --final`
failed loudly on the 5 empty ones, as it should. Fast-cut trailers give few clean 3-4 s takes: plan more
official sources per line, or shorter shots there.

### Projected time per film, one home connection
| | 10-min film, ~140 footage lines (measured run, 2026-12-11) | 10-min film now | 60-min film (~10,000-word script, ~840 lines) now |
|---|---|---|---|
| API requests (search / watch / player) | 157 per-shot + 97 library | ~100 | ~550-600 |
| per-shot pass | 52 min | 0 | 0 |
| searches + lookups (pacing 2-6 s, never raised) | in the library pass | ~7 min | ~45 min of requests, spread over sessions (below) |
| YouTube transfer | ~50 min (2.4 GB at 0.75 MB/s) + 11 min budget waits | ~4-6 min (1.6-2.4 GB at 6-8 MB/s), hidden behind the lookups | ~25-35 min (10-14 GB); the media budget (1200 ranges = ~9.6 GB an hour) spreads it over ~1.5 h |
| indexing (CPU, background) | ~60 min | ~35-40 min (~5,600 frames), starts with the first video | ~3.5-4 h (~34,000 frames): run it overnight, or on a GPU pod after uploading the library (seconds per video) |
| stock libraries | ~25 min, after the library | ~25 min, at the same time (CPU-bound checks) | ~2.5 h, at the same time |
| **wall time** | **~2 h for the library + stock (~3 h with the per-shot pass)** | **~45-55 min** (CPU-bound: index + stock checks share the CPU) | **~4-5 h of machine time, over 2-3 API sessions: ~1-1.5 days with one connection** |

The API budget, not the transfer, sets the pace of a long film. The defaults (300 API requests an hour, 1500 a day per
connection) are a hard stop, not a safe target: on 2026-12-11 the bot check came after ~260 API requests (plus 236
media ranges) in 2 h 27 min from this home connection. Plan at most ~250 API requests per connection per session,
then let it rest several hours (a bot check rests it 1 h, doubled for each new block in a day). A 10-min film fits in one
session; a 60-min film needs 2-3 sessions with one connection (or one more connection: a second home line, or a
tested static ISP proxy; never a cloud machine). Download and index session by session: the cut step needs no request.

## Order of preference
1. The user's own footage.
2. **The real subject, official first** (`source.py real`): the rights holder's own trailers and announcement videos (from its own YouTube channel, short credited excerpts), real event footage, official posts' media, App Store screens, press and official site pictures, the real current logo; then wikis, Wikipedia, Commons, NASA and the Internet Archive. A generic stand-in for a named subject is a mistake viewers notice.
3. Stock (Mixkit / Coverr, then Commons / Archive / NASA) only when nothing real fits, and it must still match the line closely (strict subject check): "a man typing", "rain on a window", "a busy port".
4. A graphic device from the style (map, text card, chart, document) when nothing true exists. A wrong shot is worse than a graphic.

## Writing queries (in plan.json)
- Literal and visual: the thing that would be **in the frame**. "inflation hit 9 %" -> `supermarket price tags`, `shopping cart groceries`.
- 2-4 words, nouns first, no abstract words ("success", "concept").
- Give 2-3 `queries` per shot, from specific to generic: `["Hoover Dam aerial", "concrete dam river", "hydroelectric dam"]`.
- Names: the exact name for Commons / Openverse / archive (`"Winston Churchill 1940"`), a description for stock (`"old british politician speech"`, then mark it as a stand-in).
- Era: footage must match the time being talked about (a 1930s story gets black and white / archival, never modern stock).

## Download format and clip normalisation
Ask for H.264, ≤ 1080p, ≤ 30 fps, SDR: fewer clips to fix later. With yt-dlp:
`-f "bv*[vcodec^=avc1][height<=1080][fps<=30]/bv*[height<=1080][fps<=30]/bv*[height<=1080]/b" -S "vcodec:h264,res:1080,fps:30"`.
Whatever arrives, every picked clip goes through `normalize_clips.py` before the build (SKILL.md step 6): 24/25 fps and
duplicate-frame sources conformed by interpolation (or dropped when slowed below ~15 real fps), HDR tone-mapped, bars
cropped, closed GOP with a keyframe every second, BT.709. A file of any other kind (VP9 / AV1, 4K, 60 fps) is fine as
long as it goes through it.

## Checking (never skip)
Two passes: the automatic one, then your eyes.

**1. Automatic**, run by `source.py stock` on every download. A flagged clip is deleted and the next candidate is
tried; the reason is kept under `rejected` in the manifest.
- `source.py subject` (SigLIP, free, ~800 MB downloaded once, needs `torch` + `transformers`): does the picture show the
  query at all? A miss scores under 0.01 ("off_subject"): an air show crowd where the jet is a dot, a man with a drone for
  "New York aerial", a bee for "rainforest canopy". It also flags frames that look like a video game, a render, a talking
  head or a slide (it cannot tell a 3D render or an AI image from real footage). Give a shot a `"subject"` (what must be in the frame) when its query is loose. Without torch this check
  is skipped and the sheet review below carries it alone.
  Stock is held to the **strict** threshold (0.03): a city street for "a residential street" (about 0.015) is out. Mark a
  shot `"loose_subject": true` to use the old 0.01 (framed-print shots, `"framing": "print"`, get it for their stills:
  they search named archive works by title).
  **People:** talking heads, presenters next to a slide and stage talks are judged relative to the subject (softmax
  over the subject and five "person talking" prompts). Face-cams and presenters score 0.74-0.99, stock streets 0-0.2:
  0.6 on two frames rejects the clip as `talking_head`.
- `source.py clean`: burnt-in logos, channel bugs, tickers, captions, lower thirds and scoreboards (text that stays at one
  place on screen while the picture moves), slides / web pages / promo cards (many text lines), animation and games
  (saturated flat colours), dark, blurry and low-resolution clips. Needs `rapidocr-onnxruntime` for text.
  **Captions that move or change** (`caption`): subtitles and animated titles used to pass as "scene text" because they
  are not still. A sentence-case phrase of 3+ words, words trailing off with "...", or the same words at another place
  over a still picture are now rejected; a 2-word phrase in the lower half is the soft note `maybe_caption`.

**2. Your eyes (the vision pass).** Run `source.py vision BROLL_DIR --plan PLAN.json`: one strip per line, every
candidate as 3 frames (start, middle, end) with a letter, the line and the subject on top. View every strip and write
`_vision/verdicts.json`: match / weak / reject + a reason per letter, **before** showing anything to the user. Then
`source.py pick` scores every candidate (real over stock, the verdict, resolution, motion, sharpness, exposure, the
shot's role in the reference's shot mix), picks one per line with its reasons and a fallback chain, and draws a sheet
per line. (`source.py sheet` still gives a quick contact sheet of everything.)

The bar: **clean footage** - like a 4K drone shot of a container port: no logo, no text added on top, no animation,
real camera footage of the subject, sharp, 16:9.

Reject when you see any of these:
| reject | examples |
|---|---|
| a logo or watermark anywhere, even small, even in one frame | a TV channel bug, AFP / Reuters / AccuWeather, a stock watermark, a website URL, a photographer's name in thin spaced letters across the middle of the frame (OCR does not read those: look for faint letters over the water / sky) |
| a render or AI picture | a spaceship window over a perfect Moon, a too-clean forest with god rays, a city with melted details. The subject check cannot tell a render from footage: only the title filter and your eyes catch these |
| the same footage twice | two uploads of one clip (the duplicate check catches most; same plane, same sky, same move = keep one) |
| text added on top of the picture | subtitles, captions, lower thirds with a name, titles, timestamps, tickers, scores, "Follow us" |
| not camera footage | a game, a game ad, a cartoon, a motion graphic, a slide, a web page, a map animation, an app screen |
| a news report | a presenter or reporter talking to camera, studio set, split screen, interview |
| the wrong subject | a soldier interview for "WW2 London", a dinner scene for "stock market", American football for "football", a spacecraft named Einstein for "Albert Einstein" |
| the wrong era | modern footage over a 1940s story, colour stock over archival narration (and the reverse: black and white over today's news) |
| unreadable | too dark, blurry, heavy compression, shaking, vertical with bars, 4:3 with side bars on a modern shot (rejected automatically unless the shot has `"bw_ok": true`), a still image inside a video |
| a mismatch with the line | read the line, say what the clip shows; if a viewer would not connect them, reject |

Keep text that **belongs to the scene** (a ship's name, a street sign, a shop front) when it is not the focus.
Black and white is right for archival stories and wrong for current events: decide from the line.

Then:
- **Line check**: for each shot, its line and what the kept clip shows, side by side. Fix every mismatch: a new query,
  another provider, or a graphic from the style.
- **Variety**: never the same clip twice in a row; spread a source across the video.
- **Grade**: archive next to modern stock looks cheap; grade them together or keep eras apart.
- If a shot has no clean candidate, say so and plan a graphic. Never fill it with a flagged clip.

## Credits
Never burn a credit into the picture (no source line in a corner), even when the reference channel shows one.
`manifest.json` holds provider, page, author and licence (or the editorial-use note of official material) for every
candidate. `source.py pick --credits CREDITS.md` writes the picked assets and post cards into CREDITS.md
automatically: source URL, author, date, licence or editorial note. CC BY / CC BY-SA need the author and licence
**in the description**, nowhere else. Keep the manifest with the project.

## Coverage, honestly
- History, science, nature, cities, space, general topics: good coverage.
- A brand's products, games, apps and events: good with `source.py real` (official trailers, store screens, official posts, logos).
- A specific living person, last week's news, an online creator, posts on Reddit / Bluesky / Instagram / TikTok: thin, and those platforms need an account. Expect more graphics, screenshots the user provides, or the user's own captures.
- Quality: stock is clean HD / 4K but generic; archive material is real but often SD and old.

## Relevance, burnt-in text and repeats (from a full-film viewer review)
- **Relevance is judged by a fresh reviewer on sheets**, never by the ranker alone: per shot, its first and middle
  frame plus the exact words spoken over it. Reject keyword-only matches (a Bitcoin coin for "cents", a film slate for
  "cut", a generic office for "company"), crypto / AI-chip / money-rain imagery unless the line is about it, and any
  shot that is the same picture as the one before. 26 of 171 clips were rejected on the first full run.
- **No stock with burnt-in words**: titles, "CUT" slates, watermarks, captions, trailer title cards ("CO-OP",
  "CHALLENGE SEASONS"), end cards with URLs. The in-point sits where the real content is already on screen.
- **Repeats**: a source window is never used twice in a film; a non-official source video at most 3 times, >= 90 s
  apart; official game footage may recur, always a different moment. Device backgrounds (blurred footage behind
  logos, quotes, posts) take their OWN unused windows, never the clip of the shot next to them, and never a fixed
  5 s sample reused on every quote.
- **Auto-matching official footage is unreliable** (SigLIP picked logo cards, presenters and title cards for app
  lines). Browse a 1 fps contact sheet of each official video, pick windows by eye, and let the builder move the
  in-point off any source cut.
- **The same source counts once, whatever its file name.** Every path that makes a clip (`source.py cut`,
  `source.py stock`, `source.py real`, the pick) writes a `source_id` into the manifest: `yt:<id>` for a YouTube video
  (also read back from `lib_<id>_<t>` file names), the page without time / share parameters for other sites, else the
  file name without derived suffixes (`_rf`, `_norm`, `_cfr`, `_slow`, `_NNfps`). The builder's and `qa_gate`'s repeat
  rules (one window once, a video at most 3 times, 90 s apart) group by that id, so a reframed or renamed copy of a
  clip is still the same source.

## Archive styles (photos shown as prints)

- Pass `--style work/<slug>/STYLE.md`, `--allow-portrait-prints`, or `"framing": "print"` on a shot. Portrait and
  square photos are then kept and judged on their long side.
- Add `--providers …,loc,nara` for the Library of Congress and the US National Archives (public domain, no account).
  When loc.gov blocks the connection, or there is no free `NARA_API_KEY`, both fall back to those archives' copies on
  Wikimedia Commons; `via` in the manifest says which route was used.
- Wikimedia photos download as 960/1280/1920 px thumbnails; `--originals` gets the full scans. 429 answers are
  retried with backoff.
- `source.py clean` marks a scanned document as soft flag `document` instead of overlay or slide. Text added on top of
  a scan is still rejected.
