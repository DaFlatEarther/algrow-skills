# YouTube access without cookies or proxies

How yt-dlp gets a video out of YouTube, what `scripts/source.py yt` takes from it, and what was measured.
Source read: yt-dlp 2026.12.6 (`yt_dlp/extractor/youtube/_base.py`, `_video.py`, `_search.py`, `_tab.py`, `pot/`, `jsc/`).
Tests: December 2026, from a home connection, a datacenter (cloud GPU) machine and four static ISP proxies.

## What yt-dlp does

### Player clients and their order
YouTube's private API ("innertube") answers a *player request* with the stream URLs. Each app that calls it is a
"client" with its own name, version and user agent, and YouTube treats them differently. yt-dlp keeps the table.

Default order when not signed in: `tv_samsung`, then `visionos` (if a JavaScript runtime is found), else `visionos`
alone. Signed in: `tv_downgraded`, `web`. Each client in the list gets its own player request; their formats are merged.

| client | needs the player JS (signature / n challenge) | token for the player request | token for the stream URLs | notes |
|---|---|---|---|---|
| web, web_safari, mweb, web_embedded | yes | no | **yes** (https and DASH) | web is often forced to SABR streaming (no plain URLs) |
| web_creator | yes | no | yes | needs sign-in |
| tv, tv_downgraded, tv_samsung | yes | no | no | the default no-account client |
| tv_simply | yes | no | yes | |
| android | no | recommended | yes, unless a player token was sent | |
| android_vr | no | recommended | yes, unless a player token was sent | all formats refused since Aug 2026 (v1.65.10) |
| ios | no | recommended | yes (https, HLS), unless a player token was sent | |
| ios_producer | no | no | no | H.264 and AAC only |
| visionos | no | no | no | not for "made for kids" videos; the client yt-dlp uses with no JS runtime |

"Token" is a PO token (proof of origin): a value made by Google's BotGuard script that shows the request came from a
real app. A format that needs one and has none is dropped by yt-dlp (it would answer 403).

Fallbacks yt-dlp adds by itself: a "made for kids" video refused by visionos / android_vr adds `ios_producer` and
`web_embedded`; a "Please sign in" gate adds `web_embedded`; an age gate adds the embedded variant of the client.

### Visitor data and the session
1. yt-dlp opens the **watch page** first (`/watch?v=ID`). From it: the page config (client version, player JS URL,
   `VISITOR_DATA`) and the web client's own player answer.
2. It sets two cookies itself, even with no cookies given: `PREF=hl=en&tz=UTC` and `SOCS=CAI` (consent answered).
   The watch page then sets YouTube's anonymous visitor cookies (`VISITOR_INFO1_LIVE`, `YSC`, `__Secure-YNID`, ...),
   which stay in memory for that extraction.
3. Clients with their own config page get it too (`/tv` for the tv clients, `m.youtube.com` for mweb): it gives the
   player JS URL for that client.
4. Every API call sends the visitor data as `X-Goog-Visitor-Id`. The request context forces `hl=en`, `timeZone=UTC`,
   `utcOffsetMinutes=0`, and the player request adds `contentCheckOk` / `racyCheckOk` and, for JS clients, the
   `signatureTimestamp` read from the player JS.

### Signature, n challenge and JavaScript
URLs from JS clients carry an `n` value to transform (without it the stream is throttled or refused), and some carry
an encrypted signature. yt-dlp downloads the player JS once per player version (cached on disk) and runs a
challenge-solver script ("EJS") in an outside JavaScript runtime: **deno** by default; node, bun and QuickJS on request
(`--js-runtimes`). The solver script ships inside the yt-dlp package (or the `yt-dlp-ejs` package; or it is downloaded
from GitHub with `--remote-components ejs:github`). Results are cached. Without a runtime yt-dlp warns and falls back to
visionos only.

### Headers and client versions (2026.12.6)
`X-YouTube-Client-Name` (a number: web 1, mweb 2, android 3, ios 5, tv 7, android_vr 28, tv_simply 75,
ios_producer 92, visionos 101), `X-YouTube-Client-Version`, `Origin: https://www.youtube.com`, `X-Goog-Visitor-Id`,
and the client's user agent (the web clients use a recent desktop Chrome user agent). Versions: web 2.20260708.00.00,
mweb 2.20260708.05.00, tv 7.20260707.07.00, tv_samsung 5.20260707, visionos 1.02, ios 21.26.4, ios_producer 0.147.945,
android 21.26.364, android_vr 1.65.10.

### Retries and fallbacks
- API calls are retried (3 times by default) on network errors, 5xx, a stray 404, an "unknown error" inside a 200
  answer and incomplete data. **403 and 429 are never retried.**
- A client whose request fails is skipped with a warning and the next one is tried. A client that answers with another
  video's data is skipped ("your IP is likely being blocked").
- The bot check is a `LOGIN_REQUIRED` status with "Sign in to confirm you're not a bot". yt-dlp does not try to get
  around it: when no client gives formats it stops with that message.
- Stream downloads use 10 MB range requests (`range=` in the URL).

