# Humour that needs the edit: voice, picture and sound written together

For a channel whose own videos amuse (`## Humour` in `DNA.md`, measured, not felt). A channel that is serious gets none of this.

**The tone.** The voice does not report. It decides for the viewer ("let's buy one"), believes what it says and never notices the picture. A sentence is an order the picture carries out, a claim the picture answers, or an
unfinished sentence only the picture ends. In one measured channel 78 of 100 amusing places were amusing only with words AND picture; in our first copies of it the voice told the joke and the picture showed its noun.

## Every beat on paper before the voice is made

```
VOICE    the exact words, [1.0] where it stops
PICTURE  a real thing and where it comes from; WHAT CHANGES in it, and on which word
SOUND    music on or off, one sound of the thing, seconds of nothing
ALONE    what the words say without the picture: flat, wrong or unfinished
NEXT     the next words, as if nothing had happened
```

In `plan.json`: `"alone"` and, for the stop, the mark in the script. Ways, never the same twice in a row:
OBEYS (words done to the letter) | CONTRADICTS (a calm claim, the picture shows the truth) | ANSWERS (the voice asks, the picture replies) | PROOF (a real headline or form is the punch) | BREAKS THE ROW (the last of a list is wrong) |
FALSE START (the first picture believes, the second turns) | TOO MUCH (multiplied until absurd) | ODD DETAIL (one small wrong thing, never mentioned) | PLAIN NAME (a grand thing, a dull name, a dull photo) |
YOU (the viewer is the victim) | COMES BACK (an object returns changed) | LAST WORD (the picture ends it after the voice).

## Timing: the channel's numbers, else these

- 3 to 6 beats a minute, 4 of them in the first 30 s, never 30 s without one. Most are small; about one a minute gets silence.
- The picture that turns stands 0.2 to 0.6 s BEFORE its word. LAST WORD: 0.4 s after it.
- Pauses: about 0.3 s everywhere, then one of 0.8 to 1.8 s at a beat. The voices we buy pause 0.4 to 0.5 s after every sentence, like a metronome: `[1.4]` in the script, then
  `python "$S"/voice.py pauses TAKE.mp3 --script SCRIPT.txt --words transcript.json --usual .33 --out voice.mp3` makes the stops real and brings the others to the channel's usual one.
- The music goes out with the voice: 0.3 to 1 s of nothing at all, once or twice a minute, then the picture lands with its own sound.
- A punch picture 1.5 to 3.5 s; pictures of a row 0.4 to 1 s each when the channel does so (R38 names its shortest).
- One object returns 4 times or more, changed each time. The last picture has no voice.

## A beat has to pass

1. Say it without the picture. Still a joke? Then it is a line, not an edit: make the words plain.
2. Look without the words. Only the noun? That is an illustration: something has to HAPPEN to the thing.
3. A caption or the next sentence explains it? Delete that sentence.
4. The picture is real and can be found, its source has a name, quotes are to the letter. Nobody stands where they were not, no private person and no victim is the joke.
5. The voice may be wrong only when the true figure stands in the picture within a second.

## What an AI does wrong

- A metaphor and its picture ("the printer is the bait", a mousetrap). Better: "Forty-five dollars. For a whole printer." and the ink beside it: $48.
- The voice tells the joke ("they apologized. For the communication."). Better: "And they said sorry." [1.4] and the marker finds which word.
- The caption repeats. Better: "Quietly." over the real headline "Britain Panics".
- It reads the punch aloud. Better: "The founder disagreed." [1.0] and the viewer reads it.
- A moral at the end of the gag: delete it, hold the picture.
- A random funny animal: take an object that is already in the film.
- The same pause after every sentence: 0.3, 0.3, 0.3, 1.5.

## Measuring it, for a kit

Two videos as `said/` pages (every picture with its words). List each place that amuses: second, words, what is seen, what is heard, and whether voice, picture or only both make it. Under one a minute: `- humour: none`. Else into
`## Humour` of `DNA.md`: `- humour: 4 a minute`, the ways found with their share, how long before its word the picture stands, the usual pause and the long ones a minute, seconds of nothing a minute, what comes back.
