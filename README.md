# Algrow Skills

Skills for the Algrow desktop app's agent: making videos in Video Studio (the HyperFrames editor) and researching
YouTube with Algrow's tools. Each skill is a folder in `skills/` with a `SKILL.md` (when to use it and the steps)
and, for the bigger ones, supporting guides the agent reads with `studio_skill`.

Skill IDs use the pack name `algrow`, e.g. `algrow:video-production-engine`.

> Status: ported to the app's tools, **not yet tested end to end in the app**.
> `channel-style-video` is the exception: it is the full Claude Code / Antigravity kit for a Mac (its own tools,
> sound-effects library and music catalogue), set up with `skills/channel-style-video/install.sh`. The app keeps
> its own built-in channel-style guide.
> Each skill ends with a "Not in the app yet" list: steps that wait on a missing app capability, and the fallback
> used until then.

## Make a video
| Skill | What it makes |
|---|---|
| `video-style-replicator` | Reverse-engineers a channel (pace, worlds, effects, camera, sound) into a reusable style pack, then makes a video on another subject in that style. Handles faceless documentaries and any channel whose pictures are made in code (drawn, inked 3D, block people, "how it works" 3D, or a look nobody has built yet): it studies the channel, picks the technique, and builds the look from neutral tools, with no preset styles. Asks a few questions the first time (downloads, voice, music), can start from a script alone, and hands out a film only when its checks pass. Runs in Claude Code; start with its `SKILL.md` and `REQUIREMENTS.md` |
| `channel-style-video` | A new video in any YouTube channel's editing style (study, build, match check, second opinion), as a finished MP4 |
| `video-production-engine` | The general flow for any faceless / documentary video: story, pictures, build, fix loop, render |
| `visual-editing` | What the viewer sees and when, from the meaning of each sentence |
| `visual-sourcing` | Finding the specific picture a line needs; no generic B-roll for named things |
| `visual-concept` | Planning a designed or animated shot before building it |
| `render-review` | Checking every shot before the render and the file after it |
| `script-writing` | Retention-focused scripts: hook, segments, payoffs, CTAs |
| `car-documentary` | Faceless automotive documentaries |
| `arsenal-comparison` | Military hardware comparisons |
| `celebrity-doc` | Story-first celebrity documentaries |
| `history-animation` | Animated 2D history explainers (stage guides inside) |
| `stickman-history` | Stick-figure history explainers |
| `vhs-story-recap` | "The entire story of X in N minutes" recaps in a VHS look |
| `commentary-video` | A debate / interview commentary video, script to edit |
| `commentary-script` | The script for a commentary video |
| `commentary-reaction` | Editing a commentary video from a script with clip ranges |
| `bodycam-compilation` | Police bodycam compilations from public footage |
| `road-rage-compilation` | Road-rage karma compilations |
| `streamer-moments` | Narrated streamer compilations |
| `live-blooper-compilation` | Live TV blooper compilations |
| `iq-puzzle-reel` | 9:16 puzzle reels |
| `audio-animation` | Beat-synced marble music reels |
| `fx-presets` | Flash, film burn and halftone transitions and looks, with their sound rules |
| `gta-video` | A GTA 6 news video from the user's voice-over, start to end; its four parts are inside its folder: `gta-pacing` (cuts and graphics on the voice), `gta-footage` (GTA VI clips from the Algrow GTA connector, other games' official videos), `gta-motion` (the animations) and `gta-map` (map chapters). Setup: `skills/gta-video/SETUP.md` |
| `lowpoly-puppet-video` | A narrated story video with 2D cut-out puppets in low-poly 3D sets, all drawn by code (Rover style). Setup: `skills/lowpoly-puppet-video/REQUIREMENTS.md` |

## Packaging and channel help
| Skill | What it does |
|---|---|
| `compilation-thumbnail` | Bodycam-look thumbnails for compilations |
| `yt-script`, `yt-package`, `yt-seo`, `yt-chapters` | Script, title + thumbnail text, description and tags, chapters |
| `yt-audit`, `yt-retention`, `yt-viral`, `yt-plan` | Channel audit, retention reading, what's working in a niche, upload plan |
| `yt-edit`, `yt-shorts`, `yt-comment` | Tighten a talking-head recording, find Shorts, reply to comments |
| `promptcraft` | Turn a vague ask into a precise brief, or a saved skill |

## Ideation: SCAMPER
Find a proven YouTube format and bend it along one dimension into a new channel or series. Start at `scamper`
(the workshop, with its shared guides), which hands off to the steps: `scamper-miner`, `scamper-atlas`,
`scamper-analyze`, `scamper-fuse`, `scamper-generate`, `scamper-runway`, `scamper-validate`, `scamper-council`,
`scamper-package`, `scamper-wrapper`, `scamper-export`, `scamper-feedback`, and the extras `scamper-read`,
`scamper-check`, `scamper-brief`, `scamper-channel-name`, `scamper-clickbait`, `scamper-hype`, `scamper-parasite`,
`scamper-translate`, `scamper-thumbnails`, `scamper-script` (+ `-extract`, `-formula`, `-write`) and
`scamper-algrow-ideation`.

## Rights
Skills copy a channel's style, never its content. Formats built from other people's clips (compilations,
commentary, celebrity docs) keep their source rules: short clips, credits on screen and in the description,
public-record or officially released footage, and a note of anything at risk of a claim.
