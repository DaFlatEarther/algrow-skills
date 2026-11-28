# Footage: sourcing, moments, montage, payoffs, captions

## 1. Finding footage
Rank sources for each incident, best first:
1. The department's own YouTube upload (cleanest; the credit is obvious).
2. A local news station's "full bodycam" upload (crop the station bug).
3. Law&Crime-style full-length raw uploads: a small bug bottom-left, and they **blur documents and IDs** (big soft
   boxes over minutes at a time). Usable with a crop; skip the blurred stretches.
4. Small re-upload channels: logo bottom-right, their own "Coming up..." cold open, intro animation (~0:00-0:12),
   subscribe pop-up, typed place name, mugshot or end cards, sometimes their own narration at the end. Clean middle
   ranges only, tight centre crop.

Never a compilation channel's edit (cuts with music, their narration) as a source.

Searches that worked (`youtube_search`):
- `"<department> body camera <incident words>"`, `"<city> police bodycam <incident words>"`
- `"<incident words> full bodycam"` (finds full-length uploads)
- `"police department releases bodycam <incident words>"`
Generic searches ("funny bodycam") return mostly re-uploads: search per incident. Read the upload's channel,
length, title and description (`get_youtube_video_data`) for the facts (department, date, charges) before
downloading.

## 2. Strongest moments (the moment log)
Find candidates across the **whole** of every source, not only the stretch the title points to:
- `studio_inspect_media` sheets over the full length (10-15 s steps; sheet long sources in pieces);
- `studio_analyze_media`: loud stretches (shouting, sirens, crashes), cuts and silences;
- the full transcript (`get_video_transcript` of the source upload).
Confirm every candidate on 1 s frames and its words before logging it. In/out times come from frames and words,
never from a title, description or chapter list. A clip "described as shocking" only counts if the footage shows it.
Remember quiet moments can be the strongest (a calm line before a bolt).

The log (keep it in the plan, one row per moment):

| ID | Inc | Src | In | Out | Type / visible action | Vis | Conf | Surp | Clar | Cur | Story | Audio | Total | Use |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| m07 | I2 | s2 | 1:35.0 | 1:52.0 | pursuit: buggy driver slumped, cruiser cuts in | 9 | 6 | 9 | 8 | 8 | 7 | 6 | 53 | t03 + payoff |

