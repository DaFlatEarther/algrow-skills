# VOICE — measured targets and the ban list

Every number here is measured from the 12,094-word reference corpus (`evidence.md`). It is the DEFAULT voice.
When the channel has its own voice, measure the same properties on up to five of its transcripts
(`get_video_transcript`) and use the channel's numbers instead; the ban list and the banned moves still apply.

## Targets

| Property | Target | Measured |
|---|---|---|
| **Delivery rate** | **224 WPM** | 217-235 across 7 videos |
| Mean sentence | 22 words | 22.1 |
| Median sentence | 20 words | 20 |
| Short sentences (≤8w) | ~11% | p10 = 8 words |
| Long sentences (≥30w) | ~22% | p90 = 39 words, max 96 |
| Connective openers | **~48%** | 48.4% (And 13.0 / So 12.8 / Now 12.1 / But 10.6) |
| "you" family per 100 words | **4.4** | 535 total (bare "you" 342 = 2.8) |
| "I" per 100 words | 2.0 | — |
| Contractions per 100 words | 3.4 | — |
| Questions | ~9% of sentences | 6-12% per video |
| **Em-dashes** | **0** | 0 in 12,094 words |

**Runtime budgeting: words ÷ 224 = minutes.** A 10-minute video is ~2,240 words.

## The rules that produce the voice

### 1. Chain every sentence to the one before it
Roughly half of all sentences open with **And / So / Now / But** (add *Because*, *Well*,
*Okay* and it is ~55%). Nothing floats free; each line is visibly hooked to the last. This
is the single strongest fingerprint in the corpus.

- **Now,** — starts a new segment or a new idea within one
- **So,** — consequence, or moving to the next step
- **But,** — the pivot, the objection, the twist
- **And,** — piling on, continuing
- **Because** — justifying the claim just made
- **Well,** — answering a question just posed

### 2. Vary sentence length hard
Mean 22, but the spread runs 8 to 39 at the deciles and up to 96. A long explanatory
sentence followed by a four-word one. **Never a run of five similar-length sentences** — it
is the fastest way to sound generated.

### 3. Talk to one person, constantly
4.4 second-person words per 100 (you / your / you're / yourself) — 535 across the corpus,
about one every other line. Bare "you" alone is 2.8 per 100. "Your hook",
"your viewer", "you've probably tried". Never "one might" or "creators should".

### 4. Ask, then answer
~9% of sentences are questions. Two kinds:
- **Structural** — "So what exactly is this mistake and why does it cause such a problem?"
  Then answer it. This is how segments open.
- **Tag checks** — `right?` (16 times), `isn't it?`, `you with me?`, `does that feel at all
  familiar?` These keep it conversational and check the viewer is still with you.

### 5. Demonstrate on the video itself
~6 self-references per video, and this is the highest-trust, lowest-cost move available:

> "Look back at the first segment of this video."
> "For this very script that I'm reading right now…"
> "Watch, I'll do a payoff for this segment right now."
> "I'm trying to do all of the stuff I talk about as I'm talking about it. So if you need
> additional help, just rewind the video and watch these techniques in action."

Prove the technique inside the artefact that uses it.

### 6. Concrete numbers, never vague scale
"40 million views", "over 500 students", "5x", "2 or 3%", "320 minutes", "10kg per month".
Never "a lot of", "many creators", "significantly".

### 7. Show the bad version
The corpus repeatedly writes the WRONG version out in full, then fixes it in front of the
viewer — bloated hooks, stalling tension, summary payoffs. Showing the defect is more
persuasive than describing it, and it is the tension shape (wrong → why → instead) at the
sentence level.

### 8. Speakable, not readable
It will be read aloud. Contractions everywhere (3.4/100 words). Fillers are allowed and
present: "shall we say", "honestly", "look", "I mean", "kind of", "a hell of a lot". Read
every line out loud; if it cannot be said in one breath without stumbling, restructure it.

---

## ANTI-SLOP

### Absolute bans

**Em-dashes.** Zero in 12,094 words. Not rare — absent. Comma, full stop, or restructure.

**The "It's not just X, it's Y" escalator**, especially in triads:

> ❌ "Scripts aren't just words on a page, they're the backbone of your content, the
> blueprint of your brand, and the bridge between you and your audience."

This is the single most recognisable tell of generated writing. Viewers are increasingly
AI-literate and it reads as machine-made on sight.

### Banned vocabulary

Verified absent from all 12,094 words. Every one of these is a tell:

`delve` `robust` `leverage` `landscape` `realm` `testament` `tapestry` `navigate` `unlock`
`seamless` `pivotal` `vital` `myriad` `plethora` `underscore` `harness` `foster` `embark`
`unleash` `revolutionize` `cutting-edge` `dive into` `deep-dive` `ever-evolving`
`fast-paced` `moreover` `furthermore` `additionally` `consequently` `utilize` `facilitate`
`holistic` `paradigm` `synergy` `transformative` `empower` `curated` `meticulous`
`intricate` `nuanced` `profound` `remarkable` `notably`

### Explicitly NOT banned

These appear in the corpus and are fine in moderation — do not over-correct:

`ultimately` (8) `comprehensive` (6) `essentially` (4) `crucial` (2) `elevate` (2)
`journey` (2) `resonate` (2) `arguably` (2) `fundamentally` (2)

### Banned moves

- **Summary payoffs** — recapping information instead of confirming a new position
- **Hype without delivery** — "the solution is so simple I wish I'd known it sooner"
- **Stacked credibility** in the hook — one statement only
- **Metaphor before the hook ends**
- **Like-and-subscribe on the end card**
- **Generic address** — "creators", "one might", "people often" instead of "you"

## Gate

- [ ] Zero em-dashes
- [ ] ≥40% of sentences open with a connective
- [ ] No run of 5+ sentences within ~4 words of each other in length
- [ ] ≥3.5 second-person words per 100
- [ ] No banned vocabulary
- [ ] No "not just X, it's Y" triads
- [ ] At least one self-demonstration
- [ ] Every line survives being read aloud

## Checking a draft by hand (gates G9 and G10)
Count on the draft itself, sentence by sentence (split on . ! ?):
- **Runtime**: words ÷ 224 (or the channel's measured words per minute) = minutes; within 10% of the target.
- **Sentence spread**: mean and median length; p10 near 8, p90 near 39.
- **Connective openers**: share of sentences whose first word is And / So / Now / But (target ~48%, fail under
  40%); with Because / Well / Okay ~55%.
- **"You" density**: you / your / you're / yours / yourself per 100 words (target 4.4, fail under 3.5; bare "you"
  ~2.8).
- **Contractions** per 100 words (~3.4) and **questions** (~9% of sentences).
- **Em-dashes**: count them; any one fails.
- **Banned vocabulary**: whole-word search for every word in the list above; any hit fails.
- **"Not just X, it's Y"**: any "isn't / aren't / not just …, it's / they're …" construction fails.
- **Flat run**: walk the sentence lengths; a run grows while each sentence is within 2 words of the run's first
  sentence. A run of 5 or more fails (the longest run in all seven reference videos is 4, so 5+ is a real
  flatness signal, not normal variation).

