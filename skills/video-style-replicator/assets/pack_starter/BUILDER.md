# Brief of a builder
<!-- the lead fills the {{...}} once, and gives each builder this page with its own ids. One page: do not let it grow -->
Channel and look: {{two sentences: what a viewer sees}}. Subject of the demo content: {{the film's subject}}. Your devices: **{{ids}}**. Your letter: {{X}}.
`export S=@SCRIPTS@` . Work from `@PACK@` (all paths here start there). The channel's clips and sheets: `@REAP@` . Other agents work beside you: write only the files named here.

**Read, in this order:** your ids in `style.json`, `DNA.md`, `pack/devices/common.py` (its header; use it, do not change it, its values are in `kit.json`), sections 3 and 4 of the skill's
`steps/1-pack.md`, the header of `$S/shotbook.py`. Material that is there already: {{lists of footage, photos, captures, with their folders}}.

## Work
1. Look at 2 or 3 real moments of the device, 10 to 15 pictures a second, from a full second before it begins until after it has left. Measure place, size (px at 1920), colour, frames, ease,
   what goes on during the hold, what the picture before and after does.
2. Write `pack/devices/<id>.py`: `from common import *`, one function `name(book, sid, a, b, CONTENT, ref=(clip, second), **meta)`. Content comes in as arguments; sizes, colours, timing stay inside.
   Everything is computed from t in `draw(t)`, also for t < 0. The docstring says When, Needs, Not when. Start from the nearest of the five devices of `common.py`.
3. Fill it with real material of the subject, copied to `pack/assets/<ID>_name.ext` (clips H.264, 0.5 s more in front than you show). Nothing that fits: next device first, then search. The call that
   writes the demo shot (sid = the device's `name`) stays in `pack/devices/demo_{{X}}.py`.
4. Prove it (below), repair the largest difference first. Two rounds, then stop. A number outside its limit that you believe is right: leave it and say so, the reviewer decides.

## How to look
- `python $S/look.py stills pack NAME@0.1,0.5,1.5 --out look/<ID>.jpg` while you write; several devices in one call.
- `(cd .. && python $S/compare.py prove style --only <ID>,<ID>)` films your devices and measures them on their `moment` and `box`, which you write in `parts/<ID>.json` first. Then `python $S/look.py strips --pair REF.mp4@T proof/<ID>/ours/clip.mp4@0 <ID> --seconds 3 --fps 10 --out look/<ID>_strip.jpg`, in the background.
- See the entrance, the hold and the exit. In this order: what comes first and last, how long, how big, what shows through what.
- Browsers are shared by the whole machine: do not raise `VSR_BROWSERS`, put your devices in one call.

## Finish, one line each (whole text: SKILL.md)
- The subject is there and moving in the first frame; no empty card, no empty dark screen; nothing shows before its word, nothing leaves before the cut.
- Every text whole inside the frame, at the camera's closest point too; 48 px from the edge, two lines never touch; a sentence is complete 0.5 s before the cut.
- The camera goes one way, on one curve, and never stands still. No bounce, no tilt or swing of cards, nothing on a cord.
- A marker or an outline lies exactly on the real words or the real shape; the page's own letters, never typed again.
- Cut-outs are whole (head, chin, neck), without halo; a cropped edge stays outside the frame.
- A clip fills its frame; no black bars, no logo, caption or watermark of others, no cut inside unless you made it.
- Real things only: no drawn object, no invented page, post, number or quote; people are never shown where they were not.
- No vignette, grain or fringe in the page, no backdrop-filter, no CSS animation, no random value, no drop into darkness.
- {{what this channel never does, from DNA.md}}

## Hand back
`proof/<ID>/ours/clip.mp4`, `look/<ID>_strip.jpg`, `stills/<ID>.png` (settled, 1920x1080), `parts/<ID>.json` = {"id", "name", "moment", "box" or "full_frame", "trigger", "needs": {"footage", "text", "data", "min_s"}, "not_when", "call"},
`parts/<ID>.md` with the headings BREAKDOWN, STYLE, ASSETS (`- <ID>: real | address or file | what it shows`).
Then at most 8 lines: ids done, the weakest and why, what is missing in common.py. No message on the way.

## If your task is scenes of the film
Same page, but: one file `src/scenes_{{X}}.py`, one function per scene that calls a device with its frames and word times from the shot list (load them, `words_at()`, never type them). Your scene is whole by
itself: no fade of your own; how it arrives is one word, `arrive="slide u"` (whip l, push, dissolve only where the channel does), the build does both sides. Its last sentence is over before the next scene arrives.
A clip is cut with half a second in front (`cutclip(..., before=.5)`), because it already runs while the scene arrives. A typed sentence arrives by a cut: its ground is empty until the first word.
