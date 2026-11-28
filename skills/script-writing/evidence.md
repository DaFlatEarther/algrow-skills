# EVIDENCE: the corpus and the measurements

Nothing in this skill is estimated. This file records where each number came from and how to re-measure.

## Corpus
Seven published videos by **George Blackman** (professional YouTube scriptwriter), their auto-captions turned into
plain text in 2026-09. **12,094 words / 53:55 of finished, published script.** Read any of them with
`get_video_transcript` (they double as worked examples: each video demonstrates its own technique on itself).

| Topic | Video | ID | Runtime | Words | WPM |
|---|---|---|---|---|---|
| script format | Viral YouTube Scriptwriter Reveals Simple Writing System | 0SOLfLj1Zo8 | 6:02 | 1,420 | 235 |
| hook tightening | YouTubers who fix this get higher retention | 7gEpGrsTnfc | 5:20 | 1,159 | 217 |
| end-screen CTA | The Clever Way Smart YouTubers Make Viewers BINGE | n1AAnYVbeNI | 6:05 | 1,401 | 230 |
| AI script process | How I Use Claude For YouTube Script Writing (2026) | oIve2Sl2ZKA | 9:50 | 2,206 | 224 |
| project setup | The Exact Claude Project Setup For YouTube Script Writing | y2EN4rp2Zmk | 8:09 | 1,787 | 219 |
| post-hook / segment one | This is boring, but it fixes 95% of YouTube scripts | R_yFud8E6Hs | 8:42 | 1,978 | 227 |
| payoffs | Viral YouTube Scriptwriter: THIS Makes Your Videos Boring | 4_-emznzHSs | 9:47 | 2,136 | 218 |
| | | **TOTAL** | **53:55** | **12,094** | **224** |

**Caveat:** these are auto-captions, so punctuation is inferred and rare words are sometimes mangled. Sentence
boundaries are approximate, which moves sentence-length statistics by a few percent. Word counts, WPM, vocabulary
presence or absence and opener frequencies are unaffected.

## Headline measurements
| Measurement | Value |
|---|---|
| Delivery rate | 224 WPM (range 217–235) |
| Sentences | 548 |
| Mean / median sentence | 22.1 / 20 words |
| Sentence-length deciles | p10 = 8, p25 = 13, p75 = 28, p90 = 39, max = 96 |
| Connective openers | **48.5%**: And 13.0%, So 12.8%, Now 12.1%, But 10.6% |
| + Because / Well / Okay | ~55% |
| Second person | 535 uses = 4.4 per 100 words (bare "you" 342 = 2.8) |
| Contractions | 3.4 per 100 words |
| Questions | ~9% of sentences (6–12% per video) |
| `right?` tags | 16 |
| Self-references | 42 (~6 per video) |
| **Em-dashes** | **0** |
| "It's not X, it's Y" | 2 (both while demonstrating it as a defect) |
| `so [viewer outcome]` stakes clauses | 12 |
| Hook length | 20–40 s / 74–144 words / 3–6 sentences |
| Segments per 6-minute video | 5–6 → a payoff every 60–90 s |
| End screen link → curiosity → promise | **7 of 7 videos** |
| Longest run of similar-length sentences (within 2 words) | 4 |

## How the ban list was made
A candidate list of common generated-text markers was tested against all 12,094 words; only words with **zero
occurrences** were banned. Words that did appear (`ultimately` 8, `comprehensive` 6, `essentially` 4, `crucial` 2,
`elevate` 2, `journey` 2, `resonate` 2, `arguably` 2, `fundamentally` 2) are explicitly allowed, so the natural
voice isn't stripped by over-correction.

## Re-measuring, or measuring a channel's own voice
1. Take up to five of the channel's videos (more averages the patterns out) and read them with
   `get_video_transcript`. Auto-captions repeat lines as they scroll: if a transcript reads doubled, remove the
   overlap before counting, or every ratio is corrupted.
2. Count as `voice.md` ("Checking a draft by hand") describes: words ÷ spoken minutes, sentence lengths and
   deciles, connective openers, second-person words per 100, contractions, questions, em-dashes, ban-list hits.
3. Write the channel's numbers into its rules (`studio_channel`) so the next script uses them.

## Where the process rules come from
The phase order, the "one job per pass" law, the five-reference-script ceiling and the rewrite ratchet come from
the "AI script process" and "project setup" videos, where the writer describes the exact process used for these
same videos. The craft rules (hook, DES, payoffs, CTA) come from the other five.
