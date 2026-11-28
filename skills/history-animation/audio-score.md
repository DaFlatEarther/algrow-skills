# Audio: score, sound effects, levels

Audio is central. Plan the music right after the reference study (the opening cue, the cue family per chapter);
finalise it after all chapters pass; come back here whenever sound levels need work.

The timeline holds: the voice-over; the music cues on the `music` and `music_b` tracks (alternate them so
crossfading cues don't overlap on one track); the sound effects on an `sfx` track. Scenes never play sound.
Use only files the user has the rights to (their own, or a free licensed library: the table at the end).

## 1. One coherent score
- **Palette.** A small set of tracks that sound like ONE film: a main theme for the subject that returns at key
  moments; 1-2 calm exposition beds; a tension cue; a battle/drums cue; a sombre cue. Same instrumentation
  family, compatible keys where possible. Regional colour (for example a Middle-Eastern or Byzantine-chant cue)
  is fine when it fits the subject.
- **Never a jarring comedy track.** No pizzicato or marimba "comedy" beds, no slide whistles. The humour comes
  from the picture.
- **The opening cue matters most** (the first opening music of the original film was rejected). Choose it on
  purpose: compare 2-3 candidates against the references' first 60 s (tone, tempo, instrumentation; listen-proxy
  with `studio_analyze_media` for loudness), and write the reasoning in `notes.md` under "Decisions".
- **Cue rules** (each cue is an audio clip placed with `studio_edit`: `src`, `start`, `end`, `in` = where in the
  file it starts, `volume`, `fadeIn`, `fadeOut`):
  - One bed under exposition, about 13-15 dB under the voice (the references measured 13.9 dB). The music is
    NEVER ducked: it sits at one level under the voice. (`studio_music` ducks by design; for a single bed you
    may use it with `full` equal to `ducked`, but a multi-cue score is built by hand with `studio_edit`, since
    `studio_music` replaces its bed on every call.)
  - Change cues only at chapter or tonal turns: a 1-1.5 s fade-out, 0.25-0.67 s of space, and the new cue
    starting WITH the voice.
  - Use `in` to skip the file's intro silence or to land a musical hit on a word. Builds go to climaxes.
  - Sombre beats get a sombre cue or near-silence. Nothing upbeat within 20 s before or 10 s after.
  - Repeat a file back to back only if it loops cleanly (otherwise the seam is audible).
- **Cover the tail.** The last cue runs to the film's last frame, and the file must be long enough from its `in`.
  Set `in` so the last chord decays on the final frame. The music once ran out before the end of the film.
- Level as a volume: volume = 10^(dB/20) relative to a file as loud as the voice (-14 dB ≈ 0.20, -17 dB ≈ 0.14,
  -20 dB ≈ 0.10). Check the real gap on the render (step 4), don't trust the arithmetic.

## 2. Sound-effect rules
- Only sounds the picture shows: impacts, doors, cannon, crowd, splash, a pen scratch. Never whooshes on map
  moves or cuts, never comedy stingers.
- Real recordings only.
- Place each sound by its PEAK: the peak lands on the frame where the visual contact happens (find the file's
  peak time with `studio_analyze_media`, start the clip that much earlier). The visual contact itself lands 0 to
  +33 ms after its word starts.
- Levels: peaks -20 to -25 dBFS (RMS over 10 ms). Keep sound effects 10-15 dB under the voice.

## 3. Under the voice
- Sound effects are **5 dB lower while the narrator speaks** (the original ducked them with a 60 ms attack and
  300 ms release from the voice activity). On our timeline: set the clip's volume 5 dB lower (x0.56) when it sits
  under speech, and full where it sits in a pause; a sound that spans both gets split or a short fade.
- Music is not lowered under the voice: its bed level already sits under it.

## 4. Check the mix (per chapter, then the whole film)
- After `studio_render`: `studio_analyze_media` on the render for loudness; check the voice-to-bed gap is about
  13-15 dB in exposition stretches, sound-effect peaks are -20 to -25 dB, and no sound effect is louder than the
  word it sits under.
- No moment around a sound effect more than 3 LU above the speech around it.
- These are measurements, not listening: say so when you report.

## 5. Master
Target: -14 LUFS integrated, true peak at most -1.5 dBTP (re-checked after the AAC encode). The original chain:
a 25 Hz high-pass; tonal trims of at most 3 dB; side -3.5 dB; 1.6:1 glue compression; a true-peak limiter;
loudness iteration. `studio_render` measures and levels the loudness: check it reads about -14 LUFS. If it
doesn't, raise or lower all three layers together and render again.

