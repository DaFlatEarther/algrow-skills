"""From the link of a channel to pictures one can look at, in one command.

    analyze.py channel start URL --out reap [--n 6] [--subject "words"] [--seed VIDEO_URL] [--proxies FILE]
    analyze.py channel start --out reap --wait              stay until every small copy is there and the candidates are drawn
    analyze.py channel start --out reap --more 4            4 other videos of the channel, for a kit that grows (`run.py more`): those looked at already are not fetched again

It picks the best videos of the newest look (the last uploads only: older ones often look different), asks for all their files at once,
and reads each one as it lands (lib/first_look.py). The files come in a process of their own (its words: reap/start.log), so the command
gives you back your hands as soon as the first sheets can be looked at. Run it again at any time: what is there is kept.

  small copies first (reap/sweep/ID_0.mp4), the sharp ones behind them (reap/full/ID.mp4). A video over 20 minutes gives three pieces of 4 minutes:
  the opening, the middle and the end (reap/full/ID__1200.mp4 begins at second 1200). Whole videos that are in reap/full already are used. Algrow first, when there is a key; what it does not bring comes over the
  user's own connection, one after the other, paced, never around a block (references/youtube-access.md).

    reap/files.json     every file, where it begins in its video, its height
    reap/picks.json, reap/sweep.json     the same videos for the older commands (`channel sweep`, `inventory`, `clip`)
"""
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import priority  # noqa: E402

WHOLE_S, PIECE_S = 1200, 240            # whole up to here; three pieces of this length above
NEWEST = 20                             # uploads that count as the look of today
READERS = 3


def _j(p, d=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _w(p, x):
    p = Path(p)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(x, indent=1, ensure_ascii=False), encoding="utf-8")
    for _ in range(20):
        try:
            return os.replace(tmp, p)
        except PermissionError:                                  # Windows: somebody reads it right now
            time.sleep(.05)
    os.replace(tmp, p)


def way(api, proxies):
    """Algrow brings nothing: says why, and ends with the question for the user when nobody has allowed another way yet"""
    if not api or not api.dead:
        return
    import computer
    import profile_file as pf
    other = proxies or os.environ.get("BROLL_PROXIES") or os.environ.get("BROLL_PROXIES_FILE") or pf.proxies()
    if not other and not pf.home_ok():
        sys.exit(pf.ask_home(api.why, computer.script("onboard.py")) if pf.algrow() or not os.environ.get("BROLL_NO_DIRECT") else pf.refused())
    if pf.algrow():
        print(f"Algrow gives nothing right now: {api.why}. Going on over " + ("the user's proxies" if other else "the user's own connection, slowly, as they allowed"), flush=True)


# ---------------------------------------------------------------- which videos
def listed(url, api, proxies=None):
    """the newest uploads: over Algrow (YouTube sees nothing of this connection), else one flat request"""
    if api and not api.dead:
        import urllib.parse
        try:
            d = api.call("GET", "/api/channels/resolve?" + urllib.parse.urlencode({"input": url}), tmo=60)
            v = api.call("GET", f"/api/channels/{d['channel_id']}/videos?limit=60", tmo=90)["videos"]
            out = [{"pos": i, "id": x.get("video_id") or x.get("id"), "title": x.get("title") or "", "duration": x.get("duration_seconds") or 0, "views": x.get("view_count") or 0,
                    "live": {"live": "is_live", "upcoming": "is_upcoming"}.get(x.get("live_broadcast_content")), "published": str(x.get("published_at") or "")[:10]} for i, x in enumerate(v)]
            if any(x["id"] for x in out):
                return d.get("channel_title") or "", out
        except (RuntimeError, KeyError, TypeError) as e:
            print(f"  the list did not come over Algrow ({str(e)[:90]}): asking YouTube, one request")
    import reap_channel
    return reap_channel.list_channel(url, 60, "long", proxies)


