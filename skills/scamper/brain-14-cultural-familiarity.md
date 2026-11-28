# Brain rule 14: cultural familiarity

Every format has TWO sub-layers that travel differently across cultures:

1. **Content format**: title templates, emotional engine, narrative structure, milestone pacing, content logic.
   The mechanical, portable part. Example: Nick Invests's "Why Everything Changes After [milestone]" +
   vindication engine + milestone-ladder psychology.
2. **Visual / cultural format**: the specific character style, aesthetic, cultural references. The culturally
   embedded part. Example: Nick's Family-Guy-parody 2D cartoon character.

**The content format ALWAYS travels. The visual / cultural layer does NOT always travel.**

An empty supply lane in a target culture is NOT automatically an opportunity. It may mean the audience isn't
primed for this visual idiom at all: nobody tried because nobody should.

## When this rule applies

| Bend type | Familiarity check |
|---|---|
| Same country, same culture (niche swap, demographic bend inside one country) | **SKIP**: both layers travel together |
| US <-> UK (same language, similar media culture) | **Lightweight cosmetic only** (UK / AU / CA special case below) |
| US <-> Australia | **Lightweight cosmetic only** |
| US <-> Canada | **Lightweight cosmetic only** |
| Other English variants (Indian, Irish, South African, Nigerian, Filipino, etc.) | **NOT valid bend targets: drop** |
| Cross-language bend (US English -> German, Japanese, Korean, Italian, French, etc.) | **FULL familiarity check required** |

## The full familiarity check (language bends only)
Before committing to a language bend, check that the source format's visual / cultural layer is validated in
the target culture, in ANY niche, not just the target niche.

1. **Name the source format's visual / cultural sub-layer.** What style makes this format recognizable? Write
   it down. Example: Nick Invests = Family-Guy-parody 2D cartoon character + white background + block-caps
   yellow/red text + red arrows.
2. **Search the target culture's YouTube for channels using that visual style in ANY niche** (cooking, history,
   science, gaming, anything). You are checking whether the target audience CONSUMES this visual idiom at
   scale anywhere. Use `youtube_search` with target-language words (sorted by views) and `search_channels` with
   the target `languages` filter, then look at what comes back with `view_thumbnails`: the style is a visual
   question, a title can't answer it (tools.md jobs 5, 9).
3. **Apply the medium-threshold rule:**
   - **Validated**: at least one channel whose videos consistently hit **100K+ views per video** with a
     comparable visual style, in ANY niche. **Subscriber count does NOT matter**; per-video performance is the
     cultural-pull signal. A 10K-sub channel hitting 200K+ per video proves traction NOW; a 500K-sub legacy
     channel with dead recent videos proves nothing current. Alternative: several smaller channels with videos
     hitting 20K+ each AND real engagement (not dormant, not sub-5K-views noise).
   - **Not validated**: only dead channels, tiny channels with bad views, or the style doesn't exist at scale
     in the target culture.
   - **Adjacent validated**: the source style isn't there, but a DIFFERENT animated-character style is
     validated at scale (e.g. Germans don't watch Family-Guy-parody, but they do watch a cleaner
     business-suited animated explainer at 100K+ per video).
4. **Verdict:**
   - **Validated** -> the style is familiar; the bend goes on to the normal demand / supply / RPM checks,
     maybe with minor cosmetic tweaks.
   - **Adjacent validated** -> **KEEP-WITH-ADAPTATION**: import the validated target-culture visual style into
     the source's content format (below).
   - **Not validated at all** -> **KILL the bend.** The audience isn't primed for this visual idiom in any
     form. No amount of topic demand rescues a format the audience can't culturally receive.

## Adaptation guidance (KEEP-WITH-ADAPTATION)
**ADAPT (visual / aesthetic layer, change to match the target culture):**
- Character design (swap the culturally specific character for the validated target style)
- Colour palette
- Animation motion style (cleaner vs chaotic vs sketch-like)
- Cultural references in the visuals (iconography, props, setting)
- Voice register and accent
- On-screen typography, if the target culture uses different norms

