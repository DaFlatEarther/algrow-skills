# Brain Rule #10: SUPPLY GAP ANALYSIS IS EQUALLY MANDATORY

**Demand alone does not make a bend brilliant. A brilliant bend is where proven demand meets an empty supply
lane.**

After finding demand validation, check the SUPPLY side: is anyone already dominating this angle with a dedicated
channel? A bend into a market where 3+ channels above 100K subs are already dedicated to it is NOT an opportunity,
no matter how strong the demand signal.

**CRITICAL: CHECK FORMAT-SPECIFIC SUPPLY, NOT TOPIC SUPPLY.**

A topic can have 50 channels covering it and still have a **format gap**, because none of those channels use the
specific visual style + delivery method + emotional structure being bent. Topic saturation ≠ format saturation.
The supply check asks "Is anyone doing **this specific format** in this market?", not "Is anyone talking about this
topic?"

**Example of why this matters:** the "female psychology / dating signs" topic has dozens of channels (Psychology
Says 84K, Quotes On Psychology 68K, Gentlemen Square 35K). A topic-level supply check would kill any bend into this
market as SATURATED. But none of those channels use Felune's specific format (2D animated warm narration +
behavior-decoder structure + "they won't say it, but..." emotional engine). The Charisma Lab entered with exactly
that format combination and hit 617K on a young channel, because the **format lane was wide open** even though the
topic was crowded.

---

## SUPPLY SEARCH METHODOLOGY: MANDATORY DO / DON'T

Violating this invalidates the verdict. The methodology is not optional.

### ✅ DO: search by CONTENT (using the source channel's title templates)

- Take 3-5 of the source channel's top video titles.
- Translate or adapt them to the target market using the same template structure.
- Search for those specific title phrases as keywords.
- Example: Nick Invests' "Why Everything Changes After You Save Your First $10,000" → trades audience: "Why
  Everything Changes After You Save Your First $10K Construction".
- Example: Nick Invests' "The Car Payment Trap Nobody Talks About" → German (a language bend, handled by the
  scamper-translate skill): "Die Autokredit-Falle, über die niemand spricht".

### ❌ DO NOT: search by FORMAT DESCRIPTION

- NO "2D animated finance", "cartoon money advice", "Kurzgesagt-style finance".
- NO "animated German finance", "3D personal finance", "[creator name] style".
- NO "is there an animated X channel in [language]?": that is not a valid search query.
- NO variants of "animated / cartoon / 3D / tier / style" as keywords.
- NO brand-name searches ("Kurzgesagt-style", "MrBeast-style") as proxies for the format.

### Why this matters

Real format clones do NOT name their videos "2D animated finance advice." They use the source channel's TITLE
TEMPLATES. Nick Invests' clones (Bob Invests, Alicia Invests, William Explains Money) all use "Why Everything
Changes After..." patterns, not "Cartoon money advice." You find them by searching for the content they'd actually
produce, then visually verifying the top results.

Format-description searches find CONTENT ABOUT animation ("how to make 2D finance videos"), not actual format
clones. A real miss: searching "animated health channels" returned bodybuilding fantasy animation and missed Fasted
Fred (34.3K subs, 626K top video), the single most important proof that the format bends into health. Searching
"organs during a 36 hour fast" finds it.

### Interpretation rules: how to read your search results

- **Established channels** (100K+ views per video consistently) using the source's title templates → a format
  clone EXISTS → **KILL the bend**.
- **Mediocre channels** (under 10K subs, under 15K views per video) experimenting with the format → NOISE, not
  supply. The format lane is effectively open. Do NOT classify as supply competition.
- **Different title structures entirely** (talking head, different emotional engine) → topic match but NOT format
  match. The format lane is open.
- **One-off hit on a general channel** (used this format once, good views, not dedicated) → **unclaimed territory:
  flag it prominently.**
- **No results at all** → try 10+ keyword variations before concluding empty.

**Assume it exists.** Before calling a lane empty, search 2-3 layers out: the native language of the target
market and the ALTERNATE title formats the same format renames itself into ("brands to avoid" / "I investigated" /
"worst to best" / "never buy"). See `brain-09-demand-validation.md` for the worked case and the proximity ladder.

---

## How to find format clones: the 4-step process

You CANNOT find format clones by searching for format descriptions. Text search finds topics, not visual formats.

1. **Lock in the format's packaging.** Before any supply check, explicitly identify: character/visual style,
   thumbnail layout conventions, text overlay style, title templates, delivery method, video length. This is your
   format fingerprint. Build it from the source's real thumbnails (`view_thumbnails`) and stills
   (`get_video_frames`), not from memory.

2. **SCAMPER the titles first.** For each target market, write what the bent channel's actual video titles would
   be, using the source channel's title templates (e.g. Nick Invests' "The [X] Trap Nobody Talks About" → "The
   Fasting Trap Nobody Talks About").

