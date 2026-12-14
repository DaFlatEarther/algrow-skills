# Real assets: brand logos, official media and real posts

A clone looks poor next to its reference when the reference shows the real thing (the real stage, the real app, the
real tweet) and the clone shows a stock city or a drawing. This page is how the skill finds the real thing, with no
account, no cookies, no proxies and no paid API, and how it uses it fairly.

## Order of work

**Priority for every visual (a professional editor's order).** 1. the authentic asset from its source (the real
thumbnail, trailer, post, logo, document); 2. an authentic screenshot captured automatically (`source.py capture`);
3. verified alternative footage or imagery of the same subject; 4. a faithful reconstruction, only when nothing real
exists (say what was searched in ASSETS.md); 5. procedural / generated pictures, for what they are good at
(motion graphics, transitions, explanations, environments). Never draw a fake version of something that exists
online because it is easier. The reference video is never a source: only its editing is copied.

0. `source.py capture yt|page|pdf ... --out BROLL/<shot>` : the screens a line names (see "Screens" below).
1. `source.py real PLAN.json --out BROLL` : real pictures and clips of each line's subject.
2. `source.py posts PLAN.json --out BROLL [--style card_style.json]` : real posts and comments as cards.
3. `source.py stock PLAN.json --out BROLL` : stock, only for lines with nothing real (and lines marked `"real": false`).
4. `source.py vision BROLL --plan PLAN.json`, look at every strip, write `_vision/verdicts.json`.
5. `source.py pick BROLL --plan PLAN.json --before before.json --sheets DIR --credits CREDITS.md`.

All of them write into the same `BROLL/manifest.json`. Each candidate has a `tier` (official, real, generic), a `kind`
(video, photo, screen, logo, post), its source page, its author and its licence or editorial-use note.

## 1. Find the real subject of each line

For every line, name what is really being talked about: a game, an app, an event, a person, a place, a product or a
date. Write it into the plan; do not leave it to guessing.

```json
{"topic": {"entities": ["Minecraft Earth"], "exclude_channels": ["<the cloned channel's id or @handle>"]},
 "mix": {"footage": 0.35, "graphics": 0.40, "game": 0.20, "cards": 0.05},
 "shots": [
  {"id": "s05", "line": "tap on blocks, and build a castle on your kitchen table", "dur": 3.4, "role": "game",
   "subject": "a Minecraft castle built on a table in augmented reality",
   "real": {"entities": ["Minecraft Earth"], "terms": ["castle", "table"], "want": ["official_yt", "appstore"],
            "yt_queries": ["reveal trailer"]}},
  {"id": "s06", "line": "And at first? People were hyped.", "role": "footage",
   "subject": "a crowd cheering at a live game demo on a stage",
   "real": {"entities": ["Minecraft Earth"], "want": ["event_yt"], "event": "WWDC 2019", "event_terms": ["Minecraft"]},
   "posts": {"youtube_comments": true, "x": true, "date": "2019-05-17", "n": 3}},
  {"id": "s12", "line": "staring at the same street.", "real": false, "queries": ["rain window street view"]}]}
```

- `subject` is what must be **in the frame**, in plain words. The picture checks and the vision pass judge against it.
- `real.entities` are names Wikidata knows. `source.py real` resolves them once and caches the result in
  `BROLL/_real/entities.json`: official sites, logos, the rights holder's YouTube channels and X handles (of the
  entity, then of its developer, publisher, owner, organiser and series), App Store and Google Play ids, Fandom ids,
  start and end dates. Open that file. Fix a wrong match or add a missing channel by hand, then run again.
- A date in the line ("January 5th, 2021") or `real.date` narrows posts and media to that week or month.
- `role` is the kind of shot the reference would use there (see the shot mix in STYLE.md). It steers the pick.

## 2. Brand logos

- **When a real brand appears in a line, show its real, current logo.** Never redraw it in your own type. Never make a
  look-alike.
- Sources, in order:
  1. The logo on Wikidata (property P154, on Commons). The current one is the one with no end date.
  2. The logo file on the subject's Wikipedia article. These are often non-free, which is fine for editorial use.
     The file page usually names the official source of the logo, and that is tried too.
  3. The official site.
- Show logos unaltered:
  - no recolour, no stretching, no added effects that change the mark;
  - the style's lens look over the whole frame is fine.
- Use an old logo only when the line is about that era.
- A logo is a trademark. It identifies the subject; it must never suggest that the brand made or endorses the video.
- SVG logos are converted with `cairosvg` (`pip install cairosvg`), or with `rsvg-convert` or Inkscape when installed.

## 3. Official media

