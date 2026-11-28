# The marble world, measured from the approved reel

Units below are scene units (the wall is the plane z = 0; the marble's centre runs 0.55 in front of it). Times in
seconds. Everything is a pure function of time from the hit list: no live physics, no random at render time (use a
fixed seed when the planner picks positions).

## Hits (what the bounces land on)
- The drop: near the given time (± 1.2 s), the moment the low band (< 160 Hz) jumps the most over half a second,
  snapped to the strongest transient within 0.4 s (the real downbeat).
- Hits after the drop: the strongest local peaks (within ± 45 ms) of low-band flux + onset strength, picked
  strongest-first with a **0.165 s minimum gap**. Picking the strongest peak matters: on funk "tamborzão" rhythms a
  plain peak picker grabs weaker hits ~60 ms off the beat.
- A bounce needs a real attack: a full-band transient, or a very strong kick (sustained 808s wobble the low band every
  ~25 ms and must not count).
- Skip any hit with a rival event (≥ 50 % as strong) 20-100 ms away (click + kick, clap + 808, flams): only clear hits
  get bounces.
- **No gap over 0.85 s** between hits in a section.

## Sections and timing
Before the first song's drop 1.6 s, before the others 1.2 s; after each drop 6.1 s (7.9 s for the last song); 0.30 s
between a section's last hit and the rail; the video ends 0.65 s after the last hit. Song order: lowest rank first.

## Bounces (the path)
- Gravity -24 units/s²; marble radius 0.24. Pads: gold **bars** (half-length 0.36, half-thickness 0.11) or lavender
  **discs** (radius 0.25, half-thickness 0.06), half and half at random.
- Between two hits dt apart: the next contact point is within ± 1.5 of a slowly wandering centre line (it drifts
  ± 0.25 per bounce, never more than 0.9 from where the section started) and **lower** by dt × (1.4 to 2.6). The
  launch velocity solves the ballistic arc: vx = Δx / dt, vy = (Δy - ½ g dt²) / dt. Reject: horizontal travel under
  0.3, |vx| over 7.5, a direction change under 32°, or a pad facing down.
- Each pad sits at the contact point, its face perpendicular to (v_out - v_in) (a mirror bounce), on a chrome pin
  that hangs under it to the wall.
- Clearance: the flight must not pass through any pad (except its own at the ends), a new pad must keep 0.75 from
  every other pad, and must not sit in an arc already flown. If no clean bounce exists, undo the previous bounce and
  re-plan it (backtracking), then try another seed.
- The last hit of a section launches onto **twin chrome rails** that carry the ball to the next section's first hit.
- Smooth the camera's follow path (a Gaussian on the ball path) so it never jerks.

## Look
- Background `#3e4c66`; the wall `#475878` (matte, roughness 0.92). A vignette: radial at 70 % 20 % from 4 % white to
  50 % `rgba(8,12,22)` at the edges (light from the top right).
- Marble: clear glass (`#dff8ff`, roughness 0.02, transmission) with a swirl ribbon going cyan `#22f0ff` -> white ->
  pink `#ff3fd2` and a second one the other way round.
- Bars: gold `#a39466`, metalness 0.7, roughness 0.34. Discs: lavender `#9a90b4`, metalness 0.55, roughness 0.32.
  Pins `#d4d8e0` chrome (metalness 1, roughness 0.22). Rails `#e3e6ec` chrome (roughness 0.16).
- Song colours in order: `#ff2d95` pink, `#7a4dff` violet, `#2f7dff` blue, `#21d48a` green, `#ff8a2b` orange, `#ffd12b`
  yellow.
- Camera: at (ball x + 1.1, ball y - 4.9, 15.4), looking at the ball, field of view 37°: below the target looking up,
  close.

## The hit (dt = time since the contact, on the contact frame dt = 0)
- The pad's emissive glow in the song colour: 0.6 + 2.4 × e^(-dt/0.11) (it settles at 0.6: lit pads stay lit).
- A glow sprite behind it: 0.22 + 1.1 × e^(-dt/0.1).
- Pop: the pad head scales 1 + 0.32 × e^(-dt/0.07).
- A shockwave ring in the song colour (35 % toward white): for 0.32 s, scale 0.45 + 1.6 × (1 - (1 - p)³), opacity
  0.9 × (1 - p), p = dt / 0.32.
- Camera kick: k = e^(-dt/0.08), field of view 37 / (1 + 0.028 k).

## Text (Poppins, white, soft shadow)
- Title at 20.5 % of the height, centred, Poppins 700, size min(70, 1800 / characters) px, letter spacing -0.5.
- Line 2, 92 px under it, Poppins 600, size min(58, 1650 / characters): "{rank}° {label}" ("3° Faster"), appearing on
  each section's first hit with a spring from 0.55 to 1 (damping 11, stiffness 220, mass 0.6) and fading in 3 frames;
  it fades out 0.3 s after the section's last hit.
- The outro line "W or L ranking?" replaces it 2.6 s before the last hit, to the end.
- Everything fades out over the last 0.35 s.

## Subscribe animation
- Starts 0.2 s before the outro. The cursor clicks the button on the first drum hit 0.75-1.3 s after that start
  (fallback +0.95 s), and the bell on the next hit 0.45-0.95 s after the click (fallback +0.6 s).
- The pill: low on screen (top at 75.5 % of the height), a fixed width of 470 px (so SUBSCRIBE -> SUBSCRIBED never
  grows into the bell), red `#ff0033` with white Poppins 46 px text; on the click it turns `#e9e9ee` with `#30303a`
  text and a check mark: "✓ SUBSCRIBED". Press dip: scale 1 - 0.09 × e^(-dt/0.07).
- The bell: a white round button beside it; its icon `#30303a`, red `#ff0033` from the bell click, with a ring; press
  dip 1 - 0.12 × e^(-dt/0.07).
- The cursor: a white arrow with a thin black outline, in from the bottom right (visible from start + 0.15 s), to the
  button just before the click, to the bell, then out (gone 0.75 s after the bell); a small ripple at each click.
- A soft click sound at each click, quieter than the music peaks.