3. **Search for those specific titles/keywords** (tools.md jobs 6, 7, 8, 9), in parallel where you can:
   `search_viral_videos` with the keywords as `search`; `search_channels` with `q` = the keywords (or the source
   @handle, for similarity) and `faceless: yes` to drop talking heads; `youtube_search` (Algrow MCP) with
   `type: channel` and with video results sorted by views; `find_similar_title_formats` with the bent title.
   Use at least two different indexes. This finds channels by the CONTENT they produce, not by format description.
   Try at least 10 keyword variations before concluding supply is empty.

4. **Visually verify every promising channel.** Pull its uploads (`get_channel_uploads`) and look at its
   thumbnails with `view_thumbnails` (and `get_video_frames` when the inside of the video decides it). Compare the
   PACKAGING against the fingerprint from step 1. A channel covering the same topic with a talking-head format is
   NOT a supply competitor. Only channels matching the visual format count as real supply. Keep the pictures in a
   sub-agent where possible.

**Why this order matters:** searching "animated health channels" returns bodybuilding fantasy animation. Searching
"organs during a 36 hour fast" and then looking at the results finds Fasted Fred, an actual format clone of Nick
Invests in the health market. You find format clones by searching for their content, then confirming the
packaging visually.

### The per-clone ID gate (no clone without proof)

A clone map is the easiest place for bad data to get in. In one real run, about 44% of a sub-agent's clone map was
fabricated or resolved to the wrong channel: a generic handle that turned out to be a Bengali music channel, a dead
2007 personal channel cited as "the strongest incumbent, 16.5K subs", a Shorts channel, an empty channel. The
sub-agent claimed visual verification while every clone row carried a placeholder video id.

1. Resolve every clone to a real channel (`search_channels` with the @handle, or `get_channel_about`) and check its
   NAME, size and topic before using it (tools.md, Traps: wrong channel from a handle).
2. Pull at least one real video of it (`get_channel_uploads`). **A real video id is the proof of visit.** A missing
   or placeholder id disqualifies the row: drop it.
3. Generic single-word handles (`@history`, `@justtoday`) are collision red flags: confirm the channel id.
4. **No observation, no claim.** A channel you didn't actually load cannot carry details (sub counts, outliers,
   "covers X").
5. Shorts channels don't belong in a long-form clone map (`brain-15-scope-and-routing.md`).

### Catalogue tools return a page, not a catalogue

Absence and top-N claims ("no long-form exists", "their biggest video is X") are the most dangerous ones. A real
case: a channel was reported as "519 videos, all under 5 minutes, a clip farm" when its Videos tab held a 12-part
lecture series of 46-65 minutes each and a 60-minute lecture at 341K views, its true top video. The tool had
returned the Shorts feed; another tool returned only one recent page. The wrong finding inverted the strategy (the
lecture was the source asset the Shorts were clipped from).
- Before asserting absence, page through the uploads with `get_channel_uploads` (both `order: latest` and
  `order: popular`) and check `get_youtube_video_data` with the channel URL.
- Reconcile what you pulled against the channel's reported video count (`get_channel_about`). A gap means a
  missing tab, not a rounding error.
- If a tool's own note says it covered only part of the catalogue, that note is a STOP for any absence or
  superlative claim built on it.

### Persona channels hide inside the main niche

Persona-skin avatar channels brand their character ONLY in the avatar and channel name; their video titles copy the
standard niche verbatim (an "Amish" persona food channel's "11 Grocery Store Bacon Brands To AVOID and 3 that are
Actually Great" was word for word another exposé channel's title). Title-framing searches ("Amish refuse to eat")
never find them, so an avatar/persona cell called OPEN from titles turned out to be an occupied 284K-sub franchise.
Never call a persona cell empty from title searches alone: scan the generic niche results visually for
character-face avatars and thumbnails, open the suspects, and check collaborations (`get_channel_collabs`, Algrow
MCP), because persona operators run multi-channel networks.

### Reading the production tier

When the fingerprint depends on whether the presenter is an AI avatar or a real person, don't trust pixel forensics.
Dubbing breaks the lip-sync tell (any dubbed real human fails it), and AI video reading is suggestible: ask "is this
an AI avatar?" and it finds one. Use neutral prompts ("describe the presenter; filmed or synthetic, evidence both
ways"), rely on physical tells (a clipped-on mic, hands handling real objects, lighting holding through a long take,
natural breaths and stumbles) and provenance (original-language earliest uploads, a named creator). Default for a
dubbed channel = real human until a physical tell says otherwise.

### Classify the gap (after visual verification)

- **WIDE OPEN**: no dedicated channel above 20K subs using this format. Strongest opportunity.
- **OPEN**: the biggest competitor is 20-50K subs or uses a completely different format/tone. Good opportunity
  with quality execution.
- **NARROW**: one channel at 50-100K subs owns the angle with a similar format. Risky: needs a clear
  differentiator.
- **SATURATED**: multiple channels above 100K subs dedicated to this exact angle with a similar format. KILL the
  bend.
- **TRAP (flooding lane)**: the *static* read is OPEN or WIDE OPEN, but the **creation velocity** of the clones is
  alarming: the lane is filling in real time and will be saturated by the time you ship. A snapshot of view counts
  cannot see this; only the *dates* can. Treat as NARROW-or-worse and attach a velocity warning (below). Entering
  means racing an automated-pipeline flood with no head start.

