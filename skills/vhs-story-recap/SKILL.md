---
name: vhs-story-recap
description: Make "The ENTIRE Story of X in N Minutes" recaps (films, franchises, killers, real cases) in a VHS horror-recap style - a soft, warm, halftone-and-vignette look, a 9-second narrated hook with red word-by-word captions, a "COMING UP..." tag, a row of cards with the later ones pixelated, a poster + red line + title card for every section, red name and quote labels, animated evidence boards (newspaper clippings with live highlighter, polaroids, sticky notes, stamps, red string) and a "who's next?" ending. Use it for such recaps, when someone asks for "evidence board / newspaper animation" graphics, or to put this look on another format such as a bodycam compilation.
---

# VHS story recap

Learned from Right Turn's "The ENTIRE Story of Jeepers Creepers in 47 Minutes" (youtube.com/watch?v=X-ubmlPlTgc):
783 cuts measured, text read on every second, every animation sheeted at 24 fps, audio checked. The channel switched
from F1 compilations to these horror recaps and it worked (Jason 1.87M views, Michael Myers 398K, Chucky 121K).

Docs (read with studio_skill, doc): `style.md` (every measurement: look, fonts, sizes, timings, pacing, sound,
ending), `scenes.md` (how to build each graphic as an HTML scene: overlay, hook words, COMING UP, card row, title
card, labels, sticker), `boards.md` (the evidence board: items, camera, composition rules), `script.md` (how to
write the narration, the retention moves, packaging). The reference's own words: `get_video_transcript` of the
reference video (study the moves; never copy lines).

## The look in one table (details: style.md)
| Piece | Rule |
|---|---|
| Footage | Full screen, hard cuts, slightly soft, warmer and more saturated; halftone dots + vignette on top |
| Hook | 6–10 s narrated: "Today you'll discover how… ends up… and somehow… There are N …". Flash cuts (~2 s) of the strongest shots from the WHOLE video, each matching its words. Red Comic Sans 1–2 word captions centred. "COMING UP..." top-left over the scariest shot. A card row on "There are N" (first card clear, the rest pixelated) |
| Sections | Title card ~0.5 s into the section's first shot: poster card bottom-left, red line, red Titan One title, white year / place |
| People | Red name label the first time each one is named on screen; 1–2 red quote labels per section on key lines |
| Pacing | Median shot ~2 s; the picture shows exactly what the sentence says; source dialogue bites of 2–5 s every ~2–3 min |
| Boards | Everything footage can't show (backstory, records, money, production, outcome) on an evidence board, items landing on the words that name them; zoom through a polaroid into the next section |
| Teases | Each section ends on a tease + a 3–6 s COMING UP flash-forward that pays off later |
| Censor | Gore and IDs covered; a round sticker over minors' (and bystanders') faces |
| Sound | Narration on top; source sound as a low bed under it; full sound for dialogue bites; a quiet dark ambient bed; soft paper / pop / thud on board items |
| Captions | None after the hook (no running subtitles) |
| Ending | Closing board (summary stamp, the loose end, "who's next?" polaroid) → ~10 s montage of the next video + "Click the video appearing on your screen… See you there." |

## Talking to the user
Plain and short. Ask once, at the start, only for what you can't get: the films or footage (files or a folder). Say
the total time up front and one line per stage.

## Recap run (films, franchises, cases)
`studio_new` 16:9, name = the title ("The ENTIRE Story of X in N Minutes").
1. **Footage**: the films come from the user (ask once for the files or a folder) and go in with `studio_add_media`.
   Without files, use official clips / trailers the user can give or point to, and say coverage is thin. Measure each
   film's scene cuts with `studio_analyze_media` and look with `studio_inspect_media` so every narration sentence can
   be matched to the right moment. Save what you saw with `studio_note_media`.
2. **Research** (web): the plot per film (Wikipedia / fan wiki, cross-checked against the film), budget and box office
   (The Numbers / Box Office Mojo), production facts and controversies (trade press), release, reception. Keep it in
   the plan (`studio_plan`) with sources: the boards may only state these facts.
3. **Script** (script.md): hook, one section per film, a 25–75 s board bridge between films, the ending CTA into the
   next video. ~165–190 words a minute. Mark every planned dialogue bite with its source time.
