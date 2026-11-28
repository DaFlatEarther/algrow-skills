# Roadmap: plan the shots before animating

The first version of the original film was built from a quick storyboard by 19 parallel builders. It came out
map-heavy, repetitive and too fast, and was rejected. The fix was a real roadmap per chapter, written against the
reference playbook and followed shot by shot. A good roadmap makes the build fast; a vague one wastes hours.
Never animate a chapter that has no roadmap.

## A. Video outline (once): `plan/OUTLINE.md`
- **Arc:** 3-5 lines on the story, the emotional high points and the sombre stretches (no gags 20 s before or
  10 s after a sombre beat).
- **Chapter table:** id, time range, length, a one-line story, the tone (comedy / battle / sombre), the music cue
  family.
- **Cast:** every named person who appears on screen, with the chapter of their first appearance (that chapter
  gets the name tag); design notes: historically grounded clothing, headgear, beard, insignia; one trait per
  person. Note which characters are reused and which must be drawn.
- **Sets:** about 8-10 reusable, each with a colour key and the chapters using it. Vary them by lighting,
  decoration or age; no set appears more than about 6 times unchanged.
- **Polities:** a fixed colour and flag for each, constant for the whole video. List the map extents and years
  needed, with the sources you will draw them from.
- **Running devices:** 2-3 planted and paid off: a recurring prop, an aging set, a bookend image shared by the
  opening and the end.
- **Music plan:** the cue family per chapter, and the OPENING cue chosen on purpose (audio-score.md).
- **Video-level open and close:** the cold open (held shots of at least 2 s, with events inside them); the
  closing callback to the opening image.

## B. Chapter roadmap: `plan/roadmap/chNN.md`
Write it right before building the chapter (you may write the next one while the current one renders).

Inputs: `plan/chNN-script.txt` (times inside the chapter); `plan/PLAYBOOK.md`; `plan/OUTLINE.md`; the previous
chapter's OUT state (its last shot, badge year, music).

### Format (copy exactly; full example below)
```
# Chapter NN: "Title" (film A–B s, chapter 0–D s)

Rules applied:
- <which PLAYBOOK patterns, which beats are character moments, the running device used, how it opens and closes>
- N shots, mean X s; shots < 2 s: k (which, why); map share Y %; text elements: list them.

| # | Time (s) | VO | Shot | Type | Text |
|---|---|---|---|---|---|
| 1 | 0.0–4.4 | "exact VO words of the shot" | set, who, what they DO on which word | character | badge 1451 |
...

**IN state:** what the first frame shows, matching the previous chapter's last frame or a deliberate hard cut.
**OUT state:** the last frame: a character reaction or a carry-over object.
**Reused:** cast, sets and maps from earlier chapters. **New:** what must be drawn (and which pieces are reusable).
**SFX:** only sounds the picture shows (sound → word). **Music:** cue family, entry and exit.
**Reference compares:** for each shot type, the PLAYBOOK timestamp you will compare against in QA.
```

### Rules every roadmap must satisfy (check before you finish it)
**Pacing**
- Mean shot length at least 4.5 s (sombre chapters 6-9 s).
- No shot under 2 s except at most 2 single-word punches.
- If the script tempts you into short shots, MERGE them into one held shot with events inside it (items
  accumulate).

**Comprehension.** Each shot has ONE idea a first-time viewer gets in one glance. New info is held at least
1.5 s. At most one gag per 3 s; never stack a gag on a new fact.

**Story first**
- Every beat about a person (death, decision, betrayal, accession, exile) is a character moment on a set.
- Deaths follow the "empty hat" pattern: the person, the death, the object left behind, the consequence.
- A map shows only consequences.

**Maps**
- At most 40 % of the chapter.
- Each map shot at most 8 s, one idea, one framing, at most one camera move, a new event at least every 3 s.
- Only the polities named are coloured (at most 3-4).
- Labels at least 54 px, written on as named.
- At least every third map shot has a character, prop or flag acting on it.
- Never zoom out to undo a zoom in.

**Text column.** Every entry is one of: the date badge; a first-appearance name tag; a number the narrator says;
a map label for a place the narrator names. Anything else is replaced by acting or a prop. At most one text
element besides the badge at a time (one map's labels count as one).

**Variety.** No staging verb or metaphor repeated within the chapter (metaphors: within the video). Vary the shot
types.

**Edges.** Open on an establishing set plus the badge (never a map zoom). Close on a character reaction or a
carry-over object. The badge year is continuous across the seam.

**Sync.** Every accent names its word. The builder keys it to that word's time, 0 to +33 ms after it starts.

**Accuracy.** Extents, dates, names, flags and costumes are checked. Disputed numbers show the range.

Log in `notes.md`: "chNN roadmap written: N shots, mean X s". Then build-chapter.md.

---

## Worked example: the final chapter of a history film
A real roadmap from the Ottoman film (chapter 20 of 20, the end of the empire), **revised to the current rules**.
The original was written before the text budget and the 4.5 s floor existed. It had 22 shots with a mean of
4.3 s, speech bubbles and "CROWN / CALIPH" labels, orders reading "DEMOBILIZE", three 0.6 s stills and a "THE END"
card. The notes in *italics* show what changed and why: they are the review a roadmap must survive before
building. Use it for the format and the level of detail; the history is just the example.

# Chapter 20: "The End of the Empire" (93.7 s; the last word ends at about 89.7 s, then a 4 s music tail)

Rules applied:
- It opens out of chapter 19's fade to black, quietly: a sombre-to-reflective tone with one light gag (the
  wastebasket).