### Sleep and rate options (all off by default)
`--sleep-requests S` between extraction requests; `--sleep-interval A --max-sleep-interval B` a random wait before each
download; `--sleep-subtitles S`; `--limit-rate`; `--retry-sleep`. The preset `-t sleep` sets 0.75 s between requests,
10-20 s before each download and 5 s before subtitles.

### PO token providers
yt-dlp has a plugin framework for PO tokens (`yt_dlp/extractor/youtube/pot`). Built in: only a memory cache and the
rule that binds a web token to the visitor data (or to the video, when YouTube runs that experiment); tokens are kept
6 hours. By default (`fetch_pot=auto`) a token is only fetched when the client's policy says it is required.

**bgutil-ytdlp-pot-provider** (version 2.0.2) is the common no-account provider:
- a pip plugin (`pip install bgutil-ytdlp-pot-provider`) plus a provider, either an HTTP server on `127.0.0.1:4416`
  (clone the repository, `npm ci && npx tsc`, `node build/main.js`; Node 22+ or Deno 2+; also a Docker image) or a
  script started for each call (slower);
- it runs Google's BotGuard script through the BgUtils library to make the token. **No account is needed.** Each new
  token costs a few requests to YouTube / Google (the challenge, then the integrity token), then it is cached.

## What our old fast path did differently
| | old `source.py yt` | measured requests |
|---|---|---|
| search | yt-dlp on a results URL: the home page (for the config) + the search API | 2 per search |
| lookup | yt-dlp with its defaults | 3 per video with yt-dlp 2026.8 (watch page, visionos player, a manifest); 5-6 with 2026.12 (watch page, /tv page, 3 player requests, a manifest) |
| window | stream index (64 KB) + the window bytes | 2 per clip |

What looked most bot-like:
1. **A new yt-dlp instance for every call**: every search and every lookup came from a brand-new anonymous visitor
   on the same IP, at machine speed.
2. **No pacing**: 3 workers per connection at full speed (about 1200 requests in 27 minutes); the IP was flagged
   about an hour later.
3. **Requests that give nothing**: the home page before each search, the HLS / DASH manifests on each lookup, and with
   yt-dlp 2026.12 a second client's page and player request.
4. A stream 403 (usually an expired URL) was treated as a block.

## What `source.py yt` does now
Copied from yt-dlp:
- the client table and versions (read from the installed yt-dlp, so they stay current);
- the request shape: client headers, `X-Goog-Visitor-Id`, `hl=en`, UTC, content checks;
- the lightest no-account client for lookups: `visionos` (no JavaScript, no token, 1080p H.264 where it exists),
  through yt-dlp so its watch page and session handling are used as-is; yt-dlp's full client order (tv_samsung with
  JS challenges, any PO-token plugin installed) only when visionos finds no stream;
- no retry on 403 / 429; the bot check is a stop sign, not something to work around;
- 8 MB range requests on the stream (yt-dlp uses 10 MB). **Never larger** (see "Stream speed" below).

Done differently, to send fewer requests:
- **Search**: one request straight to the search API (no home page). The answer already holds title, duration,
  channel, view count, badges ("4K") and thumbnail, so nothing is looked up until a video is picked. Cached on disk
  14 days, deduplicated. If the answer can no longer be read, yt-dlp's search is used instead.
- **Lookup**: only for picked videos; manifests skipped; cached on disk until the stream URL expires (per connection,
  since the URL is tied to the IP); a failed video is remembered for a day.
- **Stream index**: read from the exact byte range the player gives, cached per video, so a second window of the same
  video is one request.
- **Pacing**: random gaps between requests on one connection (2-6 s for the API, 0.3-1 s for stream bytes); a budget of
  300 API requests per hour and 1500 per day per connection, kept across runs (`BROLL_YT_PER_HOUR`, `BROLL_YT_PER_DAY`).
  Stream byte ranges have their own budget (1200 an hour, 6000 a day: `BROLL_YT_MEDIA_PER_HOUR`, `BROLL_YT_MEDIA_PER_DAY`),
  so a fast download does not use up the API budget; `BROLL_YT_SHARED_BUDGET=1` counts them together as before.
  Every request is logged in `youtube_requests.jsonl` with its bytes and seconds (`python source.py yt --log`).
- **Parallel ranges**: `window(..., streams=N)` / `BROLL_YT_STREAMS` (default 4; 1 = serial) fetches N byte ranges of
  the same signed URL at once. No extra API request; the same number of media requests.
- **The "most replayed" curve** (`heatmap`, 100 points) comes with the watch page yt-dlp already opens for the lookup,
  so it costs no request; it is kept in the lookup cache, and `useful_spans()` turns it into the parts of a long video
  worth downloading (source.py library). Videos with few views have no curve: the first span is used then.
- **Stop at the first sign**: a bot check or a 429 rests the connection at once (1 hour, doubled for each new block in a
  day, up to 12 hours), every worker on it stops before its next request, and the run carries on with the other
  sources. A stream 403 gets one fresh lookup; three in a row count as a block.

