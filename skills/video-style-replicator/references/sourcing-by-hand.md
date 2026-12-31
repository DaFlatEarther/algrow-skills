# Sourcing by hand: what the batch commands do not find

[Step 3](../steps/3-source.md) comes first: its table finds most pictures. This page is for the lines that stay empty, and for a film without `mat/` lists. `S="<skill_dir>/scripts"`, from the film's job folder.

**1. Start the slow searches first, all together, in the background.** They run while you capture pages by hand.

**The exact clip of each line** comes first: the thing that is said, in its time, video before photo.

```bash
python "$S"/source.py clips find build/plan.json --out clips                       # all downloads asked for together; one sheet per 9 shots as they arrive
python "$S"/source.py clips take build/plan.json --out clips verdicts.json --to project/assets      # after you looked: {"s014": {"pick": "B", "shows": "what is really seen"}}
```

Look at each `clips/review/part_NN.jpg` as it arrives, also at the corners (a channel's logo is not always found by the check), and copy `clips/ASSETS_rows.md` into `ASSETS.md`. One second round with `--only IDS` for the
shots that stayed empty. 80 shots take about a quarter of an hour, so start it in the first minutes.

**Cut-outs have one model for the whole film**: `python "$S"/source.py cutout --batch cutouts.txt --out DIR --wait 900`, started in the background in the first minutes. Whoever finds a photo adds a line
(`PHOTO.jpg > name`), the line `END` closes it. Nobody starts a model of their own.

For stock, logos, posts and older material:

```bash
python "$S"/source.py library build/library_topics.json --out library --plan build/plan.json   # subject videos + stock for generic lines
python "$S"/source.py real build/plan.json --out broll                   # logos, stores, press, wikis, Commons, archives
python "$S"/source.py posts build/plan.json --out broll                  # real posts and comments as cards
```

`library_topics.json` holds 10 to 20 searches for the whole film, not one per shot: searching per shot cost about 19
requests per clip kept, and YouTube blocks a connection after a few hundred. The format is in `source.py library -h`:
one topic per official video family and one per theme (`"tags": ["t"]` for the film's subject, `["stock"]` for generic
lines: a shot only gets candidates from its own tag), with the reference channel in `exclude_channels`.

**2. Get the exact things the lines name**, only through the machine's shared queue (a quick script of your own gets the whole
connection blocked with "429" within minutes, for hours). The queue paces every site and never fetches
the same file twice:

```bash
python "$S"/source_queue.py search commons "EXACT NAME" --n 20           # also openverse, flickr (CC, 1024 px at most), archive (--video), nasa
python "$S"/source_queue.py capture https://... --out captures/s021 --when 20190517   # archived copy, then the live page
python "$S"/source_queue.py capture https://... --out captures/s021 --narrow --find "the quoted words"     # a page the camera comes close to
python "$S"/source.py capture pdf https://... --page 3 --find "the phrase" --out captures/s030
python "$S"/source_queue.py batch build/requests.json --cap 600 --report build/sourcing_report.json   # many at once, 10 minutes at most
```

Use the queue for Commons, Openverse, archive.org, the Wayback Machine and news pages, especially with several builders:
separate scripts hitting the same site get everyone blocked. It refuses YouTube, which has its own budget in
`source.py`. If a program already uses port 8765, set `VSR_QUEUE_PORT`.

A capture that prints `NOT COMPLETE` is not finished: look at it, then take it again. `CUT`: words asked for further down lie in `NAME_2`; for anything else there, `--top`.
A page that is quoted is captured narrow (470 px wide, sharp): its column then fits the frame when the camera is close, and `NAME.json` gives the boxes of
each `--find` phrase, line by line. Copy that file beside the picture into `project/assets/`: `edge_check.py` then follows the marked words.

The channel's recurring place (a monitor on a desk in the dark, a table, a wall) is one composed picture, made once from the subject's own footage:
`python "$S"/source.py place --back CLIP.mp4@2.6 --desk WOOD.jpg --out project/assets_src/place.jpg`. Furnish it like the reference does (a phone, papers, a lamp:
real cut-outs with a shadow where they stand); an empty desk is the first thing a viewer notices. Cut-outs: `python "$S"/source.py cutout PHOTO.jpg --out DIR`.

**3. Cut and look.** The library is cut on this machine without new requests:

```bash
python "$S"/source.py cut                                 # clean windows + lettered review sheets -> broll_lib/
python "$S"/source.py verdicts verdicts.json              # {"s014": "AB", "s018": ""} -> broll_lib/picks.json; --final on the
                                                        # last round: it fails while a line has no picture
python "$S"/source.py vision broll --plan build/plan.json # strips of every other candidate -> broll/_vision/*.jpg
python "$S"/source.py pick broll --plan build/plan.json --sheets review/picks --credits CREDITS.md   # after _vision/verdicts.json
```

Look at every sheet with the line next to it, and write match, weak or reject with a reason. The scripts reject a lot,
but they cannot tell that a crowd is at the wrong event. Give the sheets to a fresh reviewer when you can: reject what
only matches a keyword, burnt-in words, watermarks, the wrong era, and a picture already used.

Merge the choices of both folders into `build/picks.json` (`{"s014": {"pick": ..., "fallback": [...]}, ...}`).
