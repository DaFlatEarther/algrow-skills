#!/bin/bash
# channel-style-video - one-step setup on a Mac. Safe to run again (it updates what's there).
#   bash install.sh
# Everything goes into your home folder (no admin password, no Homebrew):
#   - the skill  ~/.claude/skills/channel-style-video  (with its sound-effects library and music catalogue)
#   - YOUR Algrow API key (asked below) -> ~/.config/algrow/api.key + the Algrow connector for Claude Code
#   - Node.js 22 (~/.local/node), yt-dlp (~/.local/bin), uv + Python 3.12 (~/.local/venvs/stylevid) with Whisper,
#     ffmpeg, the Mac text reader (OCR) and audio tools, the video engine (Remotion) + its browser, Codex CLI (ChatGPT)
#   - the speech models, ~2 GB, once
# Options: SV_SKIP_MODELS=1 (download models on first use), SV_SKIP_MCP=1 (don't touch Claude Code's connector list)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
L="$HOME/.local"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$L/bin" "$L/venvs" "$HOME/.config/algrow" "$HOME/.config/stylevid"
case "$(uname -m)" in arm64) NARCH=arm64 ;; *) NARCH=x64 ;; esac
step() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
ask() { local p="$1" v; read -r -p "$p" v < /dev/tty || true; printf '%s' "$v"; }

step "1/8  Skill + the Antigravity workspace"
SK="$HOME/.claude/skills/channel-style-video"
# The skill sits next to install.sh in the zip kit, and one folder up in the GitHub repo (share/../channel-style-video).
if [ -f "$HERE/channel-style-video/SKILL.md" ]; then SRC="$HERE/channel-style-video"
elif [ -f "$HERE/../channel-style-video/SKILL.md" ]; then SRC="$(cd "$HERE/../channel-style-video" && pwd)"
else echo "Can't find the channel-style-video folder next to install.sh. Download the whole kit again."; exit 1; fi
mkdir -p "$HOME/.claude/skills"
rm -rf "$SK"
cp -R "$SRC" "$SK"
chmod +x "$SK/scripts/"*.sh "$SK/template/tools/"*.sh "$SK/template/tools/sv"
echo "skill: ~/.claude/skills/channel-style-video"
# the folder the user opens in Antigravity: the skill is visible to BOTH the Claude Code panel and Antigravity's own agent
WS="$HOME/Desktop/Channel Style Videos"
mkdir -p "$WS/_styles" "$WS/.claude"
for D in "$WS/.agents/skills" "$WS/.agent/skills" "$HOME/.gemini/config/skills" "$HOME/.gemini/antigravity/skills"; do
  mkdir -p "$D"; rm -rf "$D/channel-style-video"; mkdir -p "$D/channel-style-video"
  cp "$SK/SKILL.md" "$D/channel-style-video/"; cp -R "$SK/references" "$D/channel-style-video/references"
done
RULE="# Channel-style video workspace

For ANY message about a video - a YouTube channel or video link, \"make a video\", a topic, a script, a voice-over file,
\"same style as ...\", \"continue\", \"status\", \"is it done\", \"change the video\" - read and follow
~/.claude/skills/channel-style-video/SKILL.md exactly (open it first; its references/ folder sits next to it).
The user is not technical: answer in short plain words, never ask them to run commands or edit files, ask at most one
question at the start, and finish with an MP4 on the Desktop."
for F in CLAUDE.md AGENTS.md GEMINI.md; do printf '%s\n' "$RULE" > "$WS/$F"; done
for D in "$WS/.agents/rules" "$WS/.agent/rules"; do mkdir -p "$D"; printf -- '---\ntrigger: always_on\n---\n%s\n' "$RULE" > "$D/channel-style-video.md"; done
# Claude Code in this folder: our own tools run without a permission pop-up every time
cat > "$WS/.claude/settings.json" <<'JSON'
{
  "permissions": {
    "defaultMode": "acceptEdits",
    "allow": [
      "Bash(tools/sv:*)",
      "Bash(~/.claude/skills/channel-style-video/scripts/new_project.sh:*)",
      "Bash(zsh ~/.claude/skills/channel-style-video/scripts/new_project.sh:*)",
      "Bash(cd:*)", "Bash(ls:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(tail:*)", "Bash(grep:*)", "Bash(wc:*)",
      "Bash(ffprobe:*)", "Bash(mkdir:*)", "Bash(cp:*)",
      "Read", "Edit", "Write", "WebSearch", "WebFetch", "mcp__algrow"
    ]
  }
}
JSON
echo "workspace: ~/Desktop/Channel Style Videos (open THIS folder in Antigravity)"

step "2/8  Your Algrow API key"
if [ -s "$HOME/.config/algrow/api.key" ]; then
  echo "an Algrow key is already saved (~/.config/algrow/api.key)."
  K="$(ask 'Paste a NEW key to replace it, or just press Enter to keep it: ')"
else
  echo "Algrow -> Settings -> API key (it starts with 'alg' / 'sk'). It is stored only on this Mac."
  K="$(ask 'Paste your Algrow API key and press Enter: ')"
fi
K="$(printf '%s' "$K" | tr -d '[:space:]')"
if [ -n "$K" ]; then printf '%s\n' "$K" > "$HOME/.config/algrow/api.key"; fi
chmod 600 "$HOME/.config/algrow/api.key" 2>/dev/null || true
[ -s "$HOME/.config/algrow/api.key" ] || echo "WARNING: no Algrow key saved - voice-overs and channel lookups won't work until you run this again."

step "3/8  Node.js 22"
if "$L/node/bin/node" --version 2>/dev/null | grep -qE '^v22\.'; then
  echo "already there: $("$L/node/bin/node" --version)"
