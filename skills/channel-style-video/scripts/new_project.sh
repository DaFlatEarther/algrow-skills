#!/bin/zsh
# Scaffold a channel-style-video project.      new_project.sh "<Title>" <@channel_handle> [slug]
#   projects:  ~/Desktop/Channel Style Videos/<slug>/
#   styles:    ~/Desktop/Channel Style Videos/_styles/<handle>/   (ref videos, scans, STYLE_SPEC.md, style.json)
#              -> linked into the project as research/, so a second video for the same channel reuses the scan
# node_modules: APFS clone of the shared install in ~/.local/share/channel-style-video/node_modules (instant, no extra
# disk); made once with npm install if missing (background, logs/npm.log ends with "npm OK"). Prints the project path.
set -e
TITLE="$1"; HANDLE="${2#@}"
[ -z "$TITLE" -o -z "$HANDLE" ] && { echo 'usage: new_project.sh "<Title>" <@handle> [slug]'; exit 2; }
SLUG="${3:-$(print -r -- "$TITLE" | tr '[:upper:]' '[:lower:]' | sed -E "s/'//g; s/[^a-z0-9]+/-/g; s/^-+|-+$//g" | cut -c1-48)}"
ROOT="${SV_ROOT:-$HOME/Desktop/Channel Style Videos}"
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
P="$ROOT/$SLUG"
[ -e "$P" ] && { echo "EXISTS: $P (pick another slug)"; exit 1; }
STY="$ROOT/_styles/$HANDLE"
mkdir -p "$STY"/{ref,scan} "$P"/{script,vo,sources/{yt,img,stock,ai},music,qa,logs,out}
ln -s "$STY" "$P/research"
cp -R "$SKILL/template/tools" "$P/tools"; cp -R "$SKILL/template/studio" "$P/studio"; cp -R "$SKILL/template/edit" "$P/edit"
sed "s#__PROJ__#$P#" "$P/tools/env.sh.template" > "$P/tools/env.sh"; rm -f "$P/tools/env.sh.template"
chmod +x "$P/tools/"*.sh "$P/tools/sv"
mkdir -p "$P/studio/public/m"
PY="$HOME/.local/venvs/stylevid/bin/python"; [ -x "$PY" ] || PY=python3
"$PY" - "$P" "$TITLE" "$SLUG" "$HANDLE" <<'PY'
import json, sys, datetime
p, title, slug, handle = sys.argv[1:5]
json.dump({"project": slug, "title": title, "channel": "@" + handle, "brief": "", "content_mode": "", "target_min": None,
  "voice": {}, "delivery": "MP4 on the Desktop", "startedAt": datetime.datetime.now().isoformat(timespec="minutes"),
  "stage": "SETUP", "decisions": []}, open(f"{p}/manifest.json", "w"), indent=2)
PY
CACHE="$HOME/.local/share/channel-style-video/node_modules"
if [ -d "$CACHE/@remotion/layout-utils" ]; then
  cp -c -R "$CACHE" "$P/studio/node_modules" 2>/dev/null || cp -R "$CACHE" "$P/studio/node_modules"
  echo "npm OK (cloned)" > "$P/logs/npm.log"
else
  ( cd "$P/studio" && PATH="$HOME/.local/node/bin:$PATH" npm install --no-audit --no-fund > "$P/logs/npm.log" 2>&1 \
    && { mkdir -p "$(dirname "$CACHE")"; [ -d "$CACHE" ] || cp -c -R node_modules "$CACHE" 2>/dev/null || true; echo "npm OK" >> "$P/logs/npm.log"; } ) &!
fi
echo "$P"
