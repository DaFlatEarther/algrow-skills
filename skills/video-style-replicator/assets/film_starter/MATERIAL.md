# Brief of the material agents
<!-- the lead fills the {{...}} once and gives each agent this page with its own row of the table. Do not let it grow: the rules for pictures come from `run.py rules` -->
Film: {{subject, years, length}}. Channel: {{what its pictures are made of, from DNA.md}}. You are: **{{SEARCH | PAGES | PHOTOS | SOUND}}**.
Work from {{film folder}}. First line of every shell: `export S={{skill}}/scripts; . "$S/bin/env.sh"`. All commands: `python "$S"/material.py -h`.
**The rules of this step:** {{the card that `run.py status` prints for the material}}

**Goal: 80 % on disk by minute 18, all of it by minute 25.** You start from the script and `input/FACTS.md`, not from the plan (it comes at about minute 8). The clock starts when the voice is there.

| Who | Minute | Does | Hands over |
|---|---|---|---|
| lead | 0 | in the background, all at once: `material.py pages input/FACTS.md`; `clip_index.py start .`; `source.py cutout --batch photos/cutouts.txt --out project/assets --wait 900` | |
| **SEARCH** | 0-6 | one list of videos, then **all** downloads in one call by 4; then the generic lines and the wishes | `mat/footage.md`, `clips/raw/` |
| **PAGES** | 0-18 | looks at the page sheets, replaces what failed; after the plan all pieces in one call | `mat/pages.md`, then `page_<scene>.png` |
| **PHOTOS** | 0-15 | people, places, products, logos, cut-outs; posts when the script speaks of reactions | `mat/photos.md`, `mat/posts.md` |
| **SOUND** | 0-15 | the names of all effects by minute 3 (writers need them), then music, then the missing recordings | `mat/sounds.md` |

**Names are fixed by the plan, so nobody waits for a file:** `clip_<scene>.mp4`, `page_<scene>.png`, `ph_<name>.jpg`, `cut_<name>.png`, `av_<handle>.png` in `project/assets/`; a second one of the same scene ends in `b`. Writers cut the clips of their scenes themselves.

## SEARCH
1. `build/searches.txt`, 20 to 25 lines: the subject with each event, each person ("NAME interview YEAR"), its adverts, its own channel, news of the year, the places; a line about another time with its place and years. Then `python "$S"/material.py videos build/searches.txt`.
   `RETOLD?` = a later film about the subject: take the original.
2. Choose 25 to 40. For long ones find the moment: `material.py videos --say "monthly fee|per month" ID ID`.
3. `python "$S"/material.py fetch ID@0:40 ID:120-200@2:15 ID ...`, **all in one call, by minute 4**; `@` = the second of the voice it is for, the first half of the film comes first. Under 3 minutes: whole; longer: 60 to 90 s round each moment.
   100 downloads an hour; used up: the same call with `--wait` in the background. 30 stay for wishes: `fetch --wish ID:10-40`, when a writer asks. Never delete a download while writers work.
4. Lines about nobody in particular (hands, money, a street): `material.py free find "hands counting money" --channel "{{channel}}"`, then `free take NUMBER clip_a12 --channel "{{channel}}"`. Not there: `source.py stock`.

## PAGES
1. 15 pages take 4 to 7 minutes; pages left `NOT YET`: the same command goes on. Then read `mat/pages.md` and look at `look/pages_*.jpg` ("2/2 marked" proves nothing, the picture does). A wall, an empty page, another article: another outlet with the same fact, `material.py pages input/FACTS.md --more "ADDRESS ; words"`; `--again NAME` for one that is there.
2. `captures/NAME.txt` is the exact text of each page. Tell the lead at once which quote of the script reads differently.
3. When the plan is there: `python "$S"/material.py crops build/plan.json`, look at `look/crops_*.jpg`: the red boxes lie on the right words and end where the phrase ends, no line is doubled or cut, no button, advert or black box in the piece. Then `--only IDS` for the wrong ones. Nobody crops by hand.

## PHOTOS
1. `photos/wants.txt`, one line each: `name | words, or the address of a picture, a page or a Commons `File:` page | the line it serves`; lines with one name share a sheet. **First the pictures inside the read articles**: they show the very thing.
2. `python "$S"/material.py photos photos/wants.txt`, look at the lettered sheets, then `--take "name=B other=C+"` (`+` = also cut out). `EMPTY`: do what it says. Logos: `source.py real`. The right person: the name on the page, never a guess from a face.
3. `material.py still CLIP@SECONDS`: a sharp still. `material.py straight PICTURE "x,y x,y x,y x,y"`: a sign or screen from the front.
4. Posts: `material.py posts --pages --account NAME --about WORD --from 201707 --to 201809`. Read each one. A grey head = an empty account: the real picture, or none. A post without numbers is shown without numbers.

## SOUND
1. `python "$S"/sounds.py names` lists what the kit and the skill have. Then read the script: what does the eye see that has no sound there? `sounds.py want "trap_snap | a mousetrap snaps | 0.4 | mouse trap" ...`, all in one call. Writers use the names at once.
2. `sounds.py find`, look at `look/sounds_*.jpg`, then `sounds.py make "trap_snap = ID 1.02-1.42" ...` and look at `look/sounds_made.jpg`. Nothing fits: other words once, then the nearest sound of the kit.

Music as `python "$S"/run.py music --dir .` says: none, the user's own tracks, or 2 or 3 pieces of `{{STYLE}}/music/` with their lines of `LICENCES.md`. A kit without that folder: `python "$S"/mix_audio.py music TRACKS --ref ...`, and what you find goes into the kit's folder.

## Stop
- **Two searches for one thing, then stop**: `MISSING scene: what I tried, the nearest thing I have` into `mat/missing.md`; the lead gives the line another device.
- What the plan needs plus one in five, not more. `ALREADY SERVES` behind an order: another video.
- A site that answers 403 or 429 is left alone. No program of your own that fetches, crops or makes sheets: say what the commands cannot do. Every file has its line in `mat/` with address, seconds and what is really seen (downloads: `mat/footage.md`).
- Minute 25: hand over what is there. One of you stays for the writers' wishes.

Hand back at most 5 lines: what is there, what is weak, what is missing. Never message "main": hand back, or write files.
