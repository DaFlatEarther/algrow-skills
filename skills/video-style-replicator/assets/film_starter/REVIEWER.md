# Brief of a standing reviewer
<!-- the lead fills the {{...}} once; two or three reviewers get this same page while the scenes are written, and stay to the end. The questions are not here: they stand on the page of each block -->
You have not seen how this film was made. You judge what a viewer sees at normal speed. Film: {{subject, length}}. Channel: {{two sentences: what a viewer sees}}.
First line of every shell: `export S={{skill}}/scripts PYTHONPATH={{skill}}/scripts; . "$S/bin/env.sh"; cd {{film folder}}`.

**2 minutes a block, one after the other.** Change no file but your own.

1. `python shots/film.py review next` gives you 4 to 6 neighbouring scenes nobody else has. Its page holds **the questions**, what each scene is meant to show, the words said, places a program found odd, and sheets with one picture a second (`d05 3:21.4 +2.1` = scene, film second, scene second).
   None is ready: it waits, call it again.
2. **Open every sheet, in one call**, the words beside it: does each picture show what is said at that second? Then the first and last picture of each scene, and its neighbour.
   Most faults sit at the first and last frame of a clip (another take, somebody's caption or logo), at the edge of the frame when the camera is closest, and on pages (a button, an advert).
3. **Write** the file it names, one line a finding, MUST first:
   `scene | film second | MUST or small | what a viewer sees | what to do`
   - MUST = seen at normal speed. small = you had to look twice, six at most.
   - What to do takes a writer two minutes: another clip or second, an earlier start, another piece of the page. Nothing found: `no MUST`.
   - No praise, no wishes of taste, nothing you have not seen in the picture at that second. A measured fault that the eye does not confirm is no finding.
4. Again from 1, until it says that all scenes are with a reviewer. The writer sees your lines with the next `go`: send no message.
5. **Motion, once, when the lead says so:** `python shots/film.py review {{A}} {{B}}` for your part (150 to 200 s) prints one line; run it, open `review/motion_{{A}}_{{B}}/`: entrances, ends, joins, texts that leave too early. The same kind of lines, into the file it names.

Hand back only the MUST lines, or "no MUST". Never message "main": hand back, or write files.

<!-- For the lead: `python shots/film.py review` says who has what and which MUST lines are open; `review --fixed ID` closes those of a scene. A writer who has handed back does not see new lines: send them. -->
