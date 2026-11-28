# Atlas schema, build rules and dashboard

The file contract for a SOM atlas (used by scamper-atlas, read by scamper-analyze, scamper-fuse,
scamper-generate, scamper-read). Schema v3 = v2 plus axis vectors, triggers and communities; an older atlas
without them still builds and shows those layers as PENDING, never guessed.

## Folder
```
scamper/_atlas/<som-slug>/
  som.json             SOM meta, vocab, provenance, whitespace_matrix, read      (main session)
  niches/<slug>.json   one bundle per niche; the seed niche has "seed_niche": true (niche sub-agents)
  profiles.json        audience cards                                            (verification pass)
  verify/ids.json      channel_id re-resolution stamps                           (verification pass)
  verify/overlap.json  optional commenter overlap, "LabelA|LabelB": 0.37          (verification pass)
  atlas.json           BUILT from the files above (never hand-edited)
  atlas.html           rendered dashboard (never hand-edited)
scamper/<Other Niche>/_niche/ATLAS.md   pointer: SOM name, atlas folder, built date, this niche's slug
```

## som.json
```json
{
  "som": {
    "slug": "faceless-finance", "name": "Faceless Finance", "built": "YYYY-MM-DD",
    "seeds": [{"name": "…", "handle": "@…", "channel_id": "UC…", "niche": "<slug>"}],
    "boundary_statement": "where the audience breaks and why",
    "read": "2–4 sentence L0 verdict (authored)",
    "communities": {
      "US": {
        "local":   [{"name": "Amish", "evidence": "quote/video_id or census basis"}],
        "foreign": [{"name": "Japanese", "evidence": "…"}]
      }
    }
  },
  "vocab": {},
  "provenance": {"source_coverage": {"search_channels": "ok", "youtube_search": "ok", "suggested": "ok"},
                 "notes": "…"},
  "whitespace_matrix": {"as_of": "…", "refresh_by": "…", "confidence": "estimated",
    "note": "Empty is a candidate bend, never validated: route through scamper-validate.",
    "cells": [{"niche": "…", "format": "…", "packaging": "…", "title": "…", "profile": "…",
               "demand": "proven-adjacent", "supply": "empty", "note": "…", "evidence": ["<video_id>"]}]},
  "overlaps_note": "…", "profiles_note": "…"
}
```

## niches/<slug>.json
```json
{
  "slug": "retirement-planning", "name": "Retirement planning", "overlap_label": "Retirement",
  "seed_niche": false, "read": "ONE audience-voice sentence (authored)",
  "layers": {
    "census": {"as_of": "…", "confidence": "verified", "channels": [{
      "name": "…", "handle": "@…", "channel_id": "UC…", "subs": "167K", "tier": 1,
      "lane": "…", "creator_type": "…", "lifecycle": "breakout|momentum|peak|decline|dormant",
      "archetypes": ["F2"], "outlier_note": "…",
      "proof_videos": [{"video_id": "…", "title": "…", "views": "1.2M", "verified": true}],
      "axes": {"wrapper": {"v": "faceless-stock", "c": "verified", "ev": "thumbnails seen"},
               "emotion": {"v": "vindication", "c": "verified", "ev": "quote + video_id"}}
    }]},
    "packaging": {"as_of": "…", "confidence": "verified", "families": [{
      "id": "F1", "name": "…", "desc": "what the thumbnails SHOW", "tier_status": "…", "verified": true,
      "examples": [{"video_id": "…", "channel": "…", "caption": "…", "verified": true}]}],
      "whitespace_read": ["…"], "strategic_flags": ["…"]},
    "title_dna": {"as_of": "…", "refresh_by": "…", "confidence": "measured",
      "formulas": [{"rank": 1, "name": "…", "note": "…", "proof": "…"}],
      "emotion_cocktail": "…", "anchors": "…", "power_vocab": ["…"], "taboo": "…",
      "title_shape": "…", "whitespace": ["…"], "generation_mix": "…", "templates": ["…"]},
    "formats": {"as_of": "…", "confidence": "…",
      "inventory": [{"name": "…", "engine": "emotional engine", "status": "…", "proof": "…"}]},
    "leaderboard": {"as_of": "…", "window": "…", "confidence": "measured",
      "entries": [{"title": "…", "channel": "…", "views": "…", "published": "YYYY-MM-DD",
                   "archetype": "…", "video_id": "…"}]},
    "triggers": {"as_of": "…", "confidence": "verified", "items": [{
      "trigger": "short name", "statement": "in the audience's voice",
      "evidence": [{"quote": "verbatim comment", "video_id": "…", "channel_id": "UC…"}],
      "fired_in": ["<video_id>"]}]}
  }
}
```

## profiles.json
`{"profiles": [{"name": "…", "niche": "<slug>", "who": "…", "wants": "…", "stake": "identity|curiosity",
"evidence": [{"quote": "…", "video_id": "…"}]}], "harvest_note": "which videos, top + newest comments"}`

## The 14 axis keys and vocabularies (brain-22)
Labels are a plain value or `{"v", "c", "ev"}`; `c` is `verified` / `measured` / `inferred`. Omit an axis the
evidence can't support (it shows PENDING). Closed vocabularies (anything else fails the build):

