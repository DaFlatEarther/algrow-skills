# Thumbnail meta-rules + 17 tactical levers

Always loaded by the scamper-thumbnails skill. Levers 1–12 come from full-resolution inspection of the 18
verified-atlas thumbnails (600K–9.8M views, Q1 2026); levers 13–17 from the Viewstats "Every Thumbnail Format"
walkthrough (2026-05-16).

These rules **override** any single archetype's specifics. Every variant must pass all 4 meta-rules. Variant 5
(Calibrated Risk) may break ONE rule, with a written hypothesis.

To check a rendered or reference thumbnail against these rules, look at it: `view_thumbnails` for YouTube
videos; for renders made in the app, `list_thumbnail_history` gives their image URLs. Never judge from a text
description.

---

## The 4 meta-rules

### Rule 1: the one-colour rule
**Every winning thumbnail has exactly ONE saturated accent against a desaturated frame.** Two saturated colours
fight; zero looks dead. Pick it on purpose: red for outrage/urgency, gold for authority/value, acid green for
money, cyan for tech, amber for prophecy/warning, yellow for vindication/banner text.
*Check:* can you name the ONE saturated accent in the prompt? If you name two, fail.

### Rule 2: implied narrative
**The strongest thumbnails imply a story without words.** A02 Zero-Text Cinematic (9.8M), A15 Cinematic
Backshot Arrival (3.8M), A12 Raw Wildlife Drama (1.8M) are all zero-text. Text is a crutch when the image
already speaks; if the image *needs* the title to make sense, it does half the work.
*Check:* squint and ignore the text. Does the image still pose a question or imply a story? If not, fail.

### Rule 3: borrowed authenticity beats polish 3–5×
**VHS overlays, REC dots, AXON timestamps, paparazzi grain, leaked-document watermarks, security-camera HUDs.**
Perceived "found footage" beats production polish by 3–5× in the same niche (verified across A03, A08, A16).
*Check:* what in the image says "captured, not produced"? If it looks magazine-elegant, fail, unless the
channel canon is deliberately polished: an oil-portrait canon passes because it is *editorial-polished* with
painterly brushwork, not glossy.

### Rule 4: curiosity asymmetry
**The thumbnail shows ONE half, the title the other; the click is the join.** If thumbnail = title, CTR halves.
The title asks the question; the thumbnail shows the *clue*: not the answer, not the same beat.
*Check:* read the title, look at the image. Same beat? Fail. They should be two halves of one scene that only
complete each other together. (Exception: the pre-satisfied-promise modifier in `ref-thumbnails-engine-map.md`.)

---

