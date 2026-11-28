# Live Blooper Compilation: details

## 1. Clip hunting and vetting
- Search several angles per idea: "dog steals reporter microphone live", plus "live TV", "on air", "news blooper", the
  station or the person's name once known.
- A pick needs: the gag clearly on screen, 720p or better (classic 4:3 TV at 480p is fine pillarboxed), the person's words
  audible, no burned-in captions you can't crop, no foreign watermark over the action. Reject 360p and below (a rooster
  and an ostrich clip failed on this), burned captions across the middle, and weak or slow builds.
- Variety: kids, animals, graphics glitches, falls, pranks, anchors who can't stop laughing, weather chaos. For a streamer
  topic the same rules hold, with the stream as the broadcast (keep the streamer's own overlay, crop other channels').
- Confirm every name, place and station in the narration from the upload's title, description and transcript. Unsure:
  leave it out ("This weatherman..." instead of a wrong name).

## 2. Downloads
`download_video` (1080p if offered) into the project's `sources/` folder; check each file's length and resolution
(`studio_analyze_media`) before cutting.

## 3. Cuts
- Modes: **full** (fills the frame), **crop** (scale the box past the frame to drop a logo or caption box; same factor
  both ways), **pillar** (4:3, 9:16 or square sources centred over a blurred copy: `studio_format` fill blur for that
  clip). Find logo and caption boxes on a frame, crop just enough.
- Bleep ranges in source seconds per cut.
- Block parts: the clip's setup (under the narrator) + its payoff; extra parts are jump cuts (white flash + click).
- Cold open: one 1.4 s flash cut per peak moment, the peak frame inside it.
- Every clip at about the same loudness (set volumes from `studio_analyze_media`; target about -18 LUFS).

Worked example of cuts (approved build): a BBC professor 0.0-8.75 and 14.6-24.7; a Moscow dog 2.0-12.6 and 20.9-26.3
(cropped outlet bug); a weather graphics glitch in three parts; a classic 4:3 grape-stomping clip pillarboxed with a
small crop; flash cuts of 1.4 s at each peak.

## 4. Narrator script
- Line 0 (title hook, ~7-8 s): "Live TV has no second takes. So when kids, dogs and even baby elephants crash the
  broadcast... the news turns into pure comedy." List 3-4 of the video's real subjects; end on a punch word (boom + red).
- Block lines: place + who + the setup, ending before the gag, deadpan and cheeky. "..." is a beat. The last block opens
  "And finally, ...". Never describe what the viewer is about to see happen; never explain the joke afterwards.
- Last line (end card): "If you laughed even once, you'll love the video on your screen right now."
- Lines run a little fast (1.05-1.1x) so they land before the gag. Numbers as words where the voice misreads them.
- One take for the whole script; never overwrite a take.

The approved script:
> Live TV has no second takes. So when kids, dogs and even baby elephants crash the broadcast... the news turns into pure
> comedy. (1.06x)
>
> Live on BBC News, this professor had one job... stay serious.
>
> In Moscow, this reporter was mid-sentence when a golden retriever decided the microphone was his now.
>
> This Minneapolis meteorologist was having a normal Tuesday night... until the graphics started making copies of her.
>
> In D.C., this reporter was wrapping up a calm live shot... until one kid made sure everyone was awake.
>
> This Tampa weatherman's co-anchor? A golden retriever named Brody. (1.08x)
>
> In Kenya, this reporter was delivering a serious message about wildlife... but the baby elephants had other plans.
>
> And finally, a live grape-stomping contest at a Georgia winery. What could possibly go wrong? (1.08x)
>
> If you laughed even once, you'll love the video on your screen right now. (1.05x)
(1.1x unless marked.)

## 5. Graphics (HTML scenes placed with `studio_edit`; positions in 1920x1080 frame pixels)
- **Hook words**: every spoken word of line 0 pops on in Komika Axis (fallback Bangers); listed key words drawn red or
  yellow and bigger (the approved hook: TV red, NO yellow, TAKES red, KIDS yellow, DOGS yellow, BABY yellow, ELEPHANTS
  red, CRASH red, NEWS yellow, PURE yellow, COMEDY red), others white; a boom on the punch word. Flash cuts zoom out from
  a point aimed at the action.
- **Triangle label**: quoted Komika nickname over a red ▼ that spins like a coin, its tip just above the target's head
  (about 6-8 px above the box top); enters with a pop, or slides from the left or right; size ~58-60 px. Follows a moving
  target with keys.
- **Curved arrow**: tip on the point; body and words up-left of the tip (or up-right, flipped).
- **Stamp**: centre point, rotated ~-7°, ~2.2 s, frame shake ~14 px ("STOLEN!" with a small "LIVE ON AIR" under it).
- **Emoji**: ~170 px, ~2 s, in a top corner, off faces, near the end of a block.
- **Shake** (~0.4 s, ~18 px), **punch-in** (to ~1.28x on the action point, hold ~4 s), **zoom** keys.
- Labels: 1-3 words that add a joke ("THE REAL BOSS", "PLAYER 2", "THE THIEF", "THE CO-ANCHOR"), last word red. Stamps for
  the outcome (STOLEN!, ERROR!, OUCH!). Pointer just BEFORE the gag, stamp ON the hit.
- **Dialogue subs**: Montserrat 800, #ffe11a, dark outline, no box; clip speech only, from verified words.
- **End card**: "WATCH THIS NEXT!" over a blurred, muted clip from the video, two end-screen slots and a subscribe ring;
  ~5.5 s; a deep whoosh in; the funky intro music under it.
- Find coordinates on a frame of the cut (`studio_look` at that moment); a 160x90 grid mentally maps the frame into
  12x12 cells.

## 6. Placing graphics
- Anything that moves gets keys every ~0.5 s; the label's time must lie inside the stretch you keyed.
- Check every graphic's point on its frame: tip on target, nothing on a face.

## 7. Sound and music
- Each sound's loudest point on its moment, peaks levelled: transitions about -16 dBFS, jump-cut clicks -20, pointers
  -15/-17, stamps -11/-13, hits -10, ambience -24.
- A file at most twice in any 180 s; never back to back.
- Music (Kevin MacLeod, CC BY 4.0; credit every track): "Funk Game Loop" (intro + end card), "Sneaky Snitch" (body bed),
  "Hep Cats", "Run Amok", "Local Forecast - Elevator" (news / weather feel), "Investigations". For 10 min rotate the bed.
- Bed only under the narrator lines, level ~0.16, the clip ducked to ~0.12 under the voice until ~0.27 s after the line
  ends.
- Targets: peak at or under -1 dBFS, the voice's median at least 15 dB over the music and over the ducked clip. The
  approved build: peak -1.9, voice 19.0 dB over music, 20.2 dB over clip.

## 8. Description
`description.txt` in the project: the hook sentence, "Clips:" with station / uploader per clip, then one block per music
track: `"Sneaky Snitch" Kevin MacLeod (incompetech.com) / Licensed under Creative Commons: By Attribution 4.0 License /
http://creativecommons.org/licenses/by/4.0/`. Tags from the title's search phrases.

## 9. Traps
- Station bugs bottom-left (FOX 9, FOX 13) collide with the credit: no credit graphic for that block.
- Fast talkers split subtitle lines badly: rewrite the line by hand; trim stray words ("I mean,") by narrowing the range.
- A narrator line that runs into the gag: speed it up (up to 1.12x) or shorten it.
- A glitch that duplicates the station bug can be in the SOURCE (a weather clone glitch did): not our error; mention it
  if asked.
