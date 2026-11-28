---
name: promptcraft
description: Turn a rough, vague ask into a precise brief the agent carries out right the first time, and optionally save it as a reusable skill. Replaces quality adjectives with concrete references, writes a reject-list "done when" and a self-check. Use for "write me a prompt for X", "make this prompt better", "how should I ask you this", "why do you keep getting this wrong", "turn this into a skill", or when a request is too vague to do safely and the fix is a better brief, not a guess.
---

# Promptcraft

Bad output is almost never a model failure. It is a **missing constraint**, a **missing source of truth**, or a
**missing definition of done**. This skill finds which one is missing and writes it in.

The agent can't obey an adjective. It can obey a file, an example, a number or a checklist. The whole job is
turning the first kind of instruction into the second kind.

Doc (read with studio_skill, doc): `templates.md` (blank templates, three worked examples, the question bank, the
VERIFY ladder).

## Pick the mode
| The user says | Mode | You produce |
|---|---|---|
| "write me a prompt for…", a vague task, "make it detailed" | **COMPILE** | a finished brief, ready to paste or run |
| "this prompt isn't working", "you keep messing this up", pastes an old prompt | **SHARPEN** | the diagnosis + the rewritten brief |
| "I do this every time", "make this permanent", "turn it into a skill" | **PROMOTE** | a saved skill, channel rule or daily task |

Default to COMPILE. If they paste an existing prompt, SHARPEN. Never PROMOTE without an ask: a one-off brief
stays a one-off.

## The Brief: six blocks, always in this order
```
GOAL:      One sentence. The OUTCOME, not the activity.
CONTEXT:   What to read first, prior work, audience, what already exists.
MUST:      Hard rules. Style references, limits, banned moves. Numbers where possible.
OUTPUT:    Exact shape: file or place, format, length, sections.
DONE WHEN: The checklist you would use to REJECT the work.
VERIFY:    The self-check to run before handing it over.
```
Blocks may be short. None may be empty: an empty block is the hole the mistake comes through. If you can't fill
one, that is exactly what to ask about in step 2.

## Step 1: mine the rough ask
Take what the user already gave you and mark what is missing. Also pull from what you can see: the
conversation, their shared memory files (`read_claude_memory`), the open project (`studio_read`, `studio_plan`),
its channel rules, existing skills (`studio_list_skills`). **Don't ask for anything you can look up.** Reading
beats asking.

## Step 2: the ambiguity interview
Ask **at most 3 questions**, and only load-bearing ones: different answers would produce materially different
work. Everything else: pick the sensible default and say which.

Highest value, in order:
1. "What does the finished thing look like?" (format, length, file, sections)
2. "Is there an example of it done right?" (a past video, a competitor, a reference). Worth more than the
   other five combined.
3. "What would make you reject it?" (this writes DONE WHEN for you)
4. "Who sees it / what happens next with it?"
5. "What have you already tried that failed?"
6. "Hard limits: length, tone, things I must not touch?"

If they are impatient or say "just do it": stop asking, fill every block with a stated assumption, and flag the
assumptions at the top of the brief.

## Step 3: kill every adjective
Scan the draft for quality words and replace each one. This is the core move.
| Instead of | Write |
|---|---|
| "good / engaging / strong" | the reference video or example to match |
| "detailed" | the sections it must contain |
| "short / long" | a number, or a range |
| "professional / natural / human" | a sample of the target voice, or 3 named traits |
| "like my other ones" | a link to one of the other ones |
| "clean it up" | the specific defects to remove |
| "make it better" | the measure that must improve |
A quality word that survives into the final brief must be followed at once by a concrete anchor. No naked
adjectives.

## Step 4: DONE WHEN as a reject-list
Rejection criteria, not aspirations. Each line is checkable by looking at the output, by a stranger, without a
follow-up question.
- Bad: "the hook should be compelling". Good: "the first 2 lines open an information gap and name no
  conclusion".