Not copied, and why:
- **Our own player request** (one request instead of two). Tested from every IP: without YouTube's anonymous visitor
  cookies, every no-JS client (visionos, ios_producer, android_vr, tv_simply) answers "Sign in to confirm you're not a
  bot", while the same request right after a watch page passes. Keeping those cookies in our own code would break the
  skill's no-cookies rule, so the lookup goes through yt-dlp, which opens the watch page itself. The code is still
  there, off by default (`BROLL_YT_CLIENTS`).
- **PO tokens.** visionos needs none. On the flagged datacenter IP, bgutil minted tokens with no account, but the
  player still answered with the bot check. It adds a Node server and extra requests for no gain here. If you install
  it, yt-dlp's fallback uses it automatically.
- **JS challenge solving in our code.** Only the fallback needs it, and yt-dlp does it there (install deno, or have
  node on PATH: yt_fast enables both).

## Requests per clip
For one query that keeps 3 clips (search shared by 3), first run:
- old: 2/3 (search) + 3 (lookup) + 2 (index + window) = **about 5.7 requests per clip** (about 8 with yt-dlp
  2026.12's defaults);
- new: 1/3 (search) + 2 (lookup) + 2 (index + window) = **about 4.3 requests per clip**;
- a second run on the same queries within a few hours: 1 request per clip (only the window bytes).
Rejected candidates add their lookup and window to that.
Measured at home (20 videos, 10 windows): search 1 vs 2 requests, lookup 2.2 vs 3.2 on average, window 2.8 on average
(usually 2; a hard cut in the window costs another try). So about **5.3 vs 6.7 requests per clip** on a first run.

## Stream speed (12 December 2026, home line, no proxy)
The same 1080p trailer (69 MB) downloaded in four ways, then a 39 MB trailer and a 240 s part (86 MB) of a 10-min Creative
Commons stock video. Every range was timed in the request log. The line itself gives ~8.7 MB/s (a 36 MB stock-library
file in one stream).

| ranges | streams at once | MB/s | note |
|---|---|---|---|
| 48 MB (the old library path) | 1 | 0.71 / 0.77 | every range > ~10 MB is served at ~0.7 MB/s for its whole length |
| 16 MB | 4 | 2.7 | each stream throttled to 0.7 MB/s: the throttle is per request, by range size |
| 8 MB | 1 | 5.8 / 2.9 | each range at 3-11 MB/s; the 0.3-1 s media pacing gap is the idle time |
| 8 MB | 2 | 4.6 | |
| 8 MB | 3 | 6.4 | |
| 8 MB | 4 | **8.4 / 7.0** | the line's speed (the default for source.py library) |
| 8 MB | 6 | 7.1 | no gain past 4 |

So the old library bottleneck (0.75 MB/s, "one 48 MB range a minute") was the range size, not the connection: 8 MB
ranges, 4 at once, are ~10x faster, with the same API requests and 6x more (cheap, separately budgeted) media requests.
No 403, 429 or bot check came from ~80 media requests in a few minutes.

## Test results (11 December 2026)
Every YouTube request was counted in the log. Home test: 5 searches, 1 old-way search, 20 lookups the new way, 10 clip windows, then the same 20 lookups the old way. "Bot check" = the first "Sign in to confirm you're not a bot".

| connection | requests sent | bot check | lookups that worked | resolution | clients / tokens |
|---|---|---|---|---|---|
| home (no proxy) | 144 | none from the test (16:48-16:57). One earlier probe at 15:47, our own player request without a visitor session, got it, as that request does from every IP | new path 20 of 20 (2 requests each, one needed 6); old path 19 of 20 (3 each) | 1080p on 16 of 20, 720p on 4 (they have no higher H.264 stream: the old path got the same) | visionos for 19; one video visionos refused got its stream from yt-dlp's full order (ios_producer). No PO token |
| datacenter (cloud GPU machine, Iceland) | 25 | on the first lookup, from every client (yt-dlp 2026.8 and 2026.12, tv_samsung, visionos, ios_producer, android_vr, tv_simply, and mweb / web_safari **with** PO tokens) | 0 | - | searches passed (5 of 5) |
| proxy Canada (ISP, looks residential) | 37 | on the 5th lookup, after 31 requests that passed | 4 | 1080p | visionos |
| proxy Australia (static ISP) | 10 | on the 2nd lookup, after 8 requests that passed | 1 | 1080p | visionos |
| proxy United Kingdom (static ISP, listed as a proxy) | 7 | on the 1st lookup, after the 5 searches | 0 | - | - |
| proxy United States (flagged as hosting) | 45 | none | 10 (+2 clips end to end) | 1080p | visionos; one stream URL answered 403 and yt-dlp's full client order gave a fresh one |

What this says:
- Searches pass from every IP, even the datacenter one. The bot check is on the player request.
- A player request with no visitor session gets the bot check from any IP; through yt-dlp (watch page first) it passes
  where the IP is clean.
- PO tokens do not lift the check on a flagged IP; they are not needed on a clean one (visionos needs none).
- Static ISP proxies differ a lot: one passed everything, the others were flagged after 1 to 3 lookups. Test each.
