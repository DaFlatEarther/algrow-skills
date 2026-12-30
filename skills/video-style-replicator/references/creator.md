# Creator mode: a person who talks to the camera

The channel is a person, and the person (or their editor) wants their own next video in the style of the kit. What goes in: their own raw take. What comes out: the edited film. The kit is made as for any channel (its graphics, its worlds, its pages); this file is about the part with the person in it.

**The line that is never crossed.** The person says only what they said and looks as they look. No cloned voice, no moved lips, no changed face or body, no invented sentence. Allowed: cutting, reframing, things placed beside them, words and graphics over other shots. Only a take the user has the right to use: their own, or one the creator gave them. No take at hand and the test is wanted: an older, nearly raw video of the same channel, for a private test only, and the message says so.

**The footage stays as it was filmed.** Own room, own light, own colours: never a darkened, recoloured or replaced background, never the person cut out of their room to be put on another one. It reads as a green screen at once, even when the mask is clean, and the person who filmed it never asked for it. Their look comes from the graphics, the cuts and the framing. Another light or another room only when the creator asks for it in words.

## 1. Measure how the channel treats the person (kit hour, one agent)
`python scripts/creator.py init style` writes `style/creator.json`: every value of the part with the person, with a note beside it. All of it starts plain (white words, no sign, no zoom, the take as filmed); a value changes only because it was measured on the newest films of this channel. `PRESENTER.md` beside it says in a few lines where each number comes from.

| What | How it is measured | Where it goes |
|---|---|---|
| face, eye line, slow zoom, punch-ins | `creator.py measure FILM.mp4` on two or three films, by tracking (`--like 76` = a second at which they sit in the right place). Many channels have **no** zoom: do not add one because it is usual elsewhere | `frame` |
| share on camera, length of a stretch | the same call | `PRESENTER.md`, for the plan |
| captions: always, sometimes, never; words at a time, lines, place, fade, the coloured word | sheets of the film, then `analyze.py text cards FILM.mp4 --out DIR --transcript transcript.json` | `caption` |
| their font and letter spacing | `analyze.py text font FILM.mp4 --at 12.4 --box x,y,w,h --text "THE WORDS" --out DIR`; size = height of a capital in pixels / 0.7. Only a font with an open licence is put into the kit, else the nearest one | `caption.font`, `weight`, `size`, `spacing` |
| subscribe sign, things beside the person: place, height, frame, how they come and go, does the picture move | stills, and `analyze.py motion FILM.mp4 --from 8 --to 9 --box x,y,w,h --out DIR` | `pill`, `card` |
| person in a small window, split screen | a still | `window` |
| size and rate of the film | 1920x1080, or 1080x1920 for vertical films: `init style --size 1080x1920 --fps 30` | `output` |
| music and effects **between the words** | level of the gaps against the voice: 35 dB under it = no music, then the film has none either | the mix |

The proof is a still: `creator.py still plan.json 12` with the same kind of moment, beside theirs at full size, the letters first.

## 2. The take -> the cut list
`creator.py plan --source raw.mp4 --out DIR` writes the words with their times, takes out silences, repeated starts and "um", and proposes a plan. Read the text it leaves aloud in your head: it must be the person's own thought, complete. Cuts lie in a real pause (look at the level in steps of 0.05 s), the tool gives the voice a short fade on both sides.
Look at the take picture by picture round every planned cut: old captions, logos, light leaks or zooms burnt into it decide where the person can be shown. A graphic covers the rest.
An avatar, a drawn or a masked person: when no face is found the tool says so and shows the take as it is; `"head": [x, y, w, h]` in the plan (parts of the picture) says where the head is.

## 3. The plan: who carries which sentence
One table, one line a shot: from, to, what, and the word it lands on.
- The person opens, comes back every 10-20 s, and takes what is personal: a feeling, an opinion, a joke, the call to act.
- Graphics take what cannot be seen: how it works, how much, since when. Each one lands on the word, a little before it, never after.
- The share of the person and the cuts a minute follow the measures, not taste.
- A figure on screen comes from the real source, read, with its place in the paper (`facts.md`). The person says something the source does not say: show what the source says, name it correctly, tell the user.
- Short real clips (a cup, a bed, a street) where the channel uses them.

## 4. Build
`creator.py build plan.json` makes every shot alone and joins them; only what changed is made again. `still` shows single moments, `check` the first, middle and last picture of every shot. All keys of the plan: `creator.py -h`. The look of the channel is in `style/creator.json`; one shot can change a value in the plan (`"captions": {"at": [0.5, 0.5]}`), one take in `look.json`, written like `creator.json`.

**Effects come from any kit**, this one or another:
- `"scene": "../kit/style/pack@d07_button"`: a scene of a HyperFrames project. It is filmed at the first build with `look.py`, and again when it changed.
- `"file": "shots/07.mp4"`: any finished clip or picture. With transparency (`npx hyperframes render --format mov`, webm, PNG) it stands beside the person without a box; a thing on black is added as light with `"mode": "screen"`.
- both work as a whole shot (`"kind": "effect"`), as a card beside the person (`cards`), and with the person in a small window or a split screen (`"window": true`). For a vertical film write the scene in that shape; a wide one is shown whole in its `area`.

**The mask of the person** is needed for three things only: a card `behind` them, `stage`, and `natural: false`. Its model has another licence (GPL-3) and is not in the skill: the tool stops before the first picture and says what to download and where to put it. Ask the user first. Everything else works without it.

The picture of the person is not graded (`natural: true`, the default). ONLY when the creator asked for the light of their newest films: `creator.py look --ref FILM.mp4@76 --source raw.mp4@21 --out look.json` writes a first grade; correct it beside one of their pictures at full size, skin first, then the walls, then the dark parts, and show one picture before the film.
Look at: hands moving fast in front of a bright thing, hair, the edge of a cut-out in motion; first and last picture of every shot.

## 5. Say it to the user
What was used, that voice and face are untouched, which figures come from where, what a real raw take from the creator would still improve (a take from an old video is already compressed and cut).
