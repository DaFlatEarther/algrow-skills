<!-- Open this on the long way of a pack, or without a kit: copy it to style/STYLE.md and fill every section. Numbers, not adjectives: "median shot 2.1 s
(p10 0.9, p90 3.8), 28.6 cuts/min, 41 in the first 20 s", not "fast-paced". Delete this comment. -->
# STYLE: <the style's own name, not the channel's>

References analysed: <ids, lengths>. Merged: <yes / no>.
Every number below comes from analysis.json / merged.json. Every device was seen on frames.

## 1. Format
- Aspect ratio, resolution, fps:
- Typical length:
- Presenter on screen? (`shots_with_face`):

## 2. Pacing
- Cuts per minute: body <n>, hook (first 30 s) <n>, end <n>
- Shot length: median <s>, p10 <s>, p90 <s>; share under 1 s <%>
- Long holds: what they are (graphics? talking head?) and how long
- Where cuts land (sentence starts / stressed words / music beats):
- Pattern interrupt every <s> seconds: what it is
- Energy inside the shots (`energy`): median <n>, calm share <%>, longest calm <s>, peak at <% of the video>, hook energy (first 2 s vs median) <n>. Which sections are the action peaks:
- Frame cadence (`cadence`): <ones / twos / threes / still shares>, hold share <%>. Animate on the same cadence.
- Returns to an earlier setup (`returns.share`): <%>. How many camera setups the video lives on:

## 3. Shot mix (from the contact sheets, count them)
| type | share | notes (e.g. "archival photos of the subject, always Ken Burns in") |
|---|---|---|
| stock b-roll | | |
| archival / real subject | | |
| talking head | | |
| still photo + move | | |
| full-screen graphic / map / chart | | |
| text card | | |
| screen recording / website | | |
| meme / reaction insert | | |

## 4. Camera and footage treatment
- `## Camera` from `analyze.py camera summary --md` (paste it here): move mix, numbers and easing per type, handheld and shake (px, Hz), events (impact shake, punch-in, whip, focus pull) per minute with their numbers and triggers, and the rules
- Moves (`camera_moves`) and their speed (% zoom per second, from strips):
- Camera path over whole shots (`camera_path` in merged.json): push share <n> % at median <n> %/s (p10 <n>, p90 <n>), pull <n> %, pan <n> %, hold <n> %
- Punch-ins: size, trigger
- Framing of off-ratio media:
- Overlays (grain, leaks, textures):

## 4b. Character drawing (drawn or rendered characters only)
- Outline width (px at 1080p):
- Head / body height ratio:
- Eye size (share of head height), pupils, highlights:
- Measured with `analyze.py character`

## 5. Look
- Brightness <n>, saturation <n>, contrast <n>, warmth <n>
- Palette (hex) and where each colour is used:
- Grade per section (if any):
- render_edl grade block that matches: `{"sat": , "contrast": , "gamma": , "warm": , "vignette": }`

## 6. Typography
| use | font (closest Google Font) | weight | case | size (% frame height) | colour | outline / box / shadow |
|---|---|---|---|---|---|---|
| captions | | | | | | |
| titles | | | | | | |
| labels | | | | | | |

Captions: words per card <n>, active-word colour <hex>, position <% from top>, entry <pop / none>.
render_edl.py captions command that matches:

## 7. Devices
One `### D07` section per device (its id in `style.json`), with: rate, trigger, needs, not when; enter / hold / exit in
frames and easing; position and size; colours; sound; how it is rebuilt (tier).

## 8. Transitions
- Hard cuts <%>. Others with count and length in frames:
- Seams (`transitions.seams`): bare <%>, ground <%>, anchor <%>, blur <%>, motion <%>, reframes <%>. Which device the editor uses on which kind of cut:
- Black (`black_transitions`): type (dip / cut_fade_up / ...), ramp length in frames, and the moment it marks (section change, archive photo, time jump):

## 9. Sound
- Loudness <LUFS>, range <LU>, silence ratio <n>
- SFX on cuts <%>: which sounds
- Music: style, ducking, changes per section

## 10. Script shape (if the user's script follows the style)
- Hook formula:
- Section structure:
- Words per minute <n>, sentence length <n words>

## 11. Feasibility (told to the user before building)
| element | tier | will match / close substitute (which) / not possible with current tools |
|---|---|---|

## 12. What not to copy
The reference's footage, voice, music, logos, watermark, channel name, mascot or characters, and its script.
