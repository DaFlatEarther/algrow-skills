# YouTube access: limits, speed, and what a block means

Open this when YouTube refuses requests, when you plan a film longer than about 20 minutes, or when downloads are slow.
`S="<skill_dir>/scripts"`. Everything here works without cookies, accounts or keys, and stays that way.

## In the Algrow app

There the scripts download through Algrow, and the limits below do not apply:

- **Up to 100 downloads at once**, in a lane only this skill uses. Give a command everything it should fetch and run it in the
  background; never fetch one by one.
- **A download link works for one hour.** Algrow deletes its working copy as soon as a download is done, and the stored file after
  that hour. So links are never kept, shown or shared: when a file is missing, run the same command again.
- **On this computer** the whole videos (`reap/full/`) go when the kit is saved, and the frames of a proof as soon as its clip is
  made. The kit, the proofs, the 360p videos and the sharp clips stay.

## With Algrow, outside its app

When you have Algrow's `download_video` tool, it comes first, and it is never required. When it refuses (hourly limit, ended subscription), the scripts say why and leave the user's own
connection alone until they have said yes to it (`onboard.py save --downloads home`). YouTube then sees nothing from the user's connection,
and the limits below do not apply.

- **Ask for all the files together**, never one by one: 30 clips asked for at once came in 2 minutes, and one after the other they
  take most of an hour. Whole videos take 1 to 4 minutes each, side by side.
- At most 30 requests a minute, of any kind. "Requests/min" in an answer means wait a minute and ask again.
- "Too many at a time" means this account has the number of its plan (1, 3 or 6): go on with that many.
- A request that times out goes on by itself: ask for the same file again a minute later and it is ready.
- Always ask for `quality: "1080p"` when the picture will be looked at closely, even when the listing shows less.

## Limits in practice

| Fact | Consequence |
|---|---|
| About 1,200 requests in 27 minutes passed, and the block came about an hour later | a block can show up late: a run that seems fine may already be too fast |
| One home connection met the bot check after about 260 search and lookup requests (plus 236 media ranges) in 2 h 27 min, another day after about 495 | plan at most about 250 such requests per connection per session, then let it rest several hours |
| A block lasts about an hour and grows when you insist | stop; the scripts rest the connection for 1 h, doubled for each new block that day, up to 12 h |
| Searches pass from any address; looking up a video is what triggers the check | the check is on lookups, so choose videos from search results before looking them up |
| Datacentre addresses are refused at the first lookup | never download from a rented machine; send it the files |

Typical cost: a reap of 6 videos is 60 to 120 requests, a sweep of 10 whole videos about 150 (half of them media), the sharp
clips of a pack 2 requests per video plus 1 or 2 media ranges per moment (ask for them all in one `channel clip --list` call), a
10-minute film from a library about 100, a 60-minute film 550 to 600, spread over 2 or 3 sessions.

`source.py yt --log` shows what was used, per connection.

## The built-in pacing

- 2 to 6 seconds between search and lookup requests, 0.3 to 1 s between media ranges.
- Budgets per connection, kept across runs: 150 API requests an hour and 450 a day (`BROLL_YT_PER_HOUR`,
  `BROLL_YT_PER_DAY`); 1,200 media ranges an hour and 6,000 a day (`BROLL_YT_MEDIA_PER_HOUR`, `BROLL_YT_MEDIA_PER_DAY`).
  They are a hard stop, not a safe target. The day counts over all projects on that connection.
- The first bot check or 429 stops the connection at once; the run goes on with other sources. A 403 on a stream is
  usually an expired link and gets one fresh lookup; three in a row count as a block.
- Results are cached: searches for 14 days, lookups until the link expires.

Run one reap or one library at a time. Do not raise the budgets to go faster, and do not retry around a block.

**When a block stops the reap, tell the user at once** and give the choice: send the missing files (or a folder of them), name proxies they
own (below), or let the connection rest. Do not wait for hours in silence and do not swap the reference for another channel.

## Speed

YouTube slows any request for more than about 10 MB to 0.7 MB/s for its whole length. Measured on a line of 8.7 MB/s:

| Ranges | At once | MB/s |
|---|---|---|
| 48 MB | 1 | 0.7 |
| 16 MB | 4 | 2.7 |
| 8 MB | 1 | 3 to 6 |
| 8 MB | 4 (default) | 7 to 8.4 |
| 8 MB | 6 | 7.1 |

So 8 MB ranges, 4 at a time, and no gain beyond (`BROLL_YT_STREAMS`, or `--streams` on `source.py library`).

## How the lookups work

- `source.py yt` uses yt-dlp. A search is one request to YouTube's search API and already gives title, length, channel,
  views and thumbnail. A lookup opens the watch page and asks the `visionos` client for the streams: 2 requests, no
  JavaScript, up to 1080p in H.264. If that client finds nothing, yt-dlp's full order is tried.
- About 1 video in 5 has no H.264 stream above 720p.
- The "most replayed" curve comes with the watch page at no cost; the library uses it to choose which part of a long
  video to download.
- Proof-of-origin tokens did not lift the check on a refused address, and are not needed on a good one.
- Keep yt-dlp current: when every lookup fails at once on a good connection, update it before suspecting a block. Its
  fallback needs a JavaScript runtime (deno or node).

## Proxies

Optional and never needed. `BROLL_PROXIES="http://user:pass@host:port,..."`, or a file named in `BROLL_PROXIES_FILE`:
one per line, `http://user:pass@host:port` or `host:port:user:pass`; each is its own lane with its own budget. For good: `python "$S"/onboard.py save --proxies-file PATH`
keeps the path (never the proxies), and every download reads it when neither variable is set; `save --downloads home` ends that. `BROLL_NO_DIRECT=1`
leaves the home connection out while it rests. Use only proxies the user gave for this, read them from their file, never print or copy them. Fixed residential-provider addresses vary a lot (of four tested, one passed
everything, the others were refused after 1 to 5 lookups), so test each. Proxies are for spreading a large job, not for
getting round a block or an access rule.
