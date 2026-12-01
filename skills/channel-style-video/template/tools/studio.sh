#!/bin/zsh
# Optional preview: launch Remotion Studio on the first free port from 3000 and print the link (not needed for delivery).
source "$(cd "$(dirname "$0")" && pwd)/env.sh"
PORT=3000; while lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; do PORT=$((PORT+1)); done
cd "$PROJ/studio" && nohup npx remotion studio src/index.ts --port $PORT --no-open > "$PROJ/logs/studio.log" 2>&1 &!
for i in {1..60}; do curl -s -o /dev/null --max-time 2 "http://localhost:$PORT/" && break; sleep 1; done
echo "http://localhost:$PORT/StyleVideo"
