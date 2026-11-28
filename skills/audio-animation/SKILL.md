---
name: audio-animation
description: Make a beat-synced marble music reel ("Top 3 Phonks Ever!", "Marble plays the top 3 Montagem songs") - a glass marble bounces down a wall of pads, landing on every drum hit while each pad flashes in its song's colour, the songs ranked from 3 to 1, with a subscribe animation on the beat and ready upload text. 9:16, about 25 s for 3 songs, free-to-use (NCS) music by default.
---

# Audio animation: beat-synced marble reels

A glass marble bounces from pad to pad down a dark slate wall; every bounce lands on a strong drum hit and the pad
flashes on that exact frame. Three songs (or more), lowest rank first, #1 last, chrome rails carrying the ball from
one song's section to the next. Learned from Shark 3d style reels; an approved "Top 3 Montagens" version is the
locked look.

Docs (read with studio_skill, doc): `world.md` (the measured look, the bounce physics, the hit effect, the text and
the subscribe animation), `upload-text.md` (titles, descriptions, tags and the music credit blocks).

## Input and talking to the user
Any of: a theme or title ("Top 3 Phonk Beats!"), a beat count (default 3), a reference reel link, or song names.
Ask at most one question, only when the theme is truly unknown. Say up front: about 15-20 minutes.

## Music: never claimable (the most important rule)
Content ID claimed the reels made with real songs, and generated beats were rejected ("bad musics"). So:
- **Default: free-to-use NCS (NoCopyrightSounds) phonk and Brazilian funk releases.** NCS policy (ncs.io/UsagePolicy):
  free on YouTube and Twitch for independent creators, monetisation allowed, **on condition that the NCS credit
  block is in the description**. Find releases on NCS's own site or its official YouTube channel (`youtube_search`
  "NCS phonk", `get_channel_uploads`), take the file from the official upload (`download_video`) or a file the user
  gives, and copy the credit block from the official upload's description (`get_youtube_video_data`). Prefer the
  strongest-sounding / most-viewed tracks the user hasn't used yet; keep a list of used tracks in `notes.md`.
