---
name: scamper-thumbnails
description: Thumbnail engine driven by a niche's own packaging map. BUILD scrapes a whole niche visually (outlier thumbnails across many channels, checked by eye), groups them into archetypes and saves a style spec; MAKE turns a topic into one text-free base-image prompt plus a separate text overlay spec per live archetype, grounded in that niche's winners, ready to open in Thumbnail Studio. Use when a SCAMPER channel needs thumbnails or a niche's thumbnail styles mapped.
---

# SCAMPER Thumbnails: the niche-map thumbnail engine

The source of truth for a thumbnail is the **packaging map of its niche**: what is actually winning in that
exact lane right now, seen at full size.

- **BUILD** scrapes a niche and saves its map + exemplar list + a structured style spec.
- **MAKE** loads a niche's style spec and turns a topic into per-style prompts.

Three layers:
1. **Universal** (always): the `scamper` skill's docs (read with studio_skill):
   `ref-thumbnails-meta-rules.md` (4 meta-rules, 17 levers), `ref-thumbnails-image-prompt-grammar.md` (the SLCT
   prompt grammar and per-archetype slot recipes), `ref-thumbnails-engine-map.md` (engine -> archetype),
   `brain-02-emotional-engine.md`, `brain-07-thumbnail-test.md`.
2. **Niche** (primary): the niche's `style-spec.json`: which archetypes are LIVE, their exact style, their
   exemplars.
3. **Fallback atlas** (only when the niche has no map and the user declines to build one): the A01-A18 atlas in
   `ref-thumbnails-index.md`. Say confidence is lower.

Where things live (workspace, written with the Write tool; the user approves): `scamper/<Niche>/_niche/` with
`style-spec.json` (the machine-readable truth), `packaging-map.md` (the readable map) + `packaging-map.html` (the same map as a page) and, from
`scamper-clickbait`, `title-dna.md`. `<Niche>` is 2-3 words, Title Case (`Ancestry DNA`, `Maritime Mystery`).
Find a niche by folder name first, then by the `aliases` in each `style-spec.json`.

## Talking to the user
- Plain, short, friendly; no tool names.
- One "start" confirmation per run. Rendering costs nothing until the user presses Generate.

## What the user's message means
| They write | Mode |
|---|---|
| `build <niche>`, "map the thumbnails in <niche>" | BUILD |
| `<niche> "<topic>"`, "thumbnails for <topic>" | MAKE (niche given, or inferred from the chat / asked) |
| nothing | list the niches already mapped and how to use them; wait |

## BUILD: map a niche

### B1. Confirm
```
Map the thumbnail styles in: <Niche>
Finding: outlier videos across the niche (long-form, recent first)
Checking: every distinct style looked at full size
Saving: style-spec.json + packaging-map.md + .html in scamper/<Niche>/_niche/
A big run (~100-150 channels). Start?
```
If the niche already has a spec, confirm this is a refresh (it overwrites in place).

### B2. Scrape (one sub-agent)
The sub-agent must follow these locked methods:
- **Discovery, several lanes**: `search_viral_videos` with the niche's precedent videos as `video_url` and its
  channels raw as `search` (`sort_by: "outlier_score"`); `find_thumbnail_references` on the niche's core topics;
  `search_longform_channels` (ToolSearch) with a channel as `q` and `match_by: "thumbnails"` for look-alike
  packaging;
  `search_by_thumbnail` (ToolSearch) on a strong exemplar.
- **Recency-weighted**: stress the last ~3 months; isolate NEW entrants; never average across all clones.
- **Supply method**: search for the CONTENT the clones make, then look at their packaging. Never search by
  format description.
- **Long-form only** as evidence; Shorts are a demand signal at most.
- **Look, don't infer**: every archetype, palette and composition claim comes from `view_thumbnails` on the
  real thumbnail, never from the title.
- **Exemplars**: record each cited example's video id, channel, title, views and thumbnail URL
  (`https://i.ytimg.com/vi/<id>/maxresdefault.jpg`).

### B3. Save
1. `style-spec.json`:
```json
{"niche":"<Niche>","niche_slug":"<slug>","aliases":["..."],"generated":"<YYYY-MM-DD>",
 "archetypes":[{"id":"A1","name":"...","status":"DEFAULT|WINNING|HOTTEST|WHITESPACE|SATURATING|FLOOR",
   "share":"...","style_note":"<prose>","subject":"...","composition":"...",
   "palette":{"base":["#hex","#hex"],"accent":"#hex","secondary":"#hex?"},
   "text_rules":{"max_words":5,"weight":"...","placement":"...","tag":"...?","payoff":"...?"},
   "texture":"...","dont":["..."],
   "exemplars":[{"vid":"<id>","channel":"...","title":"...","views":"...","thumb":"<thumbnail url>"}]}]}
```
**Palette discipline**: name the dominant base colours and the single saturated accent from what you SEE in the
exemplars, never a guess. The accent is that archetype's 1-colour-rule colour.
2. `packaging-map.md` (archetypes, exemplars, status) and `packaging-map.html`: one self-contained page, thumbnails (by URL) grouped by archetype, each with channel,
   views and status. Offer `show_visual` with it.

