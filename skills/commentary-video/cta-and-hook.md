# The subscribe card and the hook sound

## Subscribe card (7 s, 1920×1080)
Two items under the subscribe sentence:
- **Background** on `picture`: a moment of the people in the source, outside the intro clips, with no logo or burned-in
  text. Use the source video itself (its crop from the source settings), full frame, `volume: 0`, at a frame of the
  people, with `style.filter: "blur(16px) brightness(0.42)"` (a blurred frame darkened by about 58 %). For a vertical
  phone source, a centred 16:9 band of it (`fit: "cover"`). If the frame moves too much, use a still of that moment
  in a scene instead.
- **The card** on `fx`: `scenes/subscribe.html`, written like the built-in scenes (see commentary-reaction `edit.md`,
  "Transitions"), transparent background, GSAP timeline, deterministic:
  - Button: a pill (radius = half its height), **760 × 190 px**, red **#E60000**, text "SUBSCRIBE" in Arial Black
    (or another very heavy sans) **92 px** white, centred; button centre at **x 960, y 470**. A soft shadow under it:
    the same pill in black at 47 % opacity, offset (6, 14), blurred 14 px.
  - 0.35 s: it pops in over 0.45 s, scale 0.55 → 1 with an ease-back overshoot (GSAP `back.out(1.7)`), opacity 0 → 1.
  - From 0.8 s until the click: a slow pulse, scale × (1 ± 0.018), period 1.1 s.
  - Cursor: a white arrow with a black outline, about 60 × 90 px. 1.3 → 2.5 s it glides from (1500, 900) to (1080, 510)
    (ease-out cubic); holds until 3.2 s; then leaves to (1580, 930) by 4.2 s (ease-in).
  - Click at **2.7 s**: the button squashes 7 % for ±0.14 s around it, then turns **dark grey #3A3A3A**, reads
    "SUBSCRIBED", and widens to **900 px** to make room for a white bell to the right of the text (about 120 px,
    34 px after the text; the text shifts 70 px left). The bell rings: rotation 16° × sin(2π·2.6·t) × e^(−1.5·t)
    from the click, pivoting at its top knob.
  - Stays until 7 s (the next shot cuts it).
- No zoom on the card. Captions keep running over it.

## Hook sound (only when the request says "hook")
The cold open = the intro clips before the first narration block. Their own sound stays on top; this adds a bed and
four effects, all from files the user has the rights to (a dark, restrained "investigation pulse" track; a cinematic
boom; a reverse riser; a bass impact; a short suspense sting).

- **Bed** on `music`: the track levelled to about −14 LUFS, then: fade in over 0.25 s to **×0.32** under the first
  clip; down to **×0.20** from 0.2 s after the first clip ends; under the key answer (the reveal: take its second from
  the clip's transcript, clip timeline start + the word's offset) dip to **×0.11** from 0.2 s before it to 0.65 s
  after, back to ×0.32 by 1.05 s after; fade to 0 over the last 1.3 s before the first narration (into the film
  burn). Never a fully silent hole (a silent gap read as "speech only"). That puts the bed about 8–10 dB under the
  speech. Build the curve from split clips with volumes and fades (or let `studio_music` do the ducking if it ducks
  under these clips).
- **Effects** on `sfx`, each placed by its HIT, not the file start:
  - boom: hit on 0.0 s (the picture opens), volume 0.42;
  - reverse riser: its peak (about 2.35 s into the file) on the reveal, volume 0.45;
  - bass hit: its onset (about 20 ms in) on the reveal, volume 0.34;
  - suspense sting: its hit (about 330 ms in) on every clip-to-clip cut inside the cold open, volume 0.32.
  Measure each file's real onset/peak with `studio_analyze_media` before placing it.
- **Peaks**: wherever speech + bed + effects would pass −1.2 dBFS, lower the bed there. After the render, the
  measured peak must be at or below −1 dBFS and the bed audible through close to 100 % of the first 10 s.
- If a clip edge or the intro clips change, redo the hook sound after the change.
