# Look: what each layout is for

Base look learned from SpideyParker's "Avengers Cast Trying Not To Spoil Doomsday", upgraded on the Iron Man preview.
Effects only where they mark a story beat. Each layout below is an HTML scene (1920×1080, GSAP timeline) or a clip
setting; write them once per project and place them with `studio_edit`. Fonts (Google Fonts): Lilita One (logo),
Poppins 700 (name pills), Oswald 600 (movie tags, prop text), Titan One (rainbow name pop), Montserrat 800 (date line,
numbers, kinetic words).

## Layouts
| Layout | Use it for | Spec |
|---|---|---|
| `full` | soundbites and interview B-roll | cover-fit, soft vignette; slow push 1 -> 1.07 toward the face; a 4-frame punch-in on an emphasis word (scale 1.25-1.5 at the face) |
| `letterbox` | movie / trailer shots under narration | a 1920×800 band on black, slow 1 -> 1.04 drift; crop baked-in bars first |
| `framedDark` | a movie shot with a "TITLE (YEAR)" tag, or a soundbite switched into a frame mid-clip | the clip in a rounded frame (radius 30, 5 px `#f2f2f2` border) on a dark grunge background (radial `#3a3a3a` -> `#232323` -> `#121212`), scales in; tag Oswald 600 31 px white; optional note "[Can't play full clip due to copyright]" (Arial 700 40 px white, text shadow) only on clips that are narrated over |
| `framedLight` | **section cards**: who / which press tour | the clip in a frame with a 7 px yellow `#f3c41a` border (radius 34) on light grey (radial `#ffffff` -> `#ececec` -> `#b9b9b9` -> `#8f8f8f`), spring entry; a dark name pill bottom-right (gradient `#5a5a5a` -> `#2b2b2b`, radius 12, 2 px 22 % white border, Poppins 700 46 px white, shadow); can continue as the same frame into the soundbite |
| `grid` | the hook's "not the only one" moment | 3×3 of nine faces, holds on the centre cell (the main person) then zooms out |
| `black` | story beats ("It wasn't a wedding.") | pure black; the corner overlay and logo hide on it |
| opener | hero shot up from dark + blur, the date typed on the spoken words | slow push; the date at left 110 / top 330, Montserrat 800 128 px, white-grey metal fill (`linear-gradient(180deg, #ffffff 15%, #c9c9c9 60%, #8e8e8e 100%)` clipped to the text), two lines, letters in on their words; drops out with a motion blur before the cut |
| number pop | numbers / years spoken in the hook ("11" / "Years") | word by word, Montserrat 800, on clean empty space at 250-300 px (11 / YEARS beside the helmet), never small over the subject |
| name pop | teasing a person who pays off later | rainbow Titan One 118 px name, top centre, slight -3° tilt, colours cycling `#ff3d3d #ffd21f #35d64a #1f9bff #b14dff #ff5fcf #ff8a1f`, 5 px `#1b1030` stroke, a hard drop shadow; NO sound |
| logo | every shot except the cold open and black beats | two-line white logo top-left (left 30, top 26), rotated -14°, Lilita One 46 px, 3 px `#111` stroke; the channel's name (placeholder until the user gives it) |
| prop | a speaker mentions an object worth seeing (a script iPad "called Code Red") | a device springs up on the empty side with a script page, the screen floods red (`#ff2a2a` -> `#c4000f` -> `#6d0008`) + a CODE / RED stamp (Oswald 600), a pulsing glow, then drops away before the show cuts to a wide where it would cover someone; sounds: soft tap on landing, 2 quiet alarm pulses + a low hit on the red, all under the voice |
| corner overlay | the whole video | below |

Rules: transitions ≥ ~1.5 s apart, never on a cut inside a continuous soundbite, never the cyan glitch. Don't reuse
the same shot in-point twice (the hook may preview later footage, but pick a different moment). Pick shot content by
looking at the SOURCE (`studio_inspect_media`), never guess what's on screen. Keep broadcaster logos as they are (the
reference does); don't add text beyond the elements above.

