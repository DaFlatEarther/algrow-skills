# Step 6: deliver

**Goal.** The user gets a film they can publish, knows what it owes to others, and knows what is not perfect.

**You need** the reviewed `out/final.mp4`. Run the commands from the film's job folder. `S="<skill_dir>/scripts"`.

**You leave behind** the film, its credits, the style, a report. `run.py` checks: `deliver`, then `finish` checks
everything.

## Actions

1. **Complete `CREDITS.md`**, the full list: one line per asset with author, source page and licence, music
   and sound effects included. Remove local paths; those stay in
   `ASSETS.md`. The user does not paste this list: `finish` makes the short text for the video's description out of it, `out/DESCRIPTION.txt`. Material used as short excerpts for commentary is listed as such: whether that use is fair where the
   film is published is the user's decision, so say it once.
2. **Make the copies**: `python "$S"/copies.py out/final.mp4` writes a 1080p file and a small one under 10 MB, and checks length, sound and size (1 to 2 minutes).
   Over 3 minutes of film the small one is an excerpt of 30 seconds: name its best scenes, `--from 157.9-167.5,371.5-383.7` (it moves each piece to the ends of its sentences).
   **Look at the file as the user will receive it**: `out/final.mp4` opens, has the right size, length and sound, and its
   last second is as planned. Listen to it once from start to end. Two sound rules hold for every film:
   - **Voice on top**: at every moment the voice is clearly louder than music and effects together. Check:
     `python "$S"/mix_audio.py check build/stems` prints PASS. It names the seconds that fail.
   - **Music that carries**: each track runs under the voice without holes and sounds like the channel's own bed. Check:
     `python "$S"/mix_audio.py music TRACKS --ref "../<slug>-pack/reap/sweep/*.mp4"` prints FITS for each track used; then your ear decides.

   Both belong before the final render, not after: choose the music, mix, pass the voice check, then render. A FAIL found here
   means a new mix and a new finish.
3. **Close the job:**
   ```bash
   python "$S"/run.py finish --dir .
   ```
   If it refuses, do the step it names. Skip a check only with the user's own words.
   It writes **`out/DESCRIPTION.txt`**: the tracks that are really in the mix, then the effects, pictures, clips and maps whose licence asks for a credit
   (CC BY, CC BY-SA, OpenStreetMap; CC0 needs none). **Put this text into the message that hands over the film**, ready to copy, and say that it has to go into the
   description. It is written new at every finish; an edited one is kept as `DESCRIPTION.old.txt`. The lines under it are for you: a picture without a
   name, a licence to read, a text longer than a description holds.
   A track without author, address or licence, or with one that forbids a monetised video (NC, ND, personal use), stops the finish: take another one and mix again.
   The user's own tracks count under their own licence: no credit is made up for them.
   Was nobody there to say whether they want music? The report starts with that line: repeat it to the user.
   A film with people made in code: say in the message that people, places and jokes are the user's own, and what is simpler than the channel's animation.
4. **Finish `TIMES.md`**: how long each step took, and what was left out for lack of time.
5. **If you rented a render host, stop it** (`python "$S"/pod_pipeline.py down --state <slug>`), and confirm it is gone.
6. **Keep the pack.** `run.py finish` writes the film into the kit (`films.json`) with the effects made for it. They join the kit with
   `run.py more --dir KIT --effects F2:d07`, after the same proof as the others and the blind review of [new effects](../references/new-effects.md); nobody writes them into `style.json` by hand.
   After the second film `finish` tells you to ask the user whether they want more effects of the channel. If a device turned out not to
   fit a kind of line or footage, write that in its `not_when`; if you decided against one entirely, add it to
   `blocked_devices` in `style.json` with the reason. The next film then starts from what this one taught.

## A page that shows the style (brand kit), when asked

It is the kit **of the channel** first: every effect found in its videos, by kind, each with a short silent extract that opens the original at that
second, in how many of the videos it was seen, and whether we have rebuilt it; then its colours, type, pace and sound. Our own film comes on the
same page as one player that plays the whole film from start to end, with sound, and the effects that open it at their moment. Extracts belong to
the channel: credit them, keep the page out of search engines, and say so to the user before it goes online.

A preview made of extracts has joins of its own: say so when you send it, or the user takes them for cuts of the film.

## The report

Short, and honest before flattering:

- where the film, the credits and the pack are, and the text of `out/DESCRIPTION.txt` ready to copy;
- what matches the reference, with a few numbers (pace, share of footage and graphics, how many different devices out of
  how many in the pack);
- what is a substitute and what could not be done with the tools at hand;
- what you know is not perfect, with the time in the film;
- how long it took and, for a rented host, what it cost;
- the checklist printed by `run.py finish`.

If something was not checked, say so. A fault the user finds in a film reported as clean costs more trust than the same
fault announced.

## Done when

`run.py finish --dir .` prints FINISHED and the report is sent. Publishing or sending the film to anyone else is the
user's step, unless they asked you to do it.
