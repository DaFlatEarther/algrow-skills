# B-roll sourcing (no cookies, no login; proxies optional)

Rule: every shot shows **exactly what the words say**, in 16:9 (or the output's ratio), with a known licence written in `manifest.json`.

**Real subject first.** When a line is about a named game, app, event, person, place, product or date, its picture
comes from real material of THAT subject before any stock: the rights holder's trailers and posts, App Store screens,
press pages, real event footage, wikis, Commons and public archives. That pass is `real_assets.py` (plus
`real_posts.py` for real tweets and comments as cards); the method and the rules are in `references/real-assets.md`.
`broll_search.py` (this page) then fills only the lines with nothing real, and generic lines marked `"real": false`.
`rank_pick.py` ranks everything, picks one per line with its reasons and a fallback chain, and writes the credits.

## Sources used by broll_search.py
| provider | what | key | licence |
|---|---|---|---|
| `commons` | Wikimedia Commons: photos and videos of real people, places, events, objects | none | CC / public domain, per file (attribution often required) |
| `openverse` | Flickr CC and other open collections (photos) | none | CC, per file |
| `nasa` | NASA image and video library: space, Earth, aviation, science | none | public domain (NASA media guidelines: no endorsement, no logo misuse) |
| `archive` | Internet Archive films: newsreels, old documentaries, public-domain films | none | CC / public domain filter, check the page |
| `mixkit` | free stock video, 1080p mp4 (people, objects, interiors, cities, nature) | none | Mixkit Stock Video Free License, no attribution required |
| `coverr` | free stock video, 1080p mp4 | none | Coverr License, no attribution required |
| `youtube` | YouTube search, Creative Commons filter by default (`--yt-any-license` for all of YouTube) | none (needs yt-dlp) | CC BY: name the channel in the description (CREDITS.md). Fast path, see below |

Search quality: Commons, Archive and YouTube results must have the query's key words in their **title**
(their search also matches descriptions, which brings game ads and lectures), and titles with words like trailer,
gameplay, promo, interview, lecture, animation are skipped.

**Blocked sources (never used, any URL from them is rejected by `broll_search.py`): Dailymotion, Pexels, Pixabay.**
Not used as stock: Instagram, X / Twitter, Facebook, TikTok (vertical, login walls), Getty / Shutterstock / Storyblocks (paid), Google Images (no licence). Official X posts of the subject ARE used, through the public embed endpoint, for real post cards and their media (`real_posts.py`, `real_assets.py`). The skill never uses cookies or accounts and never works around a platform's access controls: a host that answers 403 or shows a bot check is skipped.

### YouTube fast path (`yt_fast.py`, used by broll_search.py)
YouTube has the most real footage, so it goes first; the other providers fill what is missing.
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
   at most 8 MB (YouTube slows down open-ended requests). A 5 s shot costs a few MB, not the whole video.
4. Moments are taken from the video's body: past max(min(12 %, 20 s), min(15 %, 25 s)) and before its last
   max(10 %, 15 s) (3 s / 2 s under 90 s). The raw window is scanned at the full frame rate before any re-encode
   (`clean_window.py`: hard cuts, dissolves, the source's black frames, slow dissolves): one cut moves the shot to the
   clean take right after it; 2+ cuts mean a montage, and the video is left for that shot. The cut clip is scanned
   again after the re-encode and thrown away when it is not clean.
5. One video gives one shot in a run (variety), and each kept clip goes through both automatic checks below.

**Pacing**: each connection spaces its requests (random 2-6 s for the API, 0.3-1 s for stream bytes) and keeps a budget
of 300 requests an hour and 1500 a day across runs (`BROLL_YT_PER_HOUR`, `BROLL_YT_PER_DAY`). Every request is logged:
`python scripts/yt_fast.py --log`.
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
| an official / specific moment (a game, a product, an event, a launch) | the rights holder's YouTube videos (library), official press kits and posts | `library.py` + `library_cut.py`, `real_assets.py` |
| a generic visual (a clock, money, kids, a phone in a hand, an office, a data centre, a city street) | the free stock libraries: **Mixkit, Coverr** | `broll_search.py --providers mixkit,coverr` |
| a place, history, public domain, space | Wikimedia Commons, Internet Archive / Prelinger, NASA | `broll_search.py --providers commons,archive,nasa` |
| a post, a comment | the real post | `real_posts.py` |
The library step builds ONE library from all of these (YouTube videos, stock clips, archive films), and every line is
matched against the part of it that its source type allows. **YouTube is for specific / official footage only**:
generic stock never comes from YouTube (Creative Commons YouTube stock is thin and mostly city aerials and drives).
For each line try the exact subject, then a broader visual of the same idea, then a related concrete image
("kids" -> any children playing outside). If a line still has nothing, use one of the channel's own graphic devices
that SHOWS the idea (a real screenshot, a document, a post card, a 3D insert).
**The key-word-on-blur fallback is banned as a gap filler.** A run where any line has no true visual after all sources
FAILS LOUDLY and lists the lines (`pick_footage` / the builder stop); it never ships them silently.
Report the final mix as a percentage per source.

## Library first: source per VIDEO, not per shot (`library.py` + `library_cut.py` + `lib_verdicts.py`)
An editor does not search once per shot: they gather 20-30 source videos for the whole film, then cut every shot from
them. Searching and downloading per shot costs ~19 YouTube requests per kept clip (measured, 2026-12-11: 269 requests
and 47 min for 15 of 161 shots, on track for ~3000 requests, twice the daily budget). The library way:
1. **Topic searches, 10-20 for the whole film** (`build/library_topics.json`): the official reveal / trailers, the stage
   demo, gameplay, the shutdown news, rival games, and one search per stock theme (lockdown streets, servers, phones,
   parks, winter...). Rank on the search answer alone (title, channel, official channel, duration, views, 4K badge) plus a
   SigLIP score of the search thumbnails (image CDN, not the YouTube API). A topic can pin videos by id (`"pick"`) after a
   look at the cached answer: no new request. Videos already on disk go in `"have"`.
2. **One lookup per chosen video** (2 API requests), then the video downloaded whole (or one long part, `"span"`) at
   1080p in 48 MB byte ranges: a 3-min trailer is 1-2 media requests and feeds 10+ shots.
3. **Cut locally** (`library_cut.py`): every library video decoded once at 1 fps, each frame embedded with SigLIP and its
   hard cuts found once (cached in `emb/`). Each footage line is matched against the videos its source tag allows
   (official game footage for game lines, Creative Commons stock for generic lines), inside the video's body (past
   min(25 s, 15 %), before its last max(15 s, 10 %); `"intro_ok": true` on a library entry when its intro is wanted,
   e.g. an official logo reveal); windows that cross hard cuts rank lower. Every picked window is then scanned at the
   full frame rate (`clean_window.py`) and EXCLUDED on any cut, dissolve, black frame or slow dissolve within 0.05 s
   of the clip; a window with 2+ cuts marks the video a montage for that shot; the cut clip is checked again after its
   re-encode; a flat first 0.6 s (an empty frame, a fade, a title still building) is marked "IN?" on the sheet (`lead_in.py`). A global greedy pass gives each moment of a video to one shot
   and up to 3 candidates per line, cut with ffmpeg into `broll_lib/<shot>/` + a `manifest.json` in the format
   `rank_pick.py` reads, and review sheets for the eye check.
4. Generic lines never wait for YouTube: they go to Mixkit / Coverr (and Commons / Archive / NASA for places and
   history) from the start, in the same library and the same eye check.
5. Eye check: `library_cut.py` draws review sheets (6 lines, 4 lettered candidates each); a fresh reviewer writes
   `{"k0s03": "AB", "k1s18": ""}` and `lib_verdicts.py` turns it into `picks.json`. A second round for the empty lines:
   a few more topic searches, then `LIBCUT_ONLY` + `LIBCUT_AVOID` (moments already picked are not offered again).
   Moments with black bars (portrait phone captures) are dropped automatically; list duplicates and watermarked
   videos in `library/exclude.json`. A line with nothing true gets a graphic device that shows the idea; a bare key word on blur is never used.
Measured (2026-12-11, home Wi-Fi, no proxy, a 10.9 min film with 146 footage lines): 97 API requests and 102 media
requests for 37 source videos (2.4 GB) instead of ~3000 requests projected per shot; 100 lines covered by true clips.
The bottleneck is the stream speed (~0.75 MB/s): cap stock videos at 4 min. Generic Creative Commons stock is thin
on YouTube (mostly city aerials and drives): plan stock themes as their own topic searches, so generic lines go
to Mixkit / Coverr instead. A bot check came on a lookup after ~495 requests of the day (2.5 h): the run
rests the connection (`lane.rest`) and stops; never retry around it.
Log the API requests (search / watch / player) apart from the media requests: the bot check comes from the API side.
The indexing runs while the downloads wait for the request budget (`library_cut.py --index`), at low priority; on a
pod GPU it takes seconds (never call YouTube from a pod: upload the library instead).

## Order of preference
1. The user's own footage.
2. **The real subject, official first** (`real_assets.py`): the rights holder's own trailers and announcement videos (from its own YouTube channel, short credited excerpts), real event footage, official posts' media, App Store screens, press and official site pictures, the real current logo; then wikis, Wikipedia, Commons, NASA and the Internet Archive. A generic stand-in for a named subject is a mistake viewers notice.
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

**1. Automatic**, run by `broll_search.py` on every download. A flagged clip is deleted and the next candidate is
tried; the reason is kept under `rejected` in the manifest.
- `subject_check.py` (SigLIP, free, ~800 MB downloaded once, needs `torch` + `transformers`): does the picture show the
  query at all? A miss scores under 0.01 ("off_subject"): an air show crowd where the jet is a dot, a man with a drone for
  "New York aerial", a bee for "rainforest canopy". It also flags frames that look like a video game, a render, a talking
  head or a slide (it cannot tell a 3D render or an AI image from real footage). Give a shot a `"subject"` (what must be in the frame) when its query is loose. Without torch this check
  is skipped and the sheet review below carries it alone.
  Stock is held to the **strict** threshold (0.03): a city street for "a residential street" (about 0.015) is out. Mark a
  shot `"loose_subject": true` to use the old 0.01.
  **People:** talking heads, presenters next to a slide and stage talks are judged relative to the subject (softmax
  over the subject and five "person talking" prompts). Face-cams and presenters score 0.74-0.99, stock streets 0-0.2:
  0.6 on two frames rejects the clip as `talking_head`.
- `clean_check.py`: burnt-in logos, channel bugs, tickers, captions, lower thirds and scoreboards (text that stays at one
  place on screen while the picture moves), slides / web pages / promo cards (many text lines), animation and games
  (saturated flat colours), dark, blurry and low-resolution clips. Needs `rapidocr-onnxruntime` for text.
  **Captions that move or change** (`caption`): subtitles and animated titles used to pass as "scene text" because they
  are not still. A sentence-case phrase of 3+ words, words trailing off with "...", or the same words at another place
  over a still picture are now rejected; a 2-word phrase in the lower half is the soft note `maybe_caption`.

**2. Your eyes (the vision pass).** Run `rank_pick.py vision BROLL_DIR --plan PLAN.json`: one strip per line, every
candidate as 3 frames (start, middle, end) with a letter, the line and the subject on top. View every strip and write
`_vision/verdicts.json`: match / weak / reject + a reason per letter, **before** showing anything to the user. Then
`rank_pick.py pick` scores every candidate (real over stock, the verdict, resolution, motion, sharpness, exposure, the
shot's role in the reference's shot mix), picks one per line with its reasons and a fallback chain, and draws a sheet
per line. (`candidates_sheet.py` still gives a quick contact sheet of everything.)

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
candidate. `rank_pick.py pick --credits CREDITS.md` writes the picked assets and post cards into CREDITS.md
automatically: source URL, author, date, licence or editorial note. CC BY / CC BY-SA need the author and licence
**in the description**, nowhere else. Keep the manifest with the project.

## Coverage, honestly
- History, science, nature, cities, space, general topics: good coverage.
- A brand's products, games, apps and events: good with `real_assets.py` (official trailers, store screens, official posts, logos).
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
