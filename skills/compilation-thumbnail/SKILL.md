---
name: compilation-thumbnail
description: Make a realistic police-bodycam-look YouTube thumbnail for a bodycam or police compilation video. Give a reference picture and the headline text (optionally a character photo or a character type); the agent fills a fixed bodycam-correction prompt with your text and the scene, generates three variants by editing the reference, checks them letter by letter and hands over the best.
---

# Compilation Thumbnail

A thumbnail that looks like a real 720p bodycam frame, with a two-colour headline and a red arrow on the person.
Every run uses one fixed prompt, `base_prompt.json`, kept next to this file in the skill's folder
(read it with Read). Only **the headline text** and **the character / scene words** change so they match the reference
picture. Everything else (bodycam camera style, skin realism, negative prompt, editing strengths, final output) stays
as written.

## Input
- **Reference picture** (required): the thumbnail or frame to edit; its layout, scene and person are kept.
  - An attached picture: use it.
  - A YouTube link: ask the user to attach that video's thumbnail picture (an edit needs the image itself). If they'd
    rather not, use the fallback in step 5.
- **Headline text** (required): replaces "THIS IS INSANE". Always uppercase.
- **Character** (optional): by default the person already in the reference. A **character photo** replaces that person
  (attach it as the second image). A typed **character type** ("old man in a hoodie", "female cop") is described instead.

If the picture or the text is missing, ask for that one thing only. No preview first: the user wants the finished
thumbnail. Say in one line it takes about 3-5 minutes and generates 3 images (credits, approved on the card).

## The run
1. **Look at the reference.** Decide the fields that differ from the prompt's defaults, in plain words. Defaults (the
   original picture): subject "the woman"; skin areas "face, neck, chest, shoulders, arms, and abdomen"; outfit "white
   crop top, black pants, accessories"; fabric "cotton"; scene "black SUV, parking lot, streetlights, and nighttime
   setting"; positions "the woman and vehicle"; time night; arrow red. If a default describes something that isn't in the
   picture, change it. Example for another picture: subject "the man"; skin areas "face, neck, forearms and hands";
   outfit "grey hoodie, blue jeans, white sneakers"; fabric "cotton and denim"; scene "white police cruiser, gas station
   forecourt, canopy lights, and nighttime setting"; positions "the man and the cruiser".
   If the reference is a screenshot of a YouTube thumbnail, note the overlays to remove (duration badge, channel
   watermark, burned-in captions, a neighbouring thumbnail strip).