- Bad: "reasonable length". Good: "1400-1600 words".
3-7 lines. Fewer than 3 means the brief is still vague; more than 7 dilutes the important ones (merge or cut).

## Step 5: attach VERIFY
Pick the strongest check available:
1. **A tool with a pass/fail answer** (best): truth beats opinion. In Video Studio: the editor's checks
   (`studio_review`), `studio_match_check` against a reference, `studio_look` at named seconds, the render's
   loudness and dead-air checks.
2. **Re-read against DONE WHEN**: "before delivering, check each DONE WHEN line and report any that fail".
   The default when no tool exists.
3. **Adversarial pass**: "then argue why this output is weak, and fix what you find". For creative or judgement
   work where criteria alone aren't enough.
For any task that has gone wrong before, add: `Report honestly which checks failed. Do not fix silently and do
not claim done if a check failed.`

## Step 6: the gate (don't skip)
- [ ] All six blocks filled, none empty, none hand-waved
- [ ] No naked quality adjectives anywhere
- [ ] Every reference is a real link, file or pasted text (check it exists)
- [ ] DONE WHEN is 3-7 checkable reject-lines
- [ ] VERIFY names a concrete check, not "make sure it's good"
- [ ] Every assumption is stated at the top
- [ ] It fits ONE task: if it contains "and also", split it into separate briefs
Then deliver the brief in a fenced block so they can copy it whole.

## Mode: SHARPEN
Diagnose the broken prompt against these seven failure modes, name which apply, then rewrite it as a Brief. Say
what was wrong in one line per fault: the user is learning the pattern, not just collecting a fix.
| Symptom | Root cause | Fix |
|---|---|---|
| "It's generic / mid" | no example to imitate | attach a reference |
| "It ignored my rules" | rules buried in prose | a MUST list, one per line |
| "It stopped early / half did it" | no definition of done | add DONE WHEN |
| "It went in the wrong direction" | a wrong assumption, never surfaced | add "ask before you start if anything is ambiguous" |
| "It changed things I didn't ask for" | no scope fence | add "do not touch X" to MUST |
| "It said done but it wasn't" | no verification | add VERIFY + the honest-reporting line |
| "It was good, then got worse" | polluted context / stacked tasks | split the task, start a new chat |

## Mode: PROMOTE
Promote a brief only when the user runs it **more than twice**.
- **A Video Studio skill**: needs judgement, branching, reference docs, or should be picked for a kind of video.
  Send it to their skill composer for review with `studio_draft_skill` when they opened one, or save it with
  `studio_create_skill` (name, when to use it, the Markdown instructions); supporting docs with
  `studio_update_skill`. To change a built-in one, `studio_copy_skill` first.
- **A channel rule**: a rule that must hold for EVERY video of one channel ("Captions: static", "B-roll whenever
  a real place is named"): `studio_channel_rules` add. Checked on every edit.
- **A daily task**: the same prompt at the same time every day: `schedule_task`.

## Anti-patterns
- **Interviewing to death.** Three questions max. A stated assumption beats a fourth question.
- **Padding for length.** Every line must change what gets made, or be cut. Delete anything the agent would do
  anyway.
- **Repeating a rule three times.** Once, in the right block. Repetition signals panic, not emphasis.
- **Politeness and pressure.** "Please be very careful", "this is very important", "you are a world-class
  expert" change nothing. Constraints change things.
- **Bundling.** "Write the script and find the b-roll and make the thumbnail" is three briefs, three chats.
  Quality per task drops hard with each extra parallel ask.
- **Doing the task instead.** If they asked for a prompt, deliver the prompt. Offer to run it after.

## Output format
Exactly this, nothing more:
1. **Assumptions**: only if you made any, one line each
2. **The Brief**, in a copyable fenced block
3. **One line** on the sharpest change you made and why (SHARPEN: the diagnosis instead)
4. **Offer**: "want me to run this now, or save it as a skill?"