- **Trailers and announcements (`official_yt`).** Only from the rights holder's own YouTube channel, which comes from
  Wikidata, never from a re-upload.
  - The search runs inside the channel. When a channel has no search tab, it runs as a normal search, kept to the
    official channel ids.
  - The video is read once (only its video stream) and cut into scenes.
  - SigLIP scores each scene against the shot's `subject`. The 2 to 3 best scenes become candidates, each as long as
    the shot plus 1 s.
  - Use short excerpts only (a few seconds per shot), credited, for commentary.
- **Event footage (`event_yt`).** Set `real.event` (e.g. "WWDC 2019", "The Game Awards 2019").
  - The organiser's channel comes from Wikidata.
  - The moment is found in the video's captions (`event_terms`), and only about 75 s around it is downloaded.
  - A presenter on stage is wanted here: it is a soft note, not a reject.
- **Official posts' media (`x_media`).** Videos and photos attached to the subject's official X posts near the
  line's date. These are often the same trailer, sometimes a clip that exists nowhere else.
- **One trailer, many lines.** Every official video fetched in a run is listed in `_real/official_videos.json` and
  scanned again for each later line, so the trailer still serves the script when YouTube is off.
  - Long scenes (soft transitions leave few hard cuts) are split into windows as long as the shot.
  - Each line gets its own moment: a window already kept by another line is skipped, and only the kept clips count.
    Run all lines in one go, in script order, so the earliest lines get first pick.
- **App screens (`appstore`).** App Store screenshots come from the iTunes lookup (no key). When the app has been
  removed, they come from the Wayback Machine's copy of its store page. They are portrait phone screens: show them in
  the style's phone or screen device, never stretched to 16:9.
- **Press and official sites (`site`).** The site's share picture (og:image) and its large named pictures, including
  press and media pages one level down. When the site is gone, the archived copy is used.
- **Wikis (`wiki`).** Fandom wikis come from their Wikidata ids; `--wiki https://.../api.php` adds any other
  MediaWiki.
  - Some wiki hosts refuse scripts. Fandom's image server answers HTTP 403, and minecraft.wiki shows a bot check.
  - Such a refusal is recorded once and the host is skipped for the rest of the run. It is never worked around.
- **Free archives (`commons`, `enwiki`, `archive`, `nasa`).** Wikimedia Commons files that name the subject, the
  pictures of the Wikipedia article, Internet Archive films with a CC or public-domain licence, and the NASA library
  for space subjects.

**Never** use the cloned channel's footage, logo, name, intro or music. Put its channel id and handle in
`topic.exclude_channels` or `--exclude-channel`, and every source refuses them. Never use footage that is another
creator's commentary (reaction videos, re-uploads).

## 4. Real posts and comments (`source.py posts`)

When the reference shows real tweets or comments, use real ones about your subject, in the channel's card style.

- **Official X posts.** The URLs of the account's posts come from the Wayback Machine's URL index. A post id holds its
  date, so the posts of the line's week are found without opening each one. The text, date, likes and media then come
  from X's public embed endpoint (the one embedded tweets use).
  - No login is needed.
  - A deleted post does not answer and is not used.
- **YouTube comments.** The top comments under the official video, read with yt-dlp (a few requests, no cookies).
  - YouTube shows only a relative date ("5 years ago"). The card shows that text, never an invented exact date.
  - Comments with links, @mentions, hashtags or slurs are skipped.
- **Not reachable without an account (checked December 2026):** Reddit search and JSON (HTTP 403), Bluesky search
  (403), Instagram, TikTok and Facebook. Say so in the report when a line would need them.

Rules for every card:
- Use the real text, unchanged. A long post is trimmed with "...", never reworded.
- Use the real handle, and the real date or YouTube's relative date.
- Use the real avatar for official accounts only. Private people get a neutral letter avatar: their photo is not
  needed to quote them.
- Prefer the subject's official accounts and public figures. Do not single out a private person, and never show
  anything that could expose them (a full name they did not post under, a location).
- **Never invent a quote and attribute it to a real person or a real handle.** When nothing real is found, the
  script makes one clearly generic card: "a player", no handle, no date, marked illustrative in the manifest. Say so
  in the report.
- Every quoted post goes into CREDITS.md with its author, date and URL.

Card look: copy the reference's card (font, radius, colours, a torn edge) into `card_style.json`. The cards are 2x
PNGs with a transparent background, ready to stack and pop in like the reference's.

## Screens of the subject (`source.py capture`)

When a line names a video, a channel, a website, an app, an article or a document, show the real one:
- `capture yt ID|URL ...` : the real thumbnail (max resolution, from the image CDN) + title + channel (oEmbed, one
  request each). A YouTube UI device (watch page, grid, channel row, search results) is rebuilt in HTML AROUND these
  real thumbnails and titles; find the video ids with `source.py yt` search or the user's links.
