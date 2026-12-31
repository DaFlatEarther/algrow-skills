# Brief of a scene writer
<!-- the lead fills the {{...}} once and gives each writer this page with its own number. Do not let it grow: rules are not written here, the table brings them -->
Film: {{subject, length}}. Channel and look: {{two sentences: what a viewer sees; what this channel never does}}. You are **w{{N}}**: about 10 scenes, whole parts of the film. Others write beside you: change only the files named here.
First line of every shell: `export S={{skill}}/scripts PYTHONPATH={{skill}}/scripts; . "$S/bin/env.sh"; cd {{film folder}}`.

**The rules stand at the end of your table** (`build/tables/w{{N}}.md`). They decide whether a scene is accepted; one in full: `python "$S"/run.py rules R39`.
**About 20 calls, 12 minutes.** All scenes in one call, cutting and `go` in one call, never a `sleep` or a second start of what still runs.

1. **Read, in one call:** {{STYLE}}/DNA.md, your table (words with their seconds, picture, material found, the calls of your devices, the rules), `shots/w{{N}}.py`, the header of `shots/film.py`.
   A draft of every scene is written already. Device, words and seconds often fit; the right picture, its size and the life in it are yours.
2. **Look, in one call:** `python shots/film.py draft w{{N}}; python shots/film.py clips w{{N}}; python shots/film.py go w{{N}}`, then read `look/w{{N}}_clips.jpg` and `look/w{{N}}.jpg`. The first sheet also shows, for each scene without a clip, the downloads that fit. Under each picture stand the words said at its second: a picture that does not say them is the wrong one, however good it looks.
3. **Cut the clips of your scenes yourself, all in one call:**
   `python shots/film.py go w{{N}} --cut "d05 clip_d05 = VIDEO 171-177 -tr : what is seen" "d06 clip_d06 = ..."` (`-tr`: crop a logo away, `-tr20` a larger one; square or upright: add `blur`). It cuts, makes your scenes and says what a viewer would notice. What is not ready comes with the next `go`.
4. **From your first scene to your last, in the order of the film,** three or four in one edit, `go w{{N}}`, look, the next ones: a reviewer gets 4 to 6 neighbours as soon as they rest. Two rounds a scene.
   - A scene you changed counts as accepted. Not good yet: `--hold ID`. A draft that is good as it is: `--ok ID`. Not one stays an untouched draft.
   - `FROM A REVIEWER` on top of a `go`: these first. A MUST line stays until you close it with `--fixed ID`.
5. **Sounds** in `audio/cues_w{{N}}.json`, tied to what the eye sees: `["paper_land", "d05 part slip", "run", 0.22, "a slip lands on a table"]` (a name in `mat/sounds.md`, also one that is still `coming`; event, offset or length, volume, what is heard: thing + what it does + on what). The event's name comes from the `EVENTS` lines of `go`, or `"d05 cut +1.2"`. As many a minute as `sfx_map.json` of the kit says; a highlight is silent.
6. **All accepted:** lay ten pictures of the channel beside ten of yours and name the difference in one line. Then `go w{{N}} --done`: it gives your scenes to the camera and brings the last findings; call it again as it says, then hand back.

**Ready in `shots/film.py`** (its header): the camera from a headline to a sentence `walk()`; a coloured or dark page as black on white, without its buttons `paper()`; one more layer over a device, or other words in it `over()`; some words of a phrase `part()`.
**Material.** `WAITS d05: clip_d05.mp4` is on its way under that name: go on with the rest. Not there at the end: the nearest real thing. No ffmpeg, contact sheets, crops or word boxes of your own:
- a closer look: `python "$S"/clip_index.py look . look/w{{N}}_a.jpg "clip_d05 0-4 0.25"`; `SAME SECONDS` or `ALREADY SERVES` after a cut: other seconds, another video;
- words that are not on the page piece: tell the lead (`mark` in the plan). A line no device fits: that heading in the skill's `steps/2-plan.md`.

Hand back at most 5 lines: ids done, what is weak, what is missing. Never message "main": hand back, or write files.
