# The Right Turn look on a bodycam compilation

Measured from Right Turn, "The ENTIRE Story of Jeepers Creepers in 47 Minutes" (frame by frame: 783 cuts, text read
once a second, every animation at 24 fps, loudness and spectrogram). All numbers at 1920x1080. Every graphic below is
an HTML scene you write (`scenes/<name>.html`) and place with `studio_edit` (scene + vars, anchored to the words that
earn it). Check each on frames with `studio_look`.

## What maps to what
| Right Turn (film recap) | Compilation |
|---|---|
| hook over franchise-wide flash cuts, red Comic words | narrated hook block (30-38 words, at least 200 characters, 8-12 s) over 4-6 flash cuts of the strongest moments of DIFFERENT incidents; red words instead of white captions for that block |
| "There are four movies" + poster row, later ones pixelated | "There are ten arrests." + a card row: one card per incident (a strong still), the first clear, the rest pixelated |
| COMING UP... over the scariest shot | on the first montage excerpt and every flash-forward |
| film title card | at the start of each incident's first body clip: still card + red line + "THE COLD FRIES STOP" + "(KENNESAW, GA • 2023)" |
| red name on each character | a role label ("THE DRIVER", "THE MANAGER", "OFFICER") the first time the footage or narration identifies them, unless the release or court record names them. Never minors or bystanders |
| red quote on key lines | 1-2 key lines per incident, profanity starred |
| lore boards, real-world bridges | evidence boards for what footage can't show: the call that brought police, record, charges, court outcome, sentence, lawsuit, policy change, what next. Never in place of a playing clip |
| end-of-film tease + COMING UP | end of each incident: one tease sentence + a 3-5 s COMING UP excerpt of the NEXT incident's peak (its own audio) |
| closing board + "who's next?" + CTA | last block: closing board with outcome stamps per incident (CHARGED / SENTENCED / CHARGES DROPPED), a "who's next?" polaroid, the CTA over ~10 s of the channel's next or related video |
| gore mosaic, child-face sticker | mosaic for injuries, IDs, plates, phone numbers; a sticker over minors' and bystanders' faces |

The compilation rules still win: cold open + delayed payoff and the intro approval stop; checkpoints riding on the
clip; never over a peak; no calm footage; agency credit bottom-right; white captions on clip dialogue and narration
(the hook block excepted).

## 1. Footage look
| Element | Value |
|---|---|
| RGB split | red channel ~4 px left, blue ~4 px right, on every footage frame |
| Softness | slight blur (sigma ~0.55), a touch more contrast and saturation, faintly warm (grade) |
| Halftone | round dot screen, ~12 px pitch, ~9 % dark dots + offset light dots, over all footage (overlay scene, top layer) |
| Vignette | dark corners, clear centre (radial 50 % > 100 %, ~0.5 black) |
| Boards | no RGB split; their own dark-brown board texture + stronger vignette |
| Transitions | hard cuts; the only "transition" is the board polaroid zoom-through into a new section |

## 2. Type and colour
| Use | Font | Treatment |
|---|---|---|
| hook words, name and quote labels | Comic Sans MS Bold (fallback Comic Neue 700) | red ~#E60B0B, black outline ~16 % of size, small hard drop shadow |
| COMING UP... | Comic Sans MS Bold | white, 10 px black outline + soft black glow |
| section title | Titan One | red, thin black outline, hard shadow down-left (-5, 6) |
| title sub / year | Titan One | white, black outline |
| newspaper masthead | UnifrakturMaguntia | near-black |
| headline | Old Standard TT Bold, caps, slightly condensed | near-black |
| deck, body, photo caption | Tinos (deck and caption italic) | near-black; highlighter #FDE94A |
| handwriting (polaroids, stickies, notes, index cards) | Patrick Hand | dark grey; marker red #D3181F for notes |
| stamps | Anton caps, double border, grunge mask | marker red, ~90 % opacity |
| ticket band, small print | Special Elite | cream on a red band |

## 3. Hook
- 8-12 s; the voice starts on frame 1. Formula: "Today you'll see how [subject] ends [the most shocking later image]
  and somehow [the paradox]. There are [N] arrests." Every phrase has a matching shot.
- Flash cuts ~2 s each, each shot matching its words.
- Red Comic words, 1-3 at a time, cut on the voice ("TODAY" / "YOU'LL SEE" / "HOW A" / "DRIVE-THRU" / "ORDER" /
  "ENDS IN" / "HANDCUFFS"), centred (y 50 %), ~84 px. Group them by hand: every word once, in order (automatic pairs
  split "ENDS UP" badly).
- COMING UP... top-left (x 44, y 22, ~74 px) over the scariest shot: slides in from the left in ~6 frames (30 fps),
  leaves upward.
- On "There are N ...": the card row pops in left to right (stagger ~4 frames), ~390x580 each, rounded corners, drop
  shadow, on dimmed footage. Card 1 clear; the rest pixelated (~12 blocks wide).
