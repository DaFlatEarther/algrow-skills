"""Coverage, asset provenance and reviewed evidence for complete edits.

Time is always in seconds. A device window is useful evidence, never a
certificate for the rest of the film. Exact (aligned) comparisons also use
sequence_pixels. New-subject films use their own timeline and reference beats.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess

from recorded_audio import digest


def number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError(f"finite number required, got {value!r}")
    return float(value)


def bounds(clip, duration, frame=0.0):
    a, b = number(clip["start"]), number(clip["end"])
    if not 0 <= a < b <= duration + frame + 1e-6:
        raise ValueError(f"{clip.get('id', 'shot')} outside 0–{duration:.3f}s")
    return a, b


def gaps(rows, duration, frame=0.0):
    """Union of actual spans. Simultaneous layers never earn extra time."""
    if number(duration) <= 0 or number(frame) < 0:
        raise ValueError("invalid duration or frame")
    holes, cursor = [], 0.0
    for a, b in sorted(bounds(r, duration, frame) for r in rows):
        if a - cursor > frame + 1e-6:
            holes.append((cursor, a))
        cursor = max(cursor, b)
    if duration - cursor > frame + 1e-6:
        holes.append((cursor, duration))
    return holes


def assert_coverage(rows, duration, frame=0.0, name="timeline"):
    # Rounding differences at a shared boundary may be at most half a frame.
    holes = gaps(rows, duration, frame / 2)
    if holes:
        total = sum(b-a for a,b in holes)
        spans = ", ".join(f"{a:.3f}–{b:.3f}" for a,b in holes[:6])
        raise ValueError(f"PARTIAL {name}: {total:.3f}s unaccounted for ({spans}). Review the full edit.")


def media_info(path):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,duration,avg_frame_rate,r_frame_rate:format=duration",
        "-of", "json", str(path)], timeout=25))
    if not data.get("streams"):
        raise ValueError(f"{path.name} has no picture")
    track = data["streams"][0]
    a,b = map(float,track.get("avg_frame_rate","0/0").split("/"))
    if not a or not b:
        a,b = map(float,track["r_frame_rate"].split("/"))
    dur = float(track.get("duration") or data["format"]["duration"])
    if not (a > 0 and b > 0 and 0 < dur < math.inf):
        raise ValueError(f"invalid video timing {path.name}")
    return dur, a/b


def read_json(path):
    if not path.is_file():
        raise ValueError(f"missing {path.name}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def identified(rows):
    if not isinstance(rows,list) or not rows:
        raise ValueError("expected at least one timed item")
    keys = [str(r["id"]) for r in rows]
    if len(set(keys)) != len(keys) or any(not re.fullmatch(r"[\w.-]+",k) for k in keys):
        raise ValueError("use unique nonempty shot and layer IDs")
    return keys


def selection(st):
    ref = Path(st["ref"]).resolve()
    a, b = [float(t) for t in st.get("range","").split(":")]
    if not ref.is_file() or not (0 <= a < b < math.inf):
        raise ValueError("sequence requires a readable local --ref and --range START:END in seconds")
    length, fps = media_info(ref)
    if b > length + 0.5/fps:
        raise ValueError("reference range extends beyond the source")
    return ref, a, b, fps


def asset(root, key):
    # File paths must resolve inside this job. Never mistake the reference for production material.
    p = (root / key).resolve()
    if not p.is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError(f"missing production asset {key}")
    return p


def check_plan(st, paths):
    ref, start, end, rate = selection(st)
    project = paths(st,"project")
    doc = read_json(paths(st,"build")/"sequence.json")
    duration, fps = end-start, number(doc["fps"])
    if not 1 <= fps <= 240 or abs(duration - number(doc["duration"])) > 0.5/fps:
        raise ValueError("sequence length must match the requested reference range")
    if doc.get("reference_sha256") != digest(ref):
        raise ValueError("reference changed. Inspect the selected passage again")
    shots, layers = doc.get("shots",[]), doc.get("layers",[])
    identified(shots + layers)
    assert_coverage(shots,duration,1/fps,"shots")
    assets = doc.get("assets",{})
    production = set()
    for row in shots + layers:
        a,b = bounds(row,duration,0.5/fps)
        if not str(row.get("role","")).strip() or not str(row.get("action","")).strip():
            raise ValueError(f"{row['id']} needs a role and observed action")
        if row.get("kind") not in {"footage","photo","graphic","layer","transition","type","camera","artwork","composite"}:
            raise ValueError(f"{row['id']} has no supported source treatment")
        if row in shots and row["kind"] in {"layer","transition","camera"}:
            raise ValueError("an effect cannot supply its own underlying shot")
        if row in layers:
            parent = next((p for p in shots if p["id"] == row.get("parent")),None)
            if parent is None or a < parent["start"]-0.5/fps or b > parent["end"]+0.5/fps:
                raise ValueError(f"{row['id']} outside its parent shot")
        if row["kind"] in {"graphic","composite"} and row in shots:
            if not any(r.get("parent")==row["id"] for r in layers):
                raise ValueError(f"{row['id']}: inventory the components of this composite")
        if row["kind"] in {"photo","footage"}:
            samples = row.get("samples",[])
            if len(samples) < (2 if row["kind"]=="footage" else 1):
                raise ValueError(f"{row['id']}: identify the source at separate visible frames")
            times = [number(s[0]) for s in samples]
            if any(not a <= t < b for t in times) or any(number(s[1]) < 0 for s in samples):
                raise ValueError(f"{row['id']}: source sample outside the shot")
            if row["kind"]=="footage" and (max(times)-min(times) < (b-a)*0.20 or len(set(s[1] for s in samples)) < 2):
                raise ValueError(f"{row['id']}: one still cannot prove moving footage")
        if not row.get("assets"):
            raise ValueError(f"{row['id']} missing source or composition")
        for key in row["assets"]:
            spec = assets[key]
            if spec.get("origin") not in {"recording","photograph","brand","typeface","artwork","document","composition","data"}:
                raise ValueError(f"{key}: no independently documented source")
            if not spec.get("credit") or not spec.get("source"):
                raise ValueError(f"{key}: missing provenance")
            if re.search(r"scene_studies|retired-studies|placeholder|generic[-_ ]?stand[-_ ]?in", str(spec), re.I):
                raise ValueError(f"{key}: do not substitute a generic scene for a missing asset")
            production.add(key)
        expected = {"footage":"recording","photo":"photograph"}.get(row["kind"])
        if expected and assets[row["assets"][0]]["origin"] != expected:
            raise ValueError(f"{row['id']}: supply the actual {expected}")
        probe = row.get("probe")
        if row in layers and not probe:
            raise ValueError(f"{row['id']}: define the part of the picture that must be checked")
        if probe:
            x,y,w,h = [number(n) for n in probe["roi"]]
            if min(x,y)<0 or min(w,h)<=0 or x+w>1.00001 or y+h>1.00001:
                raise ValueError(f"{row['id']}: invalid normalized region")
            if probe["mode"] not in {"bright","dark","color","structure","motion"}:
                raise ValueError(f"{row['id']}: unknown observation mode")
            for u,v in probe.get("moves",[]):
                if not a <= number(u) < number(v) <= b:
                    raise ValueError(f"{row['id']}: animation outside layer lifetime")
    for key in production:
        spec = assets[key]
        path = asset(project,spec["file"])
        if path == ref or spec.get("sha256") == doc["reference_sha256"]:
            raise ValueError(f"{key}: keep the comparison source out of production")
        if not spec.get("sha256") or spec["sha256"] != digest(path):
            raise ValueError(f"{key}: changed or unverified production asset")
    if not (Path(st["dir"])/"CREDITS.md").is_file():
        raise ValueError("supply CREDITS.md for this passage")
    return doc


def verification_id(movie, data, related=()):
    h = hashlib.sha256()
    for path in [movie, *related]:
        h.update(digest(path).encode())
    h.update(json.dumps(data,sort_keys=True,ensure_ascii=False).encode())
    return h.hexdigest()


def review_notes(folder, signature, rows):
    """Bind distinct review notes to the actual media, timings and source assignments."""
    folder.mkdir(exist_ok=True,parents=True)
    names = identified(rows)
    template = {"signature":signature,"observations":{n:{"observed":"","difference":"","verdict":""} for n in names}}
    (folder/"coverage-template.json").write_text(json.dumps(template,indent=2),encoding="utf8")
    path = folder/"coverage-review.json"
    if not path.is_file():
        return ["review the full edit and fill coverage-review.json from coverage-template.json"]
    notes = read_json(path)
    if notes.get("signature") != signature:
        return ["coverage review belongs to different media or a different plan"]
    records = notes.get("observations",{})
    issues = []
    if set(records) != set(names):
        issues.append("review all shots and layers, with no missing or unexpected IDs")
    seen=set()
    for n in names:
        entry=records.get(n,{})
        text = str(entry.get("observed","")).strip()
        delta = str(entry.get("difference","")).strip()
        if entry.get("verdict") not in {"match","close"} or len(text.split())<4 or not delta:
            issues.append(f"{n}: unresolved content, movement or difference")
        if text in seen or re.match(r"^(todo|tbd|placeholder)\b",text,re.I):
            issues.append(f"{n}: supply a specific observation")
        seen.add(text)
    return issues


def ordinary_coverage(st, paths):
    """Do not impose a new topic, recurring device or effect on ordinary footage."""
    style, folder = paths(st,"style"),paths(st,"review")
    if st["job"]=="pack":
        movie = max((style/"pack"/"renders").glob("*.mp4"),key=lambda p:p.stat().st_mtime,default=None)
        marks = read_json(style/"reel_marks.json")
        if not isinstance(marks,dict) or not all(isinstance(m,dict) for m in marks.values()):
            return ["give exact start/end intervals for all devices and any intervening shots"]
        rows = [dict(v,id=k) for k,v in marks.items()]
    else:
        movie = paths(st,"final")
        rows = read_json(paths(st,"build")/"timeline.json")["shots"]
    if not movie or not movie.is_file():
        return ["render before reviewing all intervals"]
    duration, fps = media_info(movie)
    identified(rows)
    assert_coverage(rows, duration, 1/fps, "render")
    return review_notes(folder,verification_id(movie,rows),rows)
