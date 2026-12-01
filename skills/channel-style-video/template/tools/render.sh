#!/bin/zsh
# Final render: picture (muted, Remotion) + the pre-made mix (m/mix.wav) muxed with ffmpeg -> frame-exact sound.
#   tools/render.sh "<out.mp4>" [--scale=0.5]    (default out: ~/Desktop/<project title>.mp4)
# A 10-minute 1080p video takes roughly 20-45 min on an M-series Mac. Progress goes to logs/render.log.
source "$(cd "$(dirname "$0")" && pwd)/env.sh"
set -e
OUT="${1:-}"
if [ -z "$OUT" ]; then
  T=$("$SV_PY" -c "import json;print(json.load(open('$PROJ/studio/src/timeline.json')).get('title') or 'video')" | tr -d '/:*?"<>|')
  OUT="$HOME/Desktop/$T.mp4"
fi
shift 2>/dev/null || true
case "$OUT" in /*) ;; *) OUT="$PWD/$OUT" ;; esac      # relative paths are relative to where the command was run
mkdir -p "$(dirname "$OUT")"
mkdir -p "$PROJ/logs" "$PROJ/out"
TMP="$PROJ/out/_picture.mp4"
cd "$PROJ/studio"
echo "rendering picture -> $TMP (log: logs/render.log)"
npx remotion render src/index.ts StyleVideo "$TMP" --muted --crf=18 --x264-preset=medium --log=info "$@" > "$PROJ/logs/render.log" 2>&1 || { tail -40 "$PROJ/logs/render.log"; exit 1; }
ffmpeg -y -loglevel error -i "$TMP" -i "$PROJ/studio/public/m/mix.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -ar 48000 -shortest -movflags +faststart "$OUT"
rm -f "$TMP"
echo "RENDERED: $OUT"