## Transitions
- **Camera flash** (section cards, press / interview moments, reveal cards): 300 ms around the cut. 70 ms ignition
  (clip A's exposure shoots up: brightness / contrast up, saturation down), 80 ms flash with pure `#FFFFFF` exactly on
  the cut, 150 ms recovery (clip B comes back from overexposure). A white veil that stays weak until the peak, brighter
  in the middle, so it reads as a blown-out photo, not a white fade. No zoom, rotation, blur or freeze. Sound: a real
  DSLR shutter click + a short flash pop, the click on the peak frame. Rotate 3 shutter takes.
- **Film burn** (into movie footage, into a soundbite after a riser, the final shot): an orange leader burn that fully
  covers the frame at its peak, screen-blended, with the peak on the cut so the switch hides inside it, plus a warm
  exposure lift underneath. Sound: a reversed impact swelling in + a film flick on the cut + a soft tail, hit about
  200 ms in, NO whoosh. Without real burn clips, write a scene: 2-3 large blurred radial blobs (`#ff7a00`, `#ffb347`,
  `#ff3d00`) that grow from one edge across the frame over ~0.5 s with `mix-blend-mode: screen`, peak at full cover on
  the cut, then clear; check it frame by frame.
- **Soft** (a focus-in: blur 12 px -> 0) and **dolly** (slow push in from 1.05) entries.
- After the intro only soft / dolly / flash / burn, never twice in a row, only where the source or time changes, none
  inside the same cast / interview (the frame slide is enough). Iron Man went from 14 transitions to 9.

## Corner overlay (whole video, subtle)
9 sparkles, 5 thin circles, 4 soft dots, 8 tiny stars that twinkle now and then; white / cream / light grey; drifting
slowly upward with a sway; low opacity; a radial mask keeps the centre (faces) clear; film grain at 0.05. Hidden on
black frames. Keep the footage visible, no text or logos in it.

## Halftone intro look (the intro's own-sound clips only)
A live halftone screen, not a picture: the footage drawn a second time as the dot source (grey, slightly blurred,
multiplied with a 7 px dot grid, then contrast ×12), so shadows give big dots and highlights small ones while the
grid stays locked to the frame; multiplied over the untouched footage at 0.45, contrast ×1.08, saturation ×0.85,
subtle moving grain. Titles and the logo sit ABOVE it. ONLY on the intro's clips that play their own sound (the cold
open), never on shots under narration; fade it out across a transition into the main story (2 frames before to 1
after the cut). No audio inside the duplicated footage. If a scene can't draw the clip twice, use a fixed dot-grid
overlay at low opacity instead and say so.

## High-energy intro (first ~13 s)
Learned from the first 13 s of Nick Kratka's "I Lived With The Tribe That BREATHES Underwater!" (youtu.be/s1vpYv76Dvk,
11 M views). Copy the technique, never the footage, script or graphics. Every effect sits on a word or a beat and
shows something true about the line.

What it does: a new visual every 0.5-1.5 s and a graphic on almost every noun / number, ON the word (a name label +
red curved arrow, a counter card on "hundreds of years", an X-ray highlight + "50% Bigger", a tilted article with a
red highlighter, a depth gauge counting to -201 ft, a glowing-outline freeze with a timer, kinetic name text); the
subject flashes white for 2-4 frames on a new shot; whip / zoom-blur transitions; camera shake; music from frame 0.

