# Editing that tells: ten ways, and how a plan holds them

Simple cuts, but every one does something. Which of these a channel uses, and how often, is measured for the kit (`## Editing` in `DNA.md`, last part here); a film uses those, not all ten.
In `plan.json` a shot that uses one says so: `"edit": "acts: the car turns green, then its price"`. The plan check counts them against the channel.

| word | what happens | build it like this |
|---|---|---|
| `acts` | the thing itself changes (is coloured in its exact shape, leaves, breaks, fills), a text beside it does not count | complete 0.1 to 0.6 s before its word; a mask of the thing, never a box |
| `row` | 4 to 8 pictures in a row, 0.8 to 1 s each, the voice lists or hurries | all with the subject at one height; then a scene that stands |
| `played` | one place for 6 to 12 s with 3 to 5 events | an event every 2 to 3 s, each on its word; the camera hardly moves |
| `stop` | after the sentence that changes everything nothing happens: no voice, no music, a still picture for 1 to 3 s | `[1.5]` in the script, `silence@` in the music |
| `back` | a place seen before returns at the same camera with ONE thing changed, and that change is the message | 20 s apart or more; `"edit": "back s004: the shelf is empty"` |
| `stays` | one thing keeps place and size while the world behind it changes 3 to 6 times | centre within 2 %, size within 5 %, light and colour follow each place |
| `carries` | a movement starts before the cut and goes on after it, same direction, same speed, same place | cut in the middle of the movement, at least 0.15 s into it |
| `flight` | instead of a cut the camera rushes to another part of the same place | 0.13 to 0.3 s, almost even speed, motion blur, a dead stop; start 0.1 s before the word |
| `many` | one becomes ten becomes a hundred while the camera goes back | each step on its word; the last one fills the frame |
| `closer` | a hard cut into the same picture, 1.3 to 2.5 times as near, for the second half of the sentence | on the turning word; the source has to be sharp at that size |

**Where the cut lies.** 0.10 to 0.13 s after the last word and about 0.1 s before the next clause. A picture that waits half a second after its words makes the whole film feel slow, however often it cuts.
Cutting on the beat of the music is NOT one of the ways: a fast channel we measured does it no more often than chance, except in one opening row.

## What an AI does wrong

- It changes a label next to a new picture every two or three seconds and calls that pace. Our first film brought in MORE new things a minute than the channel; they were texts. Ask of each shot: what HAPPENS, a verb and the thing?
- All shots 2 to 3 s long, none under 1.3 s and none over 5. The plan check says `rhythm` for that.
- The place comes back with nothing changed (that is a repeat), or everything changed (nobody sees that it is the same place).
- A green flash on the price tag instead of on the thing that was bought.

## Measuring it, for a kit

Two whole videos, sheets with one picture every quarter of a second at the cuts (`fingerprint.py sheet VIDEO --step 0.25 --from A --to B`) and `reap/said/`. Per shot one word of the table or none. Then in `DNA.md`:

```
## Editing
- acts: 2.9 a minute | the thing that is bought turns green in its shape, its price stands on it
- back: 1.2 a minute | the closed shop returns with one more board
```

Only ways of 0.3 a minute and more, with two places (`VIDEO@m:ss`) each. `- editing: plain cuts` when there is none.
