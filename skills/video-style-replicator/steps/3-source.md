# Step 3: the material

**Goal.** Every shot has a real, clean picture of what its line says, in the shape its device needs. Shots are designed after their material exists, because the material decides the framing.

**You need** the script and `input/FACTS.md` to begin, `build/plan.json` and `build/timeline.json` to finish. From the film's folder: `S="<skill_dir>/scripts"`, `STYLE=../<slug>-pack/style`;
first line of every shell: `. "$S/bin/env.sh"`.

**At the end there is** `project/assets/` with one file per use under the name the plan gave it, `ASSETS.md` (or the lists in `mat/`), `CREDITS.md`.

**A channel made in code** needs only facts, music and sounds here; `CREDITS.md` names these and the fonts.

## 1. Whole batches first

With subagents the lead fills `assets/film_starter/MATERIAL.md` and hands it out before the plan is ready: it says who fetches what, when to hand over and when to stop. Alone, use the same commands in the same order.
Each takes a list and writes its record into `mat/`.

| Material | Command (`python "$S"/...`) | From |
|---|---|---|
| every page of the facts file, with its headline and quotes found | `material.py pages input/FACTS.md` | minute 0 |
| one list of videos for the film; the second somebody says it | `material.py videos build/searches.txt`; `videos --say "words" ID` (costs one download each) | minute 0 |
| all downloads together, the first half of the film first | `material.py fetch ID@a05 ID:120-200@2:15 ...` (100 an hour; 30 stay for wishes, `--wish`) | minute 4 |
| a picture of every take of every download | `clip_index.py start .` once: `mat/clips_index.md`, `mat/strips/` | by itself |
| photos, then the big files; a still of a clip; a sign or screen turned to the front; logos | `material.py photos photos/wants.txt`, `photos --take "name=B"`; `still CLIP@SECONDS`; `straight PICTURE "x,y x,y x,y x,y"`; `source.py real build/plan.json` | minute 0 |
| sounds of the film's own things that the kit does not have | `sounds.py names`, `want`, `find`, `make` (`-h` shows one line of each) | minute 0 |
| real posts | `material.py posts --pages --account NAME --about WORD --from 201707 --to 201809` | minute 0 |
| the clips of the plan | `source_queue.py cut . "a09 clip_a09 = FILE 171-177 -tr : what is seen" ...` (writers do it with `film.py go wN --cut`) | the plan |
| the piece of a page each scene shows, with the boxes of its words | `material.py crops build/plan.json` | the plan |
| generic clips earlier films of this computer hold | `material.py free find "hands money" --channel NAME`, `free take N clip_a12 --channel NAME` | the plan |

What they do not find goes line by line: [sourcing by hand](../references/sourcing-by-hand.md).

**`NOT FETCHED`, the hour of downloads is used up** (other jobs share the account): the same `fetch` with `--wait` in the background brings the clips as they get free; pages, photos, archives and stock need no download of the account, so they go first.

## 2. Where to look, in this order

1. what the user supplied;
2. the subject itself: official videos, its pages and stores, its posts, documents, press pictures, footage of the event;
3. other footage of the same subject: archives, news, other videos about it;
4. a faithful reconstruction, noted as such, or a device that needs no picture;
5. generic stock, only for lines that are generic (`"real": false`).

| The line shows | Source | Command |
|---|---|---|
| a product, a launch, an event, a person on video | YouTube, official channels first | `material.py videos`, `fetch` |
| a page, an article, a store, an app | the real page, or its archived copy | `material.py pages`; `source_queue.py capture` |
| a video, a channel; a document | its real thumbnail and title; the real page with the boxes of its phrases | `source.py capture yt`; `source.py capture pdf --find` |
| a post or a comment | the real post | `material.py posts` |
| a logo, press or store pictures | Wikidata, the official site, the stores ([real assets](../references/real-assets.md)) | `source.py real` |
| a place, history, science, space | Commons, Internet Archive, NASA ([b-roll sourcing](../references/broll-sourcing.md)) | `source_queue.py search`, `window` |
| something generic (a clock, a street, money) | clips of earlier films, then Mixkit and Coverr (never a "Mixkit Restricted License") | `material.py free find`, `source.py stock` |

Mix the sources: a film drawn from one library looks like that library. The channel is made in 3D: models and scenes are in [3D](../references/3d.md) and [3D documentary](../references/3d-documentary.md).

**Everything goes through the queue of these commands.** A quick script of your own gets the whole connection blocked with "429" for hours. Blocked already, or a film over 20 minutes: [YouTube access](../references/youtube-access.md).

## 3. Look at every sheet, the line beside it

The scripts reject a lot, but they cannot tell that a crowd is at the wrong event. Reject what only matches a word, burnt-in words, watermarks, the wrong time, and a picture already used. `NOT COMPLETE` behind a page: take it again.

Then hold the file against the device's `needs`: shape, length without a cut, where the subject stands, length of the text. It does not fit: the next candidate. None fits: **change the device, not the shape of the footage**.

## 4. The files

```bash
python "$S"/source_queue.py window SOURCE.mp4 --ss 83.2 --t 4.0 --out project/assets/clip_s014.mp4      # 1920x1080, 30 fps; names a cut inside and writes a strip: look at it
python "$S"/normalize_clips.py MY_FILES --out build/clips --fps 30                                      # files from elsewhere: bars, HDR, frame rate
python "$S"/reframe.py fix CLIP.mp4 --box auto --out build/clips                                        # a small sharp picture inside a larger frame
python "$S"/asset_check.py project/assets --kit $STYLE/pack/assets --bring                              # the kit's fonts, icons, textures; not the pictures of its earlier films
```

`project/assets/gsap.min.js` has to be there too (GSAP 3.14.2, `https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js`). Start inside the content, past the source's title or fade, with 0.3 s spare at each end and half a second in front when the scene
arrives with a move. With a rented render machine large sources can be cut there: [render hosts](../references/render-hosts.md).

## 5. Clean, and recorded

- `python "$S"/asset_check.py project/assets --kit $STYLE/pack/assets --out review` makes `review/clean.jpg` (R30): cropped cut-outs, halos, pictures too small or full of jpeg squares. Clean it or take a better one, from the largest file of the
  source page. `python "$S"/source.py filler .` names anonymous stock on a line about the subject. Right all the same: `- asset NAME: why` or `- filler ID: why` in `review/DISMISSED.md`.
- **`ASSETS.md`**, one line per picture, every scene: `- s014: real | https://... | the keynote, 17 May 2019, 45.2-49.9 s`. Kinds: `real`, `capture`, `alt` (other footage of the same subject), `procedural` (a map, a chart, type, a ground),
  `drawn` (only what the channel itself draws, `as in VIDEO@9:32`, or `asked: ...`). A picture without its line stops the film. The seconds of the source belong in it: that is how a picture used twice is found. The commands above write these lines into `mat/`.
- **`CREDITS.md`** is written by `credits.py .` from these lists: a picture cut out of another one needs a line `- new.png <- old.jpg`.

**Nothing true exists after all this?** Another device whose needs you can meet, or another picture that is true to the line. Write down what you tried. No wrong clip, and no key word over a blurred picture.

## Mistakes that really happen

- **Chosen by title or score, without looking.** Automatic matching picks logo cards and presenters.
- **A page captured whole.** Nobody can read it on a phone. Capture it narrow (`--narrow`), then frame the passage the voice reads.
- **One moment, or one source, in many scenes** (R24). Ten scenes with a hand and a phone need several films.

**Done:** somebody who does not know the film can lay the pictures beside the lines. `run.py status` closes the step. Next: [step 4](4-build.md).
