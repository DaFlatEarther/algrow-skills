---
name: scamper-script-write
description: Step 3 of 3 of the SCAMPER script pipeline - take the upgraded formula from scamper-script-formula (in the chat or pasted) and a video topic, and write a complete long-form script - word-for-word narration in timed beats with visual cues, marked rehooks, open loops and specificity spikes - followed by an authenticity audit. Use when the user wants the actual script for a SCAMPER channel's video.
---

# SCAMPER Script Write (step 3 of 3)

The only step that produces a script: a complete, publish-ready long-form script, printed in the chat (no files
unless the user asks). Input: the upgraded formula from `scamper-script-formula` + a topic or angle.

## Talking to the user
- Plain, short, friendly; no tool names.
- No formula in the chat: "Paste the upgraded formula and tell me the topic." No topic: "What's the topic or
  angle for this video?"
- After the one-line summary below, write straight away: no more questions.

## Before writing
Confirm from the formula: WPM target; word count (= runtime x WPM); act split; hook template + archetype;
rehook cadence; specificity spikes per 1,000 words; voice archetype + banned phrases; outro template. Print:
```
Writing: [N] words @ [N] WPM -> [N] min | Structure: [variant] | Voice: [archetype]
```
Research the facts on the web first (web search / fetch, the topic's own sources, `get_video_transcript` of
related videos for what's already said). Every date, figure, name and quote has a real source; keep the sources
for the user.

## Script format (every section mandatory)
```
══════════════════════════════════════════════════════
SCRIPT: [title - the strongest title formula]
Channel: [name]   Structure: [variant]
Target runtime: [N] min | Words: [N] | WPM: [N]
══════════════════════════════════════════════════════
ALT TITLES: - [title 2]  - [title 3]

──────────────────────────────────────────────────────
BEAT 1 - COLD OPEN / HOOK  [0:00-m:ss] (~N words)
──────────────────────────────────────────────────────
[VISUAL: the opening image or footage, specific]
[Full narration in the channel's voice. Specificity spikes inline: [SPEC: tonnage / date / coordinates / ...].
The hook ends on the contradiction or question that pulls into Beat 2.]

BEAT 2 - [name]  [m:ss-m:ss] (~N words)
[VISUAL: ...]
[Narration, with the rehook marked where it lands: ⟳ REHOOK: [new document / new coordinate / eyewitness line
/ dollar figure / contradiction]]

... every beat of the structure ...

BEAT N - OUTRO  [m:ss-end] (~N words)
[VISUAL: the closing image per the formula]
[Verdict sentence.] [Signature phrase.] [Next-video tease if any.] [CTA, placed per the formula.]
══════════════════════════════════════════════════════
END OF SCRIPT
```

Inline markers (they stay in as production notes):
- `[VISUAL: ...]` a specific image, footage type, document insert or b-roll
- `[SPEC: ...]` a specificity spike (date / figure / name / coordinate / citation)
- `⟳ REHOOK:` a retention hook, with its type
- `[OPEN LOOP: ...]` a question planted here; `[RESOLVE: ...]` where it closes
- `[BEAT END]` optional, when a transition isn't obvious

## Rules
- No placeholder text in the narration: every sentence is final.
- Visual cues an editor can act on: not "show something historical" but "archival photograph of HMS Exeter in
  Singapore, 1941, warm-tone insert".
- Specificity spikes are real data (tonnage, ISO date, coordinates, hull number, auction price, a name).
  Invented figures are not spikes; they are errors.
- Act split within ±3% of the formula. Rehooks marked inline, not only in the audit.
- The formula's emotional engine is not negotiable: no voice drift, no moralising mid-script.
- Long-form only, 1,200 words minimum.

## Authenticity audit (after the script)
```
──────────────────────────────────────────────────────
AUTHENTICITY AUDIT
──────────────────────────────────────────────────────
Word count:          [N] (target [N-N]) - PASS/WARN
WPM pacing:          [N] (target [N]) - PASS/WARN
Specificity spikes:  [N] total / [N] per 1,000 words (target [N]+) - PASS/FAIL
Rehooks:             [N], about every [N] s (target every [N] s) - PASS/WARN
Open loops:          planted [N] | resolved [N] - PASS/FAIL
Slop phrases:        [list or "none"] - PASS/FAIL
Moralising:          [y/n, where] - PASS/FAIL
Voice register:      matches the formula y/n - PASS/FAIL
Banned phrases:      [list or "none"] - PASS/FAIL
OVERALL: PASS / NEEDS REVISION
```
NEEDS REVISION: list each fix with its line. Don't rewrite the whole script unless the user asks.

## After
Offer the next steps in one line: metadata (`scamper-brief`), title variants (`scamper-clickbait`), thumbnails
(`scamper-thumbnails`), or making the video in Video Studio from this script (`studio_new` with the
`algrow:channel-style` skill and the channel to match; the script is voiced word for word, so strip the
`[VISUAL]` / `[SPEC]` / `⟳` markers out of the narration and pass them as the picture plan).
