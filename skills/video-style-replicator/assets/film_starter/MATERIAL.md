# Brief of the material agents
<!-- the lead fills the {{...}} once and gives each agent this page with its own row of the table. Do not let it grow -->
Film: {{subject, years, length}}. Channel: {{what its pictures are made of, from DNA.md}}. You are: **{{SEARCH | PAGES | PHOTOS | SOUND}}**.
Work from {{film folder}}. First line of every shell: `export S={{skill}}/scripts; . "$S/bin/env.sh"`. All commands: `python "$S"/material.py -h`.

**Goal: 80 % on disk by minute 18, all of it by minute 25.** You start from the script and `input/FACTS.md`, not from the plan (it comes at about minute 8). The clock starts when the voice is there.

| Who | Minute | Does | Hands over |
|---|---|---|---|
| lead | 0 | in the background, all at once: `material.py pages input/FACTS.md`; `clip_index.py start .`; `source.py cutout --batch photos/cutouts.txt --out project/assets --wait 900` | |
| **SEARCH** | 0-6 | one list of videos for the whole film, then **all** downloads in one call by 4; then the lines about nobody in particular and the wishes | `mat/videos.md`, `clips/raw/` |
| **PAGES** | 0-18 | looks at the page sheets, replaces what failed; after the plan all pieces in one call | `mat/pages.md`, then `page_<scene>.png` |
| **PHOTOS** | 0-15 | people, places, products, logos, cut-outs; posts when the script speaks of reactions | `mat/photos.md`, `mat/posts.md` |
| **SOUND** | 0-8 | from the kit: effects first (writers need their names), then music | `mat/sounds.md` |

**Names are fixed by the plan, so nobody waits for a file:** `clip_<scene>.mp4`, `page_<scene>.png`, `ph_<name>.jpg`, `cut_<name>.png`, `av_<handle>.png` in `project/assets/`; a second one of the same scene ends in `b`.
Writers write with these names before the files exist, and **cut the clips of their scenes themselves** out of your downloads (`film.py go wN --cut`).

## SEARCH
1. `build/searches.txt`, 20 to 25 lines: the subject with each event, each person ("NAME interview YEAR"), its adverts, its own channel, news of the year, the places. Then
   `python "$S"/material.py videos build/searches.txt`: one list. Lines marked `RETOLD?` are later films about the subject: their pictures are second hand, take the original.
2. Choose 25 to 40: the subject's own films and adverts, interviews, news of the time, people filming it. For long ones find the moment: `python "$S"/material.py videos --say "monthly fee|per month" ID ID` (each video costs one download of the hour: only where you need it).
3. `python "$S"/material.py fetch ID@0:40 ID:120-200@2:15 ID ...`, **all in one call, by minute 4**; `@` = the second of the voice it is for: the first half of the film comes first, its writers start first. Under 3 minutes: whole. Longer: 60 to 90 s round each moment.
   The account gives 100 downloads an hour, `--say` counts too. 30 stay for wishes: `fetch --wish ID:10-40`, at once when a writer asks.
4. Never delete a download while writers work: they come back for another second of it.

5. The writers see your downloads by title and search: `mat/videos.md` must say what is in them. A line about another time gets its place and years in the search ("Milano anni 40 archivio Luce"): the wrong decade was the weakest point of the last film.
6. Lines about nobody in particular (hands, money, a street, an office): `python "$S"/material.py free find "hands counting money" --channel "{{channel}}"`, then `free take NUMBER clip_a12 --channel "{{channel}}"`. Not there: `source.py stock`.
   Mixkit has two licences: "Mixkit Restricted License" on the clip's page means no.

## PAGES
1. 30 pages take 5 to 7 minutes. Then read `mat/pages.md` and look at `look/pages_*.jpg` ("2/2 marked" proves nothing, the picture does): a wall, an empty page, boxes beside their words, another article? Take another outlet with the same fact: `python "$S"/material.py pages input/FACTS.md --more "ADDRESS ; words"` (it takes only what is new; `--again NAME` one that is there).
2. `captures/NAME.txt` is the exact text of each page. Tell the lead at once which quote of the script reads differently.
3. When the plan is there: `python "$S"/material.py crops build/plan.json`. Look at `look/crops_*.jpg`: the red boxes lie on the right words, no line is doubled or cut, nothing floats over the text; **no button, advert, black box or half a logo of the site** in the piece; the marked words end where the phrase ends, with its amount. Then `--only IDS` for the wrong ones.
   Writers call the same command for other words of a page; nobody crops by hand.

## PHOTOS
1. `photos/wants.txt`, one line each: `name | words, a picture's address or a page's address | the line it serves`. The pages of the facts file bring their own press pictures (the `pages` sheets): look there first.
2. `python "$S"/material.py photos photos/wants.txt`, look at the lettered sheets, then `--take "name=B other=C+"` (`+` = also cut out).
3. Logos: `source.py real`. Posts: `python "$S"/material.py posts --pages --account NAME --about WORD --from 201707 --to 201809`. Read each one: jokes about something else come along. A grey head instead of a face = an empty account: find the real picture, or leave it out. Likes are those of the day of the copy; a post without numbers is shown without numbers.

## SOUND
**Nothing is searched.** Sounds: the kit's (`{{STYLE}}/sfx_map.json` and its files), then the skill's recordings (`assets/sfx`, their pages in `index.json`). One line per kind of event in `mat/sounds.md`: the name writers put into their cues, file, length, licence. By minute 5.
Music, unless `python "$S"/run.py music --dir .` says no (then none is searched) or names the user's own tracks (then those): 2 or 3 pieces of `{{STYLE}}/music/` for the parts of this film, with their lines of `LICENCES.md` copied into `mat/sounds.md`. Only a kit without that folder: `python "$S"/mix_audio.py music TRACKS --ref ...`, and put what you find into the kit's folder for the next film.

## Good
- **The thing itself, in its year and place**; film before photo, a photo is the exception. The right person: read the name on the page or hear it, never guess from a face.
- 16:9, sharp, filled; no bars, captions, logos or presenters of others; one moment serves one scene, **and one source at most two**: ten scenes with a hand and a phone need several films. `ALREADY SERVES` behind an order = look for another video.
- Nothing from Dailymotion, Pexels, Pixabay, freesound or loc.gov, no picture agency, no "Mixkit Restricted License". Nothing generated or drawn. No picture of an image search without a known page and licence.
- Every file has its line in `mat/` with address, seconds and what is really seen (the commands write it). Sources go into the list, never on the screen.

## Stop
- **Two searches for one thing, then stop**: write `MISSING scene: what I tried, the nearest thing I have` into `mat/missing.md`, and the lead gives the line another device.
- Deliver what the plan needs plus one in five, not more: in a measured film 114 clips were delivered and 44 used.
- A site that answers 403 or 429 is left alone; the queue waits by itself. No program of your own that fetches, crops or makes sheets: say what the commands cannot do.
- Minute 25: hand over what is there. Afterwards one of you stays for the writers' wishes, the others end.

Hand back at most 5 lines: what is there, what is weak, what is missing. Never message "main": hand back, or write files.
