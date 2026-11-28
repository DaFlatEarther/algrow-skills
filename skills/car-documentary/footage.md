# Pictures for a car documentary

The universal method is `visual-sourcing` and `visual-editing`. This file adds what is true of automotive films.

## Specificity over general relevance
The picture must show the MEANING of the line, not just its broad subject.
```
CAR ≠ DASHBOARD          CAR ≠ ENGINE              CAR ≠ BRAKING
CAR ≠ TELEMATICS         TRUCK ≠ ENGINE            TRUCK ≠ TRANSMISSION
ENGINE ≠ ENGINE COMPUTER MECHANIC ≠ SPECIFIC REPAIR
FACTORY ≠ A SPECIFIC MANUFACTURING STEP
DRIVING ≠ BRAKING        DRIVING ≠ ACCELERATION    TECHNOLOGY ≠ A RANDOM SCREEN
CAR ≠ any car footage    BRAND ≠ any footage of that brand    SELF-DRIVING ≠ any driving footage
```
**If the line is specific, the picture is specific.**

By subject:
- **Dashboard** (warning lights, instrument cluster, infotainment, controls): dashboard footage, the cluster, the
  screen, a driver using the controls. Never a generic exterior.
- **Engine** (components, failure, maintenance, inspection): the engine bay, the specific component named (a
  crankshaft, a camshaft, a cylinder head, valve springs, a block), a mechanic inspecting it. Not dashboard footage
  unless the line connects them.
- **Braking**: the pedal, braking action, brake components, a brake inspection. Ordinary driving is not enough.
- **Telematics / data / connected cars / diagnostics**: diagnostic scanners plugged in, tablets, ECU modules and
  connectors, service software, interfaces. Not a highway shot.
- **Repair**: the component, the tool, the actual repair, the mechanic on the relevant system. Match the SYSTEM, not
  just "a mechanic".
- **Manufacturing**: assembly lines, robots, workers, the process named. Match the STAGE: casting, machining,
  assembly and the final line are different claims. A build verb asks for a factory only when the line is about
  making it: "they already build an electric pickup" wants the pickup.
- **Generic B-roll** (driving, commuting, highway, ownership) only when the line itself is general. If you reach for
  generic clips often, the specific search wasn't done.
- **Wrong action is wrong footage**: "the driver brakes" isn't a car cruising; "80 miles per gallon" isn't a
  stationary traffic jam; "carrying paying passengers" isn't inventory parked in a lot (one beat had 38 candidates
  that passed every check and every one was parked stock). Action decides only where the line turns on it: a factory
  line reads as manufacturing whether or not a robot arm is moving in the sampled frames.
- **Wrong entity, model, generation or era**: inside a section about one model, another model is wrong, not "a
  weaker fit". Last year's model on a line about the new one is wrong. A vehicle of another maker with a similar roof
  sensor is wrong. An archive photo of an old street under a line about today is wrong.