```
Map built: scamper/<Niche>/_niche/ ({N} archetypes, {M} exemplars).
Next: give me a topic and I'll make the thumbnail prompts for this niche.
```

## MAKE: prompts for one topic

### C1. Resolve niche and topic
Niche without a spec: offer `build <niche>` (recommended), or the fallback atlas (lower confidence) only if
the user chooses it. A spec older than ~3 months (or undated): say so and offer a refresh; carry on if they
want.

### C2. Confirm
```
Thumbnail prompts for: <topic>
Niche: <Niche> (mapped <date>, N live styles)   Channel canon: <if any>
You get: one text-free picture prompt + a text overlay spec per live style, plus one open-lane try.
Start?
```

### C3. Load
`style-spec.json` (the primary source); `view_thumbnails` on up to ~5 exemplars to see the real pixels (don't
load the maps: the spec is its distilled form); the meta-rules, prompt grammar and engine map; the engine and thumbnail-test rules; the
channel's notes if a locked channel canon applies (inherit it).
**Thumbnail test gate**: if no compelling thumbnail can be pictured for this topic in this niche, say so before
generating.

### C4. Choose the styles
Archetypes with status HOTTEST / WINNING / DEFAULT (skip SATURATING / FLOOR unless testing on purpose):
- one prompt per live archetype (the real spread of what wins here);
- the channel-canon prompt first, if there is one;
- one **open-lane play** on the archetype tagged WHITESPACE (or the map's open lane).
Usually 5-8 in total, each a genuinely different archetype, never a rephrase. Over 4: a sub-agent may build
them.

### C5. Build each one
**A. Text-free base prompt** (one fenced block): the SCENE only, NO headline, banner or sticker text, with an
explicit empty text-safe zone for the overlay. SLCT, canvas first, at most ~150 words, positive framing.
Take `subject`, `composition`, `palette` (base + the single accent) and `texture` from the archetype's spec
entry. Tell the model: "Match the composition, palette, lighting and texture of the reference images; replace
only the subject with <topic subject>. Leave the <which third> as clean empty space for text. Render NO
text."

**B. Overlay spec** (added afterwards, never by the model):
```
headline: "<5 words max, per text_rules>"
font: <weight descriptor from text_rules.weight>
color: <hex>  stroke: <hex / none>
placement: <the text-safe zone, e.g. lower-left third>
extras: <badge / arrow from -> to / red box, per text_rules>
```
Keeping text out of the generated picture is why text accuracy is ~100%.

**C. Why it works** (grounded in the niche spec):
```
WHY THIS WORKS IN <Niche>:
  • Archetype: <id name> - <status>; exemplar peak <views> (<channel>)
  • Engine match: <engine> <-> <archetype>
  • Meta-rules: ✅/❌ 1-colour · ✅/❌ implied narrative · ✅/❌ borrowed authenticity · ✅/❌ curiosity asymmetry
  • What this variant uniquely tests: <..>
```
The open-lane play adds: `• Open lane: <..> + why it might win`.

### C6. Output and hand-off
Show every base prompt, overlay spec and why-block, then a rotation / test plan: publish the top WINNING or
canon variant first, A/B at 24 h / 72 h, hold the open-lane play for week 2.

Then one fenced `json` block a later step can read without parsing prose:
```json
{"topic":"","niche":"","generated":"","channel":null,
 "variants":[{"variant":1,"label":"","archetype_id":"","family":"","headline":"","base_prompt":"",
   "overlay_spec":{"headline":"","font":"","color":"","stroke":"","placement":"","extras":""},
   "reference_thumbs":[""],"data_proof":""}],
 "rotation_plan":[""]}
```

Offer to open any variant in Thumbnail Studio with `prefill_thumbnail` (free: the user reviews and presses
Generate): the video title, the base prompt as the instructions, and the archetype's exemplars as style
references. Use `generate_thumbnails` only when the user asks to generate here (it spends credits; the approval
card asks). To change a made thumbnail, describe the edit (semantic edit), don't re-roll.

```
These are text-free picture prompts + overlay specs: make the picture, add the text afterwards.
Next: another topic, or "change variant N" to edit one.
```

## When things go wrong
| Situation | Do |
|---|---|
| `build` with no niche / MAKE with no topic | ask (or use the chat's latest topic) |
| spec stale or undated | flag, offer a refresh |
| no exemplar thumbnails in the spec | warn that reference matching is weaker; prompts still made |
| no picturable thumbnail | apply the thumbnail test: say so before generating |
| channel canon vs niche norm | canon wins the baseline slot; test the niche norm as a variant |
| the build comes back incomplete | retry once, else show it with the gap named |
| a monetisation-unsafe framing | flag it per the channel's rules before generating |

## What this skill does not do
- Put headline or banner text into the generated picture: text is always an overlay spec.
- Invent archetype proof: every citation traces to the niche's spec (or, as fallback, the atlas).
- Use the fallback atlas when a niche map exists.

## Not in the app yet
- Adding the overlay text (headline, banner, arrow) onto a generated thumbnail exactly: the user adds it in
  their own editor from the overlay spec.
- Saving exemplar thumbnail images as a local reference library: the spec keeps their YouTube thumbnail URLs.
