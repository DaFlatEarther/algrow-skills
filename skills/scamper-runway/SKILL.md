---
name: scamper-runway
description: The depth gate for bend benchmarks or angles. For each one it writes a concrete 30-50 video topic runway, scores Breadth, Replenishment and Repeatability, runs the footage gate (can every topic be filled for 20-40 minutes without the pictures drifting from the voice-over), and returns a verdict: channel-viable (milk forever), season-viable, single-video or production-blocked. Run it after scamper-generate (or on scamper-analyze's angle inventory), before scamper-validate.
---

# SCAMPER Runway (Turn 3.5: the depth gate)

Between benchmark generation (scamper-generate) and demand proof (scamper-validate) sit two questions neither
answers:
1. **Can this angle be milked forever, or does it run dry after 20 videos?**
2. **Can each 20-40 minute doc actually be BUILT?** Is there enough footage, archival, stills or generatable
   visuals, or will the pictures drift from the voice-over?

A bend can prove out as one viral video yet die as a channel (well too shallow), or be impossible to produce
at length (footage too scarce). This skill runs the scamper skill's `brain-18-topic-runway.md` (and
`brain-16-adjacency-and-viability.md` Part C: video-viable versus channel-viable). For each candidate it:
1. **Writes a concrete topic runway**: 30-50 specific video concepts in the angle. The writing IS the test: if
   they flow and stay distinct, the well is deep; if you strain or repeat by #15, it's shallow.
2. **Scores four axes**: Breadth, Replenishment, Repeatability, and the **footage gate** (hard rule).
3. **Returns a verdict tier**: channel-viable (milk forever) / season-viable (finite but rich) / single-video /
   **production-blocked** (footage-starved).
4. **Prescribes the broadening move** when an angle is repeatable and replenishing but too narrow.
5. **Sketches the channel concept** for each survivor in one line (naming and branding are scamper-wrapper's).

Survivors, with their topic banks, go to scamper-validate. The topic bank doubles as the launch calendar.

**Perennial concentration is the primary filter (`brain-20-perennial-concentration.md`).** The highest-value
target is a **perennial well**: an audience that is always there and keeps getting revived, plus an idea well
that refills by itself. That is exactly what Replenishment and the "milk forever" verdict measure, so this gate
is where the perennial test fires. Run it first in spirit: if the well is not perennial (finite, fad-driven,
low audience size), the angle is a scrap; weight it down however viral one topic looks. Chasing many low-TAM
wins means re-testing from scratch forever; one format or packaging win in a perennial well compounds for
months or years. The `channel-viable (milk forever)` verdict IS the perennial verdict.

## Talking to the user
- Plain and short, no tool names. Same language the user writes in.
- Echo the selection (Step 1). Ask to confirm only when there are more than 6 angles.
- Time up front: about 5 minutes per angle, plus a few minutes per footage spot-check.

## Input
| They write | It means |
|---|---|
| nothing / "runway" | all benchmarks from the last scamper-generate sweep (or, with only an angle inventory, every flagged divergent angle) |
| `BM-1.1, BM-8.2`, `1.1 8.2` | only those benchmark ids (`{axis#}.{n}`, brain-22) |
| a sentence in quotes | one hand-entered angle, no generate run needed |

Old lens-letter ids (S.2, M.1) still work when an old candidate list is in context. Invalid id: warn, skip it,
carry on with the valid ones.

## Precondition
One of, in this order:
- Benchmarks from scamper-generate in the chat or in `scamper/<Niche>/<Channel>/benchmarks.md` (ideal: read
  each benchmark's axis + move, trigger-transfer verdict, competition read and rank directly instead of
  re-guessing engine and market).
- scamper-analyze's **angle inventory** (brain-17): depth-test each flagged divergent angle before bending.
- A free-form angle.

If none: "I need bend directions or an angle to test. Run scamper-generate first, or give me the angle in one
sentence (e.g. 'dark truth of billionaire mansions for US 35+ lean-back viewers')."

## The flow

### 1. Pick the candidates
Parse the input as above and echo it:
"Depth-testing these {N} angles: {list}. Each gets a 30-50 topic runway and a Breadth / Replenishment /
Repeatability / footage score. Proceed, or narrow the list?" Wait only if the list is longer than 6.

### 2. Read the rules
From the scamper skill (reuse anything already read this session; never shorten the reads):
1. `brain-18-topic-runway.md`: the four axes (3 well axes + the footage gate, with the high-realism AI exit),
   finite versus replenishing wells, the verdict tiers, the broadening move
2. `brain-20-perennial-concentration.md`: perennial well; this gate is its primary filter; the AI-b-roll exit
   is its sustainability upgrade
3. `brain-16-adjacency-and-viability.md` Part C: video- versus channel-viable, audience depth
4. `brain-17-angle-isolation.md`: the latent belief each angle rides; Repeatability tests its survival
5. `brain-02-emotional-engine.md`: the engine Repeatability checks
6. `brain-08-sub-niching.md`: broadening or narrowing the market one level

**Get the production tier** from scamper-analyze's production-method result (tools.md job 17) in context
(e.g. "stock footage / archival compile", "2D animation", "AI-generated", "static images / Ken Burns"). It
sets the footage-gate severity:
- **compile from existing footage** (stock, archival, clips) = **HARD** gate
- **draw or generate** (2D animation, illustrated, generated images) = **SOFT** gate
- **high-realism AI b-roll / realistic AI presenter** = SOFT, and **footage becomes a moat**: the pipeline can
  make the exact visual any topic needs.
No tier in context: assume **stock/archival compile** (the common faceless assembly pipeline), apply the HARD
gate, and say you're assuming it.

**What the app itself can build with** (say this honestly when the user means to make the videos here): Video
Studio assembles from the user's own footage and pictures, files the user downloads (public-domain archives,
Wikimedia Commons), stills, generated images (credits, asked first), generated video clips (credits) and HTML
scenes (maps, timelines, text cards, document mock-ups, charts). It has no stock-video library search. So in
the app, an angle that needs lots of real moving footage of specific events is closer to a HARD compile gate;
an angle that works with stills, documents, maps and generated images is SOFT.

