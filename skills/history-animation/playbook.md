# PLAYBOOK template: staging a history video at reference level

**What this is.** A story-editor study of OverSimplified-style reference videos, turned into checkable staging rules.
It was built for the Ottoman film from five references, and is generalized here.

**How to use it.** The reference study (reference-study.md) redoes this study on the project's references and
writes `plan/PLAYBOOK.md` for the current topic. Keep this file's structure (parts A–E):
- replace the numbers and timestamps with your own measurements;
- replace the "Example (Ottoman)" lines with the beats of your script;
- keep every **override**.

The overrides always beat what the references do.

**Overrides (apply everywhere below):**
- Mean shot length ≥ 4.5 s per chapter. No shot < 2 s except ≤ 2 single-word punches per chapter. New info is held
  ≥ 1.5 s. At most one gag per 3 s.
- **Text budget:** only these are allowed:
  - the date badge;
  - a name tag on first appearance;
  - numbers the narrator says;
  - map labels for places named.

  Where a reference uses captions, speech bubbles, title cards or stamps, we use acting, props or staging instead.
  These spots are marked ⚠TEXT below.
- Maps colour only the named polities (≤ 3–4), with labels ≥ 54 px written on as named. One idea, one framing.
- No loops. Pose-to-pose motion (see quality.md).

## 0. Method and evidence
- **Evidence per excerpt** (named `<KEY> <mm:ss> <beat>`):
  - stills at about 2 per second over 30–60 s (`get_video_frames` with from/to or times);
  - the transcript lines over it (`get_video_transcript`);
  - cut times (`studio_analyze_media` on the downloaded reference, about ±15 %: flash frames add cuts, soft pops
    are missed).
- Timestamps are written as absolute **video mm:ss**.
- Give each reference a short KEY and rank it. In the Ottoman study:
  - ROME = CHINA (same studio look) > NAP > RUS ≈ ISR;
  - the RUS/ISR "narrator doll on a flat grey card next to a painting" shots were the weakest material. Never copy
    that format.

| Key | Video (Ottoman study) | Excerpts studied |
|---|---|---|
| ROME | The ENTIRE History of ROME | 07:15 kings speed-run · 10:00 expansion · 13:20 reforms + murder · 20:40 betrayal/ambush |
| CHINA | The ENTIRE History of CHINA | 06:00 unification + emperor's death · 11:15 court institutions · 23:00 alliance + betrayal |
| NAP | The Napoleonic Wars Explained | 00:00 cold open · 08:30 Austerlitz · 11:20 blockade + massacre · 26:15 death + closing |
| RUS | 1500 Years of Russian History | 05:20 a tsar's wife's death, terror, son's murder · 09:20 reforms + new capital |
| ISR | 2000 Years of Israel History | 03:00 siege + fortress · 11:20 religion · 27:20 partition |

---------------------------------------------------------------------------------------------------------------------

## A. Pacing numbers

### A1. Shot length (measured: 16 excerpts, 41 min, 480 shots; map crop-jumps count as cuts)
| Video | Shots | Mean | Median | p25–p75 | < 2 s | > 8 s | Longest |
|---|---|---|---|---|---|---|---|
| ROME | 156 | 3.8 s | 3.1 s | 1.7–5.2 | 31 % | 9 % | 15 s |
| CHINA | 102 | 4.4 s | 3.8 s | 2.1–5.0 | 23 % | 13 % | 26 s (map sequence with live props) |
| NAP | 107 | 5.7 s | 4.3 s | 1.4–7.6 | 29 % | 22 % | 27 s (deathbed, tragedy number) |
| RUS | 46 | 6.5 s | 6.5 s | 2.9–8.9 | 9 % | 28 % | 22 s |
| ISR | 69 | 6.7 s | 5.9 s | 2.6–8.4 | 16 % | 32 % | 28 s |
| All | 480 | 5.0 s | 4.0 s | | | | |

