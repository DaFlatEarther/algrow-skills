---
name: channel-style-video
description: A video maker for a non-technical user. The user gives a YouTube channel (a channel link, an @handle or any video link from it - or asks to "find a good channel about X") plus a topic, their own script or their own voice-over file, and gets a finished MP4 on their Desktop edited in that channel's style. It studies 4 of the channel's videos (2 most viewed + 2 newest) - pace, captions, graphics, transitions, colour, music, sound effects, hook and structure - then makes a NEW video of our own in that style (script + matched voice when needed, licensed footage and music), checks itself, gets a second opinion (ChatGPT via Codex, else a fresh Claude), compares itself with the channel's video second by second (match check: what is missing / different / wrong), fixes it and renders. Use it for ANY request to make, edit or copy-the-style-of a video, even short, vague or misspelled ones ("make video like this <link>", "same style as this channel", "video about X like <channel>", "edit my voiceover like this", "do it like <link>"), and for "continue", "status", "is it done", "what happened", "change the video", "compare it with the channel", "what's missing", "what did you do wrong" about one of these projects. Works in Antigravity (Claude Code panel or the Antigravity agent) and the Claude app.
---

# Channel-style video: a channel's editing style -> the user's own finished video

Built for a user who is not technical: they can't use the editor, read code, run commands or fix files, and they can't
steer the edit. One request in, a finished MP4 out. Small imperfections are acceptable; **big fumbles are not** (wrong
pictures, broken or cut-off text, watermarks, a look that doesn't read as the channel, bad audio, a video that stops).
Installed copies: `~/.claude/skills/channel-style-video` (Claude Code) and the workspace's `.agents/skills/` (Antigravity).

## Talking to the user (always)
- Plain, short, friendly. No code, no file paths (except where the MP4 is), no tool names, no jargon. Same language the user
  writes in.
- **Never** ask them to run a command, edit a file, open Remotion, approve technical options or choose between things they
  can't judge. Decide yourself with the sensible default and tell them in one line.
- **At most one question round at the start** (multiple choice, recommended option first). The only later stops: the
  channel can't be copied (step 5), or something only they can give (Algrow credits ran out, a missing key).
- After each big stage, one progress line with what's next and roughly how long ("Done studying the channel. Next:
  writing the script, ~10 min."). Tell them the total time up front.
- When something breaks: fix it yourself (retry, other source, fallback). Don't report errors they can't act on.

## Understanding what the user wants (they may write very little)
| The user writes | It means |
|---|---|
| a channel link, `@handle`, or any video link | the channel to copy (a video link -> that video's channel) |
| "find a good channel about X" / only a niche | find one (step 1b) |
| long text (~80+ words) or a .txt / .docx / .pdf file | **their script** - voice it word for word |
| an audio / video file (.mp3 .wav .m4a .mp4) | **their voice-over** - use it as is (a text file with it = its script) |
| a short phrase, a title, "about X", "the story of X" | **a topic** - we research + write the script |
| "5 min", "10 minutes", "short" (=3 min), "long" (=12 min) | the length; otherwise topic = 8 min, script / voice = their length |
| "darker", "no captions", "female voice", "faster" ... | wishes on top of the channel's style -> manifest `brief` |
| "continue", "go on", "is it done?", "status", "what happened" | resume (below) |
| "change X" / "fix X" about a delivered video | same project: change it, rebuild, check, render `<title> v2.mp4` (never overwrite) |
| "compare with the channel / reference", "what's missing", "what did you do wrong", "make it more like them" | match check on the delivered video (references/qa.md), list what was wrong, fix, render `<title> v2.mp4` |
If the channel or the content is missing, ask ONE question with choices (e.g. "What should the video be about? - a topic
you name (I write it) / your own script / your own voice recording"). Everything else: default + say so.

## Resume ("continue", "is it done?", a new chat)
Projects live in `~/Desktop/Channel Style Videos/<slug>/` (`_styles/` holds scanned channels, not projects). Take the
newest project folder (or the one the user names), `cd` into it, run `tools/sv status`, tell the user in one line where it is, and
continue from its NEXT line. Keep `manifest.json` up to date at every step (`stage`: SETUP -> SCANNED -> SCRIPTED ->
VOICED -> BUILT -> REVIEWED -> MATCHED -> RENDERED -> DELIVERED; `video`: the MP4 path) so this always works.

## Standing rules
- **One master video, never a mix**: of the 4 videos, ONE (normally the newest) is the style master; use only what it does
  (references/scan.md §3). Mixing looks from different videos is the user's #1 rejection reason.
- **Copy the STYLE, never the content**: our own script, voice, footage. Never reuse the channel's videos, voice, music,
  logo, name or branded intro; never clone a real person's voice.
- **The user's words are final**: their script is voiced word for word (obvious typos fixed and listed); their voice file is used
  as is.
- **Facts** (topic mode): every fact sourced (references/build.md §1); headlines on screen are the REAL ones, word for word.
- **Licensed sound only**: Kevin MacLeod via `tools/sv music` (credit in the description) + the bundled CC0 sounds.
- Use the user's own Algrow account (key in `~/.config/algrow/api.key`). Check credits before voicing (`tools/sv credits`).
- Deliver only after the quality loop. Never show the user a half-done video.

## Steps
All tools run from the project folder through ONE command: `cd "<project>"` once, then `tools/sv <command>` (list:
`tools/sv help`). Long commands (scans, renders) take minutes - wait for them to finish.
0. **Ready check**: `ls ~/.local/venvs/stylevid/bin/python ~/.config/algrow/api.key` must both exist. If not, tell the user:
   "Please run the installer again (double-click / Terminal: bash install.sh)" - the only command they ever run.
1. **Project**: `~/.claude/skills/channel-style-video/scripts/new_project.sh "<Title>" @handle` (a working title if they gave
   none; prints the folder) -> `cd` into it -> fill `manifest.json` (`brief`, `content_mode`, `target_min`, `channel`).
   If `research/style.json` + `research/STYLE_SPEC.md` exist and are < 60 days old, reuse them (skip 2-4).
   **1b. Find a channel** (the user gave only a niche): Algrow connector if you have it (`search_longform_channels(q=<niche>,
   faceless="yes")`), else `tools/sv yt search "<niche> documentary" 15` and pick channels with many views; tell the user the
   pick in one line ("I'll copy <name> - 1.2M subscribers, faceless, very consistent style") and go on.
2. **Pick + download 4 videos**: `tools/sv channel <link>` (checks the channel name - make sure it's the right one), then
   references/scan.md §1.
3. **Measure**: references/scan.md §2. Look at ONE hook sheet first - if the channel is hand-drawn / 3D animation or a
   presenter on camera, go straight to step 5.
4. **Look + write the spec**: references/scan.md §3-4 -> `research/STYLE_SPEC.md` + `research/style.json`.
5. **Can we copy it?** references/scan.md §5 (incl. the stock-video key check). Only here may you stop and wait for the user.
6. **Script**: references/build.md §1.  7. **Voice**: references/build.md §2.  8. **Pictures + music**: build.md §3-4.
9. **Plan + build**: references/build.md §5 + references/engine.md -> `edit/plan.json`, `tools/sv build`, `tools/sv check`.
10. **Quality loop**: references/qa.md (self-check, second opinion, fix; up to 3 rounds).
10b. **Match check** (never skip): references/qa.md "Match check" - draft render, `tools/sv match`, write what I did wrong
   in `qa/match_fixes.md`, fix it, check again (up to 2 rounds).
11. **Render**: `tools/sv render` -> `tools/sv qa post "<mp4>"`.
12. **Deliver**: MP4 on the Desktop + `<Title> - notes.txt` next to it (what was copied from the channel, what was
    approximated and why, anything still imperfect at the TOP, the description block: music + image credits + fact
    sources, 3 title ideas if they gave no title, footage that might get a copyright claim, the match-check summary: fixed /
    still different). Then a short message: where the
    MP4 is, how long it is, 2-3 things it copied from the channel.

## If you are the Antigravity agent (not Claude)
Same steps, same tools. "Open / read an image" = view the file. No sub-agents: when `tools/sv review` says
`REVIEWER=self`, do the review yourself exactly as it says. The Algrow connector may be missing - you don't need it:
`tools/sv channel`, `tools/sv voices`, `tools/sv credits`, `tools/sv tts` all work with the user's key file. Run one command at
a time and read its output before the next.

## Commands (`tools/sv <command>`, from the project folder)
| command | does |
|---|---|
| `channel <link>` | channel name + its newest and most-viewed long videos |
| `yt search / get / subs` | YouTube search, download (sections), subtitles |
| `scan` / `compare` | measure a reference video / compare the 4 |
| `credits` / `voices <words>` / `tts submit|poll` | Algrow credits / voice list / voice-over (`--rate --temp --model`) |
| `voice` | rank candidate voices against the channel's narrator |
| `words` | word timings + check the take against its text |
| `music search / get / profile` | Kevin MacLeod music by mood |
| `commons img / vid / get / stock / stockget` | Commons photos + video, Pexels / Pixabay stock (free keys) |
| `contact <file> <step> <prefix>` | contact sheet of a source |
| `maps <name> <lon> <lat> <span>` | dark weather map (`--sat` satellite base, `--outline` region paths) + label positions |
| `sfxcheck <ref> <t1,t2,..>` | do the channel's graphics make a sound? measure before adding sound effects |
| `match <ours.mp4>` | ours vs the master second by second: sheets, pace / motion / flash / sound numbers, checklist |
| `build` / `check` | build timeline + mix + lint / TypeScript check |
| `stills <dir> auto` | check frames without rendering |
| `qa pre` / `qa post <mp4>` | self-check before / after the render |
| `review <n>` | second opinion |
| `render [out.mp4]` | final render |
| `status` | where the project is + the next step |

## Traps
- **Check you have the right channel.** A bare @handle can belong to someone else (@companyman is not Company Man).
  `tools/sv channel` prints the channel name - if unsure, use one of its video links instead.
- `tools/sv channel` ranks "most viewed" among the newest ~300 uploads. With the Algrow connector,
  `get_channel_videos(sort="popular", limit=6)` gives the all-time top (its descriptions are long - keep limit small).
- Many big faceless channels are hand-animated (2 of the first 3 test channels): check one hook sheet before scanning all.
- Stock-video channels need the user's free Pexels key (scan.md §5); Wikimedia video is thin and rate-limited.
- Wikimedia Commons rate-limits bursts (HTTP 429): the tool retries and spaces downloads; if a file still won't come,
  use a fallback and try again at the end.
- incompetech downloads are slow (~100 KB/s): get the music track early.
- Ads / trailers carry their own cuts, corner legal text and letterbox bars: the build crops bars automatically and warns
  when a shot crosses a cut inside the source; for corner text set `crop` (the self-check finds it).
- Whisper writes numbers as digits and may split them; keep `vo/<take>.txt` next to every take (captions use its
  spelling, `tools/sv words` checks the take against it).
- A voice take may only be cut (`a` / `b`) in a pause; the build refuses cuts inside words.
- yt-dlp "confirm you're not a bot" / 403: `tools/sv yt get` retries with another client; then Algrow `download_video`
  (connector) and curl the link.
- The second-opinion reviewer sees FRAMES only, not the voice-over: it may claim a promise / subscribe line / ending is
  "missing" or that a preview is "too short". Check the script before acting; write the evidence in
  `qa/review_<n>_decisions.md`. Also check its advice against the MASTER video (it sometimes quotes another reference).
- NASA / agency uploads often burn in captions ("Primary Control Panels"), module names or telemetry for a few seconds:
  scan the in-point +-5 s (contact sheet at 1-2 s) and pick a clean stretch; the self-check only WARNs on mid-frame text.
- A channel with only ONE long video (new channels): that video is the master; scan it in full and skip compare.
- Weather / map channels: draw maps with `tools/sv maps` (Natural Earth, public domain) - never screenshot Google Maps.
  `fit` shots of padded clips need `"keep_bars": true` or the build trims the padding and labels drift.
- An era tag ("FEBRUARY 1947") over obviously modern pictures (LED lamps, modern cars) reads as fake archive: use
  period public-domain photos (US Army / LAC / USACE on Commons) or hide the tag for that shot. Never put a person's
  name label on a photo of someone else - label what the photo really shows.
- Sound effects are a style choice like any other: measure them (`tools/sv sfxcheck`) - adding clicks / whooshes to a
  channel whose graphics pop silently is a mismatch (Sleetly Canada, 2026-11-25).
- Static maps read as slides: the channel's maps animate (outline draws on, fills grow in) - use overlays `path` + `glow`
  on a `--sat` map. Question / key lines: `sync: true` so words appear as they are spoken; check for a flash into them.
- Before delivering, compare reference vs ours second by second (`qa/side_*.jpg` + motion): static seconds (maps,
  text cards on frozen backgrounds) are what make a copy feel "off" - give text cards a moving / pushed background.
- A soft-light tint cannot colour BLACK: for a channel with tinted blacks (VHS purple-black) sample its black pixels
  (ffmpeg crop -> 1 px) and use a `screen` tint of that colour (`look.tint` blend "screen", opacity 1).
- Labels never on the key detail of a picture (the X on a map / photo): put them in the black margin, circle the detail.
- Commons video downloads are often rate-limited (429): run the download in the background with retries, keep working.
- Disk: each project keeps cut media in `studio/public/m`; reference videos stay in `_styles/<handle>/ref`.
