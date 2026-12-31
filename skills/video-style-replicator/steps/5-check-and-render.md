# Steps 5 to 7: look, film, review

**Goal.** A film in which a viewer notices no fault and believes they are on the channel. Every fault is found where it is cheapest: on the pages before the camera, then once on the finished film.

**You need** written scenes, `audio/cues.json` and a mix that passed (step 4). From the film's folder: `S="<skill_dir>/scripts"`.

**At the end there is** a film in `out/held/`, nothing open in `review/`, and `run.py release` lets it go.

**A channel made in code**: the same four commands; behind them work its own tool and `drawn.py`. Look at every action as a strip ([drawn animation](../references/drawn-animation.md), 7). Its hero has another colour than the channel's on purpose; the fingerprint knows that.

## How the four commands work

They run every check by themselves, side by side, and print only what is wrong, grouped under its rule. The words of a rule: `run.py rules R39`. Everything a check said stands in `review/checks/`; one alone: `run.py check NAME`.

- **STOP** = somebody who only watches would see it. The next command does not start while one is open.
- **Hints** (`review/LOOK_HINTS.md`, `REVIEW_HINTS.md`) stop nothing; the reviewer sees them beside their scenes.
- Only what changed is measured again, so call the same command after every round of repairs.

**For every STOP, first the picture, then the decision.** Checks are sometimes wrong, and a repair of something that was right damages a good scene.

- It is a fault: repair the cause, in the device or in the way the scene is made, so that all scenes that share it are repaired at once. Five badly fitted boxes are one fault.
- It is none: one line in `review/DISMISSED.md` with the check, the scene or the second, the reason, and the picture you looked at. A line without a picture that is there does not count:
  `- text-cut c07: a street sign in the footage, not our title (look/c07.jpg)`
  A finding about the film as a whole (plan, materials, fingerprint ...) needs no picture: answer it as its line says, else with the check, some of its words in quotes, and why.
- It is true, but only another plan would repair it (fingerprint, materials, empty-share; never a fault in a scene): `- known-fault fingerprint long_world_pct: why`. `release` prints it for your message; it is not called false.
- What a row means, how it is repaired and when it is usually wrong: [findings](../references/finish-review.md); rows of the finished film: [the gate's rows](../references/editing-qa.md).

## 5. Look, before anything is filmed

```bash
python "$S"/run.py look --dir .
```

It books the scenes into one project and checks plan, materials, sources, pictures, the pages by every measured rule, text at the edges through the whole camera move, the kit, the share of empty ground, the pace, and sounds that rattle.

1. Repair all STOP lines in one go, call it again, until it says `LOOK: clean`.
2. **Then look yourself, once**, at the sheets it names: each scene at rest, and ten pictures of the channel beside ten of the film. Say the difference in one line, and repair it if a viewer would see it. Is it the same kind of picture, as full, at the same
   size? Does it suit its line? Has a new effect lost a part that the channel's moment has (the logo on the line, the label, the light)?
3. **The fresh reviewer, now.** The first clean look prints one sentence for them: give it to an agent that has built nothing here, and nothing else, no hint of what you suspect. They read every scene as stills and answer in `review/ANSWERS.md`; you do not write
   into it. Film meanwhile. What they find goes into one round of repairs, then `look` and `film` again: only those scenes. Alone: answer the page yourself, from the pictures, and say so in the report.
4. **Sort, never redo everything.** A scene that already looks good stays. After a correction lay old and new side by side and keep the better one.

## 6. Film

```bash
python "$S"/run.py film --dir .          # in the background
```

It asks for a clean look and a mix that passed, films what changed (the camera of step 4 has most of it), and joins look, fade and sound. The copy waits in `out/held/`: it is not to be shown yet.

- A file that did not load is named, with its scene: repair it, call it again; finished pieces are kept.
- Somebody works on this computer: `python "$S"/lib/priority.py power light`. One minute of film takes one to two minutes on a laptop with a graphics card.
- A scene that needs HyperFrames' own player, a render that fails, a rented machine: [render hosts](../references/render-hosts.md).

## 7. Review the film

```bash
python "$S"/run.py review --dir .
```

It reads the finished film: arrivals, boxes, camera stops, flashes, flicker, dark or doubled pictures, cuts, titles at phone size, levels, and the channel's fingerprint. Then it writes one page for somebody who built nothing.

1. **Yours:** open every sheet in `review/motion/` (one row per event, from 0.1 s before it to 1.1 s after). Does the thing arrive whole, does the box wait for its target, does the picture leave or is it cut off? Who can hear **watches it once at
   normal speed with sound**. Else open `review/heard.jpg`: is what is heard in its three pictures? And report that nobody has listened yet.
2. **The fresh reviewer's** second page, short: how every scene begins and ends, and whole what changed since the stills. Again the one sentence and nothing else.
3. Call `review` again: it takes the answers in and names what is open.

**One fix pass.** Put your findings, the reviewer's and the STOP lines on one list and group them by cause. One question decides: would somebody watching at normal speed notice? Repair the devices and scenes (one more clip: `source_queue.py cut`, step 3), then `look`, `film`, `review` again: only the changed scenes are filmed and measured,
and whatever looks different comes on a short page that asks only: gone, and nothing broken by it? The reviewer again. A MUST that you judge wrong after looking: `- no-fault c07: why (picture.jpg)` in `review/DISMISSED.md`.

`review` says when no reader is needed any more: stop there. Leave what is marked `small`. After the second reader true small ones may stay in three scenes, `- known-fault c07: what and why`; `release` prints it for your report. A fault that makes the film unfit (a black stretch, a missing sound, a scene that did not render) is always repaired.

**It passes every check and still does not feel like the channel?** The blind test and the comparison of the two cameras: [comparing](../references/comparing.md#a-whole-draft-against-the-channel).

**A preview** (a passage, test scenes) goes the same way before anybody sees it: one file per style, joined, with the voice and quiet music. Loose silent clips cannot be judged.

## Mistakes that really happen

- **Rendering to find faults of layout.** `look` finds them in a tenth of the time.
- **Repairing the flagged second instead of the cause.** The same fault stays in four other scenes.
- **Dismissing without looking.** The strip was a fault more than once although the line read like a false alarm.
- **Sending the file from `out/held/` or `out/final.mp4`** because it looks finished. It was not released.

**Done:** `review` says that nothing is open. Next: [deliver](6-deliver.md).
