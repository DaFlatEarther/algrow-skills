#!/bin/zsh
# yt-dlp with the flags this needs (node JS runtime + EJS solver, otherwise formats go missing).
#   tools/yt.sh search "<query>" [N]                  -> id | duration | channel | views | title
#   tools/yt.sh get <url> <out.mp4> [0:00-12:00] [720] -> video+audio (default <=1080p; pass 720 for analysis copies)
#   tools/yt.sh subs <url> <out_prefix>               -> English subtitles (.en.vtt), manual first, then auto
# If YouTube asks to "confirm you're not a bot", use Algrow download_video instead (MCP) and curl its link.
source "$(cd "$(dirname "$0")" && pwd)/env.sh"
NODEBIN="$(command -v node)"
Y=(yt-dlp --js-runtimes "node:$NODEBIN" --remote-components ejs:github --no-progress --no-warnings)
case "$1" in
  search) "${Y[@]}" --flat-playlist --print "%(id)s | %(duration_string)s | %(channel)s | %(view_count)s | %(title)s" "ytsearch${3:-8}:$2" 2>/dev/null ;;
  # H.264 first: AV1 / VP9 section downloads can come out with broken seeking (black frames when cut later)
  get)    SEC=(); [ -n "$4" ] && [ "$4" != "-" ] && SEC=(--download-sections "*$4" --force-keyframes-at-cuts)
          HT="${5:-1080}"
          # YouTube throws random 403s: retry, then try a different client, before giving up (then use Algrow)
          for TRY in 1 2 3; do
            EX=(); [ $TRY = 3 ] && EX=(--extractor-args "youtube:player_client=web_safari,mweb")
            "${Y[@]}" --retries 5 --fragment-retries 5 "${EX[@]}" -f "bv*[height<=$HT][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=$HT][ext=mp4]+ba[ext=m4a]/bv*[height<=$HT]+ba/b[height<=$HT]/b" \
              --merge-output-format mp4 "${SEC[@]}" -o "$3" "$2" && [ -s "$3" ] && exit 0
            echo "download attempt $TRY failed - retrying" >&2; sleep $((TRY * 4))
          done
          echo "FAILED: $2 - use Algrow download_video and curl the link" >&2; exit 1 ;;
  subs)   "${Y[@]}" --skip-download --write-subs --write-auto-subs --sub-langs "en.*,en" --sub-format vtt -o "$3.%(ext)s" "$2" ;;
  *) echo "usage: yt.sh search|get|subs ..."; exit 2 ;;
esac