Our version (Iron Man, beat = 0.5217 s):
| t (s) | words | picture | sound |
|---|---|---|---|
| 0.00 | "Iron Man" | faceplate eyes light up, zoom slam in, small shake, IRON / MAN metal words slam in on the words; runs on through the trailer's own cut to Tony in the HUD | cinematic boom + low boom, low thud as MAN lands |
| 1.04 (beat 2) | "hit theaters on May 2nd, 2008" | hero walk, date typed, the year COUNTS UP 1979 -> 2008 and lands on beat 5 WITH the trailer's explosion (first fire frame), 0.5× slow motion + shake from that frame | reverse swell peaking on the cut, a counter tick under the counter, explosion + sub drop on the landing |
| 3.13 (beat 6) | "and Marvel has been keeping secrets ever since" | the studio logo held 2.5 s (say it, show it), letterboxed, slow zoom-out, flash entry; KEEPING / SECRETS (red) slammed in on the words | camera flash on the cut, bass hit as SECRETS lands |
| 5.60 | "Even from its own cast." | split screen: three cast stills slam in on "even" / "its" / "cast"; the last panel opens to full screen into his clip | a shutter as each panel lands (+3 frames), a soft punch on the last |
| 7.13 | Holland: "I was told it was a wedding." | his own clip (halftone ON), arrow + "TOM HOLLAND", punch-in on "wedding" | reverse swell peaking on the cut, marker as the arrow draws |
| 8.93 | "...Very somber wedding." | slow push, punch-in on "somber"; the last frame freezes with an outline (white outline + glow on him, the rest dimmed, push 1.12) for 0.4 s | dark riser peaking on the freeze, shutter |
| 12.27 | "It wasn't a wedding." | hard cut to black, words slammed in on the narration, WEDDING in red | cinematic impact (music stops dead), hit as WEDDING lands |
| 14.17 | "and Tom Holland..." | the 3×3 grid starts the hook; music resumes on its boom in musical time | grid boom |
19 sounds in the intro, ~1 per visual idea. Music from a strong phrase downbeat so beat 0 = frame 0, ONE track for
intro + hook, its only stop the black beat.

How to build the pieces (scene + clip settings):
- Beat grid first: pure cuts on beats; text and graphic reveals on the spoken word. If a word is within ~60 ms of a
  beat use the beat, otherwise the word wins.
- Entries: zoom slam, whip (horizontal directional blur), flash (exposure pop), soft (focus-in), dolly. No ghost copies.
- Shake: a decaying jolt on impacts, 9-16 px.
- Speed: slow a source clip (rate 0.5-0.75) from an event frame rather than add a second picture.
- Freeze: a still of the last frame, the person outlined in white with a glow, the rest dimmed, a slow push.
- Arrow: a curved red arrow drawing on to the face, a white label on clean background (not over another figure);
  hide it before a punch-in moves the face.
- Kinetic words: slam in on their words, metal fill or a red key word.
- Split: still panels slam in on words, the centre opens to full screen (use the next clip's first frame as its still
  so the hand-off is seamless).
- Number counter: counts up and lands on a beat.

## Revision rules (they apply to EVERY video)
The first version was called "rushed" and "choppy": three unrelated images inside four seconds, a 0.5 s shot,
whooshes everywhere. Then:
- **Intro stays energetic, but every shot must say something.** Energy comes from graphics on the words, not from
  swapping pictures. A shot is ≥ ~0.7 s in the intro and ≥ ~1.5 s after it unless it is a deliberate list or reveal.
  Let the source's own cuts carry continuity (the eyes -> HUD face shot runs as one shot).
- **After the intro: smooth documentary.** Measured refs: 1.4-1.8 s average shot, faster only for lists and reveals,
  3-8 s holds on interview clips; a slow push-in on almost every shot (vary with zoom-outs).
- **"3 images in 5-7 s without purpose"**: the hidden culprit was cuts INSIDE one source shot (a 1.6 s "man in the
  suit" shot was four 0.2-0.5 s pictures). One continuous shot per narration idea, chosen with
  `studio_analyze_media` on the SOURCE so no camera cut hides in it; slow it down rather than add a second picture;
  move frame <-> full switches ONTO the show's own camera cuts; cast card -> person card -> their clip as one piece
  of footage. Iron Man went from 44 shots to 29.
- **Say it, show it**: "Marvel has been keeping secrets" = the studio logo held for the whole phrase (+ KEEPING /
  SECRETS on the words), not an actor; "The voice of JARVIS" = JARVIS's world in Iron Man (2008) (Tony in the workshop
  among JARVIS's monitors, one slowed shot), not Vision from another film. A related character from another film only
  when the line is about that film.
- Masking (outline freeze): a smooth contour of one person, never ending a box inside the person (use the frame
  edge), broadcaster logos excluded.