## A free palette that worked
Mixkit Stock Music Free License: free for commercial use including YouTube, no attribution required. The original
film used these tracks. "Bed gain" is the gain that put the track's typical level about 13.7 dB under
a -16 LUFS narrator (a calm bed); "skip intro" is where its music starts. The user downloads them from Mixkit
(search the title) and gives you the files. Avoid the comedic ones (jarring).

| Mood | Title (artist) | Mixkit id | Length s | Bed gain dB | Skip intro s | Loops cleanly |
|---|---|---|---|---|---|---|
| battle | Discover (Eugenio Mininni) | 587 | 144 | -14.4 | 1.4 | no |
| battle | Epic Games (Ahjay Stelino) | 76 | 99 | -17.3 | 0.1 | no |
| battle | Epical Drums 02 (Grigoriy Nuzhny) | 677 | 123 | -11.9 | 0.8 | no |
| battle | Epical Drums 04 (Grigoriy Nuzhny) | 679 | 121 | -14.6 | 0.1 | yes |
| battle | Epical Drums 05 (Grigoriy Nuzhny) | 680 | 102 | -11.2 | 0.3 | no |
| byzantine | How (Eugenio Mininni) | 579 | 163 | -10.3 | 0.2 | no |
| calm | Drawing the Sky (Eugenio Mininni) | 606 | 206 | -15.8 | 0.4 | yes |
| calm | Fun and Games (Ahjay Stelino) | 6 | 139 | -16.3 | 0.3 | yes |
| calm | Piano Reflections (Ahjay Stelino) | 22 | 199 | -16.0 | 0.4 | no |
| calm | Secret Garden (Eugenio Mininni) | 595 | 153 | -17.7 | 1.8 | yes |
| calm | Sicilian Coffee (Eugenio Mininni) | 613 | 153 | -19.8 | 1.1 | no |
| calm | The Snail | 602 | 189 | -18.2 | 1.4 | no |
| calm | Vastness (Andrew Ev) | 184 | 230 | -14.4 | 0.0 | yes |
| comedic | Comical (Ahjay Stelino) | 2 | 114 | -17.4 | 0.0 | no |
| comedic | Kidding Around (Ahjay Stelino) | 9 | 107 | -16.8 | 0.4 | yes |
| hope | We Will Get It | 598 | 269 | -16.9 | 1.7 | no |
| intrigue | Allure (Ahjay Stelino) | 55 | 105 | -17.1 | 0.2 | no |
| middle-eastern | Lazy Camel (Michael Ramir C.) | 1104 | 138 | -13.6 | 0.5 | yes |
| middle-eastern | Other World (Lily J) | 723 | 96 | -17.5 | 0.1 | no |
| middle-eastern | Seduction (Arulo) | 233 | 104 | -11.1 | 0.0 | yes |
| ottoman | Cancion Norte | 575 | 297 | -14.1 | 1.4 | no |
| ottoman | East meets West | 990 | 124 | -10.5 | 0.0 | no |
| sad | Condor (Eugenio Mininni) | 576 | 218 | -19.2 | 0.1 | no |
| sad | Ode to Loneliness (Diego Nava) | 520 | 119 | -17.1 | 0.0 | no |
| sad | Possible Dreams | 599 | 159 | -16.4 | 0.6 | no |
| sad | Silent Descent | 614 | 160 | -10.9 | 0.9 | no |
| tension | Nield Grohm Hanging 1 (Eugenio Mininni) | 538 | 222 | -16.1 | 0.9 | no |
| tension | Nield Grohm Hanging 4 | 541 | 230 | -11.3 | 1.2 | no |
| tension | Vertigo (Eugenio Mininni) | 597 | 191 | -7.3 | 5.4 | no |
| triumphant | Dreaming Big (Ahjay Stelino) | 31 | 110 | -16.1 | 0.5 | no |
| triumphant | Majestic | 475 | 109 | -16.2 | 0.0 | no |
| triumphant | Welcome to The Games (Ahjay Stelino) | 54 | 103 | -19.7 | 0.0 | no |

Sound effects the film used, all real Mixkit recordings (Mixkit Sound Effects Free License): distant artillery,
a bell ding, a huge low boom, a close cannon, a distant cannon, a car door slam, a car pulling away, a cavalry
charge and horse neighs, a church bell strike, a money bag drop, clinking coins, a short crowd cheer, a door slam,
a big wooden gate creak, a gulp, a gallop in the dirt, a musket and rifle volley (5 shots layered within 66 ms,
varied speed 0.96-1.1), a pistol shot, a quill scratch, paper rustle, heavy rain, a sea mine, a sheep bleat, a
deep ship horn (a train horn slowed to 0.62 speed, about 470 Hz), large and small splashes, a thunder crack, a
train whistle, a wind gust, a yawn, punches, pops, wood and metal hits, war drums.