**KEEP (content / structural layer, don't change):**
- Title templates (translated, same structure: "Why Everything Changes After [X]" mapped to the target
  grammar)
- Emotional engine (vindication, aspiration, fear stack: engines travel across cultures)
- Narrative structure (milestone ladder, psychology-first reframe)
- Pacing and video length
- Content logic (the actual insights about money, career, etc.)

The content format stays the source's. The visual layer becomes whatever the target culture already consumes at
scale.

## UK / Australia / Canada special case (cosmetic only)
US -> UK, US -> Australia and US -> Canada are the ONLY same-language cross-culture bends SCAMPER considers.
Same language, similar media culture, high familiarity with the American animated-explainer tradition. **No deep
familiarity check.**

Cosmetic adaptations only (keep character identity, format structure, title templates, emotional engine and
content logic intact):

| Target | Voice / accent | Currency | Institutional refs | Cultural notes |
|---|---|---|---|---|
| **UK** | British accent | £ | ISA / SIPP / NHS / HMRC / Council Tax | "uni" not "college", British hairstyle / clothing cues, British touchstones |
| **Australia** | Australian accent | AU$ | Superannuation / ATO / Centrelink / Medicare | "uni" not "college", Australian mannerisms and touchstones |
| **Canada** | Subtle Canadian voice (mostly American-sounding, occasional Canadianisms) | CA$ | RRSP / TFSA / CRA / CPP / EI | "university", generally American-adjacent, Canadian touchstones |

Canada is the lightest touch: same vocabulary and visual norms as the US in most respects, so it's mostly
currency, institution names and subtle voice cues. UK and Australia need more aesthetic adjustment (character
hairstyle, clothing, a more distinct voice).

**NOT valid English bend targets** (dropped whatever the topic demand): Indian, Irish, South African, Nigerian,
Filipino and other regional English variants.

## Why this matters
When supply is empty in a target culture, check WHY before calling it an opportunity:
- **Germans watch cartoon-character content in other niches at scale** -> the lane is empty because nobody has
  tried finance yet. KEEP.
- **Germans don't consume cartoon-character content at all** -> the lane is empty because the style doesn't
  land. KILL; the format pre-fails at the cultural layer.
- **Germans consume a DIFFERENT animated character style at scale** -> adapt the source content format to THAT
  style. KEEP-WITH-ADAPTATION.

Empty supply + no cultural familiarity = the market has pre-rejected the format. Launching there is a lottery
ticket, not a strategy.

## Culture swaps inside one language (axis 8 / 9 note)
A swap of the persona's culture or ethnicity (e.g. a different elder in an AI-elder testimony format) only wins
if the new culture ADDS a belief the audience already holds while PRESERVING what the comments show is
load-bearing. Read the comments first: if nobody mentions the persona's nationality, the anchor is
culture-neutral, and a swap that trades the load-bearing element away is a downgrade, not a bend. A more
culturally specific persona also raises the AI-authenticity bar (viewers hold strong priors on how that person
looks and sounds). Details: `brain-22-bend-axis-grid.md`, axes 8 and 9.

## Where this is enforced
- **scamper-translate, Route B (foreign languages: DE, JA, KO, IT, FR, EL, PL, CS, RO, HU)**: runs the
  cultural familiarity check (its Action E) as a mandatory step of deep validation.
- **scamper-translate, Route A (UK / AU / CA)**: skips the familiarity check; plans the cosmetic adaptation
  from the table above.
- **scamper-translate, Route C (forbidden)**: rejects at once.
- **scamper-generate**: flags and ranks axis-4 (Language) benchmarks but does NOT execute them; execution
  belongs to scamper-translate.

## See also
- `brain-22-bend-axis-grid.md`: cultural familiarity is the gating check on axis 4 (Language).
- `brain-05-format-portability.md`: portability splits into same-culture vs cross-culture.
- `brain-10-supply-gap.md`: empty supply may mean cultural pre-rejection, not opportunity.
- `brain-02-emotional-engine.md`: engines travel across cultures even when visual layers don't.
- `ref-forbidden-patterns.md`: dropped English variants, and the rule that a language bend is never validated
  in English.
