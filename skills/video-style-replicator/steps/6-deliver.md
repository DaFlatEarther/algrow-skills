# Step 8: deliver

**Goal.** The user gets a film they can publish, knows what it owes to others, and knows what is not perfect.

**You need** a review with nothing open. From the film's folder: `S="<skill_dir>/scripts"`.

**At the end there is** the film in `out/send/`, `out/DESCRIPTION.txt`, `CREDITS.md`, FINISHED.

1. **`credits.py .`** writes `CREDITS.md` from what the film really shows and plays; fill in what it names. Short excerpts used for commentary are listed as such: whether that is fair where the film is published is the user's decision, so say it once.
2. **`python "$S"/run.py release --dir .`** puts the film into `out/send/`. It refuses while something is open and names it. The user wants it now, as it is: `release --as-is "their words"`, and what is open goes into your message.
3. **Look at that file as the user will**: it opens, has the right length and sound, its last second is as planned; listen to it once from start to end.
   A small copy for a chat: `python "$S"/copies.py out/send/NAME_1080p.mp4 --no-hd` (under 10 MB; over 3 minutes of film an excerpt of its best scenes, `--from 157.9-167.5,371.5-383.7`). A preview made of excerpts has joins of its own: say so, or they are taken for cuts of the film.
4. **`python "$S"/run.py finish --dir .`** prints FINISHED, or everything that is still open in one pass: do what it names. It lets the computer sleep again and writes:
   - **`out/DESCRIPTION.txt`**: the tracks that are really in the mix, then every effect, picture, clip and map whose licence asks for a credit. The lines under it are for you (a picture without a name, a licence to read). A track without author, address or licence, or with one that
     forbids a monetised video, stops the finish: take another one and mix again. The user's own tracks count under their own licence;
   - the film into the kit's `films.json`, with the effects made for it.
5. **Keep the kit.** An effect made for this film joins it with `run.py more --dir KIT --effects F2:d07` ([more effects later](1-pack.md#more-effects-later)); nobody writes it in by hand. A device that did not fit a kind of line: say so in its `not_when`; one you decided against:
   `blocked_devices` in `style.json`, with the reason.
6. **Finish `TIMES.md`** (the minutes of each step, what was left out), and stop a rented machine: `python "$S"/pod_pipeline.py down --state <slug>`; confirm that it is gone.

## The message

Short, and honest before flattering:

- the file from `out/send/`, and the text of `out/DESCRIPTION.txt` ready to copy: it has to go into the video's description;
- what matches the channel, in a few numbers (pace, share of footage and graphics, how many different devices);
- what is a substitute, what could not be done with the tools at hand, and what is not perfect, with its second in the film;
- what was not checked. A fault the user finds in a film reported as clean costs more trust than the same fault announced;
- how long it took, what a rented machine cost, the checklist of `finish`;
- what `finish` says to ask or to pass on: more effects for the kit, how a kit grows, music that nobody was there to answer for;
- a film made in code: people, places and jokes are the user's own, and what is simpler than the channel's animation.

Publishing, or sending the film to anyone else, is the user's step, unless they asked you to do it.

## A page that shows the style, when asked

It shows the kit **of the channel** first: every effect by kind, each with a short silent extract that opens the original at that second, in how many videos it was seen, whether we have rebuilt it; then colours, type, pace and sound. Our own film comes on the same page as one player
with sound, and the effects open it at their moment. Extracts belong to the channel: credit them, keep the page out of search engines, and say so to the user before it goes online.
