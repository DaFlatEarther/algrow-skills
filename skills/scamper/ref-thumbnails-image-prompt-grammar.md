# Image-prompt grammar: SLCT × archetypes

Always loaded by the scamper-thumbnails skill. It turns an archetype recipe (`ref-thumbnails-index.md`) into a
written image prompt that is both structurally sound (SLCT) and faithful to the archetype, then sends it to the
app. The app's image models take written prompts, so this grammar is the prompt-writing guide for every
thumbnail variant.

---

## Making the thumbnail in the app
| Need | Tool | Cost |
|---|---|---|
| Thumbnail (default) | `prefill_thumbnail`: opens the Thumbnail Studio with the title, style references and instructions filled in; the user reviews and presses Generate | Free. **Preferred.** |
| Thumbnail rendered right here | `generate_thumbnails`: renders in the sidebar (usually 30–90 s), saved to Thumbnail Studio history | **Spends credits: ask first**, and only when the user wants renders now |
| Style references | `find_thumbnail_references` (outlier thumbnails on a topic); or the channel's own top outliers / the niche map's examples | Free |
| Look at references or results | `view_thumbnails` (YouTube videos); `list_thumbnail_history` (the user's past renders, with image URLs) | Free |
| Any image that is NOT a thumbnail (a character bible, a prop, a b-roll still) | `prefill_image` (free, user presses Generate) or `generate_image` (spends credits, ask first) | |

**How a variant goes in:**
- The SLCT prompt (below) goes in as the instructions; the variant's title as the title.
- **Attach style references whenever you have them.** Reference pixels carry style, layout, typography and
  colour far better than words: with a reference attached, keep the prompt lean and don't over-describe the
  style. Proven prompt shape for reference-conditioned work:
  > Use the attached thumbnail as the EXACT style / layout / typography / colour reference. Create a new 16:9
  > YouTube thumbnail in the identical style, but change the topic to "<TOPIC>". KEEP: <the channel's grammar
  > elements>. CHANGE: <hero subject + text swaps>. Photorealistic, high contrast, 16:9.
  Several references can go in one run.
- One variant = one prefill (or one render). Prefill the strongest variant first and list the others' prompts
  in the chat so the user can swap them in.

**What to hand the user per variant (output contract):** one sentence on which archetype/template was matched;
the complete prompt in one fenced block; optionally one A/B variant that changes exactly one variable; a
two-line postscript: what to test, and what to try if it misses.

---

## The SLCT framework
```
16:9, 1280×720. SUBJECT: [...]. LIGHTING: [...]. CAMERA: [...]. TEXT/DETAILS: [...]. High saturation, vivid contrast, hard rim light + soft key.
```
- **SUBJECT**: who/what, expression, pose, frame placement, crop.
- **LIGHTING**: key light, rim light, colour temperature, background gradient/treatment.
- **CAMERA**: lens mm, angle, framing, resolution.
- **TEXT/DETAILS**: word count, exact words in `"double quotes"`, font *weight descriptor*, colour, stroke,
  placement, what the zone should hold.

**Non-negotiables:**
- Brief, don't tag: full sentences, not keyword syntax.
- Quote literal text in `"double quotes"`.
- Headline ≤ 6 words (≤ 5 is safest for clean text rendering).
- Canvas declaration (`16:9, 1280×720`) at the START.
- Positive framing only: describe what should be there, not what shouldn't.
- Force the CTR look explicitly: `high saturation, vivid contrast, hard rim + soft key`.
- Reuse identity tokens verbatim across a series.
- Keep prompts ≤ 150 words.

---

## Per-archetype SLCT recipes (Tier 1)
Fill the brackets with topic-specific content.

### A01 Anatomical Half-Split
- **SUBJECT:** vertical split; left = white block with an all-caps black sans text stack; right = AI medical
  illustration of [body system / organ] with one bright accent on the "problem" area.
- **LIGHTING:** flat editorial left; cool clinical right with one warm glow on the diseased part.
- **CAMERA:** straight-on flat editorial, eye level, native 1K.
- **TEXT/DETAILS:** 3–5 words, heavy condensed sans, black on white, left half only; right half text-free.

### A02 Zero-Text Cinematic
- **SUBJECT:** wide one-point-perspective view of [restricted-access location / machinery interior],
  symmetrical, vanishing centre.
- **LIGHTING:** dramatic ambient with one practical accent light; cool palette + one warm source.
- **CAMERA:** wide 24 mm, symmetrical, eye level.
- **TEXT/DETAILS:** ZERO text; the image carries 100% of the meaning and leaves the title to do its work.

### A03 Bodycam UI Frame
- **SUBJECT:** [scene] seen through a faux recording HUD (REC dot, battery, "AXON 1" timestamp, "cam_01"
  label); subject mid-action.
- **LIGHTING:** harsh, slightly underexposed, fluorescent tinge.
- **CAMERA:** wide 18 mm, slightly low angle, handheld feel.
- **TEXT/DETAILS:** one white sans line of "stunner dialogue" in `"quotes"` ≤ 6 words; red "REC" dot top left;
  timestamp top right.

### A05 Before → After Money Arc
- **SUBJECT:** side by side: left = "ZERO" in a white block, right = "$1.1M" (or the specific number) in green;
  red dotted arrow connecting; creator's face centre holding cash (or a topic-relevant hero object).
- **LIGHTING:** clean studio, hard rim left and right.
- **CAMERA:** flat editorial, straight on.
- **TEXT/DETAILS:** "ZERO" and the exact number in `"quotes"`; one accent (red arrow); heavy condensed sans-serif.

### A06 Day-1 vs Day-N Body Split
- **SUBJECT:** anime/illustrated bodies side by side; left = problem area highlighted red; right = glowing
  definition with a cyan accent.
- **LIGHTING:** stylized cel shading.
- **CAMERA:** flat editorial.
- **TEXT/DETAILS:** "DAY 1" / "DAY 10" in `"quotes"`, yellow with drop shadow, heavy condensed sans.

### A08 VHS Found-Footage Frame
- **SUBJECT:** [creepy figure / unsettling sign] centre; heavy degradation, scan lines, tracking artefact.
- **LIGHTING:** flashlight or one off-camera source, mostly black.
- **CAMERA:** 4:3 letterboxed inside 16:9, low-angle handheld.
- **TEXT/DETAILS:** red REC dot top left; tracking artefact bottom right; yellow/orange highway-warning accent;
  ≤ 4-word title in degraded uppercase sans.

### A09 AI-Glitch Sci-Fi Reveal
- **SUBJECT:** surreal AI subject (single eye / silhouette / abstract figure) + chromatic aberration + lens
  distortion.
- **LIGHTING:** cosmic / dimensional rift; cyan + magenta complementary split.
- **CAMERA:** medium telephoto, slightly off-centre.
- **TEXT/DETAILS:** parenthetical caption ≤ 5 words, e.g. `"(YES, REALLY.)"`, heavy condensed sans, one bright accent.

### A10 One-Word Cinematic Render
- **SUBJECT:** 3D cinematic scene (battle / royal court / catastrophe) below the headline; isometric; one figure
  as focal point.
- **LIGHTING:** dramatic chiaroscuro; blood red as the one accent.
- **CAMERA:** isometric 35 mm, slight Dutch angle.
- **TEXT/DETAILS:** ONE huge word in `"quotes"` over the top half (`"CURSED"`, `"INBRED"`, `"BANNED"`), white
  heavy display sans.

### A11 Crude Stickman Caption Stack
- **SUBJECT:** whiteboard-grade 2D drawing of one emotional stickman (eyes wide, hand on head).
- **LIGHTING:** flat; whiteboard / off-white background.
- **CAMERA:** flat editorial.
- **TEXT/DETAILS:** stacked yellow caption blocks on the left, black sans text in `"quotes"`, 3–6 words over two lines.

### A12 Raw Wildlife Drama
- **SUBJECT:** one high-resolution wildlife photo at peak conflict, predator vs prey, frozen mid-strike.
- **LIGHTING:** golden hour or dramatic natural; one sharp focal subject.
- **CAMERA:** telephoto 200–400 mm, eye level with the action.
- **TEXT/DETAILS:** ZERO text; the audience completes the story.

### A13 Cartoon Icon Grid
- **SUBJECT:** 3×2 grid of hand-drawn line illustrations (religious/cultural icons, taxonomies), a label under each.
- **LIGHTING:** flat parchment background; one warm accent (a single fire / lotus / candle inside one icon).
- **CAMERA:** flat editorial, straight on.
- **TEXT/DETAILS:** 6 short labels (1–2 words each) in `"quotes"`, clean serif; no headline overlay (the title
  sits in the YouTube row).

### A14 ME → IT Confrontation
- **SUBJECT:** wide shot of a run-down [property / object / system] filling the frame; creator's cut-out face
  bottom right; exaggerated red arrow + "ME" caption from creator to property.
- **LIGHTING:** muted blue-green-grey, slight overcast.
- **CAMERA:** wide 24 mm, slightly low angle to elevate the property.
- **TEXT/DETAILS:** "ME" in `"quotes"`, white sans; large red arrow with a 4 px black outline; the subject points.

### A15 Cinematic Backshot Arrival
- **SUBJECT:** [protagonist + optional second figure] from behind, walking toward a run-down rural [property /
  asset]; one vivid prop (yellow suitcase / red bag) as the emotional anchor.
- **LIGHTING:** muted greens/browns + one vivid prop pop.
- **CAMERA:** medium-wide 35 mm, eye level, slight low angle following the gaze.
- **TEXT/DETAILS:** ZERO text. Asian-format aesthetic; implied story.

### A16 AI Political Collage
- **SUBJECT:** photoreal AI composite: central authority figure with [mark / wound / sign], two flanking [world
  leaders / icons], missiles + flags + fire behind.
- **LIGHTING:** red/orange fire palette throughout; amber subtitle glow.
- **CAMERA:** medium telephoto, central composition.
- **TEXT/DETAILS:** bottom red banner with a 3-word doom title in `"quotes"`, heavy condensed sans; amber subtitle
  ≤ 4 words (`"Ezekiel saw it"` style).

### A17 Wealth-Modesty Split-Frame
- **SUBJECT:** composite: left = clean celebrity portrait in a suit / wealth context; right = paparazzi-grade
  photo of the same person at Walmart / in an old truck / grocery shopping.
- **LIGHTING:** left polished studio; right grainy paparazzi flash.
- **CAMERA:** left portrait; right paparazzi long lens, slight motion blur.
- **TEXT/DETAILS:** black caption strip top right with quoted incredulity in `"quotes"`
  (`"SO RICH... WHY LIVE LIKE THIS?"`), heavy condensed sans, white.

### A18 Physical Metaphor Demo
- **SUBJECT:** real presenter (cropped left or right) holding/touching a physical metaphor: a house of cards
  with national flags, a falling tower, a chess piece on the brink.
- **LIGHTING:** studio grade, calm presenter, one practical accent light on the metaphor object.
- **CAMERA:** medium 50 mm, slight low angle on the metaphor.
- **TEXT/DETAILS:** one yellow word in `"quotes"`, ≤ 2 words (`"COLLAPSING"`); curved arrow to the metaphor's
  weak point.

---

## Channel-canon prompts (Tier 0: locks for Variant 1)
A channel with a locked canon gets a fixed prompt skeleton reused verbatim for every episode. Build it from the
channel's own top outliers. Two worked examples of the shape:

**Oil-portrait history / dynasty canon**
```
16:9, 1280×720. SUBJECT: Left 55% — masterful oil painting portrait of [ROYAL NAME] in [Velázquez / Holbein / Vigée-Le Brun] court-portrait style, rich impasto brushwork, visible oil texture, cracked varnish; physical features dramatically amplified ([anomaly: Habsburg jaw / scoliosis / kohl eyes / tearful eyes / deformity]); direct eye contact with viewer. Right 45% — cold blue-white medical CT scan of [relevant skull/anatomy] luminous against pure black. Mid-ground 40% opacity glowing coloured DNA double helix overlay. LIGHTING: cinematic Rembrandt left; cold clinical right; dark desaturated [palette] oil-painted gradient background. CAMERA: editorial poster graphic, flat composition, native 2K. TEXT/DETAILS: the base image is text-free — all text is added afterwards (yellow bottom banner, gold dynasty sticker top-left, red arrow). Bottom 18% darker for the banner zone, top-left uncluttered for the sticker zone, centre gap open for the arrow zone. Oil-painting face with amplified features. Flat vector overlays planned. High contrast.
```
Series identity lock (only when Image 1 is a character bible, e.g. made with `prefill_image`):
> "Keep the facial features exactly identical to Image 1 — same eye colour, nose shape, jaw, skin tone."

**Investigative firearms-industry canon**
```
16:9, 1280×720. SUBJECT: single hero object [firearm / ATF document / gun-show booth / failed-manufacturer logo] centre or centre-right, dramatic rim lighting, one red scandal element (BANNED stamp / X / warning triangle / slash). LIGHTING: hard rim left + soft key right, dark navy-black (#0a0e1a) or charcoal (#1a1a1a) background, photorealistic investigative-documentary look. CAMERA: medium-tight 50mm, eye level on the object, native 1K. TEXT/DETAILS: 2–4 word headline in "quotes", heavy bold condensed uppercase display sans, white with an optional yellow accent; news-authority cue (ATF seal / redacted-doc fragment / yellow-and-black warning tape) in a corner; max 5 colours total (black + navy + white + yellow accent + red). High saturation, vivid contrast, hard rim light + soft key.
```
(The original canon named Oswald / Bebas Neue / Anton; the grammar rule is to use weight descriptors instead,
so the descriptor above replaces them.)

---

## Borrowed-authenticity layers (Slot 4 swaps)
When Slot 4 is an "authenticity layer swap", add ONE of these to the picked archetype's SUBJECT / LIGHTING:

| Layer | Add to SUBJECT | Add to LIGHTING / DETAILS |
|---|---|---|
| **Leaked-doc HUD** | Document fragment bottom right with redacted black bars + [agency] watermark | Slight green tint, scan-line texture, "CLASSIFIED" or "REDACTED" stamp |
| **Paparazzi grain** | Subject in a low-quality candid pose, slightly blurred, off-centre crop | Harsh on-camera flash, slight motion blur, telephoto compression |
| **VHS tracking** | Heavy degradation, RGB chromatic aberration, scan lines, tape tracking artefact | Red "REC" dot top left, timestamp burn-in, 4:3 letterbox inside 16:9 |
| **Bodycam REC** | Faux AXON / Reveal HUD, battery indicator, cam_01 label | Slightly underexposed, fluorescent tint, handheld feel |
| **AI-glitch chromatic** | RGB split, lens distortion, dimensional-rift effect on the subject | Cyan/magenta complementary tint, parenthetical caption |
| **Forensic-report overlay** | One loose document sheet in the lower foreground with a vivid graph (chromatogram / gel band / karyotype / isotope chart) + red verdict stamp | Slight paper texture, hand-ruled edges |

Natural defaults: investigative/industry channels → leaked-doc HUD (agency documents) or forensic-report
overlay (court filings, ballistic reports); history/dynasty channels → forensic-report overlay (a published
study, an autopsy record).

---

## Anti-patterns
Prompt writing:
- ❌ Tag-soup prompts (`dog, park, cinematic, 4k, --ar 16:9, masterpiece`)
- ❌ Headlines over 6 words
- ❌ Negative prompts (`no clutter`, `without people`)
- ❌ Forgetting the canvas declaration at the start
- ❌ Font names (`Inter`, `Helvetica`): use descriptors (`heavy condensed sans-serif`)
- ❌ Long preamble inside the prompt: keep it ≤ 150 words
- ❌ Drifting identity tokens between episodes of a series: reuse them verbatim
- ❌ Over-describing the style when a reference image is attached

Thumbnail-specific:
- ❌ Two saturated colours fighting (Rule 1, unless a channel-canon override)
- ❌ Image and title showing the same beat (Rule 4)
- ❌ Random stock faces (lever 11)
- ❌ Photoreal 3D for explainer formats (lever 12: crude wins)
- ❌ Polished gloss when "found footage" is the engine (Rule 3)