Pace follows tone:
- comedy and explainer stretches cut every 2–4 s;
- battles run 4–7 s;
- sombre beats slow to 8 s and more, with single long holds (the NAP deathbed is 2 shots in 27 s; its death-toll
  shot is one 27 s hold).

> **Our target (override): mean ≥ 4.5 s per chapter**:
> - comedy/explainer 3–5 s, with events inside held shots;
> - battle 4–6 s;
> - sombre 6–12 s.
>
> The references cut faster than our viewers can follow with a dense VO: a first-time viewer must understand every
> shot.

### A2. Share of screen time by shot type (hand-tallied at 0.5 s, around map-heavy beats, so the map share is an upper bound)
| Shot type | ROME | CHINA | NAP | RUS | ISR | Pooled |
|---|---|---|---|---|---|---|
| Map take (incl. characters/props on the map) | 9 % | 33 % | 18 % | 21 % | 8 % | ≈ 19 % |
| Character scene (acting in a set) | 63 % | 46 % | 52 % | 46 % | 37 % | ≈ 50 % |
| Gag cutaway (anachronism, metaphor, mascot aside) | 23 % | 14 % | 14 % | – | – | ≈ 13 % |
| Diagram / set piece / counter / text card | 5 % | 5 % | 14 % | 29 %* | 50 %* | ≈ 16 % |
| Title card | – | – | 1 % | 4 % | 5 % | ≈ 2 % |

\*This row is mostly the weak narrator-beside-a-painting format.

> The Ottoman v1 was about 80 % map. **Targets: map 20–25 % (≤ 40 % in any chapter), character scenes 45–55 %, gags
> 10–15 %, diagrams/set pieces/number shots 10–15 %.** ⚠TEXT: no title cards.

### A3. How long a map take lasts
- **A single map shot runs 3–8 s (median about 5 s).** The longest (ROME 10:09–10:23, 14.5 s) has a marching army
  crossing the map the whole time.
- **A map sequence (several crops cut together) runs up to about 30 s, but only with a new event every 2–4 s.** In
  CHINA 06:17–06:47, each state dies by a different prop: a fist, a river, a swarm, a broom, sunglasses.
- A character or set shot always follows, typically after 8–15 s of map.
- **A "new event" is a change in meaning, not just motion:**
  - a new owner;
  - an arrow drawn;
  - a prop that acts;
  - a face reacting;
  - a character entering;
  - a crop jump;
  - a badge change.

### A4. How cutaways are motivated (every cut lands on its trigger word)
1. **A named person:** a portrait or character, with a name tag on first appearance.
2. **A concrete physical detail:** "frozen ponds" cuts to the ice at ground level; "build a ramp" to the
   ramp-building scene.
3. **A human reaction or quote:** a screaming senator; a panicking mother. ⚠TEXT: the reaction must be acted, not
   captioned.
4. **A joke or aside:** officials watching football on a modern TV; reforms as a video game.
5. **A number:** a counter, or big numerals.
6. **A consequence:** the mascot alone in the forest after a massacre.

The return to the map is motivated too: the edit goes back the moment geography matters again ("cut off", "south",
"marched on").

### A5. Sentence → screen, worked examples
**CHINA 06:01–07:00, unification: a map sequence broken by one throne-room scene.**

| VO | Screen |
|---|---|
| "in 256 BC they decided to clean up the map" | map of 7 states with faces; the date badge slides in |
| "kicked the helpless king off the throne" | crop jump to the tiny state, which pops into smoke |
| "stole the sacred cauldrons" | **cut to the throne room**: a soldier drags a cauldron while the king protests (⚠TEXT: the reference uses a speech bubble; we act it) |
| "By 230 BC…" | back to the map, a closer crop; the badge changes |
| "crushed / flooded / steamrolled X, Y, Z" | a different prop per state: a fist slams, a river snakes over, a swarm pours in, a broom sweeps |
| "surrendered without firing an arrow" | the face puts on sunglasses → **cut** to the gate opening, the king in shades waving a white flag |
| "crowned himself emperor" | the portrait stack: the new portrait slides in; the badge updates |

