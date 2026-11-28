# Style bible (measured)

Source: Right Turn, "The ENTIRE Story of Jeepers Creepers in 47 Minutes" (X-ubmlPlTgc, 47:28). Studied frame by frame:
783 detected cuts, text read on one frame per second, 24 fps sheets of every animation, audio loudness and
spectrogram. All numbers at 1920×1080.

## 1. Global look
| Element | Value |
|---|---|
| RGB split | red channel ~4 px left, blue ~4 px right, on every footage frame (not in the app yet) |
| Softness | slight blur (sigma 0.55), a touch more contrast (×1.05) and saturation (×1.12), faintly warm |
| Halftone texture | round dot screen, ~12 px pitch, ~9 % dark dots + offset light dots, over all footage |
| Vignette | dark corners, clear centre (radial, 50 % → 100 %, ~0.5 black) |
| Boards | no softness or dots; their own dark-brown board texture + a stronger vignette |
| Transitions | hard cuts everywhere. The only "transition" is the evidence-board polaroid zoom-through into a new film |

## 2. Typography and colour
| Use | Font | Colour / treatment |
|---|---|---|
| Hook words, name labels, quote labels | Comic Sans MS Bold (fallback Comic Neue 700) | red #E60B0B, black (#140505) outline ~16–17 % of the size, small hard drop shadow (~6 % of the size, straight down) |
| COMING UP... | Comic Sans MS Bold | white, 10 px black outline + soft black glow |
| Section title | Titan One | red, thin black outline (~7 %), hard shadow down-left (−5, 6) |
| Section year / sub | Titan One | white, black outline (~12 %) |
| Newspaper masthead | UnifrakturMaguntia (blackletter) | near-black |
| Headline | Old Standard TT Bold, caps, slightly condensed | near-black |
| Deck, body, photo caption | Tinos (Times); deck and caption italic | near-black (#1D1915); highlighter #FDE94A |
| Handwriting (polaroid captions, sticky notes, red notes, index cards) | Patrick Hand | dark grey on polaroids / stickies; marker red #D3181F for notes |
| Stamps | Anton, caps, double border, grunge mask | marker red, ~90 % opacity |
| Ticket band / small print | Special Elite | cream (#FBE9D0) on a red (#C3161C) band |
Other colours: paper #EEE8DA (darker #E2D9C4), board #2A2018, sticky #F6DC3C. All fonts except Comic Sans are on
Google Fonts.

## 3. Hook (0:00–0:09)
- 9 s. Narration starts on frame 1: "Today you'll discover how a creature that hunts every 23 years ends up hanging in
  a barn on display and somehow still can't be killed. There are four movies."
- Pictures: 5 flash cuts (~2 s each) of the most striking shots from across the WHOLE franchise (later films
  included), each matching the words (the barn shot on "hanging in a barn").
- Captions: red Comic words, 1–2 at a time ("TODAY" / "YOU'LL" / "HOW A" / "CREATURE" / "THAT HUNTS" / "23 YEARS" /
  "ENDS UP" / "HANGING" / "IN A BARN" / "ON DISPLAY"), centred (y 50 %), ~84 px, cut on the voice. Only the hook has
  captions. Group the words by hand so pairs read naturally ("ENDS UP" together).
- 6.0–7.8 s: "COMING UP..." top-left (x 44, y 22, ~74 px) over the scariest shot (the monster's face): slides in from
  the left in ~6 frames, leaves upward.
- 8.0–9.5 s, on "There are four movies": a row of 4 posters pops in left to right (stagger ~4 frames), ~390×580 each,
  rounded corners, drop shadow, on dimmed footage. Poster 1 is clear; posters 2–4 are pixelated (~12 blocks wide) =
  "you'll find out".
- Hard cut into film 1; its first shot blurs in (sharp after ~5 frames).

## 4. Section title card (once per film / incident)
- Lands ~0.5 s after the section's first shot; holds ~3 s; out in ~8 frames.
- Poster card 290×415 at x 58, y 597 (bottom-left), rotated −4°, 4 px dark border, rounded 14 px, shadow.
- Red line 8 px at y 804, from x 395, exactly as wide as the title.
- Title: Titan One ~104–110 px, red; year "(2001)" white ~46 px below.
- Timing (30 fps): the poster rises and rotates in over frames 0–9 (spring, slight overshoot); the line draws left →
  right 8–15; the title wipes in 14–19; the year 18–23.
- Character names often appear in the same shot.

## 5. Labels
| Label | When | Look |
|---|---|---|
| Name | Every named character, the first time the narration names them while they are on screen (~35 in 47 min) | red Comic caps ~60 px, on / next to the person (chest or beside the face), pops in (scale 0.45 → 1.1 → 1, ~5 frames), 2–3 s, pops out |
| Quote | A handful of key lines the viewer must catch ("BEATING YOU?", "WE'RE FU***D", "YOU WERE ALSO CHOSEN") | same style inside '' '' quotes, lower centre near the speaker's chin (y ~0.78–0.9); profanity starred |

## 6. COMING UP... flash-forward
At the end of a film the narrator teases ("But this isn't the last time we'll see Derry, because in a little while
he'll make another appearance in a pretty disturbing moment") and a 3–6 s shot from LATER in the video plays with
the "COMING UP..." tag.

## 7. Evidence boards
Used for anything the footage can't show: legends / backstory inside the story (0:59–1:12), every real-world bridge
between films (10:44–11:25, 22:12–23:09, 37:29–38:43) and the ending (46:42–47:16). Items and rules: boards.md.
- Dark-brown textured board, strong vignette, slow camera: re-centres on each new item (~22 frames, ease in / out), a
  gentle push-in and a slight handheld drift. A clipping fills ~55 % of the width; the camera pushes into the body
  text when the narration reads it.
- Items land one at a time, each on the narration word it illustrates. New clippings pile on top of old ones.
- Exit into the next film: polaroids of each earlier film line up, then one last polaroid with the NEW film's picture
  and its handwritten "Title, Year"; the camera zooms through it and the next film begins on that same shot (title
  card ~0.5 s later).

## 8. Censoring
- Gore close-ups (eye sockets, mutilated bodies): a blocky pixel mosaic over the area.
- A child actor's face in a disturbing scene: a round sticker (purple disc, white ring, yellow warning icon) pops up
  from below and follows the face.
- Spoken profanity in quote labels: starred ("FU***D").

## 9. Pacing and picture-to-word sync
- 783 cuts in 47:28: median shot 1.96 s, mean 3.6 s; 75 % of shots under 3 s. Hook ~2 s a shot; action 1.8–1.9 s;
  dialogue-heavy dark scenes run longer (some 10–40 s holds where the scene itself is one long take).
- The picture shows what the sentence says, line by line: truck mentioned → truck; "B E A T N G U" read out → the
  plate held ~7 s; "he reads it as beating you" → his face + a quote label.
- Dialogue bites from the film itself: ~19 in 47 min (one every ~2.5 min), 2–5 s, full volume, usually the line the
  narration just set up ("Let him pass you." / "What if it's someone still alive?").

## 10. Sound
- Narration on top, dense (~190 words a minute, pauses 0.1–0.3 s), a male storyteller voice.
- Film sound under the narration as a low bed; full volume during dialogue bites.
- A quiet, continuous low ambient bed under everything, boards included.
- Board items: a soft paper swoosh (clippings, tickets, index cards, calendars, timelines), a plop (polaroids,
  photos), a pop (sticky notes), a thud (stamps, louder: about 0.6 against 0.3 for the rest). Quiet.

## 11. Ending (46:42–47:28)
Closing board ("FOUR MOVIES LATER, THE CREEPER STILL WON'T DIE" + "STILL ALIVE" stamp) → sticky "one detail left
behind..." → polaroid "Jeepers Creepers 2, 2003" + red "Jack Taggart" + "the barn" → calendar 2024 crossed out +
"NEVER SHOWN" stamp → sticky "3 days left..." → polaroid with a glowing red "?" captioned "who's next?" → ~10 s fast
montage of the NEXT video's subject under the CTA: "But if you think the Creeper is persistent, you need to meet
another killer who simply refuses to die. Click the video appearing on your screen and discover how Chucky goes from
a simple possessed doll to a threat capable of terrorizing even the White House. See you there."
