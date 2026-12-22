# Step 6: deliver

**Goal.** The user gets a film they can publish, knows what it owes to others, and knows what is not perfect.

**You need** the reviewed `out/final.mp4`. Run the commands from the film's job folder. `S=<skill_dir>/scripts`.

**You leave behind** the film, its credits, the style, a report. `run.py` checks: `deliver`, then `finish` checks
everything.

## Actions

1. **Complete `CREDITS.md`** for the video description: one line per asset with author, source page and licence, music
   and sound effects included. CC BY and CC BY-SA material must be credited there. Remove local paths; those stay in
   `ASSETS.md`. Material used as short excerpts for commentary is listed as such: whether that use is fair where the
   film is published is the user's decision, so say it once.
2. **Look at the file as the user will receive it**: `out/final.mp4` opens, has the right size, length and sound, and its
   last second is as planned.
3. **Close the job:**
   ```bash
   python $S/run.py finish --dir .
   ```
   If it refuses, do the step it names. Skip a check only with the user's own words.
4. **Finish `TIMES.md`**: how long each step took, and what was left out for lack of time.
5. **If you rented a render host, stop it** (`python $S/pod_pipeline.py down --state <slug>`), and confirm it is gone.
6. **Keep the pack.** Devices derived for this film go into it with their usage entries. If a device turned out not to
   fit a kind of line or footage, write that in its `not_when`; if you decided against one entirely, add it to
   `blocked_devices` in `style.json` with the reason. The next film then starts from what this one taught.

## The report

Short, and honest before flattering:

- where the film, the credits and the pack are;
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
