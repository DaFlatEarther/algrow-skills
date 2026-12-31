# Music and sound that take part in the film

Open this when the sound of a kit is measured (`## Sound` in `DNA.md`) and before the cues of a film are written. How recordings are found, credited and checked: [recorded audio](recorded-audio.md).

What separates a film that hits from one that does not is rarely the number of effects. It is music that starts and stops with the thought, silence, and a few sounds that belong to things.

## First: how does the channel do it?

```bash
python "$S"/analyze.py soundtrack reap/full/*.mp4 --out style/sound.json      # half a minute a video; prints `## Sound`, ready for DNA.md
python "$S"/analyze.py soundtrack VIDEO --like 181.0                          # you saw what a sound belongs to: every second where the same recording comes back
```

Fill in what a number cannot know: what one piece of music belongs to, on which words it stops, which thing has which sound. Effects are counted by eye on two minutes, with their kinds.

| the numbers say | the film does |
|---|---|
| 1.5 pieces a minute or more, dead stops | **a piece for each gag or place**, planned with the words (below) |
| under 1 piece a minute, no stops | one bed that carries, no holes in it; a new piece at a chapter, over a crossfade |
| 8 % or more without music, dead air | the same share stays empty: choose the sentences before you choose the music |

## A piece for each gag or place

- In `SCENES.md` each scene that turns gets a line: `music: in with NAME, out on "WORD"`. The seconds come from `words.json`.
- **It starts with the picture of the new idea**: 0 to 90 ms after the cut, the first word 40 to 100 ms later. At a place it is the place's own music, for a mechanism a light, dry pulse.
- **It stops dead on the first syllable of the sentence that turns** ("but", "just kidding", "that failed"): `--music stop@SECONDS`. The fall is over on that second, 60 ms long. Never a fade there, never after the word.
- **Nothing comes after the stop**: no tail, no whoosh, no hit that fills it. The voice alone for a sentence, or 0.3 to 1 s of nothing at all, then the thing makes its own sound.
- The next piece waits for the next idea. It is there at once, at full level: start it inside the track where it already plays (`B.mp3@18.2+7`).
- A sentence that is meant seriously, bad news, a real quote: no music under it, 5 to 20 s.

```bash
--music a.mp3 --music stop@17.26 --music b.mp3@18.2+7 --music stop@29.66 --music c.mp3@31.4 --music silence@41 --music a.mp3@52+30      # silence@ fades out, stop@ cuts dead
```

The level comes from the kit by itself (never louder than 21 dB under the voice as heard: the voice stays on top). Three to five tracks are enough for twenty pieces: other places of the same track. `mix_audio.py music TRACK --seconds 20` judges a track by the seconds a short piece needs. In a film with stops the music does not swell in the pauses of the voice: in the measured channel it did not either.

## One thing, one sound

- Three to five things that come back get **one sound each, always the same recording, at the same distance to the picture**: the purchase, the counter, the machine of this film. After the third time the viewer hears it before they see it, and then it can carry a joke: it comes at the wrong thing, or it does not come. No more than 8 a minute (R38).
- A counter ticks while the number runs and ends with the number.
- Say for each sound what it lies on **and what stays silent**: a channel may click on its numbers and on nothing else. Then so does the film.
- Everything else that lands gets its own sound once, or none. A cut has no sound; in one measured channel 6 of 10 shots had none.
- Most effects lie 13 to 19 dB under the voice. One in twenty is as near as R27 allows, alone in silence: that one is the punch line.

## The note of a cue says what would be HEARD

Thing + what it does + on what: "a steel drawer slides shut on felt", "a coin drops on a glass counter, one bounce", never "impact", "transition" or "money sound". Who cannot say it that way has no sound for that picture: leave it silent. Then look for that recording.

`["till", "d05 part price", 0.6, 0.3, "the drawer of an old till springs open", -0.4]`: the last number places it, -1 left to 1 right. Recordings in stereo stay wide.

## What gives a machine away

- One bed from the first to the last second, at the same level under a joke and under a death.
- A whoosh on every cut, a pop on every label, a riser before every number.
- Every sound another one: thirty recordings, each heard once, none of them means anything.
- The music fades where it should stop, or stops one word too late.
- The silence is filled "so that it is not empty".
- Music so far down that nobody hears it. Then it can neither stop nor start.

`mix` prints the **budget**: sounds a minute in the first 10 s, the first 40 s and later, beside the channel's own when they were counted, and each gesture that has several recordings. The parts may differ much: a dense start says nothing about the rest. Over the budget, take away first what only accompanies a cut.

A dead stop that sounds like a fault in a dry mix: `--room-answer` lets the room answer for half a second, 12 dB under the music and made of it. Not when the channel's stops are bare.

The last lines of `mix` hold our film against the channel: level, pieces, dead stops, dead air. `run.py film` says them again and stops at what is FAR OFF; right for this film all the same: `- sound-far film: why` in `review/DISMISSED.md`.
