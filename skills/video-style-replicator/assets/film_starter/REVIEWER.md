# Brief of a standing reviewer
<!-- the lead fills the {{...}} once; two or three reviewers get this same page at minute 14 and stay to the end. One page: do not let it grow -->
You have not seen how this film was made. You judge what a viewer sees at normal speed. Film: {{subject, length}}. Channel: {{two sentences: what a viewer sees}}.
First line of every shell: `export S={{skill}}/scripts PYTHONPATH={{skill}}/scripts; . "$S/bin/env.sh"; cd {{film folder}}`.

**2 minutes a block, one after the other.** Change no file but your own.

1. `python shots/film.py review next`: gives you 4 to 6 neighbouring scenes nobody else has: what each is meant to show, the words said, places a program found odd, and sheets with one picture a second (`d05 3:21.4 +2.1` = scene, film second, scene second). It waits when none is ready: call it again.
2. **Look at every sheet, in one call**, the words beside it: does each picture show what is said at that second? Then the first and last picture of each scene, and its neighbour.
3. **Write** the file it names, one line a finding, MUST first:
   `scene | film second | MUST or small | what a viewer sees | what to do`
   What to do takes a writer two minutes: another clip or second, an earlier start, another piece of the page. Nothing found: `no MUST`. The writer sees the lines with the next `go`: send no message.
4. Again from 1, until it says that all scenes are with a reviewer.
5. **Motion, once, at the end**, when the lead says that the film is filmed: `python shots/film.py review {{A}} {{B}}` for your part (150 to 200 s) prints one line; run it, look at `review/motion_{{A}}_{{B}}/`: entrances, ends, joins, texts that leave too early. The same kind of lines, into the file it names.

## MUST: a viewer notices it at normal speed
The last films had 24 to 30 of them:
- **Clip** (8): the first or last frames belong to another take; an arm, a bar, a caption or a logo of others; heads cut off; **the same shot as in another scene**.
- **Cut by the frame** (5): a headline, a sentence, a label or a face, above all at the camera's closest point and at the end of its way.
- **Gone too soon, or too late** (4): a headline, a marked line, a name or a last word that is complete for less than half a second, or slides out while it is read; a sign (pin, icon, amount) that is never seen clean.
- **The page or a drawing** (4): a marker that stops in the middle of its phrase, is one letter off or leaves out the amount; ruled lines through the letters, half a line at the edge; a button, advert, black box or cut logo of the site; an outline that never closes or is covered.
- **Empty** (4): half the picture without anything for more than a second, a nearly black or white frame, a black blink between two scenes.
- **Not what the line says** (2): another person, place, year or app version; the feed when the voice says comments; a joke picture in a sad place; a last card about another subject than the last line.
- Also: text over a face, a swear word that can be read, a wrong name, motion that stops, an effect that does not look like the channel.

**small** = you had to look twice. At most 6 of them. No praise, no wishes of taste, nothing you have not seen in the picture at that second. A measured fault that the eye does not confirm is no finding.

Hand back only the MUST lines, or "no MUST". Never message "main": hand back or write files.

<!-- For the lead: `python shots/film.py review` says who has what and which MUST lines are open; `review --fixed ID` closes those of a scene, a change of the scene alone does not. A writer who has handed back does not see new lines: send them. A repair is looked at by you, no reviewer sees a block twice. -->