The well axes are main-session reasoning, no tools (the same posture as scamper-generate). The footage gate is
a judgement estimate from era, concreteness and volume per topic, optionally spot-checked with tools (3d).
Demand proof is scamper-validate's job, not this one.

### 3. For each candidate: runway, score, verdict

**3a. Write the runway.** 30-50 *specific, distinct* concepts: real titles a viewer could click, not
categories. Stay on the angle's latent belief (brain-17). Watch yourself write: where the flow gets hard or
concepts start repeating, that boundary IS the Breadth signal. Never pad to hit a number: an honest 18 beats a
padded 45.

**3b. Score the four axes** (brain-18):
- **Breadth**: distinct topics that flowed before straining. `<20 = single video / short series · 20-40 =
  season · 40+ and still flowing = channel`.
- **Replenishment**: will there be new topics next year that don't exist today? `Self-replenishing` (new
  events, studies, discoveries arrive by themselves: name the source, e.g. "new wreck investigations", "new DNA
  papers") or `Static` (a fixed historical set of ~N).
- **Repeatability**: does topic #30 deliver the same emotional payoff as #1? Test the latent belief / engine
  across the whole bank. Flag it if the angle forces drift off-engine to find material.
- **Footage gate (HARD RULE)**: ask explicitly, "Is there enough b-roll, footage, archival or clips for these
  topics to fill 20-40 minute docs without the pictures mismatching the voice-over?" Mismatch is a retention
  killer, and for audiences that police accuracy it's a credibility killer; it gets worse the more niche the
  topic, because the tool falls back on generic, unrelated b-roll. Judge across the bank, then **stress-test
  the single MOST NICHE topic** (the weakest topic shows the real risk). Three sub-factors:
  - **Era**: post-1900 rich → pre-1850 starved (no photographic record)
  - **Concreteness**: documented places, objects and events versus abstract concepts
  - **Volume per topic**: enough distinct visual beats, not 5 recycled images
  Verdict: `Rich` / `Workable` (fillable with evergreen b-roll) / `Scarce`. Severity per the production tier
  (Step 2). On the AI tier, a Scarce-on-compile angle becomes Workable → Rich, but judge the *actual* AI output
  quality, not the tier label: uncanny or low-quality AI turns back into a quality flag.

**3c. Verdict tier** (brain-18):
- **Channel-viable (milk forever) = the PERENNIAL verdict**: Breadth 40+ · Self-replenishing · Repeatable ·
  Footage Rich/Workable. Top priority. Saturation in such a well is *not* disqualifying; it's the format-upgrade
  opportunity (that read happens in scamper-validate / scamper-miner, not here).
- **Season-viable (finite but rich)**: Breadth 20-40 · Static · Repeatable · Footage Rich/Workable. Launch, but
  plan the broadening move before the well drains. Not perennial: a season, not a forever channel.
