# Step 3: the material

**Goal.** Every shot has a real, clean picture of what its line says, in the shape its device needs, saved in
`project/assets/`. Shots are designed after their material exists, because the material decides the framing.

**You need** `build/plan.json` and `build/timeline.json`. Run the commands from the film's job folder.
`S="<skill_dir>/scripts"`, `STYLE=../<slug>-pack/style`.

**You leave behind** `project/assets/` (one file per use, named after its shot), `build/picks.json`, `ASSETS.md`,
`CREDITS.md`. `run.py` checks: `sourcing`.

**A channel made in code** has no such step: nothing is searched but facts, music and sounds. `CREDITS.md` names these and the fonts.

## The short way: whole batches

With subagents, the lead fills `assets/film_starter/MATERIAL.md` and hands it out **before the plan is ready**: who fetches what, when to hand over, when to stop. Alone, use the same commands in the same order. They work from
the film's folder, take a list and write their records into `mat/`. First line of every shell: `. "$S/bin/env.sh"`.

| Material | Command | From |
|---|---|---|
| every page of the facts file, with its headline and quotes found | `material.py pages input/FACTS.md` | minute 0 |
| one list of videos for the film; the second somebody says it | `material.py videos build/searches.txt`; `videos --say "words" ID` (one download of the hour for each video) | minute 0 |
| all downloads together, the first half of the plan first; 30 of the hour stay for wishes (`--wish`) | `material.py fetch ID@a05 ID:120-200@2:15 ...` | minute 4 |
| a picture of every take of every download | `clip_index.py start .` once: `mat/clips_index.md`, `mat/strips/` | by itself |
| photos, then the big files | `material.py photos photos/wants.txt`; `photos --take "name=B"` | minute 0 |
| real posts | `material.py posts --pages --account NAME --about WORD --from 201707 --to 201809` | minute 0 |
| all clips of the plan | `source_queue.py cut . "a09 clip_a09 = FILE 171-177 -tr : what is seen" ...` | the plan |
| the piece of a page each scene shows, with the boxes of its words | `material.py crops build/plan.json` | the plan |
| generic clips earlier films of this computer hold | `material.py free find "hands money" --channel NAME`, `free take N clip_a12 --channel NAME` | the plan |

In a measured film the first downloads were there at minute 5 and the first clip was cut at minute 16; writers then spent 2.5 hours together on fetching and cutting for themselves. The time was lost between the steps, not in the downloads.
What follows is the long way, for what these commands do not find.

## Where to look

Copy how the reference edits, never its footage. Take the subject's own material in this order, and go down only when
the level above has nothing:

1. what the user supplied;
2. the subject itself: official videos, its pages and stores, its posts, documents, press pictures, event footage;
3. other footage of the same subject: archives, news, other videos about it;
4. a faithful reconstruction, noted as such, or a device that needs no picture;
5. generic stock, for lines that are generic (`"real": false`).

| The line shows | Source | Command |
|---|---|---|
| a product, a launch, an event, a person on video | YouTube, official channels first | `source.py library`, then `cut` |
| a page, an article, a store, an app | a capture of the real page, or its archived copy | `source_queue.py capture`, `source.py capture page` |
| a video, a channel | its real thumbnail and title | `source.py capture yt` |
| a document | the real page, with the boxes of the phrases to highlight; a wall of documents needs as many different ones as it shows | `source.py capture pdf --find` |
| a post or a comment | the real post | `source.py posts` |
| a logo, press or store pictures | Wikidata, the official site, the stores | `source.py real` |
| a place, history, science, space | Commons, Internet Archive, NASA | `source_queue.py search`, `window` |
| something generic (a clock, a street, money) | clips of earlier films, then Mixkit, Coverr. Mixkit has two licences: the clip's page must not say "Restricted License" | `material.py free find`, `source.py stock` |

Mix the sources. A film drawn from one library looks like that library.

## Actions

**1 to 3. Search, get, cut and look**: the commands of the table above. What they do not find goes the long way, line by line, with other commands: [sourcing by hand](../references/sourcing-by-hand.md) (`clips find`, `library`, `real`, `posts`, the shared queue for
archives, a page captured narrow, a composed place, the sheets of candidates). Three rules hold on both ways:

- **Everything goes through the machine's queue** (`source_queue.py`, `source.py`, `material.py`). A quick script of your own gets the whole connection blocked with "429" within minutes, for hours.
- **Look at every sheet with the line next to it.** The scripts reject a lot, but they cannot tell that a crowd is at the wrong event. Reject what only matches a keyword, burnt-in words, watermarks, the wrong era, and a picture already used.
- A capture that prints `NOT COMPLETE` or `CUT` is not finished: look at it, then take it again.