- **Never generated beats** (only on an explicit request).
- **Never trust a "no copyright" label on a random upload**: most are famous songs re-uploaded (NO BATIDÃO, Aura) and
  will be claimed. A new free source is OK only when its own licence page allows monetised YouTube use without a paid
  plan (Infraction / Inaudio only clears claims for paid subscribers, so don't use it).
- **Real (non-free) songs only when the user explicitly asks in that request**: warn in one line that they will be
  claimed.
- A reference reel: copy its format and title style, not its songs.

## Locked look (keep it)
| Rule | Why |
|---|---|
| No claimable music: NCS tracks + their credit block in every description; no generated beats | Claims on the real-song reels; generated beats sounded bad. |
| Sync is the product: a bounce on every strong drum hit, the pad flashes on that exact frame | "Perfect sync" is what the user checks. |
| Only the pads on the ball's path and the rails. **No decoration objects** | "Too many objects, focus on the object the ball is going to touch or touching." |
| Hit pads **never disappear**: they stay on the wall with a soft lit glow | Sinking or vanishing pads "look like AI". |
| Each hit: pad pop + bright flash + shockwave ring + small camera kick | Makes every beat land harder. |
| Camera below the target looking up (pins hang under pads), close framing, ball centred | Matches the reference; the closer view keeps focus on the ball. |
| Glass marble with a cyan / pink swirl, slate-blue wall, gold bars plus lavender discs on pins, chrome twin rails between songs | Matches the reference reel. |
| Text: white Poppins 700 title at the top; line 2 "3° Song" pops on each drop; the last 2.6 s say "W or L ranking?" | The reference format; the last line is comment bait. |
| One glow colour per song (pink, violet, blue, then green, orange) | Each ranking section reads at a glance. |
| **Subscribe animation in every reel**: a red SUBSCRIBE pill and a bell pop up low on screen (75 %) with the outro; the cursor clicks the button **on a drum hit** (it turns grey "✓ SUBSCRIBED") and the bell on the next hit (it turns red and rings); a soft click at each click | Asked for on every reel; on the beat so it feels part of the sync. FOLLOW / FOLLOWING for a Facebook-only post; off only if asked. |
| 1080×1920, 60 fps, about 25 s for 3 songs | Fast bounces strobe at 30 fps. |

## The flow
1. `studio_new` with `skill: "algrow:audio-animation"`, vertical 9:16 (60 fps if the project allows it; if not, say the
   bounces will look less smooth). Songs in **playback order: lowest rank first, #1 last**; each with its on-screen
   label (the song title, no artist) and its drop time.
2. **Bring in the tracks** (`studio_add_media`) and find each drop: `studio_analyze_media` on each track (loudness and
   silences) shows where the energy jumps; confirm by listening around it. A section is ~1.2 s before the drop (1.6 s
   for the first song) + 6.1 s after it (7.9 s for the last).
3. **Find the drum hits** after each drop (world.md, Hits). This is the sync: get it right before any drawing.
   Every gap between hits must be ≤ 0.85 s (a longer gap launches the ball off screen): if a window has a break,
   pick another drop or shorten that section.
4. **The soundtrack**: cut each song's section, level them to match on their drops, a 0.05 s fade-in on the first
   (0.12 s on the others), a fade-out from 0.05 s after a section's last hit into the next song's start (+0.25 s
   overlap); the last one fades over its final 0.5 s. Leave headroom (peak about -1 dBFS).
5. **Plan the path** (world.md, Bounces): pad positions, flight arcs and rails computed from the hit times, so every
   contact is on its hit. Check it as a picture first (draw the path and pads in a quick scene, `studio_look`): pads
   zigzag downward, no clutter, nothing through a pad.
6. **Write the world scene** (world.md) driven by that plan, with the text and subscribe layers; place it with
   `studio_edit` over the whole soundtrack.
7. **Check sync on the render only** (the live preview can drop frames): `studio_render`, then `studio_look` with
   `source: "export"` at a few hit times and the frames around them: the pad lights up on the touch frame. Look at
   the subscribe click and bell frames: the pill turns grey, the bell red, neither overlaps. Check every section's
   label and colour, the ball near the centre, nothing clipping, the outro showing.
8. **Upload text** per `upload-text.md`; keep it in `notes.md` and show it in the reply.
9. **Final message**: the file, the songs and their ranks, the sync result, and the upload text **with the NCS credit
   blocks**. Remind the user the credits must stay in the description: that's the licence condition. If YouTube still
   shows a claim on an NCS track, it's a mistake: dispute it with the NCS licence (ncs.io/UsagePolicy); that dispute
   is legitimate. Only for non-free real songs: the claim caveat.

## Tweaks the user may ask for
| Ask | What to change (world.md has the numbers) |
|---|---|
| Bigger or smaller marble or pads | the marble radius and pad sizes, kept matched, then re-plan the path |
| Calmer or harder hit effect | the flash, glow, pop, ring size and camera kick |
| Closer or wider camera | the camera offset and field of view |
| Fewer or more bounces | the minimum gap between hits (0.165 s); higher keeps only the stronger hits |
| Longer sections | the time after each drop (check the gaps stay ≤ 0.85 s) |
| More songs | more sections; colours cycle |
After any change to the look, render and check again.

## Not in the app yet
- **Drum-hit (onset) detection**: `studio_analyze_media` gives loudness and silences, not hits. Until it does: use
  the track's tempo (from its page or a BPM measure) and its drop as beat 1, put bounces on the beats (half-beats on
  fast phonk), then check each one by ear and on rendered frames; drop any hit that doesn't land.
- A physics path planner: compute the arcs yourself from the formulas in world.md (or in the scene's own script,
  deterministically from the hit list).
- A free-music bank: keep the NCS tracks the user approves, with their credit blocks, in `notes.md` for reuse.
- 3D in scenes: write the world with three.js loaded from a CDN in the scene if it renders; if the render comes out
  blank, draw it 2.5D (SVG / canvas with gradients) and say so.
- A synthesised click sound: use a soft CC0 mouse-click effect.
