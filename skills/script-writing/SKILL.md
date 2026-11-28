---
name: script-writing
description: Write, structure, review or fix a retention-focused YouTube script for any faceless or talking-head channel: hooks, segments, payoffs, setups, tension, mid-roll and end-screen calls to action. Use whenever a script, hook, segment, payoff or CTA is written, rewritten, tightened, critiqued or diagnosed for retention, and before a script is handed to the video pipeline; the rules and numbers are measured from a 7-video, 12,094-word corpus of a professional YouTube scriptwriter.
---

# Script Writing: the retention system

This skill writes the SCRIPT. It stops at a finished, ready-to-record script. Pictures, voice, edit and render
belong to `video-production-engine` (or the channel's style skill, such as `channel-style`); hand the finished
script to those and never choose footage in here.

Everything here was MEASURED from seven videos by George Blackman, a professional YouTube scriptwriter (12,094
words, 53:55 of published script). Provenance and raw numbers: `evidence.md`. Where a number appears, it is a
measurement, not an estimate. These numbers are the DEFAULT voice: when the video is for a channel with its own
voice (its rules in `studio_channel`, or a channel studied with `channel-style`), the channel's measured pace and
voice win, and the structure rules below still apply.

## Talking to the user
- Plain, short, friendly; the user's language; no jargon about "gates" unless they ask.
- **Ask for the angle before writing anything** (one question round): what the video really is, and a few things
  worth saying. Multiple choice with a recommended option first. When the user wants it done hands-off, pick the
  angle yourself, say it in one line, and go.
- Show work phase by phase (structure, then payoffs, then setups...), not one finished wall of text.

## The prime law: one job per pass
> A script dies when one pass is asked to do many jobs at once.

Writing a script means at the same time: interpreting notes, building structure, matching voice, holding the
through-line, and auditing stakes, hooks and curiosity gaps. All at once, the result is confidently mediocre: the
raw ingredients thrown in a tin with the oven blasted at 200°.

The same failure runs in reverse. **Never do a whole-script final pass.** Reviewing a finished script in one go
means reverse-engineering every framework out of the prose at once (unbaking the cake), and it reliably produces
confident suggestions that make the script worse.

So the script is built in phases, in this order, each finished and approved before the next:
```
1. ANGLE      what this video actually is        → agreed with the user, out loud
2. STRUCTURE  the segments and their key ideas   → gate: no two segments do the same job
3. PAYOFFS    word for word, all of them         → gate: each is a NEW POSITION, not a summary
4. SETUPS     word for word, all of them         → gate: each opens a curiosity gap
5. TENSION    the body of each segment           → gate: wrong way → why → what instead
6. HOOK       written LAST, from the real script → gate: critical information only
7. CTAs       mid-roll placement + end screen    → gate: the mid-roll sits right after a SETUP
```
**Phases 3–5 are per phase, not per segment**: write every payoff, stop, get them approved; then every setup;
then tension. The hook is written last on purpose: you can't promise a video you haven't written yet.

### The rewrite ratchet
The first draft of segment 1 won't sound like the channel. Don't rewrite the whole draft. Rewrite **segment 1
only**, then write segment 2 with two things restated: what the rewrite changed, and the voice rules. Repeat per
segment. Each segment starts closer to the target than the last. Style adherence decays as a chat grows;
restating the voice rules at every segment boundary stops the decay.

### The last 10% is the user's
The final pass across the whole script is the user's, always: that pass is where "does this sound like me" is
decided, and every correction there is new data about the channel's voice. If the model does it, it only
re-references its own patterns and ships the same defects into the next script. When the user doesn't want to do
it, say plainly that the final read-through was not done by a person.

## The unit: a segment is SETUP → TENSION → PAYOFF
A video is a chain of segments. Nothing else is a structural unit.

| Part | Job | Length |
|---|---|---|
| **Setup** | Tell the viewer what's coming and why to want it. Opens a curiosity gap. | 1–2 sentences |
| **Tension** | **Deliver the value.** Get from setup to payoff in an interesting way. | most of the segment |
| **Payoff** | Confirm the viewer's new position. Close the gap. | 1–3 sentences |

Cadence: **something to look forward to at least every 2 minutes.** Corpus: 5–6 segments in a 6-minute video,
a payoff every 60–90 seconds.

The rules with the most weight, each a common and expensive mistake:
1. **Value lives in TENSION, not in the payoff.** The most damaging habit is holding all value back until each
   payoff and filling tension with hype: *"this mistake is so impactful… the solution is so simple I wish I'd known
   it sooner… your videos are going to pop off."* That reads as stalling, the easiest moment to click away.
2. **Payoffs are jigsaw pieces, not plot twists.** Educational content is not a story. The last piece of a jigsaw
   is exciting to lay and exactly the same size as every other piece. The last payoff does NOT have to be the
   biggest.
3. **A payoff sums up the viewer's new POSITION, not the information.** Recapping what was just said measurably
   drops retention. Confirm they understood and moved one step toward the transformation, without repeating it.
4. **Tension has a shape**: wrong way → why it fails → what to do instead. Use it inside each segment and value
   arrives continuously, which takes the pressure off the payoff.

Detail, including how to FIND the right payoffs from the viewer's position and the answer-up-front case:
`structure.md`.

## The hook: critical information only
20–40 seconds. Corpus: 74–144 words, 3–6 sentences, median ~31 s.

**Don't obey the 30-second rule.** Over-shrinking is the more common and more expensive failure: the hook stops
selling the video, segment 1 re-sells the premise, and the viewer skips ahead hunting for the value. The only
test: *have you convinced them to watch?* If not, a 40-second hook is fine.

Every line must be **critical** (it actively convinces someone to keep watching). Anything merely **beneficial**
gets moved, not deleted. Written last. Diagnostics, the three bloat types and where each goes: `hook.md`.

## Segment one: DES
Segment one is where roughly half of a video's losses happen, almost always for one reason: it repeats the hook
in more detail instead of starting the video. Pick one job:
- **D, Dramatize** the core concept: the hook sold the exciting transformation, but the real mechanism can't be
  sold in 30 seconds. (Hook: "fix your back pain in 7 days"; segment one: the pain often comes from tight muscles
  somewhere else entirely.)
- **E, Easy to implement**: a tangible win in the first 90 seconds, when later segments get harder (long lists,
  technical tutorials). More context makes the viewer feel lectured; an early win buys patience.
- **S, Surprising**: break a preconception early, when the topic is saturated or the video argues something
  counterintuitive. Name what they tried, explain why it failed, ideally with data.
Worked openings: `segment-one.md`.

## CTAs
**Mid-roll** (product, lead magnet): segment **2 or 3**, placed **immediately after a SETUP**, never after a
payoff. The setup just opened a curiosity gap, so the viewer sits through the plug to get it closed; after a
payoff nothing pulls them forward.

**End screen**: link → curiosity → promise. Never "like and subscribe" at the end: a like is an *ask* that gives the
viewer nothing; the next video is an *offer*. 7 of 7 corpus videos close on this formula. Formula, examples and
the traffic maths: `cta.md`.

## Voice: measured, not guessed
Full numbers, the ban list and how to check a draft by hand: `voice.md`. The load-bearing ones:
- **224 words per minute.** One minute of video ≈ **224 words** (or the channel's own measured rate).
- **Chain every sentence to the last.** ~50% of sentences open with *And / So / Now / But*: the strongest single
  fingerprint in the corpus.
- **Vary length hard.** Mean 22 words, median 20, p10 = 8, p90 = 39. A long sentence, then a four-word one.
- **Second person, constantly.** 4.4 second-person words per 100, about every other line.
- **~9% of sentences are questions**, plus `right?` tags.
- **Zero em-dashes in 12,094 words.** Not rare: zero. Use a comma, a full stop, or restructure.
- **Demonstrate the technique on the video itself**, ~6 self-references per video ("look back at the first segment
  of this video"). The highest-trust move, and it costs nothing.

## Gates: run before a script is called finished
Fail one and the script isn't done. Report failures plainly; don't quietly patch and claim a pass.

| # | Gate | Fails when |
|---|---|---|
| G1 | Hook is critical-only | a line could be cut without weakening the promise; a second credibility statement; a metaphor before the hook ends |
| G2 | Segment 1 doesn't re-sell the hook | segment 1 restates the premise instead of doing D, E or S |
| G3 | Payoff cadence | any gap over 2 minutes (~450 words) with no payoff |
| G4 | No summary payoffs | a payoff recaps information instead of confirming a new position |
| G5 | No stalling | a tension passage hypes without delivering |
| G6 | Tension delivers | a segment where the value only arrives at the payoff |
| G7 | Mid-roll placement | CTA in segment 1, or after a payoff rather than a setup |
| G8 | End screen | missing link / curiosity / promise, or like + subscribe on the end card |
| G9 | Voice | any em-dash; under 40% connective openers; a run of 5+ sentences of similar length; any banned word |
| G10 | Runtime | words ÷ 224 (or the channel's rate) off the target length by more than 10% |

G9 and G10 are counted on the draft (`voice.md`, "Checking a draft by hand"); G1–G8 are read.

## Operating notes
- **Ask for the angle first.** The structure that survives is the one argued out, not the one returned from a
  single prompt. The model's first structural instinct is usually the most logical one, which is not the same as
  the most useful one, and the user holds subject knowledge the model doesn't.
- **Never hand back a whole script for a final pass** (the prime law).
- **Five reference scripts is the ceiling** when learning a channel's voice from examples
  (`get_video_transcript` on its videos). Past five, patterns average out and the style guide gets worse.
- **Facts**: every number, date, name and quote has a solid source you found (web search); no invented quotes. Keep
  the sources for the video's delivery note.
- **Output format**: a table, `segment | role | line | picture / editor note`, one row per spoken line. Structure
  stays visible, editor notes stay attached to their line, and a misplaced CTA gets caught on the next scroll.
  Skeleton and fill order: `template.md`. Save it in the project (`studio_plan`, or a script file the user can
  open) when a video project exists.
- **Handoff**: the Line column becomes the narration (`studio_voice` or the user's own recording); the picture
  column seeds each beat's visual requirement for `visual-sourcing`.

## Files
| File | Owns |
|---|---|
| `hook.md` | hook length, the three bloat types, where cut lines go |
| `structure.md` | segments, finding payoffs, tension shape, answer up front |
| `segment-one.md` | DES with worked openings |
| `cta.md` | mid-roll placement, the end-screen formula |
| `voice.md` | measured voice targets, the ban list, checking a draft by hand |
| `template.md` | the table format and how to fill it |
| `evidence.md` | the corpus, the measurements, how to re-measure |

## Not in the app yet
- A one-command draft checker for G9 and G10: count by hand as `voice.md` describes.
