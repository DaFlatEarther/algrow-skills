# Scenes, motion, cast and overlays

Every picture prompt is: the reference lines (what each attached image is) + the **style text** + the scene + the
**environment line** + the corner-clear line (when an overlay sits there) + the character count + the **end line**.
You write only the scene and the motion per shot; the rest is fixed. Pictures: 16:9, high resolution.

## The fixed text (use it word for word)
- **Style**: "Style: hand-drawn doodle cartoon exactly like the reference images — thin slightly wobbly black ink
  outlines, stick-figure people with big round white circle heads, simple dot eyes and expressive eyebrows, thin black
  line limbs, flat muted color fills with no shading and no gradients, clean webcomic look, never photorealistic, no 3D."
- **Environment**: "A full, detailed environment fills the whole frame edge to edge — no plain, blank or empty background."
- **End**: "No text, no letters, no numbers, no watermark."
- **Count**: one character -> "EXACTLY ONE character in the picture, with one head."; two -> "EXACTLY TWO characters
  in the picture, each with one head."; more -> "EXACTLY N characters."; none (and no extras) -> "No people."; always
  followed by "No duplicate characters."
- **Corner clear** (the overlay's spot): top -> "Keep the top quarter of the frame calm and empty (plain sky, wall or
  ceiling)."; topleft / topright -> "Keep the top-left (top-right) corner of the frame calm and empty."; left -> "Keep
  the left third of the frame calm and empty." A pin always uses top-left.
- **Reference lines**: with a location plate: "Reference image 1 is the LOCATION and drawing style: <place desc>.";
  without one: "Reference image 1 shows only the drawing style; do not copy its scene or characters." Then per cast
  member: "Reference image N is <their desc>: draw exactly like that."
- **Motion** (image-to-video): "Simple limited 2D cartoon animation, keep the exact drawing style, colors, line work
  and background of the image. Static camera, no zoom, no pan." + the shot's motion + "Only N character(s), never add
  people." (or "No people appear.") + "Characters do not talk. No new objects, no text."

## Cast (recurring; make each sheet once, keep the files in the project)
Character sheets: full body, standing, centred on a plain flat warm cream off-white background, "Friendly readable
silhouette, arms relaxed.", 2:3. Prompt start: "Reference image 1 shows only the drawing style; draw a NEW character,
do not copy its characters."
- **hero**: the CAVEMAN HERO (round white head, messy spiky dark-brown hair, ragged brown fur tunic over one shoulder,
  small bone necklace, barefoot stick legs)
- **friend**: the BEARDED CAVEMAN (bald round white head, big scruffy black beard, grey fur tunic with dark spots and a
  rope belt, barefoot stick legs)
- **narrator**: the PLAIN STICK FIGURE (round white head, no hair, no clothes, thin black line body)
- **arch**: the ARCHAEOLOGIST (round white head, round black-rimmed glasses, three thin hairs, white lab coat over a
  stick body)
A new era (Egypt, Rome) gets its own characters in the same form ("the EGYPTIAN SCRIBE (round white head, ...)").
Max 3 named characters per shot. Unnamed extras (crowds, market people) are allowed only when the shot says so.

Location plates (wide establishing shot, "Empty — no people, no characters, no figures.", 16:9), e.g.:
- **shelter_in**: the inside of a prehistoric rock shelter with a campfire, fur bedding, stone tools and ochre deer
  paintings, snowy mountains through the opening
- **shelter_out**: a grey rock overhang shelter at the foot of snowy doodle mountains
A style reference for scenes must be environment-rich (the approved one: an archaeologist digging in a rock shelter),
never a cream character sheet.

## Scenes: what was approved
- **Every shot is a full place, edge to edge.** Name the place and 3-5 things in it (campfire, fur bedding, deer
  paintings, woodpile, drying hide, pine trees, a stream).
- **Literal and a little comic.** Show exactly what the line says, exaggerated with cartoon signs: red pulse lines,
  sweat drops, tears, shake lines, thought bubbles, a big question mark, a lightbulb, a heart. Not words.
- **Modern contrast beats get real modern rooms**: "no dentist" = an empty dental clinic, "no painkillers" = a
  bathroom medicine cabinet, the narrator = a living room, the scientist = a lab, "oldest ever" = a museum hall.
- **Abstract lines become places**: a timeline becomes a road through cave -> huts -> pyramids -> temple; "a hole in
  your molar" happens inside a giant cartoon mouth.
- **Vary**: wide / medium / close-up; inside / outside; dawn, bright day, sunset, night.
- **Continuity**: a place used 3+ times gets a plate first; every shot there uses it as reference image 1. A plate can
  show the opening (snowy peaks through the shelter mouth) so close shots still have depth.
- **No text inside pictures.** Symbols are fine. All words are overlays.