**NAP Austerlitz (90 s):** 42 s of map in 6 takes, and 48 s of ground in 9 shots.
- Units are bubble clusters, and flags work as the legend.
- Arrows are drawn on with a stroke.
- The fog and the ice get their own establishing shots.

**ROME, the reformer is murdered: abstract system → metaphor chain → death → reaction.**
- Calendar mess becomes a clean calendar.
- Reforms become a video game collecting pickups.
- Absorbing offices becomes agar.io eating "the senate".
- **One hat per word** stacks on his head.
- He sits on the throne fanning trading cards.
- Senators sweat, then stab him, and one wipes his dagger.
- Ironic exteriors and a crying crowd follow.

---------------------------------------------------------------------------------------------------------------------

## B. Beat → staging
For each beat type: how the references stage it, then **the pattern to borrow (⇒)**. Then list YOUR script's beats
under each.

### B1. Death of a ruler or person: ALWAYS a character beat, never a map
Four registers:
- **Comic** (minor or mythic figures): under 3 s, one visual punchline. ROME: lightning, then a skeleton.
- **Grotesque-ironic** (3–4 shots). CHINA 07:49–08:18:
  1. the doctor hands over the mercury;
  2. the emperor chokes against a magenta void;
  3. X-eyes, as **the badge slides in on the death**;
  4. **his hat falls alone into the empty frame**;
  5. then the cover-up: the corpse in a fish cart, the heir fading into a ghost.
- **Sombre:** a long-held set, no jokes, fade to black. NAP deathbed: a wide shot, then a closer one on the same
  set, 27 s in 2 shots. RUS: a candle-lit funeral set with a long hold. ⚠TEXT: NAP fades last words in as script; we
  use the date badge and acting only.
- **Violent:** show the act in-scene, then the aftermath (ROME: stabbing, wiping the blade, silhouettes crossing).

⇒ **"The empty hat":**
1. a close on the person (2–4 s);
2. the death (eyes close, a collapse, a ghost fade or an empty frame);
3. **an object left behind** (turban, crown, sword, empty throne or bed), held 1.5–2 s;
4. the badge updates on the year;
5. **a consequence shot** (mourners, a rival grinning, an heir looking up).

A map is allowed only after this, to show what changed.

*Example (Ottoman):* "Mehmed II dies, 1481":
- v1: a map with a dozing face;
- re-stage: the campaign tent, the doctor's cup tips, his turban rests on a cushion, the badge reads 1481, then a
  cut to his two sons glaring at each other.

### B2. Succession / new ruler intro
The references use:
- a crown or hat transfer as an action (CHINA: a giant hand drops the hat on a toddler);
- a new close-up on the SAME throne, with a distinct silhouette for each ruler and one prop for his single deed
  (ROME: seven kings in about 60 s);
- puppet framing (looming shadows at the window);
- a portrait-stack card;
- a name tag beside the head on first appearance.

⇒ A recurring **throne set** (same angle each time) where each ruler sits for his intro. A name tag on his name, and
**one personal prop or trait**. Child or puppet rulers get the hat-drop or looming silhouettes. The portrait stack
tracks the dynasty, with the plaque name only on first appearance (⚠TEXT).

### B3. Battle won or lost
The references:
- intercut a schematic battle map (bubble units, flags as the legend, arrows drawn on) with ground vignettes (an
  envoy, fog, a charge, the guns, the ice breaking). This is NAP;
- or stage an ambush entirely on the ground as close-ups, with a **black frame on the impact**. This is ROME.

⇒ **The 5-beat battle:**
1. an establishing ground shot: terrain and weather, 3–4 s;
2. the battle map, 5–8 s: units, flags, the first arrow;
3. 2–3 ground vignettes, each tied to a VO detail;
4. the map result: arrows, an owner flip;
5. a reaction or consequence.

