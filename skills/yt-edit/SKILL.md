---
name: yt-edit
description: Tighten a raw talking-head recording. Cuts dead air, filler and retakes as jump cuts on the timeline (or gives the list of cuts with timecodes when asked), and says how much shorter it got. Use for "edit this", "cut the dead space", "tighten this video", "I rambled", or any request to shorten footage of someone talking.
---

# Talking-Head Tighten

A recording of someone talking, made tighter without making it sound rushed. The cut is done in Video Studio;
the user watches it in the preview and can undo any part.

## Talking to the user
- Plain, short, friendly. No tool names or file paths.
- No question round unless there is no recording. Default tightness is normal; say it in one line.

## What the user's message means
| They write | It means |
|---|---|
| a video file of them talking | cut it (below) |
| "just the list", "don't touch my video", "I edit in my own editor" | the cut list only (below, "The list") |
| "tighter", "faster" / "it sounds rushed", "leave more air" | cut again with tight / loose |
| "keep the ums", "don't cut my restarts" | cut again with fillers off |
| a YouTube link of their own video | `download_video` (Algrow, deferred: ToolSearch) if they want it re-cut; otherwise ask for the file |

## The flow
1. `studio_new` with a clear name and the recording's own shape. Then `studio_talking_head` with `src`: one call
   transcribes it, cuts silences, fillers (um / uh, a set-off "like" / "you know") and false starts as jump
   cuts on the camera track, changes the zoom at every cut (centred on the face), adds punch-ins on stressed
   words, captions, and empty b-roll slots where names are said. Turn off what they didn't ask for
   (`captions: false`, `punchins: false`, `broll: false`) when the request is only "cut the dead space".
2. Tightness: `tight` leaves 0.15 s of pause, `normal` 0.25 s (default), `loose` 0.45 s. The pause is always
   trimmed from the MIDDLE so both sides keep a breath: cutting flush against speech is what makes a tightened
   take sound gasping.
3. Check it: `studio_read` (what was cut and the new length), `studio_look` at a few cuts, and watch for:
   - a silent stretch that is content (a demo, a reveal, a reaction, a product shot). The cut measures SPEECH,
     so a 40% cut on a video with a long silent demo is wrong. `studio_analyze_media` on the source shows the
     silent stretches; restore any that show something (studio_edit), or cut again with `keep: true` after
     their own deletions.
   - a retake that kept the worse take: the restart check compares a sentence with the last thing that was
     actually SPEECH, not the cue right before it, because most retakes have an "um" between the two attempts.
     If the first try was the better one, swap them by hand.
4. `studio_show` so they can watch it. Render (`studio_render`) only when they want the file.

What counts, for reference (the same rules the cut list uses):
- **DEAD**: a gap between spoken phrases longer than the pause floor (0.45 s in the original list; tight /
  normal / loose above), cut from its middle so half the floor is left on each side.
- **FILLER**: a phrase that is nothing but um, uh, er, ah, so, okay, right, yeah, like, anyway, basically,
  actually, "you know", "I mean", "let me see", "hold on" (with commas and dashes around them).
- **REPEAT**: a phrase whose first five words (letters only, lower case, at least three words) are the same as
  the last real speech before it: the earlier attempt is cut.

## The list (when they edit elsewhere)
Make the cut as above (captions, punch-ins and b-roll off), then build the list from `studio_read`: the camera
clips are the kept parts with their source in-points, so each gap between one clip's source end and the next
clip's source start is a cut. Label each one DEAD, FILLER or REPEAT from the rules above (`studio_find_words`
shows what was said there). One line per cut, `KIND start -> end length why` (source seconds, e.g.
`REPEAT 41.20 -> 43.05 1.85s restart of "so the first thing"`), then the totals from the tool's summary:
"N cuts, X s removed, Y s out (Z% shorter)". Say plainly that the percentage is of speech and to check it against
the footage before trusting the runtime.

## The gate
Nothing here publishes: this skill edits, the user publishes. End with what changed (length before and after)
and the question: **ship it, or change it?**