- Hard cut into incident 1; its first shot blurs in (sharp after ~5 frames).

## 4. Incident title card (once per incident)
- Lands ~0.5 s after the section's first shot; holds ~3 s; out in ~8 frames.
- Card 290x415 at x 58, y 597 (bottom-left), rotated -4°, 4 px dark border, 14 px rounded, shadow.
- Red line 8 px at y 804, from x 395, exactly as wide as the title.
- Title Titan One ~104-110 px red; sub "(KENNESAW, GA • 2023)" white ~46 px below.
- Timing (30 fps): card rises and rotates in frames 0-9 (spring, slight overshoot); line draws left to right 8-15;
  title wipes in 14-19; sub 18-23.
- The card is a still from the incident, cropped to the card's shape around its subject.

## 5. Labels
| Label | When | Look |
|---|---|---|
| name | each identified person, the first time the narration or footage identifies them while on screen | red Comic caps ~60 px beside the face or at the chest, pops in (scale 0.45 > 1.1 > 1, ~5 frames), 2-3 s, pops out |
| quote | 1-2 key lines per incident ("WHERE ARE MY FRIES?") | same style inside quotes, lower centre near the speaker's chin (y ~0.78), profanity starred |
Place them on a frame of that clip so a label sits beside the face, never on it, and clears the credit and the
captions (keep y at or above 0.82 of the height).

## 6. COMING UP flash-forward
At the end of an incident the narrator teases ("But this isn't the last we'll see of him...") and a 3-6 s shot from
LATER in the video plays under the COMING UP tag. Every tease is paid off later.

## 7. Evidence boards
A board is a narration block whose picture is an animated corkboard scene instead of footage.
- Dark-brown textured board, strong vignette, slow camera: re-centres on each new item (~22 frames, ease in/out), a
  gentle push-in (~1.2 % zoom per second) and a slight handheld drift. A clipping fills ~55 % of the width; the
  camera pushes into the body text when the voice reads it.
- Items land one at a time, each on the word it illustrates. 4-8 items per 15 s, never two landing in the same frame.
  New clippings pile on old ones (offset 200-500 px, rotation -3..3°); stamps and stickies sit on or next to what they
  comment on (within ~450 px).
- Item kinds:
  - **clipping**: torn edges, aged paper; invented generic masthead ("The County Record", "The Evening Chronicle");
    dateline row; caps headline; italic deck; short rule; justified body; halftone B&W photo with a label strip or
    italic caption; slides in from a side with a small rotation; paper swoosh.
  - **highlighter**: yellow sweep across the exact 2-4 words as the narrator says them.
  - **polaroid**: white frame, handwritten caption, sometimes tape; a silhouette for people never shown; a still or
    PLAYING footage (muted); drop-in with a plop.
  - **sticky note**: yellow, handwriting ("you'll see why...", "3 days left..."); pop.
  - **ticket** with a red circle on the key words; slides up.
  - **stamp**: slams in (scale 2.3 > 1) with a small board shake and a thud: "CHARGED", "SENTENCED", "LAWSUIT".
  - **red marker**: string between photos (draws on, pins at both ends), "?" on a silhouette, circles, Xs, a calendar
    with days crossed in turn and the key day circled, a timeline with an arc, notes written letter by letter
    (~15 characters a second), red names on photos.
- Facts only from sources. Mastheads invented and generic: never a real outlet's name or logo, never a quote that
  isn't on record. People never shown on camera are silhouettes.
- Board sounds: soft paper swoosh, pops, a thud for stamps, quiet.
- Exit into the next section: a polaroid with the NEXT incident's footage playing; the camera zooms through it and the
  next clip starts on that same shot (title card ~0.5 s later).

## 8. Censoring
- Injuries, readable IDs, plates, phone numbers: a blocky mosaic over the area.
- A minor's or bystander's face: a round sticker (purple disc, white ring, yellow warning icon) pops up from below and
  follows the face (keys every ~0.5 s).
- Profanity in quote labels: starred ("FU***D").

## 9. Ending
Closing board (a headline like "TEN ARRESTS LATER..." with an outcome stamp per incident) > a sticky with the one
loose end > a polaroid with a red "?" captioned "who's next?" > ~10 s fast montage of the next video's subject under
the CTA: "But if you think [X] is [trait], you need to meet [Y] who [stronger trait]. Click the video appearing on your
screen and see how [subject] goes from [small] to [huge]. See you there."

## Retention moves for the script
| Move | Example | How often |
|---|---|---|
| doom foreshadowing | "they better enjoy it while they can..." | every incident's setup |
| object foreshadowing | "But that receipt is about to matter a lot more." | 2-3 per incident |
| promise of a later payoff | "But we'll come back to that at the end." | 1-2 per video, always paid off |
| tease + COMING UP | end of each incident | every incident |
| reveal stacking | "And the craziest part is he called them himself." | inside big scenes |