At least 40 % of the battle's screen time is on the ground. Use a hard black or white frame on the killing blow.

### B4. Siege
The references:
- establish the fortress as a set: defenders inside, a mass of besiegers outside;
- then show **the method as its own scene** (ISR: the ramp built by tiny workers, with a ton counter);
- then the fall as a chaos wide, then the count.

⇒ The fortress set → the defenders' faces → the besiegers' mass → **the method scene** (cannon, mine, ships over land,
ramp) → a counter for duration or size (only if the number is spoken) → the fall → the consequence (a flag change on
the walls, the new ruler entering).

### B5. Betrayal, alliance or treaty
The references:
- **Alliance:** a handshake close-up while a third party watches, then a map squeeze (two swords from both sides).
- **Hubris before betrayal:** a party gag.
- **The betrayer revealed:** a cut to his face doing a tell (in a bush, a smirk), then the act.
- **Treaty:** a table with the map *lying on it*, and each side reacts.

⇒
- **Treaty:** a table set, a document and the signatures, a reaction, then the map consequence.
- **Alliance:** a handshake, then the pincer on the map.
- **Betrayal:** show the trust first (a toast, a hug), then the betrayer's tell, then the act.

⚠TEXT: the references caption the reactions; we act them.

### B6. Reform, institution or abstract system
**Turn the system into a physical metaphor, one per clause.** In the references:
- calendar, video game, agar.io, hats, trading cards (ROME);
- a cycle shown as a loop of court scenes (CHINA);
- a harbour fence closing for a blockade (NAP).

⇒ One concrete everyday object or game that behaves like the system, in a set, used by a character. A cycle is
shown at least twice so the viewer learns it. ⚠TEXT: the references name factions with label arrows. We name them
only if the narrator does, as a first-appearance tag; otherwise it's costume and props.

### B7. Economy and money
⇒ Coins, scales, a ledger or a chest as props. A meter that fills or drains visibly. One character (the treasurer)
reacts. Debasement means coins visibly shrinking.

### B8. Revolt
NAP Madrid: citizens with kitchen knives, soldiers fire, an impact frame, then **a silence shot** (the mascot alone).

⇒ A crowd **with improvised weapons** (it reads as "the people" instantly), their grievance prop (bread, a tax note),
the authority's response, then a consequence or silence. A recurring rebel colour or prop.

### B9. Time skip
The references use:
- a date badge that slides or changes on the spoken year;
- a speed-run timer gag;
- a recurring progress map.

⇒ The badge always updates on the spoken year. For skips of more than 30 years, make **one held montage shot**: the
same set aging in place (banners, beards, buildings) while the badge counts, with events inside one shot ≥ 4 s.
⚠PACING: no 1 s montage cuts.

### B10. Territory gained or lost
**Every acquisition gets a different verb-prop, never the same zoom.** The references use:
- a fist, a broom, a swarm (CHINA);
- a marching army recolouring as it goes (ROME);
- territory as bar snacks (ROME);
- a loser's face being eaten (CHINA).

⇒ Keep a verb → prop lexicon and never repeat a verb within a chapter:
| Verb | Prop |
|---|---|
| conquer | boot stamp |
| absorb | the blob eats the shape |
| vassalize | the ruler bows; a chain to the capital |
| annex | the border is stitched closed (⚠TEXT: no "ANNEXED" stamp) |
| lose | a piece cracks off and floats away |
| sold / ceded | a price tag (no text) or a handshake over the shape |
| independence | the shape stands up with its own flag |

### B11. Foreign power intro
The references:
- put big titles over newcomers in costume (⚠TEXT: not allowed);
- pop flags in, one per spoken name;
- show a typical soldier figure, or ships sliding in.

⇒ On first mention: a **line-up of its people in national costume**, plus its flag popping in on the name. If the
narrator names it on a map, it gets a map label. Its colour and flag stay fixed for the whole video.