## Supply VELOCITY: read the clone dates, not just the clone count

A gap classification built on a single snapshot is a **lagging indicator.** In the automated-pipeline era a format
can go from WIDE OPEN to SATURATED in weeks, so the question is not only *"who is here?"* but *"how fast is everyone
arriving?"* Measured clone latency (the median days until a same-theme video appears on a different channel) ran
3.5 to 13 days across three documentary niches, with the fastest clones arriving the same day.

For every format clone surfaced in the supply search, capture its **channel/format start date**: when it began
posting *this* format, not the channel's overall age (`get_channel_uploads` sorted latest, paged back;
`get_channel_growth` for the upload history). Then read the distribution:

- **Old, stable clones (spread across 1-3+ years)** → the lane found its equilibrium. A real open sub-angle here is
  durable. The classification stands on the snapshot.
- **Clones clustered in the recent past** → the lane is *closing as you watch.* Rule of thumb: if **about 70% or
  more of the format clones you find were created in the last ~45-60 days**, downgrade the verdict to **TRAP**
  regardless of how open the raw view/sub counts look. The emptiness is about to evaporate. Also count clones in
  the last 14 days: recency-weighted supply, not total saturation.
- **A single very recent breakout clone with nothing behind it yet** → still early; this is the
  breakout/new-entrant signal (`brain-11-breakout-signal.md`, A4 in `brain-15-scope-and-routing.md`), *not* a TRAP.
  Velocity is about a *cluster* arriving, not one pioneer.

The asymmetry: a TRAP and a genuine WIDE OPEN can show **identical** view counts today. Velocity is the only thing
that separates "you're early" from "you're late." Always attach the velocity read to the classification.

**Distrust a lone occupant of an open lane.** An "open lane" found by outlier search is often a lag artifact: by the
time it is discoverable, an incumbent has usually colonized it, an AI-pipeline land rush is already arriving, the
footage is copyright-blocked, or the "channel" is mislabeled (a face creator, or one lottery video). Check clone
velocity before believing it.

**Recency-weighted clone analysis.** When a format already has many clones, don't average across them. Old channels
carrying volume tell you the format USED to work; new channels outperforming now tell you WHAT TO COPY RIGHT NOW.
Run a second pass on clones that (1) launched in the last 3-6 months and (2) get CONSISTENT views (median or recent
uploads above roughly 20-50K, not one hit), and isolate what they changed against the saturated pack: packaging
tweak, topic angle, country/region focus, narrator quality, runtime, hook structure. That delta is the entry vector.

**Never present a bend without first running the supply gap check.** If a bend has strong demand but is saturated,
kill it internally and note it in a **Killed Directions** section, so the user knows it was checked and why it
wasn't pursued.

**Niche-level reads are a first signal only.** `search_channels` with `niche` / `categories`, and an Ideas run's
`room_formats` table, give fast TOPIC-level saturation reads (tools.md job 16). They are a shortcut, NOT a
substitute for format-specific verification. Topic saturation ≠ format saturation. Visual verification is the final
arbiter.

---

## Cultural familiarity (see brain-14)

**For LANGUAGE BENDS (cross-culture), empty supply is NOT automatically an opportunity.**

An empty supply lane in a target culture may mean:
- Nobody has tried yet → **opportunity** (proceed with the bend).
- The visual format doesn't land in that culture → **pre-rejection, KILL**.
- A DIFFERENT animated style is consumed at scale in that culture → **KEEP-WITH-ADAPTATION** (adapt the visual
  layer while preserving the content layer).

Language bends must pass the **Cultural Familiarity Check** (`brain-14-cultural-familiarity.md`) before being
validated. That check is handled by the scamper-translate skill's Deep Mode (Route B), NOT by scamper-validate.
Language bends should never appear in scamper-validate's candidate list; if one does, redirect to scamper-translate.

Empty supply + no cultural familiarity = the market has pre-rejected the format. Launching there is a lottery ticket,
not a strategy.

## See also
- `brain-00-the-seven-lenses.md`: supply gap analysis is the second hard gate after demand validation; every lens
  output must pass it
- `brain-09-demand-validation.md`: the paired rule; demand and supply are evaluated together (demand × empty supply
  = brilliance)
- `brain-11-breakout-signal.md`: multi-channel breakouts on a topic with no dominant format = the ideal supply-gap
  signal
- `brain-13-lifecycle-awareness.md`: supply-gap interpretation depends on lifecycle stage (empty in Validation =
  early; empty in Decline = the lane is dead)
- `brain-14-cultural-familiarity.md`: for language bends, empty supply is ambiguous
- `brain-20-perennial-concentration.md`: extends this rule. In a PERENNIAL high-TAM well, even *format* saturation
  is re-enterable with a packaging / format / quality / sustainability upgrade. The supply question shifts from "is
  the lane empty?" to "is there a beatable incumbent + an upgrade path?", so "saturated" and "AI-occupied" stop
  being automatic kills there