- **Person beats are character moments:** the three leaders fleeing; the Sultan's government signing (the portrait
  wall); Kemal's turn (torn orders); the last Sultan's exit (the emotional set piece: suitcases, car, battleship);
  the family's exile (station).
- The treaty's partition is a list: one zone per word, accumulating on ONE map shot (PLAYBOOK B15).
- The caliphate is a hat-stand metaphor: the "empty hat" pattern (B1) applied to an institution.
- The population exchange is told with people: two travellers passing, then a lone traveller at the rail.
- **The ending is the BOOKEND** (rule 25): the opening map from chapter 1 returns. The three closing nouns become
  three vignettes inside one held shot.
- 18 shots, mean 5.2 s. Shots under 2 s: none. Map share about 21 % (shots 4, 7, 13, part of 17).
- **Text elements** (one at a time besides the badge): the badge (1918 → 1922 → "1299 – 1922"); the tag
  "SULTAN / MEHMED VI" (his first appearance); the numerals "156" and "1.5 MILLION"; map labels GREECE, ITALY,
  FRANCE, ARMENIA, ANKARA, REPUBLIC OF TURKEY (all named in the VO). One map's labels count as one text element.

| # | Time (s) | VO | Shot | Type | Text |
|---|---|---|---|---|---|
| 1 | 0.0–2.0 | "The empire loses the war." | Fade up from black on the hospital set (the running "sick man" device from ch17/18). The patient's monitor line flattens softly on "loses"; hold. | metaphor, quiet | badge 1918 |
| 2 | 2.1–6.7 | "The three men who ran it leave on a German boat the night the armistice is signed." | Night on the Bosphorus: a small German boat slips away. Three silhouettes at the stern; one looks back at the city lights on "night". Long still hold on the wake. *(Original had name labels on the three: removed. They were tagged at their first appearance in an earlier chapter, and the VO doesn't name them here.)* | character | — |
| 3 | 6.7–10.0 | "Allied troops occupy Istanbul," | Street below the mosque skyline: British, French and Italian soldiers march through left to right. A citizen in a doorway watches and slowly closes his shutter on "occupy". | ground | — |
| 4 | 10.0–16.4 | "and the peace treaty on offer would have divided Anatolia itself between Greece, Italy, France, and an Armenian state." | Map, one framing on Anatolia. It starts neutral parchment, with the label ANATOLIA writing on at "Anatolia". Four zones wipe in, one per word (Greece → Italy → France → Armenian state), each with its colour and a ≥ 54 px label writing on. Every other neighbour stays neutral. The remaining core is left pale and shrinks visibly by contrast. Hold 1.5 s on the full partition. | map + list | 4 zone labels (named) |
| 5 | 16.4–22.5 | "The Sultan's government signs it, and that's what finally finishes the dynasty, because it costs them the country." | A gallery wall of the dynasty's portraits; below it a delegate signs (anticipation → pen stroke on "signs"). On "finishes" a crack runs across the portrait row. On "costs" the first sultan's portrait (the ch01 founder) swings crooked; hold. | character + callback | — |
| 6 | 22.5–29.3 | "Mustafa Kemal, sent east to supervise demobilization, organizes resistance instead," | Samsun quay: a small ship docks and Kemal steps off holding sealed orders (a wax seal, no words). He looks inland, then tears the orders in half on "instead". Behind him, men take up rifles on "resistance". *(Shots 6 and 7 were merged: they were 3.5 s and 3.3 s, and one held scene reads better. "DEMOBILIZE" on the orders was removed.)* | character | — (Kemal was tagged at his first appearance in an earlier chapter) |
| 7 | 29.3–33.5 | "and by 1922, a new assembly in Ankara has driven the Greeks out of Anatolia." | Map (the same framing as shot 4): ANKARA labels and pulses once on "Ankara". Its colour spreads west; the Greek zone recedes into the sea on "driven out". The badge flips to 1922 on "1922". | map | badge 1922, ANKARA |
| 8 | 33.5–38.5 | "On the 1st of November, 1922, that assembly abolishes the Sultanate." | The Ankara assembly hall: deputies raise their hands in a wave. Kemal (civilian suit) lifts a small model throne and drops it into a wastepaper basket on "abolishes", with a dry look to camera. | character gag | — |
| 9 | 38.6–46.3 | "16 days later, the last Sultan, Mehmed VI, walks out of Dolmabahçe Palace with a few suitcases, gets into a car," | One wide set: the palace steps on the left, a car at the kerb on the right. Mehmed VI walks down slowly with two suitcases, and the tag "SULTAN / MEHMED VI" pops on "Mehmed". He stops on "Palace" and looks back up at the façade (a 1 s hold). A British officer opens the car door on "car"; he gets in; the door shuts. *(Shots 10 and 11 were merged into one locked wide shot.)* | character | tag |
| 10 | 46.3–50.9 | "and is driven down to a British battleship that carries him to exile." | The quay: the car pulls up beside the battleship's launch. On "exile" the battleship slides out to sea. A long still hold on the wake. | set | — |
| 11 | 50.9–59.6 | "The caliphate goes too, 16 months later. That's the religious title, head of the Muslim world, which the Sultans had been holding alongside the throne." | A hat stand in an empty palace room, with the caliph's turban on it. On "religious title" soft window light falls on it. On "alongside the throne" a faint ghost of the crown appears on the empty peg beside it, then fades. The turban lifts off and drifts out of frame; hold 1.5 s on the empty stand (the "empty hat"). *(Shots 13 and 14 were merged; the "CROWN"/"CALIPH" labels were removed, since the narrator explains it. The badge does NOT change: no year is spoken, and jumping to 1924 and then back to 1923 would confuse.)* | metaphor | — |
| 12 | 59.6–66.2 | "156 members of the family are stripped of their citizenship and put on trains at a few days' notice." | Sirkeci station platform: the family with luggage, children holding hands. "156" rises in big numerals on "156" and holds 2 s, then fades. An official stamps the passports twice on "stripped" (wordless ink marks). The train whistles (SFX) and pulls out on "trains". | character + number | 156 |
| 13 | 66.3–70.5 | "The Treaty of Lausanne gives the new Republic of Turkey full sovereignty." | Map, the same framing: the borders settle into their modern shape with one eased motion. REPUBLIC OF TURKEY writes on at "Republic of Turkey". The partition zones from shot 4 are gone. | map | label |
| 14 | 70.5–74.2 | "It also arranges a population exchange sorted by religion." | The Aegean from above: two ships pass each other, one heading each way, both decks crowded. | set | — |
| 15 | 74.2–81.1 | "Around a million and a half people are moved, including Christians who only spoke Turkish and Muslims who only spoke Greek." | A quay with two gangways: a Christian woman boards one ship while a Muslim man leaves the other. They pass and pause; each turns and waves goodbye to the same neighbour on shore. "1.5 MILLION" on "million and a half", held 2 s. *(The speech bubbles "Merhaba!" / "Γειά σου!" were removed: the shared neighbour and the backward glances carry it.)* | character + number | 1.5 MILLION |
| 16 | 81.1–84.8 | "Most had never seen the country they were sent to." | One traveller at the ship's rail, looking at an unfamiliar coastline; held, nearly still (smooth noise ≤ 1 px on the coat). | character | — |
| 17 | 84.8–89.7 | "623 years, and it ends with an old man, a car, and a boat." | BOOKEND: a hard cut to chapter 1's opening map with the founder (a frozen frame). The badge stretches to "1299 – 1922" on "623 years". On "old man", "car" and "boat", three small framed vignettes (Mehmed VI's face, the car, the battleship) slide in one per word, accumulating in a row over the map. *(Originally three 0.6 s stills: merged into one held shot.)* | callback + list | badge |
| 18 | 89.7–93.7 | (music tail) | The vignettes hold; the boat vignette's ship sails out of its frame. Slow fade to black on the last chord. *(A "THE END" card was removed under the text budget.)* | close | — |