- `capture page URL [--full] [--selector CSS] [--scroll PX] [--dark]` : a real screenshot of a public page (consent
  banners and pop-ups closed). `--full` for scrolling devices, `--selector` to isolate one article, post or table.
- `capture pdf URL --page N --find "phrase"` : a real document page, with the boxes of the phrases to highlight.
Login walls and bot checks are reported, never worked around; then use an archived copy (web.archive.org/web/URL),
the official press kit, or the user's own screenshots. LOOK at every capture before using it.
A captured page is raw material, never shown whole: frame it the way the reference frames documents (zoom on the
passage that the voice reads so it fills most of the width, the rest dimmed or blurred, the highlight / box / underline
of the reference on the exact words from `--find`), read at playback size before keeping it.

**ASSETS.md** (in the job folder, checked by `run.py`): one line per visual of the film or demo.
```
- s03: capture | yt_DPMluEVUqS0.jpg (https://www.youtube.com/watch?v=DPMluEVUqS0) | the real thumbnail in the YouTube grid device
- s05: real | https://commons.wikimedia.org/wiki/File:... | the venue in 2019
- s07: procedural | - | animated counter, a motion graphic
- s09: rebuilt | - | the 2014 launcher screen; searched: Wayback 2014-2016, press kit, Commons, Reddit (no capture exists)
```
A `rebuilt` or `procedural` picture of something real needs `searched:` with what was tried.

## 5. Quality bar (every clip)

- Resolution 1080p or more where it exists. Official trailers often come at 720p on X; YouTube gives 1080p. The pick
  prefers the higher one.
- Sharp, well exposed, real motion. `clean_check` flags soft, dark and low-resolution files; a still inside a video
  file is a `slideshow` and is rejected.
- **Matches the line.**
  - `subject_check` uses SigLIP on 3 frames. Stock uses the strict threshold (0.03 instead of 0.01).
  - Talking heads and presenters are judged relative to the subject. They are rejected in stock and are a soft note
    in official or event footage.
  - `clean_check` rejects burnt-in captions that move or change ("caption"): subtitles, animated titles, words
    trailing off with "...".
  - Then **the vision pass**: Claude looks at the 3-frame strip of every candidate next to its line and writes match,
    weak or reject with a reason. A candidate nobody looked at loses a point. This pass is not optional: the checks
    above miss things a viewer sees at once.
- **Fits the shot mix.** STYLE.md measures how much of the reference is footage, graphics, game capture and cards.
  Give each shot its `role` and the plan its `mix`. `source.py vision / pick` reports the mix of the picks against the reference.
- Kept from the stock rules:
  - clean 16:9 for full-frame footage;
  - no burnt-in credits or watermarks;
  - no other channel's branding (`foreign_brand`: an @handle, "subscribe", or a URL that is not the subject's own);
  - never Dailymotion;
  - no cookies, logins or proxies.
- Real logos and interface inside official material are wanted, not rejected.

## 6. Rank, pick and fall back (`source.py vision / pick`)

- Every candidate gets a score, and every term of it is written out: tier, vision verdict, resolution, motion,
  sharpness, exposure, role fit, moment match, doubts, and variety against the previous shot.
- The pick is the top score. Its fallback chain is the next three, then "a graphic device from the style".
- Post cards are listed separately, official first, then by likes.
- One sheet per line (1920 px wide) shows:
  - the line;
  - before (the current sample) next to after (the pick), and why it was picked;
  - the ranked candidates with their reasons and licences;
  - the cards and the rejects.
- Look at every sheet before showing anything to the user.

## 7. Licences and credits

- Free licences (CC, public domain) are recorded as they are, with the author and the licence.
- Official material (trailers, store screenshots, press pictures, logos, posts) is marked
  `use: editorial`. It is used in short excerpts, credited, for commentary on the subject.
  - Whether a use is fair is the user's call where they publish. Say this once in the report; do not hide it.
- `source.py pick --credits CREDITS.md` writes the source URL and the licence or editorial note of every picked
  asset and every card. It writes them between `<!-- sourcing:start -->` and `<!-- sourcing:end -->`, and keeps the
  rest of the file.
- Credits go in the description, never burnt into the picture.

## 8. Limits

- No account means no Reddit, Bluesky, Instagram, TikTok or Facebook posts, and no X search: only the URLs the
  Wayback Machine has seen for an account.
- Fandom's image server and some wikis refuse scripts. Their files are listed but not downloaded.
- X serves official videos at 720p at most.
- Wikidata may miss a channel or a handle. Add it in `_real/entities.json`.
- YouTube allows a few hundred requests an hour from one home connection. A real pass costs about 3 to 10 requests
  per official video (search, lookup, stream ranges, captions, comments). The run stops YouTube at the first bot
  check and goes on with the other sources.
