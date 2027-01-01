"""Library-first sourcing (pass 2): a few searches by TOPIC, rank the answers on what the search already returns
(title, channel, duration, views, badges + a SigLIP score of the search thumbnails), look each chosen video up ONCE and
download it whole (or one long part) at 1080p in large byte ranges. Every shot is then cut locally from this library
(source.py cut) - no YouTube request per shot.

usage: python source.py library build/library_topics.json --out library [--dry-run] [--no-index] [--streams 4]
                         [--plan build/plan.json] [--broll broll] [--no-stock]
topics file: {"topics": [{"id": "trailers", "q": "<game> official trailer", "cc": false, "official": true,
  "channels": ["<the rights holder's channel>"], "pick": ["<video id>"], "tags": ["game"], "subject": "what the thumbnail should show",
  "n": 2, "span": 600}, {"id": "s_servers", "q": "data center server room 4k footage", "tags": ["stock"],
  "subject": "rows of servers", "n": 1}, {"id": "have", "tags": ["game"], "official": true,
  "have": {"<id>": "<path relative to --out>"}}],
  "exclude_channels": ["<the cloned channel's name>"]}   (stock videos: 120 s, official: 600 s, unless "span";
  "cc" (Creative Commons search filter) defaults to true for stock topics and FALSE for "official": true topics - a
  rights holder's trailer is never CC, and the filter returned only re-uploads / junk for them in a test;
  "windows": [[a, b], ...] on a topic downloads only those seconds of its videos, picked by eye from a contact sheet)
Requests are logged by yt_fast (BROLL_YT_LOG); thumbnails (i.ytimg.com, not the YouTube API) are logged here as "thumb".

Speed, all on by default (measured 2026-12-12 on a ~8.7 MB/s home line; references/broll-sourcing.md "Speed"):
  - YouTube throttles any byte range above ~10 MB to ~0.7 MB/s, so downloads use 8 MB ranges, 4 at once (--streams,
    BROLL_YT_STREAMS): 7-8.4 MB/s instead of 0.7. Media ranges have their own budget in yt_fast;
  - each download runs while the next video is looked up;
  - source.py cut --index runs alongside at below-normal priority and indexes every video as soon as it lands (--no-index);
  - only the useful part: stock videos 120 s; an official video longer than its span (600 s) gets the hottest 300 s
    ("heat_span") of YouTube's "most replayed" curve (read from the watch page the lookup already opened: no request),
    in 40 s pieces, as library entries "<id>@<start>" with their offset (no curve: the first span, as before); a
    topic's "windows" pins the seconds by hand;
  - the generic lines of the plan ("real": false, or src S / P) go to the stock libraries AT THE SAME TIME
    (source.py stock --generic-only, Mixkit / Coverr / Commons / Openverse / NASA / Archive, below-normal priority) when
    --plan (default <out>/../build/plan.json) exists; --no-stock to skip.
The run ends by writing <out>/.done (the indexer stops there) and waits for the indexer and the stock run.
BROLL_LIB_OLD=1: the old path (48 MB ranges, one stream, one video at a time, stock 240 s, the first span of a long
video, no indexer, no stock run). API requests are unchanged: 1 per topic search + ~2 per looked-up video.
"""
import argparse, io, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fastscan  # noqa: E402  (puts the scripts folder on the path)
import host  # noqa: E402
import yt_fast  # noqa: E402
import requests  # noqa: E402

OLD = os.environ.get("BROLL_LIB_OLD") == "1"
# <= 10 MB per range: YouTube serves those at line speed and throttles larger ones to ~0.7 MB/s (the old 48 MB ranges)
yt_fast.CHUNK = (48 << 20) if OLD else int(float(os.environ.get("BROLL_LIB_CHUNK_MB") or 8) * (1 << 20))


def budgeted(fn, *args, **kw):
    """run one YouTube step; when the hourly budget is used up, wait until it frees (never raise the budget).
    A real block (bot check) is raised to the caller."""
    while True:
        try:
            return fn(*args, **kw)
        except yt_fast.Blocked as e:
            m = re.search(r"budget.*free again in (\d+) min", str(e))
            if not m:
                raise
            w = int(m.group(1)) * 60
            print(f"  budget: waiting {w // 60} min ({time.strftime('%H:%M')})", flush=True)
            time.sleep(w)


