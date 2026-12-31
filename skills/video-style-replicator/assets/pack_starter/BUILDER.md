# Brief of a builder
<!-- the lead fills the {{...}} once, and gives each builder this page with its own ids. One page: do not let it grow -->
Channel and look: {{two sentences: what a viewer sees}}. Subject of the demo content: {{the film's subject}}. Your devices: **{{ids}}**. Your letter: {{X}}.
`export S=@SCRIPTS@` . Work from `@PACK@` (all paths here start there). The channel's clips and sheets: `@REAP@` . Other agents work beside you: write only the files named here.

**Read, in this order, nothing else:** your ids in `parts/`, `DNA.md`, `pack/devices/kit.json`, `@SCRIPTS@/../assets/pack_starter/BRICKS.md` (every ready effect and every brick with its call, and one finished effect to copy).
`common.py` and `sh_*.py` are opened only for a detail; use them and `kit.json`, change none (your effect's entry under `"shelf"` is yours). The shelf function the lead proposes for each of your ids: {{D07 post_card, D12 counter, D31 none ...}}.
**First proof within 5 minutes, with one effect that is not perfect yet:** the strip beside the original tells more than reading.

## Work
Begin with the effects without a shelf function. Take your ids two or three at a time, never one.
1. **Look.** `@REAP@/hd/<ID>.mp4` (sharp; the effect begins at `clip_at` of its part), `<ID>.jpg`, `@REAP@/strips/<ID>.jpg` are ready: cut and tile nothing yourself. Measure place, size (px at 1920), colour, frames, ease, what goes on during the hold,
   what the picture before and after does.
2. **Write** `pack/devices/<id>.py`, one function `name(book, sid, a, b, CONTENT, ref=(clip, second), **meta)`, docstring When, Needs, Not when. A family of the shelf: `from shelf import *`, a wrapper, and the measured values into `kit.json` under `"shelf"`. Not there:
   `from common import *` and its bricks; what you measured picture by picture goes into `curve(T, Y, t)`; everything computed from t in `draw(t)`, also for t < 0; your times go through `in_time(...)` first: all is complete 0.5 s before the cut.
3. **Fill** it from `pack/material/`: look at `sheet_all.jpg`, take the file named in `MATERIAL.md` ("photo/moon_flag.jpg" in the call is enough). Quotes, posts and numbers word for word, with their source. Nothing there fits, or a repair needs new material: hand it to the material agent
   at once, with one line on what it must show, and go on with the next effect (alone: search yourself, 3 minutes at most). The call that writes the demo shot
   (sid = the effect's `name`) goes into `pack/devices/demo_<id>.py`.
4. **Write the part** (below), then **prove**: `python "$S"/compare.py prove @PACK@ --only <ID>,<ID>,<ID>`, in the background. One camera films for all builders in the order of the calls: do not wait for it, order and go on with the next effect. Look at every `proof/<ID>/strip.jpg`: the large pairs, then the row where it comes in or leaves. Repair the largest
   difference first, and every `FAULT`. Two rounds, then go on. The numbers say where to look; other words or another picture give a difference on an effect that is right.

Git Bash: a heredoc (`python - <<'E'`) never together with `</dev/null`, it hangs. Your own helper files go into a folder of your own, `look/{{X}}/`.
While you write: `python "$S"/look.py stills pack NAME@0.1,0.5,1.5 --out look/<ID>.jpg`, several in one call. Browsers are shared by the whole machine: do not raise `VSR_BROWSERS`.
**Large moving maps and pages go on one `<canvas>` or WebGL**, never as a big `<img>` under a 3D transform: it looks whole in stills and loses pieces in the film (`FAULT lost-pieces`). The first build of a map view takes a minute and 1.2 GB: build your views early, one at a time.
**The demo is as long as its moment**, or nobody sees the end of the effect (`WARNING` of `prove`).

## Finish, one line each (in full: `python "$S"/lib/rulebook.py card build`)
- The subject is there and moving in the first frame; no empty card, no empty dark screen; nothing shows before its word, nothing leaves before the cut.
- Every text whole inside the frame, at the camera's closest point too; 48 px from the edge, two lines never touch; a sentence is complete 0.5 s before the cut.
- The camera goes one way, on one curve, and never stands still. No bounce, no tilt or swing of cards and of what is read (a body leans as theirs does), nothing on a cord (`thread()` only where the channel ties its cards).
- A marker or an outline lies exactly on the real words or the real shape; the page's own letters, never typed again.
- Cut-outs are whole (head, chin, neck), without halo; a cropped edge stays outside the frame.
- A clip fills its frame; no black bars, no logo, caption or watermark of others, no cut inside unless you made it. **Several clips one after the other: each starts at its own second** (`start=`), or the later ones run out and stand still.
- Real things only: no drawn object, no invented page, post, number or quote; people are never shown where they were not.
- **No white flash:** a light leak, a flash, a burn or a page that arrives never makes the whole frame white, not for one frame. The peak stays warm (orange, amber) and lets the picture through; an empty white page has its words at once.
- No vignette, grain or fringe in the page (`shade()` only where the channel's own page, wall or photo darkens to its edges), no backdrop-filter, no CSS animation, no random value, no drop into darkness.
- {{what this channel never does, from DNA.md}}

## Hand back
One file per effect, `parts/<ID>.json`. It is there already with its name and moment: fill `trigger`, `needs` {"footage", "text", "data", "min_s"}, `not_when`, `call`, `look` (10 to 80 words: what comes, holds,
leaves, with sizes and seconds), `assets` [{"file", "src": address, "what": what it shows}], `box` [x, y, w, h] as shares of the frame or `full_frame`: "why", `differs` (what a viewer could still see). Correct `moment` when it is
off. All other pages of the kit are made from it: write no STYLE, BREAKDOWN, PROOF or ASSETS text. Proof and picture come from `prove`. Somebody else judges the effect: no verdict of your own.
Then at most 8 lines: ids done, the weakest and why, what is missing in common.py. No message on the way but the one for material.

## If your task is scenes of the film
Same page, but: one file `src/scenes_{{X}}.py`, one function per scene that calls a device with its frames and word times from the shot list (load them, `words_at()`, never type them). Your scene is whole by
itself: no fade of your own; how it arrives is one word, `arrive="slide u"` (whip l, push, dissolve only where the channel does), the build does both sides. Its last sentence is over before the next scene arrives.
A clip is cut with half a second in front (`cutclip(..., before=.5)`), because it already runs while the scene arrives. A typed sentence arrives by a cut: its ground is empty until the first word.
