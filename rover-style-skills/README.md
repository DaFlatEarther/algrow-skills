# Rover-style skills

Narrated story videos with flat 2D cut-out puppets in low-poly 3D sets: one parametric SVG character rig acting on
twos, Three.js sets with moody practical light, a slow frontal stage camera, lowercase name labels with a hooked
arrow. Everything is drawn by code (no generated images) and rendered with HyperFrames.

| Skill | What it makes |
|---|---|
| [`lowpoly-puppet-video`](lowpoly-puppet-video/SKILL.md) | A full story / history / biography video in this style: narration, shot list, characters, sets, checks, stills, render |

## Use it

1. Install what it needs once: [`lowpoly-puppet-video/REQUIREMENTS.md`](lowpoly-puppet-video/REQUIREMENTS.md)
   (Node.js 18+, ffmpeg, a network connection for the first `npm i`; macOS, Windows and Linux steps).
2. Give the `lowpoly-puppet-video` folder to your agent (Claude Code: copy it into `~/.claude/skills/`; any other
   agent: point it at `SKILL.md`).
3. Ask for a video: "make a 2-minute puppet video about a king who loses a battle", with your narration or a script.
   The agent starts a project with `node lowpoly-puppet-video/scripts/lpv.mjs new <name>`.

The skill holds no keys, accounts or paid services. `evals/` has three test prompts with what a good result must show.