**IN state:** black (chapter 19 ends on a fade to black). The badge stays hidden until shot 1 fades up, showing
1918.
**OUT state:** black, the music decayed to silence exactly on the film's last frame.

**Reused:** the hospital set (chapters 17/18); the portrait wall and the founder's portrait (chapter 1); the cast:
Mustafa Kemal (civilian), Mehmed VI, a British officer, deputies; the era maps for 1918, the 1920 partition zones,
1922 and 1923; chapter 1's opening map frame; the date badge.

**New:** the monitor flat-line; the occupation street; Samsun quay; the torn orders; the hat-stand room; Sirkeci
platform; the two-ships aerial; the two-gangway quay; the rail traveller; the vignette frames. Reusable pieces
(a traveller, a model throne) are kept as their own scene parts for later chapters.

**SFX** (only what the picture shows; peaks -20 to -25 dB; 5 dB lower under the voice): the monitor's soft flat
tone (shot 1, very low); boat engine, low (2); marching boots (3); a shutter closing (3); a pen scratch (5); a
crack (5, on "finishes"); a paper tear (6, on "instead"); a basket thunk (8); a car door shutting (9); a ship horn,
distant (10); passport stamps x2 (12); a train whistle and departure (12); harbour ambience, low (15).

**Music:** the sombre/reflective cue from chapter 19 continues under shots 1-5; the main theme returns softly at
Kemal (6) and carries through the exit (9-10); a sombre cue for the exile and the exchange (11-16); the main
theme's final statement for the bookend (17-18), started at the point in the file that makes its last chord decay
exactly on the film's last frame.

**Reference compares:** character exits and holds: NAP 26:48 deathbed (stillness); a list on a map: CHINA
06:17-06:47; the empty hat: CHINA 08:05; a number on a sombre beat: NAP 27:26; the bookend: NAP 28:08.