def choose(vids, n=6, subject="", seed=None):
    """n videos of the newest look: among the last uploads of normal length, those that did best next to their neighbours"""
    import reap_channel as rc
    med = statistics.median([v["duration"] for v in vids if v["duration"]] or [0]) or None
    ok = [v for v in vids if v["id"] and not rc.skip_reason(v, "long", med)]
    new = ok[:max(NEWEST, 2 * n)]
    words = {w for w in re.findall(r"[a-z0-9]{4,}", (subject or "").lower())}
    for v in new:
        near = [w["views"] for w in ok if w is not v and abs(w["pos"] - v["pos"]) <= 5] or [v["views"]]
        v["outlier"] = round(v["views"] / max(1, statistics.median(near)), 2)
        v["rank"] = min(v["outlier"], 3) + .8 * len(words & set(re.findall(r"[a-z0-9]{4,}", v["title"].lower())))
    s = rc._vid(seed) if seed else None
    out = [next((v for v in vids if v["id"] == s), {"id": s, "title": "(the video the user sent)", "duration": 0, "views": 0})] if s else []
    for v in sorted(new, key=lambda v: -v["rank"]):
        if len(out) < n and all(v["id"] != c["id"] and not rc.same_series(c["title"], v["title"]) for c in out):
            out.append(v)
    return out


def pieces(secs):
    """[(start, end or None)] of a video: all of it, or the opening, the middle and the end"""
    if not secs or secs <= WHOLE_S:
        return [(0, None)]
    m = int(secs / 2 - PIECE_S / 2)
    return [(0, PIECE_S), (m, m + PIECE_S), (int(secs) - PIECE_S - 5, int(secs) - 5)]