## Motion (the 3-5 s clip)
One main action from the character + one or two ambient motions (fire flickers, smoke rises, trees sway, birds fly
off). Never a camera move. Characters never talk. A redraw that fixes a clone adds "only one character". Clip length
from the built shot: ≤ 2.9 s -> a 3 s clip, otherwise 5 s (so build once after voicing, before animating).

## Overlays (scenes on top, never drawn in)
Colours: cream `#f6f1e4`, red `#c62a2a`, ink `#151515`. Every text gets a cream outline (text stroke 12-16 px in
cream, painted under the fill). Pop-in = a spring (damping 11, stiffness 180, mass 0.6).
| Overlay | Use it for | Look | Sound |
|---|---|---|---|
| card | the opening time / place ("14,000 YEARS AGO"), a new era per chapter | Gochi Hand 150 px ink on a cream paper strip (padding 18/64, radius 14, 5 px ink border, hard shadow 8 10 0 25 % black), tilted -2°, near the top (90 px), scaling 0.85 -> 1 as it fades in; the shot still has its scene behind | soft swoosh 0.2 |
| pin | every new real place ("NORTHERN ITALY", "MEHRGARH, PAKISTAN"), when it first appears | top-left (70, 54): a red map pin (54×74, ink outline, cream centre dot) + Gochi Hand 80 px ink, dropping 24 px in | plop 0.3 |
| keyword | the punch word of a line, red handwriting ("Screaming!", "Insane", "Genius") | Kalam 700 132 px red, scale 0.4 -> 1 with a -6° -> 0 turn; positions: top (centred, 34 px down), topleft (90, 34), topright (right 90, 76 px), left (150, 330) | cartoon pop 0.35 |
| label | quoted numbers and facts in black caps ("“OLDEST DENTAL WORK EVER”") | Gochi Hand 92 px ink, sliding 20 px down as it fades in; same positions, 44 px down (30 for topright) | soft swoosh 0.25 |
| x | "no dentist", "not for hunting": a red X over the object | two red marker strokes (46 px, round caps) drawn one after the other over the middle (760×760 box): the first over frames 0-5, the second 4-9 | light thud 0.45 |
Frequency: card at the opening and each era jump; pin when a place first appears; keyword every 15-25 s, not more;
label at key facts; x when the line negates a thing. Each overlay starts on its trigger word (a plain word, no digits).

## The approved hook as shots (22 shots, first words -> picture)
1. "It is" · card 14,000 YEARS AGO · wide establishing view of the snowy doodle mountains of northern Italy at dawn,
   pine forests, a river, the small rock shelter far away · clouds drift, the river glitters, smoke rises.
2. "You are huddled" · hero · pin NORTHERN ITALY · huddled under the overhang hugging his knees, hand to his cheek.
3. "and your tooth" · hero, inside by the fire · swollen red cheek, eyes squeezed shut, red pulse lines, a sweat drop.
4. "not aching" · keyword "Screaming!" topleft · outside, screaming at the sky, tears flying; birds burst from a pine.
5. "There is no dentist" · x on "dentist" · an empty modern dental clinic (teal chair, lamp, cabinets, smiling-tooth
   picture).
6. "no painkillers" · x · a bathroom medicine cabinet, an orange pill bottle with three pills spilled.
7. "no ice cream" · hero at sunset crying, a thought bubble with an ice cream cone; only ONE shelter in the picture.
8. "just a black hole" · inside a giant cartoon mouth, one molar with a black cavity and red pulse lines.
9. "throbs with every" · hero on the fur bedding at night clutching his jaw, a beating red heart above him.
10. "So what do you do" · hero shrugs, palms up, a big question mark.
11. "Someone picks up" · friend holds up a flint shard with a glint, sly grin.
12. "and starts digging" · hero + friend: friend pokes the flint into the hero's wide-open mouth, sweat flying.
13. "That sounds insane" · narrator · keyword "Insane" · a modern living room, hands on his head in shock.
14. "It is also real" · arch in a lab holds up a molar with tweezers, a sparkle.
15. "Archaeologists found" · arch kneels on a string grid in a rock shelter brushing dirt off a tooth.
16. "scraped out by" · label “14,000 YEARS AGO” topright · a magnifying glass over the molar's scratched cavity.
17. "It is the oldest" · label “OLDEST DENTAL WORK EVER” · a museum hall, the molar on a pedestal, a gold ribbon.
18. "And it was only" · hero small, walking a long winding path across a valley.
19. "because for thousands" · a road through cave -> thatched huts -> pyramids -> a columned temple.
20. "humans kept inventing" · extras: three ancient people with a bow drill, beeswax and bronze pliers in a market.
21. "Some of them were genius" · keyword "Genius" topleft · hero thumbs up, a glowing lightbulb (keep the word off it).
22. "and some of them were absolutely" · keyword "Terrifying" · hero pressed against the wall in terror as the friend
    approaches with a bow drill.
