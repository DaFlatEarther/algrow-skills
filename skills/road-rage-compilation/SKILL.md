---
name: road-rage-compilation
description: Make a road-rage karma compilation ("When Road Ragers Get Humbled By Cops", Idiot Drivers style) from police releases and dashcam owners' own uploads. Give a title and a length (and optionally a reference video); the agent finds genuine rager-plus-police incidents, cuts them with burned-in text cropped off, writes a sarcastic fact-checked script, and edits it with word-by-word captions, pointers, stamps, replays, music beds and sound effects.
---

# Road Rage Compilation

Road ragers meet the police. Modelled on Idiot Drivers (`WnDwZb9OIrg`, `_Cv4hsP8Hks`); the approved build is a
10-minute "When Road Ragers Get Humbled By Cops" with 14 incidents, after three client review rounds.

Docs (read with studio_skill, doc): `sourcing.md` (what qualifies, the scout brief, banned sources, removing burned-in
text), `graphics.md` (every graphic and sound event: hook words, pointers, stamps, badges, replays, music moods).

## Rights (read first)
This format is built from other people's footage, so it is an exception to "never recut other people's videos",
under these rules:
- Only **police or sheriff releases** (agency channels: dashcam, bodycam, aerial, traffic cameras) and **dashcam
  owners' own uploads**. Check each description for "no compilations" or licensing lines before using it.
- **Never** TV news or agency footage (AP, Reuters, local stations), re-upload or compilation channels, or licensed
  clips (ViralHog, Newsflare, Storyful, Jukin, "for licensing contact ...").
- **Credit** every clip on screen (platform icon + handle) and in the description; the description carries the
  disclaimer (`sourcing.md`).
- Transformed with original commentary, voice-over and editing; short cuts of each upload, never the whole thing.
- Footage comes from files the user provides or Algrow `download_video` (deferred: ToolSearch).

## Talking to the user
- Input: a **title**, an optional reference link and a **length in minutes**. Length missing: ask that one question
  and nothing else. Default title: "When Road Ragers Get Humbled By Cops"; keep any variant the user gives.
- Say the time up front: sourcing ~45 min with two scouts, plus the build. A 10-minute video is a long session.
- Plain, short, friendly; one line per stage.