- **Single-video / single-series**: Breadth <20, or off-engine drift by ~#15. Not a new channel; surface it as a
  content idea for an existing channel (don't kill it).
- **PRODUCTION-BLOCKED (footage hard stop)**: Footage `Scarce` on a compile tier, even when every well axis is
  strong. The well is deep but the videos can't be built without mismatch. **Not terminal:** if a high-realism
  AI-b-roll / AI-presenter tier is viable, that tier change rescues the angle (footage becomes the moat):
  re-score as channel- or season-viable on that tier. It stays production-blocked only when no quality AI tier
  is available or its output is uncanny. Route to a footage fix (3d) or the tier change.

**3d. Fixes (when needed)**
- *Well too narrow* (repeatable and replenishing but low Breadth): broaden the *market* exactly one level
  (never abandon the engine; brain-08) until it has depth, state the broadened angle, re-score.
- *Footage Scarce or Workable*, in this order:
  1. lean on evergreen b-roll that always exists: the site or location today, artifact close-ups, animated
     maps and routes, manuscript and document scans, museum pieces, reenactment stock, nature and weather
     (in the app, maps, routes, documents and timelines are HTML scenes);
  2. **reframe the angle toward its footage-rich slice** (topics with surviving physical sites, artifacts and
     records over purely textual ones);
  3. **switch to a high-realism AI-b-roll / AI-presenter tier**: makes any visual generable (this is itself a
     production-ladder bend, brain-16; note it).
  Re-score the footage gate after any of these. If none lifts it above `Scarce` and no quality AI tier is
  viable, the honest verdict is production-blocked for this tier.
- *Spot-check* when the footage verdict is borderline (don't guess on a coin flip; ask before running more than
  3, they take a few minutes each). For the most niche topic:
  1. web search the public archives: Wikimedia Commons, national and university archives, public-domain film
     and photo collections, museum collections (tools.md job 13). Count usable, distinct visuals and note the
     licence (public domain / CC / unclear).
  2. `youtube_search` for the topic (job 9): how many videos already cover it, and how long they run.
  3. `get_video_frames` on 1-2 of those videos (jobs 5 and 17): what competitors actually show for this topic
     (real footage, the same 5 photos recycled, generic stock, AI images). If the best existing video fills
     20+ minutes only with off-topic stock, that's the mismatch risk made visible.
  Competitors' footage shows what exists; it is never footage to reuse.

**3e. Channel concept (one line)** for channel- and season-viable angles:
`{faceless/face} {format tier} {engine} docs about {broadened angle} for {audience}`.

### 4. Present, ranked by verdict
Channel-viable first, then season-viable, then single-video, then production-blocked. For each:

```
## {benchmark id} — "{angle}"   →   VERDICT: {Channel-viable / Season-viable / Single-video / Production-blocked}

Latent belief: {one sentence, brain-17}

Topic runway ({N} concepts):
1. {concept}
2. {concept}
... (30-50, or the honest count before straining)

Score:
- Breadth:        {count} → {channel / season / single}
- Replenishment:  {Self-replenishing — source: ... | Static — fixed set of ~N}
- Repeatability:  {High / Medium / Low} — {engine-survival note}
- Footage gate:   {Rich / Workable / Scarce} ({production tier, known or assumed}) — era: {…}, concreteness: {…};
                  most-niche-topic stress test: "{topic}" → {fillable / starved}{; spot-checked: what was found}

Fixes: {none | broaden to "{angle}" → {new verdict} | footage mitigation: {evergreen b-roll / reframe / AI tier} → {new footage verdict} | spot-check "{niche topic}" before committing}
Channel concept: {one line, or "n/a — single-video idea" / "n/a — production-blocked"}
```

Close with:
```
SURVIVING (channel-viable, footage-cleared): {list}
PRODUCTION-BLOCKED (deep well, footage Scarce — fix before validating): {list or "none"}

NEXT:
- scamper-validate {ids}    — demand and supply proof on the surviving benchmarks
- scamper-translate {ids}   — for axis-4 (language) benchmarks, instead of validate
- scamper-runway {id}       — re-test a broadened or footage-reframed angle
- "save runway"             — keep the surviving topic banks as a launch content calendar
```

### 5. Save (only on request)
Don't write files unprompted (conversation first). On "save runway", write the surviving topic banks to
`scamper/<Niche>/<Channel>/research/topic-runway.md` (date-stamp the name if it exists), and save each
surviving angle as a subject in the Saved library folder "SCAMPER: <Niche>" (`save_subject`, tools.md job 19).

## When things go wrong
| Situation | What to do |
|---|---|
| No benchmarks or angle in context | Ask for one (Precondition). Never invent an angle. |
| Straining by ~#10 | Report single-video honestly; offer the broadening move instead of padding. |
| Deep well, footage Scarce (pre-photography, abstract, ultra-niche) on a compile tier | First the footage mitigation (evergreen b-roll / reframe) or the tier change to high-realism AI b-roll (rescues most Scarce angles), then re-score. Production-blocked only if nothing lifts it above Scarce. A deep well never overrides a footage hard stop, but AI b-roll often removes the stop. |
| User disputes a verdict | Re-write the runway with their constraint ("assume a global audience", "we'll use animated maps for b-roll") and re-score. The score follows the topic bank and the footage reality, not the other way round. |
| Axis-4 (Language) benchmark, or an old `lang: yes` candidate | Depth applies; after the gate, demand goes to scamper-translate, not scamper-validate. |
| A spot-check search fails | tools.md "When a tool fails"; if still nothing, keep the judgement estimate and mark it `unchecked`. |

## What this skill does NOT do
- Prove demand with real videos: that's scamper-validate. This gate tests *depth* (topic supply) and
  *producibility* (footage), not *demand*. An angle can pass here and fail validation, and the other way round.
- Give exact clip counts: the footage gate is a judgement estimate, spot-checked only when borderline.
- Generate benchmarks (scamper-generate) or name and brand the channel (scamper-wrapper).
- Pad the topic bank: an honest short count is the finding, not a failure.
- Pick the single launch angle: it ranks survivors; committing to ONE angle at launch is the user's call
  (brain-17).

## Not in the app yet
- Stock-video library search (counting real moving footage per topic). Use archive web searches, the user's
  own footage, stills, generated images and HTML scenes instead.
