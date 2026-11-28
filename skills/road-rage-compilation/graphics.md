# Graphics and sound events

Every graphic is an HTML scene (`scenes/<name>.html`) placed with `studio_edit` at a time inside its clip; positions
below are pixels on the 1920x1080 frame of the clip itself (under a zoom, map them through the zoom). Look at each on
a frame (`studio_look`) before moving on.

## Hook and word captions
- One word on screen at a time, on the frame it is spoken, held until the next word, hard cut out. Komika Axis
  (fallback: Bangers), flat fills: red #e30000, gold #edc50c, white; thick dark red-brown outline + a 3-layer glow in
  the word's own colour; slight brightness flicker.
- Size: a single word 97 px (88 px for caps-heavy words), centred at y 934 in the hook. A stack = white 92 px word over a
  109 px colour word, same centre.
- Animations: "type" = letters appear left to right across the spoken word; "pop" = squash-and-stretch pop. The
  reference's order: HERE'S red pop, TIMES gold type, ROAD/RAGE white/red type, BACKFIRED red pop, INSTANTLY gold type.
- A word shorter than ~0.15 s (3 frames alone is a flicker) rides on the white top line with the next word.
- Body captions: the same, at 0.85 size, centred y 745-830 (above any caption band in the footage). Never a box behind.
- Word times come from the voice's word timings (`studio_find_words`).

## Incident entry and location tag
- Entry: blur + dip to black, the new clip settles with a small zoom-out; a whoosh. First event of every incident.
- Location tag: typed pin top-left ("ESSEX, ENGLAND"), with a typing sound starting 0.12 s after it.

## Pointers (one style and its own words per beat; never the same label twice in a video)
| Kind | Look |
|---|---|
| triangle | quoted Komika label ('"THE RAGER"') over a solid red ▼ that spins like a coin; slides in from the left or pops; sits just above the target |
| curved arrow | glossy red curved arrow that swings into place, tip on the target ("HE'S REVERSING") |
| spotlight | soft feathered bright circle that follows the target, the rest dimmed ('"WATCH THIS TRUCK"') |
| hand-drawn | red arrow drawn from tail to tip + a red word (static targets: "HANDS UP") |
| straight arrow | tilts upright, then the word blurs in ("THERE HE GOES") |
Words: white by default, red for the punch word, gold for the channel's yellow. Labels in quotes read as the narrator's
nickname. Moving targets: keys every ~0.5-1 s. Show the pointer just before the action.

## Payoff and info graphics
| Kind | Look |
|---|---|
| stamp | grunge word slams in from 2.6x, lands on frame 5 with a frame shake, a sub line under it ("ARRESTED" / "2 COUNTS AGGRAVATED ASSAULT"); x 560 left or 1380 right, y 220, rotated about -7° |
| badge | BODYCAM AUDIO / 911 CALL with a live waveform from the clip's audio; PURSUIT = a blinking light; left side |
| emoji | a pop (🤣) near the top corner, with a pop and a laugh sound; off faces |
| flash | white flash, a few frames (inside-clip cut, jump cut, camera flash) |
| shake | frame shake on impacts (amplitude 10-14 px) |
| lights | red/blue edge glow ONLY while the real police lights are on in the footage |
| "NO ONE WAS HURT" | bottom-right, only where footage and description support it |
| credit | bottom-left: platform icon + handle, no box |

Replay: put a slowed cut (rate 0.4-0.5) right after the action, starting with a white flash, a whoosh and a red
"REPLAY" word at the top.

## Sound
- Every visual action gets its sound, frame-exact: align the sound's loudest point to the moment (hits, pops, stamps), or
  its start (whooshes, risers, typing).
- Each sound file at most twice in the whole video, never twice in a row. Keep them under the voice.
- Real bodycam speech clips are levelled to about -18 LUFS; the voice to about -16; the final mix about -17 LUFS, true
  peak below -1.

## Music moods
- `comedic` (bright, sneaky), `tense` (dark hip-hop / action), `bodycam` (quiet beds under real dialogue), `silent` (a
  release with its own music: no bed).
- Consecutive incidents with one mood share a bed; move to the next track of that mood at an incident boundary before a
  track runs out; never replay a section of a track.
- `studio_music` lays the bed and ducks it under the voice (to ~35 %); lower it to about half under real bodycam speech
  by hand.
- Kevin MacLeod tracks used in the approved video: "MTA", "Sneaky Snitch", "Griphop", "Spy Glass", "Hitman", "Hep Cats",
  "Movement Proposition", "Investigations", "Volatile Reaction", "Run Amok", "Cut and Run" (credit each one used).
