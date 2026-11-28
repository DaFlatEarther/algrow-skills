# Promptcraft: templates and worked examples

Read this when you need a starting shape or want to show the user what "compiled" looks like.

## Blank template
```
GOAL:      <the outcome, one sentence>

CONTEXT:   Read first: <links, files, the project>
           <audience / prior work / where this fits>

MUST:      - <hard rule>
           - <style reference: link or file>
           - Do not: <scope fence>

OUTPUT:    <where it goes and its format> - <length> - <required sections>

DONE WHEN: - <checkable reject-line>
           - <checkable reject-line>
           - <checkable reject-line>

VERIFY:    <a tool's check / re-read against DONE WHEN / adversarial pass>
           Report honestly which checks failed. Do not claim done if one failed.
```

## Micro-template (small tasks)
For a task under ~15 minutes, three lines is enough. Don't inflate it.
```
<Goal>. Match <reference>. Done when <2 criteria>. Check it before you answer.
```

## Worked example 1: creative work (a script)
**Rough ask:** "write me a good theory script for the new Poppy Playtime video"

**Compiled:**
```
GOAL:      A complete YouTube theory script on <topic> for Poppy Playtime, ready to record.

CONTEXT:   Read first: the transcript of <reference theory video link> (the style reference).
           Channel: faceless horror-game theory. The audience knows the games; do not
           explain basics. Prior video on this character: <link>.

MUST:      - Match the style reference: a flip-the-ending fragment hook, "what if"
             speculation chains, rhetorical questions, direct address
           - The first 15 seconds make the whole video's subject and scope clear
           - Cite the small in-game evidence for each claim; invent nothing
           - Mid-video engagement prompt; end on the victim / secret-hero reframe + a sequel tease
           - Do not include [VISUAL] cues

OUTPUT:    The script as one block - 1400-1600 words - continuous prose, no headers

DONE WHEN: - The first 15 s state the subject AND what the video will cover
           - Every claim traces to a named in-game detail
           - No sentence longer than 25 words
           - Ends on the biggest reveal, then the theory call to action
           - All 12 elements of the channel's entertainment checklist are present

VERIFY:    Re-read against DONE WHEN and the 12 elements. List every line that fails,
           fix it, then report what was weak. Do not claim done if one fails.
```
**Why it works:** the reference replaced "good", DONE WHEN replaced "theory script", and VERIFY catches the two
defects this kind of channel hits most (a vague opening, unsupported claims).

## Worked example 2: an edit
**Rough ask:** "clean up the edit, it's messy"

**Compiled:**
```
GOAL:      Make the open project's edit read clean without changing its story or length.

CONTEXT:   Read the edit first (studio_read) and the channel rules it follows.
           The voice-over and its order of lines are final.

MUST:      - No change to the voice-over, the script or the order of sections
           - Keep the music bed and its levels exactly as they are
           - Do not add new graphics; only move, resize or remove existing ones
           - Length stays within 2 s of now

OUTPUT:    Edits on the same project, saved as one version, + a one-paragraph summary.

DONE WHEN: - No text overlaps the captions or a face
           - No shot under 0.4 s and no shot used twice
           - No black or frozen frame anywhere
           - Every editor check passes (no fails, every warning fixed or explained)

VERIFY:    studio_review on the render, then studio_look at every graphic's entrance.
           Show me what failed before and what passes now.
```
**Why it works:** "messy" became four countable criteria, and VERIFY is a real check with a pass/fail answer
rather than an opinion.

## Worked example 3: research / analysis
**Rough ask:** "figure out why my last video flopped"

**Compiled:**
```
GOAL:      A diagnosis of why <video> underperformed, with one recommended action.

CONTEXT:   Video: <link>, published <date>. Compare against my own past videos at the
           same age, not against the channel average. Audience: <from their analytics>.

MUST:      - Use a matched-window comparison (same days since upload)
           - Separate the click-through problem from the retention problem before concluding
           - Check new vs returning viewers: that is the breakout signal
           - Do not recommend anything that needs a budget

OUTPUT:    A short written diagnosis: what happened, the single most likely cause,
           one action to take, and what evidence would prove you wrong.

DONE WHEN: - Every claim cites a specific number
           - Exactly one primary cause is named, not a list of five
           - The recommended action is something I can do this week
           - It states what would falsify the diagnosis

VERIFY:    Before answering, list the numbers you could NOT get and say how that
           limits the conclusion. Do not fill gaps with assumptions.
```
**Why it works:** it forces one conclusion instead of a hedge-list, and "what would prove you wrong" is the
strongest anti-hallucination line there is for analysis work.

## Question bank (step 2)
Use at most three. Prefer the top of the list.

**Highest value**
- Is there an example of this done right that I can match?
- What does the finished thing look like: format, length, where it goes?
- What would make you reject it?

**Scope**
- What must I not touch or change?
- Is this the whole job, or the first step of something bigger?

**Context**
- Who sees this, and what do they do with it next?
- What did you already try that didn't work?
- Is there a rule from a past version I should carry over?

**Never ask**
- Anything readable from a file, the project, their memory files or the conversation
- "Should I proceed?": decide and state the assumption
- "Do you want it to be good?" and its variants

## The VERIFY ladder
Strongest first. Always climb as high as the task allows.
1. **A tool's check**: a pass/fail answer (the editor's checks, the match check, a render's loudness check)
2. **External comparison**: against a reference video or a known-good output
3. **Criteria re-read**: check each DONE WHEN line and report failures
4. **Adversarial pass**: argue why the output is weak, then fix it
5. **Confidence flag**: mark which parts are uncertain and why
Levels 1-2 catch factual and behavioural errors. Levels 3-4 catch quality drift. Level 5 is the minimum: never
deliver a brief with no VERIFY at all.
