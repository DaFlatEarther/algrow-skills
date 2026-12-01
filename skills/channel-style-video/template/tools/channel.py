#!/usr/bin/env python3
"""List a YouTube channel's long videos: newest + most viewed (free; yt-dlp, no Algrow needed).
   tools/sv channel @handle            (or a channel URL, or ANY video URL from that channel)  [N=300 newest scanned]
Prints the channel name + id first - CHECK it is the channel the user meant (a bare @handle can belong to someone else).
Most-viewed is ranked among the newest N uploads; a very old channel's all-time hits may be older - fine, the current
style is what we copy."""
import json, os, subprocess, sys

arg = sys.argv[1] if len(sys.argv) > 1 else ""
N = int(sys.argv[2]) if len(sys.argv) > 2 else 300
if not arg:
    print(__doc__); sys.exit(2)
node = subprocess.run(["/bin/sh", "-c", "command -v node"], capture_output=True, text=True).stdout.strip()
Y = ["yt-dlp", "--no-warnings"] + (["--js-runtimes", f"node:{node}"] if node else [])

if "watch?v=" in arg or "youtu.be/" in arg or "/shorts/" in arg:
    r = subprocess.run(Y + ["--print", "%(channel_url)s", "--skip-download", arg], capture_output=True, text=True)
    url = r.stdout.strip().splitlines()[0] if r.stdout.strip() else ""
elif arg.startswith("@"):
    url = f"https://www.youtube.com/{arg}"
elif arg.startswith("UC") and len(arg) == 24:
    url = f"https://www.youtube.com/channel/{arg}"
else:
    url = arg.split("?")[0].rstrip("/")
    for tail in ("/videos", "/shorts", "/featured", "/streams"):
        if url.endswith(tail):
            url = url[: -len(tail)]
if not url:
    print("could not resolve the channel - give its link or one of its video links"); sys.exit(1)


def listing(tab):
    r = subprocess.run(Y + ["--flat-playlist", "--playlist-end", str(N), "-J", f"{url}/{tab}"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return None


j = listing("videos")
if not j or not j.get("entries"):
    s = listing("shorts")
    if s and s.get("entries"):
        print(f"{s.get('channel') or s.get('uploader')} ({s.get('channel_id')}) has NO long videos, only Shorts -> make a vertical video (size [1080, 1920])")
        for e in s["entries"][:10]:
            print(f"  {e.get('id')} | {e.get('view_count')} views | {e.get('title')}")
        sys.exit(0)
    print("no videos found - check the link"); sys.exit(1)
name = j.get("channel") or j.get("uploader") or j.get("title")
print(f"CHANNEL: {name} | id {j.get('channel_id')} | {url}")
ents = [e for e in j["entries"] if e.get("id")]
long_ = [e for e in ents if (e.get("duration") or 0) >= 180]
print(f"\nNEWEST (long videos, newest first):")
for e in long_[:8]:
    d = int(e.get("duration") or 0)
    print(f"  {e['id']} | {d // 60}:{d % 60:02d} | {e.get('view_count') or 0:>11,} views | {e.get('title')}")
print(f"\nMOST VIEWED (among the newest {len(ents)} uploads):")
for e in sorted(long_, key=lambda e: -(e.get("view_count") or 0))[:8]:
    d = int(e.get("duration") or 0)
    print(f"  {e['id']} | {d // 60}:{d % 60:02d} | {e.get('view_count') or 0:>11,} views | {e.get('title')}")
print("\nPick pop1, pop2 = the 2 most viewed, new1, new2 = the 2 newest at least 3 days old (skip lives / trailers / podcasts).")