## Locked look (approved; don't change without asking)
| Rule | Why |
|---|---|
| **Hook (~4 s)**: the voice reads the title over 4 one-second flash cuts. One word on screen at a time, on the frame it is spoken (Komika Axis; red #e30000 / gold #edc50c / white), dark red-brown outline, a 3-layer glow in each word's own colour, a slight brightness flicker. "pop" for punch words, "type" for the rest. A stack = a small white word over a big colour word. | "Same to same" as the reference intro; white and gold glow too. |
| **Then** 1 s of colour bars + tone + static, then the voiced disclaimer card (line 1, read 1.15x faster). | Reference structure. |
| **Body text** also one word as it's said, at 0.85 size, centred y 745-830. Never a box, pill or panel behind text; no glitch transitions. | User rules. |
| **Incident entry**: blur + dip to black, the clip settles with a small zoom-out, then a typed location tag. | Channel style. |
| **Pointers**: a different style and its own words each time (spinning triangle, curved arrow, soft spotlight, hand-drawn arrow, straight arrow). Moving targets followed. | Client: "not the same one every time". |
| **Payoffs**: grunge stamps (CHARGED / ARRESTED / GUILTY / BANNED / TICKETED + the real charge) with a frame shake. **Badges**: BODYCAM AUDIO / 911 CALL (waveform), PURSUIT. **Lights** glow only when the real police lights come on. | No fake sirens (a viewer complaint on the reference). |
| **Replays**: a 2-2.5x slow cut with a flash, a whoosh and a red REPLAY word. | Narration lands on the key action without talking over it. |
| **Credit** bottom-left (platform icon + handle, no box). **"NO ONE WAS HURT"** bottom-right only where footage and description support it. | Never on guns, smashes or assaults. |
| **Voice**: `studio_voices`, search "Carter" (sarcastic, fast male, ~186 wpm); if absent, the closest. | A calm voice was too calm. |
| **Music**: Kevin MacLeod CC BY only, beds rotating by mood (comedic / tense / bodycam / silent), never repeating a section; ducked to 35 % under the voice and to half under real bodycam speech. | Client: "music not as good" with NCS. |
| **SFX**: frame-exact on every visual action; each file **at most twice** in the video and **never twice in a row**; under the voice. | Client: "repeated audio effects". |
| **Text stays inside the frame**, also under zooms. Burned-in source text (police captions, OSD, Axon stamps, @handles) is cropped out. | User rule. |

## The flow
Make the project: `studio_new` with `skill: "algrow:road-rage-compilation"`, landscape 16:9, a clear name.
1. **Find the incidents** (`sourcing.md`): about one per 40-45 s of runtime (10 min ~ 14). Two scout sub-agents in
   parallel with the brief. Verified facts per incident into the plan (`studio_plan`), citing the description each came
   from. Check the channel rules (`studio_channel`) for sources used in earlier videos: don't reuse them unless asked.
2. **Download, watch, cut**: `download_video` (save into `sources/`, `studio_add_media`), `studio_inspect_media` every
   ~2 s to find the moments, `studio_analyze_media` for the source's own cuts. Plan the cuts: hook clips h1-h4 plus the
   body cuts, a crop per camera angle, replays at 0.4-0.5x speed. Check every cut's top band (0-14 % of the height) and
   bottom band (74-98.5 %) for leftover text, and for jump cuts inside it.
3. **Script**: one line per block, blank lines between.
   - Line 0 = the title read: "These are the times road ragers got humbled by cops."
   - Line 1 = "Disclaimer. Do not attempt or replicate any dangerous actions shown. Viewer discretion advised." (1.15x)
   - Per incident ~4-8 short lines: a setup with the place; quips that ride the clip, often an open loop ("What he
     didn't know? The cops were already on the way."); context facts mid-clip and at the end of long clips; the payoff
     with the real charge or sentence.
   - Last line, the comment CTA: "Which one of these got humbled the hardest? Let me know in the comments."
   - Facts only from the plan's sourced facts. Narration lands between the peaks, never on the smash or the yell.
4. **Voice**: `studio_voice` (requests at least 200 characters; about 20 lines per request). Two takes of weak lines;
   keep the better.
5. **Assemble** with `studio_edit`: hook, bars, disclaimer, then per incident the entry, clips, word captions, pointers,
   stamps, replays, sounds and beds (`graphics.md`). Adjust cut lengths until the runtime matches.
6. **Check**: `studio_review` and `studio_look` at every pointer, stamp, caption, location tag and hook word: targets hit,
   text inside the frame, no leftover burned-in text, no boxes. Count every sound file: at most twice, never back to
   back. Voice never overlapping voice or running past the end. Render, `studio_review` inspect, fix.
7. **Deliver**: `studio_show` the project and the description (`sourcing.md`). Add the new sources to the channel rules'
   used-sources line. Hand over the final file when asked; loudness about -17 LUFS, true peak below -1.

## Traps (all hit for real)
- Uploads contain their own jump cuts, so people "teleport". Start hook clips after a jump; split body clips at one and
  cover the split with a 5-frame white flash.
- Release text cards, OSD, Axon stamps and badges differ per camera angle: crop each angle and check both bands.
  Leftovers found: an aerial compass "E" and an in-car Axon stamp.
- Shifting a whole incident in time (more lead-in) moves its entry, location tag, voice lines and word captions too:
  move them together.
- Tense music tracks run 5-8 dB hotter than calm ones: match beds by measured loudness, not by eye.
- A transcript writes "$96,000" as digits, so a numeral line looks like a missing word; listen before re-voicing.
- Agency road-rage uploads are thin: plan the length on what the scouts actually find. Honest padding = slow replays and
  longer bodycam shots with real audio. Never calm footage.

## Not in the app yet
- Object tracking (CSRT): follow moving targets with hand keys every ~0.5-1 s in the scene's vars (the original tool
  also lost walkers and jumped to similar objects, so hand keys were often better anyway).
- A sound-effects and music library: ask the user for files (Kevin MacLeod beds from incompetech.com, CC BY 4.0; SFX
  they have the rights to). Without them, no beds or SFX, and say so.
- Colour bars with tone and static, and a live waveform from the clip's audio: draw them in a scene (bars and a
  static noise pattern; a waveform animated from `studio_analyze_media` loudness), tone only from a user-supplied file.
- Freeze frames from an exact frame (subject visible under 1 s): use a slowed part of the clip (rate 0.1-0.25) with the
  punch-in and label instead.
- Inpainting burned-in text: crop it, or hold a clean frame. (Inpainting a see-through caption box left smudge bands.)