def thumb_scores(hits, text, lane):
    """SigLIP: does the search thumbnail show the topic? (one small image request each, to the image CDN)"""
    if host.YOUTUBE:
        return {}
    from PIL import Image

    def one(h):
        u = h.get("thumbnail")
        if not u:
            return None
        try:
            r = requests.get(u.split("?")[0], timeout=15)
            yt_fast._log(lane, "thumb", r.status_code)
            return Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception:
            return None
    with ThreadPoolExecutor(1 if OLD else 4) as ex:          # image CDN, not the API: 4 at once
        got = list(ex.map(one, hits))
    ims = [im for im in got if im is not None]
    keep = [h for h, im in zip(hits, got) if im is not None]
    if not ims:
        return {}
    pr = fastscan.subject_check.score_images(ims, [f"a photo of {text}", "a thumbnail with big text and a face"])
    return {h["id"]: (float(pr[i, 0]), float(pr[i, 1])) for i, h in enumerate(keep)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topics")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-index", action="store_true", help="do not index each video as it lands (library_cut.py --index)")
    ap.add_argument("--index", action="store_true", help=argparse.SUPPRESS)          # (the default now)
    ap.add_argument("--plan", help="plan.json whose generic lines go to the stock libraries meanwhile "
                                   "(default <out>/../build/plan.json when it exists)")
    ap.add_argument("--broll", help="the stock run's folder (default <out>/../broll)")
    ap.add_argument("--no-stock", action="store_true", help="no concurrent stock run")
    ap.add_argument("--streams", type=int, default=int(os.environ.get("BROLL_YT_STREAMS") or 4),
                    help="byte ranges downloaded at once per video (1 = the old serial path)")
    a = ap.parse_args()
    if OLD:
        a.streams = 1
    T = json.loads(Path(a.topics).read_text(encoding="utf-8"))
    excluded = [str(c).lower().lstrip("@") for c in T.get("exclude_channels", []) if c]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    lib_path = out / "library.json"
    lib = json.loads(lib_path.read_text(encoding="utf-8")) if lib_path.exists() else {}
    fail_path = out / "failed.json"                         # videos that would not download: a rerun skips them and
    failed = json.loads(fail_path.read_text(encoding="utf-8")) if fail_path.exists() else {}   # takes the next ranked one
    new_fail = []

    def mark_failed(tp, vid, e):
        failed[vid] = {"topic": tp["id"], "error": str(e)[:200], "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        new_fail.append((tp["id"], vid))
        for p in out.glob(f"{vid}*.part"):
            p.unlink(missing_ok=True)
        fail_path.write_text(json.dumps(failed, indent=1), encoding="utf-8")
    lane = yt_fast.load_lanes()[0]
    chosen = []

    def in_lib(vid):
        return any(k == vid or k.startswith(vid + "@") for k in lib)
    for tp in T["topics"]:
        if tp.get("have"):                                  # already on disk from pass 1: no request
            for vid, f in tp["have"].items():
                lib.setdefault(vid, {"file": f, "topic": tp["id"], "tags": tp["tags"], "title": tp.get("title", {}).get(vid, ""),
                                     "channel": tp.get("channel", ""), "official": tp.get("official", False),
                                     "page": tp.get("pages", {}).get(vid) or f"https://www.youtube.com/watch?v={vid}"})
            continue
        if len({k.split("@")[0] for k, v in lib.items() if v.get("topic") == tp["id"]}) >= tp.get("n", 1):
            continue                                          # this topic is already in the library (a rerun)
        try:
            raw = budgeted(yt_fast.search_raw, tp["q"], lane, cc=tp.get("cc", not tp.get("official")))   # 1 request, cached 14 d
            hits = [dict(h, good=len(yt_fast.GOOD.findall(h.get("title") or "")) + (1 if "4K" in (h.get("badges") or []) else 0))
                    for h in raw if not h.get("shorts") and not h.get("live")
                    and tp.get("min_dur", 20) <= (h.get("duration") or 0) <= tp.get("max_dur", 3600)
                    and not yt_fast.BAD.search(h.get("title") or "")]
            if tp.get("pick"):
                hits = [h for h in raw if h["id"] in tp["pick"]]
        except yt_fast.Blocked as e:
            print("BLOCKED on search:", e)
            if not re.search(r"budget", str(e)):
                lane.rest(str(e))
            break
        if tp.get("channels") and not tp.get("pick"):
            allow = [c.lower() for c in tp["channels"]]
            hits = [h for h in hits if (h.get("channel") or "").lower() in allow]
        hits = [h for h in hits if not in_lib(h["id"]) and h["id"] not in failed
                and not any(x in (h.get("channel") or "").lower() for x in excluded)]   # never the cloned channel
        ts = thumb_scores(hits[:8], tp["subject"], lane) if hits else {}
        def rank(h):
            sub, face = ts.get(h["id"], (0.0, 0.0))
            d = h.get("duration") or 0
            s = 3 * sub - 1.5 * face + 0.4 * h.get("good", 0) + 0.15 * min(6, len(str(h.get("views") or 0)) - 3)
            if not tp.get("official"):
                s += 0.5 if 120 <= d <= 1500 else -0.5
            return s
        hits.sort(key=lambda h: -rank(h))
        for h in hits[: tp.get("n", 1)]:
            chosen.append((tp, h))
            print(f"{tp['id']}: {h['title'][:70]} | {h.get('channel')} | {h.get('duration')} s | thumb {ts.get(h['id'], (0, 0))[0]:.3f}")
    if a.dry_run:
        return
    (out / ".done").unlink(missing_ok=True)
    idx = stock = None
    # the children start at the shared priority level (priority.apply: below normal, efficiency-mode throttling off);
    # an Idle-class process on a busy Windows 11 laptop sat in "Ready" for 10 min, hardly ever scheduled, in a test
    low = {}
    if not (a.no_index or OLD):                              # the indexer works on each video as soon as it lands
        idx = subprocess.Popen([sys.executable, str(HERE / "library_cut.py"), "--index"],
                               env=dict(os.environ, LIBCUT_LIB=str(out.resolve()), LIBCUT_ROOT=str(out.resolve().parent)), **low)
    plan = Path(a.plan) if a.plan else out.resolve().parent / "build" / "plan.json"
    if not (a.no_stock or OLD) and plan.exists():           # generic lines -> stock libraries, at the same time
        broll = Path(a.broll) if a.broll else out.resolve().parent / "broll"
        broll.mkdir(parents=True, exist_ok=True)
        slog = open(broll / "stock_run.log", "a", encoding="utf-8")
        stock = subprocess.Popen([sys.executable, str(HERE / "broll_search.py"), str(plan), "--out", str(broll), "--generic-only",
                                  "--providers", "mixkit,coverr,commons,openverse,nasa,archive", "--orientation", "landscape",
                                  "--min-height", "1080", "--per-query", "3"], stdout=slog, stderr=subprocess.STDOUT,
                                 env=dict(os.environ, PYTHONIOENCODING="utf-8"), **low)
        print(f"stock libraries for the generic lines meanwhile -> {broll} (log: stock_run.log)", flush=True)
    wl, stop, t_run = threading.Lock(), threading.Event(), time.time()

    def save():
        with wl:
            lib_path.write_text(json.dumps(lib, indent=1, ensure_ascii=False), encoding="utf-8")

    def fetch(tp, h, info, dest, st, span, dur):
        """the download, in a worker thread while the main thread looks up the next video"""
        vid = h["id"]
        try:
            t0 = time.time()
            meta = {"topic": tp["id"], "tags": tp["tags"], "title": h["title"], "channel": h.get("channel"),
                    "channel_id": h.get("channel_id"), "duration": dur, "official": tp.get("official", False),
                    "cc": tp.get("cc", not tp.get("official")), "page": f"https://www.youtube.com/watch?v={vid}",
                    "width": info.get("width"), "height": info.get("height"), "views": h.get("views")}
            if tp.get("windows"):                                # seconds pinned by hand
                parts, how = [(float(x), float(y)) for x, y in tp["windows"]], "pinned windows"
            elif tp.get("official") and dur > span + 30 and not OLD:
                lo, hi = min(25.0, 0.15 * dur), dur - max(15.0, 0.10 * dur)     # the body (lead_in.body_range)
                # with a replay curve the hottest 300 s are enough ("heat_span"); without one, the first `span`
                parts = yt_fast.useful_spans(info, tp.get("heat_span", 300) if info.get("heatmap") else span, lo, hi)
                how = "most replayed parts" if info.get("heatmap") else "no replay curve: one span"
            else:
                parts, how = None, None
            mb = 0.0
            if parts and (len(parts) > 1 or tp.get("windows") or info.get("heatmap")):
                for pa, pb in parts:
                    key, pdest = f"{vid}@{int(pa)}", out / f"{vid}_{int(pa)}.mp4"
                    off = pa                                      # window() starts on a fragment: its true offset
                    if not pdest.exists():
                        off = budgeted(yt_fast.window, info, lane, pa, pb - pa, pdest, streams=a.streams)
                    with wl:
                        lib[key] = dict(meta, file=pdest.name, offset=round(off, 3), part=[pa, pb], intro_ok=True)
                    mb += pdest.stat().st_size / 1e6
                print(f"  {vid}: {how} {parts} ({sum(b - x for x, b in parts):.0f} s of {dur:.0f} s)", flush=True)
            else:
                off = st
                if not dest.exists():
                    off = budgeted(yt_fast.window, info, lane, st, min(dur, span), dest, streams=a.streams)
                with wl:
                    lib[vid] = dict(meta, file=dest.name, offset=round(off, 3))
                mb = dest.stat().st_size / 1e6
            dt = max(0.1, time.time() - t0)
            print(f"  got {vid} {info.get('width')}x{info.get('height')} {min(dur, span):.0f} s, {mb:.0f} MB in {dt:.0f} s "
                  f"({mb / dt:.1f} MB/s)", flush=True)
            save()
        except yt_fast.Blocked as e:
            print("BLOCKED:", e)
            if not re.search(r"budget", str(e)):
                lane.rest(str(e))                               # bot check: this connection rests, no workaround
            stop.set()
        except Exception as e:
            print(f"  {vid} failed: {str(e)[:120]}")
            with wl:
                mark_failed(tp, vid, e)

    with ThreadPoolExecutor(host.AT_ONCE) as ex:        # one download in flight (--streams ranges) while the next video is looked up
        jobs = []
        for tp, h in chosen:
            if stop.is_set():
                break
            vid = h["id"]
            dest = out / f"{vid}.mp4"
            try:
                info = budgeted(yt_fast.lookup, vid, lane)                            # the one lookup (2 API requests)
            except yt_fast.Blocked as e:
                print("BLOCKED:", e)
                if not re.search(r"budget", str(e)):
                    lane.rest(str(e))                               # bot check: this connection rests, no workaround
                break
            except Exception as e:
                print(f"  {vid} failed: {str(e)[:120]}")
                mark_failed(tp, vid, e)
                continue
            dur = info.get("duration") or h.get("duration") or 600
            span = tp.get("span", 600 if tp.get("official") else (240 if OLD else 120))   # stock: 2 min serves its <= 3 uses
            st = 0.0 if dur <= span + 30 else min(30.0, dur * 0.05)
            while sum(not j.done() for j in jobs) >= host.AT_ONCE:             # the previous download ends before the next starts
                time.sleep(0.2)
            if stop.is_set():
                break
            jobs.append(ex.submit(fetch, tp, h, info, dest, st, span, dur))
            if OLD:
                jobs[-1].result()
        for j in jobs:
            j.result()
    save()
    (out / ".done").write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    print(f"library: {len(lib)} videos -> {lib_path} ({time.time() - t_run:.0f} s for lookups + downloads)")
    for tid, vid in new_fail:
        print(f"  topic {tid}: {vid} failed (listed in {fail_path.name}). Run the same command again: the topic takes its "
              f"next ranked video from the cached search (no new search request); a topic with \"pick\" needs another id.")
    if idx:
        print("waiting for the indexer ...", flush=True)
        idx.wait()
    if stock:
        print("waiting for the stock run ...", flush=True)
        rc = stock.wait()
        if rc:
            print(f"STOCK RUN FAILED (exit {rc}): see {broll / 'stock_run.log'}; "
                  f"run source.py stock again on the plan", flush=True)
    print(f"all done in {time.time() - t_run:.0f} s", flush=True)


if __name__ == "__main__":
    main()
