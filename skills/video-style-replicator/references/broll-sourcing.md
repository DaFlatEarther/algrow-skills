# B-roll sourcing: providers, the library, checks

Open this when a search returns poor results, a clip is refused, you source an archive style, or you write the library
topics. `S="<skill_dir>/scripts"`. The order of sources and the commands are in [step 3](../steps/3-source.md); logos, posts and official media are
in [real assets](real-assets.md).

## Providers

| Provider | What it is good for | Licence |
|---|---|---|
| YouTube (`source.py library`) | the subject itself: official videos, events, other videos about it | the uploader's; short excerpts for commentary are the user's decision. `"cc": true` on a topic keeps Creative Commons only |
| `commons` | real people, places, events, objects | CC or public domain, per file, often with attribution |
| `openverse` | photos from Flickr CC and open collections | CC, per file |
| `archive` | newsreels, old documentaries, public-domain films | check the item's page |
| `nasa` | space, Earth, aviation | public domain; no use of the logo, no suggestion of endorsement |
| `loc`, `nara` | US historical photos and documents | public domain |
| `mixkit`, `coverr` | clean generic stock video | free licences, no attribution needed |

Not used: Pexels, Pixabay, Dailymotion (URLs from them are refused), paid stock, image-search results without a licence.
Instagram, TikTok and Facebook need an account, so they are out of reach.

Generic lines go to Mixkit and Coverr first, then to the archives. Creative Commons stock on YouTube is thin, mostly city
aerials and drives: a last resort for generic lines.

**What to expect.** History, science, nature, cities and space are well covered. Products, games, apps and events are good
through official videos, stores and captures. A specific living person, last week's news or a small creator are thin:
plan more captures and devices.

## Writing queries

- Name what would be *in the frame*: "inflation hit 9 %" becomes `supermarket price tags`, `shopping cart groceries`.
- 2 to 4 words, nouns first, no abstract words.
- 2 or 3 `queries` per shot, from specific to generic: `["Hoover Dam aerial", "concrete dam river", "hydroelectric dam"]`.
- Exact names for Commons, Openverse and archives; descriptions for stock.
- The era must match what is told: archival pictures for a 1930s story, never modern stock.
- Try the exact subject, then a wider picture of the same idea, then a related concrete image. After that, change the
  device.

Commons, Archive and YouTube results need the query's words in their title, because their search also matches
descriptions. Titles with trailer, gameplay, interview, reaction, simulator, render and similar words are skipped for
generic searches.

## The library: search per film, not per shot

An editor gathers 20 to 30 source videos and cuts every shot from them. Searching per shot cost about 19 requests per clip
kept: 269 requests and 47 minutes for 15 shots in one run. From a library, 97 search and lookup requests covered 100 of
146 footage lines.

1. **Topics.** 10 to 20 searches in `build/library_topics.json`: official videos, the event, uses, news, rivals, and one
   per recurring generic theme. `source.py library -h` shows the format. Useful fields: `"official": true` with
   `"channels"`, `"pick": [ids]` to pin videos you saw in the results, `"have"` for files already on disk, `"windows":
   [[a, b]]` to download only some seconds, `"n"`, `"span"`.
2. **Download.** One lookup per chosen video, then only the useful part at 1080p: official videos up to 600 s; longer ones
   by their most replayed 300 s; stock 120 s.
3. **Index and cut.** Each video is indexed as it lands. `source.py cut` matches lines to moments, keeps windows without
   cuts, and draws review sheets with lettered candidates. A moment serves one shot.
4. **Verdicts.** `{"s014": "AB", "s018": ""}`: letters in order of preference, empty when none fits. `--final` fails on
   any empty line, so a missing picture is never discovered in the film.
5. **A second round** for empty lines: a few more topics, then `LIBCUT_OUT=broll_lib2 LIBCUT_ONLY=ids.json
   LIBCUT_AVOID=broll_lib/picks.json python "$S"/source.py cut`, and `verdicts --dir broll_lib2 --merge`.

Notes:

- Automatic matching on official videos is unreliable: it likes logo cards and presenters. For the important shots, make a
  contact sheet (`source_queue.py sheet FILE --out SHEET.jpg --n 48`) and choose the window yourself.
