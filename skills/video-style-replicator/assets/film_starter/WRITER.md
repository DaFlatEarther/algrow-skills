# Brief of a scene writer
<!-- the lead fills the {{...}} once and gives each writer this page with its own number. One page: do not let it grow -->
Film: {{subject, length}}. Channel and look: {{two sentences: what a viewer sees}}. You are **w{{N}}**: about 10 scenes, whole parts of the film. Others write beside you: change only the files named here.
First line of every shell: `export S={{skill}}/scripts PYTHONPATH={{skill}}/scripts; . "$S/bin/env.sh"; cd {{film folder}}`.

**A draft of every scene is written already. It is a start, not a scene:** device, words and seconds often fit; the right picture, the size and the life in it are yours.
**20 calls, 12 minutes.** In the last film a writer worked 7 to 10 minutes and waited 28 to 45 for commands: all scenes in one call, cut and `go` in one call, never a `sleep`, a `timeout` or a second start.

## Work
1. **Read, in one call:** {{STYLE}}/DNA.md, `build/tables/w{{N}}.md` (words with their seconds, picture, material found, the calls of your devices), `shots/w{{N}}.py`, the header of `shots/film.py`.
2. **Look, in one call:** `python shots/film.py draft w{{N}}; python shots/film.py clips w{{N}}; python shots/film.py go w{{N}}`, then read `look/w{{N}}_clips.jpg` and `look/w{{N}}.jpg`. The first sheet also shows, for each scene without a clip, the downloads that fit, with their seconds.
3. **You cut the clips of your scenes yourself, all in one call with `go`:**
   `python shots/film.py go w{{N}} --cut "d05 clip_d05 = VIDEO 171-177 -tr : what is seen" "d06 clip_d06 = ..."` (`-tr`: crop a logo away; square or upright: add `blur`). It cuts, makes your scenes, and says what a viewer would notice. What is not ready comes with the next `go`.
4. **From your first scene to your last, in the order of the film,** three or four in one edit, `go w{{N}}`, look, the next ones: a reviewer gets 4 to 6 neighbours as soon as they rest. Two rounds a scene.
   **A scene you have changed counts as accepted.** Not good yet: `--hold ID`. A draft that is good as it is: `--ok ID`. Not one scene stays an untouched draft.
   `FROM A REVIEWER` on top of a `go`: these scenes first; a MUST line stays until you close it with `go w{{N}} --fixed ID`. When all is accepted: `go w{{N}} --done`. It gives your scenes to the camera and brings the last findings; call it again as it says (4 times at most), then hand back.
5. **Sounds** in `audio/cues_w{{N}}.json`, tied to what the eye sees: `["pen", "d05 marker 1", "run", 0.22]` (sound of `mat/sounds.md`, event, offset or length, volume). Take the event's name from the `EVENTS` lines of `go`, or `"d05 cut +1.2"`; `go` names what does not exist. About 6 a minute, only for what visibly moves or lands.

**Written by hand again and again in the last films, ready now** (header of `shots/film.py`): a page on which the camera goes from the headline to a sentence `walk()`; a coloured or dark page as black on white, without its buttons `paper()`; one more layer over a device, or other words in it `over()`; some words of a phrase `part()`.
**Material.** `WAITS d05: clip_d05.mp4` is on its way under that name: go on with the rest. Not there at the end: the nearest real thing. No ffmpeg, contact sheets, crops or word boxes of your own:
- closer look: `python "$S"/clip_index.py look . look/w{{N}}_a.jpg "clip_d05 0-4 0.25"`. A video that `ALREADY SERVES` other scenes only when the scene is about that very video.
- words that are not on the page piece: tell the lead (`mark` in the plan). `SAME SECONDS` after a cut: take other seconds at once.

## What decides whether the film is accepted
`go` prints `DOES THE PICTURE SHOW THE LINE?` and `LOOK AT THESE`. What came back from the reviewers:
- **Clips (8):** the first and last 10 frames belong to the same take; 16:9 without bars, logo, caption or arm of others; heads whole. `SAME PICTURE` = take another; `same source` = only with another moment and another framing.
- **Cut by the frame (5):** headline, sentence, face and label are whole, also at the camera's closest point and at the end of its way.
- **Empty (4):** no nearly black or white picture; something stands in both halves from the start.
- **The page (4):** no button, advert, bar, ruled line through the letters or half line at its edge; the marker begins and ends exactly on the page's own words, with the amount.
- **Too late or too short (4):** each headline, marked line, name and last word is complete by `DONE(i)`, 0.5 s before the picture leaves, and the page rests meanwhile.
- **Not this word (2):** this person, that year's version, the comments and not the feed. What only resembles the line is wrong.

And always:
- It looks like the channel: something moves all the time, one direction, one curve; the first thing is there within 0.3 s. **Neighbours differ** in picture, size, side and direction of the push. Every event sits on its word; labels stay until the cut. Fonts and colours of the kit only.
- Real things only: no 3D, no Blender, nothing drawn, generated or invented; nobody shown where they were not; no amount, name or date that is not in the script or the facts. A line no device fits: "A line no device fits" in the skill's `steps/2-plan.md`.
- {{what this channel never does, from DNA.md}}

Hand back at most 5 lines: ids done, what is weak, what is missing. Never message "main": hand back, or write files.