## The 17 tactical levers (apply within the rules)
| # | Lever | Where it was confirmed |
|---|---|---|
| 1 | **Identity bait**: front-load demographic markers in titles ("Single Mother", "Man", "Teen"). Universal claims under-perform identity-anchored ones. | 3 of 10 new formats in the atlas window: Charlotte Dobre's "MIL", Ana's "Single Mother", All About Them's "Ordinary Man". |
| 2 | **Asian-format aesthetic**: cinematic backshot, zero text, vivid prop = Asian rural-vlog DNA. Transfers to the English market with no localization. | Ana's Farm, 3.8M. No English equivalent yet. |
| 3 | **News-event speed**: a major-news explainer published within 7 days clears 1M+ if titled with an "explained / hidden / distraction" frame. | 4 channels each broke 1M off Epstein in the atlas window. |
| 4 | **Colour count**: 1 saturated accent + desaturated background (Rule 1 specialization). | All 18 archetypes. |
| 5 | **Text count**: 3–6 words max for sans overlays; one word for cinematic renders; zero for raw-image archetypes (A02, A12, A15). | A15 at 3.8M proves zero text works for narrative formats. |
| 6 | **Borrowed authenticity**: VHS, REC dots, paparazzi grain, AI cosmic glitch, leaked-doc watermark, ATF seal, redacted-document overlays (Rule 3 specialization). | A03, A08, A16. |
| 7 | **Curiosity asymmetry**: title and thumbnail show different beats of one scene; the title is the question, the thumbnail the half-answer (Rule 4 specialization). | The strongest combos (Tim Duncan, Israel Collapse) are textbook asymmetry. |
| 8 | **Caps escalation**: caps the variable, not the lock ("RIGHT NOW", "CAESAR", "DAY 10"): caps where the curiosity hides. Caps everywhere = caps nowhere. | Renewed Wisdom Network's 3-hit template. |
| 9 | **Brackets at the end**: a parenthetical tells the format ("(Hour by Hour)", "(One-Sentence Script)", "(Here's What They're Hiding)"). Always last in the title. | Every Epstein-explainer win had one. |
| 10 | **Specific numbers**: $4.6B beats $5B; Day 10 beats Day 14. Granularity signals truth. | "4 Biblical Prophecies" outperformed "Many Biblical Prophecies" by 5× in the same niche. |
| 11 | **Faceless protagonist**: if a face appears it must be an authority (cop, doctor, lawyer), the creator-as-narrator anchor, or a recognized celebrity. Stock faces never break out. | Andrew Thron (creator anchor), All About Them (celebrity), Marc Lopez (authority). |
| 12 | **Crude beats polished for explainers**: stickman, whiteboard, hand-drawn icons beat photoreal 3D. Crude signals "you'll learn fast". | Visual Deen, Big Brain Explains, Wealth Explainer: all crude, all 2M+. |
| 13 | **Before/after identity law**: in A05 / A06 / Comparison thumbnails both halves use the SAME angle, SAME lighting, ideally the SAME background; only the object/state changes. Any other variable competes with the transformation. | Viewstats walkthrough; reinforces A05 (1.9M) and A06 (3.4M). |
| 14 | **Circle-placement psychology**: a red circle or arrow points at a real or plausible detail (something that IS or COULD be there). Random placement confuses. The placement IS the format. | Viewstats walkthrough: a cliff photo where the cave at the waterline was the load-bearing detail. |
| 15 | **Pinboard delivery contract**: use Cork-board/Pin-board only if the video really delivers an investigation or evidence-driven deep-dive. Baiting the format without delivering is punished in retention and future CTR. Best titles: "I investigated…", "What [X] is hiding". | Viewstats walkthrough. |
| 16 | **Time-stamp selection**: Time-Stamp Overlay thumbnails pick a timestamp from LATE in the video, never the ending, never early. Early peaks are where "Most Replayed" already spikes and give nothing away; late-but-not-final asks "what is happening at HOUR 23?" | Viewstats walkthrough, using MrBeast's "7 Days Stranded At Sea" Most-Replayed graph. |
| 17 | **Reacting composition law**: Reacting / Borrowed-Outlier thumbnails cap at 2–3 parts: (1) the creator's face, large, one side; (2) the outlier image, clear and readable at a glance; (3) an optional accent (yellow trace, % callout, one word). More dilutes the format. | Viewstats walkthrough. |

---

## Channel-canon override
The 4 meta-rules are universal; the 17 levers are heuristics. **A locked channel canon may override individual
levers**, because it was tuned on the channel's own outlier data, which beats population-level data. Example: an
oil-portrait history canon (oil portrait + CT scan + DNA helix + yellow banner + gold sticker + red arrow) uses
three saturated accents, breaking Rule 1 / lever 4. That is allowed because the canon was outlier-validated for
that channel, but flag it in Variant 1's (Channel Canon) data-proof block as a known exception, and use Variant
5 to test a strict one-colour version.

To find a channel's canon, look at its own top outliers (`view_thumbnails`, tools.md jobs 3 and 5) or the
niche's packaging map.

## Calibrated-risk slot (Variant 5): which rule to break
1. Canon multi-colour? → break to strict one colour; test whether minimalism wins.
2. Canon text-heavy? → break to zero-text Asian-format aesthetic (lever 2).
3. Canon polished/cinematic? → break to borrowed authenticity (VHS / leaked doc / paparazzi).
4. Canon centred/symmetrical? → break to extreme off-centre with negative space.
5. Canon already matches the topic engine? → break the engine layer (Vindication canon → Awe wildcard).

Break only ONE rule per Variant 5, and write down which one plus the testable hypothesis.