Score each 1-10: **Vis** (how compelling the visible action is), **Conf** (confrontation, escalation), **Surp**
(unexpected or revealing), **Clar** (can a viewer tell what is happening), **Cur** (makes them ask what's next),
**Story** (what it adds to understanding the incident or outcome), **Audio** (does the original sound make it stronger).

Selection:
- Rank by Vis + Conf + Surp + Cur. A moment with Clar 4 or less never goes in the montage.
- Quieter moments that set up an escalation usually belong in the payoff, not the montage.
- Drop repeats that add nothing. Pick incidents with the most high-scoring moments and a clear outcome.

## 3. Opening montage and payoff map
Sequence (keep an "Opening" table in the plan: # | clip | incident | src | in | out | sec | why chosen | audio notes):
- Excerpt 1 = the highest-scoring moment, with action in its first second. The last excerpt = the strongest
  unresolved moment, then a hard cut into the first narration.
- Alternate incidents; two of the same in a row only as a deliberate escalation. Build intensity in waves.
  3-4 min is usually 15-25 excerpts.
- Withhold outcomes: cut before the result (the cuffs, what the crash did, the reveal).
- Hard cuts on a pause or the action, never mid-word. Clips levelled, so a siren next to a quiet line lands close.
  No music in the montage clips' own sound, no swooshes, no added sounds (the intro bed and the hook kit excepted).
- A single-incident video works the same way: every excerpt is I1 from across the incident, the outcome withheld.

**Payoff**: the teased moment comes back inside a longer clip of the same incident, with its lead-up. Don't start
the payoff clip on the teaser's first frame. It must play as a clip with its own sound, so later clips must cover at
least **80 %** of it.

**The payoff check** (run it yourself from the plan; intro mode during the review, full mode after the body):
- FAIL: no montage; a teaser after narration; a teaser with no incident ID; a montage that differs from the approved
  one; (full mode) a teased incident that never comes back, or a teased moment less than 80 % covered by later clips
  of the same source; two teasers of the same moment; an opening under 180 s with no stated reason.
- WARN: teasers outside 3-30 s (guide 5-25 s); an incident's clips split by another incident; an incident's clips out
  of source order (fine only if it doesn't misstate what happened); untagged clips; narration over 25 %.
- Write the map into the plan: opening length, each teaser and the payoff clips with their timeline times,
  narration share.

## 4. Crops and credits
- Keep 16:9: scale the clip box by the same factor in width and height and offset it (the clip's style box).
- Bug bottom-left (Law&Crime-style): keep the right part, top-anchored: 84 % of the picture from x 16 %, y 0.
- Bug bottom-right plus typed text top-left: centre crop: 66 % of the picture from x 15 %, y 11 %. A 67 % crop at
  y 9 % left a sliver of the timestamp along the top edge: check the top edge on a frame.
- Crops below ~75 % upscale 1.3-1.5x: say "slightly soft" in the note.
- A crop must never remove context that changes what an event means (the second person, a weapon, the officer's
  hands). If a logo crop would, cut around that stretch instead.
- Credit = the agency that released it ("Kennesaw Police Department"). If only the town is certain, read the cruiser
  or uniform on a frame (a cruiser door said ORWELL) before naming a department.

## 5. Writing the script
- Body, per teased incident: **setup** (when, where, who, why police came; the first narration after the montage goes
  straight into incident 1) > clips of the exchange **in source order**, a 1-2 sentence bridge only where needed >
  **payoff** clip > **outcome** line (facts only) > **bridge** into the next incident.
- Incidents not teased may open on a 5-12 s action clip before the setup, as the reference does.
- Last block: the outcome (charge, bond) plus a dry closing joke.
- Voice: dry, deadpan, slightly sarcastic ("The horse was doing all the driving."). Short sentences, fewer of them:
  the footage carries the video. Never describe what the viewer sees or repeat what they hear. Spell numbers as words
  ("twenty-four-year-old", "five-hundred-dollar") so the voice reads them right.
- Facts: only what police or news reported ("according to police", "police say"). Name people only as the release or
  news names them. Charges are allegations. No guessing at motives. If the footage ends before the outcome and no
  record gives one, say so.

Worked example (approved test, three incidents; its narrated teaser is now replaced by the montage):
> In August 2022, police in Kennesaw, Georgia, were called to a McDonald's. The complaint? Lukewarm fries. The caller,
> a twenty-four-year-old man, wanted a fresh batch, and he wanted the police to make it happen.
> [clip] The owner told a very different story. He said the man lost it and shoved his food back across the counter, and
> he wanted him banned for good. He also mentioned one small detail. The man was wearing an ankle monitor. So the
> officer went back to his car and ran the name. [clip] According to police, he was wanted for murder. He had
> skipped his court date and had been on the run ever since. And now he had called the cops on himself, over fries.
> [clip] ... He didn't get far. Officers caught him in the parking lot of a nearby apartment complex, and the fries
> were the least of his problems.
>
> In Orwell, Ohio, police got a call about a horse and buggy rolling down the wrong side of the road. When an officer
> caught up to it, the driver was slumped over, out cold. The horse was doing all the driving. [clip] ...
>
> The driver was charged with DUI and held on a five-hundred-dollar bond. And somewhere in Daytona Beach, a stop sign is
> still wondering what it did wrong.

## 6. Narration placement (the clip keeps playing)
- Split the clip at the narration's start; the part under the voice is the same source continuing at 1.0x, no zoom,
  volume ~0.22; the next part starts exactly where the voice ends. Give every clip of one source the same volume so
  the parts join at the same level; a 40 ms audio fade on each jump cut.
- Find the stretch: the source's lines with their times (transcript) and its loud stretches. A block goes where
  nothing important is said or happens for its length: radio chatter, waiting, procedural talk (EMS en route, ID).
- Avoid blurred documents, a lens covered by a hand, pitch-black frames and intro/end cards under narration.

## 7. Clip captions (bodycam audio)
Speech recognition on bodycam audio mishears a lot and can flip the meaning. Seen: "I am NOT requesting" (was NOW),
"you're going to have to come back to the property" (was can't come back), "CAN I TAKE ALCOHOL" (was my car home),
"I'LL FAIL TOO" (I fell too), "PAST CLEAN OUT" (passed), "Y | 'ALL" split.
- Compare every clip's caption groups with the source's YouTube transcript and the plot. Fix a group you are sure of;
  **drop** a group you are not, including dangling fragments ("AGO.", "ME,", "I").
- A teaser and its payoff share the fix (same source words); groups can split differently at different clip edges, so
  read both.
- Drop groups with profanity or source bleeps (`****`). Shouted lines ("GOT HIM! CONTACT!") often aren't transcribed
  at all: list the uncaptioned stretches in the note.
- Captions are placed as text scenes at the source times mapped to the timeline; check them on frames.