**4. Check each choice against the device's `needs`.** Before cutting, answer for the actual file: is its shape right,
does it last long enough without a cut, is the subject where the device shows it, is the text short enough?

- If not, take the next candidate.
- If no candidate fits, **change the device, not the footage's shape**: go back to the usage entries and choose one that
  takes this material. Portrait footage goes in a device made for portrait, or is reframed on its subject; it is never
  stretched or dropped into a landscape screen.

**5. Put the final files in `project/assets/`**, named after the shot (`s014.mp4`, `s021_page.png`):

```bash
python "$S"/source_queue.py window SOURCE.mp4 --ss 83.2 --t 4.0 --out project/assets/s014.mp4   # 1920x1080, 30 fps, scanned for cuts
python "$S"/normalize_clips.py MY_FILES --out build/clips --fps 30      # for files from elsewhere: bars, HDR, frame rate
python "$S"/reframe.py fix CLIP.mp4 --box auto --out build/clips            # a small sharp picture inside a larger frame
```

- `window` reports a source cut inside the clip and writes a strip: look at it. Leave about 0.3 s spare at each end.
- Start inside the content, past the source's intro, title or fade.
- Copy the pack's own icons, fonts and textures as well: `cp -r $STYLE/pack/assets/. project/assets/`, and make sure
  `project/assets/gsap.min.js` is there (GSAP 3.14.2, `https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js`).
- When you will render on a rented host with a fast connection, large sources can be cut there instead: see
  [render hosts](../references/render-hosts.md).

**6. Are the pictures clean?** (rule R30)

```bash
python "$S"/asset_check.py project/assets --kit style/pack/assets --out review      # -> review/CLEAN.md, review/clean.jpg
```
It names cut-outs that are cropped straight on a side (`cut-flat`) or at the bottom (`cut-foot`: a camera without its base looks like a square), have a line of the old background round them or bits beside them, pictures that are too small, blown up or full of
jpeg squares. Look at `clean.jpg`, then clean the picture or take a better one. One that is fine as it is used: `- asset NAME: why` in
`review/DISMISSED.md`. Prefer the largest file of the source page, never its thumbnail.

`python "$S"/source.py filler .` must name no `FILLER` (anonymous stock on a line about the subject). One that is right all the same: `- filler ID: why` in `review/DISMISSED.md`.

**7. Write the records** as you go.

- `ASSETS.md`, one line per visual: `- s014: real | https://... | the keynote, 17 May 2019`. Kinds: `real`, `capture`,
  `alt` (other footage of the same subject), `procedural` (a map, a chart, arrows, type, a ground), `drawn` (only what the channel
  itself draws, `as in VIDEO@9:32`, or what the user asked for, `asked: ...`). **Every scene with a picture has its line**: a picture without one stops
  the render.
  Write the seconds of the source into every `real` row of a clip (`45.2-49.9 s`): a picture used twice is found by address and seconds, whatever the file is called.
- `CREDITS.md`: `pick --credits` writes its own block; add the files you found through the queue by hand, with author,
  page and licence.

## A shot with nothing

If no true picture exists after these sources, choose another device whose needs you can meet, or change what the shot
shows while staying true to the line. Do not leave a wrong clip in place, and do not fill the gap with a keyword over
blur. Record what you tried.

## References, when needed

- [broll sourcing](../references/broll-sourcing.md): a search returns poor results, a clip is refused, or you source an
  archive style.
- [real assets](../references/real-assets.md): brand logos, official media, posts and their rules.
- [youtube access](../references/youtube-access.md): the connection is blocked, or you plan a film over 20 minutes.
- [3d](../references/3d.md): the channel is made in 3D: things opened up and running ("how it works", kit ready in `assets/threejs/explainer/`), or models of vehicles, ships and objects.
- [3d documentary](../references/3d-documentary.md): the channel tells events with small 3D scenes (figures, streets, rooms,
  opened buildings). The engine is ready in `assets/threejs/`.

## What good looks like

Put a contact sheet of `project/assets/` next to the plan: someone who does not know the film can say which line each
picture belongs to. Most lines about the subject show the subject itself.

## Common mistakes

- **Choosing by title or by score, without looking.** Automatic matching picks logo cards and presenters.
- **A page captured whole.** Unreadable on a phone. Capture it narrow (`--narrow`), then plan to frame the passage the
  voice reads, so that no line of text is cut at an edge.
- **A photo with a watermark, or a low-quality logo pulled from a thumbnail.** Use the official file. Show logos
  unaltered, in their own shape.
- **The same moment used for two shots.** One window, one use. A source video serves at most 3 shots, 90 seconds apart,
  except official footage of the subject, which may return with a different moment.

## Done when

`run.py check sourcing --dir .` passes, every shot has its file in `project/assets/`, and each file meets the `needs`
of its device. Next: [4-build.md](4-build.md).