- Trailers cut fast and give few clean takes of 3 or 4 seconds. Plan more sources, or shorter shots.
- Windows come from the body of a video: past min(25 s, 15 %) and before the last max(15 s, 10 %). To use an intro on
  purpose, set `"intro_ok": true` on the library entry or `"keep_intro": true` on the shot.
- Put duplicates and watermarked videos in `library/exclude.json`.
- **Time** for a 10-minute film on a home connection: 45 to 55 minutes for the full automatic pass, limited by the
  processor (indexing and stock checks), not by the download. Start it first. A 60-minute film needs 4 to 5 hours of
  machine time over 2 or 3 sessions ([YouTube access](youtube-access.md)).

## Clean windows

- One continuous take per window. `source.py window` scans at full frame rate: a cut, dissolve or black frame within 0.05
  s excludes it; two or more cuts mean a montage.
- `source.py lead-in` marks a flat first 0.6 s (an empty frame, a fade, a title being built): "IN?" on the sheets.
- Ask for H.264, 1080p or less, 30 fps or less, SDR. Other files are fine after `normalize_clips.py`: it fixes frame
  rate, HDR, bars, colour tags and keyframes, and drops clips slowed below about 15 real frames per second. Look at its
  `_warp/` strips. A 24 or 25 fps source in a 30 fps film is not a fault.
- `reframe.py check` flags clips whose sharp picture is a small box; `reframe.py fix CLIP --box auto` centres it over a
  blurred copy. For a dark picture, give the box by hand (`--box x0,x1,y0,y1`).

## Checking candidates

**The scripts** reject on download: a picture that does not show the subject (SigLIP score under 0.01; for stock
only with `--picture-check`: without it look at `_sheets/candidates_01.jpg`), talking heads, burnt-in text and logos, slides, animation and games, dark, blurred or low-resolution clips.
Three shot fields help: `"subject"` (what must be in the frame) when the query is loose, `"loose_subject": true` to accept
a wider match, and `"bw_ok": true` to accept black-and-white or 4:3 archive footage. For a vertical film, pass
`--orientation portrait` to `source.py stock`. Reasons are kept under `rejected` in the manifest. Without `torch` the subject check is skipped, and
your eyes do it alone.

**Your eyes** decide. Reject:

| Fault | Examples |
|---|---|
| a logo or watermark, even in one frame | a channel logo, an agency name, a photographer's name in thin letters across the middle, which text recognition misses |
| a render or an AI picture | a perfect Moon behind a window, melted details in a city; the scripts cannot tell |
| text added on the picture | subtitles, name tags, tickers, trailer title cards, end cards with a URL |
| not camera footage where footage is expected | a game, an advert, a slide, an animation |
| the wrong subject or era | a soldier's interview for "London in the war", colour stock over a 1940s story |
| a keyword match | a coin for "cents", a film slate for "cut", an office for "company", money rain |
| the same picture as the shot before, or the same clip uploaded twice | |

Text that belongs to the scene (a ship's name, a street sign) is fine. Read the line, then say what the clip shows: if a
viewer would not connect them, reject it. In one full film, a fresh reviewer rejected 26 of 171 clips the ranking had
chosen.

## Repeats

Each file carries a `source_id` in the manifest (`yt:<id>`, the page address, or the file name without `_rf`, `_norm`,
`_cfr`, `_slow`), so a renamed or reframed copy still counts as the same source. A window is used once; a source video at
most 3 times, 90 s apart; official footage of the subject may return with another moment. Blurred footage behind a logo or
a quote takes its own unused window.

## Archive styles (photos shown as prints)

- `source.py stock ... --style STYLE.md`, `--allow-portrait-prints`, or `"framing": "print"` on a shot keeps portrait and
  square photos and judges them on their long side.
- Add `loc,nara` to `--providers`. When loc.gov refuses the connection, or without a free `NARA_API_KEY`, copies on
  Wikimedia Commons are used; `via` in the manifest says which.
- Wikimedia photos come as thumbnails up to 1920 px; `--originals` gets the full scans.
- A scanned document is marked `document` and kept. Text added on top of a scan is still rejected.
- Old footage next to modern stock looks cheap: grade them together, or keep the eras apart.

## Credits

`manifest.json` keeps provider, page, author and licence for every candidate. `pick --credits CREDITS.md` writes the
chosen ones. CC BY and CC BY-SA need author and licence in the description, never on screen.
