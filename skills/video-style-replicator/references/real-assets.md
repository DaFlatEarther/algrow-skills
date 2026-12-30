# Real assets: logos, official media, posts and screens

Open this when a line names a brand, a product, an app, an event, a post or a document. `S="<skill_dir>/scripts"`. A copy of
a style looks poor when the reference shows the real stage, the real app and the real post, and yours shows a stock city.
Everything here works without accounts or keys.

## Naming the subject in the plan

`source.py real` and `source.py posts` search with what the plan says, so write it there:

```json
{"topic": {"entities": ["<product>"], "exclude_channels": ["<the reference channel's id or @handle>"]},
 "mix": {"footage": 0.35, "graphics": 0.40, "game": 0.20, "cards": 0.05},
 "shots": [
  {"id": "s05", "line": "...", "role": "game", "subject": "a castle built on a table in augmented reality",
   "real": {"entities": ["<product>"], "terms": ["castle", "table"], "want": ["official_yt", "appstore"]}},
  {"id": "s06", "line": "And at first, people were thrilled.", "role": "footage", "subject": "a crowd cheering at a stage demo",
   "real": {"entities": ["<product>"], "want": ["event_yt"], "event": "<conference and year>", "event_terms": ["<word in the captions>"]},
   "posts": {"youtube_comments": true, "x": true, "date": "2019-05-17", "n": 3}},
  {"id": "s12", "line": "...", "real": false, "queries": ["rain window street"]}]}
```

- `subject` is what must be in the frame. The picture checks and your review judge against it.
- `entities` are names Wikidata knows. They are resolved once into `broll/_real/entities.json`: official sites, logos,
  channels, handles, store ids, dates. Open that file, correct a wrong match or add a missing channel, and run again.
- `date` narrows posts and media to that week or month. `mix` is the reference's shot mix; the pick reports against it.

Run all lines in one go: each official video is scanned again for every later line, and a moment serves one line only.

## What each source gives

| `want` | Finds | Notes |
|---|---|---|
| `official_yt` | trailers and announcements, on the rights holder's own channel | needs `--yt`; the best 2 or 3 scenes become candidates |
| `event_yt` | the moment in an event, found in the captions with `event_terms` | about 75 s around it is downloaded; a presenter on stage is wanted here |
| `x_media` | videos and pictures attached to official posts near the date | 720p at most |
| `appstore` | store screenshots, archived ones when the app is gone | portrait phone screens: they need a phone device |
| `site` | the share picture and large pictures of official and press pages, archived when gone | |
| `wiki` | Fandom and other MediaWiki pages (`--wiki .../api.php` adds one) | some hosts refuse scripts; they are skipped, not worked around |
| `commons`, `enwiki`, `archive`, `nasa` | free archives naming the subject | |

Without `--yt`, `source.py real` sends nothing to YouTube: subject videos come from the library.

Never use other creators' commentary or re-uploads as if they were the subject's own footage.

## Cut-outs

A person or an object taken out of its photo is only as good as the model that cuts it. The default of `rembg` (u2net) eats hair, hands and thin
parts: use BiRefNet, `rembg i -m birefnet-general-lite IN.jpg OUT.png` (people and things; `birefnet-portrait` for a face with difficult hair).
One at a time: each run takes about 4 GB of memory. Look at every result on a bright colour before using it, and check the edge of the shoulders
and the hair. A photo already cropped through the chin or the forehead is not used as a cut-out.

## Logos

- A real brand on screen shows its real, current logo. Never redraw it in type. An old logo only when the line is about
  that time.
- Sources in order: Wikidata's logo (property P154, the one without an end date), the file on its Wikipedia article, the
  official site. A thumbnail or a screenshot is not a logo source.
- Unaltered: no recolour, no stretching, no effect that changes the mark. Shown in its own shape, not forced into a square
  or a circle. The film's overall look on top is fine.
- It identifies the subject and must not suggest that the brand made or approves the video.
- SVG files need `cairosvg`, `rsvg-convert` or Inkscape.

## Screens: `source.py capture` and `source_queue.py capture`

- **Videos and channels**: `capture yt ID` gives the real thumbnail, title and channel name. Rebuild the interface around
  them in HTML.
- **Pages**: `capture page URL [--full] [--selector CSS] [--scale 2] [--dark] [--name N]`; `--full` for a page that
  scrolls, `--selector` for one article or table, `--images PX` to save the page's own large pictures. The queue's
  `capture` also tries archived copies and the same story at another outlet (`--when`, `--alt`, `--story`).
- **Documents**: `capture pdf URL --page N --find "phrase"` gives the page and the box of each phrase, ready for a
  highlight.

Look at every capture: consent banners, half-loaded pages and login walls happen. A login wall or bot check is reported,
never worked around; use an archived copy, the press kit, or the user's own screenshot.

A capture is raw material. Frame it as the reference frames documents: close on the passage the voice reads, the rest dimmed or
blurred, the highlight on the exact words. No line of text cut at an edge, no border of the browser left in.

## Posts and comments: `source.py posts`

- **X**: the official account's posts are found through the Wayback Machine's index, then read from the public endpoint
  that embedded posts use. Deleted posts are not used.
- **YouTube comments**: the top comments under the official video. The card shows YouTube's relative date ("5 years
  ago"), never an invented one.
- Reddit, Bluesky, Instagram, TikTok and Facebook need an account. Say so in the report when a line would need them.

Rules for a card:

- The real text, unchanged. A long post is shortened with "...", never reworded.
- The real handle and date. The real avatar for official accounts only; private people get a neutral one.
- Prefer official accounts and public figures. Do not single out a private person or show anything that exposes them.
- Never attribute an invented quote to a real person or handle. When nothing real is found, there is no card:
  show something else that is real for that line.
- The card's look (font, radius, colours, torn edge) comes from the reference: `--style card_style.json`.

## Records

**`ASSETS.md`**, one line per visual, checked by `run.py`:

```
- s03: capture | captures/yt_ID.jpg (https://www.youtube.com/watch?v=ID) | the real thumbnail in the video grid
- s05: real | https://commons.wikimedia.org/wiki/File:... | the venue in 2019
- s07: procedural | - | animated counter, a motion graphic
```

There is no kind for "I redrew the real thing". No capture of that screen exists? Show the words of the line, the place, the people or
another real thing of the story.

Official material is marked `use: editorial` in the manifest: short, credited excerpts for commentary. Whether that is fair
use where the film is published is the user's decision; say it once in the report.
