"""Free 3D models without an account: search Objaverse 1.0 (about 800k Sketchfab models under Creative Commons
licences, hosted on HuggingFace) and download the ones that fit.

  python objaverse_index.py build                       # one time: downloads the metadata (~580 MB), writes a small index
  python objaverse_index.py search "tiger tank" [--license by,by-sa,cc0] [--min-faces 20000] [--top 30]
  python objaverse_index.py get UID [UID ...] --out DIR # downloads the .glb files and writes CREDITS.txt next to them

Licences: cc0 needs nothing; by / by-sa need the author's name and the model link in the video description
(CREDITS.txt holds the lines). nc (non-commercial) and nd (no derivatives) are left out by default: a monetised
channel cannot use them.
"""
import argparse, gzip, json, os, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main"
CACHE = Path(os.environ.get("OBJAVERSE_CACHE") or Path.home() / ".cache" / "objaverse-index")
INDEX = CACHE / "index.jsonl.gz"
LIC = {"by": "CC Attribution", "by-sa": "CC Attribution-ShareAlike", "cc0": "CC0 Public Domain",
       "by-nc": "CC Attribution-NonCommercial", "by-nd": "CC Attribution-NoDerivs", "by-nc-sa": "CC Attribution-NonCommercial-ShareAlike",
       "by-nc-nd": "CC Attribution-NonCommercial-NoDerivs"}


def fetch(url, dest, tries=4):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    for i in range(tries):
        try:
            tmp = dest.with_suffix(dest.suffix + ".part")
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "objaverse-index"}), timeout=120) as r, open(tmp, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            tmp.replace(dest)
            return dest
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1))


def lic_key(s):
    s = (s or "").lower().strip()
    if s in LIC: return s
    if "cc0" in s or "public domain" in s: return "cc0"
    k = "by"
    if "noncommercial" in s or "non-commercial" in s: k += "-nc"
    if "noderiv" in s: k += "-nd"
    if "sharealike" in s: k += "-sa"
    return k if "attribution" in s or "cc" in s else "other"


def build():
    CACHE.mkdir(parents=True, exist_ok=True)
    paths = fetch(f"{HF}/object-paths.json.gz", CACHE / "object-paths.json.gz")
    names = [f"000-{i:03d}.json.gz" for i in range(160)]  # metadata/000-000 .. 000-159

    def one(n):
        return fetch(f"{HF}/metadata/{n}", CACHE / "metadata" / n)
    done = 0
    with ThreadPoolExecutor(6) as ex:
        for _ in ex.map(one, names):
            done += 1
            print(f"\r  metadata {done}/160", end="", flush=True)
    print()
    n = 0
    with gzip.open(INDEX, "wt", encoding="utf-8") as out:
        for nm in names:
            d = json.load(gzip.open(CACHE / "metadata" / nm, "rt", encoding="utf-8"))
            for uid, m in d.items():
                out.write(json.dumps({
                    "uid": uid, "name": m.get("name", ""), "tags": [t.get("name", "") for t in m.get("tags", [])],
                    "cats": [c.get("name", "") for c in m.get("categories", [])], "lic": lic_key(m.get("license")),
                    "faces": m.get("faceCount") or 0, "likes": m.get("likeCount") or 0, "views": m.get("viewCount") or 0,
                    "author": (m.get("user") or {}).get("displayName") or (m.get("user") or {}).get("username", ""),
                    "url": m.get("viewerUrl", ""), "anim": m.get("animationCount") or 0,
                    "desc": (m.get("description") or "")[:200]}, ensure_ascii=False) + "\n")
                n += 1
    print(f"index: {n} models -> {INDEX}")


def search(q, lic=("by", "by-sa", "cc0"), min_faces=0, top=30, show=True):
    words = [w for w in re.split(r"\s+", q.lower()) if w]
    hits = []
    for line in gzip.open(INDEX, "rt", encoding="utf-8"):
        m = json.loads(line)
        if m["lic"] not in lic or m["faces"] < min_faces:
            continue
        hay = " ".join([m["name"], " ".join(m["tags"]), m["desc"]]).lower()
        name = m["name"].lower()
        if all(w in hay for w in words):
            score = sum(3 for w in words if w in name) + min(m["likes"], 500) / 50 + min(m["views"], 50000) / 10000
            hits.append((score, m))
    hits.sort(key=lambda x: -x[0])
    if show:
        for s, m in hits[:top]:
            print(f"{m['uid']}  {m['lic']:6} {m['faces']:>8} faces  {m['likes']:>4} likes  {m['name'][:60]}  ({m['author']})")
        print(f"{len(hits)} matches")
    return [m for _, m in hits[:top]]


def get(uids, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    paths = json.load(gzip.open(fetch(f"{HF}/object-paths.json.gz", CACHE / "object-paths.json.gz"), "rt"))
    meta = {}
    for line in gzip.open(INDEX, "rt", encoding="utf-8"):
        m = json.loads(line)
        if m["uid"] in uids: meta[m["uid"]] = m
    credits = []
    for u in uids:
        f = fetch(f"{HF}/{paths[u]}", out / f"{u}.glb")
        m = meta.get(u, {})
        print(f"{f}  ({f.stat().st_size/1e6:.1f} MB)  {m.get('name','')}")
        if m.get("lic") != "cc0":
            credits.append(f"\"{m.get('name','')}\" by {m.get('author','')} ({LIC.get(m.get('lic'), m.get('lic'))}) {m.get('url','')}")
    if credits:
        (out / "CREDITS.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
        print("credits for the description ->", out / "CREDITS.txt")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="c", required=True)
    sp.add_parser("build")
    s = sp.add_parser("search"); s.add_argument("q"); s.add_argument("--license", default="by,by-sa,cc0")
    s.add_argument("--min-faces", type=int, default=0); s.add_argument("--top", type=int, default=30)
    g = sp.add_parser("get"); g.add_argument("uids", nargs="+"); g.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.c == "build": build()
    elif a.c == "search": search(a.q, tuple(a.license.split(",")), a.min_faces, a.top)
    else: get(a.uids, a.out)