### B12. Religious topic
⇒ Treat it through **people choosing or acting**: a conversion, a decree, a pilgrimage, a building whose light
changes. Use respectful sets, and never joke about the sacred itself; the comedy goes to the politics around it.

### B13. Tragedy or atrocity (sombre)
The references:
- slow down and hold (NAP: one 27 s shot, the mascot silent in front of a wallpaper of the fallen, the number on the
  spoken word);
- show violence briefly, then aftermath and silence;
- contest the number honestly (ISR: the counter climbs to the ancient claim, then ticks DOWN to the modern estimate
  on "modern historians think").

⇒ No gags from 20 s before to 10 s after. Shots of 6–12 s, with slow push-ins or none, and a darkened palette.
**One symbolic object or a lone figure**, not gore. The number shows its uncertainty. Fade to black, or hold the
silence. No mascot.

### B14. Chapter opening and closing
- **Video cold open:** NAP uses 6 flash-forward shots of 1–2 s. ⚠PACING: we make it 2–3 held shots of ≥ 2 s each,
  with events inside them.
- **Chapter openings** are a new set plus the badge.
- **Closings:** a callback to the opening image, a legacy object, or an unresolved question.

⇒
- **Open each chapter on an establishing set plus the date badge, never a map zoom.** The map comes second.
- **Close on a character's reaction or a carry-over object** (a key, a crown, a cannon).
- Video level: the closing image calls back the opening image.

### B15. List of items ("they take X, Y and Z")
⇒ One pop or vignette per item, on each word onset (0 to +33 ms), **accumulating** on screen (a stack, a row, a pile)
so the list reads as a total. Items appear INSIDE one held shot: they are not separate cuts.

### B16. Number or statistic
⇒ One number per shot: a counter that ticks and stops on the spoken figure, or big numerals with a unit icon (skull,
coin, soldier, ship). A swarm when size matters more than the figure. Side-by-side bars for comparisons. Disputed
numbers show the range or the revision. Numbers appear only if the narrator says them.

---------------------------------------------------------------------------------------------------------------------

## C. Recurring devices

### C1. Name tags
- On every major named person's FIRST appearance, on the word. Never on later appearances.
- Style: a small role word over the name, tilted. It enters with an eased pop and never covers a face or the badge.
- Hold it ≥ 1.5 s.

### C2. Running gags and callbacks
The references:
- NAP: a Caesar image as the thematic spine and bookend; a mascot reacting at the edge; cold-open shots reused in
  context;
- CHINA: verbal refrains with a visual payoff.

⇒ **Pick 2–3 for the topic, and plant and pay them off.** Typical choices:
1. a recurring prop tied to an institution, which changes state at each turning point;
2. an aging set (the throne room across centuries);
3. a bookend between the opening and closing images.

An optional silent mascot is never present in sombre beats.

*Example (Ottoman):* the Janissary soup cauldron (overturned at each revolt, cold in 1826); the aging throne set; the
1299 opening map, returned at the end.

### C3. Visual metaphor catalogue (verb → image; never reuse one in the same video)
| Image | Meaning |
|---|---|
| fist | crushed |
| broom | swept away |
| sunglasses + white flag | cool surrender |
| two swords squeezing | pincer / alliance |
| horses trampling | invasion |
| fill eating a shape | conquest |
| hat falling into an empty frame | death |
| ghost fade | forced suicide |
| looming silhouettes | puppet masters |
| slot machine | nepotism profits |
| modern TV | officials lazing (anachronism) |
| video-game pickups | reforms |
| agar.io | absorbing power |
| hats stacking | collecting offices |
| trading cards | powers |
| bar snacks | conquests |
| psychedelic map background | frenzy |
| harbour fence closing | blockade |
| ice cracking | trap |
| map shape sailing off in a boat | withdrawal |
| counter climbing | effort / toll |