# ---------------------------------------------------------------- the files
class Run:
    def __init__(self, out):
        self.out = Path(out)
        self.job = self.out.parent
        self.look = self.out / "look"
        (self.look / "s").mkdir(parents=True, exist_ok=True)
        self.t0, self.lock, self.readers = time.time(), threading.Lock(), threading.Semaphore(max(1, min(READERS, priority.jobs() // 2)))
        self.threads, self.told, self.names = [], False, {}

    def say(self, words):
        print(f"[{(time.time() - self.t0) / 60:4.1f} min] {words}", flush=True)

    def files(self):
        return _j(self.out / "files.json") or {}

    def landed(self, vid, f, start, h):
        import yt_fast
        secs, _ = yt_fast._facts(f)[:2]
        with self.lock:
            d = self.files()
            fs = [x for x in d.setdefault(vid, []) if x["file"] != self.rel(f)]
            d[vid] = sorted([*fs, {"file": self.rel(f), "start": start, "seconds": round(secs, 1), "height": h}], key=lambda x: (x["height"], x["start"]))
            _w(self.out / "files.json", d)
        if h <= 480:
            t = threading.Thread(target=self.read, args=(vid, f, start), daemon=True)
            t.start()
            self.threads.append(t)

    def rel(self, f):
        try:
            return Path(f).resolve().relative_to(self.job.resolve()).as_posix()
        except ValueError:
            return Path(f).resolve().as_posix()

    def read(self, vid, f, start):
        v = self.names[vid]
        done = _j(self.look / f"{v}_{int(start)}.json")
        if not (done and done["video"] == vid):
            with self.readers:                                   # a program of its own, not a pool: Windows starts those on its slow cores
                p = subprocess.run([sys.executable, str(HERE / "first_look.py"), "read", str(f), str(start), v, vid, str(self.look)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if p.returncode:
                return self.say(f"{v} not read: {p.stderr.strip()[-200:]}")
            done = _j(self.look / f"{v}_{int(start)}.json")
        self.say(f"{v} {done['seconds'] / 60:.0f} min read: {done['cuts_per_min']} cuts a minute, half of the shots under {done['shot_median_s']} s, "
                 f"{done['made_pct']} % with titles or graphics on them: {self.rel(self.look)}/{v}_{int(start)}a.jpg")
        with self.lock:
            n = len(list(self.look.glob("V*_*.json")))
            if n >= 2 and not self.told:
                self.told = True
                self.draw()
                self.say(f"FIRST SHEETS: look at {self.rel(self.look)}/V*.jpg and {self.rel(self.out)}/candidates_*.jpg now, the others follow")

    def draw(self):
        import first_look
        pages, gs, n = first_look.candidates(self.out)
        first_look.rules(self.out)
        return pages, gs, n

    def old_files(self, vids):
        """the same videos for the older commands: whole files as sources, pieces as spans"""
        d = self.files()
        have = [v for v in vids if d.get(v["id"])]
        full = lambda f: str((self.job / f).resolve())
        small = lambda v: [x for x in d[v["id"]] if x["height"] <= 480] or d[v["id"]]
        _w(self.out / "sweep.json", {"source": "local", "requests": {}, "stopped": None, "studied_min": round(sum(x["seconds"] for v in have for x in small(v)) / 60, 1), "videos": [
            {"id": v["id"], "title": v["title"], "duration": v["duration"], "why": "newest look", "height": small(v)[0]["height"],
             "spans": [{"file": full(x["file"]), "start": x["start"], "len": x["seconds"]} for x in small(v)]} for v in have]})
        p = _j(self.out / "picks.json") or {}
        for v in p.get("picked") or []:
            big = [x for x in d.get(v["id"]) or [] if x["height"] >= 720 and x["start"] == 0 and x["seconds"] >= (v["duration"] or 1e9) - 3]
            if big:
                v["source"] = full(big[0]["file"])
        _w(self.out / "picks.json", p)


def wanted(vids, reap):
    """[(height, video, start, end, file)]: the small copies of all videos first, their openings before the rest"""
    out = []
    for h in (360, 1080):
        some = [(k, h, v, a, b) for v in vids for k, (a, b) in enumerate(pieces(v.get("duration")))]
        for k, h, v, a, b in sorted(some, key=lambda x: x[0]):
            whole = reap / "full" / f"{v['id']}.mp4"
            f = reap / "sweep" / f"{v['id']}_{k}.mp4" if h == 360 else reap / "full" / f"{v['id']}__{a}.mp4" if b and not whole.exists() else whole
            if (h, v["id"], f) not in [(x[0], x[1], x[4]) for x in out]:
                out.append((h, v["id"], 0 if f == whole else a, None if f == whole else b, f))
    return out


def over_algrow(run, api, jobs):
    """all at once; a late one is asked for again. -> what did not come"""
    import algrow_api as A
    import yt_fast
    left, lk = [], threading.Lock()

    def one(h, vid, a, b, f):
        why = ""
        for k in range(3):
            try:
                d = api.media("/api/download-video", {"video_url": f"https://www.youtube.com/watch?v={vid}", "quality": f"{h}p", **({} if b is None else {"start": a, "end": b})})
                api.save(d["download_url"], f)
                why = yt_fast.short(f) or ""
                if not why:
                    run.say(f"{run.names[vid]} {h}p{'' if b is None else f' from {a} s'}: {f.stat().st_size / 1e6:.0f} MB")
                    return run.landed(vid, f, a, h)
            except A.Stop as e:
                why = str(e)
                break
            except (RuntimeError, OSError, KeyError) as e:
                why = str(e)[:120]
                if not isinstance(e, A.Late):
                    time.sleep(5)
        with lk:
            left.append((h, vid, a, b, f, why))
    ts = []
    for j in jobs:
        j[4].parent.mkdir(parents=True, exist_ok=True)
        ts.append(threading.Thread(target=one, args=j, daemon=True))
        ts[-1].start()
        time.sleep(.03)                                          # the queue keeps this order
    for t in ts:
        t.join()
    return left


def own_way(run, jobs, proxies):
    """over the user's own connection: one after the other, or as many at once as yt_fast.AT_ONCE says it takes. Stops at the first sign of a
    block. -> what did not come"""
    import reap_channel as rc
    import yt_fast
    from concurrent.futures import ThreadPoolExecutor
    many = max(1, getattr(yt_fast, "AT_ONCE", 1))
    try:
        pool = yt_fast.LanePool(yt_fast.load_lanes(proxies), per_lane=many)
    except (SystemExit, RuntimeError) as e:
        return [(*j[:5], str(e)) for j in jobs]
    stop = []

    def one(j):
        h, vid, a, b, f = j[:5]
        lane = None if stop else pool.take()
        if lane is None:
            return (*j[:5], stop[0] if stop else "every connection rests after a block: again in about an hour")
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            info = yt_fast.lookup(vid, lane, full=True)
            fmt = rc._low_video(info, h) if h <= 480 else info
            if not fmt:
                raise RuntimeError(f"no {h}p stream")
            at = rc.take(fmt, lane, float(a), float((b or info.get("duration") or 0) - a), f, info)
            run.say(f"{run.names[vid]} {h}p: {f.stat().st_size / 1e6:.0f} MB over your own connection")
            run.landed(vid, f, round(at or a, 2), h)
        except yt_fast.Blocked as e:
            lane.rest(str(e))
            stop.append("YouTube asks to stop: " + str(e)[:80])
            return (*j[:5], stop[0])
        except Exception as e:                                   # noqa: BLE001
            return (*j[:5], str(e)[:120])
        finally:
            pool.give(lane)
    with ThreadPoolExecutor(min(many, len(jobs))) as ex:
        return [x for x in ex.map(one, jobs) if x]


def drawn(run):
    """made in code? Said before the list is written, because such a channel gets another kind of kit (lib/drawn_look.py). One line for the others: lit 3D cannot be measured, so somebody has to look"""
    try:
        import drawn_look
        words = drawn_look.of_reap(run.out)
        if words:
            run.say(words)
    except Exception as e:                                       # noqa: BLE001 (never in the way of the pictures)
        run.say(f"not looked at for drawings: {str(e)[:100]}")


def sound(run):
    """do its hits belong to the picture? On the two shortest small files that have a sound"""
    import inventory
    rs = sorted((r for r in (_j(p) for p in run.look.glob("V*_*.json")) if r), key=lambda r: r["seconds"])[:2]
    items, units = [], []
    for r in rs:
        seen = [{"fam": "shot", "t": c, "vid": r["video"], "k": 0} for c in r["cuts"]] + [{"fam": "pop", "t": s["t0"], "vid": r["video"], "k": 0} for s in r["stretches"] if s.get("pop")]
        got, _ = inventory.sound_items({"file": r["file"], "start": r["start"]}, r["video"], 0, 10, run.out / "sound", seen)
        items += seen + got
        units.append({"vid": r["video"], "k": 0, "start": r["start"], "len": r["seconds"]})
    c = inventory.sound_check(items, units)
    _w(run.out / "sound_check.json", c)
    return c["verdict"]


def work(a):
    """the process behind"""
    out = Path(a.out)
    run = Run(out)
    st = _j(out / "start.json")
    vids = st["videos"]
    run.names = {v["id"]: f"V{i}" for i, v in enumerate(vids, 1)}
    import reap_channel
    import yt_fast
    todo = []
    for j in wanted([v for v in vids if not v.get("seen")], run.out):
        if j[4].exists() and not yt_fast.short(j[4]):
            run.landed(j[1], j[4], j[2], j[0])
        else:
            todo.append(j)
    lack = reap_channel.SWEEP_MIN_FREE_GB + sum((j[3] - j[2] if j[3] else 900) * (.07 if j[0] == 360 else .35) for j in todo) / 1000 - reap_channel._free_gb(out)
    if lack > 0:
        sys.exit(f"not enough disk: {lack:.1f} GB more must be free")
    small, sharp = [j for j in todo if j[0] == 360], [j for j in todo if j[0] != 360]
    api = None
    if todo:
        import algrow_api
        api = algrow_api.Algrow()
        run.say(f"{len(todo)} files asked for, " + ("all at once over Algrow" if not api.dead else f"one after the other, without Algrow ({api.why})"))
    late = {}

    def bring(js, key):
        left = over_algrow(run, api, js) if not api.dead else js
        if left and left is not js:
            run.say(f"Algrow did not bring {len(left)} of {len(js)} files: {left[0][5]}")
        late[key] = own_way(run, left, a.proxies) if left else []
    ts = []
    if api and not api.dead:                                      # both kinds together, the small ones first in the queue
        for js, key in ((small, "small"), (sharp, "sharp")):
            ts.append(threading.Thread(target=bring, args=(js, key), daemon=True))
            ts[-1].start()
            time.sleep(1)
    elif todo:
        bring(small, "small")
    if ts:
        ts[0].join()
    for t in list(run.threads):
        t.join()
    run.old_files(vids)
    miss = late.get("small") or []
    pages, gs, n = run.draw()
    st = _j(out / "start.json")
    _w(out / "start.json", dict(st, small="done", missing=[f"{j[1]} {j[0]}p: {j[5]}" for j in miss]))
    drawn(run)
    lack = [v["id"] for v in vids if v["id"] in {j[1] for j in miss}]
    where = f"{len(gs)} candidates out of {n} stretches in " + ", ".join(run.rel(p) for p in pages) + f" -> {run.rel(out / 'effects.md')}"
    if lack:
        run.say(f"{len(lack)} OF {len(vids)} VIDEOS ARE MISSING ({', '.join(run.names[v] for v in lack)}): {miss[0][5]}")
        run.say(f"Run the same command again for them. Only when the user says that {len(vids) - len(lack)} are enough: `channel start --out {run.rel(out)} --enough`, then WRITE THE LIST NOW: {where}")
    else:
        run.say(f"ALL SMALL COPIES READ. WRITE THE LIST NOW: {where}")
    try:
        import said_seen
        said_seen.behind(out)
        run.say(f"the words over the pictures follow in {run.rel(out / 'said')} (V1_1.jpg, V1.txt): read them before DNA.md")
    except Exception as e:                                       # noqa: BLE001 (never in the way of the pictures)
        run.say(f"words not read: {str(e)[:100]}")
    try:
        import common_ground
        common_ground.behind(out)
        run.say(f"what the videos share is measured in {run.rel(out / 'common')} (its words: common.log): `common page` writes it into DNA.md")
    except Exception as e:                                       # noqa: BLE001 (never in the way of the pictures)
        run.say(f"common ground not measured: {str(e)[:100]}")
    try:
        run.say("sound: " + sound(run))
    except Exception as e:                                       # noqa: BLE001 (never in the way of the pictures)
        run.say(f"sound not checked: {str(e)[:100]}")
    if ts:
        ts[1].join()
    elif todo:
        bring(sharp, "sharp")
    run.old_files(vids)
    import first_look
    first_look.fonts(out)
    miss = late.get("sharp") or []
    _w(out / "start.json", dict(_j(out / "start.json"), sharp="done", missing_sharp=[f"{j[1]} {j[0]}p: {j[5]}" for j in miss]))
    run.say(f"ALL THERE: the sharp copies{f' ({len(miss)} missing: {miss[0][5]})' if miss else ''} and the letters of the channel, close: {run.rel(out / 'fonts.jpg')}")


def on_disk(out, files):
    """channel look FILE ...: ID.mp4 or ID__1200.mp4, small and sharp copies together"""
    if not files:
        sys.exit("give the video files, the small and the sharp copies")
    from concurrent.futures import ThreadPoolExecutor
    import yt_fast
    with ThreadPoolExecutor(4) as ex:
        bad = [f"  {f}: {why}" for f, why in zip(files, ex.map(yt_fast.short, files)) if why]
    if bad:
        sys.exit("not whole, download it again:\n" + "\n".join(bad))
    run = Run(out)
    got = []
    for f in map(Path, files):
        m = re.fullmatch(r"(.+?)(?:__(\d+))?", f.stem)
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(f)], capture_output=True, text=True)
        j = json.loads(r.stdout)
        got.append((re.sub(r"[^A-Za-z0-9_-]+", "_", m[1])[:40], f, int(m[2] or 0), min(j["streams"][0]["width"], j["streams"][0]["height"]), float(j["format"]["duration"])))
    st = _j(run.out / "start.json") or {"url": "", "channel": "", "videos": []}
    for vid in dict.fromkeys(g[0] for g in got):
        if all(v["id"] != vid for v in st["videos"]):
            st["videos"].append({"id": vid, "title": vid, "duration": max(g[2] + g[4] for g in got if g[0] == vid), "views": 0})
    _w(run.out / "start.json", dict(st, small="done", sharp="done"))
    p = _j(run.out / "picks.json") or {"channel": "", "url": "", "kind": "long", "bench": [], "by_views": []}
    _w(run.out / "picks.json", dict(p, picked=[dict(v) for v in st["videos"]]))
    run.names = {v["id"]: f"V{i}" for i, v in enumerate(st["videos"], 1)}
    only = {g[0] for g in got} - {g[0] for g in got if g[3] <= 480}             # a video without a small copy: the sharp one is read
    for vid, f, a, h, _ in sorted(got, key=lambda g: g[3]):
        run.landed(vid, f, a, h)
        if vid in only:
            run.threads.append(threading.Thread(target=run.read, args=(vid, f, a), daemon=True))
            run.threads[-1].start()
    for t in run.threads:
        t.join()
    run.old_files(st["videos"])
    pages, gs, n = run.draw()
    drawn(run)
    run.say(f"WRITE THE LIST NOW: {len(gs)} candidates out of {n} stretches in {', '.join(run.rel(p) for p in pages)} -> {run.rel(run.out / 'effects.md')}")
    import first_look
    if first_look.fonts(run.out):
        run.say(f"the letters of the channel, close: {run.rel(run.out / 'fonts.jpg')}")


def alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h:
            return False
        c = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(c))
        ctypes.windll.kernel32.CloseHandle(h)
        return c.value == 259
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def start(a):
    import yt_fast
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    st, log = _j(out / "start.json"), out / "start.log"
    if getattr(a, "enough", False):
        if not st or not (out / "files.json").exists():
            sys.exit("no video is here yet")
        _w(out / "start.json", dict(st, enough=True))
        return print(f"noted: the list is written from {len(_j(out / 'files.json'))} of {len(st['videos'])} videos. Say in the report that fewer were studied")
    if not st:
        if not a.url:
            sys.exit("give the channel link")
        import algrow_api
        api = algrow_api.Algrow()
        way(api, a.proxies)
        import reap_channel
        one = reap_channel._vid(a.url)                              # the link of one video: that video, nothing else of its channel
        name, vids = ("", []) if one else listed(a.url, api, a.proxies)
        picked = choose(vids, 1 if one else a.n, a.subject, a.url if one else a.seed)
        if not picked:
            sys.exit("no videos found on that channel (check the link; for Shorts: `channel pick --kind short`)")
        st = {"url": a.url, "channel": name, "videos": [{k: v.get(k) for k in ("id", "title", "duration", "views", "outlier", "published")} for v in picked]}
        _w(out / "start.json", st)
        _w(out / "picks.json", {"channel": name, "url": a.url, "kind": "long", "listed": len(vids), "picked": st["videos"], "bench": [], "by_views": []})
        print(f"{name}: {len(picked)} videos of its newest look")
        for i, v in enumerate(picked, 1):
            print(f"  V{i} = {v['id']}  {v.get('published') or '':10}  x{v.get('outlier', '-'):<5} {(v['duration'] or 0) // 60:>3} min  {v['title'][:70]}")
    if st.get("small") == st.get("sharp") == "done" and getattr(a, "more", 0):
        import algrow_api
        known, api = {v["id"] for v in st["videos"]}, algrow_api.Algrow()
        way(api, a.proxies)
        _, vids = listed(a.url or st.get("url"), api, a.proxies)
        picked = choose([v for v in vids if v["id"] not in known], a.more, a.subject)
        if not picked:
            sys.exit("every video of the channel's newest look is in the kit already")
        new = [{k: v.get(k) for k in ("id", "title", "duration", "views", "outlier", "published")} for v in picked]
        st = dict(st, videos=[*(dict(v, seen=True) for v in st["videos"]), *new], small=None, sharp=None, missing=[], missing_sharp=[])
        _w(out / "start.json", st)
        p = _j(out / "picks.json") or {"channel": st.get("channel", ""), "url": st.get("url", ""), "kind": "long", "picked": [], "bench": [], "by_views": []}
        _w(out / "picks.json", dict(p, picked=[*p["picked"], *new]))
        for i, v in enumerate(new, len(known) + 1):
            print(f"  V{i} = {v['id']}  {v.get('published') or '':10}  {v['title'][:70]}")
    over = st.get("small") == "done" and st.get("sharp") == "done" and not st.get("missing") and not st.get("missing_sharp")
    if not over and not alive(st.get("pid")):
        log.write_text("", encoding="utf-8")
        cmd = [sys.executable, str(HERE / "first_files.py"), "--out", str(out), *(["--proxies", a.proxies] if a.proxies else [])]
        st = dict(st, pid=yt_fast.behind(cmd, log), small=None, sharp=None)
        _w(out / "start.json", st)
    end, seen = time.time() + 60 * a.minutes, 0
    mark = "WRITE THE LIST NOW" if a.wait else "FIRST SHEETS"
    while True:
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        gone = not alive(st.get("pid"))
        full = text[:text.rfind("\n") + 1]
        if len(full) > seen:
            print(full[seen:], end="", flush=True)
            seen = len(full)
        if mark in full or "WRITE THE LIST NOW" in full:
            break
        if gone:
            print(text[seen:], end="")
            sys.exit(f"the downloads ended early: {log}. Run the same command again, what is there is kept")
        if time.time() > end:
            print(f"still coming: run `channel start --out {a.out} --wait` again")
            return
        time.sleep(1)
    if "ALL THERE" not in full:
        print(f"the rest comes behind ({log}). " + ("The sharp copies are asked for: write the list meanwhile" if a.wait else f"Then: `channel start --out {a.out} --wait`"))


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--proxies")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    priority.apply()
    import clock
    with clock.span("downloads", "channel start"):
        work(a)


if __name__ == "__main__":
    main()
