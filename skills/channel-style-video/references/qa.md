# Quality loop: self-check -> second opinion -> fix -> MATCH CHECK vs the master -> render

The user can't send notes back, so this loop is the client. The bar: **zero big problems**, small ones only if they can't be
fixed in reasonable time (list them in the note).

## Round
1. `tools/sv qa pre` (renders ~100-140 check frames, no video; ~1-3 min) -> `qa/report.md`.
   FAIL = fix now (foreign text in the corner / bottom = watermark or burned-in subtitles in our footage -> crop the source
   (`crop`) or swap it; black frames = missing media; dead air; mix too loud / quiet).
2. Look yourself first: open `qa/side_*.jpg` (reference left | ours right) and `qa/ours_*.jpg`. Fix what you can already
   see is wrong (text cut off, captions over a title, wrong picture for the line, same clip twice, ugly crop) and rebuild.
3. Second opinion: `tools/sv review <round>`. It tries ChatGPT (Codex CLI, the user's ChatGPT plan), then a fresh Claude
   (Claude Code CLI, the user's Claude plan); both see ONLY the prompt + frames and write `qa/review_<round>.md`.
   - `REVIEWER=chatgpt` / `REVIEWER=claude-cli` -> read the answer.
   - `REVIEWER=self` -> nobody outside answered. If you can start a sub-agent, give it ONLY the one-line instruction the
     tool prints (no other context). If you can't, do the review yourself as a stranger: open the prompt + every image,
     answer in its format, save it, and be harsher than you want to be.
4. Apply the FIX PROMPT: each BIG problem -> fix in plan.json / style.json / sources (or explain in
   `qa/review_<round>_decisions.md` why it is wrong, e.g. the reviewer misread a frame - check the frame first).
   SMALL problems: fix the cheap ones. Rebuild (`tools/sv build`), then the next round.
5. Stop when the reviewer says `VERDICT: SHIP` with no BIG problems, or after 3 rounds (then the remaining BIG problems
   go at the top of the delivery note - never hide them).

Don't argue with the reviewer to get to SHIP; argue only with evidence (a frame, a measurement).

## Match check (ALWAYS - after the reviewer loop, before the final render)
The reviewer only sees our frames. This step puts OUR video next to the MASTER second by second, finds every
difference, and fixes it - the same way a human editor checks it. The user never sees a version that skipped this.
1. Draft render (half size, ~4x faster): `tools/sv render out/draft.mp4 --scale=0.5` (wait for "RENDERED").
2. `tools/sv match out/draft.mp4` (first 60 s side by side + every 15 s after; `--len 90` for long hooks). Open
   `qa/match/report.md`, EVERY `qa/match/sheet_*.jpg` and every `qa/match/trans_*.jpg`.
3. Write `qa/match_fixes.md`:
   ```
   ## What I did wrong            (numbered; each = the difference + evidence + the fix)
   1. <difference> - MASTER <s> vs OURS <s> (or the number from the report) -> FIX: <what you change>
   ## Checklist                   (copy the report's checklist; every line MATCH or FIX: ...)
   ## Can't fix (and why)         (e.g. copyrighted archive footage -> stills; needs the user's channel name)
   ```
   A filled-in example: references/match_example.md (Sleetly Canada, 5 wrong things found and fixed).
   Typical finds: sound effects the master doesn't use (report "graphics with a sound"), static maps / text cards
   (report "near-static stretches" - the master's maps animate: overlays `path` + `glow`, push), key lines not synced
   to the voice (`sync: true`) or missing the master's flash into them (trans strips), labels / era tags over the wrong
   kind of picture, graphics smaller than the master's (measure on the sheets), hook slower than the master's.
4. Fix every FIX the engine can do (a small new overlay is allowed, see SKILL.md), `tools/sv build`, check stills,
   draft render again, `tools/sv match` again. Target: near-static share within +0.10 of the master, cuts in the first
   30 s within ~25 %, sound effects only if the master has them, the master's flashes / dips copied, no fixable FIX
   left. Max 2 match rounds.
5. Final render (below). The notes file gets "Checked against the channel second by second - fixed: ..." and
   "Still different: ..." (from match_fixes.md); the delivery message names 2-3 of each.
A request after delivery like "compare it with the channel", "what's missing", "what did you do wrong", "fix it like
the reference": run steps 2-5 on the delivered MP4 (no draft needed), tell what was wrong + fixed, render
`<title> v2.mp4` (never overwrite).

## Render + final check
- `tools/sv render` (default `~/Desktop/<title>.mp4`; ~2x real time on an M-series Mac: a 10-min video ≈ 20 min).
  Run it in the background and wait for it; the log is `logs/render.log`.
- `tools/sv qa post ~/Desktop/<title>.mp4` -> length, size, audio track, unexpected black, frozen video,
  loudness. A FAIL -> fix, rebuild, re-render. Then extract 6 frames from the MP4 (ffmpeg -ss) and look at them: the
  render can differ from stills only if something broke, so a glance is enough.

## Typical big problems (check these yourself every time)
- Text cut off at the frame edge, overlapping another text, unreadable on a bright picture (add stroke / shadow / box
  as the channel does), captions on top of a title or headline card.
- A watermark, TV logo or someone else's subtitles in our footage.
- Pictures that don't match the words (a car while talking about a ship), the same clip twice, a frozen clip end.
- The hook is slower / emptier than the channel's; long static stretches in the body.
- Music louder than the voice, music stopping abruptly, silence that isn't intended, a sound effect on every cut when the
  channel has none (or none when the channel is full of them).
- The look doesn't read as the channel at a glance (caption font / colours / position, framing, colour grade).