⇒ About one metaphor per 30–45 s in comedy chapters, none in sombre ones.

### C4. Sets
- Use a small number of reusable sets, each with a strong colour key. The mood comes from the palette:
  - warm gold for power;
  - purple or magenta for madness and death;
  - grey and rain for doom;
  - black for sombre.
- Abstract colour fields for close-up and gag beats read instantly.
- ⇒ Build **8–10 reusable sets**, and vary them with lighting, decoration or age. No set appears more than about 6
  times unchanged.
- *Example (Ottoman):*
  - the throne room and council;
  - the harem corridor;
  - the barracks kitchen;
  - the campaign tent;
  - the city walls;
  - the battlefield;
  - the galley deck;
  - the bazaar or port;
  - the conference table;
  - a dark void.

### C5. Transitions
- **Hard cut:** about 90 % of transitions, landing on the word and often on an action.
- **Crop-jump cuts on maps** instead of animated zooms.
- **Match cuts** on the same object (map ice → ground ice).
- **Dissolves only for memory, identity, legacy or death.**
- A white flash into explosive violence; a black frame on an impact.
- A whip pan, page curl or iris: rarely.
- A thought cloud into imagination.

⇒ Hard cut by default; at most one special transition per 60 s, each with a meaning.

### C6. Keeping maps lively without zooming
1. Faces on territories that ACT (squint, smirk, get squashed), only when tied to the VO.
2. Props acting on the map.
3. Characters standing on the map.
4. Flags as the legend, popping in per spoken name.
5. Crop-jump cuts instead of zooms. When the camera moves, it is one short step, held afterwards.
6. Arrows drawn on with a stroke, never sliding in.
7. The map background swaps for mood.
8. Intercut with the ground every 5–10 s during campaigns.
9. The map as an object in a scene (on a treaty table, in a general's hands).

⇒ **Map grammar:**
- at most one camera move per map shot;
- a new event every ≤ 3 s;
- ≤ 8 s per shot;
- at least every third map shot has a character, prop or flag acting;
- faces only when the polity feels something tied to the VO;
- **only the named polities coloured, labels ≥ 54 px.**

### C7. Accents
- Hit frames on percussive words (a burst on a cannon; a white or black frame on impacts).
- Silence and stillness before and after sombre reveals.
- Counters tick and stop on the number.

⇒ Every accent lands 0 to +33 ms after its word onset, with at most one accent per sentence. ⚠TEXT: no speech bubbles
or typed captions.

---------------------------------------------------------------------------------------------------------------------

## D. Smoothness (measured by per-frame difference at the native frame rate)
Key: `#` = fast motion, `+` = easing tail, `.` = dead hold.
```
map + fist:   ################++++++++++.......(1.5 s hold).......####################.....++..
character:    ...........(0.75 s hold)...........##########################+++++++++++++++++++++++++
deathbed:     ......................................(3 s, completely still).....................
rain/ambush:  ######################++++####+#++++##+++#++###  (continuous rain layer + acting)
```
What makes it smooth:
1. **Pose-to-pose.** Eased moves of 0.25–0.5 s on 1s, a 0.3–0.8 s ease-out tail, then a dead hold of 0.75–3 s.
   Motion clusters on the word.
2. **A mostly locked camera.** When it moves, it's one slow push or a short step, then it holds.
3. **Acting by swaps** (mouths, eyes, brows, sweat). Body and arm moves are tweened.
4. **One living layer in long holds** (rain, fog, candles): subtle, low-amplitude, never a visible cycle.
5. **Entrances overshoot a little and settle.** Exits are quick (0.25 s) or a cut.
6. **Cuts replace camera moves.**

Avoid:
- repeated zoom-in → hold → zoom-out on the same map;
- continuous slow drift ("screensaver");
- static narrator-plus-picture holds;
- ambient loops with a visible period;
- linear tweens and dead stops;
- several things moving at once without a focal point.

Full rules: quality.md.

---------------------------------------------------------------------------------------------------------------------

## E. Top rules (each is checkable on a contact sheet, a shot list or the cue list)
**Pacing**
1. Mean shot ≥ 4.5 s per chapter (sombre chapters 6–9 s). No shot < 2 s except ≤ 2 single-word punches per chapter.
2. Map share ≤ 25 % overall and ≤ 40 % per chapter. Character scenes ≥ 45 %.
3. No map shot > 8 s; no unbroken map sequence > 25 s.
4. Inside a map take, a new event at least every 3 s. Motion alone doesn't count.
5. At most one camera move per map shot, and no zoom-out undoing a zoom-in. Reframe with a crop-jump cut.

**Beats**

6. Every named person's death is a character beat ("empty hat", ≥ 4 s). A map shows only the consequence.
7. Every new ruler gets a throne-set intro, with a name tag on the word and one personal prop or trait.
8. Every battle uses the 5-beat pattern, with ≥ 40 % on the ground.
9. Every siege shows the method as its own scene, plus the fall or consequence.
10. Every treaty or alliance is staged with people (a table, handshake or document, plus a reaction). The map shows
    only the result.
11. Every institution or abstract system gets one concrete metaphor set, used by a character. A cycle is shown twice.
12. Every first mention of a foreign power gets its people in costume plus its flag. The colour and flag are fixed for
    the video.
13. Every spoken list of 3+ items gets one pop per item on each word, accumulating, inside one held shot.
14. Every spoken number that is the point of its sentence gets a number shot. Disputed numbers show the range.
15. Every time skip of more than 10 years updates the badge on the spoken year.

**Tone**

16. Sombre beats: no gags from 20 s before to 10 s after; shots ≥ 6 s; a darkened palette; one symbolic object or a
    lone figure; a fade or held silence; no mascot.
17. Comedy density: at least one gag or metaphor per 45 s in non-sombre chapters, and at most one per 3 s. No
    metaphor is used twice in the video.
18. Every cutaway is motivated by one of the six triggers, and lands 0 to +33 ms after the trigger word.

**Craft**

19. Chapters open on an establishing set plus the badge, and close on a character reaction or a carry-over object.
20. Hard cuts by default. At most one special transition per 60 s, with a meaning. Dissolves only for memory,
    identity or death.
21. Pose-to-pose motion: 0.25–0.5 s eased moves, holds ≥ 0.75 s, overshoot ≤ 4 %. No linear tweens, no drift, no
    loops. One focal motion at a time.
22. The text budget: badge, first-appearance name tag, spoken numbers, named map places. Nothing else; at most one
    text element besides the badge. Tags never overlap faces or the badge.
23. Map faces only when the polity reacts to the VO. Only the named polities are coloured (≤ 3–4), with labels
    ≥ 54 px. At least every third map shot has a character, prop or flag acting.
24. Reuse about 8–10 core sets. No set appears more than about 6 times without a visible change.
25. 2–3 running devices are planted and paid off, including a bookend between the opening and closing images.

### Quick check: v1 mistake → re-stage (Ottoman examples)
| Beat | v1 (rejected) | Re-stage |
|---|---|---|
| "Mehmed dies in 1481" | map, dozing face | tent, the cup tips, the turban on a cushion, badge 1481, the sons glare |
| "Constantinople falls, 1453" | zoom on the city | walls set → the giant cannon → ships dragged overland → the fall → the sultan rides in |
| "Janissaries" | label on the map | a boy collected from a village → barracks kitchen → the cauldron (running device) |
| "reaches Vienna (1529)" | zoom out to show the extent | the blob absorbs Hungary → rain and mud set, cannons stuck → the sultan turns back |
| "Karlowitz 1699" | border redraw | conference table with the map on it; a pen signs; Hungary floats off the shape |
| a genocide | map with arrows | sombre sequence: deportation column, desert, one family's object, the honest number range, fade |
