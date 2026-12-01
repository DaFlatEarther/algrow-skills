# Engine reference: research/style.json + edit/plan.json

`tools/sv build` turns these two files into `studio/src/timeline.json` (composition **StyleVideo**) and one audio mix
`studio/public/m/mix.wav`. You never write TSX for a normal video; everything below is data. Paths are relative to the
project folder. Times are **anchors** (see the end).

## style.json (the channel, written once per channel in `_styles/<handle>/style.json`)

```json
{
  "channel": "@handle", "scanned": "2026-11-24", "size": [1920, 1080], "fps": 30,
  "theme": {
    "bg":   {"type": "color|gradient|image", "value": "#101010", "value2": "#000", "image": null},
    "look": {"filter": "contrast(1.08) saturate(0.85)", "bw": false, "tint": {"color": "#ff9a3c", "opacity": 0.12, "blend": "soft-light"},
             "vignette": 0.3, "grain": 0.3, "letterbox": 0, "vhs": 0, "scanlines": 0},
    "captions": {"mode": "phrase|karaoke|word|line|none", "font": "Montserrat:800", "size": 64, "color": "#fff", "active": "#ffd400",
                 "stroke": "#000", "strokeW": 0, "shadow": true, "upper": true, "y": 0.8, "maxW": 0.8, "maxWords": 3, "maxChars": 22,
                 "box": null, "anim": "pop|fade|slide|none", "activeScale": 1.0, "punct": "strip|keep"},
    "text":  {"font": "Montserrat:800", "size": 120, "color": "#fff", "accent": "#ffd400", "stroke": "#000", "strokeW": 0, "shadow": true,
              "upper": true, "anim": "pop|stamp|slide|fade|type|words", "box": null, "maxW": 0.86},
    "title": {"style": "center|band|corner|number|underline", "font": "Montserrat:800", "size": 110, "color": "#fff", "accent": "#ffd400",
              "bg": "rgba(0,0,0,0.55)", "upper": true, "subFont": "Montserrat:600", "subSize": 46, "subColor": "#ddd",
              "fill": 0.85},   // fill (optional) = card titles scale to span that share of the width (big key-term cards)
    "card":  {"bg": "#0d0d0d", "bg2": "#000", "texture": "none|paper|grunge"},
    "lower": {"style": "bar|tag|underline", "font": "Montserrat:700", "size": 44, "color": "#fff", "bg": "#d81e1e", "sub": "#fff", "subBg": "#111"},
    "frame": {"radius": 24, "border": "#fff", "borderW": 6, "shadow": true, "scale": 0.8, "tilt": 0, "bg": "theme|blur"},
    "corners": {"color": "#fff", "len": 66, "width": 4, "inset": 70, "opacity": 0.92, "zoom": 0.06},
    "tags":  {"font": "Poppins:700", "size": 42, "color": "#111", "bg": "#fff", "bar": "#ff7112", "accentFont": "Barlow Condensed:800i",
              "accentSize": 50, "accentColor": "#fff", "accentBg": "#ff7112", "accentBar": "#fff", "subFont": "Poppins:500", "subSize": 28,
              "subColor": "#fff", "subBg": "rgba(10,14,18,0.6)", "pointer": true, "x": 0.056, "y": 0.86},
    "place": {"font": "Montserrat:700", "size": 40, "spacing": 3, "pin": "#ff7112", "pillBg": "#ff7112", "radar": true, "radarSize": 72, "x": 0.045, "y": 0.86},
    "pill":  {"font": "Montserrat:700", "size": 30, "color": "#111", "bg": "#fff", "dot": "#ff7112", "x": 0.045, "y": 0.87},
    "analog": {"vcrFont": "VT323:400", "monoFont": "Courier Prime:700", "serifFont": "Old Standard TT:400"},   // fonts of crt / page / win98 / posterize
    // frame.aspect 1.333 = framed photos in a 4:3 window (archive look); frame.labelFont / labelSize / labelColor / labelBg / labelShadow / labelAlign style its label
    "era":   {"font": "Marcellus:400", "size": 30, "color": "rgba(255,255,255,0.88)", "dash": "#e32b2b", "dashW": 34, "spacing": 2.2, "right": 0.045, "y": 0.072},
    "header": {"font": "Montserrat:800", "size": 32, "subFont": "Montserrat:500", "subSize": 19, "bar": "#e32b2b", "x": 0.078, "y": 0.066},
    "label": {"font": "Montserrat:800", "size": 28, "color": "#111", "bg": "#fff", "accentFont": "Montserrat:900", "accentSize": 58, "accentBg": "#e32b2b",
              "kickerSize": 16, "dot": "#fff", "ring": "#e32b2b", "bar": "#e32b2b", "lowerSize": 36, "lowerSubSize": 19, "lowerX": 0.024, "lowerY": 0.925},
    "statcard": {"font": "Montserrat:800", "size": 120, "bg": "rgba(14,16,24,0.78)", "bar": "#8a63ff", "labelSize": 26},
    "doc":   {"titleFont": "Inter:800", "titleSize": 56, "bodyFont": "Inter:500", "bodySize": 35, "kickerColor": "#d0021b", "bg": "#f5f3ef", "w": 0.64},
    // title variant "kicker" also reads title.kickerFont / kickerSize / kickerColor / kickerSpacing / nameFont / nameSize / nameSpacing / backing
    "motion": {"kb": 0.08, "videoKb": 0.03, "punch": 1.18},
    "highlight": {"color": "#ff2b2b", "width": 10},
    "headline": {"w": 0.62, "size": 66, "font": "Merriweather:700", "sourcePos": "top|bottom", "sourceColor": "#cc0000", "rotate": -1.5, "align": "left"},
    "logo": {"text": "CHANNEL", "img": null, "pos": "br", "opacity": 0.8, "size": 34, "font": "Montserrat:800", "color": "#fff"},
    "progress": {"color": "#ff0000", "h": 8, "pos": "bottom"}
  },
  "pace":  {"avg_shot": 3.1, "hook_avg_shot": 1.7, "hook_len": 30, "body_avg_shot": 3.4, "max_shot": 8, "image_ratio": 0.3,
            "card_share": 0.15, "static_stills": false},
  "transitions": {"cut": 0.85, "fade": 0.1, "flash": 0.05},
  "sfx":   {"transition": "whoosh", "punch": "impact", "text": "pop", "title": "impact", "card": "riser", "lower": "swoosh",
            "highlight": "click", "stat": "click", "subscribe": "click", "headline": "paper", "list": "click", "image": "pop",
            "shake": "impact", "trans_flash": "impact", "level_db": -14, "min_gap": 0.35, "auto": true},
  "music": {"moods": ["Dark", "Mysterious"], "level_db": -12, "solo_db": -5, "clip_extra_duck_db": 6, "bridge_s": 0.7},
  "voice": {"provider": "stealth", "voice": "<name>", "model": "2.0", "temperature": 1.1, "speaking_rate": 1.0, "wpm": 165, "pitch_hz": 112}
}
```
- Fonts: `"Family:weight"` (`"Family:800i"` = italic) with any **Google font** name (Remotion loads it; a name it doesn't know -> warning + Montserrat).
  Common YouTube fonts and their Google stand-ins: The Bold Font / Impact -> `Anton:400` or `Oswald:700`; Komika Axis ->
  `Bangers:400`; Bebas -> `Bebas Neue:400`; Montserrat Black -> `Montserrat:900`; Proxima Nova -> `Montserrat:700`;
  Helvetica / Arial bold -> `Inter:800`; Futura -> `Jost:700`; Gotham -> `Montserrat:700`; Avenir -> `Nunito Sans:800`;
  typewriter -> `Special Elite:400` / `Courier Prime:700`; serif doc titles -> `Playfair Display:700` / `Cinzel:700`;
  handwritten -> `Permanent Marker:400`; rounded bubbly -> `Lilita One:400` / `Titan One:400`.
- Sizes are px on a 1080-px short side; `y` / positions are fractions of the frame (0 top, 1 bottom).
- `sfx` values are categories in `library/sfx` (whoosh, swoosh, pop, click, glitch, riser, impact, ding, typing, paper,
  cash, thud, explosion, punch) or a file path. Leave a key out = no sound for that action. `level_db` = sound effects vs
  the voice (-10 loud, -18 subtle). The channel has no sound effects -> `"auto": false`.
- `music.level_db` = music loudness vs the voice while someone talks (-8 loud bed, -12 normal, -18 faint);
  `solo_db` = when nobody talks. Check the build report: "music under voice" minus "voice" should be close to level_db.

## plan.json (one per video)

```json
{
  "title": "Video title", "style": "research/style.json", "theme": {},
  "target_min": 8, "lead_in": 0.0, "tail": 1.5, "fade_out": 20, "no_music": false,
  "timeline": [
    {"vo": "vo/part1.mp3", "id": "p1"},
    {"pause": 0.5},
    {"clip": "sources/yt/s1.mp4", "a": 61.2, "b": 68.9, "id": "c1", "gain_db": 0, "captions": false,
     "words": "sources/yt/s1.words.json", "show": {"layout": "framed", "label": "CNN, 2019"}},
    {"vo": "vo/part2.mp3", "id": "p2", "a": 0, "b": 95.3}
  ],
  "shots": [ ... ], "overlays": [ ... ], "music": [ ... ],
  "captions": {"skip": [["phrase A", "phrase B"]]},
  "sfx": {"extra": [{"at": "the explosion", "cat": "explosion", "gain_db": 2}]}
}
```

### timeline = the sound backbone, played end to end
- `vo`: a voice take (needs `vo/<take>.words.json` from tools/sv words; `vo/<take>.txt` = the voiced text, used to spell
  captions). `a` / `b` cut a take - only in a pause (the build refuses cuts inside a word).
- `clip`: a source clip WITH its own sound (soundbite, interview, reaction) from source time `a` to `b`. `show` makes its
  picture automatically (same in-point); `captions: true` + `words` captions it too.
- `pause`: silence (seconds) - picture continues.

### shots = what is on screen; each runs until the next shot's `at`
```json
{"at": "the phrase", "layout": "full", "src": "sources/yt/b1.mp4", "in": 12.5, "speed": 1.0, "crop": "1280:720:0:0",
 "move": "push", "kb": 0.08, "fit": "cover", "ox": 0.5, "oy": 0.4,
 "punch": [{"at": "word", "scale": 1.2, "x": 0.5, "y": 0.4, "ease": 3}], "shake": [{"at": "boom", "amp": 16, "dur": 10}],
 "trans": "cut", "trans_d": 8, "look": {"bw": true, "filter": "sepia(0.4)"}, "audio": false, "gain_db": -8,
 "short_ok": false, "long_ok": false, "reuse_ok": false}
```
- `layout`: `full` (cover), `fit` (whole picture over a blurred copy; `"bg": "theme"` = on the channel's background colour,
  e.g. 4:3 archive clips pillarboxed on a brand colour; `"bg": "black"`), `profile` (person intro: photo fills one half,
  `text` name + `sub` on the theme background; `"side": "left|right"` = where the photo goes; `split` 0.5 = photo width), `framed`
  (inside a frame on the theme background; `label`), `split` (`srcs` 2-3 side by side; `ins` per source), `card`
  (full-screen title: `text`, `sub`, `num`, optional `src` as dim background), `quote` (`text`, `by`, optional `src`),
  `cutout` (transparent PNG on the background, `w`), `color` (`color`), `black`.
- Stills get an automatic slow move (push / right / pull / left in turn) unless `move` is set or `pace.static_stills`.
  `move`: none, push, pull, left, right, up, down. `kb` = strength (0.04 subtle - 0.15 strong).
- `punch`: zoom jumps on words (scale 1.1-1.35; ease 0 = hard jump cut-zoom, 3-6 = fast push). `shake`: impact jolts.
- `trans` (into this shot): cut, fade, dip (through black), flash (white), whip, zoom, slide, blur, glitch, leak (light
  leak), pop (framed only). Use them the way the channel does - most channels are 80-95 % hard cuts.
- `audio: true` plays the clip's own sound under the voice (`gain_db`, default -8 dB when the voice talks over it).
- `speed` < 1 slows short b-roll so it lasts; the build warns when a clip runs out (last frame frozen) - fix that.
- Black bars baked into footage (cinema letterbox, pillarbox) are cropped automatically on `full` shots (build report
  says so); `"keep_bars": true` keeps them. A manual `crop` (w:h:x:y in source pixels) replaces the automatic one - keep
  it inside the picture area, below any bar. Long titles on `card` / `profile` wrap onto two lines automatically.

### overlays = graphics on top (`at` + `dur` seconds or `until` anchor)
| type | fields |
|---|---|
| `text` | `text` ("*word*" = accent colour - and `accentFont` / `theme.text.accentFont` if set, e.g. a serif line with one heavy red word; `accentScale` 1.3 = accent words bigger; "\n" = new line; `sync: true` = each word appears when the voice says it - the text must be the spoken words), `pos` (center, top, bottom, upper, lower, left, right, tl, tr, bl, br or [x, y]), `size`, `anim` (pop, stamp, slide, fade, type, words), `color`, `accent`, `font`, `box`, `rotate`, `maxW`, `hold`, `nocap` |
| `title` | `text`, `num`, `sub`, `variant` (center, band, corner, number, underline, kicker) - hides captions while on. `kicker` = documentary name card: `kicker` (small spaced accent line above), big name (`theme.title.nameFont`), accent rule, `sub`, soft dark glow, blurs in/out |
| `lower` | `text`, `sub`, `variant` (bar, tag, underline), `side` (left/right), `y` (leave unset: auto above captions) |
| `stat` | `from`, `to`, `prefix`, `suffix`, `decimals`, `label`, `pos`, `size`, `count` (frames to count up), `unit` + `unitColor` (small accent unit after the number, e.g. "5 *min*"), `color`; `variant` "card" = dark translucent box with a coloured top rule, big number + spaced caps `label` (`theme.statcard`, `bar`) |
| `highlight` | `kind` (circle, box, underline, arrow), `x`, `y`, `w`, `h` (fractions), arrow `sx`, `sy`; `label`, `color` |
| `image` | `src` (PNG/JPG sticker, icon, photo), `pos`, `w`, `anim` (pop, slide, fade), `rotate`, `outline`, `border`, `round` |
| `headline` | `text` (the REAL headline, word for word), `source`, `by` (author), `date`, `pos`, `w`, `size`, `rotate`, "*marked*" = yellow highlighter; look from `theme.headline` - hides captions. `variant` "doc" = agency / article excerpt card: `source` + `date` row, red `kicker`, `text` title, `by`, `body` (REAL quote, word for word; "*marked*" = highlighter sweep at `markAt` s), `w`, `push`; look from `theme.doc` |
| `list` | `items` [{`t`, `at`}], `numbered`, `dim`, `highlightLast` - hides captions |
| `subscribe` | animated subscribe button + cursor click, `pos` |
| `corners` | viewfinder corner marks (documentary "camera" frame) for a stretch - use `until`; look from `theme.corners` |
| `tags` | stacked fact tags lower-left: `items` [{`t`, `sub`, `kind` light/accent, `at`}] - each wipes in at its own `at`, the stack grows upwards; `x`, `y` (bottom of the stack), `side` right; look from `theme.tags` (light = white box + accent underline + pointer; accent = coloured box, white text) |
| `place` | location marker: radar ring + pin + spaced caps `text` + small pill `sub` ("INDIAN OCEAN" / "7 miles up"); `x`, `y`, `radar` false; look from `theme.place` |
| `pill` | a key line typed out in a white pill with a dot and a blinking "_" (`text`); `x`, `y`; look from `theme.pill` |
| `glow` | animated weather fill / cold-air pool: soft coloured blob that grows in and breathes - `x`, `y` (centre), `rx`, `ry` (radii, fractions of W / H), `color`, `opacity`, `grow` (s), `blur`; put glow / path overlays BEFORE labels in the list (drawn underneath) |
| `path` | a line drawn on: region outline (`"ref": {"file": "sources/img/map_points.json", "map": "<map>", "path": "<Province>"}` from `tools/sv maps --outline`), route or arrow - `points` [[x, y]...], `closed`, `width`, `color`, `draw` (s), `fill` + `fillOpacity` (fades in after the line), `arrow` |
| `vhs` | VHS tape layer on top of anything (noise, rolling tracking band, jitter, scanlines) - `k` strength; use over warning cards / title cards, the theme `look.vhs` already treats footage |
| `tear` | digital tear burst (section starts, `len` frames) |
| `crt` | full-screen CRT monitor with a page that types as it is read (`sync: true` = words appear as spoken; else `typeAt` + `cps`): `date`, `title`, `text`, `src` (picture on the page) + `imgH`, `footer`, `bg` [inner, mid, outer], `size`, `tilt` |
| `page` | extreme close-up of page text, sharp centre + blurred edges, drifting: `lines`, `font` mono / serif / spec, `color`, `paper`, `angle` left / right / flat, `mark` (phrase) + `markAt` (s) = highlighter, `size`, `x`, `y` |
| `win98` | Win98 desktop (tape-graded, 2 cascaded windows behind - `stack`) with a Paint window showing `src` + VCR name tag (`tag`, `sub`, `tagAt` s, `tagSize`, `subSize`, `tagY`): `file`, `w`, `h`, `top`, `cover` (photo fills the canvas, `imgY`), `grade` (CSS filter), `grey` |
| `posterize` | posterized face (threshold + red / blue offsets, flicker) on black + VCR quote (`text`, `sync: true`): `src` (figure on a DARK background - flood-fill white backgrounds to black first), `side`, `tint` red / blue, `size` |
| `era` | date / era tag top-right: red dash + serif caps `text` ("JANUARY 1998") for a stretch in the past - use `until`; look from `theme.era` |
| `header` | map / chart header top-left: red bar + bold caps `text` + grey `sub`; `x`, `y`, `bg` (dark backing); look from `theme.header` |
| `label` | `kind` light (white box, caps `text` + `sub`, `marker` dot / ring / none at `x`, `y`, box on `side` left / right), accent (coloured value box `text` + small white `kicker` box above, `color`, `size`), lower (lower-left place / date label, red left bar, `text` + `sub`); look from `theme.label` |

### music = cues (one per mood / section)
`{"at": 0, "until": "end", "file": "music/Track.mp3", "start": 0, "level_db": -12, "solo_db": -5, "fade_in": 0.8,
"fade_out": 1.5, "loop": true, "duck": true}` - files come from `tools/sv music get`. Cues may touch; give them
1-2 s fades so changes feel intentional. A track's quiet intro is levelled with the part actually used.

### anchors (`at`, `until`, punch / shake `at`, list item `at`)
- a number = seconds on the output timeline; `"start"`, `"end"`.
- `"a spoken phrase"` = just before its first word (first occurrence anywhere in the voice / captioned clips). Spell it as
  in `vo/*.words.json` (numbers are digits there: "1,500" or "1500" both match).
- `{"p": "phrase", "n": 2}` 2nd occurrence; `"end": true` = end of the phrase's last word; `"off": 0.3` seconds later;
  `"after": <anchor>` first occurrence after that point.
- `{"clip": "c1", "t": 64.0}` = the moment source time 64.0 s of timeline clip `c1` plays; `{"seg": "p2"}` = start of
  timeline item `p2` (`"end": true` = its end).

### build + checks
`tools/sv build` -> prints `edit/build_report.md`. ERRORs stop the build. Every
WARN is a real question: frozen clip, a picture held too long for this channel, repeated footage, text on the caption
line, pace off the channel's numbers, low-res stills, missing music. `--force` re-cuts all media (after changing a source).
Media are cached by their parameters, so rebuilding after small plan changes takes seconds.