| Key | Values |
|---|---|
| `wrapper` | `real-face`, `faceless-stock`, `2d`, `ai-avatar`, `ai-broll`, `3d` (3d = census only, never a bend target) |
| `gender` | `male-coded`, `female-coded`, `cross-gender` |
| `age` (TARGET audience, never the subject) | `gen-z`, `millennial`, `gen-x`, `boomer-senior` |
| `era` | `present`, `recent-decades`, `20th-c`, `pre-modern`, `ancient` |
| `scale` | `intimate-unit`, `everyday`, `mega` |
| `polarity` | `do`, `dont`, `mixed` |
| `register` | must start with `news-urgent`, `documentary` or `ambient`, plus a length band: `short`, `mid 8-15`, `long 20-40+`, `multi-hour` |

Open (free text, warn only): `subject`, `location` (same-language geography: US / UK / AUS / CAN / IE / NZ),
`language` (non-English high-RPM only), `status` (financial tier and/or life stage), `culture_community`
(from `som.communities`), `authority_anchor` (community badges + credential classes; `AI-anchor` is valid),
`emotion` (fine-grained, never positive/negative: awe, fear, comfort, outrage, grievance, nostalgia, hope,
vindication, disgust, curiosity-shock …). Any other key is a warning: label only what you can bend.

## Build rules (the main session applies them to make atlas.json)
1. Load som.json, every niches/*.json (seed niche first, then by slug), profiles.json, verify/*.json.
2. Normalise view strings to K/M (1,234,567 → 1.23M; 45,600 → 46K).
3. Apply `id_verified` from verify/ids.json to each census channel.
4. Dedup: a channel_id in several niches gets `also_in: [other slugs]`; report unique channels vs records.
5. **Overlaps:** for each niche pair, if verify/overlap.json has the pair, weight = that commenter overlap
   (basis `commenter-overlap`); else if they share census channel_ids, weight = shared / min(size of the two
   niches' ID sets), rounded to 2 places (basis `shared-channels`). Layer confidence `measured` if any edge,
   else `estimated`.
6. **Velocity** per leaderboard: count entries per month (`published`); needs ≥ 2 months. Compare the
   later half of the months with the earlier half: later > 1.2 × earlier = rising, < 0.8 × = cooling, else
   flat.
7. Schema version 3 if any communities, triggers or axes exist, else 2 (never force an upgrade).
8. **Validate, fail loudly:** required keys (`som.slug/name/seeds`; each niche `slug/name/layers`); every
   video_id matches 11 characters `[A-Za-z0-9_-]`; channel_ids look like `UC` + 22 characters (warn); confidence,
   demand, supply and closed-axis values are in their vocabularies; every trigger has `trigger` and
   `statement` and valid evidence video_ids. Warnings (shown, not fatal): an empty or missing layer, a
   trigger or community with no evidence, a missing quote.
9. Stamp counts: records, unique channels, IDs verified / mismatched, axed channels, triggers, communities.

## Whitespace cell labels (derived, never chosen)
| demand | supply | label |
|---|---|---|
| proven-adjacent | empty / thin | ★ PRIORITY TRANSFER |
| proven-here | empty / thin | OPPORTUNITY |
| proven-* | crowded | PROVEN BUT CROWDED |
| unproven | empty / thin | HYPOTHESIS: demand unproven |
| unproven | crowded | CROWDED / UNPROVEN |

## Staleness (computed when rendering)
Fresh < 45 days · aging < 90 · stale ≥ 90 or past `refresh_by`. Shown on every layer with its confidence.

## The dashboard (atlas.html, shown with show_visual)
Dark, readable, one page with a top nav. Decision layers open, inventory layers folded (`<details>`), every
fold's handle carries a one-line summary ("Census: 23 channels · 4 tiers"). Thumbnails as
`https://i.ytimg.com/vi/<id>/hqdefault.jpg` linked to the watch page; a malformed ID shows a red box.
0. **THE READ**: `som.read`, then one line per niche (`read`, or "read PENDING"), then the ★ cells.
1. **SOM overview**: seeds pinned "★ you are here", boundary statement, layer fill state per niche (fog of
   war: which layers are built, PENDING, stale), counts and ID-gate result.
2. **Audience profiles**: cards with quotes; unevidenced claims in red UNVERIFIED.
3. **One section per niche** (seed niche marked): its read, then folds: triggers (open), census by tier
   (channel, subs, labels and axis chips tinted by confidence, ID badge ✓ / ✗ MISMATCH / unchecked / no ID,
   also-in chips, outlier note, proof thumbnails), packaging families (pixel-verified badge or "inferred",
   example thumbnails, packaging read, flags), title DNA (formula table, emotion cocktail, anchors, power
   vocab, taboo, title shape, whitespace, templates), format inventory (format, engine, status, proof),
   outlier leaderboard (title, channel, date, views, archetype, thumbnail; velocity trend).
4. **Overlaps**: edges with weight, shared count and basis.
5. **Whitespace matrix**: ★ / opportunity cells open with their dims and evidence thumbnails; the rest
   folded.
6. **Communities** per market, local and foreign, with evidence or [unverified].
7. **Method and provenance**: sources that answered, dates, notes.
Write it to `_atlas/atlas.html`, check with `preview_visual` (no console errors, sections present), then
`show_visual`.