4. **Voice**: `studio_voice`, Stealth voice **Clive** unless the user picks another. Then `studio_beats`.
5. **Plan the picture** (scenes.md, boards.md): a shot every ~2 s anchored to its words (`w:<index>`), dialogue bites
   as source clips at full sound, boards for what footage can't show, overlays (hook words, card row, a title per
   film, names, quotes, COMING UP, stickers). Posters: the user's files or the official poster they give. Give every
   board a hand-written camera path (whole board → push into the words being highlighted → each new item).
6. **Build** with `studio_edit`, one section per batch. The look on every footage clip: `style.filter:
   "blur(0.55px) contrast(1.05) saturate(1.12)"` (don't also give it a grade: they share one filter) plus the VHS
   overlay scene on top of all footage (not on boards).
7. **Check** (below), render with `studio_render`, check the export, deliver with a description (script.md,
   "Packaging") and the chapters list (`{op:"chapters"}` per film).

## The look on other formats
Other formats take this look only when the user asks. For a bodycam compilation the mapping is:
| Recap | Compilation |
|---|---|
| Hook over franchise-wide flash cuts | Narrated hook (30–38 words, 8–12 s) over 4–6 flash cuts of the strongest moments of DIFFERENT incidents; red words replace the white captions for that block |
| "There are four movies" + poster row | "There are ten arrests." + one card per incident (a strong still), the first clear, the rest pixelated |
| COMING UP over the scariest shot | On the first montage excerpt and on every flash-forward |
| Film title card | At the start of each incident's first clip: still card + "THE COLD FRIES STOP" + "(KENNESAW, GA • 2023)" |
| Red name on each character | Role labels ("THE DRIVER", "THE MANAGER", "OFFICER") unless an official release or court record names them. Never name minors or bystanders |
| Red quote on key lines | 1–2 key lines per incident, profanity starred |
| Lore / backstory boards; real-world bridges | Boards for the call that brought police, prior record, charges, court outcome, sentence, lawsuit, policy change, what happened next. Never in place of a playing clip |
| End-of-film tease + COMING UP | One tease sentence + a 3–5 s excerpt of the NEXT incident's peak (its own sound) |
| Closing board + "who's next?" | Outcome stamps per incident (CHARGED / SENTENCED / CHARGES DROPPED), the "who's next?" polaroid, the CTA over a ~10 s montage of a related video |
| Gore mosaic, child-face sticker | Cover injuries, IDs, plates, phone numbers; stickers for minors' and bystanders' faces |
The compilation's own rules win where they differ (its captions on clip dialogue and narration, its agency credit,
its structure); see the bodycam-compilation skill.

## QA (on top of the usual checks)
- Hook: every phrase has its own shot; red words in sync; the COMING UP shot and every card are paid off later.
- A title card on every section; the red line matches the title width; the poster / still is the right one.
- Labels beside faces, never on them; nothing over a credit, captions or a burned-in timestamp (keep labels at y ≤ 0.82).
- Boards: read each one at full size (`studio_look` at every item landing): facts match the research, highlights land
  on the spoken words, mastheads are invented, real people's names spelled right, nothing important off-frame, the
  zoom-through lands on the next section's first frame.
- Covered: every gore close-up, minor, ID, plate or phone number.
- Ending: the loose end is real; the CTA names a video that exists (ask the user which one if unsure).

## Not in the app yet
- **RGB split** (red 4 px left, blue 4 px right): footage can't have its colour channels shifted; the softness,
  contrast and saturation are copied, the split is left out (say so in the note).
- **Pixel mosaic over moving footage** (gore, IDs): cover with a sticker or a solid tag, blur the box if a scene's
  `backdrop-filter: blur()` shows on a `studio_look` frame, or use another shot.
- **Frames as image files** (stills for posters, polaroids and cards): use the user's posters and stills, or the
  frames `studio_look` saves (in the project's `.studio/snapshots/`).
- **Playing footage inside a board polaroid**: use a still in the polaroid; the zoom-through ends on that still and
  cuts to the same moment of the footage.
- **Sound-effect library** (paper swoosh, pop, plop, thud) and a licensed dark ambient bed: use files the user has the
  rights to; without them, boards are silent (quiet is better than wrong).
- **Subtitles from the film files**: match sentences to moments by looking (`studio_inspect_media`) and by the
  transcript of trailers or clips.