- **Geography**: a foreign number plate on a line about one country (a US line, a Japan import) is wrong.
- **Several subjects** in one line (a founder + a car + a robot): cover each across shots.
- **No pun matches**: an abstract word never wins a literal match ("start with the number" ≠ a clipboard; "the
  motor's job" ≠ a construction site). And keep it about cars: no motorcycles, substations, refineries, silos or
  chemistry benches on a car line.
- About half the lines name nothing showable ("story", "years", "point"): match literally where a showable thing is
  in the line (about half the shots), otherwise match the THEME of the surrounding ±30 s of narration. Never fill at
  random.

## The professional editor test
> "Why did you put THIS clip over THIS sentence?"
No strong answer: **reject it.** Never rationalise: "it's close enough", "it's automotive", "it matches the topic",
"the viewer will understand", "we need something here", "there was no better result". Every one of these has
produced something the user caught: a highway aerial under "it is not a material or a coating", a sports car under
"a car sold in America", an excavator under "the motor's job", a rocket launch under "size the turbocharger". Search
again; if nothing fits, use an accurate photo, article or designed treatment.

## Look at the pixels
- The filename is the search query that fetched it, not its content. Real examples: "fuel injector spray" was a space
  shuttle launch; "piston moving cylinder" a hydraulic press; "engine block" a laptop on a recalls website; "compression
  ratio" stock pie charts; "valve timing" a bicycle wheel; "logo building" a sweets factory; "subscribe button" a green
  screen.
- **A small thumbnail is not inspection.** At ~320 px a shuttle launch reads as fuel spray and a racing crash as a
  test track; re-checked at ~450 px or larger, 33 clips in one library turned out not to be about cars at all. Look at
  frames large enough to read, a handful at a time.
- Several frames per clip across the part you use, never only the first: a clip that opens right and drifts is a
  four-second shot of something else. A clip that contains its own cut is two shots (`studio_analyze_media`).
- A dark shot is not a defective shot: a readable night scene is fine.
- Two kinds of evidence must agree before throwing footage out: a sharp shot can read "dark" to a quick glance.

## Burned-in text: the user's own channels too
Published videos (the user's own included) carry subtitles, wordmarks and graphics almost constantly: in one
library, 55% of segments cut from finished videos had a subtitle line or a channel wordmark. A segment cut from a
finished video is not clean until you've checked it, including near its start and end (intermittent subtitles are
easy to miss). Reject creator typography, rankings, stat overlays, date overlays, lower thirds, split screens,
subscribe prompts, watermarks. Native text (road signs, dashboard UI, badges, event signage) is fine. Don't cover a
contaminated clip with a graphic: a clean sub-range → another moment → another source → an exact still → a designed
treatment in this style.

## Sources, in order of fit (never "owned always wins")
exact event or subject footage → exact footage from the user's own channels → exact licensed external footage →
strong contextual footage from the user's channels → strong contextual stock → exact photo / article / document →
designed. Accuracy overrides source preference.
- **The user's own channels** (rights owned): the main footage library. Treat all their channels as ONE library: a
  relevant clip from one beats an irrelevant one from another. Find the moment by transcript
  (`get_video_transcript`) and look at it (`get_video_frames`), then fetch only that range (`download_video` with
  `start` / `end`), `studio_add_media`, inspect. Never bulk-download: the channels are the library, the computer is
  not. Retrieve broadly (20–50 candidates by transcript), fetch the best 6–8.
- **Official media**: manufacturers' press sites and official channels, where they permit editorial use.
- **Wikimedia Commons / public domain / government**: keep the licence and author; flag share-alike for the user.
- **Licensed stock** (Pixabay and similar): contextual beats only, never for a named product, person or event; its
  search matches words, not pictures, so most downloads fail inspection (55 of 60 in one test). Last resort.
- **Articles and documents** for claims (the evidence card).
- The user may supply links and timestamps for third-party material with its rights. Bulk-scraping other creators is
  refused in one sentence.
- Every source gets a provenance line in `notes.md` (where from, licence, author). Anything without one is not placed.

## Reuse and rotation
- Ideally no clip, still or frame twice in a film. When the library is thin: at most 2 placements of one asset, the
  second only when it is strongly relevant and at least 180 s after the first. **Relevance beats variety**: a repeated
  highly relevant clip beats an unrelated clip chosen to be different.
- Compare by the footage, not the file name: the same footage fetched under different searches (one van-on-rollers
  shot existed under five names) is a repeat. A still and a clip with the same subject and frame are the same footage.
- Across films: a segment used in film N is not reused in N+1 and N+2; from N+3 it may return, but an equally strong
  never-used candidate wins. The cooldown is on the SEGMENT: reusing a long source video is expected.
- Variety reorders only what already answers the sentence. Before every shot: did we just show this angle, action,
  framing or source? Does this shot add NEW information? The same car driving ×4 is monotony even from four files.
  Watch for 3 of 5 shots from one family, source or look; 4+ stills in a row when a clip existed; over 40% of a
  12-shot window from one source.
- Families to track (repetition, not quotas): establishing · person speaking · person with product · product
  exterior · product interior · detail · driving · passenger · factory · event · road · technology · article ·
  document · data · aerial · place · competitor.

## When the pool runs dry
Fewer than 3 usable candidates, or none strong, for a showable beat is an EVENT: search the user's channels by
transcript, then official media and Commons, BEFORE any non-footage medium. "Not reviewed yet" is not "exhausted":
check unchecked candidates first. When a whole stretch has no footage, the answer is more cleared pictures, not a
row of caption cards.