2. **Fill the prompt** from `base_prompt.json`, the whole JSON as the prompt text, with these changes:
   - `skin_realism.instruction`: "Make <subject> look naturally human and remove the excessive artificial sweat."
     `details[0]`: "Reduce intense glossy reflections across the <skin areas>." `details[1]`: "Preserve subtle, believable
     perspiration appropriate for a <nighttime|daytime> outdoor setting."
   - `clothing_and_anatomy.details[0]`: "Preserve the original <outfit>, and body shape." `details[1]`: "Maintain
     realistic <fabric> texture, folds, and shadows."
   - `environment.details[0]`: "Preserve the original <scene>." `details[1]`: "Maintain the original positions of
     <positions>."
   - **Day** pictures: camera characteristics `[1]` "Natural digital noise in shaded areas.", `[2]` "Limited dynamic
     range with blown-out bright sky and harsh daylight shadows."; environment `[3]` "Retain natural daylight contrast,
     subtle sensor noise, and realistic shadow detail."; final appearance "...daytime frame."
   - Replace `thumbnail_design` with:
     - `headline_text`: the TEXT;
     - `replace_text`: "Replace the words of the existing headline with exactly: <TEXT>. Spell every letter exactly as
       written, nothing added or removed. If the source has no headline, add it in the style below.";
     - `preserve_exactly`: the text style (below), "The <arrow colour> arrow pointing toward <subject>.", "The text
       placement in the upper-left corner.", "The original widescreen composition.";
     - `instruction`: "Keep all text crisp and readable even though the underlying photograph has a low-quality 720p
       bodycam appearance. The headline is a clean graphic overlay, not part of the footage: no blur, noise or distortion
       on the letters.";
     - with overlays to clean: `remove_completely`: "Remove the <overlay> and rebuild the footage behind it naturally."
       per overlay.
   - **Text style** (always, even when the reference's text is another colour; change it only if the user asks): "Bold
     heavy uppercase text with a thick black outline and drop shadow, on two lines: the top line in a bright yellow
     gradient (light golden yellow fading to deep orange-yellow), the bottom line in a bright red gradient (bright red
     fading to deep dark red)."
   - **Character swap** (only with a photo or a type) add `character_swap`: instruction "Replace the person in the source
     image with <the person shown in the second attached image (short description) | the typed type>."; details: (photo)
     "Keep that person's face, identity, skin tone, hair and build exactly as in the second image. Image 1 is the scene and
     layout to keep." or (type) "Make them look like a real, ordinary person filmed on a bodycam, not a model or an
     actor."; "Same pose, position, size in frame, camera angle and lighting as the original person."; "The arrow still
     points at the new person." Set `skin_realism.details[5]` to "Keep the new person's facial identity and natural body
     proportions; keep the original expression and the scene's lighting on them." and
     `editing_strength.identity_preservation` to "Maximum (to the second image)" (photo) or "Not applicable (new
     character)" (type). With a swap, the outfit is what the new character should wear.
   - Add to `negative_prompt`: "misspelled text", "extra words", "watermark", "logo".
3. **Generate**: `generate_image` with `model: "gpt-image-2.5"` (best for text in the image), the filled prompt,
   `reference_image_ids` = the reference (+ the character photo second), `reference_role: "edit"`, `aspect: "16:9"`,
   `count: 3`. The user approves the credits on the card.
4. **Check every variant** (look at each) and pick the best:
   - The headline reads **exactly** the text, letter by letter, no extra words; crisp, upper-left, in the style.
   - The arrow is there and points at the person.
   - The layout matches the reference: same person position and size, same vehicle and scene, 16:9.
   - Same face, expression, age and body proportions (or the character photo's face in a swap).
   - Skin: the heavy oily sweat and plastic shine are gone, real texture, not waxy.
   - It looks like a 720p bodycam frame: soft, slight noise, imperfect exposure. Not cinematic, not wrecked by VHS
     effects or pixelation.
   - No watermark, logo or stray text.
5. **Fix pass**, only if no variant passes. Everything right except the text: one text-only edit of the best variant
   (Algrow `edit_thumbnail`, deferred: ToolSearch, `base_image_url` = that variant's URL) with: "Change only the
   headline so it reads exactly: <TEXT>. Same font, colour, outline, size and position. Keep every other pixel the
   same." Other faults: fix the fields and run step 3 again. Stop after 2 fix tries and tell the user what's still off.
   - Fallback without an attached reference (a link only): `generate_thumbnails` with the video's thumbnail
     (`https://i.ytimg.com/vi/<id>/maxresdefault.jpg`) as the style reference, the title, and the filled prompt as
     instructions. Say the layout may drift from the original.
6. **Deliver** in a few lines: the picked image, why (one line), where the other variants are (AI Studio history), and
   that YouTube wants 1280x720, under 2 MB.

## Traps
- **Moderation refusal**: a model can refuse an edit that zooms in on a woman's body (chest, abdomen, sweat). Retry once
  with narrower skin areas ("face, neck and arms") and an outfit without body words.
- **Garbled or changed text** is the most common fail. Check it letter by letter. One text-only edit usually fixes it.

## Not in the app yet
- Exporting the pick as a 1280x720 JPG under 2 MB (fill 16:9 by cropping, never letterboxing): the user downloads the
  image from AI Studio; it is 16:9 already.
- A text-only edit on GPT Image 2.5 itself: `edit_thumbnail` runs it on Nano Banana Pro.
