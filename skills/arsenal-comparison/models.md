# Models (photo -> render) and footage

## Why renders
The reference's models are clean product renders (some real 3D models, most look AI-made). In the test, raw photo
cut-outs kept dust, grass holes, lamp posts and flat lighting; renders made from the same photos matched the
reference. Use a photo only when no render is possible, and say so at delivery.

## 1. Pick the reference photo (Wikimedia Commons)
Search commons.wikimedia.org (web search / web fetch) for the weapon, e.g. "Su-30MKI Indian Air Force". Choose: the
whole vehicle, 3/4 or side view, the **correct variant** (T-90S ≠ T-90M, Mk1 ≠ Mk1A), few people or objects in front.
Use the 1920 px version's URL. Keep the licence and author for the credits.

## 2. Render
Algrow `generate_image` (ToolSearch), model `gpt-image-2.5` (cheapest; the test used it), aspect 16:9, the photo as
the reference image (two photos of the same variant for accuracy). Ask before spending credits. Prompt:

> Photorealistic high-detail 3D studio render of exactly this <vehicle> (<country> <full name>, same <turret / wings /
> distinctive parts>, same <colour / camouflage> and markings), clean and dust-free. Three-quarter front-left view,
> slightly from above, the WHOLE <vehicle> visible including <gun barrel / wing tips / rotor blades> with empty margin
> around it, about 70% of the frame width, centred. Plain seamless light grey (#EDEDED) studio background, soft
> diffused studio lighting from above, soft contact shadow underneath. No ground, no sky, no people, no text, no
> watermark. Museum-grade 3D model product render.

Aircraft: "landing gear up / down", missiles under wings; ships: "waterline hull, no water"; missiles: "horizontal
side view"; rifles: "side view, muzzle to the right". Vary left / right facing between neighbours.
Fallback when that tool can't take a reference: the in-app `generate_image` with the photo attached by the user and
`reference_role: "subject"`, or `prefill_image` for the user to run.

**Check every render against the photo**: turret shape, number of road wheels, canards / tails, markings. AI invents
text (an Abrams render had "AANRD RUGER" on the barrel) and sometimes the wrong variant; military fans notice. Redo
or crop. Look at all renders side by side (`studio_inspect_media` on each, or a contact sheet scene) before planning.

## 3. Put it on the stage (no cut-out tool yet)
The render's background is the stage grey on purpose: place it in the model scene with `mix-blend-mode: multiply`
and a soft radial mask (opaque in the middle, feathered over the outer ~8 %), so its grey melts into the stage and only
the vehicle and its shadow show. Check at the move's extremes (`studio_look`) that no rectangle edge shows. Erase
leftovers (railings, signs, a second vehicle) by re-generating, not by covering them.

## Credits
A 20-min USA vs X needs ~80-110 renders: check the balance (`get_account`) and say the cost before starting. Voice:
~900 characters per minute of video. Tell the user before starting if the renders don't fit.

## Footage
- **DVIDS** (US DoD, public domain; credit "U.S. Department of Defense / DVIDS" plus the non-endorsement line): its
  YouTube channel (`youtube_search` "<weapon> DVIDS b-roll") or dvidshub.net.
- **Commons videos** (e.g. Korean MoD, KOGL Type 1, CC BY): search Commons for "<weapon> webm".
- **Official ministry uploads** (Indian MoD etc.) are fine for short clips with credit.
- Avoid re-upload / fan channels (logos, music, narration). Get the file with `download_video`, mute it.
- Pick moments that show the thing doing something (firing, moving, launching); 2-4 s, starting after a cut and
  ending before the next one (`studio_analyze_media`).
