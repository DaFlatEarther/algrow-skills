# Device catalog: what to look for on the frames

Open this on [the long way](channel-reap.md#the-long-way-sweep-and-inventory-of-10-whole-videos) of a pack while you answer `inventory/CATEGORIES.md` and describe devices: it lists what exists and what to
measure on each.

A **device** is a visual element that repeats with a rule. Go through this list on the inventory sheets, then study each
one with a dense strip (`analyze.py frames --fps 12`, or 24 for fast ones) on a sharp clip. Rare is not one-off: label
`one-off` only what is clearly the video's content.

## The category checklist (`inventory/CATEGORIES.md`, checked by run.py)

Every key below gets an `answer:` line: `yes | VIDEO_ID@MM:SS, ... | device ID` or `no | what you looked at`. Camera answers name `preset ID` (style/camera.json), typography `role NAME` (style.json type_roles + theme.css `--font-NAME`), sound `sfx ID` (style/sfx_map.json + its music_bed). The list lives in `scripts/lib/inventory_labels.py`.

| key | what | where it shows in the inventory |
|---|---|---|
| counters | subscriber / view / like / money / date numbers that tick or roll | `tick` groups, categories/counters.jpg |
| charts | bar / line / pie charts that grow, stat cards, rankings, tables | categories/charts.jpg, `anim` groups |
| platform_ui | YouTube page / player / channel / comments, X, Reddit, Discord, TikTok, app and site screens, notifications | categories/platform_ui.jpg |
| comments | comments, messages, reviews as cards (stacked, popping, torn) | `pop` groups, categories/comments.jpg |
| search | a search bar typed into, results appearing, a cursor clicking | `tick` groups, categories/search.jpg |
| documents | articles, PDFs, terms, chat logs scrolled, zoomed or highlighted | `move` tilt/scroll groups, categories/documents.jpg |
| highlights | highlighter sweeps, underlines, progressive word highlight | `anim` groups, categories/highlights.jpg |
| arrows_boxes | arrows, boxes, circles, scribbles drawn or popped over pictures | `pop` / `anim` groups |
| diagrams | nodes and lines, connection maps, family trees, flow charts, timelines | categories/diagrams.jpg |
| maps | flat / 3D maps, pins, routes, zoom to a place | categories/maps.jpg |
| screenshots_3d | floating screenshots / cards / photos in 3D: tilted, rotating, stacked, with shadow | `move` rotate groups, categories/screenshots_3d.jpg |
| comparisons | split screen, side by side, before / after, versus | categories/comparisons.jpg |
| titles | chapter cards, date titles, place / name titles, glitch titles | `fx` rgb split groups, categories/titles.jpg |
| kinetic_text | words with the voice, quotes, lower thirds, labels, name tags | `pop` groups, categories/kinetic_text.jpg |
| people | face-cam, interview / call frames, avatars, profile pictures, cut-outs | categories/people.jpg |
| framing | TV / phone / monitor mock-ups, borders, rounded cards, blurred-copy fill, picture-in-picture | categories/framing.jpg |
| game_footage | game or screen-recording footage and its treatment | categories/game_footage.jpg |
| transitions_paper | torn / ripped paper, page turns, paper textures, stickers | `transition` groups, categories/transitions_paper.jpg |
| transitions_other | whip, zoom-through, slide, push, wipe, shape mask, flash, dip, dissolve, glitch cut | `transition` + `burst` groups |
| screen_fx | CRT / old TV, VHS, glitch, RGB split, static, scanlines, film burn, shake, blur, colour flash | `fx` + `burst` groups, categories/screen_fx.jpg |
| overlays | grain, dust, paper / film texture, light leaks, vignette, edge blur | shot groups, `analyze.py look` |
| segments | intro sting, subscribe / like reminder, sponsor read, end card, outro | categories/segments.jpg, first / last minutes |
| camera | push, pull, pan, tilt / scroll, rotate / 3D orbit, shake, whip, punch-in (on footage AND graphics) | `move` groups -> `preset` labels |
| typography | per role: titles, chapter cards, captions, labels, quotes, numbers, UI text | 720p clips (`channel clip`), `analyze.py text font` |
| sound | SFX kinds (whoosh, pop, click, boom, riser, typing, glitch, paper) and what they land on; the music bed | `sound` groups -> `sfx` labels, `analyze.py sound` |

For each device, write down: **trigger** (what in the script calls it), **count / frequency**, **enter / hold / exit** in frames, **easing** (big jumps early = ease-out, late = ease-in, overshoot = back / elastic), **position** (as % of the frame), **size** (as % of frame height), **colours** (hex sampled from a frame), **font** (closest Google Font, weight, case), **sound** (whoosh, pop, click on entry?), and for its usage entry: **what it needs** (shape and length of the footage, longest text, data) and **when it would not fit**.

## Footage treatment
- **Ken Burns** on stills: zoom direction, % over the shot, linear or eased.
- **Punch-in**: instant zoom of 10-30 % on a cut, usually on an emphasised word.
- **Speed ramps / slow motion**, **freeze frame** (often with a white flash and a label).
- **Framing of mismatched media**: vertical clips on a blurred copy of themselves, letterbox bars, a frame / border / rounded corners, drop shadow, a "card" floating on a background.
- **Paper / screen / TV mock-ups**: footage placed inside a phone, a TV, a newspaper, a polaroid.
- **Cut-outs**: a person or object cut from its background over another layer (2.5D parallax when layers move at different speeds).
- **Grade**: overall look, plus per-section changes (black and white for the past, red for danger).
- **Overlays**: film grain, dust, light leaks, VHS lines, paper texture, vignette.

## Text
- **Captions**: words per card, case, font, size, position, outline / box, active-word colour, how a card enters (pop, fade, none), emoji or keyword highlights.
- **Kinetic titles**: full-screen words timed to the voice, one word at a time, typewriter, slide, scale.
- **Lower thirds / name tags**: who or where, entrance from which side, duration on screen.
- **Labels and callouts**: arrows, circles, boxes and underlines drawn over footage, often animated (stroke draw-on).
- **Numbers**: counters that tick up, big stat cards, dates.
- **Section cards / chapter titles**: their frequency tells the video's structure.
- **Quotes / documents / tweets**: highlighted lines on a document, a real post / headline card, a zoom into the text.

## Graphics
- **Maps**: flat or 3D, route lines that draw, pins, country highlights, zoom from globe to city.
- **Charts**: bar / line that grows, the colours, the axis style.
- **Timelines**, **comparisons** (split screen, before / after), **lists** (items that stack), **icons** (style: flat, outline, 3D).
- **Diagrams / explainers**: drawn shapes, step-by-step builds.
- **Logos / screenshots of websites and apps**: how they are framed and moved.

## Transitions
- Hard cut (the default), **J / L cuts** (sound before / after the picture).
- **Whip pan / swipe** (motion blur in one direction), **zoom transition** (zoom into the frame to the next shot), **match cut**, **flash** (white frames), **dip** (black), **glitch**, **shape / mask wipes**, **light leak dissolve**.
- Count the frames of each: most are 6-12 frames at 30 fps.

## Sound (listen to 30 s with the strip open)
- Whoosh on transitions, pop / click on text entries, riser before a reveal, hit / boom on a cut to black, typing sounds for typewriter text, record scratch / freeze sound.
- The music: one bed or changes per section, ducked under the voice or not, silence for emphasis.

## Structure
- **Hook** (first 5-15 s): the formula (question, shocking claim, flash-forward, cold open) and its pace.
- **Pattern interrupts**: something changes every N seconds (a graphic, a zoom, a sound) to hold attention. Measure N.
- **Recurring segments**: the same intro sting, the same end card, a recurring character or mascot.
