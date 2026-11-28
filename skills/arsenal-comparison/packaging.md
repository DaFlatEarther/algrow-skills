# Packaging: title + thumbnail

Rule: don't copy one channel's format. Look across the competitor channels and combine the best parts: the thumbnail
text style from one, the object placement from another, the colour and overall look from a third. Same for titles.
The research behind it: 24 competitor channels, 1,130 videos, outlier ratio = views / that channel's median. Redo it
when the topic changes a lot (ships, jets): at least look at that topic's top thumbnails
(`find_thumbnail_references`, `search_viral_videos`, `view_thumbnails`).

## Title formula
`[Number] [Weapon class] Compared — [CAPS A] vs [CAPS B]`, e.g. **14 Main Battle Tanks Compared — WEST vs EAST**.
USA vs X videos: `USA vs [COUNTRY] — The Full Arsenal Compared` (or `— [CAPS hook]`).

| Part | Taken from | Data (median views ÷ channel median) |
|---|---|---|
| Number first ("14 ...", "10 ...") | Gunversity "We Ranked 10 Battle Tanks..." 568K, DefenForce "Top 10 Best Tanks" 2.6M | 1.58× |
| Em dash + CAPS contrast pair ("— WORST to BEST", "— OVERRATED vs UNSTOPPABLE") | The Rising Guy (50-280× outliers) | 2.09× (best signal) |
| "vs" + "Compared / Comparison" + class words | Power Comparison, World Military Power, HIKKA | 1.0×: no lift, but they are the search terms; keep them |
| "Ranked" | The Rising Guy, Gunversity | 1.85×, ONLY when the video really ranks worst -> best |
| "Every ..." | The Rising Guy, Iron Arsenal | 1.2×, only when the video really covers every one |

Rules: ≤ 60 characters; never promise what the video doesn't do (no "Ranked" / "Best" verdict in a neutral
comparison, no "Every" for a selection); a year adds nothing (0.97×): only for "power comparison" search titles.

## Thumbnail: the "Lineup"
| Part | Taken from | What it is |
|---|---|---|
| TEXT | MilitaryRated (0.8-1.5M views, 19× outliers) | 2-4 CAPS words in a solid yellow `#FFD60A` box with a 6 px black border, Anton 150 px black, top centre; one word red `#E3262E` (usually "vs"). |
| OBJECTS | Gunversity "We Ranked 10 Battle Tanks" (38×), The Rising Guy tank lineup (82×), Nexo Stats (264×) | 5-6 clean renders side by side on one floor line, the same visible size, slight overlap (centre pair on top), each with its country flag floating above it. Side A faces right, side B faces left, so the centre pair faces off. |
| LOOK | AmazingViz (18M, 73×) | Bright high-key white / grey 3D studio, perspective grid floor, crisp contact shadows + a soft reflection; saturated colour only in the info strip: a full-width band under the models with each name (side A blue `#2F5DA8`, side B orange `#E07B24`, a black divider between the sides). |

Build it as a 1280×720 scene (or 1920×1080) from the project's renders and grab a still with `studio_look`, or give
the layout and the renders to `prefill_thumbnail` for the user to generate.
- Mirror a render so it faces the middle (check for mirrored writing on it). Even out sizes: side-on renders look
  smaller (scale ~1.05-1.15), front-3/4 renders bigger (~0.92-0.95).
- Only clean renders (no photo cut-outs with grass or fences). Names ≤ 12 characters.
- QA: look at it at feed size (246×138) next to 4-5 competitor thumbnails (`view_thumbnails`): the box, the flags and
  the lineup must read at that size.
- Fallback when the user asks for it: a split thumbnail in the reference's style (side A left, side B right).
