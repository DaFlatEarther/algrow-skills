---
name: scamper-wrapper
description: Build the channel brand around a validated SCAMPER bend in two phases - first 8-10 name and handle ideas checked live on YouTube, Instagram, TikTok, X and .com, then (after the user picks one) the About text, taglines, 5 profile-picture prompts, a banner prompt, a claim checklist and a voice and tone card. Use after scamper-package.
---

# SCAMPER Wrapper (Turn 6): channel branding

Two phases with a hard stop between them.

**Phase 1: name and handle.** 8-10 name ideas ranked by memorability, defensibility and niche fit, each
handle checked live on 5 surfaces, shown as a table. **STOP until the user picks ONE.**

**Phase 2: the branding pack** (after the pick): YouTube About text (~500 characters), 3 taglines, a
cross-platform claim checklist, 5 profile-picture prompts, 1 banner prompt (2560x1440 with the safe zone), and
a voice and tone card for every future script.

Rules it reads (the `scamper` skill's docs, read with studio_skill): `brain-05-format-portability.md` (which names travel),
`ref-forbidden-patterns.md` (language traps, AI-slop phrases). For a quick name-only search without a validated
bend, `scamper-channel-name` is the lighter skill.

## Talking to the user
- Plain, short, friendly; no tool names. Same language as the user.
- Phase 1 has one optional question round (name vibe). Phase 2 runs in one go.
- Never say a handle is free unless the check said so. "Couldn't check" is an honest answer.

## What the user's message means
| They write | It means |
|---|---|
| nothing / "brand it" | the bend from `scamper-package` (best: topics, engine, audience are locked) or `scamper-validate` |
| a bend ID | that bend |
| a niche in a sentence ("faceless royal-DNA reveal docs for US 35+") | standalone use |
| "#2", "go with X" after Phase 1 | the pick: start Phase 2 |
| "Phase 2" / "make the logo" before a pick | redirect: "Pick a name first so the branding isn't made for the wrong handle." |

No bend and no niche: ask for one (a bend ID, or the niche in one sentence).

## Phase 1: name and handle

### 1.1 Confirm the brief
```
Branding for: [bend / niche]
Format: [faceless / face]   Engine: [..]   Audience: [..]
Topic examples: [2-3 from scamper-package]
Name vibe (optional, reply or skip): tone [serious documentary / provocative / investigative / playful],
length [1 word / 2-3 words / longer], words to avoid.
Go ahead?
```

### 1.2 Collision list
Collect competitor channel names from the session's validation data. Never propose a name that collides with,
or near-duplicates, a channel in the niche.

### 1.3 Generate and check (one sub-agent)
Brief a sub-agent (Agent / Task tool) with the bend, format, engine, audience, vibe and the collision list:

> 1. **10-12 candidate names.** 1-3 words (1-2 words test best); pronounceable in one pass (no invented letter
>    combinations); says the niche in under 2 seconds; brandable as @handle, .com, spoken in a trailer and on a
>    thumbnail sticker; not a copy of a competitor; not a bare category word ("The History Channel" fails;
>    "Relics Decoded" works because "Decoded" adds a promise).
>    Families that work for faceless docs: verb-noun ("Origin Decoder", "Blood of Kings"); object + noun
>    ("Thrones and Bones", "Crown & Chromosome"); The + noun, a series feel ("The Relic Files", "The Royal
>    Autopsy"); alliterative two-word ("Sacred Skulls", "Regal Remains").
> 2. **Check each handle on 5 surfaces** (handle = no spaces or special characters, sensibly lowercased) with
>    WebFetch: `https://www.youtube.com/@{handle}`, `https://www.instagram.com/{handle}/`,
>    `https://www.tiktok.com/@{handle}`, `https://x.com/{handle}`, `https://{handle}.com`.
>    ✅ available = a clear 404 / not-found; ⚠️ ambiguous = the page loaded but it's unclear; ❌ taken = an
>    account is visible; ❓ unchecked = the fetch failed. A .com that times out, doesn't resolve or is a parked
>    page = "likely available, verify at a registrar". Never mark a failed fetch as available or taken.
>    For YouTube also run `youtube_search` (ToolSearch, `type: "channel"`) on the display name: a same-niche
>    channel with that name kills it even if the handle is free.
> 3. **Rank the top 8**: availability (4/5 or 5/5 = top tier), memorability (shorter, more distinctive first),
>    niche fit (signals the engine), defensibility (unique enough for search and brand to build). Mark #1 with
>    a reason.
> Return under 600 words: the table below, the top pick with one paragraph on why it beats the runners-up, and
> risk flags (borderline availability, sounds like a known channel).

```
| Rank | Name | @handle | YouTube | Instagram | TikTok | X | .com | Score | Notes |
```

### 1.4 Show the table, then STOP
```
Pick your channel name: reply with the name or its rank ("go with #1"),
or say what to change (shorter, more serious, no word X) and I'll make new ones.
I won't make the branding until you pick one.
```
All names taken: regenerate with other word families (shorter / longer / different). All 8 rejected: ask what
to adjust, regenerate.

## Phase 2: the branding pack (after the pick)

### 2.1 Confirm
```
Confirmed: [Name] / @[handle]
Making: About text, 3 taglines, claim checklist, 5 profile pictures, 1 banner, voice and tone card.
(Say "stop" to cancel.)
```
Then run it without further questions.

### 2.2 Inputs
The `scamper-package` output (real topics for the description), any visual style already used in the session,
and `ref-forbidden-patterns.md`.

### 2.3 Make it (one sub-agent)
> **1. YouTube About (~500 characters):** an opening hook line (the niche promise in one sentence, in the cadence
> of a Pattern 1/2/3 title); 2-3 real example topics from the topic bank; the engine promise ("If you love X, Y,
> Z, subscribe"); a credibility line ("Research-driven. Evidence-first. No sanitized history." style); a
> business-inquiries placeholder `{{BUSINESS_EMAIL}}`. Banned: "Most people", "Here's the thing", "Let that sink
> in", powerful / game-changing / transformational, "unlock your potential", suspicious percentages, hype words.
> **2. 3 taglines** of 4-8 words. Winning shapes: "Royal DNA. Decoded." / "Every dynasty. One bloodline at a
> time." / "The bones don't lie."
> **3. Claim checklist**: Platform | Handle | URL | Priority | Notes, for YouTube @, YouTube custom URL,
> Instagram, TikTok, X, .com, Reddit (u/). Priority: 🔒 critical within 24 hours = YouTube and the flagship
> platform; high within a week = Instagram, TikTok (Shorts crossposts, hook clips); medium within 2 weeks = X,
> .com; low when scaling = Reddit and the rest.
> **4. 5 profile-picture prompts.** Each: 1:1 and circle-safe; readable at 48 px; says the niche from the icon
> alone; ONE palette shared by all 5 (so A/B tests stay on brand); no channel-name text unless the wordmark IS
> the design (AI text at 48 px is usually botched: prefer symbols and monograms). The 5: (1) symbolic emblem,
> one strong niche icon in a hammered-metal / jewel palette (crown + helix, cross + skull, coin + magnifier);
> (2) monogram, stylised initials in a serif / display face, one metallic colour, simple geometry; (3) hybrid
> glyph, a niche fusion (a fleur-de-lis whose petals are a DNA helix, an anchor whose shank is a bone); (4)
> circular seal / wax stamp with a central icon, decorative ring, impression texture; (5) wordmark + icon, for a
> 1-2 syllable name: the first initial as a large decorative letter with a small niche icon inside. Each prompt
> states the exact palette, the background (solid or gradient), "no watermarks, no small text that pixelates at
> 48 px", "readable at 48 pixels", and ONE style per variation (oil painting / flat vector / editorial: never
> mixed).
> **5. Banner prompt (2560x1440):** critical content inside the centred 1546x423 safe zone (what mobile shows);
> background art across the full canvas extending the brand for desktop; the wordmark in the safe zone; the
> tagline smaller below it (say the text exactly; if the model botches text, add it afterwards); niche motifs in
> the background, faded and desaturated, never competing with the wordmark; the same palette as the profile
> pictures.
> **6. Voice and tone card**: register ("literary documentary", "investigative journalist", "conversational
> historian"...); pacing (sentence-length variation, rhythm); when to say "you" and when not; banned phrases;
> 3-5 signature lines to recycle across videos; an opening-line template (1-2 sentence hook); a closing-line
> template (peak-end + call to action).
> Return under 2,000 words in this order: About, taglines, checklist, 5 profile prompts, banner prompt, voice
> card, next steps.

### 2.4 Show the pack and offer to make the pictures
Show it in full. Pictures in the app: `prefill_image` with each profile-picture prompt (1:1) and the banner
prompt (16:9, 2560x1440) fills AI Studio for free; the user presses Generate. `generate_image` only when they
ask (it spends credits; the approval card asks). Tell them to shrink each profile picture to 48 px and keep the
one that still reads.

Close with:
```
Branding pack done.
Next: claim the handles in the order listed (YouTube within 24 hours), make the profile pictures and pick the
one that still reads at 48 px, make the banner and check the mobile safe zone, then the session document
(scamper-export) or the first script (scamper-script-write).
```

## What this skill does not do
- Claim handles or buy domains: it only checks availability, as a snapshot.
- Skip the pick between Phase 1 and Phase 2.
- Propose names that collide with competitors from the validation data.
- Write scripts or re-run validation.

## Not in the app yet
- A dedicated handle-availability checker: the check uses web fetches, which some sites block or answer
  ambiguously (marked ⚠️ / ❓). A name the user likes should be confirmed by trying to claim it.