else
  F=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | awk '{print $2}' | grep "darwin-$NARCH.tar.gz$" | head -1)
  [ -n "$F" ] || { echo "could not find a Node 22 download for darwin-$NARCH"; exit 1; }
  curl -fL --progress-bar "https://nodejs.org/dist/latest-v22.x/$F" -o "$TMP/node.tgz"
  tar -xzf "$TMP/node.tgz" -C "$TMP"
  rm -rf "$L/node"; mv "$TMP/${F%.tar.gz}" "$L/node"
  echo "installed: $("$L/node/bin/node" --version)"
fi
export PATH="$L/node/bin:$L/bin:$PATH"

step "4/8  yt-dlp"
curl -fL --progress-bar https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos -o "$L/bin/yt-dlp"
chmod +x "$L/bin/yt-dlp"
echo "yt-dlp $("$L/bin/yt-dlp" --version)"

step "5/8  Python 3.12 + packages + ffmpeg"
UV="$L/bin/uv"
if [ ! -x "$UV" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$L/bin" UV_NO_MODIFY_PATH=1 INSTALLER_NO_MODIFY_PATH=1 sh
fi
V="$L/venvs/stylevid"
[ -x "$V/bin/python" ] || "$UV" venv --python 3.12 "$V"
"$UV" pip install --python "$V/bin/python" \
  faster-whisper static-ffmpeg certifi numpy scipy pillow requests soundfile librosa pyloudnorm ocrmac
"$V/bin/python" -c "import static_ffmpeg; static_ffmpeg.add_paths()" >/dev/null   # downloads ffmpeg + ffprobe once
FF=$(ls "$V"/lib/python3*/site-packages/static_ffmpeg/bin/*/ffmpeg | head -1)
export PATH="$(dirname "$FF"):$PATH"
echo "python $("$V/bin/python" --version | cut -d' ' -f2), $("$FF" -version | head -1 | cut -d' ' -f1-3)"

step "6/8  Video engine (Remotion) + its browser"
C="$HOME/.local/share/channel-style-video"
mkdir -p "$C"
rm -rf "$C/build"; cp -R "$HOME/.claude/skills/channel-style-video/template/studio" "$C/build"
( cd "$C/build" && npm install --no-audit --no-fund --loglevel=error && npx remotion browser ensure >/dev/null )
rm -rf "$C/node_modules"; mv "$C/build/node_modules" "$C/node_modules"; rm -rf "$C/build"
echo "engine ready: $C/node_modules"
mkdir -p "$HOME/Desktop/Channel Style Videos/_styles"

step "7/8  Speech models + Algrow connector"
if [ "${SV_SKIP_MODELS:-}" != "1" ]; then
  echo "downloading Whisper medium.en + small.en (~2 GB, one time)..."
  "$V/bin/python" -c "from faster_whisper import WhisperModel; WhisperModel('medium.en', device='cpu', compute_type='int8'); WhisperModel('small.en', device='cpu', compute_type='int8')"
  echo "models ready"
fi
if [ "${SV_SKIP_MCP:-}" = "1" ]; then
  echo "skipped the Algrow connector (SV_SKIP_MCP=1)"
elif command -v claude >/dev/null 2>&1 && [ -s "$HOME/.config/algrow/api.key" ]; then
  KEY="$(tr -d '[:space:]' < "$HOME/.config/algrow/api.key")"
  claude mcp remove --scope user algrow >/dev/null 2>&1 || true
  claude mcp add --scope user --transport http algrow https://mcp.algrow.online/mcp --header "Authorization: Bearer $KEY" \
    && echo "Algrow connector added to Claude Code"
else
  echo "Claude Code's command line isn't on this Mac yet: in the Claude app add the Algrow connector yourself"
  echo "(Settings -> Connectors -> add custom connector: https://mcp.algrow.online/mcp with your key), or install"
  echo "Claude Code and run this script again."
fi

step "8/8  ChatGPT reviewer (Codex CLI) + optional stock-footage keys"
npm install -g @openai/codex --loglevel=error >/dev/null 2>&1 && echo "Codex CLI $("$L/node/bin/codex" --version 2>/dev/null)" || echo "Codex CLI install failed (the Claude reviewer will be used instead)"
if [ -x "$L/node/bin/codex" ]; then
  if "$L/node/bin/codex" login status >/dev/null 2>&1; then
    echo "Codex is already signed in."
  else
    A="$(ask 'Sign in to ChatGPT now so it can review each video (opens your browser; uses your ChatGPT plan, no API key)? [y/N] ')"
    case "$A" in y|Y|yes) "$L/node/bin/codex" login < /dev/tty || echo "sign-in skipped - run: ~/.local/node/bin/codex login" ;; *) echo "skipped - later: ~/.local/node/bin/codex login" ;; esac
  fi
fi
echo "Stock video: channels built on stock footage only look right with a FREE Pexels key (pexels.com/api -> sign up ->"
echo "'Your API key', no card, no cost). Pixabay (pixabay.com/api/docs) is a second free source."
for S in pexels pixabay; do
  if [ ! -s "$HOME/.config/stylevid/$S.key" ]; then
    K="$(ask "Free $S API key (recommended; Enter to skip): ")"
    K="$(printf '%s' "$K" | tr -d '[:space:]')"
    [ -n "$K" ] && { printf '%s\n' "$K" > "$HOME/.config/stylevid/$S.key"; chmod 600 "$HOME/.config/stylevid/$S.key"; }
  fi
done

printf '\n\033[1mAll set.\033[0m In Antigravity: File -> Open Folder -> Desktop -> "Channel Style Videos". Then in the chat type e.g.\n'
printf '  make a video like https://www.youtube.com/@SomeChannel about <your topic>\n'
printf '(Quit and reopen Antigravity first so it sees the new skill.)\n'
